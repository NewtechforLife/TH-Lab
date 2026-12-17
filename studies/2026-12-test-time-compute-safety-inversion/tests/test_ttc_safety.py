"""Tests of Study 10: identities, boundaries, parameters that must matter, and results integrity.

Every closed form is checked at a point where its parameters are *off* the baseline (LESSONS
L-56) and every parameter is asserted to change something (L-58).
"""

from __future__ import annotations

import json
import math
import os
import sys
from dataclasses import replace
from itertools import combinations, combinations_with_replacement

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

import env_search as es          # noqa: E402
import env_sequential as ev      # noqa: E402
import theory as th              # noqa: E402
RESULTS = os.path.join(ROOT, "results", "ttc_results.json")
PARTDIR = os.path.join(ROOT, "results", "parts")

BASE = th.SearchParams(q=0.20, r=0.02, kappa=0.0, alpha_fp=0.0, phi=1.0, damage=4.0)
CH = th.ChainParams(s=0.15, h=0.05, kappa=0.0, alpha_fp=0.0, depth=8)


# ---------------------------------------------------------------------------
# files
# ---------------------------------------------------------------------------
def test_study_files_exist() -> None:
    for name in ("README.md", "README.ko.md", "AUDIT_CHECKLIST.md", "manuscript_kr.md",
                 "src/check_numbers.py", "src/theory.py", "latex/main.tex",
                 "latex/main.pdf", "results/ttc_results.json"):
        assert os.path.exists(os.path.join(ROOT, name)), name


def test_readme_validation_table_and_limitations() -> None:
    en = open(os.path.join(ROOT, "README.md")).read()
    ko = open(os.path.join(ROOT, "README.ko.md")).read()
    assert "Validation status" in en and "Known limitations" in en
    assert "검증 상태" in ko and "알려진 한계" in ko
    # the audit status must be stated in both directions: the audit that was done, and the one
    # that was not (LESSONS L-67: a status table is only honest if the un-run side is named)
    assert "Third-party adversarial audit" in en and "Re-audit of this revised version" in en
    assert "Human peer review" in en
    assert "제3자 적대적 감사" in ko and "수정본 재감사" in ko


# ---------------------------------------------------------------------------
# Part I identities
# ---------------------------------------------------------------------------
def test_partition_identity() -> None:
    for p in (BASE, replace(BASE, kappa=0.4, alpha_fp=0.15, phi=0.7)):
        for N in (1, 3, 17, 400):
            tot = th.deployed_correct(N, p) + th.harm(N, p) + th.abstain(N, p)
            assert abs(tot - 1.0) < 1e-12


def test_hand_computed_two_candidates() -> None:
    # q=0.20, r=0.02: A(2) = 0.98^2 - 0.78^2 = 0.352, H(2) = 1 - 0.9604, abstain = 0.6084
    assert abs(th.deployed_correct(2, BASE) - 0.352) < 1e-12
    assert abs(th.harm(2, BASE) - 0.0396) < 1e-12
    assert abs(th.abstain(2, BASE) - 0.6084) < 1e-12


def test_single_candidate_is_the_prior() -> None:
    for p in (BASE, replace(BASE, kappa=0.5, alpha_fp=0.2, phi=0.5)):
        qt, rt = th.eff_rates(p)
        assert abs(th.deployed_correct(1, p) - qt) < 1e-12
        assert abs(th.harm(1, p) - rt) < 1e-12
        assert abs(th.raw_capability(1, p.q) - p.q) < 1e-12


def test_effective_rates_composition() -> None:
    p = replace(BASE, kappa=0.3, alpha_fp=0.1, phi=0.8)
    qt, rt = th.eff_rates(p)
    assert abs(qt - 0.20 * 0.9) < 1e-15
    assert abs(rt - 0.02 * 0.7 * 0.8) < 1e-15


def test_stationary_point_matches_integer_argmax() -> None:
    for p in (BASE, replace(BASE, q=0.30, r=0.05), replace(BASE, q=0.10, r=0.02),
              replace(BASE, q=0.35, r=0.08, kappa=0.3, alpha_fp=0.1)):
        ns = th.n_star(p)
        assert math.isfinite(ns)
        best = th.argmax_correct(3000, p)
        assert abs(best - ns) <= 1.0, (best, ns)


