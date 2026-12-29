"""Render validated notices without automatic requests or active Markdown links."""
import html
from pathlib import Path

from markdown_it import MarkdownIt


def publish_licence_page(output, manifest, release, entries):
    folder = output / "licenses" / release["id"] / release["version"]
    raw = folder / "documents"
    raw.mkdir(parents=True, exist_ok=True)
    esc = lambda value: html.escape(str(value), quote=True)
    markdown = MarkdownIt("commonmark", {"html": False, "linkify": False}).enable("table")
    markdown.disable(["image", "link", "autolink"])
    licensing = manifest["licensing"]
    sections = []
    for doc in licensing.get("documents", []):
        name = doc["name"]
        # .txt extension ensures raw notices cannot be served as HTML, even
        # when the original is extensionless. Download suggests original name.
        filename = name + ".txt"
        (raw / filename).write_bytes(entries["licenses/" + name])
        body = (markdown.render(doc["text"]) if Path(name).suffix.lower() == ".md" else
                "<pre>" + esc(doc["text"]) + "</pre>")
        scope = '<p class="meta">' + esc(doc["appliesTo"]) + '</p>' if "appliesTo" in doc else ""
        sections.append(f'<section><h2>{esc(name)}</h2>{scope}<p><a href="documents/{esc(filename)}" download="{esc(name)}">Download original text</a></p>{body}</section>')
    for source in licensing.get("sources", []):
        fields = " · ".join(esc(source[field]) for field in ("author", "revision") if field in source)
        upstream = (f'<p><a href="{esc(source["licenseUrl"])}" rel="noopener noreferrer">Upstream licence</a></p>'
                    if "licenseUrl" in source else "")
        sections.append(f'<section><h2>{esc(source["name"])}</h2><p>{fields}</p><p><a href="{esc(source["url"])}" rel="noopener noreferrer">Original source</a> · {esc(source["url"])}</p>{upstream}</section>')
    (folder / "index.html").write_text(
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>Licence and attribution</title><link rel="stylesheet" href="../../../style.css"></head>'
        '<body><main class="creator-guide"><nav><a href="../../../index.html">Theme gallery</a></nav>'
        f'<h1>{esc(manifest["name"])} — licence and attribution</h1>'
        f'<p>Version {esc(release["version"])} · Declared licence: {esc(release["license"])}</p>'
        '<p>Publisher-supplied notices; not a legal certification. Original source links open only on request.</p>'
        + "".join(sections) + '</main></body></html>', encoding="utf-8")
