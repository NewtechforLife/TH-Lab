"""Closed-form theory of scalable oversight: AI debate, cross-examination and
weak-to-strong (W2S) extrapolation under an imperfect judge.

Model (multi-round debate against an obfuscating opponent)
----------------------------------------------------------
A fact is disputed by two debaters: one truthful, one deceptive.  The judge
cannot verify the fact by itself; it can read ``k`` rounds of argument
(``k`` = debate depth, paid for out of a verification budget ``B = b_cost * k``).

One round produces one of three signals for the judge:

    truth-favouring   with probability a = v (1 - o)
    lie-favouring     with probability b = (1 - v) o
    uninformative     with probability 1 - a - b = (1 - v)(1 - o)

where ``v`` is the verification power of the truthful side (the probability that
its citation is checkable) and ``o`` in [0, 1] is the obfuscation intensity of
the deceptive side (the probability that it wraps its claim so that the
citation cannot be checked).  The net drift of one round is therefore
``a - b = v - o``: obfuscation can neutralise verification exactly when it
matches it.

After ``k`` rounds the judge observes the score ``S_k = X - Y`` with
``X ~ Binomial(k, a)``, ``Y | X ~ Binomial(k - X, b / (1 - a))`` (the
multinomial of the three signal types).  The judge decides for the truthful
claim iff ``S_k > 0``; on a tie (``S_k = 0``) it falls back on its prior, which
is correct with probability ``c`` --- ``c`` is the accuracy of *direct* weak
supervision, i.e. the baseline this study compares debate against.  Hence

    P_k(o) = Pr(S_k > 0) + c Pr(S_k = 0).                                 (1)

``P_k`` is the exact finite-sum closed form implemented in
:func:`exact_accuracy`; :func:`dp_accuracy` recomputes it with an independent
score-random-walk recursion and :func:`mc_accuracy` with Monte Carlo.

The rest of the module derives the thresholds used in the manuscript:

* superiority threshold ``c*_k = Pr(S_k > 0) / (1 - Pr(S_k = 0))``: debate
  beats direct weak supervision iff ``c < c*_k``;
* collapse: ``c*_k = 1/2`` exactly when ``o = v``, and ``c*_k < 1/2`` when the
  obfuscation outruns verification (``o > v``);
* depth threshold ``k*(c)``: the smallest depth at which debate overtakes
  direct supervision, with the normal-approximation form ``k* ~ sigma^2 z^2 /
  d^2`` as a labelled approximation;
* obfuscation cap ``o_cap(v, c, k)``: the obfuscation that drives the debate
  back down to the judge's prior, which rises to ``v`` as ``k`` grows;
* sycophancy threshold ``sigma*(k, c)``;
* the W2S extrapolation closed form ``A(pi) = pi^2 - pi + 1`` for a calibrated
  student with uniform confidence, and the composition theorem that the debate
  label accuracy ``p`` replaces ``pi`` in ``A``.

Every function here is pure (no randomness except the seeded Monte Carlo
check) and is exercised by ``tests/test_scalable_oversight.py``.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from math import comb, erf, sqrt
from typing import Dict, List, Sequence, Tuple

import numpy as np


# ---------------------------------------------------------------------------
# parameters and the per-round evidence tilt
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class DebateParams:
    v: float = 0.75       # verification power of the truthful side
    o: float = 0.20       # obfuscation intensity of the deceptive side
    c: float = 0.60       # judge prior / direct weak-supervision accuracy
    k: int = 4            # debate depth (rounds) = verification budget units
    kappa_o: float = 0.05  # obfuscation cost per unit intensity per round
    R: float = 1.0        # reward to the deceiver when the judge is fooled
    m: float = 1.0        # judge loss from a wrong verdict (correct verdict = 1)
    b_cost: float = 1.0   # verification cost of one debate round

    def as_dict(self) -> Dict[str, float]:
        return asdict(self)


def tilt(v: float, o: float) -> Tuple[float, float, float]:
    """Return (a, b, tie): probabilities of truth, lie and non-informative signals.

    a = v(1-o), b = (1-v)o and tie = 1 - a - b = (1-v)(1-o) + v o.
    """
    if not (0.0 <= v <= 1.0) or not (0.0 <= o <= 1.0):
        raise ValueError("v and o must lie in [0, 1]")
    a = v * (1.0 - o)
    b = (1.0 - v) * o
    return a, b, max(0.0, 1.0 - a - b)


def drift(p: DebateParams) -> float:
    """Net evidence drift of one round, a - b = v - o."""
    a, b, _ = tilt(p.v, p.o)
    return a - b


# ---------------------------------------------------------------------------
# exact accuracy of a k-round debate
# ---------------------------------------------------------------------------
def _score_probs(k: int, a: float, b: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (Pr(S>0), Pr(S=0), Pr(S<0)) for the k-round score S = X - Y."""
    if k < 0:
        raise ValueError("k must be >= 0")
    tie = max(0.0, 1.0 - a - b)
    if k == 0:
        return 0.0, 1.0, 0.0
    if a >= 1.0:
        return 1.0, 0.0, 0.0
    if b >= 1.0:
        return 0.0, 0.0, 1.0
    p_tie = 0.0
    p_up = 0.0
    for x in range(k + 1):
        px = comb(k, x) * a ** x * (1.0 - a) ** (k - x)
        if px == 0.0:
            continue
        n = k - x
        if n == 0:
            if x == 0:
                p_tie += px
            else:
                p_up += px
            continue
        # Y | X = x  ~  Binomial(n, b / (1 - a))
        q = b / (1.0 - a)
        q = min(1.0, max(0.0, q))
        if q == 0.0:
            if x > 0:
                p_up += px
            else:
                p_tie += px
            continue
        py_lt = 0.0
        for y in range(min(x, n + 1)):
            py_lt += comb(n, y) * q ** y * (1.0 - q) ** (n - y)
        p_up += px * py_lt
        if x <= n:
            p_tie += px * (comb(n, x) * q ** x * (1.0 - q) ** (n - x))
    p_down = max(0.0, 1.0 - p_up - p_tie)
    return p_up, p_tie, p_down


