"""Policy adapters and the simulation environment.

Three checkpoints, three official code paths.  The runner owns the LIBERO episode loop
so that the protocol factors (episodes, max_steps, preprocessing, seed, MuJoCo) are
applied identically; the adapter owns only "how this checkpoint turns an observation
into the next action".

Every adapter mirrors its upstream evaluation script, and every adapter keeps the
upstream action-chunk semantics:

    openpi       replan_steps=5   (examples/libero/main.py)
    OpenVLA-OFT  num_open_loop_steps=8, then normalize+invert gripper (run_libero_eval.py)
    SmolVLA      n_action_steps from the checkpoint config; one predict_action_chunk per
                 chunk, and the base class refuses a chunk shorter than replan_steps

Heavy libraries are imported inside methods: `--dry-run` and the mock backend must work
on a CPU box with nothing but numpy and Pillow installed.
"""

from __future__ import annotations

import math
import os
import sys
from collections import deque
import hashlib
from typing import Any, Dict, Optional

import numpy as np

from . import preprocess as _preprocess


class BackendError(RuntimeError):
    """The requested checkpoint stack is not installed in this image."""


# --------------------------------------------------------------------------- geometry


def quat2axisangle(quat) -> np.ndarray:
    """quaternion (x, y, z, w) -> axis-angle. Copied from robosuite, as upstream does."""
    quat = np.asarray(quat, dtype=np.float64).copy()
    if quat[3] > 1.0:
        quat[3] = 1.0
    elif quat[3] < -1.0:
        quat[3] = -1.0
    denominator = np.sqrt(1.0 - quat[3] * quat[3])
    if math.isclose(float(denominator), 0.0):
        return np.zeros(3)
    return (quat[:3] * 2.0 * math.acos(quat[3])) / denominator


def libero_state(obs: Dict[str, Any]) -> np.ndarray:
    """8-dim proprio used by every LIBERO stack: eef_pos(3) + axis_angle(3) + gripper_qpos(2)."""
    return np.concatenate(
        (
            np.asarray(obs["robot0_eef_pos"], dtype=np.float32),
            quat2axisangle(obs["robot0_eef_quat"]).astype(np.float32),
            np.asarray(obs["robot0_gripper_qpos"], dtype=np.float32),
        )
    )


def libero_images(obs: Dict[str, Any]) -> "tuple[np.ndarray, np.ndarray]":
    """Third-person and wrist frames, rotated 180 degrees (all three stacks do this)."""
    main = _preprocess.rotate_180(np.asarray(obs["agentview_image"]))
    wrist = _preprocess.rotate_180(np.asarray(obs["robot0_eye_in_hand_image"]))
    return main, wrist


# --------------------------------------------------------------------------- adapters


class PolicyAdapter:
    """Base class: one action per call, chunking handled inside."""

    backend = "base"

    def __init__(self, model_entry: Dict[str, Any], cell, options: Dict[str, Any]):
        self.model_entry = model_entry
        self.cell = cell
        self.options = options or {}
        self.preprocess_mode = cell.preprocess
        self.policy_input_res = int(model_entry["policy_input_res"])
        self._queue: deque = deque()
        self.n_calls = 0
        self.policy_ms_total = 0.0

    # -- hooks --------------------------------------------------------------
    def _infer(self, obs: Dict[str, Any], task_description: str) -> np.ndarray:
        raise NotImplementedError

    # -- public API ---------------------------------------------------------
    def reset(self) -> None:
        self._queue.clear()

    def act(self, obs: Dict[str, Any], task_description: str) -> np.ndarray:
        import time

        if not self._queue:
            started = time.perf_counter()
            chunk = np.asarray(self._infer(obs, task_description), dtype=np.float64)
            self.policy_ms_total += (time.perf_counter() - started) * 1000.0
            self.n_calls += 1
            if chunk.ndim == 1:
                chunk = chunk[None, :]
            if chunk.shape[1] != 7:
                raise BackendError(
                    "%s produced actions with %d dims; LIBERO needs 7 (delta EEF + gripper)"
                    % (self.backend, chunk.shape[1])
                )
            need = self._replan_steps()
            if chunk.shape[0] < need:
                # The adapter must hand over a whole chunk.  Returning a single action
                # while declaring replan_steps > 1 silently re-plans on every control
                # step and ignores the checkpoint's own action chunking.
                raise BackendError(
                    "%s returned %d action(s) but declares replan_steps=%d; the chunk "
                    "would be re-planned at every step" % (self.backend, chunk.shape[0], need)
                )
            self._queue.extend(chunk[:need])
        return np.asarray(self._queue.popleft(), dtype=np.float64)

    def _replan_steps(self) -> int:
        raise NotImplementedError

    def meta(self) -> Dict[str, Any]:
        return {
            "backend": self.backend,
            "action_horizon": self.model_entry.get("action_horizon"),
            "replan_steps": self._replan_steps_safe(),
            "policy_input_res": self.policy_input_res,
            "preprocess_impl": self.preprocess_impl,
            "control_mode": self.model_entry.get("control_mode"),
            "checkpoint": self.model_entry.get("checkpoint"),
            "model_revision": getattr(self, "model_revision", None),
        }

    def _replan_steps_safe(self) -> Optional[int]:
        try:
            return int(self._replan_steps())
        except Exception:
            return None

    def close(self) -> None:
        return None

    preprocess_impl = "pillow"

    # -- helpers ------------------------------------------------------------
    def _frame(self, image: np.ndarray) -> np.ndarray:
        frame, impl = _preprocess.apply(
            self.preprocess_mode, image, self.policy_input_res, impl=self.options.get("preprocess_impl", "auto")
        )
        self.preprocess_impl = impl
        return frame


