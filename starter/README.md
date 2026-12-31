# Theme source starter (ThemeBuilder 2.5.1)

This is a source folder, not an installable theme or a complete repository. For a standalone theme, rename the folder and place it beside the actual `build_theme_pack.py` in a separate workspace. For a collection member, keep it beneath the marked collection folder and follow that folder's README. Do not publish the placeholders.

1. Edit manifest.json: replace the placeholder ID, name and Your name; set a stable numeric version and design settings.
2. Replace the empty extensionless LICENSE with the actual complete licence text you have permission to distribute. Set the real identifier in LICENSING.json (NOASSERTION is a placeholder, not a grant). If the actual file declares an identifier, it must agree. Do not invent a licence.
3. Fill ATTRIBUTION.md with actual creator/upstream credits, including modifications; for original work, state the actual creator. Add real source objects and optional document scopes to LICENSING.json as needed. The document text belongs only in the files. Remove unused empty notice files; the strict workflow requires real licence and attribution evidence.
4. Add release notes under the matching version in CHANGELOG.md. Add optional PNG artwork in backgrounds/ and update its content hashes in manifest.json.
5. From the workspace, install the trusted separate publisher checkout's requirements and confirm the script name:

```powershell
python -m pip install -r ../LibraryReader-Themes/requirements.txt
python build_theme_pack.py --version
python build_theme_pack.py --help
python build_theme_pack.py --workspace . --repo "../LibraryReader-Themes" --min-app-version YOUR_COMPATIBLE_VERSION --strict-source-metadata --non-interactive --dry-run --debug
```

Replace YOUR_COMPATIBLE_VERSION with the actual compatible importer release. Remove --dry-run only after validation. For a single theme use --theme with its folder name. Keep the source files; copy only validated publish/ output into the publisher checkout, follow its signing instructions if applicable, run python scripts/build.py there, and review the results before committing.

The optional external regression suite must be named test_theme_pack_builder.py, not build_theme_pack.py. Run it separately with python -m unittest -v test_theme_pack_builder. The starter ZIP includes build_theme_pack.py once at its root. The optional tests are available separately from ThemeBuilder.

Full author and independent repository instructions: https://github.com/TheEndHunter/LibraryReader-Themes/blob/main/THEME_CREATION.md

For large licences and artwork, use ThemeBuilder 2.3 or newer, this updated publisher and a matching application build. Limits: 64 KiB per licence, 128 KiB combined, 512 KiB manifest, 16 unique PNGs up to 3840 × 3840 and 64 MiB each, 96 MiB archive and expanded ZIP contents. Never truncate legal notices. Do not publish expanded catalog entries until client compatibility is addressed.

For nested collections use ThemeBuilder 2.5.1 or newer with the collection-aware publisher. The starter archive also includes a CollectionStarter folder containing collection.json and two blank direct member themes and a marked series with one nested character theme. Choose which template you need; do not copy unused examples into the build workspace. Each member needs a distinct stable ID, its own licence, credits and changelog. See the collection README and full creator guide for setup and selection commands.

### Transaction cleanup

ThemeBuilder 2.5.1 removes successful `.themebuilder-backup-*` directories created during the current run once processing ends, even if another theme failed. Failed or interrupted real transaction stages and recovery backups are preserved. Earlier backup directories are not automatically deleted because their recovery status is unknown. A cleanup warning does not invalidate the committed `publish/` and `review/`. Dry runs do not change those outputs. Inspect any retained recovery files before manually removing them.

The starter also includes build_theme_bundle.py for creating unsigned installable bundles from complete validated .lrthemepack files. See the collection README and theme creation guide. This is separate from the normal per-theme transaction and requires a bundle-capable publisher checkout and app.
