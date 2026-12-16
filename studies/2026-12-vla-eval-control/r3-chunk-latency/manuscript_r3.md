# Where action chunking breaks: starvation, staleness and boundary smoothness limits of latency-limited VLA control

*Preprint draft — 16 December 2026 (revised: nonlinear 2-link validation). Markdown companion of `latex/main.tex`
(the compiled paper is `latex/main.pdf`). Every number below is emitted from
`results/r3_results.json`; `src/check_numbers.py` verifies that the values here,
the LaTeX macros and the compiled PDF agree.*

## Abstract

Vision-language-action (VLA) policies emit action chunks, but the inference call
that produces a chunk takes tens to hundreds of milliseconds while the joint loop
runs at tens to hundreds of hertz. How a controller schedules those chunks decides
whether a robot tracks, stalls or jerks. We give a closed-form account of the three
scheduling regimes in use today — stop-and-wait execution, pipelined execution, and
boundary-conditioned blending in the style of real-time chunking (RTC) — for a
position-controlled plant with an inner PD loop. We prove (i) the exact stability
limit of the sampled PD loop as the simulator implements it (one semi-implicit Euler
step per control period), Δt\* = 2(√(1+ζ²) − ζ)/ω, and show that this limit belongs
to that integrator rather than to the plant: the exact zero-order-hold
discretisation of the same loop is stable at every period (ρ = 0.0014 at 500 ms),
and sub-stepping the integration removes the divergence entirely, (ii) a plan-age
bound that makes the tracking error of a stale plan grow linearly with the age of
the observation, (iii) a boundary-jerk bound in which the discontinuity at a chunk
switch scales with the largest one-step change of the blending mask, and (iv) an
exact starvation law: with execution horizon *s* and delay *d*, the share of held
steps is 1 − (H − d)/s whenever d > H − s. All four are checked against a 1053-cell
Monte-Carlo study (20 seeds per cell, CPU only) on three scenarios: a goal step, a
ramp, and an impulse. Measured starvation matches the law to 0.039 (absolute,
held-step share); the one-step integrator diverges between 40 and 50 ms while the
same schedules integrated with 50 sub-steps keep the RMSE inside [0.193, 0.401] rad
from 5 to 100 ms. Defining the starved state as the hold it is claimed to be lowers
ramp success on the cells that starve from 30.8 % to 15.4 %, and boundary
conditioning cuts the command jerk at chunk boundaries by a factor 3.0 while
costing 0.273 to 0.321 in tracking RMSE as the crossfade of the execution-level
blend policy grows. The whole study is then repeated on a nonlinear 2-link arm:
the starvation law holds cell for cell, the ranking survives (47.0 % against
40.2 % and 17.9 % on the ramp), and the one result that does not survive — the
impulse pass rate — turns out to depend on the integrator rather than on the
scheduler. The cost is not universal: on the disturbance task the same
blending is never worse than the hard switch (70 of 117 cells better, 0 worse). The
resulting picture is a two-sided design window rather than a single best policy:
the prediction horizon must exceed twice the delay, stay below the task time
constant divided by the control period, and leave room (H − s > d) for blending to
exist at all.

## 1. Introduction

Action chunking — predicting a short sequence of future actions and executing it
open-loop — is the standard interface between large robot policies and fast joint
control (Zhao et al., 2023; Chi et al., 2023). Current VLAs are built around it:
π₀ predicts H = 50 actions and executes 25 of them per inference at 50 Hz (Black
et al., 2024), GR00T N1 predicts 16 actions in 63.9 ms (NVIDIA, 2025),
OpenVLA-OFT uses chunks of 8 or 25 steps (Kim et al., 2025), and SmolVLA chunks
50 actions in 10 flow steps (Hugging Face, 2025). The reason is latency: a chunk
amortises one expensive forward pass over many control steps.

It also creates a scheduling problem with no textbook answer. Three families of
answers exist in practice. **Stop-and-wait** execution runs the chunk to its end
and waits, holding the last executed command while the next chunk is inferred.
**Pipelined** execution starts inference early, executes only the first *s* actions
of each chunk, and switches at index *d* — the asynchronous stack of SmolVLA.
**Boundary-conditioned** execution generates the next chunk while the current one
runs, conditioned on the actions already committed, as in RTC (Black et al., 2025a)
and its training-time variant (Black et al., 2025b). RTC reports success under
delays above 300 ms, more than 30 % of its prediction horizon.

What is missing is a quantitative account of *when* each works. This paper supplies
the boundaries in the design parameters (H, s, d, Δt) and tests them numerically on
the one platform we can afford: a CPU.

