# METHODS_AND_TOOLS.md — reusable recipes for TH-Lab studies

Zero-cost, CPU-only recipes. Dependencies: Python 3 (standard library + `numpy`/`scipy`
where the study already uses it, `pytest`); PDF page counts and text checks use optional
`pymupdf`; LaTeX is built with **Tectonic** (`tectonic -X compile latex/main.tex`).
No paid service, no external CDN, no LLM API in the reproducible path.

---

## 1. Study skeleton

```
studies/<YYYY-MM>-<slug>/
├── README.md              # English: question, artefacts, validation status, reproduce, limitations
├── README.ko.md           # Korean mirror of README.md
├── AUDIT_CHECKLIST.md     # tick every item before release
├── src/                   # code (regenerable pipeline)
│   └── check_numbers.py   # number audit, exit 0 only on zero mismatches
├── tests/                 # pytest tests for every theoretical identity and update rule
├── results/               # merged JSON + parts/<condition>.json (resumable)
├── figures/               # PNG previews
├── latex/ or paper/       # main.tex, macros.tex, tables/, figures/, main.pdf
├── manuscript_kr.md       # Korean summary of the manuscript
└── <slug>_package.zip     # public package, byte-identical to the folder's package files
```

Create one with `python3 platform/new_study.py --slug <slug> --title "<title>"`.

---

## 2. Deterministic simulation pipeline

1. **One condition = one part JSON.** Name it after the condition (`algo_logit_N2_q.json`,
   `cs_0.25.json`, ...). Write immediately when finished so a run is resumable.
2. **Common random stream.** One seed (e.g. `20261216`) per condition; advance all S seeds
   (S = 30 in the studies) simultaneously in a vectorised numpy loop. This reduces
   Monte-Carlo noise across conditions — say so, and note that bootstrap intervals then
   are slightly narrower than independent streams would give.
3. **Store raw per-seed arrays** (`delta_seed`, `cs_index_seed`, `price_mean_seed`, block
   trajectories). Merge with a separate `--merge` step; the merged file must be
   byte-identical on re-run.
4. **Bootstrap CIs.** Percentile bootstrap over seeds, B = 2000 (2.5/97.5%), report the
   mean with [lo, hi]. Keep clipped and unclipped index (`delta_raw_mean`) side by side.
5. **Benchmarks first.** Compute exact Nash/collusive fixed points (Brent, tolerance
   1e-15) and the uniform-random-play benchmark by enumerating K^N profiles; validate the
   simulator against the benchmark (e.g. ε_floor = 1 reproduces Δ_rand).
6. **Metrics from code, tested.** Every index normalises between two explicit benchmarks;
   evaluate it at both to catch sign errors (see LESSONS L-10, L-11).

---

## 3. Number pipeline: JSON → macros/tables → LaTeX → PDF audit

- `src/build_tables.py` reads `results/<merged>.json` and emits:
  - `latex/macros.tex` — one `\newcommand` per number, formatted by a fixed precision
    rule (`f0`, `f2`, `f3`, `pct:`, `derived:`, `max@`, `min@`, `ratio:`);
  - generated tables under `latex/tables/*.tex`;
  - `results/macro_claims.json` — the resolving spec of every macro.
- The manuscript uses **only macros** for numbers (`\DeltaBase`, `\DirDepth`, ...); hand
  typed numbers in prose are avoided. Brace every macro before a following digit
  (`\DeltaBase{}`), see LESSONS L-07.
- `src/check_numbers.py` has four checks (all must pass, exit 0):
  1. **Regeneration** — re-run `build_tables.py`, compare macros and tables byte for byte.
  2. **Claim resolution** — re-evaluate every spec against the results JSON and re-format.
  3. **PDF extraction** — extract `latex/main.pdf` text with PyMuPDF and require every
     macro value to appear.
  4. **Control-word typo scan** — flag any `\Macro` immediately followed by a digit.
  Print `--json` with a `verdict: PASS (0 mismatches)` field for the platform gate.
- Changes to prose that mention numbers/definitions: check by hand or add a test/audit
  needle in `docs/validate_site.py` if the number appears on the site.

---

## 4. pytest recipes (minimum test set)

- Equilibrium FOCs: closed-form vs finite differences; root residuals < 1e-12.
- Closed-form derivatives vs finite differences (`∂CS/∂p_i = −q_i`).
- Hand-computed one-step update (Bellman/Q-update with penalty and fine) matched to 1e-12.
- Index definitions and ranges (Δ∈[0,1]), Δ_rand reproduced by the simulator.
- Metric boundary cases (e.g. DIR depth includes t=0; return time definition).
- Determinism: same seed → identical arrays.
- Result integrity: JSON schema, seeds count, part files ↔ condition registry.
- Invariants such as counterfactual payoffs agreeing with the realised payoff on the
  diagonal.
- Run per component from its folder: `python3 -m pytest -q tests` (~5–25 s each).

---

## 5. LaTeX with Tectonic

- Build command, from the study root: `tectonic -X compile latex/main.tex`
  (portable; no absolute path). It writes `latex/main.pdf`; remove generated
  `main.log` / `main.blg` / `main.aux` before committing (and `.gitignore` covers them).
