# Power Outages — technical reference

This reference describes Power Outages **2.2.1** for maintainers and advanced users.
Everyday configuration is described in [README.md](../README.md) and [README.pl.md](../README.pl.md).

## What the integration does

`power_outages` is a monitoring-only Home Assistant custom integration. It reads a mains-power
binary sensor and an optional backup-power binary sensor, records outage events in Home Assistant
storage and exposes the archive through sensors, services and a bundled Lovelace card. Outage
detection, archive persistence, statistics, services and notifications are unchanged from 2.0.x.

Battery hold-up time is a separate, optional mechanism. Since 2.1.0 its configuration belongs to
**each Lovelace card instance** and is edited in the card's visual editor or YAML. Since 2.2.0 each
parameter has an explicit source and the integration owns storage-profile recognition, capacity
resolution, validation and calculation through the dedicated `power_outages/runtime_calculate`
WebSocket command. The integration-level runtime sensor `sensor.power_outages_battery_runtime` is
preserved for backward compatibility with 2.0.1 installations and old cards; it is no longer
configured in the integration Options Flow. Production Home Assistant is not modified by this
repository or its tests.

## Repository layout

| Path | Responsibility |
|---|---|
| `custom_components/power_outages/__init__.py` | config entry setup, minor-version migration, service and runtime API registration |
| `config_flow.py` | single-step Config Flow and base Options Flow (grid, backup, notify only) |
| `manager.py` | outage detection, storage, notifications, legacy runtime sensor state |
| `runtime.py` | pure validation, status constants and calculation primitives shared by API and legacy sensor |
| `runtime_sources.py` | 2.2 source-based resolution: profile/entity/calculation/manual capacity, SOC/manual SOC, minimum SOC, efficiency; registry/state adapters and parameter source metadata |
| `battery_profiles.py` | supported battery profile database (Deye SE-F16-C LV) and conservative Device/Entity Registry + BMS recognition, module detection and ambiguity handling |
| `runtime_api.py` | dedicated WebSocket calculation operation, backward-compatible schema and entity read-permission boundary |
| `discovery.py` | conservative Deye/Solarman load/SOC suggestion helper retained with unit tests; the 2.2 profile recognizer is in `battery_profiles.py` |
| `sensor.py`, `binary_sensor.py`, `entity.py` | integration entities |
| `services.py`, `services.yaml` | `start_outage`, `end_outage`, `import_events`, `export_events` |
| `frontend.py` | static serving of the bundled card module versioned with `?v=VERSION` |
| `src/power-outages-card.{js,css}`, `frontend/power-outages-card.js` | card source and generated bundle (including visual editor) |
| `brand/icon.png`, `brand/icon@2x.png` | local Home Assistant brand assets (256×256 and 512×512) |
| `docs/branding/power-outages-icon.svg`, `...-1024.png` | editable vector source and high-resolution export |
| `docs/images/power-outages-icon-preview.png` | light/dark size preview (32/64/128/256 px) |
| `tests/test_runtime_api.py` | backend WebSocket/calculation validation matrix (2.1 compatibility and permissions) |
| `tests/test_runtime_sources.py` | 2.2 profile database, recognition, capacity sources/calculations, SOC/manual SOC/efficiency/min SOC sources and statuses |
| `tests/test_battery_runtime.py` | pure helpers, legacy sensor compatibility, migration, Options Flow removal |
| `tests/test_brand_icon.py` | brand asset format, dimensions, transparency and readability checks |
| `tests/card-functional.cjs`, `tests/card-runtime.cjs` | Node card/editor/runtime controller tests |
| `tests/test_card_browser_visual.py` | headless-Firefox visual, responsive, editor DOM and runtime interaction tests |

## Integration configuration and migration

Config entry schema is version `1`, minor version `4`. The integration-level configuration is
only:

| Key | Meaning |
|---|---|
| `grid_entity` | existing binary sensor, `on` = mains present, `off` = outage |
| `backup_entity` | optional binary sensor, `on` = running from battery/backup |
| `notify_service` | optional notify service name without `notify.` prefix |

`async_migrate_entry()` handles older entries:

- 2.0.1 entries (`minor_version` 3) and earlier may contain legacy runtime settings in entry
  `data`/`options` (`battery_runtime_mode`, `runtime_entity`, `load_power_entity`,
  `battery_soc_entity`, `battery_capacity_kwh`, `battery_min_soc`, `battery_efficiency`).
- Migration preserves those values in `entry.data` so the existing
  `sensor.power_outages_battery_runtime` and old cards continue working with the same behavior
  and statuses. Pre-2.0.1 entries get the legacy mode inferred as before: a configured runtime
  sensor maps to `sensor`, estimate inputs map to `estimate`, and an unconfigured entry maps to
  `disabled`.
