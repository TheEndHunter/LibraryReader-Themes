import hashlib
import io
import json
import sys
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import check_package, validate


class CreatorResources(unittest.TestCase):
    def test_external_builder_can_load_validators(self):
        with tempfile.TemporaryDirectory() as directory:
            subprocess.run([sys.executable, "-c",
                "import runpy, sys; p = runpy.run_path(sys.argv[1]); assert callable(p['check_package']); assert callable(p['validate'])",
                str(ROOT / "scripts" / "build.py")], cwd=directory, check=True)

    def test_generated_guide_and_starter(self):
        site = ROOT / "_site"
        self.assertEqual((site / "THEME_CREATION.md").read_bytes(),
                         (ROOT / "THEME_CREATION.md").read_bytes())
        self.assertIn('href="theme-creation.html"', (site / "index.html").read_text(encoding="utf-8"))
        self.assertIn('href="theme-starter.zip"', (site / "theme-creation.html").read_text(encoding="utf-8"))
        with zipfile.ZipFile(site / "theme-starter.zip") as archive:
            self.assertIsNone(archive.testzip())
            expected = {"build_theme_pack.py", "build_theme_bundle.py", "CollectionStarter/", "CollectionStarter/collection.json", "CollectionStarter/README.md"}
            expected.update({"CollectionStarter/SeriesStarter/", "CollectionStarter/SeriesStarter/collection.json"})
            for folder in ("ThemeStarter/", "CollectionStarter/ExampleTheme/", "CollectionStarter/SecondTheme/", "CollectionStarter/SeriesStarter/ExampleCharacter/"):
                expected.update(folder + name for name in ("", "manifest.json", "LICENSE", "ATTRIBUTION.md",
                    "CHANGELOG.md", "LICENSING.json", "README.md", "backgrounds/", "licenses/", "notices/", "attribution/"))
            self.assertEqual(set(archive.namelist()), expected)
            self.assertEqual(archive.read("build_theme_bundle.py"), (ROOT / "starter/build_theme_bundle.py").read_bytes())
            builder = archive.read("build_theme_pack.py")
            self.assertEqual(builder, (ROOT / "starter/build_theme_pack.py").read_bytes())
            with tempfile.TemporaryDirectory() as directory:
                script = Path(directory) / "build_theme_pack.py"
                script.write_bytes(builder)
                version = subprocess.check_output([sys.executable, str(script), "--version"], cwd=directory, text=True)
                self.assertEqual(version.strip(), "LibraryReader ThemeBuilder 2.5.1")
            with tempfile.TemporaryDirectory() as directory:
                folder = Path(directory)
                script = folder / "build_theme_bundle.py"
                script.write_bytes(archive.read("build_theme_bundle.py"))
                definition = json.loads(archive.read("ThemeStarter/manifest.json"))
                package = folder / "example.lrthemepack"
                with zipfile.ZipFile(package, "w") as output:
                    output.writestr("manifest.json", json.dumps(definition).encode("utf-8"))
                target = folder / "example.lrthemebundle"
                command = [sys.executable, str(script), "--repo", str(ROOT), "--name", "Example",
                           "--files", str(package), "--out", str(target)]
                subprocess.run([*command, "--dry-run"], cwd=folder, check=True)
                self.assertFalse(target.exists())
                subprocess.run(command, cwd=folder, check=True)
                with zipfile.ZipFile(target) as output:
                    member, = json.loads(output.read("bundle.json"))["members"]
                    self.assertEqual(member["id"], definition["id"])
                    self.assertEqual(output.read(member["path"]), package.read_bytes())
            collection = json.loads(archive.read("CollectionStarter/collection.json"))
            self.assertEqual(collection, json.loads((ROOT / "starter/collection.json").read_bytes()))
            self.assertEqual(collection["id"], "CollectionStarter")
            self.assertEqual(archive.read("CollectionStarter/README.md"), (ROOT / "starter/COLLECTION_README.md").read_bytes())
            self.assertIn(b"--collection", archive.read("CollectionStarter/README.md"))
            ids = {"creator.example"}
            self.assertEqual(json.loads(archive.read("CollectionStarter/SeriesStarter/collection.json"))["id"], "SeriesStarter")
            for folder in ("CollectionStarter/ExampleTheme/", "CollectionStarter/SecondTheme/", "CollectionStarter/SeriesStarter/ExampleCharacter/"):
                member = json.loads(archive.read(folder + "manifest.json"))
                validate(member, "theme-v1")
                self.assertNotIn(member["id"], ids)
                ids.add(member["id"])
                self.assertEqual(member["author"], "Your name")
                self.assertFalse({"license", "licensing", "changelog", "source", "attribution"} & member.keys())
                self.assertEqual(archive.read(folder + "LICENSE"), b"")
                self.assertEqual(archive.read(folder + "ATTRIBUTION.md"), b"")
                self.assertEqual(json.loads(archive.read(folder + "LICENSING.json")),
                                 {"license": "NOASSERTION", "documents": [], "sources": []})
                self.assertEqual(archive.read(folder + "CHANGELOG.md"), b"# Changelog\n\n## [1.0.0]\n\n")
            self.assertEqual(archive.read("ThemeStarter/LICENSE"), b"")
            self.assertEqual(archive.read("ThemeStarter/ATTRIBUTION.md"), b"")
            self.assertEqual(archive.read("ThemeStarter/CHANGELOG.md"), b"# Changelog\n\n## [1.0.0]\n\n")
            self.assertEqual(json.loads(archive.read("ThemeStarter/LICENSING.json")),
                             {"license": "NOASSERTION", "documents": [], "sources": []})
            self.assertEqual(archive.read("ThemeStarter/README.md"), (ROOT / "starter/README.md").read_bytes())
            self.assertIn(b"build_theme_pack.py --version", archive.read("ThemeStarter/README.md"))
            self.assertIn(b"test_theme_pack_builder", archive.read("ThemeStarter/README.md"))
            manifest = archive.read("ThemeStarter/manifest.json")
        definition = json.loads(manifest)
        self.assertFalse({"license", "licensing", "changelog", "source", "attribution"} & definition.keys())
        validate(definition, "theme-v1")
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("manifest.json", manifest)
        package = buffer.getvalue()
        release = dict(id=definition["id"], version=definition["version"],
                       sizeBytes=len(package), sha256=hashlib.sha256(package).hexdigest())
        result, count, preview = check_package(package, release)
        self.assertEqual(result, definition)
        self.assertEqual(count, 0)
        self.assertIsNone(preview)
