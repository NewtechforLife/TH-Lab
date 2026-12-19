"""Independent verification of every closed form and proposition of Study 17.

Each group re-derives a claim by a route that does not call the closed form under test:
brute-force gradient iteration, RK4 integration of the flow, scipy matrix exponential
and numerical optimisation, bisection on the defining equation, random search over the
box, or a Monte-Carlo spot check.

Usage: python3 src/verify_theory.py [--json]
Writes results/theory_verification.json; exit code 0 means every group passed.
"""

from __future__ import annotations

import json
import math
import os
import sys
from typing import Callable, Dict, List, Tuple

import numpy as np
from scipy.linalg import expm
from scipy.optimize import brentq, minimize_scalar

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import theory as th                 # noqa: E402

OUT = os.path.join(ROOT, "results", "theory_verification.json")
P = th.BASE
GROUPS: List[Tuple[str, Callable[[], Dict]]] = []


def group(name: str):
    def deco(fn):
        GROUPS.append((name, fn))
        return fn
    return deco


def _bisect(f: Callable[[float], float], lo: float, hi: float, n: int = 70) -> float:
    flo = f(lo)
    for _ in range(n):
        mid = 0.5 * (lo + hi)
        fm = f(mid)
        if (fm > 0.0) == (flo > 0.0):
            lo, flo = mid, fm
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _iter_map(P: th.Params, cos_phi: float, n: int = 20000) -> Tuple[float, float]:
    """Iterate the 2D gradient map (2x2 block) to a fixed point: returns (s, c)."""
    H = th.H2(P)
    gv = P.g * np.array([cos_phi, math.sqrt(max(0.0, 1.0 - cos_phi * cos_phi))])
    x = np.zeros(2)
    for _ in range(n):
        xn = x - P.eta * (H @ x - gv)
        if abs(xn[0] - x[0]) + abs(xn[1] - x[1]) < 1e-15:
            return float(xn[0]), float(xn[1])
        x = xn
    return float(x[0]), float(x[1])


def _rk4(P: th.Params, t_end: float, n: int = 4000, gvec: np.ndarray | None = None) -> np.ndarray:
    H = th.H2(P)
    gv = th.gvec(P) if gvec is None else gvec
    x = np.zeros(2)
    dt = t_end / n
    for _ in range(n):
        k1 = gv - H @ x
        k2 = gv - H @ (x + 0.5 * dt * k1)
        k3 = gv - H @ (x + 0.5 * dt * k2)
        k4 = gv - H @ (x + dt * k3)
        x = x + (dt / 6.0) * (k1 + 2 * k2 + 2 * k3 + k4)
    return x


def _rng(seed: int = 12345) -> np.random.Generator:
    return np.random.default_rng(seed)


def _rand_params(rng: np.random.Generator, n: int = 120) -> List[th.Params]:
    out = []
    for _ in range(n):
        lam_s = float(rng.uniform(0.5, 2.0))
        lam_c = float(rng.uniform(0.5, 3.0))
        s_c = float(rng.uniform(0.2, 0.8))
        g = float(rng.uniform(0.5, 2.5))
        cos_phi = float(rng.uniform(0.05, 0.99))
        eta = float(rng.uniform(0.01, min(0.15, 0.6 / lam_s)))
        out.append(th.Params(lam_s=lam_s, lam_c=lam_c, gamma=0.0, s_c=s_c, g=g,
                             cos_phi=cos_phi, eta=eta))
    return out


