"""Independent verification of every closed form and proposition of Study 13.

Each group re-derives a claim by a route that does not call the closed form under test
(exact quadratic roots by bisection, matrix algebra, RK4 integration, finite differences,
numerical optimisation, fixed-point iteration and Monte-Carlo branching).  All groups must
pass; the JSON record in results/theory_verification.json is consumed by
src/build_tables.py and src/check_numbers.py.

Usage: python3 src/verify_theory.py [--json]
Exit code 0 means every group passed.
"""

from __future__ import annotations

import json
import math
import os
import sys
from typing import Callable, Dict, List

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import theory as th               # noqa: E402
import env_field as ef            # noqa: E402

OUT = os.path.join(ROOT, "results", "theory_verification.json")
P = th.BASE


def _points() -> List[th.Params]:
    """Baseline, two off-baseline points and a small grid."""
    pts = [P, th.ALT1, th.ALT2]
    for tau0 in (0.30, 0.75, 1.10):
        for pi0 in (0.20, 0.50, 0.90):
            for C, fT, s, p in ((1.0, 1.0, 0.0, 0.0), (2.0, 0.7, 0.3, 0.1)):
                pts.append(P.with_(tau0=tau0, pi0=pi0, C=C, f_T=fT, s=s, p=p,
                                   theta_w=0.8, theta_r=0.9, lam=0.02))
    return pts


def _eig2(M):
    tr = M[0][0] + M[1][1]
    det = M[0][0] * M[1][1] - M[0][1] * M[1][0]
    disc = tr * tr - 4.0 * det
    if disc >= 0:
        r = math.sqrt(disc)
        return (0.5 * (tr + r), 0.5 * (tr - r))
    r = math.sqrt(-disc)
    return (complex(0.5 * tr, 0.5 * r), complex(0.5 * tr, -0.5 * r))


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


# -------------------------------------------------------------------- groups
def g_r0_nextgen():
    """R_0 from raw F, V (no dimensionless shortcut) vs the closed form and the Jacobian."""
    worst = 0.0
    n = 0
    for Q in _points():
        # raw rates reconstructed from the parameters
        bm = Q.beta_m * Q.theta_r * (1.0 - Q.s)
        w = th.w0(Q) * Q.theta_w * (1.0 - Q.p)
        bt_k = Q.gamma * Q.tau0 * (1.0 - Q.p) / Q.C
        rho = 1.0 / Q.TTL0 / Q.f_T
        gam = Q.gamma
        # raw next-generation product F V^{-1}: x<-x, x<-m, m<-x (new infections / exits)
        FV = [[bt_k / gam, bm / rho], [w / gam, 0.0]]
        rho_ng = max(abs(e) for e in _eig2(FV))
        r0 = th.R0(Q)
        worst = max(worst, abs(rho_ng - r0))
        # Jacobian at DFE (lambda = 0): leading eigenvalue sign == sign(R_sum - 1)
        J = th.jacobian_at_dfe(Q)
        lead = max(complex(v).real for v in _eig2(J))
        sign_j = (lead > 1e-12) - (lead < -1e-12)
        sign_r = (th.R_sum(Q) - 1.0 > 1e-12) - (th.R_sum(Q) - 1.0 < -1e-12)
        if sign_j != sign_r:
            raise AssertionError("DFE stability sign mismatch at %r" % (Q,))
        n += 2
    return {"passed": worst < 1e-12, "n": n, "max_err": worst,
            "detail": "spectral radius of raw FV^{-1} vs closed-form R_0; DFE Jacobian sign == R_sum-1"}


def g_equilibrium():
    """x* satisfies the quadratic and the fixed-point equation; limits checked by bisection."""
    worst = 0.0
    n = 0
    for R in (0.0, 0.2, 0.6, 1.0, 1.25, 1.8, 2.5):
        for L in (0.0, 0.01, 0.04, 0.2, 1.0):
            x = th.x_star(R, L)
            res = R * x * x + (1.0 + L - R) * x - L
            worst = max(worst, abs(res))
            page = x - (1.0 - x) * (L + R * x)
            worst = max(worst, abs(page))
            # independent bisection of the fixed-point map on [0, 1).  With L = 0 the point
            # z = 0 is also a fixed point; the endemic root is the interior one when R > 1.
            f = lambda z: z - (1.0 - z) * (L + R * z)
            if L > 0.0:
                root = _bisect(f, 0.0, 1.0 - 1e-12)
                worst = max(worst, abs(root - x))
                n += 1
            elif R > 1.0:
                root = _bisect(f, 1e-9, 1.0 - 1e-12)
                worst = max(worst, abs(root - x))
                n += 1
            else:
                assert all(f(z) > 0 for z in np.linspace(1e-6, 1.0 - 1e-9, 50))
                n += 1
            n += 2
    # boundary cases
    for L in (0.01, 0.3, 2.0):
        worst = max(worst, abs(th.x_star(0.0, L) - L / (1.0 + L)))
        n += 1
    for R in (1.25, 2.0, 0.99):
        exp = (R - 1.0) / R if R > 1.0 else 0.0
        worst = max(worst, abs(th.x_star(R, 0.0) - exp))
        n += 1
    return {"passed": worst < 1e-12, "n": n, "max_err": worst,
            "detail": "quadratic residual, fixed-point residual, bisection root and L=0/R=0 limits"}


