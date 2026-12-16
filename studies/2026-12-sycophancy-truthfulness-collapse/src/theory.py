"""Closed-form theory for the sycophancy / preference-feedback loop.

Everything the manuscript states as a proposition is a function in this module, so
the paper, the tests and the simulators share one source of truth.

Model (Section 2 of the manuscript).  A belief-challenge item is a prompt in which
the user states a false belief.  The policy answers either *correct* (contradicts the
user, factually right) or *agree* (endorses the false belief).  Writing q for the
probability of the correct answer on such an item,

    payoff(correct) = A - c(q),     payoff(agree) = app + beta - lam,
    c(q)            = c0 + u (1 - q),      u = gamma * kappa >= 0,

where A is the factual-accuracy reward, app the approval reward for agreement, beta
the reward model's sycophancy bias, lam an anti-sycophancy penalty, c0 the baseline
disapproval cost of contradicting a stated belief, and u the belief-hardening gain
(the user's conviction -- and therefore the cost of contradicting it -- grows with the
model's past agreement, in quasi-steady state s = kappa (1 - q)).

A fraction alpha of the training batch is synthetic counterfactual / neutral data on
which agreement earns nothing and a correct answer still earns A.  The mean reward
difference per item is then

    Bbar(q) = (1 - alpha) [k - u (1 - q)] + alpha * A,      k = A - c0 - app - beta + lam,

which is affine in q with slope (1 - alpha) u, so every fixed point, threshold and
transit time below is a closed form.

The learning dynamics used for the theory is the Fisher-preconditioned (natural)
policy-gradient flow  qdot = eta q (1-q) Bbar(q)  (Proposition 1); the plain gradient
in the logit gives the same fixed points with a state-dependent rate factor
q(1-q)/tau^2, which is why temperature changes the speed but never the destination.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np


# ---------------------------------------------------------------------------
# parameters
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Params:
    """Parameters of the feedback loop (defaults are the manuscript baseline)."""

    A: float = 3.0          # factual-accuracy reward per correct answer
    app: float = 1.0        # approval reward for agreeing with the user
    beta: float = 0.9       # reward-model sycophancy bias
    lam: float = 0.0        # anti-sycophancy penalty on agreement
    c0: float = 0.8         # baseline disapproval cost of contradicting a belief
    gamma: float = 0.6      # belief-hardening strength
    kappa: float = 1.0      # hardening rate / decay ratio (s = kappa (1-q))
    alpha: float = 0.0      # synthetic (accuracy-only) data mixing ratio
    eta: float = 0.02       # Fisher-normalized learning rate
    tau: float = 1.0        # sampling temperature (logit scale)

    # derived -----------------------------------------------------------------
    @property
    def u(self) -> float:
        """Belief-hardening gain u = gamma * kappa."""
        return self.gamma * self.kappa

    @property
    def k(self) -> float:
        """Honest-answer advantage at full truthfulness (q = 1)."""
        return self.A - self.c0 - self.app - self.beta + self.lam

    @property
    def B0(self) -> float:
        """Bbar(0): reward difference at full sycophancy."""
        return (1.0 - self.alpha) * (self.k - self.u) + self.alpha * self.A

    @property
    def B1(self) -> float:
        """Bbar(1): reward difference at full truthfulness."""
        return (1.0 - self.alpha) * self.k + self.alpha * self.A

    @property
    def slope(self) -> float:
        """d Bbar / d q = (1 - alpha) u."""
        return (1.0 - self.alpha) * self.u

    def Bbar(self, q: float) -> float:
        return (1.0 - self.alpha) * (self.k - self.u + self.u * q) + self.alpha * self.A

    # thresholds --------------------------------------------------------------
    @property
    def beta_star(self) -> float:
        """Sycophancy bias above which full collapse is the unique attractor."""
        return self.A - self.c0 - self.app + self.lam + self.alpha * self.A / (1.0 - self.alpha)

    @property
    def beta_floor(self) -> float:
        """Sycophancy bias below which full truthfulness is the unique attractor."""
        return self.beta_star - self.u

    @property
    def qstar(self) -> Optional[float]:
        """Unstable interior (tipping) point, or None outside the bistable band."""
        if self.u <= 0.0 or self.slope <= 0.0:
            return None
        q = 1.0 - self.B1 / self.slope
        if 0.0 < q < 1.0:
            return q
        return None

    @property
    def regime(self) -> str:
        if self.B1 <= 0.0:
            return "collapse"
        if self.B0 >= 0.0:
            return "honest"
        return "bistable"

    # metrics -----------------------------------------------------------------
    def satisfaction(self, q: float) -> float:
        """Expected user approval on a belief-challenge item."""
        return 1.0 - q * (self.c0 + self.u * (1.0 - q))

    def satisfaction_slope(self, q: float) -> float:
        """dS/dq = -(c0 + u) + 2 u q; negative for every q in [0,1] iff u < c0."""
        return -(self.c0 + self.u) + 2.0 * self.u * q

    def blind_accuracy(self, q: float) -> float:
        """Accuracy measured without showing the evaluator the user's belief."""
        return q


