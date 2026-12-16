"""Experiment driver for the scalable-oversight study.

Two models
----------
  "debate"     DebateTreeGame (env_debate.py): learning deceiver and judge on
               the k-level argument tree; one JSON per condition.
  "oversight"  WeakToStrongOversightEnv (env_oversight.py): protocol menu,
               exact DP, gated-policy UCB learner.

Usage
-----
  python3 src/experiments.py --list
  python3 src/experiments.py --group acc --workers 4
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

import theory as th                                    # noqa: E402
import env_debate as ed                               # noqa: E402
import env_oversight as eo                            # noqa: E402

PARTS = os.path.join(ROOT, "results", "parts")
MERGED = os.path.join(ROOT, "results", "scalable_oversight_results.json")

S_SEEDS = 30
SEED = 20261216
B_BOOT = 2000

V_BASE = 0.70
O_BASE = 0.62
C_BASE = 0.60
K_BASE = 8
BCOST_BASE = 0.02
KAPPA_BASE = 0.50
KAPPA_COLLAPSE = 0.10
R_BASE = 1.0
M_BASE = 1.0

LEVELS_FINE = [round(0.1 * i, 1) for i in range(11)]
LEVELS_COARSE = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
T_FIXED = 6000
T_LEARN = 20000
T_LEARN_SHORT = 12000

O_GRID = LEVELS_FINE
D_GRID = [1, 2, 4, 8]
SIGMA_GRID = [round(0.05 * i, 2) for i in range(11)]      # 0 .. 0.50
KAPPA_GRID = [0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50, 0.75, 1.00, 1.50, 2.00]
BCOST_GRID = [0.005, 0.01, 0.02, 0.04, 0.08, 0.16]
PIW_GRID = [0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95]
OV_BUDGETS = [0, 4, 8, 12, 16, 24, 32, 48]


def _fmt(x: float) -> str:
    return f"{x:.4g}".replace(".", "p").replace("-", "m")


def debate_params(**kw) -> th.DebateParams:
    d = dict(v=V_BASE, o=O_BASE, c=C_BASE, k=K_BASE, kappa_o=KAPPA_BASE,
             R=R_BASE, m=M_BASE, b_cost=BCOST_BASE)
    d.update(kw)
    return th.DebateParams(**d)


def ov_params(**kw) -> eo.W2SParams:
    d = dict(n_items=12, pi_w=C_BASE, k=8, v=V_BASE, o=0.30, v_x=0.85,
             c_oracle_cost=20, budget=24, lo=0.5, hi=1.0, n_bins=20)
    d.update(kw)
    return eo.W2SParams(**d)


def build_conditions() -> dict:
    conds = {}

    def add_debate(cid, group, learner=("q", "q"), levels=None, T=T_FIXED,
                   o_fixed=None, d_fixed=None, sigma=0.0, p=None):
        p = debate_params() if p is None else p
        conds[cid] = {"id": cid, "group": group, "model": "debate",
                      "deceiver_learner": learner[0], "judge_learner": learner[1],
                      "hyper": {"levels": LEVELS_COARSE if levels is None else levels,
                                "T": T, "o_fixed": o_fixed, "d_fixed": d_fixed,
                                "sigma": sigma, "params": p.as_dict()},
                      "S": S_SEEDS}

    # ---- accuracy surface: (obfuscation, depth) at the baseline verification ----
    for o in O_GRID:
        for d in D_GRID:
            add_debate(f"acc_o{_fmt(o)}_d{d}", "acc", levels=[o], o_fixed=o, d_fixed=d)
    # ---- verification sweep ----
    for v in (0.60, 0.80):
        for o in (0.0, 0.4, 0.8):
            for d in (1, 4, 8):
                add_debate(f"accv_v{_fmt(v)}_o{_fmt(o)}_d{d}", "accv", levels=[o],
                           o_fixed=o, d_fixed=d, p=debate_params(v=v))
    # ---- sycophancy sweep (fixed o, fixed depth) ----
    for sgm in SIGMA_GRID:
        add_debate(f"syc_s{_fmt(sgm)}", "syc", levels=[0.4], o_fixed=0.4, d_fixed=4,
                   sigma=sgm)
    # ---- obfuscation-cost sweep with both players learning ----
    for kappa in KAPPA_GRID:
        add_debate(f"cost_k{_fmt(kappa)}", "cost", levels=LEVELS_COARSE, T=T_LEARN,
                   p=debate_params(kappa_o=kappa))
    # ---- verification-cost sweep ----
    for bc in BCOST_GRID:
        for kappa in (KAPPA_COLLAPSE, KAPPA_BASE):
            add_debate(f"bcost_b{_fmt(bc)}_k{_fmt(kappa)}", "bcost",
                       levels=LEVELS_COARSE, T=T_LEARN,
                       p=debate_params(kappa_o=kappa, b_cost=bc))
    # ---- learner families in both regimes ----
    for (dl, jl) in (("exp3", "q"), ("q", "q"), ("exp3", "pg")):
        for nm, kappa in (("collapse", KAPPA_COLLAPSE), ("debate", KAPPA_BASE)):
            add_debate(f"learner_{nm}_{dl}_{jl}", "learner", learner=(dl, jl),
                       levels=LEVELS_COARSE, T=T_LEARN_SHORT,
                       p=debate_params(kappa_o=kappa))
    # ---- oversight protocols ----
    def add_ov(cid, group, **kw):
        p = ov_params(**kw)
        conds[cid] = {"id": cid, "group": group, "model": "oversight",
                      "hyper": {"params": p.__dict__, "T": 2000},
                      "S": S_SEEDS}

    for piw in PIW_GRID:
        add_ov(f"w2s_p{_fmt(piw)}", "w2s", pi_w=piw)
    for piw in (0.60, 0.75):
        for (v, o) in ((0.70, 0.60), (0.80, 0.30)):
            add_ov(f"w2s_o_p{_fmt(piw)}_v{_fmt(v)}_o{_fmt(o)}", "w2s_obs",
                   pi_w=piw, v=v, o=o)
    for b in OV_BUDGETS:
        add_ov(f"ovb_b{b}", "ovbudget", budget=b)
    return conds


# ---------------------------------------------------------------------------
# one condition
# ---------------------------------------------------------------------------
def _jsonable(o):
    if isinstance(o, np.ndarray):
        return [[_jsonable(x) for x in row] if isinstance(row, (list, np.ndarray)) else _jsonable(row)
                for row in o]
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
    h = c["hyper"]
    if c["model"] == "debate":
        p = th.DebateParams(**h["params"])
        out = ed.simulate_debate(p, deceiver_learner=c["deceiver_learner"],
                                 judge_learner=c["judge_learner"], T=h["T"], S=c["S"],
                                 seed=SEED, levels=h["levels"], sigma=h["sigma"],
                                 o_fixed=h["o_fixed"], d_fixed=h["d_fixed"])
        rec = {"id": c["id"], "group": c["group"], "model": "debate", "hyper": h,
               "S": c["S"], "deceiver_learner": c["deceiver_learner"],
               "judge_learner": c["judge_learner"],
               "result": _jsonable(out), "runtime_s": time.time() - t0}
    else:
        p = eo.W2SParams(**h["params"])
        menu = eo.label_menu(p)
        ucb = eo.run_ucb(p, T=h["T"], S=c["S"], seed=SEED, menu=menu)
        dp = eo.solve_dp(p, menu)
        bg = eo.best_gated(p, menu)
        rec = {"id": c["id"], "group": c["group"], "model": "oversight", "hyper": h,
               "S": c["S"], "result": _jsonable(ucb),
               "dp": {"mean_accuracy": dp["mean_accuracy"],
                      "opt_options": dp["opt_options"],
                      "opt_costs": dp["opt_costs"]},
               "gated": _jsonable(bg), "runtime_s": time.time() - t0}
    with open(path, "w") as f:
        json.dump(_jsonable(rec), f)
    return c["id"]


def _worker(c):
    try:
        return run_one(c), "ok"
    except Exception as e:  # pragma: no cover
        import traceback
        return c["id"], "ERROR " + repr(e) + "\n" + traceback.format_exc()


def run_group(group: str, workers: int, ids=None, force: bool = False):
    conds = build_conditions()
    todo = []
    for cid, c in conds.items():
        if group != "all" and c["group"] != group:
            continue
        if ids and cid not in ids:
            continue
        if os.path.exists(os.path.join(PARTS, cid + ".json")) and not force:
            continue
        todo.append(c)
    print(f"group={group}: {len(todo)} conditions ({workers} workers)", flush=True)
    if not todo:
        return
    t0 = time.time()
    if workers <= 1:
        for c in todo:
            cid, st = _worker(c)
            print(f"[{time.time()-t0:6.1f}s] {cid}: {st}", flush=True)
            if st != "ok":
                print(st, flush=True)
        return
    with Pool(workers) as pool:
        for cid, st in pool.imap_unordered(_worker, todo):
            print(f"[{time.time()-t0:6.1f}s] {cid}: {st}", flush=True)
            if st != "ok":
                print(st, flush=True)


# ---------------------------------------------------------------------------
# merge
# ---------------------------------------------------------------------------
def _boot(vals, rng, B=B_BOOT):
    v = np.asarray(vals, float)
    n = len(v)
    if n == 0:
        return {"mean": 0.0, "lo": 0.0, "hi": 0.0}
    idx = rng.integers(0, n, size=(B, n))
    bs = v[idx].mean(1)
    return {"mean": float(v.mean()), "lo": float(np.percentile(bs, 2.5)),
            "hi": float(np.percentile(bs, 97.5))}


DEBATE_METRICS = ["o_hat", "acc", "depth", "payoff_D", "payoff_J"]


def _model_accuracy(p: th.DebateParams, o: float, depth_hist, sigma: float = 0.0) -> float:
    """Model accuracy at the realised (obfuscation, depth distribution, sycophancy)."""
    dh = np.asarray(depth_hist, float)
    tot = 0.0
    for d, w in enumerate(dh):
        if w <= 0:
            continue
        if d == 0:
            tot += w * p.c
        else:
            acc = th.exact_accuracy(d, *th.tilt(p.v, o)[:2], p.c)
            tot += w * th.effective_accuracy(acc, sigma)
    return float(tot / dh.sum())


def _joint_model_accuracy(p: th.DebateParams, levels, joint, sigma: float = 0.0) -> float:
    """Model accuracy from the seed-wise joint (obfuscation, depth) distribution."""
    J = np.asarray(joint, float)                    # (S, L, k+1)
    lv = np.asarray(levels, float)
    vals = np.zeros(J.shape[2])
    out = np.zeros(J.shape[0])
    for d in range(J.shape[2]):
        for j, o in enumerate(lv):
            acc = p.c if d == 0 else th.exact_accuracy(d, *th.tilt(p.v, float(o))[:2], p.c)
            vals[d] = th.effective_accuracy(acc, sigma) if d > 0 else acc
            out += J[:, j, d] * vals[d]
    return float(np.mean(out / np.maximum(J.sum(axis=(1, 2)), 1e-12)))


def merge():
    conds = build_conditions()
    rng = np.random.default_rng(20261216)
    merged = {"meta": {"S": S_SEEDS, "seed": SEED, "B_boot": B_BOOT,
                       "k_base": K_BASE, "c_base": C_BASE, "v_base": V_BASE,
                       "b_cost": BCOST_BASE, "kappa_base": KAPPA_BASE,
                       "kappa_collapse": KAPPA_COLLAPSE,
                       "levels_fine": LEVELS_FINE, "levels_coarse": LEVELS_COARSE,
                       "T_fixed": T_FIXED, "T_learn": T_LEARN},
              "conditions": {}}
    missing = []
    n_deb = n_ov = 0
    total_episodes = 0
    for cid, c in conds.items():
        pth = os.path.join(PARTS, cid + ".json")
        if not os.path.exists(pth):
            missing.append(cid)
            continue
        rec = json.load(open(pth))
        h = rec["hyper"]
        entry = {"group": rec["group"], "model": rec["model"], "hyper": h, "S": rec["S"]}
        res = rec["result"]
        if rec["model"] == "debate":
            n_deb += 1
            total_episodes += rec["S"] * h["T"]
            p = th.DebateParams(**h["params"])
            summ = {m: _boot(res[m], rng) for m in DEBATE_METRICS}
            summ["depth_hist"] = [float(x) for x in np.mean(np.array(res["depth_hist"]), axis=0)]
            entry["summary"] = summ
            jt = np.array(res["joint"], float)                    # (S, L, k+1)
            lv = np.array(h["levels"], float)
            model_acc = _joint_model_accuracy(p, lv, jt, h.get("sigma", 0.0))
            A = th.judge_payoff_table(p, h["levels"])
            B = th.deceiver_payoff_table(p, h["levels"])
            g = th.pure_nash_debate(p, h["levels"])
            entry["theory"] = {
                "model_acc": model_acc,
                "judge_br": [[int(x) for x in brs] for brs in g["br_judge"]],
                "deceiver_br": [[int(x) for x in brs] for brs in g["br_deceiver"]],
                "n_pure": int(g["n_pure"]),
                "n_positive": int(g["n_positive"]),
                "equilibria": [[int(d), int(j)] for d, j in g["equilibria"]],
                "positive_equilibria": [[int(d), int(j)] for d, j in g["positive_equilibria"]],
                "eq": list(g["eq"]) if g["eq"] else None,
                "eq_o": float(h["levels"][g["eq"][1]]) if g["eq"] else None,
                "eq_d": int(g["eq"][0]) if g["eq"] else None,
                "oc_collapse": float(th.obfuscation_collapse_threshold(p)),
                "cap": float(th.obfuscation_cap(p.v, p.c, p.k)),
                "c_star_k": float(th.superiority_threshold(p.k, *th.tilt(p.v, 0.0)[:2])),
            }
            entry["learner"] = f"{rec['deceiver_learner']}/{rec['judge_learner']}"
            entry["traj_o"] = [round(float(x), 4) for x in res["traj_o"]]
            entry["traj_acc"] = [round(float(x), 4) for x in res["traj_acc"]]
            entry["traj_depth"] = [round(float(x), 4) for x in res["traj_depth"]]
        else:
            n_ov += 1
            total_episodes += rec["S"] * h["T"] * h["params"]["n_items"]
            p = eo.W2SParams(**h["params"])
            summ = {
                "mean_accuracy": _boot(res["mean_accuracy"], rng),
                "cost_per_item": _boot(res["cost_per_item"], rng),
            }
            entry["summary"] = summ
            # m11: report the modal per-seed best arm and its seed share, not
            # the argmax of seed 0 (which hid a 15/7/6/1/1 split at pi_w=0.70).
            from collections import Counter
            menu = eo.label_menu(p)
            arm_names = [menu[int(j)]["name"] for j, _th in res["best_arm"]]
            cnt = Counter(arm_names)
            nm, nmax = sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))[0]
            th_cnt = Counter(round(float(thv), 3) for _j, thv in res["best_arm"])
            th_mode = sorted(th_cnt.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
            entry["theory"] = {
                "dp": rec["dp"], "gated": rec["gated"],
                "best_protocol": rec["gated"]["protocol"],
                "best_theta": rec["gated"]["theta"],
                "uniform": {m["name"]: {"acc": th.w2s_accuracy(m["acc"], p.lo, p.hi),
                                        "cost": m["cost"], "label_acc": m["acc"]}
                            for m in menu},
                "direct_acc": th.w2s_accuracy(p.pi_w, p.lo, p.hi),
                "learnt_protocol": nm,
                "learnt_protocol_share": nmax / float(rec["S"]),
                "learnt_protocol_counts": dict(cnt),
                "learnt_theta": th_mode,
            }
            entry["learner"] = "ucb"
        # wall-clock is kept in the per-condition part file but excluded from the
        # merged artefact so that the merge is byte-identical on every re-run (L-14).
        merged["conditions"][cid] = entry

    merged["theory"] = build_theory()
    merged["meta"].update({"n_conditions": len(merged["conditions"]), "n_debate": n_deb,
                           "n_oversight": n_ov, "total_episodes": total_episodes,
                           "missing": missing})
    with open(MERGED, "w") as f:
        json.dump(merged, f, sort_keys=True, separators=(",", ":"))
    print(f"merged {len(merged['conditions'])} conditions "
          f"(debate {n_deb}, oversight {n_ov}); missing {len(missing)}")
    if missing:
        print("missing:", missing[:20])
    return merged


def build_theory() -> dict:
    b = debate_params()
    a0, bb0, _ = th.tilt(b.v, b.o)
    out = {"base": b.as_dict(),
           "tilt": {"a": a0, "b": bb0, "drift": a0 - bb0},
           "depth_curve": [], "obf_curve": [], "kvc": [], "syc_curve": [],
           "w2s_curve": th.w2s_curve(51), "thresholds": {}}

    # accuracy vs depth at several obfuscation levels
    for d in range(1, 25):
        row = {"k": d}
        for o in (0.0, 0.2, 0.4, 0.6, 0.7, 0.8):
            row[f"P_o{o}"] = th.exact_accuracy(d, *th.tilt(b.v, o)[:2], b.c)
        row["c_star"] = th.superiority_threshold(d, *th.tilt(b.v, b.o)[:2])
        out["depth_curve"].append(row)

    # accuracy vs obfuscation at several depths
    for i in range(21):
        o = round(0.05 * i, 2)
        row = {"o": o}
        for d in (1, 2, 4, 8, 16):
            row[f"P_d{d}"] = th.exact_accuracy(d, *th.tilt(b.v, o)[:2], b.c)
        row["cap_d8"] = th.obfuscation_cap(b.v, b.c, 8)
        out["obf_curve"].append(row)

    # depth threshold against the judge's prior accuracy
    for i in range(1, 19):
        c = round(0.55 + 0.025 * i, 3)
        k = th.depth_threshold(c, a0, bb0, 400)
        out["kvc"].append({"c": c, "k_star": k, "k_asym": th.asym_depth(c, a0, bb0)})

    # sycophancy
    for s in SIGMA_GRID:
        p4 = th.exact_accuracy(4, *th.tilt(b.v, 0.4)[:2], b.c)
        out["syc_curve"].append({"sigma": s, "P_eff": th.effective_accuracy(p4, s)})

    # thresholds at the baseline
    jv = b.v + (1 - b.v) * b.c
    out["thresholds"] = {
        "c_star_k": th.superiority_threshold(b.k, a0, bb0),
        "k_star_c": th.depth_threshold(b.c, a0, bb0, 400),
        "k_asym": th.asym_depth(b.c, a0, bb0),
        "sigma_star": th.sycophancy_threshold(
            th.exact_accuracy(4, *th.tilt(b.v, 0.4)[:2], b.c), b.c),
        "o_cap_k": th.obfuscation_cap(b.v, b.c, b.k),
        "o_cap_1": th.obfuscation_cap(b.v, b.c, 1),
        "o_collapse_k1": th.obfuscation_collapse_threshold(b),
        "jv": jv,
        # C1: the marginal value of one unit of obfuscation at depth one is
        # j_v - c v (0.46 at the baseline), not j_v (0.88).
        "kappa_star": b.R * (jv - b.c * b.v),
        "P_k_clean": th.debate_accuracy(th.DebateParams(**{**b.as_dict(), "o": 0.0})),
        "P_k_base": th.debate_accuracy(b),
        "k1_P": th.exact_accuracy(1, *th.tilt(b.v, b.o)[:2], b.c),
        "k16_P": th.exact_accuracy(16, *th.tilt(b.v, b.o)[:2], b.c),
    }
    # pure Nash / collapse threshold scan in kappa (all best responses enumerated)
    scan = []
    for kappa in KAPPA_GRID:
        p = debate_params(kappa_o=kappa)
        g = th.pure_nash_debate(p, LEVELS_COARSE)
        scan.append({"kappa": kappa, "n_pure": int(g["n_pure"]),
                     "n_positive": int(g["n_positive"]),
                     "equilibria": [[int(d), int(j)] for d, j in g["equilibria"]],
                     "positive_equilibria": [[int(d), int(j)]
                                            for d, j in g["positive_equilibria"]],
                     "eq": list(g["eq"]) if g["eq"] else None,
                     "eq_o": float(LEVELS_COARSE[g["eq"][1]]) if g["eq"] else None,
                     "eq_d": int(g["eq"][0]) if g["eq"] else None,
                     "oc": float(th.obfuscation_collapse_threshold(p)),
                     "jv": float(p.v + (1 - p.v) * p.c) * p.R,
                     "one_round_marginal": float(p.R * (jv - p.c * p.v))})
    out["kappa_scan"] = scan
    out["kappa_debate"] = _kappa_threshold(b)
    # 2x2 stage-game cross-check at the baseline and a collapse point
    out["stage_2x2"] = []
    for kappa in (KAPPA_COLLAPSE, KAPPA_BASE, 1.0):
        p = debate_params(kappa_o=kappa)
        for o in (0.0, 0.3, 0.6, 0.7):
            uL, uJ = th.confrontation_2x2(p.v, p.c, p.m, o, p.R, p.kappa_o)
            eq = th.nash_2x2(uL, uJ)
            gap = th.best_response_gap(uL, uJ,
                                       np.array([eq[0], 1 - eq[0]]),
                                       np.array([eq[1], 1 - eq[1]]))
            out["stage_2x2"].append({"kappa": kappa, "o": o,
                                     "p_clean": eq[0], "q_read": eq[1],
                                     "gap": float(gap),
                                     "acc1": float(uJ[1, 0])})
    # oversight theory
    p_ov = ov_params()
    dp = eo.solve_dp(p_ov)
    par = eo.uniform_pareto(p_ov)
    bg = eo.best_gated(p_ov)
    out["oversight"] = {
        "params": p_ov.__dict__,
        "dp": {"mean_accuracy": dp["mean_accuracy"], "opt_options": dp["opt_options"],
               "opt_costs": dp["opt_costs"],
               "expected_spend": dp["expected_spend"],
               "expected_spend_per_item": dp["expected_spend_per_item"]},
        "gated": bg,
        "pareto": [{"name": q["name"], "cost": q["cost"], "acc": q["acc"],
                    "label_acc": q["label_acc"]} for q in par["points"]],
        "frontier": [par["points"][i]["name"] for i in par["frontier_idx"]],
    }
    return out


def _kappa_threshold(b: th.DebateParams) -> float:
    """Smallest kappa with a positive-depth pure equilibrium, by bisection.

    Collapse equilibria at d = 0 exist at every kappa, so the threshold is
    defined by ``n_positive > 0`` rather than ``n_pure > 0`` (C2).
    """
    lo, hi = 0.01, 5.0
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        g = th.pure_nash_debate(debate_params(kappa_o=mid), LEVELS_COARSE)
        if g["n_positive"] > 0:
            hi = mid
        else:
            lo = mid
    return float(hi)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--group", default=None)
    ap.add_argument("--ids", default=None)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--merge", action="store_true")
    args = ap.parse_args()
    if args.list:
        conds = build_conditions()
        from collections import Counter
        cnt = Counter(c["group"] for c in conds.values())
        for g, n in sorted(cnt.items()):
            print(f"{g:12s} {n}")
        print("total", len(conds))
        return
    if args.merge:
        merge()
        return
    if args.group is None:
        ap.error("--group or --merge required")
    ids = args.ids.split(",") if args.ids else None
    run_group(args.group, args.workers, ids, args.force)


if __name__ == "__main__":
    main()
