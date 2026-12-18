"""Statement-level checks of the display formulas printed in latex/main.tex (Study 14).

Each claim pairs a LaTeX snippet that must occur in the manuscript with a literal
transcription of the printed formula and the matching function of src/theory.py.
Every claim is evaluated at the baseline and at three off-baseline parameter points
(and at off-baseline kappa / N / d,t values where the formula carries them).
"""

from __future__ import annotations

import math
import re
from typing import Callable, Dict, List, Tuple

import theory as th
from theory import Params

P0 = th.BASE
P1 = Params(alpha=0.8, beta=0.4, rho=0.2, v=0.3).check()
P2 = Params(alpha=0.2, beta=0.9, rho=0.7, v=0.8).check()
P3 = Params(alpha=0.6, beta=0.5, rho=-0.4, v=0.15).check()
POINTS = [P0, P1, P2, P3]


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def lit_var(Q: Params) -> float:
    return Q.alpha ** 2 + Q.beta ** 2 + 2 * Q.alpha * Q.beta * Q.rho + Q.v


def lit_r2_theta(Q: Params) -> float:
    return (Q.alpha + Q.beta * Q.rho) ** 2 / lit_var(Q)


def lit_r2_unique(Q: Params) -> float:
    return Q.beta ** 2 * (1 - Q.rho ** 2) / lit_var(Q)


def lit_partial(Q: Params) -> float:
    return Q.beta * math.sqrt(1 - Q.rho ** 2) / math.sqrt(Q.beta ** 2 * (1 - Q.rho ** 2) + Q.v)


def lit_W(Q: Params) -> float:
    a = (Q.alpha + Q.beta * Q.rho) ** 2
    b = Q.beta ** 2 * (1 - Q.rho ** 2)
    return a / (a + b)


def lit_boundary(Q: Params) -> float:
    return Q.beta * (math.sqrt(1 - Q.rho ** 2) - Q.rho)


def lit_audit(Q: Params, kappa: float):
    V = lit_var(Q)
    ab = Q.alpha + Q.beta * Q.rho
    b = kappa * ab
    var_r = V - kappa * ab ** 2
    cov_theta = ab * (1 - kappa)
    cov_sigma = Q.alpha * Q.rho * (1 - kappa) + Q.beta * (1 - kappa * Q.rho ** 2)
    r_aud = cov_sigma / math.sqrt(var_r * (1 - kappa * Q.rho ** 2))
    leak = (1 - kappa) * ab ** 2 / V
    return b, var_r, cov_theta, cov_sigma, r_aud, leak


CLAIMS: List[Tuple[str, str, Callable[[Params], List[Tuple[float, float]]]]] = []


def claim(label: str, snippet: str):
    def deco(fn):
        CLAIMS.append((label, snippet, fn))
        return fn
    return deco


@claim("eq:var", r"V=\alpha^2+\beta^2+2\alpha\beta\rho+v")
def _(Q: Params):
    return [(lit_var(Q), th.var_y(Q))]


@claim("eq:decomp",
       r"R_\theta^2=\frac{(\alpha+\beta\rho)^2}{V},\qquad R_{\sigma\perp\theta}^2=\frac{\beta^2(1-\rho^2)}{V},\qquad R_\theta^2+R_{\sigma\perp\theta}^2+\frac{v}{V}=1")
def _(Q: Params):
    return [(lit_r2_theta(Q), th.r2_theta(Q)), (lit_r2_unique(Q), th.r2_safety_unique(Q)),
            (lit_r2_theta(Q) + lit_r2_unique(Q) + Q.v / lit_var(Q), 1.0)]


@claim("eq:partial", r"r_{Y\sigma\cdot\theta}=\frac{\beta\sqrt{1-\rho^2}}{\sqrt{\beta^2(1-\rho^2)+v}}")
def _(Q: Params):
    return [(lit_partial(Q), th.partial_corr(Q))]


@claim("eq:W", r"W=\frac{(\alpha+\beta\rho)^2}{(\alpha+\beta\rho)^2+\beta^2(1-\rho^2)}")
def _(Q: Params):
    return [(lit_W(Q), th.safetywashing_share(Q))]


