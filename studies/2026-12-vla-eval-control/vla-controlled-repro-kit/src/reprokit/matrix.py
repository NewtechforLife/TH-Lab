"""Experiment matrix: loading, validation, expansion and cost estimation.

The matrix file (configs/experiment_matrix.yaml) is the single source of truth for
which cells exist.  Nothing in the runner hard-codes a model, a suite or a level:
a cell is a tuple of controlled factors, and every factor level is declared in the
file with its rationale.

Design rules
------------
* A cell is identified by the tuple of *resolved* factor values, so two cells that
  would produce the same protocol cannot silently coexist.
* "default" max_steps is resolved per suite from the `libero` block; the raw value
  is kept so the card can say "suite default (220)" instead of inventing a number.
* Cost is an estimate from a declared cost model, never a measurement.  Measured
  wall time replaces it after a run (see analyze_causal_effects.py --recalibrate).
"""

from __future__ import annotations

import dataclasses
import datetime as _dt
import os
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import yaml

MATRIX_FILENAME = "experiment_matrix.yaml"

PREPROCESS_LEVELS = ("resize_with_pad", "jpeg_center_crop_90")
FACTOR_NAMES = (
    "episodes_per_task",
    "max_steps",
    "preprocessing",
    "mujoco_version",
    "seed",
)

# Factor name -> Cell attribute holding its value.
FACTOR_ATTR = {
    "episodes_per_task": "episodes_per_task",
    "max_steps": "max_steps",
    "preprocessing": "preprocess",
    "mujoco_version": "mujoco_version",
    "seed": "seed",
}

_SHORT = {
    "pi05_libero": "pi05",
    "openvla_oft_libero_spatial": "oft",
    "smolvla_libero": "smolvla",
    "mock": "mock",
}
_SUITE_SHORT = {
    "libero_spatial": "sp",
    "libero_object": "ob",
    "libero_goal": "gl",
    "libero_10": "l10",
    "libero_90": "l90",
}


class MatrixError(ValueError):
    """Raised when the matrix file is inconsistent or a cell is invalid."""


# --------------------------------------------------------------------------- cell


@dataclasses.dataclass(frozen=True)
class Cell:
    """One protocol cell: a checkpoint evaluated under one fixed protocol."""

    id: str
    model: str
    suite: str
    episodes_per_task: int
    max_steps: Any  # int or "default"
    preprocess: str
    mujoco_version: str
    seed: int
    tasks: Optional[Tuple[int, ...]] = None
    note: str = ""
    grid: str = "core"
    role: str = "factor"  # "factor" | "validation" (validation cells sit outside the ablation)

    # -- resolution ---------------------------------------------------------
    def resolved_max_steps(self, matrix: Dict[str, Any]) -> int:
        if self.max_steps == "default":
            return int(matrix["libero"]["suites"][self.suite]["default_max_steps"])
        return int(self.max_steps)

    def max_steps_source(self) -> str:
        return "suite_default" if self.max_steps == "default" else "explicit"

    def n_tasks(self, matrix: Dict[str, Any]) -> int:
        if self.tasks is not None:
            return len(self.tasks)
        return int(matrix["libero"]["suites"][self.suite]["n_tasks"])

    def task_ids(self, matrix: Dict[str, Any]) -> List[int]:
        if self.tasks is not None:
            return list(self.tasks)
        return list(range(self.n_tasks(matrix)))

    def n_episodes(self, matrix: Dict[str, Any]) -> int:
        return self.n_tasks(matrix) * self.episodes_per_task

    def render_res(self, matrix: Dict[str, Any]) -> int:
        return int(matrix["libero"]["render_res"])

    # -- identity -----------------------------------------------------------
    def factor_value(self, factor: str) -> Any:
        value = getattr(self, FACTOR_ATTR[factor])
        if factor == "max_steps" and value == "default":
            # identity uses the raw value: "default" and an explicit 220 are
            # different protocol *declarations* even though they resolve equal.
            return "default"
        return value

    def key(self, matrix: Dict[str, Any]) -> Tuple[Any, ...]:
        """Fully resolved identity: two cells with the same key are the same protocol."""
        return (
            self.model,
            self.suite,
            self.episodes_per_task,
            self.resolved_max_steps(matrix),
            self.preprocess,
            self.mujoco_version,
            self.seed,
            tuple(self.task_ids(matrix)),
        )

    def key_without(self, factor: str, matrix: Dict[str, Any]) -> Tuple[Any, ...]:
        """Identity with one factor removed, used for matched (OFAT) comparisons."""
        parts = list(self.key(matrix))
        index = ["model", "suite", "episodes_per_task", "max_steps",
                 "preprocessing", "mujoco_version", "seed", "tasks"].index(FACTOR_ATTR[factor])
        del parts[index]
        return tuple(parts)

    # -- serialisation ------------------------------------------------------
    def to_dict(self, matrix: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "cell_id": self.id,
            "grid": self.grid,
            "model": self.model,
            "backend": matrix["models"][self.model]["backend"],
            "suite": self.suite,
            "episodes_per_task": self.episodes_per_task,
            "max_steps": self.max_steps,
            "max_steps_resolved": self.resolved_max_steps(matrix),
            "max_steps_source": self.max_steps_source(),
            "preprocess": self.preprocess,
            "mujoco_version": self.mujoco_version,
            "seed": self.seed,
            "tasks": self.task_ids(matrix),
            "n_tasks": self.n_tasks(matrix),
            "n_episodes": self.n_episodes(matrix),
            "note": self.note,
        }


