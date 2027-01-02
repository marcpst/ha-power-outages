# Power Outages — technical reference

This reference describes Power Outages **3.3.3** for maintainers and advanced users. It covers
the integration backend, the schema-3 battery runtime model, the visual card/editor rebuild,
per-card visibility and order configuration, notifications, Halcyon token integration,
compatibility contracts and validation. Version 3.3.3 is a runtime data-quality patch: a
`stale_data` response no longer exposes previous `load_power_w`, `load_power_kw`, `soc_percent`
or derived SOC/energy metrics, and its stale source entry is marked without numeric values; the
legacy `stale` path likewise omits measured values. The card omits missing metrics and notification
placeholders render `—`; status literals, the runtime formula, entities, services, history,
statistics and configuration are unchanged. The 3.3.2 presentation and documentation work remains:
the bilingual showcase (`assets/screenshots/en/`, `assets/screenshots/pl/`), the shared vector
mockup (`assets/mockups/iphone-blueprint.svg`), the offline synthetic generator
(`scripts/render-showcase.py`, `scripts/showcase_data.py`) and the refreshed blueprint brand icon.
Integration logic, card logic, runtime and SOC calculations, outage detection, history,
uptime/downtime definitions, statistics, entities, services, notifications and configuration are
unchanged from 3.3.2. Version 3.3.1 introduced the card
editor's **Visibility and order** section now uses one row per tile with a drag handle
(`data-layout-drag-handle`, `draggable="true"`), localized name, dynamic **Ukryj/Pokaż**
(**Hide/Show**) button and separate Up/Down buttons. `moveLayoutOrderByOffset` swaps an item by
exactly one adjacent position and `reorderLayoutOrderByDrop` handles before/after/end drops without
duplicates or loss, including hidden tiles. Every action emits `config-changed` immediately so
the editor preview and saved card share the same order; the `layout: {order, hidden}` format and
legacy `show_history` compatibility are unchanged. The 3.3.0 work remains: the **Battery backup
time** disclosure chevron matches **Recent outages**, the runtime clock area uses compact balanced
`padding-block: var(--po-gap)`, and the runtime parameters expanded/collapsed preference is
persisted per card under a separate `.runtime` `localStorage` value
(`{"runtimeExpanded":boolean}`). The 3.2.2 availability work remains: **Availability** wraps the
ring chart, vertical divider and legend in a dedicated `.po-availability-inner` wrapper with
extra Halcyon-derived bottom padding (16 px at default pad), producing a clearly visible 26–34 px
bottom gap at 640/390/360 px without touching the top margin, ring sizes, 50:50 split, divider
position, typography, legend gaps, colours or hover/focus. The 3.2.1 rolling-average audit
(rejecting reversed-time records and confirming tile/dialog consistency and no recomputation on
the local runtime clock tick) and the 3.2.0 features remain: one shared `--po-ring-color` accent
for all rings with a lighter same-accent hover/focus highlight and muted peers, and the
**Average** tile as a native `<button>` opening a native `<dialog>` history view with a detailed
rolling-average chart (`po-stat-average-chart` in the tile preview), real event timestamps, point
values and rolling-window sample counts, clipped to the rounded tile like the PowerWalker UPS
temperature tile. The persistent history header state, local runtime countdown, runtime/SOC
formulas and all backend behavior remain unchanged. Backend modules, all 23 entities,
detection/state machine, archive/history, uptime/downtime, statistics calculations, services,
events, notifications, migrations and configuration compatibility are unchanged from 3.1.5 (and
3.0.0). The minimum supported Home Assistant version is **2026.3** for local brand assets and the
repository targets **2026.10+** in HACS metadata.

## What the integration does

Power Outages monitors one mains-availability binary sensor and an optional backup-power binary
sensor. `OutageManager` keeps the existing confirmation state machine: only confirmed `on → off`
starts an outage, only confirmed `off → on` closes it, `unknown`/`unavailable` never create an
outage, duplicate events are suppressed and archive/statistics state survives restarts. The
archive format, storage version, uptime/downtime definitions, statistics, services and all 23
entities (`entity_id`, `unique_id`, `device_class`, units, attributes, meaning) are unchanged from
2.2.1.

The integration only reads entities exposed by Home Assistant. It does not control inverters,
batteries, BMS, Modbus devices or relays and it creates no template/source sensors. The four
services remain `start_outage`, `end_outage`, `import_events` and `export_events`; their YAML
contract is in `services.yaml` and translations in `strings.json`.

## Repository layout

- `custom_components/power_outages/manager.py` — outage state machine, archive, statistics,
  notification dispatch, SOC cycle persistence and live settings application.
- `custom_components/power_outages/runtime.py` — legacy estimator constants and status
  compatibility (`stale` for legacy consumers, `stale_data` for schema-3 responses).
- `custom_components/power_outages/runtime_sources.py` — the only active schema-3 parameter
  resolver and calculation engine.
- `custom_components/power_outages/runtime_api.py` — WebSocket `power_outages/runtime_calculate`,
  schema dispatch, entity permission filtering and response shape.
- `custom_components/power_outages/notification_settings.py` — notification validation, localisable
  defaults, template rendering, payload builder with optional-metadata fallback and persisted
  notification-state sanitizing.
- `custom_components/power_outages/settings_api.py` — admin WebSocket operations
  `power_outages/settings_get` / `power_outages/settings_save` used by the card editor to mirror
  settings into the integration.
- `custom_components/power_outages/const.py`, `config_flow.py`, `strings.json`,
  `translations/en.json`, `translations/pl.json` — configuration keys, base Config Flow / Options
  Flow and translations. The Options Flow manages only `grid_entity`, `backup_entity` and
  `notify_service`.
- `src/power-outages-card.js`, `src/power-outages-card.css` — single card/editor implementation;
  `scripts/build-card.cjs` embeds CSS into
  `custom_components/power_outages/frontend/power-outages-card.js`.
- `tests/` — Python backend/integration tests, Node frontend tests and the Firefox visual suite.
- `docs/images/` — synthetic real-browser screenshots; `docs/release-notes/` — bilingual release
  notes.

Obsolete discovery logic, the device-profile database module and the old profile-based source
resolver were removed in 3.0.0. No manufacturer/model database, recognition path or profile
selector remains active.

## Integration configuration and migration

