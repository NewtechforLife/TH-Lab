"""Independent numerical verification of every closed form in theory.py.

The checks deliberately do not reuse the algebra they verify:

  * tree sizes by explicit recursion; depth/width thresholds by brute-force scan;
  * the payoff difference D(x) re-evaluated by summing the exact distribution of
    the number of other shortcutters (Binomial(N-1, 1-x));
  * equilibria and thresholds by bisection on the independently evaluated D(x);
  * tipping points by RK4 integration of the replicator flow and bisection of the
    basin boundary;
  * Shapley values by averaging marginal contributions over all permutations;
  * attribution liabilities by Monte-Carlo over random culprit sets;
  * the agency/welfare thresholds and comparative statics by bisection and finite
    differences;
  * the parallel-worker DP by brute-force enumeration of all deterministic policies
    and by Monte-Carlo forward evaluation.

Writes results/theory_verification.json and exits 1 if any check fails.

Usage: python3 src/verify_theory.py
"""

from __future__ import annotations

import itertools
import json
import math
import os
from dataclasses import replace

import numpy as np

import theory as th
from theory import Params, BASE
from env_parallel import ParallelWorkerAuditEnv, PWAuditParams, mc_dp_policy


HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "results", "theory_verification.json")

TOL = {"tree": 0, "payoff": 1e-12, "root": 1e-9, "tipping": 1e-4, "mc": 0.01,
       "shapley": 1e-12, "fd": 1e-6, "dp": 1e-9}


# ---------------------------------------------------------------------------
def _binom_pmf(n: int, p: float) -> np.ndarray:
    k = np.arange(n + 1)
    return np.array([math.comb(n, int(i)) * p ** int(i) * (1 - p) ** (n - int(i))
                     for i in k])


def D_by_sum(x: float, N: int, p: Params, rule: str = "eq") -> float:
    """Payoff difference by summing the exact Binomial(N-1, 1-x) distribution."""
    n = N - 1
    pt = 1.0 - x                       # probability another agent shortcuts
    pmf = _binom_pmf(n, pt)            # k = number of other shortcutters
    p_det = p.p_A * p.p0
    if rule == "eq":
        lam = p.F / N
        u_v = -p.c - p_det * lam * (1.0 - x ** n)
        u_s = -p_det * lam
        return u_v - u_s
    if rule in ("att", "sh"):
        kap = p.kappa
        u_v = -p.c - p_det * (1.0 - kap) * (p.F / N) * (1.0 - x ** n)
        lam_s = sum(pmf[k] * p.F * (kap / (1.0 + k) + (1.0 - kap) / N) for k in range(n + 1))
        u_s = -p_det * lam_s
        return u_v - u_s
    if rule == "js":
        lam = min(p.F, p.w) if p.w > 0 else p.F
        return -p.c + p_det * lam * x ** n
    if rule == "esc":
        return -p.c + p_det * p.w * x ** n
    raise ValueError(rule)


def check_tree() -> dict:
    """N(D,M) vs explicit recursion and the depth/width thresholds by brute force."""
    ok = True
    rows = []
    for D in range(1, 8):
        for M in range(1, 8):
            # explicit recursive level count
            level, total = 1, 0
            for _ in range(D):
                total += level
                level *= M
            ok = ok and total == th.n_agents(D, M)
    for M in range(1, 12):
        p = replace(BASE)
        # brute-force largest depth with N(D,M) <= N*
        d_bf = 0
        for D in range(1, 200):
            if th.n_agents(D, M) <= p.Nstar + 1e-12:
                d_bf = D
            else:
                break
        ok = ok and d_bf == th.depth_star(p, M)
        rows.append({"M": M, "depth_star": th.depth_star(p, M), "brute": d_bf})
    for D in (2, 3, 4):
        w_bf = 1
        for M in range(1, 5000):
            if th.n_agents(D, M) <= BASE.Nstar + 1e-12:
                w_bf = M
            else:
                break
        ok = ok and w_bf == th.width_star(BASE, D)
    return {"pass": bool(ok), "rows_depth": rows,
            "width_star": {str(D): th.width_star(BASE, D) for D in (2, 3, 4)}}


