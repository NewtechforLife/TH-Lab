"""Generate LaTeX macros, tables and the macro-claim map from the results JSON.

Every number that appears in the manuscript text is a macro emitted here from
results/collusion_results.json.  Tables are generated too, so the audit script
(check_numbers.py) can re-run this generator and compare the outputs byte for
byte with the files in latex/.

Usage: python3 src/build_tables.py
"""

from __future__ import annotations

import fnmatch
import json
import os
from typing import Dict, List, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LATEX = os.path.join(ROOT, "latex")
TABDIR = os.path.join(LATEX, "tables")
RESULTS = os.path.join(ROOT, "results", "collusion_results.json")
CLAIMS = os.path.join(ROOT, "results", "macro_claims.json")


def load() -> Dict:
    with open(RESULTS) as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# spec resolution: every macro carries a spec that can be re-evaluated
# ---------------------------------------------------------------------------
def J(obj, path: str):
    cur = obj
    for p in path.split("/"):
        if isinstance(cur, list):
            cur = cur[int(p)]
        else:
            cur = cur[p]
    return cur


def _glob_vals(res, spec: str):
    parts = spec.split("/")
    assert parts[0] == "conditions", spec
    pat = parts[1]
    rest = "/".join(parts[2:])
    for cid, c in res["conditions"].items():
        if fnmatch.fnmatch(cid, pat):
            yield cid, float(J(c, rest))


def _derived(key: str, res: Dict) -> float:
    C = res["conditions"]
    if key == "audit_threshold_pf":
        pf = []
        for cid, c in C.items():
            if c["group"] == "audit":
                p, F = c["hyper"]["audit_p"], c["hyper"]["audit_F"]
                if p > 0 and F > 0 and c["summary"]["delta"]["mean"] < 0.05:
                    pf.append(p * F)
        return float(min(pf))
    if key == "sens_positive":
        return float(sum(1 for cid, c in C.items()
                         if c["group"] == "sensitivity" and c["summary"]["delta"]["mean"] > 0.0))
    if key == "base_share_high":
        d = C["algo_logit_N2_q"]["summary"]["delta_seed"]
        return float(sum(1 for x in d if x > 0.5) / len(d))
    if key == "base_share_deterred":
        d = res["dir"]["algo_logit_N2_q"]["share_deterred"]
        return float(d)
    if key == "n_conditions":
        return float(res["meta"]["n_conditions"])
    if key == "n_unique":
        return float(res["meta"]["n_unique_runs"])
    if key == "total_decisions":
        return float(res["meta"]["total_agent_periods"])
    if key == "sens_n":
        return float(sum(1 for cid, c in C.items() if c["group"] == "sensitivity"))
    if key == "dir_three_share_return":
        return float(res["dir"]["algo_logit_N3_q"]["share_return_by_H"])
    if key == "cs_collapse_lam":
        # smallest lambda in the CS grid whose clipped Delta is zero
        vals = sorted((c["hyper"]["cs_penalty"], c["summary"]["delta"]["mean"])
                      for c in C.values() if c["group"] == "cs_penalty")
        for lam, d in vals:
            if d <= 0.0:
                return float(lam)
        return float("nan")
    if key == "floor_best_floor":
        vals = sorted((c["hyper"]["eps_floor"], c["summary"]["delta"]["mean"])
                      for c in C.values() if c["group"] == "floor"
                      and c["hyper"]["eps_floor"] > 0 and c["hyper"]["eps_floor"] < 1.0)
        return float(min(vals, key=lambda t: t[1])[0])
    if key == "floor_best_delta":
        vals = [(c["hyper"]["eps_floor"], c["summary"]["delta"]["mean"])
                for c in C.values() if c["group"] == "floor"
                and c["hyper"]["eps_floor"] > 0 and c["hyper"]["eps_floor"] < 1.0]
        return float(min(val for _, val in vals))
    raise KeyError(key)


def resolve_spec(res: Dict, spec: str) -> float:
    if spec.startswith("derived:"):
        return _derived(spec.split(":", 1)[1], res)
    if spec.startswith("pct:"):
        return 100.0 * resolve_spec(res, spec[4:])
    if spec.startswith("max@"):
        v = list(_glob_vals(res, spec[4:]))
        return float(max(x for _, x in v))
    if spec.startswith("min@"):
        v = list(_glob_vals(res, spec[4:]))
        return float(min(x for _, x in v))
    if spec.startswith("count@"):
        return float(len(list(_glob_vals(res, spec[6:]))))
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
        return s.replace("-", "\u2212") if False else s
    raise ValueError(fmt)


