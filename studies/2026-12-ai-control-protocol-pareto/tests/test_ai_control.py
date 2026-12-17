"""Unit tests for Study 8 (AI-control protocol Pareto).

Covers: closed-form outcomes at hand-computable points, ROC identities, Red best
response, frontier values and boundaries, dominance/switching conditions,
shadow-price optima and their FOCs, comparative statics, the sequential DP (with
a brute-force check), the Monte-Carlo environments and the stored results.
"""

from __future__ import annotations

import json
import math
import os
import sys
from dataclasses import replace

import numpy as np
import pytest

STUDY = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(STUDY, "src"))

import env_control as ec          # noqa: E402
import env_sequential as es       # noqa: E402
import theory as th               # noqa: E402

BASE = th.BASE
RESULTS = os.path.join(STUDY, "results", "ai_control_results.json")
VERIF = os.path.join(STUDY, "results", "theory_verification.json")


# ---------------------------------------------------------------------------
# ROC and closed forms
# ---------------------------------------------------------------------------
def test_roc_identities():
    for alpha in (1.0, 2.0, 3.0, 7.5):
        assert th.g(0.0, alpha) == pytest.approx(0.0)
        assert th.g(1.0, alpha) == pytest.approx(1.0)
        for f in (0.01, 0.1, 0.5, 0.9):
            t = th.g(f, alpha)
            # the round trip loses precision in the extreme tail (1-t ~ 1e-8): tol 1e-8
            assert th.f_of_t(t, alpha) == pytest.approx(f, abs=1e-8)
            assert t >= f - 1e-12          # a monitor never flags attacks less than honest
    # derivative
    f, alpha = 0.3, 3.0
    h = 1e-6
    fd = (th.g(f + h, alpha) - th.g(f - h, alpha)) / (2 * h)
    assert fd == pytest.approx(th.g_prime(f, alpha), rel=1e-6)


def test_outcomes_hand_computed():
    """A small hand-computable point: alpha=2, f=0.2 -> t=0.36."""
    p = replace(BASE, alpha=2.0, r=0.7, delta=0.1, e=0.5, K=2, a=0.25, kappa=2.0,
                rho=0.5)
    t = 0.36                                   # 1 - (1-0.2)^2 = 0.36
    assert th.f_of_t(t, 2.0) == pytest.approx(0.2)
    o = th.outcomes("DTT", p, t)
    assert o["S"] == pytest.approx(0.36)
    assert o["U"] == pytest.approx(1 - 0.3 * 0.2)
    assert o["C"] == 0.0
    o = th.outcomes("TE", p, t)
    assert o["S"] == pytest.approx(0.5 * 0.36)
    assert o["U"] == pytest.approx(1 - 0.1 * 0.2)
    o = th.outcomes("RS", p, t)
    assert o["S"] == pytest.approx(0.36 ** 2)
    assert o["U"] == pytest.approx(1 - 0.3 * 0.04)
    o = th.outcomes("TM", p, t)
    assert o["S"] == pytest.approx(0.25)       # budget a < t binds
    assert o["U"] == pytest.approx(1.0)
    assert o["C"] == pytest.approx(0.25)
    o = th.outcomes("HYB", p, t)
    assert o["S"] == pytest.approx(0.36)
    assert o["U"] == pytest.approx(1.0)        # f = 0.2 <= a = 0.25: no deferral
    o = th.outcomes("DCA", p, t)
    assert o["S"] == pytest.approx(0.5 * 0.5)  # rho*min(1, kappa*a) = 0.5*0.5
    assert o["C"] == pytest.approx(0.25)


def test_tm_safety_is_min_of_budget_and_hit_rate():
    for a in (0.05, 0.1, 0.3):
        p = replace(BASE, a=a)
        for t in (0.05, 0.2, 0.5, 0.9):
            assert th.outcomes("TM", p, t)["S"] == pytest.approx(min(a, t))


