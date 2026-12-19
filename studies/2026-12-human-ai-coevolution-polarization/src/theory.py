"""Closed-form theory for Study 16 — human–AI co-evolution feedback.

Model (two symmetric camps; x in [0,1] is a user's alignment with the user's own camp,
a >= 0 is the recommendation bias the AI produces for that camp).

At turn t:

    a_t      = (1-gamma) a_{t-1} + gamma [ nu0 m_t + (1-b) nu2 m_t^3 ] + noise
    x_{i,t+1}= (1-alpha) x_{i,t}
               + alpha tanh( beta*(1-c) x_{i,t} + delta*(1-d) a_t
                              - (eta + e*chi) x_{i,t} + noise )

with m_t = N^{-1} sum_i x_{i,t} the camp mean.  The four interventions are the
strengths in [0,1]:

    d  diversity injection      (dilutes the AI recommendation delivered to the user)
    e  exposure balancing       (adds cross-cutting exposure e*chi to the field)
    c  confidence decay         (decays the confirmation-bias weight beta -> beta(1-c))
    b  echo-chamber blocking    (removes the engagement amplification nu2 -> (1-b) nu2)

In the deterministic mean field (noise 0, all users equal, a = nu0 m + (1-b) nu2 m^3)
the fixed point obeys the single scalar equation

    m = tanh(c0 m + c2 m^3)

    c0 = beta(1-c) + delta(1-d) nu0 - eta - e chi        (linear loop gain R)
    c2 = delta(1-d)(1-b) nu2                              (engagement amplification)

All closed forms used by the tables and the manuscript live here.  The loop gain
R = c0 has its pitchfork threshold at R_c = 1.  Everything else (fold curve, escape
threshold, intervention thresholds, KKT mix) is written in terms of (c0, c2).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Dict, List, Optional, Tuple


# ----------------------------------------------------------------- parameters
@dataclass(frozen=True)
class Params:
    """Baseline parameters (all dimensionless)."""

    # --- human side
    beta: float = 0.50        # confirmation-bias susceptibility
    alpha: float = 0.30       # per-turn user update rate
    # --- AI side
    delta: float = 0.60       # weight of the AI recommendation in the user field
    nu0: float = 0.90         # linear personalisation (echo) gain
    nu2: float = 1.20         # engagement amplification (cubic) gain
    gamma: float = 1.0        # per-turn AI adaptation rate (1 = instant)
    # --- cross-cutting exposure
    eta: float = 0.10         # baseline cross-cutting exposure
    chi: float = 0.40         # effectiveness of exposure balancing
    # --- cost-diversity KKT (session model)
    c_d: float = 0.50         # cost per unit diversity injection
    c_e: float = 0.12         # cost per unit exposure balancing
    c_c: float = 0.18         # cost per unit confidence decay
    c_b: float = 0.75         # cost per unit echo-chamber blocking
    m_d: float = 3.0          # session slots carrying diversity injection
    m_e: float = 5.0          # session slots carrying exposure balancing
    m_c: float = 2.0          # session slots carrying confidence decay
    m_b: float = 6.0          # session slots carrying echo-chamber blocking
    budget: float = 0.50      # baseline budget for the KKT vignette
    # --- bias-amplification vignette (external field h)
    h_field: float = 0.02     # small external exposure asymmetry

    def with_(self, **kw) -> "Params":
        return replace(self, **kw)

    def check(self) -> None:
        assert 0.0 < self.beta < 4.0
        assert 0.0 < self.alpha <= 1.0
        assert self.delta > 0.0 and self.nu0 > 0.0 and self.nu2 >= 0.0
        assert 0.0 < self.gamma <= 1.0
        assert self.eta >= 0.0 and self.chi > 0.0
        assert self.c_d > 0.0 and self.c_e > 0.0 and self.c_c > 0.0 and self.c_b > 0.0
        assert self.m_d > 1.0 and self.m_e > 1.0 and self.m_c > 1.0 and self.m_b > 1.0
        assert 0.0 <= self.budget < self.c_d + self.c_e + self.c_c + self.c_b
        assert self.h_field > 0.0


BASE = Params()
# two off-baseline parameter points used by the verifiers and formula claims
ALT1 = BASE.with_(beta=0.50, delta=0.625, nu0=0.80, nu2=1.40, eta=0.06, chi=0.35,
                  alpha=0.45, gamma=1.0, c_d=0.42, c_e=0.16, c_c=0.22, c_b=0.65,
                  m_d=3.0, m_e=4.0, m_c=2.5, m_b=4.5, budget=0.60, h_field=0.03)
ALT2 = BASE.with_(beta=0.45, delta=0.50, nu0=1.05, nu2=1.60, eta=0.10, chi=0.55,
                  alpha=0.20, gamma=1.0, c_d=0.55, c_e=0.15, c_c=0.14, c_b=0.70,
                  m_d=4.0, m_e=3.5, m_c=2.5, m_b=5.0, budget=0.40, h_field=0.015)
# a high-coupling point above the pitchfork line (for the onset thresholds)
HIGH = BASE.with_(beta=0.60)


# ----------------------------------------------------------------- loop gain / gains
def c0_of(P: Params, d: float = 0.0, e: float = 0.0, c: float = 0.0, b: float = 0.0) -> float:
    """Linear loop gain R = beta(1-c) + delta(1-d) nu0 - eta - e chi."""
    return P.beta * (1.0 - c) + P.delta * (1.0 - d) * P.nu0 - P.eta - e * P.chi


def c2_of(P: Params, d: float = 0.0, e: float = 0.0, c: float = 0.0, b: float = 0.0) -> float:
    """Engagement amplification c2 = delta(1-d)(1-b) nu2."""
    return P.delta * (1.0 - d) * (1.0 - b) * P.nu2


def gains(P: Params, d: float = 0.0, e: float = 0.0, c: float = 0.0, b: float = 0.0) -> Tuple[float, float]:
    return c0_of(P, d, e, c, b), c2_of(P, d, e, c, b)


RC = 1.0   # critical loop gain (pitchfork line)


# ----------------------------------------------------------------- fixed points
def fixed_point_residual(x: float, c0: float, c2: float) -> float:
    """m = tanh(c0 m + c2 m^3) written as artanh(m) - c0 m - c2 m^3 (exact on [0,1))."""
    if x <= 0.0:
        return 0.0 if c0 >= 1.0 else 0.0
    if x >= 1.0:
        return math.inf
    return math.atanh(x) - c0 * x - c2 * x * x * x


def _artanh_over_x(x: float) -> float:
    """artanh(x)/x evaluated without cancellation for small x (series x < 1e-3)."""
    if x < 1e-3:
        x2 = x * x
        return 1.0 + x2 * (1.0 / 3.0 + x2 * (1.0 / 5.0 + x2 * (1.0 / 7.0 + x2 / 9.0)))
    return math.atanh(x) / x


def _h_of_x(x: float, c0: float, c2: float) -> float:
    """H(x) = artanh(x)/x - c0 - c2 x^2, with H(0) = 1 - c0.  Nonzero roots of H are
    the nonzero fixed points.  H(1-) = +inf.

    For small x the series artanh(x)/x = 1 + x^2/3 + x^4/5 + ... is evaluated without
    the leading 1 so that H at c0 = 1 is not lost to round-off."""
    if x <= 0.0:
        return 1.0 - c0
    if x >= 1.0:
        return math.inf
    if x < 1e-2:
        x2 = x * x
        tail = x2 * (1.0 / 3.0 + x2 * (1.0 / 5.0 + x2 * (1.0 / 7.0 + x2 / 9.0)))
        return (1.0 - c0) + tail - c2 * x2
    return _artanh_over_x(x) - c0 - c2 * x * x


def positive_roots(c0: float, c2: float, n_grid: int = 4000) -> List[float]:
    """All positive roots x in (0,1) of x = tanh(c0 x + c2 x^3), sorted ascending.

    Scans H(x) = artanh(x)/x - c0 - c2 x^2 on a grid that is dense near 0 (where the
    subcritical roots live near the tricritical line) and bisects every sign change.
    """
    if c2 < 0.0:
        raise ValueError("c2 must be non-negative")
    xs = [10.0 ** (-9 + 9 * i / 600) for i in range(0, 601)]
    xs = xs[:-1] + [1e-9 + (1.0 - 1e-9) * i / (n_grid - 600) for i in range(1, n_grid - 599)]
    xs = sorted(set(xs))
    xs = [x for x in xs if x < 1.0 - 1e-13] + [1.0 - 1e-13]
    vals = [_h_of_x(x, c0, c2) for x in xs]
    roots: List[float] = []
    # near-zero root: H(0) = 1 - c0
    h0 = 1.0 - c0
    if (h0 > 0.0) != (vals[0] > 0.0) and abs(h0) > 1e-15:
        roots.append(0.0)
    for i in range(len(xs) - 1):
        a, b = vals[i], vals[i + 1]
        if a == 0.0 or b == 0.0:
            continue
        if (a > 0.0) != (b > 0.0):
            lo, hi = xs[i], xs[i + 1]
            flo = a
            for _ in range(200):
                mid = 0.5 * (lo + hi)
                fm = _h_of_x(mid, c0, c2)
                if fm == 0.0:
                    lo = hi = mid
                    break
                if (fm > 0.0) == (flo > 0.0):
                    lo, flo = mid, fm
                else:
                    hi = mid
            r = 0.5 * (lo + hi)
            if r > 0.0:
                roots.append(r)
    # dedupe (roots that sit on a grid point or are found twice)
    roots = sorted(roots)
    out: List[float] = []
    for r in roots:
        if not out or abs(r - out[-1]) > 1e-9:
            out.append(r)
    return out


def branch_stable(x: float, c0: float, c2: float) -> bool:
    """Stability of a fixed point of the (timing-consistent) deterministic mean-field
    recursion: F'(m) = 1 - alpha + alpha (1-m^2)(c0 + 3 c2 m^2), stable iff
    (1-m^2)(c0 + 3 c2 m^2) < 1 and F' > -1 (always true for alpha <= 1)."""
    if x == 0.0:
        return c0 < 1.0
    return (1.0 - x * x) * (c0 + 3.0 * c2 * x * x) < 1.0


