"""Statement-level checks of the display formulas printed in latex/main.tex.

Each claim pairs a LaTeX snippet that must occur in the manuscript with a literal
transcription of the formula as printed and a route that evaluates it against
src/theory.py.  Every claim is evaluated at parameter points that keep its formula in
its stated regime and at least one point moves each parameter off its baseline
(LESSONS L-56).
"""

from __future__ import annotations

import math
import re
from typing import Callable, Dict, List, Tuple

from scipy.optimize import brentq

import theory as th
from theory import Params

P0 = th.BASE
POINTS = [th.BASE, th.ALT1, th.ALT2]


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _roots(c0: float, c2: float) -> List[float]:
    """Independent positive roots via brentq on artanh(x) - c0 x - c2 x^3."""
    f = lambda x: math.atanh(x) - c0 * x - c2 * x * x * x  # noqa: E731
    out = []
    xs = [1e-9 + (1 - 2e-9) * i / 2000 for i in range(2001)]
    for a, b in zip(xs[:-1], xs[1:]):
        if f(a) == 0.0:
            continue
        if (f(a) > 0) != (f(b) > 0):
            out.append(brentq(f, a, b, xtol=1e-15, rtol=1e-15))
    return out


def _high_root(c0: float, c2: float) -> float:
    r = _roots(c0, c2)
    return max(r)


# ------------------------------------------------------------------ literal forms
def lit_c0(Q: Params, d, e, c, b) -> float:
    return Q.beta * (1 - c) + Q.delta * (1 - d) * Q.nu0 - Q.eta - e * Q.chi


def lit_c2(Q: Params, d, e, c, b) -> float:
    return Q.delta * (1 - d) * (1 - b) * Q.nu2


def lit_fold_c0(x: float) -> float:
    return 1.5 * math.atanh(x) / x - 0.5 / (1 - x * x)


def lit_fold_c2(x: float) -> float:
    return (1.0 / (1 - x * x) - math.atanh(x) / x) / (2 * x * x)


def lit_h_tip(c0: float, c2: float) -> float:
    disc = (3 * c2 - c0) ** 2 - 12 * c2 * (1 - c0)
    u = ((3 * c2 - c0) - math.sqrt(disc)) / (6 * c2)
    m = math.sqrt(u)
    return math.atanh(m) - c0 * m - c2 * m ** 3


def lit_diversity(theta, Q: Params) -> float:
    ms = (Q.m_d, Q.m_e, Q.m_c, Q.m_b)
    return sum(1 - (1 - t) ** m for t, m in zip(theta, ms))


def lit_cost(theta, Q: Params) -> float:
    cs = (Q.c_d, Q.c_e, Q.c_c, Q.c_b)
    return sum(c * t for c, t in zip(cs, theta))


def lit_theta(lam, Q: Params):
    cs = (Q.c_d, Q.c_e, Q.c_c, Q.c_b)
    ms = (Q.m_d, Q.m_e, Q.m_c, Q.m_b)
    return [1 - (lam * c / m) ** (1 / (m - 1)) if lam * c < m else 0.0
            for c, m in zip(cs, ms)]


CLAIMS: List[Tuple[str, str, Callable[[Params], List[Tuple[float, float]]]]] = []


def claim(label: str, snippet: str):
    def deco(fn):
        CLAIMS.append((label, snippet, fn))
        return fn
    return deco


@claim("eq:gains",
       r"c_0=\beta(1-c)+\delta(1-d)\nu_0-\eta-e\chi,\qquad c_2=\delta(1-d)(1-b)\nu_2")
def _(Q: Params):
    vals = []
    for (d, e, c, b) in ((0.0, 0.0, 0.0, 0.0), (0.1, 0.05, 0.2, 0.3), (0.3, 0.1, 0.0, 0.5)):
        c0, c2 = th.gains(Q, d, e, c, b)
        vals.append((lit_c0(Q, d, e, c, b), c0))
        vals.append((lit_c2(Q, d, e, c, b), c2))
    return vals


@claim("eq:fixedpoint",
       r"m=\tanh\!\left(c_0\,m+c_2\,m^3\right)")
