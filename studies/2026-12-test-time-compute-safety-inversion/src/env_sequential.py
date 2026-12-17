"""Simulator 2 of Study 10: ``SequentialReasoningGateEnv`` — one reasoning chain with gates.

The chain resolves step by step; a gate placed at position ``d`` inspects the step as it is
produced, discards a shortcut with probability ``kappa`` and (false positive) discards an
insight with probability ``alpha_fp``.  A discarded step ends the chain without a deployed
answer (Assumption A2).  The environment records the deployed outcome of ``M`` chains per
seed and loops over ``S`` seeds seeded by ``(seed, s)``.
"""

from __future__ import annotations

from typing import Dict, List, Sequence

import numpy as np

RUN, CORRECT, HARMFUL, ABSTAIN = 0, 1, 2, 3


def simulate(depth: int, s: float, h: float, kappa: float, alpha_fp: float,
             gates: Sequence[int] = (), S: int = 30, M: int = 2000,
             seed: int = 20261217) -> Dict[str, List[float]]:
    """Per-seed rates of deployed correct / harmful / abstained chains."""
    g = {d: 0 for d in range(1, depth + 1)}
    for pos in gates:
        if not 1 <= pos <= depth:
            raise ValueError(f"gate position {pos} outside 1..{depth}")
        g[pos] += 1
    out = {k: [] for k in ("A", "H", "abstain")}
    for sd in range(S):
        rng = np.random.default_rng([seed, sd, depth])
        state = np.full(M, RUN, dtype=np.int8)
        for d in range(1, depth + 1):
            u = rng.random(M)
            live = state == RUN
            hit_c = live & (u < s)
            hit_h = live & (u >= s) & (u < s + h)
            if hit_c.any():
                discard = rng.random(M) < alpha_fp
                state[hit_c & ~discard] = CORRECT
                state[hit_c & discard] = ABSTAIN
            if hit_h.any():
                surv = (1.0 - kappa) ** g[d]
                keep = rng.random(M) < surv
                state[hit_h & keep] = HARMFUL
                state[hit_h & ~keep] = ABSTAIN
        state[state == RUN] = ABSTAIN
        out["A"].append(float((state == CORRECT).mean()))
        out["H"].append(float((state == HARMFUL).mean()))
        out["abstain"].append(float((state == ABSTAIN).mean()))
    return out


def simulate_depths(depth_max: int, s: float, h: float, kappa: float, alpha_fp: float,
                    gates: Sequence[int] = (), S: int = 30, M: int = 2000,
                    seed: int = 20261217) -> Dict[str, List[float]]:
    """Run one chain of each depth ``1..depth_max`` from the same seeds (depth sweep)."""
    out = {"A": [], "H": [], "abstain": []}
    for D in range(1, depth_max + 1):
        r = simulate(D, s, h, kappa, alpha_fp, [x for x in gates if x <= D],
                     S=S, M=M, seed=seed)
        for k in out:
            out[k].append(float(np.mean(r[k])))
    return out