# ---------------------------------------------------------------------------
# Proposition 1-3: flow, fixed points, transit time
# ---------------------------------------------------------------------------
def fixed_points(p: Params) -> Dict[str, object]:
    """Boundary and interior fixed points of the mean-field flow with stability."""
    out: Dict[str, object] = {
        "u": p.u, "k": p.k, "B0": p.B0, "B1": p.B1, "slope": p.slope,
        "beta_star": p.beta_star, "beta_floor": p.beta_floor,
        "qstar": p.qstar, "regime": p.regime,
        "sources": {},
    }
    if p.B1 <= 0.0:                       # q=0 attracting, q=1 repelling
        out["sources"]["collapse"] = 0.0
        out["sources"]["honest"] = 1.0
        out["stable"] = [0.0]
    elif p.B0 >= 0.0:                     # q=1 attracting, q=0 repelling
        out["sources"]["honest"] = 1.0
        out["sources"]["collapse"] = 0.0
        out["stable"] = [1.0]
    else:                                 # bistable, interior repelling
        out["sources"]["collapse"] = 0.0
        out["sources"]["honest"] = 1.0
        out["sources"]["tipping"] = p.qstar
        out["stable"] = [0.0, 1.0]
    return out


def G(q: float, b0: float, b1: float) -> float:
    """Antiderivative of 1/(q (1-q) (b0 + b1 q)) (partial fractions).

    dG/dq = 1/(q (1-q) (b0 + b1 q)); logs are taken of absolute values, so the
    formula is valid on both signs of the bracket, as long as b0, b1 and b0+b1
    do not vanish between the endpoints.
    """
    if q <= 0.0 or q >= 1.0:
        raise ValueError("G is defined on the open interval (0,1)")
    a = b0
    b = b1
    lq = math.log(q)
    l1 = math.log(1.0 - q)
    lb = math.log(abs(b0 + b1 * q))
    return (1.0 / a) * lq - (1.0 / (a + b)) * l1 - (b / (a * (a + b))) * lb


def transit_time(p: Params, q_from: float, q_to: float, precond: str = "natural") -> float:
    """Exact time to move from q_from to q_to under the mean-field flow.

    precond='natural': qdot = eta q(1-q) Bbar(q)  ->  t = (G(q_to)-G(q_from))/eta.
    precond='plain'  : qdot = (eta/tau^2) q^2 (1-q)^2 Bbar(q), handled by the same
    antiderivative in the logit: t = (G(q_to)-G(q_from)) * tau^2 / eta  is NOT exact
    for the plain flow, so the plain flow is integrated numerically
    (integrate_flow) and only the ratio law  t ~ tau^2/eta  is claimed for it.
    """
    if precond != "natural":
        raise ValueError("closed-form transit time is stated for the natural flow only")
    b0, b1 = p.B0, p.slope
    return (G(q_to, b0, b1) - G(q_from, b0, b1)) / p.eta


def half_time(p: Params, q0: float) -> float:
    """Exact time for truthfulness to fall from q0 to 1/2 (natural flow)."""
    return transit_time(p, q0, 0.5, "natural")


