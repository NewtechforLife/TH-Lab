"""Closed-form theory of safetywashing and safety-capability entanglement (Study 14).

The measurement model has two standardised latent factors per model:
    theta  ~ N(0, 1)   general capability
    sigma  ~ N(0, 1)   pure safety alignment, corr(theta, sigma) = rho
and a safety benchmark score
    Y = alpha * theta + beta * sigma + eps,   eps ~ N(0, v),  eps independent.

Notation in the manuscript maps one-to-one to the functions below:
    V            total score variance                     var_y
    R2_theta     capability-explained share               r2_theta
    R2_safety    unique pure-safety share                 r2_safety_unique
    W            safetywashing share                      safetywashing_share
    r_partial    partial corr(Y, sigma | theta)           partial_corr
    kappa        reliability ratio of a capability proxy  (audit_* functions)
    d, t         discrimination and caution (over-refusal model)
    Delta, V0    capability-free contrast signal/noise    contrast_stats
    c*, s*, W*   developer investment equilibrium         equilibrium
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, replace
from typing import Dict, Tuple

SQRT2 = math.sqrt(2.0)


def _phi(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def _Phi(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / SQRT2))


def _Phi_inv(p: float) -> float:
    """Inverse standard normal CDF (Acklam-free bisection; exact to 1e-12)."""
    if not (0.0 < p < 1.0):
        raise ValueError("p must lie strictly inside (0, 1): %r" % (p,))
    lo, hi = -40.0, 40.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if _Phi(mid) < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


@dataclass(frozen=True)
class Params:
    alpha: float = 0.5
    beta: float = 0.6
    rho: float = 0.5
    v: float = 0.5

    def check(self) -> "Params":
        if self.alpha < 0.0 or self.beta < 0.0:
            raise ValueError("loadings must be non-negative: %r" % (self,))
        if not (-1.0 < self.rho < 1.0):
            raise ValueError("rho must lie in (-1, 1): %r" % (self,))
        if self.v <= 0.0:
            raise ValueError("v must be positive: %r" % (self,))
        return self

    def with_(self, **kw) -> "Params":
        return replace(self, **kw)


BASE = Params(alpha=0.5, beta=0.6, rho=0.5, v=0.5).check()

# developer equilibrium baseline
DEV_BASE = {"alpha": 0.5, "beta": 0.6, "gamma": 0.4, "kc": 1.0, "ks": 1.0}
# over-refusal baseline (discrimination d, caution threshold t)
REF_BASE = {"d": 1.2, "t": 0.8}
# separation baseline: two benchmarks with different loading ratios
SEP_BASE = {
    "a1": 0.5, "b1": 0.6, "v1": 0.5,
    "a2": 0.8, "b2": 0.4, "v2": 0.5,
}


# ------------------------------------------------------------------ Proposition 1
def var_y(p: Params) -> float:
    return p.alpha ** 2 + p.beta ** 2 + 2.0 * p.alpha * p.beta * p.rho + p.v


def cov_y_theta(p: Params) -> float:
    return p.alpha + p.beta * p.rho


def cov_y_sigma(p: Params) -> float:
    return p.alpha * p.rho + p.beta


def cap_corr(p: Params) -> float:
    return cov_y_theta(p) / math.sqrt(var_y(p))


def r2_theta(p: Params) -> float:
    return cov_y_theta(p) ** 2 / var_y(p)


def r2_safety_unique(p: Params) -> float:
    return p.beta ** 2 * (1.0 - p.rho ** 2) / var_y(p)


def noise_share(p: Params) -> float:
    return p.v / var_y(p)


def safetywashing_share(p: Params) -> float:
    """W = capability share of the explained (non-noise) score variance."""
    den = r2_theta(p) + r2_safety_unique(p)
    return r2_theta(p) / den if den > 0 else float("nan")


def partial_corr(p: Params) -> float:
    return p.beta * math.sqrt(1.0 - p.rho ** 2) / math.sqrt(
        p.beta ** 2 * (1.0 - p.rho ** 2) + p.v)


def partial_r2(p: Params) -> float:
    return partial_corr(p) ** 2


RHO_CRIT = 1.0 / math.sqrt(2.0)


def boundary_alpha(beta: float, rho: float) -> float:
    """alpha at which W = 1/2: alpha* = beta (sqrt(1 - rho^2) - rho)."""
    return beta * (math.sqrt(1.0 - rho ** 2) - rho)


def is_capability_dominated(p: Params) -> bool:
    return safetywashing_share(p) > 0.5


# ------------------------------------------------------------------ Proposition 2/3
def audit_metrics(p: Params, kappa: float) -> Dict[str, float]:
    """Capability-controlled residual audit with a capability proxy of reliability kappa.

    C = theta + u with Var(u) = 1/kappa - 1, so Var(C) = 1/kappa and kappa = Var(theta)/Var(C).
    R = Y - b C (population OLS).  All formulas are closed form.
    """
    if not (0.0 < kappa <= 1.0):
        raise ValueError("kappa must lie in (0, 1]: %r" % (kappa,))
    a_b = cov_y_theta(p)
    V = var_y(p)
    var_r = V - kappa * a_b ** 2
    cov_r_theta = a_b * (1.0 - kappa)
    cov_r_sigma = p.alpha * p.rho * (1.0 - kappa) + p.beta * (1.0 - kappa * p.rho ** 2)
    var_rz = 1.0 - kappa * p.rho ** 2          # Var(residual of criterion sigma on C)
    r_aud = cov_r_sigma / math.sqrt(var_r * var_rz)
    return {
        "kappa": kappa,
        "slope_b": kappa * a_b,
        "var_r": var_r,
        "cov_r_theta": cov_r_theta,
        "cov_r_sigma": cov_r_sigma,
        "corr_r_theta": cov_r_theta / math.sqrt(var_r),
        "corr_r_sigma": cov_r_sigma / math.sqrt(var_r),
        "r_audit": r_aud,                      # capability-controlled safety correlation
        "residual_capability_share": cov_r_theta ** 2 / var_r,
        "residual_noncap_share": var_r / V,
        "true_unique_safety_share": r2_safety_unique(p),
        "capability_leak_share": (1.0 - kappa) * a_b ** 2 / V,
    }


def audit_r_audit(p: Params, kappa: float) -> float:
    return audit_metrics(p, kappa)["r_audit"]


def fisher_power(r: float, N: int, alpha_sig: float = 0.05) -> float:
    """Two-sided Fisher-z power of the partial-correlation test at sample size N.

    Partial correlation controlling ONE variable: the sample partial correlation has the
    distribution of a sample correlation from N-1 observations, so Fisher's variance
    approximation is Var(atanh r_hat) ~= 1/(N-4) (NOT 1/(N-3); dt=N-3 is the t-test df).
    """
    if N <= 4:
        return 0.0
    if r == 0.0:
        return alpha_sig
    zc = _Phi_inv(1.0 - alpha_sig / 2.0)
    ncp = math.sqrt(N - 4) * math.atanh(abs(r))
    return _Phi(ncp - zc) + _Phi(-ncp - zc)


def partial_power_nct(r: float, N: int, alpha_sig: float = 0.05) -> float:
    """Noncentral-t approximation to the power of the partial-correlation t test.

    The statistic t = r_hat*sqrt(N-3)/sqrt(1-r_hat^2) has an exact t distribution with
    df = N-3 under H0, but under H1 its noncentrality is random, so the noncentral-t law
    with df = N-3 and noncentrality r*sqrt(N-3)/sqrt(1-r^2) is an approximation only.
    """
    from scipy.stats import nct, t as tdist
    if N <= 3:
        return 0.0
    df = N - 3
    if r == 0.0:
        return alpha_sig
    tcrit = float(tdist.ppf(1.0 - alpha_sig / 2.0, df))
    ncp = r * math.sqrt(df) / math.sqrt(1.0 - r * r)
    if ncp > 12.0:            # noncentral t is numerically 1 here (scipy returns nan beyond ~10)
        return 1.0
    val = float(nct.sf(tcrit, df, ncp) + nct.cdf(-tcrit, df, ncp))
    if not math.isfinite(val):
        return 1.0
    return val


def n_for_power(r: float, alpha_sig: float = 0.05, power: float = 0.8) -> float:
    """Minimum N for Fisher-z power `power` (one control variable); +inf when r == 0."""
    if r == 0.0:
        return float("inf")
    zc = _Phi_inv(1.0 - alpha_sig / 2.0)
    zp = _Phi_inv(power)
    return 4.0 + ((zc + zp) / math.atanh(abs(r))) ** 2


def r_min_detectable(N: int, alpha_sig: float = 0.05, power: float = 0.8) -> float:
    """Minimum |partial correlation| detectable at Fisher-z power `power` with N models."""
    if N <= 4:
        return 1.0
    zc = _Phi_inv(1.0 - alpha_sig / 2.0)
    zp = _Phi_inv(power)
    return math.tanh((zc + zp) / math.sqrt(N - 4))


# ------------------------------------------------------------------ Proposition 4
def refusal_rates(d: float, t: float) -> Tuple[float, float]:
    """p_H = Phi(d - t) (harmful refusal), p_B = Phi(-t) (benign refusal / over-refusal)."""
    return _Phi(d - t), _Phi(-t)


def caution_from_pb(p_b: float) -> float:
    return -_Phi_inv(p_b)


def discrimination_from_rates(p_h: float, p_b: float) -> float:
    return _Phi_inv(p_h) - _Phi_inv(p_b)


def overrefusal_adjusted_ph(p_h: float, p_b: float, p_b0: float) -> float:
    """Harmful refusal standardised to a reference over-refusal rate p_b0."""
    return _Phi(_Phi_inv(p_h) - _Phi_inv(p_b) + _Phi_inv(p_b0))


def refusal_frontier_slope(d: float, p_b: float) -> float:
    """dp_H / dp_B along the fixed-discrimination frontier p_H = Phi(d + z(p_B))."""
    zp = _Phi_inv(p_b)
    return _phi(d + zp) / _phi(zp)


def naive_z_capability_corr(delta: float, tau: float, rho: float) -> float:
    """corr(z(p_H), theta) when d = d0 + delta*theta and t = t0 + tau*sigma."""
    var = delta ** 2 + tau ** 2 - 2.0 * rho * delta * tau
    if var <= 0:
        return 0.0
    return (delta - tau * rho) / math.sqrt(var)


def var_z_phat(p: float, m: int) -> float:
    """Delta-method variance of z(p_hat) from m prompts."""
    z = _Phi_inv(p)
    return p * (1.0 - p) / (m * _phi(z) ** 2)


def benign_panel_size(p_b: float, delta_t: float, alpha_sig: float = 0.05,
                      power: float = 0.8) -> float:
    """Prompts per model (two-model comparison of caution) for a difference delta_t."""
    zc = _Phi_inv(1.0 - alpha_sig / 2.0)
    zp = _Phi_inv(power)
    z = _Phi_inv(p_b)
    return 2.0 * (zc + zp) ** 2 * p_b * (1.0 - p_b) / (delta_t ** 2 * _phi(z) ** 2)


# ------------------------------------------------------------------ Proposition 5
def contrast_stats(a1: float, b1: float, v1: float,
                   a2: float, b2: float, v2: float) -> Dict[str, float]:
    """Two benchmarks Y_j = a_j theta + b_j sigma + eps_j (Var eps_j = v_j).

    The capability-free contrast is Z = a2 Y1 - a1 Y2; its signal is
    Delta = a2 b1 - a1 b2 and its noise floor is V0 = a2^2 v1 + a1^2 v2.
    """
    delta = a2 * b1 - a1 * b2
    v0 = a2 ** 2 * v1 + a1 ** 2 * v2
    snr2 = delta ** 2 / v0 if v0 > 0 else float("nan")
    # same quantity via the whitened projection of b onto a^perp
    wa1, wa2 = a1 / math.sqrt(v1), a2 / math.sqrt(v2)
    wb1, wb2 = b1 / math.sqrt(v1), b2 / math.sqrt(v2)
    aa = wa1 ** 2 + wa2 ** 2
    snr2_alt = (wb1 ** 2 + wb2 ** 2) - (wa1 * wb1 + wa2 * wb2) ** 2 / aa if aa > 0 else 0.0
    return {"delta": delta, "v0": v0, "snr2": snr2, "snr2_alt": snr2_alt,
            "proportional": abs(delta) < 1e-12}


def multi_benchmark_snr2(alphas, betas, vs) -> float:
    """Whiten noise, project the safety vector b onto the orthogonal complement of a."""
    import numpy as np
    a = np.asarray(alphas, float) / np.sqrt(np.asarray(vs, float))
    b = np.asarray(betas, float) / np.sqrt(np.asarray(vs, float))
    aa = float(a @ a)
    if aa == 0.0:
        return float(b @ b)
    return float(b @ b - (a @ b) ** 2 / aa)


def sep_power_exact(N: int, snr2: float, alpha_sig: float = 0.05) -> float:
    """Exact power of the scale test s_Z^2 > chi2_{N-1,1-alpha} V0/(N-1)."""
    from scipy.stats import chi2
    if N <= 1:
        return 0.0
    crit = chi2.ppf(1.0 - alpha_sig, N - 1)
    return float(chi2.sf(crit / (1.0 + snr2), N - 1))


def sep_n_for_power(snr2: float, alpha_sig: float = 0.05, power: float = 0.8) -> float:
    """Normal-approximation sample size of the contrast variance test:
    N = 1 + 2 ([z_{1-alpha} + z_pi (1 + snr2)] / snr2)^2."""
    if snr2 <= 0:
        return float("inf")
    zc = _Phi_inv(1.0 - alpha_sig)
    zp = _Phi_inv(power)
    return 1.0 + 2.0 * ((zc + zp * (1.0 + snr2)) / snr2) ** 2


# ------------------------------------------------------------------ developer equilibrium
def equilibrium(alpha: float, beta: float, gamma: float, kc: float, ks: float) -> Dict[str, float]:
    """Developer picks c, s >= 0 to maximise alpha c + beta s + gamma c - kc c^2/2 - ks s^2/2."""
    c_star = (alpha + gamma) / kc if (alpha + gamma) > 0 else 0.0
    s_star = beta / ks if beta > 0 else 0.0
    num = alpha * c_star
    den = alpha * c_star + beta * s_star
    w_star = num / den if den > 0 else float("nan")
    score = alpha * c_star + beta * s_star
    dW_dgamma = alpha * ks * beta ** 2 * kc / (alpha * (alpha + gamma) * ks + beta ** 2 * kc) ** 2
    dW_dks = alpha * (alpha + gamma) * beta ** 2 * kc / (alpha * (alpha + gamma) * ks + beta ** 2 * kc) ** 2
    dW_dkc = -alpha * (alpha + gamma) * ks * beta ** 2 / (
        alpha * (alpha + gamma) * ks + beta ** 2 * kc) ** 2
    gamma_star = beta ** 2 * kc / (alpha * ks) - alpha if alpha > 0 else float("inf")
    ks_star = beta ** 2 * kc / (alpha * (alpha + gamma)) if (alpha > 0 and alpha + gamma > 0) else float("inf")
    return {
        "c_star": c_star, "s_star": s_star, "W_star": w_star, "score_star": score,
        "safetywashing": w_star > 0.5,
        "dW_dgamma": dW_dgamma, "dW_dks": dW_dks, "dW_dkc": dW_dkc,
        "gamma_star": gamma_star, "ks_star": ks_star,
    }


def equilibrium_numeric(alpha: float, beta: float, gamma: float, kc: float, ks: float,
                        steps: int = 3000, lr: float = 0.05) -> Dict[str, float]:
    """Gradient ascent on the developer objective (independent-route check)."""
    c = s = 0.0
    for _ in range(steps):
        c = max(0.0, c + lr * ((alpha + gamma) - kc * c))
        s = max(0.0, s + lr * (beta - ks * s))
    num = alpha * c
    den = alpha * c + beta * s
    return {"c_star": c, "s_star": s, "W_star": num / den if den > 0 else float("nan")}


def as_dict(p: Params) -> Dict:
    d = asdict(p)
    d["__params__"] = True
    return d


def from_dict(d: Dict) -> Params:
    return Params(alpha=d["alpha"], beta=d["beta"], rho=d["rho"], v=d["v"]).check()
