# SPDX-License-Identifier: AGPL-3.0-only
import json
import unittest

from PIL import Image

from snapref_moss import presets
from snapref_moss.references import ADV, DEFAULT_ROLES, MIX, MULTI, resolve


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.images = [Image.new("RGBA", (20, 24), (i, 100, 200, 80)) for i in range(11)]
        self.weights = [i / 10 for i in range(11)]
        self.levels = [.5, .8, .85, .7, .6]
        self.roles = ["Both", "Style", "Character", "Style"]

    def save(self, mode):
        data = presets.save(mode, self.levels, self.images, self.weights, self.roles, True)
        return json.loads(json.dumps(data))

    def load(self, data):
        return presets.restore(data, [None] * 11, [1.] * 11, DEFAULT_ROLES, False)

    def test_roundtrip(self):
        for mode, indices in presets.LAYOUTS.items():
            data = self.save(mode)
            name, levels, pics, weights, roles, separate = self.load(data)
            self.assertEqual((name, levels), (mode, self.levels))
            self.assertEqual(separate, mode == ADV)
            self.assertEqual(roles, self.roles if mode == ADV else DEFAULT_ROLES)
            for i, pic in enumerate(pics):
                if i in indices:
                    self.assertEqual(pic.tobytes(), self.images[i].tobytes())
                    self.assertEqual(weights[i], self.weights[i])
                else:
                    self.assertIsNone(pic)

    def test_metadata_and_inactive_slots_excluded(self):
        self.images[0].info["parameters"] = "private prompt"
        data = self.save(MIX)
        self.assertEqual(len(data["pictures"]), 4)
        self.assertFalse(self.load(data)[2][0].info)

    def test_invalid_preset(self):
        for key, value in [("format", "other"), ("mode", "unknown"), ("roles", ["Style"]),
                           ("weights", [1] * 3), ("levels", [1, 1, 1, 1, float("nan")]),
                           ("pictures", ["junk"] * 4), ("pictures", [None] * 4)]:
            data = self.save(ADV)
            data[key] = value
            with self.assertRaises((ValueError, KeyError)):
                self.load(data)

    def test_swap(self):
        for mode, indices in presets.LAYOUTS.items():
            pics, weights, roles = presets.arrange("swap", {"pair": [0, 1]}, mode,
                                                   self.images, self.weights, self.roles)
            self.assertIs(pics[0], self.images[indices[1]])
            self.assertEqual(weights[0], self.weights[indices[1]])
            self.assertEqual(roles[0], "Style" if mode == ADV else "Both")

    def test_bulk_and_overflow(self):
        data = self.save(ADV)
        pics, weights, _ = presets.arrange("add", data, MIX, [None]*11, [0]*11, self.roles)
        self.assertEqual(pics[4].tobytes(), self.images[1].tobytes())
        self.assertEqual(weights[4], 1)
        with self.assertRaises(ValueError):
            presets.arrange("add", data, MIX, pics, weights, self.roles)

    def test_clear(self):
        pics, weights, _ = presets.arrange("clear", {}, MULTI, self.images, self.weights, self.roles)
        self.assertEqual(pics, [None]*11)
        self.assertEqual(weights, [1.]*11)

    def test_global(self):
        options = [1.]*11 + list(DEFAULT_ROLES) + [False]
        for value in (0., .5, 1., 2.):
            result = resolve(ADV, self.images, 1.5, .5, .7, options + [value])
            self.assertEqual([g[1] for g in result], [1.5*value, .5*value] if value else [])
        for value in (-1, 3, float("nan"), "0"):
            with self.assertRaises(ValueError):
                resolve(ADV, self.images, 1, 1, .7, options + [value])
