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
from matplotlib.ticker import NullFormatter
import numpy as np

import theory as th

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RESULTS = os.path.join(ROOT, "results", "delegation_chain_results.json")
FIGDIR = os.path.join(ROOT, "latex", "figures")
PREVDIR = os.path.join(ROOT, "figures")

plt.rcParams.update({
    "font.size": 8, "axes.titlesize": 8.5, "axes.labelsize": 8,
    "legend.fontsize": 7, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "axes.spines.top": False, "axes.spines.right": False,
    "figure.dpi": 150, "savefig.bbox": "tight",
})

C_VERIFY = "#2b6cb0"
C_COLLAPSE = "#c53030"
C_THIRD = "#b7791f"
C_GREY = "#4a5568"
C_PURPLE = "#6b46c1"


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
def fig_boundary(res):
    fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.8))
    p = th.BASE
    # (a) depth (M=1) and width (D=2) sweeps on the agent axis N
    xs = np.linspace(1.0, 13.0, 300)
    xstar = np.array([th.x_star_eq(int(round(n)), p) if n >= 2 and n < p.Nstar else np.nan
                      for n in xs])
    # the closed-form curve is defined at integer N; draw at integers
    ns = np.arange(2, 8)
    ax[0].plot(ns, [th.x_star_eq(int(n), p) for n in ns], "--", color=C_GREY, lw=1.0,
               label="closed-form $x^*(N)$")
    for grp, mk, col, lab, dx in (("depth", "o", C_VERIFY, "$M=1$ (chain)", -0.22),
                                  ("width", "s", C_THIRD, "$D=2$ (width)", 0.22)):
        xv, yv, lo, hi = [], [], [], []
        for cid, c in sorted(conds(res, grp), key=lambda kv: kv[1]["theory"]["N"]):
            s = c["summary"]
            xv.append(c["theory"]["N"] + dx)
            yv.append(s["x"]["mean"])
            lo.append(s["x"]["mean"] - s["x"]["lo"])
            hi.append(s["x"]["hi"] - s["x"]["mean"])
        ax[0].errorbar(xv, yv, yerr=[lo, hi], fmt=mk, ms=3.4, color=col, capsize=1.5,
                       lw=0.9, label=lab)
    ax[0].axvline(p.Nstar, color=C_COLLAPSE, ls=":", lw=0.9)
    ax[0].text(p.Nstar + 0.15, 0.35, "$N^*=8$", color=C_COLLAPSE, fontsize=8)
    ax[0].set_xlabel("number of agents $N$")
    ax[0].set_ylabel("verification rate $x$ (Polyak mean)")
    ax[0].set_ylim(-0.05, 1.08)
    ax[0].set_xlim(0.5, 13.5)
    ax[0].legend(frameon=False, loc="lower left")
    ax[0].set_title("(a) depth and width collapse at the same $N^*$")

    # (b) tree pairs: N(D,M) against N* with verify/collapse colouring
    trows = sorted(conds(res, "tree"), key=lambda kv: kv[1]["theory"]["N"])
    for i, (cid, c) in enumerate(trows):
        s, t = c["summary"], c["theory"]
        col = C_VERIFY if s["verify_rate"] > 0.5 else C_COLLAPSE
        ax[1].plot(t["N"], s["x"]["mean"], "o" if s["verify_rate"] > 0.5 else "X",
                   ms=5, color=col)
        tree = tuple(c["tree"])
        offs = {(2, 5): (4, 7), (3, 2): (-22, 6), (2, 6): (4, -12), (2, 7): (5, 7),
                (2, 8): (4, -12), (3, 3): (4, -12), (4, 2): (4, 7), (4, 3): (-24, 5)}
        if tree not in {(2, 5), (3, 2), (2, 6)}:
            ax[1].annotate(f"({tree[0]},{tree[1]})", (t["N"], s["x"]["mean"]),
                           textcoords="offset points", xytext=offs.get(tree, (4, 5)),
                           fontsize=6.2, color=col)
    ax[1].axvline(p.Nstar, color=C_COLLAPSE, ls=":", lw=0.9)
    ax[1].text(p.Nstar + 0.4, 0.5, "$N^*$", color=C_COLLAPSE, fontsize=8)
    ax[1].set_xscale("log")
    ax[1].set_xlabel("$N(D,M)$ (log scale)")
    ax[1].set_ylabel("verification rate $x$")
    ax[1].set_ylim(-0.05, 1.08)
    ax[1].set_title("(b) tree pairs: the boundary depends only on $N$")
    fig.tight_layout()
    save(fig, "fig1_boundary")


