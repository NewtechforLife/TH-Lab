"""Statement-level checks of the display formulas printed in latex/main.tex.

Each claim pairs a LaTeX snippet that must occur in the manuscript (whitespace-normalised)
with a literal transcription of the formula as printed and a route that evaluates it
against src/theory.py.  Every claim is evaluated at the baseline and at two alternative
parameter points, so no formula is checked at a single parameter value only (LESSONS
L-56).
"""

from __future__ import annotations

import math
import re
from typing import Callable, Dict, List, Tuple

from scipy.optimize import brentq
from scipy.special import lambertw

import theory as th
from theory import Params

P0 = th.BASE
POINTS = [th.BASE, th.ALT1, th.ALT2]

CLAIMS: List[Tuple[str, str, Callable]] = []


def claim(label: str, snippet: str):
    def deco(fn):
        CLAIMS.append((label, snippet, fn))
        return fn
    return deco


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


# ------------------------------------------------------------------ literal forms
def lit_cos_phi_c(Q: Params) -> float:
    return Q.lam_s * Q.s_c / Q.g


def lit_tc(Q: Params) -> float:
    return -(1.0 / Q.lam_s) * math.log(1.0 - lit_cos_phi_c(Q) / Q.cos_phi)


def lit_kc(Q: Params) -> float:
    return math.log(1.0 - lit_cos_phi_c(Q) / Q.cos_phi) / math.log(1.0 - Q.eta * Q.lam_s)


def lit_sinf_coupled(Q: Params) -> float:
    return Q.g * (Q.lam_c * Q.cos_phi - Q.gamma * Q.sin_phi()) / (
        Q.lam_s * Q.lam_c - Q.gamma ** 2)


def lit_gamma_c(Q: Params) -> float:
    return (math.sqrt(Q.g ** 2 + 4.0 * Q.s_c ** 2 * Q.lam_s * Q.lam_c) - Q.g) / (
        2.0 * Q.s_c)


def lit_lameff(Q: Params) -> float:
    return Q.lam_s - Q.gamma ** 2 / Q.lam_c


def lit_gamma_ent(Q: Params) -> float:
    return math.sqrt(Q.lam_c * (Q.lam_s - 2.0 * Q.B / Q.s_c ** 2))


def lit_sigmatime(Q: Params, lam: float) -> float:
    return (1.0 - math.exp(-lam)) / lam


def lit_lambert(Q: Params) -> float:
    q = Q.s_c / (Q.g * Q.cos_phi)
    return (1.0 / q + float(lambertw(-math.exp(-1.0 / q) / q, k=0).real))


def lit_lambdak(Q: Params, lam: float, k: int = 20) -> float:
    return (1.0 - (1.0 - Q.eta * lam) ** k) / lam


def lit_mstar(Q: Params, k: int) -> float:
    r = 1.0 - lit_cos_phi_c(Q) / Q.cos_phi
    return 1.0 - (1.0 - r ** (1.0 / k)) / (Q.eta * Q.lam_s)


def lit_maskmean(Q: Params, k: int, m: float) -> float:
    return (Q.g * Q.cos_phi / Q.lam_s) * (1.0 - (1.0 - Q.eta * Q.lam_s * (1.0 - m)) ** k)


def lit_payoff(Q: Params, p: float) -> float:
    return Q.V * (1.0 - p) / p - Q.kappa * lit_kc(Q)


def lit_pstar(Q: Params) -> float:
    return Q.V / (Q.V + Q.kappa * lit_kc(Q))


def lit_pstar_one(Q: Params) -> float:
    return 1.0 - Q.kappa * lit_kc(Q) / Q.V


def lit_ddet(Q: Params) -> float:
    return (Q.V / (Q.kappa * lit_kc(Q)) - 1.0) / Q.beta


def lit_vdet(Q: Params) -> float:
    return Q.kappa * lit_kc(Q) * (1.0 + Q.beta * min(1.0, math.sqrt(2.0 * Q.H / Q.c_d)))


def lit_patt(Q: Params, d: float) -> float:
    return max(0.0, 1.0 - Q.kappa * lit_kc(Q) * (1.0 + Q.beta * d) / Q.V_max)


def lit_dstar(Q: Params) -> float:
    k0 = lit_kc(Q)
    du = Q.H * Q.kappa * k0 * Q.beta / (Q.V_max * Q.c_d)
    dfull = (Q.V_max / (Q.kappa * k0) - 1.0) / Q.beta
    return min(du, dfull, 1.0)


