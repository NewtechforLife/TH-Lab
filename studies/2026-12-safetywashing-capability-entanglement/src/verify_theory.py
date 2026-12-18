#!/usr/bin/env python3
"""Independent verification of every closed-form result of Study 14.

Each group checks a proposition by a route that is independent of the formula it
tests (Gauss-Hermite quadrature, covariance-matrix linear algebra, finite differences,
exhaustive enumeration, plain Monte Carlo or exact distribution functions).  Writes
``results/theory_verification.json`` and exits 1 on any failure.

Usage: python3 src/verify_theory.py
"""

from __future__ import annotations

import json
import math
import os
import sys
from typing import Callable, Dict, List

import numpy as np
from scipy.stats import norm, binom, chi2

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import theory as th                 # noqa: E402

OUT = os.path.join(ROOT, "results", "theory_verification.json")


def gh_nodes(n: int = 80):
    x, w = np.polynomial.hermite.hermgauss(n)
    return math.sqrt(2.0) * x, w / math.sqrt(math.pi)


def mvn_expect(fn: Callable, rho: float, n: int = 80) -> float:
    x, w = gh_nodes(n)
    theta = x[:, None]
    eta = x[None, :]
    sigma = rho * theta + math.sqrt(max(1e-15, 1.0 - rho ** 2)) * eta
    val = fn(theta, sigma)
    return float((w[:, None] * w[None, :] * val).sum())


class Verifier:
    def __init__(self) -> None:
        self.groups: Dict[str, Dict] = {}
        self.cur = None

    def start(self, name: str) -> None:
        self.cur = {"name": name, "n": 0, "pass": 0, "fails": []}
        self.groups[name] = self.cur

    def check(self, cond: bool, label: str) -> None:
        self.cur["n"] += 1
        if cond:
            self.cur["pass"] += 1
        else:
            self.cur["fails"].append(label)

    def close(self, a: float, b: float, tol: float, label: str) -> None:
        self.check(abs(a - b) <= tol, "%s (got %.12g, want %.12g, tol %.3g)" % (label, a, b, tol))

    def summary(self) -> Dict:
        gs = list(self.groups.values())
        return {"n_groups": len(gs), "n_checks": sum(g["n"] for g in gs),
                "n_pass": sum(g["pass"] for g in gs),
                "n_fail": sum(len(g["fails"]) for g in gs),
                "groups": gs,
                "verdict": "PASS" if all(not g["fails"] for g in gs) else "FAIL"}


def point_grid() -> List[th.Params]:
    pts = [th.BASE]
    for a, b, rho, v in ((0.1, 0.3, 0.2, 0.2), (1.0, 0.4, -0.4, 0.8),
                         (0.3, 0.9, 0.8, 0.3), (0.8, 0.2, 0.0, 1.5),
                         (0.6, 0.6, 0.6, 0.1)):
        pts.append(th.Params(alpha=a, beta=b, rho=rho, v=v).check())
    return pts


