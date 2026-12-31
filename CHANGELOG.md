# Changelog

All notable changes to this project are documented in this file. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## 2.0.1 — 2026-12-31

UI polish for the header and „Ostatnie awarie” section, explicit runtime modes with conservative
Deye entity detection, stale-data protection and a fully disableable hold-up time feature.

### Added

- Explicit `battery_runtime_mode` (`sensor` / `estimate` / `disabled`) in setup and Options Flow,
  with a matching dropdown selector in English and Polish. `disabled` hides the card tile, skips
  runtime subscriptions, freshness timers and calculations, and emits no runtime warnings or
  logs. Hidden values from another mode are preserved for later switching but ignored.
- Mode-aware flow steps and validation: `runtime_sensor` for an existing runtime sensor,
  `runtime_load` for instantaneous home load, `runtime_battery` for SOC and usable kWh capacity,
  `runtime_calculation` for reserve and efficiency. Every field and step has a short localized
  label/description; irrelevant fields are not shown.
- Conservative Deye/Solarman discovery (`discovery.py`): proposes the combined
  `sensor.deye_falownik_load_power` (W/kW, `power`, `measurement`) and primary
  `sensor.deye_falownik_battery` (%, `battery`, `measurement`) only when unambiguous, never
  cumulative kWh energy, grid import, UPS output, phase power, pack-only SOC or multi-inverter
  candidates. Proposals are initial values only and all can be changed; usable kWh capacity is
  never guessed.
- Freshness checks: live load/SOC and runtime sensor reports older than 5 minutes produce status
  `stale` and no value; a timer notifies listeners when inputs expire and fresh reports restore
  the estimate.
- `sensor.power_outages_battery_runtime` attributes `mode` and `enabled`, plus statuses
  `disabled` and `stale`.
- Card: clickable „Ostatnie awarie” header (`aria-expanded`, `aria-controls`, visible focus,
  Enter/Space, native button) with an animated `mdi:chevron-down` that points up when collapsed;
  `mdi:history` icon replaces the old `>_` prompt; header and body share one Halcyon surface;
  collapse hides only the body and never refetches or loses loaded history; reduced motion
  disables the rotation transition.

### Changed

- Header spacing now mirrors the real PowerWalker UPS header pattern with Halcyon spacing tokens
  and Home Assistant fallbacks: header margins, title-to-pill gap, gap to the following section,
  top-row padding/alignment and pill padding/margins, plus Halcyon circle geometry for dots.
- Config entry minor version `2` → `3`: migrations infer `sensor` from a configured runtime
  sensor (priority preserved), `estimate` from existing estimate inputs and `disabled` for
  untouched entries (no permanent „Brak danych” tile).
- Estimation documentation now states the exact formula/example (16 kWh, 80 % SOC, 10 % reserve,
  95 % efficiency, 2 kW → 10.64 kWh → 05:19:12) and why Deye `Battery Capacity` (kWh) / Ah
  values are not used as usable capacity or direct available energy.
- Bumped integration, manifest and card versions to **2.0.1**.

### Tests

- Extended `tests/test_battery_runtime.py` with mode flows, disabled mode without computation or
  logs, Deye discovery/ambiguity/energy-vs-power cases, per-step validation, Options Flow mode
  switching, migration inference, stale inputs and the specification example.
- Extended functional card tests to 574 assertions and the headless-Firefox suite to 736 rendered
  combinations (23 token profiles, 8 synthetic states, 1280/820/520/380 px) plus real
  Enter/Space and click disclosure interactions for Halcyon Modern Dark, HA Default Light and
  HA Default Dark at all four widths; verifies header geometry, unified history surface, chevron
  rotation, focus ring, preserved rows, disabled runtime tile absence and reduced-motion rule.

[2.0.1]: https://github.com/marcpst/ha-power-outages/releases/tag/v2.0.1

## 2.0.0 — 2026-12-31

Card rebuilt around PowerWalker UPS visual patterns with a battery hold-up time tile, estimated
from an existing runtime sensor or from battery state of charge, usable capacity and current
home load. Existing outage detection, archive, notifications and statistics are unchanged.

### Added

- Optional battery runtime configuration (setup and Options Flow): existing whole-home runtime
  sensor (units `s`, `min`, `h`, `d`), home load power sensor (`W`/`kW`), battery state-of-charge
  sensor (`%`), usable battery capacity (`kWh`), optional minimum SOC / reserve and optional
  conversion efficiency. Existing entries are migrated automatically (config entry minor version
  `1` → `2`); no re-adding or history loss.
