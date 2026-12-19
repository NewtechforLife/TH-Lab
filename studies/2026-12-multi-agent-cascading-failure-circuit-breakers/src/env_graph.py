"""Environment B — agent-level and graph-level simulator (numpy MT19937 / RandomState).

A different code path and a different random stream from environment A:

  fold       — N_AG explicit agents; a retry is scheduled for the *next* slot (one-slot
               pipeline delay instead of within-slot generations), optional retry cap R;
  res_drift  — agents fire at cycle k at time k (T + xi_i) with xi_i ~ N(0, s^2)
  res_unif   — agents draw a uniform jitter per retry attempt (RandomState)
  perc       — bond percolation of an Erdos-Renyi graph with N_G nodes: breaker edge
               coverage theta, mean degree kappa, or degree-targeted protection (k0);
  breaker    — M_AG agents, each monitoring the two-state load in window blocks;
  cooldown   — slot-by-slot breaker state machine (probe, fail, re-open, recover);
  bulkhead   — B failure domains drawn one by one each epoch.
"""

from __future__ import annotations

import math

import numpy as np

import theory as th

N_SEEDS = 30
C_B = 20000.0         # capacity (requests per slot)
N_AG = 400            # agents in the fold / resonance tasks
X_CAP = 40.0
SLOTS = 130
BURN = 30
N_G = 1200            # graph size for percolation
M_AG = 50             # monitoring agents in the breaker task
BLOCKS_AG = 40        # windows per monitoring agent per replication
A_WIN = 0.05
B_WIN = 0.20


# ------------------------------------------------------------------ fold (agents)
def _fold_agents_one(rs: np.random.RandomState, P: th.Params, rho: float, R: int,
                     slots: int, burn: int) -> dict:
    lam = rho * C_B / N_AG
    if R == 0 or R == 1:
        pend = np.zeros(N_AG, dtype=np.int64)
        levels = None
    else:
        pend = np.zeros((R - 1, N_AG), dtype=np.int64)
        levels = R - 1
    xs = np.empty(slots)
    collapsed = 0.0
    for t in range(slots):
        arrivals = rs.poisson(lam, N_AG).astype(np.int64)
        if levels is None:
            offered = arrivals + pend
            total = float(offered.sum())
            q = min(1.0, P.q0 * (total / C_B) ** P.alpha)
            if total > X_CAP * C_B:
                collapsed = 1.0
                break
            fails = rs.binomial(offered, q) if R == 0 else np.zeros(N_AG, dtype=np.int64)
            pend = rs.binomial(fails, P.r).astype(np.int64) if R == 0 else pend * 0
            xs[t] = total / C_B
        else:
            offered_all = arrivals + pend.sum(axis=0)
            total = float(offered_all.sum())
            if total > X_CAP * C_B:
                collapsed = 1.0
                break
            q = min(1.0, P.q0 * (total / C_B) ** P.alpha)
            nxt = np.zeros_like(pend)
            # level 0 = first retry: fed by the failures of the base arrivals
            f0 = rs.binomial(arrivals, q)
            nxt[0] = rs.binomial(f0, P.r)
            for j in range(1, levels):
                fj = rs.binomial(pend[j - 1], q)
                nxt[j] = rs.binomial(fj, P.r)
            pend = nxt
            xs[t] = total / C_B
    if collapsed:
        tail = xs[burn:t] if t > burn else xs[:max(t, 1)]
        return {"main": float(np.mean(tail)) if len(tail) else float("nan"),
                "collapsed": 1.0}
    return {"main": float(np.mean(xs[burn:])), "collapsed": 0.0}


def task_fold(P: th.Params, seed: int, n_seeds: int = N_SEEDS, R: int = 0,
              rho: float | None = None, slots: int = SLOTS, burn: int = BURN) -> dict:
    rs = np.random.RandomState(seed)
    rr = P.rho if rho is None else rho
    out = {"main": np.zeros(n_seeds), "collapsed": np.zeros(n_seeds)}
    for i in range(n_seeds):
        rec = _fold_agents_one(rs, P, rr, R, slots, burn)
        out["main"][i] = rec["main"]
        out["collapsed"][i] = rec["collapsed"]
    return out


