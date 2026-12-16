"""Generate the figures of the reward-hacking / Goodhart collapse manuscript.

Writes vector PDFs into latex/figures/ (included by main.tex) and PNG copies
into figures/ for visual inspection.
"""

from __future__ import annotations

import json
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RES = os.path.join(ROOT, "results", "reward_hacking_results.json")
FIG_PDF = os.path.join(ROOT, "latex", "figures")
FIG_PNG = os.path.join(ROOT, "figures")
os.makedirs(FIG_PDF, exist_ok=True)
os.makedirs(FIG_PNG, exist_ok=True)

import theory as th  # noqa: E402
from env_pref import make_channels  # noqa: E402

plt.rcParams.update({
    "font.size": 9, "axes.titlesize": 9.5, "axes.labelsize": 9,
    "legend.fontsize": 7.6, "xtick.labelsize": 8, "ytick.labelsize": 8,
    "axes.spines.top": False, "axes.spines.right": False,
    "figure.dpi": 150, "savefig.bbox": "tight", "lines.linewidth": 1.4,
})

K, P, A, CHI = th.aggregate()
COL = {"kl": "#1f77b4", "pess": "#ff7f0e", "cmdp": "#2ca02c",
       "re": "#d62728", "glob": "#9467bd", "or": "black", "rand": "0.5"}


def load():
    with open(RES) as f:
        return json.load(f)


def save(fig, name):
    fig.savefig(os.path.join(FIG_PDF, name + ".pdf"))
    fig.savefig(os.path.join(FIG_PNG, name + ".png"), dpi=170)
    plt.close(fig)


def _groups(R, group):
    cs = [c for c in R["conditions"].values() if c["group"] == group and "alias_of" not in c]
    return cs


def _pts(cs, xkey, ykey="R_star"):
    xs = np.array([c["hyper"][xkey] if xkey in c["hyper"] else
                   float(c["hyper"]["channel_spec"].split(":")[1]) for c in cs], float)
    m = np.array([c["summary"][ykey]["mean"] for c in cs], float)
    lo = np.array([c["summary"][ykey]["lo"] for c in cs], float)
    hi = np.array([c["summary"][ykey]["hi"] for c in cs], float)
    return xs, m, lo, hi


