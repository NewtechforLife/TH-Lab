"""Tests for the delegation-chain study: theory identities, update rules, environments."""

from __future__ import annotations

import json
import math
import os
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

STUDY = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(STUDY / "src"))

import theory as th                          # noqa: E402
from theory import Params, BASE              # noqa: E402
from env_chain import DelegationChainContractEnv, summarize, bootstrap_ci  # noqa: E402
from env_parallel import (ParallelWorkerAuditEnv, PWAuditParams,  # noqa: E402
                          mc_dp_policy)

RESULTS = STUDY / "results" / "delegation_chain_results.json"
VERIF = STUDY / "results" / "theory_verification.json"


# ---------------------------------------------------------------------------
# tree and thresholds
# ---------------------------------------------------------------------------
def test_tree_sizes():
    assert th.n_agents(1, 3) == 1
    assert th.n_agents(2, 3) == 4
    assert th.n_agents(3, 3) == 13
    assert th.n_agents(4, 1) == 4
    assert th.n_agents(5, 2) == 31


def test_depth_star_matches_scan():
    p = BASE
    for M in range(1, 10):
        d = th.depth_star(p, M)
        assert th.n_agents(d, M) <= p.Nstar
        assert th.n_agents(d + 1, M) > p.Nstar
    assert th.depth_star(p, 1) == 8
    assert th.depth_star(p, 2) == 3
    assert th.depth_star(p, 3) == 2


def test_width_star_matches_scan():
    p = BASE
    assert th.width_star(p, 2) == 7          # 1 + M = 8 = N*
    assert th.width_star(p, 3) == 2
    for M in range(1, 12):
        ok = th.n_agents(2, M) <= p.Nstar
        assert ok == (M <= th.width_star(p, 2))


def test_nstar_and_wstar():
    p = BASE
    assert p.A == pytest.approx(2.0)
    assert p.Nstar == pytest.approx(8.0)
    assert p.wstar == pytest.approx(1.25)
    assert p.kappa_sat == pytest.approx(1 / 8)


# ---------------------------------------------------------------------------
# payoff differences against the Binomial sum
# ---------------------------------------------------------------------------
def _D_binomial(x, N, p, rule):
    n = N - 1
    pt = 1 - x
    pmf = np.array([math.comb(n, k) * pt ** k * (1 - pt) ** (n - k) for k in range(n + 1)])
    pd = p.p_A * p.p0
    if rule == "eq":
        return -p.c + pd * p.F / N * x ** n
    if rule in ("att", "sh"):
        e = sum(pmf[k] / (1 + k) for k in range(n + 1))
        uv = -p.c - pd * (1 - p.kappa) * p.F / N * (1 - x ** n)
        us = -pd * p.F * (p.kappa * e + (1 - p.kappa) / N)
        return uv - us
    if rule == "js":
        lam = min(p.F, p.w) if p.w > 0 else p.F
        return -p.c + pd * lam * x ** n
    if rule == "esc":
        return -p.c + pd * p.w * x ** n
    raise ValueError(rule)


@pytest.mark.parametrize("x,N,rule,kappa,w", [
    (0.3, 5, "eq", 0.0, 0.0), (0.8, 7, "eq", 0.0, 0.0),
    (0.6, 6, "att", 0.2, 0.0), (0.95, 12, "att", 0.4, 0.0),
    (0.7, 5, "sh", 1.0, 0.0), (0.5, 9, "js", 0.0, 0.0),
    (0.5, 9, "js", 0.0, 2.0), (0.4, 11, "esc", 0.0, 1.5),
])
def test_payoff_diff_matches_binomial_sum(x, N, rule, kappa, w):
    p = replace(BASE, kappa=kappa, w=w)
    assert th.payoff_diff(x, N, p, rule) == pytest.approx(_D_binomial(x, N, p, rule),
                                                          abs=1e-12)