**Contributions.** (1) A formal closed-loop model of an action-chunked,
latency-limited joint loop with three schedulers on a common plant. (2) Four
closed-form results: the stability limit of the one-step sampled PD loop, together
with the proof that the exact zero-order-hold loop is stable at every period; the
plan-age bound; the boundary-jerk bound; and the starvation law. (3) A 1053-cell
Monte-Carlo study with 20 seeds per cell, three scenarios, five figures and a
mechanical number audit. (4) A design recipe stating the four inequalities a
configuration must satisfy.

**Scope.** We study scheduling, not learning. The policy is an explicit abstraction
that reproduces delayed feedback, open-loop execution and chunk-to-chunk mode
inconsistency without a GPU, a dataset or a benchmark simulator.

## 2. Related work

**Chunking and latency.** Chunked execution was introduced to reduce compounding
error and inference cost (Zhao et al., 2023; Chi et al., 2023). VLA systems
inherited it and pushed the latency budget to the edge of the control period: π₀
needs 73 ms for a chunk on an RTX 4090, GR00T N1 needs 63.9 ms for 16 actions on
an L40, and server-side OpenVLA runs at 6 Hz. SmolVLA's asynchronous stack reports
the same success rate (78.3 % versus 73.3 %) at 13.75 s versus 9.70 s per task, and
RTC reports a 20 % speed-up with smoother trajectories.

**Boundary-conditioned generation.** RTC poses asynchronous execution as
inpainting: the first d = ⌊δ/Δt⌋ actions cannot be executed, so they are frozen and
the rest is generated under a soft mask that decays from 1 to 0 over the overlap;
feasibility requires d ≤ s ≤ H − d. Training-time RTC conditions on the first d
actions instead (d ≤ H − s). We take the soft mask as an execution-level
abstraction and quantify what it buys and what it costs.

**Sampled-data control.** The inner loop is a digital controller whose stability is
governed by the Jury criterion on the discretised loop matrix (Åström & Wittenmark,
1997). Our Theorem 1 specialises that criterion to the one-step Euler
PD-on-double-integrator case in closed form, and Remark 1 separates the resulting
rate condition from the sampling theorem itself: an exact zero-order-hold loop is
stable at every period, so the condition is an integration-accuracy constraint.

Table 1 (`latex/tables/tab_params.tex`) lists the chunk, horizon and latency budget
of eight published systems, taken from the primary papers: π₀ (H = 50, 25 actions
per inference at 50 Hz, 16 at 20 Hz, 73 ms on an RTX 4090), GR00T N1 (16 actions,
63.9 ms on an L40), OpenVLA (6 Hz), OpenVLA-OFT (K = 8 and K = 25, 26×/43×
throughput), SmolVLA (n = 50, async stack), RTC (d = ⌊δ/Δt⌋, d ≤ s ≤ H − d,
>300 ms), training-time RTC (prefix of d actions, d ≤ H − s) and RDT-1B (6 Hz
chunks, 381 Hz actions). The control-rate range used here (10–200 Hz) brackets the
50 Hz and 120 Hz operating points and the delay range (0–500 ms) brackets the
38–321 ms reported for these models.

## 3. System model

**Plant and inner loop.** Each joint is a damped second-order system of inertia M
driven by a position command a through a PD law. With control period Δt the
standard digital update is

    v_{k+1} = v_k + (Δt/M)[Kp (a_k − q_k) − Kd v_k + w_k],   q_{k+1} = q_k + Δt v_{k+1},

with Kp = Mω² and Kd = 2ζωM, so ω and ζ are the natural frequency and damping ratio
of the closed loop. A nonlinear 2-link arm (RK4, gravity compensation) is the
robustness check.

**Integrator.** The default configuration takes one Euler step per control period
(n_sub = 1); that is the object Theorem 1 analyses, and it is also the update a
hand-written digital PD loop often uses. Section 6 repeats the control-rate sweep
with the period divided into n_sub = 50 sub-steps, which is the exact
zero-order-hold regime that a sub-stepped physics engine (MuJoCo advances its
constraint solver at 0.002 s) actually implements. The command is held constant
over the whole period in both cases, so the only difference between the two runs is
the accuracy of the integration.

**The chunking policy.** At observation step t₀ the policy receives the joint state
q̂(t₀) = q(t₀) + η and a goal g(t₀), and returns H commanded positions

    A_j = g(t₀) + exp(−(j+1)Δt/Tp)(q̂(t₀) − g(t₀)) + b + e_j,   j = 0 … H−1,

