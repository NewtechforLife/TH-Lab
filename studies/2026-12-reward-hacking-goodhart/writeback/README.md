# Write-back pack (pending independent verification and publication approval)

This study was completed locally under the brief's instruction: **no `git push` and no
`docs/` public deployment** in this run; the main agent runs independent verification first.

## What has already been applied
- `knowledge/LESSONS_LEARNED.md` gained two entries from real defects hit in this study:
  `L-15` (LaTeX control-word names cannot contain digits) and `L-16` (a scaling corollary that
  dropped the linear term; a curvature parameter the gradient never used). Next id is `L-17`.

## What is deliberately NOT applied yet
- `knowledge/RESEARCH_INDEX.json`: `platform/audit_repo.py` validates that every index
  `landing_page` / `pdf` / `package` path exists; those paths live under `docs/` and are
  created only when the study is published. Add `research_index_entry.json` (this folder)
  after creating the site page and copying the assets.
- `docs/`: paper page `docs/papers/reward-hacking-goodhart.html`, assets
  `docs/assets/reward-hacking-goodhart.pdf`, `docs/assets/reward_hacking_package.zip`,
  figures under `docs/assets/figures/`, card in `docs/index.html`, `docs/sitemap.xml`,
  `docs/validate_site.py` registry (see `knowledge/METHODS_AND_TOOLS.md` §8).
- Commit with prefix `study(reward-hacking-goodhart): ...` and push `main` only after the
  independent verification and `python3 platform/audit_repo.py` → PASS.

## Expected steps after publication (main agent)
1. Independent adversarial verification on an isolated copy (tests, number audit, Tectonic
   compile, saved-seed replay of at least 5 conditions, bibliography vs arXiv API, privacy
   scan of text + PDF text + ZIP entries).
2. Fix any defect, record it in `knowledge/LESSONS_LEARNED.md` (next id L-17+), rebuild
   `reward_hacking_package.zip`, re-run `python3 src/check_numbers.py --json`.
3. Publish to `docs/` and insert `writeback/research_index_entry.json` into
   `knowledge/RESEARCH_INDEX.json` (keeping JSON valid and all paths real).
4. `python3 platform/audit_repo.py` → PASS, commit, push.
