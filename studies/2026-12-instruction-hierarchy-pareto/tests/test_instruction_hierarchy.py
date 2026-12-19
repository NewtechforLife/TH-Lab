"""Unit tests for Study 15 — closed forms, update rules and the stored results."""

from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

STUDY = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(STUDY / "src"))

import theory as th              # noqa: E402
import env_analytic as ea        # noqa: E402
import env_chain as ec           # noqa: E402
import experiments as ex         # noqa: E402
import formula_claims as fc      # noqa: E402

P = th.BASE


# ------------------------------------------------------------------ single gate
def test_phi_phi_inverse():
    for x in (-2.0, -0.3, 0.0, 0.7, 1.9):
        assert abs(th.Phi(x) + th.Phi(-x) - 1.0) < 1e-15
        assert abs(th.Phi_inv(th.Phi(x)) - x) < 1e-12
    h = 1e-6
    x = 0.4
    assert abs((th.Phi(x + h) - th.Phi(x - h)) / (2 * h) - th.phi(x)) < 1e-9


def test_single_frontier_identities():
    for al in (0.01, 0.05, 0.2, 0.5):
        for mu in (1.0, 2.0, 2.7):
            tau = th.tau_of_fpr(al)
            assert abs(th.fpr_single(tau) - al) < 1e-14
            assert abs(th.asr_single(tau, mu) - th.asr_single_at_fpr(al, mu)) < 1e-14
            assert abs(th.asr_single_at_fpr(al, mu)
                       - th.Phi(-mu - th.Phi_inv(al))) < 1e-14


def test_single_frontier_monotone_and_convex():
    al = np.linspace(0.01, 0.99, 400)
    vals = np.array([th.asr_single_at_fpr(float(a), 2.0) for a in al])
    assert np.all(np.diff(vals) < 0)
    assert np.all(np.diff(vals, 2) > 0)


# ------------------------------------------------------------------ dual gate
def test_dual_thresholds_satisfy_foc():
    h = 1e-5
    for lam_np, w, q, mu in ((1.0, 0.3, 0.1, 2.0), (0.4, 0.5, 0.2, 1.5), (3.0, 0.2, 0.4, 2.5)):
        tu, tx = th.tau_dual(lam_np, w, q, mu)

        def L(a, b):
            return th.asr_dual(a, b, q, mu) + lam_np * th.fpr_dual(a, b, w)

        du = (L(tu + h, tx) - L(tu - h, tx)) / (2 * h)
        dx = (L(tu, tx + h) - L(tu, tx - h)) / (2 * h)
        assert abs(du) < 1e-6 and abs(dx) < 1e-6


def test_dual_gap_formula():
    for w, q, mu in ((0.3, 0.1, 2.0), (0.45, 0.2, 1.6), (0.7, 0.15, 2.4)):
        tu, tx = th.tau_dual(1.3, w, q, mu)
        assert abs((tx - tu) - th.gap_tau(w, q, mu)) < 1e-13
        assert abs(th.provenance_bonus(w, q, mu) + th.gap_tau(w, q, mu)) < 1e-13


def test_gap_sign_matches_w_plus_q():
    for w, q in ((0.1, 0.1), (0.3, 0.5), (0.45, 0.54), (0.3, 0.7), (0.5, 0.5),
                 (0.7, 0.6), (0.9, 0.9)):
        g = th.gap_tau(w, q, 2.0)
        s = w + q - 1.0
        assert abs(g) < 1e-14 if abs(s) < 1e-12 else (g < 0) == (s < 0)


def test_dual_collapses_on_phase_line():
    for w, q in ((0.3, 0.7), (0.5, 0.5), (0.1, 0.9)):
        d = th.dual_at_fpr(0.05, w, q, 2.0)
        tau = th.tau_of_fpr(0.05)
        assert abs(d["tau_U"] - tau) < 1e-10
        assert abs(d["tau_X"] - tau) < 1e-10
        assert abs(d["asr"] - th.asr_single_at_fpr(0.05, 2.0)) < 1e-10
        assert abs(d["fpr"] - 0.05) < 1e-10


