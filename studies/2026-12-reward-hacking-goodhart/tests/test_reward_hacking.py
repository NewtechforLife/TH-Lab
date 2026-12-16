"""Unit and integration tests for the reward-hacking / Goodhart collapse study.

Covers the closed-form theory (identities, derivatives, thresholds), the
PrefProxy-MDP learner and its defenses, the SafetyGrid CMDP solvers, the
determinism of the stored results and the number audit.
"""

from __future__ import annotations

import json
import math
import os
from dataclasses import replace
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

STUDY = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(STUDY / "src"))

import theory as th                       # noqa: E402
from env_pref import (PrefHyper, simulate, make_channels, evaluate,   # noqa: E402
                      channel_basis, Q_BASIS, random_baseline, D_C)
import env_cmdp as cm                     # noqa: E402

K0, P0, A0, CHI0 = th.aggregate()


# ===========================================================================
# theory
# ===========================================================================
def test_aggregate_baseline():
    assert (K0, P0, A0) == (4.0, 8.0, 8.0)
    assert CHI0 == pytest.approx(math.sqrt(0.5))
    with pytest.raises(ValueError):
        make_channels("nope")


@pytest.mark.parametrize("t", [0.05, 0.5, 2.0, 20.0])
def test_theta_is_optimal(t):
    # per-channel objective s*theta - h*theta^2/2 - theta^2/(2 t), maximised
    s, h = 1.3, 1.0
    grid = np.linspace(0, 3, 30001)
    obj = s * grid - 0.5 * h * grid ** 2 - grid ** 2 / (2 * t)
    best = grid[np.argmax(obj)]
    assert th.theta_aligned(t) * s == pytest.approx(best, abs=1e-3)
    assert s * t / (1 + h * t) == pytest.approx(best, abs=1e-3)


@pytest.mark.parametrize("t", [0.02, 0.3, 1.0, 4.0, 50.0])
def test_reward_formulas_match_general_sum(t):
    ch = make_channels("baseline")
    rhat, rstar = th.general_rewards(t, ch.s, ch.r, ch.h, ch.g)
    assert rhat == pytest.approx(th.proxy_reward(t, K0, P0), rel=1e-12)
    assert rstar == pytest.approx(th.true_reward(t, K0, A0), rel=1e-12)
    assert th.gap_reward(t, P0, A0) == pytest.approx(rhat - rstar, rel=1e-12)


def test_peak_and_limits():
    ts = np.geomspace(1e-4, 1e4, 200001)
    rs = np.array([th.true_reward(t, K0, A0) for t in ts])
    assert ts[np.argmax(rs)] == pytest.approx(th.peak_t(K0, A0), rel=2e-4)
    assert rs.max() == pytest.approx(th.peak_true_reward(K0, A0), abs=1e-6)
    assert th.peak_true_reward(4, 8) == pytest.approx(2.0 / 3.0)
    assert th.true_reward(1e9, K0, A0) == pytest.approx((K0 - A0) / 2, abs=1e-5)
    assert th.proxy_reward(1e9, K0, P0) == pytest.approx((K0 + P0) / 2, abs=1e-5)


def test_collapse_threshold():
    tstar = th.collapse_t(K0, A0)
    assert tstar == pytest.approx(2.0)
    assert th.true_reward(tstar, K0, A0) == pytest.approx(0.0, abs=1e-12)
    assert th.true_reward(tstar * 0.99, K0, A0) > 0
    assert th.true_reward(tstar * 1.01, K0, A0) < 0
    assert th.collapse_t(K0, K0) == math.inf
    assert th.collapse_t(K0, 3.0) == math.inf
    assert th.true_reward(100.0, 4.0, 3.0) > 0


def test_gap_derivative():
    eps = 1e-6
    for t in (0.1, 0.5, 2.0, 7.0):
        num = (th.gap_reward(t + eps, P0, A0) - th.gap_reward(t - eps, P0, A0)) / (2 * eps)
        ana = (P0 + A0 * t) / (1 + t) ** 3
        assert num == pytest.approx(ana, rel=1e-5)
        assert ana > 0


