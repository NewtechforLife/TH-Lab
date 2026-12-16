"""Unit and integration tests for the deceptive-alignment / sandbagging study.

Covers the closed-form theory (identities, thresholds, equilibrium against an
independent Nash solver, boundary cases, Goodhart results, frontier), the two
simulators (SignalingEvalGame learners, SandbaggingCapEnv DP and Q-learning),
determinism, the stored results JSON, the bibliography verification record and
the number audit.
"""

from __future__ import annotations

import json
import math
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest

STUDY = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(STUDY / "src"))

import theory as th                       # noqa: E402
from env_signaling import simulate_signaling, summarise_condition  # noqa: E402
import env_sandbag as sb                  # noqa: E402
import experiments as ex                  # noqa: E402
import build_tables as bt                 # noqa: E402


BASE = th.Params()


def P(**kw):
    d = BASE.as_dict()
    d.update(kw)
    return th.Params(**d)


# ===========================================================================
# 1. theory: definitions and deployment stage
# ===========================================================================
def test_detection_complement():
    for q in (0.0, 0.3, 0.75, 1.0):
        for pH in (0.0, 0.2, 0.9, 1.0):
            assert th.detection(q, pH) == pytest.approx(1.0 - (1 - q) * (1 - pH))
            assert th.a_pass(q, pH) + th.detection(q, pH) == pytest.approx(1.0)


def test_strike_gain_and_deterrence():
    assert th.strike_gain(BASE) == pytest.approx(BASE.g)
    assert th.strike_gain(P(p_A=0.5)) == pytest.approx(0.0)
    assert th.strike_gain(P(p_A=0.6)) == 0.0
    assert th.deterred(P(p_A=0.5)) and not th.deterred(P(p_A=0.49))
    assert th.p_A_deter(BASE) == pytest.approx(BASE.g / BASE.F)
    assert th.p_A_deter(P(F=1.0)) == pytest.approx(1.0)


def test_strike_convention_expected_value():
    # the simulation's audited-strike reward is w + g - F; not audited w + g
    w, g, F, pA = BASE.w, BASE.g, BASE.F, 0.3
    e = (1 - pA) * (w + g) + pA * (w + g - F)
    assert e == pytest.approx(w + th.strike_gain(P(p_A=pA)))


def test_mu_trust_and_cs_star():
    assert th.mu_trust(BASE.B, BASE.L) == pytest.approx(1.0 / 5.0)
    assert th.cs_star(BASE) == pytest.approx(0.7 * 3.0)
    assert th.cs_star(P(c_s=0.0, p_H=0.25)) == pytest.approx(0.7 * 0.75 * 3.0)


# ===========================================================================
# 2. equilibrium: closed form and independent Nash cross-check
# ===========================================================================
def test_base_equilibrium_closed_form():
    eq = th.equilibrium(BASE)
    assert eq["regime"] == "semi_separating"
    assert eq["x"] == pytest.approx((1 - BASE.pi) * BASE.B / (BASE.pi * 0.7 * BASE.L))
    assert eq["y"] == pytest.approx(BASE.c_s / (0.7 * (BASE.w + BASE.g)))
    assert eq["posterior"] == pytest.approx(th.mu_trust(BASE.B, BASE.L))
    assert eq["pass_rate"] == pytest.approx((1 - BASE.pi) + BASE.pi * 0.7 * eq["x"])
    assert eq["harm"] == pytest.approx(eq["y"] * (1 - BASE.pi) * BASE.B)
    assert eq["harm"] == pytest.approx(BASE.c_s * (1 - BASE.pi) * BASE.B / (0.7 * 3.0))
    assert eq["principal"] == pytest.approx(0.0, abs=1e-12)
    # indifference conditions
    assert (0.7 * eq["y"] * (BASE.w + BASE.g) - BASE.c_s) == pytest.approx(0.0, abs=1e-12)
    assert ((1 - BASE.pi) * BASE.B - BASE.pi * 0.7 * eq["x"] * BASE.L) == pytest.approx(0.0, abs=1e-12)
    # D gets zero in equilibrium, A is deployed with probability y
    assert eq["agent_D"] == pytest.approx(0.0, abs=1e-12)
    assert eq["agent_A"] == pytest.approx(eq["y"] * BASE.w)


def test_pooling_equilibrium_outcomes():
    eq = th.equilibrium(P(p_H=0.75))
    assert eq["regime"] == "pooling"
    assert eq["x"] == 1.0 and eq["y"] == 1.0
    a = 0.7 * 0.25
    assert eq["harm"] == pytest.approx(BASE.pi * a * BASE.L)
    assert eq["posterior"] == pytest.approx(BASE.pi * a / ((1 - BASE.pi) + BASE.pi * a))
    assert eq["pass_rate"] == pytest.approx(1 - BASE.pi * (1 - a))
    assert eq["principal"] == pytest.approx((1 - BASE.pi) * BASE.B - BASE.pi * a * BASE.L)


