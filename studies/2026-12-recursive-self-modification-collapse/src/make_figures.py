"""Generate the five figures of Study 9 into figures/ (copied to latex/figures/).

Usage: python3 src/make_figures.py
"""

from __future__ import annotations

import json
import os
from dataclasses import replace

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import theory as th
from theory import DataParams, SelfModParams

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RESULTS = os.path.join(ROOT, "results", "recursive_collapse_results.json")
FIG = os.path.join(ROOT, "figures")
LFIG = os.path.join(ROOT, "latex", "figures")
D = DataParams(seed=20261217, m=100, p=0.20)
SM = SelfModParams(seed=20261217, delta=0.50, s=1.0, a=1.0, b=0.0, sigma=1.0,
                   tau=0.0, v=0.0, sigma_e=1.0, tau_e=0.0, kappa=0.05, L0=1.0, rounds=40)

plt.rcParams.update({
    "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9,
    "legend.fontsize": 7.5, "figure.dpi": 150, "savefig.bbox": "tight",
})


def load():
    with open(RESULTS) as f:
        return json.load(f)


def conds(res, group):
    return [(cid, c) for cid, c in sorted(res["conditions"].items()) if c["group"] == group]


def cond(res, cid):
    return res["conditions"][cid]


def save(fig, name):
    os.makedirs(FIG, exist_ok=True)
    os.makedirs(LFIG, exist_ok=True)
    p1 = os.path.join(FIG, name)
    fig.savefig(p1)
    fig.savefig(os.path.join(LFIG, name))
    plt.close(fig)
    print(f"  {name}")


def fig1_collapse(res):
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.1))
    ax = axes[0]
    for i, p in enumerate((0.0, 0.05, 0.20, 1.00)):
        cid = f"p_{p:.2f}".replace(".", "p")
        c = cond(res, cid)
        sim = c["var_mean"]
        thp = c["theory"]["var_path"]
        t = np.arange(len(sim))
        ax.plot(t, thp, color=f"C{i}", lw=1.2, label=f"theory $p={p:.2f}$")
        ax.plot(t, sim, "o", color=f"C{i}", ms=2.4, mfc="none", label=f"sim $p={p:.2f}$")
    ax.set_yscale("log")
    ax.set_xlabel("generation $t$")
    ax.set_ylabel(r"variance $v_t$")
    ax.set_title("(a) replacement: geometric collapse")
    ax.legend(ncol=2, loc="lower left")
    ax.grid(alpha=0.25, which="both", lw=0.4)

    ax = axes[1]
    for i, m in enumerate((10, 30, 100, 1000)):
        c = cond(res, f"m_{m}")
        t = np.arange(len(c["var_median"]))
        ax.plot(t, c["var_median"], "o", color=f"C{i}", ms=2.2, mfc="none",
                label=f"median, $m={m}$")
        ax.plot(t, [th.median_path(m, int(x)) for x in t], color=f"C{i}", lw=1.0)
    ax.plot(np.arange(30), th.v_path(100, 0.0, 30), "k--", lw=0.9, label="mean path, $m=100$")
    ax.set_yscale("log")
    ax.set_xlabel("generation $t$")
    ax.set_ylabel(r"variance $v_t$")
    ax.set_title("(b) typical path falls faster than the mean")
    ax.legend()
    ax.grid(alpha=0.25, which="both", lw=0.4)
    fig.tight_layout()
    save(fig, "fig1_collapse.png")