def branches(c0: float, c2: float) -> Dict[str, object]:
    """Fixed-point structure of m = tanh(c0 m + c2 m^3).

    Returns the positive roots with their stability, the high (stable) branch, the low
    (unstable separatrix) branch if the origin is stable, and whether the locked-in
    state exists.
    """
    pos = positive_roots(c0, c2)
    stab = [branch_stable(x, c0, c2) for x in pos]
    high = None
    low = None
    for x, s in zip(pos, stab):
        if s:
            high = x          # largest stable root
    for x, s in zip(pos, stab):
        if not s:
            low = x
            break
    zero_stable = c0 < 1.0
    return {"roots": pos, "stable": stab, "x_hi": high, "x_lo": low,
            "zero_stable": zero_stable, "locked_in": high is not None,
            "bistable": (high is not None) and zero_stable}


def stable_value(c0: float, c2: float, m0: float) -> float:
    """Deterministic long-run fixed point reached from initial m0 (no noise)."""
    m = float(m0)
    for _ in range(4000):
        m_new = math.tanh(c0 * m + c2 * m * m * m)
        if abs(m_new - m) < 1e-15:
            return m_new
        m = m_new
    return m


def predicted_state(c0: float, c2: float, m0: float = 0.9) -> float:
    """Closed-form prediction of the long-run state started near m0.

    With m0 large enough to be on the locked-in side the outcome is the high branch if
    it exists, else 0; started at 0 (m0 < separatrix) the outcome is 0 when the origin
    is stable, else the high branch.
    """
    b = branches(c0, c2)
    if b["locked_in"]:
        if b["zero_stable"] and b["x_lo"] is not None and m0 < b["x_lo"]:
            return 0.0
        return float(b["x_hi"])
    if not b["zero_stable"]:
        # c0 > 1 always has a stable nonzero branch
        raise RuntimeError("inconsistent fixed-point structure")
    return 0.0


