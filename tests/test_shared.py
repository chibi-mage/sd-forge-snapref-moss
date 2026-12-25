# SPDX-License-Identifier: AGPL-3.0-only
import unittest

from PIL import Image

from snapref_moss import foreground, pnginfo, presets, region_record
from snapref_moss.references import DEFAULT_ROLES, MIX, resolve


class SharedReferenceTests(unittest.TestCase):
    def setUp(self):
        self.pics = [None]*11
        self.pics[0] = Image.new("RGB", (64, 64), "red")
        self.pics[4] = Image.new("RGB", (64, 64), "blue")
        self.weights = [1.]*11
        self.levels = [.65, 1., .9, .85, 1.]

    def groups(self, source):
        return resolve(MIX, self.pics, .65, .9, .85, self.weights, link=source)

    def test_both_directions(self):
        for source, index in (("style", 4), ("image", 0)):
            groups = self.groups(source)
            self.assertEqual([(n, gain) for n, gain, _ in groups], [("Character", .65), ("Style", .9)])
            for _, _, cards in groups:
                self.assertEqual(len(cards), 1)
                self.assertIs(cards[0].image, self.pics[index])
                self.assertEqual(cards[0].role, "Both")
        self.assertIs(self.groups("")[0][2][0].image, self.pics[0])
        self.assertIs(self.groups("")[1][2][0].image, self.pics[4])

    def test_extras_and_zero_strength(self):
        self.pics[5:7] = [object(), object()]
        self.weights[0] = .65
        self.assertEqual([[c.slot for c in cards] for _, _, cards in self.groups("image")],
                         [["image", "char-extra"], ["image", "style-extra"]])
        groups = resolve(MIX, self.pics, 0, .9, .85, self.weights, link="image")
        self.assertEqual([n for n, _, _ in groups], ["Style"])
        self.assertEqual(groups[0][2][0].weight, .65)

    def test_no_hidden_export(self):
        for source, i in (("image", 0), ("style", 1)):
            saved = presets.save(MIX, self.levels, self.pics, self.weights, DEFAULT_ROLES, False, source)
            self.assertEqual(saved["link"], source)
            self.assertIsNone(saved["pictures"][1-i])
            _, _, pics, *_ = presets.restore(saved, self.pics, self.weights, DEFAULT_ROLES, False)
            self.assertIsNone(pics[4*(1-i)])
            self.assertEqual(pics[i*4].convert("RGB").tobytes(), self.pics[i*4].tobytes())
            saved["pictures"][1-i] = saved["pictures"][i]
            with self.assertRaises(ValueError):
                presets.restore(saved, self.pics, self.weights, DEFAULT_ROLES, False)

    def test_png_and_regional(self):
        for source in ("style", "image"):
            params = {"SnapRef": MIX+" v4 FP8", "SnapRef fidelity": 1, "SnapRef shared source": source,
                      "SnapRef cards": source+" Both 1", "SnapRef reference": "a"*16+"+"+"a"*16}
            saved = pnginfo.recipe(params)
            self.assertEqual(saved["link"], source)
            self.assertEqual(saved["hashes"].count("a"*16), 1)
            raw = dict(version=1, enabled=True, size=[832, 1024], layout_sha256="b"*64,
                       bindings={source: dict(id="a"*16, items=[0])})
            result = region_record.for_preset(raw, MIX, self.levels, self.pics, self.weights,
                                              DEFAULT_ROLES, False, {source:"a"*16}, source)
            self.assertEqual(result["bindings"], raw["bindings"])

    def test_invalid_and_missing(self):
        with self.assertRaises(ValueError):
            self.groups("unknown")
        self.pics[0] = None
        with self.assertRaises(ValueError):
            self.groups("image")
        self.assertEqual(len(self.groups("style")), 2)

    def test_mask_and_legacy_api(self):
        options = self.weights + list(DEFAULT_ROLES) + [False, 1., "FP8", "Manual"] + [None]*8 + [""]
        self.assertEqual(self.groups(""), resolve(MIX, self.pics, .65, .9, .85, options))
        mask = Image.new("RGB", (64, 64))
        options.extend(["style", mask])
        _, bg, masks = foreground.settings(options)
        self.assertIs(masks["style"], mask)
        foreground.check_masks(resolve(MIX, self.pics, .65, .9, .85, options), bg, masks)
