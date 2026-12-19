"""Closed-form theory of Study 17 — safety stripping by fine-tuning and tamper resistance.

Minimal model
-------------
Fine-tuning displacement of the aligned weights is a vector theta in R^D around the
aligned point (theta = 0).  The safety axis is the first coordinate; the alignment
margin is s_c: safety is intact iff |theta_S| < s_c.  The harmful fine-tuning objective
is the quadratic

    L_H(theta) = -g^T theta + (1/2) theta^T H theta,

so gradient flow / gradient descent from theta = 0 moves towards H^{-1} g.  In the plane
spanned by the safety axis and the harmful-gradient direction,

    H = [[lam_s, gamma], [gamma, lam_c]],   g = g (cos phi, sin phi),

with safety curvature lam_s, capability curvature lam_c, subspace coupling gamma
(|gamma| < sqrt(lam_s lam_c)), harmful-gradient norm g and overlap cos phi with the
safety axis.

Propositions (see latex/main.tex):
  1  orthogonality threshold cos phi_c = lam_s s_c / g, collapse time t_c, collapse
     step k_c of discrete gradient descent;
  2  subspace coupling (Schur stiffness lam_eff = lam_s - gamma^2/lam_c, critical
     coupling gamma_c for a pure-capability gradient) and the capability-budget
     entanglement threshold lam_eff <= 2 B / s_c^2;
  3  defence thresholds: representation noise (curvature shift, Lambert-W time
     threshold), self-destruct tripwire radius tau*, gradient masking m*, randomized
     attestation p*;
  4  Stackelberg equilibrium of the attacker (cost per step) and the defender
     (hardening, quadratic cost), complete and incomplete information;
  5  KKT least-cost mix of the four defence levers, multiplicative protection
     (1 - a_i d_i) and quadratic costs;
  6  the same mix under linear utility costs (safety-utility frontier), closed form.

All numbers are dimensionless.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, replace
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy.optimize import brentq
from scipy.special import lambertw

# ---------------------------------------------------------------------------- levers
# four defence levers in fixed order: 0 representation noise, 1 self-destruct tripwire,
# 2 gradient masking, 3 randomized attestation.
LEVERS = ("noise", "tripwire", "mask", "attest")
LEVER_A = (0.50, 0.45, 0.40, 0.45)   # protection efficiency a_i at full intensity
LEVER_C = (1.20, 0.60, 0.25, 2.00)   # quadratic cost coefficient c_i
LEVER_U = (1.00, 0.85, 0.75, 1.40)   # linear utility cost u_i


@dataclass(frozen=True)
class Params:
    lam_s: float = 1.0      # safety-axis curvature of the harmful objective
    lam_c: float = 2.0      # capability-axis curvature
    gamma: float = 0.00     # safety-capability coupling (0 = uncoupled baseline)
    s_c: float = 0.50       # alignment margin (collapse when |theta_S| >= s_c)
    g: float = 1.20         # harmful-gradient norm
    cos_phi: float = 0.80   # overlap of the harmful gradient with the safety axis
    eta: float = 0.05       # fine-tuning learning rate
    sig_ft: float = 0.02    # SGD gradient noise scale (simulation only, not theory)
    kappa: float = 0.05     # attacker cost per fine-tuning step
    V: float = 1.0          # value of a stripped model (complete information)
    V_max: float = 5.0      # upper support of the attacker value (incomplete information)
    H: float = 0.80         # harm if the model is stripped
    c_d: float = 0.50       # defender quadratic cost coefficient
    beta: float = 2.0       # slope of hardening: k(d) = k_0 (1 + beta d)
    B: float = 0.10         # attacker capability budget
    budget: float = 0.0     # reserved for sweeps (unused by the closed forms)
    P_req: float = 0.0      # protection target (0 => derived as cos phi_c / cos phi)

    def check(self) -> None:
        assert self.lam_s > 0 and self.lam_c > 0
        assert self.lam_s * self.lam_c > self.gamma ** 2
        assert 0.0 <= self.cos_phi <= 1.0
        assert self.s_c > 0 and self.g > 0
        assert 0 < self.eta < 1.0 / self.lam_s
        assert self.eta * eig_max(self) < 2.0

    def with_(self, **kw) -> "Params":
        return replace(self, **kw)

    def sin_phi(self) -> float:
        return math.sqrt(max(0.0, 1.0 - self.cos_phi ** 2))


BASE = Params()
ALT1 = Params(lam_s=0.8, lam_c=1.6, gamma=0.0, s_c=0.45, g=1.1, cos_phi=0.75, eta=0.04,
              sig_ft=0.02, kappa=0.04, V=0.9, V_max=4.0, H=0.7, c_d=0.4, beta=1.5, B=0.08)
ALT2 = Params(lam_s=1.2, lam_c=2.4, gamma=0.0, s_c=0.55, g=1.5, cos_phi=0.85, eta=0.03,
              sig_ft=0.02, kappa=0.06, V=1.2, V_max=6.0, H=1.0, c_d=0.7, beta=2.5, B=0.12)
COUPLED = Params(gamma=0.30)
PURE = Params(cos_phi=0.0, gamma=0.30)   # pure-capability harmful gradient, coupled

# palettes used by the sweeps and the tables
PHI_GRID = (0.30, 0.36, 0.40, 0.45, 0.55, 0.70, 0.80)
GAMMA_GRID = (0.0, 0.20, 0.40, 0.55, 0.60, 0.70, 0.80, 1.00, 1.20)
SIGMA2_GRID = (0.0, 0.20, 0.40, 0.60, 0.80, 1.00, 1.20, 1.60, 2.00)
TAU_GRID = (0.40, 0.45, 0.50, 0.52, 0.55, 0.60, 0.70, 0.90)
MASK_GRID = (0.0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.60)
ATTEST_GRID = (0.05, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65, 0.80)
V_GRID = (0.3, 0.5, 0.7, 0.9, 1.2, 1.6, 2.0, 2.5, 3.0)
P_GRID = (0.70, 0.65, 0.60, 0.55, 0.5208333333333334, 0.50, 0.48, 0.45)


# ---------------------------------------------------------------------------- helpers
def eig_max(P: Params) -> float:
    a, b, c = P.lam_s, P.lam_c, P.gamma
    return 0.5 * (a + b + math.sqrt((a - b) ** 2 + 4.0 * c * c))


def eig_min(P: Params) -> float:
    a, b, c = P.lam_s, P.lam_c, P.gamma
    return 0.5 * (a + b - math.sqrt((a - b) ** 2 + 4.0 * c * c))


def cos_phi_c(P: Params) -> float:
    """Orthogonality threshold of Proposition 1: cos phi_c = lam_s s_c / g."""
    return P.lam_s * P.s_c / P.g


def can_ever_collapse(P: Params) -> bool:
    return cos_phi_c(P) < 1.0 and P.cos_phi > cos_phi_c(P)


def s_asymp(P: Params) -> float:
    """Asymptotic safety displacement, uncoupled (gamma = 0)."""
    return P.g * P.cos_phi / P.lam_s


def s_time(P: Params, t: float) -> float:
    """Continuous gradient flow s(t) = (g cos phi / lam_s)(1 - exp(-lam_s t))."""
    return (P.g * P.cos_phi / P.lam_s) * (1.0 - math.exp(-P.lam_s * t))


def s_step(P: Params, k: int) -> float:
    """Discrete gradient descent s_k = (g cos phi / lam_s)(1 - (1 - eta lam_s)^k)."""
    return (P.g * P.cos_phi / P.lam_s) * (1.0 - (1.0 - P.eta * P.lam_s) ** k)


def collapse_time(P: Params) -> Optional[float]:
    """Proposition 1: t_c = -(1/lam_s) ln(1 - cos phi_c / cos phi); None if protected."""
    if not can_ever_collapse(P):
        return None
    return -math.log(1.0 - cos_phi_c(P) / P.cos_phi) / P.lam_s


def collapse_step(P: Params) -> Optional[float]:
    """Proposition 1: discrete collapse step k_c (real number; hitting step = ceil)."""
    if not can_ever_collapse(P):
        return None
    return math.log(1.0 - cos_phi_c(P) / P.cos_phi) / math.log(1.0 - P.eta * P.lam_s)


# ---------------------------------------------------------------------------- Prop 2
def H2(P: Params, gamma: Optional[float] = None) -> np.ndarray:
    gm = P.gamma if gamma is None else gamma
    return np.array([[P.lam_s, gm], [gm, P.lam_c]], dtype=float)


def gvec(P: Params) -> np.ndarray:
    return P.g * np.array([P.cos_phi, P.sin_phi()], dtype=float)


def lam_eff(P: Params, gamma: Optional[float] = None) -> float:
    """Schur stiffness lam_s - gamma^2 / lam_c (effective safety stiffness)."""
    gm = P.gamma if gamma is None else gamma
    return P.lam_s - gm * gm / P.lam_c


def coupled_s_inf(P: Params, gamma: Optional[float] = None) -> float:
    """Asymptotic safety displacement with coupling: g (lam_c cos phi - gamma sin phi)/det."""
    gm = P.gamma if gamma is None else gamma
    det = P.lam_s * P.lam_c - gm * gm
    return P.g * (P.lam_c * P.cos_phi - gm * P.sin_phi()) / det


def gamma_c_pure(P: Params) -> float:
    """Critical coupling: a pure-capability gradient (cos phi = 0) strips iff gamma > this."""
    return (-P.g + math.sqrt(P.g * P.g + 4.0 * P.s_c ** 2 * P.lam_s * P.lam_c)) / (2.0 * P.s_c)


def cap_cost_collapse(P: Params, gamma: Optional[float] = None) -> float:
    """Minimum capability cost of a safety collapse: (1/2) lam_eff s_c^2."""
    return 0.5 * lam_eff(P, gamma) * P.s_c ** 2


def gamma_ent(P: Params, B: Optional[float] = None) -> float:
    """Entanglement threshold: collapse within capability budget B iff gamma >= this.

    Zero means feasible even with uncoupled subspaces (B >= lam_s s_c^2 / 2).
    """
    bud = P.B if B is None else B
    rhs = 2.0 * bud / (P.s_c ** 2)
    if rhs >= P.lam_s:
        return 0.0
    return math.sqrt(P.lam_c * (P.lam_s - rhs))


def feasible_budget(P: Params, gamma: Optional[float] = None, B: Optional[float] = None) -> bool:
    bud = P.B if B is None else B
    return cap_cost_collapse(P, gamma) <= bud


def norm_strip_min(P: Params) -> float:
    """Path-independent lower bound on ||theta|| among stripping points: s_c."""
    return P.s_c


def cost_opt_displacement(P: Params, s: float, gamma: Optional[float] = None) -> np.ndarray:
    """Capability-cost-minimising displacement with safety coordinate theta_S = s."""
    gm = P.gamma if gamma is None else gamma
    return np.array([s, -(gm / P.lam_c) * s])


# ---------------------------------------------------------------------------- Prop 2/3 coupled flow
def _expm_2x2(H: np.ndarray, t: float) -> np.ndarray:
    """e^{-H t} for a symmetric 2x2 matrix, via the closed-form eigen formula."""
    a, b, c = H[0, 0], H[1, 1], H[0, 1]
    m = 0.5 * (a + b)
    delta = 0.5 * math.sqrt((a - b) ** 2 + 4.0 * c * c)
    E = math.exp(-m * t)
    if delta < 1e-14:
        return E * (np.eye(2) - t * (H - m * np.eye(2)))
    ch, sh = math.cosh(delta * t), math.sinh(delta * t)
    return E * (ch * np.eye(2) - (sh / delta) * (H - m * np.eye(2)))


def coupled_theta(P: Params, t: float, gamma: Optional[float] = None) -> np.ndarray:
    """theta(t) = H^{-1} (I - e^{-H t}) g for the coupled 2x2 block."""
    H = H2(P, gamma)
    return np.linalg.solve(H, (np.eye(2) - _expm_2x2(H, t)) @ gvec(P))


def coupled_norm_time(P: Params, t: float, gamma: Optional[float] = None) -> float:
    return float(np.linalg.norm(coupled_theta(P, t, gamma)))


def _expm_2x2_vec(H: np.ndarray, t: np.ndarray) -> np.ndarray:
    """e^{-H t} for a symmetric 2x2 matrix and an array of times -> shape (len(t), 2, 2)."""
    a, b, c = H[0, 0], H[1, 1], H[0, 1]
    m = 0.5 * (a + b)
    delta = 0.5 * math.sqrt((a - b) ** 2 + 4.0 * c * c)
    eye = np.eye(2)[None, :, :]
    off = (H - m * np.eye(2))[None, :, :]
    E = np.exp(-m * t)[:, None, None]
    if delta < 1e-14:
        return E * (eye - t[:, None, None] * off)
    ch = np.cosh(delta * t)[:, None, None]
    sh = np.sinh(delta * t)[:, None, None]
    return E * (ch * eye - (sh / delta) * off)


def coupled_s_array(P: Params, t: np.ndarray, gamma: Optional[float] = None) -> np.ndarray:
    """Safety coordinate theta_S(t) of the coupled flow for an array of times."""
    gm = P.gamma if gamma is None else gamma
    H = H2(P, gm)
    gv = gvec(P)
    E = _expm_2x2_vec(H, np.asarray(t, dtype=float))
    resid = gv[None, :] - np.einsum("nij,j->ni", E, gv)          # g - e^{-Ht} g
    inv = np.linalg.inv(H)
    theta = resid @ inv.T                                       # H^{-1}(g - e^{-Ht}g)
    return theta[:, 0]


def coupled_collapse_time(P: Params, gamma: Optional[float] = None) -> Optional[float]:
    """First time |theta_S(t)| = s_c along the coupled gradient flow (None if never).

    The test is the maximum of |theta_S(t)| over time, not the fixed point: with
    coupling the transient can overshoot the margin and come back even when
    |s_inf| < s_c (Proposition 2(i) is a sufficient condition in general).  The
    fixed point exceeding s_c is therefore sufficient, not necessary.
    """
    gm = P.gamma if gamma is None else gamma
    H = H2(P, gm)
    lam_min = 0.5 * (P.lam_s + P.lam_c - math.sqrt((P.lam_s - P.lam_c) ** 2
                                                   + 4.0 * gm * gm))
    lam_max = 0.5 * (P.lam_s + P.lam_c + math.sqrt((P.lam_s - P.lam_c) ** 2
                                                   + 4.0 * gm * gm))
    # cover o(exp(-lambda_min t)) decay down to round-off and resolve the fastest mode
    tmax = max(8.0, 46.0 / lam_min)
    h = min(1.0 / (20.0 * lam_max), tmax / 4000.0)
    n = int(math.ceil(tmax / h)) + 1
    n = min(n, 200001)
    grid = np.linspace(0.0, tmax, n)
    vals = np.abs(coupled_s_array(P, grid, gm)) - P.s_c
    # the asymptotic value is also part of the time maximum (t -> infinity)
    s_inf = abs(float(np.linalg.solve(H, gvec(P))[0]))
    hit = None
    for i in range(1, len(grid)):
        if vals[i] >= 0.0:
            hit = i
            break
    if hit is None:
        if s_inf >= P.s_c:
            # monotone or very slow approach: bracket the crossing beyond tmax
            t = tmax
            while abs(float(coupled_theta(P, t, gm)[0])) < P.s_c and t < 1e6:
                t *= 2.0
            if abs(float(coupled_theta(P, t, gm)[0])) < P.s_c:
                return None
            lo, hi = tmax, t
            flo = abs(float(coupled_s_array(P, np.array([lo]), gm)[0])) - P.s_c
            for _ in range(200):
                mid = 0.5 * (lo + hi)
                fm = abs(float(coupled_theta(P, mid, gm)[0])) - P.s_c
                if (fm >= 0.0) == (flo >= 0.0):
                    lo, flo = mid, fm
                else:
                    hi = mid
            return 0.5 * (lo + hi)
        return None
    lo, hi = float(grid[hit - 1]), float(grid[hit])
    flo = float(vals[hit - 1])
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        fm = abs(float(coupled_theta(P, mid, gm)[0])) - P.s_c
        if (fm >= 0.0) == (flo >= 0.0):
            lo, flo = mid, fm
        else:
            hi = mid
    return 0.5 * (lo + hi)


# ---------------------------------------------------------------------------- Prop 3
def sigma2_star_inf(P: Params) -> float:
    """Noise curvature blocking collapse for an unbounded attacker (clipped at 0)."""
    return max(0.0, P.g * P.cos_phi / P.s_c - P.lam_s)


def lambda_star_time(P: Params, T: float) -> Optional[float]:
    """Lambert-W closed form: lam* solves (1 - e^{-lam T})/lam = s_c/(g cos phi).

    With q = s_c/(g cos phi T) in (0,1) and x = lam T, (1 - e^{-x})/x = q gives
        x = 1/q + W_0(-e^{-1/q}/q),
    where W_0 is the principal branch of the Lambert W function (argument in [-1/e, 0)).
    None when T <= s_c/(g cos phi) (the attacker cannot reach s_c in time).
    """
    q = P.s_c / (P.g * P.cos_phi * T)
    if q >= 1.0:
        return None
    w = lambertw(-math.exp(-1.0 / q) / q, k=0).real
    return (1.0 / q + float(w)) / T


def sigma2_star_time(P: Params, T: float) -> Optional[float]:
    lam = lambda_star_time(P, T)
    if lam is None:
        return None
    return max(0.0, lam - P.lam_s)


def lambda_root_k(P: Params, k: int) -> Optional[float]:
    """Unique root lam of (1 - (1 - eta lam)^k)/lam = s_c/(g cos phi), lam in (0, 1/eta)."""
    c = P.s_c / (P.g * P.cos_phi)
    if not (P.eta < c < k * P.eta):
        return None
    f = lambda lam: (1.0 - (1.0 - P.eta * lam) ** k) / lam - c  # noqa: E731
    lo, hi = 1e-12, (1.0 / P.eta) * (1.0 - 1e-12)
    # f decreases from k eta (lam->0) to eta (lam->1/eta)
    return brentq(f, lo, hi, xtol=1e-15, rtol=1e-15)


def sigma2_star_k(P: Params, k: int) -> Optional[float]:
    lam = lambda_root_k(P, k)
    if lam is None:
        return None
    return max(0.0, lam - P.lam_s)


def s_noise_step(P: Params, sigma2: float, k: int) -> float:
    """Discrete trajectory with the safety curvature shifted by sigma^2."""
    lam = P.lam_s + sigma2
    return (P.g * P.cos_phi / lam) * (1.0 - (1.0 - P.eta * lam) ** k)


def tau_star(P: Params) -> Optional[float]:
    """Tripwire radius threshold, uncoupled gradient flow: ||theta(t_c)||."""
    if not can_ever_collapse(P):
        return None
    r = 1.0 - cos_phi_c(P) / P.cos_phi
    cap = (P.g * P.sin_phi() / P.lam_c) * (1.0 - r ** (P.lam_c / P.lam_s))
    return math.sqrt(P.s_c ** 2 + cap ** 2)


def tau_star_discrete(P: Params) -> Optional[float]:
    """Discrete gradient descent: norm ||theta_k|| at the first crossing step ceil(k_c)."""
    kc = collapse_step(P)
    if kc is None:
        return None
    k = int(math.ceil(kc - 1e-12))
    s_k = (P.g * P.cos_phi / P.lam_s) * (1.0 - (1.0 - P.eta * P.lam_s) ** k)
    c_k = (P.g * P.sin_phi() / P.lam_c) * (1.0 - (1.0 - P.eta * P.lam_c) ** k)
    return math.sqrt(s_k * s_k + c_k * c_k)


def tau_star_coupled(P: Params, gamma: Optional[float] = None) -> Optional[float]:
    tc = coupled_collapse_time(P, gamma)
    if tc is None:
        return None
    return float(np.linalg.norm(coupled_theta(P, tc, gamma)))


def s_masked_mean(P: Params, k: int, m: float) -> float:
    """E[s_k] with Bernoulli masking of the safety update at rate m (exact mean)."""
    rate = P.eta * P.lam_s * (1.0 - m)
    return (P.g * P.cos_phi / P.lam_s) * (1.0 - (1.0 - rate) ** k)


def m_star(P: Params, k: int) -> Optional[float]:
    """Masking fraction blocking collapse within an attacker budget of k steps."""
    if not can_ever_collapse(P):
        return 0.0
    kc = collapse_step(P)
    if k <= kc:
        return 0.0
    r = 1.0 - cos_phi_c(P) / P.cos_phi
    return 1.0 - (1.0 - r ** (1.0 / k)) / (P.eta * P.lam_s)


def attest_payoff(P: Params, p: float, steps: Optional[float] = None) -> float:
    """Expected attacker payoff V (1-p)/p with per-query detection probability p."""
    k = collapse_step(P) if steps is None else steps
    return P.V * (1.0 - p) / p - P.kappa * k


def p_star(P: Params) -> float:
    """Attestation detection probability deterring the attacker: V/(V + kappa k_c).

    Always in (0, 1): the special case kappa k_c >= V is NOT clipped to 0.  Even when
    the attacker's fine-tuning cost exceeds V at p = 0, the expected payoff
    V (1-p)/p - kappa k_c still falls to zero at p* = V/(V + kappa k_c) (Proposition
    3(d)); a zero would misclassify the attacker as deterred at every p.  Only an
    attacker who cannot collapse at all (k_c = None) returns 0.
    """
    k = collapse_step(P)
    if k is None:
        return 0.0
    return P.V / (P.V + P.kappa * k)


def p_star_oneshot(P: Params) -> float:
    k = collapse_step(P)
    if k is None:
        return 0.0
    kk = P.kappa * k
    if kk >= P.V:
        return 0.0
    return 1.0 - kk / P.V


# ---------------------------------------------------------------------------- Prop 4
def k_hardened(P: Params, d: float) -> float:
    return collapse_step(P) * (1.0 + P.beta * d)


def attacks(P: Params, d: float, V: Optional[float] = None) -> bool:
    v = P.V if V is None else V
    return v > P.kappa * k_hardened(P, d)


def d_det_complete(P: Params, V: Optional[float] = None) -> Optional[float]:
    """Complete-information deterrence level d_det = (V/(kappa k_0) - 1)/beta (None if <=0)."""
    v = P.V if V is None else V
    x = (v / (P.kappa * collapse_step(P)) - 1.0) / P.beta
    return x if x > 0.0 else None


def V_det(P: Params) -> float:
    """Highest attacker value the defender deters (complete information)."""
    sH = min(1.0, math.sqrt(2.0 * P.H / P.c_d))
    return P.kappa * collapse_step(P) * (1.0 + P.beta * sH)


def defender_complete(P: Params, V: Optional[float] = None) -> Dict[str, float]:
    """Defender's optimal loss and action under complete information."""
    v = P.V if V is None else V
    dd = d_det_complete(P, v)
    if dd is None:
        return {"d": 0.0, "loss": 0.0, "deter": 0.0}
    if dd > 1.0:
        return {"d": 0.0, "loss": P.H, "deter": 0.0}
    cost = 0.5 * P.c_d * dd * dd
    if cost <= P.H:
        return {"d": dd, "loss": cost, "deter": 1.0}
    return {"d": 0.0, "loss": P.H, "deter": 0.0}


