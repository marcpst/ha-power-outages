# Migration from the legacy outage archive

This guide documents how the original Home Assistant outage-monitoring solution maps to the
`Power Outages` integration (`power_outages`, version 1.0.0) and how to migrate without data
loss, duplicate events, monitoring gaps or irreversible changes. All examples use synthetic
entity names; substitute the entities from your own Home Assistant instance.

The integration is monitoring-only. It reads existing binary sensors, records events, computes
statistics and optionally calls one `notify` service. It does not control an inverter, battery,
UPS or relay and does not create source sensors or template sensors.

## Legacy solution audit

The reference solution in Home Assistant was composed of several loosely coupled layers:

| Layer | Legacy file / object | Responsibility |
|---|---|---|
| Detection inputs | Existing mains-grid binary sensor and existing house-on-battery binary sensor from the inverter integration | State of mains availability (`on` = grid present, `off` = outage, `unavailable` = device/Modbus gap) and confirmation that the house is running from backup power. Detection of mains loss and detection of backup operation are **separate** signals. |
| Outage flag | `input_boolean.pge_awaria_trwa` | Whether an outage event is currently open. |
| Start timestamp helper | `input_datetime.pge_awaria_start` | Start of the open event, used for live duration, notifications and restart recovery. |
| Archive command bridge | `shell_command.pge_outage_start`, `shell_command.pge_outage_end` | Invoke the Python archive script `scripts/pge_outage_archive.py start/end` with Unix start/end timestamps and a source label. |
| Archive script | `/config/scripts/pge_outage_archive.py` | Persistent JSON archive in `/config/pge_outages/events.json` (atomic write, `.bak` fallback, `.lock`), CSV mirror, idempotent `start`/`end`, `stats` JSON and full uptime calculation. |
| Archive statistics sensor | `sensor.pge_rejestr_awarii` (`command_line`, `scan_interval: 86400`) | Runs `pge_outage_archive.py stats --limit 10`. State is total event count; attributes carry totals, month/year counts and times, average, last event fields, `last_events`, `uptime`, `ongoing` and timestamps. |
| Template binary sensors | `binary_sensor.pge_dom_na_magazynie` (grid `off` **and** inverter relay `Inverter`), `binary_sensor.pge_awaria_trwa` (copy of the input boolean) | Backup-operation detection and outage UI state. |
| Template sensors | `sensor.pge_zrodlo_zasilania_domu` (backup → „Magazyn energii”, else grid `on` → „Sieć”, else „Nieznane”), `sensor.pge_awaria_zasilania` („Trwa – <duration>” / „Brak”), `sensor.pge_awaria_ostatnia_data`, `sensor.pge_awaria_ostatni_czas`, `sensor.pge_awarie_miesiac_liczba`, `sensor.pge_awarie_miesiac_czas`, `sensor.pge_awarie_rok_liczba`, `sensor.pge_awarie_rok_czas`, `sensor.pge_awarie_sredni_czas`, trigger-based `sensor.pge_awaria_czas_trwania` | User-facing status, last outage, period counts/times, average and live duration. |
| Push automations | „Deye - zanik zasilania sieciowego” and „Deye - powrót zasilania sieciowego” | Immediate critical-style alert on grid loss; after 10 s of restored grid close the archive event and send return message with start, return and duration; short interruption message. |
| Archive start automation | „PGE - rejestr awarii (start)” | After grid stays `off` for 10 s, wait up to 30 s for backup `on`; then set helper and call archive `start` with the grid-off timestamp (`last_changed`) and source `live` or `recovered`. |
| Archive end automation | „Deye - powrót zasilania sieciowego” | After grid stays `on` for 10 s close the archive event at the grid-on timestamp (`last_changed`) with source `live` or `recovered`. |
| Restart reconciliation automation | „PGE - uzgodnienie rejestru po restarcie” | Synchronises helper/archive after Home Assistant start; if an event was open but grid is already `on`, closes it at current time with source `startup` and sends the start-up message. |
| Live duration automation | „PGE - licznik czasu awarii (5 s)” | While an event is open, fires a tick event every 5 s so the trigger-based duration template refreshes. |
| Dashboard cards | „Energia” view sections „Zasilanie PGE / magazyn energii” (tiles + entities card „Statystyki awarii” + markdown „Ostatnie awarie”) and „Statystyki dostępności zasilania” (markdown uptime table) | Presentation of status, last outages and uptime. |

Dependencies and behaviour details established by the audit:

- **Timings:** 10 s confirmation of grid `off`; optional 30 s wait for the backup sensor; 10 s
  confirmation of grid `on`; 5 s live-duration tick; archive statistics refreshed on demand and
  daily by the command-line sensor; uptime computed for the current calendar day, month and year.
- **Source labels:** the archive script accepts `start_source` and `end_source` values `live`,
  `recovered`, `startup`, `manual`/`restored`; automations used `recovered` when the grid
  transition started from `unavailable`, otherwise `live`. End after restart uses `startup`.
- **Short interruptions:** grid back on before 10 s does not create an event, but the return
  automation still sent a "grid detected again" message after 10 s of restored power.
- **Archive data model:** JSON list of events with `id` (UUID hex), `start`/`end` (local ISO
  8601 with offset, end `null` while ongoing), `duration_seconds`, `duration_hms`, `status`
  (`ongoing`/`finished`), `status_label`, `start_source`, `end_source`, `note`. CSV mirror uses
  UTF-8 BOM and columns `id,start,end,duration_seconds,duration_hms,status,start_source,end_source,note`.
- **Statistics:** calendar-month/year overlap clipping for period times, counts by event start,
  average over finished events only (integer seconds), `format_hms` (`X godz. Y min Z sek.`)
  and compact uptime durations (`X godz. Y min Z s`). Uptime merges overlapping intervals,
  refuses 100% when events exist but none are valid, and reports invalid record counts as
  warnings. All these rules are ported verbatim to `custom_components/power_outages/stats.py`
  and covered by parity tests against `tests/legacy_reference.py`.
- **Storage:** `/config/pge_outages/events.json`, `.bak`, `.lock`, `events.csv`; helpers
  `input_boolean`, `input_datetime`; YAML `shell_command`, `command_line` sensor and templates.

## Entity mapping

The integration uses a new `power_outages` domain. Existing legacy helpers, sensors and
automations remain untouched until cutover; the new entities live alongside them.

| Legacy entity / mechanism | New entity or mechanism | Notes |
|---|---|---|
| `input_boolean.pge_awaria_trwa` | `binary_sensor.power_outages_ongoing` | On while an archived event is open. Old boolean remains for legacy automations until cutover. |
| `input_datetime.pge_awaria_start` | `sensor.power_outages_last_start` + `sensor.power_outages_current_duration` (attributes `started_at`) | Open event start is also inside `sensor.power_outages_history` attributes (`ongoing_start`). |
| `sensor.pge_zrodlo_zasilania_domu` | `sensor.power_outages_power_source` | States `grid` / `battery` / `unknown` with translations „Sieć” / „Magazyn energii” / „Nieznane” and English equivalents. Attributes expose `grid_entity`, `grid_state`, `backup_entity`, `backup_state`. |
| `binary_sensor.pge_dom_na_magazynie` | `binary_sensor.power_outages_backup_power` | Mirrors the selected backup sensor. `binary_sensor.power_outages_grid_available` mirrors mains availability separately. |
| `binary_sensor.pge_awaria_trwa` | `binary_sensor.power_outages_ongoing` | Same meaning (problem while outage open). |
| `sensor.pge_awaria_zasilania` | `sensor.power_outages_status` | States `none`/`ongoing` („Brak”/„Trwa”) with duration attributes; textual live duration is shown by the new card and `sensor.power_outages_current_duration` (`hms` attribute). |
| `sensor.pge_awaria_czas_trwania` | `sensor.power_outages_current_duration` | Numeric seconds, `hms` attribute, refreshes every 5 s while ongoing. |
| `sensor.pge_awaria_ostatnia_data` | `sensor.power_outages_last_start` | Timestamp device class; UTC state as standard in Home Assistant. |
| — (new) | `sensor.power_outages_last_end` | End timestamp of the latest finished event. |
| `sensor.pge_awaria_ostatni_czas` | `sensor.power_outages_last_duration` | Numeric seconds + `hms`; reflects the live duration if the latest event is ongoing. |
| `sensor.pge_rejestr_awarii` | `sensor.power_outages_history` | State = total events. Attributes keep legacy names and meaning: `total_events`, `total_seconds`, `total_hms`, `ongoing`, `ongoing_start`, `ongoing_start_local`, `ongoing_seconds`, `ongoing_hms`, `last_start`, `last_end`, `last_seconds`, `last_hms`, `last_status`, `month_count`, `month_seconds`, `month_hms`, `year_count`, `year_seconds`, `year_hms`, `avg_seconds`, `avg_hms`, `last_events`, `uptime`, plus new `events`, `last_status_code`, `finished_count`, `today_*`. |
| `sensor.pge_awarie_miesiac_liczba` | `sensor.power_outages_count_month` | — |
| `sensor.pge_awarie_miesiac_czas` | `sensor.power_outages_time_month` | Numeric seconds; `hms` attribute. |
| `sensor.pge_awarie_rok_liczba` | `sensor.power_outages_count_year` | — |
| `sensor.pge_awarie_rok_czas` | `sensor.power_outages_time_year` | Numeric seconds; `hms` attribute. |
| `sensor.pge_awarie_sredni_czas` | `sensor.power_outages_average_duration` | Average of finished events; `sample_size` attribute. |
| — (new) | `sensor.power_outages_count_today`, `sensor.power_outages_time_today`, `sensor.power_outages_count_total`, `sensor.power_outages_time_total` | Daily/total counterparts exposed as separate entities. |
| — (new) | `sensor.power_outages_uptime_today`, `sensor.power_outages_uptime_month`, `sensor.power_outages_uptime_year` | Percentage uptime with `uptime_text`, `outage_seconds`, `outage_hms`, `count`, `period_seconds`, warnings and error attributes. Previously uptime lived only inside `sensor.pge_rejestr_awarii.attributes.uptime`. |
| Input boolean + input datetime + shell commands + archive script | Integration runtime (`OutageManager`) + Home Assistant storage | Detection, archive persistence, statistics and notifications run inside the integration; no external script, Python shell command or YAML helper is required for the new path. |

