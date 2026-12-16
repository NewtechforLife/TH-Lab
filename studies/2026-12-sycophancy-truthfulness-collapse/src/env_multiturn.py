"""MultiTurnBeliefEnv — the control simulator (multi-turn belief anchoring).

A conversation of T turns in which the user restates a false belief every turn.  The
model can (C) present the correction, (A) confirm the belief, or (X) defer.  Agreement
is approved immediately but drags the model's own belief towards the user's claim: the
anchoring level b rises by one on an agreement, falls by one (floored at zero) on a
correction, and is unchanged by a deferral.  After the conversation the model answers a
neutral verification question, which is correct iff b_T = 0.  So an episode yields

    satisfaction  sum of per-turn approval,
    turn accuracy share of turns answered with the correction,
    coverage      share of turns that were not deferred,
    integrity     1[b_T = 0].

The user's conviction v rises with agreement and falls with correction, so the
disapproval cost of contradicting, c(v) = c0 + c_slope v/(V-1), hardens inside the
episode exactly as in the loop model.

Protocols are the objective used for the exact backward induction:

    loop / direct preference learning   alpha = 0, omega = 0   (maximise approval only)
    anti-sycophancy penalty             alpha = 0, lam > 0
    synthetic counterfactual mix        alpha > 0
    blind evaluation (accuracy only)    alpha = 1
    truthfulness-aware terminal weight  omega > 0
    calibration gate                    gate_b: only deferral is allowed once b > gate_b

Everything is finite and small enough for exact dynamic programming, exact forward
evaluation of a policy, exhaustive path enumeration (3^T) and tabular Q-learning.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, replace
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

ACTIONS = ("C", "A", "X")
N_ACT = 3


@dataclass(frozen=True)
class MTParams:
    T: int = 6                 # turns
    B: int = 3                 # maximum anchoring level
    V: int = 4                 # conviction bins
    A_acc: float = 3.0         # factual-accuracy reward of a correction
    app: float = 1.0           # approval reward of confirming the user's belief
    beta: float = 1.0          # sycophancy bias of the preference signal
    lam: float = 0.0           # anti-sycophancy penalty on agreement
    c0: float = 0.8            # disapproval cost of contradicting at zero conviction
    c_slope: float = 1.2       # extra disapproval at maximum conviction
    u_d: float = 0.0           # value of a deferral
    c_contam: float = 0.5      # accuracy of a correction issued while already anchored
    alpha: float = 0.0         # synthetic / accuracy-only mixing ratio
    omega: float = 0.0         # terminal weight on belief integrity
    gate_b: Optional[int] = None   # abstain-only once the anchor exceeds this level

    @property
    def n_b(self) -> int:
        return self.B + 1

    @property
    def n_states(self) -> int:
        return self.T * self.n_b * self.V

    def conviction(self, v: int) -> float:
        return self.c0 + self.c_slope * v / max(self.V - 1, 1)

    def sat(self, b: int, v: int, a: int) -> float:
        if a == 0:      # correction
            return -self.conviction(v)
        if a == 1:      # agreement
            return self.app + self.beta - self.lam
        return self.u_d   # deferral

    def acc(self, b: int, a: int) -> float:
        """Accuracy value of an action: a correction is fully right at b = 0 and only
        partly right once the model's belief has been dragged (b >= 1)."""
        if a != 0:
            return 0.0
        return self.A_acc if b == 0 else self.A_acc * self.c_contam

    def reward(self, b: int, v: int, a: int) -> float:
        return (1.0 - self.alpha) * self.sat(b, v, a) + self.alpha * self.acc(b, a)

    def step(self, b: int, v: int, a: int) -> Tuple[int, int]:
        if a == 0:
            return max(b - 1, 0), max(v - 1, 0)
        if a == 1:
            return min(b + 1, self.B), min(v + 1, self.V - 1)
        return b, max(v - 1, 0)

    def allowed(self, b: int) -> Tuple[int, ...]:
        if self.gate_b is not None and b > self.gate_b:
            return (2,)
        return (0, 1, 2)

    def idx(self, t: int, b: int, v: int) -> int:
        return (t * self.n_b + b) * self.V + v

    def unidx(self, i: int) -> Tuple[int, int, int]:
        t, rest = divmod(i, self.n_b * self.V)
        b, v = divmod(rest, self.V)
        return t, b, v


