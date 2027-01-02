# Migrating from the legacy outage archive

This short guide is for installations that used the earlier YAML/script outage solution. It
maps that solution to the `power_outages` integration (current version **3.3.3**) and shows how
to migrate without losing history or sending duplicate notifications. Examples use synthetic
entity names; use your own entities in Home Assistant.

The integration is monitoring-only. It reads existing binary sensors, stores events, calculates
statistics and optionally calls one notification service. It does not control an inverter,
battery, UPS or relay and does not create template sensors or source sensors.

## What replaced what

| Legacy mechanism | Power Outages equivalent |
|---|---|
| Mains-power binary sensor and optional house-on-battery binary sensor | Selected directly in the integration setup as **grid sensor** and optional **backup sensor** |
| `input_boolean` outage flag | `binary_sensor.power_outages_ongoing` |
| `input_datetime` outage start | `sensor.power_outages_last_start`, `sensor.power_outages_current_duration` and `ongoing_start` in the history sensor |
| Legacy source sensor (grid, battery, unknown) | `sensor.power_outages_power_source` (`grid`, `battery`, `unknown`) |
| Legacy backup-status binary sensor | `binary_sensor.power_outages_backup_power`; mains availability is also exposed as `binary_sensor.power_outages_grid_available` |
| Legacy live-status sensor | `sensor.power_outages_status` (`none`, `ongoing`) and `binary_sensor.power_outages_ongoing` |
| Legacy live-duration sensor | `sensor.power_outages_current_duration` (seconds, `hms` attribute, 5 s refresh while ongoing) |
| Legacy last-outage sensors | `sensor.power_outages_last_start`, `sensor.power_outages_last_end`, `sensor.power_outages_last_duration` |
| Legacy statistics/archive sensor (`command_line`) | `sensor.power_outages_history` (total state, legacy-compatible attributes, `events`, `last_events`, uptime) |
| Legacy period count/time sensors | `sensor.power_outages_count_today`, `count_month`, `count_year`, `count_total`, `time_today`, `time_month`, `time_year`, `time_total`, `average_duration` |
| Legacy uptime attributes | `sensor.power_outages_uptime_today`, `uptime_month`, `uptime_year` |
| Legacy template/string automations for status and uptime | Dedicated status, power-source and uptime sensors plus the bundled `custom:power-outages-card` |
| Legacy archive script, `shell_command` bridge and YAML helpers | Integration runtime and Home Assistant storage (no external script or YAML helpers needed) |
| Legacy notification automations | Optional notification service configured in Power Outages; timing and messages are built in |

Additional sensors added by the integration: `last_end`, `last_duration`, `count_today`,
`time_today`, `count_total`, `time_total`, `uptime_today`, `uptime_month`, `uptime_year` and,
since 2.0.0 (runtime configuration moved to the card editor in 2.1.0), `battery_runtime` (legacy integration hold-up sensor retained for compatibility, see [TECHNICAL.md](TECHNICAL.md)).
`sensor.power_outages_history` exposes `total_events`, `total_seconds`, `total_hms`, `ongoing`,
`ongoing_start`, `ongoing_start_local`, `ongoing_seconds`, `ongoing_hms`, `last_start`,
`last_end`, `last_seconds`, `last_hms`, `last_status`, `month_count`, `month_seconds`,
`month_hms`, `year_count`, `year_seconds`, `year_hms`, `avg_seconds`, `avg_hms`, `last_events`
(up to 25 events), `events` and `uptime`. Legacy Markdown templates reading `last_events` or
`uptime` can point at this sensor without changing their template logic.

Entity IDs are canonical `<platform>.power_outages_<key>` for a single integration entry. For
multiple entries the bundled card accepts explicit `entities` overrides — see
[TECHNICAL.md](TECHNICAL.md). Unique IDs are `<config_entry_id>_<key>`.

The legacy archive JSON schema is kept for events: `id` (UUID hex), `start` and `end` (ISO
8601 with local offset, `end: null` while ongoing), `duration_seconds`, `duration_hms`, `status`
(`ongoing`/`finished`), `status_label`, `start_source`, `end_source`, `note`. CSV export uses
UTF-8 with BOM and the legacy columns `id,start,end,duration_seconds,duration_hms,status,start_source,end_source,note`.

## Importing legacy events

Import is explicit and never changes the legacy files.

1. **Back up first.** Copy your Home Assistant configuration and the legacy outage folder
   (`events.json`, `events.csv` and any backup) to a safe place outside the integration.
2. **Install Power Outages** and add the integration with your grid and optional backup binary
   sensors. Leave the notification service empty during the shadow period so only the legacy
   automations notify.
3. **Import the archive** with the `power_outages.import_events` action. Use a file inside your
   Home Assistant configuration directory:

   ```yaml
   action: power_outages.import_events
   data:
     path: relative/path/to/events.json
   ```

   You can also pass the JSON array directly through `events:`. The response reports
   `imported`, `skipped_duplicates`, `skipped_invalid`, `total_events`, `ongoing` and up to 20
   validation messages. Original `id`, timestamps and offsets, source labels and notes are kept;
   durations and status are recalculated for consistency. Invalid records are rejected and
   counted, never silently dropped. Re-importing is idempotent: duplicates are skipped by `id`
   or identical start instant. An open legacy event remains ongoing after import.
4. **Compare before cutover.** Check `sensor.power_outages_history` and the count/time sensors
   against the legacy statistics sensor. Export with `power_outages.export_events` using
   `format: csv` if you need a legacy-compatible report.
5. **Storage:** Home Assistant stores events in `.storage/power_outages.<entry_id>` with schema
   `1`; history survives reloads, options changes, restarts and updates. Do not edit storage
   files manually.

## Cutover

1. Install version 3.0.0. Do the initial import while mains power is stable so both archives
   start from the same state.
2. In the shadow period keep legacy automations running. Confirm power source, grid
   availability, backup status, history totals and statistics look correct, and check that the
   new card renders on a test view. During this period the legacy and new archives are
   independent; do not import repeatedly unless needed (duplicates are skipped).
