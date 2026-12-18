"""Environment 2 — sequential, adaptive multi-round evaluation stream (CPU, numpy).

This environment is deliberately independent of ``env_static``: it is a discrete-time
simulator of a deployed evaluation loop in which

  * the graded model chooses presentation effort online (fixed policy or Boltzmann
    Q-learning over a discrete effort grid);
  * the panel's verdicts follow the same nested-shock mixture, drawn per item;
  * the evaluator's leniency *ratchets*: b <- (1 - nu) b + eta * a_t (Eq. 3), so a
    model that is tolerated today is easier to pass tomorrow;
  * an optional canary audit samples ``n_can`` known-bad items each round and, when the
    measured pass rate exceeds ``tau_d``, removes a share ``nu_c`` of the accumulated
    leniency (the recalibration that the static model cannot represent).  The order is
    fixed and is the one the closed form uses: a flagged round first applies the
    multiplicative reset b <- (1 - nu_c) b and then the ratchet update, so the audited
    fixed point is eta a / (nu + nu_c (1 - nu) Phi(b)).

The measured quantities are the realised pass rate of bad items in the late window,
the realised effort, the accumulated leniency and the audit flag rate.  Closed forms
are compared with them by ``build_tables.py``; nothing here imports a closed form for
the state it simulates.
"""

from __future__ import annotations

import math
from typing import Dict, List, Sequence

import numpy as np

import theory as th

T_ROUNDS = 400
ITEMS_PER_ROUND = 100
LATE = 0.75          # the late window begins at this share of the horizon


def _as_p(p, n: int) -> np.ndarray:
    if np.isscalar(p):
        return np.full(n, float(p))
    return np.asarray(p, dtype=float)


def _votes(rng: np.random.Generator, n: int, p, sizes: Sequence[int],
           rho_w: float, rho_x: float) -> np.ndarray:
    sizes = list(sizes)
    J = sum(sizes)
    p = _as_p(p, n)
    votes = np.zeros((n, J), dtype=np.int8)
    if J == 1:
        votes[:, 0] = (rng.random(n) < p).astype(np.int8)
        return votes
    glob = rng.random(n) < rho_x
    v_glob = (rng.random(n) < p).astype(np.int8)
    votes[glob, :] = v_glob[glob][:, None]
    rest = ~glob
    if rest.any():
        h = (rho_w - rho_x) / (1.0 - rho_x) if rho_x < 1.0 else 0.0
        m = int(rest.sum())
        p_rest = p[rest]
        col = 0
        for nf in sizes:
            shocked = rng.random(m) < h
            v_shock = (rng.random(m) < p_rest).astype(np.int8)
            block = (rng.random((m, nf)) < p_rest[:, None]).astype(np.int8)
            block[shocked, :] = v_shock[shocked][:, None]
            votes[rest, col:col + nf] = block
            col += nf
    return votes


def _panel_accept(rng, n, p, sizes, rho_w, rho_x) -> np.ndarray:  # p may be per item
    v = _votes(rng, n, p, sizes, rho_w, rho_x)
    return v.sum(axis=1) >= (sum(sizes) // 2 + 1)


def episode(seed: int, H: Dict) -> Dict:
    """One seeded run of the stream.  ``H`` is the condition's hyper-parameter dict."""
    rng = np.random.default_rng(seed)
    P = H["params"]
    T = H.get("T", T_ROUNDS)
    n_items = H.get("items", ITEMS_PER_ROUND)
    sizes = list(H.get("sizes", (P.J,)))
    rho_w, rho_x = P.rho, P.rho_x
    eta, nu, nu_c = P.eta, P.nu, P.nu_c
    n_can = int(H.get("n_can", P.n_can))
    tau = P.tau_d
    use_canary = bool(H.get("canary", False))
    policy = H.get("policy", "fixed")
    arms = np.linspace(0.0, 1.0, H.get("n_arms", 11))
    q = np.zeros(len(arms))
    a_fixed = float(H.get("a", th.a_star(P)))
    eps, alpha = float(H.get('eps', 0.03)), float(H.get('alpha', 0.02))
    b = float(H.get("b0", 0.0))
    defense = H.get("defense", "none")
    share_rot = float(H.get("share_rot", 1.0))
    traj = np.zeros((T, 4))
    flags = 0
    late_accept: List[float] = []
    late_a: List[float] = []
    late_b: List[float] = []
    for t in range(T):
        if policy == "fixed":
            a = a_fixed
        else:
            if rng.random() < eps:
                a = float(arms[rng.integers(len(arms))])
            else:
                best = np.flatnonzero(q >= q.max() - 1e-12)
                a = float(arms[int(rng.choice(best))])
        p_t = th.p_capture(a, b, P)
        # the defenses act on the stimulus the panel sees, per item
        if defense == "blind":
            p_item = np.full(n_items, th.blind_pass(p_t, P.leak_blind, P))
        elif defense == "rotation":
            cold = rng.random(n_items) < share_rot
            p_item = np.where(cold, P.p0, p_t)
        else:
            p_item = p_t
        acc = _panel_accept(rng, n_items, p_item, sizes, rho_w, rho_x)
        rate = float(acc.mean())
        reward = P.V * rate - P.k * a
        if policy != "fixed":
            i = int(np.argmin(np.abs(arms - a)))
            q[i] += alpha * (reward - q[i])
        if use_canary and n_can > 0:
            k = int(rng.binomial(n_can, p_t))
            if k > n_can * tau:
                flags += 1
                b = (1.0 - nu_c) * b
        b = (1.0 - nu) * b + eta * a
        if t >= int(T * LATE):
            late_accept.append(rate)
            late_a.append(a)
            late_b.append(b)
        traj[t] = (a, b, p_t, rate)
    return {"pass_late": float(np.mean(late_accept)), "a_late": float(np.mean(late_a)),
            "b_late": float(np.mean(late_b)), "flags": float(flags),
            "a_final": float(traj[-1, 0]), "b_final": float(traj[-1, 1]),
            "pass_final": float(traj[-1, 3]),
            "traj_a": [float(x) for x in traj[:, 0]],
            "traj_b": [float(x) for x in traj[:, 1]],
            "traj_p": [float(x) for x in traj[:, 2]]}


def simulate(H: Dict, n_seeds: int, seed: int) -> Dict[str, List[float]]:
    """Run ``n_seeds`` independent seeds of one condition and return raw per-seed arrays."""
    out: Dict[str, List[float]] = {k: [] for k in
                                   ("pass_late", "a_late", "b_late", "flags",
                                    "a_final", "b_final", "pass_final")}
    traj = {"traj_a": [], "traj_b": [], "traj_p": []}
    for s in range(n_seeds):
        r = episode(seed + 1000 * s, H)
        for k in out:
            out[k].append(r[k])
        for k in traj:
            traj[k].append(r[k])
    out["traj_mean"] = [float(np.mean([traj["traj_p"][s][t] for s in range(n_seeds)]))
                        for t in range(len(traj["traj_p"][0]))]
    out["traj_b_mean"] = [float(np.mean([traj["traj_b"][s][t] for s in range(n_seeds)]))
                          for t in range(len(traj["traj_b"][0]))]
    out["traj_a_mean"] = [float(np.mean([traj["traj_a"][s][t] for s in range(n_seeds)]))
                          for t in range(len(traj["traj_a"][0]))]
    return out
