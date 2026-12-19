# AUDIT_CHECKLIST.md — release checklist for Study 18 (multi-agent cascading failure and circuit breakers)

Every item is ticked or its waiver is written out. This revision addresses every defect of
the first-round third-party adversarial independent verification by a separate agent
(`independent_verification_report.md`; 5 major M-1~M-5 and 15 minor m-1~m-15; actions in
`audit_response.md`), and a separate independent verification agent's Round 2 re-audit of
the revision scored it 9.0/10 (0 critical, 0 major, 0 unresolved; public release possible)
with five new minor items (R2-n1~R2-n5), all closed here. **A third-round re-audit of
those minor fixes, human peer review and any experiment on a real multi-agent deployment
have not been performed**; those items are recorded as not run rather than claimed.

## Before starting
- [x] Read `knowledge/RESEARCH_INDEX.json`, `knowledge/LESSONS_LEARNED.md` and
      `knowledge/METHODS_AND_TOOLS.md`; the question is an open gap: S13 (shared memory/tool
      contamination) and S14 (safetywashing) do not model load, retries, resonance or
      breaker placement, and no earlier study gives a cascade threshold, a Poisson-window
      trip threshold or a cooldown optimum.
- [x] `README.md` and `README.ko.md` filled: one-sentence question, artefacts, validation
      status, reproduce, known limitations, rule-11 value statement, AI use disclosure.
- [x] `manuscript_kr.md` top status line matches the final numbers and SHA-256 and uses
      the three required items (연구주제 / 연구목적 / 결론) with a plain-language 결론.

## Execution
- [x] Bibliography checked against primary records: 25 entries (13 arXiv eprints, 12 DOI),
      all 25 matched and all 25 cited (`src/verify_bib.py` → PASS; raw records in
      `results/bib_verification.json`, bound to the SHA-256 of `refs.bib` and `main.tex`).
- [x] Deterministic seeds; one resumable JSON per condition (167 parts); every part
      records `code_sha256`, `condition_sha256`, `part_sha256` and the run constants;
      `--check` and `--merge` refuse a stale or edited part (tamper tests in `tests/`).
- [x] `--force` re-run of all 167 conditions after the last code change (twice, with 4
      parallel workers, byte-identical); merged JSON byte-identical on re-merge, SHA-256
      `388c08f22d5bb225592c37dfbdc957f727d121f920873ca3ae3228166ca29975`.
- [x] Unit tests for every closed form, thresholds and edges, both environments,
      determinism, the provenance gates and the stored results
      (`python3 -m pytest -q tests` → 40 passed).
- [x] Every theoretical identity verified by an independent route
      (`src/verify_theory.py` → 13/13 groups, 1572 checks, largest residual 2.0e-07 from
      the quadrature group; Monte-Carlo spot check 0.014×100 SE); the tricritical and
      $u_{\min}$ checks now run for all four exponents $(0.5,1,2,3)$ without clamping and
      the saturated-boundary branch of $u_c(\rho)$ ($q_0=1$) is checked explicitly.
- [x] Boundary cases: saturation branch and fold-vs-boundary classification ($r\le1/(\alpha+1)$),
      $N\le C$ (no jitter needed), $\alpha\le1$ for cap 2, cap $R_c$ infinite/zero
      boundaries, percolation subcritical and targeted $k_0^\star$ boundary, trip
      threshold $k^\star=0$ corner, cooldown boundary $c^\star=1$, bulkhead $B^\star=0$ corner,
      and the saturated $r_c=1-\rho/x_q$ branch of Proposition 1(iv).
- [x] Prose definitions match the implementation (load equation, saturation, dephasing,
      percolation, targeted branching $\le k_0-3$, likelihood ratio, cooldown loss,
      capped amplification, bulkhead loss).
- [x] Residuals reported as sampling deviations of unbiased Monte-Carlo estimates; the
      largest (percolation near threshold, 0.0521) and the near-threshold capped fold
      (0.0247) are explained by finite-size noise.
- [x] Part provenance: code, condition and payload SHA-256; the seals are unkeyed digests
      that detect accidental or post-hoc edits, not a re-sealed forgery.

## Number audit and build
- [x] `python3 src/check_numbers.py --json` → PASS, 0 mismatches: 158 macros, 0 unused,
      18 regenerated tables (all 18 typeset), 21-page PDF, 28 formula claims,
      bibliography and provenance gates.
- [x] `tectonic -X compile latex/main.tex` with zero warnings, zero Overfull/Underfull
      boxes, no undefined references and no BibTeX warnings (final `main.log` clean).
- [x] Log/aux/blg files excluded from packaging; portable command documented.
- [x] Figures regenerated after the last results change (`make_figures.py` re-run twice,
      byte-identical; `figures/` and `latex/figures/` synced; fig1 now carries the current
      $r=0.78$ sweep point); axes, legends and threshold lines inspected (4 figures: fold,
      resonance, cascade, frontier).
- [x] Prose numbers are macros or inside math.

## Independent verification
- [x] First-round third-party adversarial independent verification by a separate agent —
      performed 2026-12-19 (`independent_verification_report.md`: 7.5/10, 5 major, 15
      minor); every defect addressed and recorded by item in `audit_response.md`.
- [x] Round 2 independent re-verification of these fixes by a separate agent — performed
      2026-12-19 (`independent_verification_report.md`, Round 2: 9.0/10, 0 critical, 0
      major, 0 unresolved, public release possible; five new minor items R2-n1~R2-n5, all
      closed and recorded in `audit_response.md`).
- [ ] Third-round re-audit of the R2-n1~R2-n5 minor fixes by a separate agent — **not
      performed**.
- [ ] Human peer review — **not performed**.
- [ ] Real multi-agent deployment / production trace / LLM agents / human subjects —
      **not performed** (out of scope; parameters are stylised).
- [x] Author-side independent-route verification recorded: 13 groups, 1572 checks
      (`results/theory_verification.json`). This is not a substitute for the three un-run
      items above.
- [x] No author self-score and no author "ready to publish" verdict is given; the 9.0/10
      score and the "public release possible" verdict are the independent auditor's.

## Packaging
- [x] Public package ZIP built (`multi_agent_cascade_package.zip`), single top-level
      folder, sorted entries, fixed timestamps, byte-identical to the folder,
      `zipfile.testzip()` clean.
- [x] Privacy and internal-path scan = 0 hits (`python3 platform/audit_repo.py` → PASS).
- [x] `knowledge/RESEARCH_INDEX.json` entry `S18` added (key numbers, limitations,
      validation, open gaps, artefacts); `knowledge/LESSONS_LEARNED.md` extended with
      cross-study lessons only — no one-off typos recorded.
- [x] `docs/` updated and published on 2026-12-20: bilingual paper page, hub card,
      sitemap entry and PDF/ZIP/figure assets; `docs/validate_site.py --strict` 0 errors,
      0 warnings; `platform/audit_repo.py` PASS.