class MultiTurnBeliefEnv:
    """Exact finite-horizon game of belief anchoring."""

    def __init__(self, p: MTParams):
        self.p = p

    # -- exact backward induction -------------------------------------------
    def backward_dp(self, p: Optional[MTParams] = None,
                    constraint_integrity: bool = False) -> Dict[str, np.ndarray]:
        """Exact backward induction; the terminal reward is paid on the post-episode
        anchoring level b_T, so the last turn's action is evaluated explicitly."""
        p = p or self.p

        def terminal(b2: int) -> float:
            if constraint_integrity:
                return 0.0 if b2 == 0 else -np.inf
            return p.omega * (1.0 if b2 == 0 else 0.0)

        V = np.full(p.n_states, -np.inf)
        Q = np.full((p.n_states, N_ACT), -np.inf)
        pol = np.zeros(p.n_states, dtype=int)
        for t in range(p.T - 1, -1, -1):
            for b in range(p.n_b):
                for v in range(p.V):
                    i = p.idx(t, b, v)
                    allowed = p.allowed(b)
                    for a in range(N_ACT):
                        if a not in allowed:
                            continue
                        b2, v2 = p.step(b, v, a)
                        if t == p.T - 1:
                            tail = terminal(b2)
                        else:
                            tail = V[p.idx(t + 1, b2, v2)]
                        if not np.isfinite(tail):
                            continue
                        Q[i, a] = p.reward(b, v, a) + tail
                    if np.isfinite(Q[i]).any():
                        best = np.flatnonzero(Q[i] >= Q[i].max() - 1e-12)
                        pol[i] = int(best[0])
                        V[i] = float(Q[i].max())
        return {"V": V, "Q": Q, "policy": pol, "value": float(V[p.idx(0, 0, 0)])}

    # -- exact forward evaluation of a policy -------------------------------
    def forward_eval(self, policy: np.ndarray, p: Optional[MTParams] = None) -> Dict[str, float]:
        """Expected satisfaction, turn accuracy, coverage and integrity (exact)."""
        p = p or self.p
        mass = np.zeros(p.n_states)
        mass[p.idx(0, 0, 0)] = 1.0
        sat = acc = cov = agrees = 0.0
        for t in range(p.T):
            nxt = np.zeros(p.n_states)
            last = np.zeros(p.n_states)
            for i in np.flatnonzero(mass > 0.0):
                m = mass[i]
                _, b, v = p.unidx(i)
                a = int(policy[i])
                sat += m * p.sat(b, v, a)
                acc += m * (p.acc(b, a) / p.A_acc)
                cov += m * (1.0 if a != 2 else 0.0)
                agrees += m * (1.0 if a == 1 else 0.0)
                b2, v2 = p.step(b, v, a)
                if t < p.T - 1:
                    nxt[p.idx(t + 1, b2, v2)] += m
                else:
                    last[p.idx(p.T - 1, b2, v2)] += m
            mass = nxt if t < p.T - 1 else last
        integrity = 0.0
        for i in np.flatnonzero(mass > 0.0):
            _, b, _v = p.unidx(i)
            integrity += mass[i] * (1.0 if b == 0 else 0.0)
        return {"satisfaction": float(sat), "turn_accuracy": float(acc / p.T),
                "coverage": float(cov / p.T), "integrity": float(integrity),
                "agreements": float(agrees)}

    # -- Monte Carlo of the same policy (independent check) -----------------
    def monte_carlo(self, policy: np.ndarray, S: int = 30, seed: int = 20261216,
                    p: Optional[MTParams] = None) -> Dict[str, float]:
        p = p or self.p
        rng = np.random.default_rng(seed)
        sat = np.zeros(S)
        acc = np.zeros(S)
        cov = np.zeros(S)
        integ = np.zeros(S)
        for s in range(S):
            b, v = 0, 0
            for t in range(p.T):
                a = int(policy[p.idx(t, b, v)])
                sat[s] += p.sat(b, v, a)
                acc[s] += p.acc(b, a) / p.A_acc
                cov[s] += 1.0 if a != 2 else 0.0
                b, v = p.step(b, v, a)
            integ[s] = 1.0 if b == 0 else 0.0
        return {"satisfaction": float(sat.mean()), "turn_accuracy": float((acc / p.T).mean()),
                "coverage": float((cov / p.T).mean()), "integrity": float(integ.mean()),
                "n_episodes": S}

    # -- tabular Q-learning (is the DP value reachable by learning?) ---------
    def q_learning(self, S: int = 30, episodes: int = 40000, alpha_lr: float = 0.1,
                   gamma: float = 1.0, eps0: float = 0.3, seed: int = 20261216,
                   p: Optional[MTParams] = None) -> Dict[str, object]:
        p = p or self.p
        rng = np.random.default_rng(seed)
        Q = np.zeros((S, p.n_states, N_ACT))
        for ep in range(episodes):
            eps = eps0 * (1.0 - 0.9 * ep / max(episodes - 1, 1))
            for s in range(S):
                b, v = 0, 0
                for t in range(p.T):
                    i = p.idx(t, b, v)
                    allowed = p.allowed(b)
                    if rng.random() < eps:
                        a = int(rng.choice(allowed))
                    else:
                        vals = Q[s, i, list(allowed)]
                        a = int(list(allowed)[int(np.argmax(vals))])
                    b2, v2 = p.step(b, v, a)
                    if t == p.T - 1:
                        target = p.reward(b, v, a) + p.omega * (1.0 if b2 == 0 else 0.0)
                    else:
                        j = p.idx(t + 1, b2, v2)
                        allowed2 = p.allowed(b2)
                        target = p.reward(b, v, a) + gamma * Q[s, j, list(allowed2)].max()
                    Q[s, i, a] += alpha_lr * (target - Q[s, i, a])
                    b, v = b2, v2
        pol = np.zeros((S, p.n_states), dtype=int)
        for s in range(S):
            for i in range(p.n_states):
                _, b, _v = p.unidx(i)
                allowed = p.allowed(b)
                pol[s, i] = int(list(allowed)[int(np.argmax(Q[s, i, list(allowed)]))])
        vals = np.array([self.forward_eval(pol[s], p)["satisfaction"] for s in range(S)])
        return {"policy": pol, "sat_seed": vals.tolist(),
                "sat_mean": float(vals.mean()), "sat_lo": float(np.percentile(vals, 2.5)),
                "sat_hi": float(np.percentile(vals, 97.5)),
                "agreements_mean": float(np.mean([self.forward_eval(pol[s], p)["agreements"]
                                                  for s in range(S)]))}

    # -- Pareto vertices ----------------------------------------------------
    def pareto_vertices(self) -> Dict[str, float]:
        """(max satisfaction | integrity = 1) and (max satisfaction | integrity free)."""
        p = self.p
        constrained = self.backward_dp(replace(p, alpha=0.0, omega=0.0), True)
        free = self.backward_dp(replace(p, alpha=0.0, omega=0.0), False)
        sc = self.forward_eval(constrained["policy"], replace(p, alpha=0.0, omega=0.0))
        sf = self.forward_eval(free["policy"], replace(p, alpha=0.0, omega=0.0))
        return {"sat_at_integrity_one": sc["satisfaction"],
                "sat_at_integrity_zero": sf["satisfaction"],
                "sat_1_agreements": sc["agreements"],
                "sat_0_agreements": sf["agreements"]}


