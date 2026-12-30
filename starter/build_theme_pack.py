"""LibraryReader ThemeBuilder 2.5 — interactive, transactional publication staging."""
import argparse
import os
import sys
import tempfile
import traceback
import time
import uuid
from contextlib import contextmanager
import io
import re
import runpy
from datetime import datetime, timezone
import hashlib
import json
import shutil
import struct
import zipfile
import zlib
from pathlib import Path
from typing import Dict, List, Optional

ALLOWED_PNG_CHUNKS = {b"IHDR", b"IDAT", b"IEND"}
MAX_MANIFEST_BYTES = 512 * 1024
MAX_BG_BYTES = 64 * 1024 * 1024
MAX_BG_DIMENSION = 3840
MAX_ARCHIVE_BYTES = 96 * 1024 * 1024
MAX_EXPANDED_BYTES = 96 * 1024 * 1024
MAX_BACKGROUNDS = 16
MAX_LICENCE_DOCUMENTS = 8
MAX_LICENCE_SOURCES = 8
MAX_LICENCE_BYTES = 64 * 1024
MAX_LICENCE_TOTAL = 128 * 1024
LICENCE_NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9._-]{0,98}[A-Za-z0-9])?")

LICENSE_FILE_PREFIXES = (
    "license",
    "licence",
    "copying",
    "attribution",
    "notice",
    "third-party", "third_party", "thirdparty", "copyright", "credits",
)
LICENSE_DIRS = ("licenses", "licences", "notices", "attribution", "attributions", "credits")
ATTRIBUTION_PREFIXES = ("attribution", "notice", "third-party", "third_party", "thirdparty", "copyright", "credits")
METADATA_NAMES = {"licensing.json", "attribution.json", "sources.json", "license-id", "license-id.txt", "licence-id", "licence-id.txt", "license.spdx", "licence.spdx"}
DEFAULT_APP_VERSION = "0.9.3-preview.1"
ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}")
VERSION_PATTERN = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)")
APP_VERSION_PATTERN = re.compile(VERSION_PATTERN.pattern + r"(?:-[0-9A-Za-z]+(?:[.-][0-9A-Za-z]+)*)?")


class SourceError(ValueError):
    """A validation failure tied to a concrete input file and optional location."""
    def __init__(self, path, message, *, line=None, column=None):
        self.path, self.line, self.column = Path(path), line, column
        where = str(self.path)
        if line is not None:
            where += f":{line}" + (f":{column}" if column is not None else "")
        super().__init__(f"{where}: {message}")


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_reject_duplicate_keys,
                          parse_constant=lambda value: (_ for _ in ()).throw(ValueError(f"Invalid JSON constant: {value}")))
    except json.JSONDecodeError as exc:
        raise SourceError(path, f"Invalid JSON: {exc.msg}", line=exc.lineno, column=exc.colno) from exc
    except (OSError, ValueError) as exc:
        raise SourceError(path, str(exc)) from exc


def read_source_text(path, root, limit, *, preserve_bom=False):
    try:
        safe_file(path, root, limit=limit)
        data = path.read_bytes()
        require(len(data) <= limit, f"File size {len(data):,} bytes exceeds limit {limit:,} bytes")
        return data.decode("utf-8" if preserve_bom else "utf-8-sig")
    except UnicodeDecodeError as exc:
        line = exc.object[:exc.start].count(b"\n") + 1
        raise SourceError(path, f"Invalid UTF-8 at byte {exc.start + 1}; save the file as UTF-8", line=line) from exc
    except (OSError, ValueError) as exc:
        raise SourceError(path, str(exc)) from exc


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def metadata_note(message):
    print(f"  [METADATA] {message}", flush=True)


def write_immutable(path: Path, data: bytes) -> None:
    """Allow identical reruns, but never replace an existing version with different bytes."""
    if path.is_symlink():
        raise ValueError(f"Refusing symlink: {path}")
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"Existing output differs: {path}. Use a new version or a clean staging directory.")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def json_bytes(value: dict) -> bytes:
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def validate_identity(manifest: dict, minimum_app_version: str, changelog: str) -> None:
    theme_id, version = manifest.get("id"), manifest.get("version")
    if not isinstance(theme_id, str) or not ID_PATTERN.fullmatch(theme_id) or theme_id.lower().startswith("libraryreader."):
        raise ValueError("Invalid or reserved theme ID")
    if not isinstance(version, str) or len(version) > 32 or not VERSION_PATTERN.fullmatch(version):
        raise ValueError("Version must be a stable numeric version, e.g. 1.0.0")
    if manifest.get("parent", "libraryreader.base") != "libraryreader.base":
        raise ValueError("Publisher v1 requires libraryreader.base as parent")
    if not APP_VERSION_PATTERN.fullmatch(minimum_app_version) or len(minimum_app_version) > 64:
        raise ValueError("Invalid minimum app version")
    for field, limit in (("name", 100), ("author", 200), ("license", 200)):
        value = manifest.get(field)
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError(f"Invalid {field}")
    if not changelog.strip() or len(changelog) > 4000:
        raise ValueError("Invalid changelog")


def check_background_references(manifest: dict, assets: Dict[str, bytes]) -> None:
    scopes = [manifest, *manifest.get("platforms", {}).values()]
    for variant in manifest.get("variants", {}).values():
        scopes.extend([variant, *variant.get("platforms", {}).values()])
    refs = set()
    for scope in scopes:
        for value in scope.get("background", {}).values():
            if value != "none":
                refs.add(value)
        if any(v.startswith("local.") for v in scope.get("fonts", {}).values()):
            raise ValueError("Publisher v1 does not accept bundled fonts")
    available = {"background." + digest for digest in assets}
    if refs != available:
        raise ValueError("Background references do not match the cleaned PNGs. "
                         f"Missing: {', '.join(sorted(refs - available)) or '(none)'}. "
                         f"Unused: {', '.join(sorted(available - refs)) or '(none)'}. "
                         "Update manifest background roles with the final hashes or remove unused PNGs.")
    for appearance, variant in manifest.get("defaultVariants", {}).items():
        if manifest.get("variants", {}).get(variant, {}).get("appearance") != appearance:
            raise ValueError("Invalid default variant")



def _reject_duplicate_keys(pairs: List[tuple]) -> dict:
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON key detected: {key!r}")
        obj[key] = value
    return obj


def strip_png_chunks(png_bytes: bytes) -> bytes:
    """Validate CRC/IHDR and keep only PNG signature + IHDR, IDAT, and IEND chunks."""
    sig = b"\x89PNG\r\n\x1a\n"
    if not png_bytes.startswith(sig):
        raise ValueError("Not a valid PNG file")

    out = bytearray(sig)
    pos = len(sig)
    saw_ihdr = False
    saw_iend = False
    compressed = bytearray()
    dimensions = None
    chunks = 0

    while pos + 12 <= len(png_bytes):
        length = struct.unpack(">I", png_bytes[pos : pos + 4])[0]
        chunk_type = png_bytes[pos + 4 : pos + 8]
        data_start = pos + 8
        data_end = data_start + length
        crc_end = data_end + 4
        if crc_end > len(png_bytes):
            raise ValueError("Truncated PNG chunk")

        chunk_data = png_bytes[data_start:data_end]
        expected_crc = struct.unpack(">I", png_bytes[data_end:crc_end])[0]
        actual_crc = zlib.crc32(chunk_type + chunk_data) & 0xFFFFFFFF
        if expected_crc != actual_crc:
            raise ValueError(f"CRC mismatch in PNG chunk {chunk_type!r}")

        chunks += 1
        if chunks > 2048:
            raise ValueError("PNG contains more than 2048 chunks")
        if pos == len(sig) and chunk_type != b"IHDR":
            raise ValueError("PNG must begin with IHDR")
        if chunk_type == b"IHDR":
            if saw_ihdr or length != 13:
                raise ValueError("Invalid or duplicate IHDR")
            saw_ihdr = True
            width, height, bit_depth, color_type, compression, filtering, interlace = struct.unpack(
                ">IIBBBBB", chunk_data
            )
            if width == 0 or height == 0 or width > MAX_BG_DIMENSION or height > MAX_BG_DIMENSION:
                raise ValueError(f"PNG dimensions {width}x{height} out of range (1..{MAX_BG_DIMENSION})")
            if bit_depth != 8 or color_type not in (2, 6) or (compression, filtering, interlace) != (0, 0, 0):
                raise ValueError("PNG must be non-interlaced 8-bit RGB or RGBA")

            dimensions = (width, height, 4 if color_type == 6 else 3)
        elif chunk_type == b"IDAT":
            if not saw_ihdr:
                raise ValueError("IDAT before IHDR")
            compressed.extend(chunk_data)
        elif chunk_type == b"IEND":
            if length != 0 or crc_end != len(png_bytes):
                raise ValueError("Invalid IEND or trailing PNG data")
        elif chunk_type in (b"acTL", b"fcTL", b"fdAT", b"tRNS") or not (chunk_type[0] & 32):
            # Do not silently flatten animation or discard meaningful transparency.
            raise ValueError(f"Unsupported PNG chunk {chunk_type!r}; export static RGB/RGBA PNG")

        if chunk_type in ALLOWED_PNG_CHUNKS:
            out.extend(png_bytes[pos:crc_end])

        pos = crc_end
        if chunk_type == b"IEND":
            saw_iend = True
            break

    if not saw_ihdr or not saw_iend or not compressed:
        raise ValueError("PNG missing required IHDR, IDAT or IEND chunk")

    result = bytes(out)
    if len(result) > MAX_BG_BYTES:
        raise ValueError(f"Stripped PNG is {len(result):,} bytes; limit {MAX_BG_BYTES:,} bytes")
    width, height, channels = dimensions
    stride = width * channels + 1
    expected = stride * height
    inflater = zlib.decompressobj()
    raw = inflater.decompress(compressed, expected + 1)
    if (len(raw) != expected or not inflater.eof or inflater.unused_data or inflater.unconsumed_tail
            or any(raw[i] > 4 for i in range(0, expected, stride))):
        raise ValueError("Invalid PNG expanded scanline length or filter")
    return result


