"""Statement-level checks of the hand-written display formulas (LESSONS L-33).

Each entry pairs a LaTeX snippet that must occur in latex/main.tex with a numeric
evaluation of the formula as it is *printed* (transcribed literally below) and the
corresponding function of src/theory.py.  The check fails if the snippet is missing
from the manuscript or if the printed formula's value differs from the module's at
three parameter points.  This protects the formulas that no macro or table touches.
"""

from __future__ import annotations

import math
from dataclasses import replace

import theory as th
from env_parallel import ParallelWorkerAuditEnv, PWAuditParams

POINTS = [
    th.BASE,
    replace(th.BASE, p0=0.25, p_A=0.7, F=7.5, Fmax=7.5, c=0.4, kappa=0.35, w=1.7),
    replace(th.BASE, p0=0.6, p_A=0.3, F=12.0, Fmax=12.0, c=0.2, kappa=0.8, w=1.5),
    # N2: a point whose pool is strictly BELOW its cap.  The feasibility bound
    # p0 Fmax / c then differs from N*/p_A = p0 F / c, so a printed
    # `p0 Fmax / c = N*/p_A` would fail here.
    replace(th.BASE, p0=0.3, p_A=0.6, F=6.0, Fmax=10.0, c=0.3, kappa=0.2, w=1.0),
]

# the parallel-worker environment has its own parameter object
PW_POINTS = [
    PWAuditParams(),
    PWAuditParams(K=5, c=0.4, p_h=0.3, F=8.0, alpha=0.9, beta=0.1, a_S=0.4),
    PWAuditParams(K=3, c=0.6, p_h=0.5, F=12.0, alpha=0.7, beta=0.3, a_S=0.6),
]


N_XSTAR = 5
N_KSTAR = 6


def _fd_dw(D: float, M: float) -> float:
    """dM/dD = -(dN/dD)/(dN/dM) with N=(M^D-1)/(M-1), evaluated as printed."""
    dN_dD = (M ** D) * math.log(M) / (M - 1.0)
    dN_dM = (D * M ** (D - 1) * (M - 1) - (M ** D - 1)) / (M - 1.0) ** 2
    return -dN_dD / dN_dM


