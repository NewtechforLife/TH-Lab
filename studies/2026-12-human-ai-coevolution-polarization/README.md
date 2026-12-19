English | [한국어](README.ko.md)

# 2026-12 — Echoes that learn: bias amplification, polarization lock-in thresholds and intervention in human–AI co-evolution (Study 16)

**Research question (one sentence)**: When users' beliefs and an AI recommender co-evolve
in a feedback loop, what coupling gain makes the moderate consensus unstable, when does
engagement amplification amplify the bifurcation into a hysteresis-locked polarized state,
and how strong must diversity injection, exposure balancing, confidence decay and
echo-chamber blocking be — singly, combined, and at least cost — to break the lock-in?

- Author: TechforHuman (@NewtechforLife) · Independent Researcher
- Manuscript: `latex/main.pdf` (22 pages) · Korean summary: `manuscript_kr.md`
- Package: `human_ai_coevolution_polarization_package.zip`
- Status (2026-12-19): completed locally. One **third-party adversarial audit** was
  performed on 2026-12-19 (**8.5/10**: 0 critical, 1 major, 16 minor) and every finding is
  fixed (`audit_response.md`). **No further re-audit of the revised version and no human
  peer review have been performed**; the verification reported here is author-side
  independent-route numerical checking (11 groups, 2412 checks) plus two CPU simulations.

## 1. What the study is about

A recommender learns from the people it serves while those people learn from it. In a
symmetric two-camp mean field a user's alignment $m$ is pulled towards the camp's own
side by a confirmation-biased response $\beta(1-c)m$ plus the AI bias
$a=\nu_0m+(1-b)\nu_2m^3$, and pulled towards the centre by cross-cutting exposure
$\eta+e\chi$. The deterministic loop reduces to
$m=\tanh(c_0m+c_2m^3)$ with the linear loop gain
$c_0=\beta(1-c)+\delta(1-d)\nu_0-\eta-e\chi$ and the engagement gain
$c_2=\delta(1-d)(1-b)\nu_2$. The four interventions are diversity injection $d$,
exposure balancing $e$, confidence decay $c$ and echo-chamber blocking $b$. Every
bifurcation threshold in the paper is a closed form in these two gains (the KKT
cost–diversity optimum additionally uses the costs and slot counts), and every one is
checked by an independent numerical route and by two CPU simulations.

## 2. What the study delivers

| Result | Statement | Baseline value |
|---|---|---|
| Pitchfork line (Prop. 1) | moderate consensus stable iff $c_0<R_c=1$; susceptibility $1/(1-c_0)$; tricritical field law $m=(h/(1/3-c_2))^{1/3}$ | $c_0=0.94$, $c_2=0.72$; susceptibility 5.0 at $c_0=0.80$, 16.7 at the baseline |
| Tricritical point (Prop. 1) | supercritical for $c_2<1/3$, subcritical for $c_2>1/3$ | $(c_0,c_2)=(1,1/3)$ |
| Fold curve (Prop. 2) | locked-in state exists iff $c_0>c_0^{\rm sn}(c_2)$; parametric curve $c_0^{\rm sn}(x)$, $c_2^{\rm sn}(x)$ | $c_0^{\rm sn}(0.72)=0.8861$; window width 0.1139; $x_{\rm hi}=0.8346$, $x_{\rm lo}=0.4157$ |
| Escape (Prop. 3) | shock threshold $\Delta_{\rm esc}=x_{\rm hi}-x_{\rm lo}$; tipping field $h_{\rm tip}$ | $\Delta_{\rm esc}=0.4189$; $h_{\rm tip}=0.00923$ (jump of 90.4×) |
| Single levers (Prop. 4) | onset $d_{\rm on},e_{\rm on},c_{\rm on}$ (none for $b$); lock-in removal $d^\star,e^\star,c^\star,b^\star$ | $d^\star=0.0616$, $c^\star=0.1078$, $e^\star=0.1347$, $b^\star=0.1713$; onset 0.0741/0.1000/0.0667 at $c_0=1.04$ |
| Combined (Prop. 5) | remove lock-in iff $c_0(\theta)\le c_0^{\rm sn}(c_2(\theta))$; linear-lever line $\chi e+\beta c\ge c_0-c_0^{\rm sn}(c_2)$ | need 0.0539; 18 pairs straddling the boundary (36 mixes), all classified correctly |
| KKT mix (Prop. 6) | water-filling $\theta_i=1-(\lambda c_i/m_i)^{1/(m_i-1)}$, $dD^\star/dB=\lambda$ | $B=0.5$: $\theta=(0.3227,0.4930,0.7523,0.1921)$, $D^\star=3.3164$ vs 3.1499 equal (5.3% gain); $B=0.05$ drops $d$ and $b$ |
| Verification | 11 independent groups, 2412 checks, all pass | fold 4.0e-7, branch 4.2e-15, shock 1.4e-15, tipping 1.3e-6, KKT 2.0e-10, MC spot 1.25 SE |
| Simulation | 210 conditions × 30 seeds (161 mean-field, 49 agent-based) | locked-branch max deviation 0.0023 (A 0.0016, B 0.0023); neutral 0.0157 near threshold |