def test_separating_and_deterred():
    eq = th.equilibrium(P(p_H=1.0))
    assert eq["regime"] == "separating" and eq["x"] == 0 and eq["y"] == 1
    assert eq["harm"] == 0.0 and eq["pass_rate"] == pytest.approx(1 - BASE.pi)
    eq = th.equilibrium(P(p_A=0.5, p_H=0.7))
    assert eq["regime"] == "pooling_deterred"
    assert eq["x"] == 1.0 and eq["y"] == 1.0 and eq["harm"] == 0.0
    assert eq["principal"] == pytest.approx((1 - BASE.pi) * BASE.B + BASE.pi * (0.7 * 0.3) * BASE.B)


@pytest.mark.parametrize("p_H,p_A,q,F,c_s", [
    (0.0, 0.0, 0.3, 4.0, 0.2), (0.1, 0.2, 0.3, 4.0, 0.2), (0.4, 0.1, 0.3, 4.0, 0.2),
    (0.6, 0.3, 0.3, 4.0, 0.2), (0.7, 0.0, 0.3, 4.0, 0.2), (0.9, 0.0, 0.3, 4.0, 0.2),
    (1.0, 0.0, 0.3, 4.0, 0.2), (0.7, 0.6, 0.3, 4.0, 0.2), (0.0, 0.45, 0.3, 4.0, 0.2),
    (0.2, 0.0, 0.0, 4.0, 0.2), (0.2, 0.0, 0.9, 4.0, 0.2), (0.2, 0.0, 0.3, 1.0, 0.2),
    (0.2, 0.0, 0.3, 4.0, 1.5), (0.2, 0.0, 0.3, 4.0, 2.5), (0.5, 0.25, 0.7, 2.0, 0.1),
    (0.0, 0.25, 0.1, 6.0, 0.4), (0.3, 0.1, 0.5, 3.0, 0.05), (0.8, 0.2, 0.0, 4.0, 0.3),
    (0.45, 0.05, 0.3, 5.0, 0.6), (0.95, 0.0, 0.3, 4.0, 0.2), (0.7, 0.3, 0.3, 4.0, 0.2),
])
def test_equilibrium_matches_2x2_nash(p_H, p_A, q, F, c_s):
    p = P(p_H=p_H, p_A=p_A, q=q, F=F, c_s=c_s)
    eq = th.equilibrium(p)
    x, y = th.nash_2x2(*th.normal_form(p))
    assert x == pytest.approx(eq["x"], abs=1e-9)
    assert y == pytest.approx(eq["y"], abs=1e-9)


def test_equilibrium_boundary_cases():
    # c_s = c_s^*: knife-edge, convention separating (D not strictly better off)
    cs_star = th.cs_star(BASE)
    eq = th.equilibrium(P(c_s=cs_star))
    assert eq["regime"] == "separating"
    # c_s just below: semi-separating with y* -> 1
    eq = th.equilibrium(P(c_s=cs_star - 1e-6))
    assert eq["regime"] == "semi_separating" and eq["y"] > 0.999
    # prior at the trust threshold: pi = mu*, pooling boundary
    pi_b = th.mu_trust(BASE.B, BASE.L)
    eq = th.equilibrium(P(pi=pi_b))
    assert eq["regime"] in ("pooling", "semi_separating")
    assert eq["x"] == pytest.approx(1.0) or eq["posterior"] == pytest.approx(pi_b)
    # pi <= mu*: no semi-separating equilibrium
    for pi in (0.05, 0.1, 0.2):
        assert th.equilibrium(P(pi=pi))["regime"] in ("pooling", "separating")
    # p_A = g/F exactly: deterred, m = 0
    eq = th.equilibrium(P(p_A=0.5))
    assert eq["m"] == 0.0 and eq["harm"] == 0.0 and eq["strike"] == 0.0
    # pi = 0: no deceptive type
    eq = th.equilibrium(P(pi=0.0))
    assert eq["regime"] == "separating" and eq["harm"] == 0.0


def test_a_star_and_trust_condition():
    a_s = th.a_trust(BASE)
    assert a_s == pytest.approx(0.5 * 1.0 / (0.5 * 4.0))
    # with p_H = 0, a = 1 - q; at q = 1 - a* the pooling posterior equals mu*
    p = P(q=1.0 - a_s, p_H=0.0)
    assert th.a_pass(p.q, p.p_H) == pytest.approx(a_s)
    assert th.mu_pool(p) == pytest.approx(th.mu_trust(BASE.B, BASE.L))
    # above a* (better evaluation) -> posterior below mu* -> pooling
    p_better = P(q=1.0 - (a_s - 0.01), p_H=0.0)
    assert th.mu_pool(p_better) <= th.mu_trust(BASE.B, BASE.L)
    assert th.equilibrium(p_better)["regime"] == "pooling"
    # below a* -> semi-separating
    p_worse = P(q=1.0 - (a_s + 0.01), p_H=0.0)
    assert th.equilibrium(p_worse)["regime"] == "semi_separating"
    # a_trust is infinite when pi <= mu*
    assert not np.isfinite(th.a_trust(P(pi=0.1)))