- Runtime keys are removed from `entry.options`. The Options Flow never displays, validates or
  rewrites runtime fields, and saving it preserves the legacy values in `entry.data`.
- Migration does **not** copy legacy runtime settings into any card or dashboard and does not
  create or modify cards. Existing cards with no `runtime` key stay in 2.0.x compatibility mode;
  configuring per-card calculation is an explicit user action in the card editor.
- History storage, entity IDs, unique IDs and services are unchanged; no re-add is needed.

`PowerOutagesConfigFlow` is a single form (`step_id: user`) with the three integration fields.
`PowerOutagesOptionsFlow` (`OptionsFlowWithReload`, `step_id: init`) contains exactly the same
three fields. Translations in `strings.json`, `translations/en.json` and `translations/pl.json`
contain only these steps; the obsolete runtime steps, mode selector and runtime errors were
removed.

## Per-card runtime architecture

The card configuration model is shared by YAML and the visual editor. A 2.2 source-driven
configuration looks like this:

```yaml
runtime:
  mode: calculated                  # calculated | sensor | disabled
  runtime_entity: sensor.example_runtime  # sensor mode only
  load_entity: sensor.example_load
  soc_source: entity                # entity | manual
  soc_entity: sensor.example_soc    # when soc_source: entity
  # soc_value: 80                   # static fallback when soc_source: manual
  capacity_source: auto             # auto | entity | calculated | manual
  # profile: deye_se_f16_c_lv      # optional explicit profile; omit for automatic recognition
  # modules: 1                     # optional override; BMS/profile used when omitted
  # capacity_entity: sensor.example_battery_kwh       # capacity_source: entity
  # capacity_calculation: voltage_ah                  # or modules_x_energy
  # nominal_voltage_entity: sensor.example_nominal_voltage
  # nominal_voltage_v: 51.2
  # capacity_ah_entity: sensor.example_capacity_ah
  # capacity_ah: 314
  # capacity_ah_scope: bank        # bank (default) | module
  # module_energy_entity: sensor.example_module_kwh
  # module_energy_kwh: 16
  # capacity_topology: parallel    # parallel | series (calculated module scope)
  # capacity_kwh: 16               # capacity_source: manual fallback
  min_soc_source: default           # default (10 %) | manual | entity
  # min_soc: 10
  # min_soc_entity: number.example_shutdown_soc
  efficiency_source: default        # default (95 %) | manual | entity
  # efficiency: 95
  # efficiency_entity: sensor.example_efficiency
```

A legacy 2.1 payload (`mode: calculated` with `load_entity`, `soc_entity`, `capacity_kwh`,
`min_soc`, `efficiency` only) remains accepted unchanged and sets `schema_version: 1` in the
response. Its original defaults apply when `min_soc`/`efficiency` are omitted (0 %/100 %);
2.2 source-based payloads default to minimum SOC 10 % and efficiency 95 %.

- Only fields used by the active mode/sources are sent by `runtimeRequestPayload()`; values of
  inactive modes/sources stay in the card configuration and YAML so switching back restores them.
  The backend ignores hidden fields that are not active for the selected source.
- If `runtime` is omitted or `null`, the card uses the **2.0.x compatibility mode**: it reads
  `sensor.power_outages_battery_runtime` directly and makes no WebSocket runtime calls. A legacy
  disabled runtime sensor remains hidden as in 2.0.1.
- `runtime.mode: disabled` is explicit: the card renders no runtime tile or label, shows no
  no-data placeholder and makes zero runtime backend calls, subscriptions or calculations, even
  if runtime inputs or hidden values exist. The editor calls no backend preview either.
- Unknown/missing modes and non-object runtime blocks are rejected by `normalizeConfig()` with a
  clear configuration error; unknown source enum values are not emitted. The card never silently
  falls back to a hard-coded sensor or capacity.
- `getStubConfig(hass)` / `runtimeStubConfig()` propose `mode: calculated` with load
  `sensor.deye_falownik_load_power`, SOC `sensor.deye_falownik_battery`, `soc_source: entity`,
  `capacity_source: auto`, `min_soc_source: default` (10 %) and `efficiency_source: default`
  (95 %) only when both preferred Deye entities exist; no manual `capacity_kwh` is proposed when
  a profile can be recognised. Otherwise the stub is `mode: disabled`. Proposals are initial
  editor values only and are never runtime fallbacks.

### Parameter sources and resolution (`runtime_sources.py`)

