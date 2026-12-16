"""Episode log records: construction, validation and JSONL I/O.

The on-disk contract is schema/episode_log.schema.json.  This module implements the
same rules without a jsonschema dependency so the kit runs on a bare CPU box, and
tests assert that the two agree.
"""

from __future__ import annotations

import hashlib
import json
import os
from typing import Any, Dict, Iterable, Iterator, List, Sequence

SCHEMA_VERSION = "1.0"

REQUIRED_FIELDS: Sequence[str] = (
    "schema_version",
    "cell_id",
    "run_id",
    "model",
    "suite",
    "task_id",
    "init_idx",
    "seed",
    "max_steps",
    "preprocess",
    "mujoco_ver",
    "steps_taken",
    "success",
    "wall_ms",
)

ENUMS = {
    "backend": {"openpi", "oft", "smolvla", "mock"},
    "preprocess": {"resize_with_pad", "jpeg_center_crop_90"},
    "status": {"ok", "error", "aborted"},
    "grid": {"core", "full", "smoke", "custom"},
    "max_steps_source": {"suite_default", "explicit"},
}

INT_FIELDS = (
    "task_id", "init_idx", "seed", "max_steps", "steps_taken",
    "episode_idx", "episodes_per_task", "settle_steps", "render_res",
    "policy_input_res", "n_policy_calls", "action_horizon", "replan_steps",
)

FLOAT_FIELDS = ("wall_ms", "policy_ms_total", "policy_ms_per_call")

MAX_INIT_STATES = 50  # LIBERO ships 50 initial states per task


class SchemaError(ValueError):
    """A log record does not satisfy schema/episode_log.schema.json."""


def make_record(
    *,
    cell_id: str,
    run_id: str,
    model: str,
    suite: str,
    task_id: int,
    episode_idx: int,
    init_idx: int,
    seed: int,
    max_steps: int,
    preprocess: str,
    mujoco_ver: str,
    steps_taken: int,
    success: bool,
    wall_ms: float,
    **extra: Any,
) -> Dict[str, Any]:
    """Build one record. Extra keyword arguments are merged in (unknown keys allowed)."""
    record: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "cell_id": cell_id,
        "run_id": run_id,
        "model": model,
        "suite": suite,
        "task_id": int(task_id),
        "episode_idx": int(episode_idx),
        "init_idx": int(init_idx),
        "seed": int(seed),
        "max_steps": int(max_steps),
        "preprocess": preprocess,
        "mujoco_ver": str(mujoco_ver),
        "steps_taken": int(steps_taken),
        "success": bool(success),
        "wall_ms": round(float(wall_ms), 3),
    }
    for key, value in extra.items():
        if value is not None:
            record[key] = value
    record.setdefault("status", "ok")
    record.setdefault("synthetic", False)
    return record


def episode_key(record: Dict[str, Any], with_seed: bool = True) -> str:
    """Resume key inside one cell: which episode of which task was already run."""
    base = "%s|%s" % (record["task_id"], record["init_idx"])
    if with_seed:
        base += "|%s" % record["seed"]
    return base


def validate_record(record: Dict[str, Any], max_init_states: int = MAX_INIT_STATES) -> List[str]:
    """Return a list of problems (empty means valid). Never raises."""
    problems: List[str] = []

    if not isinstance(record, dict):
        return ["record is not a JSON object: %r" % (type(record),)]

    for field in REQUIRED_FIELDS:
        if field not in record:
            problems.append("missing required field %r" % field)
    if problems:
        return problems

    if not str(record["schema_version"]).startswith("1"):
        problems.append("schema_version %r is not v1.x" % record["schema_version"])

    for field in ("cell_id", "run_id", "model", "suite", "mujoco_ver"):
        if not isinstance(record[field], str) or not record[field]:
            problems.append("%s must be a non-empty string (got %r)" % (field, record[field]))

    for field in INT_FIELDS:
        if field in record and record[field] is not None:
            value = record[field]
            if isinstance(value, bool) or not isinstance(value, int):
                problems.append("%s must be an integer (got %r)" % (field, value))
            elif value < 0:
                problems.append("%s must be >= 0 (got %r)" % (field, value))

    for field in FLOAT_FIELDS:
        if field in record and record[field] is not None:
            value = record[field]
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                problems.append("%s must be a number (got %r)" % (field, value))
            elif value < 0:
                problems.append("%s must be >= 0 (got %r)" % (field, value))

    if not isinstance(record.get("success"), bool):
        problems.append("success must be a boolean (got %r)" % (record.get("success"),))

    if isinstance(record.get("init_idx"), int) and not 0 <= record["init_idx"] < max_init_states:
        problems.append(
            "init_idx %r outside 0..%d (LIBERO initial-state array)" % (record["init_idx"], max_init_states - 1)
        )

    for field, allowed in ENUMS.items():
        value = record.get(field)
        if value is not None and value not in allowed:
            problems.append("%s=%r not in %s" % (field, value, sorted(allowed)))

    if record.get("synthetic"):
        # synthetic rows are pipeline validation only; require the marker to be explicit
        if record.get("synthetic") is not True:
            problems.append("synthetic must be a boolean true when set")

    return problems


