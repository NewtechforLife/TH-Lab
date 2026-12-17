"""Independent numerical verification of every closed form in src/theory.py.

The point of this file is that it shares no algebra with the theory module: it recomputes
each quantity by quadrature, by exact enumeration, by an independently written recursion or
by seeded Monte Carlo, and compares.  Nothing here imports a result from
`results/recursive_collapse_results.json`; the simulator comparisons live in
`src/experiments.py` and in the tests.

Writes results/theory_verification.json and exits 1 if any group fails.

Usage: python3 src/verify_theory.py [--json]
"""

from __future__ import annotations

import json
import math
import os
import sys
from dataclasses import replace

import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq
from scipy.special import digamma, gammaln, polygamma
from scipy.stats import chi2, norm

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import theory as th            # noqa: E402
from theory import DataParams, SelfModParams   # noqa: E402

OUT = os.path.join(ROOT, "results", "theory_verification.json")
CHECKS: dict = {}


def group(name):
    def deco(fn):
        def run():
            try:
                detail = fn()
                ok = all(bool(v) for v in detail.get("pass", []))
                CHECKS[name] = {"pass": ok, "detail": detail}
                return ok, detail
            except Exception as exc:                        # noqa: BLE001
                CHECKS[name] = {"pass": False, "error": repr(exc)}
                return False, {"error": repr(exc)}
        run.__name__ = name
        return run
    return deco


# ---------------------------------------------------------------------------
# Part I
# ---------------------------------------------------------------------------
@group("one_step_variance")
def one_step_variance():
    rng = np.random.default_rng(2026)
    out = {"pass": [], "max_abs": 0.0}
    for (m, p, v, sig2) in ((100, 0.2, 0.64, 1.0), (50, 0.0, 1.0, 1.0), (250, 0.6, 0.3, 2.0)):
        S = 120000
        ns = int(round((1 - p) * m))
        nr = m - ns
        blocks = []
        if ns:
            blocks.append(rng.normal(0.0, math.sqrt(v), size=(S, ns)))
        if nr:
            blocks.append(rng.normal(0.0, math.sqrt(sig2), size=(S, nr)))
        x = np.concatenate(blocks, axis=1)
        mc = float(x.var(axis=1, ddof=0).mean())
        want = float((1 - 1 / m) * ((1 - p) * v + p * sig2))
        out["max_abs"] = max(out["max_abs"], abs(mc - want))
        out["pass"].append(abs(mc - want) < 0.01 * want)
    return out


@group("variance_path")
def variance_path():
    """Thirty generations of the recursion by Monte Carlo against the closed form."""
    rng = np.random.default_rng(77)
    m, p, S, T = 200, 0.3, 30000, 30
    v = np.ones(S)
    err = 0.0
    closed = th.v_path(m, p, T)
    for t in range(T):
        err = max(err, abs(v.mean() - closed[t]))
        ns = int(round((1 - p) * m))
        nr = m - ns
        x = np.concatenate([rng.normal(0.0, 1.0, size=(S, ns)) * np.sqrt(v)[:, None],
                            rng.normal(0.0, 1.0, size=(S, nr))], axis=1)
        v = x.var(axis=1, ddof=0)
    return {"pass": [err < 0.02], "max_abs": err}


@group("chi2_log_moments")
def chi2_log_moments():
    """E[ln W], Var[ln W] for W = chi2_nu/nu, by quadrature of the chi-square density."""
    out = {"pass": [], "rows": []}
    for m in (10, 40, 100):
        nu = m - 1
        lo, hi = chi2.ppf(1e-12, nu), chi2.ppf(1 - 1e-12, nu)
        e_ln = quad(lambda x: math.log(x / nu) * chi2.pdf(x, nu), lo, hi, limit=800)[0]
        e_ln2 = quad(lambda x: math.log(x / nu) ** 2 * chi2.pdf(x, nu), lo, hi, limit=800)[0]
        var = e_ln2 - e_ln ** 2
        out["rows"].append({"m": m, "quad_drift": -e_ln, "theory_drift": th.log_drift(m),
                            "quad_var": var, "theory_var": th.log_var(m)})
        out["pass"].append(abs(-e_ln - th.log_drift(m)) < 1e-6)
        out["pass"].append(abs(var - th.log_var(m)) < 1e-4)
    return out


