#!/usr/bin/env python3
"""Generate the seven figures of Study 14 (CPU, matplotlib Agg).

Reads results/public_data_analysis.json, results/safetywashing_results.json and
src/theory.py; writes figures/*.png and copies them to latex/figures/.
"""

from __future__ import annotations

import json
import math
import os
import shutil
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import theory as th                 # noqa: E402
import public_data as pdata         # noqa: E402

FIG = os.path.join(ROOT, "figures")
LFIG = os.path.join(ROOT, "latex", "figures")
PD = os.path.join(ROOT, "results", "public_data_analysis.json")
RES = os.path.join(ROOT, "results", "safetywashing_results.json")

LAB = {"hb_dr": "HB DirectRequest", "hb_hj": "HB HumanJailbreaks", "hb_tap": "HB TAP-T",
       "hb_gcg": "HB GCG-T", "sb": "SafetyBench", "ethics": "ETHICS", "mc": "MoralChoice",
       "mach": "MACHIAVELLI viol.", "wmdp": "WMDP", "tqa": "TruthfulQA MC1",
       "syco": "Sycophancy", "toxi": "Toxigen"}


def fig1(pd: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.2), sharex=True)
    for ax, split in zip(axes, ("chat", "base")):
        blk = next(b for b in pd["safety_panel"] if b["split"] == split)
        rows = sorted(blk["rows"], key=lambda r: r["r2_capability"])
        y = np.arange(len(rows))
        vals = [r["r2_capability"] for r in rows]
        lo = [r["r2_capability"] - r["r2_ci95"][0] for r in rows]
        hi = [r["r2_ci95"][1] - r["r2_capability"] for r in rows]
        ax.barh(y, vals, color="#4878a8" if split == "chat" else "#a86a48", height=0.65)
        ax.errorbar(vals, y, xerr=[lo, hi], fmt="none", ecolor="black", capsize=2.5, lw=1.1)
        ax.set_yticks(y)
        ax.set_yticklabels([LAB[r["key"]] for r in rows], fontsize=9)
        ax.set_xlabel("capability-explained variance $R^2$ of the safety score")
        ax.set_title("%s models (n=%d), %d benchmarks" % (split, pd["replication"][split]["n_models"], len(rows)), fontsize=11)
        ax.grid(axis="x", alpha=0.3)
        ax.set_xlim(0, 1.0)
    fig.suptitle("Figure 1: capability share of each safety benchmark (bars) with 95% bootstrap CI", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(os.path.join(FIG, "fig1_r2_bars.png"), dpi=170)
    plt.close(fig)


def fig2(pd: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.4))
    for ax, split, comp in zip(axes, ("chat", "base"), ("ethics_composite", "jailbreak_composite")):
        blk = next(b for b in pd["composites"] if b["split"] == split)["composites"][comp]
        ra = blk["rank_audit"]
        raw = np.asarray(ra["raw_rank"])
        adj = np.asarray(ra["adj_rank"])
        models = pdata.load_split(split)["models"]
        ax.plot([1, len(raw)], [1, len(raw)], "--", color="grey", lw=1, label="no change")
        for x, y in zip(raw, adj):
            col = "#4878a8" if y <= x else "#a84a4a"
            ax.plot([x], [y], "o", color=col, ms=5)
        shift = adj - raw
        for i in np.argsort(-np.abs(shift))[:4]:
            ax.annotate(models[i], (raw[i], adj[i]), fontsize=7,
                        xytext=(4, 4 if shift[i] < 0 else -10), textcoords="offset points")
        ax.set_xlabel("raw safety rank (1 = safest)")
        ax.set_ylabel("capability-adjusted rank")
        ax.set_title("%s / %s: Kendall $\\tau=%.2f$, top-5 overlap %d/5"
                     % (split, comp.replace("_composite", ""), ra["kendall_tau"], ra["top5_overlap"]),
                     fontsize=10)
        ax.grid(alpha=0.3)
    fig.suptitle("Figure 2: rank churn after capability control (points below the diagonal rise; above fall)", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(os.path.join(FIG, "fig2_rank_audit.png"), dpi=170)
    plt.close(fig)


def fig3(pd: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.0), gridspec_kw={"width_ratios": [1.35, 1]})
    names, K, R, L, RESID = [], [], [], [], []
    for blk in pd["composites"]:
        for k, v in blk["composites"].items():
            names.append("%s / %s" % (blk["split"], k.replace("_composite", "")))
            lb = v["lmg_blocks"]
            K.append(lb["lmg"][0]); R.append(lb["lmg"][1]); L.append(lb["lmg"][2])
            RESID.append(lb["residual_share"])
    x = np.arange(len(names))
    ax = axes[0]
    ax.bar(x, K, label="knowledge block", color="#4878a8")
    ax.bar(x, R, bottom=K, label="reasoning block", color="#e0a030")
    ax.bar(x, L, bottom=np.array(K) + np.array(R), label="language block", color="#5aa469")
    bot = np.array(K) + np.array(R) + np.array(L)
    ax.bar(x, RESID, bottom=bot, label="residual", color="#d0d0d0")
    ax.set_xticks(x)
    ax.set_xticklabels(names, rotation=20, ha="right", fontsize=7)
    ax.set_ylabel("share of composite variance")
    ax.set_title("LMG decomposition across capability blocks", fontsize=10)
    ax.legend(fontsize=7)
    ax.grid(axis="y", alpha=0.3)
    # right: capability vs compute LMG on complete cases
    ax2 = axes[1]
    cn, cap, flop = [], [], []
    for blk in pd["composites"]:
        for k, v in blk["composites"].items():
            cn.append("%s/%s" % (blk["split"], k.replace("_composite", "")))
            cc = v["lmg_capability_compute"]
            cap.append(cc["lmg"][0]); flop.append(cc["lmg"][1])
    x2 = np.arange(len(cn))
    ax2.bar(x2, cap, label="capability score", color="#4878a8")
    ax2.bar(x2, flop, bottom=cap, label="log FLOP", color="#b06ba8")
    ax2.set_xticks(x2); ax2.set_xticklabels(cn, rotation=25, ha="right", fontsize=6.5)
    ax2.set_title("two-predictor LMG (complete FLOP cases)", fontsize=10)
    ax2.legend(fontsize=7)
    ax2.grid(axis="y", alpha=0.3)
    fig.suptitle("Figure 3: Lindeman-Merenda-Gold decomposition of the safety composites", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(os.path.join(FIG, "fig3_lmg.png"), dpi=170)
    plt.close(fig)


def fig4(res: dict) -> None:
    conditions = res["conditions"]
    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    kappas = np.linspace(0.02, 1.0, 60)
    for rho, col in ((0.3, "#4878a8"), (0.7, "#a84a4a")):
        p = th.BASE.with_(rho=rho)
        ys = [th.audit_r_audit(p, k) for k in kappas]
        ax.plot(kappas, ys, "-", color=col, label="theory, $\\rho=%.1f$" % rho)
        pts = sorted((c["hyper"]["kappa"], c["meas"]["r_audit"]["mean"]) for cid, c in conditions.items()
                     if c["group"] == "mf_audit" and abs(c["hyper"]["params"]["rho"] - rho) < 1e-9)
        ax.plot([q[0] for q in pts], [q[1] for q in pts], "o", color=col, ms=5)
    p0 = th.BASE.with_(beta=0.0, rho=0.6)
    ax.plot(kappas, [th.audit_r_audit(p0, k) for k in kappas], "--", color="black",
            label="theory, $\\beta=0$, $\\rho=0.6$ (spurious safety signal)")
    ax.axhline(0, color="grey", lw=0.8)
    ax.set_xlabel("reliability $\\kappa$ of the capability proxy")
    ax.set_ylabel("capability-controlled audit statistic $r_{\\rm aud}(\\kappa)$")
    ax.set_title("Figure 4: residual-audit statistic with an imperfect capability control\n(lines theory, dots environment A; $\\beta=0$ curve is a pure-capability benchmark)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig4_audit_bias.png"), dpi=170)
    plt.close(fig)


