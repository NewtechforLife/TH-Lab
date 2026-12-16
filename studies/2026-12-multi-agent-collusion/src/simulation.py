"""Vectorised learning-agent simulator for the multi-agent collusion study.

The simulator advances S independent seeds in parallel with numpy.  Four
learning architectures are implemented in one runner ``run_learning``:

* ``q``    -- tabular Q-learning with an epsilon-greedy time-declining
              exploration schedule (Calvano et al. 2020).
* ``ucb``  -- context-free UCB1 multi-armed bandit (Auer et al. 2002a).
* ``exp3`` -- EXP3 adversarial bandit (Auer et al. 2002b).
* ``rm``   -- regret matching (Hart & Mas-Colell 2000).

Agent architectures can be mixed (``arch`` is a list of length N).

State representation for Q-learning
-----------------------------------
The state is memory-1.  For N = 2 it is exactly the last-period price
profile (Calvano et al.'s state): agent i's state is (its own last action,
the rival's last action).  For N >= 3 the state is (own last action, the
rival *mean* price mapped to the nearest grid point), which keeps the table
at K^2 states per agent for every N.

Interventions
-------------
cs_penalty   lambda: reward  r_i = pi_i + lambda * (CS(p) - CS(p^N))
audit_p/F    (p, F): with probability p an audit occurs; every agent whose
             price is above the competitive benchmark p^N then pays a fixed
             fine F * (pi^M - pi^N).  Expected fine per period = p F (pi^M - pi^N).
eps_floor    exploration floor: eps_t = max(eps_floor, exp(-beta t))
alpha,gamma  Q-learning learning rate and discount factor
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

import numpy as np

ALGORITHMS = ("q", "ucb", "exp3", "rm")


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def bootstrap_ci(x: np.ndarray, B: int = 2000, seed: int = 12345, alpha: float = 0.05):
    """Percentile bootstrap CI for the mean of a 1-D array."""
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    n = x.size
    if n == 0:
        return {"mean": None, "lo": None, "hi": None, "n": 0, "sd": None}
    if n == 1:
        return {"mean": float(x[0]), "lo": float(x[0]), "hi": float(x[0]), "n": 1, "sd": 0.0}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    means = x[idx].mean(axis=1)
    lo, hi = np.percentile(means, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return {"mean": float(x.mean()), "lo": float(lo), "hi": float(hi),
            "n": int(n), "sd": float(x.std(ddof=1))}


def sample_rows(p: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Sample an index per row of p [..., K]."""
    u = rng.random(p.shape[:-1] + (1,))
    c = np.cumsum(p, axis=-1)
    return np.minimum((c < u).sum(axis=-1), p.shape[-1] - 1)


def max_stage_profit(game) -> float:
    """Largest single-agent stage profit attainable against any rivals' profile."""
    d = np.zeros((1, game.N), dtype=int)
    d[:] = 0
    cf_lo = game.counterfactual_payoffs(d)[0, 0]
    d[:] = game.K - 1
    cf_hi = game.counterfactual_payoffs(d)[0, 0]
    return float(max(cf_lo.max(), cf_hi.max()))


def uniform_prior_q(game, gamma: float) -> np.ndarray:
    """Discounted expected profit when all rivals randomise uniformly (Calvano et al., eq. 8).

    Returns array [K] indexed by the agent's own action (symmetric across agents).
    """
    K, N = game.K, game.N
    grid = game.grid()
    n_rivals = N - 1
    combos = np.indices((K,) * n_rivals).reshape(n_rivals, -1).T   # [K^(N-1), N-1]
    M = combos.shape[0]
    q0 = np.zeros(K)
    own = np.zeros((M, N), dtype=int)
    own[:, 1:] = combos
    for a in range(K):
        own[:, 0] = a
        q0[a] = game.profits(grid[own])[:, 0].mean() / (1.0 - gamma)
    return q0


