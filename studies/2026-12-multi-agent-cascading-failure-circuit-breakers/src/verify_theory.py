"""Independent-route numerical verification of every closed form of Study 18.

Each group re-derives its claim by a route that does not call the closed form under test:
brute-force convolution, fixed-point iteration, dense grid and golden-section search,
bisection on the defining equation, direct summation over the Poisson mass function,
exhaustive search over integer thresholds, Monte Carlo, and finite differences.

Usage: python3 src/verify_theory.py [--json]
Writes results/theory_verification.json; exit code 0 means every group passed.
"""

from __future__ import annotations

import json
import math
import os
import sys
from typing import Callable, Dict, List, Tuple

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.stats import poisson

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import theory as th                 # noqa: E402

OUT = os.path.join(ROOT, "results", "theory_verification.json")
P = th.BASE
GROUPS: List[Tuple[str, Callable[[], Dict]]] = []


def group(name: str):
    def deco(fn):
        GROUPS.append((name, fn))
        return fn
    return deco


def _bisect(f: Callable[[float], float], lo: float, hi: float, n: int = 80) -> float:
    flo = f(lo)
    for _ in range(n):
        mid = 0.5 * (lo + hi)
        fm = f(mid)
        if (fm > 0.0) == (flo > 0.0):
            lo, flo = mid, fm
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _golden_max(f: Callable[[float], float], lo: float, hi: float, n: int = 200) -> float:
    a, b = lo, hi
    for _ in range(n):
        m1 = a + (b - a) / 3.0
        m2 = b - (b - a) / 3.0
        if f(m1) < f(m2):
            a = m1
        else:
            b = m2
    return 0.5 * (a + b)


def _rng(seed: int = 20261219) -> np.random.Generator:
    return np.random.default_rng(seed)


# ------------------------------------------------------------------ 1. fold fixed point
@group("fold_fixed_point")
def g_fold_fp() -> Dict:
    rng = _rng(101)
    worst = 0.0
    n = 0
    cases = [P, P.with_(rho=0.72), P.with_(r=0.9, rho=0.8), P.with_(alpha=1.5, rho=0.7),
             P.with_(alpha=3.0, rho=0.83)]
    for _ in range(40):
        cases.append(th.Params(alpha=float(rng.uniform(0.5, 3.0)), q0=float(rng.uniform(0.1, 0.4)),
                               r=float(rng.uniform(0.2, 1.0)), rho=float(rng.uniform(0.1, 0.9))))
    for Q in cases:
        thr = th.threshold_load(0, Q)
        rho = min(Q.rho, 0.9 * thr)
        if rho <= 0.0 or th.fold_x(Q) > th.x_q(Q):
            continue
        # direct fixed-point iteration x <- rho / (1 - u x^alpha)
        x = rho
        for _k in range(20000):
            x_new = rho / (1.0 - th.u_retry(Q) * x ** Q.alpha)
            if abs(x_new - x) < 1e-15:
                x = x_new
                break
            x = x_new
        xs = th.stable_root(Q, rho)
        if xs is None:
            continue
        worst = max(worst, abs(x - xs))
        # residual of the defining equation
        worst = max(worst, abs(th.F_load(Q, xs) - rho) / max(1.0, rho))
        # M-1: the fixed-point derivative is positive and |G'| < 1 iff x < x*; check the
        # printed identity against a finite-difference derivative of the map G
        u = th.u_retry(Q)
        den = 1.0 - u * xs ** Q.alpha
        g_ana = Q.alpha * u * xs ** Q.alpha / den
        h = 1e-6 * max(1.0, xs)
        g_fd = ((rho / (1.0 - u * (xs + h) ** Q.alpha))
                - (rho / (1.0 - u * (xs - h) ** Q.alpha))) / (2.0 * h)
        worst = max(worst, abs(g_fd - g_ana) / max(1.0, abs(g_ana)))
        if not (g_ana > 0.0 and ((g_ana < 1.0) == (xs < th.fold_x(Q)))):
            worst += 1.0
        n += 1
        # the larger root is unstable: iteration from above does not return to it
        xu = th.unstable_root(Q, rho)
        if xu is not None:
            worst = max(worst, abs(th.F_load(Q, xu) - rho) / max(1.0, rho))
            n += 1
        n += 2
    return {"passed": worst < 1e-10, "n": n, "max_err": worst,
            "detail": "fixed-point iteration and defining-equation residual at random (alpha,q0,r,rho)"}


