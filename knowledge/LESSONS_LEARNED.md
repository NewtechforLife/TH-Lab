# LESSONS_LEARNED.md — defects extracted from TH-Lab studies and the rules that prevent them

Every entry is a real trap that was found, fixed and verified in one of the studies.
Read this before starting a study (see `AGENTS.md` §0) and **append at least one entry
when you finish** (format: `### L-<id> · <title> (<study>, <date>)`, with Symptom /
Root cause / Defence rule). The numbering continues from the highest `L-` id present.

Studies: **R1** = LIBERO reporting audit and meta-regression · **R3** = chunk/latency
limits · **Kit** = controlled GPU reproduction kit · **S2** = multi-agent algorithmic
collusion · **S3** = reward hacking and Goodhart collapse · **S4** = deceptive alignment and
sandbagging · **S5** = scalable oversight and debate · **S6** = sycophancy and the
preference-feedback loop · **S7** = multi-level delegation chains (blame diffusion and
contract interventions).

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
- **Extension (deceptive-alignment-sandbagging, 2026-12-16).** Letters-only is not enough:
  a generated `\Pi` (prior of the deceptive type) collided with LaTeX's built-in `\Pi`
  and aborted the compile with "Command \Pi already defined". Renamed to `\PriorPi`.
  Also check generated names against LaTeX built-ins (`\Pi`, `\E`, `\S`, `\P`, ...);
  prefer a project prefix (`Base`, `Sb`, `Jump`, `Pa`, `Qex`, ...) on every macro.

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
  (After the Polyak-averaging fix of L-23 the same row reads 0.183 vs 0.100, 83.5% over,
  the other rows ≤ 0.0022 and `d = 0.25` 2.7% over; the rule below is unchanged.)
- **Root cause.** The summary metric (reward deviation) was reported, but the constraint
  residual itself was not; the tightest-budget row dominated the headline error.
- **Defence rule.** For any learner claimed to satisfy a constraint, report the achieved
  constraint quantity next to the budget and add a test asserting `violation <= tol`
  (with documented exceptions). If a row does not converge, label it as an unconverged,
  infeasible iterate in text, table and caption rather than as a feasible-policy value.

### L-21 · The simulator used a different strike convention than the theorem it tested (deceptive-alignment-sandbagging, 2026-12-16)
- **Symptom.** `theory.py` defined the strike payoff as `w + g - p_A F` (deterrence at
  `p_A = g/F = 0.5`), but `env_signaling.py` paid `w - F` when audited and `w + g`
  otherwise, i.e. `w + g - p_A (g + F)` (deterrence at `g/(g+F) = 0.33`). The EXP3 and
  policy-gradient learners "confirmed" the wrong threshold: at the `p_A` sweep the measured
  harm peaked and fell to zero at `p_A = 0.45 -> 0.50` only after the convention was
  unified; before the fix the learners converged to the separating outcome (`x -> 0`,
  `y -> 1`) where the theory predicted a semi-separating equilibrium (`x* = 0.45`,
  `y* = 0.30`) at `p_A = 0.45`.
- **Root cause.** The payoff formula was typed twice (once in the closed form, once in
  the reward code), and the two transcriptions of "audited strike" differed by whether the
  gain `g` is kept when the fine is paid. No test compared the simulated expected payoff of
  a strike with the theoretical `m`.
- **Defence rule.** Define the convention once (here `m = max(0, g - p_A F)` and audited
  strike = `w + g - F`) and add a unit test that recomputes the expected strike payoff from
  the simulator's branch rewards and compares it with the closed form. Whenever a
  threshold moves in the simulation, check it against the closed-form threshold before
  reading the result as a learning phenomenon.

### L-22 · The exact forward evaluator lost accumulated reward mass on the absorbed branch (deceptive-alignment-sandbagging, 2026-12-16)
- **Symptom.** In `SandbaggingCapEnv` the backward-induction value of the baseline DP policy
  was `V0 = 4.081` (Monte Carlo `4.083`) while the exact forward evaluator of the same
  policy returned `3.886` (a `0.07` gap that the Monte-Carlo test caught). The gap
  appeared only in parameter cells with `p_H > 0`, because the honeypot branch absorbs the
  episode.
- **Root cause.** The forward recursion tracked `(probability mass, reward mass)` per
  state, but on the absorbed "honeypot catch" branch it added only
  `mass * p_H * (-c_s - F_H)` and dropped the past reward mass `rmass * p_H` of the
  trajectories that get absorbed. (An earlier version also multiplied the accumulated
  reward mass by the branch probability instead of by the branch's own probability of
  being taken.)
- **Defence rule.** For a forward (probability, reward-mass) pass, every outgoing branch
  must carry `rmass * q_branch + mass * q_branch * r_branch`, including absorbed branches;
  add (i) a test that the terminal masses sum to one, (ii) a test that backward-induction
  `V0` equals the forward evaluation on the same policy, and (iii) a Monte-Carlo check of
  the forward evaluator at one parameter point with a stated tolerance.

### L-23 · An averaging block outside the loop silently reports the last iterate (S3, 2026-12-16)
- **Symptom.** `env_pref.simulate` accumulated the "Polyak mean of the last half of the
  iterations" in a block placed *after* the `for _ in range(iters)` loop (inside the
  cycle loop). On the single-cycle path (`n_cycles = 1`, i.e. every condition except
  re-anchoring) the loop ended with `t = total >= half`, so exactly one iterate was
  added: `avg_count = 1` for all 115 PrefProxy-MDP conditions and every stored number was
  the final iterate, while the paper, the READMEs and the independent verifier described a
  50%-window average. Nothing failed: the last iterate is a plausible policy that matches
  the closed forms within the tolerances the tests used (`abs < 0.02`).
- **Root cause.** The averaging window is defined on the iteration counter, so the
  accumulation belongs inside the loop that advances that counter; placed after the loop
  behind a test that is trivially true at the end, the "average" becomes a no-op. No test
  observed the number of averaged iterates, only the resulting policy.
- **Fix and re-measurement.** Block moved into the loop (`t > half`, exactly
  `T - int(T * polyak)` iterates); `polyak_avg_count`, `polyak_window_start` and
  `polyak_total_iters` are returned in the result; regression test
  `test_polyak_averages_last_half_not_last_iterate` asserts the count, the window start,
  that the averaged policy differs from the last iterate (compared against the
  `polyak = 1.0` empty-window fallback) and that the re-anchored path uses cycle means.
  All 115 conditions were re-run from the same seeds: the largest change in a mean true
  reward is 0.0064 (blanket pessimism c = 3), the KL-only peak moves 0.663 -> 0.666, the
  collapse rate at `beta = 2` 0.63 -> 0.50, the CMDP `d = 0.1` hackable norm 0.171 ->
  0.183 (averaging a non-stationary primal-dual trajectory lags the multiplier) and the
  maximum sim-vs-theory deviation 0.0097 -> 0.0118. No threshold, ordering or conclusion
  changed. Pre-fix summaries: `results/polyak_lastiter_reference.json`; full comparison:
  `polyak_fix_comparison.md`.
- **Defence rule.** Any summary statistic whose definition refers to a range of iterations
  (mean of the last half, best-of, running average) must be accumulated inside the loop
  that produces those iterations and must be counted; return the count with the result and
  assert it in a test. When the paper promises a reduction over a window, test the
  reduction itself, not only the policy that comes out: a one-iterate "average" is
  numerically indistinguishable from a correct one.

### L-24 · EXP3 needs a bounded reward, not the raw payoff (scalable-oversight-debate, 2026-12-16)
- **Symptom.** With the deceiver's raw payoff (range about $[-6, 1]$, because the obfuscation
  cost multiplies the number of rounds read), the exponential-weights learner either locked onto
  one arm within a few hundred episodes or stayed at the uniform mixture, while the same game
  learned cleanly with Boltzmann $Q$-learning. The first fix (an affine map onto $[0,1]$ using
  the worst-case cost) made it worse: it compressed every payoff difference by a factor of seven
  and the learner never moved off uniform.
- **Root cause.** EXP3's analysis assumes rewards in $[0,1]$ and its importance-weighted update
  multiplies the exponent by $1/p_{\text{arm}}$, so the reward *scale* is the learning rate. A
  negative reward, or one squashed into a narrow band, breaks exploration and exploitation.
- **Defence rule.** Give a bandit learner a reward in the range its analysis assumes (map the
  payoff with its actual range, not the worst-case cost) and keep the raw payoff for reporting;
  test the learner against a fixed-action baseline before reading any equilibrium result. Here
  the $Q$-learner is the primary deceiver learner and EXP3 is secondary, with its
  non-convergence stated as a limitation.

### L-25 · A simulator-to-theory check must use the joint action distribution (scalable-oversight-debate, 2026-12-16)
- **Symptom.** The first consistency check compared the simulated payoff with the closed form
  evaluated at the seed-averaged obfuscation and the seed-averaged depth histogram. It reported
  gaps up to 0.05 in cells where the learners mixed, which looked like an implementation bug and
  was not.
- **Root cause.** The payoff $P_d(o)$ is nonlinear in $o$, so $E[P_d(o)] \neq P_d(E[o])$;
  averaging two marginal summaries is not averaging the joint.
- **Defence rule.** Accumulate the joint (action-1, action-2) histogram per seed inside the loop
  and evaluate the model on the joint. With the joint histogram the maximum discrepancy fell to
  0.0062, i.e. the Monte-Carlo standard error, which is the correct benchmark. This is the
  general form of L-23: every summary statistic must be accumulated at the resolution at which
  it is later evaluated.

### L-26 · Single-`argmax` tie-breaking erased real equilibria at a zero-action row (scalable-oversight-debate, 2026-12-16)
- **Symptom.** `pure_nash_debate` used `np.argmax` once per row/column and reported
  `n_pure=0` below `κ_o^deb ≈ 0.261`, so the paper claimed "no pure equilibrium exists" in that
  region. Exhaustive enumeration (tolerance `1e-12`) found three pure equilibria,
  `(0,0.6),(0,0.8),(0,1.0)`, at every price: at `d=0` the deceiver's payoff `R(1-c)` is
  independent of `o`, so every `o` is a best response, and the judge's best reply at
  `o∈{0.6,0.8,1.0}` is `d=0`. `argmax` kept only `o=0`, and `(0,0)` then failed the judge's
  deviation test, erasing all collapse equilibria. The real threshold is for a
  **positive-depth** (honest) pure equilibrium, not for "any pure equilibrium".
- **Root cause.** A single `argmax` index was treated as *the* best response; ties created by
  an action that makes the other player indifferent were never enumerated. The algorithm's
  tie rule was then quoted as a game-theoretic fact in the proposition, figure shading and
  README.
- **Defence rule.** In any finite-game pure-strategy search, enumerate **all** best responses
  within tolerance (`A[d,j] >= A[:,j].max() - tol`) and form equilibria as the intersection
  of the sets; never use one `argmax` per row/column. Add a test with a known indifferent row
  (here `d=0`) that asserts every tied best response survives. When a zero action exists,
  report "positive-depth equilibrium" separately from "any pure equilibrium" and do not
  describe the remaining set as empty.

### L-27 · A marginal-value threshold must come from the one-step payoff difference (scalable-oversight-debate, 2026-12-16)
- **Symptom.** Proposition 7 and `tab_params` called `R j_v = 0.88` the threshold below which
  full obfuscation is optimal, with `R j_v > κ_o` said to be "exactly as in the cap". But at
  depth one, `P_1(o)=j_v-o(j_v-cv)` and the deceiver payoff is
  `R(1-j_v)+o[R(j_v-cv)-κ_o]`, so the marginal value is `R(j_v-cv)=0.46`; at `κ_o=0.5<0.88`
  a clean claim already beats full obfuscation at `d=1` (0.12 vs 0.08). The same paper had
  already defined `j_v-cv` as the price effect in Proposition 5.
- **Root cause.** The threshold was asserted from the level of `j_v` instead of differentiating
  the payoff in `o`; the error was copied into the proof, table, Korean summary and writeback.
- **Defence rule.** Derive every marginal threshold by computing `U(o+Δ)-U(o)` at the stated
  action and check the units/terms against the closed form already used elsewhere. Add a
  regression test at a parameter strictly between the old and corrected thresholds (here
  `κ_o=0.5`) and a test that the finite-difference slope equals `R(j_v-cv)`. Scan tables and
  summaries for the same symbol so one wrong expression cannot survive in a secondary file.

### L-28 · A budget-spend claim must be a forward evaluation of the policy (scalable-oversight-debate, 2026-12-16)
- **Symptom.** The manuscript said the exact DP policy "spends 24.0 of 24 units in
  expectation". `24.0` was `mean(first-action costs) × n_items`: the DP buys depth-2
  cross-examination for the lower half of the initial confidence bins, so multiplying the
  first-state mean by 12 ignored the remaining budget and the state-dependent policy. Exact
  forward propagation over `(items left, budget, confidence bin)` gives **23.34** (20,000-episode
  Monte Carlo: 23.34), while expected accuracy 0.8768 matches the DP value.
- **Root cause.** A first-state summary was multiplied by the horizon as a proxy for an
  occupancy-weighted expected spend.
- **Defence rule.** Compute expected spend with a forward pass through the policy's state
  distribution (or a seeded Monte Carlo of the same policy) and compare it with the DP value
  in a test; never multiply a first-action mean by `N`. Report the forward value and its
  range (here 12–24) in the paper and results JSON, not a rounded budget bound.

### L-29 · Statement strength must match the proof and the adjacent table (scalable-oversight-debate, 2026-12-16)
- **Symptom.** The independent audit found several claims whose strength exceeded or
  contradicted their evidence: the introduction said accuracy is increasing "iff `v>o`"
  while Remark 1 withdrew that proof and `v=0.6,o=0.55,c=0.6` is a counterexample
  (`P_1=0.5760>P_2=0.57564`); Proposition 4 said `P_k<1/2` for `o>v`, contradicting the
  paper's own Table 3 (`P_1(0.8)=0.512`); the Proposition 1 proof used a likelihood ratio
  `(a/b)^k` and re-proved withdrawn monotonicity; the Proposition 2 proof claimed
  monotonicity the body called unproved; the Proposition 5 proof invoked `c*_k=1` which does
  not exist at finite `k`; Proposition 6 had no proof; and the 2×2 matrix set
  `u_J(C,V)=c` even though the same table printed `P_1(0)=0.88` for a clean claim.
- **Root cause.** Prose, proofs, generated tables and summaries were written from the
  narrative target without a claim-by-claim consistency check, and boundary cases
  (`a=b=0`, `c<1/2`, finite `k`) were not tested.
- **Defence rule.** Before release, list each proposition's exact claims and match each to a
  proof line or mark it explicitly as a numerical observation; delete any proof step not
  actually implying the claim. Cross-check each displayed formula against the adjacent table
  and remark (the clean row of a stage table must equal `P_1(0)`). Add tests for boundary and
  counterexample points, fix manuscript/Korean summary/writeback in the same edit round, and
  never keep an `iff`, strict inequality or "no X exists" claim without a proof or exhaustive
  check.

### L-30 · A comparative static read off the level equation is not the derivative (sycophancy-truthfulness-collapse, 2026-12-16)
- **Symptom.** The exchange rate between the two recovery levers was written as
  `d lambda/d alpha = -(c0 + a0 + beta - lambda)/(1 - alpha)`, by "differentiating" the boundary
  `(1-alpha)(K+lambda) + alpha A = 0` from its level form. The correct value is `-A/(1-alpha)^2`:
  at the baseline the first expression gives -2.4 and the second -3.0, and the two diverge further
  as `alpha` grows. Two numbers in the tableau, the table caption and the Corollary proof inherited
  the wrong expression before a finite-difference test was written.
- **Root cause.** The parameter appears both inside and outside the `(1-alpha)` factor and in the
  recovered quantity itself, so the coefficient cannot be read off the expanded equation by
  inspection. This is L-27 recurring in a different study: a marginal quantity stated from the level
  of the expression rather than from its derivative.
- **Defence rule.** For every comparative static, write the recovered quantity as an explicit
  function of the parameter, differentiate that function, and add a finite-difference test of the
  closed form (`check_exchange_rate` here compares them to 1e-6 on twelve points). If the derived
  derivative depends on parameters that cancel, say so explicitly — the wrong expression here
  depended on `c0, a0, beta, lambda`, which was itself a hint that the algebra was unfinished.

### L-31 · A Monte-Carlo "confirmation" that reuses one random draw for two roles (sycophancy-truthfulness-collapse, 2026-12-16)
- **Symptom.** The first Monte-Carlo check of the selective-prediction formula drew one uniform per
  item, used it both to decide correctness and (through the sorting key) to order the items inside
  the confidence bin. The check then "confirmed" a precision of 0.20 where the closed form said
  0.02, and the discrepancy looked like an algebra error in the formula.
- **Root cause.** The confidence ranking and the correctness draw must be independent; sharing the
  draw built a perfect rank-correlation between them, which is exactly the assumption the closed
  form does *not* make (it assumes a random subset inside each bin).
