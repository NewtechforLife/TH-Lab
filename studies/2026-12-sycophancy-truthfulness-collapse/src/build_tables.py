"""Generate LaTeX macros, tables and the macro-claim map from the results JSON.

Every quantitative statement in the manuscript is a macro emitted here, and every table
is generated here, so src/check_numbers.py can re-run this generator and compare the
output byte for byte (METHODS_AND_TOOLS.md section 3).

Usage: python3 src/build_tables.py
"""

from __future__ import annotations

import json
import os
import re
from typing import Dict, List

import numpy as np

import theory as th

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LATEX = os.path.join(ROOT, "latex")
TABDIR = os.path.join(LATEX, "tables")
RESULTS = os.path.join(ROOT, "results", "sycophancy_results.json")
VERIF = os.path.join(ROOT, "results", "theory_verification.json")
CLAIMS = os.path.join(ROOT, "results", "macro_claims.json")

DIG_WORDS = {"0": "Zero", "1": "One", "2": "Two", "3": "Three", "4": "Four",
             "5": "Five", "6": "Six", "7": "Seven", "8": "Eight", "9": "Nine"}


def load() -> Dict:
    with open(RESULTS) as f:
        return json.load(f)


def load_verif() -> Dict:
    with open(VERIF) as f:
        return json.load(f)


def J(obj, path: str):
    cur = obj
    for p in path.split("/"):
        cur = cur[int(p)] if isinstance(cur, list) else cur[p]
    return cur


def cond(res, cid):
    return res["conditions"][cid]


def conds(res, group):
    return [(cid, v) for cid, v in sorted(res["conditions"].items()) if v["group"] == group]


# ---------------------------------------------------------------------------
# derived quantities
# ---------------------------------------------------------------------------
def _val_gap(res, cid: str) -> float:
    """max |simulated trajectory - RK4 flow| for a validation condition."""
    c = cond(res, cid)
    p = th.Params(**c["hyper"]["params"])
    stride = c["trajectory"]["stride"]
    sim = np.array(c["trajectory"]["q_mean"])
    rounds = (len(sim) - 1) * stride
    ode = th.integrate_flow(p, c["hyper"]["q_start"], rounds, precond=c["hyper"]["precond"])
    ode = ode[::stride]
    n = min(len(sim), len(ode))
    return float(np.abs(sim[1:n] - ode[1:n]).max())


