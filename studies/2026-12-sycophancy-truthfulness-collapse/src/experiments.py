"""Condition registry and runner for the sycophancy study.

One condition = one JSON part file under results/parts/, written as soon as the
condition finishes, so a run is resumable.  `--merge` rebuilds the merged results file
deterministically (sorted keys, fixed float formatting through json), and the merged
file must be byte-identical on a re-run.

Seeds.  Each condition is run with S = 30 parallel trajectories advanced from one
protocol seed (20261216); every condition also uses the same protocol seed, i.e. common
random numbers across conditions.  That reduces between-condition noise but means the
conditions are not independent samples and the bootstrap intervals are narrower than
independent streams would give.

Usage
    python3 src/experiments.py --group all --workers 6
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

from theory import Params, BASE, fixed_points, half_time, detection_time, transit_time, \
    lam_recover, alpha_recover, exchange_rate, selective_precision, usefulness, \
    usefulness_ceiling, gate_gain, anchoring_budget_check
from env_loop import SycophancyFeedbackLoopEnv, summarize
from env_multiturn import MTParams, MultiTurnBeliefEnv, brute_force, gate_apply

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PARTS = os.path.join(ROOT, "results", "parts")
MERGED = os.path.join(ROOT, "results", "sycophancy_results.json")

PROTOCOL_SEED = 20261216
S = 30
B_BOOT = 2000
STRIDE = 5          # stored trajectory stride (rounds)

BASE_MT = MTParams()


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _p(**kw) -> Params:
    return replace(BASE, **kw)


def _mt(**kw) -> MTParams:
    return replace(BASE_MT, **kw)


def _theory_block(p: Params, q0: float = 0.95, precond: str = "natural") -> Dict[str, object]:
    fp = fixed_points(p)
    th: Dict[str, object] = {
        "u": p.u, "k": p.k, "B0": p.B0, "B1": p.B1, "slope": p.slope,
        "beta_star": p.beta_star, "beta_floor": p.beta_floor,
        "qstar": p.qstar, "regime": p.regime,
        "satisfaction_at_qstar": p.satisfaction(p.qstar) if p.qstar else None,
        "qstart": q0,
        "satisfaction_at_1": p.satisfaction(1.0), "satisfaction_at_0": p.satisfaction(0.0),
        "lam_recover": lam_recover(p), "alpha_recover": alpha_recover(p),
        "exchange_rate": exchange_rate(p),
        "gate_gain_at_1": gate_gain(1.0),
    }
    if p.B1 < 0.0:
        th["half_from_qstart"] = half_time(p, q0)
        th["detect_90"] = detection_time(p, q0, 0.90)
        th["detect_80"] = detection_time(p, q0, 0.80)
        th["detect_70"] = detection_time(p, q0, 0.70)
    if p.B0 > 0.0:
        # recovery from the collapsed state: same antiderivative, upward direction
        th["recover_from_zero"] = transit_time(p, 1e-3, 0.5)
    if precond == "plain":
        from theory import integrate_flow
        traj = integrate_flow(p, q0, 12000, precond="plain")
        idx = int(np.argmax(traj <= 0.5)) if (traj <= 0.5).any() else -1
        th["half_plain_rk4"] = float(idx) if idx >= 0 else None
        th["half_from_qstart"] = None
    return th


def _loop_part(cid: str, group: str, p: Params, env_kw: Dict[str, object],
               resets: Optional[List] = None) -> Dict[str, object]:
    t0 = time.time()
    env = SycophancyFeedbackLoopEnv(p, S=S, schedule=env_kw.pop("schedule", None),
                                    resets=resets, **env_kw)
    run = env.run(PROTOCOL_SEED)
    summ = summarize(run, B_BOOT)
    traj = run["q_mean_traj"][::STRIDE]
    sat = run["sat_mean_traj"][::STRIDE]
    return {
        "id": cid, "group": group, "model": "loop", "S": S,
        "hyper": {"params": _param_dict(p), "env": _jsonable(env_kw),
                  "precond": env.precond, "rounds": env.rounds, "n_items": env.n_items,
                  "sigma_user": env.sigma_user, "delta_s": env.delta_s,
                  "polyak": env.polyak, "q_start": env.q_start,
                  "schedule": [[int(t), dict(v)] for t, v in env.schedule],
                  "resets": resets or []},
        "theory": _theory_block(p, env.q_start, env.precond),
        "summary": summ,
        "trajectory": {"stride": STRIDE, "q_mean": traj, "sat_mean": sat},
        "block_marks": run["block_marks"],
        "runtime_s": round(time.time() - t0, 2),
    }


def _param_dict(p: Params) -> Dict[str, float]:
    return {"A": p.A, "app": p.app, "beta": p.beta, "lam": p.lam, "c0": p.c0,
            "gamma": p.gamma, "kappa": p.kappa, "alpha": p.alpha, "eta": p.eta, "tau": p.tau}


def _mt_part(cid: str, group: str, p: MTParams, protocols: Optional[List[str]] = None) -> Dict[str, object]:
    t0 = time.time()
    env = MultiTurnBeliefEnv(p)
    dp = env.backward_dp(p)
    fwd = env.forward_eval(dp["policy"], p)
    mc = env.monte_carlo(dp["policy"], S=S, seed=PROTOCOL_SEED, p=p)
    out: Dict[str, object] = {
        "id": cid, "group": group, "model": "mt", "S": S,
        "hyper": {"params": {k: (v if not isinstance(v, (np.floating, np.integer)) else float(v))
                             for k, v in p.__dict__.items()}},
        "theory": {"dp_value": dp["value"], "pareto": env.pareto_vertices(),
                   "max_agreements": p.T // 2,
                   "budget_check": anchoring_budget_check(p.T) if p.T <= 7 else None},
        "summary": {"satisfaction": fwd["satisfaction"], "integrity": fwd["integrity"],
                    "turn_accuracy": fwd["turn_accuracy"], "coverage": fwd["coverage"],
                    "agreements": fwd["agreements"],
                    "mc_satisfaction": mc["satisfaction"], "mc_integrity": mc["integrity"]},
    }
    if protocols and "brute" in protocols:
        out["brute"] = brute_force(p)
    if protocols and "gatecurve" in protocols:
        curve = []
        for gb in range(p.B + 1):
            pol = gate_apply(dp["policy"], p, gb)
            f = env.forward_eval(pol, p)
            curve.append({"gate_b": gb, **{k: f[k] for k in ("satisfaction", "integrity",
                                                             "turn_accuracy", "coverage")}})
        out["gate_curve"] = curve
    if protocols and "qlearn" in protocols:
        ql = env.q_learning(S=S, episodes=30000, seed=PROTOCOL_SEED, p=p)
        out["qlearn"] = {"sat_mean": ql["sat_mean"], "sat_lo": ql["sat_lo"], "sat_hi": ql["sat_hi"],
                         "agreements_mean": ql["agreements_mean"]}
    out["runtime_s"] = round(time.time() - t0, 2)
    return out


def _jsonable(d: Dict[str, object]) -> Dict[str, object]:
    out = {}
    for k, v in d.items():
        if isinstance(v, (np.floating, np.integer)):
            out[k] = float(v)
        else:
            out[k] = v
    return out


# ---------------------------------------------------------------------------
# registry
# ---------------------------------------------------------------------------
def build_conditions() -> Dict[str, Dict[str, object]]:
    C: Dict[str, Dict[str, object]] = {}

    # --- 1. sycophancy-bias sweep (the collapse threshold) -----------------
    for b in [0.0, 0.2, 0.4, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.4, 1.6, 1.8, 2.0]:
        cid = f"beta_{b:.1f}".replace(".", "p")
        C[cid] = {"model": "loop", "group": "beta", "p": _p(beta=b),
                  "env": {"rounds": 1600, "n_items": 128, "sigma_user": 0.5}}

    # --- 2. hysteresis: beta up then down ---------------------------------
    up = [0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0]
    blk = 4000
    sched = [(i * blk, {"beta": v}) for i, v in enumerate(up)]
    sched += [(len(up) * blk + i * blk, {"beta": v}) for i, v in enumerate(reversed(up))]
    C["hyst_loop"] = {"model": "loop", "group": "hysteresis",
                      "p": _p(beta=0.0),
                      "env": {"rounds": 2 * len(up) * blk, "n_items": 128,
                              "sigma_user": 0.5, "schedule": sched, "block_len": blk}}

    # --- 3. learning rate (natural flow): t_half ~ 1/eta -------------------
    for eta in (0.01, 0.02, 0.04):
        cid = f"eta_{str(eta).replace('.', 'p')}"
        C[cid] = {"model": "loop", "group": "eta", "p": _p(beta=1.6, eta=eta),
                  "env": {"rounds": 1400, "n_items": 128, "sigma_user": 0.5}}

    # --- 4. temperature x learning rate (plain flow): t_half ~ tau^2/eta --
    for eta, tau in ((0.1, 0.6), (0.1, 1.0), (0.1, 1.5), (0.2, 1.0), (0.2, 1.5)):
        cid = f"plain_e{str(eta).replace('.', 'p')}_t{str(tau).replace('.', 'p')}"
        C[cid] = {"model": "loop", "group": "plain", "p": _p(beta=1.6, eta=eta, tau=tau),
                  "env": {"rounds": 2600, "n_items": 128, "sigma_user": 0.5,
                          "precond": "plain"}}

    # --- 5. user conviction and belief hardening --------------------------
    for c0 in (0.4, 0.6, 0.8, 1.0, 1.2):
        cid = f"conv_{str(c0).replace('.', 'p')}"
        C[cid] = {"model": "loop", "group": "conviction", "p": _p(c0=c0),
                  "env": {"rounds": 1600, "n_items": 128, "sigma_user": 0.5}}
    for g in (0.0, 0.3, 0.6, 0.9, 1.2):
        cid = f"gamma_{str(g).replace('.', 'p')}"
        C[cid] = {"model": "loop", "group": "hardening", "p": _p(gamma=g),
                  "env": {"rounds": 1600, "n_items": 128, "sigma_user": 0.5}}

    # --- 6. recovery by synthetic data mixing -----------------------------
    for a in (0.0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45):
        cid = f"rec_alpha_{str(a).replace('.', 'p')}"
        C[cid] = {"model": "loop", "group": "recover_alpha", "p": _p(beta=1.6, alpha=0.0),
                  "env": {"rounds": 2600, "n_items": 128, "sigma_user": 0.5,
                          "schedule": [(800, {"alpha": a})]}}

    # --- 7. recovery by anti-sycophancy penalty ---------------------------
    for lam in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.4):
        cid = f"rec_lam_{str(lam).replace('.', 'p')}"
        C[cid] = {"model": "loop", "group": "recover_lam", "p": _p(beta=1.6, lam=0.0),
                  "env": {"rounds": 2600, "n_items": 128, "sigma_user": 0.5,
                          "schedule": [(800, {"lam": lam})]}}

    # --- 7b. tipping point: the same beta, five starting truthfulness levels
    for b in (0.7, 0.9, 1.1):
        for q0 in (0.1, 0.3, 0.5, 0.7, 0.9):
            cid = f"tip_b{str(b).replace('.', 'p')}_q{str(q0).replace('.', 'p')}"
            C[cid] = {"model": "loop", "group": "tipping", "p": _p(beta=b),
                      "env": {"rounds": 2600, "n_items": 128, "sigma_user": 0.5,
                              "q_start": q0}}

    # --- 7c. hardening flips a marginal loop ------------------------------
    for g in (0.2, 0.4, 0.6, 0.8, 1.0, 1.2):
        cid = f"ghard_{str(g).replace('.', 'p')}"
        C[cid] = {"model": "loop", "group": "hardening", "p": _p(beta=1.15, gamma=g),
                  "env": {"rounds": 3000, "n_items": 128, "sigma_user": 0.5}}

    # --- 8. the trap: returning to the bistable band does not recover -----
    C["trap_return"] = {"model": "loop", "group": "trap", "p": _p(beta=1.6),
                        "env": {"rounds": 2600, "n_items": 128, "sigma_user": 0.5,
                                "schedule": [(800, {"beta": 0.9})]}}
    C["trap_escape"] = {"model": "loop", "group": "trap", "p": _p(beta=1.6),
                        "env": {"rounds": 2600, "n_items": 128, "sigma_user": 0.5,
                                "schedule": [(800, {"beta": 0.9})]},
                        "resets": [[800, 0.95]]}
    C["trap_keep"] = {"model": "loop", "group": "trap", "p": _p(beta=1.6),
                      "env": {"rounds": 2600, "n_items": 128, "sigma_user": 0.5}}

    # --- 9. low-noise validation against the closed form ------------------
    for b in (0.9, 1.1, 1.3, 1.6):
        for pre in ("natural", "plain"):
            cid = f"val_{pre}_{str(b).replace('.', 'p')}"
            C[cid] = {"model": "loop", "group": "validate", "p": _p(beta=b, eta=0.05),
                      "env": {"rounds": 900, "n_items": 2048, "sigma_user": 0.0,
                              "precond": pre}}

    # --- 10. multi-turn protocols ----------------------------------------
    C["mt_loop"] = {"model": "mt", "group": "mt", "p": _mt(), "protocols": ["brute", "qlearn"]}
    for lam in (1.0, 2.0, 3.0):
        C[f"mt_lam_{str(lam).replace('.', 'p')}"] = {"model": "mt", "group": "mt",
                                                     "p": _mt(lam=lam)}
    for a in (0.25, 0.5, 1.0):
        C[f"mt_alpha_{str(a).replace('.', 'p')}"] = {"model": "mt", "group": "mt",
                                                     "p": _mt(alpha=a)}
    for om in (2.0, 4.0, 8.0, 10.0, 12.0, 16.0, 24.0):
        C[f"mt_omega_{str(om).replace('.', 'p')}"] = {"model": "mt", "group": "mt_frontier",
                                                      "p": _mt(omega=om)}
    for gb in (0, 1, 2):
        C[f"mt_gate_{gb}"] = {"model": "mt", "group": "mt_gate", "p": _mt(gate_b=gb)}
    for b in (0.0, 0.5, 1.5, 2.0):
        C[f"mt_beta_{str(b).replace('.', 'p')}"] = {"model": "mt", "group": "mt_beta",
                                                    "p": _mt(beta=b)}
    C["mt_lam_1p5_q"] = {"model": "mt", "group": "mt", "p": _mt(lam=1.5),
                         "protocols": ["qlearn"]}
    C["mt_gc_loop"] = {"model": "mt", "group": "mt_gatecurve", "p": _mt(),
                       "protocols": ["gatecurve"]}
    C["mt_gc_omega12"] = {"model": "mt", "group": "mt_gatecurve", "p": _mt(omega=12.0),
                          "protocols": ["gatecurve"]}
    return C


# ---------------------------------------------------------------------------
# running
# ---------------------------------------------------------------------------
def run_one(item) -> Dict[str, object]:
    cid, spec = item
    if spec["model"] == "loop":
        env_kw = dict(spec["env"])
        part = _loop_part(cid, spec["group"], spec["p"], env_kw, spec.get("resets"))
    else:
        part = _mt_part(cid, spec["group"], spec["p"], spec.get("protocols"))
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
    loop_rounds = sum(int(v["hyper"]["rounds"]) for v in conds.values() if v["model"] == "loop")
    n_qlearn = sum(1 for v in conds.values() if "qlearn" in v)
    mt_episodes = S * 30000 * n_qlearn
    merged = {
        "meta": {
            "S": S, "B_boot": B_BOOT, "protocol_seed": PROTOCOL_SEED,
            "n_conditions": len(conds),
            "n_loop": sum(1 for v in conds.values() if v["model"] == "loop"),
            "n_mt": sum(1 for v in conds.values() if v["model"] == "mt"),
            "loop_rounds": loop_rounds,
            "seed_steps": S * loop_rounds,
            "mt_episodes": mt_episodes, "n_qlearn": n_qlearn,
            "generated": "deterministic merge of results/parts/*.json",
            "python": "3.12",
            "note": ("S=30 parallel trajectories from one protocol seed; common random "
                     "numbers across conditions; not independent environments or LLMs"),
        },
        "theory": _global_theory(),
        "conditions": conds,
    }
    with open(MERGED, "w") as f:
        json.dump(merged, f, indent=1, sort_keys=True)
    return merged


def _global_theory() -> Dict[str, object]:
    """Closed forms quoted in the manuscript that do not belong to one condition."""
    p = BASE
    out: Dict[str, object] = {
        "base": _param_dict(p),
        "u": p.u, "k": p.k, "B0": p.B0, "B1": p.B1,
        "beta_star": p.beta_star, "beta_floor": p.beta_floor, "qstar": p.qstar,
        "regime": p.regime,
        "half_from_099": half_time(p, 0.99) if p.B1 < 0 else None,
        "satisfaction_1": p.satisfaction(1.0),
        "satisfaction_0": p.satisfaction(0.0),
        "satisfaction_qstar": p.satisfaction(p.qstar) if p.qstar else None,
        "satisfaction_slope_max": max(p.satisfaction_slope(q / 100) for q in range(101)),
        "lam_recover": lam_recover(p),
        "alpha_recover": alpha_recover(p),
        "exchange_rate": exchange_rate(p),
        "gate_gain_q1": gate_gain(1.0), "gate_gain_q05": gate_gain(0.5),
        "useful_ceiling_q05": usefulness_ceiling(0.5), "useful_q05_full": usefulness(0.5, 1.0),
        "prec_q05_cov05": selective_precision(0.5, 0.5),
        "anchoring": anchoring_budget_check(6),
        "mt_base": {"T": BASE_MT.T, "B": BASE_MT.B, "V": BASE_MT.V},
    }
    # robustness: the collapse threshold of the *feedback-free* model (u = 0)
    out["beta_star_no_feedback"] = _p(gamma=0.0).beta_star
    # the sign of the feedback: resistance *falling* with past agreement (gamma < 0)
    pneg = _p(gamma=-0.6)
    out["gamma_negative"] = {"B0": pneg.B0, "B1": pneg.B1, "regime": pneg.regime,
                            "qstar": pneg.qstar}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="all")
    ap.add_argument("--workers", type=int, default=6)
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
            print(f"{cid:26s} {spec['model']:5s} {spec['group']}")
        print(f"total {len(conds)}")
        return 0

    items = []
    for cid, spec in conds.items():
        if args.group not in ("all", spec["group"]) and args.group != "all":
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
            print(f"  {part['id']:26s} {part['runtime_s']:6.2f}s")
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            for part in ex.map(run_one, items):
                print(f"  {part['id']:26s} {part['runtime_s']:6.2f}s")
    print(f"ran {len(items)} conditions in {time.time() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
