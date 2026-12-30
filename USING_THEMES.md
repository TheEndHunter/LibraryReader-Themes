# Using themes in LibraryReader

[Documentation home](README.md) · [Theme gallery](https://theendhunter.github.io/LibraryReader-Themes/)

## Choose your appearance

Open Settings → Appearance. Light, Dark or System controls the current appearance mode; the preferred light and dark palettes are separate. System follows the available platform accent. The built-in Base palette is the fallback. AMOLED and Midnight are separately installable packages; old saved IDs resolve to their replacements if installed, otherwise fall back safely.

Installed theme cards preview their own colours and available artwork. Choose Theme Default or a named variant group; paired light/dark variants appear together, not as duplicate children. A selector is hidden when only one top-level choice exists. Use for light or Use for dark applies a compatible variant; Use theme applies both only if supported. The active indicator shows the effective theme, not merely whether both preferences match. Save preferences to retain choices across restarts.

## Install from the official gallery or another repository

1. Open the [gallery](https://theendhunter.github.io/LibraryReader-Themes/) and select a theme, or add the public HTTPS catalog URL in Appearance → Theme sources.
2. Explicitly trust the exact repository URL, refresh the catalog, then review a compatible package and its release notes. Gallery deep links open a review, not silent installation. Use direct Download and local import if the OS protocol handler is unavailable.
3. Review any native artwork/font trust prompt. Cancel leaves existing selections unchanged; approval covers only that package.
4. Save preferences when satisfied. A source can be removed without removing installed themes.

No source is trusted by default, including the official gallery. Signing, key pinning, reviewed updates, local edits and recovery are explained in [Catalog protocol](CATALOG.md).

## Local packages and editing

Import .lrtheme JSON, .lriconpack JSON or .lrthemepack ZIP through Appearance. Install custom parents first. Built-ins are read-only; create a child to customize. A required parent cannot be removed while another installed definition depends on it. Remove installed themes with confirmation; shared assets may remain cached.

Manage theme opens the editor. Load a draft, edit shared/variant values, inheritance, accent policy, fonts, metrics, glyphs or artwork, then Install / apply. Advanced editing enables raw JSON for platform overrides. Export selected writes the installed manifest; Export editor writes the draft; Export theme package includes directly referenced assets and the active imported icon pack. Export icon pack writes the selected imported pack. Parent dependencies and unrelated preferences are separate. See [creator guide](THEME_CREATION.md) and [package format](THEME_PACKAGES.md).

## Independent layers and accessibility

Choose an independent layout, icon pack and palettes for comic/webtoon, text, PDF and audiobook readers. Follow active theme uses the app palette; reader-local text typography and page colours retain precedence. Independent reader palettes use the current appearance mode and change semantic brushes without recreating sessions.

General → Accessibility offers text scaling (100, 110, 125, 150%), high contrast, larger touch targets, hide artwork and reduced busy-indicator motion. High contrast overrides resolved semantic colours and suppresses artwork without rewriting installed definitions. Large targets aim for 44 DIP in common controls; fixed layouts, popups and native controls need device checks. These features are not accessibility certification.

## Platform limits and persistence

Native hosts can import trusted app-local TTF/OTF and PNG assets; browser supports data-only manifests/icon packs but not native binary assets or the native repository transport. Native mobile font registration, pickers and rendering require device testing. No executable theme content or external asset URLs are accepted. Preferences and installed definitions are device-local, separate from catalog backups/sync. Save explicitly; Restore defaults resets choices while retaining installed definitions.

If a theme or variant is unavailable, select Base/System or another compatible theme. Missing artwork/font falls back to the ordinary appearance. Do not disable validation to force an incompatible package. For suspected failures use a disposable profile and the [validation checklist](VALIDATION.md).

## Updates and recovery

Refresh a trusted source to inspect available versions. Optional startup/periodic checks are off by default; save the setting to opt in. They report reviewable updates, never auto-install packages. Updates verify compatibility, integrity, provenance and local edits before replacement; review the package and any asset trust prompt. A locally edited definition must not silently be replaced; use the available keep-copy/review actions. Linked installations retain recovery metadata for reviewed offline rollback where available. Removing trust stops source checks, not the use of already installed packages.

See [Catalog protocol](CATALOG.md) for signatures, replay protection, adoption and key rotation. For licence notices, select the installed theme and open its offline licence viewer; source links open only on explicit request.

## Theme asset maintenance (compatible app builds)

Appearance includes native theme asset usage and reviewed removal of unused backgrounds/fonts. Save any theme removals first; installed parent and variant definitions, saved preferences, rollback records, direct font selections and current drafts protect referenced assets. Select one unreferenced asset and explicitly confirm permanent deletion. Invalid drafts or mismatched hashes prevent deletion. Unknown files are retained. Loaded font collections may remain in memory until restart. Browser theme asset storage and complete appearance backups are separate follow-ups.


## Back up and restore your appearance (compatible application builds)

Appearance / Appearance backup and restore exports a `.lrappearance` archive of the current installed appearance, including unsaved selection changes, light/dark variants, independent layout and reader palettes, icon packs, typography, accessibility settings, and every font/background referenced by an installed definition or direct font selection. Custom parent definitions are included. Licensing notices remain in their manifests. The archive is separate from library/catalog backups and individual theme packages.

Use **Export appearance…** before replacing your configuration. On the destination, choose **Review appearance archive…**, review the replacement summary, explicitly confirm and select **Restore appearance**. Save preferences to persist the result. The archive is validated before application: unknown entries, missing/circular parents, invalid selections, missing/unreferenced assets and changed content hashes are rejected. Existing physical assets are not deleted or overwritten. If an asset import fails, already imported content-addressed files can remain for later inspection; appearance selections are not applied until all imports succeed.

The format is bounded to 96 MiB compressed and expanded, and the normal installed asset limits still apply. Browser builds without native theme asset support can restore asset-free archives only. Unreferenced cached files, editor drafts, device-specific repository trust/pinned keys and rollback provenance, library data and other settings are not exported. Existing local trust is retained; a changed or removed linked theme loses its local version/rollback assertion. Review and trust publishers separately on a new device. The archive is not a publisher signature. Only share archives containing artwork and fonts that you have permission to redistribute.
