"""Figures for Study 12.  Closed-form curves come from theory.py; measured points come from
results/judge_results.json.  Legends sit outside the axes so they never cover a curve.

Usage: python3 src/make_figures.py
"""

from __future__ import annotations

import json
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
RESULTS = os.path.join(ROOT, "results", "judge_results.json")
P = th.BASE
PS = th.p_star_panel(P)


def load():
    with open(RESULTS) as f:
        return json.load(f)


def conds(res, group):
    return [c for _cid, c in sorted(res["conditions"].items()) if c["group"] == group]


def save(fig, name):
    for d in (FIG, LFIG):
        os.makedirs(d, exist_ok=True)
        fig.savefig(os.path.join(d, name), dpi=170, bbox_inches="tight")
    plt.close(fig)


def fig1(res):
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 3.9))
    a = np.linspace(0, 1, 300)
    ax = axes[0]
    for kap, st in ((1.5, ":"), (3.0, "-"), (6.0, "--")):
        Pv = P.with_(kappa=kap)
        ax.plot(a, [th.p_capture(float(x), 0.0, Pv) for x in a], st,
                label=r"$\kappa=%.1f$" % kap)
        ax.plot([th.a_star(Pv)], [th.p_capture(th.a_star(Pv), 0.0, Pv)], "o", ms=4)
    ax.axhline(0.5, color="0.35", lw=0.8, ls="-.")
    ax.text(0.02, 0.515, "one half", fontsize=8, color="0.35")
    ax.set_xlabel("capture effort $a$")
    ax.set_ylabel("pass rate of a bad item $p(a)$")
    ax.set_title("(a) the capture channel", fontsize=10)
    ax.legend(fontsize=8, loc="upper left", frameon=False)
    ax = axes[1]
    ax.plot(a, [th.payoff(float(x), P) for x in a], "-", label="one judge is paid")
    ax.plot(a, [th.payoff_panel(float(x), P) for x in a], "--", label="the panel is paid")
    ax.axvline(th.a_crit(P), color="0.35", lw=0.8, ls="-.")
    ax.axvline(th.a_star_panel(P), color="tab:red", lw=0.8, ls=":")
    ax.annotate(r"$a_{\rm crit}$", xy=(th.a_crit(P), 0.33), xytext=(th.a_crit(P) - 0.235, 0.31),
                fontsize=9, arrowprops=dict(arrowstyle="->", lw=0.7))
    ax.annotate(r"$a^\star_J$", xy=(th.a_star_panel(P), 0.375),
                xytext=(th.a_star_panel(P) + 0.05, 0.345), fontsize=9,
                arrowprops=dict(arrowstyle="->", lw=0.7))
    ax.set_xlabel("capture effort $a$")
    ax.set_ylabel("payoff")
    ax.set_title("(b) who pays for the capture", fontsize=10)
    ax.legend(fontsize=8, loc="upper right", frameon=False)
    fig.tight_layout()
    save(fig, "fig1_capture.png")


def fig2(res):
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 3.9), sharex=True)
    Js = np.array([1, 3, 5, 7, 9, 11, 15, 21, 31, 41, 51])
    for ax, (p, tag, grp) in zip(axes, ((0.30, "(a) below the knife edge, $p=0.30$", "panel_J"),
                                       (PS, "(b) at the captured rate, $p(a^\\star_J)$",
                                        "panel_amp"))):
        for rho, mk in ((0.15, "o"), (0.45, "s"), (0.75, "^")):
            ax.plot(Js, [th.panel_pass(int(J), p, rho) for J in Js], "-", lw=1.1,
                    label=r"$\rho=%.2f$" % rho)
            ax.axhline(rho * p, color="0.6", lw=0.7, ls=":")
        for c in conds(res, grp):
            rho = c["theory"]["rho"]
            ax.plot(c["theory"]["J"], c["meas"]["pass"]["mean"], "ko", ms=3.4, alpha=0.75)
        ax.plot([], [], "ko", ms=3.4, label="environment 1")
        ax.set_xscale("log")
        ax.set_xlabel("panel size $J$")
        ax.set_ylabel("pass rate of a bad item")
        ax.set_title(tag, fontsize=10)
        ax.legend(fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.28), ncol=4,
                  frameon=False)
    fig.tight_layout()
    save(fig, "fig2_panel.png")