# --------------------------------------------------------------------------- load


def load(matrix_path: Optional[str] = None) -> Dict[str, Any]:
    """Read and structurally validate the matrix file."""
    if matrix_path is None:
        # <kit>/src/reprokit/matrix.py -> <kit>/configs/experiment_matrix.yaml
        kit_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        matrix_path = os.path.join(kit_root, "configs", MATRIX_FILENAME)
    with open(matrix_path, "r", encoding="utf-8") as handle:
        matrix = yaml.safe_load(handle)
    validate_matrix(matrix)
    matrix["_path"] = os.path.abspath(matrix_path)
    return matrix


def validate_matrix(matrix: Dict[str, Any]) -> None:
    for block in ("libero", "factors", "models", "cost_model", "core_ablation"):
        if block not in matrix:
            raise MatrixError("missing required block: %s" % block)

    suites = matrix["libero"]["suites"]
    for name, spec in suites.items():
        for field in ("n_tasks", "default_max_steps"):
            if field not in spec:
                raise MatrixError("suite %s missing %s" % (name, field))

    for name, model in matrix["models"].items():
        if "backend" not in model:
            raise MatrixError("model %s missing backend" % name)
        if model["backend"] not in ("openpi", "oft", "smolvla", "mock"):
            raise MatrixError("model %s has unknown backend %s" % (name, model["backend"]))
        if "checkpoint" not in model and model["backend"] != "mock":
            raise MatrixError("model %s has no checkpoint" % name)
        if "checkpoint_source" not in model and model["backend"] != "mock":
            raise MatrixError("model %s has no checkpoint_source (provenance is mandatory)" % name)

    declared = set(matrix["factors"]["mujoco_version"]["levels"])
    for cell in _raw_cells(matrix, "core"):
        if cell.get("role") == "validation":
            continue
        if cell.get("mujoco_version") and cell["mujoco_version"] not in declared:
            raise MatrixError(
                "cell %s uses mujoco %s outside factors.mujoco_version.levels %s"
                % (cell.get("id"), cell["mujoco_version"], sorted(declared))
            )


def _raw_cells(matrix: Dict[str, Any], grid: str) -> List[Dict[str, Any]]:
    if grid == "core":
        return list(matrix["core_ablation"]["cells"])
    if grid == "smoke":
        return list(matrix["smoke"]["cells"])
    raise MatrixError("no raw cell list for grid %r" % grid)


# --------------------------------------------------------------------------- expand


