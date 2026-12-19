"""Environment A — stochastic mean-field trajectory simulator for Study 16.

With an instant AI (gamma = 1) the deterministic mean field of the two-camp model is the
one-dimensional recursion

    m_{t+1} = (1-alpha) m_t + alpha tanh(c0 m_t + c2 m_t^3) + sigma xi_t

where c0 = beta(1-c) + delta(1-d) nu0 - eta - e chi and c2 = delta(1-d)(1-b) nu2
(src/theory.py).  This environment adds idiosyncratic mean-field noise of size SIGMA
to the camp-mean trajectory, one independent stream per seed.

Tasks:
  * ``station`` — iterate from m0 for n_turns, return the window mean of the last WIN
    turns (stationary state);
  * ``shock``   — same, starting from the locked-in fixed point after subtracting a
    one-off displacement ``shock``;
  * ``kkt``     — session-level diversity simulation: for each lever i, m_i slots draw
    a diverse item with probability theta_i; the session diversity is the number of
    lever channels that placed at least one diverse item.
"""

from __future__ import annotations

import math
from typing import Dict, List

import numpy as np

import theory as th

SIGMA = 0.002          # noise on the camp-mean trajectory
N_SESS = 20000         # sessions per seed for the KKT diversity task
N_TURNS = 1600         # default trajectory length
BURN = 1200            # default burn-in
WIN = 400              # default averaging window


def _seed_rng(seed: int, s: int) -> np.random.Generator:
    return np.random.default_rng([int(seed), int(s), 1616])


def _iterate(m0: np.ndarray, c0: float, c2: float, h: float, alpha: float,
             n_turns: int, burn: int, win: int, rng: np.random.Generator,
             sigma: float) -> np.ndarray:
    """Vectorised over seeds: returns the window mean of the last `win` turns."""
    S = m0.shape[0]
    m = m0.copy()
    acc = np.zeros(S)
    count = 0
    for t in range(n_turns):
        m = (1.0 - alpha) * m + alpha * np.tanh(c0 * m + c2 * m * m * m + h)
        if sigma > 0.0:
            m = m + sigma * rng.standard_normal(S)
        if t >= burn:
            acc += m
            count += 1
    return acc / max(count, win)


def run_station(P: th.Params, seed: int, n_seeds: int, m0: float = 0.02,
                d: float = 0.0, e: float = 0.0, c: float = 0.0, b: float = 0.0,
                h: float = 0.0, n_turns: int = N_TURNS, burn: int = BURN,
                win: int = WIN, sigma: float = SIGMA) -> Dict[str, List[float]]:
    c0, c2 = th.gains(P, d, e, c, b)
    rng = _seed_rng(seed, 0)
    m0v = np.full(n_seeds, float(m0))
    mean_m = _iterate(m0v, c0, c2, h, P.alpha, n_turns, burn, win, rng, sigma)
    return {"m": [float(v) for v in mean_m],
            "m_abs": [float(abs(v)) for v in mean_m]}


def run_shock(P: th.Params, seed: int, n_seeds: int, shock: float,
              d: float = 0.0, e: float = 0.0, c: float = 0.0, b: float = 0.0,
              n_turns: int = N_TURNS, burn: int = BURN, win: int = WIN,
              sigma: float = SIGMA) -> Dict[str, List[float]]:
    c0, c2 = th.gains(P, d, e, c, b)
    br = th.branches(c0, c2)
    if br["x_hi"] is None:
        raise ValueError("shock task needs a locked-in state")
    m_start = float(br["x_hi"]) - float(shock)
    rng = _seed_rng(seed, 0)
    m0v = np.full(n_seeds, m_start)
    mean_m = _iterate(m0v, c0, c2, 0.0, P.alpha, n_turns, burn, win, rng, sigma)
    return {"m": [float(v) for v in mean_m],
            "m_abs": [float(abs(v)) for v in mean_m],
            "escaped": [1.0 if abs(v) < 0.05 else 0.0 for v in mean_m]}


def run_kkt(theta: tuple, P: th.Params, seed: int, n_seeds: int,
            n_sess: int = N_SESS) -> Dict[str, List[float]]:
    """Session-level diversity Monte Carlo for the KKT mix theta."""
    ms = (P.m_d, P.m_e, P.m_c, P.m_b)
    out_D: List[float] = []
    out_chan: List[List[float]] = []
    for s in range(n_seeds):
        rng = _seed_rng(seed, s)
        chan = []
        total = np.zeros(n_sess)
        for th_i, m_i in zip(theta, ms):
            # number of diverse slots ~ Binomial(m_i, theta_i)  (m_i is an integer here)
            k = rng.binomial(int(round(m_i)), min(max(th_i, 0.0), 1.0), size=n_sess)
            ind = (k > 0).astype(float)
            chan.append(float(ind.mean()))
            total += ind
        out_D.append(float(total.mean()))
        out_chan.append(chan)
    return {"D": out_D, "chan": out_chan}


def condition_measurements(P: th.Params, amount: Dict[str, object], seed: int,
                           n_seeds: int) -> Dict[str, List[float]]:
    """Dispatch a condition's hyper block to the environment task."""
    task = amount["task"]
    if task == "station":
        return run_station(P, seed, n_seeds, m0=float(amount.get("m0", 0.02)),
                           d=float(amount.get("d", 0.0)), e=float(amount.get("e", 0.0)),
                           c=float(amount.get("c", 0.0)), b=float(amount.get("b", 0.0)),
                           h=float(amount.get("h", 0.0)),
                           n_turns=int(amount.get("n_turns", N_TURNS)),
                           burn=int(amount.get("burn", BURN)),
                           win=int(amount.get("win", WIN)))
    if task == "shock":
        return run_shock(P, seed, n_seeds, shock=float(amount["shock"]),
                         d=float(amount.get("d", 0.0)), e=float(amount.get("e", 0.0)),
                         c=float(amount.get("c", 0.0)), b=float(amount.get("b", 0.0)),
                         n_turns=int(amount.get("n_turns", N_TURNS)),
                         burn=int(amount.get("burn", BURN)),
                         win=int(amount.get("win", WIN)))
    if task == "kkt":
        return run_kkt(tuple(float(x) for x in amount["theta"]), P, seed, n_seeds)
    raise KeyError(task)
