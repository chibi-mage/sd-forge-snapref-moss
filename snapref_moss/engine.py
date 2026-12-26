# SPDX-License-Identifier: AGPL-3.0-only
"""Up to four Character and Style references per Forge request. No global model patches."""
from functools import partial
import logging
import math

import torch

from backend.args import dynamic_args
from backend.nn import moss_image as moss
from backend.operations_mixed_precision import INPUT_ACT_EAGER
from . import ref_fast
from .vendor import adapter, imaging, runtime as rt

log = logging.getLogger(__name__)


class ForgeOps:
    @staticmethod
    def modulate(x, norm, mod, i):
        return moss.modulate(x, norm, mod, i, None)

    @staticmethod
    def residual(x, y, mod, i):
        return moss.residual(x, y, mod, i, None)

    @staticmethod
    def attention(block, q, k, v, pe, options, ref_kv=None, kv_out=None, mask=None):
        return moss.attention(q, k, v, block.q_norm, block.k_norm, pe,
                              block.num_heads, options, ref_kv, kv_out)

    @staticmethod
    def norm_rope_q(block, q, pe):
        q = q.view(*q.shape[:2], block.num_heads, -1)
        scale, _, stream = moss.weights_manual_cast(block.q_norm, q)
        with moss.main_stream_worker(scale, None, stream):
            return moss.ck.rms_rope_split_half1(q, pe, scale, block.q_norm.eps)

    situ = staticmethod(INPUT_ACT_EAGER["situ"])
    linear_input_act = staticmethod(moss.linear_input_act)


class Layer:
    """Read-only layer view with a request-local index for the adapter."""
    def __init__(self, layer, i):
        self.layer = layer
        self._srm_index = i

    def __getattr__(self, name):
        return getattr(self.layer, name)

    def __call__(self, *args):
        return self.layer(*args)


