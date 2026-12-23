# SPDX-License-Identifier: AGPL-3.0-only
"""Offline checks with Forge's Python. No adapter download or GPU required."""
import base64
import io
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image
from safetensors.numpy import save_file
import numpy as np

from snapref_moss.validation import adapter_problem, picture


class ValidationTests(unittest.TestCase):
    def test_encoded_image(self):
        buf = io.BytesIO()
        Image.new("RGBA", (16, 16), (0, 0, 0, 0)).save(buf, "PNG")
        data = base64.b64encode(buf.getvalue()).decode()
        for value in (data, "data:image/png;base64," + data):
            self.assertEqual(picture(value).getpixel((0, 0)), (255, 255, 255))

    def test_bad_uploads(self):
        for value, expected in [
            ("!bad", "encoding"),
            ("YWJj", "Cannot open"),
            (None, "Upload a reference"),
            (Image.new("RGB", (15, 16)), "16 and 8192"),
            (Image.new("L", (8193, 16)), "16 and 8192"),
            (Image.new("L", (5000, 5000)), "24 MP"),
        ]:
            with self.subTest(expected=expected), self.assertRaisesRegex(ValueError, expected):
                picture(value)

    def test_changed_file_is_rechecked(self):
        # A minimal header fixture exercises preflight only, never inference.
        meta = dict(format="snapref-moss/1", wiring="TA", layers=1, rank=1, alpha=1, dim=1, heads=1)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "adapter.safetensors"
            save_file({"lam": np.ones(1)}, str(path), metadata={"snapref": json.dumps(meta)})
            self.assertIsNone(adapter_problem(path))
            data = path.read_bytes()
            path.write_bytes(data[:-1])
            self.assertIn("Invalid or incomplete", adapter_problem(path))
            path.write_bytes(data)
            self.assertIsNone(adapter_problem(path))

    def test_truncated_pixels(self):
        buf = io.BytesIO()
        Image.new("RGB", (128, 128), "blue").save(buf, "PNG")
        data = buf.getvalue()
        with self.assertRaisesRegex(ValueError, "Cannot decode"):
            picture(base64.b64encode(data[:len(data) // 2]).decode())

    def test_missing_incomplete_and_unrelated_weights(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "adapter.safetensors"
            self.assertIn("missing", adapter_problem(path))
            path.write_bytes(b"incomplete")
            self.assertIn("Invalid or incomplete", adapter_problem(path))
            save_file({"lam": np.ones(1)}, str(path))
            self.assertIn("Invalid or incomplete", adapter_problem(path))


if __name__ == "__main__":
    unittest.main()