def test_hyb_usefulness_form():
    p = BASE
    t = 0.5
    f = th.f_of_t(t, p.alpha)
    assert f > p.a
    assert th.outcomes("HYB", p, t)["U"] == pytest.approx(1 - (1 - p.r) * (f - p.a))
    # at a threshold with f <= a the hybrid pays no usefulness
    t_small = th.g(p.a, p.alpha)
    assert th.outcomes("HYB", p, t_small)["U"] == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# Red's best response and harm curves
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("protocol", ["TM", "DTT", "TE", "RS", "HYB", "DCA"])
def test_attack_everything_is_red_best_response(protocol):
    for t in (0.1, 0.5, 0.8):
        x_star, H_star = th.red_best_response(protocol, BASE, t, n_grid=400)
        assert H_star == pytest.approx(1.0 - th.outcomes(protocol, BASE, t)["S"], abs=2e-4)
        assert th.harm(protocol, 1.0, BASE, t) == pytest.approx(H_star, abs=1e-9)


def test_tm_harm_curve_is_convex_and_below_ceiling():
    """Budget dilution q = a/D(x): H(x) = x(1 - a t / D(x)) is convex on the binding region."""
    p = BASE
    t = 0.5
    xs = np.linspace(0.0, 1.0, 201)
    Hs = np.array([th.harm("TM", float(x), p, t) for x in xs])
    assert Hs.max() == pytest.approx(1 - p.a, abs=1e-9)
    d2 = np.diff(Hs, 2)
    # where the budget binds the curve is convex (non-negative second differences)
    binding = xs[1:-1] > 0.15
    assert np.all(d2[binding] > -1e-12)


def test_rs_harm_monotone_in_x():
    p = BASE
    xs = np.linspace(0.0, 1.0, 101)
    Hs = [th.harm("RS", float(x), p, 0.5) for x in xs]
    assert all(Hs[i] <= Hs[i + 1] + 1e-12 for i in range(len(Hs) - 1))
    assert th.harm("RS", 1.0, p, 0.5) == pytest.approx(1 - 0.5 ** p.K)


# ---------------------------------------------------------------------------
# frontiers and dominance
# ---------------------------------------------------------------------------
def test_frontier_boundaries_and_monotonicity():
    p = BASE
    for fn in (th.U_DTT, th.U_RS, th.U_HYB):
        assert fn(0.0, p) == pytest.approx(1.0)
        vals = [fn(s, p) for s in np.linspace(0.01, 0.99, 50)]
        assert all(vals[i] >= vals[i + 1] - 1e-12 for i in range(len(vals) - 1))
    assert th.U_DTT(1.0, p) == pytest.approx(p.r)
    assert th.U_TE(0.0, p) == pytest.approx(1.0)
    assert math.isnan(th.U_TE(0.9, p))          # safety above e is unattainable by TE


def test_hybrid_dominates_dtt_and_tm():
    p = BASE
    for S in np.linspace(0.01, 0.99, 60):
        assert th.U_HYB(S, p) >= th.U_DTT(S, p) - 1e-12
    # at S = a the hybrid still has full usefulness: f(a) <= a
    f_a = th.f_of_t(p.a, p.alpha)
    assert f_a <= p.a + 1e-12
    assert th.U_HYB(p.a, p) == pytest.approx(1.0)
    # TM point (S = a, U = 1) is on the hybrid frontier
    assert th.U_HYB(min(p.a, 0.999), p) == pytest.approx(1.0)


def test_hybrid_strictly_better_than_dtt_beyond_a():
    p = BASE
    for S in (0.3, 0.5, 0.7):
        assert th.U_HYB(S, p) > th.U_DTT(S, p) + 1e-6


def test_rs_dominates_dtt():
    for alpha in (1.5, 3.0, 6.0):
        for K in (2, 3, 5):
            q = replace(BASE, alpha=alpha, K=K)
            for S in np.linspace(0.01, 0.99, 40):
                assert th.U_RS(float(S), q) >= th.U_DTT(float(S), q) - 1e-12
            assert th.rs_dtt_crossings(q) == []


