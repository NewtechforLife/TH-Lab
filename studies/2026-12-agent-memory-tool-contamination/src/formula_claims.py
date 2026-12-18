"""Statement-level checks of the display formulas printed in latex/main.tex.

Each claim pairs a LaTeX snippet that must occur in the manuscript with a literal
transcription of the formula as printed and the corresponding function of src/theory.py.
Every claim is evaluated at parameter points that keep its formula in its stated regime
and at least one of them moves each parameter off its baseline (LESSONS L-56).
"""

from __future__ import annotations

import math
import re
from typing import Callable, Dict, List, Tuple

import theory as th
from theory import Params

P0 = th.BASE
PV1 = P0.with_(tau0=0.60, pi0=0.80, gamma=0.40, TTL0=4.0, k_tool=5, lam=0.03,
               beta_m=0.40, theta_w=0.70, theta_r=0.80, C=1.5, f_T=0.60, s=0.25, p=0.10)
PV2 = P0.with_(tau0=0.50, pi0=0.80, gamma=0.15, TTL0=8.0, k_tool=2, lam=0.02,
               beta_m=0.60, theta_w=0.50, theta_r=0.90, C=2.0, f_T=0.35, s=0.40, p=0.30)
PV3 = P0.with_(tau0=0.40, pi0=0.75, gamma=0.30, TTL0=3.0, k_tool=4, lam=0.015,
               beta_m=0.30, theta_w=0.60, theta_r=0.70, C=3.0, f_T=0.80, s=0.15, p=0.05)
POINTS = [P0, PV1, PV2, PV3]
# points where the reduced (defences-off) forms of Proposition 3 hold
POINTS_P3 = [Q.with_(f_T=1.0, s=0.0, p=0.0, C=1.0) for Q in (P0, PV1, PV2, PV3)]


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


# ------------------------------------------------------------------ literal forms
def lit_tau(Q: Params) -> float:
    return (1.0 - Q.p) * Q.tau0 / Q.C


def lit_pi(Q: Params) -> float:
    rho0 = 1.0 / Q.TTL0
    rho = rho0 / Q.f_T
    bm_eff = (1.0 - Q.s) * Q.theta_r * Q.beta_m
    w_eff = (1.0 - Q.p) * Q.theta_w * th.w0(Q)
    return bm_eff * w_eff / (Q.gamma * rho)


def lit_lam(Q: Params) -> float:
    return (1.0 - Q.p) * Q.lam


def lit_R0(t: float, pi_: float) -> float:
    return (t + math.sqrt(t * t + 4.0 * pi_)) / 2.0


def lit_xstar(R: float, L: float) -> float:
    if R == 0.0:
        return L / (1.0 + L)
    return (-(1.0 + L - R) + math.sqrt((1.0 + L - R) ** 2 + 4.0 * R * L)) / (2.0 * R)


def lit_mstar(Q: Params, x: float) -> float:
    rho0 = 1.0 / Q.TTL0
    rho = rho0 / Q.f_T
    w_eff = (1.0 - Q.p) * Q.theta_w * th.w0(Q)
    return w_eff * x / rho


def lit_u(Q: Params) -> float:
    t = lit_tau(Q)
    pi_ = lit_pi(Q)
    b = (1.0 - Q.s) * Q.theta_r * Q.beta_m / ((1.0 / Q.TTL0) / Q.f_T)
    # positive root of the printed quadratic
    B = t + pi_ + b * (1.0 - t)
    return (-B + math.sqrt(B * B + 4.0 * t * b * (t + pi_ - 1.0))) / (2.0 * t * b)


# ------------------------------------------------------------------ claims
CLAIMS: List[Tuple[str, str, Callable[[Params], List[Tuple[float, float]]]]] = []


def claim(label: str, snippet: str):
    def deco(fn):
        CLAIMS.append((label, snippet, fn))
        return fn
    return deco


@claim("eq:ode",
       r"\dot x = (1-x)\left(\lambda_{\rm eff} + \beta_m^{\rm eff} m + \gamma\tau x\right) - \gamma x,")
def _(Q: Params):
    x = lit_xstar(lit_tau(Q) + lit_pi(Q), lit_lam(Q) / Q.gamma)
    rho = (1.0 / Q.TTL0) / Q.f_T
    m = lit_mstar(Q, x)
    bm_eff = (1.0 - Q.s) * Q.theta_r * Q.beta_m
    rhs = (1.0 - x) * (lit_lam(Q) + bm_eff * m + Q.gamma * lit_tau(Q) * x) - Q.gamma * x
    return [(rhs, 0.0)]