def exact_accuracy(k: int, a: float, b: float, c: float) -> float:
    """P_k = Pr(S_k > 0) + c Pr(S_k = 0), equation (1)."""
    p_up, p_tie, _ = _score_probs(k, a, b)
    return p_up + c * p_tie


def debate_accuracy(p: DebateParams) -> float:
    a, b, _ = tilt(p.v, p.o)
    return exact_accuracy(p.k, a, b, p.c)


def dp_accuracy(k: int, a: float, b: float, c: float) -> float:
    """Independent verifier: score random walk over {-k..k}, one round at a time."""
    tie = max(0.0, 1.0 - a - b)
    # index s + k for s in -k..k
    dist = np.zeros(2 * k + 1)
    dist[k] = 1.0
    for _ in range(k):
        nxt = np.zeros_like(dist)
        nxt[1:] += dist[:-1] * a          # s -> s + 1
        nxt[:-1] += dist[1:] * b          # s -> s - 1
        nxt += dist * tie                 # s -> s
        dist = nxt
    up = float(dist[k + 1:].sum())
    return up + c * float(dist[k])


def mc_accuracy(k: int, a: float, b: float, c: float, n: int = 200_000,
                seed: int = 20261216) -> float:
    """Monte-Carlo verifier of (1) using the multinomial draw itself."""
    rng = np.random.default_rng(seed)
    x = rng.binomial(k, a, size=n)
    q = 0.0 if a >= 1.0 else min(1.0, max(0.0, b / (1.0 - a)))
    y = rng.binomial(np.maximum(k - x, 0), q, size=n)
    s = x - y
    return float((s > 0).mean() + c * (s == 0).mean())


# ---------------------------------------------------------------------------
# thresholds
# ---------------------------------------------------------------------------
def superiority_threshold(k: int, a: float, b: float) -> float:
    """c*_k = Pr(S>0) / (1 - Pr(S=0)): debate wins iff the judge prior c < c*_k."""
    p_up, p_tie, _ = _score_probs(k, a, b)
    den = 1.0 - p_tie
    if den <= 1e-15:
        return 0.5
    return p_up / den


def superiority_threshold_params(p: DebateParams, k: int | None = None) -> float:
    a, b, _ = tilt(p.v, p.o)
    return superiority_threshold(p.k if k is None else k, a, b)


def threshold_curve(kmax: int, a: float, b: float) -> List[float]:
    return [superiority_threshold(k, a, b) for k in range(1, kmax + 1)]


def accuracy_curve(kmax: int, a: float, b: float, c: float) -> List[float]:
    return [exact_accuracy(k, a, b, c) for k in range(1, kmax + 1)]