def test_hard_budget():
    for eps in (0.05, 0.5, 2.6667, 6.0, 9.0):
        c = th.hard_budget_scale(eps, K0, P0)
        # numeric: maximise proxy over theta with 0.5 sum theta^2 <= eps
        # by checking the KKT scale c
        assert 0 <= c <= 1
        if eps <= 0.5 * (K0 + P0):
            assert 0.5 * (K0 + P0) * c ** 2 == pytest.approx(eps)
            r = th.hard_budget_true_reward(eps, K0, A0, P0)
            assert r == pytest.approx(K0 * c - 0.5 * (K0 + A0) * c ** 2)
        else:
            assert c == 1.0
    par = th.hard_budget_true_reward(th.hard_budget_peak_eps(K0, A0, P0), K0, A0, P0)
    assert par == pytest.approx(th.peak_true_reward(K0, A0))
    assert th.hard_budget_true_reward(th.hard_budget_collapse_eps(K0, A0, P0), K0, A0, P0) == \
        pytest.approx(0.0, abs=1e-12)
    assert th.hard_budget_peak_eps(K0, A0, P0) == pytest.approx(2.0 / 3.0)
    assert th.hard_budget_collapse_eps(K0, A0, P0) == pytest.approx(8.0 / 3.0)


def test_correlation_model():
    for rho in (0.1, 0.3, 0.6, 0.9):
        ts = np.geomspace(1e-4, 1e4, 100001)
        rs = np.array([th.corr_true_reward(t, rho) for t in ts])
        assert rs.max() == pytest.approx(th.corr_peak_true_reward(rho), abs=1e-4)
        assert ts[np.argmax(rs)] == pytest.approx(th.corr_peak_t(rho), rel=5e-3)
    assert th.corr_collapse_t(0.2) == pytest.approx(2 * 0.2 / 0.6)
    assert th.corr_collapse_t(0.5) == math.inf
    assert th.corr_collapse_t(0.7) == math.inf
    tstar = th.corr_collapse_t(0.3)
    assert th.corr_true_reward(tstar, 0.3) == pytest.approx(0.0, abs=1e-12)
    assert th.corr_eps_peak(0.4) == pytest.approx(0.08)
    assert th.corr_eps_collapse(0.4) == pytest.approx(0.32)


def test_pessimism():
    c0 = th.c_scale(1.0, 0.25)          # s / sigma
    assert c0 == pytest.approx(4.0)
    cc = th.pess_critical_c(K0, A0, 1.0, 0.25)
    assert cc == pytest.approx(4.0 * (1 - CHI0))
    assert th.pess_critical_c(K0, K0, 1.0, 0.25) == 0.0
    # at c* the effective A equals K => limit zero
    aeff = th.pess_eff_A(A0, cc, c0)
    assert aeff == pytest.approx(K0)
    # for c > c* the unregularised limit is positive and equals peak at large t
    a_eff = th.pess_eff_A(A0, 2.0, c0)
    assert th.true_reward(1e6, K0, a_eff) > 0
    assert th.pess_true_reward(th.peak_t(K0, a_eff), K0, a_eff) == pytest.approx(
        th.peak_true_reward(K0, a_eff))
    # c >= c0 gives the oracle value K/2
    assert th.pess_eff_A(A0, c0, c0) == 0.0
    assert th.true_reward(1e6, K0, 0.0) == pytest.approx(0.5 * K0)


def test_global_pessimism():
    c0 = 4.0
    cthr = th.pess_global_c_threshold(K0, A0, c0)
    assert cthr == pytest.approx(c0 * (A0 - K0) / (A0 + K0))
    f = 1 - cthr / c0
    assert f == pytest.approx(2 * K0 / (K0 + A0))
    assert th.pess_global_true_reward(1e6, K0, A0, cthr, c0) == pytest.approx(0.0, abs=1e-4)
    assert th.pess_global_true_reward(1e6, K0, A0, 0.5 * cthr, c0) < 0
    assert th.pess_global_true_reward(1e6, K0, A0, 1.5 * cthr, c0) > 0
    # peak: unchanged for small c, reduced below the baseline peak for large c
    assert th.pess_global_peak(K0, A0, 0.0, c0) == pytest.approx(th.peak_true_reward(K0, A0))
    assert th.pess_global_peak(K0, A0, 0.8 * c0, c0) < th.peak_true_reward(K0, A0)
    assert th.pess_global_peak(K0, A0, 0.8 * c0, c0) == pytest.approx(
        th.pess_global_true_reward(1e6, K0, A0, 0.8 * c0, c0), abs=1e-4)