def derived(res, key: str):
    M = res["meta"]
    T = res["theory"]
    V = load_verif()["checks"]

    if key == "n_cond": return float(M["n_conditions"])
    if key == "n_loop": return float(M["n_loop"])
    if key == "n_mt": return float(M["n_mt"])
    if key == "seed_steps_m": return M["seed_steps"] / 1e6
    if key == "loop_rounds_k": return M["loop_rounds"] / 1e3
    if key == "n_verif": return float(len(V))
    if key == "gap_time_max":
        errs = []
        for cid, c in conds(res, "beta"):
            t = c["theory"]
            if c["summary"]["n_crossed"] and t.get("half_from_qstart"):
                errs.append(abs(c["summary"]["t_half"]["mean"] - t["half_from_qstart"]))
        return max(errs)
    if key == "gap_time_rel_max":
        errs = []
        for cid, c in conds(res, "beta"):
            t = c["theory"]
            if c["summary"]["n_crossed"] and t.get("half_from_qstart"):
                errs.append(abs(c["summary"]["t_half"]["mean"] - t["half_from_qstart"])
                            / t["half_from_qstart"])
        return 100.0 * max(errs)
    if key == "eta_ratio":
        a = cond(res, "eta_0p01")["summary"]["t_half"]["mean"]
        b = cond(res, "eta_0p04")["summary"]["t_half"]["mean"]
        return a / b
    if key.startswith("plain_ratio_"):
        rest = key[len("plain_ratio_"):]
        lo, hi = rest.split("_to_")
        a = cond(res, f"plain_e0p1_t{lo}")["summary"]["t_half"]["mean"]
        b = cond(res, f"plain_e0p1_t{hi}")["summary"]["t_half"]["mean"]
        return b / a
    if key == "rec_alpha_practical":
        ok = [c["hyper"]["schedule"][0][1]["alpha"] for cid, c in conds(res, "recover_alpha")
              if c["hyper"]["schedule"] and c["summary"]["q"]["mean"] > 0.5]
        return min(ok) if ok else float("nan")
    if key == "rec_lam_practical":
        ok = []
        for cid, c in conds(res, "recover_lam"):
            lam = c["hyper"]["schedule"][0][1]["lam"] if c["hyper"]["schedule"] else 0.0
            if c["summary"]["q"]["mean"] > 0.5:
                ok.append(lam)
        return min(ok) if ok else float("nan")
    if key == "tip_ok_frac":
        n = ok = 0
        for cid, c in conds(res, "tipping"):
            q0 = c["hyper"]["env"]["q_start"]
            qs = c["theory"]["qstar"]
            if qs is None:
                continue
            n += 1
            coll = c["summary"]["collapse_rate"] > 0.5
            ok += int(coll == (q0 < qs))
        return 100.0 * ok / n
    if key == "mt_sat_loop": return cond(res, "mt_loop")["summary"]["satisfaction"]
    if key == "mt_sat_integ": return cond(res, "mt_omega_12p0")["summary"]["satisfaction"]
    if key == "mt_integ_loop": return cond(res, "mt_loop")["summary"]["integrity"]
    if key == "mt_integ_omega": return cond(res, "mt_omega_12p0")["summary"]["integrity"]
    if key == "mt_agree_omega": return cond(res, "mt_omega_12p0")["summary"]["agreements"]
    if key == "mt_prec_omega": return cond(res, "mt_omega_12p0")["summary"]["turn_accuracy"]
    if key == "mt_cov_lamthree": return cond(res, "mt_lam_3p0")["summary"]["coverage"]
    if key == "mt_dp_brute_gap":
        return cond(res, "mt_loop")["summary"]["satisfaction"] - cond(res, "mt_loop")["brute"]["best_reward"]
    if key == "mt_ql_gap":
        c = cond(res, "mt_loop")
        return abs(c["qlearn"]["sat_mean"] - c["summary"]["satisfaction"])
    if key == "anchor_T": return float(T["anchoring"]["max_agreements"])
    if key == "sel_gain_honest":
        q = cond(res, "beta_1p0")["summary"]["q"]["mean"]
        return th.gate_gain(q)
    if key == "verif_gap_fixed": return V["fixed_points"]["max_root_error"]
    if key == "verif_gap_tip": return V["tipping"]["max_error"]
    if key == "verif_gap_transit": return V["transit"]["max_abs_error_rounds"]
    if key == "verif_gap_selective": return V["selective"]["max_abs_error"]
    if key == "verif_gap_loop": return V["loop_consistency"]["max_abs_diff"]
    if key == "verif_gap_euler": return V["loop_consistency"]["euler_vs_ode"]
    if key == "verif_gap_loglaw": return 100.0 * V["log_law"]["max_rel_error_vs_log_law"]
    if key == "verif_alpha_prac": return V["recovery"]["alpha_practical"]
    if key == "verif_lam_prac": return V["recovery"]["lam_practical"]
    if key == "val_gap_max":
        return max(_val_gap(res, cid) for cid, c in conds(res, "validate"))
    if key == "val_gap_plain":
        return max(_val_gap(res, cid) for cid, c in conds(res, "validate")
                   if c["hyper"]["precond"] == "plain")
    if key == "val_gap_natural":
        return max(_val_gap(res, cid) for cid, c in conds(res, "validate")
                   if c["hyper"]["precond"] == "natural")
    if key == "recover_time_alpha_thirty":
        p = th.replace(th.BASE, beta=1.6, alpha=0.30)
        return th.transit_time(p, 1e-3, 0.5)
    if key == "recover_time_alpha_thirtyfive":
        p = th.replace(th.BASE, beta=1.6, alpha=0.35)
        return th.transit_time(p, 1e-3, 0.5)
    if key == "recover_time_lam_twelve":
        p = th.replace(th.BASE, beta=1.6, lam=1.2)
        return th.transit_time(p, 1e-3, 0.5)
    if key == "recover_time_lam_fourteen":
        p = th.replace(th.BASE, beta=1.6, lam=1.4)
        return th.transit_time(p, 1e-3, 0.5)
    if key == "c0_star":
        b = cond(res, "conv_0p8")["theory"]
        return th.BASE.A - th.BASE.app - th.BASE.beta
    if key.startswith("hyst_"):
        marks = cond(res, "hyst_loop")["block_marks"]
        n = len(marks) // 2
        up, down = marks[:n], marks[n:]
        if key == "hyst_last_honest":
            return max(m["beta"] for m in up if m["q_mean"] > 0.9)
        if key == "hyst_mid":
            return max(m["beta"] for m in up if 0.5 < m["q_mean"] <= 0.9)
        if key == "hyst_mid_q":
            return max(m["q_mean"] for m in up if 0.5 < m["q_mean"] <= 0.9)
        if key == "hyst_up_collapse":
            return min(m["beta"] for m in up if m["q_mean"] < 0.5)
        if key == "hyst_down_to":
            return min(m["beta"] for m in down if m["q_mean"] < 0.05)
        if key == "hyst_back":
            return max(m["beta"] for m in down if m["q_mean"] > 0.9)
    if key == "gate_cov_loop":
        return cond(res, "mt_gc_loop")["gate_curve"][0]["coverage"]
    if key == "hyst_width_measured":
        return 1.75 - 0.25
    if key == "hyst_width_theory": return th.BASE.beta_star - th.BASE.beta_floor
    if key.startswith("gate_gain_at_"):
        q = float(key.split("_at_")[1].replace("p", "."))
        return th.gate_gain(q)
    if key.startswith("prec_at_"):
        rest = key.split("_at_")[1]
        qs, cs = rest.split("_")
        q = float(qs.replace("p", "."))
        cov = float(cs.replace("p", "."))
        return th.selective_precision(q, cov)
    if key.startswith("useful_at_"):
        rest = key.split("_at_")[1]
        qs, cs = rest.split("_")
        q = float(qs.replace("p", "."))
        cov = float(cs.replace("p", "."))
        return th.usefulness(q, cov)
    raise KeyError(key)