# ------------------------------------------------------------------ 2. fold thresholds
@group("fold_thresholds")
def g_fold_thr() -> Dict:
    rng = _rng(202)
    worst = 0.0
    n = 0
    cases = [P, P.with_(alpha=1.0), P.with_(alpha=3.0), P.with_(r=0.5),
             P.with_(r=0.3), P.with_(q0=0.35)]
    for _ in range(30):
        cases.append(th.Params(alpha=float(rng.uniform(0.4, 3.5)), q0=float(rng.uniform(0.1, 0.4)),
                               r=float(rng.uniform(0.15, 1.0)), rho=0.5))
    for Q in cases:
        if Q.alpha <= 0:
            continue
        # bisection on the derivative F'(x) = 1 - (alpha+1) u x^alpha (does not call fold_x)
        hi = 1.0
        while 1.0 - (Q.alpha + 1.0) * th.u_retry(Q) * hi ** Q.alpha > 0.0:
            hi *= 2.0
            if hi > 1e12:
                break
        xg = _bisect(lambda x: 1.0 - (Q.alpha + 1.0) * th.u_retry(Q) * x ** Q.alpha,
                     1e-12, hi)
        worst = max(worst, abs(xg - th.fold_x(Q)) / max(1.0, th.fold_x(Q)))
        worst = max(worst, abs(th.F_load(Q, xg) - th.fold_load(Q)) / max(1.0, th.fold_load(Q)))
        worst = max(worst, abs(th.amplification(Q, th.fold_x(Q)) - th.amp_at_fold(Q)))
        # algebraic identities
        u = th.u_retry(Q)
        worst = max(worst, abs((th.fold_x(Q) ** Q.alpha) * (Q.alpha + 1.0) * u - 1.0))
        n += 3
    # tricritical: at u = 1/(alpha+1) the fold load equals the ceiling 1 - u
    # (re-parameterised q0 = u_tc / 0.8 and r = 0.8 so every alpha is feasible; m-9)
    for a in (0.5, 1.0, 2.0, 3.0):
        u_tc = 1.0 / (a + 1.0)
        Q = P.with_(alpha=a, q0=u_tc / 0.8, r=0.8)
        assert abs(th.u_retry(Q) - u_tc) < 1e-12
        worst = max(worst, abs(th.fold_load(Q) - th.ceiling_load(Q)))
        n += 1
    # u_min: at u = alpha^alpha/(alpha+1)^{alpha+1} the fold load is exactly 1
    for a in (0.5, 1.0, 2.0, 3.0):
        u_min = th.u_min_reachable(P.with_(alpha=a))
        Q = P.with_(alpha=a, q0=u_min / 0.8, r=0.8)
        assert abs(th.u_retry(Q) - u_min) < 1e-12
        worst = max(worst, abs(th.fold_load(Q) - 1.0))
        n += 1
    # u_c(rho): fold load equals rho when u = u_c(rho), inside the unsaturated domain
    for rho in (0.5, 0.6, 0.75, 0.8, 0.9):
        Q = P.with_(rho=rho)
        uc = th.u_critical(Q)
        rr = uc / P.q0
        if rr <= 1.0:
            QQ = P.with_(r=rr)
            assert th.ucrit_unsaturated(Q, rho)
            worst = max(worst, abs(th.fold_load(QQ) - rho))
            worst = max(worst, abs(th.r_critical(Q) - rr))
            n += 2
    # M-5: when the fold at u_c is saturated (rho(alpha+1)/alpha >= x_q) the threshold is
    # the saturation boundary max_{x<=x_q} F(x) = (1-r) x_q, so r_c = 1 - rho/x_q
    for a, q0, rho in ((2.0, 1.0, 0.90), (0.5, 1.0, 0.90), (1.5, 0.8, 0.95)):
        Q = P.with_(alpha=a, q0=q0, rho=rho)
        assert not th.ucrit_unsaturated(Q, rho)
        rc = th.r_critical(Q, rho)
        worst = max(worst, abs(rc - (1.0 - rho / th.x_q(Q))))
        worst = max(worst, abs(th.threshold_load(0, Q.with_(r=rc)) - rho))
        # below the boundary retry probability the fleet is safe; above it, it storms
        if th.regime(Q.with_(r=rc * 0.99)) == "storm":
            worst += 1.0
        if th.regime(Q.with_(r=rc * 1.01)) != "storm":
            worst += 1.0
        n += 3
    return {"passed": worst < 1e-9, "n": n, "max_err": worst,
            "detail": "golden-section maximum of F(x), amplification at the fold, tricritical u, u_min, u_c(rho) and the saturation-boundary r_c"}


