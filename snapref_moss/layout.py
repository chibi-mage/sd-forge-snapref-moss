# SPDX-License-Identifier: AGPL-3.0-only
"""Read-only bridge between the compiled Forge prompt and regional sampling."""
import hashlib
import json
import re

from . import foreground as fg
from .references import resolve


def parse(prompt, size):
    w, h = size
    if any(type(d) is not int or d <= 0 or d % 16 for d in size):
        raise ValueError("Use positive canvas dimensions divisible by 16.")
    # Builder escapes parentheses for Forge. Keep already valid JSON escapes.
    text = re.sub(r'(?<!\\)((?:\\\\)*)\\([()])', r'\1\2', prompt.lstrip())
    try:
        layout, end = json.JSONDecoder().raw_decode(text)
    except (ValueError, RecursionError) as exc:
        raise ValueError("Send a layout from JSON Builder or paste a compiled prompt.") from exc
    if not isinstance(layout, dict) or layout.get("bbox_coord_space") != "abs_centralized" or layout.get("bbox_format") != "yxyx":
        raise ValueError("Open the layout in JSON Builder and choose Send to Prompt.")
    items = layout.get("items")
    if not isinstance(items, list) or not items:
        raise ValueError("Add at least one character box in JSON Builder.")
    preview = []
    for i, item in enumerate(items):
        if not isinstance(item, dict) or item.get("label") not in ("character", "object", "text"):
            raise ValueError(f"Invalid item {i+1}.")
        box = item.get("bbox")
        caption = item.get("caption")
        if not isinstance(caption, str) or not isinstance(box, list) or len(box) != 4 or any(type(x) is not int for x in box):
            raise ValueError(f"Invalid caption or rectangle at item {i+1}.")
        t, l, b, r = box
        x, y, right, bottom = l+w//2, t+h//2, r+w//2, b+h//2
        if not (0 <= x < right <= w and 0 <= y < bottom <= h):
            raise ValueError(f"Box {i+1} exceeds the canvas. Check the source dimensions.")
        preview.append(dict(label=item["label"], caption=caption, box=[x, y, right, bottom]))
    context = json.dumps({k:v for k,v in layout.items() if k != "items"}, sort_keys=True)
    return preview, hashlib.sha256(text[:end].encode()).hexdigest(), hashlib.sha256(context.encode()).hexdigest()


def snapshot(raw, mode, strength, style_strength, shared_strength, *values):
    """Read the same Gradio values and fingerprint function as the sampler."""
    result = {}
    try:
        request = json.loads(raw)
        result["serial"] = request["serial"]
        items, digest, context = parse(request["prompt"], request["size"])
        result.update(items=items, layout_sha256=digest, context=context)
        images, options = values[:11], values[11:]
        groups = resolve(mode, images, strength, style_strength, shared_strength, options)
        _, bg, masks = fg.settings(options)
        result["cards"] = [
            dict(slot=c.slot, id=fg.fingerprint(c.image, bg, masks.get(c.slot)))
            for role, _, cards in groups if role != "Style" for c in cards
        ]
        if not result["cards"]:
            raise ValueError("Add an active character portrait. Style stays global.")
    except (ValueError, KeyError, TypeError, IndexError, RecursionError, OSError) as exc:
        result["error"] = str(exc) if isinstance(exc, ValueError) else "Check the portrait and layout."
    return json.dumps(result)
