"""Closed-form theory for chunked, latency-limited PD tracking.

All results here are used both by the simulator (src/sim_core.py) and by the
unit tests (tests/test_sim.py), so that every proposition in the manuscript is
checked against the same object the simulator integrates.

Notation
--------
h   : control period (s)                  = 1 / f_ctrl
w   : undamped natural frequency (rad/s)  = sqrt(Kp / M)
z   : damping ratio                       = Kd / (2 sqrt(Kp M))
Phi : 2x2 closed-loop error-state matrix of the sampled PD loop
rho : spectral radius of Phi (discrete-time stability: rho < 1)
H   : prediction horizon (steps)
s   : execution horizon (steps)
d   : inference delay (steps)             = floor(tau / h)
"""

from __future__ import annotations

import math

import numpy as np


# ----------------------------------------------------------------------------
# Discrete-time PD loop
# ----------------------------------------------------------------------------
def closed_loop_matrix(omega: float, zeta: float, h: float) -> np.ndarray:
    """Error-state matrix of the sampled PD loop *as the simulator integrates it*.

    Plant (semi-implicit / symplectic Euler, one integration step per control
    period)::

        v_{k+1} = v_k + h/M * ( -Kp (q_k - a_k) - Kd v_k )
        q_{k+1} = q_k + h v_{k+1}

    With a_k held constant, the error state z = [q - a, v] obeys z_{k+1} = Phi z.

    Scope: Phi is the one-step integrator, not the exact zero-order-hold
    discretisation of the continuous loop (``zoh_matrix`` below).  The stable
    region of Phi is a property of this integrator; the exact-ZOH loop is stable
    at every period, and the simulator's ``n_sub`` sub-stepping reproduces that.
    """
    w2 = omega * omega
    return np.array(
        [
            [1.0 - h * h * w2, h * (1.0 - 2.0 * h * zeta * omega)],
            [-h * w2, 1.0 - 2.0 * h * zeta * omega],
        ]
    )


def spectral_radius(omega: float, zeta: float, h: float) -> float:
    """rho(Phi): < 1 iff the sampled loop is asymptotically stable."""
    ev = np.linalg.eigvals(closed_loop_matrix(omega, zeta, h))
    return float(np.max(np.abs(ev)))


def critical_ratio(zeta: float) -> float:
    """s*(zeta) such that the loop is stable iff h * omega < s*(zeta).

    Derived from the Jury conditions for Phi: with T = trace, D = det,
        D = 1 - 2 h z w,                 |D| < 1        -> h w < 1/z
        1 - T + D = h^2 w^2 > 0                          (always, Kp > 0)
        1 + T + D = 4 - 2 h z w - h^2 w^2 > 0
    Writing u = h w and dividing the last condition by 1/2 yields
        u^2 + 4 z u - 4 < 0   ->   u < 2 (sqrt(1 + z^2) - z),
    which is tighter than u < 1/z for every z > 0, hence the binding condition.
    """
    return 2.0 * (math.sqrt(1.0 + zeta * zeta) - zeta)


def critical_period(omega: float, zeta: float) -> float:
    """Largest control period (s) for which the one-step Euler loop is stable.

    This is a bound on the integrator of Eq. (2) (one forward-Euler step per
    control period), not on the continuous plant: see ``zoh_spectral_radius``.
    """
    return critical_ratio(zeta) / omega


def stability_margin(omega: float, zeta: float, h: float) -> float:
    """1 - h/h*: positive means stable, negative means unstable."""
    return 1.0 - h / critical_period(omega, zeta)


# ----------------------------------------------------------------------------
# Exact zero-order-hold loop (integrator check)
# ----------------------------------------------------------------------------
def continuous_loop_matrix(omega: float, zeta: float) -> np.ndarray:
    """State matrix of the *continuous* PD position loop on the error state.

    With q'' = -w^2 (q - a) - 2 z w q' and the command a held,
        d/dt [q - a, q'] = [[0, 1], [-w^2, -2 z w]] [q - a, q'].
    """
    return np.array([[0.0, 1.0], [-omega * omega, -2.0 * zeta * omega]])


def zoh_matrix(omega: float, zeta: float, h: float) -> np.ndarray:
    """Exact zero-order-hold discretisation exp(A h) of the continuous loop.

    This is the sampled-data loop a real drive implements (MuJoCo, for instance,
    sub-steps at 500 Hz); compare with ``closed_loop_matrix``, which is the
    one-step semi-implicit Euler integrator used by the simulator.
    """
    from scipy.linalg import expm

    return expm(continuous_loop_matrix(omega, zeta) * h)


def zoh_spectral_radius(omega: float, zeta: float, h: float) -> float:
    """Spectral radius of the exact-ZOH loop: exp(Re(lambda) h) < 1 for all h>0.

    Every eigenvalue of the exact discretisation is exp(lambda_i h) with
    Re(lambda_i) < 0, so a sampled continuous loop that is stable in continuous
    time is stable at *every* sampling period.  Theorem 1 therefore bounds the
    integrator, not the physics.
    """
    ev = np.linalg.eigvals(zoh_matrix(omega, zeta, h))
    return float(np.max(np.abs(ev)))


