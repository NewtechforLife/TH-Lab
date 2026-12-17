# AUDIT_CHECKLIST.md — release checklist for Study 9

Tick every item or write the reason for the waiver. The same rules are in `AGENTS.md`
(§1) and the evidence behind each one is in `knowledge/LESSONS_LEARNED.md`.

Published 2026-12-17 as Study 9 of the static site and pushed to `NewtechforLife/TH-Lab-Pickle`
`main` (paper page, PDF, package, figures, hub card, sitemap and site validator updated in the
same commit). Second pass: every defect of the independent verification report
(`independent_verification_report.md`: 3 major, 13 minor, 6 cross-document contradictions)
applied and every gate re-run.

## Before starting
- [x] Read `knowledge/RESEARCH_INDEX.json` and `knowledge/LESSONS_LEARNED.md` (L-01…L-58)
- [x] Read `knowledge/METHODS_AND_TOOLS.md`; the question extends the open gaps of
      S6 (sycophancy loop) and S3 (reward hacking) into two new maps
- [x] `README.md` and `README.ko.md` filled: one-sentence question, artefacts,
      validation table, reproduce, limitations

## Findings of the independent audit (second pass)
- [x] **D1** — antiderivative constant `V/(2 a^2 s)` → `V/(2 a^2)` in the appendix and in
      `theory.G_antiderivative`; `verify_theory.G_quadrature` and the unit suite now carry
      `s in {0.6, 1.5, 2.0}`; L-52 corrected (`c2^2/2`, not `c2/2`)
- [x] **D2** — representative ceiling: `G/kappa + g/2 = 4.537` (exact sum 4.540) in the
      abstract, Proposition 7, README, Korean summary and `RESEARCH_INDEX.json`; the integral
      term is named separately (`RcCeilLead` 4.245, half-step `RcCeilHalfTerm` 0.292) and the
      tables and figures use the same definition
- [x] **D3** — `kappa_det` reaches the sampling loop (`env_data.simulate`, two-stage
      detection); `gate_halfdet_v0p50` re-run and now measures 0.9612 against a predicted
      0.9661 at `p_eff = 0.2875`, distinct from `gate_0p50` (0.9797 at `p_eff = 0.525`);
      unit test `test_gate_simulator_uses_kappa_det` asserts the three-way difference
- [x] **M1–M15** — Proposition 2 factor `chi^2_{m-1}/(m-1)` and its drift `delta = 0.0101`
      (half-life 68.4) separated from the biased `delta_b`; gate baseline labelled `p = 0.05`;
      `t_5` tail labelled `p = 0.30`; lineage-vs-mean-path sentence corrected; `1/kappa`
      offset instead of "RcM times"; all 24 bibliography entries cited; simulator statement
      corrected (the data loop takes the target quantile from `theory.py`); final-variance
      comparison made against the predicted path; seed counts (100–400, bandit 8×30,000);
      large-deviation sentence re-pointed; `tests/test_selfmod.py` reference fixed; knife-edge
      condition `s = sigma` stated; `1/(1-v)` scaling conditioned on `G_e = G`
- [x] **C1–C6** — README/README.ko/Korean summary/index: 8 rounds (not 11), 0.0475 (not
      0.0321), 5.94 (not 5.95), 2.974–3.007 (not 2.999–3.007), 40/71 conditions (not 47/64),
      ceiling 4.537 (not 4.245)

## Execution
- [x] Bibliography checked against the arXiv API and Crossref (24/24; `src/verify_bib.py`)
- [x] Back up every `@misc` arXiv entry with the arXiv API record; no partial author list
      (20 entries, all authors in order)
- [x] Deterministic seeds; one resumable JSON per condition; `--merge` byte-identical on
      re-run (`src/check_numbers.py` regenerates tables and macros, not the parts; the parts
      are merged with `sort_keys=True`)
- [x] `python3 src/experiments.py --force` re-ran all 111 conditions after the `env_data` fix
      (27 s); only the half-detector condition and the theory blocks changed
- [x] Unit tests for every theoretical identity, update rule, index definition and boundary
      case (`python3 -m pytest -q tests` → 54 passed)
- [x] Benchmark values evaluated at both ends to catch direction mistakes: the drift at
      `tau → ±inf`, the sign regimes on a grid, `G(-inf) = 0` (also at `s != 1`), `p_min`
      round-trip
- [x] Prose definitions match the implementation (the vocabulary of §2–§3 was written from
      the code; the myopia and crossing statements were rewritten after the first draft was
      refuted by a quadrature check — see LESSONS L-52, L-53, L-56–L-58)

## Number audit and build
- [x] `python3 src/check_numbers.py --json` → PASS, 0 mismatches (201 macros, 17 tables,
      16 formula claims, 0 prose-number mismatches, 0 macro-digit typos)
- [x] `tectonic -X compile latex/main.tex` with zero Overfull boxes and no undefined
      references (21 pages)
- [x] No generated log/aux files inside the package; engine named correctly (Tectonic)
- [x] Numbers on the public site spot-checked in `docs/validate_site.py` — the Study 9 page is
      registered in `PAPERS`, in the PDF/zip asset lists and in the fact table, and
      `--strict` reports 0 errors and 0 warnings

## Independent verification
- [x] A second, independent numerical implementation re-derives every closed form
      (`src/verify_theory.py`, 21 groups: quadrature, chi-square integration, brute-force
      recursions, Monte Carlo) — written by the same agent, which is why the external audit
      below was run
- [x] Third-party agent re-ran the package in an isolated copy — **run** 2026-12-17; its
      report is `independent_verification_report.md` and its findings are the checklist above
- [x] Adversarial review of maths, code, bibliography by an independent agent — **run**
      (same report; 111 conditions re-executed byte-identically, 5 injected mutations all
      caught, figures re-generated)
- [x] Every fatal/major/minor defect fixed and recorded as new lessons — L-52 corrected,
      L-56 (off-baseline parameter), L-57 (representative value and summary documents),
      L-58 (unused argument) added
- [x] Deterministic replay diff recorded — `--force` re-run of all 111 conditions reproduced
      every part except the one condition whose code changed; the figures were regenerated
      and inspected

## Privacy and package hygiene
- [x] Personal-data / internal-path scan 0 hits in text, PDF text and ZIP entries
      (`python3 platform/audit_repo.py`)
- [x] Author credit `TechforHuman (@NewtechforLife)` · `Independent Researcher`
- [x] ZIP rebuilt after the final fixes; entry bytes equal folder files;
      `zipfile.testzip() is None`
- [x] No `__pycache__`, `.pytest_cache`, LaTeX logs or third-party full texts committed

## Publishing and write-back (the loop)
- [x] Site: card, paper page, assets, sitemap — hub nav, hero, strand table, Study 9 card,
      headline statistic, verification rows, citation buttons, footer links; bilingual paper page
      with Scholar meta and no raw math delimiters; PDF, ZIP and four figures in `docs/assets/`;
      sitemap URL added and the validator's page count raised to 12
- [x] `knowledge/LESSONS_LEARNED.md` gains L-56…L-58 and the L-52 correction
- [x] `knowledge/RESEARCH_INDEX.json` updated (entry S9, key numbers, limitations,
      validation, open gaps, artefacts, updated)
- [x] `python3 platform/audit_repo.py` → PASS
- [x] Commit with prefix `study(<slug>): ...` and push `main` — done together with the `docs/`
      update in one commit