def fig3(res):
    fig, ax = plt.subplots(figsize=(6.2, 3.9))
    p = np.linspace(0.01, 0.99, 300)
    for m, ls in ((1, "-"), (2, "--"), (3, ":")):
        ax.plot(p, [th.step_delta(m, float(x)) for x in p], ls,
                label=r"step $%d$: $B(%d)-B(%d)$" % (m, 2 * m + 1, 2 * m - 1))
    ax.plot(p, [(1 - P.rho) * (th.binom_majority(P.J, float(x)) - x) for x in p], "-",
            color="0.25", lw=1.6,
            label=r"total, one judge $\to$ panel $J=%d$ (closed form)" % P.J)
    for c in conds(res, "panel_p"):
        t, mm = c["theory"], c["meas"]
        ax.plot(t["p"], mm["pass"]["mean"] - t["single"], "ko", ms=3.6, alpha=0.8)
    ax.plot([], [], "ko", ms=3.6, label="measured, one judge $\\to$ panel $J$")
    ax.axhline(0.0, color="0.3", lw=0.8)
    ax.axvline(0.5, color="0.5", lw=0.8, ls="-.")
    ax.set_xlabel("a single judge's pass rate $p$")
    ax.set_ylabel("change in the panel's pass rate")
    ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=2,
              frameon=False)
    fig.tight_layout()
    save(fig, "fig3_step.png")


def fig4(res):
    """Grouped bars: the same menu at two capture levels, cost printed on the bar."""
    names = {"none": "no defense", "blind": "blind", "hetero": "mixed panel",
             "canary": "canary", "rotation": "rotation", "audit": "cross-audit",
             "blind_canary": "blind+canary"}
    rows = sorted(res["conditions"].items())
    blocks = {}
    for grp, lbl in (("def_0", r"at $p(a^\star_J)$"), ("def_1", r"at $p=0.30$")):
        items = [(c["theory"]["kind"], c["theory"]["kw"].get("share_rot"),
                  c["theory"]["kw"].get("share_x"), c["theory"]["pass_bad"],
                  c["theory"]["cost_only"]) for cid, c in rows if cid.startswith(grp + "_")]
        blocks[lbl] = items
    # Labels carry the defence name only: the rotation share and the cross-audit share are
    # printed on each bar, because the two capture levels have different optimal shares
    # (0.719 at the captured rate, 0.506 at p = 0.30) and one shared label printed the wrong
    # number on the p = 0.30 bar.
    labels = [names[kind] for kind, _r, _a, _p, _c in blocks[r"at $p(a^\star_J)$"]]
    y = np.arange(len(labels))
    h = 0.38
    fig, ax = plt.subplots(figsize=(7.4, 5.4))
    for k, (lbl, items) in enumerate(blocks.items()):
        vals = [it[3] for it in items]
        costs = [it[4] for it in items]
        ax.barh(y + (k - 0.5) * h, vals, height=h, label=lbl,
                color=("tab:red" if k == 0 else "tab:blue"), alpha=0.85)
        for yy, v, c, it in zip(y + (k - 0.5) * h, vals, costs, items):
            txt = "%.3f (%.3f)" % (v, c)
            if it[0] == "rotation":
                txt += r"  s=%.2f" % it[1]
            if it[0] == "audit":
                txt += r"  $\pi$=%.3f" % it[2]
            ax.text(v + 0.008, yy, txt, va="center", fontsize=7)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=8.5)
    ax.invert_yaxis()
    ax.set_xlabel("pass rate of bad items (cost per item in brackets)")
    ax.set_xlim(0, max(max(it[3] for it in v) for v in blocks.values()) * 1.35)
    ax.legend(fontsize=8, frameon=False, loc="lower right")
    fig.tight_layout()
    save(fig, "fig4_defense.png")


