"""Independent numerical verifier of the closed forms of Study 11.

Every group re-derives its target from the definitions (outcome enumeration, Monte
Carlo, bisection, finite differences, grid / golden-section optimisation) instead of
reusing the algebra of theory.py, then compares against the closed form.

Usage: python3 src/verify_theory.py     (writes results/theory_verification.json)
"""

from __future__ import annotations

import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import theory as th   # noqa: E402

OUT = os.path.join(ROOT, "results", "theory_verification.json")


# ------------------------------------------------------------------ helpers
def bisect(fn, lo, hi, it=200):
    flo, fhi = fn(lo), fn(hi)
    if flo == 0:
        return lo
    if fhi == 0:
        return hi
    if flo * fhi > 0:
        raise ValueError("no sign change")
    for _ in range(it):
        mid = 0.5 * (lo + hi)
        fm = fn(mid)
        if fm == 0 or hi - lo < 1e-15:
            return mid
        if flo * fm < 0:
            hi, fhi = mid, fm
        else:
            lo, flo = mid, fm
    return 0.5 * (lo + hi)


def golden_min(fn, lo, hi, it=200):
    gr = (math.sqrt(5) - 1) / 2
    c = hi - gr * (hi - lo)
    d = lo + gr * (hi - lo)
    fc, fd = fn(c), fn(d)
    for _ in range(it):
        if fc < fd:
            hi, d, fd = d, c, fc
            c = hi - gr * (hi - lo)
            fc = fn(c)
        else:
            lo, c, fc = c, d, fd
            d = lo + gr * (hi - lo)
            fd = fn(d)
    return 0.5 * (lo + hi)


def outcome_expectation(x, lam, prec, P, q=None, b=0.0, audit=0.0, c_audit=0.0):
    """Cost rate from an explicit enumeration of the four outcome classes."""
    if q is None:
        q = lam * prec / (P.nu * P.pi)
    f = (1.0 - prec) * lam / (P.nu * (1.0 - P.pi))
    # per unit time: hazard-alert, hazard-clear, benign-alert, benign-clear
    r_ha = P.nu * P.pi * q
    r_hc = P.nu * P.pi * (1.0 - q)
    r_ba = P.nu * (1.0 - P.pi) * f
    v = x / (x + lam * P.T)
    # the human decision cost conditional on an alert, computed outcome by outcome
    # verify (prob x): pays c; succeeds with prob v (correct) else wrong
    #   wrong on hazard-alert -> D ; wrong on benign-alert -> F
    # stamp (prob 1-x): hazard-alert correct ; benign-alert -> F
    per_ha = x * (P.c + (1.0 - audit) * (1.0 - v) * P.D) + (1.0 - x) * 0.0
    per_ba = x * (P.c + (1.0 - audit) * (1.0 - v) * P.F) + (1.0 - x) * (1.0 - audit) * P.F
    # audit cost is paid on every alert (fraction a of alerts)
    audit_cost = (r_ha + r_ba) * audit * c_audit
    return r_hc * P.D + r_ha * per_ha + r_ba * per_ba + audit_cost


def analytic_partials(P, prec):
    """Analytic partials of lambda_c wrt p, F, c, D, T (for the comparative-statics group)."""
    S = prec * P.D + (1.0 - prec) * P.F
    C0 = P.c + prec * P.D
    A = (1.0 - prec) * P.F - P.c
    lamc = A / (C0 * P.T)
    d_p = (-P.F - P.D * lamc * P.T) / (C0 * P.T)     # d/dp
    d_F = (1.0 - prec) / (C0 * P.T)
    # exact: lam_c = A/(C0 T), C0 = c + pD, A = (1-p)F - c
    d_c = (-C0 - A) / (C0 ** 2 * P.T)
    d_D = -prec * lamc / C0
    d_T = -lamc / P.T
    return {"p": d_p, "F": d_F, "c": d_c, "D": d_D, "T": d_T}