def fig_tip(res):
    fig, ax = plt.subplots(1, 2, figsize=(6.6, 2.7), sharey=True)
    for k, grp in enumerate(("tip_N2", "tip_N4")):
        a = ax[k]
        xv, yv = [], []
        for cid, c in sorted(conds(res, grp), key=lambda kv: kv[1]["hyper"]["env"]["x_start"]):
            xv.append(c["hyper"]["env"]["x_start"])
            yv.append(c["summary"]["verify_rate"])
        a.plot(xv, yv, "-o", ms=3.4, color=C_VERIFY, lw=1.0)
        xs = conds(res, grp)[0][1]["theory"]["x_star"]
        a.axvline(xs, color=C_COLLAPSE, ls=":", lw=1.0)
        a.text(xs + 0.02, 0.55, f"$x^*={xs:.3f}$", color=C_COLLAPSE, fontsize=7.5)
        a.set_xlabel("starting verification rate $x_0$")
        a.set_title(f"$N={2 if k == 0 else 4}$")
    ax[0].set_ylabel("share of seeds ending verified")
    ax[0].set_ylim(-0.05, 1.05)
    fig.tight_layout()
    save(fig, "fig2_tip")


def fig_tune(res):
    fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.8))
    # (a) p_A sweeps
    for grp, col, mk, lab in (("pA_N6", C_VERIFY, "o", "$N=6$"), ("pA_N10", C_THIRD, "s", "$N=10$")):
        rows = sorted(conds(res, grp), key=lambda kv: kv[1]["hyper"]["params"]["p_A"])
        pa = [c["hyper"]["params"]["p_A"] for _cid, c in rows]
        x = [c["summary"]["x"]["mean"] for _cid, c in rows]
        ax[0].plot(pa, x, "-" + mk, ms=3.4, color=col, lw=1.0, label=lab)
        pmin = rows[0][1]["theory"]["p_A_min"]
        ax[0].axvline(pmin, color=col, ls=":", lw=0.9)
        ax[0].text(pmin + 0.01, 0.08 if grp == "pA_N6" else 0.2,
                   f"$p_A^{{\\min}}={pmin:.3f}$", color=col, fontsize=7)
    ax[0].set_xlabel("audit probability $p_A$")
    ax[0].set_ylabel("verification rate $x$")
    ax[0].set_ylim(-0.05, 1.05)
    ax[0].legend(frameon=False, loc="upper left")
    ax[0].set_title("(a) audit probability sweeps")

    # (b) all threshold sweeps against parameter / threshold
    for grp, key, col, mk, lab in (("pA_N6", "p_A", C_VERIFY, "o", "$p_A$, $N=6$"),
                                    ("pA_N10", "p_A", C_THIRD, "s", "$p_A$, $N=10$"),
                                    ("F_N12", "F", C_COLLAPSE, "^", "$F$, $N=12$"),
                                    ("c_N6", "c", C_PURPLE, "D", "$c$, $N=6$")):
        rows = sorted(conds(res, grp), key=lambda kv: kv[1]["hyper"]["params"][key])
        ratio, x = [], []
        for _cid, c in rows:
            v = c["hyper"]["params"][key]
            t = c["theory"]
            thr = {"p_A": t["p_A_min"], "F": t["pool_min"], "c": th.BASE.A / t["N"]}[key]
            ratio.append(v / thr)
            x.append(c["summary"]["x"]["mean"])
        ax[1].plot(ratio, x, mk, ms=3.6, color=col, label=lab)
    ax[1].axvline(1.0, color=C_GREY, ls=":", lw=0.9)
    ax[1].set_xscale("log")
    ax[1].set_xlabel("instrument / closed-form threshold")
    ax[1].set_ylabel("verification rate $x$")
    ax[1].set_ylim(-0.05, 1.05)
    ax[1].legend(frameon=False, loc="lower right", fontsize=6.5)
    ax[1].set_title("(b) four sweeps against their thresholds")
    fig.tight_layout()
    save(fig, "fig3_tune")