def zoh_critical_period(omega: float, zeta: float) -> float:
    """No finite critical period exists for the exact-ZOH loop (returns inf)."""
    return float("inf")


# ----------------------------------------------------------------------------
# Chunk scheduling
# ----------------------------------------------------------------------------
def rtc_soft_mask(H: int, s: int, d: int) -> np.ndarray:
    """RTC soft mask W_i (Black et al., 2025, Eq. 5).

    W_i = 1                      for i < d                (frozen: will execute)
    W_i = c_i (e^{c_i} - 1)/(e-1) for d <= i < H - s       (exponentially decayed)
    W_i = 0                      for i >= H - s            (beyond previous chunk)

    with c_i = (H - s - i) / (H - s - d + 1).  W_i is the weight of the previous
    chunk's action at index i; the executed command is (1 - W_i) a_new + W_i a_old.
    """
    W = np.zeros(H)
    span = H - s
    if span <= d:
        # No intermediate region; hard mask (degenerate RTC).
        W[:d] = 1.0
        return W
    for i in range(H):
        if i < d:
            W[i] = 1.0
        elif i < span:
            c = (span - i) / (span - d + 1.0)
            W[i] = c * (math.exp(c) - 1.0) / (math.e - 1.0)
        else:
            W[i] = 0.0
    return W


def hard_mask(H: int, d: int) -> np.ndarray:
    """Naive asynchronous handover: freeze d actions, then switch abruptly."""
    W = np.zeros(H)
    W[: min(d, H)] = 1.0
    return W


def mask_max_increment(W: np.ndarray) -> float:
    """max_i |W_i - W_{i-1}|: the largest one-step change of the blend weight."""
    if len(W) < 2:
        return 1.0
    return float(np.max(np.abs(np.diff(W))))


def linear_blend_mask(H: int, s: int, d: int, n_blend: int) -> np.ndarray:
    """Linear crossfade of length n_blend starting at index d.

    n_blend = 0 reproduces the hard switch of the naive asynchronous policy;
    larger n_blend spreads the mode change over more steps (at the cost of a
    longer deviation from the new plan).
    """
    W = np.zeros(H)
    W[: min(d, H)] = 1.0
    span = H - s
    for i in range(d, min(d + n_blend, span)):
        W[i] = 1.0 - (i - d + 1.0) / n_blend
    return W


def realtime_feasible(H: int, s: int, d: int) -> bool:
    """RTC feasibility condition d <= s <= H - d (Black et al., 2025, Sec. 2)."""
    return d <= s <= H - d


def planned_horizon(H: int, d: int, s_min: int = 1, s_frac: float = 0.5) -> int:
    """Execution horizon of the asynchronous policies (same rule as SimConfig.s)."""
    base = max(d, max(1, int(round(s_frac * H))), min(s_min, H))
    return min(H, base)


def duty_sync(H: int, d: int) -> float:
    """Fraction of steps that move the reference under stop-and-wait.

    Inference is launched at the chunk boundary and takes d steps; the robot
    holds the last command meanwhile, so a cycle of H executed steps costs
    H + d steps: duty = H / (H + d).
    """
    return H / float(H + d)


def duty_async(H: int, d: int, s: int) -> float:
    """Fraction of steps with a fresh action under the pipelined policy.

    The chunk of the next cycle is launched s - d steps after the current one
    started, so it is available exactly when the s executed steps run out iff
    d <= H - s.  When d > H - s the chunk has no index d to execute and the
    controller holds the last action, so the idle share is 1 - (H - d)/s.
    """
    s = max(s, d)
    if s <= H - d:
        return 1.0
    return max(0.0, min(1.0, (H - d) / float(s)))


def throughput_gain(H: int, d: int) -> float:
    """Speed-up of a starvation-free pipeline over stop-and-wait."""
    return 1.0 / duty_sync(H, d) if duty_sync(H, d) > 0 else float("inf")


# ----------------------------------------------------------------------------
# Error and smoothness bounds
# ----------------------------------------------------------------------------
def plan_age_lag(age_steps: float, h: float, speed: float) -> float:
    """First-order (staleness) term of the tracking error for a stale plan.

    If the executed setpoint is the reference sampled L steps earlier and the
    loop settles onto that setpoint within a chunk, the error to the true
    reference is r(t - L h) - r(t) = -L h v + O((L h)^2), i.e. bounded by
    L h * v for a reference of speed v.
    """
    return age_steps * h * speed


def curvature_term(age_steps: float, h: float, accel: float) -> float:
    """Second-order (curvature) term of the same expansion."""
    return 0.5 * accel * (age_steps * h) ** 2


def boundary_jump_expectation(sigma_mode: float) -> float:
    """E|a_new - a_old| for two independently drawn chunk modes ~ N(0, s^2)."""
    return sigma_mode * math.sqrt(2.0) * math.sqrt(2.0 / math.pi)


def jerk_amplitude(jump: float, h: float) -> float:
    """Peak third difference of a step of size `jump` in the command: jump / h^3."""
    return jump / h**3