# ------------------------------------------------------------------ groups
def g_roc_identities(P):
    rng = np.random.default_rng(11)
    errs = []
    n = 400_000
    for f in (0.05, 0.2, 0.6):
        q = th.roc_q(f, P)
        hz = rng.random(n) < P.pi
        U = rng.random(n)
        with np.errstate(divide="ignore"):
            logL = np.where(hz, -np.log(U) / P.alpha, -np.log(U))
        al = logL >= np.log(1.0 / f)
        emp_q = al[hz].mean()
        emp_f = al[~hz].mean()
        se_q = math.sqrt(q * (1 - q) / hz.sum())
        se_f = math.sqrt(f * (1 - f) / (~hz).sum())
        errs.append(abs(emp_q - q) / se_q)
        errs.append(abs(emp_f - f) / se_f)
        lam = th.alert_rate(f, P)
        errs.append(abs(P.nu * (emp_q * P.pi + emp_f * (1 - P.pi)) - lam) / max(lam, 1e-9))
        prec = th.precision(f, P)
        errs.append(abs(P.nu * P.pi * emp_q / (P.nu * (emp_q * P.pi + emp_f * (1 - P.pi))) - prec))
    grid = np.linspace(1e-4, 1 - 1e-4, 200)
    lams = [th.alert_rate(f, P) for f in grid]
    precs = [th.precision(f, P) for f in grid]
    ok_mono = all(b > a for a, b in zip(lams, lams[1:])) and all(b < a for a, b in zip(precs, precs[1:]))
    ok_lim = abs(th.precision(0.999999, P) - P.pi) < 1e-3 and th.precision(1e-9, P) > 0.999
    ok_edge = abs(th.alert_rate(1.0, P) - P.nu) < 1e-12 and th.alert_rate(1e-20, P) < 1e-3
    return {"n_checks": 16, "max_err": float(max(errs)),
            "pass": bool(max(errs) < 6.0 and ok_mono and ok_lim and ok_edge)}


def g_cost_enumeration(P):
    rng = np.random.default_rng(22)
    worst = 0.0
    n = 0
    for _ in range(12):
        prec = rng.uniform(0.05, 0.6)
        lam = rng.uniform(2.0, 120.0)
        x = rng.uniform(0.05, 0.95)
        b = rng.uniform(0.0, 0.3)
        a = rng.uniform(0.0, 0.3)
        q = lam * prec / (P.nu * P.pi)
        if q > 1.0:
            continue
        ref = outcome_expectation(x, lam, prec, P, q=q, audit=a, c_audit=2.0)
        got = th.cost_rate(x, lam, prec, P, q=q, audit=a, c_audit=2.0)
        worst = max(worst, abs(ref - got) / max(1.0, abs(ref)))
        n += 1
    # sign switch of C(1)-C(0) at lambda_c via bisection
    for prec in (0.08, 0.18, 0.3):
        lc = th.lam_crit(prec, P)
        fn = lambda lam: th.cost_rate(1.0, lam, prec, P) - th.cost_rate(0.0, lam, prec, P)
        root = bisect(fn, 1e-6, 400.0)
        worst = max(worst, abs(root - lc) / lc)
        n += 1
    # never verify when (1-p)F <= c
    p_hi = 1.0 - P.c / P.F + 0.01
    lam = 20.0
    lowest = min(th.cost_rate(x, lam, p_hi, P) for x in np.linspace(0, 1, 101))
    c0 = th.cost_rate(0.0, lam, p_hi, P)
    ok_never = lowest >= c0 - 1e-9 and th.lam_crit(p_hi, P) < 0
    return {"n_checks": n + 2, "max_err": float(worst), "pass": bool(worst < 1e-9 and ok_never)}


def g_concavity(P):
    worst = 0.0
    n = 0
    for prec, lam in ((0.1792, 34.72), (0.08, 20.0), (0.35, 5.0), (0.12, 60.0)):
        for x in (0.1, 0.3, 0.5, 0.8, 0.95):
            h = 1e-4
            f = lambda z: th.cost_rate(z, lam, prec, P)
            num = (f(x + h) - 2 * f(x) + f(x - h)) / h ** 2
            cl = th.second_derivative_cost(x, lam, prec, P)
            worst = max(worst, abs(num - cl) / max(1.0, abs(cl)))
            if not (cl < 0 and num < 0):
                return {"n_checks": n + 1, "max_err": float(worst), "pass": False}
            n += 1
    return {"n_checks": n, "max_err": float(worst), "pass": bool(worst < 1e-5)}


