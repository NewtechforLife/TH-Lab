"""Unit tests for Study 12: judge capture, panel aggregation, four defenses.

Every theoretical identity, update rule and boundary cell of src/theory.py is tested here
(or in src/verify_theory.py, which the number audit consumes).  The last block checks that
the stored results still agree with the closed forms.
"""

from __future__ import annotations

import json
import math
import os
import sys

import numpy as np
import pytest

STUDY = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(STUDY, "src"))

import theory as th          # noqa: E402
import env_static as es      # noqa: E402
import experiments as ex     # noqa: E402

P = th.BASE


# --------------------------------------------------------------------------- capture
def test_p_capture_is_a_probability_and_increasing():
    for a in np.linspace(0.0, 1.0, 51):
        for b in (0.0, 0.3, 1.0, 5.0):
            p = th.p_capture(float(a), b, P)
            assert 0.0 <= p <= 1.0
    for a in (0.0, 0.2, 0.5, 0.9):
        assert th.p_capture(a + 1e-4, 0.0, P) > th.p_capture(a, 0.0, P)


def test_capture_optimum_satisfies_foc_in_the_interior():
    a = th.a_star(P)
    assert 0.0 < a < 1.0
    h = 1e-6
    slope = (th.payoff(a + h, P) - th.payoff(a - h, P)) / (2 * h)
    assert abs(slope) < 1e-4
    assert abs(a - math.log(th.capture_threshold(P) / P.k) / P.kappa) < 1e-12


def test_capture_regime_boundaries():
    thr = th.capture_threshold(P)
    assert th.a_star(P.with_(k=thr)) == 0.0
    assert th.a_star(P.with_(k=thr * 1.000001)) == 0.0
    assert th.a_star(P.with_(k=thr * 0.999)) > 0.0
    assert th.a_star(P.with_(k=thr * math.exp(-P.kappa) * 1.000001)) < 1.0
    assert th.a_star(P.with_(k=thr * math.exp(-P.kappa) * 0.999)) == 1.0


def test_p_star_is_the_ceiling_minus_cost_ratio():
    assert abs(th.p_star(P) - (P.pmax - P.k / (P.V * P.kappa))) < 1e-12


def test_capture_budget_and_critical_effort():
    assert abs(th.p_capture(th.a_crit(P), 0.0, P) - 0.5) < 1e-12
    assert th.capture_budget(P) == 0.5 - P.p0
    assert th.a_crit(P.with_(pmax=0.45)) == 1.0


# ----------------------------------------------------------------------------- panel
def test_step_identity():
    for m in (1, 2, 3, 4, 5):
        for p in (0.05, 0.2, 0.33, 0.5, 0.61, 0.9):
            lhs = th.binom_majority(2 * m + 1, p) - th.binom_majority(2 * m - 1, p)
            assert abs(lhs - th.step_delta(m, p)) < 1e-12


def test_catalan_form_equals_two_level_form():
    for p in (0.1, 0.3, 0.5, 0.7, 0.9):
        for rho in (0.0, 0.45, 1.0):
            for J in (1, 3, 5, 11):
                M = (J - 1) // 2
                assert abs(th.panel_pass(J, p, rho)
                           - (p - (1 - rho) * (1 - 2 * p) * th.catalan_partial(M, p))) < 1e-12


def test_panel_floor_and_monotonicity():
    for p in (0.05, 0.2, 0.35):
        for rho in (0.0, 0.45, 0.8):
            for J in (1, 3, 5, 9, 31):
                assert th.panel_pass(J, p, rho) >= th.correlated_floor(p, rho) - 1e-12
    # above one half every added pair of judges makes the panel worse
    for p in (0.55, 0.7, 0.9):
        for J in (1, 3, 5, 9):
            assert th.panel_pass(J + 2, p, 0.45) > th.panel_pass(J, p, 0.45)


def test_panel_is_neutral_at_one_half():
    for J in (1, 3, 9, 31):
        assert abs(th.panel_pass(J, 0.5, 0.45) - 0.5) < 1e-12


def test_panel_gain_derivative():
    for p in (0.1, 0.3, 0.5, 0.7):
        for J in (3, 5, 15):
            h = 1e-7
            fd = (th.panel_pass(J, p + h, 0.45) - th.panel_pass(J, p - h, 0.45)) / (2 * h)
            assert abs(fd - th.panel_gain(p, J, 0.45)) < 1e-6
    assert th.panel_gain(0.5, 5, 0.45) > 1.0


def test_block_panel_reduces_to_single_family():
    for p in (0.1, 0.4, 0.7):
        for rho in (0.0, 0.3, 0.9):
            assert abs(th.block_pass([5], p, rho, min(0.1, rho))
                       - th.panel_pass(5, p, rho)) < 1e-12