def _(Q: Params):
    c0, c2 = th.gains(Q)
    x = th.branches(c0, c2)["x_hi"]
    out = [(math.tanh(c0 * x + c2 * x ** 3), x)]
    r = _high_root(c0, c2)
    out.append((r, x))
    return out


@claim("eq:foldc0",
       r"c_0^{\rm sn}(x)=\frac{3}{2}\,\frac{\artanh x}{x}-\frac{1}{2(1-x^2)}")
def _(Q: Params):
    out = []
    for x in (0.3, 0.55, 0.7, 0.85):
        c0, _c2 = th.fold_from_x(x)
        out.append((lit_fold_c0(x), c0))
    return out


@claim("eq:foldc2",
       r"c_2^{\rm sn}(x)=\frac{1}{2x^2}\left(\frac{1}{1-x^2}-\frac{\artanh x}{x}\right)")
def _(Q: Params):
    out = []
    for x in (0.3, 0.55, 0.7, 0.85):
        _c0, c2 = th.fold_from_x(x)
        out.append((lit_fold_c2(x), c2))
    return out


@claim("eq:foldeq",
       r"(1-x^2)\left(c_0+3c_2x^2\right)=1")
def _(Q: Params):
    out = []
    for x in (0.4, 0.55, 0.7, 0.85):
        c0, c2 = th.fold_from_x(x)
        out.append((1.0, (1 - x * x) * (c0 + 3 * c2 * x * x)))
    return out


@claim("eq:suscept",
       r"\left.\frac{\partial m}{\partial h}\right|_{h=0}=\frac{1}{1-c_0}")
def _(Q: Params):
    out = []
    for c0 in (0.4, 0.7, 0.9):
        h = 1e-7
        mp = th.fixed_point_with_field(h, c0, 0.0)
        mm = th.fixed_point_with_field(-h, c0, 0.0)
        num = (mp - mm) / (2 * h)
        out.append((1.0 / (1.0 - c0), num))
    return out


@claim("eq:critfield",
       r"m=\left(\frac{h}{\tfrac{1}{3}-c_2}\right)^{1/3}\quad(c_0=1)")
def _(Q: Params):
    out = []
    for c2 in (0.0, 0.1, 0.25):
        h = 1e-12
        approx = (h / (1.0 / 3.0 - c2)) ** (1.0 / 3.0)
        f = lambda x: math.atanh(x) - x - c2 * x ** 3 - h  # noqa: E731
        m = brentq(f, approx * 0.5, approx * 1.5, xtol=1e-20, rtol=1e-15)
        out.append((approx, m))
    return out


@claim("eq:shock",
       r"\Delta_{\rm esc}=x_{\rm hi}-x_{\rm lo}")
def _(Q: Params):
    c0, c2 = th.gains(Q)
    r = _roots(c0, c2)
    return [(max(r) - min(r), th.escape_shock(c0, c2))]


@claim("eq:tipfield",
       r"m_a^2=\frac{(3c_2-c_0)-\sqrt{(3c_2-c_0)^2-12c_2(1-c_0)}}{6c_2},\qquad "
       r"h_{\rm tip}=\artanh(m_a)-c_0m_a-c_2m_a^3")
def _(Q: Params):
    c0, c2 = th.gains(Q)
    return [(lit_h_tip(c0, c2), th.tipping_field(c0, c2))]


@claim("eq:onset",
       r"e_{\rm on}=\frac{c_0-1}{\chi},\qquad c_{\rm on}=\frac{c_0-1}{\beta},\qquad "
       r"d_{\rm on}=1-\frac{1-\beta+\eta}{\delta\nu_0}")
def _(Q: Params):
    H = Q.with_(beta=0.60)
    c0 = th.c0_of(H)
    return [(th.onset_threshold(H, "e"), (c0 - 1.0) / H.chi),
            (th.onset_threshold(H, "c"), (c0 - 1.0) / H.beta),
            (th.onset_threshold(H, "d"),
             1.0 - (1.0 - H.beta + H.eta) / (H.delta * H.nu0))]


