# SPDX-License-Identifier: AGPL-3.0-only
"""Portable regional state. Only store indices, settings and content digests."""
import base64
import json
import re

from .references import SLOTS, resolve

SPACE = "abs_centralized/yxyx"


def normalize(raw, portraits):
    if not isinstance(raw, dict) or raw.get("pending"):
        raise ValueError("Finish regional assignments before saving.")
    size = raw.get("size")
    digest = raw.get("layout_sha256")
    bindings = raw.get("bindings")
    if (type(raw.get("version")) is not int or raw["version"] != 1 or raw.get("enabled") is not True
            or raw.get("space", SPACE) != SPACE or not isinstance(size, list) or len(size) != 2
            or any(type(d) is not int or d <= 0 or d % 16 for d in size)
            or not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest)
            or not portraits or not isinstance(bindings, dict) or set(bindings) != set(portraits)):
        raise ValueError("Invalid regional layout or active portraits.")
    result = dict(version=1, enabled=True, size=size, layout_sha256=digest, space=SPACE, bindings={})
    for key, default, limit in (("influence", 1, 1), ("outside", 0, 1), ("feather", 32, 512)):
        value = raw.get(key, default)
        if type(value) not in (int, float) or not 0 <= value <= limit:
            raise ValueError("Invalid regional settings.")
        result[key] = value
    strict = raw.get("strict", result["influence"] == 1 and result["outside"] == 0)
    if type(strict) is not bool or strict and (result["influence"] != 1 or result["outside"]):
        raise ValueError("Invalid regional isolation settings.")
    result["strict"] = strict
    for slot, fingerprint in portraits.items():
        entry = bindings[slot]
        if (slot not in SLOTS or not isinstance(entry, dict) or entry.get("id") != fingerprint
                or not isinstance(fingerprint, str) or not re.fullmatch("[0-9a-f]{16}", fingerprint)):
            raise ValueError("Regional portrait changed. Remap before saving.")
        ids = entry.get("items")
        if ids not in ("global", "off") and (not isinstance(ids, list) or not ids or
                any(type(i) is not int or i < 0 for i in ids)):
            raise ValueError("Invalid regional item index.")
        if ids == "off" and result["influence"] != 1:
            raise ValueError("Off requires full regional influence.")
        result["bindings"][slot] = dict(id=fingerprint, items=ids)
    if len(json.dumps(result)) > 16384:
        raise ValueError("Regional configuration too long.")
    return result


def for_preset(raw, mode, levels, pics, weights, roles, split, hashes, link=""):
    c, _, s, shared, scale = levels
    groups = resolve(mode, pics, c, s, shared, [*weights, *roles, split, scale], link=link)
    return normalize(raw, {card.slot: hashes[card.slot] for role, _, cards in groups
                           if role != "Style" for card in cards})


def encode(record):
    return base64.urlsafe_b64encode(json.dumps(record, separators=(",", ":")).encode()).decode()


def decode(value, portraits):
    try:
        if not isinstance(value, str) or len(value) > 22000:
            raise ValueError
        return normalize(json.loads(base64.b64decode(value, altchars=b"-_", validate=True)), portraits)
    except (ValueError, TypeError, RecursionError) as exc:
        raise ValueError("Invalid regional PNG data.") from exc