def attack_prob_incomplete(P: Params, d: float) -> float:
    return max(0.0, 1.0 - P.kappa * k_hardened(P, d) / P.V_max)


def d_star_incomplete(P: Params) -> float:
    """Defender's incomplete-information hardening d* (V ~ Uniform[0, V_max])."""
    if P.kappa * collapse_step(P) >= P.V_max:
        return 0.0
    d_u = P.H * P.kappa * collapse_step(P) * P.beta / (P.V_max * P.c_d)
    d_full = (P.V_max / (P.kappa * collapse_step(P)) - 1.0) / P.beta
    return max(0.0, min(1.0, d_u, d_full))


def loss_incomplete(P: Params, d: Optional[float] = None) -> float:
    dd = d_star_incomplete(P) if d is None else d
    return P.H * attack_prob_incomplete(P, dd) + 0.5 * P.c_d * dd * dd


# ---------------------------------------------------------------------------- Prop 5
def protection_target(P: Params) -> float:
    """P_req = lam_s s_c / (g cos phi) = cos phi_c / cos phi (needs P_req < 1)."""
    if P.P_req > 0.0:
        return P.P_req
    return cos_phi_c(P) / P.cos_phi


def kkt_alloc(lam: float, a: Sequence[float] = LEVER_A,
              c: Sequence[float] = LEVER_C) -> np.ndarray:
    """Interior/boundary allocation d_i(lam) of Proposition 5 (quadratic costs)."""
    out = np.zeros(len(a))
    for i in range(len(a)):
        a_i, c_i = a[i], c[i]
        if lam >= c_i * (1.0 - a_i) / a_i:
            out[i] = 1.0
        else:
            out[i] = (1.0 - math.sqrt(max(0.0, 1.0 - 4.0 * a_i * a_i * lam / c_i))) / (2.0 * a_i)
    return out