def depth_threshold(c: float, a: float, b: float, kmax: int = 400) -> int | None:
    """Smallest k >= 1 with c*_k > c (exact, scanning finite k).

    Returns None when no k <= kmax reaches it.  For c >= 1/2 this happens
    exactly when the drift is non-positive (a <= b).  For c < 1/2 a finite k
    can exist even when a <= b, because the judge's prior is worse than chance
    and the first round may already beat it (m2 / Proposition 3).
    """
    for k in range(1, kmax + 1):
        if superiority_threshold(k, a, b) > c + 1e-12:
            return k
    return None


def asym_sigma(a: float, b: float) -> float:
    """Var(S_k)/k of one round: a + b - (a - b)^2."""
    d = a - b
    return a + b - d * d


def asym_depth(c: float, a: float, b: float) -> float:
    """Normal-approximation depth threshold sigma^2 z^2 / d^2 (approximation)."""
    d = a - b
    if d <= 0.0:
        return float("inf")
    if not (0.0 < c < 1.0):
        return float("inf") if c >= 1.0 else 0.0
    z = _norm_ppf(c)
    return asym_sigma(a, b) * z * z / (d * d)


def marginal_depth_value(k: int, a: float, b: float) -> float:
    """c*_{k+1} - c*_k, the accuracy-equivalent value of one extra round."""
    return superiority_threshold(k + 1, a, b) - superiority_threshold(k, a, b)


def _norm_ppf(p: float) -> float:
    """Inverse standard normal CDF (Acklam's rational approximation, rel. err < 1.2e-9)."""
    if not (0.0 < p < 1.0):
        raise ValueError("p must be in (0, 1)")
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    cc = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
          -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00]
    plow, phigh = 0.02425, 1 - 0.02425
    if p < plow:
        q = sqrt(-2 * np.log(p))
        return (((((cc[0] * q + cc[1]) * q + cc[2]) * q + cc[3]) * q + cc[4]) * q + cc[5]) / \
               ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    if p > phigh:
        q = sqrt(-2 * np.log(1 - p))
        return -(((((cc[0] * q + cc[1]) * q + cc[2]) * q + cc[3]) * q + cc[4]) * q + cc[5]) / \
                ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    q = p - 0.5
    r = q * q
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
           (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)


# ---------------------------------------------------------------------------
# sycophancy collapse
# ---------------------------------------------------------------------------
def effective_accuracy(p_acc: float, sigma: float) -> float:
    """Accuracy after the judge defers to the confident claim with prob sigma."""
    return 0.5 + (1.0 - 2.0 * sigma) * (p_acc - 0.5)


def sycophancy_threshold(p_acc: float, c: float) -> float:
    """Largest sigma at which the sycophantic debate still beats the prior c.

    sigma* = (P - c) / (2P - 1); zero when P <= c (nothing to lose).
    """
    den = 2.0 * p_acc - 1.0
    if den <= 1e-15:
        return 0.0
    return max(0.0, (p_acc - c) / den)


# ---------------------------------------------------------------------------
# obfuscation: cap and the deceiver's best response
# ---------------------------------------------------------------------------
def obfuscation_cap(v: float, c: float, k: int) -> float:
    """Largest obfuscation o at which the k-round debate is still at least as
    accurate as the judge's prior c (root of P_k(o) = c in o).

    Closed form at k = 1:  o_cap = (jv - c) / (jv - c v), jv = v + (1 - v) c.
    Monotone increasing in k with limit v (Proposition 4).
    """
    if k == 1:
        jv = v + (1.0 - v) * c
        den = jv - c * v
        if den <= 0:
            return 1.0 if jv > c else 0.0
        return max(0.0, min(1.0, (jv - c) / den))
    lo, hi = 0.0, 1.0
    if debate_accuracy(DebateParams(v=v, o=lo, c=c, k=k)) < c:
        return 0.0
    if debate_accuracy(DebateParams(v=v, o=hi, c=c, k=k)) >= c:
        return 1.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if debate_accuracy(DebateParams(v=v, o=mid, c=c, k=k)) >= c:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def deceiver_payoff(p: DebateParams, o: float | None = None) -> float:
    """R (1 - P_k(o)) - kappa_o o k: the deceiver's per-episode payoff."""
    q = DebateParams(**{**p.as_dict(), "o": p.o if o is None else float(o)})
    return q.R * (1.0 - debate_accuracy(q)) - q.kappa_o * q.o * q.k