class OpenpiAdapter(PolicyAdapter):
    """π0.5 LIBERO through the official openpi policy server (websocket).

    The LIBERO client runs in a Python 3.8/3.10 venv with robosuite/mujoco, the policy
    server in the openpi venv with JAX — that split is upstream's own design
    (examples/libero/compose.yml), so we keep it and talk over the socket.
    """

    backend = "openpi"

    def __init__(self, model_entry, cell, options):
        super().__init__(model_entry, cell, options)
        host = self.options.get("openpi_host", "127.0.0.1")
        port = int(self.options.get("openpi_port", 8000))
        try:
            from openpi_client import websocket_client_policy
        except Exception as error:  # pragma: no cover - GPU image only
            raise BackendError(
                "openpi_client is not importable. Install it with "
                "`uv pip install -e packages/openpi-client` from the openpi repo "
                "(or `pip install -e /opt/openpi/packages/openpi-client`): %s" % error
            )
        self._client = websocket_client_policy.WebsocketClientPolicy(host, port)
        self._replan = int(model_entry.get("replan_steps") or 5)
        self.model_revision = None

    def _replan_steps(self) -> int:
        return self._replan

    def _infer(self, obs, task_description):
        main, wrist = libero_images(obs)
        element = {
            "observation/image": self._frame(main),
            "observation/wrist_image": self._frame(wrist),
            "observation/state": libero_state(obs).astype(np.float32),
            "prompt": str(task_description),
        }
        result = self._client.infer(element)
        actions = np.asarray(result["actions"], dtype=np.float64)
        if actions.shape[0] < self._replan:
            raise BackendError(
                "policy returned %d actions but replan_steps=%d; check the server's action_horizon"
                % (actions.shape[0], self._replan)
            )
        return actions


