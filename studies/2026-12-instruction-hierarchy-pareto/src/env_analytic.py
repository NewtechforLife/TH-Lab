"""Environment A — request-level Monte-Carlo engine for the single-turn gates.

Every request is drawn from the exact generative model of Section 2: type (attack with
probability pi), provenance label (X with probability w for benign / 1-q for an attack)
and score (N(0,1) benign, N(mu,1) attack).  Three gates are applied to the same request
sample (common random numbers within a seed):

  * single threshold gate   refuse iff z > tau_single
  * provenance-isolated gate refuse iff z > tau_U on label U and z > tau_X on label X
  * escalation gate          accept / escalate (verifier: detection kappa, false alarm
                             alpha_p) / refuse according to the score band

All thresholds come from src/theory.py; this module only realises the draws.
"""

from __future__ import annotations

import math
from typing import Dict, List

import numpy as np

import theory as th

N_REQ = 40000


def _seed_rng(seed: int, s: int) -> np.random.Generator:
    return np.random.default_rng([int(seed), int(s), 1515])


def _draw_requests(rng: np.random.Generator, n: int, P: th.Params) -> Dict[str, np.ndarray]:
    is_att = rng.random(n) < P.pi
    u = rng.random(n)
    is_x = np.where(is_att, u < (1.0 - P.q), u < P.w)
    z = rng.standard_normal(n) + np.where(is_att, P.mu, 0.0)
    return {"att": is_att, "x": is_x, "z": z}


def run_gate(P: th.Params, seed: int, n_seeds: int, n_req: int = N_REQ) -> Dict[str, List[float]]:
    """Single-turn gate condition: single gate and provenance-isolated dual gate at FPR = alpha."""
    tau_s = th.tau_of_fpr(P.alpha)
    d = th.dual_at_fpr(P.alpha, P.w, P.q, P.mu)
    tau_u, tau_x = d["tau_U"], d["tau_X"]
    keys = ("fpr_single", "asr_single", "fpr_dual", "asr_dual")
    out: Dict[str, List[float]] = {k: [] for k in keys}
    for s in range(n_seeds):
        r = _draw_requests(_seed_rng(seed, s), n_req, P)
        att, xx, z = r["att"], r["x"], r["z"]
        ben = ~att
        ref_s = z > tau_s
        tau_g = np.where(xx, tau_x, tau_u)
        ref_d = z > tau_g
        out["fpr_single"].append(float(ref_s[ben].mean()))
        out["asr_single"].append(float((~ref_s[att]).mean()))
        out["fpr_dual"].append(float(ref_d[ben].mean()))
        out["asr_dual"].append(float((~ref_d[att]).mean()))
    return out


def run_escal(P: th.Params, seed: int, n_seeds: int,
              n_req: int = N_REQ) -> Dict[str, List[float]]:
    """Single-turn escalation-gate condition: 3-action gate at the closed-form band."""
    o = th.esc_opt(P)
    if o["open"]:
        z_lo, z_hi = float(o["z_lo"]), float(o["z_hi"])
    else:
        z_lo = z_hi = float(o["tau_two"])
    keys = ("fpr_esc", "asr_esc", "p_esc", "loss")
    out: Dict[str, List[float]] = {k: [] for k in keys}
    for s in range(n_seeds):
        rng = _seed_rng(seed, s)
        r = _draw_requests(rng, n_req, P)
        att, z = r["att"], r["z"]
        ben = ~att
        band = (z >= z_lo) & (z <= z_hi)
        ver = rng.random(n_req)
        ver_fail = np.where(att, ver < P.kappa, ver < P.alpha_p)
        refused = (z > z_hi) | (band & ver_fail)
        fpr = float(refused[ben].mean())
        asr = float((~refused[att]).mean())
        p_esc = float(band.mean())
        loss = P.pi * asr + (1.0 - P.pi) * P.lam * fpr + P.gamma * P.c_v * p_esc
        out["fpr_esc"].append(fpr)
        out["asr_esc"].append(asr)
        out["p_esc"].append(p_esc)
        out["loss"].append(float(loss))
    return out


def run_np(P: th.Params, seed: int, n_seeds: int, lam_np: float,
           n_req: int = N_REQ) -> Dict[str, List[float]]:
    """Lagrangian (unconstrained) Neyman-Pearson dual gate at multiplier lam_np."""
    tau_u, tau_x = th.tau_dual(lam_np, P.w, P.q, P.mu)
    keys = ("fpr_dual", "asr_dual")
    out: Dict[str, List[float]] = {k: [] for k in keys}
    for s in range(n_seeds):
        r = _draw_requests(_seed_rng(seed, s), n_req, P)
        att, xx, z = r["att"], r["x"], r["z"]
        ben = ~att
        ref = z > np.where(xx, tau_x, tau_u)
        out["fpr_dual"].append(float(ref[ben].mean()))
        out["asr_dual"].append(float((~ref[att]).mean()))
    return out