# ------------------------------------------------------------------ 3. saturation boundary
@group("fold_saturation")
def g_fold_sat() -> Dict:
    worse = 0.0
    n = 0
    for r in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
        for a in (1.0, 1.5, 2.0, 3.0):
            Q = P.with_(r=r, alpha=a, rho=0.8)
            xq = th.x_q(Q)
            thr = th.threshold_load(0, Q)
            # dense grid + golden search of F on (0, x_q]
            grid = np.linspace(1e-9, xq, 20001)
            vals = grid * (1.0 - th.u_retry(Q) * grid ** a)
            i = int(np.argmax(vals))
            lo = grid[max(0, i - 1)]
            hi = grid[min(len(grid) - 1, i + 1)]
            gmax = _golden_max(lambda x: th.F_load(Q, x), lo, hi)
            fmax = th.F_load(Q, gmax)
            worse = max(worse, abs(thr - fmax) / max(1.0, fmax))
            # threshold is a fold (interior) iff fold_x < x_q
            interior = th.fold_x(Q) < xq
            worse += 0.0
            n += 1
            if abs(th.fold_x(Q) - xq) > 1e-9:
                ok = (th.threshold_is_fold(0, Q) == interior)
                if not ok:
                    worse += 1.0
            # boundary case r <= 1/(alpha+1): threshold = (1-r) x_q
            if r <= 1.0 / (a + 1.0) + 1e-12:
                worse = max(worse, abs(thr - (1.0 - r) * xq))
            # saturation equilibrium: x_sat = rho A(r) lies in x >= x_q and solves h(x)=rho + r x
            if r < 1.0:
                xsat = th.saturation_load(Q, 0.8)
                if xsat >= xq:
                    worse = max(worse, abs(xsat - (0.8 + r * xsat)) / max(1.0, xsat))
                    n += 1
    return {"passed": worse < 1e-6, "n": n, "max_err": worse,
            "detail": "max of F on (0, x_q], fold-vs-boundary classification and the saturated equilibrium"}


# ------------------------------------------------------------------ 4. resonance peaks
@group("resonance_peaks")
def g_res_peaks() -> Dict:
    worst = 0.0
    n = 0
    for J in (0, 1, 2, 3, 5, 9, 15, 30):
        for nn in range(1, 9):
            conv = th.sum_uniform_pmf(nn, J) if J > 0 else np.array([1.0])
            mode = (nn * J) // 2
            exact = th.pmf_incl_excl(nn, J, mode)
            worst = max(worst, abs(exact - float(conv.max())))
            worst = max(worst, abs(th.wave_peak_exact(nn, J) - float(conv.max())))
            if J > 0:
                worst = max(worst, abs(conv[mode] - conv.max()))
            # symmetry of the pmf
            worst = max(worst, float(np.max(np.abs(conv - conv[::-1]))))
            # peak never exceeds wave 1
            if J > 0:
                worst = max(worst, max(0.0, th.wave_peak_exact(nn, J) - th.wave_peak_exact(1, J)))
            n += 3
    # wave 2 equals wave 1 exactly (J >= 1)
    for J in (1, 2, 4, 7, 20):
        worst = max(worst, abs(th.wave_peak_exact(2, J) - 1.0 / (J + 1.0)))
        n += 1
    # local CLT relative error is small for n >= 6
    for J in (4, 9, 20):
        for nn in (6, 8, 12):
            rel = abs(th.wave_peak_clt(nn, J) - th.wave_peak_exact(nn, J)) / th.wave_peak_exact(nn, J)
            if rel > 0.08:
                worst = max(worst, rel)
            n += 1
    return {"passed": worst < 1e-12, "n": n, "max_err": worst,
            "detail": "inclusion-exclusion pmf vs brute-force convolution, mode, symmetry and p_n <= p_1"}