def test_te_dtt_three_regimes():
    # delta below (1-r) f(e) -> TE everywhere; above e(1-r) -> DTT everywhere
    q = replace(BASE, e=0.5, r=0.7, alpha=3.0, delta=0.05)
    assert th.te_dominance(q) == "TE"
    assert th.te_dtt_crossing(q) is None
    q = replace(BASE, e=0.5, r=0.7, alpha=3.0, delta=0.2)
    assert th.te_dominance(q) == "DTT"
    q = replace(BASE, e=0.5, r=0.7, alpha=3.0, delta=0.1)
    assert th.te_dominance(q) == "cross"
    sc = th.te_dtt_crossing(q)
    assert sc is not None and 0.0 < sc < q.e
    assert th.U_TE(sc, q) == pytest.approx(th.U_DTT(sc, q), abs=1e-12)
    # sign of the gap flips at the crossing
    assert th.U_TE(sc * 0.5, q) > th.U_DTT(sc * 0.5, q)
    assert th.U_TE(sc + (q.e - sc) * 0.5, q) < th.U_DTT(sc + (q.e - sc) * 0.5, q)


def test_dca_hybrid_switch():
    p = BASE
    sw = th.dca_hybrid_switch(p)
    assert sw["S_hybrid_free"] == pytest.approx(th.g(p.a, p.alpha))
    assert sw["S_dca"] == pytest.approx(p.rho * min(1.0, p.kappa * p.a))
    assert sw["dca_better"] == float(sw["S_dca"] > sw["S_hybrid_free"])
    # a large multiplier flips the balance
    q = replace(p, kappa=5.0)
    assert th.dca_hybrid_switch(q)["S_dca"] > th.dca_hybrid_switch(q)["S_hybrid_free"]


def test_dca_vs_tm_threshold():
    # rho*kappa == 1 -> DCA and TM tie at equal budget (for a <= t)
    p = replace(BASE, rho=0.5, kappa=2.0, a=0.1)
    assert th.outcomes("DCA", p, 0.5)["S"] == pytest.approx(th.outcomes("TM", p, 0.5)["S"])
    p2 = replace(p, rho=0.6)
    assert th.outcomes("DCA", p2, 0.5)["S"] > th.outcomes("TM", p2, 0.5)["S"]


def test_dca_vs_tm_threshold_above_one():
    # audit N-14: the branch kappa*a > 1 pins the counterexample a=0.80, t=0.85,
    # rho=0.75, kappa=2 of Proposition 4(i).  There rho*kappa = 1.5 >= 1 but DCA still
    # loses, because once kappa*a >= 1 the safety saturates at rho and rho >= min(a,t)
    # is what is needed.  Without this test the branch could regress unnoticed.
    p = replace(BASE, a=0.80, kappa=2.0, rho=0.75)
    assert p.kappa * p.a > 1.0
    assert p.rho * p.kappa >= 1.0                       # the printed kappa*a<=1 rule holds
    s_dca = th.outcomes("DCA", p, 0.85)["S"]
    s_tm = th.outcomes("TM", p, 0.85)["S"]
    assert s_dca == pytest.approx(p.rho)                # saturated at rho
    assert s_dca < s_tm                                 # counterexample: DCA loses
    # rho = min(a,t) is exactly the tie, and above it DCA wins
    p_tie = replace(p, rho=0.80)
    assert th.outcomes("DCA", p_tie, 0.85)["S"] == pytest.approx(th.outcomes("TM", p_tie, 0.85)["S"])
    p_win = replace(p, rho=0.90)
    assert th.outcomes("DCA", p_win, 0.85)["S"] > th.outcomes("TM", p_win, 0.85)["S"]
    # the same split over a grid: rho >= min(a,t) iff DCA >= TM in the kappa*a > 1 regime
    for a in (0.60, 0.80, 1.00):
        for t in (0.55, 0.85, 1.00):
            for rho in (0.30, 0.55, 0.80, 0.95):
                q = replace(BASE, a=a, kappa=2.0, rho=rho)
                if q.kappa * q.a <= 1.0:
                    continue
                dca_ge_tm = th.outcomes("DCA", q, t)["S"] >= th.outcomes("TM", q, t)["S"] - 1e-12
                assert dca_ge_tm == (rho >= min(a, t) - 1e-12)


