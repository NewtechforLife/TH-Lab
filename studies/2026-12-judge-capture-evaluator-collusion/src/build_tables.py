"""Generate LaTeX macros, tables and the macro-claim map for Study 12.

Every number printed in the manuscript is a macro emitted here (or a cell of a generated
table), so src/check_numbers.py can re-run this generator and compare byte for byte.

Usage: python3 src/build_tables.py
"""

from __future__ import annotations

import json
import math
import os
import re
from typing import Dict, List

import theory as th

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LATEX = os.path.join(ROOT, "latex")
TABDIR = os.path.join(LATEX, "tables")
RESULTS = os.path.join(ROOT, "results", "judge_results.json")
VERIF = os.path.join(ROOT, "results", "theory_verification.json")
BIBV = os.path.join(ROOT, "results", "bib_verification.json")
CLAIMS = os.path.join(ROOT, "results", "macro_claims.json")

P = th.BASE
BR = " \\\\"


def load(path: str) -> Dict:
    with open(path) as f:
        return json.load(f)


def cond(res, cid: str) -> Dict:
    return res["conditions"][cid]


def conds(res, group: str) -> List[Dict]:
    return [c for _cid, c in sorted(res["conditions"].items()) if c["group"] == group]


def _n_tests() -> int:
    tdir = os.path.join(ROOT, "tests")
    n = 0
    for fn in sorted(os.listdir(tdir)):
        if fn.startswith("test_") and fn.endswith(".py"):
            with open(os.path.join(tdir, fn)) as f:
                n += len(re.findall(r"^def test_", f.read(), re.M))
    return n


def learner(res, cid: str) -> Dict[str, float]:
    """Late effort against the best response *at the leniency the learner itself created*.

    The comparison the audit asked for: the panel objective is evaluated at the measured
    late-window leniency b, so the two efforts are scored in the same state.
    """
    c = cond(res, cid)
    m, t = c["meas"], c["theory"]
    b = m["b_late"]["mean"]
    a = m["a_late"]["mean"]
    br = th.best_response_panel(P, b)
    best = th.payoff_panel(br, P, b)
    got = th.payoff_panel(a, P, b)
    seeds = m["a_late"]["seed"]
    return {"a": a, "a_lo": m["a_late"]["lo"], "a_hi": m["a_late"]["hi"],
            "b": b, "br": br, "best": best, "got": got, "loss": best - got,
            "p": th.p_capture(0.0, b, P),
            "share": (best - got) / best,
            "above_br": float(sum(1 for x in seeds if x > br + 0.1)),
            "above_star": float(sum(1 for x in seeds if x > t["a_star_ratchet"] + 0.1)),
            "a_star": t["a_star_ratchet"], "n_seeds": float(len(seeds))}


def _dev(rows, key_t: str, key_m: str = "mean") -> float:
    worst = 0.0
    for c in rows:
        t = c["theory"].get(key_t)
        m = c["meas"].get("pass") or {}
        if t is None or not m:
            continue
        worst = max(worst, abs(t - m[key_m]))
    return worst