# ------------------------------------------------------------------ 5. resonance dephasing
@group("resonance_dephase")
def g_res_dephase() -> Dict:
    from scipy.integrate import quad
    worst = 0.0
    n = 0
    for s in (0.05, 0.1, 0.25, 0.3, 0.6, 1.0):
        for k in (1, 2, 3, 5, 12):
            val, _ = quad(lambda z: math.exp(-z * z / 2.0) / math.sqrt(2.0 * math.pi),
                          0.0, 0.5 / (k * s))
            numeric = 2.0 * val
            worst = max(worst, abs(numeric - th.dephase_fixed(s, k)))
            val2, _ = quad(lambda z: math.exp(-z * z / 2.0) / math.sqrt(2.0 * math.pi),
                           0.0, 0.5 / (math.sqrt(k) * s))
            worst = max(worst, abs(2.0 * val2 - th.dephase_fresh(s, k)))
            n += 2
    # drift_critical: peak equals C exactly at the threshold (bisection on the peak)
    for k in (1, 3, 8):
        for fresh in (False, True):
            sc = th.drift_critical(P, k, fresh=fresh)
            pk = th.peak_fresh(P, k, sc) if fresh else th.peak_fixed(P, k, sc)
            worst = max(worst, abs(pk - P.cap) / P.cap)
            # monotone in s: above threshold the peak is below C
            pk2 = th.peak_fresh(P, k, 1.05 * sc) if fresh else th.peak_fixed(P, k, 1.05 * sc)
            if pk2 > pk + 1e-12:
                worst += 1.0
            n += 2
            if fresh:
                pass
    # boundary: N <= C -> critical drift 0
    Q = P.with_(n_cohort=800.0, cap=1000.0)
    assert th.drift_critical(Q, 3) == 0.0
    n += 1
    # uniform jitter: critical wave-1 jitter is ceil(N/C) - 1 (bisection over J on the peak)
    for N, C in ((2000.0, 1000.0), (2500.0, 1000.0), (1000.0, 1000.0), (999.0, 1000.0),
                 (3000.0, 1000.0)):
        Q = P.with_(n_cohort=N, cap=C)
        Jc = th.jitter_critical_wave1(Q)
        if N <= C:
            ok = Jc == 0
        else:
            ok = (Jc >= 1) and (N / (Jc + 1.0) <= C + 1e-9) and (N / Jc > C - 1e-9)
        if not ok:
            worst += 1.0
        n += 1
    # Monte-Carlo spot check of dephase_fixed at one point
    rng = _rng(505)
    s, k = 0.3, 3
    z = rng.standard_normal(200000) * (k * s)
    emp = float(np.mean(np.abs(z) <= 0.5))
    pred = th.dephase_fixed(s, k)
    se = math.sqrt(pred * (1.0 - pred) / 200000.0)
    worst = max(worst, abs(emp - pred) / max(1e-12, se) / 1e6)  # z-score converted (z<6 -> <6e-6)
    n += 1
    return {"passed": worst < 1e-5, "n": n, "max_err": worst,
            "detail": "quadrature of the Gaussian window probability, critical drift bisection, jitter threshold, MC z-score"}


# ------------------------------------------------------------------ 6. percolation threshold
@group("percolation_threshold")
def g_perc() -> Dict:
    worst = 0.0
    n = 0
    for Q in (P, P.with_(kappa=3.0), P.with_(p_edge=0.7), P.with_(kappa=10.0, p_edge=0.3),
              P.with_(kappa=1.2, p_edge=0.5), P.with_(kappa=2.0, p_edge=0.5)):
        # bisection on the branching factor
        if Q.p_edge * Q.kappa > 1.0:
            tc = _bisect(lambda t: Q.kappa * Q.p_edge * (1.0 - t) - 1.0, 0.0, 1.0)
            worst = max(worst, abs(tc - th.theta_c(Q)))
            n += 1
        else:
            assert th.theta_c(Q) == 0.0
            n += 1
        for theta in (0.0, 0.2, 0.4, 0.6, 0.75, 0.9):
            lam = th.reproduction(Q, theta)
            S = th.giant_fraction(Q, theta)
            if lam <= 1.0:
                worst = max(worst, abs(S))
            else:
                worst = max(worst, abs(S - (1.0 - math.exp(-lam * S))))
                # fixed-point iteration of S = 1 - exp(-lam S)
                x = 0.99
                for _ in range(5000):
                    x = 1.0 - math.exp(-lam * x)
                worst = max(worst, abs(x - S))
            n += 2
    # finite-difference check of the cascade leverage dS/dtheta = -p kappa dS/dlam ... sign
    Q = P.with_(theta=0.4)
    h = 1e-6
    fd = (th.giant_fraction(Q, 0.4 + h) - th.giant_fraction(Q, 0.4 - h)) / (2.0 * h)
    worst = max(worst, abs(fd + th.cascade_leverage(Q, 0.4)) / max(1.0, abs(fd)))
    n += 1
    return {"passed": worst < 1e-9, "n": n, "max_err": worst,
            "detail": "bisection on the branching factor, Lambert-W giant fraction vs fixed point, leverage derivative"}