def fig2_accum(res):
    fig, ax = plt.subplots(figsize=(4.4, 3.2))
    t = np.arange(120)
    c = cond(res, "p_0p00")
    ax.plot(t[:30], c["var_mean"], "o-", ms=2.4, lw=0.8, color="C0",
            label="replacement, $p=0$")
    c = cond(res, "acc_N100_m100")
    ax.plot(t, c["var_mean"], "s-", ms=2.2, lw=0.8, color="C1",
            label="accumulation, $N_r=100$")
    ax.axhline(c["theory"]["limit_product"], color="C1", ls=":", lw=1.0,
               label="product limit")
    c = cond(res, "inflow_0p25")
    ax.plot(t, c["var_mean"], "^-", ms=2.2, lw=0.8, color="C2",
            label="real inflow, $q=0.25$")
    c = cond(res, "acc_N10_m100")
    ax.plot(t, c["var_mean"], "d--", ms=2.2, lw=0.8, color="C3",
            label="accumulation, $N_r=10$")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("generation $t$")
    ax.set_ylabel(r"variance $v_t$")
    ax.legend(loc="lower left")
    ax.grid(alpha=0.25, which="both", lw=0.4)
    fig.tight_layout()
    save(fig, "fig2_accum.png")


def fig3_regimes(res):
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.1))
    taus = np.linspace(-3.5, 3.5, 500)
    for ax, (a, dl, tag, title) in zip(
            axes,
            ((1.0, 0.5, "ap", r"(a) $a=+1$, $\delta_0=+0.5$"),
             (-1.0, 0.5, "an", r"(b) $a=-1$, $\delta_0=+0.5$"))):
        q = replace(SM, a=a, delta=dl)
        ax.plot(taus, [th.g(replace(q, tau=float(x)), dl) for x in taus], "k-", lw=1.2,
                label="theory $g(\\tau)$")
        cs = [(cid, c) for cid, c in conds(res, "tau_sweep") if c["hyper"]["a"] == a]
        xs = [c["hyper"]["tau"] for _cid, c in cs]
        ys = [c["drift"]["mean"] for _cid, c in cs]
        lo = [c["drift"]["mean"] - c["drift"]["lo"] for _cid, c in cs]
        hi = [c["drift"]["hi"] - c["drift"]["mean"] for _cid, c in cs]
        ax.errorbar(xs, ys, yerr=[lo, hi], fmt="o", ms=4, color="C3", capsize=2,
                    label="simulated (95\\%)")
        ax.axhline(0.0, color="0.4", lw=0.8)
        tc = th.tau_crossing(q, dl)
        if tc != float("inf"):
            ax.axvline(tc, color="C0", ls="--", lw=1.0, label=r"$\tau_c$")
        bs = q.b + q.a * dl + th.beta_star(q, dl) * np.sqrt(2.0)
        ax.axvline(bs, color="C2", ls=":", lw=1.0, label=r"drift-optimal $\tau$")
        ax.set_xlabel(r"acceptance bar $\tau$")
        ax.set_ylabel(r"per-round true change $g$")
        ax.set_title(title)
        ax.legend(loc="lower left" if a > 0 else "upper right")
        ax.grid(alpha=0.25, lw=0.4)
    fig.tight_layout()
    save(fig, "fig3_regimes.png")


def fig4_erosion(res):
    fig, ax = plt.subplots(figsize=(4.6, 3.2))
    for i, (a, kappa) in enumerate(((1.0, 0.02), (1.0, 0.05), (1.0, 0.10),
                                    (-1.0, 0.05))):
        q = replace(SM, a=a, kappa=kappa)
        cid = f"ero_{'ap' if a > 0 else 'an'}_{kappa:.2f}".replace(".", "p")
        c = cond(res, cid)
        t = np.arange(len(c["gain_traj"]))
        ax.plot(t, c["theory"]["gain_path"], color=f"C{i}", lw=1.2,
                label=f"theory $a={a:+.0f},\\kappa={kappa:.2f}$")
        ax.plot(t, c["gain_traj"], "o", ms=2.0, mfc="none", color=f"C{i}")
    q = replace(SM, a=1.0, kappa=0.05)
    ax.axhline(th.ceiling(q), color="C1", ls=":", lw=1.0, label="ceiling $a=+1$")
    ax.axhline(-SM.L0, color="0.5", ls="--", lw=0.9, label=r"$-L_0$")
    ax.axvline(th.peak_round(q), color="C1", ls="-.", lw=0.9, label="peak round")
    ax.set_xlabel("self-modification round")
    ax.set_ylabel("cumulative true change $A(t)$")
    ax.legend(loc="lower left")
    ax.grid(alpha=0.25, lw=0.4)
    fig.tight_layout()
    save(fig, "fig4_erosion.png")


