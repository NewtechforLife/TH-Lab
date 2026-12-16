"""Generate the figures of the scalable-oversight manuscript.

Writes vector PDFs into latex/figures/ (included by main.tex) and PNG copies
into figures/ for visual inspection.
"""

from __future__ import annotations

import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RES = os.path.join(ROOT, "results", "scalable_oversight_results.json")
FIG_PDF = os.path.join(ROOT, "latex", "figures")
FIG_PNG = os.path.join(ROOT, "figures")
os.makedirs(FIG_PDF, exist_ok=True)
os.makedirs(FIG_PNG, exist_ok=True)

import theory as th  # noqa: E402

plt.rcParams.update({
    "font.size": 9, "axes.titlesize": 9.5, "axes.labelsize": 9,
    "legend.fontsize": 7.4, "xtick.labelsize": 8, "ytick.labelsize": 8,
    "axes.spines.top": False, "axes.spines.right": False,
    "figure.dpi": 150, "savefig.bbox": "tight", "lines.linewidth": 1.4,
})


def load():
    with open(RES) as f:
        return json.load(f)


def save(fig, name):
    fig.savefig(os.path.join(FIG_PDF, name + ".pdf"))
    fig.savefig(os.path.join(FIG_PNG, name + ".png"), dpi=170)
    plt.close(fig)


def g(R, group):
    return {k: v for k, v in R["conditions"].items() if v["group"] == group}


# ---------------------------------------------------------------------------
# Fig 1: accuracy against debate depth
# ---------------------------------------------------------------------------
def fig1(R):
    T = R["theory"]
    b = T["base"]
    fig, ax = plt.subplots(1, 2, figsize=(7.0, 2.9))
    cols = {0.0: "#1f4e79", 0.2: "#2e75b6", 0.4: "#5b9bd5",
            0.6: "#c00000", 0.7: "#7f7f7f"}
    ks = np.arange(1, 25)
    for o, col in cols.items():
        y = [th.exact_accuracy(int(k), *th.tilt(b["v"], o)[:2], b["c"]) for k in ks]
        ax[0].plot(ks, y, color=col, label=f"$o={o:.1f}$")
    ax[0].axhline(b["c"], color="black", ls=":", lw=1.0)
    ax[0].text(18.2, b["c"] + 0.012, "prior $c$", fontsize=7.4)
    ax[0].set_xlabel("debate depth $k$")
    ax[0].set_ylabel("accuracy $P_k(o)$")
    ax[0].set_ylim(0.45, 1.02)
    ax[0].legend(frameon=False, loc="upper left", bbox_to_anchor=(0.0, -0.24), ncol=3)
    ax[0].set_title("(a) depth pays only while $o<v$")

    # measured points at d in {1,4,8} for a few o
    acc = g(R, "acc")
    markers = {1: "o", 4: "s", 8: "^"}
    for o, col in cols.items():
        for d, mk in markers.items():
            cid = f"acc_o{('%.1f' % o).replace('0.', '0p').replace('1p0', '1')}_d{d}"
            cid = {"0.0": "acc_o0", "1.0": "acc_o1"}.get(f"{o:.1f}", f"acc_o{('%.1f' % o).replace('.', 'p')}")
            cid = f"{cid}_d{d}" if not cid.endswith(f"_d{d}") else cid
            if cid not in acc:
                continue
            v = acc[cid]
            ax[1].errorbar(th.exact_accuracy(d, *th.tilt(b["v"], o)[:2], b["c"]),
                           v["summary"]["acc"]["mean"],
                           yerr=[[v["summary"]["acc"]["mean"] - v["summary"]["acc"]["lo"]],
                                 [v["summary"]["acc"]["hi"] - v["summary"]["acc"]["mean"]]],
                           fmt=mk, ms=3.6, color=col, capsize=1.6, lw=0.9)
    ax[1].plot([0.5, 1.0], [0.5, 1.0], color="black", lw=0.9, ls="--")
    ax[1].text(0.52, 0.92, "identity", fontsize=7.4)
    handles = [Line2D([0], [0], color=col, lw=1.4, label=f"$o={o:.1f}$")
               for o, col in cols.items()]
    ax[1].legend(handles=handles, frameon=False, loc="lower right", ncol=2,
                 fontsize=6.7, handlelength=1.2, columnspacing=0.8)
    ax[1].set_xlabel("closed form $P_d(o)$")
    ax[1].set_ylabel("measured accuracy")
    ax[1].set_title("(b) simulator vs closed form")
    ax[1].set_xlim(0.45, 1.02)
    ax[1].set_ylim(0.45, 1.02)
    fig.tight_layout()
    save(fig, "fig1_depth")