where Tp is the planned error-decay time constant, b ~ N(0, σ_m²) is a per-chunk
mode offset and e_j is an AR(1) process. This is the minimal model of a learned
chunk generator that keeps the three properties that matter: the plan is computed
from a *stale* observation (available d steps later), it is executed *open-loop*
within the chunk, and independent chunks are *not* mutually consistent.

Parameters: Δt = 20 ms (50 Hz), Tp = 60 ms, ω/2π = (2.8, 3.6) Hz, ζ = (0.75, 0.65),
σ_m = 20 mrad, σ_a = 4 mrad, σ_obs = 2 mrad.

**Scheduling policies.** Let d = ⌊τ/Δt⌋ and s = min(H, max(d, ⌈H/2⌉)). The
timelines are t_k = k s, B_k = t_k + d, execute [B_k, B_k + s) for the pipelined
policies, and t_k = k(H + d) with execution [B_k, B_k + H) for stop-and-wait. At a
switch the executed command is

    a_k(j) = (1 − W_j) A^(k)_j + W_j A^(k−1)_{j−d+s},

with W ≡ 0 for stop-and-wait, W_j = 1 for j < d and 0 afterwards (hard mask) for
the pipelined policy, and RTC's soft mask

    W_j = 1                                          for j < d,
    W_j = c_j (e^{c_j} − 1)/(e − 1),  c_j = (H − s − j)/(H − s − d + 1)  for d ≤ j < H − s,
    W_j = 0                                          for j ≥ H − s

for the RTC-style policy. This is the execution-level image of RTC's inpainting
guidance: the committed prefix is honoured exactly and the handover is spread over
the overlap, but it is not RTC — it is the most favourable interpretation that can
be simulated without a policy network.

When the chunk runs out before the next one arrives, the applied command is held at
the last value that was actually executed. That is what the policy descriptions in
this literature say, and it is what the simulator now does; Section 6 reports what
the alternative (a jump to the endpoint of the arriving chunk) did to the results.

**Scenarios.** Step (regulation): the goal jumps from (0.2, 0.15) to (0.8, 0.6) rad
at t = 0.5 s; metrics are the mean error over the following 0.6 s (E_step) and the
settling time. Ramp (tracking): a sinusoid of amplitude (0.6, 0.45) rad at 0.25 Hz
for 4 s; metric RMSE. Impulse (disturbance): regulation at (0.8, 0.6) rad with a
velocity kick of 12 rad/s at t = 1 s, applied to the velocity state only (never to
the command or to the observation); metrics are the peak error and the error energy
over 0.5 s.

Success is judged with one tolerance set per scenario, fixed before the sweep:

    success = [no divergence] ∧ [RMSE < r_sc] ∧ [tail < t_sc] ∧ [max < m_sc] ∧ [E_sc < e_sc],

with (r, t, m, e) = (0.30, 0.60, 99, —) for the ramp, (0.60, 0.06, 1.00, 0.40) for
the step and (0.20, 0.06, 0.55, 0.06) for the impulse, where E_sc is E_step or
E_kick as appropriate. The three columns of Table 4 therefore measure three different
statistics, and none of them is a single common "RMSE threshold"; the appendix
reports what happens when the ramp tolerance alone is moved.

## 4. Theory

**Theorem 1 (stability of the one-step sampled loop).** Holding a_k ≡ a and
integrating with one step per control period, the error state z = [q − a, v] obeys
z_{k+1} = Φ z with

    Φ = [[1 − h²ω², h(1 − 2hζω)], [−hω², 1 − 2hζω]],   h = Δt.

The loop is asymptotically stable if and only if hω < s\*(ζ) := 2(√(1+ζ²) − ζ).
*Proof sketch:* the Jury conditions on Φ are 1 + T + D > 0, 1 − T + D > 0 and
|D| < 1 with T = 2 − h²ω² − 2hζω and D = 1 − 2hζω. The second gives h²ω² > 0, the
third gives hω < 1/ζ, and the first is u² + 4ζu − 4 < 0 for u = hω, i.e.
u < 2(√(1+ζ²) − ζ), which is tighter than 1/ζ for every ζ > 0.