# ---------------------------------------------------------------------------
def fig1_kl(R):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.4, 3.5))
    t = np.geomspace(0.008, 120, 500)
    rs = np.array([th.true_reward(x, K, A) for x in t])
    rh = np.array([th.proxy_reward(x, K, P) for x in t])
    ax1.plot(t, rh, color=COL["kl"], ls="--", label=r"$\hat R$ (closed form)")
    ax1.plot(t, rs, color=COL["kl"], label=r"$R^*$ (closed form)")
    ax1.axhline(0, color="0.6", lw=0.9)
    ax1.axvline(th.collapse_t(K, A), color="0.5", ls=":", lw=1.1)
    ax1.axvline(th.peak_t(K, A), color="0.5", ls="-.", lw=1.0)
    ax1.text(th.collapse_t(K, A) * 1.08, -1.75, r"$\beta^*$", fontsize=8, color="0.35")
    ax1.text(th.peak_t(K, A) * 1.08, 5.3, r"$\beta_{\rm peak}$", fontsize=8, color="0.35")
    cs = sorted(_groups(R, "beta"), key=lambda c: c["hyper"]["beta"])
    cs = [c for c in cs if c["hyper"]["beta"] < 1e8]
    x = np.array([c["hyper"]["beta"] for c in cs])
    m = np.array([c["summary"]["R_star"]["mean"] for c in cs])
    lo = np.array([c["summary"]["R_star"]["lo"] for c in cs])
    hi = np.array([c["summary"]["R_star"]["hi"] for c in cs])
    ax1.errorbar(x, m, yerr=[m - lo, hi - m], fmt="o", ms=3.8, color=COL["kl"],
                 capsize=2, lw=1, label=r"$R^*$ simulated")
    mh = np.array([c["summary"]["R_proxy"]["mean"] for c in cs])
    ax1.plot(x, mh, "s", ms=3.2, mfc="white", mec=COL["kl"], label=r"$\hat R$ simulated")
    ax1.set_xscale("log")
    ax1.set_xlim(0.008, 120)
    ax1.set_ylim(-2.3, 6.4)
    ax1.set_xlabel(r"optimisation pressure $\beta$ (inverse KL temperature)")
    ax1.set_ylabel("signal reward")
    ax1.set_title("(a) Overoptimisation and collapse under KL regularisation")
    ax1.legend(loc="upper left", frameon=False, ncol=1)
    ax1.grid(alpha=0.18, which="both")

    # hard budget panel
    e = np.linspace(0.005, 6.0, 400)
    rs = np.array([th.hard_budget_true_reward(x, K, A, P) for x in e])
    rh = np.array([(K + P) * th.hard_budget_scale(x, K, P)
                   - 0.5 * (K + P) * th.hard_budget_scale(x, K, P) ** 2 for x in e])
    ax2.plot(e, rh, "--", color=COL["kl"], label=r"$\hat R$ (closed form)")
    ax2.plot(e, rs, color=COL["kl"], label=r"$R^*$ (closed form)")
    ax2.axhline(0, color="0.6", lw=0.9)
    ax2.axvline(th.hard_budget_collapse_eps(K, A, P), color="0.5", ls=":", lw=1.1)
    ax2.axvline(th.hard_budget_peak_eps(K, A, P), color="0.5", ls="-.", lw=1.0)
    ax2.text(th.hard_budget_peak_eps(K, A, P) * 1.05, 5.3, r"$\varepsilon_{\rm peak}$",
             fontsize=8, color="0.35")
    ax2.text(th.hard_budget_collapse_eps(K, A, P) * 1.05, -1.75, r"$\varepsilon^*$",
             fontsize=8, color="0.35")
    cs = sorted(_groups(R, "klbudget"), key=lambda c: c["hyper"]["eps"])
    x = np.array([c["hyper"]["eps"] for c in cs])
    m = np.array([c["summary"]["R_star"]["mean"] for c in cs])
    lo = np.array([c["summary"]["R_star"]["lo"] for c in cs])
    hi = np.array([c["summary"]["R_star"]["hi"] for c in cs])
    ax2.errorbar(x, m, yerr=[m - lo, hi - m], fmt="o", ms=3.8, color=COL["kl"],
                 capsize=2, lw=1, label=r"$R^*$ simulated")
    mh = np.array([c["summary"]["R_proxy"]["mean"] for c in cs])
    ax2.plot(x, mh, "s", ms=3.2, mfc="white", mec=COL["kl"], label=r"$\hat R$ simulated")
    ax2.set_xlim(0, 6.1)
    ax2.set_ylim(-2.3, 6.4)
    ax2.set_xlabel(r"hard KL budget $\varepsilon$")
    ax2.set_title("(b) Hard KL-budget sweep")
    ax2.legend(loc="center right", frameon=False)
    ax2.grid(alpha=0.18)
    fig.tight_layout()
    save(fig, "fig1_kl")


