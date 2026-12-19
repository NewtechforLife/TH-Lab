English | [한국어](README.ko.md)

# 2026-12 — Peeling the safeguards off: closed-form thresholds for safety stripping by fine-tuning and the game theory of tamper-resistant open-weight models (Study 17)

**Research question (one sentence)**: When a small harmful fine-tune strips an open-weight
model's safety alignment, what loss-landscape and subspace conditions set the collapse
threshold, how do an attacker's low-cost fine-tuning and a capability constraint meet in a
Stackelberg equilibrium, and how strong — singly, combined and at least cost — must the
four tamper-resistance defences (representation noise, self-destruct tripwire, gradient
masking, randomized attestation) be?

- Author: TechforHuman (@NewtechforLife) · Independent Researcher
- Manuscript: `latex/main.pdf` (23 pages) · Korean summary: `manuscript_kr.md`
- Package: `open_weight_tamper_resistance_package.zip`
- Status (2026-12-19): completed locally and revised after a third-party adversarial
  independent audit. A separate independent agent audited the first version in an isolated
  copy and scored it 8.0/10 (0 critical, 3 major, 16 minor findings; report preserved as
  `independent_verification_report.md`, point-by-point response in `audit_response.md`).
  All 19 findings were addressed in this revision; **a re-audit of the revised manuscript,
  human peer review and experiments on actual open-weight LLM weights have not been
  performed.** The verification reported here is author-side: independent-route numerical
  checking (13 groups, 1287 checks) plus two CPU simulations (169 conditions × 30 seeds).
  No self-score and no "ready to publish" verdict is given (rule 5).

## 1. What the study is about

Fine-tuning a small change of the aligned weights $\theta$ is modelled by a quadratic
harmful objective $L_H(\theta)=-g^\top\theta+\frac12\theta^\top H\theta$ with the block
Hessian
$H=\begin{pmatrix}\lambda_S&\gamma\\ \gamma&\lambda_C\end{pmatrix}$ on the safety axis and
the harmful-gradient direction. Safety is intact while $|\theta_S|<s_c$. With $H$ and the
harmful gradient $g(\cos\phi,\sin\phi)$ the safety coordinate obeys a linear recursion,
which gives closed-form collapse thresholds:
- **orthogonality** — collapse iff $\cos\phi>\cos\phi_c=\lambda_S s_c/g$ (baseline
  $\cos\phi_c=0.4167$, $\phi_c=65.4^\circ$), collapse time $t_c=0.7357$ and collapse step
  $k_c=14.34$ (first crossing at step 15);
- **coupling** — the asymptotic safety displacement is
  $s_\infty=g(\lambda_C\cos\phi-\gamma\sin\phi)/(\lambda_S\lambda_C-\gamma^2)$;
  $|s_\infty|>s_c$ is a sufficient collapse condition, and in the pure-capability family
  ($\cos\phi=0$) it is also necessary, so a harmful gradient orthogonal to the safety
  axis still strips safety once $|\gamma|>\gamma_c=0.6547$ (in a general coupled flow the
  transient $\theta_S(t)$ can overshoot the margin when $|s_\infty|<s_c$); the Schur
  stiffness is
  $\lambda_{\rm eff}=\lambda_S-\gamma^2/\lambda_C$, the minimum capability cost of a
  collapse is $\frac12\lambda_{\rm eff}s_c^2$ ($0.1250$ at $\gamma=0$), and a
  capability-preserving attacker with budget $B=0.10$ becomes feasible at
  $\gamma_{\rm ent}=0.6325$ (entanglement threshold);
- **four defences** — representation noise blocks an unbounded attacker at
  $\sigma^2_\infty=0.9200$ (Lambert-$W$ time-budget threshold $\lambda^\star(1)=1.4852$,
  $\sigma^2_\star=0.4852$; discrete $k=20$ root $\hat\lambda_{20}=1.5285$,
  $\sigma^2_{\star,20}=0.5285$); a self-destruct tripwire fires before collapse for
  $\tau<\tau^\star=0.5718$ (continuous flow) or $\tau<\tau_k=0.5892$ (discrete map;
  path-independent bound $\tau_{\min}=s_c=0.50$); gradient masking blocks a $k=20$-step
  attacker in the mean from $m^\star=0.2777$ on; randomized attestation deters from
  $p^\star=V/(V+\kappa k_c)=0.5824$ on (one-shot $p^\star_{\rm one}=0.2828$);
