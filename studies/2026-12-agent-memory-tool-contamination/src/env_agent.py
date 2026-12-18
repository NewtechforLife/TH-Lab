"""Environment B — agent-level discrete-event simulator.

Every agent is tracked individually: its compartment (least-privilege partition), whether
it holds the shared-memory write tool (theta_w), whether its context reads shared memory
(theta_r), and whether it is currently contaminated.  Poisoned memory notes are explicit
objects with a birth time and a compartment; they expire after TTL0 * f_T time units.
Events each step (dt):

  * external injection: each susceptible agent is hit at rate (1-p) lambda
  * memory read: each susceptible reader is hit at hazard beta_m (1-s) m_c, where m_c is
    the density of poisoned notes in its own compartment
  * tool contact: each contaminated agent places Poisson(gamma tau0 (1-p) dt) contacts on
    uniformly random agents of the whole population; a contact is delivered only to the
    same compartment (probability 1/C)
  * recovery: each contaminated agent recovers at rate gamma
  * memory write: each contaminated agent holding the write tool adds a poisoned note at
    rate w0 (1-p) to its own compartment, unless provenance isolation blocks it (p)

One condition = one seed; the helper loops over the seeds (replicates for the rare-event
groups reuse independent streams derived from the same condition seed).
"""

from __future__ import annotations

import math
from typing import Dict

import numpy as np

import theory as th

N_DEFAULT = 480     # divisible by 1, 2, 3, 4, 5, 6 -> equal compartments for all C used
T_DEFAULT = 60.0
DT_DEFAULT = 0.05
LATE_DEFAULT = 0.4


def _run(P: th.Params, rng: np.random.Generator, n_agents: int, T: float, dt: float,
         late_frac: float, init_inf: int = 0, init_items: int = 0,
         outbreak_size: int | None = None) -> Dict[str, float]:
    P.check()
    if abs(P.C - round(P.C)) > 1e-12:
        raise ValueError("agent-level simulator needs an integer number of compartments C")
    C = int(round(P.C))
    cell = np.arange(n_agents) % C
    sizes = np.bincount(cell, minlength=C).astype(float)
    writer = rng.random(n_agents) < P.theta_w
    reader = rng.random(n_agents) < P.theta_r
    inf = np.zeros(n_agents, dtype=bool)
    if init_inf > 0:
        idx = rng.choice(n_agents, size=int(init_inf), replace=False)
        inf[idx] = True
    items_born = np.zeros(0, dtype=float)
    items_comp = np.zeros(0, dtype=int)
    if init_items > 0:
        comp0 = cell[rng.integers(0, n_agents, int(init_items))]
        items_born = np.zeros(int(init_items), dtype=float)
        items_comp = comp0.astype(int)
    TTL = P.TTL0 * P.f_T
    n_steps = int(round(T / dt))
    late_start = int(round((1.0 - late_frac) * n_steps))
    p_rec = -math.expm1(-P.gamma * dt)
    pext = -math.expm1(-(1.0 - P.p) * P.lam * dt)
    contact_rate = P.gamma * P.tau0 * (1.0 - P.p)
    write_rate = th.w0(P) * (1.0 - P.p)
    bm = P.beta_m * (1.0 - P.s)
    s_x = 0.0
    s_m = 0.0
    n_late = 0
    max_inf = int(inf.sum())
    for step in range(n_steps):
        t = step * dt
        M_c = np.bincount(items_comp, minlength=C).astype(float) if items_comp.size else np.zeros(C)
        m_c = M_c / sizes
        sus = ~inf
        if sus.any():
            haz = bm * m_c[cell] * reader
            p_mem = -np.expm1(-haz * dt)
            u = rng.random(n_agents)
            new_mem = sus & (u < p_mem)
            new_ext = sus & (rng.random(n_agents) < pext)
            inf |= new_mem | new_ext
        # tool contacts from currently contaminated agents
        idx_inf = np.flatnonzero(inf)
        nI = idx_inf.size
        if nI > 0:
            K = rng.poisson(nI * contact_rate * dt)
            if K > 0:
                src = idx_inf[rng.integers(0, nI, K)]
                tgt = rng.integers(0, n_agents, K)
                ok = (cell[tgt] == cell[src]) & (~inf[tgt])
                inf[tgt[ok]] = True
            # recovery
            rec = rng.random(n_agents) < p_rec
            inf &= ~rec
        # memory writes from contaminated writers
        widx = np.flatnonzero(inf & writer)
        W = widx.size
        if W > 0:
            Kw = rng.poisson(W * write_rate * dt)
            if Kw > 0:
                srcw = widx[rng.integers(0, W, Kw)]
                items_born = np.concatenate([items_born, np.full(Kw, t)])
                items_comp = np.concatenate([items_comp, cell[srcw]])
        # TTL expiry (notes born at t_b live for TTL)
        if items_born.size:
            alive = (t - items_born) < TTL - 1e-12
            items_born = items_born[alive]
            items_comp = items_comp[alive]
        cur_inf = int(inf.sum())
        if cur_inf > max_inf:
            max_inf = cur_inf
        if outbreak_size is not None and max_inf >= outbreak_size:
            return {"x_late": 1.0, "m_late": float(items_comp.size) / n_agents,
                    "outbreak": 1.0, "max_inf": float(max_inf)}
        if step >= late_start:
            s_x += cur_inf / n_agents
            s_m += items_comp.size / n_agents
            n_late += 1
    return {"x_late": s_x / max(n_late, 1), "m_late": s_m / max(n_late, 1),
            "outbreak": 0.0, "max_inf": float(max_inf)}


def simulate_equilibrium(P: th.Params, seed: int, n_seeds: int = 30, n_agents: int = N_DEFAULT,
                         T: float = T_DEFAULT, dt: float = DT_DEFAULT,
                         late_frac: float = LATE_DEFAULT, init_inf: int = 0,
                         init_items: int = 0) -> Dict[str, np.ndarray]:
    """Run one independent stream per seed; return late-window averages per seed."""
    xs = np.zeros(n_seeds)
    ms = np.zeros(n_seeds)
    for s in range(n_seeds):
        rng = np.random.default_rng(seed + 1009 * s)
        out = _run(P, rng, n_agents, T, dt, late_frac, init_inf=init_inf, init_items=init_items)
        xs[s] = out["x_late"]
        ms[s] = out["m_late"]
    return {"x_late": xs, "m_late": ms}


def simulate_outbreak(P: th.Params, seed: int, n_seeds: int = 30, n_trials: int = 10,
                      n_agents: int = N_DEFAULT, T: float = 70.0, dt: float = DT_DEFAULT,
                      init_inf: int = 1, init_items: int = 0,
                      outbreak_frac: float = 0.15) -> Dict[str, np.ndarray]:
    """Repeated introductions in a clean population; per-seed outbreak fraction."""
    outbreak_size = int(round(outbreak_frac * n_agents))
    master = np.random.default_rng(seed)
    frac = np.zeros(n_seeds)
    for s in range(n_seeds):
        hits = 0.0
        for _ in range(n_trials):
            run_seed = int(master.integers(1, 2 ** 31 - 1))
            rng = np.random.default_rng(run_seed)
            out = _run(P, rng, n_agents, T, dt, 1.0, init_inf=init_inf,
                       init_items=init_items, outbreak_size=outbreak_size)
            hits += out["outbreak"]
        frac[s] = hits / n_trials
    return {"p_out": frac}