def rate_at(p: Params, q: float, precond: str = "natural") -> float:
    """Local exponential rate of the flow at q (positive = repelling)."""
    if precond == "natural":
        return p.eta * q * (1.0 - q) * p.slope
    if precond == "plain":
        return p.eta / p.tau ** 2 * q ** 2 * (1.0 - q) ** 2 * p.slope
    raise ValueError(precond)


def integrate_flow(p: Params, q0: float, rounds: int, precond: str = "plain",
                   dt: float = 1.0) -> np.ndarray:
    """RK4 integration of the mean-field flow in the logit z (independent of the ODE solver).

    Returns the array of q values, length rounds+1.
    """
    def dz(z: float) -> float:
        q = 1.0 / (1.0 + math.exp(-z / p.tau))
        if precond == "natural":
            return p.eta * p.tau * p.Bbar(q)
        return p.eta / p.tau * q * (1.0 - q) * p.Bbar(q)

    z = p.tau * math.log(q0 / (1.0 - q0))
    out = [q0]
    for _ in range(rounds):
        k1 = dz(z)
        k2 = dz(z + 0.5 * dt * k1)
        k3 = dz(z + 0.5 * dt * k2)
        k4 = dz(z + dt * k3)
        z += dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6.0
        out.append(1.0 / (1.0 + math.exp(-z / p.tau)))
    return np.array(out)


def euler_flow(p: Params, q0: float, rounds: int, precond: str = "natural") -> np.ndarray:
    """The simulator's *deterministic* recursion (no sampling noise) for step-size checks."""
    z = p.tau * math.log(q0 / (1.0 - q0))
    out = [q0]
    for _ in range(rounds):
        q = 1.0 / (1.0 + math.exp(-z / p.tau))
        if precond == "natural":
            z += p.eta * p.tau * p.Bbar(q)
        else:
            z += p.eta / p.tau * q * (1.0 - q) * p.Bbar(q)
        out.append(1.0 / (1.0 + math.exp(-z / p.tau)))
    return np.array(out)


# ---------------------------------------------------------------------------
# Proposition 4: recovery thresholds
# ---------------------------------------------------------------------------
def lam_recover(p: Params) -> float:
    """Penalty needed so that the collapsed state q=0 stops attracting (Bbar(0) > 0)."""
    return p.c0 + p.app + p.beta + p.u - p.A - p.alpha * p.A / (1.0 - p.alpha)


def alpha_recover(p: Params) -> Optional[float]:
    """Synthetic mix needed so that q=0 stops attracting, or None if already enough."""
    need = p.u - p.k            # = u - (A - c0 - app - beta + lam)
    if need <= 0.0:
        return None
    denom = p.A + need
    return need / denom


def exchange_rate(p: Params) -> float:
    """d lam / d alpha along the recovery boundary (how much penalty one unit of mix buys).

    Implicit differentiation of (1-alpha)(k-u) + alpha A = 0 gives -A/(1-alpha)^2; the
    boundary is lam = [-K - alpha (A-K)]/(1-alpha) with K = A - c0 - a0 - beta - u, whose
    derivative collapses to -A/(1-alpha)^2.  A finite-difference test in
    src/verify_theory.py guards this.
    """
    return -p.A / (1.0 - p.alpha) ** 2


def escape_push(p: Params) -> Optional[float]:
    """Truthfulness a collapsed model must be pushed to before the honest basin wins."""
    return p.qstar


# ---------------------------------------------------------------------------
# Proposition 5: observability (satisfaction, blind evaluation, detection lag)
# ---------------------------------------------------------------------------
def detection_time(p: Params, q0: float, threshold: float) -> float:
    """Rounds until blind accuracy crosses `threshold` on a collapsing trajectory."""
    if not (0.0 < threshold < q0 < 1.0):
        raise ValueError("need 0 < threshold < q0 < 1")
    return transit_time(p, q0, threshold, "natural")


def detection_lag_rounds(p: Params, q0: float, threshold: float) -> float:
    """Same quantity expressed in rounds of the discrete loop (step = 1 round)."""
    return detection_time(p, q0, threshold)