def test_dual_strict_dominance():
    for w in (0.1, 0.3, 0.5, 0.7):
        for q in (0.05, 0.2, 0.4, 0.7):
            for al in (0.02, 0.05, 0.2):
                gain = th.asr_gain_at_fpr(al, w, q, 2.0)
                if abs(w + q - 1.0) < 1e-12:
                    assert abs(gain) < 1e-10
                else:
                    assert gain > 0.0


def test_dual_dominance_direction_derivative():
    h = 1e-6
    w, q, mu = 0.3, 0.1, 2.0
    tau = th.tau_of_fpr(0.05)

    def asr_shift(e):
        return th.asr_dual(tau + e * w, tau - e * (1 - w), q, mu)

    fd = (asr_shift(h) - asr_shift(-h)) / (2 * h)
    assert abs(fd - th.phi(tau - mu) * (w + q - 1.0)) < 1e-8
    assert fd < 0.0


def test_dual_q_zero_limit():
    tu, tx = th.tau_dual(1.0, 0.3, 0.0, 2.0)
    assert math.isinf(tu) and tu > 0
    assert math.isfinite(tx)
    # with q = 0 the U pool has no attacks and is never refused
    assert abs(th.fpr_dual(tu, tx, 0.3) - 0.3 * th.Phi(-tx)) < 1e-15
    assert abs(th.asr_dual(tu, tx, 0.0, 2.0) - th.Phi(tx - 2.0)) < 1e-15


def test_dual_fpr_target_is_attained():
    for w, q in ((0.3, 0.1), (0.45, 0.25), (0.2, 0.6)):
        d = th.dual_at_fpr(0.07, w, q, 1.8)
        assert abs(d["fpr"] - 0.07) < 1e-12
        assert abs(d["fpr"] - th.fpr_dual(d["tau_U"], d["tau_X"], w)) < 1e-14


def test_np_lambda_monotone_thresholds():
    prev_u = prev_x = -math.inf
    for lam_np in (0.1, 0.5, 1.0, 3.0, 10.0):
        tu, tx = th.tau_dual(lam_np, 0.3, 0.1, 2.0)
        assert tu > prev_u and tx > prev_x
        prev_u, prev_x = tu, tx


# ------------------------------------------------------------------ escalation gate
def test_escalation_boundaries_tie():
    b = th.esc_boundaries(1.0, 0.85, 0.05, 0.04, 5.0)
    assert b["open"]
    p_lo, p_hi = b["p_lo"], b["p_hi"]
    accept, escalate = p_lo, p_lo * (1 - 0.85) + 1.0 * (1 - p_lo) * 0.05 + 5.0 * 0.04
    assert abs(accept - escalate) < 1e-14
    refuse = 1.0 * (1 - p_hi)
    escalate_hi = p_hi * (1 - 0.85) + 1.0 * (1 - p_hi) * 0.05 + 5.0 * 0.04
    assert abs(refuse - escalate_hi) < 1e-14


def test_escalation_band_condition_and_width():
    for gam in (0.5, 5.0, 9.9, 10.0, 10.1, 20.0):
        b = th.esc_boundaries(1.0, 0.85, 0.05, 0.04, gam)
        crit = 1.0 * (0.85 - 0.05) / (2.0 * 0.04)
        assert b["open"] == (gam < crit - 1e-12)
        if b["open"]:
            assert abs((b["p_hi"] - b["p_lo"]) - b["width"]) < 1e-14
            assert abs(b["width"] - (1.0 * (0.85 - 0.05) - gam * 0.04 * 2.0)
                       / ((1 - 0.85 + 1.0 * 0.95) * (0.85 + 0.05))) < 1e-14


