"""The episode loop: run a cell, resume after an interruption, write the card.

One cell = one checkpoint under one fixed protocol.  Episodes are written to
`<run>/episodes/<cell>.jsonl` one line at a time and flushed, so a killed process loses
at most the episode in flight.  `--resume` (the default) skips every episode key that
already exists in that file.
"""

from __future__ import annotations

import datetime as _dt
import os
import sys
import time
import traceback
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from . import backends, card as card_module, fingerprint, schema


class RunError(RuntimeError):
    pass


# --------------------------------------------------------------------------- paths


class RunPaths:
    def __init__(self, root: str):
        self.root = os.path.abspath(root)
        self.episodes = os.path.join(self.root, "episodes")
        self.cards = os.path.join(self.root, "cards")
        self.logs = os.path.join(self.root, "logs")
        self.plan = os.path.join(self.root, "plan.json")

    def ensure(self) -> None:
        for directory in (self.root, self.episodes, self.cards, self.logs):
            os.makedirs(directory, exist_ok=True)

    def episode_log(self, cell_id: str) -> str:
        return os.path.join(self.episodes, "%s.jsonl" % cell_id)

    def card_path(self, cell_id: str) -> str:
        return os.path.join(self.cards, "%s.reproducibility_card.yaml" % cell_id)

    def cell_log(self, cell_id: str) -> str:
        return os.path.join(self.logs, "%s.log" % cell_id)

    def backup_episode_log(self, cell_id: str) -> Optional[str]:
        """Move an existing episode log aside before a --no-resume rerun.

        The original is kept next to the new log; nothing is deleted, and the new log
        cannot contain two records for the same episode.
        """
        path = self.episode_log(cell_id)
        if not os.path.exists(path):
            return None
        stamp = _dt.datetime.now().strftime("%Y%m%dT%H%M%S")
        target = "%s.bak-%s" % (path, stamp)
        os.replace(path, target)
        return target


# --------------------------------------------------------------------------- ledger


class Ledger:
    """What has already been done in this run directory."""

    def __init__(self, paths: RunPaths):
        self.paths = paths
        self._records: Dict[str, List[Dict[str, Any]]] = {}

    def load_cell(self, cell_id: str) -> List[Dict[str, Any]]:
        if cell_id in self._records:
            return self._records[cell_id]
        path = self.paths.episode_log(cell_id)
        if os.path.exists(path):
            removed = schema.repair_truncated_tail(path)
            if removed:
                print("  [%s] dropped %d bytes of a half-written final line before resuming"
                      % (cell_id, removed), flush=True)
        records = schema.read_jsonl(path, tolerate_truncated_tail=True) if os.path.exists(path) else []
        self._records[cell_id] = records
        return records

    def done_keys(self, cell_id: str, retry_errors: bool = False) -> set:
        keys = set()
        for record in self.load_cell(cell_id):
            if retry_errors and record.get("status") == "error":
                continue
            keys.add(schema.episode_key(record))
        return keys

    def append(self, cell_id: str, record: Dict[str, Any]) -> None:
        schema.append_jsonl(self.paths.episode_log(cell_id), record)
        self._records.setdefault(cell_id, []).append(record)


# --------------------------------------------------------------------------- episode