The config entry version/minor version remain `1`/`4`. Existing entries load without re-add.
`CONF_RUNTIME_SETTINGS` and `CONF_NOTIFICATION_SETTINGS` are optional entry options managed by the
card editor; legacy runtime values in `entry.data` are never deleted and continue to feed the
legacy `sensor.power_outages_battery_runtime` compatibility path. Options Flow preserves unknown
options when saving base fields.

Old per-card YAML is handled in the frontend:

- no `runtime` section → legacy integration runtime sensor compatibility (no per-card WS call);
- `runtime: {mode: sensor, runtime_entity: ...}` → legacy sensor payload, value shown without
  estimate tag; literal `stale` returned by backend remains rendered as no data;
- `runtime: {mode: disabled}` / `{disabled: true}` → tile not rendered, no placeholder, no WS
  calculation or logs;
- old calculated fields mapping: manual `capacity_kwh` → `capacity_value` + `capacity_unit: kWh`,
  entity capacity/SOC/min-SOC/load entities are copied one-to-one, old default min SOC maps to
  manual 10 %, max SOC defaults to manual 100 %; manual SOC, profiles, modules, capacity
  calculations, topology, efficiency and other removed v2 fields are **not** copied. Normalized
  YAML never exports removed fields. Opening a legacy card in the editor shows the simple model;
  existing history and integration data are untouched.

`schema_version: 3` is sent by the new calculator; v2 payloads carrying removed keys are rejected
as `not_configured` with `error_field: schema_version` rather than activating removed logic. The
legacy v2 `sensor` mode and legacy 2.1 estimator remain available for old API consumers; legacy
stale responses use the literal status `stale`, while schema-3 live-input staleness returns
`stale_data`.

## Schema-3 runtime model (`runtime_sources.py`)

The active request contains `schema_version: 3`, `mode: "calculated"`, optional server-side
`runtime_entity` compatibility and six user parameters:

| Parameter | Fields | Rules |
|---|---|---|
| Mains state | `grid_entity` (card/editor setting) | Existing binary sensor; `on` present, `off` outage, unknown/unavailable ignored by detection |
| Capacity | `capacity_source: manual\|entity`, `capacity_value`, `capacity_unit: kWh\|Wh`, `capacity_entity` | Positive finite value; entity accepts `Wh`/`kWh`, rejects `total_increasing` energy counters, unavailable/unknown and wrong units |
| Current SOC | `soc_entity` | Mandatory live entity, unit `%`, numeric 0–100; manual SOC is not supported |
| Minimum SOC | `min_soc_source: manual\|entity`, `min_soc`, `min_soc_entity` | Default 10 % when omitted; manual 0–100 %; entity `%` 0–100 |
| Maximum SOC | `max_soc_source: manual\|entity`, `max_soc`, `max_soc_entity` | Default 100 %; caps SOC from above; `min_soc >= max_soc` → `invalid_soc_range` |
| House load | `load_entity` | Live entity in `W`/`kW`, non-negative finite; rejects energy `device_class` / `total_increasing` counters even with a mislabelled unit |

There is no efficiency input, no hidden efficiency correction and no profile/recognition field.
Capacity entity values are converted from Wh to kWh (`× 0.001`); manual values use the selected
unit. Live load/SOC freshness window is 300 seconds; stale live inputs return `stale_data` with
`error_field` naming the entity. Capacity/minimum/maximum entities are configuration parameters,
not live measurements, so they are not freshness-expired.

Calculation order:

```text
effective_soc      = min(current_soc, max_soc)
available_soc      = max(0, effective_soc - minimum_soc)
available_energy   = capacity_kwh * available_soc / 100      [kWh]
runtime_hours      = available_energy / (load_w / 1000)
value_seconds      = round(runtime_hours * 3600)              [HH:MM:SS in the card]
```

Control example: 16 kWh, SOC 80 %, min SOC 10 %, max SOC 100 %, load 2 kW → 11.2 kWh available,
**05:36:00**. If effective SOC is below minimum, status is `soc_below_min`, value is null and
available energy is 0; equal to minimum with positive load returns value 0 (`00:00:00`). Zero load
returns `no_load` with value null and all other known metrics preserved; the card shows **—** /
**Brak obciążenia** and never infinity. Missing/invalid/wrong-unit/unavailable/stale inputs return
`not_configured`, `invalid_unit`, `invalid_value`, `invalid_capacity`, `invalid_soc_range`,
`stale_data` or `unavailable`, and the card shows **— / Brak danych**. A `stale_data` response
does not expose measurement-derived fields (`load_power_w`, `load_power_kw`, `soc_percent`,
`available_soc_percent`, `available_energy_kwh`) or numeric values in the stale source entry, so an
old load reading is never presented as current telemetry. Legacy stale responses likewise omit
`load_power_w` and `soc_percent` while retaining capacity/reserve/efficiency configuration fields.
The response carries `schema_version`, `capacity_kwh`, `capacity_source`, `capacity_details`,
`available_energy_kwh`, `soc_percent`, `min_soc_percent`, `max_soc_percent`, `effective_soc_percent`,
`available_soc_percent`, `load_power_w`, `load_power_kw`, `valid_until` and per-parameter
`sources` (`source`, `label_key`, `entity_id`, `value`, `unit`, status/error when invalid).

The card invokes the calculator through `hass.callWS(runtimeRequestPayload(runtime))`; `power_outages/runtime_calculate` is its only runtime WS command. It validates the
request with voluptuous, restricts readable entities to `requested_entity_ids`, rejects removed
v2 fields, limits schemas, and never returns raw exceptions. The card never contains the runtime
formula; it displays `value` and joins `sources` metadata for the parameter-sources panel.

## Card runtime lifecycle and UI

