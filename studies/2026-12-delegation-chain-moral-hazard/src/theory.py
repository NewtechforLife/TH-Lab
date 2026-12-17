"""Closed-form theory of the multi-level delegation chain (Study 7).

A principal (P) delegates a task down a regular delegation tree of depth D and
branching (parallel) width M.  The tree has

    N(D, M) = sum_{d=0}^{D-1} M^d = (M^D - 1) / (M - 1)   for M >= 2,   N(D, 1) = D

agents.  Every agent i chooses a verification action: V (verify) at private cost c,
or S (shortcut) at zero cost; a mixed action is e_i = Pr(V) in [0, 1].

Defect technology (weakest link).  With probability p0 the task carries a defect;
it escapes (a *violation*) unless every agent verifies:

    Q(e) = p0 * (1 - prod_i e_i).

Audit.  After the task is finished the principal audits the terminal outcome with
probability p_A.  (An audit detects a violation whenever one exists.)  The expected
audit cost is a * p_A.  If a violation is detected a penalty pool F is collected and
allocated to the agents by a *liability rule* (lambda_i = agent i's liability when a
violation is detected):

    EQ   equal joint liability:            lambda_i = F / N
    ATT  provenance attribution (kappa):   with prob. kappa the log points to a uniformly
                                           random shortcutter (who pays F); otherwise
                                           equal split F / N
    SH   Shapley responsibility (kappa):   with prob. kappa the shortcutter set S is
                                           revealed and the pool is split equally among
                                           its members (the Shapley value of the blame
                                           game); otherwise equal split F / N
    JS   joint-and-several exposure:       every agent is exposed to the full F
    ESC  individual escrow/bond w:         each agent posts a bond w; on a detected
                                           violation every agent forfeits its bond
                                           (lambda_i = w), independently of N

Payoffs.  Agent i:  -c * 1[V] - lambda_i * 1[detected].
Principal (social) objective:  W = v N - (total effort cost) - a p_A - H * Q.

Everything the manuscript states as a proposition is a function in this module.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Dict, Optional, Sequence, Tuple

import numpy as np


# ---------------------------------------------------------------------------
# parameters
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Params:
    """Baseline parameters of the delegation-chain game."""

    p0: float = 0.4      # probability that the task carries a defect
    p_A: float = 0.5     # terminal audit probability
    F: float = 10.0      # penalty pool (fine) on a detected violation
    c: float = 0.25      # private cost of verification
    H: float = 6.0       # harm of a violation borne by the principal
    a: float = 0.4       # cost of audit intensity (cost = a * p_A)
    v: float = 1.0       # output value contributed by each agent
    Fmax: float = 10.0   # legal / solvency cap on the penalty pool
    kappa: float = 0.0   # provenance attribution strength in [0, 1]
    w: float = 0.0       # per-agent escrow bond (used by the ESC rule)

    # derived ---------------------------------------------------------------
    @property
    def A(self) -> float:
        """Expected penalty intensity A = p_A p0 F."""
        return self.p_A * self.p0 * self.F

    @property
    def Nstar(self) -> float:
        """Critical number of agents N* = p_A p0 F / c: all-verify iff N <= N* (EQ)."""
        return self.A / self.c

    @property
    def wstar(self) -> float:
        """Minimum per-agent bond w* = c / (p_A p0) that makes verification depth-free."""
        return self.c / (self.p_A * self.p0)

    @property
    def kappa_sat(self) -> float:
        """Attribution strength above which depth is unbounded: 1 / N*."""
        return 1.0 / self.Nstar


# ---------------------------------------------------------------------------
# the delegation tree
# ---------------------------------------------------------------------------
def n_agents(D: int, M: int) -> int:
    """Number of agents N(D, M) of a regular M-ary delegation tree of depth D."""
    if D < 1 or M < 1:
        raise ValueError("depth and width must be positive integers")
    if M == 1:
        return int(D)
    return int((M ** D - 1) // (M - 1))


def depth_star(p: Params, M: int) -> int:
    """Largest depth D with N(D, M) <= N* (closed form; 0 if even D=1 fails)."""
    Ns = p.Nstar
    if Ns < 1.0:
        return 0
    if M == 1:
        return int(math.floor(Ns + 1e-12))
    return int(math.floor(math.log(1.0 + (M - 1) * Ns) / math.log(M) + 1e-12))


def width_star(p: Params, D: int, cap: int = 10 ** 6) -> int:
    """Largest width M with N(D, M) <= N*.  For D = 1 every width is feasible."""
    if D <= 1:
        return cap
    lo, hi = 1, 2
    while hi < cap and n_agents(D, hi) <= p.Nstar:
        lo, hi = hi, min(cap, hi * 2)
    if hi >= cap and n_agents(D, hi) <= p.Nstar:
        return hi
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if n_agents(D, mid) <= p.Nstar:
            lo = mid
        else:
            hi = mid
    return lo


# ---------------------------------------------------------------------------
# liability rules: the deviator's liability and the incentive constraint
# ---------------------------------------------------------------------------
def liability_dev(N: int, rule: str, p: Params) -> float:
    """Expected liability of an agent *conditional on a detected violation* when
    it is the sole shortcutter (lambda^dev).  Its verification is a best reply to
    'all others verify' iff p_A p0 lambda^dev >= c."""
    F = p.F
    if rule == "eq":
        return F / N
    if rule in ("att", "sh"):
        return p.kappa * F + (1.0 - p.kappa) * F / N
    if rule == "js":
        return min(F, p.w) if p.w > 0 else F
    if rule == "esc":
        return p.w
    raise ValueError(rule)


def ic_lhs(N: int, rule: str, p: Params) -> float:
    """Left-hand side of the incentive constraint: p_A p0 lambda^dev."""
    return p.p_A * p.p0 * liability_dev(N, rule, p)


def ic_holds(N: int, rule: str, p: Params) -> bool:
    """All-verify is a Nash equilibrium iff ic_lhs >= c."""
    return ic_lhs(N, rule, p) >= p.c - 1e-15


def p_A_min(N: int, rule: str, p: Params) -> float:
    """Smallest audit probability that implements all-verify (may exceed 1)."""
    lam = liability_dev(N, rule, p)
    if lam <= 0.0:
        return float("inf")
    return p.c / (p.p0 * lam)


def pool_min(N: int, rule: str, p: Params) -> float:
    """Smallest penalty pool F (at the baseline p_A) that implements all-verify."""
    lam_per_F = liability_dev(N, rule, replace(p, F=1.0))
    return p.c / (p.p_A * p.p0 * lam_per_F)


# ---------------------------------------------------------------------------
# baseline (equal joint liability, EQ): equilibrium and the collapse boundary
# ---------------------------------------------------------------------------
def x_star_eq(N: int, p: Params) -> float:
    """Unstable symmetric mixed equilibrium x* = (N / N*)^{1/(N-1)} (N >= 2, N < N*)."""
    if N < 2:
        return float("nan")
    r = N / p.Nstar
    if r >= 1.0:
        return float("nan")
    return float(r ** (1.0 / (N - 1)))


def payoff_diff(x: float, N: int, p: Params, rule: str = "eq") -> float:
    """Payoff(verify) - payoff(shortcut) of a symmetric profile x.

    For N agents, at symmetric verification probability x:

      EQ      D(x) = -c + (A/N) x^{N-1}
      ATT/SH  D(x) = -c + A [ kappa E_x(1/(1+K)) + (1-kappa) x^{N-1}/N ]
              with K ~ Bin(N-1, 1-x),  E_x(1/(1+K)) = (1 - x^N) / (N (1 - x))
      JS      D(x) = -c + p_A p0 min(F, w) x^{N-1}
      ESC     D(x) = -c + p_A p0 w x^{N-1}
    """
    A = p.A
    if rule == "eq":
        return -p.c + (A / N) * x ** (N - 1)
    if rule in ("att", "sh"):
        E = 1.0 if x >= 1.0 else (1.0 - x ** N) / (N * (1.0 - x))
        return -p.c + A * (p.kappa * E + (1.0 - p.kappa) * x ** (N - 1) / N)
    if rule == "js":
        lam = min(p.F, p.w) if p.w > 0 else p.F
        return -p.c + p.p_A * p.p0 * lam * x ** (N - 1)
    if rule == "esc":
        return -p.c + p.p_A * p.p0 * p.w * x ** (N - 1)
    raise ValueError(rule)


def tipping_point(N: int, p: Params, rule: str = "eq", tol: float = 1e-13) -> Optional[float]:
    """Interior symmetric equilibrium D(x) = 0 in (0, 1), or None if there is none."""
    f0, f1 = payoff_diff(0.0, N, p, rule), payoff_diff(1.0, N, p, rule)
    if f0 >= 0.0 or f1 <= 0.0:
        return None
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if payoff_diff(mid, N, p, rule) > 0.0:
            hi = mid
        else:
            lo = mid
        if hi - lo < tol:
            break
    return 0.5 * (lo + hi)


def violation_prob(x: float, N: int, p: Params) -> float:
    """Violation probability Q(x) = p0 (1 - x^N) of a symmetric profile."""
    return p.p0 * (1.0 - x ** N)


# ---------------------------------------------------------------------------
# provenance attribution and Shapley responsibility
# ---------------------------------------------------------------------------
def kappa_star(N: int, p: Params) -> float:
    """Minimum attribution strength that restores all-verify at tree size N."""
    Ns = p.Nstar
    if N <= Ns:
        return 0.0
    return float((N / Ns - 1.0) / (N - 1.0))


def kappa_recovery(N: int, p: Params) -> float:
    """Attribution strength above which all-shortcut stops attracting (D(0) > 0):
    kappa > N / N*.  Returns inf when the threshold exceeds 1."""
    val = N / p.Nstar
    return float(val) if val <= 1.0 else float("inf")


def n_att(p: Params, kappa: float) -> float:
    """Largest tree size N with all-verify an NE under ATT(kappa); inf above 1/N*."""
    Ns = p.Nstar
    if kappa >= 1.0 / Ns:
        return float("inf")
    return float(Ns * (1.0 - kappa) / (1.0 - kappa * Ns))


def depth_star_att(p: Params, M: int) -> int:
    """Largest depth with N(D, M) <= n_att(kappa)."""
    N = n_att(p, p.kappa)
    if not math.isfinite(N):
        return 10 ** 6
    if N < 1.0:
        return 0
    if M == 1:
        return int(math.floor(N + 1e-12))
    return int(math.floor(math.log(1.0 + (M - 1) * N) / math.log(M) + 1e-12))


def shapley_blame(N: int, culprits: Sequence[int]) -> np.ndarray:
    """Shapley value of the blame game v(T) = 1[T intersects S] on N players.

    Returns the vector phi of length N: phi_i = 1/|S| for i in S, 0 otherwise.
    (Computed directly from the definition for N <= 10; the closed form is the
    symmetry argument used in Proposition 4.)
    """
    S = set(culprits)
    if not S:
        return np.zeros(N)
    phi = np.zeros(N)
    k = len(S)
    for i in S:
        phi[i] = 1.0 / k
    return phi


def shapley_shapley_direct(N: int, culprits: Sequence[int]) -> np.ndarray:
    """Brute-force Shapley value by averaging marginal contributions over all
    permutations (used by the verifier; exact for small N)."""
    import itertools

    S = set(culprits)
    if not S:
        return np.zeros(N)

    def v(T) -> float:
        return 1.0 if (set(T) & S) else 0.0

    phi = np.zeros(N)
    perms = list(itertools.permutations(range(N)))
    for perm in perms:
        T: list = []
        for i in perm:
            phi[i] += v(T + [i]) - v(T)
            T.append(i)
    return phi / len(perms)


# ---------------------------------------------------------------------------
# first best, agency cost lower bound, welfare
# ---------------------------------------------------------------------------
def first_best_verify(N: int, p: Params) -> bool:
    """Social optimum verifies iff c N <= p0 H."""
    return p.c * N <= p.p0 * p.H


def liability_budget_min(N: int, p: Params) -> float:
    """Lower bound on the sum of deviator liabilities sum_i lambda_i^dev = N c/(p_A p0).

    (Its EQ value N * F/N = F equals the pool F_min; it is also the total bond
    N w* that an individual escrow needs.)"""
    return N * p.c / (p.p_A * p.p0)


def monitoring_cost(N: int, rule: str, p: Params) -> float:
    """Minimum expected audit cost a * p_A_min to implement all-verify (inf if impossible)."""
    pa = p_A_min(N, rule, p)
    if pa > 1.0 + 1e-15:
        return float("inf")
    return p.a * pa


def agency_cost_eq(N: int, p: Params) -> float:
    """Lower bound on the excess cost of implementation under EQ and penalty cap
    Fmax:  a c N / (p0 Fmax)  (valid while p_A_min <= 1)."""
    return p.a * p.c * N / (p.p0 * p.Fmax)


def welfare_verify(N: int, rule: str, p: Params) -> float:
    """Principal/social payoff when verification is implemented: (v - c) N - a p_A_min."""
    pa = p_A_min(N, rule, p)
    if pa > 1.0 + 1e-15:
        return float("-inf")
    return (p.v - p.c) * N - p.a * pa


def welfare_collapse(N: int, p: Params) -> float:
    """Payoff when verification collapses (unique equilibrium all-shortcut, p_A = 0):
    v N - p0 H."""
    return p.v * N - p.p0 * p.H


def welfare_optimal(N: int, rule: str, p: Params) -> Tuple[float, str]:
    """max over {verify, collapse} of the principal's payoff, with the action chosen."""
    wv, wc = welfare_verify(N, rule, p), welfare_collapse(N, p)
    if wv >= wc:
        return wv, "verify"
    return wc, "collapse"