3. Configure the notification service in Power Outages options. Manual start/end services do
   not send notifications. Test your phone service safely without creating a fake outage in
   history; see [TECHNICAL.md](TECHNICAL.md) for the exact language rule and limits.
4. Disable — do not delete — the legacy outage detection, registration, restart reconciliation
   and notification automations. Confirm there are no duplicate notifications and that new
   entities update during normal operation.
5. Remove legacy YAML helpers, `shell_command` entries, template sensors, `command_line`
   sensors, the archive script and its cron if any only after the new path has been verified.
   Keep the original archive folder unchanged as a migration archive outside active
   configuration.

## Rollback

Before removing the legacy files, rollback consists of re-enabling the legacy automations,
disabling the Power Outages notification service and removing the new integration entry if
desired. The legacy archive was never modified, so its files remain usable. Do not import
again until the duplicate-skip behaviour is checked. After legacy files have been archived,
restore them from your backup first. The new integration keeps its own stored history, so
removing it later does not alter your legacy backup.

## Notification changes in 1.1.0

Notification timing, conditions and recipients did not change in 1.1.0. Text now comes from
localized catalogs: exactly `pl` selects Polish, every other or missing configured language
selects English. The immediate power-loss alert keeps the critical interruption level for
Home Assistant Companion `mobile_app_*` services; all other messages remain non-critical.

## Changes in 2.0.0

- Existing entries and configurations keep working without changes; the config entry is
  migrated automatically (minor version `1` → `2`) and the new runtime keys are backfilled with
  empty defaults. History, entity IDs, unique IDs and notifications are unchanged.
