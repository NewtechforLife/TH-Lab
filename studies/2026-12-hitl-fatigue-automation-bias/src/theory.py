"""Closed-form model for Study 11: human-in-the-loop (HITL) alert review under
alert fatigue and automation bias.

Model in one paragraph
----------------------
Cases arrive at rate nu; a fraction pi are hazards.  An AI screen with false-positive
rate f and sensitivity q = f^alpha (power-law ROC, 0 < alpha < 1) alerts on
lambda = nu [pi q + (1-pi) f] alerts per unit time, with precision
p = pi q / [pi q + (1-pi) f] and missed-hazard rate nu pi (1-q).

Every alert goes to a human approver who either *verifies* it (cost c) or
*rubber-stamps* it (confirms the AI flag).  With attention share x in [0,1] and alert
rate lambda the verification success probability is the saturating attention law

    v(x, lambda) = x / (x + lambda T)                              (T = full-check time).

A successful verification gives the correct decision; a failed verification (prob
1-v) gives the wrong decision.  Rubber-stamping is wrong exactly on false alarms.
Stakes per alert: S = p D + (1-p) F, with D the harm of a missed hazard and F the
harm of acting on a false alarm.  The expected cost rate of a strategy x is

    C(x) = nu pi (1-q) D + lambda [ x (c + (1-v) S) + (1-x) (1-p) F ].

All other quantities in the paper (critical alert rate lambda_c, tipping point x_tip,
gate value, automation-bias threshold, fatigue ceiling, defences) are closed forms in
this module.  Every function is pure and deterministic.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace


# ----------------------------------------------------------------------------- params
@dataclass(frozen=True)
class Params:
    """Model parameters.  Time unit: hours."""

    nu: float = 200.0       # cases per hour
    pi: float = 0.05        # hazard prevalence
    alpha: float = 0.25     # power-law ROC curvature, q = f^alpha
    D: float = 500.0        # harm of a missed hazard
    F: float = 100.0        # harm of acting on a false alarm
    c: float = 3.0          # verification cost per alert
    T: float = 0.02         # attention needed for a full check (hours)
    alpha_f: float = 0.002  # fatigue loading per alert (attention units per alert)
    rho_f: float = 0.5      # fatigue recovery rate (1/hour)
    alpha_b: float = 0.010  # automation-bias loading per unverified alert
    gamma_b: float = 0.050  # bias erosion per verified false alarm
    kappa: float = 20.0     # attention relaxation rate of the best-response dynamics (1/hour)
    # default operating point of the AI screen (false-positive rate) and stream precision
    f: float = 0.15

    def with_(self, **kw) -> "Params":
        return replace(self, **kw)


# Baseline operating point (S11): f = 0.15, p = 0.1793, lambda = 34.72/h.
BASE = Params()

# Tiers used for the selective-escalation proposition.
SEL_SIGMA = 0.25
SEL_PL = 0.08    # precision among the uncertain tier
# p_H is implied by the overall precision: p = sigma p_L + (1-sigma) p_H
F_AUDIT_COST = 30.0   # cost of one blind audit re-check


# ----------------------------------------------------------------------- ROC / screen
def roc_q(f: float, p: Params) -> float:
    """Sensitivity q = f^alpha of the AI screen at false-positive rate f."""
    return f ** p.alpha


def alert_rate(f: float, p: Params) -> float:
    q = roc_q(f, p)
    return p.nu * (p.pi * q + (1.0 - p.pi) * f)


def precision(f: float, p: Params) -> float:
    q = roc_q(f, p)
    num = p.pi * q
    return num / (num + (1.0 - p.pi) * f)


def missed_rate(f: float, p: Params) -> float:
    return p.nu * p.pi * (1.0 - roc_q(f, p))


def q_from_lp(lam: float, prec: float, p: Params) -> float:
    """Sensitivity implied by an alert rate lambda and precision p: lambda p = nu pi q."""
    return lam * prec / (p.nu * p.pi)


def prec_after_tier(prec: float, sigma: float, p_low: float) -> float:
    """Precision of the confident tier when overall precision is prec, the uncertain
    share is sigma and the uncertain tier's precision is p_low."""
    return (prec - sigma * p_low) / (1.0 - sigma)