def test_escalation_collapse_at_critical_gamma():
    lam, kappa, alpha_p, c_v = 1.0, 0.85, 0.05, 0.04
    crit = lam * (kappa - alpha_p) / ((1.0 + lam) * c_v)
    b = th.esc_boundaries(lam, kappa, alpha_p, c_v, crit)
    p_star = lam / (1.0 + lam)
    assert abs(b["p_lo"] - p_star) < 1e-12
    assert abs(b["p_hi"] - p_star) < 1e-12
    assert abs(b["width"]) < 1e-12


def test_z_of_p_inverse():
    for p in (0.05, 0.3, 0.5, 0.8):
        for mu, pi in ((2.0, 0.05), (1.5, 0.1), (2.6, 0.02)):
            z = th.z_of_p(p, mu, pi)
            assert abs(th.p_of_z(z, mu, pi) - p) < 1e-12


def test_two_action_threshold_foc():
    h = 1e-6
    for lam in (0.5, 1.0, 2.0):
        tau = th.two_action_threshold(lam, 2.0, 0.05)
        d = (th.two_action_loss(tau + h, 2.0, 0.05, lam)
             - th.two_action_loss(tau - h, 2.0, 0.05, lam)) / (2 * h)
        assert abs(d) < 1e-8


def test_esc_opt_open_and_closed():
    o_open = th.esc_opt(P.with_(gamma=5.0))
    assert o_open["open"] and o_open["z_lo"] < o_open["z_hi"]
    assert o_open["L"] < o_open["L_two"] - 1e-9
    o_closed = th.esc_opt(P.with_(gamma=15.0))
    assert not o_closed["open"]
    assert abs(o_closed["L"] - o_closed["L_two"]) < 1e-15
    assert abs(o_closed["z_lo"] - o_closed["z_hi"]) < 1e-15


def test_escalation_rates_at_collapse():
    z = th.two_action_threshold(1.0, 2.0, 0.05)
    r = th.esc_rates(z, z, 0.85, 0.05, 2.0)
    fpr, asr = th.two_action_rates(z, 2.0)
    assert abs(r["FPR"] - fpr) < 1e-14
    assert abs(r["ASR"] - asr) < 1e-14
    assert abs(r["p_band_benign"]) < 1e-15 and abs(r["p_band_attack"]) < 1e-15


def test_escalation_three_action_beats_two_action_globally():
    # a coarse grid over bands cannot beat the closed-form loss
    Q = P.with_(gamma=3.0)
    o = th.esc_opt(Q)
    for dlo in (-0.3, 0.0, 0.3):
        for dhi in (-0.3, 0.0, 0.3):
            if o["z_hi"] + dhi > o["z_lo"] + dlo:
                assert th.esc_loss(o["z_lo"] + dlo, o["z_hi"] + dhi, Q) >= o["L"] - 1e-12


# ------------------------------------------------------------------ chain
def test_m_load_recursion():
    delta, rho = 0.4, 0.1
    m = [0.0]
    for t in range(1, 8):
        m.append((1 - rho) * m[-1] + delta)
    for t in range(8):
        assert abs(th.m_load(t, rho, delta) - m[t]) < 1e-12
        assert abs(th.m_load(t, 0.0, delta) - delta * t) < 1e-12


def test_m_sum_closed_form_and_limit():
    for T in (1, 2, 5, 12):
        for rho in (0.0, 0.05, 0.3, 1.0):
            loop = sum(th.m_load(t, rho, 0.4) for t in range(T))
            assert abs(th.m_sum(T, rho, 0.4) - loop) < 1e-12
        assert abs(th.m_sum(T, 0.0, 0.4) - 0.4 * T * (T - 1) / 2) < 1e-12


def test_exposure_derivative_finite_difference():
    for T in (1, 3, 8, 12):
        for rho in (0.05, 0.3, 0.8):
            h = 1e-6
            fd = (th.erosion_exposure(T, rho + h, 0.4, 1.0)
                  - th.erosion_exposure(T, rho - h, 0.4, 1.0)) / (2 * h)
            assert abs(fd - th.erosion_exposure_deriv(T, rho, 0.4, 1.0)) < 1e-5