- **Load** is always a live entity source. For 2.2 payloads the entity must have
  `device_class: power`, `unit_of_measurement` `W` or `kW`, numeric non-negative finite state and
  must not be a `total_increasing` energy counter; energy `device_class` and unsupported units are
  rejected. Grid import, battery power, UPS backup output and phase sensors are never substituted
  automatically; a power entity explicitly selected by the user is used only if it passes the
  power checks. Legacy 2.1 payloads keep their previous validation.
- **SOC** has `soc_source: entity` (live entity, `%`, `0..100`, stale after 300 s) or
  `soc_source: manual` (`soc_value`, `0..100`, static). Manual SOC responses carry
  `soc_manual: true` and `sources.soc.manual/static_warning`, are never described as a BMS read
  and do not expire; result freshness still depends on load. Missing entity → `not_configured`;
  unavailable/invalid values never yield a time.
- **Capacity** has four explicit sources:
  - `auto` (alias `profile`): selects an explicitly provided `profile` or the recognised profile.
    If neither is available the result is `unknown_device` when no compatible device data exists,
    or `unknown_battery_model` (including ambiguous/conflicting models) when a Deye/battery device
    exists but the battery model cannot be identified; `error_field: profile`. No capacity is
    guessed. Profile capacity uses `profile.calculation_capacity_kwh × modules`.
  - `entity`: `capacity_entity` must be an energy/energy_storage entity in `kWh` or `Wh` with
    numeric state `> 0` and `<= 1000 kWh`; `%`, `Ah`, `W`, cumulative `total_increasing` energy,
    missing/unknown states and wrong device classes are rejected (`invalid_unit`,
    `invalid_capacity`, `unavailable`, `invalid_entity`, `missing_capacity`). The value is used as
    reported; module count is not applied because the entity already represents the battery.
  - `calculated`:
    - `voltage_ah`: requires nominal voltage (`nominal_voltage_entity` in `V` whose id, friendly
      name or attributes identify **nominal** voltage, or manual `nominal_voltage_v`) and capacity
      in `Ah` (`capacity_ah_entity` in `Ah` or manual `capacity_ah`). Instantaneous BMS voltage
      sensors are rejected with `invalid_entity` on `nominal_voltage_entity`. `capacity_ah_scope`
      defaults to `bank`: the reported total bank Ah is multiplied by nominal voltage only and is
      **not** multiplied by modules again. With `capacity_ah_scope: module` and `modules`,
      parallel keeps voltage and multiplies Ah by modules; series multiplies voltage by modules
      and keeps Ah; total energy scales with module count in both cases. Entity and manual values
      supplied together must agree within 1 %, otherwise `invalid_capacity` is returned.
    - `modules_x_energy`: requires energy per module (`module_energy_entity` in `kWh`/`Wh` or
      manual `module_energy_kwh`) and a module count (explicit `modules`, or BMS-detected count;
      missing count → `missing_capacity` on `modules`). Total = module energy × modules;
      interconnecting identical modules in series or parallel keeps this total, and no second
      multiplier is applied.
  - `manual`: `capacity_kwh` > 0 and ≤ 1000; missing → `missing_capacity`; invalid →
    `invalid_capacity`.
  Module count is an integer 1–64; invalid values → `invalid_modules`. For profiles, external
  topology must be supported by the profile (SE-F16-C LV supports parallel 51.2 V units; series
  complete packs → `invalid_topology`). BMS module count is detected from explicit module-count
  attributes (`module_count`, `modules`, `battery_count`, `battery_qty`, `parallel_count`,
  `number_of_batteries`) or from contiguous pack SOC entities `*_battery_1..N`; conflicting
  attributes are ignored (`modules_source: ambiguous`).
- **Minimum SOC** has `min_soc_source: default` (10 %, labelled as default, never confirmed as a
  measurement), `manual` (`min_soc` 0–100) or `entity` (`min_soc_entity`, `%`, 0–100, e.g. an
  optional shutdown SOC number entity; no number domain is required by the backend). Range errors
  → `invalid_min_soc`; wrong unit → `invalid_unit`.
- **Efficiency** has `efficiency_source: default` (95 %, `manufacturer_measurement: false`),
  `manual` (`efficiency` > 0 and ≤ 100) or `entity` (`efficiency_entity`, `%`, > 0 and ≤ 100). No
  efficiency entity is invented or auto-detected; Deye's charge-efficiency setting is not
  proposed as round-trip efficiency. Invalid values → `invalid_efficiency`; wrong unit →
  `invalid_unit`.