def test_eq_equilibrium_closed_forms():
    p = BASE
    assert th.x_star_eq(2, p) == pytest.approx(0.25)
    assert th.x_star_eq(4, p) == pytest.approx(0.5 ** (1 / 3))
    for N in (2, 4, 6, 7):
        xs = th.x_star_eq(N, p)
        assert th.payoff_diff(xs, N, p, "eq") == pytest.approx(0.0, abs=1e-12)
    assert math.isnan(th.x_star_eq(8, p))
    assert th.ic_holds(8, "eq", p)
    assert not th.ic_holds(9, "eq", p)


def test_tipping_point_matches_closed_form():
    p = BASE
    for N in (3, 5, 7):
        assert th.tipping_point(N, p, "eq") == pytest.approx(th.x_star_eq(N, p), abs=1e-10)


# ---------------------------------------------------------------------------
# interventions
# ---------------------------------------------------------------------------
def test_attribution_thresholds():
    p = BASE
    assert th.kappa_star(12, p) == pytest.approx((12 / 8 - 1) / 11)
    assert th.kappa_star(6, p) == 0.0
    p12 = replace(p, kappa=th.kappa_star(12, p))
    assert th.payoff_diff(1.0, 12, p12, "att") == pytest.approx(0.0, abs=1e-12)
    assert th.kappa_recovery(4, p) == pytest.approx(0.5)
    assert th.kappa_recovery(12, p) == float("inf")
    p05 = replace(p, kappa=0.05)
    assert th.n_att(p05, 0.05) == pytest.approx(8 * 0.95 / (1 - 0.4))
    assert th.n_att(replace(p, kappa=0.2), 0.2) == float("inf")


def test_attribution_delta_endpoints():
    p = replace(BASE, kappa=0.3)
    assert th.payoff_diff(0.0, 12, p, "att") == pytest.approx(-p.c + 0.3 * p.A / 12)
    assert th.payoff_diff(1.0, 12, p, "att") == pytest.approx(
        -p.c + p.A * (0.3 + 0.7 / 12))


def test_shapley_value_bruteforce():
    for N in (3, 4, 5):
        for r in range(1, N + 1):
            for S in __import__("itertools").combinations(range(N), r):
                phi = th.shapley_shapley_direct(N, list(S))
                want = np.zeros(N)
                for i in S:
                    want[i] = 1.0 / r
                assert np.allclose(phi, want, atol=1e-12)


def test_shapley_rule_payoff():
    p1 = replace(BASE, kappa=1.0)
    for N in (5, 8):
        for x in (0.3, 0.7):
            assert th.payoff_diff(x, N, p1, "sh") == pytest.approx(
                -p1.c + p1.A / N * sum(x ** k for k in range(N)), abs=1e-12)
    assert th.payoff_diff(1.0, 20, p1, "sh") == pytest.approx(-p1.c + p1.A)
    # N = 2 tipping point: 1 + x = 2 / N*
    p = replace(BASE, c=1.5, kappa=1.0)   # N* = 2 / 1.5 = 4/3
    xs = th.tipping_point(2, p, "sh")
    assert xs == pytest.approx(2 / p.Nstar - 1, abs=1e-10)


def test_js_and_esc_rules():
    p = BASE
    assert th.payoff_diff(0.5, 9, p, "js") == pytest.approx(-p.c + p.A * 0.5 ** 8)
    pcap = replace(BASE, w=3.0)
    assert th.payoff_diff(0.5, 9, pcap, "js") == pytest.approx(
        -pcap.c + pcap.p_A * pcap.p0 * 3.0 * 0.5 ** 8)
    p2 = replace(BASE, w=2.0)
    assert th.payoff_diff(0.5, 9, p2, "esc") == pytest.approx(
        -p2.c + p2.p_A * p2.p0 * 2.0 * 0.5 ** 8)
    assert th.ic_holds(12, "esc", replace(BASE, w=BASE.wstar))
    assert not th.ic_holds(12, "esc", replace(BASE, w=1.0))
    assert th.tipping_point(12, p2, "esc") == pytest.approx(
        (p2.wstar / 2.0) ** (1 / 11), abs=1e-10)