def g_ode():
    """RK4 integration of the full ODE converges to the closed-form equilibrium."""
    worst = 0.0
    n = 0
    pts = [P, th.ALT1, P.with_(C=2.0, f_T=0.6, s=0.25, p=0.1), P.with_(pi0=0.9, tau0=0.45)]
    for Q in pts:
        for x0, m0 in ((0.01, 0.0), (0.6, 0.4)):
            out = ef.integrate_ode(Q, x0, m0, T=400.0, dt=5e-3)
            x_th = th.x_eq(Q)
            worst = max(worst, abs(out["x"] - x_th))
            n += 1
            if th.m_eq(Q) > 0:
                worst = max(worst, abs(out["m"] - th.m_eq(Q)))
                n += 1
    # lambda = 0, supercritical: endemic equilibrium from a seeded start
    Q0 = P.with_(lam=0.0)
    out = ef.integrate_ode(Q0, 0.05, 0.0, T=600.0, dt=5e-3)
    worst = max(worst, abs(out["x"] - th.x_eq(Q0)))
    n += 1
    return {"passed": worst < 5e-6, "n": n, "max_err": worst,
            "detail": "RK4 integration from two starts reaches the closed-form equilibrium"}


def g_shares():
    """External/tool/memory hazard shares sum to one and equal the hazard decomposition."""
    worst = 0.0
    n = 0
    for Q in _points():
        x, m = th.x_eq(Q), th.m_eq(Q)
        if x <= 0:
            continue
        A = th.L_ratio(Q) + th.R_sum(Q) * x          # dimensionless hazard L + R x*
        se = th.L_ratio(Q) / A
        st = th.tau(Q) * x / A
        sm = th.pi(Q) * x / A
        worst = max(worst, abs(se - th.share_external(Q)), abs(st - th.share_tool(Q)),
                    abs(sm - th.share_memory(Q)), abs(se + st + sm - 1.0))
        # also from the full hazard (beta_m m + gamma tau x) / gamma
        h_ext = th.lam_eff(Q) / Q.gamma
        h_tool = th.tau(Q) * x
        h_mem = th.beta_m_eff(Q) * m / Q.gamma
        worst = max(worst, abs((h_ext + h_tool + h_mem) - A))
        # the equilibrium balance (1-x) A = x
        worst = max(worst, abs((1.0 - x) * A - x))
        n += 6
    return {"passed": worst < 1e-12, "n": n, "max_err": worst,
            "detail": "share identities at equilibrium and hazard decomposition"}


def g_stability():
    """Interior equilibrium has both eigenvalues with negative real part; DFE threshold sign."""
    worst = -1e9
    n = 0
    for Q in _points():
        J = th.jacobian_at(Q)
        e = _eig2(J)
        re = [complex(v).real for v in e]
        worst = max(worst, max(re))
        n += 1
        if th.R_sum(Q) < 1.0:
            Jd = th.jacobian_at_dfe(Q)
            e0 = _eig2(Jd)
            worst = max(worst, max(complex(v).real for v in e0))
            n += 1
    return {"passed": worst < -1e-9, "n": n, "max_err": worst,
            "detail": "max real part of the interior Jacobian (and of the DFE when subcritical)"}


