#!/usr/bin/env python3
"""Create a new, self-contained study skeleton in TH-Lab.

Usage:
    python3 platform/new_study.py --slug my-new-study --title "Short title" \
        --question "The research question in one sentence?"

The folder is studies/<YYYY-MM>-<slug>/ and contains the standard skeleton:
    README.md, README.ko.md, AUDIT_CHECKLIST.md, src/check_numbers.py, tests/
"""

from __future__ import annotations

import argparse
import datetime as _dt
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def _readme_en(month: str, slug: str, title: str, question: str, today: str) -> str:
    return f"""English | [한국어](README.ko.md)

# {month} — {title}

**Research question (one sentence)**: {question}

- Author: TechforHuman (@NewtechforLife) · Independent Researcher
- Study folder: `studies/{month}-{slug}/`
- Status: skeleton created {today}; fill it before release (see `AUDIT_CHECKLIST.md`)

## What is inside

| Path | Role |
|---|---|
| `src/check_numbers.py` | number audit (stub — implement JSON → LaTeX → PDF checks before release) |
| `tests/` | pytest tests (start with `tests/test_skeleton.py`) |
| `results/` | regenerable results (merged JSON + one part file per condition) |
| `latex/` (or `paper/`) | manuscript source, generated macros/tables, compiled PDF |
| `manuscript_kr.md` | Korean summary of the manuscript |
| `AUDIT_CHECKLIST.md` | release checklist; tick every box or record a written waiver |
| `README.ko.md` | Korean mirror of this file |

## Validation status (as of {today})

| Item | Status | Evidence |
|---|---|---|
| Core experiment / analysis | not run (skeleton) | — |
| Unit tests | not run (skeleton) | `python3 -m pytest -q tests` |
| Number audit | not run (stub) | `python3 src/check_numbers.py --json` |
| Independent adversarial verification | not run | third-party isolated-copy audit |
| LLM agents / hardware / field data (if relevant) | not run (out of scope so far) | — |

The rule behind the table: never put what was run and what was only designed in the same
sentence. Separate **measured** / **not run (design only)** / **estimate**.

## Reproduce (from this folder)

```bash
python3 -m pytest -q tests
python3 src/check_numbers.py --json   # implement first; must print PASS (0 mismatches)
```

## Known limitations

- TODO: list the limitations that bound the claims.

## AI use disclosure

This study was carried out under the author's direction with the assistance of an AI agent
(model formulation, implementation, experiments, analysis, figures, tables, drafting and
number verification). The author reviewed the results and limitations and takes full
responsibility for the content.
"""


def _readme_ko(month: str, slug: str, title: str, question: str, today: str) -> str:
    q = question if question else "TODO: 연구 질문을 한 문장으로 적으십시오."
    return f"""[English](README.md) | 한국어

# {month} — {title}

**연구 질문(한 문장)**: {q}

- 저자: TechforHuman (@NewtechforLife) · Independent Researcher
- 연구 폴더: `studies/{month}-{slug}/`
- 상태: {today}에 표준 골격만 생성함. 배포 전에 채우십시오(`AUDIT_CHECKLIST.md` 참조).

## 폴더 구성

| 경로 | 역할 |
|---|---|
| `src/check_numbers.py` | 수치 감사(스텁 — 배포 전에 JSON → LaTeX → PDF 검사를 구현) |
| `tests/` | pytest 테스트(`tests/test_skeleton.py`에서 시작) |
| `results/` | 재생성 가능한 결과(병합 JSON + 조건별 part 파일) |
| `latex/`(또는 `paper/`) | 원고 원본, 생성 매크로·표, 컴파일된 PDF |
| `manuscript_kr.md` | 원고의 국문 요약 |
| `AUDIT_CHECKLIST.md` | 배포 체크리스트(모든 항목을 체크하거나 서면으로 면제 사유 기록) |
| `README.ko.md` | 이 파일의 국문판 |

## 검증 상태 ({today} 기준)

| 항목 | 상태 | 근거 |
|---|---|---|
| 핵심 실험·분석 | 미실행(골격만) | — |
| 단위 테스트 | 미실행(골격만) | `python3 -m pytest -q tests` |
| 수치 감사 | 미실행(스텁) | `python3 src/check_numbers.py --json` |
| 제3자 적대적 독립 검증 | 미실행 | 격리 사본 독립 감사 |
| LLM 에이전트·하드웨어·현장 데이터(해당 시) | 미실행(현재 범위 밖) | — |

표의 원칙: 실행한 것과 설계만 한 것을 같은 문장에 섞지 않으며 **실측 / 미실행 / 추정**을
구분합니다.

## 재현 (이 폴더에서)

```bash
python3 -m pytest -q tests
python3 src/check_numbers.py --json   # 먼저 구현해야 하며, PASS (0 mismatches)를 출력해야 함
```

## 알려진 한계

- TODO: 주장의 범위를 제한하는 한계를 적으십시오.

## AI 활용 공시

이 연구는 저자의 지시 아래 AI 에이전트의 보조로 수행되었습니다(모형 정식화, 구현, 실험,
분석, 그림, 표, 원고 초안, 수치 검증). 저자는 결과와 한계를 검토하고 내용에 전적으로
책임을 집니다.
"""


