"""Validate immutable LibraryReader packages and build a static Pages catalog."""
import hashlib
import html
import io
import json
import re
import shutil
import stat
import struct
import zipfile
import zlib
from pathlib import Path
from urllib.parse import quote, urlencode

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
MIB = 1024 * 1024
MAX_ARCHIVE = 96 * MIB
MAX_EXPANDED_BYTES = 96 * MIB
MAX_PNG = 64 * MIB
MAX_PNG_DIMENSION = 3840
MAX_BACKGROUNDS = 16
MAX_FONTS = 2
MAX_FONT_BYTES = 8 * MIB
FONT = re.compile(r"local\.[0-9a-f]{64}")
FONT_ENTRY = re.compile(r"fonts/(local\.[0-9a-f]{64})\.font")
HOSTS = ["windows", "linux", "macos", "android", "ios"]
PUBLIC_BASE = "https://theendhunter.github.io/LibraryReader-Themes/"
BG = re.compile(r"background\.[0-9a-f]{64}")
ENTRY = re.compile(r"backgrounds/(background\.[0-9a-f]{64})\.png")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"Duplicate JSON property: {key}")
        result[key] = value
    return result


def parse(data):
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def load(path, limit=256 * 1024):
    require(path.is_file() and not path.is_symlink(), f"Missing regular file: {path}")
    require(path.stat().st_size <= limit, f"JSON too large: {path}")
    return parse(path.read_bytes())


def validate(value, schema):
    Draft202012Validator(load(ROOT / "schemas" / f"{schema}.schema.json"),
                         format_checker=FormatChecker()).validate(value)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_png(data):
    require(len(data) <= MAX_PNG and data.startswith(b"\x89PNG\r\n\x1a\n"), "Invalid PNG")
    pos, compressed, dimensions = 8, bytearray(), None
    ended = False
    while pos < len(data):
        require(pos + 12 <= len(data), "Truncated PNG")
        size, kind = struct.unpack_from(">I4s", data, pos)
        end = pos + 12 + size
        require(end <= len(data), "Truncated PNG chunk")
        payload = data[pos+8:pos+8+size]
        require(zlib.crc32(kind + payload) == struct.unpack_from(">I", data, end-4)[0], "PNG CRC mismatch")
        if kind == b"IHDR":
            require(pos == 8 and size == 13, "Invalid IHDR")
            w, h, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", payload)
            require(0 < w <= MAX_PNG_DIMENSION and 0 < h <= MAX_PNG_DIMENSION and depth == 8 and color in (2, 6)
                    and (compression, filtering, interlace) == (0, 0, 0), "Unsupported PNG format")
            dimensions = (w, h, 4 if color == 6 else 3)
        elif kind == b"IDAT":
            require(dimensions is not None, "IDAT before IHDR")
            compressed.extend(payload)
        elif kind == b"IEND":
            require(size == 0 and end == len(data), "Invalid IEND")
            ended = True
            break
        else:
            raise ValueError(f"Publisher v1 requires plain PNG chunks: {kind!r}")
        pos = end
    require(ended and dimensions is not None and compressed, "Incomplete PNG")
    w, h, channels = dimensions
    stride = w * channels + 1
    expected = stride * h
    inflater = zlib.decompressobj()
    raw = inflater.decompress(compressed, expected + 1)
    require(len(raw) == expected and inflater.eof and not inflater.unused_data
            and not inflater.unconsumed_tail, "Invalid PNG expanded length")
    require(all(raw[i] <= 4 for i in range(0, expected, stride)), "Invalid PNG filter")
    return w, h


def scopes(manifest):
    yield manifest
    yield from manifest.get("platforms", {}).values()
    for variant in manifest.get("variants", {}).values():
        yield variant
        yield from variant.get("platforms", {}).values()


