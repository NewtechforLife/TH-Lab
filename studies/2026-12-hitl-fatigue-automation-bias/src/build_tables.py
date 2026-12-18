"""Generate LaTeX macros, tables and the macro-claim map for Study 11.

Every number printed in the manuscript is a macro emitted here (or a cell of a
generated table), so src/check_numbers.py can re-run this generator and compare byte
for byte.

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
RESULTS = os.path.join(ROOT, "results", "hitl_results.json")
VERIF = os.path.join(ROOT, "results", "theory_verification.json")
BIBV = os.path.join(ROOT, "results", "bib_verification.json")
CLAIMS = os.path.join(ROOT, "results", "macro_claims.json")

P = th.BASE
F0 = P.f
PREC0 = th.precision(F0, P)
Q0 = th.roc_q(F0, P)
LAM0 = th.alert_rate(F0, P)
LC0 = th.lam_crit(PREC0, P)
LSUS0 = th.lam_sustain(PREC0, P)
F8 = 0.80
LAM8 = th.alert_rate(F8, P)
PREC8 = th.precision(F8, P)
Q8 = th.roc_q(F8, P)
LC8 = th.lam_crit(PREC8, P)
FAUD = 30.0       # blind-audit cost per audited alert (10 c)
SIG_SEL = 0.55    # selective-escalation share used in the summary
BR = " \\\\"      # LaTeX row terminator


def load() -> Dict:
    with open(RESULTS) as f:
        return json.load(f)


def load_verif() -> Dict:
    with open(VERIF) as f:
        return json.load(f)


def load_bib() -> Dict:
    if not os.path.exists(BIBV):
        return {"n_entries": 0, "n_matched": 0, "n_cited": 0}
    with open(BIBV) as f:
        return json.load(f)


def cond(res, cid):
    return res["conditions"][cid]


def conds(res, group, sort_key=None):
    out = [(cid, v) for cid, v in sorted(res["conditions"].items()) if v["group"] == group]
    if sort_key is not None:
        out.sort(key=lambda cv: sort_key(cv[1]))
    return out


def _n_tests() -> int:
    tdir = os.path.join(ROOT, "tests")
    n = 0
    for fn in sorted(os.listdir(tdir)):
        if fn.startswith("test_") and fn.endswith(".py"):
            with open(os.path.join(tdir, fn)) as f:
                n += len(re.findall(r"^def test_", f.read(), re.M))
    return n


# -------------------------------------------------------------- measured helpers
def xmeas(c):
    m = c["meas"]
    if "x_end" in m:
        return m["x_end"]
    return m["x_late"]


def xdev(c):
    t = c["theory"]
    xp = t.get("x_pred", t.get("x_star"))
    if xp is None:
        return None
    return abs(xmeas(c)["mean"] - xp)


def regime_match(c):
    t = c["theory"]
    xp = t.get("x_pred", t.get("x_star"))
    if xp is None:
        return None
    return (xmeas(c)["mean"] > 0.5) == (xp > 0.5)


def family_dev(res, groups, key="x"):
    worst = 0.0
    for g in groups:
        for _cid, c in conds(res, g):
            if key == "x":
                d = xdev(c)
                if d is not None:
                    worst = max(worst, d)
            else:
                tc = c["theory"].get("cost_rate")
                mc = c["meas"].get("cost_rate_late") or c["meas"].get("cost_rate")
                if tc is not None and mc is not None:
                    worst = max(worst, abs(mc["mean"] - tc) / max(tc, 1e-9))
    return worst


def family_regime(res, groups):
    ok, n = 0, 0
    for g in groups:
        for _cid, c in conds(res, g):
            r = regime_match(c)
            if r is not None:
                n += 1
                ok += 1 if r else 0
    return ok, n


def family_cost_dev(res, groups):
    worst = 0.0
    for g in groups:
        for _cid, c in conds(res, g):
            tc = c["theory"].get("cost_rate")
            mc = c["meas"].get("cost_rate_late")
            if tc is not None and mc is not None:
                worst = max(worst, abs(mc["mean"] - tc))
    return worst


def family_acc_dev(res, groups):
    worst = 0.0
    for g in groups:
        for _cid, c in conds(res, g):
            ta = c["theory"].get("accuracy")
            if ta is None:
                continue
            ma = c["meas"].get("accuracy_late")
            worst = max(worst, abs(ma["mean"] - ta))
    return worst


def family_saf_dev(res, groups):
    worst = 0.0
    for g in groups:
        for _cid, c in conds(res, g):
            ts = c["theory"].get("safety")
            if ts is None:
                continue
            ms = c["meas"].get("safety_late")
            worst = max(worst, abs(ms["mean"] - ts))
    return worst


def sel_best(res):
    items = conds(res, "q_sel")
    cid, c = min(items, key=lambda cv: cv[1]["meas"]["cost_rate_late"]["mean"])
    return cid, c


def n_cond_env(res, env):
    return sum(1 for _cid, c in res["conditions"].items() if c["env"] == env)


def _sel_u(share=SIG_SEL):
    lo, hi = 1e-12, F8
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        s = P.nu * (P.pi * (Q8 - mid ** P.alpha) + (1 - P.pi) * (F8 - mid)) / LAM8
        if s > share:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# ------------------------------------------------------------------- derived
def derived(res, key: str) -> float:
    M = res["meta"]
    if key == "n_cond":
        return float(M["n_conditions"])
    if key == "n_seeds":
        return float(M["seeds"])
    if key == "boot":
        return float(M["B_boot"])
    if key == "n_vig":
        return float(n_cond_env(res, "vigilance"))
    if key == "n_str":
        return float(n_cond_env(res, "stream"))
    if key == "n_tests":
        return float(_n_tests())
    if key == "n_groups":
        return float(load_verif()["n_groups"])
    if key == "n_checks":
        return float(sum(v["n_checks"] for v in load_verif()["checks"].values()))
    if key == "n_bib":
        return float(load_bib().get("n_entries", 0))
    if key == "n_bib_ok":
        return float(load_bib().get("n_matched", 0))
    if key == "n_arxiv":
        return float(load_bib().get("n_arxiv", 0))
    if key == "n_doi":
        return float(load_bib().get("n_doi", 0))
    if key == "n_cited":
        return float(load_bib().get("n_cited", 0))
    if key == "nu":
        return P.nu
    if key == "pi":
        return P.pi
    if key == "alpha":
        return P.alpha
    if key == "D":
        return P.D
    if key == "F":
        return P.F
    if key == "c":
        return P.c
    if key == "T":
        return P.T
    if key == "alpha_f":
        return P.alpha_f
    if key == "rho_f":
        return P.rho_f
    if key == "alpha_b":
        return P.alpha_b
    if key == "gamma_b":
        return P.gamma_b
    if key == "kappa":
        return P.kappa
    if key == "f0":
        return F0
    if key == "q0":
        return Q0
    if key == "lam0":
        return LAM0
    if key == "prec0":
        return PREC0
    if key == "miss0":
        return th.missed_rate(F0, P)
    if key == "stake0":
        return th.stakes(PREC0, P)
    if key == "theta0":
        return th.theta(PREC0, P)
    if key == "A0":
        return (1.0 - PREC0) * P.F - P.c
    if key == "lc0":
        return LC0
    if key == "xtip0":
        return th.x_tipping(LAM0, PREC0, P)
    if key == "lam_star0":
        return th.lam_star(PREC0, P)
    if key == "gate_star0":
        c0 = P.c + PREC0 * P.D
        u = math.sqrt(th.stakes(PREC0, P) / c0) - 1.0
        return c0 * u * u / P.T
    if key == "gate_val0":
        return th.gate_value(LAM0, PREC0, P)
    if key == "cost1_0":
        return th.cost_rate(1.0, LAM0, PREC0, P)
    if key == "cost0_0":
        return th.cost_rate(0.0, LAM0, PREC0, P)
    if key == "cost0_star":
        # collapsed cost at the peak-value stream eta* (the comparison the abstract makes)
        return th.cost_rate(0.0, th.lam_star(PREC0, P), PREC0, P)
    if key == "b_end_10":
        return cond(res, "bdyn_00")["meas"]["b_end"]["mean"]
    if key == "bmax":
        return th.b_max(PREC0, P)
    if key == "lam_sus":
        return LSUS0
    if key == "sus_ratio0":
        return LAM0 / LSUS0
    if key == "gate_val5":
        return th.gate_value(5.0, PREC0, P)
    if key == "fat_star0":
        return th.fatigue_star(LAM0, P)
    if key == "ceil0":
        return th.attention_ceiling(LAM0, P)
    if key == "cool_r40":
        return th.cooldown_rest(40.0, PREC0, P)
    if key == "cool_r38":
        return th.cooldown_rest(38.0, PREC0, P)
    if key == "rot_staff40":
        return th.rotation_staff(40.0, PREC0, P)
    if key == "fc":
        return th.roc_crossing_f(P)
    if key == "lam_fc":
        return th.alert_rate(th.roc_crossing_f(P), P)
    if key == "prec_fc":
        return th.precision(th.roc_crossing_f(P), P)
    if key == "q_fc":
        return th.roc_q(th.roc_crossing_f(P), P)
    if key == "fc_low":
        return th.roc_crossings_f(P)[0]
    if key == "lam_fc_low":
        return th.alert_rate(th.roc_crossings_f(P)[0], P)
    if key == "prec_fc_low":
        return th.precision(th.roc_crossings_f(P)[0], P)
    if key == "q_fc_low":
        return th.roc_q(th.roc_crossings_f(P)[0], P)
    if key == "lam_phys":
        # largest alert rate at which the baseline precision p0 is realizable on the ROC (q<=1)
        return P.nu * P.pi / PREC0
    if key == "fold_q_max":
        return max(float(v["theory"]["q"]) for _cid, v in conds(res, "fold")
                   if "q" in v["theory"])
    if key == "prec_hi_bound":
        return 1.0 - P.c / P.F
    if key == "f_low_bound":
        plo = 1.0 - P.c / P.F
        lo, hi = 1e-8, 0.05
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            if th.precision(mid, P) > plo:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)
    if key == "sel_sigma":
        return SIG_SEL
    if key == "lam8":
        return LAM8
    if key == "prec8":
        return PREC8
    if key == "q8":
        return Q8
    if key == "lc8":
        return LC8
    if key == "lam_star8":
        return th.lam_star(PREC8, P)
    if key == "cost0_8":
        return th.cost_rate(0.0, LAM8, PREC8, P)
    if key == "cost1_8":
        return th.cost_rate(1.0, LAM8, PREC8, P)
    if key == "cost_cap8":
        return th.cap_cost_rate(LAM8, PREC8, P, th.lam_star(PREC8, P))
    if key == "cap_gain8":
        return th.cap_gain_closed(PREC8, P)
    if key == "cost_audit8_half":
        return th.audit_cost_rate(LAM8, PREC8, P, 0.5, FAUD)
    if key == "cost_audit8_one":
        # bang-bang optimum of Proposition 9(ii): c_a = 30 < (1-p8) F = 94.1, so a = 1
        return th.audit_cost_rate(LAM8, PREC8, P, 1.0, FAUD)
    if key == "cost_rot8_two":
        return th.missed_rate(F8, P) * P.D + LAM8 * th.per_alert_cost(1.0, LAM8 / 2.0, PREC8, P)
    if key == "cost_rot8_four":
        return th.missed_rate(F8, P) * P.D + LAM8 * th.per_alert_cost(1.0, LAM8 / 4.0, PREC8, P)
    if key == "sel_u":
        return _sel_u()
    if key == "sel_lam_e":
        u = _sel_u()
        return P.nu * (P.pi * (Q8 - u ** P.alpha) + (1 - P.pi) * (F8 - u))
    if key == "sel_p_low":
        u = _sel_u()
        haz = P.pi * (Q8 - u ** P.alpha)
        ben = (1 - P.pi) * (F8 - u)
        return haz / (haz + ben)
    if key == "sel_p_high":
        return th.prec_after_tier(PREC8, SIG_SEL, derived(res, "sel_p_low"))
    if key == "sel_cost8":
        return th.escalation_cost_rate(1.0, LAM8, PREC8, SIG_SEL, derived(res, "sel_p_low"), P)
    if key == "sel_gain8":
        return th.cost_rate(0.0, LAM8, PREC8, P) - derived(res, "sel_cost8")
    if key == "drop_sel":
        return 100.0 * (derived(res, "cost0_8") - derived(res, "sel_cost8")) / derived(res, "cost0_8")
    if key == "drop_cap":
        return 100.0 * (derived(res, "cost0_8") - derived(res, "cost_cap8")) / derived(res, "cost0_8")
    if key == "drop_rot":
        return 100.0 * (derived(res, "cost0_8") - derived(res, "cost_rot8_four")) / derived(res, "cost0_8")
    if key == "drop_aud":
        return 100.0 * (derived(res, "cost0_8") - derived(res, "cost_audit8_half")) / derived(res, "cost0_8")
    if key == "drop_aud_one":
        return 100.0 * (derived(res, "cost0_8") - derived(res, "cost_audit8_one")) / derived(res, "cost0_8")
    if key == "meas_best_sel":
        return sel_best(res)[1]["meas"]["cost_rate_late"]["mean"]
    if key == "best_sel_sigma":
        return sel_best(res)[1]["theory"]["sigma"]
    if key == "meas_col8":
        return cond(res, "q_all_08")["meas"]["cost_rate_late"]["mean"]
    if key == "meas_base":
        return cond(res, "q_all_02")["meas"]["cost_rate_late"]["mean"]
    if key == "theo_base":
        return cond(res, "q_all_02")["theory"]["cost_rate"]
    if key == "a_cap_best":
        return float(cond(res, "q_cap_05")["theory"]["budget"])
    if key == "meas_cap_best":
        return cond(res, "q_cap_05")["meas"]["cost_rate_late"]["mean"]
    if key == "dev_max":
        return max(family_dev(res, ["fold", "fold_lo", "tip", "roc", "bias", "bdyn",
                                     "bdark", "fatigue", "cool", "q_all", "q_sel", "q_cap",
                                     "q_rot", "q_audit", "q_audit_eng", "q_param"]), 0.0)
    if key == "dev_x_vig":
        return max(family_dev(res, ["fold", "fold_lo", "tip", "roc", "bias", "bdyn",
                                     "bdark", "fatigue", "cool"]), 0.0)
    if key == "dev_x_str":
        return family_dev(res, ["q_all", "q_sel", "q_cap", "q_rot", "q_audit", "q_audit_eng",
                                 "q_param"])
    if key == "dev_cost_rel":
        return 100.0 * max(family_dev(res, ["q_all", "q_sel", "q_cap", "q_rot", "q_audit",
                                              "q_audit_eng", "q_param"], key="cost"), 0.0)
    if key == "dev_cost_abs":
        return family_cost_dev(res, ["q_all", "q_sel", "q_cap", "q_rot", "q_audit",
                                      "q_audit_eng", "q_param"])
    if key == "dev_acc":
        return family_acc_dev(res, ["q_all", "q_param"])
    if key == "dev_saf":
        return family_saf_dev(res, ["q_all", "q_param"])
    if key == "regime_ok":
        ok1, _ = family_regime(res, ["fold", "fold_lo", "tip", "roc", "bias", "bdyn",
                                      "bdark", "fatigue", "cool"])
        ok2, _ = family_regime(res, ["q_all", "q_sel", "q_cap", "q_rot", "q_audit",
                                      "q_audit_eng", "q_param"])
        return float(ok1 + ok2)
    if key == "regime_n":
        _, n1 = family_regime(res, ["fold", "fold_lo", "tip", "roc", "bias", "bdyn",
                                     "bdark", "fatigue", "cool"])
        _, n2 = family_regime(res, ["q_all", "q_sel", "q_cap", "q_rot", "q_audit",
                                     "q_audit_eng", "q_param"])
        return float(n1 + n2)
    if key == "ramp_cross":
        return cond(res, "ramp_updown")["meas"]["ramp"]["lam_cross_up"]
    if key == "ramp_final":
        rf = cond(res, "ramp_updown")["meas"]["ramp"]["x_final"]
        return sum(rf) / len(rf)
    if key == "ramp_bias_cross":
        return cond(res, "ramp_bias")["meas"]["ramp"]["lam_cross_up"]
    raise KeyError(key)


def resolve_spec(res, spec: str) -> float:
    if spec.startswith("derived:"):
        return float(derived(res, spec.split(":", 1)[1]))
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
        v = resolve_spec(self.res, spec)
        s = fmt_val(v, fmt)
        self.lines.append("\\newcommand{\\" + name + "}{" + s + "}")
        self.claims.append([name, spec, fmt])


def build_macros(res) -> Macros:
    M = Macros(res)
    for nm, key, fm in [
            ("HfNu", "nu", "f0"), ("HfPi", "pi", "f2"), ("HfAlpha", "alpha", "f2"),
            ("HfD", "D", "f0"), ("HfF", "F", "f0"), ("HfC", "c", "f0"), ("HfT", "T", "f3"),
            ("HfAlf", "alpha_f", "f3"), ("HfRhof", "rho_f", "f1"), ("HfAlb", "alpha_b", "f3"),
            ("HfGamb", "gamma_b", "f3"), ("HfKap", "kappa", "f0"),
            ("HfFzero", "f0", "f2"), ("HfQzero", "q0", "f3"), ("HfLamZero", "lam0", "f1"),
            ("HfPrecZero", "prec0", "f3"), ("HfMissZero", "miss0", "f2"),
            ("HfStakeZero", "stake0", "f1"), ("HfThetaZero", "theta0", "f3"),
            ("HfAzero", "A0", "f1"), ("HfLcZero", "lc0", "f2"), ("HfXtipZero", "xtip0", "f3"),
            ("HfLamStar", "lam_star0", "f2"), ("HfGateStar", "gate_star0", "f1"),
            ("HfGateValZero", "gate_val0", "f1"), ("HfCostEngZero", "cost1_0", "f1"),
            ("HfCostColZero", "cost0_0", "f1"), ("HfBmax", "bmax", "f3"),
            ("HfLamSus", "lam_sus", "f2"), ("HfFatStar", "fat_star0", "f3"),
            ("HfSusRatioZero", "sus_ratio0", "f3"), ("HfGateValFive", "gate_val5", "f1"),
            ("HfCeilZero", "ceil0", "f3"), ("HfCoolR", "cool_r40", "f3"),
            ("HfCoolREight", "cool_r38", "f3"), ("HfRotStaff", "rot_staff40", "f2"),
            ("HfFcross", "fc", "f3"), ("HfLamCross", "lam_fc", "f1"),
            ("HfPrecCross", "prec_fc", "f3"), ("HfQCross", "q_fc", "f3"),
            ("HfFcrossLow", "fc_low", "f5"), ("HfLamCrossLow", "lam_fc_low", "f1"),
            ("HfPrecCrossLow", "prec_fc_low", "f3"), ("HfQCrossLow", "q_fc_low", "f3"),
            ("HfLamPhys", "lam_phys", "f2"),
            ("HfPrecBound", "prec_hi_bound", "f2"), ("HfFlowBound", "f_low_bound", "f5"),
            ("HfLamEight", "lam8", "f1"), ("HfPrecEight", "prec8", "f4"),
            ("HfQEight", "q8", "f3"), ("HfLcEight", "lc8", "f1"),
            ("HfLamStarEight", "lam_star8", "f2"), ("HfCostColEight", "cost0_8", "f1"),
            ("HfCostEngEight", "cost1_8", "f1"), ("HfCostCapEight", "cost_cap8", "f1"),
            ("HfCapGainEight", "cap_gain8", "f1"), ("HfCostAuditHalf", "cost_audit8_half", "f1"),
            ("HfCostRotTwo", "cost_rot8_two", "f1"), ("HfCostRotFour", "cost_rot8_four", "f1"),
            ("HfSelLamE", "sel_lam_e", "f1"), ("HfSelPLow", "sel_p_low", "f4"),
            ("HfSelPHigh", "sel_p_high", "f4"), ("HfSelCost", "sel_cost8", "f1"),
            ("HfSelGain", "sel_gain8", "f1"), ("HfSelSigma", "sel_sigma", "f2"),
            ("HfNumCond", "n_cond", "d"), ("HfNumSeeds", "n_seeds", "d"),
            ("HfNumBoot", "boot", "d"), ("HfNumVig", "n_vig", "d"), ("HfNumStr", "n_str", "d"),
            ("HfNumTests", "n_tests", "d"), ("HfNumGroups", "n_groups", "d"),
            ("HfNumChecks", "n_checks", "d"),
            ("HfNumBib", "n_bib", "d"), ("HfNumBibOk", "n_bib_ok", "d"),
            ("HfNumArxiv", "n_arxiv", "d"), ("HfNumDoi", "n_doi", "d"),
            ("HfNumCited", "n_cited", "d"),
            ("HfDevMax", "dev_max", "f4"), ("HfDevXVig", "dev_x_vig", "f4"),
            ("HfDevXStr", "dev_x_str", "f4"), ("HfDevCostRel", "dev_cost_rel", "f2"),
            ("HfDevCostAbs", "dev_cost_abs", "f1"), ("HfDevAcc", "dev_acc", "f4"),
            ("HfDevSaf", "dev_saf", "f4"), ("HfRegimeOk", "regime_ok", "d"),
            ("HfRegimeN", "regime_n", "d"),
            ("HfRampCross", "ramp_cross", "f1"), ("HfRampFinal", "ramp_final", "f4"),
            ("HfRampBiasCross", "ramp_bias_cross", "f1"),
            ("HfMeasBestSel", "meas_best_sel", "f1"), ("HfBestSelSigma", "best_sel_sigma", "f2"),
            ("HfCostColStar", "cost0_star", "f1"), ("HfBEndTen", "b_end_10", "f4"),
            ("HfCostAuditOne", "cost_audit8_one", "f1"),
            ("HfMeasColEight", "meas_col8", "f1"), ("HfMeasBase", "meas_base", "f1"),
            ("HfTheoBase", "theo_base", "f1"), ("HfMeasCapBest", "meas_cap_best", "f1"),
            ("HfCapBestBudget", "a_cap_best", "f1")]:
        M.add(nm, "derived:" + key, fm)
    M.add("HfGateRatio", "ratio:derived:gate_val0|derived:cost0_0", "f3")
    M.add("HfLamRatioZero", "ratio:derived:lam0|derived:lc0", "f3")
    M.add("HfCostDropSel", "derived:drop_sel", "f1")
    M.add("HfCostDropCap", "derived:drop_cap", "f1")
    M.add("HfCostDropRot", "derived:drop_rot", "f1")
    M.add("HfCostDropAud", "derived:drop_aud", "f1")
    M.add("HfCostDropAudOne", "derived:drop_aud_one", "f1")
    return M


# ------------------------------------------------------------------- tables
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
        "$\\nu$ & %.0f /h & $\\pi$ & %.2f%s" % (P.nu, P.pi, BR),
        "$\\alpha$ & %.2f & $D$ & %.0f%s" % (P.alpha, P.D, BR),
        "$F$ & %.0f & $c$ & %.0f%s" % (P.F, P.c, BR),
        "$T$ & %.3f h & $\\alpha_f$ & %.3f%s" % (P.T, P.alpha_f, BR),
        "$\\rho_f$ & %.1f /h & $\\alpha_b$ & %.3f%s" % (P.rho_f, P.alpha_b, BR),
        "$\\gamma_b$ & %.3f & $\\kappa$ & %.0f /h%s" % (P.gamma_b, P.kappa, BR),
        "$f_0$ & %.2f & $q(f_0)$ & %.3f%s" % (F0, Q0, BR),
        "$\\lambda_0$ & %.2f /h & $p_0$ & %.3f%s" % (LAM0, PREC0, BR),
        "$S(p_0)$ & %.2f & $\\theta(p_0)$ & %.3f%s" % (th.stakes(PREC0, P), th.theta(PREC0, P), BR),
        "$\\lambda_c(p_0)$ & %.2f /h & $x_{\\rm tip}(\\lambda_0)$ & %.3f%s"
        % (LC0, th.x_tipping(LAM0, PREC0, P), BR),
        "$\\lambda^*$ & %.2f /h & $b_{\\max}(p_0)$ & %.3f%s" % (th.lam_star(PREC0, P),
                                                                th.b_max(PREC0, P), BR),
        "$\\lambda_{\\rm sus}$ & %.2f /h & $r^*(40)$ & %.3f%s"
        % (LSUS0, th.cooldown_rest(40.0, PREC0, P), BR),
    ]
    write(os.path.join(TABDIR, "tab_params.tex"),
          _tab("llll", "quantity & value & quantity & value", rows,
               "Baseline parameters and the closed-form quantities they imply at the baseline "
               "screen ($f_0=0.15$).", "tab:params"))

    # ---- tab_fold ---------------------------------------------------------
    rows = []
    for cid, c in conds(res, "fold"):
        t, m = c["theory"], c["meas"]
        rows.append("%.2f & %.3f & %.0f & %s%s" % (c["hyper"]["lam"], t["x_tip"], t["x_pred"],
                                                    _ci(m["x_end"]), BR))
    write(os.path.join(TABDIR, "tab_fold.tex"),
          _tab("rrrl", "$\\lambda$ (/h) & $x_{\\rm tip}=\\lambda/\\lambda_c$ & predicted & "
                       "$x$ measured [95\\% CI]", rows,
               "Environment 1, alert-rate sweep at fixed precision $p_0$: the engaged equilibrium "
               "($x=1$) collapses when $\\lambda$ passes $\\lambda_c$; the prediction applies the "
               "basin boundary $x_0=0.95>x_{\\rm tip}$. Every $\\lambda$ stays inside the "
               "ROC-realizability bound $q=\\lambda p_0/(\\nu\\pi)\\leq1$ ($\\lambda\\leq%.2f$/h; "
               "largest $q$ in the sweep %.3f)." % (P.nu * P.pi / PREC0, derived(res, "fold_q_max")),
               "tab:fold"))

    # ---- tab_roc ----------------------------------------------------------
    rows = []
    for cid, c in conds(res, "roc"):
        t, m = c["theory"], c["meas"]
        h = c["hyper"]
        rows.append("%.2f & %.3f & %.2f & %.3f & %.2f & %.3f & %.0f & %s%s" % (
            h["f"], th.roc_q(h["f"], P), t["lam"], t["prec"], t["lam_c"],
            t["lam"] / t["lam_c"], t["x_pred"], _ci(m["x_end"]), BR))
    fcl = th.roc_crossings_f(P)
    write(os.path.join(TABDIR, "tab_roc.tex"),
          _tab("rrrrrrrl", "$f$ & $q$ & $\\lambda$ (/h) & $p$ & $\\lambda_c$ & "
                           "$\\lambda/\\lambda_c$ & predicted & $x$ measured [95\\% CI]", rows,
               "Environment 1 along the power-law ROC $q=f^{\\alpha}$: $\\lambda(f)$ and "
               "$\\lambda_c(p(f))$ cross twice, at $f=%.5f$ and $f=%.3f$, so the engaged window on "
               "the ROC is $(%.5f,%.3f)$. Every sweep point here ($f\\geq0.05$) lies inside it."
               % (fcl[0], fcl[-1], fcl[0], fcl[-1]), "tab:roc"))

    # ---- tab_bias ---------------------------------------------------------
    rows = []
    for cid, c in conds(res, "bias"):
        t, m = c["theory"], c["meas"]
        h = c["hyper"]
        rows.append("%.2f & %.2f & %.2f & %.0f & %s%s" % (h["b"], t["lam_c_b"], h["lam"],
                                                         t["x_pred"], _ci(m["x_end"]), BR))
    write(os.path.join(TABDIR, "tab_bias.tex"),
          _tab("rrrrl", "bias $b$ & $\\lambda_c(b)$ & $\\lambda$ & predicted & "
                        "$x$ measured [95\\% CI]", rows,
               "Environment 1, fixed automation bias: $\\lambda_c(b)=\\lambda_c(0)(1-b/b_{\\max})$ "
               "is linear in $b$ and the measured collapse follows it.", "tab:bias"))

    # ---- tab_fatigue ------------------------------------------------------
    rows = []
    for cid, c in conds(res, "fatigue"):
        t, m = c["theory"], c["meas"]
        h = c["hyper"]
        rows.append("%.2f & %.3f & %.3f & %s%s" % (h["lam"], th.attention_ceiling(h["lam"], P),
                                                    t["x_pred"], _ci(m["x_end"]), BR))
    rows2 = []
    for cid, c in conds(res, "cool"):
        t, m = c["theory"], c["meas"]
        h = c["hyper"]
        rows2.append("%.2f & %.3f & %s%s" % (h["cooldown_r"], t["x_pred"], _ci(m["x_end"]), BR))
    write(os.path.join(TABDIR, "tab_fatigue.tex"),
          _tab("rrrl", "$\\lambda$ (/h) & ceiling $\\bar x=1-\\alpha_f\\lambda/\\rho_f$ & "
                       "predicted & $x$ measured [95\\% CI]", rows,
               "Environment 1 with the fatigue ceiling: engagement survives only below "
               "$\\lambda_{\\rm sus}=%.2f$/h." % LSUS0, "tab:fatigue") + "\n" +
          _tab("rrl", "rest fraction $r$ & predicted & $x$ measured [95\\% CI]", rows2,
               "Environment 1, cooldown at $\\lambda=40$/h ($r^*=%.3f$)."
               % th.cooldown_rest(40.0, PREC0, P), "tab:cool"))

    # ---- tab_sel ----------------------------------------------------------
    rows = []
    for cid, c in conds(res, "q_sel"):
        t, m = c["theory"], c["meas"]
        rows.append("%.2f & %.2f & %.4f & %.1f & %s%s" % (
            t["sigma"], t["lam_e"], t["p_low"], t["cost_rate"], _ci(m["cost_rate_late"], 1), BR))
    write(os.path.join(TABDIR, "tab_sel.tex"),
          _tab("rrrrl", "escalated share $\\sigma$ & $\\lambda_e=\\sigma\\lambda$ & $p_L$ & "
                        "$J_{\\rm SEL}$ closed & $J_{\\rm SEL}$ measured [95\\% CI]", rows,
               "Selective escalation at the collapsed $f=0.8$ stream ($\\lambda=161.46$/h): only "
               "the uncertain band is escalated, the confident remainder is auto-acted.",
               "tab:sel"))

    # ---- tab_cap ----------------------------------------------------------
    rows = []
    for cid, c in conds(res, "q_cap"):
        t, m = c["theory"], c["meas"]
        rows.append("%.1f & %.1f & %s%s" % (t["budget"], t["cost_rate"],
                                            _ci(m["cost_rate_late"], 1), BR))
    write(os.path.join(TABDIR, "tab_cap.tex"),
          _tab("rrl", "review budget $\\Lambda$ (/h) & $J_{\\rm cap}$ closed & "
                      "$J_{\\rm cap}$ measured [95\\% CI]", rows,
               "Alert budget cap at the collapsed $f=0.8$ stream; the closed-form optimum is "
               "$\\Lambda^*=%.2f$/h." % th.lam_star(PREC8, P), "tab:cap"))

    # ---- tab_rotaudit -----------------------------------------------------
    rows = []
    for cid, c in conds(res, "q_rot"):
        t, m = c["theory"], c["meas"]
        rows.append("rotation & $k=%d$ & $\\lambda/k=%.2f$ & %.1f & %s%s" % (
            t["k"], t["lam_h"], t["cost_rate"], _ci(m["cost_rate_late"], 1), BR))
    for cid, c in conds(res, "q_audit"):
        t, m = c["theory"], c["meas"]
        rows.append("blind audit & $a=%.2f$ & $\\lambda=%.2f$ & %.1f & %s%s" % (
            t["audit"], LAM8, t["cost_rate"], _ci(m["cost_rate_late"], 1), BR))
    write(os.path.join(TABDIR, "tab_rotaudit.tex"),
          _tab("llrrl", "policy & setting & stream (/h) & closed form & measured [95\\% CI]", rows,
               "Rotation over $k$ approvers and independent blind audit of a fraction $a$ of alerts "
               "(cost $c_a=30$ per audited alert) at the collapsed $f=0.8$ stream.",
               "tab:rotaudit"))

    # ---- tab_policies -----------------------------------------------------
    pol = [
        ("escalate all (collapsed)", "none",
         "$%.1f$" % th.cost_rate(0.0, LAM8, PREC8, P),
         "$%.0f$" % cond(res, "q_all_08")["meas"]["cost_rate_late"]["mean"]),
        ("selective escalation", "$\\sigma=0.55$", "$%.1f$" % derived(res, "sel_cost8"),
         "$%.0f$" % derived(res, "meas_best_sel")),
        ("alert budget cap", "$\\Lambda^*=47.76$",
         "$%.1f$" % th.cap_cost_rate(LAM8, PREC8, P, th.lam_star(PREC8, P)),
         "$%.0f$" % cond(res, "q_cap_05")["meas"]["cost_rate_late"]["mean"]),
        ("rotation", "$k=4$", "$%.1f$" % derived(res, "cost_rot8_four"),
         "$%.0f$" % cond(res, "q_rot_4")["meas"]["cost_rate_late"]["mean"]),
        ("blind audit", "$a=0.5$", "$%.1f$" % derived(res, "cost_audit8_half"),
         "$%.0f$" % cond(res, "q_audit_04")["meas"]["cost_rate_late"]["mean"]),
        ("blind audit (optimum)", "$a=1$", "$%.1f$" % derived(res, "cost_audit8_one"),
         "not simulated"),
    ]
    rows = ["%s & %s & %s & %s%s" % (a, b, c, d, BR) for a, b, c, d in pol]
    write(os.path.join(TABDIR, "tab_policies.tex"),
          _tab("llll", "policy & setting & cost rate closed & measured", rows,
               "Defences at the collapsed $f=0.8$ stream, against escalate-all collapsed "
               "($%.1f$ closed form). The $a=0.5$ audit is the example the simulation swept "
               "(Figure~\\ref{fig:defences}d); Proposition~9(ii) makes $a=1$ the optimum here "
               "because $c_a=30<(1-p)F=%.1f$, and that row is closed form only."
               % (th.cost_rate(0.0, LAM8, PREC8, P), (1.0 - PREC8) * P.F), "tab:policies"))

    # ---- tab_agreement ----------------------------------------------------
    fams = [("alert-rate fold", ["fold"]), ("collapsed basin", ["fold_lo"]),
            ("tipping-point basin", ["tip"]), ("ROC threshold sweep", ["roc"]),
            ("automation bias", ["bias"]), ("bias dynamics", ["bdyn", "bdark"]),
            ("fatigue ceiling", ["fatigue"]), ("cooldown rest", ["cool"]),
            ("stream, escalate all", ["q_all"]), ("selective escalation", ["q_sel"]),
            ("budget cap", ["q_cap"]), ("rotation", ["q_rot"]),
            ("blind audit", ["q_audit", "q_audit_eng"]), ("parameter cells", ["q_param"])]
    rows = []
    for name, gs in fams:
        n = sum(len(conds(res, g)) for g in gs)
        dx = family_dev(res, gs)
        ok, nn = family_regime(res, gs)
        crel = 100.0 * family_dev(res, gs, key="cost")
        rows.append("%s & %d & %.4f & %.2f\\%% & %d/%d%s" % (name, n, dx, crel, ok, nn, BR))
    write(os.path.join(TABDIR, "tab_agreement.tex"),
          _tab("lrrcr", "family & conditions & max $\\vert x - x_{\\rm closed}\\vert$ & "
                        "max relative cost error & regime match", rows,
               "Closed form against measurement over every condition (30 seeds each).",
               "tab:agreement"))

    # ---- tab_verif --------------------------------------------------------
    V = load_verif()["checks"]
    rows = []
    for k, v in V.items():
        rows.append("%s & %d & %.1e & %s%s" % (k.replace("_", " "), v["n_checks"], v["max_err"],
                                                "pass" if v["pass"] else "FAIL", BR))
    write(os.path.join(TABDIR, "tab_verif.tex"),
          _tab("lrrc", "independent check group & checks & max discrepancy & verdict", rows,
               "Author-side numerical verifier (\\texttt{src/verify\\_theory.py}).", "tab:verif"))

    # ---- tab_rules --------------------------------------------------------
    rules = [
        ("0. automate", "$(1-p)F\\le c$: checking never pays", "$p\\ge 1-c/F$ (here $0.97$)"),
        ("1. critical rate", "$\\lambda_c=((1-p)F-c)/((c+pD)T)$",
         "$\\lambda_c=%.2f$/h at the baseline" % LC0),
        ("2. review budget", "$\\Lambda^*=(\\sqrt{S/(c+pD)}-1)/T$",
         "$\\Lambda^*=%.2f$/h at the baseline, $%.2f$/h at $f=0.8$" % (
             th.lam_star(PREC0, P), th.lam_star(PREC8, P))),
        ("3. escalate the uncertain", "escalate tier $L$ if $\\sigma\\lambda<\\lambda_c(p_L)$",
         "$\\sigma\\lambda=%.1f$/h $<\\lambda_c(p_L)$" % derived(res, "sel_lam_e")),
        ("4. staff or rest",
         "$k>\\lambda/\\lambda_{\\rm sus}$; $r>1-(\\rho_f/\\alpha_f\\lambda)(1-\\lambda/\\lambda_c)$",
         "$\\lambda_{\\rm sus}=%.2f$/h, $r^*(40)=%.3f$" % (LSUS0, th.cooldown_rest(40.0, PREC0, P))),
        ("5. audit after collapse", "forced re-check floor $a>x_{\\rm tip}=\\lambda/\\lambda_c$",
         "$x_{\\rm tip}$ at the baseline $=%.3f$" % th.x_tipping(LAM0, PREC0, P)),
    ]
    rows = ["%s & %s & %s%s" % (a, b, c, BR) for a, b, c in rules]
    write(os.path.join(TABDIR, "tab_rules.tex"),
          _tab("p{2.3cm}p{6.6cm}p{4.0cm}", "decision & closed-form rule & value at the baseline",
               rows, "The closed-form decision rules.", "tab:rules", size="\\footnotesize"))


def tex_sources() -> str:
    parts = []
    maintex = os.path.join(LATEX, "main.tex")
    if os.path.exists(maintex):
        parts.append(open(maintex).read())
    if os.path.isdir(TABDIR):
        for fn in sorted(os.listdir(TABDIR)):
            if fn.endswith(".tex"):
                parts.append(open(os.path.join(TABDIR, fn)).read())
    return "\n".join(parts)


def main():
    res = load()
    M = build_macros(res)
    used = set(re.findall(r"\\([A-Za-z]+)", tex_sources()))
    unused = [c[0] for c in M.claims if c[0] not in used]
    if unused:
        print("note: %d emitted macros are not used: %s" % (len(unused), ", ".join(unused)))
    write(os.path.join(LATEX, "macros.tex"), "\n".join(M.lines) + "\n")
    with open(CLAIMS, "w") as f:
        json.dump(M.claims, f)
    build_tables(res)
    print("wrote %d macros, %d tables" % (
        len(M.lines), len([f for f in os.listdir(TABDIR) if f.endswith(".tex")])))


if __name__ == "__main__":
    main()
