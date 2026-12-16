"""Generate figures fig1-fig4 (PDF + 300 dpi PNG) from results/r3_results.json.

Usage:  python3 src/make_figures.py
"""

from __future__ import annotations

import json
import math
import os
import sys
from typing import Dict, List

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt       # noqa: E402
from matplotlib.ticker import FixedFormatter, FixedLocator, NullFormatter, NullLocator  # noqa: E402
import numpy as np                    # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, LogNorm  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FIG = os.path.join(ROOT, "figures")
sys.path.insert(0, HERE)

import sim_core as sc                 # noqa: E402
import theory as th                   # noqa: E402

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["DejaVu Serif"],
    "font.size": 8.5,
    "axes.labelsize": 8.5,
    "axes.titlesize": 9,
    "legend.fontsize": 7.5,
    "xtick.labelsize": 7.5,
    "ytick.labelsize": 7.5,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.dpi": 120,
    "savefig.bbox": "tight",
})

CMAP = LinearSegmentedColormap.from_list(
    "r3", ["#f7fbff", "#c6dbef", "#6baed6", "#2171b5", "#08306b"])
ACC = {"sync": "#b2182b", "async": "#2166ac", "rtc": "#1b7837", "blend": "#762a83"}


def load() -> Dict:
    with open(os.path.join(ROOT, "results", "r3_results.json")) as f:
        return json.load(f)


def cell_of(res, strategy, scenario, H, d) -> Dict:
    for c in res["grid"]:
        if (c["strategy"], c["scenario"], c["H"], c["d"]) == (strategy, scenario, H, d):
            return c
    raise KeyError((strategy, scenario, H, d))


def grid_of(res, strategy, scenario, key):
    Hs = sorted({c["H"] for c in res["grid"]})
    ds = sorted({c["d"] for c in res["grid"]})
    Z = np.full((len(Hs), len(ds)), np.nan)
    for c in res["grid"]:
        if c["strategy"] == strategy and c["scenario"] == scenario:
            Z[Hs.index(c["H"]), ds.index(c["d"])] = c[key]
    return np.array(Hs), np.array(ds), Z


def save(fig, name: str) -> None:
    os.makedirs(FIG, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(FIG, f"{name}.{ext}"), dpi=300 if ext == "png" else None)
    # keep the copy the LaTeX build reads in step with the figure
    import shutil
    latex_fig = os.path.join(ROOT, "latex", "figures")
    os.makedirs(latex_fig, exist_ok=True)
    shutil.copyfile(os.path.join(FIG, f"{name}.pdf"), os.path.join(latex_fig, f"{name}.pdf"))
    plt.close(fig)
    print("wrote", name)


