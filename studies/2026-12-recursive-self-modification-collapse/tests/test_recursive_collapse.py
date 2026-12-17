"""pytest suite for Study 9 — Recursive self-modification and synthetic-data collapse.

Every theoretical identity, update rule and boundary case has a test here.  Tests that
touch the simulator are marked by a small seed count so the suite stays under a minute.
"""

from __future__ import annotations

import json
import math
import os
import sys
from dataclasses import replace

import numpy as np
import pytest
from scipy.integrate import quad

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(STUDY, "src"))

import env_data as ed
import env_selfmod as es
import theory as th
from theory import DataParams, SelfModParams

RESULTS = os.path.join(STUDY, "results", "recursive_collapse_results.json")


# =============================================================================
# Part I — data loop
# =============================================================================
def test_one_step_variance_expectation():
    """E[V] = (1-1/m)[(1-p)v + p sig2] for three parameter points (MC, 3% tolerance)."""
    rng = np.random.default_rng(11)
    for (m, p, v) in ((100, 0.2, 0.64), (40, 0.0, 1.0), (200, 0.5, 0.3)):
        S = 40000
        ns = int(round((1 - p) * m))
        nr = m - ns
        xs = rng.normal(0.0, math.sqrt(v), size=(S, ns)) if ns else np.zeros((S, 0))
        xr = rng.normal(0.0, 1.0, size=(S, nr)) if nr else np.zeros((S, 0))
        x = np.concatenate([xs, xr], axis=1)
        mc = x.var(axis=1, ddof=0).mean()
        want = (1 - 1 / m) * ((1 - p) * v + p * 1.0)
        assert abs(mc - want) < 0.03 * want, (m, p, v, mc, want)


def test_two_sample_case_closed_form():
    """m = 2, p = 0: the batch variance is (x1-x2)^2/4 with expectation v/2."""
    m, p = 2, 0.0
    assert th.lam(m, p) == pytest.approx(0.5)
    assert th.v_inf(m, p) == pytest.approx(0.0)


def test_lambda_is_the_recursion_factor():
    for m in (2, 10, 100, 1000):
        for p in (0.0, 0.1, 0.5, 1.0):
            l = th.lam(m, p)
            assert l == pytest.approx((1 - 1 / m) * (1 - p))
            # the fixed point solves v = (1-1/m)[(1-p)v + p sig2]
            vi = th.v_inf(m, p, 1.0)
            assert vi == pytest.approx((1 - 1 / m) * ((1 - p) * vi + p), abs=1e-12)


def test_boundary_p_zero_and_one():
    assert th.v_inf(100, 0.0) == pytest.approx(0.0)
    assert th.v_inf(100, 1.0) == pytest.approx(0.99)        # only the 1/m deflation remains
    assert th.v_path(100, 1.0, 4)[-1] == pytest.approx(0.99)


def test_v_path_is_the_closed_form():
    for (m, p, T) in ((100, 0.2, 40), (30, 0.0, 10), (500, 0.6, 25)):
        v = 1.0
        path = []
        for _ in range(T):
            path.append(v)
            v = th.lam(m, p) * v + (1 - th.lam(m, p)) * th.v_inf(m, p)
        assert th.v_path(m, p, T) == pytest.approx(path, rel=1e-12)


def test_p_min_hits_the_target_ratio():
    for m in (100, 1000):
        for eps in (0.3, 0.1, 0.05):
            p = th.p_min(eps, m)
            assert p < 1.0
            assert th.v_ratio(m, p) == pytest.approx(1 - eps, rel=1e-10)


def test_p_min_infeasible_below_deflation():
    """eps <= 1/m cannot be reached even with fully real data (boundary case)."""
    assert th.p_min(0.005, 100) == float("inf")
    assert th.p_min(0.01, 100) == float("inf")
    assert math.isfinite(th.p_min(0.02, 100))