def verify_is_worth(N: int, rule: str, p: Params) -> bool:
    """Verification (with the minimum audit) beats collapse iff p0 H - c N >= a p_A_min."""
    return welfare_verify(N, rule, p) >= welfare_collapse(N, p)


def harm_threshold(N: int, rule: str, p: Params) -> float:
    """Minimum harm H for which implementing verification beats collapse."""
    pa = p_A_min(N, rule, p)
    if pa > 1.0 + 1e-15:
        return float("inf")
    return (p.c * N + p.a * pa) / p.p0


# ---------------------------------------------------------------------------
# comparative statics (finite-difference checked in verify_theory.py)
# ---------------------------------------------------------------------------
def exchange_F_pA(p: Params) -> float:
    """dF/dp_A along the implementation boundary p_A p0 F ell(N) = c:  dF/dp_A = -F/p_A."""
    return -p.F / p.p_A


def exchange_kappa_Nstar(N: int, p: Params) -> float:
    """d kappa* / d N* with kappa* = (N/N* - 1)/(N - 1):  -N / ((N-1) N*^2)."""
    return -N / ((N - 1) * p.Nstar ** 2)


def exchange_depth_width(D: int, M: int) -> float:
    """dM/dD along the tree-size level set N(D,M) = const (implicit differentiation)."""
    # dN/dD = M^{D-1} ln M / (M-1) ... for M >= 2: use exact finite difference
    # closed form: N = (M^D -1)/(M-1).  dN/dM and dN/dD are evaluated analytically.
    if M == 1:
        return float("nan")
    dN_dD = (M ** D) * math.log(M) / (M - 1.0)
    # d/dM [(M^D - 1)/(M-1)] = [D M^{D-1}(M-1) - (M^D -1)]/(M-1)^2
    dN_dM = (D * M ** (D - 1) * (M - 1) - (M ** D - 1)) / (M - 1.0) ** 2
    return -dN_dD / dN_dM


# ---------------------------------------------------------------------------
# convenience
# ---------------------------------------------------------------------------
def with_params(p: Params, **changes) -> Params:
    return replace(p, **changes)


BASE = Params()


def summary(p: Params = BASE) -> Dict[str, float]:
    """Baseline row quoted in Table 1."""
    return {
        "p0": p.p0, "p_A": p.p_A, "F": p.F, "c": p.c, "H": p.H, "a": p.a,
        "v": p.v, "Fmax": p.Fmax,
        "A": p.A, "Nstar": p.Nstar, "wstar": p.wstar, "kappa_sat": p.kappa_sat,
        "depth_star_M1": depth_star(p, 1),
        "depth_star_M2": depth_star(p, 2),
        "depth_star_M3": depth_star(p, 3),
    }