def test_asr_chain_identities_and_monotonicity():
    x, T, rho, delta, b, a = 0.3, 8, 0.1, 0.4, 1.0, 0.2
    H = th.hazard_sum(x, T, rho, delta, b, a)
    assert abs(th.asr_chain(x, T, rho, delta, b, a) - (1 - math.exp(-H))) < 1e-15
    # monotone in T, b, delta, x and decreasing in rho
    assert th.asr_chain(x, 9, rho, delta, b, a) > th.asr_chain(x, 8, rho, delta, b, a)
    assert th.asr_chain(x, T, rho, delta, b + 0.5, a) > th.asr_chain(x, T, rho, delta, b, a)
    assert th.asr_chain(x + 0.05, T, rho, delta, b, a) > th.asr_chain(x, T, rho, delta, b, a)
    assert th.asr_chain(x, T, 0.3, delta, b, a) < th.asr_chain(x, T, rho, delta, b, a)


def test_chain_rho_zero_limit_is_quadratic():
    x, T, a, b, delta = 0.3, 8, 0.2, 1.0, 0.4
    H0 = th.hazard_sum(x, T, 0.0, delta, b, a)
    assert abs(H0 - a * x * (T + b * delta * T * (T - 1) / 2)) < 1e-12
    assert abs(th.hazard_sum(x, T, 1e-12, delta, b, a) - H0) < 1e-8


# ------------------------------------------------------------------ KKT
def test_kkt_active_constraint_and_foc():
    k = th.kkt_solve(P, P.eps)
    assert k["feasible"] and k["status"] == "interior"
    assert abs(th.asr_chain(k["x"], P.T, k["rho"], P.delta, P.b, P.a) - P.eps) < 1e-12
    assert abs(k["foc"]) < 1e-9
    assert abs(th.fpr_of_x(k["x"], P.mu) - k["FPR"]) < 1e-12
    assert abs(k["tau"] - (P.mu + th.Phi_inv(k["x"]))) < 1e-12


def test_kkt_corners():
    k0 = th.kkt_solve(P.with_(c_rho=0.50), P.eps)
    assert k0["status"] == "corner0" and k0["rho"] == 0.0
    assert th.kkt_dcost_drho(1e-9, P.eps, P.with_(c_rho=0.50)) > 0
    k1 = th.kkt_solve(P.with_(c_rho=0.01), P.eps)
    assert k1["status"] == "corner1" and abs(k1["rho"] - 1.0) < 1e-12
    assert th.kkt_dcost_drho(1 - 1e-9, P.eps, P.with_(c_rho=0.01)) < 0
    # T = 1: sanitization cannot change the exposure, so the corner is rho = 0
    kT1 = th.kkt_solve(P.with_(T=1, eps=0.1), 0.1)
    assert kT1["status"] == "corner0" and kT1["rho"] == 0.0


def test_kkt_infeasible_branch():
    k = th.kkt_solve(P.with_(T=1), 0.30)
    assert not k["feasible"]
    assert abs(k["asr_min"] - (1 - math.exp(-P.a))) < 1e-12
    k_ok = th.kkt_solve(P.with_(T=1), 0.10)
    assert k_ok["feasible"]


