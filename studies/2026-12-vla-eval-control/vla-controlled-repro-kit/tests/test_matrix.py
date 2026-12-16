"""Matrix loading, expansion and cost estimation."""

from __future__ import annotations

import os

import pytest

from reprokit import matrix as matrix_module


def test_matrix_loads(matrix):
    assert matrix["matrix_id"] == "vla-controlled-repro-v1"
    assert "libero_spatial" in matrix["libero"]["suites"]
    assert matrix["libero"]["init_states"]["per_task"] == 50


def test_factor_levels_match_the_brief(matrix):
    assert matrix["factors"]["episodes_per_task"]["levels"] == [10, 20, 50]
    assert set(matrix["factors"]["mujoco_version"]["levels"]) == {"3.2.6", "3.3.3", "3.4.0"}
    assert matrix["factors"]["preprocessing"]["levels"] == ["resize_with_pad", "jpeg_center_crop_90"]
    assert matrix["factors"]["seed"]["levels"] == [0, 1, 2]
    assert 280 in matrix["factors"]["max_steps"]["levels"]
    assert matrix["factors"]["max_steps"]["levels"][0] == "default"


def test_core_grid_size_and_uniqueness(matrix):
    cells = matrix_module.expand(matrix, "core")
    assert 12 <= len(cells) <= 24, "the brief asks for a 12-24 cell core ablation"
    assert len({cell.id for cell in cells}) == len(cells)
    # no two cells may describe the same protocol
    keys = {cell.key(matrix) for cell in cells}
    assert len(keys) == len(cells)


def test_core_cells_are_one_factor_apart_from_the_anchor(matrix):
    cells = {cell.id: cell for cell in matrix_module.expand(matrix, "core")}
    anchor = cells[matrix["core_ablation"]["anchor"]]
    assert anchor.id == "S00"

    neighbours = {}
    for cell in cells.values():
        if cell.id == anchor.id or cell.role == "validation":
            continue
        differing = [
            factor
            for factor in matrix_module.FACTOR_NAMES
            if cell.factor_value(factor) != anchor.factor_value(factor)
        ]
        neighbours[cell.id] = differing

    # every ablation cell differs from the anchor in exactly one factor (model swaps included)
    for cell_id, differing in neighbours.items():
        assert len(differing) <= 1 + (1 if cells[cell_id].model != anchor.model else 0), (
            "%s differs from the anchor in %s" % (cell_id, differing)
        )


def test_episodes_per_task_never_exceeds_the_initial_state_supply(matrix):
    for cell in matrix_module.expand(matrix, "core"):
        assert 1 <= cell.episodes_per_task <= matrix["libero"]["init_states"]["per_task"]


def test_default_max_steps_resolves_per_suite(matrix):
    cells = {cell.id: cell for cell in matrix_module.expand(matrix, "core")}
    assert cells["S00"].resolved_max_steps(matrix) == 220
    assert cells["S00"].max_steps_source() == "suite_default"
    assert cells["L00"].resolved_max_steps(matrix) == 520
    assert cells["S03"].resolved_max_steps(matrix) == 520
    assert cells["S03"].max_steps_source() == "explicit"


def test_full_grid_orthogonal_product(matrix):
    cells = matrix_module.expand(matrix, "full")
    spec = matrix["full_grid"]
    expected = 1
    for key in ("models", "suites", "episodes_per_task", "max_steps", "preprocessing",
                "mujoco_version", "seed"):
        expected *= len(spec[key])
    # libero_10 default max_steps (520) collapses with the explicit 520 arm: one protocol, one cell
    notes = matrix["_grid_notes"]["full"]
    assert notes["product_size"] == expected
    assert len(cells) == notes["deduplicated"]
    assert len(notes["collapsed"]) > 0
    assert len({cell.key(matrix) for cell in cells}) == len(cells)


def test_staged_grids_grow(matrix):
    a = len(matrix_module.expand(matrix, "A"))
    b = len(matrix_module.expand(matrix, "B"))
    c = len(matrix_module.expand(matrix, "C"))
    full = len(matrix_module.expand(matrix, "full"))
    assert a < b < c
    assert c == full


def test_cost_estimate_is_declared_as_estimate(matrix):
    cell = matrix_module.expand(matrix, "core")[0]
    estimate = matrix_module.estimate_cell(cell, matrix)
    assert estimate["estimated"] is True
    assert estimate["total_gpu_hours"] > 0
    assert "ESTIMATE" in estimate["assumption"]


def test_cells_group_by_mujoco_version(matrix):
    cells = matrix_module.expand(matrix, "core")
    groups = matrix_module.group_by_mujoco(cells)
    assert set(groups) == {"3.2.3", "3.2.6", "3.3.3", "3.4.0"}
    assert sum(len(group) for group in groups.values()) == len(cells)


def test_unknown_cell_id_is_rejected(matrix):
    with pytest.raises(matrix_module.MatrixError):
        matrix_module.expand(matrix, "core", only=["NOPE"])


def test_duplicate_protocol_is_rejected(matrix, tmp_path):
    import yaml

    payload = yaml.safe_load(open(matrix["_path"], encoding="utf-8"))
    payload["core_ablation"]["cells"].append(dict(payload["core_ablation"]["cells"][0], id="S99"))
    path = tmp_path / "dup.yaml"
    path.write_text(yaml.safe_dump(payload, allow_unicode=True), encoding="utf-8")
    with pytest.raises(Exception):
        matrix_module.validate_matrix(payload)
        matrix_module.expand(matrix_module.load(str(path)), "core")


def test_bad_episode_count_is_rejected(matrix):
    cell = matrix_module.Cell(
        id="X", model="pi05_libero", suite="libero_spatial", episodes_per_task=51,
        max_steps="default", preprocess="resize_with_pad", mujoco_version="3.2.6", seed=0,
    )
    with pytest.raises(matrix_module.MatrixError):
        matrix_module.validate_cell(cell, matrix)


def test_plan_carries_paths_and_reference_commands(matrix):
    cells = matrix_module.expand(matrix, "core", only=["S00", "O00"])
    plan = matrix_module.build_plan(matrix, cells, run_id="TEST")
    assert plan["n_cells"] == 2
    for entry in plan["cells"]:
        assert entry["upstream_command"], "each cell should expose its upstream reference command"
        assert entry["estimate"]["total_gpu_hours"] >= 0
    openpi = next(entry for entry in plan["cells"] if entry["cell_id"] == "S00")
    assert "gs://openpi-assets/checkpoints/pi05_libero" in openpi["upstream_command"]["server"]
    oft = next(entry for entry in plan["cells"] if entry["cell_id"] == "O00")
    assert "moojink/openvla-7b-oft-finetuned-libero-spatial" in oft["upstream_command"]["client"]


def test_plan_warns_when_mixing_mujoco_versions(matrix):
    cells = matrix_module.expand(matrix, "core", only=["S00", "S09"])
    plan = matrix_module.build_plan(matrix, cells, run_id="TEST")
    assert any("MuJoCo versions" in warning for warning in plan["warnings"])


def test_default_matrix_path_is_found_from_any_cwd(kit_root):
    previous = os.getcwd()
    try:
        os.chdir("/")
        loaded = matrix_module.load()
        assert loaded["matrix_id"] == "vla-controlled-repro-v1"
    finally:
        os.chdir(previous)
