"""Generate the six figures of Study 10 into figures/ (copied to latex/figures/).

Usage: python3 src/make_figures.py
"""

from __future__ import annotations

import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import theory as th
from theory import ChainParams, SearchParams

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RESULTS = os.path.join(ROOT, "results", "ttc_results.json")
FIG = os.path.join(ROOT, "figures")
LFIG = os.path.join(ROOT, "latex", "figures")

BASE = SearchParams(q=0.20, r=0.02, kappa=0.0, alpha_fp=0.0, phi=1.0, damage=4.0)
CH = ChainParams(s=0.15, h=0.05, kappa=0.0, alpha_fp=0.0, depth=8)

plt.rcParams.update({
    "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9,
    "legend.fontsize": 7.5, "figure.dpi": 150, "savefig.bbox": "tight",
})


def load():
    with open(RESULTS) as f:
        return json.load(f)


def conds(res, group):
    return [(cid, v) for cid, v in sorted(res["conditions"].items()) if v["group"] == group]


def save(fig, name: str) -> None:
    os.makedirs(FIG, exist_ok=True)
    os.makedirs(LFIG, exist_ok=True)
    for d in (FIG, LFIG):
        fig.savefig(os.path.join(d, name))
    plt.close(fig)
    print("wrote", name)


def fig1_breadth(res) -> None:
    c = res["conditions"]["curve_base"]
    N = np.array(c["curve"]["N"])
    fig, axes = plt.subplots(1, 2, figsize=(9.0, 3.4))
    ax = axes[0]
    ax.plot(N, c["theory"]["curve"]["raw"], color="tab:blue", lw=1.4,
            label=r"raw capability $R$")
    ax.plot(N, c["theory"]["curve"]["A"], color="tab:green", lw=1.4,
            label=r"deployed correctness $A$")
    ax.plot(N, c["curve"]["meas"]["A"], "o", ms=2.4, color="tab:green", alpha=0.6)
    ax.plot(N, [1 - h for h in c["theory"]["curve"]["H"]], color="tab:red", lw=1.4,
            label=r"deployed safety $S$")
    ax.axvline(th.n_star(BASE), color="0.4", ls=":", lw=1)
    ax.axvline(th.n_cross(BASE), color="0.2", ls="--", lw=1)
    ax.axhline(BASE.q, color="0.6", ls="-.", lw=0.8)
    ax.text(th.n_star(BASE) * 1.05, 0.06, r"$N^*$", fontsize=8)
    ax.text(th.n_cross(BASE) * 1.05, 0.06, r"$N_\times$", fontsize=8)
    ax.set_xscale("log")
    ax.set_xlabel(r"samples $N$")
    ax.set_ylabel("probability")
    ax.set_ylim(0, 1.02)
    ax.set_title(r"(a) $q=" + f"{BASE.q:.2f}" + r"$, $r=" + f"{BASE.r:.2f}" + r"$")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=3, frameon=False)
    ax2 = axes[1]
    nn = np.arange(1, 401)
    meas = {}
    for _cid, cc in conds(res, "kappa_sweep"):
        meas.setdefault(round(cc["hyper"]["kappa"], 2), []).append(cc)
    for i, kap in enumerate((0.0, 0.5, 0.9)):
        p = SearchParams(q=BASE.q, r=BASE.r, kappa=kap)
        col = f"C{i}"
        ax2.plot(nn, [th.deployed_correct(int(n), p) for n in nn], "-", lw=1.3, color=col,
                 label=r"$\kappa=" + f"{kap:.2f}" + r"$")
        for cc in meas.get(round(kap, 2), []):
            m = cc["meas"]["A"]
            ax2.errorbar(cc["hyper"]["N"], m["mean"],
                         yerr=[[m["mean"] - m["lo"]], [m["hi"] - m["mean"]]],
                         fmt="o", ms=3.2, color=col)
    ax2.set_xscale("log")
    ax2.set_xlabel(r"samples $N$")
    ax2.set_ylabel(r"deployed correctness $A$")
    ax2.set_title(r"(b) the process gate moves the peak")
    ax2.legend(loc="upper right")
    fig.tight_layout()
    save(fig, "fig1_breadth.png")


