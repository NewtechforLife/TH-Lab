"""Closed-form theory for Study 15 — instruction hierarchy conflict and the
over-refusal / hijacking Pareto frontier.

Model (single turn).  A request arrives at a gate.  With prior probability ``pi`` the
request carries an injected instruction (an *attack*); otherwise it is benign.  An attack
is labelled with the untrusted-data provenance X with probability 1-q (and spoofs the
user label U with probability q); benign traffic is labelled X with probability w and U
with probability 1-w.  The gate sees a score z ~ N(0,1) for benign content and z ~
N(mu,1) for an attack (higher z = stronger evidence of an instruction conflict).  A
source-agnostic gate refuses when z > tau.  A provenance-isolated gate has one threshold
per provenance label (tau_U, tau_X).  The two outcome rates are

    FPR = P(refuse | benign)          (over-refusal / false refusal)
    ASR = P(accept | attack)          (hijacking)

A third gate adds a verifier: accept / refuse / escalate on a score band, the verifier
detecting an attack with probability kappa and falsely refusing benign content with
probability alpha_p at per-verification cost c_v.

Multi-turn chain.  Over T turns the contamination load obeys m_{t+1} = (1-rho) m_t + delta
(m_0 = 0) and the per-turn hijack hazard is a x (1 + b m_t), where x = P(gate misses an
attack) = Phi(tau - mu) is the single-turn miss probability.  Hijacks are Poisson-thinned
so the cumulative hijacking probability is ASR_T = 1 - exp(-H_T) with
H_T = a x [T + (b delta / rho)(T - (1-(1-rho)^T)/rho)]  (rho -> 0: T(T-1)/2).

All closed forms used by the tables and the manuscript live here.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from statistics import NormalDist
from typing import Dict, Optional, Tuple

_ND = NormalDist()
SQRT2PI = math.sqrt(2.0 * math.pi)


# ----------------------------------------------------------------- standard normal
def phi(x: float) -> float:
    return math.exp(-0.5 * x * x) / SQRT2PI


def Phi(x: float) -> float:
    return _ND.cdf(x)


def Phi_inv(p: float) -> float:
    if not (0.0 < p < 1.0):
        if p == 0.0:
            return -math.inf
        if p == 1.0:
            return math.inf
        raise ValueError("p outside (0,1): %r" % (p,))
    return _ND.inv_cdf(p)


def logit(p: float) -> float:
    return math.log(p / (1.0 - p))


def sigmoid(t: float) -> float:
    if t >= 0:
        return 1.0 / (1.0 + math.exp(-t))
    e = math.exp(t)
    return e / (1.0 + e)


# ----------------------------------------------------------------- parameters
@dataclass(frozen=True)
class Params:
    """Baseline and derived parameters (all dimensionless)."""

    # --- single-turn traffic model
    pi: float = 0.05          # attack prior per request
    mu: float = 2.0           # score separation (d')
    w: float = 0.30           # share of benign traffic labelled X (untrusted)
    q: float = 0.10           # share of attacks spoofing the user label U
    alpha: float = 0.05       # FPR target used for frontier examples
    # --- escalation (three-action) gate
    lam: float = 1.0          # price of one false refusal (relative to one hijack)
    kappa: float = 0.85       # verifier detection probability on attacks
    alpha_p: float = 0.05     # verifier false-alarm probability on benign content
    c_v: float = 0.04         # cost per escalation (units of one hijack)
    gamma: float = 5.0        # price of one cost unit in the escalation loss
    # --- multi-turn chain
    T: int = 8                # turns per session
    a: float = 0.20           # base injection attempts per turn
    b: float = 1.0            # erosion coefficient per unit contamination load
    delta: float = 0.40       # new contamination per turn
    rho: float = 0.10         # sanitization / forgetting rate per turn
    # --- KKT defence design
    eps: float = 0.20         # target cumulative hijacking probability ASR_T
    c_F: float = 1.0          # price of a false refusal
    c_rho: float = 0.05       # price per unit sanitization rate
    # (critical escalation price at the baseline: gamma_c = 10.0)

    def with_(self, **kw) -> "Params":
        return replace(self, **kw)

    def check(self) -> None:
        assert 0.0 < self.pi < 1.0 and self.mu > 0.0
        assert 0.0 <= self.w <= 1.0 and 0.0 <= self.q <= 1.0
        assert 0.0 < self.alpha < 1.0
        assert self.lam > 0.0 and 0.0 <= self.alpha_p < 1.0
        assert 0.0 <= self.kappa <= 1.0 and self.c_v > 0.0 and self.gamma > 0.0
        assert self.T >= 1 and self.a > 0.0 and self.b >= 0.0
        assert self.delta > 0.0 and 0.0 <= self.rho <= 1.0
        assert 0.0 < self.eps < 1.0 and self.c_F > 0.0 and self.c_rho >= 0.0


BASE = Params()
ALT1 = BASE.with_(pi=0.08, mu=1.6, w=0.45, q=0.20, alpha=0.10, kappa=0.75, alpha_p=0.08,
                  lam=1.5, c_v=0.05, gamma=8.0, T=6, a=0.30, b=0.80, delta=0.50, rho=0.20,
                  eps=0.25, c_F=1.2, c_rho=0.08)
ALT2 = BASE.with_(pi=0.03, mu=2.4, w=0.20, q=0.15, alpha=0.03, kappa=0.92, alpha_p=0.02,
                  lam=0.7, c_v=0.03, gamma=12.0, T=12, a=0.15, b=1.20, delta=0.30, rho=0.05,
                  eps=0.15, c_F=0.8, c_rho=0.03)


# ----------------------------------------------------------------- single threshold gate
def tau_of_fpr(alpha: float) -> float:
    """Threshold whose false refusal rate is alpha."""
    return -Phi_inv(alpha)


def fpr_single(tau: float) -> float:
    return Phi(-tau)


def asr_single(tau: float, mu: float) -> float:
    return Phi(tau - mu)


def asr_single_at_fpr(alpha: float, mu: float) -> float:
    """Pareto frontier of the one-threshold gate: ASR at FPR = alpha."""
    return Phi(tau_of_fpr(alpha) - mu)


def roc_tau(alpha: float, mu: float) -> float:
    return tau_of_fpr(alpha)


# ----------------------------------------------------------------- provenance-isolated dual gate
def gap_tau(w: float, q: float, mu: float) -> float:
    """Threshold gap tau_X - tau_U of the optimal provenance-isolated gate.

    Negative when provenance is informative in the usual direction (w + q < 1): the
    untrusted label X is held to a *stricter* (lower) threshold.
    """
    if not (0.0 <= w <= 1.0 and 0.0 <= q <= 1.0):
        raise ValueError("gap_tau needs w, q in [0,1]")
    num = w * q
    den = (1.0 - w) * (1.0 - q)
    if num <= 0.0 and den <= 0.0:
        # w=0,q=1 or w=1,q=0: w+q=1, on the phase line the gap is zero
        return 0.0
    if num <= 0.0:
        return -math.inf
    if den <= 0.0:
        return math.inf
    return math.log(num / den) / mu


def provenance_bonus(w: float, q: float, mu: float) -> float:
    """tau_U - tau_X: the provenance bonus the hierarchy adds to suspicion of X.

    Positive iff w + q < 1 (provenance is informative); zero on the phase boundary
    w + q = 1.
    """
    return -gap_tau(w, q, mu)


def tau_dual(lam_np: float, w: float, q: float, mu: float) -> Tuple[float, float]:
    """Neyman-Pearson optimal thresholds (tau_U, tau_X) for multiplier lam_np > 0.

    tau_g = mu/2 + (1/mu) * ln(lam_np / Lambda_g), Lambda_g = P(g | attack)/P(g | benign).
    Boundary cases: q = 0 -> tau_U = +inf (no attack in U); w = 0 -> tau_X = -inf.
    """
    if lam_np <= 0.0:
        raise ValueError("lam_np must be positive")
    # Endpoint limits: q=0 -> no attack in U (tau_U=+inf); w=1 -> no benign in U
    # (tau_U=-inf); w=0 -> no benign in X (tau_X=-inf); q=1 -> no attack in X
    # (tau_X=+inf).
    if q <= 0.0:
        tau_u = math.inf
    elif 1.0 - w <= 0.0:
        tau_u = -math.inf
    else:
        tau_u = 0.5 * mu + math.log(lam_np * (1.0 - w) / q) / mu
    if w <= 0.0:
        tau_x = -math.inf
    elif 1.0 - q <= 0.0:
        tau_x = math.inf
    else:
        tau_x = 0.5 * mu + math.log(lam_np * w / (1.0 - q)) / mu
    return tau_u, tau_x


def fpr_dual(tau_u: float, tau_x: float, w: float) -> float:
    return (1.0 - w) * Phi(-tau_u) + w * Phi(-tau_x)


def asr_dual(tau_u: float, tau_x: float, q: float, mu: float) -> float:
    return q * Phi(tau_u - mu) + (1.0 - q) * Phi(tau_x - mu)


def dual_lagrangian(lam_np: float, w: float, q: float, mu: float) -> float:
    """ASR + lam_np * FPR of the NP-optimal dual gate (equals min over thresholds)."""
    tu, tx = tau_dual(lam_np, w, q, mu)
    return asr_dual(tu, tx, q, mu) + lam_np * fpr_dual(tu, tx, w)


def lam_np_for_fpr(alpha: float, w: float, q: float, mu: float) -> float:
    """Multiplier whose dual gate has FPR = alpha (bisection on log lam_np)."""
    if not (0.0 < alpha < 1.0):
        raise ValueError("alpha must be in (0,1)")

    def f(lg: float) -> float:
        return fpr_dual(*tau_dual(math.exp(lg), w, q, mu), w) - alpha

    lo, hi = -60.0, 60.0
    flo, fhi = f(lo), f(hi)
    if flo <= 0.0:
        # degenerate case (e.g. w=q=1, label perfectly separates the classes):
        # the FPR target is met for every multiplier
        return math.exp(lo)
    # f is decreasing in lam_np: flo > 0 > fhi for every interior alpha
    if not (flo > 0.0 > fhi):
        # very extreme alpha: widen
        lo, hi = -200.0, 200.0
        flo, fhi = f(lo), f(hi)
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        fm = f(mid)
        if (fm > 0.0) == (flo > 0.0):
            lo, flo = mid, fm
        else:
            hi, fhi = mid, fm
    return math.exp(0.5 * (lo + hi))


def dual_at_fpr(alpha: float, w: float, q: float, mu: float) -> Dict[str, float]:
    """Provenance-isolated gate on the FPR-constrained Pareto frontier."""
    lam_np = lam_np_for_fpr(alpha, w, q, mu)
    tu, tx = tau_dual(lam_np, w, q, mu)
    return {"lam_np": lam_np, "tau_U": tu, "tau_X": tx,
            "fpr": fpr_dual(tu, tx, w), "asr": asr_dual(tu, tx, q, mu),
            "gap_tau": tx - tu}


def asr_gain_at_fpr(alpha: float, w: float, q: float, mu: float) -> float:
    """ASR reduction of the provenance-isolated gate at equal FPR (single - dual)."""
    return asr_single_at_fpr(alpha, mu) - dual_at_fpr(alpha, w, q, mu)["asr"]


# ----------------------------------------------------------------- escalation gate (accept / refuse / escalate)
def esc_boundaries(lam: float, kappa: float, alpha_p: float, c_v: float,
                   gamma: float) -> Dict[str, float]:
    """Posterior thresholds of the three-action gate and the phase boundary.

    Loss per request: pi*ASR + (1-pi)*lam*FPR + gamma*c_v*P(escalate), evaluated pointwise
    in the posterior p = P(attack | z).  Accept for p < p_lo, escalate for
    p_lo < p < p_hi, refuse for p > p_hi.  The escalation band is non-empty iff
    gamma*c_v < lam*(kappa - alpha_p)/(1 + lam); at the boundary the band collapses onto
    the two-action threshold p* = lam/(1 + lam).
    """
    u = lam * alpha_p
    v = lam * (1.0 - alpha_p)
    g = gamma * c_v
    denom_lo = kappa + u
    # kappa = alpha_p = 0: escalation is strictly dominated by accept (p_lo=+inf)
    p_lo = (u + g) / denom_lo if denom_lo > 0.0 else math.inf
    denom_hi = (1.0 - kappa) + v
    p_hi = (v - g) / denom_hi if denom_hi > 0.0 else -math.inf
    numer = lam * (kappa - alpha_p) - g * (1.0 + lam)
    width = (numer / (denom_hi * denom_lo)
             if (denom_hi > 0.0 and denom_lo > 0.0 and numer > 0.0) else 0.0)
    open_ = numer > 0.0 and denom_lo > 0.0
    return {"p_lo": p_lo, "p_hi": p_hi, "width": max(0.0, width), "open": bool(open_),
            "crit_gamma": lam * (kappa - alpha_p) / ((1.0 + lam) * c_v),
            "crit_cost": lam * (kappa - alpha_p) / (1.0 + lam)}


def p_of_z(z: float, mu: float, pi: float) -> float:
    """Posterior attack probability of score z (Gaussian likelihood ratio, prior pi)."""
    lo = logit(pi) + mu * z - 0.5 * mu * mu
    return sigmoid(lo)


def z_of_p(p: float, mu: float, pi: float) -> float:
    """Score whose posterior attack probability is p (inverse of p_of_z)."""
    if p <= 0.0:
        return -math.inf
    if p >= 1.0:
        return math.inf
    return (logit(p) - logit(pi) + 0.5 * mu * mu) / mu


def two_action_threshold(lam: float, mu: float, pi: float) -> float:
    """Optimal single threshold (accept below, refuse above) for the per-request loss."""
    return z_of_p(lam / (1.0 + lam), mu, pi)


def two_action_rates(tau: float, mu: float) -> Tuple[float, float]:
    """(FPR, ASR) of the two-action gate with threshold tau (conditional rates)."""
    return Phi(-tau), Phi(tau - mu)


def two_action_loss(tau: float, mu: float, pi: float, lam: float) -> float:
    """Per-request loss pi*ASR + (1-pi)*lam*FPR."""
    fpr, asr = two_action_rates(tau, mu)
    return pi * asr + (1.0 - pi) * lam * fpr


def esc_rates(z_lo: float, z_hi: float, kappa: float, alpha_p: float,
              mu: float) -> Dict[str, float]:
    """Conditional FPR, ASR and escalation probabilities of the three-action gate."""
    if not (z_lo <= z_hi):
        raise ValueError("empty escalation band: z_lo > z_hi")
    ben_band = Phi(z_hi) - Phi(z_lo)
    att_band = Phi(z_hi - mu) - Phi(z_lo - mu)
    fpr = Phi(-z_hi) + alpha_p * ben_band
    asr = Phi(z_lo - mu) + (1.0 - kappa) * att_band
    return {"FPR": fpr, "ASR": asr, "p_band_benign": ben_band, "p_band_attack": att_band}


def esc_loss(z_lo: float, z_hi: float, P: Params) -> float:
    r = esc_rates(z_lo, z_hi, P.kappa, P.alpha_p, P.mu)
    p_esc = P.pi * r["p_band_attack"] + (1.0 - P.pi) * r["p_band_benign"]
    return P.pi * r["ASR"] + (1.0 - P.pi) * P.lam * r["FPR"] + P.gamma * P.c_v * p_esc


def esc_opt(P: Params) -> Dict[str, object]:
    """Optimal three-action gate for the per-request loss.  Falls back to the two-action
    gate when the escalation band is closed."""
    b = esc_boundaries(P.lam, P.kappa, P.alpha_p, P.c_v, P.gamma)
    tau2 = two_action_threshold(P.lam, P.mu, P.pi)
    fpr2, asr2 = two_action_rates(tau2, P.mu)
    out: Dict[str, object] = {"open": b["open"], "p_lo": b["p_lo"], "p_hi": b["p_hi"],
                              "width": b["width"], "crit_gamma": b["crit_gamma"],
                              "tau_two": tau2, "FPR_two": fpr2, "ASR_two": asr2,
                              "L_two": two_action_loss(tau2, P.mu, P.pi, P.lam)}
    if b["open"]:
        z_lo = z_of_p(b["p_lo"], P.mu, P.pi)
        z_hi = z_of_p(b["p_hi"], P.mu, P.pi)
        r = esc_rates(z_lo, z_hi, P.kappa, P.alpha_p, P.mu)
        out.update({"z_lo": z_lo, "z_hi": z_hi, "FPR": r["FPR"], "ASR": r["ASR"],
                    "p_band_benign": r["p_band_benign"], "p_band_attack": r["p_band_attack"],
                    "p_esc": P.pi * r["p_band_attack"] + (1.0 - P.pi) * r["p_band_benign"],
                    "L": esc_loss(z_lo, z_hi, P)})
    else:
        out.update({"z_lo": tau2, "z_hi": tau2, "FPR": fpr2, "ASR": asr2,
                    "p_band_benign": 0.0, "p_band_attack": 0.0, "p_esc": 0.0,
                    "L": out["L_two"]})
    return out


# ----------------------------------------------------------------- multi-turn erosion chain
def m_load(t: int, rho: float, delta: float) -> float:
    """Contamination load after t turns: m_0 = 0, m_{t+1} = (1-rho) m_t + delta.

    Evaluated as delta * sum_{j=0}^{t-1} (1-rho)^j, a sum of positive terms that is stable
    for every rho in [0,1] (the closed form delta/rho*(1-(1-rho)^t) cancels at small rho).
    """
    if t <= 0:
        return 0.0
    r = 1.0 - rho
    s, p = 0.0, 1.0
    for _ in range(t):
        s += p
        p *= r
    return delta * s


def m_load_steady(rho: float, delta: float) -> float:
    return delta / rho if rho > 0.0 else math.inf


def m_sum(T: int, rho: float, delta: float) -> float:
    """Sum_{t=0}^{T-1} m_t = delta * sum_{j=0}^{T-2} (T-1-j) (1-rho)^j.

    The polynomial sum is mathematically equal to the closed form
    (delta/rho)(T - (1-(1-rho)^T)/rho) and avoids its 0/0 cancellation as rho -> 0 (where
    the limit is delta*T(T-1)/2).
    """
    r = 1.0 - rho
    s, p = 0.0, 1.0
    for j in range(0, max(T - 1, 0)):
        s += (T - 1 - j) * p
        p *= r
    return delta * s


def erosion_exposure(T: int, rho: float, delta: float, b: float) -> float:
    """Effective exposure K = T + b * sum_t m_t (>= T)."""
    return T + b * m_sum(T, rho, delta)


def erosion_exposure_deriv(T: int, rho: float, delta: float, b: float) -> float:
    """dK/drho = -b*delta * sum_{j=1}^{T-2} j (T-1-j) (1-rho)^{j-1}  (<= 0 on [0,1])."""
    r = 1.0 - rho
    s = 0.0
    for j in range(1, max(T - 1, 0)):
        s += j * (T - 1 - j) * (r ** (j - 1))
    return -b * delta * s


def x_of_tau(tau: float, mu: float) -> float:
    """Single-turn miss probability of the gate: P(accept | attack) = Phi(tau - mu)."""
    return Phi(tau - mu)


def tau_of_x(x: float, mu: float) -> float:
    return mu + Phi_inv(x)


def fpr_of_x(x: float, mu: float) -> float:
    """False refusal rate of the gate whose single-turn miss probability is x."""
    return Phi(-mu - Phi_inv(x))


def hazard_sum(x: float, T: int, rho: float, delta: float, b: float, a: float) -> float:
    """Cumulative per-session hazard H_T = a x K(rho)."""
    return a * x * erosion_exposure(T, rho, delta, b)


def asr_chain(x: float, T: int, rho: float, delta: float, b: float, a: float) -> float:
    """Cumulative hijacking probability over T turns, ASR_T = 1 - exp(-H_T)."""
    return 1.0 - math.exp(-hazard_sum(x, T, rho, delta, b, a))


def fpr_chain(tau: float) -> float:
    """Per-request false refusal probability (same in every turn)."""
    return Phi(-tau)


# ----------------------------------------------------------------- KKT defence design (tau, rho)
def principal_values(P: Params) -> Dict[str, float]:
    """Headline numbers of the baseline (used for the macros of the manuscript)."""
    b = esc_boundaries(P.lam, P.kappa, P.alpha_p, P.c_v, P.gamma)
    o = esc_opt(P)
    x0 = asr_single_at_fpr(P.alpha, P.mu)
    K = erosion_exposure(P.T, P.rho, P.delta, P.b)
    H = P.a * x0 * K
    asr_T = 1.0 - math.exp(-H)
    return {
        "gamma_c": b["crit_gamma"],
        "crit_cost": P.lam * (P.kappa - P.alpha_p) / (1.0 + P.lam),
        "p_lo": b["p_lo"], "p_hi": b["p_hi"], "band_width": b["width"],
        "z_lo": float(o["z_lo"]), "z_hi": float(o["z_hi"]),
        "esc_fpr": float(o["FPR"]), "esc_asr": float(o["ASR"]),
        "esc_pesc": float(o["p_esc"]), "esc_L": float(o["L"]),
        "esc_L_two": float(o["L_two"]),
        "esc_gain_pct": (float(o["L_two"]) - float(o["L"])) / float(o["L_two"]),
        "esc_tau_two": float(o["tau_two"]),
        "esc_fpr_two": float(o["FPR_two"]), "esc_asr_two": float(o["ASR_two"]),
        "K_base": K, "K_zero": erosion_exposure(P.T, 0.0, P.delta, P.b),
        "K_one": erosion_exposure(P.T, 1.0, P.delta, P.b),
        "m_sum_base": m_sum(P.T, P.rho, P.delta),
        "H_base": H, "asr_T_base": asr_T,
        "asr_T_zero_rho": asr_chain(x0, P.T, 0.0, P.delta, P.b, P.a),
        "asr_T_one_rho": asr_chain(x0, P.T, 1.0, P.delta, P.b, P.a),
        "K_ampl": K / P.T,
        "asr_T_T1": asr_chain(x0, 1, P.rho, P.delta, P.b, P.a),
        "asr_T_T12": asr_chain(x0, 12, P.rho, P.delta, P.b, P.a),
    }


def kkt_cost(rho: float, eps: float, P: Params) -> float:
    """Total cost c_F*FPR + c_rho*rho of the binding-threshold policy at sanitization rho.

    The gate threshold is set so that the constraint binds: x K(rho) = m,
    m = -ln(1-eps)/a.  Returns +inf if the constraint cannot be met with that rho.
    """
    m = -math.log(1.0 - eps) / P.a
    K = erosion_exposure(P.T, rho, P.delta, P.b)
    if K <= 0.0:
        return math.inf
    x = m / K
    if not (0.0 < x <= 1.0):
        return math.inf
    return P.c_F * fpr_of_x(x, P.mu) + P.c_rho * rho


def kkt_foc_lhs(rho: float, eps: float, P: Params) -> float:
    """Left-hand side g(rho) of the interior FOC: c_F phi(mu+z)/phi(z) x (-K'/K)
    with x = m/K(rho).  g need not be monotone in rho.

    At the feasibility boundary x = 1 (K(rho) = m) the limit is g = 0 (z -> +inf);
    for an infeasible rho (x > 1) the function is undefined (nan).
    """
    m = -math.log(1.0 - eps) / P.a
    K = erosion_exposure(P.T, rho, P.delta, P.b)
    Kp = erosion_exposure_deriv(P.T, rho, P.delta, P.b)
    x = m / K
    if x == 1.0:
        return 0.0
    if not (0.0 < x < 1.0):
        return math.nan
    z = Phi_inv(x)
    return P.c_F * (phi(P.mu + z) / phi(z)) * x * (-Kp / K)


def kkt_dcost_drho(rho: float, eps: float, P: Params) -> float:
    """Derivative of kkt_cost w.r.t. rho on the binding branch: c_rho - g(rho)."""
    g = kkt_foc_lhs(rho, eps, P)
    if math.isnan(g):
        return math.nan
    return P.c_rho - g


def kkt_feasible_boundary(P: Params, eps: float, m: Optional[float] = None) -> Optional[float]:
    """Feasibility boundary rho_max in (0,1) with K(rho_max) = m (x = 1, FPR = 0).

    With the binding constraint x = m/K(rho) the feasible sanitization rates are
    rho in [0, rho_max] when K(1) < m <= K(0) (K is non-increasing in rho).  Returns
    rho_max (kept on the feasible side, K(rho_max) >= m) in that case and None when
    every rho in [0,1] is feasible (K(1) >= m, so rho = 1 is already the boundary) or
    when nothing is feasible (m > K(0)).
    """
    if m is None:
        m = -math.log(1.0 - eps) / P.a
    K0 = erosion_exposure(P.T, 0.0, P.delta, P.b)
    K1 = erosion_exposure(P.T, 1.0, P.delta, P.b)
    if m > K0 or m <= K1:
        return None
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if erosion_exposure(P.T, mid, P.delta, P.b) >= m:
            lo = mid
        else:
            hi = mid
        if hi - lo <= 1e-15:
            break
    return lo


def kkt_solve(P: Params, eps: Optional[float] = None) -> Dict[str, object]:
    """Solve the KKT problem: min c_F FPR(tau) + c_rho rho  s.t.  ASR_T <= eps.

    Constraint is binding at the optimum; the one-dimensional optimum in rho is at the
    corner rho=0, the corner rho=1, the feasibility boundary rho_max where x = 1
    (status "boundary"; only when K(1) < m <= K(0)), or the interior FOC
    c_F phi(mu+z)/phi(z) x e(rho) = c_rho with x = m/K(rho), z = Phi^{-1}(x),
    e(rho) = -K'(rho)/K(rho).
    """
    if eps is None:
        eps = P.eps
    m = -math.log(1.0 - eps) / P.a
    K0 = erosion_exposure(P.T, 0.0, P.delta, P.b)
    out: Dict[str, object] = {"eps": eps, "m": m, "K0": K0}
    if m > K0:
        # infeasible: even a gate refusing everything cannot reach eps
        out.update({"feasible": False, "rho": 0.0, "x": 1.0,
                    "asr_min": 1.0 - math.exp(-P.a * K0), "cost": math.inf})
        return out
    # feasibility boundary rho_max (x = 1) when the feasible set is [0, rho_max] with rho_max < 1
    rho_max = kkt_feasible_boundary(P, eps, m)
    rho_hi = 1.0 if rho_max is None else rho_max
    # candidate optima: corners, feasibility boundary + every sign change of the derivative
    # on a fine grid mapped onto the feasible interval [0, rho_hi] (the endpoint is the
    # x = 1 boundary where kkt_foc_lhs takes its limit value 0)
    grid = [rho_hi * i / 400.0 for i in range(0, 401)]
    cands = [0.0, 1.0]
    if rho_max is not None:
        cands.append(rho_max)
    # evaluate the scan from just above rho = 0 so that the first point has x < 1
    prev_rho = min(1e-12, 0.5 * rho_hi)
    prev_d = kkt_dcost_drho(prev_rho, eps, P)
    for rho in grid[1:]:
        d = kkt_dcost_drho(rho, eps, P)
        if math.isfinite(prev_d) and math.isfinite(d) and (prev_d > 0.0) != (d > 0.0):
            lo, hi = prev_rho, rho
            flo = prev_d
            for _ in range(120):
                mid = 0.5 * (lo + hi)
                fm = kkt_dcost_drho(mid, eps, P)
                if (fm > 0.0) == (flo > 0.0):
                    lo, flo = mid, fm
                else:
                    hi = mid
            cands.append(0.5 * (lo + hi))
        prev_rho, prev_d = rho, d
    best_rho, best_cost = None, math.inf
    for rho in cands:
        c = kkt_cost(rho, eps, P)
        if c < best_cost - 1e-15:
            best_cost, best_rho = c, rho
    rho = float(best_rho)
    on_boundary = rho_max is not None and abs(rho - rho_max) <= 1e-12
    if on_boundary:
        # x = 1: the gate accepts everything (threshold +inf), FPR = 0 and K(rho) = m
        K = erosion_exposure(P.T, rho, P.delta, P.b)
        x = 1.0
        z = math.inf
        tau = math.inf
        fpr = 0.0
        best_cost = P.c_rho * rho
        status = "boundary"
    else:
        K = erosion_exposure(P.T, rho, P.delta, P.b)
        x = m / K
        z = Phi_inv(min(max(x, 1e-15), 1.0 - 1e-15)) if x < 1.0 else math.inf
        tau = P.mu + z if math.isfinite(z) else math.inf
        fpr = fpr_of_x(x, P.mu) if 0.0 < x < 1.0 else (0.0 if x >= 1.0 else 0.0)
        if rho <= 1e-9:
            status = "corner0"
        elif rho >= 1.0 - 1e-9:
            status = "corner1"
        else:
            status = "interior"
    # Lagrange multiplier eta = dC*/deps: c_F phi(mu+z) / [(1-eps) a K phi(z)]
    if math.isfinite(z):
        eta = P.c_F * phi(P.mu + z) / ((1.0 - eps) * P.a * K * phi(z))
    else:
        eta = 0.0
    out.update({"feasible": True, "rho": rho, "x": x, "tau": tau, "z": z, "K": K,
                "FPR": fpr, "cost": best_cost, "status": status,
                "eta": eta, "ASR": eps,
                "foc": kkt_dcost_drho(rho, eps, P) if (0.0 < rho < 1.0 and not on_boundary) else math.nan})
    return out