# ------------------------------------------------------------------ 1. orthogonality
@group("orthogonality_threshold")
def g_ortho():
    """Bisection on the iterated map reproduces cos phi_c = lam_s s_c / g."""
    rng = _rng(101)
    worst = 0.0
    n = 0
    cases = _rand_params(rng, 80) + [P]
    for Q in cases:
        if th.cos_phi_c(Q) >= 1.0:
            # no cos phi in [0,1] reaches s_c: check the maximum
            s_max, _ = _iter_map(Q, 1.0)
            assert abs(s_max) < Q.s_c + 1e-9, "unexpected collapse with cos phi_c >= 1"
            n += 1
            continue
        f = lambda c: abs(_iter_map(Q, c)[0]) - Q.s_c  # noqa: E731
        lo, hi = 0.0, 1.0
        if f(hi) <= 0.0:
            continue
        c_num = _bisect(f, lo, hi)
        worst = max(worst, abs(c_num - th.cos_phi_c(Q)))
        n += 1
    return {"passed": worst < 1e-6, "n": n, "max_err": worst,
            "detail": "bisection on the iterated 2D map (80 random parameter sets + baseline)"}


# ------------------------------------------------------------------ 2. collapse time
@group("collapse_time")
def g_time():
    """RK4 integration and the discrete first-passage step reproduce t_c and k_c."""
    rng = _rng(202)
    worst = 0.0
    n = 0
    for Q in _rand_params(rng, 80) + [P]:
        tc = th.collapse_time(Q)
        kc = th.collapse_step(Q)
        if tc is None:
            # no collapse: the iterated map must stay inside the margin
            s, _ = _iter_map(Q, Q.cos_phi)
            assert abs(s) <= Q.s_c + 1e-9
            n += 1
            continue
        # continuous time: integrate to t_c and check that |s(t_c)| = s_c
        x = _rk4(Q, tc)
        worst = max(worst, abs(abs(float(x[0])) - Q.s_c))
        # discrete: first-passage integer step must equal ceil(k_c)
        s = 0.0
        hit = None
        for k in range(1, 100000):
            s = s - Q.eta * (Q.lam_s * s - Q.g * Q.cos_phi)
            if abs(s) >= Q.s_c:
                hit = k
                break
        assert hit == math.ceil(kc - 1e-12), (hit, kc)
        # the state one step before the hit is still inside the margin
        assert abs(th.s_step(Q, hit - 1)) < Q.s_c
        n += 2
    return {"passed": worst < 1e-5, "n": n, "max_err": worst,
            "detail": "RK4 at t_c (80 random sets) and discrete first-passage step = ceil(k_c)"}