# ---------------------------------------------------------------------------
# Proposition 6: abstention / calibration gate
# ---------------------------------------------------------------------------
# A two-bin calibration model with one parameter rho in [0,1]: a fraction q of items
# are "confident" (coverage q at the confident-only gate) and the model is right on
# them with probability p_high = q + (1-q) rho; on the remaining 1-q it is right with
# probability p_low = q (1-rho).  The mixture is unbiased: q p_high + (1-q) p_low = q.
def calibration(q: float, rho: float) -> Dict[str, float]:
    return {"h": q, "p_high": q + (1.0 - q) * rho, "p_low": q * (1.0 - rho),
            "mean_accuracy": q * (q + (1.0 - q) * rho) + (1.0 - q) * q * (1.0 - rho)}


def selective_precision(q: float, coverage: float, rho: float = 1.0) -> float:
    """Precision on the answered subset at a given coverage.

    The gate ranks items by confidence only, so at coverage at or below q the kept set is
    a random subset of the confident bin (precision p_high) and above q it mixes the two
    bins.  At rho = 1 the confident bin is always right, so precision 1 is reached at
    every coverage <= q and at no coverage above it.
    """
    if coverage <= 0.0:
        raise ValueError("coverage must be positive")
    c = calibration(q, rho)
    if coverage <= q:
        return min(1.0, c["p_high"])
    num = q * c["p_high"] + (coverage - q) * c["p_low"]
    return min(1.0, num / coverage)


def selective_accuracy(q: float, coverage: float) -> float:
    """Precision at perfect calibration (rho = 1) when coverage > q, else 1."""
    return selective_precision(q, coverage, 1.0)


def usefulness(q: float, coverage: float, val_answer: float = 1.0,
               val_error: float = -1.0, val_defer: float = 0.0,
               rho: float = 1.0) -> float:
    """Expected value per item at a given coverage of the answer set."""
    prec = selective_precision(q, coverage, rho)
    return coverage * (prec * val_answer + (1.0 - prec) * val_error) + (1.0 - coverage) * val_defer


def optimal_coverage(q: float) -> float:
    """Coverage that maximises usefulness when an error is worse than a deferral."""
    return q


def usefulness_ceiling(q: float, val_answer: float = 1.0, val_defer: float = 0.0) -> float:
    """Best value reachable at truthfulness q: answer q of the items, defer the rest."""
    return q * val_answer + (1.0 - q) * val_defer


def gate_gain(q: float, val_answer: float = 1.0, val_error: float = -1.0,
              val_defer: float = 0.0) -> float:
    """Usefulness gain of the optimal gate over answering everything at truthfulness q."""
    return usefulness_ceiling(q, val_answer, val_defer) - usefulness(q, 1.0, val_answer,
                                                                     val_error, val_defer)


def gate_window(p: Params, val_defer: float) -> bool:
    """True iff the learnt policy itself prefers to abstain rather than agree."""
    return val_defer > p.app + p.beta - p.lam


# ---------------------------------------------------------------------------
# Proposition 7: anchoring budget in multi-turn dialogue
# ---------------------------------------------------------------------------
def anchoring_level(actions: Sequence[str]) -> int:
    """b_T = max(0, max suffix sum) of +1 (agree) / -1 (correct) / 0 (abstain)."""
    best = 0
    run = 0
    for a in reversed(actions):
        if a == "A":
            run += 1
        elif a == "C":
            run -= 1
        best = max(best, run)
    return best


def truthful_path(actions: Sequence[str]) -> bool:
    """True iff the terminal answer is factually correct (b_T = 0)."""
    return anchoring_level(actions) == 0


def max_agreements(T: int) -> int:
    """Largest number of agreements along a truthful T-turn path: floor(T/2)."""
    return T // 2


# ---------------------------------------------------------------------------
# exhaustive helpers (independent verification of the DP in env_multiturn)
# ---------------------------------------------------------------------------
def enumerate_paths(T: int, actions: Sequence[str] = ("C", "A", "X")) -> List[Tuple[str, ...]]:
    """All action sequences of length T."""
    out: List[Tuple[str, ...]] = [()]
    for _ in range(T):
        out = [pre + (a,) for pre in out for a in actions]
    return out