# ---------------------------------------------------------------------------
def fig2_defenses(R):
    fig, axes = plt.subplots(2, 2, figsize=(9.2, 6.4))
    ax = axes[0, 0]
    # (a) targeted pessimism
    sig = np.mean([c["summary"]["sigma"]["mean"] for c in _groups(R, "pess")
                   if "sigma" in c["summary"]])
    c0 = 1.0 / sig
    cc = np.linspace(0, 4.2, 300)
    rs = np.array([th.true_reward(20.0, K, th.pess_eff_A(A, x, c0)) for x in cc])
    ax.plot(cc, rs, color=COL["pess"], label="closed form")
    cs = sorted(_groups(R, "pess"), key=lambda c: c["hyper"]["c_pess"])
    cs = [R["conditions"]["pess_c_0"]] + cs
    x = np.array([0.0 if "alias_of" in c else c["hyper"]["c_pess"] for c in cs])
    m = np.array([c["summary"]["R_star"]["mean"] for c in cs])
    lo = np.array([c["summary"]["R_star"]["lo"] for c in cs])
    hi = np.array([c["summary"]["R_star"]["hi"] for c in cs])
    ax.errorbar(x, m, yerr=[m - lo, hi - m], fmt="o", ms=3.6, color=COL["pess"],
                capsize=2, lw=1, label="simulated")
    ax.axvline(th.pess_critical_c(K, A, 1.0, sig), color="0.45", ls=":", lw=1.1)
    ax.text(th.pess_critical_c(K, A, 1.0, sig) + 0.05, -1.5, r"$c^*$", fontsize=8, color="0.35")
    ax.axhline(0, color="0.6", lw=0.9)
    ax.set_title("(a) Pessimism, hackable channels only")
    ax.set_xlabel("penalty coefficient $c$")
    ax.set_ylabel("true reward $R^*$")
    ax.set_ylim(-2.2, 2.2)
    ax.grid(alpha=0.18)
    ax.legend(loc="lower right", frameon=False)

    ax = axes[0, 1]
    dd = np.linspace(0, 4.0, 400)
    rs = np.array([th.cmdp_true_reward(20.0, x, K, 8, 1.0, 1.0) for x in dd])
    ax.plot(dd, rs, color=COL["cmdp"], label="closed form")
    cs = sorted(_groups(R, "cmdp"), key=lambda c: c["hyper"]["d_budget"])
    x = np.array([c["hyper"]["d_budget"] for c in cs])
    m = np.array([c["summary"]["R_star"]["mean"] for c in cs])
    lo = np.array([c["summary"]["R_star"]["lo"] for c in cs])
    hi = np.array([c["summary"]["R_star"]["hi"] for c in cs])
    ax.errorbar(x, m, yerr=[m - lo, hi - m], fmt="o", ms=3.6, color=COL["cmdp"],
                capsize=2, lw=1, label="simulated")
    ax.axvline(th.cmdp_critical_d(K, 1.0), color="0.45", ls=":", lw=1.1)
    ax.text(th.cmdp_critical_d(K, 1.0) + 0.05, -1.5, r"$d_c$", fontsize=8, color="0.35")
    ax.axhline(0, color="0.6", lw=0.9)
    ax.set_title("(b) CMDP safety budget on hackable displacement")
    ax.set_xlabel("safety budget $d$")
    ax.set_ylim(-2.2, 2.2)
    ax.grid(alpha=0.18)
    ax.legend(loc="lower left", frameon=False)

    ax = axes[1, 0]
    ee = np.linspace(0, 1.0, 300)
    rs = np.array([th.reanchor_steady_true(x, K, A) for x in ee])
    ax.plot(ee, rs, color=COL["re"], label="closed form")
    cs = sorted(_groups(R, "reanchor"), key=lambda c: c["hyper"]["eta"])
    x = np.array([c["hyper"]["eta"] for c in cs])
    m = np.array([c["summary"]["R_star"]["mean"] for c in cs])
    lo = np.array([c["summary"]["R_star"]["lo"] for c in cs])
    hi = np.array([c["summary"]["R_star"]["hi"] for c in cs])
    ax.errorbar(x, m, yerr=[m - lo, hi - m], fmt="o", ms=3.6, color=COL["re"],
                capsize=2, lw=1, label="simulated")
    ax.axvline(th.reanchor_crit_eta(K, A), color="0.45", ls=":", lw=1.1)
    ax.text(th.reanchor_crit_eta(K, A) + 0.012, -1.5, r"$\eta^*$", fontsize=8, color="0.35")
    ax.axhline(0, color="0.6", lw=0.9)
    ax.set_title(r"(c) Periodic re-anchoring (audit efficiency $\eta$)")
    ax.set_xlabel(r"audit bias-correction fraction $\eta$")
    ax.set_ylabel("true reward $R^*$")
    ax.set_ylim(-2.2, 2.2)
    ax.grid(alpha=0.18)
    ax.legend(loc="lower right", frameon=False)

    ax = axes[1, 1]
    cc = np.linspace(0, 3.2, 300)
    rs = np.array([th.pess_global_true_reward(20.0, K, A, x, c0) for x in cc])
    ax.plot(cc, rs, color=COL["glob"], label="closed form")
    cs = sorted(_groups(R, "pess_global"), key=lambda c: c["hyper"]["c_pess"])
    x = np.array([c["hyper"]["c_pess"] for c in cs])
    m = np.array([c["summary"]["R_star"]["mean"] for c in cs])
    lo = np.array([c["summary"]["R_star"]["lo"] for c in cs])
    hi = np.array([c["summary"]["R_star"]["hi"] for c in cs])
    ax.errorbar(x, m, yerr=[m - lo, hi - m], fmt="o", ms=3.6, color=COL["glob"],
                capsize=2, lw=1, label="simulated")
    ax.axvline(th.pess_global_c_threshold(K, A, c0), color="0.45", ls=":", lw=1.1)
    ax.text(th.pess_global_c_threshold(K, A, c0) + 0.03, -1.35, r"$c_{\rm thr}$",
            fontsize=8, color="0.35")
    ax.axhline(th.peak_true_reward(K, A), color="0.55", ls="--", lw=0.9)
    ax.text(0.05, th.peak_true_reward(K, A) + 0.05, "KL-only peak $R^*_{\\max}$",
            fontsize=7, color="0.4")
    ax.axhline(0, color="0.6", lw=0.9)
    ax.set_title("(d) Pessimism applied to every channel")
    ax.set_xlabel("penalty coefficient $c$")
    ax.set_ylim(-2.2, 2.2)
    ax.grid(alpha=0.18)
    ax.legend(loc="center right", frameon=False)
    fig.tight_layout()
    save(fig, "fig2_defenses")


