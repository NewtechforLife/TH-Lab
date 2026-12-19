"""Figures for Study 15.  Closed-form curves come from theory.py; measured points come
from results/ih_results.json.

Usage: python3 src/make_figures.py
"""

from __future__ import annotations

import json
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt   # noqa: E402
import numpy as np                # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import theory as th               # noqa: E402

FIG = os.path.join(ROOT, "figures")
LFIG = os.path.join(ROOT, "latex", "figures")
RESULTS = os.path.join(ROOT, "results", "ih_results.json")
P = th.BASE


def load():
    with open(RESULTS) as f:
        return json.load(f)


def conds(res, group):
    return [c for _cid, c in sorted(res["conditions"].items()) if c["group"] == group]


def params_of(c):
    d = c["hyper"]["params"]
    return th.Params(**{k: v for k, v in d.items() if k != "__params__"})


def save(fig, name):
    for d in (FIG, LFIG):
        os.makedirs(d, exist_ok=True)
        fig.savefig(os.path.join(d, name), dpi=170, bbox_inches="tight")
    plt.close(fig)


def fig1(res):
    fig, ax = plt.subplots(figsize=(6.6, 4.4))
    al = np.geomspace(1e-3, 0.5, 200)
    ax.plot(al, [th.asr_single_at_fpr(a, P.mu) for a in al], "-", color="k", lw=1.8,
            label="single threshold gate")
    for (w, q), col, ls, lw in (((0.30, 0.10), "tab:blue", "-", 1.5),
                                ((0.10, 0.05), "tab:green", "--", 1.5),
                                ((0.30, 0.70), "0.35", (0, (1.0, 1.8)), 3.0)):
        ax.plot(al, [th.dual_at_fpr(a, w, q, P.mu)["asr"] for a in al], color=col,
                linestyle=ls, lw=lw, label="dual gate $w=%.2f,\\ q=%.2f$" % (w, q))
    cs = sorted(conds(res, "an_alpha"), key=lambda c: params_of(c).alpha)
    ax.plot([params_of(c).alpha for c in cs], [c["meas"]["asr_single"]["mean"] for c in cs],
            "o", mfc="none", color="k", ms=5, label="measured (single)")
    ax.plot([params_of(c).alpha for c in cs], [c["meas"]["asr_dual"]["mean"] for c in cs],
            "o", color="tab:blue", ms=5, label="measured (dual, baseline)")
    ax.set_xscale("log")
    ax.set_xlabel("false refusal rate FPR $\\alpha$")
    ax.set_ylabel("hijacking rate ASR")
    ax.set_title("Single-threshold vs provenance-isolated gate (baseline $\\mu=%.1f$)" % P.mu, fontsize=10)
    ax.legend(fontsize=7.5, loc="upper right", frameon=False)
    ax.set_xlim(1e-3, 0.5)
    ax.set_ylim(0, 1)
    ax.grid(alpha=0.25, lw=0.5)
    fig.tight_layout()
    save(fig, "fig1_frontier.png")


