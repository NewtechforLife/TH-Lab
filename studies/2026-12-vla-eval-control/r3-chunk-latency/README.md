# R3 — chunk / latency limits of action-chunked VLA control

A complete, CPU-only research package: closed-form theory, a 1053-cell
Monte-Carlo study, four publication figures, an English LaTeX paper (compiled to
PDF) and a mechanical number audit. No GPU, no learned policy, no benchmark
simulator.

## What is here

| Path | What it is |
|---|---|
| `src/sim_core.py` | Plant (2 independent joints, or the nonlinear 2-link arm), the chunking-policy abstraction, the three schedulers, metrics |
| `src/arm_dynamics.py` | The nonlinear plant: mass matrix, Christoffel matrix, Coriolis, gravity, energy, RK4, gains, modal frequencies, coupling |
| `src/theory.py` | Closed forms used by both the simulator and the tests (spectrum, critical period, masks, duty, bounds) |
| `src/run_experiments.py` | Runs the grid, sweeps and robustness checks; writes `results/r3_results.json` and `.csv` |
| `src/make_figures.py` | Regenerates `figures/fig1..fig4` as PDF + 300 dpi PNG |
| `src/build_tables.py` | Generates every LaTeX table and all number macros from the JSON; also writes `literature_params.csv` |
| `src/package.py` | Builds `vla_chunk_latency_r3_package.zip` from an explicit file list |
| `src/check_numbers.py` | The audit: regenerates tables/macros, resolves each macro to its JSON path, searches the compiled PDF and the markdown, and fails on a control word glued to a digit (`\ZohRhoHalf0` → the 0.517-printed-as-0.5170 bug) |
| `tests/test_sim.py` | 31 pytest tests, at least one per theorem, comparing the closed form with the simulator, plus the exact-ZOH check, the hold-vs-jump contrast and the NaN/divergence guard |
| `tests/test_arm.py` | 16 checks of the arm: mass matrix, Christoffel form, passivity, energy conservation, fourth-order convergence, match with `exp(A dt)`, gravity droop, and the scheduling laws on the nonlinear plant (47 tests in total) |
| `results/r3_results.json` | Every cell of the study with provenance (hashes, seeds, versions, wall time), including the arm grid (`arm_grid`, `arm_ablation`, `arm_blend`, `arm_conv`, `arm_diag`, `arm_audit`, `arm_imp_integrator`) |
| `results/r3_results.csv` | The flat (policy, scenario, H, d) table |
| `manuscript_r3.md` | Markdown companion of the paper |
| `latex/main.tex`, `latex/main.pdf` | The paper (16 pages) and its compiled PDF |
| `latex/macros.tex`, `latex/tables/*.tex` | Generated numbers and tables (do not edit by hand) |
| `figures/` | `fig1_phase_diagram`, `fig2_tradeoff`, `fig3_behaviour`, `fig4_boundary`, `fig5_arm` |
| `literature_params.csv` | Each real-VLA parameter used, with the arXiv source and where it was read |

## Reproduce

```bash
python3 src/run_experiments.py      # ~160 s on one core (the arm grid is 1053 cells)
python3 src/make_figures.py         # figures (PDF + PNG)
python3 src/build_tables.py         # tables + macros
python3 -m pytest tests -q          # 47 tests
cd latex && tectonic -X compile main.tex    # PDF
python3 src/check_numbers.py        # audit, exits 0 on zero mismatches
python3 src/package.py              # rebuild the submission archive
```

## Headline results

* Stability of the sampled PD loop: the one-step semi-implicit Euler loop is stable
  iff `Δt < 2(√(1+ζ²)−ζ)/ω`; measured transition between 40 ms and 50 ms against
  56.8 ms / 48.0 ms for the two joints. The exact zero-order-hold discretisation of
  the same loop is stable at every period (ρ = 0.0014 at 500 ms), and with 50
  sub-steps per period the same sweep produces 0 diverged rows and RMSE in
  [0.193, 0.401] rad from 5 to 100 ms. The rate limit is an integrator property.
* Starvation: with `s = min(H, max(d, ⌈H/2⌉))` the held-step share is
  `1 − (H−d)/s` whenever `d > H−s`; measured agreement within 0.039 over the grid.
  The starved state is a true hold (last executed command); the earlier jump to
  the arriving chunk's endpoint raised ramp success on the 117 starving cells from
  15.4 % to 30.8 %.
* Tracking: at `H = 30`, RMSE 0.216 → 0.330 (pipelined) and 0.334 → 0.540
  (stop-and-wait) between τ = 0 and 200 ms.
* Smoothness: at `(H,d) = (30,6)` RTC-style blending cuts boundary step 13.0 → 4.4
  rad/s and mean jerk 5391 → 1821 rad/s³ (3.0×), and the benefit vanishes exactly at
  `d = H − s`. Over the grid RTC is better in 70 of 117 impulse cells and worse in
  none, while costing RMSE on the ramp and step tasks.
* Impulses bypass the scheduler: the kick enters the velocity state, the peak error
  after impact stays in 0.153–0.214 rad for every policy and delay, and that is a
  property of the model, not evidence about scheduling. Its *pass rate*, however,
  is a property of the integrator: the same linear plant with 50 sub-steps peaks at
  0.347 rad and fails the 0.06 rad energy tolerance in every cell.
* Nonlinear plant: the whole 1053-cell grid is repeated on a 2-link arm (`M(q)`,
  `C(q,q̇)q̇`, gravity, RK4, PD + gravity compensation). The held-step share is
  bit-identical to the linear grid, the `H ≥ 2d` cliff is the same (async ramp
  success 10.3 % on starving cells against 65.4 % on feasible ones), and the
  ranking survives (47.0 / 40.2 / 17.9 % for async / RTC / sync on the ramp).
  Inertial coupling is strong (|M12|/√(M11M22) up to 0.80, modal frequencies
  2.33/6.86 Hz against the 2.8/3.6 Hz diagonal estimate), gravity droop without
  compensation reaches 0.091 rad and costs the step task 44.4 % → 11.1 % success,
  and Coriolis is 0.3 % of gravity. The impulse peak rises to 0.479–0.560 rad
  (policy-independent, but above the tolerance), and the arm's peak PD torque
  reaches 128 N·m: no torque limit is modelled.

## Limits (stated, not hidden)

* The policy is an abstraction (delayed feedback + open-loop chunk execution +
  per-chunk mode offset), not a learned network.
* The RTC-style policy blends the *executed* command with RTC's soft mask; it is
  not RTC's inpainting guidance. The measured cost of blending is therefore an
  upper bound on RTC's cost, and the smoothness gain is not a lower bound on its
  benefit (post-hoc averaging is a different operator from conditioning the
  generation). The crossfade sweep (`n_b`) belongs to the blend policy, not to RTC.
* Success tolerances are engineering choices, fixed before the sweep and stated in
  the paper.
* The arm has no torque saturation and its peak PD torque (128 N·m) exceeds any
  actuator of that size, so it tests dynamics and scheduling, not actuator
  feasibility. Its gains are inherited from the linear plant's decoupled bandwidth
  at one reference pose; the modal frequencies differ by construction.

## Provenance

All literature parameters in `literature_params.csv` were read from the primary
arXiv full texts during this study (π₀ 2410.24164, GR00T N1 2503.14734, OpenVLA
2406.09246, OpenVLA-OFT 2502.19645, SmolVLA 2506.01844, RTC 2506.07339,
training-time RTC 2512.05964, RDT-1B 2410.07864). No value is a secondary summary.