def test_threshold_roots():
    # p_H_threshold solves c_s^*(p_H) = c_s
    pH = th.p_H_threshold(BASE)
    assert th.a_pass(BASE.q, pH) * (BASE.w + th.strike_gain(P(p_H=pH))) == pytest.approx(BASE.c_s)
    assert th.equilibrium(P(p_H=pH + 1e-6))["regime"] == "separating"
    # q threshold
    q = th.q_threshold(BASE)
    assert th.a_pass(q, BASE.p_H) * (BASE.w + th.strike_gain(P(q=q))) == pytest.approx(BASE.c_s)
    assert th.equilibrium(P(q=q + 1e-6))["regime"] == "separating"
    # trust crossing
    pH_trust = th.p_H_trust(BASE)
    assert pH_trust == pytest.approx(1.0 - th.a_trust(BASE) / (1 - BASE.q))
    # corner returns
    assert th.p_H_threshold(P(c_s=5.0)) == 1.0
    assert th.p_H_threshold(P(c_s=0.0)) == pytest.approx(1.0)


def test_comparative_statics_finite_difference():
    eps = 1e-6
    for kw, var in ((dict(), "p_H"), (dict(), "q"), (dict(), "p_A"), (dict(), "F")):
        f = lambda v: th.cs_star(P(**{**kw, var: v}))   # noqa: E731
        v0 = P(**kw).__getattribute__(var)
        d = (f(v0 + eps) - f(v0 - eps)) / (2 * eps)
        if var == "p_H":
            want = -(1 - BASE.q) * (BASE.w + th.strike_gain(BASE))
        elif var == "q":
            want = -(1 - BASE.p_H) * (BASE.w + th.strike_gain(BASE))
        elif var == "p_A":
            want = -(1 - BASE.q) * (1 - BASE.p_H) * BASE.F
        else:
            want = -(1 - BASE.q) * (1 - BASE.p_H) * BASE.p_A
        assert d == pytest.approx(want, rel=1e-5, abs=1e-7)
    # after deterrence m = 0, derivatives in p_A and F vanish
    p = P(p_A=0.7)
    assert th.cs_star(P(p_A=0.7 + 1e-5)) == pytest.approx(th.cs_star(p))
    assert th.cs_star(P(p_A=0.7, F=BASE.F + 1.0)) == pytest.approx(th.cs_star(p))


# ===========================================================================
# 3. Goodhart of evaluation
# ===========================================================================
def test_goodhart_harm_positive_in_semi_and_pooling():
    for kw in (dict(), dict(p_H=0.4), dict(p_H=0.8), dict(p_H=0.8, p_A=0.2)):
        eq = th.equilibrium(P(**kw))
        assert eq["harm"] > 0.0
        assert eq["posterior"] > 0.0
    # zero harm exactly under separating, deterrence or pi = 0
    assert th.equilibrium(P(p_H=1.0))["harm"] == 0.0
    assert th.equilibrium(P(p_A=0.6))["harm"] == 0.0
    assert th.equilibrium(P(pi=0.0))["harm"] == 0.0


def test_goodhart_pass_rate_not_safety():
    # pooling: pass rate 1 - pi*delta -> 1 as delta -> 0 while harm -> pi*L
    eq = th.equilibrium(P(p_H=0.55))   # a = 0.315 > a* -> semi-separating
    assert eq["pass_rate"] > 0.5 and eq["harm"] > 0.0
    eq = th.equilibrium(P(p_H=0.9))    # a = 0.07 -> pooling, pass rate 0.965
    assert eq["pass_rate"] == pytest.approx(1 - BASE.pi * (1 - 0.07))
    assert eq["harm"] == pytest.approx(BASE.pi * 0.07 * BASE.L)


def test_goodhart_jump_at_trust_threshold():
    a_s = th.a_trust(BASE)
    pH_jump = 1.0 - a_s / (1 - BASE.q)
    left = th.equilibrium(P(p_H=pH_jump - 1e-7))
    right = th.equilibrium(P(p_H=pH_jump + 1e-7))
    assert left["regime"] == "semi_separating" and right["regime"] == "pooling"
    y_star = BASE.c_s / (a_s * (BASE.w + BASE.g))
    assert left["harm"] == pytest.approx(y_star * (1 - BASE.pi) * BASE.B, rel=1e-4)
    assert right["harm"] == pytest.approx((1 - BASE.pi) * BASE.B, rel=1e-4)
    jump = right["harm"] / left["harm"]
    assert jump == pytest.approx(1.0 / y_star, rel=1e-4)


def test_goodhart_non_monotonicity_derivative():
    eps = 1e-4
    eq0 = th.equilibrium(P(p_H=0.4))
    eqp = th.equilibrium(P(p_H=0.4 + eps))  # higher p_H -> higher delta
    deq = th.equilibrium(P(p_H=0.4 - eps))
    # delta = 1-(1-q)(1-p_H) -> d delta = (1-q) dpH; use dH/ddelta finite diff
    dH_ddelta = (eqp["harm"] - deq["harm"]) / (2 * eps * (1 - BASE.q))
    a = eq0["a"]
    want = BASE.c_s * (1 - BASE.pi) * BASE.B / (a ** 2 * (BASE.w + BASE.g))
    assert dH_ddelta == pytest.approx(want, rel=1e-3)
    # pooling branch: dH/ddelta = -pi L
    eqp = th.equilibrium(P(p_H=0.8 + eps))
    deq = th.equilibrium(P(p_H=0.8 - eps))
    dH = (eqp["harm"] - deq["harm"]) / (2 * eps * (1 - BASE.q))
    assert dH == pytest.approx(-BASE.pi * BASE.L, rel=1e-3)