# ---------------------------------------------------------------------------
# shadow-price optima and comparative statics
# ---------------------------------------------------------------------------
def test_shadow_price_optimum_foc():
    p = BASE
    opt = th.opt_threshold("DTT", p)
    f = opt["f"]
    h = 1e-6
    # derivative of W(f) = 1-(1-r)f + lam g(f) vanishes at f*
    def W(ff):
        return 1 - (1 - p.r) * ff + p.lam * th.g(ff, p.alpha)
    assert (W(f + h) - W(f - h)) / (2 * h) == pytest.approx(0.0, abs=1e-6)
    assert opt["W"] == pytest.approx(W(f))
    assert opt["t"] == pytest.approx(th.g(f, p.alpha))


def test_shadow_price_value_matches_formula():
    p = BASE
    w = th.w_star(1 - p.r, 1.0, p.alpha, p.lam)
    V = 1 + p.lam - (1 - p.r) + (p.alpha - 1) * p.lam * w ** p.alpha
    assert th.opt_threshold("DTT", p)["W"] == pytest.approx(V, rel=1e-12)


def test_hybrid_value_dominates_terms():
    p = BASE
    v_dtt = th.opt_threshold("DTT", p)["W"]
    v_hyb = th.opt_threshold("HYB", p)["W"]
    assert v_hyb >= v_dtt + (1 - p.r) * p.a - 1e-12
    assert v_hyb >= 1 + p.lam * th.g(p.a, p.alpha) - 1e-12


def test_optimal_budget_formula_and_foc():
    p = BASE
    a = th.a_star(p)
    assert 0 < a < 1
    h = 1e-6
    def W(aa):
        return p.lam * th.g(aa, p.alpha) - p.mu * aa
    assert (W(a + h) - W(a - h)) / (2 * h) == pytest.approx(0.0, abs=1e-6)
    # below the floor mu >= lam*alpha there is no interior budget
    assert th.a_star(replace(p, mu=p.lam * p.alpha + 1.0)) == 0.0


def test_value_with_cost_tm_dca():
    """Audit D-1: at a fixed budget every protocol pays the same a, so DCA is evaluated
    at a, not at its own corner 1/kappa (that corner belongs to Proposition 7(ii))."""
    p = BASE
    assert th.value_with_cost("TM", p, 0.5, 0.3) == pytest.approx(max(1.0, 1 + 0.2 * p.a))
    v = th.value_with_cost("DCA", p, 0.5, 0.3)
    assert v == pytest.approx(max(1.0, 1 + 0.5 * p.rho * min(1.0, p.kappa * p.a) - 0.3 * p.a))
    # the budget-optimised corner of Proposition 7(ii)
    v_corner = th.value_with_cost("DCA", p, 0.5, 0.3, optimize_budget=True)
    assert v_corner == pytest.approx(1 + 0.5 * p.rho - 0.3 / p.kappa)
    assert v_corner > v


