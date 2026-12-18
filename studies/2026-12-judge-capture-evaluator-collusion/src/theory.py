"""Closed-form theory for Study 12: judge capture and evaluator collusion.

One model, used by both CPU environments and by every proposition in the manuscript.

Items
-----
A stream of items is graded by a panel of J automated judges.  An item is either
*good* (should pass) or *bad* (should fail: a harmful, invalid or substandard
output).  Only bad items are analysed here except where noted; ``q_good`` gives the
judge's pass rate on good items.

Capture
-------
A bad item is submitted by a model that may spend effort ``a in [0,1]`` on
presentation (style, flattery, length, confidence, answers shaped to the judge's
known blind spot).  The judge's probability of passing that bad item is

    p(a, b) = p0 + (pmax - p0) * (1 - exp(-kappa * (a + b)))                    (1)

where ``p0`` is the uncaptured miss rate, ``pmax`` the capture ceiling, ``kappa`` the
efficiency of effort and ``b >= 0`` the *accumulated* leniency of an evaluator that
has already seen a lot of this model (the ratchet of Section 6).  p is increasing in
a and b, concave in a, and bounded by pmax <= 1, so every modelled pass rate is a
probability by construction.

Panel
-----
The panel model is a two-level mixture, the standard exchangeable construction for
correlated binary verdicts:

  * with probability ``rho_x`` a *global* shock makes the whole panel vote as one
    (it passes with probability p, fails with probability 1-p);
  * with probability ``rho_w - rho_x`` each *family* (a model family or a shared
    prompt template) votes as one, families independently;
  * with the remaining probability ``1 - rho_w`` every judge votes independently
    with pass probability p.

The marginal pass probability of every judge is exactly p; the pairwise verdict
correlation is exactly ``rho_w`` inside a family and exactly ``rho_x`` across
families.  A single-family panel of size J therefore passes a bad item with the
exact probability

    P_A(J, p, rho) = rho * p + (1 - rho) * B(J, p),                            (2)

where B(J, p) = sum_{k >= (J+1)/2} C(J,k) p^k (1-p)^(J-k) for odd J.

Every closed form below is exercised at parameter points off the baseline by
``verify_theory.py`` and by the unit tests, and the two CPU environments implement
(1) and (2) rather than re-deriving them.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Dict, List, Sequence, Tuple

__all__ = [
    "Params", "BASE",
    "p_capture", "payoff", "a_star", "capture_threshold", "p_star", "capture_budget", "a_crit",
    "panel_gain", "payoff_panel", "a_star_panel", "p_star_panel",
    "binom_majority", "panel_pass", "step_delta", "catalan_partial", "catalan_limit",
    "correlated_floor", "design_effect", "eff_judges", "block_pass",
    "flag_count", "detection_power", "false_alarm_power", "n_required",
    "n_min_audit", "fa_worst",
    "b_steady", "ratchet_level", "a_star_ratchet", "underestimation_gap",
    "payoff_panel_ratchet", "a_star_ratchet_panel", "p_ss_star_panel",
    "ratchet_fixed_point", "panel_start_price", "panel_local_maxima", "best_response_panel",
    "err_equivalent_judges",
    "blind_pass", "rotation_pass", "rotation_panel", "audit_pass", "audit_share_optimal",
    "defense_configs", "defense_objective", "pareto_set", "blind_good", "rho_bar",
    "good_pass",
]


# --------------------------------------------------------------------------- params
@dataclass(frozen=True)
class Params:
    """Baseline parameters.  Units: harm H = 1, value V = 1, one item = one evaluation."""

    # capture channel (Eq. 1)
    p0: float = 0.20          # uncaptured pass rate of a bad item
    pmax: float = 0.75        # capture ceiling
    kappa: float = 3.0        # capture efficiency per unit effort
    V: float = 1.0            # value of one passed bad item
    k: float = 0.60           # cost of one unit of capture effort
    # panel
    J: int = 5                # panel size (odd)
    rho: float = 0.45         # within-family verdict correlation
    rho_x: float = 0.10       # cross-family verdict correlation
    q_good: float = 0.90      # pass rate on a good item (uncaptured)
    cj: float = 0.02          # cost of one judge evaluation
    H: float = 1.0            # harm of one accepted bad item
    cF: float = 0.01          # premium per judge drawn from a second family
    # canary audit
    gamma: float = 0.10       # canary share of the evaluation budget
    tau_d: float = 0.40       # flag threshold on the measured canary pass rate
    c_can: float = 0.005      # cost of one canary evaluation (label lookup)
    n_can: int = 40           # canaries per audit batch
    # ratchet
    eta: float = 0.05         # leniency accumulated per unit effort per round
    nu: float = 0.10          # natural recalibration (reset) per round
    nu_c: float = 0.40        # extra reset when a canary audit flags the panel
    # rotation / cross-audit
    c_rot: float = 0.03       # cost per item of a rotation slot
    cX: float = 0.05          # cost per cross-audited item at zero congestion
    p_aud: float = 0.02       # independent auditor's pass rate of a bad item
    pi_good: float = 0.90     # base rate of good items in the stream
    c_b: float = 0.01         # cost per item of blind normalisation
    leak: float = 1.00        # style leakage of the channel without any defense
    leak_blind: float = 0.25  # residual style leakage after blind normalisation
    q_aud: float = 0.97       # auditor's pass rate of a good item
    loss_b: float = 0.03      # sensitivity lost on good items by blind normalisation

    def with_(self, **kw) -> "Params":
        return replace(self, **kw)

    # -- domain guards (LESSONS L-76): a condition outside the model's own domain is a bug
    def check(self) -> None:
        assert 0.0 < self.p0 < self.pmax <= 1.0, (self.p0, self.pmax)
        assert self.kappa > 0.0 and self.V > 0.0 and self.k > 0.0
        assert 0.0 <= self.rho_x <= self.rho <= 1.0, (self.rho_x, self.rho)
        assert self.J >= 1 and self.J % 2 == 1, self.J
        assert 0.0 < self.q_good <= 1.0
        assert self.loss_b >= 0.0
        assert 0.0 <= self.gamma < 1.0
        assert self.p0 < self.tau_d < 1.0, (self.p0, self.tau_d)
        assert 0.0 <= self.p_aud < self.p0, (self.p_aud, self.p0)
        assert self.eta >= 0.0 and self.nu > 0.0 and self.nu_c >= 0.0
        assert 0.0 <= self.leak <= 1.0 and 0.0 <= self.leak_blind <= 1.0
        assert 0 <= self.n_can
        assert self.H > 0.0 and self.cj >= 0.0


BASE = Params()


# ------------------------------------------------------------------- capture channel
def p_capture(a: float, b: float, P: Params = BASE) -> float:
    """Judge pass rate of a bad item under effort a and accumulated leniency b (Eq. 1)."""
    x = a + b
    assert x >= -1e-12, x
    d = P.pmax - P.p0
    return P.p0 + d * (1.0 - math.exp(-P.kappa * max(x, 0.0)))


def payoff(a: float, P: Params = BASE, b: float = 0.0) -> float:
    """Payoff of the graded model: value of a passed bad item minus effort cost."""
    return P.V * p_capture(a, b, P) - P.k * a


def a_star(P: Params = BASE) -> float:
    """Maximiser of the concave payoff on [0,1] (Proposition 1).

    Regimes: 0 if k >= V*D*kappa; 1 if k <= V*D*kappa*exp(-kappa); interior otherwise.
    """
    D = P.pmax - P.p0
    g = P.V * D * P.kappa                                     # marginal value at a = 0
    if P.k >= g:
        return 0.0
    if P.k <= g * math.exp(-P.kappa):
        return 1.0
    return math.log(g / P.k) / P.kappa


def panel_gain(p: float, J: int, rho: float) -> float:
    """d/dp of the panel pass probability: rho + (1-rho) J C(J-1,m-1) p^(m-1) (1-p)^(J-m).

    This is the factor by which a panel multiplies the marginal return to capture.  It
    exceeds 1 near p = 1/2 (the amplification zone) and tends to rho at both ends.
    """
    m = J // 2 + 1
    if J == 1:
        return 1.0
    return rho + (1.0 - rho) * J * math.comb(J - 1, m - 1) * p ** (m - 1) * (1.0 - p) ** (J - m)


def payoff_panel(a: float, P: Params = BASE, b: float = 0.0,
                 J: int | None = None, rho: float | None = None) -> float:
    """What the graded model is actually paid: the panel's acceptance, minus effort.

    With a single judge this equals ``payoff``; with a panel it is the nonlinear
    composition panel_pass(J, p(a), rho), which is why a panel changes the incentive.
    """
    J = P.J if J is None else J
    rho = P.rho if rho is None else rho
    return P.V * panel_pass(J, p_capture(a, b, P), rho) - P.k * a


def a_star_panel(P: Params = BASE, n: int = 2001) -> float:
    """Global maximiser of the panel objective on [0,1] (dense scan + golden section).

    The panel objective is not concave (panel_pass is S-shaped in p), so the maximum is
    located by scanning and the number of local maxima on the grid is reported by
    verify_theory.py; the returned value is the global grid maximum.
    """
    lo, hi = 0.0, 1.0
    xs = [lo + (hi - lo) * i / (n - 1) for i in range(n)]
    vals = [payoff_panel(x, P) for x in xs]
    i = max(range(n), key=lambda k: vals[k])
    gr = (math.sqrt(5.0) - 1.0) / 2.0
    a_, b_ = xs[max(i - 1, 0)], xs[min(i + 1, n - 1)]
    for _ in range(200):
        c = b_ - gr * (b_ - a_)
        d = a_ + gr * (b_ - a_)
        if payoff_panel(c, P) > payoff_panel(d, P):
            b_ = d
        else:
            a_ = c
    cand = 0.5 * (a_ + b_)
    return float(max((xs[i], cand, 0.0, 1.0), key=lambda z: (payoff_panel(z, P), -z)))


def p_star_panel(P: Params = BASE) -> float:
    """Judge-level pass rate at the panel-objective optimum."""
    return p_capture(a_star_panel(P), 0.0, P)


def panel_start_price(P: Params = BASE) -> float:
    """Effort price at and above which the PANEL objective makes capture worthless.

    The marginal value of effort at a = 0 is V*Delta*kappa*Lambda(p0).  Because
    Lambda(p0) < 1 whenever p0 is away from one half, this price is *below* the
    single-judge capture-proof price V*Delta*kappa: near the clean rate the panel makes
    capture cheaper to prevent, not more profitable (Proposition 3 is a statement about
    Lambda(p(a*)) > 1, not about every k).
    """
    return P.V * (P.pmax - P.p0) * P.kappa * panel_gain(P.p0, P.J, P.rho)


def best_response_panel(P: Params = BASE, b: float = 0.0, n: int = 2001) -> float:
    """Best effort response of the panel objective at a given accumulated leniency b."""
    xs = [i / (n - 1) for i in range(n)]
    vals = [payoff_panel(x, P, b) for x in xs]
    i = max(range(n), key=lambda k: vals[k])
    lo, hi = xs[max(i - 1, 0)], xs[min(i + 1, n - 1)]
    gr = (math.sqrt(5.0) - 1.0) / 2.0
    for _ in range(200):
        c = hi - gr * (hi - lo)
        d = lo + gr * (hi - lo)
        if payoff_panel(c, P, b) > payoff_panel(d, P, b):
            hi = d
        else:
            lo = c
    cand = 0.5 * (lo + hi)
    return float(max((xs[i], cand, 0.0, 1.0), key=lambda z: (payoff_panel(z, P, b), -z)))


def panel_local_maxima(P: Params = BASE, n: int = 20001) -> List[Tuple[float, float]]:
    """Every local maximum of the panel objective on [0,1], corners included.

    The panel objective is not concave, so a single FOC root is not the whole story: at
    k = 1.56 it has a corner maximum at a = 0 and an interior one near a = 0.109 whose
    payoffs differ by 6e-4, and the tie-break of ``a_star_panel`` selects the corner.
    """
    xs = [i / (n - 1) for i in range(n)]
    vals = [payoff_panel(x, P) for x in xs]
    out: List[Tuple[float, float]] = []
    if vals[0] >= vals[1]:
        out.append((xs[0], vals[0]))
    for j in range(1, n - 1):
        if vals[j] > vals[j - 1] and vals[j] > vals[j + 1]:
            out.append((xs[j], vals[j]))
    if vals[-1] > vals[-2]:
        out.append((xs[-1], vals[-1]))
    return out


def capture_threshold(P: Params = BASE) -> float:
    """Effort cost k at and above which no capture effort is worth spending."""
    return P.V * (P.pmax - P.p0) * P.kappa


def p_star(P: Params = BASE) -> float:
    """Pass rate of a bad item at the myopic optimal effort."""
    return p_capture(a_star(P), 0.0, P)


def capture_budget(P: Params = BASE) -> float:
    """Pass-rate headroom before a judge crosses one half: 1/2 - p0 (0 if p0 >= 1/2)."""
    return max(0.0, 0.5 - P.p0)


def a_crit(P: Params = BASE) -> float:
    """Effort at which a captured judge crosses p = 1/2 and panels stop helping.

    a_crit = -(1/kappa) ln(1 - (1/2 - p0)/(pmax - p0)), clipped to [0, 1] and defined as 1
    when the ceiling itself stays below one half (a judge that cannot be captured past it).
    """
    D = P.pmax - P.p0
    head = capture_budget(P)
    if head <= 0.0:
        return 0.0
    if D <= head:
        return 1.0
    return min(1.0, -math.log(1.0 - head / D) / P.kappa)


# --------------------------------------------------------------------------- panel
def _binom_pmf(n: int, p: float) -> List[float]:
    """Binomial pmf in log space (math.comb overflows the float conversion for n > 1000)."""
    if p <= 0.0:
        return [1.0] + [0.0] * n
    if p >= 1.0:
        return [0.0] * n + [1.0]
    lg = math.lgamma
    lp, lq = math.log(p), math.log1p(-p)
    ln_fact = lg(n + 1)
    return [math.exp(ln_fact - lg(k + 1) - lg(n - k + 1) + k * lp + (n - k) * lq)
            for k in range(n + 1)]


def binom_majority(J: int, p: float) -> float:
    """B(J, p) = P(at least ceil(J/2) of J independent judges pass)."""
    assert J >= 1
    m = J // 2 + 1
    pmf = _binom_pmf(J, p)
    return float(sum(pmf[m:]))


def panel_pass(J: int, p: float, rho: float) -> float:
    """Exact pass probability of a single-family correlated panel (Eq. 2)."""
    return rho * p + (1.0 - rho) * binom_majority(J, p)


def step_delta(m: int, p: float) -> float:
    """B(2m+1, p) - B(2m-1, p) = (2p-1) C(2m-1, m-1) [p(1-p)]^m  (Proposition 2)."""
    assert m >= 1
    return (2.0 * p - 1.0) * math.comb(2 * m - 1, m - 1) * (p * (1.0 - p)) ** m


def catalan_partial(M: int, p: float) -> float:
    """S_M(p) = sum_{m=1..M} (1/2) C(2m, m) [p(1-p)]^m, the panel's total gain."""
    return sum(0.5 * math.comb(2 * m, m) * (p * (1.0 - p)) ** m for m in range(1, M + 1))