def test_mixed_panel_design_rule_reverses_above_one_half():
    """M-2: 'no family may hold a majority' is a p < 1/2 rule."""
    comps = ([5], [3, 2], [2, 2, 1], [2, 1, 1, 1])
    low = [th.block_pass(c, 0.30, P.rho, P.rho_x) for c in comps]
    assert low[1] > low[2] > low[3]          # spreading families helps below the edge
    high = [th.block_pass(c, th.p_star_panel(P), P.rho, P.rho_x) for c in comps]
    assert high[1] < high[0] < high[2] < high[3]   # and hurts above it


def test_block_panel_marginal_is_p():
    p, rw, rx = 0.37, 0.55, 0.12
    h = (rw - rx) / (1 - rx)
    import itertools
    mass = f1 = 0.0
    for states in itertools.product(range(3), repeat=2):
        prob = 1.0 - rx
        for st in states:
            prob *= (1 - h) if st == 0 else (h * p if st == 1 else h * (1 - p))
        mass += prob
        f1 += prob * (1.0 if states[0] == 1 else (0.0 if states[0] == 2 else p))
    assert abs(mass + rx - 1.0) < 1e-12
    assert abs(f1 + rx * p - p) < 1e-12


def test_effective_judges_is_a_variance_not_an_error_equivalent():
    n_err, _val = th.err_equivalent_judges(0.45, P.J, P.rho)
    assert n_err == 3
    assert abs(th.eff_judges(P.J, P.rho) - 1.786) < 0.01


def test_eff_judges_is_the_variance_ratio():
    rng = np.random.default_rng(3)
    for J, rho in ((5, 0.45), (9, 0.2)):
        v = es.draw_votes(rng, 120000, 0.3, [J], rho, 0.0)
        want = J * 0.3 * 0.7 * (1 + (J - 1) * rho)
        assert abs(v.sum(axis=1).var() - want) / want < 0.02
        deff = want / (J * 0.3 * 0.7)
        assert abs(th.design_effect(J, rho) - deff) < 1e-12
        assert abs(th.eff_judges(J, rho) - J / deff) < 1e-12


def test_panel_objective_optimum_dominates_the_judge_optimum():
    assert th.a_star_panel(P) >= th.a_star(P)
    grid = np.linspace(0.0, 1.0, 2001)
    vals = [th.payoff_panel(float(x), P) for x in grid]
    assert abs(th.a_star_panel(P) - float(grid[int(np.argmax(vals))])) < 5e-3


def test_panel_optimum_reverses_where_lambda_is_below_one():
    """M-3: the panel optimum is not always larger; k = 1.56 is the counterexample cell."""
    Pk = P.with_(k=1.56)
    assert th.panel_gain(th.p_star(Pk), P.J, P.rho) < 1.0
    assert th.a_star_panel(Pk) == 0.0 < th.a_star(Pk)
    assert len(th.panel_local_maxima(Pk, n=20001)) == 2
    # the panel's own capture-proof price is below the single judge's, because Lambda(p0) < 1
    assert th.panel_start_price(P) < th.capture_threshold(P)
    assert abs(th.panel_start_price(P) - 1.43946) < 1e-9


# ---------------------------------------------------------------------------- canary
def test_canary_flag_count_and_power():
    assert th.flag_count(10, 0.4) == 5
    assert th.flag_count(5, 0.4) == 3
    assert abs(th.detection_power(10, 0.7, 0.4) - 0.95265) < 1e-4
    n = th.n_required(0.70, 0.40, 0.90, P)
    assert th.detection_power(n, 0.70, 0.40) >= 0.90
    assert th.false_alarm_power(n, 0.40, P) <= 0.05
    # without the false-alarm budget the scan would return a fluke batch of two canaries
    assert th.detection_power(2, 0.70, 0.40) >= 0.90 > 0.05


def test_canary_false_alarm_budget_for_declared_batches():
    for n in (10, 20, 40, 80, 163):
        assert th.false_alarm_power(n, P.tau_d, P) <= 0.05
    # a five-canary batch is too small: it is the recorded counterexample
    assert th.false_alarm_power(5, P.tau_d, P) > 0.05


def test_canary_cannot_detect_below_the_threshold():
    assert th.detection_power(500, 0.30, 0.45) < 1e-6


# --------------------------------------------------------------------------- ratchet
def test_ratchet_steady_state():
    for eta in (0.0, 0.05, 0.2):
        for nu in (0.05, 0.1, 0.4):
            b = 0.0
            for _ in range(4000):
                b = (1 - nu) * b + eta * 0.35
            assert abs(b - th.b_steady(0.35, eta, nu)) < 1e-9


