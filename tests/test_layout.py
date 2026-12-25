# SPDX-License-Identifier: AGPL-3.0-only
import json
import unittest

from PIL import Image

from snapref_moss import layout
from snapref_moss.references import Card
from snapref_moss.regional import bind


class LayoutTests(unittest.TestCase):
    def setUp(self):
        self.data = dict(summary=dict(canvas="single", caption="A {courtyard}"),
                         bbox_coord_space="abs_centralized", bbox_format="yxyx",
                         items=[dict(label="character", caption="A (pilot)\nwith a } and \"quotes\"",
                                     bbox=[-416, 0, 416, 608])])
        self.prompt = json.dumps(self.data).replace("(", r"\(").replace(")", r"\)")
        self.size = [1216, 832]

    def test_builder_escapes_and_extra(self):
        prompt = self.prompt + "\n<lora:demo:1> (sunset:1.1) } {"
        items, digest, _ = layout.parse(prompt, self.size)
        self.assertEqual(items[0]["box"], [608, 0, 1216, 832])
        self.assertEqual(items[0]["caption"], self.data["items"][0]["caption"])
        self.assertEqual(digest, layout.parse(self.prompt, self.size)[1])

    def test_snapshot_and_sampling(self):
        raw = json.dumps(dict(serial=7, prompt=self.prompt, size=self.size))
        image = Image.new("RGB", (64, 64))
        result = json.loads(layout.snapshot(raw, "Character", 1, 1, 1, image, *([None]*10)))
        self.assertEqual(result["serial"], 7)
        digest = result["cards"][0]["id"]
        cfg = dict(version=1, enabled=True, size=self.size, layout_sha256=result["layout_sha256"],
                   bindings={"image": dict(id=digest, items=[0])})
        args = (self.size, [Card("image", image, 1, "Character")], [digest])
        self.assertEqual(bind(cfg, [self.prompt], *args).targets, [((608, 0, 1216, 832),)])
        with self.assertRaises(ValueError):
            bind(cfg, [self.prompt.replace("pilot", "knight")], *args)
        with self.assertRaises(ValueError):
            bind({"pending": True}, [self.prompt], *args)

    def test_reject_unusable_geometry(self):
        for size in ([832, 1216], [1216, 831], [0, 0]):
            with self.assertRaises(ValueError):
                layout.parse(self.prompt, size)
        self.data["items"][0]["bbox"] = [1, 1, 1, 1]
        with self.assertRaises(ValueError):
            layout.parse(json.dumps(self.data), self.size)

    def test_invalid_prompt(self):
        for text in ("", "{}", "ordinary prompt", self.prompt[:-5]):
            with self.assertRaises(ValueError):
                layout.parse(text, self.size)