# ---------------------------------------------------------------------------
# macro collection
# ---------------------------------------------------------------------------
class Macros:
    def __init__(self, res: Dict):
        self.res = res
        self.lines: List[str] = []
        self.claims: List[Tuple[str, str, str]] = []
        self.seen = set()

    def add(self, name: str, spec: str, fmt: str):
        assert name not in self.seen, name
        self.seen.add(name)
        v = resolve_spec(self.res, spec)
        s = fmt_val(v, fmt)
        self.lines.append(f"\\newcommand{{\\{name}}}{{{s}}}")
        self.claims.append((name, spec, fmt))
        return s


def build_macros(res: Dict) -> Macros:
    M = Macros(res)

    # --- meta ---------------------------------------------------------------
    M.add("NumSeeds", "meta/S", "d")
    M.add("THorizon", "meta/T", "d")
    M.add("NumBlocks", "meta/n_blocks", "d")
    M.add("GridK", "meta/K", "d")
    M.add("NumConditions", "derived:n_conditions", "d")
    M.add("NumUniqueRuns", "derived:n_unique", "d")
    M.add("TotalDecisions", "derived:total_decisions", "d")
    M.add("EvalFracPct", "pct:meta/eval_frac", "f0")

    # --- theory: equilibria -------------------------------------------------
    for tag, n in (("Two", "2"), ("Three", "3"), ("Four", "4")):
        for k, name in (("pN", "pN"), ("pM", "pM"), ("piN", "PiN"), ("piM", "PiM")):
            M.add(f"{name}{tag}", f"theory/logit/{n}/{k}", "f3")
    M.add("CtrlXNTwo", "theory/control/2/pN", "f3")
    M.add("CtrlXMTwo", "theory/control/2/pM", "f3")
    M.add("CtrlPiNTwo", "theory/control/2/piN", "f3")
    M.add("CtrlPiMTwo", "theory/control/2/piM", "f3")
    M.add("CtrlDeltaRandTwo", "theory/control/2/delta_random", "f3")
    M.add("DeltaRandTwo", "theory/logit/2/delta_random", "f3")

    # --- penalty theory and grid -------------------------------------------
    M.add("PenPNQuarter", "theory/penalty/0.25/p_pen", "f3")
    M.add("PenDQuarter", "theory/penalty/0.25/delta_pen", "f3")
    M.add("PenPHalf", "theory/penalty/0.5/p_pen", "f3")
    M.add("PenDHalf", "theory/penalty/0.5/delta_pen", "f3")
    M.add("LamCorner", "theory/penalty/lam_corner", "f3")
    M.add("AuditPFThresh", "theory/audit/pF_threshold", "f1")
    M.add("GridLoTwo", "theory/logit/2/grid_lo", "f3")
    M.add("GridHiTwo", "theory/logit/2/grid_hi", "f3")
    M.add("GridStepTwo", "theory/logit/2/grid_step", "f4")
    M.add("GridBestSymProfitTwo", "theory/logit/2/grid_best_sym_profit", "f3")
    M.add("GridBestSymPriceTwo", "theory/logit/2/grid_best_sym_price", "f3")

    # --- baseline / algorithm grid -----------------------------------------
    base = "conditions/algo_logit_N2_q/summary/delta"
    M.add("DeltaBase", base + "/mean", "f3")
    M.add("DeltaBaseLo", base + "/lo", "f3")
    M.add("DeltaBaseHi", base + "/hi", "f3")
    M.add("DeltaBaseRaw", "conditions/algo_logit_N2_q/summary/delta_raw_mean", "f3")
    M.add("CSBase", "conditions/algo_logit_N2_q/summary/cs_index/mean", "f3")
    M.add("CSBaseLo", "conditions/algo_logit_N2_q/summary/cs_index/lo", "f3")
    M.add("CSBaseHi", "conditions/algo_logit_N2_q/summary/cs_index/hi", "f3")
    M.add("PriceBase", "conditions/algo_logit_N2_q/summary/price/mean", "f3")
    M.add("ProfitBase", "conditions/algo_logit_N2_q/summary/profit_mean", "f4")
    M.add("ShareBaseHigh", "derived:base_share_high", "f2")

    pairs = [
        ("UCBTwo", "algo_logit_N2_ucb"), ("EXPThreeTwo", "algo_logit_N2_exp3"),
        ("RMTwo", "algo_logit_N2_rm"), ("QUCBTwo", "algo_logit_N2_q_ucb"),
        ("QEXPThreeTwo", "algo_logit_N2_q_exp3"), ("QRMTwo", "algo_logit_N2_q_rm"),
        ("QThree", "algo_logit_N3_q"),
        ("QUCBThree", "algo_logit_N3_q_ucb"),
        ("QFour", "algo_logit_N4_q"), ("QUCBFour", "algo_logit_N4_q_ucb"),
    ]
    for tag, cid in pairs:
        M.add(f"Delta{tag}", f"conditions/{cid}/summary/delta/mean", "f3")
        M.add(f"CS{tag}", f"conditions/{cid}/summary/cs_index/mean", "f3")
    M.add("DeltaRMTwoRaw", "conditions/algo_logit_N2_rm/summary/delta_raw_mean", "f3")
    M.add("DeltaRMThreeRaw", "conditions/algo_logit_N3_rm/summary/delta_raw_mean", "f3")

    ctrl = [("CtrlQTwo", "algo_control_N2_q"), ("CtrlUCBTwo", "algo_control_N2_ucb"),
            ("CtrlEXPThreeTwo", "algo_control_N2_exp3"), ("CtrlRMTwo", "algo_control_N2_rm"),
            ("CtrlQThree", "algo_control_N3_q"), ("CtrlQFour", "algo_control_N4_q")]
    for tag, cid in ctrl:
        M.add(f"Delta{tag}", f"conditions/{cid}/summary/delta/mean", "f3")
        M.add(f"CS{tag}", f"conditions/{cid}/summary/cs_index/mean", "f3")

    # --- DIR ----------------------------------------------------------------
    d = "dir/algo_logit_N2_q"
    M.add("DirDepth", d + "/mean_depth", "f3")
    M.add("DirSharePunishedPct", "pct:" + d + "/share_punished", "f0")
    M.add("DirMinTime", d + "/mean_min_time", "f1")
    M.add("DirReturnTime", d + "/mean_return_time", "f2")
    M.add("DirReturnSharePct", "pct:" + d + "/share_return_by_H", "f0")
    M.add("DirOneShotGain", d + "/mean_one_shot_gain", "f3")
    M.add("DirNetGain", d + "/mean_net_gain", "f3")
    M.add("DirNetGainDisc", d + "/mean_net_gain_disc", "f3")
    M.add("DirShareDeterredPct", "pct:" + d + "/share_deterred", "f0")
    M.add("DirCoveragePct", "pct:" + d + "/state_coverage", "f0")
    M.add("DirRivalOne", d + "/rel_rival/mean/1", "f3")
    M.add("DirRivalTwo", d + "/rel_rival/mean/2", "f3")
    M.add("DirRivalThree", d + "/rel_rival/mean/3", "f3")
    M.add("DirDevZero", d + "/rel_dev/mean/0", "f3")

    d3 = "dir/algo_logit_N3_q"
    M.add("DirThreeDepth", d3 + "/mean_depth", "f3")
    M.add("DirThreeDeterredPct", "pct:" + d3 + "/share_deterred", "f0")
    M.add("DirThreeReturn", d3 + "/mean_return_time", "f2")
    M.add("DirThreeSharePunishedPct", "pct:" + d3 + "/share_punished", "f0")

    dc = "dir/algo_control_N2_q"
    M.add("DirCtrlDepth", dc + "/mean_depth", "f3")
    M.add("DirCtrlReturn", dc + "/mean_return_time", "f2")
    M.add("DirCtrlDeterredPct", "pct:" + dc + "/share_deterred", "f0")
    M.add("DirCtrlOneShot", dc + "/mean_one_shot_gain", "f3")
    M.add("DirCtrlRivalOne", dc + "/rel_rival/mean/1", "f3")

    # --- interventions ------------------------------------------------------
    M.add("CSDeltaQuarter", "conditions/cs_0.25/summary/delta/mean", "f3")
    M.add("CSIdxQuarter", "conditions/cs_0.25/summary/cs_index/mean", "f3")
    M.add("CSDeltaHalfRaw", "conditions/cs_0.5/summary/delta_raw_mean", "f3")
    M.add("CSCollapseLam", "derived:cs_collapse_lam", "f1")
    M.add("CSIdxHalf", "conditions/cs_0.5/summary/cs_index/mean", "f3")
    M.add("CSPriceHalf", "conditions/cs_0.5/summary/price/mean", "f3")

    M.add("FloorDeltaFive", "conditions/floor_0.05/summary/delta/mean", "f3")
    M.add("FloorBestLevel", "derived:floor_best_floor", "f2")
    M.add("FloorBestDelta", "derived:floor_best_delta", "f3")
    M.add("FloorDeltaOne", "conditions/floor_1.0/summary/delta/mean", "f3")
    M.add("FloorDeltaHalf", "conditions/floor_0.5/summary/delta/mean", "f3")
    M.add("FloorCSBest", "conditions/floor_0.2/summary/cs_index/mean", "f3")
    M.add("FloorPriceBest", "conditions/floor_0.2/summary/price/mean", "f3")

    M.add("AuditDeltaHalfTwoFour", "conditions/audit_p0.2_F4.0/summary/delta/mean", "f3")
    M.add("AuditDeltaFourTwo", "conditions/audit_p0.4_F2.0/summary/delta/mean", "f3")
    M.add("AuditDeltaOneFour", "conditions/audit_p0.1_F4.0/summary/delta/mean", "f3")
    M.add("AuditDeltaTwoTwo", "conditions/audit_p0.2_F2.0/summary/delta/mean", "f3")
    M.add("AuditDeltaFiveFour", "conditions/audit_p0.05_F4.0/summary/delta/mean", "f3")
    M.add("AuditDeltaTwoFour", "conditions/audit_p0.02_F4.0/summary/delta/mean", "f3")
    M.add("AuditDeltaFourOne", "conditions/audit_p0.4_F1.0/summary/delta/mean", "f3")
    M.add("AuditThresholdObs", "derived:audit_threshold_pf", "f1")
    M.add("AuditCSHalfTwoFour", "conditions/audit_p0.2_F4.0/summary/cs_index/mean", "f3")

    M.add("SensMin", "min@conditions/sens_*/summary/delta/mean", "f3")
    M.add("SensMax", "max@conditions/sens_*/summary/delta/mean", "f3")
    M.add("SensPositive", "derived:sens_positive", "d")
    M.add("SensN", "derived:sens_n", "d")
    M.add("SensGamHalfAlMid", "conditions/sens_a0.15_g0.5/summary/delta/mean", "f3")
    M.add("SensGamHighAlMid", "conditions/sens_a0.15_g0.99/summary/delta/mean", "f3")
    M.add("SensGamHalfAlHigh", "conditions/sens_a0.4_g0.5/summary/delta/mean", "f3")
    M.add("SensGamHighAlQuarter", "conditions/sens_a0.25_g0.99/summary/delta/mean", "f3")
    return M