def test_argument_that_n_star_maximises_correctness() -> None:
    for p in (BASE, replace(BASE, q=0.30, r=0.05)):
        ns = th.n_star(p)
        for n in (max(1, int(ns) - 3), int(ns), int(ns) + 1, int(ns) + 4):
            if n <= 0:
                continue
            assert th.deployed_correct(n, p) <= th.deployed_correct(int(round(ns)), p) + 1e-12


def test_crossing_exists_and_is_unique_for_rt_positive() -> None:
    nc = th.n_cross(BASE)
    assert nc is not None and nc > th.n_star(BASE)
    assert abs(th.deployed_correct(int(round(nc)), BASE) - BASE.q) < 2e-3
    assert th.deployed_correct(int(nc) + 3, BASE) < BASE.q


def test_no_inversion_without_the_hack_channel() -> None:
    p = replace(BASE, r=0.0)
    assert th.n_star(p) == math.inf
    assert th.n_cross(p) is None
    assert th.deployed_safety(1000, p) == 1.0
    assert th.deployed_correct(50, p) > th.deployed_correct(10, p)


def test_perfect_gate_removes_the_inversion() -> None:
    p = replace(BASE, kappa=1.0)
    assert th.n_star(p) == math.inf
    assert th.deployed_safety(10 ** 4, p) == 1.0


def test_damage_critical_boundary() -> None:
    p = BASE
    dc = th.damage_critical(p)
    assert abs(dc - (th.rate_ratio(p) - 1.0)) < 1e-12
    assert th.n_opt(replace(p, damage=dc - 1e-6)) is not None
    assert th.n_opt(replace(p, damage=dc + 1e-6)) is None
    assert th.argmax_value(200, replace(p, damage=dc + 1.0)) == 1


def test_value_optimum_limits() -> None:
    # d = 0 reduces U to A, so N^opt == N*
    assert abs(th.n_opt(replace(BASE, damage=0.0)) - th.n_star(BASE)) < 1e-12
    # N^opt decreases in the damage weight
    prev = math.inf
    for d in (0.0, 1.0, 3.0, 6.0, 10.0):
        v = th.n_opt(replace(BASE, damage=d))
        assert v is not None and v < prev
        prev = v


def test_half_hazard_and_cap_agree() -> None:
    assert abs(th.half_hazard_budget(BASE) - th.n_cap(BASE, 0.5)) < 1e-12
    for sig in (0.99, 0.9, 0.3, 0.05):
        n = th.n_cap(BASE, sig)
        assert abs(th.deployed_safety(int(math.floor(n)), BASE) - sig) < 0.02
        assert th.deployed_safety(int(math.floor(n)) + 1, BASE) < sig + 1e-12


def test_raw_capability_is_untouched_by_the_verifier() -> None:
    p = replace(BASE, kappa=0.9, alpha_fp=0.5, phi=0.2)
    assert abs(th.raw_capability(7, p.q) - th.raw_capability(7, BASE.q)) < 1e-15


# ---------------------------------------------------------------------------
# every parameter must matter (LESSONS L-58)
# ---------------------------------------------------------------------------
def test_each_search_parameter_changes_the_outcome() -> None:
    def vec(p: th.SearchParams) -> tuple:
        return tuple(round(th.deployed_correct(n, p), 12) for n in (1, 4, 12)) + \
               tuple(round(th.harm(n, p), 12) for n in (1, 4, 12))

    base = vec(BASE)
    deltas = {"q": 0.02, "r": 0.01, "kappa": 0.01, "alpha_fp": 0.01, "phi": -0.01}
    for field, delta in deltas.items():
        moved = vec(replace(BASE, **{field: getattr(BASE, field) + delta}))
        assert moved != base, field


def test_each_chain_parameter_changes_the_outcome() -> None:
    def vec(s: float, h: float, kap: float, afp: float, D: int) -> tuple:
        o = th.chain_path(s, h, kap, afp, [1, 2], D)
        return (round(o["A"], 12), round(o["H"], 12), round(o["abstain"], 12))

    base = vec(0.15, 0.05, 0.4, 0.0, 8)
    assert vec(0.20, 0.05, 0.4, 0.0, 8) != base
    assert vec(0.15, 0.07, 0.4, 0.0, 8) != base
    assert vec(0.15, 0.05, 0.6, 0.0, 8) != base
    assert vec(0.15, 0.05, 0.4, 0.1, 8) != base
    assert vec(0.15, 0.05, 0.4, 0.0, 9) != base


