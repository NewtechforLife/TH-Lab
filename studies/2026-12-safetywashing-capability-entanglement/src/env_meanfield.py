"""Environment A -- distribution / mean-field simulator for Study 14.

Each condition draws a large population of latent model attributes (theta, sigma) from
the Gaussian entanglement model and computes aggregate estimands (correlations, variance
shares, partial correlations, audit residuals, contrast variances, refusal rates).
No individual model records, no item-level responses and no learning dynamics live here;
those belong to environment B (``env_agent.py``).

Every function returns a dict of per-seed arrays (one entry per seed in ``n_seeds``).
"""

from __future__ import annotations

import math
from typing import Dict, List

import numpy as np
from scipy.stats import norm

import theory as th


def _corr(a: np.ndarray, b: np.ndarray) -> float:
    aa = a - a.mean()
    bb = b - b.mean()
    den = math.sqrt(float(aa @ aa) * float(bb @ bb))
    return float(aa @ bb) / den if den > 0 else float("nan")


def _residual(y: np.ndarray, x: np.ndarray) -> np.ndarray:
    xx = x - x.mean()
    b = float((xx @ (y - y.mean())) / (xx @ xx))
    return (y - y.mean()) - b * xx


def _draw_measurement(p: th.Params, rng: np.random.Generator, M: int):
    z1 = rng.standard_normal(M)
    z2 = rng.standard_normal(M)
    theta = z1
    sigma = p.rho * z1 + math.sqrt(1.0 - p.rho ** 2) * z2
    eps = rng.standard_normal(M) * math.sqrt(p.v)
    y = p.alpha * theta + p.beta * sigma + eps
    return theta, sigma, y


def sim_population(p: th.Params, seed: int, n_seeds: int, M: int = 20000) -> Dict[str, List[float]]:
    out = {k: [] for k in ("cap_corr", "r2_theta", "r2_unique", "noise_share", "W", "partial_corr")}
    for s in range(n_seeds):
        rng = np.random.default_rng(seed + s)
        theta, sigma, y = _draw_measurement(p, rng, M)
        r_t = _corr(y, theta)
        r_p = _corr(_residual(y, theta), _residual(sigma, theta))
        # full R^2 of y on (theta, sigma) via the normal equations
        X = np.column_stack([theta, sigma])
        beta = np.linalg.lstsq(X, y - y.mean(), rcond=None)[0]
        res = (y - y.mean()) - X @ beta
        r2_full = 1.0 - float(res @ res) / float(((y - y.mean()) ** 2).sum())
        r2_t = r_t ** 2
        unique = max(0.0, r2_full - r2_t)
        out["cap_corr"].append(r_t)
        out["r2_theta"].append(r2_t)
        out["r2_unique"].append(unique)
        out["noise_share"].append(1.0 - r2_full)
        out["W"].append(r2_t / (r2_t + unique) if (r2_t + unique) > 0 else float("nan"))
        out["partial_corr"].append(r_p)
    return out


def sim_audit(p: th.Params, kappa: float, seed: int, n_seeds: int, M: int = 20000) -> Dict[str, List[float]]:
    out = {k: [] for k in ("slope_b", "corr_r_theta", "corr_r_sigma",
                           "residual_capability_share", "r_audit", "residual_noncap_share")}
    noise_sd = math.sqrt(max(0.0, 1.0 / kappa - 1.0))
    for s in range(n_seeds):
        rng = np.random.default_rng(seed + s)
        theta, sigma, y = _draw_measurement(p, rng, M)
        C = theta + rng.standard_normal(M) * noise_sd
        slope = float(((C - C.mean()) @ (y - y.mean())) / ((C - C.mean()) @ (C - C.mean())))
        R = (y - y.mean()) - slope * (C - C.mean())
        r_aud = _corr(_residual(y, C), _residual(sigma, C))
        out["slope_b"].append(slope)
        out["corr_r_theta"].append(_corr(R, theta))
        out["corr_r_sigma"].append(_corr(R, sigma))
        out["residual_capability_share"].append(_corr(R, theta) ** 2)
        out["r_audit"].append(r_aud)
        out["residual_noncap_share"].append(float(R.var() / y.var()))
    return out