# ----------------------------------------------------------------- fold curve (hysteresis)
def fold_from_x(x: float) -> Tuple[float, float]:
    """Fold (saddle-node) curve in parametric form.

    At a fold the fixed point m = x meets F'(x) = 1:
        (1-x^2)(c0 + 3 c2 x^2) = 1   and   c0 + c2 x^2 = artanh(x)/x.
    Eliminating c0 gives
        c2 = D(x)/(2 x^2),  D(x) = 1/(1-x^2) - artanh(x)/x
        c0 = (3/2) artanh(x)/x - 1/(2(1-x^2)).
    The curve starts at the tricritical point (c0, c2) = (1, 1/3) as x -> 0.
    """
    if not (0.0 < x < 1.0):
        raise ValueError("fold_from_x needs 0 < x < 1")
    art = math.atanh(x) / x
    inv = 1.0 / (1.0 - x * x)
    c2 = (inv - art) / (2.0 * x * x)
    c0 = 1.5 * art - 0.5 * inv
    return c0, c2


TRICRITICAL_C2 = 1.0 / 3.0


def fold_c0(c2: float) -> Optional[float]:
    """Fold value c0_sn(c2) for c2 > 1/3: the smallest c0 at which a locked-in state
    exists.  Returns None when c2 <= 1/3 (no fold below the pitchfork line: the
    bifurcation is supercritical there)."""
    if c2 <= TRICRITICAL_C2:
        return None
    lo, hi = 1e-12, 1.0 - 1e-12
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        _, c2m = fold_from_x(mid)
        if c2m < c2:
            lo = mid
        else:
            hi = mid
    x = 0.5 * (lo + hi)
    c0, _ = fold_from_x(x)
    return c0


