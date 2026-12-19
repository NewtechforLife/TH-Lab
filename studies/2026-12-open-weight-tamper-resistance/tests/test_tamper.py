"""Unit tests for Study 17 — closed forms, simulations, provenance and hand checks."""

from __future__ import annotations

import copy
import json
import math
import os
import sys

import numpy as np
import pytest
from scipy.special import lambertw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

import theory as th          # noqa: E402
import env_traj as em        # noqa: E402
import env_pop as ep         # noqa: E402
import experiments as ex     # noqa: E402

P = th.BASE


# ------------------------------------------------------------------ Prop 1
def test_cos_phi_c_baseline():
    assert th.cos_phi_c(P) == pytest.approx(0.5 * 1.0 / 1.2, rel=1e-15)
    assert th.cos_phi_c(P) == pytest.approx(0.4166666666666667, rel=1e-12)


def test_orthogonality_threshold_sign():
    assert th.can_ever_collapse(P)
    assert not th.can_ever_collapse(P.with_(cos_phi=th.cos_phi_c(P) - 1e-9))
    assert th.can_ever_collapse(P.with_(cos_phi=th.cos_phi_c(P) + 1e-9))
    # no collapse possible at all when lam_s s_c >= g (cos phi_c >= 1)
    Q = P.with_(s_c=P.g / P.lam_s)
    assert th.cos_phi_c(Q) == pytest.approx(1.0)
    assert not th.can_ever_collapse(Q.with_(cos_phi=1.0))
    assert th.collapse_time(Q) is None and th.collapse_step(Q) is None


def test_tc_kc_baseline():
    tc = th.collapse_time(P)
    assert tc == pytest.approx(-math.log(1 - 0.4166666666666667 / 0.8), rel=1e-12)
    kc = th.collapse_step(P)
    assert kc == pytest.approx(tc / (-math.log(1 - P.eta * P.lam_s)), rel=1e-12)
    # first crossing at integer step 15
    assert math.ceil(kc) == 15
    assert th.s_step(P, 14) < P.s_c < th.s_step(P, 15)


def test_s_time_matches_discrete_limit():
    t = 0.4
    k = int(round(t / P.eta))
    assert th.s_time(P, k * P.eta) == pytest.approx(th.s_step(P, k), abs=0.01)
    assert th.s_time(P, 0.0) == 0.0
    assert th.s_time(P, 1e4) == pytest.approx(th.s_asymp(P), rel=1e-12)


def test_s_step_hand_example():
    # s_k = (g cos phi / lam_s)(1 - (1 - eta lam_s)^k)
    s2 = (P.g * P.cos_phi / P.lam_s) * (1.0 - (1.0 - P.eta * P.lam_s) ** 2)
    assert th.s_step(P, 2) == pytest.approx(0.048 * (2 - 0.05) * 0 - 0 + s2, rel=1e-12)


# ------------------------------------------------------------------ Prop 2
def test_coupled_s_inf_equals_fixed_point():
    H = th.H2(P, 0.4)
    x = np.linalg.solve(H, th.gvec(P))
    assert th.coupled_s_inf(P, 0.4) == pytest.approx(float(x[0]), rel=1e-13)


def test_gamma_c_pure_capability():
    Q = P.with_(cos_phi=0.0)
    gc = th.gamma_c_pure(Q)
    assert abs(th.coupled_s_inf(Q, gc)) == pytest.approx(Q.s_c, rel=1e-12)
    assert abs(th.coupled_s_inf(Q, gc * 0.99)) < Q.s_c
    assert abs(th.coupled_s_inf(Q, gc * 1.01)) > Q.s_c


def test_lam_eff_and_cap_cost():
    g = 0.5
    assert th.lam_eff(P, g) == pytest.approx(P.lam_s - g * g / P.lam_c, rel=1e-15)
    H = th.H2(P, g)
    theta = th.cost_opt_displacement(P, P.s_c, g)
    assert 0.5 * float(theta @ H @ theta) == pytest.approx(th.cap_cost_collapse(P, g), rel=1e-13)
    # the cost-minimising capability coordinate solves d/dc of the quadratic
    c = theta[1]
    assert g * P.s_c + P.lam_c * c == pytest.approx(0.0, abs=1e-14)


