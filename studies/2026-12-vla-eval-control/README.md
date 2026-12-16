English | [한국어](README.ko.md)

# 2026-12 — VLA evaluation reproducibility: audit, theory, controlled experiment

**Three strands bound by one question**: *what makes LIBERO success rates differ from paper to
paper for the same checkpoint on the same benchmark, and how large is that difference?*

| Strand | Folder | Method | Status |
|---|---|---|---|
| **R1** literature audit | [`r1-libero-meta-regression/`](r1-libero-meta-regression/) | PRISMA-style identification (2,692 records) → hand-coding of 72 papers → missingness diagnostics, meta-regression, LMG decomposition | Measured (no human double coding) |
| **R3** theory and simulation | [`r3-chunk-latency/`](r3-chunk-latency/) | Closed-form limit derivation + 1,053 cells × 20 seeds on CPU | Measured (no learned policy or physics engine) |
| **Kit** controlled-experiment design | [`vla-controlled-repro-kit/`](vla-controlled-repro-kit/) | 18 cells (7,900 episodes), paired design changing one factor at a time, Docker + CPU tests | CPU verification complete / GPU not run |

Paper PDFs: [R1, 32 pages](https://newtechforlife.github.io/TH-Lab-Pickle/assets/r1-libero-audit.pdf) ·
[R3, 19 pages](https://newtechforlife.github.io/TH-Lab-Pickle/assets/r3-chunk-latency.pdf)

---

## R1 — `r1-libero-meta-regression/`

This study audits the **reporting practice** of arXiv papers that report LIBERO results, and uses a
meta-regression to decompose whether protocol factors or model factors better explain the variation
in success rates.

Main artefacts:

| File | Contents |
|---|---|
| `paper/main.pdf` · `paper/main.tex` | the paper (NeurIPS D&B style), including table and figure sources |
| `vla_60plus_extraction.csv` | raw coding sheet for the 72 papers (Appendix A) |
| `meta_regression_results.json` · `.out` | full output of regression, variance decomposition and sensitivity analyses |
| `prisma_protocol_and_screening.md` | query strings, counts per stage, eligibility, exclusions |
| `sources/prisma_final.json` · `sources/reextraction_changelog.md` | final PRISMA counts, cell-level re-extraction changelog |
| `blind_recoding_report.md` · `blind_recoding_results.json` | AI blind recoding (20 papers): agreement, κ, causes of disagreement |
| `coding.jsonl` · `coding2.jsonl` | first- and second-pass blind coding records |
| `scripts/` | search, identification, eligibility, evidence extraction, coding-sheet build, regression, PRISMA, blind comparison |
| `tests/test_meta_regression.py` | 41 unit tests for the analysis scripts |

Reproduction:

```bash
cd studies/2026-12-vla-eval-control/r1-libero-meta-regression
python3 -m pytest tests -q                     # analysis unit tests
python3 scripts/meta_regression.py             # regenerate regression and LMG decomposition
python3 scripts/prisma_flow.py                 # verify final PRISMA counts
python3 scripts/blind_compare.py               # recompute blind-recoding agreement
```

The steps that need the network (`arxiv_search.py`, `fetch_fulltext.py`) call the arXiv API, so their
output can change over time. The committed JSON is the artefact as of that date.

---

## R3 — `r3-chunk-latency/`

This study derives closed-form limits on **starvation, staleness and boundary jerk** when chunked
action execution runs under inference latency, and checks the theory against measurement in a CPU
simulation.

| File | Contents |
|---|---|
| `paper/main.pdf` · `paper/main.tex` | the paper, including LaTeX tables and macros |
| `src/` | theory (`theory.py`), simulator (`sim_core.py`), robot arm (`arm_dynamics.py`), experiment, figure and table generation, numeric audit |
| `tests/` | 47 tests (theory and simulation consistency) |
| `results/r3_results.json` · `.csv` · `params.json` · `macro_claims.json` | the 1,053-cell × 20-seed results and the paper-number cross-check table |
| `literature_params.csv` | latency and chunk parameters confirmed in the literature |
| `manuscript_r3.md` | Markdown version of the manuscript |

Reproduction (about 160 s on a single core):

```bash
cd studies/2026-12-vla-eval-control/r3-chunk-latency
python3 src/run_experiments.py      # 1,053 cells
python3 src/make_figures.py         # figure PDFs + PNGs
python3 src/build_tables.py         # LaTeX tables + macros
python3 -m pytest tests -q          # 47 tests
python3 src/check_numbers.py        # audit paper numbers (exit 0 when mismatches = 0)
```

---

## Kit — `vla-controlled-repro-kit/`

A design that holds the same checkpoints (π0.5, OpenVLA-OFT, SmolVLA) and **changes exactly one
protocol factor** at a time, to measure separately how many percentage points the success rate moves
for each. 18 cells / 7,900 episodes / about 46.8 GPU-hours (estimated).

- `configs/experiment_matrix.yaml` — cell definitions (one factor changed from baseline S00 at a time)
- `src/reprokit/` — matrix loader, runner, statistics, card generation, fingerprinting
- `src/eval_libero_controlled.py`, `src/analyze_causal_effects.py` — one-command run and analysis
- `tests/` — 69 tests on CPU
- `Dockerfile`, `docker-compose.yml`, `Makefile` — GPU server runtime
- `schema/` — episode log schema, Reproducibility Card v1.1
- `MANIFEST.json` — SHA-256 of the 31 files in the distribution zip
- `vla_controlled_repro_kit.zip` — the same package the site offers for download

```bash
cd studies/2026-12-vla-eval-control/vla-controlled-repro-kit
python3 -m pytest -q tests                    # 69 tests on CPU
python3 src/eval_libero_controlled.py --grid core --dry-run
python3 src/eval_libero_controlled.py --grid smoke --backend mock --out runs/smoke
```

⚠️ **The Docker build and the GPU measurements have not been done.** The 46.8 GPU-hours is a
cost-model estimate, not a measurement, and the evaluation path in `src/` does not run without real
checkpoints and MuJoCo LIBERO. `tests/test_package_zip.py` checks that `MANIFEST.json` matches the
zip contents.

---

## What is not in this folder

- Third-party paper full texts and repository originals: not committed, because redistributing them
  raises licence problems. `sources/` holds only artefacts we produced (PRISMA counts, changelogs).
- Large raw search results for the coding sheet (`search_all.json` and similar): regenerate them with
  the scripts when needed.
