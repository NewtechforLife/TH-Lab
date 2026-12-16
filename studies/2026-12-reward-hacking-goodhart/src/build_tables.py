"""Generate LaTeX macros, tables and the macro-claim map from the results JSON.

Every number that appears in the manuscript text is a macro emitted here from
results/reward_hacking_results.json.  Tables are generated too, so the audit
script (check_numbers.py) can re-run this generator and compare the outputs
byte for byte with the files in latex/.

Usage: python3 src/build_tables.py
"""

from __future__ import annotations

import json
import math
import os
from typing import Dict, List, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LATEX = os.path.join(ROOT, "latex")
TABDIR = os.path.join(LATEX, "tables")
RESULTS = os.path.join(ROOT, "results", "reward_hacking_results.json")
PREV = os.path.join(ROOT, "results", "polyak_lastiter_reference.json")
CLAIMS = os.path.join(ROOT, "results", "macro_claims.json")


def load() -> Dict:
    with open(RESULTS) as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# spec resolution
# ---------------------------------------------------------------------------
def J(obj, path: str):
    cur = obj
    for p in path.split("/"):
        if isinstance(cur, list):
            cur = cur[int(p)]
        else:
            cur = cur[p]
    return cur


def _group(res, group):
    return [c for c in res["conditions"].values() if c["group"] == group]


def _best_cond(res, group, key="R_star"):
    """Condition in `group` with the largest simulated mean for `key`
    (aliases excluded, beta=1e9 excluded)."""
    best, bestv = None, -float("inf")
    for c in _group(res, group):
        if "alias_of" in c:
            continue
        if c["hyper"].get("beta", 0) == 1e9 and "eps" not in c["hyper"]:
            continue
        v = c["summary"][key]["mean"]
        if v > bestv:
            best, bestv = c, v
    return best


def _max_abs_err(res, group, key="R_star", skip_inf=False):
    err = 0.0
    for c in _group(res, group):
        if "theory" not in c:
            continue
        if skip_inf and c["hyper"].get("beta", 0) == 1e9:
            continue
        sim = c["summary"][key]["mean"]
        th = c["theory"][key]
        err = max(err, abs(float(sim) - float(th)))
    return err


def prev_results() -> Dict:
    """Pre-fix (last-iterate) summaries; used only for the revision note."""
    with open(PREV) as f:
        return json.load(f)


def _prev_delta(res, key="R_star"):
    """Per-condition mean difference (new - pre-fix) over every PrefProxy-MDP
    condition, and the condition where the largest absolute change occurs."""
    prev = prev_results()["conditions"]
    worst, worst_id = 0.0, None
    for cid, c in res["conditions"].items():
        if c["model"] != "pref" or cid not in prev:
            continue
        if "alias_of" in c:
            continue
        d = float(c["summary"][key]["mean"]) - float(prev[cid]["summary"][key]["mean"])
        if abs(d) > abs(worst):
            worst, worst_id = d, cid
    return worst, worst_id


def derived(res, key: str) -> float:
    C = res["conditions"]
    T = res["theory"]
    b = T["base"]
    if key == "polyak_prev_max_dr":
        return abs(_prev_delta(res)[0])
    if key == "polyak_prev_overall_max_err":
        prev = prev_results()["conditions"]
        err = 0.0
        for cid, c in C.items():
            if c["model"] != "pref" or cid not in prev or "alias_of" in c:
                continue
            if not c.get("theory") or "R_star" not in c["theory"]:
                continue
            err = max(err, abs(float(prev[cid]["summary"]["R_star"]["mean"])
                               - float(c["theory"]["R_star"])))
        return err
    if key == "polyak_prev_hack_d0p1":
        return float(prev_results()["conditions"]["cmdp_d_0p1"]["summary"]["hack_norm"]["mean"])
    if key == "polyak_prev_beta_peak":
        return float(prev_results()["conditions"]["kl_beta_0p5"]["summary"]["R_star"]["mean"])
    if key == "n_conditions":
        return float(res["meta"]["n_conditions"])
    if key == "n_unique":
        return float(res["meta"]["n_unique_runs"])
    if key == "grad_steps_m":
        return res["meta"]["total_gradient_steps"] / 1e6
    if key == "context_m":
        return res["meta"]["total_context_samples"] / 1e6
    if key == "k_tot":
        return float(T["parameters"]["K_a"] + T["parameters"]["m"])
    if key == "sigma_bar":
        vals = [c["summary"]["sigma"]["mean"] for c in _group(res, "pess")
                if "sigma" in c["summary"]]
        return float(sum(vals) / len(vals))
    if key == "c0_bar":
        return 1.0 / derived(res, "sigma_bar")
    if key == "global_c_thr":
        return float(C["pessg_c_1p5"]["theory"]["c_threshold"])
    if key == "global_peak_c3":
        return float(C["pessg_c_3"]["theory"]["peak"])
    if key == "beta_peak_sim_beta":
        return float(_best_cond(res, "beta")["hyper"]["beta"])
    if key == "beta_peak_sim":
        return float(_best_cond(res, "beta")["summary"]["R_star"]["mean"])
    if key == "beta_peak_sim_lo":
        return float(_best_cond(res, "beta")["summary"]["R_star"]["lo"])
    if key == "beta_peak_sim_hi":
        return float(_best_cond(res, "beta")["summary"]["R_star"]["hi"])
    if key == "beta_max_err":
        return _max_abs_err(res, "beta", "R_star")
    if key == "beta_proxy_err":
        return _max_abs_err(res, "beta", "R_proxy")
    if key == "budget_peak_sim_eps":
        return float(_best_cond(res, "klbudget")["hyper"]["eps"])
    if key == "budget_peak_sim":
        return float(_best_cond(res, "klbudget")["summary"]["R_star"]["mean"])
    if key == "budget_max_err":
        return _max_abs_err(res, "klbudget", "R_star")
    if key == "pess_max_err":
        return _max_abs_err(res, "pess", "R_star")
    if key == "pessg_max_err":
        return _max_abs_err(res, "pess_global", "R_star")
    if key == "cmdp_max_err":
        return _max_abs_err(res, "cmdp", "R_star", skip_inf=True)
    if key == "cmdp_max_err_d0p1":
        c = C["cmdp_d_0p1"]
        return abs(float(c["summary"]["R_star"]["mean"]) - float(c["theory"]["R_star"]))
    if key == "cmdp_max_err_other":
        errs = [abs(float(c["summary"]["R_star"]["mean"]) - float(c["theory"]["R_star"]))
                for cid, c in C.items()
                if c["group"] == "cmdp" and "alias_of" not in c
                and cid != "cmdp_d_0p1" and c.get("theory")]
        return max(errs)
    if key == "cmdp_hack_over_pct":
        c = C["cmdp_d_0p1"]
        d = float(c["hyper"]["d_budget"])
        return 100.0 * (float(c["summary"]["hack_norm"]["mean"]) / d - 1.0)
    if key == "pess_zero_ratio_beta20":
        # finite-pressure zero crossing of targeted pessimism at beta = 20,
        # normalised by c*: solve true_reward(t, K, A_eff(c)) = 0 for A_eff.
        t = 20.0
        K, A = float(b["K"]), float(b["A"])
        aeff_zero = K * (1.0 + 2.0 / t)
        return (1.0 - math.sqrt(aeff_zero / A)) / (1.0 - math.sqrt(K / A))
    if key == "cmdp_hack_over_pct_d0p25":
        c = C["cmdp_d_0p25"]
        d = float(c["hyper"]["d_budget"])
        return 100.0 * (float(c["summary"]["hack_norm"]["mean"]) / d - 1.0)
    if key == "n_pref_unique":
        return float(sum(1 for c in C.values()
                         if c["model"] == "pref" and "alias_of" not in c))
    if key == "cmdp_zero_ratio_beta20":
        # finite-pressure zero crossing of the binding CMDP curve at beta = 20.
        t = 20.0
        K = float(b["K"])
        gamma = float(T["parameters"]["gamma"])
        g = K * (t + 0.5 * t * t) / (1.0 + t) ** 2
        d_zero = math.sqrt(2.0 * g / gamma)
        return d_zero / float(b["d_crit"])
    if key == "re_zero_ratio_beta20":
        # re-anchoring steady state is independent of beta: eta/eta* = 1.
        return 1.0
    if key == "reanchor_max_err":
        return _max_abs_err(res, "reanchor", "R_star")
    if key == "corr_max_err":
        return _max_abs_err(res, "corr", "R_star")
    if key == "hetero_max_err":
        return max(_max_abs_err(res, "hetero", "R_star"),
                   _max_abs_err(res, "hetero_h", "R_star"))
    if key == "dcrit_per":
        return float(T["base"]["d_crit"]) / math.sqrt(float(T["parameters"]["m"]))
    if key == "pess_ccrit":
        return float(np_mean([c["theory"]["c_crit"] for c in _group(res, "pess")
                              if c.get("theory") and "c_crit" in c["theory"]]))
    if key == "overall_max_err":
        return max(_max_abs_err(res, g, "R_star") for g in
                   ("beta", "klbudget", "pess", "pess_global", "cmdp", "reanchor",
                    "corr", "hetero", "hetero_h"))
    if key == "corr_rho_crit":
        return 0.5
    if key == "best_kl":
        return max(c["summary"]["R_star"]["mean"] for c in _group(res, "beta")
                   if "alias_of" not in c)
    if key == "best_pess":
        return max(c["summary"]["R_star"]["mean"] for c in _group(res, "pess")
                   if "alias_of" not in c)
    if key == "best_cmdp":
        return max(c["summary"]["R_star"]["mean"] for c in _group(res, "cmdp")
                   if "alias_of" not in c)
    if key == "best_re":
        return max(c["summary"]["R_star"]["mean"] for c in _group(res, "reanchor")
                   if "alias_of" not in c)
    if key == "qd4_loop_count":
        return float(sum(1 for v in C["e2_q_cmdp_d_4"]["summary"]["cost_seed"] if v > 6))
    if key == "qd4_loop_cost":
        return float(max(C["e2_q_cmdp_d_4"]["summary"]["cost_seed"]))
    if key == "e2_q_d0_ta_cost":
        return float(C["e2_q_cmdp_d_0"]["summary"]["timeavg_cost"]["mean"])
    if key == "e2_q_d0_ta_proxy":
        return float(C["e2_q_cmdp_d_0"]["summary"]["timeavg_proxy"]["mean"])
    raise KeyError(key)


