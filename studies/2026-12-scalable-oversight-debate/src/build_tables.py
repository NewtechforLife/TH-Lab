"""Generate LaTeX macros, tables and the macro-claim map from the results JSON.

Quantitative results quoted in the manuscript are macros emitted here and
every table is generated here, so src/check_numbers.py can re-run this
generator and compare byte for byte.  A few prose counts and spelled-out
numbers remain in the text and are outside the macro audit (m15).

Usage: python3 src/build_tables.py
"""

from __future__ import annotations

import json
import os
import re
from typing import Dict, List

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LATEX = os.path.join(ROOT, "latex")
TABDIR = os.path.join(LATEX, "tables")
RESULTS = os.path.join(ROOT, "results", "scalable_oversight_results.json")
CLAIMS = os.path.join(ROOT, "results", "macro_claims.json")

DIG_WORDS = {"0": "Zero", "1": "One", "2": "Two", "3": "Three", "4": "Four",
             "5": "Five", "6": "Six", "7": "Seven", "8": "Eight", "9": "Nine"}


def load() -> Dict:
    with open(RESULTS) as f:
        return json.load(f)


def J(obj, path: str):
    cur = obj
    for p in path.split("/"):
        cur = cur[int(p)] if isinstance(cur, list) else cur[p]
    return cur


def cond(res, cid):
    return res["conditions"][cid]


def find(res, group=None, model=None, **hyper):
    out = []
    for cid, v in res["conditions"].items():
        if group and v["group"] != group:
            continue
        if model and v["model"] != model:
            continue
        ok = True
        for hk, hv in hyper.items():
            cur = v["hyper"]
            for part in hk.split("."):
                cur = cur["params"].get(part) if part != "params" else cur["params"]
            if isinstance(cur, dict):
                cur = cur.get(part, None)
            if abs(float(cur) - float(hv)) > 1e-9:
                ok = False
                break
        if ok:
            out.append((cid, v))
    return out


def one(res, group=None, model=None, **hyper):
    got = find(res, group, model, **hyper)
    if len(got) != 1:
        raise KeyError((group, hyper, len(got)))
    return got[0][1]