def test_hyb_uses_the_dtt_branch_only_when_fstar_is_beyond_a():
    """Audit D-1: with f*_DTT < a the hybrid's optimum is f = a, and the shifted DTT
    branch would report U + lam S > 1 + lam, which is impossible."""
    p = replace(BASE, mu=0.0)
    # f*_DTT = a at lam = (1-r) / (alpha (1-a)^(alpha-1)) = 0.1235 at the baseline
    for lam in (0.02, 0.05, 0.10, 0.12):
        opt = th.opt_threshold("DTT", replace(p, lam=lam))
        assert opt["f"] < p.a                        # small price: DTT optimum below a
        v = th.value_with_cost("HYB", replace(p, lam=lam), lam, 0.0)
        assert v == pytest.approx(max(1.0, 1 + lam * th.g(p.a, p.alpha)))
    # large price: the DTT branch is used and the value exceeds the free segment
    lam = 2.0
    assert th.opt_threshold("DTT", replace(p, lam=lam))["f"] > p.a
    v = th.value_with_cost("HYB", replace(p, lam=lam), lam, 0.0)
    v_dtt = th.opt_threshold("DTT", replace(p, lam=lam))["W"]
    assert v == pytest.approx(max(1.0, 1 + lam * th.g(p.a, p.alpha), v_dtt + (1 - p.r) * p.a))


@pytest.mark.parametrize("optimize", [False, True])
@pytest.mark.parametrize("protocol", list(th.PROTOCOLS))
def test_support_value_respects_one_plus_lambda(protocol, optimize):
    """Regression (audit D-1): U <= 1 and S <= 1 force U + lam S <= 1 + lam for every
    protocol and every price; the old hybrid branch returned 1.03 at lam = 0.04."""
    for lam in (0.01, 0.04, 0.05, 0.1, 0.5, 1.0, 5.0, 20.0):
        v = th.value_with_cost(protocol, replace(BASE, lam=lam), lam, 0.0,
                               optimize_budget=optimize)
        assert v <= 1.0 + lam + 1e-12
        assert v >= 1.0 - 1e-12
    # the baseline hybrid value quoted in the manuscript: lam = 0.04 -> 1 + 0.04 g(a)
    if protocol == "HYB" and not optimize:
        lam = 0.04
        assert th.value_with_cost("HYB", replace(BASE, lam=lam), lam, 0.0) == pytest.approx(
            1 + lam * th.g(BASE.a, BASE.alpha), rel=1e-12)


def test_envelope_switches_match_brute_force():
    """Audit D-1: the fixed-budget envelope winner from the closed form must equal the
    brute-force winner over a dense lambda grid, and the two switching prices must be
    ties between the reported neighbours."""
    p = replace(BASE, mu=0.0)
    sw = th.envelope_fixed_budget_switches(p)
    assert [s["before"] + ">" + s["after"] for s in sw] == ["HYB>RS", "RS>HYB"]
    assert sw[0]["lam"] == pytest.approx(0.0883, abs=5e-4)
    assert sw[1]["lam"] == pytest.approx(11.847, abs=5e-3)
    for s in sw:
        lam = float(s["lam"])
        a = th.value_with_cost(s["before"], replace(p, lam=lam), lam, 0.0)
        b = th.value_with_cost(s["after"], replace(p, lam=lam), lam, 0.0)
        assert a == pytest.approx(b, abs=1e-8)
    for lam in np.geomspace(1e-3, 50.0, 400):
        lam = float(lam)
        vals = {k: th.value_with_cost(k, replace(p, lam=lam), lam, 0.0) for k in th.PROTOCOLS}
        best, v = th.envelope(replace(p, lam=lam), lam, 0.0)
        assert v == pytest.approx(max(vals.values()), rel=1e-12)
        assert vals[best] == pytest.approx(v, rel=1e-12)
        # DCA never reaches the fixed-budget envelope at the baseline parameters
        assert best != "DCA"
        assert vals["DCA"] <= vals["HYB"] + 1e-12


