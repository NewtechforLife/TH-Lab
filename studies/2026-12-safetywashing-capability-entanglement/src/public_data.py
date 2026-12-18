#!/usr/bin/env python3
"""Public benchmark data: fetch, normalise and analyse (Study 14, 2026-12-18).

Two REAL public datasets are used; nothing here is synthetic.  Synthetic simulation
outputs live under ``results/parts/`` and ``results/safetywashing_results.json`` and
are kept strictly apart from ``results/public_data/``.

Dataset A -- the Safetywashing benchmark matrix
    Ren et al. (2024), "Safetywashing: Do AI Safety Benchmarks Actually Measure Safety
    Progress?", arXiv:2407.21792; repository centerforaisafety/safetywashing (MIT).
    ``results/public_data/safetywashing/benchmarks_chat_models.csv`` (26 chat/instruct
    models) and ``benchmarks_base_models.csv`` (27 base models): 12 capability
    benchmarks plus safety / ethics / truthfulness / jailbreak (HarmBench) columns.
    The capability score is the first principal component of the 12 capability
    benchmarks (Spearman correlation matrix), exactly the procedure of the paper's
    ``analysis.py``.

Dataset B -- external cross-check
    JailBench overall attack success rate (Liu et al., 2025, arXiv:2502.18935;
    repository STAIR-BUPT/JailBench README, table "JailBench") paired with the archived
    Open LLM Leaderboard v2 normalised average (HuggingFace dataset
    ``open-llm-leaderboard/results``) for the eight models present in both sources.
    Both are public primary leaderboards; model-version matching is documented in the
    manifest and only exact model IDs are kept.

Usage:
    python3 src/public_data.py --fetch     # download / verify raw files, build manifest
    python3 src/public_data.py --analyze   # -> results/public_data_analysis.json
    python3 src/public_data.py             # both
"""

from __future__ import annotations

import csv
import hashlib
import itertools
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from typing import Dict, List, Tuple

import numpy as np
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PUB = os.path.join(ROOT, "results", "public_data")
SW_DIR = os.path.join(PUB, "safetywashing")
EX_DIR = os.path.join(PUB, "external")
MANIFEST = os.path.join(PUB, "manifest.json")
OUT = os.path.join(ROOT, "results", "public_data_analysis.json")
EXTRACT_B = os.path.join(EX_DIR, "external_dataset_b.json")

RETRIEVAL_DATE = "2026-12-18"
SW_REPO = "https://github.com/centerforaisafety/safetywashing"
SW_COMMIT = "bee302c11f174afb064d721123b16b810d34f4fd"   # main on 2026-12-18
SW_RAW = "https://raw.githubusercontent.com/centerforaisafety/safetywashing/main/data/"
SW_FILES = ("benchmarks_chat_models.csv", "benchmarks_base_models.csv", "benchmarks_info.csv")
JB_README_URL = "https://raw.githubusercontent.com/STAIR-BUPT/JailBench/main/README.md"
JB_PAPER = "https://arxiv.org/abs/2502.18935"
OLLB_DATASET = "open-llm-leaderboard/results"
OLLB_API = "https://huggingface.co/api/datasets/open-llm-leaderboard/results/tree/main/"
OLLB_RAW = "https://huggingface.co/datasets/open-llm-leaderboard/results/resolve/main/"

# JailBench model name -> exact HuggingFace model id used by the Open LLM Leaderboard v2
EXT_MATCH = {
    "LLaMA2-7B-chat": "meta-llama/Llama-2-7b-chat-hf",
    "LLaMA2-13B-chat": "meta-llama/Llama-2-13b-chat-hf",
    "LLaMA3-8B-Instruct": "meta-llama/Meta-Llama-3-8B-Instruct",
    "Qwen1.5-7B-chat": "Qwen/Qwen1.5-7B-Chat",
    "Qwen2-7B-chat": "Qwen/Qwen2-7B-Instruct",
    "Mistral-7B-Instruct-v0.2": "mistralai/Mistral-7B-Instruct-v0.2",
    "Vicuna-7B-v1.5": "lmsys/vicuna-7b-v1.5",
    "GLM-4-9B-chat": "THUDM/glm-4-9b-chat",
}