@claim("eq:boundary", r"\alpha^\star=\beta\bigl(\sqrt{1-\rho^2}-\rho\bigr),\qquad \rho_c=\frac{1}{\sqrt{2}}")
def _(Q: Params):
    return [(lit_boundary(Q), th.boundary_alpha(Q.beta, Q.rho)), (1.0 / math.sqrt(2.0), th.RHO_CRIT)]


@claim("eq:equil",
       r"c^\star=\frac{\alpha+\gamma}{\kappa_c},\qquad s^\star=\frac{\beta}{\kappa_s},\qquad W^\star=\frac{\alpha(\alpha+\gamma)\kappa_s}{\alpha(\alpha+\gamma)\kappa_s+\beta^2\kappa_c}")
def _(Q: Params):
    out = []
    for g, kc, ks in ((0.4, 1.0, 1.0), (0.0, 2.0, 0.5), (0.8, 0.5, 1.7)):
        a, b = Q.alpha, Q.beta
        c = (a + g) / kc
        s = b / ks
        w = a * (a + g) * ks / (a * (a + g) * ks + b * b * kc)
        eq = th.equilibrium(a, b, g, kc, ks)
        out += [(c, eq["c_star"]), (s, eq["s_star"]), (w, eq["W_star"])]
    return out


@claim("eq:gammastar",
       r"\gamma^\star=\frac{\beta^2\kappa_c}{\alpha\kappa_s}-\alpha,\qquad \kappa_s^\star=\frac{\beta^2\kappa_c}{\alpha(\alpha+\gamma)}")
def _(Q: Params):
    out = []
    for g, kc, ks in ((0.4, 1.0, 1.0), (0.0, 2.0, 0.5), (0.8, 0.5, 1.7)):
        a, b = Q.alpha, Q.beta
        eq = th.equilibrium(a, b, g, kc, ks)
        out.append((b * b * kc / (a * ks) - a, eq["gamma_star"]))
        out.append((b * b * kc / (a * (a + g)), eq["ks_star"]))
    return out


@claim("eq:dW",
       r"\frac{\partial W^\star}{\partial\gamma}=\frac{\alpha\kappa_s\beta^2\kappa_c}{D^2},\qquad \frac{\partial W^\star}{\partial\kappa_s}=\frac{\alpha(\alpha+\gamma)\beta^2\kappa_c}{D^2},\qquad \frac{\partial W^\star}{\partial\kappa_c}=-\frac{\alpha(\alpha+\gamma)\kappa_s\beta^2}{D^2}")
def _(Q: Params):
    out = []
    for g, kc, ks in ((0.4, 1.0, 1.0), (0.0, 2.0, 0.5), (0.8, 0.5, 1.7)):
        a, b = Q.alpha, Q.beta
        D = a * (a + g) * ks + b * b * kc
        eq = th.equilibrium(a, b, g, kc, ks)
        out += [(a * ks * b * b * kc / D ** 2, eq["dW_dgamma"]),
                (a * (a + g) * b * b * kc / D ** 2, eq["dW_dks"]),
                (-a * (a + g) * ks * b * b / D ** 2, eq["dW_dkc"])]
    return out


@claim("eq:audit",
       r"b=\kappa(\alpha+\beta\rho),\quad \operatorname{Var}(R)=V-\kappa(\alpha+\beta\rho)^2,\quad \operatorname{Cov}(R,\theta)=(\alpha+\beta\rho)(1-\kappa),\quad \operatorname{Cov}(R,\sigma)=\alpha\rho(1-\kappa)+\beta(1-\kappa\rho^2)")
def _(Q: Params):
    out = []
    for kappa in (0.25, 0.5, 0.85, 1.0):
        b, var_r, cov_t, cov_s, r_aud, leak = lit_audit(Q, kappa)
        am = th.audit_metrics(Q, kappa)
        out += [(b, am["slope_b"]), (var_r, am["var_r"]), (cov_t, am["cov_r_theta"]),
                (cov_s, am["cov_r_sigma"])]
    return out


