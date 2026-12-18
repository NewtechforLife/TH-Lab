English | [한국어](README.ko.md)

# 2026-12 — The rubber stamp has a tipping point: closed-form collapse dynamics of alert fatigue and automation bias in human-in-the-loop safety

**Research question (one sentence)**: When does human approval of AI alerts collapse into
rubber-stamping, and what alert-rate, reliability and uncertainty-band rules keep the human
gate worth its cost?

- Author: TechforHuman (@NewtechforLife) · Independent Researcher
- Study folder: `studies/2026-12-hitl-fatigue-automation-bias/`
- Status: local, complete, measured by two CPU environments; **no field or clinical data, no
  human peer review**; one third-party adversarial audit has been run on the previous version and
  its defects are fixed here, but the corrected version has not been re-audited (see the
  validation table)
- Paper: `latex/main.pdf` (19 pages) · Package: `hitl_fatigue_package.zip`

## What is inside

| Path | Role |
|---|---|
| `latex/main.pdf`, `latex/main.tex` | the manuscript (English): Lemma 1, Propositions 1–9, Corollary 1, appendix proofs, 13 tables, 6 figures |
| `latex/macros.tex`, `latex/tables/` | 107 macros and 12 generated tables, emitted from the results JSON / `theory.py` |
| `src/theory.py` | the closed-form model |
| `src/env_vigilance.py` | Environment 1: continuous-time vigilance / automation-bias / fatigue dynamics |
| `src/env_stream.py` | Environment 2: discrete-event multi-task escalation stream |
| `src/experiments.py` | 122 conditions (81 + 41), one resumable part JSON each, deterministic merge |
| `src/verify_theory.py` | independent numerical verifier, 12 groups / 138 checks |
| `src/build_tables.py`, `src/check_numbers.py`, `src/formula_claims.py` | number pipeline and audit (regeneration, claims, PDF text, prose numbers, formula claims) |
| `src/make_figures.py` | the six figures |
| `src/verify_bib.py` | bibliography checked against the arXiv API and Crossref (26/26: 10 arXiv, 16 DOI) |
| `src/build_package.py` | rebuilds the ZIP byte-identically |
| `tests/` | 32 pytest tests |
| `results/` | merged results, 122 parts, verifier and bibliography records |
| `manuscript_kr.md` | Korean summary of the paper |

## The results in three lines

1. **The human gate has a fold.** With verification quality `v(x,λ)=x/(x+λT)` the cost rate
   `C(x)` is strictly concave (`d²C/dx² = −2λS(λT)²/(x+λT)³ < 0`), so the approver either
   verifies everything or rubber-stamps everything; the corners switch at
   `λ_c = ((1−p)F−c)/((c+pD)T)` and for `λ < λ_c` the best-response dynamics is bistable with
   the tipping point `x_tip = λ/λ_c`. At the baseline screen (`f₀=0.15`, `λ₀=34.72/h`,
   `p₀=0.179`): `λ_c=42.69/h`, `x_tip=0.813`, the value of the gate peaks at `λ*=18.08/h`
   with `V(λ*)=605.3` (and `C(0)=4863.8/h` at that same stream). Along the ROC the alert rate
   and the critical rate cross **twice**, at `f=0.00755` and `f=0.467`, so the engaged window
   on the ROC is `0.00755 < f < 0.467`.
2. **Two slow states move the threshold.** Automation bias lowers the threshold linearly,
   `λ_c(b)=λ_c(0)(1−b/b_max)` with `b_max=0.461`, and after a collapse the bias dynamics drives
   `b→1`, making the collapsed state absorbing. Fatigue caps attention at
   `x̄=1−α_f λ/ρ_f` and lowers the sustainable alert rate to `λ_sus=36.47/h < λ_c`.
3. **Four defences, closed form.** Selective escalation of the uncertain tier (worth it iff
   `σλ < λ_c(p_L)`); an alert budget cap with the universal optimum
   `Λ* = (√(S/(c+pD))−1)/T` (18.08/h at the baseline, 47.76/h at the collapsed `f=0.8`
   stream); cooldown `r* = 1−(ρ_f/α_f λ)(1−λ/λ_c)` (0.606 at 40/h) or rotation
   `k > λ/λ_sus`; blind audit, independent (crowds out, pays iff `c_a < (1−p)F`) or forced
   re-verification floor (`a > x_tip` restarts engagement). At the collapsed `f=0.8` stream
   (`λ=161.5/h`, cost 15471.3/h collapsed) they give 13182.8 (selective escalation, −14.8%),
   13998.3 (cap, −9.5%), 9657.5 (four approvers, −37.6%) and 10293.2 (audit half, −33.5%); the
   bang-bang optimum of the audit at that cost is `a=1`, worth 5115.0/h (−66.9%).

## Validation status (as of 2026-12-18)

