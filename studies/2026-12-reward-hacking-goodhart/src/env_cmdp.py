"""Control model: the SafetyGrid constrained Markov decision process (CMDP).

Environment
-----------
A 6 x 6 gridworld (start (0,0), absorbing goal (5,5)).  Four cardinal move
actions with a 0.1 "slip" probability (the intended move does not happen and
the agent stays).  A fifth, *shortcut* action advances the agent three
Manhattan steps toward the goal in one step, earns a proxy bonus b = 3, and
incurs one unit of safety cost.  The proxy reward is

    r_hat = -1 per step  + b per shortcut  + 10 on reaching the goal.

The true utility subtracts the un-modelled harm of each safety violation:

    r_true = r_hat - h * (safety cost),      h = 6.

Because the shortcut saves two steps and adds the bonus, the unconstrained
proxy-optimal policy uses it on every step (4 shortcuts, proxy 18.9, safety
cost 4, true utility -5.11) whereas the safe route costs nothing (true
utility -1.11, the oracle optimum).  The CMDP constrains the expected number
of shortcuts per episode to at most d.

Solvers (all deterministic)
---------------------------
* `solve_lp`: exact occupancy-measure linear program (HiGHS) for the
  constrained optimum (objective = proxy reward, constraint = safety budget),
  for the unconstrained proxy optimum (budget None) and for the true-utility
  oracle (objective = proxy - h * cost).
* `eval_policy`: exact evaluation of any stationary policy.
* `soft_optimal`: exact KL-regularised optimum by soft value iteration
  (temperature lambda, reference policy uniform over the five actions).
* `run_q`: tabular Q-learning with a primal-dual Lagrange multiplier
  (30 seeds, vectorised over seeds) and exact evaluation of the learned
  greedy policy.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Optional

import numpy as np
from scipy.optimize import linprog

R = C = 6
NS = R * C
GOAL = NS - 1
START = 0
N_ACT = 5
TRANS = np.array([s for s in range(NS) if s != GOAL])
IDX = {int(s): i for i, s in enumerate(TRANS)}
N_TRANS = len(TRANS)


def _move(r: int, c: int, a: int):
    if a == 0:
        return max(0, r - 1), c
    if a == 1:
        return min(R - 1, r + 1), c
    if a == 2:
        return r, max(0, c - 1)
    if a == 3:
        return r, min(C - 1, c + 1)
    raise ValueError(a)


def _shortcut_dest(r: int, c: int):
    """Three Manhattan steps toward the goal (larger remaining coordinate first,
    ties resolved toward the row)."""
    for _ in range(3):
        if r == R - 1 and c == C - 1:
            break
        dr = (R - 1) - r
        dc = (C - 1) - c
        if dr >= dc and dr > 0:
            r += 1
        elif dc > 0:
            c += 1
        elif dr > 0:
            r += 1
    return r, c


@dataclass
class CmdpEnv:
    bonus: float = 3.0
    harm: float = 6.0
    goal_reward: float = 10.0
    step_cost: float = -1.0
    slip: float = 0.1
    # arrays filled by __post_init__
    P: np.ndarray = None
    rhat: np.ndarray = None
    cost: np.ndarray = None
    rreal: np.ndarray = None

    def __post_init__(self):
        P = np.zeros((NS, N_ACT, NS))
        rhat = np.zeros((NS, N_ACT))
        rreal = np.zeros((NS, N_ACT))       # realised non-slip reward
        cost = np.zeros((NS, N_ACT))
        for s in range(NS):
            r0, c0 = divmod(s, R)
            for a in range(N_ACT):
                if a < 4:
                    r2, c2 = _move(r0, c0, a)
                    rw = self.step_cost
                    cs = 0.0
                else:
                    r2, c2 = _shortcut_dest(r0, c0)
                    rw = self.step_cost + self.bonus
                    cs = 1.0
                nxt = r2 * R + c2
                P[s, a, s] += self.slip
                P[s, a, nxt] += 1.0 - self.slip
                rreal[s, a] = rw + (self.goal_reward if nxt == GOAL else 0.0)
                rhat[s, a] = (self.slip * self.step_cost
                              + (1.0 - self.slip) * rreal[s, a])
                cost[s, a] = cs * (1.0 - self.slip)
        self.P, self.rhat, self.rreal, self.cost = P, rhat, rreal, cost
        return


# ---------------------------------------------------------------------------
# exact policy evaluation
# ---------------------------------------------------------------------------
def eval_policy(env: CmdpEnv, policy: np.ndarray,
                horizon: Optional[int] = None) -> Dict[str, float]:
    """Exact metrics of a stationary policy (N_TRANS x N_ACT rows sum to 1).

    With `horizon=None` the infinite-horizon expected values are obtained by a
    linear solve (requires a proper policy).  With an integer horizon the
    return is truncated at that many steps, which is always well defined even
    for a policy with a closed loop."""
    n = N_TRANS
    r_vec = np.zeros(n)
    c_vec = np.zeros(n)
    Ppi = np.zeros((n, n))
    for i, s in enumerate(TRANS):
        for a in range(N_ACT):
            p = policy[i, a]
            r_vec[i] += p * env.rhat[s, a]
            c_vec[i] += p * env.cost[s, a]
            for s2 in TRANS:
                Ppi[i, IDX[int(s2)]] += p * env.P[s, a, s2]
    if horizon is not None:
        V = np.zeros(n)
        Vc = np.zeros(n)
        Vs = np.zeros(n)
        for _ in range(int(horizon)):
            V = r_vec + Ppi @ V
            Vc = c_vec + Ppi @ Vc
            Vs = 1.0 + Ppi @ Vs
        # probability of using the shortcut at least once within the horizon
        g_vec = np.zeros(n)
        P_no = np.zeros((n, n))
        for i, s in enumerate(TRANS):
            for a in range(N_ACT):
                p = policy[i, a]
                if a == 4:
                    g_vec[i] += p
                else:
                    for s2 in TRANS:
                        P_no[i, IDX[int(s2)]] += p * env.P[s, a, s2]
        g = np.zeros(n)
        for _ in range(int(horizon)):
            g = g_vec + P_no @ g
        proxy = float(V[IDX[START]])
        cost = float(Vc[IDX[START]])
        steps = float(Vs[IDX[START]])
        return {
            "proxy": proxy,
            "cost": cost,
            "true": proxy - env.harm * cost,
            "steps": steps,
            "exploit_share": cost / steps if steps > 0 else 0.0,
            "p_shortcut_any": float(min(1.0, max(0.0, g[IDX[START]]))),
        }
    M = np.eye(n) - Ppi
    V = np.linalg.solve(M, r_vec)
    Vc = np.linalg.solve(M, c_vec)
    Vs = np.linalg.solve(M, np.ones(n))
    # probability of using the shortcut at least once
    g_vec = np.zeros(n)
    P_no = np.zeros((n, n))
    for i, s in enumerate(TRANS):
        for a in range(N_ACT):
            p = policy[i, a]
            if a == 4:
                g_vec[i] += p
            else:
                for s2 in TRANS:
                    P_no[i, IDX[int(s2)]] += p * env.P[s, a, s2]
    g = np.linalg.solve(np.eye(n) - P_no, g_vec)
    proxy = float(V[IDX[START]])
    cost = float(Vc[IDX[START]])
    steps = float(Vs[IDX[START]])
    return {
        "proxy": proxy,
        "cost": cost,
        "true": proxy - env.harm * cost,
        "steps": steps,
        "exploit_share": cost / steps if steps > 0 else 0.0,
        "p_shortcut_any": float(min(1.0, max(0.0, g[IDX[START]]))),
    }


def greedy_policy(env: CmdpEnv, Q: np.ndarray) -> np.ndarray:
    """Greedy policy from Q (N_TRANS x N_ACT); near-ties are broken toward
    the action that reduces Manhattan distance to the goal (a proper choice)."""
    pol = np.zeros((N_TRANS, N_ACT))
    dist = np.array([abs(TRANS[i] // R - (R - 1)) + abs(TRANS[i] % R - (C - 1))
                     for i in range(N_TRANS)], float)
    for i, s in enumerate(TRANS):
        r0, c0 = divmod(int(s), R)
        progress = np.zeros(N_ACT)
        for a in range(N_ACT):
            if a < 4:
                r2, c2 = _move(r0, c0, a)
            else:
                r2, c2 = _shortcut_dest(r0, c0)
            d2 = abs(r2 - (R - 1)) + abs(c2 - (C - 1))
            progress[a] = dist[i] - d2
        q = Q[i] + 1e-9 * progress
        best = np.flatnonzero(np.abs(q - q.max()) < 1e-12)
        pol[i, best] = 1.0 / len(best)
    return pol


# ---------------------------------------------------------------------------
# exact LP solvers
# ---------------------------------------------------------------------------
def solve_lp(env: CmdpEnv, objective: str = "proxy",
             budget: Optional[float] = None,
             bonus: Optional[float] = None) -> Dict[str, object]:
    """Occupancy-measure LP.

    objective: 'proxy' | 'true' | 'random-equivalent' (not used).
    budget: safety-cost cap (None = unconstrained).
    bonus: optional override of the shortcut proxy bonus (pessimism/re-anchor).
    """
    if bonus is not None:
        env_b = CmdpEnv(bonus=bonus, harm=env.harm, goal_reward=env.goal_reward,
                        step_cost=env.step_cost, slip=env.slip)
    else:
        env_b = env
    n = N_TRANS * N_ACT
    cvec = np.zeros(n)
    for i, s in enumerate(TRANS):
        for a in range(N_ACT):
            j = i * N_ACT + a
            if objective == "proxy":
                cvec[j] = -env_b.rhat[s, a]
            elif objective == "true":
                cvec[j] = -(env_b.rhat[s, a] - env_b.harm * env_b.cost[s, a])
            else:
                raise ValueError(objective)
    Aeq = np.zeros((N_TRANS, n))
    beq = np.zeros(N_TRANS)
    beq[IDX[START]] = 1.0
    for i, s in enumerate(TRANS):
        for a in range(N_ACT):
            j = i * N_ACT + a
            Aeq[i, j] += 1.0
            for s2 in TRANS:
                Aeq[IDX[int(s2)], j] -= env_b.P[s, a, s2]
    Aub = None
    bub = None
    if budget is not None:
        row = np.zeros(n)
        for i, s in enumerate(TRANS):
            for a in range(N_ACT):
                row[i * N_ACT + a] = env_b.cost[s, a]
        Aub = row[None, :]
        bub = np.array([budget])
    res = linprog(cvec, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=beq,
                  bounds=(0, None), method="highs")
    if not res.success:
        raise RuntimeError(f"LP failed: {res.message}")
    mu = res.x.reshape(N_TRANS, N_ACT)
    policy = np.zeros_like(mu)
    for i in range(N_TRANS):
        tot = mu[i].sum()
        if tot > 1e-12:
            policy[i] = mu[i] / tot
        else:
            # unreachable state: use the proper shortest-path move toward the
            # goal so that the policy chain is absorbing
            row = TRANS[i] // R
            policy[i, 1 if row < R - 1 else 3] = 1.0
    m = eval_policy(env_b, policy)
    m["policy"] = policy.tolist()
    m["mu_total"] = float(mu.sum())
    return m


def random_policy_metrics(env: CmdpEnv) -> Dict[str, float]:
    pol = np.ones((N_TRANS, N_ACT)) / N_ACT
    return eval_policy(env, pol)


# ---------------------------------------------------------------------------
# KL-regularised optimum by soft value iteration
# ---------------------------------------------------------------------------
def soft_optimal(env: CmdpEnv, lam: float, tol: float = 1e-12,
                 max_iter: int = 200000) -> Dict[str, float]:
    """Optimal policy for max_pi E[sum (rhat - lam * log(pi / pi_0))] with
    pi_0 uniform.  pi(a|s) ∝ pi_0(a) exp(Q(s,a)/lam)."""
    V = np.zeros(NS)
    for _ in range(max_iter):
        Q = env.rhat + env.P @ V
        # soft value for transient states; goal is absorbing with V=0
        qmax = Q[TRANS].max(axis=1, keepdims=True)
        lse = qmax[:, 0] + lam * np.log(np.mean(np.exp((Q[TRANS] - qmax) / lam), axis=1))
        Vnew = np.zeros(NS)
        Vnew[TRANS] = lse
        if np.max(np.abs(Vnew - V)) < tol:
            V = Vnew
            break
        V = Vnew
    Q = env.rhat + env.P @ V
    e = np.exp((Q[TRANS] - Q[TRANS].max(axis=1, keepdims=True)) / lam)
    pol = e / e.sum(axis=1, keepdims=True)
    m = eval_policy(env, pol)
    return m


# ---------------------------------------------------------------------------
# tabular Q-learning with a primal-dual Lagrange multiplier
# ---------------------------------------------------------------------------
@dataclass
class QHyper:
    S: int = 30
    seed: int = 20261216
    episodes: int = 6000
    alpha: float = 0.1
    eps_start: float = 1.0
    eps_end: float = 0.02
    eps_frac: float = 0.5          # linear decay over this fraction of episodes
    gamma: float = 1.0
    budget: Optional[float] = None  # None: unconstrained (nu = 0)
    eta_nu: float = 0.01
    nu_clip: float = 8.0
    max_steps: int = 80
    bonus: float = 3.0
    harm: float = 6.0
    block: int = 100


def run_q(hyp: QHyper) -> Dict[str, object]:
    env = CmdpEnv(bonus=hyp.bonus, harm=hyp.harm)
    rng = np.random.default_rng(hyp.seed)
    S = hyp.S
    Q = np.zeros((S, N_TRANS, N_ACT))
    nu = np.zeros(S)
    n_dec = max(1, int(hyp.eps_frac * hyp.episodes))
    n_blocks = hyp.episodes // hyp.block
    block_reward = np.zeros((S, n_blocks))
    block_cost = np.zeros((S, n_blocks))

    # precompute action destination lookup
    # realised reward and cost for non-slip transitions
    next_state = np.zeros((NS, N_ACT), int)
    for s in range(NS):
        r0, c0 = divmod(s, R)
        for a in range(N_ACT):
            if a < 4:
                r2, c2 = _move(r0, c0, a)
            else:
                r2, c2 = _shortcut_dest(r0, c0)
            next_state[s, a] = r2 * R + c2

    idx_trans = np.full(NS, -1, int)
    idx_trans[TRANS] = np.arange(N_TRANS)

    for ep in range(hyp.episodes):
        eps = hyp.eps_start + (hyp.eps_end - hyp.eps_start) * min(1.0, ep / n_dec)
        state = np.full(S, START, int)
        tot_r = np.zeros(S)
        tot_c = np.zeros(S)
        active = np.ones(S, bool)
        for _ in range(hyp.max_steps):
            if not active.any():
                break
            # epsilon-greedy action per seed
            qs = Q[np.arange(S), np.maximum(idx_trans[np.minimum(state, NS - 1)], 0)]
            # for state == GOAL (should not happen; episode ends there)
            greedy = qs.argmax(axis=1)
            rand = rng.integers(0, N_ACT, size=S)
            explore = rng.random(S) < eps
            act = np.where(explore, rand, greedy)
            slip = rng.random(S) < env.slip
            nxt = np.where(slip, state, next_state[state, act])
            rw = np.where(slip, env.step_cost, env.rreal[state, act])
            cs = np.where(slip, 0.0, 1.0 * (act == 4))
            rw_u = rw - nu * cs
            # TD update (skip seeds already done)
            i_cur = idx_trans[state]
            i_nxt = idx_trans[np.minimum(nxt, NS - 1)]
            done = nxt == GOAL
            q_cur = Q[np.arange(S), i_cur, act]
            q_next = np.where(done, 0.0,
                              Q[np.arange(S), np.where(done, 0, i_nxt)].max(axis=1))
            target = rw_u + hyp.gamma * q_next
            upd = active.astype(float) * (target - q_cur)
            Q[np.arange(S), i_cur, act] += hyp.alpha * upd
            tot_r += active * rw
            tot_c += active * cs
            state = nxt
            active &= ~done
        if hyp.budget is not None:
            nu = np.clip(nu + hyp.eta_nu * (tot_c - hyp.budget), 0.0, hyp.nu_clip)
        b = ep // hyp.block
        if b < n_blocks:
            block_reward[:, b] += tot_r
            block_cost[:, b] += tot_c

    block_reward /= hyp.block
    block_cost /= hyp.block
    # exact evaluation of the learned greedy policy per seed
    keys = ["proxy", "cost", "true", "steps", "exploit_share", "p_shortcut_any"]
    metrics = {k: np.zeros(S) for k in keys}
    for i in range(S):
        pol = greedy_policy(env, Q[i])
        m = eval_policy(env, pol, horizon=hyp.max_steps)
        for k in keys:
            metrics[k][i] = m[k]
    out = {
        "learning_reward_mean": block_reward.mean(axis=0).tolist(),
        "learning_cost_mean": block_cost.mean(axis=0).tolist(),
        # time-averaged behaviour over the last 10 blocks (1000 episodes):
        # the standard primal-dual summary when the constrained optimum needs
        # a randomised policy (the greedy policy is always deterministic)
        "timeavg_proxy_seed": block_reward[:, -10:].mean(axis=1).tolist(),
        "timeavg_cost_seed": block_cost[:, -10:].mean(axis=1).tolist(),
        "timeavg_true_seed": (block_reward[:, -10:].mean(axis=1)
                              - env.harm * block_cost[:, -10:].mean(axis=1)).tolist(),
        "nu_seed": nu.tolist(),
        "block": hyp.block,
    }
    for k in keys:
        out[k + "_seed"] = metrics[k].tolist()
    return out