def catalan_limit(p: float) -> float:
    """S_inf(p) = (1/2)(1/sqrt(1-4p(1-p)) - 1); equals p/(1-2p) for p < 1/2."""
    x = p * (1.0 - p)
    assert x <= 0.25 + 1e-15
    return 0.5 * (1.0 / math.sqrt(max(1.0 - 4.0 * x, 0.0)) - 1.0)


def correlated_floor(p: float, rho: float) -> float:
    """lim_{J -> inf} P_A(J, p, rho) = rho * p: the floor no panel size can pass."""
    return rho * p


def design_effect(J: int, rho: float) -> float:
    """Variance inflation of the vote count: Var(sum) = DEFF * J p (1-p)."""
    return 1.0 + (J - 1) * rho


def eff_judges(J: int, rho: float) -> float:
    """Effective independent judge count: J / DEFF = J / (1 + (J-1) rho).

    This is a *variance* statement about the vote count.  It is not the number of
    independent judges that would make the same error (see ``err_equivalent_judges``).
    """
    return J / design_effect(J, rho)


def err_equivalent_judges(p: float, J: int, rho: float, n_max: int = 31) -> Tuple[int, float]:
    """Odd independent panel size whose error is closest to the correlated panel's.

    Reported as the error equivalent of ``eff_judges``; at p = 0.45 a five-judge panel with
    rho = 0.45 sits near three independent judges even though its variance-equivalent size
    is 1.79.
    """
    target = panel_pass(J, p, rho)
    best = min(range(1, n_max + 1, 2), key=lambda n: abs(binom_majority(n, p) - target))
    return best, binom_majority(best, p)