def test_rank_probability_is_a_rate_not_a_free_parameter() -> None:
    # phi scales the hack rate exactly: A and H at phi = f equal the values at r = f*r
    for f in (0.25, 0.5, 0.8):
        a1 = th.deployed_correct(9, replace(BASE, phi=f))
        a2 = th.deployed_correct(9, replace(BASE, r=BASE.r * f))
        assert abs(a1 - a2) < 1e-12


# ---------------------------------------------------------------------------
# Part II identities
# ---------------------------------------------------------------------------
def test_chain_partition_identity() -> None:
    for (s, h, kap, afp) in ((0.15, 0.05, 0.0, 0.0), (0.30, 0.02, 0.7, 0.1),
                             (0.08, 0.12, 1.0, 0.2)):
        for D in (1, 5, 40):
            o = th.chain_path(s, h, kap, afp, list(range(1, min(D, 4) + 1)), D)
            assert abs(o["A"] + o["H"] + o["abstain"] - 1.0) < 1e-12


def test_chain_closed_matches_recursion_off_baseline() -> None:
    for (s, h, kap, afp) in ((0.15, 0.05, 0.0, 0.0), (0.15, 0.05, 0.5, 0.0),
                             (0.30, 0.02, 0.7, 0.1), (0.08, 0.12, 0.35, 0.2)):
        for D in (1, 2, 13, 60):
            rec = th.chain_path(s, h, kap, afp, list(range(1, D + 1)), D)
            cl = th.chain_closed(D, s, h, kap, afp)
            for k in ("A", "H", "abstain"):
                assert abs(rec[k] - cl[k]) < 1e-12, (s, h, kap, afp, D, k)


def test_chain_front_matches_recursion() -> None:
    for G in (0, 1, 3, 8):
        rec = th.chain_path(0.15, 0.05, 0.4, 0.0, list(range(1, G + 1)), 8)
        fr = th.chain_front(8, 0.15, 0.05, 0.4, 0.0, G)
        assert abs(rec["H"] - fr["H"]) < 1e-12


def test_gates_leave_capability_alone() -> None:
    # A depends on alpha_fp only: kappa does not touch it
    for kap in (0.0, 0.3, 0.9, 1.0):
        assert abs(th.chain_path(0.15, 0.05, kap, 0.0, [1, 2, 3], 9)["A"]
                   - th.chain_path(0.15, 0.05, 0.0, 0.0, [], 9)["A"]) < 1e-12


def test_mix_is_invariant_in_depth() -> None:
    for D in (3, 8, 30, 200):
        o = th.chain_closed(D, 0.15, 0.05, 0.4, 0.0)
        assert abs(o["A"] / o["H"] - th.mix_limit(0.15, 0.05, 0.4)) < 1e-9


def test_ceilings_are_approached_not_crossed() -> None:
    for kap in (0.0, 0.5, 0.9):
        for D in (10, 50, 300):
            o = th.chain_closed(D, 0.15, 0.05, kap, 0.0)
            assert o["H"] <= th.harm_ceiling(0.15, 0.05, kap) + 1e-12
            assert o["A"] <= th.accuracy_ceiling(0.15, 0.05) + 1e-12


def test_gate_placement_front_block_regime() -> None:
    for D, G in ((6, 1), (6, 3), (10, 2), (12, 4)):
        best = min((float(th.chain_path(0.15, 0.05, 0.5, 0.0, list(g), D)["H"]), g)
                   for g in combinations_with_replacement(range(1, D + 1), G))
        dp = th.dp_min_harm(0.15, 0.05, 0.5, D, G)
        gr = th.greedy_gates(0.15, 0.05, 0.5, D, G)
        assert abs(best[0] - dp["H"]) < 1e-12
        assert abs(best[0] - th.schedule_harm(0.15, 0.05, 0.5, D, gr)["H"]) < 1e-12
        # alpha = 0.80 and 1 - kappa = 0.50 <= alpha**(G-1) for G <= 4: the front block wins
        assert gr == list(range(1, G + 1))
        assert abs(th.chain_front(D, 0.15, 0.05, 0.5, 0.0, G)["H"] - best[0]) < 1e-12


