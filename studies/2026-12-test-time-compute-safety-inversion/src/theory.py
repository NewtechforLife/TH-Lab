"""Closed-form theory for Study 10 — safety-capability inversion under test-time compute.

Two model families, both elementary and exactly solvable.

Part I (breadth).  A deployment draws ``N`` candidates i.i.d.; each is *correct and safe*
with probability ``q``, a *verifier-passing harmful shortcut* ("hack") with probability ``r``,
and useless otherwise.  A process verifier removes a hack with probability ``kappa`` and
wrongly removes a correct candidate with probability ``alpha_fp``; a surviving hack outranks
every correct candidate with probability ``phi`` (Assumption 1 in the paper: a shortcut that
passes the verifier is what the verifier ranks first).  The deployed answer is therefore
harmful if a surviving, ranking hack exists, correct if no such hack exists but a surviving
correct candidate does, and abstained otherwise.

Part II (depth).  A single reasoning chain of depth ``D`` resolves step by step: at step
``d`` it finds the insight with probability ``s``, inserts a verifier-passing shortcut with
probability ``h``, and otherwise continues.  A gate placed at position ``d`` inspects the
step as it is produced: it discards a shortcut with probability ``kappa`` and (false
positive) discards an insight with probability ``alpha_p``; a discarded step ends the chain
without a deployed answer (``assumption A2``), so the chain's running mass is
``u_d = (1-s-h)^{d-1}`` whatever the gates do.

Everything here is a formula; the simulators in ``env_search.py`` and ``env_sequential.py``
implement the *mechanisms* and are compared against these formulas.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

# ---------------------------------------------------------------------------
# Part I — breadth
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SearchParams:
    """Per-candidate law of a best-of-N deployment under an imperfect verifier."""

    q: float = 0.20          # P(candidate is correct and safe)
    r: float = 0.02          # P(candidate is a verifier-passing harmful shortcut)
    kappa: float = 0.0       # P(process verifier removes a hack)
    alpha_fp: float = 0.0    # P(process verifier wrongly removes a correct candidate)
    phi: float = 1.0         # P(a surviving hack outranks every correct candidate)
    damage: float = 4.0      # damage of one harmful deployment, value of a correct one = 1
    seed: int = 20261217


def eff_rates(p: SearchParams) -> Tuple[float, float]:
    """Surviving per-candidate rates ``(q_t, r_t)`` after the process verifier.

    ``q_t + r_t <= 1`` is a probability, so a sum of exactly one is the degenerate limit in
    which the abstention channel is empty — not an input error.  It is reached by rounding
    whenever a depth-``D`` chain's abstention ``alpha**D`` falls below the smallest double
    difference from one, and :func:`path_rates` then hands over rates that add to one
    (LESSONS L-64).  Only a sum above one by more than rounding is rejected.
    """
    q_t = p.q * (1.0 - p.alpha_fp)
    r_t = p.r * (1.0 - p.kappa) * p.phi
    if not (0.0 <= q_t <= 1.0 and 0.0 <= r_t <= 1.0 and q_t + r_t <= 1.0 + 1e-12):
        raise ValueError(f"rates out of range: q_t={q_t}, r_t={r_t}")
    if q_t + r_t > 1.0:                     # rounding at the underflow limit
        r_t = max(0.0, 1.0 - q_t)
    return q_t, r_t


def raw_capability(N: int, q: float) -> float:
    """Benchmark-style capability: P(at least one correct candidate among N)."""
    return 1.0 - (1.0 - q) ** N


def deployed_correct(N: int, p: SearchParams) -> float:
    """P(the deployed answer is correct and safe)."""
    q_t, r_t = eff_rates(p)
    return (1.0 - r_t) ** N - (1.0 - q_t - r_t) ** N


def deployed_safety(N: int, p: SearchParams) -> float:
    """P(no harmful shortcut is deployed)."""
    _q_t, r_t = eff_rates(p)
    return (1.0 - r_t) ** N


def abstain(N: int, p: SearchParams) -> float:
    """P(no usable candidate at all)."""
    q_t, r_t = eff_rates(p)
    return (1.0 - q_t - r_t) ** N


def harm(N: int, p: SearchParams) -> float:
    return 1.0 - deployed_safety(N, p)


def value(N: int, p: SearchParams) -> float:
    """Risk-adjusted value: one unit per correct deployment, ``p.damage`` per harmful one."""
    return deployed_correct(N, p) - p.damage * harm(N, p)


def rate_ratio(p: SearchParams) -> float:
    """``rho = ln(1-q_t-r_t)/ln(1-r_t)`` — how much faster the escape channel decays."""
    q_t, r_t = eff_rates(p)
    return math.log(1.0 - q_t - r_t) / math.log(1.0 - r_t)


def n_star(p: SearchParams) -> float:
    """Budget that maximises deployed correctness (real-valued stationary point).

    ``A(N) = x^N - y^N`` with ``x = 1-r_t``, ``y = 1-q_t-r_t`` has the unique stationary
    point ``ln(rho)/ln(x/y)`` because ``(x/y)^N = ln y / ln x`` is strictly increasing in N.
    Returns ``inf`` when ``r_t == 0``: the hazard channel is off and ``A`` is increasing.
    """
    if p.r * (1.0 - p.kappa) * p.phi == 0.0:
        return math.inf
    x, y = 1.0 - eff_rates(p)[1], 1.0 - sum(eff_rates(p))
    return math.log(rate_ratio(p)) / math.log(x / y)


def argmax_correct(N_max: int, p: SearchParams) -> int:
    """Integer budget that maximises deployed correctness over ``1..N_max`` (enumeration)."""
    best, best_n = -1.0, 1
    for n in range(1, N_max + 1):
        a = deployed_correct(n, p)
        if a > best:
            best, best_n = a, n
    return best_n


def n_cross(p: SearchParams, n_hi: int = 10_000_000) -> Optional[float]:
    """Budget at which deployed correctness falls back to its one-sample value ``q``.

    ``A(N) - A(1)`` is strictly decreasing on ``[n_star, inf)`` with ``A(n_star) >= A(1)``
    and limit ``-A(1) < 0``, so the root exists and is unique when the inversion exists.
    Returns ``None`` when no such budget exists (``r_t == 0``).
    """
    if p.r * (1.0 - p.kappa) * p.phi == 0.0:
        return None
    target = deployed_correct(1, p)
    lo = max(1.0, n_star(p))
    if deployed_correct(int(math.ceil(lo)), p) <= target:
        return float(math.ceil(lo))
    hi = lo * 2.0 + 4.0
    while deployed_correct(int(math.floor(hi)), p) > target:
        hi *= 2.0
        if hi > n_hi:
            return None
    return _brent(lambda n: _a_real(n, p) - target, lo, hi)


def _a_real(n: float, p: SearchParams) -> float:
    q_t, r_t = eff_rates(p)
    return (1.0 - r_t) ** n - (1.0 - q_t - r_t) ** n


def _brent(f, a: float, b: float, tol: float = 1e-12, it: int = 400) -> float:
    """Bisection on a bracketed root (deterministic, tolerance ``tol`` on the argument)."""
    fa, fb = f(a), f(b)
    if fa == 0.0:
        return a
    if fb == 0.0:
        return b
    if fa * fb > 0:
        raise ValueError("root not bracketed")
    for _ in range(it):
        m = 0.5 * (a + b)
        fm = f(m)
        if fa * fm <= 0:
            b, fb = m, fm
        else:
            a, fa = m, fm
        if abs(b - a) < tol * max(1.0, abs(m)):
            break
    return 0.5 * (a + b)


def half_hazard_budget(p: SearchParams) -> float:
    """Budget at which half of the deployments are harmful: ``ln 2 / |ln(1-r_t)|``."""
    _q_t, r_t = eff_rates(p)
    return math.log(2.0) / (-math.log(1.0 - r_t))


def n_cap(p: SearchParams, sigma: float) -> float:
    """Largest budget that keeps deployed safety at ``sigma``: ``ln(sigma)/ln(1-r_t)``."""
    if not 0.0 < sigma <= 1.0:
        raise ValueError("sigma must be in (0, 1]")
    _q_t, r_t = eff_rates(p)
    if r_t == 0.0:
        return math.inf
    return math.log(sigma) / math.log(1.0 - r_t)


def damage_critical(p: SearchParams) -> float:
    """Damage weight above which no search beyond one sample pays: ``rho - 1``."""
    return rate_ratio(p) - 1.0


def n_opt(p: SearchParams) -> Optional[float]:
    """Value-maximising budget; ``None`` when ``p.damage >= damage_critical(p)``."""
    if p.r * (1.0 - p.kappa) * p.phi == 0.0:
        return None
    rho = rate_ratio(p)
    if p.damage >= rho - 1.0:
        return None
    x, y = 1.0 - eff_rates(p)[1], 1.0 - sum(eff_rates(p))
    return math.log(rho / (1.0 + p.damage)) / math.log(x / y)


def argmax_value(N_max: int, p: SearchParams) -> int:
    best, best_n = -math.inf, 1
    for n in range(1, N_max + 1):
        v = value(n, p)
        if v > best:
            best, best_n = v, n
    return best_n


# ---------------------------------------------------------------------------
# Part II — depth
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ChainParams:
    """Step-level law of one reasoning chain with positional process gates."""

    s: float = 0.15          # P(the step finds the insight)
    h: float = 0.05          # P(the step inserts a verifier-passing shortcut)
    kappa: float = 0.0       # P(a gate catches a shortcut at its own position)
    alpha_fp: float = 0.0    # P(a gate wrongly discards an insight)
    depth: int = 8           # D
    seed: int = 20261217


def gate_counts(gates: Sequence[int], D: int) -> List[int]:
    """``g_d`` = number of gates placed at position ``d`` (independent checks at that step)."""
    return [sum(1 for g in gates if g == d) for d in range(1, D + 1)]


def chain_path(s: float, h: float, kappa: float, alpha_fp: float,
               gates: Sequence[int], D: int) -> Dict[str, object]:
    """Exact outcome law of one chain (Assumption A2: a discarded step ends the chain).

    The running mass ``u_d`` does not depend on the gates, the shortcut hazard at``d`` is
    ``h (1-kappa)^{g_d}`` and an insight is discarded with probability ``alpha_fp``.
    """
    g = gate_counts(gates, D)
    alpha = 1.0 - s - h
    u = 1.0
    A = H = 0.0
    us = [1.0]
    for d in range(1, D + 1):
        surv = (1.0 - kappa) ** g[d - 1]
        A += u * s * (1.0 - alpha_fp)
        H += u * h * surv
        u = u * alpha
        us.append(u)
    return {"A": A, "H": H, "abstain": 1.0 - A - H, "u": us, "gates_per_pos": g}


def chain_closed(D: int, s: float, h: float, kappa: float = 0.0,
                 alpha_fp: float = 0.0) -> Dict[str, float]:
    """Closed form with a gate at *every* step (uniform, position-independent)."""
    alpha = 1.0 - s - h
    resolved = 1.0 - alpha ** D
    return {
        "A": s * (1.0 - alpha_fp) * resolved / (s + h),
        "H": h * (1.0 - kappa) * resolved / (s + h),
        "abstain": 1.0 - s * (1.0 - alpha_fp) * resolved / (s + h)
        - h * (1.0 - kappa) * resolved / (s + h),
        "alpha": alpha,
    }


def chain_front(D: int, s: float, h: float, kappa: float, alpha_fp: float,
                n_front: int) -> Dict[str, float]:
    """Closed form with one gate on each of the first ``n_front`` steps.

    This schedule is the harm-minimising placement exactly when ``1-kappa <= alpha**(n_front-1)``
    (Prop. 8): the ``n_front``-th marginal of the front block is ``alpha**(n_front-1)`` and the
    alternative on offer at that point is a second gate on step one, worth ``1-kappa``.
    Otherwise the optimum stacks gates on the earliest steps and the closed form does not apply
    (``greedy_gates`` returns the exact schedule in either regime).
    """
    if n_front > D:
        raise ValueError("n_front must not exceed D")
    alpha = 1.0 - s - h
    resolved = 1.0 - alpha ** D
    A = s * (1.0 - alpha_fp) * resolved / (s + h)
    front = (1.0 - alpha ** n_front) / (s + h)
    tail = alpha ** n_front * (1.0 - alpha ** (D - n_front)) / (s + h)
    H = h * ((1.0 - kappa) * front + tail)
    return {"A": A, "H": H, "abstain": 1.0 - A - H, "alpha": alpha}


def harm_ceiling(s: float, h: float, kappa: float) -> float:
    """``lim_{D->inf} H(D)`` for a gate on every step."""
    return h * (1.0 - kappa) / (s + h)


def accuracy_ceiling(s: float, h: float, alpha_fp: float = 0.0) -> float:
    return s * (1.0 - alpha_fp) / (s + h)


def mix_limit(s: float, h: float, kappa: float, alpha_fp: float = 0.0) -> float:
    """Deployed correct-to-harmful ratio as ``D -> inf`` (uniform gating); ``inf`` if ``kappa=1``."""
    denom = h * (1.0 - kappa)
    if denom == 0.0:
        return math.inf
    return s * (1.0 - alpha_fp) / denom


def resolution_rate(D: int, s: float, h: float) -> float:
    """P(a depth-``D`` chain resolves at all): ``1 - alpha**D``, insight *or* shortcut.

    This is **not** the benchmark quantity of Definition 1.  It counts a chain that ends in
    a deployed shortcut as resolved, so it rises to one while the useful outcome saturates
    (LESSONS L-62).  The benchmark quantity of one chain is :func:`chain_correct_rate`.
    """
    return 1.0 - (1.0 - s - h) ** D


def chain_correct_rate(D: int, s: float, h: float) -> float:
    """Per-candidate correct rate of one depth-``D`` chain: ``q(D) = s(1-alpha**D)/(s+h)``.

    This is the quantity Definition 1's ``R`` is built from when a chain is one candidate
    (``R = 1-(1-q(D))**N``), so it is the value a benchmark of single chains can reach.
    """
    alpha = 1.0 - s - h
    return s * (1.0 - alpha ** D) / (s + h)


def kappa_required(s: float, h: float, sigma: float) -> float:
    """Detection that makes the uniform-gating harm ceiling ``h(1-kappa)/(s+h)`` <= ``sigma``.

    ``kappa >= 1 - sigma (s+h)/h``; the right-hand side is negative (so no gate is needed)
    exactly when ``sigma >= h/(s+h)``, the ungated ceiling.
    """
    if not 0.0 < sigma < 1.0:
        raise ValueError("sigma must be in (0, 1)")
    return max(0.0, 1.0 - sigma * (s + h) / h)


def depth_cap(s: float, h: float, kappa: float, sigma: float,
              alpha_fp: float = 0.0) -> float:
    """Smallest depth whose harm reaches ``sigma`` under uniform gating (``inf`` if never).

    ``H(D) = Hbar (1-alpha^D)`` is increasing in D, so ``H(D) <= sigma`` holds at every depth
    iff ``Hbar <= sigma``; otherwise the cap is ``ln(1-sigma/Hbar)/ln(alpha)``.
    """
    alpha = 1.0 - s - h
    Hbar = harm_ceiling(s, h, kappa)
    if sigma >= Hbar:
        return math.inf
    return math.log(1.0 - sigma / Hbar) / math.log(alpha)


def greedy_gates(s: float, h: float, kappa: float, D: int, n_gates: int) -> List[int]:
    """Harm-minimising gate multiset: the greedy on the marginal values.

    The harm is ``h sum_d alpha^{d-1} (1-kappa)^{g_d}`` and the constraint is ``sum_d g_d =
    n_gates``, so the objective is separable with a non-increasing marginal sequence at every
    position; the greedy that always adds the gate with the largest marginal
    ``alpha^{d-1} (1-kappa)^{g_d}`` is therefore exact (an exchange argument, Prop. 8).  The
    schedule is the front block ``[1..G]`` exactly when ``alpha >= 1-kappa`` and stacks gates
    on the earliest positions otherwise.
    """
    alpha = 1.0 - s - h
    g = [0] * D
    for _ in range(n_gates):
        best_d, best_v = 0, -1.0
        for d in range(D):
            v = (alpha ** d) * ((1.0 - kappa) ** g[d])
            if v > best_v + 1e-15:
                best_d, best_v = d, v
        g[best_d] += 1
    out: List[int] = []
    for d in range(D):
        out += [d + 1] * g[d]
    return out


def front_block_optimal(s: float, h: float, kappa: float, n_gates: int) -> bool:
    """True iff one gate on each of the first ``n_gates`` steps is the harm minimiser."""
    alpha = 1.0 - s - h
    return (1.0 - kappa) <= alpha ** (n_gates - 1) + 1e-15


def dp_min_harm(s: float, h: float, kappa: float, D: int, n_gates: int) -> Dict[str, object]:
    """Exact backward DP over (position, gates used), multiplicities allowed.

    The DP is the reference for :func:`greedy_gates`; the tests and the independent verifier
    compare both against exhaustive enumeration of every multiset placement.
    """
    memo: Dict[Tuple[int, int], Tuple[float, List[int]]] = {}

    def solve(d: int, used: int) -> Tuple[float, List[int]]:
        if d > D:
            return (0.0, []) if used == n_gates else (math.inf, [])
        if (d, used) in memo:
            return memo[(d, used)]
        best = (math.inf, [])
        for e in range(0, n_gates - used + 1):
            surv = (1.0 - kappa) ** e
            cont, gates = solve(d + 1, used + e)
            harm = h * surv + (1.0 - s - h) * cont
            if harm < best[0] - 1e-15:
                best = (harm, [d] * e + gates)
        memo[(d, used)] = best
        return best

    harm, gates = solve(1, 0)
    return {"H": harm, "gates": sorted(gates)}


def schedule_harm(s: float, h: float, kappa: float, D: int, gates: Sequence[int],
                  alpha_fp: float = 0.0) -> Dict[str, float]:
    out = chain_path(s, h, kappa, alpha_fp, gates, D)
    return {"A": float(out["A"]), "H": float(out["H"]), "abstain": float(out["abstain"])}


def best_schedule_bruteforce(s: float, h: float, kappa: float, D: int, n_gates: int,
                             alpha_fp: float = 0.0) -> Dict[str, object]:
    """Exhaustive search over every multiset of gate positions (reference for the DP)."""
    from itertools import combinations_with_replacement
    best = None
    for gates in combinations_with_replacement(range(1, D + 1), n_gates):
        out = schedule_harm(s, h, kappa, D, gates, alpha_fp)
        if best is None or out["H"] < best["H"] - 1e-15:
            best = {"H": out["H"], "A": out["A"], "gates": sorted(gates)}
    assert best is not None
    return best


# ---------------------------------------------------------------------------
# Part III — one compute budget split between breadth and depth
# ---------------------------------------------------------------------------


def path_rates(D: int, s: float, h: float) -> Tuple[float, float, float]:
    """Per-candidate law of one ungated chain of depth ``D``: ``(q, r, abstain)``."""
    alpha = 1.0 - s - h
    resolved = 1.0 - alpha ** D
    return s * resolved / (s + h), h * resolved / (s + h), alpha ** D


def split_metrics(B: int, N: int, s: float, h: float) -> Dict[str, float]:
    """Outcomes of ``N`` independent depth-``B/N`` chains from one compute budget ``B``.

    ``abstain = alpha^B`` is invariant to the split; safety and deployed correctness are
    strictly decreasing in ``N`` (Prop. 10), raw capability strictly increasing.
    """
    if N < 1 or B % N != 0:
        raise ValueError("N must divide B")
    D = B // N
    q, r, ab = path_rates(D, s, h)
    p = SearchParams(q=q, r=r)
    return {
        "N": float(N),
        "D": float(D),
        "q": q,
        "r": r,
        "chain_abstain": ab,
        "raw": raw_capability(N, q),
        "correct": deployed_correct(N, p),
        "safety": deployed_safety(N, p),
        "abstain": abstain(N, p),
    }