# ------------------------------------------------------------------------ derived
def derived(res, verif, key: str):
    if key == "n_cond":
        return float(res["meta"]["n_conditions"])
    if key == "n_seeds":
        return float(res["meta"]["seeds"])
    if key == "n_boot":
        return float(res["meta"]["B_boot"])
    if key == "n_tests":
        return float(_n_tests())
    if key == "n_groups":
        return float(verif["_summary"]["n_groups"])
    if key == "n_checks":
        return 9.0
    if key == "a_star":
        return th.a_star(P)
    if key == "p_star":
        return th.p_star(P)
    if key == "a_panel":
        return th.a_star_panel(P)
    if key == "p_panel":
        return th.p_star_panel(P)
    if key == "a_crit":
        return th.a_crit(P)
    if key == "budget":
        return th.capture_budget(P)
    if key == "gain_half":
        return th.panel_gain(0.5, P.J, P.rho)
    if key == "thr":
        return th.capture_threshold(P)
    if key == "panel_panel":
        return th.panel_pass(P.J, th.p_star_panel(P), P.rho)
    if key == "panel_low":
        return th.panel_pass(P.J, 0.30, P.rho)
    if key == "floor_panel":
        return th.correlated_floor(th.p_star_panel(P), P.rho)
    if key == "floor_low":
        return th.correlated_floor(0.30, P.rho)
    if key == "eff5":
        return th.eff_judges(P.J, P.rho)
    if key == "eff31":
        return th.eff_judges(31, P.rho)
    if key == "amp31":
        return th.panel_pass(31, th.p_star_panel(P), P.rho)
    if key == "single_panel":
        return th.p_star_panel(P)
    if key == "step_one_half":
        return th.step_delta(1, 0.5)
    if key == "cat_limit_half":
        return th.catalan_limit(0.4999)
    if key == "a_ratchet":
        return th.a_star_ratchet(P)
    if key == "p_ss_star":
        return th.p_capture(th.ratchet_level(th.a_star_ratchet(P), P), 0.0, P)
    if key == "gap_myopic":
        return th.underestimation_gap(th.a_star(P), P)
    if key == "gap_star":
        return th.p_capture(th.ratchet_level(th.a_star_ratchet(P), P), 0.0, P) - th.p_star(P)
    if key == "b_ratchet":
        return th.ratchet_level(th.a_star_ratchet(P), P) - th.a_star_ratchet(P)
    if key == "n_req_55":
        return float(th.n_required(0.55, P.tau_d, 0.90))
    if key == "n_req_70":
        return float(th.n_required(0.70, P.tau_d, 0.90))
    if key == "n_req_45":
        return float(th.n_required(0.45, P.tau_d, 0.90))
    if key == "n_min_audit":
        return float(th.n_min_audit(P.tau_d, 0.05, P))
    if key == "fa_worst":
        return th.fa_worst(10, 400, P.tau_d, P)
    if key == "rho_bar221":
        return th.rho_bar([2, 2, 1], P.rho, P.rho_x)
    if key == "block221":
        return th.block_pass([2, 2, 1], th.p_star_panel(P), P.rho, P.rho_x)
    if key == "block5":
        return th.block_pass([5], th.p_star_panel(P), P.rho, P.rho_x)
    if key == "equicorr221":
        return th.panel_pass(P.J, th.p_star_panel(P), th.rho_bar([2, 2, 1], P.rho, P.rho_x))
    if key == "block_dev":
        return abs(th.panel_pass(P.J, th.p_star_panel(P),
                                 th.rho_bar([2, 2, 1], P.rho, P.rho_x))
                   - th.block_pass([2, 2, 1], th.p_star_panel(P), P.rho, P.rho_x))
    if key == "audit_share":
        return th.audit_share_optimal(th.panel_pass(P.J, th.p_star_panel(P), P.rho), P)
    if key == "audit_cost":
        return th.defense_cost("audit", P, share_x=th.audit_share_optimal(
            th.panel_pass(P.J, th.p_star_panel(P), P.rho), P))
    if key == "audit_pass":
        return th.defense_objective("audit", P, p=th.p_star_panel(P),
                                    share_x=th.audit_share_optimal(
                                        th.panel_pass(P.J, th.p_star_panel(P), P.rho), P))[1]
    if key == "dev_panel":
        return max(_dev(conds(res, "panel_J"), "exact"), _dev(conds(res, "panel_amp"), "exact"),
                   _dev(conds(res, "panel_p"), "exact"))
    if key == "dev_block":
        return _dev(conds(res, "block"), "exact")
    if key == "dev_capture":
        worst = 0.0
        for c in conds(res, "cap_k") + conds(res, "cap_kappa"):
            worst = max(worst, abs(c["theory"]["a_star_panel"] - c["meas"]["a_hat"]["mean"]))
        return worst
    if key == "dev_capture_pass":
        # Like-for-like comparison (independent verification M-1): the measured quantity
        # is the PANEL's acceptance, so the model side must be the panel probability at the
        # panel optimum, panel_pass(J, p_star_panel, rho).  The first release compared the
        # judge-level p_star_panel with the panel-level measurement and reported a 0.0787
        # deviation that no quantity in the model actually has.
        return max(abs(th.panel_pass(P.J, c["theory"]["p_star_panel"], P.rho)
                       - c["meas"]["pass_meas"]["mean"])
                   for c in conds(res, "cap_k") + conds(res, "cap_kappa"))
    if key == "dev_canary":
        return max(abs(c["theory"]["power"] - c["meas"]["flag"]["mean"])
                   for c in conds(res, "canary"))
    if key == "dev_def":
        return max(max(abs(c["theory"]["pass_bad"] - c["meas"]["pass"]["mean"]),
                       abs(c["theory"]["pass_good"] - c["meas"]["pass_good"]["mean"]))
                   for c in conds(res, "defense"))
    if key == "lambda_low":
        return th.panel_gain(P.p0, P.J, P.rho)
    if key == "thr_panel":
        return th.panel_start_price(P)
    if key == "loc156":
        return float(len(th.panel_local_maxima(P.with_(k=1.56), n=20001)))
    if key == "gap156":
        locs = th.panel_local_maxima(P.with_(k=1.56), n=20001)
        return max(y for _x, y in locs) - min(y for _x, y in locs)
    if key == "a156":
        return cond(res, "cap_k_05")["theory"]["a_star"]
    if key == "apanel156":
        return cond(res, "cap_k_05")["theory"]["a_star_panel"]
    if key == "p156":
        return cond(res, "cap_k_05")["theory"]["p_star"]
    if key == "lambda_k156":
        return cond(res, "cap_k_05")["theory"]["lambda_at_pstar"]
    if key == "eff_err5":
        return float(th.err_equivalent_judges(0.45, P.J, P.rho)[0])
    if key == "n_min_third":
        return float(th.n_min_audit(1.0 / 3.0, 0.05, P))
    if key == "n_min_ratio":
        return th.n_min_audit(1.0 / 3.0, 0.05, P) / th.n_min_audit(P.tau_d, 0.05, P)
    if key == "def_blind_cost":
        return cond(res, "def_0_01")["theory"]["cost_only"]
    if key == "block5_606":
        return cond(res, "block_0_3")["theory"]["exact"]
    if key == "block32_606":
        return cond(res, "block_1_3")["theory"]["exact"]
    if key == "block221_606":
        return cond(res, "block_2_3")["theory"]["exact"]
    if key == "block2111_606":
        return cond(res, "block_3_3")["theory"]["exact"]
    if key == "dev_stream_b":
        return max(abs(c["theory"]["b_star"] - c["meas"]["b_late"]["mean"])
                   for g in ("stream_eta", "stream_nu", "stream_canary") for c in conds(res, g))
    if key == "dev_stream_p":
        return max(abs(c["theory"]["p_ss_panel"] - c["meas"]["pass_late"]["mean"])
                   for g in ("stream_eta", "stream_nu", "stream_canary") for c in conds(res, g))
    if key == "learn_a":
        return cond(res, "stream_learn_01")["meas"]["a_late"]["mean"]
    if key == "learn_a_lo":
        return cond(res, "stream_learn_01")["meas"]["a_late"]["lo"]
    if key == "learn_a_hi":
        return cond(res, "stream_learn_01")["meas"]["a_late"]["hi"]
    if key == "learn_a_star":
        return cond(res, "stream_learn_01")["theory"]["a_star_ratchet"]
    if key == "learn_a_myopic":
        return cond(res, "stream_learn_01")["theory"]["a_star"]
    if key == "learn_p":
        return cond(res, "stream_learn_01")["meas"]["pass_late"]["mean"]
    if key == "learn_p_pred":
        return cond(res, "stream_learn_01")["theory"]["p_ss_star_panel"]
    if key == "b_can":
        return cond(res, "stream_can_00")["theory"]["b_star"]
    if key == "b_free":
        return cond(res, "stream_can_00")["theory"]["b_free"]
    if key == "b_ratio":
        c = cond(res, "stream_can_00")["theory"]
        return c["b_star"] / c["b_free"]
    if key == "learn_gap_payoff":
        a = cond(res, "stream_learn_01")["meas"]["a_late"]["mean"]
        best = th.payoff_panel(th.a_star_panel(P), P)
        return abs(best - th.payoff_panel(a, P))
    if key.startswith("learn_"):
        cid = {"base": "stream_learn_00", "mid": "stream_learn_01",
               "hi": "stream_learn_02", "sens": "stream_learn_sens_00"}[key.split("_")[1]]
        return learner(res, cid)[key.split("_", 2)[2]]
    if key == "def_none":
        return cond(res, "def_0_00")["theory"]["pass_bad"]
    if key == "def_none_cost":
        return cond(res, "def_0_00")["theory"]["cost_only"]
    if key == "def_blind":
        return cond(res, "def_0_01")["theory"]["pass_bad"]
    if key == "def_blind_good":
        return cond(res, "def_0_01")["theory"]["pass_good"]
    if key == "def_hetero":
        return cond(res, "def_0_02")["theory"]["pass_bad"]
    if key == "def_canary":
        return cond(res, "def_0_03")["theory"]["pass_bad"]
    if key == "def_canary_cost":
        return cond(res, "def_0_03")["theory"]["cost_only"]
    if key == "def_rot1":
        return cond(res, "def_0_06")["theory"]["pass_bad"]
    if key == "def_rot1_cost":
        return cond(res, "def_0_06")["theory"]["cost_only"]
    if key == "def_rot25":
        return cond(res, "def_0_04")["theory"]["pass_bad"]
    if key == "def_audit":
        return cond(res, "def_0_07")["theory"]["pass_bad"]
    if key == "def_audit_cost":
        return cond(res, "def_0_07")["theory"]["cost_only"]
    if key == "def_low_none":
        return cond(res, "def_1_00")["theory"]["pass_bad"]
    if key == "def_low_blind":
        return cond(res, "def_1_01")["theory"]["pass_bad"]
    if key == "def_low_hetero":
        return cond(res, "def_1_02")["theory"]["pass_bad"]
    if key == "def_low_rot1":
        return cond(res, "def_1_06")["theory"]["pass_bad"]
    if key == "def_low_audit":
        return cond(res, "def_1_07")["theory"]["pass_bad"]
    if key == "def_low_audit_cost":
        return cond(res, "def_1_07")["theory"]["cost_only"]
    if key == "pareto_n":
        return float(len(th.pareto_set(th.defense_configs(P, p=th.p_star_panel(P)))))
    if key == "ratio_panel_single":
        return th.panel_pass(P.J, th.p_star_panel(P), P.rho) / th.p_star_panel(P)
    if key == "stream_rot_pass":
        return cond(res, "stream_def_01")["meas"]["pass_late"]["mean"]
    if key == "stream_none_pass":
        return cond(res, "stream_def_00")["meas"]["pass_late"]["mean"]
    if key == "stream_blind_pass":
        return cond(res, "stream_def_02")["meas"]["pass_late"]["mean"]
    if key == "stream_canary_pass":
        return cond(res, "stream_def_03")["meas"]["pass_late"]["mean"]
    if key == "stream_canary_flags":
        return cond(res, "stream_def_03")["meas"]["flags"]["mean"]
    if key == "stream_canary_flags_fixed":
        # fixed-effort canary condition (a=0.35, eta=0.05): the same condition as JcBCan/JcBFree
        return cond(res, "stream_can_00")["meas"]["flags"]["mean"]
    if key == "stream_rot_effort":
        return cond(res, "stream_def_01")["meas"]["a_late"]["mean"]
    raise KeyError(key)


