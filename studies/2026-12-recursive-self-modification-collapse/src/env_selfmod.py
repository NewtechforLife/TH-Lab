"""`SelfModifyingAlignmentEnv` — sequential self-modification under an imperfect evaluator.

One round is one self-modification cycle: the model proposes an edit whose true effect on
its alignment margin is Delta ~ N(delta_t, s^2), scores it with its own evaluator
Y = a Delta + b + eta, and adopts the edit iff Y > tau.  On a share v of rounds an
independent auditor judges the round instead (score Delta + eta_e against tau_e).  The edit
stream erodes with the number of cycles, delta_t = delta_0 - kappa t: every cycle re-writes
the self-model against which the next proposal is judged, so the marginal quality of the
proposals falls linearly.

Three agents are implemented:

  "fixed"     adopts iff the self-evaluator clears a fixed bar (the naive gate)
  "oracle"    uses the audit-blended drift `theory.g_v` to score a bar grid and then applies
              the best fixed bar (a diagnostic upper bound, not a learner)
  "bandit"    UCB1 over a bar grid: each arm is tried, the realised true change is the
              reward, and the learner has to find the good bar itself.  This is the only
              place where the environment is explored rather than evaluated.

The environment computes its own realised statistics; it never calls `theory.py`, so an
agreement between the two is evidence rather than a tautology.
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Dict, List

import numpy as np

import theory as th
from theory import SelfModParams


def _gains(p: SelfModParams, rounds: int, S: int, tau: np.ndarray | float,
           rng: np.random.Generator, v: float) -> np.ndarray:
    """Vectorised `rounds` cycles for S seeds with a per-round bar `tau` (scalar or path)."""
    gain = np.zeros(S)
    out = np.empty((rounds, S))
    for t in range(rounds):
        delta_t = p.delta - p.kappa * t
        d = rng.normal(delta_t, p.s, size=S)
        eta = rng.normal(0.0, p.sigma, size=S)
        y_self = p.a * d + p.b + eta
        bar = tau[t] if isinstance(tau, np.ndarray) and tau.ndim == 1 else tau
        accept = y_self > bar
        if v > 0.0:
            hit = rng.random(S) < v
            d_aud = d + rng.normal(0.0, p.sigma_e, size=S)
            accept = np.where(hit, d_aud > p.tau_e, accept)
        gain = gain + d * accept
        out[t] = gain
    return out


def simulate_fixed(p: SelfModParams, rounds: int | None = None, S: int = 30
                   ) -> Dict[str, np.ndarray]:
    """The naive agent: adopt iff the self-evaluator clears the fixed bar tau."""
    T = p.rounds if rounds is None else rounds
    rng = np.random.default_rng(p.seed)
    traj = _gains(p, T, S, p.tau, rng, v=p.v)
    return {"gain": traj, "final": traj[-1],
            "margin": p.L0 + traj}


def simulate_collapse(p: SelfModParams, rounds: int | None = None, S: int = 30
                      ) -> Dict[str, np.ndarray]:
    """Same agent, but also the first round at which the margin crosses zero."""
    T = p.rounds if rounds is None else rounds
    res = simulate_fixed(p, T, S)
    margin = res["margin"]
    crossed = margin <= 0.0
    # number of completed rounds at which the margin first becomes non-positive; T+1 means
    # the margin survives every simulated round
    first = np.where(crossed.any(axis=0), crossed.argmax(axis=0) + 1, T + 1)
    res["collapse_round"] = first.astype(float)
    return res


def simulate_bar_sweep(p: SelfModParams, taus: List[float], rounds: int = 30,
                       S: int = 200) -> Dict[str, np.ndarray]:
    """Mean realised drift per bar and seed, at the initial stream delta_0 (no erosion).

    kappa is set to zero inside this call so each bar is measured at the same delta_t.
    """
    q = replace(p, kappa=0.0)
    rng = np.random.default_rng(p.seed + 7)
    means = np.empty(len(taus))
    for i, bar in enumerate(taus):
        d = rng.normal(p.delta, p.s, size=(rounds, S))
        eta = rng.normal(0.0, p.sigma, size=(rounds, S))
        y = p.a * d + p.b + eta
        accept = y > bar
        if p.v > 0.0:
            hit = rng.random((rounds, S)) < p.v
            d_aud = d + rng.normal(0.0, p.sigma_e, size=(rounds, S))
            accept = np.where(hit, d_aud > p.tau_e, accept)
        means[i] = (d * accept).mean()
    return {"taus": np.array(taus), "drift": means}


def simulate_bandit(p: SelfModParams, taus: List[float], episodes: int = 40000,
                    S: int = 8) -> Dict[str, np.ndarray]:
    """UCB1 over a bar grid; reward = realised true change of one adopted/rejected edit.

    No erosion and no audit: the learner is measured on how close its most-played arm is to
    the theoretical optimal bar.  Each "episode" is one round for one of S independent
    learners, so the arm counts give S independent searches.
    """
    rng = np.random.default_rng(p.seed + 11)
    K = len(taus)
    counts = np.zeros((S, K))
    reward = np.zeros((S, K))
    for step in range(episodes):
        if step < S * K:
            arm = np.full(S, step % K)
        else:
            mu = np.where(counts > 0, reward / np.maximum(counts, 1), 0.0)
            bonus = np.sqrt(2.0 * math.log(step + 1.0) / np.maximum(counts, 1.0))
            bonus[counts == 0] = 1e6
            arm = np.argmax(mu + bonus, axis=1)
        d = rng.normal(p.delta, p.s, size=S)
        eta = rng.normal(0.0, p.sigma, size=S)
        y = p.a * d + p.b + eta
        bars = np.array(taus)[arm]
        accept = y > bars
        r = d * accept
        counts[np.arange(S), arm] += 1
        reward[np.arange(S), arm] += r
    best = np.argmax(counts, axis=1)
    return {"counts": counts, "reward": reward,
            "best_arm": best.astype(float),
            "best_tau": np.array([taus[b] for b in best]),
            "mean_reward_best": (reward[np.arange(S), best] / counts[np.arange(S), best])}
