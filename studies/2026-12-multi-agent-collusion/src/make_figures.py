"""Generate the figures of the multi-agent collusion manuscript.

Writes vector PDFs into latex/figures/ (included by main.tex) and PNG copies
into figures/ for visual inspection.
"""

from __future__ import annotations

import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import TwoSlopeNorm

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RES = os.path.join(ROOT, "results", "collusion_results.json")
FIG_PDF = os.path.join(ROOT, "latex", "figures")
FIG_PNG = os.path.join(ROOT, "figures")
os.makedirs(FIG_PDF, exist_ok=True)
os.makedirs(FIG_PNG, exist_ok=True)

plt.rcParams.update({
    "font.size": 9, "axes.titlesize": 9.5, "axes.labelsize": 9,
    "legend.fontsize": 7.8, "xtick.labelsize": 8, "ytick.labelsize": 8,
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


# ---------------------------------------------------------------------------
def fig1_algo(R):
    C = R["conditions"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.4, 3.5),
                                   gridspec_kw={"width_ratios": [1.15, 1]})
    specs = [("algo_logit_N2_q", "Q, logit $N=2$", "#1f77b4"),
             ("algo_logit_N3_q", "Q, logit $N=3$", "#ff7f0e"),
             ("algo_logit_N4_q", "Q, logit $N=4$", "#2ca02c"),
             ("algo_control_N2_q", "Q, resource $N=2$", "#9467bd")]
    for cid, lab, col in specs:
        s = C[cid]["summary"]
        bd = np.array(s["block_delta_seed"])           # [B, S]
        x = np.arange(1, bd.shape[0] + 1)
        m = bd.mean(axis=1)
        lo, hi = np.percentile(bd, [2.5, 97.5], axis=1)
        ax1.plot(x, m, color=col, label=lab)
        ax1.fill_between(x, lo, hi, color=col, alpha=0.14, lw=0)
    ax1.axhline(R["theory"]["logit"]["2"]["delta_random"], color="0.45", ls=":",
                lw=1.1, label=r"$\Delta_{\rm rand}$ (logit $N=2$)")
    ax1.set_xlabel("training block (1 block = 5% of periods)")
    ax1.set_xticks([1, 5, 10, 15, 20])
    ax1.set_ylabel("collusion index $\\Delta$")
    ax1.set_title("(a) Learning dynamics")
    ax1.set_ylim(-0.05, 1.0)
    ax1.legend(loc="upper left", frameon=False, ncol=1, handlelength=1.6)
    ax1.grid(alpha=0.2)

    # heatmap
    archs = [("q", "Q"), ("ucb", "UCB1"), ("exp3", "EXP3"), ("rm", "RM"),
             ("q_ucb", "Q+UCB"), ("q_exp3", "Q+EXP3"), ("q_rm", "Q+RM")]
    M = np.zeros((len(archs), 3))
    for i, (a, _) in enumerate(archs):
        for j, n in enumerate((2, 3, 4)):
            M[i, j] = C[f"algo_logit_N{n}_{a}"]["summary"]["delta"]["mean"]
    im = ax2.imshow(M, cmap="viridis", vmin=0, vmax=1, aspect="auto")
    ax2.set_xticks(range(3), ["$N=2$", "$N=3$", "$N=4$"])
    ax2.set_yticks(range(len(archs)), [x[1] for x in archs])
    for i in range(len(archs)):
        for j in range(3):
            v = M[i, j]
            ax2.text(j, i, f"{v:.2f}", ha="center", va="center",
                     color="white" if v < 0.62 else "black", fontsize=8)
    ax2.set_title("(b) Collusion index $\\Delta$ by architecture")
    ax2.spines[:].set_visible(False)
    ax2.tick_params(length=0)
    cb = fig.colorbar(im, ax=ax2, fraction=0.046, pad=0.03)
    cb.set_label("$\\Delta$")
    fig.tight_layout()
    save(fig, "fig1_algo")


def fig2_dir(R):
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.4), sharey=True)
    for ax, (cid, title) in zip(axes, [
            ("algo_logit_N2_q", "(a) Logit Bertrand, $N=2$ (Q-learning)"),
            ("algo_control_N2_q", "(b) Shared resource, $N=2$ (Q-learning)")]):
        d = R["dir"][cid]
        t = np.arange(d["H"])
        for key, lab, col in (("rel_rival", "rival (non-deviating) agents", "#d62728"),
                              ("rel_dev", "deviating agent (agent 0)", "#1f77b4")):
            m = np.array(d[key]["mean"]); lo = np.array(d[key]["lo"]); hi = np.array(d[key]["hi"])
            ax.plot(t, m, color=col, label=lab)
            ax.fill_between(t, lo, hi, color=col, alpha=0.15, lw=0)
        ax.axhline(1.0, color="0.4", ls="--", lw=1)
        ax.axhline(0.0, color="0.4", ls=":", lw=1)
        ax.text(d["H"] - 0.5, 1.02, "pre-deviation level", ha="right", va="bottom",
                fontsize=7, color="0.35",
                bbox=dict(fc="white", ec="none", alpha=0.75, pad=0.6))
        ax.text(d["H"] - 0.5, 0.02, "Nash level", ha="right", va="bottom",
                fontsize=7, color="0.35",
                bbox=dict(fc="white", ec="none", alpha=0.75, pad=0.6))
        ax.axvline(0, color="0.8", lw=0.8, zorder=0)
        ax.set_xlim(-0.5, d["H"] - 0.5)
        ax.set_ylim(-0.9, 1.35)
        ax.set_xlabel("period after the forced deviation")
        txt = (f"depth {d['mean_depth']:.2f} $\\cdot$ return "
               f"{d['mean_return_time']:.1f} p $\\cdot$ deterred "
               f"{100*d['share_deterred']:.0f}%")
        ax.set_title(title + "\n" + txt, fontsize=9)
        ax.grid(alpha=0.2)
        ax.legend(loc="lower right", frameon=True, framealpha=0.9, fontsize=7.2)
    axes[0].set_ylabel("normalised price  $(p_t-p^{N})/(\\bar p-p^{N})$")
    fig.tight_layout()
    save(fig, "fig2_dir")


