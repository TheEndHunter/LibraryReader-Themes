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



MAX_ICON_BYTES = 128 * 1024
ICON_ROLES = frozenset("""all_formats manga comic manhwa manhua webtoon light_novel audiobook magazine ebook cat_all cat_uncategorised status_not_started status_reading status_complete status_tracked status_paused status_favorites action_add status_active_read status_active_listen status_active_watch status_backlog_read status_backlog_listen status_backlog_watch status_completed_read status_completed_listen status_completed_watch status_paused_read status_paused_listen status_paused_watch status_repeating_read status_repeating_listen status_repeating_watch status_dropped_read status_dropped_listen status_dropped_watch status_caught_up_read status_caught_up_listen status_caught_up_watch status_unread_read status_skimmed_read status_archived_all player_rewind_30 player_play player_pause player_forward_30 player_speed player_sleep_timer nav_library nav_details nav_manage nav_categories nav_backup nav_history nav_settings nav_extensions nav_browse nav_downloads nav_tracking nav_sync nav_updates nav_back nav_forward""".split())
SVG_NS = "{http://www.w3.org/2000/svg}"
SVG_NUMBER = r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"
SVG_COMMANDS = "MmLlHhVvCcSsQqTtZz"


def svg_number(value):
    require(re.fullmatch(SVG_NUMBER, value) is not None, "Invalid SVG number")
    number = float(value)
    require(-128 <= number <= 128, "SVG number outside limit")
    return number


def bounded_point(x, y):
    # Conservative publisher envelope includes control points, not only the
    # evaluated curve bounds. The application geometry parser remains authoritative.
    require(-32 <= x <= 64 and -32 <= y <= 64, "Icon geometry outside publisher bounds")


def check_svg_path(path):
    require(2 <= len(path) <= 2048 and re.fullmatch(r"[MmLlHhVvCcSsQqTtZz0-9.,+\-\s]+", path),
            "Unsupported SVG path")
    pattern = re.compile(r"[MmLlHhVvCcSsQqTtZz]|" + SVG_NUMBER)
    matches = list(pattern.finditer(path))
    previous = 0
    prior = None
    for match in matches:
        gap = path[previous:match.start()]
        token = match.group()
        require(re.fullmatch(r"\s*,?\s*", gap) is not None and
                ("," not in gap or prior is not None and prior not in SVG_COMMANDS and token not in SVG_COMMANDS),
                "Invalid SVG path separator")
        previous = match.end()
        prior = token
    require(not path[previous:].strip() and matches and matches[0].group() in "Mm", "SVG path must start with move")
    tokens = [match.group() for match in matches]
    require(sum(t in SVG_COMMANDS for t in tokens) <= 128 and sum(t not in SVG_COMMANDS for t in tokens) <= 512,
            "SVG path too complex")
    i = 0
    command = None
    x = y = sx = sy = 0.0
    last_control = None
    last_command = None
    sizes = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2}
    while i < len(tokens):
        if tokens[i] in SVG_COMMANDS:
            command = tokens[i]
            i += 1
            if command.upper() == "Z":
                x, y = sx, sy
                last_control = None
                last_command = "Z"
                command = None
                continue
        require(command is not None, "Missing SVG path command")
        kind = command.upper()
        count = sizes[kind]
        require(i + count <= len(tokens) and all(t not in SVG_COMMANDS for t in tokens[i:i + count]),
                "Incomplete SVG path command")
        values = [svg_number(t) for t in tokens[i:i + count]]
        i += count
        relative = command.islower()
        def point(a, b):
            result = (a + x, b + y) if relative else (a, b)
            bounded_point(*result)
            return result
        control = None
        if kind == "H":
            end = (values[0] + x if relative else values[0], y)
        elif kind == "V":
            end = (x, values[0] + y if relative else values[0])
        else:
            points = [point(*values[j:j + 2]) for j in range(0, count, 2)]
            end = points[-1]
            if kind in ("C", "S", "Q"):
                control = points[-2]
            if kind in ("S", "T"):
                compatible = ("C", "S") if kind == "S" else ("Q", "T")
                reflected = (2*x-last_control[0], 2*y-last_control[1]) if last_command in compatible and last_control else (x, y)
                bounded_point(*reflected)
                if kind == "T":
                    control = reflected
        bounded_point(*end)
        x, y = end
        if kind == "M":
            sx, sy = end
            command = "l" if relative else "L"
        last_control, last_command = control, kind


