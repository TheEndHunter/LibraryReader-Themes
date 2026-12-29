import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import check_package, licence_entries
from licence_pages import publish_licence_page


class LicenceTests(unittest.TestCase):
    def test_documents_and_safe_pages(self):
        manifest = dict(schemaVersion=1, id="test.licence", name="Licence test",
                        licensing={"documents": [{"name": "LICENSE.md",
                        "text": "# Licence\r\nCopyright ©\n<img src='https://bad.example/x'>\n![x](https://bad.example/x)"}],
                        "sources": [{"name": "Original", "url": "https://example.org/theme"}]})
        entries = licence_entries(manifest)
        def pack(docs):
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False))
                for name, data in docs.items():
                    archive.writestr(name, data)
            data = buf.getvalue()
            release = dict(id=manifest["id"], version="1.0.0", license="MIT",
                           sizeBytes=len(data), sha256=hashlib.sha256(data).hexdigest())
            return data, release
        package, release = pack(entries)
        self.assertEqual(check_package(package, release)[0], manifest)
        for invalid in ({}, {"licenses/LICENSE.md": b"changed"},
                        {**entries, "licenses/OTHER.txt": b"extra"},
                        {"licenses/../LICENSE.md": b"changed"}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                check_package(*pack(invalid))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            publish_licence_page(root, manifest, release, entries)
            folder = root / "licenses/test.licence/1.0.0"
            self.assertEqual((folder / "documents/LICENSE.md.txt").read_bytes(), entries["licenses/LICENSE.md"])
            page = (folder / "index.html").read_text(encoding="utf-8")
            self.assertIn("<h1>Licence</h1>", page)
            self.assertNotIn("<img", page)
            self.assertIn('href="https://example.org/theme"', page)

    def test_rejects_bad_metadata(self):
        for metadata in (
            {"documents": [{"name": "../LICENSE.md", "text": "notice"}]},
            {"documents": [{"name": "LICENSE.md", "text": "x"}, {"name": "license.MD", "text": "y"}]},
            {"documents": [{"name": "LICENSE.md", "text": " "}]},
            {"documents": [{"name": "LICENSE.md", "text": "é" * 9000}]},
            {"sources": [{"name": "Original", "url": "javascript:alert(1)"}]},
            {"sources": [{"name": "Original", "url": "https://user@example.org/"}]},
        ):
            with self.subTest(metadata=metadata), self.assertRaises(ValueError):
                licence_entries({"licensing": metadata})
