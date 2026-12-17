# AUDIT_CHECKLIST.md — release checklist for Study 8 (AI-control protocol Pareto)

Tick every item or write the reason for the waiver. The same rules are in `AGENTS.md`
(§1) and the evidence behind each one is in `knowledge/LESSONS_LEARNED.md`.

## Before starting
- [x] Read `knowledge/RESEARCH_INDEX.json` and `knowledge/LESSONS_LEARNED.md` (L-01…L-40)
- [x] Read `knowledge/METHODS_AND_TOOLS.md`; question is an open gap (control-protocol theory under budget exhaustion) and extends Study 7's audit-budget line
- [x] `README.md` and `README.ko.md` filled: one-sentence question, artefacts, validation table, reproduce, limitations
- [x] Scaffolded with `python3 platform/new_study.py --slug ai-control-protocol-pareto`

## Execution
- [x] Bibliography checked against arXiv API / Crossref (18/18, all authors in order, titles, years, DOIs/eprints) — `src/verify_bib.py` → PASS, raw records `results/bib_verification.json`
- [x] No `@misc` entry with a partial author list (all 14 arXiv entries list every author in order)
- [x] Deterministic seeds (one seed 20261217, common random numbers); one resumable JSON per condition (374 parts); `--merge` reproducible byte for byte
- [x] Unit tests for every theoretical identity, update rule, index definition and boundary case — `python3 -m pytest -q tests` → 71 passed (includes the D-1/D-3 regression tests: `W ≤ 1+λ` for every protocol, the two fixed-budget switching prices against a brute-force envelope, the multiplicative lemma, and the block-end booking of the pooled trajectory)
- [x] Benchmark values evaluated at both ends (U(0)=1, U(1)=r; TE unattainable for S>e; DP brute-force vs backward induction)
- [x] Prose definitions match the implementation (metrics, exception lists, counts; checked after the last wording change)

## Number audit and build
- [x] `python3 src/check_numbers.py --json` → PASS, 0 mismatches (137 macros, 17 tables, 22-page PDF, 0 formula mismatches, 0 unaudited prose numbers; the prose scanner covers numeric literals in the `main.tex` running text outside math — generated tables and math-mode numbers are covered by regeneration and formula claims)
- [x] `tectonic -X compile latex/main.tex` with zero Overfull boxes, zero Underfull, no undefined references/citations, no Missing character
- [x] No generated log/aux files shipped inside the package (main.log removed; `.gitignore`-style exclusions in `build_package.py`)
- [x] Numbers on the public site: the hub and the Study 8 page quote only values from the audits below (`docs/validate_site.py` spot-checks twelve of them, and every figure/PDF/ZIP is a copy of the released artefacts)

## Independent verification
- [x] Author-side independent numerical verifier `src/verify_theory.py` (shares no algebra with `theory.py`: quadrature, optimisation, brute-force policy enumeration, 2^L flag enumeration) → 14/14 check groups pass, largest gap 1.0e-07; the 14th group (`fixed_budget_envelope`) brute-forces `W_Π(λ) ≤ 1+λ` and both switching prices, closing audit D-1
- [x] Adversarial self-review of maths, code, bibliography, index definitions, prose vs code (found and fixed: TE–DTT boundary conditions, budget-optimised vs fixed-budget envelope inconsistency, figure filter on swept parameters, hyper block omitting params)
- [x] Defects hit during the study recorded as lessons L-41…L-45 in `knowledge/LESSONS_LEARNED.md`, and the third-party defects as L-46…L-50
- [x] Deterministic replay: all 374 conditions re-run (`--force`) from the stored seed; merged JSON re-generated identically (no runtime fields stored)
- [x] Third-party agent re-runs the package in an isolated copy — **run 2026-12-17** by an independent verification agent (`independent_verification_report.md`, 7.7/10 before the fixes): 374/374 conditions byte-identical, all mechanical gates passed, 3 major defects (D-1 Proposition 7(i) envelope computed with the wrong hybrid branch and a corner budget for DCA; D-2 DCA-vs-TM `iff ρκ ≥ 1` false for `κa > 1`; D-3 reversed inequality in the appendix induction) and 12 minor items (M-1…M-12). All 15 were fixed and re-verified in this run; see the change log in README

## Privacy and package hygiene
- [x] Personal-data / internal-path scan 0 hits in text, PDF text and ZIP entries (`platform/audit_repo.py`)
- [x] Author credit `TechforHuman (@NewtechforLife)` · `Independent Researcher`
- [x] ZIP rebuilt after final fixes; entry bytes equal folder files; `zipfile.testzip() is None`
- [x] No `__pycache__`, `.pytest_cache`, LaTeX logs or third-party full texts shipped

## Publishing and write-back (the loop)
- [x] Site: card, paper page, assets, sitemap — published as the 8th study (hub card in `docs/index.html`, `docs/papers/ai-control-protocol-pareto.html`, PDF/ZIP and three figures in `docs/assets/`, `docs/sitemap.xml` and `docs/validate_site.py` updated)
- [x] `knowledge/LESSONS_LEARNED.md` gains new lessons (L-41 … L-50) and the next id is updated to L-51
- [x] `knowledge/RESEARCH_INDEX.json` updated (S8 entry: key numbers, limitations, validation, open gaps, artefacts, updated 2026-12-17)
- [x] `python3 platform/audit_repo.py` → PASS
- [x] Commit with prefix `study(ai-control-protocol-pareto): ...` and push `main` — released to `NewtechforLife/TH-Lab-Pickle` and deployed to GitHub Pages