MAX_LICENCE_DOCUMENTS = 8
MAX_LICENCE_SOURCES = 8
MAX_LICENCE_BYTES = 64 * 1024
MAX_LICENCE_TOTAL = 128 * 1024
MAX_MANIFEST_BYTES = 512 * 1024
LICENCE_NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9._-]{0,98}[A-Za-z0-9])?")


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
    """Validate persistent manifest notices and return their exact UTF-8 archive mirrors."""
    info = manifest.get("licensing", {})
    require(isinstance(info, dict) and set(info) <= {"documents", "sources"}, "Invalid licensing object")
    documents, sources = info.get("documents", []), info.get("sources", [])
    require(isinstance(documents, list) and len(documents) <= MAX_LICENCE_DOCUMENTS and
            isinstance(sources, list) and len(sources) <= MAX_LICENCE_SOURCES, "Too many licence documents or sources")
    entries, names, total = {}, set(), 0
    for doc in documents:
        require(isinstance(doc, dict) and {"name", "text"} <= set(doc) <= {"name", "text", "appliesTo"},
                "Invalid licence document")
        name = licence_text(doc["name"], 100)
        require(licence_name(name) and name.casefold() not in names, "Invalid or duplicate licence filename")
        names.add(name.casefold())
        data = licence_text(doc["text"], MAX_LICENCE_BYTES, multiline=True).encode("utf-8")
        total += len(data)
        require(len(data) <= MAX_LICENCE_BYTES and total <= MAX_LICENCE_TOTAL, "Oversized licence documents")
        if "appliesTo" in doc:
            licence_text(doc["appliesTo"], 200)
        entries["licenses/" + name] = data
    for source in sources:
        require(isinstance(source, dict) and {"name", "url"} <= set(source) <=
                {"name", "url", "author", "licenseUrl", "revision"}, "Invalid attribution source")
        licence_text(source["name"], 200)
        licence_url(source["url"])
        if "licenseUrl" in source:
            licence_url(source["licenseUrl"])
        for field in ("author", "revision"):
            if field in source:
                licence_text(source[field], 200)
    return entries


def check_font(data):
    # Match LocalFontRegistry's bounded standalone sfnt table validation.
    require(12 <= len(data) <= MAX_FONT_BYTES and data[:4] in (b"\x00\x01\x00\x00", b"OTTO"),
            "Unsupported font header")
    count = struct.unpack_from(">H", data, 4)[0]
    require(1 <= count <= 128 and 12 + 16 * count <= len(data), "Invalid font directory")
    tags = set()
    for i in range(count):
        tag, _, offset, length = struct.unpack_from(">4sIII", data, 12 + 16 * i)
        require(tag not in tags and offset >= 12 + 16 * count and offset + length <= len(data),
                "Invalid font table bounds")
        tags.add(tag)


def has_fonts(manifest):
    return any(FONT.fullmatch(value) for scope in scopes(manifest)
               for value in scope.get("fonts", {}).values())


def check_package(data, release):
    require(len(data) == release["sizeBytes"] <= MAX_ARCHIVE, "Package size mismatch")
    require(digest(data) == release["sha256"], "Package hash mismatch")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos = archive.infolist()
        names = [info.filename for info in infos]
        require(1 <= len(names) <= 1 + MAX_BACKGROUNDS + MAX_FONTS + MAX_LICENCE_DOCUMENTS and len(set(names)) == len(names)
                and "manifest.json" in names, "Invalid ZIP entries")
        require(sum(info.file_size for info in infos) <= MAX_EXPANDED_BYTES, "Expanded package exceeds 96 MiB")
        assets, fonts, licences = {}, {}, {}
        licence_total = 0
        for info in infos:
            name = info.filename
            match = ENTRY.fullmatch(name)
            font = FONT_ENTRY.fullmatch(name)
            licence = name.startswith("licenses/") and licence_name(name[9:])
            require(name == "manifest.json" or match or font or licence, f"Unsupported publisher v1 entry: {name}")
            require(not info.is_dir() and stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG)
                    and not info.external_attr & 0x10 and not info.flag_bits & 1, "Non-regular/encrypted ZIP entry")
            limit = MAX_MANIFEST_BYTES if name == "manifest.json" else MAX_LICENCE_BYTES if licence else MAX_FONT_BYTES if font else MAX_PNG
            require(info.file_size <= limit, "Oversized entry")
            with archive.open(info) as stream:
                content = stream.read(limit + 1)
                require(len(content) == info.file_size <= limit, "Entry length mismatch")
            if name == "manifest.json":
                manifest = parse(content)
            elif licence:
                licence_total += len(content)
                require(len(licences) < MAX_LICENCE_DOCUMENTS and licence_total <= MAX_LICENCE_TOTAL,
                        "Too many licence documents")
                licences[name] = content
            elif font:
                require("local." + digest(content) == font[1], "Font hash mismatch")
                check_font(content)
                fonts[font[1]] = content
            else:
                require("background." + digest(content) == match[1], "Asset hash mismatch")
                check_png(content)
                assets[match[1]] = content
        validate(manifest, "theme-v1")
        require(licences == licence_entries(manifest), "Missing, unreferenced or altered licence document")
        require(len(assets) <= MAX_BACKGROUNDS, "Too many backgrounds")
        require(manifest["id"] == release["id"], "Manifest ID mismatch")
        require(not manifest["id"].lower().startswith("libraryreader."), "Reserved theme ID")
        require(manifest.get("parent", "libraryreader.base") == "libraryreader.base",
                "Publisher v1 requires a base-theme parent")
        require("version" not in manifest or manifest["version"] == release["version"], "Manifest version mismatch")
        refs, font_refs = set(), set()
        for scope in scopes(manifest):
            for value in scope.get("background", {}).values():
                if value != "none":
                    require(BG.fullmatch(value), "Invalid background reference")
                    refs.add(value)
            for value in scope.get("fonts", {}).values():
                if value.startswith("local."):
                    require(FONT.fullmatch(value), "Invalid font reference")
                    font_refs.add(value)
        require(refs == set(assets), "Missing or unreferenced artwork")
        require(len(fonts) <= MAX_FONTS and font_refs == set(fonts), "Missing, excess or unreferenced fonts")
        if fonts:
            require(bool(licences), "Font packages require bundled redistribution licence documents")
        for appearance, variant in manifest.get("defaultVariants", {}).items():
            require(manifest.get("variants", {}).get(variant, {}).get("appearance") == appearance,
                    "Invalid default variant")
        preferred = manifest.get("background", {}).get("landscape")
        preview = assets.get(preferred) or next(iter(assets.values()), None)
        return manifest, len(assets), preview


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def theme_link(item):
    # Called only after catalog validation. Use the immutable package URL, not
    # the current browser location (which could be a local development server).
    params = {"url": PUBLIC_BASE + item["packagePath"], "sha256": item["sha256"], "size": str(item["sizeBytes"])}
    return "libread://theme/add?" + urlencode(params, quote_via=quote)


