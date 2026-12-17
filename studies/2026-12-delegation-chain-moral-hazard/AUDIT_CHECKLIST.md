# AUDIT_CHECKLIST.md — release checklist for this study

Tick every item or write the reason for the waiver. The same rules are in `AGENTS.md`
(§1) and the evidence behind each one is in `knowledge/LESSONS_LEARNED.md`.

## Before starting
- [x] Read `knowledge/RESEARCH_INDEX.json` and `knowledge/LESSONS_LEARNED.md`
- [x] Read `knowledge/METHODS_AND_TOOLS.md`; the question is a new open gap (multi-level
      delegation chains, blame diffusion and contract interventions; S5/S6 covered single- and
      two-level oversight/privacy loops, not a delegation tree)
- [x] `README.md` and `README.ko.md` filled: one-sentence question, artefacts, validation table,
      reproduce, limitations

## Execution
- [x] Bibliography checked against the arXiv API / Crossref (17/17: 9 arXiv entries with all
      authors in order, 8 Crossref entries; recorded notes: shapley1953 chapter number stripped
      from the Crossref title, Holmström 1979/1982 start-page-only records, APA published-print
      missing so the `published`/`issued` year was used)
- [x] No `@misc` with a partial author list: every arXiv entry lists all authors
- [x] Deterministic seeds; one resumable JSON per condition; `--merge` reproducible byte for
      byte (same SHA-256 on two consecutive merges)
- [x] Unit tests for every theoretical identity, update rule, index definition and boundary case
      (`python3 -m pytest -q tests`, 39 passed)
- [x] Benchmark values evaluated at both ends (Delta(0) and Delta(1) for every rule; the
      regime of the tipping point is tested against both boundary values)
- [x] Prose definitions match the implementation: every metric is described from `theory.py`
      or `env_*.py` (Delta(x), x*, kappa*, w*, AC(N), H_min(N), DP value, safety, harm)

## Number audit and build
- [x] `python3 src/check_numbers.py --json` → PASS, 0 mismatches (regeneration, claims, PDF
      text, macro-digit typos, undefined macro uses, formula claims)
- [x] `tectonic -X compile latex/main.tex` with zero Overfull boxes and zero Underfull boxes,
      no Missing character, no undefined reference (22 pages)
- [x] No generated log/aux files committed; engine named correctly (Tectonic)
- [ ] Numbers on the public site spot-checked in `docs/validate_site.py`
      (waived: no site page is created in this round — the brief forbids `docs/` publication)

## Independent verification
- [x] Independent numerical verifier re-derives every closed form by a route that shares no
      algebra with `theory.py` (`src/verify_theory.py`, 11 check groups)
- [x] Author-side replay: 8 conditions re-run identical (excluding wall-clock `runtime_s`);
      merged JSON byte-identical on re-merge
- [x] Third-party adversarial agent audit (separate reviewer in an isolated copy): completed
      2026-12-17, score 6.5/10, 0 critical, 6 major and 11 minor defects — recorded in
      `independent_verification_report.md` Part II
- [x] Remediation of every Part II defect: M1-M6 and m1-m11 fixed, statement-level checks
      added (`src/formula_claims.py`: parallel ICs, `p_A^min <= 1 <=> N <= N*/p_A`), lessons
      L-37-L-40 appended, all gates re-run; recorded in Part III of the same report
- [x] Deterministic replay diff recorded (`independent_verification_report.md`)

## Privacy and package hygiene
- [x] Personal-data / internal-path scan 0 hits in text, PDF text and ZIP entries
      (`python3 platform/audit_repo.py`)
- [x] Author credit `TechforHuman (@NewtechforLife)` · `Independent Researcher`
- [x] ZIP rebuilt after final fixes; entry bytes equal folder files; `zipfile.testzip() is None`
- [x] No `__pycache__`, `.pytest_cache`, LaTeX logs or third-party full texts committed

## Publishing and write-back (the loop)
- [x] Site: card, paper page, assets, sitemap (`docs/papers/delegation-chain-moral-hazard.html`,
      hub card, `docs/assets/delegation-chain-moral-hazard.pdf` + `delegation_chain_package.zip`,
      `docs/sitemap.xml`)
- [x] `knowledge/LESSONS_LEARNED.md` gains new lessons (L-34, L-35, L-36 from the study;
      L-37-L-40 from the Part II remediation: probability-versus-size bound, proposition
      refuted by its own table, under-specified generated tables, LP versus deterministic DP)
- [x] `knowledge/RESEARCH_INDEX.json` updated (entry S7, key numbers, limitations, validation,
      open gaps, artefacts, updated)
- [x] `python3 platform/audit_repo.py` → PASS
- [x] `git commit` / `git push` to `NewtechforLife/TH-Lab-Pickle` (round 2 release)

## Round-2 (Part IV) remediation record (2026-12-17)