`src/power-outages-card.js` normalizes config, debounces WS requests (80 ms), ignores stale
responses by sequence number and schedules a refresh at `valid_until`. `getStubConfig` returns
vendor-neutral manual defaults (no automatically detected entities or capacity). The runtime tile
is rendered while enabled for loading/valid/unavailable states; state attributes expose
`data-state`, `data-active`, `data-available`, `data-source`, `data-mode`, `data-estimate`,
`data-capacity-source`, `data-soc-source`, `data-grid-source`, capacity/available-energy/SOC/load
numeric telemetry and `data-runtime-metric` details. Valid results show the unchanged-size
`HH:MM:SS` clock in a compact time area whose `.po-runtime-main` uses `min-height: 0` and balanced
`padding-block: var(--po-gap)` (12 px at the default Halcyon gap) with `margin: 0` on
`.po-runtime-clock`, separated from the parameters by a subtle horizontal `--po-line-soft` divider
with a centered 44 px disclosure button and 28 px icon disc. The disclosure chevron matches the
history chevron: expanded parameters point up (`rotate(180deg)`), collapsed parameters point down
(`rotate(0deg)`), both using the shared `--po-motion-duration`/`--po-motion-ease` transition with
the `prefers-reduced-motion: reduce` removal, keyboard support and localized
`aria-expanded`/`aria-label` semantics. The button toggles a two-column parameter grid: left
column **Pojemność / SOC / Obciążenie**, right column **Dostępna energia / Zakres**, with explicit
units; compatibility attributes from a legacy runtime sensor are mapped into the same grid.
Parameters stay in two columns at 390 px and wider and stack only below the 340 px card query;
collapse state is a per-card browser preference (`_runtimeDetailsExpanded`) persisted under the
separate `.runtime` key described below, not stored in configuration, and toggling mutates the
existing DOM without rebuilding or refetching runtime data. The standard `--po-surface-tile`
surface is used on grid and the active Halcyon highlight (`po-tile--active`) **only while a
confirmed outage is ongoing**; the former standalone **Szacunek** tag is removed. Disabled
configuration hides the tile entirely and performs no calculation; legacy `sensor` runtime renders
the backend value without a tag.

The runtime clock is a local, instance-owned countdown rather than a reason to re-render the card.
Each accepted WebSocket result stores an anchor (`seconds` and receipt timestamp → deadline), and a
single `setInterval(…, 1000)` runs only while the card is connected, the runtime tile is visible
with an available positive value, the document is not hidden and the clock element exists. A tick
computes the remaining time from the anchor with `Math.ceil`, updates only the three
`.po-clock-digits` text nodes when their value changes, refreshes the clock/tile `aria-label` and
updates the in-memory runtime view model; it performs no `setConfig`, no full render, no DOM
replacement other than the runtime tile patch when a new WebSocket result arrives and no
WebSocket call per second. WebSocket requests remain driven only by configuration/entity changes,
the existing `valid_until` expiry and reconnect. `visibilitychange` clears the interval while the
tab is hidden and immediately recomputes the display from the anchor when visible again; disconnect
clears the timer and reconnect starts at most one timer. Real-DOM state updates are applied with
`morphDomNode` (attributes, text and children) instead of replacing `shadowRoot.innerHTML`, so
cards, history rows and unrelated tiles keep their node identity and scroll position; the managed
duration sensor is excluded from the card state signature while the configured runtime model owns
the tile. Node tests use a fake DOM fallback (no real timers); the Firefox targeted probe measures
the real interval, DOM node identity, scroll position, WebSocket count and visibility/reconnect
behavior.