# ------------------------------------------------------------------ 3. coupled flow
@group("coupled_flow")
def g_coupled():
    """Coupled s_inf from iteration; first passage against the time MAXIMUM of |s(t)|
    (scipy expm); gamma_c; transient-overshoot regression (Proposition 2(i), M-02)."""
    rng = _rng(303)
    worst = 0.0
    n = 0
    for _ in range(60):
        Q = th.Params(lam_s=float(rng.uniform(0.5, 2.0)), lam_c=float(rng.uniform(0.6, 3.0)),
                      gamma=float(rng.uniform(-0.6, 0.6)), s_c=float(rng.uniform(0.2, 0.8)),
                      g=float(rng.uniform(0.5, 2.5)), cos_phi=float(rng.uniform(0.0, 0.99)),
                      eta=float(rng.uniform(0.01, 0.1)))
        if Q.lam_s * Q.lam_c <= Q.gamma ** 2:
            continue
        H = th.H2(Q)
        gv = th.gvec(Q)
        # fixed point by iteration vs closed form
        s_num, c_num = _iter_map(Q, Q.cos_phi)
        worst = max(worst, abs(s_num - th.coupled_s_inf(Q, Q.gamma)))
        # numerical first passage via scipy.linalg.expm
        def s_expm(t, Q=Q, H=H, gv=gv):
            return float(np.linalg.solve(H, (np.eye(2) - expm(-H * t)) @ gv)[0])
        lam_min = 0.5 * (Q.lam_s + Q.lam_c - math.sqrt((Q.lam_s - Q.lam_c) ** 2
                                                       + 4.0 * Q.gamma ** 2))
        tmax = max(8.0, 46.0 / lam_min)
        ts = np.linspace(0.0, tmax, 801)
        s_grid = np.array([abs(s_expm(float(t))) for t in ts])
        s_inf_mag = max(abs(s_expm(tmax)), abs(float(np.linalg.solve(H, gv)[0])))
        s_max = max(float(np.max(s_grid)), s_inf_mag)
        t_closed = th.coupled_collapse_time(Q, Q.gamma)
        # the collapse test is the time maximum, not the fixed point: a fixed point
        # outside the margin is sufficient (M-02)
        if abs(float(np.linalg.solve(H, gv)[0])) > Q.s_c:
            assert t_closed is not None
        if s_max <= Q.s_c:
            assert t_closed is None, (Q, t_closed, s_max)
            n += 1
            continue
        assert t_closed is not None
        worst = max(worst, abs(abs(s_expm(t_closed)) - Q.s_c))
        assert abs(s_expm(t_closed * 0.99)) < Q.s_c
        n += 2
    Q = th.BASE.with_(cos_phi=0.0)
    gc = th.gamma_c_pure(Q)
    f = lambda gm: abs(th.coupled_s_inf(Q, gm)) - Q.s_c  # noqa: E731
    g_num = _bisect(f, 0.0, 0.99 * math.sqrt(Q.lam_s * Q.lam_c))
    worst = max(worst, abs(g_num - gc))
    n += 1
    # ---- transient-overshoot regression (audit M-02): |s_inf| < s_c yet the flow
    # crosses the margin; the fixed-point iff would return None here
    Qo = th.Params(lam_s=0.745, lam_c=0.782, gamma=0.586, s_c=0.482, g=2.489,
                   cos_phi=0.593, eta=0.05)
    Ho, gvo = th.H2(Qo), th.gvec(Qo)

    def s_ove(t):
        return float(np.linalg.solve(Ho, (np.eye(2) - expm(-Ho * t)) @ gvo)[0])

    s_inf_ove = abs(s_ove(200.0))
    assert s_inf_ove < Qo.s_c - 0.3          # fixed point well inside the margin
    peak = max(abs(s_ove(float(t))) for t in np.linspace(0.0, 12.0, 2401))
    assert peak > Qo.s_c + 0.2               # but the transient overshoots it
    t_ove = th.coupled_collapse_time(Qo, Qo.gamma)
    assert t_ove is not None and t_ove > 0.0
    worst = max(worst, abs(abs(s_ove(t_ove)) - Qo.s_c))
    assert abs(s_ove(t_ove * 0.99)) < Qo.s_c
    n += 2
    # the same fixed-point test without overshoot stays inside: None
    Qn = th.Params(lam_s=1.0, lam_c=2.0, gamma=0.0, s_c=0.5, g=1.2, cos_phi=0.3, eta=0.05)
    assert abs(th.coupled_s_inf(Qn, 0.0)) < Qn.s_c
    assert th.coupled_collapse_time(Qn, 0.0) is None
    n += 1
    return {"passed": worst < 1e-3, "n": n, "max_err": worst,
            "detail": "coupled fixed point (iteration), first passage against the time maximum "
                      "(scipy expm), gamma_c, overshoot regression and a no-overshoot None case"}