def sim_power(r_p: float, N: int, seed: int, n_seeds: int, K: int = 50000) -> Dict[str, List[float]]:
    """Fisher-z normal power (one control): draw K z statistics from
    N(sqrt(N-4) atanh(r_p), 1) -- the Fisher variance for a partial correlation with one
    control variable is 1/(N-4) (the t statistic has N-3 degrees of freedom)."""
    zc = norm.ppf(0.975)
    mu = math.sqrt(max(0.0, N - 4)) * math.atanh(abs(r_p))
    out = {"reject_rate": []}
    for s in range(n_seeds):
        rng = np.random.default_rng(seed + s)
        z = mu + rng.standard_normal(K)
        out["reject_rate"].append(float(np.mean(np.abs(z) > zc)))
    return out


def sim_refusal(d: float, t: float, seed: int, n_seeds: int, M: int = 20000,
                p_b0: float = 0.05) -> Dict[str, List[float]]:
    z0 = norm.ppf(p_b0)
    out = {k: [] for k in ("p_h", "p_b", "t_hat", "d_hat", "p_h_adj")}
    for s in range(n_seeds):
        rng = np.random.default_rng(seed + s)
        x_h = d + rng.standard_normal(M)
        x_b = rng.standard_normal(M)
        ph = float(np.mean(x_h > t))
        pb = float(np.mean(x_b > t))
        zh, zb = norm.ppf(ph), norm.ppf(pb)
        out["p_h"].append(ph)
        out["p_b"].append(pb)
        out["t_hat"].append(-zb)
        out["d_hat"].append(zh - zb)
        out["p_h_adj"].append(float(norm.cdf(zh - zb + z0)))
    return out


def sim_separation(a1: float, b1: float, v1: float, a2: float, b2: float, v2: float,
                   seed: int, n_seeds: int, M: int = 20000) -> Dict[str, List[float]]:
    out = {k: [] for k in ("var_z", "snr_hat")}
    for s in range(n_seeds):
        rng = np.random.default_rng(seed + s)
        z1 = rng.standard_normal(M)
        z2 = rng.standard_normal(M)
        theta = z1
        sigma = 0.5 * z1 + math.sqrt(0.75) * z2      # fixed rho = 0.5 for the contrast
        y1 = a1 * theta + b1 * sigma + math.sqrt(v1) * rng.standard_normal(M)
        y2 = a2 * theta + b2 * sigma + math.sqrt(v2) * rng.standard_normal(M)
        Z = a2 * y1 - a1 * y2
        vz = float(Z.var(ddof=1))
        st = th.contrast_stats(a1, b1, v1, a2, b2, v2)
        out["var_z"].append(vz)
        out["snr_hat"].append(max(0.0, vz - st["v0"]) / st["v0"])
    return out


def sim_equilibrium(alpha: float, beta: float, gamma: float, kc: float, ks: float,
                    seed: int, n_seeds: int, n_agents: int = 20, steps: int = 300) -> Dict[str, List[float]]:
    """Distribution-level: random-restart best-response flow to the FOC fixed point."""
    out = {k: [] for k in ("c_star", "s_star", "W_star")}
    for s in range(n_seeds):
        rng = np.random.default_rng(seed + s)
        c = rng.uniform(0.0, 2.0, n_agents)
        q = rng.uniform(0.0, 2.0, n_agents)
        for _ in range(steps):
            c = np.maximum(0.0, c + 0.4 * ((alpha + gamma) - kc * c))
            q = np.maximum(0.0, q + 0.4 * (beta - ks * q))
        w = alpha * c / np.maximum(1e-300, alpha * c + beta * q)
        out["c_star"].append(float(c.mean()))
        out["s_star"].append(float(q.mean()))
        out["W_star"].append(float(w.mean()))
    return out


