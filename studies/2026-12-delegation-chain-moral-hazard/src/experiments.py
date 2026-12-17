"""Condition registry and runner for the delegation-chain study.

One condition = one JSON part file under results/parts/, written as soon as the
condition finishes, so a run is resumable.  `--merge` rebuilds the merged results
file deterministically (sorted keys), and the merged file is byte-identical on a
re-run.

Seeds.  Each condition is a DelegationChainContractEnv run with S = 30 parallel
trajectories advanced from one protocol seed (20261216); every condition uses the
same protocol seed (common random numbers across conditions).  The 30 trajectories
are noisy replicas of one symmetric mean-field learning process -- not 30
independent environments and not LLM agents.

Usage
    python3 src/experiments.py --group all --workers 4
    python3 src/experiments.py --list
    python3 src/experiments.py --merge
"""

from __future__ import annotations

import argparse
import json
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from typing import Dict, List, Optional

import numpy as np

import theory as th
from theory import Params, BASE
from env_chain import DelegationChainContractEnv, summarize, bootstrap_ci
from env_parallel import ParallelWorkerAuditEnv, PWAuditParams, mc_dp_policy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PARTS = os.path.join(ROOT, "results", "parts")
MERGED = os.path.join(ROOT, "results", "delegation_chain_results.json")

PROTOCOL_SEED = 20261216
S = 30
B_BOOT = 2000
STRIDE = 10


def _p(**kw) -> Params:
    return replace(BASE, **kw)


# ---------------------------------------------------------------------------
# theory blocks
# ---------------------------------------------------------------------------
def _param_dict(p: Params) -> Dict[str, float]:
    return {"p0": p.p0, "p_A": p.p_A, "F": p.F, "c": p.c, "H": p.H, "a": p.a,
            "v": p.v, "Fmax": p.Fmax, "kappa": p.kappa, "w": p.w}


def _theory_block(p: Params, N: int, rule: str) -> Dict[str, object]:
    out: Dict[str, object] = {
        "N": N, "A": p.A, "Nstar": p.Nstar, "wstar": p.wstar,
        "kappa_sat": p.kappa_sat,
        "D1": th.payoff_diff(1.0, N, p, rule) if rule in ("eq", "att", "sh", "js", "esc") else None,
        "D0": th.payoff_diff(0.0, N, p, rule),
        "liability_dev": th.liability_dev(N, rule, p),
        "ic_holds": bool(th.ic_holds(N, rule, p)),
        "p_A_min": th.p_A_min(N, rule, p),
        "pool_min": th.pool_min(N, rule, p),
        "monitoring_cost": th.monitoring_cost(N, rule, p),
        "welfare_verify": th.welfare_verify(N, rule, p),
        "welfare_collapse": th.welfare_collapse(N, p),
        "kappa_star": th.kappa_star(N, p),
        "kappa_rec": th.kappa_recovery(N, p),
        "liability_budget_min": th.liability_budget_min(N, p),
    }
    if rule == "eq":
        out["x_star"] = th.x_star_eq(N, p) if N >= 2 else None
    else:
        out["x_star"] = th.tipping_point(N, p, rule)
    return out


def _chain_part(cid: str, group: str, p: Params, N: int, rule: str,
                env_kw: Dict[str, object], tree: Optional[List[int]] = None) -> Dict[str, object]:
    t0 = time.time()
    env_kw = dict(env_kw)
    resets = env_kw.pop("resets", None)
    schedule = env_kw.pop("schedule", None)
    block_len = env_kw.pop("block_len", 0)
    env = DelegationChainContractEnv(p, N, S=S, rule=rule, schedule=schedule,
                                     resets=resets, block_len=block_len, **env_kw)
    run = env.run(PROTOCOL_SEED)
    summ = summarize(run, B_BOOT)
    traj = run["x_mean_traj"][::STRIDE]
    return {
        "id": cid, "group": group, "model": "chain", "S": S, "rule": rule,
        "tree": tree,
        "hyper": {"params": _param_dict(p), "N": N, "rule": rule,
                  "env": {"rounds": env.rounds, "n_tasks": env.n_tasks, "eta": env.eta,
                          "x_start": env.x_start, "polyak": env.polyak,
                          "block_len": block_len, "z_clip": env.z_clip,
                          "schedule": [[int(t), dict(v)] for t, v in env.schedule],
                          "resets": resets or []}},
        "theory": _theory_block(p, N, rule),
        "summary": summ,
        "trajectory": {"stride": STRIDE, "x_mean": traj},
        "block_marks": run["block_marks"],
        "runtime_s": round(time.time() - t0, 2),
    }