def g_tipping_point(P):
    worst = 0.0
    n = 0
    prec = 0.1792
    lc = th.lam_crit(prec, P)
    for lam in np.linspace(2.0, lc * 0.98, 12):
        fn = lambda x: th.delta_verify(x, lam, prec, P)
        root = bisect(fn, 0.0, 1.0)
        xt = th.x_tipping(lam, prec, P)
        worst = max(worst, abs(root - xt))
        # sign structure: negative below the tipping point, positive above
        if not (fn(max(root - 0.01, 0.0)) < 0 < fn(min(root + 0.01, 1.0))):
            return {"n_checks": n + 1, "max_err": float(worst), "pass": False}
        n += 1
    # at lambda_c the tipping point reaches one
    worst = max(worst, abs(th.x_tipping(lc, prec, P) - 1.0))
    # boundary: b >= b_max -> delta < 0 everywhere
    bm = th.b_max(prec, P)
    ok_b = all(th.delta_verify(x, 10.0, prec, P, b=bm + 0.01) < 0 for x in np.linspace(0, 1, 51))
    return {"n_checks": n + 2, "max_err": float(worst), "pass": bool(worst < 1e-10 and ok_b)}


def g_gate_value(P):
    worst = 0.0
    n = 0
    for prec in (0.1792, 0.08, 0.3):
        lc = th.lam_crit(prec, P)
        ls = th.lam_star(prec, P)
        arg = golden_min(lambda lam: -th.gate_value(lam, prec, P), 1e-6, lc * 0.999)
        worst = max(worst, abs(arg - ls) / ls)
        n += 1
        # closed-form peak value C0 u^2 / T
        C0 = P.c + prec * P.D
        u = math.sqrt(th.stakes(prec, P) / C0) - 1.0
        vstar = C0 * u * u / P.T
        worst = max(worst, abs(th.gate_value(ls, prec, P) - vstar) / vstar)
        n += 1
        # V'' by central differences vs -2 S T/(1+lam T)^3
        lam = 0.5 * lc
        h = 1e-3
        V = lambda z: th.gate_value(z, prec, P)
        num = (V(lam + h) - 2 * V(lam) + V(lam - h)) / h ** 2
        cl = -2.0 * th.stakes(prec, P) * P.T / (1.0 + lam * P.T) ** 3
        worst = max(worst, abs(num - cl) / abs(cl))
        n += 1
        if not (abs(th.gate_value(0.0, prec, P)) < 1e-12 and abs(th.gate_value(lc, prec, P)) < 1e-12):
            return {"n_checks": n, "max_err": float(worst), "pass": False}
    return {"n_checks": n, "max_err": float(worst), "pass": bool(worst < 2e-3)}


def g_comparative_statics(P):
    worst = 0.0
    n = 0
    prec = 0.1792
    base = analytic_partials(P, prec)
    h = {"p": 1e-6, "F": 1e-4, "c": 1e-5, "D": 1e-4, "T": 1e-7}
    for key in ("p", "F", "c", "D", "T"):
        if key == "p":
            fp = lambda z: th.lam_crit(z, P)
        else:
            fp = lambda z: th.lam_crit(prec, P.with_(**{key: z}))
        x0 = prec if key == "p" else getattr(P, key)
        num = (fp(x0 + h[key]) - fp(x0 - h[key])) / (2 * h[key])
        worst = max(worst, abs(num - base[key]) / max(1e-9, abs(base[key])))
        n += 1
    return {"n_checks": n, "max_err": float(worst), "pass": bool(worst < 1e-5)}


def g_bias(P):
    worst = 0.0
    n = 0
    prec = 0.1792
    lc0 = th.lam_crit(prec, P)
    bm = th.b_max(prec, P)
    for b in (0.0, 0.1, 0.25, 0.4):
        lcb = th.lam_crit_bias(prec, P, b)
        worst = max(worst, abs(lcb - lc0 * (1.0 - b / bm)) / lc0)
        fn = lambda lam: th.delta_verify(1.0, lam, prec, P, b=b)
        root = bisect(fn, 1e-6, 500.0)
        worst = max(worst, abs(root - lcb) / max(lcb, 1e-9))
        n += 2
    # b*(x) is a root of db/dt = 0 and the sign flips around it
    for x in (0.1, 0.5, 0.9):
        bs = th.bias_star(x, prec, P)
        val = th.bias_rate(x, bs, prec, P)
        worst = max(worst, abs(val))
        if not (th.bias_rate(x, bs - 0.01, prec, P) > 0 > th.bias_rate(x, bs + 0.01, prec, P)):
            return {"n_checks": n, "max_err": float(worst), "pass": False}
        n += 1
    ok_edges = abs(th.bias_star(0.0, prec, P) - 1.0) < 1e-12 and abs(th.bias_star(1.0, prec, P)) < 1e-12
    return {"n_checks": n + 1, "max_err": float(worst), "pass": bool(worst < 1e-10 and ok_edges)}