def _cell_from_raw(
    raw: Dict[str, Any],
    defaults: Dict[str, Any],
    matrix: Dict[str, Any],
    grid: str,
) -> Cell:
    merged = dict(defaults)
    merged.update({k: v for k, v in raw.items() if k != "id"})
    if "id" not in raw:
        raise MatrixError("cell without id: %r" % (raw,))

    tasks = merged.get("tasks")
    tasks_tuple = tuple(int(t) for t in tasks) if tasks is not None else None

    cell = Cell(
        id=str(raw["id"]),
        model=str(merged["model"]),
        suite=str(merged["suite"]),
        episodes_per_task=int(merged["episodes_per_task"]),
        max_steps=merged.get("max_steps", "default"),
        preprocess=str(merged.get("preprocess", "resize_with_pad")),
        mujoco_version=str(merged.get("mujoco_version", "3.2.6")),
        seed=int(merged.get("seed", 0)),
        tasks=tasks_tuple,
        note=str(raw.get("note", "")),
        grid=grid,
        role=str(raw.get("role", merged.get("role", "factor"))),
    )
    validate_cell(cell, matrix)
    return cell


def validate_cell(cell: Cell, matrix: Dict[str, Any]) -> None:
    if cell.model not in matrix["models"]:
        raise MatrixError("cell %s: unknown model %r" % (cell.id, cell.model))
    if cell.suite not in matrix["libero"]["suites"]:
        raise MatrixError("cell %s: unknown suite %r" % (cell.id, cell.suite))
    if cell.preprocess not in PREPROCESS_LEVELS:
        raise MatrixError(
            "cell %s: preprocess must be one of %s (got %r)"
            % (cell.id, list(PREPROCESS_LEVELS), cell.preprocess)
        )
    max_init = int(matrix["libero"]["init_states"]["per_task"])
    if not 1 <= cell.episodes_per_task <= max_init:
        raise MatrixError(
            "cell %s: episodes_per_task=%s outside 1..%d (LIBERO ships %d initial states per task)"
            % (cell.id, cell.episodes_per_task, max_init, max_init)
        )
    if cell.max_steps != "default" and int(cell.max_steps) < 1:
        raise MatrixError("cell %s: max_steps must be a positive int or 'default'" % cell.id)
    if cell.tasks is not None:
        n = int(matrix["libero"]["suites"][cell.suite]["n_tasks"])
        bad = [t for t in cell.tasks if t < 0 or t >= n]
        if bad:
            raise MatrixError("cell %s: tasks %s outside 0..%d" % (cell.id, bad, n - 1))
    if not cell.id:
        raise MatrixError("cell without id")


def expand(
    matrix: Dict[str, Any],
    grid: str = "core",
    only: Optional[Sequence[str]] = None,
    model: Optional[str] = None,
    suite: Optional[str] = None,
) -> List[Cell]:
    """Expand a grid into cells, optionally filtered."""
    if grid == "core":
        section = matrix["core_ablation"]
        defaults = dict(section.get("defaults") or {})
        cells = [_cell_from_raw(raw, defaults, matrix, "core") for raw in section["cells"]]
    elif grid == "smoke":
        defaults = dict(matrix["core_ablation"].get("defaults") or {})
        defaults.update({"preprocess": "resize_with_pad", "mujoco_version": "3.2.6", "seed": 0})
        cells = [_cell_from_raw(raw, defaults, matrix, "smoke") for raw in matrix["smoke"]["cells"]]
    elif grid == "full":
        cells = _expand_product(matrix, matrix["full_grid"], "full")
    elif grid in ("A", "B", "C"):
        cells = _expand_product(matrix, matrix["full_grid"]["staged"][grid], "full")
    else:
        raise MatrixError("unknown grid %r (core|full|A|B|C|smoke)" % grid)

    if only:
        wanted = [c for token in only for c in token.split(",") if c]
        known = {c.id for c in cells}
        missing = [w for w in wanted if w not in known]
        if missing:
            raise MatrixError("unknown cell id(s): %s (known: %s)" % (missing, sorted(known)))
        cells = [c for c in cells if c.id in set(wanted)]

    if model:
        cells = [c for c in cells if c.model == model]
    if suite:
        cells = [c for c in cells if c.suite == suite]

    _check_unique(cells, matrix)
    if not cells:
        raise MatrixError("no cell selected")
    return cells