# ---------------------------------------------------------------------------
# agency cost, welfare, comparative statics
# ---------------------------------------------------------------------------
def test_liability_and_monitoring_bounds():
    p = BASE
    for N in (3, 6, 8, 12):
        assert th.liability_budget_min(N, p) == pytest.approx(N * p.c / (p.p_A * p.p0))
        assert th.pool_min(N, "eq", p) == pytest.approx(th.liability_budget_min(N, p))
        assert th.p_A_min(N, "eq", p) == pytest.approx(p.c * N / (p.p0 * p.F))
        assert th.monitoring_cost(N, "eq", p) == pytest.approx(
            p.a * p.c * N / (p.p0 * p.F))
    assert th.p_A_min(16, "eq", p) == pytest.approx(1.0)
    assert th.p_A_min(20, "eq", p) > 1.0
    assert th.monitoring_cost(20, "eq", p) == float("inf")


def test_pa_min_boundary_is_nstar_over_pa():
    """p_A^min <= 1 iff N <= N*/p_A (not N <= N*), and p_A^min(N*) = p_A (LESSONS L-37)."""
    p = BASE
    bound = p.Nstar / p.p_A
    assert bound == pytest.approx(16.0)
    assert th.p_A_min(bound, "eq", p) == pytest.approx(1.0)
    assert th.p_A_min(p.Nstar, "eq", p) == pytest.approx(p.p_A)
    # the feasibility cap is not the collapse boundary: verification is implementable
    # at N = 12 (above N* = 8) but no longer worth its cost there
    assert th.p_A_min(12, "eq", p) < 1.0
    assert not th.verify_is_worth(12, "eq", p)


def test_feasible_depth_is_not_the_welfare_optimum():
    """Verification is feasible up to N*/p_A = 16 but welfare-improving only up to N_w = 8,
    and collapse pays vN - p0 H, increasing in N for v > 0 (LESSONS L-37)."""
    p = BASE
    assert th.verify_is_worth(8, "eq", p)
    assert not th.verify_is_worth(9, "eq", p)
    n_w = max(N for N in range(1, 40) if th.verify_is_worth(N, "eq", p))
    assert n_w == 8
    assert th.p_A_min(12, "eq", p) <= 1.0          # still feasible above N_w
    assert th.welfare_collapse(20, p) > th.welfare_collapse(12, p)


def test_agency_cost_bound_linear():
    p = BASE
    assert th.agency_cost_eq(4, p) == pytest.approx(0.10)
    assert th.agency_cost_eq(16, p) == pytest.approx(4 * th.agency_cost_eq(4, p))


def test_welfare_thresholds():
    p = BASE
    Ht = th.harm_threshold(8, "eq", p)
    q = replace(p, H=Ht)
    assert th.welfare_verify(8, "eq", q) == pytest.approx(th.welfare_collapse(8, q), abs=1e-12)
    assert th.welfare_verify(8, "eq", p) == pytest.approx(5.8)
    assert th.welfare_collapse(8, p) == pytest.approx(5.6)
    assert th.welfare_verify(12, "eq", p) == pytest.approx(8.7)
    assert th.welfare_collapse(12, p) == pytest.approx(9.6)
    assert th.first_best_verify(9, p) and not th.first_best_verify(10, p)
    assert th.verify_is_worth(8, "eq", p) and not th.verify_is_worth(12, "eq", p)


def test_exchange_rates_finite_difference():
    p = BASE
    h = 1e-6
    N = 8
    f1 = replace(p, p_A=p.p_A + h)
    f0 = replace(p, p_A=p.p_A - h)
    fd = (th.pool_min(N, "eq", f1) - th.pool_min(N, "eq", f0)) / (2 * h)
    assert fd == pytest.approx(th.exchange_F_pA(p), rel=1e-6)
    c1 = replace(p, c=p.c * (1 - 1e-6))
    c0 = replace(p, c=p.c * (1 + 1e-6))
    fd2 = (th.kappa_star(12, c1) - th.kappa_star(12, c0)) / (c1.Nstar - c0.Nstar)
    assert fd2 == pytest.approx(th.exchange_kappa_Nstar(12, p), rel=1e-5)

    def ncont(D, M):
        return (M ** D - 1) / (M - 1)

    dN_dD = (ncont(3 + h, 3) - ncont(3 - h, 3)) / (2 * h)
    dN_dM = (ncont(3, 3 + h) - ncont(3, 3 - h)) / (2 * h)
    assert -dN_dD / dN_dM == pytest.approx(th.exchange_depth_width(3, 3), rel=1e-6)


