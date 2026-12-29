import hashlib
import io
import json
import struct
import sys
import unittest
import zipfile
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import check_package, check_png, validate, MAX_ARCHIVE, MAX_EXPANDED_BYTES, MAX_BACKGROUNDS


def png(w, h, value=0):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    header = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    row = b"\0" + bytes([value]) * (w * 4)
    compressor = zlib.compressobj()
    data = b"".join(compressor.compress(row) for _ in range(h)) + compressor.flush()
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", data) + chunk(b"IEND", b"")


class ExpandedAssets(unittest.TestCase):
    def test_resolutions(self):
        for w, h in [(2160, 2160), (3840, 2160), (2160, 3840), (3840, 3840)]:
            with self.subTest(w=w, h=h):
                self.assertEqual(check_png(png(w, h)), (w, h))
        with self.assertRaises(ValueError):
            check_png(png(3841, 1))

    def test_variants_share_unique_assets_and_manifest_can_exceed_old_limit(self):
        assets = [png(1, 1, i) for i in range(MAX_BACKGROUNDS)]
        hashes = [hashlib.sha256(data).hexdigest() for data in assets]
        manifest = dict(schemaVersion=1, id="test.expanded", name="Expanded",
                        variants={f"v{i}": {"appearance":"dark", "background":{"asset":"background."+digest}}
                                  for i, digest in enumerate(hashes)},
                        licensing={"documents":[{"name":"LICENSE", "text":"x"*65536},
                                                {"name":"NOTICE", "text":"y"*65536}]})
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("manifest.json", json.dumps(manifest))
            archive.writestr("licenses/LICENSE", "x"*65536)
            archive.writestr("licenses/NOTICE", "y"*65536)
            for digest, data in zip(hashes, assets):
                archive.writestr("backgrounds/background."+digest+".png", data)
        data = buffer.getvalue()
        release = dict(id=manifest["id"], version="1.0.0", sizeBytes=len(data),
                       sha256=hashlib.sha256(data).hexdigest())
        self.assertEqual(check_package(data, release)[1], MAX_BACKGROUNDS)

    def test_expanded_budget_rejects_before_extracting(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("manifest.json", "{}")
            # Highly compressible data; each entry individually within the PNG cap.
            block = b"x" * (1024 * 1024)
            for name in ("a", "b"):
                with archive.open("backgrounds/" + name, "w") as entry:
                    for _ in range(MAX_EXPANDED_BYTES // (2 * len(block)) + 1):
                        entry.write(block)
        data = buffer.getvalue()
        self.assertLess(len(data), MAX_ARCHIVE)
        with self.assertRaisesRegex(ValueError, "Expanded package"):
            check_package(data, {"sizeBytes":len(data), "sha256":hashlib.sha256(data).hexdigest()})
