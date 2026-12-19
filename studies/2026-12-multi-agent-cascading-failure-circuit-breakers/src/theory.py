"""Closed-form theory of Study 18 — retry storms, load resonance, cascading failure and
circuit-breaker design for simultaneously deployed multi-agent systems.

Minimal model
-------------
N agents send requests to a shared dependency of capacity C (one request slot = one unit
of capacity, offered load x = offered requests per slot / C).  A request fails with the
congestion-dependent probability q(x) = q0 x^alpha and is retried with probability r
per attempt; a fraction theta of dependency edges is protected by an isolating circuit
breaker; retries may be jittered (per-attempt uniform jitter J, or a periodic clock with
drift s); breakers open on a failure-count threshold k over a window W and re-probe at
rate c.  All numbers are dimensionless.

Propositions (see latex/main.tex):
  1  retry storm fold: steady state rho = x - u x^{alpha+1} (u = r q0), fold at
     x* = ((alpha+1) u)^{-1/alpha}, rho_c = (alpha/(alpha+1)) x*, amplification at the
     fold (alpha+1)/alpha; capacity ceiling rho = 1 - u; tricritical u = 1/(alpha+1);
     fold unreachable below u = alpha^alpha/(alpha+1)^{alpha+1}; critical u_c(rho)
     (valid when the fold at u_c is unsaturated, rho(alpha+1)/alpha < q0^{-1/alpha};
     otherwise the critical retry probability is the saturation boundary 1 - rho/x_q).
  2  load resonance: periodic retry cohort with per-period clock drift N(0, s^2) fires
     N erf(1/(2 sqrt(2) k s)) requests in the nominal slot of cycle k; with fresh iid
     jitter the variance grows as k s^2 -> erf(1/(2 sqrt(2 k) s)); critical drift s_c(k);
     per-attempt uniform jitter J gives wave-n peak N p_n(J) with p_1 = p_2 = 1/(J+1)
     and p_n <= 1/(J+1) for every n; local-CLT rate sqrt(6/(pi n J (J+2))).
  3  dependency cascade: configuration-model branching factor B p (1-theta); threshold
     theta_c = max(0, 1 - 1/(p B)); Poisson giant fraction S = 1 + W0(-lam e^{-lam})/lam
     with lam = kappa p (1-theta); targeted placement on degrees >= k0 leaves branching
     factor p kappa P(Pois(kappa) <= k0 - 3), so the largest sufficient protection cutoff
     has k0* = max{k0 : p kappa P(Pois(kappa) <= k0 - 3) <= 1} and coverage P(K >= k0*).
  4  circuit breaker: Poisson-window detector, false-trip alpha_F(k) = P(Pois(mu0) >= k),
     miss beta(k) = P(Pois(mu1) < k), likelihood ratio Lambda(k) = gamma^k e^{-(gamma-1) mu0},
     Bayes threshold k* = smallest integer with Lambda(k) >= F/H; memoryless cooldown
     rate c with value v and probe cost c_p: loss per incident v(1-c)/c + c_p c/b,
     optimum c* = sqrt(v b / c_p), T* = sqrt(c_p/(v b)); boundary c* >= 1 -> c = 1.
  5  retry cap: capped amplification A_R(v) = (1 - v^R)/(1 - v); critical cap
     R_c(rho, v) = floor(ln(1 - (1-v)/rho)/ln v) for 1 - v < rho <= 1; with congestion
     feedback the fold load of cap R is max_x x / A_R(u x^alpha): R=1 never folds,
     R=2 gives rho_c = (alpha-1)/alpha [1/(u(alpha-1))]^{1/alpha} for alpha > 1
     (alpha <= 1: no fold / asymptote 1/u), R=3 at alpha=2 gives c3 / sqrt(u),
     uncapped limit (alpha/(alpha+1))((alpha+1)u)^{-1/alpha}.
  6  Pareto frontier and isolation: the safety-availability frontier of the breaker is
     the ROC curve {(alpha_F(k), beta(k))} with slope -Lambda(k) (convex); its marginal
     cascade leverage is |dS/dtheta| = p kappa S(1-S)/(1 - lam(1-S)); bulkhead isolation
     into B independent failure domains has loss c_B B + H_b (q_c + (1 - q_c) q^B) and
     continuous optimum B* = ln(H_b (1-q_c) ln(1/q)/c_B)/ln(1/q).
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, replace
from typing import Dict, Optional, Sequence, Tuple

import numpy as np
from scipy.optimize import brentq
from scipy.special import erf, erfinv, lambertw
from scipy.stats import poisson


@dataclass(frozen=True)
class Params:
    # ---- Proposition 1: retry storm fold
    alpha: float = 2.0          # congestion exponent q(x) = q0 x^alpha
    q0: float = 0.25            # failure probability at offered load x = 1
    r: float = 0.80             # retry probability per failed attempt
    rho: float = 0.60           # base offered load N lambda / C
    # ---- Proposition 2: load resonance
    n_cohort: float = 2000.0    # N: number of agents in the synchronised cohort
    cap: float = 1000.0         # C: capacity in requests per slot
    drift: float = 0.30         # s: std of the per-period clock drift (slots)
    jitter: int = 9             # J: uniform per-attempt jitter width (slots)
    wave: int = 3               # n: retry wave index
    # ---- Proposition 3: dependency cascade
    kappa: float = 6.0          # Poisson mean degree (branching factor)
    p_edge: float = 0.50        # failure transmission probability along an edge
    theta: float = 0.40         # fraction of edges protected by a breaker
    # ---- Proposition 4: circuit breaker
    nu: float = 0.05            # normal failure rate per slot
    gamma: float = 4.0          # incident failure-rate multiplier
    W: int = 20                 # window length (slots)
    F_cost: float = 5.0         # cost of a false trip
    H_cost: float = 10.0        # harm of a missed incident
    b: float = 0.05             # incident recovery rate per slot (1/mean duration)
    v_val: float = 2.0          # value of service per slot
    c_p: float = 1.0            # cost of one probe against a sick dependency
    # ---- Proposition 5: retry cap
    R_cap: int = 3              # retry cap in force (number of attempts)
    # ---- Proposition 6: isolation and frontier
    q_dom: float = 0.40         # single-domain failure probability per epoch
    c_B: float = 1.0            # cost per failure domain per epoch
    H_b: float = 100.0          # harm when all domains fail
    q_common: float = 0.05      # common-mode failure probability
    k_trip: int = 3             # trip threshold in force for frontier evaluations

    def check(self) -> None:
        assert self.alpha > 0.0
        assert 0.0 < self.q0 < 1.0 and 0.0 <= self.r <= 1.0
        assert self.rho > 0.0
        assert self.n_cohort > 0 and self.cap > 0
        assert self.jitter >= 0 and self.wave >= 1
        assert self.kappa > 0 and 0.0 <= self.p_edge <= 1.0 and 0.0 <= self.theta <= 1.0
        assert self.nu > 0 and self.gamma > 1.0 and self.W >= 1
        assert self.F_cost > 0 and self.H_cost > 0
        assert 0.0 < self.b < 1.0 and self.v_val > 0 and self.c_p > 0
        assert self.R_cap >= 1
        assert 0.0 < self.q_dom < 1.0 and self.c_B > 0 and self.H_b > 0
        assert 0.0 <= self.q_common < 1.0

    def with_(self, **kw) -> "Params":
        return replace(self, **kw)


BASE = Params()
ALT1 = Params(alpha=1.5, q0=0.20, r=0.70, rho=0.55, n_cohort=1500.0, cap=800.0,
              drift=0.25, jitter=6, wave=2, kappa=5.0, p_edge=0.55, theta=0.30,
              nu=0.04, gamma=3.0, W=16, F_cost=20.0, H_cost=40.0, b=0.04, v_val=1.5,
              c_p=0.8, R_cap=2, q_dom=0.35, c_B=0.8, H_b=80.0, q_common=0.03,
              k_trip=1)
ALT2 = Params(alpha=2.5, q0=0.30, r=0.90, rho=0.65, n_cohort=2500.0, cap=1200.0,
              drift=0.35, jitter=12, wave=4, kappa=7.0, p_edge=0.45, theta=0.50,
              nu=0.06, gamma=5.0, W=24, F_cost=30.0, H_cost=60.0, b=0.06, v_val=2.5,
              c_p=1.2, R_cap=4, q_dom=0.45, c_B=1.2, H_b=120.0, q_common=0.08,
              k_trip=4)

# ---------------------------------------------------------------------------- helpers
def _is_tie(x: float, tol: float = 1e-12) -> bool:
    return abs(x - round(x)) <= tol * max(1.0, abs(x))


def _ceil_tol(x: float) -> int:
    """Ceiling that treats a value within 1e-12 of an integer as that integer."""
    if _is_tie(x):
        return int(round(x))
    return int(math.ceil(x))


def _floor_tol(x: float) -> int:
    if _is_tie(x):
        return int(round(x))
    return int(math.floor(x))


# ============================================================ Proposition 1: retry storm
def u_retry(P: Params = BASE) -> float:
    """u = r q0: retry intensity at full capacity."""
    return P.r * P.q0


def q_of(P: Params, x: float) -> float:
    """Congestion failure law q(x) = q0 x^alpha."""
    return P.q0 * (x ** P.alpha)


def amplification(P: Params, x: float) -> float:
    """Geometric retry amplification A(x) = 1/(1 - r q(x)); inf when r q(x) >= 1."""
    v = P.r * q_of(P, x)
    return math.inf if v >= 1.0 else 1.0 / (1.0 - v)


def F_load(P: Params, x: float) -> float:
    """F(x) = x (1 - u x^alpha): the base load whose stable steady state is x."""
    return x * (1.0 - u_retry(P) * x ** P.alpha)


def fold_x(P: Params = BASE) -> float:
    """Fold point x* = ((alpha+1) u)^{-1/alpha}."""
    return ((P.alpha + 1.0) * u_retry(P)) ** (-1.0 / P.alpha)


def fold_load(P: Params = BASE) -> float:
    """Critical base load rho_c = (alpha/(alpha+1)) x*."""
    return (P.alpha / (P.alpha + 1.0)) * fold_x(P)


def x_q(P: Params = BASE) -> float:
    """Load at which the failure law saturates: q(x_q) = 1, x_q = q0^{-1/alpha}."""
    return P.q0 ** (-1.0 / P.alpha)


def saturation_load(P: Params = BASE, rho: Optional[float] = None, R: int = 0) -> float:
    """Saturated (storm) equilibrium x = rho A_R(r); inf when r = 1 (no saturation)."""
    r = P.rho if rho is None else rho
    if P.r >= 1.0 and (R == 0 or R == math.inf):
        return math.inf
    return r * amp_capped(P.r, R)


def fold_x_uncapped(P: Params = BASE) -> float:
    return fold_x(P)


def threshold_load(R: int = 0, P: Params = BASE) -> float:
    """Largest base load with a low-load equilibrium: max_{0 < x <= x_q} F_R(x)."""
    xf = fold_x_capped(R, P) if R != 0 else fold_x(P)
    xq = x_q(P)
    if xf >= xq:
        return F_load_cap(P, xq, R) if R != 0 else F_load(P, xq)
    return F_load_cap(P, xf, R) if R != 0 else F_load(P, xf)


def threshold_is_fold(R: int = 0, P: Params = BASE) -> bool:
    """True when the low branch ends at an interior fold (discontinuous jump)."""
    xf = fold_x_capped(R, P) if R != 0 else fold_x(P)
    return xf < x_q(P)


def amp_at_fold(P: Params = BASE) -> float:
    """Retry amplification at the fold: (alpha+1)/alpha (independent of the parameters)."""
    return (P.alpha + 1.0) / P.alpha


def ceiling_load(P: Params = BASE) -> float:
    """Base load at which the stable branch reaches x = 1: rho = 1 - u."""
    return 1.0 - u_retry(P)


def u_tricritical(P: Params = BASE) -> float:
    """Retry intensity at which the fold touches the capacity ceiling: 1/(alpha+1)."""
    return 1.0 / (P.alpha + 1.0)


def u_min_reachable(P: Params = BASE) -> float:
    """Smallest u with rho_c < 1 (a fold reachable inside rho in (0, 1])."""
    a = P.alpha
    return (a ** a) / ((a + 1.0) ** (a + 1.0))


def u_critical(P: Params = BASE, rho: Optional[float] = None) -> float:
    """Unsaturated critical retry intensity u_c(rho) = alpha^alpha / ((alpha+1)^{alpha+1} rho^alpha).

    Proposition 1(iv): valid when the fold at u_c is unsaturated, i.e.
    ucrit_unsaturated(P, rho) is True.
    """
    r = P.rho if rho is None else rho
    a = P.alpha
    return (a ** a) / (((a + 1.0) ** (a + 1.0)) * (r ** a))


def ucrit_unsaturated(P: Params = BASE, rho: Optional[float] = None) -> bool:
    """True when the fold x*(u_c) = rho (alpha+1)/alpha lies below saturation x_q = q0^{-1/alpha}."""
    r = P.rho if rho is None else rho
    return r * (P.alpha + 1.0) / P.alpha < x_q(P)


def r_critical(P: Params = BASE, rho: Optional[float] = None) -> float:
    """Critical retry probability at base load rho (Proposition 1(iv), whole domain).

    When the fold at u_c is unsaturated this is u_c(rho)/q0. Otherwise the low branch ends
    at the saturation boundary max_{0<x<=x_q} F(x) = (1-r) x_q and r_c = 1 - rho/x_q.
    """
    r = P.rho if rho is None else rho
    if ucrit_unsaturated(P, r):
        return u_critical(P, r) / P.q0
    return max(0.0, 1.0 - r / x_q(P))


def stable_root(P: Params = BASE, rho: Optional[float] = None) -> Optional[float]:
    """Stable low-load equilibrium x_- in (0, x_q] (root of F(x) = rho); None above threshold."""
    r = P.rho if rho is None else rho
    if r <= 0.0:
        return 0.0
    thr = threshold_load(0, P)
    if r > thr:
        return None
    hi = min(fold_x(P), x_q(P))
    if abs(r - thr) <= 1e-15 * max(1.0, thr):
        return hi
    return float(brentq(lambda x: F_load(P, x) - r, 0.0, hi, xtol=1e-15, rtol=1e-15))


def unstable_root(P: Params = BASE, rho: Optional[float] = None) -> Optional[float]:
    """Unstable steady-state load x_+ (the larger root of F(x) = rho); None above rho_c."""
    r = P.rho if rho is None else rho
    if r <= 0.0 or r > fold_load(P):
        return None
    if r == fold_load(P):
        return fold_x(P)
    hi = fold_x(P) + 1.0
    while F_load(P, hi) > r:
        hi *= 2.0
    return float(brentq(lambda x: F_load(P, x) - r, fold_x(P), hi, xtol=1e-15, rtol=1e-15))


def regime(P: Params = BASE, rho: Optional[float] = None) -> str:
    """'storm' (above the threshold, saturated or runaway), 'over_capacity' (x_- > 1) or 'safe'."""
    r = P.rho if rho is None else rho
    if r > threshold_load(0, P):
        return "storm"
    x = stable_root(P, r)
    return "over_capacity" if x > 1.0 else "safe"


# ============================================================ Proposition 2: resonance
def dephase_fixed(s: float, k: int) -> float:
    """Peak fraction in the nominal slot of cycle k with a fixed per-agent drift: erf."""
    if s <= 0.0:
        return 1.0
    return float(erf(1.0 / (2.0 * math.sqrt(2.0) * k * s)))


def dephase_fresh(s: float, k: int) -> float:
    """Peak fraction with fresh iid jitter each cycle: variance k s^2."""
    if s <= 0.0:
        return 1.0
    return float(erf(1.0 / (2.0 * math.sqrt(2.0 * k) * s)))


def peak_fixed(P: Params = BASE, k: Optional[int] = None, s: Optional[float] = None) -> float:
    kk = P.wave if k is None else k
    ss = P.drift if s is None else s
    return P.n_cohort * dephase_fixed(ss, kk)


def peak_fresh(P: Params = BASE, k: Optional[int] = None, s: Optional[float] = None) -> float:
    kk = P.wave if k is None else k
    ss = P.drift if s is None else s
    return P.n_cohort * dephase_fresh(ss, kk)


def drift_critical(P: Params = BASE, k: Optional[int] = None, fresh: bool = False) -> float:
    """Smallest drift s with peak <= C. 0 when N <= C (boundary)."""
    kk = P.wave if k is None else k
    if P.n_cohort <= P.cap:
        return 0.0
    ratio = P.cap / P.n_cohort
    z = float(erfinv(ratio))
    if fresh:
        return 1.0 / (2.0 * math.sqrt(2.0 * kk) * z)
    return 1.0 / (2.0 * math.sqrt(2.0) * kk * z)


def sum_uniform_pmf(n: int, J: int) -> np.ndarray:
    """Exact pmf of the sum of n iid Uniform{0,...,J} by repeated convolution."""
    base = np.full(J + 1, 1.0 / (J + 1))
    out = base
    for _ in range(n - 1):
        out = np.convolve(out, base)
    return out


def pmf_incl_excl(n: int, J: int, s: int) -> float:
    """Exact P(sum of n Uniform{0,...,J} = s) by inclusion-exclusion."""
    if s < 0 or s > n * J:
        return 0.0
    total = 0
    k = 0
    while k <= n and s - k * (J + 1) >= 0:
        total += ((-1) ** k) * math.comb(n, k) * math.comb(s - k * (J + 1) + n - 1, n - 1)
        k += 1
    return total / float((J + 1) ** n)


def wave_peak_exact(n: int, J: int) -> float:
    """Exact peak of wave n: p_n(J) = P(S_n = floor(n J / 2))."""
    if J == 0:
        return 1.0
    return pmf_incl_excl(n, J, (n * J) // 2)


def wave_peak_clt(n: int, J: int) -> float:
    """Local-CLT peak of wave n: sqrt(6 / (pi n J (J+2))) (J >= 1)."""
    if J == 0:
        return 1.0
    return math.sqrt(6.0 / (math.pi * n * J * (J + 2.0)))


def wave_peak(P: Params = BASE, n: Optional[int] = None, J: Optional[int] = None) -> float:
    return wave_peak_exact(P.wave if n is None else n, P.jitter if J is None else J)


def jitter_critical_wave1(P: Params = BASE, n_cohort: Optional[float] = None,
                           cap: Optional[float] = None) -> int:
    """Critical uniform jitter J_c = ceil(N/C) - 1 for wave 1 (0 if N <= C)."""
    N = P.n_cohort if n_cohort is None else n_cohort
    C = P.cap if cap is None else cap
    if N <= C:
        return 0
    return max(0, int(math.ceil(N / C - 1e-12)) - 1)


def jitter_critical_clt(P: Params = BASE, n: Optional[int] = None) -> int:
    """Smallest J with the local-CLT peak N sqrt(6/(pi n J(J+2))) <= C."""
    n = P.wave if n is None else n
    if P.n_cohort <= P.cap:
        return 0
    target = 6.0 * (P.n_cohort ** 2) / (math.pi * n * (P.cap ** 2))   # J(J+2) >= target
    J = math.ceil(math.sqrt(1.0 + target) - 1.0 - 1e-12)
    return max(0, int(J))


# ============================================================ Proposition 3: cascade
def p_eff(P: Params = BASE, theta: Optional[float] = None) -> float:
    th = P.theta if theta is None else theta
    return P.p_edge * (1.0 - th)


def reproduction(P: Params = BASE, theta: Optional[float] = None) -> float:
    """Cascade branching factor lam = kappa p (1 - theta)."""
    return P.kappa * p_eff(P, theta)


def theta_c(P: Params = BASE) -> float:
    """Critical breaker coverage max(0, 1 - 1/(p kappa))."""
    if P.p_edge * P.kappa <= 1.0:
        return 0.0
    return 1.0 - 1.0 / (P.p_edge * P.kappa)


def giant_fraction(P: Params = BASE, theta: Optional[float] = None) -> float:
    """Giant cascade fraction of the Poisson graph: 1 + W0(-lam e^{-lam})/lam."""
    lam = reproduction(P, theta)
    if lam <= 1.0:
        return 0.0
    w = float(np.real(lambertw(-lam * math.exp(-lam), k=0)))
    return 1.0 + w / lam


def cascade_leverage(P: Params = BASE, theta: Optional[float] = None) -> float:
    """|dS/dtheta| = p kappa S (1-S)/(1 - lam (1-S)) (0 in the subcritical phase)."""
    lam = reproduction(P, theta)
    if lam <= 1.0:
        return 0.0
    S = giant_fraction(P, theta)
    den = 1.0 - lam * (1.0 - S)
    if den <= 0.0:
        return math.inf
    return P.kappa * P.p_edge * S * (1.0 - S) / den


def targeted_branching(P: Params = BASE, k0: Optional[int] = None) -> float:
    """Branching factor after protecting every node of degree >= k0.

    With Poisson(kappa) degrees, sum_{k<k0} k(k-1) p_k = kappa^2 P(Pois(kappa) <= k0-3),
    so the reproduction number is p kappa P(Pois(kappa) <= k0-3) (0 for k0 <= 2).
    """
    if k0 is None:
        k0 = k0_star(P)
    if k0 is None:
        return reproduction(P, 0.0)
    if k0 <= 2:
        return 0.0
    return P.p_edge * P.kappa * float(poisson.cdf(k0 - 3, P.kappa))


def k0_star(P: Params = BASE) -> Optional[int]:
    """Largest k0 >= 2 with targeted_branching(k0) <= 1; None if p kappa <= 1.

    Returns 1 when even protecting every node of degree >= 2 is not enough
    (the boundary case in which all nodes must be protected).
    """
    if P.p_edge * P.kappa <= 1.0:
        return None
    k0 = 2
    while targeted_branching(P, k0 + 1) <= 1.0:
        k0 += 1
        if k0 > 10000:
            break
    return k0


def targeted_coverage(P: Params = BASE, k0: Optional[int] = None) -> float:
    """Coverage P(K >= k0) of the targeted policy (0 when k0 is None)."""
    kk = k0_star(P) if k0 is None else k0
    if kk is None:
        return 0.0
    if kk <= 1:
        return 1.0
    return float(1.0 - poisson.cdf(kk - 1, P.kappa))


# ============================================================ Proposition 4: breaker
def mu0(P: Params = BASE) -> float:
    return P.nu * P.W


def mu1(P: Params = BASE) -> float:
    return P.gamma * P.nu * P.W


def alpha_false(k: int, P: Params = BASE) -> float:
    """False-trip probability P(Pois(mu0) >= k)."""
    return float(poisson.sf(k - 1, mu0(P)))


def beta_miss(k: int, P: Params = BASE) -> float:
    """Miss probability P(Pois(mu1) < k)."""
    return float(poisson.cdf(k - 1, mu1(P)))


def likelihood_ratio(x: int, P: Params = BASE) -> float:
    """Lambda(x) = P_1(x)/P_0(x) = gamma^x exp(-(gamma-1) mu0)."""
    return (P.gamma ** x) * math.exp(-(P.gamma - 1.0) * mu0(P))


def risk(k: int, P: Params = BASE) -> float:
    """Bayes loss F alpha_F(k) + H beta(k) (alpha_F is the false-trip rate)."""
    return P.F_cost * alpha_false(k, P) + P.H_cost * beta_miss(k, P)


def k_star(P: Params = BASE) -> int:
    """Smallest integer k >= 0 with Lambda(k) >= F/H (Bayes-optimal trip threshold)."""
    t = (math.log(P.F_cost / P.H_cost) + (P.gamma - 1.0) * mu0(P)) / math.log(P.gamma)
    return max(0, _ceil_tol(t))


def frontier_slope(k: int, P: Params = BASE) -> float:
    """Magnitude of the discrete frontier slope [beta(k+1)-beta(k)]/[alpha_F(k)-alpha_F(k+1)]
    = Lambda(k); the slope d beta / d alpha_F itself is -Lambda(k)."""
    return likelihood_ratio(k, P)


def cooldown_rate_opt(P: Params = BASE) -> float:
    """c* = sqrt(v b / c_p), clamped to c <= 1 (minimum cooldown of one slot)."""
    return min(1.0, math.sqrt(P.v_val * P.b / P.c_p))


def cooldown_opt(P: Params = BASE) -> float:
    """Optimal mean cooldown T* = 1/c* in slots (boundary 1 slot)."""
    return 1.0 / cooldown_rate_opt(P)


def cooldown_loss(c: float, P: Params = BASE) -> float:
    """Loss per incident v (1-c)/c + c_p c/b (blocked healthy slots + probes)."""
    return P.v_val * (1.0 - c) / c + P.c_p * c / P.b


def cooldown_admissible(P: Params = BASE) -> bool:
    """True when the interior optimum lies in the admissible range c* <= 1."""
    return math.sqrt(P.v_val * P.b / P.c_p) <= 1.0


# ============================================================ Proposition 5: retry cap
def amp_capped(v: float, R: int) -> float:
    """A_R(v) = sum_{j=0}^{R-1} v^j (R=0 or inf: unlimited geometric sum)."""
    if v >= 1.0 and (R == 0 or R == math.inf):
        return math.inf
    if R == 0 or R == math.inf:
        return 1.0 / (1.0 - v)
    if abs(v - 1.0) < 1e-12:
        return float(R)
    return (1.0 - v ** R) / (1.0 - v)


def F_load_cap(P: Params, x: float, R: int) -> float:
    """Base load whose steady state is x under retry cap R: x / A_R(u x^alpha)."""
    return x / amp_capped(u_retry(P) * x ** P.alpha, R)


def cap_critical(P: Params = BASE, rho: Optional[float] = None, v: Optional[float] = None) -> float:
    """Largest cap R with rho A_R(v) <= 1 (uncongested).

    Returns math.inf when any cap is safe (rho <= 1 - v), 0 when rho > 1 (base load
    alone exceeds capacity).
    """
    r = P.rho if rho is None else rho
    vv = P.r * P.q0 if v is None else v
    if r > 1.0:
        return 0.0
    if r <= 1.0 - vv:
        return math.inf
    if vv >= 1.0:
        return 0.0
    val = math.log(1.0 - (1.0 - vv) / r) / math.log(vv)
    return float(max(0, _floor_tol(val)))


def fold_load_capped(R: int, P: Params = BASE) -> float:
    """Fold base load with retry cap R (closed form for R = 1, 2, 3 at alpha = 2)."""
    u = u_retry(P)
    a = P.alpha
    if R == 1:
        return math.inf
    if R == 0:                                    # unlimited
        return fold_load(P)
    if R == 2:
        if a < 1.0:
            return math.inf
        if abs(a - 1.0) < 1e-12:
            return 1.0 / u
        xs = (1.0 / (u * (a - 1.0))) ** (1.0 / a)
        return ((a - 1.0) / a) * xs
    if R == 3 and abs(a - 2.0) < 1e-12:
        y = (math.sqrt(13.0) - 1.0) / 6.0
        return math.sqrt(y / u) / (1.0 + y + y * y)
    # general R: dense search on log x followed by golden refinement
    lo, hi = 1e-6, 50.0
    grid = np.exp(np.linspace(math.log(lo), math.log(hi), 4000))
    vals = np.array([F_load_cap(P, float(x), R) for x in grid])
    i = int(np.argmax(vals))
    a_, b_ = grid[max(0, i - 1)], grid[min(len(grid) - 1, i + 1)]
    for _ in range(200):
        m1 = a_ + (b_ - a_) / 3.0
        m2 = b_ - (b_ - a_) / 3.0
        if F_load_cap(P, m1, R) < F_load_cap(P, m2, R):
            a_ = m1
        else:
            b_ = m2
    return F_load_cap(P, 0.5 * (a_ + b_), R)


def cap_fold_ratio(R: int, P: Params = BASE) -> float:
    """Fold load under cap R divided by the uncapped fold load."""
    return fold_load_capped(R, P) / fold_load(P)


def fold_x_capped(R: int, P: Params = BASE) -> float:
    """Argmax x of F_load_cap(x, R) (the capped fold load's location)."""
    if R == 0:
        return fold_x(P)
    if R == 1:
        return math.inf
    u = u_retry(P)
    a = P.alpha
    if R == 2 and a > 1.0:
        return (1.0 / (u * (a - 1.0))) ** (1.0 / a)
    if R == 3 and abs(a - 2.0) < 1e-12:
        y = (math.sqrt(13.0) - 1.0) / 6.0
        return math.sqrt(y / u)
    grid = np.exp(np.linspace(math.log(1e-6), math.log(50.0), 4000))
    vals = np.array([F_load_cap(P, float(x), R) for x in grid])
    i = int(np.argmax(vals))
    lo, hi = grid[max(0, i - 1)], grid[min(len(grid) - 1, i + 1)]
    for _ in range(200):
        m1 = lo + (hi - lo) / 3.0
        m2 = hi - (hi - lo) / 3.0
        if F_load_cap(P, m1, R) < F_load_cap(P, m2, R):
            lo = m1
        else:
            hi = m2
    return 0.5 * (lo + hi)


def stable_root_cap(P: Params, rho: Optional[float] = None, R: int = 0) -> Optional[float]:
    """Stable steady-state load under retry cap R; None above the capped fold load."""
    r = P.rho if rho is None else rho
    if R == 0:
        return stable_root(P, r)
    if R == 1:
        return r
    fmax = fold_load_capped(R, P)
    if r > fmax:
        return None
    if abs(r - fmax) <= 1e-15 * max(1.0, fmax):
        return fold_x_capped(R, P)
    xp = fold_x_capped(R, P)
    return float(brentq(lambda x: F_load_cap(P, x, R) - r, 0.0, xp, xtol=1e-15, rtol=1e-15))


# ============================================================ Proposition 6: frontier + bulkhead
def frontier_convex(P: Params = BASE, k: int = 3) -> bool:
    """True iff the discrete frontier slope is increasing along the frontier (convex)."""
    return likelihood_ratio(k + 1, P) >= likelihood_ratio(k, P)


def bulkhead_cont(P: Params = BASE) -> float:
    """Continuous bulkhead optimum B* = ln(H_b (1-q_c) ln(1/q) / c_B) / ln(1/q); 0 if <= 0."""
    q = P.q_dom
    arg = P.H_b * (1.0 - P.q_common) * math.log(1.0 / q) / P.c_B
    if arg <= 1.0:
        return 0.0
    return math.log(arg) / math.log(1.0 / q)


def bulkhead_loss(B: int, P: Params = BASE) -> float:
    """Expected loss per epoch c_B B + H_b (q_c + (1-q_c) q^B)."""
    return P.c_B * B + P.H_b * (P.q_common + (1.0 - P.q_common) * (P.q_dom ** B))


def bulkhead_int(P: Params = BASE) -> int:
    """Integer bulkhead optimum argmin_{B >= 1} (c_B B + H_b q^B)."""
    best_B, best_v = 1, bulkhead_loss(1, P)
    B = 2
    while B <= 400:
        v = bulkhead_loss(B, P)
        if v < best_v - 1e-15:
            best_B, best_v = B, v
        B += 1
    return best_B


def bulkhead_failure_prob(B: int, P: Params = BASE) -> float:
    """Probability that every failure domain fails: q_c + (1-q_c) q^B."""
    return P.q_common + (1.0 - P.q_common) * (P.q_dom ** B)


def principal_values(P: Params = BASE) -> Dict[str, float]:
    """Headline closed-form values at P (used for macros, tables and the abstract)."""
    out: Dict[str, float] = {}
    x_star = fold_x(P)
    out["u"] = u_retry(P)
    out["rho_c"] = threshold_load(0, P)
    out["rho_fold_unsat"] = fold_load(P)
    out["rho_sat"] = (1.0 - P.r) * x_q(P)
    out["x_q"] = x_q(P)
    out["x_sat_rho"] = saturation_load(P, P.rho)
    out["threshold_is_fold"] = float(threshold_is_fold(0, P))
    out["x_star"] = x_star
    out["amp_fold"] = amp_at_fold(P)
    out["rho_ceiling"] = ceiling_load(P)
    out["u_tricritical"] = u_tricritical(P)
    out["u_min"] = u_min_reachable(P)
    out["u_c_rho"] = u_critical(P, P.rho)
    out["r_c_rho"] = r_critical(P, P.rho)
    xm = stable_root(P, P.rho)
    out["x_stable"] = float("nan") if xm is None else xm
    out["dephase_fixed"] = dephase_fixed(P.drift, P.wave)
    out["dephase_fresh"] = dephase_fresh(P.drift, P.wave)
    out["peak_fixed"] = peak_fixed(P)
    out["peak_fresh"] = peak_fresh(P)
    out["drift_crit_fixed"] = drift_critical(P, P.wave, fresh=False)
    out["drift_crit_fresh"] = drift_critical(P, P.wave, fresh=True)
    out["wave_peak"] = wave_peak(P)
    out["wave_p1"] = 1.0 / (P.jitter + 1.0)
    out["wave_clt"] = wave_peak_clt(P.wave, P.jitter)
    out["J_c_wave1"] = float(jitter_critical_wave1(P))
    out["J_c_clt"] = float(jitter_critical_clt(P))
    out["lam_rep"] = reproduction(P)
    out["theta_c"] = theta_c(P)
    out["giant"] = giant_fraction(P)
    out["leverage"] = cascade_leverage(P)
    out["k0_star"] = float(k0_star(P)) if k0_star(P) is not None else float("nan")
    out["theta_targeted"] = targeted_coverage(P)
    out["branching_targeted"] = targeted_branching(P)
    out["mu0"] = mu0(P)
    out["mu1"] = mu1(P)
    out["k_star"] = float(k_star(P))
    kk = k_star(P)
    out["alpha_false"] = alpha_false(kk, P)
    out["beta_miss"] = beta_miss(kk, P)
    out["risk"] = risk(kk, P)
    out["LR_kstar"] = likelihood_ratio(kk, P)
    out["c_opt"] = cooldown_rate_opt(P)
    out["T_opt"] = cooldown_opt(P)
    out["cooldown_loss"] = cooldown_loss(cooldown_rate_opt(P), P)
    out["R_cap_crit_089"] = cap_critical(P, 0.89)
    out["fold_R2"] = threshold_load(2, P)
    out["fold_R3"] = threshold_load(3, P)
    out["fold_R2_uncapped"] = fold_load_capped(2, P)
    out["fold_R2_ratio"] = threshold_load(2, P) / threshold_load(0, P)
    out["fold_R3_ratio"] = threshold_load(3, P) / threshold_load(0, P)
    out["x_sat_R2"] = saturation_load(P, P.rho, 2)
    out["B_star"] = bulkhead_cont(P)
    out["B_int"] = float(bulkhead_int(P))
    out["bulk_loss"] = bulkhead_loss(bulkhead_int(P), P)
    out["bulk_pfail"] = bulkhead_failure_prob(bulkhead_int(P), P)
    out["bulk_pfail_1"] = bulkhead_failure_prob(1, P)
    out["bulk_no_common_B"] = (
        math.log(P.H_b * math.log(1.0 / P.q_dom) / P.c_B) / math.log(1.0 / P.q_dom))
    return out
