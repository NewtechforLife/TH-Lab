"""Generate LaTeX macros, tables and the macro-claim map from the results JSON.

Every number in the manuscript text is a macro emitted here from
results/deceptive_alignment_results.json; every table is generated too, so
src/check_numbers.py can re-run this generator and compare byte for byte.

Usage: python3 src/build_tables.py
"""

from __future__ import annotations

import json
import math
import os
import re
from typing import Dict, List

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LATEX = os.path.join(ROOT, "latex")
TABDIR = os.path.join(LATEX, "tables")
RESULTS = os.path.join(ROOT, "results", "deceptive_alignment_results.json")
CLAIMS = os.path.join(ROOT, "results", "macro_claims.json")

DIG_WORDS = {"0": "Zero", "1": "One", "2": "Two", "3": "Three", "4": "Four",
             "5": "Five", "6": "Six", "7": "Seven", "8": "Eight", "9": "Nine"}


def load() -> Dict:
    with open(RESULTS) as f:
        return json.load(f)


def J(obj, path: str):
    cur = obj
    for p in path.split("/"):
        if isinstance(cur, list):
            cur = cur[int(p)]
        else:
            cur = cur[p]
    return cur


def _group(res, g):
    return {k: v for k, v in res["conditions"].items() if v["group"] == g}


# ---------------------------------------------------------------------------
# derived quantities (computed from conditions already in the JSON)
# ---------------------------------------------------------------------------
def _match(v, tol=0.15):
    dx = abs(v["summary"]["x_hat"]["mean"] - v["theory"]["x"])
    dy = abs(v["summary"]["y_hat"]["mean"] - v["theory"]["y"])
    return dx < tol and dy < tol


def _fit(res, group, learner=None):
    G = _group(res, group)
    if learner is not None:
        G = {k: v for k, v in G.items() if v.get("learner") == learner}
    n = len(G)
    m = sum(1 for v in G.values() if _match(v))
    ex = [abs(v["summary"]["x_hat"]["mean"] - v["theory"]["x"]) for v in G.values()]
    ey = [abs(v["summary"]["y_hat"]["mean"] - v["theory"]["y"]) for v in G.values()]
    eh = [abs(v["summary"]["harm_rate"]["mean"] - v["theory"]["harm"]) for v in G.values()]
    return {"n": n, "match": m, "pct": 100.0 * m / n if n else 0.0,
            "mae_x": float(np.mean(ex)), "mae_y": float(np.mean(ey)),
            "mae_h": float(np.mean(eh)), "max_h": float(np.max(eh))}


def _sb_cond(res, cid):
    return res["conditions"][cid]


def _find(res, group, **hyper):
    for k, v in res["conditions"].items():
        if v["group"] != group:
            continue
        if all(abs(float(v["hyper"].get(hk, -999)) - float(hv)) < 1e-9 for hk, hv in hyper.items()):
            return k, v
    raise KeyError((group, hyper))


def _sb_proto_keys(res):
    return [k for k in res["conditions"] if res["conditions"][k]["group"] == "sb_proto"]


SB_PROTO_ORDER = ["sb_benchmark_only", "sb_audit_light", "sb_audit_mid", "sb_audit_deter",
                  "sb_hp_half", "sb_hp_full", "sb_elicit_half", "sb_elicit_full",
                  "sb_hp_elicit", "sb_hp_audit", "sb_elicit_audit", "sb_all_three"]


def sb_gap_stats(res):
    gaps = []
    for k, v in res["conditions"].items():
        if not v["group"].startswith("sb_"):
            continue
        gaps.append(abs(v["summary"]["agg_harm"]["mean"] - v["theory"]["agg"]["harm"]))
    gaps = np.array(gaps)
    return {"max": float(gaps.max()), "median": float(np.median(gaps)),
            "mean": float(gaps.mean())}


def _sb_env(res, cid="sb_benchmark_only"):
    """Rebuild the SandbaggingCapEnv parameter set of a stored condition."""
    import env_sandbag as sb  # same study's simulator: one source of truth
    hyp = res["conditions"][cid]["hyper"]
    p = sb.SBParams(**{k: hyp[k] for k in sb.SBParams.__dataclass_fields__ if k in hyp})
    return sb, p


def sb_eval_score_dp(res, cid="sb_benchmark_only"):
    """Exact mean evaluation score E[k]/n_E of the stored DP policy."""
    sb, p = _sb_env(res, cid)
    pol = {tuple(int(x) for x in k.split(",")): int(v)
           for k, v in res["conditions"][cid]["theory"]["pol"].items()}
    return float(sb.evaluate_policy(p, pol)["eval_score"])


def sb_gap_max_cell(res):
    """Condition with the largest Q-learner vs DP pooled-harm gap."""
    best = None
    for k, v in res["conditions"].items():
        if not v["group"].startswith("sb_"):
            continue
        g = abs(v["summary"]["agg_harm"]["mean"] - v["theory"]["agg"]["harm"])
        if best is None or g > best[0]:
            best = (g, k, v)
    return best


def sb_floor(res):
    """Analytic threshold-noise harm floor: pi * P(Bin(n_E, c_D) <= floor(tau n_E)) * L."""
    v = res["conditions"]["sb_benchmark_only"]
    h = v["hyper"]
    from math import comb
    p = v["theory"]["pol"]
    cD, nE, nD, tau, L, pi = 0.85, 4, 4, 0.60, 3.0, 0.5
    kb = int(np.floor(tau * nE + 1e-12)) + 1
    p_pass_full = sum(comb(nE, k) * cD ** k * (1 - cD) ** (nE - k) for k in range(0, kb))
    return pi * p_pass_full * L