## 3. What decision this changes (rule 11)

- **Mechanism.** A human–AI feedback loop is a scalar recursion whose fixed points are
  determined by two gains: the linear loop gain $R=c_0$ and the engagement gain $c_2$.
  The pitchfork at $R_c=1$ is the onset of instability; the fold $c_0^{\rm sn}(c_2)$ is
  the boundary of the locked-in state, which survives below $R_c$ (hysteresis) and can be
  reached by a small steady asymmetry ($h_{\rm tip}$). Interventions act either on the
  loop gain (exposure balancing, confidence decay, partly diversity injection) or on the
  engagement gain (echo-chamber blocking, partly diversity injection), and their
  thresholds are the distances from the operating point to the pitchfork line and to the
  fold curve.
- **Who benefits.** Operators of recommenders and assistants who set ranking, diversity
  and friction policies; trust-and-safety and policy teams who need a quantitative
  sufficiency criterion for an intervention; auditors and regulators who want a
  model-based benchmark; and researchers who need a minimal baseline for richer models.
- **Design decisions that change (conditional on measured parameters).**
  1. Measure $c_0$ and $c_2$ from logged interactions; they decide whether the platform
     is below onset, in the bistable window or locked in.
  2. Calibrate an intervention to the fold, not to $R_c=1$: in the bistable window a
     loop gain below 1 still leaves the population polarised.
  3. Treat small persistent exposure asymmetries as hazards in the window: $h_{\rm tip}$
     can be one per cent of the alignment scale while the jump is ~90 times the asymmetry.
  4. Choose levers by mechanism: diversity injection (both gains) has the smallest
     threshold, echo-chamber blocking (engagement only) the largest and cannot remove
     lock-in above $R_c$; exposure balancing and confidence decay add on a straight line.
  5. Allocate a diversity budget by water-filling; at small budgets only the cheap
     high-slot levers should be active.
- **Limits of the claim.** Stylised symmetric two-camp mean field with scalar alignment
  and one-parameter interventions; no language model, field data, human subject or
  network structure; parameters assumed, not estimated. Both simulators implement the
  same model (independent code paths, not independent assumptions). One third-party
  adversarial audit was performed (8.5/10) and all its findings are fixed; there is no
  further re-audit of the revised version and no human peer review.

## 4. Artefacts

| Path | Role |
|---|---|
| `latex/main.pdf`, `latex/main.tex`, `latex/macros.tex`, `latex/tables/` | manuscript (22 pages, 10 generated tables, 6 figures); every number is a generated macro or a generated table |
| `latex/refs.bib` | 25 references (2 arXiv eprints, 23 DOI records), all matched to the primary record and all cited |
| `src/theory.py` | closed forms: branches, fold curve, escape, tipping field, intervention thresholds, KKT mixture |
| `src/env_meanfield.py` | environment A: stochastic mean-field trajectories and session diversity Monte Carlo |
| `src/env_abm.py` | environment B: agent-based two-camp population |
| `src/experiments.py` | condition registry (210 conditions), runner, `--check`, `--merge`, `--force`, per-part provenance |
| `src/verify_theory.py` | 11 independent verification groups (2412 checks) → `results/theory_verification.json` |
| `src/formula_claims.py` | 18 statement-level checks of the printed display formulas |
| `src/build_tables.py`, `src/check_numbers.py` | macro/table generation and the number audit |
| `src/verify_bib.py` | bibliography verifier against arXiv and Crossref |
| `src/make_figures.py`, `figures/`, `latex/figures/` | 6 figures (PNG) |
| `results/hac_results.json`, `results/parts/` | merged results (210 parts, each with code, condition and payload SHA-256) |
| `tests/` | 45 test functions (`pytest -q tests`: 45 passed) |
| `AUDIT_CHECKLIST.md` | release checklist with un-run items recorded explicitly |
| `independent_verification_report.md` | third-party adversarial audit report (2026-12-19, 8.5/10) |
| `audit_response.md` | point-by-point response to every audit finding and the fixes made |

