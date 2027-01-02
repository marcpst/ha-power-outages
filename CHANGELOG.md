# Changelog

All notable changes to Power Outages are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## 3.3.3 — 2027-01-02

### Fixed

- **Stale runtime telemetry withheld.** Schema-3 `stale_data` responses no longer include previous `load_power_w`, `load_power_kw`, `soc_percent` or derived SOC/energy metrics; the stale source entry is marked `stale_data` and drops its previous numeric value. Legacy `estimate_runtime()` and runtime sensor `stale` responses likewise omit `load_power_w` and `soc_percent` while retaining capacity, reserve and efficiency configuration fields.
- **Card and notification placeholders stay truthful.** Missing load values are omitted from the Load metric in the card, which shows **— / No data** instead of an old reading; `{load}` and `{runtime}` notification placeholders render `—` while inputs are stale.

### Compatibility

- Patch release only: zero load remains `no_load`, missing or unavailable inputs remain `unavailable`, invalid values remain `invalid_value`, and stale inputs keep `stale_data` (schema 3) or `stale` (legacy). Response keys, runtime formula, entities, `unique_id` values, history, statistics, services, notifications and configuration are unchanged; no migration is required.

[3.3.3]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.3.3

## 3.3.2 — 2027-01-01

### Changed

- **Bilingual visual showcase.** Added seven deterministic synthetic screenshots per language (English and Polish) showing the actual card and editor in real Firefox renders at a 390 px mobile viewport, always in the Halcyon Dark theme and embedded in one shared vector iPhone blueprint mockup. The README hero and gallery now present the overview, confirmed outage, battery backup time, availability, statistics and history, outage notification template and visibility/order editor without any production Home Assistant connection.
- **Refreshed brand icon.** Replaced the canonical SVG, 1024 px master, local Home Assistant brand PNGs and light/dark preview with a transparent-background geometric blueprint power-outage mark combining an open power ring, two cyan terminals and a lightning bolt.
- **Offline showcase generator and validation.** Added `scripts/render-showcase.py` and `scripts/showcase_data.py` to reproduce every screenshot from local synthetic fixtures whose runtime values match the documented formula (16 kWh, 78% SOC, 10% reserve, 1.85 kW load, 10.88 kWh available, 05:52:52), plus validator coverage for the new assets and gallery links.

### Compatibility

- Patch release only for presentation, documentation, brand assets and validation. Integration logic, card logic, runtime and SOC calculations, outage detection, history, uptime/downtime definitions, statistics, entities, services, notifications and configuration are unchanged.

## 3.3.1 — 2027-01-01

### Changed

- **Direct visibility and order editor.** The card editor's **Visibility and order** section now shows one row per tile with its localized name, a drag handle, a dynamic **Ukryj / Pokaż** (**Hide / Show**) button and separate **Up / Down** buttons that are disabled at the first and last positions. Every change emits `config-changed` immediately, so the Home Assistant preview and the saved Lovelace card reflect the same order with hidden tiles omitted.
- **Drag-and-drop reordering without a new dependency.** Tiles can be dragged by their handle, including hidden tiles, with a clear dragged-row state and an accent drop marker. Order and visibility stay independent: hidden tiles remain in `layout.order` at their remembered position, reordering never changes visibility, and the existing `layout: {order, hidden}` configuration and legacy `show_history` compatibility remain unchanged.

## 3.3.0 — 2027-01-01

### Added

- **Per-card battery backup time details preference.** The expanded or collapsed state of the runtime parameters is remembered in the browser under a separate per-instance key using the same convention as **Recent outages**. It survives a page refresh, card re-render and reopening the dashboard without touching the history preference; a safe fallback keeps the card usable when browser storage is unavailable.

### Fixed

- **Runtime chevron aligned with Recent outages.** Expanded parameters show an upward chevron and collapsed parameters a downward chevron, with the same Halcyon motion tokens, reduced-motion handling, keyboard support and localized ARIA labels as the history disclosure.
- **More compact battery backup time tile.** Removed the fixed 96 px clock reserve and automatic clock margins in favour of balanced vertical padding from the shared Halcyon spacing token: 12 px above and below the unchanged clock at every tested width (previously 21 px at 640/1440 px and 24.5 px at 390 px). The tile height drops from 304 px to 286 px at 640/1440 px and to 279 px at 390 px; typography, centering, ring/separator alignment, other tiles, backend, calculations, history, statistics, entities and notifications are unchanged.

## 3.2.2 — 2027-01-01

### Fixed

- **Availability inner bottom margin.** Added a dedicated inner wrapper around the rings, vertical divider and legend with an extra 16 px Halcyon-derived bottom padding. The lowest visible content now keeps **26–34 px** above the tile's inner bottom edge at 640/390/360 px instead of 10–18 px. The top margin, ring sizes, 50:50 layout, divider position, fonts, legend gaps, colours and hover/focus behaviour are unchanged.

