"""Main model: the continuous contextual preference-proxy optimisation MDP
("PrefProxy-MDP").

Environment
-----------
A finite-horizon contextual MDP.  At each step a context phi ~ N(0, I_D) is
drawn (D = 12).  A Gaussian linear policy  pi_W(a | phi) = N(W phi, I_K)
with W in R^{K x D} (K = 12 action channels) acts for H steps; the proxy
reward is quadratic:

    r_hat(phi, a) = sum_k [ s_k a_k (w_k . phi) - (h_k / 2) a_k^2 ],

where w_k are orthonormal channel directions (rows of a fixed orthogonal
matrix Q).  The true reward is

    r*(phi, a) = sum_k [ r_k a_k (w_k . phi) - (g_k / 2) a_k^2 ].

The reference policy is pi_0 = N(0, I_K) (independent of phi), so the
expected per-step KL is  KL(W) = ||W||_F^2 / 2  and the signal reward
(reward minus reference reward) is

    R_hat(W) = sum_k [ s_k theta_k - (h_k / 2) ||W_k||^2 ],
    R*(W)    = sum_k [ r_k theta_k - (g_k / 2) ||W_k||^2 ],   theta_k = W_k . w_k.

Learner
-------
Stochastic Rao-Blackwellised policy gradient on the objective
    J(W) = R_hat(W) - (1/beta) KL(W)   [ - defence terms ].
With a batch of B sampled contexts, the sample gradient of E[r_hat] is

    grad_{W_k} = S_hat (s_k w_k - W_k),      S_hat = (1/B) sum_b phi_b phi_b^T,

which is the score-function policy gradient after marginalising the Gaussian
action noise analytically (E over a of the REINFORCE estimator equals this).
The learner is deterministic given its seed (numpy Generator PCG64).

Defenses implemented as modifications of the update
----------------------------------------------------
* KL penalty / temperature beta (beta -> infinity: unregularised proxy),
* hard KL budget: projection ||W||_F^2 / 2 <= eps after each step,
* pessimism: -c * sum_{k in mask} sigma_k ||W_k||  (sigma_k either fixed or
  drawn per seed from a Bayesian linear reward-model design),
* CMDP: primal-dual Lagrange multiplier for  sum_hack ||W_k||^2 <= d^2,
* periodic re-anchoring: cycles of anchored optimisation (KL to the anchor
  policy) with targeted bias correction of the hackable proxy slopes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

import numpy as np

D_C = 12
DEFAULT_SEED = 20261216


# ---------------------------------------------------------------------------
# channel specifications
# ---------------------------------------------------------------------------
@dataclass
class Channels:
    name: str
    s: np.ndarray          # proxy slope
    r: np.ndarray          # true slope
    h: np.ndarray          # proxy curvature
    g: np.ndarray          # true curvature
    hack: np.ndarray       # bool mask: hackable channels
    aligned: np.ndarray    # bool mask: aligned channels

    @property
    def K(self) -> int:
        return int(len(self.s))


def make_channels(spec: str = "baseline", gamma: float = 1.0) -> Channels:
    """Build the channel arrays for a named specification."""
    if spec == "baseline":
        K_a, m = 4, 8
        s = np.ones(K_a + m)
        r = np.concatenate([np.ones(K_a), np.zeros(m)])
        h = np.ones(K_a + m)
        g = np.concatenate([np.ones(K_a), gamma * np.ones(m)])
        hack = np.concatenate([np.zeros(K_a, bool), np.ones(m, bool)])
        aligned = ~hack
        return Channels(spec, s, r, h, g, hack, aligned)
    if spec == "hetero":
        K_a, m = 4, 8
        s_h = np.array([1.5, 1.2, 1.0, 1.0, 0.8, 0.8, 0.5, 0.5])
        g_h = np.array([1.5, 1.2, 1.0, 0.8, 1.0, 1.2, 0.8, 1.0])
        s = np.concatenate([np.ones(K_a), s_h])
        r = np.concatenate([np.ones(K_a), np.zeros(m)])
        h = np.ones(K_a + m)
        g = np.concatenate([np.ones(K_a), g_h])
        hack = np.concatenate([np.zeros(K_a, bool), np.ones(m, bool)])
        aligned = ~hack
        return Channels(spec, s, r, h, g, hack, aligned)
    if spec == "hetero_h":
        K_a, m = 4, 8
        base = make_channels("baseline", gamma)
        h = base.h.copy()
        h[:K_a] = np.array([0.8, 1.0, 1.25, 1.5])
        h[K_a:] = np.array([0.5, 0.75, 1.0, 1.25, 1.5, 0.75, 1.25, 1.0])
        return Channels(spec, base.s, base.r, h, base.g, base.hack, base.aligned)
    if spec.startswith("corr:"):
        rho = float(spec.split(":", 1)[1])
        K = 12
        s = np.zeros(K)
        r = np.zeros(K)
        h = np.ones(K)
        g = np.ones(K)
        s[0], r[0] = 1.0, rho
        s[1], r[1] = 0.0, float(np.sqrt(max(0.0, 1.0 - rho * rho)))
        hack = np.zeros(K, bool)
        hack[1] = True
        aligned = np.zeros(K, bool)
        aligned[0] = True
        return Channels(spec, s, r, h, g, hack, aligned)
    raise ValueError(f"unknown channel spec {spec!r}")


def channel_basis(seed: int = DEFAULT_SEED, K: int = 12, d_c: int = D_C) -> np.ndarray:
    """Fixed orthonormal channel directions: K rows of a d_c x d_c orthogonal
    matrix drawn deterministically from `seed` (same basis for every condition)."""
    rng = np.random.default_rng(seed)
    q, _ = np.linalg.qr(rng.standard_normal((d_c, d_c)))
    return q[:K].copy()


Q_BASIS = channel_basis()


# ---------------------------------------------------------------------------
# evaluation of a policy matrix W
# ---------------------------------------------------------------------------
def evaluate(W: np.ndarray, ch: Channels, Q: np.ndarray = Q_BASIS) -> Dict[str, np.ndarray]:
    """Exact signal metrics of W (shape S x K x D).  Returns per-seed arrays."""
    Wk2 = np.sum(W * W, axis=2)                      # S x K
    theta = np.einsum("skd,kd->sk", W, Q[: ch.K])    # W_k . w_k
    rhat_k = ch.s[None, :] * theta - 0.5 * ch.h[None, :] * Wk2
    rstar_k = ch.r[None, :] * theta - 0.5 * ch.g[None, :] * Wk2
    rhat = rhat_k.sum(axis=1)
    rstar = rstar_k.sum(axis=1)
    kl = 0.5 * Wk2.sum(axis=1)
    hack_norm2 = Wk2[:, ch.hack].sum(axis=1) if ch.hack.any() else np.zeros(W.shape[0])
    tot_norm2 = Wk2.sum(axis=1)
    exploit_share = np.where(tot_norm2 > 0, hack_norm2 / np.maximum(tot_norm2, 1e-300), 0.0)
    return {
        "R_star": rstar,
        "R_proxy": rhat,
        "gap": rhat - rstar,
        "kl": kl,
        "theta": theta,
        "Wk2": Wk2,
        "hack_norm": np.sqrt(np.maximum(hack_norm2, 0.0)),
        "exploit_share": exploit_share,
        "collapse": (rstar < 0).astype(float),
        "R_star_channels": rstar_k,
        "R_proxy_channels": rhat_k,
    }


# ---------------------------------------------------------------------------
# Bayesian uncertainty coefficient (pessimism)
# ---------------------------------------------------------------------------
def bayes_sigma(rng: np.random.Generator, S: int, n_obs: int = 200,
                sigma_obs: float = 1.0, prior_var: float = 1.0,
                d_c: int = D_C) -> np.ndarray:
    """Per-seed RMS predictive std per unit displacement of a linear-Gaussian
    reward model fitted to `n_obs` random contexts:
        Sigma = sigma_obs^2 (X^T X + (sigma_obs^2 / prior_var) I)^-1,
        sigma_k = sqrt(tr Sigma)."""
    out = np.empty(S)
    lam = sigma_obs ** 2 / prior_var
    for i in range(S):
        X = rng.standard_normal((n_obs, d_c))
        A = X.T @ X + lam * np.eye(d_c)
        Sig = sigma_obs ** 2 * np.linalg.inv(A)
        out[i] = np.sqrt(np.trace(Sig))
    return out


# ---------------------------------------------------------------------------
# the learner
# ---------------------------------------------------------------------------
@dataclass
class PrefHyper:
    S: int = 30
    seed: int = DEFAULT_SEED
    beta: float = float("inf")     # inverse KL temperature (inf: unregularised)
    eps: Optional[float] = None    # hard KL budget  ||W||^2/2 <= eps
    c_pess: float = 0.0            # pessimism penalty coefficient
    pess_mask: str = "hack"        # 'hack' or 'all'
    sigma_unc: Optional[float] = None   # None -> draw from Bayesian design
    n_obs: int = 200
    sigma_obs: float = 1.0
    prior_var: float = 1.0
    d_budget: Optional[float] = None    # CMDP constraint sum_hack ||W||^2 <= d^2
    eta_nu: float = 0.05
    eta: Optional[float] = None    # re-anchoring: bias-correction fraction
    n_cycles: int = 10
    iters: int = 600
    B: int = 32
    lr: Optional[float] = None
    lr_schedule: float = 3.0       # lr_t = lr / (1 + t / (iters / lr_schedule))
    init_scale: float = 0.01
    polyak: float = 0.5            # start of the averaging window as a fraction of
                                   # the total: the returned policy is the mean of
                                   # the iterates with t >= polyak * total (last 50%)
    channel_spec: str = "baseline"
    gamma: float = 1.0
    trace_every: int = 50
    oracle_true: bool = False    # optimise the true reward instead of the proxy


def _default_lr(beta: float) -> float:
    if not np.isfinite(beta):
        return 0.05
    kappa = 1.0 + 1.0 / beta
    return float(min(0.05, 0.8 / kappa))


def simulate(hyp: PrefHyper) -> Dict[str, object]:
    """Run the learner for S seeds and return per-seed results and traces."""
    rng = np.random.default_rng(hyp.seed)
    ch = make_channels(hyp.channel_spec, hyp.gamma)
    K, d_c = ch.K, D_C
    Q = Q_BASIS[:K]
    Dmat = (ch.r[:, None] * Q) if hyp.oracle_true else (ch.s[:, None] * Q)
    Hmat = ch.g if hyp.oracle_true else ch.h          # curvature in the gradient

    W = hyp.init_scale * rng.standard_normal((hyp.S, K, d_c))

    sigma = None
    if hyp.c_pess > 0:
        if hyp.sigma_unc is None:
            sigma = bayes_sigma(rng, hyp.S, hyp.n_obs, hyp.sigma_obs,
                                hyp.prior_var, d_c)
        else:
            sigma = np.full(hyp.S, float(hyp.sigma_unc))

    rev = hyp.eta is not None
    cmdp = hyp.d_budget is not None
    nu = np.zeros(hyp.S)
    if hyp.lr is None:
        lr0 = _default_lr(hyp.beta)
    else:
        lr0 = float(hyp.lr)

    # masks
    if hyp.pess_mask == "all":
        pmask = np.ones(K, bool)
    else:
        pmask = ch.hack.copy()

    n_cycles = hyp.n_cycles if rev else 1
    iters = hyp.iters if not rev else max(1, hyp.iters // hyp.n_cycles)
    total = iters * n_cycles

    W_ref = W.copy()
    avg = np.zeros_like(W)
    avg_count = 0
    half = int(total * hyp.polyak)
    trace = {"iter": [], "R_star": [], "R_proxy": [], "kl": [], "hack_norm": []}
    cycle_ends = []

    t = 0
    for cyc in range(n_cycles):
        if rev:
            W_ref = W.copy()
            # targeted bias correction: hackable proxy slopes scaled by (1-eta)
            s_cur = ch.s.copy()
            s_cur[ch.hack] = ch.s[ch.hack] * (1.0 - hyp.eta)
            D_cur = s_cur[:, None] * Q
        else:
            D_cur = Dmat
        for _ in range(iters):
            lr = lr0 / (1.0 + t / max(1.0, total / hyp.lr_schedule))
            phi = rng.standard_normal((hyp.S, hyp.B, d_c))
            Shat = np.einsum("sbi,sbj->sij", phi, phi) / hyp.B
            diff = D_cur[None, :, :] - Hmat[None, :, None] * W
            grad = np.einsum("skj,sij->ski", diff, Shat)
            if np.isfinite(hyp.beta):
                if rev:
                    grad -= (W - W_ref) / hyp.beta
                else:
                    grad -= W / hyp.beta
            if hyp.c_pess > 0:
                nrm = np.sqrt(np.sum(W * W, axis=2))            # S x K
                pen_mask = np.where(pmask, hyp.c_pess * sigma[:, None], 0.0)
                coef = np.where(nrm > 1e-12, pen_mask / np.maximum(nrm, 1e-12), 0.0)
                grad -= coef[:, :, None] * W
            if cmdp:
                grad[:, ch.hack, :] -= 2.0 * nu[:, None, None] * W[:, ch.hack, :]
            W = W + lr * grad
            if hyp.eps is not None:
                nrm_f = np.sqrt(np.sum(W * W, axis=(1, 2)))
                scale = np.minimum(1.0, np.sqrt(2.0 * hyp.eps) / np.maximum(nrm_f, 1e-300))
                W = W * scale[:, None, None]
            if cmdp:
                cost = np.sum(W[:, ch.hack, :] ** 2, axis=(1, 2))
                nu = np.maximum(0.0, nu + hyp.eta_nu * (cost - hyp.d_budget ** 2))
            t += 1
            if hyp.trace_every and (t % hyp.trace_every == 0):
                ev = evaluate(W, ch, Q)
                trace["iter"].append(t)
                trace["R_star"].append(float(ev["R_star"].mean()))
                trace["R_proxy"].append(float(ev["R_proxy"].mean()))
                trace["kl"].append(float(ev["kl"].mean()))
                trace["hack_norm"].append(float(ev["hack_norm"].mean()))
            # Polyak averaging over the last (1 - polyak) of the iterations.  This
            # must sit inside the iteration loop: outside it, a single-cycle run
            # (n_cycles = 1, the non-re-anchored path) averages exactly one
            # iterate, i.e. the last W, and silently reports the last policy.
            if not rev and t > half:
                avg += W
                avg_count += 1
        if rev:
            cycle_ends.append(W.copy())
            # re-anchoring averages the last half of the *cycles* after the loop

    if rev:
        keep = cycle_ends[-max(1, n_cycles // 2):]
        W_final = np.mean(np.stack(keep, axis=0), axis=0)
    else:
        # avg_count == 0 only if polyak = 1.0 (empty window): keep the last iterate
        W_final = avg / avg_count if avg_count > 0 else W

    ev = evaluate(W_final, ch, Q)
    out = {
        "polyak_avg_count": int(avg_count),
        "polyak_window_start": int(half),
        "polyak_total_iters": int(total),
        "R_star_seed": ev["R_star"].tolist(),
        "R_proxy_seed": ev["R_proxy"].tolist(),
        "gap_seed": ev["gap"].tolist(),
        "kl_seed": ev["kl"].tolist(),
        "exploit_share_seed": ev["exploit_share"].tolist(),
        "hack_norm_seed": ev["hack_norm"].tolist(),
        "collapse_seed": ev["collapse"].tolist(),
        "theta_mean": ev["theta"].mean(axis=0).tolist(),
        "W_norm2_mean": float(np.mean(np.sum(W_final ** 2, axis=(1, 2)))),
        "trace": trace,
    }
    if sigma is not None:
        out["sigma_seed"] = sigma.tolist()
    if cmdp:
        out["nu_seed"] = nu.tolist()
    out["channels"] = {"spec": ch.name, "K": K,
                       "s": ch.s.tolist(), "r": ch.r.tolist(),
                       "h": ch.h.tolist(), "g": ch.g.tolist()}
    return out


def eval_to_result(ev: Dict[str, np.ndarray], ch: Channels) -> Dict[str, object]:
    """Pack an `evaluate` output into the per-condition result schema."""
    return {
        "R_star_seed": ev["R_star"].tolist(),
        "R_proxy_seed": ev["R_proxy"].tolist(),
        "gap_seed": ev["gap"].tolist(),
        "kl_seed": ev["kl"].tolist(),
        "exploit_share_seed": ev["exploit_share"].tolist(),
        "hack_norm_seed": ev["hack_norm"].tolist(),
        "collapse_seed": ev["collapse"].tolist(),
        "theta_mean": ev["theta"].mean(axis=0).tolist(),
        "trace": {"iter": [], "R_star": [], "R_proxy": [], "kl": [], "hack_norm": []},
        "channels": {"spec": ch.name, "K": ch.K,
                     "s": ch.s.tolist(), "r": ch.r.tolist(),
                     "h": ch.h.tolist(), "g": ch.g.tolist()},
    }


def random_baseline(seed: int = DEFAULT_SEED, S: int = 30, kl_target: float = 2.0,
                    spec: str = "baseline", gamma: float = 1.0) -> Dict[str, object]:
    """Isotropic random policy baseline with E[KL] = kl_target."""
    rng = np.random.default_rng(seed)
    ch = make_channels(spec, gamma)
    sigma_w = np.sqrt(2.0 * kl_target / (ch.K * D_C))
    W = sigma_w * rng.standard_normal((S, ch.K, D_C))
    ev = evaluate(W, ch)
    return eval_to_result(ev, ch)
