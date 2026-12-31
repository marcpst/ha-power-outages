# Power Outages — technical reference

This reference describes Power Outages **2.1.0** for maintainers and advanced users.
Everyday configuration is described in [README.md](../README.md) and [README.pl.md](../README.pl.md).

## What the integration does

`power_outages` is a monitoring-only Home Assistant custom integration. It reads a mains-power
binary sensor and an optional backup-power binary sensor, records outage events in Home Assistant
storage and exposes the archive through sensors, services and a bundled Lovelace card. Outage
detection, archive persistence, statistics, services and notifications are unchanged from 2.0.x.

Battery hold-up time is a separate, optional mechanism. Since 2.1.0 its configuration belongs to
**each Lovelace card instance** and is edited in the card's visual editor or YAML. The integration
owns the shared validation and calculation algorithm and exposes it through the dedicated
`power_outages/runtime_calculate` WebSocket command. The integration-level runtime sensor
`sensor.power_outages_battery_runtime` is preserved for backward compatibility with 2.0.1
installations and old cards; it is no longer configured in the integration Options Flow.

## Repository layout

| Path | Responsibility |
|---|---|
| `custom_components/power_outages/__init__.py` | config entry setup, minor-version migration, service and runtime API registration |
| `config_flow.py` | single-step Config Flow and base Options Flow (grid, backup, notify only) |
| `manager.py` | outage detection, storage, notifications, legacy runtime sensor state |
| `runtime.py` | pure validation and calculation primitives shared by API and legacy sensor |
| `runtime_api.py` | dedicated WebSocket calculation operation for per-card settings |
| `discovery.py` | conservative Deye/Solarman suggestion helper retained with unit tests (not used for global configuration) |
| `sensor.py`, `binary_sensor.py`, `entity.py` | integration entities |
| `services.py`, `services.yaml` | `start_outage`, `end_outage`, `import_events`, `export_events` |
| `frontend.py` | static serving of the bundled card module versioned with `?v=VERSION` |
| `src/power-outages-card.{js,css}`, `frontend/power-outages-card.js` | card source and generated bundle (including visual editor) |
| `brand/icon.png`, `brand/icon@2x.png` | local Home Assistant brand assets (256×256 and 512×512) |
| `docs/branding/power-outages-icon.svg`, `...-1024.png` | editable vector source and high-resolution export |
| `docs/images/power-outages-icon-preview.png` | light/dark size preview (32/64/128/256 px) |
| `tests/test_runtime_api.py` | backend WebSocket/calculation validation matrix |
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

The card configuration model is shared by YAML and the visual editor:

```yaml
runtime:
  mode: calculated          # calculated | sensor | disabled
  runtime_entity: sensor.example_runtime   # used in sensor mode
  load_entity: sensor.example_load         # used in calculated mode
  soc_entity: sensor.example_soc           # used in calculated mode
  capacity_kwh: 16                         # calculated mode, > 0 and <= 1000
  min_soc: 10                              # calculated mode, 0..100 %
  efficiency: 95                           # calculated mode, > 0 and <= 100 %
```

- Only fields used by the active mode are sent to the backend; values belonging to inactive modes
  are preserved in the card config but ignored until the user switches back. Switching modes in
  the editor therefore never discards entered values.
- If `runtime` is omitted or `null`, the card uses the **2.0.x compatibility mode**: it reads
  `sensor.power_outages_battery_runtime` directly and makes no WebSocket runtime calls. A legacy
  disabled runtime sensor remains hidden as in 2.0.1.
- `runtime.mode: disabled` is explicit: the card renders no runtime tile or label, shows no
  runtime no-data placeholder and makes zero runtime backend calls, even if runtime inputs exist.
- Unknown/missing modes and non-object runtime blocks are rejected by `normalizeConfig()` with a
  clear configuration error; the card never silently falls back to a hard-coded sensor or
  capacity.
- `getStubConfig(hass)` proposes `mode: calculated` with load `sensor.deye_falownik_load_power`,
  SOC `sensor.deye_falownik_battery`, capacity 16 kWh, minimum SOC 10 % and efficiency 95 % only
  when both preferred Deye entities exist in the supplied `hass.states`; otherwise it proposes
  `mode: disabled`. These identifiers and numeric values are used exclusively as initial editor
  proposals when the user chooses calculation or adds a new card — they are never runtime
  fallbacks. The same values are also used as proposals when switching to calculated mode in
  the editor; existing saved values always win.

For a Deye/Solarman inverter the expected load entity is the combined three-phase
`sensor.deye_falownik_load_power` (**Load Power**, W, `device_class: power`,
`state_class: measurement`), not `today_energy_import`/`today_load_consumption` (kWh cumulative
energy), `grid_power`/`external_power` (grid import including battery charging), `load_ups_power`
(backup output only) or individual phase sensors. The expected SOC entity is the primary
`sensor.deye_falownik_battery` (%, `battery`, `measurement`), not pack-level `battery_1`/`battery_2`.
Usable capacity is entered by the user; Deye Ah values, nominal voltage and the unstable kWh
`battery_capacity` estimate are never used as usable kWh or direct available energy.