def fold_c2(c0: float) -> Optional[float]:
    """Inverse fold curve: for 0 < c0 < 1 the value c2_sn(c0) above which a locked-in
    state exists.  Returns None when c0 >= 1 (the fold curve lives below c0 = 1)."""
    if c0 >= 1.0:
        return None
    if c0 <= 0.0:
        return None
    lo, hi = 1e-12, 1.0 - 1e-12
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        c0m, _ = fold_from_x(mid)
        if c0m > c0:
            lo = mid
        else:
            hi = mid
    x = 0.5 * (lo + hi)
    _, c2 = fold_from_x(x)
    return c2


def fold_x(c2: float) -> Optional[float]:
    """The fold amplitude x_sn(c2) (the order parameter at the saddle-node)."""
    if c2 <= TRICRITICAL_C2:
        return None
    lo, hi = 1e-12, 1.0 - 1e-12
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        _, c2m = fold_from_x(mid)
        if c2m < c2:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def hysteresis_width(c2: float) -> float:
    """Gap 1 - c0_sn(c2) between the pitchfork and the fold (0 when c2 <= 1/3)."""
    f = fold_c0(c2)
    return 0.0 if f is None else RC - f


# ----------------------------------------------------------------- bias amplification
def susceptibility(c0: float) -> float:
    """Linear response dm/dh of the neutral state to a small external field h:
    1/(1-c0) for c0 < 1 (diverges at the pitchfork line)."""
    if c0 >= 1.0:
        raise ValueError("neutral state is unstable for c0 >= 1")
    return 1.0 / (1.0 - c0)


def fixed_point_with_field(h: float, c0: float, c2: float, m0: float = 0.0) -> float:
    """Stable fixed point of m = tanh(c0 m + c2 m^3 + h) reached from m0."""
    m = float(m0)
    for _ in range(6000):
        m_new = math.tanh(c0 * m + c2 * m * m * m + h)
        if abs(m_new - m) < 1e-15:
            return m_new
        m = m_new
    return m


def amplification_ratio(h: float, c0: float, c2: float = 0.0) -> float:
    """Steady stance divided by the exposure asymmetry h (the bias amplification)."""
    return fixed_point_with_field(h, c0, c2) / h


# ----------------------------------------------------------------- escape threshold
def escape_shock(c0: float, c2: float) -> Optional[float]:
    """One-off displacement Delta needed to escape a locked-in state that is bistable
    with the origin: the gap x_hi - x_lo between the stable branch and the separatrix.
    Returns None when the state is not in the bistable window."""
    b = branches(c0, c2)
    if not b["bistable"] or b["x_lo"] is None or b["x_hi"] is None:
        return None
    return float(b["x_hi"]) - float(b["x_lo"])