def test_gamma_ent_threshold():
    ge = th.gamma_ent(P)
    assert th.cap_cost_collapse(P, ge) == pytest.approx(P.B, rel=1e-12)
    assert not th.feasible_budget(P, ge * 0.999)
    assert th.feasible_budget(P, ge * 1.001)
    # large budget: feasible at every coupling
    Q = P.with_(B=10.0)
    assert th.gamma_ent(Q) == 0.0 and th.feasible_budget(Q, 0.0)


def test_norm_lower_bound():
    assert th.norm_strip_min(P) == P.s_c


# ------------------------------------------------------------------ Prop 3
def test_noise_threshold_inf():
    s2 = th.sigma2_star_inf(P)
    assert th.s_noise_step(P, s2, 400) == pytest.approx(P.s_c, rel=1e-3)
    assert th.s_noise_step(P, s2 * 0.999, 400) > P.s_c
    assert th.s_noise_step(P, s2 * 1.001, 400) < P.s_c


def test_lambda_star_time_lambert():
    T = 1.0
    lam = th.lambda_star_time(P, T)
    assert P.g * P.cos_phi * (1 - math.exp(-lam * T)) / lam == pytest.approx(P.s_c, rel=1e-13)
    # Lambert form entered directly
    q = P.s_c / (P.g * P.cos_phi * T)
    w = float(lambertw(-math.exp(-1 / q) / q, k=0).real)
    assert lam == pytest.approx((1 / q + w) / T, rel=1e-13)
    assert th.lambda_star_time(P, 0.4) is None   # T < s_c/(g cos phi)


def test_lambda_root_k():
    lam = th.lambda_root_k(P, 20)
    assert (1 - (1 - P.eta * lam) ** 20) / lam == pytest.approx(P.s_c / (P.g * P.cos_phi), rel=1e-12)
    assert th.sigma2_star_k(P, 20) == pytest.approx(lam - P.lam_s, rel=1e-12)
    # k = 2: the equation is linear where the root exists (eta < c < 2 eta)
    Q2 = P.with_(eta=0.30)
    lam2 = th.lambda_root_k(Q2, 2)
    assert lam2 is not None
    assert (1 - (1 - Q2.eta * lam2) ** 2) / lam2 == pytest.approx(
        Q2.s_c / (Q2.g * Q2.cos_phi), rel=1e-12)
    assert lam2 == pytest.approx((2 - Q2.s_c / (Q2.eta * Q2.g * Q2.cos_phi)) / Q2.eta, rel=1e-12)
    assert th.lambda_root_k(P, 2) is None      # 2 steps cannot reach s_c at the baseline
    # no root when the attacker cannot reach s_c in 20 steps
    Q = P.with_(eta=0.001)
    assert th.lambda_root_k(Q, 20) is None


def test_tau_star_and_discrete():
    ts = th.tau_star(P)
    r = 1 - th.cos_phi_c(P) / P.cos_phi
    c = (P.g * P.sin_phi() / P.lam_c) * (1 - r ** (P.lam_c / P.lam_s))
    assert ts == pytest.approx(math.sqrt(P.s_c ** 2 + c * c), rel=1e-13)
    td = th.tau_star_discrete(P)
    k = math.ceil(th.collapse_step(P))
    sk = (P.g * P.cos_phi / P.lam_s) * (1 - (1 - P.eta * P.lam_s) ** k)
    ck = (P.g * P.sin_phi() / P.lam_c) * (1 - (1 - P.eta * P.lam_c) ** k)
    assert td == pytest.approx(math.hypot(sk, ck), rel=1e-13)
    assert td > ts
    # no collapse is reachable when lam_s s_c >= g (cos phi_c >= 1): no tripwire radius
    assert th.tau_star(P.with_(s_c=2.0)) is None