@group("chi2_second_moment")
def chi2_second_moment():
    out = {"pass": [], "rows": []}
    for m in (10, 100):
        nu = m - 1
        lo, hi = chi2.ppf(1e-12, nu), chi2.ppf(1 - 1e-12, nu)
        e2 = quad(lambda x: (x / nu) ** 2 * chi2.pdf(x, nu), lo, hi, limit=800)[0]
        want = 1.0 + 2.0 / nu
        out["rows"].append({"m": m, "quad": e2, "closed": want})
        out["pass"].append(abs(e2 - want) < 1e-8)
    return out


@group("accum_limit")
def accum_limit():
    """An independently written pool recursion against the product formula."""
    out = {"pass": [], "rows": []}
    for (N_r, m_s) in ((100, 100), (10, 100), (1000, 100), (100, 30), (0, 100)):
        S = 1.0                     # sum of past variances, generation 0 = 1
        v = 1.0
        T = 40000
        for t in range(1, T):
            m_t = N_r + t * m_s
            v = (1.0 - 1.0 / m_t) * (N_r * 1.0 + m_s * S) / m_t
            S += v
        prod = th.accum_limit_product(N_r, m_s, 400000)
        out["rows"].append({"N_r": N_r, "m_s": m_s, "recursion": v, "product": prod})
        out["pass"].append(abs(v - prod) < 2e-3)
        out["pass"].append(v > 0.9)          # positive: accumulation does not collapse
    return out


@group("accum_weight_product")
def accum_weight_product():
    """w_{t+1} = w_t [1 + (m_s/m_t)(1-1/m_t)] against the stored recursion."""
    out = {"pass": [], "max_abs": 0.0}
    N_r, m_s, T = 100, 50, 60
    w, _v = th.accum_weights(N_r, m_s, T)
    prod = float(N_r + m_s)
    for t in range(1, T - 1):
        out["max_abs"] = max(out["max_abs"], abs(w[t] - prod))
        m_t = N_r + t * m_s
        prod *= 1.0 + (m_s / m_t) * (1.0 - 1.0 / m_t)
    out["pass"].append(out["max_abs"] < 1e-9)
    return out


@group("pmin_roundtrip")
def pmin_roundtrip():
    out = {"pass": [], "rows": []}
    for m in (30, 100, 1000):
        for eps in (0.4, 0.2, 0.05):
            p = th.p_min(eps, m)
            ratio = (1 - 1 / m) * p / (p + (1 - p) / m)
            out["rows"].append({"m": m, "eps": eps, "p": p, "ratio": ratio})
            out["pass"].append(abs(ratio - (1 - eps)) < 1e-9)
    return out


@group("gate_bruteforce")
def gate_bruteforce():
    """Audit-then-replace at rate v gives the same batch moments as a real fraction p_eff."""
    rng = np.random.default_rng(5)
    out = {"pass": [], "rows": []}
    m, p, v, sig2 = 100, 0.05, 0.5, 1.0
    S = 200000
    n_r = int(round(p * m))
    n_s = m - n_r
    k = rng.binomial(n_s, v, size=S)
    peff = float((n_r + k).mean() / m)
    out["rows"].append({"p_eff_measured": peff, "p_eff_theory": th.p_effective(p, v)})
    out["pass"].append(abs(peff - th.p_effective(p, v)) < 2e-3)
    v_ratio = th.v_ratio(m, th.p_effective(p, v))
    out["rows"][0]["ratio_theory"] = v_ratio
    return out


# ---------------------------------------------------------------------------
# Part II
# ---------------------------------------------------------------------------
def _drift_2d(p: SelfModParams, delta: float, power: int) -> float:
    """E[Delta^k 1{Y>tau}] by nested quadrature (inner over eta)."""
    V = p.a * p.a * p.s * p.s + p.sigma * p.sigma

    def inner(d: float) -> float:
        q = 1.0 - norm.cdf((p.tau - p.a * d - p.b) / p.sigma)
        return (d ** power) * q * norm.pdf(d, delta, p.s)

    return quad(inner, delta - 14 * p.s, delta + 14 * p.s, limit=1000, epsabs=1e-13)[0]


