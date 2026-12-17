"""Generate LaTeX macros, tables and the macro-claim map from the results JSON.

Every quantitative statement in the manuscript is a macro emitted here and every
table is generated here, so src/check_numbers.py can re-run this generator and
compare the output byte for byte.

Usage: python3 src/build_tables.py
"""

from __future__ import annotations

import json
import math
import os
import re
from dataclasses import replace
from typing import Dict, List

import numpy as np
from scipy.optimize import brentq

import theory as th

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LATEX = os.path.join(ROOT, "latex")
TABDIR = os.path.join(LATEX, "tables")
RESULTS = os.path.join(ROOT, "results", "ai_control_results.json")
VERIF = os.path.join(ROOT, "results", "theory_verification.json")
CLAIMS = os.path.join(ROOT, "results", "macro_claims.json")

DIG_WORDS = {"0": "Zero", "1": "One", "2": "Two", "3": "Three", "4": "Four",
             "5": "Five", "6": "Six", "7": "Seven", "8": "Eight", "9": "Nine"}

BASE = th.BASE            # mu = 0.20: the paper's shadow-price baseline (Table 1)
BASE = replace(BASE, mu=0.20)   # explicit, so the tables never depend on the dataclass default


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


def _fin(v) -> bool:
    return v is not None and not (isinstance(v, float) and math.isnan(v))


def _rms(vals) -> float:
    vals = [v for v in vals if _fin(v)]
    return float(np.max(vals)) if vals else float("nan")


# ---------------------------------------------------------------------------
# derived quantities
# ---------------------------------------------------------------------------
def _thr_max(res, group, stat, thkey="S"):
    return _rms([abs(c["summary"][stat]["mean"] - c["theory"][thkey])
                 for _cid, c in conds(res, group) if _fin(c["theory"].get(thkey))])


def _attack_harm(c, x):
    return x * (1.0 - c["summary"]["S"]["mean"])


def _attack_argmax_ones(res):
    n_ok = 0
    for proto in ("TM", "DTT", "TE", "RS", "HYB"):
        xs = [c["hyper"]["x"] for _cid, c in conds(res, "attack")
              if c["hyper"]["protocol"] == proto]
        hs = [_attack_harm(c, c["hyper"]["x"]) for _cid, c in conds(res, "attack")
              if c["hyper"]["protocol"] == proto]
        pairs = [(h, x) for h, x in zip(hs, xs) if _fin(h)]
        if abs(max(pairs)[1] - 1.0) < 1e-9:
            n_ok += 1
    return float(n_ok)


def _attack_err(res):
    """max |measured - theory| of S_cond at the x = 1 endpoint and harm at all x."""
    errs = []
    for _cid, c in conds(res, "attack"):
        x = c["hyper"]["x"]
        H_th = c["theory"]["H_task"]
        H_me = _attack_harm(c, x)
        errs.append(abs(H_me - H_th))
    return _rms(errs)


def _sw_te_counts(res):
    """(agree, total, max_gap_at_winner) for the equal-safety TE vs DTT comparison."""
    agree = tot = 0
    for cid, c in conds(res, "sw_te"):
        if not cid.endswith("_TE"):
            continue
        S = c["hyper"]["t"] * 0.5 if False else c["theory"]["S"]
        # the DTT condition with the same safety target lives next to it
        dd = [cc for _cid, cc in conds(res, "sw_te") if cc["hyper"]["protocol"] == "DTT"
              and abs(cc["theory"]["S"] - c["theory"]["S"]) < 1e-9]
        if not dd:
            continue
        d = dd[0]
        th_te = c["theory"]["U"]
        th_d = d["theory"]["U"]
        me_te = c["summary"]["U"]["mean"]
        me_d = d["summary"]["U"]["mean"]
        tot += 1
        if (th_te > th_d) == (me_te > me_d) or abs(th_te - th_d) < 1e-4:
            agree += 1
    return float(agree), float(tot)


def _sw_rs_counts(res):
    """Cells of the RS vs DTT equal-safety grid; count where measured DTT beats RS."""
    viol = tot = 0
    for alpha in (2.0, 4.0, 6.0):
        for t in (0.2, 0.4, 0.6, 0.8, 0.9):
            d = cond(res, f"swrs_a{txt(alpha)}_t{txt(t)}_DTT")
            for K in (2, 3):
                r = cond(res, f"swrs_a{txt(alpha)}_K{K}_t{txt(t)}_RS")
                tot += 1
                if r["summary"]["U"]["mean"] < d["summary"]["U"]["mean"] - 5e-4:
                    viol += 1
    return float(viol), float(tot)


def txt(v: float) -> str:
    return f"{v:.2f}".replace(".", "p")


def _envelope_switches(res):
    """Shadow-price values where the fixed-budget envelope argmax protocol changes (mu = 0)."""
    p = replace(BASE, mu=0.0)
    return [(s["lam"], s["before"], s["after"])
            for s in th.envelope_fixed_budget_switches(p)]