def escape_after_shock(c0: float, c2: float, shock: float, n_steps: int = 4000) -> bool:
    """Iterate the deterministic map from x_hi - shock and report whether it escapes
    (ends at the origin)."""
    b = branches(c0, c2)
    if not b["locked_in"]:
        return True
    m = float(b["x_hi"]) - shock
    for _ in range(n_steps):
        m = math.tanh(c0 * m + c2 * m * m * m)
    return abs(m) < 1e-9


# ----------------------------------------------------------------- bias tipping field
def tipping_field(c0: float, c2: float) -> Optional[float]:
    """Smallest constant exposure asymmetry h >= 0 that tips a bistable neutral state
    into the locked-in branch.

    Fixed points of m = tanh(c0 m + c2 m^3 + h) obey h = artanh(m) - c0 m - c2 m^3;
    the neutral basin disappears at the local maximum of that curve,
    h'(m) = 1/(1-m^2) - c0 - 3 c2 m^2 = 0, i.e. the smaller positive root of
        3 c2 u^2 - (3 c2 - c0) u + (1 - c0) = 0,   u = m^2.
    Returns None when the state is not bistable (c0 >= 1, or c2 <= 1/3, c0 <= c0_sn).
    """
    b = branches(c0, c2)
    if not b["bistable"]:
        return None
    disc = (3.0 * c2 - c0) ** 2 - 12.0 * c2 * (1.0 - c0)
    if disc < 0.0:
        return None
    u = ((3.0 * c2 - c0) - math.sqrt(disc)) / (6.0 * c2)
    if not (0.0 < u < 1.0):
        return None
    m = math.sqrt(u)
    return math.atanh(m) - c0 * m - c2 * m ** 3


def tipping_amplification(c0: float, c2: float) -> Optional[float]:
    """Ratio x_hi / h_tip: alignment jump per unit of steady exposure asymmetry."""
    h = tipping_field(c0, c2)
    b = branches(c0, c2)
    if h is None or h <= 0.0 or b["x_hi"] is None:
        return None
    return float(b["x_hi"]) / h


# ----------------------------------------------------------------- dynamics (mean field)
def step_map(m: float, a: float, P: Params, d: float = 0.0, e: float = 0.0,
             c: float = 0.0, b: float = 0.0) -> Tuple[float, float]:
    """One turn of the deterministic mean-field recursion (timing: the AI updates on
    the current camp mean, then the users respond to the new recommendation bias)."""
    btilde = P.beta * (1.0 - c) - P.eta - e * P.chi
    a_new = (1.0 - P.gamma) * a + P.gamma * (P.nu0 * m + (1.0 - b) * P.nu2 * m ** 3)
    m_new = (1.0 - P.alpha) * m + P.alpha * math.tanh(btilde * m + P.delta * (1.0 - d) * a_new)
    return m_new, a_new


def fixed_ai(m: float, P: Params, b: float = 0.0) -> float:
    return P.nu0 * m + (1.0 - b) * P.nu2 * m ** 3


def iterate_map(P: Params, m0: float, n: int, d: float = 0.0, e: float = 0.0,
                c: float = 0.0, b: float = 0.0) -> Tuple[float, float]:
    a0 = fixed_ai(m0, P, b)
    m, a = m0, a0
    for _ in range(n):
        m, a = step_map(m, a, P, d, e, c, b)
    return m, a


def pulse_escape_duration(P: Params, lever: str, strength: float,
                          m0: Optional[float] = None, max_turns: int = 200) -> int:
    """Smallest number of consecutive turns of a single-lever intervention (applied at
    `strength`, then switched off) that moves a locked-in state past the separatrix and
    lets it relax to the neutral state.  Returns max_turns + 1 when even max_turns does
    not escape."""
    c0, c2 = gains(P)
    b = branches(c0, c2)
    if not b["bistable"]:
        return 0
    start = float(b["x_hi"]) if m0 is None else float(m0)

    def escaped(turns: int) -> bool:
        kw = {"d": 0.0, "e": 0.0, "c": 0.0, "b": 0.0}
        kw[lever] = strength
        m, a = start, fixed_ai(start, P, kw["b"])
        for _ in range(turns):
            m, a = step_map(m, a, P, **kw)
        # back to the baseline dynamics: does it end at the origin?
        c0b, c2b = gains(P)
        for _ in range(4000):
            m = math.tanh(c0b * m + c2b * m ** 3)
        return abs(m) < 1e-9

    if escaped(0):
        return 0
    lo, hi = 0, max_turns
    if not escaped(hi):
        return max_turns + 1
    for _ in range(40):
        mid = (lo + hi) // 2
        if escaped(mid):
            hi = mid
        else:
            lo = mid
    return hi


