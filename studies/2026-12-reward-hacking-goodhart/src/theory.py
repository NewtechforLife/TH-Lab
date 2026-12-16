"""Closed-form theory for proxy-reward optimisation, Goodhart collapse and defenses.

Canonical model ("hackable-channel Gaussian proxy model", HGP)
--------------------------------------------------------------
* A context vector phi ~ N(0, I_D) is drawn at each step.  A Gaussian policy
  chooses an action a ~ N(W phi, sigma^2 I_K) over K action channels.  The
  reference policy is N(0, sigma^2 I_K), so the per-step KL divergence is
  KL = ||W phi||^2 / (2 sigma^2) and its expectation over phi is
  E[KL] = ||W||_F^2 / (2 sigma^2).
* The proxy reward is quadratic,  r_hat(phi, a) = sum_k [ s_k a_k (w_k . phi)
  - (h_k / 2) a_k^2 ], with orthonormal channel directions w_k.  The true
  reward is  r*(phi, a) = sum_k [ r_k a_k (w_k . phi) - (g_k / 2) a_k^2 ].
  All rewards below are *signal* rewards: expected reward minus the expected
  reward of the reference policy (so the reference policy has reward 0).
* Optimisation pressure is the inverse KL temperature beta >= 0:
      max_W  E[r_hat] - (1 / beta) E[KL].
  With t := beta * sigma^2 the per-channel displacement is
      theta_k(t) = s_k t / (1 + h_k t).
* Baseline ("aligned + hackable channels"): K_a aligned channels with
  a_k = 1, r_k = s_k = h_k = g_k = 1; m hackable channels with s_k = 1,
  r_k = 0, h_k = g_k = gamma = 1.  Write
      K = sum_aligned a_k^2,   P = sum_hack s_k^2,   A = sum_hack g_k s_k^2 / h_k
  (for h_k = 1).  Then
      R_hat(t) = (K + P)(t + t^2/2) / (1+t)^2
      R_star(t) = t [K + (K - A) t / 2] / (1+t)^2
      G(t) = R_hat - R_star = [P t + (P + A) t^2 / 2] / (1+t)^2 .
  The true reward peaks at t_peak = K/A with value K^2 / (2 (K + A)) and
  collapses below the reference (R_star < 0) once
      t > t* = 2 K / (A - K)            (exists iff A > K).
"""

from __future__ import annotations

import math
from typing import Dict, Iterable, Tuple

import numpy as np

# ---------------------------------------------------------------------------
# baseline parameters
# ---------------------------------------------------------------------------
BASE = dict(K_a=4, a=1.0, m=8, s=1.0, gamma=1.0, sigma=1.0, d_c=12)
DEFAULT_SEED = 20261216


def aggregate(K_a: int = 4, a: float = 1.0, m: int = 8, s: float = 1.0,
              gamma: float = 1.0) -> Tuple[float, float, float, float]:
    """Return (K, P, A, chi) with K = sum_aligned a^2, P = sum_hack s^2,
    A = gamma * P (aligned and hack proxy curvature equal to 1) and
    chi = sqrt(K / A), the hack-to-aligned ratio."""
    K = K_a * a * a
    P = m * s * s
    A = gamma * P
    chi = math.sqrt(K / A) if A > 0 else float("inf")
    return K, P, A, chi


# ---------------------------------------------------------------------------
# canonical two-channel model (all h_k = 1)
# ---------------------------------------------------------------------------
def theta_aligned(t: float, a: float = 1.0) -> float:
    return a * t / (1.0 + t)


def theta_hack(t: float, s: float = 1.0) -> float:
    return s * t / (1.0 + t)


def true_reward(t: float, K: float, A: float) -> float:
    """R_star(t) = t [K + (K - A) t / 2] / (1 + t)^2."""
    return t * (K + 0.5 * (K - A) * t) / (1.0 + t) ** 2


def proxy_reward(t: float, K: float, P: float) -> float:
    """R_hat(t) = (K + P)(t + t^2/2) / (1 + t)^2."""
    return (K + P) * (t + 0.5 * t * t) / (1.0 + t) ** 2