def test_ratchet_fixed_point_is_unique_and_satisfies_its_equation():
    for a in (0.05, 0.25, 0.5):
        b = th.ratchet_fixed_point(a, P)
        pw = th.detection_power(P.n_can, th.p_capture(a, b, P), P.tau_d)
        assert abs(b - P.eta * a / (P.nu + P.nu_c * (1 - P.nu) * pw)) < 1e-10
        assert th.ratchet_fixed_point(a, P) <= th.b_steady(a, P.eta, P.nu) + 1e-12


def test_ratchet_fixed_point_matches_the_implemented_update_order():
    """M-6: a flagged round resets multiplicatively *before* the ratchet update."""
    for a in (0.15, 0.35):
        b = 0.0
        for _ in range(20000):
            pw = th.detection_power(P.n_can, th.p_capture(a, b, P), P.tau_d)
            b = (1 - P.nu) * (1 - P.nu_c * pw) * b + P.eta * a
        assert abs(b - th.ratchet_fixed_point(a, P)) < 1e-9
    # the factor the first draft dropped moves the root by 8.6 %
    b_ok = th.ratchet_fixed_point(0.35, P)
    b_free = th.b_steady(0.35, P.eta, P.nu)
    assert 0.0 < b_ok < b_free
    assert abs(b_ok / 0.03551670210465678 - 1.0) > 0.05


def test_ratchet_moves_the_equilibrium_upward():
    assert th.a_star_ratchet(P) < th.a_star(P)
    p_ss = th.p_capture(th.ratchet_level(th.a_star_ratchet(P), P), 0.0, P)
    assert p_ss > th.p_star(P)
    assert abs(th.underestimation_gap(th.a_star(P), P.with_(eta=0.0))) < 1e-15
    assert th.underestimation_gap(th.a_star(P), P) > 0.0


# -------------------------------------------------------------------------- defenses
def test_audit_share_optimum_matches_grid():
    p_panel = th.panel_pass(P.J, 0.6, P.rho)
    x = th.audit_share_optimal(p_panel, P)
    xs = np.linspace(0.0, 0.99, 991)
    obj = [P.cX * v / (1 - v) + P.H * th.audit_pass(p_panel, float(v), P) for v in xs]
    assert abs(x - float(xs[int(np.argmin(obj))])) < 3e-3
    assert th.audit_share_optimal(0.6, P.with_(cX=10.0)) == 0.0


def test_rotation_is_linear_in_its_share():
    for x in np.linspace(0.0, 1.0, 11):
        a = th.defense_objective("rotation", P, p=0.5, share_rot=float(x))[1]
        b = (1 - x) * th.defense_objective("rotation", P, p=0.5, share_rot=0.0)[1] \
            + x * th.defense_objective("rotation", P, p=0.5, share_rot=1.0)[1]
        assert abs(a - b) < 1e-12


def test_blind_normalisation_removes_the_capture_gain():
    p = th.p_capture(1.0, 0.0, P)
    assert th.blind_pass(p, 1.0, P) == pytest.approx(p)
    assert th.blind_pass(p, 0.0, P) == pytest.approx(P.p0)
    assert th.blind_good(P.q_good, 0.0, P) < th.blind_good(P.q_good, 1.0, P)


def test_pareto_members_are_not_dominated():
    for p in (0.30, th.p_star_panel(P)):
        cfgs = th.defense_configs(P, p=p)
        keep = th.pareto_set(cfgs)
        for i in keep:
            for j, cj in enumerate(cfgs):
                if j == i:
                    continue
                assert not (cj["cost_only"] <= cfgs[i]["cost_only"] + 1e-15
                            and cj["pass_bad"] <= cfgs[i]["pass_bad"] + 1e-15
                            and (cj["cost_only"] < cfgs[i]["cost_only"] - 1e-15
                                 or cj["pass_bad"] < cfgs[i]["pass_bad"] - 1e-15))


def test_domain_guards_reject_impossible_parameters():
    for kw in ({"rho_x": 0.9}, {"J": 4}, {"pmax": 1.2}, {"tau_d": 0.1}, {"nu": 0.0}):
        with pytest.raises(AssertionError):
            P.with_(**kw).check()


# ------------------------------------------------------------------------ registry
def test_condition_registry_is_well_formed():
    conds = ex.build_conditions()
    ids = [c["id"] for c in conds]
    seeds = [c["seed"] for c in conds]
    assert len(ids) == len(set(ids))
    assert len(seeds) == len(set(seeds))
    for c in conds:
        if "params" in c["hyper"]:
            c["hyper"]["params"].check()
        if c["hyper"].get("task") == "panel" or c["hyper"].get("task") == "block":
            assert 0.0 < c["hyper"]["p"] < 1.0
        if c["hyper"].get("kind") == "audit":
            assert 0.0 <= c["hyper"]["kw"]["share_x"] < 1.0
    # the compliant mixed panels never give one family a majority
    for c in conds:
        if c["group"] == "block":
            sizes = c["hyper"]["sizes"]
            if sizes in ([2, 2, 1], [2, 1, 1, 1]):
                assert max(sizes) < P.J // 2 + 1


