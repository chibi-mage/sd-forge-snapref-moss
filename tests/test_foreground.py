# SPDX-License-Identifier: AGPL-3.0-only
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

from snapref_moss import foreground as fg, pnginfo
from snapref_moss.references import Card


class ForegroundTests(unittest.TestCase):
    def setUp(self):
        self.image = Image.new("RGB", (32, 32), "red")
        self.mask = Image.new("L", self.image.size, 0)
        self.mask.paste(255, (0, 0, 16, 32))
        self.alpha = self.image.copy()
        self.alpha.putalpha(self.mask)
        self.groups = [("Character", 1., [Card("image", self.image, 1., "Character")])]

    def test_defaults_and_allowlist(self):
        self.assertEqual(fg.settings([]), ("FP8", "Keep", {}))
        self.assertEqual(fg.settings([None]*17 + ["FP32"])[:2], ("FP32", "Keep"))
        with self.assertRaises(ValueError):
            fg.validate("../weights.safetensors", "Keep")
        with self.assertRaises(ValueError):
            fg.validate("FP8", "Invalid")

    def test_keep(self):
        rgb, keep = fg.prepare(self.alpha, "Keep", self.mask, Path())
        self.assertIsNone(keep)
        self.assertEqual(rgb.getpixel((31, 0)), (255, 255, 255))

    def test_manual_excludes_white(self):
        rgb, keep = fg.prepare(self.image, "Manual", self.mask, Path())
        self.assertEqual(keep.tolist(), [1, 3])
        self.assertEqual(rgb.getpixel((0, 0)), (255, 255, 255))
        self.assertEqual(self.image.getpixel((0, 0)), (255, 0, 0))

    def test_transparency_precedes_segmentation(self):
        for bg in ("Transparency", "Remove"):
            _, keep = fg.prepare(self.alpha, bg, None, Path())
            self.assertEqual(keep.tolist(), [0, 2])
        self.assertIsNone(fg.prepare(self.image, "Transparency", None, Path())[1])

    def test_segmentation(self):
        with patch("snapref_moss.vendor.matting.isnetis_mask", return_value=np.asarray(self.mask)/255):
            rgb, keep = fg.prepare(self.image, "Remove", None, Path())
            self.assertEqual(keep.tolist(), [0, 2])
            self.assertEqual(rgb.tobytes(), self.image.tobytes())

    def test_empty_and_wrong_shape(self):
        for mask in (Image.new("L", (16, 16)), Image.new("L", (32, 32), 255)):
            with self.assertRaises(ValueError):
                fg.prepare(self.image, "Manual", mask, Path())
        with self.assertRaises(ValueError):
            fg.check_masks(self.groups, "Manual", {})
        fg.check_masks([("Style", 1., self.groups[0][2])], "Manual", {})

    def test_recipe(self):
        digest = fg.fingerprint(self.image, "Manual", self.mask)
        self.assertNotEqual(digest, fg.fingerprint(self.image))
        recipe = pnginfo.recipe({"SnapRef": "Character v4 FP32", "SnapRef cards": "image Character 1",
                                 "SnapRef background": "manual", "SnapRef fidelity": 1, "SnapRef reference": digest})
        self.assertEqual((recipe["adapter"], recipe["background"]), ("FP32", "Manual"))