CHECK_NUMBERS_STUB = '''#!/usr/bin/env python3
"""Number audit stub for a new TH-Lab study.

Replace this stub with the study's real audit (see knowledge/METHODS_AND_TOOLS.md §3):
  1. regeneration of macros and tables from the results JSON,
  2. claim resolution for every macro,
  3. compiled-PDF text extraction check,
  4. control-word + digit typo scan.

It must exit 0 and print a JSON verdict "PASS (0 mismatches)" only when every check passes.
Until then this stub exits 1 on purpose so it cannot be mistaken for a passing audit.
"""

import json
import sys


def main() -> int:
    print(json.dumps({
        "verdict": "NOT IMPLEMENTED",
        "detail": "Replace src/check_numbers.py with this study's real number audit before release.",
    }, ensure_ascii=False))
    return 1


if __name__ == "__main__":
    sys.exit(main())
'''

TEST_SKELETON = '''"""Skeleton test: replace or extend with tests of the study's claims."""

from pathlib import Path

STUDY = Path(__file__).resolve().parent.parent


def test_skeleton_files_exist() -> None:
    for name in ("README.md", "README.ko.md", "AUDIT_CHECKLIST.md", "src/check_numbers.py"):
        assert (STUDY / name).is_file(), name


def test_validation_status_and_limitations_sections() -> None:
    en = (STUDY / "README.md").read_text(encoding="utf-8")
    ko = (STUDY / "README.ko.md").read_text(encoding="utf-8")
    assert "Validation status" in en and "Known limitations" in en
    assert "검증 상태" in ko and "알려진 한계" in ko
'''

AUDIT_CHECKLIST = """# AUDIT_CHECKLIST.md — release checklist for this study

Tick every item or write the reason for the waiver. The same rules are in `AGENTS.md`
(§1) and the evidence behind each one is in `knowledge/LESSONS_LEARNED.md`.

## Before starting
- [ ] Read `knowledge/RESEARCH_INDEX.json` and `knowledge/LESSONS_LEARNED.md`
- [ ] Read `knowledge/METHODS_AND_TOOLS.md`; question is an open gap or extends a limitation
- [ ] `README.md` and `README.ko.md` filled: one-sentence question, artefacts, validation table, reproduce, limitations

## Execution
- [ ] Bibliography checked against publisher pages / arXiv API (all authors, title, year, DOI/arXiv)
- [ ] Back up every `@misc` arXiv entry with the arXiv API record; no `@misc` with a partial author list
- [ ] Deterministic seeds; one resumable JSON per condition; `--merge` reproducible byte for byte
- [ ] Unit tests for every theoretical identity, update rule, index definition and boundary case (`python3 -m pytest -q tests`)
- [ ] Benchmark values evaluated at both ends to catch index-direction mistakes
- [ ] Prose definitions match the implementation (metrics, exception cell lists, counts)

## Number audit and build
- [ ] `python3 src/check_numbers.py --json` → PASS, 0 mismatches (regeneration, claims, PDF text, macro-digit typos)
- [ ] `tectonic -X compile latex/main.tex` with zero Overfull boxes and no undefined references
- [ ] No generated log/aux files committed; engine named correctly (Tectonic)
- [ ] Numbers on the public site spot-checked in `docs/validate_site.py`

## Independent verification
- [ ] Third-party agent re-runs the package in an isolated copy (tests, audit, compile, saved-seed replay)
- [ ] Adversarial review of maths, code, bibliography, index definitions, prose vs code
- [ ] Every fatal/major/minor defect fixed and recorded in `knowledge/LESSONS_LEARNED.md`
- [ ] Deterministic replay diff recorded (e.g. max abs difference 0.0, merged JSON hash)

## Privacy and package hygiene
- [ ] Personal-data / internal-path scan 0 hits in text, PDF text and ZIP entries
- [ ] Author credit `TechforHuman (@NewtechforLife)` · `Independent Researcher`
- [ ] ZIP rebuilt after final fixes; entry bytes equal folder files; `zipfile.testzip() is None`
- [ ] No `__pycache__`, `.pytest_cache`, LaTeX logs or third-party full texts committed

## Publishing and write-back (the loop)
- [ ] Site: card, paper page (Scholar meta, bilingual parity), assets, sitemap; `python3 docs/validate_site.py --strict` 0 errors / 0 warnings
- [ ] `knowledge/LESSONS_LEARNED.md` gains at least one new lesson (next `L-` id)
- [ ] `knowledge/RESEARCH_INDEX.json` updated (entry, key numbers, limitations, validation, open gaps, artefacts, updated)
- [ ] `python3 platform/audit_repo.py` → PASS
- [ ] Commit with prefix `study(<slug>): ...` and push `main`
"""