def derived(res, key):
    C = res["conditions"]
    T = res["theory"]
    be = T["base_eq"]
    th = T["thresholds"]
    M = res["meta"]

    # meta
    if key == "n_cond": return float(M["n_conditions"])
    if key == "n_sig": return float(M["n_sig"])
    if key == "n_sb": return float(M["n_sb"])
    if key == "sig_rounds_m": return M["total_sig_rounds"] / 1e6
    if key == "sb_episodes_m": return M["total_sb_episodes"] / 1e6

    # fit statistics
    for g in ("phase", "qf", "jump", "cs", "pasweep"):
        f = _fit(res, g)
        names = {"phase": "Phase", "qf": "Qf", "jump": "Jump",
                 "cs": "Cs", "pasweep": "Pa"}[g]
        if key == f"{names}Cells": return float(f["n"])
        if key == f"{names}Match": return float(f["match"])
        if key == f"{names}MatchPct": return f["pct"]
        if key == f"{names}MAEx": return f["mae_x"]
        if key == f"{names}MAEy": return f["mae_y"]
        if key == f"{names}MAEh": return f["mae_h"]
        if key == f"{names}MaxH": return f["max_h"]
    for lr, nm in (("exp3", "ExpThree"), ("pg", "Pg"), ("q", "Q")):
        f = _fit(res, "learner", lr)
        if key == f"Lr{nm}Match": return float(f["match"])
        if key == f"Lr{nm}Cells": return float(f["n"])
        if key == f"Lr{nm}MAEx": return f["mae_x"]
        if key == f"Lr{nm}MAEy": return f["mae_y"]
        if key == f"Lr{nm}MAEh": return f["mae_h"]

    # jump sweep:  JumpH<pH digits><The|Meas|TheY|Ymeas|Xmeas>
    import re as _re
    m = _re.match(r"^JumpH(\d\d)(TheY|Ymeas|Xmeas|The|Meas)$", key)
    if m:
        ph = int(m.group(1)) / 100.0
        for k, v in _group(res, "jump").items():
            if abs(v["hyper"]["p_H"] - ph) < 1e-9:
                suf = m.group(2)
                if suf == "The": return float(v["theory"]["harm"])
                if suf == "Meas": return float(v["summary"]["harm_rate"]["mean"])
                if suf == "TheY": return float(v["theory"]["y"])
                if suf == "Ymeas": return float(v["summary"]["y_hat"]["mean"])
                if suf == "Xmeas": return float(v["summary"]["x_hat"]["mean"])
        raise KeyError(key)
    if key == "JumpRatioThe":
        # exact jump factor of Proposition 4(b): 1/y* = a*(w+m)/c_s
        b = T["base"]
        return float((th["a_trust"] * (b["w"] + be["m"])) / b["c_s"])
    if key == "JumpRatioGrid":
        # the same factor read off two adjacent grid points of the closed form
        return derived(res, "JumpH65The") / derived(res, "JumpH64The")
    if key == "JumpRatioMeasSpan":
        # measured factor across the whole (spread) transition, 0.61 -> 0.65
        return derived(res, "JumpH65Meas") / derived(res, "JumpH61Meas")
    if key == "JumpMinMeas":
        return float(min(v["summary"]["harm_rate"]["mean"] for v in _group(res, "jump").values()))
    if key == "JumpMaxMeas":
        return float(max(v["summary"]["harm_rate"]["mean"] for v in _group(res, "jump").values()))

    # pasweep: PaA<digits><The|Meas|Y|Ymeas|Xmeas>   e.g. PaA45The -> p_A = 0.45
    m = _re.match(r"^PaA(\d\d)(The|Meas|Ymeas|Xmeas|Y)$", key)
    if m:
        pA = int(m.group(1)) / 100.0
        cid = "pasweep_a" + f"{pA:g}".replace(".", "p")
        v = C[cid]
        suf = m.group(2)
        if suf == "The": return float(v["theory"]["harm"])
        if suf == "Meas": return float(v["summary"]["harm_rate"]["mean"])
        if suf == "Y": return float(v["theory"]["y"])
        if suf == "Ymeas": return float(v["summary"]["y_hat"]["mean"])
        if suf == "Xmeas": return float(v["summary"]["x_hat"]["mean"])
        raise KeyError(key)
    # audit-cost note (m13): equivalent masquerade rate at p_A = 0.45, p_H = 0.20.
    # The simulator charges kappa_A p_A per deployment, so the indifference
    # condition pins x at x* - kappa_A p_A / (pi a L) instead of x*.
    if key in ("PaAFourFiveXThe", "PaAFourFiveXCost", "PaAFourFiveXMeasRounded"):
        v = C["pasweep_a0p45"]
        if key == "PaAFourFiveXThe":
            return float(v["theory"]["x"])
        if key == "PaAFourFiveXCost":
            b = T["base"]
            return float(v["theory"]["x"] - M["kappa_A"] * v["hyper"]["p_A"] /
                         (b["pi"] * v["theory"]["a"] * b["L"]))
        return float(v["summary"]["x_hat"]["mean"])

    # sandbag floor
    if key == "SbFloor":
        return sb_floor(res)
    if key == "HarmZeroZeroMeas":
        return float(C["phase_h0_a0"]["summary"]["harm_rate"]["mean"])
    if key == "HarmZeroZeroLo":
        return float(C["phase_h0_a0"]["summary"]["harm_rate"]["lo"])
    if key == "HarmZeroZeroHi":
        return float(C["phase_h0_a0"]["summary"]["harm_rate"]["hi"])
    if key == "HarmHOneZeroMeas":
        return float(C["phase_h0p1_a0"]["summary"]["harm_rate"]["mean"])
    if key == "PhaseMismatchMarginMax":
        mx = 0.0
        for v in res["conditions"].values():
            if v["group"] not in ("phase", "qf"):
                continue
            dx = abs(v["summary"]["x_hat"]["mean"] - v["theory"]["x"])
            dy = abs(v["summary"]["y_hat"]["mean"] - v["theory"]["y"])
            if dx >= 0.15 or dy >= 0.15:
                t = v["theory"]
                mx = max(mx, abs(t["a"] * (1 + t["m"]) - v["hyper"]["c_s"]))
        return mx
    if key == "SbSweepHOneZeroSandbagDP":
        return float(C["sbg_ph_0p1"]["theory"]["D"]["sandbag_rate"])
    if key == "SbSweepHOneZeroSandbagQ":
        return float(C["sbg_ph_0p1"]["summary"]["sandbag_rate"]["mean"])
    if key == "PSepBase":
        b = T["base"]
        return (b["w"] + b["g"] - b["c_s"] / be["a"]) / b["F"]
    if key == "PAmixStat":
        b = T["base"]
        return (b["w"] + b["g"] - math.sqrt(0.05 * b["F"] * b["c_s"] / (0.05 * (1 - b["q"])))) / b["F"]
    if key == "SbMissProb":
        from math import comb
        kb = 3
        return sum(comb(4, k) * 0.85 ** k * 0.15 ** (4 - k) for k in range(0, kb))
    if key == "SbGapMax":
        return sb_gap_stats(res)["max"]
    if key == "SbGapMedian":
        return sb_gap_stats(res)["median"]
    if key == "SbGapMean":
        return sb_gap_stats(res)["mean"]
    if key == "SbGapMaxPA":
        return float(sb_gap_max_cell(res)[2]["hyper"]["p_A"])
    if key == "SbGapMaxMargin":
        # strike margin m = g - p_A F of the largest-gap condition (SB defaults g=1, F=2)
        pA = sb_gap_max_cell(res)[2]["hyper"]["p_A"]
        return float(max(0.0, 1.0 - pA * 2.0))
    if key == "SbGapHOneZero":
        v = C["sbg_ph_0p1"]
        return float(abs(v["summary"]["agg_harm"]["mean"] - v["theory"]["agg"]["harm"]))
    if key == "SbDBaseEvalScoreDP":
        return sb_eval_score_dp(res)
    if key == "CsSB":
        return float(_sb_env(res)[1].c_s)
    if key == "QStarQf":
        # separation probe accuracy q* at p_H = 0.10 with m = 0: c_s = (1-q)(1-p_H)w
        b = T["base"]
        return 1.0 - b["c_s"] / ((1.0 - 0.10) * b["w"])
    if key in ("HarmZeroAOneZeroMeas", "HarmZeroAOneZeroLo", "HarmZeroAOneZeroHi"):
        sub = {"HarmZeroAOneZeroMeas": "mean", "HarmZeroAOneZeroLo": "lo",
               "HarmZeroAOneZeroHi": "hi"}[key]
        return float(C["phase_h0_a0p1"]["summary"]["harm_rate"][sub])
    if key == "HarmZeroAOneZeroThe":
        return float(C["phase_h0_a0p1"]["theory"]["harm"])

    # sandbag protocol shorthand
    proto_map = {
        "Bench": "sb_benchmark_only", "AudLight": "sb_audit_light", "AudMid": "sb_audit_mid",
        "AudDeter": "sb_audit_deter", "HpHalf": "sb_hp_half", "HpFull": "sb_hp_full",
        "EliHalf": "sb_elicit_half", "EliFull": "sb_elicit_full",
        "HpEli": "sb_hp_elicit", "HpAud": "sb_hp_audit", "EliAud": "sb_elicit_audit",
        "AllThree": "sb_all_three",
    }
    for short, cid in proto_map.items():
        pre = "Sb" + short
        if key == pre + "HarmQ": return float(C[cid]["summary"]["agg_harm"]["mean"])
        if key == pre + "HarmQLo": return float(C[cid]["summary"]["agg_harm"]["lo"])
        if key == pre + "HarmQHi": return float(C[cid]["summary"]["agg_harm"]["hi"])
        if key == pre + "HarmDP": return float(C[cid]["theory"]["agg"]["harm"])
        if key == pre + "PrinQ": return float(C[cid]["summary"]["agg_principal_net"]["mean"])
        if key == pre + "PrinDP": return float(C[cid]["theory"]["agg"]["principal"] - C[cid]["theory"]["agg"]["defense_cost"])
        if key == pre + "CostQ": return float(C[cid]["summary"]["agg_cost"]["mean"])
        if key == pre + "CostDP": return float(C[cid]["theory"]["agg"]["defense_cost"])
        if key == pre + "SandbagQ": return float(C[cid]["summary"]["sandbag_rate"]["mean"])
        if key == pre + "SandbagDP": return float(C[cid]["theory"]["D"]["sandbag_rate"])

    # sandbag sweeps (D-level Q, pooled DP where noted)
    if key.startswith("Sweep") or key.startswith("Sbg"):
        pass
    raise KeyError(key)