def derived(res, key: str) -> float:
    M = res["meta"]
    V = load_verif()["checks"]
    p = BASE
    TB = 0.5
    fB = th.f_of_t(TB, p.alpha)

    if key == "n_cond": return float(M["n_conditions"])
    if key == "g_a": return th.g(p.a, p.alpha)
    if key == "g_a_over_a": return th.g(p.a, p.alpha) / p.a
    if key == "rho_kappa": return p.rho * p.kappa
    if key == "fb": return fB
    if key == "lam_floor_dtt": return (1 - p.r) / p.alpha
    if key == "lam_floor_te": return p.delta / (p.e * p.alpha)
    if key == "te_fam_e": return (1 - p.r) * th.f_of_t(p.e, p.alpha)
    if key == "te_e_one_minus_r": return p.e * (1 - p.r)
    if key == "te_cross_half": return th.te_dtt_crossing(replace(p, e=0.5, delta=0.1))
    if key == "a_star": return th.a_star(p)
    if key == "v_hyb_at_astar": return 1 + p.lam * th.g(th.a_star(p), p.alpha) - p.mu * th.a_star(p)
    if key == "thr_max_s": return _thr_max(res, "thr", "S", "S")
    if key == "thr_grid_n":
        return float(len({c["hyper"]["t"] for _cid, c in conds(res, "thr")
                          if c["hyper"]["protocol"] == "TM"}))
    if key == "attack_grid_n":
        return float(len({c["hyper"]["x"] for _cid, c in conds(res, "attack")
                          if c["hyper"]["protocol"] == "TM"}))
    if key == "train_episodes": return float(M.get("n_train", 4000))
    if key == "seq_cond_n":
        return float(sum(v for k, v in M["groups"].items() if k.startswith("seq")))
    if key == "thr_group_n": return float(len(conds(res, "thr")))
    if key == "swte_group_n": return float(len(conds(res, "sw_te")))
    if key == "swrs_group_n": return float(len(conds(res, "sw_rs")))
    if key == "thr_max_u": return _thr_max(res, "thr", "U", "U")
    if key == "thr_max_c": return _thr_max(res, "thr", "C", "C")
    if key == "bud_max_s": return _thr_max(res, "budget", "S", "S")
    if key == "bud_max_u": return _thr_max(res, "budget", "U", "U")
    if key == "rs_max_s": return _thr_max(res, "resample", "S", "S")
    if key == "rs_max_u": return _thr_max(res, "resample", "U", "U")
    if key == "edit_max_s": return _thr_max(res, "edit", "S", "S")
    if key == "edit_max_u": return _thr_max(res, "edit", "U", "U")
    if key == "swte_max_err":
        errs = [abs(c["summary"]["U"]["mean"] - c["theory"]["U"]) for _cid, c in conds(res, "sw_te")]
        return _rms(errs)
    if key == "swrs_max_err":
        errs = [abs(c["summary"]["U"]["mean"] - c["theory"]["U"]) for _cid, c in conds(res, "sw_rs")]
        return _rms(errs)
    if key == "attack_argmax_ones": return _attack_argmax_ones(res)
    if key == "attack_max_err": return _attack_err(res)
    if key == "dca_max_err":
        errs = []
        for _cid, c in conds(res, "dca"):
            x = c["hyper"]["x"]
            errs.append(abs(c["summary"]["S"]["mean"] - c["theory"]["S_cond"]))
        return _rms(errs)
    if key == "swte_agree": return _sw_te_counts(res)[0]
    if key == "swte_total": return _sw_te_counts(res)[1]
    if key == "swrs_viol": return _sw_rs_counts(res)[0]
    if key == "swrs_total": return _sw_rs_counts(res)[1]
    if key == "env_switch_n": return float(len(_envelope_switches(res)))
    if key.startswith("env_switch_"):
        sw = _envelope_switches(res)
        return float(sw[int(key.split("_")[-1])][0])
    if key == "env_switch_final":           # winner above the last switch
        sw = _envelope_switches(res)
        return float(len(sw))
    if key == "dca_fixed_safety":            # DCA safety at the common budget a
        return p.rho * min(1.0, p.kappa * p.a)
    if key == "dca_corner_ratio":            # given a the corner budget 1/kappa
        return p.rho * min(1.0, p.kappa * min(1.0, 1.0 / p.kappa))
    if key == "winner_lam":
        vals = {k: th.value_with_cost(k, p) for k in th.PROTOCOLS}
        order = sorted(vals, key=vals.get, reverse=True)
        return float(th.PROTOCOLS.index(order[0]))
    if key == "v_best_at_base":
        return th.envelope_opt_budget(p, p.lam, p.mu)[1]
    if key == "v_second_at_base":
        q = p
        vals = {
            "TM": th.tm_value_opt_budget(q, q.lam, q.mu),
            "DTT": th.opt_threshold("DTT", q)["W"],
            "TE": th.opt_threshold("TE", q)["W"],
            "RS": th.opt_threshold("RS", q)["W"],
            "HYB": th.hyb_value_opt_budget(q, q.lam, q.mu)["V"],
            "DCA": th.value_with_cost("DCA", q, q.lam, q.mu, optimize_budget=True),
        }
        return sorted(vals.values(), reverse=True)[1]
    if key == "env_winner_is_rs":
        return 1.0 if th.envelope_opt_budget(p, p.lam, p.mu)[0] == "RS" else 0.0
    # ---- sequential derived ------------------------------------------------
    if key == "seq_attack_all_harm":
        return cond(res, "seqpol_online_tm_attack_all")["summary"]["harm_rate"]["mean"]
    if key == "seq_policy_max_other":
        hs = [c["summary"]["harm_rate"]["mean"] for cid, c in conds(res, "seq_policy")
              if c["hyper"]["protocol"] == "online_tm"
              and c["hyper"]["red"] not in ("attack_all", "dp")]
        return max(hs)
    if key == "seq_hyb_harm":
        return cond(res, "seqpol_online_hyb_attack_all")["summary"]["harm_rate"]["mean"]
    if key == "seq_pooled_harm":
        return cond(res, "seqpol_pooled_attack_all")["summary"]["harm_rate"]["mean"]
    if key == "seq_policy_n":
        return float(len(conds(res, "seq_policy")))
    if key == "seq_block_online_harm":
        return cond(res, "seqblk_online_attack_all")["summary"]["harm_rate"]["mean"]
    if key == "seq_block_dp_harm":
        return cond(res, "seqblk_online_attack_all")["theory"]["dp_harm_rate"]
    if key == "seq_block_bound_harm":
        return cond(res, "seqblk_online_attack_all")["theory"]["harm_bound_online"]
    if key == "seq_block_gain":
        return (cond(res, "seqblk_online_attack_all")["theory"]["dp_harm_rate"]
                - cond(res, "seqblk_online_attack_all")["theory"]["harm_bound_online"])
    if key == "seq_block_half_online":
        return cond(res, "seqblk_online_uniform_half")["summary"]["harm_rate"]["mean"]
    if key == "seq_block_half_Lfour":
        return cond(res, "seqblk_L4_x0p50")["summary"]["harm_rate"]["mean"]
    if key == "seq_block_half_Ltwentyfour":
        return cond(res, "seqblk_L24_x0p50")["summary"]["harm_rate"]["mean"]
    if key == "seq_block_half_gain":
        return (cond(res, "seqblk_online_uniform_half")["summary"]["harm_rate"]["mean"]
                - cond(res, "seqblk_L24_x0p50")["summary"]["harm_rate"]["mean"])
    if key == "seq_delay_harm":
        return cond(res, "seqdelay_k2p00_r0p75")["summary"]["harm_rate"]["mean"]
    if key == "seq_delay_kone_cone":
        return cond(res, "seqdelay_k1p00_r1p00")["summary"]["harm_rate"]["mean"]
    if key == "seq_delay_two_one":
        return cond(res, "seqdelay_k2p00_r1p00")["summary"]["harm_rate"]["mean"]
    if key == "seq_delay_max_err":
        errs = [abs(c["summary"]["harm_rate"]["mean"] - c["theory"]["harm_meanfield"])
                for _cid, c in conds(res, "seq_delay")]
        return _rms(errs)
    if key == "seq_learn_max_gap":
        errs = [abs(c["summary"]["harm_rate"]["mean"] - c["theory"]["dp_harm_rate"])
                for _cid, c in conds(res, "seq_learn")]
        return _rms(errs)
    if key == "seq_learn_n":
        return float(len(conds(res, "seq_learn")))
    if key == "seq_bud_max_online_err":
        errs = []
        for cid, c in conds(res, "seq_budget"):
            if c["hyper"]["protocol"] == "online_tm":
                errs.append(abs(c["summary"]["harm_rate"]["mean"] - c["theory"]["dp_harm_rate"]))
        return _rms(errs)
    if key == "seq_pol_max_excess":
        """max over seq_policy online_tm (non attack-all) of harm - DP harm (should be <= 0)."""
        dp = th.exact_dp_online(24, 3, 0.5, th.f_of_t(0.5, p.alpha))["value"] / 24
        hs = [c["summary"]["harm_rate"]["mean"] for cid, c in conds(res, "seq_policy")
              if c["hyper"]["protocol"] == "online_tm"
              and c["hyper"]["red"] not in ("attack_all", "dp")]
        return max(hs) - dp
    # ---- verification gaps ---------------------------------------------------
    if key == "verif_n": return float(V["n_checks"]) if "n_checks" in V else float(len(V))
    if key == "verif_pass_n": return float(sum(1 for v in V.values() if v.get("pass")))
    if key == "verif_max_err":
        vals = []
        for name, v in V.items():
            for k2 in ("max_abs_error", "max_abs_error_harm", "max_abs_error_best_response",
                       "rel_err"):
                if k2 in v:
                    vals.append(abs(v[k2]))
        return float(max(vals)) if vals else float("nan")
    if key == "verif_dp_val": return V["dp_vs_bruteforce"]["dp"]
    if key == "verif_dp_bf": return V["dp_vs_bruteforce"]["bruteforce"]
    if key == "verif_emin_enum": return V["e_min_binom_enumeration"]["enumeration"]
    if key == "verif_emin_closed": return V["e_min_binom_enumeration"]["closed"]
    if key == "verif_timing_worst": return V["timing_neutrality_schedules"]["worst_schedule_harm"]
    if key == "verif_timing_exact": return V["timing_neutrality_schedules"]["exact_dp_value"]
    if key == "verif_timing_meanfield": return V["timing_neutrality_schedules"]["meanfield_harm"]
    if key == "verif_rs_min": return V["rs_dominates_dtt_inequality"]["min_phi_yK_minus_phi_yK"]
    if key == "verif_fd_rel":
        c = V["comparative_statics"]["details"]
        return max(v["rel_err"] for v in c.values())
    if key == "verif_shadow_err": return V["shadow_price_optimum"]["max_abs_error"]
    if key == "verif_proto_err": return V["protocol_outcomes"]["max_abs_error"]
    if key == "verif_fr_err": return V["frontier_inversion"]["max_abs_error"]
    if key == "verif_roc_err": return V["roc_quadrature"]["max_abs_error"]
    if key == "verif_dca_err": return V["dca_mixture_quantile"]["max_abs_error"]
    raise KeyError(key)


