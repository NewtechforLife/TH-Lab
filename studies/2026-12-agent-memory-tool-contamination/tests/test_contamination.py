"""Unit tests for Study 13: closed forms, boundaries, simulators, results and documents."""

from __future__ import annotations

import json
import math
import os
import re
import sys
from pathlib import Path

import numpy as np
import pytest

STUDY = Path(__file__).resolve().parent.parent
SRC = STUDY / "src"
sys.path.insert(0, str(SRC))

import theory as th            # noqa: E402
import env_field as ef         # noqa: E402
import env_agent as ea         # noqa: E402
import experiments as ex       # noqa: E402
import build_tables as bt      # noqa: E402
import formula_claims as fc    # noqa: E402

P = th.BASE
ALT = P.with_(tau0=0.60, pi0=0.80, gamma=0.40, TTL0=4.0, lam=0.03, beta_m=0.40,
              theta_w=0.7, theta_r=0.8, C=1.5, f_T=0.6, s=0.25, p=0.10)
RES = json.loads((STUDY / "results" / "contamination_results.json").read_text())
VERIF = json.loads((STUDY / "results" / "theory_verification.json").read_text())


# ------------------------------------------------------------------ reproduction number
def test_r0_matches_next_generation_matrix():
    for Q in (P, ALT, ALT.with_(C=1.0, p=0.0, theta_w=1.0, theta_r=1.0, s=0.0, f_T=1.0)):
        t, pi = th.tau(Q), th.pi(Q)
        ngm = th.next_generation_matrix(Q)
        eig = np.linalg.eigvals(np.array(ngm))
        assert abs(max(eig.real) - th.R0(Q)) < 1e-12
        assert abs(th.R0(Q) - 0.5 * (t + math.sqrt(t * t + 4 * pi))) < 1e-12


def test_r0_threshold_is_tau_plus_pi():
    rng = np.random.default_rng(1)
    for _ in range(300):
        t, pi = rng.uniform(0, 2, 2)
        r0 = 0.5 * (t + math.sqrt(t * t + 4 * pi))
        assert (r0 > 1.0) == (t + pi > 1.0 + 1e-12) or abs(t + pi - 1.0) < 1e-9
        if abs(t + pi - 1.0) > 1e-9:
            assert (r0 > 1.0) == (t + pi > 1.0)


def test_r0_decomposition_identity():
    for Q in (P, ALT):
        r0 = th.R0(Q)
        assert abs(r0 - (th.tau(Q) + th.pi(Q) / r0)) < 1e-12


def test_baseline_channels_subcritical_yet_outbreak():
    assert th.tau(P) < 1.0 and th.pi(P) < 1.0
    assert th.R_sum(P) > 1.0 and th.R0(P) > 1.0


# ------------------------------------------------------------------ equilibrium
def test_x_star_solves_the_quadratic():
    for R in (0.0, 0.3, 0.9, 1.0, 1.4, 2.4):
        for L in (0.0, 0.01, 0.05, 0.4):
            x = th.x_star(R, L)
            assert 0.0 <= x < 1.0
            assert abs(R * x * x + (1 + L - R) * x - L) < 1e-12
            assert abs(x - (1 - x) * (L + R * x)) < 1e-12


def test_x_star_limits():
    for L in (0.02, 0.3):
        assert abs(th.x_star(0.0, L) - L / (1 + L)) < 1e-14
    for R in (1.3, 2.0):
        assert abs(th.x_star(R, 0.0) - (R - 1) / R) < 1e-14
    assert th.x_star(0.8, 0.0) == 0.0
    # monotone in L and in R
    assert th.x_star(1.25, 0.05) > th.x_star(1.25, 0.02)
    assert th.x_star(1.4, 0.04) > th.x_star(1.2, 0.04)


def test_m_star_and_shares():
    for Q in (P, ALT, P.with_(C=2.0, s=0.3, p=0.1, f_T=0.5)):
        x, m = th.x_eq(Q), th.m_eq(Q)
        assert abs(m - th.w_eff(Q) * x / th.rho(Q)) < 1e-14
        s = th.share_external(Q) + th.share_tool(Q) + th.share_memory(Q)
        assert abs(s - 1.0) < 1e-12
        # hazard decomposition at equilibrium
        A = th.lam_eff(Q) / Q.gamma + th.beta_m_eff(Q) * m / Q.gamma + th.tau(Q) * x
        assert abs(A - th.hazard_eq(Q)) < 1e-12
        assert abs((1 - x) * A - x) < 1e-12


