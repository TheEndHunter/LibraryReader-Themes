# Runtime theme package format

[Documentation home](README.md) · [Creator guide](THEME_CREATION.md)

A .lrthemepack is a data-only ZIP with one required root manifest.json (theme v1), optionally one root icons.lriconpack (icon pack v1), up to two fonts and 16 unique PNG backgrounds. Existing manifest-only and theme-plus-icon packages remain valid.

## Native assets

The theme editor can attach an interface or reader font and a PNG background to the shared draft. Install / apply, then Save preferences. Interface attachment sets the four shared UI/library font roles; named variant or platform overrides still take precedence. Font assets use the existing local.<sha256> font identifiers; background.asset uses background.<sha256> or none. Background follows normal theme inheritance, variants and platform overrides. Missing/unavailable assets fall back to the theme's ordinary colour/font. A background is a visible (60% opacity), non-interactive image behind the app shell; media and book page backgrounds are not replaced.

Export theme package includes direct asset references in all scopes of the selected installed theme plus the active imported icon pack. It rejects missing files or excess asset counts. Custom parent dependencies and their assets are installed separately. The official publisher validates that all custom parents are published in the same catalog and that retained releases can resolve against the latest parent graph. Install parents in order before the child. Personal overrides and unrelated preferences are not included. Built-in themes are read-only and bundled artwork is not exported.

Package entries: manifest.json, icons.lriconpack, fonts/local.<64 lowercase hex>.font, backgrounds/background.<64 lowercase hex>.png. Maximum 96 MiB archive input and 96 MiB total expanded ZIP entries, 512 KiB manifest, 128 KiB icon document, two 8 MiB fonts, up to 16 PNGs of at most 64 MiB each. All assets share the aggregate budget; duplicate references share the same content-addressed asset. Expanded lengths are bounded; names must be exact, no duplicate entries, directory/symlink entries or arbitrary extraction. Assets must be directly referenced in the manifest and match their content hashes. Fonts are standalone TTF/OTF (bounded sfnt table directory and native parser); PNG is static non-interlaced 8-bit RGB/RGBA up to 3840 x 3840, restricted chunks, bounded expanded scanlines. Examples: 2160 × 2160, 3840 × 2160, 2160 × 3840 and 3840 × 3840 (smaller sizes also valid). Local background storage allows 64 distinct assets and 512 MiB total; these are separate from package limits. These checks are not a security audit of native decoders. Larger packages still require memory/device testing, particularly on mobile. Older clients reject catalog entries beyond their original size/count bounds; plan catalog compatibility before publishing expanded entries.

Importing native assets opens a **Trust theme package?** confirmation showing the theme name and counts of fonts and backgrounds. Choose Trust and import to approve this package only, or Cancel (Escape, platform Back, or mouse Back also cancel). There is no saved or session-wide trust flag. The prompt opens before native asset decoding, file writes or theme installation. Data-only theme/icon packages do not require this prompt. The underlying shell is disabled during confirmation; import joins the normal cancellable operation lifetime after approval. Both component documents and inheritance are preflighted before native asset storage; the final theme/icon installation happens only after the asset imports succeed. A later failure can leave already validated, hash-addressed asset files in the bounded local cache, but does not activate the package. Assets are device-local, not catalog backup data, and retained for reuse when themes are removed. Desktop and mobile share native app-local asset stores (16 fonts; background limits above); mobile registration and picker support are previews requiring actual device testing. Compatible browser preview builds support bundled binary assets through IndexedDB; older builds support manifest/icon-only packages. Published binary host declarations remain conservative pending acceptance.

See [validation](VALIDATION.md) for remaining checks. No font binaries are distributed by this source change; package only fonts/artwork for which redistribution is permitted.

## Responsive background artwork

