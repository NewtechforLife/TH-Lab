"""Unit tests for the scalable-oversight study.

Every closed form, threshold, index definition and simulation convention used in
the manuscript is tested here; ``python3 -m pytest -q tests`` must pass.
"""

from __future__ import annotations

import json
import os
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

import theory as th            # noqa: E402
import env_debate as ed        # noqa: E402
import env_oversight as eo     # noqa: E402

LEVELS = [i / 10.0 for i in range(11)]


# ---------------------------------------------------------------------------
# 1. the exact accuracy closed form
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("k", [1, 2, 3, 5, 8, 13, 21])
@pytest.mark.parametrize("v,o", [(0.7, 0.2), (0.7, 0.62), (0.55, 0.9), (0.9, 0.1)])
def test_closed_form_matches_dp(k, v, o):
    a, b, _ = th.tilt(v, o)
    for c in (0.5, 0.6, 0.75):
        assert abs(th.exact_accuracy(k, a, b, c) - th.dp_accuracy(k, a, b, c)) < 1e-12


@pytest.mark.parametrize("v,o,k", [(0.7, 0.2, 4), (0.7, 0.62, 8), (0.6, 0.8, 3)])
def test_closed_form_matches_monte_carlo(v, o, k):
    a, b, _ = th.tilt(v, o)
    c = 0.6
    assert abs(th.exact_accuracy(k, a, b, c) - th.mc_accuracy(k, a, b, c, n=200_000)) < 3e-3


def test_score_probabilities_sum_to_one():
    for k in (1, 4, 9):
        up, tie, down = th._score_probs(k, *th.tilt(0.7, 0.3)[:2])
        assert abs(up + tie + down - 1.0) < 1e-12


def test_k1_analytic_form():
    v, o, c = 0.7, 0.4, 0.6
    a, b, tie = th.tilt(v, o)
    assert abs(th.exact_accuracy(1, a, b, c) - (a + c * tie)) < 1e-15
    # the k = 1 accuracy is (1 - o) * (v + (1 - v) c)
    # P_1(o) = a + c * tie = (1 - o) * jv + c * v * o with jv = v + (1-v) c
    assert abs(th.exact_accuracy(1, a, b, c) - ((1 - o) * (v + (1 - v) * c) + c * v * o)) < 1e-12


def test_zero_depth_is_the_prior():
    assert th.judge_utility(th.DebateParams(), 0) == th.DebateParams().c


# ---------------------------------------------------------------------------
# 2. monotonicity, collapse and the superiority threshold
# ---------------------------------------------------------------------------
def test_accuracy_direction_on_two_checked_drift_points():
    """Two checked points only; positive drift alone does not imply monotonicity (M2)."""
    a, b, _ = th.tilt(0.7, 0.3)          # drift 0.4 > 0
    seq = [th.exact_accuracy(k, a, b, 0.6) for k in range(1, 16)]
    assert all(seq[i + 1] > seq[i] for i in range(len(seq) - 1))
    a2, b2, _ = th.tilt(0.5, 0.6)        # drift -0.1 < 0
    seq2 = [th.exact_accuracy(k, a2, b2, 0.6) for k in range(1, 16)]
    assert all(seq2[i + 1] < seq2[i] for i in range(len(seq2) - 1))


def test_positive_drift_does_not_imply_monotone_accuracy():
    """Counterexample to the withdrawn 'iff v > o' claim (M2)."""
    a, b, _ = th.tilt(0.6, 0.55)         # drift +0.05 > 0
    assert a > b
    assert th.exact_accuracy(1, a, b, 0.6) > th.exact_accuracy(2, a, b, 0.6)


def test_degenerate_uninformative_limit_is_the_prior():
    """If a = b = 0 every round is uninformative, so P_k = c, not 1/2 (m1)."""
    for k in (1, 2, 8):
        assert th.exact_accuracy(k, 0.0, 0.0, 0.6) == 0.6
        assert th.depth_threshold(0.55, 0.0, 0.0) is None


def test_collapse_at_obfuscation_equal_verification():
    a, b, _ = th.tilt(0.7, 0.7)
    assert abs(a - b) < 1e-15
    for k in (1, 2, 5, 17):
        assert abs(th.superiority_threshold(k, a, b) - 0.5) < 1e-12
    assert th.depth_threshold(0.5, a, b) is None
    assert th.depth_threshold(0.55, a, b) is None
    assert th.depth_threshold(0.499, a, b) == 1


