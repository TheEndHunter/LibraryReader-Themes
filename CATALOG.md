# Catalog protocol v1

[Documentation home](README.md)

GET index.json over HTTPS. The root contains schemaVersion, sourceId, name, sequence, generatedAt and themes. Each theme entry contains the exact manifest id, name, description, current stable SemVer version, minimumAppVersion, packageSchemaVersion, relative packagePath, optional repositoryPath and collection, sizeBytes, sha256, author, license, changelog, supportedHosts and backgroundCount; optional previewPath, previewSizeBytes and previewSha256 are a matched group. See schemas/catalog-v1.schema.json.

All paths are relative to the catalog directory; resolve against the approved HTTPS catalog origin and enforce same-origin/path confinement. The client must verify size/hash and internal ID before invoking the existing package validator. Catalog compatibility metadata is a publisher declaration, not proof of native device validation. iOS remains subject to the app's toolchain validation. Local assets are not supported by the browser host.

Unsigned catalogs remain supported by explicit user choice. Optional signed catalogs publish a raw DER ECDSA P-256 / SHA-256 signature at index.sig beside index.json and a base64 SPKI DER public key in publisher-key.txt. The app verifies exact index bytes with a manually pinned key; key discovery is never automatic trust. A pinned repository cannot silently fall back to unsigned data. The catalog sequence and byte hash are persisted by the client to reject replay and same-sequence replacement. See SIGNING.md. Source sequence and version immutability are publisher conventions in this initial scaffold, not yet enforced across Git history. The app implements source registration, reviewed updates, adoption, local-edit protection, rollback and persistence; this repository publishes the static catalog and immutable packages.

## Website integration (libread protocol v1)

The website derives package activation links as libread://theme/add?url=<percent-encoded absolute HTTPS package URL>&sha256=<catalog hash>&size=<catalog byte count>. Repository activation is libread://theme-repo/add?url=<percent-encoded absolute HTTPS index URL>. These are presentation links, not extra catalog properties. They open a reviewed request, not silent installation or source approval. The current application implements reviewed package requests and explicit persisted repository registration. Direct HTTPS downloads and the catalog URL remain available. Native OS protocol registration is required; browsers cannot reliably detect a custom protocol handler. The gallery's best-effort focused-page download fallback is cancelled when the page loses focus, hides, navigates or direct download is chosen. See [application integration](https://github.com/TheEndHunter/LibraryReader/blob/main/docs/DEEP_LINKS.md).

## Repository layout

Standalone archives are stored at `packages/<id>_<version>.lrthemepack`; collection archives use the nested layout described below. Per-theme histories at `releases/<id>_Releases.json` contain every release record; the publisher selects the highest numeric version per ID for index.json. The initial two packages were relocated without modifying their bytes; their old URLs are no longer published. Catalog sequence advances with this migration.

The signature format is independent of package paths, including the flat naming convention. Clients must still verify each package against its signed metadata. Catalog signatures authenticate possession of the pinned key, not legal rights, safe artwork or the user's decision to trust the repository.

## Licence metadata

New releases may declare optional licenseDocumentCount and licenseSourceCount together, derived from validated manifest licensing data. Clients verify the counts against the downloaded package. Legacy entries omit both fields, preserving exact catalog bytes when no licensed release is added. The website publishes validated versioned licence pages and original notice downloads; these are presentation resources, not independent trust assertions. The signature authenticates catalog bytes and package hashes, not copyright permissions.

## Client trust and updates

- The exact public HTTPS catalog URL is explicitly approved before refresh. No default trust, arbitrary redirect, automatic external navigation or automatic package installation. Native transport restricts private/link-local addresses and validates approved origins, paths, size/hash, manifest identity and compatibility. Browser repository transport is unavailable.
- Optional signed catalogs use a user-pinned publisher key. Key rotation requires explicit approval and independently verified fingerprints; see [SIGNING.md](SIGNING.md). Signed sequence/hash checks persist on the client. A replay or same-sequence substitution is rejected, as is unsigned fallback for a pinned publisher.
- Linked installations track source, release and manifest fingerprint. Review adoption of matching manually imported themes; an ID alone proves no provenance. Local edits are protected by explicit replacement/copy review. Compatible linked updates and recovery snapshots support offline rollback. Removing a repository does not uninstall its themes.
- Startup and periodic catalog checks require opt-in and saved preferences. They refresh metadata and show notices, not automatic binary installs. Native asset trust remains per-package even after source/key approval.

## Theme-related deep links

