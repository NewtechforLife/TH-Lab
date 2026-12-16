"""Number audit for the R3 manuscript.

Four checks, all mechanical:

1. Regeneration.  Re-run build_tables.py and compare every generated table and
   macros.tex with the files in latex/.  A hand-edited number in a table is
   caught here.
2. Claim resolution.  Every macro is traced to the JSON path recorded when it was
   emitted, and the JSON value is re-formatted with the same rule and compared
   with the macro in macros.tex.
3. PDF extraction.  The text of latex/main.pdf is extracted and every macro value
   is searched for in it, which confirms that what the reader sees is what the
   JSON contains.  The same is done for the markdown companion.
4. Control-word typo.  A control word followed directly by a digit
   (``\\ZohRhoHalf0``) is read by TeX as the macro plus the character ``0``, so
   the reader sees a value that no table contains (``0.5170`` instead of
   ``0.0014``).  Check 3 cannot catch this, because the *correct* value of the
   same macro printed somewhere else satisfies the search.  Every ``\\name<digit>``
   in the LaTeX sources is reported, and the glued string is searched for in the
   PDF text.

Usage:  python3 src/check_numbers.py [--json]
Exit code 0 means zero mismatches.
"""

from __future__ import annotations

import json
import os
import re
import sys
from typing import Dict, List, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import build_tables as bt           # noqa: E402

LATEX = os.path.join(ROOT, "latex")
TABDIR = os.path.join(LATEX, "tables")


def read(path: str) -> str:
    with open(path) as f:
        return f.read()


def regenerate() -> List[str]:
    """Re-run the generator and report files whose content changed."""
    targets = [os.path.join(LATEX, "macros.tex")] + [
        os.path.join(TABDIR, n) for n in
        ["tab_params.tex", "tab_theory.tex", "tab_success.tex", "tab_cells.tex",
         "tab_arm.tex", "tab_armabl.tex", "tab_threshold.tex", "tab_audit.tex"]]
    before = {p: read(p) if os.path.exists(p) else None for p in targets}
    bt.main()
    changed = []
    for p in targets:
        after = read(p)
        if before[p] != after:
            changed.append(os.path.relpath(p, ROOT))
    return changed


def parse_macros(text: str) -> Dict[str, str]:
    out = {}
    for m in re.finditer(r"\\newcommand\{\\([A-Za-z]+)\}\{([^{}]*)\}", text):
        out[m.group(1)] = m.group(2)
    return out