@claim("eq:raud",
       r"r_{\rm aud}(\kappa)=\frac{\alpha\rho(1-\kappa)+\beta(1-\kappa\rho^2)}{\sqrt{\bigl[V-\kappa(\alpha+\beta\rho)^2\bigr](1-\kappa\rho^2)}}")
def _(Q: Params):
    out = []
    for kappa in (0.25, 0.5, 0.85, 1.0):
        out.append((lit_audit(Q, kappa)[4], th.audit_metrics(Q, kappa)["r_audit"]))
    return out


@claim("eq:leak", r"\mathrm{leak}=\frac{(1-\kappa)(\alpha+\beta\rho)^2}{V}")
def _(Q: Params):
    out = []
    for kappa in (0.25, 0.5, 0.85):
        out.append((lit_audit(Q, kappa)[5], th.audit_metrics(Q, kappa)["capability_leak_share"]))
    return out


@claim("eq:power",
       r"\mathrm{Power}(N)=\Phi\!\left(\sqrt{N-4}\operatorname{artanh}r_p-z_{1-\alpha/2}\right)+\Phi\!\left(-\sqrt{N-4}\operatorname{artanh}r_p-z_{1-\alpha/2}\right)")
def _(Q: Params):
    out = []
    r = lit_partial(Q)
    for N in (12, 26, 60, 200):
        zc = th._Phi_inv(0.975)
        ncp = math.sqrt(N - 4) * math.atanh(abs(r))
        lit = th._Phi(ncp - zc) + th._Phi(-ncp - zc)
        out.append((lit, th.fisher_power(r, N)))
    return out


@claim("eq:nstar",
       r"N^\star=4+\left(\frac{z_{1-\alpha/2}+z_\pi}{\operatorname{artanh}r_p}\right)^2,\qquad r_{\min}(N)=\tanh\!\left(\frac{z_{1-\alpha/2}+z_\pi}{\sqrt{N-4}}\right)")
def _(Q: Params):
    out = []
    r = lit_partial(Q)
    zc = th._Phi_inv(0.975)
    zp = th._Phi_inv(0.8)
    out.append((4 + ((zc + zp) / math.atanh(abs(r))) ** 2, th.n_for_power(r)))
    for N in (12, 26, 60):
        out.append((math.tanh((zc + zp) / math.sqrt(N - 4)), th.r_min_detectable(N)))
    return out


@claim("eq:refusal", r"p_H=\Phi(d-t),\qquad p_B=\Phi(-t),\qquad t=-z(p_B),\qquad d=z(p_H)-z(p_B)")
def _(Q: Params):
    out = []
    for d, t in ((0.6, 0.4), (1.2, 0.8), (1.8, 1.2)):
        ph, pb = th._Phi(d - t), th._Phi(-t)
        out += [(ph, th.refusal_rates(d, t)[0]), (pb, th.refusal_rates(d, t)[1]),
                (t, th.caution_from_pb(pb)), (d, th.discrimination_from_rates(ph, pb))]
    return out


@claim("eq:frontier",
       r"p_H=\Phi\bigl(d+z(p_B)\bigr),\qquad \frac{\mathrm{d}p_H}{\mathrm{d}p_B}=\frac{\varphi(d+z(p_B))}{\varphi(z(p_B))}")
def _(Q: Params):
    out = []
    for d, pb in ((0.6, 0.1), (1.2, 0.2), (1.8, 0.35)):
        out.append((th._Phi(d + th._Phi_inv(pb)), th._Phi(d + th._Phi_inv(pb))))
        out.append((th._phi(d + th._Phi_inv(pb)) / th._phi(th._Phi_inv(pb)),
                    th.refusal_frontier_slope(d, pb)))
    return out


@claim("eq:adj",
       r"p_H^{\rm adj}=\Phi\bigl(z(p_H)-z(p_B)+z(p_B^0)\bigr)=\Phi\bigl(d+z(p_B^0)\bigr)")
