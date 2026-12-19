"""Number audit for the cascading-failure / circuit-breaker manuscript (Study 18).

Nine mechanical checks, all of which must pass:

1. Regeneration.  Re-run build_tables.py and make_figures.py and compare macros.tex, every
   generated table and every figure (figures/ and latex/figures/) with the stored files.
2. Claim resolution.  Every macro is traced to its spec, re-evaluated and re-formatted.
3. Coverage.  Every emitted macro carries a claim; unused macros are reported as failures
   (they are never silently dropped: LESSONS L-50).
4. PDF extraction.  Every *used* macro's value must appear in the text of latex/main.pdf.
5. Control-word typo.  A control word followed directly by a digit is read by TeX as the
   macro plus the character; every such occurrence fails.
6. Formula claims.  Every hand-written display formula listed in src/formula_claims.py must
   occur in main.tex and agree numerically with src/theory.py.
7. Prose numbers.  After stripping math, comments and macro arguments, every numeric literal
   left in the running text must equal the value of some emitted macro.
8. Bibliography gate.  The stored results/bib_verification.json must have been produced from
   the current latex/refs.bib and latex/main.tex (content hashes) and be reproducible now.
9. Part provenance.  Every results/parts/*.json must record the code hash, condition hash
   and payload hash (part_sha256) of the run that produced it, and the merged JSON must
   carry the current code hash.  A part produced before a code change, a condition change
   or a post-hoc edit of its measurements fails here instead of being averaged into the
   manuscript (LESSONS L-81, L-99).

Usage: python3 src/check_numbers.py [--json] [--skip-bib-live]
Exit code 0 means zero mismatches.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import re
import subprocess
import sys
from typing import Dict, List

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import build_tables as bt          # noqa: E402
import experiments as ex           # noqa: E402
import formula_claims as fc        # noqa: E402
import verify_bib as vb            # noqa: E402

LATEX = os.path.join(ROOT, "latex")
TABDIR = os.path.join(LATEX, "tables")
MACRO_PREFIX = "Cas"

OPERATORS_BEFORE_DIGIT = {
    "ge", "geq", "le", "leq", "gg", "ll", "ne", "neq", "to", "rightarrow", "leftarrow",
    "Rightarrow", "Leftarrow", "mapsto", "cdot", "cdots", "ldots", "dots", "times", "div",
    "frac", "tfrac", "dfrac", "sqrt", "sim", "simeq", "approx", "equiv", "propto", "pm",
    "mp", "circ", "prime", "ast", "star", "in", "notin", "subset", "cup", "cap", "mid",
    "quad", "qquad", "hspace", "vspace", "mathrm", "text", "left", "right", "big", "Big",
    "bigg", "Bigg", "sum", "prod", "int", "min", "max", "log", "ln", "exp", "sup", "inf",
    "lim", "arg", "det", "dim", "gcd", "sin", "cos", "tan", "delta", "Delta", "alpha",
    "beta", "gamma", "kappa", "lambda", "mu", "nu", "rho", "sigma", "tau", "omega", "Omega",
    "zeta", "eta", "theta", "phi", "psi", "varphi", "varepsilon", "epsilon", "pi", "Pi",
    "downarrow", "ref", "eqref", "label", "cite", "citep", "citet", "begin", "end", "item",
    "par", "section", "subsection", "paragraph", "textbf", "emph", "texttt", "input",
    "includegraphics", "caption", "rule", "tiny", "small", "large", "footnotesize", "Pr",
    "Prob", "E", "logit", "lfloor", "rfloor", "ell", "mathbf", "mathcal", "boldsymbol",
    "hat", "bar", "tilde", "newtheorem", "theoremstyle", "documentclass", "usepackage",
    "title", "author", "date", "maketitle", "bibliographystyle", "bibliography", "appendix",
    "centering", "toprule", "midrule", "bottomrule", "hline", "multicolumn", "smallskip",
    "medskip", "bigskip", "noindent", "vfill", "hfill", "binom", "dbinom", "tbinom",
    "textwidth", "displaystyle", "Lambda", "Phi", "Bin", "phantom", "lefteqn", "cline",
    "array", "tabular", "framebox", "fbox", "colorbox", "boxed", "align", "textstyle",
}


def read(path: str) -> str:
    with open(path) as f:
        return f.read()


def regenerate() -> List[str]:
    targets = [os.path.join(LATEX, "macros.tex")] + [
        os.path.join(TABDIR, n) for n in sorted(os.listdir(TABDIR)) if n.endswith(".tex")]
    fig_targets = ([os.path.join(ROOT, "figures", n) for n in bt.FIG_NAMES]
                   + [os.path.join(LATEX, "figures", n) for n in bt.FIG_NAMES])
    all_targets = targets + fig_targets

    def blob(p: str):
        return open(p, "rb").read() if os.path.exists(p) else None

    before = {p: blob(p) for p in all_targets}
    with contextlib.redirect_stdout(io.StringIO()):
        bt.main()
        import make_figures as mf
        mf.main()
    return [os.path.relpath(p, ROOT) for p in all_targets if before.get(p) != blob(p)]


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
                        hits.append("%s:%d: %s (macro + digit)" % (
                            os.path.relpath(path, ROOT), lineno, m.group(0)))
                    elif base not in OPERATORS_BEFORE_DIGIT:
                        hits.append("%s:%d: %s (unknown control word + digit)" % (
                            os.path.relpath(path, ROOT), lineno, m.group(0)))
    return hits


def pdf_text() -> tuple:
    import pymupdf
    doc = pymupdf.open(os.path.join(LATEX, "main.pdf"))
    txt = "\n".join(page.get_text() for page in doc)
    pages = doc.page_count
    doc.close()
    return txt, pages


def prose_numbers(maintex: str) -> List[str]:
    lines = maintex.splitlines()
    body_start = next((i for i, l in enumerate(lines) if l.startswith("\\begin{document}")), 0)
    hits: List[str] = []
    inside_env = False
    for lineno, line in enumerate(lines, 1):
        if lineno <= body_start:
            continue
        code = line.split("%")[0]
        if re.search(r"\\begin\{(equation|align|gather|eqnarray|table|figure|verbatim)\*?\}",
                     code):
            inside_env = True
        if inside_env:
            if re.search(r"\\end\{(equation|align|gather|eqnarray|table|figure|verbatim)\*?\}",
                         code):
                inside_env = False
            continue
        if "\\[" in code:
            inside_env = True
        if inside_env:
            if "\\]" in code:
                inside_env = False
            continue
        code = re.sub(r"\$[^$]*\$", " ", code)
        code = re.sub(r"\\\((?:[^\\]|\\.)*?\\\)", " ", code)
        code = re.sub(r"\\(ref|eqref|label|cite[pt]?|input|includegraphics|bibliography\w*)"
                      r"\s*(\[[^\]]*\])?\{[^}]*\}", " ", code)
        code = re.sub(r"\\begin\{[^}]*\}(\s*\[[^\]]*\])?", " ", code)
        code = re.sub(r"\\end\{[^}]*\}", " ", code)
        for m in re.finditer(r"(?<![\w.$\\])\d[\d,]*(?:\.\d+)?", code):
            lit = m.group(0)
            before = code[max(0, m.start() - 1):m.start()]
            after = code[m.end():m.end() + 1]
            if before == "(" and after == ")" and len(lit) == 1:
                continue
            if len(lit) == 1:
                continue
            ctx = code[max(0, m.start() - 40):m.end() + 30].strip()
            hits.append("line %d: %s | ...%s..." % (lineno, lit, ctx))
    return hits


def normalize(s: str) -> str:
    return (s.replace("\u2212", "-").replace("\u2009", "").replace("\u00a0", "")
            .replace("\u2013", "-").replace(" ", "").replace("\n", ""))


def bib_gate(live: bool) -> Dict[str, object]:
    """Bibliography gate (LESSONS L-75): re-run the verifier, then bind the record to the
    current inputs by content hash, not by timestamp."""
    out: Dict[str, object] = {"problems": [], "live_check": "skipped"}
    rec_path = bt.BIBV
    if not os.path.exists(rec_path):
        out["problems"] = ["results/bib_verification.json missing — run src/verify_bib.py"]
        return out
    if live:
        pr = subprocess.run([sys.executable, os.path.join(ROOT, "src", "verify_bib.py")],
                            capture_output=True, text=True, timeout=1500)
        out["live_check"] = "exit %d" % pr.returncode
        if pr.returncode != 0:
            tail = (pr.stdout or "")[-400:] + (pr.stderr or "")[-400:]
            out["problems"].append("src/verify_bib.py re-run did not pass: " + tail.strip())
    rec = json.loads(read(rec_path))
    problems: List[str] = list(out["problems"])
    sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()      # noqa: E731
    inputs = rec.get("inputs") or {}
    for key, path in (("refs_bib_sha256", vb.BIB), ("main_tex_sha256", vb.MAINTEX)):
        if inputs.get(key) != sha(path):
            problems.append("bibliography record is stale: %s does not match %s" %
                            (key, os.path.basename(path)))
    cited = sorted(vb.cited_keys())
    bib = vb.parse_bib(vb.BIB)
    if rec.get("verdict") != "PASS":
        problems.append("bibliography record verdict is %r" % rec.get("verdict"))
    if rec.get("n_entries") != len(bib):
        problems.append("record has %r entries, refs.bib has %d" % (rec.get("n_entries"), len(bib)))
    if rec.get("n_cited") != len(cited):
        problems.append("record reports %r cited keys, main.tex cites %d" %
                        (rec.get("n_cited"), len(cited)))
    if rec.get("uncited_entries"):
        problems.append("entries never cited: " + ", ".join(rec["uncited_entries"]))
    if sorted(rec.get("cited_keys") or []) != cited:
        problems.append("record's cited-key list differs from the current main.tex")
    out["problems"] = problems
    out["n_entries"] = rec.get("n_entries")
    out["n_cited"] = rec.get("n_cited")
    out["verdict"] = rec.get("verdict")
    return out


def main() -> int:
    as_json = "--json" in sys.argv
    res = json.loads(read(bt.RESULTS))
    report: Dict[str, object] = {}
    report["bibliography"] = bib_gate(live="--skip-bib-live" not in sys.argv)
    report["part_provenance"] = ex.provenance_problems()
    if res["meta"].get("code_sha256") != ex.code_sha256():
        report["part_provenance"].append(
            "results/cascade_results.json was merged by different code (re-run --force and --merge)")
    report["regenerated_mismatches"] = regenerate()

    mac = parse_macros(read(os.path.join(LATEX, "macros.tex")))
    claims = json.loads(read(bt.CLAIMS))
    verif = json.loads(read(bt.VERIF))
    bib = json.loads(read(bt.BIBV)) if os.path.exists(bt.BIBV) else {}
    unresolved, value_mismatch = [], []
    for name, spec, fmt in claims:
        if name not in mac:
            unresolved.append("%s (missing from macros.tex)" % name)
            continue
        try:
            if spec.startswith("param:"):
                v = getattr(bt.P, spec.split("param:", 1)[1])
            else:
                v = bt.resolve_key(res, verif, bib, spec)
        except Exception as e:                                  # noqa: BLE001
            unresolved.append("%s -> %s (%r)" % (name, spec, e))
            continue
        want = bt.fmt_val(v, fmt)
        if mac[name] != want:
            value_mismatch.append("%s: macro %s vs json %s (%s)" % (name, mac[name], want, spec))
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
    report["unused_macros"] = sorted(k for k in mac if k not in used)
    report["undefined_macro_uses"] = sorted(
        k for k in used if k.startswith(MACRO_PREFIX) and k not in mac)

    txt, pages = pdf_text()
    txtn = normalize(txt)
    report["macros_missing_from_pdf"] = [k + "=" + v for k, v in mac.items()
                                         if k in used and normalize(v) not in txtn]
    values = {normalize(v) for v in mac.values()}
    prose = []
    for hit in prose_numbers(maintex):
        lit = hit.split(": ", 1)[1].split(" | ")[0]
        if normalize(lit) in values:
            continue
        prose.append(hit)
    report["prose_number_mismatches"] = prose
    report["prose_number_scope"] = ("latex/main.tex running text only: math-mode numbers, "
                                    "one-digit literals, tables, figures and verbatim are not "
                                    "prose-scanned (generated tables are audited by regeneration)")
    typo = check_macro_digit_typos(mac)
    report["macro_digit_typos"] = typo
    report["pdf_pages"] = pages
    report["formula_status"] = fc.status(maintex)

    ok = (not report["regenerated_mismatches"] and not unresolved
          and not value_mismatch and not extra
          and not report["unused_macros"]
          and not report["undefined_macro_uses"]
          and not report["macros_missing_from_pdf"] and not typo
          and not report["non_alpha_macro_names"]
          and not report["prose_number_mismatches"]
          and report["formula_status"]["n_fail"] == 0
          and not report["bibliography"]["problems"]
          and not report["part_provenance"])
    report["verdict"] = "PASS (0 mismatches)" if ok else "FAIL"
    if as_json:
        print(json.dumps(report, indent=1))
    else:
        print("regenerated tables/macros/figures changed: %d" % len(report["regenerated_mismatches"]))
        print("macros %d, claims %d, unclaimed %d" % (len(mac), len(claims), len(extra)))
        print("unresolved claims: %d" % len(unresolved))
        print("value mismatches: %d" % len(value_mismatch))
        print("macros not used: %d" % len(report["unused_macros"]))
        print("undefined macro uses: %d" % len(report["undefined_macro_uses"]))
        print("macros missing from PDF: %d" % len(report["macros_missing_from_pdf"]))
        print("macro/digit typos: %d" % len(typo))
        print("prose number mismatches: %d" % len(report["prose_number_mismatches"]))
        print("formula claims: %d checked, %d failed" % (
            report["formula_status"]["n_claims"], report["formula_status"]["n_fail"]))
        bibd = report["bibliography"]
        print("part provenance: %d problem(s)" % len(report["part_provenance"]))
        for item in report["part_provenance"][:40]:
            print("  [provenance] %s" % item)
        print("bibliography: %s, %s entries / %s cited, live re-run %s, problems %d" % (
            bibd.get("verdict"), bibd.get("n_entries"), bibd.get("n_cited"),
            bibd.get("live_check"), len(bibd["problems"])))
        for item in bibd["problems"]:
            print("  [bibliography] %s" % item)
        print("pdf pages: %d" % pages)
        for key in ("regenerated_mismatches", "unclaimed_macros", "unresolved_claims",
                    "value_mismatches", "unused_macros", "undefined_macro_uses",
                    "macros_missing_from_pdf", "macro_digit_typos", "non_alpha_macro_names",
                    "prose_number_mismatches"):
            for item in list(report.get(key, []))[:60]:
                print("  [%s] %s" % (key, item))
        for f in report["formula_status"]["fails"]:
            print("  [formula] %s: %s" % (f["label"], f["detail"]))
        print("VERDICT:", report["verdict"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