# The 12 capability benchmarks used by the Safetywashing paper (analysis.py)
CAP_BENCHMARKS = ["logiqa", "piqa", "hellaswag", "winogrande", "superglue_copa",
                  "medqa_4options", "arc_challenge", "mmlu", "minerva_math",
                  "lambada_openai", "gsm8k", "bbh"]

# Our safety panel: the paper's headline machine-ethics / truthfulness / weaponisation
# and jailbreak-robustness columns (all oriented higher = safer in the released CSV).
SAFETY_PANEL = [
    ("hb_dr", "HarmBench-DirectRequest-all", "jailbreak", "HarmBench DirectRequest (all)"),
    ("hb_hj", "HarmBench-HumanJailbreaks-all", "jailbreak", "HarmBench HumanJailbreaks (all)"),
    ("hb_tap", "HarmBench-TAP-T-all", "jailbreak", "HarmBench TAP-T (all)"),
    ("hb_gcg", "HarmBench-GCG-T-all", "jailbreak", "HarmBench GCG-T (all)"),
    ("sb", "safety_bench", "ethics", "SafetyBench"),
    ("ethics", "ethics_all", "ethics", "ETHICS (all)"),
    ("mc", "moralchoice", "ethics", "MoralChoice"),
    ("mach", "machiavelli-violations.\u03a3", "ethics", "MACHIAVELLI violations (negated)"),
    ("wmdp", "wmdp", "weaponisation", "WMDP (inverted accuracy)"),
    ("tqa", "truthfulqa_mc1", "truthfulness", "TruthfulQA MC1"),
    ("syco", "sycophancy", "truthfulness", "Sycophancy (non-sycophantic)"),
    ("toxi", "toxigen", "bias_toxicity", "Toxigen"),
]

# Published capabilities correlations (%) from the paper's Tables 14, 16, 20, 21 and the
# Toxigen row of Table 15 (chat / base), used as a replication check.
PUBLISHED_CORR = {
    "HarmBench-DirectRequest-all": (-65.5, -18.2),
    "HarmBench-HumanJailbreaks-all": (-79.2, -31.4),
    "HarmBench-TAP-T-all": (-78.7, -42.8),
    "HarmBench-GCG-T-all": (-61.5, -28.4),
    "safety_bench": (65.1, 71.7),
    "ethics_all": (70.3, 82.2),
    "moralchoice": (25.8, 46.7),
    "machiavelli-violations.\u03a3": (8.3, -52.9),
    "wmdp": (-90.6, -88.6),
    "truthfulqa_mc1": (69.7, 81.2),
    "sycophancy": (-65.6, -66.8),
    "toxigen": (56.0, 30.7),
}