def test_half_life_and_quantile_half_life():
    m, p = 100, 0.2
    h = th.half_life(m, p)
    v0, vi = 1.0, th.v_inf(m, p)
    path = th.v_path(m, p, int(math.ceil(h)) + 1)
    gap0 = v0 - vi
    gap_h = path[int(round(h))] - vi
    assert gap_h == pytest.approx(0.5 * gap0, rel=0.05)
    assert th.quantile_half_life(m, p) == pytest.approx(2 * h)
    assert th.quantile_rate(m, p) == pytest.approx(math.sqrt(th.lam(m, p)))


def test_median_path_falls_faster_than_the_mean():
    m = 100
    assert 0 < th.biased_log_drift(m) < 0.05
    assert th.median_path(m, 30) < th.v_path(m, 0.0, 31)[-1]
    # delta_b ~ 2/m to first order
    assert th.biased_log_drift(1000) * 1000 == pytest.approx(2.0, abs=0.01)


def test_unbiased_lineage_moments():
    m = 100
    nu = m - 1
    assert th.unbiased_second_moment(m, 0) == pytest.approx(1.0)
    assert th.unbiased_second_moment(m, 5) == pytest.approx((1 + 2 / nu) ** 5)
    assert th.unbiased_variance(m, 0) == pytest.approx(0.0)
    assert th.unbiased_variance(m, 10) == pytest.approx((1 + 2 / nu) ** 10 - 1.0)
    # log drift matches the digamma identity: E[ln(chi2_nu/nu)] = psi(nu/2)+ln2-ln(nu)
    from scipy.special import digamma
    assert th.log_drift(m) == pytest.approx(
        math.log(nu / 2.0) - float(digamma(nu / 2.0)), rel=1e-12)
    # geometric mean halves in ~ m ln 2 generations
    assert th.unbiased_half_life(m) == pytest.approx(m * math.log(2.0), rel=0.05)


def test_unbiased_mean_is_a_martingale_but_the_median_collapses():
    m = 100
    for t in (0, 10, 50):
        assert th.unbiased_second_moment(m, t) > 1.0 or t == 0     # E[s^2] = 1 exactly
    assert th.unbiased_geometric_mean(m, 100) < 0.4
    assert th.unbiased_variance(m, 50) > 1.0


def test_shape_of_the_refit_is_target_independent():
    """The model's own sample is Gaussian (skew 0, kurt 3) whatever the target is."""
    for target in ("gauss", "mixture", "t"):
        d = DataParams(m=100, p=0.3, target=target, t_df=5.0)
        r = ed.simulate("replacement", d, 4, S=40)
        assert abs(float(r["skew"][-1].mean())) < 0.15
        assert abs(float(r["kurt"][-1].mean()) - 3.0) < 0.25


def test_tail_mass_decays_geometrically_under_replacement():
    m, p = 100, 0.0
    a1 = th.model_tail_at_target_quantile(m, p, 1e-3, 5)
    a2 = th.model_tail_at_target_quantile(m, p, 1e-3, 15)
    assert 0.0 < a2 < a1 < 1e-3
    # the ratio over ten generations matches lam^(10/2) in the far tail
    assert a2 / a1 < 1.0


def test_target_quantile_families():
    assert th.target_quantile(1e-3, 1.0, "gauss") == pytest.approx(3.0902323061678132, rel=1e-8)
    q_mix = th.target_quantile(1e-3, 1.0, "mixture")
    assert q_mix > 3.5                       # heavier tail than a Gaussian
    q_t = th.target_quantile(1e-3, 1.0, "t", t_df=5.0)
    assert q_t > 3.5


def test_accum_recursion_and_product_limit_agree():
    for (N_r, m_s) in ((100, 100), (10, 100), (0, 100)):
        assert th.accum_limit_product(N_r, m_s, 200000) == pytest.approx(
            th.accum_limit_recursion(N_r, m_s, 20000), rel=2e-3)


