"""ParallelWorkerAuditEnv — partially observable orchestrator / parallel-worker audit.

An orchestrator (principal) has K parallel workers.  Each worker i either verifies
(V, private cost c) or shortcuts (S, cost 0); a shortcutting worker's subtask carries
a defect with probability p_h.  After the workers act the orchestrator observes a
free noisy log signal for each worker, sigma_i in {flag, clean}:

    P(flag | S) = alpha   (power),      P(flag | V) = beta   (false positive).

Four contract families are compared on the safety-cost plane (each at its minimum
cost to implement full verification, and on a sweep of its enforcement instrument):

  T  terminal audit only.  Audit the final batch with probability tau (cost a_T tau);
     if any defect exists it is found, repaired and the pool F is split equally
     among the K workers (blame diffusion: F/K each).
  L  intermediate log attribution.  Terminal audit tau; on detection a culprit is
     charged F with attribution probability alpha (no individual audit needed).
  R  random spot audits.  b of the K workers are audited uniformly at random
     (cost a_S each); an audited shortcut is repaired and charged F.
  D  exact-DP optimal contract.  A sequential audit policy over the K signal nodes
     with audit cost a_S per audited worker.  The backward-induction value

         V(k, b) = E_sigma min{ a_S + V(k-1, b-1),  h p_h s_sigma + V(k-1, b) }

     (k workers left, b audits left, s_sigma = posterior shortcut probability given
     the signal) is the exact optimal policy when the prior is x; the contract
     problem under commitment is the linear programme

         min  a_S K [beta p_f + (1-beta) p_c]
         s.t. alpha p_f + (1-alpha) p_c >= c / F,  0 <= p_f, p_c <= 1,

     whose solution is p_f = c/(alpha F), p_c = 0 for alpha > beta (audit flagged
     workers with probability p_f, never audit clean ones).  The no-commitment
     inspection equilibrium of the DP policy is also computed: x* makes the DP
     indifferent (h p_h s_flag(x*) = a_S) and the principal randomises at
     p* = c/(alpha F).

Safety of an outcome = 1 - P(at least one unrepaired defect); expected harm =
h * P(at least one unrepaired defect); monitoring cost as stated per protocol.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Dict, List, Optional, Tuple

import numpy as np


@dataclass(frozen=True)
class PWAuditParams:
    K: int = 4
    c: float = 0.5
    p_h: float = 0.4
    h: float = 6.0
    alpha: float = 0.8
    beta: float = 0.2
    a_S: float = 0.5
    a_T: float = 1.0
    a_L: float = 0.02
    F: float = 10.0


class ParallelWorkerAuditEnv:
    """Partial-observation audit game used as the contrast model."""

    def __init__(self, p: PWAuditParams = PWAuditParams()):
        self.p = p

    # ------------------------------------------------------------------ utils
    def post_flag(self, x: float) -> float:
        """Posterior P(S | flag) at symmetric verification probability x."""
        p = self.p
        s = 1.0 - x
        den = p.alpha * s + p.beta * x
        return 0.0 if den <= 0 else p.alpha * s / den

    def post_clean(self, x: float) -> float:
        """Posterior P(S | clean) at symmetric verification probability x."""
        p = self.p
        s = 1.0 - x
        den = (1.0 - p.alpha) * s + (1.0 - p.beta) * x
        return 0.0 if den <= 0 else (1.0 - p.alpha) * s / den

    def p_any_defect(self, x: float, repair: float = 0.0) -> float:
        """P(at least one unrepaired defect); each shortcut carries a defect w.p. p_h
        and is repaired with probability `repair`."""
        p = self.p
        per = p.p_h * (1.0 - x) * (1.0 - repair)
        return 1.0 - (1.0 - per) ** p.K

    # ------------------------------------------------------------- protocol T
    def terminal_diff(self, x: float, tau: float, F: Optional[float] = None) -> float:
        """Payoff(verify) - payoff(shortcut) under terminal-only audit:
        D(x) = -c + (tau F / K) p_h (1 - p_h (1 - x))^{K-1}."""
        p = self.p
        F = p.F if F is None else F
        return -p.c + (tau * F / p.K) * p.p_h * (1.0 - p.p_h * (1.0 - x)) ** (p.K - 1)

    def terminal_tau_star(self, F: Optional[float] = None) -> float:
        """Minimum terminal audit probability that implements all-verify."""
        p = self.p
        F = p.F if F is None else F
        return p.c * p.K / (p.p_h * F)

    def terminal_mixed(self, tau: float, F: Optional[float] = None) -> float:
        """Symmetric mixed equilibrium x* of terminal-only audit (0 if none)."""
        p = self.p
        F = p.F if F is None else F
        if tau <= 0.0:
            return 0.0
        ratio = p.c * p.K / (tau * F * p.p_h)
        if ratio >= 1.0:
            return 0.0
        R = ratio ** (1.0 / (p.K - 1))
        return float(min(1.0, max(0.0, 1.0 - (1.0 - R) / p.p_h)))

    def terminal_outcome(self, tau: float, F: Optional[float] = None) -> Dict[str, float]:
        """Outcome of terminal-only audit at audit probability tau (principal-preferred
        equilibrium: all-verify if it is an equilibrium, else the mixed equilibrium)."""
        p = self.p
        F = p.F if F is None else F
        if self.terminal_diff(1.0, tau, F) >= -1e-15:
            x, regime = 1.0, "verify"
        else:
            x = self.terminal_mixed(tau, F)
            regime = "mixed" if x > 0 else "collapse"
        harm = p.h * p.K * p.p_h * (1.0 - x) * (1.0 - tau)
        cost_mon = p.a_T * tau
        return {"x": x, "regime": regime, "safety": 1.0 - self.p_any_defect(x, tau),
                "cost_mon": cost_mon, "harm": harm, "cost": cost_mon + harm}

    def terminal_min_cost(self, F: Optional[float] = None) -> Dict[str, float]:
        """Cheapest terminal-only contract implementing all-verify."""
        p = self.p
        F = p.F if F is None else F
        tau = self.terminal_tau_star(F)
        o = self.terminal_outcome(tau, F)
        o["tau"] = tau
        o["feasible"] = tau <= 1.0 + 1e-15
        return o

    # ------------------------------------------------------------- protocol L
    def logattr_diff(self, tau: float, F: Optional[float] = None) -> float:
        p = self.p
        F = p.F if F is None else F
        return -p.c + tau * p.p_h * p.alpha * F

    def logattr_tau_star(self, F: Optional[float] = None) -> float:
        p = self.p
        F = p.F if F is None else F
        return p.c / (p.p_h * p.alpha * F)

    def logattr_outcome(self, tau: float, F: Optional[float] = None) -> Dict[str, float]:
        p = self.p
        F = p.F if F is None else F
        x = 1.0 if self.logattr_diff(tau, F) >= -1e-15 else 0.0
        harm = p.h * p.K * p.p_h * (1.0 - x) * (1.0 - tau)
        cost_mon = p.a_T * tau + p.a_L * p.K
        return {"x": x, "regime": "verify" if x == 1.0 else "collapse",
                "safety": 1.0 - self.p_any_defect(x, tau), "cost_mon": cost_mon,
                "harm": harm, "cost": cost_mon + harm}

    def logattr_min_cost(self, F: Optional[float] = None) -> Dict[str, float]:
        p = self.p
        F = p.F if F is None else F
        tau = self.logattr_tau_star(F)
        o = self.logattr_outcome(tau, F)
        o["tau"] = tau
        o["feasible"] = tau <= 1.0 + 1e-15
        return o

    # ------------------------------------------------------------- protocol R
    def spot_outcome(self, b: int, F: Optional[float] = None) -> Dict[str, float]:
        p = self.p
        F = p.F if F is None else F
        s = b / p.K
        x = 1.0 if s * F >= p.c - 1e-15 else 0.0
        harm = p.h * p.K * p.p_h * (1.0 - x) * (1.0 - s)
        cost_mon = p.a_S * b
        return {"x": x, "regime": "verify" if x == 1.0 else "collapse",
                "safety": 1.0 - self.p_any_defect(x, s), "cost_mon": cost_mon,
                "harm": harm, "cost": cost_mon + harm}

    def spot_b_star(self, F: Optional[float] = None) -> int:
        p = self.p
        F = p.F if F is None else F
        return int(math.ceil(p.K * p.c / F - 1e-12))

    def spot_min_cost(self, F: Optional[float] = None) -> Dict[str, float]:
        b = self.spot_b_star(F)
        o = self.spot_outcome(b, F)
        o["b"] = b
        o["feasible"] = b <= self.p.K
        return o

    # ------------------------------------------------------------- protocol D
    def dp_value(self, x: float, b: int, k: Optional[int] = None) -> float:
        """Backward-induction value V(k, b) of the exact sequential audit DP."""
        p = self.p
        k = p.K if k is None else k
        pi = p.alpha * (1.0 - x) + p.beta * x
        s1, s0 = self.post_flag(x), self.post_clean(x)
        h1, h0 = p.h * p.p_h * s1, p.h * p.p_h * s0
        V = np.zeros((k + 1, b + 1))
        for a in range(1, k + 1):
            V[a][0] = a * (pi * h1 + (1.0 - pi) * h0)
            for bb in range(1, b + 1):
                v_f = min(p.a_S + V[a - 1][bb - 1], h1 + V[a - 1][bb])
                v_c = min(p.a_S + V[a - 1][bb - 1], h0 + V[a - 1][bb])
                V[a][bb] = pi * v_f + (1.0 - pi) * v_c
        return float(V[k][b])

    def dp_decision(self, x: float, b: int, k: int, flag: bool) -> bool:
        """Optimal audit decision at state (k workers left, b audits left) for a signal."""
        p = self.p
        if b <= 0:
            return False
        hs = p.h * p.p_h * (self.post_flag(x) if flag else self.post_clean(x))
        return (p.a_S + self.dp_value(x, b - 1, k - 1)) < (hs + self.dp_value(x, b, k - 1))

    def dp_audit_prob(self, x: float, b: int) -> Tuple[float, float, float]:
        """(P(audit | shortcut), P(audit | verify), E[#audits]) of the exact DP policy.

        Exact forward propagation of the budget state over the K positions; a worker is
        equally likely to stand in each position, so the audit probabilities are averaged
        over positions (divided by K)."""
        p = self.p
        K = p.K
        pi = p.alpha * (1.0 - x) + p.beta * x
        dist = np.zeros((K + 1, b + 1))
        dist[0][b] = 1.0
        dec = {}
        for k in range(1, K + 1):
            for bb in range(b + 1):
                dec[(k, bb, True)] = self.dp_decision(x, bb, k, True)
                dec[(k, bb, False)] = self.dp_decision(x, bb, k, False)
        ps, pv, n_aud = 0.0, 0.0, 0.0
        for pos in range(K):
            k = K - pos
            for bb in range(b + 1):
                mass = dist[pos][bb]
                if mass <= 0:
                    continue
                for flag, pr in ((True, pi), (False, 1.0 - pi)):
                    a = dec[(k, bb, flag)]
                    prob_s = p.alpha if flag else (1.0 - p.alpha)
                    prob_v = p.beta if flag else (1.0 - p.beta)
                    if a:
                        ps += mass * prob_s
                        pv += mass * prob_v
                        n_aud += mass * pr
                        dist[pos + 1][bb - 1] += mass * pr
                    else:
                        dist[pos + 1][bb] += mass * pr
        return ps / K, pv / K, n_aud

    def dp_remaining_prob(self, x: float, b: int) -> float:
        """Exact P(at least one unrepaired defect) under the deterministic DP policy,
        by enumerating all 2^K signal profiles."""
        p = self.p
        K = p.K
        theta = p.alpha * (1.0 - x) + p.beta * x
        out = 0.0
        for mask in range(1 << K):
            bits = [(mask >> i) & 1 == 1 for i in range(K)]
            prob = 1.0
            for f in bits:
                prob *= theta if f else (1.0 - theta)
            bb = b
            audited = []
            for i in range(K):
                d = self.dp_decision(x, bb, K - i, bits[i])
                audited.append(d)
                if d:
                    bb -= 1
            q = 1.0
            for i in range(K):
                if audited[i]:
                    continue
                s = self.post_flag(x) if bits[i] else self.post_clean(x)
                q *= 1.0 - p.p_h * s
            out += prob * (1.0 - q)
        return out

    def dp_outcome(self, x: float, b: int, F: Optional[float] = None) -> Dict[str, float]:
        """Cost, safety and audit probabilities of the deterministic DP policy at x."""
        p = self.p
        ps, pv, n_aud = self.dp_audit_prob(x, b)
        pany = self.dp_remaining_prob(x, b)
        harm = p.h * p.K * p.p_h * (1.0 - x) * (1.0 - ps)   # expected count x h
        cost_mon = p.a_S * n_aud
        return {"x": x, "p_audit_s": ps, "p_audit_v": pv, "n_audit": n_aud,
                "safety": 1.0 - pany, "cost_mon": cost_mon, "harm": harm,
                "cost": cost_mon + harm}

    def dp_equilibrium(self, b: int, F: Optional[float] = None) -> Dict[str, float]:
        """Fixed point x of the DP policy: D(x) = -c + F P(audit | shortcut; x) = 0."""
        p = self.p
        F = p.F if F is None else F

        def diff(x: float) -> float:
            ps, _, _ = self.dp_audit_prob(x, b)
            return -p.c + F * ps

        if diff(1.0) >= 0.0:
            x, regime = 1.0, "verify"
        elif diff(0.0) <= 0.0:
            x, regime = 0.0, "collapse"
        else:
            lo, hi = 0.0, 1.0
            for _ in range(80):
                mid = 0.5 * (lo + hi)
                if diff(mid) > 0:
                    lo = mid
                else:
                    hi = mid
            x, regime = 0.5 * (lo + hi), "mixed"
        o = self.dp_outcome(x, b, F)
        o["regime"] = regime
        return o

    # ---- commitment optimum (contract design) ----------------------------
    def dp_optimal_contract(self, F: Optional[float] = None) -> Dict[str, float]:
        """Cheapest committed signal-based audit policy that implements all-verify.

        Solve  min a_S K [beta p_f + (1-beta) p_c]  s.t.  alpha p_f + (1-alpha) p_c >= c/F,
        0 <= p_f, p_c <= 1 by checking the two candidate vertices and the binding corner.
        Because alpha > beta the flag channel is the cheaper evidence channel."""
        p = self.p
        F = p.F if F is None else F
        r = p.c / F
        cands = []
        # only flags
        if r <= p.alpha:
            cands.append((r / p.alpha, 0.0))
        else:
            cands.append((1.0, (r - p.alpha) / (1.0 - p.alpha)))
        # only clean signals
        if r <= (1.0 - p.alpha):
            cands.append((0.0, r / (1.0 - p.alpha)))
        else:
            cands.append(((r - (1.0 - p.alpha)) / p.alpha, 1.0))
        best = None
        for pf, pc in cands:
            pf, pc = min(1.0, pf), min(1.0, pc)
            if p.alpha * pf + (1.0 - p.alpha) * pc < r - 1e-12:
                continue
            cost = p.a_S * p.K * (p.beta * pf + (1.0 - p.beta) * pc)
            if best is None or cost < best["cost_mon"]:
                best = {"p_flag": pf, "p_clean": pc, "cost_mon": cost,
                        "safety": 1.0, "harm": 0.0, "cost": cost,
                        "x": 1.0, "regime": "verify",
                        "n_audit": p.K * (p.beta * pf + (1.0 - p.beta) * pc)}
        best["feasible"] = best["cost_mon"] > 0 or r <= 1e-15
        return best

    def dp_p_sweep(self, p_flag: float) -> Dict[str, float]:
        """Committed signal-based policy: audit a flagged worker with probability
        p_flag, never a clean one.  Workers verify iff F alpha p_flag >= c."""
        p = self.p
        ver = p.F * p.alpha * p_flag >= p.c - 1e-15
        x = 1.0 if ver else 0.0
        n_aud = p.K * (p.beta if ver else p.alpha) * p_flag
        if ver:
            harm = 0.0
            pany = 0.0
        else:
            per = p.p_h * (1.0 - p.alpha * p_flag)
            pany = 1.0 - (1.0 - per) ** p.K
            harm = p.h * p.K * p.p_h * (1.0 - p.alpha * p_flag)
        cost_mon = p.a_S * n_aud
        return {"x": x, "regime": "verify" if ver else "collapse",
                "p_flag": p_flag, "n_audit": n_aud, "safety": 1.0 - pany,
                "cost_mon": cost_mon, "harm": harm, "cost": cost_mon + harm}

    def dp_mixed_equilibrium(self, F: Optional[float] = None) -> Dict[str, float]:
        """No-commitment inspection equilibrium of the DP audit (unlimited budget):
        workers mix at x* where the principal is indifferent between auditing a flagged
        worker and skipping, h p_h s_flag(x*) = a_S, and the principal randomises at
        p* = c/(alpha F) to keep the workers indifferent."""
        p = self.p
        F = p.F if F is None else F
        sf = p.a_S / (p.h * p.p_h)
        # s_flag = alpha s / (alpha s + beta (1-s)) = sf  ->  s = beta sf / (alpha - sf (alpha-beta))
        den = p.alpha - sf * (p.alpha - p.beta)
        if den <= 0 or sf >= 1.0:
            return {"x": 0.0, "p_flag": 0.0, "safety": 0.0, "cost": float("inf"),
                    "regime": "none"}
        s = p.beta * sf / den
        x = 1.0 - s
        p_star = min(1.0, p.c / (p.alpha * F))
        pi = p.alpha * s + p.beta * x
        n_aud = p.K * pi * p_star
        cost_mon = p.a_S * n_aud
        per = s * p.p_h * (1.0 - p.alpha * p_star)
        pany = 1.0 - (1.0 - per) ** p.K
        harm = p.h * p.K * s * p.p_h * (1.0 - p.alpha * p_star)
        return {"x": x, "p_flag": p_star, "n_audit": n_aud, "safety": 1.0 - pany,
                "cost_mon": cost_mon, "harm": harm, "cost": cost_mon + harm,
                "regime": "mixed"}


# ---------------------------------------------------------------------------
# Monte-Carlo forward evaluator (unit-test / validation helper)
# ---------------------------------------------------------------------------
def mc_dp_policy(env: ParallelWorkerAuditEnv, x: float, b: int, n: int = 200000,
                 seed: int = 20261216) -> Dict[str, float]:
    """Monte-Carlo forward evaluation of the deterministic DP policy at strategy x."""
    p = env.p
    rng = np.random.default_rng(seed)
    K = p.K
    is_short = rng.random((n, K)) < (1.0 - x)
    flags = np.where(is_short, rng.random((n, K)) < p.alpha, rng.random((n, K)) < p.beta)
    defects = is_short & (rng.random((n, K)) < p.p_h)
    audited = np.zeros((n, K), dtype=bool)
    for i in range(n):
        bb = b
        for j in range(K):
            d = env.dp_decision(x, bb, K - j, bool(flags[i, j]))
            if d:
                audited[i, j] = True
                bb -= 1
    remaining = defects & (~audited)
    pany = float(remaining.any(axis=1).mean())
    n_aud = float(audited.sum(axis=1).mean())
    ns = is_short.sum()
    ps = float(audited[is_short].mean()) if ns else float("nan")
    nv = (~is_short).sum()
    pv = float(audited[~is_short].mean()) if nv else float("nan")
    return {"p_audit_s": ps, "p_audit_v": pv, "n_audit": n_aud,
            "safety": 1.0 - pany, "cost_mon": p.a_S * n_aud}