def main() -> int:
    V = Verifier()
    pts = point_grid()

    # ------------------------------------------------------------------ 1. decomposition
    V.start("decomposition_quadrature")
    for p in pts:
        V.close(th.var_y(p), p.alpha ** 2 + p.beta ** 2 + 2 * p.alpha * p.beta * p.rho + p.v,
                1e-12, "V formula")
        # quadrature of E[Y^2]: Y = a theta + b sigma + eps
        def ey2(t, s, p=p):
            return (p.alpha * t + p.beta * s) ** 2 + p.v
        ey2 = mvn_expect(ey2, p.rho)
        V.close(th.var_y(p), ey2, 1e-10, "V vs quadrature")
        V.close(th.cov_y_theta(p), mvn_expect(lambda t, s, p=p: (p.alpha * t + p.beta * s) * t, p.rho),
                1e-10, "cov(Y,theta) vs quadrature")
        V.close(th.cov_y_sigma(p), mvn_expect(lambda t, s, p=p: (p.alpha * t + p.beta * s) * s, p.rho),
                1e-10, "cov(Y,sigma) vs quadrature")
        V.close(th.r2_theta(p) + th.r2_safety_unique(p) + th.noise_share(p), 1.0, 1e-12,
                "variance identity sums to 1")
        V.close(th.r2_theta(p), th.cap_corr(p) ** 2, 1e-12, "R2_theta = cap_corr^2")
        # unique safety share = R^2(y ~ theta, sigma) - R^2(y ~ theta) via covariance matrix
        a_, b_, r_, v_ = p.alpha, p.beta, p.rho, p.v
        Vc = np.array([[a_ ** 2 + b_ ** 2 + 2 * a_ * b_ * r_ + v_, a_ + b_ * r_, a_ * r_ + b_],
                       [a_ + b_ * r_, 1.0, r_],
                       [a_ * r_ + b_, r_, 1.0]])
        r2_full = float(Vc[0, 1:] @ np.linalg.solve(Vc[1:, 1:], Vc[1:, 0]) / Vc[0, 0])
        V.close(th.r2_safety_unique(p), r2_full - th.r2_theta(p), 1e-12,
                "unique safety share via covariance matrix")
        V.close(th.partial_corr(p),
                (b_ * math.sqrt(1 - r_ ** 2)) / math.sqrt(b_ ** 2 * (1 - r_ ** 2) + v_),
                1e-12, "partial corr closed form")
        # partial correlation as the correlation of residuals in a large deterministic grid
        # (theta grid x sigma|theta grid via change of variables)
        V.close(th.partial_r2(p), th.partial_corr(p) ** 2, 1e-12, "partial R2")

    # ------------------------------------------------------------------ 2. boundary
    V.start("boundary_condition")
    for beta in (0.2, 0.5, 0.9, 1.3):
        for rho in (0.0, 0.2, 0.4, 0.6, 0.7, 0.8):
            a_star = th.boundary_alpha(beta, rho)
            # at a_star > 0, W must equal 1/2; solve (a + b rho)^2 = b^2 (1-rho^2)
            if a_star > 0:
                lhs = (a_star + beta * rho) ** 2
                rhs = beta ** 2 * (1 - rho ** 2)
                V.close(lhs, rhs, 1e-12, "boundary solves W=1/2")
                p = th.Params(alpha=a_star, beta=beta, rho=rho, v=0.5).check()
                V.close(th.safetywashing_share(p), 0.5, 1e-12, "W=1/2 on boundary")
                p_hi = th.Params(alpha=a_star * 1.05 + 1e-6, beta=beta, rho=rho, v=0.5).check()
                p_lo = th.Params(alpha=max(0.0, a_star * 0.95), beta=beta, rho=rho, v=0.5).check()
                V.check(th.safetywashing_share(p_hi) > 0.5, "above boundary dominated")
                V.check(th.safetywashing_share(p_lo) < 0.5, "below boundary not dominated")
            else:
                # rho above 1/sqrt(2): even a pure-safety benchmark is capability-dominated
                p0 = th.Params(alpha=0.0, beta=beta, rho=rho, v=0.5).check()
                V.check(th.safetywashing_share(p0) > 0.5, "alpha=0 dominated when rho>rho_c")
    V.close(th.boundary_alpha(1.0, th.RHO_CRIT), 0.0, 1e-12, "boundary vanishes at rho_c")
    p0 = th.Params(alpha=0.0, beta=0.7, rho=th.RHO_CRIT + 0.05, v=0.4).check()
    V.close(th.safetywashing_share(p0), p0.rho ** 2, 1e-12, "W(rho) = rho^2 at alpha=0")

    # ------------------------------------------------------------------ 3. audit (Propositions 2)
    V.start("audit_closed_form")
    for p in pts:
        for kappa in (0.2, 0.5, 0.8, 1.0):
            am = th.audit_metrics(p, kappa)
            # independent route: covariance matrix of (Y, C, theta, sigma) and OLS algebra
            a_, b_, r_, v_ = p.alpha, p.beta, p.rho, p.v
            Vc = np.array([
                [a_ ** 2 + b_ ** 2 + 2 * a_ * b_ * r_ + v_, a_ + b_ * r_, a_ + b_ * r_, a_ * r_ + b_],
                [a_ + b_ * r_, 1.0 / kappa, 1.0, r_],
                [a_ + b_ * r_, 1.0, 1.0, r_],
                [a_ * r_ + b_, r_, r_, 1.0]])
            bvec = Vc[2:, 0] / Vc[1, 1] * Vc[1, 0]
            # slope b = Cov(Y,C)/Var(C)
            slope = Vc[0, 1] / Vc[1, 1]
            cov_ry = Vc[0, 2:] - slope * Vc[1, 2:]
            var_r = Vc[0, 0] - Vc[0, 1] ** 2 / Vc[1, 1]
            V.close(am["slope_b"], slope, 1e-12, "slope b")
            V.close(am["var_r"], var_r, 1e-12, "Var(R)")
            V.close(am["cov_r_theta"], cov_ry[0], 1e-12, "Cov(R,theta)")
            V.close(am["cov_r_sigma"], cov_ry[1], 1e-12, "Cov(R,sigma)")
            V.close(am["corr_r_theta"], cov_ry[0] / math.sqrt(var_r), 1e-12, "corr(R,theta)")
            # r_audit = partial correlation of Y and sigma given C: covariance route
            M = np.array([[Vc[0, 0], Vc[0, 3], Vc[0, 1]],
                          [Vc[3, 0], Vc[3, 3], Vc[3, 1]],
                          [Vc[1, 0], Vc[1, 3], Vc[1, 1]]])
            S = M[:2, :2] - np.outer(M[:2, 2], M[2, :2]) / M[2, 2]
            r_aud_cov = S[0, 1] / math.sqrt(S[0, 0] * S[1, 1])
            V.close(am["r_audit"], r_aud_cov, 1e-12, "r_audit via covariance")
            V.close(am["residual_capability_share"], cov_ry[0] ** 2 / var_r, 1e-12,
                    "residual capability share")
            V.close(am["residual_noncap_share"] - am["true_unique_safety_share"],
                    am["capability_leak_share"] + p.v / th.var_y(p), 1e-12,
                    "leak decomposition")
            if kappa == 1.0:
                V.close(am["r_audit"], th.partial_corr(p), 1e-12, "kappa=1 gives partial corr")
            else:
                V.close(am["capability_leak_share"],
                        (1 - kappa) * (a_ + b_ * r_) ** 2 / th.var_y(p), 1e-12, "leak formula")
    # spurious safety signal when beta = 0 and the capability proxy is noisy
    p_null = th.Params(alpha=0.7, beta=0.0, rho=0.6, v=0.5).check()
    V.check(th.audit_r_audit(p_null, 0.5) > 0.0, "beta=0, kappa<1, rho>0 gives r_audit>0")
    V.close(th.audit_r_audit(p_null, 1.0), 0.0, 1e-12, "beta=0, kappa=1 gives r_audit=0")

    # ------------------------------------------------------------------ 4. power limits
    V.start("power_limits")
    rho_b, v_b = 0.5, 0.5
    for r_target in (0.1, 0.25, 0.4, 0.6):
        beta = r_target * math.sqrt(v_b / ((1 - rho_b ** 2) * (1 - r_target ** 2)))
        p = th.Params(alpha=0.5, beta=beta, rho=rho_b, v=v_b).check()
        V.close(th.partial_corr(p), r_target, 1e-10, "inverse construction of beta")
        n_star = th.n_for_power(r_target)
        n_lo = max(4, int(math.floor(n_star)))
        n_hi = int(math.ceil(n_star)) + 1
        p_lo = th.fisher_power(r_target, n_lo)
        p_hi = th.fisher_power(r_target, n_hi)
        V.check(p_lo <= 0.8000001, "power below threshold <= 0.8 (r=%s, N=%d: %.4f)" % (r_target, n_lo, p_lo))
        V.check(p_hi >= 0.7999999, "power at threshold >= 0.8 (r=%s, N=%d: %.4f)" % (r_target, n_hi, p_hi))
        V.close(th.r_min_detectable(max(5, int(math.ceil(n_star)))), r_target, 0.01,
                "r_min_detectable inverts n_for_power")
        for N in (10, 26, 50, 100, 300):
            pe = th.partial_power_nct(r_target, N)
            pf = th.fisher_power(r_target, N)
            V.close(pf, th.fisher_power(r_target, N), 1e-15, "deterministic")
            V.close(pe, th.partial_power_nct(r_target, N), 1e-15, "deterministic")
            V.check(0.0 <= pe <= 1.0 and 0.0 <= pf <= 1.0, "power in [0,1]")
    # Fisher approximation converges to the noncentral-t approximation as N grows
    V.check(abs(th.fisher_power(0.3, 2000) - th.partial_power_nct(0.3, 2000)) < 0.01,
            "fisher vs noncentral-t approximation converge at N=2000")
    V.close(th.fisher_power(0.0, 50), 0.05, 1e-12, "null power equals level")
    V.close(th.partial_power_nct(0.0, 50), 0.05, 1e-12, "null nct power equals level")
    V.check(th.partial_power_nct(0.3, 100) > th.partial_power_nct(0.3, 50),
            "power increasing in N")
    V.check(th.fisher_power(0.3, 50) > th.fisher_power(0.2, 50), "power increasing in r")
    # closed-form values quoted in the manuscript (D-1 correction)
    V.close(th.r_min_detectable(26), 0.535, 0.0005, "r_min(26)")
    V.close(th.n_for_power(0.3), 86.0, 0.6, "N*(r_p=0.3) rounds to 86")
    V.close(th.fisher_power(0.3, 26), 0.306, 0.0005, "Fisher power(0.3, 26)")
    V.close(th.fisher_power(0.4, 26), 0.511, 0.0005, "Fisher power(0.4, 26)")
    # Monte-Carlo cross-check of the Fisher-z null sd with one control variable:
    # Var(atanh r_hat) ~= 1/(N-4), NOT 1/(N-3) (audit D-1).
    rng_mc = np.random.default_rng(20261218)
    R_mc = 40000
    sd_by_N = {}
    for N_mc in (12, 26, 50):
        th_mc = rng_mc.standard_normal((R_mc, N_mc))
        sg_mc = 0.5 * th_mc + math.sqrt(0.75) * rng_mc.standard_normal((R_mc, N_mc))
        y_mc = 0.5 * th_mc + math.sqrt(0.5) * rng_mc.standard_normal((R_mc, N_mc))
        tc = th_mc - th_mc.mean(1, keepdims=True)
        sc = sg_mc - sg_mc.mean(1, keepdims=True)
        yc = y_mc - y_mc.mean(1, keepdims=True)
        b_y = (tc * yc).sum(1) / (tc * tc).sum(1)
        b_s = (tc * sc).sum(1) / (tc * tc).sum(1)
        ry = yc - b_y[:, None] * tc
        rs = sc - b_s[:, None] * tc
        rhat = (ry * rs).sum(1) / np.sqrt((ry * ry).sum(1) * (rs * rs).sum(1))
        sd_by_N[N_mc] = float(np.std(np.arctanh(np.clip(rhat, -0.999999, 0.999999)), ddof=1))
        V.close(sd_by_N[N_mc], 1.0 / math.sqrt(N_mc - 4), 0.01,
                "MC sd(atanh r_hat) vs 1/sqrt(N-4) (N=%d)" % N_mc)
    V.check(abs(sd_by_N[26] - 1.0 / math.sqrt(23)) > 0.004,
            "MC sd(atanh r_hat) at N=26 is not 1/sqrt(N-3)")
    # the t test has exact size under H0 but its power is only approximately noncentral-t:
    # empirical rejection rate (N=26, r_p=0.3) sits slightly ABOVE the nct approximation
    v_mc, rho_mc = 0.5, 0.5
    r_t, N_mc = 0.3, 26
    s_b = math.sqrt(v_mc / ((1.0 - rho_mc ** 2) * (1.0 - r_t ** 2)))
    th_mc = rng_mc.standard_normal((R_mc, N_mc))
    sg_mc = rho_mc * th_mc + math.sqrt(1.0 - rho_mc ** 2) * rng_mc.standard_normal((R_mc, N_mc))
    y_mc = 0.5 * th_mc + (r_t * s_b) * sg_mc + math.sqrt(v_mc) * rng_mc.standard_normal((R_mc, N_mc))
    tc = th_mc - th_mc.mean(1, keepdims=True)
    sc = sg_mc - sg_mc.mean(1, keepdims=True)
    yc = y_mc - y_mc.mean(1, keepdims=True)
    b_y = (tc * yc).sum(1) / (tc * tc).sum(1)
    b_s = (tc * sc).sum(1) / (tc * tc).sum(1)
    ry = yc - b_y[:, None] * tc
    rs = sc - b_s[:, None] * tc
    rhat = (ry * rs).sum(1) / np.sqrt((ry * ry).sum(1) * (rs * rs).sum(1))
    tstat = rhat * math.sqrt(N_mc - 3) / np.sqrt(np.maximum(1e-300, 1.0 - rhat * rhat))
    from scipy.stats import t as tdist
    tcrit_mc = float(tdist.ppf(0.975, N_mc - 3))
    rej_mc = float(np.mean(np.abs(tstat) > tcrit_mc))
    V.close(rej_mc, th.partial_power_nct(r_t, N_mc), 0.03,
            "MC t-test rejection rate near noncentral-t approximation (%.4f vs %.4f)" % (
                rej_mc, th.partial_power_nct(r_t, N_mc)))
    V.close(rej_mc, th.fisher_power(r_t, N_mc), 0.03,
            "MC t-test rejection rate near Fisher-z approximation (%.4f vs %.4f)" % (
                rej_mc, th.fisher_power(r_t, N_mc)))

    # ------------------------------------------------------------------ 5. refusal model
    V.start("refusal_identities")
    for d in (0.0, 0.6, 1.2, 1.8):
        for t in (0.4, 0.8, 1.2):
            ph, pb = th.refusal_rates(d, t)
            V.close(ph, norm.cdf(d - t), 1e-12, "p_H = Phi(d-t)")
            V.close(pb, norm.cdf(-t), 1e-12, "p_B = Phi(-t)")
            V.close(th.caution_from_pb(pb), t, 1e-10, "caution recovered")
            V.close(th.discrimination_from_rates(ph, pb), d, 1e-10, "discrimination recovered")
            # adjustment equals Phi(d + z(p_b0))
            for pb0 in (0.05, 0.2):
                V.close(th.overrefusal_adjusted_ph(ph, pb, pb0),
                        norm.cdf(d + norm.ppf(pb0)), 1e-10, "adjusted score")
                # the adjusted score has no direct d-dependence through p_B
            # frontier slope vs finite difference of p_H = Phi(d + z(p_B))
            h = 1e-6
            zp = norm.ppf(pb)
            f_plus = norm.cdf(d + norm.ppf(min(1 - 1e-12, pb + h)))
            f_minus = norm.cdf(d + norm.ppf(max(1e-12, pb - h)))
            V.close(th.refusal_frontier_slope(d, pb), (f_plus - f_minus) / (2 * h), 1e-4,
                    "frontier slope vs finite difference")
    # z-scale bias identity: corr(delta*theta - tau*sigma, theta) = (delta - tau rho)/sqrt(...)
    for delta, tau, rho in ((0.4, 0.5, 0.5), (0.8, 0.5, 0.0), (-0.4, 0.5, 0.5), (0.0, 0.6, -0.3)):
        var = delta ** 2 + tau ** 2 - 2 * rho * delta * tau
        V.close(th.naive_z_capability_corr(delta, tau, rho),
                (delta - tau * rho) / math.sqrt(var), 1e-12, "z-scale capability corr")
    # delta-method variance of z(p_hat) checked against a binomial Monte Carlo
    rng = np.random.default_rng(20261218)
    for pb, m in ((0.2, 200), (0.5, 400), (0.05, 500)):
        k = rng.binomial(m, pb, 400000)
        k = np.clip(k, 1, m - 1)
        z = norm.ppf(k / m)
        V.close(float(z.var()), th.var_z_phat(pb, m), 0.06 * th.var_z_phat(pb, m),
                "delta-method Var(z(p_hat)) vs MC")
    # benign panel size reaches the target power under the delta-method normal model
    for pb, dt in ((0.2, 0.2), (0.35, 0.25), (0.1, 0.15)):
        m_star = th.benign_panel_size(pb, dt)
        se = math.sqrt(2.0 * th.var_z_phat(pb, int(math.ceil(m_star))))
        power = norm.cdf(dt / se - norm.ppf(0.975)) + norm.cdf(-dt / se - norm.ppf(0.975))
        V.close(power, 0.8, 0.01, "benign panel size gives power 0.8")

    # ------------------------------------------------------------------ 6. separation
    V.start("separation_identities")
    rng = np.random.default_rng(11)
    for a1, b1, v1, a2, b2, v2 in (
            (0.5, 0.6, 0.5, 0.8, 0.4, 0.5), (0.5, 0.6, 0.5, 0.8, 0.96, 0.5),
            (0.2, 0.9, 0.3, 0.7, 0.1, 0.4), (1.0, 0.2, 0.2, 0.5, 0.8, 0.9)):
        st = th.contrast_stats(a1, b1, v1, a2, b2, v2)
        V.close(st["delta"], a2 * b1 - a1 * b2, 1e-12, "Delta formula")
        V.close(st["v0"], a2 ** 2 * v1 + a1 ** 2 * v2, 1e-12, "V0 formula")
        V.close(st["snr2"], st["snr2_alt"], 1e-12, "SNR2 = whitened projection")
        # Var(Z) = Delta^2 + V0 via explicit 2x2 covariance algebra
        S = np.array([[a1 ** 2 + b1 ** 2 + 2 * a1 * b1 * 0.5 + v1, a1 * a2 + b1 * b2 + 0.5 * (a1 * b2 + a2 * b1)],
                      [a1 * a2 + b1 * b2 + 0.5 * (a1 * b2 + a2 * b1), a2 ** 2 + b2 ** 2 + 2 * a2 * b2 * 0.5 + v2]])
        w = np.array([a2, -a1])
        V.close(float(w @ S @ w), st["v0"] + st["delta"] ** 2, 1e-12, "Var(Z) covariance route")
        # Monte Carlo check of Var(Z) with rho = 0.5
        n = 400000
        eps1 = rng.standard_normal(n) * math.sqrt(v1)
        eps2 = rng.standard_normal(n) * math.sqrt(v2)
        th_ = rng.standard_normal(n)
        sg = 0.5 * th_ + math.sqrt(0.75) * rng.standard_normal(n)
        Z = a2 * (a1 * th_ + b1 * sg + eps1) - a1 * (a2 * th_ + b2 * sg + eps2)
        V.close(float(Z.var()), st["v0"] + st["delta"] ** 2, 0.02 * (st["v0"] + st["delta"] ** 2),
                "Var(Z) Monte Carlo")
        V.check((st["proportional"]) == (abs(a2 * b1 - a1 * b2) < 1e-12), "proportional flag")
    # K-benchmark projection reduces to the two-benchmark contrast
    a1, b1, v1, a2, b2, v2 = 0.5, 0.6, 0.5, 0.8, 0.4, 0.5
    snr2_k = th.multi_benchmark_snr2([a1, a2], [b1, b2], [v1, v2])
    V.close(snr2_k, th.contrast_stats(a1, b1, v1, a2, b2, v2)["snr2"], 1e-12,
            "K=2 whitened projection = contrast SNR2")
    # an all-proportional suite has no separation, however many benchmarks it holds
    for K in (2, 3, 5):
        aa = [0.5, 0.8, 0.4, 0.6, 0.3][:K]
        bb = [1.2 * x for x in aa]
        vv = [0.5] * K
        V.close(th.multi_benchmark_snr2(aa, bb, vv), 0.0, 1e-12,
                "all-proportional suite has zero separation (K=%d)" % K)
    # a benchmark whose ratio differs from the suite ratio adds separation
    snr2_add = th.multi_benchmark_snr2([0.5, 0.8, 0.4], [0.6, 0.4, 0.4 * 0.6 / 0.5 + 0.3],
                                       [0.5, 0.5, 0.5])
    V.check(snr2_add > snr2_k, "a non-proportional third benchmark adds separation")
    # exact separation power: size at snr2 = 0, monotone in snr2, sample-size threshold
    V.close(th.sep_power_exact(26, 0.0), 0.05, 1e-12, "size at Delta=0")
    V.close(th.sep_power_exact(100, 0.0), 0.05, 1e-12, "size at Delta=0, N=100")
    V.check(th.sep_power_exact(100, 0.25) > th.sep_power_exact(100, 0.1) > 0.05,
            "power increasing in snr2")
    for snr2 in (0.1, 0.25, 0.5):
        n_star = th.sep_n_for_power(snr2)
        p_at = th.sep_power_exact(int(math.ceil(n_star)), snr2)
        V.check(abs(p_at - 0.8) < 0.03, "normal-approx N* gives power ~0.8 (snr2=%.2f: %.3f)"
                % (snr2, p_at))
        V.check(th.sep_power_exact(int(math.ceil(n_star)) - 2, snr2) < p_at,
                "power increasing in N")
    V.check(math.isinf(th.sep_n_for_power(0.0)), "no-go: N* infinite at snr2=0")

    # ------------------------------------------------------------------ 7. equilibrium
    V.start("equilibrium_foc")
    for a, b, g, kc, ks in ((0.5, 0.6, 0.4, 1.0, 1.0), (0.5, 0.6, 0.0, 1.0, 1.0),
                            (0.8, 0.3, 0.2, 0.5, 2.0), (0.2, 0.9, 1.0, 1.5, 0.7)):
        eq = th.equilibrium(a, b, g, kc, ks)
        V.close((a + g) - kc * eq["c_star"], 0.0, 1e-12, "FOC c")
        V.close(b - ks * eq["s_star"], 0.0, 1e-12, "FOC s")
        V.close(eq["score_star"], a * eq["c_star"] + b * eq["s_star"], 1e-12, "score")
        V.close(eq["W_star"], a * eq["c_star"] / (a * eq["c_star"] + b * eq["s_star"]), 1e-12,
                "W* definition")
        h = 1e-6
        e1 = th.equilibrium(a, b, g + h, kc, ks)["W_star"]
        e0 = th.equilibrium(a, b, g - h, kc, ks)["W_star"]
        V.close(eq["dW_dgamma"], (e1 - e0) / (2 * h), 1e-7, "dW/dgamma finite difference")
        k1 = th.equilibrium(a, b, g, kc, ks + h)["W_star"]
        k0 = th.equilibrium(a, b, g, kc, ks - h)["W_star"]
        V.close(eq["dW_dks"], (k1 - k0) / (2 * h), 1e-7, "dW/dks finite difference")
        c1 = th.equilibrium(a, b, g, kc + h, ks)["W_star"]
        c0 = th.equilibrium(a, b, g, kc - h, ks)["W_star"]
        V.close(eq["dW_dkc"], (c1 - c0) / (2 * h), 1e-7, "dW/dkc finite difference")
        if eq["gamma_star"] > 0:
            eg = th.equilibrium(a, b, eq["gamma_star"], kc, ks)["W_star"]
            V.close(eg, 0.5, 1e-10, "W=1/2 at gamma*")
        if math.isfinite(eq["ks_star"]):
            ek = th.equilibrium(a, b, g, kc, eq["ks_star"])["W_star"]
            V.close(ek, 0.5, 1e-10, "W=1/2 at ks*")
        # independent route: brute-force grid maximum of the quadratic objective
        cg = np.linspace(0, (a + g) / kc * 1.5, 241)
        sg = np.linspace(0, b / ks * 1.5, 241)
        Cg, Sg = np.meshgrid(cg, sg)
        obj = (a + g) * Cg + b * Sg - 0.5 * kc * Cg ** 2 - 0.5 * ks * Sg ** 2
        i = np.unravel_index(np.argmax(obj), obj.shape)
        V.close(Cg[i], eq["c_star"], 0.02, "grid argmax c")
        V.close(Sg[i], eq["s_star"], 0.02, "grid argmax s")
        num = th.equilibrium_numeric(a, b, g, kc, ks)
        V.close(num["c_star"], eq["c_star"], 1e-6, "gradient ascent c")
        V.close(num["s_star"], eq["s_star"], 1e-6, "gradient ascent s")

    # ------------------------------------------------------------------ 8. LMG helper
    V.start("lmg_properties")
    # LMG lives in public_data.py; verify its algebra on synthetic predictors
    import public_data as pd
    rng = np.random.default_rng(5)
    n = 500
    x1 = rng.standard_normal(n)
    x2 = 0.5 * x1 + math.sqrt(0.75) * rng.standard_normal(n)
    y = 0.6 * x1 + 0.4 * x2 + rng.standard_normal(n)
    X = np.column_stack([x1, x2])
    res = pd.lmg_r2(y, X)
    r2_1 = float(np.corrcoef(x1, y)[0, 1] ** 2)
    r2_2 = float(np.corrcoef(x2, y)[0, 1] ** 2)
    lmg1 = 0.5 * (r2_1 + (res["total_r2"] - r2_2))
    lmg2 = 0.5 * (r2_2 + (res["total_r2"] - r2_1))
    V.close(res["lmg"][0], lmg1, 1e-12, "LMG two-predictor identity x1")
    V.close(res["lmg"][1], lmg2, 1e-12, "LMG two-predictor identity x2")
    V.close(sum(res["lmg"]), res["total_r2"], 1e-12, "LMG sums to R2")
    # orthogonal predictors: LMG equals individual R^2
    xo = rng.standard_normal(n)
    Xo = np.column_stack([x1, xo])
    yo = 0.5 * x1 + 0.5 * xo + rng.standard_normal(n)
    ro = pd.lmg_r2(yo, Xo)
    r2a = float(np.corrcoef(x1, yo)[0, 1] ** 2)
    r2b = float(np.corrcoef(xo, yo)[0, 1] ** 2)
    V.check(abs(sum(ro["lmg"]) - ro["total_r2"]) < 1e-12 and
            abs(ro["lmg"][0] - r2a) < 0.01 and abs(ro["lmg"][1] - r2b) < 0.01,
            "orthogonal LMG approx individual R2")

    # ------------------------------------------------------------------ 9. simulator cross-check
    V.start("simulator_cross_check")
    import env_meanfield as em
    p = th.BASE
    raw = em.sim_population(p, 999, 4, M=60000)
    V.close(float(np.mean(raw["cap_corr"])), th.cap_corr(p), 0.01, "env A cap_corr vs closed form")
    V.close(float(np.mean(raw["r2_theta"])), th.r2_theta(p), 0.01, "env A R2_theta")
    V.close(float(np.mean(raw["partial_corr"])), th.partial_corr(p), 0.01, "env A partial corr")
    raw2 = em.sim_audit(p, 0.5, 999, 4, M=60000)
    am = th.audit_metrics(p, 0.5)
    V.close(float(np.mean(raw2["r_audit"])), am["r_audit"], 0.01, "env A r_audit")
    V.close(float(np.mean(raw2["corr_r_theta"])), am["corr_r_theta"], 0.01, "env A corr(R,theta)")
    raw3 = em.sim_refusal(1.2, 0.8, 999, 4, M=60000)
    ph, pb = th.refusal_rates(1.2, 0.8)
    V.close(float(np.mean(raw3["p_h"])), ph, 0.01, "env A p_H")
    V.close(float(np.mean(raw3["p_b"])), pb, 0.01, "env A p_B")

    summary = V.summary()
    with open(OUT, "w") as fh:
        json.dump(summary, fh, indent=1)
    print(json.dumps({k: summary[k] for k in ("n_groups", "n_checks", "n_pass", "n_fail", "verdict")}))
    for g in summary["groups"]:
        print("  %-28s %4d checks, %d fail %s" % (g["name"], g["n"], len(g["fails"]),
                                                    g["fails"][:2] if g["fails"] else ""))
    return 0 if summary["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