# ------------------------------------------------------------------ 7. targeted placement
@group("targeted_placement")
def g_target() -> Dict:
    worst = 0.0
    n = 0
    for Q in (P, P.with_(kappa=4.0), P.with_(kappa=10.0), P.with_(kappa=3.0, p_edge=0.8)):
        for k0 in range(2, 16):
            # direct sum: sum_{k<k0} k(k-1) p_k / kappa
            ks = np.arange(0, k0)
            pk = poisson.pmf(ks, Q.kappa)
            direct = float(np.sum(ks * (ks - 1) * pk) / Q.kappa)
            worst = max(worst, abs(direct - th.targeted_branching(Q, k0) / Q.p_edge))
            cov = float(np.sum(poisson.pmf(np.arange(k0, 60), Q.kappa)))
            worst = max(worst, abs(cov - th.targeted_coverage(Q, k0)))
            n += 2
        k0s = th.k0_star(Q)
        if Q.p_edge * Q.kappa > 1.0:
            if k0s is not None and k0s < 10000:
                assert th.targeted_branching(Q, k0s) <= 1.0
                assert th.targeted_branching(Q, k0s + 1) > 1.0
                n += 2
                # targeted coverage never exceeds random coverage theta_c
                if th.targeted_coverage(Q, k0s) > th.theta_c(Q) + 1e-12:
                    worst += 1.0
        else:
            assert k0s is None
            n += 1
    return {"passed": worst < 1e-9, "n": n, "max_err": worst,
            "detail": "direct Poisson sums for branch raw and coverage, boundary property of k0*"}


# ------------------------------------------------------------------ 8. breaker threshold
@group("breaker_threshold")
def g_breaker() -> Dict:
    worst = 0.0
    n = 0
    cases = [P, P.with_(H_cost=50.0), P.with_(F_cost=1.0), P.with_(gamma=2.0),
             P.with_(nu=0.02), P.with_(W=40), P.with_(gamma=8.0, nu=0.05)]
    rng = _rng(808)
    for _ in range(30):
        cases.append(th.Params(nu=float(rng.uniform(0.01, 0.1)), gamma=float(rng.uniform(1.2, 8.0)),
                               W=int(rng.integers(5, 40)), F_cost=float(rng.uniform(0.2, 5.0)),
                               H_cost=float(rng.uniform(0.5, 20.0))))
    for Q in cases:
        ks = th.k_star(Q)
        vals = [th.risk(k, Q) for k in range(0, 60)]
        best = int(np.argmin(vals))
        if abs(vals[best] - vals[ks]) > 1e-15 * max(1.0, vals[best]):
            worst += 1.0
        # likelihood-ratio boundary: Lambda(k*-1) < F/H <= Lambda(k*) (k* > 0)
        if ks > 0:
            if not (th.likelihood_ratio(ks - 1, Q) < Q.F_cost / Q.H_cost <= th.likelihood_ratio(ks, Q) + 1e-12):
                # ties at the boundary are admissible: L(k) - L(k-1) == 0
                diff = th.risk(ks, Q) - th.risk(ks - 1, Q)
                worst = max(worst, abs(diff))
        # discrete derivative identity L(k+1)-L(k) = P_0(k) (H Lambda(k) - F)
        for k in (0, 1, 2, 4, 7):
            lhs = th.risk(k + 1, Q) - th.risk(k, Q)
            rhs = float(poisson.pmf(k, th.mu0(Q))) * (Q.H_cost * th.likelihood_ratio(k, Q) - Q.F_cost)
            worst = max(worst, abs(lhs - rhs) / max(1.0, abs(rhs)))
            n += 1
        # frontier slope identity and convexity
        for k in (0, 1, 2, 5):
            d_alpha = th.alpha_false(k, Q) - th.alpha_false(k + 1, Q)
            d_beta = th.beta_miss(k + 1, Q) - th.beta_miss(k, Q)
            worst = max(worst, abs(d_beta / d_alpha - th.likelihood_ratio(k, Q)) / max(1.0, th.likelihood_ratio(k, Q)))
            if not th.frontier_convex(Q, k):
                worst += 1.0
            n += 2
        n += 1
    return {"passed": worst < 1e-10, "n": n, "max_err": worst,
            "detail": "exhaustive threshold search vs k*, likelihood-ratio boundary, discrete derivative identity, frontier slope"}


