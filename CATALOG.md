# Catalog protocol v1 (initial publisher)

GET index.json over HTTPS. The root contains schemaVersion, sourceId, name, sequence, generatedAt and themes. Each theme entry contains the exact manifest id, name, description, current stable SemVer version, minimumAppVersion, packageSchemaVersion, relative packagePath, sizeBytes, sha256, author, license, changelog, supportedHosts and backgroundCount; optional previewPath, previewSizeBytes and previewSha256 are a matched group. See schemas/catalog-v1.schema.json.

All paths are relative to the catalog directory; resolve against the approved HTTPS catalog origin and enforce same-origin/path confinement. The client must verify size/hash and internal ID before invoking the existing package validator. Catalog compatibility metadata is a publisher declaration, not proof of native device validation. iOS remains subject to the app's toolchain validation. Local assets are not supported by the browser host.

This is an unsigned preview catalog. TLS plus explicit source approval is the initial trust boundary; SHA-256 detects corruption but does not authenticate a compromised publisher. Future signed catalogs should pin a public key, verify detached signatures over exact bytes, reject replay/downgrade and handle explicit key rotation. No private keys or signatures are generated here. Source sequence and version immutability are publisher conventions in this initial scaffold, not yet enforced across Git history. The app's source management, update UI, adoption, rollback and persistence are not implemented in this repository.

## Website integration (libread protocol v1)

The website derives package activation links as libread://theme/add?url=<percent-encoded absolute HTTPS package URL>&sha256=<catalog hash>&size=<catalog byte count>. Repository activation is libread://theme-repo/add?url=<percent-encoded absolute HTTPS index URL>. These are presentation links, not extra catalog properties. They open a reviewed request, not silent installation or source approval. The app branch feature/libread-deep-links implements official package review; persisted repository registration is pending. Direct HTTPS downloads and the catalog URL remain available. See the app's docs/DEEP_LINKS.md and the README for browser fallback limitations.

## Repository layout

Archives are stored at `packages/<id>_<version>.lrthemepack`. Per-theme histories at `releases/<id>_Releases.json` contain every release record; the publisher selects the highest numeric version per ID for index.json. The initial two packages were relocated without modifying their bytes; their old URLs are no longer published. Catalog sequence advances with this migration.
