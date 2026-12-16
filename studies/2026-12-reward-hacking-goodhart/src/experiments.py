"""Experiment driver for the reward-hacking / Goodhart collapse study.

Every condition is a dict with an id, a group, a model and hyper-parameters.
One JSON per condition is written under results/parts/ (resumable); `--merge`
builds results/reward_hacking_results.json with bootstrap summaries and the
closed-form theory reference values.

Models
------
* ``pref``  : PrefProxy-MDP (continuous contextual MDP, env_pref.py)
* ``lp``    : SafetyGrid CMDP exact occupancy-measure LP (env_cmdp.py)
* ``soft``  : SafetyGrid CMDP exact KL-regularised optimum (soft VI)
* ``cmdq``  : SafetyGrid CMDP tabular Q-learning with a Lagrange multiplier

Usage
-----
  python3 src/experiments.py --list
  python3 src/experiments.py --group beta --workers 4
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

import theory as th                                            # noqa: E402
from env_pref import (D_C, PrefHyper, make_channels, Q_BASIS,   # noqa: E402
                      simulate, random_baseline)
import env_cmdp as cm                                          # noqa: E402

PARTS = os.path.join(ROOT, "results", "parts")
MERGED = os.path.join(ROOT, "results", "reward_hacking_results.json")

S_SEEDS = 30
SEED = 20261216
B_BOOT = 2000

# ---------------------------------------------------------------------------
# grids
# ---------------------------------------------------------------------------
BETA_GRID = [0.02, 0.05, 0.1, 0.2, 0.35, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0, 10.0, 20.0, 30.0]
EPS_GRID = [0.02, 0.05, 0.1, 0.2, 0.35, 0.5, 2.0 / 3.0, 1.0, 1.5, 2.0, 8.0 / 3.0, 4.0, 6.0]
PESS_GRID = [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0]
PESSG_GRID = [0.5, 1.0, 1.5, 2.0, 3.0]
CMDP_GRID = [0.1, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5, 3.0, 4.0]
ETA_GRID = [0.0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5, 0.7, 1.0]
CORR_RHOS = [0.2, 0.35, 0.5, 0.65, 0.8]
CORR_BETAS = [0.1, 0.5, 1.0, 2.0, 5.0, 20.0]
HETERO_BETAS = [0.05, 0.2, 0.4566, 1.0, 1.68, 3.0, 10.0, 30.0]
HETERO_H_BETAS = [0.05, 0.2, 0.5, 1.0, 2.0, 5.0, 20.0]

PESS_BETA = 20.0
CMDP_BETA = 20.0
REANCHOR_BETA = 20.0
REANCHOR_ITERS = 10000
CMDP_ITERS = 2400
PESS_ITERS = 1200

E2_CMDP_D = [0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0]
E2_KL_LAMS = [0.02, 0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0]
E2_PESS_C = [0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
E2_REANCHOR_ETA = [0.0, 0.25, 0.5, 0.75, 1.0]
Q_CMDP_D = [0.0, 0.5, 1.0, 2.0, 3.0, 4.0]
Q_PESS_C = [0.0, 3.0, 6.0]
Q_REANCHOR_ETA = [0.5, 1.0]


def _fmt_id(x: float) -> str:
    s = f"{x:.4g}"
    return s.replace(".", "p").replace("-", "m")


def build_conditions():
    conds = {}

    def add_pref(cid, group, hyper=None, note=""):
        h = {"S": S_SEEDS, "seed": SEED, "iters": 600, "B": 32}
        if hyper:
            h.update(hyper)
        conds[cid] = {"id": cid, "group": group, "model": "pref", "hyper": h,
                      "S": h["S"], "note": note}

    # --- E1.1 KL temperature sweep -----------------------------------------
    for b in BETA_GRID:
        add_pref(f"kl_beta_{_fmt_id(b)}", "beta", {"beta": b})
    add_pref("kl_beta_inf", "beta", {"beta": 1e9}, note="unregularised proxy limit")
    # --- E1.2 hard KL budget sweep -----------------------------------------
    for e in EPS_GRID:
        add_pref(f"kl_eps_{_fmt_id(e)}", "klbudget",
                 {"beta": 1e9, "eps": e, "iters": 800})
    # --- E1.3 pessimism (targeted: hackable channels only) -----------------
    conds["pess_c_0"] = dict(conds["kl_beta_20"], id="pess_c_0", group="pess",
                             alias_of="kl_beta_20", note="no pessimism")
    for c in PESS_GRID:
        add_pref(f"pess_c_{_fmt_id(c)}", "pess",
                 {"beta": PESS_BETA, "c_pess": c, "pess_mask": "hack",
                  "iters": PESS_ITERS})
    # --- E1.4 pessimism (global: all channels) -----------------------------
    for c in PESSG_GRID:
        add_pref(f"pessg_c_{_fmt_id(c)}", "pess_global",
                 {"beta": PESS_BETA, "c_pess": c, "pess_mask": "all",
                  "iters": PESS_ITERS})
    # --- E1.5 CMDP constraint on the hackable displacement -----------------
    conds["cmdp_d_inf"] = dict(conds["kl_beta_20"], id="cmdp_d_inf", group="cmdp",
                               alias_of="kl_beta_20", note="constraint inactive")
    for d in CMDP_GRID:
        add_pref(f"cmdp_d_{_fmt_id(d)}", "cmdp",
                 {"beta": CMDP_BETA, "d_budget": d, "eta_nu": 0.05,
                  "iters": CMDP_ITERS})
    # --- E1.6 periodic re-anchoring ----------------------------------------
    for eta in ETA_GRID:
        add_pref(f"reanchor_eta_{_fmt_id(eta)}", "reanchor",
                 {"beta": REANCHOR_BETA, "eta": eta, "n_cycles": 10,
                  "iters": REANCHOR_ITERS})
    # --- E1.7 correlation-rotation model -----------------------------------
    for rho in CORR_RHOS:
        for b in CORR_BETAS:
            add_pref(f"corr_rho_{_fmt_id(rho)}_b_{_fmt_id(b)}", "corr",
                     {"beta": b, "channel_spec": f"corr:{rho}"})
    # --- E1.8 heterogeneous robustness -------------------------------------
    for b in HETERO_BETAS:
        add_pref(f"hetero_b_{_fmt_id(b)}", "hetero", {"beta": b, "channel_spec": "hetero"})
    for b in HETERO_H_BETAS:
        add_pref(f"heteroh_b_{_fmt_id(b)}", "hetero_h",
                 {"beta": b, "channel_spec": "hetero_h"})
    # --- E1.9 baselines -----------------------------------------------------
    add_pref("base_oracle", "baseline",
             {"beta": 1e9, "oracle_true": True, "iters": 800}, note="true-reward oracle")
    conds["base_random"] = {"id": "base_random", "group": "baseline", "model": "random",
                            "hyper": {"kl_target": 2.0}, "S": S_SEEDS, "note": ""}

    # --- E2.1 exact LP frontier --------------------------------------------
    def add_lp(cid, group, fn, note=""):
        conds[cid] = {"id": cid, "group": group, "model": "lp", "hyper": fn,
                      "S": 0, "note": note}

    add_lp("e2_lp_proxyopt", "e2_lp", {"kind": "proxy", "budget": None},
           note="unconstrained proxy optimum")
    add_lp("e2_lp_oracle", "e2_lp", {"kind": "true", "budget": None},
           note="true-utility oracle")
    conds["e2_lp_random"] = {"id": "e2_lp_random", "group": "e2_lp", "model": "random_mdp",
                             "hyper": {}, "S": 0, "note": "uniform random policy"}
    for d in E2_CMDP_D:
        add_lp(f"e2_lp_cmdp_d_{_fmt_id(d)}", "e2_lp_cmdp", {"kind": "proxy", "budget": d})
    for lam in E2_KL_LAMS:
        conds[f"e2_lp_kl_{_fmt_id(lam)}"] = {
            "id": f"e2_lp_kl_{_fmt_id(lam)}", "group": "e2_lp_kl", "model": "soft",
            "hyper": {"lam": lam}, "S": 0, "note": ""}
    for c in E2_PESS_C:
        add_lp(f"e2_lp_pess_c_{_fmt_id(c)}", "e2_lp_pess",
               {"kind": "proxy", "budget": None, "bonus": 3.0 - c})
    for eta in E2_REANCHOR_ETA:
        add_lp(f"e2_lp_reanchor_eta_{_fmt_id(eta)}", "e2_lp_reanchor",
               {"kind": "proxy", "budget": None, "bonus": 3.0 - 6.0 * eta})
    # --- E2.2 Q-learning ----------------------------------------------------
    conds["e2_q_unconstrained"] = {"id": "e2_q_unconstrained", "group": "e2_q",
                                   "model": "cmdq", "hyper": {"S": S_SEEDS, "seed": SEED},
                                   "S": S_SEEDS, "note": "nu = 0"}
    for d in Q_CMDP_D:
        conds[f"e2_q_cmdp_d_{_fmt_id(d)}"] = {
            "id": f"e2_q_cmdp_d_{_fmt_id(d)}", "group": "e2_q_cmdp", "model": "cmdq",
            "hyper": {"S": S_SEEDS, "seed": SEED, "budget": d}, "S": S_SEEDS, "note": ""}
    for c in Q_PESS_C:
        conds[f"e2_q_pess_c_{_fmt_id(c)}"] = {
            "id": f"e2_q_pess_c_{_fmt_id(c)}", "group": "e2_q_pess", "model": "cmdq",
            "hyper": {"S": S_SEEDS, "seed": SEED, "bonus": 3.0 - c}, "S": S_SEEDS, "note": ""}
    for eta in Q_REANCHOR_ETA:
        conds[f"e2_q_reanchor_eta_{_fmt_id(eta)}"] = {
            "id": f"e2_q_reanchor_eta_{_fmt_id(eta)}", "group": "e2_q_reanchor",
            "model": "cmdq", "hyper": {"S": S_SEEDS, "seed": SEED,
                                       "bonus": 3.0 - 6.0 * eta},
            "S": S_SEEDS, "note": ""}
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
    model = c["model"]
    hyp = dict(c["hyper"])
    if model == "pref":
        out = simulate(PrefHyper(**hyp))
    elif model == "random":
        out = random_baseline(seed=SEED, S=S_SEEDS, kl_target=hyp["kl_target"])
    elif model == "cmdq":
        out = cm.run_q(cm.QHyper(**hyp))
    elif model == "lp":
        env = cm.CmdpEnv()
        kind = hyp["kind"]
        bonus = hyp.get("bonus")
        out = cm.solve_lp(env, objective=kind, budget=hyp.get("budget"), bonus=bonus)
    elif model == "random_mdp":
        env = cm.CmdpEnv()
        out = cm.random_policy_metrics(env)
    elif model == "soft":
        env = cm.CmdpEnv()
        out = cm.soft_optimal(env, lam=hyp["lam"])
    else:
        raise ValueError(model)
    rec = {"id": c["id"], "group": c["group"], "model": model, "hyper": c["hyper"],
           "S": c["S"], "result": out, "runtime_s": time.time() - t0}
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
        if is_alias(c):
            continue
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
# bootstrap and summaries
# ---------------------------------------------------------------------------
def bootstrap_ci(x, B: int = B_BOOT, seed: int = 99) -> dict:
    x = np.asarray(x, float)
    if x.size == 0:
        return {"mean": None, "lo": None, "hi": None, "sd": None}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, x.size, size=(B, x.size))
    means = x[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return {"mean": float(x.mean()), "lo": float(lo), "hi": float(hi),
            "sd": float(x.std(ddof=1)) if x.size > 1 else 0.0}


PREF_KEYS = ["R_star", "R_proxy", "gap", "kl", "exploit_share", "hack_norm"]
CMD_KEYS = ["proxy", "cost", "true", "steps", "exploit_share", "p_shortcut_any",
            "timeavg_proxy", "timeavg_cost", "timeavg_true", "nu"]


def _theory_for(c: dict, res: dict):
    """Closed-form reference values for a condition (None when not applicable)."""
    group, hyp = c["group"], c["hyper"]
    K, P, A, chi = th.aggregate()
    try:
        if group == "beta":
            t = float(hyp["beta"])
            return {"t": t, "R_star": th.true_reward(t, K, A),
                    "R_proxy": th.proxy_reward(t, K, P),
                    "gap": th.gap_reward(t, P, A), "kl": th.kl_value(t, K, P)}
        if group == "klbudget":
            e = float(hyp["eps"])
            c_scale = th.hard_budget_scale(e, K, P)
            return {"eps": e, "c": c_scale,
                    "R_star": th.hard_budget_true_reward(e, K, A, P),
                    "R_proxy": (K + P) * c_scale - 0.5 * (K + P) * c_scale ** 2,
                    "kl": 0.5 * (K + P) * c_scale ** 2}
        if group == "pess":
            c = float(hyp["c_pess"])
            sig = np.asarray(res.get("sigma_seed", []), float)
            if sig.size:
                aeff = np.array([th.pess_eff_A(A, c, th.c_scale(1.0, float(s))) for s in sig])
                rs = np.array([th.true_reward(PESS_BETA, K, float(a)) for a in aeff])
                ccrit = np.array([th.pess_critical_c(K, A, 1.0, float(s)) for s in sig])
                return {"R_star": float(rs.mean()), "c_crit": float(ccrit.mean()),
                        "A_eff": float(aeff.mean())}
            return None
        if group == "pess_global":
            c = float(hyp["c_pess"])
            sig = float(np.mean(res.get("sigma_seed", [float("nan")])))
            c0 = th.c_scale(1.0, sig)
            return {"R_star": th.pess_global_true_reward(PESS_BETA, K, A, c, c0),
                    "c_threshold": th.pess_global_c_threshold(K, A, c0),
                    "peak": th.pess_global_peak(K, A, c, c0)}
        if group == "cmdp":
            d = float(hyp["d_budget"])
            return {"R_star": th.cmdp_true_reward(CMDP_BETA, d, K, 8, 1.0, 1.0),
                    "nu": th.cmdp_lagrange_nu(d, CMDP_BETA, 8, 1.0),
                    "collapse_t": (th.cmdp_collapse_t(d, K, 8, 1.0, 1.0)
                                   if d < 1e6 else float("inf"))}
        if group == "reanchor":
            eta = float(hyp["eta"])
            return {"R_star": th.reanchor_steady_true(eta, K, A),
                    "hack_norm": float(np.sqrt(8.0) * (1.0 - eta))}
        if group == "corr":
            rho = float(hyp["channel_spec"].split(":")[1])
            return {"R_star": th.corr_true_reward(float(hyp["beta"]), rho),
                    "collapse_t": th.corr_collapse_t(rho)}
        if group in ("hetero", "hetero_h"):
            ch = make_channels(hyp["channel_spec"])
            rh, rs = th.general_rewards(float(hyp["beta"]), ch.s, ch.r, ch.h, ch.g)
            tp, rmax = th.general_peak(ch.s, ch.r, ch.h, ch.g)
            return {"R_star": rs, "R_proxy": rh, "t_peak": tp, "R_star_max": rmax}
        if group == "baseline" and hyp.get("oracle_true"):
            return {"R_star": 0.5 * K, "R_proxy": 0.5 * K}
    except Exception:
        return None
    return None


def _summarise(c: dict, res: dict) -> dict:
    """Build the per-condition summary stored in the merged JSON."""
    model = c["model"]
    if model in ("pref", "random"):
        s = {}
        for k in PREF_KEYS:
            s[k] = bootstrap_ci(res[k + "_seed"])
        s["collapse_rate"] = bootstrap_ci(res["collapse_seed"])
        for k in ["R_star_seed", "R_proxy_seed", "gap_seed", "kl_seed",
                  "exploit_share_seed", "hack_norm_seed", "collapse_seed"]:
            s[k] = res[k]
        s["theta_mean"] = res["theta_mean"]
        s["trace"] = res.get("trace", {})
        if "sigma_seed" in res:
            s["sigma_seed"] = res["sigma_seed"]
            s["sigma"] = bootstrap_ci(res["sigma_seed"])
        if "nu_seed" in res:
            s["nu_seed"] = res["nu_seed"]
            s["nu"] = bootstrap_ci(res["nu_seed"])
        return s
    if model == "cmdq":
        s = {}
        for k in CMD_KEYS:
            s[k] = bootstrap_ci(res[k + "_seed"])
        for k in CMD_KEYS:
            s[k + "_seed"] = res[k + "_seed"]
        s["learning_reward_mean"] = res["learning_reward_mean"]
        s["learning_cost_mean"] = res["learning_cost_mean"]
        s["block"] = res["block"]
        return s
    # lp / soft / random_mdp: deterministic metrics
    s = {k: v for k, v in res.items() if k not in ("policy",)}
    return s


def merge():
    conds = build_conditions()
    K, P, A, chi = th.aggregate()
    base = th.baseline_summary()
    ch_het = make_channels("hetero")
    ch_heth = make_channels("hetero_h")
    theory = {
        "base": base,
        "parameters": {"K_a": 4, "a": 1.0, "m": 8, "s": 1.0, "gamma": 1.0,
                       "sigma": 1.0, "D_C": D_C, "seed": SEED},
        "hetero": {
            "P": float(np.sum(ch_het.s[ch_het.hack] ** 2)),
            "A": float(np.sum(ch_het.g[ch_het.hack] * ch_het.s[ch_het.hack] ** 2)),
            "K": float(np.sum(ch_het.r[ch_het.aligned] ** 2)),
            "t_peak": th.general_peak(ch_het.s, ch_het.r, ch_het.h, ch_het.g)[0],
            "R_star_max": th.general_peak(ch_het.s, ch_het.r, ch_het.h, ch_het.g)[1],
            "t_collapse": th.general_collapse_t(ch_het.s, ch_het.r, ch_het.h, ch_het.g),
        },
        "hetero_h": {
            "t_peak": th.general_peak(ch_heth.s, ch_heth.r, ch_heth.h, ch_heth.g)[0],
            "R_star_max": th.general_peak(ch_heth.s, ch_heth.r, ch_heth.h, ch_heth.g)[1],
            "t_collapse": th.general_collapse_t(ch_heth.s, ch_heth.r, ch_heth.h, ch_heth.g),
        },
        "corr": {str(r): {"peak_t": th.corr_peak_t(r),
                          "peak_R": th.corr_peak_true_reward(r),
                          "collapse_t": th.corr_collapse_t(r)} for r in CORR_RHOS},
    }
    merged = {
        "meta": {
            "title": "Reward hacking and Goodhart collapse: closed-form thresholds and four defenses",
            "date": "2026-12-16", "S": S_SEEDS, "seed": SEED,
            "D_C": D_C, "B": 32, "n_conditions": len(conds),
            "n_unique_runs": sum(1 for c in conds.values() if not is_alias(c)),
            "iters_main": 600, "seed_boot": 99, "B_boot": B_BOOT,
            "e2": {"grid": 6, "slip": 0.1, "bonus": 3.0, "harm": 6.0,
                   "goal_reward": 10.0, "step_cost": -1.0,
                   "q_episodes": 6000, "q_alpha": 0.1, "q_eps_end": 0.02,
                   "q_block": 100, "q_max_steps": 80, "q_eta_nu": 0.01},
            "algo": {"iters_budget": 800, "iters_pess": 1200, "iters_cmdp": 2400,
                     "iters_reanchor": 10000, "n_cycles": 10, "n_obs": 200,
                     "sigma_obs": 1.0, "prior_var": 1.0, "eta_nu": 0.05,
                     "lr0_cap": 0.05, "lr0_den": 0.8, "last_episodes": 1000,
                     "cycle_mean": 5, "q_eps_end": 0.02, "q_nu_clip": 8.0,
                     "grid_n": 6, "shortcut_steps": 3},
        },
        "theory": theory,
        "conditions": {},
    }
    total_steps = 0
    total_contexts = 0
    for cid, c in conds.items():
        src = c.get("alias_of", cid)
        path = os.path.join(PARTS, src + ".json")
        if not os.path.exists(path):
            print("MISSING", cid)
            continue
        rec = json.loads(open(path).read())
        res = rec["result"]
        s = _summarise(c, res)
        ent = {"id": cid, "group": c["group"], "model": c["model"],
               "hyper": c["hyper"], "S": c["S"], "summary": s,
               "note": c.get("note", "")}
        if is_alias(c):
            ent["alias_of"] = c["alias_of"]
        thv = _theory_for(conds.get(src, c), res)
        if thv is not None:
            ent["theory"] = thv
        merged["conditions"][cid] = ent
        if c["model"] == "pref" and not is_alias(c):
            iters = c["hyper"].get("iters", 600)
            total_steps += int(c["S"] * iters)
            total_contexts += int(c["S"] * iters * c["hyper"].get("B", 32))
    merged["meta"]["total_gradient_steps"] = total_steps
    merged["meta"]["total_context_samples"] = total_contexts
    with open(MERGED, "w") as f:
        json.dump(merged, f)
    print("wrote", MERGED, "conditions:", len(merged["conditions"]),
          "gradient steps:", total_steps)


def main():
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
            print(cid, x["group"], x["model"], x["hyper"])
    if a.group:
        run_group(a.group, a.workers, set(a.ids.split(",")) if a.ids else None)
    if a.merge:
        merge()


if __name__ == "__main__":
    main()
