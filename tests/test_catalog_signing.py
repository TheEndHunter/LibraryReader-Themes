import base64
import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from catalog_signing import KEY_FILE, SIGNATURE_FILE, openssl, verify_and_publish


class CatalogSigningTests(unittest.TestCase):
    def test_exact_bytes_and_public_key(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            output = root / "site"
            output.mkdir()
            index = output / "index.json"
            index.write_bytes(b'{"sequence":1}\n')
            self.assertIsNone(verify_and_publish(root, output))
            private = root / "test.pem"
            openssl("genpkey", "-algorithm", "EC", "-pkeyopt", "ec_paramgen_curve:P-256", "-out", private)
            key = openssl("pkey", "-in", private, "-pubout", "-outform", "DER")
            signature = openssl("dgst", "-sha256", "-sign", private, index)
            (root / KEY_FILE).write_bytes(base64.b64encode(key))
            with self.assertRaises(ValueError):
                verify_and_publish(root, output)
            (root / SIGNATURE_FILE).write_bytes(base64.b64encode(signature))
            self.assertEqual(verify_and_publish(root, output), hashlib.sha256(key).hexdigest())
            self.assertEqual((output / "index.sig").read_bytes(), signature)
            self.assertEqual(base64.b64decode((output / KEY_FILE).read_bytes()), key)
            index.write_bytes(b'{"sequence":2}\n')
            with self.assertRaises(subprocess.CalledProcessError):
                verify_and_publish(root, output)
            index.write_bytes(b'{"sequence":1}\n')
            other = root / "other.pem"
            openssl("genpkey", "-algorithm", "EC", "-pkeyopt", "ec_paramgen_curve:P-256", "-out", other)
            (root / KEY_FILE).write_bytes(base64.b64encode(openssl("pkey", "-in", other, "-pubout", "-outform", "DER")))
            with self.assertRaises(subprocess.CalledProcessError):
                verify_and_publish(root, output)


if __name__ == "__main__":
    unittest.main()