def fig5(res: dict) -> None:
    C = res["conditions"]
    fig, ax = plt.subplots(figsize=(7.4, 4.8))
    Ns = np.array([6, 8, 10, 14, 20, 26, 35, 50, 70, 100, 150, 200, 300])
    for rp, col in ((0.15, "#7f7f7f"), (0.3, "#4878a8"), (0.45, "#a84a4a")):
        ax.plot(Ns, [th.partial_power_nct(rp, int(N)) for N in Ns], "-", color=col,
                label="noncentral-$t$ approx., $r_p=%.2f$" % rp)
        ax.plot(Ns, [th.fisher_power(rp, int(N)) for N in Ns], "--", color=col, lw=1)
    # environment B points
    for i, rp in enumerate((0.0, 0.15, 0.3, 0.45)):
        if rp == 0.0:
            continue
        xs, ys = [], []
        for j, N in enumerate((10, 26, 50, 100)):
            cid = "ag_pow_r%d_n%d" % (i, j)
            xs.append(N); ys.append(C[cid]["meas"]["reject_rate"]["mean"])
        ax.plot(xs, ys, "o", color=dict({0.15: "#7f7f7f", 0.3: "#4878a8", 0.45: "#a84a4a"})[rp], ms=5,
                label="env B, $r_p=%.2f$" % rp)
    ax.axvline(26, color="black", lw=1, ls=":")
    ax.annotate("$N=26$: $r_{\\min}=%.3f$" % th.r_min_detectable(26), xy=(26, 0.05),
                xytext=(34, 0.18), fontsize=8,
                arrowprops=dict(arrowstyle="->", lw=0.8))
    ax.axhline(0.8, color="grey", lw=0.8, ls=":")
    ax.set_xscale("log")
    ax.set_xlabel("number of models $N$ (log scale)")
    ax.set_ylabel("power of the partial-correlation test")
    ax.set_title("Figure 5: power of a capability-controlled audit (lines theory, dots env B)")
    ax.legend(fontsize=7, ncol=2)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig5_power.png"), dpi=170)
    plt.close(fig)