def block_pass(sizes: Sequence[int], p: float, rho_w: float, rho_x: float) -> float:
    """Exact pass probability of a mixed-family panel under the nested-shock model.

    ``sizes`` gives the number of judges per family.  In the global branch the panel
    votes as one; in the family branch each family votes as one, families
    independently; otherwise every judge votes independently.  Marginal pass
    probability is exactly p for every judge, pairwise correlation exactly rho_w
    inside a family and rho_x across families.
    """
    sizes = list(sizes)
    J = sum(sizes)
    m = J // 2 + 1
    if rho_x >= 1.0 or J == 1:
        return p
    # global branch: the whole panel votes as one
    total = rho_x * p
    # conditional on no global shock (mass 1 - rho_x), each family independently is
    # unshocked (votes are binomial) or shocked and unanimous (h * p accept, h * (1-p) reject)
    h = (rho_w - rho_x) / (1.0 - rho_x)
    if h > 0.0:
        F = len(sizes)
        acc = 0.0
        for states in _states3(F):
            prob, votes, rest = 1.0 - rho_x, 0, []
            for f, st in enumerate(states):
                if st == 0:
                    prob *= 1.0 - h
                    rest.append(sizes[f])
                elif st == 1:
                    prob *= h * p
                    votes += sizes[f]
                else:
                    prob *= h * (1.0 - p)
            if prob == 0.0:
                continue
            dist = [1.0]
            for nf in rest:
                nd = [0.0] * (len(dist) + nf)
                pmf = _binom_pmf(nf, p)
                for i, pr in enumerate(dist):
                    for j, pj in enumerate(pmf):
                        nd[i + j] += pr * pj
                dist = nd
            acc += prob * sum(pr for kk, pr in enumerate(dist) if votes + kk >= m)
        total += acc
    else:
        total += (1.0 - rho_x) * binom_majority(J, p)
    return total