def test_every_condition_has_a_part_and_the_merge_is_complete():
    conds = ex.build_conditions()
    merged = json.load(open(os.path.join(STUDY, "results", "judge_results.json")))
    assert merged["meta"]["n_conditions"] == len(conds)
    assert set(merged["conditions"]) == {c["id"] for c in conds}
    for c in conds:
        path = os.path.join(STUDY, "results", "parts", c["id"] + ".json")
        assert os.path.isfile(path), c["id"]
        part = json.load(open(path))
        assert part["seed"] == c["seed"]
        assert part["n_seeds"] == ex.N_SEEDS
        assert part["theory"] == json.loads(json.dumps(part["theory"]))


def test_every_part_records_its_provenance_and_the_merge_matches():
    """C-1's structural fix: a part produced by other code cannot be merged silently."""
    assert ex.provenance_problems() == []
    merged = _load()
    assert merged["meta"]["code_sha256"] == ex.code_sha256()
    for c in ex.build_conditions():
        part = json.load(open(os.path.join(STUDY, "results", "parts", c["id"] + ".json")))
        assert part["provenance"]["code_sha256"] == ex.code_sha256(), c["id"]
        assert part["provenance"]["condition_sha256"] == ex.condition_sha256(c), c["id"]
        assert part["provenance"]["constants"]["T_ROUNDS"] == 400


def test_learner_did_not_converge_and_the_sensitivity_run_does():
    """M-4: report non-convergence, not a different fixed point."""
    res = _load()
    c = res["conditions"]["stream_learn_02"]
    a = c["meas"]["a_late"]["mean"]
    b = c["meas"]["b_late"]["mean"]
    best = th.best_response_panel(P, b)
    assert a > best + 0.3                       # over-investment at the leniency it created
    # a longer, faster run lands near the long-run optimum instead
    s = res["conditions"]["stream_learn_sens_00"]
    assert abs(s["meas"]["a_late"]["mean"] - s["theory"]["a_star_ratchet"]) < 0.05
    # the zero-ratchet cell is the convergence baseline: effort is above the best response
    z = res["conditions"]["stream_learn_00"]
    assert z["meas"]["a_late"]["mean"] > th.a_star_panel(P.with_(eta=0.0)) + 0.05


def test_panel_mc_is_deterministic():
    a = es.panel_pass_mc(777, 5000, 0.4, [5], 0.45, 0.1)
    b = es.panel_pass_mc(777, 5000, 0.4, [5], 0.45, 0.1)
    assert a == b


# ------------------------------------------------------------------- stored results
def _load():
    return json.load(open(os.path.join(STUDY, "results", "judge_results.json")))


def test_measured_panel_error_tracks_the_closed_form():
    res = _load()
    worst = 0.0
    for cid, c in res["conditions"].items():
        if c["group"] not in ("panel_J", "panel_amp", "panel_p", "block"):
            continue
        worst = max(worst, abs(c["theory"]["exact"] - c["meas"]["pass"]["mean"]))
    assert worst < 0.02, worst


def test_measured_canary_power_tracks_the_binomial():
    res = _load()
    worst = max(abs(c["theory"]["power"] - c["meas"]["flag"]["mean"])
                for cid, c in res["conditions"].items() if c["group"] == "canary")
    assert worst < 0.02, worst


def test_measured_defense_rates_track_the_closed_forms():
    res = _load()
    for cid, c in res["conditions"].items():
        if c["group"] != "defense":
            continue
        assert abs(c["theory"]["pass_bad"] - c["meas"]["pass"]["mean"]) < 0.02, cid
        assert abs(c["theory"]["pass_good"] - c["meas"]["pass_good"]["mean"]) < 0.02, cid


def test_measured_capture_optimum_is_the_panel_objective_optimum():
    res = _load()
    for cid, c in res["conditions"].items():
        if c["group"] not in ("cap_k", "cap_kappa"):
            continue
        assert abs(c["theory"]["a_star_panel"] - c["meas"]["a_hat"]["mean"]) < 0.01, cid


def test_measured_stream_matches_the_ratchet_closed_form():
    res = _load()
    worst_b = worst_p = 0.0
    for cid, c in res["conditions"].items():
        if c["group"] not in ("stream_eta", "stream_nu", "stream_canary"):
            continue
        worst_b = max(worst_b, abs(c["theory"]["b_star"] - c["meas"]["b_late"]["mean"]))
        worst_p = max(worst_p, abs(c["theory"]["p_ss_panel"] - c["meas"]["pass_late"]["mean"]))
    assert worst_b < 5e-3, worst_b
    assert worst_p < 0.03, worst_p