**Remark 1 (the limit belongs to the integrator, not to the plant).** The exact
zero-order-hold discretisation of the same continuous loop is
Φ_ZOH = exp(AΔt) with A = [[0, 1], [−ω², −2ζω]]. Its eigenvalues are e^{λ_i Δt}
with Re λ_i < 0, so ρ(Φ_ZOH) < 1 for *every* Δt > 0, and the numbers are far from
marginal: ρ = 0.517 at 50 ms, 0.267 at 100 ms and 0.0014 at 500 ms for joint 1.
Theorem 1 therefore bounds the integration step of the plant equation rather than
the control rate a real joint needs. Section 6 confirms both sides: the sweep with
n_sub = 1 diverges at 50 ms, and the same schedules integrated with n_sub = 50
produce 0 diverged rows and an RMSE in [0.193, 0.401] rad from 5 to 100 ms.

**Corollary 1 (critical period of the one-step integrator).** The one-step loop is
stable if and only if Δt < Δt\* = 2(√(1+ζ²) − ζ)/ω. For the joints of this study
Δt\* = 56.8 ms and 48.0 ms, i.e. a minimum control rate of 17.6 Hz *if* the loop is
integrated with one Euler step per period; the dimensionless threshold is
s\* = 1.00 and 1.09 for the two damping ratios. By Remark 1 this is not a property
of the plant: it says that an explicit integrator of this order must not span more
than about one radian of natural frequency per step. The boundary that is a
property of the plant alone is the plan-age bound, which no scheduler escapes
either.

**Proposition 2 (plan-age bound).** If the executed setpoint is the reference
sampled L steps earlier and the inner loop settles onto it, then for a reference of
speed v̄ and acceleration ā

    ‖q_k − g(t_k)‖ ≤ L Δt v̄ + ½ ā (L Δt)² + O(Δt²).

The first term is exact for a constant-velocity reference. Since the age of the
executed plan at index i of a chunk is d + i steps, the error grows linearly within
a chunk from dΔt to (d + s)Δt — which is why a longer execution horizon hurts a
dynamic task and barely affects a static one.

**Proposition 3 (boundary jerk).** Two chunks generated s steps apart carry
independent mode offsets, so E|Δa| = 2σ_m/√π ≈ 1.128 σ_m, and a step of that size
produces a third difference of Δa/Δt³. With κ(W) = max_j |W_j − W_{j−1}|,

    J_b ≤ κ(W) E|Δa| / Δt³,

κ = 1 for the hard mask and κ < 1 exactly when H − s > d. Blending therefore lowers
the jerk in proportion to the blend room and vanishes at d = H − s, at the cost of
inheriting part of the previous plan's staleness.

**Theorem 2 (duty of the three policies).** Stop-and-wait executes H steps per
H + d, so its duty is H/(H + d) and it is never starved. The pipelined policy has
duty 1 if and only if d ≤ H − s, and duty (H − d)/s otherwise. With s = ⌈H/2⌉ the
feasibility condition is exactly H ≥ 2d, and the soft mask has a non-empty blend
region exactly when H > 2d.

The four boundaries are independent: a configuration can be stable but starved
(Δt small, H < 2d), feasible but jumping (blend room zero), or smooth but inaccurate
(long crossfade).

## 5. Simulation protocol

Prediction horizons H ∈ {4, 8, 12, 16, 20, 25, 30, 40, 50} steps and delays
d ∈ {0 … 25} steps (τ ∈ [0, 500] ms at Δt = 20 ms), three policies, three
scenarios: 1053 cells, each averaged over 20 independent seeds (more than twenty
thousand episodes), all on CPU with numpy, bit-exactly reproducible from the seed.
RMSE, peak and error energy are computed over all seeds and steps; settling and
recovery times are read from the seed-averaged trajectory. The study runs in
seconds on one core.

## 6. Results

**The one-step integrator's limit is exactly predicted — and it is the integrator's.**
Sweeping the control period at a fixed physical schedule (400 ms horizon, 100 ms
delay) with the plant integrated once per control period, the RMSE stays between
0.202 and 0.377 rad up to 40 ms and then diverges. Theorem 1 predicts 56.8 ms for
joint 1 and 48.0 ms for joint 2, so the observed transition lies exactly between
the last stable period (40 ms, ρ₂ = 0.422) and the first unstable one (50 ms). No
scheduler survives the transition: stop-and-wait, pipelined and RTC all diverge in
the same step, which is the expected result — the boundary belongs to the
schedule's integrator, not to the policy.

The same experiment with n_sub = 50 sub-steps per period changes the conclusion,
and that is the point of Remark 1: 0 of the 27 rows diverge, the RMSE stays inside
[0.193, 0.401] rad from 5 to 100 ms, and the exact-ZOH radius of the same loop at
100 ms is 0.267 for joint 1. What remains true in both runs is the ordering of the
policies, and what disappears with an accurate integrator is the stability cliff
itself. A design rule that says "this joint must be sampled at 18 Hz" is therefore
a statement about a one-step Euler loop, not about the robot.

