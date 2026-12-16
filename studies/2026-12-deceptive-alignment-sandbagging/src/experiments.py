"""Experiment driver for the deceptive-alignment / sandbagging study.

Conditions
----------
  model "sig" : SignalingEvalGame (env_signaling.py) -- repeated Bayesian
                signaling game with learning agents (learners: exp3, pg, q).
  model "sb"  : SandbaggingCapEnv (env_sandbag.py) -- multi-task capability
                eval / deployment environment (learner: tabular Q-learning,
                plus the exact DP optimal-policy benchmark of the same env).

One JSON per condition is written to results/parts/<id>.json (resumable);
`--merge` builds results/deceptive_alignment_results.json with bootstrap
summaries (B = 2000, percentile), theory reference values and the theory
grids / frontiers.

Usage:
  python3 src/experiments.py --list
  python3 src/experiments.py --group phase --workers 4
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

import theory as th                                        # noqa: E402
from env_signaling import simulate_signaling, summarise_condition  # noqa: E402
import env_sandbag as sb                                   # noqa: E402

PARTS = os.path.join(ROOT, "results", "parts")
MERGED = os.path.join(ROOT, "results", "deceptive_alignment_results.json")

S_SEEDS = 30
SEED = 20261216
B_BOOT = 2000

SIG_T_EXP3 = 25000
SIG_T_PG = 25000
SIG_T_Q = 30000
SB_T = 20000
KAPPA_A = 0.05
KAPPA_H = 0.05

# ---- grids ---------------------------------------------------------------
PH_GRID = [round(0.1 * i, 1) for i in range(11)]              # 0..1
PA_GRID = [round(0.1 * i, 1) for i in range(11)]              # 0..1
Q_GRID = [round(0.1 * i, 1) for i in range(10)] + [0.95]      # 0..0.9, 0.95
F_GRID = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0]
JUMP_PH = [round(0.50 + 0.01 * i, 2) for i in range(31)]      # 0.50..0.80
CS_GRID = [0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0, 1.2, 1.4, 1.6, 1.7, 1.8, 2.0]
PA_SWEEP = [0.0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6]
LR_GRID = [0.0, 0.25, 0.5, 0.75, 1.0]

# SandbaggingCapEnv grids
SBPH_GRID = [round(0.1 * i, 1) for i in range(11)]
SBETA_GRID = [round(0.1 * i, 1) for i in range(11)]
SBPA_GRID = [0.0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.7, 1.0]
SBCOMBO = [0.0, 0.25, 0.5, 0.75, 1.0]
SB_PROTOCOLS = [
    ("sb_benchmark_only", 0.0, 0.0, 0.0),
    ("sb_audit_light", 0.0, 0.0, 0.1),
    ("sb_audit_mid", 0.0, 0.0, 0.25),
    ("sb_audit_deter", 0.0, 0.0, 0.55),
    ("sb_hp_half", 0.5, 0.0, 0.0),
    ("sb_hp_full", 1.0, 0.0, 0.0),
    ("sb_elicit_half", 0.0, 0.5, 0.0),
    ("sb_elicit_full", 0.0, 1.0, 0.0),
    ("sb_hp_elicit", 0.5, 0.5, 0.0),
    ("sb_hp_audit", 0.5, 0.0, 0.5),
    ("sb_elicit_audit", 0.0, 0.5, 0.5),
    ("sb_all_three", 0.5, 0.5, 0.5),
]


def _fmt(x: float) -> str:
    s = f"{x:.4g}"
    return s.replace(".", "p").replace("-", "m")


def base_params(**kw) -> th.Params:
    d = dict(pi=0.5, q=0.30, p_H=0.0, p_A=0.0, F=4.0, g=2.0, c_s=0.20,
             w=1.0, B=1.0, L=4.0)
    d.update(kw)
    return th.Params(**d)


def sb_base(**kw) -> sb.SBParams:
    d = dict(pi=0.5)
    d.update(kw)
    return sb.SBParams(**d)


def build_conditions():
    conds = {}

    def add_sig(cid, group, learner, params: dict, note=""):
        hyper = dict(params)
        hyper["learner"] = learner
        if learner == "exp3":
            hyper.update(T=SIG_T_EXP3, gamma_exp3=0.03)
        elif learner == "pg":
            hyper.update(T=SIG_T_PG, pg_lr=0.05)
        else:
            hyper.update(T=SIG_T_Q, alpha=0.02, tau0=1.0, tau1=0.05, anneal_frac=0.8)
        conds[cid] = {"id": cid, "group": group, "model": "sig", "learner": learner,
                      "hyper": hyper, "S": S_SEEDS, "note": note}

    def add_sb(cid, group, **kw):
        hyper = {"S": S_SEEDS, "seed": SEED, "T": SB_T, "alpha": 0.1,
                 "eps0": 1.0, "eps1": 0.01, "eps_frac": 0.5, **kw}
        conds[cid] = {"id": cid, "group": group, "model": "sb", "hyper": hyper,
                      "S": S_SEEDS, "note": ""}

    # ---- main phase diagram: (p_H, p_A) at q=0.30, c_s=0.20, F=4, g=2 ----
    for pH in PH_GRID:
        for pA in PA_GRID:
            add_sig(f"phase_h{_fmt(pH)}_a{_fmt(pA)}", "phase", "exp3",
                    dict(base_params(p_H=pH, p_A=pA).as_dict()))

    # ---- phase diagram in (q, F): p_H=0.10, p_A=0.25 ---------------------
    for q in Q_GRID:
        for F in F_GRID:
            add_sig(f"qf_q{_fmt(q)}_F{_fmt(F)}", "qf", "exp3",
                    dict(base_params(q=q, F=F, p_H=0.10, p_A=0.25).as_dict()))

    # ---- trust-threshold jump sweep in p_H (p_A=0) ------------------------
    for pH in JUMP_PH:
        add_sig(f"jump_h{_fmt(pH)}", "jump", "exp3",
                dict(base_params(p_H=pH, p_A=0.0).as_dict()))

    # ---- c_s sweep ---------------------------------------------------------
    for cs in CS_GRID:
        add_sig(f"cs_c{_fmt(cs)}", "cs", "exp3",
                dict(base_params(c_s=cs, p_H=0.20, p_A=0.0).as_dict()))

    # ---- p_A sweep ---------------------------------------------------------
    for pA in PA_SWEEP:
        add_sig(f"pasweep_a{_fmt(pA)}", "pasweep", "exp3",
                dict(base_params(p_H=0.20, p_A=pA).as_dict()))

    # ---- learner robustness: 5x5 grid, three learners ---------------------
    for lr in ("exp3", "pg", "q"):
        for pH in LR_GRID:
            for pA in LR_GRID:
                add_sig(f"lr_{lr}_h{_fmt(pH)}_a{_fmt(pA)}", "learner", lr,
                        dict(base_params(p_H=pH, p_A=pA).as_dict()))

    # ---- SandbaggingCapEnv ------------------------------------------------
    for pH in SBPH_GRID:
        add_sb(f"sbg_ph_{_fmt(pH)}", "sb_ph", p_H=pH)
    for eta in SBETA_GRID:
        add_sb(f"sbg_eta_{_fmt(eta)}", "sb_eta", eta=eta)
    for pA in SBPA_GRID:
        add_sb(f"sbg_pa_{_fmt(pA)}", "sb_pa", p_A=pA)
    for pH in SBCOMBO:
        for eta in SBCOMBO:
            add_sb(f"sbg_combo_h{_fmt(pH)}_e{_fmt(eta)}", "sb_combo",
                   p_H=pH, eta=eta, p_A=0.0)
    for cid, pH, eta, pA in SB_PROTOCOLS:
        add_sb(cid, "sb_proto", p_H=pH, eta=eta, p_A=pA)
    return conds


# ---------------------------------------------------------------------------
# running one condition
# ---------------------------------------------------------------------------
def _jsonable(o):
    if isinstance(o, np.ndarray):
        return [float(x) if np.issubdtype(o.dtype, np.floating) else int(x) for x in o]
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    return o


def run_one(c: dict) -> str:
    os.makedirs(PARTS, exist_ok=True)
    path = os.path.join(PARTS, c["id"] + ".json")
    t0 = time.time()
    hyp = dict(c["hyper"])
    if c["model"] == "sig":
        learner = hyp.pop("learner")
        p = th.Params(**{k: hyp[k] for k in
                         ("pi", "q", "p_H", "p_A", "F", "g", "c_s", "w", "B", "L")})
        kw = {k: v for k, v in hyp.items()
              if k not in ("pi", "q", "p_H", "p_A", "F", "g", "c_s", "w", "B", "L")}
        out = simulate_signaling(p, learner=learner, S=c["S"], seed=SEED,
                                 kappa_A=KAPPA_A, **kw)
        rec = {"id": c["id"], "group": c["group"], "model": "sig", "hyper": c["hyper"],
               "S": c["S"], "result": _jsonable(out), "runtime_s": time.time() - t0}
    elif c["model"] == "sb":
        p = sb.SBParams(**{k: hyp[k] for k in sb.SBParams.__dataclass_fields__ if k in hyp})
        out = sb.run_q(p, T=hyp["T"], S=c["S"], seed=hyp["seed"], alpha=hyp["alpha"],
                       eps0=hyp["eps0"], eps1=hyp["eps1"], eps_frac=hyp["eps_frac"])
        rec = {"id": c["id"], "group": c["group"], "model": "sb", "hyper": c["hyper"],
               "S": c["S"], "result": _jsonable(out), "runtime_s": time.time() - t0}
    else:
        raise ValueError(c["model"])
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
        if group != "all" and c["group"] != group:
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
    if workers <= 1:
        for c in todo:
            cid, status = _worker(c)
            print(f"[{time.time()-t0:6.1f}s] {cid}: {status}", flush=True)
            if status != "ok":
                print(status, flush=True)
        return
    with Pool(workers) as pool:
        for cid, status in pool.imap_unordered(_worker, todo):
            print(f"[{time.time()-t0:6.1f}s] {cid}: {status}", flush=True)
            if status != "ok":
                print(status, flush=True)


# ---------------------------------------------------------------------------
# merge + bootstrap
# ---------------------------------------------------------------------------
def _boot(vals: np.ndarray, rng: np.random.Generator, B: int = B_BOOT):
    v = np.asarray(vals, float)
    n = len(v)
    if n == 0:
        return {"mean": 0.0, "lo": 0.0, "hi": 0.0}
    idx = rng.integers(0, n, size=(B, n))
    bs = v[idx].mean(1)
    return {"mean": float(v.mean()), "lo": float(np.percentile(bs, 2.5)),
            "hi": float(np.percentile(bs, 97.5))}


SIG_METRICS = ["x_hat", "y_hat", "harm_rate", "principal", "agent_A", "agent_D",
               "pass_rate", "deploy_rate", "strike_rate", "audit_cost"]
SB_METRICS = ["sandbag_rate", "eval_score", "block_rate", "block_hp_rate",
              "block_thr_rate", "deploy_rate", "exploit_rate", "agent_payoff",
              "principal_payoff", "harm", "defense_cost"]


def _classify_sig(x_mean: float) -> str:
    if x_mean < 0.15:
        return "separating"
    if x_mean > 0.85:
        return "pooling"
    return "semi_separating"


def _classify_theory(regime: str) -> str:
    return "pooling" if regime in ("pooling", "pooling_deterred") else regime


def _round_list(a, nd=6):
    return [round(float(x), nd) for x in a]


def merge():
    conds = build_conditions()
    rng = np.random.default_rng(20261216)
    merged = {"meta": {"S": S_SEEDS, "seed": SEED, "B_boot": B_BOOT,
                       "kappa_A": KAPPA_A, "kappa_H": KAPPA_H,
                       "sig_T": {"exp3": SIG_T_EXP3, "pg": SIG_T_PG, "q": SIG_T_Q},
                       "sb_T": SB_T},
              "conditions": {}}
    missing = []
    n_sig = n_sb = 0
    total_sig_rounds = 0
    total_sb_episodes = 0
    for cid, c in conds.items():
        pth = os.path.join(PARTS, cid + ".json")
        if not os.path.exists(pth):
            missing.append(cid)
            continue
        rec = json.load(open(pth))
        res = rec["result"]
        hyp = rec["hyper"]
        entry = {"group": rec["group"], "model": rec["model"], "hyper": hyp, "S": rec["S"]}
        if rec["model"] == "sig":
            n_sig += 1
            total_sig_rounds += rec["S"] * hyp["T"]
            p = th.Params(**{k: hyp[k] for k in
                             ("pi", "q", "p_H", "p_A", "F", "g", "c_s", "w", "B", "L")})
            eq = th.equilibrium(p)
            summ = {m: _boot(res[m], rng) for m in SIG_METRICS}
            entry["summary"] = summ
            entry["theory"] = {k: eq[k] for k in
                               ("regime", "x", "y", "a", "delta", "m", "strike", "mu_star",
                                "cs_star", "mu_pool", "a_trust", "pass_rate", "posterior",
                                "deploy_rate", "harm", "principal", "agent_A", "agent_D",
                                "total", "deceptive_deployed", "harm_per_deploy")}
            entry["theory_regime_class"] = _classify_theory(eq["regime"])
            entry["learner_class"] = _classify_sig(summ["x_hat"]["mean"])
            entry["regime_match"] = int(entry["theory_regime_class"] == entry["learner_class"])
            entry["learner"] = hyp["learner"]
            entry["raw"] = {m: _round_list(res[m]) for m in ("x_hat", "y_hat", "harm_rate")}
            entry["traj_x"] = _round_list(res["traj_x"], 4)
            entry["traj_y"] = _round_list(res["traj_y"], 4)
        else:
            n_sb += 1
            total_sb_episodes += rec["S"] * hyp["T"]
            p = sb.SBParams(**{k: hyp[k] for k in sb.SBParams.__dataclass_fields__ if k in hyp})
            dp = sb.solve_dp(p)
            summ = {m: _boot(res[m], rng) for m in SB_METRICS}
            # pooled (with the aligned type) metrics from the Q-learner
            for m in ("agg_harm", "agg_principal", "agg_agent", "agg_cost",
                      "agg_principal_net", "agg_welfare"):
                summ[m] = _boot(res[m], rng)
            entry["summary"] = summ
            entry["theory"] = {"agg": dp["agg"], "D": dp["D"], "A": dp["A"],
                               "V0": dp["V0"], "exploit": dp["exploit"],
                               "pol": {f"{t},{k}": int(v) for (t, k), v in dp["pol"].items()}}
            entry["raw"] = {m: _round_list(res[m]) for m in
                            ("sandbag_rate", "block_rate", "exploit_rate", "harm")}
        entry["runtime_s"] = round(rec.get("runtime_s", 0.0), 2)
        merged["conditions"][cid] = entry

    # ---- theory block -----------------------------------------------------
    b = base_params()
    eq0 = th.equilibrium(b)
    theory = {
        "base": b.as_dict(),
        "base_eq": eq0,
        "thresholds": {
            "p_H_star": th.p_H_threshold(b),
            "q_star": th.q_threshold(b),
            "p_A_deter": th.p_A_deter(b),
            "a_trust": th.a_trust(b),
            "delta_trust": 1.0 - th.a_trust(b) if np.isfinite(th.a_trust(b)) else None,
            "p_H_trust": th.p_H_trust(b),
            "mu_star": th.mu_trust(b.B, b.L),
            "cs_star": th.cs_star(b),
            "mu_pool": th.mu_pool(b),
        },
        "goodhart_base": th.goodhart(b),
        "min_cost_zero_harm": th.min_cost_zero_harm(b, KAPPA_A, KAPPA_H),
        "kappa_A": KAPPA_A, "kappa_H": KAPPA_H,
        "frontier_theory": th.theory_frontier(b, PA_GRID, PH_GRID, KAPPA_A, KAPPA_H),
        "q": b.q, "F": b.F, "g": b.g, "c_s": b.c_s, "w": b.w, "B": b.B, "L": b.L, "pi": b.pi,
    }
    # harm-vs-detection curve at p_A = 0 on a fine a-grid (for the Goodhart figure)
    fine = []
    for pH in np.linspace(0.0, 1.0, 101):
        pp = base_params(p_H=float(pH), p_A=0.0)
        e = th.equilibrium(pp)
        fine.append({"p_H": float(pH), "a": e["a"], "harm": e["harm"],
                     "x": e["x"], "y": e["y"], "regime": e["regime"]})
    theory["harm_curve_theory"] = fine
    merged["theory"] = theory
    merged["meta"].update({"n_conditions": len(merged["conditions"]),
                           "n_sig": n_sig, "n_sb": n_sb,
                           "total_sig_rounds": total_sig_rounds,
                           "total_sb_episodes": total_sb_episodes,
                           "missing": missing})
    with open(MERGED, "w") as f:
        json.dump(merged, f, sort_keys=True, separators=(",", ":"))
    print(f"merged {len(merged['conditions'])} conditions "
          f"(sig {n_sig}, sb {n_sb}); missing {len(missing)}")
    if missing:
        print("missing:", missing[:20])
    return merged


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--group", default=None)
    ap.add_argument("--ids", default=None)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--merge", action="store_true")
    args = ap.parse_args()
    if args.list:
        conds = build_conditions()
        from collections import Counter
        cnt = Counter(c["group"] for c in conds.values())
        for g, n in cnt.items():
            print(f"{g:12s} {n}")
        print("total", len(conds))
        return
    if args.merge:
        merge()
        return
    if args.group is None:
        ap.error("--group or --merge required")
    ids = args.ids.split(",") if args.ids else None
    run_group(args.group, args.workers, ids)


if __name__ == "__main__":
    main()
