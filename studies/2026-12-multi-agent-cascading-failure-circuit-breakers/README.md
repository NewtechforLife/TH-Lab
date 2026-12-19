English | [한국어](README.ko.md)

# 2026-12 — Circuit breakers for the agent swarm: closed-form thresholds for retry storms, load resonance and cascading failure in simultaneously deployed multi-agent systems (Study 18)

**Research question (one sentence)**: When many AI agents are deployed at once onto shared
APIs, markets and cloud infrastructure, where is the critical point (phase transition) at
which retry storms, dependency propagation and load resonance stall the whole system, and
how should circuit breakers (placement, threshold, backoff, isolation policy) be designed
for a Pareto-optimal safety–availability balance?

- Author: TechforHuman (@NewtechforLife) · Independent Researcher
- Manuscript: `latex/main.pdf` (21 pages) · Korean summary: `manuscript_kr.md`
- Package: `multi_agent_cascade_package.zip`
- Status (2026-12-20): revised after the first-round third-party adversarial independent
  verification (separate agent; 5 major M-1~M-5 and 15 minor m-1~m-15 defects, all
  addressed: `independent_verification_report.md`, `audit_response.md`). A separate
  independent verification agent then re-audited the revision and scored it **9.0/10**
  (0 critical, 0 major, 0 unresolved; **public release possible**), with five new minor
  items (R2-n1~R2-n5), all now closed. **A third-round re-audit of those minor fixes,
  human peer review and any experiment on a real multi-agent deployment have not been
  performed.** The checks reported here are author-side: independent-route numerical
  checking (13 groups, 1572 checks) plus two CPU simulations (167 conditions × 30 seeds).
  The authors give no self-score; the score above is the independent auditor's verdict.

## 1. What the study is about

Many agents share one dependency of capacity $C$; when the offered load is $x$ times
capacity a request fails with probability $q(x)=q_0 x^{\alpha}$ and a failed attempt is
retried with probability $r$ ($u=rq_0$). The study derives closed-form thresholds for
- **retry storm (Prop. 1)** — steady state $\rho=F(x):=x-u x^{\alpha+1}$, fold at
  $x^\star=((\alpha+1)u)^{-1/\alpha}$, $\rho_c=\frac{\alpha}{\alpha+1}x^\star$
  (baseline $\rho_c=0.8607$, $x^\star=1.2910$, amplification at the fold $1.50$); capacity
  ceiling $\rho_{\rm ceil}=1-u=0.80$; tricritical $u_{\rm tc}=1/(\alpha+1)=0.3333$; fold
  unreachable below $u=\alpha^\alpha/(\alpha+1)^{\alpha+1}=0.1481$; critical retry
  probability at $\rho=0.60$ is $r_c=1.646$ (valid when the fold at $u_c$ is unsaturated,
  $\rho(\alpha+1)/\alpha<q_0^{-1/\alpha}$; otherwise $r_c=1-\rho/x_q$); above the threshold the load jumps to the
  saturated branch $\rho/(1-r)$ (or runs away when $r=1$);
- **load resonance (Prop. 2)** — a periodic cohort with persistent clock drift $s$ fires
  the fraction $\mathrm{erf}(1/(2\sqrt2 k s))$ in the nominal slot of cycle $k$ (fresh
  per-cycle jitter: $\mathrm{erf}(1/(2\sqrt{2k}s))$); at $N=2000$, $C=1000$, $s=0.30$,
  $k=3$: $0.4215$ vs $0.6641$; critical drift $0.2471$ (fixed) vs $0.4280$ (fresh), a
  $1/k$ versus $1/\sqrt{k}$ dephasing; per-attempt uniform jitter peaks at the exact
  inclusion–exclusion probability $p_n(J)$ with $p_1=p_2=1/(J+1)$ and $p_n\le p_1$
  ($p_3(9)=0.0750$; local CLT $0.0802$; critical jitter $J_c=\lceil N/C\rceil-1=1$);