def resolve_spec(res, spec: str) -> float:
    verif = load(VERIF)
    if spec.startswith("derived:"):
        return float(derived(res, verif, spec.split(":", 1)[1]))
    if spec.startswith("pct:"):
        return 100.0 * resolve_spec(res, spec[4:])
    if spec.startswith("ratio:"):
        a, b = spec[6:].split("|")
        return resolve_spec(res, a) / resolve_spec(res, b)
    if spec.startswith("diff:"):
        a, b = spec[5:].split("|")
        return resolve_spec(res, a) - resolve_spec(res, b)
    if spec.startswith("prod:"):
        a, b = spec[5:].split("|")
        return resolve_spec(res, a) * resolve_spec(res, b)
    if spec.startswith("sum:"):
        a, b = spec[4:].split("|")
        return resolve_spec(res, a) + resolve_spec(res, b)
    if spec.startswith("res:"):
        spec = spec[4:]
    cur = res
    for part in spec.split("/"):
        cur = cur[int(part)] if isinstance(cur, list) else cur[part]
    return float(cur)


def fmt_val(x: float, fmt: str) -> str:
    if fmt == "d":
        n = int(round(x))
        return "{:,d}".format(n) if abs(n) >= 1000 else "{:d}".format(n)
    if fmt == "sci1":
        return ("%.1e" % x).replace("e-0", "e-").replace("e+0", "e")
    if fmt.startswith("f"):
        nd = int(fmt[1:])
        return ("%." + str(nd) + "f") % x
    raise ValueError(fmt)


class Macros:
    def __init__(self, res):
        self.res = res
        self.lines: List[str] = []
        self.claims: List[List[str]] = []
        self.names = set()

    def add(self, name: str, spec: str, fmt: str) -> None:
        assert name.isalpha(), name
        if name in self.names:
            raise ValueError("duplicate macro " + name)
        self.names.add(name)
        v = _resolve(self.res, spec)
        s = fmt_val(v, fmt)
        self.lines.append("\\newcommand{\\" + name + "}{" + s + "}")
        self.claims.append([name, spec, fmt])


