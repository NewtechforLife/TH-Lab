# writeback/ — what this folder is for

This folder holds the material that closes the TH-Lab loop for the study
`2026-12-delegation-chain-moral-hazard`. It is **not** part of the public package.

| File | Purpose |
|---|---|
| `research_index_entry.json` | the `S7` entry merged into `knowledge/RESEARCH_INDEX.json` |

The study's three new lessons (L-34, L-35, L-36) were appended directly to
`knowledge/LESSONS_LEARNED.md`; the next free id is **L-37**.

Summary of the lessons, in case the platform file is ever rebuilt:

- **L-34** A cap on a diluted share cannot un-dilute it: modelling an escrow as
  `lambda = min(F/N, w)` can only lower the deviator's liability, so the sweep showed zero
  verification for every `w` above `N*`; the escrow has to be a per-agent bond forfeited in full
  (`lambda = w`), and every instrument needs a sign check `d lambda_dev / d instrument >= 0`.
- **L-35** Two harm definitions in one module: the parallel-worker DP used additive expected harm
  while the other protocols used `P(at least one defect)`; the brute-force DP check disagreed
  (1.342 vs 1.324). Define the objective once (expected count) and keep `P(any)` only as a
  separately named safety metric.
- **L-36** Changing what a part file records (adding `z_clip` to the stored `hyper.env`) invalidated
  the saved parts: replay differed on metadata although every number was identical. Re-run all
  conditions after a schema change and compare the whole part minus wall-clock fields.

Platform state changed by this study: `knowledge/RESEARCH_INDEX.json` (entry `S7`),
`knowledge/LESSONS_LEARNED.md` (L-34 to L-36, next id L-37). Nothing was committed or published
and no `docs/` page was created.
