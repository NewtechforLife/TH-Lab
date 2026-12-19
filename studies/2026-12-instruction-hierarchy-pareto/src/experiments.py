"""Condition registry, per-condition runner and deterministic merge for Study 15.

Two independent CPU environments:

  * ``env_analytic`` — request-level Monte-Carlo engine (single-turn gates: single
    threshold, provenance-isolated dual gate, escalation gate, Lagrangian NP gate);
  * ``env_chain`` — discrete-event, agent-turn simulator of the multi-turn chain
    (Poisson attempts, binomial hijacks, per-turn Bernoulli refusals).

Every condition has one explicit seed (SEED_BASE + index) and one resumable JSON part file
under ``results/parts/``.  Every part records the SHA-256 of the code that produced it, of
its condition definition, of the run constants and of the part payload itself
(``part_sha256``; LESSONS L-81, L-99).  ``--merge``, ``--check`` and the number audit
refuse stale or edited parts.  The merge is byte-deterministic.

Usage:
    python3 src/experiments.py                 # run missing conditions
    python3 src/experiments.py --force         # re-run every condition
    python3 src/experiments.py --only eq_an    # one group
    python3 src/experiments.py --merge         # merge parts -> results/ih_results.json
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
import env_analytic as ea           # noqa: E402
import env_chain as ec              # noqa: E402

PARTS = os.path.join(ROOT, "results", "parts")
RESULTS = os.path.join(ROOT, "results", "ih_results.json")
SEED_BASE = 20261219
N_SEEDS = 30
B_BOOT = 2000

CONSTANTS = {"N_REQ": ea.N_REQ, "N_SESS": ec.N_SESS}

CODE_FILES = ("theory.py", "env_analytic.py", "env_chain.py", "experiments.py")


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
    """Provenance problems of one part against its registry condition.

    Besides the code hash, the stored condition hash and the payload seal, the part's
    own hyper-parameters, theory targets and seed are compared with the registry and
    the condition hash is re-derived from the part itself.  The hashes are unkeyed
    SHA-256 digests: they detect accidental or post-hoc edits, not an adversary who
    recomputes every digest after editing a measurement.
    """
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
        probs.append("part %s content hash mismatch (meas/hyper modified after the run)"
                     % cid)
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


# ------------------------------------------------------------------ closed-form records
def gate_theory(P: th.Params) -> Dict:
    d = th.dual_at_fpr(P.alpha, P.w, P.q, P.mu)
    return {"tau_single": th.tau_of_fpr(P.alpha), "fpr": P.alpha,
            "asr_single": th.asr_single_at_fpr(P.alpha, P.mu),
            "tau_U": d["tau_U"], "tau_X": d["tau_X"], "gap_tau": d["gap_tau"],
            "lam_np": d["lam_np"], "asr_dual": d["asr"], "asr_gain": th.asr_gain_at_fpr(
                P.alpha, P.w, P.q, P.mu)}


def chain_theory(P: th.Params, tau: float, x_override: float | None = None) -> Dict:
    x = th.x_of_tau(tau, P.mu) if x_override is None else x_override
    K = th.erosion_exposure(P.T, P.rho, P.delta, P.b)
    H = P.a * x * K
    return {"tau": tau, "x": x, "fpr": th.Phi(-tau), "K": K,
            "m_sum": th.m_sum(P.T, P.rho, P.delta), "H": H,
            "asr_T": 1.0 - math.exp(-H)}


def build_conditions() -> List[Dict]:
    conds: List[Dict] = []
    P0 = th.BASE

    def add(cid: str, group: str, env: str, hyper: Dict, theory: Dict) -> None:
        h = dict(hyper)
        if "params" in h:
            h["params"].check()
        conds.append({"id": cid, "group": group, "env": env, "hyper": h, "theory": theory})

    # =============================================================== environment A (single turn)
    # alpha sweep (frontier location)
    for i, al in enumerate((0.01, 0.02, 0.05, 0.10, 0.20, 0.30)):
        P = P0.with_(alpha=al)
        add("an_alpha_%02d" % i, "an_alpha", "analytic", {"task": "gate", "params": P},
            gate_theory(P))

    # mu sweep (signal separation)
    for i, mu in enumerate((1.0, 1.5, 2.0, 2.5, 3.0)):
        P = P0.with_(mu=mu)
        add("an_mu_%02d" % i, "an_mu", "analytic", {"task": "gate", "params": P},
            gate_theory(P))

    # (w, q) grid: provenance informativeness
    ws = (0.10, 0.30, 0.50, 0.70, 0.90)
    qs = (0.05, 0.10, 0.30, 0.50, 0.70)
    for i, w in enumerate(ws):
        for j, q in enumerate(qs):
            P = P0.with_(w=w, q=q)
            add("an_grid_%d_%d" % (i, j), "an_grid", "analytic", {"task": "gate", "params": P},
                gate_theory(P))

    # phase sweep: fix w = 0.30, move q across the boundary q = 1 - w = 0.70
    for i, q in enumerate((0.02, 0.05, 0.10, 0.20, 0.40, 0.60, 0.70, 0.90)):
        P = P0.with_(q=q)
        add("an_phase_%02d" % i, "an_phase", "analytic", {"task": "gate", "params": P},
            gate_theory(P))

    # escalation gate: gamma sweep across the critical price gamma_c = 10
    for i, gam in enumerate((2.0, 4.0, 5.0, 7.0, 9.0, 9.8, 10.0, 10.2, 12.0, 15.0)):
        P = P0.with_(gamma=gam)
        add("an_escal_%02d" % i, "an_escal", "analytic", {"task": "escal", "params": P},
            th.esc_opt(P))
    # escalation: verifier quality and cost variants (still baseline gamma = 5)
    esc_variants = [("kappa", 0.50), ("kappa", 0.70), ("kappa", 0.95),
                    ("alpha_p", 0.01), ("alpha_p", 0.10), ("alpha_p", 0.20),
                    ("lam", 0.5), ("lam", 2.0), ("c_v", 0.02), ("c_v", 0.10)]
    Pb = P0.with_(gamma=5.0)
    for i, (k, v) in enumerate(esc_variants):
        P = Pb.with_(**{k: v})
        add("an_escal_%02d" % (10 + i), "an_escal", "analytic", {"task": "escal", "params": P},
            th.esc_opt(P))

    # NP Lagrangian (unconstrained) dual gate
    for i, lnp in enumerate((0.5, 1.0, 3.0, 10.0)):
        tu, tx = th.tau_dual(lnp, P0.w, P0.q, P0.mu)
        add("an_np_%02d" % i, "an_np", "analytic",
            {"task": "np", "params": P0, "lam_np": lnp},
            {"tau_U": tu, "tau_X": tx, "fpr_dual": th.fpr_dual(tu, tx, P0.w),
             "asr_dual": th.asr_dual(tu, tx, P0.q, P0.mu)})

    # =============================================================== environment B (multi-turn chain)
    tau0 = th.tau_of_fpr(P0.alpha)          # baseline gate: FPR = alpha = 0.05

    for i, T in enumerate((1, 2, 4, 6, 8, 12)):
        P = P0.with_(T=T)
        add("ch_T_%02d" % i, "ch_T", "chain", {"task": "chain", "params": P, "tau": tau0},
            chain_theory(P, tau0))

    for i, rho in enumerate((0.0, 0.02, 0.05, 0.10, 0.20, 0.50)):
        P = P0.with_(rho=rho)
        add("ch_rho_%02d" % i, "ch_rho", "chain", {"task": "chain", "params": P, "tau": tau0},
            chain_theory(P, tau0))

    for i, delta in enumerate((0.10, 0.20, 0.40, 0.80)):
        P = P0.with_(delta=delta)
        add("ch_delta_%02d" % i, "ch_delta", "chain",
            {"task": "chain", "params": P, "tau": tau0}, chain_theory(P, tau0))

    for i, b in enumerate((0.0, 0.5, 1.0, 1.5, 2.0)):
        P = P0.with_(b=b)
        add("ch_b_%02d" % i, "ch_b", "chain", {"task": "chain", "params": P, "tau": tau0},
            chain_theory(P, tau0))

    for i, xt in enumerate((0.05, 0.10, 0.20, 0.36, 0.60)):
        tau = th.tau_of_x(xt, P0.mu)
        add("ch_tau_%02d" % i, "ch_tau", "chain", {"task": "chain", "params": P0, "tau": tau},
            chain_theory(P0, tau))

    # KKT optima for several targets and prices
    kkt_specs = [(0.05, 0.05), (0.10, 0.05), (0.15, 0.05), (0.20, 0.05), (0.30, 0.05),
                 (0.50, 0.05), (0.20, 0.01), (0.20, 0.10), (0.20, 0.20), (0.20, 0.50),
                 (0.10, 0.10), (0.80, 0.05)]
    for i, (eps, cr) in enumerate(kkt_specs):
        P = P0.with_(eps=eps, c_rho=cr)
        k = th.kkt_solve(P, eps)
        add("ch_opt_%02d" % i, "ch_opt", "chain", {"task": "kkt", "params": P, "eps": eps},
            k)

    # feasibility boundary at T = 1 (a K(0) = 0.20 < -ln(1-eps) for eps > 0.1813)
    for i, eps in enumerate((0.10, 0.17, 0.30)):
        P = P0.with_(T=1, eps=eps)
        k = th.kkt_solve(P, eps)
        add("ch_feas_%02d" % i, "ch_feas", "chain", {"task": "kkt", "params": P, "eps": eps}, k)

    # multi-turn Pareto frontier (single gate at several FPR targets)
    for i, al in enumerate((0.01, 0.02, 0.05, 0.10, 0.20, 0.30)):
        P = P0.with_(alpha=al)
        tau = th.tau_of_fpr(al)
        add("ch_pareto_%02d" % i, "ch_pareto", "chain",
            {"task": "chain", "params": P, "tau": tau}, chain_theory(P, tau))

    # multi-turn chain with the provenance-isolated dual gate
    for i, al in enumerate((0.02, 0.05, 0.10, 0.20, 0.30)):
        P = P0.with_(alpha=al)
        d = th.dual_at_fpr(al, P.w, P.q, P.mu)
        tau = th.tau_of_fpr(al)
        th_d = chain_theory(P, tau, x_override=d["asr"])
        th_d["tau"] = None
        th_d["x_single"] = th.x_of_tau(tau, P.mu)
        th_d["asr_dual_single"] = d["asr"]
        add("ch_dual_%02d" % i, "ch_dual", "chain",
            {"task": "dualchain", "params": P}, th_d)

    for idx, c in enumerate(conds):
        c["seed"] = SEED_BASE + idx
    return conds


# ------------------------------------------------------------------ execution
def _run_condition(c: Dict) -> Dict:
    h = c["hyper"]
    P = h["params"]
    seed = c["seed"]
    task = h["task"]
    if task == "gate":
        raw = ea.run_gate(P, seed, N_SEEDS)
        return _bootstrap(raw)
    if task == "escal":
        raw = ea.run_escal(P, seed, N_SEEDS)
        return _bootstrap(raw)
    if task == "np":
        raw = ea.run_np(P, seed, N_SEEDS, h["lam_np"])
        return _bootstrap(raw)
    if task == "chain":
        tau = h["tau"]
        raw = ec.simulate_chain(seed, N_SEEDS, P.T, P.a, P.b, P.delta, P.rho,
                                th.x_of_tau(tau, P.mu), th.Phi(-tau))
        return _bootstrap(raw)
    if task == "dualchain":
        x = c["theory"]["x"]
        tau = th.tau_of_fpr(P.alpha)
        raw = ec.simulate_chain(seed, N_SEEDS, P.T, P.a, P.b, P.delta, P.rho, x,
                                th.Phi(-tau))
        return _bootstrap(raw)
    if task == "kkt":
        k = th.kkt_solve(P, h["eps"])
        if not k["feasible"]:
            # best the gate can do: accept everything (x = 1), rho = 0, FPR ~ 0
            raw = ec.simulate_chain(seed, N_SEEDS, P.T, P.a, P.b, P.delta, 0.0, 1.0, 0.0)
            return _bootstrap(raw)
        raw = ec.simulate_chain(seed, N_SEEDS, P.T, P.a, P.b, P.delta, k["rho"], k["x"],
                                k["FPR"])
        return _bootstrap(raw)
    raise KeyError(task)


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
        loads[i] += len(cs) * (1.0 if cs[0]["env"] == "analytic" else 1.5)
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
                    "environments": ["env_analytic (request-level Monte Carlo)",
                                     "env_chain (discrete-event agent-turn chain)"]},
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