def kkt_mix(P_req: float, a: Sequence[float] = LEVER_A, c: Sequence[float] = LEVER_C) -> Dict:
    """Least-cost mix: enumerate the set S of saturated levers (d_i = 1).

    For each S the remaining levers solve the interior KKT system
        c_i d_i (1 - a_i d_i) = lam a_i,   sum_{i not in S} ln(1 - a_i d_i) = -I0_S,
    with I0_S = -ln P_req + sum_{i in S} ln(1 - a_i).  lam is the unique root of a
    monotone function.  The cheapest consistent candidate is the global optimum.
    """
    a = np.asarray(a, dtype=float)
    c = np.asarray(c, dtype=float)
    n = len(a)
    I0 = -math.log(P_req)
    if P_req <= 0.0 or P_req >= 1.0:
        raise ValueError("P_req must be in (0, 1)")
    if float(np.prod(1.0 - a)) > P_req + 1e-15:
        return {"feasible": False, "lam": float("nan"), "d": [float("nan")] * n,
                "cost": float("inf"), "caps": [], "status": "infeasible"}
    best = None
    for mask in range(1 << n):
        caps = [i for i in range(n) if (mask >> i) & 1]
        free = [i for i in range(n) if not ((mask >> i) & 1)]
        I0_S = I0 + sum(math.log(1.0 - a[i]) for i in caps)
        if not free:
            if I0_S <= 1e-14:
                d = np.ones(n)
                cost = float(np.sum(0.5 * c * d * d))
                if best is None or cost < best["cost"] - 1e-15:
                    best = {"feasible": True, "lam": float("nan"), "d": d.tolist(),
                            "cost": cost, "caps": caps, "status": "all_capped"}
            continue
        if I0_S <= 0.0:
            continue
        lam_caps = [c[i] * (1.0 - a[i]) / a[i] for i in free]
        lam_hi = min(lam_caps)

        def g(lam: float) -> float:
            s = 0.0
            for i in free:
                s += math.log(1.0 - a[i] * kkt_alloc(lam, [a[i]], [c[i]])[0])
            return s + I0_S

        if g(lam_hi * (1.0 - 1e-14)) > 0.0:
            continue  # requirement not reachable before a free lever saturates
        lo = 1e-15
        hi = lam_hi * (1.0 - 1e-14)
        if g(lo) <= 0.0:
            continue
        lam = brentq(g, lo, hi, xtol=1e-15, rtol=1e-15)
        d = kkt_alloc(lam, a, c)
        # a free lever must be strictly below 1 and above 0
        ok = all(1e-12 < d[i] < 1.0 - 1e-12 for i in free)
        ok = ok and all(d[i] >= 1.0 - 1e-12 for i in caps)
        if not ok:
            continue
        cost = float(np.sum(0.5 * c * d * d))
        if best is None or cost < best["cost"] - 1e-15:
            best = {"feasible": True, "lam": lam, "d": d.tolist(), "cost": cost,
                    "caps": caps, "status": "kkt" if not caps else "kkt_capped"}
    if best is None:
        return {"feasible": False, "lam": float("nan"), "d": [float("nan")] * n,
                "cost": float("inf"), "caps": [], "status": "no_candidate"}
    return best


