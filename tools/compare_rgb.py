# SPDX-License-Identifier: AGPL-3.0-only
"""Compare two opaque RGB renders without comparing embedded metadata."""
import argparse
import hashlib
import json

import numpy as np
from PIL import Image


def read_rgb(path):
    with Image.open(path) as image:
        if image.mode != "RGB":
            raise ValueError(f"{path} must be an RGB image, got {image.mode}")
        return np.array(image)


def compare(left, right):
    a, b = read_rgb(left), read_rgb(right)
    if a.shape != b.shape:
        raise ValueError(f"Image dimensions differ: {a.shape} vs {b.shape}")
    d = np.abs(a.astype(np.float64) - b)
    return {
        "width": a.shape[1],
        "height": a.shape[0],
        "left_rgb_sha256": hashlib.sha256(a.tobytes()).hexdigest(),
        "right_rgb_sha256": hashlib.sha256(b.tobytes()).hexdigest(),
        "exact": bool(np.array_equal(a, b)),
        "mae": float(d.mean()),
        "rmse": float(np.sqrt((d ** 2).mean())),
        "within8_percent": float(100 * (d.max(axis=2) <= 8).mean()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("left")
    parser.add_argument("right")
    args = parser.parse_args()
    print(json.dumps(compare(args.left, args.right), indent=2))