Unique IDs are `<config_entry_id>_<key>` (for example
`01J..._power_source` or `01J..._history`). The bundled card discovers entities by canonical
entity ID `sensor.power_outages_<key>` / `binary_sensor.power_outages_<key>`; with multiple
entries supply explicit `entities` overrides.

Attribute compatibility: dashboard Markdown templates that read
`state_attr('sensor.pge_rejestr_awarii', 'last_events')` or
`state_attr('sensor.pge_rejestr_awarii', 'uptime')` can be pointed at
`sensor.power_outages_history` without changing template logic. `last_events` currently lists up
to 25 recent events (legacy default was 10); both `events` and `last_events` are provided.

## Data migration

The legacy archive remains the source of truth until you confirm the import. The integration
never modifies `/config/pge_outages/events.json`, `.bak` or `.csv`; it only reads the file when
you explicitly call `power_outages.import_events` with a path.

1. **Back up first.** Copy `/config/pge_outages` (events.json, events.csv) and your Home
   Assistant configuration to a safe location outside the integration. Do not edit or delete
   the original archive.
2. **Install and configure the integration** with the mains grid entity and the backup entity.
   Leave the notification service field **empty** during the shadow phase so only the legacy
   automations send push notifications.
3. **Import legacy events** (choose one method):
   - By path (file must be inside the Home Assistant configuration directory):

     ```yaml
     action: power_outages.import_events
     data:
       path: pge_outages/events.json
     ```

   - Or send the JSON array directly via `events:` (for example exported from another system).
   - The service response reports `imported`, `skipped_duplicates`, `skipped_invalid`,
     `total_events`, `ongoing` and up to 20 validation messages.
   - Identifiers (`id`), `start`/`end` timestamps and their offsets, `start_source`,
     `end_source` and `note` are preserved. `duration_seconds`/`duration_hms`, `status` and
     `status_label` are recomputed from the timestamps to guarantee consistency. Records without
     an id/start, with unparsable timestamps or with end before start are rejected as invalid
     and counted; they are not silently dropped.
   - Repeated import is idempotent: an event is skipped when its `id` already exists or when an
     archived event starts at the same instant (matching the legacy archive semantics of at most
     one outage starting at a given moment).
   - Importing an open legacy event (`end: null`) keeps it ongoing and starts the 5 s live timer.
4. **Verify parity before cutover.** Compare `sensor.power_outages_history` attributes and
   `sensor.power_outages_count_total` / `time_month` / `time_year` / `average_duration` with the
   legacy `sensor.pge_rejestr_awarii` attributes. The pure statistics engine is covered by parity
   tests against the legacy script, including day/month/year boundaries, ongoing events,
   overlapping or invalid records and DST-free calendar math. `power_outages.export_events`
   with `format: csv` reproduces the legacy CSV columns and ordering for archiving.
