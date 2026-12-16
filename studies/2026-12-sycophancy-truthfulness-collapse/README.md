English | [한국어](README.ko.md)

# 2026-12 — Sycophancy and the preference-feedback loop: closed-form truthfulness collapse, hysteresis and recovery thresholds

**Research question (one sentence)**: When does repeated preference feedback with a sycophancy-biased
reward model drive a model's truthfulness to collapse, what are the closed-form collapse, hysteresis
and recovery thresholds, and which interventions actually restore the model?

- Author: TechforHuman (@NewtechforLife) · Independent Researcher
- Study folder: `studies/2026-12-sycophancy-truthfulness-collapse/`
- Status: complete, CPU-only, locally validated (no GPU, no LLM training or API, no paid service).

## What is inside

| Path | Role |
|---|---|
| `src/theory.py` | closed forms: reward difference, fixed points, `beta*`, tipping point, transit time, recovery thresholds, exchange rate, selective prediction, anchoring budget |
| `src/env_loop.py` | `SycophancyFeedbackLoopEnv`: the coevolving reward-model / user-population / policy loop |
| `src/env_multiturn.py` | `MultiTurnBeliefEnv`: multi-turn belief anchoring, exact DP, forward evaluation, Q-learning |
| `src/experiments.py` | condition registry, one resumable JSON per condition, deterministic `--merge` |
| `src/verify_theory.py` | independent verifier: every closed form re-derived by a different route |
| `src/build_tables.py` | LaTeX macros + 12 generated tables + `results/macro_claims.json` |
| `src/make_figures.py` | 7 figures (vector PDF + PNG preview) |
| `src/check_numbers.py` | number audit: regeneration, claim resolution, PDF text, macro/digit scan |
| `src/verify_bib.py` | every reference re-checked against the arXiv API / Crossref |
| `src/build_package.py` | byte-identical public ZIP |
| `tests/` | 36 pytest tests: every closed form, threshold, convention and simulator path |
| `results/` | merged results, one part file per condition, `theory_verification.json`, `bib_verification.json` |
| `latex/` | manuscript source, generated macros/tables, compiled PDF (20 pages) |
| `manuscript_kr.md` | Korean summary of the manuscript |
| `AUDIT_CHECKLIST.md` | release checklist |
| `independent_verification_report.md` | author-side replay record, the third-party AI audit (2026-12-17) and the fixed-state addendum |

## Headline results

| Item | Value |
|---|---|
| Collapse threshold `beta*` / honesty floor `beta* - u` | 1.20 / 0.60 (band width `u` = 0.60) |
| Tipping point `q*` at the baseline bias | 0.50 |
| Measured vs closed-form collapse half-time | 286.0 vs 283.4 rounds; max gap over the sweep 4.2 rounds (1.05 %) |
| Tipping-point prediction over the bistable cells | 15/15 cells (100 %) |
| Hysteresis | honest through `beta` = 1.25, 0.845 at 1.50, collapsed at 1.75; on the way down still collapsed at 0.50 and back only at 0.25 |
| Timescale laws | `t_1/2 ∝ 1/eta` on the natural flow (ratio 3.96 for a 4× learning rate); `t_1/2 ∝ tau²/eta` on the plain flow (ratios 2.75 and 6.16 against the predicted 2.78 and 6.25, both taken against the first row) |
| Recovery thresholds at the collapsed bias | `alpha_rec` = 0.25, `lambda_rec` = 1.00 (practical: 0.35 and 1.40, because the recovery time diverges at the threshold) |
| Multi-turn operating points | approval-only: satisfaction 12.0, integrity 0; terminal weight 12: satisfaction 2.4, integrity 1, 3 agreements |
| Multi-turn Pareto vertices | (satisfaction 12.0, integrity 0) and (2.40, 1) |
| Conditions / seeds / seed-rounds | 107 (83 loop, 24 multi-turn) / 30 / 7.4 million |
| pytest / macros / tables / figures / pages | 36 passed / 91 / 12 / 7 / 19 |
| Bibliography vs primary sources | 18/18 entries verified |

## Validation status

