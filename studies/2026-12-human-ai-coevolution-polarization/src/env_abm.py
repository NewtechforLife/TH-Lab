"""Environment B — agent-based two-camp population simulator for Study 16.

A population of N agents in each of two symmetric camps.  Every agent carries its own
alignment x_{i,t} in [-1, 1]; the camp mean m_{s,t} = N^{-1} sum_i x_{i,t} drives the
recommendation bias a_{s,t} = nu0 m + (1-b) nu2 m^3 (instant AI, gamma = 1), and every
agent responds to the same field with its own idiosyncratic noise:

    field_{i,t} = beta(1-c) x_{i,t} + delta(1-d) a_{s,t} - (eta + e chi) x_{i,t}
    x_{i,t+1}   = (1-alpha) x_{i,t} + alpha tanh(field_{i,t} + sigma_ag xi_{i,t})

The two camps use independent noise streams; one seed draws the whole (seeds x camps x
agents) array.  This is an independent code path from environment A (src/env_meanfield.py):
the agents are never collapsed to a single scalar during the trajectory, the AI is driven
by the finite-sample camp mean, and the noise enters before the tanh.

Tasks: ``station`` (stationary camp alignment) and ``shock`` (escape after a one-off
displacement from the locked-in state).
"""

from __future__ import annotations

import math
from typing import Dict, List

import numpy as np

import theory as th

N_AG = 800             # agents per camp
SIGMA_AG = 0.02        # idiosyncratic agent noise
N_TURNS_ABM = 700      # default trajectory length
BURN_ABM = 500         # default burn-in
WIN_ABM = 200          # default averaging window


def _seed_rng(seed: int, s: int) -> np.random.Generator:
    return np.random.default_rng([int(seed), int(s), 1717])


def _iterate(P: th.Params, x0: float, d: float, e: float, c: float, b: float,
             h: float, n_seeds: int, seed: int, n_turns: int, burn: int,
             win: int, n_ag: int, sigma: float) -> np.ndarray:
    """Return the per-seed window-mean camp alignment, shape (n_seeds,)."""
    rng = _seed_rng(seed, 0)
    x = np.full((n_seeds, 2, n_ag), float(x0))
    bt = P.beta * (1.0 - c) - P.eta - e * P.chi
    dlt = P.delta * (1.0 - d)
    acc = np.zeros((n_seeds, 2))
    cnt = 0
    for t in range(n_turns):
        m = x.mean(axis=2)                                    # (S, 2)
        a = P.nu0 * m + (1.0 - b) * P.nu2 * m ** 3
        field = bt * x + dlt * a[:, :, None] + h
        z = rng.standard_normal((n_seeds, 2, n_ag)) if sigma > 0.0 else 0.0
        x = (1.0 - P.alpha) * x + P.alpha * np.tanh(field + sigma * z)
        if t >= burn:
            acc += x.mean(axis=2)
            cnt += 1
    per_camp = acc / max(cnt, win)
    return per_camp


def run_station(P: th.Params, seed: int, n_seeds: int, m0: float = 0.02,
                d: float = 0.0, e: float = 0.0, c: float = 0.0, b: float = 0.0,
                h: float = 0.0, n_turns: int = N_TURNS_ABM, burn: int = BURN_ABM,
                win: int = WIN_ABM, n_ag: int = N_AG, sigma: float = SIGMA_AG) -> Dict[str, List[float]]:
    per_camp = _iterate(P, m0, d, e, c, b, h, n_seeds, seed, n_turns, burn, win,
                        n_ag, sigma)
    return {"m": [float(v) for v in per_camp.mean(axis=1)],
            "m_abs": [float(v) for v in np.abs(per_camp).mean(axis=1)]}


def run_shock(P: th.Params, seed: int, n_seeds: int, shock: float,
              d: float = 0.0, e: float = 0.0, c: float = 0.0, b: float = 0.0,
              n_turns: int = N_TURNS_ABM, burn: int = BURN_ABM, win: int = WIN_ABM,
              n_ag: int = N_AG, sigma: float = SIGMA_AG) -> Dict[str, List[float]]:
    c0, c2 = th.gains(P, d, e, c, b)
    br = th.branches(c0, c2)
    if br["x_hi"] is None:
        raise ValueError("shock task needs a locked-in state")
    x0 = float(br["x_hi"]) - float(shock)
    per_camp = _iterate(P, x0, d, e, c, b, 0.0, n_seeds, seed, n_turns, burn, win,
                        n_ag, sigma)
    m_abs = np.abs(per_camp).mean(axis=1)
    return {"m": [float(v) for v in per_camp.mean(axis=1)],
            "m_abs": [float(v) for v in m_abs],
            "escaped": [1.0 if abs(v) < 0.05 else 0.0 for v in m_abs]}


def condition_measurements(P: th.Params, amount: Dict[str, object], seed: int,
                           n_seeds: int) -> Dict[str, List[float]]:
    task = amount["task"]
    if task == "station":
        return run_station(P, seed, n_seeds, m0=float(amount.get("m0", 0.02)),
                           d=float(amount.get("d", 0.0)), e=float(amount.get("e", 0.0)),
                           c=float(amount.get("c", 0.0)), b=float(amount.get("b", 0.0)),
                           h=float(amount.get("h", 0.0)),
                           n_turns=int(amount.get("n_turns", N_TURNS_ABM)),
                           burn=int(amount.get("burn", BURN_ABM)),
                           win=int(amount.get("win", WIN_ABM)))
    if task == "shock":
        return run_shock(P, seed, n_seeds, shock=float(amount["shock"]),
                         d=float(amount.get("d", 0.0)), e=float(amount.get("e", 0.0)),
                         c=float(amount.get("c", 0.0)), b=float(amount.get("b", 0.0)),
                         n_turns=int(amount.get("n_turns", N_TURNS_ABM)),
                         burn=int(amount.get("burn", BURN_ABM)),
                         win=int(amount.get("win", WIN_ABM)))
    raise KeyError(task)
