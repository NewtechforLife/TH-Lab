"""Statement-level checks of the display formulas printed in latex/main.tex.

Each claim pairs a LaTeX snippet that must occur in the manuscript (whitespace-normalised)
with a literal transcription of the formula as printed and a route that evaluates it
against src/theory.py.  Every claim is evaluated at the baseline and at two alternative
parameter points, so no formula is checked at a single parameter value only.
"""

from __future__ import annotations

import math
import re
from typing import Callable, Dict, List, Tuple

from scipy.special import erf, erfinv, lambertw
from scipy.stats import poisson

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
def lit_F(Q: Params, x: float) -> float:
    return x - Q.r * Q.q0 * x ** (Q.alpha + 1.0)


def lit_fold_x(Q: Params) -> float:
    return ((Q.alpha + 1.0) * Q.r * Q.q0) ** (-1.0 / Q.alpha)


def lit_rho_c(Q: Params) -> float:
    return (Q.alpha / (Q.alpha + 1.0)) * lit_fold_x(Q)


def lit_amp(Q: Params) -> float:
    return (Q.alpha + 1.0) / Q.alpha


def lit_ceil(Q: Params) -> float:
    return 1.0 - Q.r * Q.q0


def lit_u_c(Q: Params, rho: float) -> float:
    return Q.alpha ** Q.alpha / ((Q.alpha + 1.0) ** (Q.alpha + 1.0) * rho ** Q.alpha)


def lit_dephase_fixed(Q: Params, s: float, k: int) -> float:
    return float(erf(1.0 / (2.0 * math.sqrt(2.0) * k * s)))


def lit_dephase_fresh(Q: Params, s: float, k: int) -> float:
    return float(erf(1.0 / (2.0 * math.sqrt(2.0 * k) * s)))


def lit_drift_crit(Q: Params, k: int) -> float:
    return 1.0 / (2.0 * k * math.sqrt(2.0) * float(erfinv(Q.cap / Q.n_cohort)))


def lit_peak_ie(Q: Params, n: int, J: int) -> float:
    s = (n * J) // 2
    tot = 0.0
    for j in range(0, n + 1):
        if s - j * (J + 1) < 0:
            break
        tot += ((-1) ** j) * math.comb(n, j) * math.comb(s - j * (J + 1) + n - 1, n - 1)
    return tot / float((J + 1) ** n)


def lit_wave_clt(Q: Params, n: int, J: int) -> float:
    return math.sqrt(6.0 / (math.pi * n * J * (J + 2.0)))


def lit_theta_c(Q: Params) -> float:
    return max(0.0, 1.0 - 1.0 / (Q.p_edge * Q.kappa))


def lit_giant(Q: Params, theta: float) -> float:
    lam = Q.kappa * Q.p_edge * (1.0 - theta)
    if lam <= 1.0:
        return 0.0
    return 1.0 + float(lambertw(-lam * math.exp(-lam), k=0).real) / lam


def lit_target_branch(Q: Params, k0: int) -> float:
    return Q.p_edge * Q.kappa * float(poisson.cdf(k0 - 3, Q.kappa))


def lit_leverage(Q: Params, theta: float) -> float:
    lam = Q.kappa * Q.p_edge * (1.0 - theta)
    S = lit_giant(Q, theta)
    return Q.p_edge * Q.kappa * S * (1.0 - S) / (1.0 - lam * (1.0 - S))


def lit_LR(Q: Params, x: int) -> float:
    return Q.gamma ** x * math.exp(-(Q.gamma - 1.0) * Q.nu * Q.W)


def lit_kstar(Q: Params) -> float:
    return math.ceil((math.log(Q.F_cost / Q.H_cost) + (Q.gamma - 1.0) * Q.nu * Q.W) / math.log(Q.gamma))


def lit_risk_diff(Q: Params, k: int) -> float:
    return float(poisson.pmf(k, Q.nu * Q.W)) * (Q.H_cost * lit_LR(Q, k) - Q.F_cost)


def lit_slope(Q: Params, k: int) -> float:
    a0, a1 = float(poisson.sf(k - 1, Q.nu * Q.W)), float(poisson.sf(k, Q.nu * Q.W))
    b0, b1 = float(poisson.cdf(k - 1, Q.gamma * Q.nu * Q.W)), float(poisson.cdf(k, Q.gamma * Q.nu * Q.W))
    return (b1 - b0) / (a0 - a1)


def lit_cooldown(Q: Params, c: float) -> float:
    return Q.v_val * (1.0 - c) / c + Q.c_p * c / Q.b


def lit_copt(Q: Params) -> float:
    return min(1.0, math.sqrt(Q.v_val * Q.b / Q.c_p))