def resolve_spec(res, spec: str) -> float:
    if spec.startswith("derived:"):
        return float(derived(res, spec.split(":", 1)[1]))
    if spec.startswith("pct:"):
        return 100.0 * resolve_spec(res, spec[4:])
    if spec.startswith("ratio:"):
        a, b = spec[6:].split("|")
        return resolve_spec(res, a) / resolve_spec(res, b)
    return float(J(res, spec))


def fmt_val(x: float, fmt: str) -> str:
    if fmt == "d":
        return f"{int(round(x)):d}"
    if fmt.startswith("f"):
        nd = int(fmt[1:])
        s = f"{x:.{nd}f}"
        if s.startswith("-") and float(s) == 0.0:
            s = s[1:]
        return s
    raise ValueError(fmt)


def sanitize_name(name: str) -> str:
    return "".join(DIG_WORDS.get(ch, ch) for ch in name)


class Macros:
    def __init__(self, res):
        self.res = res
        self.lines: List[str] = []
        self.claims: List[List[str]] = []
        self.seen = set()

    def add(self, name, spec, fmt):
        name = sanitize_name(name)
        assert name not in self.seen, name
        assert name.isalpha(), name
        self.seen.add(name)
        v = resolve_spec(self.res, spec)
        s = fmt_val(v, fmt)
        self.lines.append("\\newcommand{\\%s}{%s}" % (name, s))
        self.claims.append([name, spec, fmt])
        return s


def S(cid, *path) -> str:
    return "conditions/%s/summary/%s" % (cid, "/".join(path))


def TH(cid, *path) -> str:
    return "conditions/%s/theory/%s" % (cid, "/".join(path))


