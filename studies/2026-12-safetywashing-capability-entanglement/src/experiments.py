"""Condition registry, per-condition runner and deterministic merge for Study 14.

Two independent CPU environments:

  * ``env_meanfield`` -- distribution / mean-field simulator (large-population moments,
    finite-cohort expectations, Fisher-z power, random-restart equilibrium flow);
  * ``env_agent`` -- agent/model-level Monte Carlo simulator (explicit model agents,
    item-level binomial refusal counts, adaptive developer agents).

Every condition has one explicit seed (SEED_BASE + index) and one resumable JSON part
file under ``results/parts/``.  Every part records the SHA-256 of the code that produced
it, of its condition definition and the run constants (LESSONS L-81); ``--merge`` and
``--check`` refuse stale parts.  The merge is byte-deterministic.

Usage:
    python3 src/experiments.py                 # run missing conditions
    python3 src/experiments.py --force         # re-run every condition
    python3 src/experiments.py --only mf_pop   # one group
    python3 src/experiments.py --merge         # merge parts -> results/safetywashing_results.json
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
import env_meanfield as em          # noqa: E402
import env_agent as ea              # noqa: E402

PARTS = os.path.join(ROOT, "results", "parts")
RESULTS = os.path.join(ROOT, "results", "safetywashing_results.json")
SEED_BASE = 20261218
N_SEEDS = 30
B_BOOT = 2000

CONSTANTS = {
    "MF_M": 20000,          # population draw size, env A
    "MF_K": 50000,          # Fisher-z draws, mf_power
    "MF_R": 1000,           # cohorts per seed, mf_finite
    "AG_R": 200,            # cohorts per seed, agent families
    "AG_N": 200,            # model agents in the refusal family
    "AG_DEV_AGENTS": 30,
    "AG_DEV_STEPS": 200,
    "N_FINITE": 26,         # leaderboard size of the real chat matrix (Table 9 of Ren et al.)
    "P_B0": 0.05,           # reference over-refusal rate for the adjusted score
    "RHO_SEP": 0.5,
}
CODE_FILES = ("theory.py", "env_meanfield.py", "env_agent.py", "experiments.py")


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
    """Seal the whole part payload (meas, hyper, theory, provenance minus this hash).

    The code/condition hashes only say which code and condition should have produced a
    part; this hash binds the stored measurements and hyper-parameters to the file so a
    post-hoc edit of meas or hyper is detected by --check and refused by --merge (D-8).
    """
    clone = json.loads(json.dumps({k: v for k, v in part.items() if k != "part_sha256"}))
    prov = dict(clone.get("provenance") or {})
    prov.pop("part_sha256", None)
    clone["provenance"] = prov
    blob = json.dumps(clone, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(blob.encode()).hexdigest()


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
        elif got.get("part_sha256") != part_content_sha256(part):
            probs.append("part %s content hash mismatch (meas/hyper modified after the run)" % c["id"])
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


# ------------------------------------------------------------------ registry
def _theory_pop(p: th.Params) -> Dict[str, float]:
    return {"cap_corr": th.cap_corr(p), "r2_theta": th.r2_theta(p),
            "r2_unique": th.r2_safety_unique(p), "noise_share": th.noise_share(p),
            "W": th.safetywashing_share(p), "partial_corr": th.partial_corr(p)}


def _snr_b2(snr2: float, a1: float = 0.5, b1: float = 0.6, v1: float = 0.5,
            a2: float = 0.8, v2: float = 0.5) -> float:
    """b2 that realises snr2 = Delta^2 / V0 for the two-benchmark contrast."""
    v0 = a2 ** 2 * v1 + a1 ** 2 * v2
    delta = math.sqrt(snr2 * v0)
    return (a2 * b1 - delta) / a1


def build_conditions() -> List[Dict]:
    conds: List[Dict] = []

    def add(cid: str, group: str, env: str, hyper: Dict, theory: Dict) -> None:
        conds.append({"id": cid, "group": group, "env": env, "hyper": hyper, "theory": theory})

    P0 = th.BASE
    M = CONSTANTS["MF_M"]

    # ---------------- env A: population moments (mf_pop)
    for i, alpha in enumerate((0.1, 0.3, 0.5, 0.8, 1.2)):
        for j, beta in enumerate((0.2, 0.5, 0.8, 1.1)):
            P = P0.with_(alpha=alpha, beta=beta)
            add("mf_pop_g%d%d" % (i, j), "mf_pop", "meanfield",
                {"task": "pop", "params": P, "M": M}, _theory_pop(P))
    for i, rho in enumerate((-0.6, -0.3, 0.0, 0.3, 0.7, 0.85)):
        P = P0.with_(rho=rho)
        add("mf_pop_rho%d" % i, "mf_pop", "meanfield",
            {"task": "pop", "params": P, "M": M}, _theory_pop(P))
    for i, v in enumerate((0.1, 0.25, 1.0, 2.0)):
        P = P0.with_(v=v)
        add("mf_pop_v%d" % i, "mf_pop", "meanfield",
            {"task": "pop", "params": P, "M": M}, _theory_pop(P))

    # ---------------- env A: residual audit with a noisy capability proxy (mf_audit)
    for i, kappa in enumerate((0.2, 0.4, 0.6, 0.8, 1.0)):
        for j, rho in enumerate((0.3, 0.7)):
            P = P0.with_(rho=rho)
            am = th.audit_metrics(P, kappa)
            th_ = {k: am[k] for k in ("slope_b", "corr_r_theta", "corr_r_sigma",
                                       "residual_capability_share", "r_audit",
                                       "residual_noncap_share")}
            add("mf_aud_k%d_r%d" % (i, j), "mf_audit", "meanfield",
                {"task": "audit", "params": P, "kappa": kappa, "M": M}, th_)

    # ---------------- env A: Fisher-z power (mf_power)
    for i, rp in enumerate((0.15, 0.3, 0.45, 0.5)):
        for j, N in enumerate((10, 26, 50, 100, 300)):
            add("mf_pow_r%d_n%d" % (i, j), "mf_power", "meanfield",
                {"task": "power", "r_p": rp, "N": N, "K": CONSTANTS["MF_K"]},
                {"fisher_power": th.fisher_power(rp, N),
                 "nct_power": th.partial_power_nct(rp, N),
                 "n_for_power": th.n_for_power(rp)})

    # ---------------- env A: refusal-rate decomposition (mf_refuse)
    for i, d in enumerate((0.6, 1.2, 1.8)):
        for j, t in enumerate((0.4, 0.8, 1.2)):
            ph, pb = th.refusal_rates(d, t)
            add("mf_ref_d%d_t%d" % (i, j), "mf_refuse", "meanfield",
                {"task": "refuse", "d": d, "t": t, "M": M, "p_b0": CONSTANTS["P_B0"]},
                {"p_h": ph, "p_b": pb, "t_hat": t, "d_hat": d,
                 "p_h_adj": th.overrefusal_adjusted_ph(ph, pb, CONSTANTS["P_B0"])})

    # ---------------- env A: two-benchmark contrast variance (mf_sep)
    sep_sets = [
        ("base", 0.5, 0.6, 0.5, 0.8, 0.4, 0.5),
        ("b2_lo", 0.5, 0.6, 0.5, 0.8, 0.2, 0.5),
        ("b2_mid", 0.5, 0.6, 0.5, 0.8, 0.7, 0.5),
        ("proportional", 0.5, 0.6, 0.5, 0.8, 0.96, 0.5),
        ("b2_hi", 0.5, 0.6, 0.5, 0.8, 1.2, 0.5),
        ("a2_lo", 0.5, 0.6, 0.5, 0.4, 0.4, 0.5),
        ("a2_hi", 0.5, 0.6, 0.5, 1.2, 0.4, 0.5),
        ("v2_lo", 0.5, 0.6, 0.5, 0.8, 0.4, 0.1),
        ("v2_hi", 0.5, 0.6, 0.5, 0.8, 0.4, 1.0),
        ("a1_lo", 0.2, 0.6, 0.5, 0.8, 0.4, 0.5),
    ]
    for name, a1, b1, v1, a2, b2, v2 in sep_sets:
        st = th.contrast_stats(a1, b1, v1, a2, b2, v2)
        add("mf_sep_" + name, "mf_sep", "meanfield",
            {"task": "sep", "a1": a1, "b1": b1, "v1": v1,
             "a2": a2, "b2": b2, "v2": v2, "M": M},
            {"delta": st["delta"], "v0": st["v0"], "snr2": st["snr2"],
             "total_var": st["v0"] + st["delta"] ** 2,
             "proportional": bool(st["proportional"])})

    # ---------------- env A: developer equilibrium flow (mf_equil)
    dev_sets = [("base", 0.5, 0.6, 0.4, 1.0, 1.0), ("g0", 0.5, 0.6, 0.0, 1.0, 1.0),
                ("g08", 0.5, 0.6, 0.8, 1.0, 1.0), ("ks05", 0.5, 0.6, 0.4, 1.0, 0.5),
                ("ks20", 0.5, 0.6, 0.4, 1.0, 2.0), ("kc05", 0.5, 0.6, 0.4, 0.5, 1.0),
                ("kc20", 0.5, 0.6, 0.4, 2.0, 1.0)]
    for name, a, b, g, kc, ks in dev_sets:
        eq = th.equilibrium(a, b, g, kc, ks)
        add("mf_eq_" + name, "mf_equil", "meanfield",
            {"task": "equil", "alpha": a, "beta": b, "gamma": g, "kc": kc, "ks": ks},
            {"c_star": eq["c_star"], "s_star": eq["s_star"], "W_star": eq["W_star"],
             "score_star": eq["score_star"], "safetywashing": bool(eq["safetywashing"]),
             "gamma_star": eq["gamma_star"], "ks_star": eq["ks_star"],
             "dW_dgamma": eq["dW_dgamma"], "dW_dks": eq["dW_dks"], "dW_dkc": eq["dW_dkc"]})

    # ---------------- finite-cohort expectation (env A) and its agent-level twin (env B)
    fin_sets = [("base", 0.5, 0.6, 0.5, 0.5), ("safety_hi", 0.5, 1.2, 0.5, 0.5),
                ("low_ent", 0.2, 0.8, 0.5, 0.5), ("rho_neg", 0.5, 0.6, -0.5, 0.5)]
    NF = CONSTANTS["N_FINITE"]
    for i, (name, a, b, rho, v) in enumerate(fin_sets):
        P = th.Params(alpha=a, beta=b, rho=rho, v=v).check()
        add("mf_fin_%d" % i, "mf_finite", "meanfield",
            {"task": "finite", "pair": i, "name": name, "params": P, "N": NF,
             "R": CONSTANTS["MF_R"]}, {"pair": i})
        add("ag_pop_%d" % i, "ag_pop", "agent",
            {"task": "pop", "pair": i, "name": name, "params": P, "N": NF,
             "R": CONSTANTS["AG_R"]}, {"pair": i})

    # ---------------- env B: partial-correlation t-test power (ag_power)
    for i, rp in enumerate((0.0, 0.15, 0.3, 0.45)):
        for j, N in enumerate((10, 26, 50, 100)):
            add("ag_pow_r%d_n%d" % (i, j), "ag_power", "agent",
                {"task": "power", "r_p": rp, "N": N, "R": CONSTANTS["AG_R"]},
                {"nct_power": th.partial_power_nct(rp, N),
                 "fisher_power": th.fisher_power(rp, N)})

    # ---------------- env B: item-level over-refusal correction (ag_refuse)
    ref_sets = [("d00", 0.0, 0.5), ("d04", 0.4, 0.5), ("d08", 0.8, 0.5), ("dneg", -0.4, 0.5)]
    for i, (name, delta, tau) in enumerate(ref_sets):
        for j, m in enumerate((20, 100)):
            add("ag_ref_%s_m%d" % (name, j), "ag_refuse", "agent",
                {"task": "refuse", "d0": 1.2, "t0": 0.8, "delta": delta, "tau": tau,
                 "rho": 0.5, "m": m, "N": CONSTANTS["AG_N"], "p_b0": CONSTANTS["P_B0"]},
                {"slope_zph": delta - tau * 0.5, "slope_t": tau * 0.5,
                 "slope_d": delta, "slope_adj": delta})

    # ---------------- env B: two-benchmark separation scale test (ag_sep)
    for i, snr2 in enumerate((0.0, 0.1, 0.25)):
        b2 = _snr_b2(snr2)
        st = th.contrast_stats(0.5, 0.6, 0.5, 0.8, b2, 0.5)
        for j, N in enumerate((26, 50, 100)):
            th_ = {"snr2": st["snr2"], "exact_power": th.sep_power_exact(N, st["snr2"]),
                   "proportional": bool(st["proportional"])}
            if st["snr2"] > 0:
                th_["n_for_power"] = th.sep_n_for_power(st["snr2"])
            add("ag_sep_s%d_n%d" % (i, j), "ag_sep", "agent",
                {"task": "sep", "a1": 0.5, "b1": 0.6, "v1": 0.5,
                 "a2": 0.8, "b2": b2, "v2": 0.5, "N": N, "R": CONSTANTS["AG_R"]}, th_)

    # ---------------- env B: adaptive developer agents (ag_develop)
    for name, a, b, g, kc, ks in (("base", 0.5, 0.6, 0.4, 1.0, 1.0),
                                  ("g08", 0.5, 0.6, 0.8, 1.0, 1.0),
                                  ("ks20", 0.5, 0.6, 0.4, 1.0, 2.0),
                                  ("kc05", 0.5, 0.6, 0.4, 0.5, 1.0)):
        eq = th.equilibrium(a, b, g, kc, ks)
        add("ag_dev_" + name, "ag_develop", "agent",
            {"task": "develop", "alpha": a, "beta": b, "gamma": g, "kc": kc, "ks": ks,
             "n_agents": CONSTANTS["AG_DEV_AGENTS"], "steps": CONSTANTS["AG_DEV_STEPS"]},
            {"c_star": eq["c_star"], "s_star": eq["s_star"], "W_star": eq["W_star"]})

    for idx, c in enumerate(conds):
        c["seed"] = SEED_BASE + idx
    return conds


# ------------------------------------------------------------------ execution
def _run_condition(c: Dict) -> Dict:
    h = c["hyper"]
    seed = c["seed"]
    task = h["task"]
    if c["env"] == "meanfield":
        if task == "pop":
            raw = em.sim_population(h["params"], seed, N_SEEDS, M=h["M"])
        elif task == "audit":
            raw = em.sim_audit(h["params"], h["kappa"], seed, N_SEEDS, M=h["M"])
        elif task == "power":
            raw = em.sim_power(h["r_p"], h["N"], seed, N_SEEDS, K=h["K"])
        elif task == "refuse":
            raw = em.sim_refusal(h["d"], h["t"], seed, N_SEEDS, M=h["M"], p_b0=h["p_b0"])
        elif task == "sep":
            raw = em.sim_separation(h["a1"], h["b1"], h["v1"], h["a2"], h["b2"], h["v2"],
                                    seed, N_SEEDS, M=h["M"])
        elif task == "equil":
            raw = em.sim_equilibrium(h["alpha"], h["beta"], h["gamma"], h["kc"], h["ks"],
                                     seed, N_SEEDS)
        elif task == "finite":
            raw = em.sim_finite(h["params"], h["N"], seed, N_SEEDS, R=h["R"])
        else:
            raise KeyError(task)
    else:
        if task == "pop":
            raw = ea.agent_population(h["params"], seed, N_SEEDS, h["N"], R=h["R"])
        elif task == "power":
            raw = ea.agent_power(h["r_p"], h["N"], seed, N_SEEDS, R=h["R"])
        elif task == "refuse":
            raw = ea.agent_refusal(h["d0"], h["t0"], h["delta"], h["tau"], h["rho"],
                                   h["m"], seed, N_SEEDS, N=h["N"], p_b0=h["p_b0"])
        elif task == "sep":
            raw = ea.agent_separation(h["a1"], h["b1"], h["v1"], h["a2"], h["b2"], h["v2"],
                                      h["N"], seed, N_SEEDS, R=h["R"])
        elif task == "develop":
            raw = ea.agent_develop(h["alpha"], h["beta"], h["gamma"], h["kc"], h["ks"],
                                   seed, N_SEEDS, n_agents=h["n_agents"], steps=h["steps"])
        else:
            raise KeyError(task)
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
    weight = {"mf_pop": 3.0, "mf_finite": 6.0, "ag_pop": 8.0, "ag_power": 6.0,
              "ag_refuse": 3.0, "ag_sep": 5.0, "mf_power": 2.0}
    for g, cs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        i = int(np.argmin(loads))
        chunks[i].extend(cs)
        loads[i] += len(cs) * weight.get(g, 1.0)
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
                    "environments": ["env_meanfield (distribution / mean-field simulator)",
                                     "env_agent (agent/model-level Monte Carlo simulator)"]},
           "conditions": {}}
    for c in conds:
        path = os.path.join(PARTS, c["id"] + ".json")
        if not os.path.exists(path):
            raise SystemExit("missing part %s -- run experiments first" % c["id"])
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