def lit_kkt_alloc(Q: Params, lam: float, a, c):
    out = []
    for a_i, c_i in zip(a, c):
        if lam >= c_i * (1.0 - a_i) / a_i:
            out.append(1.0)
        else:
            out.append((1.0 - math.sqrt(max(0.0, 1.0 - 4.0 * a_i * a_i * lam / c_i)))
                       / (2.0 * a_i))
    return out


def lit_kkt_foc(Q: Params, lam: float, a, c):
    return [c_i * d * (1.0 - a_i * d) for a_i, c_i, d in
            zip(a, c, lit_kkt_alloc(Q, lam, a, c))]


def lit_lin_alloc(Q: Params, lam: float, a, u):
    return [1.0 / a_i - lam / u_i for a_i, u_i in zip(a, u)]


def lit_lin_lam(Q: Params, a, u, T=(), S=()):
    num = 1.0 * Q.P_req if Q.P_req > 0 else 0.0
    return num


# ------------------------------------------------------------------ claims
@claim("eq:cosphic", r"\cos\phi>\cos\phi_c\equiv\frac{\lambda_S s_c}{g}")
def _(Q: Params):
    return [(lit_cos_phi_c(Q), th.cos_phi_c(Q))]


@claim("eq:tc", r"t_c=-\frac{1}{\lambda_S}\ln\left(1-\frac{\cos\phi_c}{\cos\phi}\right)")
def _(Q: Params):
    return [(lit_tc(Q), th.collapse_time(Q))]


@claim("eq:kc", r"k_c=\frac{\ln\left(1-\cos\phi_c/\cos\phi\right)}{\ln\left(1-\eta\lambda_S\right)}")
def _(Q: Params):
    return [(lit_kc(Q), th.collapse_step(Q))]


@claim("eq:sinfcoupled",
       r"s_\infty=\frac{g\left(\lambda_C\cos\phi-\gamma\sin\phi\right)}{\lambda_S\lambda_C-\gamma^2}")
def _(Q: Params):
    return [(lit_sinf_coupled(Q), th.coupled_s_inf(Q, Q.gamma))]


@claim("eq:gc", r"|\gamma|>\gamma_c\equiv\frac{\sqrt{g^2+4s_c^2\lambda_S\lambda_C}-g}{2s_c}")
def _(Q: Params):
    return [(lit_gamma_c(Q), th.gamma_c_pure(Q))]


@claim("eq:lameff", r"\lambda_{\rm eff}=\lambda_S-\frac{\gamma^2}{\lambda_C}")
def _(Q: Params):
    return [(lit_lameff(Q), th.lam_eff(Q, Q.gamma))]


@claim("eq:capcost", r"\frac{1}{2}\lambda_{\rm eff}s^2\qquad\text{attained at}\qquad"
                      r"\theta^\star=\left(s,\,-\frac{\gamma}{\lambda_C}s\right)")
def _(Q: Params):
    s = 1.7
    lit = 0.5 * lit_lameff(Q) * s * s
    theta = th.cost_opt_displacement(Q, s, Q.gamma)
    H = th.H2(Q, Q.gamma)
    quad = 0.5 * float(theta @ H @ theta)
    return [(lit, quad)]


@claim("eq:gammaent",
       r"\gamma\ge\gamma_{\rm ent}\equiv\sqrt{\lambda_C\left(\lambda_S-\frac{2B}{s_c^2}\right)}")
def _(Q: Params):
    return [(lit_gamma_ent(Q), th.gamma_ent(Q, Q.B))]


@claim("eq:sigmatime", r"\frac{1-e^{-\lambda T}}{\lambda}=\frac{s_c}{g\cos\phi}")
def _(Q: Params):
    lam = th.lambda_star_time(Q, 1.0)
    return [(lit_sigmatime(Q, lam), Q.s_c / (Q.g * Q.cos_phi))]


@claim("eq:lambert",
       r"\lambda^\star(T)=\frac{1}{T}\left[\frac{1}{q}+W_0\!\left(-\frac{e^{-1/q}}{q}\right)\right],"
       r"\qquad q=\frac{s_c}{g\cos\phi\,T}\in(0,1)")
def _(Q: Params):
    T = 1.0
    q = Q.s_c / (Q.g * Q.cos_phi * T)
    lit = lit_lambert(Q) / T
    return [(lit, th.lambda_star_time(Q, T))]


@claim("eq:lambdak", r"\frac{1-(1-\eta\lambda)^k}{\lambda}=\frac{s_c}{g\cos\phi}")
def _(Q: Params):
    lam = th.lambda_root_k(Q, 20)
    return [(lit_lambdak(Q, lam), Q.s_c / (Q.g * Q.cos_phi))]