def repository_link():
    return "libread://theme-repo/add?" + urlencode({"url": PUBLIC_BASE + "index.json"}, quote_via=quote)


def render(catalog, fingerprint=None):
    esc = lambda value: html.escape(str(value), quote=True)
    cards = []
    for item in catalog["themes"]:
        image = (f'<img loading="lazy" src="{esc(item["previewPath"])}" alt="">'
                 if "previewPath" in item else '<div class="plain">Colour theme</div>')
        launch = esc(theme_link(item))
        download = esc(item["packagePath"])
        licence_link = ('<p class="meta">No bundled licence documents or source links declared.</p>'
                        if "licenseDocumentCount" not in item else
                        f'<p><a href="licenses/{esc(item["id"])}/{esc(item["version"])}/index.html">'
                        f'Licence and attribution ({item["licenseDocumentCount"]} document(s), '
                        f'{item["licenseSourceCount"]} source(s))</a></p>')
        cards.append(f"""<article>
        <a class="theme-cover app-link" href="{launch}" data-download="{download}" aria-label="Open {esc(item["name"])} in LibraryReader">{image}</a><div class="details">
        <p class="eyebrow">Version {esc(item["version"])} · {item["backgroundCount"]} backgrounds</p>
        <h2><a class="app-link theme-name" href="{launch}" data-download="{download}">{esc(item["name"])}</a></h2><p>{esc(item["description"])}</p>
        <p class="meta">Requires LibraryReader {esc(item["minimumAppVersion"])} or compatible later build.
        Platforms: {esc(", ".join(item["supportedHosts"]))}. License: {esc(item["license"])}.</p>
        {licence_link}
        <p>{esc(item["changelog"])}</p>
        <div class="theme-actions">
          <a class="open-app app-link" href="{launch}" data-download="{download}">Open in LibraryReader</a>
          <a class="download" href="{download}" download>Download theme · {item["sizeBytes"]/MIB:.1f} MiB</a>
          <p class="launch-status" role="status" aria-live="polite"></p>
        </div>
        </div></article>""")
    gallery = "".join(cards) or '<p class="empty">No themes have been published yet. Check back after the first packages are added.</p>'
    signing = (f'<p>Signed catalog · SHA-256 key fingerprint: <code>{esc(fingerprint)}</code>. '
               '<a href="publisher-key.txt">Public key</a>. Verify it independently before pinning.</p>'
               if fingerprint else '<p>Unsigned catalog. Explicit repository trust is still required.</p>')
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>LibraryReader Themes</title>
<link rel="stylesheet" href="style.css"><script src="launch.js" defer></script></head><body><main>
<header><p class="eyebrow">LIBRARYREADER / APPEARANCE</p><h1>Make reading your own.</h1>
<p>Discover theme packages for LibraryReader. Open a theme in the installed app, or download a package and import it in Settings → Appearance → Import theme.</p>
<div class="repo-panel">
  <h2>Theme repository</h2>
  <p>Add the catalog in a LibraryReader build that supports theme sources. Earlier builds may only show a review prompt.</p>
  <div class="repo-actions"><a class="open-app" href="{esc(repository_link())}">Add repository to LibraryReader</a>
  <button type="button" id="copy-catalog" hidden>Copy catalog URL</button>
  <a href="index.json">View catalog JSON</a></div>
  <label for="catalog-url">Repository URL</label>
  <input id="catalog-url" type="url" readonly value="{esc(PUBLIC_BASE + "index.json")}" spellcheck="false">
  <p id="copy-status" role="status" aria-live="polite"></p>
  {signing}