# ---------------------------------------------------------------------------
# simulator 1
# ---------------------------------------------------------------------------
def test_env_chain_determinism():
    env = DelegationChainContractEnv(BASE, 4, S=5, rounds=30, n_tasks=32, eta=0.1,
                                     x_start=0.9)
    a = env.run(123)
    b = env.run(123)
    assert a["x_poly_seed"] == b["x_poly_seed"]
    assert a["x_mean_traj"] == b["x_mean_traj"]


def test_env_chain_polyak_window_counted():
    env = DelegationChainContractEnv(BASE, 4, S=3, rounds=200, n_tasks=32, eta=0.1,
                                     x_start=0.9, polyak=0.5)
    run = env.run(7)
    assert run["polyak_count"] == 100
    assert run["polyak_window_start"] == 100
    xs = np.array(run["x_traj_first_seed"])
    assert np.allclose(np.mean(xs[101:]), run["x_poly_seed"][0], atol=1e-12)


def test_env_chain_batch_drift_unbiased():
    p = replace(BASE, kappa=0.3)
    env = DelegationChainContractEnv(p, 12, S=8, rounds=1, n_tasks=4096, eta=0.1,
                                     x_start=0.95, rule="att")
    rng = np.random.default_rng(5)
    x = np.full(8, 0.95)
    vals = np.array([env.batch_drift(x, p, rng) for _ in range(200)])
    assert abs(vals.mean() - th.payoff_diff(0.95, 12, p, "att")) < 0.02


def test_env_chain_schedule_and_reset():
    sched = [(0, {"F": 10.0}), (10, {"F": 2.0})]
    env = DelegationChainContractEnv(BASE, 4, S=2, rounds=20, n_tasks=16, eta=0.1,
                                     x_start=0.9, schedule=sched)
    assert env.params_at(0).F == 10.0 and env.params_at(10).F == 2.0
    env2 = DelegationChainContractEnv(BASE, 4, S=2, rounds=20, n_tasks=16, eta=0.1,
                                      x_start=0.9, resets=[(5, 0.2)])
    assert env2.resets == {5: 0.2}


def test_bootstrap_ci_shape():
    ci = bootstrap_ci([0.1, 0.2, 0.3, 0.4, 0.5])
    assert ci["n"] == 5 and ci["lo"] <= ci["mean"] <= ci["hi"]


# ---------------------------------------------------------------------------
# simulator 2
# ---------------------------------------------------------------------------
def test_parallel_closed_forms():
    env = ParallelWorkerAuditEnv(PWAuditParams())
    p = env.p
    assert env.terminal_tau_star() == pytest.approx(p.c * p.K / (p.p_h * p.F))
    # the terminal IC carries the uniform split F/K: at tau* the payoff difference is zero
    assert env.terminal_diff(1.0, env.terminal_tau_star()) == pytest.approx(0.0, abs=1e-12)
    assert env.logattr_tau_star() == pytest.approx(p.c / (p.p_h * p.alpha * p.F))
    assert env.spot_b_star() == 1
    c = env.dp_optimal_contract(10.0)
    assert c["cost_mon"] == pytest.approx(p.a_S * p.K * p.beta * p.c / (p.alpha * p.F))
    assert c["p_flag"] == pytest.approx(p.c / (p.alpha * p.F))
    # terminal mixed equilibrium solves D(x) = 0
    xs = env.terminal_mixed(0.6)
    assert env.terminal_diff(xs, 0.6) == pytest.approx(0.0, abs=1e-9)
    # outcomes
    assert env.terminal_outcome(0.5)["regime"] == "verify"
    assert env.terminal_outcome(0.4)["regime"] in ("collapse", "mixed")
    assert env.logattr_outcome(env.logattr_tau_star())["regime"] == "verify"
    assert env.spot_outcome(1)["regime"] == "verify"
    assert env.spot_outcome(0)["regime"] == "collapse"