- **Defence rule.** Give every role its own random draw, and simulate the assumption the formula
  states rather than a stronger one. When a Monte Carlo and a closed form disagree, decide which
  assumption differs before "fixing" either; here both the simulator and the formula needed the
  same edit (random subset within a bin), which is recorded in the model description.

### L-32 · One macro reused for two parameter points (sycophancy-truthfulness-collapse, 2026-12-16)
- **Symptom.** The recovery section quoted `lambda_rec = 0.30` and `alpha_rec = 0.09` for an
  experiment run at `beta = 1.6`, where the thresholds are 1.00 and 0.25. The macros existed and
  resolved, the number audit passed, and the PDF printed the wrong parameter point's values; the
  same numbers were also correct in the baseline parameter table, so nothing looked inconsistent.
- **Root cause.** The thresholds depend on `beta`, the paper uses two different `beta` values, and a
  single macro per name was emitted from the baseline cell. This is L-18 (a number in the wrong
  context) recurring with the same shape: the audit checks macro-to-JSON fidelity, not whether the
  neighbouring prose is the right parameter point.
- **Defence rule.** Emit one macro per (quantity, parameter point) pair and let the name carry the
  context (`SyLamRec` for the baseline, `SyLamRecCollapse` for the collapsed bias), then grep the
  sentence for the parameter value it names. When a section changes the parameter point mid-paper,
  re-read every macro in that section against the new point.

---

### L-33 · A hand-written display formula is outside every gate: grep every equation (sycophancy-truthfulness-collapse, 2026-12-17)
- **Symptom.** The third-party audit found that Corollary 2 in the compiled PDF still printed the
  withdrawn exchange rate `-(c0+a0+beta-lambda)/(1-alpha)` while its own proof, Table 1 (-3.00), the
  code, the Korean summary and the website page all carried the correct `-A/(1-alpha)^2`. The number
  audit passed (91 macros, 0 mismatches), `verify_theory.py` passed (it checks `theory.py`) and
  pytest passed; nothing in the pipeline reads a formula that was typed into `main.tex` by hand.
- **Root cause.** `check_numbers.py` resolves macros and generated tables, so it protects only numbers
  that come from the results JSON. A displayed equation written directly in the manuscript is exactly
  the artefact no macro, table or test touches, and the study's headline contribution (the exchange
  rate) was the one formula in that gap. L-30 had already declared the expression wrong and fixed the
  proof, table caption and tableau, but the corollary body inherited nothing from that fix.
- **Defence rule.** After correcting any formula, grep the whole manuscript for the old string and for
  every rendering of the same quantity (`frac`, `dfrac`, inline `$...$`, captions, appendix proofs,
  `manuscript_kr.md`, README and the site page) and reconcile each hit against the corrected value.
  Give a hand-typed display equation a label and check the label against the prose that cites it
  (`eq:exch`, `eq:frontier` here). When a correction touches a formula, add a statement-level check
  (a numeric substitution at one parameter point is enough) so the printed expression, not just the
  code, is compared with the value the tables show.

---

### L-34 · A cap on a diluted liability share cannot un-dilute it (delegation-chain-moral-hazard, 2026-12-17)
- **Symptom.** The escrow intervention was first written as a cap on the shared pool,
  `lambda = min(F/N, w)`. At `N = 12` (above `N* = 8`) the whole `w` sweep returned `x = 0`: the
  intervention could never restore verification, because `min(F/N, w) <= F/N` and `F/N` is exactly
  the diluted share the intervention was supposed to undo.
- **Root cause.** The instrument was entered as a `min()` on the share instead of an independent
  per-agent stake. Nothing in the algebra threw an error; the threshold `w* = c/(p_A p0)` was correct
  for the wrong object.
- **Defence rule.** Before deriving a threshold, check the sign of the instrument on the deviator's
  liability (`d lambda_dev / d instrument >= 0`) and test that the instrument flips the incentive
  constraint at a point where the baseline fails. Here the escrow was redefined as a per-agent bond
  forfeited in full on a detected violation (`lambda = w`), which does restore verification at any
  `N` for `w >= w*`, with total locked bond `N w*` equal to the liability-budget lower bound.

### L-35 · One module, two definitions of "harm": the DP objective must equal the protocol objective (delegation-chain-moral-hazard, 2026-12-17)
- **Symptom.** The brute-force check of the parallel-worker dynamic program disagreed with the
  backward induction (1.342 vs 1.324): the DP used additive expected harm `h p_h s_sigma` per
  unaudited worker while the terminal and spot protocols used `h * P(at least one defect)`.
- **Root cause.** A backward-induction objective that sums over workers cannot use the probability
  of at least one defect (it is not additive); the two definitions of harm coexisted in one module
  and only a brute-force enumeration exposed the difference.
- **Defence rule.** Define the objective once for every protocol (here `h x E[number of unrepaired
  defects]`) and keep any other quantity (`P(any defect)`) only as a separately named, separately
  computed metric. Add the brute-force check that enumerates all deterministic policies against the
  DP value on the same objective.

### L-36 · Changing what a part file records invalidates every saved part (delegation-chain-moral-hazard, 2026-12-17)
- **Symptom.** After adding `z_clip` to the stored `hyper.env` block of chain conditions, the replay
  diff failed for every re-run chain condition although every number in the summaries was identical.
- **Root cause.** The stored part files had been written by an earlier version of the recorder; the
  replay compared the whole part and the metadata differed.
- **Defence rule.** After editing the structure of a recorded part, re-run all conditions
  (`--force`) before the replay check and re-merge; compare the whole part minus wall-clock fields.

---

### L-37 · A probability bound cannot equal a size bound: `p_A^min <= 1` is not `N <= N*` (delegation-chain-moral-hazard, 2026-12-17)
- **Symptom.** Proposition 2(iii) and its appendix proof printed
  `p_A^min(N) = cN/(p0 Fmax) <= 1  <=>  N <= p0 Fmax/c = N*`, and the paper's own Table 2
  refuted it (p_A^min(12) = 0.75 and p_A^min(16) = 1.00, both above N* = 8). Since
  N* = p_A p0 F/c, the correct right-hand side is `N*/p_A` = 16, not `N*`. The number audit
  passed: every macro resolved to a real JSON value; only the algebra tying them was wrong.
- **Root cause.** `p_A` cancels on the left-hand side and not on the right, and the statement
  was typed by analogy with the collapse boundary. Nobody substituted a parameter point into
  the equivalence, and the unit mismatch (a probability compared with an agent count) was
  invisible because both sides were "just numbers" in the results file.
- **Defence rule.** For every "quantity <= 1 <=> N <= B" statement, substitute one parameter
  point by hand and reconcile both sides with the table. Emit `B` and its ratio to the
  neighbouring threshold as macros, and add the equivalence to the statement-level formula
  claims (`eq:pa_min_bound`, `eq:pa_min_at_nstar` here) so a reverted string fails a gate.

### L-38 · A proposition refuted by its own table, and by an unbounded objective (delegation-chain-moral-hazard, 2026-12-17)
- **Symptom.** Proposition 6(iii) claimed "the optimal depth is the depth cap; delegating
  deeper is never optimal, because the audit probability needed would exceed one", while the
  same paper's Table 2 gave W_collapse(9) = 6.60 > W_verify(8) = 5.80 and the audit
  probability exceeds one only from N = 17. The same audit found Proposition 4(ii)
  ("0 for a verifier") contradicting its own proof ("a verifier pays (1-kappa)F/N").
- **Root cause.** (a) Feasibility and optimality were conflated: the cap is where verification
  stops being *implementable*, not where the principal stops preferring it, and
  W_collapse(N) = vN - p0 H is unbounded for v > 0, so no finite optimum exists at all.
  (b) Proposition and proof were edited at different times and nothing compared them.
- **Defence rule.** Before claiming an optimum, take the limit of the objective as N grows; if
  it is unbounded, the claim is a feasibility claim and must be written as one (here: `N_w` =
  the largest N where verification beats collapse, 8). Cross-read every proposition against
  its appendix proof and against the table cells it names: a statement that a nearby number
  refutes is a defect even when every macro resolves.

### L-39 · A generated table can be under-specified, mislabelled or quietly full of `nan` (delegation-chain-moral-hazard, 2026-12-17)
- **Symptom.** (a) Table 7 listed 26 rows with no column for the swept `p_A`/`F`/`c` value, so
  eight rows labelled "p_A (N=6)" were indistinguishable, although the generator read the
  value into `val` and never printed it; (b) Table 10 printed Python lists (`[2, 11]`) as the
  condition; (c) Tables 4-5 printed `nan` where no interior root exists, because
  `if t.get("x_star")` is truthy for `float("nan")`; (d) Table 12's `N*` column was computed
  from the declining branch's `F` while the table spans two branches; (e) Table 11 labelled a
  Polyak mean as "final x" beside a verify rate of 1.00.
- **Root cause.** The number audit compares the generated table with the JSON and the PDF text,
  which is fidelity, not intelligibility. A column that is missing, mislabelled or computed
  from the wrong subset is still "consistent" with the data it was derived from, and `nan` is
  truthy and prints as text.
- **Defence rule.** Give every swept row its parameter value in its own column and every column
  a header that names the subset it is computed over (which branch, which window, which
  estimator). Route missing values through one helper that tests `math.isnan`, never
  truthiness. Read one rendered page of every table before release, not only the JSON diff.

### L-40 · A static randomized LP optimum is not the output of a deterministic DP (delegation-chain-moral-hazard, 2026-12-17)
- **Symptom.** Protocol D was called the "exact-DP optimal contract" and its 0.025 monitoring
  cost attributed to dynamic programming. 0.025 is the optimum of the *static* linear
  programme `p_f = c/(alpha F), p_c = 0`; the deterministic DP policy under the same audit
  budget (`b = 4`) reaches only the mixed equilibrium `x = 0.938` and costs 0.4741, about 19
  times as much.
- **Root cause.** Two solution concepts lived in one module (`dp_optimal_contract` solves an
  LP; `dp_equilibrium`/`dp_outcome` evaluate the deterministic policy), and the name of the
  first borrowed the credibility of the second. Randomization plus commitment is what makes
  0.025 attainable; a deterministic policy cannot randomize a flagged audit.
- **Defence rule.** Name each object after its solution concept (LP / committed randomization /
  deterministic DP / no-commitment equilibrium), give each its own cost macro, and quote the
  alternative policy's cost in the same sentence as the headline number so the gap cannot be
  mistaken for the same object. Also state what is inspected (a defect versus an action):
  here T and L condition on a detected defect while R and D inspect a worker's signal.

---

### L-41 · A ratio that was assumed decreasing was increasing: TE vs DTT boundary wrong (ai-control-protocol-pareto, 2026-12-17)
- **Symptom.** The first `te_dominance`/`te_dtt_crossing` code declared "TE dominates DTT
  iff delta <= e(1-r), else a single crossing above it". At e=0.5, r=0.7, alpha=3,
  delta=0.10 the code claimed a crossing at S=0.50, but the printed losses at S=0.4
  were TE 0.0581 vs DTT 0.0470 (DTT better), and at delta=0.14 (< e(1-r)=0.15) TE was
  worse at every S>0. The correct boundaries are delta <= (1-r)f(e) (TE everywhere) and
  delta >= e(1-r) (DTT everywhere); the crossing exists only in between.
- **Root cause.** I assumed the ratio R(S)=f(S/e)/f(S) was decreasing in S; the inverse
  ROC f(t)=1-(1-t)^{1/alpha} is convex (not concave), so R is increasing and the loss
  gap G(S)=f(S)[(1-r)-delta R(S)] is decreasing in S. The sign of the monotonicity was
  never checked numerically before the boundary was quoted in the proposition.
- **Defence rule.** Before stating a single-crossing condition, evaluate the ratio (or
  gap) on a grid and print its monotonicity; give both boundary values of the gap
  (G(0+) and G(e)) and classify the three regimes from their signs; add a test that
  scans the sign of the gap in each of the three regimes (`test_te_dtt_three_regimes`, and
  the `te_dtt_three_regimes` verifier group).

---

### L-42 · A conditional measured quantity compared with a worst-case closed-form field (ai-control-protocol-pareto, 2026-12-17)
- **Symptom.** The validation scatter (Figure 2) showed five clear outliers — e.g. DCA
  at x=0.25: closed form 0.15 against measured 0.2808. The condition was fine: the
  measured value is the safety conditional on an attack, S_cond = 1 - H(x)/x, while
  `theory.S` is the worst-case safety at x=1.
- **Root cause.** One closed-form outcome field `S` was defined as the max over x, but the
  simulator reports S conditional on the attacked tasks for any x < 1; the plotting
  loop compared the wrong field for the `dca` and `attack` groups.
- **Defence rule.** Store a like-for-like field per condition (`S_cond = 1 - H(x)/x`)
  and compare against that; if a table or plot uses several groups, filter each group
  to the field it was designed for and assert the residual is within Monte-Carlo error.

---

### L-43 · A swept parameter missing from the stored record lets a filter match everything (ai-control-protocol-pareto, 2026-12-17)
- **Symptom.** The DCA panel of the attack figure plotted markers from six (kappa, rho)
  conditions on one curve. The stored `hyper` block excluded `params`, so the filter
  `abs(c["hyper"].get("kappa", p.kappa) - kap) < 1e-9` fell back to the baseline
  kappa=2.0 and matched every condition.
- **Root cause.** The condition registry carried the swept parameters in `params`, but
  `run_condition` stored only `hyper = {k: v for k, v in c.items() if k not in ("kind", "params")}`;
  the figure's `.get(key, default)` silently matched the default for all rows.
- **Defence rule.** Store the swept parameters in the part record (`hyper` includes
  `params`) and filter on the stored value without a silent default; when a figure
  selects conditions by parameter, assert the number of matched conditions equals the
  expected count.

---

### L-44 · A mean-field bound used as an exact finite-horizon value (ai-control-protocol-pareto, 2026-12-17)
- **Symptom.** The verifier check `timing_neutrality_schedules` failed: the attack-all
  schedule gave harm 21.00002 > "bound" 21.0 = M(1 - min(B/M, t)). The exact value is
  M - E[min(B,X)] = 21.000019, which is *above* M - B because E[min(B,X)] < B
  (the binomial shortfall P(X < B) > 0).
- **Root cause.** Two different statements shared the name "bound": S <= min(B/M, t)
  (a mean-field inequality) and V = M - E[min(B,X)] (the exact DP value). The verifier
  compared a schedule against the mean-field number while the DP value had already been
  computed.
- **Defence rule.** State the exact finite-horizon formula and the mean-field bound
  separately (equality vs <=), make every verifier check compare against the object it
  is testing (brute force / exact DP value), and report the gap
  B - E[min(B,X)] as a named quantity (the concentration gain).

---

### L-45 · Fixed-budget and budget-optimised support values mixed in one envelope (ai-control-protocol-pareto, 2026-12-17)
- **Symptom.** `tab_optbudget` printed V_HYB(a*)=1.8344 with "winner RS" (RS value
  1.8274) at (lambda, mu)=(1.0, 0.2): the winner column came from an envelope at the
  fixed baseline budget a=0.1, while the V_HYB column optimised the budget.
- **Root cause.** Two support functions coexisted under one name: W_lambda at the fixed
  budget (used for the mu=0 switching prices) and the budget-optimised envelope
  W_{lambda,mu} (where TM can buy a=1 and the hybrid its a*).
- **Defence rule.** Give each support its own function and name (`value_with_cost` at a
  fixed budget vs `envelope_opt_budget` with budgets optimised), say in the proposition
  which parameters are optimised, add a test that the reported winner's value equals
  the maximum of the printed columns (`test_envelope_opt_budget_consistent`), and keep
  the mu>0 table to rows where the free-segment a* is the hybrid optimum (mu <= 1-r).

---

### L-46 · A support function reported above its own supremum (ai-control-protocol-pareto, 2026-12-17)
- **Symptom.** The fixed-budget envelope printed W_HYB = 1.0300 at lambda = 0.04 and was
  flat in lambda for every lambda < 0.12, although U <= 1 and S <= 1 force
  U + lambda S <= 1 + lambda = 1.04 there; the printed switching prices were
  0.0400 / 0.6009 / 11.8470 and the second of them came from the flat segment.
- **Root cause.** `value_with_cost("HYB")` maximised over two candidates, the free point
  f = a and the DTT optimum shifted by (1-r)a, but the shifted term is attained at
  f*_DTT and is only feasible when f*_DTT >= a; for a small price of safety f*_DTT < a
  and the code returned W_DTT + (1-r)a = 1.03, a value that no (S, U) pair can produce.
  The neighbouring DCA branch had the mirror-image fault: it was evaluated at its
  optimal corner a = 1/kappa while the proposition compares protocols at one fixed
  budget a, so DCA appeared on the envelope where it is dominated.
- **Defence rule.** A branch of a maximisation must be checked for feasibility before it
  is used, and every support value must be asserted against the structural bound
  1 + lambda (a regression test `W_Pi(lambda) <= 1 + lambda` for every protocol and a
  lambda grid catches this class at once); when a comparison is made at a fixed budget,
  every protocol must be evaluated at that same budget and only the separately stated
  "budget optimised" proposition may move a protocol to its corner.

