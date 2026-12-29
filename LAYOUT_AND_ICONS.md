# Layout, icons and independent layers

[Documentation home](README.md)

This revision extends theme v1 additively. Existing theme documents and preferences do not require migration. All new attributes may be specified in the shared, named variant, platform or variant-platform scope. The existing visual editor edits shared and named variant values; platform overrides remain available in advanced JSON. A child inherits its parent's overrides unless it specifies its own value.

| Metric | Default | Range |
|---|---:|---:|
| library.cardWidth | 116 | 80–260 DIP |
| library.coverHeight | 128 | 96–320 DIP |
| library.cardGap | 6 | 0–24 DIP |
| density.percent | 100 | 75–150 percent |
| cornerRadius.section | 8 | 0–32 DIP |
| icon.strokeTenths | 15 | 5–40 (0.5–4.0 viewBox units) |
| icon.formatSize | 32 | 16–48 DIP |

Card height is cover height plus the existing 52 DIP text/padding allowance. LibraryGridLayout computes columns from the actual scroll-content viewport width after scrollbar and shell chrome. The former 12-column cap is removed (a defensive 256-column bound remains for unrealistic viewports). The theme card width is the preferred minimum at normal widths; leftover space is distributed evenly across the row at the theme's horizontal gap. Cover height and vertical spacing still follow the theme. Partial last rows use the same slot widths as full rows; on very narrow viewports cards shrink instead of being clipped. Virtualized rows remain in place, and a resize within the same column count only rearranges their children. Theme switching reprojects rows at the last measured viewport width. Format navigation is centered when it fits and retains horizontal scrolling on compact screens. Tiles use an 84 DIP minimum width, 2 DIP spacing, 4 × 5 DIP padding and 4 × 2 DIP category-button padding. Category menus expose the matching format's categories; All formats lists shared categories. Startup destination is an independent application preference, not a theme setting. Back and Forward use icon-only buttons with action-name tooltips and existing shortcuts/accessibility labels.

Density scales shared SectionCard, EntryCard, CompactAction, PrimaryAction, DangerAction, SettingsLink, navigation and reader chrome padding/margins, not every individual control or page-local spacing. Explicit local values take precedence. Media dimensions and the audiobook controls' minimum target size do not scale with density.

Optional `colors.icon.accent` overrides Icon.accentColours independently of the effective application accent. When absent from the resolved inheritance chain, icons follow the effective accent, including the system accent on opt-in themes. Removing an explicit value restores inheritance; it does not clear a parent's override. The global icon stroke resource scales bundled SVG strokes, retaining their relative weights; format icon slots and fallback glyphs follow icon.formatSize. Native controls still use the existing Fluent2 application accent.