def g_fatigue(P):
    worst = 0.0
    n = 0
    for prec in (0.1792, 0.25):
        lc = th.lam_crit(prec, P)
        ls = th.lam_sustain(prec, P)
        root = bisect(lambda lam: th.attention_ceiling(lam, P) - th.x_tipping(lam, prec, P),
                      1e-6, lc * 0.999)
        worst = max(worst, abs(root - ls) / ls)
        n += 1
        if not (ls < lc):
            return {"n_checks": n, "max_err": float(worst), "pass": False}
        # cooldown rest fraction r*: ceiling(lam(1-r)) equals x_tip(lam)
        lam = 0.5 * (ls + lc)
        r = th.cooldown_rest(lam, prec, P)
        diff = th.attention_ceiling(lam * (1.0 - r), P) - th.x_tipping(lam, prec, P)
        worst = max(worst, abs(diff))
        n += 1
        # rotation staffing k*: lam/k equals lambda_sus
        lam2 = 1.5 * ls
        k = th.rotation_staff(lam2, prec, P)
        worst = max(worst, abs(lam2 / k - ls) / ls)
        n += 1
        # comparative statics of lambda_sus (alpha_f < 0, rho_f > 0) against an independent
        # transcription of lam_sus = rho_f lam_c/(rho_f + alpha_f lam_c)
        lc_ = lc
        den = P.rho_f + P.alpha_f * lc_
        d_alf = -P.rho_f * lc_ ** 2 / den ** 2
        d_rho = P.alpha_f * lc_ ** 2 / den ** 2
        h_a, h_r = 1e-5, 1e-5
        num_a = (th.lam_sustain(prec, P.with_(alpha_f=P.alpha_f + h_a))
                 - th.lam_sustain(prec, P.with_(alpha_f=P.alpha_f - h_a))) / (2 * h_a)
        num_r = (th.lam_sustain(prec, P.with_(rho_f=P.rho_f + h_r))
                 - th.lam_sustain(prec, P.with_(rho_f=P.rho_f - h_r))) / (2 * h_r)
        worst = max(worst, abs(num_a - d_alf) / max(abs(d_alf), 1e-12),
                    abs(num_r - d_rho) / max(abs(d_rho), 1e-12))
        n += 1
        if not (d_alf < 0 < d_rho and num_a < 0 < num_r):
            return {"n_checks": n, "max_err": float(worst), "pass": False}
    return {"n_checks": n, "max_err": float(worst), "pass": bool(worst < 1e-6)}


