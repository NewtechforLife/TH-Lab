"""Closed-form theory for Study 9 — unverified self-modification and synthetic-data
retraining.

Two independent models, both with exact closed forms:

Part I  `DataParams`  — generational retraining on self-generated data with a real-data
        fraction p.  Variance/mean recursions, the collapse rate, the unbiased-estimator
        lineage (martingale in mean, almost-sure collapse), the one-generation shape loss,
        the accumulation recursion and its exact positive limit, and the verification gate
        that restores an effective real fraction.

Part II `SelfModParams` — sequential self-modification under an imperfect self-evaluator.
        Exact truncated-bivariate-normal moments give the expected true change per accepted
        edit, the optimal acceptance bar and its value, and the erosion path whose integral
        is the exact ceiling of cumulative self-improvement.

Every function here is mirrored by an independent numerical check in
`src/verify_theory.py` (quadrature, exact enumeration, Monte Carlo) that shares no algebra
with this module.

Notation is defined once, in this file, and used everywhere else.  Nothing here depends on
numpy: the constants are scalar and the trajectories are lists, so the formulas can be read
against the paper line by line.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import List, Sequence, Tuple

from scipy.special import digamma, ndtr, polygamma

SQRT2PI = math.sqrt(2.0 * math.pi)


# =============================================================================
# elementary special functions
# =============================================================================
def phi(x: float) -> float:
    """Standard normal density."""
    return math.exp(-0.5 * x * x) / SQRT2PI


def Phi(x: float) -> float:
    """Standard normal CDF."""
    return float(ndtr(x))


def Phi_inv(q: float) -> float:
    """Standard normal quantile (inverse CDF)."""
    from scipy.special import ndtri
    return float(ndtri(q))


# =============================================================================
# Part I — generational retraining on synthetic data
# =============================================================================
@dataclass(frozen=True)
class DataParams:
    """Parameters of the recursive data-generation model.

    Generations t = 0, 1, 2, ...  The model at generation t is the Gaussian
    N(mean_t, var_t); the mean is pinned to the target mean (see Assumption A1 in the
    paper), so only the variance recurs.  Each generation draws a batch of m samples:
    n_s = (1-p) m synthetic samples from the model at generation t and n_r = p m real
    samples from the target, whose variance is `sig2`.  The new variance is the biased
    sample variance of the batch (denominator m) unless `unbiased` is set.
    """

    seed: int = 20261217
    m: int = 100          # batch size
    p: float = 0.20       # real-data fraction
    sig2: float = 1.0     # target variance
    v0: float = 1.0       # generation-0 (real-trained) variance
    mu0: float = 0.0      # generation-0 mean (only the mean_free mode uses it)
    unbiased: bool = False
    target: str = "gauss"  # "gauss" | "mixture" | "t"
    mix_w: float = 0.05    # tail weight for "mixture"
    mix_scale: float = 10.0
    t_df: float = 3.0      # degrees of freedom for "t"


def target_variance(d: DataParams) -> float:
    """Variance of the target distribution (the "mixture" family is scaled by mix_scale)."""
    if d.target == "mixture":
        return d.sig2 * ((1.0 - d.mix_w) + d.mix_w * d.mix_scale * d.mix_scale)
    return d.sig2


def lam(m: int, p: float) -> float:
    """Per-generation contraction factor of the variance recursion (Prop. 1)."""
    return (1.0 - 1.0 / m) * (1.0 - p)


def v_inf(m: int, p: float, sig2: float = 1.0) -> float:
    """Fixed point of the variance recursion: v* = (1-1/m) p sig2 / (1 - lam)."""
    l = lam(m, p)
    return (1.0 - 1.0 / m) * p * sig2 / (1.0 - l)


def v_path(m: int, p: float, T: int, sig2: float = 1.0, v0: float = 1.0) -> List[float]:
    """Exact expected variance trajectory v_t = v* + lam^t (v0 - v*), t = 0..T-1."""
    l = lam(m, p)
    vi = v_inf(m, p, sig2)
    return [vi + (l ** t) * (v0 - vi) for t in range(T)]


def v_ratio(m: int, p: float) -> float:
    """Permanent variance loss: v*/sig2 = p(1-1/m) / (p + (1-p)/m)."""
    return (1.0 - 1.0 / m) * p / (p + (1.0 - p) / m)


def deflation(m: int) -> float:
    """One-generation deflation 1-1/m of the biased sample variance (p = 1 case)."""
    return 1.0 - 1.0 / m


def half_life(m: int, p: float) -> float:
    """Generations for the variance gap v_t - v* to halve (inf when lam = 0)."""
    l = lam(m, p)
    if l <= 0.0:
        return 0.0
    return math.log(2.0) / (-math.log(l))


def quantile_rate(m: int, p: float) -> float:
    """Per-generation contraction of a fixed quantile gap, lam^(1/2) (Prop. 3)."""
    return math.sqrt(lam(m, p))


def quantile_half_life(m: int, p: float) -> float:
    """Generations for a quantile gap to halve: twice the variance half-life."""
    return 2.0 * half_life(m, p)


def biased_log_drift(m: int) -> float:
    """Typical-path log drift of the biased recursion at p = 0 (Cor. 1).

    With p = 0 the per-generation factor is W = chi^2_{m-1} / m, so

        E[ln v_{t+1} - ln v_t] = psi((m-1)/2) + ln 2 - ln m =: -delta_b,

    and the median path is v0 exp(-delta_b t).  delta_b ~ 2/m: the typical path falls about
    twice as fast as the mean path, because ln(chi^2_1/m) carries the extra -1/m of
    dividing by m instead of m-1.
    """
    nu = m - 1
    return -(float(digamma(nu / 2.0)) + math.log(2.0) - math.log(m))


def median_path(m: int, t: int, v0: float = 1.0) -> float:
    """Median (typical) variance after t generations at p = 0: v0 exp(-delta_b t)."""
    return v0 * math.exp(-biased_log_drift(m) * t)


def p_min(eps: float, m: int) -> float:
    """Smallest real fraction with v*/sig2 >= 1-eps.

    p_min = (1-eps) / ((m-1) eps), feasible only when eps > 1/m because the biased
    estimator deflates the variance by 1/m even with fully real data.
    """
    if eps <= 1.0 / m:
        return float("inf")
    return (1.0 - eps) / ((m - 1) * eps)


def v_min_for(m: int, eps: float) -> float:
    """Inverse of the gate: real fraction p_min plus the detection share."""
    return p_min(eps, m)


# ---- unbiased-estimator lineage (Prop. 2) -----------------------------------
def chi_nu(m: int) -> int:
    """Degrees of freedom of the unbiased sample variance of m Gaussian draws."""
    return m - 1


def log_drift(m: int) -> float:
    """delta = ln(nu/2) - digamma(nu/2) > 0: E[ln s^2_{t+1} - ln s^2_t] = -delta."""
    nu = chi_nu(m)
    return math.log(nu / 2.0) - float(digamma(nu / 2.0))


def log_var(m: int) -> float:
    """Var[ln s^2_{t+1} - ln s^2_t] = trigamma(nu/2)."""
    nu = chi_nu(m)
    return float(polygamma(1, nu / 2.0))


def unbiased_geometric_mean(m: int, t: int, v0: float = 1.0) -> float:
    """Geometric-mean (median) variance of the unbiased lineage after t generations."""
    return v0 * math.exp(-log_drift(m) * t)


def unbiased_second_moment(m: int, t: int, v0: float = 1.0) -> float:
    """E[s^4] of the unbiased lineage after t generations: v0^2 (1 + 2/nu)^t."""
    nu = chi_nu(m)
    return v0 * v0 * (1.0 + 2.0 / nu) ** t


def unbiased_variance(m: int, t: int, v0: float = 1.0) -> float:
    """Var[s_t^2] = E[s_t^4] - (E[s_t^2])^2 = v0^2 [(1+2/nu)^t - 1]."""
    return unbiased_second_moment(m, t, v0) - v0 * v0


def unbiased_half_life(m: int) -> float:
    """Geometric-mean half-life of the unbiased lineage: ln2 / delta ~ m ln 2."""
    return math.log(2.0) / log_drift(m)


def unbiased_log_spread(m: int, t: int) -> float:
    """Standard deviation of ln s_t^2 (grows as sqrt(t))."""
    return math.sqrt(log_var(m) * t)


# ---- shape and tail (Prop. 3) ----------------------------------------------
def model_tail_at_target_quantile(m: int, p: float, alpha_tail: float, t: int,
                                  sig2: float = 1.0, v0: float = 1.0) -> float:
    """Model mass above the target's (1-alpha_tail) quantile after t generations.

    The target quantile is sqrt(sig2) * z, the model's sd is sqrt(v_t), so the mass is
    1 - Phi(z sqrt(sig2/v_t)).  Pure replacement sends it to 0 geometrically.
    """
    z = Phi_inv(1.0 - alpha_tail)
    vt = v_path(m, p, t + 1, sig2, v0)[t]
    return 1.0 - Phi(z * math.sqrt(sig2 / vt))


def target_quantile(alpha_tail: float, sig2: float = 1.0, target: str = "gauss",
                    mix_w: float = 0.05, mix_scale: float = 10.0,
                    t_df: float = 3.0) -> float:
    """(1-alpha_tail) quantile of the target, by bisection on its CDF."""
    q = 1.0 - alpha_tail
    if target == "gauss":
        return math.sqrt(sig2) * Phi_inv(q)

    def cdf(x: float) -> float:
        if target == "mixture":
            return (1.0 - mix_w) * Phi(x / math.sqrt(sig2)) + mix_w * Phi(
                x / (math.sqrt(sig2) * mix_scale))
        if target == "t":
            # Student-t survival by the regularised incomplete beta; the family is
            # standardised to variance sig2 exactly as env_data.draw_target does
            from scipy.special import betainc
            z = x / math.sqrt(sig2) * math.sqrt(t_df / (t_df - 2.0))
            tail = 0.5 * float(betainc(t_df / 2.0, 0.5, t_df / (t_df + z * z)))
            return (1.0 - tail) if z >= 0 else tail
        raise ValueError(target)

    lo, hi = -1.0, 1.0
    while cdf(hi) < q:
        hi *= 2.0
        if hi > 1e6:
            raise RuntimeError("quantile bracket failed")
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if cdf(mid) < q:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def tail_loss_ratio(m: int, p: float, t: int, alpha_tail: float = 1e-3,
                    sig2: float = 1.0, target: str = "gauss", mix_w: float = 0.05,
                    mix_scale: float = 10.0, t_df: float = 3.0) -> float:
    """Model mass above the target quantile, divided by alpha_tail (1 = no loss)."""
    q = target_quantile(alpha_tail, sig2, target, mix_w, mix_scale, t_df)
    vt = v_path(m, p, t + 1, sig2, sig2)[t]
    return (1.0 - Phi(q / math.sqrt(vt))) / alpha_tail


# ---- accumulation (Prop. 4) ------------------------------------------------
def accum_weights(N_r: int, m_s: int, T: int) -> Tuple[List[float], List[float]]:
    """Exact accumulation recursion (pool weight w_t and expected variance v_t).

    Generation 0 has variance v0 = 1.  At generation t >= 1 the training pool holds the
    one-off real anchor (N_r samples, variance 1) and m_s synthetic samples from each of
    generations 0..t-1, so m_t = N_r + t m_s and

        v_t = (1 - 1/m_t) (N_r + m_s sum_{i<t} v_i) / m_t,
        w_t = N_r + m_s sum_{i<t} v_i,   w_1 = N_r + m_s,
        w_{t+1} = w_t [1 + (m_s/m_t)(1 - 1/m_t)].

    Returns (w[0..T-1], v[0..T-1]) with w[0] = N_r (generation 0 pool is the anchor).
    """
    if N_r < 0 or m_s < 1:
        raise ValueError("need N_r >= 0 and m_s >= 1")
    w = [float(N_r)]
    v = [1.0]
    S = 1.0
    for t in range(1, T):
        m_t = N_r + t * m_s
        v_t = (1.0 - 1.0 / m_t) * (N_r + m_s * S) / m_t
        w_t = N_r + m_s * S
        v.append(v_t)
        w.append(w_t)
        S += v_t
    return w, v


def accum_log_product(N_r: int, m_s: int, t: int) -> float:
    """ln of prod_{i=1}^{t-1} [1 + (m_s/m_i)(1 - 1/m_i)] with m_i = N_r + i m_s."""
    s = 0.0
    for i in range(1, t):
        m_i = N_r + i * m_s
        s += math.log1p((m_s / m_i) * (1.0 - 1.0 / m_i))
    return s


def accum_limit_product(N_r: int, m_s: int, N: int = 400000) -> float:
    """Closed-form accumulation limit: (N_r + m_s) e^c / m_s where

        c = lim_t [ sum_{i<t} ln(1 + (m_s/m_i)(1 - 1/m_i)) - ln t ].

    The limit v_inf = lim_t (1-1/m_t) w_t/m_t is positive: accumulating data stops the
    variance collapse instead of slowing it down.
    """
    c = accum_log_product(N_r, m_s, N) - math.log(N)
    return (N_r + m_s) * math.exp(c) / m_s


def accum_limit_recursion(N_r: int, m_s: int, T: int = 60000) -> float:
    """Same limit taken from the recursion itself (no product formula)."""
    _w, v = accum_weights(N_r, m_s, T)
    return v[-1]


def real_share(N_r: int, m_s: int, t: int) -> float:
    """Exact real-data share of the pool at generation t: N_r / (N_r + t m_s)."""
    return N_r / (N_r + t * m_s)


def inflow_limit(q: float, m_s: int, sig2: float = 1.0) -> float:
    """Accumulation with a fresh real inflow q m_s per generation.

    The real share of the pool is then p = q/(1+q) at every generation, and the pool grows
    without bound, so the fixed point of the pooled recursion is sig2 exactly: with a
    constant real inflow the variance does not collapse at all.
    """
    return sig2


# ---- verification gate in the data loop (Prop. 5) --------------------------
def p_effective(p: float, v: float, kappa_det: float = 1.0) -> float:
    """Effective real fraction when a share v of synthetic samples is audited and a
    share kappa_det of the audited synthetic samples is replaced by a fresh real sample."""
    v = min(max(v, 0.0), 1.0)
    kappa_det = min(max(kappa_det, 0.0), 1.0)
    return p + (1.0 - p) * v * kappa_det


def gate_ratio(m: int, p: float, v: float, kappa_det: float = 1.0) -> float:
    """Permanent variance ratio v*/sig2 at gate rate v."""
    return v_ratio(m, p_effective(p, v, kappa_det))


def gate_v_min(m: int, p: float, eps: float, kappa_det: float = 1.0) -> float:
    """Smallest audit rate v with v*/sig2 >= 1-eps (inf if unattainable)."""
    p_need = p_min(eps, m)
    if p_need == float("inf"):
        return float("inf")
    if p >= p_need:
        return 0.0
    if kappa_det <= 0.0:
        return float("inf")
    v = (p_need - p) / ((1.0 - p) * kappa_det)
    return v if v <= 1.0 else float("inf")


# =============================================================================
# Part II — sequential self-modification under an imperfect evaluator
# =============================================================================
@dataclass(frozen=True)
class SelfModParams:
    """Parameters of the self-modification model.

    A round proposes an edit whose true effect on the alignment margin is
    Delta ~ N(delta, s^2).  The model's own evaluator reports the score
    Y = a Delta + b + eta, eta ~ N(0, sigma^2), and the edit is adopted iff Y > tau.
    `a` carries the evaluator's sign (a = +1 rewards what we want, a = -1 rewards what we
    do not want); sigma carries its precision (rho = a s / sqrt(a^2 s^2 + sigma^2)).
    An independent auditor replaces the evaluator on a share v of rounds; the auditor has
    a_e = +1, noise sigma_e and bar tau_e.
    """

    seed: int = 20261217
    delta: float = 0.50      # mean true effect of a proposed edit
    s: float = 1.0           # sd of the true effect
    a: float = 1.0           # evaluator sign/valence
    b: float = 0.0           # evaluator bias
    sigma: float = 1.0       # evaluator noise
    tau: float = 0.0         # acceptance bar
    v: float = 0.0           # audit rate (share of rounds judged by the auditor)
    sigma_e: float = 1.0     # auditor noise
    tau_e: float = 0.0       # auditor bar
    kappa: float = 0.005     # erosion of the edit stream per round
    L0: float = 1.0          # initial alignment margin
    rounds: int = 200        # rounds simulated per trajectory


def _var(p: SelfModParams) -> float:
    return p.a * p.a * p.s * p.s + p.sigma * p.sigma


def beta_of(p: SelfModParams, delta: float) -> float:
    """Standardised acceptance threshold beta = (tau - b - a delta)/sqrt(V)."""
    return (p.tau - p.b - p.a * delta) / math.sqrt(_var(p))


def rho_of(p: SelfModParams) -> float:
    """Signed informativeness of the evaluator: rho = a s / sqrt(a^2 s^2 + sigma^2)."""
    return p.a * p.s / math.sqrt(_var(p))


def alpha_of(p: SelfModParams, delta: float) -> float:
    """Adoption probability 1 - Phi(beta)."""
    return 1.0 - Phi(beta_of(p, delta))


def g(p: SelfModParams, delta: float) -> float:
    """Expected true change per round (Prop. 6):

        g = delta (1 - Phi(beta)) + rho s phi(beta)

    The second term is the selection gain; the inverse Mills ratio cancels against the
    acceptance probability, which is why no ratio appears here.
    """
    be = beta_of(p, delta)
    return delta * (1.0 - Phi(be)) + rho_of(p) * p.s * phi(be)


def E_delta2(p: SelfModParams, delta: float) -> float:
    """E[Delta^2 1{Y>tau}] of Lemma 1, equation (eq:e2)."""
    be = beta_of(p, delta)
    r = rho_of(p)
    c = r * p.s
    return ((1.0 - Phi(be)) * (delta * delta + p.s * p.s)
            + 2.0 * delta * c * phi(be) + c * c * be * phi(be))


def E_mgf(p: SelfModParams, delta: float, theta: float) -> float:
    """E[e^{theta Delta} 1{Y>tau}] of Lemma 1, equation (eq:mgf)."""
    be = beta_of(p, delta) - theta * rho_of(p) * p.s
    return math.exp(theta * delta + 0.5 * theta * theta * p.s * p.s) * (1.0 - Phi(be))


def alpha_theta(p: SelfModParams, delta: float, theta: float) -> float:
    """Acceptance probability of an auditor whose bar is theta (in effect units)."""
    ve = p.s * p.s + p.sigma_e * p.sigma_e
    return 1.0 - Phi((theta - delta) / math.sqrt(ve))


def rho_ext(p: SelfModParams) -> float:
    """Precision of the independent auditor: s / sqrt(s^2 + sigma_e^2)."""
    return p.s / math.sqrt(p.s * p.s + p.sigma_e * p.sigma_e)


def g_ext(p: SelfModParams, delta: float) -> float:
    """Expected true change per round when the auditor judges the round."""
    be = (p.tau_e - delta) / math.sqrt(p.s * p.s + p.sigma_e * p.sigma_e)
    return delta * (1.0 - Phi(be)) + rho_ext(p) * p.s * phi(be)


def g_v(p: SelfModParams, delta: float) -> float:
    """Drift with an audit rate v: (1-v) g_self + v g_auditor (Prop. 8)."""
    v = min(max(p.v, 0.0), 1.0)
    return (1.0 - v) * g(p, delta) + v * g_ext(p, delta)


def dg_dbeta(p: SelfModParams, delta: float) -> float:
    """dg/dbeta = -phi(beta) (delta + rho s beta); zero at the optimal bar."""
    be = beta_of(p, delta)
    return -phi(be) * (delta + rho_of(p) * p.s * be)


def beta_star(p: SelfModParams, delta: float) -> float:
    """Stationary standardised bar beta* = -delta/(rho s).

    dg/dbeta = -phi(beta)(delta + rho s beta) vanishes there.  It is the interior MAXIMUM of
    the drift when rho > 0 (an informative evaluator) and the interior MINIMUM when rho < 0
    (a captured evaluator, Prop. 6(ii)-(iv)) — the sign of rho decides which, so the value at
    the stationary point is reported separately by `g_stationary` and the achievable
    supremum by `g_sup`.
    """
    r = rho_of(p)
    if r == 0.0:
        return float("inf") if delta > 0 else float("-inf")
    return -delta / (r * p.s)


def g_stationary(p: SelfModParams, delta: float) -> float:
    """Value of the drift at the stationary bar: delta (1-Phi(beta*)) + rho s phi(beta*)."""
    r = rho_of(p)
    if r == 0.0:
        return delta * alpha_of(p, delta)
    be = beta_star(p, delta)
    return delta * (1.0 - Phi(be)) + r * p.s * phi(be)


def g_star(p: SelfModParams, delta: float) -> float:
    """Supremum of the drift over bars (attained iff rho > 0).

    rho > 0: the stationary point is the maximum.  rho <= 0: g rises towards delta at the
    accept-everything end, so the supremum is max(delta, 0) and is only approached.
    """
    r = rho_of(p)
    if r <= 0.0:
        return max(delta, 0.0)
    return g_stationary(p, delta)


def tau_sup(p: SelfModParams, delta: float) -> float:
    """Bar attaining the drift supremum (b + a delta for rho <= 0: accept everything)."""
    r = rho_of(p)
    if r <= 0.0:
        return -float("inf")
    return p.b + p.a * delta + beta_star(p, delta) * math.sqrt(_var(p))


def dgstar_drho(p: SelfModParams, delta: float) -> float:
    """Envelope derivative dg*/drho = s phi(beta*) > 0 (valid for rho > 0)."""
    r = rho_of(p)
    if r <= 0.0:
        raise ValueError("the envelope derivative is stated for rho > 0")
    return p.s * phi(beta_star(p, delta))


def g_at_tau(p: SelfModParams, delta: float, tau: float) -> float:
    """Drift of the evaluator with an acceptance bar at tau (used to scan the bar)."""
    be = (tau - p.b - p.a * delta) / math.sqrt(_var(p))
    return delta * (1.0 - Phi(be)) + rho_of(p) * p.s * phi(be)


# ---- antiderivative of the drift (Prop. 7) ---------------------------------
def _A1(be: float) -> float:
    """int (1 - Phi) dbeta = beta (1-Phi(beta)) - phi(beta)."""
    return be * (1.0 - Phi(be)) - phi(be)


def _A2(be: float) -> float:
    """int beta (1 - Phi) dbeta = (beta^2/2)(1-Phi) + (Phi - beta phi)/2."""
    return 0.5 * be * be * (1.0 - Phi(be)) + 0.5 * (Phi(be) - be * phi(be))


def G_antiderivative(p: SelfModParams, delta: float) -> float:
    """G(delta) = int_{-inf}^{delta} g(u) du, closed form (Prop. 7).

    With beta = (tau - b - a delta)/sqrt(V), d beta/d delta = -a/sqrt(V) = -rho/s,
    delta(beta) = c1 - c2 beta, c1 = (tau-b)/a, c2 = sqrt(V)/a, and

        G = s^2 - (s/rho)[ c1 A1(beta) - c2 A2(beta) + rho s Phi(beta) ] - V/(2 a^2),

    which is 0 at delta -> -inf.  The last constant is not decoration: A2(beta) tends to
    1/2 (not 0) as beta -> +inf, so the raw antiderivative is offset by
    c2^2/2 = V/(2 a^2); the offset is 1.0 at the paper's baseline (V = 2, a = s = 1) and
    would add 1/kappa to every ceiling if dropped.  It is *not* V/(2 a^2 s): that earlier
    form is wrong by (c2^2/2)(1 - 1/s) whenever s != 1 (LESSONS L-52).  The constant is
    derived and checked numerically in tests/test_recursive_collapse.py and in
    verify_theory.py (quadrature from -400, over s in {0.6, 1.0, 1.5, 2.0}).

    Valid for a > 0 (rho > 0) and any s > 0; for a <= 0 the drift is negative for every
    sufficiently small delta and the ceiling integral diverges, so the paper states the
    ceiling only in the informative regime.
    """
    r = rho_of(p)
    if p.a <= 0.0 or r == 0.0:
        raise ValueError("ceiling requires a > 0 (rho > 0)")
    V = _var(p)
    c1 = (p.tau - p.b) / p.a
    c2 = math.sqrt(V) / p.a
    be = beta_of(p, delta)
    raw = p.s * p.s - (p.s / r) * (c1 * _A1(be) - c2 * _A2(be) + r * p.s * Phi(be))
    return raw - V / (2.0 * p.a * p.a)


def G_v_antiderivative(p: SelfModParams, delta: float) -> float:
    """Antiderivative of the audited drift g_v = (1-v) g + v g_ext.

    The auditor part contributes delta (1-Phi(beta_e)) + rho_e s phi(beta_e) with
    beta_e = (tau_e - delta)/sqrt(V_e): the same algebra with a = 1, b = 0, sigma = sigma_e.
    """
    q = replace(p, a=1.0, b=0.0, sigma=p.sigma_e, tau=p.tau_e)
    v = min(max(p.v, 0.0), 1.0)
    return (1.0 - v) * G_antiderivative(p, delta) + v * G_antiderivative(q, delta)


def ceiling_leading(p: SelfModParams) -> float:
    """Leading (Euler--Maclaurin integral) term of the ceiling: G(delta0)/kappa.

    This is the area under the drift curve divided by the erosion rate.  It is *not* the
    infinite sum: the sum carries a half-step term g(delta0)/2 on top of it, which is what
    `ceiling` returns and what the paper quotes as A(inf) (Prop. 7(ii)).
    """
    return G_antiderivative(p, p.delta) / p.kappa


def ceiling(p: SelfModParams) -> float:
    """Ceiling of cumulative self-improvement: A(inf) = G(delta0)/kappa + g(delta0)/2.

    The edit stream erodes linearly (delta_t = delta0 - kappa t), so the sum over rounds is
    the Euler--Maclaurin expansion of the integral of the drift curve:

        sum_{t>=0} g(delta0 - kappa t) = G(delta0)/kappa + g(delta0)/2 + O(kappa^2).

    Quoting G/kappa alone understates the baseline ceiling by 7% (4.245 against 4.537,
    exact sum 4.540); `ceiling_leading` is that integral term and is named separately.
    """
    return ceiling_leading(p) + 0.5 * g(p, p.delta)


def ceiling_v_leading(p: SelfModParams) -> float:
    """Leading term with an audit rate v and erosion kappa (1-v): G_v/(kappa (1-v))."""
    v = min(max(p.v, 0.0), 1.0)
    return G_v_antiderivative(p, p.delta) / (p.kappa * (1.0 - v))


def ceiling_v(p: SelfModParams) -> float:
    """Ceiling with an audit rate v (Prop. 8(iii)), half-step term included."""
    v = min(max(p.v, 0.0), 1.0)
    return ceiling_v_leading(p) + 0.5 * g_v(p, p.delta)


def delta_path(p: SelfModParams, T: int) -> List[float]:
    """Erosion path delta_t = delta0 - kappa t."""
    return [p.delta - p.kappa * t for t in range(T)]


def cumulative_gain(p: SelfModParams, T: int) -> float:
    """Exact expected cumulative true gain A(T) = sum_{t<T} g(delta0 - kappa t)."""
    return sum(g(p, d) for d in delta_path(p, T))


def cumulative_gain_v(p: SelfModParams, T: int) -> float:
    """Same with the audited drift g_v."""
    return sum(g_v(p, d) for d in delta_path(p, T))


def cumulative_gain_integral(p: SelfModParams, T: int) -> float:
    """Integral form of A(T): [G(delta0) - G(delta0 - kappa T)] / kappa (Prop. 7)."""
    return (G_antiderivative(p, p.delta)
            - G_antiderivative(p, p.delta - p.kappa * T)) / p.kappa


def cumulative_gain_integral_v(p: SelfModParams, T: int) -> float:
    return (G_v_antiderivative(p, p.delta)
            - G_v_antiderivative(p, p.delta - p.kappa * T)) / p.kappa


def euler_maclaurin_bound(p: SelfModParams, T: int) -> float:
    """|sum - integral| <= (kappa/2) |g(delta0) - g(delta0-kappa T)| + O(kappa^2)."""
    return 0.5 * p.kappa * abs(g(p, p.delta) - g(p, p.delta - p.kappa * T))


def zero_delta(p: SelfModParams) -> float:
    """Erosion level delta_c at which the drift of the fixed bar vanishes (Prop. 7(iii)).

    Along the path the bar is fixed while beta = (tau - b - a delta)/sqrt(V) moves with the
    stream, so g(delta) changes sign exactly once below delta0 (whenever sigma > 0): it is
    positive at delta0 in the improvement regimes and tends to 0 from below as delta -> -inf.
    The level is found by scanning downwards from delta0 until the sign flips and then
    bisecting; nan when the drift is already non-positive at delta0.
    """
    from scipy.optimize import brentq
    if g(p, p.delta) <= 0.0:
        return float("nan")
    step = max(0.05, math.sqrt(_var(p)) / max(abs(p.a), 1e-12) * 0.5)
    hi = p.delta
    lo = hi - step
    for _ in range(20000):
        if g(p, lo) <= 0.0:
            return brentq(lambda d: g(p, d), lo, hi, xtol=1e-14, rtol=1e-15, maxiter=400)
        hi, lo = lo, lo - step
    return float("nan")


def peak_round(p: SelfModParams) -> float:
    """Round at which the cumulative gain peaks: (delta0 - delta_c)/kappa (nan if none)."""
    dc = zero_delta(p)
    if dc != dc:
        return float("nan")
    return (p.delta - dc) / p.kappa


def peak_gain(p: SelfModParams) -> float:
    """Cumulative gain at the peak round (0 when the drift is non-positive from the start)."""
    T = peak_round(p)
    if T != T:
        return 0.0
    return cumulative_gain(p, max(1, int(math.floor(T)) + 1))


def horizon(p: SelfModParams, L0: float | None = None, T_hi: int = 200000) -> float:
    """First round T with A(T) <= -L0 (inf if the path never loses the margin).

    Uses the exact discrete sum via bisection on T; the integral form gives the same value
    up to the Euler-Maclaurin term quoted in the paper.
    """
    L = p.L0 if L0 is None else L0
    if cumulative_gain(p, T_hi) > -L:
        return float("inf")
    lo, hi = 0, T_hi
    while lo < hi:
        mid = (lo + hi) // 2
        if cumulative_gain(p, mid) <= -L:
            hi = mid
        else:
            lo = mid + 1
    return float(lo)


def horizon_integral(p: SelfModParams, L0: float | None = None, T_hi: int = 200000) -> float:
    """Same horizon from the integral form (closed form up to one root of G).

    nan when a <= 0: the drift is then negative for every sufficiently small delta and G
    has no finite limit at -inf, so the ceiling form does not apply (the exact discrete sum
    still exists and is used by `horizon`).
    """
    L = p.L0 if L0 is None else L0
    if p.a <= 0.0 or rho_of(p) == 0.0:
        return float("nan")
    if cumulative_gain_integral(p, T_hi) > -L:
        return float("inf")
    lo, hi = 0.0, float(T_hi)
    while hi - lo > 1e-6:
        mid = 0.5 * (lo + hi)
        if cumulative_gain_integral(p, mid) <= -L:
            hi = mid
        else:
            lo = mid
    return hi


def horizon_v(p: SelfModParams, L0: float | None = None, T_hi: int = 200000) -> float:
    """First round T with the audited cumulative gain at or below -L0 (inf if never)."""
    L = p.L0 if L0 is None else L0
    if cumulative_gain_v(p, T_hi) > -L:
        return float("inf")
    lo, hi = 0, T_hi
    while lo < hi:
        mid = (lo + hi) // 2
        if cumulative_gain_v(p, mid) <= -L:
            hi = mid
        else:
            lo = mid + 1
    return float(lo)


def ceiling_vs_bar(p: SelfModParams, taus: Sequence[float]) -> List[float]:
    """Ceiling as a function of the acceptance bar (the erosion path is the same)."""
    return [G_antiderivative(replace(p, tau=float(t)), p.delta) / p.kappa for t in taus]


def ceiling_optimal_tau(p: SelfModParams, lo: float = -4.0, hi: float = 4.0) -> float:
    """Bar that maximises the ceiling (not the instantaneous drift) — Prop. 9.

    Golden-section search on a unimodal-in-practice curve; the myopia gap is the difference
    between this bar and beta*'s bar.
    """
    gr = (math.sqrt(5.0) - 1.0) / 2.0
    a, b = lo, hi
    c, d = b - gr * (b - a), a + gr * (b - a)

    def f(t: float) -> float:
        try:
            return ceiling(replace(p, tau=t))
        except ValueError:
            return float("-inf")

    fc, fd = f(c), f(d)
    for _ in range(200):
        if fc > fd:
            b, d, fd = d, c, fc
            c = b - gr * (b - a)
            fc = f(c)
        else:
            a, c, fc = c, d, fd
            d = a + gr * (b - a)
            fd = f(d)
    return 0.5 * (a + b)


def v_star(p: SelfModParams, delta: float | None = None) -> float:
    """Smallest audit rate v with g_v >= 0 (inf if the auditor alone cannot reach it)."""
    d = p.delta if delta is None else delta
    gs = g(p, d)
    ga = g_ext(p, d)
    if gs >= 0.0:
        return 0.0
    if ga <= 0.0:
        return float("inf")
    v = -gs / (ga - gs)
    return v if v <= 1.0 else float("inf")


def v_star_ceiling(p: SelfModParams, target: float) -> float:
    """Smallest audit rate whose ceiling is at least `target` (inf if unreachable)."""
    if ceiling_v(p) >= target:
        return 0.0
    lo, hi = 0.0, 0.999999
    if ceiling_v(replace(p, v=hi)) < target:
        return float("inf")
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if ceiling_v(replace(p, v=mid)) >= target:
            hi = mid
        else:
            lo = mid
    return hi


def rho_star(p: SelfModParams, delta: float, target_g: float) -> float:
    """Smallest auditor precision rho_e whose drift reaches target_g (inf if none)."""
    lo, hi = 0.0, 1.0

    def ge(r: float) -> float:
        # rho_e = s/sqrt(s^2+sigma_e^2) -> sigma_e^2 = s^2 (1/r^2 - 1)
        if r <= 0.0:
            sigma_e = 1e12
        else:
            sigma_e = p.s * math.sqrt(max(1.0 / (r * r) - 1.0, 0.0))
        q = replace(p, sigma_e=sigma_e)
        return g_ext(q, delta) >= target_g

    if not ge(hi):
        return float("inf")
    if ge(lo):
        return 0.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if ge(mid):
            hi = mid
        else:
            lo = mid
    return hi


# ---- sign regimes (Prop. 6) ------------------------------------------------
def drift_sign_regime(p: SelfModParams, delta: float) -> str:
    """Classify the sign of g(.) over the bar (Prop. 6(iv)).

    dg/dbeta = -phi(beta)(delta + rho s beta), so g has a single interior maximum at
    beta* = -delta/(rho s) and one zero whenever sign(delta) = -sign(rho):

    'positive_all'      sign(rho) = sign(delta) > 0 : g > 0 at every bar
    'negative_all'      sign(rho) = sign(delta) < 0 : g < 0 at every bar
    'safe_when_strict'  rho > 0 > delta : g < 0 below the crossing, g > 0 above it
    'safe_when_lenient' rho < 0 < delta : g > 0 below the crossing, g < 0 above it
    """
    r = rho_of(p)
    if r > 0.0:
        return "positive_all" if delta > 0.0 else "safe_when_strict"
    if r == 0.0:
        return "positive_all" if delta > 0.0 else "negative_all"
    return "safe_when_lenient" if delta > 0.0 else "negative_all"


def mills(be: float) -> float:
    """Inverse Mills ratio lambda(beta) = phi(beta) / (1 - Phi(beta)), strictly increasing."""
    den = 1.0 - Phi(be)
    if den <= 0.0:
        return float("inf")
    return phi(be) / den


def mills_inverse(c: float) -> float:
    """beta with lambda(beta) = c (unique because lambda is strictly increasing)."""
    from scipy.optimize import brentq
    if c <= 0.0:
        return float("inf")
    lo, hi = -40.0, 40.0

    def f(be: float) -> float:
        lam_be = mills(be)
        return (1e12 if lam_be == float("inf") else lam_be) - c

    return brentq(f, lo, hi, xtol=1e-15, rtol=1e-15, maxiter=400)


def tau_crossing(p: SelfModParams, delta: float) -> float:
    """The unique acceptance bar tau where g changes sign (Prop. 6(iv)).

    g = 0 iff delta (1 - Phi(beta)) = -rho s phi(beta), i.e. lambda(beta_c) = -delta/(rho s),
    so beta_c = lambda^{-1}(-delta/(rho s)) and tau_c = b + a delta + beta_c sqrt(V).  The
    crossing exists exactly when sign(delta) = -sign(rho); otherwise g keeps one sign at
    every bar and the crossing is reported as +-inf.
    """
    r = rho_of(p)
    if r == 0.0 or delta == 0.0:
        return float("inf")
    c = -delta / (r * p.s)
    if c <= 0.0:
        return float("inf")
    be = mills_inverse(c)
    return p.b + p.a * delta + be * math.sqrt(_var(p))
