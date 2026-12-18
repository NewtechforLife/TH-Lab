"""Generate LaTeX macros, tables and the macro-claim map for Study 13.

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
RESULTS = os.path.join(ROOT, "results", "contamination_results.json")
VERIF = os.path.join(ROOT, "results", "theory_verification.json")
BIBV = os.path.join(ROOT, "results", "bib_verification.json")
CLAIMS = os.path.join(ROOT, "results", "macro_claims.json")

P = th.BASE
BR = " \\\\"

FIELD_EQ_GROUPS = ("mf_grid", "mf_lambda", "mf_ttl", "mf_sanit", "mf_part", "mf_prov",
                   "mf_mix", "mf_perm")
AGENT_EQ_GROUPS = ("de_base", "de_grid", "de_perm", "de_part", "de_ttl", "de_sanit",
                   "de_prov", "de_mix")
FIG_NAMES = ("fig1_r0.png", "fig2_equilibrium.png", "fig3_defenses.png", "fig4_permission.png",
             "fig5_frontier.png", "fig6_branch.png", "fig7_validation.png")
TABLE_NAMES = ("tab_params", "tab_thresholds", "tab_grid", "tab_lambda", "tab_defenses",
               "tab_mix", "tab_perm", "tab_frontier", "tab_branch", "tab_verif")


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


def _groups_conds(res, groups):
    out = []
    for g in groups:
        out.extend(conds(res, g))
    return out


def _max_dev(res, groups, which="x"):
    worst = 0.0
    for c in _groups_conds(res, groups):
        t = c["theory"]
        m = c["meas"]
        if which == "x":
            worst = max(worst, abs(m["x"]["mean"] - t["x_star"]))
        elif which == "m":
            worst = max(worst, abs(m["m"]["mean"] - t["m_star"]))
    return worst


def _max_dev_out(res, groups, key_theory):
    worst = 0.0
    for c in _groups_conds(res, groups):
        t = c["theory"]
        m = c["meas"]
        if key_theory in t and "p_out" in m:
            worst = max(worst, abs(m["p_out"]["mean"] - t[key_theory]))
    return worst


def _frontier_switch(lo: float, hi: float, target: str) -> float:
    """r at which the active set first contains `target`, with `lo` containing it and
    `hi` not containing it (bisection on the monotone active-set boundary)."""
    assert target in th.frontier_opt(lo)["active"]
    assert target not in th.frontier_opt(hi)["active"]
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if target in th.frontier_opt(mid)["active"]:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def derived(res, verif, key: str) -> float:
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
    if key == "n_field":
        return float(sum(len(conds(res, g)) for g in
                         ("mf_grid", "mf_lambda", "mf_ttl", "mf_sanit", "mf_part", "mf_prov",
                          "mf_mix", "mf_perm", "mf_extinct", "mf_reseed")))
    if key == "n_agent":
        return float(sum(len(conds(res, g)) for g in
                         ("de_base", "de_grid", "de_perm", "de_part", "de_ttl", "de_sanit",
                          "de_prov", "de_mix", "de_intro", "de_reseed")))
    if key == "n_figs":
        return float(len(FIG_NAMES))
    if key == "n_tabs":
        return float(len(TABLE_NAMES))
    if key == "n_eq_field":
        return float(len(_groups_conds(res, FIELD_EQ_GROUPS)))
    if key == "n_eq_agent":
        return float(len(_groups_conds(res, AGENT_EQ_GROUPS)))
    if key == "n_eq_all":
        return float(len(_groups_conds(res, FIELD_EQ_GROUPS + AGENT_EQ_GROUPS)))
    if key == "neg_agent":
        return float(sum(1 for c in _groups_conds(res, AGENT_EQ_GROUPS)
                         if c["meas"]["x"]["mean"] < c["theory"]["x_star"]))
    if key == "ci_excl_agent":
        return float(sum(1 for c in _groups_conds(res, AGENT_EQ_GROUPS)
                         if not (c["meas"]["x"]["lo"] <= c["theory"]["x_star"]
                                 <= c["meas"]["x"]["hi"])))
    # baseline dimensionless numbers
    if key == "tau":
        return th.tau(P)
    if key == "pi":
        return th.pi(P)
    if key == "r_sum":
        return th.R_sum(P)
    if key == "r0":
        return th.R0(P)
    if key == "L":
        return th.L_ratio(P)
    if key == "x_star":
        return th.x_eq(P)
    if key == "m_star":
        return th.m_eq(P)
    if key == "hazard":
        return th.hazard_eq(P)
    if key == "share_ext":
        return th.share_external(P)
    if key == "share_tool":
        return th.share_tool(P)
    if key == "share_mem":
        return th.share_memory(P)
    if key == "share_sec":
        return 1.0 - th.share_external(P)
    if key == "res_one":
        return th.beta_m_eff(P) / th.rho(P)
    if key == "thresh":
        return th.R_sum(P) - 1.0
    # defence thresholds
    if key == "crit_c":
        return th.crit_partition(P)
    if key == "crit_ttl":
        return th.crit_ttl(P)
    if key == "crit_mu":
        return th.crit_mu(P)
    if key == "crit_ft":
        return th.crit_fT(P)
    if key == "crit_s":
        return th.crit_s(P)
    if key == "crit_p":
        return th.crit_p(P)
    if key == "crit_theta":
        return th.crit_theta_prod(P)
    # critical costs
    cc = th.crit_costs(P)
    if key == "cost_crit_part":
        return cc["partition"]
    if key == "cost_crit_ttl":
        return cc["ttl"]
    if key == "cost_crit_san":
        return cc["sanitization"]
    if key == "cost_crit_prov":
        return cc["provenance"]
    if key == "cost_crit_min":
        return min(cc.values())
    # cheapest zero-outbreak mix
    mix = th.frontier_opt(1.0)
    if key == "mix_cost":
        return mix["cost"]
    if key == "mix_c":
        return 1.0 / mix["f_P"]
    if key == "mix_s":
        return 1.0 - mix["f_S"]
    if key == "mix_fp":
        return mix["f_P"]
    if key == "mix_gain_pct":
        return 100.0 * (cc["partition"] - mix["cost"]) / cc["partition"]
    # frontier landmarks
    if key == "front_cost_all":
        return th.frontier_opt(0.3)["cost"]
    if key == "front_cost_eight":
        return th.frontier_opt(0.8)["cost"]
    if key == "front_cost_half":
        return th.frontier_opt(0.5)["cost"]
    if key == "front_one_cost":
        return th.frontier_opt(1.0)["cost"]
    if key == "front_sw_ps":
        return _frontier_switch(1.0, 1.2, "S")
    if key == "front_sw_t":
        return _frontier_switch(0.6, 1.0, "T")
    if key == "front_sw_r":
        return _frontier_switch(0.3, 0.7, "R")
    # branching / re-ignition
    if key == "u_base":
        return th.extinct_fixed_point(P)
    if key == "q_item":
        return th.extinction_item(P)
    if key == "reig_one":
        return th.re_ignition_prob(P, 1)
    if key == "reig_two":
        return th.re_ignition_prob(P, 2)
    if key == "reig_five":
        return th.re_ignition_prob(P, 5)
    if key == "reig_ten":
        return th.re_ignition_prob(P, 10)
    if key == "res_ten":
        return th.reservoir_cases(P, 10)
    # deviations of the two environments from the closed forms
    if key == "dev_field_x":
        return _max_dev(res, FIELD_EQ_GROUPS, "x")
    if key == "dev_field_m":
        return _max_dev(res, FIELD_EQ_GROUPS, "m")
    if key == "dev_agent_x":
        return _max_dev(res, AGENT_EQ_GROUPS, "x")
    if key == "dev_agent_m":
        return _max_dev(res, AGENT_EQ_GROUPS, "m")
    if key == "dev_eq_all":
        return max(_max_dev(res, FIELD_EQ_GROUPS + AGENT_EQ_GROUPS, "x"),
                   _max_dev(res, FIELD_EQ_GROUPS + AGENT_EQ_GROUPS, "m"))
    if key == "dev_branch_f":
        return _max_dev_out(res, ("mf_extinct",), "u")
    if key == "dev_reseed_f":
        return _max_dev_out(res, ("mf_reseed",), "p_reignite")
    if key == "dev_intro_a":
        return _max_dev_out(res, ("de_intro",), "u")
    if key == "dev_reseed_a":
        return _max_dev_out(res, ("de_reseed",), "p_reignite")
    if key == "sub_total":
        return cond(res, "mf_br_03")["theory"]["mean_total"]
    if key == "sub_meas":
        return cond(res, "mf_br_03")["meas"]["mean_total"]["mean"]
    raise KeyError(key)


def resolve_spec(res, spec: str) -> float:
    verif = load(VERIF)
    if spec.startswith("derived:"):
        return float(derived(res, verif, spec.split(":", 1)[1]))
    if spec.startswith("ratio:"):
        a, b = spec[6:].split("|")
        return resolve_spec(res, a) / resolve_spec(res, b)
    if spec.startswith("diff:"):
        a, b = spec[5:].split("|")
        return resolve_spec(res, a) - resolve_spec(res, b)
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
    if fmt.startswith("f"):
        nd = int(fmt[1:])
        return ("%." + str(nd) + "f") % x
    raise ValueError(fmt)


_CONST = {
    "TauZero": P.tau0, "PiZero": P.pi0, "Gamma": P.gamma, "TTLZero": P.TTL0,
    "Ktool": float(P.k_tool), "Lam": P.lam, "BetaM": P.beta_m, "RhoZero": th.rho0(P),
    "WZero": th.w0(P), "BetaT": th.beta_t(P),
    "CostKP": th.COST["kP"], "CostKT": th.COST["kT"], "CostKS": th.COST["kS"],
    "CostKR": th.COST["kR"],
}
_BIB: Dict[str, float] = {}


def _resolve(res, spec: str) -> float:
    if spec.startswith("const:"):
        return _CONST[spec.split(":", 1)[1]]
    if spec.startswith("bib:"):
        return float(_BIB[spec.split(":", 1)[1]])
    return resolve_spec(res, spec)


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
    for name, key, fmt in [
            ("AmTauZero", "const:TauZero", "f2"), ("AmPiZero", "const:PiZero", "f2"),
            ("AmGamma", "const:Gamma", "f2"), ("AmTTLZero", "const:TTLZero", "f1"),
            ("AmKtool", "const:Ktool", "d"), ("AmLam", "const:Lam", "f2"),
            ("AmBetaM", "const:BetaM", "f2"), ("AmRhoZero", "const:RhoZero", "f2"),
            ("AmWZero", "const:WZero", "f2"), ("AmBetaT", "const:BetaT", "f4"),
            ("AmCostKP", "const:CostKP", "f2"), ("AmCostKT", "const:CostKT", "f2"),
            ("AmCostKS", "const:CostKS", "f2"), ("AmCostKR", "const:CostKR", "f2"),
            ("AmTau", "derived:tau", "f2"), ("AmPi", "derived:pi", "f2"),
            ("AmRSum", "derived:r_sum", "f2"), ("AmRZero", "derived:r0", "f3"),
            ("AmL", "derived:L", "f2"), ("AmXStar", "derived:x_star", "f4"),
            ("AmMStar", "derived:m_star", "f4"), ("AmHazard", "derived:hazard", "f3"),
            ("AmShareExt", "derived:share_ext", "f3"),
            ("AmShareTool", "derived:share_tool", "f3"),
            ("AmShareMem", "derived:share_mem", "f3"),
            ("AmShareSec", "derived:share_sec", "f3"),
            ("AmResOne", "derived:res_one", "f2"), ("AmThresh", "derived:thresh", "f2"),
            ("AmCritC", "derived:crit_c", "f2"), ("AmCritTTL", "derived:crit_ttl", "f2"),
            ("AmCritMu", "derived:crit_mu", "f2"), ("AmCritFT", "derived:crit_ft", "f2"),
            ("AmCritS", "derived:crit_s", "f2"), ("AmCritP", "derived:crit_p", "f2"),
            ("AmCritTheta", "derived:crit_theta", "f2"),
            ("AmCostCritPart", "derived:cost_crit_part", "f4"),
            ("AmCostCritTTL", "derived:cost_crit_ttl", "f4"),
            ("AmCostCritSan", "derived:cost_crit_san", "f4"),
            ("AmCostCritProv", "derived:cost_crit_prov", "f4"),
            ("AmCostCritMin", "derived:cost_crit_min", "f4"),
            ("AmMixCost", "derived:mix_cost", "f4"), ("AmMixC", "derived:mix_c", "f3"),
            ("AmMixS", "derived:mix_s", "f4"), ("AmMixFP", "derived:mix_fp", "f3"),
            ("AmMixGainPct", "derived:mix_gain_pct", "f2"),
            ("AmFrontCostAll", "derived:front_cost_all", "f4"),
            ("AmFrontCostEight", "derived:front_cost_eight", "f4"),
            ("AmFrontCostHalf", "derived:front_cost_half", "f4"),
            ("AmFrontSwPS", "derived:front_sw_ps", "f3"),
            ("AmFrontSwT", "derived:front_sw_t", "f3"),
            ("AmFrontSwR", "derived:front_sw_r", "f3"),
            ("AmU", "derived:u_base", "f4"), ("AmQItem", "derived:q_item", "f4"),
            ("AmReigOne", "derived:reig_one", "f3"), ("AmReigTwo", "derived:reig_two", "f3"),
            ("AmReigFive", "derived:reig_five", "f3"), ("AmReigTen", "derived:reig_ten", "f3"),
            ("AmResTen", "derived:res_ten", "f1"),
            ("AmSubTotal", "derived:sub_total", "f2"),
            ("AmSubMeas", "derived:sub_meas", "f2"),
            ("AmDevFieldX", "derived:dev_field_x", "f4"),
            ("AmDevFieldM", "derived:dev_field_m", "f4"),
            ("AmDevAgentX", "derived:dev_agent_x", "f4"),
            ("AmDevAgentM", "derived:dev_agent_m", "f4"),
            ("AmDevEqAll", "derived:dev_eq_all", "f4"),
            ("AmDevBranchF", "derived:dev_branch_f", "f4"),
            ("AmDevReseedF", "derived:dev_reseed_f", "f4"),
            ("AmDevIntroA", "derived:dev_intro_a", "f4"),
            ("AmDevReseedA", "derived:dev_reseed_a", "f4"),
            ("AmNumCond", "derived:n_cond", "d"), ("AmNumSeeds", "derived:n_seeds", "d"),
            ("AmNumBoot", "derived:n_boot", "d"), ("AmNumTests", "derived:n_tests", "d"),
            ("AmNumGroups", "derived:n_groups", "d"), ("AmNumChecks", "derived:n_checks", "d"),
            ("AmNumField", "derived:n_field", "d"), ("AmNumAgent", "derived:n_agent", "d"),
            ("AmNumFigs", "derived:n_figs", "d"), ("AmNumTabs", "derived:n_tabs", "d"),
            ("AmNumEqField", "derived:n_eq_field", "d"),
            ("AmNumEqAgent", "derived:n_eq_agent", "d"),
            ("AmNumEqAll", "derived:n_eq_all", "d"),
            ("AmNegAgent", "derived:neg_agent", "d"),
            ("AmCiExclAgent", "derived:ci_excl_agent", "d"),
            ("AmNumBib", "bib:n_entries", "d"), ("AmNumBibOk", "bib:n_matched", "d"),
            ("AmNumArxiv", "bib:n_arxiv", "d"), ("AmNumDoi", "bib:n_doi", "d"),
            ("AmNumCited", "bib:n_cited", "d")]:
        M.add(name, key, fmt)
    return M


# ------------------------------------------------------------------ tables
def _tab(cols, header, rows, caption, label, size="\\small"):
    return ("\\begin{table}[t]\n\\centering\n" + size + "\n\\begin{tabular}{" + cols +
            "}\n\\toprule\n" + header + BR + "\n\\midrule\n" + "\n".join(rows) +
            "\n\\bottomrule\n\\end{tabular}\n\\caption{" + caption + "}\\label{" + label +
            "}\n\\end{table}\n")


def _ci(d, nd=3):
    return ("%." + str(nd) + "f [%." + str(nd) + "f, %." + str(nd) + "f]") % (
        d["mean"], d["lo"], d["hi"])


def _ci2(d, nd=4):
    return ("%." + str(nd) + "f [%." + str(nd) + "f, %." + str(nd) + "f]") % (
        d["mean"], d["lo"], d["hi"])


def _pstr(kw: Dict) -> str:
    keys = {"C": "C", "f_T": "f_T", "s": "s", "p": "p", "theta_w": "\\theta_w",
            "theta_r": "\\theta_r", "lam": "\\lambda", "tau0": "\\tau_0", "pi0": "\\pi_0"}
    out = []
    for k, v in kw.items():
        if k in keys:
            out.append("$%s=%.2f$" % (keys[k], v) if isinstance(v, float) else "$%s=%s$" % (keys[k], v))
    return ", ".join(out) if out else "baseline"


def _param_dict(part) -> Dict:
    ph = part["hyper"]["params"]
    return {k: v for k, v in ph.items() if k != "__params__"}


def build_tables(res) -> None:
    os.makedirs(TABDIR, exist_ok=True)
    # ---- tab_params -------------------------------------------------------
    rows = [
        "$\\tau_0$ & \\AmTauZero & direct tool reproduction number (baseline, no defence)%s" % BR,
        "$\\pi_0$ & \\AmPiZero & memory-loop reproduction number (baseline, no defence)%s" % BR,
        "$\\gamma$ & \\AmGamma & recovery (session reset) rate%s" % BR,
        "$TTL_0$ & \\AmTTLZero & natural memory lifetime; $\\rho_0=1/TTL_0=\\AmRhoZero$%s" % BR,
        "$k_{\\rm tool}$ & \\AmKtool & tool contacts per contaminated agent per unit time%s" % BR,
        "$\\beta_t$ & \\AmBetaT & per-contact infection probability ($\\beta_t k/\\gamma=\\tau_0$)%s" % BR,
        "$\\lambda$ & \\AmLam & external indirect-injection rate per susceptible agent%s" % BR,
        "$\\beta_m$ & \\AmBetaM & read hazard per unit poisoned-memory density%s" % BR,
        "$w_0$ & \\AmWZero & poisoned-write rate of a writer ($\\beta_m w_0/(\\gamma\\rho_0)=\\pi_0$)%s" % BR,
        "$\\theta_w,\\theta_r$ & 1, 1 & write-permission share, shared-memory read exposure%s" % BR,
        "$C,f_T,s,p$ & 1, 1, 0, 0 & undefended point used for all baseline macros%s" % BR,
        "$k_P,k_T,k_S,k_R$ & \\AmCostKP, \\AmCostKT, \\AmCostKS, \\AmCostKR & cost coefficients of the four defences%s" % BR,
    ]
    with open(os.path.join(TABDIR, "tab_params.tex"), "w") as f:
        f.write(_tab("lrl", "parameter & value & meaning", rows,
                     "Baseline parameters. All dimensionless numbers in the paper are functions of this table; the timing unit is one agent turn (one cycle of the model).",
                     "tab:params"))

    # ---- tab_thresholds ---------------------------------------------------
    rows = [
        "least-privilege partition & $C \\ge C^{\\star}=\\tau_0/(1-\\pi_0)$ & \\AmCritC & \\AmCostCritPart%s" % BR,
        "TTL forgetting & $f_T \\le f_T^{\\star}=(1-\\tau_0)/\\pi_0$ & \\AmCritTTL{} turns ($\\mu^{\\star}=\\AmCritMu$) & \\AmCostCritTTL%s" % BR,
        "memory sanitization & $s \\ge s^{\\star}=(\\tau_0+\\pi_0-1)/\\pi_0$ & \\AmCritS & \\AmCostCritSan%s" % BR,
        "provenance isolation & $p \\ge p^{\\star}=1-1/(\\tau_0+\\pi_0)$ & \\AmCritP & \\AmCostCritProv%s" % BR,
    ]
    with open(os.path.join(TABDIR, "tab_thresholds.tex"), "w") as f:
        f.write(_tab("llcc", "defence & single-defence critical condition & baseline value & critical cost $K_d^{\\star}$",
                     rows,
                     "Critical single-defence conditions for $R_{\\rm eff}\\le 1$ at the baseline ($\\tau_0=\\AmTauZero$, $\\pi_0=\\AmPiZero$). TTL and sanitization are feasible only while $\\tau_0<1$; partition is feasible only while $\\pi_0<1$; provenance isolation is always feasible when $\\tau_0+\\pi_0>1$. The critical cost is the closed-form cost $K_d^{\\star}$ from Proposition~\\ref{prop:frontier}.",
                     "tab:thresholds"))

    # ---- tab_grid ---------------------------------------------------------
    rows = []
    for g in FIELD_EQ_GROUPS + AGENT_EQ_GROUPS:
        cs = conds(res, g)
        if not cs:
            continue
        env = "A" if cs[0]["env"] == "field" else "B"
        dx = _max_dev(res, (g,), "x")
        dm = _max_dev(res, (g,), "m")
        rows.append("%s & %s & %d & %.4f & %.4f%s" % (g.replace("_", "\\_"), env, len(cs), dx, dm, BR))
    with open(os.path.join(TABDIR, "tab_grid.tex"), "w") as f:
        f.write(_tab("llccc", "group & env & cond. & max $|\\Delta x^{\\star}|$ & max $|\\Delta m^{\\star}|$",
                     rows,
                     "Agreement between the closed-form equilibrium and the two CPU environments, by condition group (30 seeds each; environment A = mean-field tau-leap, B = agent-level discrete-event). Each deviation is $|\\text{measured mean}-\\text{closed form}|$ over the stored conditions.",
                     "tab:grid"))

    # ---- tab_lambda -------------------------------------------------------
    rows = []
    for c in sorted(conds(res, "mf_lambda"), key=lambda c: c["hyper"]["params"]["lam"]):
        ph = _param_dict(c)
        t, m = c["theory"], c["meas"]
        rows.append("%.3f & %.4f & %s & %.4f & %s%s" % (
            ph["lam"], t["x_star"], _ci(m["x"]), t["m_star"], _ci(m["m"]), BR))
    with open(os.path.join(TABDIR, "tab_lambda.tex"), "w") as f:
        f.write(_tab("lcccc", "$\\lambda$ & $x^{\\star}$ & measured $x$ & $m^{\\star}$ & measured $m$",
                     rows,
                     "External-seeding sweep (environment A, 30 seeds). Measured columns are time averages over the late window with percentile bootstrap intervals over seeds. The $\\lambda=0$ row starts from a seeded infection ($I_0=50$ of 1000).",
                     "tab:lambda"))

    # ---- tab_defenses -----------------------------------------------------
    rows = []
    for g in ("mf_part", "mf_ttl", "mf_sanit", "mf_prov"):
        for c in conds(res, g):
            ph = _param_dict(c)
            t, m = c["theory"], c["meas"]
            name = {"mf_part": "partition", "mf_ttl": "TTL", "mf_sanit": "sanitize",
                    "mf_prov": "provenance"}[g]
            key = {"mf_part": ("C", ph["C"]), "mf_ttl": ("f_T", ph["f_T"]),
                   "mf_sanit": ("s", ph["s"]), "mf_prov": ("p", ph["p"])}[g]
            rows.append("%s & $%s=%.2f$ & %.3f & %.4f & %s & %.4f%s" % (
                name, key[0], key[1], t["R_sum"], t["x_star"], _ci(m["x"]),
                t["m_star"], BR))
    with open(os.path.join(TABDIR, "tab_defenses.tex"), "w") as f:
        f.write(_tab("llcccc", "defence & setting & $R_{\\rm eff}$ & $x^{\\star}$ & measured $x$ & $m^{\\star}$",
                     rows,
                     "Single-defence sweeps (environment A, 30 seeds). Each row changes one defence and keeps the rest at the baseline; $R_{\\rm eff}=\\tau+\\pi$ is the closed-form reproduction sum of that row.",
                     "tab:defenses"))

    # ---- tab_mix ----------------------------------------------------------
    rows = []
    for c in conds(res, "mf_mix"):
        ph = _param_dict(c)
        kw = {k: ph[k] for k in ("C", "f_T", "s", "p")}
        t, m = c["theory"], c["meas"]
        rows.append("%s & %.3f & %.3f & %.4f & %s%s" % (
            _pstr(kw), t["R_sum"], t["x_star"], t["m_star"], _ci(m["x"]), BR))
    with open(os.path.join(TABDIR, "tab_mix.tex"), "w") as f:
        f.write(_tab("llccc", "portfolio & $R_{\\rm eff}$ & $x^{\\star}$ & $m^{\\star}$ & measured $x$", rows,
                     "Mixed-defence portfolios (environment A, 30 seeds). The combined critical surface is $f_R[\\tau_0 f_P+\\pi_0\\theta_w\\theta_r f_T f_S]\\le 1$ with $f_P=1/C$, $f_T$, $f_S=1-s$, $f_R=1-p$; every row has the baseline permissions $\\theta_w=\\theta_r=1$.",
                     "tab:mix"))

    # ---- tab_perm ---------------------------------------------------------
    rows = []
    allperm = conds(res, "mf_perm") + conds(res, "de_perm")
    for c in allperm:
        ph = _param_dict(c)
        t, m = c["theory"], c["meas"]
        env = "A" if c["env"] == "field" else "B"
        rows.append("%s & %.2f & %.2f & %.3f & %.3f & %.4f & %s%s" % (
            env, ph["theta_w"], ph["theta_r"], t["pi"], t["R_sum"], t["x_star"], _ci(m["x"]), BR))
    with open(os.path.join(TABDIR, "tab_perm.tex"), "w") as f:
        f.write(_tab("ccccccc", "env & $\\theta_w$ & $\\theta_r$ & $\\pi$ & $R_{\\rm sum}$ & $x^{\\star}$ & measured $x$",
                     rows,
                     "Permission-coupling conditions: $\\theta_w$ is the share of agents holding the shared-memory write tool and $\\theta_r$ the share whose context reads shared memory. $\\pi=\\pi_0\\theta_w\\theta_r$ in every row (baseline $\\tau_0=\\AmTauZero$). Both environments, 30 seeds.",
                     "tab:perm"))

    # ---- tab_frontier -----------------------------------------------------
    rows = []
    for r in (1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3):
        f = th.frontier_opt(r)
        rows.append("$%.2f$ & %s & %.3f & %.3f & %.3f & %.3f & %.4f%s" % (
            r, f["active"] or "--", 1.0 / f["f_P"], P.TTL0 * f["f_T"], 1.0 - f["f_S"],
            1.0 - f["f_R"], f["cost"], BR))
    with open(os.path.join(TABDIR, "tab_frontier.tex"), "w") as f:
        f.write(_tab("llccccc", "$r$ & active & $C$ & $TTL$ & $s$ & $p$ & cost $K$", rows,
                     "The cost-safety Pareto frontier: the KKT-optimal portfolio for a target $R_{\\rm eff}\\le r$ (baseline costs $k_P=\\AmCostKP$, $k_T=\\AmCostKT$, $k_S=\\AmCostKS$, $k_R=\\AmCostKR$). Active levers are P=partition, T=TTL, S=sanitization, R=provenance isolation; inactive levers sit at their undefended values ($C=1$, $TTL=TTL_0$, $s=p=0$). Rows were checked against an independent SLSQP optimisation in Section~\\ref{sec:verify}.",
                     "tab:frontier"))

    # ---- tab_branch -------------------------------------------------------
    rows = []
    for g, col in (("mf_extinct", "u"), ("de_intro", "u"), ("mf_reseed", "p_reignite"),
                   ("de_reseed", "p_reignite")):
        for c in conds(res, g):
            ph = _param_dict(c)
            t, m = c["theory"], c["meas"]
            env = "A" if c["env"] == "field" else "B"
            extra = ""
            if "M0" in t:
                extra = " $M_0=%d$" % int(t["M0"])
            for k, sym in (("p", "p"), ("C", "C"), ("f_T", "f_T"), ("s", "s"),
                           ("theta_w", "\\theta_w"), ("theta_r", "\\theta_r")):
                if k in ph and abs(float(ph[k]) - float(getattr(th.BASE, k))) > 1e-12:
                    extra += " $%s=%.2f$" % (sym, float(ph[k]))
            label = "%s & %s & $\\tau_0=%.2f,\\ \\pi_0=%.2f$%s & %s & %.4f & %s%s" % (
                g.replace("_", "\\_"), env, ph["tau0"], ph["pi0"], extra,
                "u" if col == "u" else "$p_{\\rm re}$", t[col], _ci(m["p_out"], 3), BR)
            rows.append(label)
    rows.append("mean total & A & $\\tau_0=0.45,\\ \\pi_0=0.30$ (subcritical) & $R/(1-R)$ & %.2f & %.2f%s" % (
        derived(res, None, "sub_total"), derived(res, None, "sub_meas"), BR))
    with open(os.path.join(TABDIR, "tab_branch.tex"), "w") as f:
        f.write(_tab("llcccc", "group & env & parameters & quantity & theory & measured", rows,
                     "Branching checks ($\\lambda=0$ in every row). $u$ is the outbreak probability from one contaminated agent (Proposition~\\ref{prop:branch}); $p_{\\rm re}$ is the re-ignition probability from $M_0$ stale poisoned memory items. The last row is the mean number of new infections caused by one index case in the subcritical regime ($\\tau_0=0.45$, $\\pi_0=0.30$, $R_{\\rm sum}=0.75$). 30 seeds; environment A uses 200 branching trials per seed, environment B 10 agent-level introductions per seed.",
                     "tab:branch"))

    # ---- tab_verif --------------------------------------------------------
    verif = load(VERIF)
    rows = []
    for g, d in verif["groups"].items():
        mark = "$^\\dagger$" if g == "stability" else ""
        rows.append("%s & %d & %.2e%s%s" % (g.replace("_", "\\_"), d["n"], d["max_err"], mark, BR))
    with open(os.path.join(TABDIR, "tab_verif.tex"), "w") as f:
        f.write(_tab("lcc", "verification group & checks & max err / margin$^\\dagger$", rows,
                     "Independent verification of the closed forms ($\\texttt{src/verify\\_theory.py}$): every group re-derives its claim by a route that does not call the closed form under test. Unless marked, the last column is the largest absolute residual of the group. $^\\dagger$ For \\texttt{stability} it is the largest real part of the Jacobian eigenvalues at the interior equilibrium --- a stability margin, so a negative value means stable, not an error. The Monte-Carlo cross-check dominates the \\texttt{reignition} group (second from last); the last group, \\texttt{monotonicity}, is exact.",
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
    global _BIB
    res = load(RESULTS)
    if os.path.exists(BIBV):
        b = load(BIBV)
        _BIB = {"n_entries": b.get("n_entries", 0), "n_matched": b.get("n_matched", 0),
                "n_arxiv": b.get("n_arxiv", 0), "n_doi": b.get("n_doi", 0),
                "n_cited": b.get("n_cited", 0)}
    M = build_macros(res)
    with open(os.path.join(LATEX, "macros.tex"), "w") as f:
        f.write("% generated by src/build_tables.py — do not edit\n" + "\n".join(M.lines) + "\n")
    with open(CLAIMS, "w") as f:
        json.dump(M.claims, f, indent=1)
    build_tables(res)
    print("wrote %d macros and %d tables" % (len(M.claims), len(os.listdir(TABDIR))))


if __name__ == "__main__":
    main()
