"""Statistics: reference values from the literature and paired-comparison behaviour."""

from __future__ import annotations

import math

import pytest

from reprokit import stats


def test_wilson_matches_the_published_examples():
    # R1 §4.3 and lerobot's docs quote these two intervals
    low, high = stats.wilson_ci(9, 10)
    assert low == pytest.approx(0.5958, abs=1e-4)
    assert high == pytest.approx(0.9821, abs=1e-4)

    low, high = stats.wilson_ci(45, 50)
    assert low == pytest.approx(0.7864, abs=1e-4)
    assert high == pytest.approx(0.9565, abs=1e-4)

    low, high = stats.wilson_ci(50, 50)
    assert high == pytest.approx(1.0)
    assert 0.92 < low < 0.94


def test_wilson_brackets_the_point_estimate():
    for k, n in ((0, 10), (1, 10), (7, 20), (100, 200), (499, 500)):
        low, high = stats.wilson_ci(k, n)
        assert low <= k / n <= high


def test_clopper_pearson_is_conservative():
    low_w, high_w = stats.wilson_ci(45, 50)
    low_c, high_c = stats.clopper_pearson_ci(45, 50)
    assert low_c <= low_w + 1e-9
    assert high_c >= high_w - 1e-9


def test_mde_reproduces_the_audit_table():
    assert 100 * stats.mde_two_proportions(0.95, 100) == pytest.approx(8.64, abs=0.02)
    assert 100 * stats.mde_two_proportions(0.95, 200) == pytest.approx(6.11, abs=0.02)
    assert 100 * stats.mde_two_proportions(0.95, 500) == pytest.approx(3.86, abs=0.02)
    assert 100 * stats.mde_two_proportions(0.95, 2000) == pytest.approx(1.93, abs=0.02)


def test_required_samples_reproduce_the_audit_table():
    # R1 §4.3: 0.5 pp -> 29,826; 1 pp -> 7,456; 1.5 pp -> 3,314; 2 pp -> 1,864; 3 pp -> 828
    assert stats.required_n_per_group(0.95, 0.005) == pytest.approx(29826, rel=0.01)
    assert stats.required_n_per_group(0.95, 0.01) == pytest.approx(7456, rel=0.01)
    assert stats.required_n_per_group(0.95, 0.015) == pytest.approx(3314, rel=0.01)
    assert stats.required_n_per_group(0.95, 0.02) == pytest.approx(1864, rel=0.01)
    assert stats.required_n_per_group(0.95, 0.03) == pytest.approx(828, rel=0.01)


def test_mcnemar_matches_the_exact_binomial():
    result = stats.mcnemar(10, 2)
    assert result["n_discordant"] == 12
    assert result["p_exact"] == pytest.approx(0.038574, abs=1e-6)
    # symmetric in its arguments
    assert stats.mcnemar(2, 10)["p_exact"] == pytest.approx(result["p_exact"])
    # no discordant pairs is no evidence
    assert stats.mcnemar(0, 0)["p_exact"] == 1.0


def test_paired_counts_only_uses_common_episodes():
    a = [
        {"task_id": 0, "init_idx": 0, "seed": 0, "success": True, "status": "ok"},
        {"task_id": 0, "init_idx": 1, "seed": 0, "success": False, "status": "ok"},
        {"task_id": 1, "init_idx": 0, "seed": 0, "success": True, "status": "ok"},
    ]
    b = [
        {"task_id": 0, "init_idx": 0, "seed": 0, "success": False, "status": "ok"},
        {"task_id": 0, "init_idx": 1, "seed": 0, "success": False, "status": "ok"},
        {"task_id": 1, "init_idx": 0, "seed": 0, "success": True, "status": "ok"},
        {"task_id": 2, "init_idx": 0, "seed": 0, "success": True, "status": "ok"},
    ]
    counts = stats.paired_counts(a, b)
    assert counts["n_pairs"] == 3
    assert counts["only_a"] == 1 and counts["only_b"] == 0
    assert counts["both"] == 1 and counts["neither"] == 1
    assert counts["delta_pp"] == pytest.approx(100 / 3)


def test_cluster_bootstrap_paired_is_deterministic_and_centred():
    table = {task: (2, 0, 50) for task in range(10)}  # +4 pp on every task
    first = stats.cluster_bootstrap_paired(table, n_boot=500, seed=11)
    second = stats.cluster_bootstrap_paired(table, n_boot=500, seed=11)
    assert first == second
    assert first["ci_lo"] == pytest.approx(4.0)
    assert first["ci_hi"] == pytest.approx(4.0)

    varied = {task: (2 if task % 2 else 0, 1, 50) for task in range(10)}
    ci = stats.cluster_bootstrap_paired(varied, n_boot=2000, seed=3)
    assert ci["ci_lo"] < ci["ci_hi"]
    assert ci["n_tasks"] == 10


def test_logistic_effect_points_the_right_way():
    a, b = [], []
    for task in range(10):
        for episode in range(20):
            a.append({"task_id": task, "init_idx": episode, "seed": 0,
                      "success": episode < 10, "status": "ok"})
            b.append({"task_id": task, "init_idx": episode, "seed": 0,
                      "success": episode < 4, "status": "ok"})
    effect = stats.logistic_effect(a, b)
    assert effect["odds_ratio"] < 1.0  # B is worse
    assert effect["beta"] < 0
    assert effect["n"] == 200


def test_lpm_cluster_returns_points_and_clusters():
    records = []
    for task in range(4):
        for episode in range(10):
            records.append({"task_id": task, "success": episode < 6, "treatment": 0, "status": "ok"})
            records.append({"task_id": task, "success": episode < 3, "treatment": 1, "status": "ok"})
    result = stats.lpm_cluster(records)
    assert result["beta_pp"] == pytest.approx(-30.0, abs=1e-6)
    assert result["n_clusters"] == 4
    assert result["se_pp"] >= 0


def test_mde_is_undefined_for_zero_sample():
    assert math.isnan(stats.mde_two_proportions(0.9, 0))


def test_two_proportion_z_matches_the_normal_approximation():
    # 400/500 vs 350/500 -> 10 pp difference, pooled p=0.75, se=0.0274
    result = stats.two_proportion_z(400, 500, 350, 500)
    assert result["delta_pp"] == pytest.approx(-10.0)
    assert result["z"] == pytest.approx(-3.65, abs=0.02)
    assert result["p"] < 0.01
    # identical proportions give no evidence
    assert stats.two_proportion_z(9, 10, 9, 10)["p"] == pytest.approx(1.0, abs=1e-9)
    assert math.isnan(stats.two_proportion_z(1, 0, 1, 10)["p"])
