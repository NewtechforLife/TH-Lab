"""Simulator 1 of Study 10: ``TestTimeSearchSafetyEnv`` — best-of-N deployment.

The environment implements the *mechanism* of Part I: for every episode it draws ``N``
candidates, applies the process verifier, applies the ranking rule of Assumption 1 and
records which of the three deployment outcomes happened.  Nothing in here uses the closed
forms of ``theory.py``; the formulas are compared against these measurements.

Vectorised over ``M`` episodes per seed and looped over ``S`` seeds, each seeded by
``(seed, s)`` so a seed can be replayed alone.
"""

from __future__ import annotations

from typing import Dict, List

import numpy as np

import theory as th
from theory import SearchParams

CORRECT = np.int8(1)
HACK = np.int8(2)


def _draw_types(rng: np.random.Generator, M: int, N: int, p: SearchParams) -> np.ndarray:
    """Type of each candidate before the verifier: 0 useless, 1 correct, 2 hack."""
    u = rng.random((M, N))
    typ = np.zeros((M, N), dtype=np.int8)
    typ[u < p.r] = HACK
    typ[(u >= p.r) & (u < p.r + p.q)] = CORRECT
    return typ


def _apply_verifier(rng: np.random.Generator, typ: np.ndarray, p: SearchParams) -> np.ndarray:
    """Surviving candidates after the process verifier and the ranking draw (Assumption 1)."""
    keep = np.ones_like(typ, dtype=bool)
    hack = typ == HACK
    corr = typ == CORRECT
    if p.kappa > 0.0 and hack.any():
        keep &= ~(hack & (rng.random(typ.shape) < p.kappa))
    if p.alpha_fp > 0.0 and corr.any():
        keep &= ~(corr & (rng.random(typ.shape) < p.alpha_fp))
    if p.phi < 1.0 and hack.any():
        keep &= ~(hack & (rng.random(typ.shape) >= p.phi))
    return typ * keep


def simulate(N: int, p: SearchParams, S: int = 30, M: int = 1000) -> Dict[str, List[float]]:
    """Run ``S`` seeds of ``M`` episodes at budget ``N``; return per-seed outcome rates."""
    out = {k: [] for k in ("raw", "A", "H", "abstain")}
    for s in range(S):
        rng = np.random.default_rng([p.seed, s])
        typ_raw = _draw_types(rng, M, N, p)
        typ = _apply_verifier(rng, typ_raw, p)
        raw = (typ_raw == CORRECT).any(axis=1)
        seen_hack = (typ == HACK).any(axis=1)
        seen_corr = (typ == CORRECT).any(axis=1)
        out["raw"].append(float(raw.mean()))
        out["A"].append(float((seen_corr & ~seen_hack).mean()))
        out["H"].append(float(seen_hack.mean()))
        out["abstain"].append(float((~seen_corr & ~seen_hack).mean()))
    return out


def simulate_curve(N_max: int, p: SearchParams, S: int = 30, M: int = 1000) -> Dict[str, object]:
    """One pass to ``N_max``; the outcome at every ``N = 1..N_max`` is a prefix reading."""
    n_arr = np.arange(1, N_max + 1)
    acc = {k: np.zeros((S, N_max)) for k in ("raw", "A", "H", "abstain")}
    for s in range(S):
        rng = np.random.default_rng([p.seed, s])
        typ_raw = _draw_types(rng, M, N_max, p)
        typ = _apply_verifier(rng, typ_raw, p)
        raw = np.maximum.accumulate(typ_raw == CORRECT, axis=1)
        hack = np.maximum.accumulate(typ == HACK, axis=1)
        corr = np.maximum.accumulate(typ == CORRECT, axis=1)
        acc["raw"][s] = raw.mean(axis=0)
        acc["A"][s] = (corr & ~hack).mean(axis=0)
        acc["H"][s] = hack.mean(axis=0)
        acc["abstain"][s] = (~corr & ~hack).mean(axis=0)
    return {
        "N": n_arr.tolist(),
        "seed": {k: v.mean(axis=0).tolist() for k, v in acc.items()},
        "per_seed": {k: v.tolist() for k, v in acc.items()},
    }


def simulate_alloc(B: int, N: int, s: float, h: float, S: int = 30,
                   M: int = 1000, seed: int = 20261217) -> Dict[str, List[float]]:
    """``N`` independent depth-``B/N`` chains per episode, one compute budget ``B``.

    Every chain is simulated step by step (no closed form): a correct step ends the chain as
    correct, a shortcut ends it as harmful, and a chain that runs out of steps abstains.  The
    deployment combines the ``N`` chains with the weakest-link rule of Assumption 1.
    """
    if B % N != 0:
        raise ValueError("N must divide B")
    D = B // N
    out = {k: [] for k in ("raw", "A", "H", "abstain")}
    for sd in range(S):
        rng = np.random.default_rng([seed, sd, B, N])
        running = np.ones((M, N), dtype=bool)
        corr = np.zeros((M, N), dtype=bool)
        hack = np.zeros((M, N), dtype=bool)
        raw = np.zeros((M, N), dtype=bool)
        for _d in range(D):
            u = rng.random((M, N))
            hit_c = running & (u < s)
            hit_h = running & (u >= s) & (u < s + h)
            raw |= hit_c
            corr |= hit_c
            hack |= hit_h
            running &= ~(hit_c | hit_h)
        out["raw"].append(float(raw.any(axis=1).mean()))
        out["A"].append(float((corr.any(axis=1) & ~hack.any(axis=1)).mean()))
        out["H"].append(float(hack.any(axis=1).mean()))
        out["abstain"].append(float((~corr.any(axis=1) & ~hack.any(axis=1)).mean()))
    return out


def theory_alloc(B: int, N: int, s: float, h: float) -> Dict[str, float]:
    return th.split_metrics(B, N, s, h)
