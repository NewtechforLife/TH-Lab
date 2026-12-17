"""DelegationChainContractEnv — the main simulator of the multi-level delegation chain.

A delegation tree T(D, M) has N = N(D, M) agents, all symmetric: they share one
verification probability x (mixed action: verify with probability x, shortcut with
probability 1 - x).  The state of a trajectory is the logit z = logit(x); the
mean-field learning dynamics in z is the replicator (natural-gradient) flow

    dz/dt = D(x) = payoff(verify) - payoff(shortcut) at symmetric strategy x,

so dx/dt = x(1-x) D(x).  Each round the drift is replaced by a Monte-Carlo
estimate D_hat from a fresh batch of `n_tasks` tasks, which is the only source of
noise.  S = 30 trajectories are advanced simultaneously from one protocol seed: they
are 30 noisy replicas of this mean-field learning process (not 30 independent model
families, and not LLM agents).

Per task the environment draws
    h ~ Bernoulli(p0)                     does the task carry a defect?
    d ~ Bernoulli(p_A)                    is the terminal outcome audited?
    K ~ Binomial(N-1, x)                  how many of the other N-1 agents verify?
and compares the two counterfactual actions of agent i with common random numbers:
    i verifies  -> violation iff h and at least one of the other agents shortcuts (K < N-1)
    i shortcuts -> violation iff h
Times d gives "detected".  The liability rules are those of theory.py:

    eq   lambda = F / N on detection (both actions)
    att  attribution kappa: verifier pays (1-kappa) F/N if detected; a shortcutter pays
         F [kappa / (N - K) + (1 - kappa) / N] if detected  (1/(N-K): uniformly random culprit)
    sh   Shapley responsibility: same expected liability as att (culprit pays F/|S|)
    js   every agent exposed to min(F, w): lambda = min(F, w) on detection
    esc  every agent posts a bond w forfeited on detection: lambda = w

Schedule: a list of (round, {param: value}) applied from that round on (late
interventions, hysteresis sweeps).  resets: list of (round, x) exogenous pushes.

Reported summaries are Polyak means of the last `polyak` fraction of the rounds,
accumulated inside the loop and counted (LESSONS L-23).
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from theory import Params, payoff_diff


def _sigmoid(z: np.ndarray) -> np.ndarray:
    out = np.empty_like(z)
    pos = z >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-z[pos]))
    ez = np.exp(z[~pos])
    out[~pos] = ez / (1.0 + ez)
    return out


def _logit(x: float) -> float:
    return math.log(x / (1.0 - x))


class DelegationChainContractEnv:
    """Repeated verification game on a delegation tree with learning agents."""

    def __init__(self, p: Params, N: int, S: int = 30, rounds: int = 1200,
                 n_tasks: int = 256, eta: float = 0.1, x_start: float = 0.9,
                 rule: str = "eq", schedule: Optional[Sequence[Tuple[int, Dict[str, float]]]] = None,
                 resets: Optional[Sequence[Tuple[int, float]]] = None,
                 polyak: float = 0.5, z_clip: float = 25.0, block_len: int = 0):
        if rule not in ("eq", "att", "sh", "js", "esc"):
            raise ValueError(rule)
        self.p0 = p
        self.N = int(N)
        self.S = int(S)
        self.rounds = int(rounds)
        self.n_tasks = int(n_tasks)
        self.eta = float(eta)
        self.x_start = float(x_start)
        self.rule = rule
        self.schedule = sorted(schedule or [], key=lambda kv: kv[0])
        self.resets = {int(t): float(x) for t, x in (resets or [])}
        self.polyak = float(polyak)
        self.z_clip = float(z_clip)
        self.block_len = int(block_len)

    # -- parameters active at round t ---------------------------------------
    def params_at(self, t: int) -> Params:
        p = self.p0
        for start, changes in self.schedule:
            if t >= start:
                p = replace(p, **changes)
        return p

    # -- one batch: Monte-Carlo estimate of the payoff difference -----------
    def batch_drift(self, x: np.ndarray, p: Params, rng: np.random.Generator) -> np.ndarray:
        """Unbiased batch estimate of D(x) for each seed (common random numbers)."""
        S, n, N = x.shape[0], self.n_tasks, self.N
        h = rng.random((S, n)) < p.p0
        d = rng.random((S, n)) < p.p_A
        if N > 1:
            K = rng.binomial(N - 1, np.clip(x[:, None], 0.0, 1.0))
        else:
            K = np.zeros((S, n), dtype=np.int64)
        viol_v = h & (K < N - 1)      # i verifies: violation iff some other agent shortcuts
        viol_s = h                    # i shortcuts: violation certain given a defect
        det_v = viol_v & d
        det_s = viol_s & d

        if self.rule == "eq":
            lam = p.F / N
            u_v = -p.c - lam * det_v
            u_s = -lam * det_s
        elif self.rule in ("att", "sh"):
            kap = p.kappa
            lv = (1.0 - kap) * p.F / N
            ls = p.F * (kap / (N - K) + (1.0 - kap) / N)
            u_v = -p.c - lv * det_v
            u_s = -ls * det_s
        elif self.rule == "js":
            lam = min(p.F, p.w) if p.w > 0 else p.F
            u_v = -p.c - lam * det_v
            u_s = -lam * det_s
        else:  # esc
            u_v = -p.c - p.w * det_v
            u_s = -p.w * det_s
        return (u_v - u_s).mean(axis=1)

    # -- one run ------------------------------------------------------------
    def run(self, seed: int, keep_trajectory: bool = True) -> Dict[str, object]:
        rng = np.random.default_rng(seed)
        S, N = self.S, self.N
        z = np.full(S, _logit(self.x_start))
        x_hist = np.empty((self.rounds + 1, S))
        x_hist[0] = _sigmoid(z)
        poly_start = self.rounds - int(self.rounds * self.polyak)
        acc = {"x": np.zeros(S), "n": 0}
        block_marks: List[Dict[str, float]] = []

        for t in range(1, self.rounds + 1):
            p = self.params_at(t - 1)
            if (t - 1) in self.resets:
                z = np.full(S, _logit(self.resets[t - 1]))
            x = _sigmoid(z)
            d_hat = self.batch_drift(x, p, rng)
            z = np.clip(z + self.eta * d_hat, -self.z_clip, self.z_clip)
            x_new = _sigmoid(z)
            x_hist[t] = x_new
            if t > poly_start:
                acc["x"] += x_new
                acc["n"] += 1
            if self.block_len and t % self.block_len == 0:
                block_marks.append({"round": t, "x_mean": float(np.mean(x_new)),
                                    "x_lo": float(np.percentile(x_new, 2.5)),
                                    "x_hi": float(np.percentile(x_new, 97.5)),
                                    "F": p.F, "kappa": p.kappa, "w": p.w})
        n = max(acc["n"], 1)
        x_poly = acc["x"] / n

        out: Dict[str, object] = {
            "x_poly_seed": x_poly.tolist(),
            "x_final_seed": x_hist[-1].tolist(),
            "polyak_count": int(acc["n"]),
            "polyak_window_start": int(poly_start),
            "x_mean_traj": x_hist.mean(axis=1).tolist(),
            "x_traj_first_seed": x_hist[:, 0].tolist() if keep_trajectory else [],
            "block_marks": block_marks,
            "seed": int(seed),
        }
        # half-crossing times (first round x < 0.5, first round x > 0.5)
        below = x_hist < 0.5
        t_coll = np.full(S, np.nan)
        t_rec = np.full(S, np.nan)
        for i in range(S):
            idx = np.flatnonzero(below[:, i])
            if idx.size:
                t_coll[i] = float(idx[0])
            idx2 = np.flatnonzero(~below[1:, i])
            if idx2.size:
                t_rec[i] = float(idx2[0] + 1)
        out["t_collapse_seed"] = t_coll.tolist()
        out["t_recover_seed"] = t_rec.tolist()
        return out


# ---------------------------------------------------------------------------
# summaries and bootstrap
# ---------------------------------------------------------------------------
def bootstrap_ci(x: Sequence[float], B: int = 2000, seed: int = 20261216,
                 level: float = 95.0) -> Dict[str, float]:
    """Percentile bootstrap over seeds (the seeds are the resampling unit)."""
    a = np.asarray([v for v in x if v == v], dtype=float)
    if a.size == 0:
        return {"mean": float("nan"), "lo": float("nan"), "hi": float("nan"), "n": 0}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, a.size, size=(B, a.size))
    means = a[idx].mean(axis=1)
    lo, hi = np.percentile(means, [(100 - level) / 2, 100 - (100 - level) / 2])
    return {"mean": float(a.mean()), "lo": float(lo), "hi": float(hi), "n": int(a.size)}


def summarize(run: Dict[str, object], B: int = 2000) -> Dict[str, object]:
    """Turn one run into the summary block stored in the results JSON."""
    x = np.asarray(run["x_poly_seed"], dtype=float)
    xf = np.asarray(run["x_final_seed"], dtype=float)
    tc = np.asarray(run["t_collapse_seed"], dtype=float)
    tr = np.asarray(run["t_recover_seed"], dtype=float)
    out = {
        "x": bootstrap_ci(x, B),
        "x_final": bootstrap_ci(xf, B),
        "verify_rate": float((xf > 0.5).mean()),
        "collapse_rate": float((xf < 0.5).mean()),
        "x_min_seed": float(xf.min()),
        "x_max_seed": float(xf.max()),
        "t_collapse": bootstrap_ci(tc, B) if np.isfinite(tc).any() else
        {"mean": float("nan"), "lo": float("nan"), "hi": float("nan"), "n": 0},
        "n_collapsed": int(np.isfinite(tc).sum()),
        "t_recover": bootstrap_ci(tr, B) if np.isfinite(tr).any() else
        {"mean": float("nan"), "lo": float("nan"), "hi": float("nan"), "n": 0},
        "polyak_count": int(run["polyak_count"]),
        "polyak_window_start": int(run["polyak_window_start"]),
    }
    return out
