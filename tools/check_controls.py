# SPDX-License-Identifier: AGPL-3.0-only
"""Verify saved Forge response images against on/off controls, using decoded RGB."""
import argparse
import hashlib
from pathlib import Path

from PIL import Image


def digest(path):
    with Image.open(path) as im:
        rgb = im.convert("RGB")
        return hashlib.sha256(str(rgb.size).encode() + rgb.tobytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("before", "enabled", "after", "zero", "changed_reference", "changed_fidelity"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    h = {name: digest(path) for name, path in vars(args).items()}
    if not h["before"] == h["after"] == h["zero"]:
        raise SystemExit("Disabled or zero-strength output drifted.")
    if len(set(h.values())) != 4:
        raise SystemExit("Expected distinct plain, active, swapped and fidelity-adjusted images.")
    print("Bypass, changed portrait and fidelity checks passed.")


if __name__ == "__main__":
    main()
