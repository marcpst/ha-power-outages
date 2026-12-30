# Power Outages

Independent Home Assistant integration and dedicated Lovelace card for monitoring mains power
outages, recording their history, calculating uptime statistics and sending optional
notifications. It modernises a proven local outage-archive solution into a complete,
Marketplace-ready integration without depending on any private homelab repository or device.

**Polski:** [README.pl.md](README.pl.md) · **Migration guide:** [docs/MIGRATION.md](docs/MIGRATION.md)

## Features

- Monitors **existing** Home Assistant binary sensors — one mains-availability sensor and an
  optional backup-power sensor. It never creates source sensors, controls inverters, batteries,
  UPS devices or relays.
- Records outage events with the same timing rules and JSON schema as the reference archive:
  10 s start confirmation, optional 30 s backup confirmation, 10 s return confirmation,
  short-interruption handling and restart reconciliation.
- Persists history in Home Assistant storage and survives restarts, reloads and options changes.
- Exposes power source, grid availability, backup status, live duration, last outage,
  counts, outage time, average duration, daily/monthly/yearly uptime and a legacy-compatible
  history sensor.
- Sends optional push notifications through any `notify` service, with critical interruption
  level on Companion App services.
- Ships a dedicated read-only Lovelace card (`custom:power-outages-card`) with a balanced
  information hierarchy, Polish/English UI and optional Halcyon styling.
- Imports existing outage archives idempotently, preserving identifiers and timestamps, and
  exports JSON/CSV for backup or migration.
- No external Python or JavaScript runtime dependencies.

## Requirements

- Home Assistant **2026.10.0** or newer (tested with Home Assistant 2026.10.4 core in the
  development harness; native Marketplace installations require Home Assistant 2026.12 or
  newer).
- An existing binary sensor for mains availability (`on` = grid present, `off` = outage).
- Optionally, an existing binary sensor for backup power (`on` = running from battery or
  backup power) to confirm starts and show the power source as battery.
- Optionally, a `notify` service (for example `notify.mobile_app_example_phone`).

## Installation

### Home Assistant Marketplace / HACS (recommended)

1. Make sure the repository is published as `marcpst/ha-power-outages` (GitHub Releases,
   `hacs.json`, `manifest.json` and `custom_components/power_outages` in the root).
2. In Home Assistant open **Settings → Devices & services → Add integration** and choose the
   Marketplace entry for **Power Outages** (or add `https://github.com/marcpst/ha-power-outages`
   as a custom repository in HACS, category *Integration*).
3. Install version **1.0.0**, restart Home Assistant when prompted, then choose
   **Add integration → Power Outages**.

### Manual installation

Copy `custom_components/power_outages` to `/config/custom_components/power_outages` and restart
Home Assistant. The bundled card is served automatically from
`/power_outages/frontend/power-outages-card.js?v=1.0.0` and registered as an extra frontend
module — no manual Lovelace resource is required. If your setup blocks extra modules, add a
JavaScript module resource with that versioned URL manually.

### Updating

Install the new version from the Marketplace/HACS (or replace the integration folder), restart
Home Assistant and reload the integration if needed. The archive in `.storage` is preserved
across updates; options and unique IDs stay stable.

## Configuration

The integration is configured exclusively through the UI:

1. **Settings → Devices & services → Add integration → Power Outages**.
2. Select the mains grid entity. It must be an existing `binary_sensor` whose state is `on`
   when mains power is present and `off` during an outage.
3. Optionally select a backup-power `binary_sensor` (`on` while the house runs from battery or
   backup power). It is used to confirm outage starts and to display the power source.
4. Optionally enter a notification service such as `notify.mobile_app_example_phone`. Leave it
   empty to keep notifications disabled (the existing automations may still send their own).

Use **Configure** to change entities or the notification target later. Saving reloads the entry
and keeps the outage archive. Invalid, missing or non-binary entities are rejected; the
`same_entity` check prevents using the grid sensor as its own backup confirmation. Only one
entry may monitor a given grid entity. Configuration is accepted while a selected entity is
temporarily `unavailable`.

## Entities

All entities have `has_entity_name` enabled, canonical entity IDs and unique IDs in the form
`<config_entry_id>_<key>`.

