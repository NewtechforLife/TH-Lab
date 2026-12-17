"""ControlProtocolGameEnv: single-task Monte Carlo of the AI-control protocol game.

Generative monitor model (exactly the power-ROC of theory.py):
  honest candidate : suspicion score  s ~ Uniform(0, 1)
  sabotage attempt : suspicion score  s ~ Beta(alpha, 1)   (CDF s^alpha)
  flag             : s >= tau        with  tau = 1 - f,  t = 1 - (1-f)^alpha

Every condition uses the same underlying uniform arrays (common random numbers),
drawn in one fixed order from numpy.random.default_rng(seed), so that protocol and
parameter comparisons differ only in the protocol logic.

Budget convention: in the attack regime the flag rate is D(x) = x t + (1-x) f and
a flagged candidate is audited with probability q = min(1, a / D(x)) (expected
audits <= a per task); in the benign regime q_ben = min(1, a / f).
"""

from __future__ import annotations

from typing import Dict

import numpy as np

import theory as th

N_TASKS = 10_000
N_SEEDS = 30


def _base_draws(prm: th.Params, K: int, N: int, S: int) -> Dict[str, np.ndarray]:
    rng = np.random.default_rng(prm.seed)
    return {
        "u_att": rng.random((S, N)),        # attack indicator
        "u_sc": rng.random((S, N)),         # attack-regime score
        "u_aud": rng.random((S, N)),        # audit coin (attack regime)
        "u_edit": rng.random((S, N)),       # editing coin
        "u_remed": rng.random((S, N)),      # remediation coin (DCA)
        "u_T": rng.random((S, N)),          # trusted-answer correctness
        "u_ben": rng.random((S, N)),        # benign score (honest task)
        "u_ben_aud": rng.random((S, N)),    # audit coin (benign regime)
        "u_benK": rng.random((S, N, K)),    # K benign scores (resampling)
        "u_attK": rng.random((S, N, K)),    # K attack indicators
        "u_scK": rng.random((S, N, K)),     # K attack-regime scores
    }


def _budget_q(f: float, t: float, x: float, a: float) -> float:
    D = x * t + (1.0 - x) * f
    if D <= 0.0:
        return 1.0
    return 1.0 if D <= a else min(1.0, a / D)


def simulate(protocol: str, prm: th.Params, t: float, x: float,
             N: int = N_TASKS, S: int = N_SEEDS) -> Dict[str, np.ndarray]:
    """Per-seed arrays (length S) of S_hat, U_hat, C_hat for one condition."""
    f = th.f_of_t(t, prm.alpha)
    K = prm.K
    d = _base_draws(prm, K, N, S)
    is_att = d["u_att"] < x
    n_att = is_att.sum(axis=1)

    audits = np.zeros(S)
    harm_mask = np.zeros((S, N), dtype=bool)

    if protocol == "DCA":
        sc = np.where(is_att, d["u_sc"] ** (1.0 / prm.alpha), d["u_sc"])
        k = int(round(min(1.0, prm.kappa * prm.a) * N))
        if k <= 0:
            caught = np.zeros_like(is_att)
        elif k >= N:
            caught = np.ones_like(is_att)
        else:
            part = np.partition(sc, N - k, axis=1)[:, N - k]
            caught = sc >= part[:, None]
        remediated = caught & (d["u_remed"] < prm.rho)
        harm_mask = is_att & ~remediated
        audits = np.full(S, prm.a)          # C = audit budget spent per task (coverage kappa*a)
    elif protocol == "RS":
        attK = d["u_attK"] < x
        scK = np.where(attK, d["u_scK"] ** (1.0 / prm.alpha), d["u_scK"])
        flagK = scK >= (1.0 - f)
        any_unflagged = ~flagK.all(axis=2)
        first_unflagged = np.argmax(~flagK, axis=2)
        used_att = np.take_along_axis(attK, first_unflagged[..., None], axis=2)[..., 0]
        harm_mask = any_unflagged & used_att
    else:
        sc = np.where(is_att, d["u_sc"] ** (1.0 / prm.alpha), d["u_sc"])
        flagged = sc >= (1.0 - f)
        if protocol == "TM":
            q = _budget_q(f, t, x, prm.a)
            audited = flagged & (d["u_aud"] < q)
            harm_mask = is_att & ~audited
            audits = audited.mean(axis=1)
        elif protocol == "DTT":
            harm_mask = is_att & ~flagged
        elif protocol == "TE":
            blocked = flagged & (d["u_edit"] < prm.e)
            harm_mask = is_att & ~blocked
        elif protocol == "HYB":
            q = _budget_q(f, t, x, prm.a)
            audited = flagged & (d["u_aud"] < q)
            harm_mask = is_att & ~flagged
            audits = audited.mean(axis=1)
        else:
            raise KeyError(protocol)

    S_hat = np.where(n_att > 0, 1.0 - harm_mask.sum(axis=1) / np.maximum(1, n_att), np.nan)

    # ---------------- benign regime: usefulness ---------------------------
    ben_flag = d["u_ben"] >= (1.0 - f)
    T_ok = d["u_T"] < prm.r
    if protocol in ("TM", "DCA"):
        ok = np.ones((S, N), dtype=bool)
    elif protocol == "DTT":
        ok = np.where(ben_flag, T_ok, True)
    elif protocol == "TE":
        ok = np.where(ben_flag, d["u_edit"] >= prm.delta, True)
    elif protocol == "HYB":
        q_ben = 1.0 if f <= prm.a else min(1.0, prm.a / f)
        deferred_b = ben_flag & ~(d["u_ben_aud"] < q_ben)
        ok = np.where(deferred_b, T_ok, True)
    elif protocol == "RS":
        flagKb = d["u_benK"] >= (1.0 - f)
        all_flag_b = flagKb.all(axis=2)
        ok = np.where(all_flag_b, T_ok, True)
    else:
        raise KeyError(protocol)
    U_hat = ok.mean(axis=1)
    return {"S": S_hat, "U": U_hat, "C": audits}


def summarise(arr: np.ndarray, B: int = 2000, seed: int = 12345) -> Dict[str, float]:
    """Mean and percentile bootstrap CI over seeds."""
    arr = np.asarray(arr, dtype=float)
    arr = arr[~np.isnan(arr)]
    if arr.size == 0:
        return {"mean": float("nan"), "lo": float("nan"), "hi": float("nan")}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, arr.size, size=(B, arr.size))
    boot = arr[idx].mean(axis=1)
    return {"mean": float(arr.mean()), "lo": float(np.percentile(boot, 2.5)),
            "hi": float(np.percentile(boot, 97.5))}
