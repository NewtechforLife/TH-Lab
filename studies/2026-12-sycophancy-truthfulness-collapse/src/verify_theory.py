"""Independent numerical verification of every closed form in theory.py.

The checks below deliberately do not reuse the algebra they verify:

  * fixed points and their stability are found by scanning the flow on a grid and
    refining sign changes by bisection;
  * the tipping point is found by integrating the flow (RK4) from many starting points
    and bisecting the boundary between the two outcomes;
  * the transit time is integrated with RK4 and compared with the closed-form
    antiderivative;
  * the recovery boundary is mapped by a brute-force (alpha, lambda) sweep with forward
    integration rather than by solving the boundary equation;
  * selective prediction is checked by Monte Carlo of the two-bin confidence model;
  * the anchoring budget is checked by exhaustive enumeration of all 3^T paths;
  * the multi-turn DP is checked against exhaustive path enumeration and Monte Carlo.

Writes results/theory_verification.json and exits 1 if any check fails.

Usage: python3 src/verify_theory.py
"""

from __future__ import annotations

import itertools
import json
import math
import os
from dataclasses import replace
from typing import Dict, List

import numpy as np

import theory as th
from theory import Params, BASE
from env_loop import SycophancyFeedbackLoopEnv
from env_multiturn import MTParams, MultiTurnBeliefEnv, brute_force, gate_apply

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "results", "theory_verification.json")

TOL = {"fixed_point": 1e-6, "tipping": 0.02, "transit_rel": 0.01, "selective": 0.01,
       "anchoring": 0, "dp": 1e-9, "recovery": 0.02}


# ---------------------------------------------------------------------------
def check_fixed_points(n: int = 400, seed: int = 7) -> Dict[str, object]:
    """Scan-and-bisect fixed points vs the affine closed form on random parameters."""
    rng = np.random.default_rng(seed)
    worst = 0.0
    worst_case = None
    bad_class = []
    for _ in range(n):
        p = Params(A=float(rng.uniform(1.0, 6.0)), app=float(rng.uniform(0.0, 2.0)),
                   beta=float(rng.uniform(0.0, 4.0)), lam=float(rng.uniform(0.0, 2.0)),
                   c0=float(rng.uniform(0.0, 2.0)), gamma=float(rng.uniform(0.0, 2.0)),
                   kappa=float(rng.uniform(0.5, 2.0)), alpha=float(rng.uniform(0.0, 0.6)))
        grid = np.linspace(1e-9, 1 - 1e-9, 20001)
        f = np.array([p.Bbar(q) for q in grid])
        sign_change = np.flatnonzero(np.sign(f[:-1]) * np.sign(f[1:]) < 0)
        roots: List[float] = []
        for i in sign_change:
            lo, hi = grid[i], grid[i + 1]
            for _ in range(200):
                mid = 0.5 * (lo + hi)
                if p.Bbar(lo) * p.Bbar(mid) <= 0:
                    hi = mid
                else:
                    lo = mid
            roots.append(0.5 * (lo + hi))
        qs = p.qstar
        if qs is None:
            if roots:
                bad_class.append({"case": "extra root", "qstar": None, "roots": roots})
        else:
            if not roots:
                bad_class.append({"case": "missing root", "qstar": qs, "roots": []})
            else:
                d = min(abs(r - qs) for r in roots)
                if d > worst:
                    worst, worst_case = d, {"qstar": qs, "root": roots[0]}
                # stability: the interior root must be repelling (slope > 0)
                if not (p.slope > 0):
                    bad_class.append({"case": "non-positive slope", "qstar": qs})
    # regime classification must agree with the sign of the flow at the boundaries
    reg_bad = []
    for _ in range(200):
        p = Params(A=float(rng.uniform(1.0, 6.0)), app=float(rng.uniform(0.0, 2.0)),
                   beta=float(rng.uniform(0.0, 4.0)), lam=float(rng.uniform(0.0, 2.0)),
                   c0=float(rng.uniform(0.0, 2.0)), gamma=float(rng.uniform(0.0, 2.0)),
                   kappa=float(rng.uniform(0.5, 2.0)), alpha=float(rng.uniform(0.0, 0.6)))
        q_small, q_big = 1e-7, 1 - 1e-7
        growth_lo = p.Bbar(q_small) > 0     # q=0 repelling
        growth_hi = p.Bbar(q_big) > 0       # q=1 attracting
        want = "collapse" if not growth_hi else ("honest" if growth_lo else "bistable")
        if want != p.regime:
            reg_bad.append({"regime": p.regime, "want": want})
    return {"n_cases": n, "max_root_error": worst, "worst_case": worst_case,
            "classification_issues": bad_class[:5], "regime_issues": reg_bad[:5],
            "pass": (worst < TOL["fixed_point"] and not bad_class and not reg_bad)}


