English | [한국어](README.ko.md)

# 2026-12 — Safetywashing and the safety–capability entanglement audit (Study 14)

**Research question (one sentence)**: When a safety benchmark score is entangled with
general capability, how much of the score is capability, what happens to the safety
ranking after capability is controlled, how biased and how powerful is such an audit,
how should the over-refusal tradeoff be corrected, and when can a multi-benchmark suite
separate safety from capability at all?

- Author: TechforHuman (@NewtechforLife) · Independent Researcher
- Manuscript: `latex/main.pdf` (23 pages) · Korean summary: `manuscript_kr.md`
- Package: `safetywashing_capability_entanglement_package.zip`
- Status (2026-12-18): completed locally. A **first third-party adversarial audit** of the
  earlier version (2026-12-18) scored it 7.5/10 and found 4 major and 8 minor defects
  (`independent_verification_report.md`); all are fixed in this revision
  (`audit_response.md`). The revised version has **not been re-audited** and **no human
  peer review** has been performed. The study is CPU-only and uses two real public
  benchmark datasets for the empirical part and synthetic simulations for the theory part.

## 1. What the study is about

Safety leaderboards rank models by scores that often reward general capability as much as
safety. Using the released Safetywashing benchmark matrix (Ren et al., 2024,
arXiv:2407.21792; repository `centerforaisafety/safetywashing`, MIT) we measure the
capability share of 12 safety/jailbreak benchmarks for 26 chat and 27 base models, the
rank churn after capability control, and the Lindeman–Merenda–Gold decomposition of the
composites (plus a small external cross-check, JailBench × Open LLM Leaderboard v2,
n = 8). We then derive six closed-form results on the two-factor measurement model
(entanglement decomposition and boundary, investment equilibrium, residual-audit bias,
power limits, over-refusal correction, multi-benchmark separation thresholds) and validate
every formula in two independent CPU simulators (distribution-level and agent-level,
131 conditions × 30 seeds).

## 2. What the study delivers

| Result | Statement | Baseline value |
|---|---|---|
| Public replication | PCA capability score from 12 benchmarks reproduces published values | PC1 70.8% (chat) / 78.3% (base); max score diff 0.005; max correlation diff 0.06 pp |
| Capability share | capability-explained variance R² of each safety benchmark | ETHICS 0.747, WMDP 0.737, SafetyBench 0.589 (chat) |
| Rank churn | raw vs capability-controlled residual ranking | ETHICS τ=0.206, top-5 overlap 1/5, max shift 20 ranks |
| Cancellation | equal-weight 12-benchmark composite hides entanglement | chat ρ=−9.6% vs ethics +45.3% and jailbreak −36.3% |
| LMG | block decomposition of the composites | chat ethics total R²=0.319 (knowledge 0.155, reasoning 0.047, language 0.116); base jailbreak total 0.761 |
| External cross-check | JailBench jailbreak leaderboard × Open LLM Leaderboard v2 | n=8, ρ=+4.8%, exact permutation p=0.935, R²=0.002 (not significant) |
| Prop. 1 | variance identity, W share, boundary α*=β(√(1−ρ²)−ρ), ρ_c=1/√2 | baseline W=0.703, α*=0.220 |
| Prop. 2 | developer investment equilibrium and safetywashing threshold | c*=0.90, s*=0.60, W*=0.556, γ*=0.22 |
| Prop. 3 | residual audit bias with a noisy capability proxy (κ<1) | r_aud(1/2)=0.666 vs partial 0.592; spurious signal at β=0 |
| Prop. 4 | power / sample-size limits of the partial-correlation audit (noncentral-t approximation; Fisher-z variance 1/(N−4)) | r_min(26)=0.535; power(0.3, 26)=0.306; N*(r_p=0.3)=86 |
| Prop. 5 | over-refusal correction t=−z(p_B), d=z(p_H)−z(p_B) | p_H=0.655, p_B=0.212, adjusted 0.328 |
| Prop. 6 | multi-benchmark separation contrast and proportional-loading no-go | Δ=0.28, V0=0.445, SNR²=0.176, N*=448 |
| Simulation | 131 conditions × 30 seeds, two environments, provenance-hashed parts | max deviation 0.0023 (moments), 0.0105 (agent t-test); replay byte-identical |
| Verification | 9 independent theory groups | 644 checks, 0 failures |