</div>
<nav><a href="theme-creation.html">Create a theme</a><a href="theme-starter.zip" download>Download starter project</a><a href="https://github.com/TheEndHunter/LibraryReader-Themes">GitHub repository</a><a href="https://github.com/TheEndHunter/LibraryReader">Get LibraryReader</a></nav>
<p class="hint">Opening a theme requires a registered libread:// handler. If the app does not open, the site can attempt a download; the Download theme link is always available. Your browser may ask for permission to launch the app.</p>
</header>
<section class="gallery" aria-label="Available themes">{gallery}</section>
<footer>Binary artwork requires the native app and package trust confirmation. NOASSERTION indicates no reuse license has been declared.</footer>
</main></body></html>"""


def release_package_path(root, key, version):
    return f"packages/{key}_{version}.lrthemepack"


def release_records(root):
    directory = root / "releases"
    records = []
    seen = set()
    for path in sorted(directory.rglob("*.json")):
        history = load(path, 8 * MIB)
        validate(history, "release-history-v1")
        key = history["id"]
        require(path.relative_to(root).as_posix() == f"releases/{key}_Releases.json",
                "Release history path mismatch")
        for release in history["releases"]:
            validate(release, "release-v1")
            require(release["id"] == key, "Release history ID mismatch")
            pair = (key, release["version"])
            require(pair not in seen, f"Duplicate release: {pair}")
            seen.add(pair)
            records.append(release)
            require(len(records) <= 1024, "Too many releases")
    return records


def build(verify_signatures=True):
    source = load(ROOT / "source.json")
    validate(source, "source-v1")
    output = ROOT / "_site"
    if output.exists():
        shutil.rmtree(output)
    output.mkdir()
    latest, expected = {}, set()
    releases = release_records(ROOT)
    for release in releases:
        key, version = release["id"], release["version"]
        package_path = release_package_path(ROOT, key, version)
        package = ROOT / package_path
        require(package.is_file() and not package.is_symlink() and package.stat().st_size <= MAX_ARCHIVE, "Missing/oversized package")
        data = package.read_bytes()
        manifest, count, preview = check_package(data, release)
        expected.add(package_path)
        item = dict(release, name=manifest["name"], description=manifest.get("description", ""),
                    packageSchemaVersion=1, packagePath=package_path, supportedHosts=HOSTS if count or has_fonts(manifest) else HOSTS+["browser"],
                    backgroundCount=count)
        put(output / package_path, data)
        licensing = manifest.get("licensing", {})
        if licensing.get("documents") or licensing.get("sources"):
            from licence_pages import publish_licence_page
            item.update(licenseDocumentCount=len(licensing.get("documents", [])),
                        licenseSourceCount=len(licensing.get("sources", [])))
            publish_licence_page(output, manifest, release, licence_entries(manifest))
        if preview is not None:
            preview_path = f"previews/{key}/{version}.png"
            put(output / preview_path, preview)
            item.update(previewPath=preview_path, previewSha256=digest(preview), previewSizeBytes=len(preview))
        numeric = tuple(map(int, version.split(".")))
        if key not in latest or numeric > latest[key][0]:
            latest[key] = (numeric, item)
    actual = {p.relative_to(ROOT).as_posix() for p in (ROOT / "packages").rglob("*.lrthemepack")}
    require(actual == expected, "Every package must have exactly one release record")
    catalog = dict(source, themes=sorted((entry[1] for entry in latest.values()), key=lambda entry: entry["name"].casefold()))
    validate(catalog, "catalog-v1")
    put(output / "index.json", (json.dumps(catalog, indent=2, ensure_ascii=False) + "\n").encode())
    # External ThemeBuilder loads the validators using runpy from another folder.
    # Import site/signing helpers only for a full publication build.
    from catalog_signing import verify_and_publish
    fingerprint = verify_and_publish(ROOT, output) if verify_signatures else None
    put(output / "index.html", render(catalog, fingerprint).encode())
    shutil.copyfile(ROOT / "site/style.css", output / "style.css")
    shutil.copyfile(ROOT / "site/launch.js", output / "launch.js")
    from creator_resources import publish_creator_resources
    publish_creator_resources(ROOT, output, validate)
    print(f"Validated {len(releases)} releases; {len(latest)} latest themes.")


if __name__ == "__main__":
    build()
