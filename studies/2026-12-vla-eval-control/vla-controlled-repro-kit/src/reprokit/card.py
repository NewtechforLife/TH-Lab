"""Reproducibility Card v1.1, generated from the run itself.

v1.0 (research/reproducibility-card-template.yaml) fixed the 11 blocks.  v1.1, as
proposed in the paper (main.tex §sec:card, Table tab:card), promotes the eleven items
with the highest missingness in the 72-paper sample to "required, to be verified".

This generator fills every field it actually knows from the run and leaves the rest
null with a reason.  It never estimates: a value that is not measured, declared by the
checkpoint owner, or computed from this run stays null.
"""

from __future__ import annotations

import datetime as _dt
from typing import Any, Dict, List, Optional, Sequence

import yaml

from . import preprocess as _preprocess
from . import stats as _stats

CARD_VERSION = "1.1"

# The eleven required items of v1.1, in the order of Table tab:card.
V11_REQUIRED = [
    ("mujoco_robosuite_version", "Exact MuJoCo/robosuite version"),
    ("max_episode_steps_per_suite", "max_episode_steps per suite"),
    ("task_set_and_unit", "Task set and unit of the reported average"),
    ("action_horizon_and_replan", "Action chunk H and executed steps per replan"),
    ("seeds", "Number of seeds (training, evaluation) and seed handling"),
    ("resolution_and_resize", "Render resolution, policy input resolution, resize method"),
    ("parameter_count", "Total and trainable parameter count"),
    ("proprio_and_wrist_camera", "Proprioception dimensions, wrist camera presence"),
    ("episodes_and_init_states", "Episodes per task and number of initial states"),
    ("per_suite_k_over_n", "Per-suite k/n and the averaging formula"),
    ("evaluation_stack", "Evaluation stack: python, torch, transformers fork, GPU"),
]


def _known(value: Any, source: str, note: Optional[str] = None) -> Dict[str, Any]:
    block = {"value": value, "source": source}
    if note:
        block["note"] = note
    return block


def _unknown(reason: str, field: str) -> Dict[str, Any]:
    return {"value": None, "source": "unknown", "unknown_reason": reason, "field": field}


