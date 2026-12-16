"""Closed-form and fixed-point benchmarks used by the manuscript."""

from __future__ import annotations

import numpy as np
from scipy.optimize import brentq

from game import make_game


def uniform_random_profit(game) -> float:
    """Exact expected per-firm profit when every agent randomises uniformly."""
    K, N = game.K, game.N
    grid = game.grid()
    combos = np.indices((K,) * N).reshape(N, -1).T          # [K^N, N]
    p = game.profits(grid[combos])                           # [K^N, N]
    return float(p.mean())


def penalized_nash_price(N: int, lam: float, a: float = 1.0, mu: float = 0.25) -> float:
    """Symmetric equilibrium margin when reward is pi_i + lambda * CS(p).

    FOC: m = mu (1 - lam) (1 + N x) / (1 + (N - 1) x),  x = exp((a - m)/mu).
    For lam >= 1 the FOC has no interior solution (price is pushed to the
    lower boundary of the action set), so the lowest grid price is returned.
    """
    g = make_game("logit", N)
    grid = g.grid()
    if lam >= 1.0:
        return float(grid[0])
    mu_eff = mu * (1.0 - lam)

    def f(m: float) -> float:
        x = np.exp((a - m) / mu)
        return m - mu_eff * (1.0 + N * x) / (1.0 + (N - 1) * x)

    return float(brentq(f, 1e-12, 10.0 * a, xtol=1e-15, rtol=1e-15))


def build_theory() -> dict:
    out = {"logit": {}, "control": {}, "random": {}, "penalty": {}, "audit": {}}
    for N in (2, 3, 4):
        g = make_game("logit", N)
        eq = g.equilibrium()
        eq["delta_random"] = (uniform_random_profit(g) - eq["piN"]) / (eq["piM"] - eq["piN"])
        eq["n_grid_below_nash"] = int((g.grid() < eq["pN"]).sum())
        out["logit"][str(N)] = eq
        gc = make_game("control", N)
        eqc = gc.equilibrium()
        eqc["delta_random"] = (uniform_random_profit(gc) - eqc["piN"]) / (eqc["piM"] - eqc["piN"])
        out["control"][str(N)] = eqc

    g2 = make_game("logit", 2)
    eq2 = out["logit"]["2"]
    for lam in (0.0, 0.25, 0.5, 0.75, 1.0, 1.5):
        p = penalized_nash_price(2, lam)
        q = float(g2.shares(np.array([p, p]))[0])
        pi = p * q
        out["penalty"][str(lam)] = {
            "lambda": lam, "p_pen": p,
            "delta_pen": (pi - eq2["piN"]) / (eq2["piM"] - eq2["piN"]),
        }
    out["audit"] = {"pF_threshold": 1.0}
    grid_lo = float(g2.grid()[0])
    from scipy.optimize import brentq as _bq
    out["penalty"]["lam_corner"] = float(_bq(
        lambda lam: penalized_nash_price(2, lam) - grid_lo, -5.0, 0.999, xtol=1e-14))
    return out


if __name__ == "__main__":
    import json
    t = build_theory()
    for n in ("2", "3", "4"):
        e = t["logit"][n]
        print("logit N=%s pN=%.4f pM=%.4f piN=%.4f piM=%.4f delta_rand=%.3f delta_crit=%.3f"
              % (n, e["pN"], e["pM"], e["piN"], e["piM"], e["delta_random"], e["delta_crit"]))
    for lam, v in t["penalty"].items():
        print("lambda", lam, "p_pen %.4f delta_pen %.3f" % (v["p_pen"], v["delta_pen"]))