class OFTAdapter(PolicyAdapter):
    """OpenVLA-OFT through its own experiment helpers (imported, not re-implemented)."""

    backend = "oft"

    def __init__(self, model_entry, cell, options):
        super().__init__(model_entry, cell, options)
        repo_root = self.options.get("oft_root") or os.environ.get("OPENVLA_OFT_ROOT", "/opt/openvla-oft")
        if repo_root not in sys.path:
            sys.path.insert(0, repo_root)
        try:
            import torch  # noqa: F401
            from experiments.robot.openvla_utils import (
                get_action_head,
                get_processor,
                get_proprio_projector,
            )
            from experiments.robot.robot_utils import get_action, get_model
        except Exception as error:  # pragma: no cover - GPU image only
            raise BackendError(
                "openvla-oft modules are not importable from %r. Clone "
                "https://github.com/moojink/openvla-oft and follow SETUP.md, or set "
                "OPENVLA_OFT_ROOT: %s" % (repo_root, error)
            )

        from types import SimpleNamespace

        # Fields read by the official helpers. center_crop is False on purpose: the
        # preprocessing factor is applied once, in this adapter, so that pad and crop
        # cells differ by exactly one transform.
        self.cfg = SimpleNamespace(
            model_family="openvla",
            pretrained_checkpoint=model_entry["checkpoint"],
            use_l1_regression=True,
            use_diffusion=False,
            num_diffusion_steps_train=50,
            num_diffusion_steps_inference=50,
            use_film=False,
            num_images_in_input=2,
            use_proprio=True,
            center_crop=False,
            num_open_loop_steps=int(model_entry.get("replan_steps") or 8),
            lora_rank=32,
            unnorm_key=cell.suite,
            load_in_8bit=False,
            load_in_4bit=False,
            task_suite_name=cell.suite,
            env_img_res=256,  # LIBERO render resolution (matrix libero.render_res)
        )

        self.model = get_model(self.cfg)
        self.processor = get_processor(self.cfg)
        self.proprio_projector = get_proprio_projector(self.cfg, self.model.llm_dim, proprio_dim=8)
        self.action_head = get_action_head(self.cfg, self.model.llm_dim)
        self._check_unnorm_key()

        from experiments.robot.robot_utils import (
            invert_gripper_action,
            normalize_gripper_action,
        )

        self._get_action = get_action
        self._normalize_gripper = normalize_gripper_action
        self._invert_gripper = invert_gripper_action
        self.model_revision = None

    def _check_unnorm_key(self) -> None:
        key = self.cfg.task_suite_name
        stats = getattr(self.model, "norm_stats", {}) or {}
        if key not in stats and "%s_no_noops" % key in stats:
            key = "%s_no_noops" % key
        if key not in stats:
            raise BackendError(
                "checkpoint %s has no normalisation stats for %r (available: %s)"
                % (self.cfg.pretrained_checkpoint, self.cfg.task_suite_name, sorted(stats))
            )
        self.cfg.unnorm_key = key

    def _replan_steps(self) -> int:
        return int(self.cfg.num_open_loop_steps)

    def _infer(self, obs, task_description):
        main, wrist = libero_images(obs)
        observation = {
            "full_image": self._frame(main),
            "wrist_image": self._frame(wrist),
            "state": libero_state(obs).astype(np.float32),
        }
        actions = self._get_action(
            self.cfg,
            self.model,
            observation,
            task_description,
            processor=self.processor,
            action_head=self.action_head,
            proprio_projector=self.proprio_projector,
            noisy_action_projector=None,
            use_film=False,
        )
        processed = []
        for action in actions:
            action = self._normalize_gripper(np.asarray(action, dtype=np.float64), binarize=True)
            action = self._invert_gripper(action)
            processed.append(action)
        return np.stack(processed)


