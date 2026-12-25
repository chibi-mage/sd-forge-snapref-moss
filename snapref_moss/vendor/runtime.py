"""Adapted from SnapRef Moss 4.1.0 (Apache-2.0, see LICENSE).
Modified for Forge Neo: only batch selection, reference rotation and the
block operations are retained. The host owns the model and request lifetime.
Optional regional reads gate the character residual before both projections.
"""
from __future__ import annotations
from typing import Sequence
import torch
from . import attn as A
from .lora import add_delta, fused_slice

class RowSel:
    """A set of batch rows with view access when they are contiguous."""

    def __init__(self, idx: Sequence[int], B: int):
        self.idx = [int(i) for i in idx]
        self.n, self.B = len(self.idx), B
        self.all = self.idx == list(range(B))
        contiguous = self.n > 0 and self.idx == list(range(self.idx[0], self.idx[0] + self.n))
        self.slice = slice(self.idx[0], self.idx[0] + self.n) if contiguous else None

    def take(self, t: torch.Tensor) -> torch.Tensor:
        if self.all:
            return t
        if self.slice is not None:
            return t[self.slice]
        return t.index_select(0, torch.tensor(self.idx, dtype=torch.long, device=t.device))

    @property
    def rows_arg(self):
        return None if self.all else (self.slice if self.slice is not None else self.idx)


def split_rows(cond_or_uncond: Sequence[int], B: int):
    """Batch rows of the positive (0) and the other entries; ComfyUI stacks equal chunks in cond_or_uncond order."""
    cu = list(cond_or_uncond)
    if not cu or B % len(cu):
        raise RuntimeError(f"SnapRef Moss: a batch of {B} does not split into the {len(cu)} cond/uncond parts ComfyUI "
                           "reports. Another custom node changed the batch on the way to the model.")
    per = B // len(cu)
    cond = [j * per + r for j, c in enumerate(cu) if c == 0 for r in range(per)]
    other = [j * per + r for j, c in enumerate(cu) if c != 0 for r in range(per)]
    return cond, other


# ---------------------------------------------------------------------------------------------------------------------
# The references' keys and values

class RefCache:
    """K/V of every block for the kept tokens of every reference, concatenated: kv (1, layers, 2, R, D).

    The keys were computed at f = 0 and are used at f = the call's text length (the geometry they were trained in), so
    they are rotated along the f axis. Only the f pairs of a head change. Their values at f = 0 are kept aside (an
    eighth of the K/V), and every rotation starts from them: however often the text length changes (a positive and a
    negative prompt of different lengths alternate at every step when fidelity is below 1), the keys are exactly what
    one rotation gives, with no rounding piling up in bf16."""

    def __init__(self, kv: torch.Tensor, sizes: Sequence[int], heads: int, axes_dim: Sequence[int], theta: float = 10000.0):
        self.kv, self.sizes = kv, [int(n) for n in sizes]
        self.heads, self.axes_dim, self.theta = int(heads), tuple(int(d) for d in axes_dim), float(theta)
        self.total = int(kv.shape[3])
        self.f_shift = 0.0
        head_dim = kv.shape[-1] // self.heads
        self.P = head_dim // 2
        omega, _ = A.pair_frequencies(self.axes_dim, self.theta)
        if omega.numel() != self.P:
            raise RuntimeError(f"SnapRef Moss: RoPE axes {self.axes_dim} give {omega.numel()} pairs, the model's heads have {self.P}")
        self.f_pairs = A.axis_pairs(self.axes_dim, 1)
        self.omega_f = omega[self.f_pairs]
        self._f0 = None          # (a, b): the f pairs' halves at f = 0, each (1, layers, R, heads, n_f)

    def _halves(self):
        k = self.kv[:, :, 0].unflatten(-1, (self.heads, 2 * self.P))            # a view: (1, layers, R, heads, head dim)
        fp = self.f_pairs
        return k[..., fp], k[..., self.P + fp.start:self.P + fp.stop]

    def rotate_to(self, f_shift: float) -> None:
        f_shift = float(f_shift)
        if f_shift == self.f_shift or self.total == 0:
            return
        a, b = self._halves()
        if self._f0 is None:
            if self.f_shift != 0.0:
                raise RuntimeError("SnapRef Moss: the reference keys lost their f = 0 values")
            self._f0 = (a.clone(), b.clone())
        a0, b0 = self._f0
        for i in range(self.kv.shape[1]):            # layer by layer: the float32 temporaries stay small
            ra, rb = A.rotate_pairs(a0[:, i], b0[:, i], f_shift, self.omega_f)
            a[:, i] = ra.to(a.dtype)
            b[:, i] = rb.to(b.dtype)
        self.f_shift = f_shift

    def keys_values(self, i: int):
        return self.kv[:, i, 0], self.kv[:, i, 1]

    @property
    def nbytes(self) -> int:
        n = self.kv.numel() * self.kv.element_size()
        if self._f0 is not None:
            n += sum(t.numel() * t.element_size() for t in self._f0)
        return n