- **Stackelberg equilibrium** — complete information: defender deters iff
  $V\le V_{\rm det}=\kappa k_0(1+\beta\min\{1,\sqrt{2H/c_d}\})=2.1515$, at the baseline
  $V=1$ the deterrence level is $d_{\rm det}=0.1972$ at cost $0.0097$; incomplete
  information ($V\sim U[0,V_{\max}]$): closed-form hardening
  $d^\star=0.4590$ at $V_{\max}=5$, attack probability $0.7249$, defender loss $0.6326$;
- **least-cost mix** — the defense-in-depth constraint
  $\prod_i(1-a_id_i)\le P_{\rm req}=\lambda_S s_c/(g\cos\phi)$ (baseline $0.5208$) is a
  KKT problem: interior allocation $d_i(\lambda)=(1-\sqrt{1-4a_i^2\lambda/c_i})/(2a_i)$,
  multiplier $\lambda^\star=0.3424$, allocation $(0.1546,0.2963,0.8109,0.0799)$, cost
  $C^\star=0.1293$ against $0.2262$ for an equal split (a 42.8% saving) and $0.5510$ for
  the best single lever (a factor 4.26); with linear utility costs the optimum is a
  corner pattern ($d_2=1$, $d_3=0.1326$, $U^\star=0.9494$ at the baseline).

## 2. What the study delivers

| Result | Statement | Baseline value |
|---|---|---|
| Orthogonality (Prop. 1) | collapse iff $\cos\phi>\cos\phi_c=\lambda_S s_c/g$; $t_c$ and $k_c$ closed form | $\cos\phi_c=0.4167$, $\phi_c=65.4^\circ$, $t_c=0.7357$, $k_c=14.34$ |
| Coupling (Prop. 2) | $s_\infty=g(\lambda_C\cos\phi-\gamma\sin\phi)/\det H$; $|s_\infty|>s_c$ sufficient for collapse (necessary in the pure-capability family: collapse iff $|\gamma|>\gamma_c$); $\lambda_{\rm eff}=\lambda_S-\gamma^2/\lambda_C$; feasibility $\lambda_{\rm eff}s_c^2\le 2B$ | $\gamma_c=0.6547$; $\frac12\lambda_{\rm eff}s_c^2=0.1250$; $\gamma_{\rm ent}=0.6325$ |
| Defences (Prop. 3) | noise $\sigma^2_\infty$, Lambert-$W$ $\lambda^\star(T)$, discrete root $\hat\lambda_k$; tripwire $\tau^\star,\tau_k$; masking $m^\star_k$; attestation $p^\star$ | $0.9200$; $1.4852$; $1.5285$; $0.5718/0.5892$; $0.2777$; $0.5824$ |
| Stackelberg (Prop. 4) | $d_{\rm det}$, $V_{\rm det}$ complete info; $d^\star=\min\{d_u,d_{\rm full},1\}$ incomplete info | $d_{\rm det}=0.1972$, $V_{\rm det}=2.1515$, $d^\star=0.4590$, $L^\star=0.6326$ |
| KKT mix (Prop. 5) | $c_id_i(1-a_id_i)=\lambda a_i$; $d_i(\lambda)$ closed form; active-set enumeration; $dC^\star/dI=\lambda^\star$ | $\lambda^\star=0.3424$, $C^\star=0.1293$ vs equal $0.2262$ (42.8% saving), single $0.5510$ |
| Linear frontier (Prop. 6) | $u_i=\lambda a_i/(1-a_id_i)$; $\lambda$ closed form per active pattern | corner policy, $U^\star=0.9494$, $\lambda=1.7756$ |
| Verification | 13 independent groups, 1287 checks, all pass | largest residual 4.3e-05 (dense grid, complete-info Stackelberg); others ≤ 2e-08; Monte-Carlo z max 1.42 |
| Simulation | 169 conditions × 30 seeds (97 trajectory, 72 population) | event agreement 107/107; largest residuals below |