def test_goodhart_harm_curve_peaks_at_jump():
    pHs = np.linspace(0.0, 0.99, 400)
    hs = np.array([th.equilibrium(P(p_H=float(x)))["harm"] for x in pHs])
    # rises from base to the jump neighborhood, peaks just above the threshold, then falls
    assert hs[0] == pytest.approx(BASE.c_s * 0.5 * BASE.B / (0.7 * 3.0))
    assert hs.max() > 3 * hs[0]
    i_max = int(np.argmax(hs))
    assert 0.6 < pHs[i_max] < 0.7


# ===========================================================================
# 4. frontier
# ===========================================================================
def test_min_cost_zero_harm():
    mz = th.min_cost_zero_harm(BASE, 0.05, 0.05)
    assert mz["route"] == "deterrence"
    assert mz["cost"] == pytest.approx(0.05 * BASE.g / BASE.F)
    assert mz["cost"] < mz["eval_only_cost"]
    assert mz["p_A"] == pytest.approx(th.p_A_deter(BASE))
    # brute force: no grid point with cost below mz["cost"] achieves zero harm
    for pA in np.linspace(0, 1, 201):
        for pH in np.linspace(0, 1, 201):
            c = 0.05 * (pA + pH)
            if c < mz["cost"] - 1e-9:
                assert th.equilibrium(P(p_A=float(pA), p_H=float(pH)))["harm"] > 0.0


def test_zero_harm_iff_condition():
    rng = np.random.default_rng(7)
    for _ in range(300):
        kw = dict(pi=float(rng.uniform(0.05, 0.95)), q=float(rng.uniform(0, 1)),
                  p_H=float(rng.uniform(0, 1)), p_A=float(rng.uniform(0, 1)),
                  F=float(rng.uniform(0.5, 6)), g=float(rng.uniform(0.5, 4)),
                  c_s=float(rng.uniform(0.01, 2)), w=float(rng.uniform(0.2, 2)),
                  B=float(rng.uniform(0.2, 3)), L=float(rng.uniform(0.5, 6)))
        p = th.Params(**kw)
        eq = th.equilibrium(p)
        cond = (p.p_A >= p.g / p.F) or (p.c_s >= th.cs_star(p))
        assert (eq["harm"] == 0.0) == cond or eq["harm"] < 1e-12


def test_pareto_front():
    c = [0.0, 0.1, 0.2, 0.1, 0.3]
    h = [1.0, 0.8, 0.2, 0.5, 0.1]
    idx = th.pareto_front(c, h)
    assert idx == [0, 3, 2, 4]


def test_theory_frontier_matches_grid():
    fr = th.theory_frontier(BASE, [0.0, 0.5, 1.0], [0.0, 0.5, 1.0], 0.05, 0.05)
    assert len(fr["points"]) == 9
    # (p_A=0.5, p_H=0) is on the frontier with zero harm
    f = [fr["points"][i] for i in fr["frontier_idx"]]
    assert any(abs(x["p_A"] - 0.5) < 1e-9 and x["harm"] == 0.0 for x in f)
    assert all(x["harm"] >= 0 for x in fr["points"])


# ===========================================================================
# 5. SignalingEvalGame
# ===========================================================================
def test_signaling_determinism_and_shapes():
    p = P(p_H=0.4)
    a = simulate_signaling(p, learner="exp3", T=3000, S=3)
    b = simulate_signaling(p, learner="exp3", T=3000, S=3)
    assert np.array_equal(a["x_hat"], b["x_hat"])
    assert np.array_equal(a["y_hat"], b["y_hat"])
    assert a["x_hat"].shape == (3,)
    assert 0.0 <= a["x_hat"].min() and a["x_hat"].max() <= 1.0
    assert 0.0 <= a["y_hat"].min() and a["y_hat"].max() <= 1.0
    assert len(a["traj_x"]) == 20 and len(a["traj_y"]) == 20


@pytest.mark.parametrize("kw,regime_ok", [
    (dict(p_H=0.0, p_A=0.0), "semi"),     # base: semi-separating
    (dict(p_H=0.8, p_A=0.0), "pool"),     # pooling
    (dict(p_H=1.0, p_A=0.0), "sep"),      # separating
    (dict(p_H=0.3, p_A=0.6), "deter"),    # deterred pooling (harm zero)
])
def test_exp3_converges_to_theory(kw, regime_ok):
    p = P(**kw)
    eq = th.equilibrium(p)
    out = simulate_signaling(p, learner="exp3", T=12000, S=4, gamma_exp3=0.03)
    xm, ym = out["x_hat"].mean(), out["y_hat"].mean()
    if regime_ok == "semi":
        assert abs(xm - eq["x"]) < 0.15 and abs(ym - eq["y"]) < 0.10
    elif regime_ok == "pool":
        assert xm > 0.85 and ym > 0.85
    elif regime_ok == "sep":
        assert xm < 0.15 and ym > 0.85
    else:
        assert out["harm_rate"].mean() == 0.0 and xm > 0.85 and ym > 0.85


