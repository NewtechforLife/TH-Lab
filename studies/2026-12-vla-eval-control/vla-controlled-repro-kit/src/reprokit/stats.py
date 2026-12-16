"""Statistics for the causal analysis.

Everything here is dependency-light: numpy plus scipy where a reference distribution is
needed.  The choices follow the audit (R1 §4):

* Wilson score interval for a proportion (Clopper-Pearson is available for a conservative
  check).
* McNemar on paired episodes for the paired binary comparison — the honest test when the
  same (task, initial state, seed) is evaluated under two protocols.
* Cluster bootstrap over tasks for the confidence interval of a difference, because
  episodes inside a task are not independent draws from one distribution.
* Logistic regression (IRLS) and a linear probability model with cluster-robust standard
  errors (CR1) for effect sizes in log-odds and in percentage points.
* Minimum detectable effect for two proportions, so every delta can be read against what
  the sample could have detected at all.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

Z_95 = 1.959963984540054

try:  # scipy is used only for reference distributions
    from scipy import stats as _scipy_stats
except Exception:  # pragma: no cover
    _scipy_stats = None


# --------------------------------------------------------------------------- proportions


def rate(k: int, n: int) -> float:
    return (k / n) if n else float("nan")


def wilson_ci(k: int, n: int, z: float = Z_95) -> Tuple[float, float]:
    """Wilson score interval (proportion). Matches the standard tables for 9/10 and 45/50."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    denominator = 1.0 + z * z / n
    centre = (p + z * z / (2.0 * n)) / denominator
    half = (z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n))) / denominator
    return (max(0.0, centre - half), min(1.0, centre + half))


def clopper_pearson_ci(k: int, n: int, alpha: float = 0.05) -> Tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    if _scipy_stats is None:
        return wilson_ci(k, n)
    lower = 0.0 if k == 0 else float(_scipy_stats.beta.ppf(alpha / 2, k, n - k + 1))
    upper = 1.0 if k == n else float(_scipy_stats.beta.ppf(1 - alpha / 2, k + 1, n - k))
    return (lower, upper)


def mde_two_proportions(p: float, n_per_group: int, alpha: float = 0.05, power: float = 0.8) -> float:
    """Minimum detectable difference (absolute) between two equal-size groups."""
    if _scipy_stats is None or n_per_group <= 0:
        return float("nan")
    p = min(0.99, max(0.01, p))  # keep the variance estimate away from the degenerate ends
    z_alpha = float(_scipy_stats.norm.ppf(1 - alpha / 2))
    z_beta = float(_scipy_stats.norm.ppf(power))
    se = math.sqrt(2.0 * p * (1.0 - p) / n_per_group)
    return (z_alpha + z_beta) * se


def required_n_per_group(p: float, delta: float, alpha: float = 0.05, power: float = 0.8) -> Optional[int]:
    """Episodes per group needed to detect `delta` at the reference proportion `p`.

    Same formula as the audit (R1 §4.3): n = 2 (z_a + z_b)^2 p(1-p) / delta^2, so the
    numbers here reproduce that table (1 pp -> 7,456; 2 pp -> 1,864; 3 pp -> 828).
    """
    if _scipy_stats is None or delta <= 0:
        return None
    z_alpha = float(_scipy_stats.norm.ppf(1 - alpha / 2))
    z_beta = float(_scipy_stats.norm.ppf(power))
    return int(math.ceil(2.0 * (z_alpha + z_beta) ** 2 * p * (1 - p) / (delta ** 2)))


# --------------------------------------------------------------------------- paired


def paired_counts(
    records_a: Sequence[Dict[str, Any]],
    records_b: Sequence[Dict[str, Any]],
    with_seed: bool = True,
) -> Dict[str, Any]:
    """2x2 table for two cells evaluated on the same episodes.

    Pairing key is (task_id, init_idx[, seed]).  Only episodes present in both files are
    used, so a partially finished cell still yields an honest (smaller) comparison.
    """

    def index(records):
        table = {}
        for record in records:
            if record.get("status", "ok") != "ok":
                continue
            key = (record["task_id"], record["init_idx"], record["seed"] if with_seed else None)
            table[key] = bool(record.get("success"))
        return table

    a = index(records_a)
    b = index(records_b)
    common = sorted(set(a) & set(b))
    both = sum(1 for key in common if a[key] and b[key])
    only_a = sum(1 for key in common if a[key] and not b[key])
    only_b = sum(1 for key in common if b[key] and not a[key])
    neither = sum(1 for key in common if not a[key] and not b[key])
    n = len(common)
    return {
        "n_pairs": n,
        "both": both,
        "only_a": only_a,
        "only_b": only_b,
        "neither": neither,
        "rate_a": (both + only_a) / n if n else float("nan"),
        "rate_b": (both + only_b) / n if n else float("nan"),
        "delta_pp": ((only_a - only_b) / n * 100.0) if n else float("nan"),
    }