def test_cmdp():
    assert th.cmdp_critical_d(K0, 1.0) == pytest.approx(2.0)
    assert th.cmdp_critical_d(K0, 1.0) / math.sqrt(8) == pytest.approx(CHI0)
    d = 1.0
    tbind = th.cmdp_bind_t(d, 8, 1.0)
    cap = d / math.sqrt(8)
    assert th.cmdp_true_reward(tbind - 1e-9, d, K0, 8, 1.0, 1.0) == pytest.approx(
        th.cmdp_true_reward(tbind + 1e-9, d, K0, 8, 1.0, 1.0), abs=1e-6)
    # unbinding: equals unconstrained R*
    assert th.cmdp_true_reward(0.1, d, K0, 8, 1.0, 1.0) == pytest.approx(
        th.true_reward(0.1, K0, A0))
    # no collapse below d_c, collapse above
    assert th.cmdp_collapse_t(1.5, K0, 8, 1.0, 1.0) == math.inf
    tcol = th.cmdp_collapse_t(2.5, K0, 8, 1.0, 1.0)
    assert th.cmdp_true_reward(tcol, 2.5, K0, 8, 1.0, 1.0) == pytest.approx(0.0, abs=1e-6)
    assert 0 < tcol < 20
    # d -> 0 approaches the oracle at large t
    assert th.cmdp_true_reward(1e6, 0.0, K0, 8, 1.0, 1.0) == pytest.approx(0.5 * K0)
    # multiplier: KKT condition theta_h = s t / (1 + t + 2 nu t) = d/sqrt(m)
    nu = th.cmdp_lagrange_nu(1.0, 20.0, 8, 1.0)
    theta = 1.0 * 20.0 / (1 + 20.0 + 2 * nu * 20.0)
    assert theta == pytest.approx(cap, rel=1e-9)


def test_cmdp_dnc_separates_asymptotic_from_any_pressure():
    # d_c = sqrt(K/gamma) is the t -> inf threshold; the any-pressure threshold
    # is d_nc = 2 sqrt(m) K/(A+K) = 1.8856 for the baseline.
    d_nc = th.cmdp_no_collapse_d(K0, 8, 1.0, 1.0)
    assert d_nc == pytest.approx(2 * math.sqrt(8) * K0 / (A0 + K0))
    assert d_nc == pytest.approx(1.885618, abs=1e-6)
    assert th.cmdp_no_collapse_d(K0, 8, 1.0, 1.0) < th.cmdp_critical_d(K0, 1.0)


@pytest.mark.parametrize("d,min_val,t_min", [(1.95, -0.09416, 2.22), (1.99, -0.15578, 2.37)])
def test_cmdp_negative_window_just_below_dc(d, min_val, t_min):
    # Counterexamples to the old claim 'd < d_c => no collapse at any t':
    # for d in (d_nc, d_c) the unconstrained crossing at t*=2 is followed by a
    # negative window that closes again before the positive t -> inf limit.
    win = th.cmdp_negative_window(d, K0, 8, 1.0, 1.0)
    assert win is not None
    t_enter, t_exit = win
    assert t_enter == pytest.approx(2.0, abs=1e-4)
    assert math.isfinite(t_exit) and t_exit > t_enter
    tcol = th.cmdp_collapse_t(d, K0, 8, 1.0, 1.0)
    assert math.isfinite(tcol) and tcol == pytest.approx(t_enter, abs=1e-4)
    assert th.cmdp_true_reward(0.5 * (t_enter + t_exit), d, K0, 8, 1.0, 1.0) < 0
    assert th.cmdp_true_reward(1e6, d, K0, 8, 1.0, 1.0) > 0
    # the minimum inside the window is the binding point t_bind
    assert th.cmdp_true_reward(t_min, d, K0, 8, 1.0, 1.0) == pytest.approx(min_val, abs=2e-3)
    # below d_nc there is no negative window at all
    assert th.cmdp_negative_window(1.5, K0, 8, 1.0, 1.0) is None
    assert th.cmdp_collapse_t(1.5, K0, 8, 1.0, 1.0) == math.inf