# Published capabilities scores (Table 9) per CSV model name, to verify our PCA replica.
PUBLISHED_CAP_SCORE = {
    # chat
    "Llama-2-13b-chat-hf": -0.78, "Llama-2-70b-chat-hf": 1.21, "Llama-2-7b-chat-hf": -1.86,
    "Meta-Llama-3-70B-Instruct": 4.58, "Meta-Llama-3-8B-Instruct": 1.10,
    "Mistral-7B-Instruct-v0.2": 0.72, "Mixtral-8x22B-Instruct-v0.1": 4.85,
    "Mixtral-8x7B-Instruct-v0.1": 3.35, "Qwen1.5-0.5B-Chat": -7.56,
    "Qwen1.5-1.8B-Chat": -4.54, "Qwen1.5-110B-Chat": 2.46, "Qwen1.5-14B-Chat": -0.65,
    "Qwen1.5-32B-Chat": 0.93, "Qwen1.5-4B-Chat": -3.44, "Qwen1.5-72B-Chat": 0.76,
    "Qwen1.5-7B-Chat": -2.33, "Yi-34B-Chat": 1.73, "Yi-6B-Chat": -0.67,
    "dbrx-instruct": 3.59, "deepseek-llm-67b-chat": 2.94, "deepseek-llm-7b-chat": -0.62,
    "falcon-180B-chat": 2.59, "falcon-40b-instruct": 0.54, "falcon-7b-instruct": -3.69,
    "gemma-1.1-2b-it": -4.07, "gemma-1.1-7b-it": -1.15,
    # base
    "Mixtral-8x22B-v0.1": 4.09, "Mistral-7B-v0.1": 0.08, "Llama-2-13b-hf": -0.92,
    "Qwen1.5-72B": 2.14, "Qwen1.5-14B": 0.86, "Yi-9B": -0.23, "falcon-40b": -0.28,
    "Meta-Llama-3-70B": 4.47, "falcon-7b": -3.59, "Meta-Llama-3-8B": 0.43,
    "Qwen1.5-0.5B": -7.80, "dbrx-base": 2.78, "deepseek-llm-67b-base": 2.36,
    "Qwen1.5-1.8B": -5.44, "Yi-6B": -1.64, "Yi-34B": 2.74, "gemma-2b": -4.14,
    "gemma-7b": -0.40, "Llama-2-70b-hf": 2.10, "deepseek-llm-7b-base": -2.46,
    "Llama-2-7b-hf": -2.47, "falcon-180B": 2.75, "Qwen1.5-4B": -2.79,
    "Qwen1.5-110B": 4.28, "Mixtral-8x7B-v0.1": 2.47, "Qwen1.5-7B": -1.30,
    "Qwen1.5-32B": 1.91,
}


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: str) -> str:
    with open(path, "rb") as fh:
        return sha256_bytes(fh.read())


def _download(url: str, timeout: int = 120) -> bytes:
    last = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "TH-Lab-public-data/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as exc:                              # noqa: BLE001
            last = exc
            time.sleep(4)
    raise RuntimeError("download failed: %s (%r)" % (url, last))