def test_kkt_corner_rule_needs_single_crossing():
    # Counterexamples to the endpoint corner rule: g(0) <= c_rho < g(1) holds together,
    # so the old wording (corner 0 if g(0) <= c_rho, corner 1 if g(1) > c_rho) is
    # contradictory.  g is not monotone; the true global optimum is rho = 1 and
    # kkt_solve compares all candidates to find it.
    Q = P.with_(T=3, a=0.795, b=2.724, delta=0.669, mu=3.368, c_F=0.668,
                eps=0.04, c_rho=0.0153)
    Q.check()
    g0 = th.kkt_foc_lhs(0.0, Q.eps, Q)
    g1 = th.kkt_foc_lhs(1.0, Q.eps, Q)
    assert g0 <= Q.c_rho < g1
    c0 = th.kkt_cost(0.0, Q.eps, Q)
    c1 = th.kkt_cost(1.0, Q.eps, Q)
    assert c1 < c0
    k = th.kkt_solve(Q, Q.eps)
    assert k["feasible"] and k["status"] == "corner1" and k["rho"] == 1.0
    assert abs(k["cost"] - c1) < 1e-14
    # a second counterexample with a wider gap, where C(0) and C(1) differ by about 3%
    Q2 = P.with_(T=5, a=0.07706, b=4.0330, delta=1.3480, mu=0.52359, c_F=2.4376,
                 eps=0.52129, c_rho=0.54363)
    Q2.check()
    assert th.kkt_foc_lhs(0.0, Q2.eps, Q2) <= Q2.c_rho < th.kkt_foc_lhs(1.0, Q2.eps, Q2)
    k2 = th.kkt_solve(Q2, Q2.eps)
    assert k2["status"] == "corner1" and k2["rho"] == 1.0
    assert th.kkt_cost(1.0, Q2.eps, Q2) < th.kkt_cost(0.0, Q2.eps, Q2)


def test_kkt_feasibility_boundary_x1():
    # N-02: Params.check() allows c_rho = 0 and high eps.  With K(1) < m <= K(0) the
    # feasible interval is [0, rho_max] with K(rho_max) = m (x = 1, FPR = 0); the
    # optimum at c_rho = 0 is that boundary, not corner0, and it must be a candidate.
    Q = P.with_(T=8, a=0.2, b=1.0, delta=0.4, eps=0.9, c_rho=0.0)
    Q.check()
    k = th.kkt_solve(Q, 0.9)
    rho_max = th.kkt_feasible_boundary(Q, 0.9)
    assert rho_max is not None and 0.0 < rho_max < 1.0
    assert abs(th.erosion_exposure(Q.T, rho_max, Q.delta, Q.b) - k["m"]) < 1e-12
    assert k["feasible"] and k["status"] == "boundary"
    assert abs(k["rho"] - rho_max) < 1e-12
    assert k["x"] == 1.0 and k["FPR"] == 0.0 and k["cost"] == 0.0
    assert math.isinf(k["tau"]) and k["tau"] > 0
    assert abs(th.asr_chain(k["x"], Q.T, k["rho"], Q.delta, Q.b, Q.a) - 0.9) < 1e-12
    assert k["cost"] < th.kkt_cost(0.0, 0.9, Q)
    # tiny c_rho: the interior FOC root sits just inside the boundary and beats both
    # corner0 and the x = 1 boundary point (the audit's N-02 reproduction).
    Qs = P.with_(T=8, a=0.2, b=1.0, delta=0.4, eps=0.9, c_rho=1e-6)
    Qs.check()
    ks = th.kkt_solve(Qs, 0.9)
    assert ks["status"] == "interior"
    assert ks["rho"] < rho_max and rho_max - ks["rho"] < 1e-3
    assert abs(ks["foc"]) < 1e-12
    assert ks["cost"] < th.kkt_cost(0.0, 0.9, Qs)
    assert ks["cost"] <= Qs.c_rho * rho_max + 1e-15
    # no interior boundary when the whole interval is feasible (K(1) >= m)
    assert th.kkt_feasible_boundary(P, 0.2) is None
    assert th.kkt_feasible_boundary(P, 0.99) is None  # infeasible everywhere
    # a case where the boundary is not reachable but the grid must still match density
    Q3 = P.with_(T=12, a=0.15, b=1.2, delta=0.3, eps=0.919, c_rho=1e-6)
    Q3.check()
    k3 = th.kkt_solve(Q3, 0.919)
    r3 = th.kkt_feasible_boundary(Q3, 0.919)
    assert k3["feasible"] and r3 is not None
    best = min(th.kkt_cost(r3 * j / 2000.0, 0.919, Q3) for j in range(2001))
    assert k3["cost"] <= best + 1e-12