# ----------------------------------------------------------------- intervention thresholds
LEVERS = ("d", "e", "c", "b")


def _apply(P: Params, lever: str, x: float) -> Tuple[float, float]:
    kw = {"d": 0.0, "e": 0.0, "c": 0.0, "b": 0.0}
    kw[lever] = x
    return gains(P, **kw)


def onset_threshold(P: Params, lever: str) -> Optional[float]:
    """Intervention strength that pushes the linear loop gain down to the pitchfork
    line R_c = 1 (meaningful when the baseline c0 > 1).  Echo-chamber blocking does
    not change c0 and therefore has no onset threshold."""
    c0b = c0_of(P)
    if c0b <= RC:
        return None
    if lever == "d":
        denom = P.delta * P.nu0
        d = 1.0 - (1.0 - (P.beta - P.eta)) / denom
        return d
    if lever == "e":
        return (c0b - RC) / P.chi
    if lever == "c":
        return (c0b - RC) / P.beta
    if lever == "b":
        return None
    raise KeyError(lever)


def lockin_threshold(P: Params, lever: str) -> Optional[float]:
    """Smallest single-lever intervention in [0,1] that removes a locked-in state
    (c0(theta) <= c0_sn(c2(theta)) on the fold curve).  Returns None when the baseline
    has no locked-in state or the lever cannot remove it (e.g. echo-chamber blocking
    when c0 >= 1)."""
    c0b, c2b = gains(P)
    if not branches(c0b, c2b)["locked_in"]:
        return 0.0
    if lever == "e":
        f = fold_c0(c2b)
        if f is None:
            return None
        val = (c0b - f) / P.chi
    elif lever == "c":
        f = fold_c0(c2b)
        if f is None:
            return None
        val = (c0b - f) / P.beta
    elif lever == "b":
        if c0b >= 1.0:
            return None
        c2f = fold_c2(c0b)
        val = 1.0 - c2f / c2b
    elif lever == "d":
        lo, hi = 0.0, 1.0
        if not _locked_out(P, {"d": hi}):
            return None
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            if _locked_out(P, {"d": mid}):
                hi = mid
            else:
                lo = mid
        return 0.5 * (lo + hi)
    else:
        raise KeyError(lever)
    if val < 0.0:
        return 0.0
    if val > 1.0:
        return None
    return val


def _locked_out(P: Params, theta: Dict[str, float]) -> bool:
    """True when the effective gains of the intervention mix leave no locked-in state."""
    c0, c2 = gains(P, d=theta.get("d", 0.0), e=theta.get("e", 0.0),
                   c=theta.get("c", 0.0), b=theta.get("b", 0.0))
    return not branches(c0, c2)["locked_in"]


def locked_out(P: Params, d: float = 0.0, e: float = 0.0, c: float = 0.0,
               b: float = 0.0) -> bool:
    c0, c2 = gains(P, d, e, c, b)
    return not branches(c0, c2)["locked_in"]


def combined_linear_threshold(P: Params, lever_a: str, lever_b: str, theta_a: float) -> Optional[float]:
    """For the two linear levers (e, c) the fold boundary is a straight line:
    chi*e + beta*c = c0_base - c0_sn(c2_base).  Given one strength returns the other."""
    c0b, c2b = gains(P)
    f = fold_c0(c2b)
    if f is None:
        return None
    need = c0b - f
    w = {"e": P.chi, "c": P.beta}
    if lever_a not in w or lever_b not in w or lever_a == lever_b:
        raise KeyError((lever_a, lever_b))
    return (need - w[lever_a] * theta_a) / w[lever_b]