def resolve(res: Dict, path: str):
    """Resolve a local JSON path. Returns None for non-numeric provenance tags."""
    parts = path.split("/")
    if parts[0] == "grid" and len(parts) == 6:
        _, strategy, scenario, H, d, key = parts
        for c in res["grid"]:
            if (c["strategy"], c["scenario"], c["H"], c["d"]) == (strategy, scenario, int(H), int(d)):
                return float(c[key])
        raise KeyError(path)
    if parts[0] == "grid" and len(parts) == 4 and parts[3] == "success":
        _, strategy, scenario, _ = parts
        rows = [c for c in res["grid"]
                if c["strategy"] == strategy and c["scenario"] == scenario]
        return 100.0 * sum(c["success"] for c in rows) / len(rows)
    if parts[0] == "grid" and len(parts) == 3:          # grid/<strategy>/success
        _, strategy, _ = parts
        rows = [c for c in res["grid"] if c["strategy"] == strategy]
        per = {}
        for scen in ["static", "moving", "impulse"]:
            ss = [c for c in rows if c["scenario"] == scen]
            per[scen] = 100.0 * sum(c["success"] for c in ss) / len(ss)
        return sum(per.values()) / 3.0
    if parts[0] == "theory" and parts[1] == "critical_period":
        row = res["theory"]["critical_period"][int(parts[2])]
        if len(parts) == 3:
            return float(row["dt_star_s"]) * 1000.0
        key = {"f_star": "f_star_hz", "ratio_star": "ratio_star"}[parts[3]]
        return float(row[key])
    if parts[0] == "theory" and parts[1] == "zoh":
        dt, key = float(parts[2]), parts[3]
        for row in res["theory"]["zoh"]:
            if abs(float(row["dt_ms"]) - dt) < 1e-9:
                return float(row[key])
        raise KeyError(path)
    if parts[0] == "control_rate_substep":
        rows = res["control_rate_substep"]
        if parts[1] == "diverged":
            return float(sum(1 for r in rows if r["diverged"] > 0))
        if parts[1] == "min_rms":
            return float(min(r["rms"] for r in rows))
        if parts[1] == "max_rms":
            return float(max(r["rms"] for r in rows))
        raise KeyError(path)
    if parts[0] == "control_rate" and parts[1] in ("min_rms", "max_rms"):
        rows = [r for r in res["control_rate"] if r["diverged"] == 0]
        fn = min if parts[1] == "min_rms" else max
        return float(fn(r["rms"] for r in rows))
    if parts[0] == "audit":
        return float(res["audit"][parts[1]])
    if parts[0] == "blend_sweep":
        scen, H, d, which, key = parts[1:]
        rows = [x for x in res["blend_sweep"]
                if x["scenario"] == scen and x["H"] == int(H) and x["d"] == int(d)]
        rows.sort(key=lambda x: x["n_blend"])
        row = rows[-1] if which == "last" else [x for x in rows if x["n_blend"] == int(which)][0]
        return float(row[key])
    if parts[0] == "arm":
        strategy, d, key = parts[1:]
        for c in res["arm"]:
            if c["strategy"] == strategy and c["d"] == int(d):
                return float(c[key])
        raise KeyError(path)
    if parts[0] == "arm_grid":
        if len(parts) == 6:
            _, strategy, scenario, H, d, key = parts
            for c in res["arm_grid"]:
                if (c["strategy"], c["scenario"], c["H"], c["d"]) == (strategy, scenario,
                                                                         int(H), int(d)):
                    return float(c[key])
            raise KeyError(path)
        if len(parts) == 4 and parts[3] == "success":        # arm_grid/<st>/<sc>/success
            _, strategy, scenario, _ = parts
            rows = [c for c in res["arm_grid"]
                    if c["strategy"] == strategy and c["scenario"] == scenario]
            return 100.0 * sum(c["success"] for c in rows) / len(rows)
        if len(parts) == 3:                                   # arm_grid/<st>/success
            _, strategy, _ = parts
            per = []
            for scen in ["static", "moving", "impulse"]:
                rows = [c for c in res["arm_grid"]
                        if c["strategy"] == strategy and c["scenario"] == scen]
                per.append(100.0 * sum(c["success"] for c in rows) / len(rows))
            return sum(per) / len(per)
        raise KeyError(path)
    if parts[0] == "arm_audit":
        return float(res["arm_audit"][parts[1]])
    if parts[0] == "arm_diag":
        val = res["arm_diag"][parts[1]]
        if len(parts) == 3 and isinstance(val, list):
            return float(val[int(parts[2])])
        return float(val)
    if parts[0] == "arm_conv":
        n, key = int(parts[1]), parts[2]
        for c in res["arm_conv"]:
            if c["n_sub"] == n:
                return float(c[key])
        raise KeyError(path)
    if parts[0] == "arm_imp_integrator":
        n, d, key = int(parts[1]), int(parts[2]), parts[3]
        rows = [c for c in res["arm_imp_integrator"] if c["n_sub"] == n and c["d"] == d]
        if rows:
            return float(rows[0][key])
        raise KeyError(path)
    if parts[0] == "arm_ablation":
        variant, scenario, which = parts[1], parts[2], parts[3]
        rows = [c for c in res["arm_ablation"]
                if c["variant"] == variant and c["scenario"] == scenario]
        if which == "mean":
            key = parts[4]
            vals = [c[key] for c in rows if c[key] == c[key]]
            return sum(vals) / len(vals)
        stratum, d, key = parts[3], int(parts[4]), parts[5]
        for c in rows:
            if c["strategy"] == stratum and c["d"] == d:
                return float(c[key])
        raise KeyError(path)
    if parts[0] == "arm_blend":
        scen, H, d, which, key = parts[1:]
        rows = [x for x in res["arm_blend"]
                if x["scenario"] == scen and x["H"] == int(H) and x["d"] == int(d)]
        rows.sort(key=lambda x: x["n_blend"])
        row = rows[-1] if which == "last" else [x for x in rows if x["n_blend"] == int(which)][0]
        return float(row[key])
    if parts[0] == "control_rate":
        rows = res["control_rate"]
        if parts[1] == "stable":
            st = [r for r in rows if r["diverged"] == 0]
            if len(parts) == 2:
                return float(max(r["dt_ms"] for r in st))
            sub = [r for r in st if r["dt_ms"] == max(x["dt_ms"] for x in st)
                   and r["strategy"] == "async"]
            return float(sub[0][parts[2]])
        if parts[1] == "unstable":
            return float(min(r["dt_ms"] for r in rows if r["diverged"] > 0))
    if parts[0] == "params":
        return None                                    # non-numeric provenance tag
    raise KeyError(path)