The main card presentation keeps the PowerWalker-style header (`po-head` margins, left-aligned
editable title, grid pill with live dot underneath, spacing to content). The two status tiles follow
the exact PowerWalker metric-tile geometry: `justify-content: space-between`, an 8 px
`--halcyon-gap`-scaled gap, 84 px minimum height, 10/12 px `--halcyon-pad`-scaled padding, a 40 px
circular `.po-icon-well` using `--po-surface-well`, `--po-ink-secondary` and `--po-well-shadow`,
label to its right and value below aligned with the icon well's left edge; helper descriptions are
removed. **Supply availability** is a single `.po-availability` shared-surface tile with a
vertical flex construction. Its heading is the same shared `.po-tile-head` pattern as **Power
source** and **Outage status**: `<div class="po-tile-head po-availability-head">` containing a
40 px circular `.po-icon-well` with an 18 px `mdi:chart-donut` icon and an
`<h3 class="po-tile-name" id="po-availability-title">` labelled "Dostępność" / "Availability". No
availability-specific title, font, icon or colour override exists: `.po-availability-head` adds
only the full width, the source-tile 10/12 px Halcyon-density-scaled padding and joins the shared
metric-header rule for the same 10 px scaled icon-to-title gap and vertical centring. The header
therefore has identical `.po-tile-head` muted label ink, label-font family, 14 px font size, medium
weight, 1.25 line height, letter spacing, text transform, 40 px/18 px icon-well geometry, background,
icon colour, shadow and alignment as the Power source tile; only the icon glyph and text differ.
It is followed by `.po-availability-body`, which keeps the outer inline and bottom Halcyon
padding and wraps a dedicated `.po-availability-inner` element. That wrapper is the
`minmax(0, 1fr) var(--po-availability-divider-width) minmax(0, 1fr)` grid of equal chart and
legend halves and contains the chart, vertical divider and legend together. The decorative
`.po-availability-divider` uses `--po-line-soft`, width
`--po-availability-divider-width: max(1px, var(--po-border-width))` (so themes such as Halcyon
Porcelain with zero `--halcyon-line-width` still show a 1 px hairline), an inset 6 px
Halcyon-pad-scaled block margin and pill radius. The shared header already contributes the top
seam padding below its icon/title, so the outer body uses
`padding: 0 var(--po-panel-pad-inline) var(--po-panel-pad-block)` (inline 12 px, or 8 px at
≤390 px; bottom `10 px * --halcyon-pad`) with no duplicated top padding or child offsets.
Inside it, the wrapper adds dedicated inner bottom breathing room:
`padding-bottom: calc(var(--po-panel-pad-block) * 1.6)`, i.e. **16 px** extra at the default
Halcyon pad. Real Firefox measurements confirm the lowest visible content
keeps a clear gap above the tile's inner bottom edge: at 640 px the outer ring has 18 px top /
34 px bottom and the legend 17.7 px top / 33.7 px bottom; at 390 px the ring has 25.37 / 41.37 px
and the legend 10 / 26 px; at 360 px the ring has 24.8 / 40.82 px and the legend 10 / 26 px. The
bottom gap is therefore always at least 26 px and never smaller than the top gap (including the
largest ring top gap), while the ring SVG and legend centres remain aligned to the content row
centre. The decorative `.po-availability-chart` SVG is centered in
its half at `clamp(108px, 28cqw, 160px)` square (`viewBox="0 0 120 120"`, center 60,60,
`aria-hidden="true"`, `focusable="false"`) with three independent `<g>` rings using radii **22**
(today, inner), **36** (month, middle) and **50** (year, outer), 8-unit stroke width and balanced
6-unit gaps. Each ring has a tinted track and a progress arc with `pathLength="100"`,
`stroke-dasharray="100"`, `stroke-dashoffset = 100 - clamp(percent, 0, 100)`, rotated `-90°` around
the shared center; partial arcs use round line caps, a full 100% arc uses butt caps
(`po-ring-arc--full`), and 0%/unavailable periods render no arc. All three ring arcs use the exact same
`--po-ring-color: var(--halcyon-accent, var(--primary-color, var(--accent-color, var(--po-ink))))`
and all tracks use the same
`--po-ring-track: color-mix(in srgb, var(--po-ring-color) 18%, transparent)`; there is no
per-period arc mix, track mix or glow mix. Base legend values use one shared
`--po-ring-ink: color-mix(in srgb, var(--po-ring-color) 56%, var(--po-ink-strong))` and captions use
`--po-ink-muted`, so no period has an independent hue or intensity and no arbitrary RGB/HEX is
introduced. Legend rows are a `role="list"` of three
`.po-availability-item` entries (`role="listitem"`, `tabindex="0"`), each stacking only a smaller
proportional tabular value (`clamp(var(--po-fs-l), 2.8cqw, var(--po-fs-xl))`) with its `%` unit
above one `.po-availability-caption` line (`--po-fs-m`, muted `--po-ink-muted`). The caption merges
the period label and localized outage count from the exact same period data as the uptime
percentage via `period_outages: "{period} ({count})"`: `Dzisiaj (0 awarii)`, `Styczeń (2 awarie)`,
`2027 (6 awarii)`; English uses `Today (0 outages)`, `January (2 outages)` and the existing
`outage_forms` singular/plural rules. The old separate period-label and count rows
(`.po-availability-label`/`.po-availability-count`) are removed, so the period name appears exactly
once. The legend is a flex column with a `clamp(10px, 2.8cqw, 16px)` × `--halcyon-gap` group gap;
the body centres both columns vertically in its content row (below the single header seam
padding and above the single bottom Halcyon padding), keeps the first and last rows and the ring
clear of every tile edge, and gives the three groups equal spacing without per-row offsets. Ring → legend and legend → ring highlighting is pure CSS via `:has()` on stable
`.po-ring--<period>` / `.po-availability-item--<period>` classes and `data-period` keys: hovering a
ring or legend row or keyboard-focusing a legend row keeps the active ring at full opacity and
highlights it with `--po-ring-highlight: color-mix(in srgb, var(--po-ring-color) 80%, white)`, a
same-accent glow (`color-mix(..., 52%)`), a 30% highlight track and `--po-ring-ink-active` legend
value plus `--po-ink-strong` caption; the other rings drop to 55% opacity. Legend rows expose
`:focus-visible` 2 px `--po-focus` outlines and the same ring/value/caption highlight from the
keyboard; no extra buttons or JavaScript interaction handlers are added. The old summaries, status dots and `.po-period` cells remain removed while the
availability values, periods, warning/error notes and data sources are unchanged.
**Outage statistics** renders three independent tiles in an explicit CSS Grid:
`.po-stats { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--po-gap); }`.
The same `--po-gap` token drives `.po-layout` row and column gaps, so every main tile and statistics
tile shares one Halcyon spacing rhythm at every width. Last/Ostatnio and Average/Średnio occupy the
two columns of row one; Total/Łącznie stays one equal base-size tile left-aligned in row two with an
empty second cell and never spans both columns (the old `.po-stat--total` full-width rule is
removed). At very narrow card widths (≤340 px) the same grid switches to one column. All three
articles share the single `.po-stat` base component: independent `--po-surface-tile` background,
`--po-radius-tile` radius, `--po-tile-shadow`, overflow clip, `--po-panel-pad-block` /
`--po-panel-pad-inline` padding (10/12 px, shared 8 px inline at ≤390 px), `--po-panel-row-head:
40px`, `--po-panel-row-reading` and `--po-panel-row-caption` tracks. No `.po-stat + .po-stat`
borders, separator lines or shared `.po-stats` background exist; hover feedback applies per
`.po-stat`. Each tile's header is the exact shared `.po-tile-head` / 40 px `.po-icon-well` / 18 px
`.po-tile-icon` / `.po-tile-name` construction from the source tile, with the same 10 px scaled gap,
muted label ink, label font, 14 px size, medium weight and line height: `mdi:calendar-clock` for
Last/Ostatnio, `mdi:timer-outline` for Average/Średnio and `mdi:counter` for Total/Łącznie. No
statistics-only font shrinking or header override exists; the narrow `@container po-tile` rule
only allows header wrapping.

**Last/Ostatnio** keeps the prominent date (`--po-stat-date`), then a `.po-stat-times` line with
start and end clocks at the same smaller `--po-fs-s` size separated by a same-colour `·`
(`<span class="po-stat-time-sep">`), and the duration (`HH:MM:SS`) below in `.po-stat-sub`. The end
clock comes only from the stored archive end (`sensor.power_outages_last_end` / `history.last_end`);
the frontend never adds duration to the start. An active outage renders `start · Trwa/Ongoing`
with the existing ongoing badge and no end slot; an empty archive keeps its dash placeholder and
compact layout.

