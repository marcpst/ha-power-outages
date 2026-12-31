# Power Outages — technical reference

This short reference describes Power Outages **2.0.1** for maintainers and advanced users.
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
and the archive are unchanged in 2.0.1 (the 2.0.0 runtime computation is extended, not replaced). Never edit `.storage` manually.

## Configuration and migration

The config entry stores `grid_entity`, optional `backup_entity`, optional `notify_service` and
the battery runtime configuration:

| Key | Type | Meaning |
|---|---|---|
| `battery_runtime_mode` | `"disabled"`, `"sensor"` or `"estimate"` | Runtime mode. `disabled` hides the card tile and performs no runtime reads/subscriptions/calculations; `sensor` uses only `runtime_entity`; `estimate` uses load, SOC, capacity and calculation parameters. |
| `runtime_entity` | entity ID or `""` | Existing sensor that reports whole-home hold-up time; units `s`, `min`, `h`, `d`. Used only in `sensor` mode; never falls back to the estimate. |
| `load_power_entity` | entity ID or `""` | Current home load sensor; units `W` or `kW`. Used only in `estimate` mode. |
| `battery_soc_entity` | entity ID or `""` | Battery state-of-charge sensor; unit `%`. Used only in `estimate` mode. |
| `battery_capacity_kwh` | number or `null` | Usable battery capacity in kWh, entered explicitly; never guessed. |
| `battery_min_soc` | number or `null` | Minimum SOC / reserve in % (empty/`null` → 0 %, never read from inverter settings). |
| `battery_efficiency` | number or `null` | Conversion efficiency in % (empty/`null` → 100 %). |

Config entry schema is version `1`, minor version `3`. `async_migrate_entry()` handles older
entries: 2.0.0 entries (minor `2`) get `battery_runtime_mode` inferred — a configured
`runtime_entity` maps to `sensor` (it keeps priority over estimate fields), any estimate input
maps to `estimate`, and an untouched entry maps to `disabled` so the card no longer shows a
permanent „Brak danych” tile; 1.1.0 entries (minor `1`) are backfilled the same way with
`disabled`. Values already stored in `options` are considered (merged data/options). History,
entity IDs and unique IDs are preserved; no re-adding is required.

### Config Flow and Options Flow

Both flows share the same mode-aware wizard steps (translated in `config.step.*` and
`options.step.*`, with `selector.battery_runtime_mode` labels in English and Polish):

1. `user` / `init` — **runtime mode** (`battery_runtime_mode`: existing runtime sensor,
   automatic estimate or disabled), mains grid entity, optional backup entity and optional
   notify service.
2. `runtime_sensor` — shown only for `sensor` mode: `runtime_entity` with unit/value validation.
3. `runtime_load` — shown only for `estimate` mode: instantaneous home load in `W`/`kW`.
4. `runtime_battery` — shown only for `estimate` mode: SOC in `%` and usable capacity in kWh.
5. `runtime_calculation` — shown only for `estimate` mode: reserve and efficiency ranges.

Selecting `sensor` hides load/SOC/capacity/calculation fields; selecting `disabled` finishes
immediately with no runtime fields shown and stores no new runtime validation errors. Hidden
fields from a previous mode are preserved in the entry for a later mode switch but are ignored
by the manager. Every field has a short localized label and `data_description`. Validation
limits: capacity must be `> 0` and `≤ 1000 kWh`; minimum SOC `0–100 %`; efficiency `> 0` and
`≤ 100 %`. Sensor selectors accept `sensor.*` entities only; missing entities, unsupported units
and invalid runtime values return field errors on the step that owns the field.

### Deye/Solarman discovery and entity audit

`custom_components/power_outages/discovery.py` implements a conservative,
HA-import-free `suggest_runtime_entities(states)` used only to prefill **initial values** in the
estimate steps; saved values always win and every proposed entity can be changed.

Detection rules:

- Load: a Deye/Solarman sensor ending exactly in `_load_power` with `unit_of_measurement` `W`
  or `kW`, `device_class: power` and `state_class: measurement`. `_load_ups_power`, phase
  sensors (`_load_l1_power`…), `_grid_power`, `_external_power`, `_internal_power`, `_power`,
  `_pv_power`, `_battery_power` and cumulative-energy sensors are excluded.
- SOC: the primary Deye battery sensor ending exactly in `_battery` with `%`,
  `device_class: battery` and `state_class: measurement`. Pack-level `_battery_1`/`_battery_2`
  sensors are excluded by the exact suffix.
- Ambiguity: candidates are grouped by entity prefix (inverter family). If candidates from more
  than one family exist, nothing is proposed; non-Deye entities are never proposed. A missing
  SOC still allows a unique load suggestion and vice versa.
- Capacity is never proposed: Deye exposes configured/BMS Ah values and a kWh
  `Battery Capacity` sensor that is only an estimate computed while charging/discharging and is
  `unknown` at rest; it is not reliable usable capacity.

