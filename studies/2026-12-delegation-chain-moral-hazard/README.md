English | [한국어](README.ko.md)

# 2026-12 — Who verifies the verifier? Blame diffusion and moral hazard in multi-level delegation chains

**Research question (one sentence)**: When a principal audits only the terminal outcome of a
multi-level delegation chain (an orchestrator, its sub-orchestrators and parallel workers),
when does verification effort collapse with depth and width, what are the closed-form
recovery thresholds of provenance attribution, Shapley responsibility, joint-and-several
liability, escrow and depth caps, and does a committed signal-based contract trade safety
against cost along the predicted frontier?

- Author: TechforHuman (@NewtechforLife) · Independent Researcher
- Study folder: `studies/2026-12-delegation-chain-moral-hazard/`
- Status: complete, CPU-only, locally validated (no GPU, no LLM training or API, no paid service).

## What is inside

| Path | Role |
|---|---|
| `src/theory.py` | closed forms: tree size `N(D,M)`, baseline tipping point `x*`, thresholds `N*=A/c`, `w*`, `kappa_sat`, attribution / Shapley / joint-and-several / escrow payoff differences, agency-cost bound, welfare thresholds, exchange rates |
| `src/env_chain.py` | `DelegationChainContractEnv`: the delegation-chain learning environment (replicator flow in logit coordinates with Monte-Carlo drift; S=30 parallel trajectories) |
| `src/env_parallel.py` | `ParallelWorkerAuditEnv`: partially observable orchestrator / parallel-worker audit, exact sequential DP value, committed signal-based contract (two-variable linear programme), deterministic DP policy, no-commitment mixed equilibrium, Monte-Carlo forward evaluator |
| `src/experiments.py` | condition registry (121 conditions: 106 chain, 9 drift, 6 parallel), one resumable JSON per condition, deterministic `--merge` |
| `src/verify_theory.py` | independent verifier: 11 check groups, every closed form re-derived by a different route |
| `src/build_tables.py` | LaTeX macros + 16 generated tables + `results/macro_claims.json` |
| `src/make_figures.py` | 8 figures (vector PDF + PNG preview) |
| `src/check_numbers.py` | number audit: regeneration, claim resolution, PDF text, macro/digit scan, formula claims |
| `src/formula_claims.py` | statement-level numeric checks of the hand-written display formulas (LESSONS L-33) |
| `src/verify_bib.py` | every reference re-checked against the arXiv API / Crossref |
| `src/build_package.py` | byte-identical public ZIP |
| `tests/` | 39 pytest tests: every closed form, threshold, convention and simulator path |
| `results/` | merged results, one part file per condition, `theory_verification.json`, `bib_verification.json` |
| `latex/` | manuscript source, generated macros/tables, compiled PDF (22 pages) |
| `manuscript_kr.md` | Korean summary of the manuscript |
| `AUDIT_CHECKLIST.md` | release checklist |
| `independent_verification_report.md` | author-side replay record and the automated verification log |

## Headline results

| Item | Value |
|---|---|
| Critical tree size `N* = A/c = p_A p_0 F / c` | 8 (baseline `A` = 2.0, `c` = 0.25) |
| Depth cap `D*(M)` at `M` = 1 / 2 / 3 | depth 8 / 3 / 2 (8 / 7 / 13 agents, `N(D,M) <= N*`) |
| Measured collapse boundary (depth sweep `M=1`; width sweep `D=2`) | verify for `N <= 7`, collapse at `N = 8 = N*` in both sweeps |
| Closed-form tipping point `x*(N) = (N/N*)^{1/(N-1)}` | `x*(2)=0.25`, `x*(4)=0.794`; prediction correct in 14/14 tipping cells |
| Threshold sweeps (p_A at N=6/10, F at N=12, c at N=6) | measured transitions at 0.375 / 0.625 / 15.0 / 0.333 — all equal to the closed form |
| Liability-budget lower bound `N c/(p_A p_0)`; pool minimum at N=12 | 15.0; agency cost `AC(N) = a c N/(p_0 F_max)` = 0.10 / 0.20 / 0.40 at N=4/8/16 |
| Welfare threshold `H_min(N)`; largest N worth verifying at H=6 | `H_min(8)=5.5`, `H_min(12)=8.25`; `N_w = 8` |
| Feasibility bound of the audit probability | `p_A^min <= 1` iff `N <= p_0 F_max/c`, which equals `N*/p_A = 16` only at the penalty cap `F = F_max` (not `N*`); `p_A^min(N*) = p_A` |
| Attribution: threshold `kappa*(12)=0.0455`, saturation `1/N*=0.125`, recovery `kappa_rec(4)=0.50` | measured boundary between `kappa=0.05` (collapsed) and `0.08` (verified); recovery at `kappa >= 0.50` |
| Shapley responsibility (kappa=1) and joint-and-several: `c <= A`, no depth threshold | verified at `N=12,16,20` (`x=1.000`) |
| Individual escrow `w* = c/(p_A p_0) = 1.25` (total bond `N w*`) | measured boundary between `w=1.20` (collapse) and `1.25` (verify) |
| Hysteresis at `N=4` | collapses in the `F=4` block on the way down, stays collapsed up to `F=16` (`N*=12.8`) |
| Drift validation (simulator batch vs closed form, 5 rules) | 9 conditions, max gap 0.0071, mean 0.0019 |
| Parallel-worker audit (K=4): minimum monitoring cost for full verification | T 0.500, L 0.236, R 0.500, D 0.025 (committed signal contract; `20x` cheaper than terminal-only). The deterministic DP policy at `b=4` reaches only the mixed equilibrium and costs 0.4741 (about `19x` the LP) |
| Conditions / seeds / seed-rounds | 121 (106 chain + 9 drift + 6 parallel) / 30 / 6.5 million |
| pytest / macros / tables / figures / pages | 39 passed / 172 / 16 / 8 / 22 |
| Third-party adversarial verification | two rounds on 2026-12-17: 6.5/10 (0 critical, 6 major, 11 minor), then 8.5/10 on the corrected manuscript (7 new minor items N1–N7) — all 24 items fixed and re-verified here (`independent_verification_report.md` Parts II–V) |
| Bibliography vs primary sources | 17/17 entries verified (arXiv API / Crossref) |

