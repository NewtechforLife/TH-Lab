# writeback/ — what this folder is for

This folder holds the material that closes the TH-Lab loop for the study
`2026-12-scalable-oversight-debate`. It is **not** part of the public package.

| File | Purpose |
|---|---|
| `research_index_entry.json` | the `S5` entry to merge into `knowledge/RESEARCH_INDEX.json` |

The study's two new lessons (L-24, L-25) were appended directly to
`knowledge/LESSONS_LEARNED.md`; the text is also reproduced below so the entry can be
re-inserted if that file is ever rebuilt.

## L-24 · EXP3 needs a bounded reward, not the raw payoff (scalable-oversight-debate, 2026-12-16)
- **Symptom.** With the deceiver's raw payoff (which ranges over roughly $[-6, 1]$ because the
  obfuscation cost multiplies the number of rounds read), the exponential-weights learner
  either locked onto one arm within a few hundred episodes or stayed at the uniform mixture,
  while the same game learned cleanly with Boltzmann $Q$-learning. The first fix attempt
  (affine map of the payoff onto $[0,1]$ using the worst-case cost) made it worse: it compressed
  every payoff difference by a factor of seven and the learner never moved off uniform.
- **Root cause.** EXP3's regret analysis assumes rewards in $[0,1]$, and its importance-weighted
  update multiplies the exponent by $1/p_{\text{arm}}$, so the *scale* of the reward is the
  learning rate. A reward that is negative, or that has been squashed into a narrow band, breaks
  the trade-off between exploration and exploitation.
- **Defence rule.** Feed a bandit learner a reward whose range is the declared one (map the
  payoff to $[0,1]$ by its *actual* range, not the worst-case cost) and keep the raw payoff for
  reporting; test the learner against a fixed-action baseline before reading any equilibrium
  result. In this study the $Q$-learner is the primary deceiver learner and EXP3 is reported as
  the secondary one, with its non-convergence stated as a limitation.

## L-25 · A simulator-to-theory check must use the joint action distribution (scalable-oversight-debate, 2026-12-16)
- **Symptom.** The first consistency check compared the simulated payoff with the closed form
  evaluated at the seed-averaged obfuscation and the seed-averaged depth histogram. It reported
  gaps up to 0.05 in cells where the learners mixed, which looked like an implementation bug but
  was not.
- **Root cause.** The payoff $P_d(o)$ is nonlinear in $o$, so
  $E[P_d(o)] \neq P_d(E[o])$. Mixing two averages (one over obfuscation, one over depth) is not
  the average of the joint.
- **Defence rule.** Accumulate the joint (action-1, action-2) histogram per seed inside the
  loop, and evaluate the model on the joint. With the joint histogram the maximum discrepancy
  fell to 0.0062, the Monte-Carlo standard error, which is the correct benchmark. The same
  lesson already appeared as L-23 for a window average; the general form is that *any* summary
  statistic must be accumulated at the resolution at which it is later evaluated.