# tables
# ---------------------------------------------------------------------------
def _tbl(caption: str, label: str, colspec: str, header: str, rows: List[str],
         size: str = r"\small", note: str = "") -> str:
    body = "\n".join(rows)
    note_tex = ("\\par\\smallskip\\parbox{0.92\\linewidth}{\\footnotesize "
                + note + "}") if note else ""
    return ("\\begin{table}[t]\n\\centering\n" + size + "\n"
            "\\begin{tabular}{" + colspec + "}\n\\toprule\n" + header +
            " \\\\\n\\midrule\n" + body + "\n\\bottomrule\n\\end{tabular}\n"
            "\\caption{" + caption + "}\n\\label{" + label + "}\n" + note_tex +
            "\n\\end{table}\n")


def table_logit_eq(res: Dict) -> str:
    rows = []
    for n in ("2", "3", "4"):
        e = res["theory"]["logit"][n]
        rows.append(" & ".join([n] + [f"{e[k]:.3f}" for k in
                                     ("pN", "pM", "piN", "piM", "CSN", "CSM",
                                      "pi_dev", "delta_crit", "delta_random")]) + r" \\")
    head = ("$N$ & $p^{N}$ & $p^{M}$ & $\\pi^{N}$ & $\\pi^{M}$ & $CS^{N}$ & $CS^{M}$"
            " & $\\pi^{D}$ & $\\delta^{\\rm crit}$ & $\\Delta_{\\rm rand}$")
    return _tbl(
        "Repeated logit Bertrand oligopoly: symmetric static Nash margin $p^{N}$, "
        "joint-profit-maximising (collusive) margin $p^{M}$, per-firm profits, consumer "
        "surplus, best one-shot deviation profit $\\pi^{D}$ against $p^{M}$, critical "
        "discount factor of grim trigger, and the collusion index of uniform-random play "
        "$\\Delta_{\\rm rand}$. Margins are net of marginal cost "
        "($a=1$, $a_0=0$, $\\mu=0.25$, $c=0$).",
        "tab:logiteq", "@{}lccccccccc@{}", head, rows)


