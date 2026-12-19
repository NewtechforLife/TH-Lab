"""Figures for Study 16.  Closed-form curves come from theory.py; measured points come
from results/hac_results.json (each table's numbers are generated from the same data).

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
RESULTS = os.path.join(ROOT, "results", "hac_results.json")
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
    c0s = np.linspace(0.0, 1.45, 300)
    y0 = []
    for c0 in c0s:
        b = th.branches(float(c0), 0.0)
        y0.append(b["x_hi"] if b["x_hi"] is not None else 0.0)
    ax.plot(c0s, y0, "-", color="k", lw=1.8, label="supercritical ($c_2=0$)")
    hi, lo = [], []
    for c0 in c0s:
        b = th.branches(float(c0), P.delta * P.nu2)
        hi.append(b["x_hi"] if b["x_hi"] is not None else float("nan"))
        lo.append(b["x_lo"] if b["x_lo"] is not None else float("nan"))
    ax.plot(c0s, hi, "-", color="tab:blue", lw=1.8,
            label="subcritical ($c_2=%.2f$), stable" % (P.delta * P.nu2))
    ax.plot(c0s, lo, "--", color="tab:blue", lw=1.2, label="unstable separatrix")
    ax.axvline(1.0, color="0.4", ls="-.", lw=1.0)
    ax.text(1.01, 0.05, "$R_c=1$", fontsize=8, color="0.35")
    f = th.fold_c0(P.delta * P.nu2)
    ax.axvline(f, color="tab:blue", ls=":", lw=1.0)
    ax.text(f - 0.16, 0.95, "$c_0^{\\rm sn}=%.4f$" % f, fontsize=8, color="tab:blue")
    cs = conds(res, "a_pitch")
    ax.plot([c["theory"]["c0"] for c in cs], [c["meas"]["m_abs"]["mean"] for c in cs],
            "o", color="k", ms=5, mfc="none", label="measured ($c_2=0$)")
    cs = conds(res, "a_sub") + [c for c in conds(res, "a_hyst") if c["hyper"]["m0"] > 0.5]
    ax.plot([c["theory"]["c0"] for c in cs], [c["meas"]["m_abs"]["mean"] for c in cs],
            "o", color="tab:blue", ms=5, label="measured (subcritical)")
    ax.set_xlabel("linear loop gain $c_0$")
    ax.set_ylabel("alignment magnitude $|m|$")
    ax.set_title("Pitchfork and the locked-in branch", fontsize=10)
    ax.legend(fontsize=7, loc="upper left", frameon=False)
    ax.set_xlim(0.0, 1.45)
    ax.set_ylim(0, 1.02)
    ax.grid(alpha=0.25, lw=0.5)
    fig.tight_layout()
    save(fig, "fig1_pitchfork.png")


def fig2(res):
    fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.0))
    ax = axes[0]
    xs = np.linspace(1e-4, 0.995, 400)
    c0c, c2c = [], []
    for x in xs:
        a, b = th.fold_from_x(float(x))
        c0c.append(a)
        c2c.append(b)
    ax.plot(c0c, c2c, "-", color="tab:red", lw=1.8, label="fold $c_2^{\\rm sn}(c_0)$")
    ax.axvline(1.0, color="0.4", ls="-.", lw=1.0)
    ax.plot([1.0], [1 / 3], "k*", ms=12, label="tricritical $(1,1/3)$")
    cs = conds(res, "a_tricrit")
    for c in cs:
        t = c["theory"]
        ax.plot([t["c0"]], [t["c2"]], "o", ms=4,
                mfc="tab:red" if t["locked_in"] else "none", mec="tab:red")
    ax.plot([], [], "o", mfc="tab:red", mec="tab:red", ms=4, label="measured locked")
    ax.plot([], [], "o", mfc="none", mec="tab:red", ms=4, label="measured neutral")
    ax.plot([P.beta + P.delta * P.nu0 - P.eta], [P.delta * P.nu2], "D", color="k", ms=7,
            label="baseline")
    ax.text(0.42, 0.75, "locked in\n(above the curve)", fontsize=8, color="tab:red")
    ax.text(0.62, 0.25, "neutral\n(below the curve)", fontsize=8, color="0.35")
    ax.set_xlabel("$c_0$")
    ax.set_ylabel("$c_2$")
    ax.set_title("(a) fold curve in the gain plane", fontsize=10)
    ax.legend(fontsize=6.5, loc="upper right", frameon=False)
    ax.set_xlim(0.0, 1.3)
    ax.set_ylim(0.0, 2.0)
    ax.grid(alpha=0.25, lw=0.5)

    ax = axes[1]
    c2 = P.delta * P.nu2
    rng = np.random.default_rng(16)
    noise = 1e-3
    up_c0 = np.linspace(0.80, 1.15, 141)
    up = []
    m = 0.0
    for c0 in up_c0:
        for _ in range(1200):
            m = math.tanh(c0 * m + c2 * m ** 3) + noise * rng.standard_normal()
        up.append(abs(m))
    ax.plot(up_c0, up, "-", color="tab:green", lw=1.6, label="upward sweep (noise $10^{-3}$)")
    down_c0 = np.linspace(1.15, 0.80, 141)
    down = []
    m = th.branches(1.15, c2)["x_hi"]
    for c0 in down_c0:
        for _ in range(1200):
            m = math.tanh(c0 * m + c2 * m ** 3) + noise * rng.standard_normal()
        down.append(abs(m))
    ax.plot(down_c0, down, "-", color="tab:purple", lw=1.6,
            label="downward sweep from $x_{\\rm hi}$")
    f = th.fold_c0(c2)
    ax.axvline(1.0, color="0.4", ls="-.", lw=1.0)
    ax.axvline(f, color="tab:blue", ls=":", lw=1.0)
    ax.text(1.004, 0.72, "$R_c=1$", fontsize=8, color="0.35")
    ax.text(f - 0.052, 0.88, "$c_0^{\\rm sn}$", fontsize=8, color="tab:blue")
    ax.set_xlabel("$c_0$ swept slowly (1200 noisy iterations per step)")
    ax.set_ylabel("$|m|$")
    ax.set_title("(b) hysteresis loop at $c_2=%.2f$" % c2, fontsize=10)
    ax.legend(fontsize=6.8, loc="center right", frameon=True, facecolor="white",
              framealpha=0.95, edgecolor="0.85")
    ax.grid(alpha=0.25, lw=0.5)
    fig.tight_layout()
    save(fig, "fig2_hysteresis.png")


def fig3(res):
    fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.0))
    ax = axes[0]
    xs = np.linspace(1e-4, 0.995, 400)
    c0c, c2c = [], []
    for x in xs:
        a, b = th.fold_from_x(float(x))
        c0c.append(a)
        c2c.append(b)
    ax.plot(c0c, c2c, "-", color="0.5", lw=1.6, label="fold curve")
    c0b, c2b = th.gains(P)
    ax.plot([c0b], [c2b], "D", color="k", ms=8, label="baseline")
    colors = {"d": "tab:red", "e": "tab:green", "c": "tab:orange", "b": "tab:purple"}
    for lv in ("d", "e", "c", "b"):
        t = th.lockin_threshold(P, lv)
        c0t, c2t = th.gains(P, **{lv: t})
        ax.annotate("", xy=(c0t, c2t), xytext=(c0b, c2b),
                    arrowprops=dict(arrowstyle="->", color=colors[lv], lw=1.2))
        ax.plot([c0t], [c2t], "o", color=colors[lv], ms=5)
        off = {"d": (0.004, -0.10), "e": (-0.006, 0.07), "c": (-0.010, -0.12),
               "b": (0.004, -0.14)}[lv]
        ax.text(c0t + off[0], c2t + off[1], "%s$^\\star$=%.3f" % (lv, t), fontsize=7,
                color=colors[lv], ha="center")
    ax.set_xlabel("$c_0$")
    ax.set_ylabel("$c_2$")
    ax.set_title("(a) single-lever threshold moves", fontsize=10)
    ax.legend(fontsize=7, loc="upper right", frameon=False)
    ax.set_xlim(0.80, 1.02)
    ax.set_ylim(0.2, 1.4)
    ax.grid(alpha=0.25, lw=0.5)

    ax = axes[1]
    need = th.combined_needed_reduction(P)
    es = np.linspace(0.0, 0.14, 100)
    cs = [(need - P.chi * e) / P.beta for e in es]
    ax.plot(es, cs, "-", color="tab:blue", lw=1.6, label="boundary $\\chi e+\\beta c=c_0-c_0^{\\rm sn}$")
    for c in conds(res, "a_combo"):
        t = c["theory"]
        h = c["hyper"]
        if abs(float(h.get("d", 0.0))) > 1e-12 or abs(float(h.get("b", 0.0))) > 1e-12:
            continue
        e = float(h.get("e", 0.0))
        cc = float(h.get("c", 0.0))
        ax.plot([e], [cc], "o", ms=6, mfc="tab:red" if t["locked_in"] else "none",
                mec="tab:red")
    ax.plot([], [], "o", mfc="tab:red", mec="tab:red", ms=6, label="simulated: locked")
    ax.plot([], [], "o", mfc="none", mec="tab:red", ms=6, label="simulated: neutral")
    ax.set_xlabel("exposure balancing $e$")
    ax.set_ylabel("confidence decay $c$")
    ax.set_title("(b) combined linear boundary", fontsize=10)
    ax.legend(fontsize=7, loc="upper right", frameon=False)
    ax.grid(alpha=0.25, lw=0.5)
    fig.tight_layout()
    save(fig, "fig3_thresholds.png")


def fig4(res):
    fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.0))
    ax = axes[0]
    c0b, c2b = th.gains(P)
    b = th.branches(c0b, c2b)
    dsh = th.escape_shock(c0b, c2b)
    ds = np.linspace(0.0, 0.7, 300)
    ys = []
    for dd in ds:
        m = float(b["x_hi"]) - dd
        for _ in range(3000):
            m = math.tanh(c0b * m + c2b * m ** 3)
        ys.append(abs(m))
    ax.plot(ds, ys, "-", color="tab:blue", lw=1.6,
            label="deterministic final $|m|$ (left axis)")
    ax.axvline(dsh, color="0.4", ls="-.", lw=1.0)
    ax.text(dsh + 0.01, 0.6, "$\\Delta_{\\rm esc}=%.4f$" % dsh, fontsize=8, color="0.35")
    ax.set_xlabel("one-off shock $\\Delta$")
    ax.set_ylabel("final alignment $|m|$ (deterministic)")
    ax.set_title("(a) escape after a shock", fontsize=10)
    ax.set_ylim(-0.05, 1.08)
    ax2 = ax.twinx()
    cs = conds(res, "a_shock")
    ax2.plot([c["hyper"]["shock"] for c in cs], [c["meas"]["escaped"]["mean"] for c in cs],
             "o", color="tab:red", ms=6, label="measured escaped fraction (right axis)")
    ax2.set_ylabel("fraction of seeds in the neutral state")
    ax2.set_ylim(-0.05, 1.08)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=7, loc="center right", frameon=False)
    ax.grid(alpha=0.25, lw=0.5)

    ax = axes[1]
    htip = th.tipping_field(c0b, c2b)
    hs = np.geomspace(1e-4, 0.1, 200)
    ys = [abs(th.fixed_point_with_field(float(h), c0b, c2b)) for h in hs]
    ax.semilogx(hs, ys, "-", color="tab:purple", lw=1.6, label="closed-form map (deterministic)")
    ax.axvline(htip, color="0.4", ls="-.", lw=1.0)
    ax.text(htip * 1.10, 0.45, "$h_{\\rm tip}=%.5f$" % htip, fontsize=8, color="0.35")
    cs = conds(res, "a_tip")
    ax.semilogx([c["hyper"]["h"] for c in cs], [c["meas"]["m_abs"]["mean"] for c in cs],
                "o", color="tab:red", ms=6, label="measured (30 seeds)")
    lin = np.geomspace(1e-4, 0.004, 40)
    ax.semilogx(lin, [th.susceptibility(c0b) * h for h in lin], ":", color="0.4", lw=1.0,
                label="linear response $h/(1-c_0)$, $c_0=%.2f$" % c0b)
    ax.set_xlabel("constant exposure asymmetry $h$")
    ax.set_ylabel("steady $|m|$")
    ax.set_title("(b) bias amplification and tipping", fontsize=10)
    ax.legend(fontsize=6.5, loc="upper left", frameon=False)
    ax.grid(alpha=0.25, lw=0.5)
    fig.tight_layout()
    save(fig, "fig4_escape.png")


def fig5(res):
    fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.0))
    ax = axes[0]
    Bs = np.linspace(0.01, P.c_d + P.c_e + P.c_c + P.c_b - 0.01, 200)
    D = [th.kkt_mix(float(B), P)["diversity"] for B in Bs]
    Eq = [th.equal_cost_diversity(float(B), P) for B in Bs]
    Sing = [max(th.single_lever_diversity(float(B), i, P) for i in range(4)) for B in Bs]
    ax.plot(Bs, D, "-", color="tab:blue", lw=1.8, label="KKT optimum $D^\\star(B)$")
    ax.plot(Bs, Eq, "--", color="tab:orange", lw=1.3, label="equal split")
    ax.plot(Bs, Sing, ":", color="0.45", lw=1.3, label="best single lever")
    cs = conds(res, "a_kkt")
    ax.plot([c["hyper"]["budget"] for c in cs], [c["meas"]["D"]["mean"] for c in cs],
            "o", color="tab:red", ms=5, label="measured")
    ax.axvline(P.budget, color="0.5", ls="-.", lw=1.0)
    ax.set_xlabel("budget $B$")
    ax.set_ylabel("session diversity $D$")
    ax.set_title("(a) value function and measured points", fontsize=10)
    ax.legend(fontsize=7, loc="lower right", frameon=False)
    ax.grid(alpha=0.25, lw=0.5)

    ax = axes[1]
    Bs = np.linspace(0.0, P.c_d + P.c_e + P.c_c + P.c_b, 300)
    ths = [th.kkt_mix(float(B), P)["theta"] for B in Bs]
    names = ("$\\theta_D$", "$\\theta_E$", "$\\theta_C$", "$\\theta_B$")
    cols = ("tab:red", "tab:green", "tab:orange", "tab:purple")
    for i, (nm, col) in enumerate(zip(names, cols)):
        ax.plot(Bs, [t[i] for t in ths], "-", color=col, lw=1.6, label=nm)
    lams = [th.kkt_mix(float(B), P)["lam"] for B in Bs]
    ax2 = ax.twinx()
    ax2.plot(Bs, lams, "--", color="0.5", lw=1.0, label="multiplier $\\lambda$")
    ax2.set_ylabel("$\\lambda$", color="0.4")
    ax2.set_yscale("log")
    ax.set_xlabel("budget $B$")
    ax.set_ylabel("optimal strength $\\theta^\\star$")
    ax.set_title("(b) optimal mix and multiplier", fontsize=10)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=7, loc="center right", frameon=False)
    ax.grid(alpha=0.25, lw=0.5)
    fig.tight_layout()
    save(fig, "fig5_kkt.png")


def fig6(res):
    fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.0))
    ax = axes[0]
    cat = {"A mean-field": ([], [], "tab:blue"), "B agent-based": ([], [], "tab:green")}
    for c in res["conditions"].values():
        if "m_pred" not in c["theory"] or "m_abs" not in c["meas"]:
            continue
        key = "A mean-field" if c["env"] == "meanfield" else "B agent-based"
        cat[key][0].append(float(c["theory"]["m_pred"]))
        cat[key][1].append(float(c["meas"]["m_abs"]["mean"]))
    for key, (xs, ys, col) in cat.items():
        ax.plot(xs, ys, "o", color=col, ms=3.5, alpha=0.75, label=key)
    ax.plot([0, 1], [0, 1], "k--", lw=1.0)
    ax.set_xlabel("closed-form prediction")
    ax.set_ylabel("measured $|m|$ (30 seeds)")
    ax.set_title("(a) %d conditions with a closed-form endpoint"
                 % (len(cat["A mean-field"][0]) + len(cat["B agent-based"][0])),
                 fontsize=10)
    ax.legend(fontsize=7.5, loc="upper left", frameon=False)
    ax.grid(alpha=0.25, lw=0.5)

    ax = axes[1]
    devs = [y - x for xs, ys, _ in cat.values() for x, y in zip(xs, ys)]
    ax.hist(devs, bins=40, color="0.45", alpha=0.85)
    ax.axvline(0.0, color="k", lw=0.8)
    ax.set_xlabel("residual: measured $-$ closed form")
    ax.set_ylabel("count")
    ax.set_title("(b) signed residuals", fontsize=10)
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
