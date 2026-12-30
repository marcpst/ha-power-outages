# Changelog

All notable changes to this project are documented in this file. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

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