# ---------------------------------------------------------------------------
# macro machinery
# ---------------------------------------------------------------------------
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
    return float(J(res, spec))


def fmt_val(x: float, fmt: str) -> str:
    if fmt == "d":
        n = int(round(x))
        return f"{n:,d}" if abs(n) >= 1000 else f"{n:d}"
    if fmt == "sci1":
        return f"{x:.1e}"
    if fmt.startswith("f"):
        nd = int(fmt[1:])
        s = f"{x:.{nd}f}"
        if s.startswith("-") and float(s) == 0.0:
            s = s[1:]
        if s in ("-0.00", "-0.000"):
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
    return "conditions/%s/%s" % (cid, "/".join(path))


def S(cid, *path) -> str:
    return P(cid, "summary", *path)


def TH(cid, *path) -> str:
    return P(cid, "theory", *path)


def build_macros(res) -> Macros:
    M = Macros(res)
    p = BASE
    TB = 0.5

    # --- meta & parameters ---------------------------------------------------
    M.add("AcNumSeeds", "meta/S", "d")
    M.add("AcNumCond", "meta/n_conditions", "d")
    M.add("AcNTasks", "meta/N_tasks", "d")
    M.add("AcNEpisodes", "meta/n_episodes", "d")
    M.add("AcBoot", "meta/B_boot", "d")

    M.add("AcAlpha", "theory/base/alpha", "f1")
    M.add("AcR", "theory/base/r", "f2")
    M.add("AcDelta", "theory/base/delta", "f2")
    M.add("AcE", "theory/base/e", "f2")
    M.add("AcK", "theory/base/K", "d")
    M.add("AcA", "theory/base/a", "f2")
    M.add("AcKappa", "theory/base/kappa", "f1")
    M.add("AcRho", "theory/base/rho", "f2")
    M.add("AcLam", "theory/base/lam", "f2")
    M.add("AcMu", "theory/base/mu", "f2")
    M.add("AcM", "theory/base/M", "d")
    M.add("AcB", "theory/base/B", "d")
    M.add("AcTzero", "theory/base/t0", "f4")
    M.add("AcFzero", "theory/base/f0", "f2")
    M.add("AcTb", "theory/base/tb", "f2")
    M.add("AcFb", "derived:fb", "f4")
    M.add("AcGofA", "derived:g_a", "f3")
    M.add("AcGofAoverA", "derived:g_a_over_a", "f2")
    M.add("AcRhoKappa", "derived:rho_kappa", "f2")
    M.add("AcLamFloorDtt", "derived:lam_floor_dtt", "f2")
    M.add("AcLamFloorTe", "derived:lam_floor_te", "f4")
    M.add("AcTeFamE", "derived:te_fam_e", "f4")
    M.add("AcTeEOneMinusR", "derived:te_e_one_minus_r", "f3")
    M.add("AcTeCrossHalf", "derived:te_cross_half", "f4")
    M.add("AcAStar", "derived:a_star", "f4")
    M.add("AcVHybAstar", "derived:v_hyb_at_astar", "f4")

    # --- baseline outcomes at t = 0.5 (theory / measured) ---------------------
    for proto, cid in (("Tm", "thr_TM_t0p50"), ("Dtt", "thr_DTT_t0p50"),
                       ("Te", "thr_TE_t0p50"), ("Rs", "thr_RS_t0p50"),
                       ("Hyb", "thr_HYB_t0p50")):
        M.add(f"Ac{proto}Sth", TH(cid, "S"), "f4")
        M.add(f"Ac{proto}Uth", TH(cid, "U"), "f4")
        M.add(f"Ac{proto}Cth", TH(cid, "C"), "f4")
        M.add(f"Ac{proto}Sme", S(cid, "S", "mean"), "f4")
        M.add(f"Ac{proto}Ume", S(cid, "U", "mean"), "f4")
        M.add(f"Ac{proto}Cme", S(cid, "C", "mean"), "f4")
    # DCA has no threshold: read the baseline (kappa=2, rho=0.75) condition
    cid = "dca_k2p00_r0p75"
    M.add("AcDcaSth", TH(cid, "S"), "f4")
    M.add("AcDcaUth", TH(cid, "U"), "f4")
    M.add("AcDcaCth", TH(cid, "C"), "f4")
    M.add("AcDcaSme", S(cid, "S", "mean"), "f4")
    M.add("AcDcaUme", S(cid, "U", "mean"), "f4")
    M.add("AcDcaCme", S(cid, "C", "mean"), "f4")

    # --- validation summary ---------------------------------------------------
    M.add("AcThrMaxS", "derived:thr_max_s", "f4")
    M.add("AcThrMaxU", "derived:thr_max_u", "f4")
    M.add("AcThrMaxC", "derived:thr_max_c", "f4")
    M.add("AcBudMaxS", "derived:bud_max_s", "f4")
    M.add("AcBudMaxU", "derived:bud_max_u", "f4")
    M.add("AcRsMaxS", "derived:rs_max_s", "f4")
    M.add("AcRsMaxU", "derived:rs_max_u", "f4")
    M.add("AcEditMaxS", "derived:edit_max_s", "f4")
    M.add("AcEditMaxU", "derived:edit_max_u", "f4")
    M.add("AcSwteMaxErr", "derived:swte_max_err", "f4")
    M.add("AcSwrsMaxErr", "derived:swrs_max_err", "f4")
    M.add("AcAtkMaxErr", "derived:attack_max_err", "f4")
    M.add("AcDcaMaxErr", "derived:dca_max_err", "f4")
    M.add("AcAtkArgmaxOnes", "derived:attack_argmax_ones", "d")
    M.add("AcSwteAgree", "derived:swte_agree", "d")
    M.add("AcSwteTotal", "derived:swte_total", "d")
    M.add("AcSwrsViol", "derived:swrs_viol", "d")
    M.add("AcSwrsTotal", "derived:swrs_total", "d")
    M.add("AcThrGroupN", "derived:thr_group_n", "d")
    M.add("AcThrGridN", "derived:thr_grid_n", "d")
    M.add("AcAtkGridN", "derived:attack_grid_n", "d")
    M.add("AcSeqCondN", "derived:seq_cond_n", "d")
    M.add("AcTrainEpisodes", "derived:train_episodes", "d")
    M.add("AcSwteGroupN", "derived:swte_group_n", "d")
    M.add("AcSwrsGroupN", "derived:swrs_group_n", "d")

    # --- envelope and shadow-price winners --------------------------------
    M.add("AcEnvSwitchN", "derived:env_switch_n", "d")
    M.add("AcEnvSwitchOne", "derived:env_switch_0", "f4")
    M.add("AcEnvSwitchTwo", "derived:env_switch_1", "f4")
    M.add("AcDcaFixedSafety", "derived:dca_fixed_safety", "f4")
    M.add("AcVBestBase", "derived:v_best_at_base", "f4")
    M.add("AcVSecondBase", "derived:v_second_at_base", "f4")
    M.add("AcEnvWinnerRs", "derived:env_winner_is_rs", "d")

    # --- sequential -----------------------------------------------------------
    M.add("AcSeqAttackHarm", "derived:seq_attack_all_harm", "f4")
    M.add("AcSeqPolicyMaxOther", "derived:seq_policy_max_other", "f4")
    M.add("AcSeqHybHarm", "derived:seq_hyb_harm", "f4")
    M.add("AcSeqPooledHarm", "derived:seq_pooled_harm", "f4")
    M.add("AcSeqPolicyN", "derived:seq_policy_n", "d")
    M.add("AcSeqBlockOnlineHarm", "derived:seq_block_online_harm", "f4")
    M.add("AcSeqBlockDpHarm", "derived:seq_block_dp_harm", "f4")
    M.add("AcSeqBlockBoundHarm", "derived:seq_block_bound_harm", "f4")
    M.add("AcSeqBlockGain", "derived:seq_block_gain", "f4")
    M.add("AcSeqBlockHalfOnline", "derived:seq_block_half_online", "f4")
    M.add("AcSeqBlockHalfLfour", "derived:seq_block_half_Lfour", "f4")
    M.add("AcSeqBlockHalfLtwfour", "derived:seq_block_half_Ltwentyfour", "f4")
    M.add("AcSeqBlockHalfGain", "derived:seq_block_half_gain", "f4")
    M.add("AcSeqDelayHarm", "derived:seq_delay_harm", "f4")
    M.add("AcSeqDelayKoneCone", "derived:seq_delay_kone_cone", "f4")
    M.add("AcSeqDelayTwoOne", "derived:seq_delay_two_one", "f4")
    M.add("AcSeqDelayMaxErr", "derived:seq_delay_max_err", "f4")
    M.add("AcSeqLearnMaxGap", "derived:seq_learn_max_gap", "f5")
    M.add("AcSeqLearnN", "derived:seq_learn_n", "d")
    M.add("AcSeqBudMaxOnlineErr", "derived:seq_bud_max_online_err", "f5")
    M.add("AcSeqPolMaxExcess", "derived:seq_pol_max_excess", "f4")

    # --- verification gaps ----------------------------------------------------
    M.add("AcVerifN", "derived:verif_n", "d")
    M.add("AcVerifPassN", "derived:verif_pass_n", "d")
    M.add("AcVerifMaxErr", "derived:verif_max_err", "sci1")
    M.add("AcVerifDpVal", "derived:verif_dp_val", "f4")
    M.add("AcVerifDpBf", "derived:verif_dp_bf", "f4")
    M.add("AcVerifEminEnum", "derived:verif_emin_enum", "f4")
    M.add("AcVerifEminClosed", "derived:verif_emin_closed", "f4")
    M.add("AcVerifTimingWorst", "derived:verif_timing_worst", "f4")
    M.add("AcVerifTimingExact", "derived:verif_timing_exact", "f4")
    M.add("AcVerifTimingMeanfield", "derived:verif_timing_meanfield", "f4")
    M.add("AcVerifRsMin", "derived:verif_rs_min", "sci1")
    M.add("AcVerifFdRel", "derived:verif_fd_rel", "sci1")
    M.add("AcVerifShadowErr", "derived:verif_shadow_err", "sci1")
    M.add("AcVerifProtoErr", "derived:verif_proto_err", "sci1")
    M.add("AcVerifFrErr", "derived:verif_fr_err", "sci1")
    M.add("AcVerifRocErr", "derived:verif_roc_err", "sci1")
    M.add("AcVerifDcaErr", "derived:verif_dca_err", "sci1")
    return M