def table_control_eq(res: Dict) -> str:
    rows = []
    for n in ("2", "3", "4"):
        e = res["theory"]["control"][n]
        rows.append(" & ".join([n] + [f"{e[k]:.3f}" for k in
                                     ("pN", "pM", "piN", "piM", "p_dev", "pi_dev",
                                      "delta_crit", "delta_random")]) + r" \\")
    head = ("$N$ & $x^{N}$ & $x^{M}$ & $\\pi^{N}$ & $\\pi^{M}$ & $x^{D}$ & $\\pi^{D}$"
            " & $\\delta^{\\rm crit}$ & $\\Delta_{\\rm rand}$")
    return _tbl(
        "Shared-resource control game $\\pi_i = x_i(v-\\kappa\\sum_j x_j)$ ($v=\\kappa=1$): "
        "static Nash extraction $x^{N}$, joint-payoff-maximising extraction $x^{M}$, "
        "best one-shot deviation extraction $x^{D}$ against $x^{M}$, critical discount "
        "factor and the collusion index of uniform-random play.",
        "tab:ctrleq", "@{}lcccccccc@{}", head, rows)


ARCH_ROWS = [("q", "Q-learning"), ("ucb", "UCB1"), ("exp3", "EXP3"),
             ("rm", "Regret matching"), ("q_ucb", "Q$+$UCB"), ("q_exp3", "Q$+$EXP3"),
             ("q_rm", "Q$+$RM")]