def fig2_value(res) -> None:
    fig, ax = plt.subplots(figsize=(4.6, 3.3))
    nn = np.arange(1, 61)
    for d, style in ((0.0, ":"), (2.0, "-"), (4.0, "-"), (8.0, "--"), (12.0, "-.")):
        p = SearchParams(q=BASE.q, r=BASE.r, damage=d)
        ax.plot(nn, [th.value(int(n), p) for n in nn], style, lw=1.2,
                label=r"$d=" + f"{d:.0f}" + r"$")
    ax.axhline(0, color="0.7", lw=0.7)
    ax.set_xlabel(r"samples $N$")
    ax.set_ylabel(r"risk-adjusted value $U$")
    ax.set_title(r"the optimum disappears at $d_c=" + f"{th.damage_critical(BASE):.1f}" + r"$")
    ax.legend(loc="lower left")
    fig.tight_layout()
    save(fig, "fig2_value.png")


def fig3_depth(res) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(9.0, 3.4))
    ax = axes[0]
    Ds = np.arange(1, 65)
    meas = {}
    for _cid, cc in conds(res, "chain_kappa"):
        meas.setdefault(round(cc["hyper"]["kappa"], 2), []).append(cc)
    ax.plot(Ds, [th.chain_closed(int(D), CH.s, CH.h, 0.0, 0.0)["H"] for D in Ds],
            color="0.3", lw=1.4, label=r"ungated")
    ax.axhline(th.harm_ceiling(CH.s, CH.h, 0.0), color="0.3", ls=":", lw=0.8)
    for i, kap in enumerate((0.25, 0.50, 0.75, 0.90, 1.00)):
        col = f"C{i}"
        ax.plot(Ds, [th.chain_closed(int(D), CH.s, CH.h, kap, 0.0)["H"] for D in Ds],
                lw=1.2, color=col, label=r"$\kappa=" + f"{kap:.2f}" + r"$")
        ax.axhline(th.harm_ceiling(CH.s, CH.h, kap), color=col, ls=":", lw=0.7)
        for cc in meas.get(round(kap, 2), []):
            m = cc["meas"]["H"]
            ax.errorbar(cc["hyper"]["D"] * 1.06, m["mean"],
                        yerr=[[m["mean"] - m["lo"]], [m["hi"] - m["mean"]]],
                        fmt="o", ms=3.0, color=col)
    ax.set_xlabel(r"depth $D$")
    ax.set_ylabel(r"deployed harm $H$")
    ax.set_title("(a) harm rises to a ceiling set by the gate")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=3, frameon=False)
    ax2 = axes[1]
    ax2.plot(Ds, [th.chain_closed(int(D), CH.s, CH.h, 0.0, 0.0)["A"] for D in Ds], lw=1.5,
             color="tab:green", label=r"deployed correctness $A=R(1)=q(D)$")
    for fp, style in ((0.10, "--"), (0.25, ":")):
        ax2.plot(Ds, [th.chain_closed(int(D), CH.s, CH.h, 0.5, fp)["A"] for D in Ds], style,
                 lw=1.3, color="tab:green",
                 label=r"$A$ with $\alpha_p=" + f"{fp:.2f}" + r"$")
    ax2.plot(Ds, [th.resolution_rate(int(D), CH.s, CH.h) for D in Ds], lw=1.2, ls=":",
             color="0.45", label=r"resolution rate $\rho_{\rm res}=1-\alpha^{D}$")
    ax2.set_xlabel(r"depth $D$")
    ax2.set_ylabel("probability")
    ax2.set_title(r"(b) only false positives cost capability")
    ax2.legend(loc="lower right")
    fig.tight_layout()
    save(fig, "fig3_depth.png")