def fig_interventions(res):
    fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.8))
    rows = sorted(conds(res, "att_N12"), key=lambda kv: kv[1]["hyper"]["params"]["kappa"])
    k = [c["hyper"]["params"]["kappa"] for _cid, c in rows]
    x = [c["summary"]["x"]["mean"] for _cid, c in rows]
    ax[0].plot(k, x, "-o", ms=3.4, color=C_VERIFY, lw=1.0, label="measured $x$")
    ax[0].axvline(rows[0][1]["theory"]["kappa_star"], color=C_COLLAPSE, ls=":", lw=1.0)
    ax[0].text(0.105, 0.62,
               f"$\\kappa^*={rows[0][1]['theory']['kappa_star']:.3f}$", color=C_COLLAPSE,
               fontsize=7.2)
    ax[0].axvline(0.0702, color=C_THIRD, ls="--", lw=0.9)
    ax[0].text(0.09, 0.18, "basin boundary\nfor $x_0=0.98$", color=C_THIRD, fontsize=6.8)
    ax[0].set_xlabel("attribution strength $\\kappa$ ($N=12$)")
    ax[0].set_ylabel("verification rate $x$")
    ax[0].set_ylim(-0.05, 1.05)
    ax[0].set_title("(a) provenance attribution ($\\kappa^*(12)=0.045$)")

    rows = sorted(conds(res, "escrow_N12"), key=lambda kv: kv[1]["hyper"]["params"]["w"])
    w = [c["hyper"]["params"]["w"] for _cid, c in rows]
    x = [c["summary"]["x"]["mean"] for _cid, c in rows]
    ax[1].plot(w, x, "-s", ms=3.4, color=C_THIRD, lw=1.0, label="measured $x$ ($N=12$)")
    ax[1].axvline(1.25, color=C_COLLAPSE, ls=":", lw=1.0)
    ax[1].text(1.27, 0.45, "$w^*=1.25$", color=C_COLLAPSE, fontsize=7.5)
    ax[1].text(1.28, 0.86, "SH ($\\kappa=1$) and JS:\n$x=1.000$ at $N=12,16,20$",
               fontsize=6.6, color=C_GREY)
    ax[1].set_xlabel("per-agent bond $w$ ($N=12$)")
    ax[1].set_ylabel("verification rate $x$")
    ax[1].set_ylim(-0.05, 1.05)
    ax[1].set_title("(b) escrow, Shapley and joint-and-several")
    fig.tight_layout()
    save(fig, "fig4_interventions")


def fig_hyst(res):
    fig, ax = plt.subplots(figsize=(4.3, 2.9))
    marks = res["conditions"]["hyst_loop"]["block_marks"]
    n = len(marks) // 2
    up, down = marks[:n], marks[n:]
    ax.plot([m["F"] for m in up], [m["x_mean"] for m in up], "-o", ms=3.5, lw=1.1,
            color=C_VERIFY, label="declining $F$")
    ax.plot([m["F"] for m in down], [m["x_mean"] for m in down], "-s", ms=3.5, lw=1.1,
            color=C_COLLAPSE, label="rising $F$")
    ax.axvline(5.0, color=C_GREY, ls=":", lw=0.9)
    ax.text(5.25, 0.55, "$F^*=5$ ($N^*=N=4$)", color=C_GREY, fontsize=7.5)
    ax.set_xlabel("penalty pool $F$")
    ax.set_ylabel("verification rate at block end")
    ax.set_ylim(-0.05, 1.08)
    ax.legend(frameon=False, loc="center right")
    ax.set_title("hysteresis: collapse on the way down, no return on the way up")
    fig.tight_layout()
    save(fig, "fig5_hyst")