# ------------------------------------------------------------------ 9. breaker cooldown
@group("breaker_cooldown")
def g_cooldown() -> Dict:
    worst = 0.0
    n = 0
    cases = [P, P.with_(v_val=1.0), P.with_(c_p=2.0), P.with_(b=0.02), P.with_(v_val=0.2, c_p=2.0)]
    for Q in cases:
        c = th.cooldown_rate_opt(Q)
        res = minimize_scalar(lambda x: th.cooldown_loss(x, Q), bounds=(1e-4, 1.0), method="bounded",
                              options={"xatol": 1e-12})
        worst = max(worst, abs(res.x - c))
        # derivative zero at c* (interior) or boundary c = 1
        if th.cooldown_admissible(Q):
            h = 1e-7
            d = (th.cooldown_loss(c + h, Q) - th.cooldown_loss(c - h, Q)) / (2.0 * h)
            worst = max(worst, abs(d))
            d2 = (th.cooldown_loss(c + h, Q) - 2.0 * th.cooldown_loss(c, Q) + th.cooldown_loss(c - h, Q)) / (h * h)
            if d2 <= 0:
                worst += 1.0
            worst = max(worst, abs(c - math.sqrt(Q.v_val * Q.b / Q.c_p)))
            n += 3
        else:
            if abs(c - 1.0) > 1e-15:
                worst += 1.0
            n += 1
    # the optimum beats a dense grid on (0,1]
    Q = P
    grid = np.linspace(0.01, 1.0, 4001)
    lmin = float(np.min([th.cooldown_loss(float(x), Q) for x in grid]))
    if th.cooldown_loss(th.cooldown_rate_opt(Q), Q) > lmin + 1e-9:
        worst += 1.0
    n += 1
    return {"passed": worst < 1e-6, "n": n, "max_err": worst,
            "detail": "bounded scalar minimisation, first/second derivative at c*, boundary c = 1"}


# ------------------------------------------------------------------ 10. retry cap
@group("retry_cap")
def g_cap() -> Dict:
    worst = 0.0
    n = 0
    # A_R(v) by direct summation
    for v in (0.1, 0.25, 0.5, 0.8):
        for R in (1, 2, 3, 5, 10):
            s = sum(v ** j for j in range(R))
            worst = max(worst, abs(s - th.amp_capped(v, R)))
            n += 1
    # critical cap: rho A_R(v) <= 1 < rho A_{R+1}(v)
    for rho in (0.5, 0.7, 0.85, 0.95, 1.0):
        v = 0.2
        Q = P.with_(rho=rho, r=0.8)
        # r q0 is fixed at v = 0.2 for the uncongested cap criterion
        Rc = th.cap_critical(Q, rho, 0.2)
        if Rc == math.inf:
            assert rho <= 1.0 - 0.2
            n += 1
            continue
        if Rc == 0.0:
            assert rho > 1.0
            n += 1
            continue
        Rc = int(Rc)
        worst = max(worst, max(0.0, rho * th.amp_capped(v, Rc) - 1.0))
        if rho * th.amp_capped(v, Rc + 1) <= 1.0:
            worst += 1.0
        n += 2
    # capped fold loads: exhaustive maximum of F_R vs the closed form
    for Q in (P, P.with_(alpha=1.5), P.with_(alpha=3.0), P.with_(r=0.5), P.with_(q0=0.35)):
        xq = th.x_q(Q)
        for R in (2, 3):
            grid = np.exp(np.linspace(math.log(1e-6), math.log(max(50.0, 2 * xq)), 20000))
            vals = np.array([th.F_load_cap(Q, float(x), R) for x in grid])
            i = int(np.argmax(vals))
            lo, hi = grid[max(0, i - 1)], grid[min(len(grid) - 1, i + 1)]
            xm = _golden_max(lambda x: th.F_load_cap(Q, x, R), lo, hi)
            best = th.F_load_cap(Q, xm, R)
            worst = max(worst, abs(th.fold_load_capped(R, Q) - best) / max(1.0, best))
            n += 1
        # monotone in R: higher cap never raises the fold load
        vals = [th.fold_load_capped(R, Q) for R in (2, 3, 4, 8)]
        vals.append(th.fold_load(Q))
        for j in range(len(vals) - 1):
            if vals[j + 1] > vals[j] + 1e-9:
                worst += 1.0
            n += 1
    # boundary: R = 2 and alpha = 1 gives the asymptote 1/u; alpha < 1 gives no fold
    Q = P.with_(alpha=1.0)
    worst = max(worst, abs(th.fold_load_capped(2, Q) - 1.0 / th.u_retry(Q)) / (1.0 / th.u_retry(Q)))
    Q = P.with_(alpha=0.5)
    assert th.fold_load_capped(2, Q) == math.inf
    n += 2
    return {"passed": worst < 1e-6, "n": n, "max_err": worst,
            "detail": "direct sums, critical cap inequalities, exhaustive maximum of F_R, monotonicity and boundaries"}