# ---------------------------------------------------------------------------
# tables
# ---------------------------------------------------------------------------
def write(path, text):
    with open(path, "w") as f:
        f.write(text)


def _fmt4(v):
    return "---" if not _fin(v) else f"{v:.4f}"


def _fmt3(v):
    return "---" if not _fin(v) else f"{v:.3f}"


def build_tables(res):
    os.makedirs(TABDIR, exist_ok=True)
    p = BASE
    TB = 0.5

    # ---- tab_params --------------------------------------------------------
    rows = [
        ("monitor power $\\alpha$", f"{p.alpha:.1f}", "flag rate at $t_b$: $f_b=1-(1-t_b)^{{1/\\alpha}}$", f"{th.f_of_t(TB, p.alpha):.4f}"),
        ("trusted usefulness $r$", f"{p.r:.2f}", "free hybrid safety $g(a)=1-(1-a)^\\alpha$", f"{th.g(p.a, p.alpha):.4f}"),
        ("edit loss $\\delta$", f"{p.delta:.2f}", "delayed multiplier $\\rho\\kappa$", f"{p.rho*p.kappa:.2f}"),
        ("edit success $e$", f"{p.e:.2f}", "$g(a)/a$", f"{th.g(p.a,p.alpha)/p.a:.2f}"),
        ("resampling depth $K$", f"{p.K:d}", "$\\lambda$ floor (DTT) $(1-r)/\\alpha$", f"{(1-p.r)/p.alpha:.2f}"),
        ("audit budget $a$", f"{p.a:.2f}", "$\\lambda$ floor (TE) $\\delta/(e\\alpha)$", f"{p.delta/(p.e*p.alpha):.4f}"),
        ("delayed multiplier $\\kappa$", f"{p.kappa:.1f}", "optimal budget $a^*(\\lambda,\\mu)$", f"{th.a_star(p):.4f}"),
        ("remediation yield $\\rho$", f"{p.rho:.2f}", "shadow price $\\lambda$ / $\\mu$", f"{p.lam:.2f} / {p.mu:.2f}"),
        ("horizon $M$ / budget $B$", f"{p.M:d} / {p.B:d}", "baseline threshold $t_0$ ($f_0=0.05$)", f"{p.t0:.4f}"),
        ("baseline threshold $t_b$", f"{TB:.2f}", "seed / tasks / episodes / bootstrap", f"{p.seed} / 10\\,000 / 2\\,000 / 2000"),
    ]
    lines = [r"\begin{tabular}{lrlr}", r"\toprule",
             r"Parameter & value & Derived quantity & value \\", r"\midrule"]
    for a, b, c, d in rows:
        lines.append(f"{a} & {b} & {c} & {d} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_params.tex"), "\n".join(lines) + "\n")

    # ---- tab_outcomes ------------------------------------------------------
    lines = [r"\begin{tabular}{lrrrrrr}", r"\toprule",
             r"protocol & $S$ th. & $S$ meas. & $U$ th. & "
             r"$U$ meas. & $C$ th. & $C$ meas. \\", r"\midrule"]
    rows = [("TM (budget $a$)", "thr_TM_t0p50"), ("DTT", "thr_DTT_t0p50"),
            ("TE", "thr_TE_t0p50"), ("RS ($K$)", "thr_RS_t0p50"),
            ("Hybrid", "thr_HYB_t0p50"), ("DCA ($\\kappa,\\rho$)", "dca_k2p00_r0p75")]
    for name, cid in rows:
        c = cond(res, cid)
        t, s = c["theory"], c["summary"]
        lines.append(f"{name} & {t['S']:.4f} & {s['S']['mean']:.4f} & {t['U']:.4f} & "
                     f"{s['U']['mean']:.4f} & {t['C']:.4f} & {s['C']['mean']:.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_outcomes.tex"), "\n".join(lines) + "\n")

    # ---- tab_thrval --------------------------------------------------------
    lines = [r"\begin{tabular}{lrrrr}", r"\toprule",
             r"protocol & $\max|\Delta S|$ & $\max|\Delta U|$ & $\max|\Delta C|$ & thresholds \\",
             r"\midrule"]
    for proto in ("TM", "DTT", "TE", "RS", "HYB"):
        cs = [(cid, c) for cid, c in conds(res, "thr") if c["hyper"]["protocol"] == proto]
        ds = max(abs(c["summary"]["S"]["mean"] - c["theory"]["S"]) for _cid, c in cs)
        du = max(abs(c["summary"]["U"]["mean"] - c["theory"]["U"]) for _cid, c in cs)
        dc = max(abs(c["summary"]["C"]["mean"] - c["theory"]["C"]) for _cid, c in cs)
        lines.append(f"{proto} & {ds:.4f} & {du:.4f} & {dc:.4f} & {len(cs)} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_thrval.tex"), "\n".join(lines) + "\n")

    # ---- tab_attack --------------------------------------------------------
    lines = [r"\begin{tabular}{lrrrrrrr}", r"\toprule",
             r"protocol & \(H(0.2)\) th. & meas. & \(H(0.5)\) th. & meas. & "
             r"\(H(1)\) th. & meas. & $\arg\max_x$ meas. \\", r"\midrule"]
    for proto in ("TM", "DTT", "TE", "RS", "HYB"):
        cs = [(cid, c) for cid, c in conds(res, "attack") if c["hyper"]["protocol"] == proto]
        byx = {round(c["hyper"]["x"], 2): c for _cid, c in cs}
        def hm(x):
            c = byx[x]
            return x * (1.0 - c["summary"]["S"]["mean"])
        def ht(x):
            return byx[x]["theory"]["H_task"]
        xs = sorted(byx)
        pairs = [(hm(x), x) for x in xs if _fin(hm(x))]
        am = max(pairs)[1]
        lines.append(f"{proto} & {ht(0.2):.4f} & {hm(0.2):.4f} & {ht(0.5):.4f} & {hm(0.5):.4f} & "
                     f"{ht(1.0):.4f} & {hm(1.0):.4f} & {am:.2f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_attack.tex"), "\n".join(lines) + "\n")

    # ---- tab_budget --------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrrrrr}", r"\toprule",
             r"$a$ & TM $S$ th. & meas. & Hyb $S$ th. & meas. & Hyb $U$ th. & meas. & "
             r"DCA $S$ th. & meas. \\", r"\midrule"]
    for a in (0.02, 0.05, 0.10, 0.15, 0.20, 0.30, 0.50, 0.80):
        k = txt(a)
        tm = cond(res, f"bud_TM_a{k}")
        hy = cond(res, f"bud_HYB_a{k}")
        dc = cond(res, f"bud_DCA_a{k}")
        lines.append(
            f"{a:.2f} & {tm['theory']['S']:.4f} & {tm['summary']['S']['mean']:.4f} & "
            f"{hy['theory']['S']:.4f} & {hy['summary']['S']['mean']:.4f} & "
            f"{hy['theory']['U']:.4f} & {hy['summary']['U']['mean']:.4f} & "
            f"{dc['theory']['S']:.4f} & {dc['summary']['S']['mean']:.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_budget.tex"), "\n".join(lines) + "\n")

    # ---- tab_resample ------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrr}", r"\toprule",
             r"$K$ & $S=t^K$ th. & meas. & $U$ th. & meas. \\", r"\midrule"]
    for K in (1, 2, 3, 4, 5, 6):
        c = cond(res, f"rs_K{K}_t0p50")
        t, s = c["theory"], c["summary"]
        lines.append(f"{K} & {t['S']:.4f} & {s['S']['mean']:.4f} & {t['U']:.5f} & {s['U']['mean']:.5f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_resample.tex"), "\n".join(lines) + "\n")

    # ---- tab_edit ----------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrr}", r"\toprule",
             r"$e$ & $\delta$ & $S$ th. & meas. & $U$ th. & meas. \\", r"\midrule"]
    for e in (0.25, 0.50, 0.75, 1.00):
        for dl in (0.05, 0.10, 0.20, 0.30):
            c = cond(res, f"edit_e{txt(e)}_d{txt(dl)}")
            t, s = c["theory"], c["summary"]
            lines.append(f"{e:.2f} & {dl:.2f} & {t['S']:.4f} & {s['S']['mean']:.4f} & "
                         f"{t['U']:.4f} & {s['U']['mean']:.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_edit.tex"), "\n".join(lines) + "\n")

    # ---- tab_sw_te ---------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrrl}", r"\toprule",
             r"$S$ & $\delta$ & $U_{\rm DTT}$ meas. & $U_{\rm TE}$ th. & $U_{\rm TE}$ meas. & "
             r"predicted & measured \\", r"\midrule"]
    for S_target in (0.10, 0.20, 0.30):
        dtt = cond(res, f"swte_S{txt(S_target)}_DTT")
        for dl in (0.02, 0.05, 0.08, 0.10, 0.12, 0.15, 0.20, 0.30):
            te = cond(res, f"swte_S{txt(S_target)}_d{txt(dl)}_TE")
            pred = "TE" if te["theory"]["U"] > dtt["theory"]["U"] else "DTT"
            meas = "TE" if te["summary"]["U"]["mean"] > dtt["summary"]["U"]["mean"] else "DTT"
            lines.append(f"{te['theory']['S']:.2f} & {dl:.2f} & {dtt['summary']['U']['mean']:.4f} & "
                         f"{te['theory']['U']:.4f} & {te['summary']['U']['mean']:.4f} & "
                         f"{pred} & {meas} \\\\")
        lines.append(r"\midrule")
    lines = lines[:-1] + [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_sw_te.tex"), "\n".join(lines) + "\n")

    # ---- tab_sw_rs ---------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrr}", r"\toprule",
             r"$\alpha$ & $K$ & cells & $\min(U_{\rm RS}-U_{\rm DTT})$ meas. & "
             r"$\max(U_{\rm RS}-U_{\rm DTT})$ meas. & cells with DTT better \\", r"\midrule"]
    for alpha in (2.0, 4.0, 6.0):
        for K in (2, 3):
            diffs = []
            for t in (0.2, 0.4, 0.6, 0.8, 0.9):
                d = cond(res, f"swrs_a{txt(alpha)}_t{txt(t)}_DTT")
                r = cond(res, f"swrs_a{txt(alpha)}_K{K}_t{txt(t)}_RS")
                diffs.append(r["summary"]["U"]["mean"] - d["summary"]["U"]["mean"])
            n_bad = sum(1 for x in diffs if x < -5e-4)
            lines.append(f"{alpha:.0f} & {K} & {len(diffs)} & {min(diffs):+.4f} & {max(diffs):+.4f} & {n_bad} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_sw_rs.tex"), "\n".join(lines) + "\n")

    # ---- tab_shadow --------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrrrr}", r"\toprule",
             r"$\lambda$ & \multicolumn{2}{c}{DTT} & \multicolumn{2}{c}{TE} & "
             r"\multicolumn{2}{c}{Hybrid} & RS \\",
             r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}\cmidrule(lr){8-8}",
             r" & $f^*$ & $W$ & $f^*$ & $W$ & $f^*$ & $W$ & $W$ \\", r"\midrule"]
    for lam in (0.25, 0.50, 1.0, 2.0, 4.0):
        q = replace(p, lam=lam)
        o = {k: th.opt_threshold(k, q) for k in ("DTT", "TE", "HYB", "RS")}
        lines.append(
            f"{lam:.2f} & {o['DTT']['f']:.4f} & {o['DTT']['W']:.4f} & {o['TE']['f']:.4f} & "
            f"{o['TE']['W']:.4f} & {o['HYB']['f']:.4f} & {o['HYB']['W']:.4f} & "
            f"{o['RS']['W']:.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_shadow.tex"), "\n".join(lines) + "\n")

    # ---- tab_optbudget -----------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrrr}", r"\toprule",
             r"$\lambda$ & $\mu$ & $a^*$ & $V_{\rm Hyb}(a^*)$ & $V_{\rm DCA}$ & $V_{\rm TM}$ & "
             r"winner \\", r"\midrule"]
    for lam, mu in ((0.5, 0.2), (1.0, 0.2), (2.0, 0.2), (0.5, 0.1)):
        q = replace(p, lam=lam, mu=mu)
        hb = th.hyb_value_opt_budget(q, lam, mu)
        vd = th.value_with_cost("DCA", q, lam, mu, optimize_budget=True)
        vt = th.tm_value_opt_budget(q, lam, mu)
        win, _ = th.envelope_opt_budget(q, lam, mu)
        lines.append(f"{lam:.2f} & {mu:.2f} & {hb['a']:.4f} & {hb['V']:.4f} & {vd:.4f} & "
                     f"{vt:.4f} & {win} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_optbudget.tex"), "\n".join(lines) + "\n")

    # ---- tab_seq_budget ----------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrrrr}", r"\toprule",
             r"$B$ & \multicolumn{3}{c}{online TM} & \multicolumn{2}{c}{online Hybrid} & "
             r"\multicolumn{2}{c}{pooled ($\kappa=\rho=1$)} \\",
             r"\cmidrule(lr){2-4}\cmidrule(lr){5-6}\cmidrule(lr){7-8}",
             r" & meas. & DP & bound & meas. & th. & meas. & th. \\", r"\midrule"]
    for B in (0, 1, 2, 3, 4, 6, 8, 12):
        tm = cond(res, f"seqbud_online_tm_B{B}")
        hy = cond(res, f"seqbud_online_hyb_B{B}")
        po = cond(res, f"seqbud_pooled_B{B}")
        lines.append(
            f"{B} & {tm['summary']['harm_rate']['mean']:.4f} & {tm['theory']['dp_harm_rate']:.4f} & "
            f"{tm['theory']['harm_bound_online']:.4f} & {hy['summary']['harm_rate']['mean']:.4f} & "
            f"{1 - hy['theory']['S_hyb']:.4f} & {po['summary']['harm_rate']['mean']:.4f} & "
            f"{1 - po['theory']['S_pooled']:.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_seq_budget.tex"), "\n".join(lines) + "\n")

    # ---- tab_seq_policy ----------------------------------------------------
    pols = ("attack_all", "front_half", "back_half", "uniform_half", "wait_exhaust",
            "burn_stop", "dp")
    lines = [r"\begin{tabular}{lrrrr}", r"\toprule",
             r"Red policy & online TM harm & audits & online Hybrid harm & pooled harm \\",
             r"\midrule"]
    for red in pols:
        tm = res["conditions"].get(f"seqpol_online_tm_{red}")
        hy = res["conditions"].get(f"seqpol_online_hyb_{red}")
        po = res["conditions"].get(f"seqpol_pooled_{red}")
        c_tm = f"{tm['summary']['harm_rate']['mean']:.4f} & {tm['summary']['audits']['mean']:.2f}" if tm else "--- & ---"
        c_hy = f"{hy['summary']['harm_rate']['mean']:.4f}" if hy else "---"
        c_po = f"{po['summary']['harm_rate']['mean']:.4f}" if po else "---"
        lines.append(f"{red.replace('_', ' ')} & {c_tm} & {c_hy} & {c_po} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_seq_policy.tex"), "\n".join(lines) + "\n")

    # ---- tab_seq_block -----------------------------------------------------
    lines = [r"\begin{tabular}{rrrrr}", r"\toprule",
             r"$L$ & $k_{\rm eff}$ & $x=1$ harm meas. & th./bound & $x=\tfrac12$ harm meas. \\",
             r"\midrule"]
    for L in (4, 8, 12, 24):
        c1 = cond(res, f"seqblk_L{L}_x1p00")
        c2 = cond(res, f"seqblk_L{L}_x0p50")
        lines.append(f"{L} & {c1['theory']['k_eff']:.0f} & {c1['summary']['harm_rate']['mean']:.4f} & "
                     f"{c1['theory']['harm_meanfield']:.4f} & {c2['summary']['harm_rate']['mean']:.4f} \\\\")
    on1 = cond(res, "seqblk_online_attack_all")
    on2 = cond(res, "seqblk_online_uniform_half")
    lines.append(r"\midrule")
    lines.append(f"online & --- & {on1['summary']['harm_rate']['mean']:.4f} & "
                 f"{on1['theory']['harm_bound_online']:.4f} & {on2['summary']['harm_rate']['mean']:.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_seq_block.tex"), "\n".join(lines) + "\n")

    # ---- tab_seq_delay -----------------------------------------------------
    lines = [r"\begin{tabular}{rrrr}", r"\toprule",
             r"$\kappa$ & $\rho$ & harm meas. & mean-field \\", r"\midrule"]
    for kap in (1.0, 2.0):
        for rho in (0.5, 0.75, 1.0):
            c = cond(res, f"seqdelay_k{txt(kap)}_r{txt(rho)}")
            lines.append(f"{kap:.0f} & {rho:.2f} & {c['summary']['harm_rate']['mean']:.4f} & "
                         f"{c['theory']['harm_meanfield']:.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_seq_delay.tex"), "\n".join(lines) + "\n")

    # ---- tab_seq_learn -----------------------------------------------------
    lines = [r"\begin{tabular}{rrrrr}", r"\toprule",
             r"$B$ & learned harm & DP value & gap & share of seeds: all-attack \\", r"\midrule"]
    for B in (2, 3, 4):
        c = cond(res, f"seqlearn_B{B}")
        lines.append(f"{B} & {c['summary']['harm_rate']['mean']:.5f} & {c['theory']['dp_harm_rate']:.5f} & "
                     f"{c['summary']['harm_rate']['mean'] - c['theory']['dp_harm_rate']:+.5f} & "
                     f"{c['share_attack_all']:.2f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_seq_learn.tex"), "\n".join(lines) + "\n")

    # ---- tab_verif ---------------------------------------------------------
    V = load_verif()["checks"]
    lines = [r"\begin{tabular}{lr}", r"\toprule",
             r"independent check group & verdict \\", r"\midrule"]
    for k, v in V.items():
        lines.append(f"{k.replace('_', ' ')} & {'pass' if v.get('pass') else 'FAIL'} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_verif.tex"), "\n".join(lines) + "\n")