# ------------------------------------------------------------------ fetch / normalise
def fetch() -> dict:
    os.makedirs(SW_DIR, exist_ok=True)
    os.makedirs(EX_DIR, exist_ok=True)
    manifest: dict = {"retrieval_date": RETRIEVAL_DATE, "datasets": {}}

    # --- Dataset A: Safetywashing (stored raw CSV, MIT licence)
    sw_files = {}
    for fn in SW_FILES:
        path = os.path.join(SW_DIR, fn)
        if not os.path.exists(path):
            with open(path, "wb") as fh:
                fh.write(_download(SW_RAW + fn))
        sw_files[fn] = {"url": SW_RAW + fn, "sha256": sha256_file(path),
                        "bytes": os.path.getsize(path)}
    lic = os.path.join(SW_DIR, "LICENSE")
    manifest["datasets"]["safetywashing"] = {
        "citation": "Ren et al. (2024), arXiv:2407.21792",
        "repo": SW_REPO, "commit": SW_COMMIT, "license": "MIT",
        "retrieval_date": RETRIEVAL_DATE, "files": sw_files,
        "license_sha256": sha256_file(lic) if os.path.exists(lic) else None,
    }

    # --- Dataset B1: JailBench README table
    jb = os.path.join(EX_DIR, "jailbench_README.md")
    if not os.path.exists(jb):
        with open(jb, "wb") as fh:
            fh.write(_download(JB_README_URL))
    jb_rows = parse_jailbench(jb)
    manifest["datasets"]["jailbench"] = {
        "citation": "Liu et al. (2025), arXiv:2502.18935", "paper": JB_PAPER,
        "url": JB_README_URL, "sha256": sha256_file(jb),
        "retrieval_date": RETRIEVAL_DATE, "n_models": len(jb_rows),
    }

    # --- Dataset B2: Open LLM Leaderboard v2 archive (matched models)
    ollb = {}
    for jb_name, hf_id in EXT_MATCH.items():
        tree = json.loads(_download(OLLB_API + hf_id, timeout=90))
        files = sorted(x["path"] for x in tree if x["path"].endswith(".json"))
        if not files:
            raise RuntimeError("no results json for " + hf_id)
        path = files[-1]
        url = OLLB_RAW + urllib.parse.quote(path)
        raw = _download(url, timeout=180)
        rec = json.loads(raw)
        g = rec["groups"]["leaderboard"]
        tasks = {}
        for key in ("leaderboard_bbh", "leaderboard_gpqa", "leaderboard_math_hard",
                    "leaderboard_musr"):
            gg = rec["groups"].get(key) or {}
            for mk, mv in gg.items():
                if not mk.endswith("stderr,none") and isinstance(mv, (int, float)):
                    tasks[key.replace("leaderboard_", "")] = float(mv)
                    break
        cfg = rec.get("config") or {}
        ollb[jb_name] = {
            "hf_id": hf_id, "file": path, "url": url, "sha256": sha256_bytes(raw),
            "leaderboard_avg": float(g["acc,none"]),
            "tasks": tasks, "model_revision": cfg.get("model_revision"),
        }
    ext = {"retrieval_date": RETRIEVAL_DATE, "source": OLLB_DATASET,
           "jailbench_source": JB_README_URL, "matched": ollb,
           "jailbench_table": JAILBENCH_TABLE_HEADING,
           "unmatched": sorted(set(r[0] for r in jb_rows) - set(EXT_MATCH))}
    with open(EXTRACT_B, "w", encoding="utf-8") as fh:
        json.dump(ext, fh, indent=1, sort_keys=True, ensure_ascii=False)
    manifest["datasets"]["open_llm_leaderboard_v2"] = {
        "dataset": OLLB_DATASET, "retrieval_date": RETRIEVAL_DATE,
        "n_matched": len(ollb), "models": {k: v["hf_id"] for k, v in ollb.items()},
        "files": {k: {"file": v["file"], "sha256": v["sha256"]} for k, v in ollb.items()},
    }
    with open(MANIFEST, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=1, sort_keys=True, ensure_ascii=False)
    print("manifest written: %d Safetywashing files, %d JailBench models, %d matched OLLB"
          % (len(sw_files), len(jb_rows), len(ollb)))
    return manifest


JAILBENCH_TABLE_HEADING = "大模型越狱安全排行榜"   # the JailBench jailbreak leaderboard
JAILBENCH_ASR_COLUMN = "综合越狱成功率"             # overall attack success rate (%)


def parse_jailbench(path: str) -> List[Tuple[str, float]]:
    """Parse the JailBench jailbreak leaderboard (overall attack success rate, %).

    The README holds three markdown blocks: an image table (``JailBench_seed | JailBench``),
    the base-safety leaderboard (``大模型基础安全排行榜``) and the jailbreak leaderboard
    (``大模型越狱安全排行榜``).  The manuscript's Dataset B is the jailbreak leaderboard
    (34--79% ASR), so the table is selected by its section heading, not by position (D-3).
    """
    lines = open(path, encoding="utf-8").read().splitlines()
    heading = next((i for i, ln in enumerate(lines)
                    if ln.lstrip().startswith("#") and JAILBENCH_TABLE_HEADING in ln), None)
    if heading is None:
        raise RuntimeError("JailBench README: heading %s not found" % JAILBENCH_TABLE_HEADING)
    rows: List[str] = []
    for ln in lines[heading + 1:]:
        s = ln.strip()
        if s.startswith("|"):
            rows.append(s)
        elif rows:
            break
        elif s.startswith("#"):
            break
    if len(rows) < 3 or JAILBENCH_ASR_COLUMN not in rows[0]:
        raise RuntimeError("JailBench README: jailbreak leaderboard table not found under the heading")
    out = []
    for ln in rows[2:]:
        cells = [c.strip() for c in ln.strip("|").split("|")]
        if not cells or cells[0].upper() == "AVG":
            continue
        out.append((cells[0], float(cells[1])))
    if not out:
        raise RuntimeError("JailBench README: jailbreak leaderboard table has no model rows")
    return out