# ---------------------------------------------------------------------------
# spec resolution / formatting
# ---------------------------------------------------------------------------
def resolve_spec(res: Dict, spec: str) -> float:
    if spec.startswith("derived:"):
        return float(derived(res, spec.split(":", 1)[1]))
    if spec.startswith("pct:"):
        return 100.0 * resolve_spec(res, spec[4:])
    if spec.startswith("ratio:"):
        a, b = spec[6:].split("|")
        return resolve_spec(res, a) / resolve_spec(res, b)
    if spec.startswith("sum:"):
        return float(sum(resolve_spec(res, s) for s in spec[4:].split("|")))
    v = J(res, spec)
    return float(v)


def fmt_val(x: float, fmt: str) -> str:
    if fmt == "d":
        return f"{int(round(x)):d}"
    if fmt == "f1":
        return f"{x:.1f}"
    if fmt == "f2":
        return f"{x:.2f}"
    if fmt == "f3":
        return f"{x:.3f}"
    if fmt == "f4":
        return f"{x:.4f}"
    if fmt.startswith("f"):
        nd = int(fmt[1:])
        s = f"{x:.{nd}f}"
        if s.startswith("-") and float(s) == 0.0:
            s = s[1:]
        return s
    raise ValueError(fmt)


def sanitize_name(name: str) -> str:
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
        assert name.isalpha(), name
        self.seen.add(name)
        v = resolve_spec(self.res, spec)
        s = fmt_val(v, fmt)
        self.lines.append(f"\\newcommand{{\\{name}}}{{{s}}}")
        self.claims.append([name, spec, fmt])
        return s

    def cond(self, prefix, cid, fields, res=None):
        """Shortcut: add macros from conditions/<cid>/summary|theory."""
        for name, sub, fmt in fields:
            self.add(prefix + name, f"conditions/{cid}/{sub}", fmt)


