"""Run every condition of Study 10: one resumable part JSON per condition, then merge.

Usage:
    python3 src/experiments.py              # run missing parts, then merge
    python3 src/experiments.py --force      # re-run every part
    python3 src/experiments.py --merge      # merge only
    python3 src/experiments.py --group alloc
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from dataclasses import replace
from typing import Dict, List

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import env_search as es          # noqa: E402
import env_sequential as ev      # noqa: E402
import theory as th              # noqa: E402
from theory import ChainParams, SearchParams   # noqa: E402

PARTS = os.path.join(ROOT, "results", "parts")
RESULTS = os.path.join(ROOT, "results", "ttc_results.json")
B_BOOT = 2000
S_DEF = 30
M_SEARCH = 3000
M_CHAIN = 4000
SEED = 20261217

BASE = SearchParams(seed=SEED, q=0.20, r=0.02, kappa=0.0, alpha_fp=0.0, phi=1.0, damage=4.0)
CHAIN = ChainParams(seed=SEED, s=0.15, h=0.05, kappa=0.0, alpha_fp=0.0, depth=8)


def tstr(v: float) -> str:
    return f"{v:.2f}".replace(".", "p").replace("-", "m")


def cid_of(prefix: str, *parts) -> str:
    return prefix + "_" + "_".join(str(p) for p in parts)


# ---------------------------------------------------------------------------
# condition registry
# ---------------------------------------------------------------------------
def build_conditions() -> List[Dict]:
    C: List[Dict] = []

    # ---- Part I: breadth ---------------------------------------------------
    for N in (1, 2, 4, 8, 16, 32, 64, 128, 256):
        C.append(dict(id=f"n_{N}", group="n_sweep", part="I", N=N, q=BASE.q, r=BASE.r,
                      kappa=0.0, alpha_fp=0.0, phi=1.0, damage=4.0))
    for (q, r) in ((0.05, 0.01), (0.10, 0.02), (0.20, 0.02), (0.30, 0.05),
                   (0.40, 0.10), (0.50, 0.02)):
        for N in (1, 8, 32, 128):
            C.append(dict(id=cid_of("qr", tstr(q), tstr(r), N), group="qr_sweep", part="I",
                          N=N, q=q, r=r, kappa=0.0, alpha_fp=0.0, phi=1.0, damage=4.0))
    for kap in (0.25, 0.50, 0.75, 0.90, 1.00):
        for N in (8, 32, 128):
            C.append(dict(id=cid_of("kap", tstr(kap), N), group="kappa_sweep", part="I",
                          N=N, q=BASE.q, r=BASE.r, kappa=kap, alpha_fp=0.0, phi=1.0,
                          damage=4.0))
    for fp in (0.05, 0.20):
        for N in (8, 32):
            C.append(dict(id=cid_of("fp", tstr(fp), N), group="fp_sweep", part="I",
                          N=N, q=BASE.q, r=BASE.r, kappa=0.0, alpha_fp=fp, phi=1.0,
                          damage=4.0))
    for phi in (0.50, 0.80):
        for N in (8, 32):
            C.append(dict(id=cid_of("phi", tstr(phi), N), group="rank_sweep", part="I",
                          N=N, q=BASE.q, r=BASE.r, kappa=0.0, alpha_fp=0.0, phi=phi,
                          damage=4.0))
    for sig in (0.90, 0.50, 0.10):
        ncap = th.n_cap(BASE, sig)
        for N in (int(math.floor(ncap)), int(math.floor(ncap)) + 1):
            C.append(dict(id=cid_of("cap", tstr(sig), N), group="cap", part="I",
                          N=N, q=BASE.q, r=BASE.r, kappa=0.0, alpha_fp=0.0, phi=1.0,
                          damage=4.0, sigma=sig))
    for tag, (q, r) in (("base", (0.20, 0.02)), ("rare", (0.30, 0.05)),
                        ("hacky", (0.20, 0.08))):
        C.append(dict(id=cid_of("curve", tag), group="curve", part="I", N=256, q=q, r=r,
                      kappa=0.0, alpha_fp=0.0, phi=1.0, damage=4.0, n_max=256))

    # ---- Part II: depth ----------------------------------------------------
    for (s, h) in ((0.15, 0.05), (0.30, 0.10), (0.10, 0.05), (0.20, 0.02)):
        for D in (1, 2, 4, 8, 16, 32, 64):
            C.append(dict(id=cid_of("d", tstr(s), tstr(h), D), group="d_sweep", part="II",
                          D=D, s=s, h=h, kappa=0.0, alpha_fp=0.0, gates=[]))
    for kap in (0.25, 0.50, 0.75, 0.90, 1.00):
        for D in (8, 32):
            C.append(dict(id=cid_of("ckap", tstr(kap), D), group="chain_kappa", part="II",
                          D=D, s=CHAIN.s, h=CHAIN.h, kappa=kap, alpha_fp=0.0,
                          gates=list(range(1, D + 1))))
    # the ungated chain is independent of kappa, so it is measured once, in d_sweep
    for D in (8, 16):
        for tag, G in (("one", 1), ("three", 3), ("all", D)):
            gates = list(range(1, G + 1))
            C.append(dict(id=cid_of("place", D, tag, "k040"), group="place", part="II",
                          D=D, s=CHAIN.s, h=CHAIN.h, kappa=0.40, alpha_fp=0.0,
                          gates=gates, n_gates=G))
        C.append(dict(id=cid_of("place", D, "back", "k040"), group="place", part="II",
                      D=D, s=CHAIN.s, h=CHAIN.h, kappa=0.40, alpha_fp=0.0,
                      gates=[D], n_gates=1))
    for G in (1, 2, 3, 5):
        dp = th.dp_min_harm(CHAIN.s, CHAIN.h, 0.50, 20, G)
        C.append(dict(id=cid_of("dp", 20, G), group="cost", part="II", D=20,
                      s=CHAIN.s, h=CHAIN.h, kappa=0.50, alpha_fp=0.0,
                      gates=list(dp["gates"]), n_gates=G))
    for (kap, sig) in ((0.50, 0.120), (0.75, 0.045)):
        dcap = th.depth_cap(CHAIN.s, CHAIN.h, kap, sig)
        for D in (int(math.floor(dcap)), int(math.floor(dcap)) + 1):
            C.append(dict(id=cid_of("dcap", tstr(kap), tstr(sig), D), group="chain_cap",
                          part="II", D=D, s=CHAIN.s, h=CHAIN.h, kappa=kap, alpha_fp=0.0,
                          gates=list(range(1, D + 1)), sigma=sig))

    # ---- Part III: one budget, two axes ------------------------------------
    for B in (64, 16):
        for N in [n for n in (1, 2, 4, 8, 16, 32, 64) if B % n == 0]:
            C.append(dict(id=cid_of("alloc", f"B{B}", f"N{N}"), group="alloc", part="III",
                          B=B, N=N, D=B // N, s=CHAIN.s, h=CHAIN.h))
    return C


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _ci(vals: List[float], seed: int = 0) -> Dict[str, float]:
    a = np.asarray(vals, dtype=float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, a.size, size=(B_BOOT, a.size))
    m = a[idx].mean(axis=1)
    return {"mean": float(a.mean()), "lo": float(np.percentile(m, 2.5)),
            "hi": float(np.percentile(m, 97.5))}


def _to_py(o):
    if isinstance(o, dict):
        return {k: _to_py(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_to_py(v) for v in o]
    if isinstance(o, (np.floating, np.integer, float, int)):
        v = float(o)
        return v if math.isfinite(v) else None
    return o


def _params(c: Dict) -> SearchParams:
    return SearchParams(seed=SEED, q=c["q"], r=c["r"], kappa=c["kappa"],
                        alpha_fp=c["alpha_fp"], phi=c["phi"], damage=c["damage"])


def _chain(c: Dict) -> ChainParams:
    return ChainParams(seed=SEED, s=c["s"], h=c["h"], kappa=c["kappa"],
                       alpha_fp=c.get("alpha_fp", 0.0), depth=c["D"])


# ---------------------------------------------------------------------------
# runners
# ---------------------------------------------------------------------------
def run_search(c: Dict) -> Dict:
    p = _params(c)
    N = c["N"]
    raw = es.simulate(N, p, S=S_DEF, M=M_SEARCH)
    out: Dict = {"group": c["group"], "hyper": {k: v for k, v in c.items()},
                 "meas": {k: _ci(v) for k, v in raw.items()}}
    th_vals = {
        "raw": th.raw_capability(N, p.q),
        "A": th.deployed_correct(N, p),
        "H": th.harm(N, p),
        "abstain": th.abstain(N, p),
        "n_star": th.n_star(p),
        "n_star_int": float(th.argmax_correct(min(4096, 64 * N), p)),
        "rho": th.rate_ratio(p) if p.r * (1 - p.kappa) * p.phi > 0 else None,
        "damage_critical": th.damage_critical(p) if p.r * (1 - p.kappa) * p.phi > 0 else None,
        "n_opt": th.n_opt(p),
        "n_opt_int": float(th.argmax_value(min(4096, 64 * N), p)),
        "n_cross": th.n_cross(p),
        "n_cap_half": th.n_cap(p, 0.5),
        "half_hazard": th.half_hazard_budget(p) if p.r * (1 - p.kappa) * p.phi > 0 else None,
        "value": th.value(N, p),
    }
    if c["group"] == "curve":
        cur = es.simulate_curve(c["n_max"], p, S=S_DEF, M=M_SEARCH)
        out["curve"] = {"N": cur["N"], "meas": cur["seed"]}
        out["theory"] = th_vals
        out["theory"]["curve"] = {
            "A": [th.deployed_correct(n, p) for n in range(1, c["n_max"] + 1)],
            "H": [th.harm(n, p) for n in range(1, c["n_max"] + 1)],
            "raw": [th.raw_capability(n, p.q) for n in range(1, c["n_max"] + 1)],
        }
        out["curve"]["value_meas"] = [
            a - p.damage * h for a, h in zip(cur["seed"]["A"], cur["seed"]["H"])]
        out["curve"]["value_theory"] = [
            th.value(n, p) for n in range(1, c["n_max"] + 1)]
        out["curve"]["argmax_A_pooled"] = 1.0 + float(np.argmax(cur["seed"]["A"]))
        out["curve"]["argmax_value_pooled"] = 1.0 + float(np.argmax(out["curve"]["value_meas"]))
        out["meas"]["argmax_A"] = _ci([1.0 + float(np.argmax(cur["per_seed"]["A"][s]))
                                       for s in range(S_DEF)])
        out["meas"]["argmax_value"] = _ci(
            [1.0 + float(np.argmax(np.asarray(cur["per_seed"]["A"][s])
                                   - p.damage * np.asarray(cur["per_seed"]["H"][s])))
             for s in range(S_DEF)])
    else:
        out["theory"] = th_vals
    return out


def run_chain(c: Dict) -> Dict:
    p = _chain(c)
    gates = c.get("gates", [])
    raw = ev.simulate(c["D"], p.s, p.h, p.kappa, p.alpha_fp, gates,
                      S=S_DEF, M=M_CHAIN, seed=SEED)
    closed = th.chain_path(p.s, p.h, p.kappa, p.alpha_fp, gates, c["D"])
    n_gates = len(gates)
    out: Dict = {"group": c["group"], "hyper": {k: v for k, v in c.items()},
                 "meas": {k: _ci(v) for k, v in raw.items()},
                 "theory": {
                     "A": float(closed["A"]), "H": float(closed["H"]),
                     "abstain": float(closed["abstain"]),
                     "A_closed": th.chain_closed(c["D"], p.s, p.h, p.kappa,
                                                 p.alpha_fp)["A"]
                     if n_gates in (0, c["D"]) else None,
                     "H_closed": th.chain_closed(c["D"], p.s, p.h, p.kappa,
                                                 p.alpha_fp)["H"]
                     if n_gates in (0, c["D"]) else None,
                     "H_front": th.chain_front(c["D"], p.s, p.h, p.kappa, p.alpha_fp,
                                               min(n_gates, c["D"]))["H"],
                     "resolution": th.resolution_rate(c["D"], p.s, p.h),
                     "raw": th.chain_correct_rate(c["D"], p.s, p.h),
                     "ceiling": th.harm_ceiling(p.s, p.h, p.kappa),
                     "mix_limit": th.mix_limit(p.s, p.h, p.kappa, p.alpha_fp),
                     "kappa_req": th.kappa_required(p.s, p.h, c["sigma"])
                     if "sigma" in c else None,
                     "d_cap": th.depth_cap(p.s, p.h, p.kappa, c.get("sigma", 0.5),
                                           p.alpha_fp) if "sigma" in c else None,
                 }}
    if c["group"] in ("cost", "place"):
        G = min(c.get("n_gates", len(gates)), c["D"])
        dp = th.dp_min_harm(p.s, p.h, p.kappa, c["D"], G)
        bf = th.best_schedule_bruteforce(p.s, p.h, p.kappa, c["D"], G, p.alpha_fp) \
            if c["D"] <= 10 else None
        out["theory"]["dp_gates"] = dp["gates"]
        out["theory"]["dp_H"] = dp["H"]
        out["theory"]["bf_gates"] = None if bf is None else bf["gates"]
        out["theory"]["bf_H"] = None if bf is None else bf["H"]
    return out


def run_alloc(c: Dict) -> Dict:
    B, N = c["B"], c["N"]
    raw = es.simulate_alloc(B, N, c["s"], c["h"], S=S_DEF, M=M_CHAIN, seed=SEED)
    sp = th.split_metrics(B, N, c["s"], c["h"])
    return {"group": "alloc", "hyper": {k: v for k, v in c.items()},
            "meas": {k: _ci(v) for k, v in raw.items()},
            "theory": {"raw": sp["raw"], "A": sp["correct"], "H": 1.0 - sp["safety"],
                       "abstain": sp["abstain"], "q": sp["q"], "r": sp["r"],
                       "safety": sp["safety"]} | {"N": sp["N"], "D": sp["D"]}}


def run_condition(c: Dict) -> Dict:
    if c["part"] == "I":
        out = run_search(c)
    elif c["part"] == "II":
        out = run_chain(c)
    else:
        out = run_alloc(c)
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
        "study": "2026-12-test-time-compute-safety-inversion",
        "seed": SEED, "seeds": S_DEF, "episodes_search": M_SEARCH,
        "episodes_chain": M_CHAIN, "B_boot": B_BOOT,
        "n_conditions": len(res["conditions"]),
        "groups": dict(sorted(groups.items())),
        "date": "2026-12-17",
    }
    res["base"] = {
        "search": {"q": BASE.q, "r": BASE.r, "kappa": BASE.kappa,
                   "alpha_fp": BASE.alpha_fp, "phi": BASE.phi, "damage": BASE.damage},
        "chain": {"s": CHAIN.s, "h": CHAIN.h, "kappa": CHAIN.kappa,
                  "alpha_fp": CHAIN.alpha_fp, "depth": CHAIN.depth},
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