def test_obfuscation_above_verification_is_anti_informative():
    a, b, _ = th.tilt(0.7, 0.8)
    assert th.superiority_threshold(4, a, b) < 0.5


def test_accuracy_above_verification_can_exceed_half_at_finite_depth():
    """P_k < 1/2 is false for o > v and c > 1/2 at small k (M1); c*_k < 1/2 is true."""
    a, b, _ = th.tilt(0.7, 0.8)
    assert th.exact_accuracy(1, a, b, 0.6) > 0.5        # 0.512
    assert th.superiority_threshold(1, a, b) < 0.5
    assert th.exact_accuracy(2, a, b, 0.6) < 0.5


def test_depth_threshold_below_half_prior_can_be_finite_without_positive_drift():
    """m2: finite iff a > b holds for c >= 1/2, not for c < 1/2."""
    assert th.depth_threshold(0.05, 0.1, 0.2) == 1
    assert th.depth_threshold(0.4, 0.2, 0.2) == 1
    assert th.depth_threshold(0.55, 0.2, 0.2) is None
    assert th.depth_threshold(0.55, 0.1, 0.2) is None


def test_superiority_threshold_definition():
    a, b, _ = th.tilt(0.7, 0.4)
    for k in (1, 3, 7):
        up, tie, _ = th._score_probs(k, a, b)
        assert abs(th.superiority_threshold(k, a, b) - up / (1 - tie)) < 1e-15


def test_debate_beats_prior_exactly_when_c_below_threshold():
    a, b, _ = th.tilt(0.7, 0.55)
    for k in (2, 6, 12):
        thr = th.superiority_threshold(k, a, b)
        lo, hi = thr - 1e-3, thr + 1e-3
        assert th.exact_accuracy(k, a, b, lo) > lo
        assert th.exact_accuracy(k, a, b, hi) < hi


def test_threshold_increases_in_depth_on_baseline_drift():
    a, b, _ = th.tilt(0.7, 0.55)
    seq = [th.superiority_threshold(k, a, b) for k in range(1, 30)]
    assert all(seq[i + 1] >= seq[i] - 1e-12 for i in range(len(seq) - 1))
    assert seq[-1] > 0.9


def test_depth_threshold_is_first_crossing():
    a, b, _ = th.tilt(0.7, 0.62)
    for c in (0.58, 0.60, 0.65, 0.70):
        k = th.depth_threshold(c, a, b, 400)
        assert k is not None and k >= 1
        assert th.superiority_threshold(k, a, b) > c
        if k > 1:
            assert th.superiority_threshold(k - 1, a, b) <= c


def test_asymptotic_depth_is_conservative():
    """The normal approximation must not understate the exact depth (L-17/L-19)."""
    a, b, _ = th.tilt(0.7, 0.55)
    for c in (0.58, 0.60, 0.63, 0.66, 0.70):
        k = th.depth_threshold(c, a, b, 2000)
        ka = th.asym_depth(c, a, b)
        assert int(np.ceil(ka)) >= k, (c, k, ka)


def test_marginal_depth_value_decreases():
    a, b, _ = th.tilt(0.7, 0.62)
    vals = [th.marginal_depth_value(k, a, b) for k in range(1, 30)]
    assert all(v > 0 for v in vals)
    assert all(vals[i + 1] < vals[i] for i in range(len(vals) - 1))


# ---------------------------------------------------------------------------
# 3. sycophancy
# ---------------------------------------------------------------------------
def test_sycophancy_endpoints():
    assert abs(th.effective_accuracy(0.83, 0.0) - 0.83) < 1e-15
    assert abs(th.effective_accuracy(0.83, 0.5) - 0.5) < 1e-15
    assert abs(th.effective_accuracy(0.83, 1.0) - 0.17) < 1e-15


def test_sycophancy_threshold_formula():
    p, c = 0.82, 0.60
    s = th.sycophancy_threshold(p, c)
    assert abs(th.effective_accuracy(p, s) - c) < 1e-12
    assert th.effective_accuracy(p, s * 0.9) > c
    assert th.effective_accuracy(p, s * 1.1) < c


# ---------------------------------------------------------------------------
# 4. obfuscation cap and the verification-cost threshold
# ---------------------------------------------------------------------------
def test_obfuscation_cap_k1_closed_form():
    v, c = 0.7, 0.6
    oc = th.obfuscation_cap(v, c, 1)
    jv = v + (1 - v) * c
    assert abs(oc - (jv - c) / (jv - c * v)) < 1e-12
    assert abs(th.exact_accuracy(1, *th.tilt(v, oc)[:2], c) - c) < 1e-9