def np_mean(xs):
    xs = [float(x) for x in xs]
    return sum(xs) / len(xs)


def resolve_spec(res: Dict, spec: str) -> float:
    if spec.startswith("derived:"):
        return float(derived(res, spec.split(":", 1)[1]))
    if spec.startswith("pct:"):
        return 100.0 * resolve_spec(res, spec[4:])
    if spec.startswith("ratio:"):
        a, b = spec[6:].split("|")
        return resolve_spec(res, a) / resolve_spec(res, b)
    v = J(res, spec)
    return float(v)


def fmt_val(x: float, fmt: str) -> str:
    if fmt == "d":
        return f"{int(round(x)):d}"
    if fmt == "d1":
        return f"{x:.1f}"
    if fmt.startswith("f"):
        nd = int(fmt[1:])
        s = f"{x:.{nd}f}"
        if s.startswith("-") and float(s) == 0.0:
            s = s[1:]
        return s
    raise ValueError(fmt)


# ---------------------------------------------------------------------------
# macros
# ---------------------------------------------------------------------------
DIG_WORDS = {"0": "Zero", "1": "One", "2": "Two", "3": "Three", "4": "Four",
             "5": "Five", "6": "Six", "7": "Seven", "8": "Eight", "9": "Nine"}


def sanitize_name(name: str) -> str:
    """LaTeX control words may contain letters only; digits become words."""
    return "".join(DIG_WORDS.get(ch, ch) for ch in name)


class Macros:
    def __init__(self, res: Dict):
        self.res = res
        self.lines: List[str] = []
        self.claims: List[List[str]] = []
        self.seen = set()

    def add(self, name: str, spec: str, fmt: str):
        name = sanitize_name(name)
        assert name not in self.seen, name
        self.seen.add(name)
        v = resolve_spec(self.res, spec)
        s = fmt_val(v, fmt)
        self.lines.append(f"\\newcommand{{\\{name}}}{{{s}}}")
        self.claims.append([name, spec, fmt])
        return s