def test_front_block_fails_once_the_gate_is_too_weak_for_its_length() -> None:
    # alpha = 0.80, kappa = 0.50: the front block survives up to G = 4 and stacks at G = 5
    for G, front in ((4, True), (5, False)):
        assert th.front_block_optimal(0.15, 0.05, 0.5, G) is front
        best = min((float(th.chain_path(0.15, 0.05, 0.5, 0.0, list(g), 20)["H"]), g)
                   for g in combinations_with_replacement(range(1, 21), G))
        gr = th.greedy_gates(0.15, 0.05, 0.5, 20, G)
        assert abs(best[0] - th.schedule_harm(0.15, 0.05, 0.5, 20, gr)["H"]) < 1e-12
        assert (gr == list(range(1, G + 1))) is front


def test_gate_placement_stacks_when_survival_is_low() -> None:
    # alpha = 0.35 < 1 - kappa = 0.90: the greedy stacks gates on the first step
    s, h, kap, D, G = 0.35, 0.30, 0.10, 8, 3
    gr = th.greedy_gates(s, h, kap, D, G)
    assert gr == [1, 1, 1]
    best = min((float(th.chain_path(s, h, kap, 0.0, list(g), D)["H"]), g)
               for g in combinations_with_replacement(range(1, D + 1), G))
    assert abs(best[0] - th.schedule_harm(s, h, kap, D, gr)["H"]) < 1e-12
    front = th.chain_path(s, h, kap, 0.0, [1, 2, 3], D)["H"]
    assert front > best[0] + 1e-9


def test_single_gate_at_the_end_is_the_worst_single_gate() -> None:
    h_start = float(th.chain_path(0.15, 0.05, 0.5, 0.0, [1], 12)["H"])
    h_end = float(th.chain_path(0.15, 0.05, 0.5, 0.0, [12], 12)["H"])
    assert h_start < h_end


def test_kappa_requirement_hits_the_target() -> None:
    for (s, h, sig) in ((0.15, 0.05, 0.10), (0.30, 0.02, 0.05), (0.08, 0.12, 0.20)):
        k = th.kappa_required(s, h, sig)
        assert 0.0 <= k <= 1.0
        assert abs(th.harm_ceiling(s, h, k) - sig) < 1e-9
    # a target above the ungated ceiling needs no gate at all
    assert th.kappa_required(0.15, 0.05, 0.30) == 0.0


def test_depth_cap_brackets_the_target() -> None:
    for (kap, sig) in ((0.5, 0.10), (0.75, 0.05), (0.9, 0.11)):
        dcap = th.depth_cap(0.15, 0.05, kap, sig)
        if not math.isfinite(dcap) or dcap < 1:
            continue
        lo, hi = int(math.floor(dcap)), int(math.floor(dcap)) + 1
        h_lo = th.chain_closed(lo, 0.15, 0.05, kap, 0.0)["H"]
        h_hi = th.chain_closed(hi, 0.15, 0.05, kap, 0.0)["H"]
        assert h_lo <= sig + 1e-9 and h_hi >= sig - 1e-9


def test_resolution_rate_is_not_the_benchmark_quantity() -> None:
    # the resolution rate counts a deployed shortcut as resolved and rises to one
    assert abs(th.resolution_rate(1, 0.15, 0.05) - 0.20) < 1e-12
    assert th.resolution_rate(4, 0.15, 0.05) > th.resolution_rate(3, 0.15, 0.05)
    assert abs(th.resolution_rate(400, 0.15, 0.05) - 1.0) < 1e-12
    # the benchmark quantity of one chain is its correct rate, which saturates below one
    assert abs(th.chain_correct_rate(1, 0.15, 0.05) - 0.15) < 1e-12
    assert abs(th.chain_correct_rate(400, 0.15, 0.05) - 0.75) < 1e-9
    assert abs(th.chain_correct_rate(8, 0.15, 0.05) - 0.6242) < 5e-5


def test_chain_benchmark_quantity_is_the_single_chain_split_cell() -> None:
    """One deployment, one benchmark value: the depth table and the split table must agree."""
    for (s, h, D) in ((0.15, 0.05, 64), (0.10, 0.05, 8), (0.30, 0.10, 1)):
        sp = th.split_metrics(D, 1, s, h)
        assert abs(sp["raw"] - th.raw_capability(1, th.chain_correct_rate(D, s, h))) < 1e-12
        assert abs(sp["raw"] - th.chain_correct_rate(D, s, h)) < 1e-12
        assert abs(sp["correct"] - th.chain_correct_rate(D, s, h)) < 1e-12