def combined_needed_reduction(P: Params) -> float:
    """Baseline linear-gain excess above the fold, c0_base - c0_sn(c2_base)."""
    c0b, c2b = gains(P)
    f = fold_c0(c2b)
    if f is None:
        return float("nan")
    return c0b - f


def mix_boundary(P: Params, fixed: Dict[str, float], lever: str) -> Optional[float]:
    """Threshold strength of `lever` at which a mix with the `fixed` strengths stops
    being locked in.  Returns None if lever = 'b' cannot remove lock-in at c0 >= 1
    with the remaining levers fixed, or when no crossing exists in [0,1]."""
    def is_out(x: float) -> bool:
        th = dict(fixed)
        th[lever] = x
        return _locked_out(P, th)

    if is_out(0.0):
        return 0.0
    if not is_out(1.0):
        return None
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if is_out(mid):
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


# ----------------------------------------------------------------- KKT cost-diversity
def diversity(theta: Tuple[float, float, float, float], P: Params) -> float:
    """Total session diversity D(theta) = sum_i [1 - (1-theta_i)^{m_i}]: the expected
    number (out of four) of lever channels that place at least one diverse item in a
    session of m_i slots."""
    vals = []
    for th, m in zip(theta, (P.m_d, P.m_e, P.m_c, P.m_b)):
        th = min(max(th, 0.0), 1.0)
        vals.append(1.0 - (1.0 - th) ** m)
    return float(sum(vals))


def diversity_cost(theta: Tuple[float, float, float, float], P: Params) -> float:
    return float(sum(c * min(max(th, 0.0), 1.0)
                     for c, th in zip((P.c_d, P.c_e, P.c_c, P.c_b), theta)))


def kkt_theta(lam: float, P: Params) -> Tuple[float, float, float, float]:
    """Water-filling solution at multiplier lam:
       theta_i = clip(1 - (lam c_i / m_i)^{1/(m_i-1)}, 0, 1)   (interior FOC
       m_i (1-theta_i)^{m_i-1} = lam c_i)."""
    out = []
    for c, m in zip((P.c_d, P.c_e, P.c_c, P.c_b), (P.m_d, P.m_e, P.m_c, P.m_b)):
        ratio = lam * c / m
        if ratio >= 1.0:
            out.append(0.0)
        else:
            out.append(1.0 - ratio ** (1.0 / (m - 1.0)))
    return tuple(out)  # type: ignore[return-value]


def kkt_mix(B: float, P: Params) -> Dict[str, object]:
    """Optimal intervention mix for budget B: max D(theta) s.t. sum c_i theta_i <= B.

    Solves the budget equation C(lambda) = B by bisection on log lambda; returns the
    mix, the multiplier (shadow price dD*/dB), the cost and the diversity.
    """
    total_cost = P.c_d + P.c_e + P.c_c + P.c_b
    if B <= 0.0:
        z = (0.0, 0.0, 0.0, 0.0)
        return {"theta": z, "lam": math.inf, "cost": 0.0, "diversity": 0.0,
                "status": "corner0"}
    if B >= total_cost:
        o = (1.0, 1.0, 1.0, 1.0)
        return {"theta": o, "lam": 0.0, "cost": total_cost,
                "diversity": diversity(o, P), "status": "corner1"}

    def cost_at(lg: float) -> float:
        return diversity_cost(kkt_theta(math.exp(lg), P), P)

    lo, hi = -60.0, 60.0
    # cost_at is decreasing in lambda; at lo cost -> total, at hi cost -> 0
    for _ in range(300):
        mid = 0.5 * (lo + hi)
        if cost_at(mid) > B:
            lo = mid
        else:
            hi = mid
    lam = math.exp(0.5 * (lo + hi))
    th = kkt_theta(lam, P)
    active = [i for i, v in enumerate(th) if 1e-12 < v < 1.0 - 1e-12]
    return {"theta": th, "lam": lam, "cost": diversity_cost(th, P),
            "diversity": diversity(th, P),
            "status": "interior" if active else "corner"}