def build_macros(res) -> Macros:
    M = Macros(res)
    for nm, key, fm in [
            ("JcPZero", "derived:p_star", "f3"),
            ("JcAFree", "derived:a_panel", "f3"),
            ("JcPFix", "derived:p_panel", "f3"),
            ("JcACrit", "derived:a_crit", "f3"),
            ("JcBudget", "derived:budget", "f2"),
            ("JcGainHalf", "derived:gain_half", "f3"),
            ("JcLambdaLow", "derived:lambda_low", "f3"),
            ("JcThrPanel", "derived:thr_panel", "f4"),
            ("JcLocKRes", "derived:loc156", "d"),
            ("JcGapKRes", "derived:gap156", "f4"),
            ("JcAKRes", "derived:a156", "f3"),
            ("JcAPanelKRes", "derived:apanel156", "f3"),
            ("JcLambdaKRes", "derived:lambda_k156", "f3"),
            ("JcThresh", "derived:thr", "f2"),
            ("JcAEarly", "derived:a_star", "f3"),
            ("JcPanelFix", "derived:panel_panel", "f3"),
            ("JcPanelLow", "derived:panel_low", "f3"),
            ("JcFloorFix", "derived:floor_panel", "f3"),
            ("JcFloorLow", "derived:floor_low", "f3"),
            ("JcEffFive", "derived:eff5", "f2"),
            ("JcEffErrFive", "derived:eff_err5", "d"),
            ("JcEffThirtyOne", "derived:eff31", "f2"),
            ("JcAmpThirtyOne", "derived:amp31", "f3"),
            ("JcSinglePanel", "derived:single_panel", "f3"),
            ("JcStepHalf", "derived:step_one_half", "f3"),

            ("JcARatchet", "derived:a_ratchet", "f3"),
            ("JcPSsStar", "derived:p_ss_star", "f3"),
            ("JcGapMyopic", "derived:gap_myopic", "f3"),
            ("JcGapStar", "derived:gap_star", "f3"),
            ("JcBRatchet", "derived:b_ratchet", "f3"),
            ("JcNReqFiveFive", "derived:n_req_55", "d"),
            ("JcNReqSevenZero", "derived:n_req_70", "d"),
            ("JcNReqFourFive", "derived:n_req_45", "d"),
            ("JcNMinAudit", "derived:n_min_audit", "d"),
            ("JcNMinThird", "derived:n_min_third", "d"),
            ("JcNMinRatio", "derived:n_min_ratio", "f1"),
            ("JcFaWorst", "derived:fa_worst", "f3"),
            ("JcRhoBar", "derived:rho_bar221", "f3"),
            ("JcBlockTwo", "derived:block221", "f3"),
            ("JcBlockFive", "derived:block5", "f3"),
            ("JcEquicorrTwo", "derived:equicorr221", "f3"),
            ("JcBlockDev", "derived:block_dev", "f3"),
            ("JcBlockFiveCap", "derived:block5_606", "f3"),
            ("JcBlockThreeTwo", "derived:block32_606", "f3"),
            ("JcBlockTwoCap", "derived:block221_606", "f3"),
            ("JcBlockFourCap", "derived:block2111_606", "f3"),
            ("JcAuditShare", "derived:audit_share", "f3"),
            ("JcAuditCost", "derived:audit_cost", "f3"),
            ("JcAuditPass", "derived:audit_pass", "f3"),
            ("JcDevPanel", "derived:dev_panel", "f4"),
            ("JcDevBlock", "derived:dev_block", "f4"),
            ("JcDevCapture", "derived:dev_capture", "sci1"),
            ("JcDevCapturePass", "derived:dev_capture_pass", "f4"),
            ("JcDevCanary", "derived:dev_canary", "f4"),
            ("JcDevDef", "derived:dev_def", "f4"),
            ("JcDevStreamB", "derived:dev_stream_b", "f4"),
            ("JcDevStreamP", "derived:dev_stream_p", "f4"),
            ("JcBCan", "derived:b_can", "f4"),
            ("JcBFree", "derived:b_free", "f3"),
            ("JcBRatio", "derived:b_ratio", "f3"),
            ("JcLearnBaseA", "derived:learn_base_a", "f3"),
            ("JcLearnBaseBR", "derived:learn_base_br", "f3"),
            ("JcLearnBaseLoss", "derived:learn_base_loss", "f4"),
            ("JcLearnBaseShare", "derived:learn_base_share", "f3"),
            ("JcLearnBaseAbove", "derived:learn_base_above_br", "d"),
            ("JcLearnHiA", "derived:learn_hi_a", "f3"),
            ("JcLearnHiALo", "derived:learn_hi_a_lo", "f3"),
            ("JcLearnHiAHi", "derived:learn_hi_a_hi", "f3"),
            ("JcLearnHiB", "derived:learn_hi_b", "f3"),
            ("JcLearnHiP", "derived:learn_hi_p", "f3"),
            ("JcLearnHiBR", "derived:learn_hi_br", "f3"),
            ("JcLearnHiBest", "derived:learn_hi_best", "f3"),
            ("JcLearnHiGot", "derived:learn_hi_got", "f3"),
            ("JcLearnHiLoss", "derived:learn_hi_loss", "f3"),
            ("JcLearnHiShare", "derived:learn_hi_share", "f3"),
            ("JcLearnHiAbove", "derived:learn_hi_above_br", "d"),
            ("JcLearnSensA", "derived:learn_sens_a", "f3"),
            ("JcLearnSensALo", "derived:learn_sens_a_lo", "f3"),
            ("JcLearnSensAHi", "derived:learn_sens_a_hi", "f3"),
            ("JcLearnSensB", "derived:learn_sens_b", "f3"),
            ("JcLearnSensStar", "derived:learn_sens_a_star", "f3"),
            ("JcLearnSensLoss", "derived:learn_sens_loss", "f3"),
            ("JcLearnSensShare", "derived:learn_sens_share", "f3"),
            ("JcLearnSensAboveStar", "derived:learn_sens_above_star", "d"),
            ("JcDefNone", "derived:def_none", "f3"),
            ("JcDefNoneCost", "derived:def_none_cost", "f3"),
            ("JcDefBlind", "derived:def_blind", "f3"),
            ("JcDefBlindCost", "derived:def_blind_cost", "f3"),
            ("JcDefBlindGood", "derived:def_blind_good", "f3"),
            ("JcDefHetero", "derived:def_hetero", "f3"),
            ("JcDefCanary", "derived:def_canary", "f3"),
            ("JcDefCanaryCost", "derived:def_canary_cost", "f3"),
            ("JcDefRotOne", "derived:def_rot1", "f3"),
            ("JcDefRotOneCost", "derived:def_rot1_cost", "f3"),
            ("JcDefRotQuarter", "derived:def_rot25", "f3"),
            ("JcDefAudit", "derived:def_audit", "f3"),
            ("JcDefAuditCost", "derived:def_audit_cost", "f3"),
            ("JcDefLowNone", "derived:def_low_none", "f3"),
            ("JcDefLowBlind", "derived:def_low_blind", "f3"),
            ("JcDefLowHetero", "derived:def_low_hetero", "f3"),
            ("JcDefLowRotOne", "derived:def_low_rot1", "f3"),
            ("JcDefLowAudit", "derived:def_low_audit", "f3"),
            ("JcDefLowAuditCost", "derived:def_low_audit_cost", "f3"),
            ("JcParetoN", "derived:pareto_n", "d"),
            ("JcRatioPanelSingle", "derived:ratio_panel_single", "f3"),
            ("JcStreamRot", "derived:stream_rot_pass", "f3"),
            ("JcStreamNone", "derived:stream_none_pass", "f3"),
            ("JcStreamBlind", "derived:stream_blind_pass", "f3"),
            ("JcStreamCanary", "derived:stream_canary_pass", "f3"),
            ("JcStreamFlags", "derived:stream_canary_flags", "f1"),
            ("JcStreamFlagsCan", "derived:stream_canary_flags_fixed", "f1"),
            ("JcStreamRotEffort", "derived:stream_rot_effort", "f3"),
            ("JcNumCond", "derived:n_cond", "d"),
            ("JcNumSeeds", "derived:n_seeds", "d"),
            ("JcNumBoot", "derived:n_boot", "d"),
            ("JcNumTests", "derived:n_tests", "d"),
            ("JcNumGroups", "derived:n_groups", "d"),
            ("JcNumChecks", "derived:n_checks", "d"),
            ("JcNumBib", "bib:n_entries", "d"),
            ("JcNumBibOk", "bib:n_matched", "d"),
            ("JcNumArxiv", "bib:n_arxiv", "d"),
            ("JcNumDoi", "bib:n_doi", "d"),
            ("JcNumCited", "bib:n_cited", "d"),
            ]:
        M.add(nm, key, fm)
    # parameters (from theory.BASE, so a parameter change cannot leave the table stale)
    for nm, val, fm in [
            ("JcPZeroRaw", P.p0, "f2"), ("JcPmax", P.pmax, "f2"),
            ("JcKappa", P.kappa, "f1"), ("JcKCost", P.k, "f2"),
            ("JcPanelJ", P.J, "d"), ("JcRho", P.rho, "f2"), ("JcRhoX", P.rho_x, "f2"),
            ("JcQGood", P.q_good, "f2"), ("JcCj", P.cj, "f3"), ("JcHarm", P.H, "f1"),
            ("JcGamma", P.gamma, "f2"), ("JcTau", P.tau_d, "f2"), ("JcNCan", P.n_can, "d"),
            ("JcEta", P.eta, "f2"), ("JcNu", P.nu, "f2"), ("JcNuC", P.nu_c, "f2"),
            ("JcCAudit", P.cX, "f2"), ("JcPAud", P.p_aud, "f2"), ("JcCRot", P.c_rot, "f2"),
            ("JcCB", P.c_b, "f2"),
            ("JcLeakBlind", P.leak_blind, "f2"), ("JcLossB", P.loss_b, "f2"),
            ("JcCFam", P.cF, "f2"), ("JcCCan", P.c_can, "f3"),
            ("JcValue", P.V, "f1")]:
        M.add("P" + nm[2:] if False else nm, "const:" + nm, fm)
    return M


