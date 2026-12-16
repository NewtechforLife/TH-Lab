English | [한국어](README.ko.md)

# 2026-12 — Reward hacking and Goodhart collapse: closed-form thresholds and four alignment defenses

**Research question (one sentence)**: under proxy-reward misspecification, when does increasing
optimisation pressure drive the true reward below the reference policy, and which alignment
defenses (KL regularisation, uncertainty pessimism, CMDP safety constraints, periodic
re-anchoring) prevent the collapse and at what cost?

- Paper PDF: `latex/main.pdf` (20 pages, English) · source `latex/main.tex`
- Package (same contents as this folder): `reward_hacking_package.zip`
- Author: TechforHuman (@NewtechforLife) · Independent Researcher · 2026-12-16
- Status: local study complete; independent adversarial verification carried out (7.5/10, 0 fatal, 4 major, 7 minor — all 11 defects fixed and re-verified); local `docs/` page prepared but **not pushed or deployed** (per instruction)

## What is inside

| Path | Role |
|---|---|
| `latex/main.pdf` · `latex/main.tex` | the paper (21 pp., English), LaTeX source, 278 macros and 13 generated tables |
| `manuscript_kr.md` | Korean summary of the paper |
| `src/theory.py` | closed-form theory: hackable-channel Gaussian proxy model, thresholds, correlation model, pessimism, CMDP, re-anchoring, heterogeneous-channel numerics |
| `src/env_pref.py` | main model PrefProxy-MDP (continuous contextual MDP) and the stochastic Rao–Blackwellised policy-gradient learner with the four defense terms |
| `src/env_cmdp.py` | control model SafetyGrid CMDP: exact occupancy-measure LP, KL soft value iteration, primal–dual tabular Q-learning |
| `src/experiments.py` | condition registry (167 conditions, 165 unique runs), resumable part files, deterministic `--merge` with bootstrap CIs and theory reference values |
| `src/build_tables.py` | emits `latex/macros.tex`, 13 tables and `results/macro_claims.json` |
| `src/make_figures.py` | generates Figs. 1–5 (`latex/figures/*.pdf` + `figures/*.png`) |
| `src/check_numbers.py` | number audit: regeneration, JSON claims, PDF text extraction, macro usage, macro-digit typo scan |
| `tests/test_reward_hacking.py` | 51 pytest tests (theory identities, learner, CMDP solvers, determinism, result integrity, number audit, M1 counterexamples, d=0.1 constraint disclosure) |
| `results/reward_hacking_results.json` | merged results (theory, 167 conditions, bootstrap summaries) |
| `results/parts/*.json` | one raw result file per unique run (165 files) |
| `results/macro_claims.json` | macro ↔ results-JSON spec map used by the number audit |
| `figures/fig1..fig5 (*.png)` | visual-check PNGs of the five figures |
| `latex/figures`, `latex/tables` | figure PDFs and the 13 generated table sources |
| `references.bib` | verified bibliography (identical to `latex/refs.bib`) |
| `independent_verification_report.md` | third-party adversarial verification report (kept in the study folder only; excluded from the public ZIP) |

## Validation status (as of 2026-12-16)