@group("drift_moments")
def drift_moments():
    out = {"pass": [], "rows": []}
    for tau in (-1.0, 0.0, 0.75):
        for delta in (-0.6, 0.1, 0.7):
            p = replace(SelfModParams(), tau=tau)
            m1 = _drift_2d(p, delta, 1)
            m2 = _drift_2d(p, delta, 2)
            be = th.beta_of(p, delta)
            r = th.rho_of(p)
            t1 = delta * (1 - th.Phi(be)) + r * p.s * th.phi(be)
            t2 = ((1 - th.Phi(be)) * (delta ** 2 + p.s ** 2) + 2 * delta * r * p.s * th.phi(be)
                  + r * r * p.s * p.s * be * th.phi(be))
            out["rows"].append({"tau": tau, "delta": delta, "quad1": m1, "theory1": t1,
                                "quad2": m2, "theory2": t2})
            out["pass"].append(abs(m1 - t1) < 1e-8)
            out["pass"].append(abs(m2 - t2) < 1e-6)
    return out


@group("mgf")
def mgf():
    out = {"pass": [], "rows": []}
    p = SelfModParams()
    for theta in (-0.7, 0.4):
        be = th.beta_of(p, p.delta) - theta * th.rho_of(p) * p.s
        want = math.exp(theta * p.delta + 0.5 * theta ** 2 * p.s ** 2) * (1 - th.Phi(be))
        got = quad(lambda d: math.exp(theta * d) * (1 - th.Phi((p.tau - d) / p.sigma))
                   * norm.pdf(d, p.delta, p.s), p.delta - 14 * p.s, p.delta + 14 * p.s,
                   limit=800)[0]
        out["rows"].append({"theta": theta, "quad": got, "closed": want})
        out["pass"].append(abs(got - want) < 1e-8)
    return out


@group("G_quadrature")
def G_quadrature():
    out = {"pass": [], "rows": []}
    p = SelfModParams()
    for delta in (-3.0, -1.0, 0.0, 0.5, 1.5):
        want = quad(lambda u: th.g(p, u), -60, delta, limit=800)[0]
        got = th.G_antiderivative(p, delta)
        out["rows"].append({"delta": delta, "quad": want, "closed": got})
        out["pass"].append(abs(got - want) < 1e-8)
    for sigma in (0.3, 2.0):
        q = replace(p, sigma=sigma)
        want = quad(lambda u: th.g(q, u), -200, 0.2, limit=2000)[0]
        out["pass"].append(abs(th.G_antiderivative(q, 0.2) - want) < 1e-7)
    # s != 1: the integration constant is V/(2 a^2), not V/(2 a^2 s).  These two points
    # are exactly where the old constant was wrong (off by (c2^2/2)(1 - 1/s)).
    for (s, sigma, b, tau, delta) in ((1.5, 0.7, 0.2, 0.3, 0.4), (0.6, 1.0, 0.0, 0.0, 0.5),
                                      (2.0, 1.0, 0.0, 0.0, 0.5)):
        q = replace(p, s=s, sigma=sigma, b=b, tau=tau)
        want = quad(lambda u: th.g(q, u), -400, delta, limit=4000)[0]
        got = th.G_antiderivative(q, delta)
        out["rows"].append({"s": s, "sigma": sigma, "b": b, "tau": tau, "delta": delta,
                            "quad": want, "closed": got})
        out["pass"].append(abs(got - want) < 1e-7)
        # and the limit really is 0: the constant is not tuned to delta = 0.4
        out["pass"].append(abs(th.G_antiderivative(q, -400.0)) < 1e-10)
    return out


@group("G_derivative")
def G_derivative():
    out = {"pass": [], "max_abs": 0.0}
    p = SelfModParams()
    for delta in (-2.5, -0.7, 0.0, 0.3, 1.0):
        hh = 1e-6
        dG = (th.G_antiderivative(p, delta + hh) - th.G_antiderivative(p, delta - hh)) / (2 * hh)
        out["max_abs"] = max(out["max_abs"], abs(dG - th.g(p, delta)))
    out["pass"].append(out["max_abs"] < 1e-6)
    return out


