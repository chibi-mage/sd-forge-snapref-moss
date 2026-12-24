# SPDX-License-Identifier: Apache-2.0
"""Adapted from ComfyUI SnapRef Moss 4.1.0. Forge uses a local file only."""
from __future__ import annotations

import hashlib
import os
import threading
from collections import OrderedDict

import numpy as np

REPO, FILENAME, SCALE = "skytnt/anime-seg", "isnetis.onnx", 1024
_lock = threading.Lock()
_session = None
_cache: "OrderedDict[str, np.ndarray]" = OrderedDict()
CACHE_SIZE = 16

def _get_session(folder):
    global _session
    if _session is None:
        try:
            import onnxruntime as ort
        except (ImportError, OSError) as e:
            raise RuntimeError("onnxruntime is not installed. Install it into Forge's Python (pip install onnxruntime), "
                              "give the picture a mask, or use a picture with a transparent background.") from e
        path = str(folder / FILENAME)
        if not os.path.isfile(path):
            raise RuntimeError(f"Background removal needs {path}. Download from https://huggingface.co/{REPO} or select Keep.")
        opts = ort.SessionOptions()
        opts.log_severity_level = 3
        try:
            _session = ort.InferenceSession(path, sess_options=opts, providers=["CPUExecutionProvider"])
        except Exception as e:  # noqa: BLE001
            raise RuntimeError(f"onnxruntime could not open {path}: {type(e).__name__}: {e}") from e
    return _session


def _resize(a: np.ndarray, w: int, h: int) -> np.ndarray:
    """bilinear resize of a float32 [H, W, C] array, as cv2.resize(a, (w, h)) (half-pixel centres, no antialiasing):
    OpenCV itself when it is installed, the same sampling in torch otherwise"""
    try:
        import cv2
        out = cv2.resize(a, (w, h))
        return out if out.ndim == 3 else out[:, :, None]
    except ImportError:
        import torch
        t = torch.from_numpy(np.ascontiguousarray(a)).permute(2, 0, 1)[None]
        t = torch.nn.functional.interpolate(t, size=(h, w), mode="bilinear", align_corners=False, antialias=False)
        return t[0].permute(1, 2, 0).contiguous().numpy()


def isnetis_mask(img, folder) -> np.ndarray:
    """PIL RGB -> foreground in [0, 1], float32 [H, W] (dghs-imgutils 0.19 get_isnetis_mask, scale 1024)"""
    a = np.asarray(img.convert("RGB"))
    key = hashlib.sha1(a.tobytes() + str(a.shape).encode()).hexdigest()
    with _lock:
        hit = _cache.get(key)
        if hit is not None:
            _cache.move_to_end(key)
            return hit
        session = _get_session(folder)
        image = (a / 255).astype(np.float32)
        h0, w0 = image.shape[:2]
        h, w = (SCALE, int(SCALE * w0 / h0)) if h0 > w0 else (int(SCALE * h0 / w0), SCALE)
        h, w = max(1, h), max(1, w)
        ph, pw = SCALE - h, SCALE - w
        inp = np.zeros([SCALE, SCALE, 3], dtype=np.float32)
        inp[ph // 2:ph // 2 + h, pw // 2:pw // 2 + w] = _resize(image, w, h)
        out = session.run(None, {session.get_inputs()[0].name: np.transpose(inp, (2, 0, 1))[None]})[0][0]
        out = np.transpose(out, (1, 2, 0))[ph // 2:ph // 2 + h, pw // 2:pw // 2 + w]
        mask = np.ascontiguousarray(_resize(np.ascontiguousarray(out, dtype=np.float32), w0, h0)[:, :, 0], dtype=np.float32)
        _cache[key] = mask
        while len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)
        return mask