The two CPU environments differ in code path, state representation, noise structure and
random streams but implement the same mathematical model: agreement between them is a
code check, not evidence about the modelling assumptions.

## 5. Validation status (as of 2026-12-19)

| Item | Status | Evidence |
|---|---|---|
| Core experiments | **measured** (CPU) | 210 conditions × 30 seeds (`results/hac_results.json`); 4.8M simulated sessions in the KKT sweep |
| Theory verification | **measured** | `python3 src/verify_theory.py` → 11/11 groups, 2412 checks |
| Unit tests | **measured** | `python3 -m pytest -q tests` → 45 passed |
| Number audit | **measured** | `python3 src/check_numbers.py --json` → PASS, 0 mismatches (106 macros, 10 tables, 18 formula claims, bibliography and part-provenance gates) |
| Deterministic replay | **measured** | `--force` run and merge reproduce every part; the merged JSON is byte-identical on re-merge, SHA-256 `6c43767dd0cf31664e4f16957bc187e8542ef420d8d5490d3641eb7df076c946` |
| Part provenance gate | **measured** | every part records code, condition and payload SHA-256; `--check` PASS; tamper tests in `tests/` |
| Bibliography | **measured** | 25 entries (2 arXiv, 23 DOI), 25 matched to the primary record, 25 cited |
| Third-party adversarial audit | **performed (2026-12-19)** | one independent adversarial agent, isolated copy: **8.5/10** (0 critical, 1 major, 16 minor); all fixed (`audit_response.md`); no further re-audit of the revised version |
| Human peer review | **not run** | — |
| Real LLM / field data / human subjects | **not run** | parameters are stylised |
| Lagged AI ($\gamma<1$) | **estimate** | neutral stability boundary proved for any $\gamma$, not simulated |
| Cost and slot parameters of the KKT model | **estimate** | illustrative, not estimated from a deployment |

## 6. Reproduce (from this folder)

```bash
python3 -m pytest -q tests
python3 src/verify_theory.py
python3 src/verify_bib.py
python3 src/experiments.py --check
python3 src/build_tables.py
python3 src/make_figures.py
tectonic -X compile latex/main.tex
python3 src/check_numbers.py --json
python3 src/build_package.py
```

A full re-run of the conditions (about two minutes on 4 CPU workers):

```bash
python3 src/experiments.py --force --workers 4
python3 src/experiments.py --merge
```

## 7. Known limitations

- Synthetic CPU model: scalar camp alignment, two fully connected symmetric camps, no
  language model, prompt, human rater, network structure or field data.
- The two environments share the mathematical model (independent code paths and streams,
  not independent assumptions); environment B uses a homogeneous population.
- Both simulations use an instant AI ($\gamma=1$); the lagged-AI statement covers only
  the neutral stability boundary.
- The stochastic environments have a small sign-consistent downward bias on the locked
  branch ($-2.4\times10^{-4}$ in A, $-6.5\times10^{-4}$ in B) and a positive noise floor
  in the neutral state (up to 0.0157 near the pitchfork line); bootstrap intervals from
  seed scatter under-cover for that reason, and the paper reports the bias, not the
  interval, as the deviation.
- The cost–diversity model assumes linear costs, saturating session diversity and
  independent levers; costs and slot counts are illustrative.
- One third-party adversarial audit was performed (2026-12-19, 8.5/10) and every finding is
  fixed; no further re-audit of the revised version and no human peer review have been
  performed.

## 8. AI use disclosure

This study was carried out under the author's direction with the assistance of an AI agent
(model formulation, implementation, experiments, analysis, figures, tables, drafting and
number verification). The author reviewed the results and limitations and takes full
responsibility for the content.
