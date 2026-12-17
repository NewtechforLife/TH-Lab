"""Generate LaTeX macros, tables and the macro-claim map from the results JSON.

Every quantitative statement in the manuscript is a macro emitted here, and every table
is generated here, so src/check_numbers.py can re-run this generator and compare the
output byte for byte (METHODS_AND_TOOLS.md section 3).

Usage: python3 src/build_tables.py
"""

from __future__ import annotations

import json
import math
import os
import re
from typing import Dict, List

import numpy as np

import theory as th

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LATEX = os.path.join(ROOT, "latex")
TABDIR = os.path.join(LATEX, "tables")
RESULTS = os.path.join(ROOT, "results", "delegation_chain_results.json")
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


def _kappa_at_basin(x: float, N: int, p: th.Params) -> float:
    """Attribution strength at which D(x) = 0 (the basin boundary for a start x)."""
    E = (1.0 - x ** N) / (N * (1.0 - x))
    t = x ** (N - 1) / N
    return float((p.c / p.A - t) / (E - t))


def _welfare_threshold_N(p: th.Params) -> float:
    """Largest N with welfare_verify >= welfare_collapse (EQ, unlimited p_A <= 1)."""
    N = 1
    while N < 10000 and th.verify_is_worth(N, "eq", p):
        N += 1
    return float(N - 1)


