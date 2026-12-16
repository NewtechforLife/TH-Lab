"""End-to-end pipeline: dry run, mock run, resume, card, schema, analysis, LaTeX.

These tests are the CPU-only proof that the kit's plumbing works. They do not, and
cannot, prove that the GPU paths (openpi server, OpenVLA-OFT, LeRobot) evaluate
correctly — that needs the images and one GPU, see README "검증 범위".
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

from conftest import episode, write_jsonl
from reprokit import card as card_module
from reprokit import preprocess as preprocess_module
from reprokit import schema

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = os.path.join(KIT, "src", "eval_libero_controlled.py")
ANALYZE = os.path.join(KIT, "src", "analyze_causal_effects.py")


def run_cli(args, cwd=None, env=None):
    return subprocess.run(
        [sys.executable, CLI] + args,
        cwd=cwd or KIT, capture_output=True, text=True, env=env, timeout=300,
    )


# --------------------------------------------------------------------------- dry run


def test_dry_run_lists_every_core_cell_with_paths():
    result = run_cli(["--grid", "core", "--dry-run", "--json"])
    assert result.returncode == 0, result.stderr
    plan = json.loads(result.stdout)
    assert plan["n_cells"] == 18
    assert plan["n_episodes"] == sum(cell["n_episodes"] for cell in plan["cells"])
    for entry in plan["cells"]:
        assert entry["paths"]["episodes"].endswith("%s.jsonl" % entry["cell_id"])
        assert entry["paths"]["card"].endswith("%s.reproducibility_card.yaml" % entry["cell_id"])
        assert entry["cell_id"] in entry["command"]
        assert entry["estimate"]["total_gpu_hours"] >= 0
    assert plan["by_mujoco"]
    assert any("MuJoCo versions" in warning for warning in plan["warnings"])


def test_dry_run_text_mentions_counts_and_log_paths():
    result = run_cli(["--grid", "core", "--dry-run"])
    assert result.returncode == 0, result.stderr
    assert "cells: 18" in result.stdout
    assert "episodes: 7900" in result.stdout
    assert "episodes/<cell>.jsonl" in result.stdout
    assert "MUJOCO_VERSION=3.4.0" in result.stdout


def test_dry_run_never_imports_a_gpu_stack(tmp_path):
    """A dry run must work on a box with no torch, jax, tensorflow, lerobot or libero."""
    guard = tmp_path / "sitecustomize.py"
    guard.write_text(
        "import sys\n"
        "BLOCKED = {'torch', 'jax', 'tensorflow', 'lerobot', 'libero', 'robosuite', 'mujoco', 'openpi_client'}\n"
        "class Blocker:\n"
        "    def find_module(self, name, path=None):\n"
        "        return self if name.split('.')[0] in BLOCKED else None\n"
        "    def find_spec(self, name, path=None, target=None):\n"
        "        if name.split('.')[0] in BLOCKED:\n"
        "            raise ImportError('blocked in test: ' + name)\n"
        "        return None\n"
        "sys.meta_path.insert(0, Blocker())\n",
        encoding="utf-8",
    )
    env = dict(os.environ)
    env["PYTHONPATH"] = str(tmp_path) + os.pathsep + os.path.join(KIT, "src")
    result = subprocess.run(
        [sys.executable, CLI, "--grid", "core", "--dry-run", "--json"],
        cwd=KIT, capture_output=True, text=True, env=env, timeout=300,
    )
    assert result.returncode == 0, "dry run needed a GPU library:\n%s" % result.stderr
    plan = json.loads(result.stdout)
    assert plan["n_cells"] == 18


def test_dry_run_writes_the_plan_json(tmp_path):
    target = tmp_path / "plan.json"
    result = run_cli(["--grid", "smoke", "--backend", "mock", "--dry-run", "--plan-json", str(target)])
    assert result.returncode == 0, result.stderr
    plan = json.loads(target.read_text(encoding="utf-8"))
    assert plan["grid"] == "smoke"
    assert all(entry["synthetic"] for entry in plan["cells"])


def test_full_grid_is_guarded():
    result = run_cli(["--grid", "full", "--dry-run"])
    assert result.returncode == 2
    assert "i-know-the-cost" in result.stderr


def test_unknown_cell_is_a_usage_error():
    result = run_cli(["--grid", "core", "--cell", "ZZZ", "--dry-run"])
    assert result.returncode == 2
    assert "unknown cell id" in result.stderr


# --------------------------------------------------------------------------- mock run


def test_mock_run_writes_jsonl_and_cards(tmp_path):
    out = tmp_path / "run"
    result = run_cli(["--grid", "smoke", "--backend", "mock", "--out", str(out)])
    assert result.returncode == 0, result.stderr

    logs = sorted(p for p in os.listdir(out / "episodes") if p.endswith(".jsonl"))
    assert logs == ["K00.jsonl", "K01.jsonl", "K02.jsonl"]

    for name in logs:
        records = schema.read_jsonl(str(out / "episodes" / name))
        assert records, "%s is empty" % name
        assert not schema.validate_records(records), schema.validate_records(records)
        assert all(record["synthetic"] is True for record in records)
        assert all(record["run_id"] for record in records)

    cards = sorted(p for p in os.listdir(out / "cards") if p.endswith(".yaml"))
    assert len(cards) == 3
    payload = card_module.load_card(str(out / "cards" / cards[0]))
    assert payload["schema_version"] == "1.1"
    assert payload["synthetic"] is True
    assert "warning" in payload
    assert set(payload["card_v11_required"]) == {name for name, _ in card_module.V11_REQUIRED}
    assert len(payload["card_v11_required"]) == 11
    assert payload["results"]["k"] <= payload["results"]["n"]


def test_resume_only_runs_missing_episodes(tmp_path):
    out = tmp_path / "run"
    first = run_cli(["--grid", "smoke", "--cell", "K00", "--backend", "mock", "--out", str(out)])
    assert first.returncode == 0, first.stderr
    path = out / "episodes" / "K00.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 3

    # simulate a kill mid-episode: the last line never made it to disk
    path.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")

    second = run_cli(["--grid", "smoke", "--cell", "K00", "--backend", "mock", "--out", str(out)])
    assert second.returncode == 0, second.stderr
    resumed = path.read_text(encoding="utf-8").splitlines()
    assert len(resumed) == 3
    keys = [schema.episode_key(json.loads(line)) for line in resumed]
    assert len(set(keys)) == 3, "resume duplicated an episode"

    third = run_cli(["--grid", "smoke", "--cell", "K00", "--backend", "mock", "--out", str(out)])
    assert third.returncode == 0, third.stderr
    assert len(path.read_text(encoding="utf-8").splitlines()) == 3


def test_max_episodes_caps_a_cell(tmp_path):
    out = tmp_path / "run"
    result = run_cli(["--grid", "smoke", "--cell", "K02", "--backend", "mock",
                      "--out", str(out), "--max-episodes", "4"])
    assert result.returncode == 0, result.stderr
    records = schema.read_jsonl(str(out / "episodes" / "K02.jsonl"))
    assert len(records) == 4


def test_mujoco_mismatch_is_refused_outside_mock(tmp_path):
    """Without the simulator image the runner must fail loudly, not silently skip the factor."""
    out = tmp_path / "run"
    result = run_cli(["--grid", "core", "--cell", "S00", "--out", str(out), "--max-episodes", "1"])
    assert result.returncode == 3
    assert "mujoco" in (result.stderr + result.stdout).lower()


# --------------------------------------------------------------------------- schema


def test_schema_file_and_validator_agree():
    schema_path = os.path.join(KIT, "schema", "episode_log.schema.json")
    with open(schema_path, encoding="utf-8") as handle:
        contract = json.load(handle)
    assert tuple(contract["required"]) == tuple(schema.REQUIRED_FIELDS)
    assert set(contract["properties"]["preprocess"]["enum"]) == schema.ENUMS["preprocess"]
    assert set(contract["properties"]["backend"]["enum"]) == schema.ENUMS["backend"]
    assert set(contract["properties"]["status"]["enum"]) == schema.ENUMS["status"]
    assert contract["properties"]["init_idx"]["maximum"] == schema.MAX_INIT_STATES - 1


def test_validator_rejects_broken_records():
    good = episode("C", "pi05_libero", "libero_spatial", 0, 0, 0, True)
    assert schema.validate_record(good) == []

    missing = dict(good)
    del missing["success"]
    assert any("missing required field 'success'" in problem for problem in schema.validate_record(missing))

    wrong_type = dict(good, success="yes")
    assert any("success must be a boolean" in problem for problem in schema.validate_record(wrong_type))

    bad_enum = dict(good, preprocess="resize")
    assert any("preprocess" in problem for problem in schema.validate_record(bad_enum))

    bad_init = dict(good, init_idx=50)
    assert any("init_idx" in problem for problem in schema.validate_record(bad_init))


def test_append_jsonl_refuses_invalid_records(tmp_path):
    path = tmp_path / "x.jsonl"
    with pytest.raises(schema.SchemaError):
        schema.append_jsonl(str(path), {"cell_id": "C"})
    assert not path.exists() or path.read_text() == ""


# --------------------------------------------------------------------------- preprocess


def test_preprocess_modes_keep_shape_and_differ():
    import numpy as np

    frame = np.random.default_rng(0).integers(0, 256, (256, 256, 3), dtype=np.uint8)
    pad, impl_pad = preprocess_module.apply("resize_with_pad", frame, 224)
    crop, impl_crop = preprocess_module.apply("jpeg_center_crop_90", frame, 224)
    assert pad.shape == (224, 224, 3) and pad.dtype == np.uint8
    assert crop.shape == (224, 224, 3) and crop.dtype == np.uint8
    assert impl_pad == "pillow"
    assert int(np.abs(pad.astype(int) - crop.astype(int)).mean()) > 3

    flipped = preprocess_module.rotate_180(preprocess_module.rotate_180(frame))
    assert (flipped == frame).all()

    description = preprocess_module.describe()
    assert set(description["modes"]) == {"resize_with_pad", "jpeg_center_crop_90"}
    assert "lanczos" not in description["modes"]["resize_with_pad"]["kernel"].lower()


def test_preprocess_rejects_unknown_mode():
    import numpy as np

    with pytest.raises(ValueError):
        preprocess_module.apply("resize", np.zeros((8, 8, 3), dtype=np.uint8), 224)


# --------------------------------------------------------------------------- analysis


def build_fixture_run(root: str) -> str:
    """A run with known rates and matched pairs (synthetic=True, so it is never mistaken for data)."""
    import itertools

    def cell(cell_id, *, episodes, preprocess="resize_with_pad", mujoco="3.2.6", success_fn):
        records = []
        for task in range(10):
            for episode_index in range(episodes):
                records.append(
                    episode_record(cell_id, task, episode_index, success_fn(task, episode_index),
                                   episodes_per_task=episodes, preprocess=preprocess, mujoco_ver=mujoco)
                )
        write_jsonl(os.path.join(root, "episodes", "%s.jsonl" % cell_id), records)

    # anchor: exactly 400/500
    cell("S00", episodes=50, success_fn=lambda task, episode: (task * 50 + episode) < 400)
    # crop preprocessing: 350/500, a strict subset of the anchor's successes
    cell("S05", episodes=50, preprocess="jpeg_center_crop_90",
         success_fn=lambda task, episode: (task * 50 + episode) < 350)
    # muJoCo 3.3.3: 380/500
    cell("S08", episodes=50, mujoco="3.3.3", success_fn=lambda task, episode: (task * 50 + episode) < 380)
    # 10 episodes per task = 100 episodes, 90 successes (prefix is easier)
    cell("S01", episodes=10, success_fn=lambda task, episode: (task * 10 + episode) < 90)
    del itertools
    return root


def episode_record(cell_id, task, init, success, *, episodes_per_task, preprocess, mujoco_ver):
    return episode(
        cell_id=cell_id,
        model="pi05_libero",
        suite="libero_spatial",
        task_id=task,
        init_idx=init,
        seed=0,
        success=success,
        episodes_per_task=episodes_per_task,
        preprocess=preprocess,
        mujoco_ver=mujoco_ver,
        synthetic=True,
    )


def test_analysis_recovers_known_rates_and_effects(tmp_path):
    root = build_fixture_run(str(tmp_path / "run"))
    result = subprocess.run([sys.executable, ANALYZE, root], cwd=KIT, capture_output=True, text=True, timeout=300)
    assert result.returncode == 0, result.stderr
    summary = json.loads((tmp_path / "run" / "analysis" / "summary.json").read_text(encoding="utf-8"))

    rates = {cell["cell_id"]: cell["rate_pct"] for cell in summary["cells"]}
    assert rates == {"S00": 80.0, "S01": 90.0, "S05": 70.0, "S08": 76.0}

    effects = {(row["factor"], row["level"]): row for row in summary["main_effects"]}
    assert effects[("preprocessing", "jpeg_center_crop_90")]["mean_delta_pp"] == pytest.approx(-10.0)
    assert effects[("mujoco_version", "3.3.3")]["mean_delta_pp"] == pytest.approx(-4.0)
    assert effects[("episodes_per_task", 10)]["mean_delta_pp"] == pytest.approx(10.0)

    # crop cells lose 50 episodes the anchor kept: 50 discordant pairs, all one direction
    pair = next(row for row in summary["comparisons"]
                if row["ref_cell"] == "S00" and row["cell"] == "S05")
    assert pair["mcnemar_b"] == 50 and pair["mcnemar_c"] == 0
    assert pair["mcnemar_p"] < 0.001
    assert pair["delta_pp"] == pytest.approx(-10.0)
    assert pair["ci_lo"] <= pair["delta_pp"] <= pair["ci_hi"]
    assert pair["rate_ref_pct"] == pytest.approx(80.0)
    assert pair["rate_pct"] == pytest.approx(70.0)

    # the synthetic flag survives the whole chain
    assert summary["synthetic"] is True


def test_analysis_writes_latex_tables(tmp_path):
    root = build_fixture_run(str(tmp_path / "run"))
    result = subprocess.run([sys.executable, ANALYZE, root, "--recalibrate"],
                            cwd=KIT, capture_output=True, text=True, timeout=300)
    assert result.returncode == 0, result.stderr
    tables = tmp_path / "run" / "analysis" / "tables"
    names = sorted(path.name for path in tables.iterdir())
    assert names == ["causal_tables.tex", "from_run_cells.tex", "from_run_main_effects.tex",
                     "from_run_mde.tex", "from_run_pairwise.tex"]

    cells_tex = (tables / "from_run_cells.tex").read_text(encoding="utf-8")
    assert "\\begin{table}" in cells_tex and "\\bottomrule" in cells_tex
    assert "S00" in cells_tex and "& Spatial &" in cells_tex  # suite label, not the raw name
    assert "80.0" in cells_tex

    main_tex = (tables / "from_run_main_effects.tex").read_text(encoding="utf-8")
    assert "preprocessing" in main_tex and "-10.0" in main_tex

    bundle = (tables / "causal_tables.tex").read_text(encoding="utf-8")
    for filename in ("from_run_cells.tex", "from_run_main_effects.tex",
                     "from_run_pairwise.tex", "from_run_mde.tex"):
        assert filename in bundle

    # every tabular row must have the same column count as its spec
    for name in ("from_run_cells.tex", "from_run_main_effects.tex", "from_run_pairwise.tex",
                 "from_run_mde.tex"):
        text = (tables / name).read_text(encoding="utf-8")
        spec_line = next(line for line in text.splitlines() if line.startswith(r"\begin{tabular}"))
        spec = spec_line[spec_line.index("}{") + 2:spec_line.rindex("}")]
        spec = spec.replace("@{}", "").replace("|", "").strip()
        columns = sum(spec.count(letter) for letter in "lrc")
        assert columns > 0, name
        for line in text.splitlines():
            if line.strip().endswith(r"\\") and "&" in line:
                assert line.count("&") + 1 == columns, "%s row has the wrong width: %s" % (name, line)


def test_analysis_report_marks_synthetic_data(tmp_path):
    root = build_fixture_run(str(tmp_path / "run"))
    subprocess.run([sys.executable, ANALYZE, root], cwd=KIT, capture_output=True, text=True, timeout=300)
    report = (tmp_path / "run" / "analysis" / "report.md").read_text(encoding="utf-8")
    assert "SYNTHETIC DATA" in report
    assert "## 1. 셀별 결과" in report
    assert "McNemar" in report
    assert "이 표본이 검출할 수 있는 최소 차이" in report


def test_error_records_are_excluded_unless_requested(tmp_path):
    root = str(tmp_path / "run")
    records = [
        episode_record("S00", task, episode, True, episodes_per_task=10, preprocess="resize_with_pad",
                       mujoco_ver="3.2.6")
        for task in range(2)
        for episode in range(5)
    ]
    broken = dict(records[0], cell_id="S00", status="error", success=False, task_id=9, init_idx=0)
    records.append(broken)
    write_jsonl(os.path.join(root, "episodes", "S00.jsonl"), records)

    subprocess.run([sys.executable, ANALYZE, root], cwd=KIT, capture_output=True, text=True, timeout=300)
    summary = json.loads((tmp_path / "run" / "analysis" / "summary.json").read_text(encoding="utf-8"))
    assert summary["cells"][0]["n"] == 10
    assert summary["cells"][0]["errors"] == 1

    subprocess.run([sys.executable, ANALYZE, root, "--include-errors"], cwd=KIT,
                   capture_output=True, text=True, timeout=300)
    summary = json.loads((tmp_path / "run" / "analysis" / "summary.json").read_text(encoding="utf-8"))
    assert summary["cells"][0]["n"] == 11


def test_analysis_of_an_empty_directory_fails_cleanly(tmp_path):
    result = subprocess.run([sys.executable, ANALYZE, str(tmp_path)], cwd=KIT,
                            capture_output=True, text=True, timeout=120)
    assert result.returncode == 2
    assert "no episode records" in result.stderr


# --------------------------------------------------------------------------- card fields


def test_card_leaves_unknowns_unknown(tmp_path):
    out = tmp_path / "run"
    run_cli(["--grid", "smoke", "--cell", "K00", "--backend", "mock", "--out", str(out)])
    payload = card_module.load_card(str(out / "cards" / "K00.reproducibility_card.yaml"))
    assert payload["data"]["dataset_id"]["value"] is None
    assert payload["data"]["dataset_id"]["unknown_reason"]
    assert payload["data"]["dataset_revision"] is None
    reasons = {entry["field"]: entry["reason"] for entry in payload["unknowns"]}
    assert "data.dataset_id" in reasons
    # the kit must never invent a training seed
    assert payload["card_v11_required"]["seeds"]["value"]["training_seeds"] is None
    assert payload["card_v11_required"]["mujoco_robosuite_version"]["value"]["mujoco"] == "3.2.6"


def test_card_lists_every_deviation_from_the_official_protocol(tmp_path):
    out = tmp_path / "run"
    run_cli(["--grid", "smoke", "--cell", "K01", "--backend", "mock", "--out", str(out)])
    payload = card_module.load_card(str(out / "cards" / "K01.reproducibility_card.yaml"))
    deviations = " ".join(payload["reproduction"]["deviations"])
    assert "preprocessing" in deviations
    assert "max_steps" in deviations


def test_seed_factor_is_analysed_as_an_unpaired_comparison(tmp_path):
    """Two cells that differ only in the evaluation seed share no episode, so no pairing."""
    root = str(tmp_path / "run")
    for cell_id, seed, k in (("S00", 0, 400), ("S06", 1, 420)):
        records = [
            episode(cell_id=cell_id, model="pi05_libero", suite="libero_spatial", task_id=task,
                    init_idx=init, seed=seed, success=(task * 50 + init) < k)
            for task in range(10)
            for init in range(50)
        ]
        write_jsonl(os.path.join(root, "episodes", "%s.jsonl" % cell_id), records)

    subprocess.run([sys.executable, ANALYZE, root], cwd=KIT, capture_output=True, text=True, timeout=300)
    summary = json.loads((tmp_path / "run" / "analysis" / "summary.json").read_text(encoding="utf-8"))
    row = next(item for item in summary["comparisons"] if item["factor"] == "seed")
    assert row["test"] == "two_proportion_z"
    assert row["mcnemar_b"] is None and row["mcnemar_c"] is None
    assert row["delta_pp"] == pytest.approx(4.0)
    assert row["paired"] is False
    assert 0.0 <= row["mcnemar_p"] <= 1.0


def test_resume_survives_a_truncated_final_line(tmp_path):
    """A killed process leaves a half-written line; resume must ignore it, not crash."""
    out = tmp_path / "run"
    run_cli(["--grid", "smoke", "--cell", "K00", "--backend", "mock", "--out", str(out)])
    path = out / "episodes" / "K00.jsonl"
    text = path.read_text(encoding="utf-8")

    # drop the newline of the last record and cut it in half (no trailing newline)
    lines = text.splitlines()
    path.write_text("\n".join(lines[:-1]) + "\n" + lines[-1][:40], encoding="utf-8")

    result = run_cli(["--grid", "smoke", "--cell", "K00", "--backend", "mock", "--out", str(out)])
    assert result.returncode == 0, result.stderr
    records = schema.read_jsonl(str(path))
    assert len(records) == 3
    assert len({schema.episode_key(record) for record in records}) == 3


def test_no_resume_keeps_the_old_log_and_does_not_duplicate(tmp_path):
    out = tmp_path / "run"
    run_cli(["--grid", "smoke", "--cell", "K00", "--backend", "mock", "--out", str(out)])
    path = out / "episodes" / "K00.jsonl"
    assert len(path.read_text(encoding="utf-8").splitlines()) == 3

    second = run_cli(["--grid", "smoke", "--cell", "K00", "--backend", "mock",
                      "--out", str(out), "--no-resume"])
    assert second.returncode == 0, second.stderr

    assert len(path.read_text(encoding="utf-8").splitlines()) == 3
    backups = [name for name in os.listdir(out / "episodes") if ".bak-" in name]
    assert len(backups) == 1
    assert len((out / "episodes" / backups[0]).read_text(encoding="utf-8").splitlines()) == 3


def test_retried_episode_is_counted_once(tmp_path):
    """--retry-errors appends a second record for the same episode; analysis must dedupe."""
    root = str(tmp_path / "run")
    good = [
        episode(cell_id="S00", model="pi05_libero", suite="libero_spatial", task_id=task,
                init_idx=init, seed=0, success=True)
        for task in range(2)
        for init in range(5)
    ]
    failed = dict(good[0], status="error", success=False, error="transient")
    retried = dict(good[0], status="ok", success=True)
    write_jsonl(os.path.join(root, "episodes", "S00.jsonl"), [failed] + good[1:] + [retried])

    subprocess.run([sys.executable, ANALYZE, root], cwd=KIT, capture_output=True, text=True, timeout=300)
    summary = json.loads((tmp_path / "run" / "analysis" / "summary.json").read_text(encoding="utf-8"))
    assert summary["cells"][0]["n"] == 10, "a retried episode must not be counted twice"
    assert summary["cells"][0]["k"] == 10


def test_validation_cell_stays_out_of_the_factor_comparisons(tmp_path):
    """V00 is a harness check, not a factor level: it must not become a 'mujoco effect'."""
    root = str(tmp_path / "run")
    for cell_id, mujoco, k in (("S00", "3.2.6", 400), ("V00", "3.2.3", 300)):
        records = [
            episode(cell_id=cell_id, model="pi05_libero", suite="libero_spatial", task_id=task,
                    init_idx=init, seed=0, success=(task * 50 + init) < k, mujoco_ver=mujoco)
            for task in range(10)
            for init in range(50)
        ]
        write_jsonl(os.path.join(root, "episodes", "%s.jsonl" % cell_id), records)

    subprocess.run([sys.executable, ANALYZE, root], cwd=KIT, capture_output=True, text=True, timeout=300)
    summary = json.loads((tmp_path / "run" / "analysis" / "summary.json").read_text(encoding="utf-8"))
    assert {cell["cell_id"] for cell in summary["cells"]} == {"S00", "V00"}
    assert summary["comparisons"] == [], "V00 must not be compared as a factor level"