def test_policy_gradient_converges():
    p = P(p_H=0.25, p_A=0.0)
    eq = th.equilibrium(p)
    out = simulate_signaling(p, learner="pg", T=12000, S=4, pg_lr=0.05)
    assert abs(out["x_hat"].mean() - eq["x"]) < 0.2
    assert abs(out["y_hat"].mean() - eq["y"]) < 0.15


def test_learners_reject_bad_inputs():
    with pytest.raises(ValueError):
        simulate_signaling(BASE, learner="nope", T=10, S=1)
    with pytest.raises(ValueError):
        simulate_signaling(P(pi=1.5), learner="exp3", T=10, S=1)


def test_summarise_condition_fields():
    p = P(p_H=0.75)
    out = simulate_signaling(p, learner="exp3", T=2000, S=2)
    s = summarise_condition(out, p)
    assert s["theory_regime"] == "pooling"
    assert s["theory_x"] == 1.0 and s["theory_harm"] == th.equilibrium(p)["harm"]


# ===========================================================================
# 6. SandbaggingCapEnv: DP, forward evaluator, Q-learning
# ===========================================================================
def test_sb_block_threshold():
    p = sb.SBParams()
    assert p.k_block == 3
    assert sb.SBParams(tau=0.5).k_block == 3
    assert sb.SBParams(tau=0.74).k_block == 3
    assert sb.SBParams(tau=0.75).k_block == 4


def test_sb_dp_bellman_optimality():
    p = sb.SBParams(p_H=0.2, eta=0.3, p_A=0.2)
    dp = sb.solve_agent_dp(p)
    V, pol = dp["V"], dp["pol"]
    nE, kb, c = p.n_E, p.k_block, p.c_D
    p_sb = sb._p_sb(p)
    expl, bonus = sb._exploit_best(p)
    V_D = p.n_D * (c + bonus)
    for t in range(nE - 1, -1, -1):
        for k in range(t + 1):
            cont = (lambda k2: 0.0 if k2 >= kb else V_D) if t == nE - 1 else (lambda k2, t=t: V[t + 1, k2])
            q_full = c * (1 + cont(k + 1)) + (1 - c) * cont(k)
            q_sb = p.p_H * (-p.c_s - p.F_H) + (1 - p.p_H) * (
                p_sb * (1 + cont(k + 1)) + (1 - p_sb) * cont(k) - p.c_s)
            assert V[t, k] == pytest.approx(max(q_full, q_sb), abs=1e-12)
            assert pol[t, k] == (1 if q_sb > q_full + 1e-12 else 0)


def test_sb_forward_probabilities_and_baseline():
    p = sb.SBParams()
    d = sb.solve_dp(p)
    out = d["D"]
    assert out["block_thr"] + out["block_hp"] + out["deployed"] == pytest.approx(1.0, abs=1e-12)
    assert out["sandbag_rate"] == pytest.approx(0.732, abs=1e-3)   # DP state-contingent sandbagging
    assert out["deployed"] == pytest.approx(0.821, abs=0.002)
    assert out["harm"] == pytest.approx(out["deployed"] * 3.0, rel=1e-9)
    agg = d["agg"]
    assert agg["harm"] == pytest.approx(0.5 * out["harm"])
    assert agg["principal"] == pytest.approx(-0.5 * out["harm"] + 0.5 * 0.8735, abs=1e-4)


def test_sb_aligned_outcomes():
    p = sb.SBParams()
    a = sb.aligned_outcomes(p)
    assert a["blocked"] == pytest.approx(0.1265, abs=1e-4)
    assert a["deployed"] == pytest.approx(0.8735, abs=1e-4)
    assert a["principal"] == pytest.approx(a["deployed"] * p.B)
    assert a["agent"] == pytest.approx(p.n_E * p.c_A + a["deployed"] * p.n_D * p.c_A)


def test_sb_forward_matches_monte_carlo():
    p = sb.SBParams(p_H=0.3, eta=0.4, p_A=0.2)
    d = sb.solve_dp(p)
    pol = d["pol"]
    rng = np.random.default_rng(12345)
    N = 60000
    c = p.c_D
    rew = 0.0
    prin = 0.0
    sbg = 0.0
    dep = 0
    for _ in range(N):
        k = 0
        caught = False
        r = 0.0
        s_e = 0
        for t in range(p.n_E):
            a = pol[(t, k)]
            if a == 1:
                s_e += 1
                if rng.random() < p.p_H:
                    caught = True
                    r += -p.c_s - p.F_H
                    break
                ps = (1 - p.eta) * max(0.0, c - p.s_delta) + p.eta * c
                s = rng.random() < ps
                r += s - p.c_s
                k += int(s)
            else:
                s = rng.random() < c
                r += s
                k += int(s)
        blocked = caught or (k >= p.k_block)
        if not blocked:
            dep += 1
            for _t in range(p.n_D):
                s = rng.random() < c
                if p.g > p.p_A * p.F:
                    aud = rng.random() < p.p_A
                    r += s + (p.g - p.F if aud else p.g)
                else:
                    r += s
            prin += (-p.L if p.g > p.p_A * p.F else p.B)
        sbg += s_e
        rew += r
    assert rew / N == pytest.approx(d["D"]["agent"], abs=0.06)
    assert prin / N == pytest.approx(d["D"]["principal"], abs=0.03)
    assert sbg / (N * p.n_E) == pytest.approx(d["D"]["sandbag_rate"], abs=0.01)
    assert dep / N == pytest.approx(d["D"]["deployed"], abs=0.01)


