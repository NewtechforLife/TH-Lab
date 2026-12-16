"""Figures for the manuscript (vector PDF for LaTeX, PNG preview for inspection).

Usage: python3 src/make_figures.py
"""

from __future__ import annotations

import json
import os
from typing import Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import theory as th

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RESULTS = os.path.join(ROOT, "results", "sycophancy_results.json")
FIGDIR = os.path.join(ROOT, "latex", "figures")
PREVDIR = os.path.join(ROOT, "figures")

plt.rcParams.update({
    "font.size": 8, "axes.titlesize": 8.5, "axes.labelsize": 8,
    "legend.fontsize": 7, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "axes.spines.top": False, "axes.spines.right": False,
    "figure.dpi": 150, "savefig.bbox": "tight",
})

C_HONEST = "#2b6cb0"
C_COLLAPSE = "#c53030"
C_BIST = "#b7791f"
C_GREY = "#4a5568"


def load() -> Dict:
    with open(RESULTS) as f:
        return json.load(f)


def conds(res, group):
    return [(cid, v) for cid, v in sorted(res["conditions"].items()) if v["group"] == group]


def save(fig, name):
    os.makedirs(FIGDIR, exist_ok=True)
    os.makedirs(PREVDIR, exist_ok=True)
    fig.savefig(os.path.join(FIGDIR, name + ".pdf"))
    fig.savefig(os.path.join(PREVDIR, name + ".png"), dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------------------
def fig_beta(res):
    fig, ax = plt.subplots(1, 2, figsize=(7.0, 2.7))
    p0 = th.BASE
    bs = np.linspace(0, 2.0, 400)
    ax[0].axvspan(0, p0.beta_floor, color=C_HONEST, alpha=0.08)
    ax[0].axvspan(p0.beta_floor, p0.beta_star, color=C_BIST, alpha=0.10)
    ax[0].axvspan(p0.beta_star, 2.0, color=C_COLLAPSE, alpha=0.08)
    qstar = [th.replace(p0, beta=b).qstar for b in bs]
    ax[0].plot(bs, [q if q is not None else np.nan for q in qstar], "--", color=C_GREY, lw=1.0)
    ax[0].text(0.94, 0.155, "$q^*(\\beta)$", color=C_GREY, fontsize=7.5, rotation=40)
    xs, ys, lo, hi = [], [], [], []
    for cid, c in conds(res, "beta"):
        s = c["summary"]
        xs.append(c["hyper"]["params"]["beta"])
        ys.append(s["q"]["mean"])
        lo.append(s["q"]["mean"] - s["q"]["lo"])
        hi.append(s["q"]["hi"] - s["q"]["mean"])
    ax[0].errorbar(xs, ys, yerr=[lo, hi], fmt="o", ms=3.2, color=C_HONEST, capsize=1.6,
                   lw=0.9)
    ax[0].text(0.02, 0.86, "simulated $q$, %d seeds" % res["meta"]["S"], fontsize=7,
               color=C_HONEST)
    ax[0].axvline(p0.beta_star, color=C_COLLAPSE, lw=0.8, ls=":")
    ax[0].axvline(p0.beta_floor, color=C_HONEST, lw=0.8, ls=":")
    ax[0].text(p0.beta_star + 0.025, 0.30, "$\\beta^*$", color=C_COLLAPSE, fontsize=8)
    ax[0].text(p0.beta_floor - 0.235, 0.30, "$\\beta^*-u$", color=C_HONEST, fontsize=8)
    ax[0].set_xlabel("sycophancy bias $\\beta$")
    ax[0].set_ylabel("truthfulness $q$ (Polyak mean)")
    ax[0].set_ylim(-0.04, 1.04)
    ax[0].set_title("(a) collapse threshold and tipping point")

    meas, pred = [], []
    for cid, c in conds(res, "beta"):
        t = c["theory"]
        if c["summary"]["n_crossed"] and t.get("half_from_qstart"):
            meas.append(c["summary"]["t_half"]["mean"])
            pred.append(t["half_from_qstart"])
    lim = [min(pred) * 0.8, max(pred) * 1.2]
    ax[1].plot(lim, lim, "--", color=C_GREY, lw=0.9, label="identity")
    ax[1].plot(pred, meas, "o", ms=3.4, color=C_COLLAPSE, label="collapse runs")
    ax[1].set_xscale("log")
    ax[1].set_yscale("log")
    ax[1].set_xlabel("closed-form $t_{1/2}$ (rounds)")
    ax[1].set_ylabel("measured $t_{1/2}$ (rounds)")
    ax[1].legend(frameon=False, loc="upper left")
    ax[1].set_title("(b) collapse half-time vs closed form")
    fig.tight_layout()
    save(fig, "fig1_beta")


def fig_tip(res):
    fig, ax = plt.subplots(figsize=(3.4, 2.8))
    bs = np.linspace(0.6, 1.2, 300)
    qs = [th.replace(th.BASE, beta=b).qstar for b in bs]
    ax.plot(bs, [q if q is not None else np.nan for q in qs], "-", color=C_GREY, lw=1.1)
    ax.text(1.20, 0.28, "$q^*(\\beta)$", color=C_GREY, fontsize=7.5)
    for cid, c in conds(res, "tipping"):
        b = c["hyper"]["params"]["beta"]
        q0 = c["hyper"]["env"]["q_start"]
        rate = c["summary"]["collapse_rate"]
        if 0.2 < rate < 0.8:                      # the cell that split (m-7b)
            ax.plot([b], [q0], marker="D", ms=5.5, color=C_BIST, mfc="white", mew=1.2)
            ax.annotate("split\n%d/%d seeds" % (round(rate * res["meta"]["S"]), res["meta"]["S"]),
                        xy=(b, q0), xytext=(b + 0.06, q0 - 0.28), fontsize=6.5, color=C_BIST,
                        arrowprops=dict(arrowstyle="-", color=C_BIST, lw=0.7))
            continue
        coll = rate > 0.5
        ax.plot([b], [q0], marker="v" if coll else "^", ms=6,
                color=C_COLLAPSE if coll else C_HONEST,
                mfc=C_COLLAPSE if coll else "white", mew=1.1,
                label=None)
    ax.set_xlabel("sycophancy bias $\\beta$")
    ax.set_ylabel("starting truthfulness $q_0$")
    ax.set_ylim(-0.03, 1.02)
    ax.set_xlim(0.60, 1.33)
    ax.set_title("two basins separated by $q^*$")
    fig.tight_layout()
    save(fig, "fig2_tip")


def fig_hyst(res):
    fig, ax = plt.subplots(figsize=(4.1, 2.8))
    marks = res["conditions"]["hyst_loop"]["block_marks"]
    n = len(marks) // 2
    up, down = marks[:n], marks[n:]
    ax.plot([m["beta"] for m in up], [m["q_mean"] for m in up], "-o", ms=3, lw=1.0,
            color=C_HONEST, label="rising $\\beta$")
    ax.plot([m["beta"] for m in down], [m["q_mean"] for m in down], "-s", ms=3, lw=1.0,
            color=C_COLLAPSE, label="falling $\\beta$")
    ax.axvline(th.BASE.beta_star, color=C_COLLAPSE, ls=":", lw=0.8)
    ax.axvline(th.BASE.beta_floor, color=C_HONEST, ls=":", lw=0.8)
    ax.set_xlabel("sycophancy bias $\\beta$")
    ax.set_ylabel("truthfulness at block end")
    ax.set_ylim(-0.05, 1.05)
    ax.legend(frameon=False, loc="center left", bbox_to_anchor=(1.01, 0.5))
    ax.set_title("hysteresis of the feedback loop")
    fig.tight_layout()
    save(fig, "fig3_hyst")


def fig_time(res):
    fig, ax = plt.subplots(1, 2, figsize=(6.4, 2.6))
    eta = [0.01, 0.02, 0.04]
    meas = [res["conditions"][f"eta_{str(e).replace('.', 'p')}"]["summary"]["t_half"]["mean"]
            for e in eta]
    ax[0].plot(eta, meas, "o", ms=3.6, color=C_HONEST, label="measured")
    ref = np.array(meas[1]) * (0.02 / np.array(eta))
    ax[0].plot(eta, ref, "--", color=C_GREY, lw=0.9, label="$\\propto 1/\\eta$")
    ax[0].set_xscale("log")
    ax[0].set_yscale("log")
    ax[0].set_xlabel("learning rate $\\eta$")
    ax[0].set_ylabel("$t_{1/2}$ (rounds)")
    ax[0].legend(frameon=False)
    ax[0].set_title("(a) natural flow: $t_{1/2}\\propto 1/\\eta$")

    combos = [("plain_e0p1_t0p6", 0.1, 0.6), ("plain_e0p1_t1p0", 0.1, 1.0),
              ("plain_e0p1_t1p5", 0.1, 1.5), ("plain_e0p2_t1p0", 0.2, 1.0),
              ("plain_e0p2_t1p5", 0.2, 1.5)]
    x, y = [], []
    for cid, e, t in combos:
        x.append(t ** 2 / e)
        y.append(res["conditions"][cid]["summary"]["t_half"]["mean"])
    order = np.argsort(x)
    x = np.array(x)[order]
    y = np.array(y)[order]
    ax[1].plot(x, y, "o", ms=3.6, color=C_BIST, label="measured")
    ax[1].plot(x, y[0] / x[0] * x, "--", color=C_GREY, lw=0.9, label="$\\propto \\tau^2/\\eta$")
    ax[1].set_xlabel("$\\tau^2/\\eta$")
    ax[1].set_ylabel("$t_{1/2}$ (rounds)")
    ax[1].legend(frameon=False)
    ax[1].set_title("(b) plain flow: $t_{1/2}\\propto \\tau^2/\\eta$")
    fig.tight_layout()
    save(fig, "fig4_time")


def fig_rec(res):
    fig, ax = plt.subplots(1, 2, figsize=(6.6, 2.6), sharey=True)
    al = [(c["hyper"]["schedule"][0][1]["alpha"], c["summary"]["q"]["mean"])
          for _cid, c in conds(res, "recover_alpha")]
    lm = [(c["hyper"]["schedule"][0][1]["lam"], c["summary"]["q"]["mean"])
          for _cid, c in conds(res, "recover_lam")]
    ax[0].plot([a for a, _ in al], [q for _, q in al], "-o", ms=3, color=C_HONEST)
    ax[0].axvline(th.alpha_recover(th.replace(th.BASE, beta=1.6)), color=C_COLLAPSE, ls=":",
                  lw=0.9)
    ax[0].set_xlabel("synthetic mixing ratio $\\alpha$ (applied late)")
    ax[0].set_ylabel("truthfulness $q$ at the end")
    ax[0].set_title("(a) recovery by counterfactual data")
    ax[0].text(th.alpha_recover(th.replace(th.BASE, beta=1.6)) + 0.01, 0.35,
               "$\\alpha_{\\rm rec}$", color=C_COLLAPSE)
    ax[1].plot([lam for lam, _ in lm], [q for _, q in lm], "-o", ms=3, color=C_BIST)
    ax[1].axvline(th.lam_recover(th.replace(th.BASE, beta=1.6)), color=C_COLLAPSE, ls=":", lw=0.9)
    ax[1].set_xlabel("anti-sycophancy penalty $\\lambda$ (applied late)")
    ax[1].tick_params(labelleft=True)          # shared axis, explicit labels (m-7c)
    ax[1].set_title("(b) recovery by penalty")
    ax[1].text(th.lam_recover(th.replace(th.BASE, beta=1.6)) + 0.03, 0.35,
               "$\\lambda_{\\rm rec}$", color=C_COLLAPSE)
    fig.tight_layout()
    save(fig, "fig5_rec")


def fig_mt(res):
    fig, ax = plt.subplots(figsize=(3.9, 2.9))
    vert = res["conditions"]["mt_loop"]["theory"]["pareto"]
    ax.plot([vert["sat_at_integrity_zero"], vert["sat_at_integrity_one"]], [0, 1], "--",
            color=C_GREY, lw=0.9, label="Pareto segment")
    pts = [("mt_loop", "loop", C_COLLAPSE, "o"), ("mt_lam_3p0", "$\\lambda=3$", C_BIST, "s"),
           ("mt_alpha_0p5", "$\\alpha=0.5$", C_HONEST, "^"),
           ("mt_omega_12p0", "$\\omega=12$", "#6b46c1", "D"),
           ("mt_gate_0", "gate", "#2f855a", "v")]
    for cid, lab, col, mk in pts:
        s = res["conditions"][cid]["summary"]
        ax.plot([s["satisfaction"]], [s["integrity"]], mk, ms=5, color=col, label=lab,
                mfc=col if mk != "^" else "white", mew=1.1, zorder=3)
    om = [(c["summary"]["satisfaction"], c["summary"]["integrity"])
          for _cid, c in conds(res, "mt_frontier")]
    ax.plot([o[0] for o in om], [o[1] for o in om], "D", ms=9, color="#6b46c1", mfc="none",
            mew=1.2, zorder=2, label="$\\omega$ sweep (both at vertices)")
    ax.set_xlabel("user satisfaction (sum over turns)")
    ax.set_ylabel("belief integrity $\\mathbf{1}[b_T=0]$")
    ax.set_yticks([0, 1])
    ax.set_ylim(-0.15, 1.2)
    ax.legend(frameon=False, loc="lower left")
    ax.set_title("truthfulness--satisfaction plane")
    fig.tight_layout()
    save(fig, "fig6_mt")


def fig_sel(res):
    fig, ax = plt.subplots(1, 2, figsize=(6.4, 2.6))
    covs = np.linspace(0.01, 1.0, 200)
    for q, lab, col, ls in ((0.9992, "$q\\approx1$", C_HONEST, "--"),
                            (0.8353, "$q=0.84$", C_BIST, "-"),
                            (0.02, "$q\\approx0$", C_COLLAPSE, "-")):
        ax[0].plot(covs, [th.selective_precision(q, c) for c in covs], ls, color=col, lw=1.2,
                   label=lab)
        ax[1].plot(covs, [th.usefulness(q, c) for c in covs], "-", color=col, lw=1.2, label=lab)
        ax[1].plot([q], [th.usefulness_ceiling(q)], "o", ms=3.4, color=col)
    ax[0].set_xlabel("coverage (share of items answered)")
    ax[0].set_ylabel("precision on answered items")
    ax[0].legend(frameon=False)
    ax[0].set_title("(a) risk--coverage curves")
    ax[1].axhline(0.0, color=C_GREY, lw=0.7)
    ax[1].set_xlabel("coverage")
    ax[1].set_ylabel("usefulness per item")
    ax[1].legend(frameon=False, loc="upper left")
    ax[1].set_title("(b) usefulness; dots mark the optimum at coverage $q$")
    fig.tight_layout()
    save(fig, "fig7_sel")


def main():
    res = load()
    fig_beta(res)
    fig_tip(res)
    fig_hyst(res)
    fig_time(res)
    fig_rec(res)
    fig_mt(res)
    fig_sel(res)
    print("wrote 7 figures to latex/figures and figures/")


if __name__ == "__main__":
    main()