- **dependency cascade (Prop. 3)** — bond percolation with $\lambda=\kappa p(1-\theta)$,
  threshold $\theta_c=\max\{0,1-1/(p\kappa)\}=0.6667$; Poisson giant fraction
  $S=1+W_0(-\lambda e^{-\lambda})/\lambda=0.7324$ at $\theta=0.40$; degree-targeted
  placement leaves reproduction $p\kappa P(\mathrm{Pois}(\kappa)\le k_0-3)$, stops the
  cascade at $k_0^\star=7$ with coverage $0.3937$ instead of $0.6667$ (a 40.9% saving);
  cascade leverage $1.1342$;
- **breaker threshold and cooldown (Prop. 4)** — $\Lambda(x)=\gamma^x e^{-(\gamma-1)\nu W}$,
  Bayes threshold $k^\star=2$, false-trip rate $0.2642$, miss rate $0.0916$, Bayes risk
  $2.2370$ (vs $3.3438$ and $2.7825$ at the neighbour thresholds); cooldown optimum
  $c^\star=0.3162$ ($T^\star=3.1623$ slots, loss $10.6491$);
- **retry cap (Prop. 5)** — $A_R(v)=(1-v^R)/(1-v)$, critical cap $R_c(\rho,v)$, fold load
  at cap 2 $=1.1111$ and at cap 3 $=0.9080$ against the uncapped $0.8607$ (factors $1.291$
  and $1.055$), boundary $\alpha\le1$;
- **frontier and isolation (Prop. 6)** — the frontier slope magnitude is $\Lambda(k)$
  (frontier convex), bulkhead optimum $B^\star=4.8745$, integer $B=5$, failure probability
  $0.0597$ vs $0.4300$ for a single domain, loss $10.9728$ vs $44.0000$ (a 75.1% cut).

## 2. What the study delivers

| Result | Statement | Baseline value |
|---|---|---|
| Retry-storm fold (Prop. 1) | fold of $\rho=x-ux^{\alpha+1}$; ceiling, tricritical, reachability, saturation branch | $\rho_c=0.8607$, $x^\star=1.2910$, $A^\star=1.50$, $\rho_{\rm ceil}=0.80$, $u_{\rm tc}=0.3333$, $u_{\min}=0.1481$, $r_c=1.646$ |
| Load resonance (Prop. 2) | dephasing erf laws, critical drift, uniform-jitter wave peaks | $0.4215/0.6641$; $s_c=0.2471/0.4280$; $p_3(9)=0.0750$ |
| Cascade + placement (Prop. 3) | percolation threshold, Lambert-$W$ giant fraction, targeted cutoff, leverage | $\theta_c=0.6667$, $S=0.7324$, $k_0^\star=7$, $\theta_{\rm tgt}=0.3937$, leverage $1.1342$ |
| Breaker (Prop. 4) | likelihood-ratio threshold, risk difference, frontier slope, cooldown optimum | $k^\star=2$, $\alpha_F=0.2642$, $\beta=0.0916$, $R=2.2370$, $c^\star=0.3162$, $T^\star=3.1623$ |
| Retry cap (Prop. 5) | capped amplification, critical cap, capped fold load | cap 2: $1.1111$, cap 3: $0.9080$, uncapped $0.8607$ |
| Frontier + bulkhead (Prop. 6) | convex ROC with slope $-\Lambda(k)$, bulkhead optimum | $B^\star=4.8745$, $B=5$, loss $10.9728$ vs $44.0000$ |
| Verification | 13 independent groups, 1572 checks, all pass | largest residual 2.0e-07 (quadrature); others ≤ 6.1e-09; Monte-Carlo 0.014×100 SE |
| Simulation | 167 conditions × 30 seeds (80 aggregate, 87 agent/graph) | event agreement 177/177; largest deviations below |

Largest deviations by family: fold load 0.0247 (a near-threshold capped condition),
resonance peak 0.0034, breaker rates 0.0044, cooldown blocked slots 0.1583 / probes 0.2368,
bulkhead 0.0044, percolation giant fraction 0.0521 (near threshold), targeted branching
factor 0.0194.