**Starvation follows the arithmetic exactly.** The measured share of held steps
agrees with the duty law cell by cell; the maximum absolute deviation over all
asynchronous cells is 0.039. The boundary is the straight line d = H − s, i.e. the
diagonal H = 2d for s = ⌈H/2⌉, and starvation is not a soft degradation: once
d > H − s the chunk has no executable index and the held share jumps from 0 to
(H − d)/s in a single cell.

*What "hold" means, and what it costs.* The starved step applies the last command
that was actually executed. An earlier version of the simulator applied A^(k)_{H−1},
the endpoint of the chunk that had just arrived, which is a one-step jump to the
plan's goal rather than a hold. The difference is large on the cells where it
occurs (117 of the asynchronous cells have a starvation interval): ramp success
falls from 30.8 % under the jump to 15.4 % under the hold, and step success from
12.8 % to 7.7 %, while on the impulse task the hold is slightly better (97.4 %
versus 94.9 %). The average RMSE of the hold is 0.092 rad higher per starved cell
(worst 0.465), so the legacy behaviour was not a harmless bug — it made starvation
look like a bang-bang controller that reaches the goal. All numbers reported here
use the hold; the contrast is reproducible with `hold_mode="chunk_end"`.

**Tracking: the price of a stale plan.** At H = 30 the pipelined policy degrades
from 0.216 (no delay) to 0.330 at τ = 200 ms, a factor 1.5, while stop-and-wait
degrades from 0.334 to 0.540 at the same delay — a factor 1.6 from a worse starting
point. At the same delay the RTC-style policy sits between the two (0.349). The
reason is structural: stop-and-wait executes the whole H = 30 chunk, so
the median plan age is 15 steps, while the pipelined policy re-observes every
s = 15 steps and never exceeds s + d steps of age. Over the grid, stop-and-wait
reaches 0.774 at (H, d) = (50, 25) against 0.599 for the pipelined policy. Success
rates over the grid, stop-and-wait / pipelined / RTC-style: ramp
21.4 % / 52.1 % / 44.4 %, step 19.7 % / 39.3 % / 32.5 %, impulse
59.8 % / 94.0 % / 96.6 %, and 33.6 % / 61.8 % / 57.8 % averaged over the three
scenarios. The small aggregate gap between the last two hides a sign change that
the next two paragraphs analyse: on the ramp and the step the blend costs accuracy,
on the disturbance it never does.

**Smoothness: what blending buys and what it costs.** At (H, d) = (30, 6) the
RTC-style mask reduces the boundary step from 13.0 to 4.4 rad/s and the mean jerk
from 5391 to 1821 rad/s³, a factor 3.0 in both metrics — close to the ratio of mask
steps predicted by Proposition 3. The benefit vanishes at d = H − s = 15, where the
blend region is empty and the soft mask degenerates; in that corner the command is
constant within a starvation interval, so the fully starved cells have zero jerk —
smooth and inaccurate at the same time. The cost appears as a positive ΔRMSE at
every delay d ≥ 1 where blending is active; the only exception is d = 0, where the
previous plan is not stale and the blend is marginally better in the two smallest
horizon cells, (H, d) = (4, 0) and (8, 0), by 0.010 and 0.001 rad. The second cost
is a tunable tension in the crossfade length: sweeping n_b
from 0 to 8 steps raises RMSE from 0.273 to 0.321 while the mean jerk falls from
5391 to 1757 rad/s³. The first two points of that sweep coincide (n_b = 0 and
n_b = 1 give the same command, because a crossfade of one step ends before it
starts). Note that this sweep is a property of the execution-level *blend* policy:
RTC itself fixes its crossfade from (H, s, d) and is not parameterised by n_b, so
the cost 0.273–0.321 is not RTC's cost.

**Blending is costly on tracking and free on disturbance.** Reporting only the ramp
would misrepresent the blend, so we count all 351 asynchronous/RTC cell pairs. 141
of them are identical by construction: with s = max(d, ⌈H/2⌉) the blend region
H − s is at most d, so the soft mask degenerates to the hard one and the two
policies run the same experiment. That leaves 73 cells where RTC-style blending has
the lower RMSE and 137 where it has the higher one, and the split is determined by
the scenario rather than by the delay: on the ramp RTC is worse in 68 cells and
better in 2, on the step worse in 69 and better in 1, but on the impulse it is
better in 70 of 117 cells and worse in 0. The asymmetry is interpretable: blending
averages out the mode offset between chunks, which is what dominates a regulation
error after a perturbation, and it inherits the staleness of the previous plan,
which is what dominates a moving target. The one-sided claim "RTC costs accuracy"
would have hidden the only regime in which the operator helps.

