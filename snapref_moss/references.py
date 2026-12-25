# SPDX-License-Identifier: AGPL-3.0-only
"""Resolve UI slots into independent attention reads before any VAE work."""
from typing import NamedTuple

ADV = "Advanced Mix"
MIX = "Character + Style"
MULTI = "Multiple Characters"
BOTH = "Both"
ROLES = ("Character", "Style", BOTH)
DEFAULT_ROLES = ("Character", "Style", "Character", "Character")
SLOTS = ("image", "view-2", "view-3", "view-4", "style", "char-extra",
         "style-extra", "person2", "person3", "person4", "shared")


class Card(NamedTuple):
    slot: str
    image: object
    weight: float
    role: str


def link_source(mode, value):
    if value in (None, ""):
        return ""
    if mode != MIX or value not in ("image", "style"):
        raise ValueError("Choose Character or Style as the shared reference.")
    return value


def resolve(mode, images, strength, style_strength, shared_strength, options=(), *, link=None):
    """Options append eleven weights, four roles and a separate-people flag, then global strength."""
    defaults = (1.,) * len(SLOTS) + DEFAULT_ROLES + (False,)
    args = (*options, *defaults[len(options):])
    weights, roles, separate = args[:11], args[11:15], args[15]
    scale = options[16] if len(options) > 16 else 1.
    if type(scale) not in (int, float) or not 0 <= scale <= 2:
        raise ValueError("Global strength must be between 0 and 2.")
    if scale == 0:
        return []
    if mode == ADV:
        layout = list(enumerate(roles))
    elif mode == MULTI:
        layout = [(i, "Character") for i in (0, 7, 8, 9)] + [(10, "Style")]
        style_strength = shared_strength
        separate = True
    elif mode == MIX:
        source = link_source(mode, options[28] if link is None and len(options) > 28 else link)
        layout = ([(SLOTS.index(source), BOTH), (5, "Character"), (6, "Style")] if source else
                  [(0, "Character"), (5, "Character"), (4, "Style"), (6, "Style")])
        separate = False
    elif mode in ("Character", "Style"):
        layout = [(i, mode) for i in range(4)]
        style_strength = strength
        separate = False
    else:
        raise ValueError("Unknown SnapRef mode.")
    cards = []
    for i, role in layout:
        w = weights[i]
        if role not in ROLES:
            raise ValueError("Choose Character, Style or Both for each reference.")
        if not isinstance(w, (float, int)) or not 0 <= w <= 2:
            raise ValueError("Picture weights must be between 0 and 2.")
        if w and images[i] is not None:
            cards.append(Card(SLOTS[i], images[i], w, role))
    groups = []
    for name, gain in (("Character", strength), ("Style", style_strength)):
        if not gain or not any(role in (name, BOTH) for _, role in layout):
            continue
        if not 0 <= gain <= 2:
            raise ValueError("Strength must be between 0 and 2.")
        selected = [c for c in cards if c.role in (name, BOTH)]
        if mode == MULTI and name == "Character":
            if images[0] is None or images[7] is None:
                raise ValueError("Add portraits for Character 1 and Character 2.")
        if not selected:
            if mode not in (ADV, MULTI) and weights[next(i for i, r in layout if r in (name, BOTH))]:
                raise ValueError(f"Add a {name.lower()} reference or set its strength to zero.")
            continue
        if mode != ADV:
            first = next(i for i, role in layout if role in (name, BOTH))
            if weights[first] and images[first] is None:
                raise ValueError(f"Add a {name.lower()} reference or set its strength to zero.")
        if name == "Character" and separate and len(selected) > 1:
            name = MULTI
        groups.append((name, gain * scale, selected))
    if mode == ADV and not cards and not any(images[:4]):
        raise ValueError("Add at least one reference to Advanced Mix.")
    if sum(len(group) for _, _, group in groups) > 4:
        raise ValueError("Use up to four active reads. Both uses two. Lower a picture weight to zero or change its role.")
    return groups
