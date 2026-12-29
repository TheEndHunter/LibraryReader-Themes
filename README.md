# LibraryReader Themes

Theme packages and the static theme catalog for LibraryReader. The Pages site is intended to be https://theendhunter.github.io/LibraryReader-Themes/ and its machine-readable index is at index.json within that site. The gallery provides Open in LibraryReader and direct package downloads. The app's deep-link preview branch supports reviewed official package downloads; full repository registration and updates require the future source manager.

## Enable Pages

In repository Settings → Pages → Build and deployment, select GitHub Actions. Run **Validate and publish themes** from Actions if the initial push could not deploy. Only main can publish; pull requests validate without deploying. The existing Pages workflow filename is retained, but it now builds a static site from validated packages instead of using Jekyll. Generated _site output is not committed.

## Create a theme

See [the creator guide](THEME_CREATION.md) and [download the starter project from Pages](https://theendhunter.github.io/LibraryReader-Themes/theme-starter.zip). The site generates the source ZIP from a file-first source manifest, extensionless empty LICENSE, empty attribution, LICENSING.json, a versioned changelog placeholder and a starter README; it is not an installable package. The guide documents the external ThemeBuilder 2.1+ file-first reconciliation, strict metadata, diagnostics and per-package transactions. The executable is build_theme_pack.py; the optional regression suite is test_theme_pack_builder.py, run separately. The ZIP contains source files only.

For your own independent repository, follow the [independent repository setup](THEME_CREATION.md#creating-your-own-independent-theme-repository). The official publisher has a hard-coded Pages base URL and must be adapted before deploying a fork.

## Publish a theme

1. Export a .lrthemepack from LibraryReader. Keep its manifest ID stable. Use only assets you have permission to publicly redistribute, and provide the actual reuse license or NOASSERTION (no license grant).
2. Choose a new stable numeric version such as 1.0.0. Store archives at `packages/<manifest-id>_<version>.lrthemepack` (one flat directory).
3. Append the new release record to `releases/<manifest-id>_Releases.json` (create the history if needed) using `schemas/release-history-v1.schema.json` and `schemas/release-v1.schema.json`. Keep all previous records. The metadata contains exact byte size and lowercase SHA-256 of the archive, minimum compatible app version, author, license and changelog. Do not edit an already published version; create a new version instead.
4. Increment source.json sequence and update generatedAt in UTC for any catalog change. Never reuse or lower a published sequence.
5. Run python -m pip install -r requirements.txt. For a signed catalog, follow SIGNING.md to sign the updated catalog offline first, then run python scripts/build.py. For an unsigned catalog, run python scripts/build.py directly. Serve _site locally using python -m http.server --directory _site 8000.
6. Review and push to main. The workflow validates, builds and deploys. Keep all package versions and their exact bytes; index.json lists the latest version per ID. The catalog and website derive the actual package URL from the validated release path. Older app builds may require manual import of flat-path downloads.

Publisher v1 is intentionally limited to base-parent themes containing manifest.json, up to 16 plain RGB/RGBA PNG backgrounds (3840 × 3840, 64 MiB each, 96 MiB aggregate expanded entries and archive) and optional validated licence documents (or manifest-only packages). No bundled fonts, icon packs or custom parent dependencies are accepted by this publisher until the corresponding validation is implemented. Expanded limits require a matching application build and a catalog compatibility plan before publishing larger entries. The theme schema is copied from LibraryReader main at commit 6686974383c45c44b7b62b532de5bab5d3af1362. Python checks package integrity and structure; application-level and native rendering validation remain separate.

Initial releases are Cozy Library and Cyber Room, with existing IDs custom.cozy-library and custom.cyber-room. Their version 1.0.0 archives and metadata are published through the build.

## Trust and update protocol

See CATALOG.md and SIGNING.md. Catalog signing is optional and requires explicit client key pinning. The app's per-package trust dialog still applies. Never commit secrets or a private signing key.

## Website deep links

The gallery generates libread://theme/add links with percent-encoded official HTTPS package URL, SHA-256 and exact size from the validated catalog. The cover, title and Open in LibraryReader link all request the same action. The Add repository to LibraryReader link uses libread://theme-repo/add with the official catalog URL. The URL is also selectable and copyable. These links require a compatible native app and registered OS handler; repository registration is not implemented in the current application preview. Browsers cannot reliably detect installed custom protocol handlers. A visible, focused page attempts a normal file download after three seconds; losing focus, navigating, hiding the page or choosing the direct download cancels the timer. This is best effort only: browser prompts and restrictions may prevent automatic fallback, or a slow launch may also trigger a download. Direct Download theme is always available, even without JavaScript. No launch occurs on page load. The workflow tests generated links against the actual catalog and files and exercises the fallback timer with simulated browser events. Actual browser/OS launch behavior still needs manual testing. The catalog sequence must increase whenever published package paths or other catalog data change.

## Optional catalog signing

See [SIGNING.md](SIGNING.md) for offline publisher keys and CI verification. The existing catalog stays unsigned until you intentionally sign it. The site never receives the private signing key.

Licence and attribution details are extracted from validated packages into versioned gallery pages. See [THEME_CREATION.md](THEME_CREATION.md). Do not modify already published archive bytes; use a new version and a compatible application build.