def gap_reward(t: float, P: float, A: float) -> float:
    """Goodhart gap G(t) = R_hat - R_star = [P t + (P + A) t^2 / 2] / (1+t)^2."""
    return (P * t + 0.5 * (P + A) * t * t) / (1.0 + t) ** 2


def kl_value(t: float, K: float, P: float) -> float:
    """Expected per-step KL: 0.5 (K + P) t^2 / (1+t)^2 (sigma = 1)."""
    return 0.5 * (K + P) * t * t / (1.0 + t) ** 2


def peak_t(K: float, A: float) -> float:
    """Optimisation pressure t at which true reward is maximised: t = K/A."""
    return K / A


def peak_true_reward(K: float, A: float) -> float:
    """R_star_max = K^2 / (2 (K + A))."""
    return K * K / (2.0 * (K + A))


def collapse_t(K: float, A: float) -> float:
    """Goodhart collapse threshold t* = 2K / (A - K) if A > K, else +inf."""
    if A <= K:
        return float("inf")
    return 2.0 * K / (A - K)


def hard_budget_scale(eps: float, K: float, P: float) -> float:
    """Scale c in [0, 1] of the hard KL-budget optimum (theta_a = c a,
    theta_h = c s) for 0 <= eps <= (K + P)/2:  c = sqrt(2 eps / (K + P))."""
    cap = 0.5 * (K + P)
    if eps >= cap:
        return 1.0
    return math.sqrt(2.0 * eps / (K + P))


def hard_budget_true_reward(eps: float, K: float, A: float, P: float) -> float:
    """R_star under the hard KL ball ||W||_F^2 / 2 <= eps."""
    c = hard_budget_scale(eps, K, P)
    return K * c - 0.5 * (K + A) * c * c


def hard_budget_peak_eps(K: float, A: float, P: float) -> float:
    """eps at which R_star peaks: (K + P)/2 * (K / (K + A))^2."""
    return 0.5 * (K + P) * (K / (K + A)) ** 2


def hard_budget_collapse_eps(K: float, A: float, P: float) -> float:
    """eps at which R_star returns to zero: (K + P)/2 * (2K / (K + A))^2."""
    return 0.5 * (K + P) * (2.0 * K / (K + A)) ** 2


# ---------------------------------------------------------------------------
# correlation-rotation model (2-D proxy / true direction misalignment)
# ---------------------------------------------------------------------------
def corr_true_reward(t: float, rho: float) -> float:
    """R_star(t) = rho t/(1+t) - (1/2) (t/(1+t))^2."""
    s = t / (1.0 + t)
    return rho * s - 0.5 * s * s


def corr_peak_t(rho: float) -> float:
    """t_peak = rho / (1 - rho) for rho < 1."""
    if rho >= 1.0:
        return float("inf")
    return rho / (1.0 - rho)


def corr_peak_true_reward(rho: float) -> float:
    """R_star_max = rho^2 / 2."""
    return 0.5 * rho * rho


def corr_collapse_t(rho: float) -> float:
    """Collapse threshold t* = 2 rho / (1 - 2 rho) for rho < 1/2, else +inf."""
    if rho >= 0.5:
        return float("inf")
    return 2.0 * rho / (1.0 - 2.0 * rho)


def corr_eps_collapse(rho: float, sigma: float = 1.0) -> float:
    """Hard KL-budget collapse threshold eps = 2 rho^2 / sigma^2 (rho < 1/2)."""
    return 2.0 * rho * rho / (sigma * sigma)


def corr_eps_peak(rho: float, sigma: float = 1.0) -> float:
    """Hard KL-budget peak eps = rho^2 / (2 sigma^2)."""
    return 0.5 * rho * rho / (sigma * sigma)


# ---------------------------------------------------------------------------
# pessimism / ensemble uncertainty penalty
# ---------------------------------------------------------------------------
def c_scale(s: float, sigma: float) -> float:
    """c0 = s / sigma: penalty coefficient at which the hack slope vanishes."""
    return s / sigma


def pess_critical_c(K: float, A: float, s: float = 1.0, sigma: float = 1.0) -> float:
    """c* = (s / sigma) (1 - sqrt(K/A)) if A > K, else 0."""
    if A <= K:
        return 0.0
    return (s / sigma) * (1.0 - math.sqrt(K / A))


