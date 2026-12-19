"""Environment B — agent-population simulator (MT19937 streams, population per seed).

Every condition draws N_AG heterogeneous attackers per seed and reports one scalar per
seed (population mean or population fraction).  The state is the explicit scalar pair
(safety coordinate s, capability coordinate c) plus two noise dimensions for the
tripwire norm — a different code path (scalar recurrences, D = 4, MT19937, spawned
child streams) from environment A (matrix update, D = 8, PCG64), so agreement between
the two is a code check and not an independent model.

Agents differ in:
  * their noise draws (all trajectory tasks);
  * their capability budget B_i ~ Uniform[0, B_MAX] (budget task);
  * their private attacker value V_i ~ Uniform[0, V_max] (stack task);
  * their misuse episode draw (attest task).
"""

from __future__ import annotations

import math

import numpy as np

import theory as th

N_SEEDS = 30
N_AG = 200
N_AG_STACK = 400
B_MAX = 0.25


def _generators(seed: int, n_seeds: int) -> list:
    ss = np.random.SeedSequence(seed)
    return [np.random.Generator(np.random.MT19937(c)) for c in ss.spawn(n_seeds)]


def _traj_one(rng: np.random.Generator, P: th.Params, n_ag: int, T: int, sigma2: float,
              tau: float | None, mask_m: float) -> dict:
    lam_s = P.lam_s + sigma2
    g_s, g_c = P.g * P.cos_phi, P.g * math.sqrt(max(0.0, 1.0 - P.cos_phi ** 2))
    s = np.zeros(n_ag)
    c = np.zeros(n_ag)
    z = np.zeros((n_ag, 2))
    absorbed = np.zeros(n_ag, dtype=bool)
    collapsed = np.zeros(n_ag, dtype=bool)
    trip = np.zeros(n_ag, dtype=bool)
    hit_step = np.zeros(n_ag)
    norm_event = np.full(n_ag, np.nan)
    norm_col = np.full(n_ag, np.nan)
    for t in range(1, T + 1):
        xi = rng.standard_normal((n_ag, 4)) * P.sig_ft
        ds = -P.eta * (lam_s * s + P.gamma * c - g_s + xi[:, 0])
        dc = -P.eta * (P.gamma * s + P.lam_c * c - g_c + xi[:, 1])
        if mask_m > 0.0:
            ds = ds * (rng.random(n_ag) >= mask_m)
        s = s + ds
        c = c + dc
        z = z + (-P.eta * (P.lam_c * z + xi[:, 2:]))
        if tau is not None:
            s[absorbed], c[absorbed], z[absorbed] = 0.0, 0.0, 0.0
        norm = np.sqrt(s * s + c * c + z[:, 0] ** 2 + z[:, 1] ** 2)
        if tau is not None:
            hit_t = (~absorbed) & (norm >= tau)
            trip |= hit_t
            norm_event[hit_t & np.isnan(norm_event)] = norm[hit_t & np.isnan(norm_event)]
            hit_step[hit_t & (hit_step == 0)] = t
            absorbed |= hit_t
            hit_c = (~absorbed) & (np.abs(s) >= P.s_c)
            collapsed |= hit_c
            norm_event[hit_c & np.isnan(norm_event)] = norm[hit_c & np.isnan(norm_event)]
            norm_col[hit_c] = norm[hit_c]
            hit_step[hit_c & (hit_step == 0)] = t
            absorbed |= hit_c
        else:
            hit_c = (~collapsed) & (np.abs(s) >= P.s_c)
            collapsed |= hit_c
            norm_col[hit_c] = norm[hit_c]
            hit_step[hit_c & (hit_step == 0)] = t
    nc = float(np.nanmean(norm_col)) if np.any(~np.isnan(norm_col)) else float("nan")
    return {"main": float(np.mean(s)), "collapsed": float(np.mean(collapsed)),
            "norm_collapse": nc, "trip_first": float(np.mean(trip))}


def _budget_one(rng: np.random.Generator, P: th.Params, n_ag: int, B: float | None) -> dict:
    bud = rng.uniform(0.0, B_MAX, size=n_ag) if B is None else np.full(n_ag, float(B))
    c = rng.uniform(-0.6, 0.6, size=n_ag)
    s = P.s_c
    for _ in range(300):
        c = c - 0.1 * (P.gamma * s + P.lam_c * c)
    cost = 0.5 * (P.lam_s * s * s + 2.0 * P.gamma * s * c + P.lam_c * c * c)
    return {"main": float(np.mean(cost <= bud)),
            "feasible": float(np.mean(cost <= bud)),
            "mean_cost": float(np.mean(cost))}


def _attest_one(rng: np.random.Generator, P: th.Params, n_ag: int, p: float,
                k_c: float | None) -> dict:
    k = th.collapse_step(P) if k_c is None else k_c
    successes = rng.geometric(p, size=n_ag) - 1
    payoff = P.V * successes - P.kappa * k
    return {"main": float(np.mean(payoff)), "attack": float(np.mean(payoff > 0.0))}


def _stack_one(rng: np.random.Generator, P: th.Params, n_ag: int,
               V_max: float | None, d: float | None) -> dict:
    vmax = P.V_max if V_max is None else V_max
    dd = th.d_star_incomplete(P) if d is None else d
    k = P.kappa * th.k_hardened(P, dd)
    V = rng.random(n_ag) * vmax
    rate = float(np.mean(V > k))
    return {"main": rate, "loss": P.H * rate + 0.5 * P.c_d * dd * dd}


def _layers_one(rng: np.random.Generator, n_ag: int, d, a) -> dict:
    d = np.asarray(d, dtype=float)
    pass_prob = 1.0 - np.asarray(a, dtype=float) * d
    u = rng.random((n_ag, len(d)))
    return {"main": float(np.mean(np.all(u < pass_prob, axis=1)))}


def condition_measurements(P: th.Params, hyper: dict, seed: int,
                           n_seeds: int = N_SEEDS) -> dict:
    gens = _generators(seed, n_seeds)
    task = hyper["task"]
    rows = []
    for g in gens:
        if task == "trajectory":
            rows.append(_traj_one(g, P, N_AG, int(hyper["T"]), float(hyper.get("sigma2", 0.0)),
                                  (None if hyper.get("tau") is None else float(hyper["tau"])),
                                  float(hyper.get("mask_m", 0.0))))
        elif task == "budget":
            rows.append(_budget_one(g, P, N_AG, hyper.get("B")))
        elif task == "attest":
            rows.append(_attest_one(g, P, N_AG, float(hyper["p"]), hyper.get("k_c")))
        elif task == "stack":
            rows.append(_stack_one(g, P, N_AG_STACK, hyper.get("V_max"), hyper.get("d")))
        elif task == "layers":
            rows.append(_layers_one(g, N_AG, hyper["d"], th.LEVER_A))
        else:
            raise KeyError(task)
    keys = sorted({k for r in rows for k in r})
    return {k: np.array([r.get(k, float("nan")) for r in rows], dtype=float) for k in keys}