- New `sensor.power_outages_battery_runtime` (device class `duration`, unit `s`, unique ID
  `<entry_id>_battery_runtime`) with `source`, `status`, `estimate` and input attributes. It uses
  the configured runtime sensor first and otherwise estimates the hold-up time
  (`available energy [Wh] / current load [W]`), never invents data, reports `no_load` at zero
  load, rejects invalid units and out-of-range/negative values, and updates through the existing
  manager dispatcher (no polling, no duplicate runtime entity).
- New card layout: editable title only plus a „Praca z sieci” pill with a green grid dot;
  source and outage tiles in one row highlighted with the Halcyon active role when running from
  the energy storage or during an outage; full-width „Czas podtrzymania” tile matching the
  PowerWalker runtime tile (large `HH:MM:SS` clock, `h / min / s` labels, estimate tag, `—` with
  „Brak danych” / „Brak obciążenia” when data is missing); „Ostatnie awarie” diagnostics-style
  panel with Start/Stop rows, right-aligned duration clocks and status pills; three supply
  availability tiles with dynamically named periods (today, current month, current year);
  three statistics tiles „Ostatnio”, „Średnio”, „Łącznie”.
- English and Polish labels, docs, release notes and translations for the new configuration
  fields, error messages and the battery runtime entity.

### Changed

- Card visual layer now follows the PowerWalker UPS card: active role tokens (`--halcyon-on`,
  `--halcyon-on-ink`, `--halcyon-on-shadow`, optional `--hx-g`) with `--primary-color` /
  `--text-primary-color` Home Assistant fallbacks, label/number/display/code typography roles,
  Halcyon density multipliers, well/tile/card shadows, semantic status dots and single-column
  stack. Theme switching remains pure CSS with Home Assistant light/dark fallbacks.
- History durations, average duration and total outage time are shown as `HH:MM:SS`; average and
  history durations include `h / min / s` labels aligned under their digits. History Start/Stop
  dates share one aligned column; statistics show „Ostatnio” as date and time on two lines,
  „Średnio” as a clock and „Łącznie” as count (e.g. „6 awarii”) with total time underneath.
- Availability periods are named dynamically („Dzisiaj”, current month name, current year).
- Options Flow keeps all existing fields and preserves history; diagnostics include the current
  `battery_runtime` evaluation.
- Bumped integration and card versions to **2.0.0**.

### Removed

- Header icon, subtitle and the old „Sieć” pill label; header pill is now „Praca z sieci”.
- „Zasilanie zapasowe” pill and the whole „Dostępność sieci” section.
- Availability progress bars, the „Czas” history column label and the status column header.
- „Na podstawie … zakończonych awarii” note and the „Łączny czas” label.

### Tests

- New `tests/test_battery_runtime.py` covers runtime sensor priority and unit conversion,
  estimation from SOC/capacity/load, reserve and efficiency, W/kW, load/SOC changes, zero load,
  missing capacity or SOC, invalid units, negative/out-of-range values, unknown/unavailable
  states, Options Flow changes, migration and non-interference with detection/archive.
- Rewritten `tests/card-functional.cjs` and `tests/test_card_browser_visual.py` cover the new
  layout, labels, removed elements, active/inactive tiles, alignment of Start/Stop, durations
  and `h / min / s` units, three-tile rows, dynamic period names and computed styles against all
  23 Halcyon/Home Assistant token profiles at 1280, 820, 520 and 380 px.

[2.0.0]: https://github.com/marcpst/ha-power-outages/releases/tag/v2.0.0

## 1.1.0 — 2026-12-30

Localized notifications, native Halcyon card integration with Home Assistant fallbacks,
localized service metadata, refreshed documentation and synthetic screenshots.

### Added

- Notification localization catalogs in `translations/en.json` and `translations/pl.json`
  under the `notifications` category for all four messages (power lost, power restored, short
  interruption ended, power restored after restart), each with title and message.
- Exact language rule `language == "pl"` → Polish; every other, regional, unknown or missing
  value → English. `resolve_notification_language()`, `async_get_notification_catalog()` and
  `build_notification_payload()` centralize selection and loading through Home Assistant's
  translation API; missing keys fall back to English.
- Localized notification duration units (`format_duration_notification()`), with Polish units
  only for exact `pl` and English units otherwise.
- `custom_components/power_outages/services.yaml` with localized names, descriptions and
  field metadata for the four existing services (`start_outage`, `end_outage`,
  `import_events`, `export_events`); backend schemas and behaviour are unchanged.
- Localization matrix tests for all supported, unsupported, regional and missing languages,
  catalog fallback tests, service metadata tests and a headless-Firefox visual suite with
  real Halcyon/Home Assistant token fixtures.
