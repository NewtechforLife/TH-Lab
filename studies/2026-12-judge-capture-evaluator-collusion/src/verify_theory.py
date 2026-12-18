"""Independent verification of every closed form and proposition of Study 12.

Each group re-derives a claim by a route that does *not* call the closed form under test
(exact rational polynomial arithmetic, brute-force enumeration, dense grids, bisection,
Monte-Carlo).  All groups must pass; the JSON record in results/theory_verification.json
is consumed by src/build_tables.py and by src/check_numbers.py.

Usage: python3 src/verify_theory.py [--json]
Exit code 0 means every group passed.
"""

from __future__ import annotations

import itertools
import json
import math
import os
import sys
from fractions import Fraction
from typing import Dict, List, Tuple

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import theory as th                      # noqa: E402
import env_static as es                  # noqa: E402

OUT = os.path.join(ROOT, "results", "theory_verification.json")
P = th.BASE


# ------------------------------------------------------- exact polynomial arithmetic
def _poly_binom_majority(J: int) -> List[Fraction]:
    """B(J,p) as an exact polynomial in p (coefficients by ascending power)."""
    coef = [Fraction(0)] * (J + 1)
    m = J // 2 + 1
    for k in range(m, J + 1):
        c = math.comb(J, k)
        for j in range(0, J - k + 1):
            coef[k + j] += Fraction(c * math.comb(J - k, j) * (-1) ** j)
    return coef


def _poly_sub(a: List[Fraction], b: List[Fraction]) -> List[Fraction]:
    n = max(len(a), len(b))
    out = [Fraction(0)] * n
    for i in range(n):
        out[i] = (a[i] if i < len(a) else Fraction(0)) - (b[i] if i < len(b) else Fraction(0))
    return out


def _poly_mul(a: List[Fraction], b: List[Fraction]) -> List[Fraction]:
    out = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] += x * y
    return out


def _poly_equal(a: List[Fraction], b: List[Fraction]) -> bool:
    n = max(len(a), len(b))
    return all((a[i] if i < len(a) else 0) == (b[i] if i < len(b) else 0) for i in range(n))


def _poly_step_delta(m: int) -> List[Fraction]:
    """(2p-1) C(2m-1,m-1) [p(1-p)]^m as an exact polynomial."""
    x = [Fraction(0), Fraction(1), Fraction(-1)]          # p(1-p) = p - p^2
    poly = [Fraction(1)]
    for _ in range(m):
        poly = _poly_mul(poly, x)
    c = math.comb(2 * m - 1, m - 1)
    two_p_minus_one = [Fraction(-1), Fraction(2)]
    return _poly_mul([c * v for v in poly], two_p_minus_one)


def _poly_catalan_partial(M: int) -> List[Fraction]:
    x = [Fraction(0), Fraction(1), Fraction(-1)]
    poly = [Fraction(1)]
    out = [Fraction(0)]
    for m in range(1, M + 1):
        poly = _poly_mul(poly, x)
        c = Fraction(math.comb(2 * m, m), 2)
        term = [c * v for v in poly]
        n = max(len(out), len(term))
        out = out + [Fraction(0)] * (n - len(out))
        for i, v in enumerate(term):
            out[i] += v
    return out


# --------------------------------------------------------------------------- groups
def g_step_identity() -> Tuple[bool, Dict]:
    worst = []
    ok = True
    for m in range(1, 7):
        lhs = _poly_sub(_poly_binom_majority(2 * m + 1), _poly_binom_majority(2 * m - 1))
        rhs = _poly_step_delta(m)
        same = _poly_equal(lhs, rhs)
        ok = ok and same
        worst.append({"m": m, "exact_polynomial_identity": same})
    # and the numerical form at 200 random points
    rng = np.random.default_rng(11)
    md = 0.0
    for _ in range(200):
        p = float(rng.uniform(0.001, 0.999))
        m = int(rng.integers(1, 7))
        md = max(md, abs((th.binom_majority(2 * m + 1, p) - th.binom_majority(2 * m - 1, p))
                         - th.step_delta(m, p)))
    ok = ok and md < 1e-12
    return ok, {"cases": worst, "max_abs_dev_numeric": md}


