"""Statement-level checks of the hand-written display formulas (LESSONS L-33, L-37).

Each claim pairs a LaTeX snippet that must occur in latex/main.tex with a numeric evaluation of
the formula *as printed* (transcribed literally below) and the corresponding function of
src/theory.py. The check fails if a snippet is missing or the two values differ at the tested
parameter points, so a formula edited in the manuscript but not in the code (or the reverse)
fails the number audit.

Every claim is evaluated at three parameter points, at least one of which moves each parameter
off its baseline (LESSONS L-56).
"""

from __future__ import annotations

import math
from typing import Callable, List, Tuple

import theory as th
from theory import ChainParams, SearchParams

P0 = SearchParams(q=0.20, r=0.02, kappa=0.0, alpha_fp=0.0, phi=1.0, damage=4.0)
SEARCH_POINTS = [P0,
                 SearchParams(q=0.35, r=0.08, kappa=0.30, alpha_fp=0.10, phi=0.80, damage=1.5),
                 SearchParams(q=0.05, r=0.15, kappa=0.60, alpha_fp=0.25, phi=1.00, damage=7.0)]

C0 = (0.15, 0.05, 0.0, 0.0, 8)          # s, h, kappa, alpha_p, D
CHAIN_POINTS = [C0, (0.15, 0.05, 0.50, 0.00, 8), (0.30, 0.02, 0.70, 0.10, 12),
                (0.08, 0.12, 0.35, 0.20, 20)]


# ---------------------------------------------------------------------------
# literals transcribed from the manuscript
# ---------------------------------------------------------------------------
def _x(p: SearchParams) -> float:
    return 1.0 - p.r * (1.0 - p.kappa) * p.phi


def _y(p: SearchParams) -> float:
    return 1.0 - p.q * (1.0 - p.alpha_fp) - p.r * (1.0 - p.kappa) * p.phi


def _law_A(p: SearchParams, N: int) -> float:
    """eq:law: A = x^N - y^N."""
    return _x(p) ** N - _y(p) ** N


def _law_S(p: SearchParams, N: int) -> float:
    return _x(p) ** N


def _law_Z(p: SearchParams, N: int) -> float:
    return _y(p) ** N


def _star_lit(p: SearchParams) -> float:
    """eq:star: ln(rho)/ln(x/y) with rho = ln(y)/ln(x)."""
    return math.log(math.log(_y(p)) / math.log(_x(p))) / math.log(_x(p) / _y(p))


def _value_lit(p: SearchParams, N: int) -> float:
    """eq:value: (1+d)x^N - y^N - d."""
    return (1.0 + p.damage) * _x(p) ** N - _y(p) ** N - p.damage


def _dc_lit(p: SearchParams) -> float:
    """eq:dc: rho - 1."""
    return math.log(_y(p)) / math.log(_x(p)) - 1.0


def _nopt_lit(p: SearchParams) -> float:
    """eq:nopt: ln(rho/(1+d))/ln(x/y)."""
    rho = math.log(_y(p)) / math.log(_x(p))
    return math.log(rho / (1.0 + p.damage)) / math.log(_x(p) / _y(p))


def _chain_A_lit(s: float, h: float, kap: float, afp: float, D: int) -> float:
    """eq:chain, first part: s(1-alpha_p)(1-alpha^D)/(s+h)."""
    alpha = 1.0 - s - h
    return s * (1.0 - afp) * (1.0 - alpha ** D) / (s + h)


def _chain_H_lit(s: float, h: float, kap: float, afp: float, D: int) -> float:
    """'with a gate on every step': h(1-kappa)(1-alpha^D)/(s+h)."""
    alpha = 1.0 - s - h
    return h * (1.0 - kap) * (1.0 - alpha ** D) / (s + h)


def _mix_lit(s: float, h: float, kap: float, afp: float) -> float:
    """eq:mix: s(1-alpha_p)/(h(1-kappa))."""
    return s * (1.0 - afp) / (h * (1.0 - kap))


def _ceil_lit(s: float, h: float, kap: float) -> float:
    """eq:ceil: h(1-kappa)/(s+h)."""
    return h * (1.0 - kap) / (s + h)


def _front_lit(s: float, h: float, kap: float, D: int, G: int) -> float:
    """eq:front: h[(1-kappa)(1-alpha^G) + alpha^G(1-alpha^{D-G})]/(s+h)."""
    alpha = 1.0 - s - h
    return h * ((1.0 - kap) * (1.0 - alpha ** G) + alpha ** G * (1.0 - alpha ** (D - G))) / (s + h)


def _kreq_lit(s: float, h: float, sigma: float) -> float:
    """eq:kreq: max{0, 1 - sigma(s+h)/h}."""
    return max(0.0, 1.0 - sigma * (s + h) / h)


def _dcap_lit(s: float, h: float, kap: float, sigma: float) -> float:
    """eq:dcap: ln(1 - sigma/Hbar)/ln(alpha) with Hbar = h(1-kappa)/(s+h)."""
    alpha = 1.0 - s - h
    Hbar = h * (1.0 - kap) / (s + h)
    if sigma >= Hbar:
        return math.inf
    return math.log(1.0 - sigma / Hbar) / math.log(alpha)


def _eff_lit(p: SearchParams) -> Tuple[float, float]:
    """eq:eff: q_t = q(1-alpha_p), r_t = r(1-kappa)phi."""
    return p.q * (1.0 - p.alpha_fp), p.r * (1.0 - p.kappa) * p.phi


