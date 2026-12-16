# AUDIT_CHECKLIST.md — release checklist for this study

Tick every item or write the reason for the waiver. The same rules are in `AGENTS.md`
(§1) and the evidence behind each one is in `knowledge/LESSONS_LEARNED.md`.

## Before starting
- [x] Read `knowledge/RESEARCH_INDEX.json` and `knowledge/LESSONS_LEARNED.md`
- [x] Read `knowledge/METHODS_AND_TOOLS.md`; question is an open gap or extends a limitation
  (no prior TH-Lab study addresses reward hacking / Goodhart collapse)
- [x] `README.md` and `README.ko.md` filled: one-sentence question, artefacts, validation table, reproduce, limitations

## Execution
- [x] Bibliography checked against publisher pages / arXiv API (all authors, title, year, DOI/arXiv)
  — 24 arXiv entries generated from `export.arxiv.org` API records (2026-12-16), all authors in
  order; Goodhart (1984) and Altman (1999) checked against Crossref
  (DOIs 10.1007/978-1-349-17295-5_4 and 10.1201/9781315140223)
- [x] Back up every `@misc` arXiv entry with the arXiv API record; no `@misc` with a partial author list
- [x] Deterministic seeds; one resumable JSON per condition; `--merge` reproducible byte for byte
  (SHA-256 of merged JSON `259d5481…7bc91264c0` on re-merge)
- [x] Reported policy is the Polyak mean of the last half of the iterations, not the final
  iterate (`avg_count = T - T/2`; regression test `test_polyak_averages_last_half_not_last_iterate`);
  all 115 PrefProxy-MDP conditions re-run after the placement fix — comparison in
  `polyak_fix_comparison.md`, pre-fix summaries in `results/polyak_lastiter_reference.json`
- [x] Unit tests for every theoretical identity, update rule, index definition and boundary case
  (`python3 -m pytest -q tests` → 52 passed)
- [x] Benchmark values evaluated at both ends to catch index-direction mistakes
  (oracle / unconstrained / random baselines; thresholds checked on both sides)
- [x] Prose definitions match the implementation (metrics, exception cell lists, counts)
  — e.g. the greedy-loop outlier at d=4 (1 of 30 seeds, cost 19.13) is reported in the text;
  the d=0.1 CMDP row's 83.5% budget violation and its role as the source of the 0.0118 maximum
  deviation are stated in the text, table footnote and caption, and the 2.7% violation at
  d=0.25 is stated too

## Number audit and build
- [x] `python3 src/check_numbers.py --json` → PASS, 0 mismatches (regeneration, claims, PDF text, macro-digit typos)
  — 284 macros, 13 tables, 284/284 claims, 284/284 in the 21-page PDF, 0 typos, 0 unused macros
- [x] `tectonic -X compile latex/main.tex` with zero Overfull boxes and no undefined references
  — **Missing character 0**, no package/font warnings (en-dash at former line 397 was replaced by
  `--`); only remaining stderr line is the environmental "Fontconfig error: Cannot load default config file"
- [x] No generated log/aux files committed; engine named correctly (Tectonic)
- [x] Numbers on the local paper page spot-checked in `docs/validate_site.py`
  — local `docs/` page/card/sitemap/validator prepared and passing --strict (no live deployment)

## Independent verification
- [x] Third-party agent re-runs the package in an isolated copy (tests, audit, compile, saved-seed replay)
  — report `independent_verification_report.md` (2026-12-16), 7.5/10, 0 fatal, 4 major, 7 minor;
  the agent is an **AI system**, so this is automated reproduction and auditing, not human peer review
- [ ] Human peer review (referee, editor, external expert)
  — WAIVED: not performed; the paper states this explicitly in the limitations and the AI use
  disclosure, and the validation table separates "AI verification" from "human peer review"
- [x] Adversarial review of maths, code, bibliography, index definitions, prose vs code
  — M1 (Theorem 5(iii)/Corollary counterexample d=1.95, 1.99; d_nc=1.886 separated from d_c=2),
  M2 (macro context at eta=0.5), M3 (finite-beta zero crossings 0.882/0.999/1.000),
  M4 (d=0.1 constraint violation disclosed), m1–m7
- [x] Every fatal/major/minor defect fixed and recorded in `knowledge/LESSONS_LEARNED.md`
  — all 11 fixed; lessons L-17–L-20 added
- [x] Deterministic replay diff recorded (e.g. max abs difference 0.0, merged JSON hash)
  — independent verifier re-ran 5 representative conditions over all 30 saved seeds: max abs
  difference 0.0; the verifier saw a byte-identical merged JSON at the time of its run
  (`1073db94…d8067aa3`). After the Polyak-averaging fix of the present revision the results
  legitimately change, and two consecutive `--merge` runs now agree byte for byte at
  `259d5481…7bc91264c0`

## Privacy and package hygiene
- [x] Personal-data / internal-path scan 0 hits in text, PDF text and ZIP entries
  (`python3 platform/audit_repo.py` → 0 hits)
- [x] Author credit `TechforHuman (@NewtechforLife)` · `Independent Researcher`
- [x] ZIP rebuilt after final fixes; entry bytes equal folder files; `zipfile.testzip() is None`
  — `independent_verification_report.md` and `writeback/` are excluded from the public ZIP
- [x] No `__pycache__`, `.pytest_cache`, LaTeX logs or third-party full texts committed

## Publishing and write-back (the loop)
- [x] Site (local): card, paper page (Scholar meta, bilingual parity, KO/EN toggle), assets, sitemap;
  `python3 docs/validate_site.py --strict` 0 errors / 0 warnings
  — prepared locally only; **no push, no GitHub Pages deployment** (user instruction)
- [x] `knowledge/LESSONS_LEARNED.md` gains at least one new lesson (L-17–L-20)
- [x] `knowledge/RESEARCH_INDEX.json` updated (entry S3, key numbers, limitations, validation, open gaps, artefacts, updated)
- [x] `python3 platform/audit_repo.py` → PASS
- [ ] Commit with prefix `study(<slug>): ...` and push `main`
  — NOT DONE: user changed the instruction to stop deployment and ask for confirmation again;
  all changes are left in the working tree locally
