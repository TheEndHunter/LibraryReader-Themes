"""Build a reviewed, unsigned LibraryReader theme or mixed appearance bundle.

Use a trusted checkout of LibraryReader-Themes for the package validator.
This utility does not alter package archives, release histories or publish/.
"""
import argparse
import os
from pathlib import Path
import runpy
import sys


MAX_MEMBERS = 128
MAX_BYTES = 96 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_publisher(repo):
    script = repo / "scripts" / "build.py"
    require(script.is_file(), "Pass a trusted LibraryReader-Themes checkout with --repo.")
    publisher = runpy.run_path(str(script))
    required = ("create_theme_bundle", "bundle_member_record", "release_records",
                "stored_package_path", "collection_nodes")
    require(all(callable(publisher.get(name)) for name in required),
            "Update LibraryReader-Themes to the bundle-capable publisher.")
    return publisher


def latest_collection(repo, publisher, selection):
    parts = selection.split("/")
    require(1 <= len(parts) <= 3 and all(parts), "Use a collection ID or slash-separated collection path.")
    latest = {}
    for release in publisher["release_records"](repo):
        version = tuple(map(int, release["version"].split(".")))
        key = release["id"]
        if key not in latest or version > latest[key][0]:
            latest[key] = (version, release)
    result = []
    wanted = [part.casefold() for part in parts]
    for _, release in latest.values():
        if "collection" not in release:
            continue
        path = [node["id"].casefold() for node in publisher["collection_nodes"](release["collection"])]
        if path[:len(wanted)] != wanted:
            continue
        file = repo / publisher["stored_package_path"](release)
        require(file.is_relative_to(repo) and not any(
            parent.is_symlink() for parent in [file, *file.parents]
            if parent == repo or parent.is_relative_to(repo)), "Linked or invalid published package path.")
        result.append((file, release))
    require(result, "No latest published members match that collection.")
    return sorted(result, key=lambda pair: pair[1]["id"].casefold())


def directory_packages(directory):
    require(directory.is_dir() and not directory.is_symlink(), "Select a regular package directory.")
    result = []
    for parent, folders, files in os.walk(directory, followlinks=False):
        folders[:] = sorted(name for name in folders if not (Path(parent) / name).is_symlink())
        for name in sorted(files):
            path = Path(parent) / name
            if path.suffix.lower() == ".lrthemepack" and not path.is_symlink():
                result.append((path, None))
                require(len(result) <= MAX_MEMBERS, "Bundle member limit exceeded.")
    return result


def read_members(entries, publisher):
    require(len(entries) <= MAX_MEMBERS, "Select at most 128 complete theme packages.")
    remaining = MAX_BYTES
    members = []
    for path, release in entries:
        require(path.suffix.lower() == ".lrthemepack" and path.is_file() and not path.is_symlink(),
                f"Not a regular theme package: {path}")
        require(0 < path.stat().st_size <= remaining, "Bundle exceeds 96 MiB archive budget.")
        with path.open("rb") as stream:
            data = stream.read(remaining + 1)
        require(0 < len(data) <= remaining, "Bundle exceeds 96 MiB archive budget.")
        remaining -= len(data)
        record = release if release is not None else publisher["bundle_member_record"](data)
        members.append((record, data))
    return members


def write_new(path, data):
    require(path.suffix.lower() == ".lrthemebundle", "Output must end in .lrthemebundle.")
    # An existing file must never be replaced, even when the same name is used.
    with path.open("xb") as stream:
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            path.unlink(missing_ok=True)
            raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True, help="Trusted bundle-capable publisher checkout.")
    parser.add_argument("--name", required=True, help="Display name for the bundle.")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--files", nargs="+", type=Path, help="Explicit complete .lrthemepack files.")
    selection.add_argument("--directory", type=Path, help="Recursively collect .lrthemepack files; duplicate IDs are rejected.")
    selection.add_argument("--collection", help="Latest published collection members (including descendants).")
    parser.add_argument("--icons", nargs="+", type=Path, default=[], help="Explicit standalone .lriconpack files (v2; may be used alone).")
    parser.add_argument("--out", required=True, type=Path, help="New .lrthemebundle file, outside publish/.")
    parser.add_argument("--dry-run", action="store_true", help="Validate and report without writing the output.")
    args = parser.parse_args(argv)
    try:
        require(args.out.suffix.lower() == ".lrthemebundle", "Output must end in .lrthemebundle.")
        repo = args.repo.resolve(strict=True)
        publisher = load_publisher(repo)
        if args.collection is not None:
            entries = latest_collection(repo, publisher, args.collection)
        elif args.directory is not None:
            entries = directory_packages(args.directory)
        else:
            entries = [(path, None) for path in (args.files or [])]
        require(1 <= len(entries) + len(args.icons) <= MAX_MEMBERS, "Select between 1 and 128 theme or icon members.")
        members = read_members(entries, publisher)
        icons = []
        remaining = MAX_BYTES - sum(len(data) for _, data in members)
        if args.icons:
            require(callable(publisher.get("check_icon_pack")) and callable(publisher.get("create_mixed_theme_bundle")),
                    "Update LibraryReader-Themes to the mixed-bundle publisher.")
            for path in args.icons:
                require(path.suffix.lower() == ".lriconpack" and path.is_file() and not path.is_symlink(),
                        f"Not a regular icon pack: {path}")
                with path.open("rb") as stream:
                    data = stream.read(min(128 * 1024, remaining) + 1)
                require(0 < len(data) <= min(128 * 1024, remaining), "Icon pack exceeds bundle budget.")
                remaining -= len(data)
                icons.append(data)
                print(f"  {publisher['check_icon_pack'](data)['id']} (icon pack)")
            data = publisher["create_mixed_theme_bundle"](args.name, members, icons)
        else:
            data = publisher["create_theme_bundle"](args.name, members)
        for record, _ in members:
            print(f"  {record['id']} v{record['version']}")
        if args.dry_run:
            print(f"Dry run: validated {len(members)} themes and {len(icons)} standalone icon packs, {len(data)} bytes. No output written.")
        else:
            write_new(args.out, data)
            print(f"Created {args.out} ({len(members)} themes and {len(icons)} standalone icon packs, {len(data)} bytes).")
        print("Unsigned bundle; review in a bundle-capable LibraryReader build. Install missing external parents first.")
        return 0
    except Exception as ex:
        print(f"Bundle build failed: {ex}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