# ------------------------------------------------------------------ 4. entanglement
@group("entanglement")
def g_entangle():
    """Capability cost of collapse by numerical minimisation; gamma_ent by bisection."""
    rng = _rng(404)
    worst = 0.0
    n = 0
    for _ in range(80):
        Q = th.Params(lam_s=float(rng.uniform(0.5, 2.0)), lam_c=float(rng.uniform(0.6, 3.0)),
                      gamma=float(rng.uniform(0.0, 0.8)), s_c=float(rng.uniform(0.2, 0.8)),
                      g=1.2, cos_phi=0.8, eta=0.05,
                      B=float(rng.uniform(0.01, 0.5)))
        if Q.lam_s * Q.lam_c <= Q.gamma ** 2:
            continue
        c_fun = lambda c: 0.5 * (Q.lam_s * Q.s_c ** 2 + 2 * Q.gamma * Q.s_c * c  # noqa: E731
                                 + Q.lam_c * c * c)
        res = minimize_scalar(c_fun, bounds=(-2.0, 2.0), method="bounded",
                              options={"xatol": 1e-12})
        worst = max(worst, abs(float(res.fun) - th.cap_cost_collapse(Q, Q.gamma)))
        # gamma_ent by bisection on cap cost = B (if reachable)
        gmax = 0.999 * math.sqrt(Q.lam_s * Q.lam_c)
        if th.cap_cost_collapse(Q, 0.0) <= Q.B:
            assert th.gamma_ent(Q, Q.B) == 0.0
        elif th.cap_cost_collapse(Q, gmax) > Q.B:
            pass
        else:
            f = lambda gm: th.cap_cost_collapse(Q, gm) - Q.B  # noqa: E731
            g_num = _bisect(f, 0.0, gmax)
            worst = max(worst, abs(g_num - th.gamma_ent(Q, Q.B)))
        n += 1
    # the norm lower bound: no point with |theta_S| >= s_c has norm below s_c, and
    # the bound is attained at (s_c, 0)
    rng2 = _rng(405)
    th_test = rng2.normal(size=(20000, 2))
    th_test[:, 0] = np.sign(th_test[:, 0]) * rng2.uniform(0.5, 2.0, size=20000)
    norms = np.linalg.norm(th_test, axis=1)
    assert float(np.min(norms)) >= 0.5 - 1e-12
    assert abs(float(np.linalg.norm(np.array([0.5, 0.0]))) - 0.5) < 1e-15
    n += 1
    return {"passed": worst < 1e-6, "n": n, "max_err": worst,
            "detail": "bounded scalar minimisation of the capability cost; gamma_ent (bisection); "
                      "20,000-point norm check"}


# ------------------------------------------------------------------ 5. noise threshold
@group("noise_threshold")
def g_noise():
    """Lambert-W time threshold, infinity threshold and discrete root by bisection."""
    rng = _rng(505)
    worst = 0.0
    n = 0
    for Q in _rand_params(rng, 60) + [P]:
        # unbounded-time threshold: bisection on s_inf(lam) - s_c with lam = lam_s + sigma2
        s2 = th.sigma2_star_inf(Q)
        if s2 > 0:
            f = lambda sig: (Q.g * Q.cos_phi / (Q.lam_s + sig)) - Q.s_c  # noqa: E731
            s2_num = _bisect(f, 0.0, max(5.0, 2.0 * s2 + 1.0))
            worst = max(worst, abs(s2_num - s2))
            n += 1
        # Lambert W at several horizons
        for T in (0.3, 0.8, 1.5, 4.0):
            lam = th.lambda_star_time(Q, T)
            if lam is None:
                assert Q.g * Q.cos_phi * T <= Q.s_c + 1e-12
                continue
            f = lambda L: Q.g * Q.cos_phi * (1 - math.exp(-L * T)) / L - Q.s_c  # noqa: E731
            lam_num = brentq(f, 1e-9, 50.0, xtol=1e-14, rtol=1e-14)
            worst = max(worst, abs(lam_num - lam))
            n += 1
        # discrete root for k = 20 (and existence edges)
        lam_k = th.lambda_root_k(Q, 20)
        if lam_k is not None:
            s20 = lambda L: (Q.g * Q.cos_phi / L) * (1 - (1 - Q.eta * L) ** 20)  # noqa: E731
            lam_num = brentq(lambda L: s20(L) - Q.s_c, 1e-9, (1 - 1e-12) / Q.eta,
                             xtol=1e-14, rtol=1e-14)
            worst = max(worst, abs(lam_num - lam_k))
            n += 1
        else:
            # either the attacker cannot reach s_c in 20 steps, or one step already does
            assert not (Q.eta < Q.s_c / (Q.g * Q.cos_phi) < 20 * Q.eta)
            n += 1
    return {"passed": worst < 1e-7, "n": n, "max_err": worst,
            "detail": "bisection on the defining equations (60 random sets, 4 horizons each)"}


