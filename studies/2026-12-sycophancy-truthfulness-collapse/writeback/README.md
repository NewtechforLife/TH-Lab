# writeback/ — what this folder is for

This folder holds the material that closes the TH-Lab loop for the study
`2026-12-sycophancy-truthfulness-collapse`. It is **not** part of the public package.

| File | Purpose |
|---|---|
| `research_index_entry.json` | the `S6` entry merged into `knowledge/RESEARCH_INDEX.json` |

The study's three new lessons (L-30, L-31, L-32) were appended directly to
`knowledge/LESSONS_LEARNED.md`; the next free id is **L-33**.

Summary of the lessons, in case the platform file is ever rebuilt:

- **L-30** A comparative static read off the level equation is not the derivative: the exchange
  rate between the synthetic-data mix and the penalty is `-A/(1-alpha)^2`, not
  `-(c0 + a0 + beta - lambda)/(1 - alpha)`; a finite-difference test now guards it.
- **L-31** A Monte-Carlo confirmation that reuses one random draw for correctness and for the
  gate's ranking proves a stronger assumption than the closed form makes; give each role its own
  draw and simulate the stated assumption.
- **L-32** One macro reused for two parameter points printed the baseline's recovery thresholds in
  a section about the collapsed bias; emit one macro per (quantity, parameter point) pair.

Platform state changed by this study: `knowledge/RESEARCH_INDEX.json` (entry `S6`),
`knowledge/LESSONS_LEARNED.md` (L-30 to L-32, next id L-33), and the local site
(`docs/papers/sycophancy-truthfulness-collapse.html`, assets, sitemap, hub card, validator
registration). Nothing was committed or published.