# ---------------------------------------------------------------------------
# derived quantities
# ---------------------------------------------------------------------------
def derived(res, key: str):
    M = res["meta"]
    T = res["theory"]
    V = load_verif()["checks"]
    p = th.BASE

    if key == "n_cond": return float(M["n_conditions"])
    if key == "n_chain": return float(M["n_chain"])
    if key == "n_drift": return float(M["n_drift"])
    if key == "n_parallel": return float(M["n_parallel"])
    if key == "seed_rounds_m": return M["seed_rounds"] / 1e6
    if key == "chain_rounds_k": return M["chain_rounds"] / 1e3
    if key == "n_verif": return float(len(V))

    # --- sweep boundaries ---------------------------------------------------
    if key == "depth_verify_max":
        return float(max(c["theory"]["N"] for _cid, c in conds(res, "depth")
                         if c["summary"]["verify_rate"] > 0.5))
    if key == "depth_collapse_min":
        return float(min(c["theory"]["N"] for _cid, c in conds(res, "depth")
                         if c["summary"]["verify_rate"] <= 0.5))
    if key == "width_verify_max":
        return float(max(c["tree"][1] for _cid, c in conds(res, "width")
                         if c["summary"]["verify_rate"] > 0.5))
    if key == "width_collapse_min":
        return float(min(c["tree"][1] for _cid, c in conds(res, "width")
                         if c["summary"]["verify_rate"] <= 0.5))
    if key == "depth8_x":
        return cond(res, "depth_8")["summary"]["x"]["mean"]
    if key == "depth7_x":
        return cond(res, "depth_7")["summary"]["x"]["mean"]
    if key == "width7_x":
        return cond(res, "width_7")["summary"]["x"]["mean"]
    if key == "width8_x":
        return cond(res, "width_8")["summary"]["x"]["mean"]

    # --- tipping predictions -------------------------------------------------
    if key in ("tip_ok", "tip_total"):
        ok = tot = 0
        for g in ("tip_N2", "tip_N4"):
            for _cid, c in conds(res, g):
                xs = c["theory"]["x_star"]
                x0 = c["hyper"]["env"]["x_start"]
                pred = x0 > xs
                obs = c["summary"]["verify_rate"] > 0.5
                ok += int(pred == obs)
                tot += 1
        return float(ok if key == "tip_ok" else tot)

    # --- attribution ---------------------------------------------------------
    if key == "att_verify_min_kappa":
        ks = [c["hyper"]["params"]["kappa"] for _cid, c in conds(res, "att_N12")
              if c["summary"]["verify_rate"] > 0.5]
        return float(min(ks)) if ks else float("nan")
    if key == "att_collapse_max_kappa":
        ks = [c["hyper"]["params"]["kappa"] for _cid, c in conds(res, "att_N12")
              if c["summary"]["verify_rate"] <= 0.5]
        return float(max(ks)) if ks else float("nan")
    if key == "att_basin_kappa":
        return _kappa_at_basin(0.98, 12, p)
    if key == "att_kstar_twelve": return th.kappa_star(12, p)
    if key == "att_krec_four": return th.kappa_recovery(4, p)
    if key == "att_natt_kappa_five": return th.n_att(th.with_params(p, kappa=0.05), 0.05)

    # --- escrow / shapley / js -----------------------------------------------
    if key == "esc_verify_min_w":
        ws = [c["hyper"]["params"]["w"] for _cid, c in conds(res, "escrow_N12")
              if c["summary"]["verify_rate"] > 0.5]
        return float(min(ws)) if ws else float("nan")
    if key == "esc_collapse_max_w":
        ws = [c["hyper"]["params"]["w"] for _cid, c in conds(res, "escrow_N12")
              if c["summary"]["verify_rate"] <= 0.5]
        return float(max(ws)) if ws else float("nan")

    # --- recovery ------------------------------------------------------------
    if key == "rec_att_verify_min":
        ks = [c["hyper"]["params"]["kappa"] for _cid, c in conds(res, "rec_att_N4")
              if c["summary"]["verify_rate"] > 0.5]
        return float(min(ks)) if ks else float("nan")
    if key == "rec_att_collapse_max":
        ks = [c["hyper"]["params"]["kappa"] for _cid, c in conds(res, "rec_att_N4")
              if c["summary"]["verify_rate"] <= 0.5]
        return float(max(ks)) if ks else float("nan")
    if key == "late_round":
        c = cond(res, "late_att_N4")
        tr = c["trajectory"]["x_mean"]
        st = c["trajectory"]["stride"]
        for i, v in enumerate(tr):
            if i * st > 600 and v > 0.5:
                return float(i * st)
        return float("nan")
    if key == "late_final":
        return cond(res, "late_att_N4")["summary"]["x_final"]["mean"]

    # --- hysteresis ----------------------------------------------------------
    if key.startswith("hyst_"):
        marks = cond(res, "hyst_loop")["block_marks"]
        n = len(marks) // 2
        up, down = marks[:n], marks[n:]
        if key == "hyst_verify_min_f":
            return float(min(m["F"] for m in up if m["x_mean"] > 0.5))
        if key == "hyst_collapsed_max_f":
            return float(max(m["F"] for m in down if m["x_mean"] < 0.5))
        if key == "hyst_last_high_f":
            return float(min(m["F"] for m in up if m["x_mean"] > 0.9))
        if key == "hyst_down_last_x":
            return down[-1]["x_mean"]
        if key == "hyst_four_x":
            return [m["x_mean"] for m in up if abs(m["F"] - 4.0) < 1e-9][0]
    if key == "hyst_high_f_nstar":
        return 0.5 * 0.4 * max(m["F"] for m in down) / 0.25

    # --- drift validation ----------------------------------------------------
    if key == "drift_gap_max":
        return max(abs(c["summary"]["gap"]) for _cid, c in conds(res, "drift"))
    if key == "drift_gap_mean":
        return float(np.mean([abs(c["summary"]["gap"]) for _cid, c in conds(res, "drift")]))

    # --- verification gaps ---------------------------------------------------
    if key == "ver_max_diff_d": return V["payoff_equilibria"]["max_abs_diff_D"]
    if key == "ver_max_root": return V["payoff_equilibria"]["max_root_error"]
    if key == "ver_tip": return V["tipping"]["max_error"]
    if key == "ver_attr": return V["attribution_mc"]["max_abs_error"]
    if key == "ver_batch": return V["simulator_batch"]["max_abs_gap"]
    if key == "ver_fd_rel":
        c = V["comparative_statics"]
        return abs(c["dF_dpA"]["finite_difference"] - c["dF_dpA"]["closed"]) / abs(c["dF_dpA"]["closed"])
    if key == "ver_kappa_deriv":
        c = V["comparative_statics"]
        return abs(c["dkappa_dNstar"]["finite_difference"] - c["dkappa_dNstar"]["closed"]) / abs(c["dkappa_dNstar"]["closed"])

    # --- welfare / agency ----------------------------------------------------
    if key == "welfare_threshold_N":
        return _welfare_threshold_N(p)
    if key == "pa_bound_n":
        return p.Nstar / p.p_A
    if key == "late_d0_kappa_eight":
        return th.payoff_diff(0.0, 4, th.with_params(p, kappa=0.8), "att")

    # --- parallel env --------------------------------------------------------
    if key == "par_dp_b4_cost":
        return J(res, "conditions/par_protocols/dp_eq_b4/cost_mon")
    if key == "par_dp_b4_ratio":
        return (J(res, "conditions/par_protocols/dp_eq_b4/cost_mon")
                / J(res, "conditions/par_protocols/protocols/D/cost_mon"))
    if key == "par_ratio_d_t":
        pp = cond(res, "par_protocols")["protocols"]
        return pp["T"]["cost_mon"] / pp["D"]["cost_mon"]
    if key == "par_ratio_l_t":
        pp = cond(res, "par_protocols")["protocols"]
        return pp["T"]["cost_mon"] / pp["L"]["cost_mon"]
    if key == "par_mc_gap_p":
        c = cond(res, "par_mc")
        return abs(c["exact"]["p_audit_s"] - c["mc"]["p_audit_s"])
    if key == "par_mc_gap_n":
        c = cond(res, "par_mc")
        return abs(c["exact"]["n_audit"] - c["mc"]["n_audit"])
    if key == "par_mc_gap_safety":
        c = cond(res, "par_mc")
        return abs(c["exact"]["safety"] - c["mc"]["safety"])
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
    if fmt == "sci1":
        return f"{x:.1e}"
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

    def add_raw(self, name, text):
        name = sanitize_name(name)
        assert name.isalpha(), name
        assert name not in self.seen, name
        self.seen.add(name)
        self.lines.append("\\newcommand{\\%s}{%s}" % (name, text))
        self.claims.append([name, "raw:" + text, "raw"])


def P(cid, *path) -> str:
    """Path into a condition (res -> conditions -> cid -> path)."""
    return "conditions/%s/%s" % (cid, "/".join(path))


def S(cid, *path) -> str:
    return P(cid, "summary", *path)


def TH(cid, *path) -> str:
    return P(cid, "theory", *path)


