English | [한국어](README.ko.md)

# TH-Lab

**A public, zero-cost research archive: reproducible VLA evaluation research, multi-agent algorithmic collusion, and reward hacking / Goodhart collapse.**

The first study tracks why the same model on the same LIBERO benchmark reports different success
rates from paper to paper, in three directions: the literature, the theory, and the design of a
controlled experiment. A second study simulates implicit collusion among independently learning
agents and tests alignment interventions against it. A third study derives closed-form Goodhart
collapse thresholds under proxy-reward optimisation and simulates four alignment defenses. The repository holds (1) the public website,
(2) each study's source code, data and paper sources side by side, and (3) a platform that turns
every study into reusable lessons and tools for the next one — whatever AI agent does the work.

- Live site: **<https://newtechforlife.github.io/TH-Lab-Pickle/>** (English by default; the `한국어` button in the header switches to Korean)
- Maintained by: TechforHuman (@NewtechforLife) · Independent Researcher
- Languages: English / Korean

---

## Repository layout

```
TH-Lab/
├── README.md                              # this file (English)
├── README.ko.md                           # Korean version
├── AGENTS.md                              # entry protocol for any AI agent (read first)
├── knowledge/                             # accumulating, agent-agnostic knowledge base
│   ├── RESEARCH_INDEX.json                # machine-readable index of all artefacts
│   ├── LESSONS_LEARNED.md                 # defects found and the rule that prevents each
│   └── METHODS_AND_TOOLS.md               # reusable simulation, stats, LaTeX/Tectonic, pytest recipes
├── platform/
│   ├── new_study.py                       # CLI: create studies/YYYY-MM-slug/ skeleton
│   └── audit_repo.py                      # pre-commit/push quality gate
├── tests/test_platform.py                 # tests of the platform and knowledge index
├── docs/                                  # GitHub Pages site root (main branch /docs)
│   ├── index.html                         # hub
│   ├── papers/                            # paper landing pages (with Scholar meta tags)
│   ├── kit/                               # experiment-kit page
│   ├── assets/                            # CSS, JS, PDFs, zip, figures
│   ├── robots.txt · sitemap.xml · 404.html
│   ├── validate_site.py                   # site self-check (no external dependencies)
│   └── README_DEPLOY.md                   # deploy, update and DOI procedure
└── studies/
    ├── 2026-12-vla-eval-control/          # Study 1 (YYYY-MM-slug)
    │   ├── README.md · README.ko.md
    │   ├── r1-libero-meta-regression/     # R1: literature audit + meta-regression
    │   ├── r3-chunk-latency/              # R3: theory + CPU simulation
    │   └── vla-controlled-repro-kit/      # controlled GPU reproducibility kit
    ├── 2026-12-multi-agent-collusion/     # Study 2: implicit collusion + alignment interventions
    │   ├── README.md · README.ko.md · manuscript_kr.md
    │   ├── src/ · tests/ · results/ · figures/ · latex/
    │   └── multi_agent_collusion_package.zip
    └── 2026-12-reward-hacking-goodhart/  # Study 3: reward hacking and Goodhart collapse
        ├── README.md · README.ko.md · manuscript_kr.md
        ├── src/ · tests/ · results/ · figures/ · latex/
        └── reward_hacking_package.zip
```

Each study folder under `studies/` is **self-contained**: its scripts, tests, results and paper
sources live inside that folder, and it does not import another study. (The kit README citing the
R1 paper is a document reference, not a code dependency.)

---

## Studies

### Study 1 — `2026-12-vla-eval-control` (VLA evaluation reproducibility)