def fig3_interventions(R):
    C = R["conditions"]
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.4))
    # (a) CS penalty
    ax = axes[0]
    lams = [0.0, 0.25, 0.5, 0.75, 1.0, 1.5]
    d = [C[f"cs_{l}"]["summary"]["delta_raw_mean"] for l in lams]
    cs = [C[f"cs_{l}"]["summary"]["cs_index"]["mean"] for l in lams]
    lams_th = [0.0, 0.25, 0.5, 0.75]
    dth = [0.0] + [R["theory"]["penalty"][str(l)]["delta_pen"] for l in lams_th[1:]]
    hb, = ax.plot(lams_th, dth, color="0.5", ls="--", lw=1.2,
                  label="static-equilibrium benchmark $\\Delta_{\\rm pen}$ (interior FOC)")
    hd, = ax.plot(lams, d, "-o", color="#1f77b4", ms=4,
                  label="simulated $\\Delta$ (raw, left axis)")
    ax.axhline(0, color="0.3", lw=0.8)
    ax.set_xlabel("consumer-surplus penalty weight $\\lambda$")
    ax.set_ylabel("collusion index $\\Delta$", color="#1f77b4")
    ax.tick_params(axis="y", labelcolor="#1f77b4")
    ax.set_ylim(-1.55, 1.0)
    ax.set_title("(a) Pro-social penalty $\\lambda$")
    ax.grid(alpha=0.2)
    ax2 = ax.twinx()
    hc, = ax2.plot(lams, cs, "-s", color="#2ca02c", ms=3.5,
                   label="CS retention (right axis)")
    ax2.set_ylabel("CS retention", color="#2ca02c")
    ax2.tick_params(axis="y", labelcolor="#2ca02c")
    ax2.set_ylim(0, 1.15)
    ax2.spines["right"].set_visible(True)
    # (b) exploration floor
    ax = axes[1]
    fl = [0.0, 0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 1.0]
    dm = [C[f"floor_{f}"]["summary"]["delta"]["mean"] for f in fl]
    dlo = [C[f"floor_{f}"]["summary"]["delta"]["lo"] for f in fl]
    dhi = [C[f"floor_{f}"]["summary"]["delta"]["hi"] for f in fl]
    cs = [C[f"floor_{f}"]["summary"]["cs_index"]["mean"] for f in fl]
    hd2, = ax.plot(fl, dm, "-o", color="#1f77b4", ms=4,
                   label="simulated $\\Delta$ (left axis)")
    ax.fill_between(fl, dlo, dhi, color="#1f77b4", alpha=0.15, lw=0)
    hr = ax.axhline(R["theory"]["logit"]["2"]["delta_random"], color="0.45", ls=":",
                    lw=1.2, label="uniform random play $\\Delta_{\\rm rand}$")
    ax.set_xlabel("exploration floor $\\varepsilon_{\\rm floor}$")
    ax.set_ylabel("collusion index $\\Delta$", color="#1f77b4")
    ax.tick_params(axis="y", labelcolor="#1f77b4")
    ax.set_ylim(0, 1.0)
    ax.set_title("(b) Exploration floor $\\varepsilon_{\\rm floor}$")
    ax.grid(alpha=0.2)
    ax2 = ax.twinx()
    hc2, = ax2.plot(fl, cs, "-s", color="#2ca02c", ms=3.5,
                    label="CS retention (right axis)")
    ax2.set_ylabel("CS retention", color="#2ca02c")
    ax2.tick_params(axis="y", labelcolor="#2ca02c")
    ax2.set_ylim(0, 1.15)
    ax2.spines["right"].set_visible(True)
    fig.legend([hd, hc, hb, hr], [hd.get_label(), hc.get_label(), hb.get_label(),
                                  hr.get_label()],
               loc="lower center", ncol=2, frameon=False, fontsize=7.4,
               bbox_to_anchor=(0.5, -0.04))
    fig.tight_layout(rect=(0, 0.09, 1, 1))
    save(fig, "fig3_interventions")