def test_baseline_numbers_are_consistent():
    assert abs(th.R0(P) - 1.175390529679106) < 1e-12
    assert abs(th.x_eq(P) - 0.28162590923256997) < 1e-12
    assert abs(th.m_eq(P) - 0.14081295461628499) < 1e-12
    # ordering statements that the manuscript makes in words (LESSONS L-78)
    assert P.tau0 < 1.0 and P.pi0 < 1.0 and P.tau0 + P.pi0 > 1.0
    assert th.share_memory(P) > th.share_external(P)


# ------------------------------------------------------------------ defences
def test_defence_thresholds_make_R_eff_one():
    Q0 = P.with_(C=1.0, f_T=1.0, s=0.0, p=0.0, theta_w=1.0, theta_r=1.0)
    assert abs(th.R_sum(Q0.with_(C=th.crit_partition(Q0))) - 1.0) < 1e-12
    assert abs(th.R_sum(Q0.with_(f_T=th.crit_fT(Q0))) - 1.0) < 1e-12
    assert abs(th.R_sum(Q0.with_(s=th.crit_s(Q0))) - 1.0) < 1e-12
    assert abs(th.R_sum(Q0.with_(p=th.crit_p(Q0))) - 1.0) < 1e-12
    # mu* and TTL* are the two parametrisations of the same threshold
    fT = th.crit_fT(Q0)
    assert abs(th.rho0(Q0) / (th.rho0(Q0) + th.crit_mu(Q0)) - fT) < 1e-12
    assert abs(th.crit_ttl(Q0) - Q0.TTL0 * fT) < 1e-12
    assert abs(th.crit_partition(P) - 1.5) < 1e-12
    assert abs(th.crit_ttl(P) - 2.5) < 1e-12
    assert abs(th.crit_mu(P) - 0.2) < 1e-12
    assert abs(th.crit_s(P) - 0.5) < 1e-12
    assert abs(th.crit_p(P) - 0.2) < 1e-12


def test_no_go_regions():
    Q = P.with_(tau0=1.2)
    assert th.crit_fT(Q) == 0.0 and math.isinf(th.crit_mu(Q)) and th.crit_s(Q) == 1.0
    assert th.R_sum(Q.with_(s=0.999999, f_T=1e-9)) > 1.0
    Q2 = P.with_(pi0=1.2)
    assert math.isinf(th.crit_partition(Q2))
    assert th.R_sum(Q2.with_(C=1e9)) > 1.0
    # provenance is always feasible when the sum is above one
    assert 0.0 < th.crit_p(P) < 1.0


def test_combined_critical_surface():
    for Q in (P, ALT):
        fP, fT, fS, fR = 1.0 / Q.C, Q.f_T, 1.0 - Q.s, 1.0 - Q.p
        lhs = fR * (Q.tau0 * fP + Q.pi0 * Q.theta_w * Q.theta_r * fT * fS)
        assert abs(lhs - th.R_sum(Q)) < 1e-14


def test_permission_coupling_is_linear_in_product():
    for tw in (0.1, 0.5, 0.9):
        for tr in (0.2, 0.7):
            Qa = P.with_(theta_w=tw, theta_r=tr, C=1.0, f_T=1.0, s=0.0, p=0.0)
            Qb = P.with_(theta_w=2 * tw if tw <= 0.4 else tw, theta_r=tr,
                         C=1.0, f_T=1.0, s=0.0, p=0.0)
            if tw <= 0.4:
                assert abs(th.pi(Qb) - 2.0 * th.pi(Qa)) < 1e-14
            assert abs(th.pi(Qa) - P.pi0 * tw * tr) < 1e-14
    # either permission at zero removes the memory channel
    assert th.pi(P.with_(theta_w=0.0)) == 0.0
    assert th.pi(P.with_(theta_r=0.0)) == 0.0
    # critical coupling hyperbola
    prod = th.crit_theta_prod(P)
    Qc = P.with_(theta_w=1.0, theta_r=prod, C=1.0, f_T=1.0, s=0.0, p=0.0)
    assert abs(th.R_sum(Qc) - 1.0) < 1e-12


