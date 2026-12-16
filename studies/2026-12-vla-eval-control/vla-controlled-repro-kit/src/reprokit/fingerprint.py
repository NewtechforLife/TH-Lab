"""Environment fingerprint written into every episode record and every card.

Anything that cannot be read stays None; the card then carries an unknown_reason.
Reading a version never imports a heavy library on the CPU test box: each import is
guarded and only the installed ones are reported.
"""

from __future__ import annotations

import os
import platform
import socket
import subprocess
from typing import Any, Dict, Optional


def _module_version(name: str) -> Optional[str]:
    try:
        module = __import__(name)
    except Exception:
        return None
    for attribute in ("__version__", "version"):
        value = getattr(module, attribute, None)
        if isinstance(value, str) and value:
            return value
    return None


def _gpu_name() -> Optional[str]:
    try:  # torch is only present in GPU images
        import torch

        if torch.cuda.is_available():
            return torch.cuda.get_device_name(0)
    except Exception:
        pass
    try:
        output = subprocess.run(
            ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=5,
        )
        if output.returncode == 0 and output.stdout.strip():
            return output.stdout.splitlines()[0].strip()
    except Exception:
        pass
    return None


def _git_commit(path: Optional[str]) -> Optional[str]:
    if not path or not os.path.isdir(os.path.join(path, ".git")):
        return None
    try:
        output = subprocess.run(
            ["git", "-C", path, "rev-parse", "HEAD"], capture_output=True, text=True, timeout=5
        )
        if output.returncode == 0:
            return output.stdout.strip()
    except Exception:
        return None
    return None


def collect(repo_root: Optional[str] = None) -> Dict[str, Any]:
    """Best-effort fingerprint of the current environment."""
    return {
        "host": socket.gethostname(),
        "gpu": _gpu_name(),
        "python": platform.python_version(),
        "torch": _module_version("torch"),
        "transformers": _module_version("transformers"),
        "jax": _module_version("jax"),
        "mujoco": _module_version("mujoco"),
        "robosuite": _module_version("robosuite"),
        "numpy": _module_version("numpy"),
        "code_commit": _git_commit(repo_root),
        "cuda_driver": os.environ.get("NVIDIA_DRIVER_VERSION"),
        "mujoco_gl": os.environ.get("MUJOCO_GL"),
        "pyopengl_platform": os.environ.get("PYOPENGL_PLATFORM"),
    }


def require_mujoco_version(expected: str) -> str:
    """Fail fast when the container's MuJoCo does not match the cell's build.

    MuJoCo is a controlled factor and it is baked into the image, so a mismatch is a
    broken experiment, not a warning.
    """
    version = _module_version("mujoco")
    if version is None:
        raise RuntimeError(
            "mujoco is not importable: this cell needs the LIBERO simulator image "
            "(MUJOCO_VERSION=%s)" % expected
        )
    if version != expected:
        raise RuntimeError(
            "MuJoCo version mismatch: cell needs %s but this image has %s. "
            "Build the image for this cell (MUJOCO_VERSION=%s) — never mix versions in one container."
            % (expected, version, expected)
        )
    return version