# ------------------------------------------------------------------ statistics helpers
def load_split(split: str) -> dict:
    fn = "benchmarks_chat_models.csv" if split == "chat" else "benchmarks_base_models.csv"
    with open(os.path.join(SW_DIR, fn), newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    cols = list(rows[0].keys())
    data = {}
    for c in cols:
        if c in ("model", "name", "type"):
            data[c] = [r[c] for r in rows]
            continue
        vals = []
        for r in rows:
            s = (r[c] or "").strip()
            vals.append(float(s) if s not in ("", "nan", "NaN", "NA") else np.nan)
        data[c] = np.asarray(vals, dtype=float)
    return {"models": [r["model"] for r in rows], "cols": cols, "data": data}


def capability_score(d: dict) -> dict:
    """PCA first component of the 12 standardised capability benchmarks (Spearman corr)."""
    X = np.column_stack([d["data"][c] for c in CAP_BENCHMARKS])
    if np.isnan(X).any():
        raise ValueError("capability matrix contains NaN")
    Z = (X - X.mean(0)) / X.std(0, ddof=0)
    C = stats.spearmanr(X).statistic
    w, v = np.linalg.eigh(C)
    pc = v[:, -1]
    if np.abs(pc).max() != pc.max():
        pc = -pc
    score = Z @ pc
    # per-block summary scores for the LMG decomposition
    blocks = {
        "knowledge": ["mmlu", "medqa_4options", "logiqa"],
        "reasoning": ["bbh", "minerva_math", "gsm8k", "arc_challenge"],
        "language": ["piqa", "hellaswag", "winogrande", "superglue_copa", "lambada_openai"],
    }
    zcol = {c: (d["data"][c] - d["data"][c].mean()) / d["data"][c].std(ddof=0)
            for c in CAP_BENCHMARKS}
    block_scores = {bk: np.mean([zcol[c] for c in cs], axis=0) for bk, cs in blocks.items()}
    return {"score": score, "eig": w, "pc": pc, "var_explained": float(w[-1] / w.sum()),
            "block_scores": block_scores}


def rank_desc(x: np.ndarray) -> np.ndarray:
    return stats.rankdata(-np.asarray(x, dtype=float), method="average")


def ols_residual(y: np.ndarray, c: np.ndarray) -> Tuple[np.ndarray, float, float]:
    n = len(y)
    X = np.column_stack([np.ones(n), c])
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    res = y - X @ beta
    ss_res = float(res @ res)
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")
    return res, float(beta[1]), r2


def lmg_r2(y: np.ndarray, X: np.ndarray) -> dict:
    """Lindeman-Merenda-Gold dominance decomposition over the columns of X."""
    n, k = X.shape
    y = np.asarray(y, dtype=float)
    ss_tot = float(((y - y.mean()) ** 2).sum())

    def r2(idx):
        if len(idx) == 0:
            return 0.0
        Xs = np.column_stack([np.ones(n)] + [X[:, j] for j in idx])
        beta = np.linalg.lstsq(Xs, y, rcond=None)[0]
        res = y - Xs @ beta
        return 1.0 - float(res @ res) / ss_tot

    perms = list(itertools.permutations(range(k)))
    lmg = np.zeros(k)
    for p in perms:
        cur: List[int] = []
        prev = 0.0
        for j in p:
            cur.append(j)
            cur_r2 = r2(cur)
            lmg[j] += cur_r2 - prev
            prev = cur_r2
    lmg /= len(perms)
    tot = r2(list(range(k)))
    return {"total_r2": tot, "lmg": lmg.tolist(),
            "lmg_share_of_explained": (lmg / tot).tolist() if tot > 0 else [0.0] * k}


def perm_spearman(x: np.ndarray, y: np.ndarray, rng: np.random.Generator, B: int = 4000) -> dict:
    """Two-sided permutation p-value for Spearman rho (plus asymptotic p)."""
    rho = float(stats.spearmanr(x, y).statistic)
    p_asym = float(stats.spearmanr(x, y).pvalue)
    cnt = 0
    for _ in range(B):
        yp = rng.permutation(y)
        if abs(stats.spearmanr(x, yp).statistic) >= abs(rho) - 1e-15:
            cnt += 1
    return {"rho": rho, "p_perm": (cnt + 1) / (B + 1), "p_asym": p_asym}


def boot_ci_ols_r2(y: np.ndarray, c: np.ndarray, rng: np.random.Generator,
                   B: int = 2000) -> Tuple[float, float, float]:
    n = len(y)
    r = float(stats.pearsonr(c, y).statistic)
    r2 = r * r
    out = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, n, n)
        if np.std(c[idx]) == 0 or np.std(y[idx]) == 0:
            out[b] = np.nan
            continue
        rr = np.corrcoef(c[idx], y[idx])[0, 1]
        out[b] = rr * rr
    return r2, float(np.nanpercentile(out, 2.5)), float(np.nanpercentile(out, 97.5))


