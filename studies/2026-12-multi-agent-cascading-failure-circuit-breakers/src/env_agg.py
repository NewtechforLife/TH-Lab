"""Environment A — aggregate-load simulator (numpy PCG64 streams).

The shared dependency is represented by its offered load alone: one slot delivers
Poisson(rho C) base requests, retries of a slot are drawn generation by generation
(geometric amplification within the slot), the failure probability is q(x) = q0 x^alpha
at the offered load x = total / C.  The other tasks of the study are also implemented
at the level of aggregate counts:

  fold       — within-slot retry generations against congestion feedback (optional cap R)
  res_drift  — synchronised periodic cohort with fixed or fresh Gaussian clock drift
  res_unif   — per-attempt uniform jitter, peak of retry wave n
  breaker    — Poisson-window detector of a two-state (normal / incident) Markov load
  cooldown   — memoryless cooldown probes after an incident (blocked healthy slots, probes)
  bulkhead   — B independent failure domains with a common-mode channel

Each condition runs N_SEEDS independent replications driven by one numpy Generator
seeded with the condition seed; every measurement is one value per replication.
"""

from __future__ import annotations

import math

import numpy as np

import theory as th

N_SEEDS = 30
C_AGG = 20000.0         # capacity in requests per slot (aggregate load unit)
X_CAP = 40.0            # offered load (x) treated as runaway
MAX_GEN = 80            # retry generations allowed before declaring runaway
K_ITER = 50             # noisy fixed-point iterates per slot
SLOTS = 70              # simulated slots per replication
BURN = 10               # slots discarded before measuring
A_WIN = 0.05            # per-window normal -> incident probability
B_WIN = 0.20            # per-window incident -> normal probability


def _q(P: th.Params, x: float) -> float:
    return min(1.0, P.q0 * (x ** P.alpha))


def _fold_one(rng: np.random.Generator, P: th.Params, rho: float, R: int,
              slots: int, burn: int) -> dict:
    """One replication of the within-slot retry equilibrium (stochastic fixed point).

    A slot draws A ~ Poisson(rho C) base requests.  Given the offered load x of the
    previous iterate, v = r q(x) is the retry probability of a failed attempt and the
    retry tree is drawn generation by generation (capped at R attempts, 0 = uncapped).
    K_ITER noisy iterates relax the load towards the stable equilibrium; a slot is a
    runaway when v reaches 1 or the offered load exceeds X_CAP.
    """
    xs = np.full(slots, np.nan)
    runaway = 0
    for t in range(slots):
        a = int(rng.poisson(rho * C_AGG))
        total = a
        ok = True
        for _it in range(K_ITER):
            v = P.r * _q(P, total / C_AGG)
            if v >= 1.0:
                ok = False
                break
            gen = a
            tot = a
            j = 1
            while gen > 0:
                if R and j > R - 1:
                    break
                if j > MAX_GEN:
                    ok = False
                    break
                gen = int(rng.binomial(gen, v))
                tot += gen
                j += 1
            if not ok:
                break
            total = tot
            if total > X_CAP * C_AGG:
                ok = False
                break
        if ok:
            xs[t] = total / C_AGG
        else:
            runaway += 1
    fine = xs[burn:]
    main = float(np.nanmean(fine)) if np.any(np.isfinite(fine)) else float("nan")
    return {"main": main, "runaway": runaway / slots}


def task_fold(P: th.Params, seed: int, n_seeds: int = N_SEEDS, R: int = 0,
              rho: float | None = None, slots: int = SLOTS, burn: int = BURN) -> dict:
    rng = np.random.default_rng(seed)
    rr = P.rho if rho is None else rho
    out = {"main": np.zeros(n_seeds), "runaway": np.zeros(n_seeds)}
    for i in range(n_seeds):
        rec = _fold_one(rng, P, rr, R, slots, burn)
        out["main"][i] = rec["main"]
        out["runaway"][i] = rec["runaway"]
    return out


def task_res_drift(P: th.Params, seed: int, n_seeds: int = N_SEEDS, wave: int | None = None,
                   drift: float | None = None, fresh: bool = False) -> dict:
    """Peak count in the nominal slot of cycle k, as a fraction of the cohort."""
    rng = np.random.default_rng(seed)
    k = int(P.wave if wave is None else wave)
    s = float(P.drift if drift is None else drift)
    n = int(round(P.n_cohort))
    if fresh:
        z = rng.standard_normal((n_seeds, k, n)).sum(axis=1) * s
    else:
        z = rng.standard_normal((n_seeds, n)) * (k * s)
    count = np.sum(np.abs(z) <= 0.5, axis=1).astype(float)
    return {"main": count / n}


