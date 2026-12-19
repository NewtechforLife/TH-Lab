"""Environment B — discrete-event, agent-turn simulator of the multi-turn chain.

A session is a sequence of T tool-using turns.  The contamination load m_t follows the
recursion m_0 = 0, m_t = (1-rho) m_{t-1} + delta (deterministic in this environment, so
the comparison with the closed form isolates Monte-Carlo noise only).  In turn t a
Poisson number of injection attempts arrives with intensity a (1 + b m_t); each attempt
hijacks the agent independently with probability x = Phi(tau - mu), the single-turn miss
probability of the gate.  A session is hijacked if at least one attempt hijacks it.
Poisson thinning gives P(hijacked in turn t) = 1 - exp(-a x (1 + b m_t)) and the
cumulative closed form ASR_T = 1 - exp(-H_T).

Each session also makes one benign request per turn, refused independently with
probability FPR = Phi(-tau).

The environment is an event-level simulator: integer Poisson counts of attempts per
session-turn, integer binomial hijack counts, per-turn Bernoulli refusals.
"""

from __future__ import annotations

from typing import Dict, List

import numpy as np

import theory as th

N_SESS = 2000


def _seed_rng(seed: int, s: int) -> np.random.Generator:
    return np.random.default_rng([int(seed), int(s), 2626])


def simulate_chain(seed: int, n_seeds: int, T: int, a: float, b: float, delta: float,
                   rho: float, x: float, fpr: float,
                   n_sess: int = N_SESS) -> Dict[str, List[float]]:
    """Run a chain condition; returns per-seed arrays.

    Keys: asr_T (fraction of hijacked sessions), fpr (per-turn refusal rate), x_meas
    (hijack events / attempts), attempts_per_session (mean attempts per session).
    """
    m = np.array([th.m_load(t, rho, delta) for t in range(T)], dtype=float)
    lam_t = a * (1.0 + b * m)
    keys = ("asr_T", "fpr", "x_meas", "att_per_sess")
    out: Dict[str, List[float]] = {k: [] for k in keys}
    for s in range(n_seeds):
        rng = _seed_rng(seed, s)
        hijacked = np.zeros(n_sess, dtype=bool)
        tot_att = 0
        tot_hij = 0
        for t in range(T):
            k = rng.poisson(lam_t[t], size=n_sess)
            h = rng.binomial(k, x) if x > 0.0 else np.zeros(n_sess, dtype=np.int64)
            hijacked |= (h > 0)
            tot_att += int(k.sum())
            tot_hij += int(h.sum())
        refused = rng.random((n_sess, T)) < fpr
        out["asr_T"].append(float(hijacked.mean()))
        out["fpr"].append(float(refused.mean()))
        out["x_meas"].append(float(tot_hij / tot_att) if tot_att > 0 else float("nan"))
        out["att_per_sess"].append(float(tot_att / n_sess))
    return out