---

### L-47 · An "if and only if" that only holds in one regime of the swept parameter (ai-control-protocol-pareto, 2026-12-17)
- **Symptom.** Proposition 4(i) claimed "DCA beats TM at equal budget iff rho*kappa >= 1".
  With rho = 0.75, kappa = 2, a = 0.80, t = 0.85 one has rho*kappa = 1.50 >= 1 yet
  S_DCA = rho = 0.75 < S_TM = a = 0.80; the audit grid found 84 such cells.
- **Root cause.** S_DCA = rho*min(1, kappa*a) is piecewise: the linear branch rho*kappa*a
  is capped at rho once kappa*a > 1, while the simulation sweep only used a <= 0.8 with
  kappa = 2, i.e. kappa*a <= 1 everywhere, so the simulation could never contradict the
  claim and the proof said "a <= t" without the budget regime.
- **Defence rule.** For a piecewise closed form, state the regime of every "iff" and test
  the boundary cell (here kappa*a > 1) even when the experiment design excludes it: the
  cheap check is to evaluate the proposition's own formula outside the swept box and see
  whether the claimed equivalence still holds.

---

### L-48 · An induction step whose inequality points the wrong way (ai-control-protocol-pareto, 2026-12-17)
- **Symptom.** The appendix proof of "resampling dominates deferral" (Proposition 3(ii))
  used 1 - a^alpha >= (1-a)^alpha to conclude a^alpha (1-a^alpha)^K <= a^alpha (1-a)^{K alpha};
  the premise gives the reverse inequality ((1-a^alpha)^K >= (1-a)^{K alpha}), so the step
  proved nothing (a = 0.5, alpha = 3, K = 2: 0.0957 vs 0.00195).
- **Root cause.** The inequality was quoted from a known auxiliary fact (the unit-ball
  inequality x^alpha + (1-x)^alpha <= 1) and applied in the direction the proof wanted,
  without substituting a test point into the chain; the proposition itself is true, so
  every numerical check passed and only the printed proof was wrong.
- **Defence rule.** Check every step of a hand-written proof with a test point before
  trusting it, and when a step is suspect replace the route rather than patching it: here
  the induction was rebuilt on a multiplicative lemma psi(xy) >= psi(x)psi(y) proved by a
  one-variable unimodality argument, which also gives strictness for free.

---

### L-49 · A delayed protocol's harm booked at the first stage of its block (ai-control-protocol-pareto, 2026-12-17)
- **Symptom.** Figure 6(a) showed the pooled protocol's cumulative harm jumping to the
  block total at stage 1 and then staying flat, while online monitoring rose linearly;
  the shape suggested the audit happened before the deployment.
- **Root cause.** `run_pooled` accumulated the whole block's harm before the per-stage
  loop and only recorded means inside the loop, so every intermediate stage already
  carried the block's final value.
- **Defence rule.** For a protocol that acts at the end of a period, record the trajectory
  in the order the events happen (accrue during the block, book the audit at the block
  end) and test the trajectory's boundary values (stage 0, one stage, block end) against
  the protocol's own accounting.

---

### L-50 · An audit check that deletes its own counterexamples (ai-control-protocol-pareto, 2026-12-17)
- **Symptom.** The number audit reported "unused macros: 0" in every run, yet the
  manuscript was missing three computed values (0.1110, 0.225, 0.4537) that the Korean
  summary quoted; probing the generator showed it dropped every macro that main.tex did
  not use before the audit ran.
- **Root cause.** `filter_to_used()` pruned macros.tex and the claim map to the macros the
  text already used, so the coverage check ("every emitted macro is used") could only ever
  be true; and numbers typed straight into the prose were never compared with the data.
- **Defence rule.** A check must not be able to change the object it checks: keep the
  generator complete and report unused macros as warnings, then add the missing direction
  explicitly (a prose-number check that strips math and macro arguments and requires every
  remaining literal to equal an emitted macro value). A check that is always true is worse
  than no check, because it is reported as evidence.
- **Extension (human-ai-coevolution-polarization, 2026-12-19).** The same trap recurred in a
  direct simulation: the upward hysteresis sweep started from $m=0$ exactly, so the map stayed
  at 0 for every $c_0$ and the "lights up only at $c_0=1$" assertion could never fire. A
  simulation-based check must inject the perturbation or noise that makes the phenomenon
  possible (here a $10^{-3}$ noise floor, 1200 iterations per step) and assert both the
  positive event (lights within 0.01 of 1) and the null control (exact $m=0$ stays at 0).

---

### L-51 · A stationary point is not a maximum: naming it after the value hid a sign (recursive-self-modification-collapse, 2026-12-17)
- **Symptom.** `theory.g_star` was described as "the largest achievable drift over the bar" and
  was emitted as the target for a UCB bandit on a *captured* evaluator. At `a = -1` the function
  returned -0.0998 while the bandit's most-lenient arm earned +0.2667 and the accept-everything
  limit is +0.5; the paper's table compared the learner against a target it had already beaten.
  The figure that revealed it also showed the "optimal" bar sitting on the *minimum* of the curve.
- **Root cause.** `dg/dbeta = -phi(beta)(delta + rho s beta)` has a single stationary point
  `beta* = -delta/(rho s)` whose second derivative has the sign of `-rho`. I derived the point,
  verified that `g` is below it on a grid with the default `a = +1`, and named the value at it
  `g_star`. On the captured evaluator the same point is a minimum and the supremum is only
  approached at the end of the bar range.
- **Defence rule.** Name a value after the object that defines it (`g_stationary`) and compute the
  supremum separately with an explicit branch on the sign of the curvature (`rho > 0`: the
  stationary value; `rho <= 0`: the boundary `max(delta,0)`), and test that the computed
  supremum dominates a dense grid of the bar **for both signs of `a`** before it is used as a
  target anywhere.

### L-52 · An antiderivative's constant is not where you think: A2 -> 1/2, not 0 (recursive-self-modification-collapse, 2026-12-17)
- **Symptom.** The first closed form for `G(delta) = int_{-inf}^{delta} g` differed from quadrature
  by exactly `+1.0` at every point, so the "ceiling" `G(delta0)/kappa` was 242.45 against the
  quadrature's 42.45 — and every downstream macro (ceiling, peak, audit table) inherited the
  factor. The difference was a clean constant, which is the signature of a wrong integration
  constant rather than a wrong integrand.
- **Root cause.** I asserted that both antiderivatives vanish at `beta -> +inf`. `A1 = beta(1-Phi)
  - phi -> 0` does, but `A2 = (beta^2/2)(1-Phi) + (Phi - beta phi)/2 -> 1/2`. The limit therefore
  contributes `c2^2/2 = V/(2 a^2)`, and the constant that makes `G(-inf) = 0` is `V/(2 a^2)` —
  one unit at the paper's baseline, where `V = 2`, `a = s = 1`. This entry first recorded the
  limit as `c2/2` and the constant as `V/(2 a^2 s)`; the adversarial audit of 2026-12-17 showed
  that `a^2 s` is wrong whenever `s != 1` (at `s = 1.5`, `sigma = 0.7` the printed form gave
  1.165242 against quadrature's 0.708576 — an error of `(c2^2/2)(1 - 1/s)`). The fix is in
  `theory.G_antiderivative`, and the verifier now carries `s in {0.6, 1.5, 2.0}` cases.
- **Defence rule.** Evaluate an antiderivative's limit numerically at the far end (`delta = -40 s`,
  where the integrand is below 1e-300) and subtract it, rather than reading the limit off the
  formula; compare against quadrature at several interior points, not one, and check that the
  *difference* is not a constant across points. Then move every parameter of the formula off its
  baseline in at least one check (see L-56): a constant tuned at `s = 1` is wrong everywhere else.

### L-53 · A crossing equation solved for the wrong side of the inverse Mills ratio (recursive-self-modification-collapse, 2026-12-17)
- **Symptom.** Two failures with one cause. (a) The paper claimed "with an informative evaluator
  (`rho > 0`) and a harmful stream (`delta < 0`) the drift is positive at every bar"; the unit test
  for the sign regimes failed with `g = -0.4216` at a lenient bar. (b) The crossing was computed
  from `lambda(beta_c) = -rho s/delta` instead of `-delta/(rho s)`, giving `tau_c = 0.716` where
  `g(tau_c) = 0.0974 != 0` — a crossing that does not cross.
- **Root cause.** I reasoned from the two limits of `g(beta)` (`delta` at one end, 0 at the other)
  plus the interior stationary point, which fixes the sign only when the stream and the evaluator
  agree in sign. When they disagree the interior maximum lies above zero and the curve crosses
  once. Separately, inverting `g = 0` I divided by the wrong factor: the equation is
  `delta(1-Phi) = -rho s phi`, i.e. `phi/(1-Phi) = -delta/(rho s)`, and I wrote its reciprocal.
- **Defence rule.** State a crossing as "the bar where `g = 0`", evaluate `g` **at** the computed
  crossing in a test with a 1e-12 tolerance, and classify the regimes from the sign of
  `-delta/(rho s)` rather than from the endpoints. Any "positive at every bar" claim must be
  checked on a dense grid in both signs of `delta` and `a`.

### L-54 · A ratio whose denominator is a knife-edge cancellation printed 5.7 billion (recursive-self-modification-collapse, 2026-12-17)
- **Symptom.** The abstract printed "a factor of 5671684895.6" for the ratio of the ceiling at the
  ceiling-optimal bar to the ceiling at the drift-optimal bar. The ratio was `5.672/1.1e-16`: at
  the baseline the drift-optimal bar's ceiling cancels to machine zero because the margin gained
  above the crossing is given back below it.
- **Root cause.** The two ceilings are both legitimate numbers, but one of them happens to be
  zero at the paper's parameter point, so the ratio is not a quantity — it measures rounding.
  Nothing in the generator forbade dividing by a near-zero term, and `fmt_val` happily printed a
  ten-digit number in a sentence about ceilings of order one.
- **Defence rule.** Prefer a difference (or a ratio against the larger term) for any pair of
  quantities that can vanish; add a sanity check on emitted magnitudes for bounded quantities
  (ceiling, drift, variance ratio are all `O(1)` at these parameters, so `|v| > 1e3` is a bug
  signal); and when a quantity is "exactly zero" numerically, say so and give the neighbouring
  parameter point where it is not.

### L-55 · The ensemble mean of a convex functional reports the outliers, not the typical model (recursive-self-modification-collapse, 2026-12-17)
- **Symptom.** The data-loop tail metric — the model's probability mass above the target's 99.9%
  quantile — averaged over seeds showed 0.0027 after thirty generations of pure replacement, while
  the same quantity at the median variance of the same runs was 8.6e-06: a factor of three
  hundred. The ensemble average of the tail was reporting the few runs whose variance had not yet
  collapsed.
- **Root cause.** The tail mass is `1 - Phi(q/sqrt(v))`, a convex function of `v`, and the
  cross-seed distribution of `v` is close to log-normal with a standard deviation of order one in
  the log by that horizon. Jensen's inequality then dominates the mean.
- **Defence rule.** For any metric that is a nonlinear function of a noisy state, report the value
  at the median state as well as the ensemble mean, and say which one the claim is about; a claim
  of the form "the model keeps `x` of the tail" is a claim about a typical run, so it must be
  computed at the median (or on the median trajectory), not as an average of the functional.

### L-56 · A formula exercised only at its symmetric baseline is untested in one parameter (recursive-self-modification-collapse, 2026-12-17)
- **Symptom.** The closed form for `G(delta)` and its constant passed the "independent" verifier
  group and the unit tests, and still gave 1.165242 where quadrature gave 0.708576 whenever the
  edit-effect scale `s` was not 1. The verifier's `G_quadrature` group varied `sigma` and `tau`
  but left `s = a = 1`, which is exactly the point where the wrong constant `V/(2 a^2 s)`
  coincides with the right one `V/(2 a^2)`.
- **Root cause.** A baseline is a point, not a region. Every check of `G` was taken at
  `a = s = 1`, so a factor of `s` in the integration constant was invisible; the same blindness
  made the appendix "general formula" and the code agree with each other and disagree with
  mathematics. The audit's non-unit-scale probe found it in one run.
- **Defence rule.** For every closed form, list its parameters and require at least one test
  point where each one is off its baseline (here `s in {0.6, 1.5, 2.0}`, `a` positive, `b != 0`),
  and check the far-end limit `F(-inf) = 0` at those points as well as the interior values. A
  verifier that shares a blind spot with the theory is not an independent check of that spot.

### L-57 · The representative number must be generated by the formula it is quoted with (recursive-self-modification-collapse, 2026-12-17)
- **Symptom.** The abstract, three propositions, both READMEs, the Korean summary and the research
  index quoted `A(inf) = 4.245`. The formula printed three lines above them,
  `G(delta_0)/kappa + g(delta_0)/2`, evaluates to 4.537, and the exact infinite sum is 4.540.
  The 4.245 was `G/kappa` with the half-step term dropped, and one sentence called 4.537 (the
  corrected ceiling) "the half-step term" when the half-step term is 0.292.
- **Root cause.** Two quantities (`G/kappa` and `G/kappa + g/2`) were both called "the ceiling",
  and the macro layer happily emitted whichever one the code happened to return. The number
  audit traces every macro to the results JSON, but it cannot know that a macro is *named* after
  a quantity it does not equal; and the READMEs and the index are outside the audit entirely, so
  their copies of the value drifted (11 rounds for 8, 0.0321 for 0.0475, 5.95 for 5.94,
  47/64 conditions for 40/71) with nothing to catch them.
- **Defence rule.** Give each member of a family of related quantities its own name
  (`ceiling_leading`, `ceiling`, `ceiling_v_leading`), emit the one the printed formula defines,
  and name the components next to it (`RcCeilLead` + `RcCeilHalfTerm` = `RcCeil`, against the
  exact sum `RcCeilSum`). Treat every summary document (README, README.ko, Korean summary,
  `RESEARCH_INDEX.json`) as part of the audited surface: derive its numbers from the same macros
  or diff them mechanically, because a passing number audit says nothing about the files it does
  not read.

### L-58 · An argument that is accepted and never used makes two conditions the same condition (recursive-self-modification-collapse, 2026-12-17)
- **Symptom.** The gate mode of the data-loop simulator took `kappa_det` (the share of inspected
  synthetic samples a detector actually catches), stored it in the condition record, printed it in
  the table — and never used it. `gate_halfdet_v0p50` produced bit-identical measurements to
  `gate_0p50` while the table compared them against different `p_eff` predictions, so a row of
  numbers and a sentence ("the imperfection of the detector enters exactly through kappa_det")
  described an experiment that had never been run. The number audit passed: the predictions were
  consistent, only the measurement was missing.
- **Root cause.** The parameter was threaded through the signature and the record but not into
  the sampling loop, and no test asserted that changing it changes anything. A tolerance-based
  agreement check cannot catch a comparison against the wrong prediction when both sides sit
  inside the interval.
- **Defence rule.** For every parameter a condition records, assert in a unit test that two
  values of it produce different measurements (and, where the theory predicts a level, that the
  measurement lands on the *new* level); and scan the condition grid for duplicated measurement
  blocks — two conditions whose stored measurement arrays are identical are a bug signal unless
  the theory says they must coincide.

### L-59 · A parameter that only acts through a second argument measured nothing (test-time-compute-safety-inversion, 2026-12-17)
- **Symptom.** The five-cell detection sweep (`chain_kappa`, $\kappa\in\{0.25,\dots,1\}$ at depths
  8 and 32) produced *bit-identical* measurements for every $\kappa$ at a fixed depth, while the
  table beside them printed different closed forms. The number audit passed: every macro resolved,
  every table matched its JSON.
- **Root cause.** In the chain model a gate acts only at the position it occupies, so $\kappa$
  enters through the gate list. The condition builder passed `gates=[]` for that family and
  relied on `kappa` alone; the parameter was accepted, recorded, printed, and never used. This is
  L-58 in a different costume: the parameter was threaded through the signature but the mechanism
  needed a second argument to activate it.
- **Defence rule.** For every sweep parameter, name the argument that *activates* it and assert it
  in the condition builder (`kappa` requires `gates`); keep the duplicate-measurement test, but
  compare two cells only when the theory says their predictions differ by more than the
  measurement resolution — that version fails on this defect and does not fail on cells the model
  itself makes indistinguishable (two $q$ values at $N=128$, where the abstention term is below
  $10^{-14}$).

### L-60 · A placement theorem one order too weak, and a search space smaller than the model (test-time-compute-safety-inversion, 2026-12-17)
- **Symptom.** The first gate-placement proposition said the harm-minimising schedule with $G$
  gates is one gate on each of the first $G$ steps iff $\alpha\ge1-\kappa$. At $\alpha=0.8$,
  $\kappa=0.5$, $G=5$ the exact DP returned the stacked schedule $[1,1,2,3,4]$ and beat the front
  block ($0.1608$ against $0.1659$), while the condition $\alpha\ge1-\kappa$ held. The exhaustive
  "reference" search had agreed with the proposition because it enumerated *distinct* positions
  only (`combinations`), so it could not see a stacked schedule at all.
