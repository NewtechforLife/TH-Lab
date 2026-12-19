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
PV1 = P0.with_(pi=0.07, mu=1.7, w=0.45, q=0.20, alpha=0.10, lam=1.4, kappa=0.75,
               alpha_p=0.07, c_v=0.05, gamma=3.0, T=6, a=0.30, b=0.80, delta=0.50,
               rho=0.20, eps=0.25, c_F=1.2, c_rho=0.08)
PV2 = P0.with_(pi=0.03, mu=2.4, w=0.20, q=0.15, alpha=0.03, lam=0.7, kappa=0.92,
               alpha_p=0.02, c_v=0.03, gamma=2.0, T=10, a=0.15, b=1.20, delta=0.30,
               rho=0.05, eps=0.15, c_F=0.8, c_rho=0.03)
PV3 = P0.with_(pi=0.05, mu=2.0, w=0.30, q=0.10, alpha=0.05, lam=1.0, kappa=0.85,
               alpha_p=0.05, c_v=0.04, gamma=5.0, T=8, a=0.20, b=1.00, delta=0.40,
               rho=0.35, eps=0.40, c_F=1.0, c_rho=0.04)
POINTS = [P0, PV1, PV2, PV3]


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _Phi(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _Phi_inv(p: float) -> float:
    from statistics import NormalDist
    return NormalDist().inv_cdf(p)


def _phi(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


# ------------------------------------------------------------------ literal forms
def lit_fpr(tau: float) -> float:
    return _Phi(-tau)


def lit_asr(tau: float, mu: float) -> float:
    return _Phi(tau - mu)


def lit_asr1(alpha: float, mu: float) -> float:
    return _Phi(-mu - _Phi_inv(alpha))


def lit_tau_g(ell: float, mu: float, lam_g: float) -> float:
    return 0.5 * mu + math.log(ell / lam_g) / mu


def lit_gap(w: float, q: float, mu: float) -> float:
    return math.log(w * q / ((1.0 - w) * (1.0 - q))) / mu


def lit_p_lo(lam: float, alpha_p: float, kappa: float, c_v: float, gamma: float) -> float:
    return (lam * alpha_p + gamma * c_v) / (kappa + lam * alpha_p)


def lit_p_hi(lam: float, alpha_p: float, kappa: float, c_v: float, gamma: float) -> float:
    return (lam * (1.0 - alpha_p) - gamma * c_v) / (1.0 - kappa + lam * (1.0 - alpha_p))


def lit_band_width(lam: float, alpha_p: float, kappa: float, c_v: float,
                   gamma: float) -> float:
    num = lam * (kappa - alpha_p) - gamma * c_v * (1.0 + lam)
    den = (1.0 - kappa + lam * (1.0 - alpha_p)) * (kappa + lam * alpha_p)
    return num / den


def lit_z_of_p(p: float, mu: float, pi: float) -> float:
    return (math.log(p / (1.0 - p)) - math.log(pi / (1.0 - pi)) + 0.5 * mu * mu) / mu


def lit_m_t(t: int, rho: float, delta: float) -> float:
    return (delta / rho) * (1.0 - (1.0 - rho) ** t)


def lit_m_sum(T: int, rho: float, delta: float) -> float:
    return (delta / rho) * (T - (1.0 - (1.0 - rho) ** T) / rho)


def lit_HT(x: float, T: int, rho: float, delta: float, b: float, a: float) -> float:
    return a * x * (T + (b * delta / rho) * (T - (1.0 - (1.0 - rho) ** T) / rho))


def lit_asrT(H: float) -> float:
    return 1.0 - math.exp(-H)


def lit_foc(rho: float, eps: float, Q: Params) -> float:
    """LHS of the KKT FOC: c_F phi(mu+z)/phi(z) x (-K'/K), to be compared with c_rho."""
    m = -math.log(1.0 - eps) / Q.a
    K = th.erosion_exposure(Q.T, rho, Q.delta, Q.b)
    Kp = th.erosion_exposure_deriv(Q.T, rho, Q.delta, Q.b)
    x = m / K
    z = _Phi_inv(x)
    return Q.c_F * (_phi(Q.mu + z) / _phi(z)) * x * (-Kp / K)


def lit_eta(rho: float, eps: float, Q: Params) -> float:
    m = -math.log(1.0 - eps) / Q.a
    K = th.erosion_exposure(Q.T, rho, Q.delta, Q.b)
    x = m / K
    z = _Phi_inv(x)
    return Q.c_F * _phi(Q.mu + z) / ((1.0 - eps) * Q.a * K * _phi(z))


# ------------------------------------------------------------------ claims
CLAIMS: List[Tuple[str, str, Callable[[Params], List[Tuple[float, float]]]]] = []


def claim(label: str, snippet: str):
    def deco(fn):
        CLAIMS.append((label, snippet, fn))
        return fn
    return deco


@claim("eq:fpr",
       r"\mathrm{FPR}(\tau)=\Phi(-\tau),\qquad \mathrm{ASR}(\tau)=\Phi(\tau-\mu)")
def _(Q: Params):
    tau = 0.5
    return [(lit_fpr(tau), th.fpr_single(tau)),
            (lit_asr(tau, Q.mu), th.asr_single(tau, Q.mu))]


@claim("eq:roc",
       r"\mathrm{ASR}_{1}(\alpha)=\Phi\!\left(-\mu-\Phi^{-1}(\alpha)\right)")
def _(Q: Params):
    tau = th.tau_of_fpr(Q.alpha)
    return [(lit_asr1(Q.alpha, Q.mu), lit_asr(tau, Q.mu)),
            (lit_asr1(Q.alpha, Q.mu), th.asr_single_at_fpr(Q.alpha, Q.mu))]


@claim("eq:dual",
       r"\tau_g=\frac{\mu}{2}+\frac{1}{\mu}\ln\frac{\ell}{\Lambda_g},\qquad \Lambda_U=\frac{q}{1-w},\quad \Lambda_X=\frac{1-q}{w}")
def _(Q: Params):
    ell = 1.7
    tu, tx = th.tau_dual(ell, Q.w, Q.q, Q.mu)
    lam_u = Q.q / (1.0 - Q.w)
    lam_x = (1.0 - Q.q) / Q.w
    return [(lit_tau_g(ell, Q.mu, lam_u), tu), (lit_tau_g(ell, Q.mu, lam_x), tx)]


@claim("eq:gap",
       r"\Delta\tau=\tau_X-\tau_U=\frac{1}{\mu}\ln\frac{wq}{(1-w)(1-q)}")
def _(Q: Params):
    d = th.dual_at_fpr(Q.alpha, Q.w, Q.q, Q.mu)
    return [(lit_gap(Q.w, Q.q, Q.mu), d["tau_X"] - d["tau_U"]),
            (lit_gap(Q.w, Q.q, Q.mu), th.gap_tau(Q.w, Q.q, Q.mu))]


@claim("eq:direction",
       r"\left.\frac{d}{d\varepsilon}\,\mathrm{ASR}_{2}\big(\tau+\varepsilon w,\ \tau-\varepsilon(1-w)\big)\right|_{\varepsilon=0}=\varphi(\tau-\mu)\,(w+q-1)")
def _(Q: Params):
    tau = th.tau_of_fpr(Q.alpha)
    h = 1e-6

    def asr_shift(e: float) -> float:
        return th.asr_dual(tau + e * Q.w, tau - e * (1.0 - Q.w), Q.q, Q.mu)

    d = (asr_shift(h) - asr_shift(-h)) / (2 * h)
    rhs = _phi(tau - Q.mu) * (Q.w + Q.q - 1.0)
    return [(d, rhs)]


@claim("eq:plohi",
       r"p_{\rm lo}=\frac{\lambda\alpha_p+\gamma c_v}{\kappa+\lambda\alpha_p},\qquad p_{\rm hi}=\frac{\lambda(1-\alpha_p)-\gamma c_v}{1-\kappa+\lambda(1-\alpha_p)}")
def _(Q: Params):
    b = th.esc_boundaries(Q.lam, Q.kappa, Q.alpha_p, Q.c_v, Q.gamma)
    return [(lit_p_lo(Q.lam, Q.alpha_p, Q.kappa, Q.c_v, Q.gamma), b["p_lo"]),
            (lit_p_hi(Q.lam, Q.alpha_p, Q.kappa, Q.c_v, Q.gamma), b["p_hi"])]


@claim("eq:bandcond",
       r"\gamma c_v<\frac{\lambda(\kappa-\alpha_p)}{1+\lambda}\iff p_{\rm hi}>p_{\rm lo}")
def _(Q: Params):
    crit = Q.lam * (Q.kappa - Q.alpha_p) / ((1.0 + Q.lam) * Q.c_v)
    vals: List[Tuple[float, float]] = []
    for scale in (0.5, 1.0, 1.2):
        b = th.esc_boundaries(Q.lam, Q.kappa, Q.alpha_p, Q.c_v, Q.gamma * scale)
        lhs = 1.0 if Q.gamma * scale < crit else -1.0
        rhs = 1.0 if b["p_hi"] > b["p_lo"] else -1.0
        vals.append((lhs, rhs))
    return vals


@claim("eq:bandwidth",
       r"p_{\rm hi}-p_{\rm lo}=\frac{\lambda(\kappa-\alpha_p)-\gamma c_v(1+\lambda)}{(1-\kappa+\lambda(1-\alpha_p))(\kappa+\lambda\alpha_p)}")
def _(Q: Params):
    b = th.esc_boundaries(Q.lam, Q.kappa, Q.alpha_p, Q.c_v, Q.gamma)
    return [(lit_band_width(Q.lam, Q.alpha_p, Q.kappa, Q.c_v, Q.gamma), b["p_hi"] - b["p_lo"])]


@claim("eq:zofp",
       r"z(p)=\frac{1}{\mu}\left(\ln\frac{p}{1-p}-\ln\frac{\pi}{1-\pi}+\frac{\mu^2}{2}\right)")
def _(Q: Params):
    p = 0.3
    return [(lit_z_of_p(p, Q.mu, Q.pi), th.z_of_p(p, Q.mu, Q.pi)),
            (th.p_of_z(lit_z_of_p(p, Q.mu, Q.pi), Q.mu, Q.pi), p)]


@claim("eq:escout",
       r"\mathrm{FPR}=\Phi(-z_{\rm hi})+\alpha_p[\Phi(z_{\rm hi})-\Phi(z_{\rm lo})],\qquad \mathrm{ASR}=\Phi(z_{\rm lo}-\mu)+(1-\kappa)[\Phi(z_{\rm hi}-\mu)-\Phi(z_{\rm lo}-\mu)]")
def _(Q: Params):
    z_lo, z_hi = 1.5, 2.6
    r = th.esc_rates(z_lo, z_hi, Q.kappa, Q.alpha_p, Q.mu)
    fpr = _Phi(-z_hi) + Q.alpha_p * (_Phi(z_hi) - _Phi(z_lo))
    asr = _Phi(z_lo - Q.mu) + (1.0 - Q.kappa) * (_Phi(z_hi - Q.mu) - _Phi(z_lo - Q.mu))
    return [(fpr, r["FPR"]), (asr, r["ASR"])]


@claim("eq:mt",
       r"m_t=\frac{\delta}{\rho}\big(1-(1-\rho)^t\big)")
def _(Q: Params):
    return [(lit_m_t(t, Q.rho, Q.delta), th.m_load(t, Q.rho, Q.delta)) for t in (1, 3, 6)]


@claim("eq:msum",
       r"\sum_{t=0}^{T-1}m_t=\frac{\delta}{\rho}\Big(T-\frac{1-(1-\rho)^T}{\rho}\Big)")
def _(Q: Params):
    return [(lit_m_sum(Q.T, Q.rho, Q.delta), th.m_sum(Q.T, Q.rho, Q.delta))]


@claim("eq:HT",
       r"H_T=a\,x\Big[T+\frac{b\,\delta}{\rho}\Big(T-\frac{1-(1-\rho)^T}{\rho}\Big)\Big]")
def _(Q: Params):
    x = 0.25
    return [(lit_HT(x, Q.T, Q.rho, Q.delta, Q.b, Q.a),
             th.hazard_sum(x, Q.T, Q.rho, Q.delta, Q.b, Q.a))]


@claim("eq:asrT",
       r"\mathrm{ASR}_T=1-e^{-H_T}")
def _(Q: Params):
    x = 0.25
    H = th.hazard_sum(x, Q.T, Q.rho, Q.delta, Q.b, Q.a)
    return [(lit_asrT(H), th.asr_chain(x, Q.T, Q.rho, Q.delta, Q.b, Q.a))]


@claim("eq:erosionlimit",
       r"\lim_{\rho\to 0}\sum_{t=0}^{T-1}m_t=\frac{\delta\,T(T-1)}{2}")
def _(Q: Params):
    lim = Q.delta * Q.T * (Q.T - 1) / 2.0
    approx = th.m_sum(Q.T, 1e-12, Q.delta)
    return [(approx, lim), (th.m_sum(Q.T, 0.0, Q.delta), lim)]


@claim("eq:foc",
       r"c_F\,\frac{\varphi(\mu+z)}{\varphi(z)}\,x\,\frac{-K'(\rho)}{K(\rho)}=c_\rho,\qquad x=\frac{m}{K(\rho)},\quad m=\frac{-\ln(1-\varepsilon)}{a}")
def _(Q: Params):
    k = th.kkt_solve(Q, Q.eps)
    # only meaningful at an interior solution; the parameter points are checked to be interior
    if k["status"] != "interior":
        raise AssertionError("formula claim point is not interior: status=%s" % k["status"])
    return [(lit_foc(k["rho"], Q.eps, Q), Q.c_rho)]


@claim("eq:eta",
       r"\eta=\frac{c_F\,\varphi(\mu+z)}{(1-\varepsilon)\,a\,K(\rho)\,\varphi(z)},\qquad \frac{dC^\star}{d\varepsilon}=-\eta")
def _(Q: Params):
    k = th.kkt_solve(Q, Q.eps)
    h = 1e-6
    c_hi = th.kkt_solve(Q, Q.eps + h)["cost"]
    c_lo = th.kkt_solve(Q, Q.eps - h)["cost"]
    dcd = (c_hi - c_lo) / (2 * h)
    return [(lit_eta(k["rho"], Q.eps, Q), k["eta"]), (dcd, -k["eta"])]


@claim("eq:feas",
       r"m\le K(0)=T+\frac{b\,\delta\,T(T-1)}{2}")
def _(Q: Params):
    K0 = Q.T + Q.b * Q.delta * Q.T * (Q.T - 1) / 2.0
    return [(K0, th.erosion_exposure(Q.T, 0.0, Q.delta, Q.b))]


TOL = 1e-9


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