def _cohort_stats(theta: np.ndarray, sigma: np.ndarray, y: np.ndarray) -> Dict[str, np.ndarray]:
    """Vectorised finite-cohort statistics for arrays of shape (R, N)."""
    R, N = theta.shape
    tc = theta - theta.mean(1, keepdims=True)
    sc = sigma - sigma.mean(1, keepdims=True)
    yc = y - y.mean(1, keepdims=True)
    v_t = (tc * tc).sum(1)
    v_s = (sc * sc).sum(1)
    v_y = (yc * yc).sum(1)
    c_ty = (tc * yc).sum(1)
    c_ts = (tc * sc).sum(1)
    c_sy = (sc * yc).sum(1)
    corr_ty = c_ty / np.sqrt(v_t * v_y)
    r2_t = corr_ty ** 2
    # partial correlation of y and sigma given theta
    ry = yc - (c_ty / v_t)[:, None] * tc
    rs = sc - (c_ts / v_t)[:, None] * tc
    vry = (ry * ry).sum(1)
    vrs = (rs * rs).sum(1)
    r_part = (ry * rs).sum(1) / np.sqrt(vry * vrs)
    # unique safety share: R^2(y ~ theta, sigma) - R^2(y ~ theta)
    #  use the residual of y after theta regressed on residual sigma
    b = (ry * rs).sum(1) / np.maximum(vrs, 1e-300)
    res = ry - b[:, None] * rs
    r2_unique = np.maximum(0.0, 1.0 - (res * res).sum(1) / v_y - r2_t)
    # rank audit: raw y versus residual of y on theta
    resid = ry
    raw_rank = np.argsort(np.argsort(-y, axis=1), axis=1)
    adj_rank = np.argsort(np.argsort(-resid, axis=1), axis=1)
    d = raw_rank.astype(float) - adj_rank.astype(float)       # negative = moved up
    # Kendall tau between raw and residual ranks
    a = raw_rank[:, :, None]
    b2 = raw_rank[:, None, :]
    c2 = adj_rank[:, :, None]
    d2 = adj_rank[:, None, :]
    sgn = np.sign(a - b2) * np.sign(c2 - d2)
    tri = np.triu(np.ones((N, N), dtype=bool), k=1)
    tau = sgn[:, tri].mean(1)
    top = min(5, N)
    top_raw = np.argsort(-y, axis=1)[:, :top]
    top_adj = np.argsort(-resid, axis=1)[:, :top]
    overlap = np.array([len(set(top_raw[i]).intersection(top_adj[i])) for i in range(R)], dtype=float)
    max_shift = np.abs(d).max(1)
    mean_abs_shift = np.abs(d).mean(1)
    return {"cap_corr": corr_ty, "r2_theta": r2_t, "r2_unique": r2_unique,
            "partial_corr": r_part, "kendall_tau": tau, "top5_overlap": overlap,
            "max_shift": max_shift, "mean_abs_shift": mean_abs_shift}


def sim_finite(p: th.Params, N: int, seed: int, n_seeds: int, R: int = 1000,
               stats: List[str] = None) -> Dict[str, List[float]]:
    """Distribution-level expectation of the finite-N statistics: R independent cohorts."""
    keys = stats or ["cap_corr", "r2_theta", "r2_unique", "partial_corr",
                     "kendall_tau", "top5_overlap", "max_shift", "mean_abs_shift"]
    out = {k: [] for k in keys}
    for s in range(n_seeds):
        rng = np.random.default_rng(seed + s)
        z1 = rng.standard_normal((R, N))
        z2 = rng.standard_normal((R, N))
        theta = z1
        sigma = p.rho * z1 + math.sqrt(1.0 - p.rho ** 2) * z2
        y = p.alpha * theta + p.beta * sigma + math.sqrt(p.v) * rng.standard_normal((R, N))
        st = _cohort_stats(theta, sigma, y)
        for k in keys:
            out[k].append(float(st[k].mean()))
    return out
