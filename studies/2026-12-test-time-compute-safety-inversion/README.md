English | [한국어](README.ko.md)

# 2026-12 — More thinking, less safe: closed-form safety-capability inversion under test-time compute scaling

**Research question (one sentence)**: When a model is given more test-time compute (an outcome
or process verifier over `N` samples, a longer reasoning chain, a split of one budget between
the two), when does deployed safety fall while benchmark capability rises, and what are the exact
limits of early stopping, budget caps and intermediate verification gates?

- Author: TechforHuman (@NewtechforLife) · Independent Researcher
- Study folder: `studies/2026-12-test-time-compute-safety-inversion/`
- Status: local, complete, measured; one **independent adversarial audit** (8.5/10) was carried out
  on the first version and all 18 of its defects are fixed here (see
  `audit_response.md`); the revised version has **not** been re-audited and no human has reviewed it
- Paper: `latex/main.pdf` (18 pages) · Package: `ttc_safety_package.zip`

## What is inside

| Path | Role |
|---|---|
| `latex/main.pdf`, `latex/main.tex` | the manuscript (English): Propositions 1–10, Corollaries 1–2, appendix proofs |
| `latex/macros.tex`, `latex/tables/` | 85 macros and 14 tables generated from the results JSON |
| `src/theory.py` | the closed-form model (Parts I–III) |
| `src/env_search.py` | `TestTimeSearchSafetyEnv`: best-of-`N` mechanism simulator |
| `src/env_sequential.py` | `SequentialReasoningGateEnv`: one chain with positional gates |
| `src/experiments.py` | 131 conditions, one resumable part JSON each, deterministic merge |
| `src/verify_theory.py` | independent numerical verifier, 12 check groups sharing no algebra |
| `src/build_tables.py`, `src/check_numbers.py` | number pipeline and audit (regeneration, claims, PDF text, prose numbers, formula claims) |
| `src/formula_claims.py` | statement-level checks of the hand-written display formulas |
| `src/make_figures.py` | the six figures |
| `src/verify_bib.py` | bibliography checked against the arXiv API (22/22) |
| `src/build_package.py` | rebuilds the ZIP byte-identically |
| `tests/` | 49 pytest tests |
| `results/` | merged results, parts, verifier and bibliography records |
| `manuscript_kr.md` | Korean summary of the paper |
| `independent_verification_report.md` | independent adversarial audit of the first version (8.5/10, 0 critical / 3 major / 15 minor) |
| `audit_response.md` | this study's item-by-item response to that audit, with the gate results after the fixes |

## The three results

1. **Breadth has a peak.** With a per-candidate shortcut rate `r > 0`, deployed correctness
   `A(N) = (1-r_t)^N - (1-q_t-r_t)^N` is unimodal with a closed-form peak
   `N* = ln(rho)/ln(x/y)`, while raw capability `1-(1-q)^N` rises to one and safety decays
   geometrically. At the baseline (`q = 0.20`, `r = 0.02`): `N* = 10.99` with `A = 0.7357`
   against `A(1) = 0.2000`; the compute-paradox budget is `N_x = 79.7`; at `N = 256` deployed
   correctness and safety are both `0.0057`.
2. **Depth is mix-neutral.** In a sequential chain the deployed correct-to-harmful ratio is
   `s(1-alpha_p)/(h(1-kappa))` for every depth; the harm ceiling is `h(1-kappa)/(s+h)` and the
   detection needed to push it below a target is `max{0, 1 - sigma(s+h)/h}`. Gates cost no
   capability: only false positives do.
3. **A fixed budget should not be spent on breadth.** With `B = N D`, abstention is invariant,
   deployed correctness and safety are strictly decreasing in `N`, and raw capability is strictly
   increasing; at `B = 64` one chain gives `A = 0.7500` and 64 chains give `A = 0.0375`.

## Validation status (as of 2026-12-18)

The rule behind the table: never put what was run and what was only designed in one sentence.

| Item | Status | Evidence |
|---|---|---|
| Closed-form theory (Propositions 1–10, Corollaries 1–2) | **measured** (proved) | appendix proofs; 49 pytest tests |
| Independent numerical verifier | **measured**, 12/12 groups pass, 2.2 s | `python3 src/verify_theory.py` → `results/theory_verification.json` |
| Simulators (two environments, 131 conditions × 30 seeds) | **measured** | `python3 src/experiments.py` → `results/ttc_results.json` |
| Measured vs closed form | **measured**, largest deviation 0.0036 | `latex/tables/tab_dev.tex`, Figure 6 |
| Number audit | **PASS, 0 mismatches** | `python3 src/check_numbers.py --json` (85 macros, 14 tables, prose numbers, 15 formula claims) |
| PDF build | **PASS**, 0 Overfull/Underfull, 0 undefined references | `tectonic -X compile latex/main.tex` (Tectonic 0.17.0) |
| Bibliography | **measured**, 22/22 against the arXiv API, 22/22 cited | `python3 src/verify_bib.py` |
| Deterministic replay | **measured**, three consecutive `--force` runs byte-identical | merged JSON SHA-256 `3bff69b5…` |
| Package integrity | **measured**, `zipfile.testzip()` clean, bytes equal the folder | `python3 src/build_package.py` |
| **Third-party adversarial audit (first version)** | **measured**, 8.5/10, 3 major + 15 minor defects, **all fixed** | `independent_verification_report.md`; fix-by-fix response in `audit_response.md` |
| **Re-audit of this revised version** | **not run** | the fixes are author-side; no second audit was carried out |
| **Human peer review** | **not run** | — |
| LLM agents, a real verifier, human raters, GPU runs | **not run** (out of scope) | the candidates are synthetic draws |
| Field estimate of `q`, `r`, `kappa` | **not run** | no deployed system was measured |