**Average/Średnio** is a presentation-only rolling-average chart modeled on the Halcyon temperature
SensorCard and extended with a native history dialog. `computeRollingAverageSeries(events, 5)`
reads the existing archive history, excludes ongoing events (`status === "ongoing"` or missing
`end`), missing/invalid timestamps, reversed timestamps (`end` before `start`) and invalid
durations, orders completed outages chronologically by start timestamp and computes for each point
the arithmetic mean of the last at most five completed outages (using fewer available events at
the start, rounded to whole seconds); each point also carries `startMs`, `endMs` and
`durationSeconds` for real axis/timestamp labels. In plain language, the chart shows how the
average duration of the last up to five completed outages changes over time — it is not an average
over the last five minutes, hours or days. The first point equals the first completed outage, the
second is the mean of two, and from the sixth point onward each value uses exactly the five latest
completed outages. Tile preview and dialog map the same series, so their latest value, point
values and sample counts agree; empty/single-point states are explicit and never fabricate data.
`rollingAverageDialogChartGeometry(values)` maps the series to the `viewBox="0 0 100 40"` geometry:
x spans 0–100, y spans 6–34 with a calm midline y=20 for equal values, single points centred at
x=50, `preserveAspectRatio="none"` and a `vector-effect="non-scaling-stroke"` line. The tile is a
native `<button type="button" data-action="open-average" aria-haspopup="dialog"
aria-controls="po-average-dialog">` with a localized accessible label, visually identical to the
other statistics tiles. Its preview markup keeps `.po-stat-average-chartwrap` (`role="img"`,
localized `aria-label` containing only formatted times/counts) with compact
`.po-stat-average-latest` above the SVG `po-stat-average-chart` (`po-stat-average-area` at 18%
`--po-accent`, `po-stat-average-line` 2 px round caps/joins). The preview SVG is an absolute bottom
layer (`position: absolute; z-index: 0; left/right/bottom: 0; width: 100%; height: max(22px,
min(46%, calc(100% - 82px))); overflow: hidden; pointer-events: none`) below text at z-index 1
inside the rounded `overflow: hidden` `.po-stat` tile, so it is clipped by the tile shape like the
PowerWalker UPS temperature tile; the old layered/flex `overflow: visible` chart wrapper was
removed.

`buildAverageDialogModel(chart, lang, timeZone)` derives the dialog content from the existing
`averageChart` series without fetching anything: current `latestText`, `count`, up to five point
rows (index, real date/time label, `HH:MM:SS` value and rolling-window sample text), real
start/end time axis labels, value-axis labels, chart `geometry` (path, area, one `h0.01` marker per
point) and localized `ariaLabel`. Empty or single-point history produces `limited: true` and an
explicit limited-data message without fabricating points. A native `<dialog id="po-average-dialog"
class="po-dialog po-average-dialog" role="dialog" aria-modal="true" aria-labelledby="..."
aria-describedby="...">` is lazily appended as a sibling of `<ha-card>` in the card shadow root
(top layer, no external library) with `renderAverageDialogMarkup`: header icon/title/description
and close button (`data-action="close-average"`, `mdi:close`, autofocus), summary value/count
badge, chart section with y-axis/value labels, SVG plot, x-axis time labels, limited-data note,
and an ordered `.po-dialog-points` list. Clicking the tile or activating it with Enter/Space opens
the dialog, stores the trigger, shows it modally and focuses the close button; `_onAverageDialogClick`
closes on the close button or backdrop, native Escape closes, `_onAverageDialogKeydown` traps
Tab/Shift+Tab inside focused controls, and `_onAverageDialogClosed` restores focus to the Average
tile. Opening does not refetch history or mutate `model.events`. Dialog styling uses
`--po-dialog-shadow` and `--po-scrim` Halcyon → HA → local fallbacks, `width: min(560px,
calc(100vw - 24px))`, `max-height: min(calc(100dvh - 24px), 820px)`, a scrollable `.po-dialog-body`,
chart height `clamp(112px, 22dvh, 164px)`, subtle `po-dialog-in` animation only under
`prefers-reduced-motion: no-preference`, reduced-motion removal, `prefers-contrast: more` and
`forced-colors` palette rules. Fewer than two valid points in the tile render the existing
`.po-stat-average-empty` dash state with `stat_average_insufficient` (or `Brak danych` when history
is unavailable) and no SVG line; no fabricated points are created. The chart/dialog are compiled
with the view model (not on the runtime clock tick; the clock probe asserts the same view-model
and dialog object identity across ticks and no DOM replacement) and leave the integration's
`avg_seconds`, `avg_hms`, `sensor.power_outages_average_duration` definition and the model's
`averageSeconds` / `averageText` fields unchanged. **Total/Łącznie** keeps the localized all-outage count and total
duration unchanged.
**Recent outages** uses one unified `--po-surface-tile` surface for panel, toggle and body and
the exact shared `.po-tile-head` + 40 px `.po-icon-well` + 18 px `mdi:history` + `.po-tile-name`
construction: `<button type="button" class="po-tile-head po-panel-head po-history-toggle">` with
`<span class="po-icon-well">`, `<span class="po-tile-name" id="po-history-title">` and the round
`.po-history-chevron` control. There is no `.po-panel-title` or `.po-history-icon` variant; the
header uses the same muted ink, label font, 14 px/medium typography, 10 px scaled icon/title gap
and 10/12 px scaled padding as the other tiles (and the same compact padding overrides). The native
button starts expanded with the chevron pointing up (`transform: rotate(180deg)`), toggles
`aria-expanded`/`hidden`, rotates smoothly to down (`rotate(0deg)`) when collapsed using
`--po-motion-duration`/`--po-motion-ease`, supports Enter/Space and whole-header click, keeps a
visible `:focus-visible` outline, removes the transition under `prefers-reduced-motion: reduce` and
preserves loaded rows without refetching or losing state. No legacy terminal prompt or separate
header/body background remains.

### History header state persistence

The expanded/collapsed state of **Recent outages** is a per-card browser UI preference. Each card
instance receives a stable auto-generated `instance_id` (normalized/exported in card configuration
and advertised once to Home Assistant through `config-changed` when generated, so editor/config
saves preserve it without manual entry); legacy configs without it are upgraded transparently.
The state is a small JSON value `{"historyExpanded":boolean}` stored in `localStorage` under
`power-outages-card.ui.v1.<instance_id>.history`; an anonymous config-fingerprint + active-slot
alias key is used only as a fallback when configuration has not yet been persisted, allowing a
refresh to adopt existing canonical state. Concurrent cards get distinct active ids, editing the
card config keeps the id, and no state is written to Home Assistant backend, stores, entities or
helpers. All storage access is guarded in `try/catch` for missing, corrupt, blocked or private-mode
storage and cleared browser data; any failure falls back to the default expanded state and toggling
still works in memory. Persistence survives page refresh, view switches and re-renders; the
history payload is still fetched only by the existing backend path and rows are not refetched or
lost when collapsing/expanding.

