import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import release_package_path, release_records


def record(version="1.0.0", key="AIS.Nord"):
    return dict(id=key, version=version, minimumAppVersion="0.9.3-preview.1",
                author="Test", license="MIT", changelog="Test",
                sizeBytes=1, sha256="a" * 64)


class PackagePaths(unittest.TestCase):
    def test_flat_path(self):
        self.assertEqual(release_package_path(Path("."), "AIS.Nord", "1.0.0"),
                         "packages/AIS.Nord_1.0.0.lrthemepack")

    def test_release_histories(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / "releases"
            folder.mkdir()
            path = folder / "AIS.Nord_Releases.json"
            def write(records):
                path.write_text(json.dumps(dict(schemaVersion=1, id="AIS.Nord", releases=records)),
                                encoding="utf-8")
            write([record(), record("1.1.0")])
            self.assertEqual([r["version"] for r in release_records(root)], ["1.0.0", "1.1.0"])
            for invalid in ([record(), record()], [record(key="other")], []):
                with self.subTest(invalid=invalid):
                    write(invalid)
                    with self.assertRaises(Exception):
                        release_records(root)
            write([record()])
            path.rename(folder / "wrong_Releases.json")
            with self.assertRaises(ValueError):
                release_records(root)
