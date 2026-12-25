# SPDX-License-Identifier: AGPL-3.0-only
import hashlib
import json
import unittest

import torch

from snapref_moss.regional import Regional, bind
from snapref_moss.references import Card
from snapref_moss.vendor.attn import read_additive


class RegionTests(unittest.TestCase):
    def setUp(self):
        self.q = torch.zeros(2, 1, 8, 2)
        self.k = torch.zeros(2, 1, 3, 2)
        self.v = torch.tensor([[1., 0.], [1., 0.], [0., 1.]]).expand_as(self.k)
        self.args = self.q, self.k, self.v, torch.ones(1), None
        self.left = ((0, 0, 32, 32),)
        self.right = ((32, 0, 64, 32),)

    def run_read(self, targets, sizes=(2, 1), feather=0, influence=1):
        region = Regional((64, 32), targets, [1]*len(sizes), feather, 0, influence)
        region.prepare((2, 4), sizes, 'cpu', torch.float32)
        return region.read(*self.args)

    def test_swap_and_strict(self):
        a = self.run_read([self.left, self.right])
        b = self.run_read([self.right, self.left])
        self.assertTrue(torch.equal(a.flip(-1), b))
        self.assertEqual(a[0, 0, :, 0].tolist(), [1, 1, 0, 0]*2)
        self.assertTrue(torch.equal(a[0], a[1]))

    def test_single(self):
        a = self.run_read([self.left], (3,))
        self.assertEqual(a[:, :, [2, 3, 6, 7]].abs().sum(), 0)
        self.assertGreater(a.sum(), 0)

    def test_full_and_bypass(self):
        for targets, strength in [(["global"]*2, 1), ([((0, 0, 64, 32),)]*2, 1),
                                  ([self.left, self.right], 0)]:
            self.assertTrue(torch.equal(self.run_read(targets, influence=strength), read_additive(*self.args)))

    def test_overlap_and_multiview(self):
        for feather in (0, 16, 64):
            a = self.run_read([self.left, self.right, self.left], (1, 1, 1), feather)
            self.assertTrue(torch.isfinite(a).all())
            self.assertEqual(a[0, 0, 0].tolist()[0], a[0, 0, 0].tolist()[1])
            b = self.run_read([self.left+self.right, self.left], feather=feather)
            self.assertTrue((b.sum(-1) <= 1).all())
        self.assertEqual(self.run_read(["off", "off"]).abs().sum(), 0)

    def test_mapping(self):
        prompt = json.dumps(dict(bbox_format="yxyx", bbox_coord_space="abs_centralized",
                                 items=[dict(label="character", caption="line 1\\n} {", bbox=[-32, -16, 0, 16])]))+" <lora:x:1>"
        config = dict(enabled=True, version=1, prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
                      size=[32, 64], bindings={"person3": dict(id="a"*16, items=[0, 0])})
        cards = [Card("person3", None, 1, "Character")]
        self.assertEqual(bind(config, [prompt], (32, 64), cards, ["a"*16]).targets, [((0, 0, 32, 32),)])
        self.assertIsNone(bind("", [], (), [], []))
        for ps, size, ids in [([prompt], (32, 64), ["x"]), ([prompt], (64, 32), ["a"*16]),
                              ([prompt, prompt+"!"], (32, 64), ["a"*16])]:
            with self.assertRaises(ValueError):
                bind(config, ps, size, cards, ids)

    def test_actual_block_gates_projection_leaves_style_and_text(self):
        from types import SimpleNamespace as NS
        from snapref_moss.vendor import runtime as rt
        identity = lambda x: x
        ops = NS(modulate=lambda x, *_: x, residual=lambda x, o, *_: x+o,
                 attention=lambda block, q, *_args, **kw: torch.zeros_like(q),
                 norm_rope_q=lambda block, q, pe: q.unsqueeze(2),
                 linear_input_act=lambda fn, y, act: torch.zeros_like(y))
        block = NS(_srm_index=0, num_heads=1, fused_qkv=False, norm1=None, norm2=None,
                   proj=dict(q=identity, k=identity, v=identity, o=lambda x: 2*x,
                             ffn_up_gate=identity, ffn_down=identity))

        def reader(value):
            cache = NS(keys_values=lambda i: (torch.zeros(1, 1, 2), torch.tensor([[value]])))
            return rt._Run(ops, cache, NS(layer=lambda i: {"o": lambda x: x*3}),
                           torch.ones(1, 1), None, 8, 0.)

        run = reader([1., 0.])
        run.style = reader([0., 1.])
        run.regional = Regional((64, 32), [self.left], [1], 0, 0, 1)
        run.regional.prepare((2, 4), [1], "cpu", torch.float32)
        x = torch.zeros(2, 10, 2)
        out = rt._read_forward(block, run, (rt.RowSel([1], 2), None), x, None, x, {}, None)
        self.assertEqual(out[1, :8, 0].tolist(), [5, 5, 0, 0]*2)
        self.assertEqual(out[1, :8, 1].tolist(), [5]*8)
        self.assertEqual(out[0].abs().sum(), 0)
        self.assertEqual(out[:, 8:].abs().sum(), 0)
