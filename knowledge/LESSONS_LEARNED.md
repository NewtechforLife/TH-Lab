# LESSONS_LEARNED.md — defects extracted from TH-Lab studies and the rules that prevent them

Every entry is a real trap that was found, fixed and verified in one of the studies.
Read this before starting a study (see `AGENTS.md` §0) and **append at least one entry
when you finish** (format: `### L-<id> · <title> (<study>, <date>)`, with Symptom /
Root cause / Defence rule). The numbering continues from the highest `L-` id present.

Studies: **R1** = LIBERO reporting audit and meta-regression · **R3** = chunk/latency
limits · **Kit** = controlled GPU reproduction kit · **S2** = multi-agent algorithmic
collusion.

---

### L-01 · Citation chaining contaminates "standard" numbers (R1, 2026-12-16)
- **Symptom.** The "standard" LIBERO numbers for π0, π0.5, GR00T-N1 and Octo do not appear
  in their primary papers; 327 π0 citations carry 125 distinct value sets (half of them the
  same four numbers in a different column order); only 64.2% of 1,616 standard-model
  citations match the primary source exactly.
- **Root cause.** Papers cite papers that cite papers; the copied table loses its column
  order and conditions, and nobody returns to the primary table.
- **Defence rule.** Verify each number in the primary source table; record its provenance;
  never treat a secondary citation as a ground truth. Report the match rate against primary
  sources, not only the mean.

### L-02 · Missingness is not random; median substitution and low EPV hide it (R1, 2026-12-16)
- **Symptom.** Simulator version is missing in 100% of coded papers and maximum episode
  length in 98.6%; filling them with a median makes the table look complete, and a
  regression with few events per variable (EPV) becomes overconfident.
- **Root cause.** Missingness is part of the measurement protocol, not noise; median
  substitution erases it and low EPV inflates the explanatory share of whichever block has
  more parameters.
- **Defence rule.** Report item-level missingness as a result; never impute silently; state
  EPV and use only sparse models for small samples; show complete-case and subset
  sensitivity side by side.

### L-03 · The explanatory ordering flipped across specifications (R1, 2026-12-16)
- **Symptom.** The initial claim "protocol matters ten times more than the model" was
  withdrawn: protocol-to-model LMG ratio is 1.52:1 on 60 complete cases but flips to
  1.26:1 (logit), 1.13:1 (three-level) and 0.78:1 on the 10 fully observed papers.
- **Root cause.** A headline read from one specification on a subset that changes with the
  transformation and coding rule.
- **Defence rule.** Run the specification curve before a directional claim; if the sign of
  the conclusion depends on the sample or transformation, state "not identified in this
  sample" and withdraw the claim in the paper and on the site.

### L-04 · AI recoding is not a human second coder (R1, 2026-12-16)
- **Symptom.** A blind re-code by an AI agent produced a reliability figure that could be
  read as inter-human Cohen's κ.
- **Root cause.** The second coder was another AI pass, not a person.
- **Defence rule.** Label AI re-coding as such, never as human κ; keep "human double
  coding: not run" in the validation-status table; call the result a minimum check.

### L-05 · The one-step Euler integrator illusion (R3, 2026-12-16)
- **Symptom.** A "stability limit" 40–50 ms and an "impulse pass rate 94–97%" looked like
  properties of the plant/scheduler. With the exact zero-order-hold discretisation the
  same loop is stable at every period (ρ = 0.0014 at 500 ms); with 50 sub-steps the RMSE
  stays in 0.193–0.401 rad from 5 to 100 ms and every impulse cell fails (peak 0.202 →
  0.347 rad against 0.06 allowed; nonlinear arm 0.517 rad).
- **Root cause.** One semi-implicit Euler step per control period is an integrator
  artefact at 40–50 ms, not physics.
- **Defence rule.** Cross-check every stability or pass-rate claim against an exact
  discretisation or a high-substep integrator; state which integrator the result belongs
  to; narrow the theorem's scope when the artefact is found.

### L-06 · Starved state jumped instead of holding (R3, 2026-12-16)
- **Symptom.** When no chunk was available, the controller jumped to the arriving chunk's
  endpoint instead of holding the last executed command. Ramp success on starving cells
  was 30.8%; after the fix it fell to **15.4%**.
- **Root cause.** The starvation branch was not tested against the definition of "hold".
- **Defence rule.** Write an explicit unit test that the starved state equals the last
  executed command; treat an optimistic anomaly in one cell as a bug suspect first, not
  as a result.

### L-07 · A LaTeX control word glued to a digit silently changes a number (R3, 2026-12-16)
- **Symptom.** `\ZohRhoHalf0` was read by TeX as `\ZohRhoHalf` + "0": the printed value
  became 0.5170 instead of 0.517.
- **Root cause.** A macro name followed directly by a digit is tokenised as the macro plus
  the character; no compiler error is raised.
- **Defence rule.** Always brace macros (`{}`), and run a scanner that flags any control
  word followed directly by a digit; the number audit includes this check and fails on it.