| Strand | Folder | What it does | Public artefacts |
|---|---|---|---|
| **R1** | [`r1-libero-meta-regression/`](studies/2026-12-vla-eval-control/r1-libero-meta-regression/) | Identify 2,692 arXiv records → mechanically audit 488 four-suite tables (5,822 rows) → hand-code 72 papers → missingness, meta-regression, LMG decomposition | [32-page PDF](https://newtechforlife.github.io/TH-Lab-Pickle/assets/r1-libero-audit.pdf) · [landing page](https://newtechforlife.github.io/TH-Lab-Pickle/papers/r1-libero-audit.html) |
| **R3** | [`r3-chunk-latency/`](studies/2026-12-vla-eval-control/r3-chunk-latency/) | Derive closed-form starvation, staleness and boundary-jerk limits for chunked execution under inference latency, then check them on 1,053 cells × 20 seeds on CPU | [19-page PDF](https://newtechforlife.github.io/TH-Lab-Pickle/assets/r3-chunk-latency.pdf) · [landing page](https://newtechforlife.github.io/TH-Lab-Pickle/papers/r3-chunk-latency.html) |
| **Kit** | [`vla-controlled-repro-kit/`](studies/2026-12-vla-eval-control/vla-controlled-repro-kit/) | An 18-cell, 7,900-episode design that changes one protocol factor at a time on the same checkpoints, with Docker and CPU tests | [zip](https://newtechforlife.github.io/TH-Lab-Pickle/assets/vla_controlled_repro_kit.zip) · [guide](https://newtechforlife.github.io/TH-Lab-Pickle/kit/repro-kit.html) |

### Study 2 — `2026-12-multi-agent-collusion` (multi-agent algorithmic collusion)

| Study | Folder | What it does | Public artefacts |
|---|---|---|---|
| **S2** | [`2026-12-multi-agent-collusion/`](studies/2026-12-multi-agent-collusion/) | CPU-complete simulation of a repeated logit Bertrand oligopoly (N=2–4) and a shared-resource control game with Q-learning, UCB1, EXP3, regret matching and mixed architectures; 91 conditions × 30 seeds × 800,000 periods; consumer-surplus penalty, exploration floor, stochastic audits with fines, (α,γ) grid, deviation impulse response | [17-page PDF](https://newtechforlife.github.io/TH-Lab-Pickle/assets/multi-agent-collusion.pdf) · [landing page](https://newtechforlife.github.io/TH-Lab-Pickle/papers/multi-agent-collusion.html) · [ZIP](https://newtechforlife.github.io/TH-Lab-Pickle/assets/multi_agent_collusion_package.zip) |

### Study 3 — `2026-12-reward-hacking-goodhart` (reward hacking and Goodhart collapse)

| Study | Folder | What it does | Public artefacts |
|---|---|---|---|
| **S3** | [`2026-12-reward-hacking-goodhart/`](studies/2026-12-reward-hacking-goodhart/) | Closed-form Goodhart collapse thresholds in a hackable-channel Gaussian proxy model (peak 0.667 at t=0.500, collapse t*=2.00; CMDP asymptotic d_c=2.00 vs any-pressure d_nc=1.886) and four alignment defenses: KL regularisation, targeted/blanket pessimism, CMDP budget, periodic re-anchoring; 167 conditions × 30 seeds = 6.51M gradient steps, plus a 6×6 SafetyGrid CMDP (LP + primal–dual Q-learning) | [21-page PDF](https://newtechforlife.github.io/TH-Lab-Pickle/assets/reward-hacking-goodhart.pdf) · [landing page](https://newtechforlife.github.io/TH-Lab-Pickle/papers/reward-hacking-goodhart.html) · [ZIP](https://newtechforlife.github.io/TH-Lab-Pickle/assets/reward_hacking_package.zip) |

### Validation status (as of 2026-12-16)

**Measured**
- R1: 2,692 records identified, 1,933 full texts retrieved, 488 papers mechanically audited, 72 papers coded, regression re-run, 41 pytest tests
- R1, secondary: AI-agent blind recoding (20 papers) and full re-extraction of the 72 — *not a human second coder*
- R3: closed-form derivation + 1,053 cells × 20 seeds on CPU, 47 pytest tests, numeric audit with 0 mismatches
- Kit: 69/69 pytest tests on CPU; `--dry-run` and `--backend mock` pass end to end
- S2: 91 conditions (87 unique runs) × 30 seeds × 800,000 periods = 4.752 billion agent–period steps on CPU; 38 pytest tests; number audit 0 mismatches (134 macros, 11 tables, 17-page PDF); independent adversarial audit 8.0/10 with all six defects fixed; deterministic replay maximum absolute difference 0.0
- S3: closed-form theory + 167 conditions (165 unique runs) × 30 seeds = 6.51 million gradient steps on CPU and a 6×6 SafetyGrid CMDP; 51 pytest tests; number audit 0 mismatches (278 macros, 13 tables, 21-page PDF); Tectonic compile with 0 missing characters; independent adversarial audit 7.5/10 (0 fatal, 4 major, 7 minor — all fixed); deterministic replay maximum absolute difference 0.0, merged JSON SHA-256 `1073db94…d8067aa3`

**Not run (design only)**
- R1 **human double-coding Cohen's κ** — no second human coder. AI recoding is a minimum check, not a human κ
- R3 **learned policies and a physics simulator** — the plant is an analytic PD loop; no VLA checkpoint or MuJoCo LIBERO was used
- Kit **Docker build and GPU measurements** — no GPU in this environment. 46.8 GPU-hours is a cost-model estimate, not a measurement
- S2 **LLM pricing agents and full-history N≥3 state** — tabular and bandit learners only (no LLM API was called); N≥3 uses a compressed K² state
- S3 **LLM agents, human reward models, field data** — synthetic environments with linear-Gaussian policy-gradient and tabular learners only; the CMDP d=0.1 row did not converge and is reported as an unconverged, infeasible iterate (hackable norm 0.171 vs budget 0.100)

> These categories match the "validation status" table on the site hub. The rule behind them:
> **never put what was run and what was only designed in the same sentence.**

---

## Research platform (agent-agnostic, self-reinforcing)

Any AI agent — Claude, Codex, Gemini, Cursor, Pickle or a plain script — starts from the same
protocol, and every finished study writes back into the shared knowledge base:

| Path | Role |
|---|---|
| `AGENTS.md` | entry protocol: read the index and lessons before starting, ten execution rules, mandatory write-back after finishing |
| `knowledge/RESEARCH_INDEX.json` | machine-readable index of R1, R3, Kit, S2 and S3: question, key numbers, limitations, validation status, open gaps |
| `knowledge/LESSONS_LEARNED.md` | 20 real defects found in R1/R3/S2/S3 and the defence rule for each (one-step Euler integrator illusion, median/EPV trap, macro + digit gluing, arXiv co-author omission, control-game welfare-index direction, non-zero Δ_rand, asymptotic vs any-pressure threshold, macro context, figure-caption zero crossings, constraint-violation reporting, ...) |
| `knowledge/METHODS_AND_TOOLS.md` | reusable simulation, statistics, JSON→LaTeX→PDF number-audit, Tectonic, pytest, independent-verification and site-publishing recipes |
| `platform/new_study.py` | CLI: creates `studies/YYYY-MM-slug/` with README.md, README.ko.md, tests/, src/check_numbers.py, AUDIT_CHECKLIST.md |
| `platform/audit_repo.py` | quality gate before commit/push: all study tests, RESEARCH_INDEX schema, `docs/validate_site.py --strict`, privacy/path scan of text + PDF + ZIP |
| `tests/test_platform.py` | tests of the platform tools and the knowledge index |

```bash
python3 platform/new_study.py --slug my-study --title "Short title" --question "...?"
python3 platform/audit_repo.py      # must print AUDIT PASS
```

Loop: read `knowledge/` → run a study → fix defects → add ≥1 lesson to `LESSONS_LEARNED.md` and
update `RESEARCH_INDEX.json` → `audit_repo.py` PASS → commit/push.

---

## Repository rules (all contributors and agents)

### 1. No personal information, no internal paths

This is a public repository. Before committing, run the check below and keep it at **0 hits**.

```bash
# real names, personal email, phone numbers, local absolute paths
grep -rn -E "[/]workspace|[/]Users|[/]home|C:.{0,2}Users|@(gmail|naver)[.]com|010-[0-9]{4}-[0-9]{4}" .
```

- No real names, personal email addresses, phone numbers, home addresses or local absolute paths.
- Author attribution is always `TechforHuman (@NewtechforLife)` · `Independent Researcher`.
- No secrets (tokens, cookies, passwords) and no third-party full text (PDFs of others' papers);
  link to them instead.

### 2. Adding a new study

1. **Create the folder** — `python3 platform/new_study.py --slug <slug> --title "<title>" --question "<question>"` creates `studies/<YYYY-MM-slug>/` with the standard skeleton (`README.md`, `README.ko.md`, `tests/`, `src/check_numbers.py`, `AUDIT_CHECKLIST.md`)
2. **`studies/<...>/README.md` required items** (English; `README.ko.md` mirrors it in Korean)
   - the research question in one sentence
   - the list of artefacts (paper PDF, data, code) and each file's role
   - a **validation status table** that separates run / not run (design only) / estimate
   - reproduction commands that work from that folder, with expected runtime
   - known limitations
3. **Code conventions**
   - sub-structure of `src/` (or `scripts/`), `tests/`, `results/`, `paper/`
   - results must be **regenerable** by a script, and the result JSON/CSV are committed with it
   - do not commit `__pycache__`, `.pytest_cache` or LaTeX auxiliary files (see `.gitignore`)
   - where possible leave tests that run with `pytest` on CPU without heavy dependencies
4. **Add a card to the site**
   - add one `<li class="card">` to the `<ul class="card-grid">` in the `#axes` section of
     `docs/index.html` (`card-tag`, `h3`, `p`, `card-link` — copy an existing card and replace the text)
   - for a paper, create `docs/papers/<slug>.html` with the four Scholar meta tags
     (`citation_title`, `citation_author`, `citation_publication_date`, `citation_pdf_url` — **absolute https URLs**)
   - add the URL to `docs/sitemap.xml` and keep the Sitemap line in `docs/robots.txt`
   - **add Korean and English sentences as a pair** (`t-ko`/`t-en` counts must be equal for the validator to pass)
5. **Validate, then commit**

   ```bash
   python3 docs/validate_site.py --strict     # broken links, meta tags, KO/EN balance, external loads
   python3 platform/audit_repo.py             # study tests + index schema + site + privacy/path scan
   git add -A && git commit -m "study(<slug>): add <short title>"
   git push
   ```

   Also append at least one lesson to `knowledge/LESSONS_LEARNED.md` and update `knowledge/RESEARCH_INDEX.json` (see `AGENTS.md` §2).

   Pages serves `/docs` on `main` as is. There is no build step; changes appear in 1–2 minutes.

### 3. Commit messages

Use `study(<slug>): ...`, `docs: ...` or `site: ...` so each commit says what went where.

### 4. Sources and evidence grades

Every number carries a grade: `[A]` verified directly in a primary source or repository, `[B]` as
stated in official documentation, `[해석]` (interpretation) inferred, `미확인` (unverified)
unconfirmable. **Never present an estimate as a measurement.**

---

## License

Unless a `LICENSE` file says otherwise, all rights are reserved by the author (© TechforHuman).
If a public licence is chosen later (for example CC BY 4.0 for text, MIT for code), it will be
added here together with a `LICENSE` file.
