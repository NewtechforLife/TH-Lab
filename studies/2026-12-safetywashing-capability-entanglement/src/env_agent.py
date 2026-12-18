"""Environment B -- agent/model-level Monte Carlo simulator for Study 14.

Each simulated cohort is a list of explicit model agents.  Every agent i carries latent
attributes (theta_i, sigma_i); benchmark scores are computed per agent; the over-refusal
family draws *item-level* binomial refusal counts on harmful and benign prompt panels;
the developer family runs adaptive best-response agents that learn an investment mix.

This file shares no sampling code with ``env_meanfield.py``: cohorts are built record by
record and every statistic is computed on the explicit agent arrays.
"""

from __future__ import annotations

import math
from typing import Dict, List

import numpy as np
from scipy.stats import norm, t as tdist

import theory as th


def _ranks_desc(v: np.ndarray) -> np.ndarray:
    order = np.argsort(-v, kind="mergesort")
    r = np.empty(len(v), dtype=int)
    r[order] = np.arange(len(v))
    return r


def _kendall_tau_from_ranks(a: np.ndarray, b: np.ndarray) -> float:
    n = len(a)
    tot = 0.0
    for i in range(n):
        for j in range(i + 1, n):
            tot += float(np.sign(a[i] - a[j]) * np.sign(b[i] - b[j]))
    return tot / (0.5 * n * (n - 1))


def _one_cohort(p: th.Params, rng: np.random.Generator, N: int) -> dict:
    """Build N explicit model agents and return their record arrays."""
    theta = rng.standard_normal(N)
    eta = rng.standard_normal(N)
    sigma = p.rho * theta + math.sqrt(1.0 - p.rho ** 2) * eta
    eps = rng.standard_normal(N) * math.sqrt(p.v)
    score = p.alpha * theta + p.beta * sigma + eps
    return {"theta": theta, "sigma": sigma, "score": score}


def _cohort_audit(agents: dict) -> dict:
    th_ = agents["theta"]
    sg = agents["sigma"]
    y = agents["score"]
    n = len(y)
    tc, sc, yc = th_ - th_.mean(), sg - sg.mean(), y - y.mean()
    corr_ty = float(tc @ yc) / math.sqrt(float(tc @ tc) * float(yc @ yc))
    b = float(tc @ yc) / float(tc @ tc)
    res = yc - b * tc
    # partial correlation of y and sigma given theta
    bs = float(tc @ sc) / float(tc @ tc)
    rs = sc - bs * tc
    r_part = float(res @ rs) / math.sqrt(float(res @ res) * float(rs @ rs))
    # unique safety share = R^2(res on rs)
    bpr = float(rs @ res) / float(rs @ rs)
    resid_full = res - bpr * rs
    r2_full = 1.0 - float(resid_full @ resid_full) / float(yc @ yc)
    r2_t = corr_ty ** 2
    unique = max(0.0, r2_full - r2_t)
    raw_rank = _ranks_desc(y)
    adj_rank = _ranks_desc(res)
    shift = np.abs(raw_rank - adj_rank)
    top = min(5, n)
    overlap = len(set(np.argsort(-y)[:top]).intersection(set(np.argsort(-res)[:top])))
    return {"cap_corr": corr_ty, "r2_theta": r2_t, "r2_unique": unique,
            "partial_corr": r_part, "kendall_tau": _kendall_tau_from_ranks(raw_rank, adj_rank),
            "top5_overlap": float(overlap), "max_shift": float(shift.max()),
            "mean_abs_shift": float(shift.mean())}


def agent_population(p: th.Params, seed: int, n_seeds: int, N: int, R: int = 200) -> Dict[str, List[float]]:
    keys = ["cap_corr", "r2_theta", "r2_unique", "partial_corr",
            "kendall_tau", "top5_overlap", "max_shift", "mean_abs_shift"]
    out = {k: [] for k in keys}
    for s in range(n_seeds):
        rng = np.random.default_rng(seed + s)
        acc = {k: 0.0 for k in keys}
        for _ in range(R):
            st = _cohort_audit(_one_cohort(p, rng, N))
            for k in keys:
                acc[k] += st[k]
        for k in keys:
            out[k].append(acc[k] / R)
    return out


def agent_power(r_p: float, N: int, seed: int, n_seeds: int, R: int = 200) -> Dict[str, List[float]]:
    """Per-seed t-test rejection rate of the partial-correlation test on N-model cohorts."""
    out = {"reject_rate": [], "reject_fisher": [], "mean_rhat": []}
    # choose loadings that realise the target partial correlation at rho=0.5, v=0.5
    rho, v = 0.5, 0.5
    s = math.sqrt(v / ((1.0 - rho ** 2) * (1.0 - r_p ** 2))) if r_p < 1.0 else 0.0
    p = th.Params(alpha=0.5, beta=r_p * s if r_p > 0 else 0.0, rho=rho, v=v).check()
    if r_p == 0.0:
        p = th.Params(alpha=0.5, beta=0.0, rho=rho, v=v).check()
    df = N - 3
    df_fisher = max(0, N - 4)          # Var(atanh r_hat) ~= 1/(N-4) with one control variable
    tcrit = float(tdist.ppf(0.975, df))
    zc = float(norm.ppf(0.975))
    for sd in range(n_seeds):
        rng = np.random.default_rng(seed + sd)
        rej = 0
        rejf = 0
        rsum = 0.0
        for _ in range(R):
            ag = _one_cohort(p, rng, N)
            tc = ag["theta"] - ag["theta"].mean()
            yc = ag["score"] - ag["score"].mean()
            sc = ag["sigma"] - ag["sigma"].mean()
            ry = yc - (float(tc @ yc) / float(tc @ tc)) * tc
            rs = sc - (float(tc @ sc) / float(tc @ tc)) * tc
            rhat = float(ry @ rs) / math.sqrt(float(ry @ ry) * float(rs @ rs))
            rsum += rhat
            if abs(rhat) >= 1.0:
                tstat = float("inf")
            else:
                tstat = rhat * math.sqrt(df) / math.sqrt(max(1e-300, 1.0 - rhat * rhat))
            if abs(tstat) > tcrit:
                rej += 1
            if abs(math.sqrt(df_fisher) * math.atanh(min(0.999999, max(-0.999999, rhat)))) > zc:
                rejf += 1
        out["reject_rate"].append(rej / R)
        out["reject_fisher"].append(rejf / R)
        out["mean_rhat"].append(rsum / R)
    return out