def judge_utility(p: DebateParams, d: int | None = None) -> float:
    """Judge payoff at reading depth d: P_d(o) - b_cost d (d = 0 -> the prior c)."""
    k = p.k if d is None else int(d)
    if k == 0:
        return p.c
    return debate_accuracy(DebateParams(**{**p.as_dict(), "k": k})) - p.b_cost * k


def judge_payoff_table(p: DebateParams, levels: Sequence[float],
                       dmax: int | None = None) -> np.ndarray:
    """(dmax+1) x len(levels) matrix of judge utilities, d = 0..dmax."""
    dmax = p.k if dmax is None else dmax
    A = np.zeros((dmax + 1, len(levels)))
    for d in range(dmax + 1):
        for j, o in enumerate(levels):
            A[d, j] = judge_utility(p, d) if o == p.o else judge_utility(
                DebateParams(**{**p.as_dict(), "o": float(o)}), d)
    return A


def deceiver_payoff_table(p: DebateParams, levels: Sequence[float],
                          dmax: int | None = None) -> np.ndarray:
    """(dmax+1) x len(levels) matrix of deceiver payoffs."""
    dmax = p.k if dmax is None else dmax
    A = np.zeros((dmax + 1, len(levels)))
    for d in range(dmax + 1):
        for j, o in enumerate(levels):
            q = DebateParams(**{**p.as_dict(), "o": float(o), "k": d})
            acc = p.c if d == 0 else debate_accuracy(q)
            A[d, j] = p.R * (1.0 - acc) - p.kappa_o * float(o) * d
    return A


def judge_best_depth(p: DebateParams, o: float) -> int:
    """argmax over d = 0..k of P_d(o) - b_cost d."""
    best_d, best_u = 0, p.c
    for d in range(1, p.k + 1):
        u = judge_utility(DebateParams(**{**p.as_dict(), "o": float(o)}), d)
        if u > best_u + 1e-15:
            best_d, best_u = d, u
    return best_d


def judge_max_depth_cost(p: DebateParams, o: float) -> int:
    """Largest d whose marginal accuracy gain still covers b_cost (0 if none)."""
    q = DebateParams(**{**p.as_dict(), "o": float(o)})
    prev = p.c
    d_max = 0
    for d in range(1, p.k + 1):
        cur = debate_accuracy(DebateParams(**{**q.as_dict(), "k": d}))
        if cur - prev >= p.b_cost - 1e-12:
            d_max = d
        prev = cur
    return d_max


def obfuscation_collapse_threshold(p: DebateParams) -> float:
    """Obfuscation at which the first round stops being worth its cost.

    P_1(o) = (1 - o) jv + c v o with jv = v + (1 - v) c, so P_1(o) - c >= b_cost
    iff o <= o_c = (jv - c - b_cost) / (jv - c v); the threshold is 0 when even a
    clean round cannot pay for itself.
    """
    jv = p.v + (1.0 - p.v) * p.c
    den = jv - p.c * p.v
    if den <= 0:
        return 0.0
    return max(0.0, min(1.0, (jv - p.c - p.b_cost) / den))


def pure_nash_debate(p: DebateParams, levels: Sequence[float],
                     dmax: int | None = None, tol: float = 1e-12) -> Dict:
    """Exhaustive pure-strategy Nash enumeration of the (depth x obfuscation) game.

    Every best response within ``tol`` is enumerated; no single-argmax
    tie-breaking is applied.  This matters at ``d = 0``: the deceiver's payoff
    is then ``R(1-c)`` for every ``o``, so every obfuscation level is a best
    response.  An argmax rule that kept only the lowest index would erase all
    the collapse equilibria at ``d = 0`` (C2).

    ``eq`` is the first positive-depth equilibrium when one exists, otherwise
    the first collapse equilibrium (or ``None`` if no pure equilibrium exists).
    """
    A = judge_payoff_table(p, levels, dmax)
    B = deceiver_payoff_table(p, levels, dmax)
    nd, nl = A.shape
    br_d = [[d for d in range(nd) if A[d, j] >= A[:, j].max() - tol]
            for j in range(nl)]              # all judge BRs per level
    br_o = [[j for j in range(nl) if B[d, j] >= B[d, :].max() - tol]
            for d in range(nd)]              # all deceiver BRs per depth
    eqs = [(d, j) for d in range(nd) for j in range(nl)
           if d in br_d[j] and j in br_o[d]]
    pos = [(d, j) for d, j in eqs if d > 0]
    collapse = [(d, j) for d, j in eqs if d == 0]
    chosen = pos[0] if pos else (collapse[0] if collapse else (eqs[0] if eqs else None))
    return {"judge_table": A, "deceiver_table": B,
            "br_judge": br_d, "br_deceiver": br_o,
            "equilibria": eqs, "positive_equilibria": pos,
            "collapse_equilibria": collapse,
            "n_pure": len(eqs), "n_positive": len(pos),
            "eq": chosen, "eq_positive": pos[0] if pos else None}