def g_catalan_identity() -> Tuple[bool, Dict]:
    ok, rows = True, []
    for M in range(0, 7):
        J = 2 * M + 1
        lhs = _poly_sub([Fraction(0)] + _poly_binom_majority(J)[1:] if False else
                        _poly_binom_majority(J), _poly_binom_majority(J))
        # p - B_J  =  (1-2p) S_M
        p_poly = [Fraction(0), Fraction(1)]
        diff = _poly_sub(p_poly, _poly_binom_majority(J))
        one_minus_2p = [Fraction(1), Fraction(-2)]
        rhs = _poly_mul(one_minus_2p, _poly_catalan_partial(M))
        same = _poly_equal(diff, rhs)
        ok = ok and same
        rows.append({"M": M, "exact_identity": same})
    # limit: (1-2p) S_inf = p for p < 1/2, and the explicit arctan-free form
    md = 0.0
    for p in np.linspace(0.001, 0.499, 500):
        md = max(md, abs((1 - 2 * p) * th.catalan_limit(float(p)) - p))
    ok = ok and md < 1e-9
    return ok, {"cases": rows, "max_abs_dev_limit": md}


def _enum_panel_pass(J: int, p: float, rho: float) -> Fraction:
    """Panel pass probability by enumerating every vote vector under the mixture law.

    This is a different route from the tail formula: the law over the 2^J joint vote
    vectors is written out (a unanimous-accept block of mass rho*p, a unanimous-reject
    block of mass rho*(1-p), and an independent block of mass (1-rho)) and the accepting
    vectors are summed in exact rational arithmetic.  The first version of this group
    compared ``panel_pass`` with its own definition, which cannot fail (m-10).
    """
    Pq = Fraction(p).limit_denominator(10 ** 7)
    Q = 1 - Pq
    Rp = Fraction(rho).limit_denominator(10 ** 7)
    Rq = 1 - Rp
    m = J // 2 + 1
    total = Fraction(0)
    for v in itertools.product((0, 1), repeat=J):
        if sum(v) < m:
            continue
        prob = Fraction(0)
        if all(v):
            prob += Rp * Pq
        if not any(v):
            prob += Rp * Q
        ind = Fraction(1)
        for bit in v:
            ind *= Pq if bit else Q
        total += prob + Rq * ind
    return total


def g_panel_forms() -> Tuple[bool, Dict]:
    ok, md1, md2 = True, 0.0, 0.0
    for p in (0.05, 0.2, 0.3, 0.45, 0.5, 0.606, 0.8):
        for rho in (0.0, 0.15, 0.45, 0.75, 1.0):
            for J in (1, 3, 5, 7, 9):
                M = (J - 1) // 2
                a = th.panel_pass(J, float(p), rho)
                e = float(_enum_panel_pass(J, float(p), rho))
                c = p - (1 - rho) * (1 - 2 * p) * th.catalan_partial(M, float(p))
                md1 = max(md1, abs(a - e))
                md2 = max(md2, abs(a - c))
    ok = ok and md1 < 1e-9 and md2 < 1e-12
    return ok, {"max_dev_vs_joint_enumeration": md1, "max_dev_catalan_form": md2,
                "routes": "explicit 2^J joint law (exact fractions) and the Catalan form; "
                          "the tail formula itself is not one of the two comparison terms"}


