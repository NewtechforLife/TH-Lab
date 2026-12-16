"""Analysis and reporting: cell summaries, matched comparisons, LaTeX tables.

The comparison logic is deliberately narrow.  A factor's effect is only estimated
between two cells that differ in *that factor alone* — same checkpoint, same suite,
same task list, same episodes, same max_steps, same preprocessing, same MuJoCo, same
seed.  Mean differences over cells (marginal effects) are reported separately and
labelled as such, because they mix factors when the design is not orthogonal.
"""

from __future__ import annotations

import csv
import dataclasses
import os
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from . import stats as _stats

FACTORS = ("episodes_per_task", "max_steps", "preprocessing", "mujoco_version", "seed")

# Order of the identity tuple in CellMeta.key_without / matrix.Cell.key.
KEY_ORDER = (
    "model",
    "suite",
    "episodes_per_task",
    "max_steps",
    "preprocessing",
    "mujoco_version",
    "seed",
    "tasks",
)


# --------------------------------------------------------------------------- metadata


@dataclasses.dataclass
class CellMeta:
    """A cell reconstructed from its episode records (no matrix file needed)."""

    cell_id: str
    model: str
    suite: str
    episodes_per_task: int
    max_steps: int
    preprocess: str
    mujoco_version: str
    seed: int
    tasks: Tuple[int, ...]

    @classmethod
    def from_records(cls, cell_id: str, records: Sequence[Dict[str, Any]]) -> "CellMeta":
        first = records[0]
        tasks = tuple(sorted({int(r["task_id"]) for r in records}))
        return cls(
            cell_id=cell_id,
            model=first["model"],
            suite=first["suite"],
            episodes_per_task=int(first.get("episodes_per_task") or len(records) // max(1, len(tasks))),
            max_steps=int(first["max_steps"]),
            preprocess=first["preprocess"],
            mujoco_version=str(first["mujoco_ver"]),
            seed=int(first["seed"]),
            tasks=tasks,
        )

    def value(self, factor: str) -> Any:
        return {
            "episodes_per_task": self.episodes_per_task,
            "max_steps": self.max_steps,
            "preprocessing": self.preprocess,
            "mujoco_version": self.mujoco_version,
            "seed": self.seed,
        }[factor]

    def key_without(self, factor: str) -> Tuple[Any, ...]:
        parts = [self.model, self.suite, self.episodes_per_task, self.max_steps,
                 self.preprocess, self.mujoco_version, self.seed, self.tasks]
        del parts[KEY_ORDER.index(factor)]
        return tuple(parts)

    def label(self) -> str:
        return self.cell_id


SUITE_LABELS = {
    "libero_spatial": "Spatial",
    "libero_object": "Object",
    "libero_goal": "Goal",
    "libero_10": "Long",
    "libero_90": "LIBERO-90",
}


def suite_label(suite: str) -> str:
    return SUITE_LABELS.get(suite, suite)


def group_records(records: Iterable[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """Group by cell, one record per episode.

    A re-run episode (``--retry-errors``) appends a second record with the same
    (task, init, seed); the last one wins, so a retried episode is counted once.
    """
    latest: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for record in records:
        cell = record["cell_id"]
        key = "%s|%s|%s" % (record["task_id"], record["init_idx"], record.get("seed"))
        cell_table = latest.setdefault(cell, {})
        previous = cell_table.get(key)
        if previous is not None and previous.get("status", "ok") == "ok" and record.get("status") == "error":
            continue  # keep the successful attempt over a later error
        cell_table[key] = record
    return {cell: list(table.values()) for cell, table in sorted(latest.items())}


# --------------------------------------------------------------------------- summaries


def summarise(
    grouped: Dict[str, List[Dict[str, Any]]],
    reference_levels: Optional[Dict[str, Any]] = None,
    anchor_cell: Optional[str] = None,
    suite_defaults: Optional[Dict[str, int]] = None,
    exclude_cells: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    cells: List[Dict[str, Any]] = []
    metas: Dict[str, CellMeta] = {}

    for cell_id, records in grouped.items():
        usable = [r for r in records if r.get("status", "ok") == "ok"]
        if not usable:
            continue
        meta = CellMeta.from_records(cell_id, usable)
        metas[cell_id] = meta
        n = len(usable)
        k = sum(1 for r in usable if r["success"])
        low, high = _stats.wilson_ci(k, n)
        per_task = _stats.per_task_table(usable)
        walls = [float(r["wall_ms"]) for r in usable if r.get("wall_ms")]
        cells.append(
            {
                "cell_id": cell_id,
                "model": meta.model,
                "suite": meta.suite,
                "episodes_per_task": meta.episodes_per_task,
                "max_steps": meta.max_steps,
                "preprocess": meta.preprocess,
                "mujoco_version": meta.mujoco_version,
                "seed": meta.seed,
                "n_tasks": len(meta.tasks),
                "n": n,
                "k": k,
                "rate": _stats.rate(k, n),
                "rate_pct": round(100.0 * k / n, 2),
                "wilson_lo": round(100 * low, 2),
                "wilson_hi": round(100 * high, 2),
                "cluster_se_pp": _stats.cluster_se_pp(per_task),
                "mde_pp": round(100 * _stats.mde_two_proportions(k / n, n), 2) if n else None,
                "per_task": {str(t): {"k": kn[0], "n": kn[1]} for t, kn in sorted(per_task.items())},
                "wall_ms_mean": round(sum(walls) / len(walls), 1) if walls else None,
                "synthetic": any(bool(r.get("synthetic")) for r in usable),
                "errors": sum(1 for r in records if r.get("status") == "error"),
            }
        )

    comparisons = build_comparisons(
        metas, grouped, reference_levels or {}, suite_defaults or {}, set(exclude_cells or [])
    )
    main_effects = aggregate_main_effects(comparisons)
    return {
        "cells": cells,
        "metas": metas,
        "comparisons": comparisons,
        "main_effects": main_effects,
        "anchor": anchor_cell,
    }


# --------------------------------------------------------------------------- comparisons


def build_comparisons(
    metas: Dict[str, CellMeta],
    grouped: Dict[str, List[Dict[str, Any]]],
    reference_levels: Dict[str, Any],
    suite_defaults: Optional[Dict[str, int]] = None,
    exclude_cells: Optional[set] = None,
) -> List[Dict[str, Any]]:
    """Matched comparisons: two cells that differ in exactly one factor."""
    suite_defaults = suite_defaults or {}
    excluded = set(exclude_cells or set())
    comparisons: List[Dict[str, Any]] = []
    seen: set = set()

    candidates = {cell_id: meta for cell_id, meta in metas.items() if cell_id not in excluded}

    for factor in FACTORS:
        buckets: Dict[Tuple[Any, ...], List[CellMeta]] = {}
        for meta in candidates.values():
            buckets.setdefault(meta.key_without(factor), []).append(meta)
        for group in buckets.values():
            if len(group) < 2:
                continue
            for index_a, meta_a in enumerate(group):
                for meta_b in group[index_a + 1:]:
                    if meta_a.value(factor) == meta_b.value(factor):
                        continue
                    reference = _reference_value(factor, reference_levels, suite_defaults, meta_a.suite)
                    if reference is not None and meta_b.value(factor) == reference:
                        ref, other = meta_b, meta_a
                    else:
                        ref, other = meta_a, meta_b
                    if reference is not None and ref.value(factor) != reference:
                        # a pair of two non-reference levels (e.g. 10 vs 20 episodes) is a
                        # dose-response contrast, not a main effect: keep it out of the
                        # main-effect table so its baseline is unambiguous.
                        continue
                    signature = (factor, ref.cell_id, other.cell_id)
                    if signature in seen:
                        continue
                    seen.add(signature)
                    comparison = compare_cells(factor, ref, other, grouped)
                    if comparison:
                        comparisons.append(comparison)

    order = {factor: index for index, factor in enumerate(FACTORS)}
    comparisons.sort(key=lambda c: (order[c["factor"]], c["ref_cell"], c["cell"]))
    return comparisons


def _reference_value(
    factor: str,
    reference_levels: Dict[str, Any],
    suite_defaults: Dict[str, int],
    suite: str,
) -> Any:
    """Resolve the reference level. max_steps="default" resolves per suite (220/520/...)."""
    reference = reference_levels.get(factor)
    if factor == "max_steps" and reference == "default":
        return suite_defaults.get(suite, reference)
    return reference


def compare_cells(
    factor: str,
    ref: CellMeta,
    other: CellMeta,
    grouped: Dict[str, List[Dict[str, Any]]],
) -> Optional[Dict[str, Any]]:
    """Compare `other` against `ref`: every delta points from the reference level to the new one."""
    records_ref = grouped.get(ref.cell_id, [])
    records_other = grouped.get(other.cell_id, [])
    paired = factor != "seed"

    # rate(level) - rate(reference) on the episodes both cells ran
    pairs = _stats.paired_counts(records_other, records_ref, with_seed=paired)
    if pairs["n_pairs"] == 0:
        return None

    # Paired case: McNemar(b, c) with b = reference-only success, c = level-only success.
    # Unpaired case (the seed factor): a two-proportion z test on the cell totals, and the
    # b/c counts are left empty because there is no shared episode to pair.
    if paired:
        test = _stats.mcnemar(pairs["only_b"], pairs["only_a"])
        p_value = test["p_exact"]
        mcnemar_b, mcnemar_c, chi2_p = test["b"], test["c"], test["p_chi2"]
        test_name = "mcnemar_exact"
    else:
        total_other = _cell_totals(records_other)
        total_ref = _cell_totals(records_ref)
        test = _stats.two_proportion_z(total_ref[0], total_ref[1], total_other[0], total_other[1])
        p_value = test["p"]
        mcnemar_b = mcnemar_c = chi2_p = None
        test_name = "two_proportion_z"

    boot = _stats.cluster_bootstrap_paired(
        _stats.paired_task_table(records_other, records_ref, with_seed=paired)
    )
    logistic = _stats.logistic_effect(records_ref, records_other, with_seed=paired)
    pooled = _stack_with_treatment(records_ref, records_other, with_seed=paired)
    lpm = _stats.lpm_cluster(pooled)

    return {
        "factor": factor,
        "ref_cell": ref.cell_id,
        "cell": other.cell_id,
        "model": ref.model,
        "suite": ref.suite,
        "ref_level": ref.value(factor),
        "level": other.value(factor),
        "n_pairs": pairs["n_pairs"],
        "rate_ref_pct": round(100 * pairs["rate_b"], 2),
        "rate_pct": round(100 * pairs["rate_a"], 2),
        "delta_pp": round(pairs["delta_pp"], 2),
        "ci_lo": round(boot["ci_lo"], 2),
        "ci_hi": round(boot["ci_hi"], 2),
        "test": test_name,
        "mcnemar_b": mcnemar_b,
        "mcnemar_c": mcnemar_c,
        "mcnemar_p": p_value,
        "chi2_p": chi2_p,
        "odds_ratio": round(logistic["odds_ratio"], 3) if logistic["odds_ratio"] == logistic["odds_ratio"] else None,
        "logit_beta": round(logistic["beta"], 4) if logistic["beta"] == logistic["beta"] else None,
        "lpm_pp": round(lpm["beta_pp"], 2) if lpm["beta_pp"] == lpm["beta_pp"] else None,
        "lpm_se_pp": round(lpm["se_pp"], 2) if lpm["se_pp"] == lpm["se_pp"] else None,
        "lpm_p": round(lpm["p"], 4) if lpm["p"] == lpm["p"] else None,
        "n_clusters": lpm.get("n_clusters"),
        "paired": paired,
    }


def _cell_totals(records: Sequence[Dict[str, Any]]) -> Tuple[int, int]:
    usable = [r for r in records if r.get("status", "ok") == "ok"]
    return sum(1 for r in usable if r.get("success")), len(usable)


def _stack_with_treatment(
    records_ref: Sequence[Dict[str, Any]],
    records_other: Sequence[Dict[str, Any]],
    with_seed: bool = True,
) -> List[Dict[str, Any]]:
    """Pool the two cells' paired episodes, marking treatment=1 for the 'other' cell."""

    def index(records):
        table = {}
        for record in records:
            if record.get("status", "ok") != "ok":
                continue
            key = (record["task_id"], record["init_idx"], record["seed"] if with_seed else None)
            table[key] = record
        return table

    a, b = index(records_ref), index(records_other)
    pooled: List[Dict[str, Any]] = []
    for key in sorted(set(a) & set(b)):
        pooled.append(dict(a[key], treatment=0))
        pooled.append(dict(b[key], treatment=1))
    return pooled


def aggregate_main_effects(comparisons: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    buckets: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = {}
    for comparison in comparisons:
        key = (comparison["factor"], str(comparison["level"]), str(comparison["ref_level"]))
        buckets.setdefault(key, []).append(comparison)

    rows: List[Dict[str, Any]] = []
    for _key, group in sorted(buckets.items()):
        deltas = [c["delta_pp"] for c in group]
        p_values = [c["mcnemar_p"] for c in group if c["mcnemar_p"] == c["mcnemar_p"]]
        rows.append(
            {
                "factor": group[0]["factor"],
                "level": group[0]["level"],  # native type: 10 vs "jpeg_center_crop_90"
                "ref_level": group[0]["ref_level"],
                "n_comparisons": len(group),
                "mean_delta_pp": round(sum(deltas) / len(deltas), 2),
                "min_delta_pp": round(min(deltas), 2),
                "max_delta_pp": round(max(deltas), 2),
                "min_mcnemar_p": round(min(p_values), 4) if p_values else None,
                "cells": [c["cell"] for c in group],
                "refs": [c["ref_cell"] for c in group],
                "n_episodes": sum(c["n_pairs"] for c in group),
                "verdict": _verdict(deltas, p_values),
            }
        )
    return rows


VERDICT_LABELS = {
    "positive": "sig. (+)",
    "negative": "sig. (-)",
    "mixed": "mixed",
    "ns": "n.s.",
    "unknown": "n/a",
}


def _verdict(deltas: Sequence[float], p_values: Sequence[float]) -> str:
    """Machine-readable verdict; renderers map it to their language."""
    if not p_values:
        return "unknown"
    significant = [p < 0.05 for p in p_values]
    if any(significant) and all(d > 0 for d in deltas):
        return "positive"
    if any(significant) and all(d < 0 for d in deltas):
        return "negative"
    if any(significant):
        return "mixed"
    return "ns"


# --------------------------------------------------------------------------- MDE


def mde_table(p: float = 0.95) -> List[Dict[str, Any]]:
    rows = []
    for total in (100, 200, 400, 500, 1000, 2000, 4000):
        per_task = total // 10
        rows.append(
            {
                "total_episodes": total,
                "per_task": per_task,
                "mde_pp": round(100 * _stats.mde_two_proportions(p, total), 2),
            }
        )
    return rows


def required_samples(p: float = 0.95) -> List[Dict[str, Any]]:
    rows = []
    for delta in (0.005, 0.01, 0.015, 0.02, 0.03):
        per_group = _stats.required_n_per_group(p, delta)
        rows.append(
            {
                "claimed_delta_pp": round(delta * 100, 1),
                "episodes_per_group": per_group,
                "per_task_single_suite": (per_group // 10) if per_group else None,
            }
        )
    return rows


# --------------------------------------------------------------------------- CSV


def write_csv(path: str, rows: Sequence[Dict[str, Any]], columns: Optional[Sequence[str]] = None) -> None:
    directory = os.path.dirname(os.path.abspath(path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    if not rows:
        with open(path, "w", encoding="utf-8", newline="") as handle:
            handle.write("")
        return
    if columns is None:
        columns = list(rows[0].keys())
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(columns))
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key) for key in columns})


# --------------------------------------------------------------------------- LaTeX


def escape_latex(value: Any) -> str:
    text = str(value)
    for old, new in (
        ("\\", r"\textbackslash{}"),
        ("&", r"\&"),
        ("%", r"\%"),
        ("$", r"\$"),
        ("#", r"\#"),
        ("_", r"\_"),
        ("{", r"\{"),
        ("}", r"\}"),
        ("~", r"\textasciitilde{}"),
        ("^", r"\textasciicircum{}"),
    ):
        text = text.replace(old, new)
    return text


def _fmt(value: Any, digits: int = 1, dash: str = "--") -> str:
    if value is None:
        return dash
    if isinstance(value, float) and value != value:
        return dash
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        return ("%." + str(digits) + "f") % value
    return str(value)


def latex_cell_table(cells: Sequence[Dict[str, Any]]) -> str:
    lines = [
        r"% auto-generated by analyze_causal_effects.py — do not edit by hand",
        r"\begin{table}[t]",
        r"\centering",
        r"\caption{Protocol cells of the controlled reproduction. Each row is one checkpoint "
        r"evaluated under one protocol; $k/n$ is the number of successful episodes over the "
        r"number run, and the interval is Wilson 95\%.}",
        r"\label{tab:causal-cells}",
        r"\small",
        r"\begin{tabular}{@{}lllrrrrrrrr@{}}",
        r"\toprule",
        r"Cell & Model & Suite & $E$/task & Steps & Prep. & MuJoCo & Seed & $k/n$ & \% & 95\% CI \\",
        r"\midrule",
    ]
    for cell in cells:
        prep = "pad" if cell["preprocess"] == "resize_with_pad" else "crop"
        lines.append(
            "%s & %s & %s & %d & %d & %s & %s & %d & %d/%d & %s & [%s, %s] \\\\"
            % (
                escape_latex(cell["cell_id"]),
                escape_latex(cell["model"]),
                escape_latex(suite_label(cell["suite"])),
                cell["episodes_per_task"],
                cell["max_steps"],
                prep,
                escape_latex(cell["mujoco_version"]),
                cell["seed"],
                cell["k"],
                cell["n"],
                _fmt(cell["rate_pct"]),
                _fmt(cell["wilson_lo"]),
                _fmt(cell["wilson_hi"]),
            )
        )
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}", ""]
    return "\n".join(lines)


def latex_main_effects(rows: Sequence[Dict[str, Any]]) -> str:
    lines = [
        r"% auto-generated by analyze_causal_effects.py — do not edit by hand",
        r"\begin{table}[t]",
        r"\centering",
        r"\caption{Main effects of the protocol factors, estimated only between cells that "
        r"differ in that factor alone. $\Delta$ is the success-rate difference in percentage "
        r"points against the reference level; the interval is a task-cluster bootstrap 95\% CI "
        r"and $p$ is the exact McNemar test on paired episodes.}",
        r"\label{tab:causal-main}",
        r"\small",
        r"\begin{tabular}{@{}llrrrrrr@{}}",
        r"\toprule",
        r"Factor & Level & Ref. & cmp. & $\Delta$ pp & range & $p_{\min}$ & Verdict \\",
        r"\midrule",
    ]
    for row in rows:
        lines.append(
            "%s & %s & %s & %d & %s & [%s, %s] & %s & %s \\\\"
            % (
                escape_latex(row["factor"]),
                escape_latex(row["level"]),
                escape_latex(row["ref_level"]),
                row["n_comparisons"],
                _fmt(row["mean_delta_pp"]),
                _fmt(row["min_delta_pp"]),
                _fmt(row["max_delta_pp"]),
                _fmt(row["min_mcnemar_p"], digits=4),
                escape_latex(VERDICT_LABELS.get(row["verdict"], row["verdict"])),
            )
        )
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}", ""]
    return "\n".join(lines)


def latex_pairwise(rows: Sequence[Dict[str, Any]]) -> str:
    lines = [
        r"% auto-generated by analyze_causal_effects.py — do not edit by hand",
        r"\begin{table}[t]",
        r"\centering",
        r"\caption{Matched pairwise comparisons. $\Delta$ is cell minus reference on the same "
        r"episodes; CI is a task-cluster bootstrap; $b/c$ counts the discordant pairs "
        r"($b$: reference only, $c$: cell only); the last column is the cluster-robust linear "
        r"probability model coefficient. $p^{M}$ is the exact McNemar test on paired episodes; "
        r"$p^{Z}$ is a two-proportion $z$ test, used only for the seed factor where the two "
        r"cells share no episode.}",
        r"\label{tab:causal-pairs}",
        r"\small",
        r"\begin{tabular}{@{}llrrrrrrrr@{}}",
        r"\toprule",
        r"Ref. & Cell & $n$ pairs & Ref.\% & Cell\% & $\Delta$ pp & 95\% CI & $b/c$ & $p$ & LPM pp ($p$) \\",
        r"\midrule",
    ]
    for row in rows:
        p_text = _fmt(row["mcnemar_p"], digits=4)
        if row.get("test") == "mcnemar_exact":
            p_text += r"$^{M}$"
        else:
            p_text += r"$^{Z}$"
        discordant = "%d/%d" % (row["mcnemar_b"], row["mcnemar_c"]) if row.get("mcnemar_b") is not None else "--"
        lines.append(
            "%s & %s & %d & %s & %s & %s & [%s, %s] & %s & %s & %s (%s) \\\\"
            % (
                escape_latex(row["ref_cell"]),
                escape_latex(row["cell"]),
                row["n_pairs"],
                _fmt(row["rate_ref_pct"]),
                _fmt(row["rate_pct"]),
                _fmt(row["delta_pp"]),
                _fmt(row["ci_lo"]),
                _fmt(row["ci_hi"]),
                discordant,
                p_text,
                _fmt(row["lpm_pp"]),
                _fmt(row["lpm_p"], digits=3),
            )
        )
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}", ""]
    return "\n".join(lines)


def latex_mde(rows: Sequence[Dict[str, Any]]) -> str:
    lines = [
        r"% auto-generated by analyze_causal_effects.py — do not edit by hand",
        r"\begin{table}[t]",
        r"\centering",
        r"\caption{Minimum detectable difference between two equal groups at $p=0.95$ "
        r"($\alpha=0.05$, power 0.8). A measured difference below this row's value is not "
        r"distinguishable from sampling noise at that sample size.}",
        r"\label{tab:causal-mde}",
        r"\small",
        r"\begin{tabular}{@{}rrr@{}}",
        r"\toprule",
        r"Episodes (4 suites) & per task & MDE (pp) \\",
        r"\midrule",
    ]
    for row in rows:
        lines.append("%d & %d & %s \\\\" % (row["total_episodes"], row["per_task"], _fmt(row["mde_pp"])))
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}", ""]
    return "\n".join(lines)


def latex_bundle() -> str:
    """One file the paper can \\input after the four table files."""
    lines = [
        r"% VLA controlled reproduction — LaTeX bundle",
        r"% Generated by src/analyze_causal_effects.py",
        r"%",
        r"% In main.tex, section \"Toward a causal follow-up\", add:",
        r"%   \input{tables/causal_tables}",
        r"% Requires \usepackage{booktabs} (already loaded in main.tex).",
    ]
    for filename in (
        "from_run_cells.tex",
        "from_run_main_effects.tex",
        "from_run_pairwise.tex",
        "from_run_mde.tex",
    ):
        lines.append(r"\input{tables/%s}" % filename)
    lines.append("")
    return "\n".join(lines)