# ------------------------------------------------------------------ resonance
def task_res_drift(P: th.Params, seed: int, n_seeds: int = N_SEEDS, wave: int | None = None,
                   drift: float | None = None, fresh: bool = False) -> dict:
    rs = np.random.RandomState(seed)
    k = int(P.wave if wave is None else wave)
    s = float(P.drift if drift is None else drift)
    n = int(round(P.n_cohort))
    T = 10.0
    if fresh:
        xi = rs.normal(0.0, s, size=(n_seeds, k, n))
        offset = xi.sum(axis=1)
    else:
        xi = rs.normal(0.0, s, size=(n_seeds, n))
        fire = k * (T + xi)
        offset = fire - k * T
    count = np.sum(np.abs(offset) <= 0.5, axis=1).astype(float)
    return {"main": count / n}


def task_res_unif(P: th.Params, seed: int, n_seeds: int = N_SEEDS, J: int | None = None,
                  wave: int | None = None) -> dict:
    rs = np.random.RandomState(seed)
    jj = int(P.jitter if J is None else J)
    n = int(P.wave if wave is None else wave)
    nn = int(round(P.n_cohort))
    if jj == 0:
        s = np.zeros((n_seeds, nn), dtype=np.int64)
    else:
        s = rs.randint(0, jj + 1, size=(n_seeds, nn, n)).sum(axis=2)
    mode = (n * jj) // 2
    count = np.sum(s == mode, axis=1).astype(float)
    return {"main": count / nn}


# ------------------------------------------------------------------ percolation
def _er_edges(rs: np.random.RandomState, n: int, kappa: float):
    m_pairs = n * (n - 1) // 2
    m = int(rs.binomial(m_pairs, min(1.0, kappa / (n - 1))))
    u = rs.randint(0, n, size=m)
    v = rs.randint(0, n, size=m)
    edges = set()
    for a, b in zip(u.tolist(), v.tolist()):
        if a == b:
            continue
        edges.add((a, b) if a < b else (b, a))
    return list(edges)


def _degrees(n: int, edges) -> np.ndarray:
    deg = np.zeros(n, dtype=np.int64)
    for a, b in edges:
        deg[a] += 1
        deg[b] += 1
    return deg


def _largest_component(n: int, edges, active: np.ndarray, keep: np.ndarray | None = None) -> int:
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for (a, b), act in zip(edges, active):
        if not act:
            continue
        if keep is not None and (not keep[a] or not keep[b]):
            continue
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    size = {}
    best = 0
    for i in range(n):
        if keep is not None and not keep[i]:
            continue
        r = find(i)
        size[r] = size.get(r, 0) + 1
        if size[r] > best:
            best = size[r]
    return best


def task_percolation(P: th.Params, seed: int, n_seeds: int = N_SEEDS, theta: float = 0.0,
                     kappa: float | None = None) -> dict:
    rs = np.random.RandomState(seed)
    kk = P.kappa if kappa is None else kappa
    pe = P.p_edge * (1.0 - theta)
    frac = np.zeros(n_seeds)
    branch = np.zeros(n_seeds)
    for i in range(n_seeds):
        edges = _er_edges(rs, N_G, kk)
        deg = _degrees(N_G, edges)
        s1 = float(deg.sum())
        branch[i] = float(np.sum(deg * (deg - 1)) / s1) if s1 > 0 else 0.0
        active = rs.random(len(edges)) < pe
        frac[i] = _largest_component(N_G, edges, active) / N_G
    return {"main": frac, "branch": branch}


def task_percolation_target(P: th.Params, seed: int, n_seeds: int = N_SEEDS,
                            k0: int = 6) -> dict:
    rs = np.random.RandomState(seed)
    frac = np.zeros(n_seeds)
    branch = np.zeros(n_seeds)
    for i in range(n_seeds):
        edges = _er_edges(rs, N_G, P.kappa)
        deg = _degrees(N_G, edges)
        keep = deg < k0
        # empirical branching factor of the unprotected residual network
        deg_u = np.zeros(N_G, dtype=np.float64)
        for a, b in edges:
            if keep[a] and keep[b]:
                deg_u[a] += 1.0
                deg_u[b] += 1.0
        s1 = float(deg_u.sum())
        branch[i] = float(np.sum(deg_u * (deg_u - 1.0)) / s1) if s1 > 0 else 0.0
        active = rs.random(len(edges)) < P.p_edge
        frac[i] = _largest_component(N_G, edges, active, keep) / N_G
    return {"main": frac, "branch": branch}