The **Battery backup time** parameters disclosure uses the same per-card convention under a
separate key: `power-outages-card.ui.v1.<instance_id>.runtime` stores the JSON value
`{"runtimeExpanded":boolean}` via `runtimeStateStorageKey`/`writePersistedRuntimeExpanded`, while
history continues to use `.history`. Toggling runtime parameters never writes the history key and
toggling history never writes the runtime key. The config-fingerprint + active-slot alias fallback
can restore an anonymous card when either history or runtime canonical state exists, so a card
whose runtime preference was changed before its configuration was saved still adopts the same
instance after refresh. Separate card instances keep independent runtime and history state; a
blocked, corrupt or unavailable `localStorage` falls back to the default expanded parameters while
toggling remains functional in memory. Runtime preference restoration happens during instance
resolution/`setConfig` before render, survives refresh, Home Assistant re-renders and reopening the
dashboard, and triggers no runtime WebSocket request, calculation or archive change.

### Visibility and order configuration

Every card has a normalized per-card `layout: {order: [...], hidden: [...]}` setting covering the
six user-visible elements: `power_source`, `outage_status`, `battery_runtime`, `history`,
`availability`, `statistics`. Default order preserves the previous card layout and all elements
are visible. Missing/invalid entries are cleaned and missing elements appended deterministically;
a legacy `show_history: false` maps to `hidden: ["history"]` and `show_history` stays synchronized
for backward compatibility. Hidden elements stay in `order` so their remembered position is
retained: showing a tile restores the remembered slot, and reordering never changes visibility.
The Up/Down controls call `moveLayoutOrderByOffset` to swap an item with exactly one adjacent
neighbor (boundary moves are no-ops and the buttons are disabled); drag-and-drop calls
`reorderLayoutOrderByDrop` to insert the dragged item before or after the unambiguous target row
or at the list end. Both helpers operate on the complete `order` list including hidden tiles and
never duplicate or drop an element. `reorderLayoutOrder` remains as the positional compatibility
helper. Rendering walks `order`, skips hidden/disabled elements and promotes a lone half-width
source/outage tile to a full row. `exportCardConfig` round-trips the normalized layout; separate
card instances keep independent settings. No global configuration or backend call is involved.

## Visual editor and settings mirroring

The editor (`power-outages-card-editor`) has hierarchy **Karta Power Outages → Czas podtrzymania →
Dane pomiarowe → Magazyn energii → Powiadomienia → Widoczność i kolejność**. The general card
title is the single **Karta Power Outages** heading; it is not repeated as a nested section title.
The **Widoczność i kolejność** section renders one list row per configurable element:
`[drag handle] [localized name] [Ukryj/Pokaż or Hide/Show] [Up] [Down]`. The handle is a
`data-layout-drag-handle` `span` with `draggable="true"`, `role="img"` and a localized
`aria-label`; only this handle starts a drag. Visibility and move actions are native `<button>`
elements with localized `aria-label` and `title`, `data-focus-key` focus restoration, visible
`:focus-visible` outlines, tokenised hover/active/disabled states and disabled boundary arrows
(first Up, last Down). Rows stay on one line at 360/390/640/1440 px without overflow, using
Halcyon/HA spacing, surface, border and accent tokens. Dragging adds a `.po-layout-editor-row--dragging`
state and a `.po-layout-editor-row--drop-before`/`--drop-after` accent marker without layout shift;
hidden rows remain draggable and the target position is determined by the pointer relative to the
row midpoint, with the list end handled as the final position. Every click, keyboard activation
or drop emits `config-changed` immediately with the same normalized `layout` and synchronized
`show_history`; the editor preview and the real card share that configuration and renderer, and
the state survives save, editor reopen, YAML round-trip and dashboard reload. Up/Down buttons
provide the keyboard alternative to drag-and-drop and reduced-motion handling remains inherited
from the shared button rules. Every field
has one label and one short localized description. Native `ha-entity-picker` owns its visible
label: the editor passes `label`, `hass`, `value` and `includeDomains` as properties and renders
**no** second external `.po-field-label` for picker fields. Native fallback selects render exactly
one associated `<label for>`. Fieldsets use `display: block` with `min-inline-size: 0`; a separate
`.po-fieldset-body` carries the flex/grid layout, so legends cannot overlap or clip content.
Conditional controls update with source selects: capacity manual shows number + adjacent `kWh`/`Wh`
unit select, entity source shows the capacity picker; min/max source swaps between entity picker
and manual input. Numeric drafts and inline errors remain visible (`aria-invalid`,
`aria-describedby`), and invalid drafts are not emitted as config or saved. IDs are unique.

`settings_get` (any caller) returns `entry_id`, `grid_entity`, `backup_entity`, `notify_service`,
sanitized `runtime`, `notifications` (public defaults when legacy), `notification_defaults` and
`legacy_notifications`. When the card config has no runtime/notifications, the editor hydrates
them from this response. `settings_save` requires an administrator (`unauthorized` otherwise),
validates grid/notification settings, persists `runtime_settings` and `notification_settings` in
entry options, reloads the entry when the grid entity changes and otherwise applies settings live
through `manager.async_apply_settings`. Runtime remains also stored in the Lovelace card YAML;
backend mirroring lets SOC alerts run without an open browser. Save failures surface as subtle
read-only/error status without corrupting local config.

Notifications UI provides independent outage and restore forms (`enabled`, title, message, icon,
priority `low|normal|high|critical`) and a dynamic SOC threshold list: **Dodaj powiadomienie**
captures current inputs first, generates stable IDs with `crypto.randomUUID()` or a fallback,
supports edit/delete/enable/disable, sorts descending by SOC, validates 0–100 and duplicate
thresholds, and requires non-empty title/message only for enabled entries. Disabled entries may
keep empty text. Config-changed events and `settings_save` payloads preserve all stable IDs.

## Notifications

`notify_service` remains the single integration target configured in Options Flow. Legacy mode
(`notification_settings is None`) keeps the historical immediate power-lost alert and catalog
restore/short/startup notifications unchanged. When custom settings are saved:

- **Outage:** one notification after a confirmed outage start (`_async_record_start`).
- **Restore:** one notification only when an archived outage is closed by a confirmed return;
  no startup or short-interruption restore message is generated from custom rules.
