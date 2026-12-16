# AUDIT_CHECKLIST.md — release checklist for this study

Tick every item or write the reason for the waiver.

**Scope note.** This checklist was written for the author's own research workflow. A few
items refer to files of the private repository that hosts the study (a platform protocol
document, a research index and lesson log, and two verification scripts). Those files are
part of the authoring environment and are **not** contained in this package or in the study
folder; the items are kept here for transparency and can be skipped by a reader who only
wants to reproduce the results. Everything needed to reproduce the study is inside this
folder (`src/`, `tests/`, `results/`, `latex/`).

## Before starting
- [x] Read the platform protocol documents (research index, lessons learned, methods) — kept in the authoring environment, not in this package
- [x] Question is an open gap of the earlier study (LLM-level alignment defenses, evaluation-time deception)
- [x] `README.md` and `README.ko.md` filled: one-sentence question, artefacts, validation table, reproduce, limitations

## Execution
- [x] Bibliography checked against publisher pages / arXiv API (all authors, title, year, DOI/arXiv) — `results/bib_verification.json`
- [x] Back up every `@misc` arXiv entry with the arXiv API record; no `@misc` with a partial author list (39 and 20 authors listed in full)
- [x] Deterministic seeds; one resumable JSON per condition; `--merge` reproducible byte for byte
- [x] Unit tests for every theoretical identity, update rule, index definition and boundary case, plus the figure and package scripts (`python3 -m pytest -q tests` → 73 passed)
- [x] Benchmark values evaluated at both ends to catch index-direction mistakes (Nash cross-check, DP vs Monte Carlo)
- [x] Prose definitions match the implementation (metrics, exception cell lists, counts derived from JSON; macros only)

## Number audit and build
- [x] `python3 src/check_numbers.py --json` → PASS, 0 mismatches (156 macros, 12 tables, PDF text, macro-digit typos)
- [x] `tectonic -X compile latex/main.tex` with zero Overfull/Underfull boxes and no undefined references (20 pages, Missing character 0)
- [x] No generated log/aux files kept; engine named correctly (Tectonic)
- [x] Numbers on the public site spot-checked against the paper and results JSON

## Independent verification
- [x] A separate AI reviewer re-ran the package in an isolated copy (tests, audit, compile, saved-seed replay: 424/424 conditions bit-identical) — `independent_verification_report.md`
- [x] Adversarial review of maths, code, bibliography, index definitions, prose vs code — 0 critical, 5 major, 13 minor defects reported
- [x] Author-side checks: closed form vs independent 2×2 Nash (21 points), DP Bellman optimality, DP forward evaluation vs Monte Carlo, determinism tests
- [x] Deterministic replay diff recorded by the independent reviewer (merged JSON byte-identical)
- [x] Major defects M1–M5 and all minor items fixed (m1–m4, m8, m11 in the first revision; m5–m7, m9–m10, m12–m13 in the release revision)

## Privacy and package hygiene
- [x] Personal-data / internal-path scan 0 hits in text, PDF text and ZIP entries (author-side scan script in the authoring environment; see `independent_verification_report.md` §8)
- [x] Author credit `TechforHuman (@NewtechforLife)` · `Independent Researcher`
- [x] ZIP rebuilt after final fixes; entry bytes equal folder files; `zipfile.testzip() is None`
- [x] No `__pycache__`, `.pytest_cache`, LaTeX logs or third-party full texts committed/zipped

## Publishing and write-back (the loop)
- [x] Site: card, paper page (Scholar meta, bilingual parity), assets, sitemap
- [x] Platform lesson log extended: reward-convention drift between theory and simulator, and the forward DP evaluator forgetting reward mass on the absorbed branch (authoring environment)
- [x] Platform research index updated with the S4 entry (`knowledge/RESEARCH_INDEX.json`)
- [x] Author-side release gate (tests, index, site validator, privacy scan) — PASS before handover
- [x] Commit with prefix `study(deceptive-alignment-sandbagging): ...` and push `main`
