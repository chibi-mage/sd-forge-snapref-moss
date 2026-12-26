# SPDX-License-Identifier: AGPL-3.0-only
"""MOSS Ref Fast v2, single portrait. Request-local shared attention for Forge."""
import json

FAST = "Ref Fast v2"
FILE = "moss_ref_fast_v2_r64_ep11_best_step044810_loss43050.safetensors"
URL = "https://huggingface.co/dawn6666/ComfyUI-MOSS-Ref-Fast/blob/main/lora/" + FILE
TARGETS = ("q", "k", "v", "o")
READ = TARGETS + ("ffn_up_gate", "ffn_down")


def check(header):
    meta = json.loads((header.metadata() or {}).get("moss_ref_adapter", "{}"))
    if (meta.get("format"), meta.get("layers"), meta.get("rank"), meta.get("heads"),
            meta.get("dim"), meta.get("alpha"), meta.get("h_gap")) != (
            "moss-asym-dual/1", 42, 64, 24, 3072, 64, 4):
        raise ValueError("Expected Ref Fast v2 EP11.")
    keys = set(header.keys())
    for branch, names in (("ref", READ), ("tgt", TARGETS)):
        for i in range(42):
            for name in names:
                for side in "AB":
                    if f"{branch}.layers.{i}.{name}.{side}" not in keys:
                        raise ValueError("Incomplete Ref Fast v2 weights.")
    if not {"role", "r_kbias"} <= keys:
        raise ValueError("Missing Ref Fast v2 conditioning.")


def compatible(mode, groups=()):
    if mode != "Character" or (groups and (len(groups) != 1 or len(groups[0][2]) != 1)):
        raise ValueError("Ref Fast v2 needs Character mode with one active portrait. "
                         "Choose SnapRef v4 for additional views, styles, mixes or regions.")


class FastRun:
    style = None

    def __init__(self, kv, bias, target, height, fidelity):
        from .vendor.attn import pair_frequencies
        self.kv, self.target, self.height = kv, target, height
        self.both = fidelity < 1
        self.omega = pair_frequencies([32] * 4)[0]
        self.position = None
        keys = kv[:, :, 0].unflatten(-1, (24, 128))
        for start, part in zip((0, 64), bias.chunk(2, dim=-1)):
            keys[..., start:start+16].add_(part.to(keys)[None, :, None])
        self.original = [keys[..., j:j+32].clone() for j in (16, 80)]

    def position_keys(self, text, height):
        from .vendor.attn import rotate_pairs
        if self.position == (text, height):
            return
        keys = self.kv[:, :, 0].unflatten(-1, (24, 128))
        for offset, shift in ((0, text), (16, (height + self.height) / 2 + 4)):
            section = slice(offset, offset + 16)
            for i in range(len(self.target.layers)):
                a, b = (src[:, i, ..., section] for src in self.original)
                rotated = rotate_pairs(a, b, shift, self.omega[16+offset:32+offset])
                for j, value in zip((16, 80), rotated):
                    keys[:, i, ..., j+offset:j+offset+16].copy_(value)
        self.position = (text, height)

    def block(self, layer, args, extra, ops):
        import torch
        from .vendor.lora import add_delta, fused_slice
        from .vendor.runtime import split_rows
        x, mod, pe = args["img"], args["mod"], args["pe"]
        opts = args["transformer_options"]
        batch = x.shape[0]
        selected, other = split_rows(opts.get("cond_or_uncond") or [0], batch)
        if not self.both and not selected:
            return extra["original_block"](args)
        rows = None if self.both or not other else selected
        index = layer._srm_index
        bank = self.target.layer(index)
        tokens = slice(0, self.hw)
        y = ops.modulate(x, layer.norm1, mod, 0)
        if layer.fused_qkv:
            joined = layer.proj["qkv"](y)
            for name in TARGETS[:3]:
                add_delta(joined, y, bank[name], rows, tokens, fused_slice(name, joined.size(-1)//3))
            qkv = joined.chunk(3, -1)
        else:
            qkv = tuple(add_delta(layer.proj[n](y), y, bank[n], rows, tokens) for n in TARGETS[:3])
        ref = self.kv[:, index]
        if rows is None:
            out = ops.attention(layer, *qkv, pe, opts, ref.expand(batch, -1, -1, -1))
        else:
            idx = torch.tensor(rows, device=x.device)
            subset = [t.index_select(0, idx) for t in qkv]
            out = ops.attention(layer, *qkv, pe, opts)
            guided = ops.attention(layer, *subset, pe, opts, ref.expand(len(rows), -1, -1, -1))
            out.index_copy_(0, idx, guided)
        projected = add_delta(layer.proj["o"](out), out, bank["o"], rows, tokens)
        x = ops.residual(x, projected, mod, 2)
        gate = layer.proj["ffn_up_gate"](ops.modulate(x, layer.norm2, mod, 3))
        return {"img": ops.residual(x, ops.linear_input_act(layer.proj["ffn_down"], gate, "situ"), mod, 5)}


def create(weights, device, dtype, gain, fidelity, height, encode):
    from safetensors import safe_open
    from .vendor.lora import Bank
    with safe_open(str(weights), framework="pt") as f:
        def bank(prefix, names, scale):
            state = {k[len(prefix):]: f.get_tensor(k) for k in f.keys() if k.startswith(prefix)}
            return Bank(state, 42, names, scale, device, dtype)

        kv = encode(bank("ref.", READ, 1.), f.get_tensor("role"))
        return FastRun(kv, f.get_tensor("r_kbias") * gain, bank("tgt.", TARGETS, gain), height, fidelity)