# ---------------------------------------------------------------------------
# Figure 1 - phase diagrams
# ---------------------------------------------------------------------------
def fig1(res: Dict) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(7.2, 5.5))
    (a, b), (c, e) = axes
    Hs, ds, _ = grid_of(res, "async", "moving", "rms")

    # (a) starvation map with the predicted level sets of the duty formula
    _, _, Z = grid_of(res, "async", "moving", "idle_frac_ss")
    im = a.pcolormesh(ds, Hs, Z, cmap=CMAP, vmin=0, vmax=1, shading="nearest")
    P = np.array([[1.0 - th.duty_async(int(H), int(d), th.planned_horizon(int(H), int(d)))
                   for d in ds] for H in Hs])
    cs = a.contour(ds, Hs, P, levels=[0.01, 0.5], colors="k", linestyles="--", linewidths=0.9)
    a.clabel(cs, fmt="%.2f", fontsize=6, colors="k")
    a.plot([], [], "k--", lw=0.9, label="duty model")
    a.legend(loc="lower right", frameon=False, fontsize=6.5)
    dd = np.linspace(0, ds.max(), 200)
    a.plot(dd, 2 * dd, "k:", lw=1.0)
    a.set_xlabel(r"inference delay $d$ (steps, $\tau = d\Delta t$)")
    a.set_ylabel(r"prediction horizon $H$ (steps)")
    a.set_title("(a) starvation: held-step share (async)")
    a.set_yticks(Hs)
    cb = fig.colorbar(im, ax=a, fraction=0.046, pad=0.02)
    cb.set_label("held steps", fontsize=7)

    def rmse_panel(ax, strat, title, delta=False):
        _, _, Za = grid_of(res, "async", "moving", "rms")
        _, _, Zr = grid_of(res, strat, "moving", "rms")
        Z = Zr - Za if delta else Zr
        if delta:
            im = ax.pcolormesh(ds, Hs, Z, cmap="RdBu_r", vmin=-0.05, vmax=0.05,
                               shading="nearest")
            ax.contour(ds, Hs, Z, levels=[0.02], colors="k", linewidths=0.7)
            cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.02)
            cb.set_label(r"$\Delta$RMSE (rad)", fontsize=7)
        else:
            im = ax.pcolormesh(ds, Hs, np.clip(Z, 0.15, 0.75), cmap=CMAP, vmin=0.15,
                               vmax=0.70, shading="nearest")
            cs = ax.contour(ds, Hs, Z, levels=[0.30], colors="k", linewidths=1.0)
            ax.clabel(cs, fmt="%.2f", fontsize=6)
            cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.02)
            cb.set_label("RMSE (rad)", fontsize=7)
        ax.axhline(0, color="none")
        ax.plot(dd, 2 * dd, "k:", lw=1.0)
        ax.set_xlabel(r"inference delay $d$ (steps)")
        ax.set_ylabel(r"prediction horizon $H$ (steps)")
        ax.set_title(title)
        ax.set_yticks(Hs)

    rmse_panel(b, "async", "(b) async: tracking RMSE, success contour")
    rmse_panel(c, "rtc", "(c) RTC minus async: cost of blending", delta=True)
    rmse_panel(e, "sync", "(d) stop-and-wait: tracking RMSE")

    fig.tight_layout()
    save(fig, "fig1_phase_diagram")


# ---------------------------------------------------------------------------
# Figure 2 - error / smoothness trade-off and design curves
# ---------------------------------------------------------------------------
def fig2(res: Dict) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.45))
    fig.subplots_adjust(wspace=0.52)

    # (a) RMSE vs boundary step over the whole moving grid
    ax = axes[0]
    for strat in ["sync", "async", "rtc"]:
        rows = [c for c in res["grid"] if c["scenario"] == "moving" and c["strategy"] == strat]
        ax.scatter([c["boundary_jump"] for c in rows], [c["rms"] for c in rows],
                   s=7, alpha=0.7, c=ACC[strat], label=strat, linewidths=0)
    ax.set_xlabel(r"boundary step $\max|\Delta a|/\Delta t$ (rad/s)")
    ax.set_ylabel("tracking RMSE (rad)")
    ax.set_title("(a) error-smoothness plane", fontsize=8.5)
    ax.legend(frameon=False, loc="upper left", markerscale=1.8)
    ax.axhline(0.30, color="0.4", lw=0.7, ls=":")
    ax.text(19, 0.315, "success limit", fontsize=6, color="0.35", ha="right")

    # (b) crossfade sweep, both series normalised to their maximum
    ax = axes[1]
    fam = [r for r in res["blend_sweep"]
           if r["scenario"] == "moving" and r["H"] == 30 and r["d"] == 6]
    n = [r["n_blend"] for r in fam]
    rms = np.array([r["rms"] for r in fam])
    jmp = np.array([r["boundary_jump"] for r in fam])
    ax.plot(n, jmp / jmp.max(), "-s", ms=3, lw=1.0, color=ACC["async"],
            label=r"boundary step $\max|\Delta a|/\Delta t$")
    ax.plot(n, (rms - rms.min()) / (rms.max() - rms.min()) * 0.9 + 0.08,
            "-o", ms=3, lw=1.0, color=ACC["blend"], label="tracking RMSE")
    ax.set_xlabel("crossfade length $n_b$ (steps)")
    ax.set_ylabel("normalised (0-1)")
    ax.set_title(r"(b) blending at $H=30$, $d=6$", fontsize=8.5)
    ax.legend(frameon=False, loc="lower right", fontsize=6.5)
    ax.set_ylim(-0.08, 1.12)

    # (c) control-rate limit
    ax = axes[2]
    rows = [r for r in res["control_rate"] if r["strategy"] == "async"]
    dts = np.array([r["dt_ms"] for r in rows])
    rmsr = np.array([min(r["rms"], 3.0) for r in rows])
    ax.semilogy(dts, rmsr, "-o", ms=3, lw=1.0, color=ACC["async"], label="async RMSE")
    for j, (w, z, lab) in enumerate([(2 * math.pi * 2.8, 0.75, r"$\Delta t^\ast_1$"),
                                     (2 * math.pi * 3.6, 0.65, r"$\Delta t^\ast_2$")]):
        xstar = 1000 * th.critical_period(w, z)
        ax.axvline(xstar, color="k", ls="--", lw=0.8)
        ax.annotate(lab, xy=(xstar, 0.26), xytext=(xstar - 3, 0.26),
                    fontsize=6.5, rotation=90, ha="right", va="bottom")
    ax.set_xlabel(r"control period $\Delta t$ (ms)")
    ax.set_ylabel("tracking RMSE (rad)")
    ax.set_title("(c) sampling-rate limit", fontsize=8.5)
    ax.axhline(0.30, color="0.4", lw=0.7, ls=":")

    save(fig, "fig2_tradeoff")


