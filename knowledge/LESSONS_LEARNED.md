# LESSONS_LEARNED.md — defects extracted from TH-Lab studies and the rules that prevent them

Every entry is a real trap that was found, fixed and verified in one of the studies.
Read this before starting a study (see `AGENTS.md` §0) and **append at least one entry
when you finish** (format: `### L-<id> · <title> (<study>, <date>)`, with Symptom /
Root cause / Defence rule). The numbering continues from the highest `L-` id present.

Studies: **R1** = LIBERO reporting audit and meta-regression · **R3** = chunk/latency
limits · **Kit** = controlled GPU reproduction kit · **S2** = multi-agent algorithmic
collusion · **S3** = reward hacking and Goodhart collapse.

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

### L-15 · LaTeX control-word names cannot contain digits (reward-hacking-goodhart, 2026-12-16)
- **Symptom.** A generated macro `\newcommand{\BetaRstarAt0p5}{0.663}` aborted the
  Tectonic compile with "Missing \begin{document}" at the first macro line; no other
  error was printed.
- **Root cause.** TeX control-word names are letter-only (catcode 11); a digit ends the
  name, so `\BetaRstarAt0p5` was parsed as the undefined control word `\BetaRstarAt`
  followed by the text `0p5`, and the stray `\newcommand` broke the preamble.
- **Defence rule.** Sanitize generated macro names to letters only (digits become words,
  e.g. `0p5` -> `ZeropFive`) inside the macro emitter; keep the number audit's
  control-word scanner and add a test that every generated name matches `[A-Za-z]+`.

### L-16 · A scaling corollary that dropped the linear term, and a parameter the gradient never used (reward-hacking-goodhart, 2026-12-16)
- **Symptom.** (a) The first "blanket pessimism" proposition predicted R* = -1.25 at
  c = 0.5 from f^2 * R*_baseline, but the simulator gave -0.827; (b) the
  heterogeneous-proxy-curvature conditions reproduced the baseline numbers exactly
  (0.663 at beta = 0.5) instead of the predicted 0.618.
- **Root cause.** (a) Scaling all channel slopes by f = 1 - c/c0 scales the aligned
  true linear term r*theta by f, not f^2, so R* = K f u - (K+A) f^2 u^2 / 2 rather than
  f^2 R*_baseline (the collapse threshold and peak change accordingly). (b) The learner
  gradient was written as D - W and silently ignored the proxy curvature h_k, so the
  `hetero_h` channel specification had no effect.
- **Defence rule.** Derive every corollary from the full objective (never by scaling a
  previous formula) and check it against the simulator; when a model parameter is added
  to the theory, add a test that the simulation with that parameter differs from the
  baseline and matches the general formula (here: `general_rewards` / `hetero_h`).

### L-17 · An asymptotic sign threshold is not an any-pressure threshold (S3, 2026-12-16)
- **Symptom.** Proposition 5(iii) and the CMDP part of Corollary `cor:chi` claimed
  "`d < d_c = 2` implies `R*(t) > 0` for all `t >= 0`". Counterexamples computed by the
  independent verifier: at `d = 1.95`, `min_t R* = -0.0941` (t ≈ 2.22) although
  `R*(20) = +0.094` and `lim R* = +0.099`; at `d = 1.99`, `min_t R* = -0.1558`
  (t ≈ 2.37) although the limit is +0.020. The height `d_c = sqrt(K/gamma)` only marks
  where the t -> inf limit changes sign; the any-pressure threshold is the smaller
  `d_nc = sqrt(m) s t*/(1+t*) = 2 sqrt(m) K/(A+K) = 1.886`. The helper
  `cmdp_collapse_t` returned `inf` for all `d` with a positive `t = 1e6` value, hiding
  the window, and the tests only checked `d = 1.5` (inf) and `d = 2.5`.
- **Root cause.** A limit-derived threshold was reused as though the monotone structure
  of the unconstrained curve were preserved after the constraint binds; the helper
  inspected the far limit first instead of scanning finite t for the first sign change.
- **Defence rule.** State the asymptotic property (`t -> inf`) separately from the
  any-pressure property and give both thresholds; scan from small t for the first zero
  crossing (never short-circuit on the far-limit sign); add explicit counterexample
  tests just below the asymptotic threshold (here `d = 1.95, 1.99` must return a finite
  window with negative interior and positive limit).

### L-18 · A number audit cannot see a macro placed in the wrong context (S3, 2026-12-16)
- **Symptom.** The manuscript printed "the proxy return is 5.556 while 0.000 shortcuts
  are still used" at `eta = 0.5`; the macro `\ETwoReEtaOneCost` (0.000, the `eta = 1`
  cost) had been typed where the `eta = 0.5` cost (3.000) belongs. Every check passed
  because the value existed in the PDF and resolved against the JSON.
- **Root cause.** The number audit verifies macro → JSON fidelity and PDF presence, not
  whether the neighbouring prose is the right context for that quantity. The Korean
  summary already said "cost 3" while the English source used the wrong macro.
- **Defence rule.** After editing a sentence that embeds several macros, re-read that
  sentence against the generated table row; prefer a dedicated macro for each
  context (`ETwoReEtaHalfCost` for eta = 0.5, `ETwoReEtaOneCost` for eta = 1) and grep
  the rendered PDF text for the sentence, not only the isolated value.

### L-19 · Read figure captions and zero crossings from the plotted data (S3, 2026-12-16)
- **Symptom.** Body text and the Figure 3 caption claimed the three structural defenses
  "cross zero at the same point (1)" at `beta = 20`. The actual finite-pressure zero
  crossings are `c/c* = 0.882` (pessimism), `d/d_c = 0.999` (CMDP) and `eta/eta* = 1.000`
  (re-anchoring); the shared threshold 1.0 is only the `t -> inf` asymptotic statement
  of the Corollary.
- **Root cause.** A theorem about a limiting parameter was paraphrased as a property of a
  finite-pressure simulation plot without solving the plotted curve for its zero.
- **Defence rule.** Derive every numerical statement in a caption from the plotted data
  or closed form at the plotted pressure; if a theorem holds only in a limit, name the
  limit (`t -> inf`) in the caption and add the finite-pressure values as macros.

### L-20 · A constraint-claiming learner must report its constraint violation (S3, 2026-12-16)
- **Symptom.** The text said the primal–dual CMDP learner "tracks the constrained optimum
  closely (maximum deviation 0.0097)", but the `d = 0.1` row had mean hackable norm
  0.1711 against a budget of 0.100 (71% over), multiplier 7.907 vs closed form 13.617,
  and was still decreasing at iteration 2400. The headline 0.0097 deviation came from
  exactly that row; every other CMDP row was ≤ 0.0015. `d = 0.25` was also 1.6% over.
- **Root cause.** The summary metric (reward deviation) was reported, but the constraint
  residual itself was not; the tightest-budget row dominated the headline error.
- **Defence rule.** For any learner claimed to satisfy a constraint, report the achieved
  constraint quantity next to the budget and add a test asserting `violation <= tol`
  (with documented exceptions). If a row does not converge, label it as an unconverged,
  infeasible iterate in text, table and caption rather than as a feasible-policy value.

---

*Next id: L-21.*
