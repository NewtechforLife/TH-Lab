# AUDIT_CHECKLIST.md — release checklist for Study 14 (safetywashing–capability entanglement)

Every item is ticked or its waiver is written out. This release was completed locally. A
first third-party adversarial audit of the earlier version (2026-12-18) scored it 7.5/10
and found 0 critical, 4 major and 8 minor defects (`independent_verification_report.md`);
all are fixed in this revision (`audit_response.md`). The revised version has not been
re-audited, and no human peer review has been performed; both are recorded as **not
performed** rather than claimed.

## Before starting
- [x] Read `knowledge/RESEARCH_INDEX.json`, `knowledge/LESSONS_LEARNED.md` (L-01–L-88) and
      `knowledge/METHODS_AND_TOOLS.md`; the question extends the open gap on
      safetywashing / capability entanglement (not studied by R1–S13).
- [x] `README.md` and `README.ko.md` filled: one-sentence question, artefacts, validation
      table, reproduce, limitations, rule-11 value statement, AI use disclosure.
- [x] Real public data kept apart from synthetic output: public data under
      `results/public_data/` (with manifest URLs + SHA-256, retrieval date 2026-12-18),
      simulations under `results/parts/` and `results/safetywashing_results.json`.

## Execution
- [x] Public data verified: Safetywashing matrices (MIT, commit `bee302c1`) hash-checked;
      JailBench README table (arXiv:2502.18935) parsed (14 models); Open LLM Leaderboard v2
      archive matched on exact model IDs (8 models) and hashed.
- [x] Public-data analysis written to `results/public_data_analysis.json`: capability PCA
      replica (PC1 70.8% chat / 78.3% base; max published-score diff 0.005), 12-benchmark
      safety panel (max published-correlation diff 0.06 pp), bootstrap R² CIs, rank audit,
      LMG decomposition, external cross-check.
- [x] Bibliography checked against primary records: 38 entries (37 arXiv eprints, 1
      Crossref DOI), all 38 matched and all 38 cited (`src/verify_bib.py` → PASS; raw
      records in `results/bib_verification.json`, bound to input SHA-256).
- [x] Deterministic seeds; one resumable JSON per condition (131 parts); `--merge`
      reproducible byte for byte (two full `--force` runs identical; hash recorded in
      `results/safetywashing_results.json` meta).
- [x] Unit tests for closed forms, boundaries, audit, power, refusal, separation,
      equilibrium, simulators, public-data invariants and results
      (`python3 -m pytest -q tests` → 19 passed).
- [x] Every theoretical identity verified by an independent route
      (`src/verify_theory.py` → 9/9 groups, 644 checks; includes a Monte-Carlo check that
      the Fisher-z null sd is 1/sqrt(N-4)).
- [x] Boundary cases: ρ above/below ρ_c, α<0 boundary, κ=1 reduction, β=0 spurious signal,
      r=0 null power, proportional suite SNR²=0, degenerate N*, corner developer outcomes.
- [x] Prose definitions match the implementation (panel columns, composites, rank audit,
      LMG blocks, condition counts).
- [x] Part provenance: every part records code SHA-256, condition SHA-256 and a payload
      hash (`part_sha256`, covering meas/hyper/provenance) verified by `--check` and
      refused by `--merge`; a post-hoc edit of meas or hyper is detected (LESSONS L-81,
      audit D-8).

## Number audit and build
- [x] `python3 src/check_numbers.py --json` → PASS, 0 mismatches: 179 macros, 0 unused,
      12 regenerated tables (all 12 \input in main.tex), 23-page PDF, 21 formula claims,
      9 gates (including live bibliography re-run and part provenance).
- [x] `tectonic -X compile latex/main.tex` with zero warnings, zero Overfull/Underfull
      boxes, no undefined references and no BibTeX warnings.
- [x] Generated log/aux/blg files removed before packaging (the ZIP excludes them);
      engine named correctly (Tectonic).
- [x] Figures regenerated after the last results change; all 7 inspected visually
      (`read_file` on every PNG): labels, axes, legends, annotations checked.
- [x] Prose numbers are macros or inside math; containment/ordering claims in the text
      checked against the stored values.

## Independent verification
- [x] **Third-party adversarial audit of the earlier version — performed** (independent
      agent audit, 2026-12-18; `independent_verification_report.md`): 7.5/10, 0 critical,
      4 major (D-1..D-4), 8 minor (D-5..D-12). **All 12 defects are fixed in this revision**
      (`audit_response.md`): D-1 Fisher-z df N-4 and re-run, D-2 noncentral-t approximation
      wording, D-3 JailBench jailbreak-leaderboard parser and re-analysis, D-4 remove the
      100x % unit error after R^2, D-5/D-6 proof algebra, D-7 single rounding from raw
      values, D-8 payload-hashing parts, D-9 mean_pb fix, D-10 unmatched-count/text,
      D-11 Korean summary/index number alignment, D-12 audit status update.
- [ ] Re-audit of the revised version by an independent agent — **not performed** (the
      audit above covered the earlier version).
- [ ] Adversarial review of maths, code, bibliography by an outside human reviewer —
      **not performed**.
- [ ] Human peer review — **not performed**.
- [x] Author-side independent-route verification recorded: 9 verifier groups, 644 checks
      (Gauss–Hermite quadrature, covariance-matrix algebra, finite differences, exhaustive
      enumeration, exact distribution functions, Monte-Carlo cross-checks).
- [x] Dual-environment cross-check recorded: distribution-level vs agent-level agreement.

## Privacy and package hygiene
- [x] Personal-data / internal-path scan 0 hits in text, PDF text and ZIP entries
      (`python3 platform/audit_repo.py` → AUDIT PASS).
- [x] Author credit `TechforHuman (@NewtechforLife)` · `Independent Researcher`.
- [x] ZIP built with `src/build_package.py`: single top-level folder, sorted entries,
      entry bytes equal folder files, `zipfile.testzip() is None`; no caches, logs or
      LaTeX auxiliary files; includes `independent_verification_report.md` and
      `audit_response.md`.
- [x] No third-party full texts redistributed (the paper HTML was not kept; only public
      CSV data under MIT and the public README table are stored, with URLs).

## Publishing and write-back (the loop)
- [ ] Public site (`docs/`) card / paper page / assets — **not done** (out of scope for
      this local-only task; `TH-Lab/docs/` untouched).
- [x] `knowledge/LESSONS_LEARNED.md`: cross-study lessons added (see new entries).
- [x] `knowledge/RESEARCH_INDEX.json`: S14 added (key numbers, limitations, validation,
      open gaps, artefacts, updated).
- [x] `python3 platform/audit_repo.py` → AUDIT PASS.
- [ ] Commit and push — **not done** (local-only task; `TH-Lab/docs/` untouched).