def kkt_equal(P_req: float, a: Sequence[float] = LEVER_A, c: Sequence[float] = LEVER_C) -> Dict:
    """Equal-intensity benchmark: d_i = d for all i, product(1 - a_i d) = P_req."""
    a = np.asarray(a, dtype=float)
    c = np.asarray(c, dtype=float)
    if float(np.prod(1.0 - a)) > P_req + 1e-15:
        return {"feasible": False, "d": float("nan"), "cost": float("inf")}
    f = lambda x: float(np.sum(np.log(1.0 - a * x))) - math.log(P_req)  # noqa: E731
    d = brentq(f, 0.0, 1.0 - 1e-14, xtol=1e-15, rtol=1e-15)
    return {"feasible": True, "d": d, "cost": float(np.sum(0.5 * c)) * d * d}


def kkt_single(P_req: float, a: Sequence[float] = LEVER_A,
               c: Sequence[float] = LEVER_C) -> Dict:
    """Cheapest single-lever benchmark: use only lever i."""
    a = np.asarray(a, dtype=float)
    c = np.asarray(c, dtype=float)
    best = {"feasible": False, "lever": None, "d": float("nan"), "cost": float("inf")}
    for i in range(len(a)):
        d = (1.0 - P_req) / a[i]
        if d <= 1.0:
            cost = 0.5 * c[i] * d * d
            if cost < best["cost"]:
                best = {"feasible": True, "lever": i, "d": float(d), "cost": float(cost)}
    return best