- **SOC thresholds:** observer on the configured SOC entity. It reacts only when SOC decreases
  and crosses thresholds downwards (`previous > threshold >= value`), processes all crossed
  enabled thresholds in descending normalized order, requires an ongoing outage, `grid == off`
  and `backup_active() is provided true`; otherwise crossings are marked handled without sending.
  Each threshold has a handled ID set persisted with the cycle identity (archive outage `id`) and
  last SOC under Store key `power_outages.notification_state.<entry_id>`
  (`NOTIFICATION_STATE_VERSION = 1`). Restart restores handled IDs/last SOC for the same ongoing
  cycle; a different/stale cycle resets baseline without retroactive alerts. New thresholds added
  mid-outage are included; already handled IDs are not resent. Closing/restarting a new outage
  produces a new cycle.
- Templates support `{soc}`, `{threshold}`, `{duration}`, `{load}`, `{runtime}`, `{capacity}`,
  `{name}`; unknown placeholders remain unchanged and never raise. Localized defaults exist for
  English/Polish; exactly `pl` selects Polish, every other language selects English.
- Payload builder includes optional metadata in `data: {icon, priority}` and
  `data.push.interruption-level: "critical"` only for `notify.mobile_app_*` critical priority.
  If the notify service rejects the extended call, the sender retries with title/message only.
  Missing service logs only its name/error class, never message content, and never breaks outage
  detection.

Persistent deduplication is separate from outage/statistics state and does not alter archive or
uptime calculations.

## Entities, services and language

The 23 integration entities and their `entity_id`, `unique_id`, `device_class`, units and states
are preserved. `sensor.power_outages_battery_runtime` remains the legacy integration runtime
sensor with status/attributes compatible with 2.2.1. Services `start_outage`, `end_outage`,
`import_events`, `export_events` and Home Assistant events are unchanged. Language catalogs live
in `strings.json`, `translations/en.json` and `translations/pl.json`; runtime lookup uses
`hass.config.language` and Home Assistant translation helpers (`async_get_translations`) for
integration strings, while card/editor UI strings are embedded in both languages and selected from
card config or `hass.locale`/`hass.language`.

## Card presentation and Halcyon token layer

All styling lives in `src/power-outages-card.css` (one implementation for both themes). `:host`
defines role tokens with fallback chains: real Halcyon token → Home Assistant token → local
fallback, including surfaces, ink, lines, accent/active gradients and shadows, semantics, radius,
density multipliers (`--halcyon-gap`, `--halcyon-pad`, `--halcyon-round`), typography and form
controls (`--po-form-bg: var(--ha-color-form-background, var(--halcyon-surface-3,
var(--input-fill-color, ...)))`, `--po-form-radius: var(--ha-border-radius-md, ...)`,
`--po-control-shadow: var(--halcyon-control-shadow, none)`, error colors from Halcyon red / HA
error). No JavaScript detects Halcyon; missing tokens fall back to standard Home Assistant themes.
The card and editor share typography, radii, surfaces, spacing and control heights. Responsive
layout uses container queries (`po-card`, `po-tile`, `po-editor`); runtime parameters stay in two
columns down to 390 px and stack only below 340 px card width, availability keeps the equal 50:50
chart/legend split with divider down to 300 px card width and stacks vertically only below 300 px,
and statistics stack only below 340 px card width; the two-column statistics layout places Total
left in row two with an empty second cell rather than spanning both columns. Editor fields collapse to one column at ≤560 px,
legends and controls remain unclipped at 360 px, and long entity IDs wrap. The availability chart
width clamps between 108 px and 160 px (`28cqw`) while preserving a 1:1 aspect ratio; it is
centered horizontally and vertically in its half with body padding margins and never touches the
divider or tile edges. Icon wells, the runtime horizontal separator (`--po-runtime-divider` derived
from `--po-line-soft`/active ink), shared ring tokens (`--po-ring-color` from the Halcyon accent
chain, `--po-ring-highlight`, `--po-ring-track`, `--po-ring-glow`, `--po-ring-ink`,
`--po-ring-ink-active`), dialog tokens (`--po-dialog-shadow`, `--po-scrim`), panel/divider
separators (`--po-line-soft`), numeric/unit/label/count typography, compact captions and shared
panel surfaces all come from the existing Halcyon → HA → local fallback token layer; no second
theme layer or hard-coded colour was added. `prefers-reduced-motion: no-preference` adds the
subtle ring `stroke-dashoffset`/stroke/filter transition, ring opacity and value/label/count colour
transitions, history/runtime chevron transitions and the dialog open animation; `reduce` removes
them. `prefers-contrast: more` raises the shared track to 30%, uses primary ink for ring values and
captions without filters and strengthens the dialog chart line/dots; forced-colors maps ring tracks
to `CanvasText`, arcs to `Highlight` (no filter), divider to `CanvasText`, average chart line to
`Highlight`, area to `CanvasText`, dialog/close surfaces and text to system colors; focus-visible
outlines remain on the shared focus token.

## Screenshots, testing and validation