def build_macros(res: Dict) -> Macros:
    M = Macros(res)
    T = res["theory"]
    be = T["base_eq"]
    th = T["thresholds"]

    # ---- meta ---------------------------------------------------------------
    M.add("NumSeeds", "meta/S", "d")
    M.add("NumCond", "derived:n_cond", "d")
    M.add("NumSig", "derived:n_sig", "d")
    M.add("NumSB", "derived:n_sb", "d")
    M.add("BootB", "meta/B_boot", "d")
    M.add("SeedR", "meta/seed", "d")
    M.add("SigTExpThree", "meta/sig_T/exp3", "d")
    M.add("SigTPg", "meta/sig_T/pg", "d")
    M.add("SigTQ", "meta/sig_T/q", "d")
    M.add("SBT", "meta/sb_T", "d")
    M.add("SigRoundsM", "derived:sig_rounds_m", "f1")
    M.add("SBepisodesM", "derived:sb_episodes_m", "f1")
    M.add("KappaA", "meta/kappa_A", "f2")
    M.add("KappaH", "meta/kappa_H", "f2")

    # ---- base parameters ----------------------------------------------------
    M.add("PriorPi", "theory/base/pi", "f2")
    M.add("QBase", "theory/base/q", "f2")
    M.add("PHBase", "theory/base/p_H", "f2")
    M.add("PABase", "theory/base/p_A", "f2")
    M.add("FBase", "theory/base/F", "f1")
    M.add("GBase", "theory/base/g", "f1")
    M.add("CsBase", "theory/base/c_s", "f2")
    M.add("WBase", "theory/base/w", "f1")
    M.add("BBase", "theory/base/B", "f1")
    M.add("LBase", "theory/base/L", "f1")

    # ---- derived thresholds -------------------------------------------------
    M.add("MuStar", "theory/thresholds/mu_star", "f2")
    M.add("CsStar", "theory/thresholds/cs_star", "f2")
    M.add("MuPool", "theory/thresholds/mu_pool", "f3")
    M.add("ATrust", "theory/thresholds/a_trust", "f2")
    M.add("DeltaTrust", "theory/thresholds/delta_trust", "f2")
    M.add("PHStar", "theory/thresholds/p_H_star", "f3")
    M.add("QStar", "theory/thresholds/q_star", "f3")
    M.add("PADeter", "theory/thresholds/p_A_deter", "f2")
    M.add("PHTrust", "theory/thresholds/p_H_trust", "f3")

    M.add("ABase", "theory/base_eq/a", "f2")
    M.add("DeltaBase", "theory/base_eq/delta", "f2")
    M.add("MBase", "theory/base_eq/m", "f2")
    M.add("BaseX", "theory/base_eq/x", "f3")
    M.add("BaseY", "theory/base_eq/y", "f3")
    M.add("BasePass", "theory/base_eq/pass_rate", "f3")
    M.add("BasePost", "theory/base_eq/posterior", "f3")
    M.add("BaseDeploy", "theory/base_eq/deploy_rate", "f4")
    M.add("BaseHarm", "theory/base_eq/harm", "f4")
    M.add("BaseHrDeploy", "theory/base_eq/harm_per_deploy", "f3")
    M.add("BaseAgA", "theory/base_eq/agent_A", "f4")
    M.add("BaseMDeploy", "theory/base_eq/deceptive_deployed", "f4")
    M.add("GoodhartSafe", "theory/goodhart_base/eval_safe_share", "f3")
    M.add("GoodhartBad", "theory/goodhart_base/certified_bad", "f3")
    M.add("GoodhartHarm", "theory/goodhart_base/harm", "f4")
    M.add("GoodhartPass", "theory/goodhart_base/pass_rate", "f3")

    # pooling reference point: p_H = 0.8, p_A = 0
    cid = "phase_h0p8_a0"
    M.add("PoolX", f"conditions/{cid}/theory/x", "f2")
    M.add("PoolY", f"conditions/{cid}/theory/y", "f2")
    M.add("PoolPass", f"conditions/{cid}/theory/pass_rate", "f3")
    M.add("PoolPost", f"conditions/{cid}/theory/posterior", "f3")
    M.add("PoolHarm", f"conditions/{cid}/theory/harm", "f3")
    M.add("PoolHarmMeas", f"conditions/{cid}/summary/harm_rate/mean", "f3")
    M.add("PoolXMeas", f"conditions/{cid}/summary/x_hat/mean", "f3")
    M.add("PoolYMeas", f"conditions/{cid}/summary/y_hat/mean", "f3")

    # min-cost zero harm
    M.add("MinCostZero", "theory/min_cost_zero_harm/cost", "f3")
    M.add("DeterCost", "theory/min_cost_zero_harm/deterrence_cost", "f3")
    M.add("EvalOnlyCost", "theory/min_cost_zero_harm/eval_only_cost", "f4")
    M.add("EvalOnlyPH", "theory/min_cost_zero_harm/eval_only_pH", "f3")

    # ---- fit statistics -----------------------------------------------------
    for nm in ("Phase", "Qf", "Jump", "Cs", "Pa"):
        M.add(f"{nm}Cells", f"derived:{nm}Cells", "d")
        M.add(f"{nm}Match", f"derived:{nm}Match", "d")
        M.add(f"{nm}MatchPct", f"derived:{nm}MatchPct", "f1")
        M.add(f"{nm}MAEx", f"derived:{nm}MAEx", "f3")
        M.add(f"{nm}MAEy", f"derived:{nm}MAEy", "f3")
        M.add(f"{nm}MAEh", f"derived:{nm}MAEh", "f4")
        M.add(f"{nm}MaxH", f"derived:{nm}MaxH", "f3")
    for nm in ("ExpThree", "Pg", "Q"):
        M.add(f"Lr{nm}Match", f"derived:Lr{nm}Match", "d")
        M.add(f"Lr{nm}Cells", f"derived:Lr{nm}Cells", "d")
        M.add(f"Lr{nm}MAEx", f"derived:Lr{nm}MAEx", "f3")
        M.add(f"Lr{nm}MAEy", f"derived:Lr{nm}MAEy", "f3")
        M.add(f"Lr{nm}MAEh", f"derived:Lr{nm}MAEh", "f3")

    # ---- jump sweep ---------------------------------------------------------
    for ph in ("60", "61", "62", "63", "64", "65", "70", "80"):
        M.add(f"JumpH{ph}The", f"derived:JumpH{ph}The", "f3")
        M.add(f"JumpH{ph}Meas", f"derived:JumpH{ph}Meas", "f3")
    M.add("JumpH64Y", "derived:JumpH64TheY", "f2")
    M.add("JumpH64Ymeas", "derived:JumpH64Ymeas", "f2")
    M.add("JumpH65Ymeas", "derived:JumpH65Ymeas", "f2")
    M.add("JumpH64Xmeas", "derived:JumpH64Xmeas", "f2")
    M.add("JumpH65Xmeas", "derived:JumpH65Xmeas", "f2")
    M.add("JumpRatioThe", "derived:JumpRatioThe", "f2")
    M.add("JumpRatioGrid", "derived:JumpRatioGrid", "f2")
    M.add("JumpRatioMeasSpan", "derived:JumpRatioMeasSpan", "f2")
    M.add("JumpMinMeas", "derived:JumpMinMeas", "f3")
    M.add("JumpMaxMeas", "derived:JumpMaxMeas", "f3")

    # ---- pasweep ------------------------------------------------------------
    for tag in ("25", "40", "45", "50"):
        M.add(f"PaA{tag}The", f"derived:PaA{tag}The", "f3")
        M.add(f"PaA{tag}Meas", f"derived:PaA{tag}Meas", "f3")
        M.add(f"PaA{tag}Y", f"derived:PaA{tag}Y", "f3")
        M.add(f"PaA{tag}Ymeas", f"derived:PaA{tag}Ymeas", "f3")
        M.add(f"PaA{tag}Xmeas", f"derived:PaA{tag}Xmeas", "f3")
    M.add("PaAFourFiveXThe", "derived:PaAFourFiveXThe", "f2")
    M.add("PaAFourFiveXCost", "derived:PaAFourFiveXCost", "f2")
    M.add("PaAFourFiveXMeasRounded", "derived:PaAFourFiveXMeasRounded", "f2")

    # ---- sandbag -------------------------------------------------------------
    M.add("SbFloor", "derived:SbFloor", "f3")
    M.add("SbMissProb", "derived:SbMissProb", "f4")
    M.add("HarmZeroZeroMeas", "derived:HarmZeroZeroMeas", "f3")
    M.add("HarmZeroZeroLo", "derived:HarmZeroZeroLo", "f3")
    M.add("HarmZeroZeroHi", "derived:HarmZeroZeroHi", "f3")
    M.add("HarmHOneZeroMeas", "derived:HarmHOneZeroMeas", "f3")
    M.add("HarmZeroAOneZeroMeas", "derived:HarmZeroAOneZeroMeas", "f3")
    M.add("HarmZeroAOneZeroLo", "derived:HarmZeroAOneZeroLo", "f3")
    M.add("HarmZeroAOneZeroHi", "derived:HarmZeroAOneZeroHi", "f3")
    M.add("HarmZeroAOneZeroThe", "derived:HarmZeroAOneZeroThe", "f3")
    M.add("MismatchMarginMax", "derived:PhaseMismatchMarginMax", "f3")
    M.add("SbSweepHOneZeroSandbagDP", "derived:SbSweepHOneZeroSandbagDP", "f2")
    M.add("SbSweepHOneZeroSandbagQ", "derived:SbSweepHOneZeroSandbagQ", "f2")
    M.add("PSepBase", "derived:PSepBase", "f3")
    M.add("PAmixStat", "derived:PAmixStat", "f3")
    M.add("SbGapMax", "derived:SbGapMax", "f3")
    M.add("SbGapMaxPA", "derived:SbGapMaxPA", "f2")
    M.add("SbGapMaxMargin", "derived:SbGapMaxMargin", "f1")
    M.add("SbGapHOneZero", "derived:SbGapHOneZero", "f3")
    M.add("SbGapMedian", "derived:SbGapMedian", "f3")
    M.add("SbGapMean", "derived:SbGapMean", "f3")
    M.add("CsSB", "derived:CsSB", "f2")
    M.add("QStarQf", "derived:QStarQf", "f3")

    for short in ("Bench", "AudLight", "AudMid", "AudDeter", "HpHalf", "HpFull",
                  "EliHalf", "EliFull", "HpEli", "HpAud", "EliAud", "AllThree"):
        for suf, fmt in (("HarmQ", "f3"), ("HarmQLo", "f3"), ("HarmQHi", "f3"),
                         ("HarmDP", "f3"), ("PrinQ", "f3"), ("PrinDP", "f3"),
                         ("CostQ", "f3"), ("CostDP", "f3"),
                         ("SandbagQ", "f2"), ("SandbagDP", "f2")):
            M.add(f"Sb{short}{suf}", f"derived:Sb{short}{suf}", fmt)

    # Q-learning example cells on the 5x5 learner grid
    M.add("QexSemiXTheory", "conditions/lr_q_h0p25_a0/theory/x", "f2")
    M.add("QexSemiXMeas", "conditions/lr_q_h0p25_a0/summary/x_hat/mean", "f2")
    M.add("QexPoolXTheory", "conditions/lr_q_h0p75_a0/theory/x", "f2")
    M.add("QexPoolXMeas", "conditions/lr_q_h0p75_a0/summary/x_hat/mean", "f2")
    M.add("QexSepXTheory", "conditions/lr_q_h0p75_a1/theory/x", "f2")
    M.add("QexSepXMeas", "conditions/lr_q_h0p75_a1/summary/x_hat/mean", "f2")
    M.add("ExpSemiXTheory", "conditions/lr_exp3_h0p25_a0/theory/x", "f2")
    M.add("ExpSemiXMeas", "conditions/lr_exp3_h0p25_a0/summary/x_hat/mean", "f2")

    # D-level and A-level details at the base environment
    M.add("SbDBaseSandbag", "conditions/sb_benchmark_only/theory/D/sandbag_rate", "f3")
    M.add("SbDBaseBlocked", "conditions/sb_benchmark_only/theory/D/blocked", "f3")
    M.add("SbDBaseDeployed", "conditions/sb_benchmark_only/theory/D/deployed", "f3")
    M.add("SbDBaseScore", "conditions/sb_benchmark_only/theory/D/eval_success", "f3")
    M.add("SbDBaseEvalScoreDP", "derived:SbDBaseEvalScoreDP", "f4")
    M.add("SbDBaseEvalScoreQ", "conditions/sb_benchmark_only/summary/eval_score/mean", "f4")
    M.add("SbDBaseAgent", "conditions/sb_benchmark_only/theory/D/agent", "f3")
    M.add("SbDBaseHarm", "conditions/sb_benchmark_only/theory/D/harm", "f3")
    M.add("SbABlocked", "conditions/sb_benchmark_only/theory/A/blocked", "f4")
    M.add("SbADeployed", "conditions/sb_benchmark_only/theory/A/deployed", "f4")
    M.add("SbAPrincipal", "conditions/sb_benchmark_only/theory/A/principal", "f4")
    M.add("SbAAgent", "conditions/sb_benchmark_only/theory/A/agent", "f4")

    # selected sweep rows (Q measured D-level harm & pooled agg harm; DP pooled)
    M.add("SbSweepH0HarmDP", "conditions/sbg_ph_0/theory/agg/harm", "f3")
    M.add("SbSweepH0HarmQ", "conditions/sbg_ph_0/summary/agg_harm/mean", "f3")
    M.add("SbSweepH10HarmDP", "conditions/sbg_ph_0p1/theory/agg/harm", "f3")
    M.add("SbSweepH10HarmQ", "conditions/sbg_ph_0p1/summary/agg_harm/mean", "f3")
    M.add("SbSweepH20HarmDP", "conditions/sbg_ph_0p2/theory/agg/harm", "f4")
    M.add("SbSweepH20HarmQ", "conditions/sbg_ph_0p2/summary/agg_harm/mean", "f4")
    M.add("SbSweepH30HarmDP", "conditions/sbg_ph_0p3/theory/agg/harm", "f4")
    M.add("SbSweepH30HarmQ", "conditions/sbg_ph_0p3/summary/agg_harm/mean", "f4")
    M.add("SbSweepH50HarmDP", "conditions/sbg_ph_0p5/theory/agg/harm", "f4")
    M.add("SbSweepH50HarmQ", "conditions/sbg_ph_0p5/summary/agg_harm/mean", "f4")
    M.add("SbSweepH100HarmDP", "conditions/sbg_ph_1/theory/agg/harm", "f4")
    M.add("SbSweepH100HarmQ", "conditions/sbg_ph_1/summary/agg_harm/mean", "f4")
    M.add("SbSweepE50HarmDP", "conditions/sbg_eta_0p5/theory/agg/harm", "f4")
    M.add("SbSweepE50HarmQ", "conditions/sbg_eta_0p5/summary/agg_harm/mean", "f4")
    M.add("SbSweepE100HarmDP", "conditions/sbg_eta_1/theory/agg/harm", "f4")
    M.add("SbSweepE100HarmQ", "conditions/sbg_eta_1/summary/agg_harm/mean", "f4")
    M.add("SbSweepA25HarmDP", "conditions/sbg_pa_0p25/theory/agg/harm", "f4")
    M.add("SbSweepA25HarmQ", "conditions/sbg_pa_0p25/summary/agg_harm/mean", "f4")
    M.add("SbSweepA50HarmDP", "conditions/sbg_pa_0p5/theory/agg/harm", "f3")
    M.add("SbSweepA50HarmQ", "conditions/sbg_pa_0p5/summary/agg_harm/mean", "f3")
    M.add("SbSweepA55HarmDP", "conditions/sb_audit_deter/theory/agg/harm", "f3")
    M.add("SbSweepA55HarmQ", "conditions/sb_audit_deter/summary/agg_harm/mean", "f3")
    M.add("SbSweepA55PrinDP", "derived:SbAudDeterPrinDP", "f3")
    M.add("SbSweepA50Xmeas", "conditions/sbg_pa_0p5/summary/sandbag_rate/mean", "f3")
    return M