## Validation status

| Item | Status | Evidence |
|---|---|---|
| Closed-form theory (Propositions 1–7, Corollaries 1) | algebraic claims proved in Appendix A | `tests/` (39 passed), `src/theory.py` |
| Independent numerical verification (11 check groups) | measured: PASS | `results/theory_verification.json`, `src/verify_theory.py` |
| `DelegationChainContractEnv` (106 conditions × 30 trajectories) | measured | `results/delegation_chain_results.json` |
| `ParallelWorkerAuditEnv` (exact DP, brute force, Monte Carlo) | measured | same file, `tests/` |
| Number audit | PASS, 0 mismatches (172 macros, 16 tables, 22-page PDF) | `python3 src/check_numbers.py --json` |
| Formula claims (printed display formulas vs theory) | PASS, 0 mismatches | `src/formula_claims.py` |
| Tectonic compile | 0 Overfull, 0 Underfull, 0 Missing character, 0 undefined references | `tectonic -X compile latex/main.tex` |
| Bibliography | 17/17 PASS | `results/bib_verification.json` |
| Deterministic replay (author side) | 8 conditions re-run identical (excluding wall-clock `runtime_s`); merged JSON byte-identical on re-merge (SHA-256 `2b107fae…`) | `independent_verification_report.md` |
| Third-party adversarial verification | two rounds on 2026-12-17 (isolated copies, 121/121 conditions replay identical); all 17 defects of round 1 and the 7 new minor items of round 2 are fixed in this revision | `independent_verification_report.md` Parts II–IV (verdicts) and III, V (remediation) |
| Human peer review | not run | — |
| LLM agents / human data / GPU | not used | — |

## Reproduce (from this folder)

```bash
python3 src/experiments.py --group all --workers 4     # ~16 s, writes results/parts/*.json
python3 src/experiments.py --merge
python3 src/verify_theory.py                            # independent numerical verifier
python3 src/build_tables.py
python3 src/make_figures.py
tectonic -X compile latex/main.tex                      # portable: Tectonic
python3 src/check_numbers.py --json
python3 src/verify_bib.py                               # needs the arXiv / Crossref APIs
python3 -m pytest -q tests
python3 src/build_package.py
```

## Known limitations

- Synthetic two-action agents (verify / shortcut); no LLM, prompt or human rater was used.
- Weakest-link defect technology (a single shortcut lets the defect through); other
  technologies change the polynomial form of `Delta(x)` but not the `1/N` dilution.
- Binary verification, risk-neutral agents, a single terminal audit.
- `S = 30` are 30 parallel noisy trajectories of one symmetric mean-field process from a
  single protocol seed, with common random numbers across conditions; bootstrap intervals
  cover trajectory noise only.
- Wherever both equilibria exist the simulator reports the outcome reached from the stated
  starting rate `x_0`; there is no equilibrium-selection theory.
- The logit coordinate saturates near `x=1`, producing the one-block lag of the hysteresis
  collapse and the slow recovery ramp of the late switch.
- `ParallelWorkerAuditEnv` is a one-shot audit game with a binary free log signal; the
  committed signal-based contract assumes commitment to a static audit randomisation, and the
  deterministic DP policy and the no-commitment mixed equilibrium are reported alongside.
- No human peer review. Two rounds of third-party adversarial verification were completed on
  2026-12-17 (6.5/10 then 8.5/10); all extracted defects (6 major, 11 minor, then 7 new minor)
  are fixed in this revision; the numerical and replay evidence is in
  `independent_verification_report.md`.

## AI use disclosure

This study was carried out under the author's direction with the assistance of an AI agent
(model formulation, implementation, experiments, analysis, figures, tables, drafting and
number verification). The author reviewed the results and limitations and takes full
responsibility for the content.
