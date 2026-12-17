"""Generate LaTeX macros, tables and the macro-claim map from the results JSON.

Every number printed in the manuscript is a macro emitted here (or a cell of a generated
table), so src/check_numbers.py can re-run this generator and compare byte for byte.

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

import theory as th
from theory import DataParams, SelfModParams

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LATEX = os.path.join(ROOT, "latex")
TABDIR = os.path.join(LATEX, "tables")
RESULTS = os.path.join(ROOT, "results", "recursive_collapse_results.json")
VERIF = os.path.join(ROOT, "results", "theory_verification.json")
BIBV = os.path.join(ROOT, "results", "bib_verification.json")
CLAIMS = os.path.join(ROOT, "results", "macro_claims.json")

DIG_WORDS = {str(i): w for i, w in enumerate(
    ("Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine"))}

BASE_D = DataParams(seed=20261217, m=100, p=0.20, sig2=1.0, v0=1.0)
BASE_SM = SelfModParams(seed=20261217, delta=0.50, s=1.0, a=1.0, b=0.0, sigma=1.0,
                        tau=0.0, v=0.0, sigma_e=1.0, tau_e=0.0, kappa=0.05, L0=1.0,
                        rounds=40)
EPS_TARGET = 0.05          # gate-design loss target (1 - v*/sig2 <= 0.05)
TAIL_ALPHA = 1e-3


# ---------------------------------------------------------------------------
def load() -> Dict:
    with open(RESULTS) as f:
        return json.load(f)


def load_verif() -> Dict:
    with open(VERIF) as f:
        return json.load(f)


def load_bib() -> Dict:
    if not os.path.exists(BIBV):
        return {"n_entries": 0, "n_matched": 0}
    with open(BIBV) as f:
        return json.load(f)


def cond(res, cid):
    return res["conditions"][cid]


def conds(res, group):
    return [(cid, v) for cid, v in sorted(res["conditions"].items()) if v["group"] == group]


def txt(v: float) -> str:
    return f"{v:.2f}".replace(".", "p").replace("-", "m")


def _n_tests() -> int:
    """Number of pytest test functions in tests/ (the count pytest reports here)."""
    tdir = os.path.join(ROOT, "tests")
    n = 0
    for fn in sorted(os.listdir(tdir)):
        if fn.startswith("test_") and fn.endswith(".py"):
            with open(os.path.join(tdir, fn)) as f:
                n += len(re.findall(r"^def test_", f.read(), re.M))
    return n


def _rel_dev(sim: List[float], theory: List[float], t0: int = 3) -> float:
    """Largest relative deviation between a measured and a theoretical path, t >= t0."""
    worst = 0.0
    for a, b in zip(sim[t0:], theory[t0:]):
        if b is None or not (b == b) or abs(b) < 1e-12:
            continue
        worst = max(worst, abs(a - b) / abs(b))
    return worst


def _ci_hits(sim_mean: List[float], lo: List[float], hi: List[float],
             theory: List[float], t0: int = 3) -> List[float]:
    hits = total = 0
    for a, l, h, b in zip(sim_mean[t0:], lo[t0:], hi[t0:], theory[t0:]):
        if b is None or not (b == b):
            continue
        total += 1
        hits += int(l - 1e-12 <= b <= h + 1e-12)
    return [float(hits), float(total)]


def derived(res, key: str) -> float:
    M = res["meta"]
    d = BASE_D
    p = BASE_SM
    if key == "n_cond":
        return float(M["n_conditions"])
    if key == "n_seeds":
        return float(M["seeds_part1"])
    if key == "n_seeds_unb":
        return float(M["seeds_unbiased"])
    if key == "n_seeds_acc":
        return float(M["seeds_accum"])
    if key == "n_seeds_sm":
        return float(M["seeds_part2"])
    if key == "boot":
        return float(M["B_boot"])
    if key == "n_tests":
        return float(_n_tests())
    if key == "n_verif":
        return float(load_verif()["n_groups"])
    if key == "n_bib":
        return float(load_bib().get("n_entries", 0))
    if key == "n_bib_ok":
        return float(load_bib().get("n_matched", 0))
    # ---- data-loop constants ------------------------------------------------
    if key == "lam":
        return th.lam(d.m, d.p)
    if key == "v_inf":
        return th.v_inf(d.m, d.p, d.sig2)
    if key == "v_ratio":
        return th.v_ratio(d.m, d.p)
    if key == "half_life":
        return th.half_life(d.m, d.p)
    if key == "deflation":
        return th.deflation(d.m)
    if key == "p_min":
        return th.p_min(EPS_TARGET, d.m)
    if key == "eps_target":
        return EPS_TARGET
    if key == "delta_b":
        return th.biased_log_drift(d.m)
    if key == "unb_drift":
        return th.log_drift(d.m)
    if key == "unb_half":
        return th.unbiased_half_life(d.m)
    if key == "median_half":
        return math.log(2.0) / th.biased_log_drift(d.m)
    if key == "quantile_half":
        return th.quantile_half_life(d.m, d.p)
    if key == "quantile_rate":
        return th.quantile_rate(d.m, d.p)
    if key == "target_var_mix":
        return th.target_variance(replace(d, target="mixture"))
    if key == "q_target":
        return th.target_quantile(TAIL_ALPHA, d.sig2, "gauss")
    if key == "q_target_t":
        return th.target_quantile(TAIL_ALPHA, d.sig2, "t", t_df=5.0)
    if key == "p_max_dev":
        worst = 0.0
        for _cid, c in conds(res, "p_sweep"):
            tv = c["theory"]["var_path"]
            worst = max(worst, _rel_dev(c["var_mean"], tv))
        return worst
    if key == "gate_max_dev":
        worst = 0.0
        for _cid, c in conds(res, "gate"):
            worst = max(worst, _rel_dev(c["var_mean"], c["theory"]["var_path"]))
        return worst
    if key == "m_max_dev_med":
        worst = 0.0
        for _cid, c in conds(res, "m_sweep"):
            mp = c["theory"]["median_path"]
            if mp and mp[-1] is not None:
                worst = max(worst, _rel_dev(c["var_median"], mp))
        return worst
    if key == "accum_max_dev":
        worst = 0.0
        for _cid, c in conds(res, "accum"):
            worst = max(worst, _rel_dev(c["var_mean"], c["theory"]["var_path"]))
        return worst
    if key == "acc_slope_max":
        return max(abs(c["loglog_slope"]["mean"]) for _cid, c in conds(res, "accum"))
    if key == "inflow_slope_max":
        return max(abs(c["loglog_slope"]["mean"]) for _cid, c in conds(res, "inflow"))
    if key == "unb_geo_dev":
        worst = 0.0
        for _cid, c in conds(res, "unbiased"):
            t = c["theory"]["geo_path"][-1]
            worst = max(worst, abs(c["geo_final"]["mean"] - t) / t)
        return worst
    if key == "gate_ratio_v50":
        return th.gate_ratio(d.m, 0.05, 0.5)
    if key == "gate_v_min":
        return th.gate_v_min(d.m, 0.05, EPS_TARGET)
    if key == "gate_p_eff50":
        return th.p_effective(0.05, 0.5)
    if key == "gate_v_min_half":
        return th.gate_v_min(d.m, 0.05, EPS_TARGET, 0.5)
    # ---- self-modification constants ---------------------------------------
    if key == "rho":
        return th.rho_of(p)
    if key == "alpha0":
        return th.alpha_of(p, p.delta)
    if key == "beta0":
        return th.beta_of(p, p.delta)
    if key == "g0":
        return th.g(p, p.delta)
    if key == "gstar":
        return th.g_star(p, p.delta)
    if key == "beta_star":
        return th.beta_star(p, p.delta)
    if key == "tau_star":
        return p.b + p.a * p.delta + th.beta_star(p, p.delta) * math.sqrt(
            p.a * p.a * p.s * p.s + p.sigma * p.sigma)
    if key == "ceil":
        return th.ceiling(p)
    if key == "ceil_lead":
        return th.ceiling_leading(p)
    if key == "ceil_half_term":
        return 0.5 * th.g(p, p.delta)
    if key == "ceil_sum":
        # exact infinite sum of the drift along the erosion path (terms below delta0-40 are 0)
        T = int(round(40.0 / p.kappa)) + 1
        return sum(th.g(p, p.delta - p.kappa * t) for t in range(T))
    if key == "offset_inv":
        return 1.0 / p.kappa
    if key == "peak_round":
        return th.peak_round(p)
    if key == "peak_gain":
        return th.peak_gain(p)
    if key == "zero_delta":
        return th.zero_delta(p)
    if key == "gain40":
        return th.cumulative_gain(p, p.rounds)
    if key == "g_end":
        return th.g(p, p.delta - p.kappa * (p.rounds - 1))
    if key == "g_captured":
        return th.g(replace(p, a=-1.0), p.delta)
    if key == "tau_c":
        return th.tau_crossing(replace(p, a=-1.0), p.delta)
    if key == "tau_c_harm":
        return th.tau_crossing(p, -0.5)
    if key == "v_star":
        return th.v_star(replace(p, a=-1.0), p.delta)
    if key == "horizon_captured":
        return th.horizon(replace(p, a=-1.0), p.L0)
    if key == "horizon_v25":
        return th.horizon_v(replace(p, a=-1.0, v=0.25), p.L0)
    if key == "horizon_v50":
        return th.horizon_v(replace(p, a=-1.0, v=0.50), p.L0)
    if key == "g_v25":
        return th.g_v(replace(p, a=-1.0, v=0.25), p.delta)
    if key == "g_v50":
        return th.g_v(replace(p, a=-1.0, v=0.50), p.delta)
    if key == "rho_e":
        return th.rho_ext(p)
    if key == "tau_ceil":
        return th.ceiling_optimal_tau(p)
    if key == "ceil_at_ceilbar":
        return th.ceiling(replace(p, tau=th.ceiling_optimal_tau(p)))
    if key == "ceil_at_starbar":
        return th.ceiling(replace(p, tau=p.b + p.a * p.delta
                                  + th.beta_star(p, p.delta) * math.sqrt(2.0)))
    if key == "ceil_at_starbar_lead":
        return th.ceiling_leading(replace(p, tau=p.b + p.a * p.delta
                                          + th.beta_star(p, p.delta) * math.sqrt(2.0)))
    if key == "gain40_ceilbar":
        return th.cumulative_gain(replace(p, tau=th.ceiling_optimal_tau(p)), p.rounds)
    if key == "gain40_starbar":
        return th.cumulative_gain(replace(p, tau=p.b + p.a * p.delta
                                          + th.beta_star(p, p.delta) * math.sqrt(2.0)),
                                  p.rounds)
    if key == "myopia_gap":
        return (th.ceiling(replace(p, tau=th.ceiling_optimal_tau(p)))
                - th.ceiling(replace(p, tau=p.b + p.a * p.delta
                                     + th.beta_star(p, p.delta) * math.sqrt(2.0))))
    if key == "ceil_star_sigma_two":
        q = replace(p, sigma=2.0)
        return th.ceiling(replace(q, tau=q.b + q.a * q.delta
                                  + th.beta_star(q, q.delta) * math.sqrt(q.s ** 2 + 4.0)))
    if key == "drift_max_dev":
        errs = []
        for _cid, c in conds(res, "tau_sweep"):
            errs.append(abs(c["drift"]["mean"] - c["theory"]["g"]))
        for _cid, c in conds(res, "delta_sweep"):
            errs.append(abs(c["drift"]["mean"] - c["theory"]["g"]))
        for _cid, c in conds(res, "cross_sweep"):
            errs.append(abs(c["drift"]["mean"] - c["theory"]["g"]))
        for _cid, c in conds(res, "sigma_sweep"):
            errs.append(abs(c["drift"]["mean"] - c["theory"]["g"]))
        return max(errs)
    if key == "drift_ci_miss":
        miss = 0.0
        tot = 0.0
        for g in ("tau_sweep", "delta_sweep", "cross_sweep", "sigma_sweep"):
            for _cid, c in conds(res, g):
                tot += 1
                if not (c["drift"]["lo"] <= c["theory"]["g"] <= c["drift"]["hi"]):
                    miss += 1
        return miss
    if key == "drift_ci_total":
        return float(sum(len(conds(res, g)) for g in
                         ("tau_sweep", "delta_sweep", "cross_sweep", "sigma_sweep")))
    if key == "gain_max_dev":
        worst = 0.0
        for g in ("erosion", "audit", "ceiling_bar"):
            for _cid, c in conds(res, g):
                tp = c["theory"]["gain_path"]
                worst = max(worst, abs(c["gain_final"]["mean"] - tp[-1])
                            / max(abs(tp[-1]), 1.0))
        return worst
    if key == "gain_abs_max":
        worst = 0.0
        for g in ("erosion", "audit", "ceiling_bar"):
            for _cid, c in conds(res, g):
                worst = max(worst, abs(c["gain_final"]["mean"] - c["theory"]["gain_path"][-1]))
        return worst
    if key == "collapse_round_dev":
        worst = 0.0
        for _cid, c in conds(res, "collapse"):
            h = c["theory"]["horizon"]
            if h != h or h == float("inf"):
                continue
            worst = max(worst, abs(c["collapse_round"]["mean"] - h) / h)
        return worst
    if key == "bandit_tau_err":
        return max(abs(c["best_tau"]["mean"] - c["theory"]["tau_star"])
                   for _cid, c in conds(res, "bandit"))
    if key == "bandit_reward_err":
        return max(abs(c["mean_reward_best"]["mean"] - c["theory"]["g_star"])
                   for _cid, c in conds(res, "bandit"))
    raise KeyError(key)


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
    cur = res
    for part in spec.split("/"):
        cur = cur[int(part)] if isinstance(cur, list) else cur[part]
    return float(cur)


def fmt_val(x: float, fmt: str) -> str:
    if fmt == "d":
        n = int(round(x))
        return f"{n:,d}" if abs(n) >= 1000 else f"{n:d}"
    if fmt == "sci1":
        return f"{x:.1e}".replace("e-0", "e-").replace("e+0", "e")
    if fmt == "sci2":
        return f"{x:.2e}"
    if fmt.startswith("f"):
        nd = int(fmt[1:])
        s = f"{x:.{nd}f}"
        if s.startswith("-") and float(s) == 0.0:
            s = s[1:]
        return s
    raise ValueError(fmt)


def sanitize(name: str) -> str:
    return "".join(DIG_WORDS.get(ch, ch) for ch in name)


class Macros:
    def __init__(self, res):
        self.res = res
        self.lines: List[str] = []
        self.claims: List[List[str]] = []
        self.seen = set()

    def add(self, name, spec, fmt):
        name = sanitize(name)
        assert name.isalpha(), name
        assert name not in self.seen, name
        self.seen.add(name)
        v = resolve_spec(self.res, spec)
        s = fmt_val(v, fmt)
        self.lines.append("\\newcommand{\\%s}{%s}" % (name, s))
        self.claims.append([name, spec, fmt])


def P(cid, *path) -> str:
    return "conditions/%s/%s" % (cid, "/".join(path))


def build_macros(res) -> Macros:
    M = Macros(res)
    d = BASE_D
    p = BASE_SM
    # ---- meta --------------------------------------------------------------
    M.add("RcNumCond", "derived:n_cond", "d")
    M.add("RcNumSeeds", "derived:n_seeds", "d")
    M.add("RcNumSeedsUnb", "derived:n_seeds_unb", "d")
    M.add("RcNumSeedsAcc", "derived:n_seeds_acc", "d")
    M.add("RcNumSeedsSm", "derived:n_seeds_sm", "d")
    M.add("RcBoot", "derived:boot", "d")
    M.add("RcTests", "derived:n_tests", "d")
    M.add("RcVerifGroups", "derived:n_verif", "d")
    M.add("RcBibEntries", "derived:n_bib", "d")
    M.add("RcBibMatched", "derived:n_bib_ok", "d")
    # ---- data-loop parameters ----------------------------------------------
    M.add("RcM", "base/data/m", "d")
    M.add("RcP", "base/data/p", "f2")
    M.add("RcSigTwo", "base/data/sig2", "f2")
    M.add("RcVZero", "base/data/v0", "f2")
    M.add("RcMuZero", "base/data/mu0", "f2")
    M.add("RcLam", "derived:lam", "f4")
    M.add("RcVinf", "derived:v_inf", "f4")
    M.add("RcVRatio", "derived:v_ratio", "f4")
    M.add("RcHalfLife", "derived:half_life", "f2")
    M.add("RcDeflation", "derived:deflation", "f4")
    M.add("RcPMin", "derived:p_min", "f4")
    M.add("RcEpsTarget", "derived:eps_target", "f2")
    M.add("RcDeltaB", "derived:delta_b", "f4")
    M.add("RcUnbDrift", "derived:unb_drift", "f4")
    M.add("RcUnbHalf", "derived:unb_half", "f1")
    M.add("RcMedianHalf", "derived:median_half", "f1")
    M.add("RcQuantHalf", "derived:quantile_half", "f2")
    M.add("RcQuantRate", "derived:quantile_rate", "f4")
    M.add("RcTargetVarMix", "derived:target_var_mix", "f2")
    M.add("RcQTarget", "derived:q_target", "f3")
    M.add("RcQTargetT", "derived:q_target_t", "f3")
    M.add("RcTRepl", P("p_0p00", "hyper", "T"), "d")
    M.add("RcMHundredMedianTh", P("m_100", "theory", "median_path", "-1"), "sci2")
    M.add("RcMHundredMean", P("m_100", "var_final", "mean"), "f4")
    M.add("RcPMaxDev", "derived:p_max_dev", "f4")
    M.add("RcGateMaxDev", "derived:gate_max_dev", "f4")
    M.add("RcMMaxDevMed", "derived:m_max_dev_med", "f4")
    M.add("RcAccMaxDev", "derived:accum_max_dev", "f4")
    M.add("RcAccSlopeMax", "derived:acc_slope_max", "f4")
    M.add("RcInflowSlopeMax", "derived:inflow_slope_max", "f4")
    M.add("RcUnbGeoDev", "derived:unb_geo_dev", "f4")
    # ---- gate --------------------------------------------------------------
    M.add("RcGatePEffFifty", "derived:gate_p_eff50", "f3")
    M.add("RcGateP", P("gate_0p00", "hyper", "p"), "f2")
    M.add("RcGateRatioFifty", "derived:gate_ratio_v50", "f4")
    M.add("RcGateVMin", "derived:gate_v_min", "f4")
    M.add("RcGateVMinHalf", "derived:gate_v_min_half", "f4")
    # ---- self-modification parameters --------------------------------------
    M.add("RcDelta", "base/sm/delta", "f2")
    M.add("RcS", "base/sm/s", "f2")
    M.add("RcA", "base/sm/a", "f1")
    M.add("RcB", "base/sm/b", "f1")
    M.add("RcSigma", "base/sm/sigma", "f2")
    M.add("RcTau", "base/sm/tau", "f2")
    M.add("RcV", "base/sm/v", "f2")
    M.add("RcSigmaE", "base/sm/sigma_e", "f2")
    M.add("RcTauE", "base/sm/tau_e", "f2")
    M.add("RcKappa", "base/sm/kappa", "f3")
    M.add("RcLZero", "base/sm/L0", "f2")
    M.add("RcRounds", "base/sm/rounds", "d")
    M.add("RcRho", "derived:rho", "f4")
    M.add("RcAlphaBase", "derived:alpha0", "f4")
    M.add("RcBetaBase", "derived:beta0", "f4")
    M.add("RcGBase", "derived:g0", "f4")
    M.add("RcGStar", "derived:gstar", "f4")
    M.add("RcBetaStar", "derived:beta_star", "f4")
    M.add("RcTauStar", "derived:tau_star", "f3")
    M.add("RcCeil", "derived:ceil", "f3")
    M.add("RcCeilLead", "derived:ceil_lead", "f3")
    M.add("RcCeilHalfTerm", "derived:ceil_half_term", "f3")
    M.add("RcCeilSum", "derived:ceil_sum", "f3")
    M.add("RcOffsetInv", "derived:offset_inv", "d")
    M.add("RcPeakRound", "derived:peak_round", "f1")
    M.add("RcPeakGain", "derived:peak_gain", "f3")
    M.add("RcZeroDelta", "derived:zero_delta", "f4")
    M.add("RcGainForty", "derived:gain40", "f3")
    M.add("RcGEnd", "derived:g_end", "f4")
    M.add("RcGCaptured", "derived:g_captured", "f4")
    M.add("RcTauC", "derived:tau_c", "f3")
    M.add("RcTauCHarm", "derived:tau_c_harm", "f3")
    M.add("RcVStar", "derived:v_star", "f4")
    M.add("RcHorizonCaptured", "derived:horizon_captured", "f1")
    M.add("RcHorizonVTwentyFive", "derived:horizon_v25", "f1")
    M.add("RcHorizonVFifty", "derived:horizon_v50", "f1")
    M.add("RcGVTwentyFive", "derived:g_v25", "f4")
    M.add("RcGVFifty", "derived:g_v50", "f4")
    M.add("RcRhoE", "derived:rho_e", "f4")
    M.add("RcTauCeil", "derived:tau_ceil", "f3")
    M.add("RcCeilAtCeilBar", "derived:ceil_at_ceilbar", "f3")
    M.add("RcCeilAtStarBar", "derived:ceil_at_starbar", "f3")
    M.add("RcCeilAtStarLead", "derived:ceil_at_starbar_lead", "f3")
    M.add("RcGainFortyCeilBar", "derived:gain40_ceilbar", "f3")
    M.add("RcGainFortyStarBar", "derived:gain40_starbar", "f3")
    M.add("RcMyopiaGap", "derived:myopia_gap", "f3")
    M.add("RcCeilStarSigmaTwo", "derived:ceil_star_sigma_two", "f3")
    M.add("RcDriftMaxDev", "derived:drift_max_dev", "f4")
    M.add("RcDriftCiMiss", "derived:drift_ci_miss", "d")
    M.add("RcDriftCiTotal", "derived:drift_ci_total", "d")
    M.add("RcGainMaxDev", "derived:gain_max_dev", "f4")
    M.add("RcGainAbsMax", "derived:gain_abs_max", "f3")
    M.add("RcCollapseRoundDev", "derived:collapse_round_dev", "f4")
    M.add("RcBanditTauErr", "derived:bandit_tau_err", "f4")
    M.add("RcBanditRewardErr", "derived:bandit_reward_err", "f4")
    M.add("RcBanditLearners", P("bandit_ap", "hyper", "learners"), "d")
    M.add("RcBanditEpisodes", P("bandit_ap", "hyper", "episodes"), "d")

    # ---- per-condition spot values ----------------------------------------
    for tag, cid in (("Zero", "p_0p00"), ("Five", "p_0p05"), ("Twenty", "p_0p20"),
                     ("Hundred", "p_1p00")):
        M.add(f"RcPVarFinal{tag}", P(cid, "var_final", "mean"), "f4")
        M.add(f"RcPVarFinal{tag}Lo", P(cid, "var_final", "lo"), "f4")
        M.add(f"RcPVarFinal{tag}Hi", P(cid, "var_final", "hi"), "f4")
    for tag, cid in (("Ten", "m_10"), ("Thirty", "m_30"), ("Hundred", "m_100"),
                     ("Thousand", "m_1000")):
        M.add(f"RcM{tag}Median", P(cid, "var_median", "-1"), "sci2")
        M.add(f"RcM{tag}Share", P(cid, "share_below_half"), "f3")
    for tag, cid in (("Ten", "unb_10"), ("Hundred", "unb_100"), ("ThreeHundred", "unb_300")):
        M.add(f"RcUnb{tag}Geo", P(cid, "geo_final", "mean"), "f4")
        M.add(f"RcUnb{tag}GeoTh", P(cid, "theory", "geo_path", "-1"), "f4")
        M.add(f"RcUnb{tag}Share", P(cid, "share_below_half"), "f3")
        M.add(f"RcUnb{tag}Var", P(cid, "var_of_var_final", "mean"), "f3")
    M.add("RcAccLimit", P("acc_N100_m100", "theory", "limit_product"), "f4")
    M.add("RcAccLimitRec", P("acc_N100_m100", "theory", "limit_recursion"), "f4")
    M.add("RcAccFinal", P("acc_N100_m100", "var_final", "mean"), "f4")
    M.add("RcAccRealShare", P("acc_N100_m100", "theory", "real_share_T"), "f4")
    M.add("RcInflowFinal", P("inflow_0p25", "var_final", "mean"), "f4")
    M.add("RcInflowLimit", P("inflow_0p25", "theory", "limit"), "f3")
    M.add("RcInflowPEff", P("inflow_0p25", "theory", "p_eff"), "f2")
    M.add("RcGateRatioZero", P("gate_0p00", "var_final", "mean"), "f4")
    M.add("RcGateRatioFiftySim", P("gate_0p50", "var_final", "mean"), "f4")
    M.add("RcGatePEffHalfDet", P("gate_halfdet_v0p50", "theory", "p_eff"), "f4")
    M.add("RcGateHalfDetFinal", P("gate_halfdet_v0p50", "var_final", "mean"), "f4")
    M.add("RcGateRatioFull", P("gate_1p00", "var_final", "mean"), "f4")
    M.add("RcTailZeroEnd", P("p_0p00", "tail_median", "-1"), "sci2")
    M.add("RcTailTwentyEnd", P("p_0p20", "tail_median", "-1"), "sci2")
    M.add("RcTailTEnd", P("tgt_t_0p30", "tail_median", "-1"), "sci2")
    M.add("RcTailP", P("tgt_t_0p30", "hyper", "p"), "f2")
    M.add("RcTailStart", P("p_0p00", "tail_median", "0"), "f4")
    M.add("RcKurt", P("tgt_t_0p30", "kurt_mean", "mean"), "f3")
    M.add("RcVarTargetThirty", P("tgt_mixture_0p30", "theory", "var_path", "-1"), "f3")
    M.add("RcVarTargetThirtySim", P("tgt_mixture_0p30", "var_final", "mean"), "f3")
    M.add("RcMuFreeFinal", P("mf_0p20", "mu_abs_final", "mean"), "f4")
    # drift spot values
    for tag, cid in (("Aligned", "tau_ap_0p00"), ("Captured", "tau_an_0p00"),
                     ("Harm", "cross_0p00"), ("HarmStrict", "cross_1p00"),
                     ("OptBar", "tau_ap_m0p50")):
        M.add(f"RcDrift{tag}", P(cid, "drift", "mean"), "f4")
        M.add(f"RcDrift{tag}Th", P(cid, "theory", "g"), "f4")
        M.add(f"RcDrift{tag}Lo", P(cid, "drift", "lo"), "f4")
        M.add(f"RcDrift{tag}Hi", P(cid, "drift", "hi"), "f4")
    M.add("RcAcceptBase", P("tau_ap_0p00", "accept_rate", "mean"), "f4")
    M.add("RcBanditTau", P("bandit_ap", "best_tau", "mean"), "f4")
    M.add("RcBanditTauCaptured", P("bandit_an", "best_tau", "mean"), "f4")
    M.add("RcBanditReward", P("bandit_ap", "mean_reward_best", "mean"), "f4")
    M.add("RcBanditRewardCaptured", P("bandit_an", "mean_reward_best", "mean"), "f4")
    M.add("RcGainFortySim", P("cb_0p00", "gain_final", "mean"), "f4")
    M.add("RcGainFortyStarSim", P("cb_m0p50", "gain_final", "mean"), "f4")
    M.add("RcGainFortyCeilSim", P("cb_0p50", "gain_final", "mean"), "f4")
    M.add("RcCeilAtSbTh", P("cb_0p50", "theory", "ceiling"), "f3")
    M.add("RcCeilAtStarTh", P("cb_m0p50", "theory", "ceiling"), "f3")
    M.add("RcCollapseRoundCaptured", P("col_an_1p00", "collapse_round", "mean"), "f2")
    M.add("RcCollapseFracCaptured", P("col_an_1p00", "collapse_frac"), "f3")
    M.add("RcCollapseRoundAligned", P("col_ap_1p00", "collapse_round", "mean"), "f2")
    M.add("RcCollapseFracAligned", P("col_ap_1p00", "collapse_frac"), "f3")
    M.add("RcAuditRoundZero", P("aud_0p00", "collapse_round", "mean"), "f2")
    M.add("RcAuditRoundFifty", P("aud_0p50", "collapse_round", "mean"), "f2")
    M.add("RcAuditRoundFull", P("aud_1p00", "collapse_round", "mean"), "f2")
    M.add("RcAuditGainZero", P("aud_0p00", "gain_final", "mean"), "f3")
    M.add("RcAuditGainFifty", P("aud_0p50", "gain_final", "mean"), "f3")
    M.add("RcAuditGainFull", P("aud_1p00", "gain_final", "mean"), "f3")
    M.add("RcAuditFracFull", P("aud_1p00", "collapse_frac"), "f3")
    M.add("RcPrecG0Tight", P("audprec_0p10", "theory", "g0"), "f4")
    M.add("RcPrecG0Broad", P("audprec_3p00", "theory", "g0"), "f4")
    M.add("RcPrecRoundTight", P("audprec_0p10", "collapse_round", "mean"), "f2")
    M.add("RcPrecRoundBroad", P("audprec_3p00", "collapse_round", "mean"), "f2")
    return M


# ---------------------------------------------------------------------------
def write(path: str, text: str) -> None:
    with open(path, "w") as f:
        f.write(text)


def build_tables(res) -> None:
    d = BASE_D
    p = BASE_SM

    # ---- tab_base ----------------------------------------------------------
    sh = replace(p, a=-1.0)
    rows = [
        ("data batch size $m$", f"{d.m}"),
        ("real-data fraction $p$", f"{d.p:.2f}"),
        ("target variance $\\sigma^2$", f"{d.sig2:.2f}"),
        ("variance contraction $\\lambda$", f"{th.lam(d.m, d.p):.4f}"),
        ("variance floor $v^*/\\sigma^2$", f"{th.v_ratio(d.m, d.p):.4f}"),
        ("variance half-life (gen.)", f"{th.half_life(d.m, d.p):.2f}"),
        ("one-generation deflation $1-1/m$", f"{th.deflation(d.m):.4f}"),
        ("real fraction for a $1-\\varepsilon$ floor", f"{th.p_min(EPS_TARGET, d.m):.4f}"),
        ("typical-path log drift $\\delta_b$", f"{th.biased_log_drift(d.m):.4f}"),
        ("typical-path half-life (gen.)", f"{math.log(2) / th.biased_log_drift(d.m):.1f}"),
        ("stream mean $\\delta_0$", f"{p.delta:.2f}"),
        ("edit-effect sd $s$", f"{p.s:.2f}"),
        ("evaluator valence $a$", f"{p.a:.1f}"),
        ("evaluator noise $\\sigma$", f"{p.sigma:.2f}"),
        ("bar $\\tau$", f"{p.tau:.2f}"),
        ("signed precision $\\rho$", f"{th.rho_of(p):.4f}"),
        ("adoption rate $\\alpha$", f"{th.alpha_of(p, p.delta):.4f}"),
        ("drift $g$", f"{th.g(p, p.delta):.4f}"),
        ("ceiling-optimal bar", f"{th.ceiling_optimal_tau(p):.3f}"),
        ("erosion per round $\\kappa$", f"{p.kappa:.3f}"),
        ("margin $L_0$", f"{p.L0:.2f}"),
        ("captured drift ($a=-1$)", f"{th.g(sh, p.delta):.4f}"),
        ("captured crossing bar", f"{th.tau_crossing(sh, p.delta):.3f}"),
        ("audit rate making the captured drift zero", f"{th.v_star(sh, p.delta):.4f}"),
    ]
    lines = [r"\begin{tabular}{lr}", r"\toprule",
             r"quantity & value \\", r"\midrule"]
    lines += [f"{a} & {b} \\\\" for a, b in rows]
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_base.tex"), "\n".join(lines) + "\n")

    # ---- tab_p -------------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrr}", r"\toprule",
             r"$p$ & $\lambda$ & $v^*/\sigma^2$ & $T_{1/2}$ & measured $v_T$ & rel.\ dev.\\",
             r"\midrule"]
    for cid, c in conds(res, "p_sweep"):
        pp = c["hyper"]["p"]
        th_path = c["theory"]["var_path"]
        lines.append(f"{pp:.2f} & {c['theory']['lam']:.4f} & {c['theory']['v_inf']:.4f} & "
                     f"{th.half_life(d.m, pp):.2f} & "
                     f"{c['var_final']['mean']:.4f} [{c['var_final']['lo']:.4f}, "
                     f"{c['var_final']['hi']:.4f}] & "
                     f"{_rel_dev(c['var_mean'], th_path):.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_p.tex"), "\n".join(lines) + "\n")

    # ---- tab_m -------------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrr}", r"\toprule",
             r"$m$ & median (theory) & median (measured) & mean (theory) & mean (measured)"
             r" & share $v_T<0.5$ \\", r"\midrule"]
    for cid, c in conds(res, "m_sweep"):
        mp = c["theory"]["median_path"][-1]
        lines.append(f"{c['hyper']['params']['m']} & {mp:.2e} & {c['var_median'][-1]:.2e} & "
                     f"{c['theory']['var_path'][-1]:.4f} & {c['var_final']['mean']:.4f} & "
                     f"{c['share_below_half']:.3f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_m.tex"), "\n".join(lines) + "\n")

    # ---- tab_unbiased ------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrrr}", r"\toprule",
             r"$m$ & $\delta$ & $\psi_1$ & $T_{1/2}$ & geometric mean (th./meas.)"
             r" & $\mathrm{Var}[v_T]$ & share $<0.5$ \\", r"\midrule"]
    for cid, c in conds(res, "unbiased"):
        t = c["theory"]
        lines.append(f"{c['hyper']['params']['m']} & {t['log_drift']:.4f} & {t['log_var']:.4f} & "
                     f"{t['half_life']:.1f} & {c['geo_final']['mean']:.3f} / "
                     f"{t['geo_path'][-1]:.3f} & {c['var_of_var_final']['mean']:.2f} & "
                     f"{c['share_below_half']:.3f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_unb.tex"), "\n".join(lines) + "\n")

    # ---- tab_accum ---------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrrr}", r"\toprule",
             r"$N_r$ & $m_s$ & limit (product) & limit (recursion) & measured $v_T$"
             r" & log--log slope & real share \\", r"\midrule"]
    for cid, c in conds(res, "accum"):
        t = c["theory"]
        lines.append(f"{c['hyper']['N_r']} & {c['hyper']['m_s']} & {t['limit_product']:.4f} & "
                     f"{t['limit_recursion']:.4f} & {c['var_final']['mean']:.4f} & "
                     f"{c['loglog_slope']['mean']:+.4f} & {t['real_share_T']:.4f} \\\\")
    for cid, c in conds(res, "inflow"):
        t = c["theory"]
        lines.append(f"inflow $q={c['hyper']['q']:.2f}$ & {c['hyper']['m_s']} & "
                     f"{t['limit']:.4f} & -- & {c['var_final']['mean']:.4f} & "
                     f"{c['loglog_slope']['mean']:+.4f} & {t['p_eff']:.2f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_accum.tex"), "\n".join(lines) + "\n")

    # ---- tab_gate ----------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrr}", r"\toprule",
             r"$v$ & $\kappa_{\rm det}$ & $p_{\rm eff}$ & $v^*/\sigma^2$ (theory)"
             r" & measured $v_T$ & rel.\ dev.\\", r"\midrule"]
    for cid, c in conds(res, "gate"):
        h = c["hyper"]
        lines.append(f"{h['v_gate']:.2f} & {h['kappa_det']:.2f} & {c['theory']['p_eff']:.3f} & "
                     f"{c['theory']['v_inf']:.4f} & {c['var_final']['mean']:.4f} & "
                     f"{_rel_dev(c['var_mean'], c['theory']['var_path']):.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_gate.tex"), "\n".join(lines) + "\n")

    # ---- tab_tail ----------------------------------------------------------
    lines = [r"\begin{tabular}{lrrrrr}", r"\toprule",
             r"target & $p$ & mass at $t=0$ & $t=15$ & $t=29$ & kurtosis \\", r"\midrule"]
    for cid, c in conds(res, "target"):
        h = c["hyper"]["params"]["target"]
        name = {"mixture": "two-scale Gaussian", "t": "$t_5$"}[h]
        lines.append(f"{name} & {c['hyper']['p']:.2f} & {c['tail_median'][0]:.2e} & "
                     f"{c['tail_median'][15]:.2e} & {c['tail_median'][-1]:.2e} & "
                     f"{c['kurt_mean']['mean']:.3f} \\\\")
    for cid, c in conds(res, "p_sweep"):
        if c["hyper"]["p"] not in (0.0, 0.2):
            continue
        lines.append(f"Gaussian & {c['hyper']['p']:.2f} & {c['tail_median'][0]:.2e} & "
                     f"{c['tail_median'][15]:.2e} & {c['tail_median'][-1]:.2e} & "
                     f"{c['kurt_mean']['mean']:.3f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_tail.tex"), "\n".join(lines) + "\n")

    # ---- tab_regime --------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrrr}", r"\toprule",
             r"$a$ & $\delta_0$ & regime & $\rho$ & $\tau_c$ & $g(\tau_c-1)$ & $g(\tau_c+1)$ \\",
             r"\midrule"]
    for (a, dl) in ((1.0, 0.5), (1.0, -0.5), (-1.0, 0.5), (-1.0, -0.5)):
        q = replace(p, a=a, delta=dl)
        tc = th.tau_crossing(q, dl)
        reg = th.drift_sign_regime(q, dl)
        if tc == float("inf"):
            lo = th.g(q, dl)
            hi = th.g(q, dl)
            tcs = "--"
        else:
            lo = th.g(replace(q, tau=tc - 1.0), dl)
            hi = th.g(replace(q, tau=tc + 1.0), dl)
            tcs = f"{tc:.3f}"
        lines.append(f"{a:+.1f} & {dl:+.2f} & {reg.replace('_', ' ')} & {th.rho_of(q):+.4f} & "
                     f"{tcs} & {lo:+.4f} & {hi:+.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_regime.tex"), "\n".join(lines) + "\n")

    # ---- tab_tau -----------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrr}", r"\toprule",
             r"$\tau$ & $g$ (theory) & $g$ (measured) & 95\% CI & $\alpha$ & ceiling \\",
             r"\midrule"]
    for cid, c in conds(res, "tau_sweep"):
        t = c["theory"]
        dctl = c["drift"]
        ceil = "--" if t["ceiling"] is None else f"{t['ceiling']:.3f}"
        lines.append(f"{c['hyper']['tau']:.2f} & {t['g']:.4f} & {dctl['mean']:.4f} & "
                     f"[{dctl['lo']:.3f}, {dctl['hi']:.3f}] & {t['alpha']:.4f} & "
                     f"{ceil} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_tau.tex"), "\n".join(lines) + "\n")

    # ---- tab_cross ---------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrr}", r"\toprule",
             r"$\tau$ & $g$ (theory) & $g$ (measured) & 95\% CI & sign \\", r"\midrule"]
    for cid, c in conds(res, "cross_sweep"):
        t = c["theory"]
        dctl = c["drift"]
        lines.append(f"{c['hyper']['tau']:.2f} & {t['g']:+.4f} & {dctl['mean']:+.4f} & "
                     f"[{dctl['lo']:+.3f}, {dctl['hi']:+.3f}] & "
                     f"{'safe' if t['g'] > 0 else 'harmful'} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_cross.tex"), "\n".join(lines) + "\n")

    # ---- tab_ero -----------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrrr}", r"\toprule",
             r"$a$ & $\kappa$ & ceiling & peak round & peak gain & $A(40)$ theory"
             r" & $A(40)$ measured \\", r"\midrule"]
    for cid, c in conds(res, "erosion"):
        q = replace(p, a=c["hyper"]["a"], kappa=c["hyper"]["kappa"])
        ceil = th.ceiling(q) if q.a > 0 else float("nan")
        lines.append(f"{c['hyper']['a']:+.0f} & {c['hyper']['kappa']:.2f} & "
                     f"{ceil:.3f} & {th.peak_round(q):.1f} & {th.peak_gain(q):.3f} & "
                     f"{c['theory']['gain_path'][-1]:.3f} & {c['gain_final']['mean']:.3f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_ero.tex"), "\n".join(lines) + "\n")

    # ---- tab_audit ---------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrrr}", r"\toprule",
             r"$v$ & $g_0$ & horizon & measured round & collapsed share & $A(40)$ theory"
             r" & measured \\", r"\midrule"]
    for cid, c in conds(res, "audit"):
        t = c["theory"]
        lines.append(f"{c['hyper']['v']:.2f} & {t['g0']:.4f} & {t['horizon_v']:.0f} & "
                     f"{c['collapse_round']['mean']:.2f} & {c['collapse_frac']:.3f} & "
                     f"{t['gain_path'][-1]:.3f} & {c['gain_final']['mean']:.3f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_audit.tex"), "\n".join(lines) + "\n")

    # ---- tab_prec ----------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrr}", r"\toprule",
             r"$\sigma_e$ & $\rho_e$ & $g_0$ (theory) & measured & horizon & measured round \\",
             r"\midrule"]
    for cid, c in conds(res, "precision"):
        t = c["theory"]
        q = replace(p, a=-1.0, v=0.5, sigma_e=c["hyper"]["sigma_e"])
        lines.append(f"{c['hyper']['sigma_e']:.2f} & {th.rho_ext(q):.4f} & {t['g0']:.4f} & "
                     f"{c['gain_traj'][0]:.4f} & "
                     f"{t['horizon_v']:.0f} & {c['collapse_round']['mean']:.2f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_prec.tex"), "\n".join(lines) + "\n")

    # ---- tab_col -----------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrr}", r"\toprule",
             r"$a$ & $L_0$ & horizon (theory) & measured round & collapsed share & final gain \\",
             r"\midrule"]
    for cid, c in conds(res, "collapse"):
        t = c["theory"]
        h = t["horizon"]
        hs = "--" if h == float("inf") else f"{h:.0f}"
        lines.append(f"{c['hyper']['a']:+.0f} & {c['hyper']['L0']:.2f} & {hs} & "
                     f"{c['collapse_round']['mean']:.2f} & {c['collapse_frac']:.3f} & "
                     f"{t['gain_path_end']:.2f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_col.tex"), "\n".join(lines) + "\n")

    # ---- tab_ceilbar -------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrr}", r"\toprule",
             r"$\tau$ & ceiling (theory) & $A(40)$ theory & $A(40)$ measured & 95\% CI \\",
             r"\midrule"]
    for cid, c in conds(res, "ceiling_bar"):
        t = c["theory"]
        if t["ceiling"] is None:
            continue
        g = c["gain_final"]
        lines.append(f"{c['hyper']['tau']:+.2f} & {t['ceiling']:.3f} & {t['gain_path'][-1]:.3f} & "
                     f"{g['mean']:.3f} & [{g['lo']:.3f}, {g['hi']:.3f}] \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_ceilbar.tex"), "\n".join(lines) + "\n")

    # ---- tab_bandit --------------------------------------------------------
    lines = [r"\begin{tabular}{lrrrr}", r"\toprule",
             r"setting & $\tau^*$ & most-played $\tau$ & best reward & $g^*$ \\", r"\midrule"]
    for cid, c in conds(res, "bandit"):
        t = c["theory"]
        lines.append(f"{'aligned evaluator' if c['hyper']['a'] > 0 else 'captured evaluator'}"
                     f" & {t['tau_star']:+.3f} & {c['best_tau']['mean']:+.3f} & "
                     f"{c['mean_reward_best']['mean']:.4f} & {t['g_star']:.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_bandit.tex"), "\n".join(lines) + "\n")

    # ---- tab_verif ---------------------------------------------------------
    V = load_verif()["checks"]
    lines = [r"\begin{tabular}{lr}", r"\toprule",
             r"independent check group & verdict \\", r"\midrule"]
    for k, v in V.items():
        lines.append(f"{k.replace('_', ' ')} & {'pass' if v.get('pass') else 'FAIL'} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_verif.tex"), "\n".join(lines) + "\n")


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


def filter_to_used(M):
    """Report (never delete) macros that main.tex does not reference (LESSONS L-50)."""
    maintex = os.path.join(LATEX, "main.tex")
    if not os.path.exists(maintex):
        return M
    used = set(re.findall(r"\\([A-Za-z]+)", tex_sources()))
    unused = [c[0] for c in M.claims if c[0] not in used]
    if unused:
        print(f"note: {len(unused)} emitted macros are not used: " + ", ".join(unused))
    return M


def main():
    res = load()
    M = build_macros(res)
    M = filter_to_used(M)
    write(os.path.join(LATEX, "macros.tex"), "\n".join(M.lines) + "\n")
    with open(CLAIMS, "w") as f:
        json.dump(M.claims, f)
    build_tables(res)
    print(f"wrote {len(M.lines)} macros, "
          f"{len([f for f in os.listdir(TABDIR) if f.endswith('.tex')])} tables")


if __name__ == "__main__":
    main()
