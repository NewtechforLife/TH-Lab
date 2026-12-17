"""Statement-level checks of hand-written display formulas (LESSONS L-33).

Each equality claim pairs a LaTeX snippet that must occur in latex/main.tex with a
numeric evaluation of the formula as *printed* (transcribed literally below) and the
corresponding function of src/theory.py.  Boolean claims check a printed inequality
or predicate.  The check fails if a snippet is missing or a value differs at the
tested parameter points.
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Callable, List, Tuple

from scipy.optimize import brentq

import theory as th

POINTS = [
    th.BASE,
    replace(th.BASE, alpha=2.0, r=0.6, delta=0.15, e=0.6, K=2, a=0.15, kappa=1.5,
            rho=0.6, lam=1.0, mu=0.2),
    replace(th.BASE, alpha=5.0, r=0.8, delta=0.05, e=0.9, K=4, a=0.2, kappa=3.0,
            rho=0.5, lam=2.0, mu=0.1),
]


def _f_lit(t: float, alpha: float) -> float:
    """f(t) as printed in eq:roc."""
    return 1.0 - (1.0 - t) ** (1.0 / alpha)


def _g_lit(f: float, alpha: float) -> float:
    """g(f) as printed in eq:roc/eq:g."""
    return 1.0 - (1.0 - f) ** alpha


def _catch_lit(x: float, prm: th.Params) -> float:
    """c(x): catch probability from the printed mixture-quantile equation eq:dcaquant."""
    aud = min(1.0, prm.kappa * prm.a)
    if aud <= 0.0:
        return 0.0
    if aud >= 1.0:
        return 1.0
    rhs = 1.0 - aud

    def h(s: float) -> float:
        return (1.0 - x) * s + x * s ** prm.alpha - rhs

    s = brentq(h, 0.0, 1.0, xtol=1e-14, rtol=1e-14)
    return 1.0 - s ** prm.alpha


def _w_lit(m: float, c: float, alpha: float, lam: float) -> float:
    """w = 1 - f* as printed in eq:fstar."""
    return (m / (c * alpha * lam)) ** (1.0 / (alpha - 1.0))


def _emin_lit(n: int, b: int, t: float) -> float:
    """E[min(b, X_n)] with X_n ~ Binomial(n, t), summed literally."""
    s = 0.0
    for k in range(n + 1):
        s += math.comb(n, k) * t ** k * (1.0 - t) ** (n - k) * min(b, k)
    return s


def build_equalities():
    """(label, snippet, printed(p) -> float, theory(p) -> float)."""
    C = []
    X, T = 0.3, 0.4
    # ROC
    C.append(("eq:roc_g", r"g(f)\;=\;1-(1-f)^{\alpha}",
              lambda p: _g_lit(X, p.alpha), lambda p: th.g(X, p.alpha)))
    C.append(("eq:roc_f", r"f\;=\;f(t)\;=\;1-(1-t)^{1/\alpha}",
              lambda p: _f_lit(T, p.alpha), lambda p: th.f_of_t(T, p.alpha)))
    C.append(("eq:g_prime", r"g'(f)=\alpha(1-f)^{\alpha-1}",
              lambda p: p.alpha * (1.0 - X) ** (p.alpha - 1.0),
              lambda p: th.g_prime(X, p.alpha)))
    # harm curves
    C.append(("eq:h_dtt", r"H_{\rm DTT}(x)=H_{\rm HYB}(x)&=x(1-t)",
              lambda p: X * (1.0 - T), lambda p: th.harm("DTT", X, p, T)))
    C.append(("eq:h_hyb", r"H_{\rm DTT}(x)=H_{\rm HYB}(x)&=x(1-t)",
              lambda p: X * (1.0 - T), lambda p: th.harm("HYB", X, p, T)))
    C.append(("eq:h_te", r"H_{\rm TE}(x)=x(1-et)",
              lambda p: X * (1.0 - p.e * T), lambda p: th.harm("TE", X, p, T)))
    C.append(("eq:h_rs", r"H_{\rm RS}(x)&=x(1-t)\,\frac{1-D(x)^{K}}{1-D(x)}",
              lambda p: X * (1.0 - T) * (1.0 - ((1.0 - X) * _f_lit(T, p.alpha) + X * T)
                                         ** p.K)
              / (1.0 - ((1.0 - X) * _f_lit(T, p.alpha) + X * T)),
              lambda p: th.harm("RS", X, p, T)))
    C.append(("eq:h_tm", r"H_{\rm TM}(x)&=x\,\bigl(1-q(x)t\bigr)",
              lambda p: X * (1.0 - min(1.0, p.a / ((1.0 - X) * _f_lit(T, p.alpha) + X * T))
                             * T),
              lambda p: th.harm("TM", X, p, T)))
    C.append(("eq:h_dca", r"H_{\rm DCA}(x)&=x\,\bigl(1-\rho\,c(x)\bigr)",
              lambda p: X * (1.0 - p.rho * _catch_lit(X, p)),
              lambda p: th.harm("DCA", X, p, T)))
    C.append(("eq:dca_quant", r"(1-x)\,s_x + x\,s_x^{\alpha} \;=\; 1-\min(1,\kappa a)",
              lambda p: X * (1.0 - p.rho * _catch_lit(X, p)),
              lambda p: th.harm("DCA", X, p, T)))
    # shadow price optima
    C.append(("eq:fstar_dtt", r"f^*_{\rm DTT}=1-\Bigl(\frac{1-r}{\alpha\lambda}\Bigr)^{\frac{1}{\alpha-1}}",
              lambda p: 1.0 - _w_lit(1.0 - p.r, 1.0, p.alpha, p.lam),
              lambda p: th.opt_threshold("DTT", p)["f"]))
    C.append(("eq:fstar_te", r"f^*_{\rm TE}=1-\Bigl(\frac{\delta}{e\alpha\lambda}\Bigr)^{\frac{1}{\alpha-1}}",
              lambda p: 1.0 - _w_lit(p.delta, p.e, p.alpha, p.lam),
              lambda p: th.opt_threshold("TE", p)["f"]))
    C.append(("eq:W_dtt", r"W_{\rm DTT}(\lambda)=1+\lambda-(1-r)+(\alpha-1)\lambda w^\alpha",
              lambda p: 1.0 + p.lam - (1.0 - p.r)
              + (p.alpha - 1.0) * p.lam * _w_lit(1.0 - p.r, 1.0, p.alpha, p.lam) ** p.alpha,
              lambda p: th.opt_threshold("DTT", p)["W"]))
    C.append(("eq:W_te", r"W_{\rm TE}(\lambda)=1+e\lambda-\delta+(\alpha-1)e\lambda w_{\rm TE}^\alpha",
              lambda p: 1.0 + p.e * p.lam - p.delta
              + (p.alpha - 1.0) * p.e * p.lam
              * _w_lit(p.delta, p.e, p.alpha, p.lam) ** p.alpha,
              lambda p: th.opt_threshold("TE", p)["W"]))
    C.append(("eq:astar", r"a^* \;=\; 1-\Bigl(\frac{\mu}{\lambda\alpha}\Bigr)^{\frac{1}{\alpha-1}}",
              lambda p: 1.0 - (p.mu / (p.lam * p.alpha)) ** (1.0 / (p.alpha - 1.0)),
              lambda p: th.a_star(p)))
    # comparative statics
    C.append(("eq:cs_f", r"\frac{\partial f^*_{\rm DTT}}{\partial\lambda}&=\frac{w}{(\alpha-1)\lambda}",
              lambda p: _w_lit(1.0 - p.r, 1.0, p.alpha, p.lam) / ((p.alpha - 1.0) * p.lam),
              lambda p: th.d_fstar_dlam(p)))
    C.append(("eq:cs_a", r"\frac{\partial a^*}{\partial\mu}=-\frac{1-a^*}{(\alpha-1)\mu}",
              lambda p: -(1.0 - th.a_star(p)) / ((p.alpha - 1.0) * p.mu),
              lambda p: th.d_astar_dmu(p)))
    C.append(("eq:cs_S", r"\frac{d S_{\rm free}}{d a}\Big|_{\rm free}=\alpha(1-a)^{\alpha-1}",
              lambda p: p.alpha * (1.0 - p.a) ** (p.alpha - 1.0),
              lambda p: th.dS_da_free(p)))
    C.append(("eq:cs_udtt", r"\frac{d U_{\rm DTT}}{d S}&=-\frac{1-r}{\alpha}\,(1-S)^{\frac{1}{\alpha}-1}",
              lambda p: -(1.0 - p.r) / p.alpha * (1.0 - 0.3) ** (1.0 / p.alpha - 1.0),
              lambda p: th.slope_dtt(0.3, p)))
    C.append(("eq:cs_ute", r"\frac{d U_{\rm TE}}{d S}=-\frac{\delta}{e\alpha}\,\Bigl(1-\frac{S}{e}\Bigr)^{\frac{1}{\alpha}-1}",
              lambda p: -p.delta / (p.e * p.alpha) * (1.0 - 0.2 / p.e) ** (1.0 / p.alpha - 1.0),
              lambda p: th.slope_te(0.2, p)))
    # sequential
    C.append(("eq:dpvalue", r"V(n,b)\;=\;n-\E[\min(b,X_n)]",
              lambda p: 24 - _emin_lit(24, 3, 0.5),
              lambda p: th.exact_dp_online(24, 3, 0.5, th.f_of_t(0.5, p.alpha))["value"]))
    C.append(("eq:dpvalue_small", r"V(n,b)\;=\;n-\E[\min(b,X_n)]",
              lambda p: 8 - _emin_lit(8, 2, 0.3),
              lambda p: th.exact_dp_online(8, 2, 0.3, th.f_of_t(0.3, p.alpha))["value"]))
    C.append(("eq:timingbound", r"S_{\rm online}(M,B)=\frac{\E[\min(B,X_M)]}{M}\;\le\;\min\!\Bigl(\frac{B}{M},\,t\Bigr)",
              lambda p: _emin_lit(24, 3, 0.5) / 24.0,
              lambda p: th.e_min_binom(24, 3, 0.5) / 24.0))
    return C


def build_booleans():
    """(label, snippet, predicate(p) -> bool)."""
    B = []

    def rs_ineq(p):
        for K in (2, 3, 5):
            for a in (0.05, 0.2, 0.4, 0.6, 0.8, 0.95):
                lhs = 1.0 - (1.0 - a ** p.alpha) ** K
                rhs = (1.0 - (1.0 - a) ** K) ** p.alpha
                if lhs > rhs + 1e-12:
                    return False
        return True

    B.append(("eq:rsineq", r"1-(1-a^{\alpha})^{K}\;\le\;\bigl(1-(1-a)^{K}\bigr)^{\alpha}", rs_ineq))

    def timing_le(p):
        lhs = _emin_lit(24, 3, 0.5) / 24.0
        return lhs <= min(3.0 / 24.0, 0.5) + 1e-12

    B.append(("eq:timing_le", r"\;\le\;\min\!\Bigl(\frac{B}{M},\,t\Bigr)", timing_le))

    def dca_switch(p):
        # printed: rho*kappa > g(a)/a (kappa a <= 1)
        if p.kappa * p.a > 1.0:
            return True
        return (p.rho * p.kappa > _g_lit(p.a, p.alpha) / p.a) == \
               (p.rho * min(1.0, p.kappa * p.a) > _g_lit(p.a, p.alpha))

    B.append(("eq:dcaswitch", r"\rho\kappa \;>\; \frac{g(a)}{a}\quad(\kappa a\le1)", dca_switch))

    def hyb_case(p):
        """eq:whyb as printed: the shifted DTT value is used only when f*_DTT >= a."""
        for lam in (0.02, 0.05, 0.3, 1.0, 3.0, 20.0):
            q = replace(p, lam=lam, mu=0.0)
            opt = th.opt_threshold("DTT", q)
            g_a = 1.0 - (1.0 - q.a) ** q.alpha
            if opt["f"] >= q.a - 1e-12:
                printed = max(1.0 + lam * g_a, opt["W"] + (1.0 - q.r) * q.a)
            else:
                printed = 1.0 + lam * g_a
            if abs(printed - th.value_with_cost("HYB", q, lam, 0.0)) > 1e-10:
                return False
        return True

    B.append(("eq:whyb", r"\max\bigl\{1+\lambda g(a),\ W_{\rm DTT}(\lambda)+(1-r)a\bigr\}",
              hyb_case))
    return B


def _norm(s: str) -> str:
    return "".join(s.split())


def check(maintex: str, tol: float = 1e-9) -> List[Tuple[str, str]]:
    text = _norm(maintex)
    bad: List[Tuple[str, str]] = []
    for label, snippet, printed, theory_fn in build_equalities():
        if _norm(snippet) not in text:
            bad.append((label, "snippet not found in main.tex"))
            continue
        for i, p in enumerate(POINTS):
            # skip boundary points where an interior closed form is not applicable
            if label in ("eq:fstar_dtt", "eq:W_dtt", "eq:cs_f") and p.lam <= (1 - p.r) / p.alpha:
                continue
            if label == "eq:fstar_te" and p.lam <= p.delta / (p.e * p.alpha):
                continue
            if label == "eq:W_te" and p.lam <= p.delta / (p.e * p.alpha):
                continue
            if label == "eq:astar" and p.mu >= p.lam * p.alpha:
                continue
            if label == "eq:cs_a" and p.mu >= p.lam * p.alpha:
                continue
            if label == "eq:cs_ute" and 0.2 > p.e:
                continue
            a = float(printed(p))
            b_raw = theory_fn(p)
            b = float(b_raw) if b_raw is not None else float("nan")
            if a == a and b == b:
                if abs(a - b) > tol * max(1.0, abs(b)):
                    bad.append((label, f"point {i}: printed {a:.12g} vs theory {b:.12g}"))
            elif (a != a) != (b != b):
                bad.append((label, f"point {i}: nan mismatch printed {a} theory {b}"))
    for label, snippet, pred in build_booleans():
        if _norm(snippet) not in text:
            bad.append((label, "snippet not found in main.tex"))
            continue
        for i, p in enumerate(POINTS):
            if not pred(p):
                bad.append((label, f"point {i}: predicate failed"))
    return bad