def run_episode(
    *,
    adapter,
    env,
    cell,
    matrix: Dict[str, Any],
    run_id: str,
    task_id: int,
    episode_idx: int,
    init_state,
    fingerprint_data: Dict[str, Any],
    backend: str,
) -> Dict[str, Any]:
    """Run one episode and return its log record. Never raises for environment errors."""
    max_steps = cell.resolved_max_steps(matrix)
    settle = int(matrix["libero"]["settle_steps"])
    dummy = list(matrix["libero"]["dummy_action"])

    truth = backends.mock_outcome(cell, matrix, task_id, episode_idx) if backend == "mock" else None
    budget = max_steps if truth is None else min(max_steps, truth["steps_taken"])

    started = _dt.datetime.now()
    started_perf = time.perf_counter()
    adapter.reset()
    obs = env.reset_to(init_state)

    steps_taken = 0
    success = False
    status = "ok"
    error_text = None

    try:
        for _ in range(settle):
            obs, _reward, _done, _info = env.step(dummy)

        while steps_taken < budget:
            action = adapter.act(obs, env.task_description)
            obs, _reward, done, _info = env.step(np.asarray(action, dtype=np.float64).tolist())
            steps_taken += 1
            if done:
                success = True
                break
        if truth is not None:
            success = bool(truth["success"])
    except Exception as error:  # a broken episode must not kill the cell
        status = "error"
        error_text = "%s: %s" % (type(error).__name__, error)
        traceback.print_exc(file=sys.stderr)

    wall_ms = (time.perf_counter() - started_perf) * 1000.0
    meta = adapter.meta() if hasattr(adapter, "meta") else {}

    record = schema.make_record(
        cell_id=cell.id,
        run_id=run_id,
        model=cell.model,
        suite=cell.suite,
        task_id=task_id,
        episode_idx=episode_idx,
        init_idx=episode_idx,  # prefix slice of the 50 official initial states
        seed=cell.seed,
        max_steps=max_steps,
        preprocess=cell.preprocess,
        mujoco_ver=cell.mujoco_version,
        steps_taken=steps_taken,
        success=success,
        wall_ms=wall_ms,
        status=status,
        error=error_text,
        grid=cell.grid,
        backend=backend,
        matrix_id=matrix["matrix_id"],
        model_repo=matrix["models"][cell.model].get("repo"),
        checkpoint=matrix["models"][cell.model].get("checkpoint"),
        model_revision=meta.get("model_revision"),
        task_name=env.task_name,
        init_state_source="LIBERO official .pruned_init (prefix slice)",
        episodes_per_task=cell.episodes_per_task,
        max_steps_source=cell.max_steps_source(),
        settle_steps=settle,
        render_res=cell.render_res(matrix),
        policy_input_res=meta.get("policy_input_res"),
        action_horizon=meta.get("action_horizon"),
        replan_steps=meta.get("replan_steps"),
        control_mode=meta.get("control_mode"),
        preprocess_impl=meta.get("preprocess_impl"),
        policy_ms_total=round(float(getattr(adapter, "policy_ms_total", 0.0)), 3),
        policy_ms_per_call=(
            round(float(getattr(adapter, "policy_ms_total", 0.0)) / max(1, int(getattr(adapter, "n_calls", 0))), 3)
            if getattr(adapter, "n_calls", 0)
            else None
        ),
        n_policy_calls=int(getattr(adapter, "n_calls", 0)),
        synthetic=(backend == "mock"),
        host=fingerprint_data.get("host"),
        gpu=fingerprint_data.get("gpu"),
        python=fingerprint_data.get("python"),
        torch=fingerprint_data.get("torch"),
        transformers=fingerprint_data.get("transformers"),
        jax=fingerprint_data.get("jax"),
        robosuite_ver=fingerprint_data.get("robosuite"),
        code_commit=fingerprint_data.get("code_commit"),
        started_at=started.isoformat(timespec="seconds"),
        finished_at=_dt.datetime.now().isoformat(timespec="seconds"),
    )
    return record


# --------------------------------------------------------------------------- cell


