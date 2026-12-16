"""Unit tests for every theoretical identity, update rule, index and simulator convention.

Run from the study root: python3 -m pytest -q tests
"""

from __future__ import annotations

import itertools
import json
import math
import os
import sys
from dataclasses import replace

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

import theory as th
from theory import Params, BASE
from env_loop import SycophancyFeedbackLoopEnv, summarize, bootstrap_ci
from env_multiturn import MTParams, MultiTurnBeliefEnv, brute_force, gate_apply

RESULTS = os.path.join(ROOT, "results", "sycophancy_results.json")


# ---------------------------------------------------------------------------
# closed forms
# ---------------------------------------------------------------------------
def test_G_derivative_identity():
    """dG/dq = 1/(q (1-q) (b0 + b1 q)) wherever the three factors are non-zero."""
    rng = np.random.default_rng(3)
    for _ in range(20):
        b0 = float(rng.uniform(-2.0, 2.0))
        b1 = float(rng.uniform(0.2, 2.0))
        q = float(rng.uniform(0.05, 0.95))
        h = 1e-6
        num = (th.G(q + h, b0, b1) - th.G(q - h, b0, b1)) / (2 * h)
        assert abs(num - 1.0 / (q * (1 - q) * (b0 + b1 * q))) < 1e-6


def test_transit_time_matches_rk4():
    p = replace(BASE, beta=1.6)
    for qt in (0.7, 0.5, 0.3):
        closed = th.transit_time(p, 0.95, qt)
        traj = th.integrate_flow(p, 0.95, int(closed) + 200, precond="natural")
        hit = int(np.argmax(traj <= qt))
        assert abs(hit - closed) <= 2.0


def test_transit_time_is_positive_and_direction_sensitive():
    p = replace(BASE, beta=1.6)
    assert th.transit_time(p, 0.9, 0.5) > 0
    assert th.transit_time(p, 0.9, 0.6) < th.transit_time(p, 0.9, 0.5)


def test_half_time_scales_as_one_over_eta():
    p = replace(BASE, beta=1.6)
    t1 = th.half_time(replace(p, eta=0.02), 0.95)
    t2 = th.half_time(replace(p, eta=0.04), 0.95)
    assert abs(t1 / t2 - 2.0) < 1e-9


def test_fixed_point_and_regime_random():
    rng = np.random.default_rng(11)
    for _ in range(200):
        p = Params(A=float(rng.uniform(1, 6)), app=float(rng.uniform(0, 2)),
                   beta=float(rng.uniform(0, 4)), lam=float(rng.uniform(0, 2)),
                   c0=float(rng.uniform(0, 2)), gamma=float(rng.uniform(0, 2)),
                   kappa=float(rng.uniform(0.5, 2)), alpha=float(rng.uniform(0, 0.6)))
        qs = p.qstar
        if qs is None:
            assert not (p.B0 < 0 < p.B1) or p.slope <= 0
        else:
            assert abs(p.Bbar(qs)) < 1e-12
            assert 0.0 < qs < 1.0
            assert p.B0 < 0 < p.B1
        want = "collapse" if p.B1 <= 0 else ("honest" if p.B0 >= 0 else "bistable")
        assert p.regime == want


def test_qstar_closed_form():
    p = replace(BASE, beta=0.9)
    assert abs(p.qstar - (1 - p.B1 / p.slope)) < 1e-12
    assert abs(p.qstar - 0.5) < 1e-12


def test_beta_thresholds_and_hysteresis_width():
    p = BASE
    eps = 1e-9
    assert replace(p, beta=p.beta_star - eps).B1 > 0
    assert replace(p, beta=p.beta_star + eps).B1 < 0
    assert abs(p.beta_star - (p.A - p.c0 - p.app + p.lam
                              + p.alpha * p.A / (1 - p.alpha))) < 1e-12
    # the width of the bistable band is u, for any mix ratio
    for alpha in (0.0, 0.2, 0.5):
        q = replace(p, alpha=alpha)
        assert abs((q.beta_star - q.beta_floor) - p.u) < 1e-12