def g_panel_monotone_and_floor() -> Tuple[bool, Dict]:
    """sign(B_{J+2}-B_J) = sign(2p-1); P_A >= rho p; P_A -> rho p."""
    ok, worst_sign, worst_floor = True, 0, 0.0
    for p in np.linspace(0.001, 0.999, 200):
        for J in (1, 3, 5, 9, 15, 31):
            d = th.binom_majority(J + 2, float(p)) - th.binom_majority(J, float(p))
            if abs(d) < 1e-10 or abs(2 * p - 1) < 1e-9:
                continue          # underflow zone / knife edge: no sign to compare
            s = 1 if d > 0 else -1
            want = 1 if 2 * p - 1 > 0 else -1
            if s != want:
                ok = False
                worst_sign += 1
    for p in np.linspace(0.02, 0.98, 40):
        for rho in (0.0, 0.2, 0.45, 0.8):
            for J in (1, 3, 5, 9, 15, 31, 101):
                gap = th.panel_pass(J, float(p), rho) - th.correlated_floor(float(p), rho)
                worst_floor = min(worst_floor, gap) if gap < 0 else worst_floor
                if gap < -1e-12:
                    ok = False
    # the limit is approached at rate (1-(1-2p)^2)^J, so it is only reached far from p = 1/2
    far = max(abs(th.panel_pass(8001, float(p), 0.45) - 0.45 * p)
              for p in (0.05, 0.2, 0.35))
    ok = ok and far < 1e-6
    return ok, {"sign_violations": worst_sign, "worst_floor_gap": worst_floor,
                "floor_limit_dev_J999": far}


def g_eff_judges() -> Tuple[bool, Dict]:
    """The effective count is a *variance* statement: Var(sum votes) = J p(1-p)(1+(J-1)rho).

    It is checked by Monte Carlo against the mixture panel, and the group also records the
    deviation of the panel ERROR from what the same number of independent judges would give,
    which is *not* a variance statement (reported, not asserted).
    """
    ok, rows = True, []
    rng = np.random.default_rng(99)
    md_var = 0.0
    for J in (3, 5, 9):
        for p in (0.2, 0.3):
            for rho in (0.2, 0.45, 0.7):
                v = es.draw_votes(rng, 400000, p, [J], rho, 0.0)
                var = float(v.sum(axis=1).var())
                want = J * p * (1 - p) * (1 + (J - 1) * rho)
                md_var = max(md_var, abs(var - want) / want)
                rows.append({"J": J, "p": p, "rho": rho, "var_mc": var, "var_exact": want})
    ok = ok and md_var < 0.01
    err_equiv = {"p=0.45": th.err_equivalent_judges(0.45, 5, 0.45),
                 "p=0.30": th.err_equivalent_judges(0.30, 5, 0.45),
                 "note": "error-equivalent odd judge count, not the variance-equivalent 1.79"}
    err_dev = []
    for p in (0.05, 0.2, 0.35):
        for rho in (0.2, 0.45, 0.7):
            for J in (5, 15, 31):
                je = th.eff_judges(J, rho)
                nj = max(1, int(round(je)) | 1)
                err_dev.append({"J": J, "rho": rho, "p": p, "J_eff": je,
                                "panel": th.panel_pass(J, p, rho),
                                "indep_nj": th.binom_majority(nj, p)})
    return ok, {"max_rel_var_dev": md_var, "variance_rows": rows[:6],
                "error_equivalent": err_equiv, "error_vs_eff_count": err_dev}


