# Changelog

All notable changes to this project are documented in this file. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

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