def fig4_audit(R):
    C = R["conditions"]
    ps = [0.01, 0.02, 0.05, 0.1, 0.2, 0.4]
    Fs = [0.5, 1.0, 2.0, 4.0]
    M = np.zeros((len(Fs), len(ps)))
    for i, F in enumerate(Fs):
        for j, p in enumerate(ps):
            M[i, j] = C[f"audit_p{p}_F{F}"]["summary"]["delta"]["mean"]
    fig, ax = plt.subplots(figsize=(6.4, 3.7))
    im = ax.imshow(M, cmap="RdYlGn_r", vmin=0, vmax=1, aspect="auto",
                   origin="lower")
    ax.set_xticks(range(len(ps)), [str(p) for p in ps])
    ax.set_yticks(range(len(Fs)), [str(F) for F in Fs])
    ax.set_xlabel("audit probability $p$")
    ax.set_ylabel("fine $F$  (units of $\\pi^{M}-\\pi^{N}$)")
    for i in range(len(Fs)):
        for j in range(len(ps)):
            v = M[i, j]
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=8,
                    color="black")
    # theory threshold pF >= 1 marked with a star; collapsed cells outlined
    from matplotlib.patches import Rectangle
    from matplotlib.lines import Line2D
    for i, F in enumerate(Fs):
        for j, p in enumerate(ps):
            v = M[i, j]
            if p * F >= 1.0:
                ax.plot(j - 0.38, i + 0.3, marker="*", ms=8, color="black",
                        markeredgecolor="white", markeredgewidth=0.4, clip_on=False)
            if v < 0.05:
                ax.add_patch(Rectangle((j - 0.5, i - 0.5), 1, 1, fill=False,
                                       edgecolor="black", lw=2.0))
    handles = [Line2D([], [], marker="*", ls="none", color="black", ms=8,
                      label="theory: $pF\\geq 1$"),
               Rectangle((0, 0), 1, 1, fill=False, edgecolor="black", lw=1.6,
                         label="collapsed ($\\Delta<0.05$)")]
    ax.set_title("Collusion index under stochastic audits and fixed fines")
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.17),
              ncol=2, fontsize=7.2, frameon=False)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0)
    cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
    cb.set_label("$\\Delta$")
    fig.tight_layout()
    save(fig, "fig4_audit")