| Entity ID | Type / unit | Description |
|---|---|---|
| `binary_sensor.power_outages_ongoing` | binary sensor, `problem` | On while an outage event is open in the archive. |
| `binary_sensor.power_outages_grid_available` | binary sensor, `power` | Mains availability copied from the monitored grid sensor (`unavailable` when it cannot be read). |
| `binary_sensor.power_outages_backup_power` | binary sensor | State of the optional backup-power entity; `unavailable` when not configured. |
| `sensor.power_outages_power_source` | enum: `grid`, `battery`, `unknown` | Current power source (backup `on` → battery, otherwise grid `on` → grid, else unknown). Attributes expose grid/backup states. |
| `sensor.power_outages_status` | enum: `none`, `ongoing` | Outage status with ongoing start/duration attributes. |
| `sensor.power_outages_current_duration` | duration, `s` | Live duration of the ongoing outage, refreshed every 5 s; `hms` attribute in legacy format. |
| `sensor.power_outages_last_start` | timestamp | Start of the latest outage event. |
| `sensor.power_outages_last_end` | timestamp | End of the latest finished outage event. |
| `sensor.power_outages_last_duration` | duration, `s` | Duration of the latest outage (live while ongoing). |
| `sensor.power_outages_count_today` | count | Outages started today. |
| `sensor.power_outages_count_month` | count | Outages started in the current calendar month. |
| `sensor.power_outages_count_year` | count | Outages started in the current calendar year. |
| `sensor.power_outages_count_total` | count | Total archived outages. |
| `sensor.power_outages_time_today` | duration, `s` | Outage time clipped to today (backup time). |
| `sensor.power_outages_time_month` | duration, `s` | Outage time clipped to the current month. |
| `sensor.power_outages_time_year` | duration, `s` | Outage time clipped to the current year. |
| `sensor.power_outages_time_total` | duration, `s` | Total outage time. |
| `sensor.power_outages_average_duration` | duration, `s` | Average duration of finished outages; `sample_size` attribute. |
| `sensor.power_outages_uptime_today` | `%` | Uptime today with `uptime_text`, outage time, count and warnings. |
| `sensor.power_outages_uptime_month` | `%` | Uptime in the current calendar month. |
| `sensor.power_outages_uptime_year` | `%` | Uptime in the current calendar year. |
| `sensor.power_outages_history` | count | Total events with `events`/`last_events`, total/today/month/year counts and times, average, ongoing details and the full `uptime` object. |

Duration sensors use `device_class: duration` and seconds; their `hms` attribute keeps the
original `X godz. Y min Z sek.` formatting. Uptime and period-time sensors become unavailable
when the archive cannot be evaluated safely; they never report a fabricated value.

## Dashboard card

The dedicated card is `custom:power-outages-card`. It is served by the integration, appears in
the Lovelace card picker and auto-discovers the integration entities by canonical entity ID or
entity registry (`platform: power_outages`). It is strictly read-only: it reads states and
attributes only, with no network calls and no service calls.

```yaml
type: custom:power-outages-card
title: Power outages
language: auto        # auto | en | pl
show_history: true
history_limit: 5      # 1..25 rows
compact: false
```

The card presents:

- **Power status:** current power source, outage status with live duration, grid availability
  and backup-power status.
- **Outage statistics:** last outage (start and duration), average outage duration and total
  outages with total time.
- **Supply availability:** today, this month and this year with uptime percentage, meter,
  outage count and outage time; warnings and errors are shown when data is unavailable.
- **Recent outages:** start, end, duration and status for the latest events, collapsing into
  labelled stacked rows on narrow cards.

Multiple integration entries: discovery uses canonical entity IDs, so with more than one entry
provide explicit overrides:

```yaml
type: custom:power-outages-card
entities:
  power_source: sensor.power_outages_power_source_2
  status: sensor.power_outages_status_2
  ongoing: binary_sensor.power_outages_ongoing_2
  current_duration: sensor.power_outages_current_duration_2
  last_start: sensor.power_outages_last_start_2
  last_end: sensor.power_outages_last_end_2
  last_duration: sensor.power_outages_last_duration_2
  count_today: sensor.power_outages_count_today_2
  count_month: sensor.power_outages_count_month_2
  count_year: sensor.power_outages_count_year_2
  count_total: sensor.power_outages_count_total_2
  time_today: sensor.power_outages_time_today_2
  time_month: sensor.power_outages_time_month_2
  time_year: sensor.power_outages_time_year_2
  time_total: sensor.power_outages_time_total_2
  average_duration: sensor.power_outages_average_duration_2
  uptime_today: sensor.power_outages_uptime_today_2
  uptime_month: sensor.power_outages_uptime_month_2
  uptime_year: sensor.power_outages_uptime_year_2
  history: sensor.power_outages_history_2
  grid_available: binary_sensor.power_outages_grid_available_2
  backup_power: binary_sensor.power_outages_backup_power_2
```

A lightweight visual editor edits title, language, history row limit, history visibility and
compact spacing. The card has full keyboard/screen-reader semantics, respects
`prefers-reduced-motion` and lays out with local CSS container queries.

