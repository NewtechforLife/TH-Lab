"""Physics, integrator and consistency tests for the nonlinear 2-link arm.

These tests check the rigid-body model against independent numerical
computations (finite differences, the matrix exponential), verify the
conservation and convergence properties a plant must have before its numbers are
reported, and then check that the scheduling results computed on the nonlinear
plant obey the same laws as the linear one.

Run:  python3 -m pytest tests -q
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

pytestmark = pytest.mark.filterwarnings("ignore::RuntimeWarning")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import arm_dynamics as ad     # noqa: E402
import sim_core as sc         # noqa: E402

BASE = dict(T_p=0.06, sigma_mode=0.02, sigma_step=0.004, obs_noise=0.002)
ARM = ad.TwoLinkArm()


def _qgrid(n1: int = 13, n2: int = 11) -> np.ndarray:
    q1 = np.linspace(-2.5, 2.5, n1)
    q2 = np.linspace(-1.2, 1.2, n2)
    return np.array([(a, b) for a in q1 for b in q2])


# ---------------------------------------------------------------------------
# Rigid-body model
# ---------------------------------------------------------------------------
def test_mass_matrix_is_symmetric_and_positive_definite():
    qs = _qgrid()
    M = ARM.mass_matrix(qs)
    assert np.allclose(M, np.transpose(M, (0, 2, 1)))
    ev = np.linalg.eigvalsh(M)
    assert ev.min() > 1e-3
    # the conditioning stays bounded over the workspace (no singularity)
    assert ev.max(axis=1).max() / ev.min() < 40.0


def test_mass_matrix_matches_closed_form_elements():
    l1, l2, m1, m2 = ARM.l1, ARM.l2, ARM.m1, ARM.m2
    for q in [(0.0, 0.0), (0.7, -0.4), (2.1, 1.1)]:
        c2 = math.cos(q[1])
        m11 = (m1 + m2) * l1**2 + m2 * l2**2 + 2 * m2 * l1 * l2 * c2
        m12 = m2 * l2**2 + m2 * l1 * l2 * c2
        m22 = m2 * l2**2
        got = ARM.mass_matrix(np.array([q]))[0]
        assert got[0, 0] == pytest.approx(m11, rel=1e-14)
        assert got[0, 1] == pytest.approx(m12, rel=1e-14)
        assert got[1, 0] == pytest.approx(m12, rel=1e-14)
        assert got[1, 1] == pytest.approx(m22, rel=1e-14)


def test_coriolis_matrix_is_the_christoffel_form_of_numeric_derivative():
    """C(q,qd) built from the analytic form equals the Christoffel construction
    of the *numerically* differentiated mass matrix."""
    eps = 1e-6
    for q in [(0.4, -0.9), (-1.2, 0.7)]:
        qd = np.array([0.8, -1.3])
        D = (ARM.mass_matrix(np.array([q]) + np.array([0, eps]))[0]
             - ARM.mass_matrix(np.array([q]) - np.array([0, eps]))[0]) / (2 * eps)
        C_num = np.zeros((2, 2))
        for i in range(2):
            for j in range(2):
                for k in range(2):
                    dM = [np.zeros((2, 2)), D]
                    c = 0.5 * (dM[i][k, j] + dM[j][k, i] - dM[k][i, j])
                    C_num[k, j] += c * qd[i]
        C = ARM.coriolis_matrix(np.array([q]), np.array([qd]))[0]
        assert np.allclose(C, C_num, atol=1e-6), (C, C_num)
        assert np.allclose(ARM.coriolis_vector(np.array([q]), np.array([qd]))[0],
                           C @ qd, atol=1e-12)


def test_mdot_minus_2c_is_skew_symmetric():
    """The passivity property: qd^T (Mdot - 2C) qd = 0 for every state."""
    rng = np.random.default_rng(7)
    for _ in range(20):
        q = rng.uniform(-2.0, 2.0, size=(1, 2))
        qd = rng.uniform(-3.0, 3.0, size=(1, 2))
        S = ARM.mass_matrix_dot(q, qd) - 2.0 * ARM.coriolis_matrix(q, qd)
        assert np.allclose(S, -np.transpose(S, (0, 2, 1)), atol=1e-12)
        assert abs(float(qd[0] @ S[0] @ qd[0])) < 1e-12


def test_gravity_is_the_gradient_of_the_potential():
    eps = 1e-6
    for q in [(0.3, 0.2), (-0.8, 1.4), (2.4, -0.6)]:
        grad = np.zeros(2)
        for k in range(2):
            dq = np.zeros(2)
            dq[k] = eps
            grad[k] = (ARM.potential_energy(np.array([q + dq]))[0]
                       - ARM.potential_energy(np.array([q - dq]))[0]) / (2 * eps)
        assert np.allclose(ARM.gravity_vector(np.array([q]))[0], grad, atol=1e-5)


# ---------------------------------------------------------------------------
# Integrator
# ---------------------------------------------------------------------------
def _free_motion(dt: float, T: float = 2.0, q0=(0.6, -0.4), qd0=(0.0, 0.0)):
    """Torque-free motion (Kp = Kd = 0, no compensation) under gravity."""
    q = np.array([q0], dtype=float)
    qd = np.array([qd0], dtype=float)
    zero = np.zeros(2)
    for _ in range(int(round(T / dt))):
        q, qd = ARM.rk4_step(q, qd, np.zeros((1, 2)), dt, zero, zero,
                             gravity_comp=False)
    return q, qd


def test_free_motion_conserves_energy_to_round_off():
    E0 = float(ARM.energy(np.array([[0.6, -0.4]]), np.array([[0.0, 0.0]]))[0])
    assert E0 > 0
    for dt in [2e-3, 1e-3, 5e-4]:
        q, qd = _free_motion(dt, T=2.0)
        drift = abs(float(ARM.energy(q, qd)[0]) - E0) / E0
        assert drift < 1e-6, (dt, drift)
    # and the drift shrinks with the step (fourth order)
    d1 = abs(float(ARM.energy(*_free_motion(2e-3))[0]) - E0) / E0
    d2 = abs(float(ARM.energy(*_free_motion(1e-3))[0]) - E0) / E0
    assert d2 < d1


def test_rk4_converges_at_fourth_order():
    """The error of the free trajectory against a reference falls as dt^4."""
    T = 1.0
    ref, refd = _free_motion(1.0e-5, T=T, qd0=(1.0, 0.5))
    errs = []
    for dt in [8e-3, 4e-3, 2e-3]:
        q, qd = _free_motion(dt, T=T, qd0=(1.0, 0.5))
        errs.append(float(np.linalg.norm(np.concatenate([q - ref, qd - refd]))))
    for a, b in zip(errs, errs[1:]):
        assert a / b > 8.0, errs          # 16 for pure dt^4, > 8 is a safe bound


def test_one_step_matches_the_exact_zoh_solution():
    """With frozen inertia and no gravity the arm is the linear loop of
    ``theory.py``; one RK4 step must match exp(A dt) to high accuracy."""
    from scipy.linalg import expm

    Kp, Kd = sc.SimConfig().arm_gains()
    m_const = ad.const_mass_diag(ARM)
    dt = 1e-3
    z = np.array([[0.02, -0.01, 0.3, -0.2]])       # q-a, qd
    a = np.zeros((1, 2))
    q = z[:, :2].copy()
    qd = z[:, 2:].copy()
    q1, qd1 = ARM.rk4_step(q, qd, a, dt, Kp, Kd, gravity_comp=False,
                           inertia="const")
    for j in range(2):
        A = np.array([[0.0, 1.0], [-Kp[j] / m_const[j], -Kd[j] / m_const[j]]])
        zz = expm(A * dt) @ np.array([q[0, j], qd[0, j]])
        assert zz[0] == pytest.approx(q1[0, j], abs=1e-12)
        assert zz[1] == pytest.approx(qd1[0, j], abs=1e-10)


# ---------------------------------------------------------------------------
# Control loop
# ---------------------------------------------------------------------------
def _settle(a, Kp, Kd, gravity_comp=True, T=6.0, h=0.02):
    q = np.array([ad.ARM_Q_REF], dtype=float)
    qd = np.zeros_like(q)
    for _ in range(int(T / h)):
        q, qd = ARM.step(q, qd, np.array([a], dtype=float), h, Kp, Kd,
                         n_sub=8, gravity_comp=gravity_comp)
    return q[0]


def test_pd_settles_on_the_setpoint_with_gravity_compensation():
    Kp, Kd = sc.SimConfig().arm_gains()
    a = (0.9, 0.6)
    q = _settle(a, Kp, Kd, gravity_comp=True)
    assert np.max(np.abs(q - np.array(a))) < 1e-3


def test_pd_without_compensation_shows_the_predicted_droop():
    Kp, Kd = sc.SimConfig().arm_gains()
    a = np.array([0.9, 0.6])
    q = _settle(tuple(a), Kp, Kd, gravity_comp=False)
    droop = a - q
    # measured droop equals Kp^{-1} g(q) at the settled pose
    predicted = ARM.gravity_vector(q[None, :])[0] / Kp
    assert np.allclose(droop, predicted, atol=1e-4)
    assert np.linalg.norm(droop) > 0.01           # a real bias, not round-off
    assert np.all(droop > 0)                      # gravity pulls the joint back


def test_modal_frequencies_and_coupling_of_the_workspace():
    Kp, _ = sc.SimConfig().arm_gains()
    q_ref = np.array([ad.ARM_Q_REF])
    f = ad.modal_frequencies(q_ref, Kp)[0]
    assert 2.0 < f[0] < 2.8                       # coupling pulls the low mode down
    assert 5.0 < f[1] < 8.0
    qs = _qgrid()
    fq = ad.modal_frequencies(qs, Kp)
    # the modes move with configuration: that is the coupling the paper reports
    assert fq[:, 0].max() - fq[:, 0].min() > 0.1
    cr = ad.coupling_ratio(qs)
    assert 0.5 < cr.min() < cr.max() < 0.95
    # Coriolis torque on the ramp motion is a small fraction of gravity
    amp = np.array([0.6, 0.45])
    w = 2 * math.pi * 0.25
    t = np.linspace(0, 1 / 0.25, 200)
    q = np.stack([amp[0] * np.sin(w * t), amp[1] * np.sin(w * t + math.pi / 3)], axis=1)
    qd = np.stack([amp[0] * w * np.cos(w * t),
                   amp[1] * w * np.cos(w * t + math.pi / 3)], axis=1)
    ratio = (np.abs(ARM.coriolis_vector(q, qd)).max()
             / np.abs(ARM.gravity_vector(q)).max())
    assert ratio < 0.01


# ---------------------------------------------------------------------------
# The simulation on the nonlinear plant
# ---------------------------------------------------------------------------
def _arm(*, strategy="async", H=30, d=4, scenario="moving", seeds=6, **kw):
    base = dict(BASE)
    base.update(scen := {"static": dict(q0=(0.2, 0.15), T_end=2.0),
                         "moving": dict(q0=(0.0, 0.0), T_end=4.0, freq=0.25,
                                        amp=(0.6, 0.45)),
                         "impulse": dict(q0=(0.8, 0.6), T_end=2.0,
                                         kick_vel=12.0, kick_time=1.0)}[scenario])
    base.update(kw)
    base.setdefault("arm_n_sub", 4)
    cfg = sc.SimConfig(strategy=strategy, H=H, d=d, scenario=scenario,
                       seeds=seeds, **base)
    return cfg, sc.simulate(cfg, plant="arm")


def test_arm_simulation_is_deterministic():
    cfg, a = _arm()
    _, b = _arm()
    assert np.array_equal(a.err, b.err)
    assert np.array_equal(a.q, b.q)
    assert a.tau_peak == pytest.approx(b.tau_peak, rel=0)


def test_arm_holds_the_last_command_while_starved():
    cfg, ep = _arm(strategy="async", H=8, d=8, scenario="moving")
    assert ep.idle.any()
    for t in np.flatnonzero(ep.idle):
        if t == 0:
            continue
        assert np.allclose(ep.a[t], ep.a[t - 1]), t


def test_arm_starvation_law_is_identical_to_the_linear_plant():
    """The held-step share is set by the schedule, not by the plant."""
    kw = dict(BASE, q0=(0.0, 0.0), T_end=3.0, freq=0.25, amp=(0.6, 0.45))
    for H, d in [(8, 6), (20, 12), (30, 6)]:
        cfg = sc.SimConfig(strategy="async", H=H, d=d, scenario="moving",
                           seeds=6, **kw)
        lin = sc.metrics(cfg, sc.simulate(cfg, plant="linear"))
        arm = sc.metrics(cfg, sc.simulate(cfg, plant="arm"))
        assert abs(lin["idle_frac_ss"] - arm["idle_frac_ss"]) < 1e-12, (H, d)


def test_arm_stays_bounded_and_keeps_the_policy_ordering():
    kw = dict(BASE, q0=(0.0, 0.0), T_end=3.0, freq=0.25, amp=(0.6, 0.45))
    got = {}
    for strat in ["sync", "async", "rtc"]:
        cfg = sc.SimConfig(strategy=strat, H=30, d=6, scenario="moving",
                           seeds=8, arm_n_sub=4, **kw)
        m = sc.metrics(cfg, sc.simulate(cfg, plant="arm"))
        assert not m["diverged"]
        got[strat] = m
    assert got["async"]["rms"] < got["rtc"]["rms"] < got["sync"]["rms"]
    assert got["rtc"]["boundary_jump"] < 0.6 * got["async"]["boundary_jump"]


def test_results_file_records_the_arm_grid():
    path = ROOT / "results" / "r3_results.json"
    if not path.exists():
        pytest.skip("run src/run_experiments.py first")
    res = json.loads(path.read_text())
    grid = res["arm_grid"]
    assert len(grid) >= 100
    assert all(c["plant"] == "arm" for c in grid)
    assert sum(1 for c in grid if c["diverged"] > 0) == 0
    audit = res["arm_audit"]
    # the scheduling laws hold on the nonlinear plant
    assert audit["arm_idle_match_max"] < 1e-12
    assert audit["arm_succ_ramp_async"] > audit["arm_succ_ramp_rtc"] > audit["arm_succ_ramp_sync"]
    assert audit["arm_succ_step_async"] > audit["arm_succ_step_rtc"] > audit["arm_succ_step_sync"]
    assert audit["arm_starve_ramp_feas"] > 2.0 * audit["arm_starve_ramp_hold"]
    # blending still smooths more than it costs on the tracking task
    assert audit["ab_jump_ratio_ramp_async"] > 2.0
    assert res["arm_conv"][0]["rms_rel_err"] < 1e-4