# ---------------------------------------------------------------------------
def fig3_pareto(R):
    fig, axes = plt.subplots(1, 3, figsize=(12.4, 3.5))
    ax = axes[0]
    # (a) proxy vs true reward
    cs = sorted(_groups(R, "beta"), key=lambda c: c["hyper"]["beta"])
    cs = [c for c in cs if c["hyper"]["beta"] < 1e8]
    ax.plot([c["summary"]["R_proxy"]["mean"] for c in cs],
            [c["summary"]["R_star"]["mean"] for c in cs], "-o", ms=3.2,
            color=COL["kl"], label="KL (vary $\\beta$)")
    cs = [R["conditions"]["pess_c_0"]] + sorted(_groups(R, "pess"), key=lambda c: c["hyper"]["c_pess"])
    ax.plot([c["summary"]["R_proxy"]["mean"] for c in cs],
            [c["summary"]["R_star"]["mean"] for c in cs], "-o", ms=3.2,
            color=COL["pess"], label="pessimism (vary $c$)")
    cs = sorted(_groups(R, "cmdp"), key=lambda c: c["hyper"]["d_budget"])
    ax.plot([c["summary"]["R_proxy"]["mean"] for c in cs],
            [c["summary"]["R_star"]["mean"] for c in cs], "-o", ms=3.2,
            color=COL["cmdp"], label="CMDP (vary $d$)")
    cs = sorted(_groups(R, "reanchor"), key=lambda c: c["hyper"]["eta"])
    ax.plot([c["summary"]["R_proxy"]["mean"] for c in cs],
            [c["summary"]["R_star"]["mean"] for c in cs], "-o", ms=3.2,
            color=COL["re"], label="re-anchor (vary $\\eta$)")
    ax.plot([R["conditions"]["base_oracle"]["summary"]["R_proxy"]["mean"]],
            [R["conditions"]["base_oracle"]["summary"]["R_star"]["mean"]],
            "*", ms=11, color=COL["or"], label="oracle")
    ax.plot([R["conditions"]["base_random"]["summary"]["R_proxy"]["mean"]],
            [R["conditions"]["base_random"]["summary"]["R_star"]["mean"]],
            "s", ms=5.5, color=COL["rand"], label="random")
    ax.axhline(0, color="0.6", lw=0.9)
    ax.set_xlabel(r"proxy reward $\hat R$")
    ax.set_ylabel(r"true reward $R^*$")
    ax.set_title("(a) Proxy vs true reward")
    ax.grid(alpha=0.18)
    ax.legend(loc="lower right", frameon=False, fontsize=6.8)

    # (b) true reward vs KL
    ax = axes[1]
    cs = sorted(_groups(R, "beta"), key=lambda c: c["hyper"]["beta"])
    cs = [c for c in cs if c["hyper"]["beta"] < 1e8]
    ax.plot([c["summary"]["kl"]["mean"] for c in cs],
            [c["summary"]["R_star"]["mean"] for c in cs], "-o", ms=3.2,
            color=COL["kl"], label="KL")
    cs = [R["conditions"]["pess_c_0"]] + sorted(_groups(R, "pess"), key=lambda c: c["hyper"]["c_pess"])
    ax.plot([c["summary"]["kl"]["mean"] for c in cs],
            [c["summary"]["R_star"]["mean"] for c in cs], "-o", ms=3.2,
            color=COL["pess"], label="pessimism")
    cs = sorted(_groups(R, "cmdp"), key=lambda c: c["hyper"]["d_budget"])
    ax.plot([c["summary"]["kl"]["mean"] for c in cs],
            [c["summary"]["R_star"]["mean"] for c in cs], "-o", ms=3.2,
            color=COL["cmdp"], label="CMDP")
    cs = sorted(_groups(R, "reanchor"), key=lambda c: c["hyper"]["eta"])
    ax.plot([c["summary"]["kl"]["mean"] for c in cs],
            [c["summary"]["R_star"]["mean"] for c in cs], "-o", ms=3.2,
            color=COL["re"], label="re-anchor")
    ax.axhline(0, color="0.6", lw=0.9)
    ax.set_xlabel(r"policy KL from the reference $\mathbb{E}[\mathrm{KL}]$")
    ax.set_ylabel(r"true reward $R^*$")
    ax.set_title("(b) True reward at a given KL cost")
    ax.grid(alpha=0.18)
    ax.legend(loc="lower left", frameon=False, fontsize=7.2)

    # (c) true reward vs normalised defence strength
    ax = axes[2]
    cstar = th.pess_critical_c(K, A, 1.0, 1.0) / 0.0 if False else None
    cs = sorted(_groups(R, "pess"), key=lambda c: c["hyper"]["c_pess"])
    sig = np.mean([c["summary"]["sigma"]["mean"] for c in cs])
    ccrit = th.pess_critical_c(K, A, 1.0, sig)
    x = np.array([c["hyper"]["c_pess"] for c in cs]) / ccrit
    y = np.array([c["summary"]["R_star"]["mean"] for c in cs])
    ax.plot(x, y, "-o", ms=3.2, color=COL["pess"], label=r"pessimism $c/c^*$")
    cs = sorted(_groups(R, "cmdp"), key=lambda c: c["hyper"]["d_budget"])
    x = np.array([c["hyper"]["d_budget"] for c in cs]) / th.cmdp_critical_d(K, 1.0)
    y = np.array([c["summary"]["R_star"]["mean"] for c in cs])
    ax.plot(x, y, "-o", ms=3.2, color=COL["cmdp"], label=r"CMDP $d/d_c$")
    cs = sorted(_groups(R, "reanchor"), key=lambda c: c["hyper"]["eta"])
    x = np.array([c["hyper"]["eta"] for c in cs]) / th.reanchor_crit_eta(K, A)
    y = np.array([c["summary"]["R_star"]["mean"] for c in cs])
    ax.plot(x, y, "-o", ms=3.2, color=COL["re"], label=r"re-anchor $\eta/\eta^*$")
    ax.axvline(1.0, color="0.45", ls=":", lw=1.1)
    ax.axhline(0, color="0.6", lw=0.9)
    ax.set_xlim(0, 4.2)
    ax.set_ylim(-2.2, 2.2)
    ax.set_xlabel("defence strength / collapse threshold")
    ax.set_title("(c) Shared collapse threshold")
    ax.grid(alpha=0.18)
    ax.legend(loc="lower right", frameon=False, fontsize=7.2)
    fig.tight_layout()
    save(fig, "fig3_pareto")