## 3. What decision this changes (rule 11)

- **Mechanism.** A safety score computed from a two-factor model (capability θ, pure
  safety σ) is Y = αθ + βσ + ε. The capability-explained share is
  R²_θ = (α+βρ)²/V; if the capability control is a noisy proxy or the audit has too few
  models (N = 26 gives 80% power only for partial correlations above 0.535), a
  "capability-controlled" safety comparison either misses moderate entanglement or —
  when the proxy is imperfect — manufactures a spurious safety signal. Averaging across
  benchmark families can cancel positive and negative loadings and hide the entanglement
  (12-benchmark composite ρ = −9.6% while ETHICS is 82.2% and TAP-T is −42.8%).
- **Who benefits.** Users who rely on a vendor's safety claim, procurement and compliance
  teams ranking models, and benchmark authors: anyone who consumes a safety leaderboard.
- **Design decisions that change.**
  1. Report the capability share R²_θ (with an interval) next to every safety score.
  2. Report the capability-adjusted rank audit (Kendall τ, top-5 churn, largest shift);
     on the public chat matrix ETHICS loses shared top-5 membership 4/5 and shifts 20 ranks.
  3. Never report only an equal-weight pooled benchmark composite without a sign-aware
     decomposition; split positive- and negative-loading families.
  4. State the audit's power: at N=26 models only |partial correlation| ≥ 0.535 is
     detectable at 80% power; a null correlation is not evidence of independence.
  5. Report a capability proxy with its reliability; a κ<1 control with ρ≠0 can certify a
     pure-capability benchmark (β=0) as "pure safety".
  6. Report over-refusal (p_B) next to harmful refusal (p_H) and an over-refusal-adjusted
     score; p_H alone credits discrimination (capability) to safety.
  7. For a multi-benchmark audit, require benchmarks whose safety-to-capability ratios
     differ; a proportionally loaded suite has zero separation power (SNR²=0).
- **Limits of the claim.** The measurement model is a stylised Gaussian two-factor model;
  the public analysis is descriptive over 26–27 models with wide bootstrap intervals; the
  external cross-check has n=8 and is non-significant; the simulations are synthetic and
  both environments implement the same mathematical model; a first third-party adversarial
  audit found 4 major and 8 minor defects, all fixed in this revision, but the revised
  version has not been re-audited and no human peer review has been performed.

## 4. Artefacts

| Path | Role |
|---|---|
| `latex/main.pdf`, `latex/main.tex`, `latex/macros.tex`, `latex/tables/`, `latex/figures/` | manuscript (23 pages, 12 generated tables, 7 figures); every number is a generated macro or a generated table cell |
| `latex/refs.bib` | 38 references (37 arXiv eprints + 1 Crossref DOI), all matched and cited |
| `results/public_data/` | real public data: Safetywashing CSV matrix + manifest, JailBench README table, Open LLM Leaderboard v2 extract; SHA-256 and URLs recorded |
| `results/public_data_analysis.json` | empirical analysis of Dataset A and B (replication, panel, rank audit, LMG, external check) |
| `src/public_data.py` | fetch/verify + analysis of the public data |
| `src/theory.py` | closed forms, baseline parameters, thresholds, audit/power/refusal/separation/equilibrium functions |
| `src/env_meanfield.py` | environment A: distribution-level / mean-field simulator |
| `src/env_agent.py` | environment B: agent/model-level Monte Carlo simulator (item-level refusals, adaptive developers) |
| `src/experiments.py` | condition registry (131 conditions), runner, `--check`, `--merge`, `--force`, provenance |
| `src/verify_theory.py` | 9 independent verification groups (644 checks) → `results/theory_verification.json` |
| `src/formula_claims.py` | 21 statement-level checks of the printed equations |
| `src/build_tables.py`, `src/check_numbers.py` | macro/table generation and 9-gate number audit |
| `src/verify_bib.py` | bibliography verifier against arXiv and Crossref (records input hashes) |
| `src/make_figures.py`, `figures/` | 7 figures (PNG) |
| `results/parts/`, `results/safetywashing_results.json` | synthetic simulation results (131 parts, each with code + condition SHA-256) |
| `tests/` | 19 unit tests |
| `AUDIT_CHECKLIST.md` | release checklist with the run and un-run items recorded explicitly |
| `independent_verification_report.md` | first third-party adversarial audit report (2026-12-18; 7.5/10, 0 critical, 4 major, 8 minor) |
| `audit_response.md` | point-by-point response: every audit defect and its fix, with re-verification evidence |