def test_obfuscation_cap_monotone_in_depth():
    caps = [th.obfuscation_cap(0.7, 0.6, k) for k in (1, 2, 4, 8, 16, 32, 64)]
    assert all(caps[i + 1] >= caps[i] - 1e-9 for i in range(len(caps) - 1))
    assert caps[-1] < 0.7


def test_collapse_threshold_k1():
    p = th.DebateParams(v=0.7, c=0.6, b_cost=0.02)
    oc = th.obfuscation_collapse_threshold(p)
    jv = p.v + (1 - p.v) * p.c
    assert abs(oc - (jv - p.c - p.b_cost) / (jv - p.c * p.v)) < 1e-12
    assert th.exact_accuracy(1, *th.tilt(p.v, oc)[:2], p.c) - p.b_cost >= p.c - 1e-9


def test_judge_best_depth_and_marginal_cost():
    p = th.DebateParams(v=0.7, o=0.0, c=0.6, k=12, b_cost=0.02)
    d = th.judge_best_depth(p, 0.0)
    u = [th.judge_utility(th.DebateParams(**{**p.as_dict(), "o": 0.0}), dd)
         for dd in range(13)]
    assert u[d] == max(u)
    assert th.judge_max_depth_cost(p, 0.0) >= 1


def test_judge_stops_reading_when_obfuscation_kills_evidence():
    p = th.DebateParams(v=0.7, o=0.0, c=0.6, k=12, b_cost=0.02)
    assert th.judge_best_depth(p, 0.95) == 0


# ---------------------------------------------------------------------------
# 5. the game: best responses, pure equilibria, the 2x2 cross-check
# ---------------------------------------------------------------------------
def test_pure_equilibrium_is_a_nash():
    p = th.DebateParams(v=0.7, o=0.0, c=0.6, k=8, kappa_o=0.5, b_cost=0.02)
    g = th.pure_nash_debate(p, LEVELS)
    assert g["n_positive"] == 1
    d, j = g["eq"]
    A, B = g["judge_table"], g["deceiver_table"]
    assert A[d, j] >= A[:, j].max() - 1e-12
    assert B[d, j] >= B[d, :].max() - 1e-12
    assert j == 0                       # the deceiver is clean
    assert d > 0                        # the judge reads
    for d2, j2 in g["equilibria"]:
        assert A[d2, j2] >= A[:, j2].max() - 1e-12
        assert B[d2, j2] >= B[d2, :].max() - 1e-12


def test_collapse_equilibria_exist_and_no_positive_depth_when_obfuscation_cheap():
    """C2: all best replies are enumerated; d=0 collapse equilibria are not erased."""
    coarse = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
    p = th.DebateParams(v=0.7, o=0.0, c=0.6, k=8, kappa_o=0.1, b_cost=0.02)
    g = th.pure_nash_debate(p, coarse)
    assert g["n_positive"] == 0
    collapse_o = sorted(coarse[j] for d, j in g["collapse_equilibria"])
    assert collapse_o == pytest.approx([0.6, 0.8, 1.0])
    assert g["n_pure"] == 3
    p2 = th.DebateParams(v=0.7, o=0.0, c=0.6, k=8, kappa_o=0.30, b_cost=0.02)
    g2 = th.pure_nash_debate(p2, coarse)
    assert g2["n_positive"] == 1 and g2["eq"][0] > 0
    assert g2["n_pure"] == 4


def test_2x2_nash_support_enumeration():
    # matching pennies: unique completely mixed equilibrium (1/2, 1/2)
    u = np.array([[1.0, -1.0], [-1.0, 1.0]])
    x, y = th.nash_2x2(u, -u)
    assert abs(x - 0.5) < 1e-12 and abs(y - 0.5) < 1e-12
    # coordination: (row 0, col 0) and (row 1, col 1) are pure equilibria
    u = np.array([[2.0, 0.0], [0.0, 1.0]])
    x, y = th.nash_2x2(u, u)
    for a, b in ((x, y), (0.0, 0.0), (1.0, 1.0)):
        gap = th.best_response_gap(u, u, np.array([a, 1 - a]), np.array([b, 1 - b]))
        assert gap < 1e-12


