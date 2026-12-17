# AUDIT_CHECKLIST.md — release checklist for this study

Tick every item or write the reason for the waiver. The same rules are in `AGENTS.md` (§1) and
the evidence behind each one is in `knowledge/LESSONS_LEARNED.md`.

## Before starting
- [x] Read `knowledge/RESEARCH_INDEX.json` and `knowledge/LESSONS_LEARNED.md` (L-01..L-67)
- [x] Read `knowledge/METHODS_AND_TOOLS.md`; the question extends the S3 (Goodhart) limitation
      "heavy-tailed proxy errors" and the S5 debate-depth gap to the budget axis itself
- [x] `README.md` and `README.ko.md` filled: one-sentence question, artefacts, validation table,
      reproduce, limitations, **and the rule-11 value/impact paragraphs**
- [x] Rule 11 written into the paper's limitation/discussion material and both READMEs: the
      mechanism (`q`, `r`, `kappa` → `N*`, `N_cap`, `kappa_req`, gate placement), who benefits,
      and which decision changes

## Execution
- [x] Bibliography generated from the arXiv API records (all authors in order, exact title,
      first-published year, eprint id); no `@misc` with a partial author list; no Crossref entry
      (all references are preprints)
- [x] Deterministic seeds; one resumable JSON per condition; merge reproducible byte for byte
      (three consecutive `--force` runs identical, SHA-256 `3bff69b5…`)
- [x] Unit tests for every identity, parameter branch, boundary case and both gate regimes
      (`python3 -m pytest -q tests`, 49 tests)
- [x] Benchmark values evaluated at both ends (the outcome law at `N=1` is the prior, the
      partition sums to one at both ends)
- [x] Prose definitions match the implementation: the tables are generated from the results JSON,
      and the metric definitions in `theory.py` are the ones quoted in the paper. **One metric,
      one name:** the depth quantity `1-alpha^D` is the resolution rate `rho_res`, the benchmark
      quantity is `R=q(D)` (Remark 1), and Table 7 and Table 10 print the same value for the same
      deployment
- [x] The split proof's concavity is checked numerically (`c''<0` by central second differences
      against the printed formula), not asserted by composition

## Number audit and build
- [x] `python3 src/check_numbers.py --json` → PASS, 0 mismatches (regeneration, claim resolution,
      PDF text, prose numbers, control-word typo scan, 15 formula claims; 85 macros, 14 tables)
- [x] `tectonic -X compile latex/main.tex` with zero Overfull/Underfull boxes and no undefined
      references (Tectonic 0.17.0, 18 pages)
- [x] Every figure regenerated **after** the last results merge and inspected by eye (legend
      placement, overlapping curves, stale cells)
- [x] No generated log/aux files committed; the engine is named as Tectonic
- [x] Numbers on the public site: **waived** — this study was completed locally and `docs/` was
      not touched (see the brief: no site change, no commit, no push)

## Independent verification
- [x] Author-side numerical verifier in a separate module sharing no algebra with `theory.py`
      (`src/verify_theory.py`, 12 groups, parameter points off the baseline, 2.2 s single run so
      the whole verifier fits the shell's CPU budget)
- [x] Adversarial self-review of maths, code, bibliography and prose-vs-code; the defects found
      are recorded as lessons L-59..L-61
- [x] **Third-party agent re-ran the package in an isolated copy** — **done on the first version**
      (`independent_verification_report.md`, 2026-12-17): 8.5/10, 0 critical, 3 major, 15 minor
      defects; all 18 fixed, fix-by-fix response in `audit_response.md`, every gate re-run
- [ ] **Re-audit of this revised version** — **not run**: the fixes are author-side; the README and
      the paper's limitations section say so
- [ ] **Human peer review** — **not done**; stated in the abstract, the README and the paper's
      limitations section

## Privacy and package hygiene
- [x] Personal-data / internal-path scan 0 hits in text, PDF text and ZIP entries
      (`python3 platform/audit_repo.py`)
- [x] Author credit `TechforHuman (@NewtechforLife)` · `Independent Researcher`
- [x] ZIP rebuilt after the final fixes; entry bytes equal the folder files; `zipfile.testzip()`
      is `None`
- [x] No `__pycache__`, `.pytest_cache`, LaTeX logs or third-party full texts committed

## Publishing and write-back (the loop)
- [ ] Site card / paper page / assets / sitemap — **waived**: no `docs/` change in this task
- [x] `knowledge/LESSONS_LEARNED.md` gains the lessons of the audit round (L-62..L-67)
- [x] `knowledge/RESEARCH_INDEX.json` updated: S10 key numbers, scale, audit status and the
      measured/not_run split corrected
- [ ] Commit and push — **waived**: the brief requires local completion only
