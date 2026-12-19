# AGENTS.md — standard protocol for every AI agent working in TH-Lab

**Read this file first, whatever agent or tool you are** (Claude, Codex, Gemini, Cursor,
Pickle, a human-run script, or anything else). This repository is designed so that each
study makes the next one stronger: the protocol below is the accumulating memory.

---

## 0. Read before you do anything

In this order, before opening a new question or editing code:

1. `knowledge/RESEARCH_INDEX.json` — every finished artefact: question, key numbers,
   limitations, validation status and the open gaps not yet studied. **Do not redo a
   question that is already answered; pick an open gap or extend a limitation.**
2. `knowledge/LESSONS_LEARNED.md` — the concrete defects found in previous studies and
   the defence rule that prevents each one. Every rule there came from a real failure.
3. `knowledge/METHODS_AND_TOOLS.md` — the reusable simulation, statistics, LaTeX/macro,
   Tectonic, pytest and publishing recipes.
4. The `README.md` of the study you will touch (`README.ko.md` mirrors it in Korean).

If a fact is not in the primary source, do not state it. If you cannot verify it, label it
`미확인 / unverified`.

---

## 1. Execution rules (non-negotiable)

| # | Rule | Check |
|---|---|---|
| 1 | **Primary-source bibliography.** Verify every reference against the publisher page or the arXiv API (all authors, title, year, DOI/arXiv ID). Never cite from memory or a secondary summary. | `references.bib` generated/checked against arXiv API |
| 2 | **Deterministic seeds and stored results.** One explicit seed per condition; write one resumable JSON per condition; merging must be reproducible byte for byte. | re-run a condition and compare |
| 3 | **Unit tests.** Add pytest tests for every theoretical identity, update rule, index definition and hand-computable example. | `pytest -q tests` |
| 4 | **Number audit, zero mismatches.** Numbers in the manuscript are LaTeX macros emitted from the results JSON or cells of generated tables. Re-run the generator, resolve every claim, extract the compiled PDF text and match every macro. | `python3 src/check_numbers.py --json` → PASS, 0 mismatches |
| 5 | **Third-party adversarial verification (user instruction, 2026-12-19).** Verification must always be performed by a separate, independent agent—never by the agent that authored or fixed the work—to prevent self-verification bias. In an isolated copy, the independent agent re-runs the package, audits maths/code/bibliography/privacy, scores it and lists defects. Fix every defect, record what was fixed, and have any re-verification run by an independent agent as well. | independent verification report / audit fixes |
| 6 | **Privacy and internal-path scan = 0 hits.** No real names, personal email, phone number, home address, or absolute local paths (a leading-slash workspace, Users or home path, or a Windows profile path) in text, PDF text or ZIP entries. Author credit is always `TechforHuman (@NewtechforLife)` · `Independent Researcher`. | `python3 platform/audit_repo.py` |
| 7 | **Honest status.** A study README carries a validation-status table that separates *measured* / *not run (design only)* / *estimate*. Never mix what was run with what was only designed. | review README table |
| 8 | **Zero cost.** No paid domain, hosting, API or tool. CPU-only, standard library + pytest (optional PyMuPDF for PDF checks). | no paid dependency in code |
| 9 | **Site validator.** Any change under `docs/` must pass the bilingual, links, Scholar-meta and sitemap check with zero errors and zero warnings. | `python3 docs/validate_site.py --strict` |
| 10 | **One combined gate before every commit/push.** | `python3 platform/audit_repo.py` → PASS |
| 11 | **Real-world human value and impact (user instruction, 2026-12-17).** Before selecting or designing any study, explicitly evaluate whether it provides genuine value that benefits humanity and has practical, real-world effect and impact—not mere toy puzzles or incremental churn. State the concrete real-world mechanism, who benefits, and what practical decision or safety outcome changes in the study proposal, README, and report. | explicit value & impact rationale in proposal and README |

---

## 2. After you finish — the self-reinforcing loop (mandatory)

Finishing a study is not done when the PDF compiles. The platform gets stronger only if
you write back what you learned:

1. **Selectively add reusable lessons** to `knowledge/LESSONS_LEARNED.md` (user instruction, 2026-12-18). Before adding an entry, judge whether the defect is **one-off** (specific to this single study's typo, local number, or isolated oversight) or **cross-study / generalizable** (a structural or procedural trap that future studies can hit again). Fix one-off mistakes in the study's own code/manuscript/tests only—do **not** add one-off items to `LESSONS_LEARNED.md`. Add only generalizable rules using the entry format:
   `### L-<next id> · <short title> (<study>, <date>)` with **Symptom / Root cause /
   Defence rule**. It must be a real, reusable defect or trap — not a generic platitude.
   If no new cross-study lesson emerged, extend an existing entry or leave `LESSONS_LEARNED.md` unchanged and state why.
2. **Update `knowledge/RESEARCH_INDEX.json`**: add the new artefact (or update the entry)
   with `id`, `title`, `question`, `key_numbers`, `limitations`, `validation` (measured /
   not_run / estimate), `open_gaps`, `artefacts`, `updated`. Keep the JSON valid and all
   paths real.
3. If the study is public, add its card and paper page in `docs/` (see
   `knowledge/METHODS_AND_TOOLS.md` §8) and update `README.md` / `README.ko.md`.
4. Run `python3 platform/audit_repo.py` and commit only on **PASS**.

This is the loop: **read index + lessons → run study → find and fix defects → write
lesson + update index → next study starts smarter.** An agent that skips step 1–2 breaks
the loop; do not merge such work.

---

## 3. Starting a new study

```bash
python3 platform/new_study.py --slug my-new-study --title "Short title" \
    --question "The research question in one sentence?"
```

This creates `studies/<YYYY-MM>-<slug>/` with the standard skeleton:
`README.md`, `README.ko.md`, `tests/`, `src/check_numbers.py`, `AUDIT_CHECKLIST.md`.
Fill `AUDIT_CHECKLIST.md` as you go; every box must be ticked or explicitly waived in
writing before release. Put the study under `studies/<YYYY-MM>-<slug>/` (one study = one
folder) and keep it self-contained: it must not import another study's code.

Folder conventions: `src/` (code), `tests/` (pytest), `results/` (regenerable JSON/CSV +
one part file per run), `figures/` (PNG previews), `latex/` or `paper/` (LaTeX source,
macros, generated tables, compiled PDF), `manuscript_kr.md` (Korean summary),
`*_package.zip` (the public package, byte-identical to the folder's package files).

---

## 4. Committing and pushing

- Commit prefixes: `study(<slug>): ...`, `docs: ...`, `site: ...`, `platform: ...`.
- Before commit: `python3 platform/audit_repo.py` must print PASS and exit 0.
- Public repository: everything you write is visible to anyone, under the user's name.
  Never commit caches (`__pycache__/`, `.pytest_cache/`), LaTeX auxiliary files, secrets,
  or third-party full texts (link to them instead).
- Push to `main` only after the audit passes; GitHub Pages serves `docs/` directly.

---

## 5. Output style for research claims

- When reporting research results to the user, start with these three concise items:
  `1. 연구주제`, `2. 연구목적`, `3. 결론` (user instruction, 2026-12-16). Write `3. 결론` in
  plain, everyday language that anyone can easily understand without jargon or formula walls
  (user instruction, 2026-12-17).
- Every number carries a grade: `[A]` verified in a primary source/repository, `[B]`
  official documentation, `[해석]` interpretation, `미확인` unconfirmable.
- Report failed or contradictory results; never quietly drop a cell or a seed that
  disagrees with the headline.
- When a claim is corrected, say what was withdrawn and why (see the R3 corrections page).

---

*Korean one-line summary: 이 파일은 어떤 AI 에이전트가 TH-Lab에서 작업하든 가장 먼저 읽는
표준 프로토콜입니다. 착수 전 `knowledge/RESEARCH_INDEX.json`·`LESSONS_LEARNED.md`를 읽고,
실행 규칙 10개를 지키며, 완료 후 `LESSONS_LEARNED.md`에 교훈 1건 이상 추가·`RESEARCH_INDEX.json`
갱신·`platform/audit_repo.py` PASS까지 마쳐야 합니다.*