# ------------------------------------------------------------------- stakes and costs
def stakes(prec: float, p: Params) -> float:
    """S = p D + (1-p) F: expected harm of a wrong decision on an alert."""
    return prec * p.D + (1.0 - prec) * p.F


def theta(prec: float, p: Params) -> float:
    """Verification threshold (c + p D)/S: verify iff v > theta."""
    return (p.c + prec * p.D) / stakes(prec, p)


def v_quality(x: float, lam: float, p: Params) -> float:
    """Attention-quality law v(x, lambda) = x / (x + lambda T)."""
    return x / (x + lam * p.T)


def per_alert_cost(x: float, lam: float, prec: float, p: Params,
                   b: float = 0.0, audit: float = 0.0, c_audit: float = 0.0) -> float:
    """Expected cost per alert of a strategy x with bias b and blind audit a.

    Verify (prob x): c + (1-a)(1-v) S.   Stamp (prob 1-x): (1-a)(1-p) F.
    Audit is paid on a fraction a of alerts: + a c_audit per alert.
    """
    s = stakes(prec, p)
    v = v_quality(x, lam, p)
    return (x * (p.c + (1.0 - audit) * (1.0 - v) * s)
            + (1.0 - x) * (1.0 - audit) * (1.0 - prec) * p.F
            + audit * c_audit)


def cost_rate(x: float, lam: float, prec: float, p: Params, q: float | None = None,
              b: float = 0.0, audit: float = 0.0, c_audit: float = 0.0) -> float:
    """C(x) = nu pi (1-q) D + lambda * per_alert_cost(x)."""
    if q is None:
        q = q_from_lp(lam, prec, p)
    miss = p.nu * p.pi * (1.0 - q) * p.D
    return miss + lam * per_alert_cost(x, lam, prec, p, b=b, audit=audit, c_audit=c_audit)


def delta_verify(x: float, lam: float, prec: float, p: Params, b: float = 0.0,
                 audit: float = 0.0) -> float:
    """Payoff difference of verifying over stamping:
    D(x) = (1-b) S v(x,lam) - (c + p D) - a (1-b) p D /(1-a)  ... written in the
    audit form  D = (1-a)[ (1-b) S v - (pD + c/(1-a)) ]  for a in [0,1).
    Positive -> verifying is profitable."""
    s = stakes(prec, p)
    v = v_quality(x, lam, p)
    return (1.0 - audit) * ((1.0 - b) * s * v - (prec * p.D + p.c / (1.0 - audit)))


def theta_audit(prec: float, p: Params, audit: float = 0.0) -> float:
    """Verification threshold with blind audit a: (pD + c/(1-a)) / S."""
    return (prec * p.D + p.c / (1.0 - audit)) / stakes(prec, p)


# ------------------------------------------------------------------------ thresholds
def lam_crit(prec: float, p: Params, b: float = 0.0) -> float:
    """Critical alert rate lambda_c(b) = [(1-b) S - c - pD] / ((c + pD) T).

    Equals the engagement boundary (C(1) < C(0) iff lambda < lambda_c); may be <= 0
    when (1-b) S <= c + pD."""
    s = stakes(prec, p)
    return ((1.0 - b) * s - p.c - prec * p.D) / ((p.c + prec * p.D) * p.T)


def x_tipping(lam: float, prec: float, p: Params, b: float = 0.0) -> float:
    """Tipping point x_tip = lambda / lambda_c(b) (inf when lambda_c <= 0)."""
    lc = lam_crit(prec, p, b=b)
    if lc <= 0.0:
        return math.inf
    return lam / lc


def lam_star(prec: float, p: Params) -> float:
    """Peak of the gate value V(lambda) and optimal review budget Lambda*:
    (sqrt(S / (c + pD)) - 1) / T."""
    return (math.sqrt(stakes(prec, p) / (p.c + prec * p.D)) - 1.0) / p.T


def gate_value(lam: float, prec: float, p: Params) -> float:
    """V(lambda) = C(0) - C(1) for lambda < lambda_c (0 beyond): the value of an
    engaged human gate over rubber-stamping."""
    lc = lam_crit(prec, p)
    if lam >= lc or lam <= 0.0:
        return 0.0
    c0 = cost_rate(0.0, lam, prec, p)
    c1 = cost_rate(1.0, lam, prec, p)
    return c0 - c1


