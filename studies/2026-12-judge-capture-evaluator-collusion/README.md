English | [한국어](README.ko.md)

# 2026-12 — Who grades the grader? Judge capture and evaluator collusion in automated evaluation panels

**Research question (one sentence)**: When can a model that is being graded capture an
automated judge, when does a multi-judge panel stop correcting its errors because its judges
are correlated, and which of four defenses (blind normalization, heterogeneous panel, canary
audits, rotation and cross-audit) buys the most safety per unit cost?

- Author: TechforHuman (@NewtechforLife) · Independent Researcher
- Manuscript: `latex/main.pdf` (21 pages) · Korean summary: `manuscript_kr.md`
- Package: `judge_capture_package.zip` · Audit response: `audit_response.md`

## 1. What the study is about

Automated judges now decide which models ship, which claims are approved and which applicants
advance. Two failures are usually discussed separately and are modelled together here:

- **judge capture** — the graded party spends effort on presentation (style, length,
  confidence, flattery, answers shaped to a known blind spot) rather than on being correct;
- **evaluator collusion / correlated drift** — judges drawn from one family, one prompt
  template or one leaderboard share errors, so majority voting stops correcting them.

## 2. What the study delivers

| Result | Statement | Baseline value |
|---|---|---|
| Capture optimum (Prop. 1) | interior optimum, three regimes, capture-proof inequality $k\ge V(p_{\max}-p_0)\kappa$ | $a^\star=0.337$, $p^\star=0.550$, threshold 1.65 |
| Step identity (Prop. 2) | $B(2m+1)-B(2m-1)=(2p-1)\binom{2m-1}{m-1}[p(1-p)]^{m}$ | sign flips at $p=1/2$ |
| Correlated floor (Cor. 1) | $P_A\ge\rho p$ for every panel size | floor 0.273 |
| Panel gain (Prop. 3) | $\Lambda(1/2)=\rho+(1-\rho)J\Pr[\mathrm{Bin}(J-1,\tfrac12)=m-1]$ | 1.481 |
| Capture budget (Cor. 2) | effort that crosses one half | $a_{\rm crit}=0.263$ |
| Effective judges (Prop. 4) | $J/(1+(J-1)\rho)$ (variance-equivalent; as an error equivalent the five-judge panel is worth about three) | 1.79 of five, 2.14 of thirty-one |
| Mixed panels (Prop. 5) | exact $3^F$ enumeration; no family may hold a majority **below** $p=1/2$ (the rule reverses above it) | see Table 6 |
| Canary audit (Prop. 6) | binomial power; batch must satisfy a false-alarm budget | 17 canaries for $p=0.55$ |
| Defences (Prop. 7) | rotation is a corner, cross-audit has an interior share | $\pi^\star=0.719$ |
| Ratchet (Prop. 8) | $b^\star=\eta a/\nu$; audited steady state $\eta a/(\nu+\nu_c(1-\nu)\Phi(b))$; long-run pass rate above the myopic one | 0.617 vs 0.550 |
| Reversal cell (Prop. 3) | the panel optimum is *not* always larger: two local maxima at $k=1.56$, corner selected | $a^\star_J=0 < a^\star=0.019$; panel start price 1.4395 vs 1.65 |

## 3. What decision this changes (rule 11)

Beneficiaries are the people on the receiving end of automated evaluation: patients whose
imaging tool is certified, applicants screened by a model, borrowers scored by a credit model,
users exposed to a released model. The decision the study would change, if the parameters were
estimated for a deployed judge, is the *arrangement* of judges, not the judge: (i) buy a higher price of styling rather than more judges once the judge
is near the knife edge; (ii) size the panel with the effective-count formula and stop buying
above one half; (iii) spend the audit budget on the defence that matches the capture level
(rotation and blinding when the judge is already captured, a partial cross-audit when it is
not); (iv) do not treat single-round validation as a steady state, because leniency ratchets;
(v) check where the judge sits before applying the panel-design rules, because "spread the
families" and "more judges" both reverse sign above one half.

## 4. Artefacts

| Path | Role |
|---|---|
| `latex/main.pdf` | manuscript (21 pages, 12 tables, 6 figures) |
| `latex/main.tex`, `latex/macros.tex`, `latex/tables/` | source; every number is a generated macro or a generated table |
| `src/theory.py` | all closed forms and the model parameters |
| `src/env_static.py` | environment 1: grid/golden-section optimiser, panel and canary Monte Carlo |
| `src/env_stream.py` | environment 2: multi-round adaptive stream with the ratchet and a learner |
| `src/experiments.py` | condition registry (with domain assertions), runner, deterministic merge |
| `src/verify_theory.py` | 17 independent verification groups (exact integer polynomials, grids, bisection, MC) |
| `src/build_tables.py`, `src/formula_claims.py`, `src/check_numbers.py` | macro/table generation and the 9-gate number audit |
| `src/verify_bib.py` | bibliography checked against the arXiv and Crossref primary records |
| `src/make_figures.py`, `figures/` | six figures (also copied into `latex/figures/`) |
| `results/judge_results.json`, `results/parts/` | merged results and one resumable part per condition (each part records the code + condition hash) |
| `tests/` | 41 unit tests |
| `independent_verification_report.md`, `audit_response.md` | third-party adversarial audits (Round 1 and Round 2) and the point-by-point response |

The two CPU environments (static and stream) are independent in code path, seeds and random
streams. They are not independent in every construction: both draw panel verdicts from the
same nested-shock mixture, and the static environment's optimiser and defence Monte Carlo
call the model's closed-form probability functions (Section 8).