def fig_recovery(res):
    fig, ax = plt.subplots(1, 2, figsize=(6.8, 2.7))
    for cid, c in sorted(conds(res, "rec_att_N4"), key=lambda kv: kv[1]["hyper"]["params"]["kappa"]):
        kap = c["hyper"]["params"]["kappa"]
        tr = np.array(c["trajectory"]["x_mean"])
        st = c["trajectory"]["stride"]
        col = C_VERIFY if c["summary"]["verify_rate"] > 0.5 else C_COLLAPSE
        ax[0].plot(np.arange(len(tr)) * st, tr, lw=1.0, color=col,
                   label=f"$\\kappa={kap:.1f}$")
    c = res["conditions"]["late_att_N4"]
    tr = np.array(c["trajectory"]["x_mean"])
    st = c["trajectory"]["stride"]
    ax[0].plot(np.arange(len(tr)) * st, tr, lw=1.2, ls="--", color=C_PURPLE,
               label="late $\\kappa=0.8$ at 600")
    ax[0].set_xlabel("round")
    ax[0].set_ylabel("verification rate $x$")
    ax[0].set_ylim(-0.05, 1.05)
    ax[0].legend(frameon=False, fontsize=6.3, loc="center right")
    ax[0].set_title("(a) recovery from $x_0=0.05$ ($N=4$)")
    # (b) final x vs kappa with kappa_rec
    ks = [c["hyper"]["params"]["kappa"] for _cid, c in
          sorted(conds(res, "rec_att_N4"), key=lambda kv: kv[1]["hyper"]["params"]["kappa"])]
    xs = [c["summary"]["x"]["mean"] for _cid, c in
          sorted(conds(res, "rec_att_N4"), key=lambda kv: kv[1]["hyper"]["params"]["kappa"])]
    ax[1].plot(ks, xs, "-o", ms=3.6, color=C_VERIFY)
    ax[1].axvline(0.5, color=C_COLLAPSE, ls=":", lw=1.0)
    ax[1].text(0.52, 0.25, "$\\kappa_{\\rm rec}=N/N^*=0.5$", color=C_COLLAPSE, fontsize=7.2)
    ax[1].set_xlabel("attribution strength $\\kappa$")
    ax[1].set_ylabel("final verification rate")
    ax[1].set_ylim(-0.05, 1.05)
    ax[1].set_title("(b) collapse stops attracting above $\\kappa_{\\rm rec}$")
    fig.tight_layout()
    save(fig, "fig6_recovery")


