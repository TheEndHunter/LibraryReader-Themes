# LibraryReader Themes

The official theme collection and documentation for [LibraryReader](https://github.com/TheEndHunter/LibraryReader), a local-first, cross-platform reading application.

**[Browse the theme gallery](https://theendhunter.github.io/LibraryReader-Themes/)** · [Using themes](USING_THEMES.md) · [Create a theme](THEME_CREATION.md) · [Publish and sign](#publishing)

> Development preview. The documentation describes the current application and publisher source, not a fully validated release.

## Get started

Open the gallery, choose a theme, and use **Open in LibraryReader** or download the package for manual import. Alternatively, register the official catalog in LibraryReader under Settings → Appearance → Theme sources:

```text
https://theendhunter.github.io/LibraryReader-Themes/index.json
```

Review and explicitly trust the repository, then refresh it and choose a compatible release. No repository is trusted by default. Packages containing native fonts or artwork require separate per-package approval. See [Using themes](USING_THEMES.md) for selection, variants, updates, rollback and troubleshooting.

## Documentation

| Guide | Purpose |
|---|---|
| [Using themes](USING_THEMES.md) | Install, choose, customize, update and remove themes |
| [Theme creation](THEME_CREATION.md) | File-first starter, external ThemeBuilder, roles, variants and publishing |
| [Runtime package format](THEME_PACKAGES.md) | App validation, asset budgets, licensing and inheritance |
| [Layout and icon reference](LAYOUT_AND_ICONS.md) | Responsive geometry, independent layers and restricted SVG |
| [Catalog protocol](CATALOG.md) | Repository format, links, compatibility and trust |
| [Catalog signing](SIGNING.md) | Offline signing, verification and rotation |
| [Validation checklist](VALIDATION.md) | App, publisher and device acceptance |

## Collection

The repository includes AMOLED, Midnight, Solarized, Catppuccin, Dracula, Gruvbox, Nord, Cyberpunk, Rosé Pine, Cozy Library and Cyber Room release histories. The [gallery](https://theendhunter.github.io/LibraryReader-Themes/) is the source for published versions, previews, package downloads and attribution. AMOLED and Midnight are now separate packages; LibraryReader retains System and its built-in Base fallback.

## Repository layout

| Path | Contents |
|---|---|
| packages/ | Immutable, versioned .lrthemepack archives; optional collection subfolders |
| releases/ | Per-theme release history, exact sizes and SHA-256 hashes |
| schemas/ | Publisher catalog, release, source and theme schemas |
| starter/ | Editable standalone and collection source templates and a pinned ThemeBuilder script (not installable themes) |
| scripts/ | Static gallery build, validation and signing tools |
| source.json | Stable source identity, sequence and generation timestamp |

## Publishing

1. Create or export a validated package using the [creator guide](THEME_CREATION.md). Preserve its manifest ID and only distribute artwork/fonts/notices you have rights to redistribute.
2. Add a new stable numeric release, e.g. 1.0.0, at `packages/<id>_<version>.lrthemepack` or `packages/<collection-id>/<id>_<version>.lrthemepack` with matching collection release metadata. Use ThemeBuilder 2.5+ for nested collections. Do not alter previously published archives.
3. Append its exact size, SHA-256, minimum compatible application version, author, license and changelog to `releases/<id>_Releases.json`. Advance source.json sequence and UTC generatedAt whenever index bytes change.
4. Run the local validation/build. If signing is enabled, use the [offline signing workflow](SIGNING.md) before building.
5. Review and push to main. GitHub Pages uses the existing **Validate and publish themes** Actions workflow; pull requests validate without deploying. In Settings → Pages select GitHub Actions. Generated _site output is not committed.

```sh
python -m pip install -r requirements.txt
python scripts/build.py
python -m http.server --directory _site 8000
```

The publisher accepts manifest packages with built-in or published custom parents, up to 16 validated PNG backgrounds, up to two content-addressed standalone TTF/OTF fonts (with bundled redistribution licence documents), and supported licence documents. Font and artwork packages retain native-only catalog declarations pending validation of the browser theme preview. Compatible newer application builds can test local imports; see [using themes](USING_THEMES.md#browser-theme-parity-preview-libraryreader-pr-64). Bundled restricted SVG icon packs and published custom-parent dependency graphs are supported. Install parents first; catalog v1 does not automatically download or pin parent versions. The expanded runtime limits require compatible application builds; do not infer compatibility from an unchanged preview version alone.

For an independent repository, follow the [independent repository guide](THEME_CREATION.md#creating-your-own-independent-theme-repository); adapt the hard-coded official Pages origin first.

## Trust and licensing

The catalog may be unsigned or signed with an explicitly pinned publisher key. SHA-256 alone is integrity, not identity or a licence grant. Keep private keys offline. Each package has its own declared licence and attribution; the collection does not grant blanket rights to all assets. See [catalog trust](CATALOG.md) and [signing](SIGNING.md).

Application code, its authoritative runtime schemas and test fixtures remain in [LibraryReader](https://github.com/TheEndHunter/LibraryReader). This repository is the home of theme user, creator and publisher documentation.

CI checks published release records and archive bytes against the PR base or previous main commit. Existing releases cannot be rewritten or removed; publish a new version and advance the catalog sequence. Enable required status checks and prohibit force pushes in repository settings to enforce this across normal publication history. The guard does not protect against administrators bypassing CI or historical rewrites outside the configured checks.

Parent dependency graphs are checked against the latest published definitions, including dependencies of retained older releases. Browser host compatibility is inherited conservatively from all parents. Icon validation is deliberately stricter than the runtime geometry parser: control points must remain in the publisher envelope, and XML declarations/comments/entities are not accepted. The app remains the final rendering validator.

### Theme collections

Collection releases live under `packages/<collection-path>/` while standalone packages remain flat. The generated gallery groups members and retains compatible individual app links. See [Catalog protocol](CATALOG.md) for immutable release metadata, canonical paths and compatibility aliases.

### Series subcollections (ThemeBuilder 2.5+)

Create `Doki/Franxx/collection.json` with schemaVersion 1, id `Franxx`, name `Darling in the Franxx` and optional description. Put character folders below it, e.g. `Doki/Franxx/ZeroTwo/manifest.json`. The root `Doki/collection.json` remains required. Select all descendants with `--collection Doki`, one show with `--collection Doki/Franxx`, or one character with `--theme Doki/Franxx/ZeroTwo`. The builder stages `packages/Doki/Franxx/` and keeps the existing flat release-history files. The generated gallery has nested sections and ordinary ZIP downloads for each group. Extract an ordinary ZIP and import individual packages, or use the generated .lrthemebundle with a bundle-capable app. Do not change a published release's path or metadata.

### Starter builder snapshot

The generated theme-starter.zip contains ThemeBuilder 2.5.1 at its root. The version-controlled script is copied verbatim from ThemeBuilder commit `5f40976f74efc88b2a0e7bc7fcdf814430408ee6` (backup cleanup PR #46). Refresh the pinned snapshot and update the starter version regression check whenever the builder is updated; do not fetch mutable executable code during site generation. The script requires a separate trusted publisher checkout and its Python dependencies. Successful transaction backups from the current run are removed automatically; failed or interrupted transactions remain available for recovery. Earlier unknown backup folders are not swept.

### Installable theme bundle preview

Eligible collection and series pages also offer a generated .lrthemebundle, distinct from the ordinary collection ZIP. It contains complete latest packages with a bounded member manifest and hashes. No immutable individual release or signed catalog bytes are changed. See [format](THEME_PACKAGES.md) and [using themes](USING_THEMES.md). Requires a bundle-capable app build; current compatibility testing remains pending.
