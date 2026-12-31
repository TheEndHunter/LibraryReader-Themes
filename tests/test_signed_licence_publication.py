"""Exercise signing the real built catalog with versioned licence pages."""
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build
import catalog_signing


class SignedLicencePublication(unittest.TestCase):
    def test_sign_and_update_licensed_release(self):
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            root = parent / "repository"
            root.mkdir()
            for name in ("schemas", "site", "starter"):
                shutil.copytree(ROOT / name, root / name)
            shutil.copyfile(ROOT / "THEME_CREATION.md", root / "THEME_CREATION.md")
            (root / "packages").mkdir()
            (root / "releases").mkdir()
            private = parent / "ephemeral-test.pem"
            catalog_signing.openssl("genpkey", "-algorithm", "EC",
                                    "-pkeyopt", "ec_paramgen_curve:P-256", "-out", private)
            history = dict(schemaVersion=1, id="test.licensed", releases=[])
            def publish(version, sequence, notice, collection=None):
                manifest = dict(schemaVersion=1, id=history["id"], name="Test licensed",
                                version=version, license="MIT",
                                licensing={"documents": [{"name": "LICENSE.md", "text": notice}],
                                           "sources": [{"name": "Original", "url": "https://example.org/theme"}]})
                release = dict(id=history["id"], version=version,
                    minimumAppVersion="0.0.1", author="Test", license="MIT", changelog="Test")
                if collection is not None:
                    release["collection"] = collection
                package = root / build.stored_package_path(release)
                package.parent.mkdir(parents=True, exist_ok=True)
                with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED) as archive:
                    archive.writestr("manifest.json", json.dumps(manifest))
                    archive.writestr("licenses/LICENSE.md", notice.encode())
                data = package.read_bytes()
                release.update(sizeBytes=len(data), sha256=hashlib.sha256(data).hexdigest())
                history["releases"].append(release)
                (root / "releases/test.licensed_Releases.json").write_text(json.dumps(history), encoding="utf-8")
                (root / "source.json").write_text(json.dumps(dict(schemaVersion=1,
                    sourceId="test.publisher", name="Test", sequence=sequence,
                    generatedAt=f"2026-12-29T00:00:0{sequence}Z")), encoding="utf-8")
                return package, data

            with patch.object(build, "ROOT", root), patch.object(catalog_signing, "ROOT", root):
                original, original_data = publish("1.0.0", 1, "First notice")
                catalog_signing.sign_catalog(private)
                output = root / "_site"
                first = json.loads((output / "index.json").read_bytes())
                self.assertEqual(first["themes"][0]["licenseDocumentCount"], 1)
                self.assertEqual(first["themes"][0]["licenseSourceCount"], 1)
                self.assertEqual(first["themes"][0]["version"], "1.0.0")
                self.assertTrue((output / "index.sig").is_file())
                key = (root / "publisher-key.txt").read_bytes()
                self.assertEqual((output / "licenses/test.licensed/1.0.0/documents/LICENSE.md.txt").read_bytes(), b"First notice")
                collection = {"id": "Example", "name": "Example Collection", "description": "Two versions"}
                nested, nested_bytes = publish("1.1.0", 2, "Second notice", collection)
                import subprocess
                with self.assertRaises(subprocess.CalledProcessError):
                    build.build()
                catalog_signing.sign_catalog(private)
                self.assertEqual((root / "publisher-key.txt").read_bytes(), key)
                latest = json.loads((output / "index.json").read_bytes())
                self.assertEqual(latest["sequence"], 2)
                self.assertEqual(latest["themes"][0]["version"], "1.1.0")
                item = latest["themes"][0]
                self.assertEqual(item["collection"], collection)
                self.assertEqual(item["repositoryPath"], "packages/Example/test.licensed_1.1.0.lrthemepack")
                self.assertEqual(item["packagePath"], "packages/test.licensed_1.1.0.lrthemepack")
                self.assertEqual((output / item["repositoryPath"]).read_bytes(), nested_bytes)
                self.assertEqual((output / item["packagePath"]).read_bytes(), nested_bytes)
                self.assertEqual(nested.read_bytes(), nested_bytes)
                self.assertFalse((root / item["packagePath"]).exists())
                group, = json.loads((output / "collections.json").read_bytes())["collections"]
                self.assertEqual({k: group[k] for k in collection}, collection)
                self.assertEqual(group["themes"], ["test.licensed"])
                self.assertNotIn("downloadPath", group)
                self.assertNotIn("downloadSizeBytes", group)
                self.assertEqual(group["bundlePath"], "collections/Example/themes.lrthemebundle")
                bundle = output / group["bundlePath"]
                bundle_bytes = bundle.read_bytes()
                self.assertEqual(group["bundleSizeBytes"], len(bundle_bytes))
                self.assertEqual(group["bundleSha256"], hashlib.sha256(bundle_bytes).hexdigest())
                self.assertFalse((output / "collections/Example/themes.zip").exists())
                member_path = "packages/test.licensed_1.1.0.lrthemepack"
                with zipfile.ZipFile(bundle) as archive:
                    self.assertCountEqual(archive.namelist(), ["bundle.json", member_path])
                    descriptor = json.loads(archive.read("bundle.json"))
                    self.assertEqual(descriptor["schemaVersion"], 1)
                    self.assertEqual(descriptor["name"], collection["name"])
                    self.assertEqual(descriptor["members"], [{
                        "id": "test.licensed", "version": "1.1.0", "path": member_path,
                        "sizeBytes": len(nested_bytes), "sha256": hashlib.sha256(nested_bytes).hexdigest(),
                    }])
                    self.assertEqual(archive.read(member_path), nested_bytes)
                page = (output / "index.html").read_text(encoding="utf-8")
                self.assertIn('id="collection-Example"', page)
                self.assertIn('href="collections/Example/themes.lrthemebundle"', page)
                self.assertNotIn("collections/Example/themes.zip", page)
                self.assertEqual(original.read_bytes(), original_data)
                self.assertEqual((output / "licenses/test.licensed/1.0.0/documents/LICENSE.md.txt").read_bytes(), b"First notice")
                self.assertEqual((output / "licenses/test.licensed/1.1.0/documents/LICENSE.md.txt").read_bytes(), b"Second notice")
                self.assertTrue((output / "index.sig").is_file())
