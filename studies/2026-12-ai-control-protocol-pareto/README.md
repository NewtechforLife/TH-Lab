English | [한국어](README.ko.md)

# 2026-12 — The Pareto frontier of AI control: closed-form safety, usefulness and audit-cost frontiers against intentional sabotage

**Research question (one sentence)**: When a strong untrusted model may sabotage a
deployment and a weak trusted monitor plus a limited audit budget guard it, what
closed-form safety–usefulness–audit-cost frontiers do the AI-control protocols
(trusted monitoring, defer-to-trusted, trusted editing, resampling, hybrid, and
delayed/concentrated auditing) achieve, and when does one dominate another?

- Author: TechforHuman (@NewtechforLife) · Independent Researcher
- Study folder: `studies/2026-12-ai-control-protocol-pareto/`
- Status: released 2026-12-17 as the 8th study on the TH-Lab site (`NewtechforLife/TH-Lab-Pickle`, `main`, GitHub Pages)

## What is inside

| Path | Role |
|---|---|
| `src/theory.py` | closed-form theory: power ROC, protocol outcomes, frontiers, switching conditions, shadow-price optima, exact sequential DP |
| `src/env_control.py` | `ControlProtocolGameEnv` — one-shot Monte-Carlo control game (power-ROC generative model) |
| `src/env_sequential.py` | `SequentialDeploymentControlEnv` — M-stage hard-budget game with adaptive Red and block-pooled auditing; tabular Q-learner |
| `src/experiments.py` | runs all 374 conditions (one resumable JSON part each) and merges them |
| `src/verify_theory.py` | independent numerical verifier (quadrature, optimisation, brute-force policy enumeration) |
| `src/formula_claims.py` | statement-level checks of every displayed formula in `latex/main.tex` |
| `src/build_tables.py` | generates `latex/macros.tex`, 17 tables and the macro-claim map |
| `src/check_numbers.py` | number audit: regeneration, claim resolution, PDF text, control-word typos, formula claims, unaudited prose numbers (scope: numeric literals in the `main.tex` running text outside math) |
| `src/make_figures.py` | 7 figures into `figures/` (copied to `latex/figures/`) |
| `src/verify_bib.py` | bibliography verified against the arXiv API and Crossref |
| `src/build_package.py` | builds the public ZIP |
| `tests/test_ai_control.py` | pytest suite (69 tests; 71 with `tests/test_skeleton.py`) |
| `latex/main.tex`, `latex/main.pdf` | manuscript (22 pages), `latex/refs.bib` |
| `manuscript_kr.md` | Korean summary (1. 연구주제 / 2. 연구목적 / 3. 결론) |
| `results/ai_control_results.json` | merged results (374 conditions) + `results/parts/*.json` |
| `results/theory_verification.json`, `results/bib_verification.json` | verifier and bibliography reports |
| `figures/fig1_frontier.png` … `fig7_learn.png` | figure previews |
| `ai_control_protocol_pareto_package.zip` | public reproduction package |
| `AUDIT_CHECKLIST.md` | release checklist (ticked or waived in writing) |

## Key results