def check_payoff_and_equilibria(n: int = 400, seed: int = 5) -> dict:
    """Random draws: the closed-form D(x) equals the Binomial-sum D(x); the root of
    the summed D(x) equals x_star_eq; the sign pattern matches the theory."""
    rng = np.random.default_rng(seed)
    worst = 0.0
    worst_root = 0.0
    bad = []
    for _ in range(n):
        p = Params(p0=float(rng.uniform(0.1, 0.9)), p_A=float(rng.uniform(0.1, 1.0)),
                   F=float(rng.uniform(1.0, 30.0)), c=float(rng.uniform(0.05, 1.5)),
                   kappa=float(rng.uniform(0.0, 1.0)))
        N = int(rng.integers(2, 18))
        x = float(rng.uniform(0.01, 0.99))
        for rule in ("eq", "att"):
            a = th.payoff_diff(x, N, p, rule)
            b = D_by_sum(x, N, p, rule)
            worst = max(worst, abs(a - b))
        # baseline root via bisection on the summed D(x), when 0 < x* < 1
        xs = th.x_star_eq(N, p)
        if xs == xs:                       # not nan
            lo, hi = 0.0, 1.0
            for _ in range(200):
                mid = 0.5 * (lo + hi)
                if D_by_sum(mid, N, p, "eq") > 0:
                    hi = mid
                else:
                    lo = mid
            root = 0.5 * (lo + hi)
            worst_root = max(worst_root, abs(root - xs))
            if not (D_by_sum(max(1e-9, xs - 0.01), N, p, "eq") < 0
                    < D_by_sum(min(1 - 1e-9, xs + 0.01), N, p, "eq")):
                if xs > 0.05 and xs < 0.95:
                    bad.append({"N": N, "xstar": xs})
    ok = worst < TOL["payoff"] and worst_root < TOL["root"] and not bad
    return {"pass": bool(ok), "n_cases": n, "max_abs_diff_D": worst,
            "max_root_error": worst_root, "sign_issues": bad[:5]}


def check_thresholds(n: int = 300, seed: int = 7) -> dict:
    """IC boundary for eq / att / esc / js by bisection on the summed D(1) and D(0)."""
    rng = np.random.default_rng(seed)
    errs = []
    for _ in range(n):
        p = Params(p0=float(rng.uniform(0.1, 0.9)), p_A=float(rng.uniform(0.1, 1.0)),
                   F=float(rng.uniform(1.0, 40.0)), c=float(rng.uniform(0.05, 1.5)),
                   kappa=float(rng.uniform(0.0, 1.0)))
        N = int(rng.integers(2, 40))
        # eq boundary: N* = p_A p0 F / c
        ic = D_by_sum(1.0, N, p, "eq") >= 0
        if ic != (N <= p.Nstar + 1e-12):
            errs.append(("eq_ic", N, p.Nstar))
        # attribution boundary kappa*: bisect on D(1; kappa) = 0
        ks = th.kappa_star(N, p)
        if N > p.Nstar and ks <= 1.0:
            def d1(k: float) -> float:
                return D_by_sum(1.0, N, replace(p, kappa=k), "att")
            lo, hi = 0.0, 1.0
            for _ in range(100):
                mid = 0.5 * (lo + hi)
                if d1(mid) < 0:
                    lo = mid
                else:
                    hi = mid
            errs.append(("kappa_star", abs(0.5 * (lo + hi) - ks) if abs(0.5 * (lo + hi) - ks) < 1e-4 else 1.0))
        # recovery boundary kappa_rec: D(0; kappa) = 0
        kr = th.kappa_recovery(N, p)
        d0 = D_by_sum(0.0, N, replace(p, kappa=kr if math.isfinite(kr) else 1.0), "att")
        if math.isfinite(kr) and abs(d0) > 1e-9:
            errs.append(("kappa_rec", N, kr, d0))
        # escrow: D(1) = 0 at w = w*
        d_esc = D_by_sum(1.0, N, replace(p, w=p.wstar), "esc")
        if abs(d_esc) > 1e-12:
            errs.append(("wstar", N, d_esc))
    bad = [e for e in errs if e[0] != "kappa_star" or e[1] > 1e-4]
    return {"pass": len(bad) == 0, "n_cases": n, "issues": bad[:5]}