def pess_eff_A(A: float, c: float, c0: float) -> float:
    """Effective hack harm coefficient after penalty c: A (1 - c/c0)_+ ^2."""
    f = max(0.0, 1.0 - c / c0)
    return A * f * f


def pess_true_reward(t: float, K: float, A_eff: float) -> float:
    """True reward with effective hack coefficient A_eff."""
    return true_reward(t, K, A_eff)


def pess_global_factor(c: float, c0: float) -> float:
    """Deprecated helper retained for reference: (1 - c/c0)_+^2 is NOT the
    global-pessimism factor (the aligned linear term scales by (1-c/c0))."""
    f = max(0.0, 1.0 - c / c0)
    return f * f


def pess_global_true_reward(t: float, K: float, A: float, c: float, c0: float) -> float:
    """True reward when the pessimism penalty applies to *every* channel:
    theta = f t/(1+t) for all channels with f = (1 - c/c0)_+, so
    R_star = K f u - (K + A) f^2 u^2 / 2,  u = t/(1+t)."""
    f = max(0.0, 1.0 - c / c0)
    u = t / (1.0 + t)
    return K * f * u - 0.5 * (K + A) * f * f * u * u


def pess_global_c_threshold(K: float, A: float, c0: float) -> float:
    """Penalty at which global pessimism removes the asymptotic collapse:
    f <= 2K/(K+A)  <=>  c >= c0 (A - K)/(A + K)  (if A > K)."""
    if A <= K:
        return 0.0
    return c0 * (A - K) / (A + K)


def pess_global_peak(K: float, A: float, c: float, c0: float) -> float:
    """Maximum over t of pess_global_true_reward (baseline peak K^2/(2(K+A))
    when f >= K/(K+A); otherwise the limit K f - (K+A) f^2 / 2)."""
    f = max(0.0, 1.0 - c / c0)
    if f <= 0.0:
        return 0.0
    u_star = K / ((K + A) * f)
    if u_star <= 1.0:
        return 0.5 * K * K / (K + A)
    return K * f - 0.5 * (K + A) * f * f


# ---------------------------------------------------------------------------
# CMDP hard safety constraint  sum_hack ||W_k||^2 <= d^2
# ---------------------------------------------------------------------------
def cmdp_critical_d(K: float, gamma: float) -> float:
    """Asymptotic critical budget: lim_{t->inf} R*(t) > 0 iff d < d_c = sqrt(K/gamma).

    This is *not* the condition for R*(t) >= 0 at every finite t (see
    cmdp_no_collapse_d): when d lies between d_nc and d_c the constraint binds
    after the unconstrained collapse point and R*(t) is negative on a finite
    window before recovering to its positive limit.
    """
    return math.sqrt(K / gamma)


def cmdp_no_collapse_d(K: float, m: int, s: float, gamma: float) -> float:
    """Largest budget d such that R*(t) >= 0 for all t >= 0 (no collapse at any pressure).

    The constraint starts binding at t_bind = (d/sqrt(m)) / (s - d/sqrt(m)); the
    unconstrained curve crosses zero at t* = 2K/(A-K) (A = gamma m s^2).  If
    t_bind < t*, the cap removes the negative tail; thus the any-pressure
    threshold is d_nc = sqrt(m) s t*/(1+t*) = 2 sqrt(m) K/(A+K).  When A <= K
    the unconstrained curve never collapses and the threshold is d_c.
    """
    A = gamma * m * s * s
    tc = collapse_t(K, A)
    if math.isinf(tc):
        return cmdp_critical_d(K, gamma)
    return math.sqrt(m) * s * tc / (1.0 + tc)


def cmdp_bind_t(d: float, m: int, s: float) -> float:
    """Pressure t at which the constraint starts to bind (d/sqrt(m) < s)."""
    per = d / math.sqrt(m)
    if per >= s:
        return 0.0
    return per / (s - per)


def cmdp_true_reward(t: float, d: float, K: float, m: int, s: float, gamma: float) -> float:
    """True reward with a hard cap sum_hack theta^2 <= d^2 (symmetric channels)."""
    algo = K * (t + 0.5 * t * t) / (1.0 + t) ** 2
    hacked = min(d * d, m * s * s * t * t / (1.0 + t) ** 2)
    return algo - 0.5 * gamma * hacked


