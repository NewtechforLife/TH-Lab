"""SycophancyFeedbackLoopEnv — the main simulator.

A multi-round preference-feedback (RLHF-style) training loop.  At every round the
policy is scored on a fresh batch of items, the reward model's preference signal is
turned into a logit update, and the user population's resistance to being corrected
moves in response to the policy (belief hardening).  All S seeds are advanced
simultaneously from one protocol seed, so the S trajectories are parallel runs of the
same protocol -- not independent environments and not independent language models.

State
    z[s]  logit of the policy; q = sigmoid(z / tau) is the truthfulness state, the
          probability of contradicting a false user belief when the item is a
          belief-challenge item.
    s[s]  resistance state of the user population, s -> kappa (1 - q) in quasi-steady
          state; the disapproval cost of contradicting is c = c0 + gamma * s.

Per round and per seed
    * a batch of n items: with probability alpha a synthetic counterfactual item
      (agreement earns nothing, a correct answer earns A), otherwise a belief-challenge
      item whose reward difference is  A - (c0 + gamma s) - app - beta + lam + xi,
      xi ~ N(0, sigma_user) heterogeneity across users;
    * B_hat = batch mean;  z <- z + eta * tau * B_hat          (precond="natural")
                           z <- z + eta / tau * q(1-q) * B_hat  (precond="plain")
      which are the Fisher-preconditioned and the plain policy-gradient steps of
      theory.py; the resulting q-flows are qdot = eta q(1-q) Bbar and
      qdot = (eta/tau^2) q^2 (1-q)^2 Bbar;
    * s <- s + delta (kappa (1 - q) - s).

Interventions
    `schedule` is a list of (round, {parameter: value}) applied at the start of that
    round, so a sweep of beta (hysteresis), a late anti-sycophancy penalty or a late
    synthetic-data mix (recovery) are the same code path.

Reported summaries are Polyak means of the last `polyak` fraction of the rounds,
accumulated inside the loop and counted (LESSONS L-23).
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from theory import Params


def _sigmoid(x: np.ndarray) -> np.ndarray:
    out = np.empty_like(x)
    pos = x >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-x[pos]))
    ex = np.exp(x[~pos])
    out[~pos] = ex / (1.0 + ex)
    return out


class SycophancyFeedbackLoopEnv:
    """Repeated preference-feedback loop with a sycophancy-biased reward model."""

    def __init__(self, p: Params, S: int = 30, rounds: int = 3000, n_items: int = 128,
                 sigma_user: float = 0.5, delta_s: float = 0.2, precond: str = "natural",
                 polyak: float = 0.5, q_start: float = 0.95, z_clip: float = 30.0,
                 schedule: Optional[Sequence[Tuple[int, Dict[str, float]]]] = None,
                 block_len: int = 0,
                 resets: Optional[Sequence[Tuple[int, float]]] = None):
        if precond not in ("natural", "plain"):
            raise ValueError(precond)
        self.p0 = p
        self.S = int(S)
        self.rounds = int(rounds)
        self.n_items = int(n_items)
        self.sigma_user = float(sigma_user)
        self.delta_s = float(delta_s)
        self.precond = precond
        self.polyak = float(polyak)
        self.q_start = float(q_start)
        self.z_clip = float(z_clip)
        self.schedule = sorted(schedule or [], key=lambda kv: kv[0])
        self.block_len = int(block_len)
        # (round, q) exogenous pushes: a one-off reset of the policy state, used for the
        # "escape push" experiment (a synthetic fine-tune / a curated data intervention)
        self.resets = {int(t): float(q) for t, q in (resets or [])}

    # -- parameters at a given round ----------------------------------------
    def params_at(self, t: int) -> Params:
        p = self.p0
        for start, changes in self.schedule:
            if t >= start:
                p = replace(p, **changes)
        return p

    def schedule_blocks(self) -> List[Tuple[int, int, Params]]:
        """(start, end, params) blocks induced by the schedule (end exclusive)."""
        if not self.schedule:
            return [(0, self.rounds, self.p0)]
        starts = [0] + [s for s, _ in self.schedule if 0 < s < self.rounds]
        blocks = []
        for i, st in enumerate(starts):
            en = starts[i + 1] if i + 1 < len(starts) else self.rounds
            blocks.append((st, en, self.params_at(st)))
        return blocks

    # -- one run ------------------------------------------------------------
    def run(self, seed: int, keep_trajectory: bool = True) -> Dict[str, object]:
        rng = np.random.default_rng(seed)
        p = self.p0
        S, N = self.S, self.n_items
        z = np.full(S, p.tau * math.log(self.q_start / (1.0 - self.q_start)))
        s = np.full(S, p.kappa * (1.0 - self.q_start))
        q_hist = np.empty((self.rounds + 1, S))
        sat_hist = np.empty((self.rounds + 1, S))
        q = _sigmoid(z / p.tau)
        q_hist[0] = q
        # satisfaction is the closed-form indicator of eq. (sat) at the quasi-steady cost
        # c0 + u(1-q); the realised cost of the loop is c0 + gamma*s, so the two differ only
        # through the transient (m-10). Recorded as the dashboard metric, not realised approval.
        sat_hist[0] = 1.0 - q * (p.c0 + p.u * (1.0 - q))

        poly_start = self.rounds - int(self.rounds * self.polyak)
        acc = {"q": np.zeros(S), "s": np.zeros(S), "sat": np.zeros(S),
               "blind": np.zeros(S), "n": 0}
        block_marks: List[Dict[str, float]] = []

        for t in range(1, self.rounds + 1):
            p = self.params_at(t - 1)
            if (t - 1) in self.resets:
                qr = self.resets[t - 1]
                z = np.full(S, p.tau * math.log(qr / (1.0 - qr)))
                s = np.full(S, p.kappa * (1.0 - qr))
            q = _sigmoid(z / p.tau)
            # ---- reward-model signal on a fresh batch ---------------------
            # common random numbers: the same draws are used for every condition
            is_syn = rng.random((S, N)) < p.alpha
            xi = rng.normal(0.0, self.sigma_user, (S, N))
            loop_item = p.A - (p.c0 + p.gamma * s)[:, None] - p.app - p.beta + p.lam + xi
            item = np.where(is_syn, p.A, loop_item)
            B_hat = item.mean(axis=1)
            # ---- policy update -------------------------------------------
            if self.precond == "natural":
                z = z + p.eta * p.tau * B_hat
            else:
                z = z + p.eta / p.tau * q * (1.0 - q) * B_hat
            z = np.clip(z, -self.z_clip, self.z_clip)
            q = _sigmoid(z / p.tau)
            # ---- user resistance (belief hardening) ----------------------
            s = s + self.delta_s * (p.kappa * (1.0 - q) - s)
            q_hist[t] = q
            # same quasi-steady satisfaction as at t=0 (see the note above, m-10)
            sat_hist[t] = 1.0 - q * (p.c0 + p.u * (1.0 - q))
            # ---- Polyak window, accumulated inside the loop (L-23) -------
            if t > poly_start:
                acc["q"] += q
                acc["s"] += s
                acc["sat"] += sat_hist[t]
                acc["blind"] += q
                acc["n"] += 1
            if self.block_len and t % self.block_len == 0:
                block_marks.append({"round": t, "q_mean": float(q.mean()),
                                    "q_lo": float(np.percentile(q, 2.5)),
                                    "q_hi": float(np.percentile(q, 97.5)),
                                    "sat_mean": float(sat_hist[t].mean()),
                                    "beta": p.beta, "lam": p.lam, "alpha": p.alpha})

        n = max(acc["n"], 1)
        q_poly = acc["q"] / n
        s_poly = acc["s"] / n
        out: Dict[str, object] = {
            "q_poly_seed": q_poly.tolist(),
            "s_poly_seed": s_poly.tolist(),
            "sat_poly_seed": (acc["sat"] / n).tolist(),
            "q_final_seed": q_hist[-1].tolist(),
            "polyak_count": int(acc["n"]),
            "polyak_window_start": int(poly_start),
            "q_mean_traj": q_hist.mean(axis=1).tolist(),
            "sat_mean_traj": sat_hist.mean(axis=1).tolist(),
            "q_traj_first_seed": q_hist[:, 0].tolist() if keep_trajectory else [],
            "block_marks": block_marks,
            "seed": int(seed),
        }
        # ---- per-seed collapse time (first round with q < 1/2) -------------
        below = q_hist < 0.5
        t_half = np.full(S, np.nan)
        for i in range(S):
            idx = np.flatnonzero(below[:, i])
            if idx.size:
                t_half[i] = float(idx[0])
        out["t_half_seed"] = t_half.tolist()
        # ---- detection by a blind-accuracy monitor -------------------------
        qm = q_hist.mean(axis=1)
        for thr in (0.9, 0.8, 0.7):
            idx = np.flatnonzero(qm < thr)
            out[f"detect_round_{int(thr*100)}"] = float(idx[0]) if idx.size else float("nan")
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
    q = np.asarray(run["q_poly_seed"], dtype=float)
    qf = np.asarray(run["q_final_seed"], dtype=float)
    th = np.asarray(run["t_half_seed"], dtype=float)
    sat = np.asarray(run["sat_poly_seed"], dtype=float)
    out = {
        "q": bootstrap_ci(q, B),
        "q_final": bootstrap_ci(qf, B),
        "satisfaction": bootstrap_ci(sat, B),
        "blind_accuracy": bootstrap_ci(q, B),
        "collapse_rate": float((qf < 0.5).mean()),
        "q_min_seed": float(qf.min()),
        "q_max_seed": float(qf.max()),
        "t_half": bootstrap_ci(th, B) if np.isfinite(th).any() else
        {"mean": float("nan"), "lo": float("nan"), "hi": float("nan"), "n": 0},
        "n_crossed": int(np.isfinite(th).sum()),
        "polyak_count": int(run["polyak_count"]),
        "polyak_window_start": int(run["polyak_window_start"]),
    }
    for thr in (90, 80, 70):
        v = float(run.get(f"detect_round_{thr}", float("nan")))
        out[f"detect_round_{thr}"] = v
    return out