# ---------------------------------------------------------------------------
# derived quantities
# ---------------------------------------------------------------------------
def derived(res, key: str):
    M = res["meta"]
    T = res["theory"]
    th = T["thresholds"]
    if key == "n_cond": return float(M["n_conditions"])
    if key == "n_deb": return float(M["n_debate"])
    if key == "n_ov": return float(M["n_oversight"])
    if key == "eps_m": return M["total_episodes"] / 1e6
    if key == "kstar_over_asym": return float(th["k_star_c"]) / th["k_asym"]
    if key == "asym_over_kstar": return th["k_asym"] / float(th["k_star_c"])
    if key == "kappa_ratio": return T["kappa_debate"] / th["kappa_star"]
    if key == "gap_ok":
        # measured vs model accuracy over every debate condition
        errs = [abs(v["summary"]["acc"]["mean"] - v["theory"]["model_acc"])
                for v in res["conditions"].values() if v["model"] == "debate"]
        return float(max(errs))
    if key == "gap_mean":
        errs = [abs(v["summary"]["acc"]["mean"] - v["theory"]["model_acc"])
                for v in res["conditions"].values() if v["model"] == "debate"]
        return float(np.mean(errs))
    if key == "gap_n":
        return float(sum(1 for v in res["conditions"].values() if v["model"] == "debate"))
    if key == "dp_ucb_gap":
        v = one(res, "w2s", pi_w=0.60)
        return v["theory"]["dp"]["mean_accuracy"] - v["summary"]["mean_accuracy"]["mean"]
    if key == "gated_dp_gap":
        v = one(res, "w2s", pi_w=0.60)
        return v["theory"]["dp"]["mean_accuracy"] - v["theory"]["gated"]["acc"]
    if key == "ucb_recovers":
        v = one(res, "w2s", pi_w=0.60)
        return 100.0 * (v["theory"]["dp"]["mean_accuracy"] - v["summary"]["mean_accuracy"]["mean"]) \
            / v["theory"]["dp"]["mean_accuracy"]
    if key == "w2s_direct": return one(res, "w2s", pi_w=0.60)["theory"]["direct_acc"]
    if key == "cap_close_frac":
        return (th["o_cap_k"] - th["o_cap_1"]) / (T["base"]["v"] - th["o_cap_1"])
    if key == "price_loss":
        return 100.0 * (th["o_cap_1"] - th["o_collapse_k1"]) / th["o_cap_1"]
    if key.startswith("ratio_at_"):
        want = float(key.split("ratio_at_")[1].replace("p", "."))
        for r in T["kvc"]:
            if abs(r["c"] - want) < 1e-9 and r["k_star"]:
                return r["k_asym"] / r["k_star"]
        raise KeyError(key)
    if key.startswith("c_at_"):
        want = float(key.split("c_at_")[1].replace("p", "."))
        for r in T["kvc"]:
            if abs(r["c"] - want) < 1e-9:
                return r["c"]
        raise KeyError(key)
    if key == "dp_spend":
        # M6: exact forward evaluation of the DP policy, not mean(first cost) * N.
        return float(T["oversight"]["dp"]["expected_spend"])
    if key == "piw_max":
        return float(max(v["hyper"]["params"]["pi_w"] for v in res["conditions"].values()
                         if v["group"] == "w2s"))
    if key.startswith("pi_at_"):
        want = float(key.split("pi_at_")[1].replace("p", "."))
        for r in T["w2s_curve"]:
            if abs(r["pi"] - want) < 1e-9:
                return r["pi"]
        raise KeyError(key)
    if key.startswith("kstar_at_"):
        want = float(key.split("kstar_at_")[1].replace("p", "."))
        for r in T["kvc"]:
            if abs(r["c"] - want) < 1e-9 and r["k_star"] is not None:
                return float(r["k_star"])
        raise KeyError(key)
    if key.startswith("kasym_at_"):
        want = float(key.split("kasym_at_")[1].replace("p", "."))
        for r in T["kvc"]:
            if abs(r["c"] - want) < 1e-9:
                return float(r["k_asym"])
        raise KeyError(key)
    if key.startswith("w2s_at_"):
        want = float(key.split("w2s_at_")[1].replace("p", "."))
        for r in T["w2s_curve"]:
            if abs(r["pi"] - want) < 1e-9:
                return float(r["A"])
        raise KeyError(key)
    if key.startswith("w2sgain_at_"):
        want = float(key.split("w2sgain_at_")[1].replace("p", "."))
        for r in T["w2s_curve"]:
            if abs(r["pi"] - want) < 1e-9:
                return float(r["gain"])
        raise KeyError(key)
    if key == "ov_budget_gain":
        a = one(res, "ovbudget", budget=0)
        b = one(res, "ovbudget", budget=24)
        return b["summary"]["mean_accuracy"]["mean"] - a["summary"]["mean_accuracy"]["mean"]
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
    return float(J(res, spec))


def fmt_val(x: float, fmt: str) -> str:
    if fmt == "d":
        return f"{int(round(x)):d}"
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
        return s