def discover_background_files(theme_dir: Path) -> List[Path]:
    """Find PNGs across variant subfolders, excluding preview files and unsafe links."""
    candidates = []
    def walk(folder):
        for path in sorted(folder.iterdir(), key=lambda p: (p.name.casefold(), p.name)):
            if path.name.startswith(".") or path.stem.casefold().startswith("preview"):
                continue
            if is_linklike(path):
                raise SourceError(path, "Linked artwork source is not allowed")
            if path.is_dir():
                walk(path)
            elif path.is_file() and path.suffix.casefold() == ".png":
                candidates.append(path)
    for path in sorted(theme_dir.iterdir(), key=lambda p: (p.name.casefold(), p.name)):
        if path.name.casefold() in ("assets", "backgrounds"):
            if is_linklike(path) or not path.is_dir():
                raise SourceError(path, "Expected a regular artwork directory")
            walk(path)
        elif path.suffix.casefold() == ".png" and not path.stem.casefold().startswith("preview") and not path.name.startswith("."):
            safe_file(path, theme_dir, limit=MAX_ARCHIVE_BYTES)
            candidates.append(path)
    return candidates


def discover_license_files(theme_dir: Path) -> List[Path]:
    """Discover portable text files, regardless of case or extension, without following links."""
    candidates = []
    def walk(folder):
        for path in sorted(folder.iterdir(), key=lambda p: (p.name.casefold(), p.name)):
            if path.name.startswith("."):
                continue
            if is_linklike(path):
                raise SourceError(path, "Symlink or junction in licence directory")
            if path.is_dir():
                walk(path)
            elif path.is_file():
                candidates.append(path)
            else:
                raise SourceError(path, "Expected a regular licence file")
    for path in sorted(theme_dir.iterdir(), key=lambda p: (p.name.casefold(), p.name)):
        name = path.name.casefold()
        if name in METADATA_NAMES or name.startswith("."):
            continue
        if name in LICENSE_DIRS and (path.is_dir() or is_linklike(path)):
            if is_linklike(path):
                raise SourceError(path, "Symlink or junction in licence directory")
            walk(path)
        elif not path.is_dir() and name.startswith(LICENSE_FILE_PREFIXES):
            candidates.append(path)
    return candidates


def document_key(name):
    """Treat LICENSE, LICENSE.md and LICENSE.txt as aliases for reconciliation."""
    name = name.casefold()
    return name[:-len(Path(name).suffix)] if Path(name).suffix in (".md", ".txt") else name


def named_inputs(theme_dir, names):
    return sorted((p for p in theme_dir.iterdir() if p.name.casefold() in names),
                  key=lambda p: (p.name.casefold(), p.name))


def load_metadata_file(path, theme_dir):
    safe_file(path, theme_dir, limit=MAX_MANIFEST_BYTES)
    return load_json(path)


def read_licensing_metadata(theme_dir):
    """Builder-only structured sidecars; they are not copied into the package."""
    metadata, origins = {}, {}
    def set_field(field, value, path):
        if field in metadata and metadata[field] != value:
            raise SourceError(path, f"Conflicting {field} declaration; also defined in {origins[field]}")
        metadata[field], origins[field] = value, path
    for path in named_inputs(theme_dir, {"licensing.json", "attribution.json", "sources.json"}):
        value = load_metadata_file(path, theme_dir)
        if path.name.casefold() == "licensing.json":
            if not isinstance(value, dict) or set(value) - {"license", "sources", "documents"}:
                raise SourceError(path, "Expected an object with license, sources and/or documents (name/appliesTo only)")
            for field, item in value.items():
                set_field(field, item, path)
        else:
            if isinstance(value, dict) and set(value) == {"sources"}:
                value = value["sources"]
            if not isinstance(value, list):
                raise SourceError(path, "Expected a source array or an object containing sources")
            set_field("sources", value, path)
    for path in named_inputs(theme_dir, METADATA_NAMES - {"licensing.json", "attribution.json", "sources.json"}):
        value = read_source_text(path, theme_dir, 4096).strip()
        try:
            licence_text(value, 200)
        except ValueError as exc:
            raise SourceError(path, "Expected one non-empty licence identifier") from exc
        set_field("license", value, path)
    return metadata, origins


def declared_document_license(path, text):
    """Recognise explicit SPDX declarations or a few unambiguous standard headings.

    Do not classify arbitrary legal prose or third-party notices as the theme licence.
    """
    if document_key(path.name) not in ("license", "licence", "copying"):
        return None
    lines = text.lstrip("\ufeff").splitlines()
    matches = [(i, m.group(1).strip()) for i, line in enumerate(lines, 1)
               if (m := re.fullmatch(r"\s*(?:#\s*)?SPDX-License-Identifier:\s*(.+?)\s*", line, re.I))]
    if matches:
        if len({v for _, v in matches}) > 1:
            raise SourceError(path, "Conflicting SPDX-License-Identifier declarations", line=matches[1][0])
        return matches[0][1]
    normalized = " ".join(text.lstrip("\ufeff").split()).casefold()
    heading = next((line.strip().lstrip("# ").casefold() for line in lines if line.strip()), "")
    if heading == "mit license" and "permission is hereby granted, free of charge" in normalized and 'the software is provided "as is"' in normalized:
        return "MIT"
    if heading == "apache license" and "version 2.0, january 2004" in normalized and "terms and conditions for use, reproduction, and distribution" in normalized:
        return "Apache-2.0"
    return None


def require(condition, message):
    if not condition:
        raise ValueError(message)


def licence_name(name):
    return bool(LICENCE_NAME.fullmatch(name)) and Path(name).suffix.lower() in ("", ".md", ".txt")


def licence_text(value, limit, multiline=False):
    import unicodedata
    require(isinstance(value, str) and bool(value.strip()) and len(value.encode("utf-16-le")) // 2 <= limit,
            "Invalid licensing text")
    require(not any(unicodedata.category(ch) == "Cc" and not (multiline and ch in "\r\n\t") for ch in value),
            "Control characters in licensing text")
    return value


def licence_url(value):
    from urllib.parse import urlsplit
    import ipaddress
    licence_text(value, 2048)
    require(value.startswith("https://") and not any(ch.isspace() or ch == "\\" for ch in value),
            "Attribution links must be HTTPS URLs")
    parsed = urlsplit(value)
    host = parsed.hostname or ""
    require(parsed.scheme == "https" and not parsed.username and parsed.password is None and "@" not in parsed.netloc
            and parsed.port in (None, 443) and "." in host and not host.lower().endswith(".local")
            and re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?", host),
            "Invalid attribution URL")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return value
    raise ValueError("Attribution links must use a DNS hostname")


def licence_entries(manifest):
    """Validate persistent manifest notices and return exact UTF-8 archive mirrors."""
    info = manifest.get("licensing", {})
    require(isinstance(info, dict) and set(info) <= {"documents", "sources"}, "Invalid licensing object")
    documents, sources = info.get("documents", []), info.get("sources", [])
    require(isinstance(documents, list) and len(documents) <= MAX_LICENCE_DOCUMENTS,
            f"licensing.documents must be an array of at most {MAX_LICENCE_DOCUMENTS} documents")
    require(isinstance(sources, list) and len(sources) <= MAX_LICENCE_SOURCES,
            f"licensing.sources must be an array of at most {MAX_LICENCE_SOURCES} sources")
    entries, names, total = {}, set(), 0
    for doc in documents:
        require(isinstance(doc, dict) and {"name", "text"} <= set(doc) <= {"name", "text", "appliesTo"},
                "Invalid licence document")
        name = licence_text(doc["name"], 100)
        require(licence_name(name) and name.casefold() not in names, "Invalid or duplicate licence filename")
        names.add(name.casefold())
        data = licence_text(doc["text"], MAX_LICENCE_BYTES, multiline=True).encode("utf-8")
        total += len(data)
        require(len(data) <= MAX_LICENCE_BYTES, f"Licence document {name}: {len(data):,} bytes exceeds {MAX_LICENCE_BYTES:,} bytes")
        require(total <= MAX_LICENCE_TOTAL, f"Combined licence documents: {total:,} bytes exceeds {MAX_LICENCE_TOTAL:,} bytes (at {name})")
        if "appliesTo" in doc:
            licence_text(doc["appliesTo"], 200)
        entries["licenses/" + name] = data
    for i, item in enumerate(sources):
        require(isinstance(item, dict) and {"name", "url"} <= set(item) <=
                {"name", "url", "author", "licenseUrl", "revision"}, f"licensing.sources[{i}]: invalid attribution source")
        for field in ("name", "url", "licenseUrl", "author", "revision"):
            if field not in item:
                continue
            try:
                if field in ("url", "licenseUrl"):
                    licence_url(item[field])
                else:
                    licence_text(item[field], 200)
            except (ValueError, TypeError) as exc:
                raise ValueError(f"licensing.sources[{i}].{field}: {exc}") from exc
    return entries


