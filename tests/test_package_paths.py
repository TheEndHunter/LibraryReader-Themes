import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import release_package_path


class PackagePaths(unittest.TestCase):
    def test_flat_and_legacy_paths(self):
        for path in ("packages/AIS.Nord_1.0.0.lrthemepack",
                     "packages/AIS.Nord/1.0.0.lrthemepack"):
            with self.subTest(path=path), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                package = root / path
                package.parent.mkdir(parents=True)
                package.write_bytes(b"fixture")
                self.assertEqual(release_package_path(root, "AIS.Nord", "1.0.0"), path)

    def test_missing_and_duplicate_release_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(ValueError):
                release_package_path(root, "AIS.Nord", "1.0.0")
            for path in ("packages/AIS.Nord_1.0.0.lrthemepack",
                         "packages/AIS.Nord/1.0.0.lrthemepack"):
                package = root / path
                package.parent.mkdir(parents=True, exist_ok=True)
                package.write_bytes(b"fixture")
            with self.assertRaises(ValueError):
                release_package_path(root, "AIS.Nord", "1.0.0")
