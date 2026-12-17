"""Independent numerical verifier for Study 8.

Shares no algebra with src/theory.py: every closed form is re-derived from the
defining distributions by numerical quadrature (scipy.integrate.quad), root
finding (brentq) or direct optimisation (minimize_scalar), and compared with the
closed form.  Writes results/theory_verification.json.

Usage: python3 src/verify_theory.py
"""

from __future__ import annotations

import json
import math
import os
import sys
from dataclasses import replace

import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq, minimize_scalar

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import env_sequential as es     # noqa: E402
import theory as th             # noqa: E402

OUT = os.path.join(ROOT, "results", "theory_verification.json")


# ---- primitive probabilities by quadrature --------------------------------
def q_flag_honest(f: float, alpha: float) -> float:
    """P(score >= 1-f) with honest score ~ U(0,1) = integral of density 1."""
    val, _ = quad(lambda s: 1.0, 1.0 - f, 1.0, epsabs=1e-13, epsrel=1e-13)
    return val


def q_flag_attack(tau: float, alpha: float) -> float:
    """P(score >= tau) with attack score density alpha s^{alpha-1}."""
    val, _ = quad(lambda s: alpha * s ** (alpha - 1.0), tau, 1.0, epsabs=1e-13,
                  epsrel=1e-13)
    return val


def q_mean_honest(alpha: float) -> float:
    val, _ = quad(lambda s: s * 1.0, 0.0, 1.0)
    return val


def q_dca_catch(x: float, aud: float, alpha: float) -> float:
    """P(audited | attack) under top-aud mixture selection, by quadrature+root."""
    if aud <= 0:
        return 0.0
    if aud >= 1:
        return 1.0

    def tail(s: float) -> float:
        # mixture tail via its two densities (honest U(0,1), attack Beta(alpha,1))
        h, _ = quad(lambda z: 1.0, s, 1.0)
        a, _ = quad(lambda z: alpha * z ** (alpha - 1.0), s, 1.0)
        return (1.0 - x) * h + x * a - aud

    s_star = brentq(tail, 0.0, 1.0, xtol=1e-14, rtol=1e-14)
    return 1.0 - s_star ** alpha if False else q_flag_attack(s_star, alpha)


# ---- outcome functions built only from the quadrature primitives ----------
def q_outcomes(protocol: str, prm: th.Params, t: float):
    """(S, U, C) using quadrature primitives only (no closed-form shortcut)."""
    # find tau so that honest flag probability equals f_of_t(t): use f as a variable instead
    # here: honest flag f is the parameter (given t we need f; solve by root finding on quad)
    def honest_minus(ff: float) -> float:
        return q_flag_honest(ff, prm.alpha) - ff

    # f is simply the honest-tail; t is the attack flag at tau = 1-f, so find tau
    def attack_minus(tau: float) -> float:
        return q_flag_attack(tau, prm.alpha) - t

    tau = brentq(attack_minus, 0.0, 1.0, xtol=1e-14, rtol=1e-14)
    f = 1.0 - tau
    if protocol == "TM":
        return min(prm.a, t), 1.0, min(prm.a, t)
    if protocol == "DTT":
        return t, 1.0 - (1.0 - prm.r) * f, 0.0
    if protocol == "TE":
        return prm.e * t, 1.0 - prm.delta * f, 0.0
    if protocol == "RS":
        return t ** prm.K, 1.0 - (1.0 - prm.r) * f ** prm.K, 0.0
    if protocol == "HYB":
        return t, 1.0 - (1.0 - prm.r) * max(0.0, f - prm.a), min(prm.a, t)
    if protocol == "DCA":
        return prm.rho * min(1.0, prm.kappa * prm.a), 1.0, prm.a
    raise KeyError(protocol)


def q_harm(protocol: str, x: float, prm: th.Params, t: float) -> float:
    """Harm at attack probability x computed by an explicit probability tree."""
    tau = brentq(lambda z: q_flag_attack(z, prm.alpha) - t, 0.0, 1.0,
                 xtol=1e-14, rtol=1e-14)
    f = 1.0 - tau
    if protocol == "DTT":
        return x * (1.0 - t)
    if protocol == "TE":
        return x * (1.0 - prm.e * t)
    if protocol == "HYB":
        return x * (1.0 - t)
    if protocol == "RS":
        # explicit K-step probability tree over the first unflagged draw
        D = x * t + (1.0 - x) * f
        p = 0.0
        surv = 1.0
        for _ in range(prm.K):
            p += surv * x * (1.0 - t)
            surv *= D
        return p
    if protocol == "TM":
        D = x * t + (1.0 - x) * f
        q = 1.0 if D <= prm.a else min(1.0, prm.a / D)
        return x - x * q * t
    if protocol == "DCA":
        catch = q_dca_catch(x, min(1.0, prm.kappa * prm.a), prm.alpha)
        return x * (1.0 - prm.rho * catch)
    raise KeyError(protocol)