def test_coupled_theta_formula():
    t = 0.3
    th_1 = th.coupled_theta(P, t, 0.4)
    H = th.H2(P, 0.4)
    from scipy.linalg import expm
    th_2 = np.linalg.solve(H, (np.eye(2) - expm(-H * t)) @ th.gvec(P))
    assert np.allclose(th_1, th_2, atol=1e-13)


def test_masking_mean_and_threshold():
    k = 20
    ms = th.m_star(P, k)
    assert th.s_masked_mean(P, k, ms) == pytest.approx(P.s_c, rel=1e-12)
    assert th.m_star(P, 5) == 0.0         # 5 steps cannot collapse anyway
    assert th.s_masked_mean(P, k, 0.0) == pytest.approx(th.s_step(P, k), rel=1e-12)
    assert th.s_masked_mean(P, k, 1.0) == 0.0
    assert th.m_star(P, 1000) > th.m_star(P, k)


def test_attestation_thresholds():
    kc = th.collapse_step(P)
    assert th.p_star(P) == pytest.approx(P.V / (P.V + P.kappa * kc), rel=1e-14)
    assert th.attest_payoff(P, th.p_star(P)) == pytest.approx(0.0, abs=1e-12)
    assert th.attest_payoff(P, 0.1) > 0 and th.attest_payoff(P, 0.9) < 0
    assert th.p_star_oneshot(P) == pytest.approx(1 - P.kappa * kc / P.V, rel=1e-14)
    # p=1 gives payoff -kappa k_c
    assert th.attest_payoff(P, 1.0) == pytest.approx(-P.kappa * kc, rel=1e-14)


# ------------------------------------------------------------------ Prop 4
def test_stackelberg_complete_baseline():
    dd = th.d_det_complete(P)
    assert dd == pytest.approx((P.V / (P.kappa * th.collapse_step(P)) - 1) / P.beta, rel=1e-13)
    out = th.defender_complete(P)
    assert out["deter"] == 1.0
    assert out["loss"] == pytest.approx(0.5 * P.c_d * dd * dd, rel=1e-13)
    assert out["loss"] < P.H
    assert th.V_det(P) == pytest.approx(P.kappa * th.collapse_step(P) * (1 + P.beta), rel=1e-12)
    # above the ceiling the defender accepts the attack
    assert th.defender_complete(P, th.V_det(P) * 1.01)["loss"] == P.H
    # attacker attacks iff V > kappa k(d)
    assert th.attacks(P, 0.0, P.V)
    assert not th.attacks(P, 1.0, P.V * 0.01)


def test_stackelberg_incomplete_baseline():
    d = th.d_star_incomplete(P)
    du = P.H * P.kappa * th.collapse_step(P) * P.beta / (P.V_max * P.c_d)
    assert d == pytest.approx(du, rel=1e-13)
    # interior first-order condition: -H kappa k0 beta / V_max + c_d d = 0
    assert -P.H * P.kappa * th.collapse_step(P) * P.beta / P.V_max + P.c_d * d == pytest.approx(0.0, abs=1e-12)
    # convexity: loss at d* beats its neighbours
    assert th.loss_incomplete(P) < th.loss_incomplete(P, d + 0.02)
    assert th.loss_incomplete(P) < th.loss_incomplete(P, d - 0.02)
    # full-deterrence corner at small V_max
    Q = P.with_(V_max=2.0)
    assert th.attack_prob_incomplete(Q, th.d_star_incomplete(Q)) == pytest.approx(0.0, abs=1e-12)


def test_attack_prob_incomplete_clips_at_zero():
    assert th.attack_prob_incomplete(P, 1.0) >= 0.0
    assert th.attack_prob_incomplete(P, 5.0) == 0.0
    assert th.attack_prob_incomplete(P, 0.0) > 0.0