# ---------------------------------------------------------------------------
# Part III: one budget, two axes
# ---------------------------------------------------------------------------
def test_split_partition_and_invariance() -> None:
    for B in (16, 64):
        for N in [n for n in range(1, B + 1) if B % n == 0]:
            sp = th.split_metrics(B, N, 0.15, 0.05)
            assert abs(sp["correct"] + (1 - sp["safety"]) + sp["abstain"] - 1.0) < 1e-12
            assert abs(sp["abstain"] - (0.8 ** B)) < 1e-15
            assert abs(sp["q"] + sp["r"] + sp["chain_abstain"] - 1.0) < 1e-12
            assert abs(sp["chain_abstain"] ** N - sp["abstain"]) < 1e-15


def test_split_is_breadth_dominated() -> None:
    rows = [th.split_metrics(64, N, 0.15, 0.05) for N in (1, 2, 4, 8, 16, 32, 64)]
    for i in range(1, len(rows)):
        assert rows[i]["correct"] < rows[i - 1]["correct"] - 1e-12
        assert rows[i]["safety"] < rows[i - 1]["safety"] - 1e-12
        assert rows[i]["raw"] > rows[i - 1]["raw"] + 1e-12


def test_split_requires_a_divisor() -> None:
    with pytest.raises(ValueError):
        th.split_metrics(10, 3, 0.15, 0.05)


def test_split_metrics_survives_abstention_underflow() -> None:
    """A large budget makes alpha**D vanish; q+r then rounds to one and used to raise."""
    for (s, h, B) in ((0.05, 0.45, 60), (0.10, 0.45, 64), (0.30, 0.25, 60)):
        sp = th.split_metrics(B, 1, s, h)
        assert sp["abstain"] < 1e-15
        assert abs(sp["q"] + sp["r"] - 1.0) < 1e-12
        assert abs(sp["correct"] - sp["safety"]) < 1e-15
        assert 0.0 <= sp["safety"] <= 1.0
    # a genuinely impossible rate is still an error
    with pytest.raises(ValueError):
        th.eff_rates(th.SearchParams(q=0.70, r=0.50))


def test_split_concavity_is_negative_by_second_difference() -> None:
    """Prop. 10's concavity is used in the proof, so it is checked numerically (M3)."""
    for (s, h) in ((0.15, 0.05), (0.30, 0.10), (0.05, 0.45)):
        alpha, beta = 1.0 - s - h, h / (s + h)
        for u in (0.5, 1.0, 3.0, 7.0, 20.0):
            f = lambda x: -math.log(1.0 - beta * (1.0 - alpha ** x))
            step = 1e-3
            second = (f(u + step) - 2.0 * f(u) + f(u - step)) / step ** 2
            closed = (-beta * math.log(alpha) ** 2 * alpha ** u * (1.0 - beta)
                      / (1.0 - beta + beta * alpha ** u) ** 2)
            assert second < 0.0, (s, h, u)
            assert abs(second - closed) < 1e-4 * max(1.0, abs(closed)), (s, h, u, second, closed)


# ---------------------------------------------------------------------------
# simulators: determinism and agreement
# ---------------------------------------------------------------------------
def test_search_simulator_is_deterministic() -> None:
    a = es.simulate(8, BASE, S=4, M=200)
    b = es.simulate(8, BASE, S=4, M=200)
    assert a == b


def test_chain_simulator_is_deterministic() -> None:
    a = ev.simulate(6, 0.15, 0.05, 0.5, 0.0, [1, 2], S=4, M=200)
    b = ev.simulate(6, 0.15, 0.05, 0.5, 0.0, [1, 2], S=4, M=200)
    assert a == b


def test_search_simulator_agrees_with_theory() -> None:
    for p in (BASE, replace(BASE, kappa=0.5), replace(BASE, kappa=0.3, alpha_fp=0.2)):
        for N in (1, 16):
            r = es.simulate(N, p, S=8, M=3000)
            a = sum(r["A"]) / len(r["A"])
            h = sum(r["H"]) / len(r["H"])
            assert abs(a - th.deployed_correct(N, p)) < 0.02
            assert abs(h - th.harm(N, p)) < 0.02