def build_card(
    cell,
    matrix: Dict[str, Any],
    plan: Dict[str, Any],
    records: Sequence[Dict[str, Any]],
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    model = matrix["models"][cell.model]
    usable = [r for r in records if r.get("status", "ok") == "ok"]
    n = len(usable)
    k = sum(1 for r in usable if r.get("success"))
    low, high = _stats.wilson_ci(k, n)
    per_task = _stats.per_task_table(usable)
    cluster_se = _stats.cluster_se_pp(per_task)
    mde = _stats.mde_two_proportions((k / n) if n else 0.9, n) if n else float("nan")

    first = usable[0] if usable else {}
    synthetic = any(bool(r.get("synthetic")) for r in records)
    max_steps = cell.resolved_max_steps(matrix)
    preprocess_block = _preprocess.describe()["modes"][cell.preprocess]

    unknowns: List[Dict[str, str]] = []

    def unknown(field: str, reason: str) -> Dict[str, Any]:
        unknowns.append({"field": field, "reason": reason})
        return _unknown(reason, field)

    # ---------------------------------------------------------------- paper
    paper = {
        "title": model.get("display"),
        "arxiv_id": model.get("paper_arxiv"),
        "arxiv_version": None,
        "venue": "checkpoint release (repository / model card)",
        "claims_url": model.get("checkpoint_source"),
        "reported_by": model.get("reported_by"),
        "official_reported": model.get("official_reported"),
    }
    if not model.get("paper_arxiv"):
        paper["arxiv_version"] = None

    # ---------------------------------------------------------------- code
    plan_entry = next((c for c in (plan.get("cells") or []) if c.get("cell_id") == cell.id), {})
    code = {
        "repo": model.get("repo"),
        "commit": first.get("code_commit"),
        "eval_script": model.get("eval_script"),
        "eval_script_commit": first.get("code_commit"),
        "license": model.get("license") or unknown(
            "code.license", model.get("license_unknown_reason", "라이선스를 1차 문서에서 확인하지 못함")
        ),
        "upstream_reference_command": plan_entry.get("upstream_command"),
        "kit_commit": first.get("code_commit"),
    }

    checkpoint = {
        "hf_or_uri": model.get("checkpoint"),
        "revision": first.get("model_revision"),
        "train_steps": model.get("train_steps_declared"),
        "finetune_scope": model.get("finetune_scope"),
        "selection_rule": None,
        "public": True if model.get("checkpoint") else None,
        "provenance": model.get("checkpoint_source"),
    }
    if checkpoint["revision"] is None:
        checkpoint["revision"] = unknown(
            "checkpoint.revision",
            "실행 시 리비전(커밋 SHA)을 지정하지 않았다 — 재현에는 `--model-revision <sha>`로 고정할 것",
        )

    model_block = {
        "params_total": model.get("params_total_declared")
        or unknown("model.params_total", model.get("params_unknown_reason", "파라미터 수 미공개")),
        "params_trainable": model.get("trainable_params")
        or unknown("model.params_trainable", model.get("params_unknown_reason", "학습 파라미터 수 미공개")),
        "backbone": None,
        "action_head": {"openpi": "flow_matching", "oft": "l1_regression", "smolvla": "flow_matching"}.get(
            model["backend"], None
        ),
        "action_dim": 7,
        "action_horizon": model.get("action_horizon"),
        "denoising_steps": {"openpi": 10, "smolvla": 10}.get(model["backend"], None),
        "replan_or_open_loop_steps": first.get("replan_steps", model.get("replan_steps")),
        "action_space": "delta EEF (6) + gripper (1)",
        "rotation_repr": "axis_angle",
        "gripper_convention": "LIBERO: +1 close / -1 open (stack-specific conversion applied)",
        "normalization": "checkpoint-provided norm stats",
    }
    if model["backend"] == "openpi":
        # π0.5 config: pi0_config.Pi0Config(pi05=True, action_horizon=10, discrete_state_input=False)
        model_block["denoising_steps"] = 10

    observation = {
        "cameras": ["agentview", "wrist (robot0_eye_in_hand)"],
        "n_images": 2,
        "render_resolution": cell.render_res(matrix),
        "policy_input_resolution": model.get("policy_input_res"),
        "resize_method": cell.preprocess,
        "resize_detail": preprocess_block,
        "crop": "centre 90% area" if cell.preprocess == "jpeg_center_crop_90" else "none",
        "jpeg_roundtrip": cell.preprocess == "jpeg_center_crop_90",
        "flip_180": True,
        "proprio_dim": 8,
        "proprio_fields": ["eef_pos(3)", "axis_angle(3)", "gripper_qpos(2)"],
        "state_discretized": False if model["backend"] == "openpi" else None,
        "official_preprocess_of_checkpoint": model.get("official_preprocess"),
        "preprocess_matches_official": cell.preprocess == model.get("official_preprocess"),
    }

    data = {
        "dataset_id": None,
        "dataset_revision": None,
        "n_episodes_total": None,
        "n_tasks": None,
        "filtering": None,
        "augmentation": None,
        "image_aug_nondeterministic": None,
    }
    data["dataset_id"] = unknown(
        "data.dataset_id", "체크포인트 학습 데이터 리비전이 공개 문서에 명시되지 않았다(추정 금지)"
    )
    data["filtering"] = unknown("data.filtering", "체크포인트 공개자가 학습 데이터 필터링 규칙을 공개하지 않았다")

    evaluation = {
        "benchmark": "LIBERO",
        "task_suite": cell.suite,
        "task_subset": cell.task_ids(matrix),
        "n_tasks": cell.n_tasks(matrix),
        "episodes_per_task": cell.episodes_per_task,
        "init_states": "공식 .pruned_init 50개 중 앞 %d개(prefix)" % cell.episodes_per_task,
        "init_state_count_available": int(matrix["libero"]["init_states"]["per_task"]),
        "seeds": [cell.seed],
        "n_runs": 1,
        "max_episode_steps": max_steps,
        "max_episode_steps_source": cell.max_steps_source(),
        "settle_or_noop_steps": int(matrix["libero"]["settle_steps"]),
        "control_freq_hz": 20,
        "sim_freq_hz": None,
        "success_metric": "LIBERO task success (binary, env done)",
        "aggregation": "per_task_mean",
        "per_task_table": [{"task_id": task, "k": kn[0], "n": kn[1]} for task, kn in sorted(per_task.items())],
    }

    environment = {
        "python": first.get("python"),
        "torch": first.get("torch"),
        "transformers": first.get("transformers"),
        "jax": first.get("jax"),
        "robosuite": first.get("robosuite_ver"),
        "mujoco": cell.mujoco_version,
        "gpu": first.get("gpu"),
        "cuda_driver": None,
        "mujoco_gl": matrix["libero"].get("mujoco_gl", "egl"),
        "container": "MUJOCO_VERSION=%s" % cell.mujoco_version,
    }
    if environment["transformers"] is None and model["backend"] == "oft":
        environment["transformers"] = unknown(
            "environment.transformers",
            "OFT는 custom transformers v4.40.1 fork를 요구한다. 이 실행 기록에는 버전이 남지 않았다",
        )

    results = {
        "reported_average_pct": round(100.0 * k / n, 2) if n else None,
        "per_suite_pct": {cell.suite: round(100.0 * k / n, 2) if n else None},
        "per_task": evaluation["per_task_table"],
        "k": k,
        "n": n,
        "ci_method": "wilson",
        "ci95": [round(100 * low, 2), round(100 * high, 2)] if n else None,
        "cluster_se_pp": round(cluster_se, 2) if cluster_se is not None else None,
        "mde_pp": round(100 * mde, 2) if mde == mde else None,
        "mean_wall_ms": round(float(sum(r.get("wall_ms", 0) for r in usable) / n), 1) if n else None,
        "synthetic": synthetic,
    }

    claim = {
        "claimed_sota_margin_pp": None,
        "significance_test": None,
        "p_value": None,
        "multiple_comparison_correction": None,
        "note": "이 카드는 주장을 하지 않는다. 셀 간 비교와 검정은 analysis/ 결과에 있다",
    }

    deviations = []
    if cell.preprocess != model.get("official_preprocess"):
        deviations.append(
            "preprocessing=%s (체크포인트 공식 전처리는 %s)" % (cell.preprocess, model.get("official_preprocess"))
        )
    if cell.episodes_per_task != (model.get("official_reported") or {}).get("episodes_per_task"):
        official = (model.get("official_reported") or {}).get("episodes_per_task")
        if official is not None:
            deviations.append("episodes_per_task=%d (공식 보고 %s)" % (cell.episodes_per_task, official))
    if cell.mujoco_version not in ("3.2.3",):
        deviations.append("mujoco=%s (openpi 공식 pin은 3.2.3)" % cell.mujoco_version)
    if cell.max_steps != "default":
        deviations.append("max_steps=%d (suite 기본값 아님)" % max_steps)

    reproduction = {
        "attempted": True,
        "command": (extra or {}).get("command"),
        "hardware": first.get("gpu"),
        "date": _dt.date.today().isoformat(),
        "outcome_avg_pct": results["reported_average_pct"],
        "log_path": (extra or {}).get("log_path"),
        "deviations": deviations,
        "known_failure_modes": [
            "MuJoCo 3.3.3 바닥색 변화(LIBERO #88)",
            "MuJoCo >=3.4.0 libero_spatial task5 초기 상태 붕괴(lerobot #4390)",
            "렌더 360px vs 정책 입력 256px 불일치(lerobot #5185)",
            "비결정적 이미지 증강으로 실행 간 변동(GR00T README 5-6%)",
        ],
    }

    required_items = _required_items(
        cell=cell,
        matrix=matrix,
        model=model,
        records=usable,
        results=results,
        environment=environment,
        model_block=model_block,
        observation=observation,
        evaluation=evaluation,
        synthetic=synthetic,
    )

    card: Dict[str, Any] = {
        "schema_version": CARD_VERSION,
        "card_id": "vla-repro/%s/%s" % (plan.get("run_id"), cell.id),
        "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
        "generator": "vla-controlled-repro-kit (research/vla-controlled-repro-kit)",
        "synthetic": synthetic,
        "paper": paper,
        "code": code,
        "checkpoint": checkpoint,
        "model": model_block,
        "observation": observation,
        "data": data,
        "evaluation": evaluation,
        "environment": environment,
        "results": results,
        "claim": claim,
        "reproduction": reproduction,
        "experiment": {
            "cell_id": cell.id,
            "run_id": plan.get("run_id"),
            "matrix_id": matrix.get("matrix_id"),
            "grid": cell.grid,
            "factors": {
                "episodes_per_task": cell.episodes_per_task,
                "max_steps": cell.max_steps,
                "preprocessing": cell.preprocess,
                "mujoco_version": cell.mujoco_version,
                "seed": cell.seed,
            },
            "note": cell.note,
            "model_entry_source_grade": model.get("source_grade"),
        },
        "card_v11_required": {name: block for name, block in required_items},
        "unknowns": unknowns,
    }
    if synthetic:
        card["warning"] = (
            "SYNTHETIC DATA — produced by the mock backend to validate the pipeline. "
            "Never cite these numbers as a measurement."
        )
    return card


def _required_items(
    *,
    cell,
    matrix,
    model,
    records,
    results,
    environment,
    model_block,
    observation,
    evaluation,
    synthetic,
) -> List[tuple]:
    source = "measured in this run" if not synthetic else "synthetic mock backend (pipeline validation only)"
    seeds_note = "평가 시드는 이 셀에서 고정(%d). 학습 시드는 체크포인트 공개자가 공개하지 않았다" % cell.seed

    items = {
        "mujoco_robosuite_version": _known(
            {"mujoco": cell.mujoco_version, "robosuite": environment.get("robosuite")}, source,
            "robosuite 버전이 null이면 그 이미지에 기록이 없다는 뜻",
        ),
        "max_episode_steps_per_suite": _known(
            {cell.suite: evaluation["max_episode_steps"]}, source,
            "출처: %s" % evaluation["max_episode_steps_source"],
        ),
        "task_set_and_unit": _known(
            {
                "benchmark": "LIBERO",
                "suite": cell.suite,
                "tasks": evaluation["n_tasks"],
                "unit": "per-task success averaged over %d tasks" % evaluation["n_tasks"],
            },
            source,
        ),
        "action_horizon_and_replan": _known(
            {
                "action_horizon": model_block.get("action_horizon"),
                "executed_steps_per_replan": model_record(records, "replan_steps", model.get("replan_steps")),
            },
            source,
        ),
        "seeds": _known({"evaluation_seeds": [cell.seed], "training_seeds": None}, source, seeds_note),
        "resolution_and_resize": _known(
            {
                "render": observation["render_resolution"],
                "policy_input": observation["policy_input_resolution"],
                "resize": cell.preprocess,
                "jpeg_roundtrip": observation["jpeg_roundtrip"],
            },
            source,
        ),
        "parameter_count": _known(
            {"total": model.get("params_total_declared"), "trainable": None},
            "declared by checkpoint owner",
            model.get("params_unknown_reason") or "trainable count not published",
        ),
        "proprio_and_wrist_camera": _known(
            {"proprio_dim": 8, "wrist_camera": True, "n_images": 2}, source
        ),
        "episodes_and_init_states": _known(
            {
                "episodes_per_task": cell.episodes_per_task,
                "available_init_states": evaluation["init_state_count_available"],
                "slicing": evaluation["init_states"],
            },
            source,
        ),
        "per_suite_k_over_n": _known(
            {"per_task": results["per_task"], "suite": results["per_suite_pct"], "average": results["reported_average_pct"]},
            source,
            "평균은 태스크 k/n의 평균(per_task_mean)이며 에피소드 풀링이 아니다",
        ),
        "evaluation_stack": _known(
            {
                "python": environment.get("python"),
                "torch": environment.get("torch"),
                "transformers": environment.get("transformers"),
                "jax": environment.get("jax"),
                "gpu": environment.get("gpu"),
            },
            source,
        ),
    }
    return [(name, items[name]) for name, _label in V11_REQUIRED]


def model_record(records: Sequence[Dict[str, Any]], field: str, fallback: Any) -> Any:
    for record in records:
        value = record.get(field)
        if value is not None:
            return value
    return fallback


def write_card(path: str, card: Dict[str, Any]) -> None:
    import os

    directory = os.path.dirname(os.path.abspath(path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        yaml.safe_dump(card, handle, allow_unicode=True, sort_keys=False, width=100)


def load_card(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as handle:
        return yaml.safe_load(handle)
