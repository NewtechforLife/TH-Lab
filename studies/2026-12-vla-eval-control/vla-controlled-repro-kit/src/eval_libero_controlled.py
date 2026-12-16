#!/usr/bin/env python3
"""Controlled LIBERO reproduction runner.

    # 1. see what would run, on any CPU box, with nothing installed
    python src/eval_libero_controlled.py --grid core --dry-run

    # 2. validate the whole pipeline on a laptop (synthetic, 3 episodes)
    python src/eval_libero_controlled.py --grid smoke --backend mock --out runs/smoke

    # 3. on a GPU box, inside the image built for the cell's MuJoCo version
    MUJOCO_VERSION=3.2.6 docker compose --profile openpi up openpi-server
    docker compose run --rm eval-openpi python src/eval_libero_controlled.py --cell S00

Exit codes: 0 success, 2 usage/matrix error, 3 runtime error while running cells.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reprokit import matrix as matrix_module  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run LIBERO protocol cells from configs/experiment_matrix.yaml",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--matrix", default=None, help="matrix yaml (default: configs/experiment_matrix.yaml)")
    parser.add_argument("--grid", default="core", choices=["core", "full", "A", "B", "C", "smoke"],
                        help="which cell set to run (default: core)")
    parser.add_argument("--cell", action="append", default=None,
                        help="cell id to run (repeatable, or comma separated); default: every cell of the grid")
    parser.add_argument("--model", default=None, help="filter by model registry key")
    parser.add_argument("--suite", default=None, help="filter by LIBERO suite")
    parser.add_argument("--backend", default=None, choices=["openpi", "oft", "smolvla", "mock"],
                        help="override the backend for every selected cell "
                             "(mock = synthetic pipeline test; records are marked synthetic)")
    parser.add_argument("--out", default=None, help="run directory (default: runs/<run_id>)")
    parser.add_argument("--run-id", default=None, help="run id (default: matrix id + timestamp)")
    parser.add_argument("--dry-run", action="store_true",
                        help="print the plan, the cell count and the log paths; touch no GPU and no simulator")
    parser.add_argument("--plan-json", default=None, help="write the plan to this path")
    parser.add_argument("--list-cells", action="store_true", help="list the selected cell ids and exit")

    parser.add_argument("--resume", dest="resume", action="store_true", default=True,
                        help="skip episodes already present in the run directory (default)")
    parser.add_argument("--no-resume", dest="resume", action="store_false", help="rerun every episode")
    parser.add_argument("--retry-errors", action="store_true", help="re-run episodes whose status is error")
    parser.add_argument("--max-episodes", type=int, default=None, help="stop each cell after N new episodes")
    parser.add_argument("--max-errors", type=int, default=None, help="abort a cell after N episode errors")
    parser.add_argument("--no-card", action="store_true", help="do not write reproducibility cards")

    parser.add_argument("--openpi-host", default=os.environ.get("OPENPI_HOST", "127.0.0.1"))
    parser.add_argument("--openpi-port", type=int, default=int(os.environ.get("OPENPI_PORT", "8000")))
    parser.add_argument("--oft-root", default=os.environ.get("OPENVLA_OFT_ROOT", "/opt/openvla-oft"))
    parser.add_argument("--model-revision", default=None, help="pin the checkpoint revision (commit sha)")
    parser.add_argument("--preprocess-impl", default="auto", choices=["auto", "pillow", "tf"])
    parser.add_argument("--skip-mujoco-check", action="store_true",
                        help="do not fail when the image's MuJoCo differs from the cell (breaks the factor)")
    parser.add_argument("--i-know-the-cost", action="store_true",
                        help="required to run --grid full: the full orthogonal grid is ~10^3 cells")
    parser.add_argument("--json", action="store_true", help="print the plan as JSON (with --dry-run)")
    return parser


def print_plan(plan) -> None:
    cell_width = max(6, max(len(entry["cell_id"]) for entry in plan["cells"]))
    header = "%-*s %-28s %-14s %4s %6s %-5s %-6s %3s %6s %8s" % (
        cell_width, "cell", "model", "suite", "E/t", "steps", "prep", "mujoco", "sd", "episodes", "est.h")
    print(header)
    print("-" * len(header))
    for entry in plan["cells"]:
        print("%-*s %-28s %-14s %4d %6d %-5s %-6s %3d %6d %8.2f" % (
            cell_width,
            entry["cell_id"],
            entry["model"],
            entry["suite"],
            entry["episodes_per_task"],
            entry["max_steps_resolved"],
            "pad" if entry["preprocess"] == "resize_with_pad" else "crop",
            entry["mujoco_version"],
            entry["seed"],
            entry["n_episodes"],
            entry["estimate"]["total_gpu_hours"],
        ))
    print()
    print("cells: %d   episodes: %d   est. GPU hours (1x A100, ESTIMATE): %.1f"
          % (plan["n_cells"], plan["n_episodes"], plan["est_gpu_hours"]))
    for version, group in plan["by_mujoco"].items():
        print("  MuJoCo %-6s : %d cells, %d episodes, %6.1f h  -> build with MUJOCO_VERSION=%s"
              % (version, len(group["cells"]), group["n_episodes"], group["est_gpu_hours"], version))
    if plan["warnings"]:
        print("\nwarnings:")
        for warning in plan["warnings"]:
            print("  - %s" % warning)
    print("\nepisode logs will be written to: <out>/episodes/<cell>.jsonl")
    print("cards will be written to:        <out>/cards/<cell>.reproducibility_card.yaml")


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    try:
        matrix = matrix_module.load(args.matrix)
    except matrix_module.MatrixError as error:
        print("matrix error: %s" % error, file=sys.stderr)
        return 2
    except FileNotFoundError as error:
        print("matrix file not found: %s" % error, file=sys.stderr)
        return 2

    if args.grid == "full" and not args.i_know_the_cost:
        print(
            "refusing --grid full without --i-know-the-cost: the full orthogonal grid is "
            "%d cells (see full_grid in the matrix) and would run ~10^5 episodes."
            % _full_grid_size(matrix),
            file=sys.stderr,
        )
        return 2

    try:
        cells = matrix_module.expand(
            matrix,
            grid=args.grid,
            only=args.cell,
            model=args.model,
            suite=args.suite,
        )
    except matrix_module.MatrixError as error:
        print("matrix error: %s" % error, file=sys.stderr)
        return 2

    if args.list_cells:
        for cell in cells:
            print(cell.id)
        return 0

    plan = matrix_module.build_plan(matrix, cells, run_id=args.run_id, backend_override=args.backend)

    out_root = args.out or os.path.join("runs", plan["run_id"])
    plan["out_root"] = os.path.abspath(out_root)
    _annotate_paths(plan, os.path.abspath(out_root), args)

    if args.dry_run:
        if args.json:
            print(json.dumps(plan, ensure_ascii=False, indent=2))
        else:
            print_plan(plan)
            print("\nrun directory: %s" % plan["out_root"])
            if len(cells) <= 6:
                print("per-cell paths:")
                for entry in plan["cells"]:
                    print("  %-6s %s" % (entry["cell_id"], entry["paths"]["episodes"]))
                    print("  %-6s %s" % ("", entry["paths"]["card"]))
            print("(dry run: nothing was executed)")
        if args.plan_json:
            os.makedirs(os.path.dirname(os.path.abspath(args.plan_json)) or ".", exist_ok=True)
            with open(args.plan_json, "w", encoding="utf-8") as handle:
                json.dump(plan, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        return 0

    # ---------------------------------------------------------------- real run
    from reprokit import runner  # imported late: dry runs need no GPU-side imports

    options = {
        "backend_override": args.backend,
        "resume": args.resume,
        "retry_errors": args.retry_errors,
        "max_episodes": args.max_episodes,
        "max_errors": args.max_errors,
        "no_card": args.no_card,
        "skip_mujoco_check": args.skip_mujoco_check,
        "openpi_host": args.openpi_host,
        "openpi_port": args.openpi_port,
        "oft_root": args.oft_root,
        "model_revision": args.model_revision,
        "preprocess_impl": args.preprocess_impl,
        "card_extra": {
            "command": " ".join([sys.executable] + sys.argv),
            "log_path": os.path.abspath(os.path.join(out_root, "logs")),
        },
    }
    try:
        summary = runner.run(cells, matrix, plan, out_root, options)
    except Exception as error:
        print("\nrun failed: %s: %s" % (type(error).__name__, error), file=sys.stderr)
        return 3

    print("\nrun %s finished: %d episodes, %.2f%% success" % (
        summary["run_id"], summary["n_episodes"], 100 * summary["rate"]))
    print("next: python src/analyze_causal_effects.py %s" % out_root)
    return 0


def _annotate_paths(plan, out_root: str, args) -> None:
    """Give every cell its concrete log, card and command, so a dry run is checkable."""
    import os as _os

    for entry in plan["cells"]:
        cell_id = entry["cell_id"]
        entry["paths"] = {
            "episodes": _os.path.join(out_root, "episodes", "%s.jsonl" % cell_id),
            "card": _os.path.join(out_root, "cards", "%s.reproducibility_card.yaml" % cell_id),
            "log": _os.path.join(out_root, "logs", "%s.log" % cell_id),
        }
        selector = "--cell %s" % cell_id if args.grid != "full" else "--grid %s --cell %s" % (args.grid, cell_id)
        entry["command"] = "python src/eval_libero_controlled.py %s --out %s" % (selector, out_root)


def _full_grid_size(matrix) -> int:
    spec = matrix["full_grid"]
    size = 1
    for key in ("models", "suites", "episodes_per_task", "max_steps", "preprocessing",
                "mujoco_version", "seed"):
        size *= len(spec[key])
    return size


if __name__ == "__main__":
    sys.exit(main())