The response carries `sources` with the resolved source/label key/value for `load`, `soc`,
`capacity`, `min_soc` and `efficiency` (label keys `device_profile`, `entity`, `calculated_bms`,
`manual`, `default`), `capacity_source`, `capacity_details`, `profile`, `recognition` and
`available_profiles`. Capacity details include nominal, catalog and usable energy where known,
the capacity used in calculation, modules/source/topology and a written `capacity_basis`. The card
exposes these values in editor previews and non-visual `data-*`/tooltip attributes; diagnostics
of a calculation are returned directly and no per-card config is stored globally.

### Battery profiles and recognition (`battery_profiles.py`)

`BatteryProfile` stores manufacturer, model, aliases, chemistry, nominal voltage, nominal Ah,
nominal energy, catalog capacity, manufacturer usable energy, recommended DoD, calculation
capacity, default reserve/modules/topology, capacity basis and reference URLs. The database
currently contains one profile:

| Field | Deye SE-F16-C LV |
|---|---|
| Profile id | `deye_se_f16_c_lv` |
| Manufacturer / model | Deye / SE-F16-C LV |
| Chemistry | LiFePO4 |
| Nominal voltage | 51.2 V |
| Nominal capacity | 314 Ah |
| Nominal energy | 16.0768 kWh (≈16.08 kWh; 51.2 V × 314 Ah) |
| Catalog / manufacturer nominal energy | 16 kWh (manual B02 §9) |
| Manufacturer usable energy | 14.4 kWh at 90 % recommended DoD (EU warranty list / Deye documentation) |
| Calculation capacity | 16 kWh nominal; default minimum SOC 10 % subtracts the 90 % DoD once |
| Modules | 1 integrated pack default, parallel units, max 64 configured modules |

The profile deliberately distinguishes nominal energy, catalog capacity, manufacturer usable
energy and the capacity accepted in the formula. `dod_applied_separately` is `false`: the 90 %
DoD corresponds to the default 10 % minimum SOC and is not multiplied a second time. Thus at
100 % SOC, 10 % reserve and 100 % efficiency the result is exactly 14.4 kWh; the control example
16 kWh / 80 % / 10 % / 95 % / 2000 W remains 10.64 kWh = 05:19:12. Sources are recorded in the
profile metadata (Deye EU user manual B02 2026-11-12 §9, Deye SE-F16 product page and Deye's
314 Ah/16 kWh documentation).

Recognition uses Device Registry entries, Entity Registry entries and current accessible states:

- A **battery** device is considered only when its model has storage hints (`SE-F`, battery/BMS/
  storage/LFP), when it is a Deye child/BMS device exposing only battery-like entities, or when a
  battery-like BMS attribute/entity explicitly names a supported profile. Generic domestic
  appliances with a battery-level sensor are not batteries.
- The battery model can come from a battery device `model`/`model_id`, a BMS attribute
  (`battery_model`, `bms_model`, `storage_model`, or a credible storage `model`) or a supported
  model alias in a battery entity's original name. Inverter models (`SUN-...`, `SG0*...`) never
  match a storage profile. `match_profile_model()` is used for both device and BMS evidence.
- Multiple matching profiles or a mix of matched and unrecognised storage models produce
  `status: ambiguous`, `recognized: false` and no profile; no guess is made. Unknown single models
  are reported in `detected_models` with `unknown_battery_model`.
- Inverter recognition records manufacturer/model separately (for the audited installation:
  Deye `SG0*LP3` from the Device Registry); it never implies a battery model. A battery child
  device with no model gives `unknown_battery_model`. If neither inverter nor battery data exists
  the status is `unknown_device`.
- The recognition result lists `inverter_detected`, `inverter`, `battery_detected`,
  `recognized`, `status`, `profile_id`, `manufacturer`, `model`, `source`, `matched_model`,
  `candidates`, `detected_models`, `evidence`, `modules_detected`, `modules_source` and
  `ambiguous`. With no readable entities (restricted permission) only the permitted subset is
  inspected.

Real audited Deye HA data (2026-12-31, read-only): main inverter device `Deye` / `SG0*LP3`
(registered family code; `sensor.deye_falownik_device` reports LV 3-Phase Hybrid Inverter, rated
12000 W, firmware attributes), child device manufacturer `Deye`, **model `null`**, serial equal to
Battery 1 serial; 25 Solarman battery entities (`sensor.deye_falownik_battery` 99 % with `BMS SOC`,
`Nominal Voltage: 48` attr, `Corrected Capacity: 200`; `sensor.deye_falownik_battery_1` 99.1 % with
serial/software/hardware version attrs; `battery_1_capacity` 314 Ah; `number...battery_capacity`
314 Ah; `sensor...battery_capacity` kWh unknown with a note that it estimates capacity during
charging/discharging; SOH, cycles, cell voltages/temperatures; `select...battery_bms_type` PYLON
is a protocol setting, not a model). No battery model `SE-F16-C LV`, module count or reliable
system-efficiency entity is exposed. `sensor.deye_falownik_load_power` (**Load Power**) is the combined three-phase
instantaneous load (W, `power`, `measurement`); `grid_power` includes battery charging and
`today_energy_import`/`today_load_consumption` are cumulative kWh (`energy`, `total_increasing`).
Consequently recognition reports inverter detected, battery detected, `unknown_battery_model`,
`modules_detected: 1` from `battery_1` pack entity, and requires the user to select the profile
or use an entity/calculation/manual capacity. Minimum SOC default 10 % matches the observed
shutdown SOC entity value (10 %) but no entity is silently prescribed.