def _expand_product(matrix: Dict[str, Any], spec: Dict[str, Any], grid: str) -> List[Cell]:
    import itertools

    keys = [
        "models",
        "suites",
        "episodes_per_task",
        "max_steps",
        "preprocessing",
        "mujoco_version",
        "seed",
    ]
    for key in keys:
        if key not in spec:
            raise MatrixError("full grid section missing axis %r" % key)

    cells: List[Cell] = []
    seen: Dict[Tuple[Any, ...], str] = {}
    collapsed: List[Tuple[str, str]] = []

    for model, suite, episodes, steps, preprocess, mujoco, seed in itertools.product(
        spec["models"], spec["suites"], spec["episodes_per_task"], spec["max_steps"],
        spec["preprocessing"], spec["mujoco_version"], spec["seed"],
    ):
        cell_id = "F-%s-%s-e%s-n%s-p%s-j%s-s%s" % (
            _SHORT.get(model, model), _SUITE_SHORT.get(suite, suite),
            episodes, steps, "pad" if preprocess == "resize_with_pad" else "crop",
            mujoco, seed,
        )
        cell = Cell(
            id=cell_id,
            model=model,
            suite=suite,
            episodes_per_task=int(episodes),
            max_steps=steps,
            preprocess=preprocess,
            mujoco_version=str(mujoco),
            seed=int(seed),
            grid=grid,
        )
        validate_cell(cell, matrix)
        key = cell.key(matrix)
        if key in seen:
            # "default" and an explicit value that resolves to the same number (e.g.
            # libero_10 default 520 vs the 520 arm) are one protocol, not two.
            collapsed.append((seen[key], cell_id))
            continue
        seen[key] = cell_id
        cells.append(cell)

    matrix.setdefault("_grid_notes", {})[grid] = {
        "product_size": len(cells) + len(collapsed),
        "deduplicated": len(cells),
        "collapsed": collapsed,
    }
    return cells


def _check_unique(cells: Iterable[Cell], matrix: Dict[str, Any]) -> None:
    ids = [c.id for c in cells]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        raise MatrixError("duplicate cell ids: %s" % sorted(duplicates))

    keys: Dict[Tuple[Any, ...], str] = {}
    for cell in cells:
        key = cell.key(matrix)
        if key in keys:
            raise MatrixError(
                "cells %s and %s describe the same protocol %r — keep one"
                % (keys[key], cell.id, key)
            )
        keys[key] = cell.id


# --------------------------------------------------------------------------- cost


def estimate_cell(cell: Cell, matrix: Dict[str, Any]) -> Dict[str, Any]:
    """Estimated wall seconds for one cell from the declared (estimated) cost model."""
    cost = matrix["cost_model"]
    model_cost = cost["policy_seconds_per_env_step"].get(cell.model)
    if model_cost is None:
        raise MatrixError("cost_model has no entry for model %r" % cell.model)

    max_steps = cell.resolved_max_steps(matrix)
    settle = int(matrix["libero"]["settle_steps"])
    steps_expected = max(1, int(round(cost["expected_steps_fraction"] * max_steps)))
    per_episode = (
        settle * cost["sim_seconds_per_env_step"]
        + steps_expected * (model_cost + cost["sim_seconds_per_env_step"])
        + cost["episode_overhead_s"]
    )
    per_task = cost["env_build_s_per_task"] + cell.episodes_per_task * per_episode
    total = cell.n_tasks(matrix) * per_task

    return {
        "policy_s_per_step": model_cost,
        "expected_steps": steps_expected,
        "s_per_episode": round(per_episode, 2),
        "s_per_task": round(per_task, 2),
        "total_s": round(total, 1),
        "total_gpu_hours": round(total / 3600.0, 2),
        "estimated": True,
        "assumption": "A100-80GB, 1 GPU, cost_model in matrix (ESTIMATE — recalibrate from wall_ms)",
    }