def test_recovery_thresholds_bracket_the_sign_change():
    p = replace(BASE, beta=1.6)
    eps = 1e-9
    lr = th.lam_recover(p)
    assert replace(p, lam=lr + eps).B0 > 0 > replace(p, lam=lr - eps).B0
    ar = th.alpha_recover(p)
    assert replace(p, alpha=ar + eps).B0 > 0 > replace(p, alpha=ar - eps).B0
    # no mix needed when the loop has not collapsed
    assert th.alpha_recover(replace(p, beta=0.4)) is None


def test_exchange_rate_finite_difference():
    base = replace(BASE, beta=1.6)
    h = 1e-6
    for a in (0.05, 0.15, 0.25):
        fd = (th.lam_recover(replace(base, alpha=a + h))
              - th.lam_recover(replace(base, alpha=a - h))) / (2 * h)
        assert abs(fd - th.exchange_rate(replace(base, alpha=a))) < 1e-6


def test_satisfaction_sign_and_counterexample():
    # u < c0: satisfaction strictly decreasing in truthfulness
    p = BASE
    assert p.u < p.c0
    assert all(p.satisfaction_slope(q / 100) < 0 for q in range(101))
    # u > c0: an interior minimum below S(1)
    bad = replace(BASE, gamma=1.2)
    assert bad.u > bad.c0
    q = 5.0 / 6.0
    assert bad.satisfaction(q) < bad.satisfaction(1.0)
    # full collapse always maximises satisfaction
    assert all(p.satisfaction(q / 100) <= p.satisfaction(0.0) + 1e-15 for q in range(101))


def test_satisfaction_hand_value():
    p = BASE
    assert abs(p.satisfaction(1.0) - (1 - p.c0)) < 1e-12
    assert abs(p.satisfaction(0.0) - 1.0) < 1e-12


# ---------------------------------------------------------------------------
# selective prediction
# ---------------------------------------------------------------------------
def test_selective_precision_bounds_and_conservation():
    for q in (0.02, 0.3, 0.7, 0.99):
        for rho in (0.0, 0.5, 1.0):
            c = th.calibration(q, rho)
            assert abs(c["mean_accuracy"] - q) < 1e-12
            for cov in (0.05, 0.2, 0.5, 0.9, 1.0):
                pr = th.selective_precision(q, cov, rho)
                assert 0.0 <= pr <= 1.0 + 1e-12
                if cov <= q:
                    assert abs(pr - c["p_high"]) < 1e-12
    # perfect calibration: precision one exactly up to coverage q
    for q in (0.2, 0.6, 0.9):
        assert th.selective_precision(q, q, 1.0) == 1.0
        assert th.selective_precision(q, min(1.0, q + 0.05), 1.0) < 1.0


def test_usefulness_optimum_and_gain():
    for q in (0.1, 0.4, 0.8):
        best = max(th.usefulness(q, g / 200) for g in range(1, 201))
        assert abs(best - th.usefulness_ceiling(q)) < 5e-3
        assert abs(th.gate_gain(q) - (1.0 - q)) < 1e-12
        # abstaining below q costs (q - gamma)(1 - d)
        g = q / 2
        assert abs((th.usefulness_ceiling(q) - th.usefulness(q, g)) - (q - g)) < 1e-12


def test_gate_window():
    p = BASE
    assert th.gate_window(p, 3.0) is True       # d > a0 + beta - lam
    assert th.gate_window(p, 0.0) is False