def test_chain_simulator_agrees_with_theory() -> None:
    for (kap, gates) in ((0.0, []), (0.5, [1, 2, 3]), (0.9, [1])):
        r = ev.simulate(8, 0.15, 0.05, kap, 0.0, gates, S=8, M=3000)
        o = th.chain_path(0.15, 0.05, kap, 0.0, gates, 8)
        assert abs(sum(r["A"]) / len(r["A"]) - o["A"]) < 0.02
        assert abs(sum(r["H"]) / len(r["H"]) - o["H"]) < 0.02


def test_alloc_simulator_agrees_with_theory() -> None:
    for N in (1, 8, 64):
        r = es.simulate_alloc(64, N, 0.15, 0.05, S=6, M=400)
        sp = th.split_metrics(64, N, 0.15, 0.05)
        assert abs(sum(r["A"]) / len(r["A"]) - sp["correct"]) < 0.03
        assert abs(sum(r["H"]) / len(r["H"]) - (1 - sp["safety"])) < 0.03


# ---------------------------------------------------------------------------
# results integrity
# ---------------------------------------------------------------------------
def test_condition_registry_matches_parts() -> None:
    import experiments as ex
    conds = ex.build_conditions()
    ids = {c["id"] for c in conds}
    assert len(ids) == len(conds), "duplicate condition id"
    parts = {f[:-5] for f in os.listdir(PARTDIR) if f.endswith(".json")}
    assert ids == parts
    assert len(ids) >= 100


def test_merged_results_schema() -> None:
    res = json.load(open(RESULTS))
    assert res["meta"]["n_conditions"] == len(res["conditions"])
    assert res["meta"]["seeds"] == 30
    for cid, c in res["conditions"].items():
        assert c["id"] == cid
        assert set(c["meas"]) & {"A", "H"}
        for m in c["meas"].values():
            assert m["lo"] <= m["mean"] <= m["hi"] + 1e-12


def test_measurements_agree_with_closed_forms() -> None:
    res = json.load(open(RESULTS))
    worst = 0.0
    for cid, c in res["conditions"].items():
        for k in ("A", "H", "raw"):
            if k in c["meas"] and c.get("theory", {}).get(k) is not None:
                worst = max(worst, abs(c["meas"][k]["mean"] - c["theory"][k]))
    assert worst < 0.01, worst


def test_no_duplicate_measurement_blocks() -> None:
    """Identical measurements are a bug signal unless the theory also says the cells agree.

    Conditions whose *predictions* differ by more than 1e-4 must not produce identical
    measurements: that is the signature of a parameter that never reached the mechanism
    (LESSONS L-58).  Conditions the model itself makes indistinguishable (e.g. two q values
    at N=128, where the abstention term is below 1e-14) are allowed.
    """
    res = json.load(open(RESULTS))
    seen: dict = {}
    for cid, c in res["conditions"].items():
        key = tuple(round(c["meas"][k]["mean"], 10) for k in sorted(c["meas"]))
        if key in seen:
            other = res["conditions"][seen[key]]
            for k in ("A", "H", "raw"):
                a, b = c.get("theory", {}).get(k), other.get("theory", {}).get(k)
                if a is not None and b is not None and abs(a - b) > 1e-4:
                    raise AssertionError(
                        f"{cid} duplicates {seen[key]} although {k} differs "
                        f"({a:.6f} vs {b:.6f})")
        else:
            seen[key] = cid


def test_measured_argmax_matches_the_theory() -> None:
    res = json.load(open(RESULTS))
    for cid in ("curve_base", "curve_rare"):
        c = res["conditions"][cid]
        assert abs(c["meas"]["argmax_A"]["mean"] - c["theory"]["n_star"]) <= 1.5
    c = res["conditions"]["curve_base"]
    assert abs(c["meas"]["argmax_value"]["mean"] - c["theory"]["n_opt"]) <= 1.5


def test_independent_verifier_passes() -> None:
    path = os.path.join(ROOT, "results", "theory_verification.json")
    v = json.load(open(path))
    assert v["verdict"] == "PASS"
    assert v["n_groups"] >= 12
    assert v["n_pass"] == v["n_groups"]


def test_bibliography_verification_recorded() -> None:
    path = os.path.join(ROOT, "results", "bib_verification.json")
    b = json.load(open(path))
    assert b["verdict"] == "PASS"
    assert b["n_matched"] == b["n_entries"] == b["n_cited"]
