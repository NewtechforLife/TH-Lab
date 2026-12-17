"""Number audit for the AI-control protocol Pareto manuscript (Study 8).

Seven mechanical checks, all of which must pass:

1. Regeneration.  Re-run build_tables.py and compare every generated table and macros.tex
   with the files in latex/.
2. Claim resolution.  Every macro is traced to the results-JSON spec recorded when it was
   emitted, the spec is re-evaluated and re-formatted, and the result is compared with
   macros.tex.
3. Coverage.  Every study macro used in main.tex or in a generated table is defined, and
   every emitted macro is reported when the manuscript does not use it (a warning, not a
   failure: audit M-8 showed that deleting unused macros made "zero unused" trivially
   true).
4. PDF extraction.  The text of latex/main.pdf is extracted and the value of every
   *used* macro is searched for in it (normalized for minus signs and thin spaces).
5. Control-word typo.  A control word followed directly by a digit is read by TeX as the
   macro plus the character; every such occurrence is reported, and every generated macro
   name must be letters only.
6. Formula claims.  Every hand-written display formula listed in src/formula_claims.py must
   occur in main.tex and agree numerically with src/theory.py at three parameter points
   (LESSONS L-33).
7. Prose numbers.  After stripping math, comments and macro arguments, every numeric
   literal left in the running text of latex/main.tex must equal the value of some emitted
   macro (or be a declared structural constant); numbers that only appear as a literal are
   unaudited and fail the check (audit M-8).

   SCOPE (audit N-13): this scanner covers the running text of latex/main.tex only. Numbers
   inside math mode, one-digit literals and section/item markers are skipped by design,
   and the generated tables (latex/tables/*.tex) are not prose-scanned at all: they are
   audited by check 1 (regeneration from the results JSON) and by the macro-claim map.
   "0 unaudited prose numbers" therefore means "no unaudited numeric literal in the
   main.tex prose", not a claim about every number printed in the PDF.

Usage: python3 src/check_numbers.py [--json]
Exit code 0 means zero mismatches.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import sys
from typing import Dict, List

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import build_tables as bt          # noqa: E402
import formula_claims as fc        # noqa: E402

LATEX = os.path.join(ROOT, "latex")
TABDIR = os.path.join(LATEX, "tables")

OPERATORS_BEFORE_DIGIT = {
    "ge", "geq", "le", "leq", "gg", "ll", "ne", "neq", "to", "rightarrow",
    "leftarrow", "Rightarrow", "Leftarrow", "mapsto", "cdot", "cdots", "ldots",
    "dots", "times", "div", "frac", "tfrac", "dfrac", "sqrt", "sim", "simeq",
    "approx", "equiv", "propto", "pm", "mp", "circ", "prime", "ast", "star",
    "in", "notin", "subset", "cup", "cap", "mid", "quad", "qquad",
    "hspace", "vspace", "mathrel", "mathrm", "text", "left", "right", "big",
    "Big", "bigg", "Bigg", "sum", "prod", "int", "min", "max", "log", "ln",
    "exp", "sup", "inf", "lim", "arg", "det", "dim", "gcd", "sin", "cos",
    "tan", "delta", "Delta", "alpha", "beta", "gamma", "kappa", "lambda", "mu",
    "nu", "rho", "sigma", "tau", "omega", "Omega", "zeta", "eta", "theta",
    "phi", "psi", "varphi", "varepsilon", "epsilon", "pi", "Pi", "downarrow",
    "ref", "eqref", "label", "cite", "citep", "citet", "begin", "end", "item",
    "par", "section", "subsection", "paragraph", "textbf", "emph", "texttt",
    "input", "caption", "rule", "tiny", "small", "large", "footnotesize",
    "Pr", "Prob", "E", "logit", "lfloor", "rfloor", "ell",
}


def read(path: str) -> str:
    with open(path) as f:
        return f.read()


def regenerate() -> List[str]:
    targets = [os.path.join(LATEX, "macros.tex")] + [
        os.path.join(TABDIR, n) for n in sorted(os.listdir(TABDIR)) if n.endswith(".tex")]
    before = {p: read(p) if os.path.exists(p) else None for p in targets}
    with contextlib.redirect_stdout(io.StringIO()):
        bt.main()
    return [os.path.relpath(p, ROOT) for p in targets if before.get(p) != read(p)]


def parse_macros(text: str) -> Dict[str, str]:
    return {m.group(1): m.group(2)
            for m in re.finditer(r"\\newcommand\{\\([A-Za-z]+)\}\{([^{}]*)\}", text)}


def check_macro_digit_typos(mac: Dict[str, str]) -> List[str]:
    hits: List[str] = []
    for dirpath, _dns, filenames in os.walk(LATEX):
        for fn in sorted(filenames):
            if not fn.endswith(".tex"):
                continue
            path = os.path.join(dirpath, fn)
            for lineno, line in enumerate(read(path).splitlines(), 1):
                for m in re.finditer(r"\\([A-Za-z]+)([0-9]+)", line):
                    base = m.group(1)
                    if base in mac:
                        hits.append(f"{os.path.relpath(path, ROOT)}:{lineno}: "
                                    f"{m.group(0)} (macro + digit)")
                    elif base not in OPERATORS_BEFORE_DIGIT:
                        hits.append(f"{os.path.relpath(path, ROOT)}:{lineno}: "
                                    f"{m.group(0)} (unknown control word + digit)")
    return hits


def pdf_text() -> str:
    import pymupdf
    doc = pymupdf.open(os.path.join(LATEX, "main.pdf"))
    txt = "\n".join(page.get_text() for page in doc)
    pages = doc.page_count
    doc.close()
    return txt, pages


# ---------------------------------------------------------------------------
# check 7: numbers typed straight into the prose
# ---------------------------------------------------------------------------
# Structural constants that are set outside the results (LaTeX or study design) and
# are therefore deliberately not macros.  Every entry needs a reason.
PROSE_ALLOWED = {
    # none: the grid sizes and the training length are macros (AcThrGridN,
    # AcAtkGridN, AcTrainEpisodes); list markers "(1)"-"(7)" are filtered below.
}


def prose_numbers(maintex: str) -> List[str]:
    """Numeric literals left in the running text of main.tex (outside math)."""
    lines = maintex.splitlines()
    # drop the preamble
    body_start = next((i for i, l in enumerate(lines) if l.startswith("\\begin{document}")), 0)
    hits: List[str] = []
    inside_env = False
    for lineno, line in enumerate(lines, 1):
        if lineno <= body_start:
            continue
        code = line.split("%")[0]
        if re.search(r"\\begin\{(equation|align|gather|eqnarray)\*?\}", code):
            inside_env = True
        if inside_env:
            if re.search(r"\\end\{(equation|align|gather|eqnarray)\*?\}", code):
                inside_env = False
            continue
        if "\\[" in code:
            inside_env = True
        if inside_env:
            if "\\]" in code:
                inside_env = False
            continue
        # remove inline math and the arguments of reference-like macros
        code = re.sub(r"\$[^$]*\$", " ", code)
        code = re.sub(r"\\(ref|eqref|label|cite[pt]?|input|includegraphics|bibliography\w*)"
                      r"\s*(\[[^\]]*\])?\{[^}]*\}", " ", code)
        code = re.sub(r"\\begin\{[^}]*\}(\[[^\]]*\])?", " ", code)
        code = re.sub(r"\\end\{[^}]*\}", " ", code)
        for m in re.finditer(r"(?<![\w.$\\])\d[\d,]*(?:\.\d+)?", code):
            lit = m.group(0)
            before = code[max(0, m.start() - 1):m.start()]
            after = code[m.end():m.end() + 1]
            if before == "(" and after == ")" and len(lit) == 1:
                continue                      # enumerated item marker "(3)"
            if len(lit) == 1:
                continue                      # structural single digit (section, item)
            ctx = code[max(0, m.start() - 40):m.end() + 30].strip()
            hits.append(f"line {lineno}: {lit} | ...{ctx}...")
    return hits


def normalize(s: str) -> str:
    return (s.replace("\u2212", "-").replace("\u2009", "").replace("\u00a0", "")
            .replace("\u2013", "-").replace(" ", "").replace("\n", ""))


def main() -> int:
    as_json = "--json" in sys.argv
    res = json.loads(read(bt.RESULTS))
    report: Dict[str, object] = {}

    report["regenerated_mismatches"] = regenerate()

    mac = parse_macros(read(os.path.join(LATEX, "macros.tex")))
    claims = json.loads(read(bt.CLAIMS))
    unresolved, value_mismatch = [], []
    for name, spec, fmt in claims:
        if name not in mac:
            unresolved.append(f"{name} (missing from macros.tex)")
            continue
        try:
            v = bt.resolve_spec(res, spec)
        except Exception as e:                                  # noqa: BLE001
            unresolved.append(f"{name} -> {spec} ({e!r})")
            continue
        want = bt.fmt_val(v, fmt)
        if mac[name] != want:
            value_mismatch.append(f"{name}: macro {mac[name]} vs json {want} ({spec})")
    extra = sorted(set(mac) - {c[0] for c in claims})
    report["macro_count"] = len(mac)
    report["claim_count"] = len(claims)
    report["unclaimed_macros"] = extra
    report["unresolved_claims"] = unresolved
    report["value_mismatches"] = value_mismatch
    report["non_alpha_macro_names"] = sorted(k for k in mac if not k.isalpha())

    maintex = read(os.path.join(LATEX, "main.tex"))
    alltex = bt.tex_sources()
    used = set(re.findall(r"\\([A-Za-z]+)", alltex))
    report["unused_macros"] = sorted(k for k in mac if k not in used)   # warning only
    report["undefined_macro_uses"] = sorted(k for k in used
                                            if k.startswith("Ac") and k not in mac)

    txt, pages = pdf_text()
    txtn = normalize(txt)
    report["macros_missing_from_pdf"] = [f"{k}={v}" for k, v in mac.items()
                                         if k in used and normalize(v) not in txtn]
    # prose numbers: each literal must coincide with an emitted macro value
    values = {normalize(v) for v in mac.values()}
    values |= {k for k in PROSE_ALLOWED}
    prose = []
    for hit in prose_numbers(maintex):
        lit = hit.split(": ", 1)[1].split(" | ")[0]
        if normalize(lit) in values:
            continue
        prose.append(hit)
    report["prose_number_mismatches"] = prose
    report["prose_number_scope"] = ("latex/main.tex running text only: math-mode numbers, "
                                    "one-digit literals and the generated tables are not "
                                    "prose-scanned (tables are audited by regeneration)")
    typo = check_macro_digit_typos(mac)
    report["macro_digit_typos"] = typo
    report["pdf_pages"] = pages
    report["formula_mismatches"] = [f"{lab}: {detail}" for lab, detail in fc.check(maintex)]

    ok = (not report["regenerated_mismatches"] and not unresolved
          and not value_mismatch and not extra
          and not report["undefined_macro_uses"]
          and not report["macros_missing_from_pdf"] and not typo
          and not report["non_alpha_macro_names"]
          and not report["prose_number_mismatches"]
          and not report["formula_mismatches"])
    report["verdict"] = "PASS (0 mismatches)" if ok else "FAIL"
    if as_json:
        print(json.dumps(report, indent=1))
    else:
        print(f"regenerated tables/macros changed: {len(report['regenerated_mismatches'])}")
        print(f"macros {len(mac)}, claims {len(claims)}, unclaimed {len(extra)}")
        print(f"unresolved claims: {len(unresolved)}")
        print(f"value mismatches: {len(value_mismatch)}")
        print(f"macros not used (warning): {len(report['unused_macros'])}")
        print(f"undefined macro uses: {len(report['undefined_macro_uses'])}")
        print(f"macros missing from PDF: {len(report['macros_missing_from_pdf'])}")
        print(f"macro/digit typos: {len(typo)}")
        print(f"prose number mismatches: {len(report['prose_number_mismatches'])}")
        print(f"formula mismatches: {len(report['formula_mismatches'])}")
        print(f"pdf pages: {pages}")
        for key in ("regenerated_mismatches", "unclaimed_macros", "unresolved_claims",
                    "value_mismatches", "undefined_macro_uses",
                    "macros_missing_from_pdf", "macro_digit_typos",
                    "non_alpha_macro_names", "prose_number_mismatches",
                    "formula_mismatches"):
            for item in list(report.get(key, []))[:40]:
                print(f"  [{key}] {item}")
        print("VERDICT:", report["verdict"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
