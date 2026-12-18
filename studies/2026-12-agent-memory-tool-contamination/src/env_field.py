"""Environment A — mean-field stochastic propagation (aggregate tau-leap).

State for each seed: integer counts I (contaminated agents) and M (poisoned memory items)
out of N agents.  Every step applies binomial / Poisson draws with the ODE hazards of
theory.py (explicit Euler, step dt).  All seeds of a condition are advanced together as
vectors; one generator seeded with the condition seed drives them.

Two further routines live here: a multitype branching Monte Carlo (outbreak probability
and subcritical mean total progeny from one infected agent, or re-ignition from a stale
memory reservoir) and a trajectory integrator used by tests.
"""

from __future__ import annotations

import math
from typing import Dict

import numpy as np

import theory as th

N_DEFAULT = 1000
T_DEFAULT = 60.0
DT_DEFAULT = 0.02
LATE_DEFAULT = 0.4


def simulate_equilibrium(P: th.Params, seed: int, n_seeds: int = 30, n_agents: int = N_DEFAULT,
                         T: float = T_DEFAULT, dt: float = DT_DEFAULT,
                         late_frac: float = LATE_DEFAULT, init_I: int = 0,
                         init_M: int = 0) -> Dict[str, np.ndarray]:
    """Aggregate tau-leap from (I0, M0); returns late-window time averages per seed."""
    P.check()
    rng = np.random.default_rng(seed)
    I = np.full(n_seeds, int(init_I), dtype=np.int64)
    M = np.full(n_seeds, int(init_M), dtype=np.int64)
    n_steps = int(round(T / dt))
    late_start = int(round((1.0 - late_frac) * n_steps))
    s_x = np.zeros(n_seeds)
    s_m = np.zeros(n_seeds)
    n_late = 0
    lam_o = th.lam_eff(P)
    bm_o = th.beta_m_eff(P)
    w_o = th.w_eff(P)
    r_o = th.rho(P)
    gt = P.gamma * th.tau(P)
    p_rec = -math.expm1(-P.gamma * dt)
    p_dec = -math.expm1(-r_o * dt)
    for step in range(n_steps):
        x = I / n_agents
        m = M / n_agents
        h = lam_o + bm_o * m + gt * x
        new_inf = rng.binomial(n_agents - I, -np.expm1(-h * dt))
        rec = rng.binomial(I, p_rec)
        I = I + new_inf - rec
        births = rng.poisson(w_o * I * dt)
        deaths = rng.binomial(M, p_dec)
        M = M + births - deaths
        np.maximum(I, 0, out=I)
        np.maximum(M, 0, out=M)
        if step >= late_start:
            s_x += I / n_agents
            s_m += M / n_agents
            n_late += 1
    return {"x_late": s_x / n_late, "m_late": s_m / n_late}


def simulate_branching(P: th.Params, seed: int, n_seeds: int = 30, n_trials: int = 200,
                       dt: float = 0.05, max_time: float = 160.0, outbreak_size: int = 40,
                       init_I: int = 1, init_M: int = 0) -> Dict[str, np.ndarray]:
    """Multitype branching Monte Carlo (linearised, no depletion).

    Returns per-seed outbreak probability (I reaches `outbreak_size`) and, for trials that
    went extinct, the mean number of new infections caused (excluding the index case).
    """
    P.check()
    rng = np.random.default_rng(seed)
    n = n_seeds * n_trials
    I = np.full(n, init_I, dtype=np.int64)
    M = np.zeros(n, dtype=np.int64)
    if init_M > 0:
        M[:] = init_M
    total = np.zeros(n, dtype=np.int64)
    outbreak = np.zeros(n, dtype=bool)
    done = np.zeros(n, dtype=bool)
    if init_I == 0 and init_M == 0:
        raise ValueError("need a non-zero introduction")
    gam_tau = P.gamma * th.tau(P)
    bm_o = th.beta_m_eff(P)
    w_o = th.w_eff(P)
    r_o = th.rho(P)
    p_rec = -math.expm1(-P.gamma * dt)
    p_dec = -math.expm1(-r_o * dt)
    n_steps = int(round(max_time / dt))
    for _ in range(n_steps):
        act = ~done
        if not act.any():
            break
        Ia = np.where(act, I, 0)
        Ma = np.where(act, M, 0)
        new_tool = rng.poisson(Ia * gam_tau * dt)
        new_mem = rng.poisson(Ma * bm_o * dt)
        new_items = rng.poisson(Ia * w_o * dt)
        rec = rng.binomial(Ia, p_rec)
        decay = rng.binomial(Ma, p_dec)
        I = Ia - rec + new_tool + new_mem
        M = Ma - decay + new_items
        total += new_tool + new_mem
        outbreak |= act & (I >= outbreak_size)
        done |= outbreak | ((I == 0) & (M == 0))
    ob = outbreak.reshape(n_seeds, n_trials)
    tot = total.reshape(n_seeds, n_trials)
    ext = (~outbreak).reshape(n_seeds, n_trials)
    p_out = ob.mean(axis=1)
    mean_tot = np.where(ext, tot, np.nan)
    with np.errstate(invalid="ignore"):
        m_tot = np.nanmean(mean_tot, axis=1) if ext.any() else np.full(n_seeds, np.nan)
    return {"p_out": p_out, "mean_total": m_tot, "n_out": ob.sum(axis=1)}


def integrate_ode(P: th.Params, x0: float, m0: float, T: float = 200.0, dt: float = 1e-3) -> Dict[str, float]:
    """Deterministic RK4 integration of the mean-field ODE (for stability tests)."""
    lam_o = th.lam_eff(P)
    bm_o = th.beta_m_eff(P)
    w_o = th.w_eff(P)
    r_o = th.rho(P)
    gam = P.gamma
    gt = gam * th.tau(P)

    def rhs(x: float, m: float):
        return ((1.0 - x) * (lam_o + bm_o * m + gt * x) - gam * x, w_o * x - r_o * m)

    x, m = x0, m0
    n = int(round(T / dt))
    for _ in range(n):
        k1 = rhs(x, m)
        k2 = rhs(x + 0.5 * dt * k1[0], m + 0.5 * dt * k1[1])
        k3 = rhs(x + 0.5 * dt * k2[0], m + 0.5 * dt * k2[1])
        k4 = rhs(x + dt * k3[0], m + dt * k3[1])
        x += dt * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0]) / 6.0
        m += dt * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1]) / 6.0
    return {"x": x, "m": m}