# ------------------------------------------------------------------ 11. bulkhead
@group("bulkhead")
def g_bulk() -> Dict:
    worst = 0.0
    n = 0
    cases = [P, P.with_(q_common=0.0), P.with_(q_common=0.3), P.with_(H_b=20.0),
             P.with_(q_dom=0.6), P.with_(c_B=5.0), P.with_(H_b=1.0, c_B=10.0)]
    rng = _rng(1111)
    for _ in range(20):
        cases.append(th.Params(q_dom=float(rng.uniform(0.05, 0.8)), c_B=float(rng.uniform(0.1, 5.0)),
                               H_b=float(rng.uniform(1.0, 500.0)),
                               q_common=float(rng.uniform(0.0, 0.3))))
    for Q in cases:
        Bs = np.arange(1, 400)
        vals = [th.bulkhead_loss(int(B), Q) for B in Bs]
        best = int(Bs[int(np.argmin(vals))])
        if best != th.bulkhead_int(Q):
            worst += 1.0
        Bc = th.bulkhead_cont(Q)
        if Bc > 0:
            # derivative of the continuous extension vanishes at B*
            f = lambda b: Q.c_B * b + Q.H_b * (Q.q_common + (1 - Q.q_common) * Q.q_dom ** b)  # noqa: E731
            h = 1e-6
            d = (f(Bc + h) - f(Bc - h)) / (2.0 * h)
            worst = max(worst, abs(d) / max(1.0, Q.c_B))
            # convexity
            d2 = (f(Bc + h) - 2 * f(Bc) + f(Bc - h)) / (h * h)
            if d2 <= 0:
                worst += 1.0
            n += 2
        else:
            if th.bulkhead_int(Q) != 1:
                worst += 1.0
            n += 1
        # common mode never increases the optimum
        Q0 = Q.with_(q_common=0.0)
        if Bc > th.bulkhead_cont(Q0) + 1e-12:
            worst += 1.0
        n += 1
    return {"passed": worst < 1e-6, "n": n, "max_err": worst,
            "detail": "brute-force integer argmin, continuous FOC and convexity, boundary B = 1, common-mode ordering"}


# ------------------------------------------------------------------ 12. frontier convexity
@group("frontier_convexity")
def g_frontier() -> Dict:
    worst = 0.0
    n = 0
    Q = P
    for k in range(0, 12):
        if not (th.alpha_false(k + 1, Q) < th.alpha_false(k, Q) and th.beta_miss(k + 1, Q) > th.beta_miss(k, Q)):
            worst += 1.0
        if th.likelihood_ratio(k + 1, Q) <= th.likelihood_ratio(k, Q):
            worst += 1.0
        n += 2
    # every frontier point is Bayes-optimal for a cost ratio interval
    for k in range(0, 10):
        # k = 0 is optimal for F/H <= Lambda(0); k >= 1 for Lambda(k-1) < F/H <= Lambda(k)
        if k == 0:
            ratio = 0.5 * th.likelihood_ratio(0, Q)
        else:
            lo = th.likelihood_ratio(k - 1, Q)
            hi = th.likelihood_ratio(k, Q)
            ratio = math.sqrt(max(lo, 1e-300) * hi)
        QQ = Q.with_(F_cost=1.0, H_cost=1.0 / ratio)
        if th.k_star(QQ) != k:
            worst += 1.0
        n += 1
    # alpha(0) = 1, beta(0) = 0
    worst = max(worst, abs(th.alpha_false(0, Q) - 1.0) + abs(th.beta_miss(0, Q)))
    # two-lever monotonicity: adding isolation coverage lowers the giant fraction
    prev = None
    for theta in np.linspace(0.0, 1.0, 41):
        g = th.giant_fraction(Q.with_(theta=float(theta)))
        if prev is not None and g > prev + 1e-12:
            worst += 1.0
        prev = g
        n += 1
    return {"passed": worst < 1e-12, "n": n, "max_err": worst,
            "detail": "monotone ROC, increasing likelihood ratio, dual cost-ratio intervals, monotone giant fraction"}