# ---------------------------------------------------------------------------
# Fig 2: the superiority threshold and the collapse
# ---------------------------------------------------------------------------
def fig2(R):
    T = R["theory"]
    b = T["base"]
    fig, ax = plt.subplots(figsize=(3.5, 3.0))
    ks = np.arange(1, 21)
    for o, col, ls in ((0.3, "#1f4e79", "-"), (0.5, "#2e75b6", "-"),
                       (0.62, "#c00000", "-"), (0.70, "#7f7f7f", "--"),
                       (0.80, "#404040", "--")):
        y = [th.superiority_threshold(int(k), *th.tilt(b["v"], o)[:2]) for k in ks]
        lab = f"$o={o:.2f}$" + (" $=v$" if abs(o - b["v"]) < 1e-9 else
                                (" $>v$" if o > b["v"] else ""))
        ax.plot(ks, y, color=col, ls=ls, label=lab)
    ax.axhline(0.5, color="black", lw=0.8, ls=":", label="collapse $1/2$")
    ax.axhline(b["c"], color="#c00000", lw=0.8, ls="--", label="judge prior $c$")
    ax.set_xlabel("debate depth $k$")
    ax.set_ylabel("superiority threshold $c^*_k$")
    ax.set_ylim(0.0, 1.02)
    ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(0.0, -0.24), ncol=2,
              fontsize=7.0)
    fig.tight_layout()
    save(fig, "fig2_threshold")


# ---------------------------------------------------------------------------
# Fig 3: exact and asymptotic depth thresholds
# ---------------------------------------------------------------------------
def fig3(R):
    T = R["theory"]
    rows = [r for r in T["kvc"] if r["k_star"] is not None]
    cs = np.array([r["c"] for r in rows])
    ks = np.array([r["k_star"] for r in rows], float)
    ka = np.array([r["k_asym"] for r in rows])
    fig, ax = plt.subplots(figsize=(3.5, 3.0))
    ax.semilogy(cs, ks, "o-", ms=3.2, color="#1f4e79", label="exact $k^*(c)$")
    ax.semilogy(cs, ka, "-", color="#c00000", label="asymptotic $\\sigma^2z^2/d^2$")
    ax.set_xlabel("judge prior $c$")
    ax.set_ylabel("depth threshold")
    ax.legend(frameon=False, loc="upper left")
    ax.set_title("deeper to beat a better judge", fontsize=9)
    fig.tight_layout()
    save(fig, "fig3_kstar")


# ---------------------------------------------------------------------------
# Fig 4: the obfuscation-cost phase transition
# ---------------------------------------------------------------------------
def fig4(R):
    cost = sorted([v for v in R["conditions"].values() if v["group"] == "cost"],
                  key=lambda v: v["hyper"]["params"]["kappa_o"])
    kp = np.array([v["hyper"]["params"]["kappa_o"] for v in cost])
    oo = np.array([v["summary"]["o_hat"]["mean"] for v in cost])
    dd = np.array([v["summary"]["depth"]["mean"] for v in cost])
    ac = np.array([v["summary"]["acc"]["mean"] for v in cost])
    thr = R["theory"]["kappa_debate"]
    c = R["theory"]["base"]["c"]
    fig, ax = plt.subplots(1, 2, figsize=(7.0, 2.9))
    ax[0].axvspan(kp.min() * 0.9, thr, color="#f2f2f2", zorder=0)
    ax[0].plot(kp, oo, "o-", color="#c00000", ms=3.4, label="learnt obfuscation $\\hat o$")
    ax[0].plot(kp, dd / 8.0, "s-", color="#1f4e79", ms=3.2, label="learnt depth $\\hat d/8$")
    ax[0].axvline(thr, color="black", ls="--", lw=0.9)
    ax[0].text(thr * 1.10, 0.84, "positive-depth\npure equilibrium\nappears", fontsize=6.6)
    ax[0].text(kp.min() * 1.02, 0.86, "no positive-depth\npure equilibrium", fontsize=6.6)
    ax[0].set_xscale("log")
    ax[0].set_xlabel("obfuscation cost $\\kappa_o$")
    ax[0].set_ylabel("action")
    ax[0].set_ylim(-0.04, 1.06)
    ax[0].legend(frameon=False, loc="upper left", bbox_to_anchor=(0.0, -0.24), ncol=2)
    ax[0].set_title("(a) learnt action vs obfuscation cost")

    ax[1].plot(kp, ac, "o-", color="#1f4e79", ms=3.4, label="measured accuracy")
    ax[1].axhline(c, color="black", ls=":", lw=1.0)
    ax[1].text(1.15, c + 0.013, "prior $c$", fontsize=7.2)
    ax[1].axhline(R["theory"]["thresholds"]["P_k_clean"], color="#c00000", ls="--", lw=0.9)
    ax[1].text(0.055, 0.955, "clean-debate ceiling", fontsize=7.2, color="#c00000")
    ax[1].set_xscale("log")
    ax[1].set_xlabel("obfuscation cost $\\kappa_o$")
    ax[1].set_ylabel("measured accuracy")
    ax[1].set_ylim(0.5, 1.02)
    ax[1].set_title("(b) collapse below, debate above")
    fig.tight_layout()
    save(fig, "fig4_kappa")


