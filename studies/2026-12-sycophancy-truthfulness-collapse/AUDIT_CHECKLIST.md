# AUDIT_CHECKLIST.md — release checklist for this study

Tick every item or write the reason for the waiver. The same rules are in `AGENTS.md` (§1) and the
evidence behind each one is in `knowledge/LESSONS_LEARNED.md`.

## Before starting
- [x] Read `knowledge/RESEARCH_INDEX.json` and `knowledge/LESSONS_LEARNED.md`
- [x] Read `knowledge/METHODS_AND_TOOLS.md`; the question is an open gap of S3 (reward hacking) and
      S5 (sycophancy as an exogenous flip probability): sycophancy as an endogenous feedback loop
- [x] `README.md` and `README.ko.md` filled: one-sentence question, artefacts, validation table,
      reproduce, limitations

## Execution
- [x] Bibliography checked against the arXiv API / Crossref (18/18, all authors in order, years,
      volumes, pages); the one short-title record (bradley1952) is recorded as a prefix match
- [x] No `@misc` with a partial author list: the 63-author perez2022 entry lists every author
- [x] Deterministic seeds; one resumable JSON per condition; `--merge` reproducible byte for byte
      (same SHA-256 on two consecutive merges)
- [x] Unit tests for every theoretical identity, update rule, index definition and boundary case
      (`python3 -m pytest -q tests`, 36 passed)
- [x] Benchmark values evaluated at both ends: the flow is evaluated at `q->0` and `q->1` and the
      regime classification is tested against the signs of `Bbar(0)` and `Bbar(1)`
- [x] Prose definitions match the implementation: the metrics are described from `theory.py`
      (satisfaction, precision, coverage, usefulness, anchoring level) and each has a test

## Number audit and build
- [x] `python3 src/check_numbers.py --json` → PASS, 0 mismatches (regeneration, claims, PDF text,
      macro-digit typos, undefined macro uses)
- [x] `tectonic -X compile latex/main.tex` with zero Overfull boxes and zero Underfull boxes, no
      Missing character, no undefined reference
- [x] No generated log/aux files committed; engine named correctly (Tectonic)
- [ ] Numbers on the public site spot-checked in `docs/validate_site.py`
      (waived: the site page is prepared locally and registered, but nothing is published —
      the user's standing instruction forbids committing or pushing this work)

## Independent verification
- [x] Independent verifier re-derives every closed form by a route that shares no algebra with
      `theory.py` (`src/verify_theory.py`, 11 check groups)
- [x] Adversarial review of maths, code, bibliography, index definitions, prose vs code — performed
      by the author agent on an isolated copy (`independent_verification_report.md` §3–§4), then by a
      *separate* third-party AI verification agent on 2026-12-17: 7.5/10 (0 critical, 1 major,
      11 minor); every defect fixed and re-verified (see the addendum to that report)
- [x] Every defect found in that process fixed and recorded in `knowledge/LESSONS_LEARNED.md`
      (L-30, L-31, L-32, L-33)
- [x] Deterministic replay diff recorded: 5 conditions, all seeds, max abs difference 0.0 on 309
      compared numeric leaves; merged JSON byte-identical

## Privacy and package hygiene
- [x] Personal-data / internal-path scan 0 hits in text, PDF text and ZIP entries
      (`python3 platform/audit_repo.py`)
- [x] Author credit `TechforHuman (@NewtechforLife)` · `Independent Researcher`
- [x] ZIP rebuilt after the final fixes; entry bytes equal the folder files; `zipfile.testzip()` None
- [x] All figures re-inspected after the fix (fig2 split cell, fig3 legend outside the axes, fig5(b)
      y-axis labels, fig6 sweep drawn at the two vertices)
- [x] No `__pycache__`, `.pytest_cache`, LaTeX logs or third-party full texts committed

## Publishing and write-back (the loop)
- [ ] Site: card, paper page (Scholar meta, bilingual parity), assets, sitemap;
      `python3 docs/validate_site.py --strict` 0 errors / 0 warnings
      (prepared and validated locally; **not deployed**, by user instruction)
- [x] `knowledge/LESSONS_LEARNED.md` gained three new lessons (L-30, L-31, L-32)
- [x] `knowledge/RESEARCH_INDEX.json` updated
- [x] `python3 platform/audit_repo.py` → PASS
- [ ] Commit with prefix `study(<slug>): ...` and push `main`
      (waived: the user's standing instruction for this task forbids any commit or push)
