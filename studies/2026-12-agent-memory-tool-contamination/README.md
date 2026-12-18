English | [한국어](README.ko.md)

# 2026-12 — Prompt injection and contamination propagation in shared-memory, tool-using AI agents (Study 13)

**Research question (one sentence)**: When do indirect prompt injection and stale poisoned
memory sustain an outbreak ($R_0>1$) and an endemic equilibrium across tool-using AI agents
that share memory, how do tool permissions and shared memory combine into secondary spread,
and what are the critical thresholds and cost–safety Pareto frontier of four defenses
(least-privilege partitioning, TTL forgetting, memory sanitization, provenance isolation)?

- Author: TechforHuman (@NewtechforLife) · Independent Researcher
- Manuscript: `latex/main.pdf` (19 pages) · Korean summary: `manuscript_kr.md`
- Package: `agent_memory_contamination_package.zip`
- Status (2026-12-18): completed locally, then revised after one **third-party adversarial
  audit** (`independent_verification_report.md`: 8.0/10, 0 critical, 3 major, 11 minor;
  all defects fixed, see `audit_response.md`). **No re-audit of this revised version and no
  human peer review have been performed** (see the validation table).

## 1. What the study is about

AI agents read untrusted mail, web pages and documents, keep notes in shared memory, and
hold tool permissions (write to memory, message other agents). Indirect prompt injection
and poisoned memory therefore behave like an epidemic on a population of agents with a
persistent reservoir. The study models a fraction $x$ of contaminated agents and a density
$m$ of poisoned memory notes (two-state ODE), solves it in closed form, and tests every
formula in two independent CPU environments.

## 2. What the study delivers

| Result | Statement | Baseline value |
|---|---|---|
| Reproduction number (Prop. 1) | $R_0=(\tau+\sqrt{\tau^2+4\pi})/2$; outbreak iff $\tau+\pi>1$; $R_0=\tau+\pi/R_0$ | $\tau_0=0.75$, $\pi_0=0.50$, sum 1.25, $R_0=1.175$ |
| Coupled subcritical channels | each channel alone $<1$, together $>1$ | baseline is an outbreak |
| Equilibrium (Prop. 2) | $R x^2+(1+L-R)x-L=0$, $m^\star=w_{\rm eff}x^\star/\rho$; external/tool/memory shares | $x^\star=0.2816$, $m^\star=0.1408$, 89.8% secondary |
| Permission coupling (Prop. 3) | $\pi=\pi_0\theta_w\theta_r$; boundary $\theta_w\theta_r=(1-\tau_0)/\pi_0$ | critical product 0.50 |
| Critical thresholds (Prop. 4) | $C^\star=\tau_0/(1-\pi_0)$, $f_T^\star=(1-\tau_0)/\pi_0$, $s^\star=(\tau_0+\pi_0-1)/\pi_0$, $p^\star=1-1/(\tau_0+\pi_0)$ | $C^\star=1.5$, $TTL^\star=2.5$, $\mu^\star=0.20$, $s^\star=0.50$, $p^\star=0.20$ |
| No-go regions | partition fails if $\pi_0\ge1$; TTL/sanitization fail if $\tau_0\ge1$; provenance always feasible | — |
| Critical costs (Prop. 5) | single-defence cost at $R_{\rm eff}=1$ | partition 0.0150, provenance 0.0375, sanitization 0.0400, TTL 0.0500 |
| Pareto frontier (Prop. 5) | KKT closed form for the optimal portfolio; levers switch on in unit-price order | cheapest at $r=1$: $C=1.457$, $s=0.0294$, cost 0.0149; switches at $r\approx1.030$, 0.824, 0.493 |
| Branching / stale memory (Prop. 6) | $u$ solves a quadratic; one note dies out with $q_M=1/(1+bu)$; $p_{\rm re}(M_0)=1-q_M^{M_0}$ | $u=0.147$, $q_M=0.845$, ten notes: 0.815 |
| Verification | 11 independent groups, 621 checks, all pass; 112 conditions × 30 seeds | max deviations: field 0.0044 (x), agent 0.0162 (x), 0.0082 (m) |

## 3. What decision this changes (rule 11)

- **Mechanism.** Contamination in a fleet of tool-using agents is two coupled epidemics:
  a direct tool channel ($\tau$) and a shared-memory reservoir ($\pi$). The memory channel
  is the product of a write permission ($\theta_w$) and a read exposure ($\theta_r$); it is
  invisible to a review that only counts how many tools an agent has, and it outlives the
  session that wrote it.
- **Who benefits.** The people on the receiving end of an agent fleet's mistakes: users
  whose mail is read by an assistant, patients whose records are summarised by a clinical
  agent, organisations whose invoices run through agents sharing a workspace.
- **Design decisions that change (conditional on measured parameters).**
  1. Measure $\tau$ and $\pi$ separately before buying a defence: partitioning cannot stop
     a memory-supercritical outbreak ($\pi_0\ge1$) and TTL/sanitization cannot stop a
     tool-supercritical one ($\tau_0\ge1$).
  2. Partition tools, not only teams: partitioning scales $\tau$ but leaves the per-agent
     poison density of shared memory unchanged, so memory needs TTL forgetting or
     sanitization.
  3. Provenance isolation is the only single lever that acts on both channels and on
     external injection.
  4. Permission minimisation has a linear return: halving the share of write-tool holders
     halves $\pi$.
  5. Spend along the frontier: at the baseline the cheapest zero-outbreak portfolio is a
     partition–sanitization mix (cost 0.0149) rather than any single defence; deeper safety
     targets add TTL and provenance in a fixed order.
  6. Resetting agents is not cleaning: ten surviving poisoned notes re-ignite the outbreak
     with probability 0.815.
