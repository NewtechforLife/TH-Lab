"""Tests for the TH-Lab research platform (platform/, knowledge/, AGENTS.md)."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLATFORM = ROOT / "platform"


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, PLATFORM / filename)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


audit_repo = _load("thlab_audit_repo", "audit_repo.py")
new_study = _load("thlab_new_study", "new_study.py")


# --------------------------------------------------------------------------
# knowledge base and protocol documents
# --------------------------------------------------------------------------

def test_protocol_documents_exist() -> None:
    for rel in ("AGENTS.md", "knowledge/LESSONS_LEARNED.md",
                "knowledge/METHODS_AND_TOOLS.md", "knowledge/RESEARCH_INDEX.json"):
        assert (ROOT / rel).is_file(), rel


def test_agents_md_is_a_complete_protocol() -> None:
    text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    for needle in ("RESEARCH_INDEX.json", "LESSONS_LEARNED.md", "METHODS_AND_TOOLS.md",
                   "pytest", "check_numbers.py", "adversarial", "audit_repo.py",
                   "LESSONS_LEARNED.md`", "arXiv"):
        assert needle in text, needle
    assert "agent" in text.lower()


def test_lessons_learned_contains_required_examples() -> None:
    text = (ROOT / "knowledge" / "LESSONS_LEARNED.md").read_text(encoding="utf-8")
    lessons = audit_repo.LESSON_RE.findall(text)
    assert len(lessons) >= 10
    low = text.lower()
    for needle in ("euler", "epv", "median", "control word", "co-author", "welfare index",
                   "Δ_rand", "hold"):
        assert needle.lower() in low, needle


def test_methods_and_tools_covers_pipeline() -> None:
    text = (ROOT / "knowledge" / "METHODS_AND_TOOLS.md").read_text(encoding="utf-8")
    for needle in ("tectonic -X compile latex/main.tex", "check_numbers.py", "pytest",
                   "bootstrap", "validate_site.py", "zip"):
        assert needle in text, needle


def test_research_index_schema_and_entries() -> None:
    errors = audit_repo.validate_research_index(ROOT)
    assert errors == [], errors
    data = json.loads((ROOT / "knowledge" / "RESEARCH_INDEX.json").read_text(encoding="utf-8"))
    ids = {s["id"] for s in data["studies"]}
    assert {"R1", "R3", "KIT", "S2"} <= ids
    s2 = next(s for s in data["studies"] if s["id"] == "S2")
    values = {k["label"]: k["value"] for k in s2["key_numbers"]}
    assert "0.847" in " ".join(values.values())
    assert any("0.497" in v for v in values.values())
    assert any("0.281" in v for v in values.values())
    assert s2["validation"]["measured"]
    assert s2["validation"]["not_run"]
    assert s2["open_gaps"]


def test_platform_docs_check_passes() -> None:
    assert audit_repo.check_platform_docs(ROOT) == []


# --------------------------------------------------------------------------
# audit_repo privacy scan and site validator
# --------------------------------------------------------------------------

def test_privacy_scan_clean_on_repository() -> None:
    res = audit_repo.scan_privacy(ROOT)
    assert res["hits"] == [], res["hits"][:10]
    assert res["scanned"]["text"] > 0
    assert res["scanned"]["pdf"] >= 4
    assert res["scanned"]["zip_entries"] > 0


def test_privacy_scan_detects_absolute_path_and_personal_data(tmp_path: Path) -> None:
    leak = "build in " + "/work" + "space/project\nmail me at a@" + "gmail.com\n"
    (tmp_path / "leak.md").write_text(leak, encoding="utf-8")
    (tmp_path / "clean.md").write_text("no private data here\n", encoding="utf-8")
    hits = audit_repo.scan_privacy(tmp_path)["hits"]
    assert any("leak.md" in h and "workspace" in h for h in hits)
    assert any("leak.md" in h and "email" in h for h in hits)
    assert not any("clean.md" in h for h in hits)


def test_site_validator_strict_passes() -> None:
    res = audit_repo.run_site_validator(ROOT)
    assert res["errors"] == [], res["errors"][:3]


# --------------------------------------------------------------------------
# new_study CLI / skeleton
# --------------------------------------------------------------------------

def test_create_study_skeleton(tmp_path: Path) -> None:
    dest = new_study.create_study(tmp_path, "demo-study", "Demo study",
                                  "Does the demo study work?", month="2027-01")
    assert dest == (tmp_path / "studies" / "2027-01-demo-study")
    for rel in ("README.md", "README.ko.md", "AUDIT_CHECKLIST.md",
                "src/check_numbers.py", "tests/test_skeleton.py"):
        assert (dest / rel).is_file(), rel
    en = (dest / "README.md").read_text(encoding="utf-8")
    ko = (dest / "README.ko.md").read_text(encoding="utf-8")
    assert "Does the demo study work?" in en and "Does the demo study work?" in ko
    assert "Validation status" in en and "검증 상태" in ko
    assert "Known limitations" in en and "알려진 한계" in ko
    assert "2027-01" in en and "Demo study" in en
    # the generated skeleton test passes
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "tests"],
                          cwd=str(dest), capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    # the check_numbers stub fails honestly instead of pretending to pass
    stub = subprocess.run([sys.executable, "src/check_numbers.py"],
                          cwd=str(dest), capture_output=True, text=True, timeout=60)
    assert stub.returncode != 0
    assert "NOT IMPLEMENTED" in stub.stdout


def test_create_study_rejects_bad_input_and_overwrite(tmp_path: Path) -> None:
    for bad in ("Bad_Slug", "no space", "-leading"):
        try:
            new_study.create_study(tmp_path, bad, "x", month="2027-01")
        except ValueError:
            pass
        else:
            raise AssertionError(f"slug {bad!r} should have been rejected")
    dest = new_study.create_study(tmp_path, "dup", "Dup", month="2027-02")
    try:
        new_study.create_study(tmp_path, "dup", "Dup 2", month="2027-02")
    except FileExistsError:
        pass
    else:
        raise AssertionError("existing study folder should not be overwritten silently")
    dest2 = new_study.create_study(tmp_path, "dup", "Dup 3", month="2027-02", force=True)
    assert dest2 == dest
    assert "Dup 3" in (dest2 / "README.md").read_text(encoding="utf-8")


def test_new_study_cli(tmp_path: Path) -> None:
    rc = new_study.main(["--root", str(tmp_path), "--slug", "cli-study",
                         "--title", "CLI study", "--question", "Is the CLI working?",
                         "--month", "2027-03"])
    assert rc == 0
    assert (tmp_path / "studies" / "2027-03-cli-study" / "README.md").is_file()


def test_find_test_dirs_discovers_studies() -> None:
    comps = [p.relative_to(ROOT).as_posix() for p in audit_repo.find_test_dirs(ROOT)]
    assert "studies/2026-12-multi-agent-collusion" in comps
    assert "studies/2026-12-vla-eval-control/r3-chunk-latency" in comps
    assert any(c.endswith("r1-libero-meta-regression") for c in comps)
    assert any(c.endswith("vla-controlled-repro-kit") for c in comps)