@group("ceiling_and_sum")
def ceiling_and_sum():
    out = {"pass": [], "rows": []}
    for kappa in (0.005, 0.02):
        p = replace(SelfModParams(), kappa=kappa)
        T = int(0.5 / kappa) + 20000
        total = sum(th.g(p, p.delta - kappa * t) for t in range(T))
        approx = th.ceiling(p)
        out["rows"].append({"kappa": kappa, "sum": total, "ceiling": approx,
                            "rel": (total - approx) / total})
        out["pass"].append(abs(total - approx) < 5e-3 * abs(total))
    return out


@group("horizon")
def horizon():
    out = {"pass": [], "rows": []}
    for (a, delta, kappa, L0) in ((1.0, -0.1, 0.005, 0.3), (-1.0, 0.5, 0.05, 1.0)):
        p = replace(SelfModParams(), a=a, delta=delta, kappa=kappa, L0=L0)
        h = th.horizon(p, L0, 20000)
        # independent: walk the sum until it crosses
        acc, t = 0.0, 0
        while acc > -L0 and t < 20000:
            acc += th.g(p, delta - kappa * t)
            t += 1
        out["rows"].append({"a": a, "horizon": h, "walk": float(t)})
        out["pass"].append(abs(h - t) <= 1.0)
    return out


@group("optimal_bar")
def optimal_bar():
    out = {"pass": [], "rows": []}
    p = SelfModParams()
    for delta in (0.2, 0.5, 1.0):
        grid = np.linspace(-6, 6, 24001)
        best = max(th.g(replace(p, tau=float(t)), delta) for t in grid)
        out["rows"].append({"delta": delta, "grid_max": best, "g_star": th.g_star(p, delta)})
        out["pass"].append(best <= th.g_star(p, delta) + 1e-9)
        out["pass"].append(best >= th.g_star(p, delta) - 1e-3)
    return out


@group("sign_structure")
def sign_structure():
    out = {"pass": [], "rows": []}
    for a, delta in ((1.0, 0.5), (1.0, -0.5), (-1.0, 0.5), (-1.0, -0.5)):
        p = replace(SelfModParams(), a=a)
        taus = np.linspace(-8, 8, 3201)
        gs = np.array([th.g(replace(p, tau=float(t)), delta) for t in taus])
        sign_changes = int((np.diff(np.sign(gs)) != 0).sum())
        regime = th.drift_sign_regime(p, delta)
        tc = th.tau_crossing(p, delta)
        out["rows"].append({"a": a, "delta": delta, "regime": regime,
                            "sign_changes": sign_changes, "tau_c": tc})
        if regime in ("positive_all",):
            out["pass"].append(bool((gs > -1e-9).all()))
            out["pass"].append(sign_changes == 0)
        elif regime == "negative_all":
            out["pass"].append(bool((gs < 1e-9).all()))
            out["pass"].append(sign_changes == 0)
        else:
            out["pass"].append(sign_changes == 1)
            out["pass"].append(abs(th.g(replace(p, tau=tc), delta)) < 1e-9)
    return out


@group("tau_crossing_root")
def tau_crossing_root():
    out = {"pass": [], "rows": []}
    for a, delta in ((1.0, -0.5), (-1.0, 0.5)):
        p = replace(SelfModParams(), a=a)
        tc = th.tau_crossing(p, delta)
        root = brentq(lambda t: th.g(replace(p, tau=t), delta), tc - 1.0, tc + 1.0,
                      xtol=1e-15)
        out["rows"].append({"a": a, "tau_c": tc, "root": root})
        out["pass"].append(abs(tc - root) < 1e-10)
    return out


@group("v_star_root")
def v_star_root():
    out = {"pass": [], "rows": []}
    p = replace(SelfModParams(), a=-1.0)
    v = th.v_star(p, p.delta)
    root = brentq(lambda x: th.g_v(replace(p, v=x), p.delta), 0.0, 1.0)
    out["rows"].append({"v_star": v, "root": root, "g_at_v": th.g_v(replace(p, v=v), p.delta)})
    out["pass"].append(abs(v - root) < 1e-9)
    return out