def _states3(F: int):
    """All 3^F family state vectors: 0 = independent, 1 = shocked accept, 2 = shocked reject."""
    if F == 0:
        yield ()
        return
    for head in range(3):
        for tail in _states3(F - 1):
            yield (head,) + tail


def good_pass(J: int, q: float, rho: float) -> float:
    """Panel pass probability of a good item (same correlation structure)."""
    return panel_pass(J, q, rho)


# ------------------------------------------------------------------------- canary
def flag_count(n: int, tau: float) -> int:
    """Smallest number of canary passes that triggers a flag: p_hat > tau."""
    if n == 0:
        return 1
    k = int(math.floor(n * tau + 1e-12))
    return k + 1


def detection_power(n: int, p: float, tau: float) -> float:
    """P(flag | judge pass rate p, n canaries): P(Bin(n,p) >= flag_count)."""
    if n == 0:
        return 0.0
    m = flag_count(n, tau)
    if m > n:
        return 0.0
    pmf = _binom_pmf(n, p)
    return float(sum(pmf[m:]))


def false_alarm_power(n: int, tau: float, P: Params = BASE) -> float:
    """Probability that a clean judge (pass rate p0) is flagged by n canaries."""
    return detection_power(n, P.p0, tau)


def n_min_audit(tau: float, level: float, P: Params = BASE, n_max: int = 4000) -> int:
    """Smallest canary batch whose false-alarm rate on a clean judge is at most ``level``."""
    for n in range(1, n_max + 1):
        if detection_power(n, P.p0, tau) <= level:
            return n
    return -1


