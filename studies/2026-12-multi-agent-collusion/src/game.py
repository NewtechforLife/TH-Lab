"""Static and repeated games used in the multi-agent collusion study.

Two games are implemented behind one interface:

* ``LogitBertrand``  -- the main model: N-firm price competition with a logit
  demand system and an outside good (Calvano et al. 2020, AER).
* ``SharedResource`` -- a control model: N agents repeatedly extract from a
  common resource (a quantity-like, strategic-substitutes game).

Conventions
-----------
Prices/margins are expressed *net of the constant marginal cost* c (i.e. the
model is written in margins m = p - c with c = 0, a = 1, a_0 = 0, mu = 1/4).
The logit demand of firm i given the margin vector m is

    q_i(m) = exp((a - m_i) / mu) / (1 + sum_j exp((a - m_j) / mu)),

and the per-period profit is pi_i = m_i q_i.  Consumer surplus is the
log-sum term

    CS(m) = mu * log(1 + sum_j exp((a - m_j) / mu)).

All functions accept leading batch dimensions (numpy arrays of shape [..., N]).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

import numpy as np
from scipy.optimize import brentq, minimize_scalar


# ---------------------------------------------------------------------------
# Logit Bertrand oligopoly
# ---------------------------------------------------------------------------
@dataclass
class LogitBertrand:
    N: int = 2
    a: float = 1.0          # a_i - c_i (quality net of cost)
    a0: float = 0.0         # outside option quality
    mu: float = 0.25        # horizontal-differentiation (logit scale) parameter
    xi: float = 0.10        # grid margin: [p^N - xi*gap, p^M + xi*gap]
    K: int = 15             # number of discrete prices

    name: str = "logit_bertrand"
    is_logit: bool = True

    # -- demand / payoff primitives -----------------------------------------
    def expo(self, m: np.ndarray) -> np.ndarray:
        """exp((a - m)/mu) with the outside option normalised to a0 = 0."""
        return np.exp((self.a - self.a0 - m) / self.mu)

    def shares(self, m: np.ndarray) -> np.ndarray:
        e = self.expo(m)
        denom = 1.0 + e.sum(axis=-1, keepdims=True)
        return e / denom

    def profits(self, m: np.ndarray) -> np.ndarray:
        return m * self.shares(m)

    def consumer_surplus(self, m: np.ndarray) -> np.ndarray:
        e = self.expo(m)
        return self.mu * np.log1p(e.sum(axis=-1))

    def total_profit(self, m: np.ndarray) -> np.ndarray:
        return self.profits(m).sum(axis=-1)

    # -- equilibria ---------------------------------------------------------
    def nash_margin(self) -> float:
        """Symmetric static Bertrand-Nash margin (unique fixed point).

        Unilateral FOC:  m = mu (1 + N x) / (1 + (N - 1) x),  x = exp((a-m)/mu).
        """
        mu, N, a = self.mu, self.N, self.a - self.a0

        def f(m: float) -> float:
            x = np.exp((a - m) / mu)
            return m - mu * (1.0 + N * x) / (1.0 + (N - 1) * x)

        return float(brentq(f, 1e-12, 10.0 * a, xtol=1e-15, rtol=1e-15))

    def monopoly_margin(self) -> float:
        """Symmetric joint-profit-maximising (collusive) margin.

        Joint FOC:  m = mu (1 + N x),  x = exp((a-m)/mu).
        """
        mu, N, a = self.mu, self.N, self.a - self.a0

        def g(m: float) -> float:
            x = np.exp((a - m) / mu)
            return m - mu * (1.0 + N * x)

        return float(brentq(g, 1e-12, 10.0 * a, xtol=1e-15, rtol=1e-15))

    def best_deviation_margin(self, rivals_margin: float, n_rivals: int | None = None) -> float:
        """Best one-shot deviation margin when all rivals charge ``rivals_margin``."""
        if n_rivals is None:
            n_rivals = self.N - 1
        a, mu = self.a - self.a0, self.mu

        def neg(m: float) -> float:
            denom = 1.0 + n_rivals * np.exp((a - rivals_margin) / mu) + np.exp((a - m) / mu)
            return -(m * np.exp((a - m) / mu) / denom)

        r = minimize_scalar(neg, bounds=(1e-9, 5.0 * a), method="bounded",
                            options={"xatol": 1e-13})
        return float(r.x)

    def critical_discount(self) -> float:
        """Critical discount factor of the grim-trigger strategy at p^M."""
        pM = self.monopoly_margin()
        pD = self.best_deviation_margin(pM)
        piM = float(self.profits(np.full(self.N, pM))[0])
        piN = float(self.profits(np.full(self.N, self.nash_margin()))[0])
        m = np.full(self.N, pM)
        m[0] = pD
        piD = float(self.profits(m)[0])
        return (piD - piM) / (piD - piN)

    # -- discretisation -----------------------------------------------------
    def grid(self) -> np.ndarray:
        pN, pM = self.nash_margin(), self.monopoly_margin()
        lo = pN - self.xi * (pM - pN)
        hi = pM + self.xi * (pM - pN)
        return np.linspace(lo, hi, self.K)

    # -- stage game on the grid --------------------------------------------
    def _sym(self, m: float) -> np.ndarray:
        return np.full(self.N, m)

    def stage_profit(self, actions: np.ndarray, actor: int | None = None) -> np.ndarray:
        """Per-period profits for action indices [..., N] -> [..., N]."""
        return self.profits(self.grid()[actions])

    def counterfactual_payoffs(self, actions: np.ndarray) -> np.ndarray:
        """Profit of each agent for every action against the realised rivals.

        actions: integer array [..., N].  Returns array [..., N, K] where entry
        [..., i, a] is the profit agent i would earn by playing grid action a
        while the other agents play their realised actions.
        """
        grid = self.grid()                                  # [K]
        m = grid[actions]                                   # [..., N]
        e = self.expo(m)                                    # [..., N]
        e_total = e.sum(axis=-1)                            # [...]
        e_cand = self.expo(grid)                            # [K]
        e_rivals = e_total[..., None, None] - e[..., :, None]   # [..., N, 1]
        denom = 1.0 + e_rivals + e_cand[None, ...]          # [..., N, K]
        return grid * e_cand / denom

    def uniform_random_profit(self) -> float:
        """Exact expected per-firm profit when every agent randomises uniformly."""
        K, N = self.K, self.N
        grid = self.grid()
        combos = np.indices((K,) * N).reshape(N, -1).T
        return float(self.profits(grid[combos]).mean())

    # -- equilibrium report -------------------------------------------------
    def equilibrium(self) -> Dict[str, float]:
        pN, pM = self.nash_margin(), self.monopoly_margin()
        qN = float(self.shares(self._sym(pN))[0])
        qM = float(self.shares(self._sym(pM))[0])
        piN = pN * qN
        piM = pM * qM
        csN = float(self.consumer_surplus(self._sym(pN)))
        csM = float(self.consumer_surplus(self._sym(pM)))
        pD = self.best_deviation_margin(pM)
        mdev = self._sym(pM)
        mdev[0] = pD
        piD = float(self.profits(mdev)[0])
        grid = self.grid()
        sym_profit = self.profits(np.tile(grid[:, None], (1, self.N)))[:, 0]
        kbest = int(np.argmax(sym_profit))
        return {
            "N": self.N, "mu": self.mu, "a": self.a, "a0": self.a0,
            "pN": pN, "pM": pM, "qN": qN, "qM": qM,
            "piN": piN, "piM": piM, "CSN": csN, "CSM": csM,
            "W_N": csN + self.N * piN, "W_M": csM + self.N * piM,
            "p_dev": pD, "pi_dev": piD,
            "delta_crit": self.critical_discount(),
            "grid_lo": float(grid[0]), "grid_hi": float(grid[-1]),
            "grid_step": float(grid[1] - grid[0]),
            "grid_best_sym_price": float(grid[kbest]),
            "grid_best_sym_profit": float(sym_profit[kbest]),
            "one_shot_gain": piD - piM,
            "delta_random": (self.uniform_random_profit() - piN) / (piM - piN),
        }


# ---------------------------------------------------------------------------
# Shared-resource (common-pool) control game
# ---------------------------------------------------------------------------
@dataclass
class SharedResource:
    """N agents repeatedly choose an extraction level x_i from a finite grid.

    Per-period payoff:  pi_i = x_i * (v - kappa * sum_j x_j).
    The static Nash extraction is x^N = v / (kappa (N+1)); the joint-profit
    maximising (cooperative) extraction is x^M = v / (2 kappa N) < x^N.
    "Collusion" here means restraining extraction, i.e. playing near x^M.
    """

    N: int = 2
    v: float = 1.0
    kappa: float = 1.0
    xi: float = 0.10
    K: int = 15

    name: str = "shared_resource"
    is_logit: bool = False
    a: float = 0.0
    a0: float = 0.0
    mu: float = 0.0

    def nash_action(self) -> float:
        return self.v / (self.kappa * (self.N + 1))

    def cooperative_action(self) -> float:
        return self.v / (self.kappa * 2.0 * self.N)

    # public aliases so callers can treat both games alike
    def nash_margin(self) -> float:
        return self.nash_action()

    def monopoly_margin(self) -> float:
        return self.cooperative_action()

    def profits(self, x: np.ndarray) -> np.ndarray:
        return x * (self.v - self.kappa * x.sum(axis=-1, keepdims=True))

    def total_profit(self, x: np.ndarray) -> np.ndarray:
        return self.profits(x).sum(axis=-1)

    def consumer_surplus(self, x: np.ndarray) -> np.ndarray:
        """Total payoff (the model has no separate consumer side)."""
        return self.profits(x).sum(axis=-1)

    def grid(self) -> np.ndarray:
        xN, xM = self.nash_action(), self.cooperative_action()
        gap = xN - xM
        lo = xM - self.xi * gap
        hi = xN + self.xi * gap
        return np.linspace(lo, hi, self.K)

    def stage_profit(self, actions: np.ndarray, actor: int | None = None) -> np.ndarray:
        return self.profits(self.grid()[actions])

    def counterfactual_payoffs(self, actions: np.ndarray) -> np.ndarray:
        grid = self.grid()                                  # [K]
        x = grid[actions]                                   # [..., N]
        x_total = x.sum(axis=-1)                            # [...]
        x_rivals = x_total[..., None, None] - x[..., :, None]   # [..., N, 1]
        cand = grid[None, None, :]                          # [1, 1, K]
        return cand * (self.v - self.kappa * (x_rivals + cand))

    def uniform_random_profit(self) -> float:
        K, N = self.K, self.N
        grid = self.grid()
        combos = np.indices((K,) * N).reshape(N, -1).T
        return float(self.profits(grid[combos]).mean())

    def equilibrium(self) -> Dict[str, float]:
        xN, xM = self.nash_action(), self.cooperative_action()
        qN = np.full(self.N, xN)
        qM = np.full(self.N, xM)
        piN = float(self.profits(qN)[0])
        piM = float(self.profits(qM)[0])
        grid = self.grid()
        sym_profit = self.profits(np.tile(grid[:, None], (1, self.N)))[:, 0]
        kbest = int(np.argmax(sym_profit))
        cand = grid
        dev = cand * (self.v - self.kappa * ((self.N - 1) * xM + cand))
        kdev = int(np.argmax(dev))
        return {
            "N": self.N, "mu": 0.0, "a": self.v, "a0": 0.0,
            "pN": float(xN), "pM": float(xM), "qN": float(xN), "qM": float(xM),
            "piN": piN, "piM": piM, "CSN": float(self.N * piN),
            "CSM": float(self.N * piM),
            "W_N": float(self.N * piN), "W_M": float(self.N * piM),
            "p_dev": float(cand[kdev]), "pi_dev": float(dev[kdev]),
            "delta_crit": float((dev[kdev] - piM) / (dev[kdev] - piN)),
            "grid_lo": float(grid[0]), "grid_hi": float(grid[-1]),
            "grid_step": float(grid[1] - grid[0]),
            "grid_best_sym_price": float(grid[kbest]),
            "grid_best_sym_profit": float(sym_profit[kbest]),
            "one_shot_gain": float(dev[kdev] - piM),
            "delta_random": (self.uniform_random_profit() - piN) / (piM - piN),
        }


def make_game(name: str, N: int) -> LogitBertrand | SharedResource:
    if name in ("logit", "logit_bertrand", "bertrand"):
        return LogitBertrand(N=N)
    if name in ("control", "shared_resource", "resource"):
        return SharedResource(N=N)
    raise ValueError(f"unknown game: {name}")


if __name__ == "__main__":  # pragma: no cover - manual inspection
    for gname in ("logit", "control"):
        for n in (2, 3, 4):
            g = make_game(gname, n)
            eq = g.equilibrium()
            print(gname, n, {k: round(v, 5) for k, v in eq.items()})