def check_icon_svg(xml):
    import xml.etree.ElementTree as ET
    require(isinstance(xml, str) and len(xml.encode("utf-16-le")) // 2 <= 8192,
            "Icon SVG too large")
    # No DTD, entities, processing instructions or alternate namespace declarations.
    require("<!" not in xml and "<?" not in xml and "&" not in xml,
            "Unsupported SVG document content")
    try:
        namespaces = list(ET.iterparse(io.StringIO(xml), events=("start-ns",)))
        require(all(value == ("", "http://www.w3.org/2000/svg") for _, value in namespaces),
                "Unsupported SVG namespace")
        root = ET.fromstring(xml)
    except ET.ParseError as error:
        raise ValueError("Invalid SVG") from error
    paint = {"fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "stroke-dasharray"}
    def attrs(node, allowed):
        require(set(node.attrib) <= allowed and not (node.text or "").strip() and not (node.tail or "").strip(),
                "Unsupported SVG attribute or text")
        for key in ("fill", "stroke"):
            require(node.get(key, "none") in ("none", "currentColor"), "Unsupported SVG paint")
        for key in ("stroke-linecap", "stroke-linejoin"):
            require(node.get(key, "round") == "round", "Unsupported SVG stroke style")
    require(root.tag == SVG_NS + "svg" and root.get("viewBox") == "0 0 32 32",
            "Expected SVG viewBox 0 0 32 32")
    attrs(root, {"viewBox", "width", "height", "fill"})
    for dim in ("width", "height"):
        require(dim not in root.attrib or svg_number(root.get(dim)) == 32, "SVG dimensions must be 32")
    require(len(root) == 1 and root[0].tag == SVG_NS + "g", "Expected one SVG group")
    group = root[0]
    attrs(group, paint | {"class"})
    require(1 <= len(group) <= 48, "Invalid SVG part count")
    allowed = {"path": {"d"}, "circle": {"cx", "cy", "r"}, "rect": {"x", "y", "width", "height", "rx", "ry"},
               "line": {"x1", "y1", "x2", "y2"}}
    for node in group:
        kind = node.tag.removeprefix(SVG_NS)
        require(node.tag == SVG_NS + kind and kind in allowed and len(node) == 0, "Unsupported SVG element")
        attrs(node, allowed[kind] | paint)
        def inherited(key, default=None):
            return node.get(key, group.get(key, root.get(key, default)))
        require(inherited("stroke") == "currentColor" or inherited("fill") == "currentColor",
                "Icon part must use currentColor")
        require(0.5 <= svg_number(inherited("stroke-width", "1.5")) <= 4, "Invalid stroke width")
        dash = inherited("stroke-dasharray", "none")
        if dash != "none":
            values = [svg_number(t) for t in dash.split(" ") if t]
            require(len(values) <= 8 and all(0.5 <= t <= 32 for t in values), "Invalid dash lengths")
        def n(key, default="0"):
            return svg_number(node.get(key, default))
        if kind == "path":
            check_svg_path(node.get("d", ""))
        elif kind == "circle":
            x, y, radius = n("cx"), n("cy"), n("r")
            require(radius > 0, "Invalid radius")
            bounded_point(x-radius, y-radius)
            bounded_point(x+radius, y+radius)
        elif kind == "rect":
            x, y, w, h = n("x"), n("y"), n("width"), n("height")
            require(w > 0 and h > 0 and n("rx") >= 0 and n("ry", node.get("rx", "0")) >= 0,
                    "Invalid rectangle")
            bounded_point(x, y)
            bounded_point(x+w, y+h)
        else:
            bounded_point(n("x1"), n("y1"))
            bounded_point(n("x2"), n("y2"))


def check_icon_pack(data):
    require(0 < len(data) <= MAX_ICON_BYTES, "Icon pack exceeds 128 KiB")
    pack = parse(data)
    require(isinstance(pack, dict) and set(pack) == {"schemaVersion", "id", "name", "icons"}
            and type(pack["schemaVersion"]) is int and pack["schemaVersion"] == 1, "Invalid icon pack fields")
    require(isinstance(pack["id"], str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", pack["id"])
            and not pack["id"].lower().startswith("libraryreader."), "Invalid or reserved icon pack ID")
    licence_text(pack["name"], 100)
    require(isinstance(pack["icons"], dict) and 1 <= len(pack["icons"]) <= len(ICON_ROLES)
            and set(pack["icons"]) <= ICON_ROLES, "Unknown or empty icon roles")
    for xml in pack["icons"].values():
        check_icon_svg(xml)
    return pack


def parent_id(manifest):
    parent = manifest.get("parent", "libraryreader.base")
    require(parent != manifest["id"], "Theme cannot inherit itself")
    require(parent in ("libraryreader.base", "libraryreader.system") or not parent.lower().startswith("libraryreader."),
            "Unsupported reserved parent")
    return parent


def dependency_chain(manifest, latest):
    """Follow published latest parent definitions, with runtime depth bound.
    No implicit install, version pinning, or external repository dependency."""
    seen = {manifest["id"]}
    parents = []
    parent = parent_id(manifest)
    while parent not in ("libraryreader.base", "libraryreader.system"):
        require(parent not in seen, "Circular theme parent dependency")
        require(parent in latest, f"Missing published parent: {parent}")
        seen.add(parent)
        parents.append(parent)
        parent = parent_id(latest[parent])
    # System inherits Base, so it consumes one additional level.
    require(len(parents) + (2 if parent == "libraryreader.system" else 1) <= 16,
            "Theme parent dependency exceeds runtime depth")
    return parents


def check_package(data, release):
    require(len(data) == release["sizeBytes"] <= MAX_ARCHIVE, "Package size mismatch")
    require(digest(data) == release["sha256"], "Package hash mismatch")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos = archive.infolist()
        names = [info.filename for info in infos]
        require(1 <= len(names) <= 2 + MAX_BACKGROUNDS + MAX_FONTS + MAX_LICENCE_DOCUMENTS and len(set(names)) == len(names)
                and "manifest.json" in names, "Invalid ZIP entries")
        require(sum(info.file_size for info in infos) <= MAX_EXPANDED_BYTES, "Expanded package exceeds 96 MiB")
        assets, fonts, licences = {}, {}, {}
        licence_total = 0
        for info in infos:
            name = info.filename
            match = ENTRY.fullmatch(name)
            font = FONT_ENTRY.fullmatch(name)
            licence = name.startswith("licenses/") and licence_name(name[9:])
            require(name in ("manifest.json", "icons.lriconpack") or match or font or licence, f"Unsupported publisher v1 entry: {name}")
            require(not info.is_dir() and stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG)
                    and not info.external_attr & 0x10 and not info.flag_bits & 1, "Non-regular/encrypted ZIP entry")
            limit = MAX_MANIFEST_BYTES if name == "manifest.json" else MAX_ICON_BYTES if name == "icons.lriconpack" else MAX_LICENCE_BYTES if licence else MAX_FONT_BYTES if font else MAX_PNG
            require(info.file_size <= limit, "Oversized entry")
            with archive.open(info) as stream:
                content = stream.read(limit + 1)
                require(len(content) == info.file_size <= limit, "Entry length mismatch")
            if name == "manifest.json":
                manifest = parse(content)
            elif name == "icons.lriconpack":
                check_icon_pack(content)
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
        parent_id(manifest)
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
        if fonts or "icons.lriconpack" in names:
            require(bool(licences), "Font and icon packages require bundled redistribution licence documents")
        for appearance, variant in manifest.get("defaultVariants", {}).items():
            require(manifest.get("variants", {}).get(variant, {}).get("appearance") == appearance,
                    "Invalid default variant")
        preferred = manifest.get("background", {}).get("landscape")
        preview = assets.get(preferred) or next(iter(assets.values()), None)
        return manifest, len(assets), preview


def catalog_extended_package_fields(manifest, data):
    """Project opt-in fields only for already validated advanced packages.

    Ordinary base-inheriting packages retain their exact legacy catalog shape.
    """
    fields = {}
    parent = parent_id(manifest)
    if parent != "libraryreader.base":
        fields["parentId"] = parent
    fonts = {value for scope in scopes(manifest) for value in scope.get("fonts", {}).values()
             if FONT.fullmatch(value)}
    if fonts:
        fields["fontCount"] = len(fonts)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if "icons.lriconpack" in archive.namelist():
            fields["iconPackId"] = check_icon_pack(archive.read("icons.lriconpack"))["id"]
    return fields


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


def collection_link(path):
    return "libread://theme-collection/add?" + urlencode(
        {"url": PUBLIC_BASE + "index.json", "collection": path}, quote_via=quote)


def render(catalog, fingerprint=None, dependencies=None, collections=None):
    dependencies = dependencies or {}
    esc = lambda value: html.escape(str(value), quote=True)
    cards = {}
    for item in catalog["themes"]:
        image = (f'<img loading="lazy" src="{esc(item["previewPath"])}" alt="">'
                 if "previewPath" in item else '<div class="plain">Colour theme</div>')
        launch = esc(theme_link(item))
        download = esc(item.get("repositoryPath", item["packagePath"]))
        licence_link = ('<p class="meta">No bundled licence documents or source links declared.</p>'
                        if "licenseDocumentCount" not in item else
                        f'<p><a href="licenses/{esc(item["id"])}/{esc(item["version"])}/index.html">'
                        f'Licence and attribution ({item["licenseDocumentCount"]} document(s), '
                        f'{item["licenseSourceCount"]} source(s))</a></p>')
        parents = dependencies.get(item["id"], [])
        dependency_note = (f'<p class="meta">Install parent themes first (in order): {esc(", ".join(parents))}.</p>' if parents else "")
        cards[item["id"]] = f"""<article>
        <a class="theme-cover app-link" href="{launch}" data-download="{download}" aria-label="Open {esc(item["name"])} in LibraryReader">{image}</a><div class="details">
        <p class="eyebrow">Version {esc(item["version"])} · {item["backgroundCount"]} backgrounds</p>
        <h2><a class="app-link theme-name" href="{launch}" data-download="{download}">{esc(item["name"])}</a></h2><p>{esc(item["description"])}</p>
        <p class="meta">Requires LibraryReader {esc(item["minimumAppVersion"])} or compatible later build.
        Platforms: {esc(", ".join(item["supportedHosts"]))}. License: {esc(item["license"])}.</p>
        {licence_link}
        {dependency_note}
        <p>{esc(item["changelog"])}</p>
        <div class="theme-actions">
          <a class="open-app app-link" href="{launch}" data-download="{download}">Open in LibraryReader</a>
          <a class="download" href="{download}" download>Download theme · {item["sizeBytes"]/MIB:.1f} MiB</a>
          <p class="launch-status" role="status" aria-live="polite"></p>
        </div>
        </div></article>"""
    sections, grouped = [], set()
    def render_group(collection, parent=""):
        path = parent + collection["id"]
        members = [key for key in collection["themes"] if key in cards]
        children = collection.get("children", [])
        child_members = {key for child in children for key in child["themes"]}
        direct = [key for key in members if key not in child_members]
        name = esc(collection["name"])
        description = esc(collection.get("description", ""))
        download = ""
        if "bundlePath" in collection:
            download += (f'<p><a class="download" href="{esc(collection["bundlePath"])}" '
                         f'download="{esc(collection["id"])}.lrthemebundle">'
                         f'Download theme bundle · {len(members)} themes</a></p>'
                         '<p class="meta">Requires a bundle-capable LibraryReader build. Import the file and review its members.</p>')
            if collection.get("bundleRequires"):
                download += f'<p class="meta">Install external parent themes first: {esc(", ".join(collection["bundleRequires"]))}.</p>'
        elif members:
            download = '<p class="meta">Whole-collection bundle unavailable. Download individual themes or available subcollection bundles below.</p>'
        if members:
            download += (f'<p><a href="{esc(collection_link(path))}">Open collection in LibraryReader</a></p>'
                         '<p class="meta">Requires an already added and refreshed repository. Review compatible themes in the app.</p>')
        content = "".join(cards[key] for key in direct)
        child_html = "".join(render_group(child, path + "/") for child in children)
        grid = f'<div class="gallery" aria-label="{name}">{content}</div>' if content else ""
        # Slash-separated IDs are unambiguous, including IDs containing hyphens.
        return (f'<details class="collection" id="collection-{esc(path)}">'
                f'<summary>{name} <span class="meta">· {len(members)} themes</span></summary>'
                f'<p>{description}</p>{download}{child_html}{grid}</details>')
    for collection in (collections or {}).get("collections", []):
        grouped.update(collection["themes"])
        if collection["themes"]:
            sections.append(render_group(collection))
    standalone = "".join(card for key, card in cards.items() if key not in grouped)
    if standalone:
        sections.append(f'<section aria-label="Standalone themes"><h2>Standalone themes</h2><div class="gallery">{standalone}</div></section>')
    gallery = "".join(sections) or '<p class="empty">No themes have been published yet. Check back after the first packages are added.</p>'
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
<section class="collection-gallery" aria-label="Available themes">{gallery}</section>
<footer>Binary artwork requires the native app and package trust confirmation. NOASSERTION indicates no reuse license has been declared.</footer>
</main></body></html>"""


def release_package_path(root, key, version):
    return f"packages/{key}_{version}.lrthemepack"


def validate_collection_node(collection):
    """Portable single directory segment; metadata is bound to a release."""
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
    """Root metadata is compatible with v1 clients; descendants are ordered."""
    require(isinstance(collection, dict), "Invalid collection metadata")
    children = collection.get("subcollections", [])
    require(isinstance(children, list) and len(children) <= 2 and
            ("subcollections" not in collection or bool(children)), "Invalid collection depth")
    return [validate_collection_node({k: v for k, v in collection.items() if k != "subcollections"}),
            *(validate_collection_node(child) for child in children)]


def validate_collection(collection):
    collection_nodes(collection)
    return collection


def stored_package_path(release):
    """Canonical repository storage path, immutable for an existing release."""
    key, version = release["id"], release["version"]
    require(isinstance(key, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", key)
            and isinstance(version, str) and re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", version),
            "Invalid package identity")
    if "collection" not in release:
        return release_package_path(ROOT, key, version)
    directory = "/".join(node["id"] for node in collection_nodes(release["collection"]))
    path = f"packages/{directory}/{key}_{version}.lrthemepack"
    require(len(path) <= 256 and len(path.rsplit("/", 1)[1]) <= 128, "Collection package path too long")
    return path


def catalog_package_fields(release):
    """Flat v1 alias plus canonical URL and signed collection metadata."""
    public_path = release_package_path(ROOT, release["id"], release["version"])
    result = {"packagePath": public_path}
    if "collection" in release:
        result.update(repositoryPath=stored_package_path(release), collection=release["collection"])
    return result


def collection_index(releases, catalog):
    """Latest members; each ancestor includes all descendant theme IDs."""
    latest = {(item["id"], item["version"]) for item in catalog["themes"]}
    groups, case_paths = {}, {}
    for release in releases:
        if "collection" not in release:
            continue
        nodes = collection_nodes(release["collection"])
        parts = []
        for node in nodes:
            parts.append(node["id"])
            path = "/".join(parts)
            require(case_paths.setdefault(path.casefold(), path) == path, "Case-insensitive collection collision")
            if (release["id"], release["version"]) not in latest:
                continue
            group = groups.setdefault(path, {**node, "themes": []})
            require({k: v for k, v in group.items() if k != "themes"} == node,
                    f"Conflicting latest collection metadata: {path}")
            group["themes"].append(release["id"])
    roots = []
    for path, group in sorted(groups.items(), key=lambda pair: pair[0].casefold()):
        group["themes"].sort(key=str.casefold)
        parent, separator, _ = path.rpartition("/")
        if separator:
            groups[parent].setdefault("children", []).append(group)
        else:
            roots.append(group)
    return {"schemaVersion": 1, "sourceId": catalog["sourceId"], "sequence": catalog["sequence"],
            "collections": roots}


MAX_BUNDLE_MEMBERS = 128
MAX_BUNDLE_BYTES = 96 * MIB
MAX_BUNDLE_MANIFEST = 128 * 1024
MAX_BUNDLES_TOTAL = 512 * MIB


class BundleUnavailable(ValueError):
    """Valid releases may exceed bundle limits or have legacy manifests."""


def bundle_member_record(data):
    """Infer identity only; full check_package validation follows."""
    require(0 < len(data) <= MAX_ARCHIVE, "Invalid member archive size")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = [entry for entry in archive.infolist() if entry.filename == "manifest.json"]
        require(len(entries) == 1 and 0 < entries[0].file_size <= MAX_MANIFEST_BYTES,
                "Missing, duplicate or oversized member manifest")
        with archive.open(entries[0]) as stream:
            raw = stream.read(MAX_MANIFEST_BYTES + 1)
        require(len(raw) == entries[0].file_size, "Member manifest length mismatch")
        manifest = parse(raw)
    require(isinstance(manifest, dict), "Invalid member manifest")
    if "version" not in manifest:
        raise BundleUnavailable("Bundle members require explicit release versions")
    return dict(id=manifest["id"], version=manifest["version"],
                sizeBytes=len(data), sha256=digest(data))


def create_theme_bundle(name, members):
    """Preserve the v1 public helper for theme-only website collections."""
    return create_mixed_theme_bundle(name, members, ())


def create_mixed_theme_bundle(name, members, icons):
    """Build a deterministic unsigned bundle from (release, exact bytes) pairs
    and explicit standalone icon JSON bytes. V2 only when icons are present.

    All original member bytes, including licence entries, remain unchanged.
    A bundle is a convenience container, not a new catalog release or signature.
    """
    require(isinstance(name, str) and 1 <= len(name) <= 100 and name.strip()
            and not any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in name), "Invalid bundle name")
    members, icons = list(members), list(icons)
    schema = 2 if icons else 1
    if not 1 <= len(members) + len(icons) <= MAX_BUNDLE_MEMBERS:
        raise BundleUnavailable("Bundle member count exceeds limit")
    if sum(len(data) for _, data in members) + sum(map(len, icons)) > MAX_BUNDLE_BYTES:
        raise BundleUnavailable("Bundle exceeds archive size limit")
    records, payloads, ids = [], {}, set()
    expanded = 0
    for release, data in sorted(members, key=lambda pair: pair[0]["id"].casefold()):
        key, version = release["id"], release["version"]
        require(isinstance(key, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", key)
                and isinstance(version, str) and len(version) <= 64
                and re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", version),
                "Invalid bundle member identity")
        require(key.casefold() not in ids, "Duplicate bundle member identity")
        ids.add(key.casefold())
        manifest, _, _ = check_package(data, release)
        if manifest.get("version") != version:
            raise BundleUnavailable("Bundle members require explicit release versions")
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            expanded += sum(entry.file_size for entry in archive.infolist())
        if expanded > MAX_BUNDLE_BYTES:
            raise BundleUnavailable("Expanded bundle exceeds 96 MiB")
        path = f"packages/{key}_{version}.lrthemepack"
        records.append(dict(id=key, version=version, path=path,
                            sizeBytes=len(data), sha256=digest(data)))
        payloads[path] = data
    if icons:
        for record in records:
            record["kind"] = "theme"
        seen_icons = set()
        validated = [(check_icon_pack(data), data) for data in icons]
        for pack, data in sorted(validated, key=lambda pair: pair[0]["id"].casefold()):
            key = pack["id"]
            require(key.casefold() not in seen_icons, "Duplicate standalone icon identity")
            seen_icons.add(key.casefold())
            expanded += len(data)
            if expanded > MAX_BUNDLE_BYTES:
                raise BundleUnavailable("Expanded bundle exceeds 96 MiB")
            path = f"icons/{key}.lriconpack"
            records.append(dict(kind="icon", id=key, path=path, sizeBytes=len(data), sha256=digest(data)))
            payloads[path] = data
    descriptor = (json.dumps(dict(schemaVersion=schema, name=name, members=records),
                             ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if len(descriptor) > MAX_BUNDLE_MANIFEST:
        raise BundleUnavailable("Bundle manifest exceeds size limit")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED) as archive:
        for path, data in [("bundle.json", descriptor), *payloads.items()]:
            info = zipfile.ZipInfo(path)
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    if buffer.tell() > MAX_BUNDLE_BYTES:
        raise BundleUnavailable("Bundle archive exceeds 96 MiB")
    return buffer.getvalue()


def publish_theme_bundles(output, catalog, collections, dependencies=None):
    """Derived local-import files. No bundle paths are added to signed index.json."""
    items = {item["id"]: item for item in catalog["themes"]}
    dependencies = dependencies or {}
    remaining = MAX_BUNDLES_TOTAL

    def visit(group, parent=""):
        nonlocal remaining
        key = parent + group["id"]
        members = [items[theme] for theme in group["themes"]]
        size = sum(item["sizeBytes"] for item in members)
        if (1 <= len(members) <= MAX_BUNDLE_MEMBERS and
                size <= MAX_BUNDLE_BYTES and size <= remaining):
            try:
                pairs = []
                for item in members:
                    path = output / item.get("repositoryPath", item["packagePath"])
                    require(path.stat().st_size == item["sizeBytes"], "Bundle source size changed")
                    pairs.append((item, path.read_bytes()))
                data = create_theme_bundle(group["name"], pairs)
            except BundleUnavailable:
                pass  # Individual packages and eligible subcollections remain available.
            else:
                if len(data) <= remaining:
                    relative = f"collections/{key}/themes.lrthemebundle"
                    put(output / relative, data)
                    remaining -= len(data)
                    member_ids = set(group["themes"])
                    external = sorted({parent_id for item in members
                                       for parent_id in dependencies.get(item["id"], [])
                                       if parent_id not in member_ids}, key=str.casefold)
                    group.update(bundlePath=relative, bundleSizeBytes=len(data),
                                 bundleSha256=digest(data), bundleRequires=external)
        for child in group.get("children", []):
            visit(child, key + "/")

    for group in collections["collections"]:
        visit(group)


def release_records(root):
    directory = root / "releases"
    records = []
    seen, identities = set(), {}
    for path in sorted(directory.rglob("*.json")):
        require(path.is_file() and not path.is_symlink() and not directory.is_symlink(), "Linked release history")
        history = load(path, 8 * MIB)
        validate(history, "release-history-v1")
        key = history["id"]
        require(identities.setdefault(key.casefold(), key) == key, "Case-insensitive theme ID collision")
        require(path.relative_to(root).as_posix() == f"releases/{key}_Releases.json",
                "Release history path mismatch")
        for release in history["releases"]:
            validate(release, "release-v1")
            stored_package_path(release)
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
    latest_manifests, all_manifests = {}, []
    releases = release_records(ROOT)
    for release in releases:
        key, version = release["id"], release["version"]
        package_path = stored_package_path(release)
        public_path = release_package_path(ROOT, key, version)
        package = ROOT / package_path
        require(package.is_file() and not package.is_symlink() and
                not any(parent.is_symlink() for parent in package.parents if parent != ROOT and parent.is_relative_to(ROOT)) and
                package.stat().st_size <= MAX_ARCHIVE, "Missing/oversized or linked package")
        data = package.read_bytes()
        manifest, count, preview = check_package(data, release)
        expected.add(package_path)
        all_manifests.append(manifest)
        item = dict(release, name=manifest["name"], description=manifest.get("description", ""),
                    packageSchemaVersion=1, packagePath=public_path, supportedHosts=HOSTS if count or has_fonts(manifest) else HOSTS+["browser"],
                    backgroundCount=count)
        item.update(catalog_package_fields(release))
        item.update(catalog_extended_package_fields(manifest, data))
        # Flat alias preserves old catalog clients and existing deep links.
        put(output / package_path, data)
        if public_path != package_path:
            put(output / public_path, data)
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
            latest_manifests[key] = manifest
    actual = {p.relative_to(ROOT).as_posix() for p in (ROOT / "packages").rglob("*.lrthemepack")}
    require(actual == expected, "Every package must have exactly one release record")
    # Validate every retained release against the currently published parents.
    # A parent update must not strand an older downloadable child.
    for manifest in all_manifests:
        dependency_chain(manifest, latest_manifests)
    dependencies = {}
    for key, manifest in latest_manifests.items():
        chain = dependency_chain(manifest, latest_manifests)
        dependencies[key] = list(reversed(chain))
        # A child cannot advertise a host excluded by any required parent.
        item = latest[key][1]
        item["supportedHosts"] = [host for host in item["supportedHosts"]
                                  if all(host in latest[parent][1]["supportedHosts"] for parent in chain)]
    catalog = dict(source, themes=sorted((entry[1] for entry in latest.values()), key=lambda entry: entry["name"].casefold()))
    validate(catalog, "catalog-v1")
    collections = collection_index(releases, catalog)
    put(output / "index.json", (json.dumps(catalog, indent=2, ensure_ascii=False) + "\n").encode())
    publish_theme_bundles(output, catalog, collections, dependencies)
    put(output / "collections.json", (json.dumps(collections, indent=2, ensure_ascii=False) + "\n").encode())
    # External ThemeBuilder loads the validators using runpy from another folder.
    # Import site/signing helpers only for a full publication build.
    from catalog_signing import verify_and_publish
    fingerprint = verify_and_publish(ROOT, output) if verify_signatures else None
    put(output / "index.html", render(catalog, fingerprint, dependencies, collections).encode())
    shutil.copyfile(ROOT / "site/style.css", output / "style.css")
    shutil.copyfile(ROOT / "site/launch.js", output / "launch.js")
    from creator_resources import publish_creator_resources
    publish_creator_resources(ROOT, output, validate, validate_collection)
    print(f"Validated {len(releases)} releases; {len(latest)} latest themes.")


if __name__ == "__main__":
    build()