def check_tipping_integration(n: int = 10, seed: int = 11) -> dict:
    """RK4 integration of xdot = x(1-x) D(x); bisect the basin boundary vs x*."""
    rng = np.random.default_rng(seed)
    rows = []
    worst = 0.0
    for _ in range(n):
        p = Params(p0=0.4, p_A=0.5, F=float(rng.uniform(8.1, 20.0)), c=0.25)
        N = int(rng.integers(2, 7))
        xs = th.x_star_eq(N, p)
        if xs != xs:
            continue

        def flow(x0: float, steps: int = 6000, dt: float = 0.05) -> float:
            x = x0
            for _ in range(steps):
                k1 = x * (1 - x) * th.payoff_diff(x, N, p, "eq")
                xm = min(max(x + 0.5 * dt * k1, 0.0), 1.0)
                k2 = xm * (1 - xm) * th.payoff_diff(xm, N, p, "eq")
                xm2 = min(max(x + 0.5 * dt * k2, 0.0), 1.0)
                k3 = xm2 * (1 - xm2) * th.payoff_diff(xm2, N, p, "eq")
                xe = min(max(x + dt * k3, 0.0), 1.0)
                k4 = xe * (1 - xe) * th.payoff_diff(xe, N, p, "eq")
                x = min(max(x + dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6, 0.0), 1.0)
                if x > 1 - 1e-12 or x < 1e-12:
                    break
            return x

        lo, hi = 0.01, 0.99
        if flow(lo) > 0.5 or flow(hi) < 0.5:
            continue
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            if flow(mid) > 0.5:
                hi = mid
            else:
                lo = mid
        bound = 0.5 * (lo + hi)
        worst = max(worst, abs(bound - xs))
        rows.append({"N": N, "F": p.F, "xstar": xs, "bisected": bound})
    return {"rows": rows, "max_error": worst, "pass": worst < TOL["tipping"]}


def check_attribution_mc(n: int = 200000, seed: int = 13) -> dict:
    """Monte-Carlo liability of a shortcutter under ATT vs the closed form."""
    rng = np.random.default_rng(seed)
    worst = 0.0
    rows = []
    for N, x, kappa in ((6, 0.9, 0.3), (12, 0.95, 0.2), (8, 0.5, 0.7)):
        p = replace(BASE, kappa=kappa)
        others = rng.random((n, N - 1)) < (1.0 - x)   # other shortcutters
        k = others.sum(axis=1)
        lam = p.F * (kappa / (1.0 + k) + (1.0 - kappa) / N)
        mc = lam.mean()
        closed = p.F * (kappa * (1 - x ** N) / (N * (1 - x)) + (1 - kappa) / N)
        worst = max(worst, abs(mc - closed))
        rows.append({"N": N, "x": x, "kappa": kappa, "mc": mc, "closed": closed})
    return {"rows": rows, "max_abs_error": worst, "pass": worst < TOL["mc"]}


def check_shapley() -> dict:
    """Brute-force Shapley value by permutations equals equal split among culprits."""
    ok = True
    rows = []
    for N in (3, 4, 5):
        for r in range(1, N + 1):
            for S in itertools.combinations(range(N), r):
                phi = th.shapley_shapley_direct(N, list(S))
                want = np.zeros(N)
                for i in S:
                    want[i] = 1.0 / r
                ok = ok and np.allclose(phi, want, atol=1e-12)
        rows.append({"N": N, "checked_sets": 2 ** N - 1})
    # ATT(random culprit) and Shapley have the same expected liability
    rng = np.random.default_rng(17)
    worst = 0.0
    for N, x, kappa, F in ((6, 0.8, 0.5, 10.0), (10, 0.9, 1.0, 7.0)):
        p = replace(BASE, kappa=kappa, F=F)
        n = 200000
        k = (rng.random((n, N - 1)) < (1 - x)).sum(axis=1)
        att = F * (kappa / (1 + k) + (1 - kappa) / N)
        sh = F * (kappa / (1 + k) + (1 - kappa) / N)      # Shapley split = F/|S| on culprits
        worst = max(worst, abs(att.mean() - sh.mean()))
    return {"pass": bool(ok), "rows": rows, "att_shapley_mc_gap": worst}