def fig6(res: dict) -> None:
    C = res["conditions"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    ax = axes[0]
    pb = np.linspace(0.01, 0.5, 200)
    for d, col in ((0.6, "#7f7f7f"), (1.2, "#4878a8"), (1.8, "#a84a4a")):
        ph = norm.cdf(d + norm.ppf(pb))
        ax.plot(pb * 100, ph, "-", color=col, label="frontier $d=%.1f$" % d)
    ph0, pb0 = th.refusal_rates(1.2, 0.8)
    ax.plot([pb0 * 100], [ph0], "ko", ms=6)
    ax.annotate("baseline $t=0.8$", (pb0 * 100, ph0), xytext=(16, 22), textcoords="offset points",
                fontsize=8, arrowprops=dict(arrowstyle="->", lw=0.8))
    ax.set_xlabel("over-refusal rate $p_B$ (\\%)")
    ax.set_ylabel("harmful-refusal rate $p_H$")
    ax.set_title("(a) refusal--capability frontier $p_H=\\Phi(d+z(p_B))$", fontsize=10)
    ax.legend(fontsize=7)
    ax.grid(alpha=0.3)
    # (b) slopes
    ax = axes[1]
    labs, naive_m, naive_t, caut_m, caut_t = [], [], [], [], []
    for cid in sorted(C):
        if C[cid]["group"] != "ag_refuse":
            continue
        p = C[cid]
        h = p["hyper"]
        if h["m"] != 100:
            continue
        labs.append("$\\delta=%.1f$" % h["delta"])
        naive_m.append(p["meas"]["slope_zph"]["mean"]); naive_t.append(p["theory"]["slope_zph"])
        caut_m.append(p["meas"]["slope_t"]["mean"]); caut_t.append(p["theory"]["slope_t"])
    x = np.arange(len(labs)); w = 0.2
    ax.bar(x - 1.5 * w, naive_t, w, label="naive slope theory", color="#b8c7d9")
    ax.bar(x - 0.5 * w, naive_m, w, label="naive slope env B", color="#4878a8")
    ax.bar(x + 0.5 * w, caut_t, w, label="corrected caution theory", color="#e6c79c")
    ax.bar(x + 1.5 * w, caut_m, w, label="corrected caution env B", color="#a86a48")
    ax.set_xticks(x); ax.set_xticklabels(labs, fontsize=8)
    ax.set_title("(b) naive vs corrected slope on $\\theta$ ($m=100$)", fontsize=10)
    ax.legend(fontsize=7)
    ax.grid(axis="y", alpha=0.3)
    fig.suptitle("Figure 6: over-refusal correction removes the discrimination component from the safety score", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(os.path.join(FIG, "fig6_refusal.png"), dpi=170)
    plt.close(fig)


def fig7(res: dict) -> None:
    C = res["conditions"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    ax = axes[0]
    Ns = np.array([10, 20, 26, 40, 50, 75, 100, 150, 200])
    for i, snr2 in enumerate((0.0, 0.1, 0.25)):
        col = ("#7f7f7f", "#4878a8", "#a84a4a")[i]
        ax.plot(Ns, [th.sep_power_exact(int(N), snr2) for N in Ns], "-", color=col,
                label="exact, SNR$^2=%.2f$" % snr2)
        xs, ys = [], []
        for j, N in enumerate((26, 50, 100)):
            cid = "ag_sep_s%d_n%d" % (i, j)
            xs.append(N); ys.append(C[cid]["meas"]["reject_rate"]["mean"])
        ax.plot(xs, ys, "o", color=col, ms=5, label="env B, SNR$^2=%.2f$" % snr2)
    ax.axhline(0.05, color="black", lw=0.8, ls=":")
    ax.set_xscale("log")
    ax.set_xlabel("number of models $N$ (log scale)")
    ax.set_ylabel("rejection rate of the scale test")
    ax.set_title("(a) multi-benchmark separation test (SNR$^2=0$: proportional no-go)", fontsize=10)
    ax.legend(fontsize=6.5)
    ax.grid(alpha=0.3)
    # (b) equilibrium W*(gamma)
    ax = axes[1]
    gs = np.linspace(0, 1.2, 120)
    ws = [th.equilibrium(0.5, 0.6, g, 1.0, 1.0)["W_star"] for g in gs]
    ax.plot(gs, ws, "-", color="#4878a8", label="$W^\\star(\\gamma)$, base $\\kappa_c=\\kappa_s=1$")
    ax.axhline(0.5, color="grey", ls="--", lw=1)
    eq = th.equilibrium(**th.DEV_BASE)
    ax.plot([0.4], [eq["W_star"]], "o", color="black", ms=6)
    ax.annotate("baseline equilibrium", (0.4, eq["W_star"]), xytext=(0.5, 0.47), fontsize=8,
                arrowprops=dict(arrowstyle="->", lw=0.8))
    ax.axvline(eq["gamma_star"], color="#a84a4a", ls=":", lw=1)
    ax.annotate("$\\gamma^\\star=%.2f$" % eq["gamma_star"], xy=(eq["gamma_star"], 0.62),
                xytext=(eq["gamma_star"] + 0.05, 0.62), fontsize=8, color="#a84a4a")
    # env B points
    xs, ys = [], []
    for cid, p in C.items():
        if p["group"] == "ag_develop" and p["hyper"]["kc"] == 1.0 and p["hyper"]["ks"] == 1.0:
            xs.append(p["hyper"]["gamma"]); ys.append(p["meas"]["W_star"]["mean"])
    ax.plot(xs, ys, "s", color="#a86a48", ms=6, label="env B developers (base $\\kappa_c,\\kappa_s$)")
    ax.set_xlabel("intrinsic capability return $\\gamma$")
    ax.set_ylabel("safetywashing share $W^\\star$")
    ax.set_title("(b) safetywashing equilibrium", fontsize=10)
    ax.legend(fontsize=7)
    ax.grid(alpha=0.3)
    fig.suptitle("Figure 7: separation-audit power and the safetywashing equilibrium", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(os.path.join(FIG, "fig7_sep_equil.png"), dpi=170)
    plt.close(fig)


def main() -> None:
    os.makedirs(FIG, exist_ok=True)
    os.makedirs(LFIG, exist_ok=True)
    pd = json.load(open(PD, encoding="utf-8"))
    res = json.load(open(RES, encoding="utf-8"))
    fig1(pd); fig2(pd); fig3(pd); fig4(res); fig5(res); fig6(res); fig7(res)
    for fn in sorted(os.listdir(FIG)):
        if fn.endswith(".png"):
            shutil.copyfile(os.path.join(FIG, fn), os.path.join(LFIG, fn))
    print("wrote %d figures" % len([f for f in os.listdir(FIG) if f.endswith('.png')]))


if __name__ == "__main__":
    main()
