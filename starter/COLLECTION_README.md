# Collection source starter (ThemeBuilder 2.5.1)

This is an optional source template, not a theme bundle or installable archive. The ZIP also contains a separate ThemeStarter folder. Copy only the template(s) you intend to complete into the workspace, beside build_theme_pack.py included at the ZIP root.

1. Rename CollectionStarter to a unique portable collection ID, for example MyCollection. Edit collection.json so id exactly matches that folder. Keep schemaVersion 1; set the display name and optional description.
2. Rename ExampleTheme, SecondTheme, SeriesStarter and ExampleCharacter as desired; update the series marker ID to match the renamed series folder; duplicate or remove member folders as needed. Keep a manifest.json and the other source files in each. You may use ordinary series/grouping subdirectories, but nested collection.json files mark subcollections (up to two levels below the root).
3. Replace each placeholder ID, name and author in its manifest. IDs must be globally unique, including standalone themes. Preserve only the appearances you provide; set matching default variants. Complete each member's licence, attribution and versioned changelog. Do not distribute placeholders or rely on a collection-wide licence.
4. Install requirements in a separate trusted collection-aware LibraryReader-Themes checkout. From the workspace run:

```powershell
python -m pip install -r ../LibraryReader-Themes/requirements.txt
python build_theme_pack.py --version
python build_theme_pack.py --workspace . --repo "../LibraryReader-Themes" --collection MyCollection --min-app-version YOUR_COMPATIBLE_VERSION --strict-source-metadata --non-interactive --dry-run
```

Replace MyCollection and YOUR_COMPATIBLE_VERSION. Use --theme MyCollection/ExampleTheme for one direct member, --collection MyCollection/SeriesStarter for one series, or --src MyCollection for all members. Omit selection options to build all standalone themes and marked collections. Remove --dry-run only after checking the results. Copy validated publish/ into the separate publisher checkout, not the source folders or review/. Collection packages stage under publish/packages/MyCollection/; release histories remain under publish/releases/. Existing releases are immutable. Follow the publisher signing instructions, then run python scripts/build.py and its tests. The site groups members and emits compatible individual package URLs.

Collection metadata does not alter member palettes, runtime inheritance or assets. No bundle import or automatic bulk installation is implemented.

Full instructions: https://github.com/TheEndHunter/LibraryReader-Themes/blob/main/THEME_CREATION.md

### Series subcollections (ThemeBuilder 2.5+)

Create `Doki/Franxx/collection.json` with schemaVersion 1, id `Franxx`, name `Darling in the Franxx` and optional description. Put character folders below it, e.g. `Doki/Franxx/ZeroTwo/manifest.json`. The root `Doki/collection.json` remains required. Select all descendants with `--collection Doki`, one show with `--collection Doki/Franxx`, or one character with `--theme Doki/Franxx/ZeroTwo`. The builder stages `packages/Doki/Franxx/` and keeps the existing flat release-history files. The generated gallery has nested sections and installable .lrthemebundle downloads for eligible groups. Use a bundle-capable app to import the bundle, or download individual packages. Do not change a published release's path or metadata.

### Transaction cleanup

ThemeBuilder 2.5.1 removes successful `.themebuilder-backup-*` directories created during the current run once processing ends, even if another theme failed. Failed or interrupted real transaction stages and recovery backups are preserved. Earlier backup directories are not automatically deleted because their recovery status is unknown. A cleanup warning does not invalidate the committed `publish/` and `review/`. Dry runs do not change those outputs. Inspect any retained recovery files before manually removing them.

## Installable bundles

The collection-aware publisher generates .lrthemebundle downloads for eligible collections and series from their validated latest releases. This replaces ordinary collection ZIP downloads; the creator starter ZIP is unchanged. Individual packages retain their own IDs, versions, licences and assets. A bundle-capable app reviews new members together without overwriting or automatically activating installed themes. See the theme creation guide and package format for limits. No signing keys are required to build an unsigned preview bundle.

Use the included build_theme_bundle.py with `--repo ../LibraryReader-Themes --name "My collection" --directory publish/packages/MyCollection --out MyCollection.lrthemebundle --dry-run` to validate a manual bundle. Select `--collection MyCollection/SeriesStarter` instead of `--directory` for the latest already-published releases. Remove --dry-run to write a new file. Keep it outside publish/.

For local mixed or icon-only bundles, use the included builder with `--icons Custom.lriconpack` alongside a theme selection or on its own. Requires a v2-capable app. The icon format has no release version or embedded licence document; ensure you have permission before sharing. Website collection bundles remain theme-only.
