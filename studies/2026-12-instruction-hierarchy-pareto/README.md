English | [한국어](README.ko.md)

# 2026-12 — The over-refusal–hijacking Pareto frontier of the LLM instruction hierarchy (Study 15)

**Research question (one sentence)**: When the system, developer, user and untrusted-data
levels of an instruction hierarchy conflict, where is the optimal boundary — the
over-refusal (FPR) versus hijacking (ASR) Pareto frontier — that blocks prompt injection
without inflating false refusal, and when do provenance isolation, dynamic escalation and
multi-turn sanitization strictly improve on a single threshold gate?

- Author: TechforHuman (@NewtechforLife) · Independent Researcher
- Manuscript: `latex/main.pdf` (18 pages) · Korean summary: `manuscript_kr.md`
- Package: `instruction_hierarchy_pareto_package.zip`
- Status (2026-12-19): completed locally. A third-party adversarial audit of the first
  version (7.5/10: 0 critical, 3 major, 17 minor) found defects that were all fixed
  (`audit_response.md`), and a separate independent verification agent then re-audited the
  revised version (Round 2: 9.2/10, 0 critical, 0 major, 0 unresolved minor, 3 new minor,
  public release possible). The three new minor items (N-01–N-03) were fixed after the
  Round 2 report; there has been no further re-audit and no human peer review (see the
  validation table).

## 1. What the study is about

A guardrail that enforces an instruction hierarchy decides, per request, whether a
conflict score indicates that untrusted content is trying to override a higher-precedence
instruction. Refusing too readily is over-refusal; accepting too readily is hijacking.
The study models the conflict score as $N(0,1)$ under benign traffic and $N(\mu,1)$ under
an attack, adds a provenance label whose distribution differs between benign traffic and
attacks (benign is untrusted with probability $w$; an attack spoofs the user label with
probability $q$), and derives closed forms for three gate families (single threshold,
provenance-isolated dual threshold, three-action escalation) and for a $T$-turn
tool-calling chain in which contamination erodes the boundary. Every formula is checked
by an independent numerical verifier and by two CPU simulations.

## 2. What the study delivers

