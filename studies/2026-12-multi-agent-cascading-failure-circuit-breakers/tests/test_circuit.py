"""Unit tests for Study 18 — retry storms, load resonance, cascades and circuit breakers.

Every closed form, threshold, boundary case, both simulation environments, the provenance
gates and the stored results are tested here.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import sys

import numpy as np
import pytest
from scipy.stats import poisson

STUDY = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(STUDY, "src")
sys.path.insert(0, SRC)

import theory as th          # noqa: E402
import env_agg as ea         # noqa: E402
import env_graph as eg       # noqa: E402
import experiments as ex     # noqa: E402

RESULTS = os.path.join(STUDY, "results", "cascade_results.json")
PARTS = os.path.join(STUDY, "results", "parts")


@pytest.fixture(scope="module")
def res():
    with open(RESULTS) as f:
        return json.load(f)


# ------------------------------------------------------------------ model / parameters
def test_params_check_and_replace():
    th.BASE.check()
    Q = th.BASE.with_(rho=0.5)
    assert Q.rho == 0.5 and th.BASE.rho == 0.6
    th.ALT1.check()
    th.ALT2.check()


def test_u_and_q_of():
    Q = th.BASE
    assert th.u_retry(Q) == pytest.approx(Q.r * Q.q0)
    assert th.q_of(Q, 1.0) == pytest.approx(Q.q0)
    assert th.q_of(Q, 2.0) == pytest.approx(Q.q0 * 2 ** Q.alpha)


# ------------------------------------------------------------------ proposition 1
def test_fold_identities():
    for Q in (th.BASE, th.ALT1, th.ALT2):
        xs = th.fold_x(Q)
        assert th.F_load(Q, xs) == pytest.approx(th.fold_load(Q), rel=1e-12)
        assert th.fold_load(Q) == pytest.approx(Q.alpha / (Q.alpha + 1.0) * xs, rel=1e-12)
        assert (Q.alpha + 1.0) * th.u_retry(Q) * xs ** Q.alpha == pytest.approx(1.0, rel=1e-12)
        assert th.amplification(Q, xs) == pytest.approx(th.amp_at_fold(Q), rel=1e-12)
        assert th.amp_at_fold(Q) == pytest.approx((Q.alpha + 1.0) / Q.alpha)
        # M-1: at the fold the map derivative G' = alpha u x^alpha / (1 - u x^alpha) equals 1
        u = th.u_retry(Q)
        g = Q.alpha * u * xs ** Q.alpha / (1.0 - u * xs ** Q.alpha)
        assert g == pytest.approx(1.0, rel=1e-12)


def test_fold_derivative_vanishes():
    Q = th.BASE
    h = 1e-6
    d = (th.F_load(Q, th.fold_x(Q) + h) - th.F_load(Q, th.fold_x(Q) - h)) / (2 * h)
    assert abs(d) < 1e-5


def test_regimes_and_ceiling():
    Q = th.BASE
    assert th.regime(Q.with_(rho=0.45)) == "safe"
    assert th.regime(Q.with_(rho=0.81)) == "over_capacity"
    assert th.regime(Q.with_(rho=0.90)) == "storm"
    assert th.ceiling_load(Q) == pytest.approx(1.0 - th.u_retry(Q))
    assert th.stable_root(Q.with_(rho=th.ceiling_load(Q))) == pytest.approx(1.0, abs=1e-12)


def test_tricritical_and_reachability():
    Q = th.BASE
    assert th.u_tricritical(Q) == pytest.approx(1.0 / (Q.alpha + 1.0))
    # at u = u_tc the fold sits exactly at the capacity ceiling
    Qt = Q.with_(r=th.u_tricritical(Q) / Q.q0)
    assert th.fold_x(Qt) == pytest.approx(1.0, rel=1e-12)
    assert th.fold_load(Qt) == pytest.approx(th.ceiling_load(Qt), rel=1e-12)
    # at u = u_min the fold load equals 1
    Qu = Q.with_(r=th.u_min_reachable(Q) / Q.q0)
    assert th.fold_load(Qu) == pytest.approx(1.0, rel=1e-12)
    # r <= 1/(alpha+1): the fold lies beyond saturation -> threshold is (1-r) x_q
    Qr = Q.with_(r=0.2)
    assert th.threshold_is_fold(0, Qr) is False
    assert th.threshold_load(0, Qr) == pytest.approx((1 - Qr.r) * th.x_q(Qr))


def test_critical_retry_intensity():
    Q = th.BASE.with_(rho=0.8)
    assert th.ucrit_unsaturated(Q, 0.8) is True
    r_c = th.r_critical(Q)
    assert r_c == pytest.approx(th.u_critical(Q, 0.8) / Q.q0, rel=1e-12)
    Qr = Q.with_(r=r_c)
    assert th.fold_load(Qr) == pytest.approx(0.8, rel=1e-12)
    # no storm below, storm above
    assert th.regime(Q.with_(r=r_c * 0.99)) != "storm"
    assert th.regime(Q.with_(r=min(1.0, r_c * 1.01))) == "storm"
    # M-5: when the fold at u_c is saturated the critical retry probability is the
    # saturation boundary r_c = 1 - rho/x_q (counterexample q0=1, alpha=2, rho=0.90)
    Qs = th.BASE.with_(q0=1.0, alpha=2.0, rho=0.90)
    assert th.ucrit_unsaturated(Qs, 0.90) is False
    rc = th.r_critical(Qs, 0.90)
    assert rc == pytest.approx(1.0 - 0.90 / th.x_q(Qs), rel=1e-12)
    assert rc == pytest.approx(0.10, rel=1e-12)
    assert th.fold_x(Qs.with_(r=rc)) > th.x_q(Qs)   # the fold at r_c lies beyond saturation
    assert th.threshold_load(0, Qs.with_(r=rc)) == pytest.approx(0.90, rel=1e-12)
    assert th.regime(Qs.with_(r=rc * 0.99)) != "storm"
    assert th.regime(Qs.with_(r=rc * 1.01)) == "storm"


def test_stable_and_unstable_roots():
    Q = th.BASE
    for rho in (0.3, 0.6, 0.8, 0.84):
        xm = th.stable_root(Q, rho)
        xu = th.unstable_root(Q, rho)
        assert xm < xu
        assert th.F_load(Q, xm) == pytest.approx(rho, rel=1e-12)
        assert th.F_load(Q, xu) == pytest.approx(rho, rel=1e-12)
        # M-1: G'(x) = alpha u x^alpha / (1 - u x^alpha) is positive, < 1 at the stable
        # root and > 1 at the unstable root (|G'| < 1 iff x < x*)
        u = th.u_retry(Q)
        for x, above in ((xm, False), (xu, True)):
            g = Q.alpha * u * x ** Q.alpha / (1.0 - u * x ** Q.alpha)
            assert g > 0.0
            assert (g < 1.0) == (x < th.fold_x(Q))
            assert (g > 1.0) == above
    assert th.stable_root(Q, 0.95) is None
    assert th.unstable_root(Q, 0.95) is None


def test_saturation_branch():
    Q = th.BASE
    xsat = th.saturation_load(Q, 0.9)
    assert xsat == pytest.approx(0.9 / (1.0 - Q.r))
    assert xsat > th.x_q(Q)
    # fixed point of the saturated map h(x) = rho + r x
    assert xsat == pytest.approx(0.9 + Q.r * xsat)
    assert math.isinf(th.saturation_load(Q.with_(r=1.0), 0.9))


# ------------------------------------------------------------------ proposition 2
def test_dephase_limits_and_monotonicity():
    assert th.dephase_fixed(0.0, 3) == 1.0
    assert th.dephase_fresh(0.0, 3) == 1.0
    vals = [th.dephase_fixed(s, 3) for s in (0.1, 0.2, 0.4, 0.8)]
    assert all(vals[i] > vals[i + 1] for i in range(3))
    vals = [th.dephase_fresh(0.3, k) for k in (1, 2, 3, 5)]
    assert all(vals[i] > vals[i + 1] for i in range(3))
    # fresh jitter spreads more slowly than a fixed drift
    assert th.dephase_fresh(0.3, 5) > th.dephase_fixed(0.3, 5)


def test_drift_critical_solves_peak_equals_capacity():
    P = th.BASE
    for k in (1, 3, 8):
        s = th.drift_critical(P, k, fresh=False)
        assert th.peak_fixed(P, k, s) == pytest.approx(P.cap, rel=1e-10)
        s2 = th.drift_critical(P, k, fresh=True)
        assert th.peak_fresh(P, k, s2) == pytest.approx(P.cap, rel=1e-10)
    # boundary: N <= C needs no jitter
    assert th.drift_critical(P.with_(n_cohort=500.0), 3) == 0.0


def test_wave_peaks_and_jitter_threshold():
    for J in (1, 2, 5, 9):
        assert th.wave_peak_exact(1, J) == pytest.approx(1.0 / (J + 1.0))
        assert th.wave_peak_exact(2, J) == pytest.approx(1.0 / (J + 1.0))
        for n in (1, 2, 3, 4, 6):
            assert th.wave_peak_exact(n, J) <= 1.0 / (J + 1.0) + 1e-15
    assert th.wave_peak_exact(3, 0) == 1.0
    # exact pmf sums to 1
    for (n, J) in ((3, 4), (4, 3), (2, 7)):
        tot = sum(th.pmf_incl_excl(n, J, s) for s in range(n * J + 1))
        assert tot == pytest.approx(1.0, rel=1e-12)
        conv = th.sum_uniform_pmf(n, J)
        assert conv.max() == pytest.approx(th.wave_peak_exact(n, J), rel=1e-12)


def test_jitter_critical_wave1():
    P = th.BASE
    Jc = th.jitter_critical_wave1(P)
    assert P.n_cohort / (Jc + 1.0) <= P.cap
    assert Jc == 0 or P.n_cohort / Jc > P.cap
    assert th.jitter_critical_wave1(P.with_(n_cohort=800.0)) == 0
    assert th.jitter_critical_wave1(P.with_(n_cohort=2500.0)) == 2


# ------------------------------------------------------------------ proposition 3
def test_percolation_threshold_and_giant_fraction():
    P = th.BASE
    assert th.theta_c(P) == pytest.approx(1.0 - 1.0 / (P.p_edge * P.kappa))
    assert th.theta_c(P.with_(kappa=1.0)) == 0.0  # boundary: subcritical everywhere
    for theta in (0.0, 0.2, 0.5, 0.6):
        S = th.giant_fraction(P, theta)
        lam = th.reproduction(P, theta)
        if lam > 1.0:
            assert S == pytest.approx(1.0 - math.exp(-lam * S), rel=1e-12)
            assert 0.0 < S < 1.0
        else:
            assert S == 0.0
    assert th.giant_fraction(P, th.theta_c(P) + 0.01) == 0.0
    assert th.giant_fraction(P, th.theta_c(P) - 0.01) > 0.0


def test_cascade_leverage_matches_finite_difference():
    P = th.BASE.with_(theta=0.4)
    h = 1e-6
    fd = (th.giant_fraction(P, 0.4 + h) - th.giant_fraction(P, 0.4 - h)) / (2 * h)
    assert fd == pytest.approx(-th.cascade_leverage(P, 0.4), rel=1e-5)
    assert th.cascade_leverage(P.with_(theta=0.9), 0.9) == 0.0


def test_targeted_placement():
    P = th.BASE
    for k0 in (3, 5, 7, 9):
        ks = np.arange(0, k0)
        direct = float(np.sum(ks * (ks - 1) * poisson.pmf(ks, P.kappa)) / P.kappa)
        assert th.targeted_branching(P, k0) / P.p_edge == pytest.approx(direct, rel=1e-12)
        cov = float(poisson.sf(k0 - 1, P.kappa))
        assert th.targeted_coverage(P, k0) == pytest.approx(cov, rel=1e-12)
    k0s = th.k0_star(P)
    assert th.targeted_branching(P, k0s) <= 1.0 < th.targeted_branching(P, k0s + 1)
    assert th.targeted_coverage(P) <= th.theta_c(P)
    assert k0s == 7 and th.targeted_coverage(P) == pytest.approx(0.3937, abs=1e-4)
    # boundary: p kappa <= 1 -> no cascade at all -> no protection needed
    assert th.k0_star(P.with_(kappa=1.0)) is None
    assert th.targeted_coverage(P.with_(kappa=1.0)) == 0.0


# ------------------------------------------------------------------ proposition 4
def test_breaker_threshold_is_bayes_optimal():
    P = th.BASE
    ks = th.k_star(P)
    risks = [th.risk(k, P) for k in range(0, 40)]
    assert risks.index(min(risks)) == ks
    assert ks == 2
    assert th.likelihood_ratio(ks - 1, P) < P.F_cost / P.H_cost <= th.likelihood_ratio(ks, P)
    assert th.alpha_false(0, P) == 1.0 and th.beta_miss(0, P) == 0.0
    # discrete derivative identity
    for k in (0, 1, 2, 4):
        lhs = th.risk(k + 1, P) - th.risk(k, P)
        rhs = float(poisson.pmf(k, th.mu0(P))) * (P.H_cost * th.likelihood_ratio(k, P) - P.F_cost)
        assert lhs == pytest.approx(rhs, rel=1e-10)


def test_frontier_slope_and_convexity():
    P = th.BASE
    for k in (0, 1, 2, 3):
        da = th.alpha_false(k, P) - th.alpha_false(k + 1, P)
        db = th.beta_miss(k + 1, P) - th.beta_miss(k, P)
        assert db / da == pytest.approx(th.frontier_slope(k, P), rel=1e-10)
        assert th.frontier_convex(P, k)
    assert th.alpha_false(0, P) > th.alpha_false(1, P)
    assert th.beta_miss(0, P) < th.beta_miss(1, P)


def test_cooldown_optimum_and_boundary():
    P = th.BASE
    c = th.cooldown_rate_opt(P)
    assert c == pytest.approx(math.sqrt(P.v_val * P.b / P.c_p))
    h = 1e-6
    d = (th.cooldown_loss(c + h, P) - th.cooldown_loss(c - h, P)) / (2 * h)
    assert abs(d) < 1e-5
    # boundary c* >= 1: probe every slot
    Q = P.with_(v_val=1.0, c_p=0.01)
    assert th.cooldown_rate_opt(Q) == 1.0 and th.cooldown_admissible(Q) is False
    assert th.cooldown_loss(1.0, P) == pytest.approx(P.c_p / P.b)


# ------------------------------------------------------------------ proposition 5
def test_capped_amplification_and_critical_cap():
    assert th.amp_capped(0.3, 1) == 1.0
    assert th.amp_capped(0.3, 4) == pytest.approx(1 + 0.3 + 0.09 + 0.027)
    assert th.amp_capped(1.0, 5) == 5.0
    assert th.amp_capped(0.5, 0) == 2.0
    # boundaries
    assert th.cap_critical(th.BASE.with_(rho=0.6), 0.6, 0.2) == math.inf
    assert th.cap_critical(th.BASE.with_(rho=1.1), 1.1, 0.2) == 0.0
    rc = th.cap_critical(th.BASE, 0.9, 0.2)
    assert 0.9 * th.amp_capped(0.2, int(rc)) <= 1.0 < 0.9 * th.amp_capped(0.2, int(rc) + 1)


def test_capped_fold_loads():
    P = th.BASE
    assert th.fold_load_capped(1, P) == math.inf
    # R = 2 closed form at alpha > 1: rho_c(2) = (alpha-1)/alpha [1/(u(alpha-1))]^{1/alpha}
    a, u = P.alpha, th.u_retry(P)
    expected_r2 = (a - 1.0) / a * (1.0 / (u * (a - 1.0))) ** (1.0 / a)
    assert th.fold_load_capped(2, P) == pytest.approx(expected_r2, rel=1e-12)
    y = th.fold_x_capped(2, P)
    assert th.fold_load_capped(2, P) == pytest.approx(th.F_load_cap(P, y, 2), rel=1e-12)
    # R = 3 at alpha = 2
    y3 = th.fold_x_capped(3, P)
    assert th.fold_load_capped(3, P) == pytest.approx(th.F_load_cap(P, y3, 3), rel=1e-12)
    assert th.fold_load_capped(3, P) < th.fold_load_capped(2, P) < math.inf
    assert th.fold_load_capped(8, P) < th.fold_load_capped(3, P)
    # uncapped limit
    assert th.fold_load_capped(0, P) == pytest.approx(th.fold_load(P))
    # boundaries: alpha = 1 -> asymptote 1/u; alpha < 1 -> no fold
    assert th.fold_load_capped(2, P.with_(alpha=1.0)) == pytest.approx(1.0 / th.u_retry(P))
    assert th.fold_load_capped(2, P.with_(alpha=0.5)) == math.inf
    # threshold_load is the maximum on (0, x_q]
    assert th.threshold_load(2, P) == pytest.approx(th.F_load_cap(P, th.x_q(P), 2))
    assert th.threshold_is_fold(2, P) is False
    assert th.threshold_is_fold(3, P) is True
    assert th.threshold_load(3, P) == pytest.approx(th.fold_load_capped(3, P))


def test_stable_root_cap():
    P = th.BASE.with_(rho=0.89)
    assert th.stable_root_cap(P, 0.89, 1) == 0.89
    for R in (2, 3):
        x = th.stable_root_cap(P, 0.89, R)
        assert th.F_load_cap(P, x, R) == pytest.approx(0.89, rel=1e-12)
        assert abs(x - th.x_q(P)) > 1e-6
    assert th.stable_root_cap(P, 0.89, 4) is None
    assert th.stable_root_cap(P, 0.89, 0) is None


# ------------------------------------------------------------------ proposition 6
def test_bulkhead_optimum():
    P = th.BASE
    Bs = np.arange(1, 200)
    vals = [th.bulkhead_loss(int(b), P) for b in Bs]
    assert int(Bs[int(np.argmin(vals))]) == th.bulkhead_int(P)
    Bc = th.bulkhead_cont(P)
    f = lambda b: P.c_B * b + P.H_b * (P.q_common + (1 - P.q_common) * P.q_dom ** b)  # noqa: E731
    h = 1e-6
    assert (f(Bc + h) - f(Bc - h)) / (2 * h) == pytest.approx(0.0, abs=1e-6)
    # common mode lowers the optimum
    assert th.bulkhead_cont(P.with_(q_common=0.2)) < th.bulkhead_cont(P.with_(q_common=0.0))
    # boundary: isolation not worth it -> B* = 0, integer optimum 1
    Q = P.with_(H_b=1.0, c_B=10.0)
    assert th.bulkhead_cont(Q) == 0.0 and th.bulkhead_int(Q) == 1


def test_principal_values_are_finite():
    for Q in (th.BASE, th.ALT1, th.ALT2):
        pv = th.principal_values(Q)
        for k, v in pv.items():
            if k.startswith("x_sat"):
                continue
            assert isinstance(v, float) and math.isfinite(v), k


# ------------------------------------------------------------------ environments
def test_environment_determinism_agg():
    P = th.BASE.with_(rho=0.65)
    a = ea.task_fold(P, 123, n_seeds=4, slots=12, burn=2)
    b = ea.task_fold(P, 123, n_seeds=4, slots=12, burn=2)
    assert np.array_equal(a["main"], b["main"])
    c = ea.task_fold(P, 124, n_seeds=4, slots=12, burn=2)
    assert not np.array_equal(a["main"], c["main"])


def test_environment_determinism_graph():
    P = th.BASE.with_(rho=0.65)
    a = eg.task_fold(P, 123, n_seeds=4, slots=14, burn=2)
    b = eg.task_fold(P, 123, n_seeds=4, slots=14, burn=2)
    assert np.array_equal(a["main"], b["main"])


def test_env_agg_fold_matches_theory():
    Q = th.BASE.with_(rho=0.60)
    r = ea.task_fold(Q, 901, n_seeds=30)
    assert abs(float(r["main"].mean()) - th.stable_root(Q, 0.60)) < 0.01
    Qs = th.BASE.with_(rho=0.90)
    rs = ea.task_fold(Qs, 902, n_seeds=10)
    assert float(rs["main"].mean()) > th.x_q(th.BASE)


def test_env_graph_fold_matches_theory():
    Q = th.BASE.with_(rho=0.60)
    r = eg.task_fold(Q, 903, n_seeds=30)
    assert abs(float(r["main"].mean()) - th.stable_root(Q, 0.60)) < 0.01
    Qs = th.BASE.with_(rho=0.90)
    rs = eg.task_fold(Qs, 904, n_seeds=10)
    assert float(rs["main"].mean()) > th.x_q(th.BASE)


def test_env_resonance_matches_theory():
    r = ea.task_res_drift(th.BASE, 905, n_seeds=10, drift=0.3, wave=3)
    assert abs(float(r["main"].mean()) - th.dephase_fixed(0.3, 3)) < 0.02
    g = eg.task_res_unif(th.BASE, 906, n_seeds=10, J=9, wave=3)
    assert abs(float(g["main"].mean()) - th.wave_peak_exact(3, 9)) < 0.01


def test_env_breaker_cooldown_bulkhead_match_theory():
    r = ea.task_breaker(th.BASE, 907, n_seeds=6, k=2, blocks=600)
    assert abs(float(r["main"].mean()) - th.alpha_false(2, th.BASE)) < 0.03
    c = eg.task_cooldown(th.BASE, 908, n_seeds=6, c=0.3, n_inc=20)
    assert abs(float(c["main"].mean()) - (1 - 0.3) / 0.3) < 0.6
    b = ea.task_bulkhead(th.BASE, 909, n_seeds=6, B=5, epochs=600)
    assert abs(float(b["main"].mean()) - th.bulkhead_failure_prob(5, th.BASE)) < 0.03


def test_env_percolation_and_target():
    P = th.BASE
    r = eg.task_percolation(P, 910, n_seeds=6, theta=0.2)
    assert abs(float(r["main"].mean()) - th.giant_fraction(P, 0.2)) < 0.06
    t = eg.task_percolation_target(P, 911, n_seeds=6, k0=7)
    assert abs(float(t["branch"].mean()) - th.targeted_branching(P, 7) / P.p_edge) < 0.2
    assert float(t["main"].mean()) < 0.15


# ------------------------------------------------------------------ results / provenance
def test_results_integrity(res):
    assert res["meta"]["n_conditions"] == 167
    assert res["meta"]["seeds"] == 30
    assert res["meta"]["B_boot"] == 2000
    assert len(res["conditions"]) == 167
    n_a = sum(1 for c in res["conditions"].values() if c["env"] == "agg")
    n_b = sum(1 for c in res["conditions"].values() if c["env"] == "graph")
    assert (n_a, n_b) == (80, 87)
    for cid, c in res["conditions"].items():
        for key, d in c["meas"].items():
            assert len(d["seed"]) == 30, (cid, key)
            if d["mean"] is None:          # an all-runaway storm condition
                assert d["lo"] is None and d["hi"] is None
                continue
            assert d["lo"] <= d["mean"] + 1e-12 and d["mean"] <= d["hi"] + 1e-12, (cid, key)


def test_parts_registry_and_provenance():
    conds = ex.build_conditions()
    ids = {c["id"] for c in conds}
    present = {fn[:-5] for fn in os.listdir(PARTS) if fn.endswith(".json")}
    assert ids == present
    assert ex.provenance_problems() == []
    assert len(ids) == 167


def test_provenance_detects_edited_payload():
    conds = ex.build_conditions()
    c = conds[0]
    with open(os.path.join(PARTS, c["id"] + ".json")) as f:
        part = json.load(f)
    assert ex.part_problems(part, c) == []
    bad = copy.deepcopy(part)
    bad["meas"]["main"]["mean"] = bad["meas"]["main"]["mean"] + 1.0
    assert any("content hash" in p for p in ex.part_problems(bad, c))
    bad2 = copy.deepcopy(part)
    bad2["provenance"]["code_sha256"] = "0" * 64
    assert ex.part_problems(bad2, c)
    # wrong condition: seed changed
    bad3 = copy.deepcopy(part)
    bad3["seed"] = part["seed"] + 1
    assert ex.part_problems(bad3, c)


def test_merged_code_hash_matches_current_code(res):
    assert res["meta"]["code_sha256"] == ex.code_sha256()


def test_theory_verification_record():
    with open(os.path.join(STUDY, "results", "theory_verification.json")) as f:
        v = json.load(f)
    assert v["_summary"]["verdict"] == "PASS"
    assert v["_summary"]["n_failed"] == 0
    assert v["_summary"]["n_groups"] == 13
    assert v["_summary"]["n_checks"] >= 1000


def test_number_audit_passes():
    """The full number audit (regeneration, claims, PDF extraction, typo scan, bib gate)."""
    import subprocess
    pr = subprocess.run([sys.executable, os.path.join(SRC, "check_numbers.py")],
                        capture_output=True, text=True, cwd=STUDY)
    assert pr.returncode == 0, pr.stdout[-2000:] + pr.stderr[-2000:]
    assert "VERDICT: PASS" in pr.stdout


def test_package_zip(tmp_path):
    zp = os.path.join(STUDY, "multi_agent_cascade_package.zip")
    if not os.path.exists(zp):
        pytest.skip("package ZIP not built yet")
    import zipfile
    with zipfile.ZipFile(zp) as z:
        assert z.testzip() is None
        names = z.namelist()
        assert names == sorted(names)
        assert all("__pycache__" not in n and ".pytest_cache" not in n for n in names)
        for n in names:
            rel = n.split("/", 1)[1]
            with open(os.path.join(STUDY, rel), "rb") as f:
                assert z.read(n) == f.read(), rel