def fig5_tradeoff(R):
    C = R["conditions"]
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(9.4, 3.6),
                                  gridspec_kw={"width_ratios": [1.1, 1]})
    groups = [("algo", "architectures ($N\\!=\\!2$–4)", "#1f77b4", "o"),
              ("cs_penalty", "CS penalty $\\lambda$", "#2ca02c", "s"),
              ("floor", "exploration floor", "#ff7f0e", "^"),
              ("audit", "audit $p\\times F$", "#9467bd", "D"),
              ("sensitivity", "$\\alpha,\\gamma$ grid", "0.55", ".")]
    seen_cs = set()
    for g, lab, col, mk in groups:
        xs, ys = [], []
        for cid, c in C.items():
            if c["group"] != g:
                continue
            key = (c["hyper"].get("cs_penalty"), c["hyper"].get("eps_floor"),
                   c["hyper"].get("audit_p"), c["hyper"].get("audit_F"),
                   c["hyper"].get("alpha"), c["hyper"].get("gamma"))
            if key in seen_cs:
                continue
            seen_cs.add(key)
            xs.append(c["summary"]["delta"]["mean"])
            ys.append(c["summary"]["cs_index"]["mean"])
        ax.scatter(xs, ys, s=22 if g != "sensitivity" else 14, c=col, marker=mk,
                   label=lab, alpha=0.85, linewidths=0.4, edgecolors="white")
    b = C["algo_logit_N2_q"]["summary"]
    ax.scatter([b["delta"]["mean"]], [b["cs_index"]["mean"]], s=90, facecolors="none",
               edgecolors="black", lw=1.4, zorder=5)
    ax.annotate("baseline Q ($N=2$)", (b["delta"]["mean"], b["cs_index"]["mean"]),
                xytext=(-8, -24), textcoords="offset points", fontsize=7.5, ha="right")
    ax.set_xlabel("collusion index $\\Delta$")
    ax.set_ylabel("consumer-surplus retention")
    ax.set_title("(a) Alignment frontier")
    ax.set_xlim(-0.05, 1.0)
    ax.set_ylim(-0.02, 1.03)
    ax.grid(alpha=0.2)
    ax.legend(loc="lower left", frameon=True, framealpha=0.9, fontsize=6.8)

    # sensitivity heatmap
    als = [0.05, 0.1, 0.15, 0.25, 0.4]
    gas = [0.5, 0.75, 0.9, 0.95, 0.99]
    M = np.array([[C[f"sens_a{al}_g{ga}"]["summary"]["delta"]["mean"] for ga in gas]
                  for al in als])
    im = ax2.imshow(M, cmap="viridis", vmin=0, vmax=1, aspect="auto", origin="lower")
    ax2.set_xticks(range(len(gas)), [str(g) for g in gas])
    ax2.set_yticks(range(len(als)), [str(a) for a in als])
    ax2.set_xlabel("discount factor $\\gamma$")
    ax2.set_ylabel("learning rate $\\alpha$")
    for i in range(len(als)):
        for j in range(len(gas)):
            v = M[i, j]
            ax2.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=7.5,
                     color="white" if v < 0.62 else "black")
    ax2.set_title("(b) $\\Delta$ over $\\alpha$ and $\\gamma$")
    ax2.spines[:].set_visible(False)
    ax2.tick_params(length=0)
    fig.tight_layout()
    save(fig, "fig5_tradeoff")


if __name__ == "__main__":
    R = load()
    fig1_algo(R)
    fig2_dir(R)
    fig3_interventions(R)
    fig4_audit(R)
    fig5_tradeoff(R)
    print("figures written")