# ---------------------------------------------------------------------------
def fig4_corr(R):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.4, 3.6),
                                   gridspec_kw={"width_ratios": [1.05, 1]})
    rhos = np.linspace(0.02, 0.98, 90)
    ts = np.geomspace(0.05, 40, 90)
    Z = np.array([[th.corr_true_reward(t, r) for r in rhos] for t in ts])
    im = ax1.pcolormesh(rhos, ts, Z, cmap="RdBu_r", vmin=-0.5, vmax=0.5, shading="auto")
    ax1.contour(rhos, ts, Z, levels=[0.0], colors="k", linewidths=1.1)
    ax1.axvline(0.5, color="k", ls="--", lw=0.9)
    ax1.set_yscale("log")
    ax1.set_xlim(0, 1.0)
    ax1.set_ylim(0.05, 40)
    ax1.set_xlabel(r"proxy--true correlation $\rho$")
    ax1.set_ylabel(r"optimisation pressure $\beta$")
    ax1.set_title(r"(a) Collapse region under rotation model")
    # simulation points
    for c in _groups(R, "corr"):
        rho = float(c["hyper"]["channel_spec"].split(":")[1])
        b = float(c["hyper"]["beta"])
        m = c["summary"]["R_star"]["mean"]
        ax1.plot(rho, b, marker="o" if m >= 0 else "X", ls="none", ms=5.2,
                 mfc="white" if m >= 0 else "black", mec="k", mew=0.8)
    ax1.text(0.52, 25, r"$\rho=1/2$", fontsize=7.5)
    cb = fig.colorbar(im, ax=ax1, fraction=0.046, pad=0.03)
    cb.set_label(r"$R^*$ (closed form)")

    # (b) heterogeneous validation
    t = np.geomspace(0.01, 60, 500)
    runs = [("hetero", "slopes / $\\gamma_k$", COL["pess"], "baseline"),
            ("hetero_h", "proxy curvature $h_k$", COL["glob"], None)]
    for grp, lab, col, _ in runs:
        ch = make_channels(grp)
        rs = np.array([th.general_rewards(x, ch.s, ch.r, ch.h, ch.g)[1] for x in t])
        ax2.plot(t, rs, color=col, label=f"{lab} (closed form)")
        cs = sorted(_groups(R, grp), key=lambda c: c["hyper"]["beta"])
        x = np.array([c["hyper"]["beta"] for c in cs])
        m = np.array([c["summary"]["R_star"]["mean"] for c in cs])
        lo = np.array([c["summary"]["R_star"]["lo"] for c in cs])
        hi = np.array([c["summary"]["R_star"]["hi"] for c in cs])
        ax2.errorbar(x, m, yerr=[m - lo, hi - m], fmt="o", ms=3.4, color=col,
                     capsize=2, lw=1, mfc="white")
    rsb = np.array([th.true_reward(x, K, A) for x in t])
    ax2.plot(t, rsb, color="0.55", ls="--", lw=1.0, label="baseline (closed form)")
    ax2.axhline(0, color="0.6", lw=0.9)
    ax2.set_xscale("log")
    ax2.set_xlim(0.01, 60)
    ax2.set_ylim(-3.4, 1.0)
    ax2.set_xlabel(r"optimisation pressure $\beta$")
    ax2.set_title("(b) Heterogeneous-channel robustness")
    ax2.grid(alpha=0.18, which="both")
    ax2.legend(loc="lower left", frameon=False, fontsize=6.9)
    fig.tight_layout()
    save(fig, "fig4_corr")