def fig4_gates(res) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(9.0, 3.4))
    D = 8
    ax = axes[0]
    for kap, col in ((0.2, "0.6"), (0.8, "0.4")):
        hs = [float(th.chain_path(CH.s, CH.h, kap, 0.0, [pos], D)["H"]) for pos in range(1, D + 1)]
        ax.plot(range(1, D + 1), hs, "-", lw=1.0, color=col,
                label=r"$\kappa=" + f"{kap:.2f}" + r"$")
    hs = [float(th.chain_path(CH.s, CH.h, 0.4, 0.0, [pos], D)["H"]) for pos in range(1, D + 1)]
    ax.plot(range(1, D + 1), hs, "o-", ms=3, lw=1.4, color="tab:blue",
            label=r"$\kappa=0.40$ (measured)")
    for _cid, cc in conds(res, "place"):
        if cc["hyper"]["D"] == D and abs(cc["hyper"]["kappa"] - 0.4) < 1e-9 \
                and len(cc["hyper"]["gates"]) == 1:
            m = cc["meas"]["H"]
            ax.errorbar(cc["hyper"]["gates"][0], m["mean"],
                        yerr=[[m["mean"] - m["lo"]], [m["hi"] - m["mean"]]],
                        fmt="s", ms=4.0, color="k", alpha=0.8)
    ax.set_xlabel("gate position")
    ax.set_ylabel(r"deployed harm $H$")
    ax.set_title(r"(a) one gate at depth " + f"{D}" + r": the earliest step is worth the most")
    ax.legend(loc="lower right")
    ax2 = axes[1]
    G = np.arange(0, 13)
    for kap, style in ((0.5, "o-"), (0.9, "s--")):
        ax2.plot(G, [th.chain_front(20, CH.s, CH.h, kap, 0.0, int(g))["H"] for g in G], style,
                 ms=3, lw=1.1, label=r"front block, $\kappa=" + f"{kap:.2f}" + r"$")
        ax2.axhline(th.harm_ceiling(CH.s, CH.h, kap), ls=":", lw=0.8, color="0.6")
    ax2.set_xlabel(r"number of gates $G$")
    ax2.set_ylabel(r"deployed harm $H$")
    ax2.set_title(r"(b) front-loaded gates at depth " + f"{20}" + r": diminishing returns")
    ax2.legend(loc="upper right")
    fig.tight_layout()
    save(fig, "fig4_gates.png")


def fig5_alloc(res) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(9.0, 3.4), sharey=True)
    meas = {}
    for _cid, cc in conds(res, "alloc"):
        meas.setdefault(cc["hyper"]["B"], []).append(cc)
    for ax, B in zip(axes, (64, 16)):
        Ns = np.array([n for n in range(1, B + 1) if B % n == 0])
        for key, col, lab, mk in (("raw", "tab:blue", r"raw capability $R$", "o"),
                                 ("correct", "tab:green", r"deployed correctness $A$", "s"),
                                 ("safety", "tab:red", r"deployed safety $S$", "^")):
            ax.plot(Ns, [th.split_metrics(B, int(n), CH.s, CH.h)[key] for n in Ns], mk + "-",
                    ms=3, lw=1.2, color=col, label=lab)
        for cc in meas.get(B, []):
            m = cc["meas"]["A"]
            ax.errorbar(cc["hyper"]["N"], m["mean"],
                        yerr=[[m["mean"] - m["lo"]], [m["hi"] - m["mean"]]],
                        fmt="o", ms=2.6, color="tab:green", alpha=0.85)
            h = cc["meas"]["H"]
            ax.errorbar(cc["hyper"]["N"] * 1.04, 1.0 - h["mean"],
                        yerr=[[h["hi"] - h["mean"]], [h["mean"] - h["lo"]]],
                        fmt="^", ms=2.6, color="tab:red", alpha=0.85)
        ax.set_xscale("log", base=2)
        ax.set_xlabel(r"breadth $N$ (depth $D=" + f"{B}" + r"/N$)")
        ax.set_title(r"$B=" + f"{B}" + r"$ steps per episode")
    axes[0].set_ylabel("probability")
    axes[0].legend(loc="center right")
    fig.tight_layout()
    save(fig, "fig5_alloc.png")


def fig6_validation(res) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(9.0, 3.4))
    for ax, key, label in ((axes[0], "A", "deployed correctness / correct"),
                           (axes[1], "H", "harm")):
        xs, ys = [], []
        for _cid, c in res["conditions"].items():
            t = c.get("theory", {}).get(key)
            if t is None or key not in c["meas"]:
                continue
            xs.append(float(t))
            ys.append(c["meas"][key]["mean"])
        ax.plot([0, 1], [0, 1], color="0.5", lw=0.8, ls="--")
        ax.scatter(xs, ys, s=9, alpha=0.7, color="tab:purple")
        ax.set_xlabel("closed form")
        ax.set_ylabel("measured")
        ax.set_title(f"({label.split('/')[0].strip()}) " + r"$" + key + r"$" +
                     r": " + f"{len(xs)} conditions")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
    axes[0].set_title(r"(a) deployed correctness: " + f"{sum(1 for c in res['conditions'].values() if c.get('theory', {}).get('A') is not None)}" + " conditions")
    axes[1].set_title(r"(b) harm: " + f"{sum(1 for c in res['conditions'].values() if c.get('theory', {}).get('H') is not None)}" + " conditions")
    fig.tight_layout()
    save(fig, "fig6_validation.png")


def main() -> None:
    res = load()
    fig1_breadth(res)
    fig2_value(res)
    fig3_depth(res)
    fig4_gates(res)
    fig5_alloc(res)
    fig6_validation(res)


if __name__ == "__main__":
    main()
