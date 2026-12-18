# AUDIT_CHECKLIST.md — release checklist for this study

Tick every item or write the reason for the waiver. The same rules are in `AGENTS.md` (§1) and
the evidence behind each one is in `knowledge/LESSONS_LEARNED.md`.

## Before starting
- [x] Read `knowledge/RESEARCH_INDEX.json` and `knowledge/LESSONS_LEARNED.md` (L-01..L-78)
- [x] Read `knowledge/METHODS_AND_TOOLS.md`; the question extends the S9/S10 limitations
      (review budgets and verifier placement) to the human approval gate itself
- [x] `README.md` and `README.ko.md` filled: one-sentence question, artefacts, validation
      table, reproduce, limitations, **and the rule-11 value/impact paragraphs**
- [x] Rule 11 written into the paper's discussion and both READMEs: the mechanism
      (`λ`, `p`, `v(x,λ)`, `λ_c`, `x_tip`, `b`, `F` → `λ_c`, `λ_sus`, `λ*`, `Λ*`), who benefits,
      and which decision changes

## Execution
- [x] Bibliography: 10 arXiv entries checked against the arXiv API and 16 DOI entries checked
      against Crossref (all authors, exact title, year); 26/26 matched, 26/26 cited — every entry
      in `latex/refs.bib` is actually cited in `latex/main.tex`, and the number audit re-runs
      `src/verify_bib.py` and binds the record to the manuscript by content hash
- [x] Deterministic seeds (one explicit seed per condition); one resumable JSON per condition;
      merge reproducible byte for byte (re-run identical, SHA-256 `50e7d11b…`)
- [x] Unit tests for every identity, parameter branch, boundary case and both environments
      (`python3 -m pytest -q tests`, 32 tests)
- [x] Boundary cases evaluated: `(1−p)F ≤ c`, `b ≥ b_max`, `λ → 0`, `λ → ∞`, `a ≥ a_max`
      (`test_audit_window_closes_at_a_max`, verifier group `blind_audit`), `p → 1`, `x = 0` and
      `x = 1`, and the ROC-realizability bound `q = λp/(νπ) ≤ 1` on every condition
      (`test_every_vigilance_condition_stays_roc_realizable` + an assertion in the condition
      registry)
- [x] Second derivatives checked against central differences: `C''(x)`, `V''(λ)`, `J_cap''(Λ)`,
      the comparative statics of `λ_c` **and `λ_sus`** (`∂λ_sus/∂α_f < 0 < ∂λ_sus/∂ρ_f`, verifier
      group `fatigue_sustain`), the FOC of `σ*`
- [x] Prose definitions match the code; one metric one name; predictions include the basin
      boundary `x_tip` (`x_pred` recorded next to `x_star` in every condition)
- [x] The late-window measure (`x_late`, last 75 % of the shift) is the one compared with the
      closed form in the stream environment; the transient is reported, not hidden

## Number audit and build
- [x] `python3 src/check_numbers.py --json` → PASS, 0 mismatches (regeneration, claim
      resolution, PDF text, prose numbers, control-word typo scan, 19 formula claims, bibliography
      gate that re-runs `src/verify_bib.py`; 107 macros, 12 generated tables)
- [x] `tectonic -X compile latex/main.tex` with zero Overfull/Underfull boxes and no undefined
      references (19 pages)
- [x] Every figure regenerated **after** the last results merge and inspected by eye through
      `read_file` (legends outside the axes, no curve covered, no stale panel)
- [x] No generated log/aux files committed; the engine is named as Tectonic
- [x] Numbers on the public site: **waived** — this study was completed locally and `docs/` was
      not touched (no site change, no commit, no push)

## Verification
- [x] Author-side numerical verifier in a separate module sharing no algebra with `theory.py`
      (`src/verify_theory.py`, 12 groups, 138 checks)
- [x] Adversarial self-review of maths, code, bibliography and prose-vs-code; the defects found
      are recorded as lessons L-68..L-74
- [x] **Third-party adversarial audit (first round)** — **run** on the previous version of this
      study: 7.6/10, five major and thirteen minor defects, every one fixed and answered in
      `audit_response.md`
- [ ] **Re-audit of the corrected version** — **not run**
- [ ] **Human peer review** — **not done**; stated in the abstract, README and limitations
- [ ] **Field / clinical measurement** — **not run** (out of scope)

## Privacy and package hygiene
- [x] Personal-data / internal-path scan 0 hits in text, PDF text and ZIP entries
      (`python3 platform/audit_repo.py`)
- [x] Author credit `TechforHuman (@NewtechforLife)` · `Independent Researcher`
- [x] ZIP rebuilt after the final fixes; entry bytes equal the folder files; `zipfile.testzip()`
      is `None`
- [x] No `__pycache__`, `.pytest_cache`, LaTeX logs or third-party full texts committed

## Publishing and write-back (the loop)
- [ ] Site card / paper page / assets / sitemap — **waived**: no `docs/` change in this task
- [x] `knowledge/LESSONS_LEARNED.md` gains the generalizable lessons of this round (L-75..L-78)
      and extends L-62/L-67/L-74 with the new evidence; one-off slips of this study are fixed in
      the code and tests only, not recorded as lessons
- [x] `knowledge/RESEARCH_INDEX.json` updated: S11 entry added, `updated` set to 2026-12-18
- [ ] Commit and push — **waived**: the brief requires local completion only