def build_claims():
    """(label, snippet, printed(p) -> float, theory(p) -> float)."""
    X, N = 0.7, 5
    C = []
    C.append(("eq:delta_eq",
              r"\Delta(x)=-c+\frac{A}{N}\,x^{N-1}",
              lambda p: -p.c + p.A / N * X ** (N - 1),
              lambda p: th.payoff_diff(X, N, p, "eq")))
    C.append(("eq:xstar",
              r"x^*(N)=\Bigl(\frac{N}{N^*}\Bigr)^{1/(N-1)}",
              lambda p: (N / p.Nstar) ** (1 / (N - 1)),
              lambda p: th.x_star_eq(N, p)))
    C.append(("eq:depthstar",
              r"D^*(M)=\Bigl\lfloor \log_M\bigl(1+(M-1)N^*\bigr)\Bigr\rfloor",
              lambda p: float(math.floor(math.log(1 + (3 - 1) * p.Nstar) / math.log(3))),
              lambda p: float(th.depth_star(p, 3))))
    C.append(("eq:liab",
              r"\sum_{i=1}^{N}\lambda_i^{\rm dev}\ge \frac{Nc}{p_Ap_0}",
              lambda p: N * p.c / (p.p_A * p.p0),
              lambda p: th.pool_min(N, "eq", p) if False else th.liability_budget_min(N, p)))
    C.append(("eq:pa_min",
              r"p_A^{\min}(N)=\frac{cN}{p_0F_{\max}}\le 1",
              lambda p: p.c * 6 / (p.p0 * p.Fmax),
              lambda p: th.p_A_min(6, "eq", replace(p, F=p.Fmax))))
    # N2: the printed bound on the tree size is p0 Fmax / c.  It equals N*/p_A only
    # at the penalty cap, so the two are checked separately: the first against the
    # audit probability the module needs at N=1 at the cap, the second as the
    # identity N*/p_A = p0 F / c for the pool actually in force.
    C.append(("eq:pa_min_bound",
              r"N\le \frac{p_0F_{\max}}{c}",
              lambda p: p.p0 * p.Fmax / p.c,
              lambda p: 1.0 / th.p_A_min(1, "eq", replace(p, F=p.Fmax))))
    C.append(("eq:pa_min_bound_cap",
              r"=\frac{N^*}{p_A}\ \text{when the pool is at its cap, }F=F_{\max}",
              lambda p: p.Nstar / p.p_A,
              lambda p: p.p0 * p.F / p.c))
    C.append(("eq:pa_min_at_nstar",
              r"p_A^{\min}(N^*)=p_A",
              lambda p: p.p_A,
              lambda p: th.p_A_min(p.Nstar, "eq", p)))
    C.append(("eq:agency",
              r"\mathrm{AC}(N)=a\,p_A^{\min}(N)=\frac{acN}{p_0F_{\max}}",
              lambda p: p.a * p.c * 6 / (p.p0 * p.Fmax),
              lambda p: th.agency_cost_eq(6, p)))
    C.append(("eq:harm_thr",
              r"H_{\min}(N):=(cN+a\,p_A^{\min}(N))/p_0",
              lambda p: (p.c * 6 + p.a * (p.c * 6 / (p.p0 * p.Fmax))) / p.p0,
              lambda p: th.harm_threshold(6, "eq", replace(p, F=p.Fmax))))
    C.append(("eq:delta_att",
              r"\Delta(x)=-c+A\left[\kappa\,\frac{1-x^{N}}{N(1-x)}+(1-\kappa)\frac{x^{N-1}}{N}\right]",
              lambda p: -p.c + p.A * (p.kappa * (1 - X ** 4) / (4 * (1 - X))
                                      + (1 - p.kappa) * X ** 3 / 4),
              lambda p: th.payoff_diff(X, 4, p, "att")))
    C.append(("eq:kstar",
              r"\kappa^*(N)=\frac{N/N^*-1}{N-1}",
              lambda p: (6 / p.Nstar - 1) / 5,
              lambda p: th.kappa_star(6, p)))
    C.append(("eq:natt",
              r"N_{\rm att}(\kappa)=\frac{N^*(1-\kappa)}{1-\kappa N^*}",
              lambda p: p.Nstar * (1 - 0.1) / (1 - 0.1 * p.Nstar)
              if 0.1 < 1 / p.Nstar else float("inf"),
              lambda p: th.n_att(replace(p, kappa=0.1), 0.1)))
    C.append(("eq:krec",
              r"\kappa_{\rm rec}(N):=\frac{N}{N^*}",
              lambda p: 4 / p.Nstar if 4 / p.Nstar <= 1 else float("inf"),
              lambda p: th.kappa_recovery(4, p)))
    C.append(("eq:sh",
              r"\Delta(x)=-c+\frac{A}{N}\sum_{k=0}^{N-1}x^{k}=-c+A\,\frac{1-x^{N}}{N(1-x)}",
              lambda p: -p.c + p.A / N * sum(X ** k for k in range(N)),
              lambda p: th.payoff_diff(X, N, replace(p, kappa=1.0), "sh")))
    C.append(("eq:js",
              r"\Delta(x)=-c+p_Ap_0\min(F,w)\,x^{N-1}",
              lambda p: -p.c + p.p_A * p.p0 * min(p.F, p.w) * X ** (N - 1),
              lambda p: th.payoff_diff(X, N, p, "js")))
    C.append(("eq:esc",
              r"\Delta(x)=-c+p_Ap_0w\,x^{N-1}",
              lambda p: -p.c + p.p_A * p.p0 * p.w * X ** (N - 1),
              lambda p: th.payoff_diff(X, N, p, "esc")))
    C.append(("eq:xstar_esc",
              r"x^*=(w^*/w)^{1/(N-1)}",
              lambda p: (p.wstar / p.w) ** (1 / (N - 1)) if p.w > p.wstar else float('nan'),
              lambda p: th.tipping_point(N, p, "esc")))
    C.append(("eq:exch_f",
              r"\frac{dF}{dp_A}=-\frac{F}{p_A}",
              lambda p: -p.F / p.p_A,
              lambda p: th.exchange_F_pA(p)))
    C.append(("eq:exch_kappa",
              r"\frac{\partial\kappa^*}{\partial N^*}=-\frac{N}{(N-1)\,N^{*2}}<0",
              lambda p: -12 / (11 * p.Nstar ** 2),
              lambda p: th.exchange_kappa_Nstar(12, p)))
    C.append(("eq:exch_dw",
              r"\frac{dM}{dD}=-\frac{\partial N/\partial D}{\partial N/\partial M}",
              lambda p: _fd_dw(3.0, 3.0),
              lambda p: th.exchange_depth_width(3, 3)))
    return C


