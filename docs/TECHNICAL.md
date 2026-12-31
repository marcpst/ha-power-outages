# Power Outages — technical reference

This short reference describes Power Outages **2.0.0** for maintainers and advanced users.
Everyday setup is described in [README.md](../README.md) and [README.pl.md](../README.pl.md).

## What the integration does

`power_outages` is a monitoring-only Home Assistant custom integration. It reads a mains-power
binary sensor, an optional backup-power binary sensor and optional battery runtime inputs,
records outage events in Home Assistant storage and calculates statistics. It does not control
any inverter, battery, relay or UPS. The card is read-only and never calls Home Assistant services.

On startup and after options changes the integration restores the archive from storage. History
is stored under `.storage/power_outages.<entry_id>` with schema `1`; events retain the legacy
record fields (`id`, `start`, `end`, `duration_seconds`, `duration_hms`, `status`,
`status_label`, `start_source`, `end_source`, `note`). Ongoing outage detection, notifications
and the archive are unchanged in 2.0.0. Never edit `.storage` manually.

## Configuration and migration

The config entry stores `grid_entity`, optional `backup_entity`, optional `notify_service` and
the optional battery runtime inputs:

| Key | Type | Meaning |
|---|---|---|
| `runtime_entity` | entity ID or `""` | Existing sensor that already reports whole-home hold-up time; units `s`, `min`, `h`, `d`. Takes priority over the estimate. |
| `load_power_entity` | entity ID or `""` | Home load sensor; units `W` or `kW`. |
| `battery_soc_entity` | entity ID or `""` | Battery state-of-charge sensor; unit `%`. |
| `battery_capacity_kwh` | number or `null` | Usable battery capacity in kWh (explicitly entered, never guessed). |
| `battery_min_soc` | number or `null` | Optional minimum SOC / reserve in % (`null` → 0 %). |
| `battery_efficiency` | number or `null` | Optional conversion efficiency in % (`null` → 100 %). |

Config entry schema is version `1`, minor version `2`. Existing entries created by 1.1.0
(minor version `1`) are migrated on setup by `async_migrate_entry()`; the new keys are
backfilled with empty strings/`null`, so existing configuration, history, entity IDs and unique
IDs are preserved and the integration does not need to be removed or re-added. The Options Flow
edits all fields, validates entities and units, and reloads the entry through the existing
`OptionsFlowWithReload` mechanism.

Validation limits: capacity must be `> 0` and at most `1000 kWh`; minimum SOC `0–100 %`;
conversion efficiency `> 0` and `≤ 100 %`. Sensor selectors accept `sensor.*` entities only;
missing entities, unsupported units and invalid runtime values return form errors.

## Entities

Entity IDs use the canonical pattern `<platform>.power_outages_<key>` for a single entry.
The bundled card discovers these IDs automatically; with several entries, pass explicit
`entities` overrides in the card YAML.

The integration creates 20 sensors and 3 binary sensors:

| Platform | Keys |
|---|---|
| `binary_sensor` | `ongoing` (problem), `grid_available` (power), `backup_power` |
| `sensor` | `power_source`, `status`, `current_duration`, `last_start`, `last_end`, `last_duration`, `count_today`, `count_month`, `count_year`, `count_total`, `time_today`, `time_month`, `time_year`, `time_total`, `average_duration`, `uptime_today`, `uptime_month`, `uptime_year`, `battery_runtime`, `history` |

`sensor.power_outages_history` is the archive/statistics sensor. It exposes event totals,
period counts/times, average duration, recent events (`last_events`, up to 25), all events
(`events`) and uptime attributes. `sensor.power_outages_power_source` states are `grid`,
`battery` and `unknown`; `sensor.power_outages_status` states are `none` and `ongoing`.

Unique IDs are `<config_entry_id>_<key>`. Renaming an entity in the UI does not change its
unique ID and does not break the card when its entity ID still follows the canonical pattern.

### Battery runtime sensor

`sensor.power_outages_battery_runtime` has device class `duration`, unit `s` and suggested
display precision `0`. It uses the existing manager update mechanism: the manager subscribes to
the configured runtime/load/SOC entities with `async_track_state_change_event` and dispatches the
same runtime signal used by the other entities; the sensor never polls (`should_poll = False`)
and no additional platform or duplicate runtime entity is created. Runtime inputs are
presentation data only and never affect outage detection, the archive or notifications.

