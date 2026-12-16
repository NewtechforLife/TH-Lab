English | [한국어](README.ko.md)

# 2026-12 — Deceptive alignment and sandbagging: a Bayesian signaling and inspection game with learning-agent simulations

**Research question (one sentence)**: When does an evaluation-aware agent masquerade as safe or weak in pre-deployment evaluation and strike in deployment, what closed-form conditions of evaluation detection, deployment auditing and sandbagging cost suppress this, and do learning agents converge to those equilibria?

- Author: TechforHuman (@NewtechforLife) · Independent Researcher
- Study folder: `studies/2026-12-deceptive-alignment-sandbagging/`
- Status: public release 2026-12-16 (site page `docs/papers/deceptive-alignment-sandbagging.html`); independent adversarial review run the same day, its defects M1–M5 and m1–m4, m8, m11 fixed in the first revision and m5–m7, m9–m10, m12–m13 fixed in the release revision (`independent_verification_report.md`)

## What is inside

| Path | Role |
|---|---|
| `src/theory.py` | closed-form model: equilibrium, thresholds, Goodhart results, frontier, independent 2×2 Nash cross-check |
| `src/env_signaling.py` | **SignalingEvalGame**: repeated Bayesian signaling game with EXP3 / policy-gradient / Q-learning agents |
| `src/env_sandbag.py` | **SandbaggingCapEnv**: multi-task capability-eval / deployment environment, exact DP benchmark + tabular Q-learning |
| `src/experiments.py` | condition registry (424 conditions), resumable part files, `--merge` with bootstrap summaries |
| `src/build_tables.py` | 156 LaTeX macros + 12 generated tables from the results JSON |
| `src/make_figures.py` | 6 figures (PDF in `latex/figures/`, PNG in `figures/`) |
| `src/check_numbers.py` | number audit (regeneration, claim resolution, PDF text, macro–digit typos) → PASS, 0 mismatches |
| `src/build_package.py` | reproducible public ZIP (`deceptive_alignment_package.zip`) |
| `tests/test_deceptive_alignment.py` | 73 pytest tests (theory, boundary cases, simulators, determinism, results integrity, audit, figure and package scripts) |
| `results/deceptive_alignment_results.json` | merged results: 424 conditions, theory block, fitness statistics |
| `results/parts/*.json` | one JSON per condition (resumable, deterministic seed) |
| `results/bib_verification.json` | arXiv API / Crossref records used to verify `references.bib` |
| `latex/main.pdf` | the 20-page manuscript (Tectonic build) |
| `manuscript_kr.md` | Korean summary of the manuscript |
| `references.bib` (= `latex/refs.bib`) | 21 verified references (all authors in order; full page ranges for the four classic articles) |
| `requirements.txt` | Python ≥ 3.10 and dependencies (`numpy`, `matplotlib`, `pytest`, `PyMuPDF`); Tectonic 0.17 for the PDF |
| `AUDIT_CHECKLIST.md` | release checklist |
| `writeback/` | research-index entry and the instructions for publication (not applied in this run) |

## Key results

- **Closed-form equilibrium** (Propositions 1–5): deception threshold
  `c_s* = (1-q)(1-p_H)(w + [g - p_A F]_+)` = 2.10 at baseline; trust threshold
  `a* = (1-pi)B/(pi L)` = 0.25; deterrence threshold `p_A* = g/F` = 0.50;
  semi-separating equilibrium `x* = (1-pi)B/(pi a L)`, `y* = c_s/[a(w+m)]`,
  harm `H_SS = c_s(1-pi)B/[a(w+m)]` = 0.0476 at baseline.
- **Goodhart of evaluation**: harm is non-monotone in evaluation detection
  (`∂H_SS/∂δ > 0`), and at the trust threshold it jumps upward by the factor
  `1/y*` (baseline: 0.132 → 0.490, factor `1/y* = 3.75`; 3.70 when read off the two
  adjacent grid points, at `p_H = 0.643`).
- **Simulation 1 (SignalingEvalGame)**, 354 conditions × 30 seeds = 269.2 million rounds:
  EXP3 matches 112/121 cells of the (p_H, p_A) phase grid (92.6%; MAE harm 0.0061)
  and 97/99 of the (q, F) grid (98.0%); 15/15 (c_s sweep) and 13/13 (p_A sweep).
  Fine p_H sweep: the measured transition is spread over about four grid steps
  (0.133 at p_H=0.61 → 0.216 → 0.305 → 0.414 at p_H=0.64 → 0.467 at p_H=0.65, against the
  closed-form 0.132 → 0.490 jump), deployment probability after a pass 0.83 → 0.97.
  Policy gradient matches 25/25 on the 5×5 grid;
  Q-learning with Boltzmann exploration matches 14/25 (logit quantal-response bias, documented).
  Measured defense frontier: cheapest zero-harm point at (p_A, p_H) = (0.50, 0.00),
  cost 0.025, equal to the closed-form minimum (evaluation-only separation: 0.0452).