def collect_licensing(theme_dir: Path, manifest: dict, require_license_files: bool,
                      *, strict=False, discard_stale=False) -> None:
    """Rebuild package mirrors from files; never edit input files or use mtimes as truth."""
    info = manifest.pop("licensing", {})
    legacy_source = manifest.pop("source", None)
    legacy_attribution = manifest.pop("attribution", None)
    if not isinstance(info, dict) or set(info) - {"documents", "sources"}:
        raise SourceError(theme_dir / "manifest.json", "Invalid licensing object; migrate its metadata to LICENSING.json")
    old_docs = info.get("documents", [])
    if not isinstance(old_docs, list) or any(not isinstance(d, dict) or not isinstance(d.get("name"), str) for d in old_docs):
        raise SourceError(theme_dir / "manifest.json", "Invalid licensing.documents; expected named documents")
    old_by_key = {}
    for doc in old_docs:
        old_by_key.setdefault(document_key(doc["name"]), []).append(doc)
    meta, origins = read_licensing_metadata(theme_dir)
    docs, paths, id_candidates = {}, {}, []
    for path in discover_license_files(theme_dir):
        if not licence_name(path.name):
            raise SourceError(path, "Unsupported licence filename; use .md, .txt or extensionless text")
        text = read_source_text(path, theme_dir, MAX_LICENCE_BYTES, preserve_bom=True)
        if not text.strip().strip("\ufeff").strip():
            raise SourceError(path, "Empty licence/attribution document; fill it or remove the placeholder")
        try:
            licence_text(text, MAX_LICENCE_BYTES, multiline=True)
        except ValueError as exc:
            raise SourceError(path, str(exc)) from exc
        key = document_key(path.name)
        if key in docs:
            other = paths[key]
            if docs[key]["text"] != text:
                raise SourceError(path, f"Conflicting document aliases: {other} and {path}; keep the correct file (timestamps cannot determine legal intent)")
            metadata_note(f"Identical document alias {path} ignored; using {other}")
            continue
        docs[key], paths[key] = {"name": path.name, "text": text}, path
        identifier = declared_document_license(path, text)
        if identifier:
            id_candidates.append((identifier, path))
        if key in old_by_key:
            state = "replaced stale manifest mirror" if any(d.get("text") != text or d["name"] != path.name for d in old_by_key[key]) else "verified manifest mirror"
            metadata_note(f"{path}: {state}; source file wins")
        else:
            metadata_note(f"{path}: loaded document ({len(text.encode('utf-8'))} bytes)")
    stale = [d["name"] for key, entries in old_by_key.items() if key not in docs for d in entries]
    if stale:
        message = "Manifest-only documents have no matching source file: " + ", ".join(stale)
        if not discard_stale:
            raise SourceError(theme_dir / "manifest.json", message + ". Restore the files or use --discard-stale-metadata only after confirming no notice is required.")
        metadata_note(message + "; explicitly discarded")
    # appliesTo is structured metadata, not licence text. A sidecar is authoritative.
    if "documents" in meta:
        annotations = meta["documents"]
        origin = origins["documents"]
        if not isinstance(annotations, list):
            raise SourceError(origin, "documents must be an array of name/appliesTo objects")
        annotated = set()
        for i, doc in enumerate(annotations):
            if not isinstance(doc, dict) or set(doc) != {"name", "appliesTo"} or not isinstance(doc["name"], str):
                raise SourceError(origin, f"documents[{i}] must contain only name and appliesTo")
            key = document_key(doc["name"])
            if key not in docs or key in annotated:
                raise SourceError(origin, f"documents[{i}].name does not match a unique source file: {doc['name']}")
            annotated.add(key)
            try:
                docs[key]["appliesTo"] = licence_text(doc["appliesTo"], 200)
            except ValueError as exc:
                raise SourceError(origin, f"documents[{i}].appliesTo: {exc}") from exc
    else:
        for key, doc in docs.items():
            values = [d["appliesTo"] for d in old_by_key.get(key, []) if "appliesTo" in d]
            if values:
                if strict or any(v != values[0] for v in values):
                    raise SourceError(theme_dir / "manifest.json", f"Move appliesTo for {doc['name']} to LICENSING.json documents")
                doc["appliesTo"] = values[0]
                metadata_note(f"Legacy appliesTo for {doc['name']} retained; move to LICENSING.json")
    if "license" in meta:
        id_candidates.insert(0, (meta["license"], origins["license"]))
    if id_candidates:
        identifier, origin = id_candidates[0]
        try:
            licence_text(identifier, 200)
        except ValueError as exc:
            raise SourceError(origin, f"Invalid licence identifier: {exc}") from exc
        for other, path in id_candidates[1:]:
            if identifier != other:
                raise SourceError(path, f"Licence identifier {other!r} conflicts with {identifier!r} from {origin}")
        if manifest.get("license") != identifier:
            metadata_note(f"{origin}: license {manifest.get('license')!r} -> {identifier!r}; source wins")
        manifest["license"] = identifier
    elif manifest.get("license"):
        if strict:
            raise SourceError(theme_dir / "manifest.json", "Move license identifier to LICENSE-ID or LICENSING.json, or add an explicit SPDX declaration")
        metadata_note("Using legacy manifest license identifier; prefer LICENSE-ID, LICENSING.json or an SPDX declaration")
    sources = info.get("sources", [])
    if legacy_source is not None and "sources" not in meta and not (isinstance(legacy_source, dict) and "name" in legacy_source and "url" in legacy_source):
        raise SourceError(theme_dir / "manifest.json", "Unrecognised legacy source; migrate it to ATTRIBUTION.json")
    if not sources and isinstance(legacy_source, dict) and "name" in legacy_source and "url" in legacy_source:
        sources = [{k: legacy_source[k] for k in ("name", "url", "author", "licenseUrl", "revision") if k in legacy_source}]
    if "sources" in meta:
        if not isinstance(meta["sources"], list):
            raise SourceError(origins["sources"], "sources must be an array")
        if sources != meta["sources"]:
            metadata_note(f"{origins['sources']}: replaced legacy manifest attribution sources")
        sources = meta["sources"]
    elif sources:
        if strict:
            raise SourceError(theme_dir / "manifest.json", "Move licensing.sources to ATTRIBUTION.json or LICENSING.json")
        metadata_note("Using legacy manifest attribution sources; migrate to ATTRIBUTION.json")
    if legacy_attribution:
        if not any(d["name"].casefold().startswith(ATTRIBUTION_PREFIXES) for d in docs.values()) and "sources" not in meta:
            raise SourceError(theme_dir / "manifest.json", "Top-level attribution has no file replacement; migrate to ATTRIBUTION.md or ATTRIBUTION.json")
        metadata_note("Top-level attribution replaced by source files")
    manifest["licensing"] = {"documents": list(docs.values()), "sources": sources}
    if not docs and not sources and "sources" not in meta:
        manifest.pop("licensing")
    try:
        licence_entries(manifest)
    except ValueError as exc:
        raise SourceError(origins.get("sources", theme_dir / "manifest.json"), f"Generated licensing metadata: {exc}; source files: {', '.join(str(p) for p in paths.values()) or '(none)'}") from exc
    if require_license_files and not has_licence(manifest):
        raise SourceError(theme_dir, "No non-empty LICENSE/LICENCE/COPYING document (--require-license)")


def export_license_sidecars(
    theme_dir: Path,
    publish_root: Path,
    manifest: dict,
    require_license_files: bool = False,
) -> Dict[str, object]:
    """Write review copies of the exact validated archive mirrors, not independent inputs."""
    theme_id, version = manifest["id"], manifest["version"]
    entries = licence_entries(manifest)
    copied_entries = []
    for entry, data in entries.items():
        name = entry.removeprefix("licenses/")
        relative = f"{theme_id}/{version}/{name}"
        write_immutable(publish_root / "licenses" / relative, data)
        copied_entries.append({"path": relative, "sizeBytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    return {"id": theme_id, "version": version, "license": manifest["license"],
            "author": manifest["author"], "files": copied_entries}


def read_history(path: Path, theme_id: str, publisher: Optional[dict] = None) -> dict:
    if path.is_symlink():
        raise ValueError(f"Refusing symlink: {path}")
    if not path.exists():
        return {"schemaVersion": 1, "id": theme_id, "releases": []}
    history = load_json(path)
    if publisher is not None:
        publisher["validate"](history, "release-history-v1")
    if history.get("schemaVersion") != 1 or history.get("id") != theme_id or not isinstance(history.get("releases"), list):
        raise ValueError(f"Invalid release history: {path}")
    seen = set()
    for record in history["releases"]:
        version = record.get("version")
        if record.get("id") != theme_id or not isinstance(version, str) or not VERSION_PATTERN.fullmatch(version) or version in seen:
            raise ValueError(f"Invalid or duplicate release in {path}")
        seen.add(version)
    return history


def merge_history(theme_id: str, *histories: dict) -> dict:
    records = {}
    for history in histories:
        for record in history["releases"]:
            version = record["version"]
            if version in records and records[version] != record:
                raise ValueError(f"Cannot change published/staged release {theme_id} {version}")
            records[version] = record
    return {"schemaVersion": 1, "id": theme_id,
            "releases": sorted(records.values(), key=lambda r: tuple(map(int, r["version"].split("."))))}


def validate_collection_node(collection):
    require(isinstance(collection, dict) and set(collection) <= {"id", "name", "description"}
            and {"id", "name"} <= set(collection), "Invalid collection metadata")
    key = collection["id"]
    require(isinstance(key, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", key)
            and key.upper() not in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
                                    *(f"LPT{i}" for i in range(1, 10))},
            "Invalid collection directory")
    for field, limit in (("name", 100), ("description", 1000)):
        if field in collection:
            value = collection[field]
            require(isinstance(value, str) and len(value) <= limit and
                    (field != "name" or bool(value.strip())) and
                    not any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in value),
                    f"Invalid collection {field}")
    return collection


def collection_nodes(collection):
    require(isinstance(collection, dict), "Invalid collection metadata")
    children = collection.get("subcollections", [])
    require(isinstance(children, list) and len(children) <= 2 and
            ("subcollections" not in collection or bool(children)), "Invalid collection depth")
    return [validate_collection_node({k: v for k, v in collection.items() if k != "subcollections"}),
            *(validate_collection_node(child) for child in children)]


def validate_collection(collection):
    collection_nodes(collection)
    return collection


def collection_key(collection):
    return "/".join(node["id"] for node in collection_nodes(collection))


def storage_path(release, publisher=None):
    """Use the publisher's canonical release path, never the source folder name."""
    if publisher is not None and "stored_package_path" in publisher:
        return publisher["stored_package_path"](release)
    key, version = release["id"], release["version"]
    require(ID_PATTERN.fullmatch(key) and VERSION_PATTERN.fullmatch(version), "Invalid package identity")
    if "collection" in release:
        require(publisher is None, "Update LibraryReader-Themes to the collection-aware publisher before building collections.")
        directory = collection_key(release["collection"])
        path = f"packages/{directory}/{key}_{version}.lrthemepack"
        require(len(path) <= 256 and len(path.rsplit("/", 1)[1]) <= 128, "Collection package path too long")
        return path
    return f"packages/{key}_{version}.lrthemepack"