# ---------------------------------------------------------------------------
# Figure 3 - impulse disturbance recovery
# ---------------------------------------------------------------------------
def _run(strategy, H, d, scenario, **kw):
    base = dict(T_p=0.06, sigma_mode=0.02, sigma_step=0.004, obs_noise=0.002)
    scen = {"static": dict(q0=(0.2, 0.15), T_end=2.0),
            "moving": dict(q0=(0.0, 0.0), T_end=4.0, freq=0.25, amp=(0.6, 0.45)),
            "impulse": dict(q0=(0.8, 0.6), T_end=2.0, kick_vel=12.0, kick_time=1.0)}
    base.update(scen[scenario])
    base.update(kw)
    cfg = sc.SimConfig(strategy=strategy, H=H, d=d, scenario=scenario, seeds=20, **base)
    return cfg, sc.simulate(cfg)


def fig3(res: Dict) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.45))
    fig.subplots_adjust(wspace=0.38)

    def traces(ax, d, title):
        for strat in ["sync", "async", "rtc"]:
            cfg, ep = _run(strat, 30, d, "moving")
            t = np.arange(cfg.steps) * cfg.h
            ax.plot(t, np.linalg.norm(ep.err, axis=2).mean(axis=1), lw=0.9,
                    color=ACC[strat], label=strat)
        ax.set_xlabel("time (s)")
        ax.set_ylabel(r"$\|q-g\|$ (rad)")
        ax.set_title(title, fontsize=8.5)
        ax.set_ylim(0, 1.25)
        ax.legend(frameon=False, loc="upper left", fontsize=6.5, ncol=3,
                  columnspacing=0.8, handlelength=1.2)

    traces(axes[0], 0, r"(a) moving target, $d=0$")
    traces(axes[1], 12, r"(b) moving target, $d=12$")

    ax = axes[2]
    ds = [0, 2, 4, 6, 10, 15]
    for strat in ["sync", "async", "rtc"]:
        ys = []
        for d in ds:
            cfg, ep = _run(strat, 30, d, "impulse")
            ys.append(sc.metrics(cfg, ep)["peak_after_kick"])
        ax.plot(ds, ys, "-o", ms=3, lw=1.0, color=ACC[strat], label=strat)
    ax.set_xlabel(r"inference delay $d$ (steps)")
    ax.set_ylabel("peak error after impact (rad)")
    ax.set_title("(c) impulse: inner-loop rejection", fontsize=8.5)
    ax.legend(frameon=False, loc="lower right", fontsize=6.5)
    ax.set_ylim(0, 0.30)

    save(fig, "fig3_behaviour")