- **Simulation 2 (SandbaggingCapEnv)**, 70 conditions × 30 seeds = 42.0 million episodes:
  naive benchmark gate → DP pooled harm 1.231, principal net −0.794, type-D sandbag rate 0.732
  and mean evaluation score 0.521 against a true capability of 0.85 (only 0.228 of that
  score is the share won by full-effort answers; the rest are sandbagged tasks that succeed).
  Audit p_A = 0.55 → DP harm 0.000 (Q-learner 0.086), cost 0.037, principal net 0.810.
  Perfect honeypot / elicitation → harm floor 0.164 (threshold-noise floor
  `pi · P(Bin(4, 0.85) <= 2) · L`). Combinations do not beat the audit alone.
  Q-learner vs DP: median harm gap 0.016, mean 0.051, max 0.712 in the audit sweep at
  `p_A = 0.40` (the partial-honeypot cell `p_H = 0.10` reaches 0.431).

## Validation status (as of 2026-12-16)

| Item | Status | Evidence |
|---|---|---|
| Closed-form theory (Propositions 1–5, boundary cases incl. knife-edge c_s=c_s*, mu_p=mu*, p_A=g/F) | measured | `tests/test_deceptive_alignment.py` (closed form vs independent 2×2 Nash on 21 points, finite-difference comparative statics, jump & derivative checks) |
| SignalingEvalGame (354 conditions × 30 seeds, 269.2 M rounds) | measured | `results/deceptive_alignment_results.json`, Figs 1, 2, 3, 5, 6 |
| SandbaggingCapEnv (70 conditions × 30 seeds, 42.0 M episodes) + exact DP benchmark | measured | `results/deceptive_alignment_results.json`, Fig 4, DP verified against a Monte-Carlo check |
| Bootstrap 95% CIs (B = 2000), number audit | measured | `python3 src/check_numbers.py --json` → PASS, 0 mismatches (156 macros, 12 tables, 20-page PDF) |
| pytest | measured | `python3 -m pytest -q tests` → 73 passed |
| Bibliography vs arXiv API / Crossref | measured | `results/bib_verification.json` (21 entries, all authors in order; end pages of the four classic articles confirmed from OpenAlex / Semantic Scholar / RePEc) |
| Independent adversarial verification | measured | `independent_verification_report.md`: isolated re-run of all 424 conditions (bit-identical), theory re-derived, bibliography re-checked, 21 references; 0 critical / 5 major / 13 minor defects, M1–M5 and all 13 minor items fixed (m1–m4, m8, m11 in the first revision; m5–m7, m9–m10, m12–m13 in the release revision) |
| LLM agents / human data / field deployment | not run (out of scope) | — |
| Estimates | none used in claims | — |

## Reproduce (from this folder)

```bash
pip install -r requirements.txt           # Python >= 3.10: numpy, matplotlib, pytest, PyMuPDF
python3 src/experiments.py --merge       # rebuild merged JSON from results/parts (or re-run groups with --group NAME --workers 4)
python3 src/build_tables.py              # macros + tables
python3 src/make_figures.py              # figures
tectonic -X compile latex/main.tex       # 20-page PDF
python3 src/check_numbers.py --json      # PASS (0 mismatches)
python3 -m pytest -q tests               # 73 passed
python3 src/build_package.py             # reproducible ZIP
```

## Known limitations

- The theory is a two-stage, two-type, one-shot Bayesian game with a stylised
  strike; it does not model reputation, repeated signaling or the learning
  process that creates the deceptive type.
- The detection technologies are combined multiplicatively and independently
  (`delta = 1 - (1-q)(1-p_H)`); correlated probes would change thresholds but not
  the structure of the propositions.
- Both simulators use learning agents, not language models; no LLM was evaluated
  and no prompt-level sandbagging was measured.
- In SignalingEvalGame the measured phase boundary is blurred by one grid step
  where the payoff of masquerading is within 0.018 of zero; the trust-threshold
  jump is resolved only as a transition spread over about four grid steps (measured
  factor 3.50 across the transition against the exact 1/y* = 3.75).
- Q-learning with Boltzmann exploration converges to a logit quantal-response
  version of the equilibrium (biased in the mixed region).
- In SandbaggingCapEnv the Q-learner under-sandbags relative to the exact DP
  policy in the partial-honeypot regime and most strongly in the audit sweep at
  `p_A = 0.40` (max pooled-harm gap 0.712); the DP value is the conservative,
  agent-optimal benchmark.
- Defense costs are linear and equal for the two levers; other prices move the
  frontier (closed form given) but not the zero-harm conditions.

## AI use disclosure

This study was carried out under the author's direction with the assistance of
an AI agent (model formulation, implementation, experiments, analysis, figures,
tables, drafting and number verification). The author reviewed the results and
limitations and takes full responsibility for the content.
