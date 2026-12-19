"""Figures for Study 18.  Closed-form curves come from theory.py; measured points come
from results/cascade_results.json (each table's numbers are generated from the same data).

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
from scipy.stats import poisson   # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import theory as th               # noqa: E402

FIG = os.path.join(ROOT, "figures")
LFIG = os.path.join(ROOT, "latex", "figures")
RESULTS = os.path.join(ROOT, "results", "cascade_results.json")
P = th.BASE


def load():
    with open(RESULTS) as f:
        return json.load(f)


def conds(res, group):
    return [c for _cid, c in sorted(res["conditions"].items()) if c["group"] == group]


def P_of(c):
    return th.Params(**{k: v for k, v in c["hyper"]["params"].items() if k != "__params__"})


def save(fig, name):
    for d in (FIG, LFIG):
        os.makedirs(d, exist_ok=True)
        fig.savefig(os.path.join(d, name), dpi=170, bbox_inches="tight")
    plt.close(fig)


def _num(v):
    return float("nan") if v is None else float(v)


def _xy_err(cs, xfun, ykey="main"):
    x = [xfun(c) for c in cs]
    y = [_num(c["meas"][ykey]["mean"]) for c in cs]
    lo = [(_num(c["meas"][ykey]["mean"]) - _num(c["meas"][ykey]["lo"])) for c in cs]
    hi = [(_num(c["meas"][ykey]["hi"]) - _num(c["meas"][ykey]["mean"])) for c in cs]
    return x, y, lo, hi


def fig1(res):
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 4.0))
    rhos = np.linspace(0.02, th.fold_load(P) - 1e-6, 300)
    xs = [th.stable_root(P, float(r)) for r in rhos]
    ax[0].plot(rhos, xs, "-", color="k", lw=1.8, label=r"closed form $x_-$ (low branch)")
    rr = np.linspace(th.fold_load(P), 1.0, 100)
    ax[0].plot(rr, [th.saturation_load(P, float(r)) for r in rr], "--", color="tab:red", lw=1.8,
               label=r"saturated branch $\rho/(1-r)$")
    ax[0].axvline(th.fold_load(P), color="tab:red", ls=":", lw=1.5,
                  label=r"$\rho_c=$%.4f" % th.fold_load(P))
    ax[0].axhline(1.0, color="0.4", ls="--", lw=1.2, label=r"capacity $x=1$")
    ca = conds(res, "a_fold")
    x, y, lo, hi = _xy_err(ca, lambda c: P_of(c).rho)
    ok = [i for i in range(len(y)) if math.isfinite(y[i])]
    ax[0].errorbar([x[i] for i in ok], [y[i] for i in ok], yerr=[[lo[i] for i in ok], [hi[i] for i in ok]],
                   fmt="o", color="tab:blue", ms=4.5, capsize=2, label="env A (measured)")
    cb = conds(res, "b_fold")
    xb, yb, _, _ = _xy_err(cb, lambda c: P_of(c).rho)
    ax[0].plot(xb, yb, "x", color="tab:green", ms=7, label="env B (measured)")
    ax[0].set_xlabel(r"base offered load $\rho$")
    ax[0].set_ylabel(r"offered load $x$")
    ax[0].set_title(r"(a) retry-storm fold at $u=r q_0=$%.2f" % th.u_retry(P))
    ax[0].set_xlim(0.0, 1.02)
    ax[0].set_ylim(0.0, 5.4)
    ax[0].legend(fontsize=7.0, loc="upper left")
    # (b) retry-probability sweep at rho = 0.80
    rs = np.linspace(0.05, 0.999, 300)
    low, sat = [], []
    for r in rs:
        Q = P.with_(r=float(r), rho=0.80)
        thr = th.threshold_load(0, Q)
        if 0.80 <= thr:
            low.append(th.stable_root(Q, 0.80))
            sat.append(np.nan)
        else:
            low.append(np.nan)
            sat.append(th.saturation_load(Q, 0.80))
    ax[1].plot(rs, low, "-", color="k", lw=1.8, label="closed form low branch")
    ax[1].plot(rs, sat, "--", color="tab:red", lw=1.8, label="saturated branch $\\rho/(1-r)$")
    ax[1].axhline(1.0, color="0.4", ls="--", lw=1.2)
    ax[1].axvline(th.r_critical(P.with_(rho=0.80)), color="tab:red", ls=":", lw=1.5,
                  label=r"$r_c=$%.3f" % th.r_critical(P.with_(rho=0.80)))
    ca = conds(res, "a_fold_r")
    x, y, lo, hi = _xy_err(ca, lambda c: P_of(c).r)
    ok = [i for i in range(len(y)) if math.isfinite(y[i])]
    ax[1].errorbar([x[i] for i in ok], [y[i] for i in ok], yerr=[[lo[i] for i in ok], [hi[i] for i in ok]],
                   fmt="o", color="tab:blue", ms=4.5, capsize=2, label="env A (measured)")
    cb = conds(res, "b_fold_r")
    xb, yb, _, _ = _xy_err(cb, lambda c: P_of(c).r)
    okb = [i for i in range(len(yb)) if math.isfinite(yb[i]) and yb[i] < 8]
    ax[1].plot([xb[i] for i in okb], [yb[i] for i in okb], "x", color="tab:green", ms=7,
               label="env B (measured)")
    ax[1].set_xlabel(r"retry probability $r$")
    ax[1].set_ylabel(r"offered load $x$ at $\rho=0.80$")
    ax[1].set_title(r"(b) retry-probability sweep")
    ax[1].set_xlim(0.05, 1.0)
    ax[1].set_ylim(0.7, 3.5)
    ax[1].legend(fontsize=7.0, loc="upper left")
    fig.tight_layout()
    save(fig, "fig1_fold.png")


def fig2(res):
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 4.0))
    ks = np.arange(1, 13)
    ax[0].plot(ks, [th.dephase_fixed(0.30, int(k)) for k in ks], "-", color="k", lw=1.8,
               label=r"fixed drift: $\mathrm{erf}(1/(2\sqrt{2}ks))$")
    ax[0].plot(ks, [th.dephase_fresh(0.30, int(k)) for k in ks], "--", color="tab:purple",
               lw=1.8, label=r"fresh jitter: $\mathrm{erf}(1/(2\sqrt{2k}\,s))$")
    ax[0].axhline(P.cap / P.n_cohort, color="0.4", ls="--", lw=1.2,
                  label=r"capacity $C/N=$%.2f" % (P.cap / P.n_cohort))
    ck = conds(res, "a_res_k")
    x, y, lo, hi = _xy_err(ck, lambda c: c["hyper"]["wave"])
    ax[0].errorbar(x, y, yerr=[lo, hi], fmt="o", color="tab:blue", ms=4.5, capsize=2,
                   label="env A, fixed")
    cf = conds(res, "a_res_fresh")
    x, y, lo, hi = _xy_err(cf, lambda c: c["hyper"]["wave"])
    ax[0].errorbar(x, y, yerr=[lo, hi], fmt="s", color="tab:orange", ms=4.0, capsize=2,
                   label="env A, fresh")
    cb = conds(res, "b_res_k")
    xb, yb, _, _ = _xy_err(cb, lambda c: c["hyper"]["wave"])
    ax[0].plot(xb, yb, "x", color="tab:green", ms=7, label="env B, fixed")
    ax[0].set_xlabel(r"cycle $k$")
    ax[0].set_ylabel(r"peak fraction of the cohort in the nominal slot")
    ax[0].set_title(r"(a) dephasing at $s=0.30$: $1/k$ vs $1/\sqrt{k}$")
    ax[0].legend(fontsize=7.0, loc="upper right")
    ax[0].set_ylim(0.0, 1.05)
    # (b) drift sweep at k = 3
    ss = np.linspace(0.02, 0.65, 300)
    ax[1].plot(ss, [th.dephase_fixed(float(s), 3) for s in ss], "-", color="k", lw=1.8,
               label=r"fixed drift closed form")
    ax[1].axhline(P.cap / P.n_cohort, color="0.4", ls="--", lw=1.2, label=r"$C/N$")
    ax[1].axvline(th.drift_critical(P, 3), color="tab:red", ls=":", lw=1.5,
                  label=r"$s_c=$%.4f" % th.drift_critical(P, 3))
    cs = conds(res, "a_res_drift")
    x, y, lo, hi = _xy_err(cs, lambda c: c["hyper"]["drift"])
    ax[1].errorbar(x, y, yerr=[lo, hi], fmt="o", color="tab:blue", ms=4.5, capsize=2,
                   label="env A (measured)")
    cb = conds(res, "b_res_drift")
    xb, yb, _, _ = _xy_err(cb, lambda c: c["hyper"]["drift"])
    ax[1].plot(xb, yb, "x", color="tab:green", ms=7, label="env B (measured)")
    ax[1].set_xlabel(r"per-period clock drift $s$ (slots)")
    ax[1].set_ylabel(r"peak fraction at cycle $k=3$")
    ax[1].set_title(r"(b) drift sweep at $k=3$")
    ax[1].legend(fontsize=7.0, loc="upper right")
    ax[1].set_ylim(0.0, 1.05)
    fig.tight_layout()
    save(fig, "fig2_resonance.png")


def fig3(res):
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 4.0))
    ths = np.linspace(0.0, 0.9, 400)
    ax[0].plot(ths, [th.giant_fraction(P, float(t)) for t in ths], "-", color="k", lw=1.8,
               label=r"$S=1+W_0(-\lambda e^{-\lambda})/\lambda$")
    ax[0].axvline(th.theta_c(P), color="tab:red", ls=":", lw=1.5,
                  label=r"$\theta_c=$%.4f" % th.theta_c(P))
    ct = conds(res, "b_perc_theta")
    x, y, lo, hi = _xy_err(ct, lambda c: c["hyper"]["theta"])
    ax[0].errorbar(x, y, yerr=[lo, hi], fmt="o", color="tab:blue", ms=4.5, capsize=2,
                   label="env B (measured)")
    ax[0].set_xlabel(r"breaker edge coverage $\theta$")
    ax[0].set_ylabel(r"giant cascade fraction $S$")
    ax[0].set_title(r"(a) percolation threshold ($\kappa=%d$, $p=%.1f$)" % (int(P.kappa), P.p_edge))
    ax[0].legend(fontsize=7.5, loc="upper right")
    ax[0].set_ylim(-0.03, 1.03)
    # (b) targeted placement
    k0s = np.arange(2, 13)
    raw = [th.targeted_branching(P, int(k)) / P.p_edge for k in k0s]
    ax[1].plot(k0s, raw, "-", color="k", lw=1.8,
               label=r"$\kappa\,P(\mathrm{Pois}(\kappa)\leq k_0-3)$ (before $p$)")
    ax[1].axhline(1.0 / P.p_edge, color="0.4", ls="--", lw=1.2, label=r"threshold $1/p=%.2f$" % (1.0 / P.p_edge))
    ax[1].axvline(th.k0_star(P), color="tab:red", ls=":", lw=1.5,
                  label=r"$k_0^\star=$%d (coverage %.3f)" % (th.k0_star(P), th.targeted_coverage(P)))
    cp = conds(res, "b_perc_target")
    x, y, lo, hi = _xy_err(cp, lambda c: c["hyper"]["k0"], ykey="branch")
    ax[1].errorbar(x, y, yerr=[lo, hi], fmt="o", color="tab:blue", ms=4.5, capsize=2,
                   label="env B (measured residual branch)")
    ax[1].set_xlabel(r"degree cutoff $k_0$ (nodes of degree $\geq k_0$ protected)")
    ax[1].set_ylabel(r"residual branching factor")
    ax[1].set_title("(b) degree-targeted breaker placement")
    ax[1].legend(fontsize=7.5, loc="upper left")
    ax[1].set_ylim(-0.1, 5.5)
    fig.tight_layout()
    save(fig, "fig3_cascade.png")


def fig4(res):
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 4.0))
    ks = np.arange(0, 10)
    a = [th.alpha_false(int(k), P) for k in ks]
    b = [th.beta_miss(int(k), P) for k in ks]
    ax[0].plot([0.0, 1.0], [0.0, 1.0], ":", color="0.6", lw=1.0, label="no information")
    ax[0].plot(a, b, "-o", color="k", ms=4.5, lw=1.6, label="likelihood-ratio frontier")
    for k in (1, 2, 3, 5):
        ax[0].annotate("k=%d" % k, (a[k], b[k]), textcoords="offset points", xytext=(6, -10),
                       fontsize=8)
    cb = conds(res, "a_breaker_k")
    x, y, lo, hi = _xy_err(cb, lambda c: c["theory"]["alpha"], ykey="miss")
    ok = [i for i in range(len(x))]
    xx = [c["meas"]["main"]["mean"] for c in cb]
    ax[0].errorbar([xx[i] for i in ok], [y[i] for i in ok],
                   xerr=[[cb[i]["meas"]["main"]["mean"] - cb[i]["meas"]["main"]["lo"] for i in ok],
                         [cb[i]["meas"]["main"]["hi"] - cb[i]["meas"]["main"]["mean"] for i in ok]],
                   yerr=[lo, hi], fmt="s", color="tab:blue", ms=4.0, capsize=2,
                   label="env A (measured)")
    kk = th.k_star(P)
    ax[0].plot([th.alpha_false(kk, P)], [th.beta_miss(kk, P)], "*", color="tab:red", ms=15,
               label=r"$k^\star=%d$ (Bayes)" % kk)
    ax[0].set_xlabel(r"false-trip rate $\alpha_F=P_0(X\geq k)$ (availability loss)")
    ax[0].set_ylabel(r"miss rate $\beta=P_1(X<k)$ (safety loss)")
    ax[0].set_title("(a) safety-availability frontier of the trip threshold")
    ax[0].legend(fontsize=7.2, loc="upper right")
    ax[0].set_xlim(-0.03, 1.03)
    ax[0].set_ylim(-0.03, 1.03)
    # (b) cooldown loss
    cs = np.linspace(0.02, 1.0, 300)
    ax[1].plot(cs, [th.cooldown_loss(float(c), P) for c in cs], "-", color="k", lw=1.8,
               label=r"$L(c)=\frac{v(1-c)}{c}+\frac{c_p c}{b}$")
    ax[1].axvline(th.cooldown_rate_opt(P), color="tab:red", ls=":", lw=1.5,
                  label=r"$c^\star=$%.3f (loss %.2f)" % (th.cooldown_rate_opt(P),
                                                      th.cooldown_loss(th.cooldown_rate_opt(P), P)))
    cc = conds(res, "a_cooldown")
    x, y, lo, hi = _xy_err(cc, lambda c: c["hyper"]["c"], ykey="loss")
    ax[1].errorbar(x, y, yerr=[lo, hi], fmt="o", color="tab:blue", ms=4.5, capsize=2,
                   label="env A (measured)")
    cc = conds(res, "b_cooldown")
    x, y, lo, hi = _xy_err(cc, lambda c: c["hyper"]["c"], ykey="loss")
    ax[1].errorbar(x, y, yerr=[lo, hi], fmt="x", color="tab:green", ms=7, capsize=2,
                   label="env B (measured)")
    ax[1].set_xlabel(r"probe rate $c$ per slot (mean cooldown $1/c$)")
    ax[1].set_ylabel(r"loss per incident $L(c)$")
    ax[1].set_title(r"(b) cooldown optimum ($b=%s$, $v=%s$, $c_p=%s$)" % (P.b, P.v_val, P.c_p))
    ax[1].legend(fontsize=7.2, loc="upper right")
    ax[1].set_ylim(0, 60)
    fig.tight_layout()
    save(fig, "fig4_frontier.png")


def main():
    res = load()
    fig1(res)
    fig2(res)
    fig3(res)
    fig4(res)
    print("wrote 4 figures")


if __name__ == "__main__":
    main()