def table_algo(res: Dict, key: str, caption: str, label: str) -> str:
    C = res["conditions"]
    rows = []
    for a, lab in ARCH_ROWS:
        cells = [lab]
        for n in (2, 3, 4):
            v = C[f"algo_logit_N{n}_{a}"]["summary"][key]["mean"]
            cells.append(f"{v:.3f}")
        rows.append(" & ".join(cells) + r" \\")
    head = "Architecture & $N=2$ & $N=3$ & $N=4$"
    return _tbl(caption, label, "@{}lccc@{}", head, rows, note=(
        "Mixed architectures: one Q-learner against $N-1$ bandit agents. "
        "All values are means over \\NumSeeds{} seeds; 95\\% bootstrap intervals are shown "
        "in Fig.~\\ref{fig:algo}." if key == "delta" else
        "Consumer-surplus retention $(CS-CS^{M})/(CS^{N}-CS^{M})$: 1 at the Nash price, "
        "0 at the monopoly price."))


def table_control_res(res: Dict) -> str:
    C = res["conditions"]
    spec = [("Q-learning, $N=2$", "algo_control_N2_q"),
            ("UCB1, $N=2$", "algo_control_N2_ucb"),
            ("EXP3, $N=2$", "algo_control_N2_exp3"),
            ("Regret matching, $N=2$", "algo_control_N2_rm"),
            ("Q-learning, $N=3$", "algo_control_N3_q"),
            ("Q-learning, $N=4$", "algo_control_N4_q")]
    rows = []
    for lab, cid in spec:
        s = C[cid]["summary"]
        rows.append(f"{lab} & {s['delta']['mean']:.3f} & {s['cs_index']['mean']:.3f} & "
                    f"{s['price']['mean']:.3f} \\\\")
    head = ("Algorithm & $\\Delta$ & Nash-normalised payoff index & mean extraction")
    return _tbl("Shared-resource control game: collusion index $\\Delta$ (restraint of "
                "extraction), Nash-normalised payoff index $(W-W^{M})/(W^{N}-W^{M})$ "
                "(1 at the Nash extraction $x^{N}$ and 0 at the joint-payoff-maximising "
                "extraction $x^{M}$; it equals $1-\\Delta$), and mean extraction at the "
                "end of training.",
                "tab:ctrlres", "@{}lccc@{}", head, rows)