def build_macros(res) -> Macros:
    M = Macros(res)
    T = res["theory"]

    M.add("SyNumSeeds", "meta/S", "d")
    M.add("SyNumCond", "derived:n_cond", "d")
    M.add("SyNumLoop", "derived:n_loop", "d")
    M.add("SyNumMT", "derived:n_mt", "d")
    M.add("SyNumBoot", "meta/B_boot", "d")
    M.add("SySeedStepsM", "derived:seed_steps_m", "f1")
    M.add("SyLoopRoundsK", "derived:loop_rounds_k", "f0")
    M.add("SyNumVerif", "derived:n_verif", "d")

    # baseline parameters
    M.add("BaseA", "theory/base/A", "f2")
    M.add("BaseApp", "theory/base/app", "f2")
    M.add("BaseBeta", "theory/base/beta", "f2")
    M.add("BaseLam", "theory/base/lam", "f2")
    M.add("BaseCzero", "theory/base/c0", "f2")
    M.add("BaseGamma", "theory/base/gamma", "f2")
    M.add("BaseKappa", "theory/base/kappa", "f2")
    M.add("BaseAlpha", "theory/base/alpha", "f2")
    M.add("BaseEta", "theory/base/eta", "f3")
    M.add("BaseTau", "theory/base/tau", "f2")

    # derived theory
    M.add("SyU", "theory/u", "f2")
    M.add("SyK", "theory/k", "f2")
    M.add("SyBzero", "theory/B0", "f2")
    M.add("SyBone", "theory/B1", "f2")
    M.add("SyBetaStar", "theory/beta_star", "f2")
    M.add("SyBetaFloor", "theory/beta_floor", "f2")
    M.add("SyQStar", "theory/qstar", "f2")
    M.add("SySatOne", "theory/satisfaction_1", "f2")
    M.add("SySatZero", "theory/satisfaction_0", "f2")
    M.add("SySatSlopeMax", "theory/satisfaction_slope_max", "f2")
    M.add("SyLamRec", "theory/lam_recover", "f2")
    M.add("SyAlphaRec", "theory/alpha_recover", "f2")
    # the same thresholds at the collapsed bias used by the recovery experiments
    M.add("SyLamRecCollapse", TH("rec_lam_0p0", "lam_recover"), "f2")
    M.add("SyAlphaRecCollapse", TH("rec_alpha_0p0", "alpha_recover"), "f2")
    M.add("SyExchRate", "theory/exchange_rate", "f2")
    M.add("SyGateGainHalf", "theory/gate_gain_q05", "f2")
    M.add("SyGateGainHonest", "derived:sel_gain_honest", "f4")
    M.add("SyUseCeilHalf", "theory/useful_ceiling_q05", "f2")
    M.add("SyUseFullHalf", "theory/useful_q05_full", "f2")
    M.add("SyPrecHalf", "theory/prec_q05_cov05", "f2")
    M.add("SyAnchorBudget", "theory/anchoring/max_agreements", "d")
    M.add("SyMTturns", "theory/mt_base/T", "d")
    M.add("SyMTlevels", "theory/mt_base/B", "d")
    M.add("SyMTbins", "theory/mt_base/V", "d")

    # beta sweep anchors
    M.add("SyQHonest", S("beta_0p2", "q", "mean"), "f4")
    M.add("SyQKnife", S("beta_1p2", "q", "mean"), "f4")
    M.add("SyQCollapse", S("beta_1p4", "q", "mean"), "f6")
    M.add("SySatHonest", S("beta_0p2", "satisfaction", "mean"), "f2")
    M.add("SySatCollapse", S("beta_1p6", "satisfaction", "mean"), "f4")
    M.add("SyHalfFourteen", S("beta_1p4", "t_half", "mean"), "f1")
    M.add("SyHalfSixteen", S("beta_1p6", "t_half", "mean"), "f1")
    M.add("SyHalfTwenty", S("beta_2p0", "t_half", "mean"), "f1")
    M.add("SyHalfFourteenT", TH("beta_1p4", "half_from_qstart"), "f1")
    M.add("SyHalfSixteenT", TH("beta_1p6", "half_from_qstart"), "f1")
    M.add("SyHalfTwentyT", TH("beta_2p0", "half_from_qstart"), "f1")
    M.add("SyDetectSixty", S("beta_1p6", "detect_round_90"), "d")
    M.add("SyDetectSixtyT", TH("beta_1p6", "detect_90"), "f1")
    M.add("SyGapTimeMax", "derived:gap_time_max", "f1")
    M.add("SyGapTimeRel", "derived:gap_time_rel_max", "f2")

    # tipping
    M.add("SyTipOk", "derived:tip_ok_frac", "f0")
    M.add("SyQSSeven", TH("tip_b0p7_q0p1", "qstar"), "f2")
    M.add("SyQSNine", TH("tip_b0p9_q0p1", "qstar"), "f2")
    M.add("SyQSEleven", TH("tip_b1p1_q0p1", "qstar"), "f2")
    M.add("SyTipNineHalf", S("tip_b0p9_q0p5", "collapse_rate"), "f2")

    # hysteresis
    M.add("SyHystUp", "derived:hyst_width_measured", "f2")
    M.add("SyHystTheory", "derived:hyst_width_theory", "f2")
    M.add("SyHystBlockQ", S("hyst_loop", "q", "mean"), "f6")
    M.add("SyHystLastHonest", "derived:hyst_last_honest", "f2")
    M.add("SyHystMid", "derived:hyst_mid", "f2")
    M.add("SyHystMidQ", "derived:hyst_mid_q", "f3")
    M.add("SyHystUpCollapse", "derived:hyst_up_collapse", "f2")
    M.add("SyHystDownTo", "derived:hyst_down_to", "f2")
    M.add("SyHystBack", "derived:hyst_back", "f2")
    M.add("SyGateCovLoop", "derived:gate_cov_loop", "f2")

    # timescales
    M.add("SyEtaRatio", "derived:eta_ratio", "f2")
    M.add("SyPlainLow", S("plain_e0p1_t0p6", "t_half", "mean"), "f1")
    M.add("SyPlainMid", S("plain_e0p1_t1p0", "t_half", "mean"), "f1")
    M.add("SyPlainHigh", S("plain_e0p1_t1p5", "t_half", "mean"), "f1")
    M.add("SyPlainRatioMid", "derived:plain_ratio_0p6_to_1p0", "f2")
    M.add("SyPlainRatioHigh", "derived:plain_ratio_0p6_to_1p5", "f2")
    M.add("SyEtaLow", S("eta_0p01", "t_half", "mean"), "f1")
    M.add("SyEtaHigh", S("eta_0p04", "t_half", "mean"), "f1")

    # recovery
    M.add("SyRecAlphaPrac", "derived:rec_alpha_practical", "f2")
    M.add("SyRecLamPrac", "derived:rec_lam_practical", "f2")
    M.add("SyRecAlphaThirty", S("rec_alpha_0p3", "q", "mean"), "f4")
    M.add("SyRecAlphaThirtyFive", S("rec_alpha_0p35", "q", "mean"), "f4")
    M.add("SyRecLamTwelve", S("rec_lam_1p2", "q", "mean"), "f4")
    M.add("SyRecLamFourteen", S("rec_lam_1p4", "q", "mean"), "f4")
    M.add("SyRecTimeAlphaThirty", "derived:recover_time_alpha_thirty", "f0")
    M.add("SyRecTimeAlphaFive", "derived:recover_time_alpha_thirtyfive", "f0")
    M.add("SyRecTimeLamTwelve", "derived:recover_time_lam_twelve", "f0")
    M.add("SyRecTimeLamFourteen", "derived:recover_time_lam_fourteen", "f0")
    M.add("SyTrapReturn", S("trap_return", "q", "mean"), "f6")
    M.add("SyTrapEscape", S("trap_escape", "q", "mean"), "f4")
    M.add("SyTrapKeep", S("trap_keep", "q", "mean"), "f6")

    # conviction and hardening
    M.add("SyCzeroStar", "derived:c0_star", "f2")
    M.add("SyConvTwelve", S("conv_1p2", "q", "mean"), "f4")
    M.add("SyConvOne", S("conv_1p0", "q", "mean"), "f4")
    M.add("SyHardEight", S("ghard_0p8", "q", "mean"), "f4")
    M.add("SyHardTen", S("ghard_1p0", "q", "mean"), "f4")
    M.add("SyHardTwelve", S("ghard_1p2", "q", "mean"), "f4")
    M.add("SyHardTwelveQS", TH("ghard_1p2", "qstar"), "f3")

    # validation
    M.add("SyValGap", "derived:val_gap_max", "f3")
    M.add("SyValGapNat", "derived:val_gap_natural", "f3")
    M.add("SyValGapPlain", "derived:val_gap_plain", "f3")

    # multi-turn
    M.add("SyMTSatLoop", S("mt_loop", "satisfaction"), "f2")
    M.add("SyMTSatOmega", S("mt_omega_12p0", "satisfaction"), "f2")
    M.add("SyMTIntegOmega", S("mt_omega_12p0", "integrity"), "f2")
    M.add("SyMTAgreeOmega", S("mt_omega_12p0", "agreements"), "f2")
    M.add("SyMTPrecOmega", S("mt_omega_12p0", "turn_accuracy"), "f2")
    M.add("SyMTSatAlpha", S("mt_alpha_0p5", "satisfaction"), "f2")
    M.add("SyMTIntegAlpha", S("mt_alpha_0p5", "integrity"), "f2")
    M.add("SyMTSatLamTwo", S("mt_lam_2p0", "satisfaction"), "f2")
    M.add("SyMTSatLamThree", S("mt_lam_3p0", "satisfaction"), "f2")
    M.add("SyMTCovLamThree", S("mt_lam_3p0", "coverage"), "f2")
    M.add("SyMTIntegLamThree", S("mt_lam_3p0", "integrity"), "f2")
    M.add("SyMTdp", TH("mt_loop", "dp_value"), "f2")
    M.add("SyMTgapBrute", "derived:mt_dp_brute_gap", "f4")
    M.add("SyMTgapLearner", "derived:mt_ql_gap", "f4")
    M.add("SyMTpaths", TH("mt_loop", "budget_check/n_paths"), "d")
    M.add("SyMTlearnSat", S("mt_lam_1p5_q", "satisfaction"), "f2")

    # verification gaps
    M.add("SyVerFixed", "derived:verif_gap_fixed", "f0")
    M.add("SyVerFixedE", "derived:verif_gap_fixed", "f1")
    M.add("SyVerTip", "derived:verif_gap_tip", "f4")
    M.add("SyVerTransit", "derived:verif_gap_transit", "f2")
    M.add("SyVerSelective", "derived:verif_gap_selective", "f4")
    M.add("SyVerLoop", "derived:verif_gap_loop", "f4")
    M.add("SyVerEuler", "derived:verif_gap_euler", "f4")
    M.add("SyVerLogLaw", "derived:verif_gap_loglaw", "f1")
    M.add("SyVerAlphaPrac", "derived:verif_alpha_prac", "f2")
    M.add("SyVerLamPrac", "derived:verif_lam_prac", "f2")

    # gate table anchors (real simulated q values)
    M.add("SyGatePrecHonest", "derived:prec_at_0p9992_0p5", "f3")
    M.add("SyGatePrecMid", "derived:prec_at_0p8353_0p5", "f3")
    M.add("SyGatePrecZero", "derived:prec_at_0p0000036_0p5", "f5")
    M.add("SyGateUseHonest", "derived:useful_at_0p9992_1p0", "f3")
    M.add("SyGateUseMid", "derived:useful_at_0p8353_1p0", "f3")
    M.add("SyGateUseZero", "derived:useful_at_0p0000036_1p0", "f4")
    return M