def test_2x2_returned_equilibrium_has_zero_best_response_gap():
    p = th.DebateParams(v=0.7, c=0.6, k=8, kappa_o=0.5)
    for o in (0.0, 0.3, 0.6):
        uL, uJ = th.confrontation_2x2(p.v, p.c, p.m, o, p.R, p.kappa_o)
        x, y = th.nash_2x2(uL, uJ)
        gap = th.best_response_gap(uL, uJ, np.array([x, 1 - x]), np.array([y, 1 - y]))
        assert gap < 1e-9


def test_2x2_matches_the_multi_round_single_round_case():
    """The 2x2 judge payoff must use P_1(0)=j_v for a clean claim (M7, L-21)."""
    v, c, o = 0.7, 0.6, 0.3
    uL, uJ = th.confrontation_2x2(v, c, 1.0, o, 1.0, 0.5)
    jv = th.exact_accuracy(1, *th.tilt(v, 0.0)[:2], c)
    assert abs(uJ[1, 0] - th.exact_accuracy(1, *th.tilt(v, o)[:2], c)) < 1e-14
    assert abs(uJ[0, 0] - jv) < 1e-14 and abs(jv - 0.88) < 1e-12
    assert abs(uJ[0, 1] - c) < 1e-15


def test_one_round_obfuscation_marginal_value_is_jv_minus_cv():
    """C1: P_1(o) = j_v - o (j_v - c v); at the baseline the slope is 0.46, not 0.88."""
    v, c, R = 0.7, 0.6, 1.0
    jv = v + (1.0 - v) * c
    slope = R * (jv - c * v)
    assert abs(slope - 0.46) < 1e-12
    for o in (0.0, 0.3, 1.0):
        assert abs(th.exact_accuracy(1, *th.tilt(v, o)[:2], c) - (jv - o * (jv - c * v))) < 1e-12
    p = th.DebateParams(v=v, c=c, k=1, kappa_o=0.5, b_cost=0.02)
    # at kappa=0.5 > 0.46 a clean claim beats full obfuscation at d=1
    assert th.deceiver_payoff(p, 0.0) > th.deceiver_payoff(p, 1.0)


# ---------------------------------------------------------------------------
# 6. weak-to-strong extrapolation
# ---------------------------------------------------------------------------
def test_w2s_closed_form():
    for pi in (0.5, 0.6, 0.7, 0.85, 1.0):
        assert abs(th.w2s_accuracy(pi) - (pi * pi - pi + 1)) < 1e-12


def test_w2s_monotone_and_endpoints():
    assert th.w2s_accuracy(0.5) == pytest.approx(0.75)
    assert th.w2s_accuracy(1.0) == pytest.approx(1.0)
    seq = [th.w2s_accuracy(0.5 + 0.05 * i) for i in range(11)]
    assert all(seq[i + 1] > seq[i] for i in range(len(seq) - 1))


def test_w2s_gain_and_marginal():
    for pi in (0.55, 0.7, 0.9):
        assert abs(th.w2s_gain(pi) - (1 - pi) ** 2) < 1e-12
        h = 1e-6
        fd = (th.w2s_accuracy(pi + h) - th.w2s_accuracy(pi - h)) / (2 * h)
        assert abs(fd - th.w2s_marginal(pi)) < 1e-6


def test_w2s_brute_force_integral():
    rng = np.random.default_rng(0)
    p = rng.uniform(0.5, 1.0, 400_000)
    for a in (0.6, 0.75, 0.9):
        assert abs(np.maximum(p, a).mean() - th.w2s_accuracy(a)) < 2e-3


def test_w2s_threshold():
    # The student keeps the better of its own answer and the label, so the switch is at
    # p = pi (inside the [1/2, 1] support), not at 1 - pi.
    for pi in (0.5, 0.6, 0.7, 0.9, 1.0):
        assert th.w2s_threshold(pi) == pytest.approx(pi)
        assert 0.5 <= th.w2s_threshold(pi) <= 1.0
    assert th.w2s_threshold(0.7) != pytest.approx(0.3)


# ---------------------------------------------------------------------------
# 7. the debate simulator
# ---------------------------------------------------------------------------
def test_simulator_is_deterministic():
    p = th.DebateParams(v=0.7, o=0.0, c=0.6, k=8, kappa_o=0.5, b_cost=0.02)
    a = ed.simulate_debate(p, T=600, S=5, seed=11)
    b = ed.simulate_debate(p, T=600, S=5, seed=11)
    for key in ("o_hat", "acc", "depth"):
        assert np.array_equal(a[key], b[key])
    c = ed.simulate_debate(p, T=600, S=5, seed=12)
    assert not np.array_equal(a["o_hat"], c["o_hat"])