The sensor state is the number of seconds when `status` is `ok`, otherwise `unknown` (no
invented value). Attributes: `source` (`runtime_entity`, `estimate` or `none`), `status`,
`estimate` (boolean) and, when available, `runtime_entity`, `load_power_entity`,
`battery_soc_entity`, `capacity_kwh`, `min_soc_percent`, `efficiency_percent`,
`load_power_w`, `soc_percent`, `available_energy_wh`.

Status values: `ok`, `not_configured`, `unavailable`, `invalid_unit`, `invalid_value`,
`no_load`. When `runtime_entity` is configured it always wins, even if it is currently
unavailable; the integration does not fall back to the estimate in that case.

Estimation rules (`custom_components/power_outages/runtime.py`, pure functions):

- `runtime_from_entity(value, unit)`: numeric value, unit `s`/`min`/`h`/`d`, negative values
  rejected, seconds rounded to an integer.
- `load_power_watts(value, unit)`: numeric value, unit `W` or `kW`, negative values rejected.
- `battery_soc_percent(value, unit)`: numeric value, unit `%`, range `0–100`.
- `estimate_runtime(...)`:
  `available_energy_wh = capacity_kwh * 1000 * max(0, (soc − min_soc) / 100) * (efficiency / 100)`,
  `seconds = round(available_energy_wh / load_watts * 3600)`. Zero load returns `no_load`
  without a value; missing/unknown/unavailable states, unsupported units, missing capacity and
  out-of-range values return no value with the matching status. The result is an estimate at
  the current load, not a guaranteed runtime.

## Notification language

The exact rule is `language == "pl" → Polish`; every other value, including `en`, `de`, `fr`,
`es`, `pl-PL`, `PL`, empty strings and missing values, uses English.

| Item | Implementation |
|---|---|
| Source of language | `hass.config.language`, read when a notification is built through `OutageManager.notification_language()`. |
| Resolution | `resolve_notification_language()` in `custom_components/power_outages/notifications.py` accepts only the exact string `pl`; anything else returns `en`. |
| Catalogs | `translations/pl.json`, `translations/en.json` and `strings.json`, top-level category `notifications`: `power_lost`, `power_restored`, `power_restored_short`, `power_restored_startup`, each with `title` and `message`. |
| Loading | `async_get_translations(hass, language, "notifications", integrations=[DOMAIN])`. Missing keys fall back to the English catalog; a missing template is logged and skipped without interrupting outage detection. |
| Duration values | `format_duration_notification()` uses Polish units only for exact `pl`, English units otherwise. Other statistics keep their existing formatting. |
| Delivery | The single configured `notify` service. Loss alerts send `data.push.interruption-level: critical` only to `mobile_app_*` services, as in 1.0.0. Other notification kinds never send the critical flag. |

Why the configured instance language: in the audited Home Assistant Core API (2026.12.4)
`hass.config.language` is the only server-side language available to a custom integration.
The auth `User` model and `mobile_app` registration have no per-recipient language field, and
the frontend language is a browser preference. The integration does not read `.storage`,
operating-system, browser or phone settings and does not guess a language. With one configured
recipient this is the instance language of that household; any value other than exact `pl`,
or a missing value, safely falls back to English.

The card's own UI language (`language: auto` or `en` / `pl`) is separate from push
notifications: `auto` follows the Home Assistant frontend/browser locale for card labels only.

## Services

The four services and their backend schemas are unchanged since 1.0.0. Their UI metadata lives
in `custom_components/power_outages/services.yaml`; localized names, descriptions and field
labels/descriptions live under the `services` category in `translations/en.json` and
`translations/pl.json`.

| Service | Purpose | Optional fields |
|---|---|---|
| `power_outages.start_outage` | Open a manual outage event. Never sends a notification. | `entry_id`, `start`, `source` (`live`, `recovered`, `restored`, `manual`, `startup`; default `manual`), `note` |
| `power_outages.end_outage` | Close the open event. Never sends a notification. | `entry_id`, `end`, `source` (`live`, `recovered`, `startup`, `manual`; default `manual`), `note` |
| `power_outages.import_events` | Idempotently import legacy events from `events` or a `path` inside the configuration directory. | `entry_id`, `events`, `path` |
| `power_outages.export_events` | Export stored events as `json` or `csv`. | `entry_id`, `format` (default `json`) |

`entry_id` is required only when more than one integration entry exists. Service metadata is
descriptive only: it does not relax or change the existing validation schemas. Diagnostics now
also include the current `battery_runtime` evaluation under `runtime` and `config`.

## Card configuration