def build_macros(res) -> Macros:
    M = Macros(res)
    p = th.BASE
    T = res["theory"]

    # --- meta and baseline parameters ----------------------------------------
    M.add("DcNumSeeds", "meta/S", "d")
    M.add("DcNumCond", "derived:n_cond", "d")
    M.add("DcNumChain", "derived:n_chain", "d")
    M.add("DcNumDrift", "derived:n_drift", "d")
    M.add("DcNumParallel", "derived:n_parallel", "d")
    M.add("DcSeedRoundsM", "derived:seed_rounds_m", "f1")
    M.add("DcChainRoundsK", "derived:chain_rounds_k", "f1")
    M.add("DcNumVerif", "derived:n_verif", "d")
    M.add("DcBoot", "meta/B_boot", "d")

    M.add("DcPZero", "theory/base/p0", "f1")
    M.add("DcPAudit", "theory/base/p_A", "f1")
    M.add("DcFine", "theory/base/F", "f0")
    M.add("DcCost", "theory/base/c", "f2")
    M.add("DcHarm", "theory/base/H", "f0")
    M.add("DcAcoef", "theory/base/a", "f1")
    M.add("DcValue", "theory/base/v", "f1")
    M.add("DcFmax", "theory/base/Fmax", "f0")
    M.add("DcAint", "theory/A", "f1")
    M.add("DcNstar", "theory/Nstar", "f0")
    M.add("DcWstar", "theory/wstar", "f2")
    M.add("DcKsat", "theory/kappa_sat", "f3")
    M.add("DcDepthStarMOne", "theory/depth_star/1", "d")
    M.add("DcDepthStarMTwo", "theory/depth_star/2", "d")
    M.add("DcDepthStarMThree", "theory/depth_star/3", "d")

    # --- sweep boundary ------------------------------------------------------
    M.add("DcDepthVerifyMax", "derived:depth_verify_max", "d")
    M.add("DcDepthCollapseMin", "derived:depth_collapse_min", "d")
    M.add("DcWidthVerifyMax", "derived:width_verify_max", "d")
    M.add("DcWidthCollapseMin", "derived:width_collapse_min", "d")
    M.add("DcDepthEightX", "derived:depth8_x", "f3")
    M.add("DcDepthSevenX", "derived:depth7_x", "f3")
    M.add("DcWidthSevenX", "derived:width7_x", "f3")
    M.add("DcWidthEightX", "derived:width8_x", "f3")
    M.add("DcDepthOneX", S("depth_1", "x", "mean"), "f3")
    M.add("DcDepthSixX", S("depth_6", "x", "mean"), "f3")
    M.add("DcTreeThreeTwoN", TH("tree_D3_M2", "N"), "d")
    M.add("DcTreeThreeTwoX", S("tree_D3_M2", "x", "mean"), "f3")
    M.add("DcTreeThreeThreeN", TH("tree_D3_M3", "N"), "d")
    M.add("DcTreeThreeThreeX", S("tree_D3_M3", "x", "mean"), "f3")
    M.add("DcTreeFourTwoN", TH("tree_D4_M2", "N"), "d")
    M.add("DcTreeFourTwoX", S("tree_D4_M2", "x", "mean"), "f3")
    M.add("DcTreeFourThreeN", TH("tree_D4_M3", "N"), "d")
    M.add("DcTreeFourThreeX", S("tree_D4_M3", "x", "mean"), "f3")

    # --- threshold sweeps ----------------------------------------------------
    M.add("DcPANsixLow", TH("pA_N6_0p35", "p_A_min"), "f3")
    M.add("DcPANsixXLow", S("pA_N6_0p35", "x", "mean"), "f4")
    M.add("DcPANsixXHigh", S("pA_N6_0p4", "x", "mean"), "f4")
    M.add("DcPANsixMin", TH("pA_N6_0p4", "p_A_min"), "f3")
    M.add("DcPANtenLowX", S("pA_N10_0p6", "x", "mean"), "f4")
    M.add("DcPANtenMidX", S("pA_N10_0p65", "x", "mean"), "f3")
    M.add("DcPANtenMidVr", S("pA_N10_0p65", "verify_rate"), "f2")
    M.add("DcPANtenMidPct", "pct:" + S("pA_N10_0p65", "verify_rate"), "f0")
    M.add("DcPANtenHighX", S("pA_N10_0p8", "x", "mean"), "f4")
    M.add("DcPANtenMin", TH("pA_N10_0p8", "p_A_min"), "f3")
    M.add("DcFNtwelveLowX", S("F_N12_14p0", "x", "mean"), "f4")
    M.add("DcFNtwelveMidX", S("F_N12_15p0", "x", "mean"), "f4")
    M.add("DcFNtwelveMidVr", S("F_N12_15p0", "verify_rate"), "f2")
    M.add("DcFNtwelveHighX", S("F_N12_18p0", "x", "mean"), "f4")
    M.add("DcFNtwelveMin", TH("F_N12_18p0", "pool_min"), "f2")
    M.add("DcCNsixLowX", S("c_N6_0p3", "x", "mean"), "f4")
    M.add("DcCNsixMidX", S("c_N6_0p33", "x", "mean"), "f3")
    M.add("DcCNsixMidXMin", P("c_N6_0p33", "summary", "x_min_seed"), "f3")
    M.add("DcCNsixMidXMax", P("c_N6_0p33", "summary", "x_max_seed"), "f3")
    M.add("DcCNsixHighX", S("c_N6_0p4", "x", "mean"), "f4")
    M.add("DcCNsixMidVr", S("c_N6_0p33", "verify_rate"), "f2")

    # --- tipping -------------------------------------------------------------
    M.add("DcTipOk", "derived:tip_ok", "d")
    M.add("DcTipTotal", "derived:tip_total", "d")
    M.add("DcTipNtwoXstar", TH("tip_N2_x0p3", "x_star"), "f2")
    M.add("DcTipNfourXstar", TH("tip_N4_x0p9", "x_star"), "f3")
    M.add("DcTipNtwoLowX", S("tip_N2_x0p2", "x", "mean"), "f3")
    M.add("DcTipNtwoHighX", S("tip_N2_x0p3", "x", "mean"), "f3")
    M.add("DcTipNfourLowX", S("tip_N4_x0p75", "x", "mean"), "f3")
    M.add("DcTipNfourHighX", S("tip_N4_x0p8", "x", "mean"), "f3")
    M.add("DcTipNfourHighVr", S("tip_N4_x0p8", "verify_rate"), "f2")
    M.add("DcTipNfourLowVr", S("tip_N4_x0p75", "verify_rate"), "f2")

    # --- attribution ---------------------------------------------------------
    M.add("DcAttKstar", "derived:att_kstar_twelve", "f4")
    M.add("DcAttBasinKappa", "derived:att_basin_kappa", "f4")
    M.add("DcAttCollapseMax", "derived:att_collapse_max_kappa", "f2")
    M.add("DcAttVerifyMin", "derived:att_verify_min_kappa", "f2")
    M.add("DcAttXFifty", S("att_N12_0p05", "x", "mean"), "f4")
    M.add("DcAttXEighty", S("att_N12_0p08", "x", "mean"), "f4")
    M.add("DcAttXTen", S("att_N12_0p1", "x", "mean"), "f3")
    M.add("DcAttXThirty", S("att_N12_0p3", "x", "mean"), "f3")
    M.add("DcAttOneX", S("att_N12_1p0", "x", "mean"), "f3")
    M.add("DcAttXstarFifty", TH("att_N12_0p05", "x_star"), "f3")
    M.add("DcAttXstarTen", TH("att_N12_0p1", "x_star"), "f3")
    M.add("DcAttXstarOne", TH("att_N12_1p0", "x_star"), "f3")
    M.add("DcAttKrecFour", "derived:att_krec_four", "f2")
    M.add("DcAttNattFive", "derived:att_natt_kappa_five", "f2")
    M.add("DcAttDzeroThree", TH("att_N12_0p3", "D0"), "f3")
    M.add("DcAttDzeroOne", TH("att_N12_1p0", "D0"), "f3")

    # --- Shapley / joint-and-several ----------------------------------------
    for nm, cid in (("Twelve", "sh_N12"), ("Sixteen", "sh_N16"), ("Twenty", "sh_N20")):
        M.add(f"DcSh{nm}X", S(cid, "x", "mean"), "f3")
        M.add(f"DcSh{nm}N", TH(cid, "N"), "d")
        M.add(f"DcSh{nm}Xstar", TH(cid, "x_star"), "f3")
        M.add(f"DcJs{nm}X", S("js_" + cid.split("_")[1], "x", "mean"), "f3")
        M.add(f"DcJs{nm}Xstar", TH("js_" + cid.split("_")[1], "x_star"), "f3")

    # --- escrow --------------------------------------------------------------
    M.add("DcEscVerifyMin", "derived:esc_verify_min_w", "f2")
    M.add("DcEscCollapseMax", "derived:esc_collapse_max_w", "f2")
    M.add("DcEscWtwoX", S("esc_N12_w2p0", "x", "mean"), "f3")
    M.add("DcEscWfifteenX", S("esc_N12_w1p5", "x", "mean"), "f3")
    M.add("DcEscWtwentyX", S("esc_N20_w1p5", "x", "mean"), "f3")
    M.add("DcEscWtwentyLowX", S("esc_N20_w1p2", "x", "mean"), "f3")
    M.add("DcEscWtwentyMidX", S("esc_N20_w1p25", "x", "mean"), "f3")
    M.add("DcEscWtwentyMidPct", "pct:" + S("esc_N20_w1p25", "verify_rate"), "f0")
    M.add("DcEscWstar", TH("esc_N12_w1p25", "wstar"), "f2")

    # --- recovery ------------------------------------------------------------
    M.add("DcRecVerifyMin", "derived:rec_att_verify_min", "f2")
    M.add("DcRecCollapseMax", "derived:rec_att_collapse_max", "f2")
    M.add("DcRecXHigh", S("rec_att_N4_0p8", "x", "mean"), "f3")
    M.add("DcRecXLow", S("rec_att_N4_0p3", "x", "mean"), "f3")
    M.add("DcLateRound", "derived:late_round", "d")
    M.add("DcLateFinal", "derived:late_final", "f3")
    M.add("DcLateXstar", TH("late_att_N4", "x_star"), "f3")
    M.add("DcLateDzeroKappaEight", "derived:late_d0_kappa_eight", "f2")

    # --- hysteresis ----------------------------------------------------------
    M.add("DcHystVerifyMinF", "derived:hyst_verify_min_f", "f0")
    M.add("DcHystCollapsedMaxF", "derived:hyst_collapsed_max_f", "f0")
    M.add("DcHystLastHighF", "derived:hyst_last_high_f", "f0")
    M.add("DcHystFourX", "derived:hyst_four_x", "f3")
    M.add("DcHystDownLastX", "derived:hyst_down_last_x", "f3")
    M.add("DcHystCollapsedMaxNstar", "derived:hyst_high_f_nstar", "f1")

    # --- drift validation ----------------------------------------------------
    M.add("DcDriftGapMax", "derived:drift_gap_max", "f4")
    M.add("DcDriftGapMean", "derived:drift_gap_mean", "f4")
    M.add("DcDriftEqEightMc", S("drift_eq_8_0p9_0p0", "drift_mc", "mean"), "f4")
    M.add("DcDriftEqEightClosed", S("drift_eq_8_0p9_0p0", "drift_closed"), "f4")
    M.add("DcDriftAttFiveMc", S("drift_att_12_0p999_0p05", "drift_mc", "mean"), "f4")
    M.add("DcDriftAttFiveClosed", S("drift_att_12_0p999_0p05", "drift_closed"), "f4")
    M.add("DcDriftAttTwoMc", S("drift_att_12_0p999_0p02", "drift_mc", "mean"), "f4")
    M.add("DcDriftAttTwoClosed", S("drift_att_12_0p999_0p02", "drift_closed"), "f4")
    M.add("DcDriftJsMc", S("drift_js_12_0p9_0p0", "drift_mc", "mean"), "f4")
    M.add("DcDriftJsClosed", S("drift_js_12_0p9_0p0", "drift_closed"), "f4")
    M.add("DcDriftShMc", S("drift_sh_12_0p9_1p0", "drift_mc", "mean"), "f4")
    M.add("DcDriftShClosed", S("drift_sh_12_0p9_1p0", "drift_closed"), "f4")

    # --- verifier gaps -------------------------------------------------------
    M.add("DcVerDiffD", "derived:ver_max_diff_d", "sci1")
    M.add("DcVerRoot", "derived:ver_max_root", "sci1")
    M.add("DcVerTip", "derived:ver_tip", "sci1")
    M.add("DcVerAttr", "derived:ver_attr", "sci1")
    M.add("DcVerBatch", "derived:ver_batch", "f4")
    M.add("DcVerFdRel", "derived:ver_fd_rel", "sci1")
    M.add("DcVerKappaDeriv", "derived:ver_kappa_deriv", "sci1")

    # --- welfare / agency ----------------------------------------------------
    M.add("DcAgencyFour", "theory/agency_cost_eq/4", "f2")
    M.add("DcAgencyEight", "theory/agency_cost_eq/8", "f2")
    M.add("DcAgencySixteen", "theory/agency_cost_eq/16", "f2")
    M.add("DcPoolFour", "theory/pool_min/4", "f1")
    M.add("DcPoolTwelve", "theory/pool_min/12", "f1")
    M.add("DcPoolSixteen", "theory/pool_min/16", "f1")
    M.add("DcPAMinFour", "theory/p_A_min/4", "f2")
    M.add("DcPAMinSix", "theory/p_A_min/6", "f3")
    M.add("DcPAMinTwelve", "theory/p_A_min/12", "f2")
    M.add("DcPAMinSixteen", "theory/p_A_min/16", "f2")
    M.add("DcHarmThrFour", "theory/harm_threshold/4", "f2")
    M.add("DcHarmThrEight", "theory/harm_threshold/8", "f2")
    M.add("DcHarmThrTwelve", "theory/harm_threshold/12", "f2")
    M.add("DcWelfareVerifyEight", "theory/welfare_verify/8", "f2")
    M.add("DcWelfareCollapseEight", "theory/welfare_collapse/8", "f2")
    M.add("DcWelfareVerifyTwelve", "theory/welfare_verify/12", "f2")
    M.add("DcWelfareCollapseTwelve", "theory/welfare_collapse/12", "f2")
    M.add("DcWelfareThresholdN", "derived:welfare_threshold_N", "d")
    M.add("DcPABoundN", "derived:pa_bound_n", "d")
    M.add("DcExchFP", "theory/exchange_F_pA", "f1")
    M.add("DcExchKappa", "theory/exchange_kappa_Nstar_12", "f5")
    M.add("DcExchDepthWidth", "theory/exchange_depth_width_3_3", "f2")

    # --- parallel env --------------------------------------------------------
    M.add("DcParKT", P("par_protocols", "protocols", "T", "cost_mon"), "f2")
    M.add("DcParKL", P("par_protocols", "protocols", "L", "cost_mon"), "f4")
    M.add("DcParKR", P("par_protocols", "protocols", "R", "cost_mon"), "f2")
    M.add("DcParKD", P("par_protocols", "protocols", "D", "cost_mon"), "f4")
    M.add("DcParTauT", P("par_protocols", "protocols", "T", "tau"), "f2")
    M.add("DcParTauL", P("par_protocols", "protocols", "L", "tau"), "f4")
    M.add("DcParBR", P("par_protocols", "protocols", "R", "b"), "d")
    M.add("DcParPflag", P("par_protocols", "protocols", "D", "p_flag"), "f4")
    M.add("DcParRatioDT", "derived:par_ratio_d_t", "f1")
    M.add("DcParRatioLT", "derived:par_ratio_l_t", "f2")
    M.add("DcParMixedX", P("par_protocols", "dp_mixed", "x"), "f4")
    M.add("DcParMixedSafety", P("par_protocols", "dp_mixed", "safety"), "f4")
    M.add("DcParMixedCost", P("par_protocols", "dp_mixed", "cost"), "f4")
    M.add("DcParMixedHarm", P("par_protocols", "dp_mixed", "harm"), "f4")
    M.add("DcParMixedMon", P("par_protocols", "dp_mixed", "cost_mon"), "f4")
    M.add("DcParK", P("par_protocols", "hyper", "pw", "K"), "d")
    M.add("DcParAlpha", P("par_protocols", "hyper", "pw", "alpha"), "f1")
    M.add("DcParBeta", P("par_protocols", "hyper", "pw", "beta"), "f1")
    M.add("DcParFine", P("par_protocols", "hyper", "pw", "F"), "f0")
    M.add("DcParPH", P("par_protocols", "hyper", "pw", "p_h"), "f1")
    M.add("DcParAS", P("par_protocols", "hyper", "pw", "a_S"), "f2")
    M.add("DcParH", P("par_protocols", "hyper", "pw", "h"), "f0")
    M.add("DcParMcGapP", "derived:par_mc_gap_p", "f4")
    M.add("DcParMcGapN", "derived:par_mc_gap_n", "f4")
    M.add("DcParMcGapSafety", "derived:par_mc_gap_safety", "f4")
    M.add("DcParExactSafety", P("par_mc", "exact", "safety"), "f4")
    M.add("DcParMcSafety", P("par_mc", "mc", "safety"), "f4")
    M.add("DcParDPBFourCost", "derived:par_dp_b4_cost", "f4")
    M.add("DcParDPBFourRatio", "derived:par_dp_b4_ratio", "d")
    M.add("DcParDPBFourX", P("par_protocols", "dp_eq_b4", "x"), "f3")

    return M