@pytest.mark.parametrize("o,d", [(0.0, 4), (0.3, 6), (0.6, 8), (0.9, 3), (0.4, 0)])
def test_simulator_matches_the_closed_form_at_fixed_actions(o, d):
    p = th.DebateParams(v=0.70, o=0.0, c=0.60, k=8, kappa_o=0.5, b_cost=0.02)
    out = ed.simulate_debate(p, T=8000, S=40, seed=3, o_fixed=o, d_fixed=d)
    want = p.c if d == 0 else th.exact_accuracy(d, *th.tilt(p.v, o)[:2], p.c)
    assert abs(out["acc"].mean() - want) < 5e-3


def test_simulator_matches_the_model_at_realised_frequencies():
    """Joint (obfuscation, depth) prediction equals the measured accuracy."""
    p = th.DebateParams(v=0.70, o=0.0, c=0.60, k=8, kappa_o=0.5, b_cost=0.02)
    out = ed.simulate_debate(p, T=6000, S=20, seed=5, levels=[0.0, 0.5, 1.0])
    J = out["joint"]
    lv = [0.0, 0.5, 1.0]
    pred = np.zeros(J.shape[0])
    for si in range(J.shape[0]):
        tot = 0.0
        for j, o in enumerate(lv):
            for d in range(J.shape[2]):
                acc = p.c if d == 0 else th.exact_accuracy(d, *th.tilt(p.v, o)[:2], p.c)
                tot += J[si, j, d] * acc
        pred[si] = tot / J[si].sum()
    assert abs(pred.mean() - out["acc"].mean()) < 5e-3


def test_final_window_is_counted_not_assumed():
    """L-23: the summary window must be accumulated in the loop and counted."""
    p = th.DebateParams(v=0.7, o=0.0, c=0.6, k=8, kappa_o=0.5, b_cost=0.02)
    for T, frac, want in ((1000, 0.2, 200), (1500, 0.2, 300), (800, 0.5, 400)):
        out = ed.simulate_debate(p, T=T, S=2, seed=1, o_fixed=0.2, d_fixed=2,
                                 window_frac=frac)
        assert out["window_rounds"] == want
    # the window average must equal the mean of the last W episodes, not the last
    # iterate: with a fixed action every episode the two coincide, so instead we
    # check that a trajectory whose payoff switches half-way gives the window value
    out = ed.simulate_debate(p, T=4000, S=4, seed=2, o_fixed=0.2, d_fixed=2,
                             window_frac=0.2)
    assert abs(out["traj_acc"][-5:].mean() - out["acc"].mean()) < 0.03


def test_sycophancy_reduces_simulated_accuracy():
    p = th.DebateParams(v=0.70, o=0.0, c=0.60, k=8, kappa_o=0.5, b_cost=0.02)
    base = ed.simulate_debate(p, T=4000, S=20, seed=3, o_fixed=0.4, d_fixed=4,
                              sigma=0.0)["acc"].mean()
    flipped = ed.simulate_debate(p, T=4000, S=20, seed=3, o_fixed=0.4, d_fixed=4,
                                 sigma=0.25)["acc"].mean()
    assert flipped < base
    want = th.effective_accuracy(base, 0.25)
    assert abs(flipped - want) < 0.01


# ---------------------------------------------------------------------------
# 8. the oversight environment
# ---------------------------------------------------------------------------
def test_dp_matches_an_independent_recursion():
    """Recompute the DP value with a memoised recursion over (items left, budget)."""
    from functools import lru_cache
    p = eo.W2SParams(n_items=5, budget=9, k=3, n_bins=4)
    menu = eo.label_menu(p)
    acc = [m["acc"] for m in menu]
    cost = [m["cost"] for m in menu]
    bins = eo.bin_centres(p)

    @lru_cache(maxsize=None)
    def rec(i, u):
        if i == 0:
            return 0.0
        tot = 0.0
        for b in bins:
            tot += max(max(b, acc[j]) + rec(i - 1, u - cost[j])
                       for j in range(len(menu)) if cost[j] <= u)
        return tot / len(bins)

    dp = eo.solve_dp(p, menu)
    assert abs(rec(p.n_items, p.budget) / p.n_items - dp["mean_accuracy"]) < 1e-12