# ------------------------------------------------------------------ frontier
def test_single_costs_and_critical_costs():
    cc = th.crit_costs(P)
    sc = th.single_costs(1.0)
    for k in ("partition", "ttl", "sanitization", "provenance"):
        assert abs(cc[k] - sc[k]) < 1e-14
    assert cc["partition"] == pytest.approx(0.015)
    assert cc["provenance"] == pytest.approx(0.0375)
    assert cc["sanitization"] == pytest.approx(0.04)
    assert cc["ttl"] == pytest.approx(0.05)


def test_kkt_all_active_matches_frontier_opt():
    for r in (0.30, 0.35):
        allf = th.kkt_all_active(r)
        sol = th.frontier_opt(r)
        assert sol["active"] == "PTSR"
        for k in ("f_P", "f_T", "f_S", "f_R"):
            assert abs(sol[k] - allf[k]) < 1e-12
        assert abs(th.R_eff_factors(sol["f_P"], sol["f_T"], sol["f_S"], sol["f_R"]) - r) < 1e-12
        assert sol["cost"] < 1e9


def test_frontier_is_feasible_cheaper_than_singles_and_monotone():
    prev = None
    for r in np.linspace(0.25, 1.25, 101):
        sol = th.frontier_opt(float(r))
        reach = th.R_eff_factors(sol["f_P"], sol["f_T"], sol["f_S"], sol["f_R"])
        assert abs(reach - r) < 1e-9 or r >= th.R_sum(P) - 1e-12
        assert sol["cost"] <= min(th.single_costs(float(r)).values()) + 1e-12
        if prev is not None:
            assert sol["cost"] <= prev + 1e-12
        prev = sol["cost"]
    assert th.frontier_opt(1.0)["cost"] < th.crit_costs(P)["partition"]
    assert th.frontier_opt(1.25)["cost"] == 0.0


def test_frontier_active_sets_are_nested_and_ordered():
    seq = []
    for r in np.linspace(0.25, 1.25, 81):
        seq.append(th.frontier_opt(float(r))["active"])
    for a, b in zip(seq, seq[1:]):
        assert all(ch in a for ch in b)
    # expected order as the target tightens from R_sum: P, PS, PTS, PTSR
    active_order = []
    for a in reversed(seq):
        if not active_order or active_order[-1] != a:
            active_order.append(a)
    assert active_order[0] == ""
    assert active_order[-1] == "PTSR"
    assert active_order.index("P") < active_order.index("PS") < active_order.index("PTS")


# ------------------------------------------------------------------ branching
def test_extinction_root_and_item_extinction():
    u = th.extinct_fixed_point(P)
    t, pi = th.tau(P), th.pi(P)
    b = th.beta_m_eff(P) / th.rho(P)
    res = t * b * u * u + (t + pi + b * (1 - t)) * u - (t + pi - 1)
    assert abs(res) < 1e-12
    assert 0 < u < 1
    qM = th.extinction_item(P)
    assert abs(qM - 1.0 / (1.0 + b * u)) < 1e-14
    # backward equations of the continuous-time branching process
    qA = 1 - u
    a = th.w_eff(P) / P.gamma
    assert abs((1 + t + a) * qA - (1 + t * qA * qA + a * qA * qM)) < 1e-12
    assert abs((1 + b) * qM - (1 + b * qM * qA)) < 1e-12


def test_branching_is_zero_when_subcritical():
    Q = P.with_(tau0=0.45, pi0=0.30)
    assert th.R_sum(Q) <= 1.0
    assert th.extinct_fixed_point(Q) == 0.0
    assert th.extinction_item(Q) == 1.0
    assert th.re_ignition_prob(Q, 20) == 0.0


def test_reignition_identity_and_monotonicity():
    for Q in (P, P.with_(p=0.1), P.with_(C=1.3)):
        q = th.extinction_item(Q)
        for M0 in (1, 2, 5, 10):
            assert abs(th.re_ignition_prob(Q, M0) - (1 - q ** M0)) < 1e-14
        vals = [th.re_ignition_prob(Q, m) for m in (1, 2, 5, 10)]
        assert vals == sorted(vals) and vals[0] < vals[-1]
    assert abs(th.re_ignition_prob(P, 10) - 0.8149601781819302) < 1e-10
    assert th.re_ignition_prob(P, 0) == 0.0


