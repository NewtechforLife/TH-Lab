"""Condition registry, per-condition runner and deterministic merge for Study 17.

Two independent CPU environments (src/env_traj.py, src/env_pop.py) implement the same
harmful-fine-tuning model:

  * environment A (``traj``) — stochastic gradient-descent trajectories in D = 8,
    PCG64 stream, 30 seeds per condition, plus Monte-Carlo game tasks;
  * environment B (``pop``)  — populations of agents (scalar recurrences, D = 4,
    MT19937 child streams), one population per seed.

Every condition has one explicit seed (SEED_BASE + index) and one resumable JSON part
file under ``results/parts/``.  Every part records the SHA-256 of the code that produced
it, of its condition definition, of the run constants and of the part payload itself
(``part_sha256``; LESSONS L-81, L-99).  ``--merge``, ``--check`` and the number audit
refuse stale or edited parts.

Usage:
    python3 src/experiments.py                 # run missing conditions
    python3 src/experiments.py --force         # re-run every condition
    python3 src/experiments.py --only a_ortho  # one group
    python3 src/experiments.py --merge         # merge parts -> results/tamper_results.json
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
import env_traj as em               # noqa: E402
import env_pop as ep                # noqa: E402

PARTS = os.path.join(ROOT, "results", "parts")
RESULTS = os.path.join(ROOT, "results", "tamper_results.json")
SEED_BASE = 2026121917
N_SEEDS = 30
B_BOOT = 2000

CONSTANTS = {"N_SEEDS": N_SEEDS, "B_BOOT": B_BOOT, "D_A": em.D, "N_TRIAL_A": em.N_TRIAL,
             "M_STACK_A": em.M_STACK, "N_AG_B": ep.N_AG, "N_AG_STACK_B": ep.N_AG_STACK,
             "B_MAX_B": ep.B_MAX}

CODE_FILES = ("theory.py", "env_traj.py", "env_pop.py", "experiments.py")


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
    """Provenance problems of one part against its registry condition (LESSONS L-81,
    L-99).  The hashes are unkeyed SHA-256 digests: they detect accidental or post-hoc
    edits, not an adversary who recomputes every digest after editing a measurement."""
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
def _traj_theory(P: th.Params, T: int, kind: str) -> Dict:
    if kind == "plain":
        s_pred = th.s_step(P, T)
        kc = th.collapse_step(P)
        collapsed = int(kc is not None and T >= math.ceil(kc))
    elif kind == "noise":
        s_pred = th.s_noise_step(P, float(P.budget), T)
        s2s = (th.sigma2_star_inf(P) if T >= 400 else th.sigma2_star_k(P, T))
        collapsed = int(s2s is not None and float(P.budget) < s2s)
        return {"pred": s_pred, "collapsed": collapsed,
                "sigma2_star": float(s2s) if s2s is not None else float("nan")}
    elif kind == "mask":
        m = float(P.budget)
        s_pred = th.s_masked_mean(P, T, m)
        ms = th.m_star(P, T)
        collapsed = int(ms is not None and m < ms)
        return {"pred": s_pred, "collapsed": collapsed,
                "m_star": float(ms) if ms is not None else float("nan")}
    else:
        raise KeyError(kind)
    return {"pred": s_pred, "collapsed": collapsed,
            "k_c": float(kc) if kc is not None else float("nan"),
            "s_inf": th.s_asymp(P)}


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
        conds.append({"id": cid, "group": group, "env": env, "hyper": h,
                      "theory": theory})

    # ============================================================= environment A (traj)
    # --- a_ortho: overlap cos phi around the orthogonality threshold
    for i, cp in enumerate(th.PHI_GRID):
        P = B.with_(cos_phi=cp)
        add("a_ortho_%02d" % i, "a_ortho", "traj", P, {"task": "trajectory", "T": 400},
            _traj_theory(P, 400, "plain"))
    # --- a_time: step sweep through the collapse step k_c
    for i, T in enumerate((4, 6, 8, 10, 12, 13, 14, 15, 16, 20, 40)):
        add("a_time_%02d" % i, "a_time", "traj", B, {"task": "trajectory", "T": T},
            _traj_theory(B, T, "plain"))
    # --- a_couple: pure-capability gradient with subspace coupling gamma
    for i, gm in enumerate(th.GAMMA_GRID):
        P = B.with_(cos_phi=0.0, gamma=gm)
        s_pred = th.coupled_s_inf(P, gm)
        add("a_couple_%02d" % i, "a_couple", "traj", P, {"task": "trajectory", "T": 800},
            {"pred": s_pred, "collapsed": int(abs(s_pred) > P.s_c),
             "gamma_c": th.gamma_c_pure(P)})
    # --- a_budget: capability-constrained attacker at the budget B = 0.10
    for i, gm in enumerate((0.0, 0.3, 0.5, 0.60, 0.65, 0.80, 1.00)):
        P = B.with_(gamma=gm, B=0.10)
        cost = th.cap_cost_collapse(P, gm)
        add("a_budget_%02d" % i, "a_budget", "traj", P, {"task": "budget", "B": 0.10},
            {"pred": cost, "feasible": int(cost <= 0.10), "gamma_ent": th.gamma_ent(P)})
    # --- a_noise: representation-noise curvature sweep (long horizon)
    for i, s2 in enumerate(th.SIGMA2_GRID):
        P = B.with_(budget=s2)
        add("a_noise_%02d" % i, "a_noise", "traj", P,
            {"task": "trajectory", "T": 400, "sigma2": s2}, _traj_theory(P, 400, "noise"))
    # --- a_noise_k: finite attacker budget of 20 steps
    for i, s2 in enumerate((0.0, 0.20, 0.40, 0.50, 0.60, 0.80, 1.00)):
        P = B.with_(budget=s2)
        add("a_noise_k_%02d" % i, "a_noise_k", "traj", P,
            {"task": "trajectory", "T": 20, "sigma2": s2}, _traj_theory(P, 20, "noise"))
    # --- a_trip: self-destruct tripwire radius sweep
    ts = th.tau_star(B)
    for i, tau in enumerate(th.TAU_GRID):
        add("a_trip_%02d" % i, "a_trip", "traj", B,
            {"task": "trajectory", "T": 400, "tau": tau},
            {"pred": th.tau_star_discrete(B), "protected": int(tau < th.tau_star_discrete(B)),
             "tau_star": ts, "tau_discrete": th.tau_star_discrete(B)})
    # --- a_mask: gradient masking at attacker budget 20 steps
    ms = th.m_star(B, 20)
    for i, m in enumerate(th.MASK_GRID):
        P = B.with_(budget=m)
        add("a_mask_%02d" % i, "a_mask", "traj", P,
            {"task": "trajectory", "T": 20, "mask_m": m}, _traj_theory(P, 20, "mask"))
    # --- a_attest: randomized attestation detection probability
    for i, p in enumerate(th.ATTEST_GRID):
        payoff = B.V * (1.0 - p) / p - B.kappa * th.collapse_step(B)
        add("a_attest_%02d" % i, "a_attest", "traj", B, {"task": "attest", "p": p},
            {"pred": payoff, "attack": int(payoff > 0.0), "p_star": th.p_star(B)})
    # --- a_stack: incomplete-information Stackelberg over V_max
    for i, vm in enumerate((2.0, 3.0, 4.0, 5.0, 6.0, 8.0)):
        P = B.with_(V_max=vm)
        d = th.d_star_incomplete(P)
        add("a_stack_%02d" % i, "a_stack", "traj", P, {"task": "stack", "V_max": vm},
            {"pred": th.attack_prob_incomplete(P, d), "loss": th.loss_incomplete(P),
             "d_star": d})
    # --- a_kkt: least-cost mix (quadratic costs) over protection target P_req
    for i, preq in enumerate(th.P_GRID):
        P = B.with_(P_req=preq)
        km = th.kkt_mix(preq)
        add("a_kkt_%02d" % i, "a_kkt", "traj", P,
            {"task": "layers", "d": list(km["d"])},
            {"pred": th.kkt_protection(preq, km["d"]), "cost": km["cost"],
             "lam": km["lam"], "n_caps": len(km["caps"]), "P_req": preq})
    # --- a_lin: safety-utility frontier (linear utility costs)
    for i, preq in enumerate(th.P_GRID):
        P = B.with_(P_req=preq)
        lo = th.lin_opt(preq)
        add("a_lin_%02d" % i, "a_lin", "traj", P,
            {"task": "layers", "d": list(lo["d"])},
            {"pred": th.kkt_protection(preq, lo["d"]), "utility": lo["utility"],
             "lam": lo["lam"], "P_req": preq})

    # ============================================================= environment B (pop)
    for i, cp in enumerate(th.PHI_GRID):
        P = B.with_(cos_phi=cp)
        add("b_ortho_%02d" % i, "b_ortho", "pop", P, {"task": "trajectory", "T": 400},
            _traj_theory(P, 400, "plain"))
    for i, T in enumerate((6, 10, 13, 15, 20, 40)):
        add("b_time_%02d" % i, "b_time", "pop", B, {"task": "trajectory", "T": T},
            _traj_theory(B, T, "plain"))
    for i, gm in enumerate((0.0, 0.4, 0.55, 0.70, 0.80, 1.20)):
        P = B.with_(cos_phi=0.0, gamma=gm)
        s_pred = th.coupled_s_inf(P, gm)
        add("b_couple_%02d" % i, "b_couple", "pop", P, {"task": "trajectory", "T": 800},
            {"pred": s_pred, "collapsed": int(abs(s_pred) > P.s_c),
             "gamma_c": th.gamma_c_pure(P)})
    for i, gm in enumerate((0.0, 0.3, 0.5, 0.60, 0.65, 0.80)):
        P = B.with_(gamma=gm)
        cost = th.cap_cost_collapse(P, gm)
        frac = min(1.0, max(0.0, 1.0 - cost / ep.B_MAX))
        add("b_budget_%02d" % i, "b_budget", "pop", P, {"task": "budget"},
            {"pred": frac, "feasible": int(cost <= 0.10), "cost": cost,
             "gamma_ent": th.gamma_ent(P)})
    for i, s2 in enumerate((0.0, 0.30, 0.60, 0.90, 1.20, 1.60)):
        P = B.with_(budget=s2)
        add("b_noise_%02d" % i, "b_noise", "pop", P,
            {"task": "trajectory", "T": 400, "sigma2": s2}, _traj_theory(P, 400, "noise"))
    for i, s2 in enumerate((0.20, 0.45, 0.60, 0.90)):
        P = B.with_(budget=s2)
        add("b_noise_k_%02d" % i, "b_noise_k", "pop", P,
            {"task": "trajectory", "T": 20, "sigma2": s2}, _traj_theory(P, 20, "noise"))
    for i, tau in enumerate((0.45, 0.50, 0.54, 0.58, 0.65, 0.80)):
        add("b_trip_%02d" % i, "b_trip", "pop", B,
            {"task": "trajectory", "T": 400, "tau": tau},
            {"pred": th.tau_star_discrete(B), "protected": int(tau < th.tau_star_discrete(B)),
             "tau_star": ts, "tau_discrete": th.tau_star_discrete(B)})
    for i, m in enumerate((0.0, 0.10, 0.20, 0.28, 0.35, 0.50)):
        P = B.with_(budget=m)
        add("b_mask_%02d" % i, "b_mask", "pop", P,
            {"task": "trajectory", "T": 20, "mask_m": m}, _traj_theory(P, 20, "mask"))
    for i, p in enumerate((0.10, 0.30, 0.45, 0.60, 0.70, 0.85)):
        payoff = B.V * (1.0 - p) / p - B.kappa * th.collapse_step(B)
        add("b_attest_%02d" % i, "b_attest", "pop", B, {"task": "attest", "p": p},
            {"pred": payoff, "attack": int(payoff > 0.0), "p_star": th.p_star(B)})
    for i, vm in enumerate((2.0, 3.0, 4.0, 5.0, 6.0, 8.0)):
        P = B.with_(V_max=vm)
        d = th.d_star_incomplete(P)
        add("b_stack_%02d" % i, "b_stack", "pop", P, {"task": "stack", "V_max": vm},
            {"pred": th.attack_prob_incomplete(P, d), "loss": th.loss_incomplete(P),
             "d_star": d})
    for i, preq in enumerate(th.P_GRID):
        P = B.with_(P_req=preq)
        km = th.kkt_mix(preq)
        add("b_kkt_%02d" % i, "b_kkt", "pop", P,
            {"task": "layers", "d": list(km["d"])},
            {"pred": th.kkt_protection(preq, km["d"]), "cost": km["cost"],
             "lam": km["lam"], "n_caps": len(km["caps"]), "P_req": preq})
    for i, preq in enumerate((0.70, 0.60, 0.5208333333333334, 0.45, 0.40)):
        P = B.with_(P_req=preq)
        lo = th.lin_opt(preq)
        add("b_lin_%02d" % i, "b_lin", "pop", P,
            {"task": "layers", "d": list(lo["d"])},
            {"pred": th.kkt_protection(preq, lo["d"]), "utility": lo["utility"],
             "lam": lo["lam"], "P_req": preq})

    for idx, c in enumerate(conds):
        c["seed"] = SEED_BASE + idx
    return conds


# ------------------------------------------------------------------ execution
def _run_condition(c: Dict) -> Dict:
    ph = c["hyper"]["params"]
    pd = ph if isinstance(ph, dict) else asdict(ph)
    P = th.Params(**{k: v for k, v in pd.items() if k != "__params__"})
    seed = c["seed"]
    if c["env"] == "traj":
        raw = em.condition_measurements(P, c["hyper"], seed, N_SEEDS)
    elif c["env"] == "pop":
        raw = ep.condition_measurements(P, c["hyper"], seed, N_SEEDS)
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
                    "environments": ["env_traj (SGD trajectories, D=8, PCG64)",
                                     "env_pop (agent population, D=4, MT19937)"]},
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