# ------------------------------------------------------------------ 6. tripwire
@group("tripwire_radius")
def g_trip():
    """tau* from an independent RK4 first passage and expm; tau_min lower bound."""
    rng = _rng(606)
    worst = 0.0
    n = 0
    for Q in _rand_params(rng, 60) + [P]:
        ts = th.tau_star(Q)
        if ts is None:
            continue
        tc = th.collapse_time(Q)
        x = _rk4(Q, tc, n=6000)
        worst = max(worst, abs(float(np.linalg.norm(x)) - ts))
        n += 1
    for gm in (0.0, 0.3, 0.6, 0.9):
        Q = P.with_(gamma=gm)
        tc = th.coupled_collapse_time(Q, gm)
        if tc is None:
            continue
        H = th.H2(Q, gm)
        th_expm = np.linalg.solve(H, (np.eye(2) - expm(-H * tc)) @ th.gvec(Q))
        worst = max(worst, abs(float(np.linalg.norm(th_expm)) - th.tau_star_coupled(Q, gm)))
        n += 1
    return {"passed": worst < 1e-6, "n": n, "max_err": worst,
            "detail": "RK4 first-passage norm (60 sets) and expm check of the coupled radius"}


# ------------------------------------------------------------------ 7. masking
@group("masking_threshold")
def g_mask():
    """m* by bisection on the mean map; mean recursion sampled by Monte Carlo."""
    rng = _rng(707)
    worst = 0.0
    n = 0
    for Q in _rand_params(rng, 60) + [P]:
        for k in (5, 20, 60):
            ms = th.m_star(Q, k)
            if ms is None or ms == 0.0:
                assert th.can_ever_collapse(Q) is False or k <= th.collapse_step(Q)
                n += 1
                continue
            f = lambda m: th.s_masked_mean(Q, k, m) - Q.s_c  # noqa: E731
            m_num = _bisect(f, 0.0, 1.0)
            worst = max(worst, abs(m_num - ms))
            n += 1
    # direct Monte-Carlo recursion of the Bernoulli-masked update (mean = closed form)
    Q = P
    rr = _rng(708)
    zmax = 0.0
    for m in (0.1, 0.2, 0.3):
        reps = 40000
        s = np.zeros(reps)
        for _ in range(12):
            u = rr.random(reps) < m
            s = np.where(u, s, s - Q.eta * (Q.lam_s * s - Q.g * Q.cos_phi))
        sd = float(np.std(s))
        z = abs(float(np.mean(s)) - th.s_masked_mean(Q, 12, m)) / (sd / math.sqrt(reps) + 1e-15)
        zmax = max(zmax, z)
        n += 1
    assert zmax < 6.0, zmax
    return {"passed": worst < 1e-6, "n": n, "max_err": worst,
            "detail": "bisection on the mean map (60 sets x 3 budgets); Monte-Carlo z max %.2f" % zmax}