## 5. Validation status (as of 2026-12-18)

| Item | Status | Evidence |
|---|---|---|
| Core experiments | **measured** (CPU) | 146 conditions × 30 seeds, `results/judge_results.json` |
| Theory verification | **measured** | `python3 src/verify_theory.py` → 17/17 groups PASS |
| Unit tests | **measured** | `python3 -m pytest -q tests` → 41 passed |
| Number audit | **measured** | `python3 src/check_numbers.py --json` → PASS, 0 mismatches (9 gates) |
| Deterministic replay | **measured** | two full `--force` re-runs, merged JSON byte-identical, SHA-256 `091d4f80a82bf2ef3367373e33bd6d4d103568f80065c99ffeeef990a44cd0df` |
| Part provenance gate | **measured** | every part records the code/condition hash; merge and number audit refuse a stale part |
| Bibliography | **measured** | 20 entries, all matched to arXiv/Crossref, all 20 cited |
| Third-party adversarial audit, round 1 | **run** (2026-12-18) | `independent_verification_report.md`: 6.5/10, 1 critical + 6 major + 11 minor; all defects fixed, `audit_response.md` |
| Second-round independent re-audit (Round 2) | **run** (2026-12-18) | `independent_verification_report.md` §Round 2: **8.6/10**, 0 critical, 0 major, 6 minor (R2-4–R2-9); confirmed m-11 unresolved; all six minor items and m-11 fixed in this version (`audit_response.md` §6) |
| Human peer review / expert review | **not run** | — |
| Real LLM judges / field data | **not run** | $(p_0,p_{\max},\kappa,\rho)$ are not estimated from a deployed system |

## 6. Largest model-versus-measurement deviations

| Comparison | Cells | Max abs deviation |
|---|---|---|
| panel pass probability | 53 | 0.0024 |
| capture pass rate at the optimum (panel probability vs measured panel acceptance) | 12 | 0.0041 |
| mixed-family panel | 16 | 0.0048 |
| canary detection power | 24 | 0.0035 |
| defence pass rates (both item classes) | 40 | 0.0028 |
| stream leniency $b$ | 12 | 0.0001 |
| stream panel pass rate | 12 | 0.0021 |

The capture *effort* itself agrees with the independent optimizer to machine precision
($2.2\times10^{-16}$). The mixed-panel row is a model-versus-measurement deviation over 16
panels; the 0.014 gap quoted in §4.4 of the manuscript is a different quantity (exact mixed
panel vs the equicorrelated approximation).

## 7. Reproduce (from this folder)

```bash
python3 -m pytest -q tests
python3 src/verify_theory.py
python3 src/experiments.py --force && python3 src/experiments.py --merge
python3 src/experiments.py --check          # part provenance against the current code
python3 src/verify_bib.py
python3 src/build_tables.py && python3 src/make_figures.py
tectonic -X compile latex/main.tex
python3 src/check_numbers.py --json
python3 src/build_package.py
```

CPU only, standard library plus `numpy`, `matplotlib`, `pytest` and (optionally) `pymupdf`.
No paid service, no API, no language model in the reproducible path.

## 8. Known limitations

- **No language model was run.** The judge is a one-parameter capture channel plus a two-level
  mixture panel; mapping measured judge biases to $(p_0,p_{\max},\kappa,\rho)$ is an
  interpretation, not a measurement.
- **The panel law is a modelling choice.** Pairwise correlations do not fix the joint law, and
  the mixed-panel result shows that the joint law matters.
- **Items are homogeneous and harm is constant.** Graded harm would change the optimal panel
  size.
- **The capture ceiling is exogenous.** A judge that learns from its own errors would lower
  $p_{\max}$ over time.
- **The learner does not converge at the baseline learning rate.** Its late effort is
  0.529 with no ratchet (best response 0.447) and 0.570 at $\eta=0.2$ (best response 0), a
  payoff loss of 40 % at the leniency it creates; a longer, faster run lands at 0.276
  against a long-run optimum of 0.254. It is reported as a convergence failure, not as a
  second fixed point, and is not a test of the level of Proposition 8.
- **The two CPU environments are independent in code path, seeds and random streams, but they
  share the panel's joint law.** Both draw panel verdicts from the same nested-shock mixture
  (a global shock, a within-family shock and independent votes), with the sampler
  re-implemented in each, and the static environment's golden-section optimiser and defence
  Monte Carlo call the model's closed-form probability functions (`payoff_panel`,
  `blind_pass`, `detection_power`) for part of their calculation. Their agreement confirms the
  arithmetic and the implementation of the chosen panel law, not the choice of law itself.
- **Two rounds of third-party adversarial audit were run, but there is no human expert review
  and no field trial with a real judge.** The first audit (6.5/10) found 1 critical, 6 major
  and 11 minor defects; the Round 2 re-audit of the corrected version (8.6/10, 0 critical,
  0 major, 6 minor: R2-4–R2-9) confirmed the earlier fixes except m-11 and added the six minor
  items. Every defect from both rounds is fixed in this version; the mechanical gates, the
  exact symbolic verification and the two simulators remain the evidence offered. Human
  expert review and field estimation of the parameters are still absent.

## 9. AI use disclosure

This study was carried out under the author's direction with the assistance of an AI agent
(model formulation, implementation, experiments, analysis, figures, tables, drafting and
number verification). The author reviewed the results and limitations and takes full
responsibility for the content.
