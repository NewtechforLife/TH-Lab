"""Figures for Study 13.  Closed-form curves come from theory.py; measured points come from
results/contamination_results.json.  Legends sit outside the axes where they could cover
a curve.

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
RESULTS = os.path.join(ROOT, "results", "contamination_results.json")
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


def _err(c, key="x"):
    m = c["meas"][key]
    return m["mean"] - m["lo"], m["hi"] - m["mean"]


def fig1(res):
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 3.9))
    ax = axes[0]
    tau = np.linspace(0, 1.6, 300)
    for r0 in (0.8, 1.0, 1.2, 1.5, 2.0):
        # R0 = (tau + sqrt(tau^2 + 4 pi))/2 = r0  ->  pi = r0 (r0 - tau)
        pi_c = r0 * (r0 - tau)
        ok = (pi_c >= 0) & (tau <= 1.6)
        ls = "-" if r0 == 1.0 else ":"
        lw = 1.6 if r0 == 1.0 else 0.8
        col = "k" if r0 == 1.0 else "0.45"
        ax.plot(tau[ok], pi_c[ok], ls, color=col, lw=lw,
                label="$R_0=1$" if r0 == 1.0 else None)
    ax.plot([], [], ":", color="0.45", lw=0.8, label="$R_0$ contours")
    ax.fill_between(tau, np.clip(1.0 - tau, 0, None), 1.6, color="tab:red", alpha=0.06)
    ax.text(0.08, 1.22, "outbreak region\n$\\tau+\\pi>1$", fontsize=9, color="0.25")
    for g, mk, lab in (("mf_part", "o", "env. A: defences"), ("mf_prov", "o", ""),
                       ("mf_ttl", "o", ""), ("mf_sanit", "o", ""),
                       ("mf_mix", "s", "env. A: mixes"), ("mf_perm", "^", "env. A: permissions")):
        cs = conds(res, g)
        ax.plot([c["theory"]["tau"] for c in cs], [c["theory"]["pi"] for c in cs], mk,
                ms=4, alpha=0.75, label=lab if lab else None)
    ax.plot([P.tau0], [P.pi0], "*", ms=12, color="tab:red", label="baseline")
    ax.set_xlim(0, 1.6)
    ax.set_ylim(0, 1.4)
    ax.set_xlabel("direct tool reproduction number $\\tau$")
    ax.set_ylabel("memory-loop reproduction number $\\pi$")
    ax.set_title("(a) the $R_0=1$ boundary", fontsize=10)
    ax.legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.24), ncol=3,
              frameon=False)

    ax = axes[1]
    C = np.linspace(1.0, 4.0, 200)
    ax.plot(C, [th.R0(P.with_(C=c)) for c in C], "-", label="partition $C$")
    ft = np.linspace(1.0, 0.25, 200)
    ax.plot(ft, [th.R0(P.with_(f_T=f)) for f in ft], "--", label="TTL $f_T$")
    s = np.linspace(0.0, 0.8, 200)
    ax.plot(1.0 - s, [th.R0(P.with_(s=sv)) for sv in s], "-.", label="sanitize $s$ (as $1-s$)")
    p = np.linspace(0.0, 0.6, 200)
    ax.plot(1.0 - p, [th.R0(P.with_(p=pv)) for pv in p], ":", label="provenance $p$ (as $1-p$)")
    ax.axhline(1.0, color="0.35", lw=0.9, ls="-.")
    ax.text(0.26, 1.015, "$R_0=1$", fontsize=8, color="0.35")
    ax.set_xlabel("remaining exposure factor ($C^{-1}$, $f_T$, $1-s$, $1-p$)")
    ax.set_ylabel("$R_0$")
    ax.set_title("(b) $R_0$ under each single defence", fontsize=10)
    ax.legend(fontsize=7.5, loc="upper right", frameon=False)
    fig.tight_layout()
    save(fig, "fig1_r0.png")


def fig2(res):
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 3.9))
    ax = axes[0]
    lams = np.linspace(0.0, 0.10, 200)
    ax.plot(lams, [th.x_eq(P.with_(lam=l)) for l in lams], "-", color="tab:blue",
            label="$x^\\star$ (closed form)")
    ax.plot(lams, [th.m_eq(P.with_(lam=l)) for l in lams], "--", color="tab:orange",
            label="$m^\\star$ (closed form)")
    cs = sorted(conds(res, "mf_lambda"), key=lambda c: c["hyper"]["params"]["lam"])
    lv = [c["hyper"]["params"]["lam"] for c in cs]
    xm = [c["meas"]["x"]["mean"] for c in cs]
    xe = [_err(c) for c in cs]
    mm = [c["meas"]["m"]["mean"] for c in cs]
    me = [_err(c, "m") for c in cs]
    ax.errorbar(lv, xm, yerr=[[e[0] for e in xe], [e[1] for e in xe]], fmt="o", ms=4,
                color="tab:blue", capsize=2, label="measured $x$ (env. A)")
    ax.errorbar(lv, mm, yerr=[[e[0] for e in me], [e[1] for e in me]], fmt="s", ms=4,
                color="tab:orange", capsize=2, label="measured $m$ (env. A)")
    ax.set_xlabel("external injection rate $\\lambda$")
    ax.set_ylabel("equilibrium")
    ax.set_title("(a) equilibrium vs external seeding", fontsize=10)
    ax.legend(fontsize=7.5, loc="upper left", frameon=False)

    ax = axes[1]
    pis = np.linspace(0.0, 1.0, 300)
    for tau0, ls in ((0.3, ":"), (0.6, "--"), (0.9, "-"), (1.2, "-.")):
        ax.plot(pis, [th.x_star(tau0 + pi, 0.01 / P.gamma) for pi in pis], ls,
                label="$\\tau_0=%.1f$" % tau0)
    for tau_i, tau0 in enumerate((0.30, 0.60, 0.90, 1.20)):
        cs = [c for c in conds(res, "mf_grid") if abs(c["hyper"]["params"]["tau0"] - tau0) < 1e-9]
        ax.plot([c["theory"]["pi"] for c in cs], [c["meas"]["x"]["mean"] for c in cs], "ko",
                ms=3.6, alpha=0.8)
    ax.plot([], [], "ko", ms=3.6, label="measured (env. A)")
    ax.set_xlabel("memory-loop reproduction number $\\pi$")
    ax.set_ylabel("equilibrium $x^\\star$")
    ax.set_title("(b) equilibrium across the $(\\tau,\\pi)$ grid", fontsize=10)
    ax.legend(fontsize=7.5, loc="upper left", frameon=False)
    fig.tight_layout()
    save(fig, "fig2_equilibrium.png")


def fig3(res):
    fig, axes = plt.subplots(2, 2, figsize=(10.4, 7.4))
    base_b = [c for c in conds(res, "de_base")
              if abs(c["hyper"]["params"]["lam"] - P.lam) < 1e-12][0]

    def panel(ax, xs_theory, ys_theory, series, base_x, xlabel, title, crit, crit_label,
              crit_pos, loc="upper right"):
        """series: list of (xs, ys, yerr_lo, yerr_hi, marker, colour, label)."""
        ax.plot(xs_theory, ys_theory, "-", color="tab:blue", label="closed form")
        for xs, ys, lo, hi, mk, col, lab in series:
            ax.errorbar(xs, ys, yerr=[lo, hi], fmt=mk, ms=4, capsize=2, color=col, label=lab)
        ax.errorbar([base_x], [base_b["meas"]["x"]["mean"]],
                    yerr=[[_err(base_b)[0]], [_err(base_b)[1]]], fmt="x", ms=5, capsize=2,
                    color="tab:orange", label="env. B (baseline)")
        ax.axvline(crit, color="0.4", ls=":", lw=0.9)
        ax.text(crit + crit_pos, 0.27, crit_label, fontsize=8, color="0.3")
        ax.set_xlabel(xlabel)
        ax.set_ylabel("equilibrium $x$")
        ax.set_title(title, fontsize=10)
        ax.legend(fontsize=7.5, frameon=False, loc=loc)

    def collected(group, xfun):
        cs = sorted(conds(res, group), key=xfun)
        xs = [xfun(c) for c in cs]
        ys = [c["meas"]["x"]["mean"] for c in cs]
        lo = [_err(c)[0] for c in cs]
        hi = [_err(c)[1] for c in cs]
        return xs, ys, lo, hi

    ax = axes[0, 0]
    Cv = np.linspace(1.0, 4.0, 200)
    panel(ax, Cv, [th.x_eq(P.with_(C=c)) for c in Cv],
          [(*collected("mf_part", lambda c: c["hyper"]["params"]["C"]), "o", "tab:blue", "env. A"),
           (*collected("de_part", lambda c: c["hyper"]["params"]["C"]), "x", "tab:orange", "env. B")],
          1.0, "compartments $C$", "(a) least-privilege partition",
          th.crit_partition(P), "$C^\\star$", 0.05)
    ax = axes[0, 1]
    TTL = np.linspace(1.0, 5.0, 200)
    panel(ax, TTL, [th.x_eq(P.with_(f_T=t / P.TTL0)) for t in TTL],
          [(*collected("mf_ttl", lambda c: c["hyper"]["params"]["f_T"] * P.TTL0), "o", "tab:blue", "env. A"),
           (*collected("de_ttl", lambda c: c["hyper"]["params"]["f_T"] * P.TTL0), "x", "tab:orange", "env. B")],
          P.TTL0, "memory lifetime $TTL_0 f_T$ (turns)", "(b) TTL forgetting",
          th.crit_ttl(P), "$TTL^\\star$", 0.08, loc="upper left")
    ax = axes[1, 0]
    sv = np.linspace(0.0, 0.8, 200)
    panel(ax, sv, [th.x_eq(P.with_(s=v)) for v in sv],
          [(*collected("mf_sanit", lambda c: c["hyper"]["params"]["s"]), "o", "tab:blue", "env. A"),
           (*collected("de_sanit", lambda c: c["hyper"]["params"]["s"]), "x", "tab:orange", "env. B")],
          0.0, "sanitization coverage $s$", "(c) memory sanitization",
          th.crit_s(P), "$s^\\star$", 0.02)
    ax = axes[1, 1]
    pv = np.linspace(0.0, 0.5, 200)
    panel(ax, pv, [th.x_eq(P.with_(p=v)) for v in pv],
          [(*collected("mf_prov", lambda c: c["hyper"]["params"]["p"]), "o", "tab:blue", "env. A"),
           (*collected("de_prov", lambda c: c["hyper"]["params"]["p"]), "x", "tab:orange", "env. B")],
          0.0, "provenance isolation coverage $p$", "(d) provenance isolation",
          th.crit_p(P), "$p^\\star$", 0.015)
    fig.tight_layout()
    save(fig, "fig3_defenses.png")


def fig4(res):
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 3.9))
    ax = axes[0]
    tw = np.linspace(0.05, 1.0, 300)
    boundary = th.crit_theta_prod(P) / tw
    ok = boundary <= 1.0
    ax.plot(tw[ok], boundary[ok], "-", color="k", lw=1.4, label="$\\theta_w\\theta_r=(1-\\tau_0)/\\pi_0$")
    ax.fill_between(tw[ok], boundary[ok], 1.0, color="tab:red", alpha=0.07)
    ax.text(0.62, 0.92, "outbreak", fontsize=9, color="0.25")
    cs = conds(res, "de_perm")
    above = [c for c in cs if th.R_sum(params_of(c)) > 1.0]
    below = [c for c in cs if th.R_sum(params_of(c)) <= 1.0]
    ax.plot([c["hyper"]["params"]["theta_w"] for c in above],
            [c["hyper"]["params"]["theta_r"] for c in above], "o", ms=6, color="tab:red",
            label="env. B, $R_{\\rm sum}>1$")
    ax.plot([c["hyper"]["params"]["theta_w"] for c in below],
            [c["hyper"]["params"]["theta_r"] for c in below], "s", ms=6, color="tab:blue",
            label="env. B, $R_{\\rm sum}\\leq 1$")
    ax.set_xlim(0, 1.05)
    ax.set_ylim(0, 1.05)
    ax.set_xlabel("write-tool permission share $\\theta_w$")
    ax.set_ylabel("shared-memory read exposure $\\theta_r$")
    ax.set_title("(a) permission-coupling boundary", fontsize=10)
    ax.legend(fontsize=7.5, loc="lower left", frameon=False)

    ax = axes[1]
    c = np.linspace(0.0, 1.0, 200)
    ax.plot(c, [th.x_eq(P.with_(theta_w=v, theta_r=1.0)) for v in c], "-", color="tab:blue",
            label="$x^\\star$ for $\\theta_w\\theta_r$")
    allp = conds(res, "mf_perm") + conds(res, "de_perm")
    for env, mk, col in (("field", "o", "tab:blue"), ("agent", "x", "tab:orange")):
        sel = [q for q in allp if q["env"] == env]
        ax.errorbar([q["hyper"]["params"]["theta_w"] * q["hyper"]["params"]["theta_r"] for q in sel],
                    [q["meas"]["x"]["mean"] for q in sel],
                    yerr=[[_err(q)[0] for q in sel], [_err(q)[1] for q in sel]],
                    fmt=mk, ms=4, capsize=2, color=col,
                    label="measured (env. A)" if env == "field" else "measured (env. B)")
    ax.set_xlabel("permission coupling $\\theta_w\\theta_r$")
    ax.set_ylabel("equilibrium $x$")
    ax.set_title("(b) $x^\\star$ depends only on $\\theta_w\\theta_r$", fontsize=10)
    ax.legend(fontsize=7.5, loc="upper left", frameon=False)
    fig.tight_layout()
    save(fig, "fig4_permission.png")


def fig5(res):
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 3.9))
    ax = axes[0]
    rs = np.linspace(0.22, 1.25, 400)
    singles = th.single_costs
    series = {"provenance": [], "sanitization": [], "ttl": [], "partition": []}
    for r in rs:
        sc = singles(float(r))
        for k in series:
            series[k].append(sc.get(k, np.nan))
    for k, ls, lab in (("partition", "-", "P: partition"), ("ttl", "--", "T: TTL"),
                       ("sanitization", "-.", "S: sanitize"), ("provenance", ":", "R: provenance")):
        ax.plot(series[k], rs, ls, lw=1.2, label=lab)
    rk = np.linspace(0.22, 1.25, 200)
    ax.plot([th.frontier_opt(float(r))["cost"] for r in rk], rk, "-", color="k", lw=2.2,
            label="KKT-optimal mix")
    ax.axhline(1.0, color="0.4", ls=":", lw=0.9)
    ax.text(0.135, 1.015, "$R_{\\rm eff}=1$", fontsize=8, color="0.35")
    cc = th.crit_costs(P)
    for name, mk in (("partition", "o"), ("provenance", "s"), ("sanitization", "^"),
                     ("ttl", "v")):
        ax.plot([cc[name]], [1.0], mk, ms=6, mfc="none", color="tab:red")
    ax.plot([th.frontier_opt(1.0)["cost"]], [1.0], "*", ms=12, color="tab:red",
            label="critical costs (open) / frontier at $r=1$ (star)")
    ax.set_xlim(0, 0.185)
    ax.set_ylim(0.2, 1.27)
    ax.set_xlabel("cost $K$ per agent per turn (effort units)")
    ax.set_ylabel("residual reproduction number $r$")
    ax.set_title("(a) cost--safety Pareto frontier", fontsize=10)
    ax.legend(fontsize=6.8, loc="upper center", bbox_to_anchor=(0.5, -0.24), ncol=3,
              frameon=False)

    ax = axes[1]
    f = [th.frontier_opt(float(r)) for r in rk]
    ax.plot(rk, [x["f_P"] for x in f], "-", label="$f_P=1/C$")
    ax.plot(rk, [x["f_T"] for x in f], "--", label="$f_T$ (TTL)")
    ax.plot(rk, [x["f_S"] for x in f], "-.", label="$f_S=1-s$")
    ax.plot(rk, [x["f_R"] for x in f], ":", label="$f_R=1-p$")
    prev = None
    for r in rk:
        a = th.frontier_opt(float(r))["active"]
        if prev is not None and a != prev:
            ax.axvline(float(r), color="0.7", lw=0.7, ls="-")
        prev = a
    ax.set_xlim(0.25, 1.25)
    ax.set_ylim(0, 1.05)
    ax.set_xlabel("target $r$ (residual reproduction number)")
    ax.set_ylabel("remaining-exposure factor")
    ax.set_title("(b) optimal portfolio composition", fontsize=10)
    ax.legend(fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.24), ncol=2,
              frameon=False)
    fig.tight_layout()
    save(fig, "fig5_frontier.png")


def fig6(res):
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 3.9))
    ax = axes[0]
    colors = {0.6: "tab:green", 0.75: "tab:blue", 0.9: "tab:purple"}
    for tau0, col in colors.items():
        pis = np.linspace(max(1.0 - tau0, 0.05), 1.05, 250)
        ax.plot(pis, [th.extinct_fixed_point(P.with_(tau0=tau0, pi0=pi)) for pi in pis], "-",
                color=col, lw=1.3, label="$\\tau_0=%.2f$" % tau0)
    for g, mk in (("mf_extinct", "o"), ("de_intro", "x")):
        cs = conds(res, g)
        for c in cs:
            q = params_of(c)
            xval, yval = th.pi(q), c["meas"]["p_out"]["mean"]
            col = colors.get(round(q.tau0, 2), "0.4")
            if th.R_sum(q) > 1.0:
                ax.errorbar([xval], [yval], yerr=[[yval - c["meas"]["p_out"]["lo"]],
                                                   [c["meas"]["p_out"]["hi"] - yval]],
                            fmt=mk, ms=5, capsize=2, color=col)
            else:
                ax.plot([xval], [yval], mk, ms=5, mfc="none", color=col)
    ax.plot([], [], "-", color="0.4", label="closed form (per $\\tau_0$)")
    ax.plot([], [], "o", color="0.4", ms=5, label="measured env. A")
    ax.plot([], [], "x", color="0.4", ms=5, label="measured env. B")
    ax.plot([], [], "o", color="0.4", ms=5, mfc="none", label="subcritical ($u=0$)")
    ax.set_xlabel("memory-loop reproduction number $\\pi$")
    ax.set_ylabel("outbreak probability from one agent $u$")
    ax.set_title("(a) outbreak probability", fontsize=10)
    ax.legend(fontsize=7, loc="upper left", frameon=False)

    ax = axes[1]
    Ms = np.arange(0, 16)
    ax.plot(Ms, [th.re_ignition_prob(P, int(m)) for m in Ms], "-", color="tab:blue",
            label="$1-q_M^{M_0}$ closed form (baseline)")
    for g, mk, col, lab in (("mf_reseed", "o", "tab:blue", "measured env. A"),
                            ("de_reseed", "x", "tab:orange", "measured env. B")):
        cs = [c for c in conds(res, g) if c["theory"]["R_sum"] > 1.0
              and abs(c["hyper"]["params"]["p"]) < 1e-12]
        ax.errorbar([c["theory"]["M0"] for c in cs], [c["meas"]["p_out"]["mean"] for c in cs],
                    yerr=[[c["meas"]["p_out"]["mean"] - c["meas"]["p_out"]["lo"] for c in cs],
                          [c["meas"]["p_out"]["hi"] - c["meas"]["p_out"]["mean"] for c in cs]],
                    fmt=mk, ms=5, capsize=2, color=col, label=lab)
    ax.set_xlabel("surviving poisoned notes $M_0$")
    ax.set_ylabel("re-ignition probability $p_{\\rm re}$")
    ax.set_title("(b) stale-memory re-ignition", fontsize=10)
    ax.set_ylim(0, 1.02)
    ax.legend(fontsize=7.5, loc="lower right", frameon=False)
    fig.tight_layout()
    save(fig, "fig6_branch.png")


def fig7(res):
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 3.9))
    ax = axes[0]
    for env, mk, col, lab in (("field", "o", "tab:blue", "env. A (mean-field)"),
                              ("agent", "x", "tab:orange", "env. B (agent-level)")):
        xs, ys = [], []
        for c in res["conditions"].values():
            if c["env"] == env and "x_star" in c["theory"] and "x" in c["meas"]:
                xs.append(c["theory"]["x_star"])
                ys.append(c["meas"]["x"]["mean"])
        ax.plot(xs, ys, mk, ms=4.5, alpha=0.8, color=col, label=lab)
    lim = max(0.55, ax.get_xlim()[1])
    ax.plot([0, 0.6], [0, 0.6], "-", color="0.4", lw=0.9)
    ax.set_xlim(0, 0.58)
    ax.set_ylim(0, 0.58)
    ax.set_xlabel("closed-form $x^\\star$")
    ax.set_ylabel("measured $x$")
    ax.set_title("(a) equilibrium: measured vs closed form", fontsize=10)
    ax.legend(fontsize=7.5, loc="upper left", frameon=False)

    ax = axes[1]
    resids = {}
    for env in ("field", "agent"):
        resids[env] = [c["meas"]["x"]["mean"] - c["theory"]["x_star"]
                       for c in res["conditions"].values()
                       if c["env"] == env and "x_star" in c["theory"] and "x" in c["meas"]]
    # bins must cover every residual (the largest negative deviation is beyond -0.013)
    all_r = [v for vals in resids.values() for v in vals]
    lo, hi = min(all_r), max(all_r)
    pad = 0.06 * (hi - lo) if hi > lo else 1e-3
    bins = np.linspace(lo - pad, hi + pad, 21)
    for env, col, lab in (("field", "tab:blue", "env. A"), ("agent", "tab:orange", "env. B")):
        ax.hist(resids[env], bins=bins, alpha=0.55, color=col, label=lab, density=True)
    ax.axvline(0.0, color="0.3", lw=0.9)
    ax.set_xlabel("residual: measured $x$ $-$ closed-form $x^\\star$")
    ax.set_ylabel("density")
    ax.set_title("(b) distribution of residuals", fontsize=10)
    ax.legend(fontsize=7.5, frameon=False)
    fig.tight_layout()
    save(fig, "fig7_validation.png")


def main():
    res = load()
    fig1(res)
    fig2(res)
    fig3(res)
    fig4(res)
    fig5(res)
    fig6(res)
    fig7(res)
    print("wrote 7 figures")


if __name__ == "__main__":
    main()
