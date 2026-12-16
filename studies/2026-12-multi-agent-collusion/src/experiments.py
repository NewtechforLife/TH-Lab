"""Experiment driver for the multi-agent collusion study.

Every condition is a dict with an id, a group, the game, N, the agent
architecture and hyper-parameters.  Results are written one JSON per
condition under results/parts/ so the driver can be interrupted and resumed.
``--merge`` builds results/collusion_results.json with bootstrap summaries.

Usage
-----
  python3 src/experiments.py --list
  python3 src/experiments.py --group algo --workers 4
  python3 src/experiments.py --merge
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from game import make_game                                  # noqa: E402
from simulation import (Hyper, run_learning, deviation_impulse_response,  # noqa: E402
                        bootstrap_ci)
from theory import build_theory                             # noqa: E402

PARTS = os.path.join(ROOT, "results", "parts")
MERGED = os.path.join(ROOT, "results", "collusion_results.json")

S_SEEDS = 30
SEED = 20261216
T_MAIN = 800000
BETA_MAIN = 1e-5

BASE = dict(alpha=0.15, gamma=0.95, beta=BETA_MAIN, T=T_MAIN, seed=SEED,
            eps_floor=0.0, cs_penalty=0.0, audit_p=0.0, audit_F=0.0)

# ---------------------------------------------------------------------------
# condition registry
# ---------------------------------------------------------------------------
def _arch(name: str, N: int):
    if name == "q":
        return ["q"] * N
    if name == "ucb":
        return ["ucb"] * N
    if name == "exp3":
        return ["exp3"] * N
    if name == "rm":
        return ["rm"] * N
    if name.startswith("q_"):
        other = name.split("_", 1)[1]
        return ["q"] + [other] * (N - 1)
    raise ValueError(name)


def build_conditions():
    conds = {}

    def add(cid, group, game, N, arch, hyp=None, want_dir=False, note=""):
        h = dict(BASE)
        if hyp:
            h.update(hyp)
        conds[cid] = {
            "id": cid, "group": group, "game": game, "N": N,
            "arch": arch if isinstance(arch, list) else _arch(arch, N),
            "S": S_SEEDS, "hyper": h, "dir": bool(want_dir), "note": note,
            "arch_name": arch if isinstance(arch, str) else "-".join(arch),
        }

    # --- E1: algorithms x N (logit) -----------------------------------------
    for N in (2, 3, 4):
        for a in ("q", "ucb", "exp3", "rm", "q_ucb", "q_exp3", "q_rm"):
            add(f"algo_logit_N{N}_{a}", "algo", "logit", N, a,
                want_dir=(a == "q" and N in (2, 3)),
                note="DIR" if (a == "q" and N in (2, 3)) else "")
    # control game
    for a in ("q", "ucb", "exp3", "rm"):
        add(f"algo_control_N2_{a}", "algo", "control", 2, a,
            want_dir=(a == "q"), note="DIR" if a == "q" else "")
    for N in (3, 4):
        add(f"algo_control_N{N}_q", "algo", "control", N, "q", want_dir=(N == 3))

    # --- E3: consumer-surplus penalty ---------------------------------------
    for lam in (0.25, 0.5, 0.75, 1.0, 1.5):
        add(f"cs_{lam}", "cs_penalty", "logit", 2, "q", {"cs_penalty": lam})
    conds["cs_0.0"] = dict(conds["algo_logit_N2_q"], id="cs_0.0", group="cs_penalty",
                            alias_of="algo_logit_N2_q")

    # --- E4: exploration floor ----------------------------------------------
    for f in (0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 1.0):
        add(f"floor_{f}", "floor", "logit", 2, "q", {"eps_floor": f})
    conds["floor_0.0"] = dict(conds["algo_logit_N2_q"], id="floor_0.0", group="floor",
                               alias_of="algo_logit_N2_q")

    # --- E5: audit probability x fixed fine ---------------------------------
    for p in (0.0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.4):
        for F in (0.0, 0.5, 1.0, 2.0, 4.0):
            if p == 0.0 and F != 0.0:
                continue
            if F == 0.0 and p != 0.0:
                continue
            cid = f"audit_p{p}_F{F}"
            if p == 0.0:
                conds[cid] = dict(conds["algo_logit_N2_q"], id=cid, group="audit",
                                  alias_of="algo_logit_N2_q")
            else:
                add(cid, "audit", "logit", 2, "q", {"audit_p": p, "audit_F": F})

    # --- E6: alpha x gamma sensitivity --------------------------------------
    for al in (0.05, 0.1, 0.15, 0.25, 0.4):
        for ga in (0.5, 0.75, 0.9, 0.95, 0.99):
            cid = f"sens_a{al}_g{ga}"
            if abs(al - 0.15) < 1e-12 and abs(ga - 0.95) < 1e-12:
                conds[cid] = dict(conds["algo_logit_N2_q"], id=cid, group="sensitivity",
                                  alias_of="algo_logit_N2_q")
            else:
                add(cid, "sensitivity", "logit", 2, "q", {"alpha": al, "gamma": ga})

    return conds


def is_alias(c) -> bool:
    return "alias_of" in c


# ---------------------------------------------------------------------------
# running one condition
# ---------------------------------------------------------------------------
def run_one(c: dict) -> str:
    os.makedirs(PARTS, exist_ok=True)
    path = os.path.join(PARTS, c["id"] + ".json")
    t0 = time.time()
    hyp = Hyper(**c["hyper"])
    game = make_game(c["game"], c["N"])
    res = run_learning(game, c["arch"], S=c["S"], hyp=hyp, return_policy=c["dir"])
    if c["dir"]:
        out, pol = res
    else:
        out, pol = res, None
    rec = {"id": c["id"], "group": c["group"], "game": c["game"], "N": c["N"],
           "arch_name": c["arch_name"], "arch": c["arch"], "hyper": c["hyper"],
           "S": c["S"], "result": out, "dir": None, "runtime_s": time.time() - t0}
    if c["dir"]:
        rec["dir"] = deviation_impulse_response(game, pol, H=30)
    with open(path, "w") as f:
        json.dump(rec, f)
    return c["id"]


def _worker(c):
    try:
        cid = run_one(c)
        return cid, "ok"
    except Exception as e:  # pragma: no cover
        import traceback
        return c["id"], "ERROR " + repr(e) + "\n" + traceback.format_exc()


def run_group(group: str, workers: int, ids=None):
    conds = build_conditions()
    todo = []
    for cid, c in conds.items():
        if c["group"] != group or is_alias(c):
            continue
        if ids and cid not in ids:
            continue
        if os.path.exists(os.path.join(PARTS, cid + ".json")):
            continue
        todo.append(c)
    print(f"group={group}: {len(todo)} conditions to run ({workers} workers)", flush=True)
    if not todo:
        return
    t0 = time.time()
    with Pool(workers) as pool:
        for cid, status in pool.imap_unordered(_worker, todo):
            print(f"[{time.time()-t0:6.1f}s] {cid}: {status}", flush=True)
            if status != "ok":
                print(status, flush=True)


# ---------------------------------------------------------------------------
# merge / summary
# ---------------------------------------------------------------------------
def _summ(x, seed=99):
    b = bootstrap_ci(np.asarray(x, float), B=2000, seed=seed)
    return b


def merge():
    conds = build_conditions()
    merged = {"meta": {
        "title": "Multi-agent implicit collusion and alignment interventions",
        "date": "2026-12-16",
        "S": S_SEEDS, "T": T_MAIN, "beta": BETA_MAIN, "seed": SEED,
        "eval_frac": 0.10, "n_blocks": 20, "K": 15, "xi": 0.10,
        "mu": 0.25, "a": 1.0, "a0": 0.0,
        "algorithms": {"q": "tabular Q-learning, memory-1, eps_t=max(floor, exp(-beta t))",
                       "ucb": "UCB1, c=1",
                       "exp3": "EXP3, gamma=0.10, eta=gamma/K",
                       "rm": "regret matching (Hart & Mas-Colell 2000)"},
        "state": "Q: (own previous action, rival mean price in nearest grid index); exact profile for N=2",
    }, "theory": build_theory(), "conditions": {}, "dir": {}}

    for cid, c in conds.items():
        src = c.get("alias_of", cid)
        path = os.path.join(PARTS, src + ".json")
        if not os.path.exists(path):
            print("MISSING", cid)
            continue
        rec = json.loads(open(path).read())
        r = rec["result"]
        s = {
            "delta": _summ(r["delta_seed"]),
            "delta_raw_mean": r["delta_raw_mean"],
            "cs_index": _summ(r["cs_index_seed"]),
            "price": _summ(r["price_mean_seed"]),
            "profit_mean": r["profit_mean"],
            "cs_mean": r["cs_mean"],
            "block_delta": r["block_delta"],
            "block_delta_seed": r["block_delta_seed"],
            "block_cs_index": r["block_cs_index"],
            "block_price": r["block_price"],
            "act_freq": r["act_freq"],
            "delta_seed": r["delta_seed"],
            "cs_index_seed": r["cs_index_seed"],
            "price_seed": r["price_mean_seed"],
        }
        merged["conditions"][cid] = {
            "id": cid, "group": c["group"], "game": c["game"], "N": c["N"],
            "arch_name": c["arch_name"], "arch": c["arch"], "hyper": c["hyper"],
            "S": c["S"], "summary": s, "note": c.get("note", ""),
        }
        if rec.get("dir") is not None:
            merged["dir"][cid] = rec["dir"]

    uniq = [cid for cid, c in conds.items() if not is_alias(c)
            and os.path.exists(os.path.join(PARTS, cid + ".json"))]
    merged["meta"]["n_conditions"] = len(conds)
    merged["meta"]["n_unique_runs"] = len(uniq)
    merged["meta"]["total_agent_periods"] = int(sum(
        conds[c]["S"] * conds[c]["hyper"]["T"] * conds[c]["N"] for c in uniq))

    with open(MERGED, "w") as f:
        json.dump(merged, f)
    print("wrote", MERGED, "conditions:", len(merged["conditions"]),
          "dir:", len(merged["dir"]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default=None)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--ids", default=None)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--merge", action="store_true")
    a = ap.parse_args()
    if a.list:
        c = build_conditions()
        from collections import Counter
        print(Counter(x["group"] for x in c.values()))
        for cid, x in c.items():
            print(cid, x["group"], x["arch_name"], {k: v for k, v in x["hyper"].items() if k not in ("seed",)})
    if a.group:
        run_group(a.group, a.workers, set(a.ids.split(",")) if a.ids else None)
    if a.merge:
        merge()