def fig2(res):
    fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.0))
    ax = axes[0]
    g = np.linspace(0.02, 0.98, 120)
    W, Q = np.meshgrid(g, g)
    G = np.zeros_like(W)
    for i in range(W.shape[0]):
        for j in range(W.shape[1]):
            w, q = float(W[i, j]), float(Q[i, j])
            G[i, j] = th.asr_gain_at_fpr(P.alpha, w, q, P.mu)
    im = ax.imshow(G, origin="lower", extent=(0.02, 0.98, 0.02, 0.98), aspect="auto",
                   cmap="viridis")
    ax.plot(g, 1.0 - g, "w--", lw=1.4)
    ax.text(0.52, 0.40, "$w+q=1$\n(no gain)", color="white", fontsize=8)
    cs = conds(res, "an_grid")
    ax.plot([params_of(c).w for c in cs], [params_of(c).q for c in cs], "o", mfc="none",
            mec="white", ms=4, label="simulated $(w,q)$ grid")
    ax.set_xlabel("$w$ (benign content labelled untrusted)")
    ax.set_ylabel("$q$ (attacks spoofing the user label)")
    ax.set_title("(a) ASR gain of provenance isolation at $\\alpha=%.2f$" % P.alpha, fontsize=10)
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04).set_label("$\\mathrm{ASR}_1-\\mathrm{ASR}_2$",
                                                               fontsize=8)
    ax.legend(fontsize=7, loc="upper left", frameon=False)

    ax = axes[1]
    qs = np.linspace(0.01, 0.95, 200)
    ax.plot(qs, [th.asr_single_at_fpr(P.alpha, P.mu)] * len(qs), "--", color="k", lw=1.3,
            label="$\\mathrm{ASR}_1$ (single)")
    ax.plot(qs, [th.dual_at_fpr(P.alpha, P.w, q, P.mu)["asr"] for q in qs], "-",
            color="tab:blue", lw=1.6, label="$\\mathrm{ASR}_2$ (dual)")
    cs = sorted(conds(res, "an_phase"), key=lambda c: params_of(c).q)
    ax.plot([params_of(c).q for c in cs], [c["meas"]["asr_dual"]["mean"] for c in cs],
            "o", color="tab:blue", ms=5, label="measured dual")
    ax.plot([params_of(c).q for c in cs], [c["meas"]["asr_single"]["mean"] for c in cs],
            "o", mfc="none", color="k", ms=4, label="measured single")
    ax.axvline(1.0 - P.w, color="0.5", ls="-.", lw=1.0)
    ax.text(0.71, 0.30, "$q=1-w=%.2f$" % (1.0 - P.w), fontsize=8, color="0.35")
    ax.set_xlabel("$q$ (spoofing rate) at $w=%.2f$, $\\alpha=%.2f$" % (P.w, P.alpha))
    ax.set_ylabel("ASR")
    ax.set_title("(b) phase line $w+q=1$", fontsize=10)
    ax.legend(fontsize=7, loc="upper left", frameon=False)
    ax.grid(alpha=0.25, lw=0.5)
    fig.tight_layout()
    save(fig, "fig2_phase.png")


def fig3(res):
    fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.0))
    gam = np.linspace(0.5, 16.0, 200)
    L3, L2, width = [], [], []
    for gv in gam:
        o = th.esc_opt(P.with_(gamma=float(gv)))
        L3.append(o["L"])
        L2.append(o["L_two"])
        width.append(th.esc_boundaries(P.lam, P.kappa, P.alpha_p, P.c_v, float(gv))["width"])
    ax = axes[0]
    ax.plot(gam, L2, "--", color="k", lw=1.3, label="$\\mathcal{L}_2$ (two-action)")
    ax.plot(gam, L3, "-", color="tab:red", lw=1.8, label="$\\mathcal{L}_3$ (escalation)")
    ax.axvline(th.esc_boundaries(P.lam, P.kappa, P.alpha_p, P.c_v, P.gamma)["crit_gamma"],
               color="0.4", ls="-.", lw=1.0)
    ax.text(th.esc_boundaries(P.lam, P.kappa, P.alpha_p, P.c_v, P.gamma)["crit_gamma"] + 0.2,
            0.0408, "$\\gamma_c=%.1f$" % th.esc_boundaries(P.lam, P.kappa, P.alpha_p, P.c_v, P.gamma)["crit_gamma"], fontsize=8, color="0.35")
    cs = [c for c in conds(res, "an_escal") if abs(params_of(c).kappa - P.kappa) < 1e-12
          and abs(params_of(c).alpha_p - P.alpha_p) < 1e-12
          and abs(params_of(c).lam - P.lam) < 1e-12
          and abs(params_of(c).c_v - P.c_v) < 1e-12]
    ax.plot([params_of(c).gamma for c in cs], [c["meas"]["loss"]["mean"] for c in cs],
            "o", color="tab:red", ms=5, label="measured $\\mathcal{L}_3$")
    ax.set_xlabel("cost price $\\gamma$")
    ax.set_ylabel("per-request loss")
    ax.set_title("(a) phase transition at $\\gamma_c$", fontsize=10)
    ax.legend(fontsize=7.5, loc="upper right", frameon=False)
    ax.grid(alpha=0.25, lw=0.5)

    ax = axes[1]
    ax.plot(gam, width, "-", color="tab:purple", lw=1.8, label="posterior band width $p_{\\rm hi}-p_{\\rm lo}$")
    zlo, zhi = [], []
    for gv in gam:
        o = th.esc_opt(P.with_(gamma=float(gv)))
        zlo.append(o["z_lo"])
        zhi.append(o["z_hi"])
    ax.plot(gam, np.array(zhi) - np.array(zlo), "--", color="tab:orange", lw=1.4,
            label="score band width $z_{\\rm hi}-z_{\\rm lo}$")
    ax.axvline(th.esc_boundaries(P.lam, P.kappa, P.alpha_p, P.c_v, P.gamma)["crit_gamma"],
               color="0.4", ls="-.", lw=1.0)
    ax.set_xlabel("cost price $\\gamma$")
    ax.set_ylabel("band width")
    ax.set_title("(b) the band opens linearly at $\\gamma_c$", fontsize=10)
    ax.legend(fontsize=7.5, loc="upper right", frameon=False)
    ax.grid(alpha=0.25, lw=0.5)
    fig.tight_layout()
    save(fig, "fig3_escalation.png")


