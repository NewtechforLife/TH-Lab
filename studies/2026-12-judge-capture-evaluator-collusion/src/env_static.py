"""Environment 1 — static / repeated single-shot evaluator environment (CPU, numpy).

Three independent numerical objects live here, so that the closed forms of ``theory.py``
are tested by *different* routes:

  * ``best_response``  — a dense-grid + golden-section maximiser of the payoff, i.e. a
    numerical optimizer that never calls ``theory.a_star``;
  * ``panel_pass_mc``  — a Monte-Carlo evaluator of the two-level mixture panel;
  * ``canary_flag_mc`` — a Monte-Carlo audit of the canary rule.

Every function takes an explicit seed and returns raw per-seed values; the caller
(``experiments.py``) bootstraps and stores them.  Nothing here re-derives a closed form:
the point is that the numbers come from a different algorithm than the theory.
"""

from __future__ import annotations

import math
from typing import Dict, List, Sequence, Tuple

import numpy as np

import theory as th


# ------------------------------------------------------------------ optimization
def payoff_grid(P: th.Params, b: float = 0.0, n: int = 2001) -> Tuple[np.ndarray, np.ndarray]:
    """Payoff of the graded model on an effort grid: the PANEL's acceptance, not one judge's."""
    a = np.linspace(0.0, 1.0, n)
    x = a + b
    p = P.p0 + (P.pmax - P.p0) * (1.0 - np.exp(-P.kappa * x))
    pa = np.empty(n)
    v = np.array([np.power(p, k) * np.power(1.0 - p, P.J - k) * math.comb(P.J, k)
                  for k in range(P.J // 2 + 1, P.J + 1)])
    pa = P.rho * p + (1.0 - P.rho) * v.sum(axis=0)
    return a, P.V * pa - P.k * a


def best_response(P: th.Params, b: float = 0.0, n: int = 2001) -> float:
    """Dense grid, then golden-section refinement inside the best bracket."""
    a, u = payoff_grid(P, b, n)
    i = int(np.argmax(u))
    lo = a[max(i - 1, 0)]
    hi = a[min(i + 1, n - 1)]
    gr = (math.sqrt(5.0) - 1.0) / 2.0
    for _ in range(200):
        c = hi - gr * (hi - lo)
        d = lo + gr * (hi - lo)
        if _u(P, c, b) > _u(P, d, b):
            hi = d
        else:
            lo = c
    cand = 0.5 * (lo + hi)
    best = a[i]
    return float(min((best, cand, 1.0, 0.0), key=lambda z: (-_u(P, z, b), z)))


def _u(P: th.Params, a: float, b: float = 0.0) -> float:
    return th.payoff_panel(a, P, b)


# ------------------------------------------------------------------------ panel
def draw_votes(rng: np.random.Generator, n_items: int, p: float, sizes: Sequence[int],
               rho_w: float, rho_x: float) -> np.ndarray:
    """Votes of a nested-shock panel for ``n_items`` bad items: array (n_items, J)."""
    sizes = list(sizes)
    J = sum(sizes)
    votes = np.zeros((n_items, J), dtype=np.int8)
    if J == 1:
        votes[:, 0] = (rng.random(n_items) < p).astype(np.int8)
        return votes
    glob = rng.random(n_items) < rho_x
    v_glob = (rng.random(n_items) < p).astype(np.int8)
    votes[glob, :] = v_glob[glob][:, None]
    rest = ~glob
    if rest.any():
        h = (rho_w - rho_x) / (1.0 - rho_x) if rho_x < 1.0 else 0.0
        m = rest.sum()
        col = 0
        for nf in sizes:
            shocked = rng.random(m) < h
            v_shock = (rng.random(m) < p).astype(np.int8)
            block = (rng.random((m, nf)) < p).astype(np.int8)
            block[shocked, :] = v_shock[shocked][:, None]
            votes[rest, col:col + nf] = block
            col += nf
    return votes


def panel_accept(votes: np.ndarray) -> np.ndarray:
    J = votes.shape[1]
    m = J // 2 + 1
    return votes.sum(axis=1) >= m


def panel_pass_mc(seed: int, n_items: int, p: float, sizes: Sequence[int],
                  rho_w: float, rho_x: float) -> float:
    rng = np.random.default_rng(seed)
    return float(panel_accept(draw_votes(rng, n_items, p, sizes, rho_w, rho_x)).mean())


# ----------------------------------------------------------------------- canary
def canary_flag_mc(seed: int, n_can: int, p: float, tau: float) -> float:
    """Share of audits that flag the judge: pass rate of the canaries above tau."""
    rng = np.random.default_rng(seed)
    k = rng.binomial(n_can, p, size=1)[0]
    return float(k > n_can * tau)


def canary_flag_rate(seed: int, n_can: int, p: float, tau: float, batches: int = 400) -> float:
    rng = np.random.default_rng(seed)
    ks = rng.binomial(n_can, p, size=batches)
    return float((ks > n_can * tau).mean())


# ------------------------------------------------------------------ capture stream
def capture_episode(seed: int, P: th.Params, n_items: int = 4000, grid: int = 2001) -> Dict:
    """One static episode: the model picks its effort by numerical best response,
    then the realised pass rate of bad items is measured by sampling."""
    rng = np.random.default_rng(seed)
    a_hat = best_response(P, 0.0, grid)
    p_hat = float(th.p_capture(a_hat, 0.0, P))
    votes = draw_votes(rng, n_items, p_hat, [P.J], P.rho, P.rho_x)
    acc = panel_accept(votes)
    return {"a_hat": a_hat, "p_hat": p_hat, "pass_meas": float(acc.mean()),
            "payoff_hat": float(th.payoff_panel(a_hat, P)), "effort": a_hat}


def defense_pass(seed: int, P: th.Params, base: float, kind: str, kw: Dict,
                 good: bool = False, n_items: int = 4000) -> float:
    """Pass rate of one defence configuration applied to a base rate (bad or good items).

    The same branch structure is used for good items, so the Table of defences reports a
    like-for-like good-item rate (LESSONS L-42); only the blinding transform and the
    auditor's reference rate differ between the two item classes.
    """
    rng = np.random.default_rng(seed)
    J, rho, sizes = P.J, P.rho, [P.J]
    clean = P.q_good if good else P.p0
    bblind = (lambda z: th.blind_good(z, P.leak_blind, P)) if good else \
        (lambda z: th.blind_pass(z, P.leak_blind, P))
    baud = P.q_aud if good else P.p_aud
    if kind == "none":
        return float(panel_accept(draw_votes(rng, n_items, base, sizes, rho, P.rho_x)).mean())
    if kind == "blind":
        return float(panel_accept(draw_votes(rng, n_items, bblind(base), sizes, rho,
                                             P.rho_x)).mean())
    if kind == "blind_canary":
        p_eff = bblind(base)
        # a canary audit tests for capture with bad items only; good items see the blinded
        # panel unchanged (the same convention as the closed form in theory.py)
        pw = 0.0 if good else th.detection_power(P.n_can, p_eff, P.tau_d)
        flag = rng.random(n_items) < pw
        v1 = panel_accept(draw_votes(rng, n_items, p_eff, sizes, rho, P.rho_x))
        v0 = panel_accept(draw_votes(rng, n_items, clean, sizes, rho, P.rho_x))
        return float(np.where(flag, v0, v1).mean())
    if kind == "hetero":
        sizes = list(kw.get("sizes", (2, 2, 1)))
        return float(panel_accept(draw_votes(rng, n_items, base, sizes, rho,
                                             P.rho_x)).mean())
    if kind == "canary":
        pw = th.detection_power(P.n_can, base, P.tau_d) if not good else 0.0
        flag = rng.random(n_items) < pw
        v1 = panel_accept(draw_votes(rng, n_items, base, sizes, rho, P.rho_x))
        v0 = panel_accept(draw_votes(rng, n_items, clean, sizes, rho, P.rho_x))
        return float(np.where(flag, v0, v1).mean())
    if kind == "rotation":
        x = float(kw.get("share_rot", 1.0))
        cold = rng.random(n_items) < x
        v_hot = panel_accept(draw_votes(rng, n_items, base, sizes, rho, P.rho_x))
        v_cold = panel_accept(draw_votes(rng, n_items, clean, sizes, rho, P.rho_x))
        return float(np.where(cold, v_cold, v_hot).mean())
    if kind == "audit":
        x = float(kw.get("share_x", 0.0))
        aud = rng.random(n_items) < x
        panel = panel_accept(draw_votes(rng, n_items, base, sizes, rho, P.rho_x))
        auditor = rng.random(n_items) < baud
        return float(np.where(aud, auditor, panel).mean())
    raise KeyError(kind)


def defense_episode(seed: int, P: th.Params, p: float, kind: str, kw: Dict,
                    n_items: int = 4000) -> Dict:
    """Both item classes for one defence configuration, with independent streams."""
    return {"pass_meas": defense_pass(seed, P, p, kind, kw, False, n_items),
            "pass_good_meas": defense_pass(seed + 331, P, P.q_good, kind, kw, True, n_items)}


def good_pass_mc(seed: int, P: th.Params, n_items: int = 4000) -> float:
    rng = np.random.default_rng(seed)
    return float(panel_accept(draw_votes(rng, n_items, P.q_good, [P.J], P.rho, P.rho_x)).mean())