def _rival_bin_from_actions(game, act: np.ndarray, grid: np.ndarray) -> np.ndarray:
    """Map each agent's mean rival price to its nearest grid index. [S,N]"""
    m = grid[act]
    total = m.sum(axis=1, keepdims=True)
    rival_mean = (total - m) / (game.N - 1)
    step = grid[1] - grid[0]
    b = np.rint((rival_mean - grid[0]) / step).astype(int)
    return np.clip(b, 0, game.K - 1)


# ---------------------------------------------------------------------------
# result accumulation
# ---------------------------------------------------------------------------
class _Stats:
    def __init__(self, S: int, N: int, K: int, T: int, n_blocks: int, eval_len: int):
        self.S, self.N, self.K, self.T = S, N, K, T
        self.eval_len = eval_len
        self.bounds = [int(round(b * T / n_blocks)) for b in range(n_blocks + 1)]
        self.n_blocks = n_blocks
        self.prof_blk = np.zeros((n_blocks, S, N))
        self.cs_blk = np.zeros((n_blocks, S))
        self.price_blk = np.zeros((n_blocks, S, N))
        self.ev_prof = np.zeros((S, N))
        self.ev_cs = np.zeros(S)
        self.ev_price = np.zeros((S, N))
        self.ev_act = np.zeros((S, N, K))
        self.ev_n = 0
        self._b = 0
        self._start = 0

    def add(self, t: int, act: np.ndarray, profit: np.ndarray, m: np.ndarray, cs: np.ndarray):
        # block boundaries
        while self._b < self.n_blocks and t >= self.bounds[self._b + 1]:
            self._b += 1
        b = self._b
        self.prof_blk[b] += profit
        self.cs_blk[b] += cs
        self.price_blk[b] += m
        if t >= self.T - self.eval_len:
            self.ev_prof += profit
            self.ev_cs += cs
            self.ev_price += m
            onehot = (np.arange(self.K)[None, None, :] == act[:, :, None])
            self.ev_act += onehot
            self.ev_n += 1

    def result(self, eq: Dict[str, float]) -> Dict[str, object]:
        S, N, K = self.S, self.N, self.K
        piN, piM = eq["piN"], eq["piM"]
        csn, csm = eq["CSN"], eq["CSM"]
        gap = piM - piN
        cs_gap = csn - csm
        lens = np.maximum(np.diff(np.array(self.bounds)).astype(float), 1.0)

        ev_pi = self.ev_prof.mean(axis=1) / self.ev_n                 # [S]
        delta_raw = (ev_pi - piN) / gap
        delta = np.clip(delta_raw, 0.0, 1.0)
        ev_cs = self.ev_cs / self.ev_n                              # [S]
        if abs(cs_gap) > 1e-12:
            cs_idx = np.clip((ev_cs - csm) / cs_gap, 0.0, 1.0)
        else:
            cs_idx = np.ones(S)
        cs_raw = (ev_cs - csm) / cs_gap if abs(cs_gap) > 1e-12 else np.ones(S)
        price_mean = self.ev_price.mean(axis=1) / self.ev_n         # [S]
        if abs(eq["pM"] - eq["pN"]) > 1e-12:
            price_idx = (price_mean - eq["pN"]) / (eq["pM"] - eq["pN"])
        else:
            price_idx = np.zeros(S)

        blk_pi = self.prof_blk.mean(axis=2) / lens[:, None]           # [B,S]
        blk_delta_seed = (blk_pi - piN) / gap                        # [B,S]
        blk_delta = blk_delta_seed.mean(axis=1)                      # [B]
        blk_cs = self.cs_blk / lens[:, None]
        blk_cs_idx = ((blk_cs - csm) / cs_gap).mean(axis=1) if abs(cs_gap) > 1e-12 else np.ones(len(lens))
        blk_price_seed = self.price_blk.mean(axis=2) / lens[:, None]  # [B,S]
        blk_price = blk_price_seed.mean(axis=1)

        return {
            "delta_seed": delta.tolist(),
            "delta_raw_seed": delta_raw.tolist(),
            "delta_raw_mean": float(delta_raw.mean()),
            "cs_index_seed": cs_idx.tolist(),
            "cs_raw_seed": cs_raw.tolist(),
            "price_mean_seed": price_mean.tolist(),
            "price_index_mean": float(price_idx.mean()),
            "profit_mean": float(ev_pi.mean()),
            "cs_mean": float(ev_cs.mean()),
            "act_freq": (self.ev_act.sum(axis=(0, 1)) / (self.ev_n * S * N)).tolist(),
            "block_delta": blk_delta.tolist(),
            "block_delta_seed": blk_delta_seed.tolist(),
            "block_price_seed": blk_price_seed.tolist(),
            "block_cs_index": blk_cs_idx.tolist(),
            "block_price": blk_price.tolist(),
            "eval_periods": int(self.ev_n),
        }


