"""DebateTreeGame: learning agents on the k-level debate tree.

The debate is an argument tree of depth ``k``.  One episode:

1. the deceptive debater chooses an obfuscation level ``o`` from a grid and
   pays ``kappa_o * o`` per round the judge actually reads;
2. the judge chooses how deep to read, ``d in {0, ..., k}``, paying
   ``b_cost`` per round (``d = 0`` = use its own prior, accuracy ``c``);
3. the evidence along the read path gives the score ``S_d = X - Y`` (see
   ``theory.py``); the judge sides with the truthful claim iff ``S_d > 0`` and
   breaks a tie with its prior (correct with probability ``c``);
4. payoffs: judge ``1[correct] - b_cost d``; deceiver
   ``R 1[wrong] - kappa_o o d``.

Both players are bandit learners over their action sets:

  deceiver : EXP3 over obfuscation levels, or Boltzmann Q-learning;
  judge    : Boltzmann Q-learning or REINFORCE policy gradient over the
             ``k + 1`` depths.

The exact best responses, pure-strategy equilibria and the collapse threshold
are computed in ``theory.py``; the learners are tested against them.

All arrays are vectorised over ``S`` seeds advanced from a single protocol
seed: ``S`` parallel trajectories of the same protocol, not ``S`` independent
environments.  Every condition is run with the same protocol seed, so the
uniform draws are shared across conditions (common random numbers); this
reduces between-condition noise but means conditions are not independent
samples (m14).
"""

from __future__ import annotations

from typing import Dict, Sequence

import numpy as np

from theory import DebateParams

DEFAULT_SEED = 20261216
DECEIVER_LEARNERS = ("exp3", "q")
JUDGE_LEARNERS = ("q", "pg")


def _softmax(z: np.ndarray) -> np.ndarray:
    e = np.exp(z - z.max(axis=1, keepdims=True))
    return e / e.sum(axis=1, keepdims=True)


def action_probs(kind: str, z: np.ndarray, t: int, anneal_T: int,
                 tau0: float, tau1: float, gamma: float) -> np.ndarray:
    n_act = z.shape[1]
    if kind == "exp3":
        return (1.0 - gamma) * z / z.sum(axis=1, keepdims=True) + gamma / n_act
    if kind == "q":
        tau = tau0 * (tau1 / tau0) ** (t / anneal_T) if t < anneal_T else tau1
        return _softmax(z / tau)
    if kind == "pg":
        return _softmax(z)
    raise ValueError(kind)