def g_block() -> Tuple[bool, Dict]:
    ok, rows = True, []
    d1 = max(abs(th.block_pass([J], p, rw, min(0.1, rw)) - th.panel_pass(J, p, rw))
             for J in (1, 3, 5, 9) for p in (0.05, 0.3, 0.5, 0.8) for rw in (0.0, 0.3, 0.9))
    ok = ok and d1 < 1e-12
    # marginal probability of a single judge must be exactly p, and the branch masses must
    # sum to one: both are checked by enumerating the same state space independently
    for sizes in ((2, 2, 1), (2, 1, 1, 1)):
        for p in (0.1, 0.37, 0.62):
            rw, rx = 0.55, 0.12
            h = (rw - rx) / (1 - rx)
            mass, f1 = 0.0, 0.0
            for states in itertools.product(range(3), repeat=len(sizes)):
                prob = 1.0 - rx
                for st in states:
                    prob *= (1 - h) if st == 0 else (h * p if st == 1 else h * (1 - p))
                mass += prob
                # family 1 judge: accept iff state 1, or independent draw with p
                f1 += prob * (1.0 if states[0] == 1 else (0.0 if states[0] == 2 else p))
            mass += rx
            f1 += rx * p
            rows.append({"sizes": list(sizes), "p": p, "mass": mass, "marginal": f1})
            ok = ok and abs(mass - 1.0) < 1e-12 and abs(f1 - p) < 1e-12
    mc = es.panel_pass_mc(4242, 400000, 0.37, [2, 2, 1], 0.55, 0.12)
    ok = ok and abs(mc - th.block_pass([2, 2, 1], 0.37, 0.55, 0.12)) < 4e-3
    # the design rule of Proposition 5 holds below the knife edge and reverses above it
    comps = ([5], [3, 2], [2, 2, 1], [2, 1, 1, 1])
    low = [th.block_pass(c, 0.30, P.rho, P.rho_x) for c in comps]
    high = [th.block_pass(c, th.p_star_panel(P), P.rho, P.rho_x) for c in comps]
    ok = ok and low[1] > low[2] > low[3]        # spreading helps below one half
    ok = ok and high[1] < high[0] < high[2] < high[3]  # and hurts above it
    return ok, {"equicorr_dev": d1, "marginals": rows, "mc": mc,
                "exact": th.block_pass([2, 2, 1], 0.37, 0.55, 0.12),
                "rule_p030": low, "rule_p606": high}


def g_a_star() -> Tuple[bool, Dict]:
    """Judge-level optimum: FOC, the three regimes, and the boundary cells."""
    ok, md, n_bad = True, 0.0, 0
    rng = np.random.default_rng(5)
    for _ in range(200):
        Pv = P.with_(V=float(rng.uniform(0.4, 2.0)), k=float(rng.uniform(0.02, 3.0)),
                     kappa=float(rng.uniform(0.5, 6.0)),
                     pmax=float(rng.uniform(0.4, 1.0)),
                     p0=float(rng.uniform(0.05, 0.35)))
        if Pv.p0 >= Pv.pmax:
            continue
        Pv.check()
        a = th.a_star(Pv)
        grid = np.linspace(0.0, 1.0, 4001)
        vals = [th.payoff(float(x), Pv) for x in grid]
        best = float(grid[int(np.argmax(vals))])
        d = abs(a - best)
        md = max(md, d)
        if d > 2e-3:
            n_bad += 1
        # if interior, the derivative must vanish
        if 0.0 < a < 1.0:
            h = 1e-6
            slope = (th.payoff(a + h, Pv) - th.payoff(a - h, Pv)) / (2 * h)
            ok = ok and abs(slope) < 1e-4
    # boundary cells of the three regimes (LESSONS L-77: test where the condition fails)
    thr = th.capture_threshold(P)
    ok = ok and th.a_star(P.with_(k=thr)) == 0.0
    ok = ok and th.a_star(P.with_(k=thr * 0.999)) > 0.0
    ok = ok and th.a_star(P.with_(k=thr * math.exp(-P.kappa) * 0.999)) == 1.0
    ok = ok and th.a_star(P.with_(k=thr * math.exp(-P.kappa) * 1.001)) < 1.0
    return ok and n_bad == 0, {"max_abs_dev_vs_grid": md, "cells": 200, "regime_mismatch": n_bad}


def _panel_premium(k: float, n: int = 4001) -> float:
    """Best panel payoff on the grid minus the payoff of no effort at all."""
    Pv = P.with_(k=k)
    xs = np.linspace(0.0, 1.0, n)
    best = max(th.payoff_panel(float(x), Pv) for x in xs)
    return best - th.payoff_panel(0.0, Pv)