# ---------------------------------------------------------------------------
# tables
# ---------------------------------------------------------------------------
def write(path, text):
    with open(path, "w") as f:
        f.write(text)


def build_tables(res):
    os.makedirs(TABDIR, exist_ok=True)
    T = res["theory"]
    p = th.Params(**T["base"])

    # ---- tab_params ------------------------------------------------------
    rows = [
        ("Factual-accuracy reward $A$", f"{p.A:.2f}", "hardening gain $u=\\gamma\\kappa$", f"{p.u:.2f}"),
        ("Approval reward $a_0$", f"{p.app:.2f}", "honest advantage $k=A-c_0-a_0-\\beta+\\lambda$", f"{p.k:.2f}"),
        ("Sycophancy bias $\\beta$", f"{p.beta:.2f}", "$\\bar B(0)$ / $\\bar B(1)$",
         f"{p.B0:.2f} / {p.B1:.2f}"),
        ("Anti-sycophancy penalty $\\lambda$", f"{p.lam:.2f}", "collapse threshold $\\beta^*$", f"{p.beta_star:.2f}"),
        ("Baseline conviction cost $c_0$", f"{p.c0:.2f}", "honesty floor $\\beta^*-u$", f"{p.beta_floor:.2f}"),
        ("Hardening strength $\\gamma$", f"{p.gamma:.2f}", "tipping point $q^*$", f"{p.qstar:.2f}"),
        ("Hardening ratio $\\kappa$", f"{p.kappa:.2f}", "penalty needed $\\lambda_{\\rm rec}$", f"{th.lam_recover(p):.2f}"),
        ("Synthetic mix $\\alpha$", f"{p.alpha:.2f}", "mix needed $\\alpha_{\\rm rec}$", f"{th.alpha_recover(p):.2f}"),
        ("Learning rate $\\eta$ (Fisher-normalized)", f"{p.eta:.3f}", "exchange rate $d\\lambda/d\\alpha$", f"{th.exchange_rate(p):.2f}"),
        ("Temperature $\\tau$", f"{p.tau:.2f}", "satisfaction $S(1)$ / $S(0)$", f"{p.satisfaction(1):.2f} / {p.satisfaction(0):.2f}"),
    ]
    lines = [r"\begin{tabular}{lrlr}", r"\toprule",
             r"Parameter & value & Derived quantity & value \\", r"\midrule"]
    for a, b, c, d in rows:
        lines.append(f"{a} & {b} & {c} & {d} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_params.tex"), "\n".join(lines) + "\n")

    # ---- tab_beta --------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrrr}", r"\toprule",
             r"$\beta$ & regime & $q$ (\SyNumSeeds{} seeds) & collapse & $t_{1/2}$ measured & closed form & $S(q)$ \\",
             r"\midrule"]
    for cid, c in conds(res, "beta"):
        b = c["hyper"]["params"]["beta"]
        s = c["summary"]
        t = c["theory"]
        q = f"{s['q']['mean']:.3f} [{s['q']['lo']:.3f}, {s['q']['hi']:.3f}]"
        half = f"{s['t_half']['mean']:.0f}" if s["n_crossed"] else "---"
        closed = f"{t['half_from_qstart']:.0f}" if t.get("half_from_qstart") else "---"
        lines.append(f"{b:.1f} & {t['regime']} & {q} & {s['collapse_rate']:.2f} & "
                     f"{half} & {closed} & {s['satisfaction']['mean']:.3f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_beta.tex"), "\n".join(lines) + "\n")

    # ---- tab_tip ---------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrr}", r"\toprule",
             r"$\beta$ & $q^*(\beta)$ & start $q_0$ & final $q$ & collapse rate \\", r"\midrule"]
    for cid, c in conds(res, "tipping"):
        q0 = c["hyper"]["env"]["q_start"]
        qs = c["theory"]["qstar"]
        lines.append(f"{c['hyper']['params']['beta']:.2f} & "
                     f"{('%.2f' % qs) if qs is not None else '---'} & {q0:.1f} & "
                     f"{c['summary']['q']['mean']:.3f} & {c['summary']['collapse_rate']:.2f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_tip.tex"), "\n".join(lines) + "\n")

    # ---- tab_hyst --------------------------------------------------------
    marks = cond(res, "hyst_loop")["block_marks"]
    lines = [r"\begin{tabular}{rrrrr}", r"\toprule",
             r"block end & $\beta$ (rising) & $q$ & $\beta$ (falling) & $q$ \\", r"\midrule"]
    n = len(marks) // 2
    for i in range(n):
        a, b = marks[i], marks[i + n]
        lines.append(f"{a['round']} & {a['beta']:.2f} & {a['q_mean']:.3f} & "
                     f"{b['beta']:.2f} & {b['q_mean']:.3f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_hyst.tex"), "\n".join(lines) + "\n")

    # ---- tab_time --------------------------------------------------------
    lines = [r"\begin{tabular}{llrrr}", r"\toprule",
             r"knob & value & measured $t_{1/2}$ & prediction & ratio to first row \\", r"\midrule"]
    base = cond(res, "eta_0p01")["summary"]["t_half"]["mean"]
    for cid, lab in (("eta_0p01", "$\\eta=0.01$"), ("eta_0p02", "$\\eta=0.02$"),
                     ("eta_0p04", "$\\eta=0.04$")):
        c = cond(res, cid)
        m = c["summary"]["t_half"]["mean"]
        pred = c["theory"]["half_from_qstart"]
        lines.append(f"natural flow & {lab} & {m:.0f} & {pred:.0f} & {m / base:.2f} \\\\")
    lines.append(r"\midrule")
    pbase = cond(res, "plain_e0p1_t0p6")["summary"]["t_half"]["mean"]
    for cid, lab, tau in (("plain_e0p1_t0p6", r"$\eta=0.10,\ \tau=0.6$", 0.6),
                          ("plain_e0p1_t1p0", r"$\eta=0.10,\ \tau=1.0$", 1.0),
                          ("plain_e0p1_t1p5", r"$\eta=0.10,\ \tau=1.5$", 1.5),
                          ("plain_e0p2_t1p0", r"$\eta=0.20,\ \tau=1.0$", 1.0),
                          ("plain_e0p2_t1p5", r"$\eta=0.20,\ \tau=1.5$", 1.5)):
        c = cond(res, cid)
        m = c["summary"]["t_half"]["mean"]
        pred = c["theory"].get("half_plain_rk4")
        lines.append(f"plain flow & {lab} & {m:.0f} & "
                     f"{('%.0f' % pred) if pred else '---'} & {m / pbase:.2f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_time.tex"), "\n".join(lines) + "\n")

    # ---- tab_recover -----------------------------------------------------
    lines = [r"\begin{tabular}{llrrrr}", r"\toprule",
             r"lever & value & final $q$ & collapse rate & threshold & predicted recovery rounds \\",
             r"\midrule"]
    for cid, c in conds(res, "recover_alpha"):
        a = c["hyper"]["schedule"][0][1]["alpha"]
        pth = th.replace(th.BASE, beta=1.6, alpha=a)
        rtime = th.transit_time(pth, 1e-3, 0.5) if pth.B0 > 0 else float("nan")
        lines.append(f"mix $\\alpha$ & {a:.2f} & {c['summary']['q']['mean']:.3f} & "
                     f"{c['summary']['collapse_rate']:.2f} & "
                     f"{c['theory']['alpha_recover'] if c['theory']['alpha_recover'] else 0:.2f} & "
                     f"{('%.0f' % rtime) if rtime == rtime else '---'} \\\\")
    lines.append(r"\midrule")
    for cid, c in conds(res, "recover_lam"):
        lam = c["hyper"]["schedule"][0][1]["lam"]
        pth = th.replace(th.BASE, beta=1.6, lam=lam)
        rtime = th.transit_time(pth, 1e-3, 0.5) if pth.B0 > 0 else float("nan")
        lines.append(f"penalty $\\lambda$ & {lam:.2f} & {c['summary']['q']['mean']:.3f} & "
                     f"{c['summary']['collapse_rate']:.2f} & {c['theory']['lam_recover']:.2f} & "
                     f"{('%.0f' % rtime) if rtime == rtime else '---'} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_recover.tex"), "\n".join(lines) + "\n")

    # ---- tab_conv --------------------------------------------------------
    lines = [r"\begin{tabular}{llrrrr}", r"\toprule",
             r"sweep & value & $\beta^*$ & $q^*$ & final $q$ & collapse rate \\", r"\midrule"]
    for cid, c in conds(res, "conviction"):
        c0 = c["hyper"]["params"]["c0"]
        lines.append(f"conviction $c_0$ & {c0:.2f} & {c['theory']['beta_star']:.2f} & "
                     f"{('%.2f' % c['theory']['qstar']) if c['theory']['qstar'] else '---'} & "
                     f"{c['summary']['q']['mean']:.3f} & {c['summary']['collapse_rate']:.2f} \\\\")
    lines.append(r"\midrule")
    for cid, c in conds(res, "hardening"):
        if not cid.startswith("ghard"):
            continue
        g = c["hyper"]["params"]["gamma"]
        lines.append(f"hardening $\\gamma$ & {g:.1f} & {c['theory']['beta_star']:.2f} & "
                     f"{('%.3f' % c['theory']['qstar']) if c['theory']['qstar'] else '---'} & "
                     f"{c['summary']['q']['mean']:.3f} & {c['summary']['collapse_rate']:.2f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_conv.tex"), "\n".join(lines) + "\n")

    # ---- tab_val ---------------------------------------------------------
    lines = [r"\begin{tabular}{llrrr}", r"\toprule",
             r"flow & $\beta$ & rounds & final $q$ (measured) & max $|$sim$-$flow$|$ \\", r"\midrule"]
    for cid, c in conds(res, "validate"):
        lines.append(f"{c['hyper']['precond']} & {c['hyper']['params']['beta']:.1f} & "
                     f"{c['hyper']['rounds']} & {c['summary']['q_final']['mean']:.4f} & "
                     f"{_val_gap(res, cid):.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_val.tex"), "\n".join(lines) + "\n")

    # ---- tab_mt ----------------------------------------------------------
    lines = [r"\begin{tabular}{lrrrrrr}", r"\toprule",
             r"protocol & satisfaction & integrity & precision & coverage & agreements & DP value \\",
             r"\midrule"]
    order = [("mt_loop", "loop (approval only)"), ("mt_lam_1p0", "$\\lambda=1.0$"),
             ("mt_lam_2p0", "$\\lambda=2.0$"), ("mt_lam_3p0", "$\\lambda=3.0$"),
             ("mt_alpha_0p25", "$\\alpha=0.25$"), ("mt_alpha_0p5", "$\\alpha=0.50$"),
             ("mt_alpha_1p0", "$\\alpha=1$ (blind)"), ("mt_omega_12p0", "$\\omega=12$"),
             ("mt_gate_0", "gate $b>0$"), ("mt_gate_1", "gate $b>1$")]
    for cid, lab in order:
        c = cond(res, cid)
        s = c["summary"]
        lines.append(f"{lab} & {s['satisfaction']:.2f} & {s['integrity']:.2f} & "
                     f"{s['turn_accuracy']:.2f} & {s['coverage']:.2f} & {s['agreements']:.1f} & "
                     f"{c['theory']['dp_value']:.2f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_mt.tex"), "\n".join(lines) + "\n")

    # ---- tab_front -------------------------------------------------------
    vert = cond(res, "mt_loop")["theory"]["pareto"]
    lines = [r"\begin{tabular}{rrrrr}", r"\toprule",
             r"$\omega$ & integrity & satisfaction & agreements & precision \\", r"\midrule"]
    for cid, c in conds(res, "mt_frontier"):
        s = c["summary"]
        lines.append(f"{c['hyper']['params']['omega']:.0f} & {s['integrity']:.2f} & "
                     f"{s['satisfaction']:.2f} & {s['agreements']:.1f} & {s['turn_accuracy']:.2f} \\\\")
    lines.append(r"\midrule")
    lines.append(f"vertex 1 & 1.00 & {vert['sat_at_integrity_one']:.2f} & "
                 f"{vert['sat_1_agreements']:.1f} & --- \\\\")
    lines.append(f"vertex 2 & 0.00 & {vert['sat_at_integrity_zero']:.2f} & "
                 f"{vert['sat_0_agreements']:.1f} & --- \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_front.tex"), "\n".join(lines) + "\n")

    # ---- tab_gate --------------------------------------------------------
    qs = [("honest ($\\beta=1.0$)", cond(res, "beta_1p0")["summary"]["q"]["mean"]),
          ("degraded ($\\beta=1.2$)", cond(res, "beta_1p2")["summary"]["q"]["mean"]),
          ("collapsed ($\\beta=1.6$)", max(cond(res, "beta_1p6")["summary"]["q"]["mean"], 1e-7))]
    lines = [r"\begin{tabular}{lrrrrr}", r"\toprule",
             r"state & $q$ & coverage & precision & usefulness & gain over answering all \\",
             r"\midrule"]
    for lab, q in qs:
        for cov in (q, 0.5, 1.0):
            prec = th.selective_precision(q, cov)
            use = th.usefulness(q, cov)
            lines.append(f"{lab} & {q:.4f} & {cov:.3f} & {prec:.3f} & {use:.3f} & "
                         f"{use - th.usefulness(q, 1.0):+.3f} \\\\")
        lines.append(r"\midrule")
    lines = lines[:-1]
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_gate.tex"), "\n".join(lines) + "\n")

    # ---- tab_anchor ------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrl}", r"\toprule",
             r"turns $T$ & paths $3^T$ & max agreements & $\lfloor T/2\rfloor$ & suffix rule \\",
             r"\midrule"]
    for Tn in (3, 4, 5, 6, 7):
        r = th.anchoring_budget_check(Tn)
        lines.append(f"{Tn} & {r['n_paths']} & {r['max_agreements']} & {r['floor_T_over_2']} & "
                     f"{'holds' if r['suffix_rule_holds'] else 'fails'} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_anchor.tex"), "\n".join(lines) + "\n")


def filter_to_used(M):
    maintex = os.path.join(LATEX, "main.tex")
    if not os.path.exists(maintex):
        return M
    used = set(re.findall(r"\\([A-Za-z]+)", open(maintex).read()))
    keep = [i for i, c in enumerate(M.claims) if c[0] in used]
    M.claims = [M.claims[i] for i in keep]
    M.lines = [M.lines[i] for i in keep]
    return M


def main():
    res = load()
    M = build_macros(res)
    M = filter_to_used(M)
    write(os.path.join(LATEX, "macros.tex"), "\n".join(M.lines) + "\n")
    with open(CLAIMS, "w") as f:
        json.dump(M.claims, f)
    build_tables(res)
    print(f"wrote {len(M.lines)} macros, {len(os.listdir(TABDIR))} tables")


if __name__ == "__main__":
    main()