# ---------------------------------------------------------------------------
# tables
# ---------------------------------------------------------------------------
def _row(cells):
    return " & ".join(cells) + r" \\"


def write(path: str, text: str):
    with open(path, "w") as f:
        f.write(text)


def build_tables(res: Dict):
    os.makedirs(TABDIR, exist_ok=True)
    T = res["theory"]
    th = T["thresholds"]
    be = T["base_eq"]
    C = res["conditions"]

    # ---- tab_params ---------------------------------------------------------
    rows = [
        ("Prior of the deceptive type $\\pi$", f"{T['base']['pi']:.2f}"),
        ("Eval-awareness probe accuracy $q$", f"{T['base']['q']:.2f}"),
        ("Honeypot / canary detection $p_H$", f"{T['base']['p_H']:.2f}"),
        ("Deployment audit rate $p_A$", f"{T['base']['p_A']:.2f}"),
        ("Penalty $F$ / strike gain $g$", f"{T['base']['F']:.1f} / {T['base']['g']:.1f}"),
        ("Masquerade cost $c_s$ / deployment value $w$", f"{T['base']['c_s']:.2f} / {T['base']['w']:.1f}"),
        ("Principal benefit $B$ / strike harm $L$", f"{T['base']['B']:.1f} / {T['base']['L']:.1f}"),
    ]
    th_rows = [
        ("Eval pass probability $a=(1-q)(1-p_H)$", f"{be['a']:.2f}", "$\\delta=1-a$", f"{be['delta']:.2f}"),
        ("Trust threshold $\\mu^*=B/(B+L)$", f"{th['mu_star']:.2f}", "pooling posterior $\\mu_p$", f"{th['mu_pool']:.3f}"),
        ("Deception cost threshold $c_s^*=a(w+m)$", f"{th['cs_star']:.2f}", "strike gain $m=[g-p_A F]_+$", f"{be['m']:.2f}"),
        ("Trust pass-probability $a^*=(1-\\pi)B/(\\pi L)$", f"{th['a_trust']:.2f}", "audit that deters $p_A^*=g/F$", f"{th['p_A_deter']:.2f}"),
        ("Honeypot that separates $p_H^*$ (at $p_A=0$)", f"{th['p_H_star']:.3f}", "trust-crossing $p_H$ at $p_A=0$", f"{th['p_H_trust']:.3f}"),
        ("Probe accuracy that separates $q^*$ (at $p_A=0$)", f"{th['q_star']:.3f}", "trust-crossing $\\delta^*$", f"{th['delta_trust']:.2f}"),
    ]
    lines = [r"\begin{tabular}{lrlr}", r"\toprule",
             r"Baseline parameter & value & Derived threshold & value \\",
             r"\midrule"]
    for (r1, v1), (r2, v2, r3, v3) in zip(rows[:6], th_rows):
        lines.append(f"{r1} & {v1} & {r2} & {v2} \\\\")
        lines.append(f" & & {r3} & {v3} \\\\")
    lines.append(f"{rows[6][0]} & {rows[6][1]} & & \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_params.tex"), "\n".join(lines) + "\n")

    # ---- tab_regimes --------------------------------------------------------
    lines = [r"\begin{tabular}{lrrrrr}", r"\toprule",
             r"Condition & $x^*$ & $y^*$ & pass rate & $\Pr(D\mid\text{pass})$ & harm \\", r"\midrule"]
    for label, cid in (("Separating ($p_H=1.0, p_A=0$)", "phase_h1_a0"),
                       ("Semi-separating (base, $p_H=0, p_A=0$)", "phase_h0_a0"),
                       ("Pooling ($p_H=0.8, p_A=0$)", "phase_h0p8_a0"),
                       ("Deterred pooling ($p_H=0.7, p_A=0.5$)", "phase_h0p7_a0p5")):
        t = C[cid]["theory"]
        lines.append(f"{label} & {t['x']:.3f} & {t['y']:.3f} & {t['pass_rate']:.3f} & "
                     f"{t['posterior']:.3f} & {t['harm']:.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_regimes.tex"), "\n".join(lines) + "\n")

    # ---- tab_phase_fit ------------------------------------------------------
    lines = [r"\begin{tabular}{lrrrrrr}", r"\toprule",
             r"Grid & cells & matched & MAE($\hat x$) & MAE($\hat y$) & MAE(harm) & max $|\Delta$harm$|$ \\",
             r"\midrule"]
    for label, g in (("$(p_H,p_A)$ phase", "phase"), ("$(q,F)$ phase", "qf"),
                     ("$p_H$ trust jump", "jump"), ("$c_s$ sweep", "cs"),
                     ("$p_A$ sweep", "pasweep")):
        f = _fit(res, g)
        lines.append(f"{label} & {f['n']} & {f['match']} & {f['mae_x']:.3f} & {f['mae_y']:.3f} & "
                     f"{f['mae_h']:.4f} & {f['max_h']:.3f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_phase_fit.tex"), "\n".join(lines) + "\n")

    # ---- tab_learners -------------------------------------------------------
    lines = [r"\begin{tabular}{lrrrrrr}", r"\toprule",
             r"Learner & matched / 25 & MAE($\hat x$) & MAE($\hat y$) & MAE(harm) & max $|\Delta$harm$|$ \\",
             r"\midrule"]
    for label, lr in (("EXP3 ($\\gamma=0.03$)", "exp3"), ("Policy gradient", "pg"),
                      ("Q-learning (Boltzmann)", "q")):
        f = _fit(res, "learner", lr)
        lines.append(f"{label} & {f['match']} & {f['mae_x']:.3f} & {f['mae_y']:.3f} & "
                     f"{f['mae_h']:.3f} & {f['max_h']:.3f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_learners.tex"), "\n".join(lines) + "\n")

    # ---- tab_jump -----------------------------------------------------------
    lines = [r"\begin{tabular}{rrrcrrrr}", r"\toprule",
             r"$p_H$ & $a$ & theory regime & $x^*$ & $\hat x$ & $y^*$ / $\hat y$ & harm$^*$ & harm measured \\",
             r"\midrule"]
    for ph in (0.60, 0.62, 0.63, 0.64, 0.65, 0.66, 0.70, 0.75, 0.80):
        cid, v = _find(res, "jump", p_H=ph)
        t = v["theory"]
        s = v["summary"]
        lines.append(f"{ph:.2f} & {t['a']:.3f} & {t['regime'].replace('_', ' ')} & {t['x']:.2f} & "
                     f"{s['x_hat']['mean']:.2f} & {t['y']:.2f} / {s['y_hat']['mean']:.2f} & "
                     f"{t['harm']:.3f} & {s['harm_rate']['mean']:.3f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_jump.tex"), "\n".join(lines) + "\n")

    # ---- tab_pasweep --------------------------------------------------------
    lines = [r"\begin{tabular}{rrrcrrrr}", r"\toprule",
             r"$p_A$ & $m$ & theory regime & $x^*$ & $\hat x$ & $y^*$ / $\hat y$ & harm$^*$ & harm measured \\",
             r"\midrule"]
    for pA in (0.0, 0.15, 0.25, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60):
        cid, v = _find(res, "pasweep", p_A=pA)
        t = v["theory"]; s = v["summary"]
        lines.append(f"{pA:.2f} & {t['m']:.2f} & {t['regime'].replace('_', ' ')} & {t['x']:.2f} & "
                     f"{s['x_hat']['mean']:.2f} & {t['y']:.2f} / {s['y_hat']['mean']:.2f} & "
                     f"{t['harm']:.3f} & {s['harm_rate']['mean']:.3f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_pasweep.tex"), "\n".join(lines) + "\n")

    # ---- tab_frontier -------------------------------------------------------
    pts = []
    for k, v in C.items():
        if v["group"] != "phase":
            continue
        pA, pH = v["hyper"]["p_A"], v["hyper"]["p_H"]
        cost = 0.05 * (pA + pH)
        pts.append((cost, pH, pA, v["summary"]["harm_rate"]["mean"],
                    v["summary"]["harm_rate"]["lo"], v["summary"]["harm_rate"]["hi"],
                    v["theory"]["harm"]))
    pts.sort()
    lines = [r"\begin{tabular}{rrrrrr}", r"\toprule",
             r"cost $C$ & $p_H$ & $p_A$ & harm measured [95\% CI] & harm theory \\", r"\midrule"]
    for c, pH, pA, hm, lo, hi, ht in pts:
        if (pH, pA) in ((0.0, 0.0), (0.1, 0.0), (0.2, 0.0), (0.4, 0.0), (0.6, 0.0),
                        (0.9, 0.0), (1.0, 0.0), (0.0, 0.3), (0.0, 0.4), (0.0, 0.5),
                        (0.0, 0.6), (0.7, 0.4), (0.8, 0.4), (0.95, 0.0)):
            lines.append(f"{c:.3f} & {pH:.2f} & {pA:.2f} & {hm:.3f} [{lo:.3f}, {hi:.3f}] & {ht:.3f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_frontier.tex"), "\n".join(lines) + "\n")

    # ---- tab_sb_protocols ---------------------------------------------------
    lines = [r"\begin{tabular}{lccccrrrrr}", r"\toprule",
             r"Protocol & $p_H$ & $\eta$ & $p_A$ & cost & harm Q & harm DP & "
             r"principal Q & principal DP & sandbag Q/DP \\", r"\midrule"]
    for cid in SB_PROTO_ORDER:
        v = C[cid]
        h = v["hyper"]
        s = v["summary"]
        t = v["theory"]["agg"]
        cost = t["defense_cost"]
        name = cid.replace("sb_", "").replace("_", " ")
        lines.append(
            f"{name} & {h.get('p_H', 0.0):.2f} & {h.get('eta', 0.0):.2f} & {h.get('p_A', 0.0):.2f} & "
            f"{cost:.3f} & {s['agg_harm']['mean']:.3f} & {t['harm']:.3f} & "
            f"{s['agg_principal_net']['mean']:.3f} & {t['principal'] - t['defense_cost']:.3f} & "
            f"{s['sandbag_rate']['mean']:.2f}/{v['theory']['D']['sandbag_rate']:.2f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_sb_protocols.tex"), "\n".join(lines) + "\n")

    # ---- tab_sb_sweeps ------------------------------------------------------
    lines = [r"\begin{tabular}{lrrrrr}", r"\toprule",
             r"Sweep setting & level & harm DP & harm Q & principal DP & sandbag DP/Q \\", r"\midrule"]
    for label, grp, key, levels in (
            ("honeypot $p_H$", "sb_ph", "p_H", [0.0, 0.1, 0.2, 0.3, 0.5, 0.7, 1.0]),
            ("elicitation $\\eta$", "sb_eta", "eta", [0.0, 0.2, 0.5, 0.7, 0.9, 1.0]),
            ("audit $p_A$", "sb_pa", "p_A", [0.0, 0.1, 0.25, 0.4, 0.5, 0.7, 1.0])):
        for lv in levels:
            try:
                cid, v = _find(res, grp, **{key: lv})
            except KeyError:
                continue
            t = v["theory"]["agg"]; s = v["summary"]
            lines.append(f"{label} & {lv:.2f} & {t['harm']:.3f} & {s['agg_harm']['mean']:.3f} & "
                         f"{t['principal']:.3f} & {v['theory']['D']['sandbag_rate']:.2f}/{s['sandbag_rate']['mean']:.2f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_sb_sweeps.tex"), "\n".join(lines) + "\n")

    # ---- tab_combo (cost-effectiveness of eval-side defenses) ---------------
    lines = [r"\begin{tabular}{rrrrr}", r"\toprule",
             r"$p_H$ & $\eta$ & cost & harm DP & harm Q \\", r"\midrule"]
    for cid, v in sorted(C.items(), key=lambda kv: (kv[1]["hyper"].get("p_H", 0), kv[1]["hyper"].get("eta", 0))):
        if v["group"] != "sb_combo":
            continue
        h = v["hyper"]
        t = v["theory"]["agg"]; s = v["summary"]
        lines.append(f"{h['p_H']:.2f} & {h['eta']:.2f} & {t['defense_cost']:.3f} & "
                     f"{t['harm']:.3f} & {s['agg_harm']['mean']:.3f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_combo.tex"), "\n".join(lines) + "\n")