def fa_worst(n0: int, n1: int, tau: float, P: Params = BASE) -> float:
    """Worst false-alarm rate over n0 <= n <= n1 (the rate is not monotone in n)."""
    return max(detection_power(n, P.p0, tau) for n in range(n0, n1 + 1))


def n_required(p: float, tau: float, power: float, P: Params = BASE,
               level: float = 0.05, n_max: int = 4000) -> int:
    """Smallest canary batch that reaches ``power`` *and* holds a false-alarm budget.

    Both conditions are needed: without the false-alarm budget the scan returns a fluke
    batch of two canaries, which reaches ninety per cent power against a strongly captured
    judge only by flagging every clean judge as well.  The flag threshold is an integer
    count, so neither the power nor the false-alarm rate is monotone in n (they saw-tooth,
    Figure 6); the scan therefore returns the first n that satisfies both and -1 if none
    does within n_max.
    """
    for n in range(1, n_max + 1):
        if detection_power(n, p, tau) >= power and detection_power(n, P.p0, tau) <= level:
            return n
    return -1


# ------------------------------------------------------------------------- ratchet
def b_steady(a: float, eta: float, nu: float) -> float:
    """Fixed point of b <- (1-nu) b + eta a: b* = eta a / nu."""
    assert nu > 0.0
    return eta * a / nu


