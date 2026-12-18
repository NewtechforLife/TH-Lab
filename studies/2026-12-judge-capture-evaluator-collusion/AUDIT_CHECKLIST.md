# AUDIT_CHECKLIST.md — release checklist for Study 12 (judge capture / evaluator collusion)

Tick every item or write the reason for the waiver. The same rules are in `AGENTS.md` (§1) and
the evidence behind each one is in `knowledge/LESSONS_LEARNED.md`.
Revision: 2026-12-18, after the first third-party audit, the Round 2 independent re-audit
(`independent_verification_report.md`) and the fixes recorded in `audit_response.md`.

## Before starting
- [x] Read `knowledge/RESEARCH_INDEX.json` and `knowledge/LESSONS_LEARNED.md`
- [x] Read `knowledge/METHODS_AND_TOOLS.md`; the question extends the open gaps of S4/S5/S6/S9/S10
      (correlated evaluators, endogenous capture, evaluator capture) without repeating them
- [x] `README.md` and `README.ko.md` filled: question, artefacts, validation table, reproduce, limitations
- [x] Real-world value and impact stated (rule 11): beneficiaries, the four decisions that would change

## Execution
- [x] Bibliography checked against the arXiv API / Crossref (all authors, title, year, DOI/arXiv);
      the `@misc`-inside-a-comment BibTeX error (m-6) is removed
- [x] `refs.bib` generated from the primary records, not typed from memory; no partial author lists
- [x] Domain assertions in the condition registry (LESSONS L-76): every condition calls `Params.check()`,
      panel `p` in (0,1), audit share < 1, canary false alarm ≤ 5 % for the declared batches
- [x] Deterministic seeds; one resumable JSON per condition (atomic write, so a crash cannot leave a
      truncated part); `--merge` reproducible byte for byte
- [x] **Part provenance (C-1 / L-81):** every part records `code_sha256`, per-file hashes, its
      `condition_sha256` and the run constants; `--merge` refuses a stale part, `--check` reports it,
      the number audit re-checks it and a unit test pins it
- [x] Unit tests for every identity, update rule, boundary cell and domain guard → 41 passed
- [x] Both benchmarks of every index evaluated (panel floor, `p = 1/2` neutrality, corner regimes of the
      capture optimum and of the cross-audit share, the reversal cells at `k=1.56` and `p=0.606`)
- [x] Prose definitions match the implementation (rotation mixes *decisions*; the learner is paid the
      panel's acceptance; the audited ratchet applies the reset before the update — M-6)

## Number audit and build
- [x] `python3 src/check_numbers.py --json` → PASS, 0 mismatches (9 gates, incl. part provenance)
- [x] `tectonic -X compile latex/main.tex` → 21 pages, 0 Overfull, 0 Underfull, 0 undefined references,
      0 BibTeX errors
- [x] No generated log/aux files committed; engine named correctly (Tectonic)
- [x] Every figure opened and inspected for legend overlap, clipping and agreement with the table it
      illustrates; fig5(a) baseline moved to the judge-level `p_ss` (M-5), fig4 shares printed per bar (m-2)
- [x] Formal claims audited at statement level (`src/formula_claims.py`, 9 display formulas, 3 parameter
      points each, including the implemented ratchet order and the audited fixed point)

## Independent verification
- [x] **First third-party adversarial audit RUN (2026-12-18).** `independent_verification_report.md`:
      6.5/10, 1 critical + 6 major + 11 minor defects; every defect fixed and answered in
      `audit_response.md`. Recorded in the README validation table and in `RESEARCH_INDEX.json`.
- [x] **Round 2 independent re-audit of the corrected version RUN (2026-12-18).**
      `independent_verification_report.md` §Round 2: **8.6/10**, 0 critical, 0 major, 6 minor
      (R2-4–R2-9), 146/146 parts byte-identical on an isolated-copy replay; m-11 found unresolved.
      All six minor items and m-11 are fixed in this version (`audit_response.md` §6).
- [ ] **WAIVED — human expert review not run.** Stated as a limitation.
- [ ] **WAIVED — real LLM judges and field measurement not run.** Stated as a limitation.
- [x] Deterministic replay recorded: 146 conditions re-run with `--force` twice, merged JSON
      byte-identical, SHA-256 `091d4f80a82bf2ef3367373e33bd6d4d103568f80065c99ffeeef990a44cd0df`

## Privacy and package hygiene
- [x] Personal-data / internal-path scan 0 hits in text, PDF text and ZIP entries (`platform/audit_repo.py`)
- [x] Author credit `TechforHuman (@NewtechforLife)` · `Independent Researcher`
- [x] ZIP rebuilt after final fixes; entry bytes equal folder files; `zipfile.testzip() is None`;
      `audit_response.md` and `independent_verification_report.md` included
- [x] No `__pycache__`, `.pytest_cache`, LaTeX logs or third-party full texts committed

## Publishing and write-back (the loop)
- [x] **Published as the 12th study on the site (2026-12-18).**
      `docs/papers/judge-capture-evaluator-collusion.html` (bilingual, Scholar meta tags, six
      figures), a Study 12 card and refreshed counts in `docs/index.html`, `docs/sitemap.xml` and
      `docs/validate_site.py`; PDF, ZIP and six figures under `docs/assets/`; committed and pushed
      to `NewtechforLife/TH-Lab-Pickle` `main`.
- [x] `knowledge/LESSONS_LEARNED.md` updated selectively: L-81 (a stored part must carry the hash of
      the code that produced it) and L-82 (a held condition dropped when a result is restated as a
      design rule). The one-off defects (caption, label, single number) were fixed in the study only.
- [x] `knowledge/RESEARCH_INDEX.json` updated (entry S12: key numbers, limitations, validation,
      open gaps, artefacts, updated)
- [x] `python3 platform/audit_repo.py` → PASS