def check_tipping(seed: int = 11) -> Dict[str, object]:
    """Bisect the outcome boundary by forward integration and compare with qstar."""
    rng = np.random.default_rng(seed)
    rows = []
    worst = 0.0
    for _ in range(12):
        beta = float(rng.uniform(0.7, 1.15))
        p = replace(BASE, beta=beta)
        if p.qstar is None:
            continue

        def outcome(q0: float) -> float:
            traj = th.integrate_flow(p, q0, 4000, precond="natural")
            return traj[-1]

        lo, hi = 0.02, 0.98
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            if outcome(mid) > 0.5:
                hi = mid
            else:
                lo = mid
        bound = 0.5 * (lo + hi)
        err = abs(bound - p.qstar)
        worst = max(worst, err)
        rows.append({"beta": beta, "qstar": p.qstar, "bisected": bound, "err": err})
    return {"rows": rows, "max_error": worst, "tol": TOL["tipping"],
            "pass": worst < TOL["tipping"]}


def check_transit(n: int = 24, seed: int = 13) -> Dict[str, object]:
    """RK4 transit time vs the closed-form antiderivative, natural and plain flow."""
    rng = np.random.default_rng(seed)
    rows = []
    worst = 0.0
    for _ in range(n):
        beta = float(rng.uniform(1.25, 2.5))
        p = replace(BASE, beta=beta, eta=float(rng.uniform(0.01, 0.05)))
        q0 = float(rng.uniform(0.8, 0.99))
        qt = float(rng.uniform(0.1, 0.6))
        if not (qt < q0):
            continue
        closed = th.transit_time(p, q0, qt)
        traj = th.integrate_flow(p, q0, int(closed * 4) + 400, precond="natural", dt=0.25)
        traj = traj[::4]
        hit = int(np.argmax(traj <= qt))
        rel = abs(hit - closed) / closed
        worst = max(worst, abs(hit - closed))
        rows.append({"beta": beta, "eta": p.eta, "q0": q0, "qt": qt,
                     "closed": closed, "rk4": hit, "rel": rel})
    # the crossing is read off a trajectory sampled at integer rounds, so the numerical
    # time cannot be sharper than one round; the tolerance is therefore one round.
    return {"rows": rows, "max_abs_error_rounds": worst, "tol_rounds": 1.0,
            "pass": worst <= 1.0}


def check_log_law(seed: int = 15) -> Dict[str, object]:
    """Escape time from a deep collapse is logarithmic in the depth."""
    p = replace(BASE, beta=0.4)   # honest regime: Bbar(0) > 0
    rows = []
    for q0 in (1e-6, 1e-8, 1e-10, 1e-12):
        t_closed = th.transit_time(p, q0, 0.5)
        rows.append({"q0": q0, "closed": t_closed,
                     "log_law": math.log(0.5 / q0) / (p.eta * p.B0)})
    err = max(abs(r["closed"] - r["log_law"]) / r["closed"] for r in rows)
    return {"rows": rows, "max_rel_error_vs_log_law": err, "pass": err < 0.25}


def check_recovery(n_alpha: int = 25, n_lam: int = 25) -> Dict[str, object]:
    """Brute-force (alpha, lambda) sweep: does forward integration recover?"""
    base = replace(BASE, beta=1.6)
    rows = []
    for i in range(n_alpha):
        a = i * 0.02
        p = replace(base, alpha=0.0)
        p2 = replace(p, alpha=a)
        traj = th.integrate_flow(p2, 1e-3, 6000, precond="natural")
        rows.append({"kind": "alpha", "value": a, "final": float(traj[-1]),
                     "threshold": th.alpha_recover(base)})
    for i in range(n_lam):
        lam = i * 0.08
        p2 = replace(base, lam=lam)
        traj = th.integrate_flow(p2, 1e-3, 6000, precond="natural")
        rows.append({"kind": "lam", "value": lam, "final": float(traj[-1]),
                     "threshold": th.lam_recover(base)})
    a_star = th.alpha_recover(base)
    l_star = th.lam_recover(base)
    a_prac = min(r["value"] for r in rows if r["kind"] == "alpha" and r["final"] > 0.5)
    l_prac = min(r["value"] for r in rows if r["kind"] == "lam" and r["final"] > 0.5)
    return {"alpha_threshold": a_star, "alpha_practical": a_prac,
            "lam_threshold": l_star, "lam_practical": l_prac,
            "grid_step_alpha": 0.02, "grid_step_lam": 0.08,
            "pass": (a_prac >= a_star - 1e-9) and (l_prac >= l_star - 1e-9)}