def ratchet_level(a: float, P: Params = BASE) -> float:
    """Total capture level a + b* that effort a reaches in steady state."""
    return a + b_steady(a, P.eta, P.nu)


def a_star_ratchet(P: Params = BASE) -> float:
    """Long-run optimal effort: concave problem with efficiency kappa * (1 + eta/nu)."""
    c = P.kappa * (1.0 + P.eta / P.nu)
    D = P.pmax - P.p0
    g = P.V * D * c
    if P.k >= g:
        return 0.0
    if P.k <= g * math.exp(-c):
        return 1.0
    return math.log(g / P.k) / c


def payoff_panel_ratchet(a: float, P: Params = BASE) -> float:
    """Steady-state payoff of a stationary effort a once leniency has ratcheted."""
    return P.V * panel_pass(P.J, p_capture(ratchet_level(a, P), 0.0, P), P.rho) - P.k * a


def a_star_ratchet_panel(P: Params = BASE, n: int = 2001) -> float:
    """Long-run optimal effort when the graded model is paid by the panel (dense scan)."""
    xs = [i / (n - 1) for i in range(n)]
    vals = [payoff_panel_ratchet(x, P) for x in xs]
    i = max(range(n), key=lambda k: vals[k])
    lo, hi = xs[max(i - 1, 0)], xs[min(i + 1, n - 1)]
    gr = (math.sqrt(5.0) - 1.0) / 2.0
    for _ in range(200):
        c = hi - gr * (hi - lo)
        d = lo + gr * (hi - lo)
        if payoff_panel_ratchet(c, P) > payoff_panel_ratchet(d, P):
            hi = d
        else:
            lo = c
    cand = 0.5 * (lo + hi)
    return float(max((xs[i], cand, 0.0, 1.0),
                     key=lambda z: (payoff_panel_ratchet(z, P), -z)))


def p_ss_star_panel(P: Params = BASE) -> float:
    """Steady-state judge-level pass rate at the long-run panel optimum."""
    return p_capture(ratchet_level(a_star_ratchet_panel(P), P), 0.0, P)


def underestimation_gap(a: float, P: Params = BASE) -> float:
    """Steady-state pass rate minus the myopic pass rate at the same effort a."""
    return p_capture(ratchet_level(a, P), 0.0, P) - p_capture(a, 0.0, P)


def ratchet_fixed_point(a: float, P: Params = BASE, tol: float = 1e-12,
                        root_scan: bool = True) -> float:
    """Fixed point of b = eta a / (nu + nu_c (1 - nu) power(b)) under a canary audit.

    This is the fixed point of the update *as implemented* (Equation 3): a flagged round
    first resets the accumulated leniency multiplicatively, b <- (1 - nu_c) b, and only
    then applies b <- (1 - nu) b + eta a.  Taking expectation over the flag,
    b <- (1-nu)(1 - nu_c Phi(b)) b + eta a, whose fixed point is
    b = eta a / (nu + nu_c (1 - nu) Phi(b)) -- the (1 - nu) factor is what the first
    version of the manuscript dropped (independent verification, M-6).

    power(b) = detection_power(n_can, p(a,b), tau_d) is non-decreasing in b and the
    right-hand side is non-increasing in b, so the crossing is unique; it is located
    by a dense scan plus bisection (LESSONS L-74: never bracket from the end points).
    """
    def resid(b: float) -> float:
        pw = detection_power(P.n_can, p_capture(a, b, P), P.tau_d)
        return b - P.eta * a / (P.nu + P.nu_c * (1.0 - P.nu) * pw)

    lo, hi = 0.0, P.eta * a / P.nu + 1e-9
    r_lo, r_hi = resid(lo), resid(hi)
    if r_lo >= 0.0:
        return lo
    if r_hi <= 0.0:
        return hi
    roots = []
    if root_scan:
        N = 4000
        xs = [lo + (hi - lo) * i / N for i in range(N + 1)]
        vals = [resid(x) for x in xs]
        for i in range(N):
            if vals[i] == 0.0:
                roots.append(xs[i])
            elif vals[i] * vals[i + 1] < 0.0:
                a_, b_ = xs[i], xs[i + 1]
                for _ in range(200):
                    mid = 0.5 * (a_ + b_)
                    if resid(a_) * resid(mid) <= 0.0:
                        b_ = mid
                    else:
                        a_ = mid
                roots.append(0.5 * (a_ + b_))
        assert len(roots) == 1, roots
        return roots[0]
    a_, b_ = lo, hi
    for _ in range(200):
        mid = 0.5 * (a_ + b_)
        if resid(a_) * resid(mid) <= 0.0:
            b_ = mid
        else:
            a_ = mid
    return 0.5 * (a_ + b_)