def mcnemar(b: int, c: int) -> Dict[str, Any]:
    """McNemar test on discordant pairs (b = A only, c = B only)."""
    n = b + c
    if n == 0:
        return {"b": b, "c": c, "n_discordant": 0, "p_exact": 1.0, "chi2": 0.0, "p_chi2": 1.0}
    if _scipy_stats is not None:
        p_exact = float(_scipy_stats.binomtest(min(b, c), n, 0.5, alternative="two-sided").pvalue)
        chi2 = (abs(b - c) - 1) ** 2 / n
        p_chi2 = float(1 - _scipy_stats.chi2.cdf(chi2, 1))
    else:  # pragma: no cover - fallback without scipy
        p_exact = _binom_two_sided(min(b, c), n, 0.5)
        chi2 = (abs(b - c) - 1) ** 2 / n
        p_chi2 = float("nan")
    return {"b": b, "c": c, "n_discordant": n, "p_exact": p_exact, "chi2": chi2, "p_chi2": p_chi2}


def _binom_two_sided(k: int, n: int, p: float) -> float:
    total = 0.0
    threshold = math.comb(n, k) * (p ** k) * ((1 - p) ** (n - k))
    for i in range(n + 1):
        probability = math.comb(n, i) * (p ** i) * ((1 - p) ** (n - i))
        if probability <= threshold * (1 + 1e-12):
            total += probability
    return min(1.0, total)


def two_proportion_z(k1: int, n1: int, k2: int, n2: int) -> Dict[str, Any]:
    """Unpaired two-proportion z test (used for the seed factor, where pairing is invalid).

    The audit's warning applies: an unpaired binomial test over episodes treats them as iid
    draws from one distribution, which overstates significance (R1 §4.4). It is reported for
    completeness next to the task-cluster bootstrap interval, not instead of it.
    """
    if n1 == 0 or n2 == 0:
        return {"z": float("nan"), "p": float("nan"), "delta_pp": float("nan")}
    p1, p2 = k1 / n1, k2 / n2
    pooled = (k1 + k2) / (n1 + n2)
    se = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    delta_pp = 100.0 * (p2 - p1)
    if se == 0:
        return {"z": float("nan"), "p": float("nan"), "delta_pp": delta_pp}
    z = (p2 - p1) / se
    p_value = float("nan")
    if _scipy_stats is not None:
        p_value = float(2 * (1 - _scipy_stats.norm.cdf(abs(z))))
    return {"z": float(z), "p": p_value, "delta_pp": float(delta_pp)}


# --------------------------------------------------------------------------- clusters


def per_task_table(records: Sequence[Dict[str, Any]]) -> Dict[int, Tuple[int, int]]:
    table: Dict[int, Tuple[int, int]] = {}
    for record in records:
        if record.get("status", "ok") != "ok":
            continue
        k, n = table.get(int(record["task_id"]), (0, 0))
        table[int(record["task_id"])] = (k + (1 if record.get("success") else 0), n + 1)
    return table


def cluster_se_pp(per_task: Dict[int, Tuple[int, int]]) -> Optional[float]:
    """Standard error of the mean over tasks (episodes clustered in tasks), in pp."""
    rates = [100.0 * k / n for k, n in per_task.values() if n]
    if len(rates) < 2:
        return None
    return float(np.std(rates, ddof=1) / math.sqrt(len(rates)))


