# SPDX-License-Identifier: AGPL-3.0-only
import json
import unittest

from snapref_moss import pnginfo, region_record as record
from snapref_moss.references import DEFAULT_ROLES, MULTI


class RegionRecordTests(unittest.TestCase):
    def setUp(self):
        self.ids = {"image": "a"*16, "person2": "b"*16}
        self.raw = dict(enabled=True, version=1, size=[1216, 832], layout_sha256="c"*64,
                        bindings={k: dict(id=v, items=[i, i+2]) for i, (k, v) in enumerate(self.ids.items())},
                        influence=.95, outside=.05, feather=36, strict=False)

    def test_portable_fields_only(self):
        self.raw["path"] = "private"
        self.raw["bindings"]["image"]["picture"] = "private"
        result = record.normalize(self.raw, self.ids)
        self.assertNotIn("private", json.dumps(result))
        self.assertEqual(record.decode(record.encode(result), self.ids), result)

    def test_invalid(self):
        for change in (dict(strict=True), dict(space="xyxy"), dict(size=[31, 32]),
                       dict(pending=True), dict(enabled=False), dict(feather=float("nan")),
                       dict(bindings={}), dict(layout_sha256="")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                record.normalize(dict(self.raw, **change), self.ids)

    def test_global_off(self):
        for slot, value in zip(self.ids, ("global", "off")):
            self.raw["bindings"][slot]["items"] = value
        with self.assertRaises(ValueError):
            record.normalize(self.raw, self.ids)
        self.raw.update(strict=True, outside=0, influence=1)
        self.assertEqual(record.normalize(self.raw, self.ids)["bindings"], self.raw["bindings"])

    def test_active_set(self):
        images = [None]*11
        images[0] = images[7] = object()
        weights = [1.]*11
        args = (self.raw, MULTI, [1.]*5, images, weights, DEFAULT_ROLES, False, self.ids)
        self.assertEqual(record.for_preset(*args)["bindings"], self.raw["bindings"])
        weights[7] = 0
        with self.assertRaises(ValueError):
            record.for_preset(*args)

    def test_both_read_png(self):
        del self.raw["bindings"]["person2"]
        params = {"SnapRef": "Advanced Mix v4 FP8", "SnapRef cards": "image Both 1",
                  "SnapRef reference": "a"*16 + "+" + "a"*16, "SnapRef fidelity": "1"}
        self.assertNotIn("regional", pnginfo.recipe(params))
        params["SnapRef regions"] = record.encode(self.raw)
        self.assertEqual(pnginfo.recipe(params)["regional"]["bindings"], self.raw["bindings"])
        for bad in ("?", "e30=", "a"*22001):
            params["SnapRef regions"] = bad
            self.assertIn("error", json.loads(pnginfo.from_info(params)))

    def test_stale_fingerprint_or_invalid_index(self):
        with self.assertRaises(ValueError):
            record.normalize(self.raw, dict(self.ids, image="d"*16))
        for ids in ([], [True], [-1], "1", None):
            self.raw["bindings"]["image"]["items"] = ids
            with self.assertRaises(ValueError):
                record.normalize(self.raw, self.ids)
