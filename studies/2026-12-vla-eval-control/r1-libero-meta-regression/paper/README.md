# LaTeX package — VLA benchmark reporting audit (R2)

NeurIPS Datasets & Benchmarks style submission built from the R2 results in the
parent folder (`../manuscript_draft.md`, `../meta_regression_results.json`,
`../vla_60plus_extraction.csv`, `../prisma_protocol_and_screening.md`).

## What is here

| File | What it is |
|---|---|
| `main.tex` | English manuscript: abstract, 7 sections, reproducibility statement, Appendices A–C || `references.bib` | 85 entries, every one generated from the arXiv API (title, authors, year, arXiv ID) |
| `figures/fig1_prisma_flow.{pdf,png}` | PRISMA 2020 flow (2,692 → 1,933 → 695 → 488 → 87 → 72) |
| `figures/fig2_missingness.{pdf,png}` | Item-level missingness, 72 papers (19 items) |
| `figures/fig3_citation_audit.{pdf,png}` | Provenance audit: match rate + distinct value sets per model |
| `figures/fig4_meta_regression.{pdf,png}` | LMG R² decomposition R1 vs R2, M5 forest plot |
| `tables/tab_missingness.tex` | Table 2, generated from the JSON results |
| `tables/tab_appendix_a.tex` | Table 9 (72 papers), generated from the coding CSV |
| `../sources/reextraction_changelog.md` | 68 corrected cells with before/after values and the source table or sentence (input to Appendix A) |
| `tables/tab_blind_recode.tex` | Table 8 (blind-recode agreement), generated from `../blind_recoding_results.json` |
| `tests/test_meta_regression.py` | 41 pytest tests of the analysis script (not needed to compile) |
| `make_figures.py` | Regenerates all four figures (PDF + 300 dpi PNG) |
| `build_references.py` | Regenerates `references.bib` from the arXiv API |
| `build_tables.py` | Regenerates the two data tables |
| `validate.py` | Brace/math/environment, `\ref`/`\cite` and number-consistency checks (215 quoted values, logit/three-level/subset and year-rule sensitivity blocks included) |
| `main.pdf` | Compiled copy (25 pages) |

## Compile

```bash
latexmk -pdf main.tex          # or: pdflatex main && bibtex main && pdflatex main && pdflatex main
```

Verified with Tectonic 0.17 (XeTeX engine) at 25 pages, no undefined
references, no missing citations. The source uses only standard packages
(`booktabs`, `graphicx`, `amsmath`, `natbib`, `hyperref`, `longtable`,
`pdflscape`, `caption`, `geometry`, `array`) and only ASCII characters, so
pdfLaTeX in Overleaf compiles it without any font or encoding setup.

### Overleaf

1. Upload `main.tex`, `references.bib`, `figures/`, `tables/` (keep the folder
   names) or upload `vla_audit_latex_overleaf.zip` via *New Project → Upload*.
2. Set the compiler to **pdfLaTeX** and the main document to `main.tex`.
3. The bibliography is `plainnat`; on Overleaf press *Recompile* twice on the
   first build so the references resolve.

### Switching to the official NeurIPS style

The manuscript is set in `article` with 1.5 inch margins to look like the D&B
track. To submit, drop `neurips_2025.sty` into this folder and replace the
preamble block:

```latex
\documentclass{article}
\usepackage[datasets]{neurips_2025}   % official style file
% keep: booktabs, graphicx, amsmath, longtable, pdflscape, array, caption, natbib, hyperref
```

Delete the manual `geometry`, `\title`, `\author` and `\date` block and use the
style's `\author{Anonymous Author(s)}` + `\maketitle`; everything else
(sections, tables, figures, appendices) stays as it is.

## Regenerate the data-dependent parts

```bash
python3 make_figures.py         # figures/*.pdf + 300 dpi PNG, from ../meta_regression_results.json
python3 build_references.py     # references.bib (arXiv API; cached in .cache/)
python3 build_tables.py         # tables/*.tex from the JSON results, the blind recode and the coding CSV
python3 validate.py             # 215 number checks + 28 blind-recode numbers + structure + cross-references
python3 -m pytest ../tests -q   # 41 tests of the analysis script the numbers come from
```

`make_figures.py` reads every number from `../meta_regression_results.json`, and
`build_tables.py` reads the coding sheet and the R1 baseline directly, so a
regenerated figure or table cannot drift from the analysis output.

## Checks run on this copy

* `tectonic -X compile main.tex`: 0 errors, 0 undefined references, 0 missing
  citations, 9 overfull boxes of at most 15.9 pt. One table (sensitivity, Table 7)
  was 136.8 pt too wide in earlier copies; it is now set through `\resizebox` and
  fits the text block.
* `validate.py`: all structure, `\ref`/`\cite`, figure, number (215) and blind-recode
  number (28) checks pass; the appendix table was re-derived cell by cell from
  `../vla_60plus_extraction.csv` (72 rows × 13 value columns), and the blind-recode
  numbers are re-read from `../blind_recoding_results.json` and checked against the
  sample and coding records.
* `python3 -m pytest ../tests -q`: 41 tests pass, including byte-identical
  re-execution of the analysis script.
* Figures inspected as 300 dpi PNGs for overlapping or clipped text.

## Number conventions

* Outcome and effects are in percentage points (pp).
* "Average" in Appendix A is the average printed by the paper; the regression
  outcome is the arithmetic mean of the four suites (`avg4_computed` in the CSV).
* Missingness is "not stated"; an explicit statement that a feature was not used
  counts as reported.
* R1 = the earlier 32-paper iteration (22 complete cases), R2 = this 72-paper
  iteration (60 complete cases after the 2026-12-16 full re-extraction; it was 58
  before). Publication time is the latest arXiv version's year-month (`pub`);
  `pub_v1` keeps the first-version date so that the year-rule sensitivity can be
  recomputed (protocol block 0.235 vs 0.219, model 0.155 vs 0.158).
