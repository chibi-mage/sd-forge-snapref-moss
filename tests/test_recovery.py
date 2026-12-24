# SPDX-License-Identifier: AGPL-3.0-only
import unittest

from PIL import Image

from snapref_moss import pnginfo, presets
from snapref_moss.references import ADV, DEFAULT_ROLES, MIX, MULTI


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.params = {"SnapRef": ADV + " v4 FP8", "SnapRef cards": "image Both 1",
                       "SnapRef reference": "a"*16 + "+" + "a"*16, "SnapRef fidelity": "0.9",
                       "SnapRef character strength": "0.5", "SnapRef style strength": "0.85"}

    def test_both(self):
        recipe = pnginfo.recipe(self.params)
        self.assertEqual(recipe["hashes"], ["a"*16, None, None, None])
        self.assertEqual(recipe["levels"], [.5, .9, .85, .85, 1.])
        self.assertEqual(recipe["roles"][0], "Both")

    def test_order(self):
        self.params.update({"SnapRef cards": "image Style 0.5 + view-2 Character 1",
                            "SnapRef reference": "a"*16 + "+" + "b"*16,
                            "SnapRef global strength": "0.7"})
        result = pnginfo.recipe(self.params)
        self.assertEqual(result["hashes"][:2], ["b"*16, "a"*16])
        self.assertEqual(result["levels"][-1], .7)
        self.assertEqual(result["weights"][:2], [.5, 1])

    def test_fixed_and_multiple(self):
        for mode, card in [(MIX, "style Style 1"), (MULTI, "person2 Character 1")]:
            self.params.update({"SnapRef": mode+" v4 FP8", "SnapRef cards": "image Character 1 + "+card})
            self.assertEqual(pnginfo.recipe(self.params)["hashes"][:2], ["a"*16]*2)

    def test_single(self):
        for mode in ("Character", "Style"):
            data = {"SnapRef": mode+" v4 FP8", "SnapRef cards": "image "+mode+" 0.5",
                    "SnapRef reference": "a"*16, "SnapRef strength": ".8", "SnapRef fidelity": "1"}
            self.assertEqual(pnginfo.recipe(data)["levels"][0], .8)

    def test_invalid(self):
        self.assertEqual(pnginfo.from_info({}), "")
        for key, value in [("SnapRef cards", "image Character 1"),
                           ("SnapRef global strength", "nan"),
                           ("SnapRef reference", "a"*16 + "+" + "b"*16)]:
            self.assertIn("error", pnginfo.from_info({**self.params, key: value}))

    def test_limit(self):
        for mode in (ADV, MULTI):
            pictures = [Image.new("RGB", (20, 20))] * 11
            levels = [1., 1., .85, .85, 1.]
            roles = ["Both", *DEFAULT_ROLES[1:]]
            with self.assertRaisesRegex(ValueError, "four active"):
                presets.save(mode, levels, pictures, [1.]*11, roles, False)
            weights = [1.]*11
            weights[0] = 0.
            saved = presets.save(mode, levels, pictures, weights, roles, False)
            saved["weights"][0] = 1.
            with self.assertRaisesRegex(ValueError, "four active"):
                presets.restore(saved, [None]*11, weights, roles, False)