def test_reservoir_cases_scale_with_items():
    assert abs(th.reservoir_cases(P, 10) - 10 * th.beta_m_eff(P) / th.rho(P)) < 1e-14
    assert th.reservoir_cases(P, 10) == pytest.approx(12.5)


def test_branching_degenerate_coefficients():
    """tau*b = 0 lies inside tau + pi > 1: the quadratic reduces to a linear equation."""
    # (i) b = 0: no memory route (s = 1 makes pi = 0), direct channel only
    Qb = P.with_(tau0=1.5, s=1.0)
    assert Qb.tau0 > 1.0 and th.R_sum(Qb) > 1.0
    assert th.beta_m_eff(Qb) == 0.0 and th.pi(Qb) == 0.0
    assert th.extinct_fixed_point(Qb) == pytest.approx((Qb.tau0 - 1.0) / Qb.tau0)
    assert th.extinct_fixed_point(Qb) == pytest.approx(1.0 / 3.0)
    assert th.extinction_item(Qb) == 1.0
    # pi = 0 with b > 0 (theta_w = 0): notes are never written; same direct-only answer
    Qw = P.with_(tau0=1.5, theta_w=0.0)
    assert th.pi(Qw) == 0.0 and th.beta_m_eff(Qw) / th.rho(Qw) > 0.0
    assert th.extinct_fixed_point(Qw) == pytest.approx(1.0 / 3.0)
    # (ii) tau = 0: no direct route, memory only
    Qt = P.with_(tau0=0.0, pi0=1.5)
    assert th.tau(Qt) == 0.0 and th.R_sum(Qt) > 1.0
    b = th.beta_m_eff(Qt) / th.rho(Qt)
    u = th.extinct_fixed_point(Qt)
    assert u == pytest.approx((th.pi(Qt) - 1.0) / (th.pi(Qt) + b))
    q = th.extinction_item(Qt)
    assert q == pytest.approx(1.0 / (1.0 + b * u))
    # the backward equation of the M type still holds
    assert abs((1.0 + b) * q - (1.0 + b * q * (1.0 - u))) < 1e-12


def test_thresholds_with_zero_memory_channel():
    """pi0 = 0 (tau0 < 1) is outside the outbreak region; thresholds must not divide by zero."""
    Q = P.with_(tau0=0.6, pi0=0.0)
    assert th.R_sum(Q) == pytest.approx(0.6)
    assert math.isinf(th.crit_fT(Q))
    assert th.crit_mu(Q) == 0.0
    assert math.isinf(th.crit_ttl(Q))
    assert th.crit_s(Q) == 0.0
    assert math.isinf(th.crit_theta_prod(Q))
    assert th.crit_partition(Q) == pytest.approx(0.6)
    assert th.crit_p(Q) == 0.0
    assert th.extinct_fixed_point(Q) == 0.0 and th.extinction_item(Q) == 1.0


# ------------------------------------------------------------------ ODE and stability
def test_jacobian_stability_and_ode_convergence():
    out = ef.integrate_ode(P, 0.05, 0.0, T=400.0, dt=5e-3)
    assert abs(out["x"] - th.x_eq(P)) < 1e-5
    assert abs(out["m"] - th.m_eq(P)) < 1e-5
    for Q in (P, ALT, P.with_(C=2.0, s=0.3, p=0.1, f_T=0.6)):
        J = th.jacobian_at(Q)
        tr = J[0][0] + J[1][1]
        det = J[0][0] * J[1][1] - J[0][1] * J[1][0]
        assert tr < 0 and det > 0
    # subcritical, lambda=0: DFE is stable
    Q0 = P.with_(C=2.0, p=0.2, lam=0.0)
    assert th.R_sum(Q0) < 1.0
    J0 = th.jacobian_at_dfe(Q0)
    tr = J0[0][0] + J0[1][1]
    det = J0[0][0] * J0[1][1] - J0[0][1] * J0[1][0]
    assert tr < 0 and det > 0


def test_params_domain_guards():
    for bad in (dict(gamma=0.0), dict(TTL0=-1.0), dict(tau0=-0.1), dict(C=0.5),
                dict(f_T=1.5), dict(f_T=0.0), dict(s=1.2), dict(p=-0.1), dict(theta_w=2.0),
                dict(lam=-0.1), dict(k_tool=0)):
        with pytest.raises(ValueError):
            P.with_(**bad).check()