def g_a_star_panel() -> Tuple[bool, Dict]:
    """Panel optimum: global grid maximum, number of local maxima, reversal cell."""
    _ = _panel_premium
    ok, rows = True, []
    for k in (0.05, 0.15, 0.35, 0.6, 1.0, 1.56, 1.65, 2.5):
        Pv = P.with_(k=k)
        Pv.check()
        a = th.a_star_panel(Pv)
        grid = np.linspace(0.0, 1.0, 20001)
        vals = np.array([th.payoff_panel(float(x), Pv) for x in grid])
        best = float(grid[int(np.argmax(vals))])
        d = abs(a - best)
        # local maxima on the grid
        loc = int(np.sum((vals[1:-1] > vals[:-2]) & (vals[1:-1] > vals[2:])))
        rows.append({"k": k, "a_star_panel": a, "grid_max": best, "dev": d,
                     "interior_local_maxima": loc, "a_star": th.a_star(Pv),
                     "lambda_at_pstar": th.panel_gain(th.p_star(Pv), P.J, P.rho)})
        ok = ok and d < 1e-2
    # Proposition 3 is conditional: where Lambda(p(a*)) > 1 the panel optimum is larger.
    for k in (0.15, 0.35, 0.6, 1.0, 1.45):
        Pv = P.with_(k=k)
        ok = ok and th.panel_gain(th.p_star(Pv), P.J, P.rho) > 1.0
        ok = ok and th.a_star_panel(Pv) >= th.a_star(Pv) - 1e-9
    # ... and where it is not, the inequality can reverse.  Locate the interval by
    # bisection on the premium of an interior optimum over the corner.
    lo, hi = 1.50, 1.65
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if _panel_premium(mid) > 0.0:
            lo = mid
        else:
            hi = mid
    k_flip = 0.5 * (lo + hi)
    Pk = P.with_(k=1.56)
    locs = th.panel_local_maxima(Pk, n=20001)
    ok = ok and 1.55 < k_flip < 1.65
    ok = ok and th.a_star_panel(Pk) == 0.0 < th.a_star(Pk)
    ok = ok and len(locs) == 2
    return ok, {"rows": rows, "k_flip": k_flip,
                "reversal": {"k": 1.56, "a_star": th.a_star(Pk),
                             "a_star_panel": th.a_star_panel(Pk),
                             "lambda_at_pstar": th.panel_gain(th.p_star(Pk), P.J, P.rho),
                             "local_maxima": locs,
                             "panel_start_price": th.panel_start_price(P),
                             "single_start_price": th.capture_threshold(P)}}


def g_panel_gain() -> Tuple[bool, Dict]:
    md = 0.0
    for p in np.linspace(0.01, 0.99, 99):
        for J in (3, 5, 9, 15):
            h = 1e-7
            fd = (th.panel_pass(J, float(p) + h, 0.45) - th.panel_pass(J, float(p) - h, 0.45)) / (2 * h)
            md = max(md, abs(fd - th.panel_gain(float(p), J, 0.45)))
    half = [th.panel_gain(0.5, J, 0.45) for J in (3, 5, 9, 15, 31)]
    ok = md < 1e-6 and all(x > 1.0 for x in half)
    # gain falls to rho at both ends
    ends = max(abs(th.panel_gain(0.0, 9, 0.45) - 0.45), abs(th.panel_gain(1.0, 9, 0.45) - 0.45))
    return ok and ends < 1e-12, {"max_fd_dev": md, "gain_at_half": half, "end_dev": ends}


