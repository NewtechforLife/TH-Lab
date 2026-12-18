# AUDIT_CHECKLIST.md — release checklist for Study 13 (shared-memory / tool-agent contamination)

Every item is ticked or its waiver is written out. This release was completed locally and then
revised after the first third-party adversarial audit of the earlier version (report:
`independent_verification_report.md`; response: `audit_response.md`), which found 0 critical,
3 major and 11 minor defects. All of them are fixed in this revision. A re-audit of the
revised version and human expert review are **not performed** and are recorded as such
rather than claimed.

## Before starting
- [x] Read `knowledge/RESEARCH_INDEX.json`, `knowledge/LESSONS_LEARNED.md` (L-01–L-83) and
      `knowledge/METHODS_AND_TOOLS.md`; the question extends the open gap on multi-agent /
      memory contamination (not covered by R1–S12).
- [x] `README.md` and `README.ko.md` filled: one-sentence question, artefacts, validation
      table, reproduce, limitations, rule-11 value statement, AI use disclosure.

## Execution
- [x] Bibliography checked against primary records: 27 entries (20 arXiv eprints, 7 DOI),
      all 27 matched and all 27 cited (`src/verify_bib.py` → PASS; raw records in
      `results/bib_verification.json`, bound to the SHA-256 of `refs.bib` and `main.tex`).
- [x] Deterministic seeds; one resumable JSON per condition (112 parts); `--merge`
      reproducible byte for byte (two `--force` runs after the fix identical, SHA-256
      `370072dbff01d99d204d38334ae52d30e9dde1da57423fe518ebed71575f28c5`).
- [x] Unit tests for closed forms, thresholds, frontier, branching, degenerate boundaries
      ($\tau b=0$, $\pi_0=0$), simulators and results
      (`python3 -m pytest -q tests` → 38 passed).
- [x] Every theoretical identity verified by an independent route
      (`src/verify_theory.py` → 11/11 groups, 621 checks).
- [x] Boundary cases: $R=0$, $L=0$, $R=1$, $\tau_0\ge1$ and $\pi_0\ge1$ no-go regions,
      threshold values from both sides, all levers active vs boundary active sets.
- [x] Prose definitions match the implementation (shares, critical thresholds, active-set
      order, tolerances).
- [x] Part provenance: every part records code SHA-256, condition SHA-256 and run constants;
      `--check` and `--merge` refuse a stale part (LESSONS L-81).

## Number audit and build
- [x] `python3 src/check_numbers.py --json` → PASS, 0 mismatches: 89 macros, 0 unused,
      10 regenerated tables, 19-page PDF, 20 formula claims (16 display formulas + 4
      general-$r$ inline cost formulas; 9 gates).
- [x] `tectonic -X compile latex/main.tex` with zero warnings, zero Overfull/Underfull boxes,
      no undefined references and no BibTeX warnings.
- [x] Generated log/aux/blg files removed before packaging (the ZIP excludes them); engine
      named correctly (Tectonic).
- [x] Figures regenerated after the last results change, all 7 inspected visually
      (`read_file` on every PNG): labels, axes, legends, thresholds checked.
- [x] Prose numbers are macros or inside math; each comparison/containment claim in the text
      checked by a test where it is load-bearing (L-78, L-83).

## Independent verification
- [x] **Third-party adversarial audit of the earlier version RUN (2026-12-18).**
      `independent_verification_report.md`: score 8.0/10, 0 critical, 3 major (M-1 general-$r$
      $K_S(r)$ misprint and missing inline formula claim; M-2 broken $\tau+\pi=1$ Lyapunov
      sentence; M-3 missing $\theta_w\theta_r$ scope) and 11 minor (m-1–m-11); all defects
      fixed in this revision, see `audit_response.md`.
- [ ] Re-audit of the revised version by an independent agent — **not performed** (the one
      audit covered the earlier version).
- [ ] Adversarial review of maths, code, bibliography by an outside human reviewer — **not
      performed**.
- [ ] Human peer review — **not performed**.
- [x] Author-side independent-route verification recorded: 11 verifier groups, 621 checks,
      independent SLSQP vs KKT cost difference below $10^{-10}$, branching Monte-Carlo
      cross-check, replay of a stored condition from its seed (test).

## Privacy and package hygiene
- [x] Personal-data / internal-path scan 0 hits in text, PDF text and ZIP entries
      (`python3 platform/audit_repo.py` → AUDIT PASS).
- [x] Author credit `TechforHuman (@NewtechforLife)` · `Independent Researcher`.
- [x] ZIP built with `src/build_package.py`: single top-level folder, sorted entries, entry
      bytes equal folder files, `zipfile.testzip() is None`; no caches, logs or LaTeX
      auxiliary files.
- [x] No third-party full texts redistributed (bibliography only links via arXiv/DOI records).

## Publishing and write-back (the loop)
- [ ] Public site (`docs/`) card / paper page / assets — **not done** (out of scope for this
      local-only task; docs must not be modified).
- [x] `knowledge/LESSONS_LEARNED.md`: cross-study lessons added (L-84, L-85, and L-86–L-88
      from this audit: general-$r$ inline formula claims, degenerate quadratic coefficient,
      systematic-bias attribution; plus an extension of L-83 for caption/figure prose).
- [x] `knowledge/RESEARCH_INDEX.json`: S13 updated locally, with the first third-party audit
      marked as run and the re-audit / human review marked as not performed.
- [x] `python3 platform/audit_repo.py` → AUDIT PASS.
- [ ] Commit and push — **not done** (local-only task; `TH-Lab/docs/` untouched).
