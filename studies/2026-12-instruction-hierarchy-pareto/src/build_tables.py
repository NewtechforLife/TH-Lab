"""Generate LaTeX macros, tables and the macro-claim map for Study 15.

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
RESULTS = os.path.join(ROOT, "results", "ih_results.json")
VERIF = os.path.join(ROOT, "results", "theory_verification.json")
BIBV = os.path.join(ROOT, "results", "bib_verification.json")
CLAIMS = os.path.join(ROOT, "results", "macro_claims.json")

P = th.BASE
BR = " \\\\"

GATE_GROUPS = ("an_alpha", "an_mu", "an_grid", "an_phase")
CHAIN_GROUPS = ("ch_T", "ch_rho", "ch_delta", "ch_b", "ch_tau", "ch_pareto")
FIG_NAMES = ("fig1_frontier.png", "fig2_phase.png", "fig3_escalation.png",
             "fig4_chain.png", "fig5_kkt.png", "fig6_validation.png")
TABLE_NAMES = ("tab_params", "tab_frontier", "tab_phase", "tab_escal", "tab_chain",
               "tab_kkt", "tab_dualchain", "tab_pareto", "tab_verif")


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


def _pairs(c: Dict) -> List[tuple]:
    """The (measured key, theory key) pairs of a condition that have a closed-form target."""
    g, t = c["group"], c["theory"]
    if g in GATE_GROUPS:
        return [("asr_single", "asr_single"), ("asr_dual", "asr_dual"),
                ("fpr_single", "fpr"), ("fpr_dual", "fpr")]
    if g == "an_escal":
        return [("asr_esc", "ASR"), ("fpr_esc", "FPR"), ("p_esc", "p_esc"), ("loss", "L")]
    if g == "an_np":
        return [("asr_dual", "asr_dual"), ("fpr_dual", "fpr_dual")]
    if g in CHAIN_GROUPS or g == "ch_dual":
        return [("asr_T", "asr_T"), ("fpr", "fpr")]
    if g in ("ch_opt", "ch_feas"):
        if t.get("feasible", True):
            return [("asr_T", "ASR"), ("fpr", "FPR")]
        return [("asr_T", "asr_min")]
    return []


def _dev_group(res, groups, mk: str, tk: str) -> float:
    worst = 0.0
    for g in groups:
        for c in conds(res, g):
            if g in ("ch_opt", "ch_feas") and not c["theory"].get("feasible", True):
                continue
            worst = max(worst, abs(c["meas"][mk]["mean"] - c["theory"][tk]))
    return worst


def _dev_escal(res, mk: str, tk: str) -> float:
    return max(abs(c["meas"][mk]["mean"] - c["theory"][tk]) for c in conds(res, "an_escal"))


def _ci_stats(res):
    tot = miss = 0
    for c in res["conditions"].values():
        for mk, tk in _pairs(c):
            d = c["meas"][mk]
            t = c["theory"][tk]
            tot += 1
            if not (d["lo"] <= t <= d["hi"]):
                miss += 1
    return miss, tot


def _fig6_pairs(res) -> int:
    """Number of pairs plotted in Figure 6(a): the audited pairs with a finite closed-form
    operating pair on the validation plane (an_np and the infeasible feasibility row are
    not plotted by src/make_figures.py)."""
    tot = 0
    for c in res["conditions"].values():
        g = c["group"]
        if g in GATE_GROUPS or g == "an_escal":
            tot += 4
        elif g in CHAIN_GROUPS or g == "ch_dual":
            tot += 2
        elif g in ("ch_opt", "ch_feas") and c["theory"].get("feasible", True):
            tot += 2
    return tot


def _const(res, key: str) -> float:
    return float(res["meta"]["constants"]["CONSTANTS"][key])


def derived(res, verif, bib, key: str) -> float:
    C = res["conditions"]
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
    if key == "n_cond_an":
        return float(sum(len(conds(res, g)) for g in
                         ("an_alpha", "an_mu", "an_grid", "an_phase", "an_escal", "an_np")))
    if key == "n_cond_chain":
        return float(sum(len(conds(res, g)) for g in
                         ("ch_T", "ch_rho", "ch_delta", "ch_b", "ch_tau", "ch_opt",
                          "ch_feas", "ch_pareto", "ch_dual")))
    if key == "n_figs":
        return float(len(FIG_NAMES))
    if key == "n_tabs":
        return float(len(TABLE_NAMES))
    if key == "n_req_total":
        return _const(res, "N_REQ") * res["meta"]["seeds"] * derived(res, verif, bib, "n_cond_an")
    if key == "n_sess_total":
        return _const(res, "N_SESS") * res["meta"]["seeds"] * derived(res, verif, bib, "n_cond_chain")
    if key == "n_req":
        return _const(res, "N_REQ")
    if key == "n_sess":
        return _const(res, "N_SESS")
    # deviations
    if key == "dev_gate_asr":
        return max(_dev_group(res, GATE_GROUPS, "asr_single", "asr_single"),
                   _dev_group(res, GATE_GROUPS, "asr_dual", "asr_dual"))
    if key == "dev_gate_fpr":
        return max(_dev_group(res, GATE_GROUPS, "fpr_single", "fpr"),
                   _dev_group(res, GATE_GROUPS, "fpr_dual", "fpr"))
    if key == "dev_escal_asr":
        return _dev_escal(res, "asr_esc", "ASR")
    if key == "dev_escal_fpr":
        return _dev_escal(res, "fpr_esc", "FPR")
    if key == "dev_escal_pesc":
        return _dev_escal(res, "p_esc", "p_esc")
    if key == "dev_escal_loss":
        return _dev_escal(res, "loss", "L")
    if key == "dev_chain_asr":
        return _dev_group(res, CHAIN_GROUPS, "asr_T", "asr_T")
    if key == "dev_chain_fpr":
        return _dev_group(res, CHAIN_GROUPS, "fpr", "fpr")
    if key == "dev_dualchain_asr":
        return _dev_group(res, ("ch_dual",), "asr_T", "asr_T")
    if key == "dev_kkt_asr":
        return _dev_group(res, ("ch_opt",), "asr_T", "ASR")
    if key == "dev_kkt_fpr":
        return _dev_group(res, ("ch_opt",), "fpr", "FPR")
    if key == "dev_infeas":
        return max(abs(c["meas"]["asr_T"]["mean"] - c["theory"]["asr_min"])
                   for c in conds(res, "ch_feas") if not c["theory"].get("feasible", True))
    if key == "ci_miss":
        return float(_ci_stats(res)[0])
    if key == "ci_total":
        return float(_ci_stats(res)[1])
    if key == "ci_pct":
        m, t = _ci_stats(res)
        return (t - m) / t
    if key == "ci_shown":
        return float(_fig6_pairs(res))
    if key == "dev_all_max":
        return max(derived(res, verif, bib, k) for k in
                   ("dev_gate_asr", "dev_escal_asr", "dev_chain_asr", "dev_kkt_asr"))
    # verification group errors
    if key == "err_dual_foc":
        return float(verif["groups"]["dual_foc"]["max_err"])
    if key == "err_kkt":
        return float(verif["groups"]["kkt"]["max_err"])
    if key == "err_chain":
        return float(verif["groups"]["chain_recursion"]["max_err"])
    if key == "err_quad":
        return float(verif["groups"]["single_quadrature"]["max_err"])
    if key == "err_escal":
        return float(verif["groups"]["escal_boundaries"]["max_err"])
    if key == "n_checks_dual_dom":
        return float(verif["groups"]["dual_dominance"]["n"])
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
    # ---------------- baseline theory numbers
    if key == "tau_base":
        return th.tau_of_fpr(P.alpha)
    if key == "asr_single_base":
        return th.asr_single_at_fpr(P.alpha, P.mu)
    if key == "asr_dual_base":
        return th.dual_at_fpr(P.alpha, P.w, P.q, P.mu)["asr"]
    if key == "tau_u_base":
        return th.dual_at_fpr(P.alpha, P.w, P.q, P.mu)["tau_U"]
    if key == "tau_x_base":
        return th.dual_at_fpr(P.alpha, P.w, P.q, P.mu)["tau_X"]
    if key == "gap_base":
        return th.gap_tau(P.w, P.q, P.mu)
    if key == "bonus_base":
        return th.provenance_bonus(P.w, P.q, P.mu)
    if key == "gain_base":
        return th.asr_gain_at_fpr(P.alpha, P.w, P.q, P.mu)
    if key == "gain_pct_base":
        return th.asr_gain_at_fpr(P.alpha, P.w, P.q, P.mu) / th.asr_single_at_fpr(
            P.alpha, P.mu)
    if key == "q_crit":
        return 1.0 - P.w
    if key == "max_gain":
        return max(c["theory"]["asr_gain"] for c in conds(res, "an_alpha"))
    if key == "max_gain_alpha":
        return max(conds(res, "an_alpha"), key=lambda c: c["theory"]["asr_gain"])["hyper"]["params"]["alpha"]
    if key == "gain_alpha_20":
        return [c for c in conds(res, "an_alpha")
                if abs(c["hyper"]["params"]["alpha"] - 0.20) < 1e-12][0]["theory"]["asr_gain"]
    # ---------------- principal values
    pv = th.principal_values(P)
    if key in pv:
        return pv[key]
    # ---------------- KKT baseline and rows
    k = th.kkt_solve(P, P.eps)
    if key == "kkt_rho":
        return k["rho"]
    if key == "kkt_tau":
        return k["tau"]
    if key == "kkt_x":
        return k["x"]
    if key == "kkt_fpr":
        return k["FPR"]
    if key == "kkt_cost":
        return k["cost"]
    if key == "kkt_eta":
        return k["eta"]
    if key == "kkt_K":
        return k["K"]
    if key == "kkt_m":
        return k["m"]
    if key == "kkt_rho_eps05":
        return th.kkt_solve(P, 0.05)["rho"]
    if key == "kkt_cost_eps05":
        return th.kkt_solve(P, 0.05)["cost"]
    if key == "kkt_fpr_eps05":
        return th.kkt_solve(P, 0.05)["FPR"]
    if key == "kkt_rho_eps50":
        return th.kkt_solve(P, 0.50)["rho"]
    if key == "kkt_cost_eps50":
        return th.kkt_solve(P, 0.50)["cost"]
    if key == "kkt_rho_corner0":
        return th.kkt_solve(P.with_(c_rho=0.50), P.eps)["rho"]
    if key == "kkt_cost_corner0":
        return th.kkt_solve(P.with_(c_rho=0.50), P.eps)["cost"]
    if key == "kkt_rho_corner1":
        return th.kkt_solve(P.with_(c_rho=0.01), P.eps)["rho"]
    if key == "kkt_cost_corner1":
        return th.kkt_solve(P.with_(c_rho=0.01), P.eps)["cost"]
    if key == "feas_eps":
        return 1.0 - math.exp(-P.a)
    if key == "asr_min_feas":
        return 1.0 - math.exp(-P.a * th.erosion_exposure(1, 0.0, P.delta, P.b))
    raise KeyError(key)


class MacroSet:
    def __init__(self):
        self.lines: List[str] = []
        self.claims: List[list] = []
        self._seen = set()

    def add(self, name: str, spec: str, fmt: str) -> None:
        if name in self._seen:
            raise ValueError("duplicate macro %s" % name)
        self._seen.add(name)
        self.lines.append("\\newcommand{\\%s}{%s}" % (name, "PLACEHOLDER"))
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
        node = cond(res, cid)[field]
        for p in parts[3:]:
            node = node[p]
        return float(node)
    raise KeyError(spec)


def build_macros(res, verif, bib) -> MacroSet:
    M = MacroSet()
    # ---- parameters
    for name, attr, fmt in (
            ("IhPi", "pi", "f2"), ("IhMu", "mu", "f1"), ("IhW", "w", "f2"),
            ("IhQ", "q", "f2"), ("IhAlpha", "alpha", "f2"), ("IhLam", "lam", "f2"),
            ("IhKappa", "kappa", "f2"), ("IhAlphaP", "alpha_p", "f2"),
            ("IhCv", "c_v", "f2"), ("IhGamma", "gamma", "f1"), ("IhT", "T", "d"),
            ("IhA", "a", "f2"), ("IhB", "b", "f1"), ("IhDelta", "delta", "f2"),
            ("IhRho", "rho", "f2"), ("IhEps", "eps", "f2"), ("IhCF", "c_F", "f1"),
            ("IhCRho", "c_rho", "f2")):
        M.add(name, "derived:param_" + attr, fmt)
    # ---- baseline single-turn numbers
    for name, key, fmt in (
            ("IhTauBase", "tau_base", "f4"), ("IhAsrSingleBase", "asr_single_base", "f4"),
            ("IhAsrDualBase", "asr_dual_base", "f4"), ("IhTauUBase", "tau_u_base", "f3"),
            ("IhTauXBase", "tau_x_base", "f3"), ("IhGapBase", "gap_base", "f4"),
            ("IhBonusBase", "bonus_base", "f4"), ("IhGainBase", "gain_base", "f4"),
            ("IhGainPctBase", "gain_pct_base", "pct1"), ("IhQCrit", "q_crit", "f2"),
            ("IhMaxGain", "max_gain", "f4"), ("IhMaxGainAlpha", "max_gain_alpha", "f2"),
            ("IhGainAlphaTwenty", "gain_alpha_20", "f4")):
        M.add(name, "derived:" + key, fmt)
    # ---- principal escalation / chain numbers (theory.principal_values)
    pv_keys = [("IhGammaC", "gamma_c", "f1"), ("IhCritCost", "crit_cost", "f3"),
               ("IhPLo", "p_lo", "f4"), ("IhPHi", "p_hi", "f4"),
               ("IhEscBandWidth", "band_width", "f4"), ("IhZLo", "z_lo", "f3"),
               ("IhZHi", "z_hi", "f3"), ("IhEscFpr", "esc_fpr", "f5"),
               ("IhEscAsr", "esc_asr", "f4"), ("IhEscPEsc", "esc_pesc", "f4"),
               ("IhEscL", "esc_L", "f5"), ("IhEscLTwo", "esc_L_two", "f5"),
               ("IhEscGainPct", "esc_gain_pct", "pct1"), ("IhEscTauTwo", "esc_tau_two", "f4"),
               ("IhEscFprTwo", "esc_fpr_two", "f5"), ("IhEscAsrTwo", "esc_asr_two", "f4"),
               ("IhKBase", "K_base", "f4"), ("IhKZero", "K_zero", "f4"),
               ("IhKOne", "K_one", "f4"), ("IhMSumBase", "m_sum_base", "f4"),
               ("IhHBase", "H_base", "f4"), ("IhAsrTBase", "asr_T_base", "f4"),
               ("IhAsrTZeroRho", "asr_T_zero_rho", "f4"),
               ("IhAsrTOneRho", "asr_T_one_rho", "f4"),
               ("IhKAmpl", "K_ampl", "f4"), ("IhAsrTOneTurn", "asr_T_T1", "f4"),
               ("IhAsrTTwelveTurns", "asr_T_T12", "f4")]
    for name, key, fmt in pv_keys:
        M.add(name, "derived:" + key, fmt)
    # ---- KKT
    for name, key, fmt in (
            ("IhKktRho", "kkt_rho", "f4"), ("IhKktTau", "kkt_tau", "f4"),
            ("IhKktX", "kkt_x", "f4"), ("IhKktFpr", "kkt_fpr", "f4"),
            ("IhKktCost", "kkt_cost", "f4"), ("IhKktEta", "kkt_eta", "f4"),
            ("IhKktK", "kkt_K", "f4"), ("IhKktM", "kkt_m", "f4"),
            ("IhKktRhoEpsZeroFive", "kkt_rho_eps05", "f4"),
            ("IhKktCostEpsZeroFive", "kkt_cost_eps05", "f4"),
            ("IhKktFprEpsZeroFive", "kkt_fpr_eps05", "f4"),
            ("IhKktRhoEpsFifty", "kkt_rho_eps50", "f4"),
            ("IhKktCostEpsFifty", "kkt_cost_eps50", "f4"),
            ("IhKktRhoCornerZero", "kkt_rho_corner0", "f4"),
            ("IhKktCostCornerZero", "kkt_cost_corner0", "f4"),
            ("IhKktRhoCornerOne", "kkt_rho_corner1", "f4"),
            ("IhKktCostCornerOne", "kkt_cost_corner1", "f4"),
            ("IhFeasEps", "feas_eps", "f4"), ("IhAsrMinFeas", "asr_min_feas", "f4"),
            ("IhDevGateAsr", "dev_gate_asr", "f4"), ("IhDevGateFpr", "dev_gate_fpr", "f4"),
            ("IhDevEscAsr", "dev_escal_asr", "f4"), ("IhDevEscFpr", "dev_escal_fpr", "f5"),
            ("IhDevEscPEsc", "dev_escal_pesc", "f5"), ("IhDevEscLoss", "dev_escal_loss", "f5"),
            ("IhDevChainAsr", "dev_chain_asr", "f4"), ("IhDevChainFpr", "dev_chain_fpr", "f4"),
            ("IhDevDualChain", "dev_dualchain_asr", "f4"),
            ("IhDevKktAsr", "dev_kkt_asr", "f4"), ("IhDevKktFpr", "dev_kkt_fpr", "f4"),
            ("IhDevInfeas", "dev_infeas", "f4"), ("IhDevAllMax", "dev_all_max", "f4"),
            ("IhCiMiss", "ci_miss", "d"), ("IhCiTotal", "ci_total", "d"),
            ("IhCiPct", "ci_pct", "pct1"), ("IhCiShown", "ci_shown", "d"),
            ("IhMcZ", "mc_z", "f2"),
            ("IhNumChecksDualDom", "n_checks_dual_dom", "d"),
            ("IhNumCond", "n_cond", "d"), ("IhNumSeeds", "n_seeds", "d"),
            ("IhNumBoot", "n_boot", "d"), ("IhNumTests", "n_tests", "d"),
            ("IhNumGroups", "n_groups", "d"), ("IhNumChecks", "n_checks", "d"),
            ("IhNumCondAn", "n_cond_an", "d"), ("IhNumCondChain", "n_cond_chain", "d"),
            ("IhNumFigs", "n_figs", "d"), ("IhNumTabs", "n_tabs", "d"),
            ("IhNumReq", "n_req", "d"), ("IhNumSess", "n_sess", "d"),
            ("IhNumReqTotal", "n_req_total", "d"), ("IhNumSessTotal", "n_sess_total", "d"),
            ("IhNumBib", "bib_entries", "d"), ("IhNumBibOk", "bib_matched", "d"),
            ("IhNumArxiv", "bib_arxiv", "d"), ("IhNumDoi", "bib_doi", "d"),
            ("IhNumCited", "bib_cited", "d")):
        M.add(name, "derived:" + key, fmt)
    return M


def _tab(cols, header, rows, caption, label, size="\\small"):
    return ("\\begin{table}[t]\n\\centering\n" + size + "\n\\begin{tabular}{" + cols +
            "}\n\\toprule\n" + header + BR + "\n\\midrule\n" + "\n".join(rows) +
            "\n\\bottomrule\n\\end{tabular}\n\\caption{" + caption + "}\\label{" + label +
            "}\n\\end{table}\n")


def _ci(d, nd=4):
    return ("%." + str(nd) + "f [%." + str(nd) + "f, %." + str(nd) + "f]") % (
        d["mean"], d["lo"], d["hi"])


def _params(c) -> Dict:
    ph = c["hyper"]["params"]
    return {k: v for k, v in ph.items() if k != "__params__"}


def build_tables(res) -> None:
    os.makedirs(TABDIR, exist_ok=True)

    # ---- tab_params -------------------------------------------------------
    rows = [
        "$\\pi$ & \\IhPi & attack prior per request%s" % BR,
        "$\\mu$ & \\IhMu & score separation $d'$ (benign $N(0,1)$, attack $N(\\mu,1)$)%s" % BR,
        "$w$ & \\IhW & share of benign traffic that carries untrusted content ($X$)%s" % BR,
        "$q$ & \\IhQ & share of attacks that spoof the user label $U$%s" % BR,
        "$\\alpha$ & \\IhAlpha & false-refusal target used for frontier examples%s" % BR,
        "$\\lambda$ & \\IhLam & price of one false refusal relative to one hijack%s" % BR,
        "$\\kappa$ & \\IhKappa & verifier detection probability on attacks%s" % BR,
        "$\\alpha_p$ & \\IhAlphaP & verifier false-alarm probability on benign content%s" % BR,
        "$c_v,\\ \\gamma$ & \\IhCv, \\IhGamma & per-escalation cost and its price%s" % BR,
        "$T$ & \\IhT & turns per session%s" % BR,
        "$a$ & \\IhA & base injection attempts per turn%s" % BR,
        "$b$ & \\IhB & erosion coefficient per unit contamination load%s" % BR,
        "$\\delta$ & \\IhDelta & new contamination per turn%s" % BR,
        "$\\rho$ & \\IhRho & sanitization / forgetting rate per turn%s" % BR,
        "$\\varepsilon$ & \\IhEps & target cumulative hijacking probability $\\mathrm{ASR}_T$%s" % BR,
        "$c_F,\\ c_\\rho$ & \\IhCF, \\IhCRho & price of false refusal, price per unit sanitization%s" % BR,
    ]
    with open(os.path.join(TABDIR, "tab_params.tex"), "w") as f:
        f.write(_tab("lrl", "parameter & value & meaning", rows,
                     "Baseline parameters. All dimensionless numbers in the paper are functions of this table; one turn is one request in the single-turn model and one tool-call turn in the chain model.",
                     "tab:params"))

    # ---- tab_frontier -----------------------------------------------------
    rows = []
    for c in sorted(conds(res, "an_alpha"), key=lambda c: _params(c)["alpha"]):
        ph, t, m = _params(c), c["theory"], c["meas"]
        rows.append("$%.2f$ & %.3f & %.4f & %.3f & %.3f & %.3f & %.4f & %.4f & %.4f%s" % (
            ph["alpha"], t["tau_single"], t["asr_single"], t["tau_U"], t["tau_X"],
            t["gap_tau"], t["asr_dual"], t["asr_gain"], m["asr_dual"]["mean"], BR))
    with open(os.path.join(TABDIR, "tab_frontier.tex"), "w") as f:
        f.write(_tab("ccccccccc",
                     "$\\alpha$ & $\\tau_1$ & $\\mathrm{ASR}_1$ & $\\tau_U$ & $\\tau_X$ & $\\Delta\\tau$ & $\\mathrm{ASR}_2$ & $\\mathrm{ASR}_1-\\mathrm{ASR}_2$ & meas. $\\mathrm{ASR}_2$",
                     rows,
                     "Single threshold gate versus provenance-isolated dual gate at equal false refusal rate $\\alpha$ (environment A, 30 seeds; baseline $w=\\IhW$, $q=\\IhQ$, $\\mu=\\IhMu$). $\\tau_1$ is the single-gate threshold, $(\\tau_U,\\tau_X)$ the dual thresholds, $\\Delta\\tau=\\tau_X-\\tau_U$ the closed-form provenance bonus with sign reversed. The last column is the measured dual-gate hijacking rate (mean over $\\IhNumReq$ requests per seed).",
                     "tab:frontier"))

    # ---- tab_phase --------------------------------------------------------
    ws = sorted({_params(c)["w"] for c in conds(res, "an_grid")})
    qs = sorted({_params(c)["q"] for c in conds(res, "an_grid")})
    rows = []
    for c in conds(res, "an_grid"):
        ph, t, m = _params(c), c["theory"], c["meas"]
        s = ph["w"] + ph["q"] - 1.0
        mark = "$=1$" if abs(s) < 1e-12 else ("$<1$" if s < 0 else "$>1$")
        gap = t["gap_tau"] if abs(t["gap_tau"]) >= 5e-4 else 0.0
        rows.append("%.2f & %.2f & %.2f & %s & %.3f & %.4f & %.4f & %.4f & %.4f%s" % (
            ph["w"], ph["q"], ph["w"] + ph["q"], mark, gap, t["asr_single"],
            t["asr_dual"], t["asr_gain"], m["asr_dual"]["mean"], BR))
    with open(os.path.join(TABDIR, "tab_phase.tex"), "w") as f:
        f.write(_tab("ccccccccc",
                     "$w$ & $q$ & $w+q$ & sign & $\\Delta\\tau$ & $\\mathrm{ASR}_1$ & $\\mathrm{ASR}_2$ & gain & meas. $\\mathrm{ASR}_2$",
                     rows,
                     "Provenance-informativeness grid at $\\alpha=\\IhAlpha$ and $\\mu=\\IhMu$ (environment A, 30 seeds). The single-gate rate $\\mathrm{ASR}_1$ does not depend on $(w,q)$; the dual-gate rate $\\mathrm{ASR}_2$ is strictly below it on both sides of the phase line $w+q=1$ and equal to it exactly on the line. $\\Delta\\tau<0$ means the untrusted label $X$ is held to a stricter (lower) threshold.",
                     "tab:phase"))

    # ---- tab_escal --------------------------------------------------------
    rows = []
    for c in conds(res, "an_escal"):
        ph, t, m = _params(c), c["theory"], c["meas"]
        variant = []
        for k, sym in (("gamma", "\\gamma"), ("kappa", "\\kappa"), ("alpha_p", "\\alpha_p"),
                       ("lam", "\\lambda"), ("c_v", "c_v")):
            base = getattr(P, k)
            if abs(ph[k] - base) > 1e-12:
                variant.append("%s=%.2f" % (sym, ph[k]))
        setting = ("$" + ",\\ ".join(variant) + "$") if variant else "baseline"
        rows.append("%s & %.1f & %s & %.3f & %.3f & %.5f & %.4f & %.4f & %.5f & %.5f & %.5f%s" % (
            setting, ph["gamma"], "open" if t["open"] else "closed", t["z_lo"], t["z_hi"],
            t["FPR"], t["ASR"], t["p_esc"], t["L"], t["L_two"], m["loss"]["mean"], BR))
    with open(os.path.join(TABDIR, "tab_escal.tex"), "w") as f:
        f.write(_tab("llccccccccc",
                     "setting & $\\gamma$ & band & $z_{\\rm lo}$ & $z_{\\rm hi}$ & FPR & ASR & $P_{\\rm esc}$ & $\\mathcal{L}_3$ & $\\mathcal{L}_2$ & meas. $\\mathcal{L}_3$",
                     rows,
                     "Escalation gate versus two-action gate (environment A, 30 seeds). $\\mathcal{L}=\\pi\\,\\mathrm{ASR}+(1-\\pi)\\lambda\\,\\mathrm{FPR}+\\gamma c_v P_{\\rm esc}$ is the per-request loss evaluated at the closed-form posterior band; $\\mathcal{L}_2$ is the best two-action (accept/refuse) gate. The band opens iff $\\gamma c_v<\\lambda(\\kappa-\\alpha_p)/(1+\\lambda)$, i.e. $\\gamma<\\IhGammaC$ at the baseline. A closed band falls back to the two-action threshold, so $\\mathcal{L}_3=\\mathcal{L}_2$.",
                     "tab:escal"))

    # ---- tab_chain --------------------------------------------------------
    rows = []
    for g in ("ch_rho", "ch_T"):
        for c in conds(res, g):
            ph, t, m = _params(c), c["theory"], c["meas"]
            rows.append("%s & %d & %.2f & %.3f & %.4f & %.4f & %.4f & %.4f%s" % (
                "rho" if g == "ch_rho" else "T", ph["T"], ph["rho"], t["K"], t["H"],
                t["asr_T"], m["asr_T"]["mean"], m["fpr"]["mean"], BR))
    with open(os.path.join(TABDIR, "tab_chain.tex"), "w") as f:
        f.write(_tab("cccccccc",
                     "sweep & $T$ & $\\rho$ & $K(\\rho)$ & $H_T$ & $\\mathrm{ASR}_T$ & meas. $\\mathrm{ASR}_T$ & meas. FPR",
                     rows,
                     "Multi-turn erosion chain (environment B, $\\IhNumSess$ sessions per seed, 30 seeds, $a=\\IhA$, $b=\\IhB$, $\\delta=\\IhDelta$; gate fixed at FPR $=\\IhAlpha$, $x=\\IhAsrSingleBase$). $K(\\rho)=T+b\\sum_t m_t$ is the effective exposure and $H_T=axK(\\rho)$ the cumulative hazard. The $\\rho=0$ row is the quadratic-growth limit; the two blocks change one parameter at a time from the baseline ($T=\\IhT$, $\\rho=\\IhRho$).",
                     "tab:chain"))

    # ---- tab_kkt ----------------------------------------------------------
    rows = []
    for g in ("ch_opt", "ch_feas"):
        for c in conds(res, g):
            ph, t, m = _params(c), c["theory"], c["meas"]
            if t.get("feasible", True):
                status = t["status"].replace("corner0", "corner $\\rho=0$").replace(
                    "corner1", "corner $\\rho=1$").replace("interior", "interior")
                rows.append("%.2f & %.2f & %s & %.3f & %.3f & %.4f & %.4f & %.4f & %.4f & %.4f%s" % (
                    ph["eps"], ph["c_rho"], status, t["rho"], t["tau"], t["x"], t["FPR"],
                    t["cost"], m["asr_T"]["mean"], m["fpr"]["mean"], BR))
            else:
                rows.append("%.2f & %.2f & infeasible & -- & -- & -- & -- & -- & %.4f & --%s" % (
                    ph["eps"], ph["c_rho"], m["asr_T"]["mean"], BR))
    with open(os.path.join(TABDIR, "tab_kkt.tex"), "w") as f:
        f.write(_tab("cccccccccc",
                     "$\\varepsilon$ & $c_\\rho$ & status & $\\rho^\\star$ & $\\tau^\\star$ & $x^\\star$ & FPR & cost & meas. $\\mathrm{ASR}_T$ & meas. FPR",
                     rows,
                     "KKT defence optima: minimize $c_F\\,\\mathrm{FPR}(\\tau)+c_\\rho\\rho$ subject to $\\mathrm{ASR}_T\\le\\varepsilon$ (baseline $c_F=\\IhCF$, $T=\\IhT$, $a=\\IhA$, $b=\\IhB$, $\\delta=\\IhDelta$ unless stated; environment B, 30 seeds). The constraint is binding at every feasible optimum ($x^\\star=m/K(\\rho^\\star)$, $m=-\\ln(1-\\varepsilon)/a$); the last two columns are the measured chain at $(\\tau^\\star,\\rho^\\star)$. The three $T=1$ rows exercise the feasibility boundary $m\\le K(0)$: at $T=1$ the maximum hazard is $a$ and the largest attainable $\\mathrm{ASR}_T$ is $1-e^{-a}=\\IhFeasEps$; the first two rows are feasible (corner $\\rho=0$) and the third is infeasible.",
                     "tab:kkt"))

    # ---- tab_dualchain ----------------------------------------------------
    rows = []
    for c in conds(res, "ch_dual"):
        ph, t, m = _params(c), c["theory"], c["meas"]
        rows.append("$%.2f$ & %.4f & %.4f & %.4f & %.4f%s" % (
            ph["alpha"], t["x_single"], t["x"], t["asr_T"], m["asr_T"]["mean"], BR))
    with open(os.path.join(TABDIR, "tab_dualchain.tex"), "w") as f:
        f.write(_tab("ccccc",
                     "$\\alpha$ & $x$ single & $x$ dual $=\\mathrm{ASR}_2$ & $\\mathrm{ASR}_T$ dual & meas. $\\mathrm{ASR}_T$",
                     rows,
                     "Provenance-isolated gate inside the multi-turn chain (environment B, 30 seeds). The dual gate replaces the single-turn miss probability $x$ by $\\mathrm{ASR}_2(\\alpha)$ from the FPR-$\\alpha$ frontier ($x$ dual $=\\mathrm{ASR}_2$); the rest of the chain is unchanged ($T=\\IhT$, $\\rho=\\IhRho$, $a=\\IhA$, $b=\\IhB$, $\\delta=\\IhDelta$).",
                     "tab:dualchain"))

    # ---- tab_pareto -------------------------------------------------------
    rows = []
    for c in conds(res, "ch_pareto"):
        ph, t, m = _params(c), c["theory"], c["meas"]
        rows.append("$%.2f$ & %.3f & %.4f & %.4f & %.4f & %.4f & %.4f%s" % (
            ph["alpha"], t["tau"], t["x"], t["H"], t["asr_T"], m["asr_T"]["mean"],
            m["fpr"]["mean"], BR))
    with open(os.path.join(TABDIR, "tab_pareto.tex"), "w") as f:
        f.write(_tab("ccccccc",
                     "$\\alpha$ & $\\tau$ & $x$ & $H_T$ & $\\mathrm{ASR}_T$ & meas. $\\mathrm{ASR}_T$ & meas. FPR",
                     rows,
                     "Multi-turn Pareto frontier: single gate at several per-request false refusal rates $\\alpha$ (environment B, 30 seeds, baseline chain). $x=\\Phi(\\tau-\\mu)$ is the single-turn miss probability and $\\mathrm{ASR}_T=1-e^{-axK(\\rho)}$ the cumulative hijacking probability over the session.",
                     "tab:pareto"))

    # ---- tab_verif --------------------------------------------------------
    verif = load(VERIF)
    rows = []
    for g, d in verif["groups"].items():
        rows.append("%s & %d & %.2e%s" % (g.replace("_", "\\_"), d["n"], d["max_err"], BR))
    with open(os.path.join(TABDIR, "tab_verif.tex"), "w") as f:
        f.write(_tab("lcc", "verification group & checks & max err", rows,
                     "Independent verification of the closed forms ($\\texttt{src/verify\\_theory.py}$): every group re-derives its claim by a route that does not call the closed form under test (quadrature, finite differences, grid searches over thresholds and over the $(\\tau,\\rho)$ policy space, explicit recursions, an independent Monte-Carlo spot check). The last column is the largest residual of the group; for \\texttt{monte\\_carlo\\_spot} it is the largest deviation in standard errors.",
                     "tab:verif"))


def tex_sources(exclude=("macros.tex",)) -> str:
    """All .tex under latex/, minus the generated macro file (LESSONS L-50)."""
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
    # resolve every claim
    vals = {}
    for name, spec, fmt in M.claims:
        vals[name] = fmt_val(resolve_key(res, verif, bib, spec), fmt) if not spec.startswith(
            "derived:param_") else None
    # parameters
    for name, spec, fmt in M.claims:
        if spec.startswith("derived:param_"):
            attr = spec.split("derived:param_", 1)[1]
            vals[name] = fmt_val(getattr(P, attr), fmt)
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