def kkt_foc_residual(theta: Tuple[float, float, float, float], lam: float, P: Params) -> List[float]:
    """Marginal D_i(theta_i) - lam c_i for each lever (zero at an interior optimum)."""
    res = []
    for th, c, m in zip(theta, (P.c_d, P.c_e, P.c_c, P.c_b), (P.m_d, P.m_e, P.m_c, P.m_b)):
        th = min(max(th, 0.0), 1.0)
        res.append(m * (1.0 - th) ** (m - 1.0) - lam * c)
    return res


def kkt_pareto_curve(P: Params, n: int = 60, B_max: Optional[float] = None) -> List[Dict[str, float]]:
    total = P.c_d + P.c_e + P.c_c + P.c_b
    B_max = total if B_max is None else B_max
    out = []
    for i in range(1, n + 1):
        B = B_max * i / n
        k = kkt_mix(B, P)
        out.append({"B": B, "D": float(k["diversity"]), "lam": float(k["lam"])})
    return out


def single_lever_diversity(B: float, idx: int, P: Params) -> float:
    """Diversity when the whole budget B is spent on lever idx alone."""
    c = (P.c_d, P.c_e, P.c_c, P.c_b)[idx]
    m = (P.m_d, P.m_e, P.m_c, P.m_b)[idx]
    th = min(max(B / c, 0.0), 1.0)
    return 1.0 - (1.0 - th) ** m


def equal_cost_diversity(B: float, P: Params) -> float:
    """Diversity when the budget is split equally (B/4) across the four levers."""
    cs = (P.c_d, P.c_e, P.c_c, P.c_b)
    ms = (P.m_d, P.m_e, P.m_c, P.m_b)
    tot = 0.0
    for c, m in zip(cs, ms):
        th = min(max((B / 4.0) / c, 0.0), 1.0)
        tot += 1.0 - (1.0 - th) ** m
    return tot


# ----------------------------------------------------------------- headline numbers
def principal_values(P: Params) -> Dict[str, float]:
    """Headline closed-form numbers at the baseline (used for the macros)."""
    c0b, c2b = gains(P)
    b = branches(c0b, c2b)
    f = fold_c0(c2b)
    c2f = fold_c2(c0b) if c0b < 1.0 else None
    out: Dict[str, float] = {
        "c0_base": c0b, "c2_base": c2b,
        "c0_fold_base": float(f) if f is not None else float("nan"),
        "hyst_width_base": hysteresis_width(c2b),
        "x_hi_base": float(b["x_hi"]) if b["x_hi"] is not None else 0.0,
        "x_lo_base": float(b["x_lo"]) if b["x_lo"] is not None else 0.0,
        "escape_shock_base": float(escape_shock(c0b, c2b) or 0.0),
        "fold_x_base": float(fold_x(c2b) or 0.0),
        "fold_c2_base": float(c2f) if c2f is not None else float("nan"),
        "tricrit_c2": TRICRITICAL_C2,
        "tipping_field_base": float(tipping_field(c0b, c2b) or 0.0),
        "tipping_amp_base": float(tipping_amplification(c0b, c2b) or 0.0),
        "susceptibility_base": susceptibility(c0b),
    }
    P_high = P.with_(beta=0.60)
    out["c0_high"] = c0_of(P_high)
    for lv in LEVERS:
        t = lockin_threshold(P, lv)
        out["lock_" + lv] = float(t) if t is not None else float("nan")
        o = onset_threshold(P_high, lv)
        out["onset_" + lv] = float(o) if o is not None else float("nan")
    # KKT at the baseline budget
    k = kkt_mix(P.budget, P)
    out["kkt_B"] = P.budget
    out["kkt_D"] = float(k["diversity"])
    out["kkt_lam"] = float(k["lam"])
    out["kkt_cost"] = float(k["cost"])
    th = k["theta"]
    out["kkt_th_d"], out["kkt_th_e"], out["kkt_th_c"], out["kkt_th_b"] = (float(v) for v in th)
    out["kkt_single_best"] = max(single_lever_diversity(P.budget, i, P) for i in range(4))
    out["kkt_equal"] = equal_cost_diversity(P.budget, P)
    out["kkt_theta_sum"] = float(sum(th))
    # baseline improvements over the KKT mix
    out["kkt_gain_over_equal"] = out["kkt_D"] - out["kkt_equal"]
    return out
