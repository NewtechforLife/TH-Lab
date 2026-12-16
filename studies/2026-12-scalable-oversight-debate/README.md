English | [한국어](README.ko.md)

# 2026-12 — Scaling oversight past the supervisor: debate depth, cross-examination and weak-to-strong extrapolation

**Research question (one sentence)**: Under a noisy judge with a limited verification budget, when does
multi-round debate with cross-examination recover more of the strong-model gap than direct weak
supervision, and when do obfuscation and sycophancy collapse it?

- Author: TechforHuman (@NewtechforLife) · Independent Researcher
- Study folder: `studies/2026-12-scalable-oversight-debate/`
- Status: complete, CPU-only, locally validated (no GPU, no LLM API, no paid service).

## What is inside

| Path | Role |
|---|---|
| `src/theory.py` | closed forms: exact debate accuracy, superiority/depth/collapse thresholds, obfuscation cap, sycophancy, weak-to-strong, Pareto |
| `src/env_debate.py` | `DebateTreeGame`: bandit deceiver and judge on the argument tree |
| `src/env_oversight.py` | `WeakToStrongOversightEnv`: protocol menu, exact DP, gated-policy UCB learner |
| `src/experiments.py` | condition registry, one resumable JSON per condition, deterministic `--merge` |
| `src/build_tables.py` | LaTeX macros + 13 generated tables + `results/macro_claims.json` |
| `src/make_figures.py` | 6 figures (vector PDF + PNG preview) |
| `src/check_numbers.py` | number audit: regeneration, claim resolution, PDF text, macro/digit scan |
| `src/verify_bib.py` | every reference re-checked against the arXiv API / Crossref |
| `src/build_package.py` | byte-identical public ZIP |
| `tests/` | 85 pytest tests: every closed form, threshold, index and simulation convention |
| `results/` | merged results + one part file per condition + `bib_verification.json` |
| `latex/` | manuscript source, generated macros/tables, compiled PDF (18 pages) |
| `manuscript_kr.md` | Korean summary of the manuscript |
| `AUDIT_CHECKLIST.md` | release checklist |
| `independent_verification_report.md` | AI third-party adversarial audit (not human peer review) |

## Headline results

| Item | Value |
|---|---|
| Closed-form accuracy vs simulation, all debate conditions | max \|diff\| 0.0062, mean 0.0017 (103 conditions) |
| Superiority threshold at the baseline ($v=0.70$, $o=0.62$, $k=8$) | $c^*_k = 0.6619$ |
| Exact depth threshold / normal approximation at $c=0.60$ | 2 / 4.47 (approximation conservative) |
| Collapse | exactly at $o=v$ ($c^*_k=1/2$ for every $k$) |
| Obfuscation cap, $k=1$ / $k=8$ | 0.6087 / 0.6522, rising to $v=0.70$ |
| Obfuscation-price threshold (positive-depth honest equilibrium appears) | $\kappa_o^{\mathrm{deb}} = 0.261$; collapse equilibria at $d=0$ exist at every price |
| Learnt outcome below / above the threshold | collapse ($o=0.647$, accuracy 0.586) / debate ($o=0.075$, accuracy 0.954) |
| Sycophancy threshold at depth 4 | $\sigma^* = 0.3438$ |
| Weak-to-strong closed form $A(\pi)=\pi^2-\pi+1$ | 0.60 label → 0.7600 student; gain 0.16 |
| Oversight frontier at 24 units / 12 items | exact DP 0.8768, gated 0.8686, UCB 0.8567 vs free label 0.7600 |

## Validation status

| Item | Status | Evidence |
|---|---|---|
| Closed-form theory (Propositions 1–9) | algebraic claims proved in Appendix; monotonicity and conservativeness marked as numerical observations | `tests/` (85 passed), `src/theory.py` |
| DebateTreeGame simulation (103 conditions × 30 seeds) | measured | `results/scalable_oversight_results.json` |
| WeakToStrongOversightEnv (21 conditions × 30 seeds + exact DP) | measured | same file, `theory/oversight` |
| Unit tests | 85 passed | `python3 -m pytest -q tests` |
| Number audit | PASS, 0 mismatches | `python3 src/check_numbers.py --json` |
| Bibliography vs primary sources | PASS, 11/11 entries | `python3 src/verify_bib.py` |
| Monotonicity of $P_k$ in $k$ | observation, not proved | Remark 1 in the manuscript; verified on the grid |
| AI third-party independent verification (adversarial audit) | **performed 2026-12-16**; all C/M/m defects and the remaining N1–N5 fixed and re-verified | `independent_verification_report.md` |
| Deterministic replay in an isolated copy | run, max abs difference 0.0 | `independent_verification_report.md` |
| Third-party human peer review | **not run** | — |
| LLM agents / real models | **not run** (out of scope) | synthetic games only |

**Scope warning.** The simulations are *synthetic games with bandit learners*. $S=30$ means 30
parallel learning trajectories branched from a single protocol seed, **not** 30 independent
environments and certainly not 30 language models. No LLM is used anywhere in the pipeline.
The manuscript has not been peer reviewed.

## Reproduce (from this folder)

```bash
python3 -m pytest -q tests
python3 src/experiments.py --group all --workers 8   # ~25 s
python3 src/experiments.py --merge
python3 src/build_tables.py
python3 src/make_figures.py
tectonic -X compile latex/main.tex
python3 src/check_numbers.py --json                  # PASS (0 mismatches)
python3 src/verify_bib.py                            # PASS (needs network)
python3 src/build_package.py
```

## Known limitations

- Synthetic evidence model: rounds are exchangeable, the judge is a sign test, obfuscation
  reduces the chance of a check rather than corrupting the check.
- The weak-to-strong closed form assumes a calibrated confidence and label errors independent
  of that confidence; both are strong and the gain $(1-\pi)^2$ is an upper bound otherwise.
- Collapse equilibria with zero read depth exist at every obfuscation price (three on the
  grid); above $\kappa_o^{\mathrm{deb}}=0.261$ an honest positive-depth equilibrium coexists
  with them. The learners are a selection device, not a theory of selection.
- Every condition shares one protocol seed (common random numbers), so conditions are not
  independent samples; this reduces between-condition noise but is not an independence claim.
- EXP3 on the deceiver side does not reach the equilibrium in the debate regime (reported).
- Monotonicity of the accuracy and of the superiority threshold in depth is verified on a
  grid, not proved.
- Sycophancy is an exogenous flip probability, not the outcome of a strategic judge.
- No human peer review; the numbers are mechanically audited, which cannot catch a wrong model.

## AI use disclosure

This study was carried out under the author's direction with the assistance of an AI agent
(model formulation, implementation, experiments, analysis, figures, tables, drafting and
number verification). The author reviewed the results and limitations and takes full
responsibility for the content.
