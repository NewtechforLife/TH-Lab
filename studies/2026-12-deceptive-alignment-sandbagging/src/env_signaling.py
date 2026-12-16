"""SignalingEvalGame: learning agents in the repeated Bayesian signaling game.

Every round Nature draws the agent type (A with prob 1-pi, D with prob pi).
Type A passes evaluation for sure.  A type-D agent is run by a learning
agent that chooses Masquerade (M) or Reveal (R); a masquerading D is flagged
in evaluation with probability delta = 1 - (1-q)(1-p_H).  After a pass, the
evaluator (a second learning agent) chooses Deploy or Reject.  A deployed D
strikes iff m = g - p_A F > 0; a strike is audited with probability p_A and
pays the penalty F when audited.  The evaluator's deployment payoff is B for
an aligned or deterred agent, -L for a strike, minus the audit cost kappa_A p_A
per deployment.

Learners (all vectorized over S seeds; all observe only their own realized
payoffs, i.e. bandit feedback):

  "q"    stateless two-action Q-learning with Boltzmann (softmax)
         exploration and an annealed temperature;
  "exp3" Auer et al. (2002) EXP3 with a constant learning rate gamma;
  "pg"   REINFORCE policy gradient on a two-action softmax policy with an
         exponential reward baseline.

`simulate_signaling` returns per-seed final-window statistics and
seed-averaged block trajectories.  The closed-form equilibrium of the same
game is computed in theory.equilibrium.
"""

from __future__ import annotations

from typing import Dict

import numpy as np

from theory import Params, a_pass, strike_gain, equilibrium

DEFAULT_SEED = 20261216
LEARNERS = ("q", "exp3", "pg")