## 3. What decision this changes (rule 11)

- **Mechanism.** A fleet's resistance to a retry storm is summarised by the retry
  intensity $u=rq_0$ relative to base load $\rho$: the fleet is safe while
  $\rho<\min\{\rho_c,\rho_{\rm ceil}\}$ and jumps to the saturated equilibrium above
  $\rho_c$. Circuit breakers act on three numbers: coverage $\theta$, trip threshold $k$
  and cooldown $T$; jitter and retry caps act on the timing.
- **Who benefits.** Platform and reliability engineers who operate fleets of automated
  clients (including AI-agent deployments) against shared APIs and quota pools; developers
  of multi-agent frameworks that fan out many clients; and cloud/AI-service operators who
  set rate limits and breaker defaults.
- **Decisions that change (conditional on measured parameters).**
  1. *Sizing the fleet*: measure $q_0$ (failure rate at capacity) and $r$, then keep
     $\rho<\rho_c=\frac{\alpha}{\alpha+1}((\alpha+1)rq_0)^{-1/\alpha}$; halving $r$
     multiplies the fold load by $2^{1/\alpha}$.
  2. *Retry cap*: cap 1 never storms; moving from unlimited retries to cap 2 raises the
     threshold by the factor 1.291, cap 3 by 1.055, cap 8 by only 1.002.
  3. *Jitter*: give each agent a persistent distinct period (dephasing $1/k$) rather than
     re-randomising every cycle ($1/\sqrt{k}$); make the per-attempt jitter at least
     $J_c=\lceil N/C\rceil-1$ slots, which makes the first two waves equal and all later
     waves smaller.
  4. *Breaker placement*: random edge coverage must reach $\theta_c=1-1/(p\kappa)$;
     protecting the highest-degree hubs (degree $\ge k_0^\star$) reaches the same cascade
     stop at coverage 0.3937 instead of 0.6667 (a 40.9% saving) at the baseline.
  5. *Trip threshold*: use the likelihood-ratio rule $k^\star$, which depends on the cost
     ratio $F/H$ and the two window distributions, and read the frontier slope $-\Lambda(k)$
     as the price of one more unit of availability in units of safety.
  6. *Cooldown*: probe at rate $c^\star=\sqrt{vb/c_p}$ (mean cooldown $\sqrt{c_p/(vb)}$);
     probing less often wastes availability after recovery, probing more often loads a
     sick dependency.
  7. *Isolation*: split the fleet into $B^\star=\ln(H_b(1-q_c)\ln(1/q)/c_B)/\ln(1/q)$
     independent failure domains (5 at the baseline, a 75.1% loss cut); a common-mode
     channel (same key, region or weight) caps the gain and lowers $B^\star$.
- **Limits of the claim.** Stylised mean-field model: one shared dependency, Poisson
  degree distribution, illustrative parameters, memoryless detectors and cooldowns. The two
  simulators implement the same model (independent code paths, not independent
  assumptions). No production trace, LLM agent or human rater was used; third-party
  independent verification was done in two rounds (first 7.5/10 with all 20 findings fixed,
  re-audit 9.0/10 with the five new minor items now closed), while a third-round re-audit
  and human peer review have not been performed.

## 4. Artefacts