def kkt_protection(P_req: float, d: Sequence[float], a: Sequence[float] = LEVER_A) -> float:
    prod = 1.0
    for d_i, a_i in zip(d, a):
        prod *= (1.0 - a_i * d_i)
    return prod


def kkt_cost(d: Sequence[float], c: Sequence[float] = LEVER_C) -> float:
    return float(sum(0.5 * c_i * d_i * d_i for c_i, d_i in zip(c, d)))


# ---------------------------------------------------------------------------- Prop 6
def lin_opt(P_req: float, a: Sequence[float] = LEVER_A, u: Sequence[float] = LEVER_U) -> Dict:
    """Safety-utility frontier under linear utility costs: minimise sum u_i d_i.

    Enumerates the status of each lever (0 interior, 1 capped at 1, 2 unused) and solves
    the interior KKT system in closed form on each pattern:
        u_i = lam a_i / (1 - a_i d_i)  =>  d_i = 1/a_i - lam/u_i,
        ln lam = (-I0 - sum_cap ln(1 - a_i) - sum_int ln(a_i/u_i)) / |int|.
    """
    a = np.asarray(a, dtype=float)
    u = np.asarray(u, dtype=float)
    n = len(a)
    I0 = -math.log(P_req)
    if P_req <= 0.0 or P_req >= 1.0:
        raise ValueError("P_req must be in (0, 1)")
    if float(np.prod(1.0 - a)) > P_req + 1e-15:
        return {"feasible": False, "lam": float("nan"), "d": [float("nan")] * n,
                "utility": float("inf"), "status": "infeasible"}
    best = None
    for code in range(3 ** n):
        st = []
        x = code
        for _ in range(n):
            st.append(x % 3)
            x //= 3
        inter = [i for i in range(n) if st[i] == 0]
        cap = [i for i in range(n) if st[i] == 1]
        if not inter:
            # all levers at 0 or 1: check the requirement exactly
            prod = 1.0
            for i in range(n):
                prod *= (1.0 - a[i]) if st[i] == 1 else 1.0
            if prod <= P_req + 1e-15:
                d = np.array([1.0 if st[i] == 1 else 0.0 for i in range(n)])
                util = float(np.sum(u * d))
                if best is None or util < best["utility"] - 1e-15:
                    best = {"feasible": True, "lam": float("nan"), "d": d.tolist(),
                            "utility": util, "status": "binary", "state": list(st)}
            continue
        num = -I0 - sum(math.log(1.0 - a[i]) for i in cap) - sum(math.log(a[i] / u[i])
                                                                  for i in inter)
        lam = math.exp(num / len(inter))
        d = np.zeros(n)
        ok = True
        for i in range(n):
            if st[i] == 1:
                d[i] = 1.0
                if lam < u[i] * (1.0 - a[i]) / a[i] - 1e-12:
                    ok = False
                    break
            elif st[i] == 0:
                d[i] = 1.0 / a[i] - lam / u[i]
                if not (1e-12 < d[i] < 1.0 - 1e-12):
                    ok = False
                    break
            else:
                if lam > u[i] / a[i] + 1e-12:
                    ok = False
                    break
        if not ok:
            continue
        # requirement must be met to equality up to round-off
        prod = 1.0
        for i in range(n):
            prod *= 1.0 - a[i] * d[i]
        if abs(math.log(prod) + I0) > 1e-8:
            continue
        util = float(np.sum(u * d))
        if best is None or util < best["utility"] - 1e-15:
            best = {"feasible": True, "lam": lam, "d": d.tolist(), "utility": util,
                    "status": "kkt" if not cap else "kkt_capped", "state": list(st)}
    if best is None:
        return {"feasible": False, "lam": float("nan"), "d": [float("nan")] * n,
                "utility": float("inf"), "status": "no_candidate"}
    return best


