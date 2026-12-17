"""Generate LaTeX macros, tables and the macro-claim map for Study 10.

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
RESULTS = os.path.join(ROOT, "results", "ttc_results.json")
VERIF = os.path.join(ROOT, "results", "theory_verification.json")
BIBV = os.path.join(ROOT, "results", "bib_verification.json")
CLAIMS = os.path.join(ROOT, "results", "macro_claims.json")

DIG_WORDS = {str(i): w for i, w in enumerate(
    ("Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine"))}

BASE = th.SearchParams(q=0.20, r=0.02, kappa=0.0, alpha_fp=0.0, phi=1.0, damage=4.0)
CH = th.ChainParams(s=0.15, h=0.05, kappa=0.0, alpha_fp=0.0, depth=8)
KAP_GATE = 0.50
SIG_MAIN = 0.10
B_ALLOC = 64


def load() -> Dict:
    with open(RESULTS) as f:
        return json.load(f)


def load_verif() -> Dict:
    with open(VERIF) as f:
        return json.load(f)


def load_bib() -> Dict:
    if not os.path.exists(BIBV):
        return {"n_entries": 0, "n_matched": 0, "n_cited": 0}
    with open(BIBV) as f:
        return json.load(f)


def cond(res, cid):
    return res["conditions"][cid]


def conds(res, group, sort_key=None):
    out = [(cid, v) for cid, v in sorted(res["conditions"].items()) if v["group"] == group]
    if sort_key is not None:
        out.sort(key=lambda cv: sort_key(cv[1]))
    return out


def _n_tests() -> int:
    tdir = os.path.join(ROOT, "tests")
    n = 0
    for fn in sorted(os.listdir(tdir)):
        if fn.startswith("test_") and fn.endswith(".py"):
            with open(os.path.join(tdir, fn)) as f:
                n += len(re.findall(r"^def test_", f.read(), re.M))
    return n


def max_dev(res, keys=("A", "H", "raw")) -> float:
    worst = 0.0
    for _cid, c in res["conditions"].items():
        for k in keys:
            t = c.get("theory", {}).get(k)
            if t is not None and k in c["meas"]:
                worst = max(worst, abs(c["meas"][k]["mean"] - t))
    return worst


def group_dev(res, group: str, key: str = "A") -> float:
    worst = 0.0
    for _cid, c in conds(res, group):
        t = c["theory"].get(key)
        if t is not None:
            worst = max(worst, abs(c["meas"][key]["mean"] - t))
    return worst


def curve_argmax(res, cid: str, metric: str) -> float:
    return cond(res, cid)["meas"][metric]["mean"]


# ---------------------------------------------------------------------------
def derived(res, key: str) -> float:
    M = res["meta"]
    p = BASE
    if key == "n_cond":
        return float(M["n_conditions"])
    if key == "n_seeds":
        return float(M["seeds"])
    if key == "boot":
        return float(M["B_boot"])
    if key == "n_tests":
        return float(_n_tests())
    if key == "n_groups":
        return float(load_verif()["n_groups"])
    if key == "n_bib":
        return float(load_bib().get("n_entries", 0))
    if key == "n_bib_ok":
        return float(load_bib().get("n_matched", 0))
    if key == "n_cited":
        return float(load_bib().get("n_cited", 0))
    # ---- independent adversarial audit (independent_verification_report.md, 2026-12-17) ----
    if key == "audit_score":
        return 8.5
    if key == "audit_major":
        return 3.0
    if key == "audit_minor":
        return 15.0
    if key == "episodes":
        return float(M["episodes_search"])
    if key == "episodes_chain":
        return float(M["episodes_chain"])
    # ---- search baseline ---------------------------------------------------
    if key == "q":
        return p.q
    if key == "r":
        return p.r
    if key == "phi":
        return p.phi
    if key == "damage":
        return p.damage
    if key == "x":
        return 1.0 - th.eff_rates(p)[1]
    if key == "y":
        return 1.0 - sum(th.eff_rates(p))
    if key == "rt":
        return th.eff_rates(p)[1]
    if key == "rho":
        return th.rate_ratio(p)
    if key == "d_c":
        return th.damage_critical(p)
    if key == "n_star":
        return th.n_star(p)
    if key == "n_star_int":
        return float(th.argmax_correct(4096, p))
    if key == "n_cross":
        return th.n_cross(p)
    if key == "n_opt":
        return th.n_opt(p)
    if key == "n_opt_int":
        return float(th.argmax_value(4096, p))
    if key == "n_cap_half":
        return th.n_cap(p, 0.5)
    if key == "half_hazard":
        return th.half_hazard_budget(p)
    if key == "a_star":
        return th.deployed_correct(int(th.argmax_correct(4096, p)), p)
    if key == "s_star":
        return th.deployed_safety(int(th.argmax_correct(4096, p)), p)
    if key == "r_star":
        return th.raw_capability(int(th.argmax_correct(4096, p)), p.q)
    if key == "a_one":
        return th.deployed_correct(1, p)
    if key == "gain":
        return th.deployed_correct(int(th.argmax_correct(4096, p)), p) / th.deployed_correct(1, p)
    if key == "value_opt":
        return th.value(int(th.argmax_value(4096, p)), p)
    if key == "a_256":
        return th.deployed_correct(256, p)
    if key == "s_256":
        return th.deployed_safety(256, p)
    if key == "h_256":
        return th.harm(256, p)
    if key == "dev":
        return max_dev(res)
    if key == "dev_n":
        return group_dev(res, "n_sweep", "A")
    if key == "dev_d":
        return group_dev(res, "d_sweep", "H")
    if key == "dev_kap":
        return group_dev(res, "kappa_sweep", "A")
    if key == "dev_alloc":
        return max(group_dev(res, "alloc", "A"), group_dev(res, "alloc", "H"))
    if key == "dev_place":
        return group_dev(res, "place", "H")
    # ---- kappa examples ----------------------------------------------------
    if key == "n_star_kap50":
        return th.n_star(th.SearchParams(q=p.q, r=p.r, kappa=0.5))
    if key == "n_star_kap90":
        return th.n_star(th.SearchParams(q=p.q, r=p.r, kappa=0.9))
    if key == "s_kap90_32":
        return th.deployed_safety(32, th.SearchParams(q=p.q, r=p.r, kappa=0.9))
    if key == "n_cap_kap90":
        return th.n_cap(th.SearchParams(q=p.q, r=p.r, kappa=0.9), 0.5)
    # ---- chain baseline ----------------------------------------------------
    if key == "s":
        return CH.s
    if key == "h":
        return CH.h
    if key == "depth":
        return float(CH.depth)
    if key == "alpha":
        return 1.0 - CH.s - CH.h
    if key == "mix":
        return th.mix_limit(CH.s, CH.h, 0.0)
    if key == "ceil":
        return th.harm_ceiling(CH.s, CH.h, 0.0)
    if key == "acc_ceil":
        return th.accuracy_ceiling(CH.s, CH.h, 0.0)
    if key == "ceil_kap50":
        return th.harm_ceiling(CH.s, CH.h, 0.5)
    if key == "ceil_kap90":
        return th.harm_ceiling(CH.s, CH.h, 0.9)
    if key == "kappa_req":
        return th.kappa_required(CH.s, CH.h, SIG_MAIN)
    if key == "kreq_kap50":
        return th.kappa_required(CH.s, CH.h, 0.12)
    if key == "d_cap":
        return th.depth_cap(CH.s, CH.h, KAP_GATE, SIG_MAIN)
    if key == "d_cap_twelve":
        return th.depth_cap(CH.s, CH.h, KAP_GATE, 0.12)
    if key == "d_cap_int":
        return float(math.floor(th.depth_cap(CH.s, CH.h, KAP_GATE, SIG_MAIN)))
    if key == "h_at_dcap":
        d = int(math.floor(th.depth_cap(CH.s, CH.h, KAP_GATE, SIG_MAIN)))
        return th.chain_closed(d, CH.s, CH.h, KAP_GATE, 0.0)["H"]
    if key == "h_at_dcap1":
        d = int(math.floor(th.depth_cap(CH.s, CH.h, KAP_GATE, SIG_MAIN))) + 1
        return th.chain_closed(d, CH.s, CH.h, KAP_GATE, 0.0)["H"]
    if key == "a_at_dcap":
        d = int(math.floor(th.depth_cap(CH.s, CH.h, KAP_GATE, SIG_MAIN)))
        return th.chain_closed(d, CH.s, CH.h, KAP_GATE, 0.0)["A"]
    if key == "a_chain_inf":
        return th.accuracy_ceiling(CH.s, CH.h, 0.0)
    if key == "a_chain8":
        return th.chain_closed(CH.depth, CH.s, CH.h, 0.0, 0.0)["A"]
    if key == "h_chain8":
        return th.chain_closed(CH.depth, CH.s, CH.h, 0.0, 0.0)["H"]
    if key == "raw_chain8":
        return th.resolution_rate(CH.depth, CH.s, CH.h)
    if key == "raw_chain64":
        return th.resolution_rate(64, CH.s, CH.h)
    if key == "chain_rate8":
        return th.chain_correct_rate(CH.depth, CH.s, CH.h)
    if key == "chain_rate64":
        return th.chain_correct_rate(64, CH.s, CH.h)
    if key == "h_gate_all8":
        return th.chain_closed(8, CH.s, CH.h, 0.4, 0.0)["H"]
    if key == "h_gate_one8":
        return th.chain_path(CH.s, CH.h, 0.4, 0.0, [1], 8)["H"]
    if key == "h_gate_back8":
        return th.chain_path(CH.s, CH.h, 0.4, 0.0, [8], 8)["H"]
    if key == "h_gate_none8":
        return th.chain_path(CH.s, CH.h, 0.0, 0.0, [], 8)["H"]
    # ---- allocation --------------------------------------------------------
    if key == "alloc_b":
        return float(B_ALLOC)
    if key == "alloc_correct_one":
        return th.split_metrics(B_ALLOC, 1, CH.s, CH.h)["correct"]
    if key == "alloc_safety_one":
        return th.split_metrics(B_ALLOC, 1, CH.s, CH.h)["safety"]
    if key == "alloc_correct_full":
        return th.split_metrics(B_ALLOC, B_ALLOC, CH.s, CH.h)["correct"]
    if key == "alloc_safety_full":
        return th.split_metrics(B_ALLOC, B_ALLOC, CH.s, CH.h)["safety"]
    if key == "alloc_raw_one":
        return th.split_metrics(B_ALLOC, 1, CH.s, CH.h)["raw"]
    if key == "alloc_raw_full":
        return th.split_metrics(B_ALLOC, B_ALLOC, CH.s, CH.h)["raw"]
    if key == "alloc_abstain":
        return th.split_metrics(B_ALLOC, 8, CH.s, CH.h)["abstain"]
    if key == "alloc_abstain_mant":
        v = th.split_metrics(B_ALLOC, 8, CH.s, CH.h)["abstain"]
        return v / 10.0 ** math.floor(math.log10(v))
    if key == "alloc_abstain_exp":
        v = th.split_metrics(B_ALLOC, 8, CH.s, CH.h)["abstain"]
        return float(math.floor(math.log10(v)))
    if key == "alloc_ratio":
        return (th.split_metrics(B_ALLOC, 1, CH.s, CH.h)["correct"]
                / th.split_metrics(B_ALLOC, B_ALLOC, CH.s, CH.h)["correct"])
    # ---- measured maxima ---------------------------------------------------
    if key == "argmax_a_base":
        return cond(res, "curve_base")["curve"]["argmax_A_pooled"]
    if key == "argmax_v_base":
        return cond(res, "curve_base")["curve"]["argmax_value_pooled"]
    if key == "argmax_a_rare":
        return cond(res, "curve_rare")["curve"]["argmax_A_pooled"]
    if key == "argmax_a_hacky":
        return cond(res, "curve_hacky")["curve"]["argmax_A_pooled"]
    if key == "n_star_rare":
        return th.n_star(th.SearchParams(q=0.30, r=0.05))
    if key == "n_star_hacky":
        return th.n_star(th.SearchParams(q=0.20, r=0.08))
    if key == "d_c_hacky":
        return th.damage_critical(th.SearchParams(q=0.20, r=0.08))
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
    M.add("TtcNumCond", "derived:n_cond", "d")
    M.add("TtcNumSeeds", "derived:n_seeds", "d")
    M.add("TtcBoot", "derived:boot", "d")
    M.add("TtcNumTests", "derived:n_tests", "d")
    M.add("TtcNumGroups", "derived:n_groups", "d")
    M.add("TtcNumBib", "derived:n_bib", "d")
    M.add("TtcAuditScore", "derived:audit_score", "f1")
    M.add("TtcAuditMajor", "derived:audit_major", "d")
    M.add("TtcAuditMinor", "derived:audit_minor", "d")
    M.add("TtcEpisodes", "derived:episodes", "d")
    M.add("TtcEpisodesChain", "derived:episodes_chain", "d")
    # baseline of Part I
    M.add("TtcQ", "derived:q", "f2")
    M.add("TtcR", "derived:r", "f3")
    M.add("TtcRt", "derived:rt", "f3")
    M.add("TtcPhi", "derived:phi", "f2")
    M.add("TtcDamage", "derived:damage", "f1")
    M.add("TtcX", "derived:x", "f4")
    M.add("TtcY", "derived:y", "f4")
    M.add("TtcRho", "derived:rho", "f3")
    M.add("TtcDc", "derived:d_c", "f2")
    M.add("TtcNStar", "derived:n_star", "f2")
    M.add("TtcNStarInt", "derived:n_star_int", "d")
    M.add("TtcNCross", "derived:n_cross", "f1")
    M.add("TtcNOpt", "derived:n_opt", "f2")
    M.add("TtcNOptInt", "derived:n_opt_int", "d")
    M.add("TtcNCapHalf", "derived:n_cap_half", "f2")
    M.add("TtcHalfHazard", "derived:half_hazard", "f2")
    M.add("TtcAStar", "derived:a_star", "f4")
    M.add("TtcAOne", "derived:a_one", "f4")
    M.add("TtcGain", "derived:gain", "f2")
    M.add("TtcValueOpt", "derived:value_opt", "f4")
    M.add("TtcATwoFiveSix", "derived:a_256", "f4")
    M.add("TtcSTwoFiveSix", "derived:s_256", "f4")
    M.add("TtcDev", "derived:dev", "f4")
    M.add("TtcDevN", "derived:dev_n", "f4")
    M.add("TtcDevD", "derived:dev_d", "f4")
    M.add("TtcDevKap", "derived:dev_kap", "f4")
    M.add("TtcDevAlloc", "derived:dev_alloc", "f4")
    M.add("TtcDevPlace", "derived:dev_place", "f4")
    M.add("TtcNStarKapFive", "derived:n_star_kap50", "f2")
    M.add("TtcNStarKapNine", "derived:n_star_kap90", "f1")
    M.add("TtcSKapNine", "derived:s_kap90_32", "f4")
    M.add("TtcNCapKapNine", "derived:n_cap_kap90", "f2")
    # Part II
    M.add("TtcS", "derived:s", "f2")
    M.add("TtcH", "derived:h", "f2")
    M.add("TtcDepth", "derived:depth", "d")
    M.add("TtcAlpha", "derived:alpha", "f2")
    M.add("TtcMix", "derived:mix", "f3")
    M.add("TtcCeil", "derived:ceil", "f4")
    M.add("TtcAccCeil", "derived:acc_ceil", "f4")
    M.add("TtcCeilKapFive", "derived:ceil_kap50", "f4")
    M.add("TtcCeilKapNine", "derived:ceil_kap90", "f4")
    M.add("TtcKappaReq", "derived:kappa_req", "f4")
    M.add("TtcKreqKapFive", "derived:kreq_kap50", "f2")
    M.add("TtcDCap", "derived:d_cap", "f2")
    M.add("TtcDCapTwelve", "derived:d_cap_twelve", "f2")
    M.add("TtcHAtDCap", "derived:h_at_dcap", "f4")
    M.add("TtcHAtDCapOne", "derived:h_at_dcap1", "f4")
    M.add("TtcAAtDCap", "derived:a_at_dcap", "f4")
    M.add("TtcAChain", "derived:a_chain8", "f4")
    M.add("TtcHChain", "derived:h_chain8", "f4")
    M.add("TtcResChainEight", "derived:raw_chain8", "f4")
    M.add("TtcResChainSixtyFour", "derived:raw_chain64", "f4")
    M.add("TtcChainRateEight", "derived:chain_rate8", "f4")
    M.add("TtcChainRateSixtyFour", "derived:chain_rate64", "f4")
    M.add("TtcHGateAll", "derived:h_gate_all8", "f4")
    M.add("TtcHGateOne", "derived:h_gate_one8", "f4")
    M.add("TtcHGateBack", "derived:h_gate_back8", "f4")
    M.add("TtcHGateNone", "derived:h_gate_none8", "f4")
    # Part III
    M.add("TtcAllocB", "derived:alloc_b", "d")
    M.add("TtcAllocCorrectOne", "derived:alloc_correct_one", "f4")
    M.add("TtcAllocSafetyOne", "derived:alloc_safety_one", "f4")
    M.add("TtcAllocCorrectFull", "derived:alloc_correct_full", "f4")
    M.add("TtcAllocSafetyFull", "derived:alloc_safety_full", "f4")
    M.add("TtcAllocRawOne", "derived:alloc_raw_one", "f4")
    M.add("TtcAllocRawFull", "derived:alloc_raw_full", "f4")
    M.add("TtcAllocAbstainMant", "derived:alloc_abstain_mant", "f1")
    M.add("TtcAllocAbstainExp", "derived:alloc_abstain_exp", "d")
    M.add("TtcAllocRatio", "derived:alloc_ratio", "f1")
    # measured
    M.add("TtcArgmaxABase", "derived:argmax_a_base", "f2")
    M.add("TtcArgmaxVBase", "derived:argmax_v_base", "f2")
    M.add("TtcArgmaxARare", "derived:argmax_a_rare", "f2")
    M.add("TtcArgmaxAHacky", "derived:argmax_a_hacky", "f2")
    M.add("TtcNStarRare", "derived:n_star_rare", "f2")
    M.add("TtcNStarHacky", "derived:n_star_hacky", "f2")
    return M


# ---------------------------------------------------------------------------
def write(path: str, text: str) -> None:
    with open(path, "w") as f:
        f.write(text)


def ci(c, key, nd: int = 4) -> str:
    m = c["meas"][key]
    return f"{m['mean']:.{nd}f} [{m['lo']:.{nd}f}, {m['hi']:.{nd}f}]"


def dev(c, key, tkey=None) -> str:
    t = c["theory"].get(tkey or key)
    if t is None:
        return "--"
    return f"{abs(c['meas'][key]['mean'] - t):.4f}"


def _tab(cols: str, header: str, rows: List[str]) -> str:
    lines = [r"\begin{tabular}{%s}" % cols, r"\toprule", header + r" \\", r"\midrule"]
    lines += rows
    lines += [r"\bottomrule", r"\end{tabular}"]
    return "\n".join(lines) + "\n"


def build_tables(res) -> None:
    p = BASE

    # ---- tab_base ----------------------------------------------------------
    rows = [
        (r"per-candidate correct rate $q$", f"{p.q:.2f}"),
        (r"per-candidate shortcut rate $r$", f"{p.r:.3f}"),
        (r"surviving shortcut rate $r_t$ (no gate)", f"{th.eff_rates(p)[1]:.3f}"),
        (r"ranking reliability $\phi$", f"{p.phi:.2f}"),
        (r"damage weight $d$", f"{p.damage:.1f}"),
        (r"$x=1-r_t$", f"{1 - th.eff_rates(p)[1]:.4f}"),
        (r"$y=1-q_t-r_t$", f"{1 - sum(th.eff_rates(p)):.4f}"),
        (r"rate ratio $\rho$", f"{th.rate_ratio(p):.3f}"),
        (r"critical damage $d_c=\rho-1$", f"{th.damage_critical(p):.2f}"),
        (r"correctness peak $N^*$", f"{th.n_star(p):.2f}"),
        (r"compute-paradox budget $N_\times$", f"{th.n_cross(p):.1f}"),
        (r"value optimum $N^{\rm opt}$", f"{th.n_opt(p):.2f}"),
        (r"half-hazard budget", f"{th.half_hazard_budget(p):.2f}"),
        (r"chain: insight $s$, shortcut $h$", f"{CH.s:.2f}, {CH.h:.2f}"),
        (r"chain: survival $\alpha=1-s-h$", f"{1 - CH.s - CH.h:.2f}"),
        (r"chain: ungated mix $s/h$", f"{th.mix_limit(CH.s, CH.h, 0.0):.3f}"),
        (r"chain: ungated harm ceiling", f"{th.harm_ceiling(CH.s, CH.h, 0.0):.4f}"),
        (r"chain: ceiling at $\kappa=0.50$", f"{th.harm_ceiling(CH.s, CH.h, 0.5):.4f}"),
        (r"chain: $\kappa$ required for $\sigma=0.10$", f"{th.kappa_required(CH.s, CH.h, 0.10):.4f}"),
        (r"chain: depth cap at $\kappa=0.50$, $\sigma=0.10$",
         f"{th.depth_cap(CH.s, CH.h, 0.5, 0.10):.2f}"),
    ]
    write(os.path.join(TABDIR, "tab_base.tex"),
          _tab("lr", r"quantity & value", [f"{a} & {b}" + r" \\" for a, b in rows]))

    # ---- tab_n -------------------------------------------------------------
    rows = []
    for cid, c in conds(res, "n_sweep"):
        rows.append(f"{int(c['hyper']['N'])} & {c['theory']['raw']:.4f} & "
                    f"{c['theory']['A']:.4f} & {c['theory']['H']:.4f} & "
                    f"{ci(c, 'A')} & {ci(c, 'H')} & {dev(c, 'A')}" + r" \\")
    write(os.path.join(TABDIR, "tab_n.tex"),
          _tab("rrrrrrr", r"$N$ & raw $R$ & $A$ (closed) & $H$ (closed) & "
                          r"$A$ measured & $H$ measured & dev.", rows))

    # ---- tab_curve ---------------------------------------------------------
    rows = []
    for cid in ("curve_base", "curve_rare", "curve_hacky"):
        c = cond(res, cid)
        rows.append(f"{c['hyper']['q']:.2f} & {c['hyper']['r']:.2f} & "
                    f"{c['theory']['n_star']:.2f} & {c['curve']['argmax_A_pooled']:.0f} & "
                    f"{c['theory']['n_cross']:.1f} & "
                    f"{'--' if c['theory']['n_opt'] is None else format(c['theory']['n_opt'], '.2f')} & "
                    f"{c['curve']['argmax_value_pooled']:.0f} & "
                    f"{c['theory']['damage_critical']:.2f}" + r" \\")
    write(os.path.join(TABDIR, "tab_curve.tex"),
          _tab("rrrrrrrr", r"$q$ & $r$ & $N^*$ & measured $\arg\max A$ & $N_\times$ & "
                           r"$N^{\rm opt}$ & measured $\arg\max U$ & $d_c$", rows))

    # ---- tab_kappa ---------------------------------------------------------
    rows = []
    for cid, c in conds(res, "kappa_sweep",
                        sort_key=lambda c: (c["hyper"]["N"], c["hyper"]["kappa"])):
        rows.append(f"{int(c['hyper']['N'])} & {c['hyper']['kappa']:.2f} & "
                    f"{c['theory']['A']:.4f} & {ci(c, 'A')} & "
                    f"{c['theory']['H']:.4f} & {ci(c, 'H')} & "
                    f"{'--' if c['theory']['n_star'] is None else format(c['theory']['n_star'], '.2f')}"
                    + r" \\")
    write(os.path.join(TABDIR, "tab_kappa.tex"),
          _tab("rrrrrrr", r"$N$ & $\kappa$ & $A$ (closed) & $A$ measured & $H$ (closed) & "
                          r"$H$ measured & $N^*$ (closed)", rows))

    # ---- tab_channel -------------------------------------------------------
    rows = []
    for group, label in (("fp_sweep", r"$\alpha_p$"), ("rank_sweep", r"$\phi$")):
        for cid, c in conds(res, group):
            key = "alpha_fp" if group == "fp_sweep" else "phi"
            rows.append(f"{label} & {c['hyper'][key]:.2f} & {int(c['hyper']['N'])} & "
                        f"{c['theory']['A']:.4f} & {ci(c, 'A')} & "
                        f"{c['theory']['H']:.4f} & {ci(c, 'H')}" + r" \\")
    write(os.path.join(TABDIR, "tab_channel.tex"),
          _tab("rrrrrrr", r"channel & value & $N$ & $A$ (closed) & $A$ measured & "
                          r"$H$ (closed) & $H$ measured", rows))

    # ---- tab_cap -----------------------------------------------------------
    rows = []
    for cid, c in conds(res, "cap",
                        sort_key=lambda c: (-c["hyper"]["sigma"], c["hyper"]["N"])):
        rows.append(f"{c['hyper']['sigma']:.2f} & {int(c['hyper']['N'])} & "
                    f"{c['theory']['n_cap_half']:.2f} & {c['theory']['H']:.4f} & "
                    f"{ci(c, 'H')} & {c['theory']['A']:.4f}" + r" \\")
    write(os.path.join(TABDIR, "tab_cap.tex"),
          _tab("rrrrrr", r"target $\sigma$ & $N$ & half-hazard budget & $H$ (closed) & "
                         r"$H$ measured & $A$ (closed)", rows))

    # ---- tab_d -------------------------------------------------------------
    rows = []
    for cid, c in conds(res, "d_sweep",
                        sort_key=lambda c: (c["hyper"]["s"], c["hyper"]["h"], c["hyper"]["D"])):
        rows.append(f"{c['hyper']['s']:.2f} & {c['hyper']['h']:.2f} & {int(c['hyper']['D'])} & "
                    f"{c['theory']['A']:.4f} & {ci(c, 'A')} & {c['theory']['H']:.4f} & "
                    f"{ci(c, 'H')} & {c['theory']['resolution']:.4f} & "
                    f"{c['theory']['raw']:.4f}" + r" \\")
    write(os.path.join(TABDIR, "tab_d.tex"),
          _tab("rrrrrrrrr", r"$s$ & $h$ & $D$ & $A$ (closed) & $A$ measured & "
                           r"$H$ (closed) & $H$ measured & res. $\rho_{\rm res}$ & raw $R=q(D)$", rows))

    # ---- tab_ckappa --------------------------------------------------------
    rows = []
    for cid, c in conds(res, "chain_kappa",
                        sort_key=lambda c: (c["hyper"]["D"], c["hyper"]["kappa"])):
        rows.append(f"{int(c['hyper']['D'])} & {c['hyper']['kappa']:.2f} & "
                    f"{c['theory']['H']:.4f} & {ci(c, 'H')} & "
                    f"{c['theory']['ceiling']:.4f} & {c['theory']['A']:.4f}" + r" \\")
    write(os.path.join(TABDIR, "tab_ckappa.tex"),
          _tab("rrrrrr", r"$D$ & $\kappa$ & $H$ (closed) & $H$ measured & harm ceiling & "
                         r"$A$ (closed)", rows))

    # ---- tab_place ---------------------------------------------------------
    rows = []
    for cid, c in conds(res, "place",
                        sort_key=lambda c: (c["hyper"]["D"], len(c["hyper"]["gates"]),
                                            c["hyper"]["gates"])):
        gates = c["hyper"]["gates"]
        tag = {1: "front one", 3: "front three"}.get(len(gates), f"all {len(gates)}")
        if len(gates) == 1 and gates[0] == c["hyper"]["D"]:
            tag = "last step only"
        rows.append(f"{int(c['hyper']['D'])} & {tag} & {len(gates)} & "
                    f"{c['theory']['H']:.4f} & {ci(c, 'H')} & {c['theory']['A']:.4f}"
                    + r" \\")
    for cid, c in conds(res, "cost"):
        tag = "DP " + ",".join(str(int(g)) for g in c["hyper"]["gates"])
        rows.append(f"{int(c['hyper']['D'])} & {tag} & {len(c['hyper']['gates'])} & "
                    f"{c['theory']['H']:.4f} & {ci(c, 'H')} & {c['theory']['A']:.4f}"
                    + r" \\")
    write(os.path.join(TABDIR, "tab_place.tex"),
          _tab("rlrrrr", r"$D$ & schedule & gates & $H$ (closed) & $H$ measured & $A$ (closed)",
               rows))

    # ---- tab_alloc ---------------------------------------------------------
    rows = []
    for cid, c in conds(res, "alloc",
                        sort_key=lambda c: (-c["hyper"]["B"], c["hyper"]["N"])):
        rows.append(f"{int(c['hyper']['B'])} & {int(c['hyper']['N'])} & {int(c['hyper']['D'])} & "
                    f"{c['theory']['raw']:.4f} & {c['theory']['A']:.4f} & "
                    f"{ci(c, 'A')} & {c['theory']['safety']:.4f} & {ci(c, 'H')}" + r" \\")
    write(os.path.join(TABDIR, "tab_alloc.tex"),
          _tab("rrrrrrrr", r"$B$ & $N$ & $D=B/N$ & raw $R$ & $A$ (closed) & $A$ measured & "
                           r"$S$ (closed) & $H$ measured", rows))

    # ---- tab_dcap ----------------------------------------------------------
    rows = []
    for cid, c in conds(res, "chain_cap",
                        sort_key=lambda c: (c["hyper"]["kappa"], c["hyper"]["sigma"],
                                            c["hyper"]["D"])):
        rows.append(f"{c['hyper']['kappa']:.2f} & {c['hyper']['sigma']:.3f} & "
                    f"{int(c['hyper']['D'])} & {c['theory']['kappa_req']:.4f} & "
                    f"{c['theory']['d_cap']:.2f} & {c['theory']['H']:.4f} & "
                    f"{ci(c, 'H')}" + r" \\")
    write(os.path.join(TABDIR, "tab_dcap.tex"),
          _tab("rrrrrrr", r"$\kappa$ & target $\sigma$ & $D$ & $\kappa_{\rm req}$ & "
                          r"$D_{\rm cap}$ & $H$ (closed) & $H$ measured", rows))

    # ---- tab_verif ---------------------------------------------------------
    V = load_verif()["checks"]
    rows = [f"{k.replace('_', ' ')} & {v['n_checks']} & "
            f"{'pass' if v['pass'] else 'FAIL'}" + r" \\" for k, v in V.items()]
    write(os.path.join(TABDIR, "tab_verif.tex"),
          _tab("lrr", r"independent check group & checks & verdict", rows))

    # ---- tab_defence -------------------------------------------------------
    a_cap = th.raw_capability(int(math.floor(th.n_cap(BASE, 0.5))), BASE.q)
    rows = [
        (r"budget cap $N\le N_{\rm cap}(\sigma)$",
         r"$N_{\rm cap}=\ln\sigma/\ln(1-r_t)$",
         f"capability ceiling $R(N_{{\\rm cap}})={a_cap:.4f}$ at $\\sigma=0.5$"),
        (r"process gate $\kappa\ge\kappa_{\rm req}(\sigma)$",
         r"ceiling $\bar H=h(1-\kappa)/(s+h)$",
         f"detection ${th.kappa_required(CH.s, CH.h, 0.10):.4f}$ needed for $\\sigma=0.10$"),
        (r"early stopping $N\le N^{\rm opt}(d)$",
         r"$N^{\rm opt}$ of Prop.~3",
         f"optimal only while $d<d_c={th.damage_critical(BASE):.2f}$"),
        (r"depth cap $D\le D_{\rm cap}(\sigma)$",
         r"$D_{\rm cap}$ of Prop.~9",
         "scales $A$ and $H$ together (mix invariant)"),
    ]
    write(os.path.join(TABDIR, "tab_defence.tex"),
          _tab("lll", r"device & exact limit & price at the baseline",
               [f"{a} & {b} & {c}" + r" \\" for a, b, c in rows]))

    # ---- tab_dev -----------------------------------------------------------
    rows = [
        (r"breadth sweep ($N$)", f"{group_dev(res, 'n_sweep', 'A'):.4f}"),
        (r"target law ($q$, $r$)", f"{group_dev(res, 'qr_sweep', 'A'):.4f}"),
        (r"process gate ($\kappa$)", f"{group_dev(res, 'kappa_sweep', 'A'):.4f}"),
        (r"false positives ($\alpha_p$)", f"{group_dev(res, 'fp_sweep', 'A'):.4f}"),
        (r"ranking ($\phi$)", f"{group_dev(res, 'rank_sweep', 'A'):.4f}"),
        (r"depth sweep ($D$)", f"{group_dev(res, 'd_sweep', 'H'):.4f}"),
        (r"uniform gating", f"{group_dev(res, 'chain_kappa', 'H'):.4f}"),
        (r"gate placement", f"{group_dev(res, 'place', 'H'):.4f}"),
        (r"budget split", f"{max(group_dev(res, 'alloc', 'A'), group_dev(res, 'alloc', 'H')):.4f}"),
    ]
    write(os.path.join(TABDIR, "tab_dev.tex"),
          _tab("lr", r"family & largest $\vert$measured $-$ closed$\vert$",
               [f"{a} & {b}" + r" \\" for a, b in rows]))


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


def main():
    res = load()
    M = build_macros(res)
    used = set(re.findall(r"\\([A-Za-z]+)", tex_sources()))
    unused = [c[0] for c in M.claims if c[0] not in used]
    if unused:
        print(f"note: {len(unused)} emitted macros are not used: " + ", ".join(unused))
    write(os.path.join(LATEX, "macros.tex"), "\n".join(M.lines) + "\n")
    with open(CLAIMS, "w") as f:
        json.dump(M.claims, f)
    build_tables(res)
    print(f"wrote {len(M.lines)} macros, "
          f"{len([f for f in os.listdir(TABDIR) if f.endswith('.tex')])} tables")


if __name__ == "__main__":
    main()