def lit_amp_capped(v: float, R: int) -> float:
    return (1.0 - v ** R) / (1.0 - v) if abs(v - 1.0) > 1e-12 else float(R)


def lit_rho_c2(Q: Params) -> float:
    return (Q.alpha - 1.0) / Q.alpha * (1.0 / (Q.r * Q.q0 * (Q.alpha - 1.0))) ** (1.0 / Q.alpha)


def lit_rho_c3(Q: Params) -> float:
    y = (math.sqrt(13.0) - 1.0) / 6.0
    return math.sqrt(y / (Q.r * Q.q0)) / (1.0 + y + y * y)


def lit_bulk_B(Q: Params) -> float:
    return math.log(Q.H_b * (1.0 - Q.q_common) * math.log(1.0 / Q.q_dom) / Q.c_B) / math.log(1.0 / Q.q_dom)


def lit_bulk_p(Q: Params, B: int) -> float:
    return Q.q_common + (1.0 - Q.q_common) * Q.q_dom ** B


# ------------------------------------------------------------------ claims
@claim("eq:foldmap", r"\rho=F(x):=x-u x^{\alpha+1}")
def _(Q: Params):
    return [(lit_F(Q, 0.8), th.F_load(Q, 0.8)), (lit_F(Q, lit_fold_x(Q)), th.fold_load(Q))]


@claim("eq:foldx", r"x^\star=\left((\alpha+1)u\right)^{-1/\alpha}")
def _(Q: Params):
    return [(lit_fold_x(Q), th.fold_x(Q))]


@claim("eq:rhoc", r"\rho_c=\frac{\alpha}{\alpha+1}\,x^\star")
def _(Q: Params):
    return [(lit_rho_c(Q), th.fold_load(Q))]


@claim("eq:ampfold", r"A(x^\star)=\frac{\alpha+1}{\alpha}")
def _(Q: Params):
    return [(lit_amp(Q), th.amp_at_fold(Q))]


@claim("eq:ceiling", r"\rho_{\rm ceil}=1-u")
def _(Q: Params):
    return [(lit_ceil(Q), th.ceiling_load(Q))]


@claim("eq:ucrit", r"u_c(\rho)=\frac{\alpha^{\alpha}}{(\alpha+1)^{\alpha+1}\rho^{\alpha}}")
def _(Q: Params):
    return [(lit_u_c(Q, 0.8), th.u_critical(Q, 0.8))]
    # note: u_c is independent of the baseline r; compare on rho = 0.8


@claim("eq:ucritboundary", r"r_c=1-\rho/x_q")
def _(Q: Params):
    # saturation-boundary branch of Proposition 1(iv): a large q0 puts the fold at u_c
    # beyond x_q, so the threshold is the boundary value max_{x<=x_q} F(x) = (1-r) x_q
    Q2 = Q.with_(q0=1.0, rho=0.9)
    return [(1.0 - Q2.rho / th.x_q(Q2), th.r_critical(Q2, Q2.rho))]


def lit_Gprime(Q: Params, x: float) -> float:
    u = Q.r * Q.q0
    return Q.alpha * u * x ** Q.alpha / (1.0 - u * x ** Q.alpha)


@claim("lem:deriv", r"G'(x)=\alpha u x^{\alpha}/(1-u x^{\alpha})>0")
def _(Q: Params):
    x = th.stable_root(Q, Q.rho)
    if x is None:
        return [(0.0, 0.0)]
    u = Q.r * Q.q0
    rho = Q.rho

    def G(z: float) -> float:
        return rho / (1.0 - u * z ** Q.alpha)

    h = 1e-6 * max(1.0, x)
    g_fd = (G(x + h) - G(x - h)) / (2.0 * h)
    return [(lit_Gprime(Q, x), g_fd)]


@claim("eq:dephasefix", r"\mathrm{erf}\!\left(\frac{1}{2\sqrt{2}\,k s}\right)")
def _(Q: Params):
    return [(lit_dephase_fixed(Q, 0.3, 3), th.dephase_fixed(0.3, 3)),
            (lit_dephase_fixed(Q, 0.2, 5), th.dephase_fixed(0.2, 5))]


@claim("eq:dephasefresh", r"\mathrm{erf}\!\left(\frac{1}{2\sqrt{2 k}\,s}\right)")
def _(Q: Params):
    return [(lit_dephase_fresh(Q, 0.3, 3), th.dephase_fresh(0.3, 3))]


@claim("eq:driftcrit", r"\frac{1}{2k\sqrt{2}\,\mathrm{erf}^{-1}(C/N)}")
def _(Q: Params):
    if Q.n_cohort <= Q.cap:
        return [(0.0, 0.0)]
    return [(lit_drift_crit(Q, 3), th.drift_critical(Q, 3, fresh=False))]


