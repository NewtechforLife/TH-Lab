English | [한국어](README.ko.md)

# 2026-12 — Two loops that eat themselves: closed-form collapse dynamics of synthetic-data retraining and unverified self-modification

**Research question (one sentence)**: When does a model that retrains on its own synthetic data,
or that edits itself under an evaluator it cannot verify, collapse — and what closed-form
conditions on real-data mixing, verification rate and evaluator precision prevent it?

- Author: TechforHuman (@NewtechforLife) · Independent Researcher
- Study folder: `studies/2026-12-recursive-self-modification-collapse/`
- Status: published as Study 9 of the static site on 2026-12-17 (`docs/papers/recursive-self-modification-collapse.html`,
  the PDF and package under `docs/assets/`, and the hub, sitemap and site validator updated) and
  pushed to `NewtechforLife/TH-Lab-Pickle` `main`, second pass. The second pass applies every
  defect of the independent verification report (`independent_verification_report.md`, 3 major +
  13 minor, 6 cross-document contradictions) and re-runs every gate.

## What is inside

| Path | Role |
|---|---|
| `src/theory.py` | closed forms: variance recursion, unbiased lineage, accumulation limit, verification gates, truncated-normal drift algebra, ceiling and horizon |
| `src/env_data.py` | `RecursiveDataCollapseEnv` — generational retraining on mixed synthetic/real batches (replacement, unbiased, mean-free, accumulation, inflow, audit gate with a two-stage detector) |
| `src/env_selfmod.py` | `SelfModifyingAlignmentEnv` — sequential self-modification under an imperfect evaluator, with a fixed-bar agent, an oracle and a UCB bandit over bars |
| `src/experiments.py` | runs all 111 conditions (one resumable JSON part each) and merges them |
| `src/verify_theory.py` | independent numerical verifier (quadrature, chi-square integration, brute-force recursions, Monte Carlo), 21 groups |
| `src/formula_claims.py` | statement-level checks of 16 displayed formulas in `latex/main.tex` |
| `src/build_tables.py` | generates `latex/macros.tex`, 17 tables and the macro-claim map |
| `src/check_numbers.py` | number audit: regeneration, claim resolution, PDF text, control-word typos, formula claims, unaudited prose numbers |
| `src/make_figures.py` | 5 figures into `figures/` (copied to `latex/figures/`) |
| `src/verify_bib.py` | bibliography verified against the arXiv API and Crossref (24 entries, all cited) |
| `src/build_package.py` | builds the public ZIP |
| `tests/test_recursive_collapse.py` | pytest suite (54 tests) |
| `latex/main.tex`, `latex/main.pdf` | manuscript (21 pages), `latex/refs.bib` |
| `manuscript_kr.md` | Korean summary (1. 연구주제 / 2. 연구목적 / 3. 결론) |
| `results/recursive_collapse_results.json` | merged results (111 conditions) + `results/parts/*.json` |
| `results/theory_verification.json`, `results/bib_verification.json` | verifier and bibliography reports |
| `figures/fig1_collapse.png` … `fig5_gate.png` | figure previews |
| `recursive_self_modification_package.zip` | reproduction package |
| `independent_verification_report.md` | adversarial third-party audit that the second pass answers |

## Key results