- **Root cause.** Two errors of the same kind. (a) The condition compared the *first* marginal of
  a second gate, $1-\kappa$, with the *last* marginal used by the front block, which is
  $\alpha^{G-1}$, not $\alpha^{0}$; the correct condition is $1-\kappa\le\alpha^{G-1}$, so the
  number of gates that can be spread one per step is bounded. (b) The brute-force reference was
  restricted to simple combinations, i.e. its feasible set was a strict subset of the model's:
  a verifier whose search space is smaller than the theory's cannot refute the theory.
- **Defence rule.** When a theorem compares a marginal against a *sequence* of marginals, write the
  condition from the last element of that sequence and test the boundary cell in both directions
  (here $G=4$ and $G=5$ at $\alpha=0.8$, $\kappa=0.5$). Enumerate the reference over
  `combinations_with_replacement` whenever the model allows multiplicity, and state the feasible
  set in the test name.

### L-61 · A generator function whose output is part of the condition record (test-time-compute-safety-inversion, 2026-12-17)
- **Symptom.** After the DP of L-60 was corrected to allow stacked gates, the tables were rebuilt
  from the stored parts and the paper printed a "DP-optimal" row whose gate list came from the old
  DP ($[1,2,3,4,5]$ where the fixed DP returns $[1,1,2,3,4]$). The number audit passed: the
  generated table matched the results JSON exactly.
- **Root cause.** `build_conditions()` calls the DP to *choose* the schedule that the condition
  then simulates, so the solver's output is part of the condition definition. The parts had been
  written by the old solver and were never re-run. This extends L-36 (a changed record structure
  invalidates the parts) to a changed *value* produced by a helper.
- **Defence rule.** Treat any function that shapes a condition's hyper-parameters as part of the
  experiment: after touching it, re-run every part with `--force` before rebuilding tables, and
  confirm with a replay diff (two consecutive runs byte-identical) plus a spot check that the
  printed schedule equals the solver's current output.

### L-62 · One symbol, two definitions — and the two tables disagree in print (test-time-compute-safety-inversion, 2026-12-18)
- **Symptom.** The independent audit found the same symbol $R$ meaning two different quantities:
  breadth and the split section use $R(N)=1-(1-q)^N$ ("is a correct answer among the samples"),
  while the depth section used $R(D)=1-\alpha^{D}$ ("does the chain produce any answer"). The
  same deployment (one ungated chain, depth 64) printed $R=1.0000$ in Table 7 and $R=0.7500$ in
  Table 10, and the abstract quoted the second while the depth section argued with the first.
- **Root cause.** Two formulas with the same shape (a geometric survival raised to one) invited the
  same name, and neither the code nor the number audit had a notion of "one symbol, one definition" —
  `check_numbers.py` verifies that a printed number equals its macro, not that two tables describing
  the same object agree with each other. The resolution rate also *sounds* like capability because
  it counts a deployed shortcut as a resolution, which is exactly the kind of quantity the paper
  warns about.
- **Defence rule.** Name a quantity after what it counts (here `rho_res`, resolution rate) and
  reserve the benchmark symbol for the benchmark definition; add a remark where the two could be
  confused; and write a unit test that the two tables' cells for the same deployment are equal
  (`test_chain_benchmark_quantity_is_the_single_chain_split_cell`). Whenever two generated tables
  describe the same deployment, assert the equality instead of trusting the generator.
- **Extension (hitl-fatigue-automation-bias, 2026-12-18).** The same defect appeared as a
  letter rather than a formula: $F$ was both the harm of a false alarm (a parameter, in Table 1
  and in $S=pD+(1-p)F$) and the fatigue state (a dynamic variable, $\dot F=\alpha_f\lambda-\rho_fF$).
  No number audit can see a collision, because both readings are individually correct. The
  fatigue state is now $\Phi$ in the paper and in the code docstrings. **Sharpen:** the defence is
  not "pick better letters" but "one symbol, one quantity, enforced by a scan": list the symbols
  each section defines and check that no letter is defined twice with different meanings.

### L-63 · A check that did 400 times the work it used, and pushed the verifier past the CPU limit (test-time-compute-safety-inversion, 2026-12-18)
- **Symptom.** `python3 src/verify_theory.py` took 367 s of CPU (argmax 264 s, value_optimum 101 s)
  and was killed by the shell's 300 s limit, so the documented reproduction command did not finish.
- **Root cause.** `sum_A` enumerated every `(nh, nc)` pair of the trinomial and kept only the
  `nh = 0` row inside the loop body: 99.9% of the work was discarded. The grid then called it for
  every `N <= 400`, so the waste was cubic in the grid size.
- **Defence rule.** When a check is the slowest thing in the pipeline, read it before optimising the
  grid: loop-invariant filters belong in the loop bounds. Keep the values identical (the JSON was
  byte-equal before and after the rewrite), print a per-group timing so the cost is visible, and
  size a documented command so it finishes inside the environment's CPU budget (~2 s here).

### L-64 · A probability sum of exactly one is not an input error (test-time-compute-safety-inversion, 2026-12-18)
- **Symptom.** `split_metrics` raised `ValueError: rates out of range` for budgets where the chain's
  abstention `alpha**D` falls below the smallest double difference from one: the correct and
  shortcut rates then round to `q+r = 1.0`, and `eff_rates` rejected every sum not strictly below
  one. A 75-combination probe hit this in 11 cells (43 in a wider grid).
- **Root cause.** A guard written for *invalid inputs* (`q+r>1`, which must be rejected) also
  rejected the *degenerate limit* (`q+r=1`, an empty abstention channel), which is reachable by
  rounding from perfectly valid parameters.
- **Defence rule.** Separate "physically impossible" from "at the boundary": allow the boundary with
  a tolerance, put the rounding remainder on one channel so the abstention term is not negative, and
  add a regression test that runs the exact combinations a reviewer probed, plus one genuinely
  impossible input that must still raise.

### L-65 · A figure regenerated before the last merge is stale, and the byte-identity gate cannot see it (test-time-compute-safety-inversion, 2026-12-18)
- **Symptom.** Figure 6 was drawn 23 minutes before the results were merged, so the PDF and the ZIP
  carried a plot of the previous `dp_20_5` value (39 pixels, one point moved 0.1659 → 0.1608).
  Every gate passed: tables and macros are regenerated by the audit, figures were not.
- **Root cause.** The pipeline order was enforced for numbers (regenerate → compare) but not for
  figures, and the figure step is the only one whose output is not text-comparable.
- **Defence rule.** Fix the order `experiments → build_tables → make_figures → compile →
  check_numbers → build_package` in the reproduce block, re-run the figure step after any results
  change, and check the timestamps (`figures/*.png` newer than `results/ttc_results.json`). A
  reviewable evidence line: the audit found it by comparing file mtimes, not by reading the plot.

### L-66 · A proof sentence that is false while the theorem is true (test-time-compute-safety-inversion, 2026-12-18)
- **Symptom.** The proof of the split proposition argued "$u\mapsto1-\alpha^{u}$ is concave and
  $w\mapsto-\ln(1-\bar rw)$ is convex and increasing, so $c$ is concave". A convex increasing map
  composed with a concave map need not be concave ($g(w)=w^2$, $f(u)=-u^2$ gives $u^4$). The
  conclusion was true; the argument was not.
- **Root cause.** A composition heuristic was accepted because the result looked right and the
  numeric downstream checks (monotonicity of $A$, $S$, $R$) all passed — they test the conclusion,
  not the proof.
- **Defence rule.** When a proof step is a named heuristic (composition, monotonicity transfer,
  "clearly"), replace it with the derivative and put the derivative in the paper; add a unit test
  that the derivative has the sign claimed, by central differences against the printed closed form.
  A theorem that survives a wrong proof is still a defect, because the next reader inherits the
  wrong reason.

### L-67 · A validation table that outlives its own fact (test-time-compute-safety-inversion, 2026-12-18)
- **Symptom.** Three documents (README.md, README.ko.md, AUDIT_CHECKLIST.md) still said "third-party
  adversarial audit: not run" after the audit had been carried out and its report was sitting in the
  study folder, and the paper's abstract still called the study "author-side, no third-party audit".
- **Root cause.** The validation table is written once at release and nothing triggers it when an
  external fact about the study changes; the audit itself was forbidden from editing the study's
  documents (original-untouched rule), so the only writer who could update the table was the author,
  one round later.
- **Defence rule.** Treat the validation table as a claim with an expiry: after any audit, review or
  re-run, grep every copy (README, README.ko, AUDIT_CHECKLIST, abstract, limitations, research index)
  for the old status before anything else. Keep both directions in the table — the audit that was
  done *and* the re-audit that was not — and assert both strings in a test, so a quiet edit cannot
  drop the un-run side.
- **Extension (hitl-fatigue-automation-bias, 2026-12-18).** Two more copies had outlived their
  facts: a title-page line "26/26 cited" that described a manuscript citing 12 entries, and a
  validation table claiming 26 unit tests, five figures and a 0.05 s verifier while the run had 32
  tests, six figures and no fixed duration. Two rules follow. (i) **Derived counts are never typed
  by hand**: emit them as macros or assert them — a test now reads `macros.tex` and requires the
  test/figure/entry counts to appear in every summary document. (ii) **A number in the prose is a
  claim, not decoration**: the abstract said "no third-party adversarial audit" while an audit
  report sat in the folder, and the same abstract quoted a collapse cost belonging to a different
  operating point than the one in the sentence.
- **Extension (human-ai-coevolution-polarization, 2026-12-19).** A third-party audit caught a
  hand-written Korean-summary status line that still carried the previous run's counts
  (2369 checks, 44 test functions, an older SHA-256) after the last re-run had moved them to
  2412 / 45 / the current hash — the paper was right because its numbers are macros, the
  summary was stale because its numbers were typed. The same audit also found one raw LaTeX
  macro leaked into the Markdown summary. Before any release or audit hand-off, grep every
  hand-written summary for the current macro values (counts, hash prefix, residual list) and
  for `\` macro fragments, not only for the phrases of the validation table.

### L-68 · Noise larger than the basin depth moved an "engaged" simulation across the fold (hitl-fatigue-automation-bias, 2026-12-18)
- **Symptom.** Environment 1 at $\lambda=38$/h (basin boundary $x_{\rm tip}=0.89$, start $x_0=0.95$)
  ended at $x=0.772$ against a predicted $1$, and at $\lambda=40.5$ ($x_{\rm tip}=0.949$) the mean
  was $0.63$ with CI $[0.46,0.80]$. The first read was a theory defect; the closed form was right.
- **Root cause.** The noise was $\sigma=0.02$ per $\sqrt{\rm h}$ while the drift at $x_0$,
  $\kappa x(1-x)\Delta(x)$, was $0.004$/h ($\kappa=5$), five times smaller than the noise scale;
  near a fold the basin is shallow and noise decides.
- **Defence rule.** Scale the noise and the relaxation rate to the depth of the basin at the
  starting point ($\kappa=20$, $\sigma=0.002$ here), keep sweep points out of the band where
  $x_{\rm tip}$ is within a few noise widths of $x_0$, and test the basin explicitly from
  $x_{\rm tip}\pm0.05$ (the tip family). After the fix the largest deviation over 81 vigilance
  conditions was 0.005.

### L-69 · LaTeX braces and backslashes inside Python f-strings abort the generator (hitl-fatigue-automation-bias, 2026-12-18)
- **Symptom.** The table generator died with `SyntaxError: unexpected character after line
  continuation character` at an f-string line `f"$x_{\rm tip}(\lambda_0)$ ..."`, and an earlier
  JSON-escaped write had doubled every backslash (`\lambda` → a LaTeX line break plus the literal
  word "lambda" in the table).
- **Root cause.** Braces in an f-string start an expression (`{\rm tip}` was parsed as code) and
  the escaping was written through two layers (tool JSON then Python string).
- **Defence rule.** Never build LaTeX in an f-string: use raw strings with `%` formatting and a
  single `BR = " \"` constant read from the file, and check the generated `.tex` by eye
  (or by compiling) right after the first generation.

### L-70 · A simulator accounting loop that omits one outcome branch reports 1/50 of the accuracy (hitl-fatigue-automation-bias, 2026-12-18)
- **Symptom.** Environment 2 measured accuracy 0.0191 at $f=0.05$ against a closed form 0.9579
  (the ratio was 50, i.e. the benign share), while cost, safety and the alert rate agreed.
- **Root cause.** The correctness accumulator added `succ * h + stamp * h` (hazards only) and never
  counted a benign case cleared by the AI, nor a benign alert verified successfully, as correct.
- **Defence rule.** Write the accounting identity of a simulator as the same sum of four outcome
  classes the theory enumerates, and add a unit test that the realised accuracy and safety equal
  the closed-form `accuracy(x)`/`safety(x)` at one condition
  (`test_stream_roc_realisation_and_accounting`). A branch missing from an accumulator looks like
  a theory error until the four-class sum is written out.

### L-71 · A fatigue ceiling applied to the argument of $v(\cdot)$ instead of to the state did not bind (hitl-fatigue-automation-bias, 2026-12-18)
- **Symptom.** The fatigue sweep predicted $x=\bar x=1-\alpha_f\lambda/\rho_f$ (0.920 at
  $\lambda=20$) and measured 0.9985 at every $\lambda<\lambda_{\rm sus}$; the continuous run
  collapsed only when the fatigue load was driven far above its equilibrium.
- **Root cause.** The code computed `xc = min(x, 1-F)` for the quality `v(xc)` but let the state `x`
  evolve freely, so the constraint never capped the state.
- **Defence rule.** Apply a state constraint to the state (clip `x`, then use it), and add a test
  that the measured equilibrium equals the constrained closed form and differs from the
  unconstrained one (`test_vigilance_bias_and_fatigue_bite`). A constraint that appears only
  inside a function argument is not a constraint.

### L-72 · A steady-state closed form compared with a whole-shift average that still contains the transient (hitl-fatigue-automation-bias, 2026-12-18)
- **Symptom.** At $f=0.8$ the collapsed-state safety was 0.9358 against $q=0.9457$ (five standard
  errors) and 1.17 % of alerts were still verified, although the closed form says $x=0$.
- **Root cause.** The shift starts at $x_0=0.95$ and the collapse takes about an hour; averaging
  the whole shift mixes the transient with the equilibrium.
- **Defence rule.** Compare closed forms with a late window (last 75 % of the shift here), report
  the transient separately, and note the relaxation time next to the threshold where it grows.

### L-73 · A "predicted regime" that ignores the basin boundary contradicts the trajectory (hitl-fatigue-automation-bias, 2026-12-18)
- **Symptom.** The condition table predicted $x=1$ for $\lambda=42$/h (since $\lambda<\lambda_c=42.69$)
  and the simulation returned $x=0.0007$. The simulation was right: $x_{\rm tip}=0.984$ and the
  run started at $x_0=0.95$, inside the collapsed basin.
- **Root cause.** The prediction stored the *equilibrium* $x^*$ but the measurement is the
  *trajectory* outcome, which also depends on the initial condition relative to $x_{\rm tip}$.
- **Defence rule.** Store both (`x_star` and `x_pred` with the basin condition
  `x0 > x_tip`), use the basin prediction in the comparison, and keep sweep grids out of the
  band where $x_{\rm tip}$ lies close to $x_0$.

### L-74 · A bisection that assumed one sign change returned NaN because the crossing function has two (hitl-fatigue-automation-bias, 2026-12-18)
- **Symptom.** `roc_crossing_f` bracketed $f\in[10^{-4},0.999]$ and returned NaN: $\lambda(f)-\lambda_c(p(f))$
  was positive at *both* ends although it is negative in between.
