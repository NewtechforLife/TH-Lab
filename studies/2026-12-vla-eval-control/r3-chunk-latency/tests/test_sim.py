"""Unit and consistency tests for the R3 chunk/latency study.

Every theorem in the manuscript has at least one test here that compares the
closed form with the simulator that produced the reported numbers.

Run:  python3 -m pytest tests -q
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

pytestmark = pytest.mark.filterwarnings("ignore::RuntimeWarning")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import sim_core as sc      # noqa: E402
import theory as th        # noqa: E402

BASE = dict(T_p=0.06, sigma_mode=0.02, sigma_step=0.004, obs_noise=0.002)
BASE["sigma_mode"] = 0.02


# ---------------------------------------------------------------------------
# Theorem 1 - closed-loop spectrum
# ---------------------------------------------------------------------------
def test_spectral_radius_iff_critical_ratio():
    """rho < 1 exactly when h*w < s*(zeta), over a dense parameter grid."""
    bad = []
    for zeta in [0.05, 0.2, 0.4, 0.65, 0.75, 1.0, 1.5, 3.0]:
        w = 2 * math.pi * 3.0
        s_star = th.critical_ratio(zeta)
        for ratio in np.linspace(0.2, 1.8, 41):
            h = ratio * s_star / w
            rho = th.spectral_radius(w, zeta, h)
            stable = rho < 1.0 - 1e-12
            predicted = ratio < 1.0
            # allow a 1e-9 band right on the boundary
            if abs(ratio - 1.0) < 1e-6:
                continue
            if stable != predicted:
                bad.append((zeta, ratio, rho))
    assert not bad, f"stability mismatch at {bad[:5]}"


def test_jury_conditions_match_spectral_radius():
    """Independent Jury test of the same matrix agrees everywhere."""
    w, zeta = 2 * math.pi * 2.8, 0.75
    for h in np.linspace(0.002, 0.10, 60):
        Phi = th.closed_loop_matrix(w, zeta, h)
        T, D = Phi[0, 0] + Phi[1, 1], Phi[0, 0] * Phi[1, 1] - Phi[0, 1] * Phi[1, 0]
        jury_stable = (1 + T + D > 0) and (1 - T + D > 0) and (abs(D) < 1)
        assert jury_stable == (th.spectral_radius(w, zeta, h) < 1.0)


def test_critical_period_matches_held_setpoint_simulation():
    """The plant used by the simulator diverges exactly beyond Delta t*."""
    w, zeta, M = 2 * math.pi * 2.8, 0.75, 0.9
    Kp, Kd = M * w**2, 2 * zeta * w * M
    h_star = th.critical_period(w, zeta)

    def run(h: float, steps: int = 4000) -> float:
        q = np.zeros((1, 1))
        v = np.zeros((1, 1))
        a = np.ones((1, 1))                     # constant setpoint
        peak = 0.0
        for _ in range(steps):
            q, v = sc._step_linear(q, v, a, h, np.array([M]), np.array([Kp]), np.array([Kd]))
            peak = max(peak, float(abs(q[0, 0])))
        return peak

    assert run(0.85 * h_star) < 3.0
    assert run(1.15 * h_star) > 100.0


def test_control_rate_study_brackets_theory():
    """The reported control-rate sweep diverges only above Delta t*."""
    import json
    path = ROOT / "results" / "r3_results.json"
    if not path.exists():
        pytest.skip("run src/run_experiments.py first")
    rows = json.loads(path.read_text())["control_rate"]
    w1, z1 = 2 * math.pi * 2.8, 0.75
    w2, z2 = 2 * math.pi * 3.6, 0.65
    for r in rows:
        dt = r["dt_ms"] / 1000.0
        predicted_stable = dt < min(th.critical_period(w1, z1), th.critical_period(w2, z2))
        assert (r["diverged"] == 0) == predicted_stable, r


# ---------------------------------------------------------------------------
# Masks and scheduling
# ---------------------------------------------------------------------------
def test_rtc_mask_shape_and_monotonicity():
    for H, d in [(30, 6), (30, 10), (20, 4), (50, 15)]:
        s = th.planned_horizon(H, d)
        W = th.rtc_soft_mask(H, s, d)
        assert np.all(W[:d] == 1.0)
        assert np.all(W[H - s:] == 0.0)
        assert np.all(np.diff(W) <= 1e-12)


def test_rtc_mask_degenerates_to_hard_mask():
    H, d = 30, 15
    s = th.planned_horizon(H, d)             # s = 15 -> span H - s = 15 = d
    W = th.rtc_soft_mask(H, s, d)
    assert np.allclose(W, th.hard_mask(H, d))


def test_mask_max_step_bounds_the_jump():
    """The largest one-step change of the mask is <= 1 and < 1 with blend room."""
    H, d = 30, 6
    s = th.planned_horizon(H, d)
    assert th.mask_max_increment(th.hard_mask(H, d)) == 1.0
    assert th.mask_max_increment(th.rtc_soft_mask(H, s, d)) < 0.5


def test_feasibility_condition():
    assert th.realtime_feasible(20, 10, 10)
    assert not th.realtime_feasible(20, 12, 12)
    assert th.realtime_feasible(30, 15, 6)


# ---------------------------------------------------------------------------
# Scheduling / throughput
# ---------------------------------------------------------------------------
def test_sync_idle_fraction_matches_duty_formula():
    for H, d in [(20, 0), (20, 5), (30, 6), (30, 12)]:
        cfg = sc.SimConfig(strategy="sync", H=H, d=d, scenario="moving",
                           seeds=6, T_end=3.0, q0=(0.0, 0.0), freq=0.25,
                           amp=(0.6, 0.45), **BASE)
        m = sc.metrics(cfg, sc.simulate(cfg))
        # the measured value also counts the start-up wait and the final
        # partial cycle, so it may exceed d/(H+d) by up to one cycle
        assert abs(m["idle_frac"] - (1.0 - th.duty_sync(H, d))) < 0.05


def test_async_starvation_matches_prediction():
    """Measured steady-state held share equals 1 - duty of the pipelined policy."""
    errs = []
    for H, d in [(8, 4), (8, 6), (20, 10), (20, 15), (30, 20)]:
        cfg_idle = sc.SimConfig(strategy="async", H=H, d=d, scenario="moving",
                                seeds=6, T_end=3.0, q0=(0.0, 0.0), freq=0.25,
                                amp=(0.6, 0.45), **BASE)
        m = sc.metrics(cfg_idle, sc.simulate(cfg_idle))
        pred = 1.0 - th.duty_async(H, d, th.planned_horizon(H, d))
        errs.append(abs(m["idle_frac_ss"] - pred))
    assert max(errs) < 0.06, errs


def test_throughput_gain_formula():
    assert abs(th.throughput_gain(20, 10) - 1.5) < 1e-12
    assert abs(th.duty_sync(20, 0) - 1.0) < 1e-12


# ---------------------------------------------------------------------------
# Error / smoothness behaviour
# ---------------------------------------------------------------------------
def test_rmse_increases_with_delay():
    rows = []
    for d in [0, 2, 4, 6, 8, 10]:
        rows.append(sc.run_cell("async", 30, d, "moving", seeds=12, q0=(0.0, 0.0),
                                T_end=3.0, freq=0.25, amp=(0.6, 0.45), **BASE)["rms"])
    assert all(b >= a - 1e-9 for a, b in zip(rows, rows[1:])), rows


def test_rtc_reduces_boundary_jerk():
    async_m = sc.run_cell("async", 30, 6, "moving", seeds=12, q0=(0.0, 0.0),
                          T_end=3.0, freq=0.25, amp=(0.6, 0.45), **BASE)
    rtc_m = sc.run_cell("rtc", 30, 6, "moving", seeds=12, q0=(0.0, 0.0),
                        T_end=3.0, freq=0.25, amp=(0.6, 0.45), **BASE)
    assert rtc_m["boundary_jump"] < 0.6 * async_m["boundary_jump"]
    assert rtc_m["jerk_mean"] < 0.6 * async_m["jerk_mean"]


def test_blend_length_tradeoff():
    """Longer crossfades lower the boundary step and raise the tracking error."""
    jumps, rmses = [], []
    for n in [2, 4, 6, 8]:
        m = sc.run_cell("blend", 30, 6, "moving", seeds=12, n_blend=n,
                        q0=(0.0, 0.0), T_end=3.0, freq=0.25, amp=(0.6, 0.45), **BASE)
        jumps.append(m["boundary_jump"])
        rmses.append(m["rms"])
    assert all(b <= a + 1e-9 for a, b in zip(jumps, jumps[1:])), jumps
    assert all(b >= a - 1e-9 for a, b in zip(rmses, rmses[1:])), rmses


def test_plan_age_lag_scales_with_delay():
    """Steady-state lag for a ramp reference grows linearly with the plan age."""
    v, h = 1.0, 0.02
    for L in [1, 2, 5, 10]:
        assert abs(th.plan_age_lag(L, h, v) - L * h * v) < 1e-12
    assert th.plan_age_lag(10, h, v) > th.plan_age_lag(5, h, v)


def test_jerk_amplitude_scales_as_inverse_cube():
    assert abs(th.jerk_amplitude(0.02, 0.02) - 0.02 / 0.02**3) < 1e-9


def test_sync_is_worse_than_async_on_moving_target():
    sync_m = sc.run_cell("sync", 30, 10, "moving", seeds=12, q0=(0.0, 0.0),
                         T_end=3.0, freq=0.25, amp=(0.6, 0.45), **BASE)
    async_m = sc.run_cell("async", 30, 10, "moving", seeds=12, q0=(0.0, 0.0),
                          T_end=3.0, freq=0.25, amp=(0.6, 0.45), **BASE)
    assert sync_m["rms"] > async_m["rms"]


def test_impulse_rejection_is_policy_independent():
    """An impulsive disturbance is rejected by the inner loop: flat in d."""
    peaks = []
    for d in [0, 5, 10]:
        m = sc.run_cell("async", 30, d, "impulse", seeds=12, q0=(0.8, 0.6),
                        T_end=2.0, kick_vel=25.0, kick_time=1.0, **BASE)
        peaks.append(m["peak_after_kick"])
    assert max(peaks) - min(peaks) < 0.05
    assert 0.2 < peaks[0] < 0.6


# ---------------------------------------------------------------------------
# Nonlinear 2-link arm robustness
# ---------------------------------------------------------------------------
def test_arm_preserves_strategy_ordering():
    lin = {s: sc.run_cell(s, 30, 6, "moving", seeds=8, q0=(0.0, 0.0), T_end=3.0,
                          freq=0.25, amp=(0.6, 0.45), **BASE)
           for s in ["async", "rtc"]}
    arm = {s: sc.run_cell(s, 30, 6, "moving", seeds=8, plant="arm", q0=(0.0, 0.0),
                          T_end=3.0, freq=0.25, amp=(0.6, 0.45), **BASE)
           for s in ["async", "rtc"]}
    for d in (lin, arm):
        assert d["rtc"]["boundary_jump"] < d["async"]["boundary_jump"]
        assert d["async"]["rms"] < d["rtc"]["rms"]


# ---------------------------------------------------------------------------
# Reproducibility and metrics sanity
# ---------------------------------------------------------------------------
def test_bitwise_reproducibility():
    cfg = sc.SimConfig(strategy="rtc", H=20, d=4, scenario="moving", seeds=4,
                       T_end=1.0, q0=(0.0, 0.0), **BASE)
    a = sc.simulate(cfg)
    b = sc.simulate(cfg)
    assert np.array_equal(a.err, b.err)
    assert np.array_equal(a.a, b.a)


def test_metrics_are_finite():
    cfg = sc.SimConfig(strategy="rtc", H=20, d=4, scenario="moving", seeds=4,
                       T_end=1.0, q0=(0.0, 0.0), **BASE)
    m = sc.metrics(cfg, sc.simulate(cfg))
    for k in ["rms", "jerk_mean", "jerk_peak", "idle_frac", "boundary_jump"]:
        assert np.isfinite(m[k])
    assert 0.0 <= m["idle_frac"] <= 1.0


def test_results_files_are_consistent():
    import json
    path = ROOT / "results" / "r3_results.json"
    if not path.exists():
        pytest.skip("run src/run_experiments.py first")
    res = json.loads(path.read_text())
    assert len(res["grid"]) >= 100
    for c in res["grid"]:
        assert 0.0 <= c["rms"] < 1e3
        assert c["s"] <= c["H"]
    # the starvation audit is part of the results file
    assert res["audit"]["starvation_max_abs_err"] < 0.06


# ---------------------------------------------------------------------------
# Starvation state: hold vs the legacy jump, and the NaN flag
# ---------------------------------------------------------------------------
def test_starvation_holds_the_last_executed_command():
    """While the chunk is exhausted the applied command is constant (a hold)."""
    cfg = sc.SimConfig(strategy="async", H=8, d=8, scenario="impulse", seeds=4,
                       T_end=2.0, kick_vel=12.0, kick_time=1.0,
                       hold_mode="hold", **BASE)
    ep = sc.simulate(cfg)
    assert ep.idle.any(), "this cell must starve"
    for t in np.flatnonzero(ep.idle):
        if t == 0:
            continue
        assert np.allclose(ep.a[t], ep.a[t - 1]), t


def test_legacy_chunk_end_is_a_different_policy():
    """The legacy branch applied A_cur[H-1]; on a starving cell it differs."""
    kw = dict(strategy="async", H=8, d=8, scenario="moving", seeds=4, T_end=2.0,
              q0=(0.0, 0.0), freq=0.25, amp=(0.6, 0.45), **BASE)
    hold = sc.metrics(sc.SimConfig(hold_mode="hold", **kw),
                      sc.simulate(sc.SimConfig(hold_mode="hold", **kw)))
    legacy = sc.metrics(sc.SimConfig(hold_mode="chunk_end", **kw),
                        sc.simulate(sc.SimConfig(hold_mode="chunk_end", **kw)))
    assert abs(hold["rms"] - legacy["rms"]) > 1e-3


def test_nan_state_counts_as_divergence():
    """A NaN state must set diverged=True (a threshold test alone misses it)."""
    cfg = sc.SimConfig(strategy="async", H=30, d=10, scenario="moving", seeds=2,
                       h=0.1, q0=(0.0, 0.0), freq=0.25, amp=(0.6, 0.45), **BASE)
    ep = sc.simulate(cfg, plant="arm")
    if not np.isfinite(ep.q).all():
        assert ep.diverged is True
    else:
        assert ep.diverged is True or np.max(np.abs(ep.q)) <= 10.0


# ---------------------------------------------------------------------------
# Integrator: exact ZOH is stable everywhere, sub-stepping reproduces it
def test_exact_zoh_is_stable_at_every_period():
    for h in [0.001, 0.005, 0.02, 0.05, 0.0568, 0.1, 0.2, 0.5]:
        for w, z in [(2 * math.pi * 2.8, 0.75), (2 * math.pi * 3.6, 0.65)]:
            assert th.zoh_spectral_radius(w, z, h) < 1.0
    # and it decays monotonically with the period
    rho = [th.zoh_spectral_radius(2 * math.pi * 2.8, 0.75, h)
           for h in [0.001, 0.02, 0.05, 0.1, 0.5]]
    assert all(b < a for a, b in zip(rho, rho[1:]))


def test_one_step_euler_is_the_binding_constraint():
    """At h = 50 ms the Euler loop is unstable while the exact ZOH is not."""
    w, z = 2 * math.pi * 3.6, 0.65
    assert th.spectral_radius(w, z, 0.05) > 1.0
    assert th.zoh_spectral_radius(w, z, 0.05) < 1.0


def test_substepping_removes_the_rate_limit():
    import json
    path = ROOT / "results" / "r3_results.json"
    if not path.exists():
        pytest.skip("run src/run_experiments.py first")
    rows = json.loads(path.read_text())["control_rate_substep"]
    assert rows and all(r["diverged"] == 0 for r in rows)
    assert max(r["rms"] for r in rows) < 0.5


def test_async_and_rtc_coincide_without_blend_room():
    """s = max(d, H/2): when H - s <= d the soft mask is the hard mask."""
    for H, d in [(20, 10), (30, 15), (8, 8)]:
        a = sc.run_cell("async", H, d, "moving", seeds=6, q0=(0.0, 0.0),
                        T_end=2.0, freq=0.25, amp=(0.6, 0.45), **BASE)
        r = sc.run_cell("rtc", H, d, "moving", seeds=6, q0=(0.0, 0.0),
                        T_end=2.0, freq=0.25, amp=(0.6, 0.45), **BASE)
        assert abs(a["rms"] - r["rms"]) < 1e-12, (H, d)


def test_rtc_never_costs_on_the_impulse_task():
    """Reported both directions: on the disturbance RTC is never worse."""
    import json
    path = ROOT / "results" / "r3_results.json"
    if not path.exists():
        pytest.skip("run src/run_experiments.py first")
    rows = json.loads(path.read_text())["grid"]
    idx = {(c["scenario"], c["H"], c["d"], c["strategy"]): c for c in rows}
    for (scen, H, d, strat), a in idx.items():
        if scen != "impulse" or strat != "async":
            continue
        r = idx[("impulse", H, d, "rtc")]
        assert r["rms"] <= a["rms"] + 1e-12, (H, d)


def test_starvation_contrast_is_reported():
    import json
    path = ROOT / "results" / "r3_results.json"
    if not path.exists():
        pytest.skip("run src/run_experiments.py first")
    a = json.loads(path.read_text())["audit"]
    assert a["starved_cells"] > 0
    assert a["starve_hold_moving"] < a["starve_legacy_moving"]