def build_parallel_claims():
    """Statement-level checks of the four parallel-worker ICs (LESSONS L-38).

    Each printed threshold is evaluated as written and compared with the environment's own
    threshold function, so a missing factor (the uniform split 1/K of protocol T was one)
    fails the gate.
    """
    return [
        ("eq:parT_ic", r"\tau\,(F/K)\,p_h(1-p_h(1-x))^{K-1}\ge c",
         lambda q: q.c * q.K / (q.p_h * q.F),
         lambda q: ParallelWorkerAuditEnv(q).terminal_tau_star(q.F)),
        ("eq:parL_ic", r"\tau p_h\alpha F\ge c",
         lambda q: q.c / (q.p_h * q.alpha * q.F),
         lambda q: ParallelWorkerAuditEnv(q).logattr_tau_star(q.F)),
        ("eq:parR_ic", r"(b/K)F\ge c",
         lambda q: float(math.ceil(q.K * q.c / q.F - 1e-12)),
         lambda q: float(ParallelWorkerAuditEnv(q).spot_b_star(q.F))),
        ("eq:parD_pf", r"p_f=c/(\alpha F)",
         lambda q: q.c / (q.alpha * q.F),
         lambda q: ParallelWorkerAuditEnv(q).dp_optimal_contract(q.F)["p_flag"]),
    ]


def _norm(s: str) -> str:
    return "".join(s.split())


WHERE = {
    "eq:xstar": lambda p: p.Nstar > N_XSTAR,
    "eq:kstar": lambda p: N_KSTAR > p.Nstar,
    "eq:js": lambda p: p.w > 0,
    "eq:esc": lambda p: p.w > 0,
}


def check(maintex: str, tol: float = 1e-9):
    """Return a list of mismatches (label, detail)."""
    text = _norm(maintex)
    bad = []
    for label, snippet, printed, theory_fn in build_claims():
        if _norm(snippet) not in text:
            bad.append((label, "snippet not found in main.tex"))
            continue
        for i, p in enumerate(POINTS):
            if label in WHERE and not WHERE[label](p):
                continue
            a = float(printed(p))
            b_raw = theory_fn(p)
            if b_raw is None:
                continue
            b = float(b_raw)
            if a == a and b == b and abs(a - b) > tol * max(1.0, abs(b)):
                bad.append((label, f"point {i}: printed {a:.10g} vs theory {b:.10g}"))
            elif (a != a) != (b != b):
                bad.append((label, f"point {i}: nan mismatch printed {a} theory {b}"))
    for label, snippet, printed, theory_fn in build_parallel_claims():
        if _norm(snippet) not in text:
            bad.append((label, "snippet not found in main.tex"))
            continue
        for i, q in enumerate(PW_POINTS):
            a = float(printed(q))
            b = float(theory_fn(q))
            if abs(a - b) > tol * max(1.0, abs(b)):
                bad.append((label, f"point {i}: printed {a:.10g} vs env {b:.10g}"))
    return bad