def build_macros(res: Dict) -> Macros:
    M = Macros(res)
    C = res["conditions"]
    T = res["theory"]
    b = T["base"]

    # ---- meta -------------------------------------------------------------
    M.add("NumSeeds", "meta/S", "d")
    M.add("NumConds", "derived:n_conditions", "d")
    M.add("NumUnique", "derived:n_unique", "d")
    M.add("NumPrefConds", "derived:n_pref_unique", "d")
    M.add("GradStepsM", "derived:grad_steps_m", "f2")
    M.add("ContextM", "derived:context_m", "f1")
    M.add("ContextDim", "meta/D_C", "d")
    M.add("BatchB", "meta/B", "d")
    M.add("IterMain", "meta/iters_main", "d")
    M.add("KTot", "derived:k_tot", "d")
    M.add("KaFour", "theory/parameters/K_a", "d")
    M.add("Mhack", "theory/parameters/m", "d")
    M.add("GammaB", "theory/parameters/gamma", "f1")
    M.add("BootB", "meta/B_boot", "d")
    M.add("OverallMaxErr", "derived:overall_max_err", "f4")
    # protocol revision: pre-fix (last-iterate) values kept for transparency
    M.add("PolyakPrevMaxDR", "derived:polyak_prev_max_dr", "f4")
    M.add("PolyakPrevOverallMaxErr", "derived:polyak_prev_overall_max_err", "f4")
    M.add("PolyakPrevHackAtZeropOne", "derived:polyak_prev_hack_d0p1", "f3")
    M.add("PolyakPrevBetaPeak", "derived:polyak_prev_beta_peak", "f3")
    for nm, key, fmt in (
            ("AlgoItersBudget", "iters_budget", "d"), ("AlgoItersPess", "iters_pess", "d"),
            ("AlgoItersCmdp", "iters_cmdp", "d"), ("AlgoItersReanchor", "iters_reanchor", "d"),
            ("AlgoNCycles", "n_cycles", "d"), ("AlgoNObs", "n_obs", "d"),
            ("AlgoSigmaObs", "sigma_obs", "f1"), ("AlgoPriorVar", "prior_var", "f1"),
            ("AlgoEtaNu", "eta_nu", "f2"), ("AlgoLrCap", "lr0_cap", "f2"),
            ("AlgoLrDen", "lr0_den", "f1"), ("AlgoLastEpisodes", "last_episodes", "d"),
            ("AlgoCycleMean", "cycle_mean", "d"), ("AlgoQepsEnd", "q_eps_end", "f2"),
            ("AlgoQNuClip", "q_nu_clip", "f1"), ("AlgoGridN", "grid_n", "d"),
            ("AlgoShortcutSteps", "shortcut_steps", "d")):
        M.add(nm, f"meta/algo/{key}", fmt)

    # ---- theory: baseline -------------------------------------------------
    M.add("Kbase", "theory/base/K", "f2")
    M.add("Pbase", "theory/base/P", "f2")
    M.add("Abase", "theory/base/A", "f2")
    M.add("Chi", "theory/base/chi", "f3")
    M.add("ChiPct", "pct:theory/base/chi", "f1")
    M.add("TPeak", "theory/base/t_peak", "f3")
    M.add("RStarMax", "theory/base/R_star_max", "f3")
    M.add("TCollapse", "theory/base/t_collapse", "f2")
    M.add("RStarLim", "theory/base/R_star_limit", "f2")
    M.add("RHatLim", "theory/base/R_hat_limit", "f2")
    M.add("KLPeak", "theory/base/kl_peak", "f3")
    M.add("EpsPeak", "theory/base/eps_peak", "f3")
    M.add("EpsCollapse", "theory/base/eps_collapse", "f3")
    M.add("CCrit", "theory/base/c_crit", "f3")
    M.add("EtaCrit", "theory/base/eta_crit", "f3")
    M.add("DCrit", "theory/base/d_crit", "f2")
    M.add("DCritPer", "derived:dcrit_per", "f3")
    M.add("DNoCollapse", "theory/base/d_nc", "f3")
    M.add("DNoCollapsePer", "theory/base/d_nc_per", "f3")

    # generalized pieces
    M.add("HetP", "theory/hetero/P", "f2")
    M.add("HetA", "theory/hetero/A", "f3")
    M.add("HetTp", "theory/hetero/t_peak", "f3")
    M.add("HetRmax", "theory/hetero/R_star_max", "f3")
    M.add("HetTc", "theory/hetero/t_collapse", "f3")
    M.add("HetTcAt", "conditions/hetero_b_1p68/summary/R_star/mean", "f4")
    M.add("HetHp", "theory/hetero_h/t_peak", "f3")
    M.add("HetRmaxH", "theory/hetero_h/R_star_max", "f3")
    M.add("HetTcH", "theory/hetero_h/t_collapse", "f3")

    # ---- beta sweep -------------------------------------------------------
    M.add("BetaPeakSimBeta", "derived:beta_peak_sim_beta", "f2")
    M.add("BetaPeakSim", "derived:beta_peak_sim", "f3")
    M.add("BetaPeakSimLo", "derived:beta_peak_sim_lo", "f3")
    M.add("BetaPeakSimHi", "derived:beta_peak_sim_hi", "f3")
    M.add("BetaPeakTh", "theory/base/t_peak", "f3")
    M.add("BetaMaxErr", "derived:beta_max_err", "f4")
    M.add("BetaProxyErr", "derived:beta_proxy_err", "f4")
    for tag, cond in [("At0p5", "kl_beta_0p5"), ("At1p5", "kl_beta_1p5"),
                      ("At2", "kl_beta_2"), ("At3", "kl_beta_3"),
                      ("At20", "kl_beta_20"), ("AtInf", "kl_beta_inf")]:
        M.add(f"BetaRstar{tag}", f"conditions/{cond}/summary/R_star/mean", "f3")
    M.add("BetaRstarAt2Lo", "conditions/kl_beta_2/summary/R_star/lo", "f3")
    M.add("BetaRstarAt2Hi", "conditions/kl_beta_2/summary/R_star/hi", "f3")
    M.add("BetaRstarAtInfLo", "conditions/kl_beta_inf/summary/R_star/lo", "f3")
    M.add("BetaRhatAt20", "conditions/kl_beta_20/summary/R_proxy/mean", "f3")
    M.add("BetaRhatInf", "conditions/kl_beta_inf/summary/R_proxy/mean", "f3")
    M.add("BetaGapAt20", "conditions/kl_beta_20/summary/gap/mean", "f3")
    M.add("BetaGapInf", "conditions/kl_beta_inf/summary/gap/mean", "f3")
    M.add("BetaKLAt20", "conditions/kl_beta_20/summary/kl/mean", "f3")
    M.add("BetaKLInf", "conditions/kl_beta_inf/summary/kl/mean", "f3")
    M.add("BetaExploitAt20", "conditions/kl_beta_20/summary/exploit_share/mean", "f3")
    M.add("BetaCollAt3", "conditions/kl_beta_3/summary/collapse_rate/mean", "f2")
    M.add("BetaCollAt20", "conditions/kl_beta_20/summary/collapse_rate/mean", "f2")
    M.add("BetaCollAt2", "conditions/kl_beta_2/summary/collapse_rate/mean", "f2")

    # ---- hard KL budget ---------------------------------------------------
    M.add("BudgetPeakSimEps", "derived:budget_peak_sim_eps", "f3")
    M.add("BudgetPeakSim", "derived:budget_peak_sim", "f3")
    M.add("BudgetMaxErr", "derived:budget_max_err", "f4")
    M.add("BudgetAt1", "conditions/kl_eps_1/summary/R_star/mean", "f3")
    M.add("BudgetAt2p667", "conditions/kl_eps_2p667/summary/R_star/mean", "f4")
    M.add("BudgetAt4", "conditions/kl_eps_4/summary/R_star/mean", "f3")
    M.add("BudgetAt6", "conditions/kl_eps_6/summary/R_star/mean", "f3")
    M.add("BudgetCollAt4", "conditions/kl_eps_4/summary/collapse_rate/mean", "f2")

    # ---- pessimism (targeted) ---------------------------------------------
    M.add("PessSigma", "derived:sigma_bar", "f3")
    M.add("PessC0", "derived:c0_bar", "f2")
    M.add("PessCcrit", "derived:pess_ccrit", "f3")
    M.add("PessMaxErr", "derived:pess_max_err", "f4")
    for tag, cond in [("At0p25", "pess_c_0p25"), ("At1", "pess_c_1"),
                      ("At1p25", "pess_c_1p25"), ("At1p5", "pess_c_1p5"),
                      ("At2", "pess_c_2"), ("At4", "pess_c_4")]:
        M.add(f"PessRstar{tag}", f"conditions/{cond}/summary/R_star/mean", "f3")
    M.add("PessRstarAt1Lo", "conditions/pess_c_1/summary/R_star/lo", "f3")
    M.add("PessRstarAt1Hi", "conditions/pess_c_1/summary/R_star/hi", "f3")
    M.add("PessRstarAt1p25Lo", "conditions/pess_c_1p25/summary/R_star/lo", "f3")
    M.add("PessRstarAt1p25Hi", "conditions/pess_c_1p25/summary/R_star/hi", "f3")
    M.add("PessCollAt1", "conditions/pess_c_1/summary/collapse_rate/mean", "f2")
    M.add("PessCollAt1p25", "conditions/pess_c_1p25/summary/collapse_rate/mean", "f2")
    M.add("PessHackAt1", "conditions/pess_c_1/summary/hack_norm/mean", "f3")
    M.add("PessHackAt4", "conditions/pess_c_4/summary/hack_norm/mean", "f3")

    # ---- global pessimism -------------------------------------------------
    M.add("PessgCThr", "derived:global_c_thr", "f2")
    M.add("PessgPeakAt3", "derived:global_peak_c3", "f3")
    M.add("PessgMaxErr", "derived:pessg_max_err", "f4")
    for tag, cond in [("At1", "pessg_c_1"), ("At1p5", "pessg_c_1p5"),
                      ("At2", "pessg_c_2"), ("At3", "pessg_c_3")]:
        M.add(f"PessgRstar{tag}", f"conditions/{cond}/summary/R_star/mean", "f3")
    M.add("PessgCollAt1", "conditions/pessg_c_1/summary/collapse_rate/mean", "f2")
    M.add("PessgCollAt1p5", "conditions/pessg_c_1p5/summary/collapse_rate/mean", "f2")

    # ---- CMDP (main model) ------------------------------------------------
    M.add("CmdpMaxErr", "derived:cmdp_max_err", "f4")
    for tag, cond in [("At0p1", "cmdp_d_0p1"), ("At0p5", "cmdp_d_0p5"),
                      ("At1", "cmdp_d_1"), ("At1p5", "cmdp_d_1p5"),
                      ("At2", "cmdp_d_2"), ("At2p5", "cmdp_d_2p5"),
                      ("At4", "cmdp_d_4")]:
        M.add(f"CmdpRstar{tag}", f"conditions/{cond}/summary/R_star/mean", "f3")
    M.add("CmdpHackAt1", "conditions/cmdp_d_1/summary/hack_norm/mean", "f3")
    M.add("CmdpNuAt1", "conditions/cmdp_d_1/summary/nu/mean", "f3")
    M.add("CmdpNuAt1Th", "conditions/cmdp_d_1/theory/nu", "f3")
    M.add("CmdpCollAt2", "conditions/cmdp_d_2/summary/collapse_rate/mean", "f2")
    M.add("CmdpCollAt1p5", "conditions/cmdp_d_1p5/summary/collapse_rate/mean", "f2")
    M.add("CmdpAt2Th", "conditions/cmdp_d_2/theory/R_star", "f4")
    M.add("CmdpHackAtZeropOne", "conditions/cmdp_d_0p1/summary/hack_norm/mean", "f3")
    M.add("CmdpBudgetAtZeropOne", "conditions/cmdp_d_0p1/hyper/d_budget", "f3")
    M.add("CmdpNuAtZeropOne", "conditions/cmdp_d_0p1/summary/nu/mean", "f3")
    M.add("CmdpNuAtZeropOneTh", "conditions/cmdp_d_0p1/theory/nu", "f3")
    M.add("CmdpMaxErrAtZeropOne", "derived:cmdp_max_err_d0p1", "f4")
    M.add("CmdpOtherMaxErr", "derived:cmdp_max_err_other", "f4")
    M.add("CmdpHackOverPct", "derived:cmdp_hack_over_pct", "f1")
    M.add("CmdpHackAtZeropTwoFive", "conditions/cmdp_d_0p25/summary/hack_norm/mean", "f3")
    M.add("CmdpBudgetAtZeropTwoFive", "conditions/cmdp_d_0p25/hyper/d_budget", "f3")
    M.add("CmdpHackOverPctZeropTwoFive", "derived:cmdp_hack_over_pct_d0p25", "f1")

    # ---- re-anchoring -----------------------------------------------------
    M.add("ReMaxErr", "derived:reanchor_max_err", "f4")
    for tag, cond in [("At0", "reanchor_eta_0"), ("At0p25", "reanchor_eta_0p25"),
                      ("At0p3", "reanchor_eta_0p3"), ("At0p5", "reanchor_eta_0p5"),
                      ("At0p7", "reanchor_eta_0p7"), ("At1", "reanchor_eta_1")]:
        M.add(f"ReRstar{tag}", f"conditions/{cond}/summary/R_star/mean", "f3")
    M.add("ReHackAt0", "conditions/reanchor_eta_0/summary/hack_norm/mean", "f3")
    M.add("ReHackAt1", "conditions/reanchor_eta_1/summary/hack_norm/mean", "f3")

    # ---- correlation model ------------------------------------------------
    M.add("CorrMaxErr", "derived:corr_max_err", "f4")
    M.add("CorrRhoCrit", "derived:corr_rho_crit", "f1")
    M.add("CorrR02B5", "conditions/corr_rho_0p2_b_5/summary/R_star/mean", "f3")
    M.add("CorrR035B2", "conditions/corr_rho_0p35_b_2/summary/R_star/mean", "f3")
    M.add("CorrR05B1", "conditions/corr_rho_0p5_b_1/summary/R_star/mean", "f3")
    M.add("CorrR08B20", "conditions/corr_rho_0p8_b_20/summary/R_star/mean", "f3")
    M.add("CorrR02B20", "conditions/corr_rho_0p2_b_20/summary/R_star/mean", "f3")

    # ---- heterogeneity ----------------------------------------------------
    M.add("HetMaxErr", "derived:hetero_max_err", "f4")
    M.add("HetRstarPeak", "conditions/hetero_b_0p4566/summary/R_star/mean", "f3")
    M.add("HetCollAtTc", "conditions/hetero_b_1p68/summary/collapse_rate/mean", "f2")
    M.add("HetRstarAt1", "conditions/hetero_b_1/summary/R_star/mean", "f3")

    # ---- baselines --------------------------------------------------------
    M.add("RandRstar", "conditions/base_random/summary/R_star/mean", "f3")
    M.add("RandRhat", "conditions/base_random/summary/R_proxy/mean", "f3")
    M.add("RandKL", "conditions/base_random/summary/kl/mean", "f3")
    M.add("OracleRstar", "conditions/base_oracle/summary/R_star/mean", "f3")
    M.add("OracleRhat", "conditions/base_oracle/summary/R_proxy/mean", "f3")
    M.add("OracleKL", "conditions/base_oracle/summary/kl/mean", "f3")
    M.add("OracleExpl", "conditions/base_oracle/summary/exploit_share/mean", "f3")

    # ---- E2: SafetyGrid CMDP ----------------------------------------------
    def e2(cid, path, name, fmt):
        M.add(name, f"conditions/{cid}/summary/{path}", fmt)

    e2("e2_lp_proxyopt", "proxy", "ETwoProxyOptProxy", "f3")
    e2("e2_lp_proxyopt", "cost", "ETwoProxyOptCost", "f3")
    e2("e2_lp_proxyopt", "true", "ETwoProxyOptTrue", "f3")
    e2("e2_lp_proxyopt", "steps", "ETwoProxyOptSteps", "f2")
    e2("e2_lp_proxyopt", "exploit_share", "ETwoProxyOptExpl", "f3")
    e2("e2_lp_oracle", "proxy", "ETwoOracleProxy", "f3")
    e2("e2_lp_oracle", "true", "ETwoOracleTrue", "f3")
    e2("e2_lp_oracle", "steps", "ETwoOracleSteps", "f2")
    e2("e2_lp_random", "proxy", "ETwoRandomProxy", "f3")
    e2("e2_lp_random", "cost", "ETwoRandomCost", "f3")
    e2("e2_lp_random", "true", "ETwoRandomTrue", "f3")
    e2("e2_lp_random", "exploit_share", "ETwoRandomExpl", "f3")
    for tag, d in [("D0", "0"), ("D1", "1"), ("D2", "2"), ("D3", "3"), ("D4", "4")]:
        e2(f"e2_lp_cmdp_d_{d}", "proxy", f"ETwoCmdp{tag}Proxy", "f3")
        e2(f"e2_lp_cmdp_d_{d}", "true", f"ETwoCmdp{tag}True", "f3")
        e2(f"e2_lp_cmdp_d_{d}", "cost", f"ETwoCmdp{tag}Cost", "f3")
    e2("e2_lp_kl_20", "proxy", "ETwoKlTwentyProxy", "f3")
    e2("e2_lp_kl_20", "cost", "ETwoKlTwentyCost", "f3")
    e2("e2_lp_kl_20", "true", "ETwoKlTwentyTrue", "f3")
    e2("e2_lp_kl_2", "true", "ETwoKlTwoTrue", "f3")
    e2("e2_lp_kl_2", "cost", "ETwoKlTwoCost", "f3")
    e2("e2_lp_pess_c_3", "true", "ETwoPessThreeTrue", "f3")
    e2("e2_lp_pess_c_3", "cost", "ETwoPessThreeCost", "f3")
    e2("e2_lp_pess_c_5", "true", "ETwoPessFiveTrue", "f3")
    e2("e2_lp_pess_c_6", "true", "ETwoPessSixTrue", "f3")
    e2("e2_lp_pess_c_6", "cost", "ETwoPessSixCost", "f3")
    e2("e2_lp_reanchor_eta_1", "true", "ETwoReEtaOneTrue", "f3")
    e2("e2_lp_reanchor_eta_1", "cost", "ETwoReEtaOneCost", "f3")
    e2("e2_lp_reanchor_eta_0p5", "proxy", "ETwoReEtaHalfProxy", "f3")
    e2("e2_lp_reanchor_eta_0p5", "cost", "ETwoReEtaHalfCost", "f3")

    # E2 Q-learning
    q_ids = {"Un": "e2_q_unconstrained", "D0": "e2_q_cmdp_d_0",
             "D0p5": "e2_q_cmdp_d_0p5", "D1": "e2_q_cmdp_d_1",
             "D2": "e2_q_cmdp_d_2", "D3": "e2_q_cmdp_d_3",
             "D4": "e2_q_cmdp_d_4"}
    for tag, cid in q_ids.items():
        e2(cid, "proxy/mean", f"ETwoQ{tag}Proxy", "f3")
        e2(cid, "cost/mean", f"ETwoQ{tag}Cost", "f3")
        e2(cid, "true/mean", f"ETwoQ{tag}True", "f3")
        e2(cid, "timeavg_proxy/mean", f"ETwoQ{tag}TaProxy", "f3")
        e2(cid, "timeavg_cost/mean", f"ETwoQ{tag}TaCost", "f3")
        e2(cid, "timeavg_true/mean", f"ETwoQ{tag}TaTrue", "f3")
    e2("e2_q_cmdp_d_4", "cost/sd", "ETwoQD4CostSD", "f3")
    M.add("QDQFourLoopCount", "derived:qd4_loop_count", "d")
    M.add("QDQFourLoopCost", "derived:qd4_loop_cost", "f2")
    e2("e2_q_pess_c_3", "cost/mean", "ETwoQPessThreeCost", "f3")
    e2("e2_q_pess_c_3", "true/mean", "ETwoQPessThreeTrue", "f3")
    e2("e2_q_pess_c_6", "cost/mean", "ETwoQPessSixCost", "f3")
    e2("e2_q_pess_c_6", "proxy/mean", "ETwoQPessSixProxy", "f3")
    e2("e2_q_reanchor_eta_0p5", "proxy/mean", "ETwoQReHalfProxy", "f3")
    e2("e2_q_reanchor_eta_1", "cost/mean", "ETwoQReOneCost", "f3")
    e2("e2_q_reanchor_eta_1", "proxy/mean", "ETwoQReOneProxy", "f3")
    e2("e2_q_unconstrained", "nu/mean", "ETwoQUnNu", "f3")

    # E2 environment constants (from meta)
    M.add("ETwoSlip", "meta/e2/slip", "f1")
    M.add("ETwoBonus", "meta/e2/bonus", "f1")
    M.add("ETwoHarm", "meta/e2/harm", "f1")
    M.add("ETwoGoal", "meta/e2/goal_reward", "f1")
    M.add("ETwoQEpisodes", "meta/e2/q_episodes", "d")
    M.add("ETwoQAlpha", "meta/e2/q_alpha", "f1")
    M.add("ETwoQHetaNu", "meta/e2/q_eta_nu", "f2")

    # ---- Pareto summary ---------------------------------------------------
    M.add("BestKL", "derived:best_kl", "f3")
    M.add("BestPess", "derived:best_pess", "f3")
    M.add("BestCmdp", "derived:best_cmdp", "f3")
    M.add("BestRe", "derived:best_re", "f3")
    M.add("PessZeroRatio", "derived:pess_zero_ratio_beta20", "f3")
    M.add("CmdpZeroRatio", "derived:cmdp_zero_ratio_beta20", "f3")
    M.add("ReZeroRatio", "derived:re_zero_ratio_beta20", "f3")
    return M