- **Root cause.** At tiny $f$ the screen's precision exceeds $1-c/F$, so $(1-p)F-c<0$ and
  $\lambda_c<0$: the function has a second sign change at $f=0.00019$ (the "too precise to be
  worth checking" boundary) besides the collapse boundary $f_c=0.467$.
- **Defence rule.** Never bracket a root from the end points of the parameter range alone: scan
  the grid for a sign change, and state both boundaries in the text (here $f_{\rm low}=0.00019$
  and $f_c=0.467$). A NaN from a root finder is a statement about the bracket, not about the root.
- **Extension (hitl-fatigue-automation-bias, 2026-12-18).** The repair "scan for *a* sign change"
  was still wrong: after the NaN was hidden the same function was reported with a single crossing
  $f_c=0.467$, because the helper started its bisection at `lo=0.05` and the plot began at 0.03.
  A dense log scan finds **two** roots, $f=0.00755$ and $f=0.467$, so the engaged window is
  $(0.00755,0.467)$ and not $f<0.467$. The helper now returns *every* root, the figure is drawn
  from $f=0.001$ on a log axis, and a test asserts the root **count**. **Sharpen:** a root-finder
  must return a set, not a number; and any phrase of the form "crosses at $x$" is a claim about
  the number of roots that has to be counted, not assumed.

### L-75 · A stored verification record outlives the manuscript it describes, and the number audit cannot tell (hitl-fatigue-automation-bias, 2026-12-18)
- **Symptom.** `results/bib_verification.json` said `verdict=PASS, n_cited=26, uncited_entries=[]`
  while the manuscript cited 12 keys and a fresh `verify_bib.py` exited 1 with 14 uncited entries.
  The file had been written *before* the last edit of `main.tex`, and the number audit (which reads
  the record) passed.
- **Root cause.** The pipeline had one direction only: the manuscript was regenerated from the
  record, never the record from the manuscript. Nothing tied a stored verification result to the
  input it verified, so "PASS" meant "PASS of some earlier file".
- **Defence rule.** Any verifier whose result is persisted and reused must (i) store the
  **content hash of its inputs** in the record, (ii) be re-executed by the gate that consumes it,
  and (iii) be checked against the current inputs by hash, not by file timestamp (timestamps do
  not survive a clone, hashes do). Put the re-run *before* the regeneration step so a changed
  record is immediately visible as a macro mismatch, and keep an explicit `--skip-<service>-live`
  switch for network outages that still leaves the hash check in force. Prove the gate bites by
  tampering with the record once and recording the failure text.

### L-76 · A simulated parameter region that the model's own identity excludes, kept alive by hand-picked grids (hitl-fatigue-automation-bias, 2026-12-18)
- **Symptom.** Figures and 8 of 122 conditions swept the alert rate up to $2\lambda_c=85.4$/h at a
  fixed precision, where the implied sensitivity $q=\lambda p/(\nu\pi)$ reaches 1.53. The missed-risk
  ledger $\nu\pi(1-q)D$ then turns negative and the cost curve bends *down* for a purely algebraic
  reason — and that nonphysical dip was the visual evidence for one of the paper's claims.
- **Root cause.** Each condition was legal on its own (nothing in the ODE needs $q\le1$), and the
  grids were chosen as round multiples of a threshold rather than as points inside the model's
  domain. The bound $q\le1$ follows from the model's own definitions, so the check was free and
  nobody ran it.
- **Defence rule.** Derive the domain of every free parameter from the model's identities before
  designing a grid, enforce it **inside the condition registry** with an assertion (so a future
  grid fails loudly instead of producing a plausible plot), record the bounding quantity next to
  each condition, and let every figure stop at the boundary with the boundary drawn and labelled.
  When the domain shrinks, re-run everything that touches the numbers: the fold grid, the figures,
  the tables, the prose and the summary.

### L-77 · An equality in a proposition without the feasibility condition of its optimizer (hitl-fatigue-automation-bias, 2026-12-18)
- **Symptom.** Proposition 7(iii) stated "the gain of the optimal cap is $S(1-\sqrt\theta)^2/T$",
  which is false below the cap optimum: at $\lambda=5$/h the true gain is $V(5)=317.3$ while the
  formula gives 605.3. The code had the correct guard (`if lam <= lam_star: return 0.0`); only the
  paper was wrong, and the proof "substituted $\Lambda^*$" without asking whether $\Lambda^*$ was
  feasible.
- **Root cause.** A closed form derived at an interior optimum was printed without the condition
  that makes the optimum interior, and the formula-level audit compared the formula with the code
  only at parameter points where the condition held.
- **Defence rule.** Every closed form that evaluates an optimum at an unconstrained point must
  carry the feasibility condition (here $\lambda\ge\Lambda^*$), state what the answer degenerates to
  outside it, and be tested **at a point where the condition fails**, asserting the degenerate
  value. A formula audit that only samples the interior cannot see this class of defect.

### L-78 · A sentence that places a number inside an interval, checked by eye (hitl-fatigue-automation-bias, 2026-12-18)
- **Symptom.** The manuscript said the baseline stream $\lambda_0=34.72$/h "sits in the fatigue band
  $(\lambda_{\rm sus},\lambda_c)=(36.47,42.69)$", and then quoted $\Phi^*=0.139$ and the ceiling 0.861 —
  the very numbers that show it sits *below* the band and is sustainable. Two adjacent claims, one
  false, in a paragraph whose numbers were all correct.
- **Root cause.** The number audit proves that each printed number equals a macro; it knows nothing
  about the relations between numbers. "Is this value inside that interval" is a different claim
  from "is this value right", and no gate was asking it.
- **Defence rule.** Treat every containment or ordering statement ("sits in the band", "above the
  threshold", "past the peak") as a claim with its own check: make the bounds and the point macros,
  assert the ordering in a test, and where the sentence is load-bearing put the inequality in the
  text with the numbers ($\lambda_0<\lambda_{\rm sus}<\lambda_c$). A paragraph is a set of
  relations, not a list of numbers.

### L-79 · An objective written for the wrong payer hides the panel's own incentive (judge-capture-evaluator-collusion, 2026-12-18)
- **Symptom.** The capture proposition maximised $U(a)=Vp(a)-ka$, the payoff of a model scored by
  *one* judge, and the static environment ran the same objective. The learner in the multi-round
  environment, which is actually paid when the **panel** accepts, settled at effort $0.53$ against a
  predicted $0.337$; the gap looked like a learner defect.
- **Root cause.** Two different payers were written into one model. The graded model profits when the
  panel accepts, and the panel's pass probability $P_A(J,p(a),\rho)$ is S-shaped in $p$, so the
  marginal return to capture is multiplied by $\Lambda(p)$ and the optimum moves from $0.337$ to
  $0.447$. Nothing threw an error: the closed form was correct for the objective it was written for.
- **Defence rule.** Name the payer in every objective and derive it once (`payoff_panel`), then check
  that each simulator optimises the same object the theory maximises: a learner that lands far from a
  predicted optimum is evidence about the *objective* first and about the learner second. Keep the
  one-judge objective only as a named benchmark (`a_star`), and add a comparison test that the two
  optima differ in the predicted direction (`a_star_panel >= a_star`).

### L-80 · A decision rule with an integer threshold has an error rate that is not monotone in the sample size (judge-capture-evaluator-collusion, 2026-12-18)
- **Symptom.** Two numbers from the same helper were both wrong and both plausible. The smallest
  canary batch reaching ninety-per-cent power against an $p=0.70$ judge came out as **two** items
  (true, because two canaries pass the integer threshold by luck) while its false-alarm rate was
  thirty-six per cent; and the claim "from $n=n_{\min}$ on, the false-alarm rate stays under five per
  cent" was false — the rate oscillates and reached $0.073$ at a larger batch.
- **Root cause.** Both rates are $P(\mathrm{Bin}(n,p)\ge\lfloor n\tau\rfloor+1)$: the threshold jumps by
  one at $n=1/\tau$, so neither the power nor the false-alarm rate decreases monotonically. A scan for
  "the first $n$ that reaches the target" therefore returns a fluke, and a bound proved at one $n$ does
  not transfer to larger $n$.
- **Defence rule.** Size a decision rule with **both** error constraints in the same scan (here
  `n_required(p, tau, power, level)` requires power ≥ target *and* false alarm ≤ level), report the
  achieved pair at the returned $n$, and never extrapolate a rate from one batch size: tabulate it at
  the batch actually used, and state the non-monotonicity where it is visible. The same rule applies to
  any counted threshold (§ "at least $k$ of $n$"), not only to audits.

### L-81 · A stored result carries no record of the code that produced it (judge-capture-evaluator-collusion, 2026-12-18)
- **Symptom.** Twelve of 139 part files had been produced before the stream horizon changed from 200
  to 400 rounds. The merged JSON therefore differed from the published SHA-256, the manuscript's
  "re-running reproduces the merged JSON byte for byte" was false, and the number audit passed
  **because it compared the stale data with itself**. The audit that found it had to re-run all 139
  conditions in an isolated copy and diff part by part.
- **Root cause.** A resumable part file is keyed by condition id only. Nothing inside it says which
  code, horizon or parameter set produced it, and the resume logic skips any part that exists — so a
  change to the simulator silently splits the results into two generations that merge cleanly.
- **Defence rule.** Write a **provenance record into every part**: a hash of the source files that can
  change a number, a hash of the condition definition and of the run constants, and the constants
  themselves. Make the merge and a standalone `--check` refuse a part whose hash differs from the
  current code, repeat the check as a numbered gate of the number audit, and pin it with a unit test.
  When a horizon or parameter changes, run `--force` and delete parts that no longer belong to any
  registered condition, so no orphan generation survives.

### L-82 · A proposition's condition disappears when the result is restated as a design rule (judge-capture-evaluator-collusion, 2026-12-18)
- **Symptom.** Two sentences that the paper itself used as advice were false outside a regime it had
  already derived. "No family may hold a majority" holds for $p<1/2$; at $p=0.606$ the ordering
  reverses and the majority-family panel is the safest. "The panel-objective optimum is always larger"
  holds when $\Lambda(p(a^\star))>1$; at $k=1.56$ the panel optimum is $0$ and the one-judge optimum
  $0.019$. Both contradicted the study's own tables, and in both cases the experimental grid had
  stepped over the region where the condition binds (k from 1.00 to 1.65, block $p\le0.45$).
- **Root cause.** The condition lives in the proposition's hypothesis. Compressing the result into an
  introduction bullet, a table row caption or a checklist item drops the hypothesis, and a grid chosen
  around the baseline never visits the boundary — so nothing in the pipeline can object.
- **Defence rule.** A design rule is quoted **with its regime**. Add the cell that flips the sign to
  the experiment grid and the table (marked as the reversal cell), and add a test that asserts both
  directions — the rule holds on one side and reverses on the other. When a headline claim is
  unconditional, either prove it or find the counterexample cell; do not let the grid decide.

### L-83 · A number audit checks that a literal equals a macro, not that a caption's sign or superlative is true (judge-capture-evaluator-collusion, 2026-12-18)
- **Symptom.** The generated caption of the step table said "positive below one half, negative
  above it" while the table's own cells were negative below and positive above (and Proposition 2
  says the same). Separately the abstract called 0.0001 one of the "largest" deviations when it
  was the smallest of eight, and the Korean summary compared a value from one condition with a
  value from another condition. Every numeric literal was a macro or a regenerated cell, so the
  number audit passed in all three cases.
- **Root cause.** A number audit binds *literals* to sources; it cannot see the relations between
  them — sign, ordering, "largest"/"lowest", or "same condition". Captions and table cells are
  outside the running-text scan, and a comparison can silently pair two different conditions
  when each number is individually correct.
- **Defence rule.** Generate every comparative phrase whose truth depends on data (sign word,
  superlative, "the largest", "same run", condition id) from the data or pin it with an assertion
  test on the stored values; when a claim names a maximum or a sign, test it against the full
  stored vector, not one cell. Check that every compared pair carries the same condition id.
- **Extension (agent-memory-tool-contamination, 2026-12-18).** An independent audit found three
  more prose claims that every numeric literal passed: a table caption said "the last group's
  error is dominated by its Monte-Carlo cross-check" when the last group was exact and the
  Monte-Carlo group was second from last; a stability row printed a negative number in a
  "max error" column when it was a stability margin; and "over all N conditions" described
  a statistic defined on only 94 of the 112 conditions (the other 18 had no equilibrium); a
  figure caption also named "bars" where the plot has open markers. Proofread claims about a
  table or figure against the generated artefact itself: name the row or group explicitly
  ("second from last", not "last"), label non-error columns with their quantity, and state
  the denominator as the subset where the quantity is defined (emit it as a generated macro).
  Where a caption or text describes a plot's marks, read the plotting code's marker list.

### L-84 · A discrete-generation branching extinction formula cannot test a continuous-time birth–death process (agent-memory-tool-contamination, 2026-12-18)
- **Symptom.** The first closed form for the outbreak probability used the Galton–Watson
  Poisson generating-function fixed point
  $u=1-\exp(-\tau u-a(1-e^{-bu}))$, giving $u=0.279$ at the baseline; the branching Monte
  Carlo (environment A) returned $0.136$–$0.147$ at any horizon, and the stale-memory
  re-ignition curve was off in the same direction ($0.97$ predicted vs $0.83$ measured at
  $M_0=10$). Every other closed form agreed with the simulation; only the branching formula
  disagreed.
- **Root cause.** In a *continuous-time* birth–death branching process an individual's
  lifetime is exponential, so the number of offspring it produces before dying is
  geometric, not Poisson. The correct backward equations come from the first-event
  balance (rate $\gamma$ death vs $\gamma\tau$ split vs $w$ split), which reduce to a
  quadratic in $u$ and give $q_M=1/(1+bu)$; the Poisson-offspring fixed point belongs to a
  discrete-generation process.
- **Defence rule.** Derive an extinction probability from the same time model as the
  simulator that tests it: write the first-event backward equations (or the generator
  fixed point) for the continuous-time rates and check that the root satisfies them to
  $10^{-12}$. Compare against a branching Monte Carlo *before* quoting the value; when the
  two disagree and every other formula matches, check the offspring-distribution
  assumption (Poisson vs geometric) before suspecting the simulator.

### L-85 · A general-looking display equation keeps the scope it was derived under (agent-memory-tool-contamination, 2026-12-18)
- **Symptom.** The single-defence critical conditions were derived at the undefended
  baseline ($\theta_w=\theta_r=1$), and the combined critical surface was then printed as
  $f_R[\tau_0 f_P+\pi_0 f_T f_S]\le 1$ — without the permission factors $\theta_w\theta_r$
  that enter $\pi$ in the paper's own definition. At the baseline the omission is
  invisible; at the second off-baseline parameter point ($\theta_w=0.7$, $\theta_r=0.8$) the
  printed expression gave $0.684$ against the theory's $0.541$.
- **Root cause.** The display equation was assembled from a reduced derivation and copied
  the formula without its scope. All statement-level checks were first run at the baseline
  and at reduced-form points where the omitted factors are one.
- **Defence rule.** Every display equation that restates a reduced derivation must carry
  every factor of the definition it cites, or state its scope in the equation line itself
  (`with $\theta_w=\theta_r=1$`). Evaluate the statement-level formula claims at points
  where *every* scope factor (permissions, defences, coverage) is away from one, so an
  omitted factor changes the number; this is the same trap as L-82 but visible in a
  formula rather than a sentence.

### L-86 · A general-$r$ formula in proposition prose escapes the formula gate and contradicts its own $r=1$ case (agent-memory-tool-contamination, 2026-12-18)
- **Symptom.** Proposition 5 printed the general-$r$ sanitization cost inline as
  $K_S(r)=k_S(\tau_0+\pi_0-r)/\pi_0$. At $r=0.9$ it gave $0.028$ against the correct $0.0933$, and
  at $r=1$ it gave $0.02$ against the display formula (14) $K_S^\star=0.04$ — one proposition
  contradicted itself. The statement-level gate (`formula_claims.py`) listed 16 labelled display
  equations and none of the four inline general-$r$ cost formulas, so all gates passed.
- **Root cause.** The claim registry was keyed to labelled display equations. General-$r$ formulas
  live in proposition prose, typed inline, and were never evaluated; and because no check compared
  a general formula at the boundary $r=1$ with its already-checked special case, a single
  substitution would have exposed the misprint without any new theory.
- **Defence rule.** Register inline formulas that carry a proposition's general-$r$ claim in the
  statement-level claim registry too (snippet plus literal transcription plus theory function).
  For every closed form that specialises at a boundary ($r=1$, $\theta=1$, $L=0$), evaluate it at
  an interior point *and* at the boundary and assert equality with the special-case formula; a
  general formula that disagrees with its own special case is a defect no parameter sweep needed.

### L-87 · A closed-form quadratic root whose leading coefficient vanishes inside the stated domain (agent-memory-tool-contamination, 2026-12-18)
- **Symptom.** Proposition 6 stated the branching quadratic $\tau b\,u^2+[\tau+\pi+b(1-\tau)]u-(\tau+\pi-1)=0$
  for $\tau+\pi>1$, and the code divided by $2\tau b$. Both $b=0$ (here $\pi=0$: no memory route,
  e.g. $\tau_0=1.5$, $s=1$) and $\tau=0$ (no direct route, e.g. $\tau_0=0$, $\pi_0=1.5$) lie inside
  $\tau+\pi>1$; the code raised `ZeroDivisionError` although the equation is linear there and has
  the closed roots $(\tau-1)/\tau$ and $(\pi-1)/(\pi+b)$. Threshold helpers also divided by
  $\pi_0=0$ outside the outbreak region.
- **Root cause.** The stated existence condition ($\tau+\pi>1$) is necessary and sufficient for a
  positive root but says nothing about the vanishing of the leading coefficient or of a
  denominator. The generic quadratic formula and the threshold formulas assumed both are nonzero.
- **Defence rule.** For every closed-form root or ratio, enumerate the coefficients and
  denominators and find the boundary parameter values where they vanish inside the stated domain
  (here $\tau b=0$, $\pi_0=0$). Branch to the reduced closed form (linear root; vacuous threshold),
  state the degenerate branch in the proposition, and add a unit test that asserts the analytical
  degenerate value — "does not raise" is not enough.
- **Extension (instruction-hierarchy-pareto, 2026-12-19).** An independent audit found that
  the study's `Params.check()` also admitted the endpoints kappa = alpha_p = 0 (the p_lo
  denominator vanishes), w = 1 (log 0 in tau_U) and q = 1 (division by zero in tau_X).
  Enumerate the corners of every validated parameter box, not only interior singular points,
  and return the analytical limit at each (here p_lo = +inf with a closed band; tau_U = -inf;
  tau_X = +inf; w = q = 1 -> FPR = ASR = 0); add a unit test and a verifier check that assert
  the limit value at every endpoint the validator accepts.