`libread://theme/add?url=<encoded-package-url>&sha256=<hex>&size=<bytes>` opens package review. `libread://theme-repo/add?url=<encoded-index-url>` opens repository review. `libread://open/appearance` (also themes alias) navigates to Appearance. Publisher key links require review and explicit key approval; use the gallery-generated link rather than hand-building one. The link-provided hash must match the approved refreshed catalog; it is not a signature. Do not include credentials in URLs. Native handler support varies by platform; use direct package download as fallback.

## Collection storage and compatibility

A release may declare `collection: {"id":"Doki","name":"Doki Theme Collection","description":"Colour-only character themes"}`. The ID is a portable, case-consistent single directory segment. For a root-only collection the canonical file is `packages/<collection.id>/<id>_<version>.lrthemepack`; nested collections use the full declared path. Standalone releases continue to use flat paths; histories remain keyed by globally unique theme ID at `releases/<id>_Releases.json`. Collection metadata is part of the immutable release record; never move an existing release or rewrite its collection metadata. A new version can adopt a collection. Latest members of the same collection must have identical metadata.

`index.json` remains schema v1. Its `packagePath` retains the flat, immutable compatibility URL (the publisher writes a byte-identical alias into the generated site); collection entries additionally contain `repositoryPath` for the canonical nested file and `collection` for grouping. Both are covered by the catalog signature when signing is enabled. Updated clients may resolve any safe typed relative path under the approved catalog directory and prefer `repositoryPath`; older clients continue to use `packagePath`. The gallery groups latest themes into expandable collections and downloads canonical paths, while existing app deep links retain the compatibility alias. `collections.json` is derived presentation metadata, not a separate trust or download authority. Installable bundles are derived presentation downloads, not catalog releases. Bundle-aware clients may review and install new collection members individually from the verified catalog.

### Nested collections

The existing `collection` object may also carry `subcollections`, an ordered array of one or two ordinary collection metadata objects (root plus up to two descendants). IDs are portable directory segments; full paths are case-insensitively unique and latest metadata must agree for every prefix. Canonical storage is `packages/Doki/Franxx/<id>_<version>.lrthemepack`; the flat compatibility alias is unchanged. The full relative URL is limited to 256 characters and each segment to 128. Old clients see the root; hierarchy-aware clients can filter by path. `collections.json` contains a tree with aggregate `themes`, optional `children`, and optional installable bundle metadata. Whole-group downloads use `.lrthemebundle` only, generated from verified published bytes. Groups that exceed bundle limits retain individual downloads and eligible subcollection bundles. Existing releases cannot be relocated; use a new version to change collection membership.

### Installable collection bundle downloads

When member versions and size limits permit, the generated collections.json presentation sidecar additionally contains bundlePath (collections/<collection-path>/themes.lrthemebundle), bundleSizeBytes, bundleSha256 and bundleRequires (external parent IDs). The bundle holds the exact latest member package bytes; it is derived and may change as collection releases change. Its mutable URL is not an immutable release or signing authority. No bundle metadata is inserted into index.json, and the collection navigation link is separate from the bundle URL. The site retains individual package links but no longer generates ordinary collection ZIPs. The separate creator starter ZIP remains available. Bundle generation limits: 128 members, 96 MiB archive/cumulative expanded bytes and 512 MiB generated bundles per build. See [package format](THEME_PACKAGES.md).

### Collection navigation links

The gallery emits `libread://theme-collection/add` with the percent-encoded catalog URL (`url`) and ordered collection IDs (`collection`, e.g. `Doki/Franxx`). It carries no package URL, hash or trust grant. Compatible clients resolve only an already registered, allowed and refreshed catalog and stage a reviewed install of new compatible members. Older clients may ignore the link; the individual package and offline bundle links remain available.

### Extended theme package metadata

Validated advanced releases may include `fontCount` (unique referenced bundled fonts, maximum 2), `iconPackId` (embedded icon document identity), and `parentId` (non-base parent identity). Omitted fields mean no fonts, no embedded icons and the built-in base parent. The publisher emits the fields only when needed, leaving ordinary catalog entries unchanged. All fields are covered by catalog signing when enabled; clients verify exact package bytes and match declared metadata to the manifest, asset references and icon document. Font/icon packages require redistribution licence documents. Custom parents refer to the latest matching release in the same catalog; no external repository dependencies or implicit installation. A client requires a current linked parent or a reviewed batch containing that parent. Older clients may reject advanced packages; use a compatible minimum app version. Changes to an already signed catalog require a new sequence and offline signature; existing immutable package bytes are never rewritten.