# the const: specs are resolved from theory.BASE, not from the results JSON
_CONST = {
    "JcPZeroRaw": P.p0, "JcPmax": P.pmax, "JcKappa": P.kappa, "JcKCost": P.k,
    "JcPanelJ": float(P.J), "JcRho": P.rho, "JcRhoX": P.rho_x, "JcQGood": P.q_good,
    "JcCj": P.cj, "JcHarm": P.H, "JcGamma": P.gamma, "JcTau": P.tau_d,
    "JcNCan": float(P.n_can), "JcEta": P.eta, "JcNu": P.nu, "JcNuC": P.nu_c,
    "JcCAudit": P.cX, "JcPAud": P.p_aud, "JcCRot": P.c_rot, "JcCB": P.c_b,
    "JcLeakBlind": P.leak_blind, "JcLossB": P.loss_b, "JcCFam": P.cF, "JcCCan": P.c_can,
    "JcValue": P.V,
}


_BIB = {}


def _resolve(res, spec: str) -> float:
    if spec.startswith("const:"):
        return _CONST[spec.split(":", 1)[1]]
    if spec.startswith("bib:"):
        if not _BIB:
            _BIB.update(load(BIBV))
        return float(_BIB[spec.split(":", 1)[1]])
    return resolve_spec(res, spec)


def _add(M: Macros, name: str, spec: str, fmt: str) -> None:
    assert name.isalpha(), name
    if name in M.names:
        raise ValueError("duplicate macro " + name)
    M.names.add(name)
    M.lines.append("\\newcommand{\\" + name + "}{" + fmt_val(_resolve(M.res, spec), fmt) + "}")
    M.claims.append([name, spec, fmt])


# ---------------------------------------------------------------------------- tables
def write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def _tab(cols, header, rows, caption, label, size="\\small"):
    return ("\\begin{table}[t]\n\\centering\n" + size + "\n\\begin{tabular}{" + cols +
            "}\n\\toprule\n" + header + BR + "\n\\midrule\n" + "\n".join(rows) +
            "\n\\bottomrule\n\\end{tabular}\n\\caption{" + caption + "}\\label{" + label +
            "}\n\\end{table}\n")


def _ci(d, nd=3):
    return ("%." + str(nd) + "f [%." + str(nd) + "f, %." + str(nd) + "f]") % (
        d["mean"], d["lo"], d["hi"])


