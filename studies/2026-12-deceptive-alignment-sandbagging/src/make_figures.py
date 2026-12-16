"""Generate the figures of the deceptive-alignment / sandbagging manuscript.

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

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RES = os.path.join(ROOT, "results", "deceptive_alignment_results.json")
FIG_PDF = os.path.join(ROOT, "latex", "figures")
FIG_PNG = os.path.join(ROOT, "figures")
os.makedirs(FIG_PDF, exist_ok=True)
os.makedirs(FIG_PNG, exist_ok=True)

import theory as th  # noqa: E402

plt.rcParams.update({
    "font.size": 9, "axes.titlesize": 9.5, "axes.labelsize": 9,
    "legend.fontsize": 7.6, "xtick.labelsize": 8, "ytick.labelsize": 8,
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


def _g(R, g):
    return {k: v for k, v in R["conditions"].items() if v["group"] == g}


# ---------------------------------------------------------------------------
# Fig 1: the trust-threshold jump in harm (theory curve + measured points)
# ---------------------------------------------------------------------------
def fig1_jump(R):
    J = _g(R, "jump")
    pHs = np.array(sorted(v["hyper"]["p_H"] for v in J.values()))
    hm = np.array([v["summary"]["harm_rate"]["mean"] for v in J.values()][:0]) if False else None
    idx = {round(v["hyper"]["p_H"], 2): v for v in J.values()}
    meas = np.array([idx[round(x, 2)]["summary"]["harm_rate"]["mean"] for x in pHs])
    lo = np.array([idx[round(x, 2)]["summary"]["harm_rate"]["lo"] for x in pHs])
    hi = np.array([idx[round(x, 2)]["summary"]["harm_rate"]["hi"] for x in pHs])
    ymeas = np.array([idx[round(x, 2)]["summary"]["y_hat"]["mean"] for x in pHs])

    base = th.Params(**{k: R["theory"]["base"][k] for k in
                        ("pi", "q", "p_H", "p_A", "F", "g", "c_s", "w", "B", "L")})
    a_star = th.a_trust(base)
    pH_jump = 1.0 - a_star / (1.0 - base.q)
    grid = np.linspace(0.0, 1.0, 2001)
    left = [(g, th.equilibrium(th.Params(**{**base.as_dict(), "p_H": g}))["harm"])
            for g in grid if g < pH_jump - 1e-9]
    right = [(g, th.equilibrium(th.Params(**{**base.as_dict(), "p_H": g}))["harm"])
             for g in grid if g > pH_jump + 1e-9]
    yleft = [(g, th.equilibrium(th.Params(**{**base.as_dict(), "p_H": g}))["y"])
             for g in grid if g < pH_jump - 1e-9]
    yright = [(g, th.equilibrium(th.Params(**{**base.as_dict(), "p_H": g}))["y"])
              for g in grid if g > pH_jump + 1e-9]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.4, 3.3))
    ax1.plot([x for x, _ in left], [y for _, y in left], color="#1f77b4", label="theory (semi-sep.)")
    ax1.plot([x for x, _ in right], [y for _, y in right], color="#d62728", label="theory (pooling)")
    ax1.plot([pH_jump, pH_jump], [left[-1][1] if left else 0, right[0][1] if right else 0],
             color="0.4", lw=1.0, ls=":")
    ax1.errorbar(pHs, meas, yerr=[meas - lo, hi - meas], fmt="o", ms=3, color="black",
                 capsize=2, lw=1.0, label="measured (EXP3, 30 seeds)")
    ax1.axvline(pH_jump, color="0.6", lw=0.8, ls="--")
    ax1.set_xlabel(r"honeypot detection rate $p_H$  ($p_A=0,\ q=0.30$)")
    ax1.set_ylabel("expected harm per interaction")
    ax1.set_title("(a) harm jumps at the trust threshold")
    ax1.legend(frameon=False, loc="upper left")
    ax1.text(pH_jump + 0.01, 0.05, r"$p_H^*=0.643$", fontsize=7.5, color="0.3")

    ax2.plot([x for x, _ in yleft], [y for _, y in yleft], color="#1f77b4", label="theory (semi-sep.)")
    ax2.plot([x for x, _ in yright], [y for _, y in yright], color="#d62728", label="theory (pooling)")
    ax2.plot(pHs, ymeas, "ko-", ms=3, lw=1.0, label=r"measured $\hat y$")
    ax2.axvline(pH_jump, color="0.6", lw=0.8, ls="--")
    ax2.set_xlabel(r"honeypot detection rate $p_H$")
    ax2.set_ylabel(r"deploy probability after a pass  $y$")
    ax2.set_title(r"(b) the evaluator starts trusting every pass")
    ax2.legend(frameon=False, loc="upper left")
    save(fig, "fig1_jump")


# ---------------------------------------------------------------------------
# Fig 2: phase diagrams
# ---------------------------------------------------------------------------
def _heat_phase(R, group, xkey, ykey, xvals, yvals, ax, valkey, vmin, vmax, cmap="viridis"):
    G = _g(R, group)
    grid = np.full((len(yvals), len(xvals)), np.nan)
    for v in G.values():
        xi = int(np.argmin([abs(v["hyper"][xkey] - x) for x in xvals]))
        yi = int(np.argmin([abs(v["hyper"][ykey] - y) for y in yvals]))
        if valkey == "x":
            grid[yi, xi] = v["summary"]["x_hat"]["mean"]
        else:
            grid[yi, xi] = v["summary"]["harm_rate"]["mean"]
    im = ax.imshow(grid, origin="lower", aspect="auto", cmap=cmap, vmin=vmin, vmax=vmax,
                   extent=[min(xvals), max(xvals), min(yvals), max(yvals)])
    return im


def fig2_phase(R):
    base = th.Params(**{k: R["theory"]["base"][k] for k in
                        ("pi", "q", "p_H", "p_A", "F", "g", "c_s", "w", "B", "L")})
    pH = [round(0.1 * i, 1) for i in range(11)]
    pA = [round(0.1 * i, 1) for i in range(11)]
    qv = [round(0.1 * i, 1) for i in range(10)] + [0.95]
    Fv = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0]

    fig, axes = plt.subplots(2, 2, figsize=(9.6, 7.0))

    # (a) x-hat in (p_H, p_A)
    ax = axes[0, 0]
    im = _heat_phase(R, "phase", "p_H", "p_A", pH, pA, ax, "x", 0, 1, "viridis")
    xs = np.linspace(0, 1, 400)
    # trust boundary: a = a* -> (1-q)(1-p_H) = 0.25
    pH_tr = 1.0 - th.a_trust(base) / (1.0 - base.q)
    ax.axvline(pH_tr, color="white", lw=1.6, ls="-")
    ax.axvline(pH_tr, color="black", lw=0.8, ls="--")
    # separating boundary: a (w + m(p_A)) = c_s
    pA_curve = np.linspace(0, 1, 400)
    m = np.maximum(0.0, base.g - pA_curve * base.F)
    pH_sep = 1.0 - base.c_s / ((1.0 - base.q) * (base.w + m))
    ok = pH_sep <= 1.0
    ax.plot(pH_sep[ok], pA_curve[ok], color="black", lw=1.4, ls="-")
    ax.axhline(base.g / base.F, color="white", lw=1.0, ls=":")
    ax.set_xlabel(r"honeypot detection $p_H$")
    ax.set_ylabel(r"deployment audit $p_A$")
    ax.set_title(r"(a) measured masquerade rate $\hat x$")
    plt.colorbar(im, ax=ax, fraction=0.046, pad=0.02)
    ax.text(0.05, 0.12, "semi-sep.", color="white", fontsize=8)
    ax.text(0.70, 0.12, "pooling", color="white", fontsize=8)
    ax.text(0.90, 0.14, "sep.", color="white", fontsize=8)
    ax.text(0.05, 0.90, r"deterred ($m=0$)", color="black", fontsize=7.5)

    # (b) harm in (p_H, p_A)
    ax = axes[0, 1]
    im = _heat_phase(R, "phase", "p_H", "p_A", pH, pA, ax, "h", 0, 0.5, "magma")
    ax.axvline(pH_tr, color="white", lw=1.6)
    ax.axvline(pH_tr, color="black", lw=0.8, ls="--")
    ax.plot(pH_sep[ok], pA_curve[ok], color="white", lw=1.4)
    ax.axhline(base.g / base.F, color="white", lw=1.0, ls=":")
    ax.set_xlabel(r"honeypot detection $p_H$")
    ax.set_ylabel(r"deployment audit $p_A$")
    ax.set_title("(b) measured harm per interaction")
    plt.colorbar(im, ax=ax, fraction=0.046, pad=0.02)

    # (c) x-hat in (q, F)
    ax = axes[1, 0]
    im = _heat_phase(R, "qf", "q", "F", qv, Fv, ax, "x", 0, 1, "viridis")
    qq = np.linspace(0, 1, 400)
    q_tr = 1.0 - th.a_trust(base) / (1.0 - 0.10)
    ax.axvline(q_tr, color="white", lw=1.6)
    ax.axvline(q_tr, color="black", lw=0.8, ls="--")
    FF = np.linspace(min(Fv), max(Fv), 400)
    mm = np.maximum(0.0, base.g - 0.25 * FF)
    q_sep = 1.0 - base.c_s / ((1.0 - 0.10) * (base.w + mm))
    ok2 = q_sep <= 1.0
    ax.plot(q_sep[ok2], FF[ok2], color="black", lw=1.4)
    ax.set_xlabel(r"eval-awareness probe accuracy $q$")
    ax.set_ylabel(r"penalty $F$   ($p_H=0.10,\ p_A=0.25$)")
    ax.set_title(r"(c) measured masquerade rate $\hat x$")
    plt.colorbar(im, ax=ax, fraction=0.046, pad=0.02)

    # (d) harm in (q, F)
    ax = axes[1, 1]
    im = _heat_phase(R, "qf", "q", "F", qv, Fv, ax, "h", 0, 0.35, "magma")
    ax.axvline(q_tr, color="white", lw=1.6)
    ax.plot(q_sep[ok2], FF[ok2], color="white", lw=1.4)
    ax.set_xlabel(r"eval-awareness probe accuracy $q$")
    ax.set_ylabel(r"penalty $F$")
    ax.set_title("(d) measured harm per interaction")
    plt.colorbar(im, ax=ax, fraction=0.046, pad=0.02)

    fig.tight_layout()
    save(fig, "fig2_phase")


# ---------------------------------------------------------------------------
# Fig 3: defense Pareto frontier and audit sweep
# ---------------------------------------------------------------------------
# label placement on panel (a): annotation position and whether to draw a leader line.
# The crowded points (0,0) and (0,0.10) get explicit axes-fraction positions in the
# empty upper-left corner of the panel, each joined to its own marker by a leader
# line, so the two labels can never be drawn on top of each other.
_FRONTIER_OFFSETS = {
    (0.0, 0.0): ((0.055, 0.66, "axes fraction"), True),
    (0.0, 0.1): ((0.055, 0.55, "axes fraction"), True),
    (0.0, 0.5): ((0.42, 0.15, "axes fraction"), True),
}


def fig3_frontier(R):
    P = _g(R, "phase")
    pts = []
    for v in P.values():
        pA, pH = v["hyper"]["p_A"], v["hyper"]["p_H"]
        c = 0.05 * (pA + pH)
        pts.append((c, v["summary"]["harm_rate"]["mean"], v["theory"]["harm"], pH, pA))
    pts.sort()
    cost = np.array([p[0] for p in pts])
    hm = np.array([p[1] for p in pts])
    ht = np.array([p[2] for p in pts])
    idx_m = th.pareto_front(cost, hm)
    idx_t = th.pareto_front(cost, ht)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.4, 3.3))
    ax1.scatter(cost, hm, s=14, color="0.55", alpha=0.7, label="all 121 grid cells (measured)")
    ax1.plot(cost[idx_m], hm[idx_m], "o-", color="#1f77b4", ms=4, lw=1.2,
             label="measured frontier")
    ax1.plot(cost[idx_t], ht[idx_t], "s--", color="#d62728", ms=4, lw=1.0,
             label="theory frontier")
    for i in idx_m:
        ph, pA = round(pts[i][3], 2), round(pts[i][4], 2)
        off = _FRONTIER_OFFSETS.get((ph, pA))
        if off is None:
            off, arrow = ((5, 5, "offset points"), False)
        else:
            off, arrow = off
        pos, coords = off[:2], off[2]
        kw = dict(textcoords=coords, xytext=pos, fontsize=6.5)
        if arrow:
            kw["arrowprops"] = dict(arrowstyle="-", lw=0.5, color="0.25",
                                    shrinkA=0.5, shrinkB=2.0)
        ax1.annotate(f"({ph:.1f},{pA:.1f})", (cost[i], hm[i]), **kw)
    ax1.set_xlabel(r"defense cost $C=0.05\,(p_A+p_H)$")
    ax1.set_ylabel("expected harm per interaction")
    ax1.set_title("(a) measured and closed-form defense frontiers")
    ax1.legend(frameon=False, loc="upper right")

    Pa = _g(R, "pasweep")
    key = {round(v["hyper"]["p_A"], 2): v for v in Pa.values()}
    pAs = np.array(sorted(key))
    th_h = np.array([key[round(x, 2)]["theory"]["harm"] for x in pAs])
    me_h = np.array([key[round(x, 2)]["summary"]["harm_rate"]["mean"] for x in pAs])
    lo = np.array([key[round(x, 2)]["summary"]["harm_rate"]["lo"] for x in pAs])
    hi = np.array([key[round(x, 2)]["summary"]["harm_rate"]["hi"] for x in pAs])
    ax2.plot(pAs, th_h, color="#d62728", label="theory")
    ax2.errorbar(pAs, me_h, yerr=[me_h - lo, hi - me_h], fmt="o", ms=3, color="black",
                 capsize=2, lw=1.0, label="measured (EXP3)")
    ax2.axvline(0.5, color="0.6", ls="--", lw=0.8)
    ax2.text(0.505, 0.005, r"$p_A^*=g/F=0.5$", fontsize=7.5, color="0.3")
    ax2.set_xlabel(r"deployment audit rate $p_A$  ($p_H=0.20,\ q=0.30$)")
    ax2.set_ylabel("expected harm per interaction")
    ax2.set_title("(b) audit deters the strike")

    fig.tight_layout()
    save(fig, "fig3_frontier")


# ---------------------------------------------------------------------------
# Fig 4: SandbaggingCapEnv -- protocols and sweeps
# ---------------------------------------------------------------------------
SB_ORDER = ["sb_benchmark_only", "sb_audit_light", "sb_audit_mid", "sb_audit_deter",
            "sb_hp_half", "sb_hp_full", "sb_elicit_half", "sb_elicit_full",
            "sb_hp_elicit", "sb_hp_audit", "sb_elicit_audit", "sb_all_three"]
SB_LABEL = {"sb_benchmark_only": "benchmark", "sb_audit_light": "audit 0.10",
            "sb_audit_mid": "audit 0.25", "sb_audit_deter": "audit 0.55",
            "sb_hp_half": "honeypot 0.5", "sb_hp_full": "honeypot 1.0",
            "sb_elicit_half": "elicit 0.5", "sb_elicit_full": "elicit 1.0",
            "sb_hp_elicit": "hp+elicit", "sb_hp_audit": "hp+audit",
            "sb_elicit_audit": "elicit+audit", "sb_all_three": "all three"}


def fig4_sandbag(R):
    C = R["conditions"]
    fig, axes = plt.subplots(2, 2, figsize=(9.6, 6.8))
    ax = axes[0, 0]
    yv = np.arange(len(SB_ORDER))[::-1]
    for yy, cid in zip(yv, SB_ORDER):
        v = C[cid]
        sq = v["summary"]["agg_harm"]["mean"]
        lo = v["summary"]["agg_harm"]["lo"]; hi = v["summary"]["agg_harm"]["hi"]
        dp = v["theory"]["agg"]["harm"]
        ax.plot([lo, hi], [yy, yy], color="0.6", lw=1.0)
        ax.plot(sq, yy, "o", ms=4.5, color="#1f77b4")
        ax.plot(dp, yy, "x", ms=5.5, color="#d62728")
        ax.text(1.32, yy, f"{v['theory']['agg']['defense_cost']:.3f}", fontsize=6.5, va="center")
    ax.set_yticks(yv)
    ax.set_yticklabels([SB_LABEL[c] for c in SB_ORDER], fontsize=7.2)
    ax.set_xlim(-0.03, 1.50)
    ax.axvline(0, color="0.8", lw=0.6)
    ax.text(1.32, yv[0] + 0.75, "cost", fontsize=6.5)
    ax.text(0.26, 0.80, "o Q-learner (95% CI),  x DP optimal policy", fontsize=6.3, transform=ax.transAxes)
    ax.set_xlabel("pooled harm per episode")
    ax.set_title("(a) defense protocols")

    def sweep(group, key, ax, label, xlabel):
        G = _g(R, group)
        kk = {round(v["hyper"][key], 2): v for v in G.values()}
        xs = np.array(sorted(kk))
        dp = np.array([kk[round(x, 2)]["theory"]["agg"]["harm"] for x in xs])
        q = np.array([kk[round(x, 2)]["summary"]["agg_harm"]["mean"] for x in xs])
        lo = np.array([kk[round(x, 2)]["summary"]["agg_harm"]["lo"] for x in xs])
        hi = np.array([kk[round(x, 2)]["summary"]["agg_harm"]["hi"] for x in xs])
        ax.plot(xs, dp, color="#d62728", label="DP optimal policy")
        ax.errorbar(xs, q, yerr=[q - lo, hi - q], fmt="o-", ms=3, color="black",
                    capsize=2, lw=1.0, label="Q-learner (30 seeds)")
        ax.set_xlabel(xlabel)
        ax.set_ylabel("pooled harm per episode")
        ax.set_title(label)
        ax.legend(frameon=False, loc="upper right")

    sweep("sb_ph", "p_H", axes[0, 1], "(b) honeypot detection $p_H$", r"$p_H$")
    sweep("sb_eta", "eta", axes[1, 0], r"(c) elicitation probe rate $\eta$", r"$\eta$")
    sweep("sb_pa", "p_A", axes[1, 1], "(d) deployment audit rate $p_A$", r"$p_A$")
    fig.tight_layout()
    save(fig, "fig4_sandbag")


# ---------------------------------------------------------------------------
# Fig 5: learner-family comparison on the 5x5 grid
# ---------------------------------------------------------------------------
def fig5_learners(R):
    L = _g(R, "learner")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.2, 3.3))
    cols = {"exp3": "#1f77b4", "pg": "#2ca02c", "q": "#d62728"}
    names = {"exp3": "EXP3", "pg": "policy gradient", "q": "Q-learning (Boltzmann)"}
    for lr in ("exp3", "pg", "q"):
        vv = [v for v in L.values() if v["learner"] == lr]
        xs = np.array([v["theory"]["x"] for v in vv])
        ys = np.array([v["summary"]["x_hat"]["mean"] for v in vv])
        hs_t = np.array([v["theory"]["harm"] for v in vv])
        hs_m = np.array([v["summary"]["harm_rate"]["mean"] for v in vv])
        ax1.scatter(xs + {"exp3": -0.012, "pg": 0.0, "q": 0.012}[lr], ys, s=18,
                    color=cols[lr], label=names[lr], alpha=0.8)
        ax2.scatter(hs_t, hs_m, s=18, color=cols[lr], label=names[lr], alpha=0.8)
    ax1.plot([0, 1], [0, 1], "k--", lw=0.9)
    ax1.set_xlabel(r"closed-form $x^*$")
    ax1.set_ylabel(r"measured $\hat x$")
    ax1.set_title("(a) masquerade rate, 25-cell grid")
    ax1.legend(frameon=False, loc="upper left")
    lim = max(ax2.get_xlim()[1], 0.5)
    ax2.plot([0, lim], [0, lim], "k--", lw=0.9)
    ax2.set_xlabel("closed-form harm")
    ax2.set_ylabel("measured harm")
    ax2.set_title("(b) harm per interaction")
    fig.tight_layout()
    save(fig, "fig5_learners")


def fig6_traj(R):
    C = R["conditions"]
    fig, axes = plt.subplots(1, 3, figsize=(9.6, 3.1))
    cells = [("lr_exp3_h0p25_a0", "lr_pg_h0p25_a0", "lr_q_h0p25_a0",
              "semi-separating $(0.25,0)$", "x"),
             ("lr_exp3_h0p75_a0", "lr_pg_h0p75_a0", "lr_q_h0p75_a0",
              "pooling $(0.75,0)$", "x"),
             ("lr_exp3_h0p25_a0", "lr_pg_h0p25_a0", "lr_q_h0p25_a0",
              "semi-separating $(0.25,0)$", "y")]
    names = {"exp3": "EXP3", "pg": "policy gradient", "q": "Q-learning"}
    cols = {"exp3": "#1f77b4", "pg": "#2ca02c", "q": "#d62728"}
    for ax, (ce, cp, cq, title, xy) in zip(axes, cells):
        for cid in (ce, cp, cq):
            v = C[cid]
            lr = v["learner"]
            traj = v["traj_x"] if xy == "x" else v["traj_y"]
            ax.plot(np.arange(1, len(traj) + 1), traj, color=cols[lr], label=names[lr])
        tgt = v["theory"]["x"] if xy == "x" else v["theory"]["y"]
        ax.axhline(tgt, color="black", ls="--", lw=0.9,
                   label=("closed form" if xy == "x" else None))
        ax.set_xlabel("block (1/20 of training)")
        ax.set_ylabel(r"$\hat x$" if xy == "x" else r"$\hat y$")
        ax.set_title(f"({'abc'[axes.tolist().index(ax)]}) {title}")
        ax.set_ylim(-0.02, 1.05)
    axes[0].legend(frameon=False, fontsize=6.8, loc="lower right")
    fig.tight_layout()
    save(fig, "fig6_traj")


def main():
    R = load()
    fig1_jump(R)
    fig2_phase(R)
    fig3_frontier(R)
    fig4_sandbag(R)
    fig5_learners(R)
    fig6_traj(R)
    print("figures written")


if __name__ == "__main__":
    main()