def _drift_part(cid: str, group: str, p: Params, N: int, rule: str, x_fixed: float,
                n_batches: int = 2000, n_tasks: int = 2048) -> Dict[str, object]:
    """Monte-Carlo estimate of the closed-form drift D(x_fixed) from the simulator's
    own batch sampler (validation of the reward convention, L-21)."""
    t0 = time.time()
    env = DelegationChainContractEnv(p, N, S=S, rounds=1, n_tasks=n_tasks, eta=0.1,
                                     x_start=x_fixed, rule=rule)
    rng = np.random.default_rng(PROTOCOL_SEED)
    x = np.full(S, x_fixed)
    vals = np.empty((n_batches, S))
    for b in range(n_batches):
        vals[b] = env.batch_drift(x, p, rng)
    per_seed = vals.mean(axis=0)
    ci = bootstrap_ci(per_seed.tolist(), B_BOOT)
    closed = th.payoff_diff(x_fixed, N, p, rule)
    return {
        "id": cid, "group": group, "model": "drift", "S": S, "rule": rule,
        "hyper": {"params": _param_dict(p), "N": N, "rule": rule, "x_fixed": x_fixed,
                  "n_batches": n_batches, "n_tasks": n_tasks},
        "theory": _theory_block(p, N, rule),
        "summary": {"drift_mc": ci, "drift_closed": closed,
                    "gap": ci["mean"] - closed},
        "runtime_s": round(time.time() - t0, 2),
    }


def _parallel_part(cid: str, group: str, spec: Dict[str, object]) -> Dict[str, object]:
    """Protocol comparison conditions for ParallelWorkerAuditEnv (exact, no seeds)."""
    t0 = time.time()
    pw = PWAuditParams(**spec.get("pw", {}))
    env = ParallelWorkerAuditEnv(pw)
    out: Dict[str, object] = {"id": cid, "group": group, "model": "parallel",
                              "hyper": {"pw": pw.__dict__}}
    if spec.get("kind") == "protocol_table":
        F = spec.get("F", pw.F)
        out["protocols"] = {
            "T": env.terminal_min_cost(F), "L": env.logattr_min_cost(F),
            "R": env.spot_min_cost(F), "D": env.dp_optimal_contract(F),
        }
        out["dp_mixed"] = env.dp_mixed_equilibrium(F)
        out["dp_eq_b1"] = env.dp_equilibrium(1, F)
        out["dp_eq_b4"] = env.dp_equilibrium(pw.K, F)
    elif spec.get("kind") == "F_sweep":
        rows = []
        for F in spec["F_grid"]:
            e = ParallelWorkerAuditEnv(replace(pw, F=F))
            rows.append({
                "F": F,
                "T": e.terminal_min_cost(F), "L": e.logattr_min_cost(F),
                "R": e.spot_min_cost(F), "D": e.dp_optimal_contract(F),
                "dp_mixed": e.dp_mixed_equilibrium(F),
            })
        out["sweep"] = rows
    elif spec.get("kind") == "instrument_sweep":
        kind = spec["instrument"]
        grid = spec["grid"]
        rows = []
        for v in grid:
            if kind == "tau":
                rows.append({"value": v, "T": env.terminal_outcome(v),
                             "L": env.logattr_outcome(v)})
            elif kind == "b":
                rows.append({"value": v, "R": env.spot_outcome(int(v))})
            elif kind == "p":
                rows.append({"value": v, **env.dp_p_sweep(v)})
        out["sweep"] = rows
    elif spec.get("kind") == "mc_check":
        x = spec["x"]
        for b in spec.get("b", 4),:
            exact = env.dp_outcome(x, b)
            mc = mc_dp_policy(env, x, b, n=spec.get("n", 200000), seed=PROTOCOL_SEED)
            out["exact"] = {k: (float(v) if isinstance(v, (int, float, np.floating)) else v)
                            for k, v in exact.items()}
            out["mc"] = mc
    out["runtime_s"] = round(time.time() - t0, 2)
    return out


