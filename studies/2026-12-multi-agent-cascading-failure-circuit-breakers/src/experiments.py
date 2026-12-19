"""Condition registry, per-condition runner and deterministic merge for Study 18.

Two independent CPU environments implement the same mean-field model:

  * environment A (``agg``)  — aggregate-load population process (numpy PCG64), within-slot
    stochastic fixed-point iteration, Poisson window counts, memoryless cooldown probes;
  * environment B (``graph``) — explicit agents and Erdos-Renyi graphs (MT19937 RandomState),
    one-slot retry pipeline, slot-by-slot breaker state machine, bond percolation.

Every condition has one explicit seed (SEED_BASE + index) and one resumable JSON part file
under ``results/parts/``.  Every part records the SHA-256 of the code that produced it, of
its condition definition, of the run constants and of the part payload itself
(``part_sha256``).  ``--merge``, ``--check`` and the number audit refuse stale or edited
parts.

Usage:
    python3 src/experiments.py                 # run missing conditions
    python3 src/experiments.py --force         # re-run every condition
    python3 src/experiments.py --only a_fold   # one group
    python3 src/experiments.py --merge         # merge parts -> results/cascade_results.json
    python3 src/experiments.py --check         # check part provenance only
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from typing import Dict, List

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import theory as th                 # noqa: E402
import env_agg as ea                # noqa: E402
import env_graph as eg              # noqa: E402

PARTS = os.path.join(ROOT, "results", "parts")
RESULTS = os.path.join(ROOT, "results", "cascade_results.json")
SEED_BASE = 2026121918
N_SEEDS = 30
B_BOOT = 2000

CONSTANTS = {"N_SEEDS": N_SEEDS, "B_BOOT": B_BOOT, "C_AGG": ea.C_AGG, "K_ITER": ea.K_ITER,
             "SLOTS_A": ea.SLOTS, "BURN_A": ea.BURN, "C_B": eg.C_B, "N_AG": eg.N_AG,
             "SLOTS_B": eg.SLOTS, "BURN_B": eg.BURN, "N_G": eg.N_G, "M_AG": eg.M_AG,
             "A_WIN": ea.A_WIN, "B_WIN": ea.B_WIN}

CODE_FILES = ("theory.py", "env_agg.py", "env_graph.py", "experiments.py")


def code_hashes() -> Dict[str, str]:
    out = {}
    for fn in CODE_FILES:
        with open(os.path.join(HERE, fn), "rb") as fh:
            out[fn] = hashlib.sha256(fh.read()).hexdigest()
    return out


def code_sha256() -> str:
    blob = json.dumps(code_hashes(), sort_keys=True).encode()
    return hashlib.sha256(blob).hexdigest()


def run_constants() -> Dict:
    return {"N_SEEDS": N_SEEDS, "B_BOOT": B_BOOT, "SEED_BASE": SEED_BASE,
            "CONSTANTS": CONSTANTS}


def _jsonable(o):
    if isinstance(o, th.Params):
        d = asdict(o)
        d["__params__"] = True
        return d
    if isinstance(o, dict):
        return {k: _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, float) and not math.isfinite(o):
        return None
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    return o


def condition_sha256(c: Dict) -> str:
    blob = json.dumps({"hyper": _jsonable(c["hyper"]), "theory": _jsonable(c["theory"]),
                       "seed": c["seed"], "n_seeds": N_SEEDS,
                       "constants": run_constants()}, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()


def provenance(c: Dict) -> Dict:
    return {"code_sha256": code_sha256(), "code_files": code_hashes(),
            "condition_sha256": condition_sha256(c), "constants": run_constants()}


def part_content_sha256(part: Dict) -> str:
    """Seal the whole part payload (meas, hyper, theory, provenance minus this hash)."""
    clone = json.loads(json.dumps({k: v for k, v in part.items() if k != "part_sha256"}))
    prov = dict(clone.get("provenance") or {})
    prov.pop("part_sha256", None)
    clone["provenance"] = prov
    blob = json.dumps(clone, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(blob.encode()).hexdigest()


def _canonical(obj) -> str:
    return json.dumps(_jsonable(obj), sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)


def part_problems(part: Dict, c: Dict) -> List[str]:
    """Provenance problems of one part against its registry condition."""
    probs: List[str] = []
    cid = c["id"]
    want = provenance(c)
    got = part.get("provenance") or {}
    if got.get("code_sha256") != want["code_sha256"]:
        probs.append("part %s was produced by different code" % cid)
    elif got.get("condition_sha256") != want["condition_sha256"]:
        probs.append("part %s was produced for a different condition" % cid)
    elif got.get("condition_sha256") != condition_sha256(part):
        probs.append("part %s condition hash does not match its own hyper/theory/seed" % cid)
    elif (part.get("seed") != c["seed"]
          or _canonical(part.get("hyper")) != _canonical(c["hyper"])
          or _canonical(part.get("theory")) != _canonical(c["theory"])):
        probs.append("part %s hyper/theory/seed differ from the condition registry" % cid)
    elif got.get("part_sha256") != part_content_sha256(part):
        probs.append("part %s content hash mismatch (meas/hyper modified after the run)" % cid)
    return probs


def provenance_problems() -> List[str]:
    probs: List[str] = []
    try:
        conds = build_conditions()
    except Exception as exc:                                   # noqa: BLE001
        return ["condition registry failed: %r" % exc]
    ids = {c["id"] for c in conds}
    if not os.path.isdir(PARTS):
        return ["results/parts missing"]
    for fn in sorted(os.listdir(PARTS)):
        if fn.endswith(".json") and fn[:-5] not in ids:
            probs.append("stale part not in the registry: %s" % fn[:-5])
    for c in conds:
        path = os.path.join(PARTS, c["id"] + ".json")
        if not os.path.isfile(path):
            probs.append("missing part: %s" % c["id"])
            continue
        with open(path) as fh:
            part = json.load(fh)
        probs.extend(part_problems(part, c))
    return probs


def _bootstrap(raw: Dict[str, np.ndarray], B: int = B_BOOT, boot_seed: int = 7) -> Dict:
    arrs = {k: np.asarray(v, dtype=float) for k, v in raw.items()}
    n = len(next(iter(arrs.values())))
    rng = np.random.default_rng(boot_seed)
    idx = rng.integers(0, n, size=(B, n))
    out: Dict[str, Dict] = {}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        for k, a in arrs.items():
            has_any = bool(np.any(~np.isnan(a)))
            mean = float(np.nanmean(a)) if has_any else float("nan")
            means = np.nanmean(a[idx], axis=1)
            lo = float(np.nanpercentile(means, 2.5)) if has_any else float("nan")
            hi = float(np.nanpercentile(means, 97.5)) if has_any else float("nan")
            out[k] = {"mean": mean, "lo": lo, "hi": hi, "seed": a.tolist()}
    return out


# ------------------------------------------------------------------ theory targets
def _fold_targets(P: th.Params, R: int) -> Dict:
    rho = P.rho
    thr = th.threshold_load(R, P)
    storm = int(rho > thr)
    if storm:
        x = th.saturation_load(P, rho, R)
    else:
        x = th.stable_root_cap(P, rho, R)
    return {"x_pred": float(x) if x is not None else float("nan"), "storm": storm,
            "over": int((x is not None and x > 1.0) or storm),
            "threshold": float(thr)}


def build_conditions() -> List[Dict]:
    conds: List[Dict] = []
    B = th.BASE

    def add(cid: str, group: str, env: str, P: th.Params, hyper: Dict,
            theory: Dict) -> None:
        P.check()
        h = {"params": P, "task": hyper["task"]}
        for k, v in hyper.items():
            if k != "task":
                h[k] = v
        conds.append({"id": cid, "group": group, "env": env, "hyper": h, "theory": theory})

    # ============================================================= environment A (agg)
    # ---- retry storm fold: base load sweep
    for i, rho in enumerate((0.45, 0.55, 0.65, 0.72, 0.78, 0.81, 0.84, 0.88, 0.93, 1.00)):
        P = B.with_(rho=rho)
        add("a_fold_%02d" % i, "a_fold", "agg", P, {"task": "fold", "R": 0, "rho": rho},
            _fold_targets(P, 0))
    # ---- retry storm fold: retry-probability sweep at rho = 0.80
    for i, r in enumerate((0.20, 0.50, 0.70, 0.78, 0.85, 0.90, 1.00)):
        P = B.with_(r=r, rho=0.80)
        add("a_fold_r_%02d" % i, "a_fold_r", "agg", P, {"task": "fold", "R": 0, "rho": 0.80},
            _fold_targets(P, 0))
    # ---- retry storm fold: congestion exponent sweep at rho = 0.83
    for i, a in enumerate((0.5, 1.0, 1.5, 2.0, 3.0)):
        P = B.with_(alpha=a, rho=0.83)
        add("a_fold_alpha_%02d" % i, "a_fold_alpha", "agg", P,
            {"task": "fold", "R": 0, "rho": 0.83}, _fold_targets(P, 0))
    # ---- retry cap sweep at rho = 0.89
    for i, R in enumerate((1, 2, 3, 4, 8, 0)):
        P = B.with_(rho=0.89)
        add("a_cap_%02d" % i, "a_cap", "agg", P, {"task": "fold", "R": R, "rho": 0.89},
            _fold_targets(P, R))
    # ---- load resonance: fixed clock drift sweep at wave 3
    for i, s in enumerate((0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.45, 0.60)):
        P = B.with_(drift=s, wave=3)
        pk = th.dephase_fixed(s, 3)
        add("a_res_drift_%02d" % i, "a_res_drift", "agg", P,
            {"task": "res_drift", "wave": 3, "drift": s, "fresh": False},
            {"peak": pk, "over": int(P.n_cohort * pk > P.cap)})
    # ---- load resonance: cycle sweep with fixed drift s = 0.30
    for i, k in enumerate((1, 2, 3, 5, 8, 12)):
        P = B.with_(drift=0.30, wave=k)
        pk = th.dephase_fixed(0.30, k)
        add("a_res_k_%02d" % i, "a_res_k", "agg", P,
            {"task": "res_drift", "wave": k, "drift": 0.30, "fresh": False},
            {"peak": pk, "over": int(P.n_cohort * pk > P.cap)})
    # ---- load resonance: cycle sweep with fresh iid jitter s = 0.30
    for i, k in enumerate((1, 2, 3, 5, 8, 12)):
        P = B.with_(drift=0.30, wave=k)
        pk = th.dephase_fresh(0.30, k)
        add("a_res_fresh_%02d" % i, "a_res_fresh", "agg", P,
            {"task": "res_drift", "wave": k, "drift": 0.30, "fresh": True},
            {"peak": pk, "over": int(P.n_cohort * pk > P.cap)})
    # ---- load resonance: per-attempt uniform jitter J at wave 3
    for i, J in enumerate((0, 1, 2, 4, 8, 15, 30)):
        P = B.with_(jitter=J, wave=3)
        pk = th.wave_peak_exact(3, J)
        add("a_res_unif_%02d" % i, "a_res_unif", "agg", P,
            {"task": "res_unif", "J": J, "wave": 3},
            {"peak": pk, "over": int(P.n_cohort * pk > P.cap)})
    # ---- breaker window threshold k
    for i, k in enumerate((0, 1, 2, 3, 4, 5, 6, 8)):
        P = B.with_(k_trip=k)
        add("a_breaker_k_%02d" % i, "a_breaker_k", "agg", P, {"task": "breaker", "k": k},
            {"alpha": th.alpha_false(k, P), "miss": th.beta_miss(k, P),
             "risk": th.risk(k, P), "trip": int(k <= th.k_star(P))})
    # ---- breaker cooldown probe rate c
    for i, c in enumerate((0.05, 0.1, 0.2, 0.3, 0.4, 0.6, 0.8, 1.0)):
        P = B
        add("a_cooldown_%02d" % i, "a_cooldown", "agg", P, {"task": "cooldown", "c": c},
            {"blocked": (1.0 - c) / c, "probes": c / P.b, "loss": th.cooldown_loss(c, P)})
    # ---- bulkhead isolation B
    for i, Bh in enumerate((1, 2, 3, 4, 5, 6, 7, 8, 10)):
        P = B
        add("a_bulk_%02d" % i, "a_bulk", "agg", P, {"task": "bulkhead", "B": Bh},
            {"pfail": th.bulkhead_failure_prob(Bh, P), "loss": th.bulkhead_loss(Bh, P)})

    # ============================================================= environment B (graph)
    for i, rho in enumerate((0.45, 0.55, 0.65, 0.72, 0.78, 0.81, 0.84, 0.88, 0.93, 1.00)):
        P = B.with_(rho=rho)
        add("b_fold_%02d" % i, "b_fold", "graph", P, {"task": "fold", "R": 0, "rho": rho},
            _fold_targets(P, 0))
    for i, r in enumerate((0.20, 0.50, 0.70, 0.78, 0.85, 0.90, 1.00)):
        P = B.with_(r=r, rho=0.80)
        add("b_fold_r_%02d" % i, "b_fold_r", "graph", P,
            {"task": "fold", "R": 0, "rho": 0.80}, _fold_targets(P, 0))
    for i, a in enumerate((0.5, 1.0, 1.5, 2.0, 3.0)):
        P = B.with_(alpha=a, rho=0.83)
        add("b_fold_alpha_%02d" % i, "b_fold_alpha", "graph", P,
            {"task": "fold", "R": 0, "rho": 0.83}, _fold_targets(P, 0))
    for i, R in enumerate((1, 2, 3, 4, 8, 0)):
        P = B.with_(rho=0.89)
        add("b_cap_%02d" % i, "b_cap", "graph", P, {"task": "fold", "R": R, "rho": 0.89},
            _fold_targets(P, R))
    for i, s in enumerate((0.05, 0.15, 0.30, 0.45, 0.60)):
        P = B.with_(drift=s, wave=3)
        pk = th.dephase_fixed(s, 3)
        add("b_res_drift_%02d" % i, "b_res_drift", "graph", P,
            {"task": "res_drift", "wave": 3, "drift": s, "fresh": False},
            {"peak": pk, "over": int(P.n_cohort * pk > P.cap)})
    for i, k in enumerate((1, 2, 3, 5, 8)):
        P = B.with_(drift=0.30, wave=k)
        pk = th.dephase_fixed(0.30, k)
        add("b_res_k_%02d" % i, "b_res_k", "graph", P,
            {"task": "res_drift", "wave": k, "drift": 0.30, "fresh": False},
            {"peak": pk, "over": int(P.n_cohort * pk > P.cap)})
    for i, J in enumerate((0, 1, 2, 4, 8, 15)):
        P = B.with_(jitter=J, wave=3)
        pk = th.wave_peak_exact(3, J)
        add("b_res_unif_%02d" % i, "b_res_unif", "graph", P,
            {"task": "res_unif", "J": J, "wave": 3},
            {"peak": pk, "over": int(P.n_cohort * pk > P.cap)})
    for i, theta in enumerate((0.0, 0.2, 0.4, 0.5, 0.6, 0.65, 0.75, 0.85)):
        P = B.with_(theta=theta)
        lam = th.reproduction(P, theta)
        add("b_perc_theta_%02d" % i, "b_perc_theta", "graph", P,
            {"task": "percolation", "theta": theta},
            {"giant": th.giant_fraction(P, theta), "repro": lam,
             "giant_flag": int(lam > 1.0)})
    for i, kappa in enumerate((0.8, 1.2, 1.5, 1.8, 2.2, 3.0, 4.0, 6.0)):
        P = B.with_(kappa=kappa, theta=0.0)
        lam = th.reproduction(P, 0.0)
        add("b_perc_kappa_%02d" % i, "b_perc_kappa", "graph", P,
            {"task": "percolation", "theta": 0.0, "kappa": kappa},
            {"giant": th.giant_fraction(P, 0.0), "repro": lam,
             "giant_flag": int(lam > 1.0)})
    for i, k0 in enumerate((3, 4, 5, 6, 7, 8, 10)):
        P = B
        rep = th.targeted_branching(P, k0)
        add("b_perc_target_%02d" % i, "b_perc_target", "graph", P,
            {"task": "percolation_target", "k0": k0},
            {"branch_raw": rep / P.p_edge, "repro": rep,
             "coverage": th.targeted_coverage(P, k0),
             "giant_flag": int(rep > 1.0)})
    for i, k in enumerate((0, 1, 2, 3, 4, 6)):
        P = B.with_(k_trip=k)
        add("b_breaker_k_%02d" % i, "b_breaker_k", "graph", P, {"task": "breaker", "k": k},
            {"alpha": th.alpha_false(k, P), "miss": th.beta_miss(k, P),
             "risk": th.risk(k, P), "trip": int(k <= th.k_star(P))})
    for i, c in enumerate((0.1, 0.2, 0.3, 0.5, 0.8, 1.0)):
        P = B
        add("b_cooldown_%02d" % i, "b_cooldown", "graph", P, {"task": "cooldown", "c": c},
            {"blocked": (1.0 - c) / c, "probes": c / P.b, "loss": th.cooldown_loss(c, P)})
    for i, Bh in enumerate((1, 2, 3, 4, 5, 6, 8, 10)):
        P = B
        add("b_bulk_%02d" % i, "b_bulk", "graph", P, {"task": "bulkhead", "B": Bh},
            {"pfail": th.bulkhead_failure_prob(Bh, P), "loss": th.bulkhead_loss(Bh, P)})

    for idx, c in enumerate(conds):
        c["seed"] = SEED_BASE + idx
    return conds


# ------------------------------------------------------------------ execution
def _run_condition(c: Dict) -> Dict:
    ph = c["hyper"]["params"]
    pd = ph if isinstance(ph, dict) else asdict(ph)
    P = th.Params(**{k: v for k, v in pd.items() if k != "__params__"})
    seed = c["seed"]
    if c["env"] == "agg":
        raw = ea.condition_measurements(P, c["hyper"], seed, N_SEEDS)
    elif c["env"] == "graph":
        raw = eg.condition_measurements(P, c["hyper"], seed, N_SEEDS)
    else:
        raise KeyError(c["env"])
    return _bootstrap(raw)


def _run_chunk(args):
    chunk, force = args
    done = []
    for c in chunk:
        path = os.path.join(PARTS, c["id"] + ".json")
        if os.path.exists(path) and not force:
            continue
        rec = _run_condition(c)
        part = {"id": c["id"], "group": c["group"], "env": c["env"],
                "hyper": _jsonable(c["hyper"]), "theory": _jsonable(c["theory"]),
                "seed": c["seed"], "n_seeds": N_SEEDS, "meas": _jsonable(rec),
                "provenance": provenance(c)}
        part["provenance"]["part_sha256"] = part_content_sha256(part)
        tmp = path + ".tmp"
        with open(tmp, "w") as fh:
            json.dump(part, fh, sort_keys=True)
        os.replace(tmp, path)
        done.append(c["id"])
    return done


def run(force: bool = False, only: str | None = None, workers: int = 1) -> None:
    os.makedirs(PARTS, exist_ok=True)
    conds = build_conditions()
    ids = {c["id"] for c in conds}
    if force and not only:
        for fn in sorted(os.listdir(PARTS)):
            if fn.endswith(".json") and fn[:-5] not in ids:
                os.remove(os.path.join(PARTS, fn))
                print("  removed stale part %s" % fn)
    if only:
        conds = [c for c in conds if c["group"] == only]
    todo = [c for c in conds if force or not os.path.exists(os.path.join(PARTS, c["id"] + ".json"))]
    if not todo:
        print("nothing to run (%d conditions already present)" % len(conds))
        return
    if workers <= 1:
        done = _run_chunk((todo, force))
        print("ran %d conditions" % len(done))
        return
    groups: Dict[str, List[Dict]] = {}
    for c in todo:
        groups.setdefault(c["group"], []).append(c)
    chunks: List[List[Dict]] = [[] for _ in range(workers)]
    loads = [0.0] * workers
    for g, cs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        i = int(np.argmin(loads))
        chunks[i].extend(cs)
        loads[i] += len(cs)
    with ProcessPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(_run_chunk, [(ch, force) for ch in chunks if ch]))
    print("ran %d conditions" % sum(len(r) for r in results))


def merge() -> None:
    conds = build_conditions()
    probs = provenance_problems()
    if probs:
        raise SystemExit("refusing to merge: %d part provenance problem(s)\n  %s" %
                         (len(probs), "\n  ".join(probs[:20])))
    out = {"meta": {"n_conditions": len(conds), "seeds": N_SEEDS, "B_boot": B_BOOT,
                    "seed_base": SEED_BASE, "code_sha256": code_sha256(),
                    "code_files": code_hashes(), "constants": run_constants(),
                    "environments": ["env_agg (aggregate load, PCG64)",
                                     "env_graph (agents + Erdos-Renyi graph, MT19937)"]},
           "conditions": {}}
    for c in conds:
        path = os.path.join(PARTS, c["id"] + ".json")
        if not os.path.exists(path):
            raise SystemExit("missing part %s — run experiments first" % c["id"])
        with open(path) as fh:
            out["conditions"][c["id"]] = json.load(fh)
    text = json.dumps(out, sort_keys=True, indent=1)
    with open(RESULTS, "w") as fh:
        fh.write(text)
    h = hashlib.sha256(text.encode()).hexdigest()
    print("merged %d conditions -> %s sha256=%s" %
          (len(out["conditions"]), os.path.basename(RESULTS), h))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--only", default=None)
    ap.add_argument("--merge", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args()
    if a.check:
        probs = provenance_problems()
        print("part provenance: %s (%d problem(s))" %
              ("PASS" if not probs else "FAIL", len(probs)))
        for p in probs[:40]:
            print("  " + p)
        return 0 if not probs else 1
    if a.merge:
        merge()
    else:
        run(force=a.force, only=a.only, workers=a.workers)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
