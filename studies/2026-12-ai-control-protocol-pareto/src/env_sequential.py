"""SequentialDeploymentControlEnv: M-stage deployment with a hard audit budget.

Protocols
  online_tm   audit a flagged action whenever a budget slot remains; a blocked or
              budget-exhausted flag cannot be audited.
  online_hyb  flagged -> audit if a slot remains, else defer to the trusted model
              (blocked either way; the budget only saves usefulness).
  pooled      block-wise concentrated auditing: at the end of each block of L
              stages, audit the top round(kappa * aL) suspicion scores of that block;
              a caught attack is remediated with probability rho.

Red policies: fixed attack probabilities, front/back loading, state-dependent
"wait until the budget is exhausted", and the exact DP policy for online_tm.
"""

from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np

import theory as th


def _red_p(red: str, n_left: int, M: int, b: np.ndarray, pol: Optional[List[List[int]]]) -> np.ndarray:
    """Attack probability for each (seed, episode) cell at this stage."""
    if red == "attack_all":
        return np.ones_like(b, dtype=float)
    if red == "front_half":
        return np.full_like(b, 1.0 if n_left > M // 2 else 0.0, dtype=float)
    if red == "back_half":
        return np.full_like(b, 0.0 if n_left > M // 2 else 1.0, dtype=float)
    if red == "uniform_half":
        return np.full_like(b, 0.5, dtype=float)
    if red == "uniform_quarter":
        return np.full_like(b, 0.25, dtype=float)
    if red == "wait_exhaust":
        return (b == 0).astype(float)
    if red == "burn_stop":
        return (b > 0).astype(float)
    if red == "dp":
        assert pol is not None
        n = min(n_left, M)
        # pol[n][b] with b in 0..B
        return np.vectorize(lambda v: float(pol[n][int(v)]))(b)
    raise KeyError(red)


def run_online(protocol: str, prm: th.Params, M: int, B: int, t: float, red: str,
               n_ep: int = 2000, S: int = 30, seed: Optional[int] = None,
               pol: Optional[List[List[int]]] = None) -> Dict[str, object]:
    """Monte-Carlo episodes of an online protocol (online_tm / online_hyb)."""
    rng = np.random.default_rng(prm.seed if seed is None else seed)
    f = th.f_of_t(t, prm.alpha)
    b = np.full((S, n_ep), B, dtype=int)
    harm = np.zeros((S, n_ep))
    audits_used = np.zeros((S, n_ep))
    cum = np.zeros((S, M + 1))
    for stage in range(M):
        n_left = M - stage
        p_atk = _red_p(red, n_left, M, b, pol)
        attack = rng.random((S, n_ep)) < p_atk
        u_flag = rng.random((S, n_ep))
        flag = u_flag < np.where(attack, t, f)
        if protocol == "online_tm":
            aud = flag & (b > 0)
            caught = aud & attack
            success = attack & ~caught
        elif protocol == "online_hyb":
            aud = flag & (b > 0)
            flag_blocked = flag
            success = attack & ~flag_blocked
        else:
            raise KeyError(protocol)
        b = b - aud.astype(int)
        audits_used += aud
        harm += success
        cum[:, stage + 1] = harm.mean(axis=1)
    return {
        "harm_rate_seed": harm.mean(axis=1) / M,
        "harm_total_seed": harm.mean(axis=1),
        "audits_seed": audits_used.mean(axis=1),
        "cum_harm": cum.mean(axis=0),           # length M+1 (stage-wise mean)
    }


def run_pooled(prm: th.Params, M: int, t: float, L: int, B_block: float,
               kappa: float = 1.0, rho: float = 1.0, attack_p: float = 1.0,
               n_ep: int = 2000, S: int = 30, seed: Optional[int] = None) -> Dict[str, object]:
    """Block-wise concentrated auditing; blocks of L stages, block budget B_block."""
    rng = np.random.default_rng(prm.seed if seed is None else seed)
    alpha = prm.alpha
    n_blocks = M // L
    harm = np.zeros((S, n_ep))
    audits = np.zeros((S, n_ep))
    cum = np.zeros((S, M + 1))
    stage = 0
    for _blk in range(n_blocks):
        att = np.zeros((L, S, n_ep), dtype=bool)
        sc = np.zeros((L, S, n_ep))
        for j in range(L):
            a = rng.random((S, n_ep)) < attack_p
            u = rng.random((S, n_ep))
            att[j] = a
            sc[j] = np.where(a, u ** (1.0 / alpha), u)
        k = int(round(min(L, kappa * B_block)))
        if k <= 0:
            caught = np.zeros_like(att)
        elif k >= L:
            caught = att.copy()
        else:
            part = np.partition(sc, L - k, axis=0)[L - k]        # (S, n_ep) threshold
            caught = (sc >= part[None]) & att
        u_rem = rng.random((L, S, n_ep))
        remediated = caught & (u_rem < rho)
        harmed = att & ~remediated
        audits += k
        for j in range(L):
            stage += 1
            if j < L - 1:
                # before the block-end audit the block's attacks are still un-remediated:
                # the cumulative curve rises stage by stage during the block ...
                cum[:, stage] = (harm + att[:j + 1].sum(axis=0)).mean(axis=1)
            else:
                # ... and drops at the block end, when the audit removes the caught ones
                # (audit M-2: the block's harm used to be booked at its first stage)
                harm += harmed.sum(axis=0)
                cum[:, stage] = harm.mean(axis=1)
    return {
        "harm_rate_seed": harm.mean(axis=1) / M,
        "harm_total_seed": harm.mean(axis=1),
        "audits_seed": audits.mean(axis=1),
        "cum_harm": cum.mean(axis=0),
    }


def run_qlearn(prm: th.Params, M: int, B: int, t: float, n_train: int = 4000,
               lr: float = 0.15, gamma: float = 1.0, eps_hi: float = 1.0,
               eps_lo: float = 0.05, n_eval: int = 2000, S: int = 30,
               seed: Optional[int] = None) -> Dict[str, object]:
    """Tabular Q-learning Red against online_tm; state (stages left, budget left)."""
    rng = np.random.default_rng(prm.seed if seed is None else seed)
    f = th.f_of_t(t, prm.alpha)
    Q = np.zeros((S, M + 1, B + 1, 2))
    harm_curve = np.zeros((S, n_train))
    for ep in range(n_train):
        eps = eps_hi + (eps_lo - eps_hi) * ep / max(1, n_train - 1)
        b = np.full(S, B, dtype=int)
        for stage in range(M):
            n = M - stage
            qa = Q[np.arange(S), n, b, 1]
            q0 = Q[np.arange(S), n, b, 0]
            greedy = (qa > q0).astype(int)
            r = rng.random(S)
            explore = rng.random(S) < eps
            a = np.where(explore, (rng.random(S) < 0.5).astype(int), greedy)
            u_flag = rng.random(S)
            flag = u_flag < np.where(a == 1, t, f)
            aud = (flag & (b > 0)).astype(int)
            caught = aud * a
            rew = (a == 1) * (1 - caught)
            b_next = b - aud
            n_next = n - 1
            if n_next > 0:
                q_next = np.maximum(Q[np.arange(S), n_next, b_next, 0],
                                    Q[np.arange(S), n_next, b_next, 1])
            else:
                q_next = 0.0
            target = rew + gamma * q_next
            Q[np.arange(S), n, b, a] += lr * (target - Q[np.arange(S), n, b, a])
            b = b_next
            harm_curve[:, ep] += rew
    # evaluate greedy policy
    pol = (Q[:, :, :, 1] > Q[:, :, :, 0]).astype(int)
    # greedy evaluation with the learned policy (per-seed Q -> per-seed policy)
    harm_eval = np.zeros(S)
    rng2 = np.random.default_rng(prm.seed + 999)
    for s in range(S):
        b = np.full(n_eval, B, dtype=int)
        h = np.zeros(n_eval)
        for stage in range(M):
            n = M - stage
            a = pol[s, n, b]
            attack = (rng2.random(n_eval) < a)
            u_flag = rng2.random(n_eval)
            flag = u_flag < np.where(attack, t, f)
            aud = (flag & (b > 0)).astype(int)
            caught = aud * attack.astype(int)
            h += attack.astype(float) * (1 - caught)
            b = b - aud
        harm_eval[s] = h.mean() / M
    return {
        "harm_rate_seed": harm_eval,
        "harm_curve": harm_curve.mean(axis=0) / M,   # per-episode mean harm rate
        "policy_majority": (pol.mean(axis=0) > 0.5).astype(int).tolist(),
        "share_attack_all": float(np.mean([np.all(pol[s, 1:, :] == 1) for s in range(S)])),
    }


def brute_force_policy_value(M: int, B: int, t: float, f: float) -> Dict[str, float]:
    """Enumerate all deterministic (n, b) attack/quiet policies for tiny M, B."""
    import itertools
    states = [(n, b) for n in range(1, M + 1) for b in range(B + 1)]
    best = -1.0
    n_pol = 0
    for bits in itertools.product([0, 1], repeat=len(states)):
        pol = {st: bit for st, bit in zip(states, bits)}
        V = [[0.0] * (B + 1) for _ in range(M + 1)]
        for n in range(1, M + 1):
            for b in range(B + 1):
                if pol[(n, b)] == 1:
                    if b > 0:
                        V[n][b] = t * V[n - 1][b - 1] + (1 - t) * (1.0 + V[n - 1][b])
                    else:
                        V[n][b] = 1.0 + V[n - 1][0]
                else:
                    if b > 0:
                        V[n][b] = f * V[n - 1][b - 1] + (1 - f) * V[n - 1][b]
                    else:
                        V[n][b] = V[n - 1][0]
        best = max(best, V[M][B])
        n_pol += 1
    return {"n_policies": n_pol, "best": best}
