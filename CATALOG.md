# Catalog protocol v1 (initial publisher)

GET index.json over HTTPS. The root contains schemaVersion, sourceId, name, sequence, generatedAt and themes. Each theme entry contains the exact manifest id, name, description, current stable SemVer version, minimumAppVersion, packageSchemaVersion, relative packagePath, sizeBytes, sha256, author, license, changelog, supportedHosts and backgroundCount; optional previewPath, previewSizeBytes and previewSha256 are a matched group. See schemas/catalog-v1.schema.json.

All paths are relative to the catalog directory; resolve against the approved HTTPS catalog origin and enforce same-origin/path confinement. The client must verify size/hash and internal ID before invoking the existing package validator. Catalog compatibility metadata is a publisher declaration, not proof of native device validation. iOS remains subject to the app's toolchain validation. Local assets are not supported by the browser host.

Unsigned catalogs remain supported by explicit user choice. Optional signed catalogs publish a raw DER ECDSA P-256 / SHA-256 signature at index.sig beside index.json and a base64 SPKI DER public key in publisher-key.txt. The app verifies exact index bytes with a manually pinned key; key discovery is never automatic trust. A pinned repository cannot silently fall back to unsigned data. The catalog sequence and byte hash are persisted by the client to reject replay and same-sequence replacement. See SIGNING.md. Source sequence and version immutability are publisher conventions in this initial scaffold, not yet enforced across Git history. The app's source management, update UI, adoption, rollback and persistence are not implemented in this repository.

## Website integration (libread protocol v1)

The website derives package activation links as libread://theme/add?url=<percent-encoded absolute HTTPS package URL>&sha256=<catalog hash>&size=<catalog byte count>. Repository activation is libread://theme-repo/add?url=<percent-encoded absolute HTTPS index URL>. These are presentation links, not extra catalog properties. They open a reviewed request, not silent installation or source approval. The app branch feature/libread-deep-links implements official package review; persisted repository registration is pending. Direct HTTPS downloads and the catalog URL remain available. See the app's docs/DEEP_LINKS.md and the README for browser fallback limitations.

## Repository layout

Archives are stored at `packages/<id>_<version>.lrthemepack`. Per-theme histories at `releases/<id>_Releases.json` contain every release record; the publisher selects the highest numeric version per ID for index.json. The initial two packages were relocated without modifying their bytes; their old URLs are no longer published. Catalog sequence advances with this migration.

The signature format is independent of package paths, including the flat naming convention. Clients must still verify each package against its signed metadata. Catalog signatures authenticate possession of the pinned key, not legal rights, safe artwork or the user's decision to trust the repository.

## Licence metadata

New releases may declare optional licenseDocumentCount and licenseSourceCount together, derived from validated manifest licensing data. Clients verify the counts against the downloaded package. Legacy entries omit both fields, preserving exact catalog bytes when no licensed release is added. The website publishes validated versioned licence pages and original notice downloads; these are presentation resources, not independent trust assertions. The signature authenticates catalog bytes and package hashes, not copyright permissions.