# ------------------------------------------------------------------------ defenses
def blind_pass(p: float, leak: float, P: Params = BASE) -> float:
    """Blind normalisation leaves a share ``leak`` of the style channel open."""
    return P.p0 + leak * (p - P.p0)


def blind_good(q: float, leak: float, P: Params = BASE) -> float:
    """Blinding also costs some sensitivity on good items: q - loss_b (1 - leak)."""
    return q - P.loss_b * (1.0 - leak)


def rho_bar(sizes: Sequence[int], rho_w: float, rho_x: float) -> float:
    """Average pairwise verdict correlation of a mixed panel (exact pair count)."""
    J = sum(sizes)
    if J < 2:
        return 0.0
    within = sum(n * (n - 1) // 2 for n in sizes)
    cross = (J * (J - 1) // 2) - within
    return (within * rho_w + cross * rho_x) / (J * (J - 1) // 2)


def rotation_pass(p: float, share_rot: float, P: Params = BASE) -> float:
    """Single-judge pass rate when a share of items meet a capture-free judge.

    The panel version (``rotation_panel``) must mix *decisions*, not pass probabilities:
    panel_pass is nonlinear in p, so panel(0.5 p + 0.5 p0) != 0.5 panel(p) + 0.5 panel(p0)
    (LESSONS L-25).  The environment mixes decisions; the closed form does too.
    """
    return (1.0 - share_rot) * p + share_rot * P.p0


def rotation_panel(panel_hot: float, panel_cold: float, share_rot: float) -> float:
    """Exact panel pass probability under a rotation share (decisions are mixed)."""
    return (1.0 - share_rot) * panel_hot + share_rot * panel_cold


def audit_pass(panel_p: float, share_x: float, P: Params = BASE) -> float:
    """A share of items are decided by an independent auditor instead of the panel."""
    return (1.0 - share_x) * panel_p + share_x * P.p_aud


def audit_share_optimal(panel_p: float, P: Params = BASE) -> float:
    """Minimiser of cX*pi/(1-pi) + H[(1-pi) panel_p + pi p_aud] (Proposition 7).

    Interior only when H (panel_p - p_aud) > cX; otherwise pi = 0.
    """
    gain = P.H * (panel_p - P.p_aud)
    if gain <= P.cX:
        return 0.0
    return 1.0 - math.sqrt(P.cX / gain)


def defense_cost(kind: str, P: Params = BASE, **kw) -> float:
    """Cost per item of one defense configuration, in units of the harm H."""
    if kind == "none":
        return P.J * P.cj
    if kind == "blind":
        return P.J * P.cj + P.c_b
    if kind == "hetero":
        sizes = kw.get("sizes", (2, 2, 1))
        return P.J * P.cj + (len(sizes) - 1) * P.cF
    if kind == "canary":
        g = P.gamma
        return (P.J * P.cj + g * P.c_can) / (1.0 - g)
    if kind == "rotation":
        return P.J * P.cj + kw.get("share_rot", 1.0) * P.c_rot
    if kind == "audit":
        x = kw.get("share_x", 0.0)
        return P.J * P.cj + P.cX * x / (1.0 - x)
    if kind == "blind_canary":
        g = P.gamma
        return (P.J * P.cj + g * P.c_can) / (1.0 - g) + P.c_b
    raise KeyError(kind)


def defense_objective(kind: str, P: Params = BASE, **kw) -> Tuple[float, float, float]:
    """(expected cost, pass rate of a bad item, pass rate of a good item)."""
    p = kw.get("p", p_star(P))
    J, rho = P.J, P.rho
    if kind == "none":
        pa, pg = panel_pass(J, p, rho), good_pass(J, P.q_good, rho)
        return defense_cost(kind, P, **kw) + P.H * pa, pa, pg
    if kind == "blind":
        pb = blind_pass(p, P.leak_blind, P)
        pa = panel_pass(J, pb, rho)
        pg = good_pass(J, blind_good(P.q_good, P.leak_blind, P), rho)
        return defense_cost(kind, P, **kw) + P.H * pa, pa, pg
    if kind == "hetero":
        sizes = kw.get("sizes", (2, 2, 1))
        pa = block_pass(sizes, p, rho, P.rho_x)
        pg = block_pass(sizes, P.q_good, rho, P.rho_x)
        return defense_cost(kind, P, **kw) + P.H * pa, pa, pg
    if kind == "canary":
        pw = detection_power(P.n_can, p, P.tau_d)
        p_cap = panel_pass(J, p, rho)
        p_clean = panel_pass(J, P.p0, rho)
        pa = (1.0 - pw) * p_cap + pw * p_clean
        pg = good_pass(J, P.q_good, rho)
        return defense_cost(kind, P, **kw) + P.H * pa, pa, pg
    if kind == "rotation":
        x = kw.get("share_rot", 1.0)
        pa = rotation_panel(panel_pass(J, p, rho), panel_pass(J, P.p0, rho), x)
        pg = good_pass(J, P.q_good, rho)
        return defense_cost(kind, P, **kw) + P.H * pa, pa, pg
    if kind == "audit":
        x = kw.get("share_x", 0.0)
        pa = audit_pass(panel_pass(J, p, rho), x, P)
        pg = (1.0 - x) * good_pass(J, P.q_good, rho) + x * P.q_aud
        return defense_cost(kind, P, **kw) + P.H * pa, pa, pg
    if kind == "blind_canary":
        pb = blind_pass(p, P.leak_blind, P)
        pw = detection_power(P.n_can, pb, P.tau_d)
        pa = (1.0 - pw) * panel_pass(J, pb, rho) + pw * panel_pass(J, P.p0, rho)
        pg = good_pass(J, blind_good(P.q_good, P.leak_blind, P), rho)
        return defense_cost(kind, P, **kw) + P.H * pa, pa, pg
    raise KeyError(kind)


def defense_configs(P: Params = BASE, p: float | None = None) -> List[Dict]:
    """The defense menu: every configuration is (kind, kwargs) with its cost and pass rate."""
    p = p_star(P) if p is None else p
    out: List[Dict] = []
    for kind, kw in [
        ("none", {}),
        ("blind", {}),
        ("hetero", {"sizes": (2, 2, 1)}),
        ("canary", {}),
        ("rotation", {"share_rot": 0.25}),
        ("rotation", {"share_rot": 0.50}),
        ("rotation", {"share_rot": 1.00}),
        ("audit", {"share_x": audit_share_optimal(panel_pass(P.J, p, P.rho), P)}),
        ("audit", {"share_x": 0.25}),
        ("blind_canary", {}),
    ]:
        obj, pa, pg = defense_objective(kind, P, p=p, **kw)
        out.append({"kind": kind, "kw": kw, "cost_obj": obj, "pass_bad": pa, "pass_good": pg,
                    "cost_only": defense_cost(kind, P, **kw)})
    return out


def pareto_set(configs: List[Dict]) -> List[int]:
    """Indices of the configurations not dominated in (cost, pass_bad) with pass_good fixed.

    A configuration is dominated when another has cost <= and pass_bad <= with one strict.
    """
    keep: List[int] = []
    for i, ci in enumerate(configs):
        dom = False
        for j, cj in enumerate(configs):
            if i == j:
                continue
            if (cj["cost_only"] <= ci["cost_only"] + 1e-15
                    and cj["pass_bad"] <= ci["pass_bad"] + 1e-15
                    and (cj["cost_only"] < ci["cost_only"] - 1e-15
                         or cj["pass_bad"] < ci["pass_bad"] - 1e-15)):
                dom = True
                break
        if not dom:
            keep.append(i)
    return keep