- **Limits of the claim.** This is a synthetic CPU model (no LLM agent, no field data, no
  human peer review; one third-party adversarial audit was run on the earlier version and
  its defects are fixed, but the revised version has not been re-audited). The parameters
  are stylised and the cost coefficients are an assumed convex form; the claims are
  conditional on them.

## 4. Artefacts

| Path | Role |
|---|---|
| `latex/main.pdf`, `latex/main.tex`, `latex/macros.tex`, `latex/tables/` | manuscript (19 pages, 10 generated tables, 7 figures); every number is a generated macro or a generated table |
| `latex/refs.bib` | 27 references, all matched to arXiv/Crossref primary records |
| `src/theory.py` | closed forms, parameters, thresholds, cost frontier, branching |
| `src/env_field.py` | environment A: mean-field stochastic tau-leap + multitype branching Monte Carlo |
| `src/env_agent.py` | environment B: agent-level discrete-event simulator (compartments, permissions, TTL items) |
| `src/experiments.py` | condition registry (112 conditions), runner, `--check`, `--merge`, `--force`, provenance |
| `src/verify_theory.py` | 11 independent verification groups (621 checks) → `results/theory_verification.json` |
| `src/formula_claims.py` | 20 statement-level checks of the printed equations (16 display formulas + 4 general-$r$ inline cost formulas) |
| `src/build_tables.py`, `src/check_numbers.py` | macro/table generation and 9-gate number audit |
| `src/verify_bib.py` | bibliography verifier against arXiv and Crossref |
| `src/make_figures.py`, `figures/`, `latex/figures/` | 7 figures (PNG) |
| `results/contamination_results.json`, `results/parts/` | merged results (112 parts, each with code + condition SHA-256) |
| `tests/` | 38 unit tests |
| `independent_verification_report.md`, `audit_response.md` | third-party adversarial audit (2026-12-18: 8.0/10, 0 critical, 3 major, 11 minor) and the point-by-point fixes |
| `AUDIT_CHECKLIST.md` | release checklist with the run audit and the still un-run items recorded explicitly |

The two CPU environments are independent in code path, random streams and seeds, but both
implement the same mean-field equations: agreement between them is not independent evidence
about the modelling assumptions.

## 5. Validation status (as of 2026-12-18)

| Item | Status | Evidence |
|---|---|---|
| Core experiments | **measured** (CPU) | 112 conditions × 30 seeds (`results/contamination_results.json`) |
| Theory verification | **measured** | `python3 src/verify_theory.py` → 11/11 groups, 621 checks |
| Unit tests | **measured** | `python3 -m pytest -q tests` → 38 passed |
| Number audit | **measured** | `python3 src/check_numbers.py --json` → PASS, 0 mismatches (9 gates, 89 macros, 0 unused, 20 formula claims) |
| Deterministic replay | **measured** | two full `--force` runs, merged JSON byte-identical, SHA-256 `370072dbff01d99d204d38334ae52d30e9dde1da57423fe518ebed71575f28c5` |
| Part provenance gate | **measured** | every part records code and condition SHA-256; `--check` PASS |
| Bibliography | **measured** | 27 entries (20 arXiv, 7 DOI), 27 matched, 27 cited |
| Third-party adversarial audit (earlier version) | **run** (2026-12-18) | `independent_verification_report.md`: 8.0/10, 0 critical, 3 major, 11 minor; all defects fixed in this version (`audit_response.md`) |
| Re-audit of the revised version | **not run** | the audit covered the earlier version; no second-round audit has been performed |
| Human peer review | **not run** | — |
| Real LLM agents / field data | **not run** | parameters are stylised, not estimated from a deployment |
| Cost coefficients | **estimate** | assumed convex cost form $k_d(1/f_d-1)$ |

## 6. Reproduce (from this folder)

```bash
python3 -m pytest -q tests
python3 src/experiments.py --check
python3 src/verify_theory.py
python3 src/verify_bib.py
python3 src/build_tables.py
python3 src/make_figures.py
tectonic -X compile latex/main.tex
python3 src/check_numbers.py --json
python3 src/build_package.py
```

A full re-run of the conditions (about two minutes on 4 CPU workers):

```bash
python3 src/experiments.py --force --workers 4
python3 src/experiments.py --merge
```

## 7. Known limitations

- Synthetic CPU model with homogeneous mixing; no LLM agent, no real mailbox, memory store
  or tool layer.
- Two environments share the same mathematical model (independent code paths and streams,
  not independent assumptions).
- Poisson contacts, exponential recovery, fixed compartment sizes; heterogeneous agents,
  adaptive attackers, correlated permissions and a learning victim are out of scope.
- The Pareto frontier depends on the assumed convex cost form and coefficients; the KKT
  structure and the single-defence critical conditions remain for other prices.
- Finite-population extinction is captured only through the branching approximation.
- One third-party adversarial audit of the earlier version was run and its defects fixed;
  no re-audit of the revised version, no human peer review, no field data.

## 8. AI use disclosure

This study was carried out under the author's direction with the assistance of an AI agent
(model formulation, implementation, experiments, analysis, figures, tables, drafting and
number verification). The author reviewed the results and limitations and takes full
responsibility for the content.