def fmt_like(macro_value: str, x: float) -> str:
    """Re-format a JSON number with the precision used by the macro."""
    if "." in macro_value:
        nd = len(macro_value.split(".")[1])
        return f"{x:.{nd}f}"
    return f"{x:.0f}"


# Control words that legitimately take a literal digit straight after them
# (\ge1, \to0, \cdot2).  A macro that takes an argument is always followed by a
# brace, so any other control word glued to a digit is a name typo.
OPERATORS_BEFORE_DIGIT = {
    "ge", "geq", "le", "leq", "gg", "ll", "ne", "neq", "to", "rightarrow",
    "leftarrow", "Rightarrow", "Leftarrow", "mapsto", "cdot", "cdots", "ldots",
    "dots", "times", "div", "frac", "tfrac", "dfrac", "sqrt", "sim", "simeq",
    "approx", "equiv", "propto", "pm", "mp", "circ", "prime", "ast", "star",
    "in", "notin", "subset", "cup", "cap", "mid", "equiv", "quad", "qquad",
    "hspace", "vspace", "mathrel", "mathrm", "text", "left", "right", "big",
    "Big", "bigg", "Bigg", "sum", "prod", "int", "min", "max", "log", "ln",
    "exp", "sup", "inf", "lim", "arg", "det", "dim", "gcd", "sin", "cos",
    "tan", "delta", "Delta", "alpha", "beta", "gamma", "kappa", "lambda", "mu",
    "nu", "rho", "sigma", "tau", "omega", "Omega", "zeta", "eta", "theta",
    "phi", "psi", "varepsilon", "epsilon", "pi",
}


def check_macro_digit_typos(mac: Dict[str, str]) -> List[Dict[str, str]]:
    """Find ``\\name<digit>`` in every .tex file under latex/.

    A macro that is defined in macros.tex is always reported: TeX renders it as
    the macro value with the digit appended, which is a number nothing else in
    the package contains.  Other control words are reported unless they are math
    operators or letter commands that legitimately precede a digit.
    """
    hits: List[Dict[str, str]] = []
    for dirpath, _dirnames, filenames in os.walk(LATEX):
        for fn in sorted(filenames):
            if not fn.endswith(".tex"):
                continue
            path = os.path.join(dirpath, fn)
            for lineno, line in enumerate(read(path).splitlines(), 1):
                for m in re.finditer(r"\\([A-Za-z]+)([0-9]+)", line):
                    base, digits = m.group(1), m.group(2)
                    if base in mac:
                        kind = "macro defined in macros.tex"
                        glued = mac[base] + digits
                    elif base in OPERATORS_BEFORE_DIGIT:
                        continue
                    else:
                        kind = "unknown control word"
                        glued = ""
                    hits.append({
                        "where": f"{os.path.relpath(path, ROOT)}:{lineno}",
                        "token": m.group(0),
                        "kind": kind,
                        "glued": glued,
                    })
    return hits


def pdf_text() -> str:
    from pypdf import PdfReader
    r = PdfReader(os.path.join(LATEX, "main.pdf"))
    return "\n".join(p.extract_text() for p in r.pages)


