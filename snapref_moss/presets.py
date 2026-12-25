# SPDX-License-Identifier: AGPL-3.0-only
"""Portable txt2img presets. No server paths or model settings in the file."""
import base64
import io
import json

from PIL import Image, ImageOps

from .references import ADV, MIX, MULTI, ROLES, SLOTS, link_source, resolve
from .validation import check_size

VIEWS = (0, 1, 2, 3)
LAYOUTS = {"Character": VIEWS, "Style": VIEWS, ADV: VIEWS,
           MIX: (0, 4, 5, 6), MULTI: (0, 7, 8, 9, 10)}
FORMAT = "snapref-moss/1"
LIMIT = 64 * 1024 * 1024


def pack(image):
    if image is None:
        return None
    check_size(image)
    buf = io.BytesIO()
    clean = image.convert("RGBA")
    clean.info.clear()
    clean.save(buf, format="PNG", compress_level=2)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def unpack(value):
    if value is None:
        return None
    if not isinstance(value, str) or len(value) > 32 * 1024 * 1024:
        raise ValueError("Each picture must fit within 24 MiB.")
    try:
        with Image.open(io.BytesIO(base64.b64decode(value, validate=True)),
                        formats=("PNG", "JPEG", "WEBP")) as image:
            check_size(image)
            result = ImageOps.exif_transpose(image).convert("RGBA")
            result.info.clear()
            return result
    except (ValueError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError("Invalid image. Use PNG, JPEG or WebP up to 24 MP.") from exc


def number(value, maximum=2):
    if type(value) not in (float, int) or not 0 <= value <= maximum:
        raise ValueError("Invalid preset slider value.")
    return value


def validate(mode, levels, images, weights, roles, separate, link=""):
    c, _, s, shared, scale = levels
    if mode == MULTI and c == 0:
        return
    resolve(mode, images, c, s, shared, [*weights, *roles, separate, scale], link=link)


def save(mode, levels, images, weights, roles, separate, link=""):
    indices = LAYOUTS[mode]
    if not any(images[i] is not None for i in indices):
        raise ValueError("Add a picture before saving.")
    link = link_source(mode, link)
    validate(mode, levels, images, weights, roles, separate, link)
    if link:
        images = list(images)
        images[4 if link == "image" else 0] = None
    pictures = [pack(images[i]) for i in indices]
    if any(len(p or "") > 32 * 1024 * 1024 for p in pictures):
        raise ValueError("Resize large references before saving.")
    result = dict(format=FORMAT, mode=mode, levels=levels, pictures=pictures,
                  weights=[weights[i] for i in indices],
                  roles=roles if mode == ADV else [], separate=mode == ADV and separate)
    if link:
        result["link"] = link
    if len(json.dumps(result)) > LIMIT:
        raise ValueError("Preset exceeds 64 MiB. Resize the references.")
    return result


def restore(data, images, weights, roles, separate):
    mode = data["mode"]
    indices = LAYOUTS[mode]
    if any(not isinstance(data[k], list) for k in ("pictures", "levels", "weights")):
        raise ValueError("Invalid preset fields.")
    if data["format"] != FORMAT or len(data["pictures"]) != len(indices) or len(data["weights"]) != len(indices):
        raise ValueError("Unrecognized preset format.")
    if mode == ADV:
        roles, separate = data["roles"], data["separate"]
        if (not isinstance(roles, list) or len(roles) != 4 or any(r not in ROLES for r in roles)
                or type(separate) is not bool):
            raise ValueError("Invalid roles in preset.")
    a, b, c, d, e = data["levels"]
    levels = [number(a), number(b, 1), number(c), number(d), number(e)]
    images, weights = list(images), list(weights)
    for i, value, w in zip(indices, data["pictures"], data["weights"]):
        images[i], weights[i] = unpack(value), number(w)
    if all(images[i] is None for i in indices):
        raise ValueError("The preset contains no pictures.")
    link = link_source(mode, data.get("link"))
    if link and images[4 if link == "image" else 0] is not None:
        raise ValueError("Unexpected second picture in a shared preset.")
    validate(mode, levels, images, weights, roles, separate, link)
    return mode, levels, images, weights, roles, separate


def arrange(action, data, mode, images, weights, roles):
    indices = LAYOUTS[mode]
    images, weights, roles = list(images), list(weights), list(roles)
    if action == "clear":
        images = [None] * len(SLOTS)
        weights = [1.] * len(SLOTS)
    elif action == "swap":
        i, j = (indices[x] for x in data["pair"])
        for values in (images, weights):
            values[i], values[j] = values[j], values[i]
        if mode == ADV:
            roles[i], roles[j] = roles[j], roles[i]
    elif action == "add":
        link = link_source(mode, data.get("link"))
        skip = (4 if link == "image" else 0) if link else None
        empty = [i for i in indices if i != skip and images[i] is None]
        pics = data["pictures"]
        if not pics or len(pics) > len(empty):
            raise ValueError(f"Only {len(empty)} empty slots. Nothing was added.")
        for i, value in zip(empty, pics):
            images[i], weights[i] = unpack(value), 1.
    else:
        raise ValueError("Unknown reference action.")
    return images, weights, roles