### Frontend–backend communication

The integration registers a dedicated Home Assistant WebSocket command once in `async_setup()`
through `runtime_api.async_register_runtime_api()`:

- command type: `power_outages/runtime_calculate`
- schema: required `mode` in `sensor|calculated|disabled`; optional string entity IDs
  (`runtime_entity`, `load_entity`, `soc_entity`) and optional numeric-or-string calculation
  fields (`capacity_kwh`, `min_soc`, `efficiency`). Extra/malformed messages are rejected by the
  Home Assistant WebSocket schema.
- the card calls `hass.callWS(runtimeRequestPayload(runtime))`; it never calls services or builds
  a second calculator. A response returns `{id, type: "result", success: true, result: {...}}`
  and `hass.callWS` resolves to the `result` object. The schema/transport is supported by the
  minimum Home Assistant version 2026.10.0 declared in `hacs.json` (and all versions since the
  long-standing WebSocket command API).
- the command has no config entry dependency and stores nothing. It reads the current
  `hass.states.get()` values for the supplied entity IDs, validates and calculates with the pure
  functions in `runtime.py`, and returns the result. There is no global sensor or entry per card,
  so two cards with different entities, capacities or modes are fully independent and changing
  one cannot affect another. A page reload or HA restart needs no cleanup beyond the card's own
  timers; backend state was never persisted.
- invalid semantic input returns a structured result with `value: null` and a status such as
  `invalid_capacity`, `invalid_unit`, `unavailable`, `soc_below_min`, `no_load` or
  `not_configured`; no raw traceback is sent. Malformed WebSocket envelopes are rejected by HA and
  appear to the card as a rejected promise.
- **entity read permissions:** the WebSocket handler filters every caller-supplied entity ID
  through Home Assistant's `filter_entity_ids_by_permission(user, ids, POLICY_READ)` before
  calling the calculator. A restricted user who cannot read an entity receives the exact same
  `unavailable` result shape as for a missing entity — no state value, unit/device-class
  metadata, expiry timestamp or existence information leaks. Admins and users with
  `access_all_entities` are unaffected.

Response fields: `mode`, `enabled`, `status`, `value` (whole seconds when `status == "ok"`,
otherwise `null`), `source` (`runtime_entity`, `estimate` or `none`), `estimate` boolean,
`load_power_w`, `soc_percent`, `available_energy_wh`, `capacity_kwh`, `min_soc_percent`,
`efficiency_percent`, optional `runtime_entity`/`load_entity`/`soc_entity`, optional `error_field`
for configuration errors, and `valid_until` (POSIX timestamp of the earliest input expiry for
valid load/SOC or runtime-sensor results, otherwise `null`).

### Backend validation and algorithm (`runtime.py`)

Pure functions without Home Assistant imports:

- `parse_state_number()` rejects `None`, booleans, empty/non-numeric strings, `unknown`,
  `unavailable`, `none`, `NaN` and infinities.
- `runtime_from_entity(value, unit, reported_at, now)` accepts `s`, `min`, `h`, `d`, rejects
  negative values and stale reports, and returns whole seconds.
- `load_power_watts(value, unit)` accepts `W` and `kW` (converting kW × 1000 to W), rejects
  negative values and unsupported units (including kWh/Wh energy counters). The API additionally
  rejects any load entity with `device_class: energy` even if mislabelled with a power unit.
- `battery_soc_percent(value, unit)` requires `%` and `0 <= SOC <= 100`.
- `estimate_runtime()` validates capacity (`capacity_kwh` required in the API; finite, `> 0`,
  `<= 1000 kWh`), minimum SOC (`0..100`, default 0 % if omitted), efficiency (`> 0` and `<= 100`,
  default 100 % if omitted), load, SOC, freshness, then checks `SOC < min_SOC` → status
  `soc_below_min` and no value. Zero load is checked after configuration/state validation and
  returns `no_load` with `value: null` and `load_power_w: 0` — never an infinite time. The exact
  formula is:
  `available_energy_wh = capacity_kwh × 1000 × (SOC − min_soc) / 100 × efficiency / 100`,
  `seconds = round(available_energy_wh / load_power_w × 3600)`.
  The control example 16 kWh, 80 % SOC, 10 % reserve, 95 % efficiency, 2000 W produces
  10 640 Wh = 10.64 kWh and 19 152 s = **05:19:12**. At SOC equal to reserve the result is a valid
  zero-second runtime (`00:00:00`).