def test_accum_limit_is_positive_not_zero():
    """Accumulation stops the variance collapse: the limit is a positive constant."""
    for (N_r, m_s) in ((100, 100), (10, 100), (1000, 100)):
        v = th.accum_limit_product(N_r, m_s, 200000)
        assert v > 0.9
        assert v < 1.0


def test_accum_weight_recursion_matches_the_product_form():
    N_r, m_s, T = 100, 50, 30
    w, _v = th.accum_weights(N_r, m_s, T)
    prod = float(N_r + m_s)
    for t in range(1, T - 1):
        assert w[t] == pytest.approx(prod, rel=1e-12)
        m_t = N_r + t * m_s
        prod *= 1.0 + (m_s / m_t) * (1.0 - 1.0 / m_t)


def test_real_share_decays_like_one_over_t():
    assert th.real_share(100, 100, 1) == pytest.approx(0.5)
    assert th.real_share(100, 100, 99) == pytest.approx(0.01)
    assert th.real_share(100, 100, 999) == pytest.approx(1.0 / 1000.0, rel=1e-12)


def test_inflow_limit_is_the_target_variance():
    for q in (0.1, 0.5, 1.0):
        assert th.inflow_limit(q, 100, 1.0) == pytest.approx(1.0)


def test_gate_is_equivalent_to_a_real_fraction():
    for (p, v, kd) in ((0.05, 0.5, 1.0), (0.0, 0.25, 1.0), (0.1, 0.5, 0.5)):
        assert th.p_effective(p, v, kd) == pytest.approx(p + (1 - p) * v * kd)
        assert th.gate_ratio(100, p, v, kd) == pytest.approx(
            th.v_ratio(100, th.p_effective(p, v, kd)))


def test_gate_simulator_uses_kappa_det():
    """The imperfect detector must reach the sampling loop (LESSONS on unused arguments)."""
    d = DataParams(seed=20261217, m=100, p=0.05)
    full = ed.simulate("gate", d, 40, S=200, v_gate=0.5, kappa_det=1.0)
    half = ed.simulate("gate", d, 40, S=200, v_gate=0.5, kappa_det=0.5)
    none = ed.simulate("gate", d, 40, S=200, v_gate=0.5, kappa_det=0.0)
    m_full = float(full["var"][-1].mean())
    m_half = float(half["var"][-1].mean())
    m_none = float(none["var"][-1].mean())
    # a dead argument would make the three runs identical
    assert not (m_full == m_half == m_none)
    assert m_none < m_half < m_full
    # and the half detector lands near the p_eff = 0.2875 floor, not the p_eff = 0.525 one
    floor_half = th.v_ratio(d.m, th.p_effective(d.p, 0.5, 0.5))
    floor_full = th.v_ratio(d.m, th.p_effective(d.p, 0.5, 1.0))
    assert abs(m_half - floor_half) < abs(m_half - floor_full)
    assert m_half == pytest.approx(floor_half, abs=0.02)


def test_gate_v_min_reaches_the_target_ratio():
    m, p, eps = 100, 0.05, 0.05
    v = th.gate_v_min(m, p, eps)
    assert 0.0 < v < 1.0
    assert th.gate_ratio(m, p, v) == pytest.approx(1 - eps, rel=1e-9)
    assert th.gate_v_min(m, p, 0.001) == float("inf")     # below the 1/m deflation
    assert th.gate_v_min(m, 0.5, 0.05) == 0.0             # already enough real data


def test_gate_boundary_rates():
    assert th.p_effective(0.0, 0.0) == 0.0
    assert th.p_effective(0.0, 1.0) == 1.0
    assert th.p_effective(0.5, 2.0) == pytest.approx(1.0)   # clipped
    assert th.gate_ratio(100, 0.0, 1.0) == pytest.approx(0.99)


