"""The two controlled preprocessing modes.

Both are copies of upstream logic, kept here so that the *preprocessing* factor can be
applied identically to any checkpoint.  The point of the experiment is that the two
stacks disagree here, so the implementation must be the upstream one, not a lookalike.

resize_with_pad
    openpi, packages/openpi-client/src/openpi_client/image_tools.py
    PIL bilinear, aspect ratio kept, zero padded at the centre. Whole frame visible.

jpeg_center_crop_90
    openvla-oft, experiments/robot/openvla_utils.py
    JPEG encode(quality 95)/decode -> lanczos3 resize -> centre crop with 90 % of the
    area (linear 0.949) -> resize back. Edge 5 % of the frame is lost.

Parity
    ``impl="auto"`` (the default everywhere in the kit) always uses Pillow, for both
    modes, so that a pad-vs-crop contrast changes exactly one thing.  ``impl="tf"`` is
    an explicit opt-in that calls the upstream functions directly and is bit-faithful;
    it exists for ``check_parity()`` and is not used by the runner.  JPEG quantisation
    and Lanczos rounding can differ by at most a few grey levels between the two.  The
    runner records which implementation was used in every episode record
    (``preprocess_impl``), and ``check_parity()`` measures the difference.
"""

from __future__ import annotations

import io
from typing import Any, Dict, Tuple

import numpy as np
from PIL import Image

__all__ = [
    "PREPROCESS_MODES",
    "apply",
    "rotate_180",
    "resize_with_pad",
    "jpeg_center_crop_90",
    "describe",
    "check_parity",
]

PREPROCESS_MODES = ("resize_with_pad", "jpeg_center_crop_90")

JPEG_QUALITY = 95          # tf.image.encode_jpeg default
CROP_SCALE = 0.9           # openvla-oft crop_scale
UPSTREAM_REF = {
    "resize_with_pad": "openpi_client.image_tools.resize_with_pad (PIL BILINEAR, pad)",
    "jpeg_center_crop_90": "openvla-oft openvla_utils.prepare_images_for_vla (JPEG q95 -> lanczos3 -> centre 90% -> resize)",
}


def rotate_180(image: np.ndarray) -> np.ndarray:
    """LIBERO frames arrive upside down; every stack flips both axes."""
    return np.ascontiguousarray(image[::-1, ::-1])


def resize_with_pad(image: np.ndarray, size: int, method: int = Image.BILINEAR) -> np.ndarray:
    """openpi image_tools.resize_with_pad, single image, returns uint8 HWC."""
    if image.shape[-3:-1] == (size, size):
        return image
    pil = Image.fromarray(image)
    cur_width, cur_height = pil.size  # PIL is (w, h)
    if cur_width == size and cur_height == size:
        return np.asarray(pil)
    ratio = max(cur_width / size, cur_height / size)
    resized_height = int(cur_height / ratio)
    resized_width = int(cur_width / ratio)
    resized = pil.resize((resized_width, resized_height), resample=method)
    canvas = Image.new(resized.mode, (size, size), 0)
    pad_height = max(0, int((size - resized_height) / 2))
    pad_width = max(0, int((size - resized_width) / 2))
    canvas.paste(resized, (pad_width, pad_height))
    return np.asarray(canvas)


def jpeg_center_crop_90(image: np.ndarray, size: int, impl: str = "pillow") -> np.ndarray:
    """openvla-oft image path: JPEG round trip, lanczos3 resize, centre 90 % crop."""
    if impl == "tf":
        return _jpeg_center_crop_90_tf(image, size)

    buffer = io.BytesIO()
    Image.fromarray(image).convert("RGB").save(buffer, format="JPEG", quality=JPEG_QUALITY)
    buffer.seek(0)
    decoded = Image.open(buffer).convert("RGB")
    if decoded.size != (size, size):
        decoded = decoded.resize((size, size), resample=Image.LANCZOS)

    # centre crop of CROP_SCALE *area*: linear factor sqrt(0.9)
    linear = float(np.sqrt(CROP_SCALE))
    width, height = decoded.size
    new_w, new_h = int(round(width * linear)), int(round(height * linear))
    left = (width - new_w) // 2
    top = (height - new_h) // 2
    cropped = decoded.crop((left, top, left + new_w, top + new_h))
    restored = cropped.resize((size, size), resample=Image.BILINEAR)
    return np.asarray(restored).astype(np.uint8)


def _jpeg_center_crop_90_tf(image: np.ndarray, size: int) -> np.ndarray:
    """Upstream implementation (TensorFlow), used when tensorflow is available."""
    import tensorflow as tf  # local import: only the GPU/ofT images have it

    encoded = tf.image.encode_jpeg(np.asarray(image, dtype=np.uint8))
    decoded = tf.io.decode_image(encoded, expand_animations=False, dtype=tf.uint8)
    resized = tf.image.resize(decoded, (size, size), method="lanczos3", antialias=True)
    resized = tf.cast(tf.clip_by_value(tf.round(resized), 0, 255), tf.uint8)

    batch = tf.expand_dims(tf.image.convert_image_dtype(resized, tf.float32), 0)
    linear = float(np.sqrt(CROP_SCALE))
    offsets = (1.0 - linear) / 2.0
    boxes = tf.stack([[offsets, offsets, offsets + linear, offsets + linear]])
    cropped = tf.image.crop_and_resize(batch, boxes, tf.range(1), (size, size))
    cropped = tf.image.convert_image_dtype(tf.clip_by_value(cropped, 0, 1), tf.uint8, saturate=True)
    return cropped.numpy()[0]