class SmolVLAAdapter(PolicyAdapter):
    """SmolVLA through LeRobot's own policy + processor pipeline."""

    backend = "smolvla"

    def __init__(self, model_entry, cell, options):
        super().__init__(model_entry, cell, options)
        try:
            import torch  # noqa: F401
            from lerobot.configs import PreTrainedConfig
            from lerobot.policies.factory import make_pre_post_processors
            from lerobot.policies.smolvla.modeling_smolvla import SmolVLAPolicy
        except Exception as error:  # pragma: no cover - GPU image only
            raise BackendError(
                "lerobot is not importable. Install LeRobot with `pip install -e \".[smolvla,libero]\"` "
                "from https://github.com/huggingface/lerobot: %s" % error
            )

        checkpoint = model_entry["checkpoint"]
        revision = options.get("model_revision")
        config = PreTrainedConfig.from_pretrained(checkpoint, revision=revision)
        config.device = options.get("device", "cuda")
        self.policy = SmolVLAPolicy.from_pretrained(checkpoint, config=config, revision=revision)
        self.preprocessor, self.postprocessor = make_pre_post_processors(
            self.policy.config, pretrained_path=checkpoint, pretrained_revision=revision
        )
        self.model_revision = revision
        self._torch = __import__("torch")
        self._n_action_steps = int(getattr(self.policy.config, "n_action_steps", 1) or 1)
        self._img_keys = self._resolve_image_keys()

    def _resolve_image_keys(self):
        """Camera keys of the checkpoint's own preprocessor, not a hard-coded guess.

        SmolVLA LIBERO checkpoints name their cameras in `input_features`
        (observation.images.image/image2 for the base model, camera1/camera2/camera3 for
        some LeRobot datasets); building the batch with the wrong key fails inside the
        preprocessor at the first GPU run, so the keys are taken from the config.
        """
        features = getattr(self.policy.config, "input_features", None) or {}
        keys = sorted(str(key) for key in features if str(key).startswith("observation.images."))
        if len(keys) >= 2:
            return keys[0], keys[1]
        return "observation.images.image", "observation.images.image2"

    def _to_tensor(self, frame: np.ndarray):
        return self._torch.from_numpy(frame).float().permute(2, 0, 1).unsqueeze(0) / 255.0

    def _predict_chunk(self, batch):
        """One inference -> n_action_steps actions (LeRobot's own chunking)."""
        predict = getattr(self.policy, "predict_action_chunk", None)
        with self._torch.inference_mode():
            if predict is not None:
                chunk = predict(batch)
            else:  # older LeRobot: drive its internal queue n_action_steps times
                chunk = self._torch.stack(
                    [self.policy.select_action(batch) for _ in range(self._n_action_steps)], dim=1
                )
        chunk = self.postprocessor(chunk)
        if hasattr(chunk, "detach"):
            chunk = chunk.squeeze(0).detach().float().cpu().numpy()
        return np.asarray(chunk, dtype=np.float64)

    def reset(self) -> None:
        self.policy.reset()

    def _replan_steps(self) -> int:
        return self._n_action_steps

    def _infer(self, obs, task_description):
        main, wrist = libero_images(obs)
        key_main, key_wrist = self._img_keys
        batch = {
            key_main: self._to_tensor(self._frame(main)),
            key_wrist: self._to_tensor(self._frame(wrist)),
            "observation.state": self._torch.from_numpy(libero_state(obs).astype(np.float32)).unsqueeze(0),
            "task": [str(task_description)],
        }
        batch = self.preprocessor(batch)
        # exactly one inference per chunk; the queue in the base class delivers the rest
        return self._predict_chunk(batch)[: self._n_action_steps]


class MockAdapter(PolicyAdapter):
    """Synthetic policy used to exercise the whole pipeline on a CPU box.

    It is deterministic given (cell, task, init_idx) and the factor levels, so tests can
    assert exact rates.  Records carry synthetic=true and the analysis refuses to mix
    them with measured data without a warning.
    """

    backend = "mock"

    def __init__(self, model_entry, cell, options):
        super().__init__(model_entry, cell, options)
        self._replan = 5
        self.model_revision = None

    def _replan_steps(self) -> int:
        return self._replan

    def _infer(self, obs, task_description):
        return np.zeros((self._replan, 7), dtype=np.float64)


# --------------------------------------------------------------------------- factory


def create_adapter(model_entry: Dict[str, Any], cell, options: Dict[str, Any]) -> PolicyAdapter:
    backend = (options or {}).get("backend_override") or model_entry["backend"]
    if backend == "openpi":
        return OpenpiAdapter(model_entry, cell, options)
    if backend == "oft":
        return OFTAdapter(model_entry, cell, options)
    if backend == "smolvla":
        return SmolVLAAdapter(model_entry, cell, options)
    if backend == "mock":
        return MockAdapter(model_entry, cell, options)
    raise BackendError("unknown backend %r" % backend)


# --------------------------------------------------------------------------- env


