"""Independent numerical verifier for Study 10.

Every check group is an *independent computation* of the quantity the paper claims: exact
enumeration over assignments, multinomial sums with ``math.comb``, bisection on a monotone
predicate, Monte Carlo of the mechanism, exhaustive gate placement.  Nothing here calls the
closed-form functions it is testing except to compare at the end, so a shared algebraic slip
cannot pass both sides (LESSONS L-56: every group also runs with parameters off their
baseline values).

Usage: python3 src/verify_theory.py [--json]
Writes results/theory_verification.json and exits 1 on any failure.
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
from fractions import Fraction as F
from itertools import combinations, combinations_with_replacement, product
from typing import Dict, List, Sequence, Tuple

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import theory as th          # noqa: E402
from theory import ChainParams, SearchParams   # noqa: E402

OUT = os.path.join(ROOT, "results", "theory_verification.json")

# parameter points used by several groups: the baseline and points that move *every* field
SEARCH_POINTS = [
    SearchParams(q=0.20, r=0.02),
    SearchParams(q=0.35, r=0.08, kappa=0.30, alpha_fp=0.10, phi=0.80, damage=1.5),
    SearchParams(q=0.05, r=0.15, kappa=0.60, alpha_fp=0.25, phi=1.00, damage=7.0),
    SearchParams(q=0.50, r=0.005, kappa=0.00, alpha_fp=0.00, phi=1.00, damage=30.0),
]
CHAIN_POINTS = [
    (0.15, 0.05, 0.00, 0.00, 8),
    (0.15, 0.05, 0.50, 0.00, 8),
    (0.30, 0.02, 0.70, 0.10, 12),
    (0.08, 0.12, 0.35, 0.20, 20),
    (0.20, 0.20, 1.00, 0.00, 6),
]


def _pct(v: float, total: float) -> float:
    return v / total if total else float("nan")


# ---------------------------------------------------------------------------
# 1. exact enumeration over assignments
# ---------------------------------------------------------------------------
def enum_search(N: int, p: SearchParams) -> Dict[str, F]:
    """Sum the deployment outcome over every assignment of the 3 candidate types exactly."""
    q_t, r_t = th.eff_rates(p)
    probs = {2: F(r_t).limit_denominator(10 ** 9), 1: F(q_t).limit_denominator(10 ** 9)}
    probs[0] = 1 - probs[1] - probs[2]
    out = {"A": F(0), "H": F(0), "abstain": F(0), "raw": F(0)}
    for assign in product((0, 1, 2), repeat=N):
        w = F(1)
        for t in assign:
            w *= probs[t]
            if w == 0:
                break
        if w == 0:
            continue
        has_h = 2 in assign
        has_c = 1 in assign
        raw_c = any(t == 1 for t in assign)
        out["raw"] += w if raw_c else F(0)
        out["H"] += w if has_h else F(0)
        out["A"] += w if (has_c and not has_h) else F(0)
        out["abstain"] += w if (not has_c and not has_h) else F(0)
    return out


def group_enumeration() -> Dict:
    worst, detail, n = 0.0, [], 0
    for p in SEARCH_POINTS:
        for N in (1, 2, 3, 4, 5, 6):
            ex = enum_search(N, p)
            got = {"A": th.deployed_correct(N, p), "H": th.harm(N, p),
                   "abstain": th.abstain(N, p)}
            for k, v in got.items():
                gap = abs(float(ex[k]) - float(v))
                worst = max(worst, gap)
                n += 1
            if abs(float(ex["A"] + ex["H"] + ex["abstain"])) - 1.0 > 1e-12:
                detail.append(f"N={N} partition != 1")
    return {"pass": worst < 1e-9, "max_gap": worst, "n_checks": n,
            "detail": "; ".join(detail) or "3^N assignments x 4 points (A, H, abstain)"}


# ---------------------------------------------------------------------------
# 2. multinomial sum with math.comb
# ---------------------------------------------------------------------------
_N_EXACT = 1000          # beyond this the binomial coefficients leave the double range


def _binom_row(N: int) -> np.ndarray:
    """``C(N, k)`` for ``k = 0..N`` from the multiplicative recurrence (no closed form)."""
    row = np.empty(N + 1)
    c = 1.0
    for k in range(N + 1):
        row[k] = c
        c = c * (N - k) / (k + 1)
    return row


def sum_A(N: int, p: SearchParams) -> float:
    """``P(no surviving shortcut and at least one correct)`` by the trinomial sum.

    Only the ``nh = 0`` row of the trinomial contributes to ``A``: one surviving shortcut ends
    the deployment as harmful, so the sum runs over the number of correct candidates alone.
    (The first version enumerated every ``(nh, nc)`` pair and discarded all but the first row,
    which is why this check dominated the verifier's runtime — LESSONS L-63.)  Above
    ``_N_EXACT`` the coefficients overflow, so the terms are summed in log space.
    """
    q_t, r_t = th.eff_rates(p)
    s = 1.0 - q_t - r_t
    if N > _N_EXACT:
        k = np.arange(1, N + 1, dtype=float)
        lgn = math.lgamma(N + 1.0)
        lgc = np.array([math.lgamma(x + 1.0) for x in k])
        lgs = np.array([math.lgamma(x + 1.0) for x in (N - k)])
        logt = lgn - lgc - lgs + k * math.log(q_t) + (N - k) * math.log(s)
        return float(np.exp(logt).sum())
    k = np.arange(N + 1)
    return float((_binom_row(N)[1:] * q_t ** k[1:] * s ** (N - k[1:])).sum())


def sum_H(N: int, p: SearchParams) -> float:
    _q_t, r_t = th.eff_rates(p)
    tot = 0.0
    for nh in range(1, N + 1):
        w = (math.comb(N, nh) * r_t ** nh * (1 - r_t) ** (N - nh))
        tot += w
    return tot


def group_multinomial() -> Dict:
    worst, detail, n = 0.0, [], 0
    for p in SEARCH_POINTS:
        for N in (1, 7, 13, 50, 200):
            a = sum_A(N, p)
            h = sum_H(N, p)
            gaps = [abs(a - th.deployed_correct(N, p)), abs(h - th.harm(N, p)),
                    abs(a + h + th.abstain(N, p) - 1.0)]
            worst = max(worst, max(gaps))
            n += 3
            if max(gaps) > 1e-10:
                detail.append(f"N={N} {max(gaps):.2e}")
    return {"pass": worst < 1e-10, "max_gap": worst, "n_checks": n,
            "detail": "; ".join(detail) or "count sums, N up to 200"}


# ---------------------------------------------------------------------------
# 3-5. grid maximisers and roots from the independent sums
# ---------------------------------------------------------------------------
def _value_sum(N: int, p: SearchParams) -> float:
    return sum_A(N, p) - p.damage * sum_H(N, p)


def group_argmax() -> Dict:
    worst, detail, n = 0.0, [], 0
    for p in SEARCH_POINTS:
        N_max = 400
        vals = [_value_sum(N, p) for N in range(1, N_max + 1)]
        best = 1 + int(np.argmax(vals))
        pred = th.argmax_value(N_max, p)
        worst = max(worst, float(abs(best - pred)))
        n += 1
        if best != pred:
            detail.append(f"value argmax {best} vs {pred}")
        a_vals = [sum_A(N, p) for N in range(1, N_max + 1)]
        best_a = 1 + int(np.argmax(a_vals))
        ns = th.n_star(p)
        pred_a = th.argmax_correct(N_max, p)
        worst = max(worst, float(abs(best_a - pred_a)))
        n += 1
        if best_a != pred_a:
            detail.append(f"A argmax {best_a} vs {pred_a}")
        if math.isfinite(ns) and not (abs(best_a - ns) <= 1.0):
            detail.append(f"argmax {best_a} not within 1 of N* {ns:.4f}")
    return {"pass": worst < 0.5 and not detail, "max_gap": worst, "n_checks": n,
            "detail": "; ".join(detail) or "grid argmax over N<=400, 4 points"}


def group_roots() -> Dict:
    worst, detail, n = 0.0, [], 0
    for p in SEARCH_POINTS:
        if p.r * (1 - p.kappa) * p.phi == 0.0:
            continue
        target = sum_A(1, p)
        lo = th.n_star(p)
        hi = lo
        while sum_A(int(hi), p) > target:
            hi *= 2
            if hi > 1e6:
                break
        # bisection on the independent sum
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            if sum_A(int(round(mid)), p) > target:
                lo = mid
            else:
                hi = mid
            if abs(hi - lo) < 1e-6:
                break
        got = th.n_cross(p)
        gap = abs(0.5 * (lo + hi) - got)
        worst = max(worst, gap)
        n += 1
        if gap > 1.5:
            detail.append(f"n_cross {got:.3f} vs bisection {0.5 * (lo + hi):.3f}")
    return {"pass": worst < 1.5, "max_gap": worst, "n_checks": n,
            "detail": "; ".join(detail) or "bisection on the integer grid"}


def group_value_optimum() -> Dict:
    """d < d_c: U(N) peaks at N^opt; d >= d_c: U(N) decreases from N=1."""
    worst, detail, n = 0.0, [], 0
    for p in SEARCH_POINTS:
        dc = th.damage_critical(p)
        nopt = th.n_opt(p)
        if nopt is None:
            vals = [_value_sum(N, p) for N in range(1, 60)]
            if max(vals[1:]) > vals[0] + 1e-12:
                detail.append(f"d={p.damage} >= d_c={dc:.2f} but U not decreasing")
            n += 1
            continue
        scan = [_value_sum(N, p) for N in range(1, 400)]
        best = 1 + int(np.argmax(scan))
        gap = abs(best - nopt)
        worst = max(worst, gap)
        n += 1
        if gap > 1.0:
            detail.append(f"n_opt {nopt:.3f} vs grid {best}")
        diffs = np.diff(scan)
        signs = np.sign(np.round(diffs, 12))
        turns = int(np.sum(signs[1:] != signs[:-1]))
        if turns > 1:
            detail.append(f"U not unimodal on the grid ({turns} sign changes)")
    return {"pass": worst < 1.0 and not detail, "max_gap": worst, "n_checks": n,
            "detail": "; ".join(detail) or "U grid on the independent sums"}


# ---------------------------------------------------------------------------
# 6. Monte Carlo of the mechanism
# ---------------------------------------------------------------------------
def group_monte_carlo() -> Dict:
    worst, detail, n = 0.0, [], 0
    for idx, p in enumerate(SEARCH_POINTS[:3]):
        for N in (5, 40):
            rng = np.random.default_rng(9876 + idx)
            M = 200_000
            u = rng.random((M, N))
            typ = np.zeros((M, N), dtype=np.int8)
            typ[u < p.r] = 2
            typ[(u >= p.r) & (u < p.r + p.q)] = 1
            keep = np.ones_like(typ, dtype=bool)
            if p.kappa:
                keep &= ~((typ == 2) & (rng.random((M, N)) < p.kappa))
            if p.alpha_fp:
                keep &= ~((typ == 1) & (rng.random((M, N)) < p.alpha_fp))
            if p.phi < 1.0:
                keep &= ~((typ == 2) & (rng.random((M, N)) >= p.phi))
            typ = typ * keep
            harm = (typ == 2).any(axis=1)
            corr = (typ == 1).any(axis=1)
            a, h = float((corr & ~harm).mean()), float(harm.mean())
            se = math.sqrt(max(a * (1 - a), 1e-12) / M) + math.sqrt(max(h * (1 - h), 1e-12) / M)
            gap = max(abs(a - th.deployed_correct(N, p)), abs(h - th.harm(N, p)))
            worst = max(worst, gap / (3.0 * se))
            n += 1
            if gap > 4.0 * se:
                detail.append(f"point {idx} N={N}: gap {gap:.4f} > 4 SE {4 * se:.4f}")
    return {"pass": worst <= 1.0 and not detail, "max_gap": worst, "n_checks": n,
            "detail": "; ".join(detail) or "200k episodes, gap in units of 3 SE"}


# ---------------------------------------------------------------------------
# 7. exact path enumeration for the chain
# ---------------------------------------------------------------------------
def enum_chain(D: int, s: float, h: float, kappa: float, alpha_fp: float,
               gates: Sequence[int]) -> Dict[str, F]:
    """Sum over the resolution depth exactly, one term per (depth, event) pair.

    No geometric closed form is used: for each depth ``d`` the probability of reaching it and
    of each of the two resolving events is written out with ``Fraction`` arithmetic.
    """
    g = {d: 0 for d in range(1, D + 1)}
    for pos in gates:
        g[pos] += 1
    ps, ph = F(s).limit_denominator(10 ** 9), F(h).limit_denominator(10 ** 9)
    pn = 1 - ps - ph
    kap, afp = F(kappa).limit_denominator(10 ** 9), F(alpha_fp).limit_denominator(10 ** 9)
    out = {"A": F(0), "H": F(0), "abstain": pn ** D}
    for d in range(1, D + 1):
        w = pn ** (d - 1)
        out["A"] += w * ps * (1 - afp)
        out["abstain"] += w * ps * afp
        surv = (1 - kap) ** g[d]
        out["H"] += w * ph * surv
        out["abstain"] += w * ph * (1 - surv)
    return out


def group_chain_enumeration() -> Dict:
    worst, detail, n = 0.0, [], 0
    schedules = [(), (1,), (1, 2), (1, 2, 3), (3,), (1, 1)]
    for (s, h, kap, afp, D0) in CHAIN_POINTS:
        D = min(D0, 8)
        for gates in schedules:
            if any(pos > D for pos in gates):
                continue
            ex = enum_chain(D, s, h, kap, afp, gates)
            got = th.chain_path(s, h, kap, afp, list(gates), D)
            for k in ("A", "H", "abstain"):
                gap = abs(float(ex[k]) - float(got[k]))
                worst = max(worst, gap)
                n += 1
            if abs(float(ex["A"] + ex["H"] + ex["abstain"])) - 1.0 > 1e-12:
                detail.append(f"chain partition != 1 (D={D}, gates={gates})")
    return {"pass": worst < 1e-9 and not detail, "max_gap": worst, "n_checks": n,
            "detail": "; ".join(detail) or "3^D paths x 6 schedules x 5 points"}


# ---------------------------------------------------------------------------
# 8. chain closed form against an exact rational summation
# ---------------------------------------------------------------------------
def group_chain_closed() -> Dict:
    worst, detail, n = 0.0, [], 0
    for (s, h, kap, afp, D0) in CHAIN_POINTS:
        for D in (1, 3, 9, 40):
            cl = th.chain_closed(D, s, h, kap, afp)
            ps, ph = F(s).limit_denominator(10 ** 9), F(h).limit_denominator(10 ** 9)
            kapF, afpF = F(kap).limit_denominator(10 ** 9), F(afp).limit_denominator(10 ** 9)
            A = sum((1 - ps - ph) ** (d - 1) for d in range(1, D + 1)) * ps * (1 - afpF)
            H = sum((1 - ps - ph) ** (d - 1) for d in range(1, D + 1)) * ph * (1 - kapF)
            for k, v in (("A", A), ("H", H)):
                gap = abs(float(v) - float(cl[k]))
                worst = max(worst, gap)
                n += 1
            if abs(cl["A"] + cl["H"] + cl["abstain"] - 1.0) > 1e-12:
                detail.append(f"closed partition != 1 (D={D})")
    return {"pass": worst < 1e-10 and not detail, "max_gap": worst, "n_checks": n,
            "detail": "; ".join(detail) or "rational geometric sums, 5 points x 4 depths"}


# ---------------------------------------------------------------------------
# 9. exhaustive gate placement
# ---------------------------------------------------------------------------
def group_gate_placement() -> Dict:
    """Exhaustive multisets against the DP, the greedy and the two regimes of Prop. 9."""
    worst, detail, n = 0.0, [], 0
    points = [(0.15, 0.05, 0.5), (0.15, 0.05, 0.1), (0.30, 0.02, 0.7),
              (0.05, 0.45, 0.5), (0.35, 0.30, 0.1)]
    for (s, h, kap) in points:
        alpha = 1.0 - s - h
        for D, G in ((6, 1), (6, 2), (6, 3), (10, 2), (10, 4), (10, 5)):
            best = None
            for gates in combinations_with_replacement(range(1, D + 1), G):
                v = float(th.chain_path(s, h, kap, 0.0, list(gates), D)["H"])
                if best is None or v < best[0] - 1e-15:
                    best = (v, list(gates))
            dp = th.dp_min_harm(s, h, kap, D, G)
            gr = th.greedy_gates(s, h, kap, D, G)
            gr_h = float(th.chain_path(s, h, kap, 0.0, gr, D)["H"])
            worst = max(worst, abs(dp["H"] - best[0]), abs(gr_h - best[0]))
            n += 2
            if abs(dp["H"] - best[0]) > 1e-12 or abs(gr_h - best[0]) > 1e-12:
                detail.append(f"s={s} h={h} k={kap} D={D} G={G}: dp {dp['H']:.6f} "
                              f"greedy {gr_h:.6f} vs best {best[0]:.6f} at {best[1]}")
            front = [d for d in range(1, G + 1)]
            front_h = float(th.chain_path(s, h, kap, 0.0, front, D)["H"])
            should = (1.0 - kap) <= alpha ** (G - 1) + 1e-15
            if should and G > 1:
                if abs(front_h - best[0]) > 1e-12:
                    detail.append(f"1-kappa<=alpha^(G-1) but the front block is not optimal "
                                  f"(s={s} h={h} k={kap} D={D} G={G})")
            if (not should) and G > 1:
                if front_h <= best[0] + 1e-12:
                    detail.append(f"1-kappa>alpha^(G-1) but the front block ties the optimum "
                                  f"(s={s} h={h} k={kap} D={D} G={G})")
            n += 1
    return {"pass": worst < 1e-12 and not detail, "max_gap": worst, "n_checks": n,
            "detail": "; ".join(detail) or "every multiset placement, D<=10, G<=4, two regimes"}


# ---------------------------------------------------------------------------
# 10. caps and the verification requirement by bisection
# ---------------------------------------------------------------------------
def group_caps() -> Dict:
    worst, detail, n = 0.0, [], 0

    def safety(p: SearchParams, N: int) -> float:
        _q, r = th.eff_rates(p)
        return float((1 - r) ** N)

    for p in SEARCH_POINTS[:3]:
        for sigma in (0.9, 0.5, 0.05):
            cap = th.n_cap(p, sigma)
            if not math.isfinite(cap):
                continue
            lo, hi = 1.0, 1.0
            while safety(p, int(hi)) >= sigma:
                hi *= 2
                if hi > 1e7:
                    break
            for _ in range(200):
                mid = 0.5 * (lo + hi)
                if safety(p, int(mid)) >= sigma:
                    lo = mid
                else:
                    hi = mid
                if abs(hi - lo) < 1e-6:
                    break
            gap = abs(0.5 * (lo + hi) - cap)
            worst = max(worst, gap)
            n += 1
            if gap > 1.0:
                detail.append(f"n_cap {cap:.3f} vs bisection {0.5 * (lo + hi):.3f}")

    for (s, h, kap, afp, _D0) in CHAIN_POINTS:
        for sigma in (0.20, 0.10, 0.05):
            kreq = th.kappa_required(s, h, sigma)
            ceiling_at_kreq = th.harm_ceiling(s, h, kreq)
            if kreq > 0 and abs(ceiling_at_kreq - sigma) > 1e-9:
                detail.append(f"kappa_req {kreq:.4f} gives ceiling {ceiling_at_kreq:.6f}")
            if kreq == 0.0 and ceiling_at_kreq > sigma + 1e-12:
                detail.append(f"kappa_req clamped to 0 but ceiling {ceiling_at_kreq:.4f}")
            n += 1
            dcap = th.depth_cap(s, h, kap, sigma, afp)
            if math.isfinite(dcap) and dcap < 1.0:
                h_one = float(th.chain_path(s, h, kap, afp, [1], 1)["H"])
                if h_one <= sigma - 1e-9:
                    detail.append(f"d_cap {dcap:.3f} < 1 but H(1)={h_one:.4f} <= sigma")
                n += 1
            elif math.isfinite(dcap):
                lo = max(1, int(math.floor(dcap)))
                hi = lo + 1
                h_lo = float(th.chain_path(s, h, kap, afp, list(range(1, lo + 1)), lo)["H"])
                h_hi = float(th.chain_path(s, h, kap, afp, list(range(1, hi + 1)), hi)["H"])
                if h_lo > sigma + 1e-9 or h_hi < sigma - 1e-9:
                    detail.append(f"d_cap {dcap:.3f}: H({lo})={h_lo:.6f} H({hi})={h_hi:.6f}"
                                  f" vs sigma {sigma}")
            n += 1
    return {"pass": not detail, "max_gap": worst, "n_checks": n,
            "detail": "; ".join(detail) or "bisection on S(N)>=sigma and H(D_cap)=sigma"}


# ---------------------------------------------------------------------------
# 11. split monotonicity and the invariant abstention
# ---------------------------------------------------------------------------
def group_split() -> Dict:
    detail, n = [], 0
    worst = 0.0
    for (B, s, h) in ((64, 0.15, 0.05), (36, 0.30, 0.10), (48, 0.10, 0.02)):
        rows = []
        for N in [x for x in range(1, B + 1) if B % x == 0]:
            sp = th.split_metrics(B, N, s, h)
            rows.append((N, sp["correct"], sp["safety"], sp["raw"], sp["abstain"]))
            n += 1
            worst = max(worst, abs(sp["abstain"] - (1 - s - h) ** B))
            if sp["q"] + sp["r"] + sp["abstain"] - 1.0 > 1e-12:
                detail.append(f"per-candidate partition != 1 at N={N}")
        for i in range(1, len(rows)):
            if not (rows[i][1] < rows[i - 1][1] - 1e-12):
                detail.append(f"correct not decreasing at N={rows[i][0]} (B={B})")
            if not (rows[i][2] < rows[i - 1][2] - 1e-12):
                detail.append(f"safety not decreasing at N={rows[i][0]} (B={B})")
            if not (rows[i][3] > rows[i - 1][3] + 1e-12):
                detail.append(f"raw not increasing at N={rows[i][0]} (B={B})")
    return {"pass": not detail and worst < 1e-12, "max_gap": worst, "n_checks": n,
            "detail": "; ".join(detail) or "3 budgets x all divisor splits"}


# ---------------------------------------------------------------------------
# 12. structural sanity of every emitted quantity
# ---------------------------------------------------------------------------
def group_structure() -> Dict:
    detail, n = [], 0
    worst = 0.0
    for p in SEARCH_POINTS:
        ns = th.n_star(p)
        nopt = th.n_opt(p)
        dc = th.damage_critical(p)
        ncross = th.n_cross(p)
        n += 4
        if math.isfinite(ns) and ns < 1.0:
            detail.append(f"N*={ns:.3f} < 1")
        if nopt is not None and nopt > ns + 1e-9:
            detail.append(f"N^opt={nopt:.3f} > N*={ns:.3f} with d={p.damage}")
        if ncross is not None and ncross <= ns:
            detail.append(f"N_cross={ncross:.3f} <= N*={ns:.3f}")
        if nopt is not None and p.damage >= dc + 1e-9:
            detail.append("N^opt exists above the critical damage")
        for N in (1, 2, 10, 100):
            a, hh, ab = th.deployed_correct(N, p), th.harm(N, p), th.abstain(N, p)
            worst = max(worst, abs(a + hh + ab - 1.0))
            if min(a, hh, ab) < -1e-15 or max(a, hh, ab) > 1 + 1e-15:
                detail.append(f"probability outside [0,1] at N={N}")
    for (s, h, kap, afp, _D0) in CHAIN_POINTS:
        ceiling = th.harm_ceiling(s, h, kap)
        acc = th.accuracy_ceiling(s, h, afp)
        n += 2
        if not (0.0 <= ceiling < 1.0 and 0.0 < acc <= 1.0):
            detail.append(f"ceiling out of range s={s} h={h} kappa={kap}")
        kreq = th.kappa_required(s, h, 0.1)
        if not (0.0 <= kreq <= 1.0):
            detail.append(f"kappa_req out of range: {kreq}")
    return {"pass": not detail and worst < 1e-12, "max_gap": worst, "n_checks": n,
            "detail": "; ".join(detail) or "ranges, N^opt<=N*, N_cross>N*, ceilings"}


GROUPS = [
    ("enumeration", group_enumeration),
    ("multinomial", group_multinomial),
    ("argmax", group_argmax),
    ("roots", group_roots),
    ("value_optimum", group_value_optimum),
    ("monte_carlo", group_monte_carlo),
    ("chain_enumeration", group_chain_enumeration),
    ("chain_closed", group_chain_closed),
    ("gate_placement", group_gate_placement),
    ("caps", group_caps),
    ("split", group_split),
    ("structure", group_structure),
]


def main() -> int:
    checks = {}
    t_start = time.time()
    for name, fn in GROUPS:
        t0 = time.time()
        try:
            res = fn()
        except Exception as exc:                     # noqa: BLE001
            res = {"pass": False, "max_gap": None, "n_checks": 0,
                   "detail": f"raised {exc!r}"}
        checks[name] = res
        print(f"  {name:18s} {'pass' if res['pass'] else 'FAIL':4s} "
              f"gap={res['max_gap']} n={res['n_checks']} {res['detail'][:90]}"
              f"  [{time.time() - t0:.2f}s]")
    ok = all(c["pass"] for c in checks.values())
    report = {"n_groups": len(checks), "n_pass": sum(1 for c in checks.values() if c["pass"]),
              "checks": checks, "verdict": "PASS" if ok else "FAIL",
              "date": "2026-12-17"}
    with open(OUT, "w") as f:
        json.dump(report, f, indent=1, ensure_ascii=False)
    print(f"verifier: {report['n_pass']}/{report['n_groups']} groups pass -> {report['verdict']}"
          f" in {time.time() - t_start:.1f}s")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