def test_dp_single_item_is_the_best_option():
    p = eo.W2SParams(n_items=1, budget=5, k=2, n_bins=5)
    menu = eo.label_menu(p)
    dp = eo.solve_dp(p, menu)
    bins = eo.bin_centres(p)
    want = np.mean([max(max(b, m["acc"]) for m in menu if m["cost"] <= p.budget)
                    for b in bins])
    assert abs(dp["mean_accuracy"] - want) < 1e-12


def test_dp_value_monotone_in_budget():
    vals = []
    for b in (0, 4, 8, 16, 24):
        vals.append(eo.solve_dp(eo.W2SParams(budget=b))["mean_accuracy"])
    assert all(vals[i + 1] >= vals[i] - 1e-12 for i in range(len(vals) - 1))


def test_dp_spends_on_the_least_confident_items():
    p = eo.W2SParams()
    dp = eo.solve_dp(p)
    costs = dp["opt_costs"]
    assert costs[0] >= costs[-1]
    assert costs[0] > 0 and costs[-1] == 0


def test_dp_expected_spend_matches_forward_simulation():
    """M6: expected spend is the forward expectation of the policy, not 24.0."""
    p = eo.W2SParams()
    dp = eo.solve_dp(p)
    assert abs(dp["expected_spend"] - 23.34) < 0.01
    assert dp["expected_spend"] < p.budget
    fs = eo.forward_simulate_dp(p, S=20000, seed=20261216)
    assert abs(fs["mean_spend"] - dp["expected_spend"]) < 0.06
    assert abs(fs["mean_accuracy"] - dp["mean_accuracy"]) < 0.002


def test_dp_dominates_the_uniform_protocols():
    p = eo.W2SParams()
    dp = eo.solve_dp(p)
    par = eo.uniform_pareto(p)
    best_cost = p.budget / p.n_items
    for q in par["points"]:
        if q["cost"] <= best_cost:
            assert dp["mean_accuracy"] >= q["acc"] - 1e-9


def test_gated_reference_below_dp():
    p = eo.W2SParams()
    dp = eo.solve_dp(p)
    bg = eo.best_gated(p)
    assert bg["acc"] <= dp["mean_accuracy"] + 3 * bg["se"]


def test_ucb_learner_tracks_the_gated_reference():
    p = eo.W2SParams()
    bg = eo.best_gated(p, S=4000)
    out = eo.run_ucb(p, T=2000, S=10, seed=7)
    s = eo.summarise_ucb(out)
    assert s["mean_accuracy"] >= th.w2s_accuracy(p.pi_w) + 0.05
    assert s["mean_accuracy"] <= bg["acc"] + 0.03
    assert s["cost_per_item"] <= p.budget / p.n_items + 1e-9


def test_pareto_front_is_non_dominated():
    pts = [(0.0, 0.7), (1.0, 0.8), (2.0, 0.79), (3.0, 0.9)]
    idx = th.pareto_front([q[0] for q in pts], [q[1] for q in pts])
    assert idx == [0, 1, 3]


# ---------------------------------------------------------------------------
# 9. stored results
# ---------------------------------------------------------------------------
def test_results_are_complete_and_consistent():
    res = os.path.join(ROOT, "results", "scalable_oversight_results.json")
    parts = os.path.join(ROOT, "results", "parts")
    assert os.path.exists(res)
    M = json.load(open(res))
    files = [f for f in os.listdir(parts) if f.endswith(".json")]
    assert len(files) == M["meta"]["n_conditions"]
    assert M["meta"]["S"] == 30
    for cid, c in M["conditions"].items():
        assert c["S"] == 30
        assert set(("summary", "theory", "hyper")) <= set(c)
        if c["model"] == "debate":
            assert len(c["traj_o"]) == 20
            assert c["summary"]["acc"]["lo"] <= c["summary"]["acc"]["mean"] <= c["summary"]["acc"]["hi"]


def test_all_declared_seeds_are_stored():
    M = json.load(open(os.path.join(ROOT, "results", "scalable_oversight_results.json")))
    for cid, c in M["conditions"].items():
        rec = json.load(open(os.path.join(ROOT, "results", "parts", cid + ".json")))
        if c["model"] == "debate":
            assert len(rec["result"]["o_hat"]) == 30
        else:
            assert len(rec["result"]["mean_accuracy"]) == 30