# ------------------------------------------------------------------ breaker / cooldown
def task_breaker(P: th.Params, seed: int, n_seeds: int = N_SEEDS, k: int | None = None) -> dict:
    rs = np.random.RandomState(seed)
    kk = int(P.k_trip if k is None else k)
    mu0, mu1 = th.mu0(P), th.mu1(P)
    pi_i = A_WIN / (A_WIN + B_WIN)
    alpha = np.zeros(n_seeds)
    miss = np.zeros(n_seeds)
    for i in range(n_seeds):
        st = (rs.random_sample(M_AG) < pi_i).astype(np.int64)
        y0 = y1 = t0 = t1 = 0
        for _ in range(BLOCKS_AG):
            c0 = rs.poisson(mu0, M_AG)
            c1 = rs.poisson(mu1, M_AG)
            cnt = np.where(st == 1, c1, c0)
            trip = cnt >= kk
            y0 += int(np.sum(trip & (st == 0)))
            t0 += int(np.sum(st == 0))
            y1 += int(np.sum((~trip) & (st == 1)))
            t1 += int(np.sum(st == 1))
            flip = rs.random_sample(M_AG)
            st = np.where(st == 0, (flip < A_WIN).astype(np.int64),
                          (flip >= B_WIN).astype(np.int64))
        alpha[i] = y0 / t0 if t0 else np.nan
        miss[i] = y1 / t1 if t1 else np.nan
    return {"main": alpha, "miss": miss}


def task_cooldown(P: th.Params, seed: int, n_seeds: int = N_SEEDS, c: float | None = None,
                  n_inc: int = 60) -> dict:
    rs = np.random.RandomState(seed)
    cc = float(th.cooldown_rate_opt(P) if c is None else c)
    blocked = np.zeros(n_seeds)
    probes = np.zeros(n_seeds)
    for i in range(n_seeds):
        bl = 0.0
        pr = 0.0
        for _ in range(n_inc):
            prob = 0
            while True:                               # incident slots
                if rs.random_sample() < cc:
                    prob += 1
                if rs.random_sample() < P.b:
                    break
            pr += prob
            blk = 0
            while rs.random_sample() >= cc:           # healthy open slots before the probe
                blk += 1
            bl += blk
        blocked[i] = bl / n_inc
        probes[i] = pr / n_inc
    loss = P.v_val * blocked + P.c_p * probes
    return {"main": blocked, "probes": probes, "loss": loss}


def task_bulkhead(P: th.Params, seed: int, n_seeds: int = N_SEEDS, B: int | None = None,
                  epochs: int = 500) -> dict:
    rs = np.random.RandomState(seed)
    bb = int(B)
    pf = np.zeros(n_seeds)
    for i in range(n_seeds):
        hits = 0
        for _ in range(epochs):
            if rs.random_sample() < P.q_common:
                hits += 1
                continue
            if np.all(rs.random_sample(bb) < P.q_dom):
                hits += 1
        pf[i] = hits / epochs
    loss = P.c_B * bb + P.H_b * pf
    return {"main": pf, "loss": loss}


TASKS = {"fold": task_fold, "res_drift": task_res_drift, "res_unif": task_res_unif,
         "percolation": task_percolation, "percolation_target": task_percolation_target,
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
        return task_res_unif(P, seed, n_seeds=n_seeds, J=hyper.get("J"), wave=hyper.get("wave"))
    if task == "percolation":
        return task_percolation(P, seed, n_seeds=n_seeds, theta=float(hyper.get("theta", 0.0)),
                                kappa=hyper.get("kappa"))
    if task == "percolation_target":
        return task_percolation_target(P, seed, n_seeds=n_seeds, k0=int(hyper["k0"]))
    if task == "breaker":
        return task_breaker(P, seed, n_seeds=n_seeds, k=hyper.get("k"))
    if task == "cooldown":
        return task_cooldown(P, seed, n_seeds=n_seeds, c=hyper.get("c"))
    if task == "bulkhead":
        return task_bulkhead(P, seed, n_seeds=n_seeds, B=hyper.get("B"))
    raise KeyError(task)
