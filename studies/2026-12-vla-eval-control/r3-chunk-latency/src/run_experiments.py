"""Run every experiment reported in the R3 manuscript and write results/.

The linear grid, the sweeps and the whole nonlinear 2-link arm study (grid,
plant ablation, crossfade sweep, integrator convergence, structural diagnostics)
are produced by one run; the arm block is the expensive part (~150 s of ~160 s).

Outputs
-------
results/r3_results.json   full nested results (grid, sweeps, theory, headline)
results/r3_results.csv    flat table of the (strategy, scenario, H, d) grid
results/params.json       simulation parameters and provenance

Usage:  python3 src/run_experiments.py [--quick]
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import os
import platform
import sys
import time
from typing import Dict, List

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import arm_dynamics as ad       # noqa: E402
import sim_core as sc          # noqa: E402
import theory as th            # noqa: E402

SEEDS = 20
H_GRID = [4, 8, 12, 16, 20, 25, 30, 40, 50]
D_GRID = [0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25]
STRATEGIES = ["sync", "async", "rtc"]
SCENARIOS = ["static", "moving", "impulse"]

BASE = dict(T_p=0.06, sigma_mode=0.02, sigma_step=0.004, obs_noise=0.002)
SCEN = {
    "static": dict(q0=(0.2, 0.15), T_end=2.0),
    "moving": dict(q0=(0.0, 0.0), T_end=4.0, freq=0.25, amp=(0.6, 0.45)),
    "impulse": dict(q0=(0.8, 0.6), T_end=2.0, kick_vel=12.0, kick_time=1.0),
}


def cell(strategy: str, H: int, d: int, scenario: str, seeds: int = SEEDS,
         plant: str = "linear", **extra) -> Dict[str, float]:
    kw = dict(BASE)
    kw.update(SCEN[scenario])
    kw.update(extra)
    return sc.run_cell(strategy, H, d, scenario, seeds=seeds, plant=plant, **kw)


# ---------------------------------------------------------------------------
# Nonlinear 2-link arm
# ---------------------------------------------------------------------------
# RK4 sub-steps per control period for the reported arm cells.  The grid study
# uses 4, which is converged: at (H,d)=(30,4) on the ramp the ensemble RMSE
# differs by <1e-5 (relative) from n_sub=32, and by <3e-5 going from 2 to 4.
# ``arm_convergence`` records the check at run time.
ARM_N_SUB = 4
ARM_ABLATION_N_SUB = 8
VARIANTS = {
    "linear": dict(plant="linear", n_sub=50),     # linear plant, accurate integrator
    "linear_euler": dict(plant="linear", n_sub=1),  # the main grid's one-step loop
    "arm_const": dict(plant="arm", arm_inertia="const"),
    "arm_full": dict(plant="arm"),
    "arm_nocor": dict(plant="arm", arm_coriolis=False),
    "arm_pdonly": dict(plant="arm", arm_gravity_comp=False),
}


def arm_cell(strategy: str, H: int, d: int, scenario: str, seeds: int = SEEDS,
             n_sub: int = ARM_N_SUB, **extra) -> Dict[str, float]:
    kw = dict(BASE)
    kw.update(SCEN[scenario])
    kw["arm_n_sub"] = n_sub
    kw.update(extra)
    return sc.run_cell(strategy, H, d, scenario, seeds=seeds, plant="arm", **kw)


def variant_cell(variant: str, strategy: str, H: int, d: int, scenario: str,
                 seeds: int = SEEDS) -> Dict[str, float]:
    opt = dict(VARIANTS[variant])
    plant = opt.pop("plant")
    kw = dict(BASE)
    kw.update(SCEN[scenario])
    kw.update(opt)
    if plant == "arm":
        kw.setdefault("arm_n_sub", ARM_ABLATION_N_SUB)
    m = sc.run_cell(strategy, H, d, scenario, seeds=seeds, plant=plant, **kw)
    m["variant"] = variant
    return m


def sha256(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


# ---------------------------------------------------------------------------
# Nonlinear 2-link arm section
# ---------------------------------------------------------------------------
def arm_section(seeds: int, h_grid: List[int], d_grid: List[int],
                grid: List[Dict[str, float]]) -> Dict[str, object]:
    """Every nonlinear-plant experiment of Sec. \\ref{sec:arm}."""
    t0 = time.time()

    # ---------------- full grid on the nonlinear plant --------------------
    arm_grid: List[Dict[str, float]] = []
    for scenario in SCENARIOS:
        for strategy in STRATEGIES:
            for H in h_grid:
                for d in d_grid:
                    arm_grid.append(arm_cell(strategy, H, d, scenario, seeds=seeds))
    print(f"arm grid: {len(arm_grid)} cells  ({time.time() - t0:.1f}s)")

    # ---------------- ablation: which nonlinear term matters -------------- 
    ablation: List[Dict[str, float]] = []
    for variant, scenario, strategy, d in itertools.product(
            list(VARIANTS), SCENARIOS, STRATEGIES, [0, 4, 10]):
        ablation.append(variant_cell(variant, strategy, 30, d, scenario, seeds=seeds))
    print(f"arm ablation: {len(ablation)} cells  ({time.time() - t0:.1f}s)")

    # ---------------- crossfade sweep on the nonlinear plant --------------
    arm_blend: List[Dict[str, float]] = []
    for scenario in ["moving", "impulse"]:
        for H, d in [(30, 6), (30, 3)]:
            for n in [0, 1, 2, 3, 4, 6, 8, 10, 12, 15]:
                if n > H - th.planned_horizon(H, d) - d:
                    continue
                m = arm_cell("blend", H, d, scenario, seeds=seeds, n_blend=n)
                m["n_blend"] = n
                arm_blend.append(m)
    print(f"arm blend: {len(arm_blend)} rows  ({time.time() - t0:.1f}s)")

    # ---------------- integrator convergence ------------------------------
    conv = []
    for n in [2, 4, 8, 16, 32]:
        m = arm_cell("async", 30, 4, "moving", seeds=seeds, n_sub=n)
        m["n_sub"] = n
        conv.append(m)
    conv_ref = conv[-1]["rms"]
    for m in conv:
        m["rel_err"] = abs(m["rms"] - conv_ref) / conv_ref
    for m in conv:                       # keep the JSON flat and sortable
        m["rms_rel_err"] = m["rel_err"]
        m["rms_rel_err_ppm"] = 1e6 * m["rel_err"]

    # ---------------- impulse: integrator versus plant ---------------------
    # The one-step Euler loop of Eq. (2) damps a velocity kick numerically; an
    # accurate integration of the same linear plant shows the full excursion.
    imp_int = []
    for n in [1, 8, 50, 200]:
        for d in [0, 10]:
            m = sc.run_cell("async", 30, d, "impulse", seeds=seeds, n_sub=n,
                            **{**BASE, **SCEN["impulse"]})
            m["n_sub"] = n
            imp_int.append(m)
    for d in [0, 10]:
        m = arm_cell("async", 30, d, "impulse", seeds=seeds,
                     n_sub=ARM_ABLATION_N_SUB)
        m["n_sub"] = -ARM_ABLATION_N_SUB        # negative tag: nonlinear plant
        imp_int.append(m)

    # ---------------- structural diagnostics ------------------------------
    arm = ad.TwoLinkArm()
    Kp, Kd = sc.SimConfig().arm_gains()
    qs = np.array([(q1, q2) for q1 in np.linspace(-0.9, 0.9, 19)
                   for q2 in np.linspace(-0.75, 0.75, 13)])
    modal = ad.modal_frequencies(qs, Kp, arm)
    m_ref = ad.const_mass_diag(arm)
    droop = np.linalg.norm(ad.gravity_droop(qs, Kp, arm), axis=1)
    # Coriolis against gravity along the ramp reference motion
    amp = np.array(SCEN["moving"]["amp"], dtype=float)
    w = 2 * math.pi * SCEN["moving"]["freq"]
    ts = np.linspace(0.0, 1.0 / SCEN["moving"]["freq"], 200)
    qt = np.stack([amp[0] * np.sin(w * ts),
                   amp[1] * np.sin(w * ts + math.pi / 3.0)], axis=1)
    qdt = np.stack([amp[0] * w * np.cos(w * ts),
                    amp[1] * w * np.cos(w * ts + math.pi / 3.0)], axis=1)
    cor = np.abs(arm.coriolis_vector(qt, qdt)).max()
    grav = np.abs(arm.gravity_vector(qt)).max()
    diag = {
        "q_ref": list(ad.ARM_Q_REF),
        "Kp": [float(x) for x in Kp],
        "Kd": [float(x) for x in Kd],
        "mass_diag_ref": [float(x) for x in m_ref],
        "modal_ref_hz": [float(x) for x in ad.modal_frequencies(np.array([ad.ARM_Q_REF]), Kp, arm)[0]],
        "modal_low_min_hz": float(modal[:, 0].min()),
        "modal_low_max_hz": float(modal[:, 0].max()),
        "modal_high_min_hz": float(modal[:, 1].min()),
        "modal_high_max_hz": float(modal[:, 1].max()),
        "coupling_ratio_min": float(ad.coupling_ratio(qs, arm).min()),
        "coupling_ratio_max": float(ad.coupling_ratio(qs, arm).max()),
        "mass_cond_min": float(ad.condition_number(qs, arm).min()),
        "mass_cond_max": float(ad.condition_number(qs, arm).max()),
        "m11_min": float(arm.mass_matrix(qs)[:, 0, 0].min()),
        "m11_max": float(arm.mass_matrix(qs)[:, 0, 0].max()),
        "droop_max_rad": float(droop.max()),
        "gravity_torque_max": float(grav),
        "coriolis_torque_max": float(cor),
        "coriolis_over_gravity": float(cor / grav),
        "ramp_speed_max": float(np.linalg.norm(qdt, axis=1).max()),
    }

    # ---------------- audit: the laws on the nonlinear plant ---------------
    idx_lin = {(c["strategy"], c["scenario"], c["H"], c["d"]): c for c in grid}
    idx_arm = {(c["strategy"], c["scenario"], c["H"], c["d"]): c for c in arm_grid}
    common = [k for k in idx_arm if k in idx_lin]
    idle_diff = max(abs(idx_arm[k]["idle_frac_ss"] - idx_lin[k]["idle_frac_ss"])
                    for k in common)

    def mean_success(rows):
        return 100.0 * float(np.mean([r["success"] for r in rows])) if rows else float("nan")

    succ = {(scen, st): mean_success([c for c in arm_grid
                                      if c["scenario"] == scen and c["strategy"] == st])
            for scen in SCENARIOS for st in STRATEGIES}
    succ_lin = {(scen, st): mean_success([c for c in grid
                                          if c["scenario"] == scen and c["strategy"] == st])
                for scen in SCENARIOS for st in STRATEGIES}

    # starving (d > H - s) versus feasible asynchronous cells
    starv = {scen: {"starved": [], "feasible": []} for scen in SCENARIOS}
    starv_lin = {scen: {"starved": [], "feasible": []} for scen in SCENARIOS}
    for c in arm_grid:
        if c["strategy"] != "async":
            continue
        region = "starved" if c["d"] > c["H"] - c["s"] else "feasible"
        starv[c["scenario"]][region].append(c)
    for c in grid:
        if c["strategy"] != "async":
            continue
        region = "starved" if c["d"] > c["H"] - c["s"] else "feasible"
        starv_lin[c["scenario"]][region].append(c)

    def rms_of(c, key="rms"):
        return float(c[key])

    # async / RTC cell-by-cell split on the arm
    rtc = {"identical": 0, "better": 0, "worse": 0}
    rtc_scen = {scen: {"identical": 0, "better": 0, "worse": 0} for scen in SCENARIOS}
    rms_order = {"async_rtc_sync": 0, "async_only": 0, "other": 0}
    for scen in SCENARIOS:
        for H in h_grid:
            for d in d_grid:
                a = idx_arm.get(("async", scen, H, d))
                r = idx_arm.get(("rtc", scen, H, d))
                s = idx_arm.get(("sync", scen, H, d))
                if not (a and r):
                    continue
                if abs(a["rms"] - r["rms"]) < 1e-12 and abs(a["jerk_mean"] - r["jerk_mean"]) < 1e-9:
                    rtc["identical"] += 1
                    rtc_scen[scen]["identical"] += 1
                elif r["rms"] < a["rms"]:
                    rtc["better"] += 1
                    rtc_scen[scen]["better"] += 1
                else:
                    rtc["worse"] += 1
                    rtc_scen[scen]["worse"] += 1
                if s is None:
                    continue
                if a["rms"] < r["rms"] < s["rms"]:
                    rms_order["async_rtc_sync"] += 1
                elif a["rms"] < r["rms"]:
                    rms_order["async_only"] += 1
                else:
                    rms_order["other"] += 1

    ab = {(c["variant"], c["scenario"], c["strategy"], c["d"]): c for c in ablation}

    def ab_mean(variant, scen, key="success"):
        rows = [c for c in ablation
                if c["variant"] == variant and c["scenario"] == scen]
        return float(np.mean([c[key] for c in rows])) if rows else float("nan")

    def ab_cell(variant, scen, strat, d, key):
        return float(ab[(variant, scen, strat, d)][key])

    audit = {
        "arm_cells": len(arm_grid),
        "arm_diverged": int(sum(1 for c in arm_grid if c["diverged"] > 0)),
        "arm_idle_match_max": float(idle_diff),
        "arm_succ_ramp_sync": succ[("moving", "sync")],
        "arm_succ_ramp_async": succ[("moving", "async")],
        "arm_succ_ramp_rtc": succ[("moving", "rtc")],
        "arm_succ_step_sync": succ[("static", "sync")],
        "arm_succ_step_async": succ[("static", "async")],
        "arm_succ_step_rtc": succ[("static", "rtc")],
        "arm_succ_imp_sync": succ[("impulse", "sync")],
        "arm_succ_imp_async": succ[("impulse", "async")],
        "arm_succ_imp_rtc": succ[("impulse", "rtc")],
        "lin_succ_ramp_sync": succ_lin[("moving", "sync")],
        "lin_succ_ramp_async": succ_lin[("moving", "async")],
        "lin_succ_ramp_rtc": succ_lin[("moving", "rtc")],
        "lin_succ_step_sync": succ_lin[("static", "sync")],
        "lin_succ_step_async": succ_lin[("static", "async")],
        "lin_succ_step_rtc": succ_lin[("static", "rtc")],
        "lin_succ_imp_sync": succ_lin[("impulse", "sync")],
        "lin_succ_imp_async": succ_lin[("impulse", "async")],
        "lin_succ_imp_rtc": succ_lin[("impulse", "rtc")],
        "arm_starve_ramp_hold": mean_success(starv["moving"]["starved"]),
        "arm_starve_ramp_feas": mean_success(starv["moving"]["feasible"]),
        "arm_starve_step_hold": mean_success(starv["static"]["starved"]),
        "arm_starve_step_feas": mean_success(starv["static"]["feasible"]),
        "arm_starve_imp_hold": mean_success(starv["impulse"]["starved"]),
        "arm_starve_imp_feas": mean_success(starv["impulse"]["feasible"]),
        "arm_starved_async_cells": len(starv["moving"]["starved"]),
        "lin_starve_ramp_hold": mean_success(starv_lin["moving"]["starved"]),
        "lin_starve_ramp_feas": mean_success(starv_lin["moving"]["feasible"]),
        "arm_rtc_identical": rtc["identical"],
        "arm_rtc_better": rtc["better"],
        "arm_rtc_worse": rtc["worse"],
        "arm_rtc_imp_better": rtc_scen["impulse"]["better"],
        "arm_rtc_imp_worse": rtc_scen["impulse"]["worse"],
        "arm_rtc_imp_identical": rtc_scen["impulse"]["identical"],
        "arm_rtc_ramp_better": rtc_scen["moving"]["better"],
        "arm_rtc_ramp_worse": rtc_scen["moving"]["worse"],
        "arm_rtc_step_better": rtc_scen["static"]["better"],
        "arm_rtc_step_worse": rtc_scen["static"]["worse"],
        "arm_rms_order_cells": rms_order["async_rtc_sync"],
        "arm_rms_order_total": (rms_order["async_rtc_sync"] + rms_order["async_only"]
                                + rms_order["other"]),
        "arm_tau_peak_max": float(max(c["tau_peak"] for c in arm_grid)),
        "arm_rms_ratio_mean": float(np.mean([idx_arm[k]["rms"] / idx_lin[k]["rms"]
                                             for k in common if idx_lin[k]["rms"] > 1e-9])),
        "arm_rms_ratio_median": float(np.median([idx_arm[k]["rms"] / idx_lin[k]["rms"]
                                                for k in common if idx_lin[k]["rms"] > 1e-9])),
        "arm_rms_ratio_ramp": float(np.mean([idx_arm[k]["rms"] / idx_lin[k]["rms"]
                                            for k in common if k[1] == "moving"
                                            and idx_lin[k]["rms"] > 1e-9])),
        "arm_rms_ratio_step": float(np.mean([idx_arm[k]["rms"] / idx_lin[k]["rms"]
                                            for k in common if k[1] == "static"
                                            and idx_lin[k]["rms"] > 1e-9])),
        "arm_rms_ratio_imp": float(np.mean([idx_arm[k]["rms"] / idx_lin[k]["rms"]
                                           for k in common if k[1] == "impulse"
                                           and idx_lin[k]["rms"] > 1e-9])),
        "arm_succ_all_sync": float(np.mean([succ[(s_, "sync")] for s_ in SCENARIOS])),
        "arm_succ_all_async": float(np.mean([succ[(s_, "async")] for s_ in SCENARIOS])),
        "arm_succ_all_rtc": float(np.mean([succ[(s_, "rtc")] for s_ in SCENARIOS])),
        "arm_starve_ramp_factor": (mean_success(starv["moving"]["feasible"])
                                   / max(mean_success(starv["moving"]["starved"]), 1e-9)),
        "lin_starve_ramp_factor": (mean_success(starv_lin["moving"]["feasible"])
                                   / max(mean_success(starv_lin["moving"]["starved"]), 1e-9)),
        "arm_imp_peak_min": float(min(c["peak_after_kick"] for c in arm_grid
                                     if c["scenario"] == "impulse")),
        "arm_imp_peak_max": float(max(c["peak_after_kick"] for c in arm_grid
                                     if c["scenario"] == "impulse")),
        "arm_rtc_imp_pairs": (rtc_scen["impulse"]["identical"] + rtc_scen["impulse"]["better"]
                              + rtc_scen["impulse"]["worse"]),
        "arm_rtc_step_identical": rtc_scen["static"]["identical"],
        "arm_rtc_ramp_identical": rtc_scen["moving"]["identical"],
        "arm_rms_ratio_min": float(min(idx_arm[k]["rms"] / idx_lin[k]["rms"]
                                       for k in common if idx_lin[k]["rms"] > 1e-9)),
        "arm_rms_ratio_max": float(max(idx_arm[k]["rms"] / idx_lin[k]["rms"]
                                       for k in common if idx_lin[k]["rms"] > 1e-9)),
        "arm_jump_ratio_mean": float(np.mean([idx_arm[k]["boundary_jump"] / idx_lin[k]["boundary_jump"]
                                              for k in common
                                              if idx_lin[k]["boundary_jump"] > 1e-9])),
        "ab_jump_ratio_ramp_async": (ab_cell("arm_full", "moving", "async", 4, "boundary_jump")
                                     / ab_cell("arm_full", "moving", "rtc", 4, "boundary_jump")),
        "ab_jerk_ratio_ramp_async": (ab_cell("arm_full", "moving", "async", 4, "jerk_mean")
                                    / ab_cell("arm_full", "moving", "rtc", 4, "jerk_mean")),
        "ab_arm_full_succ_ramp": ab_mean("arm_full", "moving"),
        "ab_arm_const_succ_ramp": ab_mean("arm_const", "moving"),
        "ab_pdonly_succ_ramp": ab_mean("arm_pdonly", "moving"),
        "ab_pdonly_succ_step": ab_mean("arm_pdonly", "static"),
        "ab_arm_full_succ_step": ab_mean("arm_full", "static"),
        "ab_arm_full_succ_imp": ab_mean("arm_full", "impulse"),
        "ab_pdonly_succ_imp": ab_mean("arm_pdonly", "impulse"),
        "ab_arm_full_succ_step_pct": 100.0 * ab_mean("arm_full", "static"),
        "ab_pdonly_succ_step_pct": 100.0 * ab_mean("arm_pdonly", "static"),
        "ab_arm_full_succ_ramp_pct": 100.0 * ab_mean("arm_full", "moving"),
        "ab_pdonly_succ_ramp_pct": 100.0 * ab_mean("arm_pdonly", "moving"),
        "ab_arm_full_succ_imp_pct": 100.0 * ab_mean("arm_full", "impulse"),
        "ab_linear_imp_succ_pct": 100.0 * ab_mean("linear", "impulse"),
        "ab_linear_euler_imp_succ_pct": 100.0 * ab_mean("linear_euler", "impulse"),
        "ab_arm_full_rms_ramp": ab_mean("arm_full", "moving", "rms"),
        "ab_arm_const_rms_ramp": ab_mean("arm_const", "moving", "rms"),
        "ab_pdonly_rms_ramp": ab_mean("arm_pdonly", "moving", "rms"),
        "ab_nocor_rms_ramp": ab_mean("arm_nocor", "moving", "rms"),
        "ab_linear_rms_ramp": ab_mean("linear", "moving", "rms"),
        "ab_linear_euler_rms_ramp": ab_mean("linear_euler", "moving", "rms"),
        "ab_arm_full_imp_kick": ab_mean("arm_full", "impulse", "e_kick"),
        "ab_linear_imp_kick": ab_mean("linear", "impulse", "e_kick"),
        "ab_linear_euler_imp_kick": ab_mean("linear_euler", "impulse", "e_kick"),
        "ab_linear_imp_succ": ab_mean("linear", "impulse"),
        "ab_linear_euler_imp_succ": ab_mean("linear_euler", "impulse"),
        "ab_arm_full_step_err_ramp": ab_mean("arm_full", "static", "e_step"),
        "ab_pdonly_step_err_ramp": ab_mean("arm_pdonly", "static", "e_step"),
    }
    print(f"arm audit done  ({time.time() - t0:.1f}s)")
    return {"arm_grid": arm_grid, "arm_ablation": ablation,
            "arm_blend": arm_blend, "arm_conv": conv, "arm_imp_integrator": imp_int,
            "arm_diag": diag, "arm_audit": audit}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="reduced grid for smoke tests")
    args = ap.parse_args()
    t0 = time.time()
    seeds = 6 if args.quick else SEEDS
    h_grid = [8, 20, 50] if args.quick else H_GRID
    d_grid = [0, 4, 10] if args.quick else D_GRID

    # ---------------- main grid -------------------------------------------
    grid: List[Dict[str, float]] = []
    for scenario in SCENARIOS:
        for strategy in STRATEGIES:
            for H in h_grid:
                for d in d_grid:
                    grid.append(cell(strategy, H, d, scenario, seeds=seeds))
    print(f"grid: {len(grid)} cells  ({time.time() - t0:.1f}s)")

    # ---------------- control-rate study ----------------------------------
    rate_rows = []
    rate_sub_rows = []
    for dt_ms in [5, 10, 20, 30, 40, 50, 60, 75, 100]:
        h = dt_ms / 1000.0
        H = max(2, int(round(0.400 / h)))     # 400 ms prediction horizon
        d = max(0, int(round(0.100 / h)))     # 100 ms inference latency
        for strategy in STRATEGIES:
            m = cell(strategy, H, d, "moving", seeds=seeds, h=h)
            m["dt_ms"] = dt_ms
            m["rho1"] = th.spectral_radius(BASE.get("omega1", 2 * math.pi * 2.8), 0.75, h)
            m["rho2"] = th.spectral_radius(2 * math.pi * 3.6, 0.65, h)
            m["rho1_zoh"] = th.zoh_spectral_radius(2 * math.pi * 2.8, 0.75, h)
            m["rho2_zoh"] = th.zoh_spectral_radius(2 * math.pi * 3.6, 0.65, h)
            rate_rows.append(m)
            # same physical schedule, but the plant is integrated with 50
            # sub-steps per control period (the exact-ZOH regime)
            ms = cell(strategy, H, d, "moving", seeds=seeds, h=h, n_sub=50)
            ms["dt_ms"] = dt_ms
            ms["rho1_zoh"] = m["rho1_zoh"]
            ms["rho2_zoh"] = m["rho2_zoh"]
            rate_sub_rows.append(ms)
    print(f"control-rate: {len(rate_rows)} rows  ({time.time() - t0:.1f}s)")

    # ---------------- blend-length sweep ----------------------------------
    blend_rows = []
    for scenario in ["moving", "impulse"]:
        for H, d in [(30, 6), (30, 3)]:
            for n in [0, 1, 2, 3, 4, 6, 8, 10, 12, 15]:
                if n > H - th.planned_horizon(H, d) - d:
                    continue
                m = cell("blend", H, d, scenario, seeds=seeds, n_blend=n)
                m["n_blend"] = n
                blend_rows.append(m)
    print(f"blend sweep: {len(blend_rows)} rows  ({time.time() - t0:.1f}s)")

    # ---------------- 2-link arm robustness -------------------------------
    arm_res = arm_section(seeds, h_grid, d_grid, grid)
    arm_rows = [c for c in arm_res["arm_grid"]
                if c["scenario"] == "moving" and c["H"] == 30 and c["d"] in (0, 4, 10)]
    if not arm_rows:                     # quick mode: H=30 is off the reduced grid
        arm_rows = [arm_cell(s, 30, d, "moving", seeds=max(6, seeds // 2))
                    for s in STRATEGIES for d in (0, 4, 10)]
        arm_res["arm_grid"].extend(arm_rows)
    print(f"arm: {len(arm_rows)} reference rows  ({time.time() - t0:.1f}s)")

    # ---------------- theory tables ---------------------------------------
    theory_block = {}
    joints = [("joint1", 2 * math.pi * 2.8, 0.75), ("joint2", 2 * math.pi * 3.6, 0.65)]
    theory_block["critical_period"] = [
        {"joint": name, "omega": w, "zeta": z,
         "dt_star_s": th.critical_period(w, z),
         "f_star_hz": 1.0 / th.critical_period(w, z),
         "ratio_star": th.critical_ratio(z)}
        for name, w, z in joints
    ]
    theory_block["spectral_radius"] = [
        {"dt_ms": dt, "rho_joint1": th.spectral_radius(2 * math.pi * 2.8, 0.75, dt / 1000.0),
         "rho_joint2": th.spectral_radius(2 * math.pi * 3.6, 0.65, dt / 1000.0)}
        for dt in [5, 10, 20, 30, 40, 50, 55, 60, 70, 100]
    ]
    # exact zero-order-hold discretisation of the same continuous loop: the
    # integrator check of Sec. 6 (every eigenvalue is exp(lambda h), Re lambda < 0)
    theory_block["zoh"] = [
        {"dt_ms": dt,
         "rho_joint1_zoh": th.zoh_spectral_radius(2 * math.pi * 2.8, 0.75, dt / 1000.0),
         "rho_joint2_zoh": th.zoh_spectral_radius(2 * math.pi * 3.6, 0.65, dt / 1000.0)}
        for dt in [1, 5, 10, 20, 40, 50, 56.8, 75, 100, 200, 500]
    ]
    theory_block["masks"] = []
    for H, d in [(30, 6), (30, 10), (30, 15), (20, 4)]:
        s = th.planned_horizon(H, d)
        W = th.rtc_soft_mask(H, s, d)
        Wh = th.hard_mask(H, d)
        theory_block["masks"].append({
            "H": H, "d": d, "s": s,
            "span": H - s,
            "feasible": th.realtime_feasible(H, s, d),
            "blend_room": H - s - d,
            "rtc_max_step": th.mask_max_increment(W),
            "hard_max_step": th.mask_max_increment(Wh),
            "rtc_W_executed": [round(float(x), 5) for x in W[d:d + s]],
        })
    theory_block["duty"] = [
        {"H": H, "d": d, "s": th.planned_horizon(H, d),
         "duty_sync": th.duty_sync(H, d),
         "duty_async": th.duty_async(H, d, th.planned_horizon(H, d)),
         "speedup": th.throughput_gain(H, d)}
        for H, d in [(20, 0), (20, 5), (20, 10), (30, 6), (50, 10), (50, 25)]
    ]

    # ---------------- headline numbers ------------------------------------
    def find(strategy, scenario, H, d):
        for c in grid:
            if (c["strategy"], c["scenario"], c["H"], c["d"]) == (strategy, scenario, H, d):
                return c
        c = cell(strategy, H, d, scenario, seeds=seeds)   # off-grid cell (quick mode)
        grid.append(c)
        return c

    mv = [c for c in grid if c["scenario"] == "moving"]
    def rate(strategy):
        rows = [c for c in mv if c["strategy"] == strategy]
        return 100.0 * float(np.mean([c["success"] for c in rows]))

    # points used throughout the text
    ref = {
        "moving_async_H20_d0": find("async", "moving", 20, 0),
        "moving_async_H20_d10": find("async", "moving", 20, 10),
        "moving_rtc_H20_d10": find("rtc", "moving", 20, 10),
        "moving_sync_H20_d10": find("sync", "moving", 20, 10),
        "moving_async_H8_d8": find("async", "moving", 8, 8),
        "moving_sync_H20_d0": find("sync", "moving", 20, 0),
        "moving_rtc_H20_d0": find("rtc", "moving", 20, 0),
        "impulse_async_H20_d0": find("async", "impulse", 20, 0),
        "impulse_async_H20_d10": find("async", "impulse", 20, 10),
        "impulse_rtc_H20_d10": find("rtc", "impulse", 20, 10),
        "impulse_sync_H20_d10": find("sync", "impulse", 20, 10),
        "static_async_H20_d0": find("async", "static", 20, 0),
        "static_async_H20_d10": find("async", "static", 20, 10),
        "static_sync_H20_d10": find("sync", "static", 20, 10),
        "static_rtc_H20_d10": find("rtc", "static", 20, 10),
        "moving_async_H50_d4": find("async", "moving", 50, 4),
        "moving_rtc_H50_d4": find("rtc", "moving", 50, 4),
        "moving_sync_H50_d4": find("sync", "moving", 50, 4),
    }
    # jerk / boundary numbers at a blend-capable cell
    jerk_cells = {
        "moving_async_H30_d6": find("async", "moving", 30, 6),
        "moving_rtc_H30_d6": find("rtc", "moving", 30, 6),
    }
    blend_best = min(blend_rows, key=lambda r: r["jerk_mean"]) if blend_rows else None
    headline = {
        "success_rate": {s: rate(s) for s in STRATEGIES},
        "starvation_offset": float(np.mean([c["idle_frac_ss"] for c in grid if c["strategy"] == "async"])),
        "ref": ref,
        "jerk": jerk_cells,
        "blend": {
            "best_n": blend_best["n_blend"] if blend_best else None,
            "best_jerk": blend_best["jerk_mean"] if blend_best else None,
        } if blend_best else {},
        "control_rate": rate_rows,
    }

    # ---------------- audit -------------------------------------------------
    # measured starvation vs theory, for every async cell
    star = []
    for c in grid:
        if c["strategy"] != "async":
            continue
        s_pred = 1.0 - th.duty_async(c["H"], c["d"], th.planned_horizon(c["H"], c["d"]))
        star.append({"H": c["H"], "d": c["d"],
                     "measured_idle": c["idle_frac_ss"],
                     "predicted_idle": s_pred,
                     "abs_err": abs(c["idle_frac_ss"] - s_pred)})
    audit = {
        "starvation_max_abs_err": max(x["abs_err"] for x in star),
        "starvation_mean_abs_err": float(np.mean([x["abs_err"] for x in star])),
        "starvation_rows": star,
        "n_cells": len(grid),
        "seeds": seeds,
    }

    # ---------------- async vs RTC, cell by cell --------------------------
    # s = max(d, H/2), so the soft mask collapses to the hard mask whenever
    # H - s <= d: in that region the two policies are the same experiment.  The
    # counts below are reported in Sec. 6 (both directions, not only the ramp).
    idx = {(c["scenario"], c["H"], c["d"], c["strategy"]): c for c in grid}
    same, rtc_better, rtc_worse = 0, {}, {}
    for scen in SCENARIOS:
        rtc_better[scen] = rtc_worse[scen] = 0
        for H in h_grid:
            for d in d_grid:
                a = idx.get((scen, H, d, "async"))
                r = idx.get((scen, H, d, "rtc"))
                if a is None or r is None:
                    continue
                identical = (abs(a["rms"] - r["rms"]) < 1e-12
                             and abs(a["jerk_mean"] - r["jerk_mean"]) < 1e-9)
                if identical:
                    same += 1
                elif r["rms"] < a["rms"]:
                    rtc_better[scen] += 1
                elif r["rms"] > a["rms"]:
                    rtc_worse[scen] += 1
    pairs_total = sum(1 for scen in SCENARIOS for H in h_grid for d in d_grid
                      if idx.get((scen, H, d, "async")) and idx.get((scen, H, d, "rtc")))
    audit.update({
        "async_rtc_pairs": pairs_total,
        "async_rtc_identical": same,
        "async_rtc_rtc_better": sum(rtc_better.values()),
        "async_rtc_rtc_worse": sum(rtc_worse.values()),
        "async_rtc_impulse_pairs": sum(
            1 for H in h_grid for d in d_grid
            if idx.get(("impulse", H, d, "async")) and idx.get(("impulse", H, d, "rtc"))),
        "async_rtc_impulse_identical": sum(
            1 for H in h_grid for d in d_grid
            if idx.get(("impulse", H, d, "async")) and idx.get(("impulse", H, d, "rtc"))
            and abs(idx[("impulse", H, d, "async")]["rms"]
                    - idx[("impulse", H, d, "rtc")]["rms"]) < 1e-12),
        "async_rtc_impulse_better": rtc_better["impulse"],
        "async_rtc_impulse_worse": rtc_worse["impulse"],
        "async_rtc_impulse_nonidentical": (rtc_better["impulse"] + rtc_worse["impulse"]),
        "async_rtc_ramp_better": rtc_better["moving"],
        "async_rtc_ramp_worse": rtc_worse["moving"],
        "async_rtc_step_better": rtc_better["static"],
        "async_rtc_step_worse": rtc_worse["static"],
    })

    # ---------------- starvation: true hold vs the legacy jump ------------
    # The cells where the chunk really runs out, under the two behaviours the
    # simulator can produce.  This is the contrast quoted in Sec. 6.
    starved = []
    for scen in SCENARIOS:
        for c in grid:
            if c["strategy"] != "async" or c["scenario"] != scen:
                continue
            if c["idle_frac_ss"] > 0.01:            # a starvation interval exists
                starved.append((scen, c["H"], c["d"], c))
    hold_by_scen, legacy_by_scen, n_by_scen = {}, {}, {}
    drms_all = []
    for scen in SCENARIOS:
        rows = [x for x in starved if x[0] == scen]
        n_by_scen[scen] = len(rows)
        if not rows:
            hold_by_scen[scen] = legacy_by_scen[scen] = 0.0
            continue
        hold_by_scen[scen] = 100.0 * float(np.mean([x[3]["success"] for x in rows]))
        lg = []
        for _, H, d, c in rows:
            m = cell("async", H, d, scen, seeds=seeds, hold_mode="chunk_end")
            lg.append(m["success"])
            # positive = the job the true hold does worse (higher RMSE)
            drms_all.append(c["rms"] - m["rms"])
        legacy_by_scen[scen] = 100.0 * float(np.mean(lg))
    audit.update({
        "starved_cells": len(starved),
        "starved_by_scenario": n_by_scen,
        "starve_hold_moving": hold_by_scen["moving"],
        "starve_legacy_moving": legacy_by_scen["moving"],
        "starve_hold_static": hold_by_scen["static"],
        "starve_legacy_static": legacy_by_scen["static"],
        "starve_hold_impulse": hold_by_scen["impulse"],
        "starve_legacy_impulse": legacy_by_scen["impulse"],
        "starve_drms_hold_minus_legacy": float(np.mean(drms_all)) if drms_all else 0.0,
        "starve_max_drms": float(np.max(drms_all)) if drms_all else 0.0,
        "impulse_peak_min": min(c["peak_after_kick"] for c in grid if c["scenario"] == "impulse"),
        "impulse_peak_max": max(c["peak_after_kick"] for c in grid if c["scenario"] == "impulse"),
        "kick_vel": float(SCEN["impulse"]["kick_vel"]),
    })

    # ---------------- success threshold sweep (ramp) ----------------------
    # The absolute success rate is a function of the RMSE tolerance; only the
    # ordering is claimed, so the sweep is reported with it (Appendix).
    sweep = []
    for tol in [0.20, 0.25, 0.30, 0.35, 0.45, 0.50]:
        row = {"tol": tol}
        for strat in STRATEGIES:
            ss = [c for c in grid if c["strategy"] == strat and c["scenario"] == "moving"]
            ok = [float((c["diverged"] == 0) and (c["rms"] < tol)
                       and (c["max_err"] < 99.0) and (c["rms_tail"] < 0.60)) for c in ss]
            row[strat] = round(100.0 * float(np.mean(ok)), 2)
        sweep.append(row)
    audit["threshold_sweep"] = sweep
    for row in sweep:                      # flat aliases, one per (tolerance, policy)
        tag = f"{row['tol']:.2f}".replace(".", "")
        for strat in STRATEGIES:
            audit[f"sweep_{tag}_{strat}"] = row[strat]

    meta = {
        "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "platform": platform.platform(),
        "wall_seconds": round(time.time() - t0, 2),
        "source_sha256": {f: sha256(os.path.join(HERE, f))
                          for f in ["sim_core.py", "theory.py", "run_experiments.py"]},
        "seeds": seeds,
        "seed0": sc.SimConfig().seed0,
    }
    params = {
        "base": BASE,
        "scenarios": SCEN,
        "H_grid": h_grid,
        "d_grid": d_grid,
        "tau_grid_ms": [round(1000 * d * 0.02, 3) for d in d_grid],
        "strategies": STRATEGIES,
        "plant": {"M": list(sc.SimConfig().M),
                  "omega": list(sc.SimConfig().omega),
                  "zeta": list(sc.SimConfig().zeta),
                  "Kp": list(sc.SimConfig().gains()[1]),
                  "Kd": list(sc.SimConfig().gains()[2])},
        "success_tolerance": sc.SUCCESS_TOL,
        "integrator": {"linear": "semi-implicit Euler, n_sub sub-steps per control period",
                        "default_n_sub": 1,
                        "substep_check_n_sub": 50,
                        "starvation_hold_mode": "hold (last executed command)",
                        "legacy_hold_mode": "chunk_end (A_cur[H-1]), contrast only"},
        "arm": {"l": list(sc.ARM_L), "m": list(sc.ARM_M), "g": sc.GRAV,
                "q_ref": list(ad.ARM_Q_REF),
                "Kp": [float(x) for x in sc.SimConfig().arm_gains()[0]],
                "Kd": [float(x) for x in sc.SimConfig().arm_gains()[1]],
                "n_sub_grid": ARM_N_SUB, "n_sub_ablation": ARM_ABLATION_N_SUB,
                "integrator": "classical RK4, command held over the sub-step"},
        "kick_vel": float(SCEN["impulse"]["kick_vel"]),
    }

    out = {"meta": meta, "params": params, "theory": theory_block,
           "grid": grid, "control_rate": rate_rows,
           "control_rate_substep": rate_sub_rows,
           "blend_sweep": blend_rows,
           "arm": arm_rows, "headline": headline, "audit": audit}
    for key in ("arm_grid", "arm_ablation", "arm_blend", "arm_conv", "arm_diag",
                "arm_audit", "arm_imp_integrator"):
        out[key] = arm_res[key]

    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    with open(os.path.join(ROOT, "results", "r3_results.json"), "w") as f:
        json.dump(out, f, indent=1)

    keys = ["scenario", "strategy", "H", "d", "s", "tau_ms", "rms", "rms_tail",
            "max_err", "jerk_mean", "jerk_peak", "boundary_jump", "boundary_jerk",
            "idle_frac_ss", "settle_time", "recovery_time", "e_step", "e_kick",
            "success", "diverged"]
    with open(os.path.join(ROOT, "results", "r3_results.csv"), "w") as f:
        f.write(",".join(keys) + "\n")
        for c in grid:
            f.write(",".join(str(c.get(k, "")) for k in keys) + "\n")
    with open(os.path.join(ROOT, "results", "params.json"), "w") as f:
        json.dump(params, f, indent=1)

    print(json.dumps({"cells": len(grid), "starve_err": audit["starvation_max_abs_err"],
                      "success": headline["success_rate"],
                      "arm_cells": len(arm_res["arm_grid"]),
                      "arm_success": {s: round(arm_res["arm_audit"][f"arm_succ_ramp_{s}"], 1)
                                      for s in STRATEGIES},
                      "wall_s": meta["wall_seconds"]}, indent=1))


if __name__ == "__main__":
    main()
