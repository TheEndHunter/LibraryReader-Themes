# Theme validation and release checklist

[Documentation home](README.md)

Theme tooling and application runtime validation are separate. Validate actual packages using the publisher, then test imports, rendering, accessibility and recovery with the target LibraryReader build. Use disposable libraries and record commit, OS, device, action and observed result. No pending case is implied to pass.

## Publisher

```sh
python -m pip install -r requirements.txt
python scripts/build.py
```

Review generated gallery/index, hashes, licence pages, direct downloads and deep links. The existing Pages workflow validates before deploying main. Use ephemeral keys for test signatures, never a production private key. See [signing](SIGNING.md).

## Application

From the LibraryReader checkout, use its global.json SDK and package pins:

```sh
dotnet build src/LibraryReader.Desktop
dotnet test tests/LibraryReader.Tests.Unit
dotnet test tests/LibraryReader.Tests.Integration
dotnet test tests/LibraryReader.Tests.UI
```

See [application testing](https://github.com/TheEndHunter/LibraryReader/blob/main/docs/TESTING_AND_ASYNC.md). The app's former theme-validation workflow has been removed; do not treat old CI as current evidence. The diagnostic script can collect local build and test logs. Browser, Android and iOS require their matching workloads; iOS needs compatible Xcode. Run manual checks even when compilation and headless tests pass.

## Device matrix

| ID | Host | Procedure | Expected | Result |
|---|---|---|---|---|
| M01 | Windows/Linux/macOS | Import Cozy Library, Cancel at trust prompt, repeat and press Escape/Back | No theme installed/activated, previous selections unchanged | Pending |
| M02 | Native | Import package, Trust and import, import another package | First installs; second requires new approval | Pending |
| M03 | Native | Import manifest-only and icon-only packages; try corrupt or oversized package | No unnecessary trust prompt; invalid files rejected | Pending |
| M04 | Windows | Use Cozy Library for both modes, Save preferences, close and reopen | Same theme, background and chosen variants restored | Pending |
| M05 | Desktop/mobile | Resize and rotate between wide, tall and square viewports | Correct artwork, no clipping of controls or stale images | Pending |
| M06 | Desktop/mobile | Compare grid, list, bars, settings, hover/selected states and audiobook | Artwork visible; labels, cover art, badges and controls readable | Pending |
| M07 | Desktop/mobile | Open gallery and Manage theme for art/plain themes; switch themes repeatedly | Correct independent previews, no missing/disposed bitmap error | Pending |
| M08 | Native | Import trusted licensed TTF/OTF for UI and reader; save/restart; export theme and import on another device | Font renders, references persist, imported package includes assets | Pending |
| M09 | All | Change layout and icon pack, remove selected theme, reset preferences | Correct fallback, independent layers retained as specified | Pending |
| M10 | All | Open comic, EPUB, PDF and audiobook using independent palettes where supported | Reader controls work, page content/progress preserved | Pending |
| M11 | Windows | Play/pause, seek, speed, sleep timer, close/reopen M4B | Correct state, resumed progress, no crash | Pending |
| M12 | All | Scale to 150%, enable high contrast, large targets, hide art and reduce motion | Readable shared controls, no artwork in high contrast, static busy indicators | Pending |
| M13 | All | Navigate with keyboard, touch, mouse Back and screen reader, including prompt | Focus visible, cancel reachable, no interaction behind prompt | Pending |
| M14 | Browser | Import/export manifest/icon package; try binary package; save/reload | Data-only import works; binary assets rejected, preferences retained | Pending |
| M15 | Native | Cancel during asset import, close during prompt, repeat startup and shutdown | No unintended activation, pending references released; valid cached files may remain | Pending |
| M16 | All | Smoke test library selection, categories, downloads, backups, tracking and sync with disposable data | No regression to core workflows | Pending |


## Repository and licensing acceptance

With an isolated test publisher, explicitly trust its catalog and independently pin an ephemeral signing key. Install a licensed theme, publish a higher compatible signed release, review update, save/restart and roll back offline. Verify original notice bytes, attribution, source links, selected variants and local-edit protection. Reject missing/wrong signatures, replay, altered hashes, incompatible packages, unsafe URLs and malformed licence entries. Check opt-in update throttling, removal of trust and no unintended network access. Rotate the test key only with explicit approval. Verify grouped variants, single-choice selector hiding, one-sided palette behavior, and legacy AMOLED/Midnight fallback before/after installing replacements. Test centered navigation and responsive library reflow.

## Evidence and release gates

Historical app run [52367259323](https://github.com/TheEndHunter/LibraryReader/actions/runs/52367259323) reported desktop/test and Android/browser build successes at its own commit, with iOS blocked by SDK/Xcode mismatch. Later jobs reported failures without accessible logs; neither result validates the latest source. Previous package checks and user confirmation of the trust prompt are limited observations. Record fresh results before release; mobile font registration, native picker behavior, accessibility and real signed catalog flows remain manual gates. The documentation migration does not run the app or publish a new catalog.

## Collection regression checks

Use ThemeBuilder 2.4+ and the matching publisher checkout. Run `python -m unittest -v test_theme_pack_builder` in the source workspace, then a strict `--collection Doki --dry-run` with the actual minimum compatible app version. Confirm all 70 character source folders are discovered and all 88 variants are preserved. Repeat with `--src Doki` and `--theme Doki/Franxx/ZeroTwo`. Validate root-level themes, pending output reconciliation and duplicate IDs; do not overwrite published versions.

In a disposable publisher checkout, stage successful packages, run `python scripts/build.py`, `python -m unittest discover -s tests -p 'test_*.py'` and `node --test tests/launch.test.cjs`. Check generated collection sections, collections.json, signed index metadata, both canonical and compatibility download URLs (identical bytes and hashes), individual deep links and the two starter templates in theme-starter.zip. Reject traversal, links, unknown/orphan packages and changes to historical collection paths. Test older app catalog parsing and updated app reviewed nested downloads, invalid paths, wrong hash/length/ID/version, and light-only/dark-only preferences on real targets. Test bundle import in a bundle-capable build. These are procedures, not completed validation results.

Validate `--collection Doki/Franxx`, ancestor selection, nested paths, conflicting prefix metadata, traversal, bundle contents and unchanged compatibility aliases. Verify the root bundle includes all descendants exactly once and each show bundle includes only that show's latest packages. Verify ordinary collection ZIP files, links and metadata are absent, while the creator starter ZIP remains available.

For ThemeBuilder 2.5.1, verify the starter ZIP's root build_theme_pack.py matches the pinned source and reports the expected version. Exercise a mixed success/failure run in a disposable workspace: successful backup paths from that invocation disappear at completion, failed stages and failed promotion backups remain, old unknown backups are untouched, and live publish/review match the last successful transaction. Check that cleanup errors only warn and that dry runs do not change existing output.

For v1 bundle generation, validate exact member archive bytes/hash/size and manifest identity, case-insensitive duplicates, deterministic ordering, parent and subcollection membership, external dependency notes, 128-member and 96 MiB bounds, and unchanged individual deep links. Bundle metadata in collections.json is presentation only. Run the application reader/import tests separately; package hashes are not signatures.
