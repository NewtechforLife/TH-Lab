"""Regressions for the CPU-fixable defects found by the critical audit.

Each test pins one item that used to be wrong in a way that only a GPU run (or a
reviewer) would have caught:

* the Dockerfile line continuation that made ``pip install`` receive a
  whitespace-only argument, so ``sim-base`` (and every target above it) died on
  the first instruction;
* the preprocessing factor being confounded with the image library: ``auto`` used
  TensorFlow for the crop and Pillow for the pad, so a pad-vs-crop contrast
  changed two things at once;
* the SmolVLA adapter returning a single action while declaring
  ``n_action_steps > 1``, which re-planned at every control step and ignored the
  checkpoint's chunking;
* the SmolVLA image keys being hard-coded instead of read from the checkpoint
  config, which is a KeyError at the first GPU run.

Run:  python -m pytest tests -q
"""

from __future__ import annotations

import os
import shlex
from types import SimpleNamespace

import numpy as np
import pytest

from reprokit import backends, preprocess

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCKERFILE = os.path.join(KIT_ROOT, "Dockerfile")


# --------------------------------------------------------------------------- Dockerfile
def _instructions(text: str):
    """(keyword, argument) pairs, joining line continuations the way Docker does."""
    logical, buffer = [], []
    for raw in text.splitlines():
        if raw.lstrip().startswith("#"):
            continue
        buffer.append(raw)
        if raw.endswith("\\"):
            continue
        logical.append("\n".join(buffer))
        buffer = []
    if buffer:
        logical.append("\n".join(buffer))
    out = []
    for block in logical:
        joined = block.replace("\\\n", "")
        parts = joined.split(None, 1)
        if len(parts) == 2:
            out.append((parts[0].upper(), parts[1]))
    return out


def _dockerfile_text() -> str:
    with open(DOCKERFILE, encoding="utf-8") as handle:
        return handle.read()


def test_dockerfile_backslashes_only_end_lines():
    """A backslash in the middle of a line escapes a space for the shell."""
    offenders = []
    for number, line in enumerate(_dockerfile_text().splitlines(), 1):
        count = line.count("\\")
        if count == 0:
            continue
        if count != 1 or not line.endswith("\\"):
            offenders.append((number, line))
    assert not offenders, offenders


def test_dockerfile_pip_install_arguments_tokenize_cleanly():
    """No whitespace-only argument reaches pip (the line-82 defect)."""
    checked = 0
    for keyword, argument in _instructions(_dockerfile_text()):
        if keyword != "RUN" or "pip" not in argument and "uv pip" not in argument:
            continue
        for command in argument.split("&&"):
            command = command.strip()
            if "pip install" not in command:
                continue
            tokens = shlex.split(command)
            bad = [token for token in tokens if token.strip() == ""]
            assert not bad, (command, tokens)
            checked += 1
    assert checked >= 3, checked


def test_dockerfile_targets_are_declared():
    text = _dockerfile_text()
    for target in ("analysis", "sim-base", "openpi", "openpi-server", "oft", "smolvla"):
        assert " AS %s\n" % target in text, target


# --------------------------------------------------------------------------- preprocessing
def test_preprocessing_auto_uses_one_library_for_both_modes():
    """pad and crop must differ by the transform only, never by the library."""
    frame = np.random.default_rng(0).integers(0, 256, (64, 48, 3), dtype=np.uint8)
    pad, impl_pad = preprocess.apply("resize_with_pad", frame, 32, impl="auto")
    crop, impl_crop = preprocess.apply("jpeg_center_crop_90", frame, 32, impl="auto")
    assert impl_pad == "pillow"
    assert impl_crop == "pillow"
    assert pad.shape == crop.shape == (32, 32, 3)


def test_preprocessing_tf_is_explicit_only():
    frame = np.zeros((16, 16, 3), dtype=np.uint8)
    # no upstream TF implementation of the pad path -> refuse instead of silently
    # comparing two different libraries
    with pytest.raises(ValueError):
        preprocess.apply("resize_with_pad", frame, 32, impl="tf")
    with pytest.raises(ValueError):
        preprocess.apply("jpeg_center_crop_90", frame, 32, impl="opencv")


def test_preprocessing_impl_is_recorded_per_frame():
    frame = np.zeros((16, 16, 3), dtype=np.uint8)
    _, impl = preprocess.apply("jpeg_center_crop_90", frame, 16)
    assert impl in ("pillow", "tf")


# --------------------------------------------------------------------------- chunking
class _StubAdapter(backends.PolicyAdapter):
    """Adapter with a programmable chunk length."""

    backend = "stub"

    def __init__(self, chunk_len, replan):
        self._chunk_len = chunk_len
        self._replan = replan
        self.calls = []
        # bypass PolicyAdapter.__init__: no cell / model entry needed here
        from collections import deque

        self._queue = deque()
        self.options = {}
        self.preprocess_mode = "resize_with_pad"
        self.policy_input_res = 224
        self.n_calls = 0
        self.policy_ms_total = 0.0
        self.preprocess_impl = "pillow"
        self.model_entry = {}

    def _replan_steps(self) -> int:
        return self._replan

    def _infer(self, obs, task_description):
        self.calls.append(len(self.calls))
        value = float(len(self.calls))
        return np.full((self._chunk_len, 7), value)


def test_adapter_rejects_single_action_for_a_chunk():
    """The old SmolVLA path returned one action with n_action_steps > 1."""
    adapter = _StubAdapter(chunk_len=1, replan=5)
    with pytest.raises(backends.BackendError):
        adapter.act({}, "task")


def test_adapter_uses_the_whole_chunk_before_replanning():
    adapter = _StubAdapter(chunk_len=5, replan=5)
    actions = [adapter.act({}, "task") for _ in range(12)]
    assert adapter.n_calls == 3
    values = [float(action[0]) for action in actions]
    assert values == [1.0] * 5 + [2.0] * 5 + [3.0] * 2


def test_smolvla_image_keys_come_from_the_checkpoint_config():
    def keys(features):
        stub = SimpleNamespace(
            policy=SimpleNamespace(config=SimpleNamespace(input_features=features))
        )
        return backends.SmolVLAAdapter._resolve_image_keys(stub)

    libero = {
        "observation.images.camera1": object(),
        "observation.images.camera2": object(),
        "observation.state": object(),
        "task": object(),
    }
    assert keys(libero) == ("observation.images.camera1", "observation.images.camera2")
    base = {"observation.images.image": object(), "observation.images.image2": object()}
    assert keys(base) == ("observation.images.image", "observation.images.image2")
    assert keys({}) == ("observation.images.image", "observation.images.image2")