def g_escalation(P):
    worst = 0.0
    n = 0
    lam = 161.457
    prec = 0.058575
    p_low = 0.0171
    for sig in (0.1, 0.25, 0.4, 0.7):
        p_high = th.prec_after_tier(prec, sig, p_low)
        # explicit enumeration: confident auto-acted; escalated to the human
        lam_e = sig * lam
        v = 1.0 / (1.0 + lam_e * P.T)     # x = 1
        s_low = p_low * P.D + (1 - p_low) * P.F
        miss = P.nu * P.pi * (1 - th.q_from_lp(lam, prec, P)) * P.D
        auto = lam * (1 - sig) * (1 - p_high) * P.F
        esc = lam_e * (P.c + (1 - v) * s_low)
        ref = miss + auto + esc
        got = th.escalation_cost_rate(1.0, lam, prec, sig, p_low, P)
        worst = max(worst, abs(ref - got) / max(1.0, ref))
        n += 1
        # engagement boundary in lambda_e: J_sel(1) - J_sel(0) changes sign at lam_c(p_low)
        # scale the stream by s so that lambda_e = s sigma lambda; J_sel(1)-J_sel(0) = 0 at lam_c(p_low)
        lc_l = th.lam_crit(p_low, P)
        fn = lambda le: (lambda ss: th.escalation_cost_rate(1.0, ss, prec, sig, p_low, P)
                         - th.escalation_cost_rate(0.0, ss, prec, sig, p_low, P))(le / sig)
        root = bisect(fn, 1e-6, 4000.0)
        worst = max(worst, abs(root - lc_l) / lc_l)
        n += 1
    # FOC sigma* (tier precisions held fixed): compare with the grid argmin
    p_high = 0.30
    lam_s, p_low2 = 100.0, 0.05
    grid = np.linspace(1e-3, 1.0, 2001)

    def J(sig):
        p_h = th.prec_after_tier(prec, sig, p_low2) if False else p_high
        # cost holding the two tier precisions fixed (the proposition's assumption)
        s_low = p_low2 * P.D + (1 - p_low2) * P.F
        lam_e = sig * lam_s
        v = 1.0 / (1.0 + lam_e * P.T)
        miss = P.nu * P.pi * (1 - th.q_from_lp(lam_s, prec, P)) * P.D
        return miss + lam_s * (1 - sig) * (1 - p_h) * P.F + lam_e * (P.c + (1 - v) * s_low)
    vals = [J(s) for s in grid]
    arg = float(grid[int(np.argmin(vals))])
    cl = th.escalation_share_opt(lam_s, p_low2, p_high, P)
    worst = max(worst, abs(arg - cl) / max(cl, 1e-3))
    n += 1
    return {"n_checks": n, "max_err": float(worst), "pass": bool(worst < 1e-2)}


def g_budget_cap(P):
    worst = 0.0
    n = 0
    lam = 161.457
    prec = 0.058575
    for prec in (prec, 0.1792, 0.25):
        ls = th.lam_star(prec, P)
        lc = th.lam_crit(prec, P)
        arg = golden_min(lambda L: th.cap_cost_rate(lam, prec, P, L), 1e-4, lam * 0.99)
        worst = max(worst, abs(arg - ls) / ls)
        n += 1
        # convexity: central second difference > 0 and equals 2 S T/(1+LT)^3
        h = 1e-3
        L = 0.5 * ls
        f = lambda z: th.cap_cost_rate(lam, prec, P, z)
        num = (f(L + h) - 2 * f(L) + f(L - h)) / h ** 2
        cl = 2.0 * th.stakes(prec, P) * P.T / (1.0 + L * P.T) ** 3
        worst = max(worst, abs(num - cl) / cl)
        n += 1
        if not (ls < lc):
            return {"n_checks": n, "max_err": float(worst), "pass": False}
    # gain formula vs numeric difference
    gain_num = th.cost_rate(0.0, lam, prec, P) - th.cap_cost_rate(lam, prec, P, th.lam_star(prec, P))
    gain_cl = th.cap_gain_closed(prec, P)
    worst = max(worst, abs(gain_num - gain_cl) / max(1.0, gain_num))
    n += 1
    return {"n_checks": n, "max_err": float(worst), "pass": bool(worst < 1e-4)}