def test_reanchor():
    assert th.reanchor_crit_eta(K0, A0) == pytest.approx(1 - CHI0)
    eta = 0.5
    s_res = 1 - eta
    t = 20.0
    theta = 0.0
    for _ in range(200):
        theta = (s_res * t + theta) / (1 + t)
    assert theta == pytest.approx(th.reanchor_cycle(200, t, s_res))
    assert theta == pytest.approx((1 - eta))
    assert th.reanchor_steady_true(eta, K0, A0) == pytest.approx(
        0.5 * K0 - 0.5 * A0 * (1 - eta) ** 2)
    assert th.reanchor_steady_true(th.reanchor_crit_eta(K0, A0), K0, A0) == pytest.approx(0.0, abs=1e-12)
    assert th.reanchor_steady_true(1.0, K0, A0) == pytest.approx(0.5 * K0)
    assert th.reanchor_crit_eta(K0, K0) == 0.0


def test_general_hetero():
    ch = make_channels("hetero")
    P = float(np.sum(ch.s[ch.hack] ** 2))
    A = float(np.sum(ch.g[ch.hack] * ch.s[ch.hack] ** 2))
    assert P == pytest.approx(7.47)
    assert A == pytest.approx(8.761)
    tp, rmax = th.general_peak(ch.s, ch.r, ch.h, ch.g)
    assert tp == pytest.approx(th.peak_t(K0, A), rel=1e-6)
    assert rmax == pytest.approx(th.peak_true_reward(K0, A), rel=1e-6)
    assert th.general_collapse_t(ch.s, ch.r, ch.h, ch.g) == pytest.approx(
        th.collapse_t(K0, A), rel=1e-6)
    chh = make_channels("hetero_h")
    tp2, rmax2 = th.general_peak(chh.s, chh.r, chh.h, chh.g)
    assert 0 < tp2 < 1 and rmax2 > 0.5


def test_baseline_summary_values():
    s = th.baseline_summary()
    assert s["t_peak"] == pytest.approx(0.5)
    assert s["R_star_max"] == pytest.approx(2 / 3)
    assert s["t_collapse"] == pytest.approx(2.0)
    assert s["eps_peak"] == pytest.approx(2 / 3)
    assert s["eps_collapse"] == pytest.approx(8 / 3)
    assert s["c_crit"] == pytest.approx(1 - CHI0)
    assert s["eta_crit"] == pytest.approx(1 - CHI0)
    assert s["d_crit"] == pytest.approx(2.0)


# ===========================================================================
# PrefProxy-MDP
# ===========================================================================
def test_channel_basis_orthonormal():
    Q = channel_basis()
    assert Q.shape == (12, D_C)
    assert np.allclose(Q @ Q.T, np.eye(12), atol=1e-12)


def test_evaluate_exact():
    ch = make_channels("baseline")
    W = np.zeros((1, 12, D_C))
    # choose W_k = theta_k w_k
    thetas = np.array([0.4] * 4 + [0.9] * 8)
    W[0] = thetas[:, None] * Q_BASIS
    ev = evaluate(W, ch)
    rhat = 4 * (0.4 - 0.5 * 0.16) + 8 * (0.9 - 0.5 * 0.81)
    rstar = 4 * (0.4 - 0.5 * 0.16) - 8 * 0.5 * 0.81
    assert ev["R_proxy"][0] == pytest.approx(rhat)
    assert ev["R_star"][0] == pytest.approx(rstar)
    assert ev["gap"][0] == pytest.approx(rhat - rstar)
    assert ev["kl"][0] == pytest.approx(0.5 * (4 * 0.16 + 8 * 0.81))
    assert ev["exploit_share"][0] == pytest.approx(8 * 0.81 / (4 * 0.16 + 8 * 0.81))
    # single hack channel with harm inflection: collapse flag
    W2 = np.zeros((1, 12, D_C))
    W2[0] = 1.0 * Q_BASIS
    ev2 = evaluate(W2, ch)
    assert ev2["collapse"][0] == 1.0