### Frontend–backend communication

The integration registers a dedicated Home Assistant WebSocket command once in `async_setup()`
through `runtime_api.async_register_runtime_api()`:

- command type: `power_outages/runtime_calculate`
- schema: required `mode` in `sensor|calculated|disabled`; optional string fields
  `runtime_entity`, `load_entity`, `soc_source`, `soc_entity`, `capacity_source`, `profile`,
  `battery_profile`, `capacity_entity`, `capacity_calculation`, `nominal_voltage_entity`,
  `capacity_ah_entity`, `capacity_ah_scope`, `module_energy_entity`, `capacity_topology`,
  `min_soc_source`, `min_soc_entity`, `efficiency_source`, `efficiency_entity`, and optional
  numeric-or-string fields `capacity_kwh`, `min_soc`, `efficiency`, `soc_value`, `modules`,
  `nominal_voltage_v`, `capacity_ah`, `module_energy_kwh`. Unknown/malformed envelopes are
  rejected by the Home Assistant WebSocket schema. The 2.1 subset remains valid.
- the card calls `hass.callWS(runtimeRequestPayload(runtime))`; the editor may call the same
  command in calculated mode to preview recognised profile and parameter sources (never in
  sensor/disabled mode). There is no second JavaScript calculator; the card only presents values
  returned by the integration.
- the command stores nothing. It reads current `hass.states` and registries, resolves sources and
  calculates with the shared pure formula. There is no global sensor or config entry per card;
  two cards with different profiles, capacities, modules, entities, reserves or efficiency are
  independent.
- invalid semantic input returns a structured `value: null` result with a status, never a raw
  traceback. Malformed WebSocket envelopes are rejected by HA and the card treats the rejected
  promise as a generic `communication_error`.
- **entity read permissions:** the handler filters every supplied entity ID through
  `filter_entity_ids_by_permission(user, ids, POLICY_READ)` and separately filters recognition
  candidate entities before reading state metadata. Recognition input is restricted to devices
  referenced by permitted entities; denied entity states are never read. A denied entity returns
  the same `unavailable` shape as a missing one. `tests/test_runtime_api.py` and
  `tests/test_runtime_sources.py` cover restricted users/entities.

Response fields: `mode`, `enabled`, `status`, `value` (whole seconds for `ok`, else `null`),
`source` (`runtime_entity`, `estimate` or `none`), `estimate`, `load_power_w`, `soc_percent`,
`available_energy_wh`, `capacity_kwh`, `min_soc_percent`, `efficiency_percent`, optional entity
IDs, `error_field`, `valid_until`, `schema_version` (1 legacy/2 source-based), `capacity_source`,
`capacity_details`, `profile`, `recognition`, `available_profiles`, `sources` and `soc_manual`.

### Backend validation and algorithm (`runtime.py`)

Pure functions without Home Assistant imports:

- `parse_state_number()` rejects `None`, booleans, empty/non-numeric strings, `unknown`,
  `unavailable`, `none`, `NaN` and infinities.
- `runtime_from_entity(value, unit, reported_at, now)` accepts `s`, `min`, `h`, `d`, rejects
  negative values and stale reports, and returns whole seconds.
- `load_power_watts(value, unit)` accepts `W` and `kW` (converting kW × 1000 to W), rejects
  negative values and unsupported units (including kWh/Wh energy counters).
- `battery_soc_percent(value, unit)` requires `%` and `0 <= SOC <= 100`.
- `estimate_runtime()` is shared by both schemas. `runtime_sources` resolves capacity, minimum
  SOC and efficiency first, then validates load, SOC and freshness. Minimum SOC below/at/above
  current SOC behaves as: below reserve → `soc_below_min` with no value; equal → valid
  `00:00:00`; zero load → `no_load` with `load_power_w: 0` and `value: null` (never infinity).
  The exact formula is
  `available_energy_wh = capacity_kwh × 1000 × max(0, (SOC − min_soc) / 100) × efficiency / 100`
  and `seconds = round(available_energy_wh / load_power_w × 3600)`. Control example: 16 kWh,
  80 % SOC, 10 % reserve, 95 % efficiency, 2000 W → 10 640 Wh and 19 152 s = **05:19:12**.
