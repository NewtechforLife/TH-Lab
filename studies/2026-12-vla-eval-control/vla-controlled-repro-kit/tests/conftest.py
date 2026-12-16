"""Shared test fixtures: path setup and synthetic episode-log builders."""

from __future__ import annotations

import json
import os
import sys

import pytest

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(KIT_ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)


def write_jsonl(path: str, records) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return path


def episode(
    cell_id: str,
    model: str,
    suite: str,
    task_id: int,
    init_idx: int,
    seed: int,
    success: bool,
    *,
    max_steps: int = 220,
    preprocess: str = "resize_with_pad",
    mujoco_ver: str = "3.2.6",
    episodes_per_task: int = 50,
    run_id: str = "TEST-RUN",
    steps_taken: int = 120,
    wall_ms: float = 1000.0,
    synthetic: bool = True,
    status: str = "ok",
):
    return {
        "schema_version": "1.0",
        "cell_id": cell_id,
        "run_id": run_id,
        "model": model,
        "suite": suite,
        "task_id": task_id,
        "episode_idx": init_idx,
        "init_idx": init_idx,
        "seed": seed,
        "episodes_per_task": episodes_per_task,
        "max_steps": max_steps,
        "max_steps_source": "suite_default" if max_steps == 220 else "explicit",
        "settle_steps": 10,
        "preprocess": preprocess,
        "render_res": 256,
        "policy_input_res": 224,
        "mujoco_ver": mujoco_ver,
        "steps_taken": steps_taken,
        "success": bool(success),
        "wall_ms": wall_ms,
        "status": status,
        "synthetic": synthetic,
        "backend": "mock" if synthetic else "openpi",
        "grid": "core",
    }


@pytest.fixture
def kit_root() -> str:
    return KIT_ROOT


@pytest.fixture
def matrix():
    from reprokit import matrix as matrix_module

    return matrix_module.load()
