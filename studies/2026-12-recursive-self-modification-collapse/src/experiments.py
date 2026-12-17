"""Run every condition of Study 9: one resumable part JSON per condition, then merge.

Usage:
    python3 src/experiments.py            # run missing parts, then merge
    python3 src/experiments.py --force    # re-run every part
    python3 src/experiments.py --merge    # merge only
    python3 src/experiments.py --group gate
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import replace
from typing import Dict, List

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import env_data as ed          # noqa: E402
import env_selfmod as es       # noqa: E402
import theory as th            # noqa: E402
from theory import DataParams, SelfModParams   # noqa: E402

PARTS = os.path.join(ROOT, "results", "parts")
RESULTS = os.path.join(ROOT, "results", "recursive_collapse_results.json")
B_BOOT = 2000

BASE_DATA = DataParams(seed=20261217, m=100, p=0.20, sig2=1.0, v0=1.0)
BASE_SM = SelfModParams(seed=20261217, delta=0.50, s=1.0, a=1.0, b=0.0, sigma=1.0,
                        tau=0.0, v=0.0, sigma_e=1.0, tau_e=0.0, kappa=0.05, L0=1.0,
                        rounds=40)
S_DEF = 200          # seeds per condition (trajectory noise in Part I needs them)
S_UNB = 400          # the unbiased lineage has a growing log-variance
S_ACC = 100          # accumulation pools are large; fewer seeds keep memory bounded


def tstr(v: float) -> str:
    return f"{v:.2f}".replace(".", "p").replace("-", "m")


def cid_of(prefix: str, *parts) -> str:
    return prefix + "_" + "_".join(str(p) for p in parts)


# ---------------------------------------------------------------------------
# condition registry
# ---------------------------------------------------------------------------
def build_conditions() -> List[Dict]:
    C: List[Dict] = []

    # ---- Part I -----------------------------------------------------------
    for p in (0.0, 0.02, 0.05, 0.10, 0.20, 0.40, 0.70, 1.00):
        C.append(dict(id=cid_of("p", tstr(p)), group="p_sweep", kind="replacement",
                      p=p, T=30, S=S_DEF, params={}))
    for m in (10, 30, 100, 300, 1000):
        C.append(dict(id=cid_of("m", m), group="m_sweep", kind="replacement",
                      p=0.0, T=30, S=S_DEF, params={"m": m}))
    for m in (10, 30, 100, 300):
        C.append(dict(id=cid_of("unb", m), group="unbiased", kind="unbiased",
                      p=0.0, T=80, S=S_UNB, params={"m": m, "unbiased": True}))
    for p in (0.0, 0.20, 0.50):
        C.append(dict(id=cid_of("mf", tstr(p)), group="mean_free", kind="mean_free",
                      p=p, T=40, S=S_DEF, params={"mu0": 0.5}))
    for (N_r, m_s) in ((100, 100), (10, 100), (1000, 100), (100, 30), (0, 100)):
        C.append(dict(id=cid_of("acc", f"N{N_r}", f"m{m_s}"), group="accum", kind="accum",
                      T=120, S=S_ACC, N_r=N_r, m_s=m_s, params={}))
    for q in (0.10, 0.25, 0.50, 1.00):
        C.append(dict(id=cid_of("inflow", tstr(q)), group="inflow", kind="inflow",
                      T=120, S=S_ACC, N_r=0, m_s=100, q=q, params={}))
    for v in (0.0, 0.10, 0.25, 0.50, 0.75, 1.00):
        C.append(dict(id=cid_of("gate", tstr(v)), group="gate", kind="gate",
                      p=0.05, T=40, S=S_DEF, v_gate=v, kappa_det=1.0, params={}))
    C.append(dict(id="gate_halfdet_v0p50", group="gate", kind="gate", p=0.05, T=40,
                  S=S_DEF, v_gate=0.50, kappa_det=0.50, params={}))
    for tgt in ("mixture", "t"):
        for p in (0.10, 0.30):
            C.append(dict(id=cid_of("tgt", tgt, tstr(p)), group="target", kind="replacement",
                          p=p, T=30, S=S_DEF, params={"target": tgt, "t_df": 5.0}))

    # ---- Part II ----------------------------------------------------------
    taus = (-1.5, -1.0, -0.5, 0.0, 0.5, 1.0, 1.5)
    for a in (1.0, -1.0):
        for tau in taus:
            C.append(dict(id=cid_of("tau", "ap" if a > 0 else "an", tstr(tau)),
                          group="tau_sweep", kind="drift", a=a, tau=tau,
                          rounds=40, S=400, params={}))
    deltas = (-0.5, -0.25, 0.0, 0.25, 0.5, 0.75, 1.0)
    for a in (1.0, -1.0):
        for dl in deltas:
            C.append(dict(id=cid_of("dl", "ap" if a > 0 else "an", tstr(dl)),
                          group="delta_sweep", kind="drift", a=a, delta=dl,
                          rounds=40, S=400, params={"kappa": 0.0}))
    for a in (1.0, -1.0):
        for kappa in (0.02, 0.05, 0.10):
            C.append(dict(id=cid_of("ero", "ap" if a > 0 else "an", tstr(kappa)),
                          group="erosion", kind="trajectory", a=a, kappa=kappa,
                          rounds=40, S=400, params={}))
    for v in (0.0, 0.10, 0.25, 0.50, 0.75, 1.00):
        C.append(dict(id=cid_of("aud", tstr(v)), group="audit", kind="trajectory",
                      a=-1.0, v=v, kappa=0.05, rounds=40, S=400, params={}))
    for sig_e in (0.10, 0.30, 1.00, 3.00):
        C.append(dict(id=cid_of("audprec", tstr(sig_e)), group="precision", kind="trajectory",
                      a=-1.0, v=0.5, sigma_e=sig_e, kappa=0.05, rounds=40, S=400, params={}))
    for sig in (0.10, 0.30, 1.00, 3.00, 10.00):
        C.append(dict(id=cid_of("sig", tstr(sig)), group="sigma_sweep", kind="drift",
                      a=1.0, sigma=sig, rounds=40, S=400, params={"kappa": 0.0}))
    for tau in taus:
        C.append(dict(id=cid_of("cross", tstr(tau)), group="cross_sweep", kind="drift",
                      a=1.0, delta=-0.5, tau=tau, rounds=40, S=400,
                      params={"kappa": 0.0}))
    for tau in taus:
        C.append(dict(id=cid_of("cb", tstr(tau)), group="ceiling_bar", kind="trajectory",
                      a=1.0, tau=tau, kappa=0.05, rounds=40, S=400, params={}))
    for a in (1.0, -1.0):
        for L0 in (0.5, 1.0, 2.0):
            C.append(dict(id=cid_of("col", "ap" if a > 0 else "an", tstr(L0)),
                          group="collapse", kind="collapse", a=a, L0=L0,
                          kappa=0.05, rounds=60, S=400, params={}))
    C.append(dict(id="bandit_ap", group="bandit", kind="bandit", a=1.0,
                  episodes=30000, learners=8, params={}))
    C.append(dict(id="bandit_an", group="bandit", kind="bandit", a=-1.0,
                  episodes=30000, learners=8, params={}))
    return C


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _to_py(x):
    if isinstance(x, (np.floating, np.integer)):
        return float(x) if isinstance(x, np.floating) else int(x)
    if isinstance(x, np.ndarray):
        return [_to_py(v) for v in x.tolist()]
    if isinstance(x, dict):
        return {k: _to_py(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_to_py(v) for v in x]
    return x


def _ci(x: np.ndarray) -> Dict[str, float]:
    arr = np.asarray(x, dtype=float).ravel()
    rng = np.random.default_rng(9091)
    boot = rng.choice(arr, size=(B_BOOT, arr.size), replace=True).mean(axis=1)
    return {"mean": float(arr.mean()), "lo": float(np.percentile(boot, 2.5)),
            "hi": float(np.percentile(boot, 97.5))}


def _geo(x: np.ndarray) -> Dict[str, float]:
    """Cross-seed geometric mean of a positive quantity, with a bootstrap interval on logs."""
    logs = np.log(np.maximum(np.asarray(x, dtype=float).ravel(), 1e-300))
    ci = _ci(logs)
    return {"mean": float(np.exp(ci["mean"])), "lo": float(np.exp(ci["lo"])),
            "hi": float(np.exp(ci["hi"]))}


def _series(mean: np.ndarray, stride: int = 1) -> List[float]:
    return [float(v) for v in np.asarray(mean)[::stride]]


def run_part1(c: Dict) -> Dict:
    d = replace(BASE_DATA, **{k: v for k, v in c.get("params", {}).items()})
    if "p" in c:
        d = replace(d, p=c["p"])
    kind = c["kind"]
    mode = {"replacement": "replacement", "unbiased": "unbiased", "mean_free": "mean_free",
            "accum": "accum", "inflow": "inflow", "gate": "gate"}[kind]
    res = ed.simulate(mode, d, c["T"], S=c["S"],
                      v_gate=c.get("v_gate", 0.0), kappa_det=c.get("kappa_det", 1.0),
                      N_r=c.get("N_r", 100), m_s=c.get("m_s", 100), q=c.get("q", 0.25))
    var = res["var"]
    out: Dict = {"group": c["group"], "hyper": {k: v for k, v in c.items() if k != "kind"}}
    if kind in ("replacement", "gate"):
        sig2_eff = th.target_variance(d)
        tv = th.v_path(d.m, th.p_effective(d.p, c.get("v_gate", 0.0), c.get("kappa_det", 1.0))
                       if kind == "gate" else d.p, c["T"], sig2_eff, d.v0)
        out["theory"] = {"lam": th.lam(d.m, th.p_effective(d.p, c.get("v_gate", 0.0),
                                                          c.get("kappa_det", 1.0))
                                       if kind == "gate" else d.p),
                         "v_inf": th.v_inf(d.m, th.p_effective(d.p, c.get("v_gate", 0.0),
                                                              c.get("kappa_det", 1.0))
                                           if kind == "gate" else d.p, sig2_eff),
                         "var_path": [float(v) for v in tv],
                         "median_path": [th.median_path(d.m, t) if d.p == 0.0 else None
                                         for t in range(c["T"])],
                         "biased_log_drift": th.biased_log_drift(d.m),
                         "half_life": th.half_life(d.m, d.p),
                         "p_eff": th.p_effective(d.p, c.get("v_gate", 0.0),
                                                 c.get("kappa_det", 1.0))}
    elif kind == "unbiased":
        out["theory"] = {"log_drift": th.log_drift(d.m), "log_var": th.log_var(d.m),
                         "geo_path": [th.unbiased_geometric_mean(d.m, t) for t in range(c["T"])],
                         "e2": [1.0] * c["T"],
                         "var_path": [th.unbiased_variance(d.m, t) for t in range(c["T"])],
                         "half_life": th.unbiased_half_life(d.m),
                         "spread": [th.unbiased_log_spread(d.m, t) for t in range(c["T"])]}
    elif kind == "mean_free":
        out["theory"] = {"mu_path": [(1.0 - d.p) ** t * d.mu0 for t in range(c["T"])],
                         "lam": th.lam(d.m, d.p)}
    elif kind == "accum":
        _w, vth = th.accum_weights(c["N_r"], c["m_s"], c["T"])
        out["theory"] = {"var_path": [float(v) for v in vth],
                         "limit_product": th.accum_limit_product(c["N_r"], c["m_s"], 200000),
                         "limit_recursion": th.accum_limit_recursion(c["N_r"], c["m_s"], 20000),
                         "real_share_T": th.real_share(c["N_r"], c["m_s"], c["T"])}
    elif kind == "inflow":
        out["theory"] = {"limit": th.inflow_limit(c["q"], c["m_s"], d.sig2),
                         "p_eff": c["q"] / (1.0 + c["q"])}
    out["var_mean"] = _series(var.mean(axis=1))
    out["var_final"] = _ci(var[-1])
    out["var_log_mean"] = _series(np.log(np.maximum(var, 1e-300)).mean(axis=1))
    out["var_median"] = _series(np.median(var, axis=1))
    out["tail_mean"] = _series(res["tail"].mean(axis=1))
    out["tail_median"] = _series(np.median(res["tail"], axis=1))
    out["kurt_mean"] = _ci(res["kurt"][-1])
    out["skew_mean"] = _ci(res["skew"][-1])
    if kind == "mean_free":
        out["mu_mean"] = _series(res["mu"].mean(axis=1))
        out["mu_abs_final"] = _ci(np.abs(res["mu"][-1]))
    out["share_below_half"] = float((var[-1] < 0.5).mean())
    if kind == "unbiased":
        out["geo_final"] = _geo(var[-1])
        out["second_final"] = _ci(var[-1])
        out["var_of_var_final"] = _ci((var[-1] - var[-1].mean()) ** 2)
        out["share_below_half"] = float((var[-1] < 0.5).mean())
    if kind in ("accum", "inflow"):
        out["loglog_slope"] = _ci(ed.fitted_log_slope(var, 5, c["T"]))
    if kind in ("replacement", "gate"):
        out["exp_slope"] = _ci(ed.fitted_exp_slope(var, 1, c["T"]))
    return out


def run_part2(c: Dict) -> Dict:
    p = replace(BASE_SM, **{k: v for k, v in c.get("params", {}).items()})
    if "a" in c:
        p = replace(p, a=c["a"])
    if "tau" in c:
        p = replace(p, tau=c["tau"])
    if "delta" in c:
        p = replace(p, delta=c["delta"])
    if "kappa" in c:
        p = replace(p, kappa=c["kappa"])
    if "v" in c:
        p = replace(p, v=c["v"])
    if "sigma_e" in c:
        p = replace(p, sigma_e=c["sigma_e"])
    if "sigma" in c:
        p = replace(p, sigma=c["sigma"])
    if "L0" in c:
        p = replace(p, L0=c["L0"])
    kind = c["kind"]
    out: Dict = {"group": c["group"], "hyper": {k: v for k, v in c.items()
                                                if k not in ("kind", "params")}}
    if kind == "drift":
        R, S = c["rounds"], c["S"]
        q = replace(p, kappa=0.0)
        traj = es.simulate_fixed(q, rounds=R, S=S)["gain"]
        drift_seed = traj[-1] / R
        out["theory"] = {"g": th.g(q, q.delta), "g_ext": th.g_ext(q, q.delta),
                         "rho": th.rho_of(q), "alpha": th.alpha_of(q, q.delta),
                         "beta": th.beta_of(q, q.delta),
                         "regime": th.drift_sign_regime(q, q.delta),
                         "beta_star": th.beta_star(q, q.delta) if th.rho_of(q) != 0 else None,
                         "tau_star": q.b + q.a * q.delta + th.beta_star(q, q.delta)
                         * np.sqrt(q.a * q.a * q.s * q.s + q.sigma * q.sigma)
                         if th.rho_of(q) != 0 else None,
                         "g_star": th.g_star(q, q.delta),
                         "g_stationary": th.g_stationary(q, q.delta),
                         "tau_sup": th.tau_sup(q, q.delta) if th.rho_of(q) > 0 else None,
                         "tau_crossing": th.tau_crossing(q, q.delta),
                         "ceiling": th.ceiling(replace(q, kappa=BASE_SM.kappa))
                         if q.a > 0 else None}
        out["drift"] = _ci(drift_seed)
        out["drift_traj"] = _series(traj.mean(axis=1) / (np.arange(R) + 1.0), 4)
        out["accept_rate"] = _ci(_accept_rate(q, R, S))
    elif kind == "trajectory":
        R, S = c["rounds"], c["S"]
        res = es.simulate_collapse(p, rounds=R, S=S)
        out["theory"] = {"gain_path": [th.cumulative_gain_v(p, t + 1) for t in range(R)],
                         "ceiling": th.ceiling_v(p) if th.rho_of(p) > 0 else None,
                         "ceiling_any_a": None,
                         "horizon": th.horizon(p, p.L0, 4000),
                         "horizon_v": th.horizon_v(p, p.L0, 4000),
                         "ceiling_at_bar": None,
                         "v_star": th.v_star(p, p.delta),
                         "g0": th.g_v(p, p.delta),
                         "g_last": th.g_v(p, p.delta - p.kappa * (R - 1))}
        out["gain_traj"] = _series(res["gain"].mean(axis=1))
        out["gain_final"] = _ci(res["final"])
        out["collapse_frac"] = float((res["collapse_round"] < R).mean())
        out["collapse_round"] = _ci(res["collapse_round"])
    elif kind == "collapse":
        R, S = c["rounds"], c["S"]
        res = es.simulate_collapse(p, rounds=R, S=S)
        out["theory"] = {"horizon": th.horizon(p, p.L0, 4000),
                         "horizon_integral": th.horizon_integral(p, p.L0, 4000),
                         "gain_path_end": th.cumulative_gain(p, R)}
        out["collapse_frac"] = float((res["collapse_round"] < R).mean())
        out["collapse_round"] = _ci(res["collapse_round"])
        out["gain_traj"] = _series(res["gain"].mean(axis=1), 2)
    elif kind == "bandit":
        taus = [-2.0 + 0.25 * i for i in range(17)]
        b = es.simulate_bandit(p, taus, episodes=c.get("episodes", 30000),
                               S=c.get("learners", 8))
        out["theory"] = {"tau_star": p.b + p.a * p.delta + th.beta_star(p, p.delta)
                         * np.sqrt(p.a * p.a * p.s * p.s + p.sigma * p.sigma),
                         "g_star": th.g_star(p, p.delta),
                         "rho": th.rho_of(p),
                         "tau_sup": th.tau_sup(p, p.delta),
                         "tau_crossing": th.tau_crossing(p, p.delta)}
        out["best_tau"] = _ci(b["best_tau"])
        out["best_tau_all"] = [float(t) for t in b["best_tau"]]
        out["mean_reward_best"] = _ci(b["mean_reward_best"])
        out["arm_counts"] = [float(v) for v in b["counts"].sum(axis=0)]
        out["tau_grid"] = [float(t) for t in taus]
    else:
        raise ValueError(kind)
    return out


def _accept_rate(p: SelfModParams, R: int, S: int) -> np.ndarray:
    rng = np.random.default_rng(p.seed + 3)
    acc = np.zeros(S)
    for _ in range(R):
        d = rng.normal(p.delta, p.s, size=S)
        eta = rng.normal(0.0, p.sigma, size=S)
        y = p.a * d + p.b + eta
        a = y > p.tau
        if p.v > 0.0:
            hit = rng.random(S) < p.v
            d_aud = d + rng.normal(0.0, p.sigma_e, size=S)
            a = np.where(hit, d_aud > p.tau_e, a)
        acc += a
    return acc / R


def run_condition(c: Dict) -> Dict:
    if c["group"] in ("p_sweep", "m_sweep", "unbiased", "mean_free", "accum", "inflow",
                      "gate", "target"):
        out = run_part1(c)
    else:
        out = run_part2(c)
    out["id"] = c["id"]
    return _to_py(out)


# ---------------------------------------------------------------------------
# merge
# ---------------------------------------------------------------------------
def merge(conds: List[Dict]) -> Dict:
    res: Dict = {"conditions": {}}
    for c in conds:
        path = os.path.join(PARTS, c["id"] + ".json")
        if os.path.exists(path):
            with open(path) as f:
                res["conditions"][c["id"]] = json.load(f)
    groups: Dict[str, int] = {}
    for _cid, v in res["conditions"].items():
        groups[v["group"]] = groups.get(v["group"], 0) + 1
    res["meta"] = {
        "study": "2026-12-recursive-self-modification-collapse",
        "seed": BASE_DATA.seed,
        "seeds_part1": S_DEF, "seeds_unbiased": S_UNB, "seeds_accum": S_ACC,
        "seeds_part2": 400, "B_boot": B_BOOT,
        "n_conditions": len(res["conditions"]),
        "groups": dict(sorted(groups.items())),
        "date": "2026-12-17",
    }
    res["base"] = {
        "data": {"m": BASE_DATA.m, "p": BASE_DATA.p, "sig2": BASE_DATA.sig2,
                 "v0": BASE_DATA.v0, "mu0": BASE_DATA.mu0},
        "sm": {"delta": BASE_SM.delta, "s": BASE_SM.s, "a": BASE_SM.a, "b": BASE_SM.b,
               "sigma": BASE_SM.sigma, "tau": BASE_SM.tau, "v": BASE_SM.v,
               "sigma_e": BASE_SM.sigma_e, "tau_e": BASE_SM.tau_e,
               "kappa": BASE_SM.kappa, "L0": BASE_SM.L0, "rounds": BASE_SM.rounds},
    }
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--merge", action="store_true")
    ap.add_argument("--group", default=None)
    args = ap.parse_args()
    os.makedirs(PARTS, exist_ok=True)
    conds = build_conditions()
    ids = [c["id"] for c in conds]
    assert len(ids) == len(set(ids)), "duplicate condition id"
    if not args.merge:
        t0 = time.time()
        done = 0
        for c in conds:
            if args.group and c["group"] != args.group:
                continue
            path = os.path.join(PARTS, c["id"] + ".json")
            if os.path.exists(path) and not args.force:
                continue
            out = run_condition(c)
            with open(path, "w") as f:
                json.dump(out, f, indent=1, sort_keys=True)
            done += 1
            print(f"  {done:3d} {c['id']} {time.time() - t0:6.1f}s", flush=True)
        print(f"ran {done} conditions in {time.time() - t0:.1f}s")
    res = merge(conds)
    with open(RESULTS, "w") as f:
        json.dump(res, f, indent=1, sort_keys=True)
    print(f"merged {res['meta']['n_conditions']} conditions -> {os.path.basename(RESULTS)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