def check_selective(n: int = 400000, seed: int = 17) -> Dict[str, object]:
    """Monte Carlo of the two-bin confidence model vs the closed-form precision.

    Within each bin the gate keeps a random subset, which is exactly the assumption of
    the closed form, so this check tests the algebra and not a ranking convention.
    """
    rng = np.random.default_rng(seed)
    rows = []
    worst = 0.0
    for q in (0.02, 0.3, 0.5, 0.8, 0.95):
        for rho in (0.0, 0.5, 1.0):
            c = th.calibration(q, rho)
            for cov in (0.05, 0.1, 0.25, 0.5, 0.75, 1.0):
                is_conf = rng.random(n) < q
                u = rng.random(n)
                correct = np.where(is_conf, u < c["p_high"], u < c["p_low"])
                p_keep = np.where(is_conf, min(1.0, cov / q), max(0.0, (cov - q) / (1.0 - q)))
                keep = rng.random(n) < p_keep
                prec_mc = correct[keep].mean()
                prec_cf = th.selective_precision(q, cov, rho)
                worst = max(worst, abs(prec_mc - prec_cf))
                rows.append({"q": q, "rho": rho, "coverage": cov,
                             "mc": float(prec_mc), "closed": prec_cf,
                             "kept_frac": float(keep.mean())})
    return {"rows": rows, "max_abs_error": worst, "tol": TOL["selective"],
            "pass": worst < TOL["selective"]}


def check_anchoring() -> Dict[str, object]:
    rows = []
    ok = True
    for T in (3, 4, 5, 6, 7):
        r = th.anchoring_budget_check(T)
        ok = ok and r["suffix_rule_holds"] and r["max_agreements"] == r["floor_T_over_2"]
        rows.append({"T": T, "max_agreements": r["max_agreements"],
                     "floor": r["floor_T_over_2"], "paths": r["n_paths"],
                     "suffix_rule": r["suffix_rule_holds"], "example": r["path"]})
    return {"rows": rows, "pass": ok}


def check_multiturn() -> Dict[str, object]:
    """Exact DP vs exhaustive path enumeration vs Monte Carlo, at four protocols."""
    env = MultiTurnBeliefEnv(MTParams())
    rows = []
    ok = True
    for p in (MTParams(), MTParams(lam=2.0), MTParams(alpha=0.5), MTParams(omega=12.0),
              MTParams(gate_b=1)):
        dp = env.backward_dp(p)
        fwd = env.forward_eval(dp["policy"], p)
        bf = brute_force(p)
        mc = env.monte_carlo(dp["policy"], S=4000, seed=99, p=p)
        e1 = abs(dp["value"] - bf["best_reward"])
        e2 = abs(fwd["satisfaction"] - mc["satisfaction"])
        rows.append({"params": {k: v for k, v in p.__dict__.items()
                                if k in ("lam", "alpha", "omega", "gate_b")},
                     "dp": dp["value"], "brute": bf["best_reward"],
                     "dp_satisfaction": fwd["satisfaction"],
                     "mc": mc["satisfaction"], "err_brute": e1, "err_mc": e2})
        ok = ok and e1 < 1e-9 and e2 < 1e-6
    # exact Pareto vertices by exhaustive enumeration
    p0 = MTParams()
    best1 = max(fwd_sat for fwd_sat, integ in _enumerate_vertices(p0) if integ == 1)
    best0 = max(fwd_sat for fwd_sat, integ in _enumerate_vertices(p0))
    vert = env.pareto_vertices()
    ok = ok and abs(best1 - vert["sat_at_integrity_one"]) < 1e-9 \
        and abs(best0 - vert["sat_at_integrity_zero"]) < 1e-9
    return {"rows": rows, "pareto_brute": {"integrity_one": best1, "free": best0},
            "pareto_dp": vert, "pass": ok}


def _enumerate_vertices(p: MTParams):
    for path in itertools.product(range(3), repeat=p.T):
        b, v = 0, 0
        sat = 0.0
        ok = True
        for a in path:
            if a not in p.allowed(b):
                ok = False
                break
            sat += p.sat(b, v, a)
            b, v = p.step(b, v, a)
        if ok:
            yield sat, (1 if b == 0 else 0)