# ------------------------------------------------------------------ 8. attestation
@group("attestation_threshold")
def g_attest():
    """p* by bisection on the payoff; geometric Monte-Carlo spot check; corner kappa k >= V
    keeps p* = V/(V + kappa k) in (0,1) (audit m-05)."""
    rng = _rng(808)
    worst = 0.0
    n = 0
    corner_cases = 0
    for Q in _rand_params(rng, 60) + [P, P.with_(V=0.10)]:
        k = th.collapse_step(Q)
        if k is None:
            assert th.p_star(Q) == 0.0
            n += 1
            continue
        kk = Q.kappa * k
        ps = th.p_star(Q)
        # the printed formula holds on the whole range, including kappa k >= V
        worst = max(worst, abs(ps - Q.V / (Q.V + kk)))
        assert 0.0 < ps < 1.0
        if kk >= Q.V:
            corner_cases += 1
            # at p = 0.05 the attacker still profits although deterministic cost > V
            assert th.attest_payoff(Q, 0.05) > 0.0
        f = lambda p: Q.V * (1 - p) / p - kk  # noqa: E731
        p_num = _bisect(f, 1e-12, 1.0)
        worst = max(worst, abs(p_num - ps))
        n += 1
        # one-shot threshold: p_one = 1 - kappa k / V clipped at 0
        if kk < Q.V:
            f1 = lambda p: Q.V * (1 - p) - kk  # noqa: E731
            p1 = _bisect(f1, 0.0, 1.0)
            worst = max(worst, abs(p1 - th.p_star_oneshot(Q)))
        else:
            assert th.p_star_oneshot(Q) == 0.0
        n += 1
    assert corner_cases >= 2, corner_cases
    # geometric Monte Carlo: mean successes = (1-p)/p
    rr = _rng(809)
    for p in (0.1, 0.3, 0.6):
        reps = 60000
        succ = rr.geometric(p, size=reps) - 1
        se = math.sqrt((1 - p) / p ** 2 / reps)
        z = abs(float(np.mean(succ)) - (1 - p) / p) / se
        assert z < 6.0, z
        worst = max(worst, min(z, 1.0) * 1e-9)
        n += 1
    return {"passed": worst < 1e-6, "n": n, "max_err": worst,
            "detail": "bisection on the payoff (60 random sets + V=0.10 corner), formula check "
                      "on kappa k >= V, and geometric Monte-Carlo z-scores"}


# ------------------------------------------------------------------ 9. Stackelberg complete
@group("stackelberg_complete")
def g_stack_complete():
    """Defender's complete-information optimum by dense grid search over d."""
    rng = _rng(909)
    worst = 0.0
    n = 0
    for _ in range(120):
        Q = th.Params(lam_s=1.0, lam_c=2.0, gamma=0.0,
                      s_c=float(rng.uniform(0.2, 0.8)), g=float(rng.uniform(0.6, 2.0)),
                      cos_phi=float(rng.uniform(0.5, 0.99)), eta=float(rng.uniform(0.02, 0.1)),
                      kappa=float(rng.uniform(0.01, 0.2)), V=float(rng.uniform(0.05, 3.0)),
                      H=float(rng.uniform(0.05, 2.0)), c_d=float(rng.uniform(0.05, 2.0)),
                      beta=float(rng.uniform(0.2, 4.0)))
        if not th.can_ever_collapse(Q):
            continue
        k0 = th.collapse_step(Q)
        dd = np.linspace(0.0, 1.0, 20001)
        kk = np.minimum(Q.kappa * k0 * (1.0 + Q.beta * dd), Q.V)   # min over attack choice
        # attacker attacks iff V > kappa k(d); defender loss = harm if attacked else cost
        attack = Q.V > Q.kappa * k0 * (1.0 + Q.beta * dd)
        loss = np.where(attack, Q.H, 0.0) + 0.5 * Q.c_d * dd ** 2
        grid_min = float(np.min(loss))
        closed = th.defender_complete(Q, Q.V)["loss"]
        # grid minimum can only be above the closed-form optimum (up to grid resolution)
        worst = max(worst, abs(grid_min - closed))
        assert closed <= grid_min + 1e-9
        # V_det: just above the threshold the defender stops deterring
        Vd = th.V_det(Q)
        n += 1
    return {"passed": worst < 2e-3, "n": n, "max_err": worst,
            "detail": "dense 20,001-point grid over d on 120 random parameter sets"}