**Disturbances bypass the scheduler.** The peak error after an impulse varies
little across the grid — from 0.153 to 0.214 rad over every policy and every delay —
because the kick is injected into the velocity state and never enters the command,
the goal or the observation. The scheduler therefore has no signal with which to
react, and the PD loop rejects the impulse on its own. This is a property of the
model rather than a negative result about scheduling: in a contact task, where the
disturbance acts through the command path and stale targets can destabilise a force
loop, the conclusion may reverse, and nothing here tests that. What the impulse task
does show is that the blend is free there (70 of 117 cells better, 0 worse), which
is consistent with the mode-offset argument of Proposition 3.

One qualification, forced on us by the nonlinear replication below: the *pass rate*
of this task is a property of the integrator, not of the scheduler. The same linear
plant integrated with 50 sub-steps instead of one Euler step per period reaches a
peak of 0.347 rad and E_kick = 0.097 rad, which fails the 0.06 rad tolerance in
every cell. What survives — and what this paragraph claims — is the flatness in d:
the peak moves from 0.347 to 0.336 rad between d = 0 and d = 10 once the integrator
is accurate, and from 0.479 to 0.560 rad over the whole nonlinear grid.

### 6.1 Nonlinear 2-link plant

**Plant and gains.** The argument of Sec. 3 is that the starvation and boundary
structure comes from the *schedule*, not from the plant. To test it where it is
most likely to fail we replace the two decoupled joints by a planar 2-link arm with
configuration-dependent inertia M(q), Coriolis/centrifugal terms C(q, q̇)q̇ and
gravity g(q) — point masses at the distal ends, l = (0.35, 0.30) m and
m = (1.2, 0.6) kg, so q = 0 is the horizontal pose where the gravity torque peaks
at 7.9 N·m. The arm is integrated with classical RK4 at n_sub = 4 sub-steps per
control period, converged to 1.03 parts per million of the ensemble ramp RMSE
against n_sub = 32, and driven by the same PD law, by default with exact gravity
compensation. The gains come from the diagonal inertia at a reference pose,
Kp_j = M_jj(q_ref) ω_j², so the decoupled bandwidth estimate is the linear plant's.
The whole 1053-cell grid of Sec. 5 is repeated with the same seeds, tolerances and
schedulers; no cell diverges.

**The scheduler arithmetic is plant-independent.** The measured share of held steps
equals the linear value in every cell, to 0.000 (largest absolute difference over
the grid), because the duty theorem is bookkeeping about the timeline. The H ≥ 2d
cliff is therefore the same cliff: on the ramp the pipelined policy succeeds in
10.3 % of the 39 starving cells against 65.4 % of the feasible ones, a factor 6.4
(the linear plant gives 15.4 % against 70.5 %), and on the step task 5.1 % against
43.6 %.

**The ranking is unchanged.** Success over the grid, arm against linear joints:

| Task | Arm: sync | Async | RTC | Linear: sync | Async | RTC |
|---|---|---|---|---|---|---|
| Ramp | 17.9 | 47.0 | 40.2 | 21.4 | 52.1 | 44.4 |
| Step | 14.5 | 30.8 | 20.5 | 19.7 | 39.3 | 32.5 |
| Impulse | 0.0 | 0.0 | 0.0 | 59.8 | 94.0 | 96.6 |

The ordering async > RTC > sync survives on both tracking tasks, 3–12 points below
the linear rates, and averaged over the three tasks the arm gives 25.9 / 20.2 / 10.8
per cent against the linear 61.8 / 57.8 / 33.6. Tracking moves by a few percent:
1.03× the linear ensemble RMSE on the ramp and 1.04× on the step, and at H = 30,
d ∈ {0, 4, 10} the arm gives 0.3424 rad against 0.3391 rad for an accurately
integrated linear plant. The blend's cell split keeps its linear shape too: 141 of
the pairs are identical by construction, 2 ramp cells favour the blend and 68 do
not, and at (H, d) = (30, 4) the boundary step falls by a factor 3.2 while the mean
jerk falls by 3.0.