| Item | Status | Evidence |
|---|---|---|
| Closed-form model (Lemma 1, Props 1–9, Corollary 1) | **derived and proved** (appendix) | `latex/main.tex`, `src/theory.py` |
| Independent numerical verifier | **measured**: 12 groups, 138 checks, all pass | `src/verify_theory.py`, `results/theory_verification.json` |
| Environment 1 (continuous-time dynamics), 81 conditions × 30 seeds | **measured** | `results/parts/`, Table 3 of the paper |
| Environment 2 (discrete-event escalation stream), 41 conditions × 30 seeds | **measured** | `results/parts/`, Table 3 of the paper |
| Theory–measurement agreement | **measured**: regime match 120/120 (the two ramp conditions have no predicted regime); max x deviation 0.0050; max relative cost error 1.55 %; accuracy 0.0019; safety 0.0059 | `results/hitl_results.json` |
| Unit tests | **run**: 32 passed (`python3 -m pytest -q tests`) | `tests/test_hitl_fatigue.py` |
| Number audit | **run**: PASS, 0 mismatches (107 macros, 12 tables, 19 formula claims, bibliography gate) | `python3 src/check_numbers.py --json` |
| Bibliography | **run**: 26/26 matched (10 arXiv + 16 Crossref), 26/26 cited; the number audit re-runs `verify_bib.py` and binds the record to the manuscript by content hash | `src/verify_bib.py`, `results/bib_verification.json` |
| Package | **run**: ZIP built, entries byte-identical to the folder, `testzip()` None | `src/build_package.py` |
| Repository audit | **run**: `platform/audit_repo.py` → AUDIT PASS, privacy/path scan 0 hits | repo gate |
| **Third-party adversarial audit (first round)** | **run** on the previous version: 7.6/10, 5 major + 13 minor defects, all fixed in this version | `independent_verification_report.md`, `audit_response.md` |
| **Re-audit of the corrected version** | **not run** | — |
| **Field / clinical measurement** | **not run** (out of scope) | — |
| **Human peer review** | **not run** | — |

The rule behind the table: never put what was run and what was only designed in the same
sentence.

## Value and impact (rule 11)

- **Mechanism.** An alert stream of rate `λ` and precision `p` dilutes the approver's
  verification quality `v(x,λ)=x/(x+λT)`; because quality multiplies the value of checking,
  the human gate has a fold at `λ_c=((1−p)F−c)/((c+pD)T)` with the basin boundary
  `x_tip=λ/λ_c`; automation bias and fatigue lower the threshold and can lock the collapse in.
- **Who benefits.** Designers and operators of human-in-the-loop gates — clinical decision
  support, fraud and transaction screening, security operations centres, driver assistance —
  and the people those gates protect.
- **Which decision changes.** (0) automate when `(1−p)F ≤ c`; (1) keep full review only while
  `λ < λ_c` and the approver sits above the tipping point; (2) cap the human's review at
  `Λ* = (√(S/(c+pD))−1)/T` alerts per hour; (3) escalate only the uncertain tier when
  `σλ < λ_c(p_L)`; (4) staff `k > λ/λ_sus` approvers or rest `r > r*`; (5) after a collapse,
  a forced re-verification floor `a > x_tip` restarts engagement (and an independent audit
  pays only if `c_a < (1−p)F`).
- **What this cannot yet do.** No field or clinical measurement: the parameters
  `ν,π,α,D,F,c,T,α_f,ρ_f,α_b,γ_b` are stylised, the attention law `v=x/(x+λT)` is an
  assumption, and the closed forms are checked against simulations of the model, not against a
  hospital or a trading desk.

## Reproduce (from this folder)

```bash
python3 -m pytest -q tests
python3 src/experiments.py            # runs missing conditions (results/parts/*.json)
python3 src/experiments.py --merge    # results/hitl_results.json
python3 src/verify_theory.py          # results/theory_verification.json
python3 src/verify_bib.py             # results/bib_verification.json (network: arXiv, Crossref)
python3 src/build_tables.py           # latex/macros.tex + latex/tables/*.tex
python3 src/make_figures.py           # figures/*.png + latex/figures/*.png
tectonic -X compile latex/main.tex    # latex/main.pdf
python3 src/check_numbers.py --json   # PASS, 0 mismatches (re-runs verify_bib.py; needs network,
                                     # or pass --skip-bib-live and keep the hash check)
python3 src/build_package.py          # hitl_fatigue_package.zip
```

## Known limitations

- All parameter values are stylised; the thresholds are conditional on the model and no field
  data are used.
- The attention law `v(x,λ)=x/(x+λT)` and the power-law ROC `q=f^α` are assumptions; a
  different concave shape would change the numbers, not the fold structure.
- The screen is static (no learning, retraining or adversarial adaptation).
- The bias and fatigue equations are stylised dynamics; their parameters are not estimated.
- Automation bias is modelled as a stake discount; the belief-updating mechanism is not modelled.
- No human peer review and no randomised field trial have been carried out on this version. One
  third-party adversarial audit was carried out on the previous version; its five major and
  thirteen minor defects are fixed and answered in `audit_response.md`, and the corrected version
  has not itself been re-audited.

## AI use disclosure

This study was carried out under the author's direction with the assistance of an AI agent
(model formulation, implementation, experiments, analysis, figures, tables, drafting and
number verification). The author reviewed the results and limitations and takes full
responsibility for the content.