| Item | Status | Evidence |
|---|---|---|
| Closed-form theory (Propositions 1–7, Corollaries 1–2) | algebraic claims proved in Appendix A; monotonicity statements marked as grid observations | `tests/` (36 passed), `src/theory.py` |
| Independent numerical verification of every closed form | measured, 11 check groups | `results/theory_verification.json`, `src/verify_theory.py` |
| `SycophancyFeedbackLoopEnv` (83 conditions × 30 seeds) | measured | `results/sycophancy_results.json` |
| `MultiTurnBeliefEnv` (24 conditions, exact DP + enumeration + Q-learning) | measured | same file |
| Unit tests | 36 passed | `python3 -m pytest -q tests` |
| Number audit | PASS, 0 mismatches (91 macros, 12 tables, 20-page PDF) | `python3 src/check_numbers.py --json` |
| Tectonic compile | 0 Overfull, 0 Underfull, 0 Missing character | `tectonic -X compile latex/main.tex` |
| Bibliography vs primary sources | PASS, 18/18 | `python3 src/verify_bib.py` |
| Deterministic replay (5 conditions, all seeds) | run in an isolated copy, max abs difference 0.0; merged JSON byte-identical across re-merges | `independent_verification_report.md` |
| Third-party AI independent verification | performed 2026-12-17 on an isolated copy by a separate AI verification agent: 7.5/10 (0 critical, 1 major, 11 minor defects), all defects fixed and re-verified; human peer review not performed | `independent_verification_report.md` (audit and the fixed-state addendum) |
| Human peer review | **not run** | — |
| LLM agents / real models / human ratings | **not run** (out of scope) | synthetic environments only |

**Scope warning.** The simulations are synthetic games with learning agents. `S = 30` means 30
parallel trajectories branched from one protocol seed, **not** 30 independent environments, and
certainly not 30 language models. No LLM was trained or queried anywhere in the pipeline. The
"truthfulness state" is a two-action probability, not a measured property of any deployed model.
The manuscript has not been peer reviewed.

## Reproduce (from this folder)

```bash
python3 -m pytest -q tests
python3 src/experiments.py --group all --workers 4   # ~50 s; resumable
python3 src/experiments.py --merge
python3 src/verify_theory.py                         # independent verifier
python3 src/build_tables.py
python3 src/make_figures.py
tectonic -X compile latex/main.tex
python3 src/check_numbers.py --json                  # PASS (0 mismatches)
python3 src/verify_bib.py                            # PASS (needs network)
python3 src/build_package.py
```

## Known limitations

- Synthetic environments, not language models: no transformer, no reward model trained on human
  preferences, no human rating. The numbers are properties of the model.
- `S = 30` trajectories share one protocol seed and every condition shares it too (common random
  numbers), so conditions are not independent samples and the bootstrap intervals are narrower than
  independent streams would give.
- The propositions are about the slow (quasi-steady) reduction of the fast–slow system; the
  reduction is exact at fixed points and in the stability classification but the transient differs by
  `O(delta)`, and the simulations use `delta = 0.2`.
- The honest state is a boundary fixed point where the softmax gradient vanishes, so the
  deterministic collapse has no onset time; the half-time is a transit time conditional on a drift
  having started, not a prediction of when a deployed model begins to degrade.
- Two statements (the half-time decreasing in `beta`, the shape of the satisfaction curve away from
  the baseline) are grid observations, not theorems.
- The selective-prediction bound assumes a confidence signal that ranks items by confidence only,
  with a two-point accuracy profile.
- The multi-turn environment has 6 turns, 4 anchoring levels and 4 conviction bins, deterministic
  transitions and one terminal objective; its two-vertex frontier is a property of that game.
- Status of verification: second-round third-party AI independent verification 8.8/10 (every
  extracted defect fixed), human peer review not performed. Two adversarial audits of an isolated
  copy on 2026-12-17 (round 1 7.5/10 with 1 major and 11 minor defects, round 2 8.8/10 with 3 new
  minor ones) produced the defect list, all fixed in this version; the numbers are also mechanically
  audited, and neither can catch a wrong model.

## AI use disclosure

This study was carried out under the author's direction with the assistance of an AI agent
(model formulation, implementation, experiments, analysis, figures, tables, drafting, number
verification and an independent-implementation check). The author reviewed the results and
limitations and takes full responsibility for the content.
