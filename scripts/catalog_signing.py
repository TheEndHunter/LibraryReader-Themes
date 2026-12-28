"""Offline publisher signing and CI verification, P-256 / SHA-256 / DER."""
import argparse
import base64
import hashlib
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEY_FILE = "publisher-key.txt"
SIGNATURE_FILE = "catalog-signature.txt"


def openssl(*args):
    return subprocess.run(["openssl", *map(str, args)], check=True, stdout=subprocess.PIPE).stdout


def read_base64(path, limit):
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 512:
        raise ValueError(f"Missing or invalid {path.name}")
    value = base64.b64decode(path.read_bytes().strip(), validate=True)
    if not 0 < len(value) <= limit:
        raise ValueError(f"Invalid size: {path.name}")
    return value


def verify(catalog, key, signature):
    if not 8 <= len(signature) <= 128 or len(key) > 256:
        raise ValueError("Invalid catalog signature or key size")
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        der, pem, sig = (folder / name for name in ("key.der", "key.pem", "index.sig"))
        der.write_bytes(key)
        sig.write_bytes(signature)
        # Require canonical SPKI DER and the same named curve the app accepts.
        if openssl("pkey", "-pubin", "-inform", "DER", "-in", der, "-outform", "DER") != key:
            raise ValueError("Public key must be canonical SPKI DER")
        details = openssl("ec", "-pubin", "-inform", "DER", "-in", der, "-text", "-noout")
        if b"ASN1 OID: prime256v1" not in details:
            raise ValueError("Only named-curve P-256 keys are accepted")
        pem.write_bytes(openssl("pkey", "-pubin", "-inform", "DER", "-in", der, "-outform", "PEM"))
        openssl("dgst", "-sha256", "-verify", pem, "-signature", sig, catalog)


def verify_and_publish(root, output):
    key_path, signature_path = root / KEY_FILE, root / SIGNATURE_FILE
    if not (key_path.exists() or key_path.is_symlink() or signature_path.exists() or signature_path.is_symlink()):
        return None
    key = read_base64(key_path, 256)
    signature = read_base64(signature_path, 128)
    verify(output / "index.json", key, signature)
    (output / "index.sig").write_bytes(signature)
    (output / KEY_FILE).write_bytes(base64.b64encode(key) + b"\n")
    fingerprint = hashlib.sha256(key).hexdigest()
    print("Verified catalog signing key SHA-256:", fingerprint)
    return fingerprint


def sign_catalog(private_key, rotate=False):
    # Private keys must never be inside the repository or the generated site.
    private_key = private_key.expanduser().resolve(strict=True)
    if not private_key.is_file() or private_key.is_relative_to(ROOT):
        raise ValueError("Use a private key file outside this repository")
    from build import build
    build(verify_signatures=False)
    index = ROOT / "_site/index.json"
    key = openssl("pkey", "-in", private_key, "-pubout", "-outform", "DER")
    old = ROOT / KEY_FILE
    if old.exists() and read_base64(old, 256) != key and not rotate:
        raise ValueError("Publisher key differs; use --rotate-key only after planning explicit client reapproval")
    # OpenSSL may ask for the key passphrase interactively. No passphrase
    # is stored, passed on the command line, or included in build output.
    signature = openssl("dgst", "-sha256", "-sign", private_key, index)
    verify(index, key, signature)
    (ROOT / KEY_FILE).write_bytes(base64.b64encode(key) + b"\n")
    (ROOT / SIGNATURE_FILE).write_bytes(base64.b64encode(signature) + b"\n")
    build()
    print("Commit public key and signature text files with the catalog changes; never commit the private key.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("private_key", type=Path, help="P-256 private PEM key outside repository")
    parser.add_argument("--rotate-key", action="store_true")
    args = parser.parse_args()
    sign_catalog(args.private_key, args.rotate_key)
