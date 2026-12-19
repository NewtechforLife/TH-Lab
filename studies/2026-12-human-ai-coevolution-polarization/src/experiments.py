"""Condition registry, per-condition runner and deterministic merge for Study 16.

Two independent CPU environments (src/env_meanfield.py and src/env_abm.py) implement the
same mean-field model of human–AI co-evolution:

  * environment A — stochastic mean-field trajectories (scalar camp alignment, noise on
    the mean, 1600 turns per seed);
  * environment B — agent-based two-camp population (800 agents per camp, finite-sample
    camp mean driving the AI, agent-level noise, 700 turns per seed).

Every condition has one explicit seed (SEED_BASE + index) and one resumable JSON part
file under ``results/parts/``.  Every part records the SHA-256 of the code that produced
it, of its condition definition, of the run constants and of the part payload itself
(``part_sha256``; LESSONS L-81, L-99).  ``--merge``, ``--check`` and the number audit
refuse stale or edited parts.

Usage:
    python3 src/experiments.py                 # run missing conditions
    python3 src/experiments.py --force         # re-run every condition
    python3 src/experiments.py --only a_pitch  # one group
    python3 src/experiments.py --merge         # merge parts -> results/hac_results.json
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
import env_abm as ea                # noqa: E402

PARTS = os.path.join(ROOT, "results", "parts")
RESULTS = os.path.join(ROOT, "results", "hac_results.json")
SEED_BASE = 2026121916
N_SEEDS = 30
B_BOOT = 2000

CONSTANTS = {"SIGMA": em.SIGMA, "N_SESS": em.N_SESS, "N_TURNS_A": em.N_TURNS,
             "BURN_A": em.BURN, "WIN_A": em.WIN, "N_AG": ea.N_AG,
             "SIGMA_AG": ea.SIGMA_AG, "N_TURNS_B": ea.N_TURNS_ABM,
             "BURN_B": ea.BURN_ABM, "WIN_B": ea.WIN_ABM}

CODE_FILES = ("theory.py", "env_meanfield.py", "env_abm.py", "experiments.py")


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
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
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
    """Seal the whole part payload (meas, hyper, theory, provenance minus this hash)."""
    clone = json.loads(json.dumps({k: v for k, v in part.items() if k != "part_sha256"}))
    prov = dict(clone.get("provenance") or {})
    prov.pop("part_sha256", None)
    clone["provenance"] = prov
    blob = json.dumps(clone, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(blob.encode()).hexdigest()


def _canonical(obj) -> str:
    return json.dumps(_jsonable(obj), sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)


def part_problems(part: Dict, c: Dict) -> List[str]:
    """Provenance problems of one part against its registry condition (LESSONS L-81,
    L-99).  The hashes are unkeyed SHA-256 digests: they detect accidental or post-hoc
    edits, not an adversary who recomputes every digest after editing a measurement."""
    probs: List[str] = []
    cid = c["id"]
    want = provenance(c)
    got = part.get("provenance") or {}
    if got.get("code_sha256") != want["code_sha256"]:
        probs.append("part %s was produced by different code" % cid)
    elif got.get("condition_sha256") != want["condition_sha256"]:
        probs.append("part %s was produced for a different condition" % cid)
    elif got.get("condition_sha256") != condition_sha256(part):
        probs.append("part %s condition hash does not match its own hyper/theory/seed" % cid)
    elif (part.get("seed") != c["seed"]
          or _canonical(part.get("hyper")) != _canonical(c["hyper"])
          or _canonical(part.get("theory")) != _canonical(c["theory"])):
        probs.append("part %s hyper/theory/seed differ from the condition registry" % cid)
    elif got.get("part_sha256") != part_content_sha256(part):
        probs.append("part %s content hash mismatch (meas/hyper modified after the run)" % cid)
    return probs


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
        probs.extend(part_problems(part, c))
    return probs


def _bootstrap(seed_arrays: Dict[str, List[float]], B: int = B_BOOT,
               boot_seed: int = 7) -> Dict:
    rng = np.random.default_rng(boot_seed)
    out: Dict[str, Dict] = {}
    n = None
    for k, arr in seed_arrays.items():
        if k == "chan":
            continue
        a = np.asarray(arr, dtype=float)
        n = len(a)
        out[k] = {"mean": float(a.mean()), "seed": [float(v) for v in a]}
    if "chan" in seed_arrays:
        ch = np.asarray(seed_arrays["chan"], dtype=float)
        out["chan_mean"] = [float(v) for v in ch.mean(axis=0)]
    idx = rng.integers(0, n, size=(B, n))
    for k in list(out):
        if k == "chan_mean":
            continue
        a = np.asarray(seed_arrays[k], dtype=float)
        means = a[idx].mean(axis=1)
        out[k]["lo"] = float(np.percentile(means, 2.5))
        out[k]["hi"] = float(np.percentile(means, 97.5))
    return out


# ------------------------------------------------------------------ theory targets
def _tgt_station(P: th.Params, amount: Dict) -> Dict:
    d, e, c, b = (float(amount.get(k, 0.0)) for k in ("d", "e", "c", "b"))
    h = float(amount.get("h", 0.0))
    m0 = float(amount.get("m0", 0.02))
    c0, c2 = th.gains(P, d, e, c, b)
    br = th.branches(c0, c2)
    if h == 0.0:
        m_pred = th.predicted_state(c0, c2, m0)
    else:
        m_pred = th.fixed_point_with_field(h, c0, c2, m0=m0)
    out = {"c0": c0, "c2": c2, "m_pred": m_pred,
           "locked_in": bool(br["locked_in"]), "bistable": bool(br["bistable"]),
           "x_hi": float(br["x_hi"]) if br["x_hi"] is not None else 0.0,
           "x_lo": float(br["x_lo"]) if br["x_lo"] is not None else 0.0}
    if "amp_lin" in amount.get("_extra_theory", {}):
        out.update(amount["_extra_theory"])
    return out


def _tgt_shock(P: th.Params, amount: Dict) -> Dict:
    c0, c2 = th.gains(P)
    br = th.branches(c0, c2)
    desc = th.escape_shock(c0, c2)
    shock = float(amount["shock"])
    esc = shock > desc
    return {"c0": c0, "c2": c2, "x_hi": float(br["x_hi"]), "x_lo": float(br["x_lo"]),
            "escape_shock": float(desc), "escaped": bool(esc),
            "m_pred": 0.0 if esc else float(br["x_hi"])}


# ------------------------------------------------------------------ registry
def build_conditions() -> List[Dict]:
    conds: List[Dict] = []
    P0 = th.BASE

    def add(cid: str, group: str, env: str, P: th.Params, amount: Dict,
            theory: Dict) -> None:
        P.check()
        h = {"params": P, "task": amount["task"]}
        for k, v in amount.items():
            if k != "task":
                h[k] = v
        conds.append({"id": cid, "group": group, "env": env, "hyper": h,
                      "theory": theory})

    def station(cid, group, env, P, m0=0.02, d=0.0, e=0.0, c=0.0, b=0.0, h=0.0,
                extra=None, n_turns=None, burn=None, win=None):
        amount = {"task": "station", "m0": m0, "d": d, "e": e, "c": c, "b": b, "h": h}
        if n_turns is not None:
            amount["n_turns"] = n_turns
        if burn is not None:
            amount["burn"] = burn
        if win is not None:
            amount["win"] = win
        if extra:
            amount["_extra_theory"] = extra
        tgt = _tgt_station(P, amount)
        amount.pop("_extra_theory", None)
        add(cid, group, env, P, amount, tgt)

    # ============================================================ environment A — mean field
    # --- a_pitch: supercritical pitchfork sweep (c2 = 0, c0 via beta; c0 = beta + 0.44)
    for i, c0t in enumerate((0.55, 0.65, 0.75, 0.85, 0.92, 0.98, 1.02, 1.06, 1.12,
                             1.20, 1.30)):
        P = P0.with_(beta=c0t - (P0.delta * P0.nu0 - P0.eta), nu2=0.0)
        station("a_pitch_%02d" % i, "a_pitch", "meanfield", P, m0=0.02,
                n_turns=3600, burn=3000, win=600)

    # --- a_sub: subcritical locked-in branch (c2 = 0.72) started at m0 = 0.9
    for i, c0t in enumerate((0.78, 0.82, 0.85, 0.90, 0.92, 0.94, 0.96, 0.98, 1.00,
                             1.03, 1.06)):
        # c0 = beta + delta*nu0 - eta  with nu2 = 1.2 (c2 = 0.72)
        P = P0.with_(beta=c0t - (P0.delta * P0.nu0 - P0.eta))
        station("a_sub_%02d" % i, "a_sub", "meanfield", P, m0=0.9,
                n_turns=2400, burn=1800, win=600)

    # --- a_tricrit: fold boundary in (c0, c2): c2 = mult * fold_c2(c0), m0 = 0.9
    for i, c0t in enumerate((0.80, 0.88, 0.94, 0.97)):
        f2 = th.fold_c2(c0t)
        for j, mult in enumerate((0.70, 0.88, 1.16, 1.35)):
            c2t = mult * f2
            P = P0.with_(beta=c0t - (P0.delta * P0.nu0 - P0.eta), nu2=c2t / P0.delta)
            station("a_tricrit_%d_%d" % (i, j), "a_tricrit", "meanfield", P, m0=0.9,
                    n_turns=2400, burn=1800, win=600)

    # --- a_hyst: same coupling, two initial conditions (bistability / hysteresis)
    for i, c0t in enumerate((0.92, 0.96, 0.99)):
        for j, m0 in enumerate((0.02, 0.9)):
            P = P0.with_(beta=c0t - (P0.delta * P0.nu0 - P0.eta))
            station("a_hyst_%d_%d" % (i, j), "a_hyst", "meanfield", P, m0=m0,
                    n_turns=2400, burn=1800, win=600)

    # --- a_shock: one-off displacement from the locked-in state
    for i, sh in enumerate((0.15, 0.25, 0.32, 0.36, 0.39, 0.40, 0.44, 0.46, 0.50, 0.60)):
        amount = {"task": "shock", "shock": sh, "n_turns": 6000, "burn": 4000,
                  "win": 2000}
        add("a_shock_%02d" % i, "a_shock", "meanfield", P0, amount,
            _tgt_shock(P0, amount))

    # --- a_tip: constant exposure asymmetry h around the tipping field
    h_tip = th.tipping_field(*th.gains(P0))
    for i, h in enumerate((0.002, 0.005, 0.008, 0.0105, 0.015, 0.03)):
        station("a_tip_%02d" % i, "a_tip", "meanfield", P0, m0=0.02, h=h,
                n_turns=2400, burn=1800, win=600)

    # --- a_onset: high-coupling regime (HIGH, c0 = 1.04) — onset thresholds
    PH = th.HIGH
    for i, d in enumerate((0.0, 0.03, 0.06, 0.09, 0.12, 0.20)):
        station("a_onset_d_%02d" % i, "a_onset", "meanfield", PH, m0=0.02, d=d,
                n_turns=8000, burn=6000, win=2000)
    for i, e in enumerate((0.0, 0.04, 0.08, 0.12, 0.16, 0.24)):
        station("a_onset_e_%02d" % i, "a_onset", "meanfield", PH, m0=0.02, e=e,
                n_turns=8000, burn=6000, win=2000)
    for i, c in enumerate((0.0, 0.025, 0.05, 0.08, 0.11, 0.16)):
        station("a_onset_c_%02d" % i, "a_onset", "meanfield", PH, m0=0.02, c=c,
                n_turns=8000, burn=6000, win=2000)
    for i, b in enumerate((0.0, 0.40)):
        station("a_onset_b_%02d" % i, "a_onset", "meanfield", PH, m0=0.02, b=b,
                n_turns=8000, burn=6000, win=2000)

    # --- single intervention sweeps around the lock-in thresholds (baseline, m0 = 0.9)
    sweeps = {"d": (0.0, 0.02, 0.04, 0.08, 0.10, 0.15, 0.25),
              "e": (0.0, 0.04, 0.08, 0.11, 0.17, 0.22, 0.30, 0.45),
              "c": (0.0, 0.03, 0.06, 0.085, 0.14, 0.18, 0.25, 0.35),
              "b": (0.0, 0.05, 0.10, 0.14, 0.21, 0.28, 0.40, 0.55)}
    for lv, vals in sweeps.items():
        for i, v in enumerate(vals):
            station("a_int_%s_%02d" % (lv, i), "a_int_" + lv, "meanfield", P0,
                    m0=0.9, **{lv: v}, n_turns=2400, burn=1800, win=600)

    # --- a_combo: combined interventions, points on both sides of the combined boundary
    need = th.combined_needed_reduction(P0)      # c0_base - c0_sn(c2_base)
    idx = 0
    for e in (0.0, 0.03, 0.06, 0.09, 0.12):
        cstar = (need - P0.chi * e) / P0.beta
        for frac in (-0.02, 0.02):
            c = max(0.0, cstar + frac)
            station("a_combo_ec_%02d" % idx, "a_combo", "meanfield", P0, m0=0.9,
                    e=e, c=c, n_turns=2400, burn=1800, win=600)
            idx += 1
    for d in (0.0, 0.02, 0.04):
        est = th.mix_boundary(P0, {"d": d}, "e")
        for off in (-0.02, 0.02):
            e = min(max(est + off, 0.0), 1.0)
            station("a_combo_de_%02d" % idx, "a_combo", "meanfield", P0, m0=0.9,
                    d=d, e=e, n_turns=2400, burn=1800, win=600)
            idx += 1
    for d in (0.0, 0.02, 0.04):
        bst = th.mix_boundary(P0, {"d": d}, "b")
        for off in (-0.02, 0.02):
            b = min(max(bst + off, 0.0), 1.0)
            station("a_combo_db_%02d" % idx, "a_combo", "meanfield", P0, m0=0.9,
                    d=d, b=b, n_turns=2400, burn=1800, win=600)
            idx += 1
    for c in (0.0, 0.03, 0.06):
        bst = th.mix_boundary(P0, {"c": c}, "b")
        for off in (-0.02, 0.02):
            b = min(max(bst + off, 0.0), 1.0)
            station("a_combo_cb_%02d" % idx, "a_combo", "meanfield", P0, m0=0.9,
                    c=c, b=b, n_turns=2400, burn=1800, win=600)
            idx += 1
    for d, c in ((0.02, 0.02), (0.03, 0.03), (0.04, 0.01), (0.05, 0.0)):
        est = th.mix_boundary(P0, {"d": d, "c": c}, "e")
        for off in (-0.02, 0.02):
            e = min(max(est + off, 0.0), 1.0)
            station("a_combo_dec_%02d" % idx, "a_combo", "meanfield", P0, m0=0.9,
                    d=d, e=e, c=c, n_turns=2400, burn=1800, win=600)
            idx += 1

    # --- a_kkt: budget sweep of the KKT cost-diversity optimum
    for i, B in enumerate((0.05, 0.10, 0.20, 0.30, 0.50, 0.75, 1.00, 1.30)):
        k = th.kkt_mix(B, P0)
        amount = {"task": "kkt", "theta": list(k["theta"]), "budget": B}
        theory = {"D": float(k["diversity"]), "cost": float(k["cost"]),
                  "lam": float(k["lam"]), "theta": [float(v) for v in k["theta"]],
                  "status": k["status"]}
        add("a_kkt_%02d" % i, "a_kkt", "meanfield", P0.with_(budget=B), amount, theory)

    # --- a_bias: bias amplification (susceptibility) at c2 = 0 and small h
    for i, c0t in enumerate((0.30, 0.50, 0.70, 0.80, 0.85, 0.90)):
        P = P0.with_(eta=P0.beta + P0.delta * P0.nu0 - c0t, nu2=0.0)
        h = 0.01
        m_pred = th.fixed_point_with_field(h, c0t, 0.0, m0=0.0)
        extra = {"amp_lin": th.susceptibility(c0t), "amp_exact": m_pred / h,
                 "h": h}
        station("a_bias_%02d" % i, "a_bias", "meanfield", P, m0=0.0, h=h,
                extra=extra, n_turns=3000, burn=2400, win=600)

    # ============================================================ environment B — ABM
    for i, c0t in enumerate((0.60, 0.75, 0.90, 0.98, 1.04, 1.12, 1.25)):
        P = P0.with_(beta=c0t - (P0.delta * P0.nu0 - P0.eta), nu2=0.0)
        station("b_pitch_%02d" % i, "b_pitch", "abm", P, m0=0.02,
                n_turns=900, burn=700, win=200)
    for i, c0t in enumerate((0.78, 0.85, 0.90, 0.94, 0.98, 1.04)):
        P = P0.with_(beta=c0t - (P0.delta * P0.nu0 - P0.eta))
        station("b_sub_%02d" % i, "b_sub", "abm", P, m0=0.9,
                n_turns=900, burn=700, win=200)
    for i, c0t in enumerate((0.92, 0.96)):
        for j, m0 in enumerate((0.02, 0.9)):
            P = P0.with_(beta=c0t - (P0.delta * P0.nu0 - P0.eta))
            station("b_hyst_%d_%d" % (i, j), "b_hyst", "abm", P, m0=m0,
                    n_turns=900, burn=700, win=200)
    # single-lever sweeps in the ABM
    thr = {lv: th.lockin_threshold(P0, lv) for lv in th.LEVERS}
    for lv in ("d", "e", "c", "b"):
        vals = (0.0, 0.6 * thr[lv], 1.35 * thr[lv], min(1.0, 2.2 * thr[lv]))
        for i, v in enumerate(vals):
            station("b_int_%s_%02d" % (lv, i), "b_int_" + lv, "abm", P0, m0=0.9,
                    **{lv: v}, n_turns=900, burn=700, win=200)
    # combined (e, c) in the ABM: two points on each side of the linear boundary
    for i, e in enumerate((0.0, 0.06)):
        cstar = (need - P0.chi * e) / P0.beta
        for j, off in enumerate((-0.02, 0.02)):
            station("b_combo_%d_%d" % (i, j), "b_combo", "abm", P0, m0=0.9,
                    e=e, c=max(0.0, cstar + off), n_turns=900, burn=700, win=200)
    # shock escape in the ABM
    for i, sh in enumerate((0.25, 0.35, 0.50, 0.60)):
        amount = {"task": "shock", "shock": sh, "n_turns": 1600, "burn": 1200,
                  "win": 400}
        add("b_shock_%02d" % i, "b_shock", "abm", P0, amount, _tgt_shock(P0, amount))
    # tipping field in the ABM
    for i, h in enumerate((0.005, 0.008, 0.0105, 0.020)):
        station("b_tip_%02d" % i, "b_tip", "abm", P0, m0=0.02, h=h,
                n_turns=900, burn=700, win=200)
    # onset regime in the ABM (HIGH)
    for i, e in enumerate((0.0, 0.06, 0.14, 0.25)):
        station("b_onset_%02d" % i, "b_onset", "abm", PH, m0=0.02, e=e,
                n_turns=900, burn=700, win=200)

    for idx, c in enumerate(conds):
        c["seed"] = SEED_BASE + idx
    return conds


# ------------------------------------------------------------------ execution
def _run_condition(c: Dict) -> Dict:
    ph = c["hyper"]["params"]
    pd = ph if isinstance(ph, dict) else asdict(ph)
    P = th.Params(**{k: v for k, v in pd.items() if k != "__params__"})
    seed = c["seed"]
    if c["env"] == "meanfield":
        raw = em.condition_measurements(P, c["hyper"], seed, N_SEEDS)
    elif c["env"] == "abm":
        raw = ea.condition_measurements(P, c["hyper"], seed, N_SEEDS)
    else:
        raise KeyError(c["env"])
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
    for g, cs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        i = int(np.argmin(loads))
        chunks[i].extend(cs)
        loads[i] += len(cs) * (1.0 if cs[0]["env"] == "meanfield" else 3.0)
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
                    "environments": ["env_meanfield (stochastic mean-field trajectory)",
                                     "env_abm (agent-based two-camp population)"]},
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
          (len(out["conditions"]), os.path.basename(RESULTS), h))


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
