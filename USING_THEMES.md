# Using themes in LibraryReader

[Documentation home](README.md) · [Theme gallery](https://theendhunter.github.io/LibraryReader-Themes/)

## Choose your appearance

Open Settings → Appearance. Light, Dark or System controls the current appearance mode; the preferred light and dark palettes are separate. System follows the available platform accent. The built-in Base palette is the fallback. AMOLED and Midnight are separately installable packages; old saved IDs resolve to their replacements if installed, otherwise fall back safely.

Installed theme cards preview their own colours and available artwork. Choose Theme Default or a named variant group; paired light/dark variants appear together, not as duplicate children. A selector is hidden when only one top-level choice exists. Use for light or Use for dark applies a compatible variant; Use theme applies both only if supported. The active indicator shows the effective theme, not merely whether both preferences match. Save preferences to retain choices across restarts.

## Install from the official gallery or another repository

1. Open the [gallery](https://theendhunter.github.io/LibraryReader-Themes/) and select a theme, or add the public HTTPS catalog URL in Appearance → Theme sources.
2. Explicitly trust the exact repository URL, refresh the catalog, then review a compatible package and its release notes. Gallery deep links open a review, not silent installation. Use direct Download and local import if the OS protocol handler is unavailable.
3. Review any artwork/font trust prompt. Cancel leaves existing selections unchanged; approval covers only that package.
4. Save preferences when satisfied. A source can be removed without removing installed themes.

No source is trusted by default, including the official gallery. Signing, key pinning, reviewed updates, local edits and recovery are explained in [Catalog protocol](CATALOG.md).

## Local packages and editing

Import .lrtheme JSON, .lriconpack JSON or .lrthemepack ZIP through Appearance. Install custom parents first. Built-ins are read-only; create a child to customize. A required parent cannot be removed while another installed definition depends on it. Remove installed themes with confirmation; shared assets may remain cached.

Manage theme opens the editor. Load a draft, edit shared/variant values, inheritance, accent policy, fonts, metrics, glyphs or artwork, then Install / apply. Advanced editing enables raw JSON for platform overrides. Export selected writes the installed manifest; Export editor writes the draft; Export theme package includes directly referenced assets and the active imported icon pack. Export icon pack writes the selected imported pack. Parent dependencies and unrelated preferences are separate. See [creator guide](THEME_CREATION.md) and [package format](THEME_PACKAGES.md).

## Independent layers and accessibility

Choose an independent layout, icon pack and palettes for comic/webtoon, text, PDF and audiobook readers. Follow active theme uses the app palette; reader-local text typography and page colours retain precedence. Independent reader palettes use the current appearance mode and change semantic brushes without recreating sessions.

General → Accessibility offers text scaling (100, 110, 125, 150%), high contrast, larger touch targets, hide artwork and reduced busy-indicator motion. High contrast overrides resolved semantic colours and suppresses artwork without rewriting installed definitions. Large targets aim for 44 DIP in common controls; fixed layouts, popups and native controls need device checks. These features are not accessibility certification.

## Platform limits and persistence

Native hosts can import trusted app-local TTF/OTF and PNG assets. Compatible browser preview builds also support persistent binary theme assets and a separate browser repository transport; see the browser preview notes below. Native mobile font registration, pickers and rendering require device testing. No executable theme content or external asset URLs are accepted. Preferences and installed definitions are device-local, separate from catalog backups/sync. Save explicitly; Restore defaults resets choices while retaining installed definitions.

If a theme or variant is unavailable, select Base/System or another compatible theme. Missing artwork/font falls back to the ordinary appearance. Do not disable validation to force an incompatible package. For suspected failures use a disposable profile and the [validation checklist](VALIDATION.md).

## Updates and recovery

Refresh a trusted source to inspect available versions. Optional startup/periodic checks are off by default; save the setting to opt in. They report reviewable updates, never auto-install packages. Updates verify compatibility, integrity, provenance and local edits before replacement; review the package and any asset trust prompt. A locally edited definition must not silently be replaced; use the available keep-copy/review actions. Linked installations retain recovery metadata for reviewed offline rollback where available. Removing trust stops source checks, not the use of already installed packages.

See [Catalog protocol](CATALOG.md) for signatures, replay protection, adoption and key rotation. For licence notices, select the installed theme and open its offline licence viewer; source links open only on explicit request.

## Theme asset maintenance (compatible app builds)

Appearance includes native theme asset usage and reviewed removal of unused backgrounds/fonts. Save any theme removals first; installed parent and variant definitions, saved preferences, rollback records, direct font selections and current drafts protect referenced assets. Select one unreferenced asset and explicitly confirm permanent deletion. Invalid drafts or mismatched hashes prevent deletion. Unknown files are retained. Loaded font collections may remain in memory until restart. Browser asset cleanup is still a separate follow-up.


## Back up and restore your appearance (compatible application builds)

Appearance / Appearance backup and restore exports a `.lrappearance` archive of the current installed appearance, including unsaved selection changes, light/dark variants, independent layout and reader palettes, icon packs, typography, accessibility settings, and every font/background referenced by an installed definition or direct font selection. Custom parent definitions are included. Licensing notices remain in their manifests. The archive is separate from library/catalog backups and individual theme packages.

Use **Export appearance…** before replacing your configuration. On the destination, choose **Review appearance archive…**, review the replacement summary, explicitly confirm and select **Restore appearance**. Save preferences to persist the result. The archive is validated before application: unknown entries, missing/circular parents, invalid selections, missing/unreferenced assets and changed content hashes are rejected. Existing physical assets are not deleted or overwritten. If an asset import fails, already imported content-addressed files can remain for later inspection; appearance selections are not applied until all imports succeed.

The format is bounded to 96 MiB compressed and expanded, and the normal installed asset limits still apply. Browser preview builds with initialized appearance storage can restore archives containing supported fonts and backgrounds. Older builds or a failed storage initialization can restore asset-free archives only. Unreferenced cached files, editor drafts, device-specific repository trust/pinned keys and rollback provenance, library data and other settings are not exported. Existing local trust is retained; a changed or removed linked theme loses its local version/rollback assertion. Review and trust publishers separately on a new device. The archive is not a publisher signature. Only share archives containing artwork and fonts that you have permission to redistribute.

## Browser theme parity (preview; LibraryReader PR #64)

Compatible browser builds mirror validated theme files into a temporary runtime filesystem for the existing Avalonia image and font resolvers. Durable files are stored separately in IndexedDB (LibraryReaderAppearance), not in the publication database or application shell cache. Imports, package review and appearance archive restore use the same asset identities and validation as native hosts. Browser storage requires a secure context (HTTPS or localhost) for SHA-256 verification. The browser appearance store permits at most 16 standalone fonts and 64 PNG backgrounds, up to 96 MiB combined. Per-file limits remain 8 MiB for a font and 64 MiB for an image; the existing PNG dimension and format restrictions remain. Browser quota and eviction policies also apply. Reload after changing assets in another tab; native theme asset deletion does not operate on the browser store. Browser font parsing, rendering, restart persistence and accessibility still require actual browser validation.

The Repositories tab is available on compatible browser builds. Add and explicitly trust a catalog, refresh it, review a compatible release and approve any bundled binary assets. The browser transport requires HTTPS, normal DNS hostnames, CORS-enabled responses, no redirects or credentials, bounded response sizes and a 45-second timeout. Unlike the native transport, it cannot verify resolved IP addresses or pin DNS; it relies on browser network security and CORS. Exact package size/hash, publisher pin, catalog sequence and review rules are unchanged. If the browser cannot verify a pinned signature, refresh must fail rather than accept unsigned data. Signed-catalog browser acceptance is pending. Browser repository checks only run while the app is open, according to the existing opt-in policy.

Published binary-asset releases retain conservative native-only host declarations until browser acceptance is complete and a suitable minimum app version can be published. Data-only compatible releases can be installed from a browser catalog; trusted local packages and appearance archives can exercise browser binary assets in the meantime. Older preview builds must not be advertised as compatible merely because the new code has been committed.

## Installing a theme with a custom parent

The gallery identifies required parent theme IDs in installation order. Trust and refresh the catalog, install each parent separately, then review and install the child. Parent packages contain their own assets and licence notices. A bundled icon pack is installed through the existing package import and can be selected independently. The catalog does not install dependencies automatically or pin their versions; review parent updates as well as child updates.

## Browse collections

The gallery can group themes (for example, Doki) into expandable collections. Open a collection and select an individual character theme. Download gives the ordinary `.lrthemepack`; Open in LibraryReader uses a reviewed catalog link. Collection-aware builds show the collection name in repository rows and can download from the nested canonical path. Existing builds use the compatible flat URL. A collection does not automatically install all members or switch your active theme. Each theme may provide light, dark or both appearances. Bundle-capable builds support reviewed installation of new compatible collection members. A dedicated Theme Browser remains future work.

Nested series are displayed beneath their parent collection. Download theme bundle obtains all latest individual packages in that group (including descendants), subject to bundle limits. Import the `.lrthemebundle` in a compatible app. Individual downloads and reviewed deep links remain available; ordinary collection ZIPs are no longer generated.

### Install a collection or bundle (preview)

In a bundle-capable app, select a repository collection or series, choose Review collection install, confirm the download and then review the downloaded members before installing. Only new compatible members are selected; existing themes and incompatible members are skipped. To install offline, download the installable theme bundle from the gallery and choose Import theme with the .lrthemebundle file. Until independent package signature verification is integrated, local unsigned bundles require Allow untrusted theme sources in Settings; the default is to reject them. Repository collection installs follow current publisher trust and must recheck it before commit. Existing themes are not overwritten or automatically activated. Install missing external parents first and save preferences afterwards. Older app builds should continue using individual downloads. If a group exceeds bundle limits, select a smaller subcollection or individual packages. Bundle hashes do not replace the app's publisher trust system.

Use **Open collection in LibraryReader** to select a root or series directly from the website in a collection-link-capable app. Add and refresh the repository first. The link does not automatically contact an unknown repository or install anything; the normal download and import reviews apply. The separate `.lrthemebundle` link remains available for offline imports.