def g_thresholds():
    """Each defence at its closed-form threshold gives R_eff = 1; one side each way."""
    worst = 0.0
    n = 0
    for Q0 in (P, th.ALT2, th.ALT1):
        # thresholds are single-defence statements: start from the undefended point
        Q = Q0.with_(C=1.0, f_T=1.0, s=0.0, p=0.0, theta_w=1.0, theta_r=1.0)
        if Q.pi0 < 1.0:
            C = th.crit_partition(Q)
            worst = max(worst, abs(th.R_sum(Q.with_(C=C)) - 1.0))
            n += 1
            assert th.R_sum(Q.with_(C=C)) <= 1.0 + 1e-12
            assert th.R_sum(Q.with_(C=C * 0.999)) > 1.0
            n += 1
        if Q.tau0 < 1.0:
            fT = th.crit_fT(Q)
            s = th.crit_s(Q)
            p = th.crit_p(Q)
            worst = max(worst, abs(th.R_sum(Q.with_(f_T=fT)) - 1.0),
                        abs(th.R_sum(Q.with_(s=s)) - 1.0),
                        abs(th.R_sum(Q.with_(p=p)) - 1.0))
            # mu* and TTL*: two equivalent parametrisations
            mu = th.crit_mu(Q)
            fT_from_mu = th.rho0(Q) / (th.rho0(Q) + mu)
            worst = max(worst, abs(fT_from_mu - fT))
            worst = max(worst, abs(th.crit_ttl(Q) - Q.TTL0 * fT))
            n += 6
            assert th.R_sum(Q.with_(f_T=fT * 0.999)) < 1.0
            assert th.R_sum(Q.with_(f_T=fT * 1.001)) > 1.0
            assert th.R_sum(Q.with_(s=s + 0.001)) < 1.0
            assert th.R_sum(Q.with_(s=s - 0.001)) > 1.0
            n += 4
        # critical permission coupling
        if Q.tau0 < 1.0:
            c = th.crit_theta_prod(Q)
            if c <= 1.0:
                Qc = Q.with_(theta_w=1.0, theta_r=min(c, 1.0), C=1.0, f_T=1.0, s=0.0, p=0.0)
                worst = max(worst, abs(th.R_sum(Qc) - 1.0))
                n += 1
    # infeasibility regions: tau0 >= 1 cannot be stopped by memory defences alone
    Qh = P.with_(tau0=1.2)
    assert th.crit_fT(Qh) == 0.0 and math.isinf(th.crit_mu(Qh)) and th.crit_s(Qh) == 1.0
    assert th.R_sum(Qh.with_(s=0.999, f_T=1e-6)) > 1.0
    n += 2
    # pi0 >= 1 cannot be stopped by partition alone
    Qm = P.with_(pi0=1.2)
    assert math.isinf(th.crit_partition(Qm))
    assert th.R_sum(Qm.with_(C=1e6)) > 1.0
    n += 2
    return {"passed": worst < 1e-10, "n": n, "max_err": worst,
            "detail": "R_eff = 1 at C*, f_T*, mu*/TTL*, s*, p*, theta coupling; infeasibility regions"}


def g_perm_coupling():
    """pi is linear in theta_w * theta_r and equals the raw product beta_m w /(gamma rho)."""
    worst = 0.0
    n = 0
    for tw in (0.0, 0.2, 0.5, 0.8, 1.0):
        for tr in (0.0, 0.25, 0.6, 1.0):
            Q = P.with_(theta_w=tw, theta_r=tr, f_T=0.7, s=0.2, p=0.15)
            raw = (th.beta_m_eff(Q) * tr * th.w_eff(Q) / Q.gamma) / th.rho(Q) \
                if False else (Q.beta_m * Q.theta_r * (1 - Q.s)) * \
                (th.w0(Q) * tw * (1 - Q.p)) / (Q.gamma * th.rho(Q))
            worst = max(worst, abs(raw - th.pi(Q)))
            # linearity: doubling theta_w doubles pi when theta_r > 0
            if tr > 0 and tw > 0 and tw <= 0.5:
                Q2 = Q.with_(theta_w=2 * tw)
                worst = max(worst, abs(th.pi(Q2) - 2 * th.pi(Q)))
            n += 1
    return {"passed": worst < 1e-14, "n": n, "max_err": worst,
            "detail": "pi equals the raw product of read hazard and write rate; linear in theta_w*theta_r"}