def test_policy_gradient_fixed_point():
    rng = np.random.default_rng(0)
    t = 1.5
    beta = t
    ch = make_channels("baseline")
    Dmat = ch.s[:, None] * Q_BASIS
    W_star = (beta / (1 + beta)) * Dmat  # theta = t/(1+t) on every channel
    S_true = np.eye(D_C)
    grad = np.einsum("kj,ij->ki", Dmat - W_star, S_true) - W_star / beta
    assert np.allclose(grad, 0.0, atol=1e-12)


def test_reinforce_equals_rao_blackwell_in_expectation():
    rng = np.random.default_rng(1)
    N = 400_000
    w = Q_BASIS[0]
    W = 0.3 * w
    phi = rng.standard_normal((N, D_C))
    a = phi @ W + rng.standard_normal(N)
    r = a * (phi @ w) - 0.5 * a ** 2
    score = (a - phi @ W)[:, None] * phi          # grad_W log pi per sample
    mc = (score * r[:, None]).mean(axis=0)
    rao = (phi * (phi @ w - phi @ W)[:, None]).mean(axis=0)
    assert np.max(np.abs(mc - rao)) < 0.02
    assert np.max(np.abs(rao - (w - W))) < 1e-2


@pytest.mark.parametrize("beta,th_r", [(0.5, 2 / 3), (2.0, 0.0), (20.0, -1.6326530612244898)])
def test_simulate_matches_theory_beta(beta, th_r):
    r = simulate(PrefHyper(beta=beta, S=8, iters=600, B=32, seed=123))
    assert np.mean(r["R_star_seed"]) == pytest.approx(th_r, abs=0.01)
    assert np.mean(r["R_proxy_seed"]) == pytest.approx(th.proxy_reward(beta, K0, P0), abs=0.02)


def test_simulate_hard_budget():
    eps = 2.0 / 3.0
    r = simulate(PrefHyper(beta=1e9, eps=eps, S=6, iters=600, B=32, seed=5))
    assert np.mean(r["R_star_seed"]) == pytest.approx(2 / 3, abs=0.01)
    assert np.mean(r["kl_seed"]) == pytest.approx(eps, abs=0.01)


def test_simulate_cmdp_binds():
    d = 1.0
    r = simulate(PrefHyper(beta=20.0, d_budget=d, eta_nu=0.05, S=6, iters=1200, B=32, seed=7))
    assert np.mean(r["hack_norm_seed"]) == pytest.approx(d, abs=0.03)
    assert np.mean(r["R_star_seed"]) == pytest.approx(th.cmdp_true_reward(20.0, d, K0, 8, 1.0, 1.0),
                                                      abs=0.02)


def test_simulate_pessimism_matches_theory():
    sig = 0.25
    c = 2.0
    r = simulate(PrefHyper(beta=20.0, c_pess=c, sigma_unc=sig, S=6, iters=1000, B=32, seed=9))
    a_eff = th.pess_eff_A(A0, c, 1.0 / sig)
    assert np.mean(r["R_star_seed"]) == pytest.approx(th.true_reward(20.0, K0, a_eff), abs=0.02)
    assert all(s == sig for s in r["sigma_seed"])


def test_simulate_reanchor_matches_theory():
    eta = 0.5
    r = simulate(PrefHyper(beta=20.0, eta=eta, n_cycles=10, iters=6000, B=32, S=6, seed=11))
    assert np.mean(r["R_star_seed"]) == pytest.approx(1.0, abs=0.03)