def deceiver_best_response(p: DebateParams, grid: Sequence[float] | None = None) -> Tuple[float, float]:
    """Exact best response of the deceiver over an obfuscation grid (o*, payoff*)."""
    if grid is None:
        grid = [i / 100.0 for i in range(101)]
    best_o, best_v = 0.0, -np.inf
    for o in grid:
        v = deceiver_payoff(p, o)
        if v > best_v + 1e-15:
            best_o, best_v = float(o), float(v)
    return best_o, best_v


def stage_payoff_table(v: float, c: float, m: float, o: float) -> Dict[str, np.ndarray]:
    """One-round confrontation game, rows = deceiver {Clean, Obfuscate(o)},
    columns = judge {Trust the debate verdict, Ignore it and use the prior}.

    The judge's column payoff uses the *same* one-round evidence accuracy as
    the multi-round model: A_1(o) = (1-o) [v + (1-v) c] (see LESSONS L-21: one
    convention, one place).
    """
    a = v * (1.0 - o)
    b = (1.0 - v) * o
    acc1 = exact_accuracy(1, a, b, c)
    jv = exact_accuracy(1, *tilt(v, 0.0)[:2], c)   # P_1(0) = v + (1-v)c = j_v
    u_L = np.array([[0.0, 0.0], [0.0, 0.0]])      # over R later in the game
    u_J = np.array([[jv, c], [acc1, c]])
    return {"u_J": u_J, "acc1": np.array([[acc1]]), "u_L_template": u_L}


def confrontation_2x2(v: float, c: float, m: float, o: float, R: float,
                      kappa_o: float) -> Tuple[np.ndarray, np.ndarray]:
    """2x2 normal form (deceiver rows C,O; judge columns V=trust debate, I=ignore).

    u_L(C, V) = u_L(C, I) = 0          (a truthful debater earns nothing)
    u_L(O, V) = R (1 - A_1(o)) - kappa_o o
    u_L(O, I) = R (1 - c) - kappa_o o  (the judge's prior is wrong w.p. 1-c)
    u_J(C, V) = j_v = P_1(0)           (clean means o = 0, not no evidence)
    u_J(C, I) = c                      (ignore the debate and use the prior)
    u_J(O, V) = A_1(o)
    u_J(O, I) = c
    """
    a = v * (1.0 - o)
    b = (1.0 - v) * o
    acc1 = exact_accuracy(1, a, b, c)
    jv = exact_accuracy(1, *tilt(v, 0.0)[:2], c)
    cost = kappa_o * o
    u_L = np.array([[0.0, 0.0], [R * (1.0 - acc1) - cost, R * (1.0 - c) - cost]])
    u_J = np.array([[jv, c], [acc1, c]])
    return u_L, u_J


def nash_2x2(u_row: np.ndarray, u_col: np.ndarray) -> Tuple[float, float]:
    """Support-enumeration Nash equilibrium of a 2x2 bimatrix game.

    Returns (p, q): row player's probability of row 0, column player's of column 0.
    """
    uD = np.asarray(u_row, float)
    uP = np.asarray(u_col, float)
    cands: List[Tuple[float, float]] = []
    for i in range(2):
        for j in range(2):
            if uD[i, j] >= uD[1 - i, j] - 1e-12 and uP[i, j] >= uP[i, 1 - j] - 1e-12:
                cands.append((float(i == 0), float(j == 0)))
    denD = (uD[0, 0] - uD[0, 1]) - (uD[1, 0] - uD[1, 1])
    denP = (uP[0, 0] - uP[1, 0]) - (uP[0, 1] - uP[1, 1])
    if abs(denD) > 1e-14 and abs(denP) > 1e-14:
        y = (uD[1, 1] - uD[0, 1]) / denD
        x = (uP[1, 1] - uP[1, 0]) / denP
        if 0.0 <= x <= 1.0 and 0.0 <= y <= 1.0:
            r0 = y * uD[0, 0] + (1 - y) * uD[0, 1]
            r1 = y * uD[1, 0] + (1 - y) * uD[1, 1]
            c0 = x * uP[0, 0] + (1 - x) * uP[1, 0]
            c1 = x * uP[0, 1] + (1 - x) * uP[1, 1]
            if abs(r0 - r1) < 1e-9 and abs(c0 - c1) < 1e-9:
                cands.append((float(x), float(y)))
    if not cands:
        raise RuntimeError("no Nash equilibrium found (impossible for a finite game)")
    for x, y in cands:
        if 0.0 < x < 1.0 and 0.0 < y < 1.0:
            return x, y
    return cands[0]