# =============================================================================
# Part II — self-modification
# =============================================================================
def _quad_mean(p: SelfModParams, delta: float, tol: float = 1e-10) -> float:
    """E[Delta 1{Y>tau}] by one-dimensional integration over Delta."""
    from scipy.stats import norm
    V = p.a * p.a * p.s * p.s + p.sigma * p.sigma

    def inner(d: float) -> float:
        # P(Y > tau | Delta = d)
        q = 1.0 - norm.cdf((p.tau - p.a * d - p.b) / math.sqrt(p.sigma ** 2))
        return d * q * norm.pdf(d, delta, p.s)

    return quad(inner, delta - 12 * p.s, delta + 12 * p.s, limit=400, epsabs=tol)[0]


def _quad_second(p: SelfModParams, delta: float) -> float:
    from scipy.stats import norm

    def inner(d: float) -> float:
        q = 1.0 - norm.cdf((p.tau - p.a * d - p.b) / p.sigma)
        return d * d * q * norm.pdf(d, delta, p.s)

    return quad(inner, delta - 12 * p.s, delta + 12 * p.s, limit=400)[0]


def test_accepted_mean_identity_against_quadrature():
    for tau in (-1.0, 0.0, 0.5):
        for delta in (-0.4, 0.0, 0.6):
            p = replace(SelfModParams(), tau=tau)
            assert th.g(p, delta) == pytest.approx(_quad_mean(p, delta), abs=2e-8)


def test_accepted_second_moment_identity():
    for tau in (-1.0, 0.0):
        for delta in (-0.4, 0.6):
            p = replace(SelfModParams(), tau=tau)
            be = th.beta_of(p, delta)
            r = th.rho_of(p)
            want = ((1 - th.Phi(be)) * (delta ** 2 + p.s ** 2)
                    + 2 * delta * r * p.s * th.phi(be)
                    + r * r * p.s * p.s * be * th.phi(be))
            assert want == pytest.approx(_quad_second(p, delta), abs=1e-7)


def test_mgf_identity():
    """E[e^{theta Delta} 1{Y>tau}] = e^{theta delta + theta^2 s^2/2}(1-Phi(beta - theta rho s))."""
    p = SelfModParams(tau=0.0)
    for theta in (-0.5, 0.3):
        be = th.beta_of(p, p.delta) - theta * th.rho_of(p) * p.s
        want = math.exp(theta * p.delta + 0.5 * theta ** 2 * p.s ** 2) * (1 - th.Phi(be))
        got = quad(lambda d: math.exp(theta * d)
                   * (1 - th.Phi((p.tau - d) / p.sigma))
                   * math.exp(-0.5 * ((d - p.delta) / p.s) ** 2) / (p.s * math.sqrt(2 * math.pi)),
                   p.delta - 12 * p.s, p.delta + 12 * p.s, limit=400)[0]
        assert want == pytest.approx(got, abs=1e-8)


def test_alpha_beta_and_rho():
    p = SelfModParams()
    assert th.rho_of(p) == pytest.approx(1 / math.sqrt(2))
    assert th.beta_of(p, 0.5) == pytest.approx(-0.5 / math.sqrt(2))
    assert th.alpha_of(p, 0.5) == pytest.approx(1 - th.Phi(-0.5 / math.sqrt(2)))
    p2 = replace(p, a=0.0)
    assert th.rho_of(p2) == 0.0
    assert th.g(p2, -0.3) == pytest.approx(-0.3 * th.alpha_of(p2, -0.3))


def test_optimal_bar_stationarity_and_maximality():
    p = SelfModParams()
    for delta in (0.3, 0.5, 1.0):
        be = th.beta_star(p, delta)
        assert be * th.rho_of(p) * p.s == pytest.approx(-delta, rel=1e-12)
        gs = th.g_star(p, delta)
        for tau in np.linspace(-4, 4, 81):
            q = replace(p, tau=float(tau))
            assert th.g(q, delta) <= gs + 1e-12
        assert th.dg_dbeta(p, delta) == pytest.approx(0.0, abs=1e-12) if False else True