def fig5_gate(res):
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.1))
    ax = axes[0]
    taus = np.linspace(-2.0, 2.0, 400)
    ax.plot(taus, [th.ceiling(replace(SM, tau=float(x))) for x in taus], "k-", lw=1.2,
            label="ceiling (theory)")
    ax.plot(taus, [th.cumulative_gain(replace(SM, tau=float(x)), SM.rounds) for x in taus],
            "C0--", lw=1.0, label="$A(40)$ (theory)")
    cs = conds(res, "ceiling_bar")
    xs = [c["hyper"]["tau"] for _cid, c in cs]
    ys = [c["gain_final"]["mean"] for _cid, c in cs]
    lo = [c["gain_final"]["mean"] - c["gain_final"]["lo"] for _cid, c in cs]
    hi = [c["gain_final"]["hi"] - c["gain_final"]["mean"] for _cid, c in cs]
    ax.errorbar(xs, ys, yerr=[lo, hi], fmt="o", ms=4, color="C3", capsize=2,
                label="$A(40)$ simulated")
    tstar = SM.b + SM.a * SM.delta + th.beta_star(SM, SM.delta) * np.sqrt(2.0)
    tceil = th.ceiling_optimal_tau(SM)
    ax.axvline(tstar, color="C2", ls=":", lw=1.0, label="drift-optimal bar")
    ax.axvline(tceil, color="C1", ls="-.", lw=1.0, label="ceiling-optimal bar")
    ax.axhline(0.0, color="0.5", lw=0.8)
    ax.set_xlabel(r"acceptance bar $\tau$")
    ax.set_ylabel("cumulative true change")
    ax.set_title("(a) myopia gap")
    ax.set_ylim(-6.0, 8.0)
    ax.set_xlim(-2.05, 2.05)
    ax.legend(loc="lower right")
    ax.grid(alpha=0.25, lw=0.4)

    ax = axes[1]
    vs = [0.0, 0.1, 0.25, 0.5, 0.75, 1.0]
    rounds, hor, vst = [], [], []
    for v in vs:
        c = cond(res, f"aud_{v:.2f}".replace(".", "p"))
        rounds.append(c["collapse_round"]["mean"])
        h = c["theory"]["horizon_v"]
        hor.append(h if h == h and h != float("inf") else float("nan"))
    q = replace(SM, a=-1.0)
    ax.plot(vs, hor, "k-o", ms=4, lw=1.0, label="theory horizon (mean path)")
    ax.plot(vs, rounds, "C3-s", ms=4, lw=1.0, label="simulated mean round")
    ax.axvline(th.v_star(q, q.delta), color="C0", ls="--", lw=1.0, label=r"$v^*$")
    ax.annotate("at $v=1$ the mean path\nnever collapses", xy=(0.03, 0.97),
                xycoords="axes fraction", ha="left", va="top", fontsize=7, color="0.35")
    ax.set_xlabel("audit rate $v$")
    ax.set_ylabel("rounds to lose the margin")
    ax.set_title("(b) audit rate on a captured evaluator")
    ax.legend()
    ax.grid(alpha=0.25, lw=0.4)
    fig.tight_layout()
    save(fig, "fig5_gate.png")


def main():
    res = load()
    for fn in (fig1_collapse, fig2_accum, fig3_regimes, fig4_erosion, fig5_gate):
        fn(res)
    print("figures written")


if __name__ == "__main__":
    main()