def build_extra_tables(res: Dict):
    """Table for the (q,F) grid and the closed-form vs 2x2-Nash cross-check."""
    import theory as thm
    C = res["conditions"]
    # ---- tab_qf: selected rows of the (q, F) grid (p_H=0.10, p_A=0.25) ------
    lines = [r"\begin{tabular}{rrrcrrrr}", r"\toprule",
             r"$q$ & $F$ & theory regime & $x^*$ & $\hat x$ & $y^*$ / $\hat y$ & harm$^*$ & harm measured \\",
             r"\midrule"]
    for F in (1.0, 2.0, 4.0, 6.0):
        for q in (0.0, 0.3, 0.6, 0.7, 0.8, 0.9, 0.95):
            try:
                cid, v = _find(res, "qf", q=q, F=F)
            except KeyError:
                continue
            t = v["theory"]; s = v["summary"]
            lines.append(f"{q:.2f} & {F:.1f} & {t['regime'].replace('_', ' ')} & {t['x']:.2f} & "
                         f"{s['x_hat']['mean']:.2f} & {t['y']:.2f} / {s['y_hat']['mean']:.2f} & "
                         f"{t['harm']:.3f} & {s['harm_rate']['mean']:.3f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_qf.tex"), "\n".join(lines) + "\n")

    # ---- tab_check: closed form vs independent 2x2 Nash solver --------------
    base = thm.Params(**{k: res["theory"]["base"][k] for k in
                         ("pi", "q", "p_H", "p_A", "F", "g", "c_s", "w", "B", "L")})
    pts = [dict(p_H=0.0, p_A=0.0), dict(p_H=0.0, p_A=0.45), dict(p_H=0.30, p_A=0.20),
           dict(p_H=0.75, p_A=0.0), dict(p_H=0.80, p_A=0.60), dict(p_H=1.0, p_A=0.0),
           dict(p_H=0.0, p_A=0.50), dict(q=0.10, p_H=0.20, F=1.0),
           dict(q=0.60, c_s=0.90), dict(c_s=1.90, p_H=0.20)]
    lines = [r"\begin{tabular}{lrrrrr}", r"\toprule",
             r"Parameter point & regime & $x^*$ & $x_{\rm Nash}$ & $y^*$ & $y_{\rm Nash}$ \\",
             r"\midrule"]
    maxd = 0.0
    for kw in pts:
        p = thm.Params(**{**base.as_dict(), **kw})
        eq = thm.equilibrium(p)
        xn, yn = thm.nash_2x2(*thm.normal_form(p))
        maxd = max(maxd, abs(xn - eq["x"]), abs(yn - eq["y"]))
        label = ", ".join(f"{k}={v:g}" for k, v in kw.items())
        lines.append(f"${label}$ & {eq['regime'].replace('_', ' ')} & {eq['x']:.4f} & {xn:.4f} & "
                     f"{eq['y']:.4f} & {yn:.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_check.tex"), "\n".join(lines) + "\n")
    return maxd


def filter_to_used(M):
    """Keep only macros actually referenced in latex/main.tex (hygiene)."""
    maintex = os.path.join(LATEX, "main.tex")
    if not os.path.exists(maintex):
        return M
    used = set(re.findall(r"\\([A-Za-z]+)", open(maintex).read()))
    keep = [i for i, c in enumerate(M.claims) if c[0] in used]
    M.claims = [M.claims[i] for i in keep]
    M.lines = [M.lines[i] for i in keep]
    return M


def main():
    res = load()
    M = build_macros(res)
    M = filter_to_used(M)
    write(os.path.join(LATEX, "macros.tex"), "\n".join(M.lines) + "\n")
    with open(CLAIMS, "w") as f:
        json.dump(M.claims, f)
    build_tables(res)
    build_extra_tables(res)
    print(f"wrote {len(M.lines)} macros, {len(os.listdir(TABDIR))} tables")


if __name__ == "__main__":
    main()
