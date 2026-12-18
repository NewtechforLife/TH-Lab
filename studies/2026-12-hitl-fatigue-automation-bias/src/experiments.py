"""Condition registry, per-condition runner and deterministic merge for Study 11.

Two independent CPU environments:
  * env_vigilance.simulate   — continuous-time vigilance / bias / fatigue ODE
  * env_stream.simulate      — discrete-event multi-task escalation stream

Every condition has one explicit seed (SEED_BASE + index) and one resumable JSON
part file under results/parts/.  Merge is byte-deterministic.

Usage:
    python3 src/experiments.py                 # run missing conditions
    python3 src/experiments.py --force         # re-run every condition
    python3 src/experiments.py --only fold     # one group
    python3 src/experiments.py --merge         # merge parts -> results/hitl_results.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import theory as th            # noqa: E402
import env_vigilance as ev     # noqa: E402
import env_stream as es        # noqa: E402

PARTS = os.path.join(ROOT, "results", "parts")
RESULTS = os.path.join(ROOT, "results", "hitl_results.json")
SEED_BASE = 20261218
N_SEEDS = 30
B_BOOT = 2000

P = th.BASE
F0 = P.f
Q0 = th.roc_q(F0, P)
LAM0 = th.alert_rate(F0, P)
PREC0 = th.precision(F0, P)
LC0 = th.lam_crit(PREC0, P)
LSTAR0 = th.lam_star(PREC0, P)
LSUS0 = th.lam_sustain(PREC0, P)
# ROC-realizability bound at the fixed baseline precision: a stream (lambda, p0) exists on the
# power-law ROC only while its implied sensitivity q = lambda p0 / (nu pi) stays at or below one,
# i.e. lambda <= nu pi / p0.  Beyond it the missed-risk ledger nu pi (1-q) D turns negative, so no
# condition may be run there (LESSONS L-75).
LAM_PHYS = P.nu * P.pi / PREC0
Q_TOL = 1e-9


def _bootstrap(seed_arrays: dict, B: int = B_BOOT, boot_seed: int = 7) -> dict:
    """Percentile bootstrap CI (2.5/97.5) for the mean of each metric."""
    rng = np.random.default_rng(boot_seed)
    out = {}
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


def _stream_tier(f: float, sigma: float) -> float:
    """Upper cut-off u of the uncertain band [1/f, 1/u) that gives share sigma."""
    q = f ** P.alpha
    lam = P.nu * (P.pi * q + (1.0 - P.pi) * f)
    lo, hi = 1e-12, f * (1.0 - 1e-12)
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        share = P.nu * (P.pi * (q - mid ** P.alpha) + (1.0 - P.pi) * (f - mid)) / lam
        if share > sigma:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def build_conditions() -> list[dict]:
    conds: list[dict] = []

    def add(cid, group, env, hyper, theory_pred):
        # a condition may not leave the region where its own (lambda, p) pair is realizable on
        # the ROC: q = lambda p / (nu pi) <= 1 (LESSONS L-75)
        if env == "vigilance":
            lam_c = hyper.get("lam", hyper.get("lam_peak"))
            q_c = th.q_from_lp(lam_c, hyper["prec"], P)
            assert q_c <= 1.0 + Q_TOL, (cid, lam_c, q_c)
        conds.append({"id": cid, "group": group, "env": env, "hyper": hyper,
                      "theory": theory_pred})

    # ------------------------------------------------------------------ env 1
    # alert-rate sweep at fixed precision p0, kept inside the ROC-realizable region
    # lambda <= nu pi / p0 = 55.80/h (q <= 1); the values above 1.30 lambda_c would imply q > 1
    lam_grid = [round(r * LC0, 3) for r in (0.20, 0.35, 0.50, 0.65, 0.80, 0.90,
                                            1.00, 1.06, 1.12, 1.18, 1.24, 1.30)]
    for i, lam in enumerate(lam_grid):
        eng = 1.0 if lam < LC0 else 0.0
        xt = th.x_tipping(lam, PREC0, P)
        add(f"fold_hi_{i:02d}", "fold", "vigilance",
            {"lam": lam, "prec": PREC0, "x0": 0.95, "b": 0.0, "horizon": 40.0},
            {"x_star": eng, "lam_c": LC0, "x_tip": xt, "q": th.q_from_lp(lam, PREC0, P),
             "x_pred": 1.0 if (lam < LC0 and 0.95 > xt) else 0.0})
        add(f"fold_lo_{i:02d}", "fold_lo", "vigilance",
            {"lam": lam, "prec": PREC0, "x0": 0.05, "b": 0.0, "horizon": 40.0},
            {"x_star": 0.0, "lam_c": LC0, "q": th.q_from_lp(lam, PREC0, P), "x_pred": 0.0})

    for i, lam in enumerate([20.0, 30.0, 38.0]):
        xt = th.x_tipping(lam, PREC0, P)
        add(f"tip_hi_{i:02d}", "tip", "vigilance",
            {"lam": lam, "prec": PREC0, "x0": min(0.999, xt + 0.05), "b": 0.0, "horizon": 40.0},
            {"x_star": 1.0 if lam < LC0 else 0.0, "x_tip": xt})
        add(f"tip_lo_{i:02d}", "tip", "vigilance",
            {"lam": lam, "prec": PREC0, "x0": max(0.001, xt - 0.05), "b": 0.0, "horizon": 40.0},
            {"x_star": 0.0, "x_tip": xt})

    f_grid = [0.05, 0.10, 0.15, 0.20, 0.30, 0.50, 0.55, 0.65, 0.80]
    for i, f in enumerate(f_grid):
        lam = th.alert_rate(f, P)
        prec = th.precision(f, P)
        lc = th.lam_crit(prec, P)
        eng = 1.0 if lam < lc else 0.0
        xt = th.x_tipping(lam, prec, P)
        add(f"roc_{i:02d}", "roc", "vigilance",
            {"lam": lam, "prec": prec, "x0": 0.95, "b": 0.0, "horizon": 40.0, "f": f},
            {"x_star": eng, "lam_c": lc, "lam": lam, "prec": prec, "x_tip": xt,
             "x_pred": 1.0 if (eng and 0.95 > xt) else 0.0})

    bias_grid = [0.1, 0.25, 0.4]
    for j, b in enumerate(bias_grid):
        lcb = th.lam_crit_bias(PREC0, P, b)
        lam_b = [round(r * lcb, 3) for r in (0.25, 0.45, 0.65, 0.85, 1.15, 1.40)]
        for i, lam in enumerate(lam_b):
            eng = 1.0 if (lam < lcb) else 0.0
            xt = th.x_tipping(lam, PREC0, P, b=b)
            add(f"bias_{j}_{i:02d}", "bias", "vigilance",
                {"lam": lam, "prec": PREC0, "x0": 0.95, "b": b, "horizon": 40.0},
                {"x_star": eng, "lam_c_b": lcb, "b": b, "x_tip": xt,
                 "x_pred": 1.0 if (eng and 0.95 > xt) else 0.0})

    for i, lam in enumerate([10.0, 20.0, 30.0, 38.0]):
        eng = 1.0 if lam < LC0 else 0.0
        add(f"bdyn_{i:02d}", "bdyn", "vigilance",
            {"lam": lam, "prec": PREC0, "x0": 0.95, "bias_dyn": True, "b0": 0.05,
             "horizon": 40.0},
            {"x_star": eng, "b_star": 0.0 if eng else 1.0, "lam_c": LC0})
    for i, lam in enumerate([10.0, 30.0]):
        add(f"bdark_{i:02d}", "bdark", "vigilance",
            {"lam": lam, "prec": PREC0, "x0": 0.05, "bias_dyn": True, "b0": 0.95,
             "horizon": 40.0},
            {"x_star": 0.0, "b_star": 1.0})

    fat_grid = [round(r * LSUS0, 3) for r in (0.55, 0.75, 0.90, 0.96, 1.06, 1.15, 1.30, 1.50)]
    for i, lam in enumerate(fat_grid):
        eng = lam < LSUS0 and 0.95 > th.x_tipping(lam, PREC0, P)
        xstar = th.attention_ceiling(lam, P) if eng else 0.0
        add(f"fatigue_{i:02d}", "fatigue", "vigilance",
            {"lam": lam, "prec": PREC0, "x0": 0.95, "b": 0.0, "fatigue": True,
             "horizon": 40.0},
            {"x_star": xstar, "lam_sus": LSUS0, "engaged": 1.0 if eng else 0.0,
             "x_pred": xstar})

    lam_cool = 40.0
    rstar = th.cooldown_rest(lam_cool, PREC0, P)
    for i, r in enumerate([0.0, 0.25, 0.45, 0.60, 0.80, 0.88, 0.94, 0.98]):
        eng = r > rstar
        # under a rest fraction r the ceiling is 1 - alpha_f lam (1-r) / rho_f
        xcap = th.attention_ceiling(lam_cool * (1.0 - r), P)
        xstar = xcap if (eng and xcap > th.x_tipping(lam_cool, PREC0, P)) else 0.0
        add(f"cool_{i:02d}", "cool", "vigilance",
            {"lam": lam_cool, "prec": PREC0, "x0": 0.95, "b": 0.0, "fatigue": True,
             "cooldown_r": r, "horizon": 40.0},
            {"x_star": xstar, "r_star": rstar, "engaged": 1.0 if eng else 0.0, "r": r,
             "x_pred": xstar})

    add("ramp_updown", "ramp", "vigilance",
        {"lam_start": 20.0, "lam_peak": 55.0, "prec": PREC0, "x0": 0.95, "b": 0.0,
         "t_up": 80.0, "t_down": 20.0, "bias_dyn": False},
        {"lam_c": LC0})
    add("ramp_bias", "ramp", "vigilance",
        {"lam_start": 20.0, "lam_peak": 55.0, "prec": PREC0, "x0": 0.95, "b0": 0.05,
         "t_up": 80.0, "t_down": 20.0, "bias_dyn": True},
        {"lam_c": LC0})

    # ------------------------------------------------------------------ env 2
    f_stream = [0.05, 0.10, 0.15, 0.20, 0.30, 0.50, 0.55, 0.65, 0.80]
    for i, f in enumerate(f_stream):
        lam = th.alert_rate(f, P)
        prec = th.precision(f, P)
        q = th.roc_q(f, P)
        lc = th.lam_crit(prec, P)
        eng = 1.0 if lam < lc else 0.0
        xt = th.x_tipping(lam, prec, P)
        xp = 1.0 if (eng and 0.95 > xt) else 0.0
        add(f"q_all_{i:02d}", "q_all", "stream",
            {"policy": "all", "f": f, "horizon": 40.0, "eta": 0.5},
            {"x_star": eng, "x_pred": xp, "lam_c": lc, "lam": lam, "prec": prec,
             "x_tip": xt,
             "cost_rate": th.cost_rate(xp, lam, prec, P, q=q),
             "accuracy": th.accuracy(xp, lam, prec, P, q=q),
             "safety": th.safety(xp, lam, prec, P, q=q)})

    # selective escalation at f = 0.8 (collapsed under escalate-all)
    f_sel = 0.80
    lam_s = th.alert_rate(f_sel, P)
    prec_s = th.precision(f_sel, P)
    q_s = th.roc_q(f_sel, P)
    for i, sig in enumerate([0.10, 0.25, 0.40, 0.55, 0.70, 0.85]):
        u = _stream_tier(f_sel, sig)
        lam_e, p_l = es._prec_tier(f_sel, u, P)
        lc_l = th.lam_crit(p_l, P)
        eng = 1.0 if lam_e < lc_l else 0.0
        add(f"q_sel_{i:02d}", "q_sel", "stream",
            {"policy": "sel", "f": f_sel, "u": u, "horizon": 40.0, "eta": 0.5},
            {"x_star": eng, "x_pred": eng, "lam_e": lam_e, "p_low": p_l, "sigma": sig,
             "lam_c_low": lc_l,
             "cost_rate": th.escalation_cost_rate(eng, lam_s, prec_s, sig, p_l, P, q=q_s),
             "accuracy": None})

    # alert budget cap at f = 0.8
    for i, bud in enumerate([5.0, 10.0, 15.0, 18.078, 25.0, 35.0, 50.0, 80.0]):
        lam_eff = min(bud, lam_s)
        eng = 1.0 if lam_eff < th.lam_crit(prec_s, P) else 0.0
        add(f"q_cap_{i:02d}", "q_cap", "stream",
            {"policy": "cap", "f": f_sel, "budget": bud, "horizon": 40.0, "eta": 0.5},
            {"x_star": eng, "x_pred": eng, "budget": bud,
             "cost_rate": th.cap_cost_rate(lam_s, prec_s, P, bud, q=q_s)})

    # rotation at f = 0.8
    for k in [1, 2, 3, 4]:
        lam_k = lam_s / k
        eng = 1.0 if lam_k < th.lam_crit(prec_s, P) else 0.0
        cost = (th.missed_rate(f_sel, P) * P.D
                + lam_k * k * th.per_alert_cost(eng, lam_k, prec_s, P))
        add(f"q_rot_{k}", "q_rot", "stream",
            {"policy": "rot", "f": f_sel, "k": k, "horizon": 40.0, "eta": 0.5},
            {"x_star": eng, "x_pred": eng, "k": k, "lam_h": lam_k, "cost_rate": cost})

    # blind audit in the collapsed state at f = 0.8
    for i, a in enumerate([0.0, 0.1, 0.2, 0.3, 0.5]):
        add(f"q_audit_{i:02d}", "q_audit", "stream",
            {"policy": "audit", "f": f_sel, "audit": a, "horizon": 40.0, "eta": 0.5},
            {"x_star": 0.0, "x_pred": 0.0,
             "cost_rate": th.audit_cost_rate(lam_s, prec_s, P, a, 10.0 * P.c, q=q_s),
             "audit": a})

    # blind audit crowd-out in the engaged region at f = 0.36: the audit raises the approver's
    # effective verification cost, so the three audit fractions straddle the engagement window
    # lambda_c(a) and one condition switches the regime (a = 0.30), which the f = 0.30 grid could
    # not show (all three stayed engaged).
    f_eng = 0.36
    lam_e2 = th.alert_rate(f_eng, P)
    prec_e2 = th.precision(f_eng, P)
    q_e2 = th.roc_q(f_eng, P)
    for i, a in enumerate([0.0, 0.25, 0.50]):
        lc_a = th.lam_crit_audit(prec_e2, P, a)
        eng = 1.0 if lam_e2 < lc_a else 0.0
        xt_a = lam_e2 / lc_a if lc_a > 0 else math.inf
        xp = 1.0 if (eng and 0.99 > xt_a) else 0.0
        add(f"q_audit_eng_{i:02d}", "q_audit_eng", "stream",
            {"policy": "audit", "f": f_eng, "audit": a, "horizon": 40.0, "eta": 0.5,
             "x0": 0.99},
            {"x_star": eng, "x_pred": xp, "lam_c_audit": lc_a, "lam": lam_e2,
             "x_tip": xt_a,
             "cost_rate": th.cost_rate(xp, lam_e2, prec_e2, P, q=q_e2,
                                       audit=a, c_audit=10.0 * P.c)})

    # non-baseline parameter cells
    variants = [("D1000", P.with_(D=1000.0)), ("F50", P.with_(F=50.0)),
                ("c6T01", P.with_(c=6.0, T=0.01))]
    for j, (tag, Pv) in enumerate(variants):
        for i, f in enumerate([0.15, 0.60]):
            lam = th.alert_rate(f, Pv)
            prec = th.precision(f, Pv)
            q = th.roc_q(f, Pv)
            lc = th.lam_crit(prec, Pv)
            eng = 1.0 if lam < lc else 0.0
            xt = th.x_tipping(lam, prec, Pv)
            xp = 1.0 if (eng and 0.95 > xt) else 0.0
            add(f"q_param_{j}_{i}", "q_param", "stream",
                {"policy": "all", "f": f, "horizon": 40.0, "eta": 0.5,
                 "params": {"D": Pv.D, "F": Pv.F, "c": Pv.c, "T": Pv.T}},
                {"x_star": eng, "x_pred": xp, "lam_c": lc, "lam": lam, "prec": prec,
                 "cost_rate": th.cost_rate(xp, lam, prec, Pv, q=q)})

    for idx, c in enumerate(conds):
        c["seed"] = SEED_BASE + idx
    return conds


def _apply_param_overrides(hyper: dict) -> dict:
    """The stream environment reads D, F, c, T from theory.Params; the non-baseline
    cells pass them in hyper['params'].  We patch a module-level override."""
    return hyper


# non-baseline cell support: env_stream caches Params() at call time, so we pass
# the variant through a small shim.
_ORIG_PARAMS = es.Params


def _run_condition(c: dict) -> dict:
    h = dict(c["hyper"])
    if "params" in h:
        pv = h["params"]
        # monkey-patch the dataclass defaults for this call only
        class _P(es.Params):
            pass
        es.Params = lambda: _ORIG_PARAMS(**pv)
    try:
        if c["env"] == "vigilance":
            if c["group"] == "ramp":
                raw = ev.simulate_ramp(h, N_SEEDS, c["seed"])
                rec = {"ramp": raw}
                return rec
            raw = ev.simulate(h, N_SEEDS, c["seed"])
        else:
            raw = es.simulate(h, N_SEEDS, c["seed"])
    finally:
        es.Params = _ORIG_PARAMS
    keep = {k: v for k, v in raw.items() if isinstance(v, list) and len(v) == N_SEEDS}
    return _bootstrap(keep)


def run(force: bool = False, only: str | None = None) -> None:
    os.makedirs(PARTS, exist_ok=True)
    conds = build_conditions()
    n_done = 0
    for c in conds:
        if only and c["group"] != only:
            continue
        path = os.path.join(PARTS, c["id"] + ".json")
        if os.path.exists(path) and not force:
            continue
        rec = _run_condition(c)
        part = {"id": c["id"], "group": c["group"], "env": c["env"],
                "hyper": c["hyper"], "theory": c["theory"], "seed": c["seed"],
                "n_seeds": N_SEEDS, "meas": rec}
        with open(path, "w") as fh:
            json.dump(part, fh, sort_keys=True)
        n_done += 1
        print(f"  ran {c['id']}")
    print(f"ran {n_done} conditions")


def merge() -> None:
    conds = build_conditions()
    out = {"meta": {"n_conditions": len(conds), "seeds": N_SEEDS, "B_boot": B_BOOT,
                    "seed_base": SEED_BASE,
                    "environments": ["env_vigilance (continuous-time ODE)",
                                     "env_stream (discrete-event escalation stream)"]},
           "conditions": {}}
    for c in conds:
        path = os.path.join(PARTS, c["id"] + ".json")
        if not os.path.exists(path):
            raise SystemExit(f"missing part {c['id']} — run experiments first")
        with open(path) as fh:
            part = json.load(fh)
        out["conditions"][c["id"]] = part
    text = json.dumps(out, sort_keys=True, indent=1)
    with open(RESULTS, "w") as fh:
        fh.write(text)
    h = hashlib.sha256(text.encode()).hexdigest()
    print(f"merged {len(out['conditions'])} conditions -> {os.path.basename(RESULTS)} "
          f"sha256={h[:16]}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--only", default=None)
    ap.add_argument("--merge", action="store_true")
    a = ap.parse_args()
    if a.merge:
        merge()
    else:
        run(force=a.force, only=a.only)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