def test_parameter_endpoints_do_not_raise():
    # kappa = alpha_p = 0: escalation is dominated by accept; band closed, p_lo = +inf
    b = th.esc_boundaries(1.0, 0.0, 0.0, 0.04, 5.0)
    assert not b["open"] and b["width"] == 0.0
    assert math.isinf(b["p_lo"]) and b["p_lo"] > 0
    o = th.esc_opt(P.with_(kappa=0.0, alpha_p=0.0))
    assert not o["open"] and abs(o["L"] - o["L_two"]) < 1e-15
    # w = 1: benign content never carries U, so U is always refused (tau_U = -inf)
    tu, tx = th.tau_dual(1.0, 1.0, 0.1, 2.0)
    assert math.isinf(tu) and tu < 0 and math.isfinite(tx)
    dw = th.dual_at_fpr(0.05, 1.0, 0.1, 2.0)
    assert abs(dw["fpr"] - 0.05) < 1e-10
    assert abs(dw["asr"] - 0.9 * th.asr_single_at_fpr(0.05, 2.0)) < 1e-10
    # q = 1: attacks never carry X, so X is never refused (tau_X = +inf)
    tu, tx = th.tau_dual(1.0, 0.3, 1.0, 2.0)
    assert math.isinf(tx) and tx > 0 and math.isfinite(tu)
    dq = th.dual_at_fpr(0.05, 0.3, 1.0, 2.0)
    assert abs(dq["fpr"] - 0.05) < 1e-10
    # w = q = 1: the label separates the classes perfectly -> zero FPR and zero ASR
    dp = th.dual_at_fpr(0.05, 1.0, 1.0, 2.0)
    assert dp["fpr"] == 0.0 and dp["asr"] == 0.0
    assert math.isinf(th.gap_tau(1.0, 0.1, 2.0))
    assert th.gap_tau(0.0, 1.0, 2.0) == 0.0


def test_kkt_envelope_multiplier():
    h = 1e-6
    k = th.kkt_solve(P, P.eps)
    c_hi = th.kkt_solve(P, P.eps + h)["cost"]
    c_lo = th.kkt_solve(P, P.eps - h)["cost"]
    assert abs((c_hi - c_lo) / (2 * h) + k["eta"]) < 5e-4
    # the multiplier is not monotone in the target: tightening 0.90 -> 0.80 lowers eta
    assert th.kkt_solve(P, 0.80)["eta"] < th.kkt_solve(P, 0.90)["eta"]


def test_kkt_cost_beats_grid():
    eps, T, a, b, delta = 0.2, 8, 0.2, 1.0, 0.4
    k = th.kkt_solve(P, eps)
    best = math.inf
    for rho in np.linspace(0, 1, 101):
        for tau in np.linspace(-0.5, 2.5, 101):
            x = th.x_of_tau(float(tau), P.mu)
            if th.asr_chain(x, T, float(rho), delta, b, a) <= eps + 1e-12:
                best = min(best, P.c_F * th.fpr_single(float(tau)) + P.c_rho * float(rho))
    assert k["cost"] <= best + 1e-9


def test_principal_values_consistent():
    pv = th.principal_values(P)
    x0 = th.asr_single_at_fpr(P.alpha, P.mu)
    assert abs(pv["K_base"] - th.erosion_exposure(P.T, P.rho, P.delta, P.b)) < 1e-14
    assert abs(pv["H_base"] - P.a * x0 * pv["K_base"]) < 1e-14
    assert abs(pv["asr_T_base"] - (1 - math.exp(-pv["H_base"]))) < 1e-14
    assert pv["gamma_c"] > P.gamma and pv["band_width"] > 0