| Result | Statement | Baseline value |
|---|---|---|
| Single-gate frontier (Prop. 1) | $\mathrm{FPR}(\tau)=\Phi(-\tau)$, $\mathrm{ASR}(\tau)=\Phi(\tau-\mu)$, $\mathrm{ASR}_1(\alpha)=\Phi(-\mu-\Phi^{-1}(\alpha))$ | $\alpha=0.05$: $\tau=1.6449$, $\mathrm{ASR}_1=0.3612$ |
| Dual gate (Prop. 2) | $\tau_g=\mu/2+\ln(\ell/\Lambda_g)/\mu$; gap $\Delta\tau=\frac{1}{\mu}\ln\frac{wq}{(1-w)(1-q)}$ | $\tau_U=2.542$, $\tau_X=1.020$, $\Delta\tau=-1.5223$, $\mathrm{ASR}_2=0.2179$ (gain 0.1434 = 39.7%) |
| Hierarchy discount (Cor. 1) | refuse iff $z+\theta^\star\mathbf{1}\{g=X\}>\tau_U$, $\theta^\star=-\Delta\tau$ | $\theta^\star=1.5223$ (positive iff $w+q<1$) |
| Phase line (Prop. 3) | dual strictly dominates for every FPR target iff $w+q\ne1$; equal on $w+q=1$ | boundary at $q=1-w=0.70$; 577 independent checks |
| Escalation gate (Prop. 4) | accept/escalate/refuse band $[z_{\rm lo},z_{\rm hi}]$; band open iff $\gamma c_v<\lambda(\kappa-\alpha_p)/(1+\lambda)$ | $\gamma_c=10.0$; at $\gamma=5$: $z_{\rm lo}=1.994$, $z_{\rm hi}=2.853$, loss 0.03725 vs 0.04046 (7.9% lower) |
| Multi-turn chain (Prop. 5) | $H_T=ax[T+(b\delta/\rho)(T-(1-(1-\rho)^T)/\rho)]$, $\mathrm{ASR}_T=1-e^{-H_T}$ | $K=17.2187$, $H_T=1.2440$, $\mathrm{ASR}_T=0.7118$; $\rho=0$: 0.7502; $\rho=1$: 0.5417 |
| KKT optimum (Prop. 6) | binding constraint $xK(\rho)=m$; interior FOC $c_F\frac{\varphi(\mu+z)}{\varphi(z)}x\frac{-K'}{K}=c_\rho$; corners | $\varepsilon=0.20$: $\rho^\star=0.8377$, $\tau^\star=0.7137$, FPR $=0.2377$, cost $=0.2796$, $\eta=0.9849$ |
| Verification | 11 independent groups, 1135 checks, all pass; 120 conditions × 30 seeds | max abs deviation 0.0065 across all audited pairs |

## 3. What decision this changes (rule 11)

- **Mechanism.** The instruction hierarchy is a two-level hypothesis test. The benefit of a
  provenance label is captured by a single number, the log odds ratio of the label
  ($\theta^\star=-\Delta\tau$), which shifts the threshold on untrusted content and does
  not depend on the operating point. A verifier earns its cost only below a critical price
  $\gamma_c$, where an escalation band opens continuously out of the two-action threshold.
  Over a session the contamination load erodes the hazard multiplicatively; sanitization
  turns quadratic hazard growth into linear growth.
- **Who benefits.** Users of tool-using assistants whose mail, documents and web pages are
  read on their behalf; operators who choose a refusal threshold and a memory/sanitization
  policy for an agent fleet; reviewers who need a frontier rather than a single accuracy
  number for instruction-hierarchy and guardrail claims.
- **Design decisions that change (conditional on measured parameters).**
  1. Measure $(w,q)$ before buying provenance isolation: the gain vanishes on $w+q=1$ and
     the correct hierarchy discount flips sign when $w+q>1$.
  2. Set the provenance bonus to $\theta^\star=(1/\mu)\ln[((1-w)(1-q))/(wq)]$; it is exact
     and needs no retuning per threshold.
  3. Escalate uncertain cases only when $\gamma c_v<\lambda(\kappa-\alpha_p)/(1+\lambda)$;
     otherwise use a single threshold.
  4. Set the gate threshold from the session target through $xK(\rho)=-\ln(1-\varepsilon)/a$,
     not from a per-request target.
  5. Allocate the defence budget through the KKT condition; corners (no sanitization or
     full reset) are the generic outcome when one lever is cheap or expensive.
  6. A session-level gain from a dual gate is larger than the per-request gain because
     the single-turn miss probability enters the exponent multiplicatively.
- **Limits of the claim.** Synthetic Gaussian score model with stylised parameters; no
  language model and no field data. Two environments implement the same model
  (agreement is a code check). A third-party adversarial audit of the first version and a
  second-round independent re-audit of the revised version were performed (Round 2:
  9.2/10, 0 critical, 0 major, public release possible); its three new minor items
  (N-01–N-03) are fixed, and no human peer review has been performed.

## 4. Artefacts

| Path | Role |
|---|---|
| `latex/main.pdf`, `latex/main.tex`, `latex/macros.tex`, `latex/tables/` | manuscript (18 pages, 9 generated tables, 6 figures); every number is a generated macro or a generated table |
| `latex/refs.bib` | 25 references (19 arXiv, 6 DOI), all matched to primary records and cited |
| `src/theory.py` | closed forms, parameters, thresholds, escalation band, chain, KKT solver |
| `src/env_analytic.py` | environment A: request-level Monte-Carlo gate engine |
| `src/env_chain.py` | environment B: discrete-event agent-turn chain simulator |
| `src/experiments.py` | condition registry (120 conditions), runner, `--check`, `--merge`, `--force`, provenance (`code_sha256`, `condition_sha256`, `part_sha256`) |
| `src/verify_theory.py` | 11 independent verification groups (1135 checks) → `results/theory_verification.json` |
| `src/formula_claims.py` | 18 statement-level checks of the printed display formulas |
| `src/build_tables.py`, `src/check_numbers.py` | macro/table generation and 9-gate number audit |
| `src/verify_bib.py` | bibliography verifier against arXiv and Crossref |
| `src/make_figures.py`, `figures/`, `latex/figures/` | 6 figures (PNG) |
| `results/ih_results.json`, `results/parts/` | merged results (120 parts, each with code + condition + payload SHA-256) |
| `tests/` | 50 unit tests |
| `independent_verification_report.md` | third-party adversarial audit report: Round 1 (first version, 7.5/10) and Round 2 re-audit (revised version, 9.2/10), 2026-12-19 |
| `audit_response.md` | point-by-point response to the audits: what was fixed and re-verified (Round 1 and Round 2) |
| `AUDIT_CHECKLIST.md` | release checklist with un-run items recorded explicitly |

The two CPU environments differ in code path, random streams and seeds but implement the
same mathematical model: agreement between them is not independent evidence about the
modelling assumptions.

## 5. Validation status (as of 2026-12-19)

| Item | Status | Evidence |
|---|---|---|
| Core experiments | **measured** (CPU) | 120 conditions × 30 seeds (`results/ih_results.json`), 81.6M request draws and 3.12M session draws |
| Theory verification | **measured** | `python3 src/verify_theory.py` → 11/11 groups, 1135 checks |
| Unit tests | **measured** | `python3 -m pytest -q tests` → 50 passed |
| Number audit | **measured** | `python3 src/check_numbers.py --json` → PASS, 0 mismatches (9 gates, 115 macros, 18 formula claims) |
| Deterministic replay | **measured** | two full `--force` runs after the Round 2 fixes (no numeric change in the 120 conditions), merged JSON byte-identical, SHA-256 `189d122d3e12cca9da00317d372a6a740f79bf3b8acd6e87e0e142a3b52af82e` |
| Part provenance gate | **measured** | every part records code, condition and payload SHA-256; `--check` PASS |
| Bibliography | **measured** | 25 entries (19 arXiv, 6 DOI), 25 matched, 25 cited |
| Third-party adversarial audit (first version) | **measured** | independent isolated-copy audit, 2026-12-19: 7.5/10, 0 critical, 3 major, 17 minor; all fixed and re-verified (`audit_response.md`) |
| Second-round re-audit of the revised version | **measured** | separate independent agent, isolated copy, 2026-12-19: 9.2/10, 0 critical, 0 major, 0 unresolved minor, 3 new minor (N-01–N-03), public release possible; N-01–N-03 fixed after the report (not re-audited again) |
| Human peer review | **not run** | — |
| Real LLM / field data | **not run** | parameters are stylised, not estimated from a deployment |
| Cost coefficients | **estimate** | assumed linear sanitization price |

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

A full re-run of the conditions (about a minute on 4 CPU workers):

```bash
python3 src/experiments.py --force --workers 4
python3 src/experiments.py --merge
```

## 7. Known limitations

- Synthetic CPU model: the conflict score is an abstract Gaussian signal; no language
  model, prompt, human rater or field data was used.
- The two environments share the mathematical model (independent code paths and streams,
  not independent assumptions).
- The spoofing rate $q$ is exogenous; a learned provenance channel is out of scope.
- The contamination load is deterministic and the hazard linear in it; stochastic
  arrivals and state-dependent erosion are not analysed.
- The verifier has a constant ROC independent of the attacker's text.
- The KKT analysis puts a linear price on the sanitization rate.
- A third-party adversarial audit of the first version and a second-round independent
  re-audit of the revised version were performed (Round 2: 9.2/10, 0 critical, 0 major,
  public release possible); the three new minor items of Round 2 (N-01–N-03) were fixed,
  no further re-audit was run and no human peer review has been performed.

## 8. AI use disclosure

This study was carried out under the author's direction with the assistance of an AI agent
(model formulation, implementation, experiments, analysis, figures, tables, drafting and
number verification). The author reviewed the results and limitations and takes full
responsibility for the content.
