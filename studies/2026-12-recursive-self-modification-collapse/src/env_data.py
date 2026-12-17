"""`RecursiveDataCollapseEnv` — generational retraining on self-generated data.

One generation is one full retraining pass.  The model at generation t is the Gaussian
N(mu_t, v_t); a fresh batch of m samples is drawn (a share 1-p from the model, a share p
from the target), and the new parameters are the sample mean and the sample variance of
that batch.  Modes:

  replacement  — a fresh batch every generation; the mean is pinned to the target (Prop. 1, 3)
  mean_free    — the mean is estimated too, so it drifts as well (Prop. 1(ii))
  unbiased     — replacement with the unbiased sample variance (Prop. 2)
  accum        — the batch is the whole pool of every synthetic generation drawn so far plus
                 a one-off real anchor of N_r samples (Prop. 4)
  inflow       — the pool grows by m_s synthetic and q m_s fresh real samples per generation
  gate         — replacement in which a share v of the synthetic samples is audited and, if the
                 detector fires (probability kappa_det for an audited sample), replaced by a
                 fresh real sample (Prop. 5)

Everything is vectorised over seeds: one numpy call per generation.  The simulator never
calls the recursion or the drift algebra of `theory.py`; the only thing it takes from that
module is the target's quantile (by bisection), so an agreement is evidence and not a
tautology.
"""

from __future__ import annotations

import math
from typing import Dict

import numpy as np

import theory as th
from theory import DataParams


def draw_target(rng: np.random.Generator, shape, d: DataParams) -> np.ndarray:
    """Draw from the target distribution (centred at 0, variance sig2)."""
    if d.target == "gauss":
        return rng.normal(0.0, math.sqrt(d.sig2), size=shape)
    if d.target == "mixture":
        # (1-w) N(0, sig2) + w N(0, sig2 mix_scale^2): same scale, heavy tail
        pick = rng.random(shape) < d.mix_w
        big = rng.normal(0.0, math.sqrt(d.sig2) * d.mix_scale, size=shape)
        small = rng.normal(0.0, math.sqrt(d.sig2), size=shape)
        return np.where(pick, big, small)
    if d.target == "t":
        z = rng.standard_t(d.t_df, size=shape)
        z = z / math.sqrt(d.t_df / (d.t_df - 2.0))
        return z * math.sqrt(d.sig2)
    raise ValueError(d.target)


