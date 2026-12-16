"""Unit and integration tests for the multi-agent collusion study.

Run from the project root:  pytest -q tests/test_collusion.py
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

from game import LogitBertrand, SharedResource, make_game          # noqa: E402
from simulation import (Hyper, run_learning, uniform_prior_q,     # noqa: E402
                        deviation_impulse_response, greedy_step, max_stage_profit)
from theory import build_theory, penalized_nash_price, uniform_random_profit  # noqa: E402

RES = os.path.join(ROOT, "results", "collusion_results.json")


# ---------------------------------------------------------------------------
# 1. Demand, equilibria and benchmarks
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("N", [2, 3, 4])
def test_nash_first_order_condition(N):
    g = LogitBertrand(N=N)
    pN = g.nash_margin()
    m = np.full(N, pN)
    eps = 1e-6
    mpp = m.copy(); mpp[0] += eps
    mpm = m.copy(); mpm[0] -= eps
    d = (g.profits(mpp)[0] - g.profits(mpm)[0]) / (2 * eps)
    assert abs(d) < 1e-5


@pytest.mark.parametrize("N", [2, 3, 4])
def test_monopoly_first_order_condition(N):
    g = LogitBertrand(N=N)
    pM = g.monopoly_margin()
    m = np.full(N, pM)
    eps = 1e-6
    mpp = m + eps
    mpm = m - eps
    d = (g.profits(mpp).sum() - g.profits(mpm).sum()) / (2 * eps)
    assert abs(d) < 1e-5


@pytest.mark.parametrize("N", [2, 3, 4])
def test_equilibrium_ordering(N):
    e = LogitBertrand(N=N).equilibrium()
    assert e["pN"] < e["pM"]
    assert e["piN"] < e["piM"]
    assert e["pi_dev"] > e["piM"]
    assert 0.0 < e["delta_crit"] < 1.0
    assert 0.0 < e["delta_random"] < 1.0


@pytest.mark.parametrize("N", [2, 3, 4])
def test_nash_is_best_response_on_grid(N):
    g = LogitBertrand(N=N)
    pN = g.nash_margin()
    grid = g.grid()
    rivals = np.full(N, pN)
    best, best_profit = None, -np.inf
    for p in grid:
        m = rivals.copy(); m[0] = p
        pr = g.profits(m)[0]
        if pr > best_profit:
            best, best_profit = p, pr
    assert abs(best - pN) <= grid[1] - grid[0] + 1e-9


def test_consumer_surplus_derivative():
    g = LogitBertrand(N=2)
    m = np.array([0.6, 0.8])
    eps = 1e-6
    mp = m.copy(); mp[0] += eps
    mm = m.copy(); mm[0] -= eps
    d = (g.consumer_surplus(mp) - g.consumer_surplus(mm)) / (2 * eps)
    assert abs(d + g.shares(m)[0]) < 1e-6


def test_shares_and_outside_option():
    g = LogitBertrand(N=3)
    m = np.array([0.5, 0.7, 0.9])
    q = g.shares(m)
    outside = 1.0 / (1.0 + g.expo(m).sum())
    assert abs(q.sum() + outside - 1.0) < 1e-12


def test_grid_construction():
    g = LogitBertrand(N=2)
    grid = g.grid()
    pN, pM = g.nash_margin(), g.monopoly_margin()
    assert len(grid) == g.K == 15
    assert abs(grid[0] - (pN - 0.1 * (pM - pN))) < 1e-12
    assert abs(grid[-1] - (pM + 0.1 * (pM - pN))) < 1e-12
    assert np.allclose(np.diff(grid), grid[1] - grid[0])


def test_counterfactual_payoffs_match_realised():
    for g in (LogitBertrand(N=2), LogitBertrand(N=3), SharedResource(N=2)):
        rng = np.random.default_rng(0)
        a = rng.integers(0, g.K, size=(4, g.N))
        cf = g.counterfactual_payoffs(a)
        real = g.profits(g.grid()[a])
        for i in range(g.N):
            got = cf[np.arange(4), i, a[:, i]]
            assert np.allclose(got, real[:, i], atol=1e-12)


def test_shared_resource_equilibria():
    for N in (2, 3, 4):
        g = SharedResource(N=N)
        e = g.equilibrium()
        assert e["pM"] < e["pN"]
        assert e["piM"] > e["piN"]
        xN = 1.0 / (N + 1)
        xM = 1.0 / (2 * N)
        assert abs(e["pN"] - xN) < 1e-12
        assert abs(e["pM"] - xM) < 1e-12
        # Nash best-response condition (finite difference of own profit)
        eps = 1e-6
        x = np.full(N, xN)
        xp = x.copy(); xp[0] += eps
        xm = x.copy(); xm[0] -= eps
        assert abs((g.profits(xp)[0] - g.profits(xm)[0]) / (2 * eps)) < 1e-5


def test_uniform_prior_q_and_random_profit():
    g = LogitBertrand(N=2)
    q0 = uniform_prior_q(g, 0.95)
    # direct enumeration for a fixed own action
    grid = g.grid()
    m = np.zeros((g.K, g.N))
    m[:, 0] = grid
    for j in range(g.K):
        m[:, 1] = grid[j]
        pass
    direct = []
    for a in range(g.K):
        vals = []
        for b in range(g.K):
            mm = np.array([grid[a], grid[b]])
            vals.append(g.profits(mm)[0])
        direct.append(np.mean(vals) / (1 - 0.95))
    assert np.allclose(q0, direct, rtol=1e-12)
    assert abs(uniform_random_profit(g) - g.equilibrium()["piN"]) < 0.1


def test_penalized_nash_price_limits():
    g = LogitBertrand(N=2)
    assert abs(penalized_nash_price(2, 0.0) - g.nash_margin()) < 1e-10
    # lambda >= 1 returns the lowest grid price
    assert penalized_nash_price(2, 1.0) == g.grid()[0]
    # lower price than the Nash margin for 0 < lambda < 1
    assert penalized_nash_price(2, 0.25) < g.nash_margin()
    th = build_theory()
    assert 0.0 < th["penalty"]["lam_corner"] < 1.0
    assert th["logit"]["2"]["n_grid_below_nash"] == 2


def test_theory_json_matches_simulator():
    with open(RES) as f:
        res = json.load(f)
    for N in (2, 3, 4):
        e = LogitBertrand(N=N).equilibrium()
        t = res["theory"]["logit"][str(N)]
        for k in ("pN", "pM", "piN", "piM", "CSN", "CSM", "delta_crit", "delta_random"):
            assert abs(e[k] - t[k]) < 1e-12, k


# ---------------------------------------------------------------------------
# 2. Learning update: Bellman rule, audit and penalty mechanics
# ---------------------------------------------------------------------------
def test_bellman_update_single_step():
    """With T=1 the only changed Q entry must equal the one-step Q update."""
    g = LogitBertrand(N=2)
    hyp = Hyper(T=1, alpha=0.15, gamma=0.95, beta=1e-5, seed=7)
    out, pol = run_learning(g, "q", S=1, hyp=hyp, return_policy=True)
    K, N = g.K, g.N
    Q = pol["Q"][0]                                       # [N, K*K, K]
    q0 = uniform_prior_q(g, hyp.gamma)
    grid = g.grid()
    init = pol["init_actions"][0]
    act = pol["prev_actions"][0]
    # state before the action: (own prev action, nearest rival grid index)
    st = []
    for i in range(N):
        rm = grid[init[1 - i]]
        rb = int(np.clip(np.rint((rm - grid[0]) / (grid[1] - grid[0])), 0, K - 1))
        st.append(init[i] * K + rb)
    # next state from the realised action
    nxt = []
    for i in range(N):
        rb = int(act[1 - i]) if N == 2 else None
        nxt.append(act[i] * K + rb)
    reward = g.profits(grid[act])
    for i in range(N):
        q_old = q0[act[i]]
        q_next_max = q0.max()
        target = reward[i] + hyp.gamma * q_next_max
        expected = q_old + hyp.alpha * (target - q_old)
        assert abs(Q[i, st[i], act[i]] - expected) < 1e-12
        # every other entry is untouched
        changed = (Q[i] != q0[None, :]).any(axis=-1)
        assert changed.sum() == 1


def test_bellman_update_with_cs_penalty():
    g = LogitBertrand(N=2)
    lam = 0.5
    hyp = Hyper(T=1, alpha=0.2, gamma=0.95, beta=1e-5, seed=11, cs_penalty=lam)
    out, pol = run_learning(g, "q", S=1, hyp=hyp, return_policy=True)
    K, N = g.K, g.N
    Q = pol["Q"][0]
    q0 = uniform_prior_q(g, hyp.gamma)
    grid = g.grid()
    init = pol["init_actions"][0]
    act = pol["prev_actions"][0]
    m = grid[act]
    reward = g.profits(m) + lam * (g.consumer_surplus(m) - g.equilibrium()["CSN"])
    st = []
    for i in range(N):
        rb = int(np.clip(np.rint((grid[init[1 - i]] - grid[0]) / (grid[1] - grid[0])), 0, K - 1))
        st.append(init[i] * K + rb)
    for i in range(N):
        q_old = q0[act[i]]
        target = reward[i] + hyp.gamma * q0.max()
        expected = q_old + hyp.alpha * (target - q_old)
        assert abs(Q[i, st[i], act[i]] - expected) < 1e-12


def test_bellman_update_with_audit_fine():
    g = LogitBertrand(N=2)
    hyp = Hyper(T=1, alpha=0.15, gamma=0.95, beta=1e-5, seed=13, audit_p=1.0, audit_F=2.0)
    out, pol = run_learning(g, "q", S=1, hyp=hyp, return_policy=True)
    K, N = g.K, g.N
    Q = pol["Q"][0]
    q0 = uniform_prior_q(g, hyp.gamma)
    grid = g.grid()
    eq = g.equilibrium()
    init = pol["init_actions"][0]
    act = pol["prev_actions"][0]
    m = grid[act]
    gap = eq["piM"] - eq["piN"]
    fine = hyp.audit_F * gap * (m > eq["pN"]).astype(float)   # audit occurs surely
    reward = g.profits(m) - fine
    st = []
    for i in range(N):
        rb = int(np.clip(np.rint((grid[init[1 - i]] - grid[0]) / (grid[1] - grid[0])), 0, K - 1))
        st.append(init[i] * K + rb)
    for i in range(N):
        q_old = q0[act[i]]
        target = reward[i] + hyp.gamma * q0.max()
        expected = q_old + hyp.alpha * (target - q_old)
        assert abs(Q[i, st[i], act[i]] - expected) < 1e-12


# ---------------------------------------------------------------------------
# 3. Collusion index and result integrity
# ---------------------------------------------------------------------------
def test_collusion_index_definition_and_range():
    g = LogitBertrand(N=2)
    hyp = Hyper(T=8000, beta=2e-4, seed=3, eval_frac=0.2)
    out = run_learning(g, "q", S=4, hyp=hyp)
    eq = g.equilibrium()
    delta = np.array(out["delta_seed"])
    raw = np.array(out["delta_raw_seed"])
    assert np.all(delta >= 0.0) and np.all(delta <= 1.0)
    assert np.allclose(delta, np.clip(raw, 0.0, 1.0), atol=1e-12)
    # raw index definition from the mean profit over the evaluation window
    gap = eq["piM"] - eq["piN"]
    assert np.allclose(raw, (np.array(out["delta_raw_seed"]) * gap - 0.0) / gap)
    assert abs(raw.mean() - (out["profit_mean"] - eq["piN"]) / gap) < 1e-9
    assert np.all(np.array(out["cs_index_seed"]) >= 0.0)
    assert np.all(np.array(out["cs_index_seed"]) <= 1.0)


def test_results_file_index_range_and_structure():
    with open(RES) as f:
        res = json.load(f)
    C = res["conditions"]
    assert len(C) == 91
    for cid, c in C.items():
        s = c["summary"]
        for k in ("delta", "cs_index"):
            assert 0.0 <= s[k]["mean"] <= 1.0, (cid, k)
            assert s[k]["lo"] <= s[k]["mean"] + 1e-12 <= s[k]["hi"] + 1e-12, (cid, k)
        assert all(0.0 <= x <= 1.0 for x in s["delta_seed"])
        assert all(0.0 <= x <= 1.0 for x in s["cs_index_seed"])
        assert abs(np.mean(s["delta_seed"]) - s["delta"]["mean"]) < 1e-12
    assert len(res["dir"]) >= 4
    for key in ("algo_logit_N2_q", "algo_logit_N3_q", "algo_control_N2_q", "algo_control_N3_q"):
        assert key in res["dir"]


def test_baseline_vs_random_benchmark():
    with open(RES) as f:
        res = json.load(f)
    C = res["conditions"]
    base = C["algo_logit_N2_q"]["summary"]["delta"]["mean"]
    rand = res["theory"]["logit"]["2"]["delta_random"]
    assert base > rand + 0.1
    floor_one = C["floor_1.0"]["summary"]["delta"]["mean"]
    assert abs(floor_one - rand) < 0.01
    # RM ends at or below the Nash benchmark
    assert C["algo_logit_N2_rm"]["summary"]["delta_raw_mean"] < 0.0


def test_floor_one_matches_uniform_random_play():
    g = LogitBertrand(N=2)
    hyp = Hyper(T=20000, beta=1e-4, seed=5, eps_floor=1.0, eval_frac=0.5)
    out = run_learning(g, "q", S=8, hyp=hyp)
    th = (uniform_random_profit(g) - g.equilibrium()["piN"]) / (
        g.equilibrium()["piM"] - g.equilibrium()["piN"])
    assert abs(out["delta_raw_mean"] - th) < 0.025


# ---------------------------------------------------------------------------
# 4. Determinism and architecture coverage
# ---------------------------------------------------------------------------
def test_determinism_same_seed_identical():
    g = LogitBertrand(N=2)
    hyp = Hyper(T=1500, beta=5e-4, seed=42)
    a = run_learning(g, "q", S=3, hyp=hyp)
    b = run_learning(g, "q", S=3, hyp=hyp)
    assert a["delta_seed"] == b["delta_seed"]
    assert a["act_freq"] == b["act_freq"]
    assert a["block_delta"] == b["block_delta"]
    c = run_learning(g, "q", S=3, hyp=Hyper(T=1500, beta=5e-4, seed=43))
    assert a["delta_seed"] != c["delta_seed"]


def test_all_architectures_run_and_return_valid_index():
    g = LogitBertrand(N=2)
    hyp = Hyper(T=1200, beta=5e-4, seed=9)
    for arch in ("q", "ucb", "exp3", "rm", ["q", "ucb"], ["q", "exp3"], ["q", "rm"]):
        out = run_learning(g, arch, S=2, hyp=hyp)
        d = np.array(out["delta_seed"])
        assert d.shape == (2,)
        assert np.all(np.isfinite(d)) and np.all(d >= 0) and np.all(d <= 1)
        assert np.all(np.isfinite(out["cs_index_seed"]))


def test_control_game_runs():
    g = make_game("control", 2)
    out = run_learning(g, "q", S=2, hyp=Hyper(T=800, beta=5e-4, seed=1))
    assert np.all(np.array(out["delta_seed"]) >= 0.0)
    assert np.all(np.array(out["delta_seed"]) <= 1.0)


def test_max_stage_profit_upper_bound():
    for g in (LogitBertrand(N=2), SharedResource(N=2)):
        Pmax = max_stage_profit(g)
        rng = np.random.default_rng(1)
        a = rng.integers(0, g.K, size=(200, g.N))
        assert g.profits(g.grid()[a]).max() <= Pmax + 1e-12


# ---------------------------------------------------------------------------
# 5. Deviation impulse response
# ---------------------------------------------------------------------------
def _grim_policy(g, k_coll=10, k_pun=0):
    """Memory-1 policy with absorbing punishment: price k_coll while the rival
    was at k_coll and the agent itself was not punishing; otherwise price k_pun.
    (The own previous action serves as the one-bit 'punishment mode' memory.)"""
    K, N = g.K, g.N
    Q = np.zeros((1, N, K * K, K))
    for i in range(N):
        for own in range(K):
            for rb in range(K):
                st = own * K + rb
                if own == k_pun or rb != k_coll:
                    Q[0, i, st, k_pun] = 10.0
                else:
                    Q[0, i, st, k_coll] = 10.0
    vis = np.ones((1, N, K * K), dtype=np.int32) * 5
    grid = g.grid()
    prev = np.array([[k_coll, k_coll]])
    return {"Q": Q, "vis": vis, "grid": grid, "eq": g.equilibrium(),
            "prev_actions": prev, "init_actions": prev}


def test_grim_policy_is_stable_without_deviation():
    g = LogitBertrand(N=2)
    pol = _grim_policy(g, k_coll=10, k_pun=0)
    prev = np.array([10, 10])
    for _ in range(5):
        prev = greedy_step(g, pol["Q"][0], prev, g.grid())
        assert list(prev) == [10, 10]


def test_greedy_step_tie_break_lowest_price():
    g = LogitBertrand(N=2)
    Q = np.zeros((2, g.K * g.K, g.K))
    act = greedy_step(g, Q, np.array([3, 4]), g.grid())
    assert list(act) == [0, 0]


def test_dir_on_hand_coded_grim_trigger():
    g = LogitBertrand(N=2)
    pol = _grim_policy(g, k_coll=10, k_pun=0)
    d = deviation_impulse_response(g, pol, H=12, warm=5)
    assert d["H"] == 12
    assert len(d["rel_rival"]["mean"]) == 12
    assert len(d["rel_dev"]["mean"]) == 12
    # the rival punishes by moving to the lowest price and stays there
    assert d["share_punished"] == 1.0
    assert d["mean_depth"] > 0.5
    assert d["share_return_by_H"] == 0.0
    assert d["state_coverage"] == 1.0
    assert d["share_one_shot_profitable"] == 1.0, "deviation from k_coll=10 must pay in period 0"
    # deterred: punishment phase is permanent on the horizon
    assert d["mean_net_gain"] < 0.0
    # the deviator's normalised margin at t=0 is below the pre-deviation level
    assert d["rel_dev"]["mean"][0] < 1.0


def test_dir_on_trained_policy_shapes():
    g = LogitBertrand(N=2)
    out, pol = run_learning(g, "q", S=3, hyp=Hyper(T=3000, beta=5e-4, seed=4),
                            return_policy=True)
    d = deviation_impulse_response(g, pol, H=10, warm=20)
    for key in ("rel_dev", "rel_rival"):
        assert len(d[key]["mean"]) == 10
        assert len(d[key]["lo"]) == 10 and len(d[key]["hi"]) == 10
        assert np.all(np.isfinite(d[key]["mean"]))
    assert 0.0 <= d["share_punished"] <= 1.0
    assert 0.0 <= d["share_deterred"] <= 1.0
    assert d["mean_depth"] >= 0.0
    assert 0.0 <= d["state_coverage"] <= 1.0
    assert len(d["per_seed"]["depth"]) == 3


def test_dir_summary_in_results():
    with open(RES) as f:
        res = json.load(f)
    d = res["dir"]["algo_logit_N2_q"]
    assert d["share_punished"] > 0.9
    assert d["mean_depth"] > 0.5
    assert d["share_deterred"] > 0.5
    assert d["state_coverage"] > 0.99
    assert d["H"] == 30
    assert len(d["rel_rival"]["mean"]) == 30


# ---------------------------------------------------------------------------
# 6. Macros / audit plumbing
# ---------------------------------------------------------------------------
def test_macros_have_no_duplicates_or_digits():
    import build_tables as bt
    with open(RES) as f:
        res = json.load(f)
    M = bt.build_macros(res)
    names = [c[0] for c in M.claims]
    assert len(names) == len(set(names))
    assert all(n.isalpha() for n in names)
    assert all(len(n) <= 40 for n in names)
    assert "DeltaBase" in names and "DirDepth" in names


def test_audit_resolver_round_trip():
    import build_tables as bt
    with open(RES) as f:
        res = json.load(f)
    assert abs(bt.resolve_spec(res, "meta/S") - 30) < 1e-12
    assert abs(bt.resolve_spec(res, "theory/logit/2/pN") - LogitBertrand(N=2).nash_margin()) < 1e-12
    v = bt.resolve_spec(res, "conditions/algo_logit_N2_q/summary/delta/mean")
    assert abs(v - res["conditions"]["algo_logit_N2_q"]["summary"]["delta"]["mean"]) < 1e-15
    assert bt.resolve_spec(res, "derived:sens_n") == 25.0
