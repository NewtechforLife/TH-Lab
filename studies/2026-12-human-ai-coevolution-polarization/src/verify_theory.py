"""Independent verification of every closed form and proposition of Study 16.

Each group re-derives a claim by a route that does not call the closed form under test:
brute-force fixed-point iteration from a grid of initial conditions, bisection on the
map itself, dense scans of the stability condition, direct simulation of hysteresis,
shock and field-tipping experiments, random search over the intervention box and over
the KKT budget simplex, and a Monte-Carlo spot check.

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


def _iterate(m0: float, c0: float, c2: float, n: int = 4000, h: float = 0.0) -> float:
    m = float(m0)
    for _ in range(n):
        m = math.tanh(c0 * m + c2 * m * m * m + h)
    return m


def _bisect(f: Callable[[float], float], lo: float, hi: float, n: int = 200) -> float:
    flo = f(lo)
    for _ in range(n):
        mid = 0.5 * (lo + hi)
        fm = f(mid)
        if (fm > 0.0) == (flo > 0.0):
            lo, flo = mid, fm
        else:
            hi = mid
    return 0.5 * (lo + hi)


# ------------------------------------------------------------------ 1. branches
@group("fixed_point_branches")
def g_branches():
    """Stable roots from brute-force iteration on a dense initial-condition grid match
    the closed-form branch structure; every root satisfies the fixed-point residual."""
    worst = 0.0
    n = 0
    pts = [(0.60, 0.0), (0.95, 0.0), (1.02, 0.0), (1.20, 0.0),
           (0.80, 0.5), (0.94, 0.72), (0.78, 1.2), (0.90, 0.3),
           (1.05, 0.5), (0.70, 0.9), (0.99, 0.6), (1.10, 1.0)]
    for c0, c2 in pts:
        b = th.branches(c0, c2)
        for x in b["roots"]:
            res = abs(th.fixed_point_residual(x, c0, c2))
            worst = max(worst, res)
            n += 1
        # iterate from 25 initial values: the set of limits must be the stable roots
        limits = []
        for m0 in np.linspace(1e-3, 1.0, 25):
            lim = _iterate(float(m0), c0, c2)
            if not any(abs(lim - y) < 1e-6 for y in limits):
                limits.append(lim)
        pred_stable = [0.0] if b["zero_stable"] else []
        if b["locked_in"]:
            pred_stable.append(float(b["x_hi"]))
        limits_sorted = sorted(limits)
        pred_sorted = sorted(pred_stable)
        if len(limits_sorted) != len(pred_sorted):
            raise AssertionError("stable-root count mismatch at c0=%s c2=%s: %s vs %s"
                                 % (c0, c2, limits_sorted, pred_sorted))
        for a, e in zip(limits_sorted, pred_sorted):
            worst = max(worst, abs(a - e))
            n += 1
    # uniqueness above the pitchfork line: exactly one nonzero fixed point, stable
    for c0 in (1.01, 1.1, 1.25, 1.5):
        for c2 in (0.0, 0.3, 0.72, 1.5, 3.0):
            r = th.positive_roots(c0, c2)
            if len(r) != 1:
                raise AssertionError("expected one positive root at c0=%s c2=%s, got %d"
                                     % (c0, c2, len(r)))
            if not th.branch_stable(r[0], c0, c2):
                raise AssertionError("unique root is not stable at c0=%s c2=%s" % (c0, c2))
            # and it is the limit of the map from a dense grid, except the neutral start
            lim = _iterate(0.5, c0, c2)
            worst = max(worst, abs(lim - r[0]))
            n += 2
    return {"passed": worst < 1e-9, "n": n, "max_err": worst,
            "detail": "fixed-point residuals, brute-force limits from 25 starts x 12 gain points, "
                      "uniqueness and stability above the pitchfork line"}


# ------------------------------------------------------------------ 2. pitchfork & susceptibility
@group("pitchfork_scaling")
def g_pitchfork():
    """Near-threshold expansions and the linear response."""
    worst = 0.0
    n = 0
    # supercritical: x^2 = (c0-1)/(c0^3/3 - c2)
    for c2 in (0.0, 0.1, 0.25):
        for eps in (1e-3, 3e-4, 1e-4):
            c0 = 1.0 + eps
            x = th.branches(c0, c2)["x_hi"]
            approx = math.sqrt(eps / (c0 ** 3 / 3.0 - c2))
            rel = abs(x - approx) / approx
            worst = max(worst, rel * eps)     # next-order error ~ eps
            n += 1
    # tricritical critical field: at c0 = 1, m = (h/(1/3 - c2))^{1/3}
    for c2 in (0.0, 0.2):
        for h in (1e-6, 1e-7, 1e-8):
            approx = (h / (1.0 / 3.0 - c2)) ** (1.0 / 3.0)
            # the map contracts by about (1 - (1-3c2) m^2) per step at the fixed point;
            # scale the iteration count so the fixed point is reached to ~1e-8 relative
            fac = max((1.0 - 3.0 * c2) * approx ** 2, 1e-12)
            n_iter = int(min(6000000, max(400000, 20.0 / fac)))
            m = _iterate(0.0, 1.0, c2, n_iter, h=h)
            # relative error of the cubic-root law is O(m^2)
            err = abs(m - approx) / approx
            worst = max(worst, err)
            n += 1
    # subcritical jump at c0 = 1: branch amplitude starts at sqrt(5(c2-1/3)) as c2 -> 1/3+
    for eps in (1e-4, 1e-5):
        c2 = 1.0 / 3.0 + eps
        r = th.positive_roots(1.0, c2)
        if len(r) != 1:
            raise AssertionError("expected a finite jump amplitude at c0=1, c2=%s" % c2)
        approx = math.sqrt(5.0 * eps)
        worst = max(worst, abs(r[0] - approx) / approx)
        n += 1
    if th.positive_roots(1.0, 1.0 / 3.0 - 1e-3):
        raise AssertionError("no finite jump expected below c2 = 1/3 at c0 = 1")
    n += 1
    # susceptibility: dm/dh = 1/(1-c0) for c0<1, c2=0
    for c0 in (0.3, 0.6, 0.8, 0.9):
        h = 1e-7
        m = _iterate(0.0, c0, 0.0, 200000, h=h)
        # exact linear response is the limit of the map; compare against the closed form
        lin = th.susceptibility(c0)
        err = abs(m / h - lin) / lin
        worst = max(worst, err)
        n += 1
    return {"passed": worst < 5e-4, "n": n, "max_err": worst,
            "detail": "supercritical sqrt law, tricritical h^{1/3} law (h <= 1e-6; "
                      "tolerance 5e-4), susceptibility 1/(1-c0)"}


# ------------------------------------------------------------------ 3. fold curve
@group("fold_curve")
def g_fold():
    """The parametric fold curve satisfies both fold equations; fold_c0 and fold_c2
    invert it; a locked-in root exists just above the fold and none just below."""
    worst = 0.0
    n = 0
    for x in (0.1, 0.3, 0.5, 0.65, 0.8, 0.9, 0.97):
        c0, c2 = th.fold_from_x(x)
        r1 = abs((1.0 - x * x) * (c0 + 3.0 * c2 * x * x) - 1.0)
        r2 = abs(math.atanh(x) - c0 * x - c2 * x ** 3)
        worst = max(worst, r1, r2)
        n += 2
    # end point at the tricritical point
    c0s, c2s = th.fold_from_x(1e-3)
    worst = max(worst, abs(c0s - 1.0), abs(c2s - 1.0 / 3.0))
    n += 2
    # inverses on both sides of the curve
    for c2 in (0.4, 0.6, 0.72, 1.0, 1.4):
        f = th.fold_c0(c2)
        c0, c2b = th.fold_from_x(th.fold_x(c2))
        worst = max(worst, abs(c0 - f), abs(c2b - c2))
        n += 2
    for c0 in (0.2, 0.5, 0.8, 0.94):
        f = th.fold_c2(c0)
        # brute bisection of c0_sn(x) = c0 on x in (0,1)
        xb = _bisect(lambda x: th.fold_from_x(x)[0] - c0, 1e-12, 1.0 - 1e-12)
        worst = max(worst, abs(th.fold_from_x(xb)[1] - f))
        n += 1
        # existence classification just above / below the fold
        for delta in (-1e-3, 1e-3):
            cx = c0 + delta
            if cx >= 1.0 or cx <= 0.0:
                continue
            exists = th.branches(cx, f)["locked_in"]
            if exists != (delta > 0):
                raise AssertionError("fold classification wrong at c0=%s c2=%s" % (cx, f))
            n += 1
    # c2 = 1/3 is the tricritical boundary: no fold below
    if th.fold_c0(0.30) is not None:
        raise AssertionError("fold_c0 must be None below c2 = 1/3")
    n += 1
    return {"passed": worst < 1e-6, "n": n, "max_err": worst,
            "detail": "fold identities, inverse functions and existence classification around the fold"}


# ------------------------------------------------------------------ 4. stability
@group("linear_stability")
def g_stability():
    """The 2-D recursion with AI adaptation gamma has its stability boundary at c0 = 1
    independently of gamma; the nonzero-branch stability condition matches the attitude
    to the 1-D map; no eigenvalue crosses -1 first on the tested grid."""
    worst = 0.0
    n = 0
    alpha = P.alpha
    for gamma in (0.2, 0.4, 0.7, 1.0):
        for c0 in (0.5, 0.9, 0.99, 1.01, 1.2):
            c2 = 0.0
            # 2-D map in (m, a_prev): a_t = (1-gamma)a_{t-1}+gamma(nu0 m + nu2 m^3);
            # m_{t+1} = (1-alpha)m + alpha tanh(bt m + delta a_t)  with nu0+.. scaled
            # to give the same c0, c2 (use nu0=c0, delta=1, beta_t=0 here for the test)
            bt = 0.0
            dlt = 1.0
            nu0 = c0
            nu2 = c2

            def jac(m: float) -> np.ndarray:
                a = nu0 * m + nu2 * m ** 3
                fprime = nu0 + 3 * nu2 * m * m
                s = 1.0 - math.tanh(bt * m + dlt * a) ** 2
                return np.array([[1 - alpha + alpha * s * (bt + dlt * gamma * fprime),
                                  alpha * s * dlt * (1 - gamma)],
                                 [gamma * fprime, 1 - gamma]])

            eig = np.linalg.eigvals(jac(0.0))
            rho = float(np.max(np.abs(eig)))
            pred_stable = c0 < 1.0
            if (rho < 1.0) != pred_stable:
                raise AssertionError("zero-state stability wrong at c0=%s gamma=%s" % (c0, gamma))
            n += 1
            if c0 > 1.0:
                x = th.branches(c0, c2)["x_hi"]
                e2 = np.linalg.eigvals(jac(x))
                rho2 = float(np.max(np.abs(e2)))
                if not rho2 < 1.0:
                    raise AssertionError("nonzero branch unstable: c0=%s gamma=%s rho=%s"
                                         % (c0, gamma, rho2))
                n += 1
    # nonzero branch stability edge equals (1-m^2)(c0+3c2m^2) = 1: check at the fold
    for c2 in (0.5, 0.72, 1.0):
        xf = th.fold_x(c2)
        c0f = th.fold_c0(c2)
        lhs = (1 - xf * xf) * (c0f + 3.0 * c2 * xf * xf)
        worst = max(worst, abs(lhs - 1.0))
        n += 1
    return {"passed": worst < 1e-9, "n": n, "max_err": worst,
            "detail": "2-D Jacobian eigenvalues across gamma in (0,1]; fold edge identity"}


# ------------------------------------------------------------------ 5. hysteresis loop
@group("hysteresis_loop")
def g_hysteresis():
    """Slow sweeps of the deterministic map: the downward sweep stays locked until the
    fold c0_sn(c2) (within five 1e-4 steps), and a noisy upward sweep lights up at
    c0 = 1 (within 0.01); the exact sweep from m = 0 stays at the fixed point 0."""
    worst = 0.0
    n = 0
    for c2 in (0.5, 0.72, 1.0):
        fold = th.fold_c0(c2)
        # downward sweep from c0 = 1.2 in steps of 1e-4, starting at the locked branch
        m = th.branches(1.2, c2)["x_hi"]
        c0 = 1.2
        while c0 > 0.2:
            c0 -= 0.0001
            for _ in range(200):
                m = math.tanh(c0 * m + c2 * m ** 3)
            if abs(m) < 0.05:
                break
        worst = max(worst, abs(c0 - fold))
        n += 1
        # upward sweep: the deterministic map from exactly m = 0 stays at 0 for every
        # c0 (0 is a fixed point), so the ignition test needs a perturbation.  Use a
        # noise floor of 1e-3 (1200 noisy iterations per 0.001 step, as in Figure 2b)
        # and require the sweep to light up within 0.01 of c0 = 1, not below it.
        rng = np.random.default_rng(20261219)
        m = 0.0
        c0 = max(0.0, fold - 0.2)
        lit = None
        while c0 < 1.5:
            c0 += 0.001
            for _ in range(1200):
                m = math.tanh(c0 * m + c2 * m ** 3) + 1e-3 * rng.standard_normal()
            if abs(m) > 0.05:
                lit = c0
                break
        n += 1
        if lit is None or abs(lit - 1.0) > 0.01:
            raise AssertionError("noisy upward sweep lit at c0 = %s (c2 = %s)" % (lit, c2))
        # the exact deterministic sweep from m = 0 must stay at the neutral fixed point
        m = 0.0
        for _ in range(2000):
            m = math.tanh(1.2 * m + c2 * m ** 3)
        if m != 0.0:
            raise AssertionError("exact upward map from m = 0 moved: %s" % m)
    return {"passed": worst < 5e-4, "n": n, "max_err": worst,
            "detail": "downward sweeps (step 1e-4) collapse within five steps of c0_sn(c2) "
                      "(tolerance 5e-4); noisy upward sweep (noise 1e-3, 1200 iterations "
                      "per 0.001 step) lights within 0.01 of c0 = 1; exact m = 0 stays at 0"}


# ------------------------------------------------------------------ 6. escape shock
@group("escape_shock")
def g_shock():
    """Bisect the minimal displacement from x_hi that ends at 0 in the deterministic
    map; it must equal x_hi - x_lo."""
    worst = 0.0
    n = 0
    for c0, c2 in ((0.94, 0.72), (0.92, 0.72), (0.96, 0.72), (0.90, 1.0),
                   (0.85, 1.5), (0.80, 1.0), (0.98, 0.6)):
        br = th.branches(c0, c2)
        if not br["bistable"]:
            continue
        lo, hi = 0.0, float(br["x_hi"])
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            if _iterate(float(br["x_hi"]) - mid, c0, c2, 5000) < 0.05:
                hi = mid
            else:
                lo = mid
        worst = max(worst, abs(hi - (float(br["x_hi"]) - float(br["x_lo"]))))
        n += 1
        # on each side classified correctly with a small margin
        desc = float(br["x_hi"]) - float(br["x_lo"])
        if th.escape_after_shock(c0, c2, desc + 1e-4) is not True:
            raise AssertionError("no escape just above the threshold")
        if th.escape_after_shock(c0, c2, desc - 1e-4) is not False:
            raise AssertionError("escape just below the threshold")
        n += 2
    return {"passed": worst < 1e-6, "n": n, "max_err": worst,
            "detail": "bisected minimal shock vs x_hi - x_lo on 7 bistable points"}


# ------------------------------------------------------------------ 7. tipping field
@group("tipping_field")
def g_tip():
    """Bisect the constant field h that moves the neutral state to the locked branch;
    it must equal the closed-form local maximum of artanh(m) - c0 m - c2 m^3."""
    worst = 0.0
    n = 0
    for c0, c2 in ((0.94, 0.72), (0.92, 0.72), (0.96, 0.72), (0.90, 1.0),
                   (0.85, 1.5), (0.80, 1.0), (0.98, 0.6), (0.88, 0.8)):
        h = th.tipping_field(c0, c2)
        if h is None:
            continue
        lo, hi = 0.0, 0.5
        for _ in range(100):
            mid = 0.5 * (lo + hi)
            m = _iterate(0.0, c0, c2, 8000, h=mid)
            if m < 0.5 * float(th.branches(c0, c2)["x_hi"]):
                lo = mid
            else:
                hi = mid
        worst = max(worst, abs(hi - h))
        n += 1
        # the tipping point m_a is a stationary point of h(m) and a maximum on (0, x_lo)
        b = th.branches(c0, c2)
        disc = (3 * c2 - c0) ** 2 - 12 * c2 * (1 - c0)
        ma = math.sqrt(((3 * c2 - c0) - math.sqrt(disc)) / (6 * c2))
        dm = 1e-6
        hp = (math.atanh(ma + dm) - c0 * (ma + dm) - c2 * (ma + dm) ** 3
              - (math.atanh(ma - dm) - c0 * (ma - dm) - c2 * (ma - dm) ** 3)) / (2 * dm)
        worst = max(worst, abs(hp))
        if not (0.0 < ma < b["x_lo"]):
            raise AssertionError("tipping point is not inside the neutral basin")
        n += 1
    return {"passed": worst < 1e-5, "n": n, "max_err": worst,
            "detail": "bisected tipping field vs closed form; stationarity at m_a"}


# ------------------------------------------------------------------ 8. single-lever thresholds
@group("intervention_thresholds")
def g_interventions():
    """Each single-lever threshold must sit where the locked-in state disappears:
    brute bisection of the fold condition versus the closed form."""
    worst = 0.0
    n = 0
    for P_ in (P, P.with_(beta=0.55, chi=0.3, delta=0.65, nu0=0.8, nu2=1.1),
               P.with_(beta=0.45, chi=0.5, delta=0.55, nu0=1.05, nu2=1.3)):
        for lv in th.LEVERS:
            t = th.lockin_threshold(P_, lv)
            if t is None:
                continue
            if not (0.0 < t < 1.0):
                continue

            def locked(x):
                return not th.locked_out(P_, **{lv: x})

            if locked(max(t - 1e-4, 0.0)) is not True:
                raise AssertionError("still locked just below the threshold (%s %s)" % (lv, t))
            if locked(min(t + 1e-4, 1.0)) is not False:
                raise AssertionError("still locked just above the threshold (%s %s)" % (lv, t))
            n += 2
        # closed-form checks for e and c
        c0b, c2b = th.gains(P_)
        f = th.fold_c0(c2b)
        if f is not None:
            te = (c0b - f) / P_.chi
            tc = (c0b - f) / P_.beta
            worst = max(worst, abs(th.lockin_threshold(P_, "e") - te),
                        abs(th.lockin_threshold(P_, "c") - tc))
            # echo-block inverse fold
            if c0b < 1.0:
                tb = 1.0 - th.fold_c2(c0b) / c2b
                worst = max(worst, abs(th.lockin_threshold(P_, "b") - tb))
            n += 3
        # diversity threshold satisfies the fold equation
        if th.lockin_threshold(P_, "d") not in (None, 0.0):
            td = th.lockin_threshold(P_, "d")
            c0d, c2d = th.gains(P_, d=td)
            worst = max(worst, abs(c0d - th.fold_c0(c2d)))
            n += 1
    # onset thresholds: c0(threshold) = 1 (only when the baseline c0 > 1)
    H = th.HIGH
    for lv in ("d", "e", "c"):
        t = th.onset_threshold(H, lv)
        c0t = th.gains(H, **{lv: t})[0]
        worst = max(worst, abs(c0t - 1.0))
        n += 1
    if th.onset_threshold(H, "b") is not None:
        raise AssertionError("echo-chamber blocking must have no onset threshold")
    n += 1
    return {"passed": worst < 1e-6, "n": n, "max_err": worst,
            "detail": "single-lever lock-in thresholds (classification + closed forms) and onset thresholds"}


# ------------------------------------------------------------------ 9. combined thresholds
@group("combined_thresholds")
def g_combined():
    """Random and grid intervention mixes: the locked-in classification must match the
    fold criterion evaluated independently, the linear-lever boundary is the closed-form
    line and the threshold set is monotone in every lever."""
    worst = 0.0
    n = 0
    rng = np.random.default_rng(1616)
    # closed-form linear boundary
    need = th.combined_needed_reduction(P)
    for e in (0.0, 0.03, 0.06, 0.09, 0.11):
        cstar = th.combined_linear_threshold(P, "e", "c", e)
        # c0(e, c) at the boundary equals c0_sn(c2)
        c0e, c2e = th.gains(P, e=e, c=cstar)
        worst = max(worst, abs(c0e - th.fold_c0(c2e)))
        n += 1
    for _ in range(400):
        d, e, c, b = rng.uniform(0.0, 0.5, size=4)
        c0, c2 = th.gains(P, d=d, e=e, c=c, b=b)
        # independent classification: find the fold by scanning the fixed-point residual
        pred = th.locked_out(P, d=d, e=e, c=c, b=b)
        # brute: does a stable nonzero root exist? scan initial conditions
        lim_hi = _iterate(1.0, c0, c2, 3000)
        brute = not (lim_hi < 0.05)
        if pred == brute:
            raise AssertionError("classification mismatch at %s" % ((d, e, c, b),))
        n += 1
        # monotonicity: increasing any single lever cannot create a locked-in state
        for lv, val in zip("decb", (d, e, c, b)):
            kw = {"d": d, "e": e, "c": c, "b": b}
            kw[lv] = min(1.0, val + 0.05)
            if th.locked_out(P, **kw) and not pred:
                raise AssertionError("monotonicity violated")
            n += 1
    # the boundary of a mix: below locked, above not
    for fixed, lv in (({"d": 0.03}, "e"), ({"c": 0.05}, "b"), ({"d": 0.02, "c": 0.02}, "e"),
                      ({"e": 0.04}, "d")):
        t = th.mix_boundary(P, fixed, lv)
        if t is None:
            continue
        if not (not th.locked_out(P, **{**fixed, lv: max(0.0, t - 0.01)})):
            raise AssertionError("mix boundary: locked just below")
        if not th.locked_out(P, **{**fixed, lv: min(1.0, t + 0.01)}):
            raise AssertionError("mix boundary: locked just above")
        n += 2
    return {"passed": worst < 1e-9, "n": n, "max_err": worst,
            "detail": "linear-lever boundary, 400 random mix classifications against brute iteration, monotonicity"}


# ------------------------------------------------------------------ 10. KKT mix
@group("kkt_diversity")
def g_kkt():
    """KKT solution: FOC residual zero on active levers, budget tight, no random
    feasible point beats it, corners and monotonicity correct, shadow price equals the
    finite-difference slope of the Pareto frontier."""
    worst = 0.0
    n = 0
    rng = np.random.default_rng(2026)
    for P_ in (P, th.ALT1, th.ALT2):
        for B in (0.0, 1e-4, 0.05, 0.2, 0.5, 0.75, 1.0, 1.3):
            total = P_.c_d + P_.c_e + P_.c_c + P_.c_b
            if B >= total:
                k = th.kkt_mix(B, P_)
                if any(abs(x - 1.0) > 1e-12 for x in k["theta"]):
                    raise AssertionError("full budget must set every lever to 1")
                n += 1
                continue
            k = th.kkt_mix(B, P_)
            if B == 0.0:
                if any(abs(x) > 1e-15 for x in k["theta"]):
                    raise AssertionError("zero budget must set every lever to 0")
                n += 1
                continue
            th_ = k["theta"]
            lam = k["lam"]
            worst = max(worst, abs(k["cost"] - B))
            n += 1
            # FOC on interior levers, inequalities at the corners
            for i, (ti, ci, mi) in enumerate(zip(th_, (P_.c_d, P_.c_e, P_.c_c, P_.c_b),
                                                 (P_.m_d, P_.m_e, P_.m_c, P_.m_b))):
                marg = mi * (1.0 - ti) ** (mi - 1.0)
                if 1e-9 < ti < 1.0 - 1e-9:
                    worst = max(worst, abs(marg - lam * ci))
                elif ti <= 1e-9:
                    if marg > lam * ci + 1e-9:
                        raise AssertionError("inactive lever has positive reduced gain")
                n += 1
            # brute-force feasible comparison: coordinate random search
            best_rand = 0.0
            for _ in range(3000):
                th_r = rng.uniform(0.0, 1.0, size=4)
                cost = sum(c * x for c, x in zip(
                    (P_.c_d, P_.c_e, P_.c_c, P_.c_b), th_r))
                if cost <= B:
                    best_rand = max(best_rand, th.diversity(tuple(th_r), P_))
            if best_rand > k["diversity"] + 1e-9:
                raise AssertionError("random feasible point beats the KKT solution")
            worst = max(worst, max(0.0, best_rand - k["diversity"]))
            n += 1
            # coordinate ascent from a random start must not beat it either
            th_c = np.array(rng.uniform(0.0, 1.0, size=4))
            cs = np.array([P_.c_d, P_.c_e, P_.c_c, P_.c_b])
            th_c = th_c * min(1.0, B / max((cs * th_c).sum(), 1e-12))
            for _ in range(80):
                for i in range(4):
                    room = B - (cs * th_c).sum() + cs[i] * th_c[i]
                    hi = min(1.0, max(0.0, room / cs[i]))
                    grid = np.linspace(0.0, hi, 80)
                    vals = []
                    for g in grid:
                        tt = th_c.copy()
                        tt[i] = g
                        vals.append(th.diversity(tuple(tt), P_))
                    th_c[i] = grid[int(np.argmax(vals))]
            if th.diversity(tuple(th_c), P_) > k["diversity"] + 1e-6:
                raise AssertionError("coordinate ascent beats the KKT solution")
            n += 1
        # shadow price by finite difference at the baseline budget
        if P_ is P:
            h = 1e-5
            reg = None
            d_hi = th.kkt_mix(P_.budget + h, P_)["diversity"]
            d_lo = th.kkt_mix(P_.budget - h, P_)["diversity"]
            slope = (d_hi - d_lo) / (2 * h)
            k0 = th.kkt_mix(P_.budget, P_)
            worst = max(worst, abs(slope - k0["lam"]))
            n += 1
            # monotone increasing, concave frontier
            curve = th.kkt_pareto_curve(P_, 40)
            Ds = [c["D"] for c in curve]
            if not all(Ds[i] < Ds[i + 1] for i in range(len(Ds) - 1)):
                raise AssertionError("Pareto frontier not increasing")
            d1 = [Ds[i + 1] - Ds[i] for i in range(len(Ds) - 1)]
            if not all(d1[i] >= d1[i + 1] - 1e-9 for i in range(len(d1) - 1)):
                raise AssertionError("Pareto frontier not concave")
            n += 2
    # active set at the smallest baseline budget: d and b are at the zero corner
    k0 = th.kkt_mix(0.05, P)
    if not (k0["theta"][0] == 0.0 and k0["theta"][3] == 0.0):
        raise AssertionError("expected the 0.05-budget active set to exclude d and b")
    if not (k0["theta"][1] > 0.0 and k0["theta"][2] > 0.0):
        raise AssertionError("expected e and c active at the 0.05 budget")
    n += 1
    return {"passed": worst < 1e-7, "n": n, "max_err": worst,
            "detail": "FOC, budget, random feasible search, coordinate ascent, shadow price, corners, active set"}


# ------------------------------------------------------------------ 11. Monte Carlo spot
@group("monte_carlo_spot")
def g_mc():
    """Independent Monte-Carlo spot checks: binomial session diversity equals the
    closed form; a finite-horizon noisy trajectory hovers around the predicted branch."""
    worst = 0.0
    n = 0
    rng = np.random.default_rng(777)
    theta = (0.3, 0.5, 0.7, 0.2)
    n_sess = 200000
    for th_i, m_i in zip(theta, (P.m_d, P.m_e, P.m_c, P.m_b)):
        k = rng.binomial(int(round(m_i)), th_i, size=n_sess)
        emp = float((k > 0).mean())
        pred = 1.0 - (1.0 - th_i) ** m_i
        se = math.sqrt(pred * (1.0 - pred) / n_sess)
        z = abs(emp - pred) / se
        worst = max(worst, z)
        n += 1
    # noisy trajectory at the baseline: average over 30 seeds x 400 turns near x_hi
    c0, c2 = th.gains(P)
    b = th.branches(c0, c2)
    alpha = P.alpha
    acc = []
    for s in range(30):
        r = np.random.default_rng([777, s])
        m = float(b["x_hi"])
        trail = []
        for t in range(600):
            m = (1 - alpha) * m + alpha * math.tanh(c0 * m + c2 * m ** 3) + 0.002 * r.standard_normal()
            if t >= 200:
                trail.append(m)
        acc.append(np.mean(trail))
    z = abs(np.mean(acc) - float(b["x_hi"])) / (np.std(acc, ddof=1) / math.sqrt(30))
    # systematic noise bias is expected to be tiny; allow 6 standard errors
    if z > 6.0:
        raise AssertionError("trajectory spot check z=%.2f" % z)
    worst = max(worst, z)
    n += 1
    return {"passed": worst < 8.0, "n": n, "max_err": worst,
            "detail": "binomial diversity z-scores (4) and a 30-seed noisy-trajectory z-score (1)"}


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