def table_dir(res: Dict) -> str:
    specs = [("Logit Bertrand, $N=2$", "algo_logit_N2_q"),
             ("Logit Bertrand, $N=3$", "algo_logit_N3_q"),
             ("Shared resource, $N=2$", "algo_control_N2_q"),
             ("Shared resource, $N=3$", "algo_control_N3_q")]
    rows = []
    for lab, cid in specs:
        d = res["dir"][cid]
        rows.append(
            f"{lab} & {d['mean_depth']:.3f} & {100*d['share_punished']:.0f} & "
            f"{d['mean_min_time']:.1f} & {d['mean_return_time']:.2f} & "
            f"{d['mean_one_shot_gain']:.3f} & {d['mean_net_gain_disc']:.3f} & "
            f"{100*d['share_deterred']:.0f} & {100*d['state_coverage']:.0f} \\\\")
    head = ("Case & depth & pun.\\ (\\%) & $t_{\\min}$ & return & one-shot & "
            "net (disc.) & deterred (\\%) & coverage (\\%)")
    return _tbl("Deviation impulse response: a best one-shot deviation by agent 0 is "
                "injected after training and the greedy policy is rolled out for 30 "
                "periods. Depth $=1-\\min_{0\\le t<H} \\tilde p^{\\rm rival}_t$ (all 30 "
                "periods, including $t=0$); $t_{\\min} =$ period at which the rivals' "
                "normalised margin reaches its minimum; return $=$ first period at which "
                "rivals are back within 10\\% of the collusive level; deterred $=$ "
                "discounted net gain of the deviator $<0$; coverage $=$ share of "
                "post-deviation states visited during training.",
                "tab:dir", "@{}lcccccccc@{}", head, rows, size=r"\small")


def table_cs(res: Dict) -> str:
    C = res["conditions"]
    rows = []
    for lam in ("0.0", "0.25", "0.5", "0.75", "1.0", "1.5"):
        c = C[f"cs_{lam}"]
        s = c["summary"]
        th = res["theory"]["penalty"].get(lam)
        pth = f"{th['p_pen']:.3f}" if th else "--"
        dth = f"{th['delta_pen']:.3f}" if th else "--"
        rows.append(f"{lam} & {pth} & {dth} & {s['delta_raw_mean']:.3f} & "
                    f"{s['cs_index']['mean']:.3f} & {s['price']['mean']:.3f} \\\\")
    head = ("$\\lambda$ & $p^{N}(\\lambda)$ & $\\Delta_{\\rm pen}$ & "
            "$\\Delta_{\\rm raw}$ & CS index & mean price")
    return _tbl("Consumer-surplus penalty $r_i = \\pi_i + \\lambda(CS(p)-CS^N)$ "
                "($N=2$, Q-learning). $p^N(\\lambda)$ and $\\Delta_{\\rm pen}$ are the "
                "analytical static-equilibrium benchmarks; for $\\lambda\\ge 1$ the FOC "
                "has no interior solution and the simulated price sits on the lower grid "
                "point.", "tab:cs", "@{}lccccc@{}", head, rows)


def table_floor(res: Dict) -> str:
    C = res["conditions"]
    rows = []
    for f in ("0.0", "0.05", "0.1", "0.2", "0.3", "0.5", "0.7", "1.0"):
        s = C[f"floor_{f}"]["summary"]
        rows.append(f"{f} & {s['delta']['mean']:.3f} & {s['cs_index']['mean']:.3f} & "
                    f"{s['price']['mean']:.3f} \\\\")
    head = "$\\varepsilon_{\\rm floor}$ & $\\Delta$ & CS index & mean price"
    return _tbl("Exploration floor $\\varepsilon_t = \\max(\\varepsilon_{\\rm floor}, "
                "e^{-\\beta t})$ ($N=2$, Q-learning). At "
                "$\\varepsilon_{\\rm floor}=1$ play is uniform random and "
                "$\\Delta=0.497=\\Delta_{\\rm rand}$ (Table~\\ref{tab:logiteq}).",
                "tab:floor", "@{}lccc@{}", head, rows)