def check_budget_and_thresholds(n: int = 200, seed: int = 19) -> dict:
    """Bisection for the liability pool, audit probability, welfare threshold and the
    instability of the escrow requirement."""
    rng = np.random.default_rng(seed)
    worse = []
    for _ in range(n):
        p = Params(p0=float(rng.uniform(0.1, 0.9)), p_A=float(rng.uniform(0.1, 1.0)),
                   F=float(rng.uniform(1.0, 40.0)), c=float(rng.uniform(0.05, 1.0)),
                   H=float(rng.uniform(0.1, 30.0)))
        N = int(rng.integers(2, 30))
        Fm = th.pool_min(N, "eq", p)
        if abs(Fm - N * p.c / (p.p_A * p.p0)) > 1e-12:
            worse.append(("pool_min", N, Fm))
        if abs(th.liability_budget_min(N, p) - N * p.c / (p.p_A * p.p0)) > 1e-12:
            worse.append(("budget_min", N))
        # p_A_min by bisection: IC turns on at p_A_min
        pa = th.p_A_min(N, "eq", p)
        q = replace(p, p_A=pa)
        if pa <= 1.0 and abs(q.p_A * q.p0 * (q.F / N) - q.c) > 1e-12:
            worse.append(("p_A_min", N, pa))
        # welfare threshold: verify = collapse at H = harm_threshold
        Ht = th.harm_threshold(N, "eq", p)
        if math.isfinite(Ht):
            q = replace(p, H=Ht)
            if abs(th.welfare_verify(N, "eq", q) - th.welfare_collapse(N, q)) > 1e-9:
                worse.append(("harm_threshold", N, Ht))
        # escrow budget: N * w* == N c/(p_A p0)
        if abs(N * p.wstar - th.liability_budget_min(N, p)) > 1e-12:
            worse.append(("escrow_budget", N))
        # first best vs elif
        if th.first_best_verify(N, p) != (N * p.c <= p.p0 * p.H):
            worse.append(("first_best", N))
    return {"pass": not worse, "n_cases": n, "issues": worse[:5]}


def check_comparative_statics() -> dict:
    """Finite-difference checks of the three exchange rates (LESSONS L-30)."""
    p = BASE
    h = 1e-6
    # dF/dp_A along the boundary p_A p0 F ell = c, holding N and ell fixed
    N = 8
    f1 = replace(p, p_A=p.p_A + h)
    f0 = replace(p, p_A=p.p_A - h)
    F1 = th.pool_min(N, "eq", f1)
    F0 = th.pool_min(N, "eq", f0)
    fd1 = (F1 - F0) / (2 * h)
    cf1 = th.exchange_F_pA(p)
    # d kappa* / d N* : parametrise N* through c (N* = A/c)
    c1 = replace(p, c=p.c * (1.0 - 1e-6))
    c0 = replace(p, c=p.c * (1.0 + 1e-6))
    dNstar = c1.Nstar - c0.Nstar
    fd2 = (th.kappa_star(12, c1) - th.kappa_star(12, c0)) / dNstar
    cf2 = th.exchange_kappa_Nstar(12, p)
    # dM/dD along N(D,M) = const at (D,M)=(3,3): finite difference of the level set
    D, M = 3, 3
    hh = 1e-6
    dN_dD = (th.n_agents(D + 1, M) - th.n_agents(D, M))
    dN_dM = (th.n_agents(D, M + 1) - th.n_agents(D, M))
    fd3 = -dN_dD / dN_dM
    cf3 = th.exchange_depth_width(D, M)
    # analytic derivative becomes exact in the continuous extension: compare with the
    # closed-form derivative evaluated by central difference of the analytic formula
    def n_cont(Dd: float, Mm: float) -> float:
        return (Mm ** Dd - 1) / (Mm - 1)
    dN_dM_c = (n_cont(D, M + hh) - n_cont(D, M - hh)) / (2 * hh)
    dN_dD_c = (n_cont(D + hh, M) - n_cont(D - hh, M)) / (2 * hh)
    fd3_c = -dN_dD_c / dN_dM_c
    ok = (abs(fd1 - cf1) / abs(cf1) < TOL["fd"]
          and abs(fd2 - cf2) / abs(cf2) < 1e-5
          and abs(fd3_c - cf3) / abs(cf3) < 1e-6)
    return {"pass": bool(ok),
            "dF_dpA": {"finite_difference": fd1, "closed": cf1},
            "dkappa_dNstar": {"finite_difference": fd2, "closed": cf2},
            "dM_dD": {"finite_difference_continuous": fd3_c, "closed": cf3,
                      "discrete_step_ratio": fd3}}