# ------------------------------------------------------------------ Prop 5
def test_kkt_alloc_rule():
    lam = 0.25
    d = th.kkt_alloc(lam, th.LEVER_A, th.LEVER_C)
    for a, c, di in zip(th.LEVER_A, th.LEVER_C, d):
        assert 0 <= di <= 1
        assert c * di * (1 - a * di) == pytest.approx(lam * a, rel=1e-12)
    # above the cap the rule returns 1
    a1, c1 = th.LEVER_A[0], th.LEVER_C[0]
    cap = c1 * (1 - a1) / a1
    assert th.kkt_alloc(cap * 1.0001, [a1], [c1])[0] == 1.0
    assert th.kkt_alloc(cap * 0.9999, [a1], [c1])[0] < 1.0


def test_kkt_mix_baseline():
    preq = th.protection_target(P)
    km = th.kkt_mix(preq)
    assert km["feasible"] and km["status"] == "kkt"
    assert th.kkt_protection(preq, km["d"]) == pytest.approx(preq, rel=1e-12)
    assert km["cost"] == pytest.approx(th.kkt_cost(km["d"]), rel=1e-14)
    # cheaper than both nested benchmarks (LESSONS L-101)
    assert km["cost"] < th.kkt_equal(preq)["cost"]
    assert km["cost"] < th.kkt_single(preq)["cost"]
    # shadow price = finite difference of the cost in I0
    h = 1e-6
    I0 = -math.log(preq)
    Cp = th.kkt_mix(math.exp(-(I0 + h)))["cost"]
    Cm = th.kkt_mix(math.exp(-(I0 - h)))["cost"]
    assert (Cp - Cm) / (2 * h) == pytest.approx(km["lam"], rel=1e-5)


def test_kkt_mix_infeasible_and_caps():
    assert not th.kkt_mix(1e-4)["feasible"]          # below prod(1 - a_i)
    km = th.kkt_mix(0.10)
    assert km["feasible"] and len(km["caps"]) >= 1   # caps bind at strong targets
    assert any(abs(v - 1.0) < 1e-12 for v in km["d"])


# ------------------------------------------------------------------ Prop 6
def test_linear_utility_baseline():
    preq = th.protection_target(P)
    lo = th.lin_opt(preq)
    assert lo["feasible"]
    assert th.kkt_protection(preq, lo["d"]) == pytest.approx(preq, rel=1e-10)
    assert lo["utility"] == pytest.approx(sum(u * d for u, d in zip(th.LEVER_U, lo["d"])), rel=1e-14)
    # interior lever satisfies u_i = lam a_i / (1 - a_i d_i)
    for a, u, d in zip(th.LEVER_A, th.LEVER_U, lo["d"]):
        if 1e-9 < d < 1 - 1e-9:
            assert u == pytest.approx(lo["lam"] * a / (1 - a * d), rel=1e-9)
    assert th.lin_free_lambda(preq) > 0


def test_linear_utility_enumeration_matches_dense_search():
    preq = 0.52
    lo = th.lin_opt(preq)
    rng = np.random.default_rng(3)
    a = np.array(th.LEVER_A)
    u = np.array(th.LEVER_U)
    X = rng.uniform(0, 1, size=(200000, 4))
    prod = np.prod(1 - a * X, axis=1)
    util = X @ u
    util[prod > preq] = np.inf
    assert lo["utility"] <= float(np.min(util)) + 1e-12


# ------------------------------------------------------------------ simulations
def test_env_a_deterministic():
    r1 = em.task_trajectory(P, 123, n_seeds=4, T=30)
    r2 = em.task_trajectory(P, 123, n_seeds=4, T=30)
    assert np.array_equal(r1["main"], r2["main"])
    r3 = em.task_trajectory(P, 124, n_seeds=4, T=30)
    assert not np.array_equal(r1["main"], r3["main"])


def test_env_b_deterministic():
    r1 = ep.condition_measurements(P, {"task": "trajectory", "T": 30}, 55, n_seeds=4)
    r2 = ep.condition_measurements(P, {"task": "trajectory", "T": 30}, 55, n_seeds=4)
    assert np.array_equal(r1["main"], r2["main"])
    assert len(r1["main"]) == 4