def validate_records(records: Iterable[Dict[str, Any]]) -> List[str]:
    """Validate many records; problems are prefixed with the episode key."""
    problems: List[str] = []
    for index, record in enumerate(records):
        label = "%s[%d]" % (record.get("cell_id", "?"), index)
        for problem in validate_record(record):
            problems.append("%s: %s" % (label, problem))
    return problems


# --------------------------------------------------------------------------- JSONL I/O


def append_jsonl(path: str, record: Dict[str, Any]) -> None:
    """Append one record and flush, so a killed run keeps everything written so far."""
    problems = validate_record(record)
    if problems:
        raise SchemaError("refusing to write invalid record to %s: %s" % (path, problems))
    directory = os.path.dirname(os.path.abspath(path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    line = json.dumps(record, ensure_ascii=False, sort_keys=True)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(line + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def read_jsonl(path: str, tolerate_truncated_tail: bool = False) -> List[Dict[str, Any]]:
    """Read a JSONL file.

    With ``tolerate_truncated_tail`` a final line that is not valid JSON *and* has no
    trailing newline is ignored — that is what a killed process leaves behind, and a
    resume must not die on it. Everything else is still strict.
    """
    records: List[Dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as handle:
        content = handle.read()
    if not content:
        return records
    lines = content.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    else:
        # file does not end with a newline: the last line may be a partial write
        if tolerate_truncated_tail and lines:
            try:
                json.loads(lines[-1])
            except json.JSONDecodeError:
                lines = lines[:-1]
    for number, line in enumerate(lines, 1):
        line = line.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError as error:
            raise SchemaError("%s:%d is not valid JSON (%s)" % (path, number, error))
    return records


def repair_truncated_tail(path: str) -> int:
    """Drop an unterminated final line left by a killed process. Returns bytes removed.

    Called before a resume appends, because appending after a partial line would make
    that line "middle of file" and the whole log unreadable. At most the one episode that
    was in flight is lost, and it is the episode the resume is about to re-run.
    """
    if not os.path.exists(path):
        return 0
    with open(path, "rb") as handle:
        data = handle.read()
    if not data or data.endswith(b"\n"):
        return 0
    cut = data.rfind(b"\n")
    keep = data[: cut + 1] if cut >= 0 else b""
    removed = len(data) - len(keep)
    with open(path, "wb") as handle:
        handle.write(keep)
    return removed


def iter_jsonl_files(root: str) -> Iterator[str]:
    """All episode logs under a run directory, in a stable order."""
    if os.path.isfile(root):
        yield root
        return
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in sorted(filenames):
            if name.endswith(".jsonl"):
                yield os.path.join(dirpath, name)


def load_run(root: str, include_synthetic: bool = True) -> List[Dict[str, Any]]:
    """Load every episode record under a run directory (or a single .jsonl file)."""
    records: List[Dict[str, Any]] = []
    for path in iter_jsonl_files(root):
        for record in read_jsonl(path):
            if not include_synthetic and record.get("synthetic"):
                continue
            records.append(record)
    return records


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path: str, payload: Dict[str, Any]) -> None:
    directory = os.path.dirname(os.path.abspath(path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=False)
        handle.write("\n")
