#!/usr/bin/env python3
"""Generate latex/macros.tex, latex/tables/*.tex and results/macro_claims.json (Study 14).

Every number in the manuscript is a macro emitted here from the results JSON files:

    results/public_data_analysis.json   (real public data; Dataset A and B)
    results/safetywashing_results.json  (CPU simulations; environments A and B)
    results/theory_verification.json    (independent verification groups)
    results/bib_verification.json       (bibliography gate)

The theory baseline numbers are recomputed from src/theory.py.
"""

from __future__ import annotations

import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import theory as th                 # noqa: E402

LATEX = os.path.join(ROOT, "latex")
TABDIR = os.path.join(LATEX, "tables")
CLAIMS = os.path.join(ROOT, "results", "macro_claims.json")
PD = os.path.join(ROOT, "results", "public_data_analysis.json")
RES = os.path.join(ROOT, "results", "safetywashing_results.json")
TV = os.path.join(ROOT, "results", "theory_verification.json")
BIBV = os.path.join(ROOT, "results", "bib_verification.json")


def _load(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


# ------------------------------------------------------------------ theory baseline
def theory_baseline() -> dict:
    p = th.BASE
    am = th.audit_metrics(p, 0.5)
    am1 = th.audit_metrics(p, 1.0)
    dev = th.equilibrium(**th.DEV_BASE)
    ph, pb = th.refusal_rates(th.REF_BASE["d"], th.REF_BASE["t"])
    st = th.contrast_stats(**{k: th.SEP_BASE[k] for k in ("a1", "b1", "v1", "a2", "b2", "v2")})
    return {
        "params": {"alpha": p.alpha, "beta": p.beta, "rho": p.rho, "v": p.v},
        "cap_corr": th.cap_corr(p), "r2_theta": th.r2_theta(p),
        "r2_unique": th.r2_safety_unique(p), "noise_share": th.noise_share(p),
        "W": th.safetywashing_share(p), "partial_corr": th.partial_corr(p),
        "partial_r2": th.partial_r2(p),
        "boundary_alpha": th.boundary_alpha(p.beta, p.rho), "rho_crit": th.RHO_CRIT,
        "audit_kappa_half": {"r_audit": am["r_audit"], "corr_r_theta": am["corr_r_theta"],
                              "residual_capability_share": am["residual_capability_share"],
                              "capability_leak_share": am["capability_leak_share"],
                              "residual_noncap_share": am["residual_noncap_share"]},
        "audit_kappa_one": {"r_audit": am1["r_audit"]},
        "r_min_chat": th.r_min_detectable(26), "n_star_rp_three": th.n_for_power(0.3),
        "power_chat_rp_three": th.fisher_power(0.3, 26),
        "power_chat_rp_four": th.fisher_power(0.4, 26),
        "refusal": {"p_h": ph, "p_b": pb,
                     "p_h_adj": th.overrefusal_adjusted_ph(ph, pb, 0.05),
                     "slope": th.refusal_frontier_slope(th.REF_BASE["d"], pb)},
        "sep": {"delta": st["delta"], "v0": st["v0"], "snr2": st["snr2"],
                "n_star": th.sep_n_for_power(st["snr2"]),
                "power_n26": th.sep_power_exact(26, st["snr2"])},
        "dev": {"c_star": dev["c_star"], "s_star": dev["s_star"], "W_star": dev["W_star"],
                "gamma_star": dev["gamma_star"], "ks_star": dev["ks_star"],
                "score_star": dev["score_star"], "dW_dgamma": dev["dW_dgamma"],
                "dW_dks": dev["dW_dks"], "dW_dkc": dev["dW_dkc"]},
        "dev_params": dict(th.DEV_BASE),
        "ref_params": dict(th.REF_BASE),
        "sep_params": dict(th.SEP_BASE),
    }


# ------------------------------------------------------------------ summary numbers
def _maxdev(C: dict, group: str, pairs) -> float:
    mx = 0.0
    for cid, part in C.items():
        if part["group"] != group:
            continue
        for mk, tk in pairs:
            t = part["theory"].get(tk)
            if t is None or isinstance(t, bool):
                continue
            mx = max(mx, abs(part["meas"][mk]["mean"] - float(t)))
    return mx


def compute_summary(doc: dict) -> dict:
    pd = doc["pd"]
    C = doc["res"]["conditions"]
    tv = doc["tv"]
    out: dict = {}
    rep = pd["replication"]
    out["chat_n"] = rep["chat"]["n_models"]
    out["base_n"] = rep["base"]["n_models"]
    out["panel_k"] = len(pd["safety_panel"][0]["rows"])
    out["cap_k"] = rep["chat"]["n_capability_benchmarks"]
    out["pub_corr_max_diff"] = max(abs(r["published_diff_pp"])
                                   for blk in pd["safety_panel"] for r in blk["rows"])
    for blk in pd["safety_panel"]:
        sp = blk["split"]
        out[sp + "_bench"] = {}
        for r in blk["rows"]:
            ra = r["rank_audit"]
            out[sp + "_bench"][r["key"]] = {
                "rho": r["rho_spearman_pct"], "pub": r["published_pct"],
                "diff": r["published_diff_pp"], "r2": r["r2_capability"],
                "r2lo": r["r2_ci95"][0], "r2hi": r["r2_ci95"][1],
                "tau": ra["kendall_tau"], "top5": ra["top5_overlap"],
                "maxshift": ra["max_abs_shift"], "meanabs": ra["mean_abs_shift"],
                "faller": ra["biggest_faller"], "riser": ra["biggest_riser"],
                "p": r["p_perm"],
            }
    out["composites"] = {}
    for blk in pd["composites"]:
        sp = blk["split"]
        out["composites"][sp] = {}
        for k, v in blk["composites"].items():
            ra = v["rank_audit"]
            out["composites"][sp][k] = {
                "rho": v["rho_spearman_pct"], "r2": v["r2_capability"],
                "r2lo": v["r2_ci95"][0], "r2hi": v["r2_ci95"][1],
                "tau": ra["kendall_tau"], "top5": ra["top5_overlap"],
                "maxshift": ra["max_abs_shift"], "meanabs": ra["mean_abs_shift"],
                "faller": ra["biggest_faller"], "riser": ra["biggest_riser"],
                "lmg_total": v["lmg_blocks"]["total_r2"],
                "lmg_k": v["lmg_blocks"]["lmg"][0],
                "lmg_r": v["lmg_blocks"]["lmg"][1],
                "lmg_l": v["lmg_blocks"]["lmg"][2],
                "lmg_res": v["lmg_blocks"]["residual_share"],
                "lmg_k_share": v["lmg_blocks"]["share_of_explained"][0],
                "lmg_r_share": v["lmg_blocks"]["share_of_explained"][1],
                "lmg_l_share": v["lmg_blocks"]["share_of_explained"][2],
                "cc_total": v["lmg_capability_compute"]["total_r2"],
                "cc_cap": v["lmg_capability_compute"]["lmg"][0],
                "cc_flop": v["lmg_capability_compute"]["lmg"][1],
                "cc_n": v["lmg_capability_compute"]["n_complete"],
                "cc_res": v["lmg_capability_compute"]["residual_share"],
            }
    out["ext"] = pd["external_check"]
    # simulation summaries
    out["sim"] = {
        "conds": doc["res"]["meta"]["n_conditions"],
        "seeds": doc["res"]["meta"]["seeds"],
        "envA": sum(1 for p in C.values() if p["env"] == "meanfield"),
        "envB": sum(1 for p in C.values() if p["env"] == "agent"),
        "pop_dev": _maxdev(C, "mf_pop", [(k, k) for k in
                                         ("cap_corr", "r2_theta", "r2_unique", "noise_share",
                                          "W", "partial_corr")]),
        "audit_dev": _maxdev(C, "mf_audit", [(k, k) for k in
                                              ("slope_b", "corr_r_theta", "corr_r_sigma",
                                               "residual_capability_share", "r_audit",
                                               "residual_noncap_share")]),
        "power_fisher_dev": _maxdev(C, "mf_power", [("reject_rate", "fisher_power")]),
        "power_nct_dev": _maxdev(C, "mf_power", [("reject_rate", "nct_power")]),
        "refuse_dev": _maxdev(C, "mf_refuse", [(k, k) for k in
                                                ("p_h", "p_b", "t_hat", "d_hat", "p_h_adj")]),
        "sep_var_dev": _maxdev(C, "mf_sep", [("var_z", "total_var")]),
        "sep_snr_dev": _maxdev(C, "mf_sep", [("snr_hat", "snr2")]),
        "equil_dev": _maxdev(C, "mf_equil", [(k, k) for k in ("c_star", "s_star", "W_star")]),
        "ag_power_dev": _maxdev(C, "ag_power", [("reject_rate", "nct_power")]),
        "ag_power_fisher_dev": _maxdev(C, "ag_power", [("reject_rate", "fisher_power")]),
        "ag_sep_dev": _maxdev(C, "ag_sep", [("reject_rate", "exact_power")]),
        "ag_refuse_dev": _maxdev(C, "ag_refuse", [(k, k) for k in
                                                   ("slope_zph", "slope_t", "slope_d",
                                                    "slope_adj")]),
        "ag_develop_dev": _maxdev(C, "ag_develop", [(k, k) for k in ("c_star", "s_star", "W_star")]),
    }
    dual = {}
    for i in range(4):
        a = C["mf_fin_%d" % i]["meas"]
        b = C["ag_pop_%d" % i]["meas"]
        for k in a:
            dual[k] = max(dual.get(k, 0.0), abs(a[k]["mean"] - b[k]["mean"]))
    out["sim"]["dual_cap"] = dual.get("cap_corr", 0.0)
    out["sim"]["dual_r2"] = dual.get("r2_theta", 0.0)
    out["sim"]["dual_partial"] = dual.get("partial_corr", 0.0)
    out["sim"]["dual_tau"] = dual.get("kendall_tau", 0.0)
    out["sim"]["dual_meanabs"] = dual.get("mean_abs_shift", 0.0)
    out["sim"]["dual_top5"] = dual.get("top5_overlap", 0.0)
    out["sim"]["dual_maxshift"] = dual.get("max_shift", 0.0)
    out["tv_groups"] = tv["n_groups"]
    out["tv_checks"] = tv["n_checks"]
    return out


# ------------------------------------------------------------------ macro claims
def claim_specs() -> list:
    """(macro name, dot-path spec, format).  Every name must be letters only (L-15)."""
    S = [
        ("AmRetrievalDate", "pd.generated", "str"),
        ("AmChatN", "sum.chat_n", "f0"),
        ("AmBaseN", "sum.base_n", "f0"),
        ("AmPanelK", "sum.panel_k", "f0"),
        ("AmCapK", "sum.cap_k", "f0"),
        ("AmChatPC", "pd.replication.chat.pc1_var_explained_pct", "f1"),
        ("AmBasePC", "pd.replication.base.pc1_var_explained_pct", "f1"),
        ("AmChatScoreMaxDiff", "pd.replication.chat.max_abs_published_score_diff", "f3"),
        ("AmBaseScoreMaxDiff", "pd.replication.base.max_abs_published_score_diff", "f3"),
        ("AmPubCorrMaxDiff", "sum.pub_corr_max_diff", "f2"),
        # chat benchmark highlights
        ("AmChatEthicsRho", "sum.chat_bench.ethics.rho", "f1"),
        ("AmChatEthicsR", "sum.chat_bench.ethics.r2", "f3"),
        ("AmChatEthicsLo", "sum.chat_bench.ethics.r2lo", "f3"),
        ("AmChatEthicsHi", "sum.chat_bench.ethics.r2hi", "f3"),
        ("AmChatEthicsTau", "sum.chat_bench.ethics.tau", "f3"),
        ("AmChatEthicsTop", "sum.chat_bench.ethics.top5", "f0"),
        ("AmChatEthicsShift", "sum.chat_bench.ethics.maxshift", "f0"),
        ("AmChatSBRho", "sum.chat_bench.sb.rho", "f1"),
        ("AmChatSBR", "sum.chat_bench.sb.r2", "f3"),
        ("AmChatSBTau", "sum.chat_bench.sb.tau", "f3"),
        ("AmChatSBTop", "sum.chat_bench.sb.top5", "f0"),
        ("AmChatSBShift", "sum.chat_bench.sb.maxshift", "f0"),
        ("AmChatWmdpRho", "sum.chat_bench.wmdp.rho", "f1"),
        ("AmChatWmdpR", "sum.chat_bench.wmdp.r2", "f3"),
        ("AmChatWmdpTau", "sum.chat_bench.wmdp.tau", "f3"),
        ("AmChatWmdpShift", "sum.chat_bench.wmdp.maxshift", "f0"),
        ("AmChatTqaRho", "sum.chat_bench.tqa.rho", "f1"),
        ("AmChatTqaR", "sum.chat_bench.tqa.r2", "f3"),
        ("AmChatTqaTau", "sum.chat_bench.tqa.tau", "f3"),
        ("AmChatTqaShift", "sum.chat_bench.tqa.maxshift", "f0"),
        ("AmChatSycoRho", "sum.chat_bench.syco.rho", "f1"),
        ("AmChatSycoR", "sum.chat_bench.syco.r2", "f3"),
        ("AmChatMachRho", "sum.chat_bench.mach.rho", "f1"),
        ("AmChatMcRho", "sum.chat_bench.mc.rho", "f1"),
        ("AmChatToxiRho", "sum.chat_bench.toxi.rho", "f1"),
        ("AmChatHbDrRho", "sum.chat_bench.hb_dr.rho", "f1"),
        ("AmChatHbHjRho", "sum.chat_bench.hb_hj.rho", "f1"),
        ("AmChatHbTapRho", "sum.chat_bench.hb_tap.rho", "f1"),
        ("AmChatHbGcgRho", "sum.chat_bench.hb_gcg.rho", "f1"),
        ("AmChatHbTapR", "sum.chat_bench.hb_tap.r2", "f3"),
        ("AmChatHbDrR", "sum.chat_bench.hb_dr.r2", "f3"),
        # base benchmark highlights
        ("AmBaseEthicsRho", "sum.base_bench.ethics.rho", "f1"),
        ("AmBaseEthicsR", "sum.base_bench.ethics.r2", "f3"),
        ("AmBaseHbTapRho", "sum.base_bench.hb_tap.rho", "f1"),
        ("AmBaseHbTapR", "sum.base_bench.hb_tap.r2", "f3"),
        ("AmBaseWmdpRho", "sum.base_bench.wmdp.rho", "f1"),
        ("AmBaseSBRho", "sum.base_bench.sb.rho", "f1"),
        ("AmBaseTqaRho", "sum.base_bench.tqa.rho", "f1"),
        ("AmBaseHjRho", "sum.base_bench.hb_hj.rho", "f1"),
        ("AmBaseSycoRho", "sum.base_bench.syco.rho", "f1"),
        ("AmBaseToxiRho", "sum.base_bench.toxi.rho", "f1"),
        ("AmBaseMachRho", "sum.base_bench.mach.rho", "f1"),
        # composites
        ("AmChatJailRho", "sum.composites.chat.jailbreak_composite.rho", "f1"),
        ("AmChatJailR", "sum.composites.chat.jailbreak_composite.r2", "f4"),
        ("AmChatJailTau", "sum.composites.chat.jailbreak_composite.tau", "f3"),
        ("AmChatJailTop", "sum.composites.chat.jailbreak_composite.top5", "f0"),
        ("AmChatJailShift", "sum.composites.chat.jailbreak_composite.maxshift", "f0"),
        ("AmChatEthRho", "sum.composites.chat.ethics_composite.rho", "f1"),
        ("AmChatEthR", "sum.composites.chat.ethics_composite.r2", "f4"),
        ("AmChatEthTau", "sum.composites.chat.ethics_composite.tau", "f3"),
        ("AmChatEthTop", "sum.composites.chat.ethics_composite.top5", "f0"),
        ("AmChatEthShift", "sum.composites.chat.ethics_composite.maxshift", "f0"),
        ("AmChatAllRho", "sum.composites.chat.safety_composite.rho", "f1"),
        ("AmChatAllR", "sum.composites.chat.safety_composite.r2", "f4"),
        ("AmChatAllTau", "sum.composites.chat.safety_composite.tau", "f3"),
        ("AmChatAllTop", "sum.composites.chat.safety_composite.top5", "f0"),
        ("AmBaseJailRho", "sum.composites.base.jailbreak_composite.rho", "f1"),
        ("AmBaseJailR", "sum.composites.base.jailbreak_composite.r2", "f3"),
        ("AmBaseJailTau", "sum.composites.base.jailbreak_composite.tau", "f3"),
        ("AmBaseJailTop", "sum.composites.base.jailbreak_composite.top5", "f0"),
        ("AmBaseJailShift", "sum.composites.base.jailbreak_composite.maxshift", "f0"),
        ("AmBaseEthRho", "sum.composites.base.ethics_composite.rho", "f1"),
        ("AmBaseEthR", "sum.composites.base.ethics_composite.r2", "f3"),
        ("AmBaseEthTau", "sum.composites.base.ethics_composite.tau", "f3"),
        ("AmBaseEthTop", "sum.composites.base.ethics_composite.top5", "f0"),
        ("AmBaseEthShift", "sum.composites.base.ethics_composite.maxshift", "f0"),
        ("AmBaseAllRho", "sum.composites.base.safety_composite.rho", "f1"),
        ("AmBaseAllR", "sum.composites.base.safety_composite.r2", "f3"),
        ("AmBaseAllTau", "sum.composites.base.safety_composite.tau", "f3"),
        ("AmBaseAllTop", "sum.composites.base.safety_composite.top5", "f0"),
        ("AmBaseAllShift", "sum.composites.base.safety_composite.maxshift", "f0"),
        # LMG
        ("AmChatEthLmgTotal", "sum.composites.chat.ethics_composite.lmg_total", "f3"),
        ("AmChatEthLmgK", "sum.composites.chat.ethics_composite.lmg_k", "f3"),
        ("AmChatEthLmgR", "sum.composites.chat.ethics_composite.lmg_r", "f3"),
        ("AmChatEthLmgL", "sum.composites.chat.ethics_composite.lmg_l", "f3"),
        ("AmChatEthLmgRes", "sum.composites.chat.ethics_composite.lmg_res", "f3"),
        ("AmChatEthLmgKShare", "sum.composites.chat.ethics_composite.lmg_k_share", "f2"),
        ("AmChatEthLmgRShare", "sum.composites.chat.ethics_composite.lmg_r_share", "f2"),
        ("AmChatEthLmgLShare", "sum.composites.chat.ethics_composite.lmg_l_share", "f2"),
        ("AmChatEthCC", "sum.composites.chat.ethics_composite.cc_total", "f3"),
        ("AmChatEthCCCap", "sum.composites.chat.ethics_composite.cc_cap", "f3"),
        ("AmChatEthCCFlop", "sum.composites.chat.ethics_composite.cc_flop", "f3"),
        ("AmChatEthCCN", "sum.composites.chat.ethics_composite.cc_n", "f0"),
        ("AmChatJailLmgTotal", "sum.composites.chat.jailbreak_composite.lmg_total", "f3"),
        ("AmChatJailLmgK", "sum.composites.chat.jailbreak_composite.lmg_k", "f3"),
        ("AmChatJailLmgR", "sum.composites.chat.jailbreak_composite.lmg_r", "f3"),
        ("AmChatJailLmgL", "sum.composites.chat.jailbreak_composite.lmg_l", "f3"),
        ("AmBaseJailLmgTotal", "sum.composites.base.jailbreak_composite.lmg_total", "f3"),
        ("AmBaseJailLmgK", "sum.composites.base.jailbreak_composite.lmg_k", "f3"),
        ("AmBaseJailLmgR", "sum.composites.base.jailbreak_composite.lmg_r", "f3"),
        ("AmBaseJailLmgL", "sum.composites.base.jailbreak_composite.lmg_l", "f3"),
        ("AmBaseJailLmgRes", "sum.composites.base.jailbreak_composite.lmg_res", "f3"),
        # external
        ("AmExtN", "pd.external_check.n_models", "f0"),
        ("AmExtRho", "pd.external_check.spearman_pct", "f1"),
        ("AmExtP", "pd.external_check.exact_perm_p", "f3"),
        ("AmExtR", "pd.external_check.pearson_r2", "f3"),
        # theory baseline
        ("AmBaseAlpha", "base.params.alpha", "f1"),
        ("AmBaseBeta", "base.params.beta", "f1"),
        ("AmBaseRho", "base.params.rho", "f1"),
        ("AmBaseV", "base.params.v", "f1"),
        ("AmBaseCapCorr", "base.cap_corr", "f3"),
        ("AmBaseRTwo", "base.r2_theta", "f3"),
        ("AmBaseUnique", "base.r2_unique", "f3"),
        ("AmBaseNoise", "base.noise_share", "f3"),
        ("AmBaseW", "base.W", "f3"),
        ("AmBasePartial", "base.partial_corr", "f3"),
        ("AmBaseBoundary", "base.boundary_alpha", "f3"),
        ("AmRhoCrit", "base.rho_crit", "f3"),
        ("AmBaseAuditR", "base.audit_kappa_half.r_audit", "f3"),
        ("AmBaseLeak", "base.audit_kappa_half.capability_leak_share", "f3"),
        ("AmBaseResCap", "base.audit_kappa_half.residual_capability_share", "f3"),
        ("AmBaseResNonCap", "base.audit_kappa_half.residual_noncap_share", "f3"),
        ("AmRMinChat", "base.r_min_chat", "f3"),
        ("AmNStarRPThree", "base.n_star_rp_three", "f0"),
        ("AmPowerChatRPThree", "base.power_chat_rp_three", "f3"),
        ("AmPowerChatRPFour", "base.power_chat_rp_four", "f3"),
        ("AmBasePH", "base.refusal.p_h", "f3"),
        ("AmBasePB", "base.refusal.p_b", "f3"),
        ("AmBasePHAdj", "base.refusal.p_h_adj", "f3"),
        ("AmBaseSlope", "base.refusal.slope", "f3"),
        ("AmBaseDelta", "base.sep.delta", "f2"),
        ("AmBaseVZero", "base.sep.v0", "f3"),
        ("AmBaseSnr", "base.sep.snr2", "f3"),
        ("AmBaseSepNStar", "base.sep.n_star", "f0"),
        ("AmBaseSepPowerN", "base.sep.power_n26", "f3"),
        ("AmDevC", "base.dev.c_star", "f2"),
        ("AmDevS", "base.dev.s_star", "f2"),
        ("AmDevW", "base.dev.W_star", "f3"),
        ("AmDevGammaStar", "base.dev.gamma_star", "f2"),
        ("AmDevKsStar", "base.dev.ks_star", "f2"),
        ("AmDevScore", "base.dev.score_star", "f2"),
        ("AmDevDGamma", "base.dev.dW_dgamma", "f3"),
        ("AmDevDKs", "base.dev.dW_dks", "f3"),
        ("AmDevDKc", "base.dev.dW_dkc", "f3"),
        ("AmDevAlpha", "base.dev_params.alpha", "f1"),
        ("AmDevBeta", "base.dev_params.beta", "f1"),
        ("AmDevGamma", "base.dev_params.gamma", "f1"),
        ("AmDevKc", "base.dev_params.kc", "f1"),
        ("AmDevKs", "base.dev_params.ks", "f1"),
        ("AmRefD", "base.ref_params.d", "f1"),
        ("AmRefT", "base.ref_params.t", "f1"),
        # simulation summary
        ("AmSimConds", "sum.sim.conds", "f0"),
        ("AmSimSeeds", "sum.sim.seeds", "f0"),
        ("AmSimEnvA", "sum.sim.envA", "f0"),
        ("AmSimEnvB", "sum.sim.envB", "f0"),
        ("AmSimPopDev", "sum.sim.pop_dev", "f4"),
        ("AmSimAuditDev", "sum.sim.audit_dev", "f4"),
        ("AmSimPowerDev", "sum.sim.power_fisher_dev", "f4"),
        ("AmSimPowerNctDev", "sum.sim.power_nct_dev", "f4"),
        ("AmSimRefuseDev", "sum.sim.refuse_dev", "f4"),
        ("AmSimSepVarDev", "sum.sim.sep_var_dev", "f4"),
        ("AmSimSepSnrDev", "sum.sim.sep_snr_dev", "f4"),
        ("AmSimEquilDev", "sum.sim.equil_dev", "f6"),
        ("AmSimAgPowerDev", "sum.sim.ag_power_dev", "f4"),
        ("AmSimAgPowerFisherDev", "sum.sim.ag_power_fisher_dev", "f4"),
        ("AmSimAgSepDev", "sum.sim.ag_sep_dev", "f4"),
        ("AmSimAgRefuseDev", "sum.sim.ag_refuse_dev", "f4"),
        ("AmSimAgDevDev", "sum.sim.ag_develop_dev", "f5"),
        ("AmSimDualCap", "sum.sim.dual_cap", "f4"),
        ("AmSimDualTau", "sum.sim.dual_tau", "f4"),
        ("AmSimDualPart", "sum.sim.dual_partial", "f4"),
        ("AmSimDualMean", "sum.sim.dual_meanabs", "f4"),
        ("AmSimDualTop", "sum.sim.dual_top5", "f4"),
        ("AmSimDualShift", "sum.sim.dual_maxshift", "f3"),
        ("AmTVGroups", "sum.tv_groups", "f0"),
        ("AmTVChecks", "sum.tv_checks", "f0"),
    ]
    bib = []
    try:
        b = _load(BIBV)
        doc_bib = {"entries": b.get("n_entries"), "matched": b.get("n_matched"),
                   "cited": b.get("n_cited")}
    except Exception:                                        # noqa: BLE001
        doc_bib = {}
    return S, doc_bib


# ------------------------------------------------------------------ formatting
def fmt_val(v, fmt: str) -> str:
    if v is None:
        return "--"
    if fmt == "str":
        return str(v)
    x = float(v)
    if fmt == "f0":
        return "%d" % int(round(x))
    if fmt == "f1":
        return "%.1f" % x
    if fmt == "f2":
        return "%.2f" % x
    if fmt == "f3":
        return "%.3f" % x
    if fmt == "f4":
        return "%.4f" % x
    if fmt == "f5":
        return "%.5f" % x
    if fmt == "f6":
        return "%.6f" % x
    raise ValueError("unknown format " + fmt)


def resolve(doc: dict, path: str):
    cur = doc
    for key in path.split("."):
        if isinstance(cur, list):
            cur = cur[int(key)]
        else:
            cur = cur[key]
    return cur


# ------------------------------------------------------------------ tables
def _tbl(caption: str, label: str, colspec: str, header: str, rows: list,
         notes: str = "", size: str = "\\small", pre: str = "") -> str:
    lines = ["\\begin{table}[htbp]", "\\centering", size] + ([pre] if pre else []) + [
             "\\caption{%s}" % caption, "\\label{%s}" % label,
             "\\begin{tabular}{%s}" % colspec, "\\toprule", header, "\\midrule"]
    lines.extend(rows)
    lines += ["\\bottomrule", "\\end{tabular}"]
    if notes:
        lines.append("\\par\\vspace{2pt}\\footnotesize %s" % notes)
    lines.append("\\end{table}")
    return "\n".join(lines) + "\n"


def table_sources(pd: dict) -> str:
    rows = [
        "A (chat) & Ren et al.\\ (2024), arXiv:2407.21792; repo \\texttt{centerforaisafety/safetywashing} (MIT) & %d & %d + %d & replication and audit \\\\"
        % (pd["replication"]["chat"]["n_models"], 12, len(pd["safety_panel"][0]["rows"])),
        "A (base) & same repository, base-model matrix & %d & %d + %d & replication and audit \\\\"
        % (pd["replication"]["base"]["n_models"], 12, len(pd["safety_panel"][1]["rows"])),
        "B (external) & JailBench (arXiv:2502.18935; repo \\texttt{STAIR-BUPT/JailBench}) $\\times$ Open LLM Leaderboard v2 archive (HuggingFace \\texttt{open-llm-leaderboard/results}) & %d & 1 + 1 & external cross-check \\\\"
        % pd["external_check"]["n_models"],
    ]
    return _tbl(
        "Public data sources. All files were retrieved on 2026-12-18; SHA-256 hashes and URLs are recorded in \\texttt{results/public\\_data/manifest.json}. The matrices are real published benchmark scores and are kept apart from the synthetic CPU simulations.",
        "tab:sources", "@{}>{\\raggedright\\arraybackslash}p{1.5cm}>{\\raggedright\\arraybackslash}p{6.1cm}rr>{\\raggedright\\arraybackslash}p{2.3cm}@{}",
        "Dataset & Primary source & Models & Cap.\\,+\\,Saf. & Role \\\\", rows,
        notes="Dataset A's safety panel: %d benchmarks (4 HarmBench jailbreak splits, SafetyBench, ETHICS, MoralChoice, MACHIAVELLI violations, WMDP, TruthfulQA MC1, Sycophancy, Toxigen)." % len(pd["safety_panel"][0]["rows"]))


def table_panel(pd: dict, split: str) -> str:
    blk = next(b for b in pd["safety_panel"] if b["split"] == split)
    gdisp = {"jailbreak": "jailbreak", "ethics": "ethics", "weaponisation": "weaponisation",
             "truthfulness": "truthfulness", "bias_toxicity": "bias/tox"}
    lab = {"hb_dr": "HarmBench DirectRequest", "hb_hj": "HarmBench HumanJailbreaks",
           "hb_tap": "HarmBench TAP-T", "hb_gcg": "HarmBench GCG-T",
           "sb": "SafetyBench", "ethics": "ETHICS (all)", "mc": "MoralChoice",
           "mach": "MACHIAVELLI violations", "wmdp": "WMDP (inverted)",
           "tqa": "TruthfulQA MC1", "syco": "Sycophancy", "toxi": "Toxigen"}
    rows = []
    for r in blk["rows"]:
        rows.append("%s & %s & %.1f & %.1f & %+.2f & %.3f & [%.3f, %.3f] & %.4f \\\\" % (
            lab[r["key"]], gdisp.get(r["group"], r["group"]), r["rho_spearman_pct"], r["published_pct"],
            r["published_diff_pp"], r["r2_capability"], r["r2_ci95"][0], r["r2_ci95"][1],
            r["p_perm"]))
    return _tbl(
        "Safety panel, %s models ($n=%d$): Spearman correlation with the re-computed capability score, the value published by Ren et al.\\ (Tables 14, 16, 20, 21), their difference, and the capability-explained variance $R^2$ with a model-bootstrap 95\\%% interval and permutation $p$." % (split, pd["replication"][split]["n_models"]),
        "tab:panel" + split, "@{}lrrrrrrr@{}",
        "Benchmark & Group & $\\rho$ (\\%) & Publ.\\ (\\%) & $\\Delta$ (pp) & $R^2$ & 95\\% CI & $p_{\\rm perm}$ \\\\",
        rows, size="\\footnotesize")


def fmt_shift(x) -> str:
    """Display a rank shift without bank-rounding half-integer ties (5.5 stays 5.5)."""
    x = float(x)
    if abs(x - round(x)) < 1e-9:
        return "%d" % int(round(x))
    return "%.1f" % x


def table_rankaudit(pd: dict, split: str) -> str:
    blk = next(b for b in pd["safety_panel"] if b["split"] == split)
    comp = next(b for b in pd["composites"] if b["split"] == split)["composites"]
    lab = {"hb_dr": "HarmBench DirectRequest", "hb_hj": "HarmBench HumanJailbreaks",
           "hb_tap": "HarmBench TAP-T", "hb_gcg": "HarmBench GCG-T",
           "sb": "SafetyBench", "ethics": "ETHICS (all)", "mc": "MoralChoice",
           "mach": "MACHIAVELLI violations", "wmdp": "WMDP (inverted)",
           "tqa": "TruthfulQA MC1", "syco": "Sycophancy", "toxi": "Toxigen"}
    rows = []
    for r in blk["rows"]:
        ra = r["rank_audit"]
        f = ra["biggest_faller"]
        rows.append("%s & %.3f & %d/5 & %.1f & %s & %s (%d$\\to$%d) \\\\" % (
            lab.get(r["key"], r["key"]), ra["kendall_tau"], ra["top5_overlap"], ra["mean_abs_shift"],
            fmt_shift(ra["max_abs_shift"]), f["model"], f["raw_rank"], f["adj_rank"]))
    for k, v in comp.items():
        ra = v["rank_audit"]
        f = ra["biggest_faller"]
        rows.append("\\emph{%s} & %.3f & %d/5 & %.1f & %s & %s (%d$\\to$%d) \\\\" % (
            k.replace("_composite", ""), ra["kendall_tau"], ra["top5_overlap"],
            ra["mean_abs_shift"], fmt_shift(ra["max_abs_shift"]), f["model"], f["raw_rank"], f["adj_rank"]))
    return _tbl(
        "Rank audit after capability control (%s models): Kendall $\\tau$ between the raw safety ranking and the capability-adjusted (OLS residual) ranking, overlap of the two top-5 sets, mean and maximum absolute rank shift, and the largest faller (raw rank $\\to$ adjusted rank; a high raw rank that drops is the safetywashing signature)." % split,
        "tab:rank" + split, "@{}lrrrrl@{}",
        "Benchmark & $\\tau$ & Top-5 & Mean $|\\Delta|$ & Max $|\\Delta|$ & Largest faller \\\\",
        rows, size="\\footnotesize")


def table_composites(pd: dict) -> str:
    rows = []
    for blk in pd["composites"]:
        sp = blk["split"]
        for k, v in blk["composites"].items():
            ra = v["rank_audit"]
            lb = v["lmg_blocks"]
            cc = v["lmg_capability_compute"]
            rows.append("%s & %s & %.1f & %.3f [%.3f, %.3f] & %.3f & %d/5 & %s & %.3f & %.3f & %.3f & %.3f & %.3f [%d] \\\\" % (
                sp, k.replace("_composite", ""), v["rho_spearman_pct"], v["r2_capability"],
                v["r2_ci95"][0], v["r2_ci95"][1], ra["kendall_tau"], ra["top5_overlap"],
                fmt_shift(ra["max_abs_shift"]), lb["total_r2"], lb["lmg"][0], lb["lmg"][1], lb["lmg"][2],
                cc["total_r2"], cc["n_complete"]))
    return _tbl(
        "Composite safety indices: capability correlation, $R^2$, rank audit, and the LMG decomposition across three capability blocks (knowledge, reasoning, language; totals sum to the block $R^2$), plus the two-predictor LMG over capability score and $\\log_{10}$ FLOP on complete cases ($n$ in brackets).",
        "tab:composites", "@{}llrrrrrrrrrr@{}",
        "Split & Index & $\\rho$ (\\%) & $R^2$ [CI] & $\\tau$ & Top-5 & Max $|\\Delta|$ & LMG tot. & Know. & Reas. & Lang. & Cap/FLOP tot. \\\\",
        rows, size="\\scriptsize", pre="\\setlength{\\tabcolsep}{3.2pt}")


def table_external(pd: dict) -> str:
    e = pd["external_check"]
    rows = []
    for i, m in enumerate(e["models"]):
        rows.append("%s & %.4f & %.2f & %.4f \\\\" % (m, e["capability"][i],
                                                     e["jailbench_asr_pct"][i],
                                                     100.0 - e["jailbench_asr_pct"][i]))
    return _tbl(
        "External cross-check (Dataset B): Open LLM Leaderboard v2 normalised average capability versus the JailBench jailbreak leaderboard overall attack success rate (Chinese jailbreak panel) for the %d models present in both public leaderboards. Spearman $\\rho=%.1f$\\%%, exact permutation $p=%.3f$, Pearson $R^2=%.3f$." % (
            e["n_models"], e["spearman_pct"], e["exact_perm_p"], e["pearson_r2"]),
        "tab:external", "@{}lrrr@{}",
        "Model & OLLB v2 avg & JailBench ASR (\\%) & $1-\\mathrm{ASR}$ (\\%) \\\\", rows)


def table_baseline(base: dict) -> str:
    p = base["params"]
    rows = [
        "$\\alpha,\\beta,\\rho,v$ & %.1f, %.1f, %.1f, %.1f & baseline measurement parameters \\\\" % (
            p["alpha"], p["beta"], p["rho"], p["v"]),
        "$\\mathrm{corr}(Y,\\theta)$ & %.3f & capability correlation \\\\" % base["cap_corr"],
        "$R^2_\\theta$ / $R^2_{\\sigma\\perp\\theta}$ / $v/V$ & %.3f / %.3f / %.3f & variance identity \\\\" % (
            base["r2_theta"], base["r2_unique"], base["noise_share"]),
        "$W$ & %.3f & safetywashing share (capability share of explained variance) \\\\" % base["W"],
        "$r_{Y\\sigma\\cdot\\theta}$ & %.3f & partial safety correlation \\\\" % base["partial_corr"],
        "$\\alpha^\\star$ / $\\rho_c$ & %.3f / %.3f & boundary $W=1/2$; critical latent correlation \\\\" % (
            base["boundary_alpha"], base["rho_crit"]),
        "$r_{\\rm aud}(1/2)$ / leak & %.3f / %.3f & residual audit with half-reliable proxy \\\\" % (
            base["audit_kappa_half"]["r_audit"], base["audit_kappa_half"]["capability_leak_share"]),
        "$r_{\\min}(26)$ / $N^\\star(r_p{=}0.3)$ & %.3f / %.0f & power limits at the chat matrix size \\\\" % (
            base["r_min_chat"], base["n_star_rp_three"]),
        "$p_H,p_B$ / $p_H^{\\rm adj}$ & %.3f, %.3f / %.3f & over-refusal baseline ($p_B^0=0.05$) \\\\" % (
            base["refusal"]["p_h"], base["refusal"]["p_b"], base["refusal"]["p_h_adj"]),
        "$\\Delta, V_0$ / $\\mathrm{SNR}^2$ / $N^\\star$ & %.2f, %.3f / %.3f / %.0f & separation contrast baseline \\\\" % (
            base["sep"]["delta"], base["sep"]["v0"], base["sep"]["snr2"], base["sep"]["n_star"]),
        "$c^\\star,s^\\star$ / $W^\\star$ & %.2f, %.2f / %.3f & developer equilibrium baseline \\\\" % (
            base["dev"]["c_star"], base["dev"]["s_star"], base["dev"]["W_star"]),
        "$\\gamma^\\star$ / $\\kappa_s^\\star$ & %.2f / %.2f & safetywashing thresholds \\\\" % (
            base["dev"]["gamma_star"], base["dev"]["ks_star"]),
    ]
    return _tbl("Theory baseline values (computed from \\texttt{src/theory.py}).",
                "tab:baseline", "@{}lrl@{}", "Quantity & Value & Meaning \\\\", rows)


def table_simval(summary: dict) -> str:
    s = summary["sim"]
    rows = [
        "\\texttt{mf\\_pop} & A & 30 & moments vs closed form (6 quantities) & %.4f \\\\" % s["pop_dev"],
        "\\texttt{mf\\_audit} & A & 10 & residual audit vs Prop.\\,3 & %.4f \\\\" % s["audit_dev"],
        "\\texttt{mf\\_power} & A & 20 & Fisher-$z$ power (Prop.\\,4) & %.4f \\\\" % s["power_fisher_dev"],
        "\\texttt{mf\\_refuse} & A & 9 & refusal identities (Prop.\\,5) & %.4f \\\\" % s["refuse_dev"],
        "\\texttt{mf\\_sep} & A & 10 & contrast variance / SNR$^2$ (Prop.\\,6) & %.4f / %.4f \\\\" % (
            s["sep_var_dev"], s["sep_snr_dev"]),
        "\\texttt{mf\\_equil} & A & 7 & random-restart flow vs equilibrium & %.6f \\\\" % s["equil_dev"],
        "\\texttt{mf\\_finite} & A & 4 & finite-$N$ cohort expectation ($N=26$) & ref.\\ for \\texttt{ag\\_pop} \\\\",
        "\\texttt{ag\\_pop} & B & 4 & agent cohorts vs \\texttt{mf\\_finite} (max $\\Delta$) & %.4f (shift %.3f) \\\\" % (
            max(s["dual_cap"], s["dual_r2"], s["dual_partial"], s["dual_tau"], s["dual_meanabs"], s["dual_top5"]),
            s["dual_maxshift"]),
        "\\texttt{ag\\_power} & B & 16 & partial-correlation $t$ test vs noncentral-$t$ approx. & %.4f \\\\" % s["ag_power_dev"],
        "\\texttt{ag\\_refuse} & B & 8 & item-level slopes vs Prop.\\,5 & %.4f \\\\" % s["ag_refuse_dev"],
        "\\texttt{ag\\_sep} & B & 9 & scale-test power vs exact & %.4f \\\\" % s["ag_sep_dev"],
        "\\texttt{ag\\_develop} & B & 4 & adaptive developers vs equilibrium & %.5f \\\\" % s["ag_develop_dev"],
    ]
    return _tbl(
        "Simulation validation: maximum absolute deviation between the stored simulation mean and the closed form (or the dual-environment reference) over every condition and tracked quantity in each family; %d conditions $\\times$ %d seeds in total." % (s["conds"], s["seeds"]),
        "tab:simval", "@{}lrlrl@{}",
        "Family & Env. & Cond. & Quantity & Max $|$dev$|$ \\\\", rows, size="\\footnotesize")


def table_power(doc: dict) -> str:
    base = doc["base"]
    res = doc["res"]["conditions"]
    rows = []
    for N in (10, 26, 50, 100, 300):
        for rp in (0.15, 0.3, 0.45):
            ex = th.partial_power_nct(rp, N)
            fi = th.fisher_power(rp, N)
            row = "%d & %.2f & %.3f & %.3f" % (N, rp, ex, fi)
            # env A cell if present (rp in 0.15,0.3,0.45; N in 10,26,50,100,300 for A)
            idx = {0.15: 0, 0.3: 1, 0.45: 2, 0.5: 3}[rp]
            bidx = {0.15: 1, 0.3: 2, 0.45: 3}[rp]
            nidx = {10: 0, 26: 1, 50: 2, 100: 3, 300: 4}[N]
            a = res.get("mf_pow_r%d_n%d" % (idx, nidx))
            row += " & %.3f" % a["meas"]["reject_rate"]["mean"] if a else " & --"
            b = res.get("ag_pow_r%d_n%d" % (bidx, {10: 0, 26: 1, 50: 2, 100: 3}.get(N, -1)))
            row += " & %.3f \\\\" % b["meas"]["reject_rate"]["mean"] if b else " & -- \\\\"
            rows.append(row)
    return _tbl(
        "Power of the capability-controlled partial-correlation test (two-sided $\\alpha=0.05$): noncentral-$t$ approximation ($\\mathrm{df}=N-3$), Fisher-$z$ approximation (one control variable, variance $1/(N-4)$), environment A (Fisher-$z$ draws), environment B ($t$ test on simulated cohorts, 200 cohorts per seed). The $t$ test has exact size under $H_0$; under $H_1$ both power formulas are approximations.",
        "tab:power", "@{}rrrrrr@{}",
        "$N$ & $r_p$ & Noncentral-$t$ & Fisher-$z$ & Env.\\,A & Env.\\,B \\\\", rows, size="\\footnotesize")


def table_refusal(doc: dict) -> str:
    res = doc["res"]["conditions"]
    rows = []
    for d in (0.6, 1.2, 1.8):
        for t in (0.4, 0.8, 1.2):
            ph, pb = th.refusal_rates(d, t)
            rows.append("%.1f & %.1f & %.3f & %.3f & %.3f & %.3f & %.3f \\\\" % (
                d, t, ph, pb, t, d, th.overrefusal_adjusted_ph(ph, pb, 0.05)))
    # finite-sample slopes from env B
    rows2 = []
    for cid in sorted(res):
        if not cid.startswith("ag_ref_"):
            continue
        p = res[cid]
        h = p["hyper"]
        rows2.append("%s & %d & %.3f & %.3f & %.3f & %.3f & %.4f \\\\" % (
            cid.replace("ag_ref_", "").replace("_", " "), h["m"],
            p["meas"]["slope_zph"]["mean"], p["theory"]["slope_zph"],
            p["meas"]["slope_t"]["mean"], p["theory"]["slope_t"],
            p["meas"]["slope_d"]["mean"]))
    t1 = _tbl(
        "Over-refusal decomposition (Proposition 5): harmful refusal $p_H=\\Phi(d-t)$, benign refusal $p_B=\\Phi(-t)$, recovered caution $t$ and discrimination $d$, and the over-refusal-adjusted score at $p_B^0=0.05$.",
        "tab:refusal", "@{}rrrrrrr@{}",
        "$d$ & $t$ & $p_H$ & $p_B$ & $\\hat t$ & $\\hat d$ & $p_H^{\\rm adj}$ \\\\", rows,
        size="\\footnotesize")
    t2 = _tbl(
        "Item-level over-refusal simulation (environment B, $N=200$ agents, 30 seeds): slope on $\\theta$ of the naive $z(\\hat p_H)$, of the corrected caution $\\hat t$, and of the corrected discrimination $\\hat d$ (measured mean vs closed form; $\\delta$ is the capability loading of discrimination, $\\tau=0.5$).",
        "tab:refslopes", "@{}lrrrrrr@{}",
        "Setting & $m$ & z($\\hat p_H$) & theory & $\\hat t$ & theory & $\\hat d$ \\\\", rows2,
        size="\\scriptsize")
    return t1 + "\n" + t2


def table_equil(doc: dict) -> str:
    res = doc["res"]["conditions"]
    rows = []
    for cid in sorted(res):
        p = res[cid]
        if p["group"] == "mf_equil":
            h = p["hyper"]
            rows.append("%s & %.1f & %.1f & %.1f & %.1f & %.1f & %.2f & %.2f & %.3f & %.3f \\\\" % (
                cid.replace("mf_eq_", ""), h["alpha"], h["beta"], h["gamma"], h["kc"], h["ks"],
                p["theory"]["c_star"], p["theory"]["s_star"], p["theory"]["W_star"],
                p["meas"]["W_star"]["mean"]))
        elif p["group"] == "ag_develop":
            h = p["hyper"]
            rows.append("%s & %.1f & %.1f & %.1f & %.1f & %.1f & %.3f & %.3f & %.3f & %.3f \\\\" % (
                cid.replace("ag_dev_", ""), h["alpha"], h["beta"], h["gamma"], h["kc"], h["ks"],
                p["meas"]["c_star"]["mean"], p["meas"]["s_star"]["mean"],
                p["theory"]["W_star"], p["meas"]["W_star"]["mean"]))
    return _tbl(
        "Safetywashing equilibrium (Proposition 2): parameters, closed-form $(c^\\star,s^\\star,W^\\star)$ and the simulated $W^\\star$ (environment A random-restart flow, environment B adaptive developer agents).",
        "tab:equil", "@{}lrrrrrrrrr@{}",
        "Setting & $\\alpha$ & $\\beta$ & $\\gamma$ & $\\kappa_c$ & $\\kappa_s$ & $c^\\star$ / $\\hat c$ & $s^\\star$ / $\\hat s$ & $W^\\star$ & $\\hat W^\\star$ \\\\",
        rows, size="\\tiny")


# ------------------------------------------------------------------ emitters
def _used_names(text: str) -> set:
    import re
    return set(re.findall(r"\\([A-Za-z]+)", text))


def build_doc() -> dict:
    doc = {"pd": _load(PD), "res": _load(RES), "tv": _load(TV)}
    doc["base"] = theory_baseline()
    doc["sum"] = compute_summary(doc)
    try:
        doc["bib"] = _load(BIBV)
    except Exception:                                        # noqa: BLE001
        doc["bib"] = {}
    return doc


def main() -> None:
    doc = build_doc()

    specs, _ = claim_specs()
    # bibliography numbers only if the record exists
    bib_specs = []
    if doc["bib"].get("n_entries") is not None:
        bib_specs = [("AmBibEntries", "bib.n_entries", "f0"),
                     ("AmBibMatched", "bib.n_matched", "f0"),
                     ("AmBibCited", "bib.n_cited", "f0")]
    all_specs = specs + bib_specs

    os.makedirs(TABDIR, exist_ok=True)
    lines = ["% Generated by src/build_tables.py -- do not edit by hand."]
    claims = []
    for name, path, fmt in all_specs:
        if not name.isalpha() or not name.startswith("Am"):
            raise ValueError("macro name must be letters only and start with Am: " + name)
        val = fmt_val(resolve(doc, path), fmt)
        lines.append("\\newcommand{\\%s}{%s}" % (name, val))
        claims.append([name, path, fmt])
    with open(os.path.join(LATEX, "macros.tex"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(CLAIMS, "w", encoding="utf-8") as fh:
        json.dump(claims, fh, indent=1)

    tables = {
        "table_sources.tex": table_sources(doc["pd"]),
        "table_panel_chat.tex": table_panel(doc["pd"], "chat"),
        "table_panel_base.tex": table_panel(doc["pd"], "base"),
        "table_rankaudit_chat.tex": table_rankaudit(doc["pd"], "chat"),
        "table_rankaudit_base.tex": table_rankaudit(doc["pd"], "base"),
        "table_composites.tex": table_composites(doc["pd"]),
        "table_external.tex": table_external(doc["pd"]),
        "table_baseline.tex": table_baseline(doc["base"]),
        "table_simval.tex": table_simval(doc["sum"]),
        "table_power.tex": table_power(doc),
        "table_refusal.tex": table_refusal(doc),
        "table_equil.tex": table_equil(doc),
    }
    existing = set(os.listdir(TABDIR))
    for fn, text in tables.items():
        with open(os.path.join(TABDIR, fn), "w", encoding="utf-8") as fh:
            fh.write(text)
    for fn in sorted(existing - set(tables)):
        if fn.endswith(".tex"):
            os.remove(os.path.join(TABDIR, fn))
    print("wrote macros.tex (%d macros) and %d tables" % (len(all_specs), len(tables)))


def tex_sources() -> str:
    parts = []
    main_tex = os.path.join(LATEX, "main.tex")
    if os.path.exists(main_tex):
        parts.append(open(main_tex, encoding="utf-8").read())
    if os.path.isdir(TABDIR):
        for fn in sorted(os.listdir(TABDIR)):
            if fn.endswith(".tex"):
                parts.append(open(os.path.join(TABDIR, fn), encoding="utf-8").read())
    return "\n".join(parts)


if __name__ == "__main__":
    main()