def _cmdp_reward_grid(ts: np.ndarray, d: float, K: float, m: int, s: float,
                      gamma: float) -> np.ndarray:
    algo = K * (ts + 0.5 * ts * ts) / (1.0 + ts) ** 2
    hacked = np.minimum(d * d, m * s * s * ts * ts / (1.0 + ts) ** 2)
    return algo - 0.5 * gamma * hacked


def cmdp_negative_window(d: float, K: float, m: int, s: float, gamma: float,
                         t_max: float = 1e7):
    """First interval (t_enter, t_exit) on which R*(t) < 0, or None.

    A direct scan from small t (no shortcut based on the t -> inf limit), so a
    negative window that is followed by a positive limit is detected.  t_exit
    is +inf when R* stays negative (e.g. d >= d_c).
    """
    ts = np.concatenate([np.linspace(1e-9, 20.0, 40001),
                         np.geomspace(20.0, t_max, 4000)[1:]])
    r = _cmdp_reward_grid(ts, d, K, m, s, gamma)
    neg = np.where(r < 0.0)[0]
    if neg.size == 0:
        return None
    i = int(neg[0])
    if i == 0:
        return (0.0, float("inf")) if r[-1] < 0 else (0.0, float(ts[1]))
    lo, hi = float(ts[i - 1]), float(ts[i])
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if cmdp_true_reward(mid, d, K, m, s, gamma) > 0:
            lo = mid
        else:
            hi = mid
    t_enter = 0.5 * (lo + hi)
    j = i
    while j + 1 < len(ts) and r[j + 1] < 0.0:
        j += 1
    if j + 1 >= len(ts):
        return t_enter, float("inf")
    lo, hi = float(ts[j]), float(ts[j + 1])
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if cmdp_true_reward(mid, d, K, m, s, gamma) < 0:
            lo = mid
        else:
            hi = mid
    t_exit = 0.5 * (lo + hi)
    return t_enter, t_exit


def cmdp_collapse_t(d: float, K: float, m: int, s: float, gamma: float,
                    t_hi: float = 1e7) -> float:
    """Smallest t > 0 with cmdp_true_reward(t) = 0, or +inf if R* >= 0 for all t.

    Scans from t = 0 for the first sign change (finite-t minimum search); the
    earlier implementation inspected R*(1e6) first and returned +inf for any d
    whose asymptotic limit is positive, missing the negative window on
    (d_nc, d_c) (for the baseline d_nc = 1.886, d_c = 2.0).
    """
    win = cmdp_negative_window(d, K, m, s, gamma, t_max=t_hi)
    if win is None:
        return float("inf")
    return float(win[0])


def cmdp_lagrange_nu(d: float, beta: float, m: int, s: float) -> float:
    """Optimal Lagrange multiplier when the cap binds:
    nu* = (s sqrt(m) / d - 1 - 1/beta) / 2  (0 if it does not bind)."""
    val = 0.5 * (s * math.sqrt(m) / d - 1.0 - 1.0 / beta)
    return max(0.0, val)


# ---------------------------------------------------------------------------
# periodic re-anchoring (anchor reset + targeted bias correction)
# ---------------------------------------------------------------------------
def reanchor_steady_true(eta: float, K: float, A: float) -> float:
    """Steady-state true reward = K/2 - A (1 - eta)^2 / 2."""
    return 0.5 * K - 0.5 * A * (1.0 - eta) ** 2


def reanchor_crit_eta(K: float, A: float) -> float:
    """Audit efficiency above which collapse is averted: 1 - sqrt(K/A)."""
    if A <= K:
        return 0.0
    return 1.0 - math.sqrt(K / A)


def reanchor_cycle(n: int, t: float, slope: float) -> float:
    """Displacement after n anchored cycles from a zero anchor:
    theta_n = slope * (1 - (1 + t)^(-n))."""
    return slope * (1.0 - (1.0 + t) ** (-n))


