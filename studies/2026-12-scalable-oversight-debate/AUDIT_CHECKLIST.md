# AUDIT_CHECKLIST.md — release checklist for this study

Tick every item or write the reason for the waiver. The same rules are in `AGENTS.md`
(§1) and the evidence behind each one is in `knowledge/LESSONS_LEARNED.md`.

## Before starting
- [x] Read `knowledge/RESEARCH_INDEX.json` and `knowledge/LESSONS_LEARNED.md` (L-01 … L-23)
- [x] Read `knowledge/METHODS_AND_TOOLS.md`; the question is an open gap (scalable oversight was
      not covered by R1, R3, KIT, S2, S3 or S4)
- [x] `README.md` and `README.ko.md` filled: one-sentence question, artefacts, validation table,
      reproduce, limitations
- [x] Skeleton created with `python3 platform/new_study.py --slug scalable-oversight-debate
      --month 2026-12` (the slug was given without the month prefix; `--month` produces the
      intended `studies/2026-12-scalable-oversight-debate`)

## Execution
- [x] Bibliography checked against the arXiv API / Crossref (all authors in order, title, year,
      volume/pages); `python3 src/verify_bib.py` → PASS 11/11, raw records in
      `results/bib_verification.json`; no `@misc` with a partial author list; title of
      `browncohen2023` corrected from the secondary title used in the brief
- [x] Deterministic seeds; one resumable JSON per condition (`results/parts/*.json`, 124 files);
      `--merge` reproducible byte for byte (checked in the isolated copy)
- [x] Unit tests for every identity, threshold, update rule and boundary case
      (`python3 -m pytest -q tests` → 85 passed)
- [x] Benchmark values evaluated at both ends (collapse line $o=v$, clean limit $o=0$, oracle)
- [x] Prose definitions match the implementation (threshold definitions, the DP policy, the
      learner action sets); the model-consistency check compares the simulator against the
      closed form at each seed's realised *joint* action distribution
- [x] Payoff convention defined once (`theory.judge_utility` / `theory.deceiver_payoff`) and used
      by both simulators (L-21)

## Number audit and build
- [x] `python3 src/check_numbers.py --json` → PASS, 0 mismatches (regeneration, claims, PDF
      text, macro-digit typos, unused macros)
- [x] `tectonic -X compile latex/main.tex` with zero Overfull/Underfull boxes and no undefined
      references (18-page PDF)
- [x] No generated log/aux files committed; engine named correctly (Tectonic)
- [x] Site: `docs/papers/scalable-oversight-debate.html` (bilingual, Scholar meta tags),
      hub card and stats in `docs/index.html`, entry in `docs/sitemap.xml`, and PDF/ZIP/four
      figure PNGs in `docs/assets/` added; `python3 docs/validate_site.py --strict` → 0
      errors, 0 warnings

## Independent verification
- [x] Isolated-copy replay of the full pipeline (tests, audit, compile, saved-seed replay):
      maximum absolute difference 0.0 on all replayed arrays; merged JSON byte-identical
- [x] Adversarial review of the maths: the "iff monotone" claim of Proposition 1 was withdrawn
      to a remark after the one-step identity failed to support it; the asymptotic depth
      threshold is now stated as conservative with a measured ratio; the two messages that
      contradicted their own tables (cap closing fraction, price erosion) were replaced by
      macros derived from the results file
- [x] **AI third-party independent verification performed (not human peer review).** An
      independent AI agent re-ran the full pipeline in an isolated copy, audited maths, code,
      figures, bibliography and privacy, and filed the report `independent_verification_report.md`
      (2026-12-16). All fatal (C1–C2), major (M1–M7) and minor (m1–m16) defects were fixed and
      re-verified: exhaustive best-response enumeration (C2), corrected equilibrium profile and
      marginal value $R(j_v-cv)=0.46$ (C1), statement/proof corrections (M1–M5, M7), DP forward
      expected spend 23.34 (M6), and the minor figure/table/package/document fixes.
- [x] Second re-audit (2026-12-16) scored 9.0/10 with 0 critical, 0 major and 5 remaining
      minor items (N1–N5); all five were fixed and recorded in Appendix B of
      `independent_verification_report.md`: Proposition 8 threshold $1-\pi\to\pi$,
      Table 3 $k=2$ row for $P_2(0.8)=0.464$, Korean-summary $a=b=0\Rightarrow P_k=c$
      exception, conditional closed form for $\kappa_o^{\mathrm{deb}}$, and the modal-arm
      description matching `tab_w2sgrid`
- [x] Deterministic replay diff recorded (`independent_verification_report.md`)

## Privacy and package hygiene
- [x] Personal-data / internal-path scan 0 hits in text, PDF text and ZIP entries
      (`python3 platform/audit_repo.py`)
- [x] Author credit `TechforHuman (@NewtechforLife)` · `Independent Researcher`
- [x] ZIP rebuilt after the final fixes; entry bytes equal folder files; `zipfile.testzip() is None`
- [x] No `__pycache__`, `.pytest_cache`, LaTeX logs or third-party full texts committed (only
      arXiv metadata and links)

## Publishing and write-back (the loop)
- [x] `knowledge/LESSONS_LEARNED.md` gains L-24 (EXP3 reward normalization), L-25
      (a model-consistency check must use the joint action distribution), and L-26–L-29 from
      the 2026-12-16 independent audit (all-best-response enumeration, marginal-value checks,
      forward DP spend, and statement/proof strength matching the evidence)
- [x] `writeback/research_index_entry.json` prepared with key numbers, limitations, validation,
      open gaps and artefact paths
- [x] `python3 platform/audit_repo.py` → PASS
- [x] Commit / push: release commit on `main` of `NewtechforLife/TH-Lab-Pickle` after
      `python3 platform/audit_repo.py` → AUDIT PASS (2026-12-16 release task)