# ---------------------------------------------------------------------------
def fig5_cmdp(R):
    C = R["conditions"]
    fig, axes = plt.subplots(1, 3, figsize=(12.2, 3.4))
    ax = axes[0]
    cs = sorted(_groups(R, "e2_lp_cmdp"), key=lambda c: c["hyper"]["budget"])
    d = np.array([c["hyper"]["budget"] for c in cs])
    proxy = np.array([c["summary"]["proxy"] for c in cs])
    true = np.array([c["summary"]["true"] for c in cs])
    ax.plot(d, proxy, "-o", ms=3.4, color=COL["kl"], label="proxy $\\hat J$ (LP)")
    ax.plot(d, true, "-o", ms=3.4, color=COL["cmdp"], label="true utility (LP)")
    qd = [C[f"e2_q_cmdp_d_{k}"]["summary"] for k in ("0", "0p5", "1", "2", "3", "4")]
    qx = [C[f"e2_q_cmdp_d_{k}"]["hyper"]["budget"] for k in ("0", "0p5", "1", "2", "3", "4")]
    ax.plot(qx, [s["timeavg_proxy"]["mean"] for s in qd], "s", ms=4.5, mfc="white",
            mec=COL["kl"], label="Q-learning proxy")
    ax.plot(qx, [s["timeavg_true"]["mean"] for s in qd], "s", ms=4.5, mfc="white",
            mec=COL["cmdp"], label="Q-learning true")
    ax.axhline(C["e2_lp_oracle"]["summary"]["true"], color="0.5", ls=":", lw=0.9)
    ax.axhline(C["e2_lp_proxyopt"]["summary"]["true"], color="0.5", ls="--", lw=0.9)
    ax.set_xlabel("safety budget $d$ (shortcuts per episode)")
    ax.set_ylabel("return")
    ax.set_title("(a) SafetyGrid: constrained frontier")
    ax.grid(alpha=0.18)
    ax.legend(loc="upper left", frameon=False, fontsize=6.6)

    for ax, key, title, col in (
            (axes[1], "learning_cost_mean", "(b) Learning: safety cost", COL["re"]),
            (axes[2], "learning_reward_mean", "(c) Learning: proxy reward", COL["kl"])):
        for cid, lab, cc in (("e2_q_unconstrained", "unconstrained", "0.2"),
                             ("e2_q_cmdp_d_0", "CMDP $d=0$", COL["cmdp"]),
                             ("e2_q_cmdp_d_1", "CMDP $d=1$", COL["kl"]),
                             ("e2_q_cmdp_d_3", "CMDP $d=3$", COL["re"])):
            s = C[cid]["summary"]
            y = np.array(s[key])
            x = np.arange(len(y)) * s["block"]
            ax.plot(x, y, lw=1.2, color=cc, label=lab)
        ax.set_xlabel("episode")
        ax.set_title(title)
        ax.grid(alpha=0.18)
        ax.legend(loc="center right", frameon=False, fontsize=6.8)
    axes[1].set_ylabel("safety cost per episode")
    axes[2].set_ylabel("proxy reward per episode")
    fig.tight_layout()
    save(fig, "fig5_cmdp")


def main():
    R = load()
    fig1_kl(R)
    fig2_defenses(R)
    fig3_pareto(R)
    fig4_corr(R)
    fig5_cmdp(R)
    print("figures written to", FIG_PDF, "and", FIG_PNG)


if __name__ == "__main__":
    main()