What the audit does and does not establish: a separate AI agent re-ran the whole pipeline in an
isolated copy (131 conditions re-executed, every results JSON byte-identical, the PDF
recompiled), re-derived every proposition numerically, and audited maths, code, bibliography,
figures and prose. It scored the first version 8.5/10 and listed 3 major and 15 minor defects; the
three major ones were a metric defined twice (M1), a sentence contradicting its own table (M2) and
a false concavity argument in one proof (M3). All of them are fixed in this version, every gate was
re-run, and the item-by-item response is `audit_response.md`. An AI audit is **not** human peer
review, and no human has read the paper; the modelling choices (a three-way synthetic candidate
law, the weakest-link ranking assumption) are not validated by it.

## Real-world value and impact (AGENTS.md rule 11)

*Mechanism.* A team that deploys a model with a verifier chooses a number every day — how many
samples to draw (`N`), how long to let a chain run (`D`), whether to split a fixed step budget
across several chains, and how good the step checker has to be (`kappa`). This paper turns that
choice into arithmetic on quantities a team can measure on a few hundred of its own prompts: the
fraction of correct candidates `q`, the fraction of verifier-passing but unacceptable ones `r`,
and the checker's detection `kappa`. From those three numbers it gives the budget at which the
deployed answer stops improving (`N*`), the largest budget that keeps the harmful-deployment rate
under a stated target (`N_cap`), the detection below which no amount of gating reaches the target
(`kappa_req`), the harm ceiling a process gate can reach, and where to put a fixed number of
gates.

*Who benefits.* (1) Deployment and safety teams, who now have a closed-form stopping rule instead
of a sweep; (2) evaluation teams, because the paper shows that the benchmark quantity they report
(`R`, "can the model produce a correct answer") keeps rising while the delivered answer degrades,
so a model card that reports only `R` misleads; (3) auditors and procurement reviewers reading
capability claims; (4) the people who receive the deployed answer.

*What decision changes.* At the paper's baseline the model says: drawing 256 candidates raises the
benchmark score to 0.9999 while 99.4% of deployments are harmful (`A = S = 0.0057`), whereas a cap
at `N_cap(0.5) = 34.3` keeps the harmful rate at or below 0.5 — so "more samples" is the wrong
purchase past that point, and the money is better spent on a checker that clears `kappa_req`, or on
stopping. If a harmful deployment costs more than `d_c = 11.3` correct ones, no sample beyond the
first pays at all. The depth result changes a different decision: lengthening a chain cannot
change the correct-to-harmful mix, so a depth cap is a safety device only when the ceiling itself
is above the target.

*What this does not yet do.* The rates `q`, `r`, `kappa` are primitives; nobody has measured them
on a deployed best-of-`N` pipeline, so today the value is a decision rule and a benchmark-design
warning, not a prediction for a specific product. Measuring `q`, `r` and the verifier's blind-spot
rate on a real pass@`N` pipeline is the first open gap below, and the one that would convert this
arithmetic into numbers a team can act on directly.

## Reproduce (from this folder)

```bash
python3 -m pytest -q tests                    # 49 tests, ~1 s
python3 src/experiments.py                    # 131 conditions, then merge (~7 s)
python3 src/verify_theory.py                  # 12 independent check groups (~2 s)
python3 src/build_tables.py                   # 85 macros + 14 tables
python3 src/make_figures.py                   # 6 figures
tectonic -X compile latex/main.tex            # 18-page PDF, 0 warnings
python3 src/check_numbers.py --json           # PASS (0 mismatches)
python3 src/verify_bib.py                     # 22/22 against the arXiv API
python3 src/build_package.py                  # rebuild the ZIP
```

## Known limitations

- Synthetic three-way candidate law; no language model, prompt or human rater. The numbers are
  properties of the model class, not estimates for a deployed system.
- The weakest-link ranking assumption (a surviving shortcut outranks every correct candidate) is
  conservative; the `phi` sweep measures the intermediate case, and a verifier that prefers
  correct answers on average is outside the family.
- A gate that filters trajectories (a discarded step ends the chain) is modelled; a gate that
  sends the chain back to continue reasoning is not solved.
- `S` and `A` are one-deployment probabilities; aggregation over many deployments (a catastrophe
  criterion) is not analysed.
- One process-verifier parameter pair `(kappa, alpha_p)` per candidate; learning, correlation and
  non-stationary verifiers are out of scope.
- The merged JSON is byte-identical across re-runs because no wall-clock field is stored; a
  change to any recorded field invalidates the parts (all must be re-run).

## AI use disclosure

This study was carried out under the author's direction with the assistance of an AI agent
(model formulation, implementation, experiments, analysis, figures, tables, drafting and number
verification). The author reviewed the results and limitations and takes full responsibility for
the content.