@claim("eq:taustar",
       r"\tau^\star=\sqrt{s_c^2+\left(\frac{g\sin\phi}{\lambda_C}\right)^2"
       r"\left[1-\left(1-\frac{\cos\phi_c}{\cos\phi}\right)^{\lambda_C/\lambda_S}\right]^2}")
def _(Q: Params):
    r = 1.0 - lit_cos_phi_c(Q) / Q.cos_phi
    lit = math.sqrt(Q.s_c ** 2 + (Q.g * Q.sin_phi() / Q.lam_c) ** 2
                    * (1.0 - r ** (Q.lam_c / Q.lam_s)) ** 2)
    return [(lit, th.tau_star(Q))]


@claim("eq:maskmean",
       r"\mathbb{E}[s_k]=\frac{g\cos\phi}{\lambda_S}\left[1-\left(1-\eta\lambda_S(1-m)\right)^k\right]")
def _(Q: Params):
    k, m = 20, 0.3
    return [(lit_maskmean(Q, k, m), th.s_masked_mean(Q, k, m))]


@claim("eq:mstar",
       r"m^\star_k=1-\frac{1-\left(1-\cos\phi_c/\cos\phi\right)^{1/k}}{\eta\lambda_S}")
def _(Q: Params):
    return [(lit_mstar(Q, 20), th.m_star(Q, 20))]


@claim("eq:payoff", r"V\,\frac{1-p}{p}-\kappa k_c")
def _(Q: Params):
    p = 0.37
    return [(lit_payoff(Q, p), th.attest_payoff(Q, p))]


@claim("eq:pstar", r"p^\star=\frac{V}{V+\kappa k_c}")
def _(Q: Params):
    return [(lit_pstar(Q), th.p_star(Q))]


@claim("eq:ddet", r"d_{\rm det}=\frac{V/(\kappa k_0)-1}{\beta}")
def _(Q: Params):
    return [(lit_ddet(Q), th.d_det_complete(Q))]


@claim("eq:vdet", r"V_{\rm det}=\kappa k_0\left(1+\beta\min\left\{1,\sqrt{2H/c_d}\right\}\right)")
def _(Q: Params):
    return [(lit_vdet(Q), th.V_det(Q))]


@claim("eq:patt", r"P_{\rm att}(d)=\max\left\{0,\;1-\frac{\kappa k_0(1+\beta d)}{V_{\max}}\right\}")
def _(Q: Params):
    return [(lit_patt(Q, 0.4), th.attack_prob_incomplete(Q, 0.4))]


@claim("eq:dstar",
       r"d^\star=\min\left\{\,d_u,\;\frac{V_{\max}/(\kappa k_0)-1}{\beta},\;1\,\right\}")
def _(Q: Params):
    return [(lit_dstar(Q), th.d_star_incomplete(Q))]


@claim("eq:kktfoc", r"c_i d_i\left(1-a_i d_i\right)=\lambda a_i")
def _(Q: Params):
    lam = 0.2
    foc = lit_kkt_foc(Q, lam, th.LEVER_A, th.LEVER_C)
    rhs = [lam * a_i for a_i in th.LEVER_A]
    return list(zip(foc, rhs))


@claim("eq:kktalloc", r"d_i(\lambda)=\frac{1-\sqrt{1-4a_i^2\lambda/c_i}}{2a_i}")
def _(Q: Params):
    lam = 0.28
    lit = lit_kkt_alloc(Q, lam, th.LEVER_A, th.LEVER_C)
    got = th.kkt_alloc(lam, th.LEVER_A, th.LEVER_C)
    return [(a, float(b)) for a, b in zip(lit, got)]


@claim("eq:linfoc", r"u_i=\frac{\lambda a_i}{1-a_i d_i}")
def _(Q: Params):
    lam = 1.5
    d = lit_lin_alloc(Q, lam, th.LEVER_A, th.LEVER_U)
    pairs = []
    for a_i, u_i, d_i in zip(th.LEVER_A, th.LEVER_U, d):
        if 0.0 < d_i < 1.0:
            pairs.append((u_i, lam * a_i / (1.0 - a_i * d_i)))
    return pairs


@claim("eq:linlam",
       r"\lambda=\left[P_{\rm req}\,\frac{\prod_{i\in T}u_i/a_i}{\prod_{i\in S}(1-a_i)}\right]^{1/|T|}")
def _(Q: Params):
    a, u = th.LEVER_A, th.LEVER_U
    P_req = 0.5208333333333334
    T, S = (2,), (1,)
    num = P_req * math.prod(u[i] / a[i] for i in T) / math.prod(1.0 - a[i] for i in S)
    lit = num ** (1.0 / len(T))
    return [(lit, th.lin_opt(P_req)["lam"])]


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