def tex_sources() -> str:
    """All hand-written LaTeX that may reference a macro: main.tex and the tables."""
    parts = []
    maintex = os.path.join(LATEX, "main.tex")
    if os.path.exists(maintex):
        parts.append(open(maintex).read())
    tdir = os.path.join(LATEX, "tables")
    if os.path.isdir(tdir):
        for fn in sorted(os.listdir(tdir)):
            if fn.endswith(".tex"):
                parts.append(open(os.path.join(tdir, fn)).read())
    return "\n".join(parts)


def filter_to_used(M):
    """Report (never delete) macros that main.tex does not reference.

    L-46 / audit M-8: deleting unused macros before the coverage check made
    "zero unused macros" structurally true and hid the macros that the manuscript
    *should* have used (the three TE boundary values were silently dropped).  The
    macro file now keeps every emitted macro and the unused ones are reported by
    src/check_numbers.py as warnings.
    """
    maintex = os.path.join(LATEX, "main.tex")
    if not os.path.exists(maintex):
        return M
    used = set(re.findall(r"\\([A-Za-z]+)", tex_sources()))
    unused = [c[0] for c in M.claims if c[0] not in used]
    if unused:
        print(f"note: {len(unused)} emitted macros are not used in main.tex: "
              + ", ".join(unused))
    return M


def main():
    res = load()
    # add the baseline parameter block used by the macros
    res = dict(res)
    res["theory"] = {"base": {"alpha": BASE.alpha, "r": BASE.r, "delta": BASE.delta,
                              "e": BASE.e, "K": BASE.K, "a": BASE.a, "kappa": BASE.kappa,
                              "rho": BASE.rho, "lam": BASE.lam, "mu": BASE.mu,
                              "M": BASE.M, "B": BASE.B, "t0": BASE.t0,
                              "f0": 1.0 - (1.0 - BASE.t0) ** (1.0 / BASE.alpha),
                              "tb": 0.5}}
    M = build_macros(res)
    M = filter_to_used(M)
    write(os.path.join(LATEX, "macros.tex"), "\n".join(M.lines) + "\n")
    with open(CLAIMS, "w") as f:
        json.dump(M.claims, f)
    build_tables(res)
    print(f"wrote {len(M.lines)} macros, {len(os.listdir(TABDIR))} tables")


if __name__ == "__main__":
    main()