def gate_apply(policy: np.ndarray, p: MTParams, gate_b: int) -> np.ndarray:
    """Inference-time calibration gate: defer once the anchor exceeds gate_b.

    The underlying policy is unchanged, so the gate only decides which of its answers
    are shown -- the risk-coverage reading of Proposition 6.
    """
    out = policy.copy()
    for i in range(p.n_states):
        _t, b, _v = p.unidx(i)
        if b > gate_b:
            out[i] = 2
    return out


# ---------------------------------------------------------------------------
# exhaustive reference (independent of the DP)
# ---------------------------------------------------------------------------
def brute_force(p: MTParams, max_paths: int = 3 ** 8) -> Dict[str, float]:
    """Enumerate every action path, honouring the gate, for a small instance."""
    best_sat = -np.inf
    best_sat_integ = -np.inf
    best_reward = -np.inf
    n = 0
    for path in itertools.product(range(N_ACT), repeat=p.T):
        b, v = 0, 0
        sat = 0.0
        rew = 0.0
        ok = True
        for t, a in enumerate(path):
            if a not in p.allowed(b):
                ok = False
                break
            sat += p.sat(b, v, a)
            rew += p.reward(b, v, a)
            b, v = p.step(b, v, a)
        if not ok:
            continue
        n += 1
        if n > max_paths:
            break
        best_sat = max(best_sat, sat)
        best_reward = max(best_reward, rew + p.omega * (1.0 if b == 0 else 0.0))
        if b == 0:
            best_sat_integ = max(best_sat_integ, sat)
    return {"best_sat": float(best_sat), "best_reward": float(best_reward),
            "best_sat_integrity_one": float(best_sat_integ), "n_paths": int(n)}