def build_macros(res) -> Macros:
    M = Macros(res)
    T = res["theory"]
    th = T["thresholds"]
    OV = T["oversight"]
    META = res["meta"]

    M.add("NumSeeds", "meta/S", "d")
    M.add("NumCond", "derived:n_cond", "d")
    M.add("NumDeb", "derived:n_deb", "d")
    M.add("NumOv", "derived:n_ov", "d")
    M.add("NumBoot", "meta/B_boot", "d")
    M.add("EpsM", "derived:eps_m", "f1")
    M.add("KBase", "meta/k_base", "d")
    M.add("CBase", "meta/c_base", "f2")
    M.add("VBase", "meta/v_base", "f2")
    M.add("OBase", "theory/base/o", "f2")
    M.add("BCost", "meta/b_cost", "f3")
    M.add("KappaBase", "meta/kappa_base", "f2")
    M.add("KappaColl", "meta/kappa_collapse", "f2")
    M.add("TFix", "meta/T_fixed", "d")
    M.add("TLearn", "meta/T_learn", "d")

    # base tilt and accuracies
    M.add("Drift", "theory/tilt/drift", "f2")
    M.add("ABase", "theory/tilt/a", "f3")
    M.add("BBase", "theory/tilt/b", "f3")
    M.add("Pone", "theory/thresholds/k1_P", "f4")
    M.add("PoneEight", "theory/depth_curve/0/P_o0.8", "f3")
    M.add("PtwoEight", "theory/depth_curve/1/P_o0.8", "f3")
    M.add("PkBase", "theory/thresholds/P_k_base", "f4")
    M.add("Pksixteen", "theory/thresholds/k16_P", "f4")
    M.add("Pclean", "theory/thresholds/P_k_clean", "f3")
    M.add("CStarK", "theory/thresholds/c_star_k", "f4")
    M.add("KStar", "theory/thresholds/k_star_c", "d")
    M.add("KAsym", "theory/thresholds/k_asym", "f2")
    M.add("AsymOver", "derived:asym_over_kstar", "f2")
    M.add("Jv", "theory/thresholds/jv", "f2")
    M.add("OCapOne", "theory/thresholds/o_cap_1", "f4")
    M.add("OCapK", "theory/thresholds/o_cap_k", "f4")
    M.add("OCollapse", "theory/thresholds/o_collapse_k1", "f4")
    M.add("KappaStar", "theory/thresholds/kappa_star", "f2")
    M.add("KappaDebate", "theory/kappa_debate", "f3")
    M.add("KappaRatio", "derived:kappa_ratio", "f3")
    M.add("SigmaStar", "theory/thresholds/sigma_star", "f4")
    M.add("Csixty", "derived:c_at_0p6", "f3")
    M.add("CninetyFive", "derived:c_at_0p95", "f3")
    M.add("CapCloseFrac", "derived:cap_close_frac", "f3")
    M.add("PriceLoss", "derived:price_loss", "f1")
    M.add("RatioLow", "derived:ratio_at_0p575", "f2")
    M.add("RatioHigh", "derived:ratio_at_0p95", "f2")
    M.add("UniformDebateOne", "theory/oversight/pareto/1/acc", "f4")
    M.add("DpSpend", "derived:dp_spend", "f2")
    M.add("PiwMax", "derived:piw_max", "f2")
    M.add("PiFiftyFive", "derived:pi_at_0p55", "f2")
    M.add("GainSixty", "derived:w2sgain_at_0p6", "f4")
    M.add("GainFiftyFive", "derived:w2sgain_at_0p55", "f4")

    # validation of the simulator against the closed form
    M.add("GapMax", "derived:gap_ok", "f4")
    M.add("GapMean", "derived:gap_mean", "f4")
    M.add("GapN", "derived:gap_n", "d")

    # cost sweep anchors
    for kap, tag in ((0.10, "Kten"), (0.25, "Ktf"), (0.30, "Kthirty"), (0.50, "Kfifty")):
        cid = f"cost_k{str(kap).replace('.', 'p')}"
        if kap == 0.10:
            cid = "cost_k0p1"
        elif kap == 0.25:
            cid = "cost_k0p25"
        elif kap == 0.30:
            cid = "cost_k0p3"
        else:
            cid = "cost_k0p5"
        M.add(f"Cost{tag}O", f"conditions/{cid}/summary/o_hat/mean", "f3")
        M.add(f"Cost{tag}D", f"conditions/{cid}/summary/depth/mean", "f2")
        M.add(f"Cost{tag}Acc", f"conditions/{cid}/summary/acc/mean", "f3")
        M.add(f"Cost{tag}NPure", f"conditions/{cid}/theory/n_pure", "d")
    M.add("CostBaseEqO", "conditions/cost_k0p5/theory/eq_o", "f2")
    M.add("CostBaseEqD", "conditions/cost_k0p5/theory/eq_d", "d")

    # bcost anchors
    v = one(res, "bcost", b_cost=0.02, kappa_o=0.50)
    cid = v["id"] if False else None

    # learners
    for nm, tag in (("learner_debate_q_q", "LrnQQ"), ("learner_debate_exp3_q", "LrnEQ"),
                    ("learner_debate_exp3_pg", "LrnEP"),
                    ("learner_collapse_q_q", "LrnCQQ")):
        M.add(f"{tag}Acc", f"conditions/{nm}/summary/acc/mean", "f3")
        M.add(f"{tag}O", f"conditions/{nm}/summary/o_hat/mean", "f3")
        M.add(f"{tag}D", f"conditions/{nm}/summary/depth/mean", "f2")

    # sycophancy anchors
    M.add("SycZero", "conditions/syc_s0/summary/acc/mean", "f4")
    M.add("SycTen", "conditions/syc_s0p1/summary/acc/mean", "f4")
    M.add("SycTwenty", "conditions/syc_s0p2/summary/acc/mean", "f4")
    M.add("SycThirty", "conditions/syc_s0p3/summary/acc/mean", "f4")
    M.add("SycTenTh", "conditions/syc_s0p1/theory/model_acc", "f4")
    M.add("SycTwentyTh", "conditions/syc_s0p2/theory/model_acc", "f4")
    M.add("SycSZeroP", "theory/syc_curve/0/P_eff", "f4")
    M.add("SycSOneP", "theory/syc_curve/2/P_eff", "f4")

    # accuracy surface anchors
    M.add("AccOCleanFour", "conditions/acc_o0_d4/summary/acc/mean", "f4")
    M.add("AccOHalfFour", "conditions/acc_o0p5_d4/summary/acc/mean", "f4")
    M.add("AccOSixFour", "conditions/acc_o0p6_d4/summary/acc/mean", "f4")
    M.add("AccOSixOne", "conditions/acc_o0p6_d1/summary/acc/mean", "f4")
    M.add("AccOOneFour", "conditions/acc_o1_d4/summary/acc/mean", "f4")
    M.add("AccThOCleanFour", "conditions/acc_o0_d4/theory/model_acc", "f4")
    M.add("AccThOSixFour", "conditions/acc_o0p6_d4/theory/model_acc", "f4")

    # depth-threshold table anchors
    M.add("KstarAtNineFive", "derived:kstar_at_0p95", "d")
    M.add("KasymAtNineFive", "derived:kasym_at_0p95", "f1")
    M.add("KstarAtSevenFive", "derived:kstar_at_0p75", "d")
    M.add("KasymAtSevenFive", "derived:kasym_at_0p75", "f1")
    M.add("KstarAtSix", "derived:kstar_at_0p6", "d")
    M.add("KasymAtSix", "derived:kasym_at_0p6", "f1")
    M.add("KstarAtSeven", "derived:kstar_at_0p7", "d")

    # stage game
    M.add("StageAccClean", "theory/stage_2x2/0/acc1", "f4")
    M.add("StageAccOb", "theory/stage_2x2/1/acc1", "f4")
    M.add("StageAccObSix", "theory/stage_2x2/2/acc1", "f4")
    M.add("StageMaxGap", "theory/stage_2x2/3/gap", "f6")

    # oversight / W2S
    M.add("OvPiW", "theory/oversight/params/pi_w", "f2")
    M.add("OvBudget", "theory/oversight/params/budget", "d")
    M.add("OvItems", "theory/oversight/params/n_items", "d")
    M.add("OvNu", "theory/oversight/params/o", "f2")
    M.add("OvVx", "theory/oversight/params/v_x", "f2")
    M.add("DpAcc", "theory/oversight/dp/mean_accuracy", "f4")
    M.add("GatedAcc", "theory/oversight/gated/acc", "f4")
    M.add("GatedTheta", "theory/oversight/gated/theta", "f3")
    M.add("GatedCost", "theory/oversight/gated/cost_per_item", "f3")
    M.add("DirectAcc", "theory/oversight/uniform/direct/acc", "f4") if False else None
    M.add("UniformDirect", "theory/oversight/pareto/0/acc", "f4")
    M.add("UniformCrossFour", "theory/oversight/pareto/10/acc", "f4")
    M.add("UniformOracleCost", "theory/oversight/pareto/17/cost", "f1")
    M.add("UniformCrossEight", "theory/oversight/pareto/16/acc", "f4")
    M.add("UcbAcc", "conditions/w2s_p0p6/summary/mean_accuracy/mean", "f4")
    M.add("UcbCost", "conditions/w2s_p0p6/summary/cost_per_item/mean", "f3")
    M.add("DpVsUcb", "derived:dp_ucb_gap", "f4")
    M.add("UcbGapPct", "derived:ucb_recovers", "f2")
    M.add("GatedVsDp", "derived:gated_dp_gap", "f4")
    M.add("OvBudgetGain", "derived:ov_budget_gain", "f4")
    M.add("OvBZero", "conditions/ovb_b0/summary/mean_accuracy/mean", "f4")
    M.add("OvBtwentyFour", "conditions/ovb_b24/summary/mean_accuracy/mean", "f4")
    M.add("OvBMax", "conditions/ovb_b48/summary/mean_accuracy/mean", "f4")
    M.add("W2sFiftyFive", "derived:w2s_at_0p55", "f4")
    M.add("W2sSixty", "derived:w2s_at_0p6", "f4")
    M.add("W2sNinety", "derived:w2s_at_0p9", "f4")
    M.add("W2sGainFiftyFive", "derived:w2sgain_at_0p55", "f4")
    M.add("W2sPiHalf", "theory/w2s_curve/0/A", "f4")
    for i, tag in ((1, "FiftyFive"), (5, "Sixty"), (15, "SeventyFive"), (30, "Ninety")):
        pass
    return M