def task_res_unif(P: th.Params, seed: int, n_seeds: int = N_SEEDS, J: int | None = None,
                  wave: int | None = None) -> dict:
    """Peak count of retry wave n under per-attempt uniform jitter J (fraction of cohort)."""
    rng = np.random.default_rng(seed)
    jj = int(P.jitter if J is None else J)
    n = int(P.wave if wave is None else wave)
    nn = int(round(P.n_cohort))
    if jj == 0:
        s = np.zeros((n_seeds, nn), dtype=int)
    else:
        s = rng.integers(0, jj + 1, size=(n_seeds, nn, n)).sum(axis=2)
    mode = (n * jj) // 2
    count = np.sum(s == mode, axis=1).astype(float)
    return {"main": count / nn}


def task_breaker(P: th.Params, seed: int, n_seeds: int = N_SEEDS, k: int | None = None,
                 blocks: int = 2000) -> dict:
    """Window detector: false-trip rate in normal blocks and miss rate in incident blocks."""
    rng = np.random.default_rng(seed)
    kk = int(P.k_trip if k is None else k)
    mu0, mu1 = th.mu0(P), th.mu1(P)
    pi_i = A_WIN / (A_WIN + B_WIN)
    alpha = np.zeros(n_seeds)
    miss = np.zeros(n_seeds)
    trip_any = np.zeros(n_seeds)
    for i in range(n_seeds):
        state = np.zeros(blocks, dtype=int)
        st = int(rng.random() < pi_i)
        for t in range(blocks):
            state[t] = st
            if st == 0:
                st = int(rng.random() < A_WIN)
            else:
                st = int(rng.random() >= B_WIN)
        counts = np.where(state == 1, rng.poisson(mu1, blocks), rng.poisson(mu0, blocks))
        trip = counts >= kk
        n0 = int(np.sum(state == 0))
        n1 = int(np.sum(state == 1))
        alpha[i] = float(np.sum(trip & (state == 0))) / n0
        miss[i] = float(np.sum((~trip) & (state == 1))) / n1
        trip_any[i] = float(np.mean(trip))
    return {"main": alpha, "miss": miss, "trip": trip_any}


def task_cooldown(P: th.Params, seed: int, n_seeds: int = N_SEEDS, c: float | None = None,
                  n_inc: int = 200) -> dict:
    """Memoryless cooldown probes: blocked healthy slots and probes per incident."""
    rng = np.random.default_rng(seed)
    cc = float(th.cooldown_rate_opt(P) if c is None else c)
    blocked = np.zeros(n_seeds)
    probes = np.zeros(n_seeds)
    for i in range(n_seeds):
        D = rng.geometric(P.b, size=n_inc)                 # incident length in slots
        nr_probes = rng.binomial(D, cc)
        resid = rng.geometric(cc, size=n_inc) - 1          # blocked healthy slots
        blocked[i] = float(np.mean(resid))
        probes[i] = float(np.mean(nr_probes))
    loss = P.v_val * blocked + P.c_p * probes
    return {"main": blocked, "probes": probes, "loss": loss}


def task_bulkhead(P: th.Params, seed: int, n_seeds: int = N_SEEDS, B: int | None = None,
                  epochs: int = 2000) -> dict:
    rng = np.random.default_rng(seed)
    bb = int(B)
    pf = np.zeros(n_seeds)
    for i in range(n_seeds):
        common = rng.random(epochs) < P.q_common
        dom = rng.random((epochs, bb)) < P.q_dom
        allfail = common | np.all(dom, axis=1)
        pf[i] = float(np.mean(allfail))
    loss = P.c_B * bb + P.H_b * pf
    return {"main": pf, "loss": loss}


TASKS = {"fold": task_fold, "res_drift": task_res_drift, "res_unif": task_res_unif,
         "breaker": task_breaker, "cooldown": task_cooldown, "bulkhead": task_bulkhead}


def condition_measurements(P: th.Params, hyper: dict, seed: int,
                           n_seeds: int = N_SEEDS) -> dict:
    task = hyper["task"]
    if task == "fold":
        return task_fold(P, seed, n_seeds=n_seeds, R=int(hyper.get("R", 0)),
                         rho=hyper.get("rho"))
    if task == "res_drift":
        return task_res_drift(P, seed, n_seeds=n_seeds, wave=hyper.get("wave"),
                              drift=hyper.get("drift"), fresh=bool(hyper.get("fresh", False)))
    if task == "res_unif":
        return task_res_unif(P, seed, n_seeds=n_seeds, J=hyper.get("J"),
                             wave=hyper.get("wave"))
    if task == "breaker":
        return task_breaker(P, seed, n_seeds=n_seeds, k=hyper.get("k"))
    if task == "cooldown":
        return task_cooldown(P, seed, n_seeds=n_seeds, c=hyper.get("c"))
    if task == "bulkhead":
        return task_bulkhead(P, seed, n_seeds=n_seeds, B=hyper.get("B"))
    raise KeyError(task)