Optional background.landscape, background.portrait and background.square roles follow the same validated content-hash references as background.asset. Viewports with width/height >= 1.35 use landscape; <= 0.75 use portrait; other positive sizes use square. Missing roles use the default asset. Explicit none suppresses that role, while a missing/unreadable referenced image falls back to the default if possible. Only one bitmap is displayed at once. The editor can attach all four shared roles independently; named variants may override them using the visual attribute editor. Clear background sets all shared roles to none (explicit variant overrides remain). High contrast and hide-artwork preferences still suppress backgrounds. Cozy Library illustrates multiple viewport shapes and alternate square artwork in its Grand variants. No external URLs or arbitrary extraction have been added.

## Artwork-visible surfaces

When a decoded background is actually available, the library shell uses separate translucent brushes: 48% navigation-bar fill, 62% card/button/field/footer fill, 78% selected-state fill, 28% library row highlight and 42% cover-placeholder fill. The library grid and list backing surfaces are transparent. The image layer is 60% opaque against the base window colour. Text, SVGs, loaded cover images, unread badges and reader canvases are not faded. Removing/hiding the background, missing assets and high contrast restore the ordinary opaque theme surfaces. No preference or manifest changes are necessary, so previously installed artwork themes benefit immediately. Native OS title bars are outside the shell. Verify normal/selected/hover states and light/dark contrast in a real window; automated tests cover brush alpha and shell activation.

The audiobook player follows the same artwork activation, with its own reader-palette-derived translucent header/footer (48%), cards/buttons (62%) and selected tile (78%). The player content is centred in its scrollable viewport, retaining access to controls on short screens. Comic, text and PDF workspaces are unchanged. The Appearance save panel and General preferences footer also follow the artwork styles; no artwork restores their prior appearance. Listening-settings popup surfaces and native title bars remain separate.

## Licence and attribution documents

Optional root `licensing` contains `documents` (up to 8 records with name, text, optional appliesTo) and `sources` (up to 8 records with name, HTTPS url and optional author, licenseUrl, revision). Each document is exact UTF-8 text, 64 KiB maximum per document, total 128 KiB, still subject to the 512 KiB manifest limit. Older licensing-aware builds used 16/32/64 KiB limits; larger packages must declare a minimum compatible build that includes the expanded limits. Names are portable basenames ending in .md/.txt or extensionless; duplicate names ignoring case, empty documents and unsafe URLs are rejected. The archive must contain exactly the matching byte-for-byte `licenses/<name>` entries. They are not native binary assets and do not trigger artwork approval or browser binary restrictions. The manifest retains the text for offline viewing, copying, editing, export, preferences and rollback. Older importers reject the new entries; use an appropriate minimum compatible app build. App viewer displays Markdown as selectable source text and only opens explicit validated HTTPS source links on request. No automatic network access or rendering of raw HTML.

## Built-in themes and variant cards

Only Base (the existing `libraryreader.base` ID) and System are built in. AMOLED and Midnight are independently installable palettes from the theme repository (`libraryreader-themes.amoled` and `libraryreader-themes.midnight`). No automatic install or trust is granted. Existing legacy preference IDs resolve to the replacement if installed, otherwise the app uses Base (or follows the active theme for independent layers). Children of retired palettes preserve their original parent reference and temporarily inherit Base until the replacement is installed.

The Themes tab keeps appearance mode separate from preferred palettes. Each installed theme card has its own preview-only variant selector. Default light/dark variants appear together; explicit paired IDs like frost-light/frost-dark, frost_light/frost_dark or light.frost/dark.frost share a card choice. Children of the default and paired choices are not duplicated in the dropdown: light/dark palette buttons apply them independently. Unpaired named variants remain available and show only their declared appearance; a theme without variants shows one shared preview. The dropdown is hidden whenever only one top-level choice exists, including Base, System, a single light/dark pair and a one-sided theme. Use for light/dark applies the selected compatible variant without changing appearance mode; Use theme sets both only when both are supported. Save preferences persists the assignments. The v1 manifest schema is unchanged.

## Schemas