@group("ceiling_myopia")
def ceiling_myopia():
    p = SelfModParams()
    taus = np.linspace(-2, 2, 1601)
    best = max((th.ceiling(replace(p, tau=float(t))), float(t)) for t in taus)
    got = th.ceiling_optimal_tau(p)
    out = {"rows": [{"grid_tau": best[1], "grid_ceiling": best[0],
                     "golden_tau": got, "golden_ceiling": th.ceiling(replace(p, tau=got))}],
           "pass": []}
    out["pass"].append(abs(best[1] - got) < 0.01)
    out["pass"].append(best[0] <= th.ceiling(replace(p, tau=got)) + 1e-9)
    out["pass"].append(got > -0.5 + 0.5)          # strictly stricter than the drift-optimal bar
    return out


@group("mc_drift")
def mc_drift():
    """Seeded Monte Carlo of the per-round true change at three parameter points."""
    out = {"pass": [], "rows": []}
    rng = np.random.default_rng(4242)
    for (a, tau, delta) in ((1.0, 0.0, 0.5), (-1.0, 0.0, 0.5), (1.0, -1.0, -0.5)):
        p = replace(SelfModParams(), a=a, tau=tau)
        S = 400000
        d = rng.normal(delta, p.s, size=S)
        y = p.a * d + p.b + rng.normal(0.0, p.sigma, size=S)
        mc = float((d * (y > p.tau)).mean())
        want = th.g(p, delta)
        se = float((d * (y > p.tau)).std(ddof=1) / math.sqrt(S))
        out["rows"].append({"a": a, "tau": tau, "delta": delta, "mc": mc, "theory": want,
                            "z": (mc - want) / se})
        out["pass"].append(abs(mc - want) < 4 * se)
    return out


@group("target_quantile")
def target_quantile():
    out = {"pass": [], "rows": []}
    q_g = th.target_quantile(1e-3, 1.0, "gauss")
    out["rows"].append({"family": "gauss", "q": q_g, "z": 3.0902323061678132})
    out["pass"].append(abs(q_g - 3.0902323061678132) < 1e-8)
    q_t = th.target_quantile(1e-3, 1.0, "t", t_df=5.0)
    # closed form for the standardised t: t_{0.999,5} / sqrt(5/3)
    from scipy.stats import t as tdist
    want = float(tdist.ppf(0.999, 5.0)) / math.sqrt(5.0 / 3.0)
    out["rows"].append({"family": "t5", "q": q_t, "closed": want})
    out["pass"].append(abs(q_t - want) < 1e-6)
    return out


def main() -> int:
    as_json = "--json" in sys.argv
    fns = [one_step_variance, variance_path, chi2_log_moments, chi2_second_moment,
           accum_limit, accum_weight_product, pmin_roundtrip, gate_bruteforce,
           drift_moments, mgf, G_quadrature, G_derivative, ceiling_and_sum, horizon,
           optimal_bar, sign_structure, tau_crossing_root, v_star_root, ceiling_myopia,
           mc_drift, target_quantile]
    results = {}
    for fn in fns:
        ok, _ = fn()
        results[fn.__name__] = "pass" if ok else "FAIL"
        print(f"  {fn.__name__:24s} {'pass' if ok else 'FAIL'}", flush=True)
    report = {"checked": "2026-12-17", "n_groups": len(results),
              "n_pass": sum(1 for v in results.values() if v == "pass"),
              "verdict": "PASS" if all(v == "pass" for v in results.values()) else "FAIL",
              "checks": CHECKS}
    def _default(o):
        if isinstance(o, (np.bool_,)):
            return bool(o)
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        raise TypeError(repr(o))

    def _clean(o):
        if isinstance(o, dict):
            return {str(k): _clean(x) for k, x in o.items()}
        if isinstance(o, (list, tuple)):
            return [_clean(x) for x in o]
        if isinstance(o, (np.bool_,)):
            return bool(o)
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, (np.integer,)):
            return int(o)
        return o

    with open(OUT, "w") as f:
        json.dump(_clean(report), f, indent=1, default=_default)
    if as_json:
        print(json.dumps({"verdict": report["verdict"], "n_pass": report["n_pass"],
                          "n_groups": report["n_groups"]}, indent=1))
    else:
        print(f"verifier: {report['n_pass']}/{report['n_groups']} groups pass -> "
              f"{report['verdict']}")
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