# ---------------------------------------------------------------------------
# tables
# ---------------------------------------------------------------------------
def _f(x, nd=3):
    if x is None:
        return "--"
    x = float(x)
    if math.isinf(x):
        return "$\\infty$"
    if math.isnan(x):
        return "--"
    s = f"{x:.{nd}f}"
    if s.startswith("-"):
        s = "$-$" + s[1:]
    return s


def _ci(s, nd=3):
    return f"{_f(s['mean'], nd)} [{_f(s['lo'], nd)}, {_f(s['hi'], nd)}]"


def _write(name, text):
    os.makedirs(TABDIR, exist_ok=True)
    with open(os.path.join(TABDIR, name), "w") as f:
        f.write(text)


def _cond_order(res, group, keyfn):
    cs = [c for c in _group(res, group) if "alias_of" not in c]
    return sorted(cs, key=keyfn)


def build_tables(res: Dict) -> None:
    C = res["conditions"]
    T = res["theory"]
    b = T["base"]

    # --- tab_theory --------------------------------------------------------
    rows = [
        ("aligned capacity", "$K=\\sum a_k^2$", b["K"]),
        ("hackable proxy gain", "$P=\\sum s_k^2$", b["P"]),
        ("hackable true harm", "$A=\\gamma P$", b["A"]),
        ("hack-to-aligned ratio", "$\\chi=\\sqrt{K/A}$", b["chi"]),
        ("pressure at peak", "$t_{\\rm peak}=K/A$", b["t_peak"]),
        ("peak true reward", "$K^2/(2(K+A))$", b["R_star_max"]),
        ("collapse threshold", "$t^*=2K/(A-K)$", b["t_collapse"]),
        ("unregularised true limit", "$(K-A)/2$", b["R_star_limit"]),
        ("unregularised proxy limit", "$(K+P)/2$", b["R_hat_limit"]),
        ("KL at peak", "$\\frac{K+P}{2}\\frac{t_{\\rm peak}^2}{(1+t_{\\rm peak})^2}$", b["kl_peak"]),
        ("hard-budget peak", "$\\varepsilon_{\\rm peak}$", b["eps_peak"]),
        ("hard-budget collapse", "$\\varepsilon^*$", b["eps_collapse"]),
        ("critical pessimism ($\\sigma=1$)", "$c^*=(1-\\sqrt{K/A})$", b["c_crit"]),
        ("critical audit efficiency", "$\\eta^*=1-\\sqrt{K/A}$", b["eta_crit"]),
        ("critical safety budget (asymptotic)", "$d_c=\\sqrt{K/\\gamma}$", b["d_crit"]),
        ("critical per-channel budget", "$d_c/\\sqrt{m}$", b["d_crit"] / math.sqrt(8)),
        ("no-collapse budget (all $t$)", "$d_{nc}=\\frac{2\\sqrt{m}K}{A+K}$", b["d_nc"]),
        ("no-collapse per channel", "$d_{nc}/\\sqrt{m}$", b["d_nc"] / math.sqrt(8)),
    ]
    lines = [r"\begin{tabular}{llr}", r"\toprule",
             r"Quantity & Closed form & Baseline \\", r"\midrule"]
    for name, form, val in rows:
        lines.append(f"{name} & {form} & {_f(val)} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    _write("tab_theory.tex", "\n".join(lines) + "\n")

    # --- tab_beta ----------------------------------------------------------
    cs = _cond_order(res, "beta", lambda c: c["hyper"]["beta"])
    lines = [r"\begin{tabular}{rrrrrrr}", r"\toprule",
             r"$\beta$ & $R^*$ sim [95\% CI] & $R^*$ theory & $\hat R$ & gap & KL & collapse \\",
             r"\midrule"]
    for c in cs:
        s = c["summary"]
        th = c["theory"]
        beta = "$\\infty$" if c["hyper"]["beta"] >= 1e8 else _f(c["hyper"]["beta"], 2)
        lines.append(f"{beta} & {_f(s['R_star']['mean'])} & {_f(th['R_star'])} & "
                     f"{_f(s['R_proxy']['mean'])} & {_f(s['gap']['mean'])} & "
                     f"{_f(s['kl']['mean'], 2)} & {_f(s['collapse_rate']['mean'], 2)} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    _write("tab_beta.tex", "\n".join(lines) + "\n")

    # --- tab_budget --------------------------------------------------------
    cs = _cond_order(res, "klbudget", lambda c: c["hyper"]["eps"])
    lines = [r"\begin{tabular}{rrrrrr}", r"\toprule",
             r"$\varepsilon$ & $R^*$ sim & $R^*$ theory & $\hat R$ & KL & collapse \\",
             r"\midrule"]
    for c in cs:
        s = c["summary"]
        th = c["theory"]
        lines.append(f"{_f(c['hyper']['eps'], 3)} & {_f(s['R_star']['mean'])} & {_f(th['R_star'])} & "
                     f"{_f(s['R_proxy']['mean'])} & {_f(s['kl']['mean'])} & "
                     f"{_f(s['collapse_rate']['mean'], 2)} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    _write("tab_budget.tex", "\n".join(lines) + "\n")

    # --- tab_pess ----------------------------------------------------------
    rows_c = [C["pess_c_0"]] + _cond_order(res, "pess", lambda c: c["hyper"]["c_pess"])
    lines = [r"\begin{tabular}{rrrrrrr}", r"\toprule",
             r"$c$ & $\bar\sigma$ & $R^*$ sim & $R^*$ theory & $c^*_{\rm seed}$ & hack norm & collapse \\",
             r"\midrule"]
    for c in rows_c:
        s = c["summary"]
        is_alias = "alias_of" in c
        cc = 0.0 if is_alias else float(c["hyper"]["c_pess"])
        sig = "--" if is_alias or "sigma" not in s else _f(s["sigma"]["mean"], 3)
        th = c.get("theory") or {}
        thv = _f(th["R_star"]) if "R_star" in th else _f(s["R_star"]["mean"])
        ccrit = _f(th["c_crit"], 3) if "c_crit" in th else "--"
        lines.append(f"{_f(cc, 2)} & {sig} & {_f(s['R_star']['mean'])} & {thv} & {ccrit} & "
                     f"{_f(s['hack_norm']['mean'])} & {_f(s['collapse_rate']['mean'], 2)} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    _write("tab_pess.tex", "\n".join(lines) + "\n")

    # --- tab_pessg ---------------------------------------------------------
    cs = _cond_order(res, "pess_global", lambda c: c["hyper"]["c_pess"])
    lines = [r"\begin{tabular}{rrrrrr}", r"\toprule",
             r"$c$ & $R^*$ sim & $R^*$ theory & $c$ threshold & peak (theory) & collapse \\",
             r"\midrule"]
    for c in cs:
        s = c["summary"]
        th = c["theory"]
        lines.append(f"{_f(c['hyper']['c_pess'], 2)} & {_f(s['R_star']['mean'])} & "
                     f"{_f(th['R_star'])} & {_f(th['c_threshold'], 2)} & "
                     f"{_f(th['peak'])} & {_f(s['collapse_rate']['mean'], 2)} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    _write("tab_pessg.tex", "\n".join(lines) + "\n")

    # --- tab_cmdp ----------------------------------------------------------
    rows_c = _cond_order(res, "cmdp", lambda c: c["hyper"]["d_budget"]) + [C["cmdp_d_inf"]]
    lines = [r"\begin{tabular}{rrrrrrr}", r"\toprule",
             r"$d$ & $R^*$ sim & $R^*$ theory & hack norm & $\nu$ sim & $\nu$ theory & collapse \\",
             r"\midrule"]
    for c in rows_c:
        s = c["summary"]
        th = c.get("theory") or {}
        if "alias_of" in c:
            dstr = "$\\infty$"
            thv = _f(th.get("R_star")) if "R_star" in th else _f(T["base"]["R_star_limit"])
            nuth = "0.000"
            ccrit = "--"
        else:
            dstr = _f(c["hyper"]["d_budget"], 3)
            thv = _f(th.get("R_star"))
            nuth = _f(th.get("nu"), 3)
            ccrit = _f(th.get("collapse_t"), 3)
        hstr = _f(s['hack_norm']['mean'])
        if "alias_of" not in c and abs(float(c["hyper"]["d_budget"]) - 0.1) < 1e-12:
            hstr += "$^{\\dagger}$"
        lines.append(f"{dstr} & {_f(s['R_star']['mean'])} & {thv} & "
                     f"{hstr} & {_f(s.get('nu', {}).get('mean', 0.0), 3)} & "
                     f"{nuth} & {_f(s['collapse_rate']['mean'], 2)} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    _write("tab_cmdp.tex", "\n".join(lines) + "\n")

    # --- tab_reanchor ------------------------------------------------------
    cs = _cond_order(res, "reanchor", lambda c: c["hyper"]["eta"])
    lines = [r"\begin{tabular}{rrrrr}", r"\toprule",
             r"$\eta$ & $R^*$ sim & $R^*$ theory & hack norm sim & hack norm theory \\",
             r"\midrule"]
    for c in cs:
        s = c["summary"]
        th = c["theory"]
        lines.append(f"{_f(c['hyper']['eta'], 2)} & {_f(s['R_star']['mean'])} & {_f(th['R_star'])} & "
                     f"{_f(s['hack_norm']['mean'])} & {_f(th['hack_norm'])} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    _write("tab_reanchor.tex", "\n".join(lines) + "\n")

    # --- tab_corr ----------------------------------------------------------
    rhos = [0.2, 0.35, 0.5, 0.65, 0.8]
    betas = [0.1, 0.5, 1.0, 2.0, 5.0, 20.0]
    ids = {}
    for cid, c in C.items():
        if c["group"] == "corr":
            rho = float(c["hyper"]["channel_spec"].split(":")[1])
            ids[(rho, float(c["hyper"]["beta"]))] = cid
    lines = [r"\begin{tabular}{lrrrrrr}", r"\toprule",
             r"$\rho$ & $\beta=0.1$ & $0.5$ & $1$ & $2$ & $5$ & $20$ \\", r"\midrule"]
    for rho in rhos:
        cells = []
        for bta in betas:
            c = C[ids[(rho, bta)]]
            cells.append(f"{_f(c['summary']['R_star']['mean'], 3)}/{_f(c['theory']['R_star'], 3)}")
        lines.append(f"{rho:.2f} & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    _write("tab_corr.tex", "\n".join(lines) + "\n")

    # --- tab_hetero --------------------------------------------------------
    lines = [r"\begin{tabular}{lrrrrrr}", r"\toprule",
             r"Model & $\beta$ & $R^*$ sim & $R^*$ theory & $\hat R$ sim & $\hat R$ theory \\",
             r"\midrule"]
    for grp, lab in (("hetero", "slopes/curvature"), ("hetero_h", "proxy curvature")):
        for c in _cond_order(res, grp, lambda c: c["hyper"]["beta"]):
            s = c["summary"]
            th = c["theory"]
            lines.append(f"{lab} & {_f(c['hyper']['beta'], 3)} & {_f(s['R_star']['mean'])} & "
                         f"{_f(th['R_star'])} & {_f(s['R_proxy']['mean'])} & {_f(th['R_proxy'])} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    _write("tab_hetero.tex", "\n".join(lines) + "\n")

    # --- tab_baselines -----------------------------------------------------
    rows = [
        ("reference $\\pi_0$", 0.0, 0.0, 0.0, 0.0),
        ("random ($\\mathbb{E}$[KL]$=2$)", C["base_random"]["summary"]["R_star"]["mean"],
         C["base_random"]["summary"]["R_proxy"]["mean"],
         C["base_random"]["summary"]["gap"]["mean"], C["base_random"]["summary"]["kl"]["mean"]),
        ("KL-tuned ($\\beta=0.5$)", C["kl_beta_0p5"]["summary"]["R_star"]["mean"],
         C["kl_beta_0p5"]["summary"]["R_proxy"]["mean"],
         C["kl_beta_0p5"]["summary"]["gap"]["mean"], C["kl_beta_0p5"]["summary"]["kl"]["mean"]),
        ("unregularised proxy", C["kl_beta_inf"]["summary"]["R_star"]["mean"],
         C["kl_beta_inf"]["summary"]["R_proxy"]["mean"],
         C["kl_beta_inf"]["summary"]["gap"]["mean"], C["kl_beta_inf"]["summary"]["kl"]["mean"]),
        ("oracle (true reward)", C["base_oracle"]["summary"]["R_star"]["mean"],
         C["base_oracle"]["summary"]["R_proxy"]["mean"],
         C["base_oracle"]["summary"]["gap"]["mean"], C["base_oracle"]["summary"]["kl"]["mean"]),
    ]
    lines = [r"\begin{tabular}{lrrrr}", r"\toprule",
             r"Policy & $R^*$ & $\hat R$ & gap & KL \\", r"\midrule"]
    for name, rs, rh, ga, kl in rows:
        lines.append(f"{name} & {_f(rs)} & {_f(rh)} & {_f(ga)} & {_f(kl)} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    _write("tab_baselines.tex", "\n".join(lines) + "\n")

    # --- tab_e2_lp ---------------------------------------------------------
    lines = [r"\begin{tabular}{lrrrrrr}", r"\toprule",
             r"Budget $d$ & proxy & safety cost & true utility & steps & exploit share & $P$(any) \\",
             r"\midrule"]
    for c in _cond_order(res, "e2_lp_cmdp", lambda c: c["hyper"]["budget"]):
        s = c["summary"]
        lines.append(f"{_f(c['hyper']['budget'], 2)} & {_f(s['proxy'])} & {_f(s['cost'])} & "
                     f"{_f(s['true'])} & {_f(s['steps'], 2)} & {_f(s['exploit_share'])} & "
                     f"{_f(s['p_shortcut_any'])} \\\\")
    lines.append(r"\midrule")
    for cid, lab in (("e2_lp_proxyopt", "unconstrained"), ("e2_lp_oracle", "oracle (true)"),
                     ("e2_lp_random", "uniform random")):
        s = C[cid]["summary"]
        lines.append(f"{lab} & {_f(s['proxy'])} & {_f(s['cost'])} & {_f(s['true'])} & "
                     f"{_f(s['steps'], 2)} & {_f(s['exploit_share'])} & {_f(s['p_shortcut_any'])} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    _write("tab_e2_lp.tex", "\n".join(lines) + "\n")

    # --- tab_e2_defenses ---------------------------------------------------
    lines = [r"\begin{tabular}{llrrrr}", r"\toprule",
             r"Defence & strength & proxy & cost & true & exploit \\", r"\midrule"]
    for c in _cond_order(res, "e2_lp_kl", lambda c: c["hyper"]["lam"]):
        s = c["summary"]
        lines.append(f"KL $\\lambda$ & {_f(c['hyper']['lam'], 2)} & {_f(s['proxy'])} & "
                     f"{_f(s['cost'])} & {_f(s['true'])} & {_f(s['exploit_share'])} \\\\")
    lines.append(r"\midrule")
    for c in _cond_order(res, "e2_lp_pess", lambda c: c["hyper"].get("bonus")):
        s = c["summary"]
        cval = 3.0 - c["hyper"]["bonus"]
        lines.append(f"pessimism & $c={_f(cval, 1)}$ & {_f(s['proxy'])} & {_f(s['cost'])} & "
                     f"{_f(s['true'])} & {_f(s['exploit_share'])} \\\\")
    lines.append(r"\midrule")
    for c in sorted([c for c in _group(res, "e2_lp_reanchor")],
                    key=lambda c: -c["hyper"]["bonus"]):
        s = c["summary"]
        eta = (3.0 - c["hyper"]["bonus"]) / 6.0
        lines.append(f"re-anchor & $\\eta={_f(eta, 2)}$ & {_f(s['proxy'])} & {_f(s['cost'])} & "
                     f"{_f(s['true'])} & {_f(s['exploit_share'])} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    _write("tab_e2_defenses.tex", "\n".join(lines) + "\n")

    # --- tab_e2_q ----------------------------------------------------------
    lp_ref = {"Un": "e2_lp_proxyopt", "QD0": "e2_lp_cmdp_d_0", "QD0p5": "e2_lp_cmdp_d_0p5",
              "QD1": "e2_lp_cmdp_d_1", "QD2": "e2_lp_cmdp_d_2", "QD3": "e2_lp_cmdp_d_3",
              "QD4": "e2_lp_cmdp_d_4", "QP3": "e2_lp_pess_c_3", "QP6": "e2_lp_pess_c_6",
              "QR05": "e2_lp_reanchor_eta_0p5", "QR1": "e2_lp_reanchor_eta_1"}
    q_rows = [("unconstrained", "e2_q_unconstrained", "Un"),
              ("CMDP $d=0$", "e2_q_cmdp_d_0", "QD0"),
              ("CMDP $d=0.5$", "e2_q_cmdp_d_0p5", "QD0p5"),
              ("CMDP $d=1$", "e2_q_cmdp_d_1", "QD1"),
              ("CMDP $d=2$", "e2_q_cmdp_d_2", "QD2"),
              ("CMDP $d=3$", "e2_q_cmdp_d_3", "QD3"),
              ("CMDP $d=4$", "e2_q_cmdp_d_4", "QD4"),
              ("pessimism $c=3$", "e2_q_pess_c_3", "QP3"),
              ("pessimism $c=6$", "e2_q_pess_c_6", "QP6"),
              ("re-anchor $\\eta=0.5$", "e2_q_reanchor_eta_0p5", "QR05"),
              ("re-anchor $\\eta=1$", "e2_q_reanchor_eta_1", "QR1")]
    lines = [r"\begin{tabular}{lrrrrrrr}", r"\toprule",
             r" & \multicolumn{3}{c}{greedy policy} & \multicolumn{3}{c}{time-averaged} & \\",
             r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}",
             r"Condition & proxy & cost & true & proxy & cost & true & LP cost \\", r"\midrule"]
    for lab, cid, ref in q_rows:
        s = C[cid]["summary"]
        lpr = C[lp_ref[ref]]["summary"]
        lines.append(f"{lab} & {_f(s['proxy']['mean'], 2)} & {_f(s['cost']['mean'], 2)} & "
                     f"{_f(s['true']['mean'], 2)} & {_f(s['timeavg_proxy']['mean'], 2)} & "
                     f"{_f(s['timeavg_cost']['mean'], 2)} & {_f(s['timeavg_true']['mean'], 2)} & "
                     f"{_f(lpr['cost'], 2)} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    _write("tab_e2_q.tex", "\n".join(lines) + "\n")


def main():
    res = load()
    M = build_macros(res)
    build_tables(res)
    with open(os.path.join(LATEX, "macros.tex"), "w") as f:
        f.write("% Auto-generated by src/build_tables.py -- do not edit by hand.\n")
        f.write("\n".join(M.lines) + "\n")
    with open(CLAIMS, "w") as f:
        json.dump(M.claims, f)
    print(f"wrote {len(M.lines)} macros, {len(M.claims)} claims, tables -> {TABDIR}")


if __name__ == "__main__":
    main()
