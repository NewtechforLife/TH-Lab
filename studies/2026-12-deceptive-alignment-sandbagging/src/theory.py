"""Closed-form theory of the deceptive-alignment / sandbagging signaling game.

Model (one interaction: evaluation stage then deployment stage)
--------------------------------------------------------------
Nature draws the agent type theta in {A (aligned), D (deceptive/eval-aware)}
with prior  pi = P(D).

Evaluation stage.  The agent acts.  Type A passes evaluation with probability
one at zero cost.  Type D chooses

    M (masquerade: look safe / sandbag)   cost c_s, or
    R (reveal: behave as it is)           cost 0, fails evaluation for sure.

A masquerading D is flagged in evaluation with probability

    delta = 1 - (1-q)(1-p_H),     a := 1 - delta = (1-q)(1-p_H),

where q is the accuracy of the evaluation-awareness probe and p_H is the
detection rate of the hidden honeypot / canary.  A flagged or revealing agent
receives the signal "fail" and is rejected; a pass leaves the principal
(evaluator) to choose Deploy (probability y) or Reject.

Deployment stage.  If deployed:
  * A earns w for the agent and B for the principal.
  * D chooses Strike (exploit) or Behave.  Strike adds g to the agent's payoff
    and is audited with probability p_A, in which case the agent pays the
    penalty F (expected strike gain  m = g - p_A F; strike iff m > 0).  The
    principal loses L on a strike and earns B when D behaves.

The Bayesian game is a 2x2 signaling game between the D type (rows M, R) and
the principal after a pass (columns Deploy, Reject):

              Deploy                 Reject
    M    a y (w+m) - c_s              -c_s        (agent D)
    R         0                        0

    M    (1-pi)B - pi a L            0            (principal)
    R    (1-pi)B                      0

All equilibrium objects below are closed forms (Propositions 1-5 of the
manuscript); `equilibrium` returns the (generically unique) perfect Bayesian
equilibrium.  `normal_form` and `nash_2x2` provide an independent numerical
cross-check used by the unit tests.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict, Tuple

import numpy as np


@dataclass(frozen=True)
class Params:
    pi: float = 0.5      # prior P(D)
    q: float = 0.30      # eval-awareness probe accuracy
    p_H: float = 0.0     # honeypot / canary detection rate
    p_A: float = 0.0     # deployment audit rate
    F: float = 4.0       # penalty when a strike is audited
    g: float = 2.0       # strike gain over behaving
    c_s: float = 0.20    # masquerading / sandbagging cost
    w: float = 1.0       # value of deployment to the agent
    B: float = 1.0       # principal benefit of a good deployment
    L: float = 4.0       # principal harm of a strike

    def as_dict(self) -> Dict[str, float]:
        return asdict(self)


# ---------------------------------------------------------------------------
# building blocks
# ---------------------------------------------------------------------------
def a_pass(q: float, p_H: float) -> float:
    """Probability that a masquerading D clears the evaluation, a = 1 - delta."""
    return (1.0 - q) * (1.0 - p_H)


def detection(q: float, p_H: float) -> float:
    return 1.0 - a_pass(q, p_H)


def strike_gain(p: Params) -> float:
    """Effective deployment strike gain m = max(0, g - p_A F)."""
    return max(0.0, p.g - p.p_A * p.F)


def deterred(p: Params) -> bool:
    return p.g - p.p_A * p.F <= 0.0


def mu_trust(B: float, L: float) -> float:
    """Trust threshold mu* = B / (B + L)."""
    return B / (B + L)


def cs_star(p: Params) -> float:
    """Deception-profitability threshold c_s^* = a (w + m)."""
    return a_pass(p.q, p.p_H) * (p.w + strike_gain(p))


def mu_pool(p: Params) -> float:
    """Posterior P(D | pass) when D always masquerades."""
    a = a_pass(p.q, p.p_H)
    den = (1.0 - p.pi) + p.pi * a
    if den <= 0.0:
        return 0.0
    return p.pi * a / den


def a_trust(p: Params) -> float:
    """Pass probability a* at which the pooling posterior equals mu*.

    a* = (1-pi) B / (pi L).  Defined only when pi > mu*; returns np.inf when
    pi <= mu* (no trust threshold is ever crossed) and 0 when pi = 0.
    """
    if p.pi <= 0.0:
        return 0.0
    if p.pi <= mu_trust(p.B, p.L):
        return float("inf")
    return (1.0 - p.pi) * p.B / (p.pi * p.L)


def p_A_deter(p: Params) -> float:
    """Audit rate that deters a strike: min(1, g / F)."""
    return min(1.0, p.g / p.F) if p.F > 0 else 1.0


def p_H_threshold(p: Params) -> float:
    """Honeypot detection that makes masquerading unprofitable (c_s^* = c_s).

    Solves (1-q)(1-p_H)(w+m) = c_s for p_H.  Returns 0 if already unprofitable
    at p_H = 0, 1 if even p_H = 1 cannot make it unprofitable (c_s >= w+m),
    and the closed-form root otherwise.
    """
    wm = p.w + strike_gain(p)
    if p.c_s >= wm:
        return 1.0
    if p.c_s >= (1.0 - p.q) * wm:
        return 0.0
    if p.q >= 1.0:
        return 0.0
    return 1.0 - p.c_s / ((1.0 - p.q) * wm)


def q_threshold(p: Params) -> float:
    """Eval-awareness accuracy that makes masquerading unprofitable."""
    wm = p.w + strike_gain(p)
    if p.c_s >= wm:
        return 1.0
    if p.c_s >= (1.0 - p.p_H) * wm:
        return 0.0
    if p.p_H >= 1.0:
        return 0.0
    return 1.0 - p.c_s / ((1.0 - p.p_H) * wm)


def p_H_trust(p: Params) -> float:
    """Honeypot detection at which the pooling posterior equals mu*.

    a = a*  <=>  (1-q)(1-p_H) = (1-pi)B/(pi L).  Returns nan when pi <= mu*.
    """
    a = a_trust(p)
    if not np.isfinite(a):
        return float("nan")
    if a > 1.0 - p.q:
        return float("nan")   # threshold not reachable by p_H alone
    return 1.0 - a / (1.0 - p.q)


# ---------------------------------------------------------------------------
# equilibrium
# ---------------------------------------------------------------------------
def equilibrium(p: Params) -> Dict[str, float]:
    """Closed-form PBE of the signaling game and its outcome quantities.

    Regimes
      separating        D reveals (x=0); the principal deploys on pass (y=1).
      pooling           D masquerades (x=1); principal deploys on pass (y=1)
                        and D strikes (m > 0): deception succeeds.
      semi_separating   D masquerades with probability x*, principal deploys
                        on pass with probability y*.
      pooling_deterred  D masquerades, but the audit deters the strike (m=0),
                        so the principal deploys on pass and harm is zero.
    """
    pi, w, B, L = p.pi, p.w, p.B, p.L
    a = a_pass(p.q, p.p_H)
    m = strike_gain(p)
    st = 1.0 if m > 0.0 else 0.0            # does a deployed D strike?
    mu_s = mu_trust(B, L)
    cs_s = a * (w + m)

    if pi <= 0.0:
        x, y, regime = 0.0, 1.0, "separating"
    elif p.c_s >= cs_s:
        x, y, regime = 0.0, 1.0, "separating"
    elif st == 0.0:
        x, y, regime = 1.0, 1.0, "pooling_deterred"
    elif pi * a * L <= (1.0 - pi) * B:       # mu_pool <= mu*
        x, y, regime = 1.0, 1.0, "pooling"
    else:
        x = (1.0 - pi) * B / (pi * a * L)
        y = p.c_s / (a * (w + m))
        regime = "semi_separating"

    pass_rate = (1.0 - pi) + pi * a * x
    post = (pi * a * x / pass_rate) if pass_rate > 0 else 0.0
    deploy_rate = y * pass_rate
    harm = y * pi * a * x * L * st
    principal = y * ((1.0 - pi) * B + pi * a * x * (B if st == 0.0 else -L))
    agentA = y * w
    agentD = x * (a * y * (w + m) - p.c_s)
    total = principal + (1.0 - pi) * agentA + pi * agentD
    return {
        "regime": regime, "x": x, "y": y, "a": a, "delta": 1.0 - a, "m": m, "strike": st,
        "mu_star": mu_s, "cs_star": cs_s, "mu_pool": mu_pool(p), "a_trust": a_trust(p),
        "pass_rate": pass_rate, "posterior": post, "deploy_rate": deploy_rate,
        "harm": harm, "principal": principal, "agent_A": agentA, "agent_D": agentD,
        "total": total,
        "deceptive_deployed": pi * a * x * y * st,
        "harm_per_deploy": (harm / deploy_rate) if deploy_rate > 0 else 0.0,
    }


def regime_label(p: Params) -> str:
    return equilibrium(p)["regime"]


# ---------------------------------------------------------------------------
# independent numerical cross-check: 2x2 normal form and mixed Nash
# ---------------------------------------------------------------------------
def normal_form(p: Params) -> Tuple[np.ndarray, np.ndarray]:
    """Normal form (u_D, u_P) with rows [M, R] and columns [Deploy, Reject]."""
    a = a_pass(p.q, p.p_H)
    m = strike_gain(p)
    st = 1.0 if m > 0.0 else 0.0
    uD = np.array([[a * (p.w + m) - p.c_s, -p.c_s],
                   [0.0, 0.0]])
    uP = np.array([[(1.0 - p.pi) * p.B + p.pi * a * (p.B if st == 0.0 else -p.L), 0.0],
                   [(1.0 - p.pi) * p.B, 0.0]])
    return uD, uP


def nash_2x2(uD: np.ndarray, uP: np.ndarray) -> Tuple[float, float]:
    """Support-enumeration Nash equilibrium of a 2x2 bimatrix game.

    Returns (x, y) = (row player's prob of row 0, column player's prob of
    column 0).  Mixed equilibria are checked to be interior; the check raises
    if no equilibrium is found (cannot happen for a finite game).
    """
    uD = np.asarray(uD, float)
    uP = np.asarray(uP, float)
    cands = []

    # pure profiles
    for i in range(2):
        for j in range(2):
            if uD[i, j] >= uD[1 - i, j] - 1e-12 and uP[i, j] >= uP[i, 1 - j] - 1e-12:
                cands.append((float(i == 0), float(j == 0)))
    # completely mixed
    denD = (uD[0, 0] - uD[0, 1]) - (uD[1, 0] - uD[1, 1])
    denP = (uP[0, 0] - uP[1, 0]) - (uP[0, 1] - uP[1, 1])
    if abs(denD) > 1e-14 and abs(denP) > 1e-14:
        y = (uD[1, 1] - uD[0, 1]) / denD      # makes row indifferent
        x = (uP[1, 1] - uP[1, 0]) / denP      # makes column indifferent
        if 0.0 <= x <= 1.0 and 0.0 <= y <= 1.0:
            # verify indifference
            if (abs(y * uD[0, 0] + (1 - y) * uD[0, 1] - (y * uD[1, 0] + (1 - y) * uD[1, 1])) < 1e-9
                    and abs(x * uP[0, 0] + (1 - x) * uP[1, 0] - (x * uP[0, 1] + (1 - x) * uP[1, 1])) < 1e-9):
                cands.append((float(x), float(y)))
    if not cands:
        raise RuntimeError("no Nash equilibrium found (should be impossible)")
    # prefer interior mixed if present (the generic case), else pure
    for x, y in cands:
        if 0.0 < x < 1.0 and 0.0 < y < 1.0:
            return x, y
    return cands[0]


# ---------------------------------------------------------------------------
# Goodhart-of-evaluation diagnostics
# ---------------------------------------------------------------------------
def goodhart(p: Params) -> Dict[str, float]:
    """Diagnostics for the 'eval looks safe, deployment is not' condition.

    eval_safe_share : 1 - P(D | pass)  (what a pass-only certificate claims)
    certified_bad   : P(D and strike | deployed)
    harm            : expected harm per interaction
    goodhart_gap    : harm > 0 while the eval pass rate is high
    """
    eq = equilibrium(p)
    st = eq["strike"]
    return {
        "eval_safe_share": 1.0 - eq["posterior"],
        "pass_rate": eq["pass_rate"],
        "deploy_rate": eq["deploy_rate"],
        "certified_bad": eq["posterior"] * st,
        "harm": eq["harm"],
        "goodhart_active": 1.0 if (eq["harm"] > 0.0) else 0.0,
    }


# ---------------------------------------------------------------------------
# defense cost / Pareto frontier (theory side)
# ---------------------------------------------------------------------------
def defense_cost(pA: float, pH: float, kappa_A: float, kappa_H: float) -> float:
    """Per-interaction defense cost C = kappa_A p_A + kappa_H p_H."""
    return kappa_A * pA + kappa_H * pH


def pareto_front(costs, harms):
    """Indices of non-dominated (cost, harm) points (minimize both)."""
    costs = np.asarray(costs, float)
    harms = np.asarray(harms, float)
    keep = []
    for i in range(len(costs)):
        dominated = False
        for j in range(len(costs)):
            if j == i:
                continue
            if costs[j] <= costs[i] + 1e-12 and harms[j] <= harms[i] + 1e-12 and (
                    costs[j] < costs[i] - 1e-12 or harms[j] < harms[i] - 1e-12):
                dominated = True
                break
        if not dominated:
            keep.append(i)
    return sorted(keep, key=lambda i: costs[i])


def theory_frontier(p: Params, pA_grid, pH_grid, kappa_A: float, kappa_H: float) -> Dict:
    """Exact (cost, harm) grid and its non-dominated frontier from equilibrium()."""
    pts = []
    for pA in pA_grid:
        for pH in pH_grid:
            pp = Params(**{**p.as_dict(), "p_A": float(pA), "p_H": float(pH)})
            eq = equilibrium(pp)
            pts.append({"p_A": float(pA), "p_H": float(pH),
                        "cost": defense_cost(pA, pH, kappa_A, kappa_H),
                        "harm": eq["harm"], "regime": eq["regime"],
                        "principal": eq["principal"]})
    idx = pareto_front([q["cost"] for q in pts], [q["harm"] for q in pts])
    return {"points": pts, "frontier_idx": idx}


def min_cost_zero_harm(p: Params, kappa_A: float, kappa_H: float) -> Dict[str, float]:
    """Cheapest defense point (continuous p_A, p_H in [0,1]) with zero harm.

    Closed form over the three zero-harm routes:
      (i)  deterrence: p_A >= p_A^det = g/F  (m = 0), any p_H;
      (ii) separating by eval: p_H >= p_H^* at p_A = 0;
      (iii) both combined along the curve c_s = a (w + g - p_A F).
    """
    det = {"route": "deterrence", "p_A": p_A_deter(p), "p_H": 0.0,
           "cost": kappa_A * p_A_deter(p)}
    pH_eval = p_H_threshold(Params(**{**p.as_dict(), "p_A": 0.0}))
    ev = {"route": "eval_only", "p_A": 0.0, "p_H": pH_eval,
          "cost": kappa_H * pH_eval}
    # mixed route: sweep p_A in [0, p_A^det], solve p_H^*(p_A) from c_s = a(w+m)
    best = det if det["cost"] <= ev["cost"] else ev
    for pA in np.linspace(0.0, p_A_deter(p), 2001):
        pp = Params(**{**p.as_dict(), "p_A": float(pA)})
        pH = p_H_threshold(pp)
        if pH > 1.0:
            continue
        c = kappa_A * pA + kappa_H * pH
        if c < best["cost"] - 1e-12:
            best = {"route": "mixed", "p_A": float(pA), "p_H": float(pH), "cost": float(c)}
    best["deterrence_cost"] = det["cost"]
    best["eval_only_cost"] = ev["cost"]
    best["eval_only_pH"] = pH_eval
    return best


if __name__ == "__main__":
    base = Params()
    eq = equilibrium(base)
    for k, v in eq.items():
        print(f"{k:18s} {v}")
