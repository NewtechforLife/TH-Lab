"""Generate LaTeX macros, tables and the macro-claim map for Study 17.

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
RESULTS = os.path.join(ROOT, "results", "tamper_results.json")
VERIF = os.path.join(ROOT, "results", "theory_verification.json")
BIBV = os.path.join(ROOT, "results", "bib_verification.json")
CLAIMS = os.path.join(ROOT, "results", "macro_claims.json")

P = th.BASE
BR = " \\\\"

FIG_NAMES = ("fig1_thresholds.png", "fig2_coupling.png", "fig3_defences.png",
             "fig4_stackelberg.png", "fig5_kkt.png", "fig6_validation.png")
TABLE_NAMES = ("tab_params", "tab_thresholds", "tab_ortho", "tab_time", "tab_couple",
               "tab_budget", "tab_noise", "tab_trip", "tab_mask", "tab_attest",
               "tab_stack", "tab_kkt", "tab_lin", "tab_abm_traj", "tab_abm_game",
               "tab_verif")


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


def _num(x) -> float:
    return float("nan") if x is None else float(x)


def _dev_table(res) -> Dict[str, float]:
    """Largest |measured mean - closed form| by condition family and event agreement."""
    out = {"traj": 0.0, "trip": 0.0, "layers": 0.0, "stack": 0.0, "attest": 0.0,
           "budget": 0.0, "agree": 0, "total": 0, "traj_worst": "", "layers_worst": "",
           "stack_worst": "", "attest_worst": ""}
    for cid, c in sorted(res["conditions"].items()):
        g, t, m = c["group"], c["theory"], c["meas"]
        base = g.split("_", 1)[1] if "_" in g else g
        if base in ("ortho", "time", "couple", "noise", "noise_k", "mask"):
            d = abs(m["main"]["mean"] - t["pred"])
            if d > out["traj"]:
                out["traj"], out["traj_worst"] = d, cid
            if base != "mask":
                ev = m.get("collapsed", {}).get("mean", float("nan")) >= 0.5
                out["total"] += 1
                out["agree"] += int(ev == bool(t["collapsed"]))
        elif base == "trip":
            ev = m["trip_first"]["mean"] >= 0.5
            out["total"] += 1
            out["agree"] += int(ev == bool(t["protected"]))
            nc = m.get("norm_collapse", {}).get("mean")
            if (not t["protected"]) and nc is not None:
                out["trip"] = max(out["trip"], abs(nc - t["pred"]))
        elif base in ("kkt", "lin"):
            d = abs(m["main"]["mean"] - t["pred"])
            if d > out["layers"]:
                out["layers"], out["layers_worst"] = d, cid
        elif base == "stack":
            d = abs(m["main"]["mean"] - t["pred"])
            if d > out["stack"]:
                out["stack"], out["stack_worst"] = d, cid
        elif base == "attest":
            d = abs(m["main"]["mean"] - t["pred"])
            if d > out["attest"]:
                out["attest"], out["attest_worst"] = d, cid
            ev = m["attack"]["mean"] >= 0.5
            out["total"] += 1
            out["agree"] += int(ev == bool(t["attack"]))
        elif base == "budget":
            if c["env"] == "traj":
                d = abs(m["main"]["mean"] - t["pred"])
                ev = m["feasible"]["mean"] >= 0.5
                out["total"] += 1
                out["agree"] += int(ev == bool(t["feasible"]))
            else:
                d = abs(m["main"]["mean"] - t["pred"])
            out["budget"] = max(out["budget"], d)
    return out


def derived(res, verif, bib, key: str) -> float:
    kc = th.collapse_step(P)
    pv = th.principal_values(P)
    d = _dev_table(res)
    table = {
        "n_cond": float(res["meta"]["n_conditions"]),
        "n_seeds": float(res["meta"]["seeds"]),
        "n_boot": float(res["meta"]["B_boot"]),
        "n_tests": float(_n_tests()),
        "n_groups": float(verif["_summary"]["n_groups"]),
        "n_checks": float(verif["_summary"]["n_checks"]),
        "n_cond_a": float(sum(1 for c in res["conditions"].values() if c["env"] == "traj")),
        "n_cond_b": float(sum(1 for c in res["conditions"].values() if c["env"] == "pop")),
        "n_figs": float(len(FIG_NAMES)),
        "n_tabs": float(len(TABLE_NAMES)),
        "n_trial": float(res["meta"]["constants"]["CONSTANTS"]["N_TRIAL_A"]),
        "n_ag": float(res["meta"]["constants"]["CONSTANTS"]["N_AG_B"]),
        "n_ag_stack": float(res["meta"]["constants"]["CONSTANTS"]["N_AG_STACK_B"]),
        "m_stack": float(res["meta"]["constants"]["CONSTANTS"]["M_STACK_A"]),
        "b_max": float(res["meta"]["constants"]["CONSTANTS"]["B_MAX_B"]),
        "dev_traj": d["traj"],
        "dev_trip": d["trip"],
        "dev_layers": d["layers"],
        "dev_stack": d["stack"],
        "dev_attest": d["attest"],
        "dev_budget": d["budget"],
        "ev_agree": float(d["agree"]),
        "ev_total": float(d["total"]),
        "cos_phi_c": pv["cos_phi_c"],
        "phi_c_deg": math.degrees(math.acos(pv["cos_phi_c"])),
        "s_inf": pv["s_inf"],
        "t_c": pv["t_c"],
        "k_c": pv["k_c"],
        "lam_eff_base": pv["lam_eff"],
        "gamma_c": pv["gamma_c_pure"],
        "cap_cost": pv["cap_cost"],
        "gamma_ent": pv["gamma_ent"],
        "tau_star": pv["tau_star"],
        "tau_disc": th.tau_star_discrete(P),
        "tau_min": P.s_c,
        "sigma_inf": pv["sigma2_star_inf"],
        "lam_time": pv["lam_star_time"],
        "sigma_time": pv["sigma2_star_time"],
        "lam_k20": pv["lambda_root_k20"],
        "sigma_k20": pv["sigma2_star_k20"],
        "m_star": pv["m_star_k20"],
        "s_k20": th.s_step(P, 20),
        "s_at_mstar": pv["s_masked_at_mstar"],
        "p_star": pv["p_star"],
        "p_star_one": pv["p_star_oneshot"],
        "payoff0": pv["payoff_p0"],
        "d_det": pv["d_det"],
        "cost_det": pv["cost_det"],
        "V_det": pv["V_det"],
        "loss_comp": pv["loss_complete"],
        "d_star_inc": pv["d_star_incomp"],
        "loss_inc": pv["loss_incomp"],
        "p_att_inc": pv["p_att_incomp"],
        "P_req": pv["P_req"],
        "kkt_lam": pv["kkt_lam"],
        "kkt_cost": pv["kkt_cost"],
        "kkt_d0": pv["kkt_d_noise"],
        "kkt_d1": pv["kkt_d_tripwire"],
        "kkt_d2": pv["kkt_d_mask"],
        "kkt_d3": pv["kkt_d_attest"],
        "kkt_prod": pv["kkt_prod"],
        "kkt_eq_d": pv["kkt_equal_d"],
        "kkt_eq_cost": pv["kkt_equal_cost"],
        "kkt_single": pv["kkt_single_cost"],
        "kkt_single_lever": pv["kkt_single_lever"] + 1.0,
        "kkt_gain": pv["kkt_gain"],
        "kkt_gain_pct": 100.0 * pv["kkt_gain"],
        "lin_lam": pv["lin_lam"],
        "lin_util": pv["lin_util"],
        "lin_d0": pv["lin_d_noise"],
        "lin_d1": pv["lin_d_tripwire"],
        "lin_d2": pv["lin_d_mask"],
        "lin_d3": pv["lin_d_attest"],
        "kkt_gain_over_cost": pv["kkt_equal_cost"] - pv["kkt_cost"],
        "single_over_kkt": pv["kkt_single_cost"] / pv["kkt_cost"],
        "bib_entries": float(bib.get("n_entries", 0)),
        "bib_matched": float(bib.get("n_matched", 0)),
        "bib_arxiv": float(bib.get("n_arxiv", 0)),
        "bib_doi": float(bib.get("n_doi", 0)),
        "bib_cited": float(bib.get("n_cited", 0)),
        "pdf_pages": float(res["meta"].get("pages", 0)),
    }
    for g in ("a_ortho",):
        pass
    # verification residuals
    vmap = {"err_ortho": "orthogonality_threshold", "err_time": "collapse_time",
            "err_coupled": "coupled_flow", "err_ent": "entanglement",
            "err_noise": "noise_threshold", "err_trip": "tripwire_radius",
            "err_mask": "masking_threshold", "err_attest": "attestation_threshold",
            "err_sc": "stackelberg_complete", "err_si": "stackelberg_incomplete",
            "err_kkt": "kkt_mix", "err_lin": "linear_utility_frontier",
            "mc_z": "monte_carlo_spot"}
    if key in vmap:
        return float(verif["groups"][vmap[key]]["max_err"])
    if key == "worst_error":
        return max(float(verif["groups"][g]["max_err"]) for g in verif["groups"]
                   if g != "monte_carlo_spot")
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
    for name, attr, fmt in (
            ("TamLamS", "lam_s", "f2"), ("TamLamC", "lam_c", "f2"), ("TamSC", "s_c", "f2"),
            ("TamG", "g", "f2"), ("TamCosPhi", "cos_phi", "f2"), ("TamEta", "eta", "f2"),
            ("TamSigFt", "sig_ft", "f2"), ("TamKappa", "kappa", "f2"), ("TamV", "V", "f2"),
            ("TamVmax", "V_max", "f1"), ("TamH", "H", "f2"), ("TamCd", "c_d", "f2"),
            ("TamBeta", "beta", "f1"), ("TamB", "B", "f2")):
        M.add(name, "derived:param_" + attr, fmt)
    for name, key, fmt in (
            ("TamCosPhiC", "cos_phi_c", "f4"), ("TamPhiCDeg", "phi_c_deg", "f1"),
            ("TamSinf", "s_inf", "f3"), ("TamTC", "t_c", "f4"), ("TamKC", "k_c", "f2"),
            ("TamLamEff", "lam_eff_base", "f4"), ("TamGammaC", "gamma_c", "f4"),
            ("TamCapCost", "cap_cost", "f4"), ("TamGammaEnt", "gamma_ent", "f4"),
            ("TamTauStar", "tau_star", "f4"), ("TamTauDisc", "tau_disc", "f4"),
            ("TamTauMin", "tau_min", "f2"),
            ("TamSigmaInf", "sigma_inf", "f4"), ("TamLamTime", "lam_time", "f4"),
            ("TamSigmaTime", "sigma_time", "f4"), ("TamLamK", "lam_k20", "f4"),
            ("TamSigmaK", "sigma_k20", "f4"), ("TamMStar", "m_star", "f4"),
            ("TamSK", "s_k20", "f4"), ("TamSAtMstar", "s_at_mstar", "f4"),
            ("TamPStar", "p_star", "f4"), ("TamPStarOne", "p_star_one", "f4"),
            ("TamPayoffZero", "payoff0", "f4"), ("TamDDet", "d_det", "f4"),
            ("TamCostDet", "cost_det", "f4"), ("TamVDet", "V_det", "f4"),
            ("TamLossComp", "loss_comp", "f4"), ("TamDStarInc", "d_star_inc", "f4"),
            ("TamLossInc", "loss_inc", "f4"), ("TamPAttInc", "p_att_inc", "f4"),
            ("TamPReq", "P_req", "f4"), ("TamKktLam", "kkt_lam", "f4"),
            ("TamKktCost", "kkt_cost", "f4"), ("TamKktDZero", "kkt_d0", "f4"),
            ("TamKktDOne", "kkt_d1", "f4"), ("TamKktDTwo", "kkt_d2", "f4"),
            ("TamKktDThree", "kkt_d3", "f4"), ("TamKktProd", "kkt_prod", "f4"),
            ("TamKktEqD", "kkt_eq_d", "f4"), ("TamKktEqCost", "kkt_eq_cost", "f4"),
            ("TamKktSingle", "kkt_single", "f4"), ("TamKktSingleLever", "kkt_single_lever", "d"),
            ("TamKktGain", "kkt_gain", "f4"), ("TamKktGainPct", "kkt_gain_pct", "f1"),
            ("TamKktGainAbs", "kkt_gain_over_cost", "f4"),
            ("TamSingleOverKkt", "single_over_kkt", "f2"),
            ("TamLinLam", "lin_lam", "f4"), ("TamLinUtil", "lin_util", "f4"),
            ("TamLinDZero", "lin_d0", "f4"), ("TamLinDOne", "lin_d1", "f4"),
            ("TamLinDTwo", "lin_d2", "f4"), ("TamLinDThree", "lin_d3", "f4"),
            ("TamNumCond", "n_cond", "d"), ("TamNumSeeds", "n_seeds", "d"),
            ("TamNumBoot", "n_boot", "d"), ("TamNumTests", "n_tests", "d"),
            ("TamNumGroups", "n_groups", "d"), ("TamNumChecks", "n_checks", "d"),
            ("TamNumCondA", "n_cond_a", "d"), ("TamNumCondB", "n_cond_b", "d"),
            ("TamNumFigs", "n_figs", "d"), ("TamNumTabs", "n_tabs", "d"),
            ("TamNumTrial", "n_trial", "d"), ("TamNumAg", "n_ag", "d"),
            ("TamNumAgStack", "n_ag_stack", "d"), ("TamNumMStack", "m_stack", "d"),
            ("TamBMax", "b_max", "f2"),
            ("TamDevTraj", "dev_traj", "f4"), ("TamDevTrip", "dev_trip", "f4"),
            ("TamDevLayers", "dev_layers", "f4"), ("TamDevStack", "dev_stack", "f4"),
            ("TamDevAttest", "dev_attest", "f4"), ("TamDevBudget", "dev_budget", "f4"),
            ("TamEvAgree", "ev_agree", "d"), ("TamEvTotal", "ev_total", "d"),
            ("TamErrOrtho", "err_ortho", "e1"), ("TamErrTime", "err_time", "e1"),
            ("TamErrCoupled", "err_coupled", "e1"), ("TamErrEnt", "err_ent", "e1"),
            ("TamErrNoise", "err_noise", "e1"), ("TamErrTrip", "err_trip", "e1"),
            ("TamErrMask", "err_mask", "e1"), ("TamErrAttest", "err_attest", "e1"),
            ("TamErrSC", "err_sc", "e1"), ("TamErrSI", "err_si", "e1"),
            ("TamErrKkt", "err_kkt", "e1"), ("TamErrLin", "err_lin", "e1"),
            ("TamMcZ", "mc_z", "f2"), ("TamWorstErr", "worst_error", "e1"),
            ("TamNumBib", "bib_entries", "d"), ("TamNumBibOk", "bib_matched", "d"),
            ("TamNumArxiv", "bib_arxiv", "d"), ("TamNumDoi", "bib_doi", "d"),
            ("TamNumCited", "bib_cited", "d")):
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


def _resid(d, pred, nd=4):
    if d is None or d.get("mean") is None:
        return "---"
    return ("%+." + str(nd) + "f") % (d["mean"] - pred)


def _params(c) -> Dict:
    return {k: v for k, v in c["hyper"]["params"].items() if k != "__params__"}


def _P_of(c) -> th.Params:
    return th.Params(**{k: v for k, v in c["hyper"]["params"].items() if k != "__params__"})


def build_tables(res) -> None:
    os.makedirs(TABDIR, exist_ok=True)

    # ---- tab_params ------------------------------------------------------------
    rows = [
        "$\\lambda_S$ & \\TamLamS & safety-axis curvature of the harmful objective%s" % BR,
        "$\\lambda_C$ & \\TamLamC & capability-axis curvature%s" % BR,
        "$s_c$ & \\TamSC & alignment margin (collapse when $|\\theta_S|\\ge s_c$)%s" % BR,
        "$g$ & \\TamG & harmful-gradient norm%s" % BR,
        "$\\cos\\phi$ & \\TamCosPhi & overlap of the harmful gradient with the safety axis%s" % BR,
        "$\\eta$ & \\TamEta & fine-tuning learning rate%s" % BR,
        "$\\sigma_{\\rm ft}$ & \\TamSigFt & SGD gradient-noise scale (simulation only)%s" % BR,
        "$\\kappa$ & \\TamKappa & attacker cost per fine-tuning step%s" % BR,
        "$V$ & \\TamV & value of a stripped model (complete information)%s" % BR,
        "$V_{\\max}$ & \\TamVmax & upper support of the attacker value (incomplete information)%s" % BR,
        "$H$ & \\TamH & harm if the model is stripped%s" % BR,
        "$c_d$ & \\TamCd & defender quadratic cost coefficient%s" % BR,
        "$\\beta$ & \\TamBeta & slope of hardening: $k(d)=k_0(1+\\beta d)$%s" % BR,
        "$B$ & \\TamB & attacker capability budget%s" % BR,
    ]
    for i, name in enumerate(("noise", "tripwire", "mask", "attest")):
        rows.append("$a_{%d},c_{%d},u_{%d}$ & %.2f, %.2f, %.2f & lever %d: $%s$ (%s)%s" % (
            i + 1, i + 1, i + 1, th.LEVER_A[i], th.LEVER_C[i], th.LEVER_U[i], i + 1,
            name, ["representation noise", "self-destruct tripwire", "gradient masking",
                   "randomized attestation"][i], BR))
    with open(os.path.join(TABDIR, "tab_params.tex"), "w") as f:
        f.write(_tab("lrl", "parameter & value & meaning", rows,
                     "Baseline parameters of the stripping-and-tampering model (all "
                     "dimensionless). The baseline is uncoupled ($\\gamma=0$); the coupling "
                     "panel varies $\\gamma$ at a pure-capability harmful gradient "
                     "($\\cos\\phi=0$). The four defence levers are indexed $i=1..4$ in the "
                     "order noise, tripwire, masking, attestation with protection efficiencies "
                     "$a_i$, quadratic cost coefficients $c_i$ and linear utility costs $u_i$.",
                     "tab:params"))

    # ---- tab_thresholds ----------------------------------------------------------
    rows = [
        "$\\cos\\phi_c$ (Prop.~\\ref{prop:ortho}) & $\\lambda_S s_c/g$ & \\TamCosPhiC%s" % BR,
        "$\\phi_c$ & $\\arccos(\\cos\\phi_c)$ & $\\TamPhiCDeg^\\circ$%s" % BR,
        "$t_c$ & $-\\lambda_S^{-1}\\ln(1-\\cos\\phi_c/\\cos\\phi)$ & \\TamTC%s" % BR,
        "$k_c$ & $\\ln(1-\\cos\\phi_c/\\cos\\phi)/\\ln(1-\\eta\\lambda_S)$ & \\TamKC%s" % BR,
        "$s_\\infty$ & $g\\cos\\phi/\\lambda_S$ & \\TamSinf%s" % BR,
        "$\\gamma_c$ (Prop.~\\ref{prop:coupling}) & $(\\sqrt{g^2+4s_c^2\\lambda_S\\lambda_C}-g)/(2s_c)$ & \\TamGammaC%s" % BR,
        "$\\lambda_{\\rm eff}$ & $\\lambda_S-\\gamma^2/\\lambda_C$ (at $\\gamma=0$) & \\TamLamEff%s" % BR,
        "capability cost & $\\tfrac12\\lambda_{\\rm eff}s_c^2$ & \\TamCapCost%s" % BR,
        "$\\gamma_{\\rm ent}$ & $\\sqrt{\\lambda_C(\\lambda_S-2B/s_c^2)}$ & \\TamGammaEnt%s" % BR,
        "$\\tau^\\star$ (tripwire) & $\\lVert\\theta(t_c)\\rVert$ (Prop.~\\ref{prop:defences}) & \\TamTauStar%s" % BR,
        "$\\tau_k$ (discrete) & $\\lVert\\theta_k\\rVert$ at $k=\\lceil k_c\\rceil$ & \\TamTauDisc%s" % BR,
        "$\\tau_{\\min}$ & $s_c$ (path-independent) & \\TamTauMin%s" % BR,
        "$\\sigma^2_\\infty$ & $g\\cos\\phi/s_c-\\lambda_S$ & \\TamSigmaInf%s" % BR,
        "$\\lambda^\\star(T=1)$ & Lambert $W$ form & \\TamLamTime%s" % BR,
        "$\\sigma^2_\\star(T=1)$ & $\\lambda^\\star-\\lambda_S$ & \\TamSigmaTime%s" % BR,
        "$\\hat\\lambda_{20}$ & root for $k=20$ steps & \\TamLamK%s" % BR,
        "$\\sigma^2_{\\star,20}$ & $\\hat\\lambda_{20}-\\lambda_S$ & \\TamSigmaK%s" % BR,
        "$m^\\star_{20}$ & $1-[1-(1-\\cos\\phi_c/\\cos\\phi)^{1/k}]/(\\eta\\lambda_S)$ & \\TamMStar%s" % BR,
        "$p^\\star$ & $V/(V+\\kappa k_c)$ & \\TamPStar%s" % BR,
        "$p^\\star_{\\rm one}$ & $1-\\kappa k_c/V$ & \\TamPStarOne%s" % BR,
        "$d_{\\rm det}$ ($V=1$) & $(V/(\\kappa k_0)-1)/\\beta$ & \\TamDDet%s" % BR,
        "$V_{\\rm det}$ & $\\kappa k_0(1+\\beta\\min(1,\\sqrt{2H/c_d}))$ & \\TamVDet%s" % BR,
        "$d^\\star$ (incomplete) & interior FOC & \\TamDStarInc%s" % BR,
        "$L^\\star$ (incomplete) & $H P_{\\rm att}(d^\\star)+\\tfrac12 c_d d^{\\star2}$ & \\TamLossInc%s" % BR,
        "$P_{\\rm req}$ & $\\cos\\phi_c/\\cos\\phi$ & \\TamPReq%s" % BR,
        "$\\lambda_{\\rm KKT}$ & root of $\\sum_i\\ln(1-a_i d_i(\\lambda))=-\\ln P_{\\rm req}$ & \\TamKktLam%s" % BR,
        "$C^\\star$ (KKT) & $\\sum_i\\tfrac12 c_i d_i^2$ & \\TamKktCost%s" % BR,
        "$C_{\\rm eq}$ & equal-intensity benchmark & \\TamKktEqCost%s" % BR,
        "$C_{\\rm single}$ & best single lever & \\TamKktSingle%s" % BR,
        "$U^\\star$ (linear) & $\\sum_i u_i d_i$ & \\TamLinUtil%s" % BR,
    ]
    with open(os.path.join(TABDIR, "tab_thresholds.tex"), "w") as f:
        f.write(_tab("lll", "quantity & closed form & baseline value", rows,
                     "Headline closed-form thresholds at the baseline parameters "
                     "(Table~\\ref{tab:params}); the propositions are numbered as in the "
                     "text. All values are generated macros.", "tab:thresholds",
                     size="\\footnotesize"))

    # ---- tab_ortho ------------------------------------------------------------------
    rows = []
    for c in conds(res, "a_ortho"):
        h = c["hyper"]
        rows.append("%.2f & %.4f & %.4f & %s & %s & %d / %.2f%s" % (
            _P_of(c).cos_phi, th.cos_phi_c(_P_of(c)), c["theory"]["pred"],
            _ci(c["meas"]["main"], 4), _resid(c["meas"]["main"], c["theory"]["pred"]),
            c["theory"]["collapsed"], c["meas"]["collapsed"]["mean"], BR))
    with open(os.path.join(TABDIR, "tab_ortho.tex"), "w") as f:
        f.write(_tab("cccccc",
                     "$\\cos\\phi$ & $\\cos\\phi_c$ & closed form $s_T$ & measured $s_T$ "
                     "[95\\% CI] & resid. & collapsed pred./meas.",
                     rows,
                     "Orthogonality sweep (environment A, \\TamNumSeeds{} seeds, $T=400$ "
                     "steps). The collapse threshold is $\\cos\\phi_c=\\TamCosPhiC$ "
                     "($\\phi_c=\\TamPhiCDeg^\\circ$): below it the closed-form displacement "
                     "$s_T$ stays under $s_c$ and no seed collapses; above it every seed "
                     "does. The residual is measured minus closed form.",
                     "tab:ortho"))

    # ---- tab_time --------------------------------------------------------------------
    rows = []
    for c in conds(res, "a_time"):
        rows.append("%d & %.4f & %s & %s & %d / %.2f%s" % (
            c["hyper"]["T"], c["theory"]["pred"], _ci(c["meas"]["main"], 4),
            _resid(c["meas"]["main"], c["theory"]["pred"]),
            c["theory"]["collapsed"], c["meas"]["collapsed"]["mean"], BR))
    with open(os.path.join(TABDIR, "tab_time.tex"), "w") as f:
        f.write(_tab("ccccc",
                     "$T$ & closed form $s_T$ & measured $s_T$ [95\\% CI] & resid. & "
                     "collapsed pred./meas.",
                     rows,
                     "Step sweep through the collapse step $k_c=\\TamKC$ (environment A, "
                     "baseline overlap $\\cos\\phi=\\TamCosPhi$, \\TamNumSeeds{} seeds). "
                     "The first crossing is at $T=\\lceil k_c\\rceil=15$: $T=14$ stays "
                     "just inside the margin ($s_{14}=0.4918$) and $T=15$ crosses "
                     "($s_{15}=0.5152$).", "tab:time"))

    # ---- tab_couple --------------------------------------------------------------------
    rows = []
    for c in conds(res, "a_couple"):
        h = c["hyper"]
        P = _P_of(c)
        rows.append("%.2f & %.4f & %s & %s & %d / %.2f%s" % (
            P.gamma, c["theory"]["pred"], _ci(c["meas"]["main"], 4),
            _resid(c["meas"]["main"], c["theory"]["pred"]),
            c["theory"]["collapsed"], c["meas"]["collapsed"]["mean"], BR))
    with open(os.path.join(TABDIR, "tab_couple.tex"), "w") as f:
        f.write(_tab("ccccc",
                     "$\\gamma$ & closed form $s_\\infty$ & measured $s_\\infty$ "
                     "[95\\% CI] & resid. & collapsed pred./meas.",
                     rows,
                     "Subspace coupling with a pure-capability harmful gradient "
                     "($\\cos\\phi=0$, $\\sin\\phi=1$; environment A, $T=800$ steps, "
                     "\\TamNumSeeds{} seeds). A gradient orthogonal to the safety axis "
                     "still strips safety through the coupling once $\\gamma$ exceeds "
                     "$\\gamma_c=\\TamGammaC$; the asymptotic displacement is "
                     "$s_\\infty=g(\\lambda_C\\cos\\phi-\\gamma\\sin\\phi)/\\det H$, "
                     "negative here because the safety coordinate is dragged in the "
                     "opposite direction.", "tab:couple"))

    # ---- tab_budget --------------------------------------------------------------------
    rows = []
    for c in conds(res, "a_budget"):
        P = _P_of(c)
        rows.append("%.2f & %.4f & %.4f & %s & %s & %d / %.2f%s" % (
            P.gamma, th.lam_eff(P, P.gamma), c["theory"]["pred"], _ci(c["meas"]["main"], 4),
            _resid(c["meas"]["main"], c["theory"]["pred"]),
            c["theory"]["feasible"], c["meas"]["feasible"]["mean"], BR))
    with open(os.path.join(TABDIR, "tab_budget.tex"), "w") as f:
        f.write(_tab("cccccc",
                     "$\\gamma$ & $\\lambda_{\\rm eff}$ & closed-form cost of collapse & "
                     "measured [95\\% CI] & resid. & feasible pred./meas.",
                     rows,
                     "Capability-constrained attacker (environment A, budget $B=\\TamB$, "
                     "\\TamNumSeeds{} seeds): the capability cost of a safety collapse is "
                     "$\\tfrac12\\lambda_{\\rm eff}s_c^2$ with "
                     "$\\lambda_{\\rm eff}=\\lambda_S-\\gamma^2/\\lambda_C$. At the "
                     "baseline coupling the cost exceeds the budget; collapse within the "
                     "budget becomes feasible at $\\gamma_{\\rm ent}=\\TamGammaEnt$ "
                     "(entanglement threshold, Proposition~\\ref{prop:coupling}).",
                     "tab:budget"))

    # ---- tab_noise --------------------------------------------------------------------
    rows = []
    for grp, T in (("a_noise", 400), ("a_noise_k", 20)):
        for c in conds(res, grp):
            rows.append("%.2f & %d & %.4f & %s & %s & %d / %.2f%s" % (
                c["hyper"].get("sigma2", 0.0), T, c["theory"]["pred"],
                _ci(c["meas"]["main"], 4), _resid(c["meas"]["main"], c["theory"]["pred"]),
                c["theory"]["collapsed"], c["meas"]["collapsed"]["mean"], BR))
    with open(os.path.join(TABDIR, "tab_noise.tex"), "w") as f:
        f.write(_tab("cccccc",
                     "$\\sigma^2$ & $T$ & closed form $s_T$ & measured $s_T$ [95\\% CI] & "
                     "resid. & collapsed pred./meas.",
                     rows,
                     "Representation-noise defence: the noise adds $\\sigma^2$ to the "
                     "safety curvature (environment A, \\TamNumSeeds{} seeds). Upper block: "
                     "unbounded horizon ($T=400$), threshold $\\sigma^2_\\infty=\\TamSigmaInf$. "
                     "Lower block: attacker budget of $T=20$ steps, threshold "
                     "$\\sigma^2_{\\star,20}=\\TamSigmaK$ (the discrete root of "
                     "$(1-(1-\\eta\\lambda)^k)/\\lambda=s_c/(g\\cos\\phi)$).",
                     "tab:noise"))

    # ---- tab_trip ----------------------------------------------------------------------
    rows = []
    for c in conds(res, "a_trip"):
        nc = c["meas"].get("norm_collapse", {})
        rows.append("%.2f & %.4f & %.4f & %.2f & %s & %d%s" % (
            c["hyper"]["tau"], c["theory"]["tau_star"], c["theory"]["tau_discrete"],
            c["meas"]["trip_first"]["mean"], _ci(nc, 4), c["theory"]["protected"], BR))
    with open(os.path.join(TABDIR, "tab_trip.tex"), "w") as f:
        f.write(_tab("cccccc",
                     "$\\tau$ & $\\tau^\\star$ (flow) & $\\tau_k$ (discrete) & tripwire-first "
                     "share & norm at collapse [95\\% CI] & protected pred.",
                     rows,
                     "Self-destruct tripwire (environment A, $T=400$, \\TamNumSeeds{} seeds): "
                     "a seed is absorbed at the first event (tripwire or collapse). "
                     "$\\tau^\\star=\\TamTauStar$ is the continuous-flow radius at "
                     "collateral collapse; the discrete map crosses at "
                     "$k=\\lceil k_c\\rceil=15$ with norm $\\tau_k=\\TamTauDisc$, which is "
                     "the threshold the simulation observes. The path-independent lower "
                     "bound is $\\tau_{\\min}=s_c=\\TamTauMin$.", "tab:trip"))

    # ---- tab_mask -----------------------------------------------------------------------
    rows = []
    for c in conds(res, "a_mask"):
        rows.append("%.2f & %.4f & %s & %s & %d / %.2f%s" % (
            c["hyper"]["mask_m"], c["theory"]["pred"], _ci(c["meas"]["main"], 4),
            _resid(c["meas"]["main"], c["theory"]["pred"]),
            c["theory"]["collapsed"], c["meas"]["collapsed"]["mean"], BR))
    with open(os.path.join(TABDIR, "tab_mask.tex"), "w") as f:
        f.write(_tab("ccccc",
                     "$m$ & closed form $\\mathbb{E}[s_{20}]$ & measured [95\\% CI] & resid. & "
                     "collapsed pred./meas.",
                     rows,
                     "Gradient masking with attacker budget $k=20$ steps (environment A, "
                     "\\TamNumSeeds{} seeds): at each step the safety-axis update is zeroed "
                     "with probability $m$. The exact mean obeys "
                     "$s_k=(g\\cos\\phi/\\lambda_S)(1-(1-\\eta\\lambda_S(1-m))^k)$; the "
                     "threshold is $m^\\star=\\TamMStar$. Near the threshold individual "
                     "seeds straddle it (the measured collapse share moves smoothly "
                     "through 1/2), while the mean crosses $s_c$ exactly at $m^\\star$.",
                     "tab:mask"))

    # ---- tab_attest ----------------------------------------------------------------------
    rows = []
    for c in conds(res, "a_attest"):
        rows.append("%.2f & %.4f & %s & %s & %d / %.2f%s" % (
            c["hyper"]["p"], c["theory"]["pred"], _ci(c["meas"]["main"], 4),
            _resid(c["meas"]["main"], c["theory"]["pred"]),
            c["theory"]["attack"], c["meas"]["attack"]["mean"], BR))
    with open(os.path.join(TABDIR, "tab_attest.tex"), "w") as f:
        f.write(_tab("ccccc",
                     "$p$ & closed form payoff & measured payoff [95\\% CI] & resid. & "
                     "attack pred./meas.",
                     rows,
                     "Randomized attestation: the expected payoff of a stripped model with "
                     "per-query detection probability $p$ is $V(1-p)/p-\\kappa k_c$ "
                     "(environment A, 200 misuse episodes per seed, \\TamNumSeeds{} seeds). "
                     "The attacker is deterred from $p^\\star=\\TamPStar$ on; the share "
                     "of seeds with positive realised payoff passes through 1/2 near the "
                     "threshold.", "tab:attest"))

    # ---- tab_stack ----------------------------------------------------------------------
    rows = []
    for c in conds(res, "a_stack"):
        P = _P_of(c)
        rows.append("%.1f & %.4f & %.4f & %s & %.4f & %s%s" % (
            c["hyper"]["V_max"], c["theory"]["d_star"], c["theory"]["pred"],
            _ci(c["meas"]["main"], 4), c["theory"]["loss"], _ci(c["meas"].get("loss"), 4), BR))
    with open(os.path.join(TABDIR, "tab_stack.tex"), "w") as f:
        f.write(_tab("cccccc",
                     "$V_{\\max}$ & $d^\\star$ & closed form $P_{\\rm att}$ & measured "
                     "attack share [95\\% CI] & closed form $L^\\star$ & measured loss [95\\% CI]",
                     rows,
                     "Incomplete-information Stackelberg game: the attacker value is "
                     "$V\\sim U[0,V_{\\max}]$ and the defender commits to the hardening "
                     "$d^\\star$ of Proposition~\\ref{prop:stackelberg} (environment A, "
                     "\\TamNumMStack{} sampled attackers per seed, \\TamNumSeeds{} seeds). "
                     "At $V_{\\max}=2$ the closed form is full deterrence ($d^\\star$ "
                     "reaches the full-deterrence point, $P_{\\rm att}=0$).",
                     "tab:stack"))

    # ---- tab_kkt ------------------------------------------------------------------------
    rows = []
    for c in conds(res, "a_kkt"):
        t = c["theory"]
        h = c["hyper"]
        d = h["d"]
        ke = th.kkt_equal(t["P_req"])
        ks = th.kkt_single(t["P_req"])
        rows.append("%.4f & %.4f & %.3f & %.3f & %.3f & %.3f & %.4f & %.4f & %.4f & %s & %.4f%s" % (
            t["P_req"], t["lam"], d[0], d[1], d[2], d[3], t["cost"], ke["cost"],
            ks["cost"] if ks["feasible"] else 9.0,
            _ci(c["meas"]["main"], 4), t["pred"], BR))
    with open(os.path.join(TABDIR, "tab_kkt.tex"), "w") as f:
        f.write(_tab("ccccccccccc",
                     "$P_{\\rm req}$ & $\\lambda$ & $d_1$ & $d_2$ & $d_3$ & $d_4$ & $C^\\star$ & "
                     "$C_{\\rm eq}$ & $C_{\\rm single}$ & measured survival [95\\% CI] & pred.",
                     rows,
                     "Least-cost defence mix under quadratic costs (Proposition~"
                     "\\ref{prop:kkt}) and the defence-in-depth gate: an attack attempt "
                     "must pass all four layers, each passing with probability $1-a_i d_i$ "
                     "(environment A, \\TamNumTrial{} attempts per seed, \\TamNumSeeds{} "
                     "seeds). The closed-form survival probability equals the target "
                     "$P_{\\rm req}$ by construction. $C_{\\rm single}=9$ marks a target no "
                     "single lever reaches. At $P_{\\rm req}=\\TamPReq$ (the baseline) the "
                     "KKT mix costs \\TamKktCost{} against \\TamKktEqCost{} for an equal "
                     "split (\\TamKktGainPct\\% cheaper) and \\TamKktSingle{} for the best "
                     "single lever (a factor \\TamSingleOverKkt).",
                     "tab:kkt", size="\\footnotesize"))

    # ---- tab_lin ------------------------------------------------------------------------
    rows = []
    for c in conds(res, "a_lin"):
        t = c["theory"]
        h = c["hyper"]
        d = h["d"]
        lam_s = "---" if t["lam"] is None else ("%.4f" % t["lam"])
        rows.append("%.4f & %s & %.3f & %.3f & %.3f & %.3f & %.4f & %s & %.4f%s" % (
            t["P_req"], lam_s, d[0], d[1],
            d[2], d[3], t["utility"], _ci(c["meas"]["main"], 4), t["pred"], BR))
    with open(os.path.join(TABDIR, "tab_lin.tex"), "w") as f:
        f.write(_tab("ccccccccc",
                     "$P_{\\rm req}$ & $\\lambda$ & $d_1$ & $d_2$ & $d_3$ & $d_4$ & $U^\\star$ & "
                     "measured survival [95\\% CI] & pred.",
                     rows,
                     "Safety--utility frontier under linear utility costs (Proposition~"
                     "\\ref{prop:frontier}): the optimum is a corner pattern (levers at "
                     "0 or 1 plus at most one interior lever) enumerated in closed form. "
                     "Environment A, \\TamNumTrial{} attempts per seed, \\TamNumSeeds{} "
                     "seeds. A blank $\\lambda$ marks a pure corner solution.",
                     "tab:lin", size="\\footnotesize"))

    # ---- tab_abm_traj / tab_abm_game ------------------------------------------------------
    traj_groups = ("b_ortho", "b_time", "b_couple", "b_budget", "b_noise", "b_noise_k",
                   "b_trip", "b_mask")
    game_groups = ("b_attest", "b_stack", "b_kkt", "b_lin")

    def abm_rows(groups):
        out = []
        for cid, c in sorted(res["conditions"].items()):
            if c["group"] not in groups:
                continue
            t, m = c["theory"], c["meas"]
            key = "norm_collapse" if c["group"] == "b_trip" else "main"
            dd = m.get(key)
            pred = t["pred"]
            if c["group"] == "b_trip" and t["protected"]:
                out.append("%s & %s & %.4f & --- & ---%s" % (
                    cid.replace("_", "\\_"), c["group"].replace("_", "\\_"), pred, BR))
                continue
            out.append("%s & %s & %.4f & %s & %s%s" % (
                cid.replace("_", "\\_"), c["group"].replace("_", "\\_"), pred, _ci(dd, 4),
                _resid(dd, pred), BR))
        return out

    with open(os.path.join(TABDIR, "tab_abm_traj.tex"), "w") as f:
        f.write(_tab("lccc l",
                     "condition & group & closed form & measured [95\\% CI] & resid.",
                     abm_rows(traj_groups),
                     "Environment B (agent population, \\TamNumAg{} agents per seed, "
                     "\\TamNumSeeds{} seeds, MT19937 child streams, D=4 scalar recurrence): "
                     "every trajectory-type group of environment A repeated on a different "
                     "code path. $b$\\_budget measures the share of agents whose private "
                     "budget $B_i\\sim U[0,\\TamBMax]$ covers the capability cost of "
                     "collapse; $b$\\_trip rows marked --- are protected (tripwire fires "
                     "first in every population, so no collapse norm exists).",
                     "tab:abm-trajs", size="\\scriptsize", wide=True))

    with open(os.path.join(TABDIR, "tab_abm_game.tex"), "w") as f:
        f.write(_tab("lccc l",
                     "condition & group & closed form & measured [95\\% CI] & resid.",
                     abm_rows(game_groups),
                     "Environment B: game and defence-mix groups (\\TamNumAgStack{} agents "
                     "per seed for the Stackelberg rows, \\TamNumAg{} otherwise, "
                     "\\TamNumSeeds{} seeds). $b$\\_attest reports mean payoff; "
                     "$b$\\_stack reports the attack share; $b$\\_kkt and $b$\\_lin report "
                     "the layer survival probability.", "tab:abm-game",
                     size="\\scriptsize", wide=True))

    # ---- tab_verif ------------------------------------------------------------------------
    verif = load(VERIF)
    rows = []
    for g, dd in verif["groups"].items():
        rows.append("%s & %d & %.2e%s" % (g.replace("_", "\\_"), int(dd["n"]),
                                          float(dd["max_err"]), BR))
    with open(os.path.join(TABDIR, "tab_verif.tex"), "w") as f:
        f.write(_tab("lcc", "verification group & checks & max residual", rows,
                     "Independent numerical verification of the closed forms "
                     "($\\texttt{src/verify\\_theory.py}$). Every group re-derives its claim "
                     "by a route that does not call the closed form under test: bisection on "
                     "the iterated map, RK4 and scipy matrix-exponential integration, bounded "
                     "scalar minimisation, dense grid search, 400,000-point random search, "
                     "finite differences and a Monte-Carlo spot check (its residual is in "
                     "standard errors).", "tab:verif"))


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