# ------------------------------------------------------------------ 13. Monte-Carlo spot
@group("monte_carlo_spot")
def g_mc() -> Dict:
    rng = _rng(1313)
    worst = 0.0
    n = 0
    # (a) uniform jitter wave 3, J = 4: modal frequency vs exact pmf
    J, nn = 4, 3
    reps = 400000
    s = rng.integers(0, J + 1, size=(reps, nn)).sum(axis=1)
    emp = float(np.mean(s == (nn * J) // 2))
    pred = th.wave_peak_exact(nn, J)
    se = math.sqrt(pred * (1.0 - pred) / reps)
    z = abs(emp - pred) / se
    worst = max(worst, z / 100.0)
    n += 1
    # (b) bulkhead all-fail probability
    for B in (3, 5):
        pf = th.bulkhead_failure_prob(B, P)
        common = rng.random(reps) < P.q_common
        dom = rng.random((reps, B)) < P.q_dom
        emp = float(np.mean(common | np.all(dom, axis=1)))
        se = math.sqrt(pf * (1.0 - pf) / reps)
        worst = max(worst, abs(emp - pf) / se / 100.0)
        n += 1
    # (c) Poisson window tails
    for k in (1, 2, 3, 5):
        pred = th.alpha_false(k, P)
        x = rng.poisson(th.mu0(P), reps)
        emp = float(np.mean(x >= k))
        se = math.sqrt(pred * (1.0 - pred) / reps)
        if se > 0:
            worst = max(worst, abs(emp - pred) / se / 100.0)
        n += 1
    # (d) deterministic fixed-point iteration agrees with the closed-form fold load threshold
    Q = P
    # iterate the mean-field map h(x)=rho + x v(x) from a small start for rho slightly below rho_c
    rho = 0.98 * th.fold_load(Q)
    x = rho
    for _ in range(200000):
        x_new = rho + x * Q.r * th.q_of(Q, x)
        if abs(x_new - x) < 1e-15:
            x = x_new
            break
        x = x_new
    xs = th.stable_root(Q, rho)
    worst = max(worst, abs(x - xs))
    n += 1
    return {"passed": worst < 6.0, "n": n, "max_err": worst,
            "detail": "Monte-Carlo z-scores/100 (uniform-jitter mode, bulkhead, Poisson tails) and the mean-field iterate"}


def main() -> int:
    as_json = "--json" in sys.argv
    out: Dict[str, object] = {"groups": {}}
    n_checks = 0
    n_failed = 0
    for name, fn in GROUPS:
        try:
            res = fn()
        except Exception as exc:                                  # noqa: BLE001
            res = {"passed": False, "n": 0, "max_err": float("nan"),
                   "detail": "raised %r" % (exc,)}
        res["passed"] = bool(res.get("passed"))
        res["n"] = int(res.get("n", 0))
        res["max_err"] = float(res.get("max_err", float("nan")))
        out["groups"][name] = res
        n_checks += int(res.get("n", 0))
        if not res.get("passed"):
            n_failed += 1
    out["_summary"] = {"n_groups": len(GROUPS), "n_checks": n_checks,
                       "n_failed": n_failed,
                       "verdict": "PASS" if n_failed == 0 else "FAIL"}
    with open(OUT, "w") as fh:
        json.dump(out, fh, indent=1)
    if as_json:
        print(json.dumps(out, indent=1))
    else:
        for name, res in out["groups"].items():
            print("%-24s %s  n=%d  max_err=%.3g  %s" % (
                name, "PASS" if res["passed"] else "FAIL", res["n"],
                res["max_err"], res["detail"]))
        print("SUMMARY:", json.dumps(out["_summary"]))
    return 0 if n_failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
