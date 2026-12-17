"""Statement-level checks of hand-written display formulas (LESSONS L-33, L-37).

Each claim pairs a LaTeX snippet that must occur in latex/main.tex with a numeric evaluation
of the formula *as printed* (transcribed literally below) and the corresponding function of
src/theory.py. The check fails if a snippet is missing or the two values differ at the tested
parameter points, so a formula edited in the manuscript but not in the code (or the reverse)
fails the number audit.
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Callable, List, Tuple

import theory as th
from theory import DataParams, SelfModParams

D0 = DataParams(m=100, p=0.20, sig2=1.0, v0=1.0)
S0 = SelfModParams(delta=0.50, s=1.0, a=1.0, b=0.0, sigma=1.0, tau=0.0, v=0.0,
                   sigma_e=1.0, tau_e=0.0, kappa=0.05, L0=1.0, rounds=40)

DATA_POINTS = [D0, replace(D0, m=40, p=0.0), replace(D0, m=250, p=0.6, sig2=2.0)]
SM_POINTS = [S0, replace(S0, delta=0.8, sigma=0.5, tau=-0.5),
             replace(S0, delta=-0.3, a=-1.0, sigma=2.0, tau=0.2)]


# ---------------------------------------------------------------------------
# literals transcribed from the manuscript
# ---------------------------------------------------------------------------
def _batch_lit(d: DataParams, v: float) -> float:
    """eq:batch: (1-1/m)[(1-p)v + p sigma^2]."""
    return (1.0 - 1.0 / d.m) * ((1.0 - d.p) * v + d.p * d.sig2)


def _floor_lit(d: DataParams) -> float:
    """eq:floor: p(1-1/m) / (p + (1-p)/m)."""
    return d.p * (1.0 - 1.0 / d.m) / (d.p + (1.0 - d.p) / d.m)


def _pmin_lit(eps: float, m: int) -> float:
    """eq:pmin: (1-eps) / ((m-1) eps)."""
    return (1.0 - eps) / ((m - 1) * eps)


def _rho_lit(p: SelfModParams) -> float:
    """eq:rho: a s / sqrt(a^2 s^2 + sigma^2)."""
    return p.a * p.s / math.sqrt(p.a * p.a * p.s * p.s + p.sigma * p.sigma)


def _beta_lit(p: SelfModParams, delta: float) -> float:
    """beta inside eq:g: (tau - b - a delta)/sqrt(V)."""
    V = p.a * p.a * p.s * p.s + p.sigma * p.sigma
    return (p.tau - p.b - p.a * delta) / math.sqrt(V)


def _g_lit(p: SelfModParams, delta: float) -> float:
    """eq:g: delta (1 - Phi(beta)) + rho s phi(beta)."""
    be = _beta_lit(p, delta)
    return delta * (1.0 - th.Phi(be)) + _rho_lit(p) * p.s * th.phi(be)


def _e1_lit(p: SelfModParams, delta: float) -> float:
    """eq:e1: delta (1-Phi(beta)) + c phi(beta) with c = rho s."""
    be = _beta_lit(p, delta)
    c = _rho_lit(p) * p.s
    return delta * (1.0 - th.Phi(be)) + c * th.phi(be)


def _e2_lit(p: SelfModParams, delta: float) -> float:
    """eq:e2: (1-Phi)(delta^2+s^2) + 2 delta c phi + c^2 beta phi."""
    be = _beta_lit(p, delta)
    c = _rho_lit(p) * p.s
    return ((1.0 - th.Phi(be)) * (delta * delta + p.s * p.s)
            + 2.0 * delta * c * th.phi(be) + c * c * be * th.phi(be))


def _mgf_lit(p: SelfModParams, delta: float, theta: float) -> float:
    """eq:mgf: exp(theta delta + theta^2 s^2/2)(1 - Phi(beta - theta c))."""
    be = _beta_lit(p, delta) - theta * _rho_lit(p) * p.s
    return math.exp(theta * delta + 0.5 * theta * theta * p.s * p.s) * (1.0 - th.Phi(be))


def _betastar_lit(p: SelfModParams, delta: float) -> float:
    """eq:betastar: -delta/(rho s)."""
    return -delta / (_rho_lit(p) * p.s)


def _gstar_lit(p: SelfModParams, delta: float) -> float:
    """eq:betastar second half: delta (1-Phi(beta*)) + rho s phi(beta*)."""
    be = _betastar_lit(p, delta)
    return delta * (1.0 - th.Phi(be)) + _rho_lit(p) * p.s * th.phi(be)


def _tauc_lit(p: SelfModParams, delta: float) -> float:
    """eq:tauc: tau_c = b + a delta + beta_c sqrt(V) with lambda(beta_c) = -delta/(rho s)."""
    c = -delta / (_rho_lit(p) * p.s)
    be = th.mills_inverse(c)
    V = p.a * p.a * p.s * p.s + p.sigma * p.sigma
    return p.b + p.a * delta + be * math.sqrt(V)


def _G_lit(p: SelfModParams, delta: float) -> float:
    """eq:Gclosed, typed from the manuscript."""
    be = _beta_lit(p, delta)
    V = p.a * p.a * p.s * p.s + p.sigma * p.sigma
    c1 = (p.tau - p.b) / p.a
    c2 = math.sqrt(V) / p.a
    A1 = be * (1.0 - th.Phi(be)) - th.phi(be)
    A2 = 0.5 * be * be * (1.0 - th.Phi(be)) + 0.5 * (th.Phi(be) - be * th.phi(be))
    return (p.s * p.s - (p.s / _rho_lit(p)) * (c1 * A1 - c2 * A2 + _rho_lit(p) * p.s * th.Phi(be))
            - V / (2.0 * p.a * p.a))


def _ceiling_lit(p: SelfModParams) -> float:
    """eq:ceiling: G(delta0)/kappa + g(delta0)/2."""
    return _G_lit(p, p.delta) / p.kappa + 0.5 * _g_lit(p, p.delta)


def _vstar_lit(p: SelfModParams, delta: float) -> float:
    """eq:vstar: -g/(g_e - g)."""
    g = _g_lit(p, delta)
    ge = _g_ext_lit(p, delta)
    return -g / (ge - g)


def _g_ext_lit(p: SelfModParams, delta: float) -> float:
    """Auditor drift: same form with a=1, b=0, sigma=sigma_e."""
    be = (p.tau_e - delta) / math.sqrt(p.s * p.s + p.sigma_e * p.sigma_e)
    return (delta * (1.0 - th.Phi(be))
            + p.s / math.sqrt(p.s * p.s + p.sigma_e * p.sigma_e) * p.s * th.phi(be))


def _ceilv_lit(p: SelfModParams, v: float = 0.5) -> float:
    """eq:ceilv: G_v(delta0)/(kappa (1-v)) + g_v(delta0)/2 at v = 1/2."""

    Gv = (1.0 - v) * _G_lit(p, p.delta) + v * _G_lit(replace(p, a=1.0, b=0.0,
                                                            sigma=p.sigma_e, tau=p.tau_e),
                                                     p.delta)
    gv = (1.0 - v) * _g_lit(p, p.delta) + v * _g_ext_lit(p, p.delta)
    return Gv / (p.kappa * (1.0 - v)) + 0.5 * gv


def _peff_lit(p: float, v: float, kd: float) -> float:
    """eq:peff: p + (1-p) v kappa_det."""
    return p + (1.0 - p) * v * kd


def _vmin_lit(p: float, m: int, eps: float, kd: float) -> float:
    """eq:vmin: (p_min(eps) - p) / ((1-p) kappa_det)."""
    return (_pmin_lit(eps, m) - p) / ((1.0 - p) * kd)


def _accum_lit(N_r: int, m_s: int, v_past: List[float], t: int) -> float:
    """eq:accum: (1-1/m_t)(N_r sigma^2 + m_s sum_{i<t} v_i)/m_t."""
    m_t = N_r + t * m_s
    return (1.0 - 1.0 / m_t) * (N_r * 1.0 + m_s * sum(v_past[:t])) / m_t


# ---------------------------------------------------------------------------
def build_equalities():
    """(label, snippet, printed(point) -> float, theory(point) -> float, kind)."""
    C = []
    # data loop
    C.append(("eq:batch", r"\mathbb{E}[V_{t+1}\mid v_t]=\Bigl(1-\frac1m\Bigr)"
               r"\bigl[(1-p)v_t+p\sigma^2\bigr]",
               lambda d: _batch_lit(d, 0.64), lambda d: th.v_path(d.m, d.p, 2, d.sig2, 0.64)[1],
               "data"))
    C.append(("eq:floor", r"\frac{v^*}{\sigma^2}=\frac{p(1-1/m)}{p+(1-p)/m}",
               _floor_lit, lambda d: th.v_ratio(d.m, d.p), "data"))
    C.append(("eq:pmin", r"p_{\min}(\varepsilon)=\frac{1-\varepsilon}{(m-1)\varepsilon}",
               lambda d: _pmin_lit(0.1, d.m), lambda d: th.p_min(0.1, d.m), "data"))
    C.append(("eq:peff", r"p_{\rm eff}=p+(1-p)v\kappa_{\rm det}",
               lambda d: _peff_lit(0.05, 0.5, 0.8),
               lambda d: th.p_effective(0.05, 0.5, 0.8), "data"))
    C.append(("eq:vmin", r"v^*=\frac{p_{\min}(\varepsilon)-p}{(1-p)\kappa_{\rm det}}",
               lambda d: _vmin_lit(0.05, d.m, 0.05, 0.8),
               lambda d: th.gate_v_min(d.m, 0.05, 0.05, 0.8), "data"))
    C.append(("eq:accum", r"v_t=\frac{1-1/m_t}{m_t}\Bigl(N_r\sigma^2+m_s\sum_{i<t}v_i\Bigr)",
               lambda d: _accum_lit(100, 50, th.accum_weights(100, 50, 4)[1], 3),
               lambda d: th.accum_weights(100, 50, 4)[1][3], "data"))
    # self-modification loop
    C.append(("eq:rho", r"\rho=\frac{as}{\sqrt{a^2s^2+\sigma^2}}",
               _rho_lit, th.rho_of, "sm"))
    C.append(("eq:g", r"g(\delta)=\delta\bigl(1-\Phi(\beta)\bigr)+\rho s\,\varphi(\beta)",
               lambda p: _g_lit(p, 0.4), lambda p: th.g(p, 0.4), "sm_point"))
    C.append(("eq:e1", r"\mathbb{E}[\Delta\,\mathbf{1}\{Y>\tau\}]&=\delta\,(1-\Phi(\beta))"
               r"+c\,\varphi(\beta)",
               lambda p: _e1_lit(p, 0.4), lambda p: th.g(p, 0.4), "sm_point"))
    C.append(("eq:e2", r"\mathbb{E}[\Delta^2\mathbf{1}\{Y>\tau\}]&=(1-\Phi(\beta))"
               r"(\delta^2+s^2)+2\delta c\,\varphi(\beta)+c^2\beta\varphi(\beta)",
               lambda p: _e2_lit(p, 0.4), lambda p: th.E_delta2(p, 0.4), "sm_point"))
    C.append(("eq:betastar", r"\beta^*=-\frac{\delta}{\rho s}",
               lambda p: _betastar_lit(p, 0.4), lambda p: th.beta_star(p, 0.4), "sm_point"))
    C.append(("eq:tauc", r"\tau_c=b+a\delta+\beta_c\sqrt V",
               lambda p: _tauc_lit(p, 0.4), lambda p: th.tau_crossing(p, 0.4), "sm_point"))
    C.append(("eq:Gclosed", r"G(\delta)=s^2-\frac{s}{\rho}\Bigl[c_1A_1(\beta)-c_2A_2(\beta)",
               lambda p: _G_lit(p, p.delta), lambda p: th.G_antiderivative(p, p.delta), "sm"))
    C.append(("eq:ceiling", r"A(\infty)=\frac{G(\delta_0)}{\kappa}+\frac{g(\delta_0)}{2}+O(\kappa^2)",
               _ceiling_lit, th.ceiling, "sm"))
    C.append(("eq:vstar", r"v^*=\frac{-g}{g_e-g}",
               lambda p: _vstar_lit(p, p.delta),
               lambda p: th.v_star(replace(p, a=-1.0), p.delta), "sm_neg"))
    C.append(("eq:ceilv", r"A_v(\infty)=\frac{G_v(\delta_0)}{\kappa(1-v)}+\frac{g_v(\delta_0)}{2}+O(\kappa^2)",
               _ceilv_lit, lambda p: th.ceiling_v(replace(p, v=0.5)), "sm_half"))
    return C


def _norm(s: str) -> str:
    return "".join(s.split())


def check(maintex: str, tol: float = 1e-9) -> List[Tuple[str, str]]:
    text = _norm(maintex)
    bad: List[Tuple[str, str]] = []
    for label, snippet, printed, theory_fn, kind in build_equalities():
        if _norm(snippet) not in text:
            bad.append((label, "snippet not found in main.tex"))
            continue
        if kind == "data":
            pts = DATA_POINTS
        elif kind == "sm":
            # the third point moves s off 1: the printed constant is V/(2 a^2), not V/(2 a^2 s)
            pts = [S0, replace(S0, sigma=0.5),
                   replace(S0, s=1.5, sigma=0.7, b=0.2, tau=0.3)]
        elif kind == "sm_neg":
            pts = [replace(S0, a=-1.0, delta=0.5)]
        elif kind == "sm_half":
            pts = [replace(S0, sigma=0.5)]
        else:
            pts = SM_POINTS
        for i, p in enumerate(pts):
            if label in ("eq:tauc", "eq:vstar") and th.rho_of(p) >= 0.0:
                continue
            a = float(printed(p))
            b = float(theory_fn(p))
            if b != b or a != a:
                if (a != a) != (b != b):
                    bad.append((label, f"point {i}: nan mismatch"))
                continue
            if abs(a - b) > tol * max(1.0, abs(b)):
                bad.append((label, f"point {i}: printed {a:.12g} vs theory {b:.12g}"))
    return bad
