"""Condition registry, per-condition runner and deterministic merge for Study 13.

Two independent CPU environments:

  * ``env_field`` — mean-field stochastic tau-leap on aggregate counts (I, M);
  * ``env_agent`` — agent-level discrete-event simulator of messages, tool contacts and
    shared-memory reads/writes with explicit compartments, TTL expiry and permissions.

Every condition has one explicit seed (SEED_BASE + index) and one resumable JSON part file
under ``results/parts/``.  Every part records the SHA-256 of the code that produced it, of
its condition definition and the run constants (LESSONS L-81); ``--merge`` and ``--check``
refuse stale parts.  The merge is byte-deterministic.

Usage:
    python3 src/experiments.py                 # run missing conditions
    python3 src/experiments.py --force         # re-run every condition
    python3 src/experiments.py --only mf_grid  # one group
    python3 src/experiments.py --merge         # merge parts -> results/contamination_results.json
    python3 src/experiments.py --check         # check part provenance only
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from typing import Dict, List

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import theory as th                 # noqa: E402
import env_field as ef              # noqa: E402
import env_agent as ea              # noqa: E402

PARTS = os.path.join(ROOT, "results", "parts")
RESULTS = os.path.join(ROOT, "results", "contamination_results.json")
SEED_BASE = 20261218
N_SEEDS = 30
B_BOOT = 2000

# run constants of the two environments (stored in every part and in the merge)
FIELD = {"n_agents": 1000, "T": 300.0, "dt": 0.02, "late_frac": 0.3}
AGENT = {"n_agents": 480, "T": 150.0, "dt": 0.025, "late_frac": 0.3}
BRANCH = {"n_trials": 200, "dt": 0.05, "max_time": 160.0, "outbreak_size": 40}
INTRO = {"n_trials": 10, "T": 150.0, "dt": 0.05, "outbreak_frac": 0.08}

CODE_FILES = ("theory.py", "env_field.py", "env_agent.py", "experiments.py")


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
            "FIELD": FIELD, "AGENT": AGENT, "BRANCH": BRANCH, "INTRO": INTRO}


def _jsonable(o):
    if isinstance(o, th.Params):
        d = asdict(o)
        d["__params__"] = True
        return d
    if isinstance(o, dict):
        return {k: _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    return o


def condition_sha256(c: Dict) -> str:
    blob = json.dumps({"hyper": _jsonable(c["hyper"]), "theory": _jsonable(c["theory"]),
                       "seed": c["seed"], "n_seeds": N_SEEDS,
                       "constants": run_constants()}, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()


def provenance(c: Dict) -> Dict:
    return {"code_sha256": code_sha256(), "code_files": code_hashes(),
            "condition_sha256": condition_sha256(c), "constants": run_constants()}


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
        want = provenance(c)
        got = part.get("provenance") or {}
        if got.get("code_sha256") != want["code_sha256"]:
            probs.append("part %s was produced by different code" % c["id"])
        elif got.get("condition_sha256") != want["condition_sha256"]:
            probs.append("part %s was produced for a different condition" % c["id"])
    return probs


def _bootstrap(seed_arrays: Dict[str, List[float]], B: int = B_BOOT,
               boot_seed: int = 7) -> Dict:
    rng = np.random.default_rng(boot_seed)
    out: Dict[str, Dict] = {}
    n = None
    for k, arr in seed_arrays.items():
        a = np.asarray(arr, dtype=float)
        n = len(a)
        out[k] = {"mean": float(a.mean()), "seed": [float(v) for v in a]}
    idx = rng.integers(0, n, size=(B, n))
    for k, arr in seed_arrays.items():
        a = np.asarray(arr, dtype=float)
        means = a[idx].mean(axis=1)
        out[k]["lo"] = float(np.percentile(means, 2.5))
        out[k]["hi"] = float(np.percentile(means, 97.5))
    return out


def build_conditions() -> List[Dict]:
    conds: List[Dict] = []
    P0 = th.BASE

    def add(cid: str, group: str, env: str, hyper: Dict, theory: Dict) -> None:
        h = dict(hyper)
        if "params" in h:
            h["params"].check()
        conds.append({"id": cid, "group": group, "env": env, "hyper": h, "theory": theory})

    def theory_eq(P: th.Params) -> Dict:
        return {"x_star": th.x_eq(P), "m_star": th.m_eq(P), "tau": th.tau(P), "pi": th.pi(P),
                "R_sum": th.R_sum(P), "R0": th.R0(P), "L": th.L_ratio(P),
                "share_mem": th.share_memory(P), "share_tool": th.share_tool(P),
                "share_ext": th.share_external(P), "TTL": th.ttl(P)}

    def field_eq(cid, group, P, init_I=0, init_M=0, **kw):
        h = {"task": "equil", "params": P, "init_I": init_I, "init_M": init_M}
        h.update(FIELD)
        h.update(kw)
        add(cid, group, "field", h, theory_eq(P))

    def agent_eq(cid, group, P, init_I=0, init_M=0, **kw):
        h = {"task": "equil", "params": P, "init_I": init_I, "init_M": init_M}
        h.update(AGENT)
        h.update(kw)
        add(cid, group, "agent", h, theory_eq(P))

    # ------------------------------------------------------------ env A: grid (tau0, pi0)
    for i, tau0 in enumerate((0.30, 0.60, 0.90, 1.20)):
        for j, pi0 in enumerate((0.10, 0.30, 0.60, 0.90)):
            P = P0.with_(tau0=tau0, pi0=pi0)
            field_eq("mf_grid_%d_%d" % (i, j), "mf_grid", P)

    # ------------------------------------------------------------ env A: external seeding
    # the lam = 0 row starts from a seeded infection (init_I = 50): with L = 0 the system
    # has both the disease-free point and the endemic point (R-1)/R, and the rng-free
    # initial condition 0 would stay at the former forever
    for i, lam in enumerate((0.0, 0.005, 0.01, 0.02, 0.05, 0.10)):
        field_eq("mf_lam_%02d" % i, "mf_lambda", P0.with_(lam=lam), init_I=50 if lam == 0.0 else 0)

    # ------------------------------------------------------------ env A: single defences
    for i, f in enumerate((1.0, 0.75, 0.5, 0.4, 0.25)):
        field_eq("mf_ttl_%02d" % i, "mf_ttl", P0.with_(f_T=f))
    for i, s in enumerate((0.0, 0.25, 0.5, 0.6, 0.8)):
        field_eq("mf_san_%02d" % i, "mf_sanit", P0.with_(s=s))
    for i, C in enumerate((1.0, 1.25, 1.5, 2.0, 4.0)):
        field_eq("mf_part_%02d" % i, "mf_part", P0.with_(C=C))
    for i, p in enumerate((0.0, 0.1, 0.2, 0.3, 0.5)):
        field_eq("mf_prov_%02d" % i, "mf_prov", P0.with_(p=p))

    # ------------------------------------------------------------ env A: mixes
    mixes = [
        dict(C=2.0, p=0.1),
        dict(C=2.0, s=0.25),
        dict(f_T=0.5, s=0.25),
        dict(C=1.25, f_T=0.5, s=0.5, p=0.1),
        dict(C=2.0, f_T=0.75, s=0.25, p=0.05),
        dict(C=1.5, f_T=0.75, s=0.25, p=0.1),
        dict(C=1.25, p=0.25),
        dict(f_T=0.75, s=0.5, p=0.1),
    ]
    for i, kw in enumerate(mixes):
        field_eq("mf_mix_%02d" % i, "mf_mix", P0.with_(**kw))

    # ------------------------------------------------------------ env A: permission coupling
    # points on both sides of the coupling hyperbola theta_w*theta_r = 0.5
    for i, (tw, tr) in enumerate(((0.4, 1.0), (1.0, 0.5), (0.5, 0.5), (0.2, 0.2),
                                  (0.8, 1.0), (1.0, 0.8))):
        field_eq("mf_perm_%02d" % i, "mf_perm", P0.with_(theta_w=tw, theta_r=tr))

    # ------------------------------------------------------------ env A: branching (extinction)
    br = [("mf_br_00", 0.75, 0.50), ("mf_br_01", 0.60, 0.90),
          ("mf_br_02", 0.90, 0.20), ("mf_br_03", 0.45, 0.30)]
    for cid, tau0, pi0 in br:
        P = P0.with_(tau0=tau0, pi0=pi0, lam=0.0)
        u = th.extinct_fixed_point(P)
        # mean number of NEW infections caused by one index case in the subcritical regime
        total = th.R_sum(P) / (1.0 - th.R_sum(P)) if th.R_sum(P) < 1.0 else math.nan
        add(cid, "mf_extinct", "field",
            {"task": "branch", "params": P, "init_I": 1, "init_M": 0, **BRANCH},
            {"u": u, "R_sum": th.R_sum(P), "R0": th.R0(P), "mean_total": total})

    # ------------------------------------------------------------ env A: stale memory
    rs = [("mf_rs_00", 0.75, 0.50, 1), ("mf_rs_01", 0.75, 0.50, 2),
          ("mf_rs_02", 0.75, 0.50, 5), ("mf_rs_03", 0.75, 0.50, 10),
          ("mf_rs_04", 0.45, 0.30, 5), ("mf_rs_05", 0.75, 0.50, 5, dict(p=0.1))]
    for item in rs:
        cid, tau0, pi0, M0 = item[:4]
        kw = item[4] if len(item) > 4 else {}
        P = P0.with_(tau0=tau0, pi0=pi0, lam=0.0, **kw)
        add(cid, "mf_reseed", "field",
            {"task": "branch", "params": P, "init_I": 0, "init_M": M0, **BRANCH},
            {"u": th.extinct_fixed_point(P), "R_sum": th.R_sum(P), "R0": th.R0(P),
             "p_reignite": th.re_ignition_prob(P, M0),
             "reservoir": th.reservoir_cases(P, M0), "M0": float(M0)})

    # ------------------------------------------------------------ env B: baseline & lambda
    for i, lam in enumerate((0.005, 0.01, 0.02)):
        agent_eq("de_lam_%02d" % i, "de_base", P0.with_(lam=lam))

    # ------------------------------------------------------------ env B: grid
    grid_b = [(0.45, 0.30), (0.60, 0.60), (0.75, 0.75), (0.90, 0.60),
              (0.30, 0.90), (1.20, 0.10), (0.75, 0.25), (0.30, 0.30)]
    for i, (tau0, pi0) in enumerate(grid_b):
        agent_eq("de_grid_%02d" % i, "de_grid", P0.with_(tau0=tau0, pi0=pi0))

    # ------------------------------------------------------------ env B: permission coupling
    perms = [(0.2, 1.0), (0.4, 1.0), (1.0, 0.5), (1.0, 0.25), (0.4, 0.5), (0.0, 1.0), (1.0, 0.0),
             (0.8, 1.0), (1.0, 0.8), (0.8, 0.8)]
    for i, (tw, tr) in enumerate(perms):
        agent_eq("de_perm_%02d" % i, "de_perm", P0.with_(theta_w=tw, theta_r=tr))

    # ------------------------------------------------------------ env B: single defences
    for i, C in enumerate((2.0, 3.0, 4.0)):
        agent_eq("de_part_%02d" % i, "de_part", P0.with_(C=C))
    for i, f in enumerate((0.75, 0.5, 0.4)):
        agent_eq("de_ttl_%02d" % i, "de_ttl", P0.with_(f_T=f))
    for i, s in enumerate((0.25, 0.5, 0.75)):
        agent_eq("de_san_%02d" % i, "de_sanit", P0.with_(s=s))
    for i, p in enumerate((0.1, 0.2, 0.4)):
        agent_eq("de_prov_%02d" % i, "de_prov", P0.with_(p=p))

    # ------------------------------------------------------------ env B: mixes
    mixes_b = [
        dict(C=2.0, p=0.1),
        dict(C=2.0, s=0.25),
        dict(f_T=0.5, s=0.25),
        dict(C=2.0, f_T=0.75, s=0.25, p=0.05),
        dict(C=3.0, p=0.2, s=0.3),
    ]
    for i, kw in enumerate(mixes_b):
        agent_eq("de_mix_%02d" % i, "de_mix", P0.with_(**kw))

    # ------------------------------------------------------------ env B: introductions
    intro = [("de_intro_00", 0.75, 0.50), ("de_intro_01", 0.60, 0.90),
             ("de_intro_02", 0.90, 0.20), ("de_intro_03", 0.45, 0.30)]
    for cid, tau0, pi0 in intro:
        P = P0.with_(tau0=tau0, pi0=pi0, lam=0.0)
        add(cid, "de_intro", "agent",
            {"task": "outbreak", "params": P, "init_inf": 1, "init_items": 0, **INTRO},
            {"u": th.extinct_fixed_point(P), "R_sum": th.R_sum(P), "R0": th.R0(P)})

    # ------------------------------------------------------------ env B: stale memory
    reseed = [("de_rs_00", 0.75, 0.50, 2), ("de_rs_01", 0.75, 0.50, 5),
              ("de_rs_02", 0.75, 0.50, 10), ("de_rs_03", 0.45, 0.30, 10)]
    for cid, tau0, pi0, M0 in reseed:
        P = P0.with_(tau0=tau0, pi0=pi0, lam=0.0)
        add(cid, "de_reseed", "agent",
            {"task": "outbreak", "params": P, "init_inf": 0, "init_items": M0, **INTRO},
            {"u": th.extinct_fixed_point(P), "R_sum": th.R_sum(P), "R0": th.R0(P),
             "p_reignite": th.re_ignition_prob(P, M0),
             "reservoir": th.reservoir_cases(P, M0), "M0": float(M0)})

    for idx, c in enumerate(conds):
        c["seed"] = SEED_BASE + idx
    return conds


# ------------------------------------------------------------------ execution
def _run_condition(c: Dict) -> Dict:
    h = c["hyper"]
    P = h["params"]
    seed = c["seed"]
    if h["task"] == "equil" and c["env"] == "field":
        kw = {k: h[k] for k in ("n_agents", "T", "dt", "late_frac")}
        raw = ef.simulate_equilibrium(P, seed, N_SEEDS, init_I=h.get("init_I", 0),
                                      init_M=h.get("init_M", 0), **kw)
        return _bootstrap({"x": raw["x_late"], "m": raw["m_late"]})
    if h["task"] == "branch":
        raw = ef.simulate_branching(P, seed, N_SEEDS, h["n_trials"], dt=h["dt"],
                                    max_time=h["max_time"], outbreak_size=h["outbreak_size"],
                                    init_I=h["init_I"], init_M=h["init_M"])
        out = _bootstrap({"p_out": raw["p_out"]})
        if np.all(np.isfinite(raw["mean_total"])):
            b = _bootstrap({"mean_total": raw["mean_total"]})
            out["mean_total"] = b["mean_total"]
        return out
    if h["task"] == "equil" and c["env"] == "agent":
        kw = {k: h[k] for k in ("n_agents", "T", "dt", "late_frac")}
        raw = ea.simulate_equilibrium(P, seed, N_SEEDS, init_inf=h.get("init_I", 0),
                                      init_items=h.get("init_M", 0), **kw)
        return _bootstrap({"x": raw["x_late"], "m": raw["m_late"]})
    if h["task"] == "outbreak" and c["env"] == "agent":
        raw = ea.simulate_outbreak(P, seed, N_SEEDS, h["n_trials"], T=h["T"], dt=h["dt"],
                                   init_inf=h["init_inf"], init_items=h["init_items"],
                                   outbreak_frac=h["outbreak_frac"])
        return _bootstrap({"p_out": raw["p_out"]})
    raise KeyError((c["env"], h["task"]))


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
    # split by group so that a chunk never mixes very different run times
    groups: Dict[str, List[Dict]] = {}
    for c in todo:
        groups.setdefault(c["group"], []).append(c)
    chunks: List[List[Dict]] = [[] for _ in range(workers)]
    loads = [0.0] * workers
    weight = {"mf_extinct": 2.0, "mf_reseed": 2.0, "de_intro": 15.0, "de_reseed": 15.0}
    for g, cs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        i = int(np.argmin(loads))
        chunks[i].extend(cs)
        loads[i] += len(cs) * weight.get(g, 1.0 if g.startswith("mf") else 6.0)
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
                    "environments": ["env_field (mean-field stochastic tau-leap)",
                                     "env_agent (agent-level discrete-event simulator)"]},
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
          (len(out["conditions"]), os.path.basename(RESULTS), h[:16]))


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