| Result | Value |
|---|---|
| Protocol outcomes (Prop. 1) | TM `S=min(a,t), U=1`; DTT `S=t, U=1-(1-r)f`; TE `S=et, U=1-δf`; RS `S=t^K, U=1-(1-r)f^K`; HYB `S=t, U=1-(1-r)max(0,f-a)`; DCA `S=ρ·min(1,κa), U=1`; Red's best response is attack-all for every protocol |
| Audit-budget ceiling (Prop. 2) | `S_TM = min(a,t)`; budget-diluting `q(x)=min(1,a/D(x))` is convex where the budget binds, so flooding cannot beat the ceiling |
| Dominance (Prop. 3–4) | HYB weakly dominates TM and DTT; RS strictly dominates DTT for every `K≥2, α>1`; TE vs DTT: TE iff `δ ≤ (1-r)f(e)`, DTT iff `δ ≥ e(1-r)`, unique crossing in between (`S*=0.4537` at `e=0.5, δ=0.1, α=3`); DCA beats TM iff `ρκ ≥ 1` for `κa ≤ 1` (and iff `ρ ≥ min(a,t)` for `κa ≥ 1`) and the free hybrid segment iff `ρκ > g(a)/a` |
| Shadow price (Prop. 5–8) | `f*_DTT = 1-((1-r)/(αλ))^{1/(α-1)}`, `f*_TE = 1-(δ/(eαλ))^{1/(α-1)}`, `f*_HYB = max(a, f*_DTT)`, `a* = 1-(μ/(λα))^{1/(α-1)} = 0.6349`; fixed-budget envelope switches at λ = 0.0883 and 11.8470 (HYB→RS→HYB; DCA never reaches the envelope at equal cost, `S=0.1500` against the hybrid's free `S=g(a)=0.271`); budget-optimised envelope winner at (λ,μ)=(0.50,0.20) is RS, value 1.3581 |
| Sequential (Prop. 9–10) | `V(n,b) = n - E[min(b, X_n)]` with `X_n ~ Bin(n,t)`; attack-all optimal for every state; block concentration recovers the binomial shortfall (gain 0.0347 in safety at t=0.25, a=0.25); delayed switch `ρκ ≷ 1` |
| Agreement closed form vs simulation | max |ΔS| 0.0011 (threshold sweep), 0.0015 (budget), 0.0010 (resampling), 0.0011 (editing), 0.0027 (DCA), 0.0012 (attack sweep) |
| Independent numerical verifier | 14/14 check groups pass, largest numerical gap 1.0e-07 (the fixed-budget envelope group re-checks `W ≤ 1+λ` and both switching prices by brute force) |
| Number audit | PASS, 0 mismatches (137 macros, 17 tables, 22-page PDF, 0 formula mismatches, 0 unaudited prose numbers in the `main.tex` running text; numbers inside math or in the generated tables are covered by regeneration from the results JSON, not by the prose scanner) |
| Bibliography | 18/18 verified against arXiv API / Crossref |
| pytest | 71 passed |

## Post-audit revisions (2026-12-17)

An independent verification agent audited the package (`independent_verification_report.md`,
7.7/10 before the fixes) and extracted 3 major and 12 minor defects. All were fixed here
and the corrected package is what this release publishes.

A second, independent re-audit of the corrected package scored it 9.4/10 and extracted 14
further minor items (N-1…N-14, report §10.6). All 14 are closed in this release:

| id | defect | fix |
|---|---|---|
| N-1 | both READMEs still said “no third-party agent audit was performed”, contradicting the validation table | the limitation now states that two audit rounds ran (7.7/10 → 9.4/10) and only human peer review is missing |
| N-2 | D-1 row of both READMEs named “fig. 4(b)”; the affected figure is fig. 5(b) | corrected in both READMEs |
| N-3 | `README.ko.md` reproduce block listed `build_package.py` twice | duplicate line removed |
| N-4 | `manuscript_kr.md` §2 said “13 check groups”; §3 and the verifier report 14 | corrected to 14 |
| N-5 | `knowledge/RESEARCH_INDEX.json` S8 `method`/`validation` still carried 73 macros, 24 formula claims, 54 pytest tests and “no third-party AI audit”; `not_run` repeated “human peer review” | updated to 137 macros, 27 formula claims, 71 tests and the two audit rounds; duplicate removed |
| N-6 | `AUDIT_CHECKLIST.md` cited lessons up to L-48 and the next id as L-49; the file holds L-41…L-50 with next L-51 | corrected |
| N-7 | `knowledge/LESSONS_LEARNED.md` L-42 called the validation scatter “Figure 7”; it is Figure 2 | corrected |
| N-8 | `Params.mu` defaulted to 0.30 while the paper baseline is μ = 0.20, and `build_tables.py` claimed the reverse | the default is now 0.20 (paper baseline) and the comment states it; the pipeline still replaces it explicitly |
| N-9 | §8 said the shortfall `1-(1-S)^{1/α}` “shrinks by `K^{1-1/α}`”, which is false (it tends to 1) | replaced by the exact statement: resampling's residual gap `(1-S^{1/K})^{1/α}` is smaller than deferral's by `K^{-1/α}` |
| N-10 | Appendix proof of Proposition 3(ii) ended with a correction memo about “the printed induction” that no longer exists | the memo sentence was removed; the proof now ends with the fact that the bound is an inequality |
| N-11 | fig. 5(b): the “W−1 (zoom)” title collided with the legend, and at λ₂ the hybrid and resampling curves coincide, so the switch was invisible | both zooms repositioned; switch prices marked with their values, and a second inset plots `W_HYB − W_RS`, whose zero crossing is λ₂ |
| N-12 | fig. 2(a) shows `max|Δ| = 0.0078` at the attack sweep's `x = 0.1`, larger than the grouped errors, without an explanation | the caption now explains that this cell averages only the attacked tenth of the sample (noise ≈ √10 times larger) and that its bootstrap interval contains the closed form |
| N-13 | the prose-number check only scans `main.tex`; “0 unaudited prose numbers” carried no scope | the scanner's docstring, its JSON report and README/AUDIT/manuscript state the scope (main.tex running text; tables covered by regeneration) |
| N-14 | no test pinned the `κa > 1` branch of Proposition 4(i) (`a=0.80, t=0.85, ρ=0.75, κ=2`) | `test_dca_vs_tm_threshold_above_one` pins the counterexample, the tie at `ρ = min(a,t)` and the `iff` over a grid |

| id | defect | fix |
|---|---|---|
| D-1 | Proposition 7(i): the hybrid branch used the shifted DTT value `W_DTT + (1-r)a` even when `f*_DTT < a` (giving the impossible support 1.03 at `λ = 0.04`), and DCA was evaluated at its corner budget `1/κ` instead of the common `a`; so `λ1 = 0.0400`, `λ2 = 0.6009` were wrong | `value_with_cost` uses the DTT branch only when `f*_DTT ≥ a` and evaluates DCA at `a` unless `optimize_budget=True`; Proposition 5(ii) states the case split (eq. 13); the envelope is now HYB → RS → HYB with `λ1 = 0.0883`, `λ2 = 11.8470`, DCA never on it (`S = 0.1500` vs `g(a) = 0.271`); macros, fig. 5(b) (`fig5_shadow.png`, Figure 4 in the compiled PDF), Proposition 7(i), README and the Korean summary updated; regression tests `W ≤ 1+λ`, brute-force envelope and a 14th verifier group added |
| D-2 | Proposition 4(i): "DCA beats TM at equal budget iff `ρκ ≥ 1`" is false for `κa > 1` (84 counterexamples in the audit grid) | Proposition 4(i) now has `ρκ ≥ 1` for `κa ≤ 1` and `ρ ≥ min(a,t)` for `κa ≥ 1`, with an explicit counterexample (`a = 0.80`, `t = 0.85`, `ρ = 0.75`, `κ = 2`); abstract, §7 (vi), discussion, conclusion and the Korean summary aligned |
| D-3 | Proposition 3(ii): the appendix induction used the inequality in the wrong direction (`1-a^α ≥ (1-a)^α` cannot give `≤`) although the proposition is true | replaced by a multiplicative lemma `ψ(xy) ≥ ψ(x)ψ(y)` for `ψ(z) = 1-(1-z)^{1/α}`, proved by a one-variable unimodality argument, followed by induction on `K`; checked numerically in the tests and in the verifier |
| M-1…M-12 | fig. 5(b) HYB curve (D-1 fallout); fig. 6(a) pooled harm booked at the first stage instead of the block end; fig. 7(a) caption confusing the on-policy training curve with the greedy evaluation; fig. 3(a) DTT invisible under HYB; fig. 2 panel labels; broken sentence in Proposition 10(iii); Korean summary mixing `e = 0.75` and `e = 0.5` boundaries and the three TE/DTT numbers not printed in the manuscript; `check_numbers.py` docstring naming another study, structurally-empty unused-macro check and no prose-number check; abstract "10,000 tasks" not qualified for the sequential conditions; missing `κa ≤ 1` in the abstract's hybrid condition; `th.` column header of `tab_seq_block` | each fixed in code, in the generated figures/tables or in the text; the pooled trajectory is now booked at the block end (`run_pooled`), the three TE/DTT values are printed with macros (`0.1110`, `0.225`, `0.4537`), unused macros are reported as warnings instead of being deleted, and a new prose-number check audits every literal left in the running text |

## Validation status (as of 2026-12-17)

| Item | Status | Evidence |
|---|---|---|
| Closed-form theory (Props. 1–10) | measured / proved (appendix proofs + independent numerical verifier) | `python3 src/verify_theory.py` → 14/14 pass |
| ControlProtocolGameEnv (one-shot) | measured: 316 one-shot conditions × 30 seeds × 10,000 tasks | `results/ai_control_results.json` |
| SequentialDeploymentControlEnv + exact DP + Q-learner | measured: 58 sequential conditions × 30 seeds × 2,000 episodes | `results/ai_control_results.json` |
| Unit tests | 71 passed | `python3 -m pytest -q tests` |
| Number audit | PASS, 0 mismatches | `python3 src/check_numbers.py --json` |
| Bibliography | 18/18 match | `python3 src/verify_bib.py` |
| Independent third-party adversarial audit | **run, two rounds** (2026-12-17: 7.7/10 → 9.4/10; round 1 extracted 3 major and 12 minor defects, round 2 a further 14 minor items — all closed and re-verified) | `independent_verification_report.md` |
| LLM agents / real monitors / GPU | **not run** (synthetic CPU model only) | — |

The rule behind the table: never put what was run and what was only designed in the
same sentence. Separate **measured** / **not run (design only)** / **estimate**.

## Reproduce (from this folder)

```bash
python3 src/experiments.py            # all 374 conditions (~25 s), writes results/parts and the merged JSON
python3 src/verify_theory.py          # independent numerical verifier 14/14 -> PASS
python3 -m pytest -q tests            # 71 passed
python3 src/build_tables.py           # macros.tex + 17 tables
python3 src/make_figures.py           # 7 figures
tectonic -X compile latex/main.tex    # 22-page PDF, 0 warnings
python3 src/check_numbers.py --json   # PASS (0 mismatches)
python3 src/verify_bib.py             # 18/18 against arXiv API / Crossref
python3 src/build_package.py          # public ZIP (testzip() None, byte-identical entries)
```

## Known limitations

- The monitor is a one-parameter power-ROC family (`honest ~ U(0,1)`, `attack ~
  Beta(α,1)`) with i.i.d. scores; no language model was used and no real monitor was
  measured.
- Usefulness is measured on a benign (honest) task, the standard AI-control
  convention; an alternative single-distribution "deployment accuracy" is not reported.
- The hybrid budget convention uses the realised flag rate `D(x)` (expected audits
  ≤ a); a fixed audit probability sized for the worst case reaches the same safety
  ceiling.
- DCA's advantage is a mean-field and finite-block statement with perfect rank
  ordering by score; ties, score noise and adaptive attacks on the monitor are not
  modelled. With ρ = 0 delayed auditing has no effect on harm.
- In the sequential game the learned Q-policy is not literally attack-all at every
  state, though its value matches the exact DP value within 0.00063.
- No human peer review has been performed. Two rounds of third-party adversarial AI
  audit were run on 2026-12-17 (7.7/10, then 9.4/10; `independent_verification_report.md`),
  and every defect they extracted is fixed here; the remaining checks are mechanical
  (number audit, independent numerical verifier, deterministic replay).

## AI use disclosure

This study was carried out under the author's direction with the assistance of an AI
agent (model formulation, implementation, experiments, analysis, figures, tables,
drafting and number verification). The author reviewed the results and limitations
and takes full responsibility for the content.
