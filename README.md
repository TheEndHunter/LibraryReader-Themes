# LibraryReader Themes

Theme packages and the static theme catalog for LibraryReader. The Pages site is intended to be https://theendhunter.github.io/LibraryReader-Themes/ and its machine-readable index is at index.json within that site. The app's remote source/update client is not implemented yet; download and import packages manually.

## Enable Pages

In repository Settings → Pages → Build and deployment, select GitHub Actions. Run **Validate and publish themes** from Actions if the initial push could not deploy. Only main can publish; pull requests validate without deploying. The existing Pages workflow filename is retained, but it now builds a static site from validated packages instead of using Jekyll. Generated _site output is not committed.

## Publish a theme

1. Export a .lrthemepack from LibraryReader. Keep its manifest ID stable. Use only assets you have permission to publicly redistribute, and provide the actual reuse license or NOASSERTION (no license grant).
2. Choose a new stable numeric version such as 1.0.0. Store the exact archive at packages/<manifest-id>/<version>.lrthemepack.
3. Add releases/<manifest-id>/<version>.json using schemas/release-v1.schema.json. The metadata contains exact byte size and lowercase SHA-256 of the archive, minimum compatible app version, author, license and changelog. Do not edit an already published version; create a new version instead.
4. Increment source.json sequence and update generatedAt in UTC for any catalog change. Never reuse or lower a published sequence.
5. Run python -m pip install -r requirements.txt then python scripts/build.py. Serve _site locally using python -m http.server --directory _site 8000.
6. Review and push to main. The workflow validates, builds and deploys. Old package versions remain at their immutable paths; index.json lists the latest version per ID.

Publisher v1 is intentionally limited to base-parent themes containing manifest.json and up to four plain RGB/RGBA PNG backgrounds (or manifest-only packages). No bundled fonts, icon packs or custom parent dependencies are accepted by this publisher until the corresponding validation is implemented. Existing application importer functionality is unchanged. The theme schema is copied from LibraryReader main at commit 6686974383c45c44b7b62b532de5bab5d3af1362. Python checks package integrity and structure; application-level and native rendering validation remain separate.

Initial releases are Cozy Library and Cyber Room, with existing IDs custom.cozy-library and custom.cyber-room. Upload their prepared archives and matching metadata before they appear in the public gallery. The repository starts empty rather than advertising missing downloads.

## Trust and update protocol

See CATALOG.md. Catalog signing and client-side publisher verification are not implemented. Do not treat the catalog as signed or automatically install binary updates. The app's existing per-package trust dialog still applies. No secrets or private signing key belong in this repository.