| Item | Status | Evidence |
|---|---|---|
| Closed-form theory (Propositions 1–6, Corollary, Remark) | **measured** | derivations in `latex/main.tex`; identities checked in `tests/test_reward_hacking.py`; Prop. 5(iii) now separates the asymptotic threshold $d_c=\sqrt{K/\gamma}=2$ from the any-pressure no-collapse threshold $d_{nc}=2\sqrt{m}K/(A+K)=1.886$ (negative window for $1.886<d<2$ covered by tests) |
| PrefProxy-MDP simulation | **measured** | 167 conditions (165 unique runs) × 30 seeds = 6.51 million gradient steps, 208.3 million sampled contexts, CPU only |
| Simulated vs closed-form agreement | **measured** | largest absolute deviation in true reward 0.0097 across all sweeps — produced by the unconverged CMDP row $d=0.1$; all other CMDP rows ≤ 0.0015 (KL pressure sweep 0.0038; re-anchoring 0.0000) |
| SafetyGrid CMDP (LP, soft VI, Q-learning) | **measured** | exact LP frontier on 12 budgets; primal–dual Q-learning 30 seeds; time-averaged cost matches the LP frontier. At $d=0.1$ the 2400-iteration learner has not converged: hackable norm 0.171 vs budget 0.100 (71% over) and $\nu$ 7.907 vs 13.617; reported explicitly in the paper and table. At $d=0.25$ the norm is 0.254 vs 0.250 (1.6% over) |
| Unit/integration tests | **pass** | `python3 -m pytest -q tests` → 51 passed |
| Number audit | **pass, 0 mismatches** | `python3 src/check_numbers.py --json`: 278 macros, 13 regenerated tables, 278/278 JSON claims, 278/278 macros in the 21-page PDF, 0 macro-digit typos |
| Deterministic replay | **measured (author and independent)** | re-running a condition reproduces identical seed arrays (test); `--merge` byte-identical on re-merge (SHA-256 `1073db94…d8067aa3`); independent verifier re-ran 5 representative conditions over all 30 saved seeds with max absolute difference 0.0 and identical merge hash |
| Independent adversarial verification | **done; all defects fixed** | isolated-copy report `independent_verification_report.md`: 7.5/10, 0 fatal, 4 major (M1–M4), 7 minor (m1–m7); all fixed (M1 theory/code/tests, M2 macro context, M3 finite-β zero crossings, M4 constraint-violation disclosure, m1–m7) and re-checked by compile/audit/tests |
| Public site page / repository push | **not run** | local `docs/` page, index card, sitemap and validator update prepared; no `git push` or GitHub Pages deployment performed (per user instruction) |
| LLM agents / human reward models / field data | **not run (out of scope)** | synthetic environments with tabular and linear-Gaussian policy-gradient learners |

## Reproduce (from this folder)

```bash
# 1. tests (≈7 s)
python3 -m pytest -q tests

# 2. experiments (≈31 s with 4 workers; resumable, one JSON per condition)
python3 src/experiments.py --list
python3 src/experiments.py --group all --workers 4
python3 src/experiments.py --merge

# 3. macros/tables, figures, PDF, number audit
python3 src/build_tables.py
python3 src/make_figures.py
tectonic -X compile latex/main.tex
python3 src/check_numbers.py --json   # must print PASS (0 mismatches)
```

## Known limitations

- Quadratic rewards and linear-Gaussian policies; the channel decomposition is an idealisation
  of proxy correlation. No LLM agent, human-preference reward model or language-model
  optimisation was used.
- PrefProxy-MDP draws its context independently at each step (a contextual bandit MDP); the
  hackable-channel structure is built in rather than learned.
- SafetyGrid is a 6×6 stylised gridworld with one unsafe shortcut action; the safety cost is
  identified with true harm, so the CMDP budget aligns with the oracle in a way that need not
  hold in practice.
- The CMDP constrained optimum spends the whole budget, so the budget is a value choice; only
  a tight budget recovers the oracle. The asymptotic budget $d_c=2$ and the any-pressure
  no-collapse budget $d_{nc}=1.886$ are distinct: between them the true reward is negative on a
  finite pressure window.
- Bootstrap intervals are narrow because the learner is nearly deterministic given the seed and
  conditions share common random numbers; they measure seed-to-seed Monte Carlo variation.
- Audit efficiency η and the uncertainty coefficient σ are stylised (deterministic bias
  correction; Bayesian linear reward-model design), not estimates from a real audit procedure.
- The CMDP primal–dual learner at the tightest budget $d=0.1$ did not converge in 2400
  iterations (hackable norm 0.171 vs budget 0.100); that row is reported as unconverged and its
  value is not a feasible-policy value.

## AI use disclosure

This study was carried out under the author's direction with the assistance of an AI agent
(model formulation, implementation, experiments, analysis, figures, tables, drafting and
number verification). The author reviewed the results and limitations and takes full
responsibility for the content.