def _resolve_impl(mode: str, impl: str) -> str:
    """Which implementation of the mode is used.

    The preprocessing factor exists to isolate *one* transform between two cells, so
    the library must not change with the mode.  ``auto`` therefore always means
    Pillow, for both modes: the earlier version silently used TensorFlow for
    ``jpeg_center_crop_90`` whenever TF was importable (it is, in the ``oft`` image)
    and Pillow for ``resize_with_pad``, which made every pad-vs-crop comparison a
    comparison of two libraries at once.  ``impl="tf"`` is the explicit opt-in and
    is meant for the parity measurement only.
    """
    if impl in ("pillow", "tf"):
        return impl
    if impl != "auto":
        raise ValueError("unknown preprocessing implementation %r (pillow, tf, auto)" % (impl,))
    return "pillow"


def apply(mode: str, image: np.ndarray, size: int, impl: str = "auto") -> Tuple[np.ndarray, str]:
    """Apply a preprocessing mode to one frame. Returns (uint8 HWC image, impl used)."""
    if mode not in PREPROCESS_MODES:
        raise ValueError("unknown preprocessing mode %r (choose from %s)" % (mode, list(PREPROCESS_MODES)))
    image = np.ascontiguousarray(image)
    if image.dtype != np.uint8:
        image = np.clip(image, 0, 255).astype(np.uint8)
    chosen = _resolve_impl(mode, impl)
    if mode == "resize_with_pad":
        if chosen == "tf":
            raise ValueError(
                "resize_with_pad has no TensorFlow implementation upstream (openpi uses "
                "PIL BILINEAR); use the default pillow path so that the two modes share "
                "one library"
            )
        return resize_with_pad(image, size).astype(np.uint8), "pillow"
    if chosen == "tf":
        try:
            import tensorflow  # noqa: F401
        except Exception as error:  # pragma: no cover - TF absent on the CPU box
            raise ValueError(
                "impl='tf' was requested but TensorFlow is not importable (%s); install "
                "tensorflow or use the default pillow path" % error
            )
    return jpeg_center_crop_90(image, size, impl=chosen), chosen


def describe() -> Dict[str, Any]:
    """Metadata block written into the reproducibility card."""
    return {
        "modes": {
            "resize_with_pad": {
                "upstream": UPSTREAM_REF["resize_with_pad"],
                "kernel": "PIL BILINEAR",
                "padding": "zero, centred",
                "field_of_view": "full frame preserved",
            },
            "jpeg_center_crop_90": {
                "upstream": UPSTREAM_REF["jpeg_center_crop_90"],
                "kernel": "JPEG(q=%d) round trip -> LANCZOS3 -> centre crop %.1f %% area -> BILINEAR" % (
                    JPEG_QUALITY, CROP_SCALE * 100),
                "padding": "none",
                "field_of_view": "central %.1f %% of each axis (edge %.1f %% lost)" % (
                    float(np.sqrt(CROP_SCALE)) * 100, (1 - float(np.sqrt(CROP_SCALE))) * 100),
            },
        },
        "crop_scale": CROP_SCALE,
        "jpeg_quality": JPEG_QUALITY,
    }


def check_parity(size: int = 224, seed: int = 0) -> Dict[str, Any]:
    """Compare the Pillow and TensorFlow paths on a deterministic synthetic frame."""
    rng = np.random.default_rng(seed)
    frame = rng.integers(0, 256, size=(256, 256, 3), dtype=np.uint8)
    result: Dict[str, Any] = {"size": size, "available": {}}
    pillow_crop, _ = apply("jpeg_center_crop_90", frame, size, impl="pillow")
    pillow_pad, _ = apply("resize_with_pad", frame, size, impl="pillow")
    result["shapes"] = {"pad": list(pillow_pad.shape), "crop": list(pillow_crop.shape)}
    result["mean_abs_diff_pad_vs_crop"] = float(
        np.abs(pillow_pad.astype(np.int16) - pillow_crop.astype(np.int16)).mean()
    )
    try:
        import tensorflow  # noqa: F401

        tf_crop, impl = apply("jpeg_center_crop_90", frame, size, impl="tf")
        result["available"]["tensorflow"] = True
        result["impl_used"] = impl
        result["mean_abs_diff_pillow_vs_tf"] = float(
            np.abs(pillow_crop.astype(np.int16) - tf_crop.astype(np.int16)).mean()
        )
        result["max_abs_diff_pillow_vs_tf"] = int(
            np.abs(pillow_crop.astype(np.int16) - tf_crop.astype(np.int16)).max()
        )
    except Exception as error:  # pragma: no cover - tensorflow is absent on the CPU box
        result["available"]["tensorflow"] = False
        result["impl_used"] = "pillow"
        result["note"] = "tensorflow not installed: pure-Pillow path, parity unmeasured (%s)" % error
    return result
