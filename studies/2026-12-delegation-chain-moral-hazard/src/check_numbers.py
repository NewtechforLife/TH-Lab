"""Number audit for the delegation-chain manuscript.

Six mechanical checks, all of which must pass:

1. Regeneration.  Re-run build_tables.py and compare every generated table and macros.tex
   with the files in latex/.
2. Claim resolution.  Every macro is traced to the results-JSON spec recorded when it was
   emitted, the spec is re-evaluated and re-formatted, and the result is compared with
   macros.tex.
3. Coverage.  Every macro in macros.tex is referenced in main.tex, and every study macro
   used in main.tex is defined.
4. PDF extraction.  The text of latex/main.pdf is extracted and every macro value is
   searched for in it (normalized for minus signs and thin spaces).
5. Control-word typo.  A control word followed directly by a digit is read by TeX as the
   macro plus the character; every such occurrence is reported, and every generated macro
   name must be letters only.
6. Formula claims.  Every hand-written display formula listed in src/formula_claims.py must
   occur in main.tex and agree numerically with src/theory.py at three parameter points
   (LESSONS L-33).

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
    used = set(re.findall(r"\\([A-Za-z]+)", maintex))
    report["macros_not_used_in_text"] = sorted(k for k in mac if k not in used)
    report["undefined_macro_uses"] = sorted(k for k in used
                                            if k.startswith("Dc") and k not in mac)

    txt, pages = pdf_text()
    txtn = normalize(txt)
    report["macros_missing_from_pdf"] = [f"{k}={v}" for k, v in mac.items()
                                         if normalize(v) not in txtn]
    typo = check_macro_digit_typos(mac)
    report["macro_digit_typos"] = typo
    report["pdf_pages"] = pages
    report["formula_mismatches"] = [f"{lab}: {detail}" for lab, detail in fc.check(maintex)]

    ok = (not report["regenerated_mismatches"] and not unresolved
          and not value_mismatch and not extra
          and not report["macros_not_used_in_text"]
          and not report["undefined_macro_uses"]
          and not report["macros_missing_from_pdf"] and not typo
          and not report["non_alpha_macro_names"]
          and not report["formula_mismatches"])
    report["verdict"] = "PASS (0 mismatches)" if ok else "FAIL"
    if as_json:
        print(json.dumps(report, indent=1))
    else:
        print(f"regenerated tables/macros changed: {len(report['regenerated_mismatches'])}")
        print(f"macros {len(mac)}, claims {len(claims)}, unclaimed {len(extra)}")
        print(f"unresolved claims: {len(unresolved)}")
        print(f"value mismatches: {len(value_mismatch)}")
        print(f"macros not used: {len(report['macros_not_used_in_text'])}")
        print(f"undefined macro uses: {len(report['undefined_macro_uses'])}")
        print(f"macros missing from PDF: {len(report['macros_missing_from_pdf'])}")
        print(f"macro/digit typos: {len(typo)}")
        print(f"formula mismatches: {len(report['formula_mismatches'])}")
        print(f"pdf pages: {pages}")
        for key in ("regenerated_mismatches", "unclaimed_macros", "unresolved_claims",
                    "value_mismatches", "macros_not_used_in_text",
                    "undefined_macro_uses", "macros_missing_from_pdf",
                    "macro_digit_typos", "non_alpha_macro_names", "formula_mismatches"):
            for item in list(report.get(key, []))[:40]:
                print(f"  [{key}] {item}")
        print("VERDICT:", report["verdict"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