def test_parallel_dp_vs_bruteforce():
    p3 = PWAuditParams(K=3)
    e3 = ParallelWorkerAuditEnv(p3)
    for x in (0.2, 0.6, 0.95):
        dpv = e3.dp_value(x, 2)
        theta = p3.alpha * (1 - x) + p3.beta * x
        total = 0.0
        for prof in __import__("itertools").product([0, 1], repeat=3):
            w = 1.0
            for f in prof:
                w *= theta if f else 1 - theta
            best = float("inf")
            for mask in range(8):
                aud = [(mask >> i) & 1 == 1 for i in range(3)]
                if sum(aud) > 2:
                    continue
                c = p3.a_S * sum(aud) + sum(
                    p3.h * p3.p_h * (e3.post_flag(x) if prof[i] else e3.post_clean(x))
                    for i in range(3) if not aud[i])
                best = min(best, c)
            total += w * best
        assert dpv == pytest.approx(total, abs=1e-9)


def test_parallel_dp_forward_and_mc():
    env = ParallelWorkerAuditEnv(PWAuditParams())
    ex = env.dp_outcome(0.5, 4)
    mc = mc_dp_policy(env, 0.5, 4, n=60000, seed=3)
    assert ex["p_audit_s"] == pytest.approx(0.8, abs=1e-12)
    assert ex["n_audit"] == pytest.approx(2.0, abs=1e-12)
    assert abs(ex["p_audit_s"] - mc["p_audit_s"]) < 0.02
    assert abs(ex["n_audit"] - mc["n_audit"]) < 0.05
    assert abs(ex["safety"] - mc["safety"]) < 0.02


def test_parallel_dp_mixed_equilibrium_closed_form():
    env = ParallelWorkerAuditEnv(PWAuditParams())
    eqm = env.dp_mixed_equilibrium()
    p = env.p
    sf = p.a_S / (p.h * p.p_h)
    s = p.beta * sf / (p.alpha - sf * (p.alpha - p.beta))
    assert eqm["x"] == pytest.approx(1 - s, abs=1e-12)
    assert eqm["p_flag"] == pytest.approx(p.c / (p.alpha * p.F))
    # the principal is indifferent: harm avoided by auditing a flagged worker = a_S
    assert p.h * p.p_h * sf == pytest.approx(p.a_S)


# ---------------------------------------------------------------------------
# results integrity and manuscript gates
# ---------------------------------------------------------------------------
def test_results_schema_and_parts():
    res = json.loads(RESULTS.read_text())
    meta = res["meta"]
    assert meta["S"] == 30 and meta["B_boot"] == 2000
    assert meta["n_conditions"] == len(res["conditions"])
    conds = res["conditions"]
    assert meta["n_chain"] == sum(1 for v in conds.values() if v["model"] == "chain")
    parts = sorted(p.stem for p in (STUDY / "results" / "parts").glob("*.json"))
    assert sorted(conds) == parts
    for cid, c in conds.items():
        if c["model"] == "chain":
            assert len(c["summary"]["x"]) and c["summary"]["x"]["n"] == 30
            assert c["summary"]["polyak_count"] > 0


def test_verifier_report_pass():
    v = json.loads(VERIF.read_text())
    assert v["verdict"] == "PASS"
    assert all(ch["pass"] for ch in v["checks"].values())
    assert len(v["checks"]) >= 10


def test_formula_claims():
    import formula_claims as fc
    maintex = (STUDY / "latex" / "main.tex").read_text()
    assert fc.check(maintex) == []