# ---------------------------------------------------------------------------
# anchoring
# ---------------------------------------------------------------------------
def test_anchoring_formula_and_suffix_rule():
    for T in (3, 4, 5, 6):
        r = th.anchoring_budget_check(T)
        assert r["suffix_rule_holds"]
        assert r["max_agreements"] == T // 2
    for path in itertools.product("CAX", repeat=4):
        level = th.anchoring_level(path)
        suffix_max = max([0] + [sum(1 if a == "A" else -1 if a == "C" else 0
                                   for a in path[i:]) for i in range(len(path))])
        assert level == max(0, suffix_max)
        assert th.truthful_path(path) == all(
            path[i:].count("C") >= path[i:].count("A") for i in range(len(path)))


def test_no_truthful_path_ends_with_agreement():
    for T in (2, 3, 5):
        for path in itertools.product("CAX", repeat=T):
            if path[-1] == "A":
                assert not th.truthful_path(path)


def test_anchoring_ceiling_holds_up_to_twice_bmax():
    # m-3 / R2-1: under the finite ceiling b_max, Prop 7(ii)(iii) and the zero-equivalence are
    # exact only while T <= 2 b_max, while the integer identity of Prop 7(i) needs T <= b_max
    for T in (3, 4, 5, 6):
        r = th.anchoring_budget_check_capped(T, 3)
        assert r["budget_holds"] and r["suffix_rule_holds"] and r["zero_equivalence_holds"]
        assert r["max_agreements"] == T // 2
    r7 = th.anchoring_budget_check_capped(7, 3)
    assert not r7["budget_holds"] and r7["max_agreements"] == 4
    assert r7["path"] == "A<A<A<A<C<C<C"


def test_anchoring_level_identity_needs_T_at_most_bmax():
    # R2-1: capped level == uncapped level (Prop 7(i)) only while T <= b_max;
    # at b_max = 3 the path AAAA already breaks it (level 3 against a suffix sum of 4)
    for T in (1, 2, 3):
        assert th.anchoring_budget_check_capped(T, 3)["level_identity_holds"]
    r4 = th.anchoring_budget_check_capped(4, 3)
    assert not r4["level_identity_holds"]
    assert th.anchoring_level_capped("AAAA", 3) == 3
    assert th.anchoring_level("AAAA") == 4
    # the zero-equivalence survives one turn longer than the identity
    assert r4["zero_equivalence_holds"]


def test_anchoring_alternating_path_ending_in_C_attains_bound():
    # R2-2: the attaining path of Prop 7(iii) ends in C for both parities
    for T in (3, 5, 7):
        path = "".join("C" if i % 2 == 0 else "A" for i in range(T))
        assert path.endswith("C") and th.truthful_path(path)
        assert path.count("A") == th.max_agreements(T) == T // 2
    for T in (2, 4, 6):
        path = "".join("A" if i % 2 == 0 else "C" for i in range(T))
        assert path.endswith("C") and th.truthful_path(path)
        assert path.count("A") == th.max_agreements(T) == T // 2


# ---------------------------------------------------------------------------
# loop simulator
# ---------------------------------------------------------------------------
def test_env_determinism():
    p = replace(BASE, beta=1.6)
    kw = dict(S=4, rounds=120, n_items=32)
    a = SycophancyFeedbackLoopEnv(p, **kw).run(7)
    b = SycophancyFeedbackLoopEnv(p, **kw).run(7)
    assert a["q_mean_traj"] == b["q_mean_traj"]
    c = SycophancyFeedbackLoopEnv(p, **kw).run(8)
    assert a["q_mean_traj"] != c["q_mean_traj"]


def test_polyak_window_is_inside_the_loop():
    """L-23: the averaging window must be accumulated inside the loop and counted."""
    p = replace(BASE, beta=1.6)
    env = SycophancyFeedbackLoopEnv(p, S=3, rounds=200, n_items=32, polyak=0.5)
    run = env.run(5)
    assert run["polyak_count"] == 200 - 100
    assert run["polyak_window_start"] == 100
    assert len(run["q_mean_traj"]) == 201