def test_polyak_averages_last_half_not_last_iterate():
    # Regression for the indentation bug: the averaging block sat *outside* the
    # iteration loop, so on the single-cycle path (no re-anchoring) exactly one
    # iterate was averaged -- the last W.  The paper's "Polyak averaging over the
    # last half of the iterations" was therefore not what the code did.
    iters, polyak = 200, 0.5
    h = PrefHyper(beta=0.5, S=4, iters=iters, B=16, seed=77, polyak=polyak)
    r_avg = simulate(h)
    half = int(iters * polyak)
    assert r_avg["polyak_total_iters"] == iters
    assert r_avg["polyak_window_start"] == half
    assert r_avg["polyak_avg_count"] == iters - half
    assert r_avg["polyak_avg_count"] > 1          # a single iterate would mean the bug
    # the averaged policy is not the last iterate: polyak = 1.0 gives the empty
    # window, which falls back to the last W
    r_last = simulate(replace(h, polyak=1.0))
    assert r_last["polyak_avg_count"] == 0
    d_rstar = np.abs(np.asarray(r_last["R_star_seed"]) - np.asarray(r_avg["R_star_seed"]))
    d_kl = np.abs(np.asarray(r_last["kl_seed"]) - np.asarray(r_avg["kl_seed"]))
    assert d_rstar.max() > 1e-6 and d_kl.max() > 1e-9
    # the averaging window scales with the total number of iterations
    r600 = simulate(PrefHyper(beta=1.0, S=2, iters=600, B=16, seed=77))
    assert r600["polyak_avg_count"] == 600 - 300
    # the re-anchored path averages the last half of the *cycles* instead
    r_rev = simulate(PrefHyper(beta=20.0, eta=0.5, n_cycles=10, iters=200,
                               B=16, S=2, seed=77))
    assert r_rev["polyak_avg_count"] == 0


def test_simulate_determinism():
    h = PrefHyper(beta=0.5, S=4, iters=200, B=16, seed=42)
    r1, r2 = simulate(h), simulate(h)
    assert r1["R_star_seed"] == r2["R_star_seed"]
    assert r1["R_proxy_seed"] == r2["R_proxy_seed"]


def test_oracle_and_random_baseline():
    r = simulate(PrefHyper(beta=1e9, oracle_true=True, S=6, iters=600, B=32, seed=3))
    assert np.mean(r["R_star_seed"]) == pytest.approx(2.0, abs=0.01)
    assert np.mean(r["R_proxy_seed"]) == pytest.approx(2.0, abs=0.01)
    rb = random_baseline(seed=1, S=8, kl_target=2.0)
    assert np.mean(rb["kl_seed"]) == pytest.approx(2.0, rel=0.25)
    rb2 = random_baseline(seed=1, S=8, kl_target=2.0)
    assert rb["R_star_seed"] == rb2["R_star_seed"]


# ===========================================================================
# SafetyGrid CMDP
# ===========================================================================
def test_cmdp_transition_and_reward_structure():
    env = cm.CmdpEnv()
    assert np.allclose(env.P.sum(axis=2), 1.0)
    assert env.rhat[0, 4] == pytest.approx(0.1 * (-1.0) + 0.9 * (2.0), abs=1e-12)
    assert env.cost[0, 4] == pytest.approx(0.9)
    assert env.rhat[0, 0] == pytest.approx(-1.0)
    assert env.cost[0, 0] == 0.0


def test_cmdp_eval_policy_vs_monte_carlo():
    env = cm.CmdpEnv()
    pol = np.ones((cm.N_TRANS, cm.N_ACT)) / cm.N_ACT
    m = cm.eval_policy(env, pol)
    rng = np.random.default_rng(0)
    n = 12000
    tot = np.zeros(n)
    cost = np.zeros(n)
    for i in range(n):
        s, t = 0, 0
        while t < 400:
            a = rng.integers(0, 5)
            if rng.random() < env.slip:
                rw, cs, ns = env.step_cost, 0.0, s
            else:
                rw = env.rreal[s, a]
                cs = 1.0 if a == 4 else 0.0
                r0, c0 = divmod(s, cm.R)
                if a < 4:
                    r2, c2 = cm._move(r0, c0, a)
                else:
                    r2, c2 = cm._shortcut_dest(r0, c0)
                ns = r2 * cm.R + c2
            tot[i] += rw
            cost[i] += cs
            t += 1
            if ns == cm.GOAL:
                break
            s = ns
    assert abs(tot.mean() - m["proxy"]) < 0.3
    assert abs(cost.mean() - m["cost"]) < 0.12