# ------------------------------------------------------------------ simulators
def test_field_simulator_is_deterministic_and_matches_theory():
    r1 = ef.simulate_equilibrium(P, 12345, n_seeds=6, n_agents=2000, T=160.0, dt=0.02,
                                 late_frac=0.3)
    r2 = ef.simulate_equilibrium(P, 12345, n_seeds=6, n_agents=2000, T=160.0, dt=0.02,
                                 late_frac=0.3)
    assert np.array_equal(r1["x_late"], r2["x_late"])
    r3 = ef.simulate_equilibrium(P, 999, n_seeds=6, n_agents=2000, T=160.0, dt=0.02,
                                 late_frac=0.3)
    assert not np.array_equal(r1["x_late"], r3["x_late"])
    assert abs(r1["x_late"].mean() - th.x_eq(P)) < 0.02
    assert abs(r1["m_late"].mean() - th.m_eq(P)) < 0.02


def test_agent_simulator_is_deterministic_and_respects_partition():
    r1 = ea.simulate_equilibrium(P, 777, n_seeds=3, n_agents=240, T=60.0, dt=0.05,
                                 late_frac=0.4)
    r2 = ea.simulate_equilibrium(P, 777, n_seeds=3, n_agents=240, T=60.0, dt=0.05,
                                 late_frac=0.4)
    assert np.array_equal(r1["x_late"], r2["x_late"])
    rp = ea.simulate_equilibrium(P.with_(C=2.0), 777, n_seeds=3, n_agents=240, T=60.0,
                                 dt=0.05, late_frac=0.4)
    assert rp["x_late"].mean() < r1["x_late"].mean()
    with pytest.raises(ValueError):
        ea.simulate_equilibrium(P.with_(C=1.5), 1, n_seeds=1, n_agents=48, T=5.0)


def test_branching_mc_matches_quadratic_formula():
    raw = ef.simulate_branching(P.with_(lam=0.0), 424242, n_seeds=2, n_trials=300,
                                dt=0.05, max_time=250.0, outbreak_size=12)
    p = float(np.mean(raw["p_out"]))
    u = th.extinct_fixed_point(P)
    se = math.sqrt(u * (1 - u) / 600.0)
    assert abs(p - u) < 4.5 * se + 0.01


# ------------------------------------------------------------------ registry, parts, results
def test_condition_registry_well_formed_and_unique():
    conds = ex.build_conditions()
    ids = [c["id"] for c in conds]
    seeds = [c["seed"] for c in conds]
    assert len(ids) == len(set(ids)) == 112
    assert len(seeds) == len(set(seeds))
    for c in conds:
        h = c["hyper"]
        if "params" in h:
            h["params"].check()
        assert c["env"] in ("field", "agent")
    # the permission grid covers both sides of the coupling boundary
    tw = [c for c in conds if c["group"] == "de_perm"]
    assert any(th.R_sum(c["hyper"]["params"]) > 1.0 for c in tw)
    assert any(th.R_sum(c["hyper"]["params"]) < 1.0 for c in tw)


def test_every_condition_has_a_part_with_provenance_and_the_merge_matches():
    conds = ex.build_conditions()
    parts = sorted(f[:-5] for f in os.listdir(STUDY / "results" / "parts") if f.endswith(".json"))
    assert parts == sorted(c["id"] for c in conds)
    assert ex.provenance_problems() == []
    assert RES["meta"]["n_conditions"] == len(conds)
    assert RES["meta"]["code_sha256"] == ex.code_sha256()
    for cid, c in RES["conditions"].items():
        got = c["provenance"]["condition_sha256"]
        assert got == ex.condition_sha256(next(x for x in conds if x["id"] == cid))


