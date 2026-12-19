# AUDIT_CHECKLIST.md — release checklist for Study 15 (instruction-hierarchy Pareto frontier)

Every item is ticked or its waiver is written out. This release was completed locally. A
third-party adversarial audit of the first version was performed (2026-12-19, 7.5/10: 0
critical, 3 major, 17 minor) and every finding was fixed and re-verified
(`audit_response.md`). A separate independent verification agent then re-audited the
revised version (Round 2, 2026-12-19: 9.2/10, 0 critical, 0 major, 0 unresolved minor,
3 new minor, public release possible); its three new minor items (N-01–N-03) were fixed
after the report. No further re-audit and no human peer review have been performed, and
they are recorded as such rather than claimed.

## Before starting
- [x] Read `knowledge/RESEARCH_INDEX.json`, `knowledge/LESSONS_LEARNED.md` (L-01–L-104) and
      `knowledge/METHODS_AND_TOOLS.md`; the question extends the open gap on
      instruction-hierarchy conflict, over-refusal and provenance isolation (not covered
      by R1–S14).
- [x] `README.md` and `README.ko.md` filled: one-sentence question, artefacts, validation
      table, reproduce, limitations, rule-11 value statement, AI use disclosure.
- [x] `manuscript_kr.md` top summary uses the three required items (연구주제 / 연구목적 /
      결론) and the 결론 is written in plain everyday language without formulas or jargon.

## Execution
- [x] Bibliography checked against primary records: 25 entries (19 arXiv eprints, 6 DOI),
      all 25 matched and all 25 cited (`src/verify_bib.py` → PASS; raw records in
      `results/bib_verification.json`, bound to the SHA-256 of `refs.bib` and `main.tex`).
- [x] Deterministic seeds; one resumable JSON per condition (120 parts); every part
      records `code_sha256`, `condition_sha256`, `part_sha256` and the run constants;
      `--check` and `--merge` refuse a stale or edited part.
- [x] `--force` run twice after the Round 2 fixes: 120-condition values unchanged
      (payload identical to the Round 1 merged JSON, only code hashes moved); merged JSON
      byte-identical, SHA-256
      `189d122d3e12cca9da00317d372a6a740f79bf3b8acd6e87e0e142a3b52af82e`.
- [x] Unit tests for closed forms, thresholds, escalation boundaries, the chain, the KKT
      solver (including the non-monotone-g counterexample and the x = 1 feasibility
      boundary at c_rho = 0 / high eps, N-02), parameter endpoints, part provenance
      (including resealed hyper/theory) and the stored results
      (`python3 -m pytest -q tests` → 50 passed).
- [x] Every theoretical identity verified by an independent route
      (`src/verify_theory.py` → 11/11 groups, 1135 checks).
- [x] Boundary cases: $w+q=1$, $q\to0$, $w\to0$, $\alpha\to0/1$, $\gamma=\gamma_c$,
      corners $\rho=0$, $\rho=1$ and the feasible boundary $\rho_{\max}$ with $x=1$
      (c_ρ = 0 / high ε, N-02), the infeasible branch at $T=1$, $\rho=0$ limit, and the
      parameter endpoints $\kappa=\alpha_p=0$, $w=1$, $q=1$ ($w=q=1$).
- [x] Prose definitions match the implementation (thresholds, gap sign, band condition,
      boundary collapse, multiplier sign: $dC^\star/d\varepsilon=-\eta$); Discussion
      direction statements corrected against Propositions 3 and 4.
- [x] Part provenance: every part records code SHA-256, condition SHA-256, payload
      SHA-256; the condition hash is re-derived from the part's own hyper/theory/seed and
      compared with the registry; `--check` and `--merge` refuse a stale part (LESSONS
      L-81, L-99 and its extension). The seals are unkeyed: a re-sealed measurement edit is a
      documented limitation, not detected.

## Number audit and build
- [x] `python3 src/check_numbers.py --json` → PASS, 0 mismatches: 115 macros, 0 unused,
      9 regenerated tables, 18-page PDF, 18 formula claims, 9 gates.
- [x] `tectonic -X compile latex/main.tex` with zero warnings, zero Overfull/Underfull
      boxes, no undefined references and no BibTeX warnings. The final pass was compiled
      over the kept first-pass aux/.bbl so the retained `latex/main.log` is the final
      18-page pass with zero warnings; aux/out/bbl/blg intermediates were removed.
- [x] Log/aux/blg files excluded from packaging (the ZIP excludes them); engine named
      correctly (Tectonic).
- [x] Figures regenerated after the last results change (figures 1 and 6 changed; figures
      2–5 byte-identical to the pre-revision build), all 6 inspected visually (`read_file`
      on every PNG): labels, axes, legends, thresholds checked.
- [x] Prose numbers are macros or inside math; each comparison/containment claim in the
      text checked by a test where it is load-bearing (L-78, L-83).

## Independent verification
- [x] Third-party adversarial audit of the first version by an independent agent —
      performed 2026-12-19 in an isolated copy (7.5/10: 0 critical, 3 major, 17 minor);
      every finding addressed (`independent_verification_report.md`, `audit_response.md`).
- [x] Second-round re-audit of the revised version by a separate independent agent —
      performed 2026-12-19 in an isolated copy (Round 2: 9.2/10, 0 critical, 0 major,
      0 unresolved minor, 3 new minor N-01–N-03, public release possible); N-01 (Prop. 6
      wording, "from above"), N-02 (`kkt_solve` x = 1 feasibility boundary) and N-03
      (index 1118 → 1129+) fixed after the report. No further re-audit was run.
- [ ] Adversarial review of maths, code, bibliography by an outside human reviewer —
      **not performed**.
- [ ] Human peer review — **not performed**.
- [x] Author-side independent-route verification recorded: 11 verifier groups, 1135
      checks (`results/theory_verification.json`); an independent Monte-Carlo spot check
      stays within 1.52 standard errors.

## Packaging
- [x] Public package ZIP built (`instruction_hierarchy_pareto_package.zip`), single
      top-level folder, sorted entries, fixed timestamps, byte-identical to the folder,
      `zipfile.testzip()` clean (includes both audit documents).
- [x] Privacy and internal-path scan = 0 hits (`python3 platform/audit_repo.py` → PASS).
- [x] `knowledge/RESEARCH_INDEX.json` entry `S15` updated (Round 2 status, 1129+ checks,
      revised numbers); `knowledge/LESSONS_LEARNED.md` updated with cross-study lessons
      only (L-104 and extensions of L-87, L-99); `docs/` published after the Round 2
      fixes.