- A new sensor, `sensor.power_outages_battery_runtime`, is added to every entry. It shows
  `unknown` until a runtime sensor or the estimation inputs are configured. (Historically this
  was done in **Configure**/Options Flow; since 2.1.0 runtime configuration belongs to each
  Lovelace card editor and the Options Flow no longer contains runtime fields — see
  [Changes in 2.1.0](#changes-in-210).) No re-adding of the integration is required.
- The card was rebuilt around the PowerWalker UPS visual patterns: title plus „Praca z sieci”
  pill, highlighted source/outage tiles, a „Czas podtrzymania” tile, a diagnostics-style
  „Ostatnie awarie” panel, three availability tiles without progress bars and renamed outage
  statistics („Ostatnio”, „Średnio”, „Łącznie”). The backup-power pill, grid-availability section
  and the old „Sieć” header label were removed.

## Changes in 2.0.1

> Historical note: the Options Flow runtime wizard described in this section was superseded by
> the per-card runtime editor in 2.1.0. The legacy integration sensor and its stored settings are
> preserved for compatibility; new runtime configuration is done only in the card editor/YAML.

- The config entry is migrated automatically (minor version `2` → `3`). A 2.0.0 entry with a
  configured runtime sensor keeps that sensor (`battery_runtime_mode: sensor`); an entry with
  estimate inputs keeps estimating (`estimate`); an entry with no runtime configuration becomes
  `disabled`, so its permanently empty „Brak danych” tile disappears until you enable the
  feature in **Configure**. History, entity IDs, unique IDs, services and notifications are
  unchanged and no integration re-add is needed.
- **Configure** (Options Flow) now starts with the runtime mode and leads through only the
  relevant steps: existing runtime sensor, or home load → battery storage → calculation
  parameters. **Disabled** finishes immediately and hides all runtime settings. Unambiguous
  Deye/Solarman load (`sensor.deye_falownik_load_power`) and primary battery SOC
  (`sensor.deye_falownik_battery`) entities are proposed as initial values in the estimate
  steps and can be changed; usable capacity in kWh must be entered manually.
- The runtime estimate rejects stale load/SOC reports older than 5 minutes and no longer
  calculates or subscribes to inputs when disabled; `sensor.power_outages_battery_runtime`
  gains `mode` and `enabled` attributes and the `disabled`/`stale` statuses.
- The card header spacing now follows the PowerWalker UPS pattern and Halcyon spacing tokens
  (header outer margins, title-to-pill gap, gap to the next section, pill padding/alignment).
  The „Ostatnie awarie” section uses an `mdi:history` icon, one unified Halcyon surface for
  header and body, and a clickable accessible header that expands/collapses the history with an
  animated chevron (keyboard, focus ring, `aria-expanded`, reduced-motion support; expanded by
  default). Records keep the Start/Stop layout; other sections and outage detection are
  unchanged.

## Changes in 2.1.0

- **Runtime configuration moved from the integration Options Flow to each Lovelace card.**
  **Settings → Devices & services → Power Outages → Configure** now contains only the mains grid
  entity, optional backup entity and optional notification service. Battery runtime mode,
  entities, capacity and calculation parameters are configured per card in the visual editor
  section **Backup runtime** (`Czas podtrzymania`) or under `runtime:` in card YAML. Several cards
  can use different settings independently. The integration still performs the calculation via
  the dedicated `power_outages/runtime_calculate` WebSocket operation; no second JavaScript
  calculator is used and no global sensor/entry is created per card.
- **Automatic migration (config entry minor version `3` → `4`):** legacy runtime keys are kept in
  `entry.data` so the existing `sensor.power_outages_battery_runtime` and old cards continue
  working with their saved legacy behavior; the same keys are removed from `entry.options`.
  History, entity IDs, unique IDs, services, notification settings and card modules are
  preserved; no re-add is needed. The integration does **not** copy legacy runtime settings into
  cards or modify dashboards. Cards without a `runtime` section remain in 2.0.x compatibility
  mode and display the legacy runtime sensor; an existing card keeps working without immediate
  edits. To use the new per-card calculation, open the card editor, choose a mode in **Czas
  podtrzymania / Backup runtime**, fill the fields and save.
- **Card editor:** the runtime section offers three modes — existing runtime sensor, automatic
  calculation or disabled. Automatic calculation shows all five fields on one screen (no extra
  confirmation step): searchable entity selectors (`ha-entity-picker` in Home Assistant, native
  fallback select elsewhere) for home load and battery SOC, and numeric inputs with ranges,
  steps and units for usable capacity (kWh), minimum SOC (%) and efficiency (%). When
  unambiguous Deye/Solarman entities exist, the editor proposes `sensor.deye_falownik_load_power`,
  `sensor.deye_falownik_battery`, 16 kWh, 10 % and 95 % as initial values; every field can be
  changed and the proposals are not runtime fallbacks. Selecting sensor mode hides calculated
  fields; selecting disabled hides all runtime fields and makes no backend runtime calls.
- **Backend validation and states:** the shared algorithm remains `available = capacity × 1000 ×
  (SOC − min_soc) / 100 × efficiency / 100` Wh and `seconds = available / load_W × 3600`; the
  control example remains 16 kWh, 80 % SOC, 10 % reserve, 95 % efficiency and 2 kW → 05:19:12.
  New validation rejects energy counters as load, capacity ≤ 0 or > 1000 kWh, efficiency ≤ 0
  or > 100 %, minimum SOC outside 0–100 %, and SOC below the minimum (no value). Zero load shows
  **Brak obciążenia**, incomplete configuration **Nie skonfigurowano**, unavailable/invalid/
  stale/communication-error **Brak danych**; no `Infinity`/`NaN` or raw exception is shown.
  Inputs older than 5 minutes are stale and are refreshed at their `valid_until` deadline.
- **Brand icon:** a new original icon replaces the previous `brand/icon.png`; exports are
  `brand/icon.png` (256×256) and `brand/icon@2x.png` (512×512), with vector source in
  `docs/branding/`. Home Assistant 2026.3+ loads local brand assets directly; no separate
  `home-assistant/brands` PR is required. The Marketplace icon URL is populated by Home
  Assistant's release sync; see [TECHNICAL.md](TECHNICAL.md#brand-icon-and-marketplace).

## Changes in 2.2.0

- **No breaking migration for existing installations.** Config entry version/minor version stay
  `1`/`4`; migration logic from 2.1.0 is unchanged. Legacy runtime settings remain in
  `entry.data`, `sensor.power_outages_battery_runtime`, all entity IDs/unique IDs, services,
  notifications and outage detection are unchanged. Existing dashboards are not modified
  automatically and no integration re-add is needed.
- **Per-card configuration stays in the card editor/YAML.** Section **Czas zasilania z
  magazynu / Battery backup time** replaces the old **Czas podtrzymania / Backup runtime**
  wording and misleading "dla tej karty" description. Options Flow still contains only the grid,
  backup and notification fields. Each runtime parameter now has an explicit source:
  `soc_source` (`entity`/`manual`), `capacity_source` (`auto`/`entity`/`calculated`/`manual`),
  `load_entity`, `min_soc_source` (`default`/`manual`/`entity`) and `efficiency_source`
  (`default`/`manual`/`entity`). Automatic calculation defaults to minimum SOC 10 % and
  efficiency 95 % without confirmation; these are labelled defaults, not measurements.
- **Backward compatibility with 2.1.0 YAML and cards.** A 2.1 calculated payload with
  `load_entity`, `soc_entity`, `capacity_kwh`, `min_soc`, `efficiency` is still accepted as the
  2.1 schema (including its old omitted-field defaults), and the old and new models can coexist in
  different cards. Opening a legacy calculated card in the 2.2 editor maps its manual capacity and
  numeric values to explicit sources without deleting them; the card emits the extended model
  only after the user changes runtime settings. Cards without a `runtime` section continue
  reading the legacy integration sensor. No automatic dashboard/config rewrite is performed;
  review the generated YAML before committing any manual migration.
- **Deye storage profile and recognition.** The integration includes a Deye SE-F16-C LV profile
  (LiFePO4, 51.2 V, 314 Ah, nominal ≈16.08 kWh, catalog 16 kWh, manufacturer usable 14.4 kWh at
  90 % DoD). Recognition uses Device/Entity Registry and BMS evidence only; a Deye inverter model
  (`SG0*LP3`/SUN-...) never implies a battery model. The real audited Deye installation does not
  expose a battery model, so auto mode reports `unknown_battery_model` and requires selecting the
  profile, using a capacity entity/calculation or manual kWh. The formula is unchanged: 16 kWh
  nominal with default 10 % minimum SOC gives the documented 14.4 kWh usable once (no second DoD
  factor); the control example 16 kWh / 80 % / 10 % / 95 % / 2000 W remains **05:19:12**.
- **Validation and statuses.** Load must be a power entity (`device_class: power`, `W`/`kW`, no
  energy counters); capacity sources validate units/semantics, conflicting inputs are rejected,
  module count is integer 1–64 and topology is applied only where meaningful (profile supports
  parallel 51.2 V units only). New statuses include `stale_data`, `unknown_device`,
  `unknown_battery_model`, `missing_capacity`, `invalid_modules`, `invalid_topology` and
  `ambiguous` recognition; every error still renders **— / Brak danych** without raw exceptions.

## Changes in 2.2.1

- **Compatibility-only patch.** Config entry version/minor version stay `1`/`4`; archive format,
  storage version, entity IDs, unique IDs, services, notifications and dashboards are unchanged.
  No migration or re-add is required.
- **Legacy status `stale` restored.** `sensor.power_outages_battery_runtime`, the legacy
  `power_outages/runtime_calculate` command in `sensor` mode and the 2.1 calculated payload
  return status `stale` for stale inputs again. The entity remains `unknown` with no value.
- **New 2.2 contract unchanged.** Source-based 2.2 calculations still return `stale_data` for
  stale live inputs; all other runtime statuses keep their previous values. No UI or
  configuration behavior changes.


## Changes in 3.0.0

- **Simplified runtime configuration.** Automatic manufacturer/model/battery-profile recognition,
  built-in profiles, module/module-count calculations, voltage/Ah calculations, manual SOC and
  efficiency settings are removed from the active model. The editor now exposes six universal
  parameters: mains grid entity, battery capacity (entity in Wh/kWh or manual + unit), live SOC
  entity (%), minimum SOC (manual/entity, default 10 %), maximum SOC (manual/entity, default
  100 %) and live house-load power entity (W/kW). No capacity, reserve or efficiency is guessed.
- **Formula without efficiency.** `effective_soc = min(soc, max_soc)`,
  `available_energy_kwh = capacity_kwh * max(0, effective_soc - min_soc) / 100`,
  `runtime = available_energy_kwh / load_kw`. The control example 16 kWh / 80 % / 10 % / 100 % /
  2 kW gives 11.2 kWh and **05:36:00**. Efficiency, profiles and catalogue data are not applied.
- **Editor rebuild.** Fieldset/legend hierarchy is Karta Power Outages → Czas zasilania z
  magazynu → Dane pomiarowe → Magazyn energii → Powiadomienia. Native `ha-entity-picker` renders
  its own single label; the outer duplicate label was removed at the DOM source. Conditional
  source fields, adjacent capacity units, inline validation, unified Halcyon/HA form tokens,
  desktop two-column and mobile single-column layouts are covered by tests.
- **Card UI.** Header margins/pill spacing follow the PowerWalker UPS/Halcyon pattern. The runtime
  tile keeps the dominant HH:MM:SS clock and adds compact configuration/available-energy/SOC/range/
  load rows. No data shows **— / Brak danych**, zero load shows **— / Brak obciążenia**, the
  estimate tag remains on grid, and disabled legacy runtime cards render nothing and perform no
  calculations. Recent outages keeps its unified panel, uses the Home Assistant history icon and
  collapsible header with animated chevron, keyboard/ARIA/focus support and reduced motion; the
  existing Start/Stop/clock/status row layout is unchanged.
- **Notifications.** Outage and restore notifications are independently configurable
  (enabled/title/message/icon/priority). Arbitrary SOC thresholds have stable IDs, optional name,
  title/message/icon/priority/enabled, descending sort and duplicate/range validation. SOC alerts
  trigger on downward crossings only during confirmed outages with confirmed battery supply, once
  per threshold per outage cycle; handled IDs and cycle identity persist in a dedicated Store key.
  Template variables are `{soc}`, `{threshold}`, `{duration}`, `{load}`, `{runtime}`,
  `{capacity}`, `{name}`; unknown placeholders remain untouched. Extended notify metadata falls
  back safely to title/message; message contents are not logged. The configured notify service
  and legacy notifications remain compatible.
- **Migration safety.** Config entry version/minor stays `1`/`4`; 23 entities and their
  `entity_id`/`unique_id`/`device_class`/units, archive Store format, uptime/downtime definitions,
  statistics, services and events are unchanged. No history is reset and no dashboard is edited
  automatically. Cards without `runtime` still use `sensor.power_outages_battery_runtime`; legacy
  `runtime: {mode: sensor, runtime_entity: ...}` and hidden `runtime: {mode: disabled}` remain
  accepted. Old profile/module/efficiency fields are not copied into the new calculation config;
  equivalent capacity/min/max/load/SOC entity settings are mapped where they exist. Runtime and
  notification settings edited in the card are mirrored via admin `power_outages/settings_save`
  for autonomous alerts; non-admins can still edit YAML locally but backend save reports
  read-only.
- **Tests and docs.** Added schema-3 calculation/validation/status tests, notification validation
  and payload fallback tests, SOC crossing/dedup/restart/cycle/settings tests, rewritten Node
  card/runtime tests and a real Firefox suite (23 theme profiles, responsive widths for card and
  editor, contrast, token, disclosure, hover, label/validation workflow and screenshot PNG
  checks). New synthetic screenshots cover Halcyon dark/light, HA default dark/light, desktop and
  mobile editor, single/multiple SOC thresholds and outage/restore configuration. Vendor-specific documentation and examples were removed from the current guides; historical release notes 1.1.0–2.2.1 remain archived unchanged.

## Changes in 3.1.0

- **Frontend-only visual release.** No Python backend module, entity, service, event, archive
  format, detection state machine, uptime/downtime definition, statistics calculation,
  notification mechanism or config entry migration changed. Existing history, IDs and
  `unique_id` values remain untouched; no production Home Assistant data is modified or migrated.
- **Card presentation.** The runtime tile is renamed **Czas podtrzymania** / **Battery backup
  time**, uses a two-column clock + metrics layout with a subtle token divider (stacked on narrow
  cards without resizing the clock), drops the **Szacunek** tag and highlights only during a
  confirmed outage. Source/outage tiles use circular 40 px icon wells, labels to the right and
  values aligned left to the well without helper descriptions. Availability and statistics become
  shared-surface panels with three equal areas, split smaller units and subtle separators, without
  standalone headings; all data and row formatting are unchanged. Recent outages keeps its unified
  surface, `mdi:history` icon and collapse behavior.
- **Per-card visibility and order.** The editor gains **Widoczność i kolejność** with six simple
  rows (name, visibility checkbox, numeric position select); settings persist in YAML `layout:
  {order: [...], hidden: [...]}` per card with backward-compatible defaults and legacy
  `show_history: false` mapping. Hidden elements remember their position; reordering is
  deterministic without duplicates. No drag-and-drop or global settings are introduced.
- **Tests and screenshots.** Node tests expanded (733 functional + 302 runtime assertions) plus a
  targeted Firefox 3.1 matrix (4 themes × 2 widths × 2 states, desktop/mobile layout editor,
  disclosure/reduced motion) and twelve new synthetic screenshots; the full 23-profile extended
  browser suite remains available for periodic verification.

## Changes in 3.1.1

- **Frontend-only visual refinement.** No Python backend module, entity, service, event, archive
  format, detection state machine, uptime/downtime definition, statistics calculation,
  notification mechanism, migration or config entry version changed; existing history, entity
  IDs and `unique_id` values remain untouched and nothing is deployed to production Home
  Assistant.
- **Metric tiles and runtime disclosure.** Source/outage tiles use the exact PowerWalker
  metric-tile gap (8 px scaled by `--halcyon-gap`), 84 px minimum height and 10/12 px scaled
  padding. The runtime tile keeps its unchanged clock size with PowerWalker auto vertical margins
  inside a 96 px time area and adds a subtle horizontal separator with a centered disclosure
  button for collapsible two-column parameters (capacity/SOC/load left, available energy/range
  right). Collapse state is local to the card instance, uses native button semantics with
  `aria-expanded`/`aria-label`, keyboard focus and reduced-motion handling, and never refetches
  data.
- **Availability and statistics.** Both panels share unified padding and fixed row tracks so
  labels, values and captions align across cells; captions are compact (`0 awarii`,
  `2 awarie (00:07:00)`) and omit duration for zero outages. All existing percentages, counts,
  dates, clocks and total values are unchanged.
- **Tests and screenshots.** Node tests expanded to 771 functional + 303 runtime assertions; the
  targeted Firefox 3.1.1 matrix covers 48 card renders (4 themes × 2 states × six widths
  390/430/768/1024/1440/360) plus runtime disclosure interactions, contrast and overflow checks,
  and eight new synthetic screenshots. The 23-profile extended matrix (1,740 card renders) and
  backend pytest suite remain in CI.

## Changes in 3.1.2

- **Frontend-only refinement.** No Python backend module, entity, service, event, archive format,
  detection state machine, `OutageManager`, uptime/downtime definition, statistics calculation,
  runtime formula, notification mechanism, migration or config entry version changed; existing
  history, entity IDs, `unique_id` values, units and configuration compatibility remain untouched.
  Nothing is deployed to production Home Assistant and no user data is modified.
- **Recent outages header and persistence.** The `mdi:history` icon uses the same 40 px circular
  `.po-icon-well` pattern as the metric tiles. The whole header remains a keyboard-accessible
  button with `aria-expanded`, animated chevron, visible focus and reduced-motion support; its
  expanded/collapsed state now persists per card instance in browser `localStorage`
  (`power-outages-card.ui.v1.<instance_id>.history`) across refresh and view switches, with an
  auto-generated `instance_id` preserved in card configuration. State is independent between cards,
  never written to Home Assistant backend storage/entities, and safely defaults to expanded when
  storage is blocked, corrupt or cleared. History fetching and rows are unchanged and no refetch
  occurs on toggle.
- **Local runtime clock.** The `HH:MM:SS` clock counts down locally once per second from the
  accepted runtime result timestamp: one interval per visible card, updates limited to clock digits
  and accessible labels, no full-card render, no `setConfig`, no WebSocket call per tick, scroll
  position preserved, pause while hidden with catch-up on return, cleanup on disconnect and no
  duplicate timer on reconnect. Backend runtime calculation, statuses and legacy contracts are
  unchanged.
- **Supply availability.** Rebuilt as one shared tile with three independent concentric SVG rings
  (today outer, month middle, year inner) on the left and three matching value/label text rows on
  the right, using Halcyon chart/palette tokens with HA/semantic fallbacks. The decorative SVG is
  `aria-hidden`; the text list exposes the same percentages. Statistics, outage cards, historical
  data and height/spacing of the rest of the card are preserved.
- **Tests and screenshots.** Node tests expanded to 857 functional + 303 runtime assertions; the
  targeted Firefox 3.1.2 matrix covers 48 card renders (4 themes × 2 states × six widths
  390/430/768/1024/1440/360), real clock probe (node identity, scroll, interval count, WebSocket
  count, hidden/visible, disconnect/reconnect, disabled neighbour isolation), real persistence
  flow (collapse, reload, view switch, two instances, config edit, clear storage), contrast and
  overflow checks, and twelve new synthetic screenshots. The 23-profile extended matrix (1,740
  card renders, 24 editor layouts) and backend pytest suite remain in CI.

## Changes in 3.1.3

- **Frontend-only visual refinement.** No Python backend module, entity, service, event, archive
  format, detection state machine, `OutageManager`, uptime/downtime definition, statistics
  calculation, runtime or SOC formula, notification mechanism, migration or config entry version
  changed; existing history, entity IDs, `unique_id` values, units, services, events and
  configuration compatibility remain untouched. Nothing is deployed to production Home Assistant
  and no user data is modified.
- **Availability heading and 50:50 body.** Supply availability gains a visible localized header
  ("Dostępność" / "Availability") with the same 40 px round `.po-icon-well` and header typography as
  the other card sections (`mdi:chart-donut`). The tile body is split into equal chart/legend halves
  with a subtle inset `--po-line-soft` vertical divider; the chart is centered with token-scaled
  margins and clamped to 108–160 px while keeping 1:1 proportions. The ring radii now map today to
  the inner ring, current month to the middle ring and current year to the outer ring; period
  colors remain attached to the period tokens and match the legend values.
- **Availability legend and interaction.** Values use the smaller Halcyon typographic scale
  (`--po-fs-l` to `--po-fs-xl`), with a smaller muted unit, period label and localized outage-count
  line per row (`Dzisiaj: 0 awarii`, `Styczeń: 2 awarie`, `2027: 6 awarii`; EN singular/plural
  from the same data and existing month/period localization). Rings are gently muted by default.
  Hovering a ring highlights the matching legend value/label/count and hover/focus on a legend row
  highlights the matching ring via pure CSS `:has()` and stable period keys; values, data sources,
  period definitions and uptime logic are unchanged. Legend rows are keyboard-focusable with a
  visible focus outline; reduced motion, high contrast and forced-colors are supported without
  adding buttons or theme variants.
- **Outage statistics headers.** Three equal columns keep their subtle separators and data while
  each header becomes `[icon in shared round well] [label]`: `mdi:history` for Last/Ostatnio,
  `mdi:timer-outline` for Average/Średnio and `mdi:counter` for Total/Łącznie. All three icon wells
  share the same 40 px / 18 px geometry, background, alignment and 8 px scaled gap, with a uniform
  40 px header track. The Last/Ostatnio caption now shows only the last outage duration (`HH:MM:SS`)
  and removes the redundant "1 awaria" text; date, time, duration, empty state and all calculations
  are preserved.
- **Halcyon and fallback themes.** All new colors, spacing, typography, radii and separators use
  the existing Halcyon → HA → local fallback token layer; Halcyon Modern Dark/Light and HA Default
  Dark/Light were checked for contrast and layout. No backend files changed.
- **Tests and screenshots.** Node tests expanded to 887 functional + 303 runtime assertions; the
  targeted Firefox 3.1.3 matrix covers 48 card renders (4 themes × 2 states × six widths
  390/430/768/1024/1440/360), a real-pointer and keyboard availability probe at 4 themes ×
  390/1440 px (ring hover, legend hover both directions, focus-visible, reduced motion), contrast,
  overflow and interaction checks, plus eleven new synthetic screenshots. The preserved 23-profile
  extended matrix (1,740 card renders, 24 editor layouts) and backend pytest suite run in CI.

## Changes in 3.1.4

- **Frontend-only visual refinement.** No Python backend module, entity, service, event, archive
  format, outage detection/return handling, `OutageManager`, uptime/downtime definition, statistics
  calculation, runtime/SOC formula, notification mechanism, migration, config entry version or
  stored user data changed; all 23 entities, `entity_id`/`unique_id` values, units, services,
  events and configuration compatibility are untouched. Nothing is deployed to production Home
  Assistant.
- **Availability header matches the source tile.** The Availability heading now uses the same
  shared `.po-tile-head` construction, 40 px `.po-icon-well`, 18 px `mdi:chart-donut` icon,
  `.po-tile-name` typography, muted label ink, 10/12 px scaled padding, 10 px icon-to-title gap and
  vertical alignment as the Power source tile. Bespoke availability title/icon colours, font weight
  and 14 px padding overrides were removed.
- **Merged, localized availability captions.** The separate period-label and count rows are replaced
  by one muted caption per value: `Dzisiaj (0 awarii)`, `Styczeń (2 awarie)`, `2027 (6 awarii)`;
  English uses `Today (0 outages)` with the existing singular/plural forms. The period name appears
  once, and the count still comes from the exact same period data as the uptime percentage (never a
  rolling 30-day or recomputed value). Availability percentages, ring order (today inner, month
  middle, year outer), colours, 50:50 split, inset vertical divider, hover/keyboard highlighting,
  reduced-motion, forced-colors and high-contrast rules are preserved.
- **Availability spacing.** The body now uses symmetric `--po-panel-pad-block` (10 px scaled)
  top/bottom padding and a `clamp(10px, 2.8cqw, 16px)` × `--halcyon-gap` legend group gap. Values
  stay clear of the header/body boundary and bottom edge, the three groups have equal gaps and the
  legend is optically centred in the right column without per-row offsets or chart changes.
- **Three independent statistics tiles in a 2 + 1 grid.** The shared statistics panel and its
  separators were replaced by one `.po-stat` base component rendered as three independent articles,
  each with its own `--po-surface-tile` background, `--po-radius-tile` radius, tile shadow, shared
  10/12 px scaled padding and shared icon-well header (`mdi:history`, `mdi:timer-outline`,
  `mdi:counter`). An explicit two-column grid puts Last and Average side by side in row one and
  Total full-width in row two; at ≤340 px card width the same tiles stack into one column. Header
  typography/gap/icon geometry now exactly matches the source tile; mobile font shrinking was
  removed. Data, calculations, HH:MM:SS formatting, duration-only Last caption and empty states are
  unchanged.
- **Halcyon and fallback themes.** All new styling uses the existing Halcyon → Home Assistant →
  local fallback token layer with no second theme variant or hard-coded colours. Halcyon Modern
  Dark/Light, HA Default Dark/Light and Halcyon Porcelain Dark/Light are covered.
- **Tests and screenshots.** Node tests cover 894 functional + 303 runtime assertions; the minimal
  targeted Firefox 3.1.4 matrix covers four themes × widths 390/1440 px × normal/outage =
  16 card renders, a real pointer/keyboard availability interaction probe, overflow/contrast checks
  and ten new synthetic screenshots. The preserved full browser matrix (1,740 card renders,
  24 editor layouts) and backend pytest suite run in CI; no backend file changed.

## Changes in 3.1.5

- **Frontend-only visual refinement.** No Python backend module, entity, service, event, archive
  format, outage detection/return handling, `OutageManager`, uptime/downtime definition, statistics
  calculation, runtime/SOC formula, notification mechanism, migration, config entry version or
  stored user data changed; all 23 entities, `entity_id`/`unique_id` values, units, services,
  events and configuration compatibility are untouched. Nothing is deployed to production Home
  Assistant and the existing archive/history data and uptime/downtime definitions are preserved.
- **Recent outages header and chevron.** The disclosure header now reuses the shared `.po-tile-head`
  + 40 px `.po-icon-well` + 18 px `mdi:history` + `.po-tile-name` construction with the same muted
  ink, typography, 10 px scaled gap and 10/12 px scaled padding as the other tiles; the history-only
  `.po-panel-title`/`.po-history-icon` styles were removed. Expanded points up (`rotate(180deg)`),
  collapsed points down (`rotate(0deg)`), with the existing transform transition, reduced-motion
  handling, native-button keyboard access, focus-visible outline, `aria-expanded` and `localStorage`
  persistence. Collapsing keeps the loaded rows in the DOM; re-expanding never refetches history.
- **One global tile spacing token.** `.po-layout` and `.po-stats` both use `gap: var(--po-gap)`;
  separate clamped row/column gaps and the compact content-gap override were removed so adjacent
  source/status, runtime, history, availability and statistics tiles share one rhythm.
- **Availability padding and ring intensity.** The body uses `--po-panel-pad-block`,
  `--po-panel-pad-inline` and an optically lighter
  `--po-availability-pad-bottom: calc(var(--po-panel-pad-block) / 2)` without child offsets. All
  rings derive from one `--po-ring-color` Halcyon accent base and differ only in intensity: inner
  today 92% arc / 18% track / 28% glow, middle month 72% / 13% / 22%, outer year 52% / 9% / 16%.
  Ring order, radii, stroke width, legend captions (`.po-availability-caption`), period values and
  hover/focus highlights are unchanged; high contrast keeps a stronger intensity ladder.
- **Last tile.** Uses `mdi:calendar-clock`; finished outages show the prominent date, one line
  `HH:MM:SS · HH:MM:SS` start/end with a same-colour middle dot, and the duration below. End time is
  read from the stored event (`last_end`), never recomputed on the frontend. Active outages show
  `start · Trwa/Ongoing` without a faked end time; empty archives keep their placeholder.
- **Average rolling-average chart.** The dominant single value is replaced by a Halcyon
  temperature-sensor-style chart (`po-stat-average-chart`) built on `viewBox="0 0 100 40"` with an
  18% accent area and a 2 px rounded non-scaling line. Each point is a completed outage; its value
  is the arithmetic mean of the last at most five completed outages in chronological order. The
  active outage and missing/invalid timestamps or durations are excluded; fewer than two valid
  points show the existing dash empty state with a localized insufficient-data message and no line.
  The integration average in the model and `sensor.power_outages_average_duration` is not replaced,
  and the chart is not recomputed on the runtime clock tick.
- **Total equal to the other statistics tiles.** `.po-stat--total { grid-column: 1 / -1; }` was
  removed; Total is one base-size tile left-aligned in row two with an empty second cell, with
  unchanged count and total duration. Last/Average/Total keep the existing `.po-stat` base,
  surfaces, padding and shared headers; at ≤340 px they stack in one column.
- **Tests and screenshots.** Node tests cover 961 functional + 303 runtime assertions; the targeted
  Firefox 3.1.5 matrix covers four themes × widths 390/1440 px × normal/outage = 16 card renders,
  real pointer/keyboard availability probes, shared header/spacing/Last/Average/Total checks,
  overflow/contrast and eleven new synthetic screenshots. The preserved full browser matrix
  (1,740 card renders, 24 editor layouts) and backend pytest suite run in CI; no backend file
  changed.

## Changes in 3.2.0

- **Frontend-only visual and interaction update.** No Python backend module, entity, service, event,
  archive format, outage detection/return handling, `OutageManager`, uptime/downtime definition,
  statistics calculation, rolling-average window calculation, runtime/SOC formula, notification
  mechanism, migration, config entry version or stored user data changed; all 23 entities,
  `entity_id`/`unique_id` values, units, services, events and configuration compatibility are
  untouched. Nothing is deployed to production Home Assistant and the existing archive/history
  data and uptime/downtime definitions are preserved.
- **Availability spacing and one shared ring accent.** Removed
  `--po-availability-pad-bottom: calc(var(--po-panel-pad-block) / 2)`. `.po-availability-body` now
  uses symmetric `var(--po-panel-pad-block) var(--po-panel-pad-inline)` with no child offsets. The
  per-period intensity variables (`--po-ring-arc-mix`, `--po-ring-track-mix`,
  `--po-ring-glow-mix`) and period-specific ink mixes were removed: every `.po-ring-arc` uses the
  same `--po-ring-color` (`--halcyon-accent` → `--primary-color` → `--accent-color` → local
  fallback), every `.po-ring-track` uses one shared 18% accented tint and base legend values use
  one shared accent-derived ink. Ring radii, order, stroke width, percentages, captions
  (`.po-availability-caption`) and data are unchanged.
- **Availability hover/focus.** Hovering a ring or its legend row, or keyboard-focusing a legend
  row, sets the matching ring to full opacity and highlights it with `--po-ring-highlight`
  (`color-mix(in srgb, var(--po-ring-color) 80%, white)`) and a stronger same-accent glow while
  muting the other rings to 55% opacity; the matching legend value and caption also brighten. The
  bidirectional `:has()` linking, keyboard `:focus-visible` outlines, reduced-motion transition
  removal and high-contrast overrides remain; no cycle-dependent colour changes were added.
- **Average preview clipping.** The Average tile remains a `.po-stat` tile with shared header and
  `mdi:timer-outline`/title, but its preview chart is now an absolute bottom layer
  (`left/right/bottom: 0`, `overflow: hidden`, `pointer-events: none`, z-index below text) inside
  the rounded, `overflow: hidden` tile. The line and area fill are clipped by the tile shape like
  the PowerWalker UPS temperature tile; no clip-path, masking, duplicated chart or overflow visible
  escape remains.
- **Average history dialog.** The Average tile is a native `<button type="button">` with
  `aria-haspopup="dialog"`, `aria-controls="po-average-dialog"` and a localized accessible label.
  It opens a native top-layer `<dialog>` inside the card shadow root (no external library) showing
  the current rolling average, included outage count, a detailed `100×40` chart with value/time
  axes and point markers, and a chronological list of each point's average and window sample count.
  Data is derived only from the existing archive history in the card model: ongoing, missing and
  invalid events stay excluded, chronological order and the five-event rolling window are
  preserved, and `sensor.power_outages_average_duration` / model `averageSeconds` are unchanged. No
  history is refetched when opening; empty and single-point histories show limited-data states
  without fabricated points.
- **Dialog accessibility and theme tokens.** Close button (`mdi:close`, autofocus), Escape close,
  backdrop click, explicit Tab/Shift+Tab focus trap, focus restoration to the Average trigger,
  `role="dialog"`, `aria-modal="true"`, `aria-labelledby`, `aria-describedby`, localized labels,
  `--po-dialog-shadow`/`--po-scrim` Halcyon → Home Assistant → local token chains, responsive sizing
  down to 360 px with scrollable body, subtle open motion under `prefers-reduced-motion: no-preference`,
  reduced-motion removal, `prefers-contrast: more` and forced-colors rules. All other UI sections,
  history disclosure, runtime tile, statistics, notifications, editor and configuration stay
  unchanged.
- **Tests and screenshots.** Node tests cover 1023 functional + 303 runtime assertions; the targeted
  Firefox 3.2.0 matrix covers four themes × widths 360/390/430/768/1024/1440 px × normal/outage =
  48 card renders, availability hover/focus probes, dialog open/Tab/close/Escape/focus interaction
  flows, limited-history and active-outage dialog checks, reduced-motion rules, overflow/contrast
  and 8 new synthetic screenshots. The preserved full browser matrix (1,740 card renders, 24
  editor layouts) and backend pytest suite run in CI; no backend file changed.

## Changes in 3.2.1

- **Availability optical margin fix.** The shared Availability header already contributes one block
  padding below its content. The body no longer duplicates it with a top padding; it keeps
  `padding: 0 var(--po-panel-pad-inline) var(--po-panel-pad-block)`, so the header bottom padding
  forms the top seam and one Halcyon bottom padding closes the tile. Ring and legend top/bottom
  optical margins are balanced across widths, with no arbitrary offsets, ring size changes,
  50:50 split or divider changes.
- **Rolling-average audit.** The presentation-only series excludes records ending before they
  start. The first point is the first completed outage, the second is the mean of two, and from
  the sixth point onward the window contains exactly the five latest completed outages. The chart
  shows the change of average duration over the last at most five completed outages (not a time
  window of minutes, hours or days). Tile and dialog values come from the same series; the runtime
  clock tick does not rebuild the view model; `sensor.power_outages_average_duration` and backend
  statistics are unchanged.
- **Public documentation simplified.** README, changelog, release notes and GitHub repository
  description focus on features, installation and configuration; technical details stay here and
  in `TECHNICAL.md`.

## Changes in 3.3.3

- **Stale runtime telemetry.** When a live load or SOC input exceeds the freshness window, schema-3
  responses return `stale_data` without previous `load_power_w`, `load_power_kw`, `soc_percent`
  or derived SOC/energy metrics, and the stale source entry is marked without numeric values. The
  legacy estimator and runtime sensor `stale` responses likewise omit `load_power_w` and
  `soc_percent` while retaining configuration fields. The card omits missing metrics, shows
  **— / Brak danych**, and notification placeholders `{load}` and `{runtime}` render `—`.
- **Compatibility.** Status literals (`no_load`, `unavailable`, `invalid_value`, `stale_data`,
  legacy `stale`), response keys, runtime formula, entities, `unique_id` values, history,
  statistics, services, notifications and configuration are unchanged. No migration or
  configuration change is required and nothing is deployed to Home Assistant.

## Changes in 3.3.2

- **Presentation-only patch.** Added the bilingual showcase gallery, shared blueprint mockup,
  offline synthetic screenshot generator and refreshed transparent-background brand icon.
  Entities, `unique_id` values, archive format, history, uptime/downtime definitions, statistics,
  services, notifications, configuration and runtime/SOC calculations are unchanged. No
  migration or configuration change is required, and nothing is deployed to Home Assistant.

## Changes in 3.3.1

- **Direct tile visibility and order in the card editor.** The old visibility checkbox and numeric
  position select are replaced by one list row per tile containing a drag handle
  (`data-layout-drag-handle`, `draggable="true"`), localized name, dynamic **Ukryj/Pokaż**
  (**Hide/Show**) button and separate Up/Down buttons. The first row's Up and the last row's Down
  buttons are disabled. The move helpers `moveLayoutOrderByOffset` and
  `reorderLayoutOrderByDrop` swap adjacent rows by exactly one step or move a dropped row
  before/after a target row (or to the list end) without duplicates or loss; drag/drop is only
  started from the handle and works for hidden rows too.
- **Independent state with immediate preview.** Every visibility or order action emits
  `config-changed` immediately, so the Home Assistant editor preview and the saved Lovelace card
  use the same order. Hidden tiles remain in `layout.order` and keep their position; showing a tile
  restores that position, and reordering never changes visibility. Hidden and visible rows both
  reorder; `show_history` stays synchronized with the `history` entry.
- **Compatibility and accessibility.** The exported configuration format `layout: {order, hidden}`
  and YAML round-trip are unchanged; existing cards and legacy `show_history: false` need no
  migration. All controls have localized accessible labels, keyboard activation, visible
  focus-visible outlines, disabled boundary states and Halcyon/Home Assistant token styling. No
  backend, entity, service, history, statistics, runtime/SOC or notification behavior changed and
  no production Home Assistant configuration is modified.

## Changes in 3.3.0

- **Battery backup time disclosure.** The runtime chevron now matches **Recent outages**: expanded
  parameters show an upward chevron (`rotate(180deg)`) and collapsed parameters a downward
  chevron (`rotate(0deg)`). Both share the same Halcyon motion duration/easing tokens,
  `prefers-reduced-motion: reduce` removal, native keyboard operation, focus-visible outline and
  localized `aria-expanded`/`aria-label` semantics.
- **Compact clock area.** `.po-runtime-main` no longer reserves `min-height: 96px` and
  `.po-runtime-clock` no longer uses `margin: auto 0`; the time area uses balanced
  `padding-block: var(--po-gap)` (12 px at the default Halcyon gap) with `margin: 0`. In real
  Firefox captures the gap around the unchanged `HH:MM:SS` clock dropped from 21 px to 12 px at
  640/1440 px and from 24.5 px to 12 px at 390 px; the tile height dropped from 304 px to 286 px
  at 640/1440 px and to 279 px at 390 px. Clock typography, centering, separator position and all
  other tiles are unchanged.
- **Runtime parameters preference.** The expanded/collapsed state is a per-card browser UI
  preference stored as `{"runtimeExpanded":boolean}` under
  `power-outages-card.ui.v1.<instance_id>.runtime`, separate from the history key
  `power-outages-card.ui.v1.<instance_id>.history`. It uses the same instance-id and
  config-fingerprint alias convention as the history preference, survives refresh, view switches
  and re-renders, stays isolated between card instances and falls back to the default expanded
  state when storage is missing, corrupt or blocked. Nothing is stored in Home Assistant backend,
  integration configuration, entities or helpers. Archive format, history, uptime/downtime
  statistics, runtime/SOC calculations, notifications, entities and services are unchanged.

## Changes in 3.2.2

- **Availability inner wrapper.** Added `.po-availability-inner` around the concentric ring chart,
  vertical divider and legend. The wrapper keeps the 50:50 grid and adds
  `padding-bottom: calc(var(--po-panel-pad-block) * 1.6)` (16 px at the default Halcyon pad)
  inside the existing outer bottom padding. Real Firefox measurements show the lowest visible
  content gap rising from 17.7 to 33.7 px at 640 px, 10 to 26 px at 390 px and 10 to 26 px at
  360 px, with unchanged top margin, ring sizes, divider position, typography, legend gaps,
  colours, hover/focus, backend, calculations, history, statistics, entities and notifications.