```yaml
type: custom:power-outages-card
title: Power outages
language: auto        # auto | en | pl
show_history: true
history_limit: 5      # integer 1–25
compact: false
entities: {}          # optional role → entity_id overrides
```

`language: auto` picks the card labels from Home Assistant/browser locale and falls back to
English. `history_limit` is clamped to 1–25. `entities` accepts the same keys as the entities
table above (including `battery_runtime`) and is intended for installations with multiple
integration entries.

### Layout and visual architecture

The card is a single-column stack built with the same semantic patterns as the PowerWalker UPS
card: header title, pill row, data tiles, full-width runtime tile, diagnostics-style panel and
tile grids. It is read-only, renders ISO `HH:MM:SS` durations through the shared `.po-clock`
grid (digits plus `h` / `min` / `s` labels centred under each pair of digits), and derives the
availability period names (today, current month, current year) from the Home Assistant time zone
rather than hard-coding them.

- Header: title only (editable via card config, no icon/subtitle) and a status pill. The pill
  reads „Praca z sieci” with a green dot while powered from the grid; during battery operation it
  switches to the battery label and tone.
- Hero tiles: „Źródło zasilania” and „Awaria zasilania” in one row. The source tile is
  highlighted while the house runs from the battery; the outage tile is highlighted while an
  outage is ongoing. The retired backup-power pill and grid-availability strip are not rendered.
- Runtime tile: „Czas podtrzymania”, matching the PowerWalker runtime tile — active Halcyon role
  when a value is available, neutral tile with `—` and a message (`Brak danych` /
  `Brak obciążenia`) otherwise. Estimate values carry a small „Szacunek” tag.
- Recent outages: diagnostics-style `po-panel` with terminal prompt `>_`, recessed `po-terminal`
  body and one `po-event` per record. Start and Stop labels/values form a shared two-column grid
  so dates align left in the same column; durations are right-aligned clocks with units beneath.
- Supply availability: three `Obciążenie`-style tiles (surface, radius, padding, display value)
  with a semantic status dot instead of progress bars.
- Outage statistics: three metric tiles — Last (date and time on separate lines), Average
  (`HH:MM:SS` clock with unit labels) and Total (count with Polish/English plural form and total
  time underneath).

### Appearance and theme independence

The card's CSS has one token layer. Each role resolves in this order:

1. real Halcyon theme token (`--halcyon-*`, provided by the installed theme);
2. standard Home Assistant/Canvas token (`--ha-*`, `--primary-text-color`, `--card-background-color`, etc.);
3. a local fallback only where neither theme provides a suitable token.

Halcyon supplies surface/surface-2/surface-3, text and ink roles, lines, radii, shadows,
typography and numeric weight/spacing, active "on" surface (`--halcyon-on`, `--halcyon-on-ink`,
`--halcyon-on-shadow`, optional `--hx-g` gradient), semantic accents, blur and zoom. Without
Halcyon the active role falls back to `--primary-color` with `--text-primary-color` /
`--halcyon-ink` so light and dark HA defaults keep readable contrast. Theme switching is pure
CSS variable resolution: no theme-name detection or JavaScript is used, and Halcyon files are not
bundled or modified.

The browser regression suite in `tests/test_card_browser_visual.py` loads real card code with
23 token profiles (all 21 modes from Halcyon 1.15.2 plus standard HA light/dark), seven synthetic
data states and 1280/820/520/380 px widths. It verifies computed styles against actual fixture
tokens, WCAG text contrast, overflow/clipping/overlap, Start/Stop and clock-unit alignment,
three-tile rows at regular widths, responsive reflow, hover/focus states and active/inactive
tile roles. The token snapshot is in `tests/fixtures/theme_profiles.json`; Halcyon is credited in
[CREDITS.md](../CREDITS.md) with its repository link.

## Maintenance checks

```bash
npm ci
npm run build
npm run check
python3 scripts/validate_distribution.py

python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q
ruff check custom_components tests scripts
ruff format --check custom_components tests scripts
```

`tests/test_card_browser_visual.py` needs Firefox; set `POWER_OUTAGES_FIREFOX` to its binary if
it is not found automatically and `POWER_OUTAGES_REQUIRE_BROWSER_TESTS=1` to fail rather than
skip when the browser is unavailable.

Changes to version numbers must stay in sync in `manifest.json`, `const.py`,
`package.json`, `src/power-outages-card.js` (`CARD_VERSION`, then rebuild the frontend bundle),
`CHANGELOG.md`, release notes and version tests.