# ---------------------------------------------------------------------------
# registry
# ---------------------------------------------------------------------------
def build_conditions() -> Dict[str, Dict[str, object]]:
    C: Dict[str, Dict[str, object]] = {}
    D0 = {"rounds": 2000, "n_tasks": 256, "eta": 0.1, "x_start": 0.995}

    # --- 1. depth sweep (M = 1, N = D = 1..11) -----------------------------
    for D in range(1, 12):
        C[f"depth_{D}"] = {"model": "chain", "group": "depth", "p": BASE, "N": D,
                           "rule": "eq", "env": dict(D0), "tree": [D, 1]}

    # --- 2. width sweep (D = 2, M = 1..12, N = 1 + M = 2..13) --------------
    for M in range(1, 13):
        C[f"width_{M}"] = {"model": "chain", "group": "width", "p": BASE, "N": 1 + M,
                           "rule": "eq", "env": dict(D0), "tree": [2, M]}

    # --- 3. tree pairs: the boundary is set by N(D, M) ----------------------
    for D, M in ((3, 2), (3, 3), (4, 2), (4, 3), (2, 5), (2, 6), (2, 7), (2, 8)):
        C[f"tree_D{D}_M{M}"] = {"model": "chain", "group": "tree", "p": BASE,
                                "N": th.n_agents(D, M), "rule": "eq",
                                "env": dict(D0), "tree": [D, M]}

    # --- 4. audit probability and penalty sweeps ---------------------------
    for pa in (0.2, 0.3, 0.35, 0.4, 0.5, 0.6, 0.7, 1.0):
        C[f"pA_N6_{str(pa).replace('.', 'p')}"] = {
            "model": "chain", "group": "pA_N6", "p": _p(p_A=pa), "N": 6, "rule": "eq",
            "env": dict(D0), "tree": [2, 5]}
    for pa in (0.3, 0.5, 0.6, 0.65, 0.8, 1.0):
        C[f"pA_N10_{str(pa).replace('.', 'p')}"] = {
            "model": "chain", "group": "pA_N10", "p": _p(p_A=pa), "N": 10, "rule": "eq",
            "env": dict(D0), "tree": [2, 9]}
    for F in (8.0, 10.0, 12.0, 14.0, 15.0, 18.0):
        C[f"F_N12_{str(F).replace('.', 'p')}"] = {
            "model": "chain", "group": "F_N12", "p": _p(F=F), "N": 12, "rule": "eq",
            "env": dict(D0), "tree": [2, 11]}
    for c in (0.15, 0.2, 0.25, 0.3, 0.33, 0.4):
        C[f"c_N6_{str(c).replace('.', 'p')}"] = {
            "model": "chain", "group": "c_N6", "p": _p(c=c), "N": 6, "rule": "eq",
            "env": dict(D0), "tree": [2, 5]}

    # --- 5. tipping points --------------------------------------------------
    for x0 in (0.05, 0.15, 0.2, 0.3, 0.4, 0.6, 0.8):
        C[f"tip_N2_x{str(x0).replace('.', 'p')}"] = {
            "model": "chain", "group": "tip_N2", "p": BASE, "N": 2, "rule": "eq",
            "env": {"rounds": 1500, "n_tasks": 1024, "eta": 0.1, "x_start": x0},
            "tree": [2, 1]}
    for x0 in (0.5, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95):
        C[f"tip_N4_x{str(x0).replace('.', 'p')}"] = {
            "model": "chain", "group": "tip_N4", "p": BASE, "N": 4, "rule": "eq",
            "env": {"rounds": 1800, "n_tasks": 1024, "eta": 0.1, "x_start": x0},
            "tree": [3, 1]}

    # --- 6. hysteresis loop on the penalty multiplier ------------------------
    up = [1.0, 0.8, 0.6, 0.4, 0.2]
    down = [0.4, 0.6, 0.8, 1.0, 1.6]
    blk = 1200
    sched = [(i * blk, {"F": 10.0 * v}) for i, v in enumerate(up)]
    sched += [(len(up) * blk + i * blk, {"F": 10.0 * v}) for i, v in enumerate(down)]
    C["hyst_loop"] = {"model": "chain", "group": "hysteresis", "p": _p(F=10.0),
                      "N": 4, "rule": "eq",
                      "env": {"rounds": (len(up) + len(down)) * blk, "n_tasks": 512,
                              "eta": 0.1, "x_start": 0.9, "schedule": sched,
                              "block_len": blk, "z_clip": 8.0}, "tree": [3, 1]}

    # --- 7. provenance attribution sweep at N = 12 --------------------------
    for kap in (0.0, 0.02, 0.05, 0.08, 0.1, 0.13, 0.16, 0.2, 0.3, 0.5, 1.0):
        C[f"att_N12_{str(kap).replace('.', 'p')}"] = {
            "model": "chain", "group": "att_N12", "p": _p(kappa=kap), "N": 12,
            "rule": "att", "env": {"rounds": 2000, "n_tasks": 256, "eta": 0.1,
                                   "x_start": 0.98}, "tree": [2, 11]}

    # --- 8. Shapley responsibility (kappa = 1), joint-and-several, escrow ----
    for name, D, M in (("N12", 2, 11), ("N16", 2, 15), ("N20", 2, 19)):
        N = th.n_agents(D, M)
        C[f"sh_{name}"] = {"model": "chain", "group": "shapley", "p": _p(kappa=1.0),
                           "N": N, "rule": "sh",
                           "env": {"rounds": 2000, "n_tasks": 256, "eta": 0.1,
                                   "x_start": 0.95}, "tree": [D, M]}
        C[f"js_{name}"] = {"model": "chain", "group": "joint_several", "p": BASE,
                           "N": N, "rule": "js",
                           "env": {"rounds": 2000, "n_tasks": 256, "eta": 0.1,
                                   "x_start": 0.95}, "tree": [D, M]}
    for w in (0.5, 0.8, 1.0, 1.2, 1.25, 1.3, 1.5, 2.0):
        C[f"esc_N12_w{str(w).replace('.', 'p')}"] = {
            "model": "chain", "group": "escrow_N12", "p": _p(w=w), "N": 12, "rule": "esc",
            "env": {"rounds": 2000, "n_tasks": 256, "eta": 0.1, "x_start": 0.999},
            "tree": [2, 11]}
    for w in (1.2, 1.25, 1.5):
        C[f"esc_N20_w{str(w).replace('.', 'p')}"] = {
            "model": "chain", "group": "escrow_N20", "p": _p(w=w), "N": 20, "rule": "esc",
            "env": {"rounds": 2000, "n_tasks": 256, "eta": 0.1, "x_start": 0.999},
            "tree": [2, 19]}

    # --- 9. recovery from collapse: attribution instability threshold --------
    for kap in (0.3, 0.5, 0.6, 0.8, 1.0):
        C[f"rec_att_N4_{str(kap).replace('.', 'p')}"] = {
            "model": "chain", "group": "rec_att_N4", "p": _p(kappa=kap), "N": 4,
            "rule": "att", "env": {"rounds": 1800, "n_tasks": 256, "eta": 0.1,
                                   "x_start": 0.05}, "tree": [3, 1]}
    C["late_att_N4"] = {"model": "chain", "group": "late_att", "p": _p(kappa=0.0),
                        "N": 4, "rule": "att",
                        "env": {"rounds": 2000, "n_tasks": 256, "eta": 0.1,
                                "x_start": 0.05,
                                "schedule": [(600, {"kappa": 0.8})]}, "tree": [3, 1]}

    # --- 10. local drift validation (reward convention, L-21) ---------------
    for rule, kappa, N, x in (("eq", 0.0, 8, 0.99), ("eq", 0.0, 8, 0.9),
                              ("eq", 0.0, 12, 0.9), ("att", 0.05, 12, 0.999),
                              ("att", 0.02, 12, 0.999), ("att", 0.1, 12, 0.9),
                              ("sh", 1.0, 12, 0.9), ("js", 0.0, 12, 0.9),
                              ("esc", 0.0, 12, 0.9)):
        w = 1.25 if rule == "esc" else 0.0
        cid = f"drift_{rule}_{N}_{str(x).replace('.', 'p')}_{str(kappa).replace('.', 'p')}"
        C[cid] = {"model": "drift", "group": "drift", "p": _p(kappa=kappa, w=w),
                  "N": N, "rule": rule, "x": x}

    # --- 11. parallel-worker audit environment --------------------------------
    C["par_protocols"] = {"model": "parallel", "group": "parallel",
                          "spec": {"kind": "protocol_table", "F": 10.0}}
    C["par_F_sweep"] = {"model": "parallel", "group": "parallel",
                        "spec": {"kind": "F_sweep",
                                 "F_grid": [2.0, 4.0, 6.0, 8.0, 10.0, 14.0, 20.0]}}
    C["par_tau_sweep"] = {"model": "parallel", "group": "parallel",
                          "spec": {"kind": "instrument_sweep", "instrument": "tau",
                                   "grid": [0.0, 0.05, 0.1, 0.15, 0.15625, 0.2, 0.3,
                                            0.4, 0.5, 0.6, 0.8, 1.0]}}
    C["par_b_sweep"] = {"model": "parallel", "group": "parallel",
                        "spec": {"kind": "instrument_sweep", "instrument": "b",
                                 "grid": [0, 1, 2, 3, 4]}}
    C["par_p_sweep"] = {"model": "parallel", "group": "parallel",
                        "spec": {"kind": "instrument_sweep", "instrument": "p",
                                 "grid": [0.0, 0.01, 0.02, 0.04, 0.0625, 0.1, 0.2, 0.4,
                                          0.7, 1.0]}}
    C["par_mc"] = {"model": "parallel", "group": "parallel",
                   "spec": {"kind": "mc_check", "x": 0.5, "b": 4, "n": 200000}}
    return C


