import hashlib
import io
import json
import struct
import sys
import unittest
import zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import check_font, check_package

def package(font, reference=True, licence=True):
    key = "local." + hashlib.sha256(font).hexdigest()
    manifest = dict(schemaVersion=1, id="test.font", name="Font")
    if reference:
        manifest["fonts"] = {"ui.default": key}
    if licence:
        manifest["licensing"] = {"documents": [{"name": "LICENSE", "text": "Test fixture"}]}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        archive.writestr("manifest.json", json.dumps(manifest))
        archive.writestr("fonts/" + key + ".font", font)
        if licence:
            archive.writestr("licenses/LICENSE", "Test fixture")
    data = buf.getvalue()
    return data, dict(id="test.font", version="1.0.0", sizeBytes=len(data),
                      sha256=hashlib.sha256(data).hexdigest())

class PublisherFonts(unittest.TestCase):
    def test_structural_font_validation(self):
        # Minimal table directory only; actual runtime font decoding is separate.
        font = struct.pack(">4sHHHH4sIII", b"OTTO", 1, 0, 0, 0, b"name", 0, 28, 1) + b"x"
        check_font(font)
        self.assertEqual(check_package(*package(font))[1], 0)
        with self.assertRaises(ValueError):
            check_package(*package(font, reference=False))
        with self.assertRaises(ValueError):
            check_package(*package(font, licence=False))
        with self.assertRaises(ValueError):
            check_font(font[:-1])