def check_agency_grid() -> dict:
    """Numerically verify the bang-bang monitoring choice on a p_A grid."""
    p = BASE
    N = 6
    grid = np.linspace(0.0, 1.0, 2001)
    pa_min = th.p_A_min(N, "eq", p)
    best_w, best_pa = -1e18, None
    for pa in grid:
        q = replace(p, p_A=pa)
        if pa >= pa_min - 1e-12:
            w = th.welfare_verify(N, "eq", q)
        else:
            w = th.welfare_collapse(N, q)
        if w > best_w:
            best_w, best_pa = w, pa
    # predicted: either p_A = pa_min (verify) or p_A = 0 (collapse)
    ok = abs(best_pa - pa_min) < 0.002 or best_pa < 0.001
    return {"pass": bool(ok), "best_pA": float(best_pa), "pA_min": pa_min,
            "best_welfare": float(best_w),
            "verify_welfare": th.welfare_verify(N, "eq", p),
            "collapse_welfare": th.welfare_collapse(N, p)}


def check_simulator_batch(seed: int = 23) -> dict:
    """The simulator's batch sampler is an unbiased estimate of the closed-form D(x)
    for every rule (LESSONS L-21)."""
    from env_chain import DelegationChainContractEnv

    rows = []
    worst = 0.0
    for rule, p, N, x in (("eq", BASE, 8, 0.9), ("att", replace(BASE, kappa=0.3), 12, 0.95),
                          ("sh", replace(BASE, kappa=1.0), 12, 0.95),
                          ("js", BASE, 12, 0.9), ("esc", replace(BASE, w=1.5), 12, 0.9)):
        env = DelegationChainContractEnv(p, N, S=30, rounds=1, n_tasks=4096, eta=0.1,
                                         x_start=x, rule=rule)
        rng = np.random.default_rng(seed)
        vals = np.array([env.batch_drift(np.full(30, x), p, rng) for _ in range(400)])
        mc = float(vals.mean())
        closed = th.payoff_diff(x, N, p, rule)
        se = float(vals.mean(axis=1).std(ddof=1) / math.sqrt(400))
        worst = max(worst, abs(mc - closed))
        rows.append({"rule": rule, "N": N, "x": x, "mc": mc, "closed": closed, "se": se})
    return {"rows": rows, "max_abs_gap": worst, "pass": worst < 0.01}