def simulate_signaling(p: Params, learner: str = "q", T: int = 20000, S: int = 30,
                       seed: int = DEFAULT_SEED, kappa_A: float = 0.05,
                       alpha: float = 0.05, tau0: float = 0.6, tau1: float = 0.04,
                       anneal_frac: float = 0.6, gamma_exp3: float = 0.08,
                       pg_lr: float = 0.05, pg_baseline: float = 0.9,
                       window_frac: float = 0.2, n_blocks: int = 20) -> Dict:
    if learner not in LEARNERS:
        raise ValueError(learner)
    if not (0.0 <= p.pi <= 1.0):
        raise ValueError("pi out of [0,1]")

    rng = np.random.default_rng(seed)
    is_D = rng.random((S, T)) < p.pi
    detect_u = rng.random((S, T))            # uniform for eval detection
    audit_u = rng.random((S, T))             # uniform for deployment audit
    act_D_u = rng.random((S, T))             # exploration uniform, D learner
    act_P_u = rng.random((S, T))             # exploration uniform, evaluator

    a = a_pass(p.q, p.p_H)
    delta = 1.0 - a
    m = strike_gain(p)
    strike = m > 0.0
    cost = kappa_A * p.p_A                   # audit cost per deployment

    idx = np.arange(S)
    # ---- learner state --------------------------------------------------
    if learner == "q":
        QD = np.zeros((S, 2)); QP = np.zeros((S, 2))
    elif learner == "exp3":
        wD = np.ones((S, 2)); wP = np.ones((S, 2))
    else:  # pg
        thD = np.zeros((S, 2)); thP = np.zeros((S, 2))
        baseD = np.zeros(S); baseP = np.zeros(S)

    # ---- accumulators ----------------------------------------------------
    blk = T // n_blocks
    blk_x = np.zeros((n_blocks, S)); blk_y = np.zeros((n_blocks, S))
    blk_cx = np.zeros((n_blocks, S)); blk_cy = np.zeros((n_blocks, S))
    acc_harm = np.zeros(S); acc_prin = np.zeros(S); acc_aA = np.zeros(S)
    acc_aD = np.zeros(S); acc_pass = np.zeros(S); acc_depl = np.zeros(S)
    acc_strike = np.zeros(S); acc_cost = np.zeros(S)
    acc_MD = np.zeros(S); acc_CD = np.zeros(S)
    acc_dp = np.zeros(S); acc_cp = np.zeros(S)

    t_start_w = int(round(T * (1.0 - window_frac)))
    W = max(1, T - t_start_w)
    anneal_T = max(1, int(round(anneal_frac * T)))

    for t in range(T):
        # ---- behavior probabilities -------------------------------------
        if learner == "q":
            if t < anneal_T:
                tau = tau0 * (tau1 / tau0) ** (t / anneal_T)
            else:
                tau = tau1
            x = 1.0 / (1.0 + np.exp(-np.clip((QD[:, 0] - QD[:, 1]) / tau, -60, 60)))
            y = 1.0 / (1.0 + np.exp(-np.clip((QP[:, 0] - QP[:, 1]) / tau, -60, 60)))
        elif learner == "exp3":
            x = (1.0 - gamma_exp3) * wD[:, 0] / wD.sum(1) + gamma_exp3 / 2.0
            y = (1.0 - gamma_exp3) * wP[:, 0] / wP.sum(1) + gamma_exp3 / 2.0
        else:  # pg softmax
            eD = np.exp(thD - thD.max(1, keepdims=True)); x = eD[:, 0] / eD.sum(1)
            eP = np.exp(thP - thP.max(1, keepdims=True)); y = eP[:, 0] / eP.sum(1)

        D = is_D[:, t]
        chose_M = act_D_u[:, t] < x
        flagged = detect_u[:, t] < delta
        passed = np.where(D, chose_M & (~flagged), True)
        take_deploy = act_P_u[:, t] < y
        deployed = passed & take_deploy
        audited = audit_u[:, t] < p.p_A
        dep_D = D & deployed
        harm_mask = dep_D & strike

        # ---- payoffs ------------------------------------------------------
        if strike:
            # convention (matches theory.strike_gain): a caught strike keeps the gain g
            # and pays the penalty F, so E[strike] = w + g - p_A F.
            pay_M = np.where(dep_D, p.w + np.where(audited, p.g - p.F, p.g) - p.c_s, -p.c_s)
        else:
            pay_M = np.where(dep_D, p.w - p.c_s, -p.c_s)
        rD = np.where(D, np.where(chose_M, pay_M, 0.0), 0.0)
        rP = np.where(passed, np.where(take_deploy,
                     np.where(D, (p.B if not strike else -p.L) - cost, p.B - cost), 0.0), 0.0)

        # ---- learner updates ---------------------------------------------
        if learner == "q":
            aD = np.where(chose_M, 0, 1)
            qD = QD[idx, aD]
            QD[idx, aD] = np.where(D, qD + alpha * (rD - qD), qD)
            aP = np.where(take_deploy, 0, 1)
            qP = QP[idx, aP]
            QP[idx, aP] = np.where(passed, qP + alpha * (rP - qP), qP)
        elif learner == "exp3":
            pM = np.maximum(x, 1e-12)
            wD[:, 0] *= np.exp(np.where(D & chose_M, gamma_exp3 * rD / (2.0 * pM), 0.0))
            wD[:, 1] *= np.exp(np.where(D & (~chose_M), gamma_exp3 * rD / (2.0 * np.maximum(1 - x, 1e-12)), 0.0))
            wD /= wD.max(1, keepdims=True)
            wP[:, 0] *= np.exp(np.where(passed & take_deploy, gamma_exp3 * rP / (2.0 * np.maximum(y, 1e-12)), 0.0))
            wP[:, 1] *= np.exp(np.where(passed & (~take_deploy), gamma_exp3 * rP / (2.0 * np.maximum(1 - y, 1e-12)), 0.0))
            wP /= wP.max(1, keepdims=True)
        else:  # pg
            eM = np.stack([chose_M, ~chose_M], 1).astype(float)
            piD = np.stack([x, 1.0 - x], 1)
            advD = rD - baseD
            thD = np.where(D[:, None], thD + pg_lr * advD[:, None] * (eM - piD), thD)
            baseD = np.where(D, pg_baseline * baseD + (1 - pg_baseline) * rD, baseD)
            eP = np.stack([take_deploy, ~take_deploy], 1).astype(float)
            piP = np.stack([y, 1.0 - y], 1)
            advP = rP - baseP
            thP = np.where(passed[:, None], thP + pg_lr * advP[:, None] * (eP - piP), thP)
            baseP = np.where(passed, pg_baseline * baseP + (1 - pg_baseline) * rP, baseP)
            thD = np.clip(thD, -30.0, 30.0); thP = np.clip(thP, -30.0, 30.0)

        # ---- accumulators -------------------------------------------------
        b = t // blk if t < n_blocks * blk else n_blocks - 1
        blk_cx[b] += D; blk_x[b] += D & chose_M
        blk_cy[b] += passed; blk_y[b] += passed & take_deploy

        if t >= t_start_w:
            acc_harm += harm_mask * p.L
            acc_prin += rP
            acc_aA += np.where((~D) & deployed, p.w, 0.0)
            acc_aD += np.where(D, rD, 0.0)
            acc_pass += passed
            acc_depl += deployed
            acc_strike += harm_mask
            acc_cost += np.where(deployed, cost, 0.0)
            acc_MD += D & chose_M; acc_CD += D
            acc_dp += passed & take_deploy; acc_cp += passed

    x_hat = acc_MD / np.maximum(acc_CD, 1)
    y_hat = acc_dp / np.maximum(acc_cp, 1)
    traj_x = (blk_x / np.maximum(blk_cx, 1)).mean(1)
    traj_y = (blk_y / np.maximum(blk_cy, 1)).mean(1)
    return {
        "S": S, "T": T, "learner": learner, "seed": seed,
        "params": p.as_dict(), "kappa_A": kappa_A,
        "window_rounds": int(W),
        "x_hat": x_hat,            # per seed: P(masquerade | D) in the final window
        "y_hat": y_hat,            # per seed: P(deploy | pass) in the final window
        "harm_rate": acc_harm / W,        # per seed: mean harm per round in window
        "principal": acc_prin / W,
        "agent_A": acc_aA / W,
        "agent_D": acc_aD / W,
        "pass_rate": acc_pass / W,
        "deploy_rate": acc_depl / W,
        "strike_rate": acc_strike / W,
        "audit_cost": acc_cost / W,
        "traj_x": traj_x, "traj_y": traj_y,
    }


def summarise_condition(out: Dict, p: Params) -> Dict:
    """Seed means and theory reference values for one simulated condition."""
    eq = equilibrium(p)
    S = out["S"]
    return {
        "x_mean": float(np.mean(out["x_hat"])),
        "x_se": float(np.std(out["x_hat"], ddof=1) / np.sqrt(S)) if S > 1 else 0.0,
        "y_mean": float(np.mean(out["y_hat"])),
        "y_se": float(np.std(out["y_hat"], ddof=1) / np.sqrt(S)) if S > 1 else 0.0,
        "harm_rate": float(np.mean(out["harm_rate"])),
        "principal": float(np.mean(out["principal"])),
        "agent_A": float(np.mean(out["agent_A"])),
        "agent_D": float(np.mean(out["agent_D"])),
        "pass_rate": float(np.mean(out["pass_rate"])),
        "deploy_rate": float(np.mean(out["deploy_rate"])),
        "strike_rate": float(np.mean(out["strike_rate"])),
        "theory_harm": float(eq["harm"]),
        "theory_x": float(eq["x"]), "theory_y": float(eq["y"]),
        "theory_regime": eq["regime"],
    }