# ---------------------------------------------------------------------------
# Figure 4 - chunk-boundary discontinuity
# ---------------------------------------------------------------------------
def fig4(res: Dict) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.5))
    fig.subplots_adjust(wspace=0.42)

    # (a) zoom on a boundary
    ax = axes[0]
    for strat in ["async", "rtc"]:
        cfg, ep = _run(strat, 30, 6, "moving")
        t = np.arange(cfg.steps) * cfg.h
        b = ep.boundaries[2]
        lo, hi = b - 5, b + 14
        ax.plot(t[lo:hi] * 1000, ep.a[lo:hi, 0, 0], "-o", ms=2.0, lw=1.0,
                color=ACC[strat], label=strat)
        ax.axvline(t[b] * 1000, color="0.5", lw=0.6, ls=":")
    ax.set_xlabel("time (ms)")
    ax.set_ylabel(r"command $a_1$ (rad)")
    ax.set_title("(a) command at a boundary", fontsize=8.5)
    ax.legend(frameon=False, loc="upper left")

    # (b) boundary step vs delay
    ax = axes[1]
    ds = sorted({c["d"] for c in res["grid"]})
    for strat in ["sync", "async", "rtc"]:
        ys = [cell_of(res, strat, "moving", 30, d)["boundary_jump"] for d in ds]
        ax.plot(ds, ys, "-o", ms=2.5, lw=1.0, color=ACC[strat], label=strat)
    ax.axvline(15, color="0.4", lw=0.7, ls=":")
    ax.text(15.4, 2.0, r"$d=H-s$", fontsize=6.5, color="0.35")
    ax.set_xlabel(r"inference delay $d$ (steps)")
    ax.set_ylabel("boundary step (rad/s)")
    ax.set_title(r"(b) $H=30$: smoothing limit", fontsize=8.5)
    ax.legend(frameon=False, loc="upper left")

    # (c) mean jerk per cell
    ax = axes[2]
    for strat in ["async", "rtc"]:
        vals = [c["jerk_mean"] for c in res["grid"]
                if c["strategy"] == strat and c["scenario"] == "moving"
                and c["jerk_mean"] > 0]
        ax.hist(np.log10(vals), bins=16, alpha=0.55, color=ACC[strat],
                label=strat, linewidth=0)
    ax.set_xlabel(r"$\log_{10}$ mean $|\dddot a|$ (rad/s$^3$)")
    ax.set_ylabel("cells")
    ax.set_title("(c) command jerk per cell", fontsize=8.5)
    ax.legend(frameon=False)

    save(fig, "fig4_boundary")