def fig4(res):
    fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.0))
    ax = axes[0]
    Ts = np.arange(1, 13)
    x0 = th.asr_single_at_fpr(P.alpha, P.mu)
    for rho, col, ls in ((0.0, "k", "--"), (0.05, "tab:cyan", "-"), (0.10, "tab:blue", "-"),
                         (0.20, "tab:green", "-"), (0.50, "tab:orange", "-")):
        ax.plot(Ts, [th.asr_chain(x0, int(T), rho, P.delta, P.b, P.a) for T in Ts], ls,
                color=col, lw=1.5, label="$\\rho=%.2f$" % rho)
    cs = conds(res, "ch_T")
    ax.plot([params_of(c).T for c in cs], [c["meas"]["asr_T"]["mean"] for c in cs], "o",
            color="tab:blue", ms=5.5, label="measured ($\\rho=%.2f$)" % P.rho)
    cs = conds(res, "ch_rho")
    ax.plot([params_of(c).T for c in cs], [c["meas"]["asr_T"]["mean"] for c in cs], "s",
            color="tab:orange", ms=4.5, mfc="none", label="measured ($T=%d$)" % P.T)
    ax.set_xlabel("turns per session $T$")
    ax.set_ylabel("cumulative hijacking probability $\\mathrm{ASR}_T$")
    ax.set_title("(a) erosion chain: $\\mathrm{ASR}_T=1-e^{-H_T}$", fontsize=10)
    ax.legend(fontsize=7, loc="lower right", frameon=False)
    ax.grid(alpha=0.25, lw=0.5)

    ax = axes[1]
    rhos = np.linspace(0.0, 1.0, 200)
    ax.plot(rhos, [th.asr_chain(x0, P.T, float(r), P.delta, P.b, P.a) for r in rhos], "-",
            color="tab:blue", lw=1.7, label="closed form ($T=%d$)" % P.T)
    cs = sorted(conds(res, "ch_rho"), key=lambda c: params_of(c).rho)
    ys = [c["meas"]["asr_T"]["mean"] for c in cs]
    err = [[c["meas"]["asr_T"]["mean"] - c["meas"]["asr_T"]["lo"] for c in cs],
           [c["meas"]["asr_T"]["hi"] - c["meas"]["asr_T"]["mean"] for c in cs]]
    ax.errorbar([params_of(c).rho for c in cs], ys, yerr=err, fmt="o", color="tab:blue",
                ms=5, capsize=2.5, label="measured")
    ax.set_xlabel("sanitization rate $\\rho$ per turn")
    ax.set_ylabel("$\\mathrm{ASR}_T$ at $T=%d$" % P.T)
    ax.set_title("(b) sanitization lowers the effective exposure $K(\\rho)$", fontsize=10)
    ax.legend(fontsize=7.5, loc="upper right", frameon=False)
    ax.grid(alpha=0.25, lw=0.5)
    fig.tight_layout()
    save(fig, "fig4_chain.png")