- `main.tex` inputs relative paths (`\input{macros}`, `\input{tables/...}`,
  `\includegraphics{figures/...}`); Tectonic resolves them against the main file's folder.
- Standard preamble: `article` 10pt, `geometry` 1in, `booktabs`, `graphicx`, `amsmath`,
  `amsthm`, `natbib` (`plainnat`), `hyperref`, `microtype`. With Tectonic/XeTeX omit
  `inputenc[utf8]` (it is ignored and prints a warning).
- Compile check: zero Overfull boxes (rephrase the line; see LESSONS L-13) and no
  undefined citation/reference warnings.
- Number audit must be re-run **after** each recompile because check 3 reads the new PDF.
- Keep tables generated from JSON; set table widths with `\small` and plain `tabular`
  (`table-scroll` not needed in print).

---

## 6. Independent adversarial verification loop

1. Freeze a copy of the package in an isolated temp directory (do not edit the original).
2. Re-run: tests, number audit, Tectonic compile, and at least 5 representative conditions
   for **all saved seeds**; diff arrays (expect max abs difference 0.0) and compare the
   merged JSON hash.
3. Adversarial checks:
   - bibliography vs Crossref/arXiv API (authors, title, year, DOI/arXiv number);
   - index definitions at both benchmarks (direction, range);
   - prose definitions vs code (DIR, exception lists, counts);
   - privacy/internal-path scan of text, PDF text and ZIP entries;
   - ZIP byte-identity vs folder, `zipfile.testzip()`.
4. Get a third-party agent (not the author of the code) to score the package /10 and
   list fatal / major / minor defects.
5. Fix all of them, regenerate ZIP, re-run tests + audit + compile, then record each
   defect here in `LESSONS_LEARNED.md` and in `RESEARCH_INDEX.json`.

---

## 7. Privacy, path and package hygiene

```bash
# text files (skip binaries/caches)
grep -rnE "[/]workspace|[/]Users/|[/]home/|C:.{0,2}Users|@(gmail|naver)[.]com|010-[0-9]{4}-[0-9]{4}" \
  --exclude-dir=.git --exclude-dir=__pycache__ --exclude="*.pdf" --exclude="*.png" --exclude="*.zip" .
```

- Also extract PDF text (PyMuPDF) and every ZIP text entry and scan the same regex.
- ZIP: build with a single top-level prefix folder, sorted file list, excluding
  `__pycache__`, `.pytest_cache`, logs, internal verification drafts; verify all entry
  bytes equal the folder files, `testzip() is None`.
- Author credit is always `TechforHuman (@NewtechforLife)` · `Independent Researcher`.

---

## 8. Publishing a study on the static site (`docs/`)

1. Copy assets: `docs/assets/<slug>.pdf`, `docs/assets/<slug>_package.zip`,
   `docs/assets/figures/<prefix>-figN.png`.
2. Create `docs/papers/<slug>.html` from an existing paper page. Requirements checked by
   `docs/validate_site.py`:
   - English default (`<html lang="en">`, `<body class="lang-en">`) and a language toggle
     button with `data-lang-toggle`, `site.js` loaded;
   - **equal counts** of `t-ko`/`only-ko` and `t-en`/`only-en` classes;
   - Google Scholar Highwire meta tags (`citation_title`, `citation_author`,
     `citation_publication_date`, `citation_pdf_url` — absolute `https://` URL matching
     the PDF filename);
   - every internal link resolves, every `<img>` has alt, width and height;
   - no external resource loads (zero-cost rule).
3. Add a card to `docs/index.html` (`<li class="card">` in the card grid), stats and a
   verification-status row; update the nav and footer links on the other pages.
4. Add the page URL to `docs/sitemap.xml`; keep `docs/robots.txt` pointing at it.
5. Register the new page/PDF in `docs/validate_site.py` (`PAPERS`, assets, citation
   spot-checks, expected sitemap count) and run
   `python3 docs/validate_site.py --strict` → 0 errors, 0 warnings.
6. Sync `research/website/` with `docs/` if both exist (`diff -rq` must be empty).
7. Commit (`study(<slug>): ...` / `docs: ...`), push `main`, wait for the Pages build,
   then check the live hub, paper page, PDF and Korean toggle in a browser and save
   screenshots under `evidence/` (outside the public repo).

---

## 9. Platform gate

```bash
python3 platform/new_study.py --help
python3 platform/audit_repo.py      # runs: all studies tests, RESEARCH_INDEX schema,
                                    # docs validator --strict (0 errors/0 warnings),
                                    # privacy/path scan (text + PDF + ZIP) = 0 hits
```

Run it before every commit/push. Do not commit on FAIL.

---

## 10. Quick command card (S2 study)

```bash
cd studies/2026-12-multi-agent-collusion
python3 -m pytest -q tests/test_collusion.py     # 38 passed, ~5 s
python3 src/experiments.py --group algo --workers 4   # ~30–40 min all groups
python3 src/experiments.py --merge
python3 src/build_tables.py                       # 134 macros + 11 tables
python3 src/make_figures.py                       # 5 figures
tectonic -X compile latex/main.tex                # 17-page PDF
python3 src/check_numbers.py --json               # PASS, 0 mismatches
```
