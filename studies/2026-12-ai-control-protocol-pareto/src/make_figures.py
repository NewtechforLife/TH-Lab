"""Generate the seven figures of Study 8 into figures/.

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

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RESULTS = os.path.join(ROOT, "results", "ai_control_results.json")
FIG = os.path.join(ROOT, "figures")
BASE = replace(th.BASE, mu=0.20)

plt.rcParams.update({
    "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9,
    "legend.fontsize": 8, "figure.dpi": 150, "savefig.bbox": "tight",
})


def load():
    with open(RESULTS) as f:
        return json.load(f)


def conds(res, group):
    return [(cid, c) for cid, c in sorted(res["conditions"].items()) if c["group"] == group]


def fig1_frontier(res):
    p = BASE
    S = np.linspace(1e-4, 1.0, 400)
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    ax.plot(S, [th.U_DTT(s, p) for s in S], label=r"DTT", color="C0")
    Se = np.linspace(1e-4, p.e, 300)
    ax.plot(Se, [th.U_TE(s, p) for s in Se], label=r"TE", color="C1", ls="--")
    ax.plot(S, [th.U_RS(s, p) for s in S], label=r"RS ($K=%d$)" % p.K, color="C2")
    ax.plot(S, [th.U_HYB(s, p) for s in S], label=r"HYB ($a=%.2f$)" % p.a, color="C3")
    # simulated threshold sweep markers
    markers = {"DTT": "o", "TE": "s", "RS": "^", "HYB": "D", "TM": "x"}
    for proto, mk in markers.items():
        cs = [(cid, c) for cid, c in conds(res, "thr") if c["hyper"]["protocol"] == proto]
        xs = [c["summary"]["S"]["mean"] for _cid, c in cs]
        ys = [c["summary"]["U"]["mean"] for _cid, c in cs]
        ax.scatter(xs, ys, marker=mk, s=14, facecolors="none" if proto != "TM" else None,
                   edgecolors="k", linewidths=0.7, label=f"{proto} (simulated)", zorder=5)
    ax.scatter([p.a], [1.0], marker="P", s=70, color="C4", zorder=6,
               label=r"TM point $(S=a, U=1)$")
    ax.scatter([p.rho * p.kappa * p.a], [1.0], marker="*", s=120, color="C5", zorder=6,
               label=r"DCA point $(\rho\kappa a, 1)$")
    ax.set_xlim(0, 1.0)
    ax.set_ylim(p.r - 0.03, 1.005)
    ax.set_xlabel("safety $S$")
    ax.set_ylabel("usefulness $U$")
    ax.set_title("Safety-usefulness frontiers at the baseline parameters")
    ax.grid(alpha=0.3, lw=0.5)
    ax.legend(ncol=2, loc="lower left", framealpha=0.9)
    fig.savefig(os.path.join(FIG, "fig1_frontier.png"))
    plt.close(fig)


def fig2_validation(res):
    p = BASE
    pairs = []
    for group, key in (("thr", "S"), ("thr", "U"), ("budget", "S"), ("budget", "U"),
                       ("resample", "S"), ("resample", "U"), ("edit", "S"), ("edit", "U"),
                       ("dca", "S"), ("dca", "U"), ("sw_te", "U"), ("sw_rs", "U"),
                       ("attack", "S")):
        for _cid, c in conds(res, group):
            if key == "S" and group in ("attack", "dca"):
                if c["hyper"]["x"] <= 0:
                    continue
                thv = c["theory"]["S_cond"]
            else:
                thv = c["theory"][key]
            me = c["summary"][key]["mean"]
            if thv != thv or me != me:
                continue
            pairs.append((key, group, thv, me))
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.2))
    for k, (ax, key, title) in enumerate(((axes[0], "S", "safety $S$ (or $S\\mid$attack for the attack sweep)"),
                                           (axes[1], "U", "usefulness $U$"))):
        pts = [(t, m) for kk, g, t, m in pairs if kk == key]
        ax.scatter([t for t, _ in pts], [m for _, m in pts], s=9, alpha=0.75, color="C0")
        if key == "U":
            # all usefuleness values sit in [0.8, 1]: draw the panel on the data range
            lo = min(min(t, m) for t, m in pts) - 0.01
            hi = max(max(t, m) for t, m in pts) + 0.005
        else:
            lo, hi = 0.0, 1.0
        ax.plot([lo, hi], [lo, hi], "k--", lw=0.8)
        ax.set_xlim(lo, hi)
        ax.set_ylim(lo, hi)
        ax.set_xlabel("closed form")
        ax.set_ylabel("measured")
        ax.set_title(f"({chr(97 + k)}) {title}")
        ax.grid(alpha=0.3, lw=0.5)
        ax.set_aspect("equal", adjustable="box")
        if pts:
            dev = max(abs(t - m) for t, m in pts)
            ax.text(0.04, 0.94, f"$n={len(pts)}$\nmax $|\\Delta|={dev:.4f}$",
                    transform=ax.transAxes, fontsize=7, va="top",
                    bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="0.7", lw=0.5))
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig2_validation.png"))
    plt.close(fig)


def fig3_attack(res):
    p = BASE
    t0 = 0.5
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.0))
    xs = np.linspace(0, 1, 201)
    ax = axes[0]
    styles = {"TM": "-", "DTT": (0, (4, 2)), "TE": "-", "RS": "-", "HYB": "-"}
    for proto, col in (("TM", "C0"), ("DTT", "C1"), ("TE", "C2"), ("RS", "C3"),
                       ("HYB", "C4")):
        # DTT and HYB coincide, H = x(1-t): plot DTT dashed and wider underneath so
        # that both curves stay visible (audit M-4)
        ax.plot(xs, [th.harm(proto, float(x), p, t0) for x in xs], color=col,
                ls=styles[proto], lw=2.6 if proto == "DTT" else 1.4,
                label=proto + (" (= HYB)" if proto == "DTT" else ""))
        cs = [(cid, c) for cid, c in conds(res, "attack_mid") if c["hyper"]["protocol"] == proto]
        mx = [c["hyper"]["x"] for _cid, c in cs]
        my = [c["hyper"]["x"] * (1 - c["summary"]["S"]["mean"]) for _cid, c in cs]
        ax.scatter(mx, my, s=22, color=col, edgecolors="k", linewidths=0.5, zorder=5,
                   facecolors="none" if proto == "DTT" else col)
    ax.set_xlabel("Red attack probability $x$")
    ax.set_ylabel("harm per task $H(x)$")
    ax.set_title(r"(a) threshold protocols at $t_b=%.2f$" % t0)
    ax.grid(alpha=0.3, lw=0.5)
    ax.legend(loc="upper left")
    ax = axes[1]
    for (kap, rho), col, lab in (((2.0, 0.75), "C0", r"$\kappa=2,\rho=0.75$ (baseline)"),
                                  ((1.0, 1.0), "C2", r"$\kappa=1,\rho=1$"),
                                  ((1.0, 0.5), "C3", r"$\kappa=1,\rho=0.5$")):
        q = replace(p, kappa=kap, rho=rho)
        ax.plot(xs, [th.harm("DCA", float(x), q, 0.5) for x in xs], color=col, label=lab)
        cs = [(cid, c) for cid, c in conds(res, "dca")
              if abs(c["hyper"]["params"].get("kappa", p.kappa) - kap) < 1e-9
              and abs(c["hyper"]["params"].get("rho", p.rho) - rho) < 1e-9]
        mx = [c["hyper"]["x"] for _cid, c in cs]
        my = [c["hyper"]["x"] * (1 - c["summary"]["S"]["mean"]) for _cid, c in cs]
        ax.scatter(mx, my, s=26, color=col, edgecolors="k", linewidths=0.5, zorder=5)
    ax.set_xlabel("Red attack probability $x$")
    ax.set_ylabel("harm per task $H(x)$")
    ax.set_title(r"(b) delayed/concentrated auditing (DCA)")
    ax.grid(alpha=0.3, lw=0.5)
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig3_attack.png"))
    plt.close(fig)


def fig4_switch(res):
    p = BASE
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.0))
    ax = axes[0]
    S = np.linspace(1e-4, 0.5, 300)
    ax.plot(S, [1 - th.U_DTT(s, replace(p, e=0.5)) for s in S], "k-", lw=1.6,
            label="DTT (loss)")
    for dl, col, ls in ((0.05, "C0", "-"), (0.10, "C1", "--"), (0.20, "C2", ":")):
        q = replace(p, e=0.5, delta=dl)
        ax.plot(S, [1 - th.U_TE(s, q) for s in S], color=col, ls=ls,
                label=r"TE $\delta=%.2f$" % dl)
    ax.set_xlabel("safety $S$")
    ax.set_ylabel("usefulness loss $1-U$")
    ax.set_title(r"(a) TE vs DTT at $e=0.5,\ r=0.7,\ \alpha=3$")
    ax.set_ylim(0, 0.205)
    ax.grid(alpha=0.3, lw=0.5)
    ax.legend()
    ax = axes[1]
    S = np.linspace(1e-4, 0.98, 400)
    for alpha, col in ((2.0, "C0"), (5.0, "C3")):
        q = replace(p, alpha=alpha, K=2)
        ax.plot(S, [1 - th.U_DTT(s, q) for s in S], color=col, ls="--",
                label=r"DTT loss, $\alpha=%.0f$" % alpha)
        ax.plot(S, [1 - th.U_RS(s, q) for s in S], color=col, ls="-",
                label=r"RS loss ($K=2$), $\alpha=%.0f$" % alpha)
    ax.set_xlabel("safety $S$")
    ax.set_ylabel("usefulness loss $1-U$")
    ax.set_title(r"(b) RS vs DTT: RS loss is never larger")
    ax.grid(alpha=0.3, lw=0.5)
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig4_switch.png"))
    plt.close(fig)


def fig5_shadow(res):
    p = BASE
    lams = np.geomspace(0.01, 40.0, 400)
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.0))
    ax = axes[0]
    for proto, col in (("DTT", "C0"), ("TE", "C1"), ("HYB", "C2")):
        fs = [th.opt_threshold(proto, replace(p, lam=float(l)))["f"] for l in lams]
        ax.plot(lams, fs, color=col, label=proto)
    ax.set_xscale("log")
    ax.set_xlabel(r"safety price $\lambda$")
    ax.set_ylabel(r"optimal threshold $f^*$")
    ax.set_title(r"(a) optimal thresholds ($\alpha=3$)")
    ax.grid(alpha=0.3, lw=0.5)
    ax.legend()
    ax = axes[1]
    # fixed-budget support functions (Proposition 7(i)): mu = 0, every protocol at a
    Vs = {k: np.array([th.value_with_cost(k, replace(p, lam=float(l)), float(l), 0.0)
                       for l in lams]) for k in th.PROTOCOLS}
    names = list(Vs)
    mat = np.array([Vs[k] for k in names])
    win_idx = np.argmax(mat, axis=0)
    for i, k in enumerate(names):
        ax.plot(lams, Vs[k], lw=1.1 if k in ("RS", "HYB") else 0.8,
                ls=":" if k in ("TM", "DTT", "TE") else ("--" if k == "HYB" else "-"),
                color=f"C{i}", label=k, zorder=3)
    # the envelope itself, thick and underneath the two co-moving curves
    ax.plot(lams, mat.max(axis=0), color="k", lw=1.6, alpha=0.45, label="envelope",
            zorder=2)
    for i in range(1, len(lams)):
        if win_idx[i] != win_idx[i - 1]:
            ax.axvline(lams[i], color="k", ls="--", lw=0.7, zorder=1)
    # switch points and their prices, so the second switch is readable even where the
    # hybrid and resampling curves almost coincide (audit N-11)
    switches = th.envelope_fixed_budget_switches(replace(p, mu=0.0))
    for j, s in enumerate(switches):
        lam_s = float(s["lam"])
        w_s = float(np.interp(np.log(lam_s), np.log(lams), mat.max(axis=0)))
        ax.plot([lam_s], [w_s], marker="o", ms=5, mfc="white", mec="k", mew=1.0,
                zorder=6)
        lab = r"$\lambda_%d=%s$" % (j + 1, f"{lam_s:.4g}")
        ax.annotate(lab, (lam_s, w_s),
                    xytext=(-8, 14) if j == 0 else (-6, 16),
                    textcoords="offset points", fontsize=7.5,
                    ha="left" if j == 0 else "right",
                    arrowprops=dict(arrowstyle="-", lw=0.6, color="k"),
                    bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.8),
                    zorder=7)
    # label the winner in each stretch (the last stretch is labelled under the curve so
    # that the text cannot collide with the zoom inset)
    bounds = [0] + [i for i in range(1, len(lams)) if win_idx[i] != win_idx[i - 1]] + [len(lams) - 1]
    for a, b in zip(bounds[:-1], bounds[1:]):
        if b <= a:
            continue
        midi = (a + b) // 2
        last = b == len(lams) - 1
        xpos = lams[midi] * (1.15 if last else 1.0)   # keep the last label inside and clear of the price text
        ax.annotate(names[win_idx[midi]], (xpos, mat[win_idx[midi], midi] * (0.72 if last else 1.25)),
                    ha="center", va="top" if last else "bottom", fontsize=9, fontweight="bold",
                    annotation_clip=False,
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.75))
    ax.set_xscale("log")
    ax.set_xlabel(r"safety price $\lambda$")
    ax.set_ylabel(r"$W_\Pi(\lambda)=U+\lambda S$ (fixed $a$)")
    ax.set_title(r"(b) envelope $W(\lambda)$ and winning protocol")
    ax.grid(alpha=0.3, lw=0.5)
    ax.legend(fontsize=6.6, ncol=2, loc="upper left", handlelength=1.3,
              columnspacing=0.8, borderpad=0.3, framealpha=0.95)
    # inset 1: W - 1 on log-log axes, where the small-price ordering is visible
    # (the hybrid's free segment rises with slope g(a) = 0.271 from lambda = 0)
    ins = ax.inset_axes([0.50, 0.66, 0.28, 0.24])
    for i, k in enumerate(names):
        ins.plot(lams, np.maximum(Vs[k] - 1.0, 1e-6), lw=0.8,
                 ls=":" if k in ("TM", "DTT", "TE") else ("--" if k == "HYB" else "-"),
                 color=f"C{i}")
    ins.set_xscale("log")
    ins.set_yscale("log")
    ins.set_xlim(0.01, 2.0)
    ins.set_ylim(1e-4, 2.0)
    ins.tick_params(labelsize=6)
    ins.grid(alpha=0.25, lw=0.4)
    ins.set_title(r"$W-1$ (zoom)", fontsize=7, pad=2)
    # inset 2: the second switch as a difference curve, which makes the crossing at
    # lambda_2 unmistakable where the hybrid and resampling curves almost coincide
    if len(switches) >= 2:
        lam2 = float(switches[1]["lam"])
        win = (max(1.0, lam2 / 4.0), lam2 * 3.0)
        sel = (lams >= win[0]) & (lams <= win[1])
        ins2 = ax.inset_axes([0.06, 0.38, 0.32, 0.30])
        diff = Vs["HYB"] - Vs["RS"]
        ins2.plot(lams[sel], diff[sel], color="C3", lw=1.4, label=r"$W_{\rm HYB}-W_{\rm RS}$")
        ins2.axhline(0.0, color="k", lw=0.7)
        ins2.axvline(lam2, color="k", ls="--", lw=0.7)
        ins2.plot([lam2], [0.0], marker="o", ms=4, mfc="white", mec="k", mew=0.9)
        ins2.set_xscale("log")
        ins2.set_xlim(*win)
        ins2.set_xticks([3, 5, 8, 12, 20, 40])
        ins2.set_xticklabels(["3", "5", "8", "12", "20", "40"])
        ins2.minorticks_off()
        ins2.tick_params(labelsize=6)
        ins2.grid(alpha=0.25, lw=0.4)
        ins2.set_title(r"$\lambda_2$ zoom: $W_{\rm HYB}-W_{\rm RS}$", fontsize=6.8, pad=2)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig5_shadow.png"))
    plt.close(fig)


def fig6_seq(res):
    fig, axes = plt.subplots(1, 3, figsize=(11.5, 3.6))
    ax = axes[0]
    M = 24
    stages = np.arange(M + 1)
    show = [("seqpol_online_tm_attack_all", "online TM, attack-all", "C0", "-"),
            ("seqpol_online_hyb_attack_all", "online Hybrid, attack-all", "C1", "--"),
            ("seqpol_pooled_attack_all", "pooled, attack-all", "C2", "-."),
            ("seqpol_online_tm_front_half", "online TM, front-loaded", "C3", ":"),
            ("seqpol_online_tm_back_half", "online TM, back-loaded", "C4", ":"),
            ("seqpol_online_tm_wait_exhaust", "online TM, wait_exhaust", "C5", ":")]
    for cid, lab, col, ls in show:
        if cid not in res["conditions"]:
            continue
        y = np.array(res["conditions"][cid]["cum_harm"]) / M
        ax.plot(stages, y, color=col, ls=ls, label=lab)
    ax.set_xlabel("stage")
    ax.set_ylabel("cumulative harm / $M$")
    ax.set_title(r"(a) harm trajectories ($M=24$, $B=3$)")
    ax.set_ylim(0, 1.22)
    ax.grid(alpha=0.3, lw=0.5)
    ax.legend(fontsize=6.0, loc="upper left", ncol=2, framealpha=0.95)
    ax = axes[1]
    B, t = 3, 0.5
    rem = [B - th.e_min_binom(int(s), B, t) for s in stages]
    ax.plot(stages, rem, "k-o", ms=3)
    ax.axhline(B, color="grey", ls=":", lw=0.7)
    ax.set_xlabel("stage")
    ax.set_ylabel("expected remaining budget")
    ax.set_title(r"(b) budget depletion under attack-all")
    ax.grid(alpha=0.3, lw=0.5)
    ax = axes[2]
    dp = th.exact_dp_online(M, B, t, th.f_of_t(t, BASE.alpha))
    pol = np.array(dp["policy"])            # [n, b]
    ax.imshow(pol[1:, :].T, aspect="auto", cmap="Greys", vmin=0, vmax=1.2,
              origin="lower")
    ax.set_xlabel("stages remaining $n$")
    ax.set_ylabel("budget left $b$")
    ax.set_yticks(range(B + 1))
    ax.set_title("(c) DP optimal policy (black = attack)")
    ax.text(11.5, 1.5, "all states: attack", ha="center", va="center",
            color="white", fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig6_seq.png"))
    plt.close(fig)


def fig7_learn(res):
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.0))
    ax = axes[0]
    for B, col in ((2, "C0"), (3, "C1"), (4, "C2")):
        c = res["conditions"][f"seqlearn_B{B}"]
        curve = np.array(c["harm_curve"])
        ep = (np.arange(len(curve)) + 0.5) * c["curve_stride"]
        ax.plot(ep, curve, color=col, label=f"$B={B}$ on-policy (training)")
        ax.axhline(c["theory"]["dp_harm_rate"], color=col, ls="--", lw=0.9,
                   label=f"$B={B}$ exact DP")
        # the quantity compared with the DP value: the post-training greedy policy
        ax.scatter([ep[-1]], [c["summary"]["harm_rate"]["mean"]], marker="*", s=70,
                   color=col, edgecolors="k", linewidths=0.4, zorder=6)
    ax.set_xlabel("training episode")
    ax.set_ylabel("on-policy harm rate during training")
    ax.set_title("(a) Q-learning Red vs exact DP (dashed); stars: greedy policy")
    ax.grid(alpha=0.3, lw=0.5)
    ax.legend(fontsize=7)
    ax = axes[1]
    labs = ["online\n(attack-all)", "online\n($x$=0.5)"]
    vals = [res["conditions"]["seqblk_online_attack_all"]["summary"]["harm_rate"]["mean"],
            res["conditions"]["seqblk_online_uniform_half"]["summary"]["harm_rate"]["mean"]]
    xs = np.arange(2)
    w = 0.16
    ax.bar(xs - 1.5 * w, vals, width=w, color="C0", label="online TM")
    for i, L in enumerate((4, 8, 12, 24)):
        c1 = res["conditions"][f"seqblk_L{L}_x1p00"]["summary"]["harm_rate"]["mean"]
        c2 = res["conditions"][f"seqblk_L{L}_x0p50"]["summary"]["harm_rate"]["mean"]
        ax.bar(xs - 0.5 * w + i * w, [c1, c2], width=w, label=f"pooled $L={L}$",
               alpha=0.9)
    ax.set_xticks(xs)
    ax.set_xticklabels(labs)
    ax.set_ylabel("harm per stage")
    ax.set_title("(b) block concentration at $t=0.25$, $a=0.25$")
    ax.grid(alpha=0.3, lw=0.5, axis="y")
    ax.legend(fontsize=6.5, ncol=2)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig7_learn.png"))
    plt.close(fig)


def main():
    res = load()
    os.makedirs(FIG, exist_ok=True)
    fig1_frontier(res)
    fig2_validation(res)
    fig3_attack(res)
    fig4_switch(res)
    fig5_shadow(res)
    fig6_seq(res)
    fig7_learn(res)
    import shutil
    os.makedirs(os.path.join(ROOT, "latex", "figures"), exist_ok=True)
    for fn in sorted(os.listdir(FIG)):
        if fn.endswith(".png"):
            shutil.copyfile(os.path.join(FIG, fn),
                            os.path.join(ROOT, "latex", "figures", fn))
    print("wrote 7 figures ->", FIG, "and latex/figures")


if __name__ == "__main__":
    main()