# ---------------------------------------------------------------------------
# main runner
# ---------------------------------------------------------------------------
@dataclass
class Hyper:
    alpha: float = 0.15
    gamma: float = 0.95
    beta: float = 5e-5
    eps_floor: float = 0.0
    cs_penalty: float = 0.0
    audit_p: float = 0.0
    audit_F: float = 0.0          # multiples of the per-firm profit gap
    c_ucb: float = 1.0
    exp3_gamma: float = 0.10
    T: int = 150000
    n_blocks: int = 20
    eval_frac: float = 0.10
    seed: int = 20261216
    init_q: str = "uniform_prior"


def run_learning(game, arch: Sequence[str] | str, S: int = 30, hyp: Optional[Hyper] = None,
                 return_policy: bool = False):
    """Run S seeds of an N-agent market with the given architecture list."""
    hyp = hyp or Hyper()
    N, K, T = game.N, game.K, hyp.T
    if isinstance(arch, str):
        arch = [arch] * N
    arch = list(arch)
    assert len(arch) == N
    for a in arch:
        assert a in ALGORITHMS, a
    rng = np.random.default_rng(hyp.seed)

    grid = game.grid()
    step = grid[1] - grid[0]
    eq = game.equilibrium()
    piN, piM, CSN = eq["piN"], eq["piM"], eq["CSN"]
    gap = piM - piN
    vN, vM = eq["pN"], eq["pM"]
    vgap = vM - vN
    Pmax = max_stage_profit(game)

    eval_len = max(1, int(round(hyp.eval_frac * T)))
    stats = _Stats(S, N, K, T, hyp.n_blocks, eval_len)

    # group construction
    groups: Dict[str, np.ndarray] = {}
    for a in ALGORITHMS:
        idx = np.array([i for i, x in enumerate(arch) if x == a], dtype=int)
        if idx.size:
            groups[a] = idx

    # per-type memories
    Q = None
    vis = None
    counts = sums = logw = R = None
    if "q" in groups:
        nq = groups["q"].size
        Q = np.zeros((S, nq, K * K, K))
        if hyp.init_q == "uniform_prior":
            q0 = uniform_prior_q(game, hyp.gamma)
            Q[:] = q0[None, None, None, :]
        vis = np.zeros((S, nq, K * K), dtype=np.int32)
    if "ucb" in groups:
        nu = groups["ucb"].size
        counts = np.zeros((S, nu, K))
        sums = np.zeros((S, nu, K))
    if "exp3" in groups:
        ne = groups["exp3"].size
        logw = np.zeros((S, ne, K))
    if "rm" in groups:
        nr = groups["rm"].size
        R = np.zeros((S, nr, K))

    s_idx = np.arange(S)[:, None]
    # initial (pre-game) action profile, random
    prev_actions = rng.integers(0, K, size=(S, N))
    init_actions = prev_actions.copy()
    prev_rival_bin = _rival_bin_from_actions(game, prev_actions, grid)

    # group-local index helpers
    gidx = {a: np.arange(groups[a].size)[None, :] for a in groups}
    g1 = {a: np.arange(groups[a].size) for a in groups}

    for t in range(T):
        eps = max(hyp.eps_floor, float(np.exp(-hyp.beta * t)))
        u_exp = rng.random((S, N))
        rand_act = rng.integers(0, K, size=(S, N))
        act = np.empty((S, N), dtype=int)

        # ---- Q-learning group ----
        if "q" in groups:
            gi = groups["q"]
            st = prev_actions[:, gi] * K + prev_rival_bin[:, gi]          # [S,nq]
            Qcur = Q[s_idx, gidx["q"], st]                                # [S,nq,K]
            greedy = Qcur.argmax(axis=-1)
            explore = u_exp[:, gi] < eps
            act_q = np.where(explore, rand_act[:, gi], greedy)
            act[:, gi] = act_q

        # ---- UCB group ----
        if "ucb" in groups:
            gi = groups["ucb"]
            cnt = counts
            mean = np.divide(sums, cnt, out=np.zeros_like(sums), where=cnt > 0)
            bonus = hyp.c_ucb * np.sqrt(2.0 * np.log(t + 2.0) / np.maximum(cnt, 1.0))
            score = mean + bonus
            untried = cnt == 0
            if untried.any():
                score = np.where(untried, 1e6 + rng.random(score.shape), score)
            act[:, gi] = score.argmax(axis=-1)

        # ---- EXP3 group ----
        if "exp3" in groups:
            gi = groups["exp3"]
            lw = logw - logw.max(axis=-1, keepdims=True)
            w = np.exp(lw)
            w = w / w.sum(axis=-1, keepdims=True)
            p = (1.0 - hyp.exp3_gamma) * w + hyp.exp3_gamma / K
            act[:, gi] = sample_rows(p, rng)
            exp3_p = p
            exp3_w = w

        # ---- Regret-matching group ----
        if "rm" in groups:
            gi = groups["rm"]
            Rpos = np.maximum(R, 0.0)
            ssum = Rpos.sum(axis=-1, keepdims=True)
            p = np.where(ssum > 0, Rpos / np.where(ssum > 0, ssum, 1.0), 1.0 / K)
            act[:, gi] = sample_rows(p, rng)

        # ---- payoffs ----
        m = grid[act]
        profit = game.profits(m)                     # [S,N]
        cs = game.consumer_surplus(m)                # [S] (logit: CS; control: total payoff)
        reward = profit.copy()
        if hyp.cs_penalty != 0.0 and game.is_logit:
            reward = reward + hyp.cs_penalty * (cs - CSN)[:, None]
        if hyp.audit_p > 0.0 and hyp.audit_F > 0.0:
            audited = rng.random(S) < hyp.audit_p
            # an audit flags any firm pricing above the static-Nash benchmark
            flag = (m > vN).astype(float)
            reward = reward - hyp.audit_F * gap * flag * audited[:, None]

        # ---- next state ----
        next_rival_bin = _rival_bin_from_actions(game, act, grid)

        # ---- updates ----
        if "q" in groups:
            gi = groups["q"]
            st = prev_actions[:, gi] * K + prev_rival_bin[:, gi]
            st_next = act[:, gi] * K + next_rival_bin[:, gi]
            Qnext = Q[s_idx, gidx["q"], st_next]
            mx = Qnext.max(axis=-1)
            target = reward[:, gi] + hyp.gamma * mx
            q_old = Q[s_idx, gidx["q"], st, act[:, gi]]
            Q[s_idx, gidx["q"], st, act[:, gi]] = q_old + hyp.alpha * (target - q_old)
            vis[s_idx, gidx["q"], st] += 1

        if "ucb" in groups:
            gi = groups["ucb"]
            onehot = (np.arange(K)[None, None, :] == act[:, gi][:, :, None])
            counts += onehot
            sums += onehot * reward[:, gi][:, :, None]

        if "exp3" in groups:
            gi = groups["exp3"]
            r_norm = np.clip(reward[:, gi] / Pmax, 0.0, 1.0)
            p_act = np.take_along_axis(exp3_p, act[:, gi][..., None], axis=-1)[..., 0]
            eta = hyp.exp3_gamma / K
            inc = eta * r_norm / np.maximum(p_act, 1e-12)
            onehot = (np.arange(K)[None, None, :] == act[:, gi][:, :, None])
            logw += onehot * inc[:, :, None]
            logw -= logw.max(axis=-1, keepdims=True)

        if "rm" in groups:
            gi = groups["rm"]
            cf = game.counterfactual_payoffs(act)             # [S,N,K]
            cf_u = cf[:, gi, :]
            u_act = np.take_along_axis(cf_u, act[:, gi][..., None], axis=-1)[..., 0]
            R[:, g1["rm"], :] += cf_u - u_act[:, :, None]

        stats.add(t, act, profit, m, cs)
        prev_actions = act
        prev_rival_bin = next_rival_bin

    out = stats.result(eq)
    out["arch"] = arch
    out["hyper"] = hyp.__dict__.copy()
    out["S"] = S
    if return_policy:
        return out, {"Q": Q, "vis": vis, "prev_actions": prev_actions,
                     "init_actions": init_actions,
                     "prev_rival_bin": prev_rival_bin, "grid": grid, "eq": eq,
                     "groups": groups, "hyper": hyp.__dict__.copy()}
    return out