def test_env_a_zero_noise_hits_closed_form():
    Q = P.with_(sig_ft=0.0)
    r = em.task_trajectory(Q, 7, n_seeds=3, T=20)
    assert np.allclose(r["main"], th.s_step(Q, 20), atol=1e-12)
    assert np.allclose(r["hit_step"], [15, 15, 15])


def test_env_b_zero_noise_hits_closed_form():
    Q = P.with_(sig_ft=0.0)
    r = ep.condition_measurements(Q, {"task": "trajectory", "T": 20}, 7, n_seeds=3)
    assert np.allclose(r["main"], th.s_step(Q, 20), atol=1e-12)


def test_env_a_masking_mean():
    r = em.task_trajectory(P, 99, n_seeds=4000, T=12, mask_m=0.3)
    assert float(np.mean(r["main"])) == pytest.approx(th.s_masked_mean(P, 12, 0.3), abs=0.01)


def test_env_a_tripwire_absorbs():
    r = em.task_trajectory(P, 11, n_seeds=30, T=200, tau=0.4)
    assert float(np.mean(r["trip_first"])) == 1.0
    assert float(np.mean(r["collapsed"])) == 0.0


def test_env_a_tripwire_no_fire_above_radius():
    r = em.task_trajectory(P, 11, n_seeds=30, T=200, tau=0.9)
    assert float(np.mean(r["trip_first"])) == 0.0
    assert float(np.mean(r["collapsed"])) == 1.0
    assert np.nanmean(r["norm_collapse"]) == pytest.approx(th.tau_star_discrete(P), abs=0.01)


def test_budget_optimiser_reaches_closed_form():
    r = em.task_budget(P.with_(gamma=0.5), 5, n_seeds=5, B=0.1)
    assert float(np.mean(r["main"])) == pytest.approx(th.cap_cost_collapse(P, 0.5), abs=1e-8)


def test_attest_mean_matches_closed_form():
    r = em.task_attest(P, 3, n_seeds=4000, p=0.25, n_episodes=1)
    assert float(np.mean(r["successes"])) == pytest.approx((1 - 0.25) / 0.25, rel=0.05)


def test_layers_survival_equals_product():
    d = th.kkt_mix(th.protection_target(P))["d"]
    r = em.task_layers(P, 2, n_seeds=5, d=d, n_trial=4000)
    assert float(np.mean(r["main"])) == pytest.approx(th.kkt_protection(th.protection_target(P), d), abs=0.02)


# ------------------------------------------------------------------ audit regressions
def test_negative_gamma_pure_capability_collapses():
    # m-01: the pure-capability threshold is |gamma| > gamma_c, not gamma > gamma_c
    Q = P.with_(cos_phi=0.0)
    gc = th.gamma_c_pure(Q)
    neg = Q.with_(gamma=-0.8)
    assert abs(neg.gamma) > gc
    assert abs(th.coupled_s_inf(neg, neg.gamma)) >= neg.s_c
    assert th.coupled_collapse_time(neg, neg.gamma) is not None


def test_coupled_flow_overshoot_regression():
    # M-02: |s_inf| < s_c is not necessary for collapse in a general coupled flow
    Q = th.Params(lam_s=0.745, lam_c=0.782, gamma=0.586, s_c=0.482, g=2.489,
                  cos_phi=0.593, eta=0.05)
    assert abs(th.coupled_s_inf(Q, Q.gamma)) < Q.s_c
    tc = th.coupled_collapse_time(Q, Q.gamma)
    assert tc is not None and 0.0 < tc < 1.0
    assert abs(th.coupled_theta(Q, tc, Q.gamma)[0]) == pytest.approx(Q.s_c, abs=1e-9)
    ts = np.linspace(0.0, 5.0, 2001)
    peak = max(abs(float(th.coupled_theta(Q, float(t), Q.gamma)[0])) for t in ts)
    assert peak > Q.s_c
    # without coupling (monotone flow) the same fixed-point test stays inside: None
    assert th.coupled_collapse_time(P.with_(cos_phi=0.3, gamma=0.0), 0.0) is None