def second_derivative_cost(x: float, lam: float, prec: float, p: Params) -> float:
    """d^2 C / dx^2 = -2 lambda S (lambda T)^2 / (x + lambda T)^3  (strictly negative)."""
    s = stakes(prec, p)
    return -2.0 * lam * s * (lam * p.T) ** 2 / (x + lam * p.T) ** 3


def accuracy(x: float, lam: float, prec: float, p: Params, q: float | None = None) -> float:
    """Fraction of cases correctly decided.

    Hazard: correct iff alerted and (stamped, or verified successfully):
      q [1 - x(1-v)].  Benign: correct iff no alert, or alerted and verified
      successfully: (1-f) + f x v.  Weighted by pi and 1-pi."""
    if q is None:
        q = q_from_lp(lam, prec, p)
    v = v_quality(x, lam, p)
    f = (1.0 - prec) * lam / (p.nu * (1.0 - p.pi))
    return p.pi * q * (1.0 - x * (1.0 - v)) + (1.0 - p.pi) * (1.0 - f + f * x * v)


def safety(x: float, lam: float, prec: float, p: Params, q: float | None = None) -> float:
    """Fraction of hazards whose final decision is correct:
    q [1 - x(1-v)] (stamped hazards are confirmed; failed verification misses)."""
    if q is None:
        q = q_from_lp(lam, prec, p)
    v = v_quality(x, lam, p)
    return q * (1.0 - x * (1.0 - v))


# ------------------------------------------------------------------- automation bias
def b_max(prec: float, p: Params) -> float:
    """Bias level at which verification stops paying at any alert rate:
    1 - (c + pD)/S = ((1-p)F - c)/S."""
    return 1.0 - (p.c + prec * p.D) / stakes(prec, p)


def lam_crit_bias(prec: float, p: Params, b: float) -> float:
    """lambda_c(b) = lambda_c(0) (1 - b / b_max), linear in bias."""
    bm = b_max(prec, p)
    if bm <= 0.0:
        return -1.0
    return lam_crit(prec, p) * (1.0 - b / bm)


def bias_star(x: float, prec: float, p: Params) -> float:
    """Slow bias equilibrium at attention share x:
    b*(x) = a_b (1-x) / [a_b (1-x) + gamma_b x (1-p)]."""
    num = p.alpha_b * (1.0 - x)
    den = num + p.gamma_b * x * (1.0 - prec)
    return num / den if den > 0 else 0.0


def bias_rate(x: float, b: float, prec: float, p: Params) -> float:
    """db/dt = lambda [ a_b (1-x)(1-b) - gamma_b x (1-p) b ]  (without the lambda factor)."""
    return p.alpha_b * (1.0 - x) * (1.0 - b) - p.gamma_b * x * (1.0 - prec) * b


# ------------------------------------------------------------------ fatigue dynamics
def fatigue_star(lam: float, p: Params) -> float:
    """Fatigue equilibrium Phi* = alpha_f lambda / rho_f.

    The fatigue state is printed as \\Phi in the manuscript: F is the harm of acting on a
    false alarm (LESSONS L-62, one symbol one definition).
    """
    return p.alpha_f * lam / p.rho_f


def attention_ceiling(lam: float, p: Params) -> float:
    """x_bar = 1 - F* = 1 - alpha_f lambda / rho_f."""
    return 1.0 - fatigue_star(lam, p)


def lam_sustain(prec: float, p: Params) -> float:
    """Largest alert rate at which the fatigue ceiling stays above the tipping point:
    lambda_sus = lambda_c / (1 + alpha_f lambda_c / rho_f)."""
    lc = lam_crit(prec, p)
    if lc <= 0:
        return lc
    return lc / (1.0 + p.alpha_f * lc / p.rho_f)


def cooldown_rest(lam: float, prec: float, p: Params) -> float:
    """Minimum rest fraction r* that restores engagement at alert rate lam
    (valid for lam_sustain < lam < lambda_c):  r* = 1 - (rho_f/(alpha_f lam))(1 - lam/lambda_c)."""
    lc = lam_crit(prec, p)
    return 1.0 - (p.rho_f / (p.alpha_f * lam)) * (1.0 - lam / lc)


def rotation_staff(lam: float, prec: float, p: Params) -> float:
    """Minimum number of approvers sharing the stream: k* = lam / lambda_sus."""
    ls = lam_sustain(prec, p)
    return lam / ls if ls > 0 else math.inf