@claim("eq:lockec",
       r"e^\star=\frac{c_0-c_0^{\rm sn}(c_2)}{\chi},\qquad c^\star=\frac{c_0-c_0^{\rm sn}(c_2)}{\beta}")
def _(Q: Params):
    c0, c2 = th.gains(Q)
    f = th.fold_c0(c2)
    return [(th.lockin_threshold(Q, "e"), (c0 - f) / Q.chi),
            (th.lockin_threshold(Q, "c"), (c0 - f) / Q.beta)]


@claim("eq:lockb",
       r"b^\star=1-\frac{c_2^{\rm sn}(c_0)}{c_2}")
def _(Q: Params):
    c0, c2 = th.gains(Q)
    return [(th.lockin_threshold(Q, "b"), 1.0 - th.fold_c2(c0) / c2)]


@claim("eq:lockd",
       r"c_0(d)=c_0^{\rm sn}\!\left(c_2(d)\right)")
def _(Q: Params):
    td = th.lockin_threshold(Q, "d")
    c0d, c2d = th.gains(Q, d=td)
    return [(c0d, th.fold_c0(c2d))]


@claim("eq:combo",
       r"\chi e+\beta c\;\ge\;c_0-c_0^{\rm sn}(c_2)")
def _(Q: Params):
    c0, c2 = th.gains(Q)
    need = c0 - th.fold_c0(c2)
    out = []
    for e in (0.0, 0.03, 0.06):
        cstar = th.combined_linear_threshold(Q, "e", "c", e)
        out.append((need, Q.chi * e + Q.beta * cstar))
    return out


@claim("eq:diversity",
       r"D(\theta)=\sum_i\left[1-(1-\theta_i)^{m_i}\right]")
def _(Q: Params):
    theta = (0.25, 0.4, 0.6, 0.15)
    return [(lit_diversity(theta, Q), th.diversity(theta, Q))]


@claim("eq:kktcost",
       r"C(\theta)=\sum_i c_i\,\theta_i")
def _(Q: Params):
    theta = (0.25, 0.4, 0.6, 0.15)
    return [(lit_cost(theta, Q), th.diversity_cost(theta, Q))]


@claim("eq:kktfoc",
       r"m_i\,(1-\theta_i)^{m_i-1}=\lambda\,c_i")
def _(Q: Params):
    k = th.kkt_mix(Q.budget, Q)
    theta = k["theta"]
    lam = k["lam"]
    out = []
    for i, (t, c, m) in enumerate(zip(theta, (Q.c_d, Q.c_e, Q.c_c, Q.c_b),
                                      (Q.m_d, Q.m_e, Q.m_c, Q.m_b))):
        if 1e-9 < t < 1 - 1e-9:
            out.append((m * (1 - t) ** (m - 1), lam * c))
    return out


@claim("eq:kkttheta",
       r"\theta_i=1-\left(\frac{\lambda\,c_i}{m_i}\right)^{1/(m_i-1)}")
def _(Q: Params):
    lam = 1.7
    k = th.kkt_theta(lam, Q)
    lit = lit_theta(lam, Q)
    return [(a, b) for a, b in zip(lit, k)]


TOL = 1e-8


def status(maintex: str) -> Dict[str, object]:
    fails = []
    n = 0
    norm_tex = _norm(maintex)
    for label, snippet, fn in CLAIMS:
        n += 1
        if _norm(snippet) not in norm_tex:
            fails.append({"label": label, "detail": "snippet not found in main.tex"})
            continue
        for i, Q in enumerate(POINTS):
            try:
                pairs = fn(Q)
            except Exception as exc:                           # noqa: BLE001
                fails.append({"label": label, "detail": "point %d raised %r" % (i, exc)})
                break
            bad = [(a, b) for a, b in pairs if abs(a - b) > TOL * max(1.0, abs(a))]
            if bad:
                fails.append({"label": label, "detail": "point %d: %r" % (i, bad[:2])})
                break
    return {"n_claims": n, "n_fail": len(fails), "fails": fails}
