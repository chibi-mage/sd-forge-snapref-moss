# SPDX-License-Identifier: AGPL-3.0-only
"""Validate local adapter files and reference uploads before VAE work."""
import base64
import binascii
from functools import lru_cache
import io

from PIL import Image, ImageOps
from safetensors import safe_open, SafetensorError

from . import ref_fast
from .vendor import adapter, imaging


@lru_cache(maxsize=2)
def _check_header(path, stamp):
    # Cache only a successful check. Recheck after a replacement or new download.
    with safe_open(str(path), framework="pt") as weights:
        if path.name == ref_fast.FILE:
            return ref_fast.check(weights)
        adapter.check_meta(adapter.read_meta(path))
        if "lam" not in weights.keys():
            raise ValueError("Missing adapter weights")


def adapter_problem(path):
    try:
        stat = path.stat()
        _check_header(path, (stat.st_ino, stat.st_size, stat.st_mtime_ns))
    except FileNotFoundError:
        return f"Adapter missing. Add {path.name} to {path.parent}."
    except PermissionError:
        return f"Cannot read {path}. Check file permissions and try again."
    except (OSError, SafetensorError, ValueError, TypeError, AttributeError, OverflowError):
        if path.name == ref_fast.FILE:
            return f"Replace {path} with the complete Ref Fast v2 EP11 adapter."
        return (f"Invalid or incomplete adapter. Replace {path} with the full SnapRef MOSS v4 "
                "download and verify its SHA-256 against docs/validation.md.")
    return None


def check_size(image):
    if not isinstance(image, Image.Image):
        raise ValueError("Upload a reference image or disable SnapRef.")
    if min(image.size) < 16 or max(image.size) > 8192 or image.width * image.height > 24000000:
        raise ValueError("Choose an image between 16 and 8192 pixels per side, up to 24 MP.")


def decode(value):
    if isinstance(value, str) and value:
        data = value.partition(",")[2] if value.startswith("data:") else value
        if len(data) > 32 * 1024 * 1024:
            raise ValueError("Reference file is too large. Use a smaller PNG or JPEG.")
        try:
            raw = base64.b64decode(data, validate=True)
        except (ValueError, binascii.Error) as exc:
            raise ValueError("Invalid reference encoding. Send a base64 PNG or JPEG.") from exc
        try:
            value = Image.open(io.BytesIO(raw))
        except (OSError, ValueError, Image.DecompressionBombError, SyntaxError) as exc:
            raise ValueError("Cannot open reference image. Upload a valid PNG or JPEG.") from exc
    check_size(value)
    try:
        return imaging.to_rgb(ImageOps.exif_transpose(value))
    except (OSError, ValueError, SyntaxError) as exc:
        raise ValueError("Cannot decode reference image. Re-export it as PNG or JPEG.") from exc


def picture(value):
    return decode(value)[0]
