import hashlib
import io
import json
import sys
import unittest
import zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import check_package, check_icon_pack, dependency_chain, render

SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><g stroke="currentColor" fill="none"><path d="M 4 4 L 28 28 M 4 28 L 28 4"/></g></svg>'

def manifest(key, parent="libraryreader.base"):
    return dict(schemaVersion=1, id=key, name=key, parent=parent)

def icons(svg=SVG, role="nav_library"):
    return json.dumps(dict(schemaVersion=1, id="test.icons", name="Icons", icons={role: svg})).encode()

def package(document, icon_bytes, licensed=True):
    document = dict(document)
    if licensed:
        document["licensing"] = {"documents": [{"name": "LICENSE", "text": "Fixture licence"}]}
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("manifest.json", json.dumps(document))
        archive.writestr("icons.lriconpack", icon_bytes)
        if licensed:
            archive.writestr("licenses/LICENSE", "Fixture licence")
    data = stream.getvalue()
    return data, dict(id=document["id"], version="1.0.0", sizeBytes=len(data),
                      sha256=hashlib.sha256(data).hexdigest())

class PublisherDependencies(unittest.TestCase):
    def test_icon_package_and_custom_parent(self):
        document = manifest("test.child", "test.parent")
        self.assertEqual(check_package(*package(document, icons()))[0]["parent"], "test.parent")
        with self.assertRaisesRegex(ValueError, "licence"):
            check_package(*package(document, icons(), licensed=False))
        self.assertEqual(dependency_chain(document, {"test.parent": manifest("test.parent")}), ["test.parent"])

    def test_reject_unsafe_icon_content(self):
        for svg in (SVG.replace("<path", '<path onclick="evil()"'),
                    SVG.replace("<path", '<image href="https://example.org/a"'),
                    SVG.replace("L 28 28", "L 99 99"),
                    SVG.replace("L 28 28", "L 28"),
                    SVG.replace("L 28 28", "l 61 61"),
                    SVG.replace("M 4 4", "M,4 4"),
                    "<!DOCTYPE svg>" + SVG):
            with self.subTest(svg=svg), self.assertRaises(ValueError):
                check_icon_pack(icons(svg))
        with self.assertRaises(ValueError):
            check_icon_pack(icons(role="unknown"))

    def test_missing_cycle_depth_and_built_in(self):
        child = manifest("test.child", "test.parent")
        with self.assertRaisesRegex(ValueError, "Missing"):
            dependency_chain(child, {})
        with self.assertRaisesRegex(ValueError, "Circular"):
            dependency_chain(child, {"test.parent": manifest("test.parent", "test.child")})
        self.assertEqual(dependency_chain(manifest("test.system", "libraryreader.system"), {}), [])
        chain = {f"test.p{i}": manifest(f"test.p{i}", f"test.p{i+1}" if i < 16 else "libraryreader.base") for i in range(17)}
        with self.assertRaisesRegex(ValueError, "depth"):
            dependency_chain(manifest("test.child", "test.p0"), chain)