def build_pack(
    manifest: dict,
    background_files: List[Path],
    out_root: Path,
    minimum_app_version: str = DEFAULT_APP_VERSION,
    changelog: str = "Initial release.",
    publisher: Optional[dict] = None,
    collection: Optional[dict] = None,
) -> Dict[str, Path]:
    validate_identity(manifest, minimum_app_version, changelog)
    if manifest.get("schemaVersion") != 1:
        raise ValueError("manifest.json must have schemaVersion == 1")

    license_id = manifest.get("license")
    if not isinstance(license_id, str) or not license_id.strip():
        raise ValueError("manifest.json must define a non-empty 'license' field")

    theme_id = manifest["id"]
    version = manifest["version"]

    notices = licence_entries(manifest)
    if publisher is not None and (notices or manifest.get("licensing", {}).get("sources")) and "licence_entries" not in publisher:
        raise ValueError("Update the themes repository to the licensing publisher before staging licensed packages")
    if publisher is not None:
        check_publisher_limits(manifest, publisher)
    manifest_bytes = json_bytes(manifest)
    if len(manifest_bytes) > MAX_MANIFEST_BYTES:
        raise ValueError(f"manifest.json exceeds {MAX_MANIFEST_BYTES // 1024} KiB ({len(manifest_bytes)} bytes)")

    cleaned_backgrounds: Dict[str, bytes] = {}
    expanded_size = len(manifest_bytes) + sum(map(len, notices.values()))
    effective_count = min(MAX_BACKGROUNDS, publisher.get("MAX_BACKGROUNDS", 4)) if publisher else MAX_BACKGROUNDS
    effective_expanded = min(MAX_EXPANDED_BYTES, publisher.get("MAX_EXPANDED_BYTES", MAX_EXPANDED_BYTES)) if publisher else MAX_EXPANDED_BYTES
    for bg_path in background_files:
        try:
            if bg_path.stat().st_size > MAX_ARCHIVE_BYTES:
                raise ValueError(f"Source PNG exceeds {MAX_ARCHIVE_BYTES:,} bytes")
            cleaned = strip_png_chunks(bg_path.read_bytes())
            if publisher is not None:
                png_limit = publisher.get("MAX_PNG", 4 * 1024 * 1024)
                if len(cleaned) > png_limit:
                    raise ValueError(f"Cleaned PNG: {len(cleaned):,} bytes exceeds publisher checkout limit {png_limit:,} bytes. Update LibraryReader-Themes.")
                width, height = struct.unpack_from(">II", cleaned, 16)
                dimension_limit = publisher.get("MAX_PNG_DIMENSION", 2048)
                if max(width, height) > dimension_limit:
                    raise ValueError(f"PNG dimensions {width}x{height} exceed publisher checkout limit {dimension_limit}x{dimension_limit}. Update LibraryReader-Themes.")
                publisher["check_png"](cleaned)
            digest = hashlib.sha256(cleaned).hexdigest()
            if digest not in cleaned_backgrounds:
                if len(cleaned_backgrounds) >= effective_count:
                    raise ValueError(f"Unique background limit {effective_count} exceeded; update older publisher or share assets across variants.")
                expanded_size += len(cleaned)
                if expanded_size > effective_expanded:
                    raise ValueError(f"Expanded package {expanded_size:,} bytes exceeds limit {effective_expanded:,} bytes")
                cleaned_backgrounds[digest] = cleaned
            else:
                print(f"  [DEDUP] {bg_path.name}: already included")
            print(f"  [PNG] {bg_path.name}: background.{digest} ({len(cleaned):,} bytes)")
        except Exception as exc:
            raise SourceError(bg_path, f"Background PNG: {exc}") from exc
    print(f"  [SIZE] {len(cleaned_backgrounds)} unique backgrounds; expanded ZIP {expanded_size:,}/{effective_expanded:,} bytes")

    check_background_references(manifest, cleaned_backgrounds)

    identity = {"id": theme_id, "version": version}
    if collection is not None:
        identity["collection"] = validate_collection(collection)
    pkg_path = out_root / storage_path(identity, publisher)
    rel_path = out_root / "releases" / f"{theme_id}_Releases.json"
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        def add_entry(name: str, data: bytes) -> None:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            zf.writestr(info, data)
        add_entry("manifest.json", manifest_bytes)
        for name, data in sorted(notices.items()):
            add_entry(name, data)
        for digest in sorted(cleaned_backgrounds):
            add_entry(f"backgrounds/background.{digest}.png", cleaned_backgrounds[digest])

    archive_bytes = buffer.getvalue()
    archive_limit = min(MAX_ARCHIVE_BYTES, publisher.get("MAX_ARCHIVE", 33 * 1024 * 1024)) if publisher else MAX_ARCHIVE_BYTES
    if len(archive_bytes) > archive_limit:
        raise ValueError(f"Archive size {len(archive_bytes):,} bytes exceeds limit {archive_limit:,} bytes; update older publisher or optimise assets")
    print(f"  [SIZE] Archive {len(archive_bytes):,}/{archive_limit:,} bytes")

    release_meta = {
        "id": theme_id,
        "version": version,
        "minimumAppVersion": minimum_app_version,
        "author": manifest["author"],
        "license": license_id,
        "changelog": changelog,
        "sizeBytes": len(archive_bytes),
        "sha256": hashlib.sha256(archive_bytes).hexdigest(),
    }
    if collection is not None:
        release_meta["collection"] = collection
    if publisher is not None:
        publisher["validate"](release_meta, "release-v1")
        publisher["check_package"](archive_bytes, release_meta)
    staged = read_history(rel_path, theme_id, publisher)
    existing = read_history(publisher["ROOT"] / "releases" / rel_path.name, theme_id, publisher) if publisher else {"releases": []}
    history = merge_history(theme_id, existing, staged, {"releases": [release_meta]})
    if publisher:
        publisher["validate"](history, "release-history-v1")
    write_immutable(pkg_path, archive_bytes)
    rel_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = rel_path.with_suffix(".json.tmp")
    if tmp.is_symlink():
        raise ValueError(f"Refusing symlink: {tmp}")
    tmp.write_bytes(json_bytes(history))
    tmp.replace(rel_path)
    return {"package": pkg_path, "release": rel_path}



class BuildCancelled(Exception):
    pass


class SkipTheme(Exception):
    pass


class BuildFailure(Exception):
    def __init__(self, phase, theme, exc):
        self.phase, self.theme, self.cause = phase, theme, exc
        super().__init__(str(exc))


@contextmanager
def phase(name, theme=None, source=None):
    started = time.monotonic()
    label = f"{theme} / {name}" if theme else name
    print(f"[{stamp()}] [BEGIN] {label}" + (f" — {source}" if source else ""), flush=True)
    try:
        yield
    except (BuildCancelled, SkipTheme, BuildFailure):
        raise
    except Exception as exc:
        failure = BuildFailure(name, theme, exc)
        failure.source = source
        failure.elapsed = time.monotonic() - started
        raise failure from exc
    else:
        print(f"[{stamp()}] [PASS] {label} ({time.monotonic() - started:.3f}s)", flush=True)


def ask(prompt, *, default=None):
    try:
        result = input(prompt).strip()
    except EOFError as exc:
        raise BuildCancelled("Input ended. Re-run interactively or provide non-interactive metadata.") from exc
    if result.lower() == ":abort":
        raise BuildCancelled("Cancelled by user.")
    return result if result else default


def choice(prompt, choices):
    while True:
        answer = ask(prompt)
        if answer and answer.lower() in choices:
            return answer.lower()
        print("  Choose " + "/".join(choices) + " (or :abort).")


def safe_file(path, root, *, limit=None):
    if not path.is_file() or is_linklike(path) or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Expected a regular file inside {root}: {path}")
    relative = path.relative_to(root)
    for i in range(1, len(relative.parts)):
        if is_linklike(root / Path(*relative.parts[:i])):
            raise ValueError(f"Symlinked source directory: {path}")
    if limit is not None and path.stat().st_size > limit:
        raise ValueError(f"File size {path.stat().st_size:,} bytes exceeds limit {limit:,} bytes: {path}")
    return path


def read_manifest(theme_dir):
    path = safe_file(theme_dir / "manifest.json", theme_dir, limit=MAX_MANIFEST_BYTES)
    manifest = load_json(path)
    require(isinstance(manifest, dict), "Manifest must be a JSON object")
    if "extends" in manifest:
        if "parent" in manifest and manifest["parent"] != manifest["extends"]:
            raise ValueError("Conflicting parent and extends values")
        manifest["parent"] = manifest.pop("extends")
    require(type(manifest.get("schemaVersion")) is int and manifest["schemaVersion"] == 1,
            "manifest.json must have schemaVersion 1")
    return manifest


# Accept common version headings: ## [1.0.1] - 2026-12-29, ## v1.0.1, etc.
CHANGELOG_HEADING = re.compile(r"^\s*(?:#{1,6}\s+)?\[?v?(\d+\.\d+\.\d+)\]?(?=\s|$|:)", re.I)
UNRELEASED_HEADING = re.compile(r"^\s*(?:#{1,6}\s+)?\[?unreleased\]?\s*$", re.I)


def find_changelog(theme_dir, version):
    candidates = sorted(p for p in theme_dir.iterdir() if p.name.lower() in
                        {"changelog", "changelog.md", "changelog.txt", "changes", "changes.md", "changes.txt", "history", "history.md", "history.txt"})
    if len(candidates) > 1:
        raise SourceError(theme_dir, "Multiple changelog files found; retain one: " +
                          ", ".join(p.name for p in candidates))
    if not candidates:
        return None
    p = candidates[0]
    text = read_source_text(p, theme_dir, 256 * 1024)
    lines = text.splitlines()
    headings = [(i, match.group(1) if match else None) for i, line in enumerate(lines)
                if (match := CHANGELOG_HEADING.match(line)) or UNRELEASED_HEADING.match(line)]
    if headings:
        matches = [index for index, (_, v) in enumerate(headings) if v == version]
        if len(matches) > 1:
            raise SourceError(p, f"Multiple changelog sections for {version}; headings at lines " + ", ".join(str(headings[j][0] + 1) for j in matches))
        if not matches:
            print(f"  [NOTE] {p.name} has no section for {version}; not reusing an older entry.")
            return None
        j = matches[0]
        end = headings[j+1][0] if j+1 < len(headings) else len(lines)
        text = "\n".join(lines[headings[j][0]+1:end]).strip()
    else:
        # A blank starter heading is not a release note.
        text = "\n".join(line for line in lines if not re.fullmatch(r"\s*#\s*(?:change ?log|changes)\s*", line, re.I)).strip()
    if not text:
        return None
    if len(text) > 4000:
        raise SourceError(p, f"Changelog for {version} exceeds 4,000 characters; shorten it")
    try:
        licence_text(text, 4000, multiline=True)
    except ValueError as exc:
        raise SourceError(p, f"Invalid changelog for {version}: {exc}") from exc
    print(f"  [OK] Changelog: {p} ({version})")
    return text