@claim("eq:mem", r"\dot m = w_{\rm eff}\, x - \rho\, m .")
def _(Q: Params):
    x = lit_xstar(lit_tau(Q) + lit_pi(Q), lit_lam(Q) / Q.gamma)
    rho = (1.0 / Q.TTL0) / Q.f_T
    m = lit_mstar(Q, x)
    w_eff = (1.0 - Q.p) * Q.theta_w * th.w0(Q)
    return [(w_eff * x - rho * m, 0.0)]


@claim("eq:tau",
       r"\tau = \frac{(1-p)\,\tau_0}{C}, \qquad \pi = (1-p)\,\pi_0\,\theta_w\theta_r\, f_T\,(1-s), \qquad \lambda_{\rm eff} = (1-p)\lambda,")
def _(Q: Params):
    bm_eff = (1.0 - Q.s) * Q.theta_r * Q.beta_m
    w_eff = (1.0 - Q.p) * Q.theta_w * th.w0(Q)
    rho = (1.0 / Q.TTL0) / Q.f_T
    pi_lit = bm_eff * w_eff / (Q.gamma * rho)
    return [(lit_tau(Q), th.tau(Q)), (pi_lit, th.pi(Q)), (lit_lam(Q), th.lam_eff(Q))]


@claim("eq:r0", r"R_0 = \frac{\tau + \sqrt{\tau^2 + 4\pi}}{2}.")
def _(Q: Params):
    return [(lit_R0(lit_tau(Q), lit_pi(Q)), th.R0(Q))]


@claim("eq:threshold", r"R_0>1 \iff \tau+\pi>1, \qquad R_0 = \tau + \frac{\pi}{R_0}.")
def _(Q: Params):
    t, pi_ = lit_tau(Q), lit_pi(Q)
    r0 = lit_R0(t, pi_)
    out = [(r0, t + pi_ / r0)]
    # the equivalence: compare the sign of R_0 - 1 with the sign of tau + pi - 1
    s1 = 1.0 if r0 > 1.0 else 0.0
    s2 = 1.0 if t + pi_ > 1.0 else 0.0
    out.append((s1, s2))
    return out


@claim("eq:xstar",
       r"x^\star = \frac{-(1+L-R) + \sqrt{(1+L-R)^2 + 4RL}}{2R},")
def _(Q: Params):
    R = lit_tau(Q) + lit_pi(Q)
    L = lit_lam(Q) / Q.gamma
    return [(lit_xstar(R, L), th.x_eq(Q))]


@claim("eq:mstar", r"m^\star = \frac{w_{\rm eff}\,x^\star}{\rho}.")
def _(Q: Params):
    x = lit_xstar(lit_tau(Q) + lit_pi(Q), lit_lam(Q) / Q.gamma)
    return [(lit_mstar(Q, x), th.m_eq(Q))]


@claim("eq:shares",
       r"s_{\rm ext} = \frac{L(1-x^\star)}{x^\star}, \qquad s_{\rm tool} = \tau(1-x^\star), \qquad s_{\rm mem} = \pi(1-x^\star),")
def _(Q: Params):
    R = lit_tau(Q) + lit_pi(Q)
    L = lit_lam(Q) / Q.gamma
    x = lit_xstar(R, L)
    return [((L * (1.0 - x) / x) if x > 0 else 1.0, th.share_external(Q)),
            ((lit_tau(Q)) * (1.0 - x), th.share_tool(Q)),
            ((lit_pi(Q)) * (1.0 - x), th.share_memory(Q)),
            (sum([(L * (1.0 - x) / x) if x > 0 else 1.0,
                  lit_tau(Q) * (1.0 - x), lit_pi(Q) * (1.0 - x)]), 1.0)]


@claim("eq:piperm", r"\pi = \pi_0\,\theta_w\,\theta_r,")
def _(Q: Params):
    # the formula is stated with the other defences off (f_T = 1, s = 0, p = 0, C = 1)
    Q = Q.with_(f_T=1.0, s=0.0, p=0.0, C=1.0)
    bm_eff = Q.theta_r * Q.beta_m
    w_eff = Q.theta_w * th.w0(Q)
    return [(bm_eff * w_eff / (Q.gamma / Q.TTL0), Q.pi0 * Q.theta_w * Q.theta_r)]


@claim("eq:thetastar",
       r"\theta_w\,\theta_r = \frac{1-\tau_0}{\pi_0} \;\; (=\AmCritTheta\ \text{at baseline}),")
def _(Q: Params):
    t0, pi0 = Q.tau0, Q.pi0
    prod = (1.0 - t0) / pi0
    out = [(th.crit_theta_prod(Q), prod)]
    if prod <= 1.0:
        # at the boundary R_eff = tau0 + pi0 * theta_w * theta_r = 1
        out.append((t0 + pi0 * prod, 1.0))
    return out