def _raw_lit(p: SearchParams, N: int) -> float:
    """definition of raw capability: 1-(1-q)^N."""
    return 1.0 - (1.0 - p.q) ** N


# ---------------------------------------------------------------------------
def build_equalities():
    """(label, snippet, printed(point) -> float, theory(point) -> float, kind)."""
    C = []
    C.append(("eq:eff", r"q_t=q\,(1-\alpha_p),\qquad r_t=r\,(1-\kappa)\,\phi",
              lambda p: _eff_lit(p)[0], lambda p: th.eff_rates(p)[0], "search"))
    C.append(("eq:law", r"A(N)=x^{N}-y^{N},\qquad S(N)=x^{N},\qquad Z(N)=y^{N}",
              lambda p: _law_A(p, 7), lambda p: th.deployed_correct(7, p), "search"))
    C.append(("eq:lawS", r"S(N)=x^{N}",
              lambda p: _law_S(p, 7), lambda p: th.deployed_safety(7, p), "search"))
    C.append(("eq:raw", r"R(N)=1-(1-q)^N",
              lambda p: _raw_lit(p, 9), lambda p: th.raw_capability(9, p.q), "search"))
    C.append(("eq:star", r"N^*=\frac{\ln\rho}{\ln(x/y)},\qquad \rho=\frac{\ln y}{\ln x}>1",
              _star_lit, th.n_star, "search"))
    C.append(("eq:value", r"U(N)=(1+d)\,x^{N}-y^{N}-d",
              lambda p: _value_lit(p, 6), lambda p: th.value(6, p), "search"))
    C.append(("eq:dc", r"d_c=\rho-1",
              _dc_lit, th.damage_critical, "search"))
    C.append(("eq:nopt", r"N^{\rm opt}=\frac{\ln\!\bigl(\rho/(1+d)\bigr)}{\ln(x/y)}",
              _nopt_lit, th.n_opt, "search_low_d"))
    C.append(("eq:chain", r"A(D)=s\,(1-\alpha_p)\,\frac{1-\alpha^{D}}{s+h}",
              lambda q: _chain_A_lit(*q), lambda q: th.chain_path(q[0], q[1], q[2], q[3], [], q[4])["A"],
              "chain"))
    C.append(("eq:chainH", r"H(D)=h(1-\kappa)(1-\alpha^{D})/(s+h)",
              lambda q: _chain_H_lit(*q),
              lambda q: th.chain_path(q[0], q[1], q[2], q[3], list(range(1, q[4] + 1)), q[4])["H"],
              "chain"))
    C.append(("eq:mix", r"\frac{A(D)}{H(D)}=\frac{s\,(1-\alpha_p)}{h\,(1-\kappa)}",
              lambda q: _mix_lit(*q[:4]), lambda q: th.mix_limit(q[0], q[1], q[2], q[3]),
              "chain"))
    C.append(("eq:ceil", r"\bar H(\kappa)=\frac{h(1-\kappa)}{s+h}",
              lambda q: _ceil_lit(*q[:3]), lambda q: th.harm_ceiling(q[0], q[1], q[2]), "chain"))
    C.append(("eq:front",
              r"H=h\,\frac{(1-\kappa)(1-\alpha^{G})+\alpha^{G}(1-\alpha^{D-G})}{s+h}",
              lambda q: _front_lit(q[0], q[1], q[2], q[4], 3),
              lambda q: th.chain_front(q[4], q[0], q[1], q[2], q[3], 3)["H"], "chain"))
    C.append(("eq:kreq",
              r"\kappa\ \ge\ \kappa_{\rm req}(\sigma)=\max\Bigl\{0,\ 1-\frac{\sigma(s+h)}{h}\Bigr\}",
              lambda q: _kreq_lit(q[0], q[1], 0.10),
              lambda q: th.kappa_required(q[0], q[1], 0.10), "chain"))
    C.append(("eq:dcap",
              r"D\ \le\ D_{\rm cap}(\sigma)=\frac{\ln\bigl(1-\sigma/\bar H(\kappa)\bigr)}{\ln\alpha}",
              lambda q: _dcap_lit(q[0], q[1], q[2], 0.05),
              lambda q: th.depth_cap(q[0], q[1], q[2], 0.05, q[3]), "chain"))
    return C


def _norm(s: str) -> str:
    return "".join(s.split())


def check(maintex: str, tol: float = 1e-9) -> List[Tuple[str, str]]:
    text = _norm(maintex)
    bad: List[Tuple[str, str]] = []
    for label, snippet, printed, theory_fn, kind in make_list():
        if _norm(snippet) not in text:
            bad.append((label, "snippet not found in main.tex"))
            continue
        if kind == "search":
            pts = SEARCH_POINTS
        elif kind == "search_low_d":
            pts = [SearchParams(q=0.20, r=0.02, damage=0.0),
                   SearchParams(q=0.35, r=0.08, kappa=0.30, alpha_fp=0.10, damage=1.5),
                   SearchParams(q=0.10, r=0.30, kappa=0.50, phi=0.9, damage=0.05)]
        else:
            pts = CHAIN_POINTS
        for i, p in enumerate(pts):
            a = float(printed(p))
            b = float(theory_fn(p))
            if not (a == a) or not (b == b):
                if (a != a) != (b != b):
                    bad.append((label, f"point {i}: nan mismatch"))
                continue
            if abs(a - b) > tol * max(1.0, abs(b)):
                bad.append((label, f"point {i}: printed {a:.12g} vs theory {b:.12g}"))
    return bad


def make_list():
    return build_equalities()
