"""Condition registry, per-condition runner and deterministic merge for Study 12.

Two independent CPU environments:
  * ``env_static`` — grid/golden-section optimizer, Monte-Carlo panel and canary audits;
  * ``env_stream`` — sequential multi-round evaluation stream with a ratchet and learning.

Every condition has one explicit seed (SEED_BASE + index) and one resumable JSON part
file under ``results/parts/``.  The merge is byte-deterministic.

Every part carries a *provenance* record: the SHA-256 of the code that produced it, of
its own condition definition and of the run constants.  ``--merge`` refuses to merge a
part whose provenance does not match the current code, so a stale part (produced before a
horizon or parameter change) cannot be silently merged again -- the defect that the
independent audit found in the first release of this study (C-1, LESSONS L-81).

Usage:
    python3 src/experiments.py                  # run missing conditions
    python3 src/experiments.py --force          # re-run every condition
    python3 src/experiments.py --only panel_J   # one group
    python3 src/experiments.py --merge          # merge parts -> results/judge_results.json
    python3 src/experiments.py --check          # check part provenance only
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from dataclasses import asdict
from typing import Dict, List

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import theory as th              # noqa: E402
import env_static as es          # noqa: E402
import env_stream as ev          # noqa: E402

PARTS = os.path.join(ROOT, "results", "parts")
RESULTS = os.path.join(ROOT, "results", "judge_results.json")
SEED_BASE = 20261218
N_SEEDS = 30
B_BOOT = 2000
N_ITEMS = 4000
P = th.BASE
PS = th.p_star_panel(P)           # captured pass rate at the panel-objective optimum
ACRIT = th.a_crit(P)

# the files whose content decides what a part file means; a change to any of them makes
# every stored part stale, and the hash below is what the merge compares
CODE_FILES = ("theory.py", "env_static.py", "env_stream.py", "experiments.py")


def code_hashes() -> Dict[str, str]:
    out = {}
    for fn in CODE_FILES:
        with open(os.path.join(HERE, fn), "rb") as fh:
            out[fn] = hashlib.sha256(fh.read()).hexdigest()
    return out


def code_sha256() -> str:
    """One hash over every source file that can change a stored number."""
    blob = json.dumps(code_hashes(), sort_keys=True).encode()
    return hashlib.sha256(blob).hexdigest()


def run_constants() -> Dict:
    return {"N_SEEDS": N_SEEDS, "B_BOOT": B_BOOT, "N_ITEMS": N_ITEMS,
            "SEED_BASE": SEED_BASE, "T_ROUNDS": ev.T_ROUNDS,
            "ITEMS_PER_ROUND": ev.ITEMS_PER_ROUND, "LATE": ev.LATE}


def condition_sha256(c: Dict) -> str:
    blob = json.dumps({"hyper": _jsonable(c["hyper"]), "theory": _jsonable(c["theory"]),
                       "seed": c["seed"], "n_seeds": N_SEEDS,
                       "constants": run_constants()}, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()


def provenance(c: Dict) -> Dict:
    return {"code_sha256": code_sha256(), "code_files": code_hashes(),
            "condition_sha256": condition_sha256(c), "constants": run_constants()}


def provenance_problems() -> List[str]:
    """Every stored part whose provenance does not match the current code or registry."""
    probs: List[str] = []
    try:
        conds = build_conditions()
    except Exception as exc:                                   # noqa: BLE001
        return ["condition registry failed: %r" % exc]
    ids = {c["id"] for c in conds}
    if not os.path.isdir(PARTS):
        return ["results/parts missing"]
    for fn in sorted(os.listdir(PARTS)):
        if not fn.endswith(".json"):
            continue
        cid = fn[:-5]
        if cid not in ids:
            probs.append("stale part not in the registry: %s" % cid)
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
    return probs


def _jsonable(o):
    """Params -> plain dict so a part file is valid JSON (and merge stays deterministic)."""
    if isinstance(o, th.Params):
        d = asdict(o)
        d["__params__"] = True
        return d
    if isinstance(o, dict):
        return {k: _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    return o


def _bootstrap(seed_arrays: Dict[str, List[float]], B: int = B_BOOT,
               boot_seed: int = 7) -> Dict:
    """Percentile bootstrap CI (2.5/97.5) for the mean of every metric."""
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


def _regime(P: th.Params) -> int:
    """0 = capture-free corner, 1 = full-effort corner, 2 = interior (Proposition 1).

    Refers to the panel-objective optimum, i.e. the effort the graded model actually
    chooses when a panel grades it.
    """
    a = th.a_star_panel(P)
    if a <= 1e-12:
        return 0
    if a >= 1.0 - 1e-12:
        return 1
    return 2


def build_conditions() -> List[Dict]:
    conds: List[Dict] = []
    sizes_default = [P.J]

    def add(cid: str, group: str, env: str, hyper: Dict, theory: Dict) -> None:
        h = dict(hyper)
        if "params" in h:
            h["params"].check()
        conds.append({"id": cid, "group": group, "env": env, "hyper": h, "theory": theory})

    # ---------------------------------------------------------------- capture
    # k = 1.56 sits inside the counterexample interval (1.5546, 1.65) of Proposition 3: the
    # panel objective has a corner maximum at a = 0 and an interior one near a = 0.109, and
    # the panel optimum (0) is *below* the one-judge optimum (0.0187) because
    # Lambda(p(a*)) < 1 there.  The cell is part of the registry so the reversal is visible
    # in the table instead of being argued from a grid that skips the interval.
    for i, k in enumerate((0.05, 0.15, 0.35, 0.60, 1.00, 1.56, 1.65, 2.50)):
        Pv = P.with_(k=k)
        Pv.check()
        locs = th.panel_local_maxima(Pv, n=2001)
        add("cap_k_%02d" % i, "cap_k", "static", {"task": "capture", "params": Pv},
            {"a_star": th.a_star(Pv), "p_star": th.p_star(Pv),
             "a_star_panel": th.a_star_panel(Pv), "p_star_panel": th.p_star_panel(Pv),
             "regime": _regime(Pv), "threshold": th.capture_threshold(Pv), "k": k,
             "gain_at_half": th.panel_gain(0.5, Pv.J, Pv.rho),
             "lambda_at_pstar": th.panel_gain(th.p_star(Pv), Pv.J, Pv.rho),
             "n_local_maxima": len(locs),
             "local_maxima": [[round(x, 6), y] for x, y in locs],
             "corner_gap": max(y for _x, y in locs) - th.payoff_panel(0.0, Pv)})
    for i, kappa in enumerate((0.5, 1.0, 2.0, 6.0)):
        Pv = P.with_(kappa=kappa)
        Pv.check()
        add("cap_kap_%02d" % i, "cap_kappa", "static",
            {"task": "capture", "params": Pv},
            {"a_star": th.a_star(Pv), "p_star": th.p_star(Pv),
             "a_star_panel": th.a_star_panel(Pv), "p_star_panel": th.p_star_panel(Pv),
             "regime": _regime(Pv), "threshold": th.capture_threshold(Pv), "kappa": kappa,
             "gain_at_half": th.panel_gain(0.5, Pv.J, Pv.rho)})

    # ------------------------------------------------------------------ panel
    for r_i, rho in enumerate((0.15, 0.45, 0.75)):
        for j_i, J in enumerate((1, 3, 5, 7, 9, 15, 31)):
            add("panel_J_%d_%02d" % (r_i, j_i), "panel_J", "static",
                {"task": "panel", "p": 0.30, "J": J, "rho": rho, "sizes": [J]},
                {"exact": th.panel_pass(J, 0.30, rho), "floor": th.correlated_floor(0.30, rho),
                 "eff": th.eff_judges(J, rho), "J": J, "rho": rho})
            add("panel_amp_%d_%02d" % (r_i, j_i), "panel_amp", "static",
                {"task": "panel", "p": PS, "J": J, "rho": rho, "sizes": [J]},
                {"exact": th.panel_pass(J, PS, rho),
                 "floor": th.correlated_floor(PS, rho), "J": J, "rho": rho})

    p_grid = (0.05, 0.15, 0.25, 0.35, 0.45, 0.50, 0.55, 0.65, 0.75, 0.85, 0.95)
    for i, p in enumerate(p_grid):
        assert 0.0 < p < 1.0
        add("panel_p_%02d" % i, "panel_p", "static",
            {"task": "panel", "p": p, "J": 5, "rho": P.rho, "sizes": [5]},
            {"exact": th.panel_pass(5, p, P.rho), "single": p,
             "step1": th.step_delta(1, p), "step2": th.step_delta(2, p), "p": p})

    # ------------------------------------------------------------- block panel
    compositions = [(5,), (3, 2), (2, 2, 1), (2, 1, 1, 1)]
    for c_i, comp in enumerate(compositions):
        assert sum(comp) == P.J
        # Design rule of Proposition 5: *below the knife edge* no family may hold a majority
        # on its own.  (3,2) is kept as the violating counterexample; the compliant panels
        # are asserted here so a future edit cannot silently drop the rule.  The rule is
        # asserted only for p < 1/2 because above it the ordering reverses -- that is what
        # the p = 0.606 row of the table is for.
        majority_fam = max(comp) >= P.J // 2 + 1
        if comp in ((2, 2, 1), (2, 1, 1, 1)):
            assert not majority_fam, comp
        # p = 0.606 is the captured pass rate p(a*_J): the reversal row (Proposition 5).
        for p_i, p in enumerate((0.20, 0.30, 0.45, PS)):
            add("block_%d_%d" % (c_i, p_i), "block", "static",
                {"task": "block", "p": p, "J": P.J, "rho_w": P.rho, "rho_x": P.rho_x,
                 "sizes": list(comp)},
                {"exact": th.block_pass(list(comp), p, P.rho, P.rho_x),
                 "equicorr": th.panel_pass(P.J, p, th.rho_bar(list(comp), P.rho, P.rho_x)),
                 "rho_bar": th.rho_bar(list(comp), P.rho, P.rho_x),
                 "sizes": list(comp), "p": p, "majority_family": majority_fam,
                 "above_edge": bool(p > 0.5)})

    # ----------------------------------------------------------------- canary
    for n_i, n_can in enumerate((5, 10, 20, 40, 80, 163)):
        fa = th.false_alarm_power(n_can, P.tau_d, P)
        # an audit may not fire on a clean judge: the declared batch sizes must hold 5%, and
        # the small n = 5 cell is kept only as the violating counterexample
        if n_can >= 10:
            assert fa <= 0.05 + 1e-12, (n_can, fa)
        for p_i, p in enumerate((0.30, 0.45, 0.55, 0.70)):
            assert p < 1.0
            add("canary_%d_%d" % (n_i, p_i), "canary", "static",
                {"task": "canary", "p": p, "n_can": n_can, "tau": P.tau_d},
                {"power": th.detection_power(n_can, p, P.tau_d),
                 "n_can": n_can, "p": p, "false_alarm": fa, "fa_ok": fa <= 0.05})

    # ---------------------------------------------------------------- defense
    for p_i, p in enumerate((PS, 0.30)):
        configs = [
            ("none", {}), ("blind", {}), ("hetero", {"sizes": (2, 2, 1)}),
            ("canary", {}), ("rotation", {"share_rot": 0.25}),
            ("rotation", {"share_rot": 0.50}), ("rotation", {"share_rot": 1.00}),
            ("audit", {"share_x": th.audit_share_optimal(th.panel_pass(P.J, p, P.rho), P)}),
            ("audit", {"share_x": 0.25}), ("blind_canary", {}),
        ]
        for d_i, (kind, kw) in enumerate(configs):
            if kind == "audit":
                x = kw["share_x"]
                assert 0.0 <= x < 1.0, (kind, x)
            obj, pa, pg = th.defense_objective(kind, P, p=p, **kw)
            add("def_%d_%02d" % (p_i, d_i), "defense", "static",
                {"task": "defense", "p": p, "kind": kind, "kw": dict(kw)},
                {"pass_bad": pa, "pass_good": pg, "cost_obj": obj,
                 "cost_only": th.defense_cost(kind, P, **kw), "kind": kind,
                 "kw": {k: (list(v) if isinstance(v, tuple) else v) for k, v in kw.items()},
                 "p": p})

    # ---------------------------------------------------------- stream (env 2)
    a_fix = 0.35
    T0, ITEMS0 = ev.T_ROUNDS, ev.ITEMS_PER_ROUND
    for e_i, eta in enumerate((0.0, 0.05, 0.10, 0.20)):
        Pv = P.with_(eta=eta)
        Pv.check()
        add("stream_eta_%02d" % e_i, "stream_eta", "stream",
            {"params": Pv, "policy": "fixed", "a": a_fix, "T": T0, "items": ITEMS0},
            {"b_star": th.b_steady(a_fix, eta, Pv.nu),
             "p_ss": th.p_capture(a_fix + th.b_steady(a_fix, eta, Pv.nu), 0.0, Pv),
             "p_ss_panel": th.panel_pass(Pv.J, th.p_capture(
                 a_fix + th.b_steady(a_fix, eta, Pv.nu), 0.0, Pv), Pv.rho),
             "p_ss_ratchet": th.panel_pass(Pv.J, th.p_capture(
                 a_fix + th.b_steady(a_fix, eta, Pv.nu), 0.0, Pv), Pv.rho),
             "a": a_fix, "eta": eta, "T": T0})
    for n_i, nu in enumerate((0.05, 0.10, 0.20, 0.40)):
        Pv = P.with_(nu=nu)
        Pv.check()
        add("stream_nu_%02d" % n_i, "stream_nu", "stream",
            {"params": Pv, "policy": "fixed", "a": a_fix, "T": T0, "items": ITEMS0},
            {"b_star": th.b_steady(a_fix, Pv.eta, nu),
             "p_ss": th.p_capture(a_fix + th.b_steady(a_fix, Pv.eta, nu), 0.0, Pv),
             "p_ss_panel": th.panel_pass(Pv.J, th.p_capture(
                 a_fix + th.b_steady(a_fix, Pv.eta, nu), 0.0, Pv), Pv.rho),
             "a": a_fix, "nu": nu, "T": T0})
    for e_i, eta in enumerate((0.0, 0.05, 0.20)):
        Pv = P.with_(eta=eta)
        Pv.check()
        add("stream_learn_%02d" % e_i, "stream_learn", "stream",
            {"params": Pv, "policy": "learn", "a": 0.5, "T": T0, "items": ITEMS0},
            {"a_star_ratchet": th.a_star_ratchet_panel(Pv), "a_star": th.a_star(Pv),
             "a_judge_ratchet": th.a_star_ratchet(Pv),
             "p_ss_star": th.p_capture(th.ratchet_level(th.a_star_ratchet_panel(Pv), Pv), 0.0, Pv),
             "p_ss_star_panel": th.panel_pass(Pv.J, th.p_capture(
                 th.ratchet_level(th.a_star_ratchet_panel(Pv), Pv), 0.0, Pv), Pv.rho),
             "eta": eta, "T": T0})
    # Sensitivity of the learner to its own step size and exploration: if the effort moves
    # towards the best response at the leniency actually reached, the first run failed to
    # converge; if it stays put, the learner sits at a different fixed point (M-4).
    for s_i, (eta, alpha, eps, T) in enumerate(((0.20, 0.10, 0.10, 2000),
                                               (0.00, 0.10, 0.10, 2000))):
        Pv = P.with_(eta=eta)
        Pv.check()
        add("stream_learn_sens_%02d" % s_i, "stream_learn_sens", "stream",
            {"params": Pv, "policy": "learn", "a": 0.5, "alpha": alpha, "eps": eps,
             "n_arms": 21, "T": T, "items": ITEMS0},
            {"a_star_ratchet": th.a_star_ratchet_panel(Pv), "a_star": th.a_star(Pv),
             "a_judge_ratchet": th.a_star_ratchet(Pv), "eta": eta, "alpha": alpha,
             "eps": eps, "T": T})
    for c_i, (canary, a) in enumerate(((True, 0.35), (False, 0.35),
                                       (True, 0.25), (False, 0.25))):
        bf = th.ratchet_fixed_point(a, P) if canary else th.b_steady(a, P.eta, P.nu)
        add("stream_can_%02d" % c_i, "stream_canary", "stream",
            {"params": P, "policy": "fixed", "a": a, "canary": canary, "T": T0,
             "items": ITEMS0},
            {"b_star": bf, "p_ss": th.p_capture(a + bf, 0.0, P), "a": a,
             "p_ss_panel": th.panel_pass(P.J, th.p_capture(a + bf, 0.0, P), P.rho),
             "canary": canary, "b_free": th.b_steady(a, P.eta, P.nu), "T": T0})
    for d_i, (kind, kw) in enumerate((("none", {}), ("rotation", {"share_rot": 1.0}),
                                      ("blind", {}), ("canary", {"canary": True}))):
        hyp = {"params": P, "policy": "learn", "a": 0.5, "defense": kind, "T": T0,
               "items": ITEMS0}
        if kind == "canary":
            hyp["canary"] = True
        if kind == "rotation":
            hyp["share_rot"] = 1.0
        add("stream_def_%02d" % d_i, "stream_defense", "stream", hyp,
            {"kind": kind, "a_star_ratchet": th.a_star_ratchet_panel(P),
             "p_ss_star": th.p_capture(th.ratchet_level(th.a_star_ratchet(P), P), 0.0, P),
             "p_ss_star_panel": th.panel_pass(P.J, th.p_capture(
                 th.ratchet_level(th.a_star_ratchet(P), P), 0.0, P), P.rho), "T": T0})

    for idx, c in enumerate(conds):
        c["seed"] = SEED_BASE + idx
    return conds


# ------------------------------------------------------------------ execution
def _run_condition(c: Dict) -> Dict:
    h = c["hyper"]
    if c["env"] == "static":
        task = h["task"]
        if task == "capture":
            Pv = h["params"]
            rows = [es.capture_episode(c["seed"] + 101 * s, Pv, N_ITEMS) for s in range(N_SEEDS)]
            return _bootstrap({k: [r[k] for r in rows] for k in rows[0]})
        if task == "panel":
            sizes = h["sizes"]
            vals = [es.panel_pass_mc(c["seed"] + 101 * s, N_ITEMS, h["p"], sizes,
                                     h["rho"], P.rho_x) for s in range(N_SEEDS)]
            return _bootstrap({"pass": vals})
        if task == "block":
            sizes = h["sizes"]
            vals = [es.panel_pass_mc(c["seed"] + 101 * s, N_ITEMS, h["p"], sizes,
                                     h["rho_w"], h["rho_x"]) for s in range(N_SEEDS)]
            return _bootstrap({"pass": vals})
        if task == "canary":
            vals = [es.canary_flag_rate(c["seed"] + 101 * s, h["n_can"], h["p"], h["tau"],
                                        batches=2000) for s in range(N_SEEDS)]
            return _bootstrap({"flag": vals})
        if task == "defense":
            rows = [es.defense_episode(c["seed"] + 101 * s, P, h["p"], h["kind"], h["kw"],
                                       N_ITEMS) for s in range(N_SEEDS)]
            out = _bootstrap({"pass": [r["pass_meas"] for r in rows],
                              "pass_good": [r["pass_good_meas"] for r in rows]})
            return out
        raise KeyError(task)
    raw = ev.simulate(h, N_SEEDS, c["seed"])
    keep = {k: v for k, v in raw.items() if isinstance(v, list) and len(v) == N_SEEDS}
    out = _bootstrap(keep)
    for k in ("traj_mean", "traj_b_mean", "traj_a_mean"):
        out[k] = [round(x, 6) for x in raw[k]]
    return out


def run(force: bool = False, only: str | None = None) -> None:
    os.makedirs(PARTS, exist_ok=True)
    conds = build_conditions()
    ids = {c["id"] for c in conds}
    if force and not only:
        # remove parts that no longer belong to any registry condition, so a renamed grid
        # point cannot leave an orphan part behind that a later merge might pick up
        for fn in sorted(os.listdir(PARTS)):
            if fn.endswith(".json") and fn[:-5] not in ids:
                os.remove(os.path.join(PARTS, fn))
                print("  removed stale part %s" % fn)
    n_done = 0
    for c in conds:
        if only and c["group"] != only:
            continue
        path = os.path.join(PARTS, c["id"] + ".json")
        if os.path.exists(path) and not force:
            continue
        rec = _run_condition(c)
        part = {"id": c["id"], "group": c["group"], "env": c["env"],
                "hyper": _jsonable(c["hyper"]), "theory": _jsonable(c["theory"]),
                "seed": c["seed"], "n_seeds": N_SEEDS, "meas": _jsonable(rec),
                "provenance": provenance(c)}
        tmp = path + ".tmp"
        with open(tmp, "w") as fh:
            json.dump(part, fh, sort_keys=True)
        os.replace(tmp, path)       # a crash can never leave a truncated part that looks done
        n_done += 1
        print("  ran %s" % c["id"])
    print("ran %d conditions" % n_done)


def merge() -> None:
    conds = build_conditions()
    probs = provenance_problems()
    if probs:
        raise SystemExit("refusing to merge: %d part provenance problem(s)\n  %s" %
                         (len(probs), "\n  ".join(probs[:20])))
    out = {"meta": {"n_conditions": len(conds), "seeds": N_SEEDS, "B_boot": B_BOOT,
                    "seed_base": SEED_BASE, "code_sha256": code_sha256(),
                    "code_files": code_hashes(), "constants": run_constants(),
                    "environments": ["env_static (optimizer + Monte-Carlo panel)",
                                     "env_stream (adaptive multi-round stream)"]},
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
          (len(out["conditions"]), os.path.basename(RESULTS), h[:16]))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--only", default=None)
    ap.add_argument("--merge", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        probs = provenance_problems()
        print("part provenance: %s (%d problem(s))" % ("PASS" if not probs else "FAIL",
                                                       len(probs)))
        for p in probs[:40]:
            print("  " + p)
        return 0 if not probs else 1
    if a.merge:
        merge()
    else:
        run(force=a.force, only=a.only)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