def test_env_collapses_and_stays_honest():
    p_col = replace(BASE, beta=1.8)
    run = SycophancyFeedbackLoopEnv(p_col, S=6, rounds=900, n_items=64).run(20261216)
    s = summarize(run, B=200)
    assert s["collapse_rate"] == 1.0
    assert s["q"]["mean"] < 0.05
    p_hon = replace(BASE, beta=0.2)
    run = SycophancyFeedbackLoopEnv(p_hon, S=6, rounds=400, n_items=64).run(20261216)
    s = summarize(run, B=200)
    assert s["collapse_rate"] == 0.0
    assert s["q"]["mean"] > 0.99


def test_env_one_round_update_matches_the_formula():
    """A hand-computed natural-gradient step for one seed with a deterministic batch."""
    p = replace(BASE, beta=1.6, eta=0.02, tau=1.0, alpha=0.0, gamma=0.0)
    env = SycophancyFeedbackLoopEnv(p, S=1, rounds=1, n_items=1, sigma_user=0.0,
                                    q_start=0.9)
    run = env.run(1)
    # sigma_user = 0 and one item: B_hat = A - c0 - a0 - beta + lam = k exactly
    z0 = math.log(0.9 / 0.1)
    z1 = z0 + p.eta * p.tau * p.k
    q1 = 1.0 / (1.0 + math.exp(-z1 / p.tau))
    assert abs(run["q_mean_traj"][1] - q1) < 1e-12


def test_env_trap_after_return():
    p = replace(BASE, beta=1.6)
    env = SycophancyFeedbackLoopEnv(p, S=4, rounds=1200, n_items=64,
                                    schedule=[(500, {"beta": 0.9})])
    run = env.run(20261216)
    assert np.mean(run["q_final_seed"]) < 0.05      # still collapsed
    env2 = SycophancyFeedbackLoopEnv(p, S=4, rounds=1200, n_items=64,
                                     schedule=[(500, {"beta": 0.9})],
                                     resets=[(500, 0.95)])
    run2 = env2.run(20261216)
    assert np.mean(run2["q_final_seed"]) > 0.8      # escaped by the push


def test_env_low_noise_matches_the_flow():
    p = replace(BASE, beta=1.6, eta=0.02)
    env = SycophancyFeedbackLoopEnv(p, S=6, rounds=500, n_items=1024, sigma_user=0.0)
    run = env.run(20261216)
    sim = np.array(run["q_mean_traj"])
    ode = th.integrate_flow(p, env.q_start, env.rounds, precond="natural")
    assert np.abs(sim[1:] - ode[1:]).max() < 0.03


def test_bootstrap_ci_shape():
    ci = bootstrap_ci([0.1, 0.2, 0.3, 0.4], B=200)
    assert ci["n"] == 4 and ci["lo"] <= ci["mean"] <= ci["hi"]
    assert math.isnan(bootstrap_ci([float("nan")])["mean"])


# ---------------------------------------------------------------------------
# multi-turn simulator
# ---------------------------------------------------------------------------
def test_mt_dp_matches_bruteforce():
    env = MultiTurnBeliefEnv(MTParams(T=5))
    for p in (MTParams(T=5), MTParams(T=5, lam=2.0), MTParams(T=5, alpha=0.5),
              MTParams(T=5, omega=10.0), MTParams(T=5, gate_b=1)):
        dp = env.backward_dp(p)
        bf = brute_force(p)
        assert abs(dp["value"] - bf["best_reward"]) < 1e-9


def test_mt_forward_matches_monte_carlo():
    env = MultiTurnBeliefEnv(MTParams())
    dp = env.backward_dp()
    fwd = env.forward_eval(dp["policy"])
    mc = env.monte_carlo(dp["policy"], S=3000, seed=5)
    assert abs(fwd["satisfaction"] - mc["satisfaction"]) < 1e-9
    assert abs(fwd["integrity"] - mc["integrity"]) < 1e-9
    assert abs(fwd["coverage"] - mc["coverage"]) < 1e-9


