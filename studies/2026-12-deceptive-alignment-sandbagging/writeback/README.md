# Write-back pack (pending publication approval)

This study was completed locally under the brief's instruction: **no `git commit`, no
`git push` and no `docs/` public deployment**; the main agent shows the result to the user
first. The independent adversarial review has already been run (`../independent_verification_report.md`)
and the defects it found are fixed in this revision.

## What has already been applied
- `knowledge/LESSONS_LEARNED.md` gained two entries from real defects hit in this study:
  `L-21` (a reward-convention drift between the closed-form theory and the simulator moved
  the simulated deterrence threshold from p_A = 0.5 to p_A = 0.33) and `L-22` (the exact
  forward evaluator multiplied accumulated reward mass by the branch probability and lost
  it on the absorbed honeypot branch; DP V0 4.081 vs forward 3.886). `L-15` was extended
  with the `\Pi` macro-name collision. Next id is L-23.
- `writeback/research_index_entry.json` is the ready-to-insert `S4` entry
  (status measured; key numbers, limitations, validation, open gaps, artefacts).

## What is deliberately NOT applied yet
- `knowledge/RESEARCH_INDEX.json`: `platform/audit_repo.py` validates that every index
  `landing_page` / `pdf` / `package` path exists; those paths live under `docs/` and are
  created only when the study is published. Insert `research_index_entry.json` after
  creating the site page and copying the assets.
- `docs/`: paper page `docs/papers/deceptive-alignment-sandbagging.html`, assets
  `docs/assets/deceptive-alignment-sandbagging.pdf`,
  `docs/assets/deceptive_alignment_package.zip`, figures under
  `docs/assets/figures/`, card in `docs/index.html`, `docs/sitemap.xml`,
  `docs/validate_site.py` registry (see `knowledge/METHODS_AND_TOOLS.md` §8).
- Commit with prefix `study(deceptive-alignment-sandbagging): ...` and push `main` only
  after the independent verification and `python3 platform/audit_repo.py` -> PASS.

## Expected steps after publication (main agent)
1. Present the fixed manuscript to the user and obtain approval (the independent review,
   its findings and the fixes are recorded in `../independent_verification_report.md`).
2. Record any further defect in the platform lesson log, rebuild
   `deceptive_alignment_package.zip`, re-run `python3 src/check_numbers.py --json`.
3. Publish to `docs/` and insert `writeback/research_index_entry.json` into
   `knowledge/RESEARCH_INDEX.json` (keeping JSON valid and all paths real).
4. Run the repository release gate -> PASS, commit, push.