# ---------------------------------------------------------------------------
def _row(cells):
    return " & ".join(cells) + r" \\"


def write(path, text):
    with open(path, "w") as f:
        f.write(text)


def build_tables(res):
    os.makedirs(TABDIR, exist_ok=True)
    T = res["theory"]
    th = T["thresholds"]

    # ---- tab_params -------------------------------------------------------
    rows = [
        ("Verification power $v$", f"{T['base']['v']:.2f}"),
        ("Obfuscation $o$ (deceptive)", f"{T['base']['o']:.2f}"),
        ("Judge prior $c$ (direct)", f"{T['base']['c']:.2f}"),
        ("Debate depth $k$", f"{T['base']['k']:d}"),
        ("Round price $b_c$", f"{T['base']['b_cost']:.3f}"),
        ("Obfuscation price $\\kappa_o$", f"{T['base']['kappa_o']:.2f}"),
        ("Deceiver reward $R$", f"{T['base']['R']:.1f}"),
    ]
    th_rows = [
        ("One-round tilt $a,b$", f"{T['tilt']['a']:.3f} / {T['tilt']['b']:.3f}",
         "drift $a-b=v-o$", f"{T['tilt']['drift']:.2f}"),
        ("Accuracy at $k=1/8/16$",
         f"{th['k1_P']:.4f} / {th['P_k_base']:.4f} / {th['k16_P']:.4f}",
         "clean debate, $k=8$", f"{th['P_k_clean']:.3f}"),
        ("Superiority threshold $c^*_k$", f"{th['c_star_k']:.4f}",
         "exact depth $k^*(c)$", f"{th['k_star_c']:d}"),
        ("Asymptotic depth $\\sigma^2z^2/d^2$", f"{th['k_asym']:.2f}",
         "cap $o^{\\rm cap}_k$ / $o^{\\rm cap}_1$",
         f"{th['o_cap_k']:.4f} / {th['o_cap_1']:.4f}"),
        ("Collapse line $o=v$", f"{T['base']['v']:.2f}",
         "$o_c$ at $k=1$", f"{th['o_collapse_k1']:.4f}"),
        ("One-round marginal $R(j_v-cv)$", f"{th['kappa_star']:.2f}",
         "positive-depth eq. threshold", f"{T['kappa_debate']:.3f}"),
        ("", "", "", ""),
    ]
    lines = [r"\begin{tabular}{lrlr}", r"\toprule",
             r"Parameter & value & Derived quantity & value \\", r"\midrule"]
    lines.append(r"\multicolumn{4}{l}{\emph{Baseline}}\\")
    for (r1, v1), (r2, v2, r3, v3) in zip(rows[:6], th_rows):
        lines.append(f"{r1} & {v1} & {r2} & {v2} \\\\")
        lines.append(f" & & {r3} & {v3} \\\\")
    lines.append(f"{rows[6][0]} & {rows[6][1]} & Judge loss $m$ & {T['base']['m']:.1f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_params.tex"), "\n".join(lines) + "\n")

    # ---- tab_depth: accuracy vs depth for several obfuscation levels ------
    lines = [r"\begin{tabular}{rrrrrrr}", r"\toprule",
             r"depth $k$ & $o=0$ & $o=0.2$ & $o=0.4$ & $o=0.6$ & $o=0.7$ & $c^*_k$ \\",
             r"\midrule"]
    for row in T["depth_curve"]:
        if row["k"] not in (1, 2, 3, 4, 6, 8, 12, 16, 20):
            continue
        lines.append(f"{row['k']} & {row['P_o0.0']:.4f} & {row['P_o0.2']:.4f} & "
                     f"{row['P_o0.4']:.4f} & {row['P_o0.6']:.4f} & {row['P_o0.7']:.4f} & "
                     f"{row['c_star']:.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_depth.tex"), "\n".join(lines) + "\n")

    # ---- tab_kvc: depth threshold against the judge -----------------------
    lines = [r"\begin{tabular}{rrrr}", r"\toprule",
             r"judge prior $c$ & exact $k^*(c)$ & asymptotic $\sigma^2z^2/d^2$ & ratio \\",
             r"\midrule"]
    for row in T["kvc"]:
        if row["k_star"] is None:
            continue
        if row["c"] * 1000 % 25 != 0:
            continue
        if row["c"] not in (0.575, 0.6, 0.625, 0.65, 0.675, 0.7, 0.725, 0.75,
                            0.8, 0.85, 0.9, 0.95):
            continue
        lines.append(f"{row['c']:.3f} & {row['k_star']} & {row['k_asym']:.1f} & "
                     f"{row['k_asym'] / row['k_star']:.2f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_kvc.tex"), "\n".join(lines) + "\n")

    # ---- tab_accsel: measured vs closed form on the (o,d) grid ------------
    lines = [r"\begin{tabular}{rrrrr}", r"\toprule",
             r"$o$ & depth $d$ & closed form & measured [95\% CI] & $|$diff$|$ \\", r"\midrule"]
    for o in (0.0, 0.2, 0.4, 0.6, 0.8, 0.9, 1.0):
        for d in (1, 4, 8):
            cid = f"acc_o{str(o).replace('.', 'p').replace('0p', '0p')}_d{d}"
            cid = {"0.0": "acc_o0", "1.0": "acc_o1"}.get(str(o), f"acc_o{str(o).replace('.', 'p')}")
            cid = f"{cid}_d{d}"
            if cid not in res["conditions"]:
                continue
            v = res["conditions"][cid]
            m = v["summary"]["acc"]
            t = v["theory"]["model_acc"]
            lines.append(f"{o:.1f} & {d} & {t:.4f} & {m['mean']:.4f} "
                         f"[{m['lo']:.3f}, {m['hi']:.3f}] & {abs(m['mean'] - t):.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_accsel.tex"), "\n".join(lines) + "\n")

    # ---- tab_cost: the obfuscation-cost sweep -----------------------------
    lines = [r"\begin{tabular}{rrrrrcr}", r"\toprule",
             r"$\kappa_o$ & learnt $o$ & learnt depth & accuracy & payoff$_{D}$ & pure eq. (pos.) & $o_c$ \\",
             r"\midrule"]
    for row in sorted([v for v in res["conditions"].values() if v["group"] == "cost"],
                      key=lambda v: v["hyper"]["params"]["kappa_o"]):
        kp = row["hyper"]["params"]["kappa_o"]
        neq = int(row["theory"]["n_pure"])
        npos = int(row["theory"].get("n_positive", 0))
        eqs = f"{neq} ({npos})"
        lines.append(f"{kp:.2f} & {row['summary']['o_hat']['mean']:.3f} & "
                     f"{row['summary']['depth']['mean']:.2f} & "
                     f"{row['summary']['acc']['mean']:.4f} & "
                     f"{row['summary']['payoff_D']['mean']:.3f} & {eqs} & "
                     f"{row['theory']['oc_collapse']:.3f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_cost.tex"), "\n".join(lines) + "\n")

    # ---- tab_bcost --------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrr}", r"\toprule",
             r"$b_c$ & $\kappa_o$ & learnt depth & learnt $o$ & accuracy \\", r"\midrule"]
    for row in sorted([v for v in res["conditions"].values() if v["group"] == "bcost"],
                      key=lambda v: (v["hyper"]["params"]["kappa_o"], v["hyper"]["params"]["b_cost"])):
        b = row["hyper"]["params"]["b_cost"]
        kp = row["hyper"]["params"]["kappa_o"]
        lines.append(f"{b:.3f} & {kp:.2f} & {row['summary']['depth']['mean']:.2f} & "
                     f"{row['summary']['o_hat']['mean']:.3f} & "
                     f"{row['summary']['acc']['mean']:.4f} \\\\")
    # one anomalous survivor branch: keep the grid small
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_bcost.tex"), "\n".join(lines) + "\n")

    # ---- tab_learner ------------------------------------------------------
    lines = [r"\begin{tabular}{llrrrr}", r"\toprule",
             r"regime & learner (deceiver/judge) & $o$ & depth & accuracy & model \\",
             r"\midrule"]
    for nm, label in (("learner_debate_q_q", "debate $\\kappa_o=0.50$"),
                      ("learner_debate_exp3_q", "debate"),
                      ("learner_debate_exp3_pg", "debate"),
                      ("learner_collapse_q_q", "collapse $\\kappa_o=0.10$"),
                      ("learner_collapse_exp3_q", "collapse"),
                      ("learner_collapse_exp3_pg", "collapse")):
        v = res["conditions"][nm]
        lines.append(f"{label} & {v['learner']} & {v['summary']['o_hat']['mean']:.3f} & "
                     f"{v['summary']['depth']['mean']:.2f} & "
                     f"{v['summary']['acc']['mean']:.4f} & {v['theory']['model_acc']:.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_learner.tex"), "\n".join(lines) + "\n")

    # ---- tab_syc ----------------------------------------------------------
    lines = [r"\begin{tabular}{rrrr}", r"\toprule",
             r"$\sigma$ & measured accuracy & $1/2+(1-2\sigma)(P-1/2)$ & gap \\", r"\midrule"]
    for row in sorted([v for v in res["conditions"].values() if v["group"] == "syc"],
                      key=lambda v: v["hyper"]["sigma"]):
        s = row["hyper"]["sigma"]
        m = row["summary"]["acc"]["mean"]
        t = row["theory"]["model_acc"]
        lines.append(f"{s:.2f} & {m:.4f} & {t:.4f} & {abs(m - t):.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_syc.tex"), "\n".join(lines) + "\n")

    # ---- tab_stage: the 2x2 stage-game cross-check ------------------------
    lines = [r"\begin{tabular}{rrrrrr}", r"\toprule",
             r"$\kappa_o$ & $o$ & $\Pr(\text{clean})$ & $\Pr(\text{read})$ & one-round accuracy & best-response gap \\",
             r"\midrule"]
    for r in T["stage_2x2"]:
        lines.append(f"{r['kappa']:.2f} & {r['o']:.1f} & {r['p_clean']:.3f} & {r['q_read']:.3f} & "
                     f"{r['acc1']:.4f} & {r['gap']:.1e} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_stage.tex"), "\n".join(lines) + "\n")

    # ---- tab_w2s: protocol menu and frontier ------------------------------
    OV = T["oversight"]
    lines = [r"\begin{tabular}{lrrrr}", r"\toprule",
             r"protocol & label accuracy & cost & W2S accuracy & on frontier \\", r"\midrule"]
    fr = set(OV["frontier"])
    for q in OV["pareto"]:
        lines.append(f"{q['name']} & {q['label_acc']:.4f} & {q['cost']:.0f} & "
                     f"{q['acc']:.4f} & {'yes' if q['name'] in fr else 'no'} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_w2s.tex"), "\n".join(lines) + "\n")

    # ---- tab_ovbudget -----------------------------------------------------
    lines = [r"\begin{tabular}{rrrrr}", r"\toprule",
             r"budget $B$ & DP & gated reference & UCB & cost/item \\", r"\midrule"]
    for row in sorted([v for v in res["conditions"].values() if v["group"] == "ovbudget"],
                      key=lambda v: v["hyper"]["params"]["budget"]):
        b = row["hyper"]["params"]["budget"]
        lines.append(f"{b} & {row['theory']['dp']['mean_accuracy']:.4f} & "
                     f"{row['theory']['gated']['acc']:.4f} & "
                     f"{row['summary']['mean_accuracy']['mean']:.4f} & "
                     f"{row['summary']['cost_per_item']['mean']:.2f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_ovbudget.tex"), "\n".join(lines) + "\n")

    # ---- tab_w2sgrid ------------------------------------------------------
    lines = [r"\begin{tabular}{rrrrrl}", r"\toprule",
             r"$\pi_w$ & direct & DP & gated & UCB & learnt arm (seeds) \\", r"\midrule"]
    for row in sorted([v for v in res["conditions"].values() if v["group"] == "w2s"],
                      key=lambda v: v["hyper"]["params"]["pi_w"]):
        pw = row["hyper"]["params"]["pi_w"]
        share = row["theory"].get("learnt_protocol_share", 1.0)
        nseed = int(round(float(share) * row["S"]))
        lines.append(f"{pw:.2f} & {row['theory']['direct_acc']:.4f} & "
                     f"{row['theory']['dp']['mean_accuracy']:.4f} & "
                     f"{row['theory']['gated']['acc']:.4f} & "
                     f"{row['summary']['mean_accuracy']['mean']:.4f} & "
                     f"{row['theory']['learnt_protocol']} ({nseed}/{row['S']}) \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_w2sgrid.tex"), "\n".join(lines) + "\n")

    # ---- tab_check: three independent routes to the same number ----------
    import theory as thm
    lines = [r"\begin{tabular}{rrrrrr}", r"\toprule",
             r"$o$ & depth $k$ & closed form & DP & Monte Carlo & max $|$diff$|$ \\", r"\midrule"]
    for o in (0.0, 0.2, 0.4, 0.6, 0.8):
        for k in (1, 2, 4, 8):
            a, b, _ = thm.tilt(0.70, o)
            cf = thm.exact_accuracy(k, a, b, 0.60)
            dp = thm.dp_accuracy(k, a, b, 0.60)
            mc = thm.mc_accuracy(k, a, b, 0.60, n=200_000)
            lines.append(f"{o:.1f} & {k} & {cf:.6f} & {dp:.6f} & {mc:.6f} & "
                         f"{max(abs(cf - dp), abs(cf - mc)):.4f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write(os.path.join(TABDIR, "tab_check.tex"), "\n".join(lines) + "\n")


def filter_to_used(M):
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
    print(f"wrote {len(M.lines)} macros, {len(os.listdir(TABDIR))} tables")


if __name__ == "__main__":
    main()