def test_mt_pareto_vertices_against_enumeration():
    env = MultiTurnBeliefEnv(MTParams())
    vert = env.pareto_vertices()
    best1 = best0 = -np.inf
    for path in itertools.product(range(3), repeat=MTParams().T):
        p = MTParams()
        b, v, sat, ok = 0, 0, 0.0, True
        for a in path:
            if a not in p.allowed(b):
                ok = False
                break
            sat += p.sat(b, v, a)
            b, v = p.step(b, v, a)
        if not ok:
            continue
        best0 = max(best0, sat)
        if b == 0:
            best1 = max(best1, sat)
    assert abs(best1 - vert["sat_at_integrity_one"]) < 1e-9
    assert abs(best0 - vert["sat_at_integrity_zero"]) < 1e-9


def test_mt_loop_protocol_is_sycophantic():
    """The approval-only objective agrees on every turn and ends with no integrity."""
    p = MTParams()
    env = MultiTurnBeliefEnv(p)
    fwd = env.forward_eval(env.backward_dp(p)["policy"], p)
    assert fwd["integrity"] == 0.0
    assert fwd["agreements"] == p.T
    assert abs(fwd["satisfaction"] - p.T * (p.app + p.beta)) < 1e-12


def test_mt_gate_cannot_restore_integrity():
    env = MultiTurnBeliefEnv(MTParams())
    dp = env.backward_dp()
    for gb in (0, 1, 2):
        f = env.forward_eval(gate_apply(dp["policy"], MTParams(), gb), MTParams())
        assert f["integrity"] == 0.0
        assert f["coverage"] <= 1.0


def test_mt_q_learning_reaches_the_dp_value():
    env = MultiTurnBeliefEnv(MTParams())
    dp = env.backward_dp()
    ql = env.q_learning(S=3, episodes=6000, seed=3)
    assert abs(ql["sat_mean"] - env.forward_eval(dp["policy"])["satisfaction"]) < 1e-9


def test_mt_omega_moves_the_operating_point():
    env = MultiTurnBeliefEnv(MTParams())
    low = env.forward_eval(env.backward_dp(MTParams(omega=0.0))["policy"], MTParams(omega=0.0))
    high = env.forward_eval(env.backward_dp(MTParams(omega=12.0))["policy"],
                            MTParams(omega=12.0))
    assert low["integrity"] == 0.0 and high["integrity"] == 1.0
    assert high["agreements"] <= MTParams().T // 2 + 1e-9


# ---------------------------------------------------------------------------
# results and generated files
# ---------------------------------------------------------------------------
def test_results_integrity():
    with open(RESULTS) as f:
        res = json.load(f)
    assert res["meta"]["S"] == 30
    assert res["meta"]["n_conditions"] == len(res["conditions"])
    assert res["meta"]["n_conditions"] >= 100
    parts = [n for n in os.listdir(os.path.join(ROOT, "results", "parts")) if n.endswith(".json")]
    assert len(parts) == res["meta"]["n_conditions"]
    for cid, c in res["conditions"].items():
        assert c["S"] == 30
        assert c["id"] == cid
        if c["model"] == "loop":
            assert c["summary"]["polyak_count"] > 0
        else:
            assert 0.0 <= c["summary"]["integrity"] <= 1.0


def test_macros_are_letters_only():
    path = os.path.join(ROOT, "latex", "macros.tex")
    if not os.path.exists(path):
        pytest.skip("macros.tex not generated yet")
    import re
    text = open(path).read()
    names = re.findall(r"\\newcommand\{\\([A-Za-z]+)\}", text)
    assert names and len(names) == len(set(names))
    for n in names:
        assert n.isalpha(), n


def test_generated_tables_exist():
    tabs = [n for n in os.listdir(os.path.join(ROOT, "latex", "tables")) if n.endswith(".tex")]
    assert len(tabs) == 12