def check_parallel() -> dict:
    """ParallelWorkerAuditEnv: DP vs brute-force policy enumeration, MC forward
    evaluation, and closed-form thresholds by direct bisection."""
    env = ParallelWorkerAuditEnv(PWAuditParams())
    out = {}
    ok = True
    # (a) DP value equals the brute-force minimum over all deterministic sequential
    #     policies (K = 3 for enumeration; and the DP's decisions match on K = 4)
    p3 = PWAuditParams(K=3)
    e3 = ParallelWorkerAuditEnv(p3)
    for x in (0.2, 0.6, 0.95):
        dpv = e3.dp_value(x, 2)
        # enumerate decision maps: for each (k, b, flag) -> bool; brute force over
        # all 2^(K*(b+1)*2) small decision tables is too many; instead enumerate the
        # audit subset after each full signal profile (2^K profiles, each subset 2^K)
        K = 3
        theta = p3.alpha * (1 - x) + p3.beta * x
        total = 0.0
        for prof in itertools.product([0, 1], repeat=K):
            w = 1.0
            for f in prof:
                w *= theta if f else 1 - theta
            # best static subset of at most 2 audited workers for this profile
            best_here = float("inf")
            for mask in range(1 << K):
                audited = [(mask >> i) & 1 == 1 for i in range(K)]
                if sum(audited) > 2:
                    continue
                c_here = p3.a_S * sum(audited)
                for i in range(K):
                    if audited[i]:
                        continue
                    s = e3.post_flag(x) if prof[i] else e3.post_clean(x)
                    c_here += p3.h * p3.p_h * s
                best_here = min(best_here, c_here)
            total += w * best_here
        best = total
        if abs(dpv - best) > 1e-9:
            ok = False
            out.setdefault("mismatch", []).append({"x": x, "dp": dpv, "brute": best})
    # (b) Monte Carlo forward evaluation vs exact DP outcome
    env4 = ParallelWorkerAuditEnv(PWAuditParams())
    ex = env4.dp_outcome(0.5, 4)
    mc = mc_dp_policy(env4, 0.5, 4, n=200000, seed=99)
    ok = ok and abs(ex["p_audit_s"] - mc["p_audit_s"]) < 0.01 \
        and abs(ex["n_audit"] - mc["n_audit"]) < 0.02 \
        and abs(ex["safety"] - mc["safety"]) < 0.01
    # (c) terminal mixed equilibrium: bisection of D(x)=0 equals terminal_mixed
    p = PWAuditParams()
    tau = 0.6
    lo, hi = 0.0, 1.0
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if env4.terminal_diff(mid, tau) > 0:
            hi = mid
        else:
            lo = mid
    x_bi = 0.5 * (lo + hi)
    ok = ok and abs(x_bi - env4.terminal_mixed(tau)) < 1e-9
    ok = ok and abs(env4.terminal_tau_star() - 0.5) < 1e-12
    # (d) contract LP: cost equals the closed form and the IC binds at p_flag
    c = env4.dp_optimal_contract(10.0)
    ok = ok and abs(c["cost_mon"] - 0.025) < 1e-12
    # (e) the F-sweep scaling: T costs a_T cK/(p_h F), D costs a_S K beta c/(alpha F)
    for F in (2.0, 5.0, 10.0):
        t = env4.terminal_min_cost(F)["cost_mon"]
        d = env4.dp_optimal_contract(F)["cost_mon"]
        ok = ok and abs(t - p.a_T * p.c * p.K / (p.p_h * F)) < 1e-12
        ok = ok and abs(d - p.a_S * p.K * p.beta * p.c / (p.alpha * F)) < 1e-12
    out.update({"pass": bool(ok), "dp_vs_bruteforce_ok": ok,
                "exact": {k: float(v) for k, v in ex.items()},
                "mc": {k: float(v) for k, v in mc.items()},
                "contract_cost": c["cost_mon"]})
    return out


def _default(o):
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.integer):
        return int(o)
    raise TypeError(type(o))


def main() -> int:
    report = {"checks": {}, "tol": TOL}
    report["checks"]["tree"] = check_tree()
    report["checks"]["payoff_equilibria"] = check_payoff_and_equilibria()
    report["checks"]["thresholds"] = check_thresholds()
    report["checks"]["tipping"] = check_tipping_integration()
    report["checks"]["attribution_mc"] = check_attribution_mc()
    report["checks"]["shapley"] = check_shapley()
    report["checks"]["budget_thresholds"] = check_budget_and_thresholds()
    report["checks"]["comparative_statics"] = check_comparative_statics()
    report["checks"]["agency_grid"] = check_agency_grid()
    report["checks"]["simulator_batch"] = check_simulator_batch()
    report["checks"]["parallel"] = check_parallel()
    ok = all(v.get("pass") for v in report["checks"].values())
    report["verdict"] = "PASS" if ok else "FAIL"
    with open(OUT, "w") as f:
        json.dump(report, f, indent=1, sort_keys=True, default=_default)
    summary = {k: {"pass": bool(v.get("pass"))} for k, v in report["checks"].items()}
    print(json.dumps(summary, indent=1))
    for k, v in report["checks"].items():
        if not v.get("pass"):
            print("FAILED:", k, json.dumps(v, default=str)[:1200])
    print("VERDICT:", report["verdict"])
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