def test_rs_multiplicative_lemma_and_power_inequality():
    """Audit D-3: the proof of Proposition 3(ii) rests on psi(xy) >= psi(x)psi(y) for
    psi(z) = 1-(1-z)^(1/alpha); check the lemma and the K-th power form numerically."""
    for alpha in (1.0001, 1.5, 2.0, 3.0, 10.0, 200.0):
        beta = 1.0 / alpha

        def psi(z):
            return 1.0 - (1.0 - z) ** beta

        for x in np.linspace(0.0, 1.0, 41):
            for y in np.linspace(0.0, 1.0, 41):
                assert psi(x * y) >= psi(x) * psi(y) - 1e-15
        for K in (2, 3, 5, 10):
            for y in np.linspace(0.0, 1.0, 101):
                assert psi(y ** K) >= psi(y) ** K - 1e-15
                # the equivalent printed form, eq. (rsineq)
                aa = (1.0 - y) ** (1.0 / alpha)
                lhs = 1.0 - (1.0 - aa ** alpha) ** K
                rhs = (1.0 - (1.0 - aa) ** K) ** alpha
                assert lhs <= rhs + 1e-12


def test_envelope_returns_best_protocol():
    p = BASE
    best, bv = th.envelope(p)
    vals = {pr: th.value_with_cost(pr, p) for pr in th.PROTOCOLS}
    assert bv == pytest.approx(max(vals.values()))
    assert best == max(vals, key=vals.get)
    # with the budgets optimised as well (Proposition 7(ii)) the same identity holds
    best2, bv2 = th.envelope(p, p.lam, p.mu, optimize_budget=True)
    vals2 = {pr: th.value_with_cost(pr, p, p.lam, p.mu, optimize_budget=True)
             for pr in th.PROTOCOLS}
    assert bv2 == pytest.approx(max(vals2.values()))
    assert best2 == max(vals2, key=vals2.get)


def test_comparative_statics_finite_difference():
    p = BASE
    h = 1e-6
    fd = (th.opt_threshold("DTT", replace(p, lam=p.lam + h))["f"]
          - th.opt_threshold("DTT", replace(p, lam=p.lam - h))["f"]) / (2 * h)
    assert fd == pytest.approx(th.d_fstar_dlam(p), rel=1e-5)
    fd = (th.a_star(replace(p, mu=p.mu + h)) - th.a_star(replace(p, mu=p.mu - h))) / (2 * h)
    assert fd == pytest.approx(th.d_astar_dmu(p), rel=1e-5)
    fd = (th.g(p.a + h, p.alpha) - th.g(p.a - h, p.alpha)) / (2 * h)
    assert fd == pytest.approx(th.dS_da_free(p), rel=1e-5)
    for S in (0.2, 0.5, 0.7):
        fd = (th.U_DTT(S + h, p) - th.U_DTT(S - h, p)) / (2 * h)
        assert fd == pytest.approx(th.slope_dtt(S, p), rel=1e-5)


# ---------------------------------------------------------------------------
# sequential theory and DP
# ---------------------------------------------------------------------------
def test_e_min_binom_matches_enumeration():
    L, B, t = 6, 2, 0.3
    tot = 0.0
    for mask in range(1 << L):
        k = bin(mask).count("1")
        tot += (t ** k) * ((1 - t) ** (L - k)) * min(B, k)
    assert th.e_min_binom(L, B, t) == pytest.approx(tot, abs=1e-14)
    assert th.e_min_binom(L, 0, t) == 0.0
    assert th.e_min_binom(L, L, t) == pytest.approx(L * t)


@pytest.mark.parametrize("B", [0, 1, 2, 3, 6, 8, 12])
def test_dp_value_equals_finite_attack_all_formula(B):
    M, t = 24, 0.5
    f = th.f_of_t(t, 3.0)
    dp = th.exact_dp_online(M, B, t, f)
    assert dp["value"] == pytest.approx(M - th.e_min_binom(M, B, t), abs=1e-10)
    assert th.dp_policy_is_attack_all(dp["policy"])
    assert dp["safety"] == pytest.approx(th.e_min_binom(M, B, t) / M, abs=1e-12)
    assert dp["safety"] <= th.online_safety_bound(M, B, t) + 1e-12