def _shape_moments(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    mu = x.mean(axis=1, keepdims=True)
    sd = x.std(axis=1, ddof=0, keepdims=True) + 1e-12
    z = (x - mu) / sd
    return (z ** 3).mean(axis=1), (z ** 4).mean(axis=1)


def simulate(mode: str, d: DataParams, T: int, S: int = 30,
             v_gate: float = 0.0, kappa_det: float = 1.0,
             N_r: int = 100, m_s: int = 100, q: float = 0.25,
             tail_alpha: float = 1e-3) -> Dict[str, np.ndarray]:
    """Run one condition; every returned array is (T, S) unless noted."""
    rng = np.random.default_rng(d.seed)
    m = d.m
    var = np.full(S, d.v0)
    mu = np.full(S, d.mu0)
    out_var = np.empty((T, S))
    out_mu = np.empty((T, S))
    out_tail = np.empty((T, S))
    out_kurt = np.empty((T, S))
    out_skew = np.empty((T, S))
    q_target = th.target_quantile(tail_alpha, d.sig2, d.target, d.mix_w, d.mix_scale, d.t_df)

    pool = None
    if mode in ("accum", "inflow"):
        N_r = int(N_r)
        pool = draw_target(rng, (S, N_r), d) if N_r > 0 else np.zeros((S, 0))
        if N_r > 0:
            var = np.full(S, d.sig2)      # generation 0 is trained on the real anchor
            mu = np.full(S, d.mu0)

    for t in range(T):
        if mode in ("replacement", "mean_free", "unbiased", "gate"):
            n_r_real = int(round(d.p * m))
            n_syn = m - n_r_real
            syn = rng.normal(0.0, 1.0, size=(S, n_syn)) * np.sqrt(var)[:, None] + mu[:, None]
            if mode == "gate":
                # two-stage audit: a share v_gate of the synthetic samples is inspected, and a
                # fired detector (probability kappa_det) replaces the inspected sample by a
                # fresh real one.  Replacing every audited sample (the old behaviour) made
                # kappa_det dead code and made this condition identical to gate_0p50.
                n_audit = rng.binomial(n_syn, float(min(max(v_gate, 0.0), 1.0)), size=S)
                kdet = float(min(max(kappa_det, 0.0), 1.0))
                if kdet >= 1.0:
                    n_replace = n_audit
                else:
                    n_replace = rng.binomial(n_audit, kdet)
                max_replace = int(n_replace.max()) if S else 0
                real = draw_target(rng, (S, n_r_real + max_replace), d)
                # the detected synthetic samples are replaced by fresh real samples
                slot = np.arange(n_syn)[None, :] >= (n_syn - n_replace[:, None])
                extra = np.zeros((S, n_syn))
                for s in range(S):
                    k = int(n_replace[s])
                    if k:
                        extra[s, n_syn - k:] = real[s, n_r_real:n_r_real + k]
                syn = np.where(slot, extra, syn)
                x = np.concatenate([syn, real[:, :n_r_real]], axis=1)
            else:
                real = draw_target(rng, (S, n_r_real), d)
                x = np.concatenate([syn, real], axis=1)
            if mode in ("replacement", "gate"):
                var = x.var(axis=1, ddof=0)
            elif mode == "unbiased":
                var = x.var(axis=1, ddof=1)
            else:  # mean_free
                mu = x.mean(axis=1)
                var = x.var(axis=1, ddof=0)
        else:
            syn = rng.normal(0.0, 1.0, size=(S, m_s)) * np.sqrt(var)[:, None] + mu[:, None]
            if mode == "inflow":
                n_new = int(round(q * m_s))
                pool = np.concatenate([pool, syn, draw_target(rng, (S, n_new), d)], axis=1)
            else:
                pool = np.concatenate([pool, syn], axis=1)
            var = pool.var(axis=1, ddof=0)
            mu = pool.mean(axis=1)
        out_var[t] = var
        out_mu[t] = mu
        # model tail mass at the target's quantile, implied by the measured variance
        out_tail[t] = 1.0 - 0.5 * (1.0 + np.vectorize(math.erf)(
            (q_target - mu) / (np.sqrt(var) * math.sqrt(2.0))))
        probe = rng.normal(0.0, 1.0, size=(S, 400)) * np.sqrt(var)[:, None] + mu[:, None]
        out_skew[t], out_kurt[t] = _shape_moments(probe)
    res = {"var": out_var, "mu": out_mu, "tail": out_tail, "kurt": out_kurt,
           "skew": out_skew}
    if mode in ("accum", "inflow") and pool is not None:
        res["pool_share"] = np.array([N_r / max(1, N_r + (t + 1) * m_s)for t in range(T)])
    return res


def summarise(x: np.ndarray, B: int = 400) -> Dict[str, float]:
    """Mean with a percentile bootstrap interval over seeds."""
    arr = np.asarray(x, dtype=float).ravel()
    mean = float(arr.mean())
    if arr.size < 3:
        return {"mean": mean, "lo": mean, "hi": mean}
    rng = np.random.default_rng(12345)
    boot = rng.choice(arr, size=(B, arr.size), replace=True).mean(axis=1)
    return {"mean": mean, "lo": float(np.percentile(boot, 2.5)),
            "hi": float(np.percentile(boot, 97.5))}


def fitted_log_slope(var_hist: np.ndarray, t0: int = 5, t1: int | None = None) -> np.ndarray:
    """Per-seed least-squares slope of ln v_t against ln t over [t0, t1)."""
    T = var_hist.shape[0]
    t1 = T if t1 is None else t1
    t = np.log(np.arange(t0, t1, dtype=float))
    y = np.log(np.maximum(var_hist[t0:t1], 1e-300))
    tc = t - t.mean()
    yc = y - y.mean(axis=0, keepdims=True)
    return (tc[:, None] * yc).sum(axis=0) / (tc ** 2).sum()


def fitted_exp_slope(var_hist: np.ndarray, t0: int = 1, t1: int | None = None) -> np.ndarray:
    """Per-seed least-squares slope of ln v_t against t (geometric collapse rate)."""
    T = var_hist.shape[0]
    t1 = T if t1 is None else t1
    t = np.arange(t0, t1, dtype=float)
    y = np.log(np.maximum(var_hist[t0:t1], 1e-300))
    tc = t - t.mean()
    yc = y - y.mean(axis=0, keepdims=True)
    return (tc[:, None] * yc).sum(axis=0) / (tc ** 2).sum()