def _project_qkv(block, y):
    if block.fused_qkv:
        return block.proj["qkv"](y).chunk(3, dim=-1)
    return block.proj["q"](y), block.proj["k"](y), block.proj["v"](y)


def _encode_forward(block, enc, x, mod, pe, to, ref, ref_kv, kv_out, mask):
    """A block while a reference is encoded: the reading-side increments on q, k, v, o, ffn_up_gate, ffn_down."""
    lo = enc.bank.layer(block._srm_index)
    if not lo:
        return block(x, mod, pe, to, ref, ref_kv, kv_out)
    if ref is not None:
        raise RuntimeError("SnapRef Moss: unexpected in-sequence references while encoding a reference")
    ops = enc.ops
    y = ops.modulate(x, block.norm1, mod, 0)
    if block.fused_qkv:
        qkv = block.proj["qkv"](y)
        D = qkv.shape[-1] // 3
        for t in ("q", "k", "v"):
            qkv = add_delta(qkv, y, lo.get(t), feat=fused_slice(t, D))
        q, k, v = qkv.chunk(3, dim=-1)
    else:
        q = add_delta(block.proj["q"](y), y, lo.get("q"))
        k = add_delta(block.proj["k"](y), y, lo.get("k"))
        v = add_delta(block.proj["v"](y), y, lo.get("v"))
    del y
    out = ops.attention(block, q, k, v, pe, to, ref_kv, kv_out, mask)
    del q, k, v
    x = ops.residual(x, add_delta(block.proj["o"](out), out, lo.get("o")), mod, 2)
    del out
    y = ops.modulate(x, block.norm2, mod, 3)
    u = add_delta(block.proj["ffn_up_gate"](y), y, lo.get("ffn_up_gate"))
    del y
    act = ops.situ(u) if lo.get("ffn_down") is not None else None      # the activated input the down projection sees
    f = add_delta(ops.linear_input_act(block.proj["ffn_down"], u, "situ"), act, lo.get("ffn_down"))
    return ops.residual(x, f, mod, 5)


def _add_rows(out: torch.Tensor, r: torch.Tensor, rows: RowSel, tokens: slice) -> torch.Tensor:
    """out[rows, tokens] += r, r already selected (rows.n, len(tokens), D); in place on the fresh attention output."""
    r = r.to(out.dtype)
    if rows.all:
        out[:, tokens] += r
    elif rows.slice is not None:
        out[rows.slice, tokens] += r
    else:
        idx = torch.tensor(rows.idx, dtype=torch.long, device=out.device)
        sub = out.index_select(0, idx)
        sub[:, tokens] += r
        out.index_copy_(0, idx, sub)
    return out


def _ref_heads(t: torch.Tensor, heads: int, B: int) -> torch.Tensor:
    h = t.reshape(t.shape[0], t.shape[1], heads, -1).transpose(1, 2)
    return h if B == h.shape[0] else h.expand(B, -1, -1, -1).contiguous()