def g_canary() -> Tuple[bool, Dict]:
    """Detection power against an independently summed binomial, plus n_required."""
    from fractions import Fraction as F
    ok, md = True, 0.0
    for n in (1, 2, 5, 10, 20, 40):
        for p in (0.05, 0.2, 0.35, 0.55, 0.9):
            for tau in (0.35, 0.4, 0.5):
                m = th.flag_count(n, tau)
                exact = sum(F(math.comb(n, k)) * F(p).limit_denominator(10 ** 6) ** k
                            * (1 - F(p).limit_denominator(10 ** 6)) ** (n - k)
                            for k in range(m, n + 1))
                md = max(md, abs(float(exact) - th.detection_power(n, p, tau)))
    ok = ok and md < 1e-9
    rows = []
    for p in (0.30, 0.45, 0.55, 0.70):
        n = th.n_required(p, 0.40, 0.90, P)
        if n > 0:
            rows.append({"p": p, "n_required": n, "power_at_n": th.detection_power(n, p, 0.40),
                         "false_alarm_at_n": th.false_alarm_power(n, 0.40, P)})
            ok = ok and th.detection_power(n, p, 0.40) >= 0.90
            ok = ok and th.false_alarm_power(n, 0.40, P) <= 0.05
            # the power saw-tooths with n (integer threshold), so n-1 need not be below 0.90
    # false alarm: not monotone in n (integer threshold) -- report, and check the declared
    # batch sizes hold the 5% budget
    fa = {n: th.false_alarm_power(n, P.tau_d, P) for n in (5, 10, 20, 40, 80, 163)}
    ok = ok and all(v <= 0.05 for n, v in fa.items() if n >= 10)
    ok = ok and th.false_alarm_power(5, P.tau_d, P) > 0.05
    return ok, {"max_abs_dev": md, "n_required": rows, "false_alarm": fa,
                "fa_worst_10_400": th.fa_worst(10, 400, P.tau_d, P)}


def g_ratchet() -> Tuple[bool, Dict]:
    """Steady-state leniency: iterate the recursion; fixed point with a canary audit."""
    ok, md = True, 0.0
    for eta in (0.0, 0.02, 0.05, 0.2):
        for nu in (0.05, 0.1, 0.4):
            for a in (0.05, 0.35, 0.9):
                b = 0.0
                for _ in range(20000):
                    b = (1 - nu) * b + eta * a
                md = max(md, abs(b - th.b_steady(a, eta, nu)))
    ok = ok and md < 1e-9
    rows = []
    dev_iter = 0.0
    for a in (0.05, 0.15, 0.25, 0.35, 0.5, 0.7):
        b = th.ratchet_fixed_point(a, P)
        # the fixed point of the update AS IMPLEMENTED: a flagged round applies the
        # multiplicative reset first, so the audited recursion is
        # b <- (1-nu)(1 - nu_c Phi(b)) b + eta a  (independent verification M-6)
        def step(x: float, a_: float = a) -> float:
            pw = th.detection_power(P.n_can, th.p_capture(a_, x, P), P.tau_d)
            return (1 - P.nu) * (1 - P.nu_c * pw) * x + P.eta * a_
        it = 0.0
        for _ in range(20000):
            it = step(it)
        dev_iter = max(dev_iter, abs(it - b))
        resid = abs(b - P.eta * a / (P.nu + P.nu_c * (1 - P.nu) * th.detection_power(
            P.n_can, th.p_capture(a, b, P), P.tau_d)))
        # exactly one crossing of b - eta a/(nu + nu_c (1-nu) power(b)) on [0, b_free]
        hi = P.eta * a / P.nu
        xs = np.linspace(0.0, hi + 1e-9, 4001)
        vals = [x - P.eta * a / (P.nu + P.nu_c * (1 - P.nu) * th.detection_power(
            P.n_can, th.p_capture(a, float(x), P), P.tau_d)) for x in xs]
        crossings = sum(1 for i in range(len(xs) - 1) if vals[i] * vals[i + 1] < 0)
        rows.append({"a": a, "b_fixed": b, "residual": resid, "crossings": crossings,
                     "fixed_point_iteration": it, "b_free": hi})
        ok = ok and resid < 1e-10 and crossings == 1
    # the dropped (1 - nu) factor gives a different root; record both so the difference is
    # visible in the stored evidence rather than only in the report
    a0 = 0.35
    lo, hi = 0.0, P.eta * a0 / P.nu
    for _ in range(300):
        mid = 0.5 * (lo + hi)
        lo_f = lo - P.eta * a0 / (P.nu + P.nu_c * th.detection_power(
            P.n_can, th.p_capture(a0, lo, P), P.tau_d))
        mid_f = mid - P.eta * a0 / (P.nu + P.nu_c * th.detection_power(
            P.n_can, th.p_capture(a0, mid, P), P.tau_d))
        if lo_f * mid_f <= 0:
            hi = mid
        else:
            lo = mid
    dropped = [{"a": a0, "b_without_the_factor": 0.5 * (lo + hi),
                "b_implemented": th.ratchet_fixed_point(a0, P)}]
    ok = ok and dev_iter < 1e-9
    return ok, {"max_abs_dev_iteration": md, "fixed_points": rows,
                "max_dev_fixed_point_iteration": dev_iter,
                "dropped_factor_comparison": dropped}