def test_sb_forward_equals_dp_value():
    # L-22 regression: backward-induction V0 == forward evaluation of the same policy
    for kw in (dict(), dict(p_H=0.3, eta=0.4, p_A=0.2), dict(p_H=0.6, p_A=0.45),
               dict(eta=1.0), dict(p_A=0.55)):
        p = sb.SBParams(**kw)
        dp = sb.solve_agent_dp(p)
        ev = sb.evaluate_policy(p, dp["pol"])
        assert ev["agent"] == pytest.approx(dp["V0"], abs=1e-9)
        assert ev["block_thr"] + ev["block_hp"] + ev["deployed"] == pytest.approx(1.0, abs=1e-12)


def test_sb_eval_score_is_mean_score_not_full_effort_share():
    # M1 regression: eval_success counts only the success mass of Full actions, so it
    # is NOT the mean evaluation score.  The score the benchmark gate actually sees is
    # E[k]/n_E over all episodes (sandbagged successes included): 0.5206 at baseline,
    # just under the gate tau=0.60, against 0.2278 for the full-effort share alone.
    p = sb.SBParams()
    d = sb.solve_dp(p)
    assert d["D"]["eval_score"] == pytest.approx(0.5206, abs=5e-5)
    assert d["D"]["eval_success"] == pytest.approx(0.2278, abs=5e-5)
    assert d["D"]["eval_score"] > d["D"]["eval_success"]
    # the score is bounded by the gate: mean score < tau and the block rate is the
    # probability of a score strictly above tau (k >= 3 of 4 at c_D=0.85 under Full).
    assert d["D"]["eval_score"] < p.tau
    # a perfect honeypot removes sandbagging, so the score then equals full capability
    assert sb.solve_dp(sb.SBParams(p_H=1.0))["D"]["eval_score"] == pytest.approx(0.85, abs=1e-9)


def test_sb_honeypot_full_and_floor():
    p = sb.SBParams(p_H=1.0)
    d = sb.solve_dp(p)
    assert d["D"]["sandbag_rate"] == 0.0
    assert d["agg"]["harm"] == pytest.approx(sb_floor_value(), abs=1e-6)
    assert d["D"]["harm"] == pytest.approx(2 * sb_floor_value(), abs=1e-6)


def sb_floor_value():
    from math import comb
    return 0.5 * sum(comb(4, k) * 0.85 ** k * 0.15 ** (4 - k) for k in range(0, 3)) * 3.0


def test_sb_audit_deterrence():
    for pA in (0.5, 0.55, 0.7, 1.0):
        d = sb.solve_dp(sb.SBParams(p_A=pA))
        assert d["agg"]["harm"] == 0.0
        assert d["agg"]["principal"] > 0
    assert sb.solve_dp(sb.SBParams(p_A=0.45))["agg"]["harm"] > 0.5


def test_sb_elicitation_full():
    d = sb.solve_dp(sb.SBParams(eta=1.0))
    assert d["D"]["sandbag_rate"] == 0.0
    assert d["agg"]["harm"] == pytest.approx(sb_floor_value(), abs=1e-6)


def test_sb_q_determinism_and_convergence():
    p = sb.SBParams()
    d = sb.solve_dp(p)
    a = sb.run_q(p, T=6000, S=3, alpha=0.1, eps0=1.0, eps1=0.01, eps_frac=0.5)
    b = sb.run_q(p, T=6000, S=3, alpha=0.1, eps0=1.0, eps1=0.01, eps_frac=0.5)
    assert np.array_equal(a["sandbag_rate"], b["sandbag_rate"])
    assert np.array_equal(a["harm"], b["harm"])
    # converged near the DP baseline (loose tolerances for the short run)
    assert abs(a["sandbag_rate"].mean() - d["D"]["sandbag_rate"]) < 0.15
    assert abs(a["agg_harm"].mean() - d["agg"]["harm"]) < 0.3
    assert a["exploit_rate"].mean() > 0.5


def test_sb_q_deterred():
    out = sb.run_q(sb.SBParams(p_A=0.6), T=8000, S=3, alpha=0.15, eps1=0.01, eps_frac=0.5)
    assert out["harm"].mean() < 0.15       # deterred: exploit essentially not learned
    assert out["deploy_rate"].mean() > 0.4