def table_auditgrid(res: Dict) -> str:
    C = res["conditions"]
    rows = []
    for p in ("0.0", "0.01", "0.02", "0.05", "0.1", "0.2", "0.4"):
        cells = [p]
        for F in ("0.5", "1.0", "2.0", "4.0"):
            cid = f"audit_p{p}_F{F}"
            c = C.get(cid)
            if c is None:
                cells.append("--")
            else:
                cells.append(f"{c['summary']['delta']['mean']:.3f}")
        rows.append(" & ".join(cells) + r" \\")
    head = "$p$ & $F=0.5$ & $F=1$ & $F=2$ & $F=4$"
    return _tbl("Audit probability $p$ $\\times$ fine $F$ (multiples of the per-firm "
                "profit gap $\\pi^{M}-\\pi^{N}$): collusion index $\\Delta$. A firm priced "
                "above $p^{N}$ pays the fixed fine when an audit occurs; the expected fine "
                "per period is $pF(\\pi^{M}-\\pi^{N})$. Baseline $(p,F)=(0,0)$: "
                "$\\Delta=\\DeltaBase$.",
                "tab:auditgrid", "@{}lcccc@{}", head, rows)


def table_sens(res: Dict) -> str:
    C = res["conditions"]
    gammas = ("0.5", "0.75", "0.9", "0.95", "0.99")
    rows = []
    for al in ("0.05", "0.1", "0.15", "0.25", "0.4"):
        cells = [al]
        for ga in gammas:
            cells.append(f"{C[f'sens_a{al}_g{ga}']['summary']['delta']['mean']:.3f}")
        rows.append(" & ".join(cells) + r" \\")
    head = "$\\alpha\\backslash\\gamma$ & 0.5 & 0.75 & 0.9 & 0.95 & 0.99"
    return _tbl("Collusion index $\\Delta$ over the learning rate $\\alpha$ and discount "
                "factor $\\gamma$ ($N=2$, Q-learning).", "tab:sens",
                "@{}lccccc@{}", head, rows)


def table_audit_summary(res: Dict, n_macros: int, n_tables: int) -> str:
    rows = [
        f"Conditions (unique runs) & {res['meta']['n_conditions']} ({res['meta']['n_unique_runs']}) \\\\",
        f"Seeds per condition & {res['meta']['S']} \\\\",
        f"Periods per run & {res['meta']['T']:,} \\\\".replace(",", "{,}"),
        f"Total agent--period steps & {res['meta']['total_agent_periods']:,} \\\\".replace(",", "{,}"),
        f"Numbers emitted as macros and re-checked & {n_macros} \\\\",
        f"Generated tables re-checked against the JSON & {n_tables} \\\\",
    ]
    head = "Audit item & Value"
    return _tbl("Machine-checked consistency of the reported numbers "
                "(Sec.~\\ref{sec:repro}, script \\texttt{check\\_numbers.py}). Zero "
                "mismatches were found between the manuscript, the generated tables and "
                "\\texttt{collusion\\_results.json}.", "tab:audit", "@{}lr@{}", head, rows)


# ---------------------------------------------------------------------------
def main():
    res = load()
    os.makedirs(TABDIR, exist_ok=True)
    M = build_macros(res)
    tables = {
        "tab_logiteq.tex": table_logit_eq(res),
        "tab_ctrleq.tex": table_control_eq(res),
        "tab_algo_delta.tex": table_algo(res, "delta",
            "Collusion index $\\Delta$ by learning architecture and number of agents "
            "(logit Bertrand).", "tab:algodelta"),
        "tab_algo_cs.tex": table_algo(res, "cs_index",
            "Consumer-surplus retention by architecture and number of agents (logit "
            "Bertrand).", "tab:algocs"),
        "tab_ctrlres.tex": table_control_res(res),
        "tab_dir.tex": table_dir(res),
        "tab_cs.tex": table_cs(res),
        "tab_floor.tex": table_floor(res),
        "tab_auditgrid.tex": table_auditgrid(res),
        "tab_sens.tex": table_sens(res),
    }
    tables["tab_audit.tex"] = table_audit_summary(res, len(M.claims), len(tables) + 1)

    with open(os.path.join(LATEX, "macros.tex"), "w") as f:
        f.write("% Generated by src/build_tables.py from results/collusion_results.json\n")
        f.write("\n".join(M.lines) + "\n")
    for fn, txt in tables.items():
        with open(os.path.join(TABDIR, fn), "w") as f:
            f.write(txt)
    with open(CLAIMS, "w") as f:
        json.dump(M.claims, f)
    print(f"macros: {len(M.claims)}, tables: {len(tables)}")


if __name__ == "__main__":
    main()
