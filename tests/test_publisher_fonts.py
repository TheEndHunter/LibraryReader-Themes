import hashlib
import io
import json
import struct
import sys
import unittest
import zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import check_font, check_package, catalog_extended_package_fields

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


    def test_catalog_projection_declares_fonts_icons_and_parent(self):
        font = struct.pack(">4sHHHH4sIII", b"OTTO", 1, 0, 0, 0, b"name", 0, 28, 1) + b"x"
        data, release = package(font)
        manifest, _, _ = check_package(data, release)
        self.assertEqual(catalog_extended_package_fields(manifest, data), {"fontCount": 1})
        svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" fill="none"><g stroke="currentColor"><rect x="5" y="5" width="22" height="22"/></g></svg>'
        icons = dict(schemaVersion=1, id="test.icons", name="Test icons", icons={"nav_library": svg})
        manifest["parent"] = "libraryreader.system"
        mixed = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(data)) as original, zipfile.ZipFile(mixed, "w") as archive:
            for name in original.namelist():
                archive.writestr(name, json.dumps(manifest) if name == "manifest.json" else original.read(name))
            archive.writestr("icons.lriconpack", json.dumps(icons))
        data = mixed.getvalue()
        release.update(sizeBytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        checked, _, _ = check_package(data, release)
        self.assertEqual(catalog_extended_package_fields(checked, data),
                         {"parentId": "libraryreader.system", "fontCount": 1, "iconPackId": "test.icons"})
        plain = io.BytesIO()
        manifest = dict(schemaVersion=1, id="test.plain", name="Plain")
        with zipfile.ZipFile(plain, "w") as archive:
            archive.writestr("manifest.json", json.dumps(manifest))
        self.assertEqual(catalog_extended_package_fields(manifest, plain.getvalue()), {})