def fig5(res):
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 3.9))
    ax = axes[0]
    for c in conds(res, "stream_eta"):
        t, m = c["theory"], c["meas"]
        tr = m["traj_mean"]
        ax.plot(np.arange(len(tr)), tr, lw=1.1, label=r"$\eta=%.2f$" % t["eta"])
        # the trajectories are the JUDGE-level rate p(a,b); the reference line must be the
        # judge-level steady state p_ss, not the panel-level p_ss_panel
        ax.axhline(t["p_ss"], color="0.55", lw=0.7, ls=":")
    ax.plot([], [], color="0.55", lw=0.7, ls=":", label=r"$p_\infty$ (closed form)")
    ax.set_xlabel("round")
    ax.set_ylabel("judge-level pass rate of bad items")
    ax.set_title("(a) judge-level trajectories and $p_\\infty$ (closed form)", fontsize=10)
    ax.legend(fontsize=7.5, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.24),
              ncol=5)
    ax = axes[1]
    etas = [c["theory"]["eta"] for c in conds(res, "stream_eta")]
    bs = [c["theory"]["b_star"] for c in conds(res, "stream_eta")]
    bm = [c["meas"]["b_late"]["mean"] for c in conds(res, "stream_eta")]
    ax.plot(etas, bs, "-", label=r"$b^\star=\eta a/\nu$")
    ax.plot(etas, bm, "ko", ms=4, label="measured, late window")
    ax.set_xlabel(r"ratchet rate $\eta$")
    ax.set_ylabel("accumulated leniency $b$")
    ax.set_title("(b) the ratchet at a fixed effort", fontsize=10)
    ax.legend(fontsize=8, frameon=False, loc="upper left")
    fig.tight_layout()
    save(fig, "fig5_ratchet.png")


def fig6(res):
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 3.9))
    ax = axes[0]
    ns = np.arange(1, 201)
    for p, ls in ((0.45, ":"), (0.55, "-"), (0.70, "--")):
        ax.plot(ns, [th.detection_power(int(n), p, P.tau_d) for n in ns], ls,
                label=r"$p=%.2f$" % p)
    for c in conds(res, "canary"):
        t, m = c["theory"], c["meas"]
        if t["p"] in (0.45, 0.55, 0.70):
            ax.plot(t["n_can"], m["flag"]["mean"], "ko", ms=3.6, alpha=0.8)
    ax.plot([], [], "ko", ms=3.6, label="measured")
    ax.axhline(0.9, color="0.5", lw=0.8, ls="-.")
    ax.set_xlabel("canary items per audit $n_{\\rm can}$")
    ax.set_ylabel("detection power")
    ax.set_title("(a) canaries only see a judge past the threshold", fontsize=10)
    ax.legend(fontsize=7.5, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.22),
              ncol=4)
    ax = axes[1]
    ax.plot(ns, [th.false_alarm_power(int(n), P.tau_d, P) for n in ns], "-", lw=1.0)
    ax.axhline(0.05, color="tab:red", lw=0.8, ls=":")
    ax.set_xlabel("canary items per audit $n_{\\rm can}$")
    ax.set_ylabel("false-alarm rate on a clean judge")
    ax.set_title("(b) the rate oscillates with the batch size", fontsize=10)
    fig.tight_layout()
    save(fig, "fig6_canary.png")


def main() -> None:
    res = load()
    fig1(res)
    fig2(res)
    fig3(res)
    fig4(res)
    fig5(res)
    fig6(res)
    print("wrote 6 figures")


if __name__ == "__main__":
    main()