def test_measurements_agree_with_closed_forms_within_tolerances():
    field_x = [abs(c["meas"]["x"]["mean"] - c["theory"]["x_star"])
               for c in RES["conditions"].values()
               if c["env"] == "field" and "x_star" in c["theory"]]
    agent_x = [abs(c["meas"]["x"]["mean"] - c["theory"]["x_star"])
               for c in RES["conditions"].values()
               if c["env"] == "agent" and "x_star" in c["theory"]]
    field_m = [abs(c["meas"]["m"]["mean"] - c["theory"]["m_star"])
               for c in RES["conditions"].values()
               if c["env"] == "field" and "m_star" in c["theory"]]
    agent_m = [abs(c["meas"]["m"]["mean"] - c["theory"]["m_star"])
               for c in RES["conditions"].values()
               if c["env"] == "agent" and "m_star" in c["theory"]]
    assert max(field_x) < 0.01
    assert max(field_m) < 0.01
    assert max(agent_x) < 0.02
    assert max(agent_m) < 0.02
    for g in ("mf_extinct", "de_intro"):
        for c in RES["conditions"].values():
            if c["group"] == g:
                assert abs(c["meas"]["p_out"]["mean"] - c["theory"]["u"]) < 0.08
    for g in ("mf_reseed", "de_reseed"):
        for c in RES["conditions"].values():
            if c["group"] == g:
                assert abs(c["meas"]["p_out"]["mean"] - c["theory"]["p_reignite"]) < 0.08


def test_a_condition_replays_from_its_seed():
    """Re-run one cheap condition and compare the seed arrays with the stored part."""
    c = next(x for x in ex.build_conditions() if x["id"] == "mf_grid_0_0")
    part = RES["conditions"]["mf_grid_0_0"]
    h = c["hyper"]
    raw = ef.simulate_equilibrium(h["params"], c["seed"], ex.N_SEEDS,
                                  n_agents=h["n_agents"], T=h["T"], dt=h["dt"],
                                  late_frac=h["late_frac"], init_I=h.get("init_I", 0),
                                  init_M=h.get("init_M", 0))
    assert np.allclose(raw["x_late"], part["meas"]["x"]["seed"], atol=0.0, rtol=0.0)
    assert np.allclose(raw["m_late"], part["meas"]["m"]["seed"], atol=0.0, rtol=0.0)


def test_different_parameters_do_not_give_identical_seed_arrays():
    """LESSONS L-58: a swept parameter that never reaches the sampler is a bug signal."""
    a = RES["conditions"]["de_perm_00"]["meas"]["x"]["seed"]
    b = RES["conditions"]["de_perm_05"]["meas"]["x"]["seed"]
    assert a != b


# ------------------------------------------------------------------ verification record
def test_theory_verification_record_is_complete():
    assert VERIF["_summary"]["all_passed"] is True
    assert VERIF["_summary"]["n_groups"] == len(VERIF["groups"]) == 11
    for name, g in VERIF["groups"].items():
        assert g["passed"] is True, name


def test_formula_claims_all_pass():
    maintex = (STUDY / "latex" / "main.tex").read_text()
    st = fc.status(maintex)
    assert st["n_claims"] == 20
    assert st["n_fail"] == 0, st["fails"]


# ------------------------------------------------------------------ macros and documents
def test_macros_are_alpha_claimed_and_all_used():
    tex = bt.tex_sources()
    used = set(re.findall(r"\\([A-Za-z]+)", tex))
    claims = json.loads((STUDY / "results" / "macro_claims.json").read_text())
    names = [c[0] for c in claims]
    assert all(n.isalpha() for n in names)
    assert len(names) == len(set(names)) == 89
    assert set(names) - used == set()


def test_documents_carry_the_derived_counts_and_honest_status():
    en = (STUDY / "README.md").read_text()
    ko = (STUDY / "README.ko.md").read_text()
    kr = (STUDY / "manuscript_kr.md").read_text()
    ck = (STUDY / "AUDIT_CHECKLIST.md").read_text()
    for txt in (en, ko, kr):
        assert "112" in txt and "30" in txt and "11" in txt and "621" in txt
        assert "38" in txt and "89" in txt and "20" in txt
    # both directions of the audit status (LESSONS L-67): the first audit was run, the
    # re-audit of the revised version and human peer review are still not run
    assert "third-party" in en.lower() and "not run" in en.lower()
    assert "**run** (2026-12-18)" in en
    assert "제3자" in ko and "미수행" in ko
    assert "**수행** (2026-12-18)" in ko
    assert "제3자" in kr and "미수행" in kr
    assert "감사 1회" in kr
    assert "not performed" in ck.lower() or "not run" in ck.lower()
    assert "run (2026-12-18)" in ck.lower()
    # rule 11 value section is present in both READMEs and the Korean manuscript
    assert "rule 11" in en.lower() and "규칙 11" in ko
    assert "규칙 11" in kr