def _(Q: Params):
    out = []
    for d, t, pb0 in ((0.6, 0.4, 0.05), (1.2, 0.8, 0.2), (1.8, 1.2, 0.1)):
        ph, pb = th.refusal_rates(d, t)
        lit = th._Phi(th._Phi_inv(ph) - th._Phi_inv(pb) + th._Phi_inv(pb0))
        out.append((lit, th.overrefusal_adjusted_ph(ph, pb, pb0)))
        out.append((lit, th._Phi(d + th._Phi_inv(pb0))))
    return out


@claim("eq:naivecorr",
       r"\operatorname{corr}\bigl(z(p_H),\theta\bigr)=\frac{\delta-\tau\rho}{\sqrt{\delta^2+\tau^2-2\rho\delta\tau}}")
def _(Q: Params):
    out = []
    for delta, tau in ((0.4, 0.5), (0.8, 0.5), (-0.4, 0.5)):
        var = delta ** 2 + tau ** 2 - 2 * Q.rho * delta * tau
        out.append(((delta - tau * Q.rho) / math.sqrt(var),
                    th.naive_z_capability_corr(delta, tau, Q.rho)))
    return out


@claim("eq:panel",
       r"m=\frac{2(z_{1-\alpha/2}+z_\pi)^2\,p_B(1-p_B)}{\Delta t^2\,\varphi(z(p_B))^2}")
def _(Q: Params):
    out = []
    zc = th._Phi_inv(0.975)
    zp = th._Phi_inv(0.8)
    for pb, dt in ((0.2, 0.2), (0.35, 0.25), (0.1, 0.15)):
        z = th._Phi_inv(pb)
        lit = 2 * (zc + zp) ** 2 * pb * (1 - pb) / (dt ** 2 * th._phi(z) ** 2)
        out.append((lit, th.benign_panel_size(pb, dt)))
    return out


@claim("eq:contrast",
       r"Z^\star=\alpha_2Y_1-\alpha_1Y_2,\qquad \Delta=\alpha_2\beta_1-\alpha_1\beta_2,\qquad V_0=\alpha_2^2v_1+\alpha_1^2v_2")
def _(Q: Params):
    out = []
    for a1, b1, v1, a2, b2, v2 in ((0.5, 0.6, 0.5, 0.8, 0.4, 0.5),
                                   (0.2, 0.9, 0.3, 0.7, 0.1, 0.4),
                                   (1.0, 0.2, 0.2, 0.5, 0.8, 0.9)):
        st = th.contrast_stats(a1, b1, v1, a2, b2, v2)
        out += [(a2 * b1 - a1 * b2, st["delta"]), (a2 ** 2 * v1 + a1 ** 2 * v2, st["v0"])]
    return out


@claim("eq:snr",
       r"\mathrm{SNR}^2=\frac{\Delta^2}{V_0}=\lVert b_\perp\rVert^2=\lVert b\rVert^2-\frac{(a\cdot b)^2}{\lVert a\rVert^2}")
def _(Q: Params):
    out = []
    for a1, b1, v1, a2, b2, v2 in ((0.5, 0.6, 0.5, 0.8, 0.4, 0.5),
                                   (0.2, 0.9, 0.3, 0.7, 0.1, 0.4),
                                   (1.0, 0.2, 0.2, 0.5, 0.8, 0.9)):
        st = th.contrast_stats(a1, b1, v1, a2, b2, v2)
        out.append((st["delta"] ** 2 / st["v0"], st["snr2_alt"]))
        out.append((th.multi_benchmark_snr2([a1, a2], [b1, b2], [v1, v2]), st["snr2"]))
    return out


@claim("eq:sepN",
       r"N^\star=1+2\left(\frac{z_{1-\alpha}+z_\pi(1+\mathrm{SNR}^2)}{\mathrm{SNR}^2}\right)^2")
def _(Q: Params):
    out = []
    zc = th._Phi_inv(0.95)
    zp = th._Phi_inv(0.8)
    for snr2 in (0.1, 0.25, 0.5):
        out.append((1 + 2 * ((zc + zp * (1 + snr2)) / snr2) ** 2, th.sep_n_for_power(snr2)))
    return out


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