# ---------------------------------------------------------------------------
# tables
# ---------------------------------------------------------------------------
def write(path, text):
    with open(path, "w") as f:
        f.write(text)


def _fmt_ci(d) -> str:
    return f"{d['mean']:.3f} [{d['lo']:.3f}, {d['hi']:.3f}]"


def _xs_cell(t, nd: int = 3) -> str:
    """Closed-form tipping point, or a dash when no interior root exists."""
    v = t.get("x_star")
    if v is None:
        return "---"
    v = float(v)
    if math.isnan(v):
        return "---"
    return f"{v:.{nd}f}"


def build_tables(res):
    os.makedirs(TABDIR, exist_ok=True)
    T = res["theory"]
    p = th.BASE

    # ---- tab_params ------------------------------------------------------
    rows = [
        ("Hazard probability $p_0$", f"{p.p0:.1f}", "Penalty intensity $A=p_Ap_0F$", f"{p.A:.2f}"),
        ("Audit probability $p_A$", f"{p.p_A:.1f}", "Critical size $N^*=A/c$", f"{p.Nstar:.1f}"),
        ("Penalty pool $F$", f"{p.F:.0f}", "Depth cap $D^*(1)$ / $D^*(2)$ / $D^*(3)$",
         f"{th.depth_star(p,1)} / {th.depth_star(p,2)} / {th.depth_star(p,3)}"),
        ("Verification cost $c$", f"{p.c:.2f}", "Bond threshold $w^*=c/(p_Ap_0)$", f"{p.wstar:.2f}"),
        ("Harm $H$", f"{p.H:.0f}", "Attribution saturation $\\kappa_{\\rm sat}=1/N^*$", f"{p.kappa_sat:.3f}"),
        ("Audit cost $a$", f"{p.a:.1f}", "$\\kappa^*(12)$ (attribution at $N=12$)", f"{th.kappa_star(12,p):.4f}"),
        ("Value $v$", f"{p.v:.1f}", "$N_{\\rm att}(\\kappa=0.05)$", f"{th.n_att(th.with_params(p,kappa=0.05),0.05):.2f}"),
    ]
    lines = [r"\begin{tabular}{lrlr}", r"\toprule",
             r"Parameter & value & Derived quantity & value \\", r"\midrule"]
    for a, b, c, d in rows:
        lines.append(f"{a} & {b} & {c} & {d} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_params.tex"), "\n".join(lines) + "\n")

    # ---- tab_depth -------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrr}", r"\toprule",
             r"depth $D$ & agents $N$ & $x$ (Polyak mean, 95\% CI) & verify rate & "
             r"$x^*$ (closed form) & $D(1)$ \\", r"\midrule"]
    for cid, c in sorted(conds(res, "depth"), key=lambda kv: kv[1]["theory"]["N"]):
        s, t = c["summary"], c["theory"]
        lines.append(f"{c['tree'][0]} & {t['N']} & {_fmt_ci(s['x'])} & {s['verify_rate']:.2f} & "
                     f"{_xs_cell(t)} & {t['D1']:+.3f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_depth.tex"), "\n".join(lines) + "\n")

    # ---- tab_width -------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrr}", r"\toprule",
             r"width $M$ & agents $N=1+M$ & $x$ (Polyak mean, 95\% CI) & verify rate & "
             r"$x^*$ (closed form) & $D(1)$ \\", r"\midrule"]
    for cid, c in sorted(conds(res, "width"), key=lambda kv: kv[1]["tree"][1]):
        s, t = c["summary"], c["theory"]
        lines.append(f"{c['tree'][1]} & {t['N']} & {_fmt_ci(s['x'])} & {s['verify_rate']:.2f} & "
                     f"{_xs_cell(t)} & {t['D1']:+.3f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_width.tex"), "\n".join(lines) + "\n")

    # ---- tab_tree --------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrr}", r"\toprule",
             r"$D$ & $M$ & agents $N(D,M)$ & $x$ (Polyak mean) & verify rate & $D(1)$ \\",
             r"\midrule"]
    for cid, c in sorted(conds(res, "tree"), key=lambda kv: (kv[1]["theory"]["N"], kv[1]["tree"])):
        s, t = c["summary"], c["theory"]
        lines.append(f"{c['tree'][0]} & {c['tree'][1]} & {t['N']} & {s['x']['mean']:.3f} & "
                     f"{s['verify_rate']:.2f} & {t['D1']:+.3f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_tree.tex"), "\n".join(lines) + "\n")

    # ---- tab_tune (threshold sweeps) -------------------------------------
    lines = [r"\begin{tabular}{lrrrrr}", r"\toprule",
             r"sweep & value & $N$ & closed-form threshold & $x$ (Polyak mean) & verify rate \\",
             r"\midrule"]
    for grp, key, label in (("pA_N6", "p_A", "$p_A$ ($N=6$)"), ("pA_N10", "p_A", "$p_A$ ($N=10$)"),
                             ("F_N12", "F", "$F$ ($N=12$)"), ("c_N6", "c", "$c$ ($N=6$)")):
        for cid, c in sorted(conds(res, grp), key=lambda kv: J(kv[1], "hyper/params/" + key)):
            s, t = c["summary"], c["theory"]
            thr = {"pA_N6": f"{t['p_A_min']:.3f}", "pA_N10": f"{t['p_A_min']:.3f}",
                   "F_N12": f"{t['pool_min']:.2f}", "c_N6": f"{th.BASE.A/t['N']:.3f}"}[grp]
            val = c["hyper"]["params"][key]
            val_s = f"{val:.0f}" if grp == "F_N12" else f"{val:.2f}"
            lines.append(f"{label} & {val_s} & {t['N']} & {thr} & {s['x']['mean']:.3f} & "
                         f"{s['verify_rate']:.2f} \\\\")
        lines.append(r"\midrule")
    lines = lines[:-1]
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_tune.tex"), "\n".join(lines) + "\n")

    # ---- tab_tip ---------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrr}", r"\toprule",
             r"group & $N$ & $x^*$ & start $x_0$ & final $x$ & verify rate \\", r"\midrule"]
    for g in ("tip_N2", "tip_N4"):
        for cid, c in sorted(conds(res, g), key=lambda kv: kv[1]["hyper"]["env"]["x_start"]):
            s, t = c["summary"], c["theory"]
            lines.append(f"$N={t['N']}$ & {t['N']} & {t['x_star']:.3f} & "
                         f"{c['hyper']['env']['x_start']:.2f} & {s['x']['mean']:.3f} & "
                         f"{s['verify_rate']:.2f} \\\\")
        lines.append(r"\midrule")
    lines = lines[:-1]
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_tip.tex"), "\n".join(lines) + "\n")

    # ---- tab_hyst --------------------------------------------------------
    marks = cond(res, "hyst_loop")["block_marks"]
    n = len(marks) // 2
    up, down = marks[:n], marks[n:]
    lines = [r"\begin{tabular}{rrrrrrr}", r"\toprule",
             r"block & \multicolumn{2}{c}{declining phase} & \multicolumn{2}{c}{rising phase} & "
             r"\multicolumn{2}{c}{$N^*=p_Ap_0F/c$} \\",
             r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}",
             r" & $F$ & $x$ & $F$ & $x$ & declining & rising \\", r"\midrule"]
    for i in range(n):
        a, b = up[i], down[i]
        na = p.p_A * p.p0 * a["F"] / p.c
        nb = p.p_A * p.p0 * b["F"] / p.c
        lines.append(f"{i+1} & {a['F']:.0f} & {a['x_mean']:.3f} & {b['F']:.0f} & "
                     f"{b['x_mean']:.3f} & {na:.1f} & {nb:.1f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_hyst.tex"), "\n".join(lines) + "\n")

    # ---- tab_att ---------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrr}", r"\toprule",
             r"$\kappa$ & $x^*$ (closed form) & $D(1)$ & $x$ (Polyak mean) & verify rate & "
             r"regime \\", r"\midrule"]
    for cid, c in sorted(conds(res, "att_N12"), key=lambda kv: kv[1]["hyper"]["params"]["kappa"]):
        s, t = c["summary"], c["theory"]
        lines.append(f"{c['hyper']['params']['kappa']:.2f} & {_xs_cell(t)} & {t['D1']:+.3f} & "
                     f"{s['x']['mean']:.3f} & {s['verify_rate']:.2f} & {s['n_collapsed'] and ('collapse' if s['verify_rate']<0.5 else 'split') or 'verify'} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_att.tex"), "\n".join(lines) + "\n")

    # ---- tab_rules (Shapley, JS, escrow) ----------------------------------
    lines = [r"\begin{tabular}{llrrrr}", r"\toprule",
             r"rule & condition & $N$ & $x$ (Polyak mean) & verify rate & $x^*$ \\", r"\midrule"]
    for grp, lab in (("shapley", "SH ($\\kappa=1$)"), ("joint_several", "JS"),
                     ("escrow_N12", "ESC"), ("escrow_N20", "ESC")):
        for cid, c in sorted(conds(res, grp), key=lambda kv: (kv[1]["theory"]["N"],
                                                              kv[1]["hyper"]["params"].get("w", 0))):
            s, t = c["summary"], c["theory"]
            w = c["hyper"]["params"].get("w", 0)
            tree = f"$D={c['tree'][0]}$, $M={c['tree'][1]}$"
            cond_lab = f"{tree}, $w={w:.2f}$" if "escrow" in grp else tree
            lines.append(f"{lab} & {cond_lab} & {t['N']} & {s['x']['mean']:.3f} & "
                         f"{s['verify_rate']:.2f} & {_xs_cell(t)} \\\\")
        lines.append(r"\midrule")
    lines = lines[:-1]
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_rules.tex"), "\n".join(lines) + "\n")

    # ---- tab_rec ---------------------------------------------------------
    lines = [r"\begin{tabular}{lrrrr}", r"\toprule",
             r"condition & parameter & $x$ (Polyak mean) & $x_{\rm final}$ & verify rate \\",
             r"\midrule"]
    for cid, c in sorted(conds(res, "rec_att_N4"), key=lambda kv: kv[1]["hyper"]["params"]["kappa"]):
        s = c["summary"]
        lines.append(f"recover from $x_0=0.05$ & $\\kappa={c['hyper']['params']['kappa']:.1f}$ & "
                     f"{s['x']['mean']:.3f} & {s['x_final']['mean']:.3f} & "
                     f"{s['verify_rate']:.2f} \\\\")
    c = cond(res, "late_att_N4")
    lines.append(f"late switch at round 600 & $\\kappa=0.8$ & "
                 f"{c['summary']['x']['mean']:.3f} & {c['summary']['x_final']['mean']:.3f} & "
                 f"{c['summary']['verify_rate']:.2f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_rec.tex"), "\n".join(lines) + "\n")

    # ---- tab_val ---------------------------------------------------------
    lines = [r"\begin{tabular}{llrrrr}", r"\toprule",
             r"rule & condition & $x$ & drift (MC mean) & closed form & gap \\", r"\midrule"]
    for cid, c in sorted(conds(res, "drift")):
        s = c["summary"]
        h = c["hyper"]
        lines.append(f"{h['rule']} & $N={h['N']}$, $x={h['x_fixed']:.3f}$, "
                     f"$\\kappa={h['params']['kappa']:.2f}$, $w={h['params']['w']:.2f}$ & "
                     f"{h['x_fixed']:.3f} & {s['drift_mc']['mean']:.4f} & "
                     f"{s['drift_closed']:.4f} & {s['gap']:+.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_val.tex"), "\n".join(lines) + "\n")

    # ---- tab_welfare -----------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrrr}", r"\toprule",
             r"$N$ & $p_A^{\min}$ & pool min $F_{\min}$ & agency cost $AC$ & harm thr. $H_{\min}$ & "
             r"$W_{\rm verify}$ & $W_{\rm collapse}$ \\", r"\midrule"]
    for N in (4, 6, 8, 10, 12, 16):
        pa = th.p_A_min(N, "eq", p)
        lines.append(f"{N} & {pa:.3f} & {th.pool_min(N,'eq',p):.1f} & "
                     f"{(th.agency_cost_eq(N,p) if pa <= 1 else float('nan')):.2f} & "
                     f"{th.harm_threshold(N,'eq',p):.2f} & {th.welfare_verify(N,'eq',p):.2f} & "
                     f"{th.welfare_collapse(N,p):.2f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_welfare.tex"), "\n".join(lines) + "\n")

    # ---- tab_parallel ----------------------------------------------------
    pp = cond(res, "par_protocols")["protocols"]
    lines = [r"\begin{tabular}{lrrrrr}", r"\toprule",
             r"protocol & instrument & monitoring cost & safety & harm & total cost \\",
             r"\midrule"]
    instr = {"T": f"$\\tau={pp['T']['tau']:.3f}$", "L": f"$\\tau={pp['L']['tau']:.4f}$ + logs",
             "R": f"$b={pp['R']['b']}$", "D": f"$p_{{\\rm flag}}={pp['D']['p_flag']:.4f}$"}
    names = {"T": "terminal audit", "L": "log attribution", "R": "random spot audit",
             "D": "committed signal contract"}
    for k in ("T", "L", "R", "D"):
        o = pp[k]
        lines.append(f"{names[k]} & {instr[k]} & {o['cost_mon']:.4f} & {o['safety']:.3f} & "
                     f"{o['harm']:.4f} & {o['cost']:.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_parallel.tex"), "\n".join(lines) + "\n")

    # ---- tab_parF --------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrrr}", r"\toprule",
             r"$F$ & T cost & L cost & R cost & D cost & D $p_{\rm flag}$ & D mixed-equilibrium safety \\",
             r"\midrule"]
    for row in cond(res, "par_F_sweep")["sweep"]:
        tcell = f"{row['T']['cost_mon']:.3f}" + ("" if row["T"].get("feasible") else r"$^{\dagger}$")
        lines.append(f"{row['F']:.0f} & {tcell} & {row['L']['cost_mon']:.3f} & "
                     f"{row['R']['cost_mon']:.3f} & {row['D']['cost_mon']:.4f} & "
                     f"{row['D']['p_flag']:.4f} & {row['dp_mixed']['safety']:.3f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_parF.tex"), "\n".join(lines) + "\n")

    # ---- tab_frontier (instrument sweeps of the parallel env) ------------
    lines = [r"\begin{tabular}{lrrrr}", r"\toprule",
             r"protocol & instrument value & $x$ & safety & monitoring cost \\", r"\midrule"]
    for row in cond(res, "par_tau_sweep")["sweep"]:
        lines.append(f"T & $\\tau={row['value']:.4f}$ & {row['T']['x']:.2f} & "
                     f"{row['T']['safety']:.3f} & {row['T']['cost_mon']:.3f} \\\\")
    for row in cond(res, "par_tau_sweep")["sweep"]:
        lines.append(f"L & $\\tau={row['value']:.4f}$ & {row['L']['x']:.2f} & "
                     f"{row['L']['safety']:.3f} & {row['L']['cost_mon']:.3f} \\\\")
    for row in cond(res, "par_p_sweep")["sweep"]:
        lines.append(f"D & $p_{{\\rm flag}}={row['value']:.4f}$ & {row['x']:.2f} & "
                     f"{row['safety']:.3f} & {row['cost_mon']:.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_frontier.tex"), "\n".join(lines) + "\n")

    # ---- tab_verif -------------------------------------------------------
    V = load_verif()["checks"]
    lines = [r"\begin{tabular}{lr}", r"\toprule",
             r"independent check group & verdict \\", r"\midrule"]
    for k, v in V.items():
        lines.append(f"{k.replace('_', ' ')} & {'pass' if v.get('pass') else 'FAIL'} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_verif.tex"), "\n".join(lines) + "\n")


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
