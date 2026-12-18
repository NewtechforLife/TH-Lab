"""Environment 1 — continuous-time vigilance / automation-bias dynamics.

Integrates the deterministic core (plus small Euler-Maruyama noise) over a shift:

    dx/dt = kappa x (1-x) [ (1-b) v(x, lam) - theta ]
    db/dt = lam [ alpha_b (1-x)(1-b) - gamma_b x (1-p) b ]
    dF/dt = alpha_f lam(t) - rho_f F,   x <= 1 - F   (when fatigue is on)

where v(x, lam) = x/(x + lam T) and theta = (c + p D)/S.  The noise is tiny
(sigma = 0.02 per sqrt hour on x and b) so the same seeds trace the same path but
the stochastic runs are not identical.

The environment knows nothing about the closed-form thresholds: it only steps the
three ODEs.  `experiments.py` compares the measured late-window state with the
closed forms in `theory.py`.
"""

from __future__ import annotations

import numpy as np

from theory import Params


def simulate(hyper: dict, n_seeds: int, seed: int) -> dict:
    """Run one condition over ``n_seeds`` seeds.

    hyper keys: lam, prec (p), q (may be None), b (fixed bias), bias_dyn (bool),
                b0, x0, fatigue (bool), cooldown_r, horizon, dt, kappa, noise.
    Returns per-seed arrays: x_end, b_end, F_end, x_trace (mean over seeds).
    """
    p = Params()
    lam = float(hyper["lam"])
    prec = float(hyper["prec"])
    b_fixed = hyper.get("b", 0.0)
    bias_dyn = bool(hyper.get("bias_dyn", False))
    fatigue = bool(hyper.get("fatigue", False))
    cooldown_r = float(hyper.get("cooldown_r", 0.0))
    horizon = float(hyper.get("horizon", 40.0))
    dt = float(hyper.get("dt", 0.01))
    kappa = float(hyper.get("kappa", p.kappa))
    noise = float(hyper.get("noise", 0.002))
    x0 = float(hyper.get("x0", 0.95))
    b0 = float(hyper.get("b0", 0.0 if not bias_dyn else 0.05))

    nu = p.nu
    pi = p.pi
    D = p.D
    F_cost = p.F
    c = p.c
    T = p.T
    s = prec * D + (1.0 - prec) * F_cost
    th = (c + prec * D) / s

    rng = np.random.default_rng(seed)
    S = n_seeds
    x = np.full(S, x0, dtype=float)
    b = np.full(S, b_fixed if not bias_dyn else b0, dtype=float)
    F = np.zeros(S, dtype=float)

    steps = int(round(horizon / dt))
    sqrt_dt = np.sqrt(dt)
    tail_start = int(0.8 * steps)

    x_tail = np.zeros(S)
    b_tail = np.zeros(S)
    F_tail = np.zeros(S)
    xraw_tail = np.zeros(S)
    n_tail = 0
    x_peak = np.zeros(S)

    for k in range(steps):
        t = k * dt
        v = x / (x + lam * T)
        delta = (1.0 - b) * v - th
        dx = kappa * x * (1.0 - x) * delta * dt
        if noise > 0:
            dx = dx + noise * sqrt_dt * rng.standard_normal(S)
        x = np.clip(x + dx, 0.0, 1.0)
        if fatigue:
            # the fatigue ceiling caps the attention share the approver can sustain
            x = np.minimum(x, np.maximum(0.0, 1.0 - F))

        if bias_dyn:
            db = lam * (p.alpha_b * (1.0 - x) * (1.0 - b)
                        - p.gamma_b * x * (1.0 - prec) * b) * dt
            if noise > 0:
                db = db + noise * sqrt_dt * rng.standard_normal(S)
            b = np.clip(b + db, 0.0, 1.0)

        if fatigue:
            on_duty = 1.0
            if cooldown_r > 0.0:
                phase = (t % 1.0) / 1.0
                on_duty = 1.0 if phase < (1.0 - cooldown_r) else 0.0
            dF = (p.alpha_f * lam * on_duty - p.rho_f * F) * dt
            F = np.clip(F + dF, 0.0, 1.0)

        x_peak = np.maximum(x_peak, x)
        if k >= tail_start:
            x_tail += x
            xraw_tail += x
            b_tail += b
            F_tail += F
            n_tail += 1

    return {
        "x_end": (x_tail / max(n_tail, 1)).tolist(),
        "x_raw_end": (xraw_tail / max(n_tail, 1)).tolist(),
        "b_end": (b_tail / max(n_tail, 1)).tolist(),
        "F_end": (F_tail / max(n_tail, 1)).tolist(),
        "x_final": x.tolist(),
        "x_peak": x_peak.tolist(),
    }


def simulate_ramp(hyper: dict, n_seeds: int, seed: int) -> dict:
    """A slow dose ramp: lam rises from lam_start to lam_peak over t_up, then falls
    back to lam_start over t_down.  Records the alert rate at which the mean x first
    crosses 0.5 on the way up, and the final x after the ramp down (hysteresis)."""
    p = Params()
    prec = float(hyper["prec"])
    lam_start = float(hyper["lam_start"])
    lam_peak = float(hyper["lam_peak"])
    t_up = float(hyper["t_up"])
    t_down = float(hyper["t_down"])
    dt = float(hyper.get("dt", 0.01))
    noise = float(hyper.get("noise", 0.002))
    x0 = float(hyper.get("x0", 0.95))
    b0 = float(hyper.get("b0", 0.0))
    bias_dyn = bool(hyper.get("bias_dyn", False))

    D, F_cost, c, T = p.D, p.F, p.c, p.T
    s = prec * D + (1.0 - prec) * F_cost
    th = (c + prec * D) / s
    sqrt_dt = np.sqrt(dt)
    rng = np.random.default_rng(seed)
    S = n_seeds
    x = np.full(S, x0)
    b = np.full(S, b0)
    steps_up = int(round(t_up / dt))
    steps_down = int(round(t_down / dt))

    lam_grid = []
    x_curve = []
    lam_cross = None
    for k in range(steps_up + steps_down):
        if k < steps_up:
            lam = lam_start + (lam_peak - lam_start) * k / max(steps_up - 1, 1)
        else:
            lam = lam_peak + (lam_start - lam_peak) * (k - steps_up) / max(steps_down - 1, 1)
        v = x / (x + lam * T)
        dx = p.kappa * x * (1.0 - x) * ((1.0 - b) * v - th) * dt
        if noise > 0:
            dx = dx + noise * sqrt_dt * rng.standard_normal(S)
        x = np.clip(x + dx, 0.0, 1.0)
        if bias_dyn:
            db = lam * (p.alpha_b * (1.0 - x) * (1.0 - b)
                        - p.gamma_b * x * (1.0 - prec) * b) * dt
            b = np.clip(b + db, 0.0, 1.0)
        if k < steps_up:
            mx = float(np.mean(x))
            if lam_cross is None and mx < 0.5:
                lam_cross = lam
        if k % 50 == 0:
            lam_grid.append(lam)
            x_curve.append(float(np.mean(x)))
    return {
        "lam_cross_up": lam_cross if lam_cross is not None else float("nan"),
        "x_final": x.tolist(),
        "lam_grid": lam_grid,
        "x_curve": x_curve,
    }