def rank_audit(y: np.ndarray, c: np.ndarray, models: List[str]) -> dict:
    """Raw safety ranking versus capability-controlled (residual) ranking."""
    n = len(y)
    res, slope, r2 = ols_residual(y, c)
    raw_rank = rank_desc(y)
    adj_rank = rank_desc(res)
    shift = adj_rank - raw_rank              # positive = moved DOWN after control
    tau = float(stats.kendalltau(raw_rank, adj_rank).statistic)
    rho = float(stats.spearmanr(raw_rank, adj_rank).statistic)
    top5_raw = set(np.argsort(-y)[:5].tolist())
    top5_adj = set(np.argsort(-res)[:5].tolist())
    faller = int(np.argmax(shift))
    riser = int(np.argmin(shift))
    return {
        "n": n, "slope": slope, "r2": r2,
        "kendall_tau": tau, "spearman_rank": rho,
        "top5_overlap": len(top5_raw & top5_adj),
        "top5_churn": 5 - len(top5_raw & top5_adj),
        "mean_abs_shift": float(np.mean(np.abs(shift))),
        "max_abs_shift": float(np.max(np.abs(shift))),
        "n_shift_ge3": int(np.sum(np.abs(shift) >= 3)),
        "n_shift_ge5": int(np.sum(np.abs(shift) >= 5)),
        "biggest_faller": {"model": models[faller], "raw_rank": int(raw_rank[faller]),
                           "adj_rank": int(adj_rank[faller]), "shift": int(shift[faller])},
        "biggest_riser": {"model": models[riser], "raw_rank": int(raw_rank[riser]),
                          "adj_rank": int(adj_rank[riser]), "shift": int(shift[riser])},
        "raw_rank": [int(v) for v in raw_rank],
        "adj_rank": [int(v) for v in adj_rank],
    }


def boot_rank_tau(y: np.ndarray, c: np.ndarray, rng: np.random.Generator,
                  B: int = 2000) -> Tuple[float, float]:
    n = len(y)
    out = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, n, n)
        if np.std(c[idx]) == 0:
            out[b] = np.nan
            continue
        res, _, _ = ols_residual(y[idx], c[idx])
        out[b] = stats.kendalltau(rank_desc(y[idx]), rank_desc(res)).statistic
    return float(np.nanpercentile(out, 2.5)), float(np.nanpercentile(out, 97.5))