def normalize(s: str) -> str:
    return s.replace("\u2212", "-").replace("\u2009", "").replace(" ", "")


def main() -> int:
    as_json = "--json" in sys.argv
    res = json.loads(read(os.path.join(ROOT, "results", "r3_results.json")))
    report: Dict[str, object] = {}

    changed = regenerate()
    report["regenerated_mismatches"] = changed

    mac = parse_macros(read(os.path.join(LATEX, "macros.tex")))
    claims = json.loads(read(os.path.join(ROOT, "results", "macro_claims.json")))
    typo_hits = check_macro_digit_typos(mac)
    unresolved: List[str] = []
    value_mismatch: List[str] = []
    for name, path_ in claims:
        if name not in mac:
            unresolved.append(f"{name} (missing from macros.tex)")
            continue
        if "|" in path_:                     # ratio of two JSON values
            p1, p2 = path_.split("|")
            try:
                v1, v2 = resolve(res, p1), resolve(res, p2)
            except KeyError:
                unresolved.append(f"{name} -> {path_}")
                continue
            if v1 is None or v2 is None:
                continue
            want = fmt_like(mac[name], v1 / v2)
            if abs(float(mac[name]) - float(want)) > 0.051:
                value_mismatch.append(f"{name}: macro {mac[name]} vs json {want}")
            continue
        try:
            x = resolve(res, path_)
        except KeyError:
            unresolved.append(f"{name} -> {path_}")
            continue
        if x is None:
            continue
        want = fmt_like(mac[name], x)
        if want != mac[name]:
            value_mismatch.append(f"{name}: macro {mac[name]} vs json {want} ({path_})")

    report["macro_count"] = len(mac)
    report["claim_count"] = len(claims)
    report["unresolved_claims"] = unresolved
    report["value_mismatches"] = value_mismatch

    txt = normalize(pdf_text())
    missing_pdf = [f"{k}={v}" for k, v in mac.items() if normalize(v) not in txt]

    # A glued control word that also turned up in the PDF text is proof that the
    # wrong number was printed, not merely a suspicious source line.
    for hit in typo_hits:
        if hit["glued"] and normalize(hit["glued"]) in txt:
            hit["printed"] = f"PDF prints {hit['glued']}"
    report["macro_digit_typos"] = [
        f"{h['where']}: {h['token']} ({h['kind']}"
        + (f"; {h['printed']}" if h.get("printed") else "") + ")"
        for h in typo_hits
    ]
    report["macros_missing_from_pdf"] = missing_pdf
    report["pdf_pages"] = pdf_text().count("\n") and len(__import__("pypdf").PdfReader(
        os.path.join(LATEX, "main.pdf")).pages)

    md_path = os.path.join(ROOT, "manuscript_r3.md")
    if os.path.exists(md_path):
        mdtxt = normalize(read(md_path))
        report["macros_missing_from_markdown"] = [f"{k}={v}" for k, v in mac.items()
                                                  if normalize(v) not in mdtxt]

    ok = (not changed and not unresolved and not value_mismatch and not missing_pdf
          and not typo_hits and not report.get("macros_missing_from_markdown"))
    report["verdict"] = "PASS (0 mismatches)" if ok else "FAIL"
    if as_json:
        print(json.dumps(report, indent=1))
    else:
        print(f"regenerated tables/macros changed: {len(changed)}")
        print(f"macros: {len(mac)}, claims: {len(claims)}")
        print(f"unresolved claims: {len(unresolved)}")
        print(f"value mismatches: {len(value_mismatch)}")
        print(f"macros missing from PDF text: {len(missing_pdf)}")
        print(f"macro/control-word + digit typos: {len(typo_hits)}")
        print(f"macros missing from markdown: {len(report.get('macros_missing_from_markdown', []))}")
        for key in ("regenerated_mismatches", "unresolved_claims", "value_mismatches",
                    "macros_missing_from_pdf", "macro_digit_typos",
                    "macros_missing_from_markdown"):
            for item in report.get(key, [])[:10]:
                print(f"  [{key}] {item}")
        print("VERDICT:", report["verdict"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
