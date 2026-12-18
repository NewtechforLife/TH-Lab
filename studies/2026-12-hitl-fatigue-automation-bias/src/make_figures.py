"""Figures for Study 11.  All curves are closed forms from theory.py; the measured
points come from results/hitl_results.json.  Legends sit outside the plotting area so
they never cover a curve.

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
RESULTS = os.path.join(ROOT, "results", "hitl_results.json")

P = th.BASE
F0 = P.f
PREC0 = th.precision(F0, P)
LAM0 = th.alert_rate(F0, P)
LC0 = th.lam_crit(PREC0, P)
LSUS0 = th.lam_sustain(PREC0, P)
# the fixed-precision stream (lambda, p0) is on the ROC only while q = lambda p0/(nu pi) <= 1,
# i.e. lambda <= LAM_PHYS; beyond it the missed-risk ledger is negative (LESSONS L-75)
LAM_PHYS = P.nu * P.pi / PREC0


def load():
    with open(RESULTS) as f:
        return json.load(f)


def conds(res, group, sort_key=None):
    out = [(cid, c) for cid, c in sorted(res["conditions"].items()) if c["group"] == group]
    if sort_key is not None:
        out.sort(key=lambda cv: sort_key(cv[1]))
    return out


def xmeas(c):
    return c["meas"]["x_end"] if "x_end" in c["meas"] else c["meas"]["x_late"]


def save(fig, name):
    for d in (FIG, LFIG):
        os.makedirs(d, exist_ok=True)
        fig.savefig(os.path.join(d, name), dpi=170, bbox_inches="tight")
    plt.close(fig)


def fig1(res):
    lam = np.linspace(0.5, LAM_PHYS, 400)
    c1 = [th.cost_rate(1.0, l, PREC0, P) for l in lam]
    c0 = [th.cost_rate(0.0, l, PREC0, P) for l in lam]
    V = [th.gate_value(l, PREC0, P) for l in lam]
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.5, 4.0))
    a.plot(lam, c1, color="#1f77b4", lw=2, label="$C(1)$: verify every alert")
    a.plot(lam, c0, color="#d62728", lw=2, ls="--", label="$C(0)$: rubber-stamp")
    a.axvline(th.lam_star(PREC0, P), color="#2ca02c", ls=":", lw=1.5)
    a.axvline(LC0, color="k", ls="-.", lw=1.5)
    a.axvline(LAM_PHYS, color="gray", ls=":", lw=1.5)
    a.text(th.lam_star(PREC0, P) - 1.0, max(c1) * 0.98, r"$\lambda^*$", ha="right",
           fontsize=11, color="#2ca02c")
    a.text(LC0 + 0.6, max(c1) * 0.98, r"$\lambda_c$", ha="left", fontsize=11)
    a.set_xlabel(r"alert rate $\lambda$ (per hour)")
    a.set_ylabel("expected cost rate $C$")
    a.set_title("(a) engaged vs collapsed cost")
    a.set_xlim(0.5, LAM_PHYS)
    a.legend(loc="upper left", bbox_to_anchor=(0.0, -0.22), ncol=1, frameon=False, fontsize=9)
    b.plot(lam, V, color="#9467bd", lw=2, label="$V(\\lambda)=C(0)-C(1)$")
    b.axhline(0, color="gray", lw=0.8)
    b.axvline(th.lam_star(PREC0, P), color="#2ca02c", ls=":", lw=1.5)
    b.axvline(LC0, color="k", ls="-.", lw=1.5)
    b.axvline(LAM_PHYS, color="gray", ls=":", lw=1.5)
    b.text(LAM_PHYS - 1.5, max(V) * 0.6, r"$q=1$", ha="right", fontsize=10, color="gray")
    b.set_xlabel(r"alert rate $\lambda$ (per hour)")
    b.set_ylabel("value of the human gate $V$")
    b.set_title("(b) value of the gate")
    b.set_xlim(0.5, LAM_PHYS)
    b.legend(loc="upper left", bbox_to_anchor=(0.0, -0.22), frameon=False, fontsize=9)
    fig.tight_layout()
    save(fig, "fig1_cost_lambda.png")


def fig2(res):
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.5, 4.1))
    lam = np.linspace(0.05 * LC0, LAM_PHYS, 300)
    xt = [min(th.x_tipping(l, PREC0, P), 1.0) for l in lam]
    a.plot(lam, xt, color="#ff7f0e", lw=2, label="tipping point $x_{\\rm tip}=\\lambda/\\lambda_c$")
    a.hlines(0.0, 0, LAM_PHYS, color="#d62728", lw=2, ls="--", label="stable $x=0$")
    a.hlines(1.0, 0, LC0, color="#1f77b4", lw=2, label="stable $x=1$")
    hi = conds(res, "fold")
    lo = conds(res, "fold_lo")
    a.errorbar([c["hyper"]["lam"] for _, c in hi], [xmeas(c)["mean"] for _, c in hi],
               yerr=[[xmeas(c)["mean"] - xmeas(c)["lo"] for _, c in hi],
                     [xmeas(c)["hi"] - xmeas(c)["mean"] for _, c in hi]],
               fmt="o", ms=5, color="#1f77b4", capsize=2, label="measured (start $x_0=0.95$)")
    a.errorbar([c["hyper"]["lam"] for _, c in lo], [xmeas(c)["mean"] for _, c in lo],
               yerr=[[xmeas(c)["mean"] - xmeas(c)["lo"] for _, c in lo],
                     [xmeas(c)["hi"] - xmeas(c)["mean"] for _, c in lo]],
               fmt="s", ms=4, color="#d62728", capsize=2, label="measured (start $x_0=0.05$)")
    a.axvline(LC0, color="k", ls="-.", lw=1.2)
    a.axvline(LAM_PHYS, color="gray", ls=":", lw=1.2)
    a.text(LC0 + 0.5, 0.55, r"$\lambda_c$", fontsize=11)
    a.text(LAM_PHYS - 1.0, 0.2, r"$q=1$", fontsize=10, color="gray", ha="right")
    a.set_xlim(0, LAM_PHYS)
    a.set_xlabel(r"alert rate $\lambda$ (per hour)")
    a.set_ylabel("attention share $x$")
    a.set_title("(a) fold and hysteresis (environment 1)")
    a.set_ylim(-0.05, 1.05)
    a.legend(loc="upper left", bbox_to_anchor=(-0.02, -0.20), ncol=2, frameon=False, fontsize=8)

    f = np.logspace(np.log10(0.001), np.log10(0.95), 500)
    lamf = [th.alert_rate(x, P) for x in f]
    lcf = [th.lam_crit(th.precision(x, P), P) for x in f]
    b.plot(f, lamf, color="#1f77b4", lw=2, label="$\\lambda(f)$")
    b.plot(f, lcf, color="#d62728", lw=2, label="$\\lambda_c(p(f))$")
    b.set_xscale("log")
    roots = th.roc_crossings_f(P)
    for i, rt in enumerate(roots):
        b.axvline(rt, color="k", ls=":", lw=1.3)
        b.annotate((r"$f_c=%.3f$" if i else r"$f_{\rm lo}=%.5f$") % rt,
                   xy=(rt, b.get_ylim()[1] * (0.72 if i else 0.35)),
                   xytext=(rt * (1.6 if i == 0 else 0.42), b.get_ylim()[1] * (0.72 if i else 0.35)),
                   fontsize=9,
                   arrowprops=dict(arrowstyle="-", lw=0.8))
    if len(roots) > 1:
        b.axvspan(roots[0], roots[1], color="#2ca02c", alpha=0.07, lw=0,
                  label="engaged window")
    b.plot([], [], color="k", ls=":", lw=1.3, label="crossings of $\\lambda$ and $\\lambda_c$")
    pts = conds(res, "roc")
    for cid, c in pts:
        xx = c["hyper"]["f"]
        yy = c["theory"]["lam"]
        eng = xmeas(c)["mean"] > 0.5
        b.plot([xx], [yy], marker="o" if eng else "x", color="#1f77b4" if eng else "#d62728",
               ms=6, mew=1.5)
    b.plot([], [], marker="o", color="#1f77b4", ls="none", label="measured engaged")
    b.plot([], [], marker="x", color="#d62728", ls="none", label="measured collapsed")
    b.set_xlabel("false-positive rate $f$ (log scale)")
    b.set_ylabel("alerts per hour")
    b.set_title("(b) the ROC threshold sweep (environment 1)")
    b.legend(loc="upper left", bbox_to_anchor=(-0.02, -0.20), ncol=2, frameon=False, fontsize=7)
    fig.tight_layout()
    save(fig, "fig2_fold.png")


def fig3(res):
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.0))
    a, b, c = axes
    bs = np.linspace(0, th.b_max(PREC0, P), 100)
    a.plot(bs, [th.lam_crit_bias(PREC0, P, x) for x in bs], color="#9467bd", lw=2,
           label="$\\lambda_c(b)$")
    for _cid, cc in conds(res, "bias"):
        x = xmeas(cc)["mean"]
        a.plot([cc["hyper"]["b"]], [cc["hyper"]["lam"]],
               marker="o" if x > 0.5 else "x", color="#1f77b4" if x > 0.5 else "#d62728",
               ms=5)
    a.plot([], [], marker="o", color="#1f77b4", ls="none", label="measured engaged")
    a.plot([], [], marker="x", color="#d62728", ls="none", label="measured collapsed")
    a.set_xlabel("automation bias $b$")
    a.set_ylabel(r"alert rate $\lambda$ (per hour)")
    a.set_title("(a) bias lowers $\\lambda_c$ linearly")
    a.legend(loc="upper left", bbox_to_anchor=(-0.02, -0.20), ncol=2, frameon=False, fontsize=8)

    lam = np.linspace(0.2 * LC0, 1.2 * LC0, 300)
    ceil = [th.attention_ceiling(l, P) for l in lam]
    xt = [th.x_tipping(l, PREC0, P) for l in lam]
    b.plot(lam, ceil, color="#2ca02c", lw=2, label="ceiling $\\bar x=1-\\alpha_f\\lambda/\\rho_f$")
    b.plot(lam[lam <= LC0], np.array(xt)[lam <= LC0], color="#ff7f0e", lw=2,
           label="tipping point $x_{\\rm tip}$")
    b.axvline(LSUS0, color="k", ls=":", lw=1.3)
    b.text(LSUS0 + 0.4, 0.35, r"$\lambda_{\rm sus}$", fontsize=11)
    for _cid, cc in conds(res, "fatigue"):
        b.plot([cc["hyper"]["lam"]], [xmeas(cc)["mean"]], "o", color="#1f77b4", ms=5)
    b.plot([], [], "o", color="#1f77b4", ls="none", label="measured $x$")
    b.set_xlabel(r"alert rate $\lambda$ (per hour)")
    b.set_ylabel("attention share $x$")
    b.set_ylim(0, 1.05)
    b.set_title("(b) fatigue ceiling and sustainability")
    b.legend(loc="upper left", bbox_to_anchor=(-0.02, -0.20), ncol=2, frameon=False, fontsize=8)

    rs = conds(res, "cool")
    c.plot([cc["hyper"]["cooldown_r"] for _, cc in rs], [xmeas(cc)["mean"] for _, cc in rs],
           "o-", color="#1f77b4", ms=5, label="measured $x$")
    rstar = th.cooldown_rest(40.0, PREC0, P)
    c.axvline(rstar, color="k", ls=":", lw=1.3)
    c.text(rstar + 0.02, 0.25, r"$r^*$", fontsize=11)
    c.set_xlabel("cooldown rest fraction $r$")
    c.set_ylabel("attention share $x$")
    c.set_title("(c) cooldown at $\\lambda=40$/h")
    c.set_ylim(-0.05, 1.05)
    c.legend(loc="upper left", bbox_to_anchor=(-0.02, -0.20), frameon=False, fontsize=8)
    fig.tight_layout()
    save(fig, "fig3_bias_fatigue.png")


def fig4(res):
    fig, axes = plt.subplots(2, 2, figsize=(10.5, 8.0))
    a, b, c, d = axes.ravel()
    # (a) selective escalation
    sel = conds(res, "q_sel")
    sig = [cc["theory"]["sigma"] for _, cc in sel]
    sc = [cc["theory"]["cost_rate"] for _, cc in sel]
    sm = [cc["meas"]["cost_rate_late"]["mean"] for _, cc in sel]
    a.plot(sig, sc, "o-", color="#1f77b4", label="closed form")
    a.plot(sig, sm, "s--", color="#ff7f0e", label="measured")
    a.set_xlabel(r"escalated share $\sigma$")
    a.set_ylabel("cost rate")
    a.set_title("(a) selective escalation, $f=0.8$")
    a.legend(loc="upper left", bbox_to_anchor=(-0.02, -0.2), ncol=2, frameon=False, fontsize=8)
    # (b) budget cap
    cap = conds(res, "q_cap")
    Lg = np.linspace(1, 100, 200)
    LAM8 = th.alert_rate(0.8, P)
    PR8 = th.precision(0.8, P)
    b.plot(Lg, [th.cap_cost_rate(LAM8, PR8, P, L) for L in Lg], color="#1f77b4",
           label="closed form")
    b.plot([cc["theory"]["budget"] for _, cc in cap],
           [cc["meas"]["cost_rate_late"]["mean"] for _, cc in cap], "s", color="#ff7f0e",
           ms=6, label="measured")
    b.axvline(th.lam_star(PR8, P), color="k", ls=":", lw=1.2)
    b.set_xlabel(r"review budget $\Lambda$ (per hour)")
    b.set_ylabel("cost rate")
    b.set_title("(b) alert budget cap, $f=0.8$")
    b.legend(loc="upper left", bbox_to_anchor=(-0.02, -0.2), ncol=2, frameon=False, fontsize=8)
    # (c) rotation and audit
    rot = conds(res, "q_rot")
    ks = [cc["theory"]["k"] for _, cc in rot]
    c.plot(ks, [cc["theory"]["cost_rate"] for _, cc in rot], "o-", color="#1f77b4",
           label="rotation closed")
    c.plot(ks, [cc["meas"]["cost_rate_late"]["mean"] for _, cc in rot], "s--",
           color="#ff7f0e", label="rotation measured")
    c.set_xlabel("approvers $k$")
    c.set_ylabel("cost rate")
    c.set_title("(c) rotation at $f=0.8$")
    c.legend(loc="upper left", bbox_to_anchor=(-0.02, -0.2), ncol=2, frameon=False, fontsize=8)
    # (d) blind audit
    aud = conds(res, "q_audit")
    d.plot([cc["theory"]["audit"] for _, cc in aud], [cc["theory"]["cost_rate"] for _, cc in aud],
           "o-", color="#1f77b4", label="audit closed")
    d.plot([cc["theory"]["audit"] for _, cc in aud],
           [cc["meas"]["cost_rate_late"]["mean"] for _, cc in aud], "s--", color="#ff7f0e",
           label="audit measured")
    d.set_xlabel("audited fraction $a$")
    d.set_ylabel("cost rate")
    d.set_title("(d) blind audit at $f=0.8$")
    d.legend(loc="upper left", bbox_to_anchor=(-0.02, -0.2), ncol=2, frameon=False, fontsize=8)
    fig.tight_layout()
    save(fig, "fig4_defences.png")


def fig5(res):
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.2))
    a, b, c = axes
    xs, ys = [], []
    for cid, cc in res["conditions"].items():
        t = cc["theory"]
        xp = t.get("x_pred", t.get("x_star"))
        if xp is None:
            continue
        xs.append(xp)
        ys.append(xmeas(cc)["mean"])
    a.plot([0, 1], [0, 1], color="gray", lw=1)
    a.plot(xs, ys, "o", ms=4, color="#1f77b4")
    a.set_xlabel("closed-form $x$")
    a.set_ylabel("measured $x$")
    a.set_title("(a) attention share, all conditions")
    tc, mc = [], []
    for cid, cc in res["conditions"].items():
        if cc["theory"].get("cost_rate") is None or "cost_rate_late" not in cc["meas"]:
            continue
        tc.append(cc["theory"]["cost_rate"])
        mc.append(cc["meas"]["cost_rate_late"]["mean"])
    tc, mc = np.array(tc), np.array(mc)
    b.plot([tc.min(), tc.max()], [tc.min(), tc.max()], color="gray", lw=1)
    b.plot(tc, mc, "o", ms=4, color="#ff7f0e")
    b.set_xlabel("closed-form cost rate")
    b.set_ylabel("measured cost rate")
    b.set_title("(b) cost rate, stream conditions")
    ta, ma = [], []
    for cid, cc in res["conditions"].items():
        if cc["theory"].get("accuracy") is None:
            continue
        ta.append(cc["theory"]["accuracy"])
        ma.append(cc["meas"]["accuracy_late"]["mean"])
    c.plot([min(ta), max(ta)], [min(ta), max(ta)], color="gray", lw=1)
    c.plot(ta, ma, "o", ms=4, color="#2ca02c")
    c.set_xlabel("closed-form accuracy")
    c.set_ylabel("measured accuracy")
    c.set_title("(c) accuracy, stream conditions")
    fig.tight_layout()
    save(fig, "fig5_agreement.png")


def fig6(res):
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.5, 4.0))
    f = np.linspace(0.001, 1.0, 400)
    a.plot(f, f ** P.alpha, color="#1f77b4", lw=2, label="$q=f^{\\alpha}$")
    a.plot([0, 1], [0, 1], color="gray", lw=1, ls="--", label="chance $q=f$")
    a.plot([F0], [th.roc_q(F0, P)], "o", color="#d62728", ms=7)
    a.annotate("baseline $f_0$", xy=(F0, th.roc_q(F0, P)), xytext=(0.25, 0.45),
               arrowprops=dict(arrowstyle="->", lw=1))
    a.set_xlabel("false-positive rate $f$")
    a.set_ylabel("sensitivity $q$")
    a.set_title("(a) power-law ROC")
    a.legend(loc="upper left", bbox_to_anchor=(-0.02, -0.2), ncol=2, frameon=False, fontsize=8)

    a_prec = [th.precision(x, P) for x in f]
    b.plot(f, a_prec, color="#2ca02c", lw=2, label="precision $p(f)$")
    b.set_xlabel("false-positive rate $f$")
    b.set_ylabel("precision $p$")
    b2 = b.twinx()
    b2.plot(f, [th.alert_rate(x, P) / P.nu for x in f], color="#9467bd", lw=2, ls="--",
            label="alert share $\\lambda(f)/\\nu$")
    b2.set_ylabel("alert share")
    b.set_title("(b) precision and alert share along the ROC")
    h1, l1 = b.get_legend_handles_labels()
    h2, l2 = b2.get_legend_handles_labels()
    b.legend(h1 + h2, l1 + l2, loc="upper left", bbox_to_anchor=(-0.02, -0.2), ncol=2,
             frameon=False, fontsize=8)
    fig.tight_layout()
    save(fig, "fig6_roc.png")


def main():
    res = load()
    fig1(res)
    fig2(res)
    fig3(res)
    fig4(res)
    fig5(res)
    fig6(res)
    print("figures written to figures/ and latex/figures/")


if __name__ == "__main__":
    main()