See the [spacious example](https://github.com/TheEndHunter/LibraryReader/blob/main/docs/examples/reader-spacious.lrtheme) and [package format](THEME_PACKAGES.md). Verify reflow, large fonts, narrow views and theme switching on target hosts.

### Centered navigation and library controls

The shared route header (Back, Forward and page title), format selector, category strip, library search/sort/view/action toolbar, status text and bottom navigation are centered. Format navigation retains horizontal scrolling; each tile has its own Categories menu. The search/action toolbar wraps when necessary. The bottom navigation uses five equal-width slots within a centered group up to 600 DIP wide, with horizontal scrolling available if the labels cannot fit. Status and cancel-operation controls remain available, and the progress indicator retains the full footer width. The publication grid itself continues filling the entire available viewport. Settings side navigation and reader controls are unchanged.

## Independent layers and icon packs

Appearance / Themes now includes an independent layout selector and an icon pack selector. The light/dark theme and variant determine the palette, fonts, glyphs and icon colour/stroke settings. Selecting another layout theme overlays its resolved non-icon metrics, using that theme's default variant for the current appearance and current platform. No palette, accent policy, font-family or glyph values are copied. Follow active theme preserves the old behaviour. A removed or missing layout theme falls back to the active theme.

Icon packs replace artwork for the 64 registered SVG roles (40 original roles plus 24 media-status roles) independently of the palette and layout. An explicit replacement takes precedence over a format glyph override; missing roles use the existing glyph or bundled SVG. All 13 legacy navigation glyph roles have corresponding nav_ SVG roles, alongside back and forward. Pack changes update ThemeIcon through a dynamic resource and render invalidation. Icon colour and stroke remain controlled by the active palette theme.

## File format

A .lriconpack is UTF-8 JSON, not a ZIP archive. See [schema](https://github.com/TheEndHunter/LibraryReader/blob/main/docs/iconpack-v1.schema.json) and [example](https://github.com/TheEndHunter/LibraryReader/blob/main/docs/examples/simple-outline.lriconpack). It contains schemaVersion 1, id, name, and an icons object mapping known roles to literal SVG text. IDs must be unique; importing the same ID replaces the existing pack after validation. The bundled pack is immutable. Missing icons need not be supplied.

The supported SVG subset has an exact 0 0 32 32 viewBox, optional width/height 32, one group, and path, circle, rectangle or line elements. Paths support M/L/H/V/C/S/Q/T/Z (including lowercase); arcs must be converted to cubic curves. Only currentColor or none paint, round strokes, bounded numeric attributes and short dash arrays are supported. XML DTDs, entities, nested groups, transforms, CSS/style attributes, links, images, scripts, animation, external resources, unknown attributes and geometry outside the bounded region are rejected or unsupported. This is a restricted geometry importer rather than a general-purpose SVG implementation.

Maximum 128 KiB per pack, 8 installed packs, 64 roles, 8192 characters per SVG, 48 elements per SVG, 2048 characters per path, 128 command letters and 512 numeric tokens per path. Imported geometry is parsed before activation; no archive extraction, native extension or external file reference is permitted. This does not constitute a completed security audit.

Selections and installed pack documents are saved with existing device-local preferences on Save preferences. Additive fields retain preferences schema v1; reset preferences retains imported packs and selects bundled artwork. Invalid persisted packs are skipped. Catalogs, backup formats, sync and reading progress are unchanged. Browser storage quota and platform rendering need validation.

## Checks

Tests cover layout isolation, platform overrides, replacement/fallback rendering, invalid SVG and package limits, preference serialization and removal fallback. The repository was checked structurally, but no SDK build, headless tests or runtime checks were run here. Verify import, change theme while a pack is active, reset, restart, remove, and inspect library, reader and popup icons. In particular, verify imported geometry parsing on each platform.

Independent reader palettes, combined asset-bearing .lrthemepack archives, bundled fonts and background artwork are implemented. Existing manifest-only packages remain compatible; see THEME_PACKAGES.md.

## Export and navigation roles

Use Export icon pack in Appearance to save the selected installed pack as UTF-8 .lriconpack JSON. The original validated document is exported unchanged; missing roles remain missing, and no active theme colours, fonts or preference data are included. The immutable bundled pack is not exported by this action (it contains geometry outside the restricted import subset). The export is a snapshot of the selected installed document, and uses a platform save picker with the matching extension. Navigation roles retain explicit legacy glyph overrides unless the selected icon pack supplies the corresponding nav_ role. All 40 roles are declared in the schema. No new preference fields.

## Bundled icon roles

The original 25 supplied SVGs and 15 new navigation SVGs are bundled as embedded resources in `src/LibraryReader.App/Assets/Icons`. Geometry and attributes are preserved; source whitespace is normalised. No third-party SVG renderer or external icon requests are required.

`ThemeIcon` is a small renderer for this trusted built-in subset (path, circle, rectangle, line). It preserves currentColor stroke/fill, relative stroke weights, round caps/joins and dash patterns. It is not a general-purpose SVG importer and does not accept arbitrary paths, URLs or user SVG files.

Use the original styling class and resources:

```xml
<vm:ThemeIcon IconKey="manga" Classes="Icon-accentColours" Width="32" Height="32"/>
```

`Icon.accentColours` references the active `ReaderAccentBrush`; `Icon.StrokeThickness` defaults to 1.5 in the original 32-unit viewBox. The App style applies both as dynamic resources. Per-shape stroke-width overrides are proportional to the base weight. All geometry scales uniformly.

The default format tabs, All categories, Uncategorised and Add publication use the new icon set. Explicit non-default glyph overrides in existing theme documents remain available for format tabs. Status icons are visual roles for the existing built-in status filters and selectors; they do not themselves change filtering or tracking semantics. Restricted replacement icon packs and independent icon accent/weight settings are now available; see LAYOUT_AND_ICONS.md.

The headless render test covers all 64 assets at two sizes and two brushes. Native visual comparison and build/test verification are still required.

## Media status icons

The 24 media-status roles introduced by [LibraryReader PR #50](https://github.com/TheEndHunter/LibraryReader/pull/50) use the existing 32 × 32 restricted geometry format, `currentColor`, and theme-controlled accent and stroke resources.

For each of `active`, `backlog`, `completed`, `paused`, `repeating`, `dropped`, and `caught_up`, the roles are `status_<key>_read`, `status_<key>_listen`, and `status_<key>_watch`. Additional roles are `status_unread_read`, `status_skimmed_read`, and `status_archived_all`.

Reading formats and All formats use reading artwork; audiobooks use listening artwork. Watching artwork is reserved for future formats. Magazine Unread and New Release use the unread role; Not Interested uses the dropped role until dedicated artwork is supplied. The category flyouts, publication status selector, and startup category selector all share this mapping.

Old icon packs remain valid, and missing replacements use the bundled artwork. Packs containing the new roles need an app build with PR #50; older builds may reject those roles. SVG validation and the 128 KiB pack limit are unchanged.

## Audiobook controls

Six supplied player assets are bundled: `player_play`, `player_pause`, `player_rewind_30`, `player_forward_30`, `player_speed`, and `player_sleep_timer`. Their original geometry, dash patterns, fill and stroke attributes are retained, with whitespace normalised. They use the same current theme icon accent and stroke resources as library icons. Playback buttons have accessible names and tooltips; the settings button uses the navigation settings SVG with legacy glyph fallback and opens a flyout containing the speed and sleep controls. No external SVG loading or new theme schema keys.

## Navigation coverage

The new nav_library, nav_details, nav_manage, nav_categories, nav_backup, nav_history, nav_settings, nav_extensions, nav_browse, nav_downloads, nav_tracking, nav_sync, nav_updates, nav_back and nav_forward roles extend the bundled set to 40. NavigationIcon is used by both primary navigation layouts, settings links, shell back/forward and selected contextual actions. It respects explicit legacy glyphs, unless an imported pack replaces that role. Reader page-navigation text controls remain unchanged; their labels can depend on reading direction. Existing format SVG handling is unchanged. Runtime rendering and accessibility verification remain required.

## Independent reader palettes

Appearance / Themes / Reader themes has separate selectors for the comic/webtoon, text, PDF and audiobook workspaces. Each defaults to follow active theme. Selecting an installed theme resolves its default variant for the current application light/dark appearance and current platform; System follows the available platform accent. Reader choices do not set the application's preferred light/dark themes. Comic, text, PDF and audio use separate local resource dictionaries via ReaderThemeScope.Palette; changing or clearing a palette updates only its view, without recreating reader controls or touching the native audio backend.

This iteration scopes semantic brushes (workspace chrome, page canvas, surface, text, borders, accent and icon colour). Layout metrics, font overrides, glyphs and SVG artwork remain the existing independent application layers. The ebook's saved light/dark/sepia page colours and reader options still take precedence over the canvas background; PDF/comic images are not recoloured. Reader themes follow the application appearance mode rather than forcing a separate light/dark control-template variant. Fluent2 native template internals and OS decorations are not separately reconfigured; popup resource resolution and native control accent states require runtime validation.

Four optional device-local preference fields are added to schema v1. Missing fields, removed/unavailable themes and reset use the application theme; old System IDs normalize on restore. Save preferences persists the selections. Catalogs, media files, progress and reading option schemas are unchanged.

Tests exercise scope isolation, system accent resolution, selection bindings, persistence and removal fallback. No build or tests have been executed in the editing environment. Verify each reader, live appearance switching, colour contrast, audiobook seek and settings flyout, native control states and ebook per-book palettes locally.