Documentation screenshots in `docs/images/` are real Firefox captures with synthetic data (no
image scaling or editing). Version 3.2.1 adds six captures:
`power-outages-3.2.1-availability-halcyon-dark.png`,
`power-outages-3.2.1-availability-halcyon-light.png`,
`power-outages-3.2.1-availability-bottom-margin.png`,
`power-outages-3.2.1-availability-hover.png`, `power-outages-3.2.1-average-tile.png` and
`power-outages-3.2.1-average-dialog.png`. Version 3.2.2 adds six margin captures documenting
Halcyon Dark/Light at 640/390/360 px:
`power-outages-3.2.2-availability-margin-halcyon-dark-640.png`,
`power-outages-3.2.2-availability-margin-halcyon-dark-390.png`,
`power-outages-3.2.2-availability-margin-halcyon-dark-360.png`,
`power-outages-3.2.2-availability-margin-halcyon-light-640.png`,
`power-outages-3.2.2-availability-margin-halcyon-light-390.png` and
`power-outages-3.2.2-availability-margin-halcyon-light-360.png`. Version 3.3.0 adds five runtime
captures: `power-outages-3.3.0-runtime-expanded-halcyon-dark.png`,
`power-outages-3.3.0-runtime-collapsed-halcyon-light.png`,
`power-outages-3.3.0-runtime-arrows-compare.png` (expanded and collapsed tiles side by side from
two real card instances), `power-outages-3.3.0-runtime-mobile.png` (Halcyon Light, 390 px) and
`power-outages-3.3.0-runtime-desktop.png` (Halcyon Dark, 1440 px). Version 3.3.1 adds four editor
captures: `power-outages-3.3.1-layout-editor-halcyon-dark-640.png`,
`power-outages-3.3.1-layout-editor-halcyon-light-390.png` (showing a hidden row with **Pokaż**),
`power-outages-3.3.1-layout-editor-ha-default-dark-360.png` and
`power-outages-3.3.1-layout-editor-ha-default-light-1440.png`. Version 3.3.2 adds fourteen showcase captures in `assets/screenshots/en/` and
`assets/screenshots/pl/` (`overview`, `outage`, `runtime`, `availability`, `statistics`,
`notifications`, `configuration`). They are real Firefox 390 × 844 viewport screenshots of the
built card and editor rendered against deterministic synthetic fixtures, embedded through
`assets/mockups/iphone-blueprint.svg` into shared 800 × 1280 blueprint images. The generator
never contacts Home Assistant; `scripts/showcase_data.py` verifies the runtime example
(16 kWh × (78% − 10%) = 10.88 kWh; 10.88 kWh / 1.85 kW = 21172 s = 05:52:52). The eight 3.2.0 captures (`power-outages-3.2.0-*`) and
eleven 3.1.5 captures (`power-outages-3.1.5-*`), ten 3.1.4 captures (`power-outages-3.1.4-*`),
eleven 3.1.3 captures (`power-outages-3.1.3-*`), twelve 3.1.2 captures (`power-outages-3.1.2-*`),
eight 3.1.1 captures (`power-outages-3.1.1-*`), twelve 3.1.0 captures (`power-outages-3.1-*`) and
earlier 3.0 captures remain for historical reference.
Test tiers:

- **Quick local:** `npm run check` (build, syntax, card validator, functional Node tests with
  1152 assertions, runtime Node tests with 306 assertions), targeted Firefox 3.3.1 visual test (four
  key themes — Halcyon Modern Dark/Light and HA Default Dark/Light — × widths 360/390/430/640/768/1024/1440
  px × normal/outage states = 56 card renders, plus runtime disclosure
  keyboard/focus/animation/re-render checks including Enter/Space/click operation, ARIA semantics,
  shared history chevron transition tokens, reduced-motion rules, compact real clock-gap geometry
  at 390/640/1440 px, disclosure/reduced-motion checks, real interval/DOM
  identity/scroll/visibility/reconnect clock probe including view-model/dialog identity checks that
  prove rolling-average data is not rebuilt on clock ticks, real refresh/view-switch/two-instance
  persistence checks for both history and runtime preferences (including separate keys, blocked
  `localStorage` fallback and independent card instances), a targeted 3.3.1 layout editor matrix
  across four themes × 360/390/640/1440 px (row controls, labels, focus-visible outlines,
  disabled boundary states, no overflow), a real button/preview workflow (Hide/Show, one-step
  Up/Down, boundaries, drag handle before/after drops including hidden tiles, no duplicates or
  visibility changes, editor reopen and real-card order), and real WebDriver Enter/Space keyboard
  activation with focus restoration, a real-pointer/keyboard availability interaction probe across the same four
  themes × 390/1440 px (shared base ring colour, lighter same-accent hover/focus, muted peers,
  bidirectional ring/legend linking, keyboard focus, disabled-card isolation and
  reduced-motion/high-contrast rules, optical Availability margin checks against visible header
  content for rings and legend at all widths), real-pointer/keyboard Average dialog interaction flows
  across the four themes (plus limited-history and active-outage cases: four themes × 390/1440 px ×
  runtime_ok = 8, one Halcyon Modern Dark 390 px empty_history case and one Halcyon Modern Dark 390
  px active_outage case = 10 dialog flows: pointer open, Tab focus trap, close button, trigger
  Enter open, Escape close and focus restoration), and `python3 scripts/validate_distribution.py`;
  Python backend tests are required only when backend files change. A release still runs the
  complete CI workflow (which executes the full Firefox suite with 1,740 card renders and 24 editor
  layouts).
- **Full CI (backend pytest + Node checks):** full `pytest` including Firefox visual suite when
  available, integration, permissions, migration, detection, archive, statistics, runtime schema,
  notifications, SOC dedup/persistence and accessibility checks. The preserved extended browser
  matrix covers **23 real Halcyon/HA theme profiles × 1280/820/520/380 widths** plus **4 key
  environments × six 1440/1024/768/430/390/360 widths** across 15 states (**1,740 card renders**),
  **24 editor layouts**, workflow/validation interactions, disclosure keyboard/animation/reduced
  motion checks, hover states and required screenshot PNG validation.
- **Extended/visual matrix:** the full 23-profile matrix is the slow periodic tier; do not repeat
  it for every small edit, but keep it in the repository for extended verification and release
  checks.

Validation scripts: `scripts/validate-card.cjs` (source/dist integrity, version sync, token
fallbacks, WebSocket surface), `python3 scripts/validate_distribution.py` (repository inventory,
manifest/hacs/package versions, translations, services, brand assets, bilingual docs, local
links, screenshots, changelog links) and `python3 scripts/validate_markdown.py` if present in
tooling. Run `git diff --check` before release. Security checks cover no secrets, no network calls
in card, admin-only settings write, entity permission filtering and no message logging.

## Maintenance notes

- Never reintroduce vendor/model detection or built-in battery profiles without an explicit
  product decision; runtime reads only user-selected Home Assistant entities and manual values.
- Keep all 23 entities, archive/storage formats, uptime/downtime definitions and services stable.
- When adding a status, update `runtime_sources.py`, `runtime.py` if legacy shares it,
  `runtime_api.py` schema, frontend message mapping, and tests for literal statuses.
- Keep notification IDs stable and never derive them from list indices. State persistence belongs
  in `notification_state.<entry_id>`; do not mix it with outage archive or statistics Store.
- Halcyon changes must go through the token layer in CSS only; do not modify Halcyon files or
  create separate Halcyon/HA component trees. Any new token needs an HA/local fallback.
- Release notes and `CHANGELOG.md` link `CREDITS.md` and the Halcyon repository; historical release
  notes are immutable. Brand assets are published through GitHub Releases to
  `brands.home-assistant.io/marketplace/power_outages/icon.png`; see `CREDITS.md`.