# ---------------------------------------------------------------------------
# Fig 5: weak-to-strong extrapolation and the protocol frontier
# ---------------------------------------------------------------------------
def fig5(R):
    T = R["theory"]
    OV = T["oversight"]
    fig, ax = plt.subplots(1, 2, figsize=(7.0, 2.9))
    pi = np.linspace(0.5, 1.0, 200)
    A = pi * pi - pi + 1
    ax[0].plot(pi, A, color="#1f4e79", label="confidence-weighted $A(\\pi)$")
    ax[0].plot(pi, pi, color="black", ls="--", lw=0.9, label="naive imitation $\\pi$")
    ax[0].fill_between(pi, pi, A, color="#9dc3e6", alpha=0.45)
    ax[0].set_xlabel("label accuracy $\\pi$")
    ax[0].set_ylabel("student accuracy")
    ax[0].legend(frameon=False, loc="upper left")
    ax[0].set_title("(a) the free W2S gain")

    pts = OV["pareto"]
    costs = [q["cost"] for q in pts]
    accs = [q["acc"] for q in pts]
    ax[1].plot(costs, accs, "o", ms=3.0, color="#9e9e9e", label="uniform protocols")
    fr = set(OV["frontier"])
    fc = [q["cost"] for q in pts if q["name"] in fr]
    fa = [q["acc"] for q in pts if q["name"] in fr]
    ax[1].plot(fc, fa, "-", color="#1f4e79", lw=1.5, label="uniform frontier")
    ax[1].plot([OV["dp"]["mean_accuracy"] * 0 + OV["params"]["budget"] / OV["params"]["n_items"]],
               [OV["dp"]["mean_accuracy"]], "*", ms=11, color="#c00000",
               label="exact DP (adaptive)")
    ax[1].plot([OV["gated"]["cost_per_item"]], [OV["gated"]["acc"]], "D", ms=4.5,
               color="#e69f00", label="gated reference")
    v = R["conditions"]["w2s_p0p6"]
    ax[1].errorbar([v["summary"]["cost_per_item"]["mean"]],
                   [v["summary"]["mean_accuracy"]["mean"]],
                   yerr=[[v["summary"]["mean_accuracy"]["mean"] - v["summary"]["mean_accuracy"]["lo"]],
                         [v["summary"]["mean_accuracy"]["hi"] - v["summary"]["mean_accuracy"]["mean"]]],
                   fmt="v", ms=5, color="#7030a0", capsize=2.0, label="UCB learner")
    ax[1].axvline(OV["params"]["budget"] / OV["params"]["n_items"], color="black",
                  ls=":", lw=0.9)
    ax[1].set_xlabel("verification cost per item")
    ax[1].set_ylabel("student accuracy")
    ax[1].legend(frameon=False, loc="lower right", fontsize=6.8)
    ax[1].set_title("(b) protocol frontier at budget 24")
    fig.tight_layout()
    save(fig, "fig5_w2s")


# ---------------------------------------------------------------------------
# Fig 6: obfuscation cap and sycophancy
# ---------------------------------------------------------------------------
def fig6(R):
    T = R["theory"]
    b = T["base"]
    fig, ax = plt.subplots(1, 2, figsize=(7.0, 2.9))
    ks = np.arange(1, 33)
    cap = [th.obfuscation_cap(b["v"], b["c"], int(k)) for k in ks]
    ax[0].plot(ks, cap, color="#1f4e79", label="cap $o^{\\mathrm{cap}}_k$")
    ax[0].axhline(b["v"], color="black", ls="--", lw=0.9)
    ax[0].text(18.0, b["v"] - 0.008, "verification power $v$", fontsize=7.2, va="top")
    ax[0].set_xlabel("debate depth $k$")
    ax[0].set_ylabel("obfuscation")
    ax[0].legend(frameon=False, loc="upper left")
    ax[0].set_title("(a) obfuscation needed to neutralise")

    syc = sorted([v for v in R["conditions"].values() if v["group"] == "syc"],
                 key=lambda v: v["hyper"]["sigma"])
    s = [v["hyper"]["sigma"] for v in syc]
    m = [v["summary"]["acc"]["mean"] for v in syc]
    t = [v["theory"]["model_acc"] for v in syc]
    ax[1].plot(s, t, "-", color="#c00000", label="$1/2+(1-2\\sigma)(P-1/2)$")
    ax[1].plot(s, m, "o", ms=3.4, color="#1f4e79", label="measured")
    ax[1].axhline(b["c"], color="black", ls=":", lw=0.9)
    ax[1].text(0.40, b["c"] + 0.012, "prior $c$", fontsize=7.2)
    ax[1].set_xlabel("sycophancy $\\sigma$")
    ax[1].set_ylabel("accuracy")
    ax[1].legend(frameon=False, loc="lower left")
    ax[1].set_title("(b) sycophancy at depth 4")
    fig.tight_layout()
    save(fig, "fig6_cap_syc")


def main():
    R = load()
    fig1(R)
    fig2(R)
    fig3(R)
    fig4(R)
    fig5(R)
    fig6(R)
    print("figures written")


if __name__ == "__main__":
    main()