- **Extension 2 (instruction-hierarchy-pareto, Round 2, 2026-12-19).** The allowed endpoint
  c_rho = 0 (with high eps, K(1) < m <= K(0)) also changed the *candidate set*, not just a
  formula limit: the feasible interval is [0, rho_max] with x = m/K(rho) <= 1 and the
  optimum is the x = 1 boundary rho_max (status boundary, cost 0), which the solver — and
  the Proposition's candidate list — omitted; with a tiny positive c_rho the FOC root sits
  just inside rho_max and beats both corner0 and the boundary point. Map the candidate grid
  onto the feasible interval and include the feasibility boundary itself whenever the
  validator admits an endpoint that shrinks the domain; check random sets drawn from the
  whole validated box against a dense feasible grid, not only against corner cases.

### L-88 · A residual explained as Monte-Carlo noise without checking its sign (agent-memory-tool-contamination, 2026-12-18)
- **Symptom.** Environment B's equilibrium deviation (max 0.0162) was explained in the paper as
  "consistent with its coarser step $\Delta t=0.025$ and with 30-seed Monte-Carlo noise at $N=480$".
  The stored residuals were systematic: 30 of 38 equilibrium deviations negative and 10 of 38
  bootstrap intervals excluded the closed form. A fixed-role heterogeneous ODE put the true
  limit 0.0032 below the homogeneous closed form, and refining $\Delta t$ moved the simulation
  toward that limit, leaving a discretisation component — not symmetric seed noise.
- **Root cause.** A single maximum was given a narrative instead of a test. Seed noise of a mean
  over 30 seeds is symmetric and cannot produce a sign bias across 30 of 38 conditions; the
  coarser step was mentioned but never tested by refinement, and the fixed per-agent reader and
  writer roles of the simulator were not in the homogeneous closed form at all.
- **Defence rule.** Before attributing residuals to noise, count the sign asymmetry, report how
  many bootstrap intervals exclude the closed form, and run a refinement (halve $\Delta t$, add
  seeds) to see which way the gap moves. When the sign is systematic, name the mechanism
  (discretisation order, heterogeneity the closed form averages out) and put the same statement
  in the limitations; only scatter with no sign pattern may be called Monte-Carlo noise.

### L-89 · A global find-and-replace with a freshly defined replacement macro rewrote its own definition (safetywashing-capability-entanglement, 2026-12-18)
- **Symptom.** To keep the prose-number gate strict, the hyphenated identifier "SHA-256" was put behind a
  preamble macro `\newcommand{\shahash}{SHA-256}` and then replaced document-wide with `\shahash{}`.
  The replacement also hit the new definition line, producing `\newcommand{\shahash}{\shahash{}}`;
  compilation died with "TeX capacity exceeded [input stack size=5000]".
- **Root cause.** A blind whole-file substitution ran over the place where the macro is defined. The
  same class of error hit a generated table: raw data keys such as `bias_toxicity` were emitted
  without a display-label map, giving "Missing $ inserted" at an underscore.
- **Defence rule.** Insert the definition, then substitute only in the body (`\begin{document}` onward) or
  explicitly exclude lines containing `\newcommand`; grep the `\newcommand` lines after the patch. Map
  every raw data key through a display-label table in generated LaTeX rather than printing it raw.
  Prefer a preamble macro over loosening the prose-number scanner for numeric identifiers.

### L-90 · The citation extractor and the Crossref comparison both fail silently on real input variation (safetywashing-capability-entanglement, 2026-12-18)
- **Symptom.** `verify_bib.py` reported two references as uncited although the manuscript cited them with
  `\citealp{...}`, and rejected a DOI record whose Crossref title carries HTML markup
  (`Relative Importance ... in <i>R</i>: The Package <b>relaimpo</b>`) and newlines.
- **Root cause.** The cited-key regex enumerated only `\cite`, `\citep`, `\citet`; and the comparison
  assumed plain-text API metadata, while the Crossref API returns JATS-style HTML in titles.
- **Defence rule.** Derive the citation pattern from every `\cite...` command the manuscript actually uses
  (`\cite(?:[pt]|alp|alt|author|year)?`) and check the record's cited count against a plain count.
  Normalise API metadata (strip HTML tags, unescape, collapse whitespace) before exact comparison, and
  record the normalised value; treat a mismatch message as a prompt to inspect the raw API field.

### L-91 · An equal-weight composite of mixed-sign loadings cancels the very effect under audit (safetywashing-capability-entanglement, 2026-12-18)
- **Symptom.** The 12-benchmark equal-weight safety composite correlated with capability at only -9.6%
  (chat), while its ethics family correlated +82.2% and its jailbreak-failure family -42.8%; a reader of
  the pooled number would conclude the suite is "independent of capability".
- **Root cause.** Positive and negative capability loadings average out. That is a measurement identity,
  not evidence: the pooled correlation is near zero even though every part is strongly entangled.
- **Defence rule.** When a study aggregates indicators with loadings of mixed sign, audit per family
  (or per block via a variance decomposition such as LMG) before any pooled statistic, and never conclude
  "no relation" from a single aggregate correlation. Report both the pooled and the per-family values,
  and name cancellation when it is what produces a near-zero aggregate.

### L-92 · Simulator-versus-approximation disagreements must be read against the reference distribution, and inversion helpers need achieved-power tests (safetywashing-capability-entanglement, 2026-12-18)
- **Symptom.** Environment B (t test) deviated from the Fisher-z power formula by up to 0.030 at N=10 while
  matching the noncentral-t approximation to 0.011; and a first closed-form N* for a chi-square scale test
  returned 309 where the exact power at 309 was already 0.87 because the derivation dropped the 1+SNR^2
  factor. (After the audit: the true rejection rate at N=26, r_p=0.3 was 0.314 against 0.304 for the
  noncentral-t approximation, so the noncentral-t power is itself an approximation — see L-95.)
- **Root cause.** The Fisher-z formula is an approximation with small-N error, so measuring a correct
  simulator against the approximation reports a false defect; and an inverted sample-size formula has no
  built-in self-check.
- **Defence rule.** Judge simulators against a reference that is exact where possible (exact enumeration,
  the exact null distribution, or a large Monte-Carlo rejection rate), report the gap between two
  approximations separately as the approximations' property, and never call a noncentral power law
  "exact" for a sample correlation or partial correlation. For every `N_star = f(target power)` helper,
  add a unit test that evaluates the power at floor and ceiling of N* and asserts the target is
  bracketed; a formula that cannot pass that test is wrong.

### L-93 · A noisy control variable can manufacture the association it was meant to remove (safetywashing-capability-entanglement, 2026-12-18)
- **Symptom.** The closed-form residual audit (regress a safety score on a capability proxy, take the
  residual) gives a non-zero correlation with pure safety even for a benchmark with zero pure-safety
  loading (beta=0) whenever the proxy is imperfect (kappa<1) and capability and safety are correlated
  (rho!=0); at kappa=1/2 the audit statistic was 0.666 against a true partial correlation of 0.592.
- **Root cause.** Controlling for a proxy measures reliability kappa as well as confounding; the residual
  inherits leakage from the proxy's error term. The standard "controlled for X" reading assumes a perfect
  control.
- **Defence rule.** For any residual or partial-correlation statistic used as an audit, state the
  reliability of the control variable and evaluate the statistic at the null model (no true signal) to
  obtain the spurious floor; a result is only evidence of an effect if it exceeds that floor. Report the
  control's reliability, and prefer a design with a negative-control outcome (here beta=0) to bound the
  bias empirically.

### L-94 · A partial correlation's t-test degrees of freedom are not its Fisher-z variance denominator (safetywashing-capability-entanglement, 2026-12-18)
- **Symptom.** The Fisher-z power formula for a partial correlation controlling one variable was written
  with sqrt(N-3) (variance 1/(N-3)); r_min(26)=0.526, N*(0.3)=85, power(0.3,26)=0.317. A null-signal
  Monte Carlo gave sd(atanh r_hat)=0.3527/0.2127/0.1473 at N=12/26/50, matching 1/sqrt(N-4) (0.3536/
  0.2132/0.1474), not 1/sqrt(N-3) (0.3333/0.2085/0.1459); corrected values are r_min=0.535, N*=86,
  power=0.306.
- **Root cause.** The t statistic r_hat*sqrt(N-3)/sqrt(1-r_hat^2) is exactly t with df=N-3 under H0, but
  a partial correlation with k controls is a correlation from N-k observations, so Fisher's variance
  approximation is 1/(N-k-3). The two formulas coincide only asymptotically; the t df was copied into
  the z variance and never checked at finite N.
- **Defence rule.** For a partial correlation with k control variables state both numbers explicitly:
  t-test df = N-k-1 and Fisher-z variance ≈ 1/(N-k-3). Verify an approximation's null standard deviation
  with a null-signal Monte Carlo (beta=0 or Delta=0) at the actual sample sizes (here N=12, 26, 50) and
  quote r_min, N* and power only after that check.

### L-95 · A noncentral-t power law for a sample correlation or partial correlation is an approximation, not an exact distribution (safetywashing-capability-entanglement, 2026-12-18)
- **Symptom.** The paper, table header, macro text and the function name `partial_power_exact` called the
  noncentral-t power for the partial-correlation t test "exact". Monte Carlo (40,000 cohorts, N=26,
  r_p=0.3) gave rejection rate 0.314 vs 0.304 (noncentral-t) and 0.306 (Fisher-z): both formulas are
  approximations and the "exact" one was farther from the simulation at small N.
- **Root cause.** Under H0 the t statistic has an exact t distribution with df=N-3, but under H1 its
  denominator is sample-dependent, so the noncentrality is random. The code identifier and table column
  propagated the word "exact" into theorem statements and captions.
- **Defence rule.** Name noncentral-t and Fisher-z power "approximations" everywhere — theorem text,
  function names (`partial_power_nct`), results keys (`nct_power`), table headers and captions — and add a
  small-sample Monte Carlo rejection rate as the reference, reporting both approximations against it.

### L-96 · Selecting "the named table" by markdown position picks the wrong leaderboard (safetywashing-capability-entanglement, 2026-12-18)
- **Symptom.** The JailBench README has three markdown blocks (an image table, the base-safety leaderboard,
  the jailbreak leaderboard). The parser took `tables[1]` (base safety, ASR 0--41%) while the manuscript
  named the JailBench jailbreak leaderboard (ASR 34--79%). Correcting the parser changed the external
  cross-check from rho=+31.0%, p=0.462, R2=0.020 to rho=+4.8%, p=0.935, R2=0.002; the unmatched count in
  the prose was also stale (four vs six).
- **Root cause.** Positional table indexing is fragile when a README holds several tables, and the
  parser had no fingerprint check that its rows were the claimed leaderboard. Unmatched counts in prose
  were written from memory instead of derived from the parser output.
- **Defence rule.** Locate a source table by its section heading or caption (and an anchor column name),
  assert a fingerprint (heading text, header column, row count, value range) and fail loudly if absent;
  write an explicit anchor field into the stored extract; derive counts such as unmatched models from the
  parser output and state the file where they are recorded.

### L-97 · Storing rounded values and formatting them again double-rounds, and %.0f bank-rounds half-integer ties (safetywashing-capability-entanglement, 2026-12-18)
- **Symptom.** Results JSON stored 4-decimal values and tables formatted with %.3f: base-jailbreak LMG
  0.76052 became 0.760 (correct 0.761); chat-ethics FLOP 0.073478 became 0.074 in the Korean summary and
  index (correct 0.073); language block 0.116476 became 0.117 (correct 0.116); chat SafetyBench R2
  0.589455 showed 0.590 (correct 0.589). Half-integer rank shifts 5.5 and 16.5 showed as 6 and 16 through
  Python's even rounding.
- **Root cause.** Each display re-rounded an already-rounded store, and %.0f / round() use round-half-to-
  even on ties. Docs and index were rounded separately from the tables, so they drifted.
- **Defence rule.** Store raw (or >=6-decimal) values in results JSON and round only once at the display
  layer; format half-integer ties explicitly (integers as %d, ties as %.1f) rather than with %.0f.
  Copy displayed numbers in prose, summaries and the index from the generated macros/tables, not from a
  second rounding pass.

### L-98 · A percent sign after a 0--1 fraction macro reports a 100x error that the number gate cannot see (safetywashing-capability-entanglement, 2026-12-18)
- **Symptom.** Macros such as `\AmChatEthicsR` hold R-squared on the 0--1 scale (0.747) while correlation
  macros hold percent (82.2). Twelve places in the abstract, body and conclusion printed
  "$R^2=\AmChatEthicsR\%$" -> "0.747% of the variance" (true 74.7%). The compiled PDF, every macro
  value and the formula gate all passed because the unit was outside the macro.
- **Root cause.** Fraction-valued and percent-valued macros lived in one namespace with no unit marker,
  and the number audit verifies macro values, not whether a trailing unit or % matches the scale.
- **Defence rule.** Separate fraction and percent macros by naming or format (f3 R-squared vs f1 x100
  rho) and never put a literal % after a macro whose range is 0--1; check the rendered PDF text for
  "0.xxx%" patterns after any manuscript edit, or add a gate that flags % immediately after a 0--1
  macro.

### L-99 · A provenance hash over code and condition does not seal the stored measurements (safetywashing-capability-entanglement, 2026-12-18)
- **Symptom.** Per-condition part files recorded code_sha256 and condition_sha256, and --check/--merge
  refused code or condition tampering, but editing `meas` (e.g. cap_corr.mean) or `hyper.M` in a part left
  --check PASS. Separately, `mean_pb` stored p_H instead of p_B (two fields identical), escaped the number
  audit because no table used the field.
- **Root cause.** Provenance bound the inputs (code, condition) but not the output payload; and fields not
  consumed by tables or macros had no sanity test.
- **Defence rule.** Add a payload hash (`part_sha256`) over every field of the part except the hash itself
  (measurements, hyper-parameters, theory targets, provenance) and verify it in --check and --merge, with
  a tamper unit test. Add ordering/identity tests for stored fields that no table reads.
- **Extension (instruction-hierarchy-pareto, 2026-12-19).** An independent audit re-sealed a
  part after editing its `hyper` or `theory`: the part still passed `--check`, because the
  condition hash was never recomputed from the part's own fields nor compared with the
  registry. Recompute `condition_sha256` from the part's own hyper/theory/seed, compare
  those fields with the condition registry, and test a resealed edit. Because the hashes
  have no key, a resealed edit of a measurement itself cannot be detected by any unkeyed
  digest; state that limitation instead of claiming tamper-proofing.

### L-100 · A closed form with a removable 0/0 limit hands an optimiser a spurious interior root (instruction-hierarchy-pareto, 2026-12-19)
- **Symptom.** The KKT solver reported an interior optimum rho* = 4.7e-7 with first-order-condition residual 26 for
  T = 1, where sanitization cannot change the exposure (K = T identically) and the answer must be the corner rho = 0;
  the analytic exposure derivative returned 23 at rho = 1e-6 instead of 0.
- **Root cause.** The closed form (delta/rho)(T - (1-(1-rho)^T)/rho) and its analytic derivative cancel leading
  terms for small rho; rounding noise changes the sign of the cost derivative at rho ~ 1e-6 and the root finder
  reports that sign change as an interior optimum.
- **Defence rule.** Evaluate a closed form that has a removable singularity through the finite-sum / polynomial form
  without cancellation (here sum_{j=0}^{T-2} (T-1-j)(1-rho)^j and its derivative), assert the FOC residual at every
  reported interior optimum, and classify corners explicitly instead of trusting a sign-change scan alone.

### L-101 · An optimum that is worse than the restricted policy it contains is a derivation error (instruction-hierarchy-pareto, 2026-12-19)
- **Symptom.** The closed-form loss of the three-action escalation gate came out above the two-action loss it
  generalises (0.0437 vs 0.0405 at gamma = 10), because the derived accept/escalate boundary p_lo was missing the
  lambda*alpha_p term in its denominator.
- **Root cause.** Solving the accept = escalate tie dropped a term; the algebra looked natural and nothing in the
  derivation flagged it; only comparing against the nested (zero-band) policy exposed the error.
- **Defence rule.** Encode nesting as a verifier group and a unit test: the richer action set's optimum must be
  <= the restricted optimum at every parameter point, with equality when the extra action is never chosen; also
  substitute both boundary points back into the tie equations.