Audited Deye entities (real Home Assistant metadata and history, 2026-12-31; values synthetic):

| Entity | Metadata / semantics | Decision |
|---|---|---|
| `sensor.deye_falownik_load_power` (Deye Load Power) | W, `power`, `measurement`; combined power of all three phases; during battery charging grid power ≈ load + charging power + losses, confirming it tracks house load, not grid import | **Selected as load source** and auto-proposed |
| `sensor.deye_falownik_load_l1_power` / `_l2_` / `_l3_` | W, `power`, `measurement`; single phases; sum equals total load | Excluded (components, not whole-house) |
| `sensor.deye_falownik_load_ups_power` | W, `power`, `measurement`; UPS/backup output only (~14 W on grid vs 1504 W house load) | Excluded |
| `sensor.deye_falownik_grid_power`, `_external_power`, `_internal_power` | W, `power`, `measurement`; grid import/CT values; include battery charging (991 W grid vs 493 W load while charging) | Excluded as load; not equal to house load |
| `sensor.deye_falownik_power`, `_pv_power`, `_battery_power` | W, `power`, `measurement`; inverter output/PV/battery flow, not house load | Excluded |
| `sensor.deye_falownik_today_energy_import`, `_today_load_consumption`, totals | kWh, `energy`, `total_increasing`; cumulative energy | Excluded — energy is not power |
| `sensor.deye_falownik_battery` | %, `battery`, `measurement`; primary battery SOC register, exposes BMS SOC attributes | **Selected as SOC source** and auto-proposed |
| `sensor.deye_falownik_battery_1` | %, `battery`, `measurement`; single battery-pack SOC | Excluded (pack-level, ambiguous with multiple packs) |
| `sensor.deye_falownik_battery_capacity` | kWh, `energy_storage`, `measurement`; state `unknown` at rest, description: estimates capacity during (dis)charging | Not used; unreliable for direct available energy and would double-count reserve |
| `number.deye_falownik_battery_capacity`, `sensor.deye_falownik_battery_1_capacity` | Ah settings/BMS capacity (314 Ah) plus nominal 48 V attribute | Not used; not usable kWh, user enters kWh manually |

Because a reliable direct available-energy entity does not exist, the integration uses the
explicit capacity/SOC/reserve/efficiency model. If a real whole-home runtime sensor exists it
should be used in `sensor` mode instead.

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
display precision `0`. It uses the existing manager update mechanism: in `estimate` mode the
manager subscribes only to load/SOC entities; in `sensor` mode only to the runtime entity; in
`disabled` mode it subscribes to none of them. Changes dispatch the same runtime signal used by
the other entities; the sensor never polls (`should_poll = False`) and no additional platform or
duplicate runtime entity is created. Runtime inputs are presentation data only and never affect
outage detection, the archive or notifications.

The sensor state is the number of seconds when `status` is `ok`, otherwise `unknown` (no
invented value; attributes remain available). Attributes: `mode`, `enabled`, `source`
(`runtime_entity`, `estimate` or `none`), `status`, `estimate` (boolean) and, for the active
mode, `runtime_entity` or `load_power_entity`, `battery_soc_entity`, `capacity_kwh`,
`min_soc_percent`, `efficiency_percent`, `load_power_w`, `soc_percent`,
`available_energy_wh`.

Status values: `ok`, `disabled`, `not_configured`, `unavailable`, `invalid_unit`,
`invalid_value`, `no_load`, `stale`. In `disabled` mode `battery_runtime()` returns immediately
(status `disabled`, `enabled: false`, source `none`), `_runtime_entities` is empty, no state
listener or freshness timer is created, and hidden load/SOC/runtime fields cause no reads,
warnings or logs. In `sensor` mode a configured runtime sensor always wins, even if currently
unavailable; there is no fallback to the estimate.

Estimation rules (`custom_components/power_outages/runtime.py`, pure functions):

- `runtime_from_entity(value, unit, reported_at=..., now=...)`: numeric value, unit
  `s`/`min`/`h`/`d`, negative values rejected, seconds rounded to an integer, stale report
  rejected with `stale`.
- `load_power_watts(value, unit)`: numeric value, unit `W` or `kW`, negative values rejected.
- `battery_soc_percent(value, unit)`: numeric value, unit `%`, range `0–100`.
- `estimate_runtime(...)`:
  `available_energy_wh = capacity_kwh * 1000 * max(0, (soc − min_soc) / 100) * (efficiency / 100)`,
  `seconds = round(available_energy_wh / load_watts * 3600)`. Zero load returns `no_load`
  without a value; missing/unknown/unavailable states, unsupported units, missing capacity and
  out-of-range values return no value with the matching status. The specification example
  (16 kWh, 80 % SOC, 10 % reserve, 95 % efficiency, 2 kW) yields 10 640 Wh = 10.64 kWh and
  19 152 s = **05:19:12**. The result is an estimate at the current load, not a guaranteed
  runtime.