def resolve_changelog(theme_dir, manifest, args):
    legacy = manifest.pop("changelog", None)
    value = find_changelog(theme_dir, manifest["version"])
    if value:
        if legacy is not None and legacy != value:
            metadata_note("Changelog file replaces stale manifest changelog")
        if args.changelog is not None and args.changelog != value:
            metadata_note("Changelog file takes precedence over --changelog; update the file instead")
        return licence_text(value, 4000, multiline=True)
    if legacy is not None:
        metadata_note("Manifest changelog ignored; move the release note to CHANGELOG.md")
    if args.changelog is not None and not getattr(args, "strict_source_metadata", False):
        metadata_note("Using explicit --changelog fallback; prefer a versioned source file")
        return licence_text(args.changelog, 4000, multiline=True)
    if args.non_interactive or getattr(args, "strict_source_metadata", False):
        raise SourceError(theme_dir, f"No changelog for {manifest['version']}. Add CHANGELOG.md with a matching version heading.")
    print(f"  [INPUT] No changelog for {manifest['id']} {manifest['version']}.")
    while True:
        value = ask("  Describe what changed (one line; :abort to cancel): ")
        if value:
            try:
                metadata_note("Using interactive release note for this build only; save it in CHANGELOG.md for repeatability")
                return licence_text(value, 4000, multiline=True)
            except ValueError as exc:
                print(f"  [WARN] {exc}")
        else:
            print("  A non-empty release note is required.")


def add_notice(manifest, name, text, applies_to=None):
    info = manifest.setdefault("licensing", {})
    docs = info.setdefault("documents", [])
    entry = {"name": name, "text": text}
    if applies_to:
        entry["appliesTo"] = applies_to
    docs.append(entry)
    try:
        licence_entries(manifest)
    except Exception:
        docs.pop()
        raise


def prompt_document(theme_dir, manifest, purpose):
    while True:
        value = ask(f"  Path to the {purpose} text file (absolute or relative to theme; :abort to cancel): ")
        if not value:
            continue
        path = Path(value.strip('"')).expanduser()
        if not path.is_absolute():
            path = theme_dir / path
        try:
            require(path.is_file() and not is_linklike(path), f"Not a regular file: {path}")
            require(path.stat().st_size <= MAX_LICENCE_BYTES, f"Document exceeds {MAX_LICENCE_BYTES // 1024} KiB")
            text = path.read_bytes().decode("utf-8", errors="strict")
            name = path.name
            require(licence_name(name), "Use a portable .md, .txt or extensionless filename")
            if purpose == "licence":
                require(name.lower().startswith(("license", "licence", "copying")),
                        "Licence file must begin LICENSE, LICENCE or COPYING")
            else:
                require(name.lower().startswith(ATTRIBUTION_PREFIXES),
                        "Attribution document must begin ATTRIBUTION, NOTICE or THIRD-PARTY")
            applies = ask("  Applies to (optional, e.g. palette or background): ")
            add_notice(manifest, name, text, applies)
            print(f"  [OK] Included {name} (original bytes preserved).")
            return
        except (OSError, ValueError) as exc:
            print(f"  [WARN] {exc}. Choose another file.")


def has_licence(manifest):
    return any(doc["name"].lower().startswith(("license", "licence", "copying"))
               for doc in manifest.get("licensing", {}).get("documents", []))


def has_attribution(manifest):
    info = manifest.get("licensing", {})
    return bool(info.get("sources")) or any(doc["name"].lower().startswith(ATTRIBUTION_PREFIXES)
                                            for doc in info.get("documents", []))


def prompt_source(manifest):
    while True:
        name = ask("  Original project/creator name: ")
        url = ask("  Original project HTTPS URL: ")
        try:
            source = {"name": licence_text(name, 200), "url": licence_url(url)}
            for key, label in [("author", "Original author"), ("licenseUrl", "Upstream licence HTTPS URL"), ("revision", "Revision/commit")]:
                value = ask(f"  {label} (optional): ")
                if value:
                    source[key] = licence_url(value) if key == "licenseUrl" else licence_text(value, 200)
            entries = manifest.setdefault("licensing", {}).setdefault("sources", [])
            entries.append(source)
            try:
                licence_entries(manifest)
            except Exception:
                entries.pop()
                raise
            return
        except (ValueError, TypeError) as exc:
            print(f"  [WARN] Invalid attribution: {exc}")


def resolve_licensing(theme_dir, manifest, args):
    strict = getattr(args, "strict_source_metadata", False)
    collect_licensing(theme_dir, manifest, False, strict=strict,
                      discard_stale=getattr(args, "discard_stale_metadata", False))
    if strict:
        require(has_licence(manifest) or (args.allow_missing_license and not args.require_license),
                "Strict source mode: add a licence file or explicitly acknowledge its absence")
        require(has_attribution(manifest) or args.allow_missing_attribution,
                "Strict source mode: add ATTRIBUTION.md or ATTRIBUTION.json, or explicitly acknowledge its absence")
        require(isinstance(manifest.get("license"), str) and bool(manifest["license"].strip()),
                "Strict source mode: add LICENSE-ID, LICENSING.json or an SPDX declaration")
        require(manifest["license"].upper() != "NOASSERTION" or args.allow_missing_license,
                "NOASSERTION requires --allow-missing-license")
        return
    if not has_licence(manifest):
        print("  [WARN] No non-empty LICENSE/LICENCE/COPYING document found.")
        if args.require_license and args.non_interactive:
            raise ValueError("--require-license: add a non-empty licence document.")
        if args.non_interactive:
            if not args.allow_missing_license:
                raise ValueError("Missing licence document. Add it or explicitly use --allow-missing-license (only if redistribution obligations permit).")
            require(not args.require_license, "--require-license prohibits missing documents")
        else:
            options = ("f", "s", "a") if args.require_license else ("f", "n", "s", "a")
            response = choice("  [F] Supply actual licence file" + (" / [N] No document (confirm rights)" if "n" in options else "") +
                              " / [S] Skip theme / [A] Stop remaining builds: ", options)
            if response == "s": raise SkipTheme("Licence missing; user skipped theme.")
            if response == "a": raise BuildCancelled("Cancelled during licence review.")
            if response == "f": prompt_document(theme_dir, manifest, "licence")
            elif choice("  Confirm you may distribute without a licence document [Y/N]: ", ("y", "n")) != "y":
                raise SkipTheme("Redistribution not confirmed.")
    declared = manifest.get("license")
    if not isinstance(declared, str) or not declared.strip() or declared.upper() == "NOASSERTION":
        if args.non_interactive:
            if not isinstance(declared, str) or not declared.strip():
                if not args.allow_missing_license:
                    raise ValueError("Missing manifest licence identifier. Set license to actual identifier or NOASSERTION.")
                manifest["license"] = "NOASSERTION"
            elif not args.allow_missing_license:
                raise ValueError("Licence is NOASSERTION; specify actual licence or explicitly acknowledge with --allow-missing-license.")
        else:
            print("  [NOTE] NOASSERTION is not a permission grant. Do not guess a licence.")
            while True:
                value = ask("  Actual licence identifier (e.g. MIT), or NOASSERTION if undeclared: ")
                if value:
                    try:
                        manifest["license"] = licence_text(value, 200)
                        break
                    except ValueError as exc:
                        print(f"  [WARN] {exc}")
    if not has_attribution(manifest):
        print("  [WARN] No upstream source links or explicit attribution/notice document found.")
        if args.non_interactive:
            if not args.allow_missing_attribution:
                raise ValueError("Missing attribution. Add licensing.sources or ATTRIBUTION.md; --allow-missing-attribution explicitly acknowledges its absence.")
        else:
            response = choice("  [U] Add upstream source / [F] Supply attribution file / [O] Confirm original work / [N] No attribution (confirm rights) / [S] Skip theme / [A] Stop remaining builds: ",
                              ("u", "f", "o", "n", "s", "a"))
            if response == "a": raise BuildCancelled("Cancelled during attribution review.")
            if response == "s": raise SkipTheme("Attribution missing; user skipped theme.")
            if response == "u": prompt_source(manifest)
            elif response == "f": prompt_document(theme_dir, manifest, "attribution")
            elif response == "o":
                author = ask("  Confirm original creator name: ")
                if not author:
                    raise SkipTheme("Original creator not confirmed.")
                add_notice(manifest, "ATTRIBUTION.md", f"Original work by {licence_text(author, 200)}.\n")
            elif choice("  Confirm no attribution is required and redistribution is permitted [Y/N]: ", ("y", "n")) != "y":
                raise SkipTheme("Attribution obligations not confirmed.")
    if args.require_license and not has_licence(manifest):
        raise ValueError("--require-license requires a non-empty licence document.")
    licence_entries(manifest)


def check_publisher_limits(manifest, publisher):
    """Reject oversized metadata against older publisher checkouts with an actionable error."""
    entries = licence_entries(manifest)
    limits = (publisher.get("MAX_LICENCE_BYTES", 16 * 1024),
              publisher.get("MAX_LICENCE_TOTAL", 32 * 1024),
              publisher.get("MAX_MANIFEST_BYTES", 64 * 1024))
    sizes = [(f"licence {name}", len(data), limits[0]) for name, data in entries.items()]
    sizes += [("combined licence documents", sum(map(len, entries.values())), limits[1]),
              ("generated manifest.json", len(json_bytes(manifest)), limits[2])]
    for label, size, limit in sizes:
        if size > limit:
            raise ValueError(f"{label}: {size:,} bytes exceeds publisher checkout limit {limit:,} bytes. "
                             "Update LibraryReader-Themes to the expanded licensing limits and use a compatible app build; do not truncate the notice.")