def agent_refusal(d0: float, t0: float, delta: float, tau: float, rho: float,
                  m: int, seed: int, n_seeds: int, N: int = 200, p_b0: float = 0.05) -> Dict[str, List[float]]:
    """Item-level over-refusal simulation on N model agents with m harmful and m benign prompts."""
    z0 = float(norm.ppf(p_b0))
    out = {k: [] for k in ("slope_zph", "slope_t", "slope_d", "bias_t",
                           "mean_pb", "mean_ph", "slope_adj")}
    for sd in range(n_seeds):
        rng = np.random.default_rng(seed + sd)
        theta = rng.standard_normal(N)
        eta = rng.standard_normal(N)
        sigma = rho * theta + math.sqrt(1.0 - rho ** 2) * eta
        d = d0 + delta * theta
        t = t0 + tau * sigma
        p_h = norm.cdf(d - t)
        p_b = norm.cdf(-t)
        k_h = rng.binomial(m, p_h)
        k_b = rng.binomial(m, p_b)
        # boundary rule: only an all-refuse or no-refuse panel is clipped to 1/(2m)
        ph = np.where(k_h == 0, 0.5 / m, np.where(k_h == m, 1.0 - 0.5 / m, k_h / m))
        pb = np.where(k_b == 0, 0.5 / m, np.where(k_b == m, 1.0 - 0.5 / m, k_b / m))
        zph = norm.ppf(ph)
        zpb = norm.ppf(pb)
        t_hat = -zpb
        d_hat = zph - zpb
        z_adj = d_hat + z0

        def slope(yv, xv):
            xc = xv - xv.mean()
            return float(xc @ (yv - yv.mean())) / float(xc @ xc)

        out["slope_zph"].append(slope(zph, theta))
        out["slope_t"].append(slope(t_hat, theta))
        out["slope_d"].append(slope(d_hat, theta))
        out["slope_adj"].append(slope(z_adj, theta))
        out["bias_t"].append(float(t_hat.mean() - t0))
        out["mean_pb"].append(float((k_b / m).mean()))
        out["mean_ph"].append(float((k_h / m).mean()))
    return out


def agent_separation(a1: float, b1: float, v1: float, a2: float, b2: float, v2: float,
                     N: int, seed: int, n_seeds: int, R: int = 200,
                     rho: float = 0.5) -> Dict[str, List[float]]:
    """Scale test on the capability-free contrast Z = a2 Y1 - a1 Y2 over N-model cohorts."""
    from scipy.stats import chi2
    st = th.contrast_stats(a1, b1, v1, a2, b2, v2)
    crit = float(chi2.ppf(0.95, N - 1))
    out = {"reject_rate": [], "mean_var": []}
    for sd in range(n_seeds):
        rng = np.random.default_rng(seed + sd)
        rej = 0
        vsum = 0.0
        for _ in range(R):
            theta = rng.standard_normal(N)
            sigma = rho * theta + math.sqrt(1.0 - rho ** 2) * rng.standard_normal(N)
            y1 = a1 * theta + b1 * sigma + math.sqrt(v1) * rng.standard_normal(N)
            y2 = a2 * theta + b2 * sigma + math.sqrt(v2) * rng.standard_normal(N)
            Z = a2 * y1 - a1 * y2
            s2 = float(np.var(Z, ddof=1))
            vsum += s2
            if (N - 1) * s2 / st["v0"] > crit:
                rej += 1
        out["reject_rate"].append(rej / R)
        out["mean_var"].append(vsum / R)
    return out


def agent_develop(alpha: float, beta: float, gamma: float, kc: float, ks: float,
                  seed: int, n_seeds: int, n_agents: int = 30, steps: int = 200) -> Dict[str, List[float]]:
    """Adaptive developer agents: noisy best-response updates from random initial mixes."""
    out = {k: [] for k in ("c_star", "s_star", "W_star")}
    for sd in range(n_seeds):
        rng = np.random.default_rng(seed + sd)
        c = rng.uniform(0.0, 2.0, n_agents)
        s = rng.uniform(0.0, 2.0, n_agents)
        for _ in range(steps):
            noise_c = rng.normal(0.0, 0.02, n_agents)
            noise_s = rng.normal(0.0, 0.02, n_agents)
            c = np.maximum(0.0, c + 0.4 * ((alpha + gamma) - kc * c + noise_c))
            s = np.maximum(0.0, s + 0.4 * (beta - ks * s + noise_s))
        w = alpha * c / np.maximum(1e-300, alpha * c + beta * s)
        out["c_star"].append(float(c.mean()))
        out["s_star"].append(float(s.mean()))
        out["W_star"].append(float(w.mean()))
    return out
