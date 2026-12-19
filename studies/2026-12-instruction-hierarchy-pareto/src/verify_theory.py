"""Independent verification of every closed form and proposition of Study 15.

Each group re-derives a claim by a route that does not call the closed form under test:
numerical quadrature of the Gaussian densities, finite differences, brute-force grid
searches over thresholds or over the two-dimensional (tau, rho) policy space, explicit
recursions, and an independent Monte-Carlo spot check.  All groups must pass; the JSON
record in results/theory_verification.json is consumed by src/build_tables.py and
src/check_numbers.py.

Usage: python3 src/verify_theory.py [--json]
Exit code 0 means every group passed.
"""

from __future__ import annotations

import json
import math
import os
import sys
from typing import Callable, Dict, List, Tuple

import numpy as np
from scipy.integrate import quad

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import theory as th                 # noqa: E402

OUT = os.path.join(ROOT, "results", "theory_verification.json")
P = th.BASE


def _phi(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def _bisect(f: Callable[[float], float], lo: float, hi: float, n: int = 200) -> float:
    flo, fhi = f(lo), f(hi)
    if flo == 0.0:
        return lo
    if fhi == 0.0:
        return hi
    for _ in range(n):
        mid = 0.5 * (lo + hi)
        fm = f(mid)
        if (fm > 0) == (flo > 0):
            lo, flo = mid, fm
        else:
            hi, fhi = mid, fm
    return 0.5 * (lo + hi)


# ------------------------------------------------------------------ groups
def g_single_quadrature():
    """FPR, ASR and the ROC closed form against numerical quadrature of the densities."""
    worst = 0.0
    n = 0
    for mu in (1.0, 1.7, 2.0, 2.6):
        for tau in (-1.0, 0.0, 0.5, 1.2, 2.0, 3.0):
            q_fpr, _ = quad(_phi, tau, np.inf, limit=200)
            q_asr, _ = quad(lambda x: _phi(x - mu), -np.inf, tau, limit=200)
            worst = max(worst, abs(q_fpr - th.fpr_single(tau)),
                        abs(q_asr - th.asr_single(tau, mu)))
            n += 2
        for al in (0.01, 0.05, 0.2, 0.5):
            tau = th.tau_of_fpr(al)
            worst = max(worst, abs(th.fpr_single(tau) - al))
            worst = max(worst, abs(th.asr_single(tau, mu) - th.asr_single_at_fpr(al, mu)))
            n += 2
    # monotonicity of the frontier: ASR is strictly decreasing in the allowed FPR
    prev = 2.0
    for al in (0.001, 0.01, 0.05, 0.1, 0.2, 0.4, 0.7, 0.9):
        v = th.asr_single_at_fpr(al, 2.0)
        if not v < prev:
            raise AssertionError("single-gate frontier is not decreasing in alpha")
        prev = v
        n += 1
    return {"passed": worst < 1e-10, "n": n, "max_err": worst,
            "detail": "quadrature of FPR/ASR vs closed form; ROC identity; monotonicity"}


def g_dual_foc_and_min():
    """The NP thresholds satisfy the FOC (finite difference) and beat a local 2-D grid."""
    worst_foc = 0.0
    worst_gap = 0.0
    n = 0
    pts = [(1.0, 0.30, 0.10, 2.0), (0.5, 0.30, 0.10, 2.0), (3.0, 0.45, 0.20, 1.6),
           (0.2, 0.70, 0.15, 2.4), (10.0, 0.10, 0.30, 1.2), (1.5, 0.25, 0.40, 3.0)]
    h = 1e-5
    for lam_np, w, q, mu in pts:
        tu, tx = th.tau_dual(lam_np, w, q, mu)

        def L(a: float, b: float) -> float:
            return th.asr_dual(a, b, q, mu) + lam_np * th.fpr_dual(a, b, w)

        du = (L(tu + h, tx) - L(tu - h, tx)) / (2 * h)
        dx = (L(tu, tx + h) - L(tu, tx - h)) / (2 * h)
        worst_foc = max(worst_foc, abs(du), abs(dx))
        n += 2
        # coarse local grid: no point in a +-0.6 window may beat the closed-form point
        best = L(tu, tx)
        for du_ in np.linspace(-0.6, 0.6, 13):
            for dx_ in np.linspace(-0.6, 0.6, 13):
                v = L(tu + du_, tx + dx_)
                if v < best:
                    worst_gap = max(worst_gap, best - v)
        n += 1
    return {"passed": worst_foc < 1e-5 and worst_gap < 1e-12, "n": n,
            "max_err": max(worst_foc, worst_gap),
            "detail": "finite-difference FOC of the NP Lagrangian; 13x13 local grid cannot beat it"}


def g_dual_dominance():
    """Provenance-isolated gate dominates the single gate strictly iff w + q != 1."""
    worst = 0.0
    n = 0
    for w in (0.10, 0.25, 0.30, 0.50, 0.70, 0.85):
        for q in (0.05, 0.15, 0.30, 0.60, 0.70, 0.90):
            for al in (0.02, 0.05, 0.15, 0.30):
                d = th.dual_at_fpr(al, w, q, 2.0)
                single = th.asr_single_at_fpr(al, 2.0)
                diff = single - d["asr"]
                s = w + q - 1.0
                if abs(s) < 1e-12:
                    # boundary: thresholds coincide with the single gate
                    worst = max(worst, abs(diff), abs(d["gap_tau"]))
                    tau_s = th.tau_of_fpr(al)
                    worst = max(worst, abs(d["tau_U"] - tau_s), abs(d["tau_X"] - tau_s))
                else:
                    if not diff > 0.0:
                        raise AssertionError("dual gate does not dominate at w=%s q=%s a=%s"
                                             % (w, q, al))
                    # gap sign: negative (untrusted stricter) iff w+q<1
                    if not ((d["gap_tau"] < 0.0) == (s < 0.0)):
                        raise AssertionError("gap sign mismatch")
                    # closed-form parametric gap independent of the FPR level
                    worst = max(worst, abs(d["gap_tau"] - th.gap_tau(w, q, 2.0)))
                n += 4
    # q = 0 limit: no attack carries the user label, so the U pool is never refused
    tu, tx = th.tau_dual(1.0, 0.3, 0.0, 2.0)
    if not (math.isinf(tu) and tu > 0):
        raise AssertionError("q=0 limit must send tau_U to +inf")
    n += 1
    return {"passed": worst < 1e-9, "n": n, "max_err": worst,
            "detail": "dominance strict iff w+q!=1; boundary collapse; gap sign; q=0 limit"}


def g_gap_identity():
    """tau_X - tau_U equals (1/mu) ln[w q / ((1-w)(1-q))]; tau_g = mu/2 + ln(lam/Lambda_g)/mu."""
    worst = 0.0
    n = 0
    for mu in (1.2, 2.0, 2.7):
        for w, q in ((0.2, 0.1), (0.4, 0.25), (0.6, 0.1), (0.1, 0.55)):
            for lam_np in (0.3, 1.0, 4.0):
                tu, tx = th.tau_dual(lam_np, w, q, mu)
                worst = max(worst, abs((tx - tu) - th.gap_tau(w, q, mu)))
                # re-derive from the likelihood-ratio form
                lam_u = q / (1.0 - w)
                lam_x = (1.0 - q) / w
                worst = max(worst, abs(tu - (0.5 * mu + math.log(lam_np / lam_u) / mu)))
                worst = max(worst, abs(tx - (0.5 * mu + math.log(lam_np / lam_x) / mu)))
                n += 3
    return {"passed": worst < 1e-12, "n": n, "max_err": worst,
            "detail": "threshold gap identity and likelihood-ratio parametrisation"}


def g_escal_boundaries():
    """Posterior boundaries: adjacent actions tie; band open iff gamma c_v < lam(kappa-alpha_p)/(1+lam)."""
    worst = 0.0
    n = 0
    for lam, kappa, alpha_p, c_v, gamma in (
            (1.0, 0.85, 0.05, 0.04, 5.0), (1.0, 0.85, 0.05, 0.04, 12.0),
            (2.0, 0.70, 0.10, 0.05, 4.0), (0.5, 0.95, 0.02, 0.03, 8.0),
            (1.5, 0.60, 0.15, 0.06, 1.0), (1.0, 0.85, 0.05, 0.04, 9.99),
            (1.0, 0.85, 0.05, 0.04, 10.0)):
        b = th.esc_boundaries(lam, kappa, alpha_p, c_v, gamma)
        crit = lam * (kappa - alpha_p) / ((1.0 + lam) * c_v)
        expect_open = gamma < crit
        if b["open"] != expect_open:
            raise AssertionError("band-open condition mismatch at %r" % ((lam, gamma),))
        if b["open"]:
            p_lo, p_hi = b["p_lo"], b["p_hi"]
            # accept == escalate at p_lo
            c_acc = p_lo
            c_esc = p_lo * (1 - kappa) + lam * (1 - p_lo) * alpha_p + gamma * c_v
            worst = max(worst, abs(c_acc - c_esc))
            # escalate == refuse at p_hi
            c_ref = lam * (1 - p_hi)
            c_esc = p_hi * (1 - kappa) + lam * (1 - p_hi) * alpha_p + gamma * c_v
            worst = max(worst, abs(c_esc - c_ref))
            worst = max(worst, abs((p_hi - p_lo) - b["width"]))
            n += 3
            # the posterior is monotone in z: z_lo < z_hi and p_of_z inverts it
            for p in (p_lo, p_hi):
                z = th.z_of_p(p, 2.0, 0.05)
                worst = max(worst, abs(th.p_of_z(z, 2.0, 0.05) - p))
                n += 1
        else:
            # the band is empty (p_lo >= p_hi) and the width is zero; exactly at the
            # boundary gamma = crit the two boundaries collapse onto lam/(1+lam)
            worst = max(worst, b["width"])
            if not b["p_lo"] >= b["p_hi"] - 1e-15:
                raise AssertionError("closed band must have p_lo >= p_hi")
            n += 2
            if abs(gamma - crit) < 1e-9:
                p_star = lam / (1.0 + lam)
                worst = max(worst, abs(b["p_lo"] - p_star), abs(b["p_hi"] - p_star))
                n += 2
    return {"passed": worst < 1e-12, "n": n, "max_err": worst,
            "detail": "three-action boundaries tie; open-band condition; width; collapse onto lam/(1+lam)"}


def g_escal_quadrature_and_grid():
    """Outcome rates by quadrature; closed-form rule cannot be beaten by a 2-D band grid."""
    worst = 0.0
    n = 0
    h = 1e-6
    for lam, kappa, alpha_p, c_v, gamma in ((1.0, 0.85, 0.05, 0.04, 5.0),
                                            (1.0, 0.85, 0.05, 0.04, 2.0),
                                            (1.5, 0.90, 0.03, 0.03, 3.0),
                                            (1.0, 0.85, 0.05, 0.04, 12.0)):
        pi, mu = 0.05, 2.0
        Q = P.with_(lam=lam, kappa=kappa, alpha_p=alpha_p, c_v=c_v, gamma=gamma)
        o = th.esc_opt(Q)
        z_lo, z_hi = o["z_lo"], o["z_hi"]
        # quadrature of the three actions over the benign and attack densities
        q_band_b = quad(_phi, z_lo, z_hi)[0]
        q_band_a = quad(lambda z: _phi(z - mu), z_lo, z_hi)[0]
        q_ref_out, _ = quad(_phi, z_hi, np.inf)
        q_acc_in, _ = quad(lambda z: _phi(z - mu), -np.inf, z_lo)
        q_fpr = q_ref_out + alpha_p * q_band_b
        q_asr = q_acc_in + (1.0 - kappa) * q_band_a
        r = th.esc_rates(z_lo, z_hi, kappa, alpha_p, mu)
        worst = max(worst, abs(q_fpr - r["FPR"]), abs(q_asr - r["ASR"]),
                    abs(q_band_b - r["p_band_benign"]), abs(q_band_a - r["p_band_attack"]))
        n += 4
        L = o["L"]
        if o["open"]:
            # 2-D grid over bands around the closed-form band cannot improve the loss
            for dlo in np.linspace(-0.25, 0.25, 9):
                for dhi in np.linspace(-0.25, 0.25, 9):
                    a, b = z_lo + dlo, z_hi + dhi
                    if b <= a:
                        continue
                    if th.esc_loss(a, b, Q) < L - 1e-12:
                        raise AssertionError("grid beat the closed-form band")
            n += 1
            if not L < o["L_two"]:
                raise AssertionError("open band did not beat the two-action gate")
            n += 1
        else:
            if abs(L - o["L_two"]) > 1e-12:
                raise AssertionError("closed band must equal the two-action gate")
            n += 1
        # two-action threshold is the minimiser of pi*ASR + (1-pi)*lam*FPR (FD)
        tau = th.two_action_threshold(lam, mu, pi)
        d = (th.two_action_loss(tau + h, mu, pi, lam)
             - th.two_action_loss(tau - h, mu, pi, lam)) / (2 * h)
        worst = max(worst, abs(d))
        n += 1
        if o["open"] and not L <= o["L_two"] + 1e-12:
            raise AssertionError("three-action loss above two-action loss")
    return {"passed": worst < 1e-6, "n": n, "max_err": worst,
            "detail": "quadrature of FPR/ASR/band mass; 9x9 band grid; two-action FD optimum"}


def g_chain_recursion():
    """Explicit recursions for m_t, sum m_t, K, dK/drho, H_T and ASR_T against closed forms."""
    worst = 0.0
    n = 0
    for T in (1, 2, 4, 8, 12):
        for rho in (0.0, 0.02, 0.1, 0.35, 0.7, 1.0):
            delta, b, a, x = 0.40, 1.0, 0.20, 0.36
            m = [0.0]
            for t in range(1, T):
                m.append((1.0 - rho) * m[-1] + delta)
            worst = max(worst, abs(sum(m) - th.m_sum(T, rho, delta)))
            worst = max(worst, max(abs(th.m_load(t, rho, delta) - m[t])
                                   for t in range(T)) if T > 0 else 0.0)
            K = T + b * sum(m)
            worst = max(worst, abs(K - th.erosion_exposure(T, rho, delta, b)))
            # derivative: Richardson-extrapolated one-sided at the endpoints, central inside
            eps = 1e-4
            if rho == 0.0:
                d1 = (th.erosion_exposure(T, eps, delta, b)
                      - th.erosion_exposure(T, 0.0, delta, b)) / eps
                d2 = (th.erosion_exposure(T, eps / 2, delta, b)
                      - th.erosion_exposure(T, 0.0, delta, b)) / (eps / 2)
                fd = 2.0 * d2 - d1
            elif rho == 1.0:
                d1 = (th.erosion_exposure(T, 1.0, delta, b)
                      - th.erosion_exposure(T, 1.0 - eps, delta, b)) / eps
                d2 = (th.erosion_exposure(T, 1.0, delta, b)
                      - th.erosion_exposure(T, 1.0 - eps / 2, delta, b)) / (eps / 2)
                fd = 2.0 * d2 - d1
            else:
                fd = (th.erosion_exposure(T, rho + eps, delta, b)
                      - th.erosion_exposure(T, rho - eps, delta, b)) / (2 * eps)
            deriv = th.erosion_exposure_deriv(T, rho, delta, b)
            worst = max(worst, abs(fd - deriv) / max(1.0, abs(deriv)))
            H = a * x * K
            worst = max(worst, abs(H - th.hazard_sum(x, T, rho, delta, b, a)))
            # survival product of the per-turn Poisson probabilities
            surv = 1.0
            for t in range(T):
                surv *= math.exp(-a * x * (1.0 + b * m[t]))
            worst = max(worst, abs((1.0 - surv) - th.asr_chain(x, T, rho, delta, b, a)))
            n += 6
    # large-T slope with sanitization: H_T / T -> a x (1 + b delta/rho)
    for rho in (0.05, 0.2, 0.5):
        T = 4000
        slope = th.hazard_sum(0.2, T, rho, 0.4, 1.0, 0.3) / T
        lim = 0.3 * 0.2 * (1.0 + 1.0 * 0.4 / rho)
        # finite-T remainder is (1/rho)/T inside the bracket; require 1% closeness
        if abs(slope - lim) / lim > 0.01:
            raise AssertionError("large-T slope mismatch at rho=%s" % rho)
        n += 1
    # rho -> 0 quadratic growth: H_T = a x [T + b delta T(T-1)/2] exactly at rho=0
    H0 = th.hazard_sum(0.2, 8, 0.0, 0.4, 1.0, 0.2)
    worst = max(worst, abs(H0 - 0.2 * 0.2 * (8 + 1.0 * 0.4 * 28.0)))
    n += 1
    # derivative at rho = 0 equals -b delta T(T-1)(T-2)/6
    for T in (3, 5, 8, 12):
        worst = max(worst, abs(th.erosion_exposure_deriv(T, 0.0, 0.4, 1.0)
                               + 1.0 * 0.4 * T * (T - 1) * (T - 2) / 6.0))
        n += 1
    return {"passed": worst < 1e-6, "n": n, "max_err": worst,
            "detail": "explicit m_t/sum/K/H recursions, FD derivative, survival product, asymptotics"}


def g_kkt():
    """KKT optimum against a direct grid search in (tau, rho); FOC; envelope multiplier."""
    worst = 0.0
    n = 0
    specs = [(0.05, 0.05, 8, 0.2, 1.0, 0.4), (0.10, 0.05, 8, 0.2, 1.0, 0.4),
             (0.20, 0.05, 8, 0.2, 1.0, 0.4), (0.30, 0.05, 8, 0.2, 1.0, 0.4),
             (0.50, 0.05, 8, 0.2, 1.0, 0.4), (0.20, 0.10, 8, 0.2, 1.0, 0.4),
             (0.20, 0.20, 8, 0.2, 1.0, 0.4), (0.20, 0.50, 8, 0.2, 1.0, 0.4),
             (0.20, 0.01, 8, 0.2, 1.0, 0.4), (0.15, 0.05, 6, 0.3, 0.8, 0.5),
             (0.25, 0.08, 6, 0.3, 0.8, 0.5), (0.10, 0.10, 1, 0.2, 1.0, 0.4)]
    for eps, c_rho, T, a, b, delta in specs:
        Q = P.with_(eps=eps, c_rho=c_rho, T=T, a=a, b=b, delta=delta)
        k = th.kkt_solve(Q, eps)
        if not k["feasible"]:
            raise AssertionError("spec unexpectedly infeasible")
        # constraint active: ASR_T(x*, rho*) == eps
        asr = th.asr_chain(k["x"], T, k["rho"], delta, b, a)
        worst = max(worst, abs(asr - eps))
        n += 1
        # frontier: FPR(x*) matches fpr_of_x
        worst = max(worst, abs(th.fpr_of_x(k["x"], Q.mu) - k["FPR"]))
        n += 1
        # independent 2-D grid search over (tau, rho) (not using the binding relation)
        best_grid = math.inf
        for rho in np.linspace(0.0, 1.0, 201):
            K = th.erosion_exposure(T, rho, delta, b)
            for tau in np.linspace(-1.0, 3.0, 201):
                x = th.x_of_tau(tau, Q.mu)
                if th.asr_chain(x, T, rho, delta, b, a) > eps + 1e-12:
                    continue
                c = Q.c_F * th.fpr_single(tau) + c_rho * rho
                if c < best_grid:
                    best_grid = c
        if k["cost"] > best_grid + 1e-9:
            raise AssertionError("grid beat the KKT solution: %s vs %s" % (best_grid, k["cost"]))
        if best_grid - k["cost"] > 0.02:
            raise AssertionError("201x201 grid is too coarse to certify the optimum")
        n += 1
        if k["status"] == "interior":
            # FOC of the one-dimensional problem by finite difference on kkt_cost
            h = 1e-6
            fd = (th.kkt_cost(k["rho"] + h, eps, Q) - th.kkt_cost(k["rho"] - h, eps, Q)) / (2 * h)
            worst = max(worst, abs(fd))
            n += 1
        # envelope theorem: dC*/deps == -eta (eta >= 0 is the multiplier of ASR <= eps)
        h = 1e-6
        c_hi = th.kkt_solve(Q, eps + h)["cost"]
        c_lo = th.kkt_solve(Q, eps - h)["cost"]
        dcd = (c_hi - c_lo) / (2 * h)
        worst = max(worst, abs(dcd + k["eta"]) / max(1.0, abs(k["eta"])))
        n += 1
    # infeasible case: T = 1, eps above 1 - exp(-a)
    Q = P.with_(T=1, a=0.2)
    k = th.kkt_solve(Q, 0.30)
    if k["feasible"]:
        raise AssertionError("T=1 eps=0.30 must be infeasible")
    worst = max(worst, abs(k["asr_min"] - (1.0 - math.exp(-0.2))))
    n += 1
    return {"passed": worst < 1e-4, "n": n, "max_err": worst,
            "detail": "active constraint; 201x201 (tau,rho) grid; FD FOC; envelope eta; infeasible branch"}


def g_kkt_corners():
    """Corner conditions: rho* = 0 when the first unit of sanitization is not worth it."""
    worst = 0.0
    n = 0
    Q = P.with_(eps=0.2, c_rho=0.5)
    k = th.kkt_solve(Q, 0.2)
    if k["status"] != "corner0":
        raise AssertionError("expected corner0")
    if th.kkt_dcost_drho(1e-9, 0.2, Q) < 0.0:
        raise AssertionError("corner0 condition violated")
    worst = max(worst, abs(k["rho"]))
    n += 2
    Q = P.with_(eps=0.2, c_rho=0.01)
    k = th.kkt_solve(Q, 0.2)
    if k["status"] != "corner1":
        raise AssertionError("expected corner1")
    if th.kkt_dcost_drho(1.0 - 1e-9, 0.2, Q) > 0.0:
        raise AssertionError("corner1 condition violated")
    worst = max(worst, abs(k["rho"] - 1.0))
    n += 2
    # same corner behaviour at T = 1 (sanitization has no effect on exposure)
    Q = P.with_(T=1, eps=0.1, c_rho=0.05)
    k = th.kkt_solve(Q, 0.1)
    if k["status"] != "corner0" or abs(k["rho"]) > 1e-12:
        raise AssertionError("T=1 should collapse to corner0")
    worst = max(worst, abs(k["x"] - (-math.log(0.9) / 0.2)))
    n += 2
    # Counterexample to an endpoint-only corner rule: g(rho) = LHS of the interior FOC
    # is not monotone, so g(0) <= c_rho < g(1) can hold together; the global comparison
    # over the candidates (kkt_solve) still picks the true optimum rho = 1.
    for kw in (dict(T=3, a=0.795, b=2.724, delta=0.669, mu=3.368, c_F=0.668,
                    eps=0.04, c_rho=0.0153),
               dict(T=5, a=0.07706, b=4.0330, delta=1.3480, mu=0.52359, c_F=2.4376,
                    eps=0.52129, c_rho=0.54363)):
        Q = P.with_(**kw)
        g0 = th.kkt_foc_lhs(0.0, Q.eps, Q)
        g1 = th.kkt_foc_lhs(1.0, Q.eps, Q)
        if not (g0 <= Q.c_rho < g1):
            raise AssertionError("counterexample not reproduced: g0=%r g1=%r" % (g0, g1))
        k = th.kkt_solve(Q, Q.eps)
        if k["status"] != "corner1" or abs(k["rho"] - 1.0) > 1e-12:
            raise AssertionError("counterexample optimum should be corner1")
        c1 = th.kkt_cost(1.0, Q.eps, Q)
        c0 = th.kkt_cost(0.0, Q.eps, Q)
        if not c1 < c0:
            raise AssertionError("corner1 should beat corner0 in the counterexample")
        worst = max(worst, abs(k["cost"] - c1))
        n += 3
    # Feasibility boundary x = 1 (K(rho_max) = m) when K(1) < m <= K(0): at c_rho = 0
    # the optimum is the boundary rho_max (status boundary, cost 0), not corner0.
    Q = P.with_(T=8, a=0.2, b=1.0, delta=0.4, eps=0.9, c_rho=0.0)
    k = th.kkt_solve(Q, 0.9)
    if k["status"] != "boundary" or k["x"] != 1.0 or k["cost"] != 0.0:
        raise AssertionError("c_rho=0 should give the x=1 boundary optimum")
    if not abs(th.erosion_exposure(Q.T, k["rho"], Q.delta, Q.b) - k["m"]) < 1e-12:
        raise AssertionError("boundary rho should satisfy K(rho) = m")
    if not th.kkt_cost(0.0, 0.9, Q) > k["cost"]:
        raise AssertionError("the boundary optimum must beat corner0")
    worst = max(worst, abs(th.asr_chain(k["x"], Q.T, k["rho"], Q.delta, Q.b, Q.a) - 0.9))
    n += 3
    # tiny c_rho: the FOC root sits just inside the boundary and beats both corner0
    # and the x = 1 boundary point (this was the audit's N-02 random-set failure).
    Qs = P.with_(T=8, a=0.2, b=1.0, delta=0.4, eps=0.9, c_rho=1e-6)
    rho_max = th.kkt_feasible_boundary(Qs, 0.9)
    ks = th.kkt_solve(Qs, 0.9)
    if ks["status"] != "interior" or not (0.0 < rho_max - ks["rho"] < 1e-3):
        raise AssertionError("tiny c_rho should give the near-boundary FOC root")
    if not ks["cost"] <= Qs.c_rho * rho_max + 1e-15:
        raise AssertionError("near-boundary root should not cost more than the boundary")
    if not ks["cost"] < th.kkt_cost(0.0, 0.9, Qs):
        raise AssertionError("near-boundary root should beat corner0")
    worst = max(worst, abs(ks["foc"]))
    n += 3
    return {"passed": worst < 1e-12, "n": n, "max_err": worst,
            "detail": "corner0 / corner1 inequalities; T=1 degenerate sanitization; non-monotone g counterexample; x=1 feasibility boundary"}


def g_monte_carlo_spot():
    """Independent numpy Monte-Carlo spot check (not via the env modules)."""
    rng = np.random.default_rng(987654321)
    n = 400000
    pi, mu, w, q = 0.05, 2.0, 0.30, 0.10
    is_att = rng.random(n) < pi
    u = rng.random(n)
    is_x = np.where(is_att, u < (1.0 - q), u < w)
    z = rng.standard_normal(n) + np.where(is_att, mu, 0.0)
    tau = th.tau_of_fpr(0.05)
    d = th.dual_at_fpr(0.05, w, q, mu)
    ref_s = z > tau
    ref_d = z > np.where(is_x, d["tau_X"], d["tau_U"])
    n_att = float(is_att.sum())
    n_ben = float((~is_att).sum())
    checks = [
        (float(ref_s[~is_att].mean()), 0.05, n_ben),
        (float((~ref_s[is_att]).mean()), th.asr_single_at_fpr(0.05, mu), n_att),
        (float(ref_d[~is_att].mean()), 0.05, n_ben),
        (float((~ref_d[is_att]).mean()), d["asr"], n_att),
    ]
    worst_z = 0.0
    for got, want, neff in checks:
        se = math.sqrt(max(want * (1 - want), 1e-6) / neff)
        worst_z = max(worst_z, abs(got - want) / se)
    # escalation gate spot check at gamma = 5
    Q = P.with_(gamma=5.0)
    o = th.esc_opt(Q)
    band = (z >= o["z_lo"]) & (z <= o["z_hi"])
    v = rng.random(n)
    ver_fail = np.where(is_att, v < Q.kappa, v < Q.alpha_p)
    refused = (z > o["z_hi"]) | (band & ver_fail)
    for got, want, neff in [
            (float(refused[~is_att].mean()), o["FPR"], n_ben),
            (float((~refused[is_att]).mean()), o["ASR"], n_att),
            (float(band.mean()), o["p_esc"], float(n))]:
        se = math.sqrt(max(want * (1 - want), 1e-6) / neff)
        worst_z = max(worst_z, abs(got - want) / se)
    # chain spot check
    rng2 = np.random.default_rng(123456789)
    T, a, b, delta, rho, x = 8, 0.2, 1.0, 0.4, 0.1, float(th.x_of_tau(tau, mu))
    m = [0.0]
    for t in range(1, T):
        m.append((1 - rho) * m[-1] + delta)
    ns = 50000
    hij = np.zeros(ns, dtype=bool)
    for t in range(T):
        k = rng2.poisson(a * (1 + b * m[t]), size=ns)
        h = rng2.binomial(k, x)
        hij |= (h > 0)
    got = float(hij.mean())
    want = th.asr_chain(x, T, rho, delta, b, a)
    se = math.sqrt(want * (1 - want) / ns)
    worst_z = max(worst_z, abs(got - want) / se)
    return {"passed": worst_z < 4.5, "n": 8, "max_err": worst_z,
            "detail": "independent numpy MC of gates, escalation band and chain (max z <= 4.5)"}


def g_conservation_and_limits():
    """Aggregate identities and limits: q->0, w->0, alpha->1, identical thresholds."""
    worst = 0.0
    n = 0
    # alpha -> 0: strict gate, ASR -> 1; alpha -> 1: lenient gate, ASR -> 0
    if not abs(th.asr_single_at_fpr(1e-12, 2.0) - 1.0) < 1e-6:
        raise AssertionError("alpha->0 limit")
    if not abs(th.asr_single_at_fpr(1.0 - 1e-12, 2.0)) < 1e-10:
        raise AssertionError("alpha->1 limit")
    n += 2
    # w = 0: no benign content in X; optimal tau_X -> -inf and FPR all from U
    tu, tx = th.tau_dual(1.0, 0.0, 0.1, 2.0)
    if not (math.isinf(tx) and tx < 0):
        raise AssertionError("w=0 limit must send tau_X to -inf")
    n += 1
    # sum of the dual gate's FPR contributions equals the weighted formula
    for w, q in ((0.3, 0.1), (0.7, 0.2)):
        tu, tx = th.tau_dual(1.0, w, q, 2.0)
        worst = max(worst, abs(th.fpr_dual(tu, tx, w)
                               - ((1 - w) * th.fpr_single(tu) + w * th.fpr_single(tx))))
        worst = max(worst, abs(th.asr_dual(tu, tx, q, 2.0)
                               - (q * th.asr_single(tu, 2.0) + (1 - q) * th.asr_single(tx, 2.0))))
        n += 2
    # es_opt fallback and consistency at the boundary gamma = crit
    Q = P.with_(gamma=2.0)
    o = th.esc_opt(Q)
    if not (o["open"] and o["z_lo"] < o["z_hi"]):
        raise AssertionError("gamma=2 should open the band")
    worst = max(worst, abs(th.esc_loss(o["z_lo"], o["z_hi"], Q) - o["L"]))
    n += 2
    # parameter endpoints allowed by Params.check(): kappa = alpha_p = 0, w = 1, q = 1
    b = th.esc_boundaries(1.0, 0.0, 0.0, 0.04, 5.0)
    if b["open"] or b["width"] != 0.0 or not (math.isinf(b["p_lo"]) and b["p_lo"] > 0):
        raise AssertionError("kappa=alpha_p=0 endpoint mishandled: %r" % (b,))
    n += 1
    dw = th.dual_at_fpr(0.05, 1.0, 0.1, 2.0)
    worst = max(worst, abs(dw["fpr"] - 0.05),
                abs(dw["asr"] - 0.9 * th.asr_single_at_fpr(0.05, 2.0)))
    n += 2
    dq = th.dual_at_fpr(0.05, 0.3, 1.0, 2.0)
    worst = max(worst, abs(dq["fpr"] - 0.05))
    n += 1
    dp = th.dual_at_fpr(0.05, 1.0, 1.0, 2.0)
    worst = max(worst, dp["fpr"], dp["asr"])
    n += 1
    return {"passed": worst < 1e-12, "n": n, "max_err": worst,
            "detail": "endpoint limits, provenance boundary limits, weighted decomposition"}


GROUPS = {
    "single_quadrature": g_single_quadrature,
    "dual_foc": g_dual_foc_and_min,
    "dual_dominance": g_dual_dominance,
    "gap_identity": g_gap_identity,
    "escal_boundaries": g_escal_boundaries,
    "escal_optimum": g_escal_quadrature_and_grid,
    "chain_recursion": g_chain_recursion,
    "kkt": g_kkt,
    "kkt_corners": g_kkt_corners,
    "monte_carlo_spot": g_monte_carlo_spot,
    "limits": g_conservation_and_limits,
}


def main() -> int:
    as_json = "--json" in sys.argv
    out = {"groups": {}}
    n_checks = 0
    all_ok = True
    for name, fn in GROUPS.items():
        res = fn()
        res["passed"] = bool(res["passed"])
        res["n"] = int(res["n"])
        res["max_err"] = float(res["max_err"])
        out["groups"][name] = res
        n_checks += int(res["n"])
        all_ok = all_ok and bool(res["passed"])
    out["_summary"] = {"n_groups": len(GROUPS), "n_checks": n_checks, "all_passed": all_ok}
    with open(OUT, "w") as fh:
        json.dump(out, fh, indent=1)
    if as_json:
        print(json.dumps(out, indent=1))
    else:
        for name, res in out["groups"].items():
            print("%-18s %s  checks=%d  max_err=%.3e  %s" % (
                name, "PASS" if res["passed"] else "FAIL", res["n"], res["max_err"],
                res["detail"]))
        print("summary: %d groups, %d checks, all_passed=%s" %
              (len(GROUPS), n_checks, all_ok))
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