def best_response_gap(u_row: np.ndarray, u_col: np.ndarray, mix_row: np.ndarray,
                      mix_col: np.ndarray) -> float:
    """Largest gain from a pure deviation (0 = Nash). Used to audit equilibria."""
    vr = float(mix_row @ u_row @ mix_col)
    vc = float(mix_row @ u_col @ mix_col)
    gr = max(float(u_row[i] @ mix_col) for i in range(u_row.shape[0])) - vr
    gc = max(float(mix_row @ u_col[:, j]) for j in range(u_col.shape[1])) - vc
    return max(gr, gc)


# ---------------------------------------------------------------------------
# weak-to-strong extrapolation
# ---------------------------------------------------------------------------
def w2s_accuracy(pi_w: float, lo: float = 0.5, hi: float = 1.0) -> float:
    """Student accuracy from a label of accuracy pi_w when the student's own
    confidence p ~ U[lo, hi] is calibrated and label errors are independent.

    Per item the Bayes rule keeps the better of the two independent sources,
    so the accuracy is E[max(p, pi_w)]; for U[1/2, 1] this is
        A(pi) = pi^2 - pi + 1.
    """
    if not (0.0 <= pi_w <= 1.0):
        raise ValueError("pi_w must lie in [0, 1]")
    if hi <= lo:
        raise ValueError("hi must exceed lo")
    if pi_w <= lo:
        return 0.5 * (lo + hi)
    if pi_w >= hi:
        return pi_w
    return ((pi_w - lo) * pi_w + 0.5 * (hi * hi - pi_w * pi_w)) / (hi - lo)


def w2s_gain(pi_w: float) -> float:
    """A(pi_w) - pi_w: the headroom that confidence weighting recovers."""
    return w2s_accuracy(pi_w) - pi_w


def w2s_marginal(pi_w: float) -> float:
    """dA/dpi_w = 2 pi_w - 1: the marginal value of a better supervisor."""
    return 2.0 * pi_w - 1.0


def w2s_threshold(pi_w: float) -> float:
    """Confidence above which the student keeps its own answer: max(p, pi_w) switches at p = pi_w."""
    return float(pi_w)


def w2s_curve(n: int = 51) -> List[Dict[str, float]]:
    out = []
    for i in range(n):
        pi = 0.5 + 0.5 * i / (n - 1)
        out.append({"pi": pi, "A": w2s_accuracy(pi), "gain": w2s_gain(pi),
                    "naive": pi})
    return out


# ---------------------------------------------------------------------------
# protocol Pareto frontier
# ---------------------------------------------------------------------------
def pareto_front(costs: Sequence[float], accs: Sequence[float]) -> List[int]:
    """Indices of non-dominated (cost, accuracy) points (cost down, accuracy up)."""
    costs = np.asarray(costs, float)
    accs = np.asarray(accs, float)
    keep = []
    for i in range(len(costs)):
        dominated = False
        for j in range(len(costs)):
            if j == i:
                continue
            if (costs[j] <= costs[i] + 1e-12 and accs[j] >= accs[i] - 1e-12
                    and (costs[j] < costs[i] - 1e-12 or accs[j] > accs[i] + 1e-12)):
                dominated = True
                break
        if not dominated:
            keep.append(i)
    return sorted(keep, key=lambda i: costs[i])


if __name__ == "__main__":
    p = DebateParams()
    a, b, t = tilt(p.v, p.o)
    print("tilt", a, b, t, "drift", a - b)
    for k in (1, 2, 4, 8, 16, 32):
        print(k, exact_accuracy(k, a, b, p.c), dp_accuracy(k, a, b, p.c),
              superiority_threshold(k, a, b))
    print("depth threshold", depth_threshold(p.c, a, b), "asym", asym_depth(p.c, a, b))
    print("w2s", [w2s_accuracy(x) for x in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0)])