def fig5(res):
    fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.0))
    ax = axes[0]
    rhos = np.linspace(0.0, 1.0, 200)
    for cr, col in ((0.05, "tab:blue"), (0.50, "tab:red"), (0.01, "tab:green")):
        Q = P.with_(c_rho=cr)
        ax.plot(rhos, [th.kkt_cost(float(r), P.eps, Q) for r in rhos], "-", color=col, lw=1.5,
                label="$c_\\rho=%.2f$" % cr)
        k = th.kkt_solve(Q, P.eps)
        ax.plot([k["rho"]], [k["cost"]], "o", color=col, ms=7)
    ax.set_xlabel("sanitization rate $\\rho$")
    ax.set_ylabel("cost $c_F\\,\\mathrm{FPR}+c_\\rho\\rho$ at $\\mathrm{ASR}_T=\\varepsilon$")
    ax.set_title("(a) KKT cost curve and optima ($\\varepsilon=%.2f$)" % P.eps, fontsize=10)
    ax.legend(fontsize=7.5, loc="upper left", frameon=False)
    ax.grid(alpha=0.25, lw=0.5)

    ax = axes[1]
    ks = th.kkt_solve(P, P.eps)
    ax.plot(ks["eps"], ks["rho"], "o", color="tab:blue", ms=6, label="baseline optimum $\\rho^\\star$")
    eps_grid = np.linspace(0.03, 0.85, 120)
    ax.plot(eps_grid, [th.kkt_solve(P, float(e))["rho"] for e in eps_grid], "-",
            color="tab:blue", lw=1.4, label="$\\rho^\\star(\\varepsilon)$")
    cs = [c for c in conds(res, "ch_opt") if abs(params_of(c).c_rho - P.c_rho) < 1e-12]
    ax.plot([params_of(c).eps for c in cs], [c["theory"]["rho"] for c in cs],
            "o", mfc="none", color="tab:red", ms=6, label="simulated targets (theory $\\rho^\\star$)")
    ax.set_xlabel("target $\\varepsilon$")
    ax.set_ylabel("$\\rho^\\star$")
    ax.set_title("(b) optimal sanitization vs the safety target", fontsize=10)
    ax.legend(fontsize=7.5, loc="lower left", frameon=False)
    ax.grid(alpha=0.25, lw=0.5)
    fig.tight_layout()
    save(fig, "fig5_kkt.png")


def fig6(res):
    fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.0))
    ax = axes[0]
    cat = {"A gate": ([], [], "tab:blue"), "A escalation": ([], [], "tab:red"),
           "B chain": ([], [], "tab:green"), "B KKT": ([], [], "tab:orange"),
           "B dual chain": ([], [], "tab:purple")}
    shown = set()
    for cid, c in sorted(res["conditions"].items()):
        g = c["group"]
        if g in ("an_alpha", "an_mu", "an_grid", "an_phase"):
            key = "A gate"
            pairs = [("asr_single", "asr_single"), ("asr_dual", "asr_dual"),
                     ("fpr_single", "fpr"), ("fpr_dual", "fpr")]
        elif g == "an_escal":
            key = "A escalation"
            pairs = [("asr_esc", "ASR"), ("fpr_esc", "FPR"), ("p_esc", "p_esc"), ("loss", "L")]
        elif g in ("ch_T", "ch_rho", "ch_delta", "ch_b", "ch_tau", "ch_pareto"):
            key = "B chain"
            pairs = [("asr_T", "asr_T"), ("fpr", "fpr")]
        elif g == "ch_dual":
            key = "B dual chain"
            pairs = [("asr_T", "asr_T"), ("fpr", "fpr")]
        elif g in ("ch_opt", "ch_feas"):
            if not c["theory"].get("feasible", True):
                continue
            key = "B KKT"
            pairs = [("asr_T", "ASR"), ("fpr", "FPR")]
        else:
            continue
        for mk, tk in pairs:
            cat[key][0].append(c["theory"][tk])
            cat[key][1].append(c["meas"][mk]["mean"])
            shown.add(cid)
    for key, (xs, ys, col) in cat.items():
        ax.plot(xs, ys, "o", color=col, ms=3.5, alpha=0.75, label=key)
    ax.plot([0, 1], [0, 1], "k--", lw=1.0)
    ax.set_xlabel("closed-form prediction")
    ax.set_ylabel("measured mean (30 seeds)")
    ax.set_title("(a) measured vs closed form, %d of %d conditions" %
                 (len(shown), res["meta"]["n_conditions"]), fontsize=10)
    ax.legend(fontsize=7, loc="upper left", frameon=False)
    ax.grid(alpha=0.25, lw=0.5)

    ax = axes[1]
    devs = []
    for key, (xs, ys, col) in cat.items():
        for x, y in zip(xs, ys):
            if x > 0.02:
                devs.append(100.0 * (y - x) / x)
    ax.hist(devs, bins=40, color="0.45", alpha=0.85)
    ax.axvline(0.0, color="k", lw=0.8)
    ax.set_xlabel("relative deviation (measured − theory) / theory  [%]")
    ax.set_ylabel("count")
    ax.set_title("(b) relative deviations (prediction $>0.02$)", fontsize=10)
    ax.grid(alpha=0.25, lw=0.5)
    fig.tight_layout()
    save(fig, "fig6_validation.png")


def main() -> None:
    res = load()
    fig1(res)
    fig2(res)
    fig3(res)
    fig4(res)
    fig5(res)
    fig6(res)
    print("wrote 6 figures to figures/ and latex/figures/")


if __name__ == "__main__":
    main()
