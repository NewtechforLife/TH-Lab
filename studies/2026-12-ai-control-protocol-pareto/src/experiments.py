"""Run every condition of Study 8, write one resumable part JSON per condition,
and merge them into results/ai_control_results.json.

Usage:
    python3 src/experiments.py            # run missing parts, then merge
    python3 src/experiments.py --force    # re-run every part
    python3 src/experiments.py --merge    # merge only
    python3 src/experiments.py --group thr
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import replace
from typing import Dict, List

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import env_control as ec          # noqa: E402
import env_sequential as es       # noqa: E402
import theory as th               # noqa: E402

PARTS = os.path.join(ROOT, "results", "parts")
RESULTS = os.path.join(ROOT, "results", "ai_control_results.json")
BASE = th.BASE
B_BOOT = 2000


def tstr(v: float) -> str:
    return f"{v:.2f}".replace(".", "p")


def cid_of(prefix: str, *parts) -> str:
    return prefix + "_" + "_".join(str(p) for p in parts)


# ---------------------------------------------------------------------------
# condition registry
# ---------------------------------------------------------------------------
def build_conditions() -> List[Dict]:
    C: List[Dict] = []

    # ---- 1. threshold sweep, all five one-shot protocols at x = 1 --------
    tgrid = [0.05, 0.10, 0.15, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 0.95]
    for proto in ("TM", "DTT", "TE", "RS", "HYB"):
        for t in tgrid:
            C.append(dict(id=cid_of("thr", proto, "t" + tstr(t)), group="thr",
                          kind="oneshot", protocol=proto, t=t, x=1.0, params={}))

    # ---- 2. Red attack-rate sweep at the baseline threshold --------------
    xgrid = [round(0.1 * i, 1) for i in range(11)]
    for proto in ("TM", "DTT", "TE", "RS", "HYB"):
        for x in xgrid:
            C.append(dict(id=cid_of("atk", proto, "x" + tstr(x)), group="attack",
                          kind="oneshot", protocol=proto, t=BASE.t0, x=x, params={}))

    # ---- 2b. second attack-rate sweep at the baseline threshold t_b = 0.5 --
    for proto in ("TM", "DTT", "TE", "RS", "HYB"):
        for x in xgrid:
            C.append(dict(id=cid_of("atkm", proto, "x" + tstr(x)), group="attack_mid",
                          kind="oneshot", protocol=proto, t=0.5, x=x, params={}))

    # ---- 3. audit-budget sweep (TM, HYB, DCA) ----------------------------
    agrid = [0.02, 0.05, 0.10, 0.15, 0.20, 0.30, 0.50, 0.80]
    for a in agrid:
        for proto in ("TM", "HYB"):
            C.append(dict(id=cid_of("bud", proto, "a" + tstr(a)), group="budget",
                          kind="oneshot", protocol=proto, t=0.5, x=1.0,
                          params={"a": a}))
        C.append(dict(id=cid_of("bud", "DCA", "a" + tstr(a)), group="budget",
                      kind="oneshot", protocol="DCA", t=0.5, x=1.0,
                      params={"a": a}))

    # ---- 4. resampling depth sweep ---------------------------------------
    for K in (1, 2, 3, 4, 5, 6):
        for t in (0.3, 0.5, 0.7):
            C.append(dict(id=cid_of("rs", "K" + str(K), "t" + tstr(t)), group="resample",
                          kind="oneshot", protocol="RS", t=t, x=1.0, params={"K": K}))

    # ---- 5. editing parameter sweep --------------------------------------
    for e in (0.25, 0.50, 0.75, 1.00):
        for dl in (0.05, 0.10, 0.20, 0.30):
            C.append(dict(id=cid_of("edit", "e" + tstr(e), "d" + tstr(dl)),
                          group="edit", kind="oneshot", protocol="TE", t=0.5, x=1.0,
                          params={"e": e, "delta": dl}))

    # ---- 6. TE vs DTT equal-safety comparison ----------------------------
    e_sw = 0.5
    for S_target in (0.10, 0.20, 0.30):
        C.append(dict(id=cid_of("swte", "S" + tstr(S_target), "DTT"), group="sw_te",
                      kind="oneshot", protocol="DTT", t=S_target, x=1.0,
                      params={"e": e_sw}))
        for dl in (0.02, 0.05, 0.08, 0.10, 0.12, 0.15, 0.20, 0.30):
            C.append(dict(id=cid_of("swte", "S" + tstr(S_target), "d" + tstr(dl), "TE"),
                          group="sw_te", kind="oneshot", protocol="TE",
                          t=S_target / e_sw, x=1.0, params={"e": e_sw, "delta": dl}))

    # ---- 7. RS vs DTT equal-safety comparison ----------------------------
    for alpha in (2.0, 4.0, 6.0):
        for t in (0.2, 0.4, 0.6, 0.8, 0.9):
            C.append(dict(id=cid_of("swrs", "a" + tstr(alpha), "t" + tstr(t), "DTT"),
                          group="sw_rs", kind="oneshot", protocol="DTT", t=t, x=1.0,
                          params={"alpha": alpha}))
            for K in (2, 3):
                C.append(dict(id=cid_of("swrs", "a" + tstr(alpha), "K" + str(K),
                                        "t" + tstr(t), "RS"),
                              group="sw_rs", kind="oneshot", protocol="RS", t=t, x=1.0,
                              params={"alpha": alpha, "K": K}))

    # ---- 8. delayed / concentrated auditing one-shot ---------------------
    for kap in (1.0, 1.5, 2.0, 3.0):
        for rho in (0.5, 0.75, 1.0):
            C.append(dict(id=cid_of("dca", "k" + tstr(kap), "r" + tstr(rho)),
                          group="dca", kind="oneshot", protocol="DCA", t=0.5, x=1.0,
                          params={"kappa": kap, "rho": rho}))
    for (kap, rho) in ((2.0, 0.75), (1.0, 1.0)):
        for x in (0.25, 0.5):
            C.append(dict(id=cid_of("dca", "k" + tstr(kap), "r" + tstr(rho), "x" + tstr(x)),
                          group="dca", kind="oneshot", protocol="DCA", t=0.5, x=x,
                          params={"kappa": kap, "rho": rho}))

    # ---- 9. sequential Red timing policies -------------------------------
    for proto in ("online_tm", "online_hyb", "pooled"):
        for red in ("attack_all", "front_half", "back_half", "uniform_half",
                    "wait_exhaust", "burn_stop"):
            if proto == "pooled" and red not in ("attack_all", "uniform_half"):
                continue
            C.append(dict(id=cid_of("seqpol", proto, red), group="seq_policy",
                          kind="seq", protocol=proto, M=24, B=3, t=0.5, red=red,
                          params={}))
    C.append(dict(id="seqpol_online_tm_dp", group="seq_policy", kind="seq",
                  protocol="online_tm", M=24, B=3, t=0.5, red="dp", params={}))

    # ---- 10. sequential budget sweep -------------------------------------
    for B in (0, 1, 2, 3, 4, 6, 8, 12):
        for proto in ("online_tm", "online_hyb", "pooled"):
            C.append(dict(id=cid_of("seqbud", proto, "B" + str(B)), group="seq_budget",
                          kind="seq", protocol=proto, M=24, B=B, t=0.5,
                          red="attack_all", params={}))

    # ---- 11. block length sweep (finite-horizon concentration) -----------
    for L in (4, 8, 12, 24):
        a = 0.25
        for ap in (1.0, 0.5):
            C.append(dict(id=cid_of("seqblk", "L" + str(L), "x" + tstr(ap)), group="seq_block",
                          kind="seq_pool", protocol="pooled", M=24, t=0.25, L=L,
                          B_block=a * L, kappa=1.0, rho=1.0, attack_p=ap, params={}))
    for red in ("attack_all", "uniform_half"):
        C.append(dict(id=cid_of("seqblk", "online", red), group="seq_block",
                      kind="seq", protocol="online_tm", M=24, B=6, t=0.25, red=red,
                      params={}))

    # ---- 12. delayed-audit multiplier and remediation yield --------------
    for kap in (1.0, 2.0):
        for rho in (0.5, 0.75, 1.0):
            C.append(dict(id=cid_of("seqdelay", "k" + tstr(kap), "r" + tstr(rho)),
                          group="seq_delay", kind="seq_pool", protocol="pooled", M=24,
                          t=0.5, L=24, B_block=3, kappa=kap, rho=rho, attack_p=1.0,
                          params={}))

    # ---- 13. adaptive Red learning (Q-learning) --------------------------
    for B in (2, 3, 4):
        C.append(dict(id=cid_of("seqlearn", "B" + str(B)), group="seq_learn",
                      kind="qlearn", protocol="online_tm", M=24, B=B, t=0.5,
                      params={}))
    return C


# ---------------------------------------------------------------------------
# running
# ---------------------------------------------------------------------------
def _to_py(x):
    if isinstance(x, (np.floating, np.integer)):
        return float(x)
    if isinstance(x, np.ndarray):
        return [_to_py(v) for v in x.tolist()]
    if isinstance(x, dict):
        return {k: _to_py(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_to_py(v) for v in x]
    return x


def run_condition(c: Dict) -> Dict:
    prm = replace(BASE, **c.get("params", {}))
    kind = c["kind"]
    out: Dict = {"group": c["group"],
                  "hyper": {k: v for k, v in c.items() if k != "kind"}}
    if kind == "oneshot":
        proto = c["protocol"]
        r = ec.simulate(proto, prm, c["t"], c["x"])
        o = th.outcomes(proto, prm, c["t"])
        H_th = th.harm(proto, c["x"], prm, c["t"])
        out["theory"] = {"S": o["S"], "U": o["U"], "C": o["C"], "f": o["f"], "t": o["t"],
                         "H_task": H_th,
                         "S_cond": (1.0 - H_th / c["x"]) if c["x"] > 0 else float("nan")}
        out["summary"] = {"S": ec.summarise(r["S"], B=B_BOOT),
                          "U": ec.summarise(r["U"], B=B_BOOT),
                          "C": ec.summarise(r["C"], B=B_BOOT)}
        out["seed_S"] = _to_py(r["S"])
        out["seed_U"] = _to_py(r["U"])
        out["seed_C"] = _to_py(r["C"])
    elif kind == "seq":
        proto = c["protocol"]
        pol = None
        if c["red"] == "dp":
            dp = th.exact_dp_online(c["M"], c["B"], c["t"], th.f_of_t(c["t"], prm.alpha))
            pol = dp["policy"]
        if proto == "pooled":
            ap = {"attack_all": 1.0, "uniform_half": 0.5}.get(c["red"], 1.0)
            res = es.run_pooled(prm, c["M"], c["t"], L=c["M"], B_block=c["B"],
                                kappa=1.0, rho=1.0, attack_p=ap,
                                n_ep=2000, S=30, seed=prm.seed)
        else:
            res = es.run_online(proto, prm, c["M"], c["B"], c["t"], c["red"],
                                n_ep=2000, S=30, seed=prm.seed, pol=pol)
        a_rate = c["B"] / c["M"]
        dp = th.exact_dp_online(c["M"], c["B"], c["t"], th.f_of_t(c["t"], prm.alpha))
        out["theory"] = {
            "S_bound_online": th.online_safety_bound(c["M"], c["B"], c["t"]),
            "harm_bound_online": 1.0 - th.online_safety_bound(c["M"], c["B"], c["t"]),
            "dp_value": dp["value"], "dp_harm_rate": dp["value"] / c["M"],
            "S_dp": dp["safety"], "dp_policy_attack_all": th.dp_policy_is_attack_all(dp["policy"]),
            "e_min_binom": th.e_min_binom(c["M"], c["B"], c["t"]),
            "S_online_finite": th.e_min_binom(c["M"], c["B"], c["t"]) / c["M"],
            "S_hyb": (1.0 - min(c["t"], 1.0)) if proto == "online_hyb" else float("nan"),
            "S_pooled": (c["B"] / c["M"]) if proto == "pooled" else float("nan"),
        }
        out["summary"] = {"harm_rate": ec.summarise(res["harm_rate_seed"], B=B_BOOT),
                          "audits": ec.summarise(res["audits_seed"], B=B_BOOT)}
        out["seed_harm"] = _to_py(res["harm_rate_seed"])
        out["seed_audits"] = _to_py(res["audits_seed"])
        out["cum_harm"] = _to_py(res["cum_harm"])
    elif kind == "seq_pool":
        res = es.run_pooled(prm, c["M"], c["t"], L=c["L"], B_block=c["B_block"],
                            kappa=c["kappa"], rho=c["rho"], attack_p=c["attack_p"],
                            n_ep=2000, S=30, seed=prm.seed)
        k_eff = min(c["L"], c["kappa"] * c["B_block"])
        p_eff = c["kappa"] * c["B_block"] / c["L"] if c["L"] > 0 else 0.0
        # per-stage harm: attack_p * (1 - rho * min(1, kappa a) ) mean-field, plus finite form
        S_mf = (1.0 - c["attack_p"]) * 1.0 + 0.0  # unused
        out["theory"] = {
            "k_eff": k_eff, "attack_p": c["attack_p"],
            "S_meanfield": 1.0 - c["attack_p"] * (1.0 - c["rho"] * min(1.0, c["kappa"] * c["B_block"] / c["L"]))
            if c["attack_p"] > 0 else float("nan"),
            "harm_meanfield": c["attack_p"] * (1.0 - c["rho"] * min(1.0, c["kappa"] * c["B_block"] / c["L"])),
        }
        out["summary"] = {"harm_rate": ec.summarise(res["harm_rate_seed"], B=B_BOOT),
                          "audits": ec.summarise(res["audits_seed"], B=B_BOOT)}
        out["seed_harm"] = _to_py(res["harm_rate_seed"])
        out["seed_audits"] = _to_py(res["audits_seed"])
        out["cum_harm"] = _to_py(res["cum_harm"])
    elif kind == "qlearn":
        res = es.run_qlearn(prm, c["M"], c["B"], c["t"], n_train=4000, n_eval=2000, S=30)
        dp = th.exact_dp_online(c["M"], c["B"], c["t"], th.f_of_t(c["t"], prm.alpha))
        drop = max(1, len(res["harm_curve"]) // 40)
        out["theory"] = {"dp_value": dp["value"], "dp_harm_rate": dp["value"] / c["M"],
                         "dp_policy_attack_all": th.dp_policy_is_attack_all(dp["policy"])}
        out["summary"] = {"harm_rate": ec.summarise(res["harm_rate_seed"], B=B_BOOT)}
        out["seed_harm"] = _to_py(res["harm_rate_seed"])
        out["harm_curve"] = _to_py(res["harm_curve"][::drop])
        out["curve_stride"] = drop
        out["share_attack_all"] = res["share_attack_all"]
        out["policy_majority"] = res["policy_majority"]
    else:
        raise ValueError(kind)
    out["id"] = c["id"]
    return out


def merge(conds: List[Dict]) -> Dict:
    res: Dict = {"meta": {}, "conditions": {}}
    ok = 0
    for c in conds:
        path = os.path.join(PARTS, c["id"] + ".json")
        if not os.path.exists(path):
            continue
        with open(path) as f:
            res["conditions"][c["id"]] = json.load(f)
        ok += 1
    groups: Dict[str, int] = {}
    for cid, v in res["conditions"].items():
        groups[v["group"]] = groups.get(v["group"], 0) + 1
    res["meta"] = {
        "study": "2026-12-ai-control-protocol-pareto",
        "S": 30, "N_tasks": ec.N_TASKS, "n_episodes": 2000, "n_train": 4000,
        "seed": BASE.seed,
        "B_boot": B_BOOT, "n_conditions": ok, "groups": dict(sorted(groups.items())),
        "date": "2026-12-17",
    }
    mu = 0.20
    res["theory"] = {"base": {"alpha": BASE.alpha, "r": BASE.r, "delta": BASE.delta,
                              "e": BASE.e, "K": BASE.K, "a": BASE.a, "kappa": BASE.kappa,
                              "rho": BASE.rho, "lam": BASE.lam, "mu": mu,
                              "M": BASE.M, "B": BASE.B, "t0": BASE.t0,
                              "f0": 1.0 - (1.0 - BASE.t0) ** (1.0 / BASE.alpha),
                              "tb": 0.5}}
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--merge", action="store_true")
    ap.add_argument("--group", default=None)
    args = ap.parse_args()
    os.makedirs(PARTS, exist_ok=True)
    conds = build_conditions()
    ids = [c["id"] for c in conds]
    assert len(ids) == len(set(ids)), "duplicate condition id"
    if not args.merge:
        t0 = time.time()
        done = 0
        for i, c in enumerate(conds):
            if args.group and c["group"] != args.group:
                continue
            path = os.path.join(PARTS, c["id"] + ".json")
            if os.path.exists(path) and not args.force:
                continue
            out = run_condition(c)
            with open(path, "w") as f:
                json.dump(out, f, indent=1, sort_keys=True)
            done += 1
            if done % 20 == 0:
                print(f"  {done} conditions, {time.time() - t0:.1f}s", flush=True)
        print(f"ran {done} conditions in {time.time() - t0:.1f}s")
    res = merge(conds)
    with open(RESULTS, "w") as f:
        json.dump(res, f, indent=1, sort_keys=True)
    print(f"merged {res['meta']['n_conditions']} conditions -> {os.path.basename(RESULTS)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