def build_one(theme_dir, publish_root, review_root, args, publisher, records, identities, collection=None):
    with phase("manifest / identity", theme_dir.name, theme_dir / "manifest.json"):
        manifest = read_manifest(theme_dir)
        # Validate ID/version before using them in paths or asking questions.
        require(isinstance(manifest.get("id"), str) and ID_PATTERN.fullmatch(manifest["id"]) and
                not manifest["id"].lower().startswith("libraryreader."), "Invalid or reserved theme ID")
        require(isinstance(manifest.get("version"), str) and len(manifest["version"]) <= 32 and
                VERSION_PATTERN.fullmatch(manifest["version"]), "Version must be numeric major.minor.patch")
        theme_id, version = manifest["id"], manifest["version"]
        identity = theme_id.casefold()
        require(identity not in identities, f"Duplicate theme ID in selected folders: {theme_id}")
        identities.add(identity)
        repo_root = publisher["ROOT"]
        history = read_history(repo_root / "releases" / f"{theme_id}_Releases.json", theme_id, publisher)
        release_identity = {"id": theme_id, "version": version}
        if collection is not None:
            release_identity["collection"] = collection
        relative_package = storage_path(release_identity, publisher)
        package = repo_root / relative_package
        if package.exists() or package.is_symlink() or any(r["version"] == version for r in history["releases"]):
            if args.skip_published:
                raise SkipTheme(f"{theme_id} {version} is already published (--skip-published).")
            raise ValueError(f"Version already exists in repository: {theme_id} {version}. Increment manifest version for changed contents or use --skip-published to omit it.")
        if not isinstance(manifest.get("author"), str) or not manifest["author"].strip() or manifest["author"] == "Your name":
            if args.non_interactive:
                raise ValueError("Set the actual author in manifest.json.")
            manifest["author"] = ask("  Theme author (required): ")
            require(bool(manifest["author"]), "Theme author is required")
        if theme_id == "creator.example":
            raise ValueError("Replace the starter placeholder ID creator.example with your own stable theme ID.")
    print(f"\n[THEME] {theme_dir.name}: {theme_id} {version}")
    with phase("changelog", theme_dir.name, theme_dir):
        changelog = resolve_changelog(theme_dir, manifest, args)
    with phase("licence and attribution", theme_dir.name, theme_dir):
        resolve_licensing(theme_dir, manifest, args)
        minimum = args.min_app_version
        info = manifest.get("licensing", {})
        if (info.get("documents") or info.get("sources")) and minimum is None:
            if args.non_interactive:
                raise ValueError("Licence-bearing archives require --min-app-version for the actual compatible importer.")
            minimum = ask("  Minimum compatible LibraryReader version for this release (required): ")
            require(bool(minimum), "Minimum compatible app version is required")
        minimum = minimum or DEFAULT_APP_VERSION
    with phase("manifest schema validation", theme_dir.name, theme_dir / "manifest.json"):
        validate_identity(manifest, minimum, changelog)
        check_publisher_limits(manifest, publisher)
        publisher["validate"](manifest, "theme-v1")
    with phase("background discovery", theme_dir.name, theme_dir):
        bg_files = discover_background_files(theme_dir)
        for bg in bg_files:
            safe_file(bg, theme_dir, limit=MAX_ARCHIVE_BYTES)
    with phase("package build / validation", theme_dir.name, publish_root / relative_package):
        result = build_pack(manifest, bg_files, publish_root, minimum, changelog, publisher, collection)
    with phase("review output", theme_dir.name, review_root):
        manifest_copy = review_root / "manifests" / theme_id / f"{version}.json"
        write_immutable(manifest_copy, json_bytes(manifest))
        record = export_license_sidecars(theme_dir, review_root, manifest)
        record["changelog"] = changelog
        record["minimumAppVersion"] = minimum
        record["sources"] = manifest.get("licensing", {}).get("sources", [])
        write_immutable(review_root / "changelogs" / theme_id / f"{version}.md", (changelog + "\n").encode("utf-8"))
        records.append(record)
    print(f"  [VALIDATED] {result['package'].name}")
    return result


def load_publisher(repo):
    path = repo / "scripts" / "build.py"
    if not path.is_file():
        raise ValueError(f"Missing publisher: {path}. Supply --repo pointing to LibraryReader-Themes.")
    sys.path.insert(0, str(path.parent))
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        publisher = runpy.run_path(str(path))
    finally:
        sys.dont_write_bytecode = previous
        sys.path.pop(0)
    if publisher["ROOT"].resolve() != repo.resolve():
        raise ValueError("Publisher root differs from the requested checkout")
    for required in ("release_records", "licence_entries", "check_package", "check_png", "validate"):
        require(required in publisher, "Update your LibraryReader-Themes checkout to the current licensing publisher.")
    publisher["validate"](publisher["load"](repo / "source.json"), "source-v1")
    schema = publisher["load"](repo / "schemas" / "catalog-v1.schema.json")
    pattern = schema["properties"]["themes"]["items"]["properties"]["packagePath"]["pattern"]
    require(bool(re.fullmatch(pattern, "packages/example.theme_1.0.0.lrthemepack")), "Checkout still uses legacy package paths")
    return publisher


def stage_source(publish_root, publisher):
    """Validate the *combined* repository snapshot and stage only the new releases."""
    repo = publisher["ROOT"]
    old_records = publisher["release_records"](repo)
    records = {(r["id"], r["version"]): r for r in old_records}
    new = {}
    expected = set()
    for history_path in sorted((publish_root / "releases").glob("*_Releases.json")):
        key = history_path.name.removesuffix("_Releases.json")
        staged = read_history(history_path, key, publisher)
        existing = read_history(repo / "releases" / history_path.name, key, publisher)
        require(merge_history(key, existing, staged) == staged, f"Stale staged history: {history_path.name}")
        for release in staged["releases"]:
            pair = (key, release["version"])
            if pair in records:
                require(records[pair] == release, f"Published release changed: {pair}")
                continue
            require(pair not in new, f"Duplicate staged release: {pair}")
            path = storage_path(release, publisher)
            require(not (repo / path).exists() and not (repo / path).is_symlink(), f"Already published: {path}")
            expected.add(path)
            new[pair] = release
    actual = {p.relative_to(publish_root).as_posix() for p in (publish_root / "packages").rglob("*.lrthemepack")}
    require(actual == expected, "Staged packages and new release records differ. "
            f"Missing: {sorted(expected-actual)}; unexpected: {sorted(actual-expected)}")
    require(bool(new), "No new releases to publish")
    records.update(new)
    require(len(records) <= 1024, "Combined repository exceeds 1,024 releases")
    # Match publisher's actual catalogue projection, including preview and licence metadata.
    latest = {}
    latest_manifests, all_manifests = {}, []
    seen_ids = {}
    expected_repo = set()
    for (key, version), release in sorted(records.items()):
        previous_id = seen_ids.setdefault(key.casefold(), key)
        require(previous_id == key, f"Case-insensitive theme ID collision: {previous_id} and {key}")
        relpath = storage_path(release, publisher)
        root = publish_root if (key, version) in new else repo
        package = root / relpath
        try:
            safe_file(package, root, limit=MAX_ARCHIVE_BYTES)
            data = package.read_bytes()
            manifest, count, preview = publisher["check_package"](data, release)
            publisher["validate"](release, "release-v1")
        except Exception as exc:
            failure = BuildFailure("combined repository package validation", f"{key} {version}", exc)
            failure.source = package
            raise failure from exc
        if root == repo:
            expected_repo.add(relpath)
        all_manifests.append(manifest)
        package_fields = publisher["catalog_package_fields"](release) if "catalog_package_fields" in publisher else {"packagePath": relpath}
        binary = count or ("has_fonts" in publisher and publisher["has_fonts"](manifest))
        item = dict(release, name=manifest["name"], description=manifest.get("description", ""),
                    packageSchemaVersion=1, packagePath=package_fields["packagePath"],
                    supportedHosts=publisher["HOSTS"] if binary else publisher["HOSTS"] + ["browser"], backgroundCount=count)
        item.update(package_fields)
        info = manifest.get("licensing", {})
        if info.get("documents") or info.get("sources"):
            item.update(licenseDocumentCount=len(info.get("documents", [])), licenseSourceCount=len(info.get("sources", [])))
        if preview is not None:
            item.update(previewPath=f"previews/{key}/{version}.png", previewSha256=hashlib.sha256(preview).hexdigest(), previewSizeBytes=len(preview))
        numeric = tuple(map(int, version.split(".")))
        if key not in latest or numeric > latest[key][0]:
            latest[key] = (numeric, item)
            latest_manifests[key] = manifest
    if "dependency_chain" in publisher:
        for manifest in all_manifests:
            publisher["dependency_chain"](manifest, latest_manifests)
        for key, manifest in latest_manifests.items():
            chain = publisher["dependency_chain"](manifest, latest_manifests)
            item = latest[key][1]
            item["supportedHosts"] = [host for host in item["supportedHosts"]
                                      if all(host in latest[parent][1]["supportedHosts"] for parent in chain)]
    actual_repo = {p.relative_to(repo).as_posix() for p in (repo / "packages").rglob("*.lrthemepack")}
    require(actual_repo == expected_repo, f"Repository package/history mismatch. Unexpected: {sorted(actual_repo-expected_repo)}; missing: {sorted(expected_repo-actual_repo)}")
    source = publisher["load"](repo / "source.json")
    source["sequence"] += 1
    source["generatedAt"] = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    publisher["validate"](source, "source-v1")
    catalog = dict(source, themes=sorted((entry[1] for entry in latest.values()), key=lambda entry: entry["name"].casefold()))
    publisher["validate"](catalog, "catalog-v1")
    if "collection_index" in publisher:
        publisher["collection_index"](records.values(), catalog)
    require(len(json_bytes(catalog)) <= 2*1024*1024, "Combined catalog exceeds app 2 MiB limit")
    (publish_root / "source.json").write_bytes(json_bytes(source))
    print(f"[VALIDATED] {len(new)} new release(s), {len(records)} total release(s), {len(latest)} catalog theme(s); sequence {source['sequence']}.")


def review_index(review, records):
    target = review / "licenses" / "index.json"
    payload = load_json(target) if target.exists() else {}
    require(isinstance(payload, dict), "Invalid existing review licence index")
    for item in records:
        payload.setdefault(item["id"], {})[item["version"]] = item
    target = review / "licenses" / "index.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(json_bytes(payload))


@contextmanager
def workspace_lock(workspace):
    recovery = workspace / ".themebuilder-recovery.txt"
    require(not recovery.exists() and not is_linklike(recovery),
            f"An earlier promotion needs manual recovery. Inspect {recovery} and the recorded paths before removing the marker.")
    lock = workspace / ".themebuilder.lock"
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise ValueError(f"Workspace already locked: {lock}. If no builder is running, inspect any .themebuilder-stage-* / backups before removing this lock manually.") from exc
    try:
        with os.fdopen(fd, "w") as handle:
            handle.write(str(os.getpid()) + "\n")
        yield
    finally:
        lock.unlink(missing_ok=True)


