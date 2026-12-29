# Creating themes for LibraryReader

This reference describes the current v1 public publisher format. It is intended for theme authors, community contributors and automated theme-generation tools.

[Download the starter project](theme-starter.zip) · [Browse themes](index.html) · [GitHub repository](https://github.com/TheEndHunter/LibraryReader-Themes)

## 1. Source project

Extract the starter ZIP, rename the top-level folder, edit the manifest, fill the empty licence and attribution files as appropriate, and add the changes for the current theme version to CHANGELOG.md. Do not publish placeholders. The starter inherits base colours and includes empty light and dark variant scopes: it is a blank canvas, not a finished design.

```text
ThemeStarter/
  manifest.json
  LICENSE.md
  ATTRIBUTION.md
  CHANGELOG.md
  backgrounds/
  licenses/
  notices/
  attribution/
```

The starter is a source project, not an installable theme pack. Source folders themselves are not permitted inside the installable archive. The builder copies supported licence text into manifest licensing metadata and matching licenses/ entries. Keep original source and attribution materials to satisfy redistribution obligations; do not publish an adaptation where the distribution channel cannot satisfy its licence.

## 2. Manifest

Use UTF-8 JSON, no duplicate keys, trailing commas or comments. Maximum manifest size: 64 KiB. IDs and semantic keys are case-sensitive. Only the first three fields are strictly required for a local manifest; the publishing workflow also needs release metadata.

| Field | Meaning |
| --- | --- |
| `schemaVersion` | Required integer 1. |
| `id` | Required stable unique ID, 1–80 ASCII characters; starts with a letter/digit, then letters/digits/dot/underscore/hyphen. Use e.g. creator.theme-name. Reserved libraryreader. prefix is forbidden for public themes. |
| `name` | Required display name, 1–100 characters. |
| `parent` | Public publisher requires libraryreader.base, also the default. Do not use extends. |
| `description` | Design summary, up to 4,000 characters for the catalog. |
| `author` | Adaptation author, non-empty, up to 200 characters in release metadata. |
| `version` | Stable numeric major.minor.patch, no leading zeroes, up to 32 characters for public releases. |
| `license` | Actual licence identifier or NOASSERTION, non-empty, up to 200 characters in release metadata. |
| `licensing` | Optional embedded documents and original source attribution (see section 7). |
| `colors` | Optional semantic colour map. |
| `fonts` | Optional family names. |
| `metrics` | Optional integer sizes. |
| `icons` | Optional short glyphs. |
| `accent` | Optional source: custom or system. |
| `background` | Optional content-addressed artwork. |
| `platforms` | Optional platform overrides. |
| `variants` | Optional named variants, maximum 16. |
| `defaultVariants` | Optional light/dark default variant IDs. |

Starter manifest:

```json
{
  "schemaVersion": 1,
  "id": "creator.example",
  "name": "Example Theme",
  "parent": "libraryreader.base",
  "description": "An example colour theme.",
  "author": "Your name",
  "version": "1.0.0",
  "license": "NOASSERTION",
  "defaultVariants": {
    "light": "light",
    "dark": "dark"
  },
  "variants": {
    "light": {
      "appearance": "light"
    },
    "dark": {
      "appearance": "dark"
    }
  }
}
```

Replace placeholder ID/name/author. Unknown top-level metadata may be retained but does not affect appearance; unknown semantic keys are rejected.

## 3. Colour roles

Use exactly six-digit RGB strings (`#RRGGBB`), not CSS names or alpha values. Missing roles inherit. A complete palette specifies all 18 roles per appearance.

| Key | Purpose |
| --- | --- |
| window.background | Main shell background |
| sidebar.background | Navigation background |
| surface.background | Secondary surfaces, cards, controls |
| surface.selected | Selected surfaces |
| text.primary | Primary text |
| text.secondary | Secondary text |
| accent.primary | Primary accent |
| accent.foreground | Text on accent |
| border.default | Borders |
| library.coverPlaceholder | Placeholder cover background |
| library.coverPlaceholderForeground | Placeholder cover foreground |
| library.unreadBadge | Unread badge background |
| library.unreadForeground | Unread badge foreground |
| reader.background | Reader chrome/background |
| reader.foreground | Reader foreground |
| reader.pageBackground | Reader page background |
| action.danger | Destructive action colour |
| icon.accent | Icon accent |

For example, within a manifest scope:

```json
"colors": {"window.background": "#18212C", "text.primary": "#F1F5F9"}
```

## 4. Variants and platforms

A variant ID uses the theme ID syntax. Each variant requires appearance of light or dark and can contain colors, fonts, metrics, icons, accent, background and platforms. defaultVariants.light and defaultVariants.dark must reference existing variants with the matching appearance. Without an explicit default, the first matching variant can be used. Shared values alone are also valid.

Platform keys: `desktop`, `mobile`, `browser`, `windows`, `linux`, `macos`, `android`, `ios`. Exact OS overrides beat group overrides in the same scope. A platform scope contains semantic maps, not nested variants. For example, merge this fragment into the root manifest:

```json
{
  "variants": {
    "night": {
      "appearance": "dark",
      "colors": {"window.background": "#18212C"},
      "platforms": {"mobile": {"metrics": {"library.cardWidth": 100}}}
    }
  },
  "platforms": {"desktop": {"metrics": {"sidebar.width": 220}}}
}
```

Resolution starts with built-in light/dark defaults, then each ancestor and the selected theme: shared → variant → platform group/exact OS → variant-platform group/exact OS. Independent layout, user font, reader and accessibility overrides may take precedence. An explicitly selected variant applies only to the final selected theme.

## 5. Fonts, metrics and glyphs

Font keys: `ui.default`, `ui.heading`, `ui.navigation`, `library.title`, `reader.body`. Use installed/fallback family names, 1–100 characters, using letters, numbers, spaces, underscore, period, comma or hyphen. Fonts are not automatically downloaded; public v1 forbids font binaries and local hash references.

All metrics are integers; these ranges are inclusive.

| Key | Range |
| --- | --- |
| `sidebar.width` | 120–320 |
| `cornerRadius.medium` | 0–32 |
| `spacing.unit` | 0–24 |
| `fontSize.ui` | 10–48 |
| `fontSize.heading` | 10–48 |
| `library.cardWidth` | 80–260 |
| `library.coverHeight` | 96–320 |
| `library.cardGap` | 0–24 |
| `density.percent` | 75–150 |
| `cornerRadius.section` | 0–32 |
| `icon.strokeTenths` | 5–40 (15 = 1.5) |
| `icon.formatSize` | 16–48 |

Glyph overrides accept 1–8 UTF-16 code units, no control characters. The 23 supported keys are:

`library`, `details`, `manage`, `categories`, `backup`, `history`, `settings`, `extensions`, `browse`, `downloads`, `tracking`, `sync`, `updates`, `format.all`, `format.manga`, `format.comic`, `format.manhwa`, `format.manhua`, `format.webtoon`, `format.lightnovel`, `format.audiobook`, `format.magazine`, `format.ebook`.

Built-in SVGs and independent icon packs can take precedence over glyphs. Set `"accent": {"source": "custom"}` or `"accent": {"source": "system"}` to choose the accent policy.

## 6. Artwork

Optional: up to four distinct PNGs across all scopes, at most 4 MiB and 2048 × 2048 pixels each, non-interlaced 8-bit RGB/RGBA. Only IHDR, IDAT and IEND chunks are allowed. CRC, expanded scanlines and filters are validated. Normalise before hashing.

Archive path: `backgrounds/background.<64 lowercase SHA-256 hex digits>.png`. Manifest reference: `background.<hash>` without extension. Hash the exact final PNG bytes; a builder that strips metadata changes the hash. No external URLs or unused/missing assets.

| Background role | Selection |
| --- | --- |
| asset | Default/fallback |
| landscape | Width/height ≥ 1.35 |
| portrait | Width/height ≤ 0.75 |
| square | Other positive viewport ratios |

Each role accepts a hash reference or none. Missing responsive roles fall back to asset; explicit none suppresses that role. One bitmap is shown at a time at 60% opacity. Shell navigation, cards and selected surfaces are translucent when artwork is active; text, loaded covers and reader canvases stay opaque. Artwork also affects the audiobook player, not comic, ebook or PDF pages. High contrast/hide-artwork may suppress artwork. Native title bars and some control templates remain separate.

## 7. Licensing and attribution

Preserve exact upstream copyright and licence notices for the revision used. Source files may be LICENSE.md, LICENSE.txt, LICENSE, COPYING, NOTICE or ATTRIBUTION documents. Record original project URL, licence URL, author, revision, modifications and asset-specific rights separately. A software licence does not automatically cover artwork, characters, fonts or other assets. Only distribute materials you have permission to distribute. NOASSERTION indicates no reuse licence has been declared, not permission. The starter licence and attribution files are intentionally empty; the starter changelog has a version heading but no release notes. Empty files are not evidence of licensing or attribution.

The builder discovers non-empty UTF-8 .md, .txt and extensionless licence/notice/attribution files. It preserves filenames, case and exact bytes (including line endings) in `licenses/<name>` within the package. Filenames must be portable ASCII basenames (letters, numbers, dots, underscores, hyphens), with no case-insensitive duplicates; directories are flattened. Limit: eight documents, 16 KiB each, 32 KiB total, and the entire manifest must still fit in 64 KiB. Empty starter licence is not embedded. Use separate files with unique names for different assets.

Example optional manifest metadata (the builder normally creates the documents array from source files):

```json
{
  "licensing": {
    "documents": [
      {"name": "LICENSE.md", "text": "Actual complete licence text", "appliesTo": "Palette"}
    ],
    "sources": [
      {
        "name": "Original theme",
        "url": "https://example.org/theme",
        "author": "Original author",
        "licenseUrl": "https://example.org/theme/license",
        "revision": "Upstream release or commit"
      }
    ]
  }
}
```

Each document requires name and exact text; appliesTo is optional. Each source requires name and HTTPS url, with optional author, licence URL and revision; at most eight sources. The archive must contain byte-for-byte matching UTF-8 mirrors of all declared documents and no unreferenced licence entries. Source URLs must be HTTPS DNS hosts, without credentials or non-default ports. They are never fetched automatically. The manifest text persists in the app and rollback snapshots; it is duplicated in the archive for ordinary extraction and legal distribution. The gallery generates a versioned licence page and raw text downloads from validated package data, not unverified sidecars. The application shows selectable Markdown source/plain text, with explicit source links. No HTML execution or automatic remote images.

Licence-bearing archives require a LibraryReader build containing the new importer. Set minimumAppVersion to the actual compatible release; do not upload new licence-bearing archives before that build is available. Existing older archives remain valid and are not rewritten. Use a new theme version to add notices.

## 8. Build the installable archive

The .lrthemepack is a data-only ZIP, maximum 33 MiB:

```text
creator.example_1.0.0.lrthemepack
  manifest.json
  backgrounds/background.<sha256>.png
  licenses/LICENSE.md
```

A colour-only package without notices contains only manifest.json. Licence documents are optional data-only entries, independent of artwork. Artwork entries are optional and must all be referenced. No enclosing folder, directory entries, duplicate names, symlinks, encrypted entries, arbitrary files or executable content. The public publisher permits validated licence mirrors but still forbids font binaries, icon-pack files and custom parent dependencies. Native manual imports additionally support root icons.lriconpack (128 KiB) and up to two standalone referenced TTF/OTF fonts (8 MiB each); these are outside the public format. Binary assets require explicit trust and are unsupported by the Browser host. Colour-only catalog packages advertise browser support; artwork packages advertise native hosts.

Use Settings → Appearance to import the JSON manifest, edit/attach artwork, apply and export a theme package. Do not include an active custom icon pack in a public export. Alternatively use a trusted compatible builder. For trusted colour-only source projects without licence documents, run this Python snippet in the source folder after editing (use the updated builder for licence-bearing themes):

```python
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

manifest = json.loads(Path("manifest.json").read_text(encoding="utf-8"))
filename = f"{manifest['id']}_{manifest['version']}.lrthemepack"
with ZipFile(filename, "x", compression=ZIP_DEFLATED) as archive:
    archive.write("manifest.json", "manifest.json")
```

This creates only a colour-only archive without notices, refuses an existing output, and does not replace schema validation. Use the updated builder or app export for artwork or licence documents.

### Using the expanded external ThemeBuilder (2.0)

Use a separate source workspace containing the builder script and one immediate subfolder per theme. Keep a current, trusted local checkout of LibraryReader-Themes alongside it. The builder executes that checkout's Python validation functions; do not point it at an untrusted repository. Install its requirements first.

```powershell
python -m pip install -r ../LibraryReader-Themes/requirements.txt
python build_theme_pack.py --workspace . --repo "../LibraryReader-Themes"
```

Use the expanded 2.0 builder, not an older copy. Use `--theme Nord` for one folder, `--min-app-version <compatible-version>` to declare the actual compatible app build, and `--skip-published` to omit already published versions in a bulk build. Replace the starter ID and author. If a theme contains licence or source metadata, the minimum compatible app build is required; the interactive builder asks if it is not supplied.

**Changelogs:** The builder looks for CHANGELOG.md, CHANGELOG.txt, CHANGELOG, changes.md or changes.txt in each theme folder. Use a heading such as `## [1.0.1] - 2026-12-29` and put only that version's notes below it. Older version sections are not reused. A single unversioned note file is also accepted. Missing/empty notes prompt for a release description; `--changelog "Actual release changes"` is an explicit override for all selected themes. Changelogs are release metadata, not archive entries. Prompted values are retained in the validated output/review copies, not automatically written back to source files.

**Licence and attribution prompts:** Each theme is reviewed separately. For missing licence text, supply a genuine LICENSE/LICENCE/COPYING file, confirm that distribution without an embedded document is permitted, or skip. For missing attribution, provide original project/source details, supply an ATTRIBUTION/NOTICE file, explicitly confirm original work, or confirm that no attribution is required. No licence or author is invented. `--require-license` disallows missing documents. For unattended builds, `--non-interactive` fails a theme with missing metadata unless you explicitly acknowledge the applicable omission with `--allow-missing-license` or `--allow-missing-attribution`. These flags do not grant redistribution rights. Enter `:abort` to stop remaining builds; prior successful transactions remain staged.

**Per-package transactions:** Each selected theme is built in a temporary directory, checked against the manifest/release/package validators and the combined repository catalog (including already staged, unpublished releases), then promoted to publish and review only after validation. A failed or skipped theme leaves the output as it was immediately before that theme; later themes still run. Successful earlier packages remain staged even when the final command exits nonzero. Existing pending releases are retained; verified redundant copies already published in the repository are omitted from the next successful transaction. Published versions and different bytes for an already staged version are never overwritten. Unexpected or inconsistent existing output is rejected rather than deleted. The builder keeps backups of replaced output trees in hidden .themebuilder-backup-* directories; keep them until the new output is verified, then remove old backups yourself if no recovery is needed. Do not edit/copy output during a build, and keep the repository checkout stable. Filesystem failures can require manual recovery from preserved backups and temporary directories. This is not a cross-process or crash-proof filesystem transaction.

**Diagnostics:** The summary lists staged, skipped and failed themes; validation failures identify the theme, phase, schema property or other reason and a suggested fix. `--debug` prints tracebacks, and `--dry-run` checks candidates without changing publish/review. Exit code 0 means at least one success and no failures; 1 indicates a failure or no successful theme; 130 means cancelled. Review the summary and copy only the validated publish output, not review, temporary directories or backups. The builder never pushes, signs or modifies the target checkout; sign the resulting catalog offline if required.

## 9. Publishing and updates

Use a current checkout of LibraryReader-Themes. The package path is flat; the cumulative release history is one JSON file per ID:

```text
packages/creator.example_1.0.0.lrthemepack
packages/creator.example_1.1.0.lrthemepack
releases/creator.example_Releases.json
```

Append each new version's full record to the same history; never change old archives or records. The catalog displays the highest numeric version, not the last array element.

```json
{
  "schemaVersion": 1,
  "id": "creator.example",
  "releases": [
    {
      "id": "creator.example",
      "version": "1.0.0",
      "minimumAppVersion": "0.9.3-preview.1",
      "author": "Your name",
      "license": "NOASSERTION",
      "changelog": "Initial release.",
      "sizeBytes": 1,
      "sha256": "0000000000000000000000000000000000000000000000000000000000000000"
    }
  ]
}
```

Replace the dummy size/hash with the actual exact byte count and lowercase SHA-256. Minimum app version must reflect the actual compatible build; the example is not a guarantee of flat-path compatibility. It accepts numeric SemVer with optional prerelease. Changelog is non-empty, up to 4,000 characters. Every release ID/version must match the archive and history; missing/orphan packages, duplicate versions and invalid assets are rejected. Limit: 1,024 release records across the repository and 256 latest catalog themes.

PowerShell:

```powershell
(Get-Item .\creator.example_1.0.0.lrthemepack).Length
(Get-FileHash .\creator.example_1.0.0.lrthemepack -Algorithm SHA256).Hash.ToLowerInvariant()
```

Increment source.json sequence once per catalog change; set generatedAt to the actual UTC timestamp. Do not reuse or decrease a published sequence. If the publisher has enabled signing, the repository owner must sign the exact updated catalog before the normal build (see the signing section below). Contributors do not need or receive the publisher's private key. Run from the repository root:

```sh
python -m pip install -r requirements.txt
python scripts/build.py
python -m unittest discover -s tests -p 'test_*.py'
node --test tests/launch.test.cjs
python -m http.server --directory _site 8000
```

Preview at http://localhost:8000. Submit package, updated history, source.json and necessary attribution materials for review. Do not commit _site or edit generated index.json. GitHub Actions validates and generates the website, download URLs and deep links; only main deploys.

## 10. Optional catalog signing

Signing is a repository-publisher responsibility, not part of the theme manifest or .lrthemepack. A signed catalog uses ECDSA P-256 / SHA-256, a detached DER signature (index.sig on Pages), and a base64 SPKI DER public key (publisher-key.txt). LibraryReader requires independent key verification and explicit pinning. Pinned repositories cannot silently downgrade to unsigned data.

Once packages, release histories and source.json are staged in the repository, the owner signs the exact generated index using the existing protected private key outside the checkout. OpenSSL 3.x must be available. For example in PowerShell (use the path to your existing key):

```powershell
$key = Join-Path $HOME "libraryreader-catalog-private.pem"
python -m pip install -r requirements.txt
python scripts/catalog_signing.py $key
```

Commit the resulting public publisher-key.txt and catalog-signature.txt together with the changed packages, release histories and source.json. CI rebuilds and verifies the signature and will reject stale or incomplete signing material. Never commit the private key, passphrase or generated _site files; do not delete signing material to bypass validation. First enabling signing or rotating a key requires an increased catalog sequence and independent fingerprint communication. See [SIGNING.md](https://github.com/TheEndHunter/LibraryReader-Themes/blob/main/SIGNING.md) for key setup, rotation and recovery.

If the repository is still unsigned, the ordinary validation workflow applies. A guide or website-only change does not require re-signing or a sequence increase when the exact catalog bytes are unchanged.

## 11. Acceptance checklist

- Test import, save, restart, export, removal and light/dark selection in the actual app.
- Test every named variant, desktop/mobile sizes, orientations and independent reader/layout settings.
- Aim for 4.5:1 normal text and 3:1 large text contrast; verify accent text, unread badges, covers, artwork, hover/focus/selected states.
- Test larger text, high contrast, hidden artwork and touch targets.
- Verify exact hashes, asset references, rights, attribution, package version and catalog metadata.
- Report actual testing and remaining native host limitations honestly.

Application preview limits: 32 installed user themes, 16 stored native background assets and 16 font assets; cached assets may be retained after theme removal. Mobile native asset support and iOS tooling require actual device/build checks. Catalog signing is optional; hashes establish package integrity, and a verified signature authenticates the catalog against a separately pinned publisher key. Neither proves redistribution rights or replaces package trust.

## 12. Schemas and further reference

- [Manifest schema](https://github.com/TheEndHunter/LibraryReader-Themes/blob/main/schemas/theme-v1.schema.json)
- [Release record](https://github.com/TheEndHunter/LibraryReader-Themes/blob/main/schemas/release-v1.schema.json)
- [Release history](https://github.com/TheEndHunter/LibraryReader-Themes/blob/main/schemas/release-history-v1.schema.json)
- [Catalog schema](https://github.com/TheEndHunter/LibraryReader-Themes/blob/main/schemas/catalog-v1.schema.json)
- [Publisher validator](https://github.com/TheEndHunter/LibraryReader-Themes/blob/main/scripts/build.py)
- [Catalog protocol](https://github.com/TheEndHunter/LibraryReader-Themes/blob/main/CATALOG.md)

Use the actual validator and compatible app build as the source of truth.
