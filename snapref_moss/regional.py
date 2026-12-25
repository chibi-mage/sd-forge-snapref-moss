# SPDX-License-Identifier: AGPL-3.0-only
"""Request-local output gates for SnapRef character attention."""
import hashlib
import json

import torch

from .vendor.attn import read_additive


def number(value, maximum):
    if type(value) not in (int, float) or not 0 <= value <= maximum:
        raise ValueError(f"Regional setting must be between 0 and {maximum}.")
    return value


def bind(raw, prompts, size, cards, fingerprints):
    if raw is None or raw == "":
        return None
    if isinstance(raw, str):
        if len(raw) > 16384:
            raise ValueError("Regional configuration too long.")
        raw = json.loads(raw)
    if not isinstance(raw, dict) or raw.get("version") != 1:
        raise ValueError("Expected regional configuration version 1.")
    if raw.get("enabled") is False:
        return None
    if raw.get("enabled") is not True or not cards:
        raise ValueError("Regional references require active character cards.")
    if raw.get("size") != list(size) or not prompts or len(set(prompts)) != 1:
        raise ValueError("Regional canvas or batch prompts differ. Remap the portraits.")
    prompt = prompts[0]
    if raw.get("prompt_sha256") != hashlib.sha256(prompt.encode()).hexdigest():
        raise ValueError("Regional prompt changed. Remap the portraits.")
    layout, _ = json.JSONDecoder().raw_decode(prompt.lstrip().replace(r"\(", "(").replace(r"\)", ")"))
    if not isinstance(layout, dict) or layout.get("bbox_coord_space") != "abs_centralized" or layout.get("bbox_format") != "yxyx":
        raise ValueError("Expected a compiled MOSS layout.")
    items = layout.get("items")
    mapping = raw.get("bindings")
    if not isinstance(items, list) or not isinstance(mapping, dict) or set(mapping) != {c.slot for c in cards}:
        raise ValueError("Map every active portrait exactly once.")
    w, h = size
    targets = []
    for card, digest in zip(cards, fingerprints, strict=True):
        entry = mapping[card.slot]
        if not isinstance(entry, dict) or entry.get("id") != digest:
            raise ValueError(f"Portrait changed at {card.slot}. Remap the portraits.")
        ids = entry.get("items")
        if ids in ("global", "off"):
            targets.append(ids)
            continue
        if not isinstance(ids, list) or not ids or any(type(i) is not int or not 0 <= i < len(items) for i in ids):
            raise ValueError("Invalid regional item index.")
        boxes = set()
        for i in ids:
            item = items[i]
            if not isinstance(item, dict) or item.get("label") not in ("character", "object"):
                raise ValueError("Only character and object boxes can be mapped.")
            box = item.get("bbox")
            if not isinstance(box, list) or len(box) != 4 or any(type(x) is not int for x in box):
                raise ValueError("Invalid regional box.")
            t, l, b, r = box
            l, r, t, b = l+w//2, r+w//2, t+h//2, b+h//2
            if not (0 <= l < r <= w and 0 <= t < b <= h):
                raise ValueError("Regional box outside canvas.")
            boxes.add((l, t, r, b))
        targets.append(tuple(sorted(boxes)))
    if "off" in targets and raw.get("influence", 1) != 1:
        raise ValueError("Off requires full regional influence. Set portrait weight to zero instead.")
    return Regional(size, targets, [c.weight for c in cards], number(raw.get("feather", 32), 512),
                    number(raw.get("outside", 0), 1), number(raw.get("influence", 1), 1))


class Regional:
    def __init__(self, size, targets, weights, feather, outside, influence):
        self.size, self.targets, self.weights = size, targets, weights
        self.feather, self.outside, self.influence = feather, outside, influence
        self.key = None
        self.calls = 0

    def prepare(self, shape, sizes, device, dtype):
        key = (tuple(shape), tuple(sizes), device, dtype)
        if self.key == key:
            return
        h, w = shape
        W, H = self.size
        if (w*16, h*16) != self.size or len(sizes) != len(self.targets):
            raise ValueError("Regional reference grid or key bank changed.")
        # MOSS flattens spatial dimensions in row-major order, before text.
        x = torch.arange(w, dtype=torch.float32)[None, :] * 16 + 8
        y = torch.arange(h, dtype=torch.float32)[:, None] * 16 + 8
        groups = {}
        for i, target in enumerate(self.targets):
            if target != "off":
                groups.setdefault(target, []).append(i)
        segments = []
        gates = []
        offsets = [0]
        for n in sizes:
            offsets.append(offsets[-1]+n)
        for target, indices in groups.items():
            gate = torch.ones(h, w) if target == "global" else torch.zeros(h, w)
            if target != "global":
                for l, t, r, b in target:
                    # Taper inwards at internal boundaries only.
                    dist = torch.full_like(gate, 1024.)
                    for d, edge in ((x-l, l == 0), (y-t, t == 0), (r-x, r == W), (b-y, b == H)):
                        if not edge:
                            dist = torch.minimum(dist, d)
                    inside = (x >= l) & (x < r) & (y >= t) & (y < b)
                    ramp = (dist / self.feather).clamp(0, 1) if self.feather else 1.
                    gate = torch.maximum(gate, inside.float()*ramp)
                if gate.max() == 0:
                    raise ValueError("Region misses all latent token centers. Enlarge the box.")
                gate = self.outside + (1-self.outside)*gate
            gates.append(gate.flatten())
            if indices[-1]-indices[0]+1 == len(indices):
                seg = slice(offsets[indices[0]], offsets[indices[-1]+1])
            else:
                seg = torch.cat([torch.arange(offsets[i], offsets[i+1]) for i in indices]).to(device)
            segments.append((seg, max(self.weights[i] for i in indices)/max(self.weights)))
        self.parts = []
        if gates:
            masks = torch.stack(gates)
            masks /= masks.sum(0).clamp_min(1)
            for (seg, scale), mask in zip(segments, masks):
                self.parts.append((seg, (mask*scale).to(device=device, dtype=dtype)[None,None,:,None]))
        self.full = len(gates) == 1 and bool(torch.all(gates[0] == 1)) and "off" not in self.targets
        self.key = key

    def read(self, q, k, v, lam, bias):
        self.calls += 1
        if self.full or self.influence == 0:
            return read_additive(q, k, v, lam, bias)
        result = torch.zeros_like(q)
        for seg, gate in self.parts:
            local = read_additive(q, k[:, :, seg], v[:, :, seg], lam, None if bias is None else bias[seg])
            result.addcmul_(local, gate)
        if self.influence < 1:
            result.lerp_(read_additive(q, k, v, lam, bias), 1-self.influence)
        return result