- Freshness uses `last_reported` (fallback `last_updated`) against `dt_util.utcnow()`. Live load
  and SOC reports older than `MAX_RUNTIME_INPUT_AGE_SECONDS = 300` return no value. `estimate_runtime()`
  and `runtime_from_entity()` return the legacy status `stale`; `calculate_v2_runtime()` maps that
  shared result to `stale_data` only for source-based 2.2 responses. `valid_until` is the earliest
  live input timestamp + 300 s; manual SOC is not an input to expiry (only load determines
  `valid_until`). Fresh reports make the next call valid again.
- Status values shared by legacy and 2.2 responses: `ok`, `not_configured`, `unavailable`,
  `invalid_unit`, `invalid_value`, `invalid_capacity`, `invalid_min_soc`, `invalid_efficiency`,
  `invalid_modules`, `invalid_topology`, `soc_below_min`, `invalid_entity`, `invalid_mode`,
  `missing_capacity`, `unknown_device`, `unknown_battery_model`, `no_load`, `disabled`. The
  stale status is contract-specific: `sensor.power_outages_battery_runtime`, legacy
  `power_outages/runtime_calculate` in `sensor` mode and the 2.1 calculated payload return
  `stale`; source-based 2.2 calculated responses return `stale_data`. Both mean no value and are
  rendered as no data by the card.

### Card runtime lifecycle and states

`PowerOutagesCard` watches only active entities determined by the runtime sources:
`runtime_entity` in sensor mode; `load_entity`, live SOC entity, active capacity entity/entities,
minimum-SOC entity/efficiency entity when those sources are entities in calculated mode; nothing
in disabled/legacy mode. Inactive hidden fields and manual SOC do not create subscriptions. A
watch signature includes state value, unit, device class, state class and report timestamp.

- Input/config changes are debounced by `RUNTIME_DEBOUNCE_MS = 80` ms; repeated `hass` updates
  with unchanged watched inputs make no extra calls.
- Every scheduled request increments `_runtimeRequestSeq`; responses apply only while connected
  and with matching sequence, so late out-of-order responses are ignored.
- A response with `valid_until` schedules one expiry timer (`valid_until` + 1 s margin) that
  requests a fresh evaluation; stale responses clear the old value and stop scheduling.
- `disconnectedCallback()` clears debounce and expiry timers, increments the sequence and ignores
  in-flight responses; reconnecting starts exactly one fresh request. There are no global
  listeners; the history toggle listener is attached to each freshly rendered DOM node.
- Rendering maps backend status to user-facing states without inventing values: `ok` —
  `HH:MM:SS` clock (via `formatHms`/`clockParts`, presentation only) with `Szacunek`/`Estimate`
  tag when estimated; `no_load` — `—` and `Brak obciążenia`/`No load`; `not_configured` — `—`
  and `Nie skonfigurowano`/`Not configured`; every unavailable/invalid/unknown-model/
  missing-capacity/stale/communication-error status — `—` and `Brak danych`/`No data`. Raw errors
  are never rendered. The runtime tile carries non-visual `data-capacity-source`,
  `data-soc-source`, `data-soc-manual`, `data-profile-id` and an accessible tooltip with resolved
  profile/source; visual layout and the clock are unchanged.
- `sensor` mode uses `estimate: false` and no estimate tag. `calculated` results carry
  `estimate: true` and the tag on grid and battery; the value is always an estimate at current
  load, never a guaranteed runtime.

### Visual editor

`PowerOutagesCardEditor` is a standard custom element returned by `getConfigElement()`:

- the renamed section **Czas zasilania z magazynu / Battery backup time** contains the short
  purpose description and a native `<select>` for the three modes. Switching mode re-renders
  immediately and dispatches `config-changed`; there is no submit/next step.
- `sensor` mode shows only `runtime_entity`; `disabled` shows only the explanation (tile hidden,
  no backend calls) and hides all fields. Hidden values remain in the saved runtime object for
  mode switches without data loss. The 2.1 wording "dla tej karty" was removed.
- `calculated` mode renders three sections with `fieldset`/`legend` semantics:
  **Dane pomiarowe / Measurements**: load entity picker, SOC source select, live SOC entity picker
  or static manual SOC number (`0–100`) with explicit "not a BMS reading" help;
  **Magazyn energii / Energy storage**: capacity source select; in `auto` a profile selector
  (automatic or supported profile), recognised-profile preview and modules number; in `entity` a
  capacity entity picker; in `calculated` method select plus voltage/Ah or module-energy fields,
  Ah scope, topology and modules; in `manual` capacity kWh input; **Parametry zaawansowane /
  Advanced parameters** in a native `<details>` collapsed for defaults: minimum SOC source
  (default 10 %/manual/entity) and efficiency source (default 95 %/manual/entity) with entity
  pickers supporting `sensor` and `number` domains. Editing a default numeric value automatically
  switches its source to manual.
