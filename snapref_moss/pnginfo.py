# SPDX-License-Identifier: AGPL-3.0-only
"""Recover active txt2img cards from Forge infotext without embedding artwork."""
import hashlib
import json
import re

from .ref_fast import FAST
from .presets import FORMAT, LAYOUTS, number
from .references import ADV, DEFAULT_ROLES, MIX, MULTI, ROLES, SLOTS, link_source, resolve
from .validation import picture


def fingerprint(image):
    rgb = picture(image)
    return hashlib.sha256(str(rgb.size).encode() + rgb.tobytes()).hexdigest()[:16]


def from_info(params):
    if not params.get("SnapRef"):
        return ""
    try:
        return json.dumps(recipe(params))
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        return json.dumps({"error": "Incomplete SnapRef data. Choose a txt2img PNG from v1.2.0 or newer."})


def recipe(params):
    mode, _, precision = params["SnapRef"].rpartition(" v4 ")
    if params["SnapRef"] == "Character Ref Fast v2":
        mode, precision = "Character", FAST
    elif precision == FAST:
        raise ValueError
    bg = params.get("SnapRef background", "keep").capitalize()
    if precision not in ("FP8", "FP32", FAST) or bg not in ("Keep", "Transparency", "Remove", "Manual"):
        raise ValueError
    if precision == FAST and ("SnapRef regions" in params or "+" in params["SnapRef reference"]):
        raise ValueError
    indices = LAYOUTS[mode]
    ids = params["SnapRef reference"].split("+")
    if not 1 <= len(ids) <= 4 or any(not re.fullmatch("[0-9a-f]{16}", x) for x in ids):
        raise ValueError
    labels = list(DEFAULT_ROLES)
    weights = [0.] * len(SLOTS)
    slots = [None] * len(SLOTS)
    for entry in params["SnapRef cards"].split(" + "):
        slot, role, weight = entry.split()
        i = SLOTS.index(slot)
        if i not in indices or slots[i] is not None or role not in ROLES:
            raise ValueError
        slots[i] = role
        weights[i] = number(float(weight))
        if not weights[i]:
            raise ValueError
        if mode == ADV:
            labels[i] = role
    split = mode == ADV and str(params.get("SnapRef separate")) == "True"
    c = number(float(params.get("SnapRef character strength", params.get("SnapRef strength", 1))))
    s = number(float(params.get("SnapRef style strength", .85)))
    fidelity = number(float(params["SnapRef fidelity"]), 1)
    scale = number(float(params.get("SnapRef global strength", 1)))
    # Metadata lists fingerprints in attention order, all Character reads first.
    link = link_source(mode, params.get("SnapRef shared source"))
    groups = resolve(mode, slots, c, s, s, weights + labels + [split, scale], link=link)
    reads = [card for _, _, cards in groups for card in cards]
    if len(reads) != len(ids):
        raise ValueError
    found = {}
    for card, digest in zip(reads, ids):
        if found.setdefault(card.slot, digest) != digest or card.image != card.role:
            raise ValueError
    if len(found) != sum(x is not None for x in slots):
        raise ValueError
    # Empty primary slots in fixed layouts must stay muted when an extra replaces them.
    for i in indices:
        if slots[i] is None and not (i == 0 and mode != ADV or i == 4 and mode == MIX):
            weights[i] = 1.
    result = dict(adapter=precision, background=bg, format=FORMAT, mode=mode, levels=[c, fidelity, s if mode != MULTI else .85,
                s if mode == MULTI else .85, scale], roles=labels if mode == ADV else [],
                separate=split, weights=[weights[i] for i in indices],
                hashes=[found.get(SLOTS[i]) for i in indices])

    if link:
        result["link"] = link
        result["weights"][1 if link == "image" else 0] = 1.
    if "SnapRef regions" in params:
        from .region_record import decode
        result["regional"] = decode(params["SnapRef regions"], {
            card.slot: found[card.slot] for role, _, cards in groups if role != "Style" for card in cards})
    return result