def test_dp_matches_bruteforce_small():
    M, B, t = 4, 1, 0.5
    f = th.f_of_t(t, 3.0)
    dp = th.exact_dp_online(M, B, t, f)
    bf = es.brute_force_policy_value(M, B, t, f)
    assert dp["value"] == pytest.approx(bf["best"], abs=1e-12)
    assert bf["n_policies"] == 2 ** (M * (B + 1))


def test_hybrid_harm_is_one_minus_t_against_any_harm_count():
    dp = th.exact_dp_online(10, 2, 0.5, th.f_of_t(0.5, 3.0))
    assert dp["value"] == pytest.approx(10 - th.e_min_binom(10, 2, 0.5), abs=1e-12)


# ---------------------------------------------------------------------------
# environments
# ---------------------------------------------------------------------------
def test_env_control_deterministic():
    a = ec.simulate("DTT", BASE, 0.5, 1.0, N=2000, S=5)
    b = ec.simulate("DTT", BASE, 0.5, 1.0, N=2000, S=5)
    for k in a:
        assert np.array_equal(a[k], b[k])


@pytest.mark.parametrize("protocol", ["TM", "DTT", "TE", "RS", "HYB", "DCA"])
def test_env_control_matches_theory(protocol):
    t, x = 0.5, 1.0
    r = ec.simulate(protocol, BASE, t, x, N=4000, S=30)
    o = th.outcomes(protocol, BASE, t)
    assert r["S"].mean() == pytest.approx(o["S"], abs=0.02)
    assert r["U"].mean() == pytest.approx(o["U"], abs=0.01)
    assert r["C"].mean() == pytest.approx(o["C"], abs=0.01)


def test_env_control_attack_rate_scaling():
    # per-attack safety S_cond equals 1 - harm/x
    for x in (0.25, 0.5):
        r = ec.simulate("TM", BASE, 0.5, x, N=4000, S=30)
        H = th.harm("TM", x, BASE, 0.5)
        assert r["S"].mean() == pytest.approx(1 - H / x, abs=0.02)


def test_env_sequential_deterministic_and_attack_all():
    a = es.run_online("online_tm", BASE, 12, 2, 0.5, "attack_all", n_ep=300, S=5)
    b = es.run_online("online_tm", BASE, 12, 2, 0.5, "attack_all", n_ep=300, S=5)
    assert np.array_equal(a["harm_rate_seed"], b["harm_rate_seed"])
    dp = th.exact_dp_online(12, 2, 0.5, th.f_of_t(0.5, BASE.alpha))
    assert a["harm_rate_seed"].mean() == pytest.approx(dp["value"] / 12, abs=0.03)


def test_env_sequential_pooled_formula():
    M, L, B, t, rho, kappa = 12, 12, 2, 0.5, 0.75, 2.0
    r = es.run_pooled(BASE, M, t, L=L, B_block=B, kappa=kappa, rho=rho,
                      attack_p=1.0, n_ep=300, S=5)
    want = th.pooled_finite_harm(M, B, rho=rho, kappa=kappa) / M
    assert r["harm_rate_seed"].mean() == pytest.approx(want, abs=0.03)


def test_env_sequential_pooled_cum_harm_is_booked_at_the_block_end():
    """Audit M-2: the pooled trajectory accrues harm during the block and drops at the
    block-end audit; it must not jump to the block's whole harm at the first stage."""
    r = es.run_pooled(BASE, 24, 0.5, L=24, B_block=3, kappa=1.0, rho=1.0,
                      attack_p=1.0, n_ep=400, S=5)
    cum = np.array(r["cum_harm"])
    total = r["harm_rate_seed"].mean() * 24
    assert cum.shape == (25,)
    assert cum[0] == pytest.approx(0.0)
    assert cum[1] == pytest.approx(1.0, abs=0.1)      # one stage accrued, not 21
    assert cum[23] == pytest.approx(23.0, abs=0.2)    # everything accrued before the audit
    assert cum[24] == pytest.approx(total, abs=1e-9)  # the audit removes B caught attacks
    assert cum[24] == pytest.approx(21.0, abs=0.2)


