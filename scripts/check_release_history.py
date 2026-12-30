"""Reject rewriting published release records or package bytes relative to trusted main."""
import argparse
import subprocess
from pathlib import Path
from build import ROOT, parse, release_records, require, load, release_package_path, digest


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def old_file(base, path):
    return git("show", f"{base}:{path}")


def verify(base):
    # Accept a commit only, not an arbitrary option or path.
    require(len(base) in (40, 64) and all(c in "0123456789abcdef" for c in base), "Expected baseline commit SHA")
    git("cat-file", "-e", base + "^{commit}")
    paths = set(git("ls-tree", "-r", "--name-only", base).decode("utf-8").splitlines())
    current = {(r["id"], r["version"]): r for r in release_records(ROOT)}
    previous = {}
    for path in sorted(paths):
        if path.startswith("releases/") and path.endswith(".json"):
            history = parse(old_file(base, path))
            for record in history["releases"]:
                key = (record["id"], record["version"])
                require(key not in previous, f"Duplicate historical release: {key}")
                previous[key] = record
                require(current.get(key) == record, f"Published release record changed or removed: {key}")
                package = release_package_path(ROOT, *key)
                require(package in paths, f"Missing historical package: {package}")
                # Compare against the actual baseline blob, not mutable metadata alone.
                old_hash = digest(old_file(base, package))
                target = ROOT / package
                require(target.is_file() and not target.is_symlink() and target.stat().st_size == record["sizeBytes"] and
                        digest(target.read_bytes()) == old_hash, f"Published package changed or removed: {package}")
    old_source = parse(old_file(base, "source.json"))
    source = load(ROOT / "source.json")
    require(source["sourceId"] == old_source["sourceId"], "Published source identity changed")
    signed = {"publisher-key.txt", "catalog-signature.txt"}
    had_signature = signed <= paths
    has_signature = all((ROOT / name).is_file() for name in signed)
    require(not had_signature or has_signature, "Published catalog cannot downgrade to unsigned")
    require(source["sequence"] >= old_source["sequence"], "Catalog sequence decreased")
    if previous != current or source != old_source or had_signature != has_signature:
        require(source["sequence"] > old_source["sequence"], "Advance catalog sequence for publication changes")
    if had_signature and has_signature and old_file(base, "publisher-key.txt") != (ROOT / "publisher-key.txt").read_bytes():
        require(source["sequence"] > old_source["sequence"], "Advance catalog sequence for key rotation")
    print(f"Preserved {len(previous)} published releases against {base[:12]}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline")
    verify(parser.parse_args().baseline)