# ---------------------------------------------------------------------------
# running
# ---------------------------------------------------------------------------
def run_one(item) -> Dict[str, object]:
    cid, spec = item
    model = spec["model"]
    if model == "chain":
        part = _chain_part(cid, spec["group"], spec["p"], spec["N"], spec["rule"],
                           spec["env"], spec.get("tree"))
    elif model == "drift":
        part = _drift_part(cid, spec["group"], spec["p"], spec["N"], spec["rule"], spec["x"])
    else:
        part = _parallel_part(cid, spec["group"], spec["spec"])
    os.makedirs(PARTS, exist_ok=True)
    with open(os.path.join(PARTS, cid + ".json"), "w") as f:
        json.dump(part, f, indent=1, sort_keys=True)
    return part


def merge() -> Dict[str, object]:
    conds: Dict[str, object] = {}
    for name in sorted(os.listdir(PARTS)):
        if not name.endswith(".json"):
            continue
        with open(os.path.join(PARTS, name)) as f:
            part = json.load(f)
        conds[part["id"]] = part
    chain = [v for v in conds.values() if v["model"] == "chain"]
    rounds = sum(int(v["hyper"]["env"]["rounds"]) for v in chain)
    merged = {
        "meta": {
            "S": S, "B_boot": B_BOOT, "protocol_seed": PROTOCOL_SEED,
            "n_conditions": len(conds),
            "n_chain": len(chain),
            "n_drift": sum(1 for v in conds.values() if v["model"] == "drift"),
            "n_parallel": sum(1 for v in conds.values() if v["model"] == "parallel"),
            "chain_rounds": rounds,
            "seed_rounds": S * rounds,
            "generated": "deterministic merge of results/parts/*.json",
            "note": ("S=30 parallel trajectories from one protocol seed; common random "
                     "numbers across conditions; symmetric mean-field agents, not "
                     "independent environments or LLM agents"),
        },
        "theory": _global_theory(),
        "conditions": conds,
    }
    with open(MERGED, "w") as f:
        json.dump(merged, f, indent=1, sort_keys=True)
    return merged