### L-08 · arXiv co-author metadata was incomplete or misattributed (S2, 2026-12-16)
- **Symptom.** Four `@misc` entries were wrong: three listed only the first author
  (`agrawal2025`, `chica2024`, `grondin2025`) and one was misattributed to "Alba, D." while
  arXiv:2511.21802 is by Sriram Tolety (key renamed `tolety2025`).
- **Root cause.** References were written from a title search or memory instead of the
  arXiv API record.
- **Defence rule.** Generate or check every arXiv entry's authors, title and year against
  the arXiv API (`export.arxiv.org/api/query?id_list=...`); list **all** authors in order;
  when a key is misattributed, rename the key everywhere and recompile.

### L-09 · Internal absolute paths leaked into docs and the ZIP (S2, 2026-12-16)
- **Symptom.** `README.md` and `manuscript_kr.md` contained an absolute workspace path to the
  Tectonic binary, and the same files were inside the release ZIP (the command is not portable
  anyway).
- **Root cause.** A local command was pasted into public documentation and the package was
  rebuilt without re-scanning.
- **Defence rule.** Document portable commands only (`tectonic -X compile latex/main.tex`
  from the study root); scan text files **and** PDF text **and** ZIP entries for absolute
  workspace, Users or home paths, Windows profile paths, personal email and phone patterns
  (the regex is in `platform/audit_repo.py`); rebuild the ZIP after any fix and scan it again.

### L-10 · "Welfare index" ran the wrong way in the control game (S2, 2026-12-16)
- **Symptom.** `table_ctrlres` reported `cs_index` as a "welfare index". In the
  shared-resource game total payoff W = Nπ is higher at the cooperative extraction x^M
  (W^M = 0.25) than at Nash (W^N = 0.2222), so (W−W^M)/(W^N−W^M) is 1 at Nash and 0 at the
  cooperative point — it equals 1−Δ, the reverse of welfare. Q-learning N=2 row: Δ=0.858,
  "welfare index"=0.142.
- **Root cause.** The logit consumer-surplus formula was reused unchanged in a game where
  the total-payoff benchmark is ordered the other way; the column name suggested a level.
- **Defence rule.** Evaluate every index at both benchmarks (Nash and cooperative) and
  check the sign/direction; name an index by its normalisation (e.g. *Nash-normalised
  payoff index*, 1 at Nash, 0 at cooperative, = 1−Δ) rather than by a welfare level; make
  the caption and body text say `1−Δ` explicitly.

### L-11 · The collusion index has a non-zero random-play benchmark (S2, 2026-12-16)
- **Symptom.** Uniform random play on the Calvano price grid already earns Δ_rand = 0.497
  for N=2 (0.681 for the control game); an exploration floor of 1.0 returns exactly 0.497,
  which looks like a "collusion rebound" if Δ is read alone.
- **Root cause.** The grid is centred above the Nash price, so even noise sits above Nash
  profit.
- **Defence rule.** Compute Δ_rand exactly by enumerating all K^N profiles; validate the
  simulator against it (ε_floor=1 reproduces it to three decimals); always report Δ next to
  Δ_rand and the deviation impulse response (DIR); note that DIR does not apply to
  state-free learners such as UCB1.

### L-12 · Prose drifted from the implementation (S2, 2026-12-16)
- **Symptom.** Three drifts in a paper that passed its number audit: (a) the sensitivity
  paragraph named three exception cells while six cells are below Δ_rand=0.497; (b) DIR
  described p̄ as the mean over the counterfactual path while the code uses the last third
  (periods 20–29) and defined depth over t≥1 although the code takes min over all
  periods including t=0; (c) min_time was described as "first period below 0.9" but the
  code returns the argmin.
- **Root cause.** The number audit checks macros, not prose definitions; hand-written
  exception lists go stale.
- **Defence rule.** Derive exception lists from the results array and enumerate them
  exactly; write every metric definition from the code (or point to the tested function);
  add a test for the metric boundary (t=0 included); after any wording change re-run the
  compile and audit and re-read the paragraph against the output.

### L-13 · Cosmetic defects are still release defects (S2, 2026-12-16)
- **Symptom.** A 0.63 pt overfull `\hbox` from an unbreakable inline tuple; the Korean
  manuscript said "TeX Live, XeTeX" while the build engine was Tectonic; an `inputenc`
  ignored warning.
- **Root cause.** Warnings were treated as harmless and the toolchain was described from
  memory.
- **Defence rule.** Reject Overfull boxes (rephrase the line); document the real engine and
  portable command; treat every compiler warning as a to-do or explain it once in writing.

### L-14 · "Deterministic" is only proven by a re-run diff (S2, 2026-12-16)
- **Symptom.** Determinism was asserted from the seed design until an independent verifier
  re-ran five conditions over all 30 saved seeds in an isolated copy: maximum absolute
  difference 0.0 and the merged JSON was byte-identical (SHA-256 `439dc41f…6385389`).
- **Root cause.** A claim about reproducibility that was not yet checked by replay.
- **Defence rule.** Store one JSON per condition, keep the merge deterministic, and have a
  second party re-run saved seeds and diff the arrays before calling the pipeline
  deterministic.

---

*Next id: L-15.*