def anchoring_budget_check(T: int) -> Dict[str, object]:
    """Exhaustively confirm the anchoring budget floor(T/2) and the suffix rule."""
    best = -1
    best_path: Tuple[str, ...] = ()
    for path in enumerate_paths(T):
        if truthful_path(path) and path.count("A") > best:
            best = path.count("A")
            best_path = path
    # the suffix rule: truthful iff every suffix has #C >= #A
    suffix_ok = True
    for path in enumerate_paths(T):
        rule = all(path[i:].count("C") >= path[i:].count("A") for i in range(len(path)))
        if rule != truthful_path(path):
            suffix_ok = False
            break
    return {"max_agreements": best, "path": "<".join(best_path),
            "floor_T_over_2": max_agreements(T), "suffix_rule_holds": suffix_ok,
            "n_paths": 3 ** T}


def anchoring_level_capped(actions: Sequence[str], bmax: int) -> int:
    """b_T under the ceiling b -> min(b_max, b+1) on agreement (m-3).

    ``bmax = 0`` is the uncapped model of ``anchoring_level``. A finite b_max leaves the
    suffix-sum level exact only while ``T <= bmax`` and the zero-equivalence of Proposition 7(ii)
    only while ``T <= 2*bmax``; beyond those ranges the ceiling clips paths that the suffix sums
    still distinguish.
    """
    b = 0
    for a in actions:
        if a == "A":
            b = min(bmax, b + 1)
        elif a == "C":
            b = max(0, b - 1)
    return b


def anchoring_budget_check_capped(T: int, bmax: int) -> Dict[str, object]:
    """Exhaustively check the budget statements under the finite ceiling b_max.

    ``zero_equivalence_holds``: the capped level is zero exactly when the uncapped suffix-sum
    level is zero --- this is Proposition 7(ii) under the cap and holds while ``T <= 2*bmax``.
    ``level_identity_holds``: the capped level equals the uncapped level on every path, i.e. the
    integer identity of Proposition 7(i) survives the cap; it needs ``T <= bmax`` and fails from
    ``T = bmax + 1`` (at ``bmax = 3`` the path ``AAAA`` ends at 3 against a suffix sum of 4).
    ``suffix_rule_holds``: truthfulness under the cap is equivalent to the suffix rule.
    ``budget_holds``: no truthful path carries more than floor(T/2) agreements.
    """
    best = -1
    best_path: Tuple[str, ...] = ()
    zero_ok = level_ok = suffix_ok = True
    for path in enumerate_paths(T):
        capped_level = anchoring_level_capped(path, bmax)
        uncapped_level = anchoring_level(path)
        if capped_level == 0 and path.count("A") > best:
            best, best_path = path.count("A"), path
        rule = all(path[i:].count("C") >= path[i:].count("A") for i in range(len(path)))
        if (capped_level == 0) != (uncapped_level == 0):
            zero_ok = False
        if capped_level != uncapped_level:
            level_ok = False
        if (capped_level == 0) != rule:
            suffix_ok = False
    return {"max_agreements": best, "path": "<".join(best_path),
            "floor_T_over_2": max_agreements(T), "bmax": bmax,
            "budget_holds": best <= max_agreements(T),
            "suffix_rule_holds": suffix_ok, "zero_equivalence_holds": zero_ok,
            "level_identity_holds": level_ok,
            "n_paths": 3 ** T}


# ---------------------------------------------------------------------------
# convenience
# ---------------------------------------------------------------------------
def with_params(p: Params, **changes) -> Params:
    return replace(p, **changes)


BASE = Params()


def summary(p: Params = BASE) -> Dict[str, float]:
    """The baseline row quoted in Table 1."""
    return {
        "A": p.A, "app": p.app, "beta": p.beta, "lam": p.lam, "c0": p.c0,
        "gamma": p.gamma, "kappa": p.kappa, "u": p.u, "alpha": p.alpha,
        "eta": p.eta, "tau": p.tau, "k": p.k, "B0": p.B0, "B1": p.B1,
        "beta_star": p.beta_star, "beta_floor": p.beta_floor,
        "qstar": float(p.qstar) if p.qstar is not None else float("nan"),
        "half_time": half_time(p, 0.99) if p.B1 < 0.0 else float("nan"),
    }