def g_a_star_ratchet() -> Tuple[bool, Dict]:
    ok, md = True, 0.0
    for eta in (0.0, 0.05, 0.2):
        Pv = P.with_(eta=eta)
        a = th.a_star_ratchet(Pv)
        grid = np.linspace(0.0, 1.0, 20001)
        vals = [th.payoff(float(x), Pv, b=th.b_steady(float(x), eta, Pv.nu)) for x in grid]
        best = float(grid[int(np.argmax(vals))])
        md = max(md, abs(a - best))
        ok = ok and abs(a - best) < 2e-3
    # the ratchet lowers the optimal effort but raises the steady-state pass rate
    ok = ok and th.a_star_ratchet(P) < th.a_star(P)
    ok = ok and th.p_capture(th.ratchet_level(th.a_star_ratchet(P), P), 0.0, P) > th.p_star(P)
    ok = ok and th.underestimation_gap(th.a_star(P), P.with_(eta=0.0)) == 0.0
    ok = ok and th.underestimation_gap(th.a_star(P), P) > 0.0
    return ok, {"max_abs_dev_vs_grid": md,
                "a_star_ratchet": th.a_star_ratchet(P), "a_star": th.a_star(P),
                "p_ss_star": th.p_capture(th.ratchet_level(th.a_star_ratchet(P), P), 0.0, P),
                "p_star": th.p_star(P)}


def g_audit_share() -> Tuple[bool, Dict]:
    ok, rows = True, []
    for p in (0.30, 0.45, 0.6, 0.8):
        x = th.audit_share_optimal(th.panel_pass(P.J, p, P.rho), P)
        gain = P.H * (th.panel_pass(P.J, p, P.rho) - P.p_aud)
        xs = np.linspace(0.0, 0.99, 991)
        obj = [P.cX * v / (1 - v) + P.H * th.audit_pass(th.panel_pass(P.J, p, P.rho), float(v), P)
               for v in xs]
        best = float(xs[int(np.argmin(obj))])
        rows.append({"p": p, "share_opt": x, "grid_opt": best, "gain": gain,
                     "interior": gain > P.cX})
        ok = ok and abs(x - best) < 2e-3
    # the corner branch: below the cost threshold the audit is not worth buying at all
    small = P.with_(cX=10.0)
    ok = ok and th.audit_share_optimal(0.6, small) == 0.0
    return ok, {"rows": rows}


def g_rotation_corner() -> Tuple[bool, Dict]:
    """Rotation is linear in the share, so its optimum is a corner: report which one."""
    rows, ok = [], True
    for p in (0.30, 0.45, 0.606, 0.72):
        pa0 = th.defense_objective("rotation", P, p=p, share_rot=0.0)[1]
        pa1 = th.defense_objective("rotation", P, p=p, share_rot=1.0)[1]
        slope = (pa1 - pa0)
        rows.append({"p": p, "pass_at_0": pa0, "pass_at_1": pa1, "slope": slope})
    return ok, {"rows": rows}


