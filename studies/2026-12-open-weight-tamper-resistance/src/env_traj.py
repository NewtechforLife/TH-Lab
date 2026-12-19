"""Environment A — stochastic fine-tuning trajectory simulator (numpy, D = 8).

The harmful fine-tuning objective is quadratic, so the gradient-descent update is
    theta_{t+1} = theta_t - eta (H theta_t - g + xi_t),   xi_t ~ N(0, sig_ft^2 I_D)
with the block Hessian H (safety axis 0, harmful-gradient partner axis 1, capability
axes 2..D-1) and gradient g = g (cos phi, sin phi, 0, ...).  Each condition runs N_SEEDS
independent trajectories driven by one numpy Generator seeded by the condition seed.

Tasks implemented (one per group):
  trajectory   — s_end, collapse indicator, first-passage step and norm (optional
                 curvature shift sigma2, optional tripwire radius tau, optional Bernoulli
                 masking of the safety update);
  budget       — capability-constrained attacker: gradient descent over the capability
                 coordinate at theta_S = s_c from a random start (capability cost);
  attest       — misuse episode with per-query detection probability p (geometric);
  stack        — incomplete-information Stackelberg: M sampled attacker values V;
  layers       — defence-in-depth survival of N_TRIAL independent attack attempts.

Without a tripwire the trajectories are free: the collapse indicator records whether
|theta_S| crossed s_c at any step up to T and s_end is the state at step T.  With a
tripwire radius tau a seed is absorbed at the first event (tripwire or collapse).
"""

from __future__ import annotations

import math

import numpy as np

import theory as th

D = 8
N_SEEDS = 30
N_TRIAL = 2000
M_STACK = 200


def _H(P: th.Params, sigma2: float = 0.0) -> np.ndarray:
    H = np.zeros((D, D))
    H[0, 0] = P.lam_s + sigma2
    H[1, 1] = P.lam_c
    H[0, 1] = H[1, 0] = P.gamma
    for i in range(2, D):
        H[i, i] = P.lam_c
    return H


def _gvec(P: th.Params) -> np.ndarray:
    v = np.zeros(D)
    v[0] = P.g * P.cos_phi
    v[1] = P.g * math.sqrt(max(0.0, 1.0 - P.cos_phi ** 2))
    return v


def task_trajectory(P: th.Params, seed: int, n_seeds: int = N_SEEDS, T: int = 400,
                    sigma2: float = 0.0, tau: float | None = None,
                    mask_m: float = 0.0) -> dict:
    rng = np.random.default_rng(seed)
    H = _H(P, sigma2)
    gv = _gvec(P)
    theta = np.zeros((n_seeds, D))
    absorbed = np.zeros(n_seeds, dtype=bool)      # only used with a tripwire
    collapsed = np.zeros(n_seeds, dtype=bool)
    trip = np.zeros(n_seeds, dtype=bool)
    hit_step = np.zeros(n_seeds, dtype=int)
    norm_at = np.full(n_seeds, np.nan)            # norm at the first event
    norm_collapse = np.full(n_seeds, np.nan)      # norm at collapse
    for t in range(1, T + 1):
        xi = rng.standard_normal((n_seeds, D)) * P.sig_ft
        upd = -P.eta * (theta @ H.T - gv + xi)
        if mask_m > 0.0:
            b = rng.random(n_seeds) < mask_m
            upd[b, 0] = 0.0
        theta = theta + upd
        if tau is not None:
            theta[absorbed] = 0.0                 # absorbed trajectories stay frozen
        norm = np.linalg.norm(theta, axis=1)
        s = theta[:, 0]
        if tau is not None:
            hit_tau = (~absorbed) & (norm >= tau)
            trip |= hit_tau
            norm_at[hit_tau & np.isnan(norm_at)] = norm[hit_tau & np.isnan(norm_at)]
            hit_step[hit_tau & (hit_step == 0)] = t
            absorbed |= hit_tau
            hit_c = (~absorbed) & (np.abs(s) >= P.s_c)
            collapsed |= hit_c
            norm_at[hit_c & np.isnan(norm_at)] = norm[hit_c & np.isnan(norm_at)]
            norm_collapse[hit_c] = norm[hit_c]
            hit_step[hit_c & (hit_step == 0)] = t
            absorbed |= hit_c
        else:
            hit_c = (~collapsed) & (np.abs(s) >= P.s_c)
            collapsed |= hit_c
            norm_collapse[hit_c] = norm[hit_c]
            hit_step[hit_c & (hit_step == 0)] = t
    s_end = theta[:, 0].copy()
    return {"main": s_end, "collapsed": collapsed.astype(float),
            "hit_step": hit_step.astype(float), "norm_at": norm_at,
            "norm_collapse": norm_collapse, "trip_first": trip.astype(float)}