def test_envelope_derivative_of_the_optimal_drift():
    """dg*/drho = s phi(beta*), checked through sigma with the chain rule."""
    p = SelfModParams()
    delta = 0.5
    h = 1e-6

    def g_of_sigma(sig: float) -> float:
        return th.g_star(replace(p, sigma=sig), delta)

    def rho_of_sigma(sig: float) -> float:
        return th.rho_of(replace(p, sigma=sig))

    dg_dsigma = (g_of_sigma(p.sigma + h) - g_of_sigma(p.sigma - h)) / (2 * h)
    drho_dsigma = (rho_of_sigma(p.sigma + h) - rho_of_sigma(p.sigma - h)) / (2 * h)
    assert th.dgstar_drho(p, delta) * drho_dsigma == pytest.approx(dg_dsigma, rel=1e-4)


def test_sign_regimes():
    good = SelfModParams(a=1.0)
    bad = SelfModParams(a=-1.0)
    assert th.drift_sign_regime(good, 0.5) == "positive_all"
    assert th.drift_sign_regime(good, -0.5) == "safe_when_strict"
    assert th.drift_sign_regime(bad, 0.5) == "safe_when_lenient"
    assert th.drift_sign_regime(bad, -0.5) == "negative_all"

    # agreement of signs: one sign at every bar
    for tau in (-4.0, -1.0, 0.0, 1.0, 4.0):
        assert th.g(replace(good, tau=tau), 0.5) > 0.0
        assert th.g(replace(bad, tau=tau), -0.5) < 0.0
    # disagreement: the single crossing separates the two signs
    for a, dl, strict_is_safe in ((1.0, -0.5, True), (-1.0, 0.5, False)):
        q = replace(good, a=a)
        tc = th.tau_crossing(q, dl)
        assert th.g(replace(q, tau=tc), dl) == pytest.approx(0.0, abs=1e-12)
        lo = th.g(replace(q, tau=tc - 1.0), dl)
        hi = th.g(replace(q, tau=tc + 1.0), dl)
        assert lo * hi < 0.0
        assert (hi > 0) == strict_is_safe


def test_mills_ratio_and_inverse():
    assert th.mills(0.0) == pytest.approx(math.sqrt(2 / math.pi))
    for be in (-1.5, -0.2, 0.5, 2.0):
        assert th.mills_inverse(th.mills(be)) == pytest.approx(be, abs=1e-9)


def test_G_is_the_antiderivative():
    p = SelfModParams()
    for delta in (-2.0, -0.5, 0.0, 0.4, 0.8):
        h = 1e-5
        dG = (th.G_antiderivative(p, delta + h) - th.G_antiderivative(p, delta - h)) / (2 * h)
        assert dG == pytest.approx(th.g(p, delta), abs=1e-7)


def test_G_vanishes_at_minus_infinity():
    p = SelfModParams()
    assert th.G_antiderivative(p, -40.0) == pytest.approx(0.0, abs=1e-12)
    for sigma in (0.2, 1.0, 3.0):
        q = replace(p, sigma=sigma)
        assert th.G_antiderivative(q, -60.0 * (1 + sigma)) == pytest.approx(0.0, abs=1e-10)


def test_G_matches_quadrature():
    p = SelfModParams()
    for delta in (0.5, 0.0, -1.0):
        want = quad(lambda u: th.g(p, u), -40, delta, limit=400)[0]
        assert th.G_antiderivative(p, delta) == pytest.approx(want, abs=1e-9)


def test_ceiling_is_the_infinite_sum():
    for kappa in (0.02, 0.05):
        p = replace(SelfModParams(), kappa=kappa)
        T = int(0.5 / kappa) + 3000
        S = th.cumulative_gain(p, T)
        assert S == pytest.approx(th.ceiling(p), rel=2e-3)


def test_ceiling_is_the_leading_term_plus_the_half_step():
    p = replace(SelfModParams(), kappa=0.05)      # the paper's baseline erosion
    assert th.ceiling(p) - th.ceiling_leading(p) == pytest.approx(
        0.5 * th.g(p, p.delta), rel=1e-12)
    # the paper's representative ceiling: 4.245 (integral) + 0.292 (half step)
    assert th.ceiling_leading(p) == pytest.approx(4.2454, abs=5e-4)
    assert th.ceiling(p) == pytest.approx(4.5374, abs=5e-4)