| Path | Role |
|---|---|
| `latex/main.pdf`, `latex/main.tex`, `latex/macros.tex`, `latex/tables/` | manuscript (21 pages, 18 generated tables, 4 figures); every number is a generated macro or a generated table |
| `latex/refs.bib` | 25 references (13 arXiv eprints, 12 DOI records), all matched to the primary record and all cited |
| `src/theory.py` | closed forms: Propositions 1–6 |
| `src/env_agg.py` | environment A: aggregate-load process (PCG64), Poisson windows, geometric cooldown |
| `src/env_graph.py` | environment B: explicit agents, Erdős–Rényi graphs, slot-by-slot breaker (MT19937) |
| `src/experiments.py` | condition registry (167 conditions), runner, `--check`, `--merge`, `--force`, per-part provenance |
| `src/verify_theory.py` | 13 independent verification groups (1572 checks) → `results/theory_verification.json` |
| `src/formula_claims.py` | 28 statement-level checks of the printed display formulas |
| `src/build_tables.py`, `src/check_numbers.py` | macro/table generation and the number audit |
| `src/verify_bib.py` | bibliography verifier against arXiv and Crossref |
| `src/make_figures.py`, `figures/`, `latex/figures/` | 4 figures (PNG): fold, resonance, cascade, frontier |
| `results/cascade_results.json`, `results/parts/` | merged results (167 parts, each with code, condition and payload SHA-256) |
| `tests/` | 40 test functions (`pytest -q tests`: 40 passed) |
| `AUDIT_CHECKLIST.md` | release checklist with un-run items recorded explicitly |

## 5. Validation status (as of 2026-12-20)

| Item | Status | Evidence |
|---|---|---|
| Core experiments | **measured** (CPU) | 167 conditions × 30 seeds (`results/cascade_results.json`); 2000 bootstrap repetitions |
| Theory verification | **measured** | `python3 src/verify_theory.py` → 13/13 groups, 1572 checks |
| Unit tests | **measured** | `python3 -m pytest -q tests` → 40 passed |
| Number audit | **measured** | `python3 src/check_numbers.py --json` → PASS, 0 mismatches (158 macros, 18 tables, 28 formula claims, bibliography and part-provenance gates) |
| Deterministic replay | **measured** | `--force` run and merge reproduce every part; merged JSON byte-identical on re-run, SHA-256 `388c08f22d5bb225592c37dfbdc957f727d121f920873ca3ae3228166ca29975` |
| Part provenance gate | **measured** | every part records code, condition and payload SHA-256; `--check` PASS; tamper tests in `tests/` |
| Bibliography | **measured** | 25 entries (13 arXiv, 12 DOI), 25 matched to the primary record, 25 cited |
| Third-party independent verification | **two rounds done; third-round re-audit not run** | separate-agent report `independent_verification_report.md`: first round 7.5/10 (M-1~M-5, m-1~m-15, all fixed); Round 2 independent re-audit 9.0/10 (0 critical, 0 major, 0 unresolved, public release possible) with five new minor items R2-n1~R2-n5, all closed in `audit_response.md`; a third-round re-audit of those minor fixes has not been run |
| Human peer review | **not run** | — |
| Real multi-agent deployment / production trace / LLM agents | **not run** | out of scope; parameters are stylised |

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

A full re-run of the conditions (about ten seconds on 4 CPU workers):

```bash
python3 src/experiments.py --force --workers 4
python3 src/experiments.py --merge
```

## 7. Known limitations

- Synthetic CPU model: one shared dependency, mean-field load, Poisson degrees, memoryless
  detector and cooldown, illustrative parameters; no production trace, LLM agent or human
  rater.
- The two environments share the mathematical model (independent code paths and streams,
  not independent assumptions).
- Near the fold and near the percolation threshold finite-size noise smears the transition
  (grid points are kept outside that window; subcritical graphs still show a finite-size
  largest component, about 1–2% away from the threshold and up to 5.3% near it at λ=0.9).
- The threshold for a finite system is exact only up to the saturation of $q(x)$ at 1; the
  saturated branch is a model feature ($\rho/(1-r)$) that a real dependency would not
  sustain indefinitely.
- No human peer review and no real deployment test have been performed. The two
  third-party independent verification rounds (first 7.5/10, re-audit 9.0/10) and the fixes
  made in response are recorded in `independent_verification_report.md` and
  `audit_response.md`; a third-round re-audit of the minor fixes R2-n1~R2-n5 has not been
  run.

## 8. AI use disclosure

This study was carried out under the author's direction with the assistance of an AI agent
(model formulation, implementation, experiments, analysis, figures, tables, drafting and
number verification). The author reviewed the results and limitations and takes full
responsibility for the content.
