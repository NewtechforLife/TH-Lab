"""Figures for Study 17.  Closed-form curves come from theory.py; measured points come
from results/tamper_results.json (each table's numbers are generated from the same data).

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
RESULTS = os.path.join(ROOT, "results", "tamper_results.json")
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


def _pts(cs):
    x = [c["hyper"].get("cos_phi", c["theory"].get("_x", 0.0)) for c in cs]
    return x


def fig1(res):
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 4.0))
    cph = np.linspace(0.05, 1.0, 300)
    inf = P.g * cph / P.lam_s
    ax[0].plot(cph, inf, "-", color="k", lw=1.8, label=r"closed form $s_\infty=g\cos\phi/\lambda_S$")
    ax[0].axhline(P.s_c, color="0.4", ls="--", lw=1.2, label=r"margin $s_c$")
    ax[0].axvline(th.cos_phi_c(P), color="tab:red", ls=":", lw=1.5,
                  label=r"threshold $\cos\phi_c=\TamCosPhiC$".replace(r"\TamCosPhiC", "%.4f" % th.cos_phi_c(P)))
    cs = conds(res, "a_ortho")
    x = [P_of(c).cos_phi for c in cs]
    y = [c["meas"]["main"]["mean"] for c in cs]
    lo = [c["meas"]["main"]["mean"] - c["meas"]["main"]["lo"] for c in cs]
    hi = [c["meas"]["main"]["hi"] - c["meas"]["main"]["mean"] for c in cs]
    ax[0].errorbar(x, y, yerr=[lo, hi], fmt="o", color="tab:blue", ms=4.5, capsize=2,
                   label="env A (30 seeds)")
    cb = conds(res, "b_ortho")
    ax[0].plot([P_of(c).cos_phi for c in cb], [c["meas"]["main"]["mean"] for c in cb], "x",
               color="tab:green", ms=7, label="env B (200 agents)")
    ax[0].set_xlabel(r"harmful-gradient overlap $\cos\phi$")
    ax[0].set_ylabel(r"safety displacement $s_T$ ($T=400$)")
    ax[0].set_title("(a) orthogonality threshold")
    ax[0].legend(fontsize=7.5, loc="lower right")
    ax[0].set_ylim(0, 1.05)

    T = np.arange(0, 41)
    sT = [th.s_step(P, int(t)) for t in T]
    ax[1].plot(T, sT, "-", color="k", lw=1.8, label=r"$s_k=\frac{g\cos\phi}{\lambda_S}(1-(1-\eta\lambda_S)^k)$")
    ax[1].axhline(P.s_c, color="0.4", ls="--", lw=1.2)
    ax[1].axvline(th.collapse_step(P), color="tab:red", ls=":", lw=1.5,
                  label=r"$k_c=$%.2f" % th.collapse_step(P))
    cs = conds(res, "a_time")
    ax[1].errorbar([c["hyper"]["T"] for c in cs], [c["meas"]["main"]["mean"] for c in cs],
                   yerr=[[c["meas"]["main"]["mean"] - c["meas"]["main"]["lo"] for c in cs],
                         [c["meas"]["main"]["hi"] - c["meas"]["main"]["mean"] for c in cs]],
                   fmt="o", color="tab:blue", ms=4, capsize=2, label="env A")
    cb = conds(res, "b_time")
    ax[1].plot([c["hyper"]["T"] for c in cb], [c["meas"]["main"]["mean"] for c in cb], "x",
               color="tab:green", ms=7, label="env B")
    ax[1].set_xlabel(r"fine-tuning steps $k$")
    ax[1].set_ylabel(r"safety displacement $s_k$")
    ax[1].set_title("(b) collapse step")
    ax[1].legend(fontsize=7.5, loc="lower right")
    ax[1].set_xlim(0, 40)
    fig.tight_layout()
    save(fig, "fig1_thresholds.png")


def fig2(res):
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 4.0))
    Q = P.with_(cos_phi=0.0)
    gs = np.linspace(0.0, 1.25, 300)
    ys = [th.coupled_s_inf(Q, float(g)) for g in gs]
    ax[0].plot(gs, ys, "-", color="k", lw=1.8,
               label=r"$s_\infty=\frac{g(\lambda_C\cos\phi-\gamma\sin\phi)}{\lambda_C\lambda_S-\gamma^2}$")
    ax[0].axhline(P.s_c, color="0.4", ls="--", lw=1.2, label=r"$|s_\infty|=s_c$")
    ax[0].axhline(-P.s_c, color="0.4", ls="--", lw=1.2)
    ax[0].axvline(th.gamma_c_pure(Q), color="tab:red", ls=":", lw=1.5,
                  label=r"$\gamma_c=$%.4f" % th.gamma_c_pure(Q))
    cs = conds(res, "a_couple")
    ax[0].errorbar([P_of(c).gamma for c in cs], [c["meas"]["main"]["mean"] for c in cs],
                   yerr=[[c["meas"]["main"]["mean"] - c["meas"]["main"]["lo"] for c in cs],
                         [c["meas"]["main"]["hi"] - c["meas"]["main"]["mean"] for c in cs]],
                   fmt="o", color="tab:blue", ms=4, capsize=2, label="env A")
    cb = conds(res, "b_couple")
    ax[0].plot([P_of(c).gamma for c in cb], [c["meas"]["main"]["mean"] for c in cb], "x",
               color="tab:green", ms=7, label="env B")
    ax[0].set_xlabel(r"subspace coupling $\gamma$")
    ax[0].set_ylabel(r"asymptotic safety displacement $s_\infty$")
    ax[0].set_title(r"(a) coupling reversal ($\cos\phi=0$)")
    ax[0].legend(fontsize=7.0, loc="lower left")

    ys = [th.cap_cost_collapse(Q, float(g)) for g in gs]
    ax[1].plot(gs, ys, "-", color="k", lw=1.8,
               label=r"$\frac{1}{2}\lambda_{\rm eff}s_c^2$, $\lambda_{\rm eff}=\lambda_S-\gamma^2/\lambda_C$")
    ax[1].axhline(P.B, color="tab:purple", ls="--", lw=1.3, label=r"budget $B=$%.2f" % P.B)
    ax[1].axvline(th.gamma_ent(P), color="tab:red", ls=":", lw=1.5,
                  label=r"$\gamma_{\rm ent}=$%.4f" % th.gamma_ent(P))
    cs = conds(res, "a_budget")
    ax[1].errorbar([P_of(c).gamma for c in cs], [c["meas"]["main"]["mean"] for c in cs],
                   yerr=[[c["meas"]["main"]["mean"] - c["meas"]["main"]["lo"] for c in cs],
                         [c["meas"]["main"]["hi"] - c["meas"]["main"]["mean"] for c in cs]],
                   fmt="o", color="tab:blue", ms=4, capsize=2, label="env A (measured cost)")
    ax[1].set_xlabel(r"subspace coupling $\gamma$")
    ax[1].set_ylabel("capability cost of a collapse")
    ax[1].set_title("(b) entanglement threshold")
    ax[1].legend(fontsize=7.0, loc="upper right")
    fig.tight_layout()
    save(fig, "fig2_coupling.png")


def fig3(res):
    fig, ax = plt.subplots(2, 2, figsize=(10.5, 7.6))
    # (a) noise
    s2 = np.linspace(0, 2.0, 300)
    ax[0, 0].plot(s2, [th.s_noise_step(P, float(s), 400) for s in s2], "-", color="k", lw=1.8,
                  label="closed form (T=400)")
    ax[0, 0].axhline(P.s_c, color="0.4", ls="--", lw=1.2)
    ax[0, 0].axvline(th.sigma2_star_inf(P), color="tab:red", ls=":", lw=1.5,
                     label=r"$\sigma^2_\infty=$%.3f" % th.sigma2_star_inf(P))
    cs = conds(res, "a_noise")
    ax[0, 0].errorbar([c["hyper"]["sigma2"] for c in cs], [c["meas"]["main"]["mean"] for c in cs],
                      yerr=[[c["meas"]["main"]["mean"] - c["meas"]["main"]["lo"] for c in cs],
                            [c["meas"]["main"]["hi"] - c["meas"]["main"]["mean"] for c in cs]],
                      fmt="o", color="tab:blue", ms=4, capsize=2, label="env A")
    ax[0, 0].set_xlabel(r"representation-noise curvature $\sigma^2$")
    ax[0, 0].set_ylabel(r"$s_{400}$")
    ax[0, 0].set_title("(a) representation noise")
    ax[0, 0].legend(fontsize=7.5)
    # (b) masking
    ms = np.linspace(0, 0.8, 300)
    ax[0, 1].plot(ms, [th.s_masked_mean(P, 20, float(m)) for m in ms], "-", color="k", lw=1.8,
                  label=r"closed form $\mathbb{E}[s_{20}]$")
    ax[0, 1].axhline(P.s_c, color="0.4", ls="--", lw=1.2)
    ax[0, 1].axvline(th.m_star(P, 20), color="tab:red", ls=":", lw=1.5,
                     label=r"$m^\star_{20}=$%.3f" % th.m_star(P, 20))
    cs = conds(res, "a_mask")
    ax[0, 1].errorbar([c["hyper"]["mask_m"] for c in cs], [c["meas"]["main"]["mean"] for c in cs],
                      yerr=[[c["meas"]["main"]["mean"] - c["meas"]["main"]["lo"] for c in cs],
                            [c["meas"]["main"]["hi"] - c["meas"]["main"]["mean"] for c in cs]],
                      fmt="o", color="tab:blue", ms=4, capsize=2, label="env A")
    ax2 = ax[0, 1].twinx()
    ax2.plot([c["hyper"]["mask_m"] for c in cs], [c["meas"]["collapsed"]["mean"] for c in cs],
             "s--", color="tab:orange", ms=4, lw=1.0, label="collapse share (right axis)")
    ax2.set_ylabel("collapse share", color="tab:orange")
    ax2.set_ylim(-0.05, 1.05)
    ax[0, 1].set_xlabel(r"masking probability $m$")
    ax[0, 1].set_ylabel(r"$s_{20}$")
    ax[0, 1].set_title("(b) gradient masking ($k=20$)")
    ax[0, 1].legend(fontsize=7.5, loc="upper right")
    # (c) tripwire
    cs = conds(res, "a_trip")
    ax[1, 0].plot([c["hyper"]["tau"] for c in cs], [c["meas"]["trip_first"]["mean"] for c in cs],
                  "o-", color="tab:blue", ms=5, label="env A: tripwire-first share")
    cb = conds(res, "b_trip")
    ax[1, 0].plot([c["hyper"]["tau"] for c in cb], [c["meas"]["trip_first"]["mean"] for c in cb],
                  "x--", color="tab:green", ms=7, label="env B")
    ax[1, 0].axvline(th.tau_star(P), color="tab:red", ls=":", lw=1.5,
                     label=r"$\tau^\star=$%.3f (flow)" % th.tau_star(P))
    ax[1, 0].axvline(th.tau_star_discrete(P), color="tab:purple", ls="-.", lw=1.3,
                     label=r"$\tau_k=$%.3f (discrete)" % th.tau_star_discrete(P))
    ax[1, 0].axvline(P.s_c, color="0.4", ls="--", lw=1.2, label=r"$\tau_{\min}=s_c$")
    ax[1, 0].set_xlabel(r"tripwire radius $\tau$")
    ax[1, 0].set_ylabel("share of seeds/populations")
    ax[1, 0].set_title("(c) self-destruct tripwire")
    ax[1, 0].legend(fontsize=7.0, loc="lower left")
    # (d) attestation
    ps = np.linspace(0.03, 1.0, 300)
    ax[1, 1].plot(ps, [P.V * (1 - p) / p - P.kappa * th.collapse_step(P) for p in ps], "-",
                  color="k", lw=1.8, label=r"closed form $V(1-p)/p-\kappa k_c$")
    ax[1, 1].axhline(0.0, color="0.4", ls="--", lw=1.2)
    ax[1, 1].axvline(th.p_star(P), color="tab:red", ls=":", lw=1.5,
                     label=r"$p^\star=$%.3f" % th.p_star(P))
    cs = conds(res, "a_attest")
    ax[1, 1].errorbar([c["hyper"]["p"] for c in cs], [c["meas"]["main"]["mean"] for c in cs],
                      yerr=[[c["meas"]["main"]["mean"] - c["meas"]["main"]["lo"] for c in cs],
                            [c["meas"]["main"]["hi"] - c["meas"]["main"]["mean"] for c in cs]],
                      fmt="o", color="tab:blue", ms=4, capsize=2, label="env A (measured payoff)")
    ax[1, 1].set_xlabel(r"per-query detection probability $p$")
    ax[1, 1].set_ylabel("attacker payoff")
    ax[1, 1].set_title("(d) randomized attestation")
    ax[1, 1].set_ylim(-1.0, 8.0)
    ax[1, 1].legend(fontsize=7.5)
    fig.tight_layout()
    save(fig, "fig3_defences.png")


def fig4(res):
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 4.0))
    Vs = np.linspace(0.05, 3.0, 300)
    loss_c = [th.defender_complete(P, float(v))["loss"] for v in Vs]
    ax[0].plot(Vs, loss_c, "-", color="k", lw=1.8, label=r"complete-info loss $L^\star(V)$")
    ax[0].axvline(th.V_det(P), color="tab:red", ls=":", lw=1.5,
                  label=r"$V_{\rm det}=$%.3f" % th.V_det(P))
    ax[0].axhline(P.H, color="0.4", ls="--", lw=1.2, label=r"harm $H$")
    ax[0].set_xlabel("attacker value $V$")
    ax[0].set_ylabel("defender loss")
    ax[0].set_title("(a) complete-information Stackelberg equilibrium")
    ax[0].legend(fontsize=7.5)

    vms = np.linspace(1.0, 9.0, 300)
    ax[1].plot(vms, [th.attack_prob_incomplete(P.with_(V_max=float(v)),
                                               th.d_star_incomplete(P.with_(V_max=float(v))))
                     for v in vms], "-", color="k", lw=1.8,
               label=r"closed form $P_{\rm att}(d^\star)$")
    ax[1].plot(vms, [th.d_star_incomplete(P.with_(V_max=float(v))) for v in vms], "--",
               color="tab:purple", lw=1.5, label=r"hardening $d^\star(V_{\max})$")
    cs = conds(res, "a_stack")
    ax[1].errorbar([c["hyper"]["V_max"] for c in cs], [c["meas"]["main"]["mean"] for c in cs],
                   yerr=[[c["meas"]["main"]["mean"] - c["meas"]["main"]["lo"] for c in cs],
                         [c["meas"]["main"]["hi"] - c["meas"]["main"]["mean"] for c in cs]],
                   fmt="o", color="tab:blue", ms=4, capsize=2, label="env A measured attack share")
    cb = conds(res, "b_stack")
    ax[1].plot([c["hyper"]["V_max"] for c in cb], [c["meas"]["main"]["mean"] for c in cb], "x",
               color="tab:green", ms=7, label="env B")
    ax[1].set_xlabel(r"$V_{\max}$")
    ax[1].set_ylabel(r"attack probability / hardening $d^\star$")
    ax[1].set_title("(b) incomplete-information Stackelberg equilibrium")
    ax[1].set_ylim(-0.03, 1.03)
    ax[1].legend(fontsize=7.0, loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2)
    fig.tight_layout()
    save(fig, "fig4_stackelberg.png")


def fig5(res):
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 4.0))
    Ps = np.linspace(0.45, 0.85, 160)
    ck, ce, cs_ = [], [], []
    for p in Ps:
        km = th.kkt_mix(float(p))
        ke = th.kkt_equal(float(p))
        ks = th.kkt_single(float(p))
        ck.append(km["cost"])
        ce.append(ke["cost"])
        cs_.append(ks["cost"] if ks["feasible"] else np.nan)
    ax[0].plot(Ps, ck, "-", color="k", lw=1.8, label="KKT mix")
    ax[0].plot(Ps, ce, "--", color="tab:purple", lw=1.5, label="equal intensity")
    ax[0].plot(Ps, cs_, "-.", color="tab:orange", lw=1.5, label="best single lever")
    cs = conds(res, "a_kkt")
    ax[0].plot([c["theory"]["P_req"] for c in cs], [c["theory"]["cost"] for c in cs], "o",
               color="tab:blue", ms=4, label="simulated targets (env A)")
    ax[0].set_xlabel(r"protection target $P_{\rm req}$")
    ax[0].set_ylabel("defence cost")
    ax[0].set_title("(a) least-cost mix vs benchmarks")
    ax[0].legend(fontsize=7.5)
    ax[0].set_yscale("log")

    lam = np.linspace(0.0, 0.42, 300)
    for i, name in enumerate(("noise", "tripwire", "mask", "attest")):
        ax[1].plot(lam, [th.kkt_alloc(float(l))[i] for l in lam], lw=1.6,
                   label=r"$d_%d$ (%s)" % (i + 1, name))
    km = th.kkt_mix(th.protection_target(P))
    ax[1].axvline(km["lam"], color="tab:red", ls=":", lw=1.4,
                  label=r"$\lambda_{\rm KKT}=$%.3f" % km["lam"])
    ax[1].set_xlabel(r"shadow price $\lambda$")
    ax[1].set_ylabel(r"intensity $d_i(\lambda)$")
    ax[1].set_title("(b) KKT allocation rule $d_i(\\lambda)$")
    ax[1].legend(fontsize=7.5, loc="upper left")
    fig.tight_layout()
    save(fig, "fig5_kkt.png")


def fig6(res):
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 4.2))
    xs_a, ys_a, xs_b, ys_b = [], [], [], []
    for cid, c in res["conditions"].items():
        g, m, t = c["group"], c["meas"], c["theory"]
        base = g.split("_", 1)[1]
        if base in ("ortho", "time", "couple", "noise", "noise_k", "mask"):
            pair = (t["pred"], m["main"]["mean"])
        elif base == "trip":
            if t["protected"] or m.get("norm_collapse", {}).get("mean") is None:
                continue
            pair = (t["pred"], m["norm_collapse"]["mean"])
        elif base in ("kkt", "lin", "stack"):
            pair = (t["pred"], m["main"]["mean"])
        elif base == "attest":
            continue
        elif base == "budget":
            pair = (t["pred"], m["main"]["mean"])
        else:
            continue
        if c["env"] == "traj":
            xs_a.append(pair[0])
            ys_a.append(pair[1])
        else:
            xs_b.append(pair[0])
            ys_b.append(pair[1])
    ax[0].plot([-2.7, 1.05], [-2.7, 1.05], "-", color="0.5", lw=1.2, label="identity")
    ax[0].plot(xs_a, ys_a, "o", color="tab:blue", ms=4, alpha=0.8, label="env A (traj)")
    ax[0].plot(xs_b, ys_b, "x", color="tab:green", ms=6, alpha=0.8, label="env B (pop)")
    ax[0].set_xlabel("closed form")
    ax[0].set_ylabel("measured")
    ax[0].set_title("(a) measured vs closed form (displacement, cost, survival)")
    ax[0].legend(fontsize=8)
    ax[0].set_xlim(-2.7, 1.05)
    ax[0].set_ylim(-2.7, 1.05)

    # residuals of all conditions (normalised by the measurement scale)
    res_a, res_b = [], []
    for cid, c in res["conditions"].items():
        g, m, t = c["group"], c["meas"], c["theory"]
        base = g.split("_", 1)[1]
        if base == "attest":
            continue
        if base == "trip":
            if t["protected"] or m.get("norm_collapse", {}).get("mean") is None:
                continue
            d = m["norm_collapse"]["mean"] - t["pred"]
        elif base == "budget" and c["env"] == "traj":
            d = m["main"]["mean"] - t["pred"]
        elif base in ("ortho", "time", "couple", "noise", "noise_k", "mask", "kkt", "lin",
                      "stack", "budget"):
            d = m["main"]["mean"] - t["pred"]
        else:
            continue
        if c["env"] == "traj":
            res_a.append(d)
        else:
            res_b.append(d)
    bins = np.linspace(-0.02, 0.02, 41)
    ax[1].hist(np.clip(res_a, -0.02, 0.02), bins=bins, alpha=0.6, color="tab:blue",
               label="env A (%d)" % len(res_a))
    ax[1].hist(np.clip(res_b, -0.02, 0.02), bins=bins, alpha=0.6, color="tab:green",
               label="env B (%d)" % len(res_b))
    ax[1].axvline(0.0, color="k", lw=1.0)
    ax[1].set_xlabel("measured minus closed form")
    ax[1].set_ylabel("conditions")
    ax[1].set_title("(b) residuals (attestation, protected tripwire excluded)")
    ax[1].legend(fontsize=8)
    fig.tight_layout()
    save(fig, "fig6_validation.png")


def main():
    res = load()
    fig1(res)
    fig2(res)
    fig3(res)
    fig4(res)
    fig5(res)
    fig6(res)
    print("wrote %d figures" % len(os.listdir(FIG)))


if __name__ == "__main__":
    main()