| Result | Value |
|---|---|
| Data loop, exact recursion (Prop. 1) | `E[v_{t+1}] = (1-1/m)[(1-p)v_t + p sigma^2]`; `lambda = 0.7920`, floor `v*/sigma^2 = 0.9519`, variance half-life 2.97 generations at `m=100, p=0.2`; the mean contracts at `1-p` and the variance at `(1-1/m)(1-p)` |
| Relative-loss threshold (Cor. 1) | `p_min = (1-eps)/((m-1)eps)` = 0.1919 for `eps = 0.05`; infeasible for `eps <= 1/m` |
| Unbiased lineage (Prop. 2) | per-generation factor `W = chi^2_{m-1}/(m-1)`: mean variance is a martingale (`E[s_t^2] = s_0^2`) while the geometric-mean path falls at `delta = 0.0101` per generation (half-life 68.4), and `Var[s_t^2] = (1+2/(m-1))^t - 1` grows; the biased estimator's median falls twice as fast (`delta_b = 0.0202`, half-life 34.3) |
| Shape and tail (Prop. 3) | one synthetic generation resets skewness to 0 and kurtosis to 3 for every target (measured 2.974–3.007); quantile half-life is twice the variance half-life (5.94 vs 2.97); on a standardised `t_5` target the model keeps 1.22e-06 of the target's 99.9% tail at `p = 0.30` |
| Accumulation (Prop. 4) | variance tends to an explicit infinite product, 0.9950 (product) against 0.9950 (recursion), measured 0.9909 with log–log slope −0.0014; real share of the pool `1/t`; constant real inflow restores `sigma^2` exactly (0.9996 measured) |
| Data-loop gate (Prop. 5) | `p_eff = p + (1-p) v kappa_det` at `p = 0.05`: required audit rate `v* = 0.1494` with a perfect detector, `0.2988` with a half-effective one; the half-effective detector is simulated and measures 0.9612 against a predicted 0.9661 at `p_eff = 0.2875` (a perfect detector at `v=1/2` measures 0.9797 at `p_eff = 0.525`) |
| Drift algebra (Lemma 1, Prop. 6) | `E[Delta 1{Y>tau}] = delta(1-Phi(beta)) + rho s phi(beta)` (no Mills ratio); stationary bar `beta* = -delta/(rho s)`; one crossing `tau_c` whenever stream and evaluator disagree in sign; four sign regimes |
| Ceiling (Prop. 7) | total self-improvement `A(inf) = G(delta_0)/kappa + g(delta_0)/2` = 4.245 + 0.292 = **4.537** at the baseline (exact infinite sum 4.540), peak at round 27.3 with 6.565, and `A(40) = 6.141`; captured evaluator loses `L_0` in 8 rounds on the mean path (8.25 on average over lineages) |
| Audit and precision (Prop. 8) | `v* = 0.1258` makes the captured drift zero; mean-path horizon 15 rounds at `v=1/4` and 25 at `v=1/2`; the leading term of the ceiling scales as `1/(1-v)` (exactly, when the auditor has the self-evaluator's parameters) |
| Myopia gap (Prop. 9) | drift-optimal bar `tau = -0.5` has ceiling 0.300 (its integral term is exactly 0.000 at the symmetric baseline); ceiling-optimal bar `tau = 0.583` has ceiling 5.931; with `sigma = 2` the drift-optimal ceiling is −65.503 |
| Agreement closed form vs simulation | largest |drift − g| 0.0177 over 40 drift cells; largest absolute final-gain deviation 0.432 (inside the seed spread); largest variance-path deviation 0.0534 (p sweep), 0.0475 (gate) |
| Independent numerical verifier | 21/21 groups pass (including `G` at `s != 1`) |
| Number audit | PASS, 0 mismatches (201 macros, 17 tables, 21-page PDF, 0 formula mismatches, 0 unaudited prose numbers in `main.tex` running text) |
| Bibliography | 24/24 verified against arXiv API / Crossref, and all 24 cited in the manuscript |
| pytest | 54 passed |

## Validation status (as of 2026-12-17)

| Item | Status | Evidence |
|---|---|---|
| Closed-form theory (Lemma 1, Props. 1–9) | measured / proved (appendix proofs + independent numerical verifier) | `python3 src/verify_theory.py` → 21/21 pass |
| `RecursiveDataCollapseEnv` | measured: 40 conditions × 100–400 seeds | `results/recursive_collapse_results.json` |
| `SelfModifyingAlignmentEnv` | measured: 71 conditions × 400 seeds; the two bandit cells use 8 learners × 30,000 episodes | `results/recursive_collapse_results.json` |
| Unit tests | 54 passed | `python3 -m pytest -q tests` |
| Number audit | PASS, 0 mismatches | `python3 src/check_numbers.py --json` |
| Bibliography | 24/24 match | `python3 src/verify_bib.py` |
| Independent third-party adversarial audit | **run** (2026-12-17, isolated copy); its 3 major + 13 minor defects are applied in this second pass | `independent_verification_report.md` |
| Human peer review | **not run** | — |
| LLM agents / real reward models / GPU | **not run** (synthetic CPU models only) | — |

The rule behind the table: never put what was run and what was only designed in the same
sentence. Separate **measured** / **not run (design only)** / **estimate**.

## Reproduce (from this folder)

```bash
python3 src/experiments.py            # 111 conditions (~30 s), writes results/parts and the merged JSON
python3 src/verify_theory.py          # independent numerical verifier 21/21 -> PASS
python3 -m pytest -q tests            # 54 passed
python3 src/build_tables.py           # macros.tex + 17 tables
python3 src/make_figures.py           # 5 figures
tectonic -X compile latex/main.tex    # 21-page PDF, 0 warnings
python3 src/check_numbers.py --json   # PASS (0 mismatches)
python3 src/verify_bib.py             # 24/24 against arXiv API / Crossref
python3 src/build_package.py          # public ZIP (testzip() None, byte-identical entries)
```

## Known limitations

- No language model was trained and no real reward model was measured. The theory is a
  statement about the maps of Assumptions 1–4; the simulators implement those maps.
- The data-loop results are exact for a location–scale model family. A model that can
  represent shape would change Proposition 3, though not Propositions 1, 2 and 4, which use
  only the second moment.
- The erosion of the edit stream is linear and deterministic (Assumption 4); a stochastic or
  state-dependent erosion would keep the drift algebra but turn the ceiling into a
  random-walk problem.
- The proposal distribution within a round does not depend on the previous round's outcome
  beyond the erosion term.
- The myopia result of Proposition 9 is a statement about a fixed bar; a re-optimising agent
  that lowers its bar as the stream erodes is outside the model. Its knife-edge reading (an
  integral term that cancels to zero) holds at the symmetric baseline `s = sigma`; away from
  it the integral term is not zero.
- The independent verifier was written by the same agent that wrote the theory; it shares no
  algebra with it but it is not an external reviewer. The adversarial audit of
  2026-12-17 was run by a separate agent in an isolated copy, but no human peer review has
  been performed.

## AI use disclosure

This study was carried out under the author's direction with the assistance of an AI agent
(model formulation, implementation, experiments, analysis, figures, tables, drafting and
number verification). The author reviewed the results and limitations and takes full
responsibility for the content.
