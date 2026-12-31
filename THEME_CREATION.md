# Creating themes for LibraryReader

[Documentation home](README.md) · [Using themes](USING_THEMES.md) · [Runtime package format](THEME_PACKAGES.md)

This reference describes the current v1 public publisher format. It is intended for theme authors, community contributors and automated theme-generation tools.

[Download the starter project](https://theendhunter.github.io/LibraryReader-Themes/theme-starter.zip) · [Browse themes](https://theendhunter.github.io/LibraryReader-Themes/) · [GitHub repository](https://github.com/TheEndHunter/LibraryReader-Themes)

## 1. Source project

Extract the starter ZIP and choose ThemeStarter (standalone) or CollectionStarter (two direct examples and one nested series example). Copy only the template you intend to complete into a separate source workspace beside the included build_theme_pack.py (at the ZIP root). Rename the source folder, edit each manifest, fill the empty licence and attribution files, declare the actual licence identifier in LICENSING.json, and add the changes for the current theme version to CHANGELOG.md. Use the included ThemeBuilder 2.5.1 or a newer compatible builder with the corresponding collection-aware publisher. Do not publish placeholders. The starter inherits base colours and includes empty light and dark variant scopes: it is a blank canvas, not a finished design.

```text
ThemeStarter/
  manifest.json
  LICENSE
  ATTRIBUTION.md
  LICENSING.json
  CHANGELOG.md
  README.md
  backgrounds/
  licenses/
  notices/
  attribution/
```

The starter is a source project, not an installable theme pack. Source folders themselves are not permitted inside the installable archive. The builder generates package licensing metadata from source files, including matching licenses/ entries. Do not edit the generated manifest or duplicate documentation in the source manifest. Keep original source and attribution materials to satisfy redistribution obligations; do not publish an adaptation where the distribution channel cannot satisfy its licence.

### 1.1 Set up a collection

Collections organise independently installable themes; they are not inherited palettes, shared asset stores or bundle archives. A collection folder contains a small marker and ordinary theme folders:

```text
Workspace/
  build_theme_pack.py
  Nord/
    manifest.json
    ...
  Doki/
    collection.json
    Franxx/
      collection.json
      ZeroTwo/
        manifest.json
        LICENSE
        LICENSING.json
        ATTRIBUTION.md
        CHANGELOG.md
    ReZero/
      collection.json
      Rem/
        manifest.json
        ...
```

The starter ZIP contains CollectionStarter/collection.json, a collection README, two direct source skeletons (ExampleTheme and SecondTheme), and SeriesStarter/ExampleCharacter with a series marker. Rename CollectionStarter to the collection ID you want, then edit collection.json:

```json
{
  "schemaVersion": 1,
  "id": "Doki",
  "name": "Doki Theme Collection",
  "description": "Character colour palettes"
}
```

The ID must exactly match the folder name and consist of 1–64 ASCII letters, digits, underscores or hyphens, starting with a letter or digit. Reserved Windows device names, dots, slashes and traversal are invalid. Name is required (1–100 characters); description is optional (up to 1,000 characters). Full collection paths are case-insensitively unique; the same child ID may occur under different roots. A collection root cannot contain a theme manifest. Mark a show folder with its own collection.json to create a subcollection; ordinary unmarked grouping folders remain allowed. The builder stops when it finds a theme manifest, and skips hidden, linked, tooling and generated-output folders.

Each member keeps its own globally unique theme ID, version, parent, colours, licence and changelog. Duplicate IDs are not allowed across standalone themes and collections. A theme may provide only light or only dark variants; declare defaults only for the appearances present. No collection-level colour inheritance or shared asset dependencies are introduced. Do not invent missing variants or assume a collection licence covers all members.

From the workspace, after installing the trusted publisher's requirements:

```powershell
# All members of one collection
python build_theme_pack.py --workspace . --repo "../LibraryReader-Themes" --collection Doki --min-app-version YOUR_COMPATIBLE_VERSION --strict-source-metadata --non-interactive --dry-run

# Equivalent source selection
python build_theme_pack.py --workspace . --repo "../LibraryReader-Themes" --src Doki --min-app-version YOUR_COMPATIBLE_VERSION --strict-source-metadata --non-interactive --dry-run

# One nested theme
python build_theme_pack.py --workspace . --repo "../LibraryReader-Themes" --theme Doki/Franxx/ZeroTwo --min-app-version YOUR_COMPATIBLE_VERSION --strict-source-metadata --non-interactive --dry-run
```

Replace YOUR_COMPATIBLE_VERSION with the actual minimum importer version. Omit selection options to build root-level themes and every declared collection. Use --skip-published to skip immutable released versions. After a successful dry run, remove --dry-run, inspect publish/ and review/, then copy publish/ into the separate publisher checkout. Never copy the source directories or the collection marker to the package archive. See section 9 for publication and signing.

## 2. Manifest

Use UTF-8 JSON, no duplicate keys, trailing commas or comments. Maximum manifest size: 512 KiB. IDs and semantic keys are case-sensitive. Only the first three fields are strictly required for a local manifest; the publishing workflow also needs release metadata.

| Field | Meaning |
| --- | --- |
| `schemaVersion` | Required integer 1. |
| `id` | Required stable unique ID, 1–80 ASCII characters; starts with a letter/digit, then letters/digits/dot/underscore/hyphen. Use e.g. creator.theme-name. Reserved libraryreader. prefix is forbidden for public themes. |
| `name` | Required display name, 1–100 characters. |
| `parent` | Use libraryreader.base (default), libraryreader.system, or a published custom theme ID. Install parents first. Do not use extends. |
| `description` | Design summary, up to 4,000 characters for the catalog. |
| `author` | Adaptation author, non-empty, up to 200 characters in release metadata. |
| `version` | Stable numeric major.minor.patch, no leading zeroes, up to 32 characters for public releases. |
| `license` | Generated package/release identifier, non-empty, up to 200 characters. Declare it in a source sidecar or explicit SPDX declaration; omit from the starter source manifest. |
| `licensing` | Generated package metadata containing documents and original source attribution (see section 7). Omit from the starter source manifest. |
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

Optional: up to 16 distinct, content-addressed PNGs shared across all scopes, at most 64 MiB and 3840 × 3840 pixels each, non-interlaced 8-bit RGB/RGBA. Supported examples include 2160 × 2160, 3840 × 2160, 2160 × 3840 and 3840 × 3840; smaller/intermediate resolutions are also valid. The package grows with unique assets, not with the number of references or variants. Only IHDR, IDAT and IEND chunks are allowed. CRC, expanded scanlines and filters are validated. Normalise before hashing.

Archive path: `backgrounds/background.<64 lowercase SHA-256 hex digits>.png`. Manifest reference: `background.<hash>` without extension. Hash the exact final PNG bytes; a builder that strips metadata changes the hash. No external URLs or unused/missing assets.

| Background role | Selection |
| --- | --- |
| asset | Default/fallback |
| landscape | Width/height ≥ 1.35 |
| portrait | Width/height ≤ 0.75 |
| square | Other positive viewport ratios |

Each role accepts a hash reference or none. Missing responsive roles fall back to asset; explicit none suppresses that role. One bitmap is shown at a time at 60% opacity. Shell navigation, cards and selected surfaces are translucent when artwork is active; text, loaded covers and reader canvases stay opaque. Artwork also affects the audiobook player, not comic, ebook or PDF pages. High contrast/hide-artwork may suppress artwork. Native title bars and some control templates remain separate.

## 7. Licensing and attribution

Preserve exact upstream copyright and licence notices for the revision used. Record original project URL, licence URL, author, revision, modifications and asset-specific rights. A software licence does not automatically cover artwork, characters, fonts or other assets. Only distribute materials you have permission to distribute. NOASSERTION indicates no declared reuse licence, not permission. The starter's empty LICENSE and ATTRIBUTION.md, placeholder NOASSERTION in LICENSING.json and blank versioned changelog must be completed before building. Empty candidate documents are errors in ThemeBuilder 2.1; fill them or remove unused placeholders (strict mode still requires actual licensing and attribution evidence).

Use source files as the single source of truth:

| File | Purpose |
| --- | --- |
| LICENSE, LICENCE, COPYING (also .md or .txt) | Actual complete licence text; extensionless names are supported. |
| ATTRIBUTION.md, ATTRIBUTION, NOTICE, COPYRIGHT, CREDITS, THIRD-PARTY | Actual credits, notices, and modifications. |
| LICENSING.json | Actual licence identifier, optional document scopes, optional structured source links. |
| ATTRIBUTION.json or SOURCES.json | Alternative location for structured source links; array or object with a sources array. |
| LICENSE-ID, LICENCE-ID, their .txt forms, LICENSE.spdx or LICENCE.spdx | Alternative single identifier declaration. |

For example, replace the illustrative values below with actual facts in LICENSING.json:

```json
{
  "license": "MIT",
  "documents": [
    {"name": "LICENSE", "appliesTo": "Palette"}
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
```

All sidecar fields are optional individually. Each document annotation must name an existing unique file and include appliesTo; never paste text into this sidecar. For original work, use actual attribution text and an empty sources array if no upstream sources exist. Each structured source requires name and HTTPS url, with optional author, licenseUrl and revision; at most eight sources. Explicit SPDX declarations in primary licence files can also identify the licence. Conflicting declarations from actual files fail rather than guessing.

The builder discovers UTF-8 text documents case-insensitively, including extensionless names and recognised nested licence/notice/attribution directories. It preserves exact bytes, including line endings, in licenses/<name> within the package. Portable ASCII basenames must be unique (letters, digits, dots, underscores, hyphens); directories are flattened. Case-insensitive aliases with or without .md/.txt deduplicate only when identical; conflicting files fail with both paths. Limit: eight documents, 64 KiB UTF-8 each, 128 KiB total; the generated manifest must still fit in 512 KiB. These expanded limits require ThemeBuilder 2.3+ and a LibraryReader app build implementing the same limits; older importers still reject packages exceeding their original 16/32/64 KiB limits. Set minimumAppVersion to the actual compatible build, not an older preview. Keep legal notices intact.

**Migration and precedence:** Actual files replace stale embedded manifest copies even if the manifest has a newer modification timestamp (timestamps are unreliable across checkouts). Manifest-only notices fail rather than disappear; restore their files or use --discard-stale-metadata only after confirming the notices are no longer required. Legacy structured identifiers, source links and scope information can be retained when no file-backed declaration exists; migrate them into the sidecars, then use --strict-source-metadata to prevent fallback. Explicit empty sidecar arrays replace stale structured values after review. The builder does not rewrite source files. Changelog comes from the matching version in the changelog file, not the source manifest.

**Package format is unchanged:** The generated manifest contains licensing.documents (name, exact text, optional appliesTo) and licensing.sources; the archive contains byte-for-byte matching UTF-8 mirrors and no unreferenced entries. Sidecar JSON and changelog files are not independent archive entries. Source URLs must be HTTPS DNS hosts without credentials or non-default ports; they are never fetched automatically. The gallery generates versioned licence pages and raw downloads from validated package data, not unverified sidecars. The app retains the embedded text for display and rollback. No HTML execution or automatic remote images.

Licence-bearing archives require a LibraryReader build containing the licensing-aware importer. Set minimumAppVersion to the actual compatible release; do not upload before that build is available. Existing packages remain immutable. Use a new version to add or change notices.

## 8. Build the installable archive

All entries share the aggregate byte budget; a package cannot contain sixteen maximum-sized PNGs. Keep artwork appropriately optimised without resizing or truncating legal notices. Older clients reject catalog entries beyond their original size/count bounds, even if minimumAppVersion is higher; do not add expanded entries to the existing public catalog until the updated client is available and a legacy catalog migration/compatibility plan is in place.

The .lrthemepack is a data-only ZIP, maximum 96 MiB archive and 96 MiB combined expanded ZIP entries:

```text
creator.example_1.0.0.lrthemepack
  manifest.json
  backgrounds/background.<sha256>.png
  licenses/LICENSE.md
```

A colour-only package without notices contains only manifest.json. Licence documents are optional data-only entries, independent of artwork. Artwork entries are optional and must all be referenced. No enclosing folder, directory entries, duplicate names, symlinks, encrypted entries, arbitrary files or executable content. The public publisher permits validated licence mirrors, root icons.lriconpack (128 KiB) and up to two standalone referenced TTF/OTF fonts (8 MiB each). Font and icon packages require bundled redistribution licence documents. Binary assets require explicit trust; browser binary catalog declarations remain conservative pending acceptance. Colour-only catalog packages advertise browser support; artwork packages advertise native hosts.

Use Settings → Appearance to import the JSON manifest, edit/attach artwork, apply and export a theme package. Include a custom icon pack only if it passes the publisher's restricted SVG validator and its redistribution notices are included. Alternatively use the trusted external builder below. Do not ZIP the source folder directly: its file-first manifest is not the complete publication manifest, and source documentation must be reconciled and validated first.

### Using the external ThemeBuilder (2.5+ for nested collections)

Use a separate source workspace containing the builder script and one immediate subfolder per theme. Keep a current, trusted local checkout of LibraryReader-Themes alongside it. The builder executes that checkout's Python validation functions; do not point it at an untrusted repository. Install its requirements first.

```powershell
python -m pip install -r ../LibraryReader-Themes/requirements.txt
python build_theme_pack.py --version
python build_theme_pack.py --help
python build_theme_pack.py --workspace . --repo "../LibraryReader-Themes" --min-app-version YOUR_COMPATIBLE_VERSION --strict-source-metadata --non-interactive --dry-run --debug
```

Replace YOUR_COMPATIBLE_VERSION with the actual compatible importer release. Remove --dry-run only after reviewing a successful validation. Use the included build_theme_pack.py (2.5.1) or a newer compatible executable, not the regression suite. If help displays unittest options, you have the wrong file. Keep the optional regression script named test_theme_pack_builder.py beside it and run it separately with `python -m unittest -v test_theme_pack_builder`. The source ZIP includes the builder executable once at its root; the optional regression suite is available separately in ThemeBuilder. Use `--theme Nord` for one folder, `--min-app-version <compatible-version>` to declare the actual compatible app build, and `--skip-published` to omit already published versions in a bulk build. Replace the starter ID and author. If a theme contains licence or source metadata, the minimum compatible app build is required; the interactive builder asks if it is not supplied.

**Changelogs:** Use CHANGELOG.md, CHANGELOG.txt, CHANGELOG or CHANGES (including supported HISTORY aliases). Use a heading such as `## [1.0.1] - 2026-12-29` and put that version's notes below it. Older version sections are not reused. A single unversioned note file is also accepted. Source file notes win over stale manifest metadata and --changelog is only a fallback; strict mode requires a matching file and cannot be combined with --changelog. Changelogs are release metadata, not archive entries. Prompted values are retained in validated output/review copies, not automatically written back to source files.

**Licence and attribution prompts:** Outside strict mode, each theme is reviewed separately. Strict mode requires actual file-backed licence identifier, licence and attribution evidence, and changelog; it does not use interactive metadata fallback. For missing licence text, supply a genuine LICENSE/LICENCE/COPYING file, confirm that distribution without an embedded document is permitted, or skip. For missing attribution, provide original project/source details, supply an ATTRIBUTION/NOTICE file, explicitly confirm original work, or confirm that no attribution is required. No licence or author is invented. `--require-license` disallows missing documents. For unattended builds, `--non-interactive` fails a theme with missing metadata unless you explicitly acknowledge the applicable omission with `--allow-missing-license` or `--allow-missing-attribution`. These flags do not grant redistribution rights. Enter `:abort` to stop remaining builds; prior successful transactions remain staged.

**Per-package transactions:** Each selected theme is built in a temporary directory, checked against the manifest/release/package validators and the combined repository catalog (including already staged, unpublished releases), then promoted to publish and review only after validation. A failed or skipped theme leaves the output as it was immediately before that theme; later themes still run. Successful earlier packages remain staged even when the final command exits nonzero. Existing pending releases are retained; verified redundant copies already published in the repository are omitted from the next successful transaction. Published versions and different bytes for an already staged version are never overwritten. Unexpected or inconsistent existing output is rejected rather than deleted. ThemeBuilder 2.5.1 retains backups of replaced output trees during the run, then automatically removes only confirmed successful transaction backups from that invocation, under the workspace lock. Failed and interrupted real transaction staging and failed promotion backups are retained for diagnosis or recovery. Skipped themes and dry-run scratch output are cleaned. Backups from earlier runs are never automatically swept; inspect them manually before removal. A cleanup warning (for example, a Windows file lock) leaves the remaining directory without invalidating committed output. Do not edit/copy output during a build, and keep the repository checkout stable. Filesystem failures can require manual recovery from preserved backups and temporary directories. This is not a cross-process or crash-proof filesystem transaction.

**Diagnostics:** The summary lists staged, skipped and failed themes; validation failures identify the theme, UTC timestamp, phase, elapsed time, source/output path, error type, code, schema property or JSON line/column where available, and a suggested fix. Invalid UTF-8 reports its byte position and line. `--debug` prints tracebacks, and `--dry-run` checks candidates without changing publish/review. Exit code 0 means at least one success and no failures; 1 indicates a failure or no successful theme; 130 means cancelled. Review the summary and copy only the validated publish output, not review, temporary directories or backups. The builder never pushes, signs or modifies the target checkout; sign the resulting catalog offline if required.

## 9. Publishing and updates

Use a current checkout of LibraryReader-Themes. Standalone packages use flat paths; collection packages use the declared collection directory chain. The cumulative release history is one JSON file per globally unique theme ID:

```text
packages/creator.example_1.0.0.lrthemepack
packages/creator.example_1.1.0.lrthemepack
releases/creator.example_Releases.json
packages/Doki/Franxx/doki.franxx.zero-two_1.0.0.lrthemepack
releases/doki.franxx.zero-two_Releases.json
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

For a collection release, add the optional `collection` object to the release record (not the runtime theme manifest): `{"id":"Doki","name":"Doki Theme Collection","description":"Character colour palettes"}`. ThemeBuilder writes this automatically. For a nested release the builder adds `subcollections` to the root collection object, e.g. `{"id":"Doki","name":"Doki Theme Collection","subcollections":[{"id":"Franxx","name":"Darling in the Franxx"}]}`. All latest releases sharing an ancestor path use consistent metadata. The site publishes the canonical nested file and a byte-identical flat compatibility alias; the v1 catalog includes `repositoryPath` and `collection` in addition to its existing `packagePath`. Existing releases cannot be moved or rewritten. A new version can adopt collection membership. See [Catalog protocol](https://github.com/TheEndHunter/LibraryReader-Themes/blob/main/CATALOG.md).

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

### Creating your own independent theme repository

The official repository is a reference publisher, not a ready-to-deploy third-party repository template. To create your own, fork or copy a trusted checkout (check redistribution rights for any material you retain). Keep the schemas, publisher scripts, creator resources, site assets, requirements, workflow and tests. Start with empty packages/ and releases/ directories (remove inherited packages and their matching histories together; keep published versions in the original repository). Do not copy the official catalog identity or signing material into your new source.

Example initial source.json (replace the ID, name and timestamp with your own stable ID, display name and actual UTC creation time):

```json
{
  "schemaVersion": 1,
  "sourceId": "creator.example-themes",
  "name": "Example Creator Themes",
  "sequence": 1,
  "generatedAt": "2026-12-29T00:00:00Z"
}
```

Before deployment, adapt the publisher's PUBLIC_BASE in scripts/build.py to your actual HTTPS Pages base URL, including trailing slash. Update the hard-coded repository links in the gallery, creator guide and README, and the path assertion in tests/test_links.py to match your own repository. Check the generated Add repository and Open in LibraryReader links; they must never point to the official catalog for an independent repository. Do not use libraryreader.official as your ID. A fork is not automatically trusted by the application. Do not reuse another repository's signing key; if signing, create and protect your own key using SIGNING.md.

Use a separate source workspace with standalone source folders and/or marked collections, and run the builder with --repo pointing to your own checkout. Review publish/ (packages, release histories and source.json); the builder updates the sequence and UTC generation time for staged releases. Copy only that validated output into your repo, leaving review/ and backups outside it. Validate and test locally using the commands above, configure GitHub Pages to deploy through GitHub Actions, and check that the deployed index.json and package downloads resolve at your actual HTTPS origin. Add the resulting index.json URL to LibraryReader using the compatible app's repository approval flow, or download and import packages manually. Users decide which repositories to trust.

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

Application preview limits: 32 installed user themes, 64 stored native background assets (512 MiB combined) and 16 font assets; cached assets may be retained after theme removal. Mobile native asset support and iOS tooling require actual device/build checks. Catalog signing is optional; hashes establish package integrity, and a verified signature authenticates the catalog against a separately pinned publisher key. Neither proves redistribution rights or replaces package trust.

## 12. Schemas and further reference

- [Manifest schema](https://github.com/TheEndHunter/LibraryReader-Themes/blob/main/schemas/theme-v1.schema.json)
- [Release record](https://github.com/TheEndHunter/LibraryReader-Themes/blob/main/schemas/release-v1.schema.json)
- [Release history](https://github.com/TheEndHunter/LibraryReader-Themes/blob/main/schemas/release-history-v1.schema.json)
- [Catalog schema](https://github.com/TheEndHunter/LibraryReader-Themes/blob/main/schemas/catalog-v1.schema.json)
- [Publisher validator](https://github.com/TheEndHunter/LibraryReader-Themes/blob/main/scripts/build.py)
- [Catalog protocol](https://github.com/TheEndHunter/LibraryReader-Themes/blob/main/CATALOG.md)

Use the actual validator and compatible app build as the source of truth.

### Custom parents and bundled icons

Publish every custom parent in the same repository, using separate immutable release archives. The latest parent graph must be complete, acyclic and within the runtime's 16-edge depth. Retained child releases must still resolve against the latest parents. The gallery lists parent IDs in installation order; users install them separately before importing the child. No version lock, external dependency or automatic install is implied. Icon roles match the app's supported keys; the publisher checks the 32 × 32 SVG subset, currentColor paint, element/attribute allowlists, numeric and geometry bounds, path complexity and bundled licence mirrors. Publisher path control points must stay within -32 to 64; declarations, comments and entities are deliberately excluded. Runtime parsing and visual acceptance still apply.

### Series subcollections (ThemeBuilder 2.5+)

Create `Doki/Franxx/collection.json` with schemaVersion 1, id `Franxx`, name `Darling in the Franxx` and optional description. Put character folders below it, e.g. `Doki/Franxx/ZeroTwo/manifest.json`. The root `Doki/collection.json` remains required. Select all descendants with `--collection Doki`, one show with `--collection Doki/Franxx`, or one character with `--theme Doki/Franxx/ZeroTwo`. The builder stages `packages/Doki/Franxx/` and keeps the existing flat release-history files. The generated gallery has nested sections and installable .lrthemebundle downloads for eligible groups. Use a bundle-capable app to import the bundle, or download individual packages. Do not change a published release's path or metadata.

### Create an installable bundle

The publisher automatically generates an installable .lrthemebundle for each eligible collection or subcollection from its latest validated releases, replacing ordinary collection ZIP downloads. It does not rewrite any individual archive or release history. For manually selected packages, the starter ZIP includes build_theme_bundle.py alongside build_theme_pack.py. Use the trusted publisher checkout and the separate utility as shown below. Every member must have an explicit version and meet the [bundle format limits](THEME_PACKAGES.md). Use a bundle-capable app to review and import. No signature is created by this packaging step.

```powershell
python build_theme_bundle.py --repo "../LibraryReader-Themes" --name "My collection" --directory publish/packages/MyCollection --out MyCollection.lrthemebundle --dry-run
```

Or select the latest published root/series with `--collection Doki/Franxx`, or explicit archives with `--files path1.lrthemepack path2.lrthemepack` instead of `--directory`. Remove `--dry-run` to create a new file; keep it outside publish/. The utility never overwrites an existing bundle. The normal per-theme builder is unchanged.

### Include standalone icon packs in a local bundle

With a mixed-bundle-capable publisher and app, add `--icons Custom.lriconpack` to the offline bundle builder command, or use `--icons` alone for an icon-only archive. The bundled starter script includes this option. These local v2 bundles are unsigned; no standalone icon publication or redistribution permission is inferred. See [bundle format](THEME_PACKAGES.md). Website-generated collection bundles remain v1.