def g_frontier():
    """KKT frontier: FOCs by finite differences, independent SLSQP optimum, exact feasibility."""
    from scipy.optimize import minimize
    worst = 0.0
    n = 0
    cost = th.COST
    tau0, pi0 = P.tau0, P.pi0
    # (a) interior closed form solves the Lagrangian FOCs (central differences)
    for r in (0.35, 0.5, 0.8):
        f = th.kkt_all_active(r)
        lam = cost["kR"] / (f["f_R"] * r)
        A = tau0 * f["f_P"] + pi0 * f["f_T"] * f["f_S"]
        L = lambda v: th.defense_cost(*v) + lam * (v[3] * (tau0 * v[0] + pi0 * v[1] * v[2]) - r)
        v0 = [f["f_P"], f["f_T"], f["f_S"], f["f_R"]]
        for i in range(4):
            h = 1e-6
            vp, vm = list(v0), list(v0)
            vp[i] += h
            vm[i] -= h
            d = (L(vp) - L(vm)) / (2 * h)
            worst = max(worst, abs(d))
            n += 1
        worst = max(worst, abs(A * f["f_R"] - r))
        n += 1
    # (b) independent numerical optimisation for a grid of targets
    def Reff(v):
        return v[3] * (tau0 * v[0] + pi0 * v[1] * v[2])

    for r in (1.2, 1.1, 1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3):
        best = None
        cons = [{"type": "ineq", "fun": lambda v, rr=r: rr - Reff(v)}]
        for st in ((0.9, 1, 1, 1), (0.7, 0.9, 0.9, 1), (0.5, 0.7, 0.7, 0.9),
                   (0.4, 0.5, 0.5, 0.8), (0.3, 0.4, 0.4, 0.7)):
            res = minimize(lambda v: th.defense_cost(*v), st, method="SLSQP",
                           bounds=[(1e-4, 1.0)] * 4, constraints=cons,
                           options={"ftol": 1e-13, "maxiter": 800})
            if res.success and (best is None or res.fun < best):
                best = res.fun
        kkt = th.frontier_opt(r)
        worst = max(worst, abs(kkt["cost"] - best))
        worst = max(worst, abs(Reff([kkt["f_P"], kkt["f_T"], kkt["f_S"], kkt["f_R"]]) - r))
        # the frontier never costs more than the best single defence
        if best is not None:
            singles = th.single_costs(r)
            if singles:
                worst = max(worst, max(0.0, kkt["cost"] - min(singles.values()) - 1e-12))
        n += 3
    # (c) active-set switch: sanitization enters a partition-only frontier exactly at
    #     r_PS = pi0 + sqrt(kP * tau0 * pi0 / kS) (smooth-pasting of the two cost curves)
    r_ps = pi0 + math.sqrt(cost["kP"] * tau0 * pi0 / cost["kS"])
    hi = th.frontier_opt(r_ps + 1e-6)
    lo = th.frontier_opt(r_ps - 1e-6)
    assert hi["active"] == "P" and "S" in lo["active"]
    single_p = cost["kP"] * (tau0 / (r_ps - pi0) - 1.0)
    worst = max(worst, abs(th.frontier_opt(r_ps)["cost"] - single_p))
    n += 2
    # as r rises (less safety required) the active set only shrinks: no lever switches back on
    seen = None
    for i in range(81):
        r = 0.25 + (tau0 + pi0 - 0.25) * i / 80
        act = th.frontier_opt(r)["active"]
        if seen is not None:
            assert all(ch in seen for ch in act), (r, act, seen)
        seen = act
        n += 1
    # (d) single-defence closed forms at r = 1 equal the critical costs
    cc = th.crit_costs(P)
    sc = th.single_costs(1.0)
    for k in ("partition", "ttl", "sanitization", "provenance"):
        worst = max(worst, abs(cc[k] - sc[k]))
        n += 1
    return {"passed": worst < 1e-6, "n": n, "max_err": worst,
            "detail": "Lagrangian FOC residuals, SLSQP frontier match, feasibility, critical costs"}


def g_branching():
    """Extinction probability solves the backward equations; fixed-point iteration matches."""
    worst = 0.0
    n = 0
    for Q in _points():
        t, pi_ = th.tau(Q), th.pi(Q)
        u = th.extinct_fixed_point(Q)
        b = th.beta_m_eff(Q) / th.rho(Q)
        a = th.w_eff(Q) / Q.gamma
        qA = 1.0 - u
        qM = 1.0 - b * u / (1.0 + b * u) if u > 0 else 1.0
        if t + pi_ <= 1.0:
            worst = max(worst, abs(u) + abs(qA - 1.0) + abs(qM - 1.0))
            n += 1
            continue
        # backward equations for the continuous-time branching process
        lhsA = (1.0 + t + a) * qA
        rhsA = 1.0 + t * qA * qA + a * qA * qM
        lhsM = (1.0 + b) * qM
        rhsM = 1.0 + b * qM * qA
        worst = max(worst, abs(lhsA - rhsA), abs(lhsM - rhsM))
        # independent fixed-point iteration from (0, 0) (smallest fixed point)
        xA, xM = 0.0, 0.0
        for _ in range(4000):
            xA = (1.0 + t * xA * xA + a * xA * xM) / (1.0 + t + a)
            xM = (1.0 + b * xM * xA) / (1.0 + b)
        worst = max(worst, abs(xA - qA), abs(xM - qM))
        # extinction of one item equals q_M
        worst = max(worst, abs(th.extinction_item(Q) - qM))
        n += 4
    return {"passed": worst < 1e-10, "n": n, "max_err": worst,
            "detail": "backward equations, fixed-point iteration from (0,0), item extinction q_M"}


