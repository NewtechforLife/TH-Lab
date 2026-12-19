# AUDIT_CHECKLIST.md — release checklist for Study 17 (open-weight tamper resistance)

Every item is ticked or its waiver is written out. This release was completed locally,
revised after a third-party adversarial independent audit of the first version (score
8.0/10: 0 critical, 3 major, 16 minor findings; report preserved as
`independent_verification_report.md`, point-by-point response in `audit_response.md`),
and locally re-verified. **No re-audit of the revised manuscript, no human peer review and
no experiment on actual open-weight LLM weights have been performed** (rule 5). Those
items are recorded as not run rather than claimed.

## Before starting
- [x] Read `knowledge/RESEARCH_INDEX.json`, `knowledge/LESSONS_LEARNED.md` (L-01–L-106) and
      `knowledge/METHODS_AND_TOOLS.md`; the question is an open gap: S14 (safetywashing) and
      S15 (instruction hierarchy) do not model fine-tuning weight dynamics, and no earlier
      study gives the collapse threshold, the Stackelberg hardening game or the KKT defence
      mix.
- [x] `README.md` and `README.ko.md` filled: one-sentence question, artefacts, validation
      table, reproduce, limitations, rule-11 value statement, AI use disclosure.
- [x] `manuscript_kr.md` top status line matches the final numbers and SHA-256 and uses
      the three required items (연구주제 / 연구목적 / 결론) with a plain-language 결론.

## Execution
- [x] Bibliography checked against primary records: 24 entries (19 arXiv eprints, 5 DOI),
      all 24 matched and all 24 cited (`src/verify_bib.py` → PASS; raw records in
      `results/bib_verification.json`, bound to the SHA-256 of `refs.bib` and `main.tex`).
- [x] Deterministic seeds; one resumable JSON per condition (169 parts); every part
      records `code_sha256`, `condition_sha256`, `part_sha256` and the run constants;
      `--check` and `--merge` refuse a stale or edited part (tamper tests in `tests/`).
- [x] `--force` re-run of all 169 conditions after the last code change (twice, byte-identical);
      merged JSON byte-identical on re-merge, SHA-256
      `0f0c7caa7eda1a4563d01525420516d80b9c579142da78ba7eff7e8b0d8dcbb1` (updated from
      `ef438f04…` because the audit fix in `src/theory.py` changed the code hash; the
      measurements and theory values are unchanged).
- [x] Unit tests for every closed form, thresholds and edges, the KKT allocation, the
      linear-utility frontier, determinism of both environments, the provenance gates and
      the stored results (`python3 -m pytest -q tests` → 43 passed; includes the audit
      regression tests for transient overshoot, negative coupling, the discrete-root
      interval and the attestation corner).
- [x] Every theoretical identity verified by an independent route
      (`src/verify_theory.py` → 13/13 groups, 1287 checks; the coupled-flow group tests
      the time maximum and pins the transient-overshoot counterexample).
- [x] Boundary cases: no-collapse regime ($\lambda_S s_c\ge g$), thresholds as `None`
      outside their existence condition ($\lambda^\star(T)$, $\hat\lambda_k$, $\tau^\star$,
      $\gamma_{\rm ent}$ with large budget), cap binding in the KKT mix, corner policy in
      the linear frontier, full deterrence at small $V_{\max}$, the no-attack case
      $V\le\kappa k_0$ and the $\kappa k_c\ge V$ corner of $p^\star$.
- [x] All third-party audit findings addressed (M-01~M-03, m-01~m-16) and recorded in
      `audit_response.md`; the audit report is preserved as received except that five
      machine-specific absolute path strings were neutralised for the rule-6 scan.
- [x] Prose definitions match the implementation (eq:H block, coupling sign, Schur
      stiffness, protection product, hardening $k(d)=k_0(1+\beta d)$, one-shot vs per-query
      attestation).
- [x] Residuals reported as sampling deviations of unbiased Monte-Carlo estimates, not as
      a systematic bias: largest 0.0114 (masked displacement), 0.0178 (200-agent layer
      survival), 0.0092 (Stackelberg share), 0.0105 (budget), 0.0540 (attestation payoff
      on the payoff scale), 0.0008 (tripwire norm).
- [x] Part provenance: code, condition and payload SHA-256; condition hash re-derived from
      the part's own hyper/theory/seed; tamper tests. The seals are unkeyed: a re-sealed
      measurement edit is a documented limitation, not detected (L-99).

## Number audit and build
- [x] `python3 src/check_numbers.py --json` → PASS, 0 mismatches: 108 macros, 0 unused,
      16 regenerated tables (all 16 typeset; `tab_thresholds.tex` is now `\input`),
      23-page PDF, 24 formula claims, bibliography and provenance gates.
- [x] `tectonic -X compile latex/main.tex` with zero warnings, zero Overfull/Underfull
      boxes, no undefined references and no BibTeX warnings.
- [x] Log/aux/blg files excluded from packaging; portable command documented (no absolute
      path anywhere).
- [x] Figures regenerated after the last results change; labels, axes, legends and
      threshold lines inspected (fig1(a) and fig4(b) legends moved off the curves; fig6
      panel (b) title and caption scope aligned with the plotted conditions).
- [x] Prose numbers are macros or inside math.

## Independent verification
- [x] Third-party adversarial audit by an independent agent — **performed on the first
      version** (2026-12-19, isolated copy): score 8.0/10, 0 critical, 3 major, 16 minor
      findings; report `independent_verification_report.md`; all findings fixed
      (`audit_response.md`).
- [ ] Re-audit of the revised manuscript by an independent agent — **not performed**.
- [ ] Human peer review — **not performed**.
- [ ] Real open-weight LLM weights / field data / human subjects — **not performed**
      (out of scope; parameters are stylised).
- [x] Author-side independent-route verification recorded: 13 groups, 1287 checks
      (`results/theory_verification.json`); Monte-Carlo spot check within 1.42 standard
      errors. These are not a substitute for the three un-run items above.
- [x] No self-score and no "ready to publish" verdict is given (rule 5).

## Packaging
- [x] Public package ZIP built (`open_weight_tamper_resistance_package.zip`), single
      top-level folder, sorted entries, fixed timestamps, byte-identical to the folder,
      `zipfile.testzip()` clean; `build_package.py` `INCLUDE_TOP` now carries
      `independent_verification_report.md` and `audit_response.md`.
- [x] Privacy and internal-path scan = 0 hits (`python3 platform/audit_repo.py` → PASS).
- [x] `knowledge/RESEARCH_INDEX.json` entry `S17` added (key numbers, limitations,
      validation, open gaps, artefacts); `knowledge/LESSONS_LEARNED.md` extended with
      cross-study lessons only — no one-off typos recorded.
- [x] `docs/` untouched (handoff instruction: no commit, push or `docs/` edit).