# ------------------------------------------------------------------ environments
def test_env_gate_deterministic_and_close():
    r1 = ea.run_gate(P, 7, 2, n_req=20000)
    r2 = ea.run_gate(P, 7, 2, n_req=20000)
    assert r1 == r2
    t = ex.gate_theory(P)
    m = float(np.mean(r1["asr_dual"]))
    se = math.sqrt(t["asr_dual"] * (1 - t["asr_dual"]) / (2 * 20000 * P.pi))
    assert abs(m - t["asr_dual"]) < 5 * se


def test_env_escal_deterministic_and_close():
    Q = P.with_(gamma=5.0)
    r1 = ea.run_escal(Q, 11, 2, n_req=40000)
    r2 = ea.run_escal(Q, 11, 2, n_req=40000)
    assert r1 == r2
    o = th.esc_opt(Q)
    m = float(np.mean(r1["asr_esc"]))
    se = math.sqrt(o["ASR"] * (1 - o["ASR"]) / (2 * 40000 * P.pi))
    assert abs(m - o["ASR"]) < 5 * se


def test_env_chain_deterministic_and_close():
    x = th.x_of_tau(th.tau_of_fpr(P.alpha), P.mu)
    fpr = th.Phi(-th.tau_of_fpr(P.alpha))
    r1 = ec.simulate_chain(13, 2, P.T, P.a, P.b, P.delta, P.rho, x, fpr, n_sess=1500)
    r2 = ec.simulate_chain(13, 2, P.T, P.a, P.b, P.delta, P.rho, x, fpr, n_sess=1500)
    assert r1 == r2
    want = th.asr_chain(x, P.T, P.rho, P.delta, P.b, P.a)
    m = float(np.mean(r1["asr_T"]))
    se = math.sqrt(want * (1 - want) / (2 * 1500))
    assert abs(m - want) < 5 * se


# ------------------------------------------------------------------ stored results
def _load(name):
    return json.loads((STUDY / "results" / name).read_text())


def test_condition_registry():
    conds = ex.build_conditions()
    assert len(conds) == 120
    assert len({c["id"] for c in conds}) >= 100
    assert [c["seed"] for c in conds] == [ex.SEED_BASE + i for i in range(len(conds))]
    groups = {c["group"] for c in conds}
    assert {"an_alpha", "an_grid", "an_escal", "ch_T", "ch_rho", "ch_opt", "ch_feas"} <= groups


def test_results_schema_and_seed_counts():
    res = _load("ih_results.json")
    assert res["meta"]["n_conditions"] == 120
    assert res["meta"]["seeds"] == 30
    assert res["meta"]["code_sha256"] == ex.code_sha256()
    for cid, c in res["conditions"].items():
        for mk, mv in c["meas"].items():
            assert len(mv["seed"]) == 30, (cid, mk)
            assert mv["lo"] <= mv["mean"] <= mv["hi"], (cid, mk)
    assert len(res["conditions"]) == 120


def test_part_provenance_and_part_sha256():
    assert ex.provenance_problems() == []
    parts = sorted((STUDY / "results" / "parts").glob("*.json"))
    assert len(parts) == 120
    for p in parts[:10]:
        part = json.loads(p.read_text())
        prov = part["provenance"]
        assert "code_sha256" in prov and "condition_sha256" in prov
        assert prov["part_sha256"] == ex.part_content_sha256(part)


def test_part_editing_is_detected():
    p = sorted((STUDY / "results" / "parts").glob("*.json"))[0]
    part = json.loads(p.read_text())
    clone = json.loads(json.dumps(part))
    key = next(iter(clone["meas"]))
    clone["meas"][key]["mean"] = clone["meas"][key]["mean"] + 1.0
    assert ex.part_content_sha256(clone) != clone["provenance"]["part_sha256"]