- Freshness: Home Assistant `last_reported` (falling back to `last_updated`) is compared with
  `dt_util.utcnow()`; reports older than `MAX_RUNTIME_INPUT_AGE_SECONDS = 300` make the value
  `stale` (`unknown` state, card shows „Brak danych”). The manager schedules one timer for the
  earliest input expiry and re-notifies listeners when it passes; the next fresh state report
  schedules a new deadline. The same freshness rule applies to the configured runtime sensor.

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
card: header title, pill row, data tiles, full-width runtime tile, unified history panel and
tile grids. It is read-only, renders ISO `HH:MM:SS` durations through the shared `.po-clock`
grid (digits plus `h` / `min` / `s` labels centred under each pair of digits), and derives the
availability period names (today, current month, current year) from the Home Assistant time zone
rather than hard-coding them.

- Header: title only (editable via card config, no icon/subtitle) and a status pill. The pill
  reads „Praca z sieci” with a green dot while powered from the grid; during battery operation it
  switches to the battery label and tone. Spacing mirrors the PowerWalker UPS header:
  `.po-head` has `flex-wrap: wrap`, row gap `clamp(4px, 2.4cqw, 8px) * --halcyon-gap`,
  column gap `clamp(6px, 3.1cqw, 12px) * --halcyon-gap`, `min-height: 48px` and
  `margin: 0 0 clamp(8px, 4.1cqw, 12px) * --halcyon-gap`; `.po-top-row` has
  `margin: 0 0 clamp(10px, 4.1cqw, 16px) * --halcyon-gap`, zero padding and no border;
  `.po-pill` has zero outer margin, `min-height: 28px` and Halcyon pad-scaled inline padding;
  the circle uses `--halcyon-circle` with a `50%` fallback.
- Hero tiles: „Źródło zasilania” and „Awaria zasilania” in one row. The source tile is
  highlighted while the house runs from the battery; the outage tile is highlighted while an
  outage is ongoing. The retired backup-power pill and grid-availability strip are not rendered.
- Runtime tile: „Czas podtrzymania”, matching the PowerWalker runtime tile — active Halcyon role
  when a value is available, neutral tile with `—` and a message (`Brak danych` /
  `Brak obciążenia`) otherwise. Estimate values carry a small „Szacunek” tag and
  `data-estimate="true"`; an existing runtime sensor has no estimate tag. When the sensor reports
  `status: disabled` / `mode: disabled` / `enabled: false`, the card omits the runtime markup
  entirely (no tile, no label, no „Brak danych”). Stale inputs remain a visible inactive tile
  with `data-state="stale"` and „Brak danych”.
- Recent outages: one `.po-panel` on Halcyon `--halcyon-surface-2` (HA 6 % mix fallback); the
  `.po-terminal` body uses the same surface token (no recessed well). The header is a native
  button inside an `h3` with `aria-expanded`, `aria-controls="po-history-body"`, a visible
  2px `--po-focus` focus ring and `mdi:history` (MDI icon path) instead of the old `>_` prompt.
  On the right, an `mdi:chevron-down` in a circular surface chip rotates 180° to point up when
  collapsed using `transform var(--ha-dialog-show-duration, 220ms) cubic-bezier(0.4, 0, 0.2, 1)`;
  the reduced-motion media query removes the transition. Clicking the whole header or pressing
  Enter/Space toggles the `hidden` body; state starts expanded, survives hass re-renders and a
  collapse/expand cycle never refetches or discards loaded history. One `po-event` per record
  keeps Start/Stop labels/values in a shared two-column grid with right-aligned duration clocks
  and units.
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
23 token profiles (all 21 modes from Halcyon 1.15.2 plus standard HA light/dark), eight synthetic
data states (healthy, long history, empty history, unavailable, active outage, no load, disabled
runtime, degraded) and 1280/820/520/380 px widths — 736 rendered combinations. It verifies
computed styles against actual fixture tokens, WCAG text contrast, overflow/clipping/overlap,
header geometry against the PowerWalker/Halcyon spacing pattern, Start/Stop and clock-unit
alignment, three-tile rows at regular widths, responsive reflow, hover/focus states,
active/inactive tile roles, hidden disabled runtime tile, and real keyboard (Enter/Space) plus
click disclosure interaction with chevron rotation, focus ring and preserved rows for Halcyon
Modern Dark, HA Default Light and HA Default Dark at all four widths. It also verifies the
reduced-motion rule that removes the chevron transition. The token snapshot is in
`tests/fixtures/theme_profiles.json`; Halcyon is credited in [CREDITS.md](../CREDITS.md) with its
repository link.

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