def g_blind_audit(P):
    worst = 0.0
    n = 0
    prec, lam = 0.1149, 64.4
    for a in (0.0, 0.1, 0.2, 0.35):
        # engaged threshold from an explicit verify-vs-stamp comparison at x=1
        f1 = lambda L: (th.cost_rate(1.0, L, prec, P, audit=a) - th.cost_rate(0.0, L, prec, P, audit=a))
        root = bisect(f1, 1e-6, 400.0)
        cl = th.lam_crit_audit(prec, P, a)
        worst = max(worst, abs(root - cl) / max(cl, 1.0))
        n += 1
    # monotone decreasing in a, and the boundary a_max where the window closes: lambda_c(a) <= 0
    lcs = [th.lam_crit_audit(prec, P, a) for a in np.linspace(0, 0.9, 10)]
    ok_mono = all(b < a for a, b in zip(lcs, lcs[1:]))
    a_max = 1.0 - P.c / ((1.0 - prec) * P.F)
    worst = max(worst, abs(th.lam_crit_audit(prec, P, a_max)))
    ok_amax = (abs(th.lam_crit_audit(prec, P, 0.5 * a_max)) > 0
               and all(th.lam_crit_audit(prec, P, a) <= 1e-9
                       for a in np.linspace(a_max, 0.99, 7)))
    n += 2
    # bang-bang optimum: grid comparison agrees with audit_optimal
    for ca in (10.0, 30.0, 150.0):
        vals = [th.audit_cost_rate(lam, prec, P, a, ca) for a in np.linspace(0, 1, 101)]
        a_best = float(np.linspace(0, 1, 101)[int(np.argmin(vals))])
        worst = max(worst, abs(a_best - th.audit_optimal(ca, prec, P)))
        n += 1
    # forced re-verification restart threshold: S v(a) = c + pD at a = x_tip
    xt = th.x_tipping(lam, prec, P)
    s = th.stakes(prec, P)
    res = s * th.v_quality(xt, lam, P) - (P.c + prec * P.D)
    worst = max(worst, abs(res))
    n += 1
    # end-to-end: collapsed cost at a=0 equals C(0)
    worst = max(worst, abs(th.audit_cost_rate(lam, prec, P, 0.0, 30.0)
                           - th.cost_rate(0.0, lam, prec, P)) / th.cost_rate(0.0, lam, prec, P))
    n += 1
    return {"n_checks": n, "max_err": float(worst),
            "pass": bool(worst < 1e-6 and ok_mono and ok_amax)}


def g_accounting(P):
    """Safety and accuracy formulas against explicit outcome enumeration."""
    worst = 0.0
    n = 0
    for prec, lam in ((0.1792, 34.72), (0.0813, 103.4), (0.33, 14.2)):
        q = th.q_from_lp(lam, prec, P)
        f = (1 - prec) * lam / (P.nu * (1 - P.pi))
        for x in (0.0, 0.5, 1.0):
            v = x / (x + lam * P.T)
            # enumerate: hazard (pi): q alerted, 1-q cleared. benign (1-pi): f alerted.
            nd = 4
            w = np.array([P.pi * q, P.pi * (1 - q), (1 - P.pi) * f, (1 - P.pi) * (1 - f)])
            # correct indicator probabilities: alerted hazard correct = (1-x)+xv ; cleared hazard 0
            # alerted benign correct = x v ; cleared benign 1
            acc = (w[0] * ((1 - x) + x * v) + w[1] * 0.0 + w[2] * (x * v) + w[3] * 1.0) / w.sum()
            saf = ((w[0] * ((1 - x) + x * v)) / (P.pi))       # share of hazards decided correctly
            worst = max(worst, abs(acc - th.accuracy(x, lam, prec, P)), abs(saf - th.safety(x, lam, prec, P)))
            n += 2
            nd = nd
    return {"n_checks": n, "max_err": float(worst), "pass": bool(worst < 1e-12)}


GROUPS = [
    ("roc_identities", g_roc_identities),
    ("cost_by_enumeration", g_cost_enumeration),
    ("concavity", g_concavity),
    ("tipping_point", g_tipping_point),
    ("gate_value_peak", g_gate_value),
    ("comparative_statics", g_comparative_statics),
    ("bias_threshold", g_bias),
    ("fatigue_sustain", g_fatigue),
    ("selective_escalation", g_escalation),
    ("budget_cap", g_budget_cap),
    ("blind_audit", g_blind_audit),
    ("accounting", g_accounting),
]


def main() -> int:
    t0 = time.time()
    P = th.BASE
    out = {"checks": {}, "n_groups": len(GROUPS)}
    all_pass = True
    for name, fn in GROUPS:
        t1 = time.time()
        res = fn(P)
        res["seconds"] = round(time.time() - t1, 3)
        out["checks"][name] = res
        all_pass = all_pass and bool(res["pass"])
        print(f"  {name:22s} n={res['n_checks']:3d} max_err={res['max_err']:.2e} "
              f"{'pass' if res['pass'] else 'FAIL'} ({res['seconds']}s)")
    out["all_pass"] = all_pass
    out["seconds"] = round(time.time() - t0, 2)
    with open(OUT, "w") as fh:
        json.dump(out, fh, indent=1)
    print(f"verify_theory: {'PASS' if all_pass else 'FAIL'} in {out['seconds']}s, "
          f"{sum(v['n_checks'] for v in out['checks'].values())} checks")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