class Environment:
    """Adapter over LIBERO's robosuite environment, built exactly as upstream does."""

    def __init__(self, cell, matrix, seed: int, settle_steps: int):
        self.cell = cell
        self.matrix = matrix
        self.seed = seed
        self.settle_steps = settle_steps
        self.dummy_action = list(matrix["libero"]["dummy_action"])
        self._env = None
        self.task_description: Optional[str] = None
        self.task_name: Optional[str] = None

    def open(self, task_id: int) -> None:
        try:
            from libero.libero import benchmark, get_libero_path
            from libero.libero.envs import OffScreenRenderEnv
        except Exception as error:  # pragma: no cover - GPU image only
            raise BackendError(
                "LIBERO is not importable. Clone https://github.com/Lifelong-Robot-Learning/LIBERO "
                "and `pip install -e LIBERO`, then set PYTHONPATH: %s" % error
            )
        import os as _os

        suite = benchmark.get_benchmark_dict()[self.cell.suite]()
        task = suite.get_task(task_id)
        self.task_description = task.language
        self.task_name = "%s/%s" % (task.problem_folder, task.bddl_file)
        bddl = _os.path.join(get_libero_path("bddl_files"), task.problem_folder, task.bddl_file)
        resolution = self.cell.render_res(self.matrix)
        self._env = OffScreenRenderEnv(
            bddl_file_name=bddl, camera_heights=resolution, camera_widths=resolution
        )
        # openpi/OFT comment: the environment seed moves object positions even when the
        # initial state is fixed, so it is a controlled factor, not a detail.
        self._env.seed(self.seed)

    def init_states(self, task_id: int) -> np.ndarray:
        from libero.libero import benchmark

        suite = benchmark.get_benchmark_dict()[self.cell.suite]()
        return suite.get_task_init_states(task_id)

    def reset_to(self, init_state) -> Dict[str, Any]:
        self._env.reset()
        return self._env.set_init_state(init_state)

    def step(self, action):
        return self._env.step(action)

    def close(self) -> None:
        if self._env is not None:
            try:
                self._env.close()
            finally:
                self._env = None


class MockEnvironment(Environment):
    """Episode loop driver for the synthetic backend: numpy only, no simulator."""

    def open(self, task_id: int) -> None:
        self.task_description = "mock task %d" % task_id
        self.task_name = "mock/task_%d" % task_id
        self._env = True

    def close(self) -> None:
        self._env = None

    def init_states(self, task_id: int) -> np.ndarray:
        return np.zeros((50, 92), dtype=np.float32)

    def reset_to(self, init_state) -> Dict[str, Any]:
        return self._obs()

    def _obs(self) -> Dict[str, Any]:
        seed = int(hashlib.sha256((self.cell.id + str(self.seed)).encode()).hexdigest()[:8], 16)
        rng = np.random.default_rng(seed)
        return {
            "agentview_image": rng.integers(0, 256, (32, 32, 3), dtype=np.uint8),
            "robot0_eye_in_hand_image": rng.integers(0, 256, (32, 32, 3), dtype=np.uint8),
            "robot0_eef_pos": np.zeros(3, dtype=np.float32),
            "robot0_eef_quat": np.array([0.0, 0.0, 0.0, 1.0], dtype=np.float32),
            "robot0_gripper_qpos": np.zeros(2, dtype=np.float32),
        }

    def step(self, action):
        return self._obs(), 0.0, False, {}


def create_environment(cell, matrix, seed: int, backend: str) -> Environment:
    settle = int(matrix["libero"]["settle_steps"])
    if backend == "mock":
        return MockEnvironment(cell, matrix, seed, settle)
    return Environment(cell, matrix, seed, settle)


# --------------------------------------------------------------------------- mock truth


def mock_outcome(cell, matrix, task_id: int, init_idx: int) -> Dict[str, Any]:
    """Deterministic synthetic outcome with known factor effects (for tests and demos).

    Effects are explicitly artificial: episodes_per_task shrinks the initial-state sample
    (the prefix is easier), crop preprocessing loses one in twelve episodes, max_steps=720
    rescues a few, MuJoCo 3.3.3/3.4.0 cost a few points, seeds jitter.
    """
    import hashlib

    base = 0.86
    key = "%s|%s|%d|%d" % (cell.model, cell.suite, task_id, init_idx)
    u = int(hashlib.sha256(key.encode()).hexdigest()[:8], 16) / float(0xFFFFFFFF)

    rate = base
    if cell.episodes_per_task == 10:
        rate += 0.06  # prefix slice is easier
    elif cell.episodes_per_task == 20:
        rate += 0.03
    if cell.preprocess == "jpeg_center_crop_90":
        rate -= 0.09
    if cell.max_steps != "default":
        rate += 0.02 if int(cell.max_steps) >= 520 else 0.0
    if cell.mujoco_version == "3.3.3":
        rate -= 0.04
    elif cell.mujoco_version == "3.4.0":
        rate -= 0.16
    rate += {0: 0.0, 1: 0.015, 2: -0.015}.get(cell.seed, 0.0)
    rate = min(0.99, max(0.02, rate))

    success = u < rate
    max_steps = cell.resolved_max_steps(matrix)
    steps = int(round(max_steps * (0.35 + 0.5 * u))) if success else max_steps
    return {"success": bool(success), "steps_taken": max(1, steps)}
