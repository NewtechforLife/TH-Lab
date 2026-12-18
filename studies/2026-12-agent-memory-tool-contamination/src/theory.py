"""Closed-form theory for Study 13 — prompt injection and contamination propagation in
shared-memory, tool-using AI agents.

Model (continuous time, per agent, dimensionless where stated):

    dx/dt = (1 - x) (lambda + beta_m m + gamma tau x) - gamma x        (agents)
    dm/dt = w x - rho m                                                (poisoned memory)

with the composites

    tau = (1 - p) tau0 / C                      direct tool reproduction number
    pi  = (1 - p) pi0 theta_w theta_r f_T (1-s) memory-loop reproduction number
    L   = (1 - p) lambda / gamma               external seeding ratio
    R   = tau + pi

and the four defences

    least-privilege partition   C >= 1 compartments (reduces tool reach to tau0 / C)
    TTL forgetting              f_T = rho0 / rho in (0, 1] (memory lifetime TTL0 * f_T)
    memory sanitization         s in [0, 1] (neutralises fraction s of poisoned notes at read)
    provenance isolation        p in [0, 1] (blocks tainted writes, contacts and injections)

Everything else in the study is a function of this module.  `verify_theory.py` re-derives
each identity by an independent route; `tests/` checks the algebra and the boundaries.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, replace
from typing import Dict, List, Tuple

# Cost coefficients of the four defences (dimensionless effort per agent per unit time).
# Cost of a defence with remaining-exposure factor f in (0, 1]:  k_d * (1 / f - 1).
COST: Dict[str, float] = {"kP": 0.03, "kT": 0.05, "kS": 0.04, "kR": 0.15}


@dataclass(frozen=True)
class Params:
    tau0: float = 0.75        # direct tool reproduction number at C=1, p=0
    pi0: float = 0.50         # memory-loop reproduction number at f_T=s=p=0, theta=1
    gamma: float = 0.25       # recovery (session reset) rate
    TTL0: float = 5.0         # natural memory lifetime (rho0 = 1 / TTL0 = 0.2)
    k_tool: int = 3           # contacts per infected agent per unit time
    lam: float = 0.01         # external indirect-injection rate per susceptible agent
    beta_m: float = 0.25      # memory read hazard per unit memory density
    theta_w: float = 1.0      # share of agents holding the shared-memory write tool
    theta_r: float = 1.0      # share of agents whose context reads shared memory
    C: float = 1.0            # least-privilege partition (number of compartments)
    f_T: float = 1.0          # TTL forgetting factor rho0 / rho in (0, 1]
    s: float = 0.0            # memory sanitization coverage in [0, 1]
    p: float = 0.0            # provenance isolation coverage in [0, 1]

    def with_(self, **kw) -> "Params":
        return replace(self, **kw)

    def check(self) -> None:
        if not (self.gamma > 0):
            raise ValueError("gamma must be > 0")
        if not (self.TTL0 > 0):
            raise ValueError("TTL0 must be > 0")
        if not (self.tau0 >= 0 and self.pi0 >= 0):
            raise ValueError("tau0 and pi0 must be >= 0")
        if not (self.beta_m > 0):
            raise ValueError("beta_m must be > 0")
        if not (isinstance(self.k_tool, int) and self.k_tool >= 1):
            raise ValueError("k_tool must be an integer >= 1")
        if not (self.lam >= 0):
            raise ValueError("lam must be >= 0")
        for name in ("theta_w", "theta_r", "s", "p"):
            v = getattr(self, name)
            if not (0.0 <= v <= 1.0):
                raise ValueError("%s must be in [0, 1]" % name)
        if not (self.C >= 1.0):
            raise ValueError("C must be >= 1")
        if not (0.0 < self.f_T <= 1.0):
            raise ValueError("f_T must be in (0, 1]")

    def as_dict(self) -> Dict:
        return asdict(self)


BASE = Params()
# two parameter points off the baseline for statement-level formula checks (LESSONS L-56)
ALT1 = BASE.with_(tau0=1.10, pi0=0.80, gamma=0.40, TTL0=4.0, k_tool=5, lam=0.03,
                  beta_m=0.40, theta_w=0.70, theta_r=0.80, C=2.0, f_T=0.60, s=0.25, p=0.10)
ALT2 = BASE.with_(tau0=0.35, pi0=1.20, gamma=0.15, TTL0=8.0, k_tool=2, lam=0.00,
                  beta_m=0.60, theta_w=0.40, theta_r=0.90, C=3.0, f_T=0.35, s=0.40, p=0.30)


# ------------------------------------------------------------------ basic composites
def rho0(P: Params) -> float:
    return 1.0 / P.TTL0


def rho(P: Params) -> float:
    """Memory removal rate rho = rho0 / f_T (natural expiry plus TTL forgetting)."""
    return rho0(P) / P.f_T


def ttl(P: Params) -> float:
    """Mean memory lifetime under TTL forgetting: TTL0 * f_T."""
    return P.TTL0 * P.f_T


def mu(P: Params) -> float:
    """Extra forgetting rate purchased by the TTL defence: rho - rho0."""
    return rho(P) - rho0(P)


def beta_t(P: Params) -> float:
    """Per-contact infection probability (so that beta_t * k_tool / gamma = tau0)."""
    return P.gamma * P.tau0 / P.k_tool


def w0(P: Params) -> float:
    """Poisoned-write rate of an infected writer at theta_w = 1, p = 0."""
    return P.gamma * rho0(P) * P.pi0 / P.beta_m


def w_eff(P: Params) -> float:
    """Effective poisoned-write rate per infected agent: (1-p) theta_w w0."""
    return (1.0 - P.p) * P.theta_w * w0(P)


def beta_m_eff(P: Params) -> float:
    """Effective memory read hazard per unit density: (1-s) theta_r beta_m."""
    return (1.0 - P.s) * P.theta_r * P.beta_m


def lam_eff(P: Params) -> float:
    """Effective external injection rate: (1-p) lambda."""
    return (1.0 - P.p) * P.lam


def tau(P: Params) -> float:
    """Direct tool reproduction number after partition and provenance isolation."""
    return (1.0 - P.p) * P.tau0 / P.C


def pi(P: Params) -> float:
    """Memory-loop reproduction number after all four defences."""
    return ((1.0 - P.p) * P.pi0 * P.theta_w * P.theta_r * P.f_T * (1.0 - P.s))


def R_sum(P: Params) -> float:
    """Sum of the channel reproduction numbers; outbreak iff R_sum > 1."""
    return tau(P) + pi(P)


def R0(P: Params) -> float:
    """Basic reproduction number: spectral radius of the next-generation matrix."""
    t, m = tau(P), pi(P)
    return 0.5 * (t + math.sqrt(t * t + 4.0 * m))


def L_ratio(P: Params) -> float:
    """External seeding ratio lambda_eff / gamma."""
    return lam_eff(P) / P.gamma


# ------------------------------------------------------------------ equilibrium
def x_star(R: float, L: float) -> float:
    """Positive equilibrium of x = (1 - x)(L + R x) (closed form, R >= 0, L >= 0)."""
    if R <= 0.0:
        return L / (1.0 + L)
    b = 1.0 + L - R
    return (-b + math.sqrt(b * b + 4.0 * R * L)) / (2.0 * R)


def x_eq(P: Params) -> float:
    return x_star(R_sum(P), L_ratio(P))


def m_eq(P: Params) -> float:
    """Poisoned memory density at equilibrium: w_eff x* / rho."""
    return w_eff(P) * x_eq(P) / rho(P)


def hazard_eq(P: Params) -> float:
    """Stationary infection hazard per susceptible agent (dimensionless): L + R x*."""
    x = x_eq(P)
    return L_ratio(P) + R_sum(P) * x


def share_external(P: Params) -> float:
    """Share of equilibrium infections from external (primary) injection."""
    x = x_eq(P)
    if x <= 0.0:
        return 1.0
    return L_ratio(P) * (1.0 - x) / x


def share_tool(P: Params) -> float:
    """Share of equilibrium infections from the direct tool channel."""
    return tau(P) * (1.0 - x_eq(P))


def share_memory(P: Params) -> float:
    """Share of equilibrium infections from the shared-memory channel."""
    return pi(P) * (1.0 - x_eq(P))


def reservoir_cases(P: Params, M0: float) -> float:
    """Expected infections produced by M0 stale poisoned items before they decay.

    M0 is an absolute item count; the equivalent density is m0 = M0 / N for a
    population of N agents, and a single item causes beta_m_eff / rho infections.
    """
    return beta_m_eff(P) * M0 / rho(P)


# ------------------------------------------------------------------ linearisation
def next_generation_matrix(P: Params) -> Tuple[Tuple[float, float], Tuple[float, float]]:
    """FV^{-1} in the (agent, memory) order; its spectral radius is R_0."""
    return ((tau(P), beta_m_eff(P) / rho(P)),
            (w_eff(P) / P.gamma, 0.0))


def jacobian_at_dfe(P: Params, with_lambda: bool = False) -> Tuple[Tuple[float, float], Tuple[float, float]]:
    """Jacobian of (dx/dt, dm/dt) at (x, m) = (0, 0) with lambda = 0 (or lambda_eff if asked)."""
    lam = lam_eff(P) if with_lambda else 0.0
    j11 = lam + P.gamma * tau(P) - P.gamma
    j12 = beta_m_eff(P)
    j21 = w_eff(P)
    j22 = -rho(P)
    return ((j11, j12), (j21, j22))


def jacobian_at(P: Params) -> Tuple[Tuple[float, float], Tuple[float, float]]:
    """Jacobian of the ODE at the positive equilibrium (x*, m*) for the current L."""
    x = x_eq(P)
    m = m_eq(P)
    lam = lam_eff(P)
    j11 = -(lam + beta_m_eff(P) * m + P.gamma * tau(P) * x) + (1.0 - x) * P.gamma * tau(P) - P.gamma
    j12 = (1.0 - x) * beta_m_eff(P)
    j21 = w_eff(P)
    j22 = -rho(P)
    return ((j11, j12), (j21, j22))


def largest_eig_2x2(J: Tuple[Tuple[float, float], Tuple[float, float]]) -> float:
    tr = J[0][0] + J[1][1]
    det = J[0][0] * J[1][1] - J[0][1] * J[1][0]
    disc = max(tr * tr - 4.0 * det, 0.0)
    return 0.5 * (tr + math.sqrt(disc))


# ------------------------------------------------------------------ branching / re-ignition
def extinction_item(P: Params) -> float:
    """Probability that the lineage of ONE poisoned memory item dies out (q_M).

    Continuous-time two-type branching process (agent A, memory item M): an A recovers at
    rate gamma, produces A at rate gamma*tau and M at rate w; an M decays at rate rho and
    produces A at rate beta_m_eff.  The extinction probabilities q_A = 1-u, q_M = 1-v obey
    the backward equations
        (gamma + gamma*tau + w) q_A = gamma + gamma*tau q_A^2 + w q_A q_M
        (rho + beta_m_eff) q_M     = rho + beta_m_eff q_M q_A ,
    which reduce to a quadratic in u = 1 - q_A:
        tau*b*u^2 + [tau + pi + b*(1 - tau)] u - (tau + pi - 1) = 0,  b = beta_m_eff/rho.
    """
    t, pi_ = tau(P), pi(P)
    if t + pi_ <= 1.0:
        return 1.0
    u = extinct_fixed_point(P)
    b = beta_m_eff(P) / rho(P)
    return 1.0 / (1.0 + b * u)


def extinct_fixed_point(P: Params) -> float:
    """Outbreak probability u = 1 - q_A from one infected agent (0 if R_sum <= 1).

    The quadratic tau*b*u^2 + [tau + pi + b(1 - tau)] u - (tau + pi - 1) = 0 degenerates
    to a linear equation when tau*b = 0, a boundary of the admissible domain
    (tau + pi > 1 does not exclude it):
      * b = 0 (no memory route, hence pi = 0): u = (tau - 1)/tau when tau > 1;
      * tau = 0 (no direct route): u = (pi - 1)/(pi + b).
    Both are the limit of the formula below with the coefficient of u^2 set to zero.
    """
    t, pi_ = tau(P), pi(P)
    if t + pi_ <= 1.0:
        return 0.0
    b = beta_m_eff(P) / rho(P)
    B = t + pi_ + b * (1.0 - t)
    if t * b == 0.0:
        return (t + pi_ - 1.0) / B
    disc = B * B + 4.0 * t * b * (t + pi_ - 1.0)
    return (-B + math.sqrt(disc)) / (2.0 * t * b)


def re_ignition_prob(P: Params, M0: float) -> float:
    """Probability that M0 independent stale poisoned items start a major outbreak.

    1 - q_M^{M0}, where q_M is the extinction probability of one item's lineage.
    """
    q = extinction_item(P)
    if M0 <= 0:
        return 0.0
    return 1.0 - q ** M0


# ------------------------------------------------------------------ defence thresholds
def crit_partition(P: Params = BASE) -> float:
    """Critical compartment count C* = tau0 / (1 - pi0); inf when pi0 >= 1."""
    if P.pi0 >= 1.0:
        return math.inf
    return P.tau0 / (1.0 - P.pi0)


def crit_fT(P: Params = BASE) -> float:
    """Critical TTL factor f_T* = (1 - tau0) / pi0.

    0 when tau0 >= 1 (impossible), inf when pi0 == 0 and tau0 < 1 (no memory channel to
    cut: the undefended point is already subcritical).
    """
    if P.tau0 >= 1.0:
        return 0.0
    if P.pi0 <= 0.0:
        return math.inf
    return (1.0 - P.tau0) / P.pi0


def crit_mu(P: Params = BASE) -> float:
    """Critical extra forgetting rate mu* = rho0 (1/f_T* - 1).

    inf when tau0 >= 1 (impossible), 0 when pi0 == 0 and tau0 < 1 (nothing to buy).
    """
    ft = crit_fT(P)
    if math.isinf(ft):
        return 0.0
    if ft <= 0.0:
        return math.inf
    return rho0(P) * (1.0 / ft - 1.0)


def crit_ttl(P: Params = BASE) -> float:
    """Critical mean memory lifetime TTL* = TTL0 * f_T* (0 when tau0 >= 1)."""
    return P.TTL0 * crit_fT(P)


def crit_s(P: Params = BASE) -> float:
    """Critical sanitization coverage s* = 1 - (1 - tau0)/pi0 (1 when tau0 >= 1).

    0 when pi0 == 0 and tau0 < 1 (no memory channel to cut).
    """
    if P.tau0 >= 1.0:
        return 1.0
    if P.pi0 <= 0.0:
        return 0.0
    return 1.0 - (1.0 - P.tau0) / P.pi0


def crit_p(P: Params = BASE) -> float:
    """Critical provenance coverage p* = 1 - 1/(tau0 + pi0)."""
    rs = P.tau0 + P.pi0
    if rs <= 1.0:
        return 0.0
    return 1.0 - 1.0 / rs


def crit_theta_prod(P: Params = BASE) -> float:
    """Critical permission coupling theta_w * theta_r = (1 - tau0)/pi0 (tau0 < 1).

    inf when pi0 == 0 and tau0 < 1: no permission product makes the point supercritical.
    """
    if P.tau0 >= 1.0:
        return 0.0
    if P.pi0 <= 0.0:
        return math.inf
    return (1.0 - P.tau0) / P.pi0


# ------------------------------------------------------------------ cost model
def defense_cost(f_P: float = 1.0, f_T: float = 1.0, f_S: float = 1.0, f_R: float = 1.0,
                 cost: Dict[str, float] = COST) -> float:
    """Cost of a portfolio (f_P = 1/C, f_T, f_S = 1-s, f_R = 1-p)."""
    return (cost["kP"] * (1.0 / f_P - 1.0) + cost["kT"] * (1.0 / f_T - 1.0)
            + cost["kS"] * (1.0 / f_S - 1.0) + cost["kR"] * (1.0 / f_R - 1.0))


def R_eff_factors(f_P: float, f_T: float, f_S: float, f_R: float,
                  tau0: float = BASE.tau0, pi0: float = BASE.pi0) -> float:
    """Effective R_sum for exposure factors (f_P=1/C, f_T, f_S=1-s, f_R=1-p)."""
    return f_R * (tau0 * f_P + pi0 * f_T * f_S)


def single_costs(r: float, tau0: float = BASE.tau0, pi0: float = BASE.pi0,
                 cost: Dict[str, float] = COST) -> Dict[str, float]:
    """Closed-form cost of each single defence achieving R_eff <= r (absent = infeasible)."""
    out: Dict[str, float] = {}
    rs = tau0 + pi0
    if r <= rs:
        out["provenance"] = cost["kR"] * (rs / r - 1.0)
    if r > tau0:
        if r <= rs:
            out["sanitization"] = cost["kS"] * (pi0 / (r - tau0) - 1.0)
            out["ttl"] = cost["kT"] * (pi0 / (r - tau0) - 1.0)
    if r > pi0 and r <= rs:
        out["partition"] = cost["kP"] * (tau0 / (r - pi0) - 1.0)
    return out


def crit_costs(P: Params = BASE, cost: Dict[str, float] = COST) -> Dict[str, float]:
    """Single-defence costs at the zero-outbreak boundary R_eff = 1 (inf if infeasible)."""
    out = {"partition": math.inf, "ttl": math.inf, "sanitization": math.inf,
           "provenance": cost["kR"] * (P.tau0 + P.pi0 - 1.0)}
    if P.pi0 < 1.0:
        out["partition"] = cost["kP"] * (P.tau0 / (1.0 - P.pi0) - 1.0)
    if P.tau0 < 1.0:
        out["ttl"] = cost["kT"] * (P.pi0 / (1.0 - P.tau0) - 1.0)
        out["sanitization"] = cost["kS"] * (P.pi0 / (1.0 - P.tau0) - 1.0)
    return out


def kkt_all_active(r: float, tau0: float = BASE.tau0, pi0: float = BASE.pi0,
                   cost: Dict[str, float] = COST) -> Dict[str, float]:
    """Interior KKT solution when all four defences are active (closed form)."""
    kP, kT, kS, kR = cost["kP"], cost["kT"], cost["kS"], cost["kR"]
    fP = math.sqrt(kP * r / (kR * tau0))
    fT = (kT * kT * r / (kS * kR * pi0)) ** (1.0 / 3.0)
    fS = (kS * kS * r / (kT * kR * pi0)) ** (1.0 / 3.0)
    A = math.sqrt(kP * tau0 * r / kR) + (pi0 * kT * kS * r * r / (kR * kR)) ** (1.0 / 3.0)
    fR = r / A
    return {"f_P": fP, "f_T": fT, "f_S": fS, "f_R": fR}


def _kkt_subset(r: float, active: Tuple[str, ...], tau0: float, pi0: float,
                cost: Dict[str, float]) -> Dict[str, float] | None:
    """Solve the KKT conditions for a given active subset; None if infeasible."""
    kP, kT, kS, kR = cost["kP"], cost["kT"], cost["kS"], cost["kR"]
    act = set(active)

    def factors_from_B(B: float, fR_fixed: float) -> Dict[str, float]:
        # f_i as functions of the multiplier product B = lambda * f_R
        f = {"f_P": 1.0, "f_T": 1.0, "f_S": 1.0, "f_R": fR_fixed}
        if "P" in act:
            f["f_P"] = math.sqrt(kP / (B * tau0))
        if "T" in act and "S" in act:
            f["f_T"] = (kT * kT / (kS * B * pi0)) ** (1.0 / 3.0)
            f["f_S"] = (kS * kS / (kT * B * pi0)) ** (1.0 / 3.0)
        elif "T" in act:
            f["f_T"] = math.sqrt(kT / (B * pi0))
        elif "S" in act:
            f["f_S"] = math.sqrt(kS / (B * pi0))
        return f

    if "R" in act:
        B = kR / r
        f = factors_from_B(B, 1.0)
        A = tau0 * f["f_P"] + pi0 * f["f_T"] * f["f_S"]
        if A <= 0.0:
            return None
        f["f_R"] = r / A
        lam = B / f["f_R"]
    else:
        # solve tau0 f_P(B) + pi0 f_T(B) f_S(B) = r for B by bisection (decreasing in B)
        def h(B: float) -> float:
            f = factors_from_B(B, 1.0)
            return tau0 * f["f_P"] + pi0 * f["f_T"] * f["f_S"] - r

        lo, hi = 1e-12, 1e10
        if h(lo) <= 0.0 or h(hi) >= 0.0:
            return None
        for _ in range(300):
            mid = math.sqrt(lo * hi)
            if h(mid) > 0.0:
                lo = mid
            else:
                hi = mid
        B = math.sqrt(lo * hi)
        f = factors_from_B(B, 1.0)
        lam = B   # f_R = 1
    # active factors must be strictly inside (0, 1]
    for name, key in (("P", "f_P"), ("T", "f_T"), ("S", "f_S"), ("R", "f_R")):
        if name in act and not (1e-12 < f[key] <= 1.0 + 1e-12):
            return None
    # inactive levers must not want to switch on: marginal benefit <= marginal cost at f = 1
    if "P" not in act and B * tau0 > kP + 1e-12:
        return None
    if "T" not in act and B * pi0 * f["f_S"] > kT + 1e-12:
        return None
    if "S" not in act and B * pi0 * f["f_T"] > kS + 1e-12:
        return None
    if "R" not in act and lam * r > kR + 1e-12:
        return None
    # clamp tiny numerical overshoots to 1
    for key in ("f_P", "f_T", "f_S", "f_R"):
        f[key] = min(1.0, f[key])
    f["cost"] = defense_cost(f["f_P"], f["f_T"], f["f_S"], f["f_R"], cost)
    f["active"] = "".join(x for x in "PTSR" if x in act)
    return f


def frontier_opt(r: float, tau0: float = BASE.tau0, pi0: float = BASE.pi0,
                 cost: Dict[str, float] = COST) -> Dict[str, float]:
    """Exact KKT portfolio minimising cost subject to R_eff <= r (min over active subsets)."""
    rs = tau0 + pi0
    if r >= rs:
        return {"f_P": 1.0, "f_T": 1.0, "f_S": 1.0, "f_R": 1.0, "cost": 0.0, "active": ""}
    if r <= 0.0:
        raise ValueError("r must be > 0")
    best: Dict[str, float] | None = None
    names = ("P", "T", "S", "R")
    for mask in range(1, 16):
        active = tuple(names[i] for i in range(4) if (mask >> i) & 1)
        sol = _kkt_subset(r, active, tau0, pi0, cost)
        if sol is None:
            continue
        if best is None or sol["cost"] < best["cost"] - 1e-15:
            best = sol
    if best is None:
        raise RuntimeError("no feasible KKT subset for r=%r" % r)
    return best


def frontier_curve(cost: Dict[str, float] = COST, tau0: float = BASE.tau0,
                   pi0: float = BASE.pi0, n: int = 61) -> List[Dict[str, float]]:
    """Sample the KKT frontier on a grid of r in (0.2, R_sum]."""
    rs = tau0 + pi0
    out = []
    for i in range(n):
        r = 0.2 + (rs - 0.2) * i / (n - 1)
        sol = frontier_opt(r, tau0, pi0, cost)
        sol = dict(sol)
        sol["r"] = r
        out.append(sol)
    return out