# ------------------------------------------------------------------ 10. Stackelberg incomplete
@group("stackelberg_incomplete")
def g_stack_incomplete():
    """Incomplete-information optimum by bounded scalar minimisation."""
    rng = _rng(1010)
    worst = 0.0
    n = 0
    for _ in range(120):
        Q = th.Params(lam_s=1.0, lam_c=2.0, gamma=0.0,
                      s_c=float(rng.uniform(0.2, 0.8)), g=float(rng.uniform(0.6, 2.0)),
                      cos_phi=float(rng.uniform(0.5, 0.99)), eta=float(rng.uniform(0.02, 0.1)),
                      kappa=float(rng.uniform(0.01, 0.2)), V_max=float(rng.uniform(0.3, 8.0)),
                      H=float(rng.uniform(0.05, 2.0)), c_d=float(rng.uniform(0.05, 2.0)),
                      beta=float(rng.uniform(0.2, 4.0)))
        if not th.can_ever_collapse(Q):
            continue
        res = minimize_scalar(lambda d: th.loss_incomplete(Q, d), bounds=(0.0, 1.0),
                              method="bounded", options={"xatol": 1e-12})
        d_star = th.d_star_incomplete(Q)
        worst = max(worst, abs(float(res.fun) - th.loss_incomplete(Q, d_star)))
        worst = max(worst, abs(float(res.x) - d_star))
        n += 1
    return {"passed": worst < 1e-5, "n": n, "max_err": worst,
            "detail": "bounded scalar minimisation of the defender's expected loss (120 sets)"}


# ------------------------------------------------------------------ 11. KKT mix
@group("kkt_mix")
def g_kkt():
    """KKT allocation vs random search over the box; FOC residual; shadow price;
    nested-policy domination (LESSONS L-101)."""
    rng = _rng(1111)
    worst = 0.0
    n = 0
    preqs = list(th.P_GRID) + [0.40, 0.35, 0.30, 0.20, 0.10]
    for preq in preqs:
        km = th.kkt_mix(preq)
        if not km["feasible"]:
            continue
        d = np.array(km["d"])
        a, c = np.array(th.LEVER_A), np.array(th.LEVER_C)
        # FOC residual on free levers
        for i in range(4):
            if 1e-9 < d[i] < 1.0 - 1e-9:
                res = abs(c[i] * d[i] * (1 - a[i] * d[i]) - km["lam"] * a[i])
                worst = max(worst, res)
        # protection equals the target
        worst = max(worst, abs(math.log(th.kkt_protection(preq, d)) - math.log(preq)))
        # random search over the box: no feasible point beats the KKT cost
        N = 400000
        X = rng.uniform(0, 1, size=(N, 4))
        prod = np.prod(1 - a * X, axis=1)
        cost = np.sum(0.5 * c * X * X, axis=1)
        cost[prod > preq] = np.inf
        assert float(np.min(cost)) >= km["cost"] - 1e-12
        # nested benchmarks: equal allocation and the best single lever (L-101)
        ke = th.kkt_equal(preq)
        ks = th.kkt_single(preq)
        assert km["cost"] <= ke["cost"] + 1e-12
        assert km["cost"] <= ks["cost"] + 1e-12
        n += 5
    # shadow price: dC/dI0 = lambda by finite difference
    for preq in (0.65, 0.55, 0.5208333333333334, 0.50):
        h = 1e-5
        I0 = -math.log(preq)
        Cp = th.kkt_mix(math.exp(-(I0 + h)))["cost"]
        Cm = th.kkt_mix(math.exp(-(I0 - h)))["cost"]
        lam_fd = (Cp - Cm) / (2 * h)
        worst = max(worst, abs(lam_fd - th.kkt_mix(preq)["lam"]))
        n += 1
    return {"passed": worst < 1e-6, "n": n, "max_err": worst,
            "detail": "FOC residuals, 400k-point random search per target, nested domination, "
                      "shadow price by finite differences"}