5. **Storage format:** events are stored by Home Assistant in `.storage/power_outages.<entry_id>`
   as `{"schema": 1, "updated_at": "...", "events": [...]}`. The event objects keep the legacy
   JSON schema. Updates are atomic via the Home Assistant `Store` helper; history is never reset
   by reload, options change or integration update.

## Cutover procedure

Goal: switch to the integration with no monitoring gap, no duplicate events, no duplicate push
notifications and a tested rollback. Keep the legacy YAML, helpers, script and archive intact
until the new path is verified in production.

1. **Prepare:** install version 1.0.0, add the integration entry with the grid and backup
   entities, leave `notify_service` empty, and import the legacy events. Perform this while
   mains power is stable (no open event), so legacy and new archives start from identical state.
2. **Shadow verification:** confirm that new entities report the expected power source, grid
   availability, backup status, history count and statistics identical to the legacy values.
   Confirm the new card renders on a test view or in a temporary dashboard without modifying
   other cards.
3. **Short observation window:** keep legacy automations active for normal monitoring and
   alerts. The integration is also observing; if an outage happens during this window, it records
   the event in its own store as well. The legacy archive and new store are independent — no
   data is written from one to the other. Do not import again during this window unless needed;
   a later import skips duplicates by id and start instant.
4. **Switch notifications:** in the integration options enter the notification service (for
   example `notify.mobile_app_example_phone`). Verify a controlled test notification path if
   desired (manual start/end services never notify). Then disable the legacy push automations
   (`Deye - zanik zasilania sieciowego`, `Deye - powrót zasilania sieciowego`, the restart
   notification branch and the legacy outage status automations). Do **not** delete them yet.
5. **Switch dashboard:** add the `custom:power-outages-card` card to the chosen dashboard
   location and remove or hide only the legacy PGE outage cards that it replaces. Leave unrelated
   cards and tabs untouched.
6. **Disable legacy archive pipeline:** disable (do not delete) the legacy automations
   `PGE - rejestr awarii (start)`, `PGE - uzgodnienie rejestru po restarcie` and
   `PGE - licznik czasu awarii (5 s)` after confirming the new archive records and closes a real
   or synthetic event correctly. The tick automation only serves the legacy live duration
   template; the integration refreshes its own duration every 5 s.
7. **Keep legacy helpers inert:** you may leave `input_boolean.pge_awaria_trwa`,
   `input_datetime.pge_awaria_start`, `shell_command.pge_outage_*`,
   `command_line` `sensor.pge_rejestr_awarii`, the outage template sensors and the old script in
   place (disabled/unused) during the rollback window. Remove them only after the owner confirms
   the migration is complete. Never remove the inverter/UPS/battery automations unrelated to the
   outage archive (for example UPS on-battery alerts or low battery temperature protection).
8. **Post-cutover check:** after the first real outage confirm one event only, correct start/end
   timestamps and sources, one push notification per configured channel, updated statistics and
   card history. Compare with the legacy values archived before cutover.

If an outage is open during cutover, the safest path is to let the legacy automation close it,
export/import once more (deduplicated), and only then disable legacy automations. If the new
integration recorded the same open event with a start instant differing by seconds from the
legacy start, the import keeps both as distinct open candidates; close the older one with
`power_outages.end_outage` only after verifying which timestamp matches the grid-off moment.

## Rollback

Rollback is non-destructive and does not require restoring backups:

1. Re-enable the legacy automations and dashboards you disabled in cutover steps 4–6. They still
   reference the untouched legacy helpers, script and `/config/pge_outages/events.json` (the last
   events recorded before cutover are intact; note that events during the shadow period were
   recorded by the legacy pipeline as well because it stayed enabled until cutover).
2. Clear the integration notification service in its options (or disable/remove the integration
   entry). The new integration does not write to legacy files, so disabling it causes no data
   loss and no duplicate alerts after legacy automations are re-enabled.
3. Keep the new `.storage/power_outages.<entry_id>` archive and card configuration for later
   re-migration. Re-importing the legacy archive later is idempotent.
4. If you had already removed legacy YAML, restore it from the backup made before cutover; the
   integration files under `custom_components/power_outages` are independent and can remain
   installed while disabled.

## Automation and notification migration

Built-in notifications are optional. The integration reproduces the legacy notification
triggers and messages, with vendor-specific wording replaced by generic power-source wording:

| Legacy event | Legacy title / message | Integration title / message (Polish) |
|---|---|---|
| Grid `on → off`, or `unavailable → off` with no open event | `⚡ ZANIK ZASILANIA PGE` / „Falownik … przestał wykrywać sieć energetyczną! Czas zdarzenia: HH:MM:SS.” + push interruption-level critical for mobile app | `⚡ ZANIK ZASILANIA` / „Wykryto zanik zasilania sieciowego! Czas zdarzenia: HH:MM:SS.” + `data.push.interruption-level: critical` for `mobile_app_*` services |
| Grid stays `on` 10 s while event open | `✅ POWRÓT ZASILANIA PGE` / return time, start time, duration formatted „X godz. Y min Z sek.” | `✅ POWRÓT ZASILANIA` / „⚡ Przywrócono zasilanie sieciowe. Zanik zasilania: HH:MM:SS, Powrót zasilania: HH:MM:SS, Czas zasilania z magazynu: …” |
| Grid returns before start was archived (short blip), grid was `off` | `✅ POWRÓT ZASILANIA PGE` / „Falownik … ponownie wykrywa sieć energetyczną. Czas zdarzenia: HH:MM:SS.” | `✅ POWRÓT ZASILANIA` / „Zasilanie sieciowe ponownie wykryte. Czas zdarzenia: HH:MM:SS.” |
| Restart reconciliation closes open event with `startup` | `✅ POWRÓT ZASILANIA PGE` / „Wykryto po restarcie Home Assistant, że zasilanie … wróciło…” with approximate return time | `✅ POWRÓT ZASILANIA` / „Wykryto po restarcie Home Assistant, że zasilanie sieciowe wróciło. Zanik zasilania: …, Powrót (przybliżony): …, Czas zasilania z magazynu: …” |

English wording is provided for all four messages. Durations keep the legacy `format_hms` style in
Polish; English uses `X h Y min Z s`. Only the title/message strings and vendor names changed;
timing, recipients (the configured notify service), critical priority for start alerts and the
rule that return/short/startup messages carry no extra data are preserved. After cutover the
legacy push automations are disabled so each event produces one notification per channel. The
old automations remain available for rollback, with their original `notify.mobile_app_*` target
unchanged.

If you prefer to keep notification logic in Home Assistant automations instead of the
integration, leave `notify_service` empty and adapt the legacy automations to the new entities.
The original behaviour can be expressed with the new state machine outputs and bus events:

```yaml
alias: Power Outages - custom notification example
triggers:
  - trigger: state
    entity_id: binary_sensor.power_outages_ongoing
    to: "on"
  - trigger: event
    event_type: power_outages_power_restored
actions:
  - action: notify.mobile_app_example_phone
    data:
      title: "Power event"
      message: >-
        State changed: {{ trigger.event.event_type if trigger.platform == 'event' else 'ongoing' }}
```

Useful hooks for custom automations:

- `binary_sensor.power_outages_ongoing`, `binary_sensor.power_outages_grid_available`,
  `binary_sensor.power_outages_backup_power`;
- `sensor.power_outages_power_source`, `sensor.power_outages_status`,
  `sensor.power_outages_current_duration`, `sensor.power_outages_history`;
- bus events `power_outages_power_lost`, `power_outages_power_restored`,
  `power_outages_outage_started`, `power_outages_outage_finished`,
  `power_outages_events_imported` (payload includes `entry_id`; finished/restored payloads carry
  event details such as `duration_seconds` and `duration_hms`);
- services `power_outages.end_outage` and `power_outages.export_events` for maintenance.

Automations not related to the outage archive (UPS battery notifications, inverter protection,
low battery temperature, etc.) are independent and should not be modified by this migration.

## Verification checklist

- [ ] Config flow created one entry; invalid entities and duplicate grid sensors are rejected.
- [ ] Options change reloads the entry and preserves history.
- [ ] Legacy archive imported with equal total events, counts, times, average and uptime values.
- [ ] Repeated import imports zero rows and skips duplicates.
- [ ] Power-loss alert timing and critical push behaviour match the legacy automations.
- [ ] A 10 s-confirmed outage records one event with `start_source` `live`; start from
      `unavailable` records `recovered`.
- [ ] Return after 10 s closes the event with `end_source` `live`/`recovered`; short blips do not
      create events.
- [ ] Restart during an outage with grid still `off` neither duplicates nor closes the event; with
      grid already `on` the event closes with `end_source` `startup`.
- [ ] Card renders in Halcyon dark/light and in plain Home Assistant light/dark themes without
      overflow at 820, 520 and 380 px widths.
- [ ] Legacy automations, helpers and archive remain available until the owner confirms removal.