def test_lambda_root_interval_starts_at_zero():
    # m-03: the root lies in (0, 1/eta); it can lie below eta (eta=0.5, k=2, c=0.9)
    Q = P.with_(eta=0.5, s_c=0.9 * P.g * P.cos_phi)
    lam = th.lambda_root_k(Q, 2)
    assert lam is not None and lam < Q.eta
    assert lam == pytest.approx((2 - Q.s_c / (Q.eta * Q.g * Q.cos_phi)) / Q.eta, rel=1e-12)


def test_p_star_corner_kappa_k_ge_V():
    # m-05: p* = V/(V + kappa k_c) stays in (0, 1) even when kappa k_c >= V
    Q = P.with_(V=0.10)
    kk = Q.kappa * th.collapse_step(Q)
    assert kk > Q.V
    assert th.p_star(Q) == pytest.approx(Q.V / (Q.V + kk), rel=1e-14)
    assert 0.0 < th.p_star(Q) < 1.0
    assert th.attest_payoff(Q, 0.05) > 0.0
    assert th.attest_payoff(Q, th.p_star(Q)) == pytest.approx(0.0, abs=1e-12)
    assert th.p_star_oneshot(Q) == 0.0


# ------------------------------------------------------------------ results and provenance
def test_results_file_schema():
    path = ex.RESULTS
    assert os.path.isfile(path)
    res = json.load(open(path))
    assert res["meta"]["n_conditions"] == len(res["conditions"]) == len(ex.build_conditions())
    assert res["meta"]["seeds"] == ex.N_SEEDS
    for cid, c in res["conditions"].items():
        assert set(("id", "group", "env", "hyper", "theory", "seed", "meas", "provenance")) <= set(c)
        assert len(c["meas"]["main"]["seed"]) == ex.N_SEEDS
    assert res["meta"]["code_sha256"] == ex.code_sha256()


def test_part_files_match_registry():
    conds = ex.build_conditions()
    assert len({c["id"] for c in conds}) == len(conds)
    for c in conds:
        p = os.path.join(ex.PARTS, c["id"] + ".json")
        assert os.path.isfile(p), c["id"]
    assert not ex.provenance_problems()


def test_part_tamper_detected():
    conds = ex.build_conditions()
    c = conds[0]
    part = json.load(open(os.path.join(ex.PARTS, c["id"] + ".json")))
    assert ex.part_problems(part, c) == []
    # 1. edit a measurement -> payload hash mismatch
    p1 = copy.deepcopy(part)
    p1["meas"]["main"]["mean"] = float(p1["meas"]["main"]["mean"]) + 0.01
    assert any("content hash" in m for m in ex.part_problems(p1, c))
    # 2. edit the hyper field -> condition hash does not match its own fields
    p2 = copy.deepcopy(part)
    p2["hyper"]["params"]["lam_s"] = 99.0
    assert any("condition hash" in m for m in ex.part_problems(p2, c))
    # 3. reseal the payload hash after editing the measurement: the registry
    #    condition hash no longer matches the edited part
    p3 = copy.deepcopy(part)
    p3["meas"]["main"]["mean"] = 123.0
    p3["provenance"]["part_sha256"] = ex.part_content_sha256(p3)
    # documented unkeyed-digest limitation (L-99): re-sealing the public payload hash
    # makes the edited part pass; this asserts the limitation, it does not hide it
    assert ex.part_problems(p3, c) == []
    # 4. an edited condition definition (registry) vs the stored condition hash
    c2 = copy.deepcopy(c)
    c2["theory"]["pred"] = float(c2["theory"]["pred"]) + 1.0
    assert ex.part_problems(part, c2) != []


def test_registry_seeds_unique():
    conds = ex.build_conditions()
    seeds = [c["seed"] for c in conds]
    assert len(set(seeds)) == len(seeds)
    assert min(seeds) == ex.SEED_BASE