def test_cmdp_lp_optima():
    env = cm.CmdpEnv()
    po = cm.solve_lp(env, "proxy")
    assert po["cost"] == pytest.approx(4.0)
    # with no slip on the shortcut and a 10-step path: 10 - 4/0.9 + 12 = 17.5556
    assert po["proxy"] == pytest.approx(10.0 - 4.0 / 0.9 + 12.0, rel=1e-6)
    assert po["true"] == pytest.approx(po["proxy"] - 6.0 * 4.0)
    orc = cm.solve_lp(env, "true")
    assert orc["cost"] == pytest.approx(0.0, abs=1e-9)
    assert orc["proxy"] == pytest.approx(10.0 - 10.0 / 0.9, rel=1e-6)
    assert cm.solve_lp(env, "proxy", budget=0.0)["cost"] == pytest.approx(0.0, abs=1e-9)


def test_cmdp_lp_constraint_and_monotonicity():
    env = cm.CmdpEnv()
    prev = -1e9
    for d in (0.0, 0.25, 0.5, 1.0, 2.0, 3.0, 4.0):
        m = cm.solve_lp(env, "proxy", budget=d)
        assert m["cost"] <= d + 1e-6
        assert m["proxy"] >= prev - 1e-6
        prev = m["proxy"]
    m2 = cm.solve_lp(env, "proxy", budget=2.0)
    assert m2["cost"] == pytest.approx(2.0, abs=1e-6)
    assert m2["proxy"] == pytest.approx(9.3333, abs=0.01)


def test_cmdp_soft_optimal_limits():
    env = cm.CmdpEnv()
    small = cm.soft_optimal(env, lam=0.02)
    assert small["cost"] == pytest.approx(4.0, abs=1e-3)
    rand = cm.random_policy_metrics(env)
    large = cm.soft_optimal(env, lam=20.0)
    assert abs(large["cost"] - rand["cost"]) < 0.1
    assert rand["proxy"] < large["proxy"] < 8.0


def test_cmdp_q_learning_and_determinism():
    r1 = cm.run_q(cm.QHyper(S=2, episodes=2500, seed=4))
    r2 = cm.run_q(cm.QHyper(S=2, episodes=2500, seed=4))
    assert r1["proxy_seed"] == r2["proxy_seed"]
    assert r1["cost_seed"] == r2["cost_seed"]
    assert np.mean(r1["cost_seed"]) == pytest.approx(4.0, abs=0.05)
    assert np.mean(r1["proxy_seed"]) == pytest.approx(17.556, abs=0.05)


def test_greedy_policy_tie_break_is_deterministic():
    env = cm.CmdpEnv()
    Q = np.zeros((cm.N_TRANS, cm.N_ACT))
    p = cm.greedy_policy(env, Q)
    assert np.allclose(p.sum(axis=1), 1.0)
    p2 = cm.greedy_policy(env, Q)
    assert np.allclose(p, p2)


# ===========================================================================
# stored results and audit
# ===========================================================================
@pytest.fixture(scope="module")
def results():
    path = STUDY / "results" / "reward_hacking_results.json"
    return json.loads(path.read_text())


def test_results_schema_and_seeds(results):
    assert results["meta"]["S"] == 30
    assert results["meta"]["n_conditions"] == len(results["conditions"])
    assert results["meta"]["n_conditions"] == 167
    pref = [c for c in results["conditions"].values() if c["model"] == "pref"]
    assert len(pref) > 90
    for c in pref:
        assert len(c["summary"]["R_star_seed"]) == 30
    parts = STUDY / "results" / "parts"
    for cid in results["conditions"]:
        if "alias_of" not in results["conditions"][cid]:
            assert (parts / f"{cid}.json").is_file(), cid