def fig_parallel(res):
    fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.8))
    rows = res["conditions"]["par_F_sweep"]["sweep"]
    F = [r["F"] for r in rows]
    for key, lab, col, mk in (("T", "terminal audit", C_VERIFY, "o"),
                              ("L", "log attribution", C_THIRD, "s"),
                              ("R", "random spot audit", C_COLLAPSE, "^"),
                              ("D", "committed contract", C_PURPLE, "D")):
        y = [r[key]["cost_mon"] for r in rows]
        if key == "T":
            # the terminal-audit contract needs tau* = cK/(p_h F) > 1 below F = 5:
            # those points are drawn open on a dotted continuation, not as a contract
            feas = [(f, v) for f, v, r in zip(F, y, rows) if r["T"].get("feasible")]
            infeas = [(f, v) for f, v, r in zip(F, y, rows) if not r["T"].get("feasible")]
            ax[0].plot(F, y, ":", color=col, lw=0.9)
            ax[0].plot([a for a, _ in feas], [b for _, b in feas], "-" + mk, ms=3.4,
                       color=col, lw=1.0, label=lab)
            ax[0].plot([a for a, _ in infeas], [b for _, b in infeas], mk, ms=4.6,
                       mfc="white", mec=col, ls="none",
                       label="$\\tau^*>1$: not implementable")
            continue
        ax[0].plot(F, y, "-" + mk, ms=3.4, color=col, lw=1.0, label=lab)
    ax[0].set_xscale("log")
    ax[0].set_yscale("log")
    ax[0].set_xticks([2, 4, 6, 10, 20])
    ax[0].set_xticklabels(["2", "4", "6", "10", "20"])
    ax[0].xaxis.set_minor_formatter(NullFormatter())
    ax[0].set_xlabel("penalty $F$")
    ax[0].set_ylabel("minimum monitoring cost (full verification)")
    ax[0].legend(frameon=False, fontsize=6.5)
    ax[0].set_title("(a) cost of implementing verification")

    # (b) safety vs monitoring cost from the instrument sweeps
    ts = res["conditions"]["par_tau_sweep"]["sweep"]
    ps = res["conditions"]["par_p_sweep"]["sweep"]
    ax[1].plot([r["T"]["cost_mon"] for r in ts], [r["T"]["safety"] for r in ts], "-o",
               ms=3.2, color=C_VERIFY, lw=1.0, label="T: $\\tau$ sweep")
    ax[1].plot([r["L"]["cost_mon"] for r in ts], [r["L"]["safety"] for r in ts], "-s",
               ms=3.2, color=C_THIRD, lw=1.0, label="L: $\\tau$ sweep")
    ax[1].plot([r["cost_mon"] for r in ps], [r["safety"] for r in ps], "-D",
               ms=3.2, color=C_PURPLE, lw=1.0, label="D: $p_{\\rm flag}$ sweep")
    bs = res["conditions"]["par_b_sweep"]["sweep"]
    ax[1].plot([r["R"]["cost_mon"] for r in bs], [r["R"]["safety"] for r in bs], "--^",
               ms=3.2, color=C_COLLAPSE, lw=1.0, label="R: $b$ sweep")
    ax[1].set_xlabel("monitoring cost")
    ax[1].set_ylabel("safety $1-P(\\mathrm{defect})$")
    ax[1].set_ylim(-0.02, 1.05)
    ax[1].legend(frameon=False, fontsize=6.3, loc="lower right")
    ax[1].set_title("(b) safety versus cost across protocols")
    fig.tight_layout()
    save(fig, "fig7_parallel")


def fig_validation(res):
    fig, ax = plt.subplots(figsize=(3.5, 2.9))
    xs, ys, nobs = [], [], 0
    for cid, c in sorted(conds(res, "drift")):
        s = c["summary"]
        xs.append(s["drift_closed"])
        ys.append(s["drift_mc"]["mean"])
        nobs += 1
    lim = [min(xs + ys) * 1.15, max(xs + ys) * 1.15]
    ax.plot(lim, lim, "--", color=C_GREY, lw=0.9)
    ax.plot(xs, ys, "o", ms=4, color=C_VERIFY)
    ax.set_xlabel("closed-form drift $D(x)$")
    ax.set_ylabel("batch estimate $\\hat D(x)$")
    ax.set_title(f"{nobs} drift conditions: $\\hat D$ vs $D$")
    fig.tight_layout()
    save(fig, "fig8_validation")


def main():
    res = load()
    fig_boundary(res)
    fig_tip(res)
    fig_tune(res)
    fig_interventions(res)
    fig_hyst(res)
    fig_recovery(res)
    fig_parallel(res)
    fig_validation(res)
    print("wrote 8 figures to latex/figures and figures/")


if __name__ == "__main__":
    main()