def cluster_bootstrap_diff(
    table_a: Dict[int, Tuple[int, int]],
    table_b: Dict[int, Tuple[int, int]],
    n_boot: int = 2000,
    seed: int = 0,
    alpha: float = 0.05,
) -> Dict[str, Any]:
    """Percentile CI for (rate_a - rate_b) resampling whole tasks with replacement."""
    common = sorted(set(table_a) & set(table_b))
    if not common:
        return {"ci_lo": float("nan"), "ci_hi": float("nan"), "n_boot": 0, "n_tasks": 0}
    ka = np.array([table_a[t][0] for t in common], dtype=float)
    na = np.array([table_a[t][1] for t in common], dtype=float)
    kb = np.array([table_b[t][0] for t in common], dtype=float)
    nb = np.array([table_b[t][1] for t in common], dtype=float)
    rng = np.random.default_rng(seed)
    diffs = np.empty(n_boot, dtype=float)
    m = len(common)
    for i in range(n_boot):
        idx = rng.integers(0, m, m)
        denom_a = na[idx].sum()
        denom_b = nb[idx].sum()
        if denom_a == 0 or denom_b == 0:
            diffs[i] = np.nan
            continue
        diffs[i] = 100.0 * (ka[idx].sum() / denom_a - kb[idx].sum() / denom_b)
    diffs = diffs[~np.isnan(diffs)]
    if diffs.size == 0:
        return {"ci_lo": float("nan"), "ci_hi": float("nan"), "n_boot": 0, "n_tasks": m}
    return {
        "ci_lo": float(np.percentile(diffs, 100 * alpha / 2)),
        "ci_hi": float(np.percentile(diffs, 100 * (1 - alpha / 2))),
        "n_boot": int(diffs.size),
        "n_tasks": m,
    }


def paired_task_table(
    records_a: Sequence[Dict[str, Any]],
    records_b: Sequence[Dict[str, Any]],
    with_seed: bool = True,
) -> Dict[int, Tuple[int, int, int]]:
    """Per task, on the *paired* episodes only: (only_a, only_b, n_common)."""

    def index(records):
        table = {}
        for record in records:
            if record.get("status", "ok") != "ok":
                continue
            key = (record["task_id"], record["init_idx"], record["seed"] if with_seed else None)
            table[key] = bool(record.get("success"))
        return table

    a, b = index(records_a), index(records_b)
    table: Dict[int, Tuple[int, int, int]] = {}
    for key in sorted(set(a) & set(b)):
        task = int(key[0])
        only_a, only_b, n = table.get(task, (0, 0, 0))
        table[task] = (
            only_a + (1 if a[key] and not b[key] else 0),
            only_b + (1 if b[key] and not a[key] else 0),
            n + 1,
        )
    return table


def cluster_bootstrap_paired(
    table: Dict[int, Tuple[int, int, int]],
    n_boot: int = 2000,
    seed: int = 0,
    alpha: float = 0.05,
) -> Dict[str, Any]:
    """Percentile CI for the paired difference, resampling whole tasks.

    The statistic is the pooled discordance difference over the paired episodes,
    which is the same quantity McNemar tests.
    """
    tasks = sorted(table)
    if not tasks:
        return {"ci_lo": float("nan"), "ci_hi": float("nan"), "n_boot": 0, "n_tasks": 0}
    only_a = np.array([table[t][0] for t in tasks], dtype=float)
    only_b = np.array([table[t][1] for t in tasks], dtype=float)
    n = np.array([table[t][2] for t in tasks], dtype=float)
    rng = np.random.default_rng(seed)
    diffs = np.empty(n_boot, dtype=float)
    m = len(tasks)
    for i in range(n_boot):
        idx = rng.integers(0, m, m)
        denom = n[idx].sum()
        diffs[i] = 100.0 * (only_a[idx].sum() - only_b[idx].sum()) / denom if denom else np.nan
    diffs = diffs[~np.isnan(diffs)]
    if diffs.size == 0:
        return {"ci_lo": float("nan"), "ci_hi": float("nan"), "n_boot": 0, "n_tasks": m}
    return {
        "ci_lo": float(np.percentile(diffs, 100 * alpha / 2)),
        "ci_hi": float(np.percentile(diffs, 100 * (1 - alpha / 2))),
        "n_boot": int(diffs.size),
        "n_tasks": m,
    }


# --------------------------------------------------------------------------- effect sizes