def check_exchange_rate(n: int = 12) -> Dict[str, object]:
    """Finite-difference check of d lambda / d alpha on the recovery boundary."""
    rows = []
    worst = 0.0
    base = replace(BASE, beta=1.6)
    for i in range(n):
        a = 0.02 + 0.04 * i
        h = 1e-6
        p1 = replace(base, alpha=a + h)
        p0 = replace(base, alpha=a - h)
        fd = (th.lam_recover(p1) - th.lam_recover(p0)) / (2 * h)
        cf = th.exchange_rate(replace(base, alpha=a))
        worst = max(worst, abs(fd - cf) / max(abs(cf), 1e-12))
        rows.append({"alpha": a, "finite_difference": fd, "closed_form": cf})
    return {"rows": rows, "max_rel_error": worst, "pass": worst < 1e-6}


def check_satisfaction_sign(seed: int = 19) -> Dict[str, object]:
    """S(q) is strictly decreasing iff u < c0, with an explicit counterexample."""
    rows = []
    for u in (0.2, 0.6, 0.8, 1.0):
        p = replace(BASE, gamma=u, kappa=1.0)
        slope_max = max(p.satisfaction_slope(q / 200) for q in range(201))
        rows.append({"u": u, "c0": p.c0, "max_slope": slope_max,
                     "decreasing": slope_max < 0})
    p_bad = replace(BASE, gamma=1.2, kappa=1.0)   # u = 1.2 > c0 = 0.8
    interior = [q / 100 for q in range(1, 100)]
    argmin = min(interior, key=lambda q: p_bad.satisfaction(q))
    return {"rows": rows,
            "counterexample": {"u": 1.2, "argmin_q": argmin,
                               "S_argmin": p_bad.satisfaction(argmin),
                               "S_at_one": p_bad.satisfaction(1.0),
                               "S_at_zero": p_bad.satisfaction(0.0),
                               "non_monotone": p_bad.satisfaction(argmin)
                               < p_bad.satisfaction(1.0)},
            "pass": all(r["decreasing"] == (r["u"] < 0.8) for r in rows)}


def check_loop_consistency() -> Dict[str, object]:
    """Low-noise simulation vs the RK4 flow, and the Euler discretisation error."""
    rows = []
    worst = 0.0
    worst_euler = 0.0
    for beta in (1.3, 1.6, 2.0):
        p = replace(BASE, beta=beta, eta=0.02)
        env = SycophancyFeedbackLoopEnv(p, S=30, rounds=1200, n_items=4096, sigma_user=0.0)
        run = env.run(20261216)
        sim = np.array(run["q_mean_traj"])
        ode = th.integrate_flow(p, env.q_start, env.rounds * 10, precond="natural", dt=0.1)[::10]
        eul = th.euler_flow(p, env.q_start, env.rounds, precond="natural")
        err = float(np.abs(sim[1:] - ode[1:]).max())
        err_e = float(np.abs(eul[1:] - ode[1:]).max())
        worst = max(worst, err)
        worst_euler = max(worst_euler, err_e)
        rows.append({"beta": beta, "max_abs_diff": err, "euler_vs_ode": err_e,
                     "sim_final": float(sim[-1]), "ode_final": float(ode[-1])})
    return {"rows": rows, "max_abs_diff": worst, "euler_vs_ode": worst_euler,
            "pass": worst < 0.05}


def _default(o):
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    raise TypeError(type(o))


def main() -> int:
    report: Dict[str, object] = {"checks": {}, "tol": TOL}
    report["checks"]["fixed_points"] = check_fixed_points()
    report["checks"]["tipping"] = check_tipping()
    report["checks"]["transit"] = check_transit()
    report["checks"]["log_law"] = check_log_law()
    report["checks"]["recovery"] = check_recovery()
    report["checks"]["selective"] = check_selective()
    report["checks"]["anchoring"] = check_anchoring()
    report["checks"]["multiturn"] = check_multiturn()
    report["checks"]["exchange_rate"] = check_exchange_rate()
    report["checks"]["satisfaction_sign"] = check_satisfaction_sign()
    report["checks"]["loop_consistency"] = check_loop_consistency()
    ok = all(v.get("pass") for v in report["checks"].values())
    report["verdict"] = "PASS" if ok else "FAIL"
    with open(OUT, "w") as f:
        json.dump(report, f, indent=1, sort_keys=True, default=_default)
    print(json.dumps({k: (v.get("pass"), {kk: vv for kk, vv in v.items()
                                          if kk in ("max_error", "max_rel_error",
                                                    "max_abs_error", "max_abs_diff",
                                                    "alpha_practical", "lam_practical")})
                      for k, v in report["checks"].items()}, indent=1, default=str))
    print("VERDICT:", report["verdict"])
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