def g_defenses_and_pareto() -> Tuple[bool, Dict]:
    ok, rows = True, []
    for p in (0.30, 0.606):
        cfgs = th.defense_configs(P, p=p)
        keep = th.pareto_set(cfgs)
        for i, c in enumerate(cfgs):
            dominated = i not in keep
            has_dom = any(j != i and cfgs[j]["cost_only"] <= c["cost_only"] + 1e-15
                          and cfgs[j]["pass_bad"] <= c["pass_bad"] + 1e-15
                          and (cfgs[j]["cost_only"] < c["cost_only"] - 1e-15
                               or cfgs[j]["pass_bad"] < c["pass_bad"] - 1e-15)
                          for j in range(len(cfgs)))
            if dominated != has_dom:
                ok = False
        rows.append({"p": p, "n": len(cfgs), "pareto": [cfgs[i]["kind"] +
                                                        str(cfgs[i]["kw"]) for i in keep]})
    # monotonicity of every defense in its own intensity
    for x in np.linspace(0.0, 1.0, 21):
        if th.defense_objective("rotation", P, p=0.5, share_rot=float(x))[1] > \
                th.defense_objective("rotation", P, p=0.5, share_rot=0.0)[1] + 1e-12:
            ok = False
    return ok, {"rows": rows}


def g_capture_budget() -> Tuple[bool, Dict]:
    ok = abs(th.p_capture(th.a_crit(P), 0.0, P) - 0.5) < 1e-12
    ok = ok and th.capture_budget(P) == 0.5 - P.p0
    # a judge that cannot be captured past one half has a_crit = 1
    Pw = P.with_(pmax=0.45)
    ok = ok and th.a_crit(Pw) == 1.0
    # the panel objective crosses one half at a lower effort than the single judge
    a_flip = th.a_crit(P)
    ok = ok and a_flip < th.a_star_panel(P)
    return ok, {"a_crit": th.a_crit(P), "a_star_panel": th.a_star_panel(P),
                "budget": th.capture_budget(P)}


def g_domain_guards() -> Tuple[bool, Dict]:
    """Params.check() must reject out-of-domain combinations (LESSONS L-76)."""
    bad = []
    for kw in ({"rho_x": 0.9}, {"J": 4}, {"pmax": 1.2}, {"tau_d": 0.1},
               {"p_aud": 0.5}, {"nu": 0.0}, {"gamma": 1.0}, {"leak_blind": 1.5}):
        try:
            P.with_(**kw).check()
            bad.append(kw)
        except AssertionError:
            pass
    return not bad, {"accepted_but_rejected_expected": bad}


GROUPS = [
    ("step_identity", g_step_identity),
    ("catalan_identity", g_catalan_identity),
    ("panel_forms", g_panel_forms),
    ("panel_monotone_floor", g_panel_monotone_and_floor),
    ("eff_judges", g_eff_judges),
    ("block", g_block),
    ("a_star", g_a_star),
    ("a_star_panel", g_a_star_panel),
    ("panel_gain", g_panel_gain),
    ("canary", g_canary),
    ("ratchet", g_ratchet),
    ("a_star_ratchet", g_a_star_ratchet),
    ("audit_share", g_audit_share),
    ("rotation_corner", g_rotation_corner),
    ("defenses_pareto", g_defenses_and_pareto),
    ("capture_budget", g_capture_budget),
    ("domain_guards", g_domain_guards),
]


def main() -> int:
    report: Dict[str, Dict] = {}
    n_fail = 0
    for name, fn in GROUPS:
        try:
            ok, detail = fn()
        except Exception as exc:                                   # noqa: BLE001
            ok, detail = False, {"exception": repr(exc)}
        report[name] = {"pass": bool(ok), "detail": detail}
        n_fail += 0 if ok else 1
        print("%-22s %s" % (name, "PASS" if ok else "FAIL"))
    report["_summary"] = {"n_groups": len(GROUPS), "n_fail": n_fail,
                          "verdict": "PASS" if n_fail == 0 else "FAIL",
                          "checked": "2026-12-18"}
    with open(OUT, "w") as fh:
        json.dump(report, fh, indent=1, sort_keys=True, default=str)
    if "--json" in sys.argv:
        print(json.dumps(report["_summary"], indent=1))
    print("verify_theory:", report["_summary"]["verdict"])
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