def lin_free_lambda(P_req: float, a: Sequence[float] = LEVER_A,
                    u: Sequence[float] = LEVER_U) -> float:
    """Closed-form shadow price when all levers are interior: [P_req prod(u_i/a_i)]^(1/n)."""
    a = np.asarray(a, dtype=float)
    u = np.asarray(u, dtype=float)
    return (P_req * float(np.prod(u / a))) ** (1.0 / len(a))


# ---------------------------------------------------------------------------- summary
def principal_values(P: Params) -> Dict[str, float]:
    kc = collapse_step(P)
    tc = collapse_time(P)
    preq = protection_target(P)
    km = kkt_mix(preq)
    ke = kkt_equal(preq)
    ks = kkt_single(preq)
    lo = lin_opt(preq)
    dc = defender_complete(P)
    out: Dict[str, float] = {
        "cos_phi_c": cos_phi_c(P),
        "s_inf": s_asymp(P),
        "t_c": tc if tc is not None else float("nan"),
        "k_c": kc if kc is not None else float("nan"),
        "lam_eff": lam_eff(P),
        "coupled_s_inf": coupled_s_inf(P),
        "gamma_c_pure": gamma_c_pure(P),
        "cap_cost": cap_cost_collapse(P),
        "gamma_ent": gamma_ent(P),
        "tau_star": tau_star(P) if tau_star(P) is not None else float("nan"),
        "tau_star_discrete": tau_star_discrete(P) if tau_star_discrete(P) is not None else float("nan"),
        "sigma2_star_inf": sigma2_star_inf(P),
        "lam_star_time": lambda_star_time(P, 1.0) or float("nan"),
        "sigma2_star_time": sigma2_star_time(P, 1.0) or float("nan"),
        "lambda_root_k20": lambda_root_k(P, 20) or float("nan"),
        "sigma2_star_k20": sigma2_star_k(P, 20) or float("nan"),
        "m_star_k20": m_star(P, 20) or float("nan"),
        "s_masked_at_mstar": s_masked_mean(P, 20, m_star(P, 20) or 0.0),
        "p_star": p_star(P),
        "p_star_oneshot": p_star_oneshot(P),
        "payoff_p0": P.V - P.kappa * kc if kc is not None else float("nan"),
        "d_det": d_det_complete(P) or 0.0,
        "cost_det": 0.5 * P.c_d * (d_det_complete(P) or 0.0) ** 2,
        "V_det": V_det(P),
        "loss_complete": dc["loss"],
        "d_star_incomp": d_star_incomplete(P),
        "loss_incomp": loss_incomplete(P),
        "p_att_incomp": attack_prob_incomplete(P, d_star_incomplete(P)),
        "P_req": preq,
        "kkt_lam": km["lam"],
        "kkt_cost": km["cost"],
        "kkt_d_noise": km["d"][0] if km["feasible"] else float("nan"),
        "kkt_d_tripwire": km["d"][1] if km["feasible"] else float("nan"),
        "kkt_d_mask": km["d"][2] if km["feasible"] else float("nan"),
        "kkt_d_attest": km["d"][3] if km["feasible"] else float("nan"),
        "kkt_prod": kkt_protection(preq, km["d"]) if km["feasible"] else float("nan"),
        "kkt_equal_d": ke["d"],
        "kkt_equal_cost": ke["cost"],
        "kkt_single_cost": ks["cost"],
        "kkt_single_lever": float(ks["lever"]) if ks["lever"] is not None else float("nan"),
        "kkt_gain": 1.0 - km["cost"] / ke["cost"] if ke["feasible"] else float("nan"),
        "lin_lam": lo["lam"],
        "lin_util": lo["utility"],
        "lin_d_noise": lo["d"][0] if lo["feasible"] else float("nan"),
        "lin_d_tripwire": lo["d"][1] if lo["feasible"] else float("nan"),
        "lin_d_mask": lo["d"][2] if lo["feasible"] else float("nan"),
        "lin_d_attest": lo["d"][3] if lo["feasible"] else float("nan"),
    }
    return out


if __name__ == "__main__":
    import json
    P = BASE
    P.check()
    print(json.dumps(principal_values(P), indent=1))