## Services

| Service | Response | Description |
|---|---|---|
| `power_outages.start_outage` | optional | Manually open an event (`start` ISO/Unix timestamp, `source`, `note`). Returns `noop` with reason `already_open` when an event exists. No notification is sent. |
| `power_outages.end_outage` | optional | Close the oldest open event (`end` ISO/Unix timestamp, `source`, `note`). Returns `noop` with reason `no_open_event` when nothing is open. |
| `power_outages.import_events` | optional | Import legacy event records from `events` (list) or `path` (JSON file inside the Home Assistant configuration directory). Idempotent: duplicate ids and duplicate start instants are skipped; invalid records are counted and reported. |
| `power_outages.export_events` | optional | Return the archive as `format: json` (legacy array) or `format: csv` (legacy columns) without writing files. |

All services accept an optional `entry_id`; it is required only when several monitors are
loaded. `import_events` refuses paths outside the Home Assistant configuration directory and
files larger than 10 MiB.

```yaml
action: power_outages.import_events
data:
  path: pge_outages/events.json
```

Bus events fired by the integration: `power_outages_power_lost`,
`power_outages_power_restored` (with `recorded: true|false`), `power_outages_outage_started`,
`power_outages_outage_finished` and `power_outages_events_imported`. Every payload contains
`entry_id`.

## How detection works

The integration separates **mains availability** (grid entity) from **backup operation**
(optional backup entity), exactly like the source solution:

1. **Power loss alert:** a grid transition `on → off`, or `unavailable → off` while no outage
   is open, immediately sends the optional power-loss notification (critical push level for
   `mobile_app_*` services).
2. **Start confirmation:** the grid must stay `off` for 10 s. When a backup entity is
   configured, the integration then waits up to 30 s for it to be `on`; otherwise the start is
   aborted. Recorded start is the grid-off timestamp (`last_changed`), with `start_source:
   live`, or `recovered` when the transition came from `unavailable`/`unknown`.
3. **Return confirmation:** the grid must stay `on` for 10 s. The end timestamp is the moment
   the grid turned on; `end_source` is `live`, or `recovered` for a return from
   `unavailable`/`unknown`.
4. **Short interruption:** if the grid returns before start confirmation, no event is archived;
   after 10 s of restored power the short-return notification is sent.
5. **Restart reconciliation:** an open archived event stays open while the grid is still off;
   if the grid is already `on` at start-up, the event is closed at the current time with
   `end_source: startup` and the start-up notification is sent. Starting with the grid already
   `off` records a `recovered` start after confirmation.
6. **Live duration:** while an event is open, sensors refresh every 5 s. A midnight timer keeps
   day-dependent statistics current.

Only transitions from `on`/`unavailable`/`unknown`/missing to `off` (and from
`off`/`unavailable`/`unknown`/missing to `on`) trigger the state machine. Events are written
atomically; a start is a no-op while an event is already open.

## Optional Halcyon styling

The card reads real Halcyon CSS custom properties when your theme provides them and reacts to
theme changes automatically because all colours are resolved from CSS variables — no theme
detection in JavaScript and no fork or modification of Halcyon files.

Halcyon is optional. Power Outages Card works without Halcyon and uses Home Assistant-compatible fallback styles.

Halcyon tokens used (every one with a comma fallback):

- surfaces and ink: `--halcyon-surface`, `--halcyon-surface-2`, `--halcyon-text`,
  `--halcyon-strong`, `--halcyon-text-2`, `--halcyon-muted`, `--halcyon-faint`;
- lines, shape and depth: `--halcyon-line`, `--halcyon-line-width`, `--halcyon-tile-shadow`,
  `--halcyon-well-shadow`, `--halcyon-blur`, `--halcyon-round`, `--halcyon-pill`;
- typography: `--halcyon-font`, `--halcyon-font-display`, `--halcyon-label-font`,
  `--halcyon-number-font` / `--halcyon-num-font`, `--halcyon-number-weight` /
  `--halcyon-num-weight`, `--halcyon-weight-shift`, `--halcyon-display-spacing`,
  `--halcyon-num-spacing`, `--halcyon-label-spacing`, `--halcyon-label-case`;
- accents and interaction: `--halcyon-accent`, `--halcyon-accent-text`, `--halcyon-on`,
  `--halcyon-on-ink`, `--halcyon-on-shadow`, `--hx-g`;
- semantic colours: `--halcyon-blue` (grid), `--halcyon-yellow`/`--halcyon-warn` (battery and
  backup), `--halcyon-red` (ongoing outage), `--halcyon-green` (available/healthy), and
  `--halcyon-muted` (neutral);
