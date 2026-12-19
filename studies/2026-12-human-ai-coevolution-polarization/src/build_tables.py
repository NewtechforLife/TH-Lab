"""Generate LaTeX macros, tables and the macro-claim map for Study 16.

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
RESULTS = os.path.join(ROOT, "results", "hac_results.json")
VERIF = os.path.join(ROOT, "results", "theory_verification.json")
BIBV = os.path.join(ROOT, "results", "bib_verification.json")
CLAIMS = os.path.join(ROOT, "results", "macro_claims.json")

P = th.BASE
BR = " \\\\"

FIG_NAMES = ("fig1_pitchfork.png", "fig2_hysteresis.png", "fig3_thresholds.png",
             "fig4_escape.png", "fig5_kkt.png", "fig6_validation.png")
TABLE_NAMES = ("tab_params", "tab_pitch", "tab_sub", "tab_tricrit", "tab_escape",
               "tab_int", "tab_combo", "tab_kkt", "tab_abm", "tab_verif")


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


def _station(res) -> List[Dict]:
    return [c for c in res["conditions"].values()
            if "m_pred" in c["theory"] and "m_abs" in c["meas"]]


def _devs(res) -> Dict[str, float]:
    out = {"locked_max": 0.0, "neutral_max": 0.0, "all_max": 0.0,
           "locked_mf": 0.0, "locked_abm": 0.0}
    for c in _station(res):
        t = float(c["theory"]["m_pred"])
        m = float(c["meas"]["m_abs"]["mean"])
        d = abs(m - t)
        out["all_max"] = max(out["all_max"], d)
        if t >= 0.05:
            out["locked_max"] = max(out["locked_max"], d)
            if c["env"] == "meanfield":
                out["locked_mf"] = max(out["locked_mf"], d)
            else:
                out["locked_abm"] = max(out["locked_abm"], d)
        else:
            out["neutral_max"] = max(out["neutral_max"], d)
    return out


def _ci_stats(res):
    """Bootstrap-interval coverage of the deterministic closed form, split by branch."""
    out = {"locked_cover": 0, "locked_total": 0, "zero_total": 0, "zero_cover": 0,
           "all_cover": 0, "all_total": 0}
    for c in _station(res):
        t = float(c["theory"]["m_pred"])
        lo, hi = c["meas"]["m_abs"]["lo"], c["meas"]["m_abs"]["hi"]
        ok = lo <= t <= hi
        out["all_total"] += 1
        out["all_cover"] += int(ok)
        if t > 0.05:
            out["locked_total"] += 1
            out["locked_cover"] += int(ok)
        elif t == 0.0:
            out["zero_total"] += 1
            out["zero_cover"] += int(ok)
    return out


def _bias_stats(res):
    """Sign-consistent residual and noise floor, per environment (LESSONS L-88)."""
    out = {}
    for env in ("meanfield", "abm"):
        rs = [c["meas"]["m_abs"]["mean"] - float(c["theory"]["m_pred"])
              for c in _station(res) if c["env"] == env
              and float(c["theory"]["m_pred"]) > 0.05]
        floors = [c["meas"]["m_abs"]["mean"] for c in _station(res)
                  if c["env"] == env and float(c["theory"]["m_pred"]) == 0.0]
        out[env] = {"mean": sum(rs) / len(rs) if rs else 0.0,
                    "neg_pct": sum(1 for r in rs if r < 0) / len(rs) if rs else 0.0,
                    "n": len(rs),
                    "floor": sum(floors) / len(floors) if floors else 0.0,
                    "floor_max": max(floors) if floors else 0.0,
                    "floor_n": len(floors)}
    return out


def _shock_stats(res):
    tot = bad = 0
    for c in res["conditions"].values():
        if "escaped" not in c["meas"]:
            continue
        tot += 1
        meas = c["meas"]["escaped"]["mean"] > 0.5
        if meas != bool(c["theory"]["escaped"]):
            bad += 1
    return bad, tot


def derived(res, verif, bib, key: str) -> float:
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
        return float(verif["_summary"]["n_checks"])
    if key == "n_cond_mf":
        return float(sum(1 for c in res["conditions"].values() if c["env"] == "meanfield"))
    if key == "n_cond_abm":
        return float(sum(1 for c in res["conditions"].values() if c["env"] == "abm"))
    if key == "n_figs":
        return float(len(FIG_NAMES))
    if key == "n_tabs":
        return float(len(TABLE_NAMES))
    if key == "n_sess":
        return float(res["meta"]["constants"]["CONSTANTS"]["N_SESS"])
    if key == "n_turns_a":
        return float(res["meta"]["constants"]["CONSTANTS"]["N_TURNS_A"])
    if key == "n_turns_b":
        return float(res["meta"]["constants"]["CONSTANTS"]["N_TURNS_B"])
    if key == "n_ag":
        return float(res["meta"]["constants"]["CONSTANTS"]["N_AG"])
    if key == "sigma_a":
        return float(res["meta"]["constants"]["CONSTANTS"]["SIGMA"])
    if key == "sigma_b":
        return float(res["meta"]["constants"]["CONSTANTS"]["SIGMA_AG"])
    if key == "n_sess_total":
        return (float(res["meta"]["constants"]["CONSTANTS"]["N_SESS"])
                * res["meta"]["seeds"] * float(len(conds(res, "a_kkt"))))
    if key == "dev_locked":
        return _devs(res)["locked_max"]
    if key == "dev_neutral":
        return _devs(res)["neutral_max"]
    if key == "dev_all":
        return _devs(res)["all_max"]
    if key == "dev_locked_mf":
        return _devs(res)["locked_mf"]
    if key == "dev_locked_abm":
        return _devs(res)["locked_abm"]
    ci = _ci_stats(res)
    if key == "ci_locked_cover":
        return float(ci["locked_cover"])
    if key == "ci_locked_total":
        return float(ci["locked_total"])
    if key == "ci_locked_pct":
        return ci["locked_cover"] / ci["locked_total"]
    if key == "ci_zero_total":
        return float(ci["zero_total"])
    if key == "ci_zero_cover":
        return float(ci["zero_cover"])
    if key == "ci_all_total":
        return float(ci["all_total"])
    bias = _bias_stats(res)
    if key == "bias_mf":
        return bias["meanfield"]["mean"]
    if key == "bias_abm":
        return bias["abm"]["mean"]
    if key == "bias_mf_neg_pct":
        return bias["meanfield"]["neg_pct"]
    if key == "bias_abm_neg_pct":
        return bias["abm"]["neg_pct"]
    if key == "floor_mf":
        return bias["meanfield"]["floor"]
    if key == "floor_abm":
        return bias["abm"]["floor"]
    if key == "floor_mf_max":
        return bias["meanfield"]["floor_max"]
    if key == "shock_bad":
        return float(_shock_stats(res)[0])
    if key == "shock_total":
        return float(_shock_stats(res)[1])
    # verification group residuals
    if key == "err_fold":
        return float(verif["groups"]["fold_curve"]["max_err"])
    if key == "err_branch":
        return float(verif["groups"]["fixed_point_branches"]["max_err"])
    if key == "err_shock":
        return float(verif["groups"]["escape_shock"]["max_err"])
    if key == "err_tip":
        return float(verif["groups"]["tipping_field"]["max_err"])
    if key == "err_kkt":
        return float(verif["groups"]["kkt_diversity"]["max_err"])
    if key == "err_hyst":
        return float(verif["groups"]["hysteresis_loop"]["max_err"])
    if key == "err_pscale":
        return float(verif["groups"]["pitchfork_scaling"]["max_err"])
    if key == "mc_z":
        return float(verif["groups"]["monte_carlo_spot"]["max_err"])
    # bibliography
    if key == "bib_entries":
        return float(bib.get("n_entries", 0))
    if key == "bib_matched":
        return float(bib.get("n_matched", 0))
    if key == "bib_arxiv":
        return float(bib.get("n_arxiv", 0))
    if key == "bib_doi":
        return float(bib.get("n_doi", 0))
    if key == "bib_cited":
        return float(bib.get("n_cited", 0))
    # theory headline numbers
    pv = th.principal_values(P)
    pv_map = {
        "c0_base": "c0_base", "c2_base": "c2_base", "c0_fold": "c0_fold_base",
        "hyst_width": "hyst_width_base", "x_hi": "x_hi_base", "x_lo": "x_lo_base",
        "shock": "escape_shock_base", "fold_x": "fold_x_base", "fold_c2": "fold_c2_base",
        "tricrit": "tricrit_c2", "h_tip": "tipping_field_base",
        "h_tip_amp": "tipping_amp_base", "suscept": "susceptibility_base",
    }
    if key in pv_map:
        return float(pv[pv_map[key]])
    for lv in th.LEVERS:
        if key == "lock_" + lv:
            return float(pv["lock_" + lv])
        if key == "onset_" + lv:
            return float(pv["onset_" + lv])
    if key == "need":
        return th.combined_needed_reduction(P)
    for name in ("kkt_D", "kkt_lam", "kkt_cost", "kkt_th_d", "kkt_th_e",
                 "kkt_th_c", "kkt_th_b", "kkt_single_best", "kkt_equal",
                 "kkt_gain_over_equal", "kkt_theta_sum", "kkt_B"):
        if key == name:
            return float(pv[name])
    if key == "kkt_gain_pct":
        return pv["kkt_gain_over_equal"] / pv["kkt_equal"]
    # small-budget corner and other KKT budget points from the a_kkt conditions
    if key == "kkt_small_B":
        return 0.05
    if key == "kkt_small_D":
        return float(th.kkt_mix(0.05, P)["diversity"])
    if key == "kkt_small_lam":
        return float(th.kkt_mix(0.05, P)["lam"])
    if key == "kkt_small_te":
        return float(th.kkt_mix(0.05, P)["theta"][1])
    if key == "kkt_small_tc":
        return float(th.kkt_mix(0.05, P)["theta"][2])
    if key == "kkt_large_D":
        return float(th.kkt_mix(1.0, P)["diversity"])
    if key == "kkt_large_lam":
        return float(th.kkt_mix(1.0, P)["lam"])
    if key == "kkt_large_td":
        return float(th.kkt_mix(1.0, P)["theta"][0])
    if key == "kkt_zero_theta_d":
        return float(th.kkt_mix(0.05, P)["theta"][0])
    if key == "kkt_zero_theta_b":
        return float(th.kkt_mix(0.05, P)["theta"][3])
    if key == "kkt_small_saving":
        return float(th.kkt_mix(0.05, P)["diversity"] - th.equal_cost_diversity(0.05, P))
    # bias amplification vignette
    if key == "amp_lin_08":
        return th.susceptibility(0.8)
    if key == "amp_lin_09":
        return th.susceptibility(0.9)
    if key == "amp_measured_09":
        return float(cond_meas(res, "a_bias_05", ("m", "mean")) / 0.01)
    if key == "amp_measured_08":
        return float(cond_meas(res, "a_bias_03", ("m", "mean")) / 0.01)
    raise KeyError(key)


def cond_meas(res, cid, path):
    node = res["conditions"][cid]["meas"]
    for p in path:
        node = node[p]
    return float(node)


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
    for name, attr, fmt in (
            ("HacBeta", "beta", "f2"), ("HacAlpha", "alpha", "f2"),
            ("HacDelta", "delta", "f2"), ("HacNuZero", "nu0", "f2"),
            ("HacNuTwo", "nu2", "f2"), ("HacEta", "eta", "f2"),
            ("HacChi", "chi", "f2"), ("HacGamma", "gamma", "f1")):
        M.add(name, "derived:param_" + attr, fmt)
    for name, key, fmt in (
            ("HacCzero", "c0_base", "f2"), ("HacCtwo", "c2_base", "f2"),
            ("HacTricrit", "tricrit", "f3"),
            ("HacCzeroFold", "c0_fold", "f4"), ("HacHystWidth", "hyst_width", "f4"),
            ("HacFoldX", "fold_x", "f4"), ("HacFoldCtwo", "fold_c2", "f4"),
            ("HacXhi", "x_hi", "f4"), ("HacXlo", "x_lo", "f4"),
            ("HacShock", "shock", "f4"), ("HacHtip", "h_tip", "f5"),
            ("HacHtipAmp", "h_tip_amp", "f1"), ("HacSuscept", "suscept", "f1"),
            ("HacNeed", "need", "f4"),
            ("HacLockD", "lock_d", "f4"), ("HacLockE", "lock_e", "f4"),
            ("HacLockC", "lock_c", "f4"), ("HacLockB", "lock_b", "f4"),
            ("HacOnsetD", "onset_d", "f4"), ("HacOnsetE", "onset_e", "f4"),
            ("HacOnsetC", "onset_c", "f4"),
            ("HacKktB", "kkt_B", "f2"), ("HacKktD", "kkt_D", "f4"),
            ("HacKktLam", "kkt_lam", "f4"), ("HacKktThD", "kkt_th_d", "f4"),
            ("HacKktThE", "kkt_th_e", "f4"), ("HacKktThC", "kkt_th_c", "f4"),
            ("HacKktThB", "kkt_th_b", "f4"), ("HacKktSingle", "kkt_single_best", "f2"),
            ("HacKktEqual", "kkt_equal", "f4"),
            ("HacKktGain", "kkt_gain_over_equal", "f4"),
            ("HacKktGainPct", "kkt_gain_pct", "pct1"),
            ("HacKktThetaSum", "kkt_theta_sum", "f3"),
            ("HacKktSmallB", "kkt_small_B", "f2"), ("HacKktSmallD", "kkt_small_D", "f4"),
            ("HacKktSmallLam", "kkt_small_lam", "f3"),
            ("HacKktSmallTe", "kkt_small_te", "f4"),
            ("HacKktSmallTc", "kkt_small_tc", "f4"),
            ("HacKktLargeD", "kkt_large_D", "f4"), ("HacKktLargeLam", "kkt_large_lam", "f4"),
            ("HacKktLargeTd", "kkt_large_td", "f4"),
            ("HacKktZeroTechno", "kkt_zero_theta_d", "f1"),
            ("HacKktZeroThetaB", "kkt_zero_theta_b", "f1"),
            ("HacKktSmallSave", "kkt_small_saving", "f4"),
            ("HacAmpLinEight", "amp_lin_08", "f1"), ("HacAmpLinNine", "amp_lin_09", "f1"),
            ("HacAmpMeasEight", "amp_measured_08", "f2"),
            ("HacAmpMeasNine", "amp_measured_09", "f2"),
            ("HacNumCond", "n_cond", "d"), ("HacNumSeeds", "n_seeds", "d"),
            ("HacNumBoot", "n_boot", "d"), ("HacNumTests", "n_tests", "d"),
            ("HacNumGroups", "n_groups", "d"), ("HacNumChecks", "n_checks", "d"),
            ("HacNumCondMF", "n_cond_mf", "d"), ("HacNumCondABM", "n_cond_abm", "d"),
            ("HacNumFigs", "n_figs", "d"), ("HacNumTabs", "n_tabs", "d"),
            ("HacNumSess", "n_sess", "d"), ("HacNumSessTotal", "n_sess_total", "d"),
            ("HacNumTurnsA", "n_turns_a", "d"), ("HacNumTurnsB", "n_turns_b", "d"),
            ("HacNumAg", "n_ag", "d"), ("HacSigmaA", "sigma_a", "f3"),
            ("HacSigmaB", "sigma_b", "f2"),
            ("HacDevLocked", "dev_locked", "f4"), ("HacDevNeutral", "dev_neutral", "f4"),
            ("HacDevAll", "dev_all", "f4"), ("HacDevLockedMF", "dev_locked_mf", "f4"),
            ("HacDevLockedABM", "dev_locked_abm", "f4"),
            ("HacCiLockCover", "ci_locked_cover", "d"),
            ("HacCiLockTotal", "ci_locked_total", "d"),
            ("HacCiLockPct", "ci_locked_pct", "pct1"),
            ("HacCiZeroTotal", "ci_zero_total", "d"),
            ("HacCiZeroCover", "ci_zero_cover", "d"),
            ("HacCiAllTotal", "ci_all_total", "d"),
            ("HacBiasMF", "bias_mf", "e1"), ("HacBiasABM", "bias_abm", "e1"),
            ("HacBiasMFNegPct", "bias_mf_neg_pct", "pct0"),
            ("HacBiasABMNegPct", "bias_abm_neg_pct", "pct0"),
            ("HacFloorMF", "floor_mf", "f4"), ("HacFloorABM", "floor_abm", "f4"),
            ("HacFloorMFMax", "floor_mf_max", "f4"),
            ("HacShockBad", "shock_bad", "d"), ("HacShockTotal", "shock_total", "d"),
            ("HacErrFold", "err_fold", "e1"), ("HacErrBranch", "err_branch", "e1"),
            ("HacErrShock", "err_shock", "e1"), ("HacErrTip", "err_tip", "e1"),
            ("HacErrKkt", "err_kkt", "e1"), ("HacErrHyst", "err_hyst", "e1"),
            ("HacErrPscale", "err_pscale", "e1"), ("HacMcZ", "mc_z", "f2"),
            ("HacNumBib", "bib_entries", "d"), ("HacNumBibOk", "bib_matched", "d"),
            ("HacNumArxiv", "bib_arxiv", "d"), ("HacNumDoi", "bib_doi", "d"),
            ("HacNumCited", "bib_cited", "d")):
        M.add(name, "derived:" + key, fmt)
    return M


def _tab(cols, header, rows, caption, label, size="\\small", wide=False):
    env = "table*" if wide else "table"
    return ("\\begin{" + env + "}[htbp]\n\\centering\n" + size + "\n\\begin{tabular}{" + cols +
            "}\n\\toprule\n" + header + BR + "\n\\midrule\n" + "\n".join(rows) +
            "\n\\bottomrule\n\\end{tabular}\n\\caption{" + caption + "}\\label{" + label +
            "}\n\\end{" + env + "}\n")


def _ci(d, nd=4):
    return ("%." + str(nd) + "f [%." + str(nd) + "f, %." + str(nd) + "f]") % (
        d["mean"], d["lo"], d["hi"])


def _params(c) -> Dict:
    ph = c["hyper"]["params"]
    return {k: v for k, v in ph.items() if k != "__params__"}


def _P_of(c) -> th.Params:
    return th.Params(**{k: v for k, v in c["hyper"]["params"].items() if k != "__params__"})


def build_tables(res) -> None:
    os.makedirs(TABDIR, exist_ok=True)

    # ---- tab_params ----------------------------------------------------------
    rows = [
        "$\\beta$ & \\HacBeta & confirmation-bias weight of a user's own stance%s" % BR,
        "$\\alpha$ & \\HacAlpha & per-turn user update rate%s" % BR,
        "$\\delta$ & \\HacDelta & weight of the AI recommendation in the user field%s" % BR,
        "$\\nu_0$ & \\HacNuZero & linear personalisation (echo) gain of the AI%s" % BR,
        "$\\nu_2$ & \\HacNuTwo & engagement amplification (cubic) gain of the AI%s" % BR,
        "$\\eta$ & \\HacEta & baseline cross-cutting exposure%s" % BR,
        "$\\chi$ & \\HacChi & effect of one unit of exposure balancing%s" % BR,
        "$\\gamma$ & \\HacGamma & AI adaptation rate (1 = instant)%s" % BR,
        "$R = c_0$ & \\HacCzero & baseline linear loop gain $\\beta+\\delta\\nu_0-\\eta$%s" % BR,
        "$c_2$ & \\HacCtwo & baseline engagement amplification $\\delta\\nu_2$%s" % BR,
    ]
    with open(os.path.join(TABDIR, "tab_params.tex"), "w") as f:
        f.write(_tab("lrl", "parameter & value & meaning", rows,
                     "Baseline parameters of the co-evolution model (all dimensionless). "
                     "The loop gain $R=c_0$ has its pitchfork threshold at $R_c=1$; the "
                     "engagement gain $c_2$ governs subcriticality. Interventions are defined "
                     "in Section~\\ref{sec:model} and start at zero.",
                     "tab:params"))

    # ---- tab_pitch -----------------------------------------------------------
    rows = []
    for c in conds(res, "a_pitch"):
        t, m = c["theory"], c["meas"]
        rows.append("$%.2f$ & %.4f & %s & %+.4f%s" % (
            t["c0"], t["m_pred"], _ci(m["m_abs"], 4),
            m["m_abs"]["mean"] - t["m_pred"], BR))
    with open(os.path.join(TABDIR, "tab_pitch.tex"), "w") as f:
        f.write(_tab("cccc",
                     "$c_0$ & closed form $x^\\star$ & measured $|m|$ [95\\% CI] & resid.",
                     rows,
                     "Supercritical pitchfork sweep ($c_2=0$; environment A, 30 seeds, mean-field "
                     "noise). $x^\\star$ is the stable branch of $m=\\tanh(c_0m+c_2m^3)$ started "
                     "from $m_0=0.02$; below $R_c=1$ the closed form is $0$ and the residual is "
                     "the noise floor. The last column is measured minus closed form.",
                     "tab:pitch"))

    # ---- tab_sub -------------------------------------------------------------
    rows = []
    for c in conds(res, "a_sub"):
        t, m = c["theory"], c["meas"]
        rows.append("%.2f & %.3f & %.4f & %s & %s%s" % (
            t["c0"], t["c2"], t["m_pred"], _ci(m["m_abs"], 4),
            "locked" if t["locked_in"] else "neutral", BR))
    for c in conds(res, "a_hyst"):
        t, m = c["theory"], c["meas"]
        m0 = c["hyper"]["m0"]
        if m0 > 0.5:
            continue
        rows.append("%.2f & %.3f & %.4f & %s & %s%s" % (
            t["c0"], t["c2"], t["m_pred"], _ci(m["m_abs"], 4),
            "neutral from $m_0=0.02$", BR))
    with open(os.path.join(TABDIR, "tab_sub.tex"), "w") as f:
        f.write(_tab("ccccc",
                     "$c_0$ & $c_2$ & closed form & measured $|m|$ [95\\% CI] & branch",
                     rows,
                     "Subcritical locked-in branch started at $m_0=0.9$ (first block) and the "
                     "same couplings started from the neutral side $m_0=0.02$ (second block; "
                     "bistable pairs). Environment A, 30 seeds; $c_2=\\HacCtwo$ throughout. "
                     "The fold is at $c_0^{\\rm sn}=\\HacCzeroFold$: below it only the neutral "
                     "state exists; the pairs in the second block show two stable outcomes at "
                     "the same coupling (hysteresis).",
                     "tab:sub"))

    # ---- tab_tricrit ---------------------------------------------------------
    rows = []
    for c in conds(res, "a_tricrit"):
        t, m = c["theory"], c["meas"]
        c0 = t["c0"]
        f2 = th.fold_c2(c0)
        rows.append("%.2f & %.3f & %.3f & %s & %s & %.4f%s" % (
            c0, t["c2"], t["c2"] / f2 if f2 else float("nan"),
            "yes" if t["locked_in"] else "no",
            _ci(m["m_abs"], 4), t["m_pred"], BR))
    with open(os.path.join(TABDIR, "tab_tricrit.tex"), "w") as f:
        f.write(_tab("cccccc",
                     "$c_0$ & $c_2$ & $c_2/c_2^{\\rm sn}$ & locked (theory) & "
                     "measured $|m|$ [95\\% CI] & closed form",
                     rows,
                     "Fold boundary in the $(c_0,c_2)$ plane (environment A, 30 seeds, "
                     "started at $m_0=0.9$). For each $c_0$ the four rows put $c_2$ at "
                     "$0.70$, $0.88$, $1.16$ and $1.35$ times the fold value "
                     "$c_2^{\\rm sn}(c_0)$: the locked-in state exists exactly above the "
                     "fold, as the closed form predicts (the boundary is never hit head-on).",
                     "tab:tricrit"))

    # ---- tab_escape ----------------------------------------------------------
    rows = []
    for c in conds(res, "a_shock"):
        t, m = c["theory"], c["meas"]
        rows.append("$\\Delta=%.2f$ & %.4f & %s & %.2f%s" % (
            c["hyper"]["shock"], t["escape_shock"],
            "escaped" if t["escaped"] else "locked", m["escaped"]["mean"], BR))
    for c in conds(res, "a_tip"):
        t, m = c["theory"], c["meas"]
        rows.append("$h=%.4f$ & %.5f & %s & %.4f%s" % (
            c["hyper"]["h"], th.tipping_field(t["c0"], t["c2"]),
            "neutral %.4f" % t["m_pred"] if t["m_pred"] < 0.5 else "tipped %.4f" % t["m_pred"],
            m["m_abs"]["mean"], BR))
    with open(os.path.join(TABDIR, "tab_escape.tex"), "w") as f:
        f.write(_tab("lccr",
                     "input & threshold & closed-form outcome & measured",
                     rows,
                     "Escape thresholds at the baseline (environment A, 30 seeds). Upper block: "
                     "one-off shock $\\Delta$ from the locked-in branch, threshold "
                     "$\\Delta_{\\rm esc}=x_{\\rm hi}-x_{\\rm lo}=\\HacShock$; the measured "
                     "column is the fraction of seeds that ended in the neutral state. Lower "
                     "block: constant exposure asymmetry $h$ started from $m_0=0.02$, tipping "
                     "field $h_{\\rm tip}=\\HacHtip$; the measured column is the final $|m|$.",
                     "tab:escape"))

    # ---- tab_int -------------------------------------------------------------
    rows = []
    labels = {"d": "diversity $d$", "e": "exposure $e$", "c": "confidence $c$",
              "b": "echo-block $b$"}
    thr = {lv: th.lockin_threshold(P, lv) for lv in th.LEVERS}
    for lv in ("d", "e", "c", "b"):
        for c in conds(res, "a_int_" + lv):
            t, m = c["theory"], c["meas"]
            v = float(c["hyper"][lv])
            rows.append("%s & %.3f & %.4f & %.4f & %s & %.4f%s" % (
                labels[lv], v, t["c0"], t["c2"], _ci(m["m_abs"], 4),
                t["m_pred"], BR))
    with open(os.path.join(TABDIR, "tab_int.tex"), "w") as f:
        f.write(_tab("lccccc",
                     "lever & strength & $c_0$ & $c_2$ & measured $|m|$ [95\\% CI] & closed form",
                     rows,
                     "Single-lever intervention sweeps at the baseline (environment A, 30 "
                     "seeds, started at $m_0=0.9$). Thresholds: $d^\\star=\\HacLockD$, "
                     "$e^\\star=\\HacLockE$, $c^\\star=\\HacLockC$, $b^\\star=\\HacLockB$ "
                     "(Proposition~\\ref{prop:single}); below the threshold the locked-in "
                     "branch survives, above it the system relaxes to the neutral state.",
                     "tab:int", size="\\footnotesize"))

    # ---- tab_combo -----------------------------------------------------------
    rows = []
    for c in conds(res, "a_combo"):
        t, m = c["theory"], c["meas"]
        h = c["hyper"]
        strings = []
        for lv in ("d", "e", "c", "b"):
            v = float(h.get(lv, 0.0))
            if v > 0:
                strings.append("%s$=%.3f$" % (lv, v))
        setting = ", ".join(strings) if strings else "none"
        rows.append("%s & %.4f & %.4f & %s & %.4f & %.4f%s" % (
            setting, t["c0"], t["c2"], "locked" if t["locked_in"] else "neutral",
            m["m_abs"]["mean"], t["m_pred"], BR))
    with open(os.path.join(TABDIR, "tab_combo.tex"), "w") as f:
        f.write(_tab("lccccc",
                     "mix & $c_0$ & $c_2$ & theory & measured $|m|$ & closed form",
                     rows,
                     "Combined interventions on both sides of the boundary (environment A, 30 "
                     "seeds, $m_0=0.9$). Each pair straddles the threshold curve "
                     "$c_0(\\theta)=c_0^{\\rm sn}(c_2(\\theta))$: one point locked, one not. "
                     "The pairs $(e,c)$ sit on the linear boundary "
                     "$\\chi e+\\beta c=c_0-c_0^{\\rm sn}$ with $\\pm0.02$ offsets.",
                     "tab:combo", size="\\footnotesize"))

    # ---- tab_kkt --------------------------------------------------------------
    rows = []
    for c in conds(res, "a_kkt"):
        t, m = c["theory"], c["meas"]
        th_ = t["theta"]
        rows.append("%.2f & %.3f & %.3f & %.3f & %.3f & %.3f & %.4f & %.4f & %s & %.4f%s" % (
            c["hyper"]["budget"], t["lam"], th_[0], th_[1], th_[2], th_[3],
            t["D"], th.equal_cost_diversity(c["hyper"]["budget"], P),
            _ci(m["D"], 4), t["D"], BR))
    with open(os.path.join(TABDIR, "tab_kkt.tex"), "w") as f:
        f.write(_tab("cccccccccc",
                     "$B$ & $\\lambda$ & $\\theta_D$ & $\\theta_E$ & $\\theta_C$ & "
                     "$\\theta_B$ & $D^\\star$ & $D_{\\rm equal}$ & meas. $D$ [95\\% CI] & "
                     "closed form",
                     rows,
                     "KKT cost--diversity budget sweep (baseline costs and slot counts; "
                     "environment A session simulation, \\HacNumSess{} sessions per seed, 30 "
                     "seeds). $\\theta$ is the optimal intervention mix for budget $B$, "
                     "$\\lambda$ the multiplier, $D^\\star$ the closed-form total diversity "
                     "and $D_{\\rm equal}$ the diversity of an equal budget split. At "
                     "$B=\\HacKktSmallB$ the active set is reduced (\\HacKktZeroTechno{} on "
                     "$\\theta_D$, \\HacKktZeroThetaB{} on $\\theta_B$).",
                     "tab:kkt", size="\\footnotesize"))

    # ---- tab_abm --------------------------------------------------------------
    rows = []
    for cid, c in sorted(res["conditions"].items()):
        if c["env"] != "abm":
            continue
        t, m = c["theory"], c["meas"]
        if "escaped" in m:
            rows.append("%s & shock %.2f & %.4f & %.4f & %s & %s%s" % (
                cid.replace("_", "\\_"), c["hyper"]["shock"], t["c0"], t["c2"],
                "escaped" if t["escaped"] else "locked",
                "%.2f" % m["escaped"]["mean"], BR))
        else:
            rows.append("%s & $c_0$ sweep & %.4f & %.4f & %s & %.4f%s" % (
                cid.replace("_", "\\_"), t["c0"], t["c2"], _ci(m["m_abs"], 4),
                t["m_pred"], BR))
    with open(os.path.join(TABDIR, "tab_abm.tex"), "w") as f:
        f.write(_tab("lccccc",
                     "condition & kind & $c_0$ & $c_2$ & measured $|m|$ [95\\% CI] & closed form",
                     rows,
                     "Environment B: agent-based two-camp population (\\HacNumAg{} agents per "
                     "camp, \\HacNumTurnsB{} turns per seed, 30 seeds). Every group of "
                     "environment A that tests the fixed-point structure is repeated here with "
                     "a different code path and noise structure (Section~\\ref{sec:sim}). The "
                     "shock rows report the escaped fraction instead of $|m|$.",
                     "tab:abm", size="\\footnotesize"))

    # ---- tab_verif -------------------------------------------------------------
    verif = load(VERIF)
    rows = []
    for g, d in verif["groups"].items():
        rows.append("%s & %d & %.2e%s" % (g.replace("_", "\\_"), int(d["n"]),
                                          float(d["max_err"]), BR))
    with open(os.path.join(TABDIR, "tab_verif.tex"), "w") as f:
        f.write(_tab("lcc", "verification group & checks & max residual", rows,
                     "Independent numerical verification of the closed forms "
                     "($\\texttt{src/verify\\_theory.py}$). Every group re-derives its claim "
                     "by a route that does not call the closed form under test: brute-force "
                     "fixed-point iteration from 25 starts, bisection on the map, sweeps of "
                     "the stability condition, direct simulation of hysteresis, shock and "
                     "field-tipping experiments, random search over the intervention box and "
                     "over the budget simplex, and a Monte-Carlo spot check (its residual is "
                     "in standard errors).",
                     "tab:verif"))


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
        if spec.startswith("derived:param_"):
            attr = spec.split("derived:param_", 1)[1]
            vals[name] = fmt_val(getattr(P, attr), fmt)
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