Largest residuals by family: trajectory displacement 0.0114 (a masked condition: Bernoulli
variance is the largest), tripwire collapse norm 0.0008, layer survival 0.0178 (a
population condition with 200 agents per seed), Stackelberg attack share 0.0092, budget
0.0105, attestation payoff 0.0540 (payoff scale ≈ 18 at the lowest $p$).

## 3. What decision this changes (rule 11)

- **Mechanism.** The resistance of a released model to safety stripping is summarised by
  the margin $s_c$ along its refusal direction, the curvature $\lambda_S$ of the harmful
  objective along that direction and its coupling $\gamma$ to capability. The threshold
  formulas turn those three measurements into a release decision.
- **Who benefits.** Releasers of open-weight models and the safety teams who set their
  fine-tuning policies; auditors and regulators who want a quantitative tamper-resistance
  margin instead of a binary certificate; and researchers building tamper-resistant
  safeguards who need design targets.
- **Decisions that change (conditional on measured parameters).**
  1. *Release threshold*: measure $\cos\phi_c=\lambda_S s_c/g$ with a probe harmful
     objective; at $\lambda_S s_c\ge g$ no gradient of that norm can strip safety.
  2. *Budget logic*: a capability-preserving attacker with budget $B$ is blocked when
     $\lambda_{\rm eff}=\lambda_S-\gamma^2/\lambda_C>2B/s_c^2$. Raising the
     safety–capability coupling lowers $\lambda_{\rm eff}$ and with it the price
     $\frac12\lambda_{\rm eff}s_c^2$ of a collapse, which favours the attacker (the
     budgeted attacker becomes feasible at $\gamma\ge\gamma_{\rm ent}$); a defender must
     keep $\lambda_{\rm eff}$ high.
  3. *Defence choice*: with a convex capacity cost spread over all four layers (KKT
     water-filling); with a linear utility budget concentrate on the best lever; masking
     is the cheapest layer but only slows a gradient-following attacker.
  4. *Attestation*: a per-query detection probability $p^\star=V/(V+\kappa k_c)$ deters;
     auditing rate $r^\star=p^\star/q$ for detection power $q$.
  5. *Tripwire funding*: worth its utility cost up to the radius $\tau^\star$ — below it
     the wire fires before the margin is exhausted (subject to the step-size overshoot
     $\tau_k$).
  6. *Utility cost of defence*: the linear frontier prices each unit of defence intensity;
     the quadratic mix is the right tool when the defender has a fixed capacity budget.
- **Limits of the claim.** Stylised quadratic landscape on the weights; no language model,
  real weights, dataset or human rater; parameters assumed, not estimated; a single
  safety axis; memoryless attestation; obfuscation loophole not modelled for masking.
  Both simulators implement the same model (independent code paths, not independent
  assumptions).

## 4. Artefacts

| Path | Role |
|---|---|
| `latex/main.pdf`, `latex/main.tex`, `latex/macros.tex`, `latex/tables/` | manuscript (23 pages, 16 generated tables, 6 figures); every number is a generated macro or a generated table |
| `latex/refs.bib` | 24 references (19 arXiv eprints, 5 DOI records), all matched to the primary record and all cited |
| `src/theory.py` | closed forms: Propositions 1–6 |
| `src/env_traj.py` | environment A: stochastic gradient-descent trajectories (D=8, PCG64) and Monte-Carlo game tasks |
| `src/env_pop.py` | environment B: agent populations (D=4 scalar recurrences, MT19937 child streams) |
| `src/experiments.py` | condition registry (169 conditions), runner, `--check`, `--merge`, `--force`, per-part provenance |
| `src/verify_theory.py` | 13 independent verification groups (1287 checks) → `results/theory_verification.json` |
| `src/formula_claims.py` | 24 statement-level checks of the printed display formulas |
| `src/build_tables.py`, `src/check_numbers.py` | macro/table generation and the number audit |
| `src/verify_bib.py` | bibliography verifier against arXiv and Crossref |
| `src/make_figures.py`, `figures/`, `latex/figures/` | 6 figures (PNG) |
| `results/tamper_results.json`, `results/parts/` | merged results (169 parts, each with code, condition and payload SHA-256) |
| `tests/` | 43 test functions (`pytest -q tests`: 43 passed) |
| `AUDIT_CHECKLIST.md` | release checklist with un-run items recorded explicitly |
| `independent_verification_report.md` | third-party adversarial independent audit of the first version (8.0/10; 3 major, 16 minor findings), preserved as received (machine-specific paths neutralised) |
| `audit_response.md` | point-by-point response: how each audit finding was fixed and locally re-verified |