def _read_forward(block, run, rows, x, mod, pe, to, mask):
    """A block in a read call: the base operations on the full batch, the TA read on the reading rows' image queries.
    mask (an additive bias on the text keys, e.g. a conditioning weight node) belongs to the block's own attention
    and is passed through; the read is a softmax over reference keys only and has no text key to bias."""
    C, row_scale = rows
    ops = run.ops
    i = block._srm_index
    H = block.num_heads
    HW = run.hw
    img = slice(0, HW)
    draw = run.draw.layer(i)

    y = ops.modulate(x, block.norm1, mod, 0)
    q, k, v = _project_qkv(block, y)
    # q~ = W_q h + dW_q h on the reading rows' image tokens, taken before anything normalizes q
    q_t = add_delta(C.take(q)[:, :HW].clone(), C.take(y)[:, :HW], draw.get("q"))
    if run.style is not None:
        style_draw = run.style.draw.layer(i)
        style_q = add_delta(C.take(q)[:, :HW].clone(), C.take(y)[:, :HW], style_draw.get("q"))
    del y
    out = ops.attention(block, q, k, v, pe, to, mask=mask)                # the base attention, every row
    del q, k, v
    k_r, v_r = run.cache.keys_values(i)
    q_th = ops.norm_rope_q(block, q_t, pe[:, :HW]).transpose(1, 2)
    read = run.regional.read if run.regional is not None else A.read_additive
    r = read(q_th, _ref_heads(k_r, H, C.n), _ref_heads(v_r, H, C.n), run.lam[i], bias=run.bias)
    if row_scale is not None:                                             # the negative rows read a smaller share
        r = r * row_scale.to(device=r.device, dtype=r.dtype).reshape(-1, 1, 1, 1)
    r = A.heads_merge(r)
    # o = W_o(native + r) + dW_o(r) on the reading rows' image tokens, W_o(native) everywhere else
    out = _add_rows(out, r, C, img)
    if run.style is not None:
        # Independently normalized reads. Each bank's output delta acts only on its own read.
        sk, sv = run.style.cache.keys_values(i)
        sq = ops.norm_rope_q(block, style_q, pe[:, :HW]).transpose(1, 2)
        sr = A.read_additive(sq, _ref_heads(sk, H, C.n), _ref_heads(sv, H, C.n),
                             run.style.lam[i], bias=run.style.bias)
        if row_scale is not None:
            sr = sr * row_scale.to(device=sr.device, dtype=sr.dtype).reshape(-1, 1, 1, 1)
        sr = A.heads_merge(sr)
        out = _add_rows(out, sr, C, img)
    o = block.proj["o"](out)
    o = add_delta(o, r, draw.get("o"), rows=C.rows_arg, tokens=img, x_selected=True)
    if run.style is not None:
        o = add_delta(o, sr, style_draw.get("o"), rows=C.rows_arg, tokens=img, x_selected=True)
    del out, r
    x = ops.residual(x, o, mod, 2)
    del o
    y = ops.modulate(x, block.norm2, mod, 3)
    y = block.proj["ffn_up_gate"](y)
    return ops.residual(x, ops.linear_input_act(block.proj["ffn_down"], y, "situ"), mod, 5)


# ---------------------------------------------------------------------------------------------------------------------
# One node run

class _Encode:
    __slots__ = ("bank", "ops")

    def __init__(self, bank, ops):
        self.bank, self.ops = bank, ops


class _Run:
    """What the blocks need in one model call. The reading rows are worked out from the batch a block actually
    receives and the cond_or_uncond it carries, not from what the wrapper saw: a wrapper further in may split or
    reorder the batch, and each part must still read (or not read) correctly."""

    __slots__ = ("ops", "cache", "draw", "lam", "bias", "hw", "uncond_scale", "_rows", "style", "regional")

    def __init__(self, ops, cache, draw, lam, bias, hw, uncond_scale):
        self.ops, self.cache, self.draw, self.lam, self.bias, self.hw = ops, cache, draw, lam, bias, hw
        self.uncond_scale = uncond_scale
        self.regional = None
        self.style = None
        self._rows = {}

    def rows(self, B: int, to):
        cu = tuple(to.get("cond_or_uncond") or (0,))
        key = (B, cu)
        if key not in self._rows:
            cond, other = split_rows(cu, B)
            scale = None
            if self.uncond_scale > 0.0 and other:        # every row reads, the others times uncond_scale
                scale = torch.ones(B, dtype=torch.float32)
                scale[other] = self.uncond_scale
                cond = list(range(B))
            self._rows[key] = (RowSel(cond, B), scale) if cond else None
        return self._rows[key]