def _global_theory() -> Dict[str, object]:
    p = BASE
    out: Dict[str, object] = {
        "base": _param_dict(p),
        "A": p.A, "Nstar": p.Nstar, "wstar": p.wstar, "kappa_sat": p.kappa_sat,
        "depth_star": {str(M): th.depth_star(p, M) for M in range(1, 10)},
        "width_star": {str(D): th.width_star(p, D) for D in (2, 3, 4)},
        "n_agents": {f"{D}_{M}": th.n_agents(D, M)
                     for D in range(1, 5) for M in (1, 2, 3, 4, 5, 8)},
        "kappa_star": {str(N): th.kappa_star(N, p) for N in (9, 12, 16, 20, 24)},
        "kappa_rec": {str(N): th.kappa_recovery(N, p) for N in (2, 4, 6, 8, 12)},
        "n_att_kappa": {str(k): th.n_att(_p(kappa=k), k) for k in (0.0, 0.02, 0.05, 0.08, 0.1)},
        "pool_min": {str(N): th.pool_min(N, "eq", p) for N in (4, 8, 12, 16)},
        "p_A_min": {str(N): th.p_A_min(N, "eq", p) for N in (4, 6, 8, 10, 12, 16)},
        "agency_cost_eq": {str(N): th.agency_cost_eq(N, p) for N in (4, 8, 16)},
        "welfare_verify": {str(N): th.welfare_verify(N, "eq", p) for N in (4, 8, 12, 16)},
        "welfare_collapse": {str(N): th.welfare_collapse(N, p) for N in (4, 8, 12, 16)},
        "harm_threshold": {str(N): th.harm_threshold(N, "eq", p) for N in (4, 8, 12, 16)},
        "exchange_F_pA": th.exchange_F_pA(p),
        "exchange_kappa_Nstar_12": th.exchange_kappa_Nstar(12, p),
        "exchange_depth_width_3_3": th.exchange_depth_width(3, 3),
        "x_star_eq": {str(N): th.x_star_eq(N, p) for N in (2, 4, 6, 7)},
        "D1_eq": {str(N): th.payoff_diff(1.0, N, p, "eq") for N in (2, 4, 6, 7, 8, 9, 12)},
        "first_best": {str(N): th.first_best_verify(N, p) for N in (4, 8, 12, 16)},
    }
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="all")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--merge", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--only", default="")
    args = ap.parse_args()

    if args.merge:
        m = merge()
        print(f"merged {m['meta']['n_conditions']} conditions -> {MERGED}")
        return 0

    conds = build_conditions()
    if args.list:
        for cid, spec in conds.items():
            print(f"{cid:34s} {spec['model']:9s} {spec['group']}")
        print(f"total {len(conds)}")
        return 0

    items = []
    for cid, spec in conds.items():
        if args.group not in ("all", spec["group"]):
            continue
        if args.only and args.only not in cid:
            continue
        if not args.force and os.path.exists(os.path.join(PARTS, cid + ".json")):
            continue
        items.append((cid, spec))
    if not items:
        print("nothing to run (all conditions already stored; use --force)")
        return 0
    t0 = time.time()
    if args.workers <= 1:
        for it in items:
            part = run_one(it)
            print(f"  {part['id']:34s} {part['runtime_s']:6.2f}s")
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            for part in ex.map(run_one, items):
                print(f"  {part['id']:34s} {part['runtime_s']:6.2f}s")
    print(f"ran {len(items)} conditions in {time.time() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
