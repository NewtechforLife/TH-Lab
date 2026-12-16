English | [한국어](README.ko.md)

# 2026-12 — Multi-agent algorithmic collusion: simulation and alignment interventions

**Research question (one sentence)**: do independent learning agents that are rewarded only with
their own profit learn implicit collusion in a repeated logit Bertrand oligopoly, and which
alignment interventions (consumer-surplus penalty, exploration floor, stochastic audits with fines,
agent number and heterogeneity, learning parameters) actually dismantle it?

- Paper PDF: [multi-agent-collusion.pdf, 17 pages](https://newtechforlife.github.io/TH-Lab-Pickle/assets/multi-agent-collusion.pdf) ·
  landing page: [papers/multi-agent-collusion.html](https://newtechforlife.github.io/TH-Lab-Pickle/papers/multi-agent-collusion.html)
- Package (same contents as this folder): `multi_agent_collusion_package.zip`
- Author: TechforHuman (@NewtechforLife) · Independent Researcher · 2026-12-16

## What is inside

| Path | Role |
|---|---|
| `latex/main.pdf` · `latex/main.tex` | the paper (17 pp., English), LaTeX sources, macros and 11 generated tables |
| `manuscript_kr.md` | Korean summary of the paper |
| `src/game.py` | repeated logit Bertrand oligopoly (N=2–4) and shared-resource control game; exact Nash / collusive fixed points; consumer surplus; counterfactual payoffs |
| `src/simulation.py` | vectorised simulator: tabular Q-learning (Calvano et al. 2020 protocol), UCB1, EXP3, regret matching, mixed architectures; interventions (consumer-surplus penalty, exploration floor, audits + fines); deviation impulse response (DIR) |
| `src/theory.py` | equilibrium benchmarks, uniform-random-play Δ_rand, penalised equilibrium, grid-corner λ |
| `src/experiments.py` | condition registry (91 conditions, 87 unique runs), parallel runner with resumable part files, `--merge` with bootstrap CIs |
| `src/build_tables.py` | emits `latex/macros.tex` (134 macros), 11 generated tables and `results/macro_claims.json` |
| `src/make_figures.py` | generates Figs. 1–5 (`latex/figures/*.pdf` + `figures/*.png`) |
| `src/check_numbers.py` | number audit: regeneration, JSON claims, PDF text extraction, macro-digit typo scan |
| `tests/test_collusion.py` | 38 pytest tests (equilibria, Bellman update, index range, DIR, interventions, determinism, result integrity) |
| `results/collusion_results.json` | merged results (theory, 91 conditions, DIR) |
| `results/parts/*.json` | one raw result file per unique run (87 files) |
| `results/macro_claims.json` | macro ↔ results-JSON spec map used by the number audit |
| `figures/fig1..fig5 (*.png)` | visual-check PNGs of the five figures |
| `latex/figures`, `latex/tables` | figure PDFs and the 11 generated table sources |
| `references.bib` | verified bibliography (identical to `latex/refs.bib`) |
| `multi_agent_collusion_package.zip` | the complete package (125 files, byte-identical to this folder's package files) |

## Validation status (as of 2026-12-16)

| Item | Status | Evidence |
|---|---|---|
| Simulation results (tabular Q-learning, UCB1, EXP3, regret matching; logit and shared-resource games) | **measured** | 91 conditions (87 unique runs) × 30 seeds × 800,000 periods = 4.752 billion agent–period steps on CPU; merged results committed with the part files |
| Unit/integration tests | **pass** | `pytest -q tests/test_collusion.py` → 38 passed |
| Number audit | **pass, 0 mismatches** | `python3 src/check_numbers.py --json`: 134 macros, 11 regenerated tables, 134/134 JSON claims, 134/134 macros found in the 17-page PDF |
| Deterministic replay | **measured** | independent verifier re-ran five conditions over all 30 saved seeds: maximum absolute difference 0.0; merged JSON byte-identical (SHA-256 `439dc41f…6385389`) |
| Independent adversarial audit | **done; defects fixed** | isolated-copy audit scored the pre-fix package 8.0/10 (0 fatal, 3 major, 3 minor). All six were fixed before release: four arXiv author records, two internal absolute paths, the control-game payoff-index name/direction, the sensitivity cell count, the DIR definition text, and the 0.63 pt overfull box |
| LLM pricing agents | **not run (out of scope)** | the agents are tabular/bandit learners; no LLM API was called |
| Full-history state for N≥3 | **not run** | N=2 uses the exact last price profile; N≥3 uses a compressed (own last action, mean rival price) state, K² states per agent |
| Real markets, physical robots, field data | **not run** | stylised simulation only |

The rule behind the table: never put what was run and what was only designed in the same sentence.

## Reproduce (from this folder)

```bash
# 1. tests (≈5 s)
python3 -m pytest -q tests/test_collusion.py

# 2. experiments (≈30–40 min on 4 CPU cores; resumable, one JSON per condition)
python3 src/experiments.py --list
python3 src/experiments.py --group algo        --workers 4
python3 src/experiments.py --group cs_penalty  --workers 4
python3 src/experiments.py --group floor       --workers 4
python3 src/experiments.py --group audit       --workers 4
python3 src/experiments.py --group sensitivity --workers 4
python3 src/experiments.py --merge

# 3. tables, figures, LaTeX, audit
python3 src/build_tables.py
python3 src/make_figures.py
tectonic -X compile latex/main.tex          # Tectonic engine; portable command
python3 src/check_numbers.py                # -> VERDICT: PASS (0 mismatches)
```

The experiments are deterministic: each condition uses the same random stream (`seed = 20261216`,
30 seeds advanced simultaneously) and saved part files can be re-run to reproduce identical numbers.
Runtime per condition is ≈70 s on one core for Q-learning; `p=0.4` of the audit grid and the
Q+RM / regret-matching conditions are slower (up to ≈160 s). The runner writes each condition's JSON
as soon as it finishes, so an interrupted call can simply be started again.

## Headline numbers (baseline: logit Bertrand, N=2, Q-learning)

| Quantity | Value |
|---|---|
| Collusion index Δ (95% CI) | 0.847 [0.806, 0.884] |
| Uniform-random-play benchmark Δ_rand | 0.497 |
| Consumer-surplus retention | 0.263 |
| Punishment share / depth | 100% / 0.942 |
| Return to collusive level | 5.87 periods (97% of seeds) |
| Deviations deterred (discounted net gain < 0) | 90% |
| State coverage of post-deviation states | 100% |
| CS penalty λ=0.25 → Δ / CS retention | 0.281 / 0.753 |
| Exploration floor minimum → Δ (at ε_floor) | 0.319 (0.20) |
| Audit collapse frontier pF | 0.8 (myopic benchmark 1.0) |
| (α,γ) grid: positive cells / range | 25/25, 0.155–0.922 |
| Control game (shared resource), Q-learning N=2 → Δ | 0.858 (Nash-normalised payoff index 0.142 = 1−Δ) |

## Known limitations (stated in the paper, §7)

1. **Tabular and bandit learners, not LLM agents** — prompt-level alignment and LLM pricing agents
   are not tested.
2. **Stylised demand** — one differentiation parameter μ, symmetric firms, no cost/demand
   uncertainty, capacity or consumer dynamics.
3. **Compressed state for N≥3** — the steep Q-learning decline with N (0.308 at N=3, 0.107 at N=4)
   is partly an artefact of the K² state compression and the fixed horizon and must not be read as
   "more firms make collusion hard".
4. **Fixed horizon, no convergence stopping** — 800,000 periods; some slow-learning cells of the
   (α,γ) grid may not be fully settled.
5. **Δ has a non-zero random-play benchmark** — Δ_rand = 0.497, so mid-range Δ is not evidence of a
   collusive strategy on its own; the deviation impulse response is read alongside it (and does not
   apply to memoryless learners such as UCB1).
6. **One random stream, 30 seeds, one parameter set** — common random numbers narrow the bootstrap
   intervals relative to independent streams.
7. **No communication, no leniency policy, no strategic algorithm choice.**

## AI use disclosure

This study was carried out under the author's direction with the assistance of an LLM agent (model
formulation, simulator and learner implementation, experiment design and execution, statistics,
figures, tables, drafting and number verification). Every number in the paper is emitted by a
generator script from the released results file and verified by the number audit; theoretical claims
are checked against the simulator by the test suite. The author reviewed the results and limitations
and takes full responsibility for the content.
