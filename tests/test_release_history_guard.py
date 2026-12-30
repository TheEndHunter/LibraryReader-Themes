import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_release_history as guard

class ReleaseHistoryGuard(unittest.TestCase):
    def test_published_release_cannot_be_rewritten_or_removed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            def git(*args):
                return subprocess.check_output(["git", "-C", folder, *args]).decode().strip()
            git("init", "-q")
            git("config", "user.name", "Test")
            git("config", "user.email", "test@example.invalid")
            package = b"published package bytes"
            record = dict(id="test.theme", version="1.0.0", sizeBytes=len(package),
                          sha256=hashlib.sha256(package).hexdigest())
            source = dict(sourceId="test.publisher", sequence=1)
            history = root / "releases" / "test.theme_Releases.json"
            history.parent.mkdir()
            history.write_text(json.dumps({"releases": [record]}), encoding="utf-8")
            target = root / "packages" / "test.theme_1.0.0.lrthemepack"
            target.parent.mkdir()
            target.write_bytes(package)
            (root / "source.json").write_text(json.dumps(source), encoding="utf-8")
            git("add", ".")
            git("commit", "-qm", "baseline")
            base = git("rev-parse", "HEAD")
            # Stub release schema parsing to focus on the historical comparison.
            with patch.object(guard, "ROOT", root), patch.object(guard, "release_records", return_value=[record]):
                guard.verify(base)
                target.write_bytes(b"changed package bytes!!")
                with self.assertRaisesRegex(ValueError, "Published package changed"):
                    guard.verify(base)
                target.write_bytes(package)
                with patch.object(guard, "release_records", return_value=[]):
                    with self.assertRaisesRegex(ValueError, "Published release record changed"):
                        guard.verify(base)
                (root / "source.json").write_text(json.dumps(dict(source, sequence=0)), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "sequence decreased"):
                    guard.verify(base)


    def test_nested_release_cannot_move_to_flat_storage(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            def git(*args):
                return subprocess.check_output(["git", "-C", folder, *args]).decode().strip()
            git("init", "-q")
            git("config", "user.name", "Test")
            git("config", "user.email", "test@example.invalid")
            package = b"collection package"
            record = dict(id="test.theme", version="1.0.0", sizeBytes=len(package),
                          sha256=hashlib.sha256(package).hexdigest(),
                          collection=dict(id="Doki", name="Doki"))
            history = root / "releases" / "test.theme_Releases.json"
            history.parent.mkdir()
            history.write_text(json.dumps({"releases": [record]}), encoding="utf-8")
            target = root / "packages" / "Doki" / "test.theme_1.0.0.lrthemepack"
            target.parent.mkdir(parents=True)
            target.write_bytes(package)
            (root / "source.json").write_text(json.dumps(dict(sourceId="test", sequence=1)), encoding="utf-8")
            git("add", ".")
            git("commit", "-qm", "baseline")
            base = git("rev-parse", "HEAD")
            with patch.object(guard, "ROOT", root), patch.object(guard, "release_records", return_value=[record]):
                guard.verify(base)
                target.rename(target.parent.parent / target.name)
                with self.assertRaisesRegex(ValueError, "Published package changed"):
                    guard.verify(base)