The application runtime schema is authoritative: [theme v1](https://github.com/TheEndHunter/LibraryReader/blob/main/docs/theme-v1.schema.json), [icon pack v1](https://github.com/TheEndHunter/LibraryReader/blob/main/docs/iconpack-v1.schema.json). The publisher maintains its own compatible [theme schema](schemas/theme-v1.schema.json). Coordinate changes across both repositories before raising limits or publishing incompatible packages. Publisher support is intentionally narrower than runtime support; see [publishing](README.md#publishing).

Publisher icon packs must pass the restricted SVG validator and include redistribution licence documents. The publisher rejects XML declarations, comments and entities and requires path control points inside its conservative geometry envelope. The runtime geometry parser is authoritative. No dependency version pinning or automatic parent installation is provided by catalog v1.

## Collections and repository paths

A collection is a publisher-side grouping, not a change to the ZIP format. Its members are ordinary self-contained `.lrthemepack` files, with independent IDs, versions, licences and direct asset references. `collection.json` is source-workspace metadata and is never included in a package. Repository paths and aliases are documented in [Catalog protocol](CATALOG.md); creation and the sample source ZIP are described in [Theme creation](THEME_CREATION.md). A bundle-capable application can import a separate v1 .lrthemebundle containing complete members. No shared collection asset store is introduced.

A series subcollection may have its own `collection.json` source marker. Nested membership is catalog/release metadata only and never changes package internals. Website whole-collection downloads use the installable .lrthemebundle format instead of ordinary collection ZIPs.

## Installable theme bundles (v1 preview)

A .lrthemebundle is a ZIP containing exactly bundle.json and one complete, unchanged .lrthemepack per member at packages/<id>_<version>.lrthemepack. V1 rejects arbitrary entries, duplicate or case-aliased names, directories, symlinks, nested bundles and standalone icon files. An icon pack may already be embedded in a member theme package. Each member has its own explicit numeric release version and licence metadata. All member hashes, sizes, IDs and versions must match; package parsing and asset validation still apply. The wrapper is not a signature and does not certify publisher trust.

Example bundle.json (hash and size illustrative):

```json
{
  "schemaVersion": 1,
  "name": "Example collection",
  "members": [
    {
      "id": "creator.example",
      "version": "1.0.0",
      "path": "packages/creator.example_1.0.0.lrthemepack",
      "sizeBytes": 1234,
      "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    }
  ]
}
```

Limits: 1–128 members; 96 MiB maximum outer archive and cumulative inner expanded package bytes; 128 KiB maximum bundle.json. The actual package archive has its own limits. A bundle may refer to parents already installed or carried by another member; install missing external parents first. Import reviews all new members together, skips installed identities, and preserves theme and icon selections. No update, adoption, replacement, bundle-level inheritance, shared asset format, or automatic activation. A failed import does not commit new theme definitions; already imported hash-addressed assets may remain. Existing application releases without bundle support must use individual packages. Local unsigned bundles require the untrusted theme sources setting until independent signature verification is integrated. The preview must be validated before a compatible build is announced.

## Mixed theme and icon bundles (v2 preview)

The root manifest retains schemaVersion, name and members. When standalone icons are included, schemaVersion is 2 and every member has an explicit kind. A theme member has kind "theme" and the existing v1 id, version, path, sizeBytes and sha256 fields. An icon member has kind "icon", id, path (icons/<id>.lriconpack), sizeBytes and sha256, with no release version because standalone icon JSON is versionless. The existing strict icon parser applies to exact UTF-8 bytes. Mixed and icon-only archives are supported; duplicate identities within a kind, reserved icon identities, unexpected entries and mismatching content are rejected. Theme-only bundles continue to use schemaVersion 1. The combined 128-member and 96 MiB limits remain. The app's existing installed icon limit also applies. Standalone icon members have no separate embedded licence documents; this is an unsigned local appearance export format, not a published standalone icon release format. Verify redistribution permissions before sharing. The website continues to generate theme-only collection bundles; individual signed catalog bytes are unaffected.

Repository downloads of advanced theme packages require the extended metadata described in [Catalog protocol](CATALOG.md). The importer checks exact parent/font/icon identity and licence declarations before installation. An embedded icon pack cannot replace a conflicting existing icon pack; repository installs preserve active icon choice. Custom parents must be installed as matching linked repository releases or included in the reviewed collection batch.