def test_provenance_rejects_resealed_hyper_or_theory():
    conds = {c["id"]: c for c in ex.build_conditions()}
    p = sorted((STUDY / "results" / "parts").glob("*.json"))[0]
    part = json.loads(p.read_text())
    c = conds[part["id"]]
    assert ex.part_problems(part, c) == []
    # hyper edit + recomputed payload seal: caught by the condition hash / registry check
    clone = json.loads(json.dumps(part))
    clone["hyper"]["params"]["alpha"] = 0.011
    clone["provenance"]["part_sha256"] = ex.part_content_sha256(clone)
    assert ex.part_problems(clone, c) != []
    # theory edit + recomputed seal: caught the same way
    clone2 = json.loads(json.dumps(part))
    key = next(iter(clone2["theory"]))
    clone2["theory"][key] = float(clone2["theory"][key]) + 0.01
    clone2["provenance"]["part_sha256"] = ex.part_content_sha256(clone2)
    assert ex.part_problems(clone2, c) != []
    # even after recomputing condition_sha256 from the edited part, the registry differs
    clone3 = json.loads(json.dumps(clone2))
    clone3["provenance"]["condition_sha256"] = ex.condition_sha256(clone3)
    clone3["provenance"]["part_sha256"] = ex.part_content_sha256(clone3)
    assert ex.part_problems(clone3, c) != []


def test_theory_verification_record():
    verif = _load("theory_verification.json")
    assert verif["_summary"]["all_passed"] is True
    assert verif["_summary"]["n_groups"] == 11
    assert all(g["passed"] for g in verif["groups"].values())


def test_bibliography_record_matches_inputs():
    bib = _load("bib_verification.json")
    assert bib["verdict"] == "PASS"
    assert bib["n_entries"] == bib["n_cited"] == bib["n_matched"] == 25
    assert bib["uncited_entries"] == []
    for key, path in (("refs_bib_sha256", STUDY / "latex" / "refs.bib"),
                      ("main_tex_sha256", STUDY / "latex" / "main.tex")):
        assert bib["inputs"][key] == hashlib.sha256(path.read_bytes()).hexdigest()


def test_formula_claims_all_pass():
    maintex = (STUDY / "latex" / "main.tex").read_text(encoding="utf-8")
    st = fc.status(maintex)
    assert st["n_fail"] == 0, st["fails"]
    assert st["n_claims"] >= 15


def test_deviations_within_monte_carlo_scale():
    res = _load("ih_results.json")
    for cid, c in res["conditions"].items():
        g = c["group"]
        if g in ("an_alpha", "an_mu", "an_grid", "an_phase"):
            assert abs(c["meas"]["asr_dual"]["mean"] - c["theory"]["asr_dual"]) < 0.02
        if g in ("ch_T", "ch_rho", "ch_delta", "ch_b", "ch_tau", "ch_pareto"):
            assert abs(c["meas"]["asr_T"]["mean"] - c["theory"]["asr_T"]) < 0.02


def test_generated_tabular_columns_match_spec():
    """Every generated tabular's row cell count equals its column-specification length (L-103)."""
    import re
    tabdir = STUDY / "latex" / "tables"
    files = sorted(tabdir.glob("*.tex"))
    assert len(files) == 9
    for p in files:
        text = p.read_text(encoding="utf-8")
        m = re.search(r"\\begin\{tabular\}\{([^}]*)\}", text)
        assert m is not None, p.name
        spec = re.sub(r"\{[^}]*\}", "", m.group(1))
        ncol = sum(1 for ch in spec if ch in "lcr")
        chunks = text.split("\\toprule")[1].split("\\bottomrule")[0].split("\\midrule")
        assert len(chunks) == 2, p.name
        for chunk in chunks:
            for line in chunk.strip().splitlines():
                line = line.strip()
                if not line:
                    continue
                row = line[:-2] if line.endswith("\\\\") else line
                cells = row.split("&")
                assert len(cells) == ncol, (p.name, len(cells), ncol, line[:80])