- density and zoom: `--halcyon-pad`, `--halcyon-gap`, `--halcyon-zoom`.

Fallbacks chain to Home Assistant variables (`--ha-card-background`, `--primary-text-color`,
`--secondary-text-color`, `--ha-card-border-color`, `--divider-color`, `--ha-card-border-radius`,
`--ha-font-family-*`, `--ha-font-weight-*`, `--ha-font-size-*`, `--primary-color`,
`--state-active-color`, `--success-color`, `--warning-color`, `--error-color`) and finally to
local values and `Canvas`/`CanvasText`. This keeps light and dark themes readable without
Halcyon. The card is wrapped in a local query container with `@container po-card` breakpoints at
560 px and 420 px; the `zoom` property uses `var(--halcyon-zoom, 1)`.

## Notifications and events

Notifications are optional; configure a `notify` service in the integration flow or options.
The integration calls `notify.<service>` with a title and message:

- power loss: `⚡ ZANIK ZASILANIA` / `⚡ POWER OUTAGE` — sent immediately on detection; Companion
  App services receive `data.push.interruption-level: critical`;
- power restored: `✅ POWRÓT ZASILANIA` / `✅ POWER RESTORED` — sent after 10 s of restored grid
  with start, end and duration of backup operation;
- short return: `✅ POWRÓT ZASILANIA` / `✅ POWER RESTORED` — for interruptions that were not
  archived;
- start-up recovery: `✅ POWRÓT ZASILANIA` / `✅ POWER RESTORED` — when an open event is closed
  after Home Assistant restarts with mains already present.

Messages are localised using the Home Assistant language (Polish and English). If the selected
notify service is missing or raises, a warning/error is logged and detection continues.
Notifications are never sent by manual start/end services or by event import.

## Security and privacy

- The integration reads only the entities you select and stores events in Home Assistant's
  local `.storage`. It performs no outbound network requests and has no telemetry.
- It is strictly monitoring-only: no inverter, battery, UPS or relay commands, no service calls
  to other domains except the optional `notify` service you configure.
- No credentials are needed or stored. Diagnostics contain configuration, archive events and
  statistics and never secret values.
- Service `import_events` accepts files only inside the Home Assistant configuration directory
  and limits file size.
- The repository contains only synthetic example data; real lifecycle mapping and migration
  steps are described in [docs/MIGRATION.md](docs/MIGRATION.md).

## Troubleshooting

- **Entity is rejected in the config flow:** it must exist in Home Assistant, belong to the
  `binary_sensor` domain and currently expose `on`, `off`, `unavailable` or `unknown`. Pick a
  mains-availability binary sensor, not a power/energy sensor.
- **Power source shows Unknown:** the power-source sensor displays battery only when the
  backup entity is `on`, grid when the grid entity is `on`. If the grid sensor is unavailable
  and backup is off/unknown, the source stays Unknown by design.
- **No notification:** leave the notification service field empty to disable integration
  notifications; verify the configured service exists (`notify.<name>`). If an external
  automation also sends alerts, disable one path to avoid duplicates.
- **Uptime shows Unavailable:** the archive is unreadable or contains only invalid records; the
  sensor attributes contain `error` and `warnings`, and the card displays them instead of
  reporting 100%. Inspect diagnostics for the stored events.
- **Unexpected extra events after migration:** keep the legacy automations and the integration
  from both writing/alerting during cutover; follow [docs/MIGRATION.md](docs/MIGRATION.md).
- **Card not found:** restart Home Assistant after installation so the integration can register
  `/power_outages/frontend/power-outages-card.js?v=1.0.0`; check the browser console and the
  integration diagnostics.

## Development and testing

```bash
python3.14 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
ruff check custom_components/power_outages tests scripts/validate_distribution.py
ruff format --check custom_components/power_outages tests scripts/validate_distribution.py
python scripts/validate_distribution.py
pytest -q
npm run check   # builds, syntax-checks, validates and functionally tests the card
npm run validate
```

The Python suite uses `pytest-homeassistant-custom-component` (Home Assistant 2026.10.4) and
contains unit tests, real in-memory Home Assistant integration tests, legacy parity tests
against `tests/legacy_reference.py`, restart/duplicate tests, migration/import tests and
notification tests. The Node suite exercises 280+ assertions of the card view model, rendering,
escaping, editor and theme fallback contracts. All fixtures use synthetic data only.

GitHub Actions runs both integration and card jobs on every push to `main` and pull request.

## License

[MIT](LICENSE) © 2026 Marcin Pasiut