[3.3.2]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.3.2

[3.3.1]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.3.1

[3.3.0]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.3.0

[3.2.2]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.2.2

## 3.2.1 — 2027-01-01

### Fixed

- **Availability bottom margin.** Removed duplicated spacing between the header and body so the rings and legend sit vertically centred with balanced top and bottom margins. The 50:50 layout, vertical divider, ring sizes, shared accent colour and hover/focus behaviour are unchanged.
- **Rolling average validation.** A malformed record ending before it started is ignored instead of affecting the average.

### Changed

- Simplified README, changelog and release notes for users.
- Documented that the Average chart shows the average duration of at most the last five completed outages.

[3.2.1]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.2.1

## 3.2.0 — 2027-01-01

### Added

- Clickable **Average** tile with an accessible history dialog showing the rolling-average chart, completed outage timestamps, values and sample counts.
- Shared accent highlight and lighter hover/focus feedback on the **Availability** rings.

### Changed

- All three Availability rings use one common accent colour; the Average preview chart is clipped to its tile shape.

[3.2.0]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.2.0

## 3.1.5 — 2027-01-01

### Changed

- Unified the **Recent outages** header and chevron, equalised tile spacing, refined Availability captions and redesigned **Last**, **Average** and **Total** statistics tiles, including a rolling-average chart and real outage end time.

[3.1.5]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.1.5

## 3.1.4 — 2027-01-01

### Changed

- Unified the Availability header with other tiles and rebuilt statistics as three independent tiles; improved mobile spacing and accessibility.

[3.1.4]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.1.4

## 3.1.3 — 2027-01-01

### Changed

- Added the Availability tile header, inner-to-outer today/month/year rings, clearer statistics headers and improved contrast.

[3.1.3]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.1.3

## 3.1.2 — 2027-01-01

### Changed

- Added persistent per-card history collapse state, a local runtime countdown, concentric Availability rings and unified history styling.

[3.1.2]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.1.2

## 3.1.1 — 2026-12-31

### Changed

- Refined source/outage metric tiles, runtime tile spacing and shared panel surfaces for Halcyon and Home Assistant themes.

[3.1.1]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.1.1

## 3.1.0 — 2026-12-31

### Changed

- Renamed the runtime tile to **Battery backup time**, added per-card visibility and order settings, and unified the card visual language with Halcyon and Home Assistant tokens.

[3.1.0]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.1.0

## 3.0.0 — 2026-12-31

### Added

- Configurable event notifications and persistent battery SOC threshold alerts.
- Automatic runtime estimation from manually selected load power, battery SOC and capacity entities, or an existing runtime sensor.

### Removed

- Automatic inverter/battery vendor and model detection. All Home Assistant entities are selected manually.

[3.0.0]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.0.0

## 2.2.1 — 2026-12-31

### Fixed

- Restored the legacy runtime status `stale` while keeping `stale_data` for the new calculation model.

[2.2.1]: https://github.com/marcpst/ha-power-outages/releases/tag/v2.2.1

## 2.2.0 — 2026-12-31

### Added

- Expanded battery runtime configuration and diagnostics, including per-card runtime sources and unsupported-payload feedback.

[2.2.0]: https://github.com/marcpst/ha-power-outages/releases/tag/v2.2.0

## 2.1.0 — 2026-12-31

### Added

- Per-card runtime configuration in the visual editor, automatic estimation, new brand icon and improved validation.

[2.1.0]: https://github.com/marcpst/ha-power-outages/releases/tag/v2.1.0

## 2.0.1 — 2026-12-31

### Added

- Runtime mode selection, freshness checks, accessible history header and header spacing aligned with PowerWalker.

[2.0.1]: https://github.com/marcpst/ha-power-outages/releases/tag/v2.0.1

## 2.0.0 — 2026-12-31

### Added

- Battery backup time sensor and card tile, refreshed card layout, Polish/English documentation and `HH:MM:SS` duration presentation.

[2.0.0]: https://github.com/marcpst/ha-power-outages/releases/tag/v2.0.0

## 1.1.0 — 2026-12-30

### Added

- Localized notifications and services, improved Halcyon/Home Assistant theming and responsive card layout.

[1.1.0]: https://github.com/marcpst/ha-power-outages/releases/tag/v1.1.0

## 1.0.0 — 2026-12-30

### Added

- Initial Power Outages integration and Lovelace card: outage detection, history archive, uptime/statistics, notifications, services, visual editor and migration tools.

[1.0.0]: https://github.com/marcpst/ha-power-outages/releases/tag/v1.0.0