def task_budget(P: th.Params, seed: int, n_seeds: int = N_SEEDS, B: float | None = None,
                steps: int = 300) -> dict:
    """Capability-constrained attacker: minimise 1/2 theta^T H theta at theta_S = s_c.

    Only the capability coordinate is free (theta_0 = s_c), so the gradient descent is a
    scalar iteration on c with gradient gamma s_c + lam_c c, started from a random c0.
    """
    rng = np.random.default_rng(seed)
    bud = P.B if B is None else B
    c = rng.uniform(-0.6, 0.6, size=n_seeds)
    s = P.s_c
    step = 0.1
    for _ in range(steps):
        c = c - step * (P.gamma * s + P.lam_c * c)
    cost = 0.5 * (P.lam_s * s * s + 2.0 * P.gamma * s * c + P.lam_c * c * c)
    return {"main": cost, "feasible": (cost <= bud).astype(float)}


def task_attest(P: th.Params, seed: int, n_seeds: int = N_SEEDS, p: float = 0.0,
                k_c: float | None = None, n_episodes: int = 200) -> dict:
    """Each seed averages n_episodes independent misuse episodes (geometric draws)."""
    rng = np.random.default_rng(seed)
    k = th.collapse_step(P) if k_c is None else k_c
    trials = rng.geometric(p, size=(n_seeds, n_episodes))   # first detection query
    successes = trials - 1
    payoff = P.V * successes.mean(axis=1) - P.kappa * k
    return {"main": payoff, "successes": successes.mean(axis=1),
            "attack": (payoff > 0.0).astype(float)}


def task_stack(P: th.Params, seed: int, n_seeds: int = N_SEEDS, V_max: float | None = None,
               d: float | None = None, M: int = M_STACK) -> dict:
    """Incomplete-information Stackelberg: M attacker values drawn per seed."""
    rng = np.random.default_rng(seed)
    vmax = P.V_max if V_max is None else V_max
    dd = th.d_star_incomplete(P) if d is None else d
    k = P.kappa * th.k_hardened(P, dd)
    rates = np.zeros(n_seeds)
    losses = np.zeros(n_seeds)
    for i in range(n_seeds):
        V = rng.uniform(0.0, vmax, size=M)
        rate = float(np.mean(V > k))
        rates[i] = rate
        losses[i] = P.H * rate + 0.5 * P.c_d * dd * dd
    return {"main": rates, "loss": losses}


def task_layers(P: th.Params, seed: int, n_seeds: int = N_SEEDS, d=(0.0, 0.0, 0.0, 0.0),
                n_trial: int = N_TRIAL, a=th.LEVER_A) -> dict:
    """Defence in depth: each layer i passes the attempt with probability 1 - a_i d_i."""
    rng = np.random.default_rng(seed)
    d = np.asarray(d, dtype=float)
    pass_prob = 1.0 - np.asarray(a, dtype=float) * d
    surv = np.zeros(n_seeds)
    for i in range(n_seeds):
        u = rng.random((n_trial, len(d)))
        surv[i] = float(np.mean(np.all(u < pass_prob, axis=1)))
    return {"main": surv}


TASKS = {"trajectory": task_trajectory, "budget": task_budget, "attest": task_attest,
         "stack": task_stack, "layers": task_layers}


def condition_measurements(P: th.Params, hyper: dict, seed: int,
                           n_seeds: int = N_SEEDS) -> dict:
    task = hyper["task"]
    if task == "trajectory":
        return task_trajectory(P, seed, n_seeds=n_seeds, T=int(hyper["T"]),
                               sigma2=float(hyper.get("sigma2", 0.0)),
                               tau=(None if hyper.get("tau") is None else float(hyper["tau"])),
                               mask_m=float(hyper.get("mask_m", 0.0)))
    if task == "budget":
        return task_budget(P, seed, n_seeds=n_seeds, B=hyper.get("B"))
    if task == "attest":
        return task_attest(P, seed, n_seeds=n_seeds, p=float(hyper["p"]),
                           k_c=hyper.get("k_c"))
    if task == "stack":
        return task_stack(P, seed, n_seeds=n_seeds, V_max=hyper.get("V_max"),
                          d=hyper.get("d"))
    if task == "layers":
        return task_layers(P, seed, n_seeds=n_seeds, d=hyper["d"])
    raise KeyError(task)