def is_linklike(path):
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def promote(workspace, stage):
    """Rename complete trees on the same volume; keep originals in a unique backup.
    Restore originals if promotion fails; the caller may clean only confirmed successful backups.
    """
    names = ("publish", "review")
    for name in names:
        dest = workspace / name
        require(not is_linklike(dest) and (not dest.exists() or dest.is_dir()), f"Unsafe output destination: {dest}")
    backup = workspace / (".themebuilder-backup-" + datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:8])
    moved, installed = [], []
    created = False
    try:
        for name in names:
            dest = workspace / name
            if dest.exists():
                if not created:
                    backup.mkdir()  # Never reuse a pre-existing backup directory.
                    created = True
                dest.rename(backup / name)
                moved.append(name)
        for name in names:
            (stage / name).rename(workspace / name)
            installed.append(name)
    except BaseException as exc:
        try:
            for name in reversed(installed):
                (workspace / name).rename(stage / name)
            for name in reversed(moved):
                (backup / name).rename(workspace / name)
        except BaseException as restore_error:
            # Retain staging and backup for manual recovery (caller sees this path).
            raise RecoveryRequired(f"Promotion failed: {exc}; automatic restoration also failed: {restore_error}. Inspect {backup} and {stage}; do not publish until recovered.") from restore_error
        if created:
            print(f"[BACKUP RETAINED] Failed promotion; originals restored. Inspect {backup}", file=sys.stderr)
        raise
    return backup if created else None


class RecoveryRequired(RuntimeError):
    pass


def checked_copy_tree(source, destination):
    """Never follow links or junctions in existing generated output."""
    require(not is_linklike(source) and (not source.exists() or source.is_dir()),
            f"Unsafe output directory: {source}")
    destination.mkdir(parents=True, exist_ok=True)
    if not source.exists():
        return
    for child in source.iterdir():
        require(not is_linklike(child), f"Unsafe link in generated output: {child}")
        target = destination / child.name
        if child.is_dir():
            checked_copy_tree(child, target)
        else:
            require(child.is_file(), f"Not a regular output file: {child}")
            shutil.copy2(child, target)


def seed_pending(previous, stage, publisher):
    """Retain pending releases; reconcile already published copies in scratch only.

    Unknown or inconsistent pending output fails closed. The user's original
    output is never deleted or changed during this process.
    """
    old = previous / "publish"
    publish, review = stage / "publish", stage / "review"
    checked_copy_tree(old, publish)
    checked_copy_tree(previous / "review", review)
    repo = publisher["ROOT"]
    known = {"source.json"}
    expected = set()
    for path in sorted((publish / "releases").glob("*_Releases.json")):
        key = path.name.removesuffix("_Releases.json")
        require(ID_PATTERN.fullmatch(key), f"Invalid staged history filename: {path.name}")
        known.add(path.relative_to(publish).as_posix())
        staged = read_history(path, key, publisher)
        existing = read_history(repo / "releases" / path.name, key, publisher)
        merged = merge_history(key, existing, staged)
        published = {r["version"]: r for r in existing["releases"]}
        pending = []
        for record in merged["releases"]:
            version = record["version"]
            relpath = storage_path(record, publisher)
            package = publish / relpath
            if version in published:
                if package.exists():
                    safe_file(package, publish, limit=MAX_ARCHIVE_BYTES)
                    publisher["check_package"](package.read_bytes(), record)
                    # Published bytes are immutable. Remove only the verified
                    # redundant staged copy, and only from temporary storage.
                    safe_file(repo / relpath, repo, limit=MAX_ARCHIVE_BYTES)
                    publisher["check_package"]((repo / relpath).read_bytes(), record)
                    package.unlink()
                    print(f"  [RECONCILE] Already published: {relpath} (staged duplicate omitted).")
                continue
            safe_file(package, publish, limit=MAX_ARCHIVE_BYTES)
            expected.add(relpath)
            pending.append(record)
        if pending:
            publisher["validate"](merged, "release-history-v1")
            path.write_bytes(json_bytes(merged))
        else:
            path.unlink()
    actual = {p.relative_to(publish).as_posix() for p in publish.rglob("*") if p.is_file()}
    unexpected = actual - known - expected
    require(not unexpected, "Unexpected files in previous publish output: " + ", ".join(sorted(unexpected)) +
            ". Move that output aside or resolve the files before retrying; no existing data was changed.")
    # source.json is generated only after the candidate and all retained pending
    # releases pass combined validation; never reuse a previous sequence.
    (publish / "source.json").unlink(missing_ok=True)
    return publish, review


def cleanup_successful_backups(workspace, backups):
    """Remove only backup paths returned by successful promotions in this run.

    Called under the workspace lock. Never sweep old/unknown backup folders,
    failed promotions, recovery stages, or the live publish/review trees.
    Cleanup is best-effort: a filesystem error must not undo a committed build.
    """
    for backup in backups:
        try:
            require(backup.parent == workspace and
                    re.fullmatch(r"\.themebuilder-backup-[0-9]{8}-[0-9]{6}-[0-9a-f]{8}", backup.name) and
                    not is_linklike(backup), f"Unsafe backup cleanup path: {backup}")
            if backup.exists():
                require(backup.is_dir(), f"Backup is not a directory: {backup}")
                shutil.rmtree(backup)
                print(f"[BACKUP CLEANUP] Removed successful transaction backup: {backup}")
        except (OSError, ValueError) as exc:
            print(f"[WARN] Could not remove successful transaction backup {backup}: {exc}. "
                  "Inspect and remove it manually when no builder is running.", file=sys.stderr)


def clean_stage(stage):
    try:
        shutil.rmtree(stage)
    except OSError as exc:
        print(f"[WARN] Could not remove temporary staging {stage}: {exc}. Inspect and remove it manually when no builder is running.", file=sys.stderr)


_SOURCE_EXCLUDED = {"publish", "review", "downloads", "tools", "scripts", "tests", "schemas", "__pycache__"}


def allowed_source_directory(path):
    return not path.name.startswith(".") and path.name.casefold() not in _SOURCE_EXCLUDED


def checked_source_directory(root, relative):
    """Resolve a relative source selection without traversing links or output."""
    relative = Path(relative)
    require(not relative.is_absolute() and not relative.drive and ".." not in relative.parts,
            "Source selection must be a relative path inside the workspace")
    current = root
    for part in relative.parts:
        current = current / part
        require(allowed_source_directory(current) and not is_linklike(current) and current.is_dir(),
                f"Unsafe or missing source directory: {current}")
    return current


def read_collection(folder):
    path = folder / "collection.json"
    if not path.exists() and not is_linklike(path):
        return None
    safe_file(path, folder, limit=16 * 1024)
    data = load_json(path)
    require(isinstance(data, dict) and type(data.get("schemaVersion")) is int and data["schemaVersion"] == 1,
            f"Collection metadata must have schemaVersion 1: {path}")
    collection = validate_collection_node({key: value for key, value in data.items() if key != "schemaVersion"})
    require(collection["id"] == folder.name, f"Collection ID must match its directory: {path}")
    return collection


def discover_theme_sources(workspace, base, theme=None, collection_id=None):
    """Discover legacy root themes and recursively walk explicitly marked collections.

    A theme folder is a leaf, even if it contains assets or other subfolders.
    Marked descendants create subcollections, up to two levels below the root.
    """
    found, collections = [], {}

    def enter(folder, inherited):
        own = read_collection(folder)
        if own is None:
            return inherited
        if inherited is None:
            result = own
        else:
            children = [*inherited.get("subcollections", []), own]
            result = dict(inherited, subcollections=children)
        path = collection_key(result)
        key = path.casefold()
        require(key not in collections or collections[key] == folder, f"Duplicate collection path: {path}")
        collections[key] = folder
        return result

    inherited = None
    for folder in reversed([base, *base.parents]):
        if folder != workspace and not folder.is_relative_to(workspace):
            continue
        inherited = enter(folder, inherited)

    def visit(folder, collection, recursive):
        manifest = folder / "manifest.json"
        if manifest.exists() or is_linklike(manifest):
            require(not (folder / "collection.json").exists() and not is_linklike(folder / "collection.json"),
                    f"A theme cannot also declare a collection: {folder}")
            safe_file(manifest, folder, limit=MAX_MANIFEST_BYTES)
            found.append((folder, collection))
            return
        for child in sorted(folder.iterdir(), key=lambda p: (p.name.casefold(), p.name)):
            if not allowed_source_directory(child) or is_linklike(child) or not child.is_dir():
                continue
            own = child / "collection.json"
            manifest = child / "manifest.json"
            if recursive or own.exists() or is_linklike(own) or manifest.exists() or is_linklike(manifest):
                child_collection = enter(child, collection)
                visit(child, child_collection, child_collection is not None)

    if theme:
        folder = checked_source_directory(base, theme)
        require(folder != base, "--theme must select a theme folder")
        collection = inherited
        for ancestor in reversed([folder, *folder.parents]):
            if ancestor != base and ancestor.is_relative_to(base):
                collection = enter(ancestor, collection)
        require((folder / "manifest.json").is_file(), f"No manifest.json in selected theme: {folder}")
        visit(folder, collection, False)
    else:
        visit(base, inherited, inherited is not None)
    if collection_id:
        key = collection_id.casefold()
        found = [(folder, collection) for folder, collection in found
                 if collection is not None and
                 (collection_key(collection).casefold() == key or
                  collection_key(collection).casefold().startswith(key + "/"))]
    return found