# ------------------------------------------------------------- defence: escalation
def escalation_cost_rate(x: float, lam: float, prec: float, sigma: float, p_low: float,
                         p: Params, q: float | None = None) -> float:
    """Selective escalation: escalate the uncertain tier (share sigma of alerts,
    precision p_low) to the human and auto-act the confident tier (precision p_high).

    J = nu pi (1-q) D + lam (1-sigma)(1-p_high) F
        + sigma lam [ x (c + (1-v_e) S_low) + (1-x)(1-p_low) F ],  v_e = v(x, sigma lam)."""
    if q is None:
        q = q_from_lp(lam, prec, p)
    p_high = prec_after_tier(prec, sigma, p_low)
    lam_e = sigma * lam
    s_low = stakes(p_low, p)
    v = v_quality(x, lam_e, p)
    miss = p.nu * p.pi * (1.0 - q) * p.D
    auto = lam * (1.0 - sigma) * (1.0 - p_high) * p.F
    esc = lam_e * (x * (p.c + (1.0 - v) * s_low) + (1.0 - x) * (1.0 - p_low) * p.F)
    return miss + auto + esc


def escalation_share_opt(lam: float, p_low: float, p_high: float, p: Params) -> float:
    """Interior first-order optimum of the escalation share with the two tier
    precisions held fixed (engaged human):
        sigma* = (sqrt(S_low / (S_low - A_high)) - 1) / (lam T),
        A_high = (1 - p_high) F - c,  S_low = p_low D + (1 - p_low) F.
    Returns 0 when A_high <= 0 (never worth reviewing the confident tier), 1 when the
    unconstrained optimum exceeds one."""
    a_high = (1.0 - p_high) * p.F - p.c
    s_low = stakes(p_low, p)
    if a_high <= 0.0:
        return 0.0
    if a_high >= s_low:
        return 1.0
    u = math.sqrt(s_low / (s_low - a_high)) - 1.0
    return min(1.0, u / (lam * p.T))


# ------------------------------------------------------------- defence: budget cap
def cap_cost_rate(lam: float, prec: float, p: Params, budget: float,
                  q: float | None = None) -> float:
    """Review budget cap Lambda <= lambda: the human reviews Lambda alerts per unit time
    (same precision prec) and the rest is auto-acted.
    J = nu pi (1-q) D + (lam - Lambda)(1-p)F + Lambda [c + S Lambda T/(1 + Lambda T)]."""
    if q is None:
        q = q_from_lp(lam, prec, p)
    lam_cap = min(budget, lam)
    s = stakes(prec, p)
    miss = p.nu * p.pi * (1.0 - q) * p.D
    if lam_cap <= 0:
        return miss + lam * (1.0 - prec) * p.F
    v1 = 1.0 / (1.0 + lam_cap * p.T)
    return miss + (lam - lam_cap) * (1.0 - prec) * p.F + lam_cap * (p.c + (1.0 - v1) * s)


def cap_gain(lam: float, prec: float, p: Params) -> float:
    """Gain of the optimal cap Lambda* over a collapsed gate: C(0) - J_Lambda*.

    The closed form S(1-sqrt(theta))^2/T of Proposition 7(iii) holds for lam >= Lambda*
    (= lambda*); for lam < Lambda* the optimum is the whole stream, the cap is C(1) and the
    gain is V(lam) of Proposition 3, so this function returns 0 here.
    """
    if lam <= lam_star(prec, p):
        return 0.0
    return cost_rate(0.0, lam, prec, p) - cap_cost_rate(lam, prec, p, lam_star(prec, p))


def cap_gain_closed(prec: float, p: Params) -> float:
    """Closed form Lambda* S sqrt(theta) (1 - sqrt(theta))."""
    ls = lam_star(prec, p)
    s = stakes(prec, p)
    th = theta(prec, p)
    return ls * s * math.sqrt(th) * (1.0 - math.sqrt(th))


# -------------------------------------------------------------- defence: blind audit
def lam_crit_audit(prec: float, p: Params, audit: float) -> float:
    """Engagement threshold when an independent blind audit catches any error with
    probability a: lambda_c(a) = [(1-p)F - c/(1-a)] / [(pD + c/(1-a)) T]."""
    z = p.c / (1.0 - audit)
    return ((1.0 - prec) * p.F - z) / ((prec * p.D + z) * p.T)