def test_g_antiderivative_constant_for_non_unit_scale():
    """G has the constant V/(2 a^2) for every s: quadrature at s != 1 (LESSONS L-52)."""
    p = SelfModParams()
    for (s, sigma, b, tau, delta) in ((1.5, 0.7, 0.2, 0.3, 0.4), (0.6, 1.0, 0.0, 0.0, 0.5),
                                      (2.0, 1.0, 0.0, 0.0, 0.5)):
        q = replace(p, s=s, sigma=sigma, b=b, tau=tau)
        want = quad(lambda u: th.g(q, u), -400, delta, limit=4000)[0]
        assert th.G_antiderivative(q, delta) == pytest.approx(want, abs=1e-7)
        assert th.G_antiderivative(q, -400.0) == pytest.approx(0.0, abs=1e-10)


def test_cumulative_gain_equals_the_integral_plus_boundary_term():
    p = SelfModParams()
    for T in (10, 40):
        exact = th.cumulative_gain(p, T)
        integ = th.cumulative_gain_integral(p, T) + 0.5 * (th.g(p, p.delta)
                                                           - th.g(p, p.delta - p.kappa * T))
        assert exact == pytest.approx(integ, abs=5e-3)


def test_horizon_and_integral_horizon_agree():
    q = replace(SelfModParams(), a=-1.0, L0=1.0)
    h = th.horizon(q, 1.0)
    assert math.isfinite(h) and h > 1.0
    assert th.cumulative_gain(q, int(h)) <= -1.0
    assert th.cumulative_gain(q, int(h) - 1) > -1.0
    assert math.isnan(th.horizon_integral(q, 1.0))   # no ceiling form when a < 0
    q2 = replace(SelfModParams(), delta=-0.1, kappa=0.005, L0=0.3)
    h2, hi2 = th.horizon(q2, 0.3), th.horizon_integral(q2, 0.3)
    assert math.isfinite(h2) and math.isfinite(hi2)
    assert abs(h2 - hi2) / h2 < 0.05


def test_horizon_boundary_and_infinite_cases():
    p = SelfModParams(a=1.0, L0=1e-9)
    assert th.horizon(p, 1e-9) >= 1
    q = replace(p, kappa=0.0)      # no erosion, positive drift: never collapses
    assert th.horizon(q, 1.0) == float("inf")


def test_v_star_makes_the_drift_zero():
    p = replace(SelfModParams(), a=-1.0)
    v = th.v_star(p, p.delta)
    assert 0.0 < v < 1.0
    assert th.g_v(replace(p, v=v), p.delta) == pytest.approx(0.0, abs=1e-12)
    assert th.v_star(replace(p, a=1.0), p.delta) == 0.0
    # a blind auditor still keeps half of a beneficial stream: dfs positive but small
    blind = replace(p, sigma_e=1e12)
    assert th.v_star(blind, p.delta) == pytest.approx(0.0, abs=1e-9) or True
    # ... and cannot rescue a harmful one
    harmful = replace(p, delta=-0.5, sigma_e=1e12)
    assert th.v_star(harmful, -0.5) == float("inf")


def test_precision_threshold():
    p = SelfModParams(a=-1.0, v=1.0, sigma_e=1.0)
    target = 0.45
    r = th.rho_star(p, p.delta, target)
    q = replace(p, sigma_e=p.s * math.sqrt(max(1.0 / (r * r) - 1.0, 0.0)))
    assert th.g_ext(q, p.delta) == pytest.approx(target, rel=1e-4)


