# AUDIT_CHECKLIST.md — release checklist for Study 16 (human–AI co-evolution thresholds)

Every item is ticked or its waiver is written out. This release was completed locally and
**one third-party adversarial audit was performed on 2026-12-19 (8.5/10: 0 critical,
1 major, 16 minor); every finding is fixed (`audit_response.md`)**. A further re-audit of
the revised version and human peer review have not been performed and are recorded as
not run rather than claimed.

## Before starting
- [x] Read `knowledge/RESEARCH_INDEX.json`, `knowledge/LESSONS_LEARNED.md` (L-01–L-106) and
      `knowledge/METHODS_AND_TOOLS.md`; the question is an open gap: S6 (sycophancy) and
      S9 (model collapse) each model one half of the loop, none models the two-way user–AI
      co-evolution with a fold and intervention thresholds.
- [x] `README.md` and `README.ko.md` filled: one-sentence question, artefacts, validation
      table, reproduce, limitations, rule-11 value statement, AI use disclosure.
- [x] `manuscript_kr.md` top summary uses the three required items (연구주제 / 연구목적 /
      결론) and the 결론 is written in plain everyday language without formulas or jargon.

## Execution
- [x] Bibliography checked against primary records: 25 entries (2 arXiv eprints, 23 DOI),
      all 25 matched and all 25 cited (`src/verify_bib.py` → PASS; raw records in
      `results/bib_verification.json`, bound to the SHA-256 of `refs.bib` and `main.tex`).
- [x] Deterministic seeds; one resumable JSON per condition (210 parts); every part
      records `code_sha256`, `condition_sha256`, `part_sha256` and the run constants;
      `--check` and `--merge` refuse a stale or edited part (tamper tests in `tests/`).
- [x] `--force` re-run of all 210 conditions after the last code change; merged JSON
      byte-identical on re-merge, SHA-256
      `6c43767dd0cf31664e4f16957bc187e8542ef420d8d5490d3641eb7df076c946`.
- [x] Unit tests for every closed form, the fold curve and its inverses, the stability
      edge, the escape and tipping thresholds, the onset/lock-in thresholds, the combined
      boundary and monotonicity, the KKT conditions and corners, the provenance gates and
      the stored results (`python3 -m pytest -q tests` → 45 passed).
- [x] Every theoretical identity verified by an independent route
      (`src/verify_theory.py` → 11/11 groups, 2412 checks).
- [x] Boundary cases: tricritical point, $c_2\le1/3$ (no fold), $c_0\ge1$ (no echo-block
      removal), corners $B=0$ and $B\ge\sum c_i$, inactive levers at small budget,
      bistability window edges, and the near-separatrix slow-return regime.
- [x] Prose definitions match the implementation (gain definitions, lever effects, which
      gain each lever moves, active set, sign of the small-budget gain); the ordering
      statement $d^\star<c^\star<e^\star<b^\star$ is asserted in a test (L-78, L-83).
- [x] Residuals are reported as a sign-consistent bias, not as Monte-Carlo noise
      (L-88): locked branch $-2.4\times10^{-4}$ (A, 73% negative) and $-6.5\times10^{-4}$
      (B, 100% negative); neutral-state noise floor up to 0.0157.
- [x] Part provenance: code, condition and payload SHA-256; condition hash re-derived from
      the part's own hyper/theory/seed; resealed-hyper tamper test. The seals are unkeyed:
      a re-sealed measurement edit is a documented limitation, not detected.

## Number audit and build
- [x] `python3 src/check_numbers.py --json` → PASS, 0 mismatches: 106 macros, 0 unused,
      10 regenerated tables, 22-page PDF, 18 formula claims, bibliography and provenance
      gates.
- [x] `tectonic -X compile latex/main.tex` with zero warnings, zero Overfull/Underfull
      boxes, no undefined references and no BibTeX warnings (kept `latex/main.log`).
- [x] Log/aux/blg files excluded from packaging; engine named correctly (Tectonic);
      portable command documented (no absolute path).
- [x] Figures regenerated after the last results change and all 6 inspected visually
      (`read_file` on every PNG): labels, axes, legends, threshold lines, and the
      hysteresis loop verified to jump at $R_c=1$ upward and at $c_0^{\rm sn}$ downward.
- [x] Prose numbers are macros or inside math; the only non-macro numeric identifier is
      written through a preamble macro (`\shahash`), see L-89.

## Independent verification
- [x] Third-party adversarial audit by an independent agent — **performed 2026-12-19**,
      isolated copy, **8.5/10** (0 critical, 1 major M-01, 16 minor m-01–m-16, conditionally
      public pending the M-01/m-01/m-02 text fixes). Every finding fixed; point-by-point
      response in `audit_response.md`; report in `independent_verification_report.md`.
- [ ] Re-audit of the revised version by an independent agent — **not performed**.
- [ ] Adversarial review of maths, code, bibliography by an outside human reviewer —
      **not performed**.
- [ ] Human peer review — **not performed**.
- [x] Author-side independent-route verification recorded: 11 groups, 2412 checks
      (`results/theory_verification.json`); Monte-Carlo spot check within 1.25 standard
      errors. These are not a substitute for the three un-run items above.
- [x] Post-audit fixes: manuscript status line and macro leak (M-01, m-01), README/index
      branch residual (m-02), Proposition 1(i)/(ii)/(iii), 3(i), 4(b), 5 and appendix
      wording (m-03–m-09), Figures 2, 4 and 6 (m-10–m-12, m-14), non-vacuous upward
      hysteresis sweep and tighter tolerances (m-13, m-15), abstract/model wording (m-16).
      All gates re-run after the fixes (Section 3 of `audit_response.md`).

## Packaging
- [x] Public package ZIP built (`human_ai_coevolution_polarization_package.zip`), single
      top-level folder, sorted entries, fixed timestamps, byte-identical to the folder,
      `zipfile.testzip()` clean; includes `independent_verification_report.md` and
      `audit_response.md`.
- [x] Privacy and internal-path scan = 0 hits (`python3 platform/audit_repo.py` → PASS).
- [x] `knowledge/RESEARCH_INDEX.json` entry `S16` added (key numbers, limitations,
      validation, open gaps, artefacts); `knowledge/LESSONS_LEARNED.md` extended with
      cross-study lessons only (L-105, L-106; L-50 and L-67 extended) — no one-off typos
      recorded.
- [x] Public site (`docs/`) updated for public release: Study 16 paper page, hub card,
      sitemap, header navigation; `docs/validate_site.py --strict` and
      `platform/audit_repo.py` PASS.