- every field has a localized label and short explanation. Numeric inputs use `<input
  type="number">` with `min`/`max`/`step`, readable units and `setCustomValidity`; invalid values
  are not emitted. Modules must be an integer 1–64.
- in Home Assistant entity selectors are native searchable **`ha-entity-picker`** elements
  (`hass`, `value`, `includeDomains`, `label`, `value-changed`). In standalone environments a
  native `<select>` fallback lists entities by domain with friendly names and preserves saved
  values; no manual entity ID typing is required.
- in calculated mode the editor calls `power_outages/runtime_calculate` (debounced via timeout,
  race-protected by sequence, cancelled on disconnect) to render the backend's recognised profile
  preview (manufacturer, model, nominal/catalog/usable/calculation capacity, modules, source) and
  a "Parameter sources" list for all five parameters. Unknown model/device shows a clear prompt
  to choose a profile or enter capacity; rejected preview requests show a generic localized
  message without raw error text. Disabled/sensor modes make zero preview calls.
- generic settings (title, language, history limit/history visibility, compact, entity overrides)
  preserve all runtime settings and emit canonical `config-changed`; reopening the editor restores
  saved values without overwriting with proposals.
- editor/runtime controls use the existing Halcyon token hierarchy with Home Assistant fallbacks,
  local container queries and visible `:focus-visible` styling; the new groups/profile/source
  cards use the same surface, border, radius and spacing tokens.

### Legacy integration runtime sensor

`sensor.power_outages_battery_runtime` remains in `sensor.py` with the same entity ID,
`unique_id` `<entry_id>_battery_runtime`, translation key, device class `duration`, unit `s` and
attributes (`mode`, `enabled`, `source`, `status`, `estimate`, inputs). Its `OutageManager`
legacy behavior is preserved for entries migrated from 2.0.1: it uses values stored in
`entry.data` (`battery_runtime_mode` etc., no longer shown in Options Flow). With no legacy
runtime settings it reports `status: disabled`, `enabled: false` and remains available as a
compatible entity; old cards with no `runtime` config read it directly. No new integration-level
runtime configuration is added and no runtime input changes affect outage detection, archive or
notifications.

## Entities, services and notifications

The integration creates the same 20 diagnostic/archive sensors and 3 binary sensors as 2.0.1,
including `sensor.power_outages_battery_runtime`; entity IDs and unique IDs are unchanged. Four
services remain in `services.yaml`: `start_outage`, `end_outage`, `import_events`,
`export_events` with existing schemas/supports_response. Notification templates remain in
`translations/{en,pl}.json` under `notifications`; language selection remains exact `pl` from
`hass.config.language` via `resolve_notification_language()` (same English fallback), and catalogs
are looked up with `async_get_translations`.

## Card presentation and Halcyon

The card keeps the PowerWalker UPS visual patterns and Halcyon-first token hierarchy with complete
Home Assistant light/dark fallbacks. Header spacing mirrors the PowerWalker UPS header:
`.po-head` uses `flex-wrap: wrap`, row gap `clamp(4px, 2.4cqw, 8px) * --halcyon-gap`,
column gap `clamp(6px, 3.1cqw, 12px) * --halcyon-gap`, `min-height: 48px` and bottom margin
`clamp(8px, 4.1cqw, 12px) * --halcyon-gap`; `.po-top-row` uses
`clamp(10px, 4.1cqw, 16px) * --halcyon-gap` bottom margin with zero padding/border;
`.po-pill` has zero outer margin and Halcyon pad-scaled inline padding; dots use
`--halcyon-circle` with `50%` fallback. The editable title stays left-aligned with the status pill
below it.

The **Recent outages** section uses `mdi:history`, a unified Halcyon surface (`--po-surface-tile`)
for header and body, and a native button disclosure with `aria-expanded`,
`aria-controls="po-history-body"`, visible `2px` focus ring, Enter/Space support, an animated
`mdi:chevron-down` rotating 180° when collapsed, starts expanded, keeps loaded rows on
collapse/expand and respects `prefers-reduced-motion`. Start/Stop rows, `HH:MM:SS` clocks,
`h / min / s` labels and status pills are unchanged. Other tiles, availability, statistics and
time formatting are preserved. Computed-styles tests exercise all 23 token profiles (all 21
Halcyon modes plus HA default light/dark), 15 synthetic states (healthy, long/empty history,
unavailable, active outage, degraded, runtime no-load/disabled/calculated/not-configured/
communication-error/sensor-mode, 2.2 profile/manual-SOC, unknown-battery-model and
missing-capacity) at 1280/820/520/380 px — **1,380 rendered combinations** — plus
keyboard/click disclosure interactions, real editor runtime DOM workflows and additional real
editor rendering in Halcyon, HA default light and dark at all four widths.