| Item | Fix | Where |
|---|---|---|
| N1 depth cap called "feasible" | `D*(M)` is the largest tree on which all-verify is an equilibrium at `p_A` (`N <= N*`); raising `p_A` to `p_A^min(N)` extends the implementable range to `N <= N*/p_A` at the cap, a bound on the audit instrument | `latex/main.tex` (Prop 6(iii) and its proof), `manuscript_kr.md`, `README.md`, `README.ko.md` |
| N2 `p_0F_max/c = N*/p_A` | `N <= p_0F_max/c` printed; `= N*/p_A` only at the cap `F = F_max`; `POINTS` gains an `F < F_max` point and the claim is split into the cap bound and the identity `N*/p_A = p_0F/c` | `latex/main.tex` (eq. 7, body, proof, abstract), READMEs, `manuscript_kr.md`, `src/formula_claims.py` |
| N3 undefined `d^dev` | defined as `p_0F*ell` (deviator's detection-conditional liability) | `latex/main.tex` (Appendix, Prop 6(i) proof) |
| N4 undefined column in Table 15 | caption states the last column is `dp_mixed.safety`, the no-commitment mixed-equilibrium safety at that fine | `latex/main.tex` (Table 15 caption) |
| N5 depth units in README | "depth 8 / 3 / 2 (8 / 7 / 13 agents)" | `README.md`, `README.ko.md` |
| N6 "two cells on a boundary" | split: `F=15` exactly on the boundary (`Delta(1)=0`), `c=0.33` 0.0033 inside `c*=1/3` with interior `x*≈0.998` splitting the seeds | `latex/main.tex` (5.2) |
| N7 T IC `i.e.` | "evaluated at `x=1` (the deviation-from-full-verification IC)" added before `tau >= cK/(p_hF)` | `latex/main.tex` (Section 6) |

Gates re-run after the fixes: `pytest` 39 passed; `verify_theory.py` PASS (11/11);
`build_tables.py` 172 macros / 16 tables; `tectonic` 22 pages, 0 Overfull / 0 Underfull /
0 Missing character / 0 undefined; `check_numbers.py` PASS 0 mismatches; `verify_bib.py`
PASS 17/17; `build_package.py` 180 entries, `testzip() is None`; `docs/validate_site.py
--strict` 0 errors / 0 warnings; `platform/audit_repo.py` PASS. N2's guard was verified by
reverting the manuscript in an isolated copy (`eq:pa_min_bound_cap: snippet not found`).

## Part II remediation record (2026-12-17)

| Defect | Fix | Where |
|---|---|---|
| M1 `p_A^min <= 1 <=> N <= N*` | right-hand side corrected to `N*/p_A` (=16), `p_A^min(N*) = p_A` stated, macros `DcPABoundN` and formula claims added | `latex/main.tex` (Prop 2(iii), proof), `src/formula_claims.py`, `tests/` |
| M2 "optimal depth = depth cap" | withdrawn; Prop 6(iii) now states the welfare boundary `N_w = 8`, the feasibility bound `N*/p_A`, and that `W_collapse = vN - p_0H` is unbounded (no finite optimal depth) | `latex/main.tex` (Prop 6(iii) and proof, abstract, discussion) |
| M3 "0 for a verifier" | corrected to `(1-kappa)F/N` (zero only at `kappa=1`), matching the proof | `latex/main.tex` (Prop 4(ii)) |
| M4 parallel terminal IC | printed with the uniform split `F/K`: `tau(F/K)p_h(1-p_h(1-x))^{K-1} >= c`, `tau* = cK/(p_hF)` | `latex/main.tex` (Simulator 2), `src/formula_claims.py` |
| M5 `F=15` split claim | stated that 30/30 seeds collapse (verify 0.00, mean 0.0050 is a Polyak mean) and only `c=0.33` bifurcates (0.13, x 0.000-0.957) | `latex/main.tex` (5.2) with new macros |
| M6 Table 7 without the swept value | `value` column added for all 26 rows | `src/build_tables.py` |
| m1 abstract "stable" | "unstable" (matches Prop 1(iii)) | abstract |
| m2 appendix "binary-action limit" | removed | limitations |
| m3 `nan` cells | one `_xs_cell` helper prints `---` | `src/build_tables.py` |
| m4 late switch "across x*=0.794" | stated that `kappa=0.8` has no interior tipping point (`Delta(0)=0.15>0`); 0.794 is the `kappa=0` threshold | 5.5, `DcLateDzeroKappaEight` |
| m5 infeasible T rows | dagger in Table 15, open markers + dotted curve in Fig 8(a) | `src/build_tables.py`, `src/make_figures.py` |
| m6 Table 11 "final x" | `x_final` column added; late row labelled by its actual parameter | `src/build_tables.py` |
| m7 Table 12 `N*` | separate `N*` columns for the declining and the rising branch | `src/build_tables.py` |
| m8 Table 10 condition lists | printed as `D=2, M=11`; the `N=20, w=1.25` row explained in the caption | `src/build_tables.py`, caption |
| m9 uncited `refs.bib` entry | `zhuge2024agentjudge` now cited in the discussion (printed references 17) | `latex/main.tex` |
| m10 "exact-DP contract" | renamed committed signal contract (LP); deterministic DP policy cost 0.4741 (`b=4`, 19x) reported; defect-versus-action distinction added | Simulator 2, Table 14, Fig 8 |
| m11 prose and dead code | "57% of the seeds"; unused `d_mc` and `ic_lo` removed | main.tex, `src/verify_theory.py` |

Gates re-run after the fixes: `pytest` 39 passed; `verify_theory.py` PASS (11/11);
`build_tables.py` 172 macros / 16 tables; `make_figures.py` 8 figures (Fig 8(a) reworked);
`tectonic` 22 pages, 0 Overfull / 0 Underfull / 0 Missing character / 0 undefined;
`check_numbers.py` PASS 0 mismatches; `verify_bib.py` (see Part III); `build_package.py`
ZIP byte-identical to the folder files; `platform/audit_repo.py` PASS. Nothing was committed
or pushed and `docs/` was not touched.