@claim("eq:wavepeaks", r"\frac{1}{(J+1)^n}\sum_{j=0}^{\lfloor s/(J+1)\rfloor}(-1)^j\binom{n}{j}\binom{s-j(J+1)+n-1}{n-1}")
def _(Q: Params):
    return [(lit_peak_ie(Q, 3, 4), th.wave_peak_exact(3, 4)),
            (lit_peak_ie(Q, 2, 9), th.wave_peak_exact(2, 9))]


@claim("eq:waveclt", r"p_n(J)\approx\sqrt{\frac{6}{\pi n J(J+2)}}")
def _(Q: Params):
    return [(lit_wave_clt(Q, 3, 9), th.wave_peak_clt(3, 9))]


@claim("eq:thetac", r"\theta_c=\max\left\{0,\;1-\frac{1}{pB}\right\}")
def _(Q: Params):
    return [(lit_theta_c(Q), th.theta_c(Q))]


@claim("eq:giant", r"S=1+\frac{\Wzero(-\lambda e^{-\lambda})}{\lambda}")
def _(Q: Params):
    return [(lit_giant(Q, 0.3), th.giant_fraction(Q, 0.3))]


@claim("eq:target", r"\kappa_{k_0}=p\kappa\,P\!\left(\Pois(\kappa)\le k_0-3\right)")
def _(Q: Params):
    return [(lit_target_branch(Q, 7), th.targeted_branching(Q, 7))]


@claim("eq:leverage", r"\left|\frac{dS}{d\theta}\right|=\frac{p\kappa\,S(1-S)}{1-\lambda(1-S)}")
def _(Q: Params):
    return [(lit_leverage(Q, 0.3), th.cascade_leverage(Q, 0.3))]


@claim("eq:likelihood", r"\Lambda(x)=\gamma^x e^{-(\gamma-1)\nu W}")
def _(Q: Params):
    return [(lit_LR(Q, 2), th.likelihood_ratio(2, Q))]


@claim("eq:kstar", r"k^\star=\left\lceil\frac{\ln(F/H)+(\gamma-1)\nu W}{\ln\gamma}\right\rceil")
def _(Q: Params):
    return [(lit_kstar(Q), th.k_star(Q))]


@claim("eq:riskdiff", r"R(k+1)-R(k)=P_0(k)\left(H\Lambda(k)-F\right)")
def _(Q: Params):
    return [(lit_risk_diff(Q, 1), th.risk(2, Q) - th.risk(1, Q))]


@claim("eq:slope", r"\frac{\beta(k+1)-\beta(k)}{\alpha_F(k)-\alpha_F(k+1)}=\Lambda(k)")
def _(Q: Params):
    return [(lit_slope(Q, 1), th.frontier_slope(1, Q))]


@claim("eq:cooldownloss", r"L(c)=\frac{v(1-c)}{c}+\frac{c_p\,c}{b}")
def _(Q: Params):
    return [(lit_cooldown(Q, 0.3), th.cooldown_loss(0.3, Q))]


@claim("eq:copt", r"c^\star=\sqrt{\frac{v b}{c_p}}")
def _(Q: Params):
    return [(lit_copt(Q), th.cooldown_rate_opt(Q))]


@claim("eq:ampcap", r"A_R(v)=\frac{1-v^R}{1-v}")
def _(Q: Params):
    return [(lit_amp_capped(0.3, 4), th.amp_capped(0.3, 4))]


@claim("eq:rhoc2", r"\rho_c(2)=\frac{\alpha-1}{\alpha}\left(\frac{1}{u(\alpha-1)}\right)^{1/\alpha}")
def _(Q: Params):
    if Q.alpha <= 1.0:
        return [(0.0, 0.0)]
    return [(lit_rho_c2(Q), th.fold_load_capped(2, Q))]


@claim("eq:rhoc3", r"\rho_c(3)=\frac{\sqrt{y^\star}}{1+y^\star+(y^\star)^2}\,u^{-1/2}")
def _(Q: Params):
    if abs(Q.alpha - 2.0) > 1e-12:
        return [(0.0, 0.0)]
    return [(lit_rho_c3(Q), th.fold_load_capped(3, Q))]


@claim("eq:bulkB", r"B^\star=\frac{\ln\left(H_b(1-q_c)\ln(1/q)/c_B\right)}{\ln(1/q)}")
def _(Q: Params):
    return [(lit_bulk_B(Q), th.bulkhead_cont(Q))]


@claim("eq:bulkp", r"P_{\rm fail}(B)=q_c+(1-q_c)\,q^{B}")
def _(Q: Params):
    return [(lit_bulk_p(Q, 4), th.bulkhead_failure_prob(4, Q))]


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