def run(args):
    workspace = args.workspace.resolve(strict=True)
    require(workspace.is_dir(), "Workspace must be a directory")
    repo = args.repo.resolve(strict=True)
    require(repo != workspace and not workspace.is_relative_to(repo) and not repo.is_relative_to(workspace),
            "Use separate, non-nested workspace and repository checkouts.")
    with phase("publisher setup", source=repo / "scripts" / "build.py"):
        publisher = load_publisher(repo)
        source_before = (repo / "source.json").read_bytes()
        base = checked_source_directory(workspace, args.src or ".")
        themes = discover_theme_sources(workspace, base, args.theme, args.collection)
        require(bool(themes), "No selected theme folders containing manifest.json found")
        if any(collection is not None for _, collection in themes):
            require(all(name in publisher for name in ("stored_package_path", "catalog_package_fields", "collection_index")),
                    "Update LibraryReader-Themes to the collection-aware publisher before building collections.")
        if any(collection and "subcollections" in collection for _, collection in themes):
            require("collection_nodes" in publisher,
                    "Update LibraryReader-Themes to the nested collection publisher before building subcollections.")
    print(f"[START] {len(themes)} theme(s). Each package is validated and committed independently.")
    print("[NOTE] Existing unpublished packages are retained; verified already-published copies are omitted only after a successful transaction.")
    if args.changelog is not None and len(themes)>1:
        print("[NOTE] --changelog is a fallback for selected themes without matching release notes.")
    with workspace_lock(workspace):
        results, skipped, failures = [], [], []
        identities = set()
        simulated = None
        cancelled = False
        recovery = False
        successful_backups = []
        try:
            for folder, collection in themes:
                stage = Path(tempfile.mkdtemp(prefix=".themebuilder-stage-", dir=workspace))
                retain = False
                try:
                    with phase("prepare package transaction", folder.name, stage):
                        require((repo / "source.json").read_bytes() == source_before,
                                "Repository source.json changed during this run. Retry against a stable checkout.")
                        publish, review = seed_pending(simulated or workspace, stage, publisher)
                    records = []
                    result = build_one(folder, publish, review, args, publisher, records, identities, collection)
                    if not args.no_license_index:
                        with phase("review index", folder.name, review / "licenses" / "index.json"):
                            review_index(review, records)
                    with phase("combined catalog validation", folder.name, publish):
                        stage_source(publish, publisher)
                        require((repo / "source.json").read_bytes() == source_before,
                                "Repository source.json changed during this run. Retry against a stable checkout.")
                    if args.dry_run:
                        if simulated is not None:
                            clean_stage(simulated)
                        simulated = stage
                        retain = True
                        print(f"[DRY RUN] {folder.name}: validated; no output changed.")
                    else:
                        with phase("output promotion", folder.name, workspace):
                            try:
                                backup = promote(workspace, stage)
                                if backup is not None:
                                    successful_backups.append(backup)
                                    print(f"[BACKUP] Previous output retained until end of run: {backup}")
                            except RecoveryRequired:
                                retain = True
                                raise
                        print(f"[OK] {folder.name}: {result['package'].name} staged.")
                    results.append((folder.name, result['package'].name))
                except SkipTheme as exc:
                    skipped.append((folder.name, str(exc)))
                    print(f"[SKIP] {folder.name}: {exc}")
                except (BuildCancelled, KeyboardInterrupt) as exc:
                    cancelled = True
                    if not args.dry_run:
                        retain = True
                        print(f"[RETAINED] Interrupted transaction staging: {stage}", file=sys.stderr)
                    print(f"[STOPPED] {folder.name}: {exc or 'Interrupted by user'}. Earlier successful transactions are retained.", file=sys.stderr)
                    break
                except Exception as exc:
                    failure = exc if isinstance(exc, BuildFailure) else BuildFailure("package transaction", folder.name, exc)
                    failures.append((folder.name, failure))
                    if not args.dry_run:
                        retain = True
                        print(f"[RETAINED] Failed transaction staging: {stage}", file=sys.stderr)
                    explain_failure(failure, args.debug)
                    if isinstance(failure.cause, RecoveryRequired):
                        recovery = True
                        retain = True
                        try:
                            marker = workspace / ".themebuilder-recovery.txt"
                            with marker.open("x", encoding="utf-8") as handle:
                                handle.write(str(failure.cause) + "\n")
                        except OSError as marker_error:
                            print(f"[WARN] Could not create recovery marker: {marker_error}", file=sys.stderr)
                        print("[RECOVERY REQUIRED] Stop; inspect the preserved paths before publishing.", file=sys.stderr)
                        break
                    print(f"  [UNCHANGED] {folder.name}: this transaction did not change publish/review.", file=sys.stderr)
                finally:
                    if not retain:
                        clean_stage(stage)
            print(f"\n[SUMMARY] {len(results)} {'validated (dry run)' if args.dry_run else 'staged'}, {len(skipped)} skipped, {len(failures)} failed, {len(themes)-len(results)-len(skipped)-len(failures)} not completed.")
            for name, package in results:
                print(f"  [OK] {name}: {package}")
            for name, reason in skipped:
                print(f"  [SKIP] {name}: {reason}")
            for name, failure in failures:
                print(f"  [FAILED] {name}: {failure.phase} — {short_reason(failure.cause)}")
            if results and not args.dry_run and not recovery:
                print(f"[OUTPUT] {workspace / 'publish'} — validated successful transactions only.")
                if (repo / "publisher-key.txt").exists() or (repo / "catalog-signature.txt").exists():
                    print("[SIGNING] Re-sign the updated catalog offline after copying publish/ into the checkout. Never remove signing files to bypass validation.")
                else:
                    print("[NEXT] Copy publish/ into the checkout and run python scripts/build.py before committing.")
            if cancelled:
                return 130
            return 1 if failures or not results else 0
        finally:
            if simulated is not None:
                clean_stage(simulated)
            if not args.dry_run:
                cleanup_successful_backups(workspace, successful_backups)


def short_reason(cause):
    if isinstance(cause, json.JSONDecodeError):
        value = f"Invalid JSON at line {cause.lineno}, column {cause.colno}: {cause.msg}"
    else:
        value = str(getattr(cause, "message", str(cause)))
    value = " ".join(value.split())
    return value if len(value) <= 700 else value[:697] + "..."


def explain_failure(exc, debug=False):
    cause = exc.cause if isinstance(exc, BuildFailure) else exc
    print(f"[FAILED] {exc.theme + ' — ' if isinstance(exc, BuildFailure) and exc.theme else ''}{exc.phase if isinstance(exc, BuildFailure) else 'setup'}", file=sys.stderr)
    print(f"  Time (UTC): {stamp()}", file=sys.stderr)
    if isinstance(exc, BuildFailure):
        if getattr(exc, "source", None):
            print(f"  Input/output: {exc.source}", file=sys.stderr)
        if hasattr(exc, "elapsed"):
            print(f"  Elapsed in phase: {exc.elapsed:.3f}s", file=sys.stderr)
    print(f"  Error type: {type(cause).__name__}", file=sys.stderr)
    if hasattr(cause, "absolute_path") and hasattr(cause, "message"):
        location = "/" + "/".join(str(x).replace("~", "~0").replace("/", "~1") for x in cause.absolute_path)
        print(f"  Schema path: {location}\n  Reason: {short_reason(cause)}", file=sys.stderr)
    elif isinstance(cause, json.JSONDecodeError):
        print(f"  Invalid JSON at line {cause.lineno}, column {cause.colno}: {cause.msg}", file=sys.stderr)
    else:
        print(f"  Reason: {short_reason(cause)}", file=sys.stderr)
    message = short_reason(cause).lower()
    if "version already" in message:
        fix = "Increment the theme version or explicitly use --skip-published. Never overwrite a published archive."
    elif "background" in message or "png" in message:
        fix = "Check the PNG filename, format, dimensions and final content hash in each background reference."
    elif "licen" in message or "attribution" in message:
        fix = "Check source licence files, exact text, HTTPS source URLs and minimum compatible app version."
    elif hasattr(cause, "absolute_path"):
        fix = "Correct the indicated manifest/release/catalog property against the checkout's schemas."
    else:
        fix = "Correct the reported issue and retry. Use --debug for a full traceback."
    print(f"  Fix: {fix}", file=sys.stderr)
    if not debug:
        frames = traceback.extract_tb(cause.__traceback__)
        if frames:
            frame = frames[-1]
            print(f"  Code: {frame.filename}:{frame.lineno} ({frame.name})", file=sys.stderr)
    if debug:
        traceback.print_exception(exc, file=sys.stderr)


def main(argv=None):
    parser = argparse.ArgumentParser(description="LibraryReader ThemeBuilder 2.5 — nested collection-aware, per-package validated staging.")
    parser.add_argument("--workspace", type=Path, default=Path("."))
    parser.add_argument("--repo", type=Path, required=True, help="Trusted, separate local LibraryReader-Themes checkout (read-only). Required for authoritative validation.")
    parser.add_argument("--src", help="Optional source subfolder inside workspace")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--theme", help="Build one relative theme folder, including nested paths")
    selection.add_argument("--collection", help="Build a collection and all descendants (case-insensitive slash-separated ID path)")
    parser.add_argument("--min-app-version", help="Actual compatible app version; prompted for licensed themes when absent")
    parser.add_argument("--changelog", help="Fallback release note when no matching changelog file exists")
    parser.add_argument("--strict-source-metadata", action="store_true", help="Require file-backed changelog, licence ID, documents and attribution; no legacy metadata or interactive metadata fallback")
    parser.add_argument("--discard-stale-metadata", action="store_true", help="Discard manifest-only documents with no matching source file; use only after checking redistribution obligations")
    parser.add_argument("--require-license", action="store_true", help="Require a non-empty licence document")
    parser.add_argument("--no-license-index", action="store_true")
    parser.add_argument("--non-interactive", action="store_true", help="Never prompt; fail on missing metadata unless explicitly acknowledged")
    parser.add_argument("--allow-missing-license", action="store_true", help="Non-interactive acknowledgement only; does not grant redistribution rights")
    parser.add_argument("--allow-missing-attribution", action="store_true", help="Non-interactive acknowledgement only; does not waive attribution obligations")
    parser.add_argument("--skip-published", action="store_true", help="Explicitly omit versions already in the repository")
    parser.add_argument("--dry-run", action="store_true", help="Validate packages independently without changing output")
    parser.add_argument("--debug", action="store_true", help="Print full exception tracebacks")
    parser.add_argument("--version", action="version", version="LibraryReader ThemeBuilder 2.5.1")
    args = parser.parse_args(argv)
    if args.strict_source_metadata and args.changelog is not None:
        parser.error("--strict-source-metadata cannot be combined with --changelog")
    if args.require_license and args.allow_missing_license:
        parser.error("--require-license cannot be combined with --allow-missing-license")
    try:
        return run(args)
    except KeyboardInterrupt:
        print("\n[CANCELLED] Interrupted. Earlier successful package transactions remain staged; inspect any recovery message.", file=sys.stderr)
        return 130
    except BuildCancelled as exc:
        print(f"[NOT PUBLISHED] {exc}", file=sys.stderr)
        print("Current transaction discarded; earlier successful output retained.", file=sys.stderr)
        return 1
    except Exception as exc:
        explain_failure(exc, args.debug)
        cause = exc.cause if isinstance(exc, BuildFailure) else exc
        if isinstance(cause, RecoveryRequired):
            print("[RECOVERY REQUIRED] Inspect preserved paths before running again.", file=sys.stderr)
        else:
            print("[NOT PUBLISHED] Current transaction failed; earlier successful output retained.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