def fig5(res: Dict) -> None:
    """Nonlinear 2-link validation: cliff, ordering and the impulse artefact."""
    fig = plt.figure(figsize=(7.4, 2.6))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.2, 1.0, 0.85], wspace=0.78)
    ax = fig.add_subplot(gs[0, 0])

    # (a) ramp RMSE map on the arm with the duty boundary
    Hs = sorted({c["H"] for c in res["arm_grid"]})
    ds = sorted({c["d"] for c in res["arm_grid"]})
    Z = np.full((len(Hs), len(ds)), np.nan)
    for c in res["arm_grid"]:
        if c["strategy"] == "async" and c["scenario"] == "moving":
            Z[Hs.index(c["H"]), ds.index(c["d"])] = c["rms"]
    im = ax.pcolormesh(ds, Hs, np.clip(Z, 0.2, 0.9), cmap=CMAP, vmin=0.2, vmax=0.9,
                       shading="nearest")
    dd = np.linspace(0, max(ds), 200)
    ax.plot(dd, 2 * dd, "k:", lw=1.0)
    ax.set_xlabel(r"inference delay $d$ (steps)")
    ax.set_ylabel(r"horizon $H$ (steps)")
    ax.set_title("(a) arm, ramp RMSE (async)", fontsize=8.5)
    ax.set_yticks(Hs)
    ax.tick_params(axis="y", labelsize=6.8)
    cb = fig.colorbar(im, ax=ax, fraction=0.045, pad=0.02)
    cb.set_label("RMSE (rad)", fontsize=6.5, labelpad=2)
    cb.ax.tick_params(labelsize=6.5)

    # (b) success against the ratio H/(2d): the cliff of the starvation boundary
    ax = fig.add_subplot(gs[0, 1])
    bins = [0.0, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 6.0, 1e9]
    centres = [0.35, 0.62, 0.87, 1.12, 1.37, 1.75, 2.45, 4.2, 8.0]
    for plant, key, style, col in [("arm", "arm_grid", "-o", ACC["async"]),
                                   ("linear", "grid", "--s", "0.45")]:
        means, ns = [], []
        for i in range(len(bins) - 1):
            cells = []
            for c in res[key]:
                if c["strategy"] != "async" or c["scenario"] != "moving" or c["d"] == 0:
                    continue
                ratio = c["H"] / (2.0 * c["d"])
                if bins[i] <= ratio < bins[i + 1]:
                    cells.append(c["success"])
            means.append(100.0 * float(np.mean(cells)) if cells else np.nan)
            ns.append(len(cells))
        ax.plot(centres, means, style, ms=3, lw=1.0, color=col, label=plant)
    ax.axvline(1.0, color="k", ls=":", lw=0.9)
    ax.set_xscale("log")
    ax.set_xlim(0.26, 9.0)
    ax.xaxis.set_major_locator(FixedLocator([0.5, 1.0, 2.0, 4.0]))
    ax.xaxis.set_major_formatter(FixedFormatter(["0.5", "1", "2", "4"]))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_xlabel(r"$H/(2d)$")
    ax.set_ylabel("ramp success (%)")
    ax.set_title(r"(b) the $H\geq 2d$ cliff", fontsize=8.5)
    ax.legend(frameon=False, loc="lower right")
    ax.set_ylim(-3, 100)

    # (c) the impulse peak: integrator versus plant
    ax = fig.add_subplot(gs[0, 2])
    rows = res["arm_imp_integrator"]
    labels, vals, cols = [], [], []
    for tag, plant, n, col in [("Euler-1", "linear", 1, "0.6"),
                               ("$n_{\\rm sub}=50$", "linear", 50, ACC["sync"]),
                               ("2-link arm", "arm", -8, ACC["async"])]:
        v = [next(c["peak_after_kick"] for c in rows
                  if c["plant"] == plant and c["n_sub"] == n and c["d"] == d)
             for d in (0, 10)]
        labels.append(tag)
        vals.append(np.mean(v))
        cols.append(col)
    ax.bar(range(3), vals, color=cols, width=0.6)
    for i, v in enumerate(vals):
        ax.text(i, v + 0.01, f"{v:.2f}", ha="center", fontsize=7)
    ax.set_xticks(range(3))
    ax.set_xticklabels(labels, fontsize=6.8, rotation=20, ha="right")
    ax.set_ylabel("peak error (rad)")
    ax.set_title("(c) impulse peak", fontsize=8.5)
    ax.axhline(0.55, color="0.4", lw=0.7, ls=":")
    ax.set_ylim(0, 0.62)

    save(fig, "fig5_arm")


def main() -> None:
    res = load()
    fig1(res)
    fig2(res)
    fig3(res)
    fig4(res)
    fig5(res)


if __name__ == "__main__":
    main()