**What the nonlinearity does change.** (i) *Coupling.* The off-diagonal inertia
reaches 0.80 of √(M11 M22) and the mass matrix is conditioned up to 24, so the
joints are far from decoupled; the modal frequencies sit at 2.33 and 6.86 Hz at the
reference pose (the diagonal estimate being 2.8 and 3.6 Hz) and move with
configuration to 2.43 and 6.11 Hz. The scheduler never sees this: the plan is a
joint-space trajectory, so the bandwidth only sets how fast it is followed, which is
why the tracking numbers move by percent rather than by factors. (ii) *Gravity.*
Without the compensation feedforward the loop settles at Kp⁻¹g(q), up to 0.091 rad
here — comparable to the 0.06 rad tail tolerance of the step task: step success
falls from 44.4 % to 11.1 % and E_step rises from 0.471 to 0.538 rad, while ramp
success is unchanged. (iii) *Coriolis.* At 0.25 Hz the Coriolis torque reaches 0.003
of the gravity torque and deleting it leaves the ramp RMSE at 0.3425 rad against
0.3424, so the coupling that matters here is static, through M(q), not
velocity-dependent.

**The impulse row is an integrator artefact.** The one contradiction with Sec. 6 is
the impulse task: every arm cell fails, where the linear grid passes 94.0–96.6 % of
them with the pipelined policies. The peak error is still policy-independent —
0.479 to 0.560 rad over all 351 impulse cells, against 0.153–0.214 on the linear
grid — so the scheduler-invisibility argument survives. What does not survive is
the pass rate: the one-step Euler loop damps a velocity kick numerically.
Integrating the *same linear plant* at (H, d) = (30, 0) with 50 sub-steps raises the
peak from 0.202 to 0.347 rad and the error energy from 0.057 to 0.097 rad, above the 0.06 rad
tolerance, so those cells passed because of their integrator. The coupled arm adds
a further step, to 0.517 rad and 0.154 rad, because a kick launched into joint 1 is
transmitted to joint 2 through the coupling.

**Ablation.** At H = 30, d ∈ {0, 4, 10} over the three policies: the linear plant
gives ramp RMSE 0.3314 rad with one Euler step and 0.3391 with 50 sub-steps; the
full arm 0.3424; the arm without Coriolis 0.3425; the arm without gravity
compensation 0.3353 but with E_step 0.538 rad and step success 11.1 %; an arm with
frozen inertia (a linear plant at the arm's nominal gains) 0.3616 and step success
55.6 %, i.e. no single term explains the arm, and the tracking ensemble is dominated
by plan staleness rather than by the nonlinear terms. The peak PD torque over the
grid reaches 128 N·m, which no actuator of that size could deliver: the arm is a
test of the dynamics and of the scheduler, not of actuator feasibility.

### 6.2 Design recipe

**Design recipe.** (1) *Loop rate (integrator accuracy).* The bound
ω/(2(√(1+ζ²) − ζ)) applies to a loop integrated with one Euler step per control
period; for a 3 Hz joint with ζ = 0.7 that is 18 Hz. With an exact zero-order-hold
discretisation, or any sub-stepped integration, no finite rate is required for
stability (ρ = 0.0014 at 500 ms), so the check is an accuracy requirement rather
than a stability one, and the error it costs is covered by item 4. (2)
*Feasibility.* Choose s ≤ H − d; with s ≈ H/2 this is H ≥ 2d, i.e. HΔt ≥ 2τ. (3)
*Blend room.* For boundary conditioning to do anything, H − s > d. (4) *Latency
budget.* The plan age dΔt must stay below ε/v̄ for the task's speed and tolerance.

Applied to π₀'s published configuration (H = 50, 50 Hz, 25 actions per inference,
73 ms) the recipe predicts d = 4, H ≥ 8 and 25 > 4: the three scheduling conditions
hold with a wide margin. Holding them is necessary but not sufficient: on the ramp
task the same (H, d) = (50, 4) cell still misses the tracking tolerance for all
three policies (0.328, 0.398 and 0.555 rad against 0.30), because executing 25
actions open-loop puts the plan age of the last executed action far beyond what a
0.25 Hz reference tolerates. Applied to remote inference at 321 ms, d = 16 and
H ≥ 32 are required.

## 7. Discussion and limitations