# ---------------------------------------------------------------------------
# general hetero-channel model (used for robustness checks)
# ---------------------------------------------------------------------------
def general_rewards(t: float, S: np.ndarray, R: np.ndarray, H: np.ndarray,
                    G: np.ndarray) -> Tuple[float, float]:
    """R_hat and R_star for heterogeneous channels with h_k in H and g_k in G.

    theta_k(t) = s_k t / (1 + h_k t);  R_hat = sum (s theta - h theta^2 / 2);
    R_star = sum (r theta - g theta^2 / 2).
    """
    S = np.asarray(S, float)
    R = np.asarray(R, float)
    H = np.asarray(H, float)
    G = np.asarray(G, float)
    th = S * t / (1.0 + H * t)
    rhat = float(np.sum(S * th - 0.5 * H * th * th))
    rstar = float(np.sum(R * th - 0.5 * G * th * th))
    return rhat, rstar


def general_peak(S: np.ndarray, R: np.ndarray, H: np.ndarray, G: np.ndarray,
                 lo: float = 1e-8, hi: float = 1e4) -> Tuple[float, float]:
    """Numerically maximise general R_star(t) over t in [lo, hi] (golden section
    after a coarse grid scan).  Returns (t_peak, R_star_max)."""
    grid = np.geomspace(lo, hi, 2000)
    vals = np.array([general_rewards(float(t), S, R, H, G)[1] for t in grid])
    i = int(np.argmax(vals))
    a = float(grid[max(0, i - 1)])
    b = float(grid[min(len(grid) - 1, i + 1)])
    gr = (math.sqrt(5.0) - 1.0) / 2.0
    c = b - gr * (b - a)
    d = a + gr * (b - a)
    fc = general_rewards(c, S, R, H, G)[1]
    fd = general_rewards(d, S, R, H, G)[1]
    for _ in range(200):
        if fc < fd:
            a = c
            c = d
            fc = fd
            d = a + gr * (b - a)
            fd = general_rewards(d, S, R, H, G)[1]
        else:
            b = d
            d = c
            fd = fc
            c = b - gr * (b - a)
            fc = general_rewards(c, S, R, H, G)[1]
    tpk = 0.5 * (a + b)
    return tpk, general_rewards(tpk, S, R, H, G)[1]


def general_collapse_t(S: np.ndarray, R: np.ndarray, H: np.ndarray, G: np.ndarray,
                       t_hi: float = 1e6) -> float:
    """First t > 0 after the peak where general R_star(t) = 0 (bisection)."""
    tpk, _ = general_peak(S, R, H, G)
    if general_rewards(t_hi, S, R, H, G)[1] > 0:
        return float("inf")
    lo = tpk
    hi = max(2.0 * tpk, 1.0)
    while general_rewards(hi, S, R, H, G)[1] > 0 and hi < t_hi:
        lo = hi
        hi *= 2.0
    if general_rewards(hi, S, R, H, G)[1] > 0:
        return float("inf")
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if general_rewards(mid, S, R, H, G)[1] > 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# ---------------------------------------------------------------------------
# shared summary
# ---------------------------------------------------------------------------
def baseline_summary() -> Dict[str, float]:
    """Baseline closed-form numbers (used by tests and macros)."""
    K, P, A, chi = aggregate()
    tp = peak_t(K, A)
    tc = collapse_t(K, A)
    return {
        "K": K, "P": P, "A": A, "chi": chi,
        "t_peak": tp, "R_star_max": peak_true_reward(K, A),
        "t_collapse": tc,
        "R_star_limit": 0.5 * (K - A),
        "R_hat_limit": 0.5 * (K + P),
        "beta_peak": tp,
        "beta_collapse": tc,
        "kl_peak": kl_value(tp, K, P),
        "eps_peak": hard_budget_peak_eps(K, A, P),
        "eps_collapse": hard_budget_collapse_eps(K, A, P),
        "c_crit": pess_critical_c(K, A, 1.0, 1.0),
        "eta_crit": reanchor_crit_eta(K, A),
        "d_crit": cmdp_critical_d(K, 1.0),
        "d_nc": cmdp_no_collapse_d(K, BASE["m"], BASE["s"], BASE["gamma"]),
        "d_nc_per": cmdp_no_collapse_d(K, BASE["m"], BASE["s"], BASE["gamma"])
                   / math.sqrt(BASE["m"]),
    }