def prepare(vae, picture):
    ref, _ = imaging.fit_ref(picture)
    raw = vae.encode(torch.from_numpy(imaging.pixels(ref))[None])
    latent = vae.first_stage_model.process_in(raw)
    if tuple(latent.shape) != (1, 128, ref.height // 16, ref.width // 16):
        raise ValueError("Select the Flux2 VAE for MOSS Image Base.")
    return latent.cpu()


def encode(dm, latents, weights, device, dtype, strength, fidelity, mode, picture_weights):
    # Equivalent to Forge's preprocess_refs with the adapter's read deltas
    # and time-embedding role. Keep all changes local to the reference pass.
    # v4 exports the Style factors at the root and the Character subset separately.
    if weights.name == ref_fast.FILE:
        def build(bank, role):
            return encode_keys(dm, latents, device, dtype, bank, role, 0)[0]
        return ref_fast.create(weights, device, dtype, strength * picture_weights[0], fidelity,
                               latents[0][0].shape[-2], build)
    root = adapter.load(str(weights))
    if mode == "Style":
        if root.meta.get("arm") != "v4_style" or not (root.meta.get("branch") or {}).get("base_sha256"):
            raise ValueError("Style requires the full SnapRef v4 style adapter.")
        ad = root
    elif mode == "Multiple Characters":
        ad = root.multi
        if ad is None:
            raise ValueError("This adapter lacks the v4 multi-person weights.")
    elif mode == "Character":
        ad = root.character
    else:
        raise ValueError("Unknown SnapRef branch.")
    if ad is None or len(dm.layers) != ad.layers or dm.layers[0].num_heads != ad.heads:
        raise ValueError("Expected a SnapRef v4 adapter and matching MOSS Base.")
    try:
        bank, draw, role = ad.on(device, dtype)
    finally:
        ad.release()
    step = ad.meta.get("ref_rope_step", 0)
    if step not in (0, 1):
        raise ValueError("Unsupported SnapRef reference position step.")
    kv, sizes = encode_keys(dm, latents, device, dtype, bank, role, step)
    cache = rt.RefCache(kv, sizes, ad.heads, [ad.dim // ad.heads // 4] * 4)
    log.info("SnapRef encoded %d keys", cache.total)
    bias = None
    if len(set(picture_weights)) > 1:
        bias = torch.cat([torch.full((n,), math.log(w), dtype=torch.float32)
                          for n, w in zip(sizes, picture_weights)]).to(device)
    gain = strength * max(picture_weights)
    return rt._Run(ForgeOps, cache, draw, ad.lam.to(device) * gain, bias, 0, 1 - fidelity)


def encode_keys(dm, latents, device, dtype, bank, role, step):
    enc = rt._Encode(bank, ForgeOps)
    sizes = [len(indices) if indices is not None else z.shape[-2] * z.shape[-1]
             for z, indices in latents]
    # Encode each portrait independently. Write into one allocation so that
    # concatenation does not temporarily double the memory of four KV banks.
    kv = None
    start = 0
    for j, (latent, indices) in enumerate(latents):
        x = dm.video_embedder(latent.to(device, dtype).flatten(2).transpose(1, 2))
        offset = step * j
        shapes = [(1, 1)] * offset + [tuple(latent.shape[-2:])]
        pe = dm.rope(0, 0, 0, device, shapes)[:, offset:].contiguous()
        if kv is None:
            kv = x.new_empty((1, len(dm.layers), 2, sum(sizes), x.shape[2]))
            vec = dm.time_embedding(moss.timestep_embedding(torch.zeros(1, device=device), 256).to(x.dtype))
            if role is not None:
                vec = vec + role.to(vec)
            mod = dm.shared_block_modulation(vec).unflatten(-1, (6, -1)).unsqueeze(2).unbind(1)
        part = kv.narrow(3, start, sizes[j])
        # Preserve the full context during encoding, then select post-RoPE keys per layer.
        selected = torch.as_tensor(indices, device=device) if indices is not None else None
        scratch = x.new_empty((1, 2, x.shape[1], x.shape[2])) if selected is not None else None
        for i, block in enumerate(dm.layers):
            dest = part[:, i] if selected is None else scratch
            x = rt._encode_forward(Layer(block, i), enc, x, mod, pe, {}, None, None, dest, None)
            if selected is not None:
                part[:, i].copy_(dest.index_select(2, selected))
        start += sizes[j]
    return kv, sizes


def read_block(layer, run, args, extra):
    opts = args["transformer_options"]
    if isinstance(run, ref_fast.FastRun):
        if args["ref"] is not None or args["ref_kv"] is not None:
            raise RuntimeError("Disable MOSS reference conditioning before using Ref Fast.")
        return run.block(layer, args, extra, ForgeOps)
    rows = run.rows(args["img"].shape[0], opts)
    if rows is None:
        return extra["original_block"](args)
    if args["ref"] is not None or args["ref_kv"] is not None:
        raise RuntimeError("Disable native reference conditioning before using SnapRef.")
    out = rt._read_forward(layer, run, rows, args["img"], args["mod"], args["pe"], opts, None)
    return {"img": out}


class Session:
    def __init__(self, branches, weights, fidelity, regional=None):
        self.regional = regional
        self.branches = branches
        self.weights = weights
        self.fidelity = fidelity
        self.run = None
        self.reads = 0

    def apply(self, dm, previous, fn, args):
        def call(a):
            if previous is not None:
                return previous(fn, a)
            return fn(a["input"], a["timestep"], **a["c"])

        if self.fidelity == 1 and 0 not in args["cond_or_uncond"]:
            return call(args)
        if dynamic_args.get("ref_latents", []):
            raise ValueError("Turn off MOSS native reference conditioning for SnapRef.")
        c = dict(args["c"])
        opts = dict(c["transformer_options"])
        replacements = dict(opts.get("patches_replace", {}))
        dit = dict(replacements.get("dit", {}))
        # Preserve SLG's negative-branch skip, never replace another positive patch.
        if 0 in args["cond_or_uncond"] and any(("single_block", i) in dit for i in range(len(dm.layers))):
            raise RuntimeError("Another script is replacing MOSS blocks. Disable it before using SnapRef.")
        run = self.run
        if run is None:
            # ComfyUI Mix independently normalizes the two reads. The primary
            # run owns row selection and the optional style run owns its own KV.
            for name, latents, strength, picture_weights in self.branches:
                branch = encode(dm, latents, self.weights, args["input"].device,
                                fn.__self__.computation_dtype, strength, self.fidelity, name, picture_weights)
                if run is None:
                    run = branch
                else:
                    run.style = branch
            self.run = run
        run.hw = args["input"].shape[-2] * args["input"].shape[-1]
        if self.regional is not None:
            self.regional.prepare(args["input"].shape[-2:], run.cache.sizes, run.cache.kv.device, run.cache.kv.dtype)
            run.regional = self.regional
        if isinstance(run, ref_fast.FastRun):
            run.position_keys(c["c_crossattn"].shape[1], args["input"].shape[-2])
        else:
            run.cache.rotate_to(c["c_crossattn"].shape[1])
        if run.style is not None:
            run.style.hw = run.hw
            run.style.cache.rotate_to(c["c_crossattn"].shape[1])
        for i, block in enumerate(dm.layers):
            dit.setdefault(("single_block", i), partial(read_block, Layer(block, i), run))
        replacements["dit"] = dit
        opts["patches_replace"] = replacements
        c["transformer_options"] = opts
        self.reads += 1
        return call(dict(args, c=c))