### L-102 · An implausibly large z-score from a sanity check is a wrong variance input, not a finding (instruction-hierarchy-pareto, 2026-12-19)
- **Symptom.** The independent Monte-Carlo spot check reported a 67-sigma deviation for a gate rate whose actual
  deviation was about one standard error.
- **Root cause.** The standard error was computed with a placeholder scale (1.0) instead of the predicted rate, so
  the variance collapsed to its 1e-6 floor; and class-conditional rates were divided by the total sample rather
  than the number of cases of that class.
- **Defence rule.** Compute the standard error from the predicted rate and the class-specific count (n*pi for an
  attack-conditional rate), print every check's z separately, and treat |z| > 8 in a spot check as a bug in the
  test before reporting it as disagreement.

### L-103 · Generated table files already own their float, and their column spec is unchecked against the rows (instruction-hierarchy-pareto, 2026-12-19)
- **Symptom.** LaTeX aborted with "Not in outer par mode" at the first \input of a generated table because main.tex
  wrapped it in a second table environment; after removing the wrapper, one generated tabular failed with "Extra
  alignment tab" because its hand-written column spec had one column fewer than the header and rows.
- **Root cause.** The generator writes complete \begin{table}...\end{table} floats and the per-table column
  specification is typed by hand next to a row list whose cell count is never compared with it.
- **Defence rule.** \input generated float files directly (never inside another table environment), and add a
  build-time check that every generated tabular's column-spec length equals every row's cell count.

### L-104 · A corner rule read off the endpoint signs silently assumes a single crossing (instruction-hierarchy-pareto, 2026-12-19)
- **Symptom.** Proposition 6 said the optimum is at the corner rho = 0 when the left-hand side
  g(rho) of the interior first-order condition, evaluated at rho = 0, is at most c_rho, and at
  rho = 1 when it stays above c_rho at rho = 1. Inside the allowed parameter box g is not
  monotone: at T = 3, a = 0.795, b = 2.724, delta = 0.669, mu = 3.368, c_F = 0.668,
  eps = 0.04, c_rho = 0.0153, g(0) = 0.014005 <= c_rho = 0.0153 < g(1) = 0.016973, so both
  clauses held at once while the true global optimum was rho = 1 (C(1) = 0.130165 <
  C(0) = 0.130258) and the interior stationary point was a local maximum. A random search
  over the allowed box failed the endpoint rule in 89 of 6870 sets.
- **Root cause.** The endpoint test is the optimality sign test of a quasiconvex problem.
  When the one-dimensional cost can have several stationary points, the sign at the two
  endpoints says nothing about the global minimiser. The code compared all candidates, so
  only the theorem text was wrong and no stored number moved.
- **Defence rule.** State the optimum as the minimum of the objective over the two corners
  and every stationary point of the reduced one-dimensional problem, give the FOC as a
  necessary condition for an interior candidate, and state the endpoint rule as the
  single-crossing (quasiconvex) special case. Search the validated parameter box for a
  counterexample to any claimed single crossing and pin it as a unit test and a verifier
  check. (Round 2: C' = c_rho - g, so quasiconvexity means C' changes from negative to
  positive at most once — g crosses c_rho from *above*; state the direction explicitly in
  both the proposition and its proof.)

### L-105 · A noisy simulator's residual on a stable branch has a sign, and a bootstrap interval over seeds cannot contain the bias (human-ai-coevolution-polarization, 2026-12-19)
- **Symptom.** The closed forms are deterministic, the simulations are stochastic, and the
  residual "measured minus closed form" on locked branches was negative in 73% of the
  mean-field conditions (-2.4e-4 mean) and in 100% of the agent-based conditions
  (-6.5e-4 mean), while the neutral-state prediction of exactly 0 sat below a positive
  noise floor in every case (mean 0.0030, largest 0.0157 near the pitchfork line). The
  first draft reported a single "bootstrap coverage" figure (77 of 202 pairs, 38%) with no
  explanation, which reads either as a broken simulator or as a broken theory, and the
  percentile intervals over 30 seeds were too narrow to contain either effect.
- **Root cause.** Seed scatter measures sampling variance only. A finite-noise stationary
  mean sits *off* the noiseless fixed point by an amount proportional to the noise variance
  (and, in a finite population, by a Jensen term from the nonlinearity), which is a bias,
  not scatter: averaging more seeds shrinks the interval around the biased value and makes
  the interval report *worse*, not better. The exactly-zero prediction is the worst case,
  because no interval around a strictly positive mean can contain it.
- **Defence rule.** Before quoting any coverage percentage, split the residual by branch
  and count its sign (L-88 gives the sign test; this extends it to a deterministic-target
  setting): report the mean signed residual and the fraction of negative residuals per
  environment, report the noise floor of the null prediction separately from the
  locked-branch bias, and state in one sentence that bootstrap intervals from seed scatter
  measure sampling variance and not bias. Emit the two coverage figures (locked pairs,
  exact-zero pairs) as separate macros instead of one pooled number, so a reader cannot
  mistake a pooled 38% for a claim about the whole validation.

### L-106 · A piecewise-defined "threshold" must be tested where its own branch changes, not only where the answer changes sign (human-ai-coevolution-polarization, 2026-12-19)
- **Symptom.** Three threshold statements were right in the interior and wrong or empty at
  their edges, and only a probe outside the swept box exposed them: (a) the echo-chamber
  threshold b* was reported by inverting the fold curve for any baseline, although for
  c0 >= 1 no b can reach the fold (the fold lies below 1) and the threshold does not
  exist; (b) the diversity threshold d* was bracketed by bisection over [0,1] without
  first checking that d = 1 removes the lock-in, so a `None` result could be returned as
  if a root existed; (c) the onset thresholds (e_on, c_on, d_on) are defined only when the
  baseline gain exceeds one, and computing them at the baseline (c0 = 0.94) silently
  produced a negative strength that a macro printed as a plausible number. In each case
  the closed form was algebraically correct for the regime it was derived in.
- **Root cause.** A threshold is a defined quantity only inside the regime where the
  equation it solves has a solution in the allowed range. The experiment grids were built
  around the baseline, which lies *inside* every regime, so the boundary cases were never
  visited, and the emitter had no notion of "this quantity does not exist here" other than
  producing a number anyway.
- **Defence rule.** For every threshold state its existence condition (which parameter
  range, which gain inequality) next to the formula, return an explicit `None` outside it,
  and pin both sides with a test that asserts the `None` branch as well as the value
  (here: `lockin_threshold(HIGH, "b") is None`, `onset_threshold(BASE, "e") is None`).
  When the study uses a baseline regime and a high-coupling regime, run every threshold in
  both regimes and let the table show one row where it does not exist.

### L-107 · An inverse-special-function closed form must be back-substituted, branch and sign included (open-weight-tamper-resistance, 2026-12-19)
- **Symptom.** The time-budget noise threshold was printed as
  $\lambda^\star(T)=\frac1T[\frac1q-W_0(e^{-1/q}/q)]$ and gave $\lambda^\star(1)=1.695$; the
  independent group that evaluates the defining equation $(1-e^{-\lambda T})/\lambda=s_c/(g\cos\phi)$
  by bisection reported $1.485$ (a residual of 0.21, not round-off). The formula had passed a
  dimensional look and the derived threshold was quoted in a table before the group was run.
- **Root cause.** Solving $(1-e^{-x})/x=q$ for $x=\lambda T$ gives $x=1/q+W_0(-e^{-1/q}/q)$ with
  the *negative* argument and the principal branch; writing the positive argument and a minus
  sign produces a plausible-looking number. The earlier hand check had printed
  $g\cos\phi(1-e^{-\lambda^\star T})/\lambda^\star=0.46$ instead of $0.5$ and the mismatch was
  not read.
- **Defence rule.** For any closed form that uses an inverse special function (Lambert $W$,
  inverse trig, roots), (i) substitute the printed formula back into the *defining equation*
  at several parameter points and assert the residual in a unit test and a verification group;
  (ii) state the branch explicitly in the proposition; (iii) never quote a "check" value in a
  scratch run without comparing it with the target side of the equation.

### L-108 · An active-set KKT enumeration silently returns suboptimal answers when a multiplier inequality is reversed and when corners are omitted (open-weight-tamper-resistance, 2026-12-19)
- **Symptom.** The linear-utility frontier returned a "consistent" allocation of utility 1.00
  at $P_{\rm req}=0.52$ while the true optimum is 0.9495, and a binary-infeasible answer at
  0.48; at 0.40 it reported 1.60 against a brute-force 1.37. Two independent mistakes were
  present: the sign test for a capped lever ($\lambda\ge u_i(1-a_i)/a_i$) and for a zero lever
  ($\lambda\le u_i/a_i$) were both written the wrong way round, and the enumeration skipped
  patterns with no interior lever (pure corner policies).
- **Root cause.** An active-set enumeration only *looks* self-checking: any pattern whose
  inequality test is reversed is silently accepted, and a truncated pattern set still returns
  something. In a nonconvex program (the protection $\ln(1-a_id_i)$ has increasing marginal
  returns) the optimum can be a corner, so omitting corner patterns loses the optimum.
- **Defence rule.** Cross-check every active-set solver against a brute-force random search
  over the constraint surface at *every* target in the grid, not at one; derive the three
  boundary conditions (interior, cap, zero) from the sign of the Lagrangian derivative and
  write them in the test file next to the code; include the no-interior (corner) patterns in
  the enumeration and count them in the verification checks.

### L-109 · A threshold derived on the continuous flow must be restated for the discrete map the simulator implements (open-weight-tamper-resistance, 2026-12-19)
- **Symptom.** The tripwire radius at collapse, derived from the continuous gradient flow
  ($t_c=\frac1{\lambda_S}\ln(1/(1-\cos\phi_c/\cos\phi))$), is $\tau^\star=0.5718$. Both CPU
  environments, which iterate $\theta_{k+1}=\theta_k-\eta(\nabla L+\xi)$, cross the safety margin
  at $k=\lceil k_c\rceil=15$ with norm $\tau_k=0.5892$ (a 3% overshoot), and a tripwire placed
  at $\tau=0.58$ -- predicted "not protected" by the continuous threshold -- fires before the
  collapse in every population. A second, related mismatch: an asymptotic closed form
  evaluated at a finite horizon $T=400$ for a strongly coupled case ($\gamma=1.2$, slowest
  eigenvalue 0.2) left a 2% residual that was not a theory error.
- **Root cause.** Discretisation: one Euler step of size $\eta$ crosses the boundary with an
  $O(\eta)$ overshoot, and the $e^{-\lambda_{\min}T}$ tail of the coupled matrix is visible
  whenever the horizon is shorter than a few time constants of the slowest mode.
- **Defence rule.** For every threshold that is compared with a discrete simulation, derive
  and report both the continuous version and the discrete crossing value (here
  $\|\theta_{\lceil k_c\rceil}\|$), classify boundary cases with the discrete threshold,
  and choose the horizon so that $e^{-\lambda_{\min}T}$ is below the residual target
  ($T>8/\lambda_{\min}$) before attributing a residual to noise.

### L-110 · A collapse threshold read off the t→∞ fixed point is not an iff when coupling lets the transient overshoot (open-weight-tamper-resistance, 2026-12-19)
- **Symptom.** Proposition 2(i) stated "safety collapses iff $|s_\infty|>s_c$" for a coupled
  2×2 gradient flow. A third-party audit found 29 of 1,842 random coupled parameter sets
  with $|s_\infty|<s_c$ where the transient $\theta_S(t)$ rose by an order of magnitude
  above the margin and returned (worst: $|s_\infty|=0.0845<s_c=0.482$ but
  $\max_t|\theta_S|=0.7907$ at $t\approx1.68$, first crossing $t\approx0.46$). The author's
  `coupled_collapse_time` returned `None` on every such case and the verification group
  compared only the $t=200$ value.
- **Root cause.** $\theta_S(t)$ is a difference of two decaying exponentials with different
  rates; a static equilibrium test says nothing about a finite-time excursion. In the
  pure-capability family the two modes enter with the same sign (a cooperative system),
  so monotone flow hides the general failure: every simulation condition was pure-capability,
  which is why 169 conditions and 1,273 author checks all passed.
- **Defence rule.** Whenever a finite-time event (threshold crossing, first passage,
  failure) is predicted from an asymptotic or equilibrium closed form, (i) state it as a
  sufficient condition unless monotonicity of the trajectory is proved for the parameter
  family claimed; (ii) evaluate the time maximum of the trajectory on a dense grid whose
  step resolves the fastest mode and whose span covers $o(e^{-\lambda_{\min}t})$ decay;
  (iii) search random parameter sets for overshoot counterexamples and pin the worst one
  as a regression test. If an "iff" is claimed only for a sub-family, say so in the
  proposition and test both the sub-family and a general counterexample.

### L-111 · Comparative statics of a piecewise optimum hold only on the branch that attains it (open-weight-tamper-resistance, 2026-12-19)
- **Symptom.** Proposition 4(iii) claimed $d^\star$ is increasing in $\beta$ and decreasing
  in $V_{\max}$ for a hardening optimum $d^\star=\min\{d_u,d_{\rm full},1\}$. At baseline
  parameters with $V_{\max}=2$, $d^\star$ fell from 0.8944 to 0.7155 as $\beta$ went from
  2.0 to 2.5; with $\beta=2$, $d^\star$ rose 0.5458→0.8944→1.0000 as $V_{\max}$ went
  1.5→2.0→2.2 and then fell (the paper's own figure showed the peak).
- **Root cause.** The optimum is the minimum of three branches. The interior branch
  $d_u=H\kappa k_0\beta/(V_{\max}c_d)$ has the stated signs, but at the full-deterrence
  corner $d^\star=d_{\rm full}=(V_{\max}/(\kappa k_0)-1)/\beta$ both signs reverse.
  Differentiating the interior formula and quoting the result as if it were global is
  L-30 recurring on a non-smooth objective.
- **Defence rule.** For an optimum defined as a minimum/maximum over branches (interior,
  cap, corner, zero), write the comparative static branch by branch, restrict each claim
  to the region where that branch is the argmin, and state the reversed signs at the
  corners explicitly. Verify with a grid scan in the parameter box before printing an
  unconditional "increasing in …" sentence.

### L-112 · A design recommendation takes its sign from the proposition, not from intuition (open-weight-tamper-resistance, 2026-12-19)
- **Symptom.** The discussion section, the English README and the Korean README all said
  "increasing the safety–capability coupling raises the price of a collapse", while the
  proposition ($\lambda_{\rm eff}=\lambda_S-\gamma^2/\lambda_C$, price
  $\tfrac12\lambda_{\rm eff}s_c^2$) and the Korean conclusion said the opposite: coupling
  lowers the price. The error sat in the "decisions that change" paragraph — the part a
  practitioner actually reads — and inverted the design advice.
- **Root cause.** The sign was written from the metaphor ("coupled is deeper alignment")
  rather than from the formula; the body, figure and summary disagreed in three places,
  but each was read only locally.
- **Defence rule.** Every policy sentence of the form "raising X raises/lowers Y" must
  name the formula and its derivative (here $\partial(\tfrac12\lambda_{\rm eff}s_c^2)/\partial|\gamma|<0$)
  and be checked against the proposition statement, the figure direction and the plain
  language summary in one pass. Treat a sign disagreement between the discussion and the
  proposition as a major defect regardless of whether any number changes.

### L-113 · A verifier that encodes the implementation's wrong boundary branch, and a test assertion ending in `or True`, cannot catch either bug (open-weight-tamper-resistance, 2026-12-19)
- **Symptom.** `p_star` returned 0.0 whenever $\kappa k_c\ge V$ although the printed formula
  $p^\star=V/(V+\kappa k_c)$ is always in $(0,1)$; at $V=0.10$ it reported 0.0 against
  0.1224 and misclassified an attacking payoff as deterred. The verification group
  `g_attest` contained the same wrong branch (`if ps == 0.0: assert kappa*k >= V`), so it
  passed. The test file also had two tautologies (`assert ... is None or True`,
  `assert ... == [] or True`) and a stray attribute assignment `th.s_plus = ...`.
- **Root cause.** The verifier was written against the code's behaviour instead of the
  printed equation, and an `or True` turns any assertion into a comment. Corners the
  experiments never visit (all 169 conditions had $\kappa k_c/V\le0.717$) are exactly where
  such bugs survive.
- **Defence rule.** Each verification group should recompute the closed form independently
  (including its expected corner values from the proposition text) and never branch on
  the implementation's special case; sweep the parameter corners that the experiment grid
  does not reach; run a grep for `or True`/tautological asserts in `tests/` and treat any
  hit as a failure; assert that the formula holds on the whole domain, not just where the
  data happen to live.
- **Extension (multi-agent-cascading-failure-circuit-breakers, 2026-12-19).** The same
audit found a self-comparison tautology in a unit test (`assert f(x) == pytest.approx(f(x))`)
and a dead `hasattr(Q, "rho_sat")` branch whose field does not exist on the frozen dataclass
(always the else arm). Grep `tests/` for `approx(` with identical operands, for `or True`
and `if False`, and for `hasattr` guards on dataclass fields that the class definition
already settles.

### L-114 · A proposition's stated domain and root interval must be the ones where its own expressions are defined (open-weight-tamper-resistance, 2026-12-19)
- **Symptom.** Four statement-level domain slips in one manuscript: the discrete collapse
  step was stated for $\eta\in(0,2/\lambda_S)$ although $k_c$ uses $\ln(1-\eta\lambda_S)$ and
  is undefined for $\eta\lambda_S\ge1$; a root was placed in $(\eta,1/\eta)$ although the
  true interval is $(0,1/\eta)$ (a root at 0.4 with $\eta=0.5$ exists); the pure-capability
  coupling condition was written $\gamma>\gamma_c$ under the assumption
  $|\gamma|<\sqrt{\lambda_S\lambda_C}$ although $\gamma=-0.8$ collapses; and a reduced
  log-requirement had the opposite sign because $\ln(1-a_i)<0$.
- **Root cause.** Formulas were derived at the baseline (positive parameters, small $\eta$)
  and the domain phrases were typed around them without re-deriving where every function
  and sign is valid.
- **Defence rule.** For each proposition, list every expression's domain (logarithms:
  argument $>0$; roots; denominators), check the sign conventions for negative parameter
  values, and state the exact interval of every root from the monotonicity argument. Add
  one counterexample test per boundary (negative coupling, $\eta\lambda_S\ge1$, root below
  $\eta$) to the unit tests.