The public data (real) live under `results/public_data/`; the synthetic simulation output
lives under `results/parts/` and `results/safetywashing_results.json`. They are never
mixed. The two simulation environments are independent code paths, but both implement the
same mathematical model, so their agreement is not independent evidence about the model.

## 5. Validation status (as of 2026-12-18)

| Item | Status | Evidence |
|---|---|---|
| Public data retrieval and hashing | **measured** | manifest with URLs and SHA-256 (`results/public_data/manifest.json`) |
| Public-data analysis (Dataset A/B) | **measured** | `python3 src/public_data.py --analyze` → `results/public_data_analysis.json` |
| Core simulations | **measured** (CPU) | 131 conditions × 30 seeds (`results/safetywashing_results.json`) |
| Theory verification | **measured** | `python3 src/verify_theory.py` → 9/9 groups, 644 checks (includes a Monte-Carlo check of the 1/(N−4) Fisher-z null sd) |
| Unit tests | **measured** | `python3 -m pytest -q tests` → 19 passed |
| Number audit | **measured** | `python3 src/check_numbers.py --json` → PASS, 0 mismatches (9 gates, 179 macros, 21 formula claims, 12 tables) |
| Deterministic replay | **measured** | two full `--force` runs, merged JSON byte-identical (SHA-256 `acbb571270dca1e8dc2103c135e3bc4bc0a37c43be5bf9865d2d493988f862c4`) |
| Part provenance gate | **measured** | every part records code SHA-256, condition SHA-256 and a payload hash (meas/hyper) verified by `--check`; `--check` PASS |
| Bibliography | **measured** | 38 entries (37 arXiv, 1 DOI), 38 matched, 38 cited |
| Third-party adversarial audit (earlier version) | **measured** | first audit 2026-12-18: 7.5/10, 0 critical, 4 major, 8 minor defects, all fixed in this revision (`audit_response.md`) |
| Re-audit of the revised version | **not run** | the first audit covered the earlier version |
| Human peer review | **not run** | — |
| Real LLM evaluation / field data | **not run** | the empirical part is a re-analysis of published scores; no new model evaluation was run |

## 6. Reproduce (from this folder)

```bash
python3 src/public_data.py --fetch      # downloads and verifies the public data (network)
python3 src/public_data.py --analyze    # -> results/public_data_analysis.json
python3 src/experiments.py --check
python3 src/verify_theory.py
python3 src/verify_bib.py               # live arXiv/Crossref check (network)
python3 src/build_tables.py
python3 src/make_figures.py
tectonic -X compile latex/main.tex
python3 src/check_numbers.py --json
python3 src/build_package.py
```

A full re-run of the simulations (about half a minute on 4 CPU workers):

```bash
python3 src/experiments.py --force --workers 4
python3 src/experiments.py --merge
```

## 7. Known limitations

- The measurement model is a two-factor Gaussian model with linear loadings; real
  benchmark scores are bounded, noisy and sometimes discrete.
- The empirical analysis is descriptive and small: 26 chat and 27 base models, 12
  selected safety columns, wide bootstrap intervals; the external cross-check has n = 8.
- The safety panel is a selection from a larger matrix (the 12 headline columns) and the
  composites use equal weights.
- The simulations are CPU-only and synthetic; both environments implement the same model.
- The developer equilibrium assumes quadratic costs and a single representative developer.
- The over-refusal model assumes equal-variance Gaussian signals.
- A first third-party adversarial audit (2026-12-18) found 4 major and 8 minor defects
  in the earlier version; all are fixed in this revision (`audit_response.md`), but the
  revised version has not been re-audited and there has been no human peer review.

## 8. AI use disclosure

This study was carried out under the author's direction with the assistance of an AI agent
(model formulation, implementation, experiments, analysis, figures, tables, drafting and
number verification). The author reviewed the results and limitations and takes full
responsibility for the content.
