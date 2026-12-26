# SPDX-License-Identifier: AGPL-3.0-only
import unittest
import torch

from snapref_moss import foreground, pnginfo, ref_fast
from snapref_moss.references import MIX, ADV, MULTI


class RefFastTests(unittest.TestCase):
    def test_defaults_and_boundaries(self):
        self.assertEqual(foreground.settings([])[:2], ("FP8", "Keep"))
        self.assertEqual(foreground.settings([None]*17 + [ref_fast.FAST, "Keep"])[0], ref_fast.FAST)
        for mode in ("Style", ADV, MIX, MULTI):
            with self.assertRaises(ValueError):
                ref_fast.compatible(mode)
        with self.assertRaises(ValueError):
            ref_fast.compatible("Character", [("Character", 1, [1, 2])])

    def test_recovery(self):
        fields = {"SnapRef": "Character Ref Fast v2", "SnapRef cards": "image Character 1",
                  "SnapRef reference": "f"*16, "SnapRef strength": "0.7", "SnapRef fidelity": "1"}
        data = pnginfo.recipe(fields)
        self.assertEqual(data["adapter"], ref_fast.FAST)
        self.assertEqual(data["levels"][:2], [.7, 1.])
        fields["SnapRef regions"] = "v1"
        with self.assertRaises(ValueError):
            pnginfo.recipe(fields)

    def test_positions_and_bias(self):
        from types import SimpleNamespace
        kv = torch.randn(1, 1, 2, 5, 3072)
        initial = kv.clone()
        runner = ref_fast.FastRun(kv, torch.ones(1, 24, 32), SimpleNamespace(layers=[{}]), 32, 1.)
        self.assertFalse(runner.both)
        runner.position_keys(50, 60)
        first = kv.clone()
        runner.position_keys(10, 24)
        self.assertFalse(torch.equal(first, kv))
        runner.position_keys(50, 60)
        self.assertTrue(torch.equal(first, kv))
        self.assertTrue(torch.equal(kv[:, :, 1], initial[:, :, 1]))
        self.assertTrue(torch.equal(kv[:, :, 0, :, :16], initial[:, :, 0, :, :16]+1))

    def test_mixed_cfg(self):
        from types import SimpleNamespace
        layer = SimpleNamespace(_srm_index=0, fused_qkv=True, norm1=None, norm2=None,
                                proj={"qkv": lambda y: y.repeat(1,1,3), "o": lambda y:y.clone(),
                                      "ffn_up_gate": lambda y:y, "ffn_down": None})
        ops = SimpleNamespace(modulate=lambda x,*args:x, residual=lambda x,y,*args:x+y,
                              linear_input_act=lambda op,y,act:torch.zeros_like(y),
                              attention=lambda layer,q,k,v,pe,opts,ref=None: q.clone() + (5 if ref is not None else 0))
        bank = SimpleNamespace(layer=lambda i: dict.fromkeys(ref_fast.TARGETS))
        run = ref_fast.FastRun(torch.zeros(1,1,2,1,3072),torch.zeros(1,24,32),bank,32,1)
        run.hw = 2
        args = dict(img=torch.zeros(4,3,2),mod=None,pe=None,transformer_options={"cond_or_uncond":[1,0]})
        self.assertEqual(run.block(layer,args,{},ops)["img"][:,0,0].tolist(), [0,0,5,5])
        run.both = True
        self.assertEqual(run.block(layer,args,{},ops)["img"][:,0,0].tolist(), [5]*4)