def logistic_effect(
    records_a: Sequence[Dict[str, Any]],
    records_b: Sequence[Dict[str, Any]],
    with_seed: bool = True,
    max_iter: int = 100,
) -> Dict[str, Any]:
    """Logistic regression of success on a treatment indicator (cell B = 1).

    Episodes are stacked (two rows per paired episode) and the model-based standard
    error is reported. Episodes inside a task are not independent, so the
    cluster-robust linear probability model below is the interval to quote; the log-odds
    coefficient is here for its magnitude.
    """
    pairs = _paired_list(records_a, records_b, with_seed)
    if not pairs:
        return {"beta": float("nan"), "se": float("nan"), "odds_ratio": float("nan"),
                "p": float("nan"), "n": 0}

    outcomes = []
    treatment = []
    for a, b in pairs:
        outcomes.append(1.0 if a else 0.0)
        treatment.append(0.0)
        outcomes.append(1.0 if b else 0.0)
        treatment.append(1.0)
    y = np.array(outcomes)
    design = np.column_stack([np.ones(len(y)), np.array(treatment)])

    beta, se = _irls(design, y, max_iter=max_iter)
    if beta is None:
        return {"beta": float("nan"), "se": float("nan"), "odds_ratio": float("nan"),
                "p": float("nan"), "n": len(pairs), "note": "separation or singular design"}
    p_value = float("nan")
    if _scipy_stats is not None and se[1] > 0:
        p_value = float(2 * (1 - _scipy_stats.norm.cdf(abs(beta[1] / se[1]))))
    return {
        "beta": float(beta[1]),
        "se": float(se[1]),
        "odds_ratio": float(math.exp(beta[1])),
        "p": p_value,
        "n": len(pairs),
        "note": "",
    }


def _paired_list(records_a, records_b, with_seed: bool = True) -> List[Tuple[bool, bool]]:
    def index(records):
        table = {}
        for record in records:
            if record.get("status", "ok") != "ok":
                continue
            key = (record["task_id"], record["init_idx"], record["seed"] if with_seed else None)
            table[key] = bool(record.get("success"))
        return table

    a, b = index(records_a), index(records_b)
    return [(a[key], b[key]) for key in sorted(set(a) & set(b))]


def lpm_cluster(records: Sequence[Dict[str, Any]], treatment_field: str = "treatment") -> Dict[str, Any]:
    """Linear probability model on one cell's records (needs a 'treatment' 0/1 field).

    Used when pooling cells: y ~ 1 + treatment, CR1 standard errors clustered by task.
    """
    usable = [r for r in records if r.get("status", "ok") == "ok" and treatment_field in r]
    if len(usable) < 4:
        return {"beta_pp": float("nan"), "se_pp": float("nan"), "p": float("nan"), "n": len(usable)}
    y = np.array([1.0 if r["success"] else 0.0 for r in usable])
    t = np.array([float(r[treatment_field]) for r in usable])
    design = np.column_stack([np.ones(len(y)), t])
    xtx_inv = np.linalg.pinv(design.T @ design)
    beta = xtx_inv @ design.T @ y
    resid = y - design @ beta
    clusters: Dict[Any, List[int]] = {}
    for i, record in enumerate(usable):
        clusters.setdefault(record["task_id"], []).append(i)
    meat = np.zeros((2, 2))
    for indices in clusters.values():
        block = design[indices].T @ resid[indices]
        meat += np.outer(block, block)
    g = len(clusters)
    correction = (g / (g - 1)) if g > 1 else 1.0
    covariance = correction * (xtx_inv @ meat @ xtx_inv)
    se = math.sqrt(max(covariance[1, 1], 0.0))
    p_value = float("nan")
    if _scipy_stats is not None and se > 0:
        p_value = float(2 * (1 - _scipy_stats.t.cdf(abs(beta[1] / se), max(g - 1, 1))))
    return {
        "beta_pp": float(beta[1] * 100.0),
        "se_pp": float(se * 100.0),
        "p": p_value,
        "n": len(usable),
        "n_clusters": g,
    }


def _irls(design: np.ndarray, y: np.ndarray, max_iter: int = 100, tol: float = 1e-10):
    beta = np.zeros(design.shape[1])
    for _ in range(max_iter):
        eta = design @ beta
        eta = np.clip(eta, -30, 30)
        p = 1.0 / (1.0 + np.exp(-eta))
        weight = p * (1 - p)
        if np.all(weight < 1e-10):
            return None, None
        gradient = design.T @ (y - p)
        hessian = design.T @ (design * weight[:, None])
        try:
            step = np.linalg.solve(hessian, gradient)
        except np.linalg.LinAlgError:
            return None, None
        beta_new = beta + step
        if np.max(np.abs(beta_new - beta)) < tol:
            beta = beta_new
            break
        beta = beta_new
    eta = np.clip(design @ beta, -30, 30)
    p = 1.0 / (1.0 + np.exp(-eta))
    weight = p * (1 - p)
    hessian = design.T @ (design * weight[:, None])
    try:
        covariance = np.linalg.inv(hessian)
    except np.linalg.LinAlgError:
        return None, None
    return beta, np.sqrt(np.diag(covariance))


# --------------------------------------------------------------------------- misc


def mcnemar_from_pairs(b: int, c: int) -> Dict[str, Any]:
    return mcnemar(b, c)