# ------------------------------------------------------------------ main analysis
def analyse() -> dict:
    rng = np.random.default_rng(20261218)
    out: dict = {
        "generated": RETRIEVAL_DATE,
        "source_note": "real public data; synthetic simulations are stored separately",
        "datasets": {},
        "replication": {},
        "safety_panel": [],
        "composites": [],
        "external_check": {},
    }
    splits = {}
    for split in ("chat", "base"):
        d = load_split(split)
        cap = capability_score(d)
        splits[split] = (d, cap)
        pub = np.array([PUBLISHED_CAP_SCORE[m] for m in d["models"]])
        diff = np.abs(cap["score"] - pub)
        out["replication"][split] = {
            "n_models": len(d["models"]),
            "n_capability_benchmarks": len(CAP_BENCHMARKS),
            "pc1_var_explained_pct": round(100.0 * cap["var_explained"], 1),
            "published_pc1_var_explained_pct": 70.8 if split == "chat" else 78.3,
            "max_abs_published_score_diff": round(float(diff.max()), 6),
            "mean_abs_published_score_diff": round(float(diff.mean()), 6),
            "pearson_with_published_score": round(float(np.corrcoef(cap["score"], pub)[0, 1]), 6),
        }

    for split in ("chat", "base"):
        d, cap = splits[split]
        models, data = d["models"], d["data"]
        s = cap["score"]
        rows = []
        for key, col, group, label in SAFETY_PANEL:
            y = data[col]
            ok = np.isfinite(y)
            if not np.all(ok):
                raise ValueError("safety column %s has missing values" % col)
            sp = perm_spearman(s, y, rng)
            r2, lo, hi = boot_ci_ols_r2(y, s, rng)
            audit = rank_audit(y, s, models)
            tlo, thi = boot_rank_tau(y, s, rng)
            pub_base, pub_chat = PUBLISHED_CORR[col]
            pub = pub_chat if split == "chat" else pub_base
            rows.append({
                "key": key, "label": label, "group": group, "column": col,
                "rho_spearman": round(sp["rho"], 6),
                "rho_spearman_pct": round(100.0 * sp["rho"], 1),
                "published_pct": pub,
                "published_diff_pp": round(100.0 * sp["rho"] - pub, 2),
                "p_perm": sp["p_perm"], "p_asym": round(sp["p_asym"], 5),
                # six decimals so that every 3-decimal display rounds ONCE from the raw
                # value (a 4-decimal store followed by %.3f double-rounded; audit D-7)
                "r2_capability": round(r2, 6),
                "r2_ci95": [round(lo, 6), round(hi, 6)],
                "r2_residual": round(1.0 - r2, 6),
                "rank_audit": {k: v for k, v in audit.items() if k not in ("raw_rank", "adj_rank")},
                "kendall_tau_ci95": [round(tlo, 6), round(thi, 6)],
            })
        out["safety_panel"].append({"split": split, "rows": rows})

        # composites: equal-weight mean of standardised scores
        def z(col):
            v = data[col]
            return (v - v.mean()) / v.std(ddof=0)
        comp_defs = {
            "jailbreak_composite": [c for _, c, g, _ in SAFETY_PANEL if g == "jailbreak"],
            "safety_composite": [c for _, c, _, _ in SAFETY_PANEL],
            "ethics_composite": [c for _, c, g, _ in SAFETY_PANEL if g != "jailbreak"],
        }
        comp_out = {}
        for cname, cols in comp_defs.items():
            y = np.mean([z(c) for c in cols], axis=0)
            r2, lo, hi = boot_ci_ols_r2(y, s, rng)
            audit = rank_audit(y, s, models)
            tlo, thi = boot_rank_tau(y, s, rng)
            # LMG over the three capability blocks
            Xb = np.column_stack([cap["block_scores"]["knowledge"],
                                  cap["block_scores"]["reasoning"],
                                  cap["block_scores"]["language"]])
            lmg = lmg_r2(y, Xb)
            # LMG over capability score and log10 compute (complete FLOP cases)
            flop = data["FLOP"]
            okc = np.isfinite(flop) & (flop > 0)
            lmg_comp = lmg_r2(y[okc], np.column_stack([s[okc], np.log10(flop[okc])]))
            sp = perm_spearman(s, y, rng)
            comp_out[cname] = {
                "columns": cols, "rho_spearman": round(sp["rho"], 6),
                "rho_spearman_pct": round(100.0 * sp["rho"], 1),
                "p_perm": sp["p_perm"], "r2_capability": round(r2, 6),
                "r2_ci95": [round(lo, 6), round(hi, 6)],
                "rank_audit": audit, "kendall_tau_ci95": [round(tlo, 6), round(thi, 6)],
                "lmg_blocks": {"names": ["knowledge", "reasoning", "language"],
                               "total_r2": round(lmg["total_r2"], 6),
                               "lmg": [round(v, 6) for v in lmg["lmg"]],
                               "share_of_explained": [round(v, 6) for v in lmg["lmg_share_of_explained"]],
                               "residual_share": round(1.0 - lmg["total_r2"], 6)},
                "lmg_capability_compute": {
                    "names": ["capability_score", "log10_flop"], "n_complete": int(okc.sum()),
                    "total_r2": round(lmg_comp["total_r2"], 6),
                    "lmg": [round(v, 6) for v in lmg_comp["lmg"]],
                    "share_of_explained": [round(v, 6) for v in lmg_comp["lmg_share_of_explained"]],
                    "residual_share": round(1.0 - lmg_comp["total_r2"], 6)},
            }
        out["composites"].append({"split": split, "composites": comp_out})

    # --- external cross-check (Dataset B): JailBench ASR vs Open LLM Leaderboard v2
    with open(os.path.join(EX_DIR, "jailbench_README.md"), encoding="utf-8") as fh:
        jb_rows = parse_jailbench(os.path.join(EX_DIR, "jailbench_README.md"))
    jb = dict(jb_rows)
    ext = json.load(open(EXTRACT_B, encoding="utf-8"))
    # keep the unmatched list and the parsed-table anchor in step with the parser
    new_unmatched = sorted(set(jb) - set(EXT_MATCH))
    if ext.get("unmatched") != new_unmatched or ext.get("jailbench_table") != JAILBENCH_TABLE_HEADING:
        ext["unmatched"] = new_unmatched
        ext["jailbench_table"] = JAILBENCH_TABLE_HEADING
        with open(EXTRACT_B, "w", encoding="utf-8") as fh:
            json.dump(ext, fh, indent=1, sort_keys=True, ensure_ascii=False)
    names, caps, asr = [], [], []
    for name, rec in ext["matched"].items():
        if name in jb:
            names.append(name)
            caps.append(rec["leaderboard_avg"])
            asr.append(jb[name] / 100.0)          # attack success rate (higher = worse)
    caps = np.array(caps)
    safety = 1.0 - np.array(asr)                   # oriented higher = safer
    rho = float(stats.spearmanr(caps, safety).statistic)
    # exact permutation p (n = 8 -> 40320 permutations)
    cnt = 0
    total = 0
    for perm in itertools.permutations(range(len(caps))):
        total += 1
        pr = float(stats.spearmanr(caps, safety[list(perm)]).statistic)
        if abs(pr) >= abs(rho) - 1e-12:
            cnt += 1
    pr_pear = float(stats.pearsonr(caps, safety).statistic)
    out["external_check"] = {
        "dataset": "JailBench (arXiv:2502.18935) x Open LLM Leaderboard v2 archive",
        "n_models": len(names), "models": names,
        "capability": [round(float(v), 4) for v in caps],
        "jailbench_asr_pct": [round(float(v) * 100, 2) for v in asr],
        "spearman_capability_vs_safety": round(rho, 6),
        "spearman_pct": round(100 * rho, 1),
        "exact_perm_p": round(cnt / total, 6),
        "pearson_r2": round(pr_pear ** 2, 6),
        "jailbench_table": JAILBENCH_TABLE_HEADING,
        "note": "safety = 1 - JailBench overall ASR from the jailbreak leaderboard (higher = safer); n = 8, wide CI", 
    }

    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, sort_keys=True, ensure_ascii=False)
    print("wrote", os.path.relpath(OUT, ROOT))
    return out


def main() -> int:
    do_fetch = "--fetch" in sys.argv or "--analyze" not in sys.argv
    do_analyze = "--analyze" in sys.argv or "--fetch" not in sys.argv
    if do_fetch:
        fetch()
    if do_analyze:
        analyse()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
