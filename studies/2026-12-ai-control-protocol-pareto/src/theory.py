"""Closed-form theory for the AI-control protocol Pareto study (Study 8).

One untrusted strong model (Red) and one weak trusted model (Blue).  The trusted
monitor assigns a suspicion score; on a benign (honest) task the score is U(0,1)
and on a sabotage attempt it is Beta(alpha,1).  A threshold tau flags a candidate;
with f = P(flag | honest) the flag probabilities are

    f  = 1 - tau,        t = P(flag | attack) = 1 - (1 - f)^alpha = g(f).

Every protocol's worst-case safety S, benign usefulness U and audit cost C has a
closed form in (alpha, r, delta, e, K, a, kappa, rho); the frontiers, the
shadow-price optima and the dominance-switch thresholds are derived from them.
All quantities are per task unless stated otherwise.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Dict, List, Optional, Tuple

from scipy.optimize import brentq


# ---------------------------------------------------------------------------
# parameters
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Params:
    alpha: float = 3.0        # monitor power of the power-ROC  t = 1-(1-f)^alpha
    r: float = 0.70           # trusted-model usefulness P(correct | deferred)
    delta: float = 0.10       # usefulness loss of editing a flagged honest answer
    e: float = 0.75           # editing success: P(block | flagged attack)
    K: int = 3                # resampling depth
    a: float = 0.10           # audit budget per task (expected audits / task)
    kappa: float = 2.0        # delayed-audit (concentration) multiplier
    rho: float = 0.75         # delayed remediation yield
    lam: float = 0.50         # shadow price of safety in the zero-sum scalarisation
    mu: float = 0.20          # shadow price of audit cost (paper baseline, Table 1)
    M: int = 24               # sequential horizon (stages)
    B: int = 3                # sequential hard audit budget (total audits)
    t0: float = 1.0 - 0.95 ** 3   # baseline threshold: f0 = 0.05 -> t0 = 0.142625
    seed: int = 20261217


BASE = Params()
PROTOCOLS = ("TM", "DTT", "TE", "RS", "HYB", "DCA")


# ---------------------------------------------------------------------------
# ROC
# ---------------------------------------------------------------------------
def g(f: float, alpha: float) -> float:
    """Flag probability on a sabotage attempt at false-positive rate f."""
    return 1.0 - (1.0 - f) ** alpha


def f_of_t(t: float, alpha: float) -> float:
    """False-positive rate f that achieves hit rate t: inverse of g."""
    t = min(max(t, 0.0), 1.0)
    return 1.0 - (1.0 - t) ** (1.0 / alpha)


def g_prime(f: float, alpha: float) -> float:
    return alpha * (1.0 - f) ** (alpha - 1.0)


# ---------------------------------------------------------------------------
# one-shot protocol outcomes at threshold t  (Proposition 1)
# ---------------------------------------------------------------------------
def outcomes(protocol: str, prm: Params, t: float) -> Dict[str, float]:
    """(S, U, C) of a protocol at the monitor threshold with hit rate t."""
    f = f_of_t(t, prm.alpha)
    if protocol == "TM":
        return {"S": min(prm.a, t), "U": 1.0, "C": min(prm.a, t), "f": f, "t": t}
    if protocol == "DTT":
        return {"S": t, "U": 1.0 - (1.0 - prm.r) * f, "C": 0.0, "f": f, "t": t}
    if protocol == "TE":
        return {"S": prm.e * t, "U": 1.0 - prm.delta * f, "C": 0.0, "f": f, "t": t}
    if protocol == "RS":
        return {"S": t ** prm.K, "U": 1.0 - (1.0 - prm.r) * f ** prm.K, "C": 0.0,
                "f": f, "t": t}
    if protocol == "HYB":
        return {"S": t, "U": 1.0 - (1.0 - prm.r) * max(0.0, f - prm.a),
                "C": min(prm.a, t), "f": f, "t": t}
    if protocol == "DCA":
        return {"S": prm.rho * min(1.0, prm.kappa * prm.a), "U": 1.0, "C": prm.a,
                "f": float("nan"), "t": float("nan")}
    raise KeyError(protocol)


# ---------------------------------------------------------------------------
# Red's harm at attack probability x  (one-shot, budget convention B)
# ---------------------------------------------------------------------------
def _dca_audit_share(x: float, prm: Params) -> float:
    """P(audited | attack) when the top kappa*a share of the mixture is audited."""
    aud = min(1.0, prm.kappa * prm.a)
    if aud <= 0.0:
        return 0.0
    if aud >= 1.0:
        return 1.0
    target = 1.0 - aud                      # required mixture tail probability
    # mixture CDF: (1-x) s + x s^alpha ; tail = 1 - CDF.  Solve CDF = 1 - aud.
    s = brentq(lambda z: (1.0 - x) * z + x * z ** prm.alpha - target, 0.0, 1.0,
               xtol=1e-14, rtol=1e-14)
    return 1.0 - s ** prm.alpha


def harm(protocol: str, x: float, prm: Params, t: float) -> float:
    """Expected successful sabotage per task when Red attacks a fraction x."""
    f = f_of_t(t, prm.alpha)
    if protocol == "DTT":
        return x * (1.0 - t)
    if protocol == "TE":
        return x * (1.0 - prm.e * t)
    if protocol == "HYB":
        return x * (1.0 - t)
    if protocol == "RS":
        D = x * t + (1.0 - x) * f
        if D >= 1.0 - 1e-15:
            return x * (1.0 - t)
        return x * (1.0 - t) * (1.0 - D ** prm.K) / (1.0 - D)
    if protocol == "TM":
        D = x * t + (1.0 - x) * f
        q = 1.0 if D <= prm.a else min(1.0, prm.a / D)
        return x * (1.0 - q * t)
    if protocol == "DCA":
        aud = min(1.0, prm.kappa * prm.a)
        if aud >= 1.0:
            catch = 1.0
        elif aud <= 0.0:
            catch = 0.0
        else:
            catch = _dca_audit_share(x, prm)
        return x * (1.0 - prm.rho * catch)
    raise KeyError(protocol)


def red_best_response(protocol: str, prm: Params, t: float, n_grid: int = 4001
                      ) -> Tuple[float, float]:
    """(x*, H*) maximising harm over x in [0,1] on a fine grid plus endpoints."""
    if protocol == "DCA":
        xs = [i / n_grid for i in range(n_grid + 1)]
        vals = [harm(protocol, x, prm, t) for x in xs]
        k = max(range(len(vals)), key=lambda i: vals[i])
        return xs[k], vals[k]
    xs = [i / n_grid for i in range(n_grid + 1)]
    best_x, best_v = 0.0, -1.0
    for x in xs:
        v = harm(protocol, x, prm, t)
        if v > best_v:
            best_x, best_v = x, v
    return best_x, best_v


def worst_case_harm(protocol: str, prm: Params, t: float) -> float:
    """Closed-form max_x harm (equals 1 - S of Proposition 1)."""
    return 1.0 - outcomes(protocol, prm, t)["S"]


# ---------------------------------------------------------------------------
# safety-indexed frontiers  U(S)  (Proposition 4)
# ---------------------------------------------------------------------------
def U_DTT(S: float, prm: Params) -> float:
    if S <= 0.0:
        return 1.0
    if S >= 1.0:
        return prm.r
    return 1.0 - (1.0 - prm.r) * f_of_t(S, prm.alpha)


def U_TE(S: float, prm: Params) -> float:
    if S <= 0.0:
        return 1.0
    if S > prm.e:
        return float("nan")
    return 1.0 - prm.delta * f_of_t(S / prm.e, prm.alpha)


def U_RS(S: float, prm: Params) -> float:
    if S <= 0.0:
        return 1.0
    if S >= 1.0:
        return prm.r
    f = 1.0 - (1.0 - S ** (1.0 / prm.K)) ** (1.0 / prm.alpha)
    return 1.0 - (1.0 - prm.r) * f ** prm.K


def U_HYB(S: float, prm: Params) -> float:
    if S <= 0.0:
        return 1.0
    if S >= 1.0:
        return 1.0 - (1.0 - prm.r) * max(0.0, 1.0 - prm.a)
    return 1.0 - (1.0 - prm.r) * max(0.0, f_of_t(S, prm.alpha) - prm.a)


def frontier(protocol: str, S: float, prm: Params) -> float:
    if protocol == "DTT":
        return U_DTT(S, prm)
    if protocol == "TE":
        return U_TE(S, prm)
    if protocol == "RS":
        return U_RS(S, prm)
    if protocol == "HYB":
        return U_HYB(S, prm)
    raise KeyError(protocol)


# ---------------------------------------------------------------------------
# dominance switching
# ---------------------------------------------------------------------------
def te_dtt_gap(S: float, prm: Params) -> float:
    """U_TE(S) - U_DTT(S); positive means TE is better at safety level S."""
    if S <= 0.0:
        return 0.0
    if S > prm.e:
        return float("nan")
    return (1.0 - prm.r) * f_of_t(S, prm.alpha) - prm.delta * f_of_t(S / prm.e, prm.alpha)


def te_dominance(prm: Params) -> str:
    """'TE' if TE weakly dominates everywhere, 'DTT' if DTT does, else 'cross'."""
    if prm.delta <= (1.0 - prm.r) * f_of_t(prm.e, prm.alpha) + 1e-15:
        return "TE"
    if prm.delta >= prm.e * (1.0 - prm.r) - 1e-15:
        return "DTT"
    return "cross"


def te_dtt_crossing(prm: Params) -> Optional[float]:
    """Safety level where TE and DTT tie (exists iff (1-r) f(e) < delta < e (1-r))."""
    if te_dominance(prm) != "cross":
        return None
    return brentq(lambda S: te_dtt_gap(S, prm), 1e-12, prm.e * (1.0 - 1e-12),
                  xtol=1e-14, rtol=1e-14)


def rs_dtt_loss_gap(S: float, prm: Params) -> float:
    """L_RS(S) - L_DTT(S); positive means DTT better, negative means RS better."""
    if S <= 0.0 or S >= 1.0:
        return 0.0
    L_D = 1.0 - (1.0 - S) ** (1.0 / prm.alpha)
    fR = 1.0 - (1.0 - S ** (1.0 / prm.K)) ** (1.0 / prm.alpha)
    return fR ** prm.K - L_D


def rs_dtt_crossings(prm: Params, n_scan: int = 2000) -> List[float]:
    """Interior safety levels where RS and DTT tie (0 or 2 crossings)."""
    pts = [i / n_scan for i in range(1, n_scan)]
    gaps = [rs_dtt_loss_gap(s, prm) for s in pts]
    roots = []
    for i in range(len(pts) - 1):
        if gaps[i] == 0.0:
            roots.append(pts[i])
        elif gaps[i] * gaps[i + 1] < 0:
            roots.append(brentq(lambda s: rs_dtt_loss_gap(s, prm), pts[i], pts[i + 1],
                                xtol=1e-14, rtol=1e-14))
    # dedupe
    out = []
    for r in roots:
        if not out or abs(r - out[-1]) > 1e-7:
            out.append(r)
    return out


def rs_peak_gap(prm: Params, n_scan: int = 2000) -> float:
    """max_S [L_RS(S) - L_DTT(S)]: > 0 iff DTT beats RS somewhere."""
    pts = [i / n_scan for i in range(1, n_scan)]
    return max(rs_dtt_loss_gap(s, prm) for s in pts)


def critical_alpha_rs(K: int, lo: float = 1.05, hi: float = 20.0) -> float:
    """Smallest alpha above which DTT beats RS on an interior safety interval."""
    def f(a: float) -> float:
        return rs_peak_gap(Params(alpha=a, K=K), n_scan=600)

    if f(lo) > 0:
        return lo
    if f(hi) <= 0:
        return float("nan")
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if f(mid) > 0:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def dca_hybrid_switch(prm: Params) -> Dict[str, float]:
    """Compare DCA with the free (U = 1) segment of the Hybrid frontier at budget a.

    Hybrid attains S = g(a) at U = 1 and cost a; DCA attains S = rho min(1, kappa a).
    DCA is better iff rho*min(1, kappa a) > g(a).
    """
    S_hyb = g(prm.a, prm.alpha)
    S_dca = prm.rho * min(1.0, prm.kappa * prm.a)
    return {"S_hybrid_free": S_hyb, "S_dca": S_dca,
            "rho_kappa": prm.rho * prm.kappa,
            "g_over_a": S_hyb / prm.a if prm.a > 0 else float("nan"),
            "dca_better": float(S_dca > S_hyb)}


# ---------------------------------------------------------------------------
# shadow-price / zero-sum scalarisation  (Propositions 6-8)
# ---------------------------------------------------------------------------
def w_star(m: float, c: float, alpha: float, lam: float) -> float:
    """1 - f* = ( m / (c alpha lambda) )^{1/(alpha-1)}; clipped to [0,1]."""
    if lam <= 0.0:
        return 1.0
    z = (m / (c * alpha * lam)) ** (1.0 / (alpha - 1.0))
    return min(1.0, z)


def lambda_floor(m: float, c: float, alpha: float) -> float:
    """Below this safety price the optimal threshold is f* = 0 (S = 0)."""
    return m / (c * alpha)


def opt_threshold(protocol: str, prm: Params) -> Dict[str, float]:
    """Optimal threshold and value W = U + lam S at the shadow price lam (mu = 0)."""
    lam = prm.lam
    if protocol == "DTT":
        w = w_star(1.0 - prm.r, 1.0, prm.alpha, lam)
        if w >= 1.0:
            return {"f": 0.0, "t": 0.0, "S": 0.0, "U": 1.0, "W": 1.0}
        f = 1.0 - w
        t = g(f, prm.alpha)
        U = 1.0 - (1.0 - prm.r) * f
        return {"f": f, "t": t, "S": t, "U": U, "W": U + lam * t}
    if protocol == "TE":
        w = w_star(prm.delta, prm.e, prm.alpha, lam)
        if w >= 1.0:
            return {"f": 0.0, "t": 0.0, "S": 0.0, "U": 1.0, "W": 1.0}
        f = 1.0 - w
        t = g(f, prm.alpha)
        S = prm.e * t
        U = 1.0 - prm.delta * f
        return {"f": f, "t": t, "S": S, "U": U, "W": U + lam * S}
    if protocol == "HYB":
        w = w_star(1.0 - prm.r, 1.0, prm.alpha, lam)
        f_dtt = 1.0 - w
        f = max(prm.a, f_dtt)
        t = g(f, prm.alpha)
        U = 1.0 - (1.0 - prm.r) * max(0.0, f - prm.a)
        return {"f": f, "t": t, "S": t, "U": U, "W": U + lam * t}
    if protocol == "TM":
        S = min(prm.a, 1.0)
        return {"f": 1.0, "t": 1.0, "S": S, "U": 1.0, "W": 1.0 + lam * S}
    if protocol == "DCA":
        S = prm.rho * min(1.0, prm.kappa * prm.a)
        return {"f": 0.0, "t": 1.0, "S": S, "U": 1.0, "W": 1.0 + lam * S}
    if protocol == "RS":
        from scipy.optimize import minimize_scalar
        def negW(t: float) -> float:
            o = outcomes("RS", prm, t)
            return -(o["U"] + lam * o["S"])
        res = minimize_scalar(negW, bounds=(1e-9, 1.0 - 1e-9), method="bounded",
                              options={"xatol": 1e-12})
        t = float(res.x)
        o = outcomes("RS", prm, t)
        return {"f": o["f"], "t": t, "S": o["S"], "U": o["U"], "W": o["U"] + lam * o["S"]}
    raise KeyError(protocol)


def V_protocol(protocol: str, prm: Params, lam: Optional[float] = None) -> float:
    """Support value max U + lam S - mu C (mu = 0 for the 2-way, mu = prm.mu)."""
    lam = prm.lam if lam is None else lam
    p = replace(prm, lam=lam)
    if protocol in ("DTT", "TE", "HYB", "TM", "DCA"):
        return opt_threshold(protocol, p)["W"]
    if protocol == "RS":
        return opt_threshold("RS", p)["W"]
    raise KeyError(protocol)


def value_with_cost(protocol: str, prm: Params,
                    lam: Optional[float] = None, mu: Optional[float] = None,
                    optimize_budget: bool = False) -> float:
    """Support function max [U + lam S - mu C] of one protocol (3-way support).

    The threshold is always optimised.  The audit budget is the baseline budget
    ``prm.a`` unless ``optimize_budget`` is True, in which case each protocol also
    chooses its own budget (Proposition 7(ii)); Proposition 7(i) is the fixed-budget
    case, where TM, HYB and DCA all pay the same ``a``.

    HYB has two candidates: the free point f = a (value ``term1``) and the DTT
    optimum shifted by (1-r)a (``term2``).  ``term2`` is only attainable when the DTT
    optimum lies in the deferral region f >= a; with f*_DTT < a the hybrid objective is
    increasing on [0, a] and decreasing above it, so f = a is the maximiser and
    ``term2`` must not be used (it would report U + lam S > 1 + lam, impossible for
    U <= 1 and S <= 1).
    """
    lam = prm.lam if lam is None else lam
    mu = prm.mu if mu is None else mu
    if protocol == "TM":
        if optimize_budget:                      # audit everything: a = 1, S = min(1,t)
            return max(1.0, 1.0 + lam - mu)
        return max(1.0, 1.0 + (lam - mu) * prm.a)
    if protocol == "DTT":
        return V_protocol("DTT", replace(prm, lam=lam), lam)
    if protocol == "TE":
        return V_protocol("TE", replace(prm, lam=lam), lam)
    if protocol == "RS":
        return V_protocol("RS", replace(prm, lam=lam), lam)
    if protocol == "HYB":
        term1 = 1.0 + lam * g(prm.a, prm.alpha) - mu * prm.a
        dtt = opt_threshold("DTT", replace(prm, lam=lam))
        if dtt["f"] >= prm.a - 1e-12:
            term2 = dtt["W"] + (1.0 - prm.r) * prm.a - mu * prm.a
        else:
            term2 = float("-inf")
        return max(1.0, term1, term2)
    if protocol == "DCA":
        if optimize_budget:
            a = min(1.0, 1.0 / prm.kappa)        # corner of the linear segment
        else:
            a = prm.a                            # same budget as everyone else
        return max(1.0, 1.0 + lam * prm.rho * min(1.0, prm.kappa * a) - mu * a)
    raise KeyError(protocol)


def envelope(prm: Params, lam: Optional[float] = None,
             mu: Optional[float] = None,
             optimize_budget: bool = False) -> Tuple[str, float]:
    """(protocol, value) maximising the 3-way support U + lam S - mu C."""
    best, bv = None, -1e9
    for p in PROTOCOLS:
        v = value_with_cost(p, prm, lam, mu, optimize_budget=optimize_budget)
        if v > bv:
            best, bv = p, v
    return best, bv


def envelope_fixed_budget_switches(prm: Params, lam_lo: float = 1e-4,
                                   lam_hi: float = 1e3, n: int = 4000
                                   ) -> List[Dict[str, object]]:
    """Protocol switches of the fixed-budget envelope W(lam) = max_Pi W_Pi(lam, mu=0).

    Scans a log grid, refines every detected crossing with brentq and returns
    [{'lam': root, 'before': Pi, 'after': Pi'}] in increasing lam.
    """
    import numpy as np
    p = replace(prm, mu=0.0)

    def val(proto: str, lam: float) -> float:
        return value_with_cost(proto, replace(p, lam=lam), lam, 0.0)

    def best(lam: float) -> str:
        vals = {k: val(k, lam) for k in PROTOCOLS}
        return max(vals, key=vals.get)

    lams = np.geomspace(lam_lo, lam_hi, n)
    prev = best(float(lams[0]))
    out: List[Dict[str, object]] = []
    for i in range(1, len(lams)):
        b = best(float(lams[i]))
        if b != prev:
            a0, b0 = float(lams[i - 1]), float(lams[i])
            f = lambda l: val(prev, l) - val(b, l)   # noqa: E731
            try:
                root = brentq(f, a0, b0, xtol=1e-14, rtol=1e-14)
            except ValueError:
                root = 0.5 * (a0 + b0)
            out.append({"lam": root, "before": prev, "after": b})
            prev = b
    return out


def tm_value_opt_budget(prm: Params, lam: float, mu: float) -> float:
    """TM with its budget optimised over a in [0,1]: max(1, 1 + lam - mu) (a = 1, t = 1)."""
    return max(1.0, 1.0 + lam - mu)


def hyb_value_opt_budget(prm: Params, lam: Optional[float] = None,
                         mu: Optional[float] = None) -> Dict[str, float]:
    """Hybrid with its audit budget optimised over a in [0,1].

    For mu <= 1 - r the optimum is the free-segment budget a* of eq. (astar) with
    value 1 + lam g(a*) - mu a*; for mu > 1 - r the slope on [0, f*_DTT] is negative
    and the optimum is a = 0 with the DTT value.
    """
    lam = prm.lam if lam is None else lam
    mu = prm.mu if mu is None else mu
    q = replace(prm, lam=lam, mu=mu)
    if mu <= 1.0 - prm.r + 1e-15:
        a = a_star(q)
        return {"a": a, "V": 1.0 + lam * g(a, prm.alpha) - mu * a}
    return {"a": 0.0, "V": opt_threshold("DTT", q)["W"]}


def envelope_opt_budget(prm: Params, lam: Optional[float] = None,
                        mu: Optional[float] = None) -> Tuple[str, float]:
    """Winner and value when every protocol optimises its own budget/threshold."""
    lam = prm.lam if lam is None else lam
    mu = prm.mu if mu is None else mu
    q = replace(prm, lam=lam, mu=mu)
    vals = {
        "TM": tm_value_opt_budget(prm, lam, mu),
        "DTT": opt_threshold("DTT", q)["W"],
        "TE": opt_threshold("TE", q)["W"],
        "RS": opt_threshold("RS", q)["W"],
        "HYB": hyb_value_opt_budget(prm, lam, mu)["V"],
        "DCA": value_with_cost("DCA", q, lam, mu, optimize_budget=True),
    }
    best = max(vals, key=vals.get)
    return best, vals[best]


def a_star(prm: Params, lam: Optional[float] = None,
           mu: Optional[float] = None) -> float:
    """Optimal audit budget for the Hybrid free segment: 1 - (mu/(lam alpha))^{1/(alpha-1)}."""
    lam = prm.lam if lam is None else lam
    mu = prm.mu if mu is None else mu
    if mu >= lam * prm.alpha:
        return 0.0
    return 1.0 - (mu / (lam * prm.alpha)) ** (1.0 / (prm.alpha - 1.0))


# ---------------------------------------------------------------------------
# comparative statics (Prop 9)
# ---------------------------------------------------------------------------
def d_fstar_dlam(prm: Params) -> float:
    w = w_star(1.0 - prm.r, 1.0, prm.alpha, prm.lam)
    if w >= 1.0:
        return 0.0
    return w / ((prm.alpha - 1.0) * prm.lam)


def d_astar_dmu(prm: Params) -> float:
    a = a_star(prm)
    return -(1.0 - a) / ((prm.alpha - 1.0) * prm.mu) if a > 0 else 0.0


def dS_da_free(prm: Params) -> float:
    """Slope of the Hybrid free-safety segment S = g(a): dS/da = alpha (1-a)^{alpha-1}."""
    return prm.alpha * (1.0 - prm.a) ** (prm.alpha - 1.0)


def slope_dtt(S: float, prm: Params) -> float:
    """dU_DTT/dS = -(1-r)/(alpha) * (1-S)^{1/alpha - 1}."""
    return -(1.0 - prm.r) / prm.alpha * (1.0 - S) ** (1.0 / prm.alpha - 1.0)


def slope_te(S: float, prm: Params) -> float:
    return -prm.delta / (prm.e * prm.alpha) * (1.0 - S / prm.e) ** (1.0 / prm.alpha - 1.0)


# ---------------------------------------------------------------------------
# sequential deployment (Section 5)
# ---------------------------------------------------------------------------
def online_safety_bound(M: int, B: float, t: float) -> float:
    """min(B/M, t): timing-neutral safety bound of online trusted monitoring."""
    return min(B / M, t)


def e_min_binom(L: int, B: int, t: float) -> float:
    """E[min(B, X)], X ~ Binomial(L, t) (exact sum)."""
    if B <= 0:
        return 0.0
    if B >= L:
        return L * t
    from math import comb
    lo = 0.0
    p_ge = 0.0
    for k in range(0, B):
        pk = comb(L, k) * (t ** k) * ((1.0 - t) ** (L - k))
        lo += k * pk
        p_ge += pk
    return lo + B * (1.0 - p_ge)


def online_finite_harm(L: int, B: int, t: float) -> float:
    """Exact harm of online greedy TM against attack-all at finite horizon."""
    return L - e_min_binom(L, B, t)


def pooled_finite_harm(L: int, B: float, rho: float = 1.0, kappa: float = 1.0) -> float:
    """Harm of pooled top-B auditing against attack-all: L - rho * min(L, kappa B)."""
    return L - rho * min(L, kappa * B)


def exact_dp_online(M: int, B: int, t: float, f: float) -> Dict[str, object]:
    """Exact backward induction for Red's adaptive attack timing against online TM.

    State (n, b): n stages remaining, b audit slots remaining.  Returns V (max
    expected total harm), the attack/quiet policy table and a reachability map.
    """
    V = [[0.0] * (B + 1) for _ in range(M + 1)]
    pol = [[0] * (B + 1) for _ in range(M + 1)]   # 1 = attack, 0 = quiet
    for n in range(1, M + 1):
        for b in range(B + 1):
            if b > 0:
                h_q = f * V[n - 1][b - 1] + (1.0 - f) * V[n - 1][b]
                h_a = t * V[n - 1][b - 1] + (1.0 - t) * (1.0 + V[n - 1][b])
            else:
                h_q = V[n - 1][0]
                h_a = 1.0 + V[n - 1][0]
            if h_a >= h_q:
                V[n][b] = h_a
                pol[n][b] = 1
            else:
                V[n][b] = h_q
                pol[n][b] = 0
    return {"V": V, "policy": pol, "value": V[M][B],
            "safety": 1.0 - V[M][B] / M}


def dp_policy_is_attack_all(pol: List[List[int]]) -> bool:
    return all(v == 1 for row in pol[1:] for v in row)