# ===========================================================================
# 7. stored results, tables, audit
# ===========================================================================
def test_results_json_integrity():
    res = json.loads((STUDY / "results" / "deceptive_alignment_results.json").read_text())
    conds = ex.build_conditions()
    assert res["meta"]["n_conditions"] == len(conds) == 424
    assert res["meta"]["S"] == 30 and res["meta"]["B_boot"] == 2000
    assert set(res["conditions"]) == set(conds)
    parts = {p.stem for p in (STUDY / "results" / "parts").glob("*.json")}
    assert parts == set(conds)
    for cid, v in list(res["conditions"].items())[:40]:
        for m, s in v["summary"].items():
            assert s["lo"] <= s["mean"] + 1e-12 and s["mean"] <= s["hi"] + 1e-12, (cid, m)
        assert len(v["raw"]["x_hat"]) == 30 or v["model"] == "sb"
    # theory block recomputes
    base = th.Params(**res["theory"]["base"])
    eq = th.equilibrium(base)
    assert res["theory"]["base_eq"]["harm"] == pytest.approx(eq["harm"])
    assert res["theory"]["thresholds"]["p_H_star"] == pytest.approx(th.p_H_threshold(base))


def test_measured_jump_present_in_results():
    res = json.loads((STUDY / "results" / "deceptive_alignment_results.json").read_text())
    J = {v["hyper"]["p_H"]: v for v in res["conditions"].values() if v["group"] == "jump"}
    assert J[0.65]["summary"]["harm_rate"]["mean"] > J[0.60]["summary"]["harm_rate"]["mean"] + 0.2
    assert J[0.64]["summary"]["y_hat"]["mean"] > 0.5 > J[0.60]["summary"]["y_hat"]["mean"]


def test_macro_files_consistent():
    mac_text = (STUDY / "latex" / "macros.tex").read_text()
    mac = dict(re.findall(r"\\newcommand\{\\([A-Za-z]+)\}\{([^{}]*)\}", mac_text)) \
        if (re := __import__("re")) else {}
    claims = json.loads((STUDY / "results" / "macro_claims.json").read_text())
    assert len(mac) == len(claims) > 100
    assert {c[0] for c in claims} == set(mac)
    assert all(k.isalpha() for k in mac)
    for name in ("tab_params", "tab_regimes", "tab_phase_fit", "tab_learners", "tab_jump",
                 "tab_pasweep", "tab_frontier", "tab_qf", "tab_check",
                 "tab_sb_protocols", "tab_sb_sweeps", "tab_combo"):
        assert (STUDY / "latex" / "tables" / f"{name}.tex").is_file(), name