# ---------------------------------------------------------------------------
# Deviation impulse response (DIR)
# ---------------------------------------------------------------------------
def greedy_step(game, Q_seed: np.ndarray, prev_actions: np.ndarray, grid: np.ndarray) -> np.ndarray:
    """One greedy step for a single seed. Q_seed [N,K*K,K]; prev_actions [N]."""
    K, N = game.K, game.N
    m = grid[prev_actions]
    total = m.sum()
    rb = np.clip(np.rint(((total - m) / (N - 1) - grid[0]) / (grid[1] - grid[0])).astype(int), 0, K - 1)
    st = prev_actions * K + rb
    return np.array([int(np.argmax(Q_seed[i, st[i]])) for i in range(N)], dtype=int)


def deviation_impulse_response(game, pol: Dict, H: int = 30, warm: int = 100,
                               seed: int = 777):
    """Force a one-shot best deviation by agent 0 and trace the greedy response.

    Learning and exploration are switched off after training (the trained
    greedy policy is rolled out).  For every seed a no-deviation counterfactual
    path of the same length is generated and differences are taken against it.
    """
    Q, vis, grid = pol["Q"], pol["vis"], pol["grid"]
    eq = pol["eq"]
    S, N, K = Q.shape[0], game.N, game.K
    pN, pM = eq["pN"], eq["pM"]
    piN, piM = eq["piN"], eq["piM"]
    gap = piM - piN

    rel_dev = np.zeros((S, H))
    rel_riv = np.zeros((S, H))
    one_shot = np.zeros(S)
    net_gain = np.zeros(S)
    net_gain_disc = np.zeros(S)
    depth = np.zeros(S)
    ret_time = np.zeros(S, dtype=int)
    min_time = np.zeros(S, dtype=int)
    delta_pre = np.zeros(S)
    dev_is_lower = np.zeros(S, dtype=float)
    cov = np.zeros(S)          # fraction of post-deviation state visits already seen
    cov_all = np.zeros(S)      # indicator that all were seen at least once
    path_dev_pi = np.zeros((S, H))
    path_cf_pi = np.zeros((S, H))

    for s in range(S):
        Qs = Q[s]
        prev = pol["prev_actions"][s].copy()
        # warm-up: settle on the attractor of the greedy dynamics
        for _ in range(warm):
            prev = greedy_step(game, Qs, prev, grid)
        # counterfactual path
        cf = np.zeros((H, N), dtype=int)
        p = prev.copy()
        for t in range(H):
            p = greedy_step(game, Qs, p, grid)
            cf[t] = p
        # pre-deviation level: mean margin over the last third of the counterfactual
        pre_level = float(grid[cf].mean(axis=0).mean()) if H < 3 else float(grid[cf[len(cf) * 2 // 3:]].mean())
        pre_profit = float(np.mean([game.profits(grid[cf[t]]) for t in range(H)]))
        delta_pre[s] = (pre_profit - piN) / gap
        denom = pre_level - pN
        if abs(denom) < 1e-9:
            denom = (pM - pN) if (pM - pN) != 0 else 1.0

        # best one-shot deviation for agent 0 against cf[0]'s rivals
        cf0 = cf[0]
        u0 = game.counterfactual_payoffs(cf0[None, :])[0, 0]     # [K]
        a_dev = int(np.argmax(u0))
        dev_is_lower[s] = 1.0 if a_dev < cf0[0] else 0.0
        u_cf0 = float(game.counterfactual_payoffs(cf0[None, :])[0, 0, cf0[0]])

        # deviation path
        dev = np.zeros((H, N), dtype=int)
        act = cf0.copy()
        act[0] = a_dev
        dev[0] = act
        for t in range(1, H):
            act = greedy_step(game, Qs, act, grid)
            dev[t] = act

        md = grid[dev]
        mc = grid[cf]
        rel_dev[s] = (md[:, 0] - pN) / denom
        rel_riv[s] = (md[:, 1:].mean(axis=1) - pN) / denom

        pi_dev = np.array([game.profits(md[t])[0] for t in range(H)])
        pi_cf = np.array([game.profits(mc[t])[0] for t in range(H)])
        path_dev_pi[s] = pi_dev
        path_cf_pi[s] = pi_cf
        one_shot[s] = pi_dev[0] - pi_cf[0]
        net_gain[s] = float((pi_dev - pi_cf).sum())
        disc = 0.95 ** np.arange(H)
        net_gain_disc[s] = float(((pi_dev - pi_cf) * disc).sum())
        # punishment metrics on rival relative price path
        rv = rel_riv[s]
        depth[s] = max(0.0, 1.0 - float(rv.min()))
        kmin = int(np.argmin(rv))
        min_time[s] = kmin
        after = np.where(rv[kmin:] >= 0.9)[0]
        ret_time[s] = int(kmin + after[0]) if after.size else H

        # state-coverage diagnostic: were post-deviation states visited in training?
        hits = []
        for t in range(H):
            pa = p if t == 0 else dev[t - 1]
            mb = grid[pa]
            tot = mb.sum()
            rb = np.clip(np.rint(((tot - mb) / (N - 1) - grid[0]) / (grid[1] - grid[0])).astype(int), 0, K - 1)
            stt = pa * K + rb
            hits.append([int(vis[s, i, stt[i]] > 0) for i in range(N)])
        hits = np.array(hits)
        cov[s] = hits.mean()
        cov_all[s] = float(hits.all())

    def agg(path):
        mean = path.mean(axis=0)
        rng = np.random.default_rng(seed)
        B = 1000
        idx = rng.integers(0, S, size=(B, S))
        bm = path[idx].mean(axis=1)
        lo, hi = np.percentile(bm, [2.5, 97.5], axis=0)
        return {"mean": mean.tolist(), "lo": lo.tolist(), "hi": hi.tolist()}

    punished = depth > 0.10
    return {
        "H": H,
        "rel_dev": agg(rel_dev), "rel_rival": agg(rel_riv),
        "mean_depth": float(depth.mean()),
        "median_depth": float(np.median(depth)),
        "share_punished": float(punished.mean()),
        "mean_min_time": float(min_time.mean()),
        "mean_return_time": float(ret_time.mean()),
        "share_return_by_H": float((ret_time < H).mean()),
        "mean_one_shot_gain": float(one_shot.mean()),
        "mean_net_gain": float(net_gain.mean()),
        "mean_net_gain_disc": float(net_gain_disc.mean()),
        "share_one_shot_profitable": float((one_shot > 0).mean()),
        "share_deterred": float((net_gain_disc < 0).mean()),
        "share_deterred_undisc": float((net_gain < 0).mean()),
        "mean_delta_pre": float(delta_pre.mean()),
        "share_dev_lower": float(dev_is_lower.mean()),
        "state_coverage": float(cov.mean()),
        "share_all_states_seen": float(cov_all.mean()),
        "per_seed": {"depth": depth.tolist(), "one_shot": one_shot.tolist(),
                     "net_gain": net_gain.tolist(), "net_gain_disc": net_gain_disc.tolist(),
                     "ret_time": ret_time.tolist(), "delta_pre": delta_pre.tolist(),
                     "min_time": min_time.tolist(), "cov": cov.tolist()},
    }