- Freshness uses Home Assistant `last_reported` (falling back to `last_updated`) against
  `dt_util.utcnow()`. Inputs older than `MAX_RUNTIME_INPUT_AGE_SECONDS = 300` return status
  `stale` with no value. `valid_until` is the earliest input timestamp plus 300 s so the card can
  schedule a refresh at expiry; a fresh report makes the next call valid again.
- Status values: `ok`, `not_configured`, `unavailable`, `invalid_unit`, `invalid_value`,
  `invalid_capacity`, `invalid_min_soc`, `invalid_efficiency`, `soc_below_min`, `invalid_entity`,
  `invalid_mode`, `no_load`, `stale`, `disabled`.

### Card runtime lifecycle and states

`PowerOutagesCard` watches only the active runtime entities: `runtime_entity` in sensor mode,
`load_entity` and `soc_entity` in calculated mode, none in disabled/legacy mode. A watch
signature includes state value, unit, device class, state class and report timestamp so changes
in units or timestamps refresh the result.

- Input/config changes are debounced by `RUNTIME_DEBOUNCE_MS = 80` ms; repeated `hass` updates
  with unchanged watched inputs make no extra calls.
- Every scheduled request increments `_runtimeRequestSeq`; responses are applied only while the
  card is connected and the sequence matches, so late out-of-order responses are ignored.
- A response with `valid_until` schedules one expiry timer (`valid_until` + 1 s margin) that
  requests a fresh evaluation; stale responses clear the old value and stop scheduling.
- `disconnectedCallback()` clears debounce and expiry timers, increments the sequence, ignores
  in-flight responses and resets the watch key; reconnecting starts exactly one fresh request.
  No global listeners are added; the history toggle listener is attached to each freshly rendered
  DOM node.
- Rendering maps backend status to user-facing states without inventing values: `ok` — `HH:MM:SS`
  clock (via `formatHms`/`clockParts`, presentation only) with `Szacunek`/`Estimate` tag when
  `estimate: true` (`source: estimate`); `no_load` — `—` and `Brak obciążenia`/`No load`;
  `not_configured` — `—` and `Nie skonfigurowano`/`Not configured`; every unavailable/invalid/
  stale/communication-error status — `—` and `Brak danych`/`No data`. Rejected/absent
  `hass.callWS` calls are caught and shown as `communication_error` with the generic placeholder;
  raw errors are never rendered.
- `sensor` mode uses the backend result with `estimate: false` and no estimate tag. `calculated`
  mode results carry `estimate: true` and the tag. Both on grid and battery the calculated value
  is an estimate at the current load; the card never claims a guaranteed runtime.

### Visual editor

`PowerOutagesCardEditor` is a standard custom element returned by `getConfigElement()`:

- a dedicated **Czas podtrzymania / Backup runtime** section contains a native `<select>` for the
  three modes. Switching mode re-renders the section immediately and dispatches `config-changed`;
  there is no separate mode-confirmation step or submit button.
- `sensor` mode shows only `runtime_entity`; `calculated` mode shows all five fields
  (`load_entity`, `soc_entity`, `capacity_kwh`, `min_soc`, `efficiency`) together;
  `disabled` mode shows only the explanation that the tile is hidden. Other runtime fields stay
  in the saved runtime object so switching back restores user edits.
- every field has a localized label and short explanation. Numeric fields use `<input
  type="number">` with `min`, `max`, `step`, `placeholder` defaults, readable units and
  `setCustomValidity` rejection for invalid/out-of-range values; invalid input is not emitted.
  Empty numeric fields remove that value, letting the backend report `not_configured`.
- In Home Assistant the entity selectors are native searchable **`ha-entity-picker`** elements
  (`hass`, `value`, `includeDomains: ["sensor"]`, `label`, `value-changed`). In standalone test
  environments without that element a native `<select>` fallback lists available `sensor.*`
  entities with friendly names and preserves an unavailable saved value. Neither requires manual
  entity ID typing in normal use.
- generic settings (title, language, history limit, history visibility, compact, entity
  overrides) stay in the existing editor, and any change preserves all other settings and emits
  `config-changed` with the full canonical config. Re-opening the editor restores saved runtime
  values and never overwrites them with proposals.
- editor and runtime controls use the existing Halcyon token hierarchy with Home Assistant
  fallbacks, local container queries and visible `:focus-visible` styling.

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
Halcyon modes plus HA default light/dark), 12 synthetic states (healthy, long/empty history,
unavailable, active outage, degraded, runtime no-load/disabled/calculated/not-configured/
communication-error/sensor-mode) at 1280/820/520/380 px — **1,104 rendered combinations** — plus
keyboard/click disclosure interactions and real editor runtime DOM workflows.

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
  after publishing the v2.1.0 GitHub Release it can be verified independently. No PR to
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
  card; `docs/images/power-outages-icon-preview.png` shows the brand icon sizes on light/dark.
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