def group_by_mujoco(cells: Sequence[Cell]) -> Dict[str, List[Cell]]:
    """Cells grouped by MuJoCo version: one container build per group."""
    groups: Dict[str, List[Cell]] = {}
    for cell in cells:
        groups.setdefault(cell.mujoco_version, []).append(cell)
    return {version: groups[version] for version in sorted(groups)}


# --------------------------------------------------------------------------- plan


def build_plan(
    matrix: Dict[str, Any],
    cells: Sequence[Cell],
    run_id: Optional[str] = None,
    backend_override: Optional[str] = None,
) -> Dict[str, Any]:
    """A machine-readable plan: every cell, its protocol, cost and reference command."""
    if run_id is None:
        run_id = "%s-%s" % (
            matrix["matrix_id"],
            _dt.datetime.now().strftime("%Y%m%dT%H%M%S"),
        )

    cell_dicts = []
    for cell in cells:
        model = matrix["models"][cell.model]
        entry = cell.to_dict(matrix)
        entry["estimate"] = estimate_cell(cell, matrix)
        entry["backend_effective"] = backend_override or model["backend"]
        entry["checkpoint"] = model.get("checkpoint")
        entry["upstream_command"] = _render_command(model.get("upstream_command"), cell, matrix)
        entry["synthetic"] = (backend_override or model["backend"]) == "mock"
        cell_dicts.append(entry)

    groups = {
        version: {
            "cells": [c.id for c in group],
            "n_episodes": sum(c.n_episodes(matrix) for c in group),
            "est_gpu_hours": round(sum(estimate_cell(c, matrix)["total_gpu_hours"] for c in group), 2),
        }
        for version, group in group_by_mujoco(cells).items()
    }

    total_episodes = sum(c.n_episodes(matrix) for c in cells)
    total_hours = round(sum(e["estimate"]["total_gpu_hours"] for e in cell_dicts), 2)

    return {
        "plan_version": "1",
        "run_id": run_id,
        "matrix_id": matrix["matrix_id"],
        "matrix_path": matrix.get("_path"),
        "grid": cells[0].grid,
        "created": _dt.datetime.now().isoformat(timespec="seconds"),
        "libero_commit": matrix["libero"]["commit"],
        "n_cells": len(cells),
        "n_episodes": total_episodes,
        "est_gpu_hours": total_hours,
        "by_mujoco": groups,
        "cells": cell_dicts,
        "warnings": _plan_warnings(cells, matrix),
    }


def _render_command(spec: Optional[Dict[str, str]], cell: Cell, matrix: Dict[str, Any]) -> Dict[str, str]:
    """Render the upstream reference command for a cell (verification aid, not executed)."""
    if not spec:
        return {}
    model = matrix["models"][cell.model]
    values = {
        "checkpoint": model.get("checkpoint") or "<checkpoint>",
        "suite": cell.suite,
        "episodes": cell.episodes_per_task,
        "seed": cell.seed,
        "max_steps": cell.resolved_max_steps(matrix),
        "preprocess": cell.preprocess,
    }
    return {name: template.format(**values) for name, template in spec.items()}


def _plan_warnings(cells: Sequence[Cell], matrix: Dict[str, Any]) -> List[str]:
    warnings: List[str] = []
    versions = sorted({c.mujoco_version for c in cells})
    if len(versions) > 1:
        warnings.append(
            "cells span %d MuJoCo versions (%s): build one image per version "
            "(`MUJOCO_VERSION=<v>`) and never mix them in one container." % (len(versions), ", ".join(versions))
        )
    if any(c.max_steps == "default" for c in cells):
        resolved = sorted({c.resolved_max_steps(matrix) for c in cells if c.max_steps == "default"})
        warnings.append("'default' max_steps resolves per suite to %s for the selected cells." % resolved)
    if any(c.preprocess != matrix["models"][c.model].get("official_preprocess") for c in cells):
        swapped = [c.id for c in cells if c.preprocess != matrix["models"][c.model].get("official_preprocess")]
        warnings.append(
            "cells %s apply a preprocessing that differs from the checkpoint's own training pipeline; "
            "that is the point of the factor, but the deviation must be listed in the card." % swapped
        )
    return warnings