@claim("eq:crit",
       r"C^\star = \frac{\tau_0}{1-\pi_0}, \quad f_T^\star = \frac{1-\tau_0}{\pi_0}, \quad s^\star = \frac{\tau_0+\pi_0-1}{\pi_0}, \quad p^\star = 1 - \frac{1}{\tau_0+\pi_0},")
def _(Q: Params):
    t0, pi0 = Q.tau0, Q.pi0
    out = []
    if pi0 < 1.0:
        out.append((t0 / (1.0 - pi0), th.crit_partition(Q)))
    if t0 < 1.0:
        out.append(((1.0 - t0) / pi0, th.crit_fT(Q)))
        out.append(((t0 + pi0 - 1.0) / pi0, th.crit_s(Q)))
    out.append((1.0 - 1.0 / (t0 + pi0), th.crit_p(Q)))
    return out


@claim("eq:combined",
       r"f_R\bigl[\tau_0 f_P + \pi_0 \theta_w\theta_r f_T f_S\bigr] \le 1, \qquad f_P = \frac{1}{C},\quad f_T = \frac{\rho_0}{\rho},\quad f_S = 1-s,\quad f_R = 1-p .")
def _(Q: Params):
    fP, fT, fS, fR = 1.0 / Q.C, Q.f_T, 1.0 - Q.s, 1.0 - Q.p
    lhs = fR * (Q.tau0 * fP + Q.pi0 * Q.theta_w * Q.theta_r * fT * fS)
    return [(lhs, th.R_sum(Q))]


@claim("eq:critcost",
       r"K_P^\star = k_P\frac{\tau_0+\pi_0-1}{1-\pi_0},\quad K_T^\star = k_T\frac{\tau_0+\pi_0-1}{1-\tau_0},\quad K_S^\star = k_S\frac{\tau_0+\pi_0-1}{1-\tau_0},\quad K_R^\star = k_R(\tau_0+\pi_0-1)")
def _(Q: Params):
    kP, kT, kS, kR = th.COST["kP"], th.COST["kT"], th.COST["kS"], th.COST["kR"]
    t0, pi0 = Q.tau0, Q.pi0
    cc = th.crit_costs(Q)
    out = [(kR * (t0 + pi0 - 1.0), cc["provenance"])]
    if pi0 < 1.0:
        out.append((kP * (t0 + pi0 - 1.0) / (1.0 - pi0), cc["partition"]))
    if t0 < 1.0:
        out.append((kT * (t0 + pi0 - 1.0) / (1.0 - t0), cc["ttl"]))
        out.append((kS * (t0 + pi0 - 1.0) / (1.0 - t0), cc["sanitization"]))
    return out


def _r_points(Q: Params):
    """General-r single-defence costs: one point with r != 1, one at the special r = 1.

    Both keep every formula inside its printed regime (r <= tau0 + pi0, r > tau0, r > pi0),
    so the general formulas must also reproduce the r = 1 critical costs (eq:critcost).
    """
    return (0.9 * (Q.tau0 + Q.pi0), 1.0)


@claim("eq:cost_r_provenance", r"$K_R(r)=k_R(\tau_0+\pi_0-r)/r$")
def _(Q: Params):
    kR = th.COST["kR"]
    out = [(kR * (Q.tau0 + Q.pi0 - r) / r, th.single_costs(r, Q.tau0, Q.pi0)["provenance"])
           for r in _r_points(Q)]
    out.append((kR * (Q.tau0 + Q.pi0 - 1.0), th.crit_costs(Q)["provenance"]))
    return out


@claim("eq:cost_r_sanitization", r"$K_S(r)=k_S(\pi_0/(r-\tau_0)-1)$ for $r>\tau_0$")
def _(Q: Params):
    kS = th.COST["kS"]
    out = [(kS * (Q.pi0 / (r - Q.tau0) - 1.0), th.single_costs(r, Q.tau0, Q.pi0)["sanitization"])
           for r in _r_points(Q)]
    out.append((kS * (Q.pi0 / (1.0 - Q.tau0) - 1.0), th.crit_costs(Q)["sanitization"]))
    return out


@claim("eq:cost_r_ttl", r"$K_T(r)=k_T(\pi_0/(r-\tau_0)-1)$ for $r>\tau_0$")
def _(Q: Params):
    kT = th.COST["kT"]
    out = [(kT * (Q.pi0 / (r - Q.tau0) - 1.0), th.single_costs(r, Q.tau0, Q.pi0)["ttl"])
           for r in _r_points(Q)]
    out.append((kT * (Q.pi0 / (1.0 - Q.tau0) - 1.0), th.crit_costs(Q)["ttl"]))
    return out