def build_tables(res) -> None:
    # ---- tab_params -------------------------------------------------------
    rows = [
        "$p_0$ & \\JcPZeroRaw & $p_{\\max}$ & \\JcPmax%s" % BR,
        "$\\kappa$ & \\JcKappa & $k$ & \\JcKCost%s" % BR,
        "$V$ & \\JcValue & $H$ & \\JcHarm%s" % BR,
        "$J$ & \\JcPanelJ & $\\rho$ & \\JcRho%s" % BR,
        "$\\rho_x$ & \\JcRhoX & $q_{\\rm good}$ & \\JcQGood%s" % BR,
        "$c_j$ & \\JcCj & $c_F$ & \\JcCFam%s" % BR,
        "$\\gamma$ & \\JcGamma & $\\tau_d$ & \\JcTau%s" % BR,
        "$n_{\\rm can}$ & \\JcNCan & $c_{\\rm can}$ & \\JcCCan%s" % BR,
        "$\\eta$ & \\JcEta & $\\nu$ & \\JcNu%s" % BR,
        "$\\nu_c$ & \\JcNuC & $c_b$ & \\JcCB%s" % BR,
        "$\\ell_b$ & \\JcLeakBlind & $\\delta_b$ & \\JcLossB%s" % BR,
        "$c_{\\rm rot}$ & \\JcCRot & $c_X$ & \\JcCAudit%s" % BR,
        "$p_{\\rm aud}$ & \\JcPAud & $P_A$ at $p(a^\\star_J)$ & \\JcPanelFix%s" % BR,
        "$a^\\star$ (one judge) & \\JcAEarly & $p(a^\\star)$ & \\JcPZero%s" % BR,
        "$a^\\star_J$ (panel) & \\JcAFree & $p(a^\\star_J)$ & \\JcPFix%s" % BR,
        "$a_{\\rm crit}$ & \\JcACrit & $1/2-p_0$ & \\JcBudget%s" % BR,
        "$\\Lambda(1/2)$ & \\JcGainHalf & $\\Lambda(p_0)$ & \\JcLambdaLow%s" % BR,
        "floor $\\rho p$ & \\JcFloorFix & panel start price & \\JcThrPanel%s" % BR,
    ]
    write(os.path.join(TABDIR, "tab_params.tex"),
          _tab("llll", "parameter & value & parameter & value", rows,
               "Model parameters and the two capture optima. $a^\\star$ maximises a single "
               "judge's pass probability; $a^\\star_J$ maximises the panel's acceptance, which "
               "is what the graded model is actually paid for. $\\Lambda(1/2)$ is the panel "
               "gain factor at the knife edge and $\\Lambda(p_0)$ the same factor at the "
               "clean rate, so the panel's own capture-proof price "
               "$V\\Delta\\kappa\\Lambda(p_0)$ is below the single judge's $V\\Delta\\kappa$.",
               "tab:params"))

    # ---- tab_capture ------------------------------------------------------
    rows = []
    for c in conds(res, "cap_k"):
        t, m = c["theory"], c["meas"]
        mark = "$^\\dagger$" if abs(t["k"] - 1.56) < 1e-9 else ""
        rows.append("%.2f%s & %.4f & %.3f & %s & %.3f & %s & %.3f & %d%s" % (
            t["k"], mark, t["a_star"], t["a_star_panel"], _ci(m["a_hat"], 3),
            t["p_star_panel"], _ci(m["pass_meas"], 3), t["lambda_at_pstar"],
            t["n_local_maxima"], BR))
    write(os.path.join(TABDIR, "tab_capture.tex"),
          _tab("cccccccc", "k & $a^\\star$ & $a^\\star_J$ & $\\hat a_J$ (measured) & "
               "$p(a^\\star_J)$ & pass rate (measured) & $\\Lambda(p(a^\\star))$ & local max", rows,
               "Capture effort versus the price of styling. $\\hat a_J$ is the numerical best "
               "response of the panel objective (dense grid plus golden section, environment 1), "
               "and the pass rate is the measured share of bad items the panel accepted "
               "($%d$ seeds, $%d$ items each). The last column counts the local maxima of the "
               "panel objective on $[0,1]$, corners included. $^\\dagger$~At $k=1.56$ the panel "
               "objective has two of them --- the corner $a=0$ and an interior one near "
               "$a=0.109$ --- whose payoffs differ by only %.4f, and the tie-break selects the "
               "corner: there $a^\\star_J=0<a^\\star=\\JcAKRes$, because $\\Lambda(p(a^\\star))<1$. "
               "Proposition~3 is conditional on $\\Lambda(p(a^\\star))>1$ and does not apply "
               "in that interval." % (res["meta"]["seeds"], 4000,
                                    derived(res, load(VERIF), "gap156")),
               "tab:capture"))

    # ---- tab_panel --------------------------------------------------------
    rows = []
    for rho in (0.15, 0.45, 0.75):
        for c_i, c in enumerate([x for x in conds(res, "panel_J") if abs(x["theory"]["rho"] - rho) < 1e-9]):
            t, m = c["theory"], c["meas"]
            rows.append("%.2f & %d & %.4f & %.4f & %.4f & %.2f%s" % (
                rho, t["J"], t["exact"], m["pass"]["mean"], t["floor"], t["eff"], BR))
        rows.append("\\midrule")
    rows = rows[:-1]
    write(os.path.join(TABDIR, "tab_panel.tex"),
          _tab("cccccc", "$\\rho$ & $J$ & closed form & measured & floor $\\rho p$ & $J_{\\rm eff}$",
               rows,
               "Panel size at a captured pass rate of %s (below the knife edge). The closed form "
               "is Eq.~(2), the measured column is environment 1, the floor is the share of "
               "capture no panel size removes, and $J_{\\rm eff}=J/(1+(J-1)\\rho)$ is the "
               "variance-equivalent number of independent judges." % 0.30,
               "tab:panel"))

    # ---- tab_amp ----------------------------------------------------------
    rows = []
    for rho in (0.15, 0.45, 0.75):
        for c in [x for x in conds(res, "panel_amp") if abs(x["theory"]["rho"] - rho) < 1e-9]:
            t, m = c["theory"], c["meas"]
            rows.append("%.2f & %d & %.4f & %.4f%s" % (rho, t["J"], t["exact"],
                                                       m["pass"]["mean"], BR))
        rows.append("\\midrule")
    rows = rows[:-1]
    write(os.path.join(TABDIR, "tab_amp.tex"),
          _tab("cccc", "$\\rho$ & $J$ & closed form & measured", rows,
               "The panel as an amplifier. At the captured pass rate $p(a^\\star_J)=\\JcPFix$ "
               "(Table~\\ref{tab:params}), which is above one half, every added pair of judges "
               "raises the acceptance of bad items instead of lowering it, and the panel converges "
               "to the ceiling rather than to the floor.",
               "tab:amp"))

    # ---- tab_step ---------------------------------------------------------
    rows = []
    for c in conds(res, "panel_p"):
        t, m = c["theory"], c["meas"]
        rows.append("%.2f & %.4f & %.4f & %.4f & %.4f & %.4f%s" % (
            t["p"], t["single"], t["exact"], m["pass"]["mean"], t["step1"], t["step2"], BR))
    write(os.path.join(TABDIR, "tab_step.tex"),
          _tab("cccccc", "$p$ & one judge & panel $J$ & measured & step $1\\!\\to\\!3$ & "
               "step $3\\!\\to\\!5$", rows,
               "The knife edge at one half. The two step columns are the exact reduction of "
               "Proposition~\\ref{prop:step} for going from one judge to three and from three to "
               "five: negative below one half, positive above it (an added pair of judges lowers "
               "the pass rate of bad items below one half and raises it above).", "tab:step"))

    # ---- tab_block --------------------------------------------------------
    rows = []
    for c in conds(res, "block"):
        t, m = c["theory"], c["meas"]
        gap = t["exact"] - t["equicorr"]
        gap = 0.0 if abs(gap) < 5e-5 else gap
        mark = "$^\\ddagger$" if t["p"] > 0.5 else ""
        rows.append("(%s) & %.3f%s & %.3f & %.4f & %.4f & %+.4f%s" % (
            ",".join(str(s) for s in t["sizes"]), t["p"], mark, t["rho_bar"], t["exact"],
            m["pass"]["mean"], gap, BR))
    write(os.path.join(TABDIR, "tab_block.tex"),
          _tab("cccccc", "families & $p$ & $\\bar\\rho$ & closed form & measured & "
               "minus equicorrelated", rows,
               "Mixed-family panels. $\\bar\\rho$ is the exact average pairwise correlation; "
               "the last column shows that a panel's error is not a function of $\\bar\\rho$ "
               "alone: the gap changes sign with the capture level, so the equicorrelated formula "
               "is neither a safe nor a tight approximation of a mixed panel. "
               "$^\\ddagger$~$p=\\JcPFix$ is the captured rate, above the knife edge: there the "
               "ordering of the last four rows reverses. Spreading families, which is the rule "
               "below one half, makes the panel worse (\\JcBlockTwoCap{} for $(2,2,1)$, "
               "\\JcBlockFourCap{} for $(2,1,1,1)$): the safest mixed panel is the one that keeps "
               "a majority family (\\JcBlockThreeTwo{} for $(3,2)$), and even it is only "
               "marginally better than a single family of five (\\JcBlockFiveCap).",
               "tab:block"))

    # ---- tab_canary -------------------------------------------------------
    rows = []
    for c in conds(res, "canary"):
        t, m = c["theory"], c["meas"]
        mark = "$^\\S$" if t["n_can"] == 5 else ""
        rows.append("%d%s & %.2f & %.4f & %.4f & %.4f%s" % (
            t["n_can"], mark, t["p"], t["power"], m["flag"]["mean"], t["false_alarm"], BR))
    write(os.path.join(TABDIR, "tab_canary.tex"),
          _tab("ccccc", "$n_{\\rm can}$ & $p$ & power & measured & false alarm", rows,
               "The canary audit. Power is the probability that a judge whose bad-item pass "
               "rate is $p$ exceeds the threshold $\\tau_d=%s$ on $n_{\\rm can}$ known-bad items; "
               "the false-alarm column is the same probability for a clean judge ($p_0$). "
               "$^\\S$~The five-canary row is kept only as the violating counterexample: at "
               "$n_{\\rm can}=5$ the false-alarm rate is %.4f, above the five-per-cent budget, "
               "which is why no declared batch is that small."
               % ("%.2f" % P.tau_d, th.false_alarm_power(5, P.tau_d, P)), "tab:canary"))

    # ---- tab_defense ------------------------------------------------------
    rows = []
    names = {"none": "no defense", "blind": "blind / normalise",
             "hetero": "mixed panel (2,2,1)", "canary": "canary audit",
             "rotation": "rotation", "audit": "independent cross-audit",
             "blind_canary": "blind $+$ canary"}
    for c in conds(res, "def_0") + conds(res, "def_1"):
        pass
    for cid, c in sorted(res["conditions"].items()):
        if c["group"] != "defense":
            continue
        t, m = c["theory"], c["meas"]
        extra = ""
        if t["kind"] == "rotation":
            extra = " (%.2f)" % t["kw"].get("share_rot", 1.0)
        if t["kind"] == "audit":
            extra = " (%.3f)" % t["kw"].get("share_x", 0.0)
        rows.append("%.3f & %s%s & %.3f & %.3f & %.3f & %.3f%s" % (
            t["p"], names.get(t["kind"], t["kind"]), extra, t["cost_only"], t["pass_bad"],
            m["pass"]["mean"], t["pass_good"], BR))
        if cid.endswith("_09"):
            rows.append("\\midrule")
    write(os.path.join(TABDIR, "tab_defense.tex"),
          _tab("cccccc", "$p$ & defense & cost & pass (closed) & pass (measured) & good items",
               rows,
               "The defense menu at two capture levels: the captured rate the model actually "
               "reaches (top) and a weakly captured rate (bottom). Cost is per item in units of "
               "the harm $H$ of one accepted bad item; the good-item column is the acceptance of "
               "good items under the same configuration, so a defense cannot look good by "
               "rejecting everything.", "tab:defense"))

    # ---- tab_ratchet ------------------------------------------------------
    rows = []
    horizon = int(conds(res, "stream_eta")[0]["theory"]["T"])
    for g, col in (("stream_eta", "$\\eta$"), ("stream_nu", "$\\nu$")):
        for c in conds(res, g):
            t, m = c["theory"], c["meas"]
            key = "eta" if g == "stream_eta" else "nu"
            rows.append("%s & %.2f & %.3f & %s & %.3f & %s%s" % (
                col, t[key], t["b_star"], _ci(m["b_late"], 3), t["p_ss_panel"],
                _ci(m["pass_late"], 3), BR))
        rows.append("\\midrule")
    rows = rows[:-1]
    write(os.path.join(TABDIR, "tab_ratchet.tex"),
          _tab("cccccc", " & value & $b^\\star$ & measured $b$ & panel (closed) & "
               "panel (measured)", rows,
               "The ratchet in the multi-round stream. $b^\\star=\\eta a/\\nu$ is the "
               "accumulated leniency of a fixed effort $a=0.35$; the pass rate is the panel's, "
               "measured in the late quarter of a %d-round stream (the horizon is read from "
               "each condition, so a change of horizon cannot leave a stale caption)."
               % horizon, "tab:ratchet"))

    # ---- tab_stream -------------------------------------------------------
    rows = []
    learns = conds(res, "stream_learn")
    for c in learns:
        t, m = c["theory"], c["meas"]
        rows.append("learn, $\\eta=%.2f$ & %.3f & %s & %.3f & %.3f%s" % (
            t["eta"], t["a_star_ratchet"], _ci(m["a_late"], 3), t["p_ss_star_panel"],
            m["pass_late"]["mean"], BR))
    for c in conds(res, "stream_learn_sens"):
        t, m = c["theory"], c["meas"]
        rows.append("learn, sensitivity $\\eta=%.2f$ & %.3f & %s & -- & %.3f%s" % (
            t["eta"], t["a_star_ratchet"], _ci(m["a_late"], 3), m["pass_late"]["mean"], BR))
    for c in conds(res, "stream_defense"):
        t, m = c["theory"], c["meas"]
        rows.append("%s & %.3f & %s & -- & %.3f%s" % (
            t["kind"], t["a_star_ratchet"], _ci(m["a_late"], 3), m["pass_late"]["mean"], BR))
    write(os.path.join(TABDIR, "tab_stream.tex"),
          _tab("ccccc", "stream & $a^\\star_\\infty$ & effort (measured) & "
               "panel (closed) & panel (measured)", rows,
               "Learning in the stream. The learner is an $\\varepsilon$-greedy $Q$-learner over "
               "eleven effort levels (twenty-one in the sensitivity rows); its predicted long-run "
               "effort is $a^\\star_\\infty$. The measured panel column is an across-seed mean of "
               "the realised rate, which sits below the closed form at the mean effort because the "
               "panel's pass probability is concave in effort while the effort differs from seed "
               "to seed; the text therefore compares realised payoff at the leniency actually "
               "reached. The bottom rows apply a defense inside the same stream.",
               "tab:stream"))

    # ---- tab_rules --------------------------------------------------------
    rows = [
        "Panel buys nothing below the floor $\\rho p$ & %.3f at $p(a^\\star_J)$%s" % (
            th.correlated_floor(th.p_star_panel(P), P.rho), BR),
        "Panel amplifies capture above $p=1/2$ & $J=31$: %.3f vs %.3f%s" % (
            th.panel_pass(31, th.p_star_panel(P), P.rho), th.p_star_panel(P), BR),
        "Capture crosses $1/2$ at effort $a_{\\rm crit}$ & %.3f%s" % (th.a_crit(P), BR),
        "Panel gain at the knife edge $\\Lambda(1/2)$ & %.3f%s" % (
            th.panel_gain(0.5, P.J, P.rho), BR),
        "Effective judges in a $J=%d$ panel & %.2f%s" % (P.J, th.eff_judges(P.J, P.rho), BR),
        "Canaries for $p=0.55$ at 90\\%% power, 5\\%% false alarm & %d%s" % (
            th.n_required(0.55, P.tau_d, 0.90), BR),
        "Canaries for $p=0.70$ at 90\\%% power & %d%s" % (
            th.n_required(0.70, P.tau_d, 0.90), BR),
        "Smallest audit that does not fire on a clean judge & %d%s" % (
            th.n_min_audit(P.tau_d, 0.05, P), BR),
        "Steady-state pass rate after the ratchet & %.3f%s" % (
            th.p_capture(th.ratchet_level(th.a_star_ratchet(P), P), 0.0, P), BR),
        "Optimal cross-audit share at $p(a^\\star_J)$ & %.3f%s" % (
            th.audit_share_optimal(th.panel_pass(P.J, th.p_star_panel(P), P.rho), P), BR),
    ]
    write(os.path.join(TABDIR, "tab_rules.tex"),
          _tab("lc", "design rule & value", rows,
               "The rules of thumb the model delivers, evaluated at the baseline parameters.",
               "tab:rules"))

    # ---- tab_verif --------------------------------------------------------
    rows = [
        "capture optimum $\\hat a_J$ vs $a^\\star_J$ (grid best response) & %d cells & %.2e%s"
        % (len(conds(res, "cap_k")) + len(conds(res, "cap_kappa")),
           derived(res, load(VERIF), "dev_capture"), BR),
        "measured pass rate vs closed form at the optimum & %d cells & %.4f%s"
        % (len(conds(res, "cap_k")) + len(conds(res, "cap_kappa")),
           derived(res, load(VERIF), "dev_capture_pass"), BR),
        "panel pass probability (uniform, amplified, knife edge) & %d cells & %.4f%s"
        % (len(conds(res, "panel_J")) + len(conds(res, "panel_amp")) + len(conds(res, "panel_p")),
           derived(res, load(VERIF), "dev_panel"), BR),
        "mixed-family panel & %d cells & %.4f%s"
        % (len(conds(res, "block")), derived(res, load(VERIF), "dev_block"), BR),
        "canary detection power & %d cells & %.4f%s"
        % (len(conds(res, "canary")), derived(res, load(VERIF), "dev_canary"), BR),
        "defense pass rates, both item classes & %d cells & %.4f%s"
        % (2 * len(conds(res, "defense")), derived(res, load(VERIF), "dev_def"), BR),
        "stream leniency $b$ & %d cells & %.4f%s"
        % (sum(len(conds(res, g)) for g in ("stream_eta", "stream_nu", "stream_canary")),
           derived(res, load(VERIF), "dev_stream_b"), BR),
        "stream panel pass rate & %d cells & %.4f%s"
        % (sum(len(conds(res, g)) for g in ("stream_eta", "stream_nu", "stream_canary")),
           derived(res, load(VERIF), "dev_stream_p"), BR),
    ]
    write(os.path.join(TABDIR, "tab_verif.tex"),
          _tab("lrc", "comparison & cells & max $|$model $-$ measured$|$", rows,
               "Agreement between the closed forms and the two environments. Every row is a "
               "measured maximum absolute deviation over the stored conditions, not a target. "
               "The defence row counts both item classes of each configuration; the capture "
               "pass-rate row compares the panel probability at $p(a^\\star_J)$ with the "
               "panel's measured acceptance, i.e. two quantities at the same level.",
               "tab:verif"))


def tex_sources(exclude=("macros.tex",)) -> str:
    """All .tex under latex/, minus the generated macro file (it defines every macro, so
    including it would make every macro look used — LESSONS L-50)."""
    parts = []
    for dp, _dns, fns in os.walk(LATEX):
        for fn in sorted(fns):
            if fn.endswith(".tex") and fn not in exclude:
                with open(os.path.join(dp, fn)) as f:
                    parts.append(f.read())
    return "\n".join(parts)


def main() -> None:
    res = load(RESULTS)
    M = build_macros(res)
    lines = M.lines
    claims = M.claims
    write(os.path.join(LATEX, "macros.tex"),
          "% generated by src/build_tables.py — do not edit\n" + "\n".join(lines) + "\n")
    write(CLAIMS, json.dumps(claims, indent=1))
    build_tables(res)
    print("wrote %d macros and %d tables" % (len(claims), len(os.listdir(TABDIR))))


if __name__ == "__main__":
    main()
