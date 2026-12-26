# SPDX-License-Identifier: AGPL-3.0-only
"""Character-only token selection. Style always reads the original picture."""
import hashlib
import numpy as np

from .references import SLOTS
from .validation import decode, picture
from .vendor import imaging

from . import ref_fast

FILES = {ref_fast.FAST: ref_fast.FILE, "FP8": "snapref_moss_v4_fp8.safetensors", "FP32": "snapref_moss_v4.safetensors"}
BACKGROUNDS = ("Keep", "Transparency", "Manual", "Remove")
MASK_SLOTS = tuple(SLOTS[i] for i in (0, 1, 2, 3, 5, 7, 8, 9))


def validate(precision, bg):
    if precision not in tuple(FILES) or bg not in BACKGROUNDS:
        raise ValueError("Choose SnapRef FP8, FP32 or Ref Fast v2 and a supported character background setting.")
    return precision, bg


def settings(options):
    precision = options[17] if len(options) > 17 else "FP8"
    bg = options[18] if len(options) > 18 else "Keep"
    validate(precision, bg)
    masks = dict(zip(MASK_SLOTS, options[19:27]))
    if len(options) > 29 and options[28] == "style":
        masks["style"] = options[29]
    return precision, bg, masks


def check_masks(groups, background, masks):
    if background != "Manual":
        return
    portraits = [c for name, _, cards in groups if name != "Style" for c in cards]
    if portraits and not any(masks.get(c.slot) is not None for c in portraits):
        raise ValueError("Add at least one character mask or choose Transparency.")
    for card in portraits:
        mask = masks.get(card.slot)
        if mask is not None and hasattr(card.image, "size") and hasattr(mask, "size") and mask.size != card.image.size:
            raise ValueError(f"Mask dimensions must match the reference in {card.slot}.")


def fingerprint(image, background="Keep", mask=None):
    rgb, alpha = decode(image)
    digest = hashlib.sha256(str(rgb.size).encode() + rgb.tobytes())
    if background != "Keep" and alpha is not None:
        digest.update(b"alpha" + alpha.tobytes())
    if background == "Manual" and mask is not None:
        digest.update(b"mask" + picture(mask).convert("L").tobytes())
    return digest.hexdigest()[:16]


def prepare(image, background, mask, folder):
    rgb, alpha = decode(image)
    if background == "Keep":
        return rgb, None
    if background == "Manual" and mask is not None:
        cut = picture(mask)
        if cut.size != rgb.size:
            raise ValueError("Supply a black and white mask with the same dimensions as its reference.")
        matte = 255 - np.asarray(cut.convert("L"))
        alpha = matte if alpha is None else np.minimum(alpha, matte)
        rgb = imaging.whiten_transparent(rgb, alpha)
    if alpha is None and background != "Remove":
        return rgb, None
    ref, geom = imaging.fit_ref(rgb)
    if alpha is None:
        from .vendor import matting
        fg = matting.isnetis_mask(ref, folder)
    else:
        fg = imaging.fit_mask(alpha, tuple(geom[:2]), tuple(geom[2:]))
    keep = np.flatnonzero(imaging.token_mask_from_pixels(fg))
    if not len(keep):
        raise ValueError("No character foreground remained. Check mask polarity or use Keep.")
    return rgb, keep