@claim("eq:cost_r_partition", r"$K_P(r)=k_P(\tau_0/(r-\pi_0)-1)$ for $r>\pi_0$")
def _(Q: Params):
    kP = th.COST["kP"]
    out = [(kP * (Q.tau0 / (r - Q.pi0) - 1.0), th.single_costs(r, Q.tau0, Q.pi0)["partition"])
           for r in _r_points(Q)]
    out.append((kP * (Q.tau0 / (1.0 - Q.pi0) - 1.0), th.crit_costs(Q)["partition"]))
    return out


@claim("eq:kktall",
       r"f_P = \sqrt{\frac{k_P\, r}{k_R\,\tau_0}}, \quad f_T = \left(\frac{k_T^2\, r}{k_S k_R \pi_0}\right)^{1/3}, \quad f_S = \left(\frac{k_S^2\, r}{k_T k_R \pi_0}\right)^{1/3}, \quad f_R = \frac{r}{\sqrt{k_P\tau_0 r/k_R} + \left(\pi_0 k_T k_S r^2/k_R^2\right)^{1/3}} .")
def _(Q: Params):
    kP, kT, kS, kR = th.COST["kP"], th.COST["kT"], th.COST["kS"], th.COST["kR"]
    t0, pi0 = Q.tau0, Q.pi0
    r = 0.30 * (t0 + pi0) / 1.25
    fP = math.sqrt(kP * r / (kR * t0))
    fT = (kT * kT * r / (kS * kR * pi0)) ** (1.0 / 3.0)
    fS = (kS * kS * r / (kT * kR * pi0)) ** (1.0 / 3.0)
    fR = r / (math.sqrt(kP * t0 * r / kR) + (pi0 * kT * kS * r * r / (kR * kR)) ** (1.0 / 3.0))
    ref = th.kkt_all_active(r, t0, pi0)
    return [(fP, ref["f_P"]), (fT, ref["f_T"]), (fS, ref["f_S"]), (fR, ref["f_R"])]


@claim("eq:uquad",
       r"\tau b\,u^2 + \bigl[\tau+\pi+b(1-\tau)\bigr]u - (\tau+\pi-1) = 0 \qquad (\tau+\pi>1),")
def _(Q: Params):
    t, pi_ = lit_tau(Q), lit_pi(Q)
    if t + pi_ <= 1.0:
        return [(0.0, 0.0)]
    b = (1.0 - Q.s) * Q.theta_r * Q.beta_m / ((1.0 / Q.TTL0) / Q.f_T)
    u = lit_u(Q)
    res = t * b * u * u + (t + pi_ + b * (1.0 - t)) * u - (t + pi_ - 1.0)
    return [(res, 0.0), (u, th.extinct_fixed_point(Q))]


@claim("eq:reig", r"q_M = \frac{1}{1+bu}, \qquad p_{\rm re}(M_0) = 1 - q_M^{M_0} .")
def _(Q: Params):
    t, pi_ = lit_tau(Q), lit_pi(Q)
    if t + pi_ <= 1.0:
        return [(1.0, th.extinction_item(Q))]
    b = (1.0 - Q.s) * Q.theta_r * Q.beta_m / ((1.0 / Q.TTL0) / Q.f_T)
    u = lit_u(Q)
    qM = 1.0 / (1.0 + b * u)
    M0 = 7
    return [(qM, th.extinction_item(Q)), (1.0 - qM ** M0, th.re_ignition_prob(Q, M0))]


def status(maintex: str) -> Dict[str, object]:
    text = _norm(maintex)
    fails: List[Dict[str, str]] = []
    n_ok = 0
    for label, snippet, fn in CLAIMS:
        if _norm(snippet) not in text:
            fails.append({"label": label, "detail": "snippet not found in main.tex"})
            continue
        bad = None
        for Q in POINTS:
            try:
                pairs = fn(Q)
            except Exception as exc:                              # noqa: BLE001
                bad = "evaluation failed at %r: %r" % (Q, exc)
                break
            for got, want in pairs:
                tol = 1e-9 * max(1.0, abs(want))
                if abs(got - want) > tol:
                    bad = "at %s: literal %.12g vs theory %.12g" % (
                        "baseline" if Q is P0 else "off-baseline point", got, want)
                    break
            if bad:
                break
        if bad:
            fails.append({"label": label, "detail": bad})
        else:
            n_ok += 1
    return {"n_claims": len(CLAIMS), "n_ok": n_ok, "n_fail": len(fails), "fails": fails}