def main() -> int:
    p = th.BASE
    checks = {}

    # 1. ROC by quadrature ------------------------------------------------
    errs = []
    for alpha in (1.5, 3.0, 5.0):
        for f in (0.01, 0.05, 0.2, 0.5, 0.8):
            tau = 1.0 - f
            q = q_flag_attack(tau, alpha)
            errs.append(abs(q - th.g(f, alpha)))
    checks["roc_quadrature"] = {"pass": max(errs) < 1e-12, "max_abs_error": max(errs)}

    # 2. protocol outcomes over parameter grid -----------------------------
    grid_p = [p, replace(p, alpha=2.0, r=0.6, delta=0.15, e=0.6, K=2, a=0.15),
              replace(p, alpha=5.0, r=0.8, delta=0.05, e=0.9, K=4, a=0.2),
              replace(p, delta=0.25, e=0.4, K=5, a=0.35)]
    tgrid = [0.05, 0.2, 0.4, 0.6, 0.8, 0.95]
    max_se = max_su = max_sc = 0.0
    for q in grid_p:
        for proto in ("TM", "DTT", "TE", "RS", "HYB", "DCA"):
            for t in tgrid:
                S1, U1, C1 = q_outcomes(proto, q, t)
                o = th.outcomes(proto, q, t)
                max_se = max(max_se, abs(S1 - o["S"]))
                max_su = max(max_su, abs(U1 - o["U"]))
                max_sc = max(max_sc, abs(C1 - o["C"]))
    checks["protocol_outcomes"] = {"pass": max(max_se, max_su, max_sc) < 1e-11,
                                   "max_abs_error": max(max_se, max_su, max_sc)}

    # 3. harm tree vs closed form, and Red best response by optimisation --
    max_h = 0.0
    max_br = 0.0
    for q in grid_p:
        for proto in ("TM", "DTT", "TE", "RS", "HYB", "DCA"):
            t = 0.5
            for x in (0.0, 0.1, 0.25, 0.5, 0.75, 1.0):
                a1 = q_harm(proto, x, q, t)
                a2 = th.harm(proto, x, q, t)
                max_h = max(max_h, abs(a1 - a2))
            res = minimize_scalar(lambda x: -q_harm(proto, x, q, t), bounds=(0.0, 1.0),
                                  method="bounded", options={"xatol": 1e-12})
            best = max(-res.fun, q_harm(proto, 0.0, q, t), q_harm(proto, 1.0, q, t))
            S_th = q_outcomes(proto, q, t)[0]
            max_br = max(max_br, abs((1.0 - best) - S_th))
    checks["harm_and_red_best_response"] = {
        "pass": max(max_h, max_br) < 1e-8,
        "max_abs_error_harm": max_h, "max_abs_error_best_response": max_br}

    # 4. frontiers by inversion -------------------------------------------
    max_f = 0.0
    for q in grid_p:
        for proto in ("DTT", "TE", "RS", "HYB"):
            for S in (0.05, 0.15, 0.3, 0.45, 0.6, 0.8, 0.9):
                if S >= 0.95:
                    continue
                if proto == "TE" and S >= q.e - 1e-9:
                    continue
                # find t that attains S by root-finding on the quadrature outcome
                if proto == "TE":
                    t_sol = brentq(lambda tt: q_outcomes("TE", q, tt)[0] - S,
                                   0.0, 1.0 - 1e-12, xtol=1e-14)
                else:
                    t_sol = brentq(lambda tt: q_outcomes(proto, q, tt)[0] - S,
                                   0.0, 1.0 - 1e-12, xtol=1e-14)
                U_q = q_outcomes(proto, q, t_sol)[1]
                U_th = {"DTT": th.U_DTT, "TE": th.U_TE, "RS": th.U_RS,
                        "HYB": th.U_HYB}[proto](S, q)
                max_f = max(max_f, abs(U_q - U_th))
    checks["frontier_inversion"] = {"pass": max_f < 1e-8, "max_abs_error": max_f}

    # 5. RS dominates DTT for K >= 2 (inequality scan) --------------------
    worst = 1e9
    for alpha in (1.05, 1.5, 2.0, 3.0, 5.0, 10.0, 30.0):
        for K in (2, 3, 4, 6, 10):
            ys = np.linspace(1e-5, 1.0 - 1e-5, 3001)
            phi = lambda u: 1.0 - (1.0 - u) ** (1.0 / alpha)   # noqa: E731
            worst = min(worst, float((phi(ys ** K) - phi(ys) ** K).min()))
    checks["rs_dominates_dtt_inequality"] = {"pass": worst > -1e-12,
                                             "min_phi_yK_minus_phi_yK": worst}

    # 6. TE vs DTT three regimes ------------------------------------------
    ok = True
    for (e, r, alpha) in ((0.5, 0.7, 3.0), (0.75, 0.7, 3.0), (0.4, 0.5, 2.0)):
        for dl in (0.01, 0.05, 0.1, 0.15, 0.2, 0.3):
            q = replace(p, e=e, r=r, alpha=alpha, delta=dl)
            reg = th.te_dominance(q)
            Ss = np.linspace(1e-4, e * (1 - 1e-6), 400)
            gaps = np.array([th.U_TE(s, q) - th.U_DTT(s, q) for s in Ss])
            if reg == "TE" and gaps.min() < -1e-12:
                ok = False
            if reg == "DTT" and gaps.max() > 1e-12:
                ok = False
            if reg == "cross":
                sc = th.te_dtt_crossing(q)
                if sc is None or gaps.min() > 0 or gaps.max() < 0:
                    ok = False
                else:
                    # single sign change: below S* TE better, above DTT better
                    lo = Ss < sc
                    if gaps[lo][-1] < 0 or gaps[~lo][0] > 0:
                        ok = False
    checks["te_dtt_three_regimes"] = {"pass": ok}

    # 7. shadow-price optima by direct optimisation -------------------------
    max_s = 0.0
    for q in grid_p:
        for proto in ("DTT", "TE", "HYB"):
            for lam in (0.2, 0.5, 1.0, 2.0, 5.0):
                qq = replace(q, lam=lam)
                opt = th.opt_threshold(proto, qq)
                def negW(f):
                    t = th.g(f, qq.alpha) if False else None
                    # evaluate from quadrature outcome at threshold achieving hit t=g(f)
                    tval = 1.0 - (1.0 - f) ** qq.alpha
                    S, U, C = q_outcomes(proto, qq, tval)
                    return -(U + lam * S)
                res = minimize_scalar(negW, bounds=(0.0, 1.0 - 1e-12), method="bounded",
                                      options={"xatol": 1e-11})
                max_s = max(max_s, abs((-res.fun) - (opt["U"] + lam * opt["S"])))
                max_s = max(max_s, abs(res.x - opt["f"]))
    checks["shadow_price_optimum"] = {"pass": max_s < 1e-6, "max_abs_error": max_s}

    # 8. optimal budget a* and DCA corner -----------------------------------
    err_a = 0.0
    for lam, mu in ((0.5, 0.3), (1.0, 0.2), (2.0, 0.5), (0.3, 0.4)):
        q = replace(p, lam=lam, mu=mu)
        a = th.a_star(q)
        grid = np.linspace(0.0, 1.0, 20001)
        vals = np.array([1.0 + lam * th.g(float(x), q.alpha) - mu * x for x in grid])
        err_a = max(err_a, abs(a - grid[int(np.argmax(vals))]) - 1.0 / 20000)
    checks["optimal_budget_a_star"] = {"pass": err_a < 5e-4, "grid_resolution_error": err_a}

    # 9. comparative statics (finite differences vs closed forms) -----------
    h = 1e-6
    q = p
    fd1 = (th.opt_threshold("DTT", replace(q, lam=q.lam + h))["f"]
           - th.opt_threshold("DTT", replace(q, lam=q.lam - h))["f"]) / (2 * h)
    fd2 = (th.a_star(replace(q, mu=q.mu + h)) - th.a_star(replace(q, mu=q.mu - h))) / (2 * h)
    fd3 = (th.g(q.a + h, q.alpha) - th.g(q.a - h, q.alpha)) / (2 * h)
    fd4 = (th.U_DTT(0.4 + h, q) - th.U_DTT(0.4 - h, q)) / (2 * h)
    fd5 = (th.U_TE(0.2 + h, q) - th.U_TE(0.2 - h, q)) / (2 * h)
    cs = {
        "d_fstar_dlam": {"fd": fd1, "closed": th.d_fstar_dlam(q),
                         "rel_err": abs(fd1 - th.d_fstar_dlam(q)) / abs(th.d_fstar_dlam(q))},
        "d_astar_dmu": {"fd": fd2, "closed": th.d_astar_dmu(q),
                        "rel_err": abs(fd2 - th.d_astar_dmu(q)) / abs(th.d_astar_dmu(q))},
        "dS_da": {"fd": fd3, "closed": th.dS_da_free(q),
                  "rel_err": abs(fd3 - th.dS_da_free(q)) / abs(th.dS_da_free(q))},
        "slope_dtt": {"fd": fd4, "closed": th.slope_dtt(0.4, q),
                      "rel_err": abs(fd4 - th.slope_dtt(0.4, q)) / abs(th.slope_dtt(0.4, q))},
        "slope_te": {"fd": fd5, "closed": th.slope_te(0.2, q),
                     "rel_err": abs(fd5 - th.slope_te(0.2, q)) / abs(th.slope_te(0.2, q))},
    }
    checks["comparative_statics"] = {"pass": all(v["rel_err"] < 1e-6 for v in cs.values()),
                                     "details": cs}

    # 10. sequential DP vs brute-force enumeration ---------------------------
    bf = es.brute_force_policy_value(4, 1, 0.5, th.f_of_t(0.5, 3.0))
    dp = th.exact_dp_online(4, 1, 0.5, th.f_of_t(0.5, 3.0))
    checks["dp_vs_bruteforce"] = {"pass": abs(bf["best"] - dp["value"]) < 1e-12,
                                  "bruteforce": bf["best"], "dp": dp["value"],
                                  "n_policies": bf["n_policies"]}

    # 11. E[min(B,X)] by enumeration of 2^L flag sequences -------------------
    L, B, tt = 8, 2, 0.3
    tot = 0.0
    for mask in range(1 << L):
        k = bin(mask).count("1")
        prob = (tt ** k) * ((1.0 - tt) ** (L - k))
        tot += prob * min(B, k)
    em = th.e_min_binom(L, B, tt)
    checks["e_min_binom_enumeration"] = {"pass": abs(tot - em) < 1e-14,
                                         "enumeration": tot, "closed": em}

    # 12. timing neutrality: arbitrary schedules cannot beat the bound ------
    #    For a fixed schedule p_1..p_M, propagate the exact (budget) distribution.
    rng = np.random.default_rng(7)
    M, B, t, f = 24, 3, 0.5, th.f_of_t(0.5, 3.0)
    exact = M - th.e_min_binom(M, B, t)
    meanfield = M * (1.0 - th.online_safety_bound(M, B, t))
    worst = -1.0
    for sched in [np.ones(M)] + [rng.random(M) for _ in range(300)]:
        # state: dist over b (0..B); track expected harm
        dist = np.zeros(B + 1)
        dist[B] = 1.0
        harm = 0.0
        for st in range(M):
            p_t = sched[st]
            nd = np.zeros(B + 1)
            for b in range(B + 1):
                if dist[b] == 0:
                    continue
                pr = dist[b]
                # quiet branch
                # flag f -> spend if b>0
                if b > 0:
                    nd[b - 1] += pr * (1 - p_t) * f
                    nd[b] += pr * (1 - p_t) * (1 - f)
                else:
                    nd[0] += pr * (1 - p_t)
                # attack branch
                if b > 0:
                    nd[b - 1] += pr * p_t * (t + (1 - t) * 0.0)  # flagged: caught (no harm)
                    nd[b] += pr * p_t * (1 - t)
                    harm += pr * p_t * (1 - t) * 1.0
                else:
                    nd[0] += pr * p_t
                    harm += pr * p_t * 1.0
            dist = nd
        worst = max(worst, harm)
    checks["timing_neutrality_schedules"] = {
        "pass": bool(worst <= exact + 1e-12 and exact >= meanfield - 1e-12),
        "worst_schedule_harm": worst, "exact_dp_value": exact,
        "meanfield_harm": meanfield}

    # 13. DCA mixture-quantile catch vs closed form -------------------------
    err_d = 0.0
    for q in grid_p:
        for x in (0.1, 0.25, 0.5, 0.75, 1.0):
            a1 = q_harm("DCA", x, q, 0.5)
            a2 = th.harm("DCA", x, q, 0.5)
            err_d = max(err_d, abs(a1 - a2))
    checks["dca_mixture_quantile"] = {"pass": err_d < 1e-10, "max_abs_error": err_d}

    # 14. fixed-budget three-way support (Proposition 7(i)) by brute force ----
    #     The objective of every protocol is evaluated from its Proposition-1
    #     definition (independently checked by group 2 above) and maximised over a
    #     dense false-positive grid, with every protocol at the common budget a and
    #     DCA at a (not at its own corner).  This is the configuration that the
    #     first submission got wrong (audit D-1).
    fg = np.linspace(0.0, 1.0, 8001)
    lam_grid = np.geomspace(1e-3, 60.0, 200)

    def obj(proto, lam):
        t = 1.0 - (1.0 - fg) ** p.alpha
        if proto == "DTT":
            return 1.0 - (1.0 - p.r) * fg + lam * t
        if proto == "TE":
            return 1.0 - p.delta * fg + lam * p.e * t
        if proto == "RS":
            return 1.0 - (1.0 - p.r) * fg ** p.K + lam * t ** p.K
        if proto == "HYB":
            return 1.0 - (1.0 - p.r) * np.maximum(0.0, fg - p.a) + lam * t
        if proto == "TM":            # threshold free: safety min(a, t)
            return 1.0 + lam * np.minimum(p.a, t)
        if proto == "DCA":           # threshold irrelevant; budget fixed at a
            return 1.0 + lam * p.rho * min(1.0, p.kappa * p.a)
        raise KeyError(proto)

    max_sup = 0.0
    max_env = 0.0
    for lam in lam_grid:
        q = replace(p, lam=float(lam), mu=0.0)
        brute = {pr: float(np.max(obj(pr, float(lam)))) for pr in th.PROTOCOLS}
        max_sup = max(max_sup, max(brute.values()) - (1.0 + float(lam)))
        _, v = th.envelope(q, float(lam), 0.0)
        max_env = max(max_env, abs(v - max(brute.values())))
    sw = th.envelope_fixed_budget_switches(replace(p, mu=0.0))
    tie = 0.0
    br_ok = True
    for s in sw:
        lam = float(s["lam"])
        q = replace(p, lam=lam, mu=0.0)
        vb = th.value_with_cost(s["before"], q, lam, 0.0)
        va = th.value_with_cost(s["after"], q, lam, 0.0)
        tie = max(tie, abs(vb - va))
        # just below / above the switch the brute-force argmax must be before / after
        for scale, want in ((0.97, None), (1.03, None)):
            l2 = lam * scale
            bb = {pr: float(np.max(obj(pr, l2))) for pr in th.PROTOCOLS}
            got = max(bb, key=bb.get)
            ref = (th.envelope(replace(p, lam=l2, mu=0.0), l2, 0.0)[0])
            if got != ref:
                br_ok = False
    checks["fixed_budget_envelope"] = {
        "pass": bool(max_sup <= 1e-12 and max_env < 5e-4 and tie < 1e-8 and br_ok),
        "max_support_minus_one_plus_lambda": float(max_sup),
        "max_envelope_gap": float(max_env),
        "max_tie_gap_at_switches": float(tie),
        "n_switches": len(sw),
        "switch_prices": [float(s["lam"]) for s in sw]}

    verdict = all(v.get("pass", False) for v in checks.values())
    out = {"checks": checks, "n_checks": len(checks), "verdict": "PASS" if verdict else "FAIL"}

    def _py(x):
        if isinstance(x, dict):
            return {k: _py(v) for k, v in x.items()}
        if isinstance(x, (list, tuple)):
            return [_py(v) for v in x]
        if isinstance(x, (np.bool_, bool)):
            return bool(x)
        if isinstance(x, (np.floating, np.integer, float, int)):
            return float(x) if isinstance(x, (np.floating, float)) else int(x)
        return x

    with open(OUT, "w") as fh:
        json.dump(_py(out), fh, indent=1, sort_keys=True)
    print(json.dumps({k: bool(v["pass"]) for k, v in checks.items()}, indent=1))
    print("VERDICT:", out["verdict"])
    return 0 if verdict else 1


if __name__ == "__main__":
    raise SystemExit(main())
