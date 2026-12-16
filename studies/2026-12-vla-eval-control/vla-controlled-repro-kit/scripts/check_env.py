#!/usr/bin/env python3
"""Environment check for a GPU box: one command that says whether this image can run a cell.

    python scripts/check_env.py --expect-mujoco 3.2.6 --render

Checks, in order:
  1. the fingerprint the cards will record (python/torch/transformers/jax/mujoco/robosuite/GPU)
  2. MuJoCo version against the expected build arg
  3. LIBERO import, the four suites and the initial-state array shape (50 per task)
  4. EGL rendering: create one OffScreenRenderEnv, step once, read a frame (--render)
  5. the checkpoint of each model whose stack is installed (--checkpoints, network)

It never writes into the run directory; it only reports. Exit code 0 means a cell can start.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from reprokit import fingerprint  # noqa: E402


def check_versions(expected_mujoco: str) -> list:
    problems = []
    info = fingerprint.collect()
    print("fingerprint:")
    for key in ("host", "gpu", "python", "mujoco", "robosuite", "torch", "transformers", "jax",
                "numpy", "cuda_driver", "mujoco_gl", "pyopengl_platform"):
        print("  %-20s %s" % (key, info.get(key)))

    if info.get("mujoco") is None:
        problems.append("mujoco is not importable (LIBERO simulator image required)")
    elif expected_mujoco and info["mujoco"] != expected_mujoco:
        problems.append(
            "mujoco %s != expected %s — rebuild with MUJOCO_VERSION=%s"
            % (info["mujoco"], expected_mujoco, expected_mujoco)
        )
    if info.get("robosuite") is None:
        problems.append("robosuite is not importable")
    if os.environ.get("MUJOCO_GL") != "egl":
        problems.append("MUJOCO_GL is %r; headless runs need egl" % os.environ.get("MUJOCO_GL"))
    return problems


def check_libero() -> list:
    problems = []
    try:
        from libero.libero import benchmark
    except Exception as error:
        return ["LIBERO is not importable: %s" % error]

    suites = ["libero_spatial", "libero_object", "libero_goal", "libero_10"]
    table = benchmark.get_benchmark_dict()
    for name in suites:
        if name not in table:
            problems.append("suite %s missing from LIBERO benchmark dict" % name)
            continue
        suite = table[name]()
        try:
            states = suite.get_task_init_states(0)
            print("  %-14s tasks=%d init_states[0]=%s" % (name, suite.n_tasks, getattr(states, "shape", "?")))
            if getattr(states, "shape", (0,))[0] != 50:
                problems.append("%s task 0 has %s initial states, expected 50" % (name, states.shape[0]))
        except Exception as error:
            problems.append("%s: could not load initial states (%s)" % (name, error))
    return problems


def check_render() -> list:
    try:
        import numpy as np
        from libero.libero import benchmark, get_libero_path
        from libero.libero.envs import OffScreenRenderEnv
    except Exception as error:
        return ["cannot import the renderer: %s" % error]

    suite = benchmark.get_benchmark_dict()["libero_spatial"]()
    task = suite.get_task(0)
    bddl = os.path.join(get_libero_path("bddl_files"), task.problem_folder, task.bddl_file)
    try:
        env = OffScreenRenderEnv(bddl_file_name=bddl, camera_heights=256, camera_widths=256)
        env.seed(0)
        env.reset()
        obs = env.set_init_state(suite.get_task_init_states(0)[0])
        obs, _r, _d, _i = env.step([0, 0, 0, 0, 0, 0, -1])
        frame = np.asarray(obs["agentview_image"])
        env.close()
    except Exception as error:
        return ["EGL render failed (%s). Try MUJOCO_GL=osmesa or check the driver's EGL support" % error]

    print("  render ok: agentview_image %s dtype=%s" % (frame.shape, frame.dtype))
    if frame.shape[:2] != (256, 256):
        return ["rendered frame is %s, expected 256x256" % (frame.shape,)]
    if not frame.any():
        return ["rendered frame is all zeros — the EGL context produced no image"]
    return []


def check_checkpoints() -> list:
    problems = []
    print("checkpoints:")
    try:
        from huggingface_hub import HfApi

        api = HfApi()
        for repo in ("moojink/openvla-7b-oft-finetuned-libero-spatial", "HuggingFaceVLA/smolvla_libero"):
            try:
                info = api.model_info(repo)
                print("  %-52s ok (sha %s)" % (repo, (info.sha or "")[:12]))
            except Exception as error:
                problems.append("%s not reachable: %s" % (repo, error))
    except Exception as error:
        problems.append("huggingface_hub not installed: %s" % error)
    print("  gs://openpi-assets/checkpoints/pi05_libero — downloaded by the openpi server on first use")
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expect-mujoco", default=os.environ.get("MUJOCO_VERSION", ""))
    parser.add_argument("--render", action="store_true", help="create one env and render a frame")
    parser.add_argument("--checkpoints", action="store_true", help="probe the Hugging Face checkpoints")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    problems = check_versions(args.expect_mujoco)
    if not problems or all("mujoco is not importable" not in p for p in problems):
        print("libero:")
        problems += check_libero()
        if args.render:
            print("render:")
            problems += check_render()
    if args.checkpoints:
        problems += check_checkpoints()

    if args.json:
        print(json.dumps({"ok": not problems, "problems": problems}, ensure_ascii=False, indent=2))
    if problems:
        print("\nPROBLEMS:")
        for problem in problems:
            print("  - %s" % problem)
        return 1
    print("\nOK: this image can start a cell")
    return 0


if __name__ == "__main__":
    sys.exit(main())