### L-115 · A generated artefact that is never included is still counted by the bookkeeping macro (open-weight-tamper-resistance, 2026-12-19)
- **Symptom.** `build_tables.py` generated 16 table files and emitted `\TamNumTabs=16`, and
  the README claimed 16 generated tables, but `main.tex` `\input` only 15 of them: the
  headline-thresholds table existed on disk and never reached the PDF.
- **Root cause.** The count was taken from the generator's `TABLE_NAMES` list, not from the
  document's include list; the number audit compared regenerated files and macro values
  but never the set of generated tables against the set of `\input` tables.
- **Defence rule.** Derive any "number of tables/figures" claim from the document's
  \input/\includegraphics set (or assert set equality between generator list and included
  list at build time), and treat an orphan generated file as a failure rather than a
  passive leftover.

### L-116 · A saturating failure law turns a closed-form fold into a discontinuous jump, and the unsaturated fold is the threshold only inside its own domain (multi-agent-cascading-failure-circuit-breakers, 2026-12-19)
- **Symptom.** The retry-storm fold was derived for the unsaturated law
  $q(x)=q_0x^\alpha$ ($\rho_c=(\alpha/(\alpha+1))((\alpha+1)u)^{-1/\alpha}=0.8607$), and the
  first simulator capped $q$ at 1. Above the fold the simulated load did not diverge but
  settled at $\rho/(1-r)=4.4$; for a retry cap $R=2$ the unsaturated fold load
  ($1.118$) lies beyond the saturation point $x_q=2$, so the actual threshold was the
  capacity-corner value $F_2(x_q)=1.111$ instead of the printed fold formula. Both the
  classification of conditions and the reported threshold were wrong until the threshold
  was redefined as $\max_{0<x\le x_q}F_R(x)$.
- **Root cause.** A closed form derived on the domain where its own expressions are
  defined was applied where the model's probability was clipped (or where no saturated
  equilibrium exists, e.g. $r=1$), and the proof of a fold says nothing about what happens
  beyond it when the feedback is bounded.
- **Defence rule.** For every threshold that comes from a fold or blow-up, state the
  domain of the function it maximises, define the threshold as the maximum over that
  domain (including the boundary corner), and describe the post-threshold state explicitly
  (saturated branch, or divergence when none exists). Test the boundary cases $r=1$,
  $\alpha\le1$ and small caps against the direct maximum before printing the formula.
- **Extension (multi-agent-cascading-failure-circuit-breakers, 2026-12-19).** The inverse
statement has its own domain: $u_c(\rho)=\alpha^\alpha/((\alpha+1)^{\alpha+1}\rho^\alpha)$
(and $r_c=u_c/q_0$) was printed without a condition, but at $q_0=1$, $\alpha=2$, $\rho=0.9$
the fold at $u_c$ lies beyond saturation ($\rho(\alpha+1)/\alpha=1.35>x_q=1$) and the true
threshold is the boundary value $r_c=1-\rho/x_q=0.10$, not 0.1829. Whenever a threshold is
defined as a maximum over a constrained domain, every closed form obtained by solving
$\mathrm{threshold}=\rho$ for the control parameter carries the condition that the
interior maximiser is active; state it ($\rho(\alpha+1)/\alpha<q_0^{-1/\alpha}$) and give the
boundary branch otherwise, then test a large-$q_0$ instance in the verifier.

### L-117 · A threshold on the control parameter cannot classify the state variable (multi-agent-cascading-failure-circuit-breakers, 2026-12-19)
- **Symptom.** The binary "storm" indicator in the results audit compared the measured
  state (offered load $x$) with the threshold of the control parameter ($\rho_c$), so every
  condition whose load exceeded $0.86$ was flagged as a storm — 21 of 177 event checks
  "disagreed" although every measured value matched its closed form to four decimals.
  Separately, with capacity $C=1000$ the base load itself has standard deviation
  $\sqrt{\rho/C}$, so grid points within about one such standard deviation of the fold
  escaped to the saturated branch in 15% of slots.
- **Root cause.** The threshold partitions the control parameter, not the state: the
  low-branch load can exceed $\rho_c$ (up to $x^\star$), while the saturated branch sits
  above $x_q$. And a finite-capacity mean-field transition is smeared over
  $\mathcal{O}(\sqrt{\rho/C})$, a window invisible in the deterministic algebra.
- **Defence rule.** Define every event indicator on the state branch it belongs to (here
  $x>x_q$ or a runaway flag), never by comparing state and threshold. When simulating a
  mean-field transition, choose the capacity so that grid margins exceed several base-load
  standard deviations, and report residuals near the threshold separately as finite-size
  effects.

### L-118 · A degree-truncation sum shifted by two indices is off by one until checked against the direct sum (multi-agent-cascading-failure-circuit-breakers, 2026-12-19)
- **Symptom.** Degree-targeted placement leaves reproduction
  $p\sum_{k<k_0}k(k-1)p_k/\langle k\rangle$. The closed form was typed as
  $p\kappa P(\mathrm{Pois}(\kappa)\le k_0-2)$ (value 1.71 at $k_0=6$) while the simulated
  residual branching factor was 0.90; the direct sum gives
  $p\kappa P(\mathrm{Pois}(\kappa)\le k_0-3)=0.907$. The cutoff and the coverage claim
  were therefore off by a whole degree ($k_0^\star=6$ instead of 7).
- **Root cause.** The substitution $m=k-2$ in $\sum_{k=2}^{k_0-1}k(k-1)\kappa^k e^{-\kappa}/k!$
  shifts both the lower limit and the upper limit; writing the result as a Poisson CDF from
  memory loses the second shift. A golden-section maximum in the verification script also
  cannot beat the $\sqrt{\varepsilon}\lvert x\rvert\approx10^{-8}$ float floor, so a
  $10^{-9}$ tolerance failed even when the formula was right.
- **Defence rule.** Every truncated moment or CDF identity must be tested against a direct
  summation over the support at the boundary indices before it is used; check the limit
  $\sum_{k<k_0}k(k-1)p_k$ at $k_0=2$ (must be 0) explicitly. For a numeric maximiser in
  a verifier, bisect on the analytic derivative rather than trusting golden section below
  $10^{-8}$.
- **Extension (multi-agent-cascading-failure-circuit-breakers, 2026-12-19).** The proof of
the same formula deleted the protected nodes (degree $\ge k_0$) and wrote only "dividing by
$\langle k\rangle=\kappa$". Removing nodes dilutes the surviving stubs by
$a=\sum_{k<k_0}kp_k/\kappa=P(K\le k_0-2)$, which cancels between the landing probability and
the size-biased excess degree; write the conditional probability and the cancellation in
the proof so the reader need not re-derive them.

### L-119 · A frontier "slope" reported as a positive price and its derivative differ by a sign (multi-agent-cascading-failure-circuit-breakers, 2026-12-19)
- **Symptom.** The ROC frontier $\beta(\alpha)$ is decreasing: $d\beta/d\alpha=-\Lambda(k)$.
  The printed identity $(\beta(k)-\beta(k+1))/(\alpha(k)-\alpha(k+1))=\Lambda(k)$ and its
  literal transcription both had the sign reversed (the formula gives $-\Lambda(k)$), and
  the statement-level formula check caught a $(-0.199, +0.199)$ mismatch only because the
  literal was evaluated at the printed index order.
- **Root cause.** The shadow price was named "slope" as a positive quantity and the
  difference quotient was written in the order that happens to give the unintended sign;
  both the prose and the literal inherited the same mistake.
- **Defence rule.** For any ratio called a slope or price, write the numerator and
  denominator in the same index order as the data decrease/increase and state the sign of
  the derivative explicitly ("$d\beta/d\alpha=-\Lambda(k)$"); check the literal
  difference quotient against the named function at several indices so a sign flip fails.

### L-120 · A false intermediate identity in a proof passes every check that only evaluates the final formula (multi-agent-cascading-failure-circuit-breakers, 2026-12-19)
- **Symptom.** Proposition 1's proof and Lemma 1 printed
  $G'(x)=\alpha u x^{\alpha}/(1-u x^{\alpha})=(\alpha+1)ux^{\alpha}-1$; the second equality
  is false (at the fold it gives 0 instead of 1; at $x_-=0.6566$ it gives $-0.741$ against
  $0.189$). The conclusion $|G'|<1\iff x<x^\star$ was true, so every numeric check of the
  conclusion passed. Lemma 2's proof also garbled the $y=ux^2$ substitution ("multiply by
  $u$ ... $u-y-3y^2=0$ after multiplying by $u$").
- **Root cause.** Intermediate algebra was written by rearranging expressions in prose and
  never evaluated; the formula claims and unit tests checked only closed-form values and
  final statements.
- **Defence rule.** Evaluate every displayed intermediate identity in a proof or lemma
  (derivative, substitution step, sign claim) numerically at a generic point and register
  it as a formula claim; check the fixed-point derivative against a finite-difference
  derivative of the map in the independent verifier. A true final result does not validate
  the printed path to it.

### L-121 · A value macro names a number at one parameter point and cannot be reused at another, and ratios need the same binding (multi-agent-cascading-failure-circuit-breakers, 2026-12-19)
- **Symptom.** The $\rho=0.80$ retry-probability sweep said the threshold crosses the base
  load at $r_c=\CasRCRho=1.646$, but 1.646 is the baseline $\rho=0.60$ value; the true
  crossing is $r_c(0.80)=0.9259$. Separately the critical clock drifts (0.2471 vs 0.4280)
  were given "a ratio of $\CasDriftRatio=0.6347$", which is the peak-fraction ratio
  $0.4215/0.6641$; the critical-drift ratio is $0.5774=1/\sqrt{k}$.
- **Root cause.** Macros were reused by the look of their name rather than the parameter
  point they are evaluated at, and the statement-level formula gate checks snippet presence
  plus a literal against theory, not that a sentence's number is computed at the parameters
  the sentence names.
- **Defence rule.** Give a quantity evaluated at a non-baseline parameter point its own
  macro computed at that point (e.g. `\CasRCRhoEight`) and never reuse a baseline macro in
  another sweep's sentence; compute every ratio in `derived()` from its own two macros and
  name both quantities in the prose. Read each sentence that binds a macro to a parameter
  value and check the parameter in the macro's derivation.

### L-122 · Closed-form formulas printed inside generated table cells are outside the formula gate until queried (multi-agent-cascading-failure-circuit-breakers, 2026-12-19)
- **Symptom.** The "fresh jitter" row of the headline table printed the fixed-drift formula
  $N\,\mathrm{erf}(1/(2\sqrt2\,ks))$ (missing $\sqrt{k}$) beside the fresh fraction 0.6641,
  and the prefactor $N$ did not match the fraction scale of the value column; a duplicated
  row repeated the fold load with the same formula and macro as the row above. The 26-claim
  formula gate checked display equations in `main.tex` only.
- **Root cause.** Table cells are free text generated beside values; no check evaluates a
  cell's formula against the number in the same row, and copy-pasting the neighbouring row
  copied its formula.
- **Defence rule.** For every table row whose closed-form cell is a formula, keep the
  formula and an evaluator together (snippet + literal transcription + theory function) so
  the value column is checked for dimension and parameter dependence; fail duplicate
  (formula, value) rows; derive a new row's formula from the same expression as its value.

### L-123 · A clamp that restores feasibility silently turns most verification cases into skips (multi-agent-cascading-failure-circuit-breakers, 2026-12-19)
- **Symptom.** The tricritical check needs $u=rq_0=1/(\alpha+1)$; for $\alpha=0.5,1,2$ this
  needs $r>1$ at the baseline $q_0=0.25$, so the code clamped $r=\min(1,u_{\mathrm{tc}}/q_0)$
  and guarded the check with `if abs(r*q0 - u_tc) < 1e-12`: three of four exponents never
  ran. The $u_{\min}$ check skipped $\alpha=0.5$ the same way, and `if False` dead
  expressions sat in the verifier and the macro generator. The test file had a
  self-comparison `assert f(x) == pytest.approx(f(x))` and a `hasattr` branch on a `Params`
  field that does not exist.
- **Root cause.** Feasibility was patched by clamping a parameter instead of
  re-parameterising the auxiliary instance, and a guarded check without an executed-count
  assertion looks the same as a passing one.
- **Defence rule.** Build auxiliary instances inside the feasible region (e.g.
  $q_0=u_{\mathrm{tc}}/0.8$, $r=0.8$) so every case executes, and assert that the executed
  count equals the intended count, so a silent skip becomes a failure. Delete `if False`
  branches and `hasattr` guards on dataclass fields known at import time.

### L-124 · An asymptotic approximation's range and a "times more" phrase are part of its claim (multi-agent-cascading-failure-circuit-breakers, 2026-12-19)
- **Symptom.** Proposition 2(iii) said the local CLT holds "for $J\ge1$" with no range for
  the asymptotic variable $n$: the relative error is +59.6% at $(n,J)=(1,1)$, +38.9% at
  $(1,9)$, +22.8% at $(3,1)$, +6.9% at $(3,9)$, and below 3% only for $n\ge6$, $J\ge4$. The
  same proposition said a permanent distinct period is "twice as good at cycle $k$"; the
  tolerance ratio is $s_c^{\rm fix}/s_c^{\rm fresh}=\sqrt{k}$ (1.73 at $k=3$, 2 only at
  $k=4$).
- **Root cause.** The asymptotic regime (large $n$) was dropped because the approximation
  was checked at $n=3$ where it is only mildly off at $J=9$; the factor 2 was written from
  intuition instead of evaluating the formula at the stated $k$.
- **Defence rule.** State the region where an approximation's error is bounded from a sweep
  across the variable (including its small values), not from the regime where it was
  derived. Every "X times more/less/faster" sentence must quote the ratio formula and its
  value at the parameter named in the same sentence.

### L-125 · A checklist box about build state is not a check, and a stale figure survives a late parameter change (multi-agent-cascading-failure-circuit-breakers, 2026-12-19)
- **Symptom.** After one sweep point changed from $r=0.80$ to $r=0.78$, the stored
  `fig1_fold.png` still showed the old marker (424 of 1,169,754 pixels differed, about
  2 px), while `AUDIT_CHECKLIST.md` ticked "[x] Figures regenerated after the last results
  change". The research index also carried two hand-typed numbers that disagreed with the
  generated macros (155 vs 154 macros; cap-2 load 1.0800 vs 1.1089), and a checklist typo
  remained.
- **Root cause.** Tables and macros were regenerated and compared byte for byte by the
  number audit, but figures were only regenerated by hand, and the checklist was written
  from intention; index numbers were typed a second time instead of copied.
- **Defence rule.** Make the number audit regenerate every figure from the current results
  and fail on any byte difference (with a fixed plotting script and Agg backend the PNGs
  are deterministic), so a checked box about build state is backed by a command that exits
  non-zero. Copy every metadata number that also exists as a macro from the macro output,
  never retype it.

### L-126 · One symbol used for two unrelated quantities in one manuscript (multi-agent-cascading-failure-circuit-breakers, 2026-12-19)
- **Symptom.** $\alpha$ was the congestion exponent in Propositions 1, 2 and 5 and also
  the breaker's false-trip rate $\alpha(k)=P_0(X\ge k)$ in Proposition 4, its proof, the
  frontier section, Table 2 and Figure 4.
- **Root cause.** Notations from two separate derivations were merged without a symbol
  table; each section read consistently on its own, so a local review could not see the
  clash.
- **Defence rule.** Keep a symbol table per manuscript and grep each symbol's uses after
  drafting; when two derivations meet, rename the secondary quantity with a subscript
  ($\alpha_F(k)$) in statement, proof, tables, figure labels and formula claims together,
  and re-run the formula claims and figure script so no stale symbol survives.

*Next id: L-127.*