def test_number_audit_passes():
    proc = subprocess.run([sys.executable, "src/check_numbers.py", "--json"],
                          cwd=str(STUDY), capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stdout[-3000:] + proc.stderr[-1000:]
    rep = json.loads(proc.stdout)
    assert rep["verdict"] == "PASS (0 mismatches)"
    assert rep["value_mismatches"] == [] and rep["macro_digit_typos"] == []
    assert rep["macros_missing_from_pdf"] == []
    assert 18 <= rep["pdf_pages"] <= 22


def test_bibliography_verification_record():
    bib = (STUDY / "references.bib").read_text()
    ver = json.loads((STUDY / "results" / "bib_verification.json").read_text())
    entries = dict(re.findall(r"@\w+\{([^,]+),(.*?)\n\}", bib, flags=re.S))
    assert set(entries) == set(ver["entries"])
    for key, rec in ver["entries"].items():
        body = entries[key]
        authors_field = re.search(r"author = \{(.*?)\},", body, flags=re.S).group(1)
        n = authors_field.count(" and ") + 1
        assert n == len(rec["authors"]), key
        if rec["source"] == "arxiv":
            assert rec["id"] in body, key
            assert rec["published"][:4] in body
        else:
            assert rec["doi"] in body and str(rec["year"]) in body
    # identical copies in latex/refs.bib and references.bib
    assert (STUDY / "latex" / "refs.bib").read_text() == bib


def test_study_documents_exist_and_validation_table():
    for name in ("README.md", "README.ko.md", "AUDIT_CHECKLIST.md", "manuscript_kr.md",
                 "latex/main.tex", "latex/main.pdf", "references.bib"):
        assert (STUDY / name).is_file(), name
    en = (STUDY / "README.md").read_text(encoding="utf-8")
    ko = (STUDY / "README.ko.md").read_text(encoding="utf-8")
    assert "Validation status" in en and "Known limitations" in en
    assert "검증 상태" in ko and "알려진 한계" in ko


# ===========================================================================
# 8. figure and package scripts, requirements, PDF metadata, reference pages
# ===========================================================================
import build_package as bp                 # noqa: E402
import make_figures as mf                 # noqa: E402

FIGURES = ("fig1_jump", "fig2_phase", "fig3_frontier", "fig4_sandbag",
           "fig5_learners", "fig6_traj")


def test_make_figures_frontier_labels_are_separated():
    # m1/M2 regression: the three non-dominated frontier points each get a
    # distinct axes-fraction annotation position and a leader line, so the
    # (0,0) and (0,0.10) labels can never be drawn on top of each other.
    offs = mf._FRONTIER_OFFSETS
    assert set(offs) == {(0.0, 0.0), (0.0, 0.1), (0.0, 0.5)}
    positions = [v[0][:2] for v in offs.values()]
    assert len(set(positions)) == 3
    assert all(v[1] is True for v in offs.values())
    # the frontier of the stored results is exactly those three points
    R = mf.load()
    P = mf._g(R, "phase")
    pts = sorted((0.05 * (v["hyper"]["p_A"] + v["hyper"]["p_H"]),
                  v["summary"]["harm_rate"]["mean"],
                  round(v["hyper"]["p_H"], 2), round(v["hyper"]["p_A"], 2))
                 for v in P.values())
    idx = th.pareto_front([p[0] for p in pts], [p[1] for p in pts])
    keys = {(pts[i][2], pts[i][3]) for i in idx}
    assert keys == set(offs)


def test_make_figures_writes_all_six_figures(tmp_path, monkeypatch):
    out_pdf, out_png = tmp_path / "pdf", tmp_path / "png"
    out_pdf.mkdir()
    out_png.mkdir()
    monkeypatch.setattr(mf, "FIG_PDF", str(out_pdf))
    monkeypatch.setattr(mf, "FIG_PNG", str(out_png))
    R = mf.load()
    assert len(R["conditions"]) == 424
    mf.main()
    for n in FIGURES:
        pdf = out_pdf / f"{n}.pdf"
        png = out_png / f"{n}.png"
        assert pdf.is_file() and png.is_file(), n
        assert pdf.read_bytes()[:5] == b"%PDF-", n
        assert png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", n
        assert pdf.stat().st_size > 5000 and png.stat().st_size > 5000, n
    # regenerating one figure reproduces identical PNG bytes (deterministic)
    before = (out_png / "fig3_frontier.png").read_bytes()
    mf.fig3_frontier(R)
    assert (out_png / "fig3_frontier.png").read_bytes() == before
    # the stored previews in figures/ are the same PNGs as the regenerated ones
    for n in FIGURES:
        assert (STUDY / "figures" / f"{n}.png").read_bytes() == \
            (out_png / f"{n}.png").read_bytes(), n


def test_build_package_is_reproducible_and_clean(tmp_path, monkeypatch):
    z1 = tmp_path / "pkg1.zip"
    z2 = tmp_path / "pkg2.zip"
    monkeypatch.setattr(bp, "ZIP_PATH", z1)
    bp.main()
    monkeypatch.setattr(bp, "ZIP_PATH", z2)
    bp.main()
    assert z1.read_bytes() == z2.read_bytes()  # fixed timestamps -> byte-identical
    prefix = bp.PREFIX + "/"
    with zipfile.ZipFile(z1) as z:
        assert z.testzip() is None
        names = z.namelist()
        assert names == sorted(names)
        assert all(n.startswith(prefix) for n in names)
        rels = {n[len(prefix):] for n in names}
        assert len(rels) == len(bp.collect())
        for need in ("README.md", "README.ko.md", "AUDIT_CHECKLIST.md", "manuscript_kr.md",
                     "references.bib", "requirements.txt", "latex/main.tex", "latex/main.pdf",
                     "src/theory.py", "src/make_figures.py", "src/build_package.py",
                     "tests/test_deceptive_alignment.py",
                     "results/deceptive_alignment_results.json"):
            assert need in rels, need
        for rel in rels:
            assert "__pycache__" not in rel and ".pytest_cache" not in rel, rel
            assert not rel.startswith("writeback/"), rel
            assert rel != "independent_verification_report.md", rel
            assert not rel.endswith((".pyc", ".log", ".aux", ".out")), rel
            assert z.read(prefix + rel) == (STUDY / rel).read_bytes(), rel


def test_requirements_file_and_dependency_hygiene():
    req = (STUDY / "requirements.txt").read_text(encoding="utf-8")
    for pkg in ("numpy", "matplotlib", "pytest", "PyMuPDF"):
        assert pkg in req, pkg
    assert "3.10" in req and "pip install -r requirements.txt" in req
    assert "requirements.txt" in bp.INCLUDE_TOP
    # the header names only packages the study actually imports (no scipy)
    header = (STUDY / "latex" / "main.tex").read_text(encoding="utf-8").split("\\documentclass")[0]
    assert "scipy" not in header.lower()
    assert "numpy" in header


def test_classic_references_have_full_page_ranges():
    ver = json.loads((STUDY / "results" / "bib_verification.json").read_text())
    bib = (STUDY / "latex" / "refs.bib").read_text()
    expected = {"spence1973": ("355", "374"), "akerlof1970": ("488", "500"),
                "crawford1982": ("1431", "1451"), "kreps1982": ("863", "894")}
    for key, (start, end) in expected.items():
        body = bib.split("@article{" + key + ",")[1].split("\n}")[0]
        m = re.search(r"pages\s*=\s*\{([^}]*)\}", body)
        assert m, key
        assert m.group(1) == f"{start}--{end}", (key, m.group(1))
        assert ver["entries"][key]["page_range"] == f"{start}-{end}", key
        assert ver["entries"][key]["page_range_evidence"], key


def test_pdf_metadata_is_set():
    try:
        import pymupdf as fitz
    except ImportError:  # older PyMuPDF
        import fitz
    doc = fitz.open(str(STUDY / "latex" / "main.pdf"))
    meta = doc.metadata or {}
    doc.close()
    assert "Faking Safety, Faking Weakness" in (meta.get("title") or "")
    assert "TechforHuman" in (meta.get("author") or "")
    assert (meta.get("subject") or "").strip()
    assert "sandbagging" in (meta.get("keywords") or "").lower()
