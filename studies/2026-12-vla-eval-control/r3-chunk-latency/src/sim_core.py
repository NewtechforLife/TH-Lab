"""CPU (numpy/scipy) simulator for chunked, latency-limited PD tracking.

Object of study
---------------
A position-controlled robot (two independent joints by default, or a 2-link
planar arm for the robustness check) driven by a *chunking* policy whose
inference takes ``d`` control steps.

Policy abstraction ("virtual VLA")
----------------------------------
At observation step ``t0`` the policy receives the joint state ``q_hat(t0)`` and
the goal ``g(t0)`` and returns a chunk of ``H`` desired joint positions

    A_j = g(t0) + exp(-(j+1) h / T_p) * (q_hat(t0) - g(t0)) + b + e_j ,
    j = 0 .. H-1

i.e. a goal-conditioned trajectory prediction that closes the observed error with
planned time constant ``T_p``, corrupted by a per-chunk mode offset
``b ~ N(0, sigma_mode^2 I)`` (chunk-to-chunk mode inconsistency) and a smooth
AR(1) action noise ``e_j``.  The chunk computed from observation ``t0`` only
becomes available at step ``t0 + d``: that is the inference latency ``tau =
d * h``.

Scheduling policies
-------------------
``sync``   stop-and-wait: execute the whole chunk, then hold the last executed
           command while the next chunk is inferred.
``async``  pipelined: execute ``s`` steps of a chunk and switch to the next
           chunk at index ``d`` the moment it arrives (hard handover).
``rtc``    pipelined plus RTC-style soft blending: the executed command is
           ``(1 - W_j) A_new[j] + W_j A_old[j - d]`` with RTC's soft mask W
           (Black et al., 2025, Eq. 5).

Timelines are deterministic given (H, s, d):

    observation of chunk k : t_k = k * s           (async/rtc),  k * (H+d) (sync)
    arrival / start        : B_k = t_k + d
    executed steps         : [B_k, B_k + s)        (async/rtc),  [B_k, B_k + H) (sync)

Randomness is drawn per (scenario, seed), so every cell is reproducible.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Dict, List, Optional, Tuple

import numpy as np

import arm_dynamics as ad
from theory import hard_mask, linear_blend_mask, rtc_soft_mask

JOINTS = 2


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
@dataclass
class SimConfig:
    strategy: str = "rtc"          # sync | async | rtc
    H: int = 20                    # prediction horizon (steps)
    d: int = 4                     # inference delay (steps)
    s_min: int = 1                 # floor on the execution horizon (steps)
    s_frac: float = 0.5            # execution horizon as a fraction of H
    n_blend: int = 0               # crossfade length of the 'blend' strategy (steps)
    h: float = 0.02                # control period (s), i.e. 50 Hz
    # joint dynamics: independent second-order joints
    M: Tuple[float, float] = (0.9, 0.5)
    omega: Tuple[float, float] = (2 * math.pi * 2.8, 2 * math.pi * 3.6)
    zeta: Tuple[float, float] = (0.75, 0.65)
    # policy
    T_p: float = 0.20
    sigma_mode: float = 0.03
    sigma_step: float = 0.006
    ar1: float = 0.85
    obs_noise: float = 0.003
    # scenario
    scenario: str = "static"       # static | moving | impulse
    T_end: float = 2.0
    goal: Tuple[float, float] = (0.8, 0.6)
    goal0: Tuple[float, float] = (0.2, 0.15)
    step_time: float = 0.5         # goal step of the static scenario (s)
    amp: Tuple[float, float] = (0.6, 0.45)
    freq: float = 0.35
    kick_time: float = 1.5
    kick_vel: float = 12.0
    q0: Tuple[float, float] = (0.2, 0.15)
    # integrator
    n_sub: int = 1                 # sub-steps of the linear plant per control period
    # nonlinear 2-link arm (plant="arm")
    arm_n_sub: int = 8             # RK4 sub-steps per control period
    arm_gravity_comp: bool = True  # PD + exact gravity compensation
    arm_inertia: str = "config"    # "config" = M(q), "const" = M(q_ref) (ablation)
    arm_coriolis: bool = True      # include C(q,dq) dq
    hold_mode: str = "hold"        # "hold" = keep the last executed command when the
                                   # chunk is exhausted (the policy the paper describes);
                                   # "chunk_end" = the legacy behaviour that applied
                                   # A_cur[H-1] (the new chunk's endpoint) instead
    # bookkeeping
    seeds: int = 20
    seed0: int = 20261215

    @property
    def steps(self) -> int:
        return int(round(self.T_end / self.h))

    def s(self) -> int:
        base = max(self.d, max(1, int(round(self.s_frac * self.H))), min(self.s_min, self.H))
        return min(self.H, base)

    def gains(self) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        M = np.array(self.M)
        om = np.array(self.omega)
        ze = np.array(self.zeta)
        return M, M * om**2, 2.0 * ze * om * M

    def arm_gains(self) -> Tuple[np.ndarray, np.ndarray]:
        """PD gains of the 2-link arm (diagonal inertia at the reference pose)."""
        return ad.nominal_gains(self.omega, self.zeta, arm=ARM, q_ref=ad.ARM_Q_REF)

    def with_(self, **kw) -> "SimConfig":
        return replace(self, **kw)


# ---------------------------------------------------------------------------
# Goal path
# ---------------------------------------------------------------------------
def goal_path(cfg: SimConfig, t: float) -> np.ndarray:
    if cfg.scenario == "static":
        return np.array(cfg.goal) if t >= cfg.step_time else np.array(cfg.goal0)
    if cfg.scenario == "impulse":
        return np.array(cfg.goal)
    w = 2 * math.pi * cfg.freq
    amp = np.array(cfg.amp)
    return amp * np.sin(w * t + np.array([0.0, math.pi / 3.0]))


# ---------------------------------------------------------------------------
# Command generation
# ---------------------------------------------------------------------------
def chunk_timeline(cfg: SimConfig) -> Dict[str, np.ndarray]:
    n = cfg.steps
    if cfg.strategy == "sync":
        period, exec_len = cfg.H + cfg.d, cfg.H
    else:
        period, exec_len = cfg.s(), cfg.s()
    starts, obs = [], []
    k = 0
    while k * period + cfg.d < n:
        starts.append(k * period + cfg.d)
        obs.append(min(k * period, n - 1))
        k += 1
    return {"period": period, "exec_len": exec_len,
            "starts": np.array(starts, dtype=int), "obs": np.array(obs, dtype=int)}


def blend_weights(cfg: SimConfig) -> np.ndarray:
    """W_j, the weight of the previous chunk at index j of the new chunk."""
    H, s, d = cfg.H, cfg.s(), cfg.d
    if cfg.strategy == "rtc":
        return rtc_soft_mask(H, s, d)
    if cfg.strategy == "async":
        return hard_mask(H, d)
    if cfg.strategy == "blend":
        return linear_blend_mask(H, s, d, cfg.n_blend)
    return np.zeros(H)


# ---------------------------------------------------------------------------
# Plant integration
# ---------------------------------------------------------------------------
def _step_linear(q, v, a, h, M, Kp, Kd, n_sub: int = 1):
    """Semi-implicit Euler update of the independent joints (matches theory.py).

    ``n_sub`` sub-steps of length ``h / n_sub`` are taken per control period.  The
    default of one sub-step is the integrator that Theorem 1 analyses; larger
    values approximate the continuous loop and are used for the integrator check
    of Sec. 6.  The command is held over the whole period in both cases.
    """
    dt = h / float(n_sub)
    for _ in range(int(n_sub)):
        v = v + (dt / M) * (Kp * (a - q) - Kd * v)
        q = q + dt * v
    return q, v


ARM_L = ad.ARM_L
ARM_M = ad.ARM_M
GRAV = ad.GRAV
ARM = ad.TwoLinkArm()


def _arm_acc(q, w, a, Kp, Kd, gravity_comp: bool = True):
    """Joint acceleration of the 2-link arm (module-level entry point)."""
    return ARM.acceleration(q, w, a, Kp, Kd, gravity_comp=gravity_comp)


def _step_arm(q, v, a, h, Kp, Kd, n_sub: int = 8, gravity_comp: bool = True,
              inertia: str = "config", coriolis: bool = True):
    """RK4 integration of the 2-link arm over one control period."""
    return ARM.step(q, v, a, h, Kp, Kd, n_sub=n_sub, gravity_comp=gravity_comp,
                    inertia=inertia, coriolis=coriolis)


# ---------------------------------------------------------------------------
# Episode
# ---------------------------------------------------------------------------
@dataclass
class EpisodeResult:
    err: np.ndarray          # (T, S, J) position error vs goal path
    q: np.ndarray            # (T, S, J)
    a: np.ndarray            # (T, S, J) executed command
    idle: np.ndarray         # (T,) True where the command is held (no fresh chunk)
    boundaries: List[int]
    diverged: bool
    tau_peak: float = 0.0    # largest |torque| applied (2-link arm only)


def simulate(cfg: SimConfig, plant: str = "linear", seed: Optional[int] = None) -> EpisodeResult:
    S, T, J = cfg.seeds, cfg.steps, JOINTS
    rng = np.random.default_rng(cfg.seed0 if seed is None else seed)
    if plant == "linear":
        M, Kp, Kd = cfg.gains()
    else:
        M = np.array(cfg.M)
        Kp, Kd = cfg.arm_gains()
    tau_peak = 0.0

    q = np.tile(np.array(cfg.q0, dtype=float), (S, 1))
    v = np.zeros((S, J))

    tl = chunk_timeline(cfg)
    starts, obs, exec_len = tl["starts"], tl["obs"], int(tl["exec_len"])
    W = blend_weights(cfg)
    s = cfg.s()

    err = np.zeros((T, S, J))
    q_hist = np.zeros((T, S, J))
    a_hist = np.zeros((T, S, J))
    idle = np.zeros(T, dtype=bool)
    boundaries: List[int] = []

    n_chunks = max(1, len(starts))
    mode = rng.normal(0.0, cfg.sigma_mode, size=(n_chunks, S, J))
    white = rng.normal(0.0, cfg.sigma_step, size=(n_chunks, S, cfg.H + 2, J))
    obs_n = rng.normal(0.0, cfg.obs_noise, size=(n_chunks, S, J))

    def make_chunk(k: int, q_obs: np.ndarray, g_obs: np.ndarray) -> np.ndarray:
        g_obs = np.broadcast_to(g_obs, q_obs.shape)
        jj = np.arange(cfg.H)
        decay = np.exp(-(jj + 1) * cfg.h / cfg.T_p)[None, :, None]
        base = g_obs[:, None, :] + decay * (q_obs - g_obs)[:, None, :]
        ar = np.zeros((S, cfg.H, J))
        acc = np.zeros((S, J))
        for j in range(cfg.H):
            acc = cfg.ar1 * acc + white[k, :, j, :]
            ar[:, j, :] = acc
        return base + mode[k][:, None, :] + ar

    def advance(t: int, a: np.ndarray) -> None:
        """Record state/command at step t, then integrate one step."""
        nonlocal tau_peak
        a_hist[t] = a
        q_hist[t] = q
        err[t] = q - goal_path(cfg, t * cfg.h)
        if plant == "linear":
            q_new, v_new = _step_linear(q, v, a, cfg.h, M, Kp, Kd, cfg.n_sub)
        else:
            tau_peak = max(tau_peak, float(np.max(np.abs(
                ARM.torque(q, v, a, Kp, Kd, cfg.arm_gravity_comp)))))
            q_new, v_new = _step_arm(q, v, a, cfg.h, Kp, Kd, n_sub=cfg.arm_n_sub,
                                     gravity_comp=cfg.arm_gravity_comp,
                                     inertia=cfg.arm_inertia,
                                     coriolis=cfg.arm_coriolis)
        if cfg.scenario == "impulse" and abs(t * cfg.h - cfg.kick_time) < 0.5 * cfg.h:
            v_new = v_new + np.array([cfg.kick_vel, 0.0])[None, :]
        q[...], v[...] = q_new, v_new

    hold = np.tile(np.array(cfg.q0, dtype=float), (S, 1))
    A_cur: Optional[np.ndarray] = None
    A_prev: Optional[np.ndarray] = None
    t = 0

    for k in range(n_chunks):
        st = int(starts[k])
        en = min(st + exec_len, T)
        while t < st and t < T:                 # waiting for the first / next chunk
            idle[t] = True
            advance(t, hold)
            t += 1
        if t >= T:
            break
        g_obs = goal_path(cfg, obs[k] * cfg.h)
        q_obs = (q_hist[obs[k]] if obs[k] < t else q) + obs_n[k]
        A_prev, A_cur = A_cur, make_chunk(k, q_obs, g_obs)
        boundaries.append(t)
        while t < en:
            i = t - st
            j = i if cfg.strategy == "sync" else cfg.d + i
            if j >= cfg.H:                       # chunk exhausted before the next arrives
                # The paper's starvation state is a *hold*: the last command that
                # was actually executed stays applied.  (The legacy branch, kept
                # only for the contrast of Sec. 6, applied A_cur[H-1] -- the
                # endpoint of a chunk that was never executed.)
                a = hold if cfg.hold_mode == "hold" else A_cur[:, cfg.H - 1, :]
                idle[t] = True
            elif (cfg.strategy in ("async", "rtc", "blend") and A_prev is not None
                  and i + s < cfg.H):
                w = W[j]
                a = (1.0 - w) * A_cur[:, j, :] + w * A_prev[:, i + s, :]
            else:
                a = A_cur[:, j, :]
            hold = a
            advance(t, a)
            t += 1

    while t < T:                                  # tail
        idle[t] = True
        advance(t, hold)
        t += 1

    # A non-finite state must count as divergence: comparing NaN with a
    # threshold is False, so the old test silently reported a NaN run as stable.
    finite = np.isfinite(q_hist)
    diverged = bool((not finite.all()) or np.any(np.abs(q_hist[finite]) > 10.0))
    err = np.where(np.isfinite(err), np.clip(err, -1e3, 1e3), np.nan)
    return EpisodeResult(err=err, q=q_hist, a=a_hist,
                         idle=idle, boundaries=boundaries, diverged=diverged,
                         tau_peak=tau_peak)


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------
SUCCESS_TOL: Dict[str, Dict[str, float]] = {
    "static": {"rms": 0.60, "max": 1.00, "tail": 0.06, "e_step": 0.40, "settle_tol": 0.06},
    "moving": {"rms": 0.30, "max": 99.0, "tail": 0.60},
    "impulse": {"rms": 0.20, "max": 0.55, "tail": 0.06, "e_kick": 0.06},
}
METRIC_WINDOW = {"static": (0.5, None), "moving": (0.5, None), "impulse": (0.3, None)}
JERK_WINDOW = 6


def metrics(cfg: SimConfig, ep: EpisodeResult) -> Dict[str, float]:
    h, T = cfg.h, cfg.steps
    w0 = int(round(METRIC_WINDOW[cfg.scenario][0] / h))
    pos = np.linalg.norm(ep.err, axis=2)              # (T, S)
    pos_mean = pos.mean(axis=1)                       # ensemble-mean trace
    win = pos[w0:]
    rms = float(np.sqrt(np.mean(win**2)))
    max_err = float(np.max(win))
    final = float(np.mean(pos[-1]))
    rms_tail = float(np.sqrt(np.mean(pos[int(0.75 * T):] ** 2)))

    a = ep.a
    j3 = (a[3:] - 3 * a[2:-1] + 3 * a[1:-2] - a[:-3]) / h**3
    jerk_mean = float(np.mean(np.abs(j3)))
    jerk_peak = float(np.max(np.abs(j3)))
    step_change = np.abs(np.diff(a, axis=0)) / h
    jump_mean = float(np.mean(step_change[w0:]))
    jump_max = float(np.max(step_change[w0:]))

    accel = np.abs(np.diff(a, 2, axis=0)) / h**2
    accel_mean = float(np.mean(accel))

    bjerk, bjump = [], []
    for b in ep.boundaries:
        lo, hi = max(1, b), min(T - 3, b + JERK_WINDOW)
        if hi <= lo + 3:
            continue
        bjump.append(float(np.max(np.abs(np.diff(a[lo - 1:hi], axis=0)) / h)))
        seg3 = (a[lo + 2:hi] - 3 * a[lo + 1:hi - 1] + 3 * a[lo:hi - 2] - a[lo - 1:hi - 3]) / h**3
        bjerk.append(float(np.max(np.abs(seg3))))
    boundary_jump = float(np.mean(bjump)) if bjump else float("nan")
    boundary_jerk = float(np.mean(bjerk)) if bjerk else float("nan")

    settle_time = float("nan")
    e_step = float("nan")
    if cfg.scenario == "static":
        tol = SUCCESS_TOL["static"]["settle_tol"]
        i0 = int(round(cfg.step_time / h))
        i1 = min(T, i0 + int(round(0.6 / h)))
        e_step = float(np.mean(pos_mean[i0:i1]))
        for idx in range(i0, T - 8):
            if np.all(pos_mean[idx:idx + 8] < tol):
                settle_time = (idx - i0) * h
                break

    recovery_time = float("nan")
    peak_after_kick = float("nan")
    e_kick = float("nan")
    if cfg.scenario == "impulse":
        tk = int(round(cfg.kick_time / h))
        after = pos[tk:]
        peak_after_kick = float(np.max(after))
        e_kick = float(np.mean(pos_mean[tk:min(T, tk + int(round(0.5 / h)))]))
        base = float(np.mean(pos_mean[max(0, tk - int(0.3 / h)):tk]))
        tol_rec = max(0.06, 1.3 * base)
        for idx in range(len(after) - 5):
            if np.all(pos_mean[tk + idx:tk + idx + 5] < tol_rec):
                recovery_time = (idx + 1) * h
                break

    tol = SUCCESS_TOL[cfg.scenario]
    success = bool((not ep.diverged) and rms < tol["rms"] and max_err < tol["max"]
                   and rms_tail < tol["tail"])
    if cfg.scenario == "static":
        success = success and e_step == e_step and e_step < tol["e_step"]
    if cfg.scenario == "impulse":
        success = success and e_kick == e_kick and e_kick < tol["e_kick"]
    return {
        "rms": rms, "rms_tail": rms_tail, "max_err": max_err, "final_err": final,
        "jerk_mean": jerk_mean, "jerk_peak": jerk_peak,
        "accel_mean": accel_mean,
        "jump_mean": jump_mean, "jump_max": jump_max,
        "boundary_jump": boundary_jump, "boundary_jerk": boundary_jerk,
        "idle_frac": float(np.mean(ep.idle)),
        "idle_frac_ss": float(np.mean(ep.idle[cfg.d:])) if cfg.steps > cfg.d else 0.0,
        "settle_time": settle_time, "recovery_time": recovery_time,
        "e_step": e_step, "e_kick": e_kick,
        "peak_after_kick": peak_after_kick,
        "tau_peak": float(ep.tau_peak),
        "success": float(success), "diverged": float(ep.diverged),
    }


def run_cell(strategy: str, H: int, d: int, scenario: str, seeds: int = 20,
             plant: str = "linear", **kw) -> Dict[str, float]:
    cfg = SimConfig(strategy=strategy, H=H, d=d, scenario=scenario, seeds=seeds, **kw)
    m = metrics(cfg, simulate(cfg, plant=plant))
    m.update({"strategy": strategy, "H": H, "d": d, "scenario": scenario,
              "s": cfg.s(), "tau_ms": round(1000.0 * d * cfg.h, 6), "seeds": seeds,
              "plant": plant})
    return m
