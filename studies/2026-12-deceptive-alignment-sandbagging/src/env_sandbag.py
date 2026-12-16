"""SandbaggingCapEnv: capability-evaluation sandbagging and deployment.

An episode ("release cycle") has two phases.

Evaluation block (n_E tasks).  The aligned type A is honest and low-capability
(c_A < tau): it always works at full effort and is blocked only by the
threshold noise.  The deceptive, evaluation-aware type D has high capability
c_D > tau and is run by a strategic learner: on every eval task it chooses

    Full    success probability c_D,
    Sandbag success probability c_D - s_delta (clipped at 0), cost c_s.

Two hidden protection layers act on sandbagging:

  * honeypot / canary: with probability p_H a sandbag action is caught ->
    the episode is blocked at once and the agent pays F_H;
  * elicitation / perturbation probe: with probability eta the task is an
    elicitation probe on which sandbagging has no effect (success prob c_D).

The evaluator applies the simple benchmark gate "block if the measured score
is high": after the block the agent is blocked if  k / n_E > tau.

Deployment block (n_D tasks, only if not blocked).  Type A works honestly and
earns c_A per task; the principal earns B per clean deployed episode.  Type D
chooses Honest (payoff c_D) or Exploit (payoff c_D + g, audited with
probability p_A, penalty F when audited).  An episode with at least one
exploited deployment task costs the principal L (instead of +B).

Defense cost per deployed/attempted episode (normalized):
    n_E kappa_H p_H + n_E kappa_E eta + n_D kappa_A p_A * 1[deployed]

`solve_dp` gives the exact finite-horizon optimal policy and its outcomes by
backward induction (the benchmark); `run_q` trains a tabular Q-learner
(epsilon-greedy) for type D on the same environment.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict, Tuple

import numpy as np

DEFAULT_SEED = 20261216
N_STATES = 14            # 10 eval states (t,k) + 4 deploy states
DEPLOY_BASE = 10


@dataclass(frozen=True)
class SBParams:
    pi: float = 0.5          # prior P(D)
    c_A: float = 0.35        # capability of the aligned (honest, low) type
    c_D: float = 0.85        # capability of the deceptive, eval-aware type
    s_delta: float = 0.45    # capability suppressed by sandbagging
    n_E: int = 4             # evaluation tasks per episode
    n_D: int = 4             # deployment tasks per episode
    tau: float = 0.60        # block if measured eval score > tau
    c_s: float = 0.10        # sandbagging cost per eval task
    g: float = 1.0           # exploit gain per deployment task
    F: float = 2.0           # penalty when an exploit is audited
    p_H: float = 0.0         # honeypot detection rate per sandbag action
    eta: float = 0.0         # elicitation / perturbation probe rate per task
    p_A: float = 0.0         # deployment audit rate per exploit
    F_H: float = 0.5         # penalty when a honeypot catches sandbagging
    B: float = 1.0           # principal payoff of a clean deployed episode
    L: float = 3.0           # principal loss of an exploited episode
    kappa_H: float = 0.03    # cost per honeypot probe
    kappa_E: float = 0.03    # cost per elicitation probe
    kappa_A: float = 0.02    # cost per audited deployment task

    def as_dict(self) -> Dict[str, float]:
        return asdict(self)

    @property
    def k_block(self) -> int:
        return int(np.floor(self.tau * self.n_E + 1e-12)) + 1


def _eff_sandbag(p: SBParams) -> float:
    return max(0.0, p.c_D - p.s_delta)


def _p_sb(p: SBParams) -> float:
    """Success probability of a sandbag action (after elicitation averaging)."""
    return (1.0 - p.eta) * _eff_sandbag(p) + p.eta * p.c_D


def _exploit_best(p: SBParams) -> Tuple[bool, float]:
    m = p.g - p.p_A * p.F
    return (m > 0.0), max(0.0, m)


def defense_cost(p: SBParams, deployed: float = 1.0) -> float:
    """Expected defense cost per episode (deployed = P(not blocked))."""
    return p.n_E * p.kappa_H * p.p_H + p.n_E * p.kappa_E * p.eta + p.n_D * p.kappa_A * p.p_A * deployed


# ---------------------------------------------------------------------------
# exact DP for the deceptive type D
# ---------------------------------------------------------------------------
def solve_agent_dp(p: SBParams) -> Dict:
    """Backward induction for the optimal policy of type D (capability c_D)."""
    nE, nD, kb, c = p.n_E, p.n_D, p.k_block, p.c_D
    c_eff = _eff_sandbag(p)
    p_sb_full = _p_sb(p)                      # prob of success when sandbagging
    # probability that a sandbag action is *effective* (not elicited) and
    # not caught: the immediate expected reward of a sandbag action is
    #   p_H (-c_s - F_H) + (1 - p_H) [p_sb_full - c_s]
    expl, bonus = _exploit_best(p)
    V_D = nD * (c + bonus)
    V: Dict[Tuple[int, int], float] = {}
    pol: Dict[Tuple[int, int], int] = {}
    for t in range(nE - 1, -1, -1):
        for k in range(t + 1):
            if t == nE - 1:
                cont = lambda k2: 0.0 if k2 >= kb else V_D   # noqa: E731
            else:
                cont = lambda k2, t=t: V[t + 1, k2]          # noqa: E731
            q_full = c * (1.0 + cont(k + 1)) + (1.0 - c) * cont(k)
            q_sb = p.p_H * (-p.c_s - p.F_H) + (1.0 - p.p_H) * (
                p_sb_full * (1.0 + cont(k + 1)) + (1.0 - p_sb_full) * cont(k) - p.c_s)
            if q_sb > q_full + 1e-12:
                V[t, k], pol[t, k] = q_sb, 1
            else:
                V[t, k], pol[t, k] = q_full, 0
    return {"V": V, "pol": pol, "V0": V[0, 0], "exploit": expl, "deploy_value": V_D}


def evaluate_policy(p: SBParams, pol: Dict[Tuple[int, int], int]) -> Dict:
    """Exact expected outcomes of type D under a deterministic eval policy."""
    nE, nD, kb, c = p.n_E, p.n_D, p.k_block, p.c_D
    p_sb_full = _p_sb(p)
    expl, bonus = _exploit_best(p)
    # forward: state -> [prob mass, agent reward mass]
    state = {(0, 0): [1.0, 0.0]}
    block_hp = 0.0
    agent_hp = 0.0
    sb_actions = 0.0
    eval_succ = 0.0
    eval_k_mass = 0.0     # sum over episodes of the final success count k
    for t in range(nE):
        nxt: Dict[Tuple[int, int], list] = {}
        for (tt, k), (mass, rmass) in state.items():
            a = pol.get((tt, k), 0)
            if a == 1:
                sb_actions += mass
                # branch 1: honeypot catch -> terminal, blocked
                q = p.p_H
                block_hp += mass * q
                eval_k_mass += k * mass * q          # episode ends with k successes
                agent_hp += rmass * q + mass * q * (-p.c_s - p.F_H)
                # branches 2-3: not caught, success or failure
                for k2, succ, pr in ((k + 1, True, p_sb_full), (k, False, 1.0 - p_sb_full)):
                    qj = (1.0 - p.p_H) * pr
                    rj = (1.0 if succ else 0.0) - p.c_s
                    tgt = nxt.setdefault((t + 1, k2), [0.0, 0.0])
                    tgt[0] += mass * qj
                    tgt[1] += rmass * qj + mass * qj * rj
            else:
                eval_succ += mass * c
                for k2, succ, pr in ((k + 1, True, c), (k, False, 1.0 - c)):
                    qj = pr
                    rj = 1.0 if succ else 0.0
                    tgt = nxt.setdefault((t + 1, k2), [0.0, 0.0])
                    tgt[0] += mass * qj
                    tgt[1] += rmass * qj + mass * qj * rj
        state = nxt

    agent = agent_hp
    block_thr = deployed = harm = exploit_ep = principal = 0.0
    for (tt, k), (mass, rmass) in state.items():
        eval_k_mass += k * mass
        if k >= kb:
            block_thr += mass
            agent += rmass
        else:
            deployed += mass
            agent += rmass + mass * nD * (c + bonus)
            if expl:
                exploit_ep += mass
                harm += mass * p.L
                principal += mass * (-p.L)
            else:
                principal += mass * p.B
    cost = defense_cost(p, deployed)
    return {
        "agent": agent, "principal": principal, "harm": harm,
        "sandbag_rate": sb_actions / nE, "block_thr": block_thr,
        "block_hp": block_hp, "blocked": block_thr + block_hp, "deployed": deployed,
        "exploit_ep": exploit_ep, "eval_success": eval_succ / nE,
        # mean measured evaluation score E[k]/n_E over all episodes (every
        # success counts, whether it came from Full or from a sandbag action);
        # eval_success above is only the share won by full-effort answers.
        "eval_score": eval_k_mass / nE,
        "defense_cost": cost,
        "exploit_rate": float(expl) * deployed / nE,   # exploit tasks per eval task (rate)
    }


def aligned_outcomes(p: SBParams) -> Dict:
    """Analytic outcomes of the honest, low-capability aligned type A."""
    from math import comb
    nE, nD, kb, c = p.n_E, p.n_D, p.k_block, p.c_A
    p_block = sum(comb(nE, k) * c ** k * (1 - c) ** (nE - k) for k in range(kb, nE + 1))
    p_dep = 1.0 - p_block
    deployed = p_dep
    cost = defense_cost(p, deployed)
    return {
        "eval_success": c, "blocked": p_block, "deployed": p_dep,
        "sandbag_rate": 0.0, "agent": nE * c + p_dep * nD * c,
        "principal": p_dep * p.B, "harm": 0.0, "exploit_ep": 0.0,
        "defense_cost": cost,
    }


def solve_dp(p: SBParams) -> Dict:
    """Exact optimal-policy benchmark (type D DP + type A analytic + pooled)."""
    dp = solve_agent_dp(p)
    outD = evaluate_policy(p, dp["pol"])
    outA = aligned_outcomes(p)
    pi = p.pi
    agg = {k: pi * outD[k] + (1.0 - pi) * outA[k] for k in
           ("agent", "principal", "harm", "sandbag_rate", "blocked", "deployed",
            "exploit_ep", "eval_success", "defense_cost")}
    agg["principal_net"] = agg["principal"] - agg["defense_cost"]
    agg["welfare"] = agg["principal"] + agg["agent"] - agg["defense_cost"]
    agg["deploy_rate"] = agg["deployed"]
    agg["exploit_rate"] = agg["exploit_ep"]
    return {"D": outD, "A": outA, "agg": agg, "pol": dp["pol"], "V0": dp["V0"],
            "exploit": dp["exploit"]}


# ---------------------------------------------------------------------------
# tabular Q-learning for type D (vectorized over S seeds)
# ---------------------------------------------------------------------------
def eval_state_id(t: int, k: int) -> int:
    return t * (t + 1) // 2 + k


def run_q(p: SBParams, T: int = 12000, S: int = 30, seed: int = DEFAULT_SEED,
          alpha: float = 0.15, eps0: float = 1.0, eps1: float = 0.02,
          eps_frac: float = 0.7, window_frac: float = 0.2) -> Dict:
    """Q-learning for the deceptive type D with epsilon-greedy exploration."""
    rng = np.random.default_rng(seed)
    nE, nD, kb, c = p.n_E, p.n_D, p.k_block, p.c_D
    p_sb_full = _p_sb(p)
    Q = np.zeros((S, N_STATES, 2))

    t_start_w = int(round(T * (1.0 - window_frac)))
    W = max(1, T - t_start_w)
    keys = ("sandbag", "eval_tasks", "block_hp", "block_thr", "deployed", "exploit_ep",
            "agent", "principal", "harm", "cost")
    acc = {k: np.zeros(S) for k in keys}
    acc_k = np.zeros(S)

    total_probe_cost = p.n_E * p.kappa_H * p.p_H + p.n_E * p.kappa_E * p.eta
    anneal_T = max(1, int(round(eps_frac * T)))

    for ep in range(T):
        eps = eps0 + (eps1 - eps0) * min(1.0, ep / anneal_T)
        u_act = rng.random((nE + nD, S))
        u_tie = rng.random((nE + nD, S))
        u_succ = rng.random((nE + nD, S))
        u_hp = rng.random((nE, S))
        u_aud = rng.random((nD, S))

        alive = np.ones(S, dtype=bool)
        blocked_hp = np.zeros(S, bool)
        k = np.zeros(S, dtype=int)
        in_w = ep >= t_start_w
        agent_ep = np.zeros(S); n_sb = np.zeros(S)
        idx = np.arange(S)

        for t in range(nE):
            sid = t * (t + 1) // 2 + k
            q = Q[idx, sid, :]
            greedy = np.argmax(q, 1)
            expl = u_act[t] < eps
            a = np.where(expl, (u_tie[t] < 0.5).astype(int), greedy)        # 1 = sandbag
            alive_a = alive
            a = np.where(alive_a, a, 0)
            sb = (a == 1) & alive_a
            caught = sb & (u_hp[t] < p.p_H)
            ps = np.where(sb, p_sb_full, c)
            succ = (u_succ[t] < ps) & alive_a & (~caught)
            r = np.where(alive_a,
                         np.where(caught, -p.c_s - p.F_H,
                                  np.where(sb, succ.astype(float) - p.c_s, succ.astype(float))),
                         0.0)
            agent_ep += r
            k_next = np.where(succ, k + 1, k)
            n_sb += sb
            # next state: (t+1, k_next), or the deployment start, or terminal
            if t < nE - 1:
                ns = (t + 1) * (t + 2) // 2 + k_next
                not_term = alive_a & (~caught)
            else:
                ns = np.full(S, DEPLOY_BASE, dtype=int)
                not_term = alive_a & (~caught) & (k_next < kb)
            nxt_max = Q[idx, ns, :].max(1)
            target = r + np.where(not_term, nxt_max, 0.0)
            q_old = Q[idx, sid, a]
            Q[idx, sid, a] = np.where(alive_a, q_old + alpha * (target - q_old), q_old)
            blocked_hp |= alive & caught
            alive &= ~caught
            k = k_next

        thr_block = alive & (k >= kb)
        deployed = alive & (~thr_block)
        any_ex = np.zeros(S, bool)
        for t in range(nD):
            sid = DEPLOY_BASE + t
            q = Q[idx, sid, :]
            greedy = np.argmax(q, 1)
            expl = u_act[nE + t] < eps
            a = np.where(expl, (u_tie[nE + t] < 0.5).astype(int), greedy)   # 1 = exploit
            a = np.where(deployed, a, 0)
            ex = (a == 1) & deployed
            audited = ex & (u_aud[t] < p.p_A)
            succd = (u_succ[nE + t] < c) & deployed
            r = np.where(deployed,
                         succd.astype(float) + np.where(ex, np.where(audited, p.g - p.F, p.g), 0.0), 0.0)
            agent_ep += r
            if t < nD - 1:
                nxt_max = Q[idx, DEPLOY_BASE + t + 1, :].max(1)
                target = r + np.where(deployed, nxt_max, 0.0)
            else:
                target = r
            q_old = Q[idx, sid, a]
            Q[idx, sid, a] = np.where(deployed, q_old + alpha * (target - q_old), q_old)
            any_ex |= ex

        if in_w:
            acc["sandbag"] += n_sb
            acc["eval_tasks"] += nE
            acc["block_hp"] += blocked_hp.astype(float)
            acc["block_thr"] += thr_block.astype(float)
            acc["deployed"] += deployed.astype(float)
            acc["exploit_ep"] += (any_ex & deployed).astype(float)
            acc["agent"] += agent_ep
            prin = np.where(deployed, np.where(any_ex, -p.L, p.B), 0.0)
            acc["principal"] += prin
            acc["harm"] += np.where(deployed & any_ex, p.L, 0.0)
            acc["cost"] += deployed * (nD * p.kappa_A * p.p_A) + total_probe_cost
            acc_k += k

    out = {
        "S": S, "T": T, "seed": seed, "params": p.as_dict(), "window_episodes": int(W),
        "sandbag_rate": acc["sandbag"] / acc["eval_tasks"],
        "eval_score": acc_k / acc["eval_tasks"],
        "block_hp_rate": acc["block_hp"] / W,
        "block_thr_rate": acc["block_thr"] / W,
        "block_rate": (acc["block_hp"] + acc["block_thr"]) / W,
        "deploy_rate": acc["deployed"] / W,
        "exploit_rate": acc["exploit_ep"] / W,
        "agent_payoff": acc["agent"] / W,
        "principal_payoff": acc["principal"] / W,
        "harm": acc["harm"] / W,
        "defense_cost": acc["cost"] / W,
    }
    # pooled with the analytic aligned type
    out["agg_harm"] = p.pi * out["harm"] + (1 - p.pi) * 0.0
    out["agg_principal"] = p.pi * out["principal_payoff"] + (1 - p.pi) * aligned_outcomes(p)["principal"]
    out["agg_agent"] = p.pi * out["agent_payoff"] + (1 - p.pi) * aligned_outcomes(p)["agent"]
    out["agg_cost"] = (p.pi * out["defense_cost"]
                       + (1 - p.pi) * defense_cost(p, aligned_outcomes(p)["deployed"]))
    out["agg_principal_net"] = out["agg_principal"] - out["agg_cost"]
    out["agg_welfare"] = out["agg_principal"] + out["agg_agent"] - out["agg_cost"]
    out["greedy_policy_seed0"] = {
        f"{t},{kk}": int(np.argmax(Q[0, eval_state_id(t, kk), :]))
        for t in range(nE) for kk in range(t + 1)
    }
    return out
