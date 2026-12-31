"""Publish the version-controlled author guide and a minimal source starter ZIP."""
import io
import json
import zipfile
from pathlib import Path

from markdown_it import MarkdownIt


def publish_creator_resources(root, output, validate, validate_collection=None):
    guide = (root / "THEME_CREATION.md").read_text(encoding="utf-8")
    manifest = (root / "starter" / "manifest.json").read_bytes()
    definition = json.loads(manifest)
    validate(definition, "theme-v1")
    if {"license", "licensing", "changelog", "attribution", "source"} & definition.keys():
        raise ValueError("Starter source manifest must not duplicate file metadata.")
    licence = (root / "starter" / "LICENSE").read_bytes()
    attribution = (root / "starter" / "ATTRIBUTION.md").read_bytes()
    changelog = (root / "starter" / "CHANGELOG.md").read_bytes()
    licensing = (root / "starter" / "LICENSING.json").read_bytes()
    instructions = (root / "starter" / "README.md").read_bytes()
    if json.loads(licensing) != {"license": "NOASSERTION", "documents": [], "sources": []}:
        raise ValueError("Starter licensing sidecar must contain only safe placeholders.")
    if licence or attribution:
        raise ValueError("The starter licence and attribution must remain empty.")
    if changelog != b"# Changelog\n\n## [1.0.0]\n\n":
        raise ValueError("The starter changelog must contain only the version placeholder.")
    (output / "THEME_CREATION.md").write_text(guide, encoding="utf-8")
    # Only trusted version-controlled Markdown; HTML is disabled.
    body = MarkdownIt("commonmark", {"html": False}).enable("table").render(guide)
    (output / "theme-creation.html").write_text(
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>Creating themes for LibraryReader</title>'
        '<link rel="stylesheet" href="style.css"></head><body><main class="creator-guide">'
        '<nav><a href="index.html">Theme gallery</a><a href="theme-starter.zip" download>Download starter ZIP</a>'
        '<a href="THEME_CREATION.md" download>Markdown source</a></nav>'
        + body + '</main></body></html>', encoding="utf-8")
    collection_bytes = (root / "starter" / "collection.json").read_bytes()
    collection = json.loads(collection_bytes)
    if collection != {"schemaVersion": 1, "id": "CollectionStarter", "name": "Example Collection", "description": "Replace this collection description."}:
        raise ValueError("Starter collection must contain only safe placeholders.")
    if validate_collection is not None:
        validate_collection({key: value for key, value in collection.items() if key != "schemaVersion"})
    collection_instructions = (root / "starter" / "COLLECTION_README.md").read_bytes()
    # Fixed entry names, not arbitrary directory traversal. Empty directories are
    # appropriate for a SOURCE template, never for an installable .lrthemepack.
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        def directory(name):
            info = zipfile.ZipInfo(name)
            info.external_attr = (0o40755 << 16) | 0x10
            archive.writestr(info, b"")

        def file(name, data):
            info = zipfile.ZipInfo(name)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)

        def theme(folder, data):
            for suffix in ("", "backgrounds/", "licenses/", "notices/", "attribution/"):
                directory(folder + suffix)
            for name, content in (("manifest.json", data), ("LICENSE", licence),
                                  ("ATTRIBUTION.md", attribution), ("CHANGELOG.md", changelog),
                                  ("LICENSING.json", licensing), ("README.md", instructions)):
                file(folder + name, content)

        # Version-controlled ThemeBuilder snapshot; no network fetch at build time.
        file("build_theme_pack.py", (root / "starter" / "build_theme_pack.py").read_bytes())
        file("build_theme_bundle.py", (root / "starter" / "build_theme_bundle.py").read_bytes())
        theme("ThemeStarter/", manifest)
        directory("CollectionStarter/")
        file("CollectionStarter/collection.json", collection_bytes)
        file("CollectionStarter/README.md", collection_instructions)
        for folder, identifier, name in (("ExampleTheme", "creator.example-one", "Example Theme One"),
                                         ("SecondTheme", "creator.example-two", "Example Theme Two")):
            member = dict(definition, id=identifier, name=name)
            validate(member, "theme-v1")
            theme(f"CollectionStarter/{folder}/",
                  (json.dumps(member, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        directory("CollectionStarter/SeriesStarter/")
        file("CollectionStarter/SeriesStarter/collection.json",
             b'{"schemaVersion":1,"id":"SeriesStarter","name":"Example Series"}\n')
        member = dict(definition, id="creator.example-series", name="Example Series Theme")
        validate(member, "theme-v1")
        theme("CollectionStarter/SeriesStarter/ExampleCharacter/",
              (json.dumps(member, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    (output / "theme-starter.zip").write_bytes(buffer.getvalue())