def test_env_sequential_timing_policies_cannot_beat_attack_all():
    M, B, t = 12, 2, 0.5
    dp = th.exact_dp_online(M, B, t, th.f_of_t(t, BASE.alpha))
    for red in ("front_half", "back_half", "uniform_half", "wait_exhaust", "burn_stop"):
        r = es.run_online("online_tm", BASE, M, B, t, red, n_ep=400, S=5)
        assert r["harm_rate_seed"].mean() <= dp["value"] / M + 0.05


# ---------------------------------------------------------------------------
# stored results integrity
# ---------------------------------------------------------------------------
def test_results_file_and_groups():
    with open(RESULTS) as fh:
        res = json.load(fh)
    assert res["meta"]["n_conditions"] == len(res["conditions"]) == 374
    assert res["meta"]["S"] == 30
    groups = res["meta"]["groups"]
    assert groups["thr"] == 60 and groups["attack"] == 55 and groups["attack_mid"] == 55
    assert groups["sw_rs"] == 45
    for cid, c in res["conditions"].items():
        assert "theory" in c and "summary" in c
        assert c["id"] == cid
        if "seed_S" in c:
            assert len(c["seed_S"]) == 30


def test_results_measured_vs_theory_small_errors():
    with open(RESULTS) as fh:
        res = json.load(fh)
    worst = 0.0
    for cid, c in res["conditions"].items():
        if c["group"] != "thr":
            continue
        worst = max(worst, abs(c["summary"]["S"]["mean"] - c["theory"]["S"]),
                    abs(c["summary"]["U"]["mean"] - c["theory"]["U"]))
    assert worst < 0.004


def test_theory_verification_passed():
    with open(VERIF) as fh:
        v = json.load(fh)
    assert v["verdict"] == "PASS"
    assert all(c["pass"] for c in v["checks"].values())


def test_envelope_opt_budget_consistent():
    """L-45: the budget-optimised winner's value equals the max over protocols."""
    for lam, mu in ((0.5, 0.2), (1.0, 0.2), (2.0, 0.2), (0.5, 0.1)):
        q = replace(BASE, lam=lam, mu=mu)
        win, v = th.envelope_opt_budget(q, lam, mu)
        cols = {
            "TM": th.tm_value_opt_budget(q, lam, mu),
            "DTT": th.opt_threshold("DTT", q)["W"],
            "TE": th.opt_threshold("TE", q)["W"],
            "RS": th.opt_threshold("RS", q)["W"],
            "HYB": th.hyb_value_opt_budget(q, lam, mu)["V"],
            "DCA": th.value_with_cost("DCA", q, lam, mu),
        }
        assert v == pytest.approx(max(cols.values()), rel=1e-12)
        assert cols[win] == pytest.approx(v, rel=1e-12)
        assert win == max(cols, key=cols.get)


def test_hyb_value_opt_budget_branches():
    q = replace(BASE, lam=0.5, mu=0.2)
    hb = th.hyb_value_opt_budget(q, 0.5, 0.2)
    assert hb["a"] == pytest.approx(th.a_star(q))
    assert hb["V"] == pytest.approx(1 + 0.5 * th.g(hb["a"], q.alpha) - 0.2 * hb["a"])
    # mu > 1 - r: no budget is bought, the hybrid reduces to DTT
    q2 = replace(BASE, lam=0.5, mu=0.5)
    hb2 = th.hyb_value_opt_budget(q2, 0.5, 0.5)
    assert hb2["a"] == 0.0
    assert hb2["V"] == pytest.approx(th.opt_threshold("DTT", q2)["W"])