def run_cell(
    cell,
    matrix: Dict[str, Any],
    plan: Dict[str, Any],
    paths: RunPaths,
    options: Dict[str, Any],
) -> Dict[str, Any]:
    """Run (or resume) one cell. Returns a summary dict."""
    run_id = plan["run_id"]
    backend = options.get("backend_override") or matrix["models"][cell.model]["backend"]

    if not options.get("resume", True):
        backup = paths.backup_episode_log(cell.id)
        if backup:
            print("  [%s] --no-resume: previous log kept at %s" % (cell.id, backup), flush=True)

    ledger = Ledger(paths)
    done = ledger.done_keys(cell.id, retry_errors=bool(options.get("retry_errors")))

    if backend != "mock" and not options.get("skip_mujoco_check"):
        fingerprint.require_mujoco_version(cell.mujoco_version)

    log_handle = open(paths.cell_log(cell.id), "a", encoding="utf-8")

    def log(message: str) -> None:
        line = "[%s] %s" % (_dt.datetime.now().strftime("%H:%M:%S"), message)
        print(line, flush=True)
        log_handle.write(line + "\n")
        log_handle.flush()

    log("cell %s | model=%s suite=%s episodes=%d max_steps=%s(%s) preprocess=%s mujoco=%s seed=%d backend=%s"
        % (cell.id, cell.model, cell.suite, cell.episodes_per_task, cell.max_steps,
           cell.resolved_max_steps(matrix), cell.preprocess, cell.mujoco_version, cell.seed, backend))

    model_entry = matrix["models"][cell.model]
    adapter = backends.create_adapter(model_entry, cell, dict(options, backend_override=backend))
    env = backends.create_environment(cell, matrix, cell.seed, backend)
    fingerprint_data = fingerprint.collect()

    started = time.perf_counter()
    n_new = 0
    n_skipped = 0
    n_error = 0
    max_episodes = options.get("max_episodes")

    try:
        for task_id in cell.task_ids(matrix):
            env.open(task_id)
            states = env.init_states(task_id)
            for episode_idx in range(cell.episodes_per_task):
                if max_episodes is not None and n_new >= max_episodes:
                    break
                key = "%d|%d|%d" % (task_id, episode_idx, cell.seed)
                if key in done:
                    n_skipped += 1
                    continue
                record = run_episode(
                    adapter=adapter,
                    env=env,
                    cell=cell,
                    matrix=matrix,
                    run_id=run_id,
                    task_id=task_id,
                    episode_idx=episode_idx,
                    init_state=states[episode_idx],
                    fingerprint_data=fingerprint_data,
                    backend=backend,
                )
                ledger.append(cell.id, record)
                n_new += 1
                if record.get("status") == "error":
                    n_error += 1
                    if options.get("max_errors") and n_error >= int(options["max_errors"]):
                        log("stopping after %d errors (--max-errors)" % n_error)
                        raise RunError("too many episode errors")
                if n_new % 10 == 0:
                    log("  %d new episodes (%d skipped)" % (n_new, n_skipped))
            if max_episodes is not None and n_new >= max_episodes:
                break
    finally:
        adapter.close()
        env.close()

    elapsed = time.perf_counter() - started
    records = ledger.load_cell(cell.id)
    summary = summarise_cell(cell, records)
    summary.update({"new_episodes": n_new, "skipped": n_skipped, "errors": n_error,
                    "elapsed_s": round(elapsed, 1)})
    log("cell %s done: %d/%d ok (%.1f%%) | new=%d skipped=%d errors=%d | %.1fs"
        % (cell.id, summary["k"], summary["n"], 100 * summary["rate"], n_new, n_skipped, n_error, elapsed))

    try:
        if not options.get("no_card"):
            card_payload = card_module.build_card(
                cell, matrix, plan, records, extra=options.get("card_extra")
            )
            card_module.write_card(paths.card_path(cell.id), card_payload)
            log("card written: %s" % paths.card_path(cell.id))
    finally:
        log_handle.close()
    return summary


def summarise_cell(cell, records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    usable = [r for r in records if r.get("status", "ok") == "ok"]
    n = len(usable)
    k = sum(1 for r in usable if r.get("success"))
    per_task: Dict[str, Dict[str, int]] = {}
    walls = [float(r["wall_ms"]) for r in usable if r.get("wall_ms")]
    for record in usable:
        bucket = per_task.setdefault(str(record["task_id"]), {"k": 0, "n": 0})
        bucket["n"] += 1
        bucket["k"] += 1 if record.get("success") else 0
    return {
        "cell_id": cell.id,
        "model": cell.model,
        "suite": cell.suite,
        "episodes_per_task": cell.episodes_per_task,
        "max_steps": cell.max_steps,
        "preprocess": cell.preprocess,
        "mujoco_version": cell.mujoco_version,
        "seed": cell.seed,
        "n": n,
        "k": k,
        "rate": (k / n) if n else 0.0,
        "per_task": per_task,
        "wall_ms_mean": round(float(np.mean(walls)), 1) if walls else None,
        "errors_in_file": sum(1 for r in records if r.get("status") == "error"),
        "synthetic": any(bool(r.get("synthetic")) for r in records),
    }


# --------------------------------------------------------------------------- driver


def run(
    cells: Sequence[Any],
    matrix: Dict[str, Any],
    plan: Dict[str, Any],
    out_root: str,
    options: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    options = options or {}
    paths = RunPaths(out_root)
    paths.ensure()
    schema.write_json(paths.plan, plan)

    snapshot = os.path.join(paths.root, "matrix_snapshot.yaml")
    if matrix.get("_path") and not os.path.exists(snapshot):
        with open(matrix["_path"], "r", encoding="utf-8") as source, open(snapshot, "w", encoding="utf-8") as target:
            target.write(source.read())

    results = []
    for index, cell in enumerate(cells, 1):
        print("\n=== [%d/%d] cell %s ===" % (index, len(cells), cell.id), flush=True)
        results.append(run_cell(cell, matrix, plan, paths, options))

    summary = {
        "run_id": plan["run_id"],
        "grid": plan["grid"],
        "n_cells": len(results),
        "n_episodes": sum(r["n"] for r in results),
        "k": sum(r["k"] for r in results),
        "rate": (sum(r["k"] for r in results) / sum(r["n"] for r in results)) if results else 0.0,
        "cells": results,
        "synthetic": any(r.get("synthetic") for r in results),
        "finished": _dt.datetime.now().isoformat(timespec="seconds"),
    }
    schema.write_json(os.path.join(paths.root, "summary.json"), summary)
    return summary
