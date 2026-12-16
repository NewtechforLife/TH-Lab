#!/usr/bin/env python3
"""Integrated quality gate for TH-Lab — run before every commit or push.

Checks (in order):
  1. every study test suite under studies/**/tests passes with pytest;
  2. knowledge/RESEARCH_INDEX.json matches the schema and all its paths exist;
  3. knowledge/LESSONS_LEARNED.md and AGENTS.md / METHODS_AND_TOOLS.md exist and are filled;
  4. docs/validate_site.py --strict passes with 0 errors and 0 warnings;
  5. personal-data and internal-path scan (text files, PDF text, ZIP entries) = 0 hits.

Usage:
    python3 platform/audit_repo.py [--skip-tests] [--json]

Exit code 0 means PASS. Any error exits 1.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "node_modules"}
TEXT_EXTS = {
    ".md", ".markdown", ".txt", ".rst", ".py", ".json", ".jsonl", ".tex", ".bib", ".sty",
    ".cls", ".html", ".htm", ".css", ".js", ".xml", ".yml", ".yaml", ".toml", ".cfg",
    ".ini", ".sh", ".csv", ".tsv", ".svg", ".gitignore", ".nojekyll",
}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
LESSON_RE = re.compile(r"^###\s+L-\d+\b", re.M)

PRIVACY_PATTERNS = [
    ("absolute workspace path", re.compile(r"[/]workspace(?:/|\b)")),
    ("absolute Users path", re.compile(r"[/]Users/")),
    ("absolute home path", re.compile(r"[/]home/")),
    ("Windows user path", re.compile(r"C:.{0,2}Users")),
    ("personal email", re.compile(r"@(?:gmail|naver)[.]com", re.IGNORECASE)),
    ("Korean phone number", re.compile(r"010-\d{4}-\d{4}")),
]

STATUS_VALUES = {"measured", "cpu_validated_gpu_not_run", "design_only", "draft"}
GRADES = {"A", "B", "estimate", "interpretation", "해석", "미확인", "unverified"}
REQUIRED_STUDY_KEYS = (
    "id", "study_group", "title", "question", "folder", "landing_page", "pdf", "package",
    "status", "key_numbers", "limitations", "validation", "open_gaps", "artefacts", "updated",
)


def _iter_files(root: Path):
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in sorted(fns):
            yield Path(dp) / fn


def find_test_dirs(root: Path) -> list[Path]:
    """Every component folder that owns a tests/ directory with pytest files."""
    studies = root / "studies"
    out: list[Path] = []
    root_tests = root / "tests"
    if root_tests.is_dir() and (any(root_tests.rglob("test_*.py")) or any(root_tests.rglob("*_test.py"))):
        out.append(root)
    if not studies.exists():
        return out
    for tdir in sorted(p for p in studies.rglob("tests") if p.is_dir()):
        if any(tdir.rglob("test_*.py")) or any(tdir.rglob("*_test.py")):
            out.append(tdir.parent)
    return out


def run_study_tests(root: Path, timeout: int = 600) -> dict:
    suites = []
    errors: list[str] = []
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    for comp in find_test_dirs(root):
        rel = comp.relative_to(root).as_posix()
        t0 = time.time()
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"],
                cwd=str(comp), capture_output=True, text=True, timeout=timeout, env=env,
            )
            lines = [ln for ln in proc.stdout.strip().splitlines() if ln.strip()]
            summary = lines[-1] if lines else ""
            ok = proc.returncode == 0
            suites.append({"suite": rel, "ok": ok, "summary": summary,
                           "seconds": round(time.time() - t0, 1)})
            if not ok:
                tail = "\n".join(lines[-15:]) or proc.stderr[-800:]
                errors.append(f"pytest failed in {rel}:\n{tail}")
        except subprocess.TimeoutExpired:
            suites.append({"suite": rel, "ok": False, "summary": "TIMEOUT",
                           "seconds": round(time.time() - t0, 1)})
            errors.append(f"pytest timed out in {rel} after {timeout}s")
    if not suites:
        errors.append("no study test directories found under studies/**/tests")
    return {"suites": suites, "errors": errors}


def validate_research_index(root: Path) -> list[str]:
    errors: list[str] = []
    path = root / "knowledge" / "RESEARCH_INDEX.json"
    if not path.is_file():
        return [f"missing {path}"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"RESEARCH_INDEX.json is not valid JSON: {exc}"]
    if not isinstance(data, dict):
        return ["RESEARCH_INDEX.json top level must be an object"]

    for key in ("schema_version", "updated", "repository", "site", "author", "reading_order", "studies"):
        if key not in data:
            errors.append(f"RESEARCH_INDEX.json: missing top-level key '{key}'")
    if not isinstance(data.get("updated", ""), str) or not DATE_RE.match(data.get("updated", "")):
        errors.append("RESEARCH_INDEX.json: 'updated' must be YYYY-MM-DD")
    for rel in data.get("reading_order", []):
        if not (root / rel).exists():
            errors.append(f"RESEARCH_INDEX.json: reading_order path missing: {rel}")

    studies = data.get("studies")
    if not isinstance(studies, list) or len(studies) < 4:
        errors.append("RESEARCH_INDEX.json: 'studies' must be a list of at least 4 artefacts")
        return errors
    ids = set()
    for i, st in enumerate(studies):
        tag = st.get("id", f"#{i}") if isinstance(st, dict) else f"#{i}"
        if not isinstance(st, dict):
            errors.append(f"RESEARCH_INDEX.json: study {tag} is not an object")
            continue
        for key in REQUIRED_STUDY_KEYS:
            if key not in st:
                errors.append(f"RESEARCH_INDEX.json[{tag}]: missing key '{key}'")
        if tag in ids:
            errors.append(f"RESEARCH_INDEX.json: duplicate id '{tag}'")
        ids.add(tag)
        if st.get("status") not in STATUS_VALUES:
            errors.append(f"RESEARCH_INDEX.json[{tag}]: invalid status {st.get('status')!r}")
        if not str(st.get("question", "")).strip():
            errors.append(f"RESEARCH_INDEX.json[{tag}]: empty question")
        if not isinstance(st.get("updated", ""), str) or not DATE_RE.match(st.get("updated", "")):
            errors.append(f"RESEARCH_INDEX.json[{tag}]: 'updated' must be YYYY-MM-DD")
        # key numbers
        kn = st.get("key_numbers")
        if not isinstance(kn, list) or not kn:
            errors.append(f"RESEARCH_INDEX.json[{tag}]: key_numbers must be a non-empty list")
        else:
            for k in kn:
                if not isinstance(k, dict) or not str(k.get("label", "")).strip() or not str(k.get("value", "")).strip():
                    errors.append(f"RESEARCH_INDEX.json[{tag}]: each key_number needs label and value")
                elif k.get("grade") not in GRADES:
                    errors.append(f"RESEARCH_INDEX.json[{tag}]: invalid grade {k.get('grade')!r}")
        for key in ("limitations", "open_gaps"):
            val = st.get(key)
            if not isinstance(val, list) or not val or not all(isinstance(x, str) and x.strip() for x in val):
                errors.append(f"RESEARCH_INDEX.json[{tag}]: '{key}' must be a non-empty list of strings")
        val = st.get("validation")
        if not isinstance(val, dict):
            errors.append(f"RESEARCH_INDEX.json[{tag}]: 'validation' must be an object")
        else:
            for sub in ("measured", "not_run", "estimate"):
                lst = val.get(sub)
                if not isinstance(lst, list) or not all(isinstance(x, str) for x in lst):
                    errors.append(f"RESEARCH_INDEX.json[{tag}]: validation.{sub} must be a list of strings")
            if not val.get("measured"):
                errors.append(f"RESEARCH_INDEX.json[{tag}]: validation.measured is empty")
        # paths
        for key in ("folder", "landing_page", "pdf", "package"):
            rel = st.get(key)
            if rel is None and key in ("pdf", "package"):
                continue
            if not isinstance(rel, str) or not rel:
                errors.append(f"RESEARCH_INDEX.json[{tag}]: '{key}' must be a path string")
            elif not (root / rel).exists():
                errors.append(f"RESEARCH_INDEX.json[{tag}]: {key} path missing: {rel}")
        arts = st.get("artefacts")
        if not isinstance(arts, list) or not arts:
            errors.append(f"RESEARCH_INDEX.json[{tag}]: artefacts must be a non-empty list")
        else:
            for rel in arts:
                if not isinstance(rel, str) or not (root / rel).exists():
                    errors.append(f"RESEARCH_INDEX.json[{tag}]: artefact path missing: {rel}")
    return errors


def check_platform_docs(root: Path) -> list[str]:
    errors: list[str] = []
    for rel in ("AGENTS.md", "knowledge/LESSONS_LEARNED.md", "knowledge/METHODS_AND_TOOLS.md"):
        p = root / rel
        if not p.is_file():
            errors.append(f"missing platform document: {rel}")
    agents = root / "AGENTS.md"
    if agents.is_file():
        text = agents.read_text(encoding="utf-8")
        for needle in ("RESEARCH_INDEX.json", "LESSONS_LEARNED.md", "audit_repo.py"):
            if needle not in text:
                errors.append(f"AGENTS.md does not reference {needle}")
    lessons = root / "knowledge" / "LESSONS_LEARNED.md"
    if lessons.is_file():
        n = len(LESSON_RE.findall(lessons.read_text(encoding="utf-8")))
        if n < 1:
            errors.append("LESSONS_LEARNED.md contains no lesson entry (### L-<id>)")
    return errors


def run_site_validator(root: Path) -> dict:
    script = root / "docs" / "validate_site.py"
    errors: list[str] = []
    if not script.is_file():
        return {"errors": [f"missing {script}"], "output": ""}
    proc = subprocess.run(
        [sys.executable, str(script), "--strict"],
        cwd=str(root), capture_output=True, text=True, timeout=300,
    )
    out = proc.stdout + proc.stderr
    if proc.returncode != 0:
        errors.append(f"docs/validate_site.py --strict exited {proc.returncode}:\n{out[-1500:]}")
    if "오류 0건" not in out or "경고 0건" not in out:
        errors.append("docs/validate_site.py --strict did not report 0 errors and 0 warnings")
    return {"errors": errors, "output": out}


def _scan_text(rel: str, text: str, hits: list[str]) -> None:
    for name, rx in PRIVACY_PATTERNS:
        m = rx.search(text)
        if m:
            line_no = text.count("\n", 0, m.start()) + 1
            hits.append(f"{rel}:{line_no}: {name} ({m.group(0)!r})")


def scan_privacy(root: Path) -> dict:
    """Scan text files, PDF text and ZIP entries for private data and absolute paths."""
    hits: list[str] = []
    warnings: list[str] = []
    scanned = {"text": 0, "pdf": 0, "zip_entries": 0}

    pymupdf = None
    try:
        import pymupdf as _pm  # type: ignore
        pymupdf = _pm
    except ImportError:
        try:
            import fitz as _pm  # type: ignore
            pymupdf = _pm
        except ImportError:
            warnings.append("pymupdf not installed: PDF text scan skipped")

    for path in _iter_files(root):
        rel = path.relative_to(root).as_posix()
        suf = path.suffix.lower()
        if suf == ".pdf":
            scanned["pdf"] += 1
            if pymupdf is not None:
                try:
                    doc = pymupdf.open(str(path))
                    text = "\n".join(page.get_text() for page in doc)
                    doc.close()
                    _scan_text(rel, text, hits)
                except Exception as exc:  # corrupted PDF is itself a problem
                    warnings.append(f"{rel}: could not extract PDF text ({exc})")
            continue
        if suf == ".zip":
            try:
                with zipfile.ZipFile(path) as z:
                    bad = z.testzip()
                    if bad is not None:
                        hits.append(f"{rel}: corrupt zip entry {bad}")
                    for info in z.infolist():
                        scanned["zip_entries"] += 1
                        if "__pycache__" in info.filename or ".pytest_cache" in info.filename:
                            hits.append(f"{rel}: cache entry inside zip: {info.filename}")
                        _scan_text(f"{rel}!{info.filename}", info.filename, hits)
                        data = z.read(info)
                        try:
                            txt = data.decode("utf-8")
                        except UnicodeDecodeError:
                            continue
                        if "\x00" in txt:
                            continue
                        _scan_text(f"{rel}!{info.filename}", txt, hits)
            except zipfile.BadZipFile:
                hits.append(f"{rel}: bad zip file")
            continue
        if suf not in TEXT_EXTS and path.name not in TEXT_EXTS:
            continue
        try:
            data = path.read_bytes()
        except OSError as exc:
            warnings.append(f"{rel}: unreadable ({exc})")
            continue
        if b"\x00" in data[:4096]:
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        scanned["text"] += 1
        _scan_text(rel, text, hits)

    return {"hits": hits, "warnings": warnings, "scanned": scanned}


def run_audit(root: Path, skip_tests: bool = False) -> dict:
    root = Path(root).resolve()
    report: dict = {"root": str(root), "steps": {}, "errors": [], "warnings": []}

    if skip_tests:
        report["steps"]["tests"] = {"skipped": True, "suites": [], "errors": []}
    else:
        res = run_study_tests(root)
        report["steps"]["tests"] = res
        report["errors"].extend(res["errors"])

    idx_errors = validate_research_index(root)
    report["steps"]["research_index"] = {"errors": idx_errors}
    report["errors"].extend(idx_errors)

    doc_errors = check_platform_docs(root)
    report["steps"]["platform_docs"] = {"errors": doc_errors}
    report["errors"].extend(doc_errors)

    site = run_site_validator(root)
    report["steps"]["site_validator"] = {"errors": site["errors"]}
    report["errors"].extend(site["errors"])

    privacy = scan_privacy(root)
    report["steps"]["privacy_scan"] = privacy
    report["errors"].extend(privacy["hits"])
    report["warnings"].extend(privacy["warnings"])

    report["ok"] = not report["errors"]
    return report


def _print_human(report: dict) -> None:
    print(f"TH-Lab audit: {report['root']}")
    t = report["steps"].get("tests", {})
    if t.get("skipped"):
        print("  [1] study tests: SKIPPED")
    else:
        for s in t.get("suites", []):
            flag = "PASS" if s["ok"] else "FAIL"
            print(f"  [1] tests {s['suite']}: {flag} ({s['summary']}, {s['seconds']}s)")
        if not t.get("suites"):
            print("  [1] tests: no suites found")
    ri = report["steps"]["research_index"]["errors"]
    print(f"  [2] RESEARCH_INDEX.json schema: {'OK' if not ri else 'FAIL (' + str(len(ri)) + ')'}")
    pd = report["steps"]["platform_docs"]["errors"]
    print(f"  [3] platform docs (AGENTS/knowledge): {'OK' if not pd else 'FAIL (' + str(len(pd)) + ')'}")
    sv = report["steps"]["site_validator"]["errors"]
    print(f"  [4] docs/validate_site.py --strict: {'OK' if not sv else 'FAIL'}")
    pv = report["steps"]["privacy_scan"]
    print(f"  [5] privacy/path scan: {len(pv['hits'])} hits "
          f"(text {pv['scanned']['text']}, pdf {pv['scanned']['pdf']}, zip entries {pv['scanned']['zip_entries']})")
    for w in report.get("warnings", []):
        print(f"  ! warning: {w}")
    if report["errors"]:
        print("\nERRORS:")
        for e in report["errors"]:
            print("  - " + e.replace("\n", "\n    "))
        print("\nAUDIT FAIL")
    else:
        print("\nAUDIT PASS")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="TH-Lab integrated quality gate.")
    ap.add_argument("--root", default=str(REPO_ROOT), help=argparse.SUPPRESS)
    ap.add_argument("--skip-tests", action="store_true", help="skip the pytest suites (quick checks only)")
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    args = ap.parse_args(argv)
    report = run_audit(Path(args.root), skip_tests=args.skip_tests)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    else:
        _print_human(report)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