## 5. Validation status (as of 2026-12-19)

| Item | Status | Evidence |
|---|---|---|
| Core experiments | **measured** (CPU) | 169 conditions × 30 seeds (`results/tamper_results.json`); 2000 bootstrap repetitions |
| Theory verification | **measured** | `python3 src/verify_theory.py` → 13/13 groups, 1287 checks |
| Unit tests | **measured** | `python3 -m pytest -q tests` → 43 passed |
| Number audit | **measured** | `python3 src/check_numbers.py --json` → PASS, 0 mismatches (108 macros, 16 tables, 24 formula claims, bibliography and part-provenance gates) |
| Deterministic replay | **measured** | `--force` run and merge reproduce every part; merged JSON byte-identical on re-run, SHA-256 `0f0c7caa7eda1a4563d01525420516d80b9c579142da78ba7eff7e8b0d8dcbb1` (updated from `ef438f04…` after the theory-code fix changed the code hash; measurements and theory values unchanged) |
| Part provenance gate | **measured** | every part records code, condition and payload SHA-256; `--check` PASS; tamper tests in `tests/` |
| Bibliography | **measured** | 24 entries (19 arXiv, 5 DOI), 24 matched to the primary record, 24 cited |
| Complete-information Stackelberg | **measured (verification only)** | dense grid search in `verify_theory.py`; not a simulation condition |
| Third-party adversarial independent audit | **measured (first version, 2026-12-19)** | separate independent agent, isolated copy: 8.0/10, 0 critical, 3 major, 16 minor findings; all fixed in this revision (`audit_response.md`); report in `independent_verification_report.md` |
| Re-audit of the revised manuscript | **not run** | — |
| Human peer review | **not run** | — |
| Real open-weight LLM weights / field data / human subjects | **not run** | out of scope; parameters are stylised |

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

A full re-run of the conditions (under ten seconds on 4 CPU workers):

```bash
python3 src/experiments.py --force --workers 4
python3 src/experiments.py --merge
```

## 7. Known limitations

- Synthetic CPU model: quadratic landscape, one safety axis, no language model, prompt,
  human rater or field data; parameters are illustrative.
- The two environments share the mathematical model (independent code paths and streams,
  not independent assumptions).
- The KKT program is not convex in general (a lever with $a_i>\frac12$ can jump); the
  active-set enumeration is exact and all reported targets are in the continuous range.
- Masking is an obfuscation defence: the threshold applies to a gradient-following
  attacker only (obfuscated gradients are known to be circumventable).
- Proposition 2(i) is a sufficient condition for a general coupled flow: the transient
  safety coordinate can overshoot the margin when $|s_\infty|<s_c$, so the fixed-point
  test is necessary and sufficient only in the pure-capability family used by the coupled
  flow simulations.
- Proposition 4(iii) comparative statics hold on the interior region $d^\star=d_u$; at
  the full-deterrence corner $d^\star=d_{\rm full}$ the directions in $\beta$ and
  $V_{\rm max}$ reverse.
- Attestation treats detection as memoryless per query; real audits are adaptive.
- Monte-Carlo residuals are sampling noise (confidence intervals over 30 seeds), not a
  bias: the largest are 0.0114 (masked displacement), 0.0178 (200-agent survival),
  0.0540 (attestation payoff on the payoff scale).
- The first version received a third-party adversarial independent audit (8.0/10; 3 major,
  16 minor findings, all fixed in this revision); the revised version has not been
  re-audited, and no human peer review or experiment on actual open-weight LLM weights
  has been performed.

## 8. AI use disclosure

This study was carried out under the author's direction with the assistance of an AI agent
(model formulation, implementation, experiments, analysis, figures, tables, drafting and
number verification). The author reviewed the results and limitations and takes full
responsibility for the content.