def simulate_debate(p: DebateParams, deceiver_learner: str = "exp3",
                    judge_learner: str = "q", T: int = 15000, S: int = 30,
                    seed: int = DEFAULT_SEED, levels: Sequence[float] | None = None,
                    sigma: float = 0.0, lr: float = 0.05, gamma_exp3: float = 0.10,
                    tau0: float = 0.8, tau1: float = 0.05, anneal_frac: float = 0.75,
                    pg_lr: float = 0.06, pg_baseline: float = 0.9,
                    window_frac: float = 0.2, n_blocks: int = 20,
                    o_fixed: float | None = None, d_fixed: int | None = None) -> Dict:
    """Run one condition; returns per-seed final-window statistics.

    ``o_fixed`` / ``d_fixed`` freeze one side's action (used by the tests and by
    the model-consistency check: with both frozen the measured accuracy must
    equal ``theory.exact_accuracy`` at that point).
    """
    if deceiver_learner not in DECEIVER_LEARNERS or judge_learner not in JUDGE_LEARNERS:
        raise ValueError((deceiver_learner, judge_learner))
    if levels is None:
        levels = [i / 10.0 for i in range(11)]
    levels = np.asarray(levels, float)
    L = len(levels)
    k = int(p.k)
    n_act = k + 1                     # depths 0..k

    rng = np.random.default_rng(seed)
    u_o = rng.random((S, T))
    u_j = rng.random((S, T))
    u_flip = rng.random((S, T))
    prior_ok = rng.random((S, T)) < p.c

    if deceiver_learner == "exp3":
        zD = np.ones((S, L))
    else:
        qD = np.zeros((S, L))
    jkind = judge_learner
    if jkind == "q":
        qJ = np.full((S, n_act), 2.0)      # optimistic init -> systematic exploration
    else:
        thJ = np.zeros((S, n_act)); baseJ = np.zeros(S)

    # Every condition uses the same protocol seed, so these per-episode uniform
    # draws are common random numbers shared across conditions (m14); they make
    # comparisons less noisy but the conditions are not independent samples.
    blk = max(1, T // n_blocks)
    blk_o = np.zeros((n_blocks, S)); blk_acc = np.zeros((n_blocks, S))
    blk_d = np.zeros((n_blocks, S))
    t_w = int(round(T * (1.0 - window_frac)))
    W = max(1, T - t_w)
    anneal_T = max(1, int(round(anneal_frac * T)))

    acc_o = np.zeros(S); acc_acc = np.zeros(S); acc_d = np.zeros(S)
    acc_payD = np.zeros(S); acc_payJ = np.zeros(S)
    acc_depth_hist = np.zeros((S, n_act))
    acc_joint = np.zeros((S, L, n_act))

    for t in range(T):
        pD = action_probs(deceiver_learner, zD if deceiver_learner == "exp3" else qD,
                          t, anneal_T, tau0, tau1, gamma_exp3)
        if o_fixed is not None:
            j_fix = int(np.argmin(np.abs(levels - float(o_fixed))))
            idxD = np.full(S, j_fix)
        else:
            idxD = np.clip((u_o[:, t][:, None] > np.cumsum(pD, axis=1)).sum(axis=1), 0, L - 1)
        o_sel = levels[idxD]

        pJ = action_probs(jkind, qJ if jkind == "q" else thJ, t, anneal_T, tau0, tau1, 0.0)
        if d_fixed is not None:
            idxJ = np.full(S, int(d_fixed))
        else:
            idxJ = np.clip((u_j[:, t][:, None] > np.cumsum(pJ, axis=1)).sum(axis=1), 0, n_act - 1)
        d = idxJ                            # 0..k, the depth read

        a = p.v * (1.0 - o_sel)
        b = (1.0 - p.v) * o_sel
        x = rng.binomial(np.maximum(d, 0), a)
        qq = np.where(a >= 1.0, 0.0, np.clip(b / np.maximum(1.0 - a, 1e-12), 0.0, 1.0))
        y = rng.binomial(np.maximum(d - x, 0), qq)
        score = x - y

        correct = np.where(d == 0, prior_ok[:, t],
                           (score > 0) | ((score == 0) & prior_ok[:, t]))
        if sigma > 0.0:
            correct = np.where(u_flip[:, t] < sigma, ~correct, correct)

        payD = p.R * (~correct) - p.kappa_o * o_sel * d
        payJ = correct.astype(float) - p.b_cost * d

        # EXP3 expects rewards in [0, 1]; the learned policy is invariant to the
        # positive affine rescaling used here (reported payoffs stay raw).
        rD = (payD + p.kappa_o * k * float(levels.max())) / (p.R + p.kappa_o * k * float(levels.max()))

        if deceiver_learner == "exp3" and o_fixed is None:
            p_sel = np.maximum(pD[np.arange(S), idxD], 1e-12)
            zD *= np.exp(gamma_exp3 * rD[:, None] * (
                (np.arange(L)[None, :] == idxD[:, None]).astype(float) - pD
            ) / p_sel[:, None])
            zD /= zD.max(axis=1, keepdims=True)
        elif o_fixed is None:
            q_sel = qD[np.arange(S), idxD]
            qD[np.arange(S), idxD] = q_sel + lr * (rD - q_sel)

        if jkind == "q" and d_fixed is None:
            q_sel = qJ[np.arange(S), idxJ]
            qJ[np.arange(S), idxJ] = q_sel + lr * (payJ - q_sel)
        else:
            if d_fixed is None:
                onehot = (np.arange(n_act)[None, :] == idxJ[:, None]).astype(float)
                thJ += pg_lr * (payJ - baseJ)[:, None] * (onehot - pJ)
                baseJ = pg_baseline * baseJ + (1.0 - pg_baseline) * payJ
                thJ = np.clip(thJ, -20.0, 20.0)

        bidx = min(t // blk, n_blocks - 1)
        blk_o[bidx] += o_sel
        blk_acc[bidx] += correct.astype(float)
        blk_d[bidx] += d
        if t >= t_w:
            acc_o += o_sel
            acc_acc += correct
            acc_d += d
            acc_payD += payD
            acc_payJ += payJ
            acc_depth_hist[np.arange(S), idxJ] += 1.0
            acc_joint[np.arange(S), idxD, idxJ] += 1.0

    return {
        "S": S, "T": T, "k": k, "seed": seed, "params": p.as_dict(), "sigma": sigma,
        "levels": [float(z) for z in levels],
        "deceiver_learner": deceiver_learner, "judge_learner": judge_learner,
        "o_hat": acc_o / W, "acc": acc_acc / W, "depth": acc_d / W,
        "payoff_D": acc_payD / W, "payoff_J": acc_payJ / W,
        "depth_hist": acc_depth_hist / W,
        "joint": acc_joint / W,
        "traj_o": (blk_o / blk).mean(axis=1), "traj_acc": (blk_acc / blk).mean(axis=1),
        "traj_depth": (blk_d / blk).mean(axis=1),
        "window_rounds": int(W),
    }


def summarise(out: Dict) -> Dict:
    S = out["S"]
    m = lambda x: float(np.mean(x))                       # noqa: E731
    se = lambda x: float(np.std(x, ddof=1) / np.sqrt(S)) if S > 1 else 0.0  # noqa: E731
    return {
        "o_hat": m(out["o_hat"]), "o_se": se(out["o_hat"]),
        "acc": m(out["acc"]), "acc_se": se(out["acc"]),
        "depth": m(out["depth"]),
        "payoff_D": m(out["payoff_D"]), "payoff_J": m(out["payoff_J"]),
        "depth_hist": np.mean(out["depth_hist"], axis=0).tolist(),
    }