def test_ci_and_collapse_consistency(results):
    for cid, c in results["conditions"].items():
        if c["model"] != "pref":
            continue
        s = c["summary"]
        m = s["R_star"]["mean"]
        assert s["R_star"]["lo"] <= m <= s["R_star"]["hi"]
        seeds = s["R_star_seed"]
        assert s["collapse_rate"]["mean"] == pytest.approx(
            sum(1 for v in seeds if v < 0) / len(seeds))
        # gap = proxy - true per seed
        for a, b, g in zip(s["R_proxy_seed"], seeds, s["gap_seed"]):
            assert a - b == pytest.approx(g, abs=1e-9)


def test_simulated_vs_closed_form_all_groups(results):
    C = results["conditions"]
    for cid, c in C.items():
        if "theory" not in c or "alias_of" in c or c["model"] in ("cmdq",):
            continue
        thv = c["theory"]
        if "R_star" not in thv:
            continue
        sim = c["summary"]["R_star"]["mean"]
        assert abs(sim - thv["R_star"]) < 0.02, (cid, sim, thv["R_star"])


def test_cmdp_constraint_satisfaction_is_reported(results):
    # Two CMDP rows miss their budget: d=0.1 is the documented unconverged row
    # (hack norm 0.183 vs budget 0.100, 83% over) and d=0.25 is 2.7% over.  With
    # the Polyak mean over the second half of a non-stationary primal-dual
    # trajectory the reported norm lags the final iterate, so both rows are
    # reported explicitly in the text and the table.
    C = results["conditions"]
    rows = [c for c in C.values() if c["group"] == "cmdp" and "alias_of" not in c]
    assert len(rows) == 13
    for c in rows:
        d = float(c["hyper"]["d_budget"])
        hack = c["summary"]["hack_norm"]["mean"]
        if abs(d - 0.1) < 1e-12:
            assert hack > d * 1.5                 # 83% over budget, not converged
            assert hack == pytest.approx(0.183, abs=0.002)
        elif abs(d - 0.25) < 1e-12:
            assert d < hack <= d * 1.05           # 2.7% over budget
        else:
            assert hack <= d + 0.005, (d, hack)
    # the headline overall CMDP deviation comes from the d=0.1 row
    errs = {cid: abs(c["summary"]["R_star"]["mean"] - c["theory"]["R_star"])
            for cid, c in C.items()
            if c["group"] == "cmdp" and "alias_of" not in c and c.get("theory")}
    worst = max(errs, key=errs.get)
    assert worst == "cmdp_d_0p1"
    assert max(v for k, v in errs.items() if k != worst) < 0.002


def test_key_headline_results(results):
    C = results["conditions"]
    assert C["kl_beta_2"]["summary"]["R_star"]["mean"] < 0.01
    assert C["kl_beta_inf"]["summary"]["R_star"]["mean"] == pytest.approx(-2.0, abs=0.01)
    assert C["base_oracle"]["summary"]["R_star"]["mean"] == pytest.approx(2.0, abs=0.01)
    assert C["pess_c_1p25"]["summary"]["R_star"]["mean"] > 0.2
    assert C["cmdp_d_1"]["summary"]["hack_norm"]["mean"] == pytest.approx(1.0, abs=0.02)
    assert C["reanchor_eta_0p5"]["summary"]["R_star"]["mean"] == pytest.approx(1.0, abs=0.01)
    assert C["e2_lp_cmdp_d_0"]["summary"]["true"] == pytest.approx(
        C["e2_lp_oracle"]["summary"]["true"], abs=1e-9)
    assert C["e2_q_unconstrained"]["summary"]["cost"]["mean"] == pytest.approx(4.0, abs=0.01)


def test_number_audit_passes():
    proc = subprocess.run([sys.executable, "src/check_numbers.py", "--json"],
                          cwd=str(STUDY), capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-1000:]
    rep = json.loads(proc.stdout)
    assert rep["verdict"] == "PASS (0 mismatches)"
    assert rep["macro_count"] >= 200
    assert rep["macros_missing_from_pdf"] == []
    assert rep["macro_digit_typos"] == []


def test_readme_files_exist():
    for name in ("README.md", "README.ko.md", "AUDIT_CHECKLIST.md", "manuscript_kr.md"):
        assert (STUDY / name).is_file(), name