def create_study(root: Path, slug: str, title: str, question: str = "",
                 month: str | None = None, force: bool = False) -> Path:
    """Create studies/<month>-<slug>/ with the standard skeleton and return its path."""
    root = Path(root).resolve()
    if not SLUG_RE.match(slug):
        raise ValueError(f"invalid slug {slug!r}: use lowercase letters, digits and hyphens")
    if month is None:
        month = _dt.date.today().strftime("%Y-%m")
    if not MONTH_RE.match(month):
        raise ValueError(f"invalid month {month!r}: expected YYYY-MM")
    studies = root / "studies"
    dest = studies / f"{month}-{slug}"
    if dest.exists() and any(dest.iterdir()) and not force:
        raise FileExistsError(f"{dest} already exists and is not empty (use --force to overwrite)")
    today = _dt.date.today().isoformat()
    (dest / "src").mkdir(parents=True, exist_ok=True)
    (dest / "tests").mkdir(parents=True, exist_ok=True)
    (dest / "results").mkdir(parents=True, exist_ok=True)
    (dest / "figures").mkdir(parents=True, exist_ok=True)
    (dest / "latex").mkdir(parents=True, exist_ok=True)
    q = question.strip() or "TODO: write the research question in one sentence."
    (dest / "README.md").write_text(_readme_en(month, slug, title, q, today), encoding="utf-8")
    (dest / "README.ko.md").write_text(_readme_ko(month, slug, title, question.strip(), today), encoding="utf-8")
    (dest / "AUDIT_CHECKLIST.md").write_text(AUDIT_CHECKLIST, encoding="utf-8")
    (dest / "src" / "check_numbers.py").write_text(CHECK_NUMBERS_STUB, encoding="utf-8")
    (dest / "src" / "check_numbers.py").chmod(0o755)
    (dest / "tests" / "test_skeleton.py").write_text(TEST_SKELETON, encoding="utf-8")
    (dest / "figures" / ".gitkeep").write_text("", encoding="utf-8")
    (dest / "results" / ".gitkeep").write_text("", encoding="utf-8")
    (dest / "latex" / ".gitkeep").write_text("", encoding="utf-8")
    return dest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Create a new TH-Lab study skeleton.")
    ap.add_argument("--slug", required=True, help="lowercase hyphenated slug, e.g. new-audit")
    ap.add_argument("--title", default="", help="short title of the study")
    ap.add_argument("--question", default="", help="research question in one sentence")
    ap.add_argument("--month", default=None, help="YYYY-MM (default: current month)")
    ap.add_argument("--root", default=str(REPO_ROOT), help=argparse.SUPPRESS)
    ap.add_argument("--force", action="store_true", help="overwrite an existing non-empty folder")
    args = ap.parse_args(argv)
    title = args.title.strip() or args.slug.replace("-", " ").title()
    try:
        dest = create_study(Path(args.root), args.slug, title, args.question, args.month, args.force)
    except (ValueError, FileExistsError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    rel = dest.relative_to(Path(args.root).resolve()) if dest.is_relative_to(Path(args.root).resolve()) else dest
    print(f"Created study skeleton: {rel}")
    print("Next: fill README.md / README.ko.md, implement src/check_numbers.py, read AUDIT_CHECKLIST.md.")
    print("Before release: append a lesson to knowledge/LESSONS_LEARNED.md, update knowledge/RESEARCH_INDEX.json,")
    print("then run: python3 platform/audit_repo.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