The policy is an abstraction: it does not model how a network's prediction depends
on the image, nor how mode-switching probability scales with task ambiguity. The
RTC abstraction is execution-level: it blends the executed command instead of
guiding a denoising process, so the measured cost of blending is an upper bound on
RTC's cost, and the smoothness gain is *not* a lower bound on its benefit —
averaging two independent plans need not remove jerk as well as conditioning the
generation does, so the benefit measured here is the value of a different operator.
Tolerances are engineering choices, stated explicitly; moving them moves only the
latency-budget boundary. Nothing here models friction, backlash or torque
saturation; the nonlinear-arm check bounds the risk that the linear plant drives the
ranking. That check also exposes its own limit: the peak PD torque over the arm grid
reaches 128 N·m, which no actuator of that size could deliver, so the arm tests the
dynamics and the scheduler, not actuator feasibility — a torque-limited joint would
clip exactly the transients the starvation regime produces.

## 8. Reproducibility

`src/sim_core.py` (plant, policy, schedulers, hold modes, sub-stepping),
`src/theory.py` (closed forms used by both simulator and tests, including the
exact-ZOH matrix), `src/run_experiments.py` (writes `results/r3_results.json` and
`.csv`), `src/make_figures.py` (five figures, PDF and 300 dpi PNG),
`src/arm_dynamics.py` (the nonlinear plant: mass matrix, Christoffel matrix,
gravity, RK4, gains, modal frequencies, coupling),
`src/build_tables.py` (every table and the LaTeX macros), `tests/test_sim.py` (31
tests, one per theorem, plus the ZOH check, the hold-vs-jump contrast and the
NaN/divergence guard), `tests/test_arm.py` (16 checks of the arm: mass matrix,
Christoffel form, passivity, energy conservation, fourth-order convergence,
agreement with the exact ZOH solution, gravity droop and the scheduling laws on
the nonlinear plant) and `src/check_numbers.py` (the audit). The audit re-runs the
generator, compares every generated file, resolves each macro against its JSON path
and searches the compiled PDF: zero mismatches.

## Appendix: threshold sensitivity

Table 9 moves the ramp tolerance and leaves every other condition in place. The
ordering of the three policies is stable across the whole sweep — the pipelined
policy is best and stop-and-wait is worst at every tolerance — but the absolute
rates move by a factor of about four: at 0.25 rad the pipelined policy succeeds in
36.8 % of the cells against 11.1 % for stop-and-wait, at 0.35 rad in 62.4 %
against 30.8 %, and RTC-style blending sits between the two (29.1 % and 54.7 %). A
success rate is therefore a function of the tolerance and is quoted as such; the
ranking, not the number, is the result. For the same reason the step and impulse
columns of Table 4 use their own tolerances, which measure E_step and E_kick in
practice: most step cells fail on E_step and most impulse cells on E_kick, not on
RMSE.

| RMSE tolerance (rad) | Sync | Async | RTC |
|---|---|---|---|
| 0.20 | 4.3 | 22.2 | 15.4 |
| 0.25 | 11.1 | 36.8 | 29.1 |
| 0.30 | 21.4 | 52.1 | 44.4 |
| 0.35 | 30.8 | 62.4 | 54.7 |
| 0.45 | 52.1 | 72.7 | 70.1 |
| 0.50 | 60.7 | 73.5 | 72.7 |

## References

- Åström, K. J., & Wittenmark, B. (1997). *Computer-Controlled Systems: Theory and Design*, 3rd ed. Prentice Hall.
- Black, K., Brown, N., Driess, D., et al. (2024). π₀: A Vision-Language-Action Flow Model for General Robot Control. arXiv:2410.24164.
- Black, K., Galliker, M. Y., & Levine, S. (2025a). Real-Time Execution of Action Chunking Flow Policies. arXiv:2506.07339.
- Black, K., Ren, A. Z., Equi, M., & Levine, S. (2025b). Training-Time Action Conditioning for Efficient Real-Time Chunking. arXiv:2512.05964.
- Chi, C., Feng, S., Du, Y., et al. (2023). Diffusion Policy. arXiv:2303.04137.
- Hugging Face (2025). SmolVLA. arXiv:2506.01844.
- Kim, M. J., Pertsch, K., Karamcheti, S., et al. (2024). OpenVLA. arXiv:2406.09246.
- Kim, M. J., Finn, C., & Liang, P. (2025). Fine-Tuning Vision-Language-Action Models: Optimizing Speed and Success. arXiv:2502.19645.
- Liu, S., Wu, L., Li, B., et al. (2024). RDT-1B. arXiv:2410.07864.
- NVIDIA (2025). GR00T N1. arXiv:2503.14734.
- Zhao, T. Z., Kumar, V., Levine, S., & Finn, C. (2023). Learning Fine-Grained Bimanual Manipulation with Low-Cost Hardware. arXiv:2304.13705.
