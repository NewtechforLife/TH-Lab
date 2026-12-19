"""Generate LaTeX macros, tables and the macro-claim map for Study 18.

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
RESULTS = os.path.join(ROOT, "results", "cascade_results.json")
VERIF = os.path.join(ROOT, "results", "theory_verification.json")
BIBV = os.path.join(ROOT, "results", "bib_verification.json")
CLAIMS = os.path.join(ROOT, "results", "macro_claims.json")

P = th.BASE
BR = " \\\\"

FIG_NAMES = ("fig1_fold.png", "fig2_resonance.png", "fig3_cascade.png", "fig4_frontier.png")


def load(path: str) -> Dict:
    with open(path) as f:
        return json.load(f)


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


def _inputs(maintex: str, kind: str) -> List[str]:
    if kind == "tables":
        return sorted(set(re.findall(r"\\input\{tables/([A-Za-z0-9_]+)\}", maintex)))
    return sorted(set(re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{figures/([A-Za-z0-9_.]+)\}", maintex)))


def _storm_meas(c: Dict) -> int:
    """Measured storm indicator: load above the saturation point x_q, or runaway."""
    x = _meas(c, "main")
    if math.isfinite(x):
        return int(x > th.x_q(_P_of(c)))
    run = _meas(c, "runaway")
    if not math.isfinite(run):
        run = _meas(c, "collapsed")
    return int(run >= 0.5)


GIANT_CUT = 0.08


def _giant_meas(c: Dict) -> int:
    return int(_meas(c, "main") > GIANT_CUT)


def _meas(c: Dict, key: str) -> float:
    d = c["meas"].get(key)
    if d is None or d.get("mean") is None:
        return float("nan")
    return float(d["mean"])


def _dev_table(res) -> Dict:
    """Largest |measured mean - closed-form prediction| by family and event agreement."""
    out = {"fold": 0.0, "res": 0.0, "break": 0.0, "cool_b": 0.0, "cool_p": 0.0,
           "bulk": 0.0, "perc": 0.0, "target": 0.0, "agree": 0, "total": 0,
           "fold_worst": "", "res_worst": "", "perc_worst": ""}
    for cid, c in sorted(res["conditions"].items()):
        g, t, m = c["group"], c["theory"], c["meas"]
        base = g.split("_", 1)[1] if "_" in g else g
        if base in ("fold", "fold_r", "fold_alpha", "cap"):
            x = _meas(c, "main")
            xp = t.get("x_pred")
            if xp is not None and math.isfinite(x) and math.isfinite(xp):
                d = abs(x - xp)
                if d > out["fold"]:
                    out["fold"], out["fold_worst"] = d, cid
            storm_m = _storm_meas(c)
            out["total"] += 1
            out["agree"] += int(storm_m == int(t["storm"]))
            if math.isfinite(x):
                out["total"] += 1
                out["agree"] += int(int(x > 1.0) == int(t["over"]))
        elif base in ("res_drift", "res_k", "res_fresh", "res_unif"):
            x = _meas(c, "main")
            d = abs(x - t["peak"])
            if d > out["res"]:
                out["res"], out["res_worst"] = d, cid
            n = c["hyper"]["params"]["n_cohort"]
            cap = c["hyper"]["params"]["cap"]
            out["total"] += 1
            out["agree"] += int(int(n * x > cap) == int(t["over"]))
        elif base == "breaker_k":
            d = max(abs(_meas(c, "main") - t["alpha"]), abs(_meas(c, "miss") - t["miss"]))
            out["break"] = max(out["break"], d)
        elif base == "cooldown":
            out["cool_b"] = max(out["cool_b"], abs(_meas(c, "main") - t["blocked"]))
            out["cool_p"] = max(out["cool_p"], abs(_meas(c, "probes") - t["probes"]))
        elif base == "bulk":
            out["bulk"] = max(out["bulk"], abs(_meas(c, "main") - t["pfail"]))
        elif base in ("perc_theta", "perc_kappa"):
            if int(t["giant_flag"]) == 1 and c["env"] == "graph":
                d = abs(_meas(c, "main") - t["giant"])
                if d > out["perc"]:
                    out["perc"], out["perc_worst"] = d, cid
            out["total"] += 1
            out["agree"] += int(_giant_meas(c) == int(t["giant_flag"]))
        elif base == "perc_target":
            out["target"] = max(out["target"], abs(_meas(c, "branch") - t["branch_raw"]))
            out["total"] += 1
            out["agree"] += int(_giant_meas(c) == int(t["giant_flag"]))
    return out


def derived(res, verif, bib, key: str) -> float:
    pv = th.principal_values(P)
    d = _dev_table(res)
    maintex_path = os.path.join(LATEX, "main.tex")
    maintex = open(maintex_path).read() if os.path.exists(maintex_path) else ""
    tabs = _inputs(maintex, "tables")
    figs = _inputs(maintex, "figures")
    const = res["meta"]["constants"]["CONSTANTS"]
    table = {
        "n_cond": float(res["meta"]["n_conditions"]),
        "n_seeds": float(res["meta"]["seeds"]),
        "n_boot": float(res["meta"]["B_boot"]),
        "n_tests": float(_n_tests()),
        "n_groups": float(verif["_summary"]["n_groups"]),
        "n_checks": float(verif["_summary"]["n_checks"]),
        "n_cond_a": float(sum(1 for c in res["conditions"].values() if c["env"] == "agg")),
        "n_cond_b": float(sum(1 for c in res["conditions"].values() if c["env"] == "graph")),
        "n_figs": float(len(figs)),
        "n_tabs": float(len(tabs)),
        "c_agg": float(const["C_AGG"]),
        "k_iter": float(const["K_ITER"]),
        "slots_a": float(const["SLOTS_A"]),
        "slots_b": float(const["SLOTS_B"]),
        "n_ag": float(const["N_AG"]),
        "n_g": float(const["N_G"]),
        "m_ag": float(const["M_AG"]),
        "dev_fold": d["fold"],
        "dev_res": d["res"],
        "dev_break": d["break"],
        "dev_cool_b": d["cool_b"],
        "dev_cool_p": d["cool_p"],
        "dev_bulk": d["bulk"],
        "dev_perc": d["perc"],
        "dev_target": d["target"],
        "ev_agree": float(d["agree"]),
        "ev_total": float(d["total"]),
        "bib_entries": float(bib.get("n_entries", 0)),
        "bib_matched": float(bib.get("n_matched", 0)),
        "bib_arxiv": float(bib.get("n_arxiv", 0)),
        "bib_doi": float(bib.get("n_doi", 0)),
        "bib_cited": float(bib.get("n_cited", 0)),
    }
    # every principal closed-form value
    for k, v in pv.items():
        table["pv_" + k] = float(v)
    # the low-branch load with cap 2 at rho = 0.89 (replaces the saturated value of pv)
    table["pv_x_sat_R2"] = float(th.stable_root_cap(P.with_(rho=0.89), 0.89, 2))
    # extra threshold values at representative sweep points
    table["thr_R2"] = th.threshold_load(2, P)
    table["thr_R3"] = th.threshold_load(3, P)
    table["thr_R4"] = th.threshold_load(4, P)
    table["thr_R8"] = th.threshold_load(8, P)
    table["fold_R3_unsat"] = th.fold_load_capped(3, P)
    table["fold_R2_unsat"] = th.fold_load_capped(2, P)
    table["x_sat_089"] = th.saturation_load(P.with_(rho=0.89), 0.89, 4)
    table["x_sat_088"] = th.saturation_load(P.with_(rho=0.88))
    table["x_sat_093"] = th.saturation_load(P.with_(rho=0.93))
    table["x_sat_100"] = th.saturation_load(P.with_(rho=1.0))
    table["fold_r_id"] = th.threshold_load(0, P.with_(rho=0.80, r=1.0))
    table["x_r078"] = th.stable_root(P.with_(rho=0.80, r=0.78))
    table["thr_r078"] = th.threshold_load(0, P.with_(rho=0.80, r=0.78))
    table["x_r085"] = th.stable_root(P.with_(rho=0.80, r=0.85))
    table["x_r09"] = th.stable_root(P.with_(rho=0.80, r=0.90))
    table["x_alpha3"] = th.saturation_load(P.with_(rho=0.83, alpha=3.0), 0.83)
    table["thr_alpha3"] = th.threshold_load(0, P.with_(rho=0.83, alpha=3.0))
    table["thr_alpha2"] = th.threshold_load(0, P.with_(rho=0.83))
    table["k0_next_branch"] = th.targeted_branching(P, int(pv["k0_star"]) + 1)
    table["theta_c_asym"] = 1.0 - 1.0 / (P.p_edge * P.kappa)
    table["target_saving"] = th.theta_c(P) - th.targeted_coverage(P)
    table["target_saving_pct"] = 100.0 * (th.theta_c(P) - th.targeted_coverage(P)) / th.theta_c(P)
    table["cooldown_loss_c1"] = th.cooldown_loss(1.0, P)
    table["cooldown_loss_c05"] = th.cooldown_loss(0.5, P)
    table["bulk_loss_b1"] = th.bulkhead_loss(1, P)
    table["bulk_loss_bint"] = th.bulkhead_loss(int(pv["B_int"]), P)
    table["bulk_gain_pct"] = 100.0 * (th.bulkhead_loss(1, P) - th.bulkhead_loss(int(pv["B_int"]), P)) / th.bulkhead_loss(1, P)
    table["kstar_risk_prev"] = th.risk(int(pv["k_star"]) - 1, P)
    table["kstar_risk_next"] = th.risk(int(pv["k_star"]) + 1, P)
    table["alpha_false_prev"] = th.alpha_false(int(pv["k_star"]) - 1, P)
    table["beta_miss_next"] = th.beta_miss(int(pv["k_star"]) + 1, P)
    table["drift_ratio"] = pv["dephase_fixed"] / pv["dephase_fresh"]
    table["drift_crit_ratio"] = pv["drift_crit_fixed"] / pv["drift_crit_fresh"]
    table["rc_rho08"] = th.r_critical(P.with_(rho=0.80))
    table["theta_targeted_next"] = th.targeted_coverage(P, int(pv["k0_star"]) + 1)
    subcrit = [_meas(c, "main") for c in res["conditions"].values()
               if c["group"] in ("b_perc_theta", "b_perc_kappa")
               and int(c["theory"]["giant_flag"]) == 0 and math.isfinite(_meas(c, "main"))]
    table["subcrit_max"] = max(subcrit) if subcrit else 0.0
    # verification residuals
    vmap = {"err_fold_fp": "fold_fixed_point", "err_fold_thr": "fold_thresholds",
            "err_fold_sat": "fold_saturation", "err_res_peaks": "resonance_peaks",
            "err_res_deph": "resonance_dephase", "err_perc": "percolation_threshold",
            "err_target": "targeted_placement", "err_breaker": "breaker_threshold",
            "err_cooldown": "breaker_cooldown", "err_cap": "retry_cap",
            "err_bulk": "bulkhead", "err_frontier": "frontier_convexity",
            "mc_z": "monte_carlo_spot"}
    if key in vmap:
        return float(verif["groups"][vmap[key]]["max_err"])
    if key == "worst_error":
        return max(float(verif["groups"][g]["max_err"]) for g in verif["groups"]
                   if g != "monte_carlo_spot")
    if "pv_" + key in table:
        return table["pv_" + key]
    if key not in table:
        raise KeyError(key)
    return table[key]


class MacroSet:
    def __init__(self):
        self.claims: List[list] = []
        self._seen = set()

    def add(self, name: str, spec: str, fmt: str) -> None:
        if name in self._seen:
            raise ValueError("duplicate macro %s" % name)
        if not name.isalpha():
            raise ValueError("macro name %s is not letters-only" % name)
        self._seen.add(name)
        self.claims.append([name, spec, fmt])


def fmt_val(v, fmt: str) -> str:
    if isinstance(v, bool):
        return "yes" if v else "no"
    if fmt == "s":
        return str(v)
    v = float(v)
    if fmt == "d":
        return "%d" % int(round(v))
    if fmt.startswith("f"):
        nd = int(fmt[1:])
        return ("%." + str(nd) + "f") % v
    if fmt.startswith("pct"):
        nd = int(fmt[3:])
        return ("%." + str(nd) + "f") % (100.0 * v)
    if fmt.startswith("e"):
        nd = int(fmt[1:])
        return ("%." + str(nd) + "e") % v
    raise ValueError(fmt)


def resolve_key(res, verif, bib, spec: str) -> float:
    parts = spec.split(":")
    if parts[0] == "derived":
        return derived(res, verif, bib, parts[1])
    if parts[0] == "verif":
        return float(verif["groups"][parts[1]][parts[2]])
    if parts[0] == "bib":
        return float(bib.get(parts[1], 0))
    if parts[0] == "cond":
        cid, field = parts[1], parts[2]
        node = res["conditions"][cid]["meas"][field]
        for p in parts[3:]:
            node = node[p]
        return float(node)
    raise KeyError(spec)


def build_macros(res, verif, bib) -> MacroSet:
    M = MacroSet()
    # parameters of the baseline
    for name, attr, fmt in (
            ("CasAlpha", "alpha", "f1"), ("CasQZero", "q0", "f2"), ("CasR", "r", "f2"),
            ("CasRho", "rho", "f2"), ("CasNCoh", "n_cohort", "d"), ("CasCap", "cap", "d"),
            ("CasDrift", "drift", "f2"), ("CasJit", "jitter", "d"), ("CasWave", "wave", "d"),
            ("CasKappa", "kappa", "f1"), ("CasPEdge", "p_edge", "f2"), ("CasTheta", "theta", "f2"),
            ("CasNu", "nu", "f2"), ("CasGamma", "gamma", "f1"), ("CasW", "W", "d"),
            ("CasF", "F_cost", "f1"), ("CasH", "H_cost", "f1"), ("CasB", "b", "f2"),
            ("CasV", "v_val", "f1"), ("CasCp", "c_p", "f1"), ("CasRcap", "R_cap", "d"),
            ("CasQdom", "q_dom", "f2"), ("CasCB", "c_B", "f1"), ("CasHB", "H_b", "d"),
            ("CasQcom", "q_common", "f2"), ("CasKtrip", "k_trip", "d")):
        M.add(name, "param:" + attr, fmt)
    for name, key, fmt in (
            ("CasU", "u", "f3"), ("CasRhoC", "rho_c", "f4"), ("CasXStar", "x_star", "f4"),
            ("CasAmpFold", "amp_fold", "f2"), ("CasRhoCeil", "rho_ceiling", "f2"),
            ("CasUTri", "u_tricritical", "f4"), ("CasUMin", "u_min", "f4"),
            ("CasUCRho", "u_c_rho", "f4"), ("CasRCRho", "r_c_rho", "f3"),
            ("CasRCRhoEight", "rc_rho08", "f4"),
            ("CasXStable", "x_stable", "f4"), ("CasXq", "x_q", "f2"), ("CasRhoSat", "rho_sat", "f2"),
            ("CasDephFix", "dephase_fixed", "f4"), ("CasDephFresh", "dephase_fresh", "f4"),
            ("CasPeakFix", "peak_fixed", "f1"), ("CasPeakFresh", "peak_fresh", "f1"),
            ("CasDriftCritFix", "drift_crit_fixed", "f4"), ("CasDriftCritFresh", "drift_crit_fresh", "f4"),
            ("CasWavePeak", "wave_peak", "f4"), ("CasWavePone", "wave_p1", "f4"),
            ("CasWaveClt", "wave_clt", "f4"), ("CasJcWave", "J_c_wave1", "d"),
            ("CasJcClt", "J_c_clt", "d"),
            ("CasLam", "lam_rep", "f2"), ("CasThetaC", "theta_c", "f4"), ("CasGiant", "giant", "f4"),
            ("CasLev", "leverage", "f4"), ("CasKzero", "k0_star", "d"),
            ("CasThetaTgt", "theta_targeted", "f4"), ("CasThetaTgtNext", "theta_targeted_next", "f4"),
            ("CasBranchTgt", "branching_targeted", "f4"),
            ("CasMuZero", "mu0", "f2"), ("CasMuOne", "mu1", "f2"), ("CasKStar", "k_star", "d"),
            ("CasAlfStar", "alpha_false", "f4"), ("CasBetStar", "beta_miss", "f4"),
            ("CasRiskStar", "risk", "f4"), ("CasLRStar", "LR_kstar", "f4"),
            ("CasCOpt", "c_opt", "f4"), ("CasTOpt", "T_opt", "f4"), ("CasLossOpt", "cooldown_loss", "f4"),
            ("CasFoldRtwo", "fold_R2", "f4"), ("CasFoldRthree", "fold_R3", "f4"),
            ("CasFoldRtwoU", "fold_R2_uncapped", "f4"),
            ("CasRatioRtwo", "fold_R2_ratio", "f4"), ("CasRatioRthree", "fold_R3_ratio", "f4"),
            ("CasXsatRtwo", "x_sat_R2", "f4"),
            ("CasBstar", "B_star", "f4"), ("CasBint", "B_int", "d"), ("CasBulkLoss", "bulk_loss", "f4"),
            ("CasBulkPfail", "bulk_pfail", "f4"), ("CasBulkPfailOne", "bulk_pfail_1", "f4"),
            ("CasBulkNoComB", "bulk_no_common_B", "f4"),
            ("CasThrRthree", "thr_R3", "f4"),
            ("CasThrRfour", "thr_R4", "f4"), ("CasThrReight", "thr_R8", "f4"),
            ("CasFoldRthreeUnsat", "fold_R3_unsat", "f4"),
            ("CasXsatRfour", "x_sat_089", "f4"), ("CasXsatPhiEight", "x_sat_088", "f4"),
            ("CasXsatNineThree", "x_sat_093", "f4"), ("CasXsatOne", "x_sat_100", "f4"),
            ("CasThrRone", "fold_r_id", "f4"), ("CasXRsevenEight", "x_r078", "f4"), ("CasThrRsevenEight", "thr_r078", "f4"),
            ("CasXRzeroEightFive", "x_r085", "f4"), ("CasXRzeroNine", "x_r09", "f4"),
            ("CasXAlphaThree", "x_alpha3", "f4"), ("CasThrAlphaThree", "thr_alpha3", "f4"),
            ("CasThrAlphaTwo", "thr_alpha2", "f4"),
            ("CasKzeroNext", "k0_next_branch", "f4"), ("CasThetaCAsym", "theta_c_asym", "f4"),
            ("CasTargetSaving", "target_saving", "f4"), ("CasTargetSavingPct", "target_saving_pct", "f1"),
            ("CasCoolLossOne", "cooldown_loss_c1", "f4"), ("CasCoolLossHalf", "cooldown_loss_c05", "f4"),
            ("CasBulkLossOne", "bulk_loss_b1", "f4"), ("CasBulkLossOpt", "bulk_loss_bint", "f4"),
            ("CasBulkGainPct", "bulk_gain_pct", "f1"),
            ("CasRiskPrev", "kstar_risk_prev", "f4"), ("CasRiskNext", "kstar_risk_next", "f4"),
            ("CasAlfPrev", "alpha_false_prev", "f4"), ("CasBetNext", "beta_miss_next", "f4"),
            ("CasDriftRatio", "drift_ratio", "f4"), ("CasDriftCritRatio", "drift_crit_ratio", "f4"),
            ("CasSubcritMax", "subcrit_max", "pct1"),
            ("CasNumCond", "n_cond", "d"), ("CasNumSeeds", "n_seeds", "d"), ("CasNumBoot", "n_boot", "d"),
            ("CasNumTests", "n_tests", "d"), ("CasNumGroups", "n_groups", "d"), ("CasNumChecks", "n_checks", "d"),
            ("CasNumCondA", "n_cond_a", "d"), ("CasNumCondB", "n_cond_b", "d"),
            ("CasNumFigs", "n_figs", "d"), ("CasNumTabs", "n_tabs", "d"),
            ("CasCAgg", "c_agg", "d"), ("CasKIter", "k_iter", "d"), ("CasSlotsA", "slots_a", "d"),
            ("CasSlotsB", "slots_b", "d"), ("CasNAg", "n_ag", "d"), ("CasNG", "n_g", "d"),
            ("CasMAg", "m_ag", "d"),
            ("CasDevFold", "dev_fold", "f4"), ("CasDevRes", "dev_res", "f4"),
            ("CasDevBreak", "dev_break", "f4"), ("CasDevCoolB", "dev_cool_b", "f4"),
            ("CasDevCoolP", "dev_cool_p", "f4"), ("CasDevBulk", "dev_bulk", "f4"),
            ("CasDevPerc", "dev_perc", "f4"), ("CasDevTarget", "dev_target", "f4"),
            ("CasEvAgree", "ev_agree", "d"), ("CasEvTotal", "ev_total", "d"),
            ("CasErrFoldFP", "err_fold_fp", "e1"), ("CasErrFoldThr", "err_fold_thr", "e1"),
            ("CasErrFoldSat", "err_fold_sat", "e1"), ("CasErrResPeaks", "err_res_peaks", "e1"),
            ("CasErrResDeph", "err_res_deph", "e1"), ("CasErrPerc", "err_perc", "e1"),
            ("CasErrTarget", "err_target", "e1"), ("CasErrBreaker", "err_breaker", "e1"),
            ("CasErrCooldown", "err_cooldown", "e1"), ("CasErrCap", "err_cap", "e1"),
            ("CasErrBulk", "err_bulk", "e1"), ("CasErrFrontier", "err_frontier", "e1"),
            ("CasMcZ", "mc_z", "f3"), ("CasWorstErr", "worst_error", "e1"),
            ("CasNumBib", "bib_entries", "d"), ("CasNumBibOk", "bib_matched", "d"),
            ("CasNumArxiv", "bib_arxiv", "d"), ("CasNumDoi", "bib_doi", "d"),
            ("CasNumCited", "bib_cited", "d")):
        M.add(name, "derived:" + key, fmt)
    return M


def _tab(cols, header, rows, caption, label, size="\\small", wide=False):
    env = "table*" if wide else "table"
    return ("\\begin{" + env + "}[htbp]\n\\centering\n" + size + "\n\\begin{tabular}{" + cols +
            "}\n\\toprule\n" + header + BR + "\n\\midrule\n" + "\n".join(rows) +
            "\n\\bottomrule\n\\end{tabular}\n\\caption{" + caption + "}\\label{" + label +
            "}\n\\end{" + env + "}\n")


def _ci(d, nd=4):
    if d is None or d.get("mean") is None:
        return "---"
    m, lo, hi = d["mean"], d.get("lo"), d.get("hi")
    if lo is None or hi is None:
        return ("%." + str(nd) + "f [---]") % m
    return ("%." + str(nd) + "f [%." + str(nd) + "f, %." + str(nd) + "f]") % (m, lo, hi)


def _f4(x, nd=4):
    if x is None:
        return "---"
    x = float(x)
    if math.isnan(x):
        return "---"
    if math.isinf(x):
        return r"$\infty$"
    return ("%." + str(nd) + "f") % x


def _resid(d, pred, nd=4):
    if d is None or d.get("mean") is None or pred is None:
        return "---"
    return ("%+." + str(nd) + "f") % (d["mean"] - pred)


def _P_of(c) -> th.Params:
    return th.Params(**{k: v for k, v in c["hyper"]["params"].items() if k != "__params__"})


def build_tables(res) -> None:
    os.makedirs(TABDIR, exist_ok=True)
    pv = th.principal_values(P)

    # ---- tab_params -------------------------------------------------------------
    rows = [
        "$\\alpha$ & \\CasAlpha & congestion exponent of $q(x)=q_0 x^{\\alpha}$%s" % BR,
        "$q_0$ & \\CasQZero & failure probability at offered load $x=1$%s" % BR,
        "$r$ & \\CasR & retry probability of a failed attempt%s" % BR,
        "$\\rho$ & \\CasRho & base offered load $N\\lambda/C$%s" % BR,
        "$N$ & \\CasNCoh & agents in the synchronised retry cohort%s" % BR,
        "$C$ & \\CasCap & capacity in requests per slot%s" % BR,
        "$s$ & \\CasDrift & standard deviation of the per-period clock drift (slots)%s" % BR,
        "$J$ & \\CasJit & width of the per-attempt uniform jitter (slots)%s" % BR,
        "$n$ & \\CasWave & retry wave index (cycle)%s" % BR,
        "$\\kappa$ & \\CasKappa & mean degree (branching factor) of the Poisson graph%s" % BR,
        "$p$ & \\CasPEdge & failure transmission probability along an edge%s" % BR,
        "$\\theta$ & \\CasTheta & fraction of edges protected by a breaker%s" % BR,
        "$\\nu$ & \\CasNu & normal failure rate per slot%s" % BR,
        "$\\gamma$ & \\CasGamma & incident failure-rate multiplier%s" % BR,
        "$W$ & \\CasW & detector window length (slots)%s" % BR,
        "$F$ & \\CasF & cost of one false trip%s" % BR,
        "$H$ & \\CasH & harm of one missed incident%s" % BR,
        "$b$ & \\CasB & incident recovery rate per slot%s" % BR,
        "$v$ & \\CasV & value of service per slot%s" % BR,
        "$c_p$ & \\CasCp & cost of one probe against a sick dependency%s" % BR,
        "$q$ & \\CasQdom & single-domain failure probability per epoch%s" % BR,
        "$c_B$ & \\CasCB & cost per failure domain per epoch%s" % BR,
        "$H_b$ & \\CasHB & harm when every failure domain fails%s" % BR,
        "$q_c$ & \\CasQcom & common-mode failure probability%s" % BR,
    ]
    with open(os.path.join(TABDIR, "tab_params.tex"), "w") as f:
        f.write(_tab("lrl", "parameter & value & meaning", rows,
                     "Baseline parameters of the retry-storm, resonance, cascade and "
                     "circuit-breaker model (all dimensionless). The sweep values of each "
                     "section vary one parameter at a time around this baseline.",
                     "tab:params"))

    # ---- tab_thresholds -----------------------------------------------------------
    rows = [
        "retry intensity $u$ & $r q_0$ & \\CasU%s" % BR,
        "fold load $\\rho_c$ (Prop.~\\ref{prop:fold}) & $\\frac{\\alpha}{\\alpha+1}\\left((\\alpha+1)u\\right)^{-1/\\alpha}$ & \\CasRhoC%s" % BR,
        "fold position $x^\\star$ & $\\left((\\alpha+1)u\\right)^{-1/\\alpha}$ & \\CasXStar%s" % BR,
        "amplification at fold & $(\\alpha+1)/\\alpha$ & \\CasAmpFold%s" % BR,
        "capacity ceiling $\\rho_{\\rm ceil}$ & $1-u$ & \\CasRhoCeil%s" % BR,
        "tricritical $u_{\\rm tc}$ & $1/(\\alpha+1)$ & \\CasUTri%s" % BR,
        "fold reachable iff $u>$ & $\\alpha^{\\alpha}/(\\alpha+1)^{\\alpha+1}$ & \\CasUMin%s" % BR,
        "$u_c(\\rho)$ at $\\rho=$\\CasRho & $\\alpha^{\\alpha}/\\left((\\alpha+1)^{\\alpha+1}\\rho^{\\alpha}\\right)$ & \\CasUCRho%s" % BR,
        "$r_c(\\rho)$ at $\\rho=$\\CasRho & $u_c/q_0$ & \\CasRCRho%s" % BR,
        "stable load $x_-(\\rho)$ & root of $\\rho=x-u x^{\\alpha+1}$ & \\CasXStable%s" % BR,
        "saturation load $x_q$ & $q_0^{-1/\\alpha}$ & \\CasXq%s" % BR,
        "saturation boundary $\\rho_{\\rm sat}$ & $(1-r)q_0^{-1/\\alpha}$ & \\CasRhoSat%s" % BR,
        "resonance peak, fixed drift & $\\mathrm{erf}\\!\\left(\\frac{1}{2\\sqrt2\\,k s}\\right)$ & \\CasDephFix%s" % BR,
        "resonance peak, fresh jitter & $\\mathrm{erf}\\!\\left(\\frac{1}{2\\sqrt{2k}\\,s}\\right)$ & \\CasDephFresh%s" % BR,
        "critical drift, fixed & $\\left(2k\\sqrt2\\,\\mathrm{erf}^{-1}(C/N)\\right)^{-1}$ & \\CasDriftCritFix%s" % BR,
        "critical drift, fresh & $\\left(2\\sqrt{2k}\\,\\mathrm{erf}^{-1}(C/N)\\right)^{-1}$ & \\CasDriftCritFresh%s" % BR,
        "wave-$n$ peak $p_n(J)$ & $P\\!\\left(\\sum_{i\\le n}U_i=\\lfloor nJ/2\\rfloor\\right)$ & \\CasWavePeak%s" % BR,
        "wave-1 peak & $1/(J+1)$ & \\CasWavePone%s" % BR,
        "local-CLT peak & $\\sqrt{6/(\\pi n J(J+2))}$ & \\CasWaveClt%s" % BR,
        "critical jitter $J_c$ (wave 1) & $\\lceil N/C\\rceil-1$ & \\CasJcWave%s" % BR,
        "reproduction $\\lambda$ & $\\kappa p(1-\\theta)$ & \\CasLam%s" % BR,
        "critical coverage $\\theta_c$ & $\\max\\{0,\\,1-1/(p\\kappa)\\}$ & \\CasThetaC%s" % BR,
        "giant fraction $S$ & $1+W_0(-\\lambda e^{-\\lambda})/\\lambda$ & \\CasGiant%s" % BR,
        "cascade leverage & $p\\kappa S(1-S)/(1-\\lambda(1-S))$ & \\CasLev%s" % BR,
        "targeted cutoff $k_0^\\star$ & $\\max\\{k_0: p\\kappa\\,P(\\mathrm{Pois}(\\kappa)\\le k_0-3)\\le1\\}$ & \\CasKzero%s" % BR,
        "targeted coverage & $P(K\\ge k_0^\\star)$ & \\CasThetaTgt%s" % BR,
        "targeted branching & $p\\kappa\\,P(\\mathrm{Pois}(\\kappa)\\le k_0^\\star-3)$ & \\CasBranchTgt%s" % BR,
        "$\\mu_0,\\mu_1$ & $\\nu W,\\ \\gamma\\nu W$ & \\CasMuZero, \\CasMuOne%s" % BR,
        "Bayes threshold $k^\\star$ & $\\lceil(\\ln(F/H)+(\\gamma-1)\\mu_0)/\\ln\\gamma\\rceil$ & \\CasKStar%s" % BR,
        "false-trip rate $\\alpha_F(k^\\star)$ & $P(\\mathrm{Pois}(\\mu_0)\\ge k^\\star)$ & \\CasAlfStar%s" % BR,
        "miss rate $\\beta(k^\\star)$ & $P(\\mathrm{Pois}(\\mu_1)<k^\\star)$ & \\CasBetStar%s" % BR,
        "Bayes risk $R(k^\\star)$ & $F\\alpha_F+H\\beta$ & \\CasRiskStar%s" % BR,
        "likelihood ratio $\\Lambda(k^\\star)$ & $\\gamma^{k^\\star}e^{-(\\gamma-1)\\mu_0}$ & \\CasLRStar%s" % BR,
        "cooldown rate $c^\\star$ & $\\sqrt{vb/c_p}$ & \\CasCOpt%s" % BR,
        "mean cooldown $T^\\star$ & $\\sqrt{c_p/(vb)}$ & \\CasTOpt%s" % BR,
        "cooldown loss at $c^\\star$ & $v(1-c)/c+c_pc/b$ & \\CasLossOpt%s" % BR,
        "capped fold load ($R=2$) & $\\max_{x\\le x_q} x/A_2(ux^{\\alpha})$ & \\CasFoldRtwo%s" % BR,
        "capped fold load ($R=3$) & $\\max_{x\\le x_q} x/A_3(ux^{\\alpha})$ & \\CasFoldRthree%s" % BR,
        "bulkhead optimum $B^\\star$ & $\\ln\\!\\left(H_b(1-q_c)\\ln(1/q)/c_B\\right)/\\ln(1/q)$ & \\CasBstar%s" % BR,
        "bulkhead integer optimum & $\\arg\\min_B\\,c_BB+H_b(q_c+(1-q_c)q^B)$ & \\CasBint%s" % BR,
        "bulkhead failure probability & $q_c+(1-q_c)q^{B}$ & \\CasBulkPfail%s" % BR,
    ]
    with open(os.path.join(TABDIR, "tab_thresholds.tex"), "w") as f:
        f.write(_tab("lll", "quantity & closed form & baseline value", rows,
                     "Headline closed-form thresholds at the baseline parameters "
                     "(Table~\\ref{tab:params}); the propositions are numbered as in the "
                     "text. All values are generated macros.", "tab:thresholds",
                     size="\\footnotesize"))

    # ---- tab_fold -----------------------------------------------------------------
    rows = []
    for c in conds(res, "a_fold"):
        Pq = _P_of(c)
        rows.append("%.2f & %.4f & %s & %s & %d / %d%s" % (
            Pq.rho, c["theory"]["x_pred"], _ci(c["meas"]["main"], 4),
            _resid(c["meas"]["main"], c["theory"]["x_pred"]),
            c["theory"]["storm"], _storm_meas(c), BR))
    with open(os.path.join(TABDIR, "tab_fold.tex"), "w") as f:
        f.write(_tab("ccccc",
                     "$\\rho$ & closed form & measured [95\\% CI] & resid. & storm pred./meas.",
                     rows,
                     "Retry-storm fold: base-load sweep (environment A, \\CasNumSeeds{} seeds, "
                     "\\CasSlotsA{} slots of \\CasCAgg{} capacity units each). Below "
                     "$\\rho_c=\\CasRhoC$ the closed form is the stable root $x_-$ of "
                     "$\\rho=x-ux^{\\alpha+1}$; above it the load jumps to the saturated "
                     "equilibrium $x=\\rho/(1-r)$. The storm event is the jump.",
                     "tab:fold"))

    # ---- tab_fold_r ---------------------------------------------------------------
    rows = []
    for c in conds(res, "a_fold_r"):
        Pq = _P_of(c)
        rows.append("%.2f & %s & %s & %s & %s & %d / %d%s" % (
            Pq.r, _f4(c["theory"]["threshold"]), _f4(c["theory"]["x_pred"]), _ci(c["meas"]["main"], 4),
            _resid(c["meas"]["main"], c["theory"]["x_pred"]),
            c["theory"]["storm"], _storm_meas(c), BR))
    with open(os.path.join(TABDIR, "tab_fold_r.tex"), "w") as f:
        f.write(_tab("cccccc",
                     "$r$ & threshold & closed form & measured [95\\% CI] & resid. & storm pred./meas.",
                     rows,
                     "Retry-storm fold: retry-probability sweep at $\\rho=0.80$ (environment A). "
                     "The threshold crosses the base load at $r_c(0.80)=\\CasRCRhoEight$, so the grid "
                     "points up to $r=0.90$ remain on the overloaded low branch ($x=1.0972$ at "
                     "$r=0.90$) and the grid point $r=1.00$ storms.",
                     "tab:fold-r", size="\\footnotesize"))

    # ---- tab_fold_alpha -----------------------------------------------------------
    rows = []
    for c in conds(res, "a_fold_alpha"):
        Pq = _P_of(c)
        rows.append("%.1f & %.4f & %.4f & %s & %s & %d / %d%s" % (
            Pq.alpha, c["theory"]["threshold"], c["theory"]["x_pred"],
            _ci(c["meas"]["main"], 4), _resid(c["meas"]["main"], c["theory"]["x_pred"]),
            c["theory"]["storm"], _storm_meas(c), BR))
    with open(os.path.join(TABDIR, "tab_fold_alpha.tex"), "w") as f:
        f.write(_tab("cccccc",
                     "$\\alpha$ & threshold & closed form & measured [95\\% CI] & resid. & storm pred./meas.",
                     rows,
                     "Retry-storm fold: congestion-exponent sweep at $\\rho=0.83$ (environment A). "
                     "A steeper congestion law lowers the fold load through "
                     "$\\rho_c\\propto((\\alpha+1)u)^{-1/\\alpha}$.",
                     "tab:fold-alpha", size="\\footnotesize"))

    # ---- tab_cap ------------------------------------------------------------------
    rows = []
    for c in conds(res, "a_cap"):
        R = c["hyper"]["R"]
        rows.append("%s & %.4f & %.4f & %s & %s & %d / %d%s" % (
            "unlimited" if R == 0 else str(R), c["theory"]["threshold"], c["theory"]["x_pred"],
            _ci(c["meas"]["main"], 4), _resid(c["meas"]["main"], c["theory"]["x_pred"]),
            c["theory"]["storm"], _storm_meas(c), BR))
    with open(os.path.join(TABDIR, "tab_cap.tex"), "w") as f:
        f.write(_tab("cccccc",
                     "cap $R$ & threshold & closed form & measured [95\\% CI] & resid. & storm pred./meas.",
                     rows,
                     "Retry-cap sweep at $\\rho=0.89$ (environment A). With cap $R$ the "
                     "low-load equilibrium solves $\\rho=x/A_R(ux^{\\alpha})$ and the threshold "
                     "is $\\max_{x\\le x_q}F_R(x)$; above it the load settles at the saturated "
                     "equilibrium $\\rho A_R(r)$. Cap 1 never storms ($x=\\rho$).",
                     "tab:cap", size="\\footnotesize"))

    # ---- tab_res_drift ------------------------------------------------------------
    rows = []
    for c in conds(res, "a_res_drift"):
        s = c["hyper"]["drift"]
        rows.append("%.2f & %.4f & %s & %s & %d / %d%s" % (
            s, c["theory"]["peak"], _ci(c["meas"]["main"], 4),
            _resid(c["meas"]["main"], c["theory"]["peak"]),
            c["theory"]["over"], int(P.n_cohort * _meas(c, "main") > P.cap), BR))
    with open(os.path.join(TABDIR, "tab_res_drift.tex"), "w") as f:
        f.write(_tab("ccccc",
                     "$s$ & closed form & measured [95\\% CI] & resid. & resonance pred./meas.",
                     rows,
                     "Load resonance: clock-drift sweep at cycle $k=3$ (environment A, cohort "
                     "$N=\\CasNCoh$, capacity $C=\\CasCap$). The closed form is the expected "
                     "fraction $\\mathrm{erf}(1/(2\\sqrt2\\,k s))$ of the cohort that fires in the "
                     "nominal slot; resonance means a peak above capacity.",
                     "tab:res-drift", size="\\footnotesize"))

    # ---- tab_res_k ----------------------------------------------------------------
    rk = {c["hyper"]["wave"]: c for c in conds(res, "a_res_k")}
    rf = {c["hyper"]["wave"]: c for c in conds(res, "a_res_fresh")}
    rows = []
    for k in sorted(rk):
        a, b = rk[k], rf[k]
        rows.append("%d & %.4f & %s & %.4f & %s%s" % (
            k, a["theory"]["peak"], _ci(a["meas"]["main"], 4),
            b["theory"]["peak"], _ci(b["meas"]["main"], 4), BR))
    with open(os.path.join(TABDIR, "tab_res_k.tex"), "w") as f:
        f.write(_tab("ccccc",
                     "$k$ & fixed: closed form & fixed: measured & fresh: closed form & fresh: measured",
                     rows,
                     "Load resonance: cycle-index sweep at drift $s=0.30$ (environment A). A "
                     "fixed per-agent clock offset spreads the phase linearly in $k$ (peak "
                     "$\\propto1/k$); fresh i.i.d. jitter each cycle spreads it as $\\sqrt{k}$ "
                     "(peak $\\propto1/\\sqrt{k}$), so a persistent distinct period dephases faster "
                     "than re-randomising every cycle.", "tab:res-k", size="\\footnotesize"))

    # ---- tab_res_unif -------------------------------------------------------------
    rows = []
    for c in conds(res, "a_res_unif"):
        J = c["hyper"]["J"]
        rows.append("%d & %.4f & %.4f & %s & %s & %d / %d%s" % (
            J, c["theory"]["peak"], th.wave_peak_clt(3, J) if J > 0 else 1.0,
            _ci(c["meas"]["main"], 4), _resid(c["meas"]["main"], c["theory"]["peak"]),
            c["theory"]["over"], int(P.n_cohort * _meas(c, "main") > P.cap), BR))
    with open(os.path.join(TABDIR, "tab_res_unif.tex"), "w") as f:
        f.write(_tab("cccccc",
                     "$J$ & exact $p_3(J)$ & CLT & measured [95\\% CI] & resid. & overload pred./meas.",
                     rows,
                     "Load resonance: per-attempt uniform jitter at wave $n=3$ (environment A). "
                     "The exact peak is the inclusion--exclusion probability of the mode "
                     "$\\lfloor nJ/2\\rfloor$; the local-CLT column is "
                     "$\\sqrt{6/(\\pi nJ(J+2))}$ and is shown for comparison only: at $n=3$ it "
                     "overstates the exact peak by about $6$--$9\\%$ for $J\\ge2$ and by $23\\%$ "
                     "for $J=1$.",
                     "tab:res-unif", size="\\footnotesize"))

    # ---- tab_breaker --------------------------------------------------------------
    rows = []
    for c in conds(res, "a_breaker_k"):
        k = c["hyper"]["k"]
        rows.append("%d & %.4f & %.4f & %.4f & %.4f & %.3f%s" % (
            k, c["theory"]["alpha"], _meas(c, "main"), c["theory"]["miss"], _meas(c, "miss"),
            c["theory"]["risk"], BR))
    with open(os.path.join(TABDIR, "tab_breaker.tex"), "w") as f:
        f.write(_tab("cccccc",
                     "$k$ & $\\alpha_F$ closed form & $\\alpha_F$ measured & $\\beta$ closed form & "
                     "$\\beta$ measured & Bayes risk $R(k)$", rows,
                     "Circuit-breaker window threshold (environment A): false-trip rate "
                     "$\\alpha_F(k)$ in normal windows and miss rate $\\beta(k)$ in incident "
                     "windows, against the Poisson tails of $\\mu_0=\\CasMuZero$ and "
                     "$\\mu_1=\\CasMuOne$. The Bayes-optimal threshold is $k^\\star=\\CasKStar$ "
                     "(risk \\CasRiskStar{} against \\CasRiskPrev{} at $k^\\star-1$ and "
                     "\\CasRiskNext{} at $k^\\star+1$).", "tab:breaker", size="\\footnotesize"))

    # ---- tab_cooldown -------------------------------------------------------------
    rows = []
    for c in conds(res, "a_cooldown"):
        cc = c["hyper"]["c"]
        rows.append("%.2f & %.4f & %.4f & %.3f & %.3f & %.3f & %.3f%s" % (
            cc, c["theory"]["blocked"], _meas(c, "main"), c["theory"]["probes"],
            _meas(c, "probes"), c["theory"]["loss"], _meas(c, "loss"), BR))
    with open(os.path.join(TABDIR, "tab_cooldown.tex"), "w") as f:
        f.write(_tab("ccccccc",
                     "$c$ & blocked closed & blocked meas. & probes closed & probes meas. & "
                     "loss closed & loss meas.", rows,
                     "Cooldown probe-rate sweep (environment A): blocked healthy slots per "
                     "incident $(1-c)/c$ and probes per incident $c/b$. The loss "
                     "$v(1-c)/c+c_pc/b$ is minimised at $c^\\star=\\CasCOpt$ "
                     "($T^\\star=\\CasTOpt$ slots, loss \\CasLossOpt).",
                     "tab:cooldown", size="\\footnotesize"))

    # ---- tab_bulk -----------------------------------------------------------------
    rows = []
    for c in conds(res, "a_bulk"):
        Bh = c["hyper"]["B"]
        rows.append("%d & %.4f & %.4f & %.3f & %.3f%s" % (
            Bh, c["theory"]["pfail"], _meas(c, "main"), c["theory"]["loss"], _meas(c, "loss"), BR))
    with open(os.path.join(TABDIR, "tab_bulk.tex"), "w") as f:
        f.write(_tab("ccccc",
                     "$B$ & $P(\\text{all domains fail})$ closed & measured & loss closed & loss measured",
                     rows,
                     "Bulkhead isolation sweep (environment A): probability that every one of "
                     "$B$ independent failure domains fails, $q_c+(1-q_c)q^B$, and the loss "
                     "$c_BB+H_bP$. The integer optimum is $B=\\CasBint$ (continuous "
                     "$B^\\star=\\CasBstar$), where the loss falls by \\CasBulkGainPct\\% against a "
                     "single shared domain (\\CasBulkLossOne{} to \\CasBulkLossOpt).",
                     "tab:bulk", size="\\footnotesize"))

    # ---- tab_perc_theta -----------------------------------------------------------
    rows = []
    for c in conds(res, "b_perc_theta"):
        thv = c["hyper"]["theta"]
        rows.append("%.2f & %.2f & %.4f & %s & %s & %d / %d%s" % (
            thv, c["theory"]["repro"], c["theory"]["giant"], _ci(c["meas"]["main"], 3),
            _resid(c["meas"]["main"], c["theory"]["giant"], 3),
            c["theory"]["giant_flag"], _giant_meas(c), BR))
    with open(os.path.join(TABDIR, "tab_perc_theta.tex"), "w") as f:
        f.write(_tab("cccccc",
                     "$\\theta$ & $\\lambda$ & $S$ closed form & largest component measured "
                     "[95\\% CI] & resid. & giant pred./meas.", rows,
                     "Dependency cascade (environment B, Erdős--Rényi graph, $N_G=\\CasNG$ "
                     "nodes, $\\kappa=\\CasKappa$, $p=\\CasPEdge$): giant component fraction of "
                     "the bond-percolated graph after a fraction $\\theta$ of edges is protected "
                     "($\\lambda=\\kappa p(1-\\theta)$, $\\theta_c=\\CasThetaC$). Subcritical "
                     "graphs still show a finite-size largest component of about 1--2\\% away "
                     "from the threshold and up to \\CasSubcritMax\\% near it ($\\lambda=0.9$).",
                     "tab:perc-theta", size="\\footnotesize"))

    # ---- tab_perc_kappa -----------------------------------------------------------
    rows = []
    for c in conds(res, "b_perc_kappa"):
        Pq = _P_of(c)
        rows.append("%.1f & %.2f & %.4f & %s & %s & %d / %d%s" % (
            Pq.kappa, c["theory"]["repro"], c["theory"]["giant"], _ci(c["meas"]["main"], 3),
            _resid(c["meas"]["main"], c["theory"]["giant"], 3),
            c["theory"]["giant_flag"], _giant_meas(c), BR))
    with open(os.path.join(TABDIR, "tab_perc_kappa.tex"), "w") as f:
        f.write(_tab("cccccc",
                     "$\\kappa$ & $\\lambda$ & $S$ closed form & largest component measured "
                     "[95\\% CI] & resid. & giant pred./meas.", rows,
                     "Dependency cascade: mean-degree sweep without breakers ($\\theta=0$, "
                     "$p=\\CasPEdge$). The threshold is $\\kappa_c=1/p=2$.",
                     "tab:perc-kappa", size="\\footnotesize"))

    # ---- tab_perc_target ----------------------------------------------------------
    rows = []
    for c in conds(res, "b_perc_target"):
        k0 = c["hyper"]["k0"]
        rows.append("%d & %.4f & %.4f & %s & %.4f & %d / %d%s" % (
            k0, c["theory"]["coverage"], c["theory"]["branch_raw"], _ci(c["meas"]["branch"], 3),
            c["theory"]["repro"], c["theory"]["giant_flag"], _giant_meas(c), BR))
    with open(os.path.join(TABDIR, "tab_perc_target.tex"), "w") as f:
        f.write(_tab("ccccccc",
                     "$k_0$ & coverage & branching closed & branching measured [95\\% CI] & "
                     "reproduction & giant pred./meas.", rows,
                     "Degree-targeted breaker placement (environment B, Poisson graph, "
                     "$\\kappa=\\CasKappa$, $p=\\CasPEdge$). Every node of degree $\\ge k_0$ is "
                     "protected; the residual branch factor is "
                     "$\\kappa P(\\mathrm{Pois}(\\kappa)\\le k_0-3)$. Protecting the top "
                     "$\\CasThetaTgt^\\star$? coverage \\CasThetaTgt{} at $k_0^\\star=\\CasKzero$ "
                     "stops the cascade against \\CasThetaC{} for random coverage.",
                     "tab:perc-target", size="\\footnotesize").replace("$\\CasThetaTgt^\\star$? ", ""))

    # ---- tab_abm ----------------------------------------------------------------
    def abm_row(c, pred_key="x_pred", meas_key="main"):
        return "%s & %s & %s & %s & %s%s" % (
            c["id"].replace("_", "\\_"), c["group"].replace("_", "\\_"), _f4(c["theory"][pred_key]),
            _ci(c["meas"][meas_key], 4), _resid(c["meas"][meas_key], c["theory"][pred_key]), BR)

    rows = []
    for g in ("b_fold", "b_fold_r", "b_fold_alpha", "b_cap"):
        for c in conds(res, g):
            rows.append(abm_row(c))
    with open(os.path.join(TABDIR, "tab_abm_fold.tex"), "w") as f:
        f.write(_tab("llccc",
                     "condition & group & closed form & measured [95\\% CI] & resid.", rows,
                     "Environment B (agent-level, one-slot retry pipeline): the fold sweeps of "
                     "environment A repeated on a different code path and random stream. "
                     "Conditions with an infinite closed form are storms that run away.",
                     "tab:abm-fold", size="\\scriptsize", wide=True))

    rows = []
    for g, pk in (("b_res_drift", "peak"), ("b_res_k", "peak"), ("b_res_unif", "peak"),
                  ("b_breaker_k", "alpha"), ("b_cooldown", "blocked"), ("b_bulk", "pfail")):
        for c in conds(res, g):
            rows.append(abm_row(c, pred_key=pk, meas_key="main"))
    with open(os.path.join(TABDIR, "tab_abm_misc.tex"), "w") as f:
        f.write(_tab("llccc",
                     "condition & group & closed form & measured [95\\% CI] & resid.", rows,
                     "Environment B: resonance, breaker threshold, cooldown and bulkhead sweeps "
                     "repeated on the agent/graph code path (breakers for $k$, blocked healthy "
                     "slots for the cooldown, all-domain failure for the bulkhead).",
                     "tab:abm-misc", size="\\scriptsize", wide=True))

    # ---- tab_verif ----------------------------------------------------------------
    verif = load(VERIF)
    rows = []
    for g, dd in verif["groups"].items():
        rows.append("%s & %d & %.2e%s" % (g.replace("_", "\\_"), int(dd["n"]),
                                          float(dd["max_err"]), BR))
    with open(os.path.join(TABDIR, "tab_verif.tex"), "w") as f:
        f.write(_tab("lcc", "verification group & checks & max residual", rows,
                     "Independent-route numerical verification of every closed form "
                     "($\\texttt{src/verify\\_theory.py}$). Each group re-derives its claim by a "
                     "route that does not call the closed form under test: fixed-point "
                     "iteration, bisection on the derivative, brute-force convolution, "
                     "quadrature, exhaustive threshold search, direct Poisson sums, dense grid "
                     "and golden-section search, and a Monte-Carlo spot check (its residual is "
                     "in units of 100 standard errors).", "tab:verif", size="\\footnotesize"))


def tex_sources(exclude=("macros.tex",)) -> str:
    parts = []
    for dp, _dns, fns in os.walk(LATEX):
        for fn in sorted(fns):
            if fn.endswith(".tex") and fn not in exclude:
                with open(os.path.join(dp, fn)) as f:
                    parts.append(f.read())
    return "\n".join(parts)


def main() -> None:
    res = load(RESULTS)
    verif = load(VERIF)
    bib = load(BIBV) if os.path.exists(BIBV) else {}
    M = build_macros(res, verif, bib)
    vals = {}
    for name, spec, fmt in M.claims:
        if spec.startswith("param:"):
            vals[name] = fmt_val(getattr(P, spec.split("param:", 1)[1]), fmt)
        else:
            vals[name] = fmt_val(resolve_key(res, verif, bib, spec), fmt)
    lines = ["% generated by src/build_tables.py — do not edit"] + [
        "\\newcommand{\\%s}{%s}" % (n, vals[n]) for n, _s, _f in M.claims]
    with open(os.path.join(LATEX, "macros.tex"), "w") as f:
        f.write("\n".join(lines) + "\n")
    with open(CLAIMS, "w") as f:
        json.dump(M.claims, f, indent=1)
    build_tables(res)
    print("wrote %d macros and %d tables" % (len(M.claims), len(os.listdir(TABDIR))))


if __name__ == "__main__":
    main()