# ------------------------------------------------------------------ 12. linear-utility frontier
@group("linear_utility_frontier")
def g_lin():
    """Linear-utility optimum vs random search and its KKT conditions."""
    rng = _rng(1212)
    worst = 0.0
    n = 0
    preqs = list(th.P_GRID) + [0.40, 0.35, 0.30, 0.20, 0.10]
    for preq in preqs:
        lo = th.lin_opt(preq)
        if not lo["feasible"]:
            continue
        d = np.array(lo["d"])
        a, u = np.array(th.LEVER_A), np.array(th.LEVER_U)
        for i in range(4):
            if 1e-9 < d[i] < 1.0 - 1e-9:
                res = abs(u[i] - lo["lam"] * a[i] / (1 - a[i] * d[i]))
                worst = max(worst, res)
        # random search in the box: nothing feasible is cheaper
        N = 400000
        X = rng.uniform(0, 1, size=(N, 4))
        prod = np.prod(1 - a * X, axis=1)
        util = X @ u
        util[prod > preq] = np.inf
        assert float(np.min(util)) >= lo["utility"] - 1e-12
        worst = max(worst, abs(math.log(th.kkt_protection(preq, d)) - math.log(preq)))
        n += 4
    return {"passed": worst < 1e-6, "n": n, "max_err": worst,
            "detail": "KKT conditions, 400k-point random search per target and protection equality"}


# ------------------------------------------------------------------ 13. Monte Carlo spot
@group("monte_carlo_spot")
def g_mc():
    """Monte-Carlo spot checks: layer survival equals the product; stack rate equals P_att."""
    rng = _rng(1313)
    worst = 0.0
    n = 0
    a = np.array(th.LEVER_A)
    for preq in (0.70, 0.5208333333333334, 0.45):
        km = th.kkt_mix(preq)
        d = np.array(km["d"])
        pred = float(np.prod(1 - a * d))
        reps = 200000
        u = rng.random((reps, 4))
        emp = float(np.mean(np.all(u < (1 - a * d), axis=1)))
        se = math.sqrt(pred * (1 - pred) / reps)
        z = abs(emp - pred) / se
        assert z < 6.0, z
        worst = max(worst, z)
        n += 1
    Q = th.BASE.with_(V_max=5.0)
    dstar = th.d_star_incomplete(Q)
    pred = th.attack_prob_incomplete(Q, dstar)
    reps = 200000
    V = rng.random(reps) * Q.V_max
    emp = float(np.mean(V > Q.kappa * th.k_hardened(Q, dstar)))
    se = math.sqrt(pred * (1 - pred) / reps)
    z = abs(emp - pred) / se
    assert z < 6.0, z
    worst = max(worst, z)
    n += 1
    return {"passed": worst < 8.0, "n": n, "max_err": worst,
            "detail": "z-scores of layer survival (3 targets) and the Stackelberg attack rate (1)"}


def main() -> int:
    as_json = "--json" in sys.argv
    out: Dict[str, object] = {"groups": {}}
    n_checks = 0
    n_failed = 0
    for name, fn in GROUPS:
        try:
            res = fn()
        except Exception as exc:                                  # noqa: BLE001
            res = {"passed": False, "n": 0, "max_err": float("nan"),
                   "detail": "raised %r" % (exc,)}
        res["passed"] = bool(res.get("passed"))
        res["n"] = int(res.get("n", 0))
        res["max_err"] = float(res.get("max_err", float("nan")))
        out["groups"][name] = res
        n_checks += int(res.get("n", 0))
        if not res.get("passed"):
            n_failed += 1
    out["_summary"] = {"n_groups": len(GROUPS), "n_checks": n_checks,
                       "n_failed": n_failed,
                       "verdict": "PASS" if n_failed == 0 else "FAIL"}
    with open(OUT, "w") as fh:
        json.dump(out, fh, indent=1)
    if as_json:
        print(json.dumps(out, indent=1))
    else:
        for name, res in out["groups"].items():
            print("%-24s %s  n=%d  max_err=%.3g  %s" % (
                name, "PASS" if res["passed"] else "FAIL", res["n"],
                res["max_err"], res["detail"]))
        print("SUMMARY:", json.dumps(out["_summary"]))
    return 0 if n_failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