## Brand icon and Marketplace

Starting with Home Assistant **2026.3**, custom integrations ship local brand images directly in
`custom_components/<domain>/brand/`. Home Assistant's `brands` proxy API serves local images with
priority over the brands CDN; no separate `home-assistant/brands` repository submission is needed.
The same directory is used by the Marketplace icon sync:

- Local files for this integration (domain `power_outages`):
  - `custom_components/power_outages/brand/icon.png` — 256×256 RGBA PNG;
  - `custom_components/power_outages/brand/icon@2x.png` — 512×512 RGBA PNG (hDPI);
  - source/design master: `docs/branding/power-outages-icon.svg` (viewBox `0 0 1024 1024`),
    `docs/branding/power-outages-icon-1024.png`, preview `docs/images/power-outages-icon-preview.png`.
- Design: original app-style squircle (transparent rounded corners, deep navy gradient, inner rim
  highlight, subtle continuity ring); central blue house-shaped badge with luminous rim and a
  warm amber-gold lightning bolt. It contains no text, no Home Assistant/Apple/third-party marks
  and no external image references. Checked at 32, 64, 128, 256 and 512 px on light and dark
  backgrounds; contrast and small-size visibility are tested by `tests/test_brand_icon.py`.
- Marketplace path: `https://brands.home-assistant.io/marketplace/power_outages/icon.png`. Per
  Home Assistant Brands documentation, a scheduled Netlify function syncs Marketplace icons from
  integrations' latest GitHub releases (hourly; it re-checks when a new release appears). This
  repository does not claim the Marketplace URL is populated before that external sync occurs;
  after publishing the v2.2.1 GitHub Release it can be verified independently. No PR to
  `home-assistant/brands` is required for HA ≥ 2026.3 (the minimum supported HA here is 2026.10,
  so local brand assets work after installation/restart). The old 2.0.1 icon had no source
  vector; it is preserved only in git history.

## Testing and validation

- Python: `pytest -q` (Home Assistant integration, backend API, migration, notifications,
  detection, stats, services, brand icon, browser tests if Firefox is available). Browser tests
  skip when Firefox is missing unless `POWER_OUTAGES_REQUIRE_BROWSER_TESTS=1`.
- Card: `npm run check` builds the bundle from `src` and CSS, checks syntax and markers via
  `scripts/validate-card.cjs`, runs `tests/card-functional.cjs` (existing layout/view-model
  assertions) and `tests/card-runtime.cjs` (async per-card runtime controller, debounce/race/
  cleanup and editor assertions).
- Distribution: `python scripts/validate_distribution.py` checks manifest/package/card version
  sync, translations key parity, entities/services, documentation and local links, release notes
  and synthetic screenshot format (2560×1440, optimized PNG without metadata chunks).
- Lint/format: `ruff check` and `ruff format --check` on `custom_components/power_outages`,
  `tests` and `scripts/validate_distribution.py`.
- Screenshots: `docs/images/power-outages-halcyon.png` and
  `docs/images/power-outages-home-assistant.png` are 2560×1440 synthetic renders of the built
  card; `docs/images/power-outages-runtime-editor-{halcyon,ha-light,ha-dark}.png` are 1600×1850
  synthetic renders of the 2.2 editor with a mocked backend profile preview;
  `docs/images/power-outages-icon-preview.png` shows the brand icon sizes on light/dark.
- CI (`.github/workflows/ci.yml`): `Integration (ruff, validation, pytest)` installs dev
  requirements, lints, validates distribution and runs pytest; `Card (node syntax, validation,
  functional tests)` runs `npm run check`.

## Maintenance notes

- Never commit `data/`, `secrets/`, dumps or real device credentials; all fixtures are synthetic.
- Keep `custom_components/power_outages/frontend/power-outages-card.js` generated from `src` via
  `npm run build`; never edit the bundle manually.
- When changing `runtime.py`, update both `sensor.py`/`manager.py` legacy expectations and
  `runtime_api.py` WebSocket responses plus their tests; keep the control example 05:19:12 intact.
- Brand images are lossless PNG with transparency, trimmed to a square canvas; see
  [CREDITS.md](../CREDITS.md) for Halcyon attribution (independent of the icon).