def audit_restart_threshold(lam: float, prec: float, p: Params) -> float:
    """Forced blind re-verification floor a that destabilises the collapsed state:
    a > x_tip = lambda / lambda_c (requires lambda < lambda_c)."""
    return x_tipping(lam, prec, p)


def audit_cost_rate(lam: float, prec: float, p: Params, audit: float, c_audit: float,
                    q: float | None = None) -> float:
    """Cost rate in the collapsed state x=0 with an independent audit catching errors
    with probability a at cost c_audit per audited alert."""
    if q is None:
        q = q_from_lp(lam, prec, p)
    miss = p.nu * p.pi * (1.0 - q) * p.D
    return miss + lam * ((1.0 - audit) * (1.0 - prec) * p.F + audit * c_audit)


def audit_optimal(audit_cost: float, prec: float, p: Params) -> float:
    """Bang-bang optimum of the audit fraction in the collapsed state: a*=1 iff
    c_audit < (1-p)F."""
    return 1.0 if audit_cost < (1.0 - prec) * p.F else 0.0


# --------------------------------------------------------------------- bias + audit
def bias_star_audit(x: float, prec: float, p: Params, audit: float) -> float:
    """Slow bias equilibrium when an audit of fraction a also reveals false alarms
    (audited share a of the alerts the approver did not verify):
    b* = a_b (1 - x) / [a_b (1 - x) + gamma_b x (1-p) + gamma_b a (1-x)(1-p)]."""
    num = p.alpha_b * (1.0 - x)
    den = num + p.gamma_b * x * (1.0 - prec) + p.gamma_b * audit * (1.0 - x) * (1.0 - prec)
    return num / den if den > 0 else 0.0


# ------------------------------------------------------------------------- helpers
def roc_gap(f: float, p: Params) -> float:
    """lambda(f) - lambda_c(p(f)): positive where the ROC operating point is collapsed."""
    return alert_rate(f, p) - lam_crit(precision(f, p), p)


def roc_crossings_f(p: Params, lo: float = 1e-6, hi: float = 1.0 - 1e-12,
                    n: int = 4000) -> list[float]:
    """Every false-positive rate f in (lo, hi) at which lambda(f) = lambda_c(p(f)).

    The gap function is *not* monotone along the ROC and need not have a single root: at the
    baseline it changes sign twice (f = 0.00755 and f = 0.4668), so the whole ROC is scanned
    on a log grid instead of bracketing from the end points (LESSONS L-74/L-75).
    """
    grid = [lo * (hi / lo) ** (i / (n - 1)) for i in range(n)]
    vals = [roc_gap(f, p) for f in grid]
    roots: list[float] = []
    for i, (a, b, va, vb) in enumerate(zip(grid, grid[1:], vals, vals[1:])):
        if i == 0 and va == 0.0:
            roots.append(a)
            continue
        if vb == 0.0:
            roots.append(b)
            continue
        if va * vb < 0:
            glo, ghi, low, high = va, vb, a, b
            for _ in range(200):
                mid = 0.5 * (low + high)
                gm = roc_gap(mid, p)
                if gm == 0 or (high - low) < 1e-16:
                    break
                if glo * gm <= 0:
                    high, ghi = mid, gm
                else:
                    low, glo = mid, gm
            roots.append(0.5 * (low + high))
    return roots


def roc_crossing_f(p: Params) -> float:
    """The *upper* crossing of lambda(f) with lambda_c(p(f)): the collapse boundary on the
    ROC (NaN when the ROC never enters the collapsed region).  The lower crossing, where the
    screen becomes precise enough that the gate stops paying, is in `roc_crossings_f`."""
    roots = roc_crossings_f(p)
    return roots[-1] if roots else math.nan


def fanning_engaged(f: float, p: Params) -> bool:
    """Whether the ROC operating point f lies in the engaged regime."""
    return alert_rate(f, p) < lam_crit(precision(f, p), p)


def fanning_cost(f: float, p: Params, x: float = 1.0) -> float:
    """Cost rate along the ROC at operating point f with attention share x."""
    q = roc_q(f, p)
    return cost_rate(x, alert_rate(f, p), precision(f, p), p, q=q)