- User documentation rewritten in matching English and Polish versions, short migration
  guide, technical reference, 2560 × 1440 synthetic screenshots for Halcyon and standard Home
  Assistant, bilingual release notes and Halcyon credits with repository link.

### Changed

- Card visual layer uses real Halcyon tokens first with standard Home Assistant/Canvas
  fallbacks: surfaces and raised tiles (`halcyon-surface-3`), wells (`halcyon-bg-2`), row tint
  (`halcyon-hi`), accent hover/pressed states (`halcyon-accent-2`, `halcyon-accent-3`), focus
  ring (`halcyon-accent-text`), warning text (`halcyon-warn-text`), shadows (`halcyon-card-shadow`,
  `halcyon-well-shadow`, `halcyon-tile-shadow`, `halcyon-on-shadow`), display and numeric
  typography, label casing/spacing, line width, pill/round radii, blur, zoom, gradients and
  semantic tones.
- Semantic status text uses contrast-safe mixes of real Halcyon tones with strong ink;
  backgrounds, borders, dots and progress fills keep the raw theme token. Only four local
  semantic hex fallbacks remain for themes without Halcyon or suitable HA tokens.
- Card layout uses named container queries: two balanced columns on wide cards (status and
  statistics beside availability and history), one column at 520 and 380 px; theme-aware
  hover and keyboard focus states; transitions only when reduced motion is not requested.
- Notification texts moved out of Python constants into translation catalogs; critical
  interruption level remains only on immediate `power_lost` alerts for `mobile_app_*`.
- Simplified and aligned `README.md` (English) and `README.pl.md` (Polish) for non-technical
  users; moved maintainer details to `docs/TECHNICAL.md`; shortened `docs/MIGRATION.md`.
- Bumped integration, card, manifest and package versions to **1.1.0** and rebuilt the bundled
  frontend.
- Halcyon theme token fixture and docs updated to installed Halcyon 1.15.2 (author M1ck0).

### Fixed

- Eliminated the Home Assistant warning `Failed to load services.yaml for integration:
  power_outages` by providing valid localized service metadata.
- Improved text contrast of status, tile labels and availability values in both Halcyon and
  standard Home Assistant light/dark themes.

[1.1.0]: https://github.com/marcpst/ha-power-outages/releases/tag/v1.1.0

## 1.0.0 — 2026-12-30

Initial public release.

### Added

- Complete `Power Outages` Home Assistant integration (`power_outages` domain) with a
  standard config flow and options flow for selecting existing mains-availability and
  optional backup-power binary sensors plus an optional notification service.
- Outage state machine ported from the reference PGE archive solution: immediate power-loss
  alert, 10 s start confirmation, optional 30 s backup confirmation, 10 s return
  confirmation, short-interruption handling, 5 s live duration ticks and restart
  reconciliation with `startup` end source.
- Persistent outage archive stored in Home Assistant storage with the legacy record schema
  (`id`, `start`, `end`, `duration_seconds`, `duration_hms`, `status`, `status_label`,
  `start_source`, `end_source`, `note`).
- Statistics and uptime engine with legacy parity: total, today, month, year counts and
  durations, average duration of finished outages, daily/monthly/yearly uptime with
  overlap merging, invalid-record reporting and refusal to report 100% uptime for a
  non-empty but invalid archive.
- 19 sensors and 3 binary sensors covering power source, grid availability, ongoing outage,
  backup power, live duration, last start/end/duration, counts, outage times, average,
  uptime per period and a legacy-compatible history sensor.
- Optional push notifications through any configured `notify` service with critical
  interruption level for Companion App services; English and Polish wording.
- Services `power_outages.start_outage`, `power_outages.end_outage`,
  `power_outages.import_events` (idempotent, config-directory confined) and
  `power_outages.export_events` (JSON/CSV), plus bus events and diagnostics.
- Dedicated `custom:power-outages-card` Lovelace card bundled with the integration and
  registered automatically. It shows power source, outage status, grid availability,
  backup power, outage statistics, supply availability and recent outage history in
  Polish and English.
- Halcyon-aware visual layer using real Halcyon CSS tokens with comma fallbacks to Home
  Assistant variables, local values and Canvas system colours; container queries, compact
  mode and reduced-motion support.
- Visual card editor for title, language, history limit, history visibility and compact
  spacing.
- Migration tooling and documentation: idempotent legacy event import, JSON/CSV export,
  entity mapping, cutover and rollback procedure, legacy automation and notification
  mapping.
- Home Assistant test harness suite, Node functional card tests, distribution validator,
  local render harness coverage and GitHub Actions CI.

[1.0.0]: https://github.com/marcpst/ha-power-outages/releases/tag/v1.0.0