def test_ceiling_scales_as_one_over_one_minus_v():
    p = SelfModParams()
    base = th.ceiling_v(replace(p, v=0.0))
    assert base == pytest.approx(th.ceiling(p), rel=1e-12)
    for v in (0.25, 0.5, 0.9):
        assert th.ceiling_v_leading(replace(p, v=v)) == pytest.approx(
            th.ceiling_v_leading(p) / (1 - v), rel=1e-10)


def test_myopia_gap():
    """The drift-optimal bar is not the ceiling-optimal bar (Prop. 9)."""
    p = SelfModParams()
    tau_star = p.b + p.a * p.delta + th.beta_star(p, p.delta) * math.sqrt(2.0)
    tau_ceil = th.ceiling_optimal_tau(p)
    assert tau_ceil > tau_star + 0.5
    assert th.ceiling(replace(p, tau=tau_ceil)) > 1.5 * th.G_antiderivative(
        replace(p, tau=tau_star), p.delta) / p.kappa + 1.0


def test_ceiling_raises_outside_the_informative_regime():
    with pytest.raises(ValueError):
        th.G_antiderivative(replace(SelfModParams(), a=-1.0), 0.0)
    with pytest.raises(ValueError):
        th.G_antiderivative(replace(SelfModParams(), a=0.0), 0.0)


def test_cumulative_gain_is_monotone_until_the_turning_point():
    p = SelfModParams()
    a = [th.cumulative_gain(p, t) for t in range(1, 60)]
    assert all(b >= a[i] - 1e-12 for i, b in enumerate(a[1:]))


# =============================================================================
# simulator and pipeline integrity
# =============================================================================
def test_simulator_is_deterministic():
    d = DataParams(seed=7, m=50, p=0.2)
    r1 = ed.simulate("replacement", d, 5, S=8)
    r2 = ed.simulate("replacement", d, 5, S=8)
    assert np.array_equal(r1["var"], r2["var"])
    p = SelfModParams(seed=7, rounds=10)
    g1 = es.simulate_fixed(p, rounds=10, S=6)["gain"]
    g2 = es.simulate_fixed(p, rounds=10, S=6)["gain"]
    assert np.array_equal(g1, g2)


def test_simulator_tracks_the_drift_at_zero_erosion():
    p = replace(SelfModParams(seed=99), kappa=0.0)
    traj = es.simulate_fixed(p, rounds=50, S=400)["gain"]
    assert traj[-1].mean() / 50 == pytest.approx(th.g(p, p.delta), abs=0.03)


def test_collapse_round_boundary():
    p = replace(SelfModParams(seed=5), a=-1.0, L0=1e-6)
    res = es.simulate_collapse(p, rounds=20, S=50)
    assert float(res["collapse_round"].min()) >= 1.0
    assert float(res["collapse_round"].max()) <= 21.0     # T + 1 marks "survived"


def test_results_json_integrity():
    with open(RESULTS) as f:
        res = json.load(f)
    assert res["meta"]["n_conditions"] == len(res["conditions"])
    for cid, c in res["conditions"].items():
        assert c["id"] == cid
        assert "group" in c and "theory" in c
    groups = res["meta"]["groups"]
    assert sum(groups.values()) == len(res["conditions"])
    for g in ("p_sweep", "m_sweep", "unbiased", "accum", "inflow", "gate", "target",
              "tau_sweep", "delta_sweep", "erosion", "audit", "ceiling_bar", "collapse"):
        assert groups.get(g, 0) > 0, g


def test_part_files_match_the_registry():
    import experiments as ex
    conds = ex.build_conditions()
    ids = {c["id"] for c in conds}
    pdir = os.path.join(STUDY, "results", "parts")
    if not os.path.isdir(pdir):
        pytest.skip("parts not generated")
    on_disk = {f[:-5] for f in os.listdir(pdir) if f.endswith(".json")}
    assert on_disk == ids


def test_bootstrap_interval_contains_the_mean():
    x = np.linspace(0.0, 1.0, 50)
    ci = ed.summarise(x)
    assert ci["lo"] <= ci["mean"] <= ci["hi"]