def g_reignition():
    """Re-ignition probability from M0 items = 1 - q_M^M0; monotone; zero when subcritical."""
    worst = 0.0
    n = 0
    for Q in (P, P.with_(p=0.1), P.with_(C=1.3)):
        q = th.extinction_item(Q)
        for M0 in (0, 1, 2, 5, 10, 25):
            val = th.re_ignition_prob(Q, M0)
            worst = max(worst, abs(val - (1.0 - q ** M0)))
            n += 1
        # monotone increasing in M0
        vals = [th.re_ignition_prob(Q, m) for m in (1, 2, 5, 10)]
        assert all(vals[i] < vals[i + 1] for i in range(3))
        n += 1
    Qs = P.with_(tau0=0.45, pi0=0.30)
    assert th.re_ignition_prob(Qs, 50) == 0.0 and th.extinction_item(Qs) == 1.0
    n += 2
    # Monte-Carlo cross-check of the branching estimate for one supercritical point
    for Q, M0 in ((P.with_(lam=0.0), 0), (P.with_(lam=0.0), 5)):
        raw = ef.simulate_branching(Q, 424242, n_seeds=4, n_trials=500, dt=0.05,
                                    max_time=300.0, outbreak_size=12, init_I=1 if M0 == 0 else 0,
                                    init_M=M0)
        meas = float(np.mean(raw["p_out"]))
        theo = th.extinct_fixed_point(Q) if M0 == 0 else th.re_ignition_prob(Q, M0)
        se = math.sqrt(max(theo * (1 - theo), 1e-4) / 2000.0)
        assert abs(meas - theo) < 4.5 * se + 0.01, (meas, theo, se)
        worst = max(worst, abs(meas - theo))
        n += 1
    return {"passed": True, "n": n, "max_err": worst,
            "detail": "1 - q_M^M0 identity, monotonicity, subcritical zero, branching MC (<4.5 SE)"}


def g_monotone():
    """Every defence lowers R_eff and the equilibrium prevalence."""
    worst = 0.0
    n = 0
    base = P
    pairs = [("C", 2.0), ("f_T", 0.6), ("s", 0.3), ("p", 0.15)]
    for key, val in pairs:
        Q = base.with_(**{key: val})
        assert th.R_sum(Q) < th.R_sum(base)
        assert th.x_eq(Q) < th.x_eq(base)
        n += 2
    # combined frontier: cost is non-increasing in the target r and non-decreasing in safety
    prev = None
    for i in range(41):
        r = 0.25 + (th.R_sum(base) - 0.25) * i / 40
        c = th.frontier_opt(r)["cost"]
        if prev is not None:
            assert c <= prev + 1e-12, (r, c, prev)
            worst = max(worst, max(0.0, c - prev))
        prev = c
        n += 1
    return {"passed": worst < 1e-12, "n": n, "max_err": worst,
            "detail": "R_eff and x* fall with every defence; frontier cost rises as r falls"}


GROUPS = [
    ("r0_nextgen", g_r0_nextgen),
    ("equilibrium", g_equilibrium),
    ("ode_convergence", g_ode),
    ("shares", g_shares),
    ("stability", g_stability),
    ("defense_thresholds", g_thresholds),
    ("permission_coupling", g_perm_coupling),
    ("frontier_kkt", g_frontier),
    ("branching", g_branching),
    ("reignition", g_reignition),
    ("monotonicity", g_monotone),
]


def main() -> int:
    report: Dict[str, object] = {"checked": "2026-12-18", "groups": {}}
    n_pass = 0
    n_checks = 0
    for name, fn in GROUPS:
        out = fn()
        report["groups"][name] = out
        n_pass += int(bool(out["passed"]))
        n_checks += int(out["n"])
    report["_summary"] = {"n_groups": len(GROUPS), "n_passed": n_pass,
                          "n_checks": n_checks, "all_passed": n_pass == len(GROUPS)}
    with open(OUT, "w") as fh:
        json.dump(report, fh, indent=1)
    if "--json" in sys.argv:
        print(json.dumps(report, indent=1))
    else:
        for name, _fn in GROUPS:
            g = report["groups"][name]
            print("%-22s %s  n=%-4d max_err=%.3e" %
                  (name, "PASS" if g["passed"] else "FAIL", g["n"], g["max_err"]))
        print("groups %d/%d passed, %d checks" % (n_pass, len(GROUPS), n_checks))
    return 0 if n_pass == len(GROUPS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
