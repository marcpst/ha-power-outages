# Power Outages

Power Outages watches the electricity supply to your home in Home Assistant. It records outages, calculates supply availability and statistics, estimates how long a home battery can carry the house from the current load and can send notifications about outages, restores and falling battery SOC.

![Power Outages 3.2.0 average history dialog in the Halcyon theme](docs/images/power-outages-3.2.0-average-dialog.png)

*The Power Outages card with the [Halcyon](https://github.com/M1ck0/halcyon) theme (Halcyon Modern Dark) and synthetic demo data. Halcyon is optional.*

**Polski:** [README.pl.md](README.pl.md)

## What you get

- Works with sensors you already have in Home Assistant — no new hardware, vendor integration, device profiles or cloud service.
- Detects confirmed mains-power loss and return from one binary sensor while ignoring `unknown` and `unavailable` as outage evidence.
- Keeps an archive of outages with start, stop, duration and status, and calculates uptime, downtime, counts, total time and average outage duration for today, this month, this year and all time.
- Shows the current power source, outage status and a **Battery backup time** (`Czas podtrzymania`) tile with `HH:MM:SS` and collapsible, two-column parameters: capacity, SOC and house load on the left, available energy and SOC range on the right. The clock counts down locally once per second without rebuilding the card or refetching runtime data.
- Shows the recent-outage history as one unified panel with the shared round tile header, collapsible header and persistent expanded/collapsed state per card instance; supply availability is a headed tile with a 50:50 ring-chart/legend split, today/month/year rings from inner to outer in one accent colour with three intensities, merged localized captions and bidirectional hover/keyboard highlighting; outage statistics are three equal independent tiles in a 2 + 1 grid with a rolling-average chart.
- Supports an existing runtime sensor for compatibility as well as the simple manual/entity model: battery capacity (entity in `Wh`/`kWh` or manual value), live battery SOC entity, live house load entity (W/kW), minimum SOC and maximum SOC (each from an entity or a manual value).
- Sends configurable outage and power-restored notifications and persistent SOC-threshold notifications while the house is actually running from storage.
- Extends the existing 23 integration entities, services, archive format and notification target without replacing them.
- Leaves devices alone: it only reads the sensors you choose and calls your existing notification service when configured.

## Installation

### Requirements

- Home Assistant **2026.10.0** or newer. Installation through the Home Assistant Marketplace requires newer Home Assistant versions as required by that store.
- A binary sensor showing whether mains power is present (`on` = present, `off` = outage). A power or energy sensor is not suitable as the grid sensor.
- Optional: a binary sensor showing when the house is running from backup power or a battery.
- Optional: a notification service such as `notify.mobile_app_my_phone`.
- Optional for battery backup time: an existing runtime sensor, or live house load power in `W`/`kW`, live battery SOC in `%`, a battery capacity value in `Wh`/`kWh` (entity or manual) and minimum/maximum SOC (entity or manual). Configure these in the Lovelace card editor; entity selectors are searchable and every proposed value can be changed. See [Battery backup time](#battery-backup-time).

### HACS or Home Assistant Marketplace

1. Open **HACS → Integrations**, search for **Power Outages** (or add `https://github.com/marcpst/ha-power-outages` as a custom repository of type *Integration*).
2. Install version **3.2.0**.
3. Restart Home Assistant when prompted.

### Manual installation

Copy the `custom_components/power_outages` folder into your Home Assistant `custom_components` folder and restart Home Assistant. The card is installed together with the integration.

## Configuration

1. In Home Assistant open **Settings → Devices & services → Add integration**.
2. Search for **Power Outages**.
3. Choose your mains-power binary sensor. `ON` means mains power is present; `OFF` means an outage.
4. Optionally choose a backup-power binary sensor.
5. Optionally enter an existing notification service, for example `notify.mobile_app_my_phone`. Leave it empty to disable push notifications.
6. Finish setup. The integration entities and history are ready immediately.

Battery runtime is not configured there. The integration Options Flow manages the monitored mains/backup entities and the notification target; **Battery runtime is not configured there**, and notification rules are edited in the card editor. Saving options keeps history and never requires re-adding the integration. Entity selectors are searchable. The notification service selected here is used by both legacy notifications and custom card notifications; custom rules are mirrored to the integration by the card editor so SOC alerts work without an open browser.

## Battery backup time

The **Battery backup time** tile (`Czas podtrzymania` in Polish) estimates how long the battery can supply the house at the current load. It is an estimate, not a guarantee: load, temperature, battery ageing and inverter behaviour change the real runtime. The design is vendor-neutral: Power Outages does not recognise inverter or battery manufacturers/models, keeps no device profile database and does not guess capacity or reserve values.

Runtime parameters are edited in the Lovelace visual editor under **Battery backup time** (`Czas podtrzymania`) and saved per card in YAML under `runtime:`. The integration performs validation and calculation in the `power_outages/runtime_calculate` WebSocket operation; the card only sends the six settings and displays the structured result.

Six parameters are available in the editor:

- **Mains power state** (`grid_entity`): binary sensor that decides whether the home is powered from the grid. It drives the existing outage detection and confirmation state machine; `unknown`/`unavailable` never start an outage.
- **Battery capacity** (`capacity_source: manual` with `capacity_value` and `capacity_unit` `kWh`/`Wh`, or `capacity_source: entity` with `capacity_entity`): total usable battery capacity, always greater than zero. The unit is shown beside the value, not typed into it. Capacity is never derived from voltage, current, SOC, energy counters or module counts.
- **Current battery SOC** (`soc_entity`, mandatory live Home Assistant entity in `%`, 0–100): no manual SOC substitute exists.
- **Minimum SOC** (`min_soc_source: manual` with `min_soc`, default 10 %, or `min_soc_source: entity` with `min_soc_entity`): reserve below which no further energy is assumed to be available.
- **Maximum SOC** (`max_soc_source: manual` with `max_soc`, default 100 %, or `max_soc_source: entity` with `max_soc_entity`): charging limit. Leave at 100 % when there is no limit; it caps SOC from above and is not subtracted twice.
- **Current house load** (`load_entity`, mandatory live Home Assistant entity in `W`/`kW`): instantaneous power drawn by the house. Cumulative energy in `kWh`, daily import energy, grid import (which also covers battery charging) and single-phase values are not silently substituted; choose the combined house-load power entity explicitly. An energy/`total_increasing` entity is rejected even if its unit is mislabelled.

There is no efficiency parameter in the simplified model: no manual/default 95 % factor and no efficiency entity.

Formula used by the backend:

`effective_soc = min(current_soc, max_soc)`; `available_soc = max(0, effective_soc - min_soc)`; `available_energy_kwh = capacity_kwh * available_soc / 100`; `runtime_hours = available_energy_kwh / load_kw`.

The result is presented as `HH:MM:SS`. Example: 16 kWh capacity, 80 % SOC, 10 % minimum SOC, 100 % maximum SOC and 2 kW load give 11.2 kWh available energy and **05:36:00**. On grid the tile stays on the standard card surface and shows a hypothetical hold-up time at the current load without an extra tag; during a confirmed outage it switches to the existing Halcyon highlight and shows the estimated remaining time. The PowerWalker-style time area keeps the clock unchanged in size, with auto top and bottom margins. Below it, a subtle horizontal theme-token separator carries a centered chevron button that expands or collapses the additional parameters: capacity, SOC and current load in the left column, available energy and min–max SOC range in the right column. The parameters stay in two columns at 390 px and wider (stacking only below 340 px card width); collapse state is local to the card instance and is not stored in configuration.

Validation and states: negative, non-numeric, unknown or unavailable values, wrong units, energy counters as load, SOC outside 0–100 %, capacity ≤ 0, minimum SOC ≥ maximum SOC, SOC below minimum and inputs older than 5 minutes never produce a time. The tile shows **— / Brak danych** (`No data`) for missing, unavailable, stale, invalid or incomplete data, **— / Brak obciążenia** (`No load`) for zero load (never an infinite time), and `HH:MM:SS` only for a valid estimate. The expandable parameter grid shows capacity, SOC, load, available energy and min–max SOC range with explicit units; when a legacy runtime sensor exposes compatible attributes they are mapped into the same grid. The standalone **Estimate** tag was removed in 3.1.0.

The tile is rendered when runtime data is available or waiting; cards configured with the legacy disabled form `runtime: {mode: disabled}` (or `{disabled: true}`) do not render it, show no placeholder and perform no runtime WebSocket calculation. Cards with no `runtime` section continue to use the legacy integration runtime sensor `sensor.power_outages_battery_runtime`. Legacy YAML `runtime: {mode: sensor, runtime_entity: ...}` remains accepted for old dashboards; old profile/calculation/efficiency fields have no equivalent and are not copied into the new simple model.

## Add the card to your dashboard

1. Open your dashboard and choose **Edit** (pencil icon).
2. Choose **Add card**, search for **Power Outages** and select it.
3. In the visual editor set the optional title, language, history row limit, history visibility and compact layout.
4. In **Battery backup time** choose the measured entities and storage values. The form is ordered **Karta Power Outages → Battery backup time → Dane pomiarowe → Magazyn energii → Powiadomienia → Widoczność i kolejność**. Every field has one visible label and one short description. Entity pickers are native searchable `ha-entity-picker` components when Home Assistant provides them; a select fallback is used elsewhere.
5. Adjust **Powiadomienia** rules if needed and save the dashboard. Changes are reflected immediately in the card configuration; runtime and notification settings are also saved to the integration through an admin WebSocket call so alerts run autonomously.

Advanced users can add the same model in YAML:

```yaml
type: custom:power-outages-card
title: Power outages
language: auto        # auto | en | pl
show_history: true
history_limit: 5      # 1–25 rows
compact: false
grid_entity: binary_sensor.mains_power
layout:
  order: [power_source, outage_status, battery_runtime, history, availability, statistics]
  hidden: []             # e.g. [availability] to hide a section
runtime:
  capacity_source: manual   # manual | entity
  capacity_value: 16        # total usable capacity, > 0
  capacity_unit: kWh        # kWh | Wh
  soc_entity: sensor.battery_soc
  min_soc_source: manual    # manual | entity
  min_soc: 10               # default 10 %
  max_soc_source: manual    # manual | entity
  max_soc: 100              # default 100 %
  load_entity: sensor.house_load_power
# Entity capacity example: capacity_source: entity + capacity_entity: sensor.battery_capacity_kwh
# Entity limits example: min_soc_source: entity + min_soc_entity: number.min_soc
# Legacy sensor compatibility: runtime: {mode: sensor, runtime_entity: sensor.power_outages_battery_runtime}
# Legacy hidden tile: runtime: {mode: disabled}
```

## Appearance

Halcyon is the primary design system: the card and visual editor use one token layer with real Halcyon tokens first, standard Home Assistant tokens second and safe local fallbacks last. There is no Halcyon-only copy of the UI and no JavaScript theme detection. Halcyon is optional; under standard Home Assistant light or dark themes every component remains readable and functional.

The card preserves the PowerWalker-style header: an editable left-aligned title, a grid-operation pill with a green dot directly below it and Halcyon spacing between the header and the next section. All main tiles — the **Power source** / **Outage status** pair, **Battery backup time**, **Recent outages**, **Availability** and the three statistics tiles — share one `--po-gap` Halcyon spacing token, so adjacent gaps stay equal on every width. The **Power source** and **Outage status** tiles keep the exact PowerWalker metric-tile geometry: a 40 px circular icon well with the label to its right, an 8 px scaled gap, 10/12 px scaled padding and 84 px minimum height, with the value aligned to the icon well. The full-width **Battery backup time** tile keeps the standard surface on grid and highlights only during a confirmed outage; its local `HH:MM:SS` countdown, horizontal separator, centered disclosure button and two-column parameter grid are unchanged. **Recent outages** is one unified-surface panel whose header reuses exactly the shared `.po-tile-head`, 40 px `.po-icon-well`, 18 px `mdi:history` icon and `.po-tile-name` typography with the same muted ink, 10 px scaled gap and 10/12 px scaled padding as every other tile. Its whole header toggles the section with a chevron pointing up when expanded and smoothly rotating down when collapsed, `aria-expanded`, keyboard operation, visible focus and reduced-motion support, without refetching history or losing rendered rows. Expanded/collapsed state is stored per card in browser `localStorage` (`power-outages-card.ui.v1.<instance_id>.history`) and survives refresh and view switches; clearing browser storage returns it to expanded. **Supply availability** keeps its 50:50 chart/legend split, inset `--po-line-soft` divider, ring radii/order (today inner, month middle, year outer) and merged captions such as `Dzisiaj (0 awarii)`, `Styczeń (2 awarie)`, `2027 (6 awarii)`. The body uses symmetric Halcyon panel spacing `var(--po-panel-pad-block) var(--po-panel-pad-inline)` without the former halved bottom token. All three ring arcs use the exact same `--po-ring-color` accent (`--halcyon-accent` → `--primary-color` → `--accent-color` → local fallback) and one shared accent tint for their tracks; there is no per-period intensity ladder. Hovering a ring or legend row, or keyboard-focusing a legend row, highlights the matching ring with `--po-ring-highlight` (a lighter tint of that same accent), mutes the other rings to 55% opacity and brightens the matching legend value/caption; the decorative SVG stays `aria-hidden`. **Outage statistics** are three equal independent `.po-stat` tiles with their own `--po-surface-tile` background, radius, shadow, shared padding and tile header (`mdi:calendar-clock`, `mdi:timer-outline`, `mdi:counter`). The explicit two-column grid places **Last / Ostatnio** and **Average / Średnio** side by side; **Total / Łącznie** is one equal tile left-aligned in the second row with an empty second cell and never spans both columns. **Last** shows the prominent date, the actual start and end clocks on one line separated by `·` (`HH:MM:SS · HH:MM:SS`, from the stored event end), and the duration below; an active outage shows `start · Trwa / Ongoing` with no fictitious end time, and an empty archive keeps its dash state. **Average** is a native `<button>` (visually identical to the other statistics tiles) that opens a native `<dialog>` history view with a rolling-average chart: a compact current value in `HH:MM:SS` over a `100×40` SVG with a 2 px rounded accent line and 18% accent area, clipped to the tile surface and rounded corners like the PowerWalker UPS temperature tile. The dialog shows the current average, count of included completed outages, a detailed chart with grid, point markers and real value/time axes, and a chronological point list with each rolling average and window sample count. Each point is a completed outage; its value is the mean of the last at most five completed outages in chronological order. The active outage and missing/invalid events are ignored; empty or single-point history shows an honest limited-data state without fabricated points, and the integration average sensor is unchanged. The dialog closes by close button or Escape, traps Tab focus and restores focus to the Average tile; no history is refetched. All existing values, periods, rows, labels, notifications, editor functions and contracts remain intact.

The visual editor is one consistent Halcyon/HA form system: grouped fieldsets with block legends that cannot overlap, single labels over native pickers, adjacent units, inline validation errors, primary/danger buttons and responsive single-column layout on phones. Screenshots use synthetic data in Halcyon dark/light, Home Assistant default dark/light, desktop/mobile editor and notification configurations.

**Visibility and order.** The editor section **Visibility and order** (`Widoczność i kolejność`) lists six configurable elements: power source, outage status, battery backup time, recent outages, supply availability and outage statistics. Each row has a visibility checkbox and a numeric position selector — there is no drag-and-drop and no multi-level layout. The setting is stored per card in YAML as `layout: {order: [...], hidden: [...]}` and is independent between cards. Moving an element shifts the other positions predictably without duplicates; a hidden element keeps its saved position and returns to it when shown again if no other element took that slot. Existing configurations without `layout` keep the previous layout and visibility, and legacy `show_history: false` maps to hiding the history element.

**Integration icon.** The original app-style brand icon is shipped locally for Home Assistant 2026.3+ (`brand/icon.png` 256×256 and `brand/icon@2x.png` 512×512). The vector source is [docs/branding/power-outages-icon.svg](docs/branding/power-outages-icon.svg), the master is [docs/branding/power-outages-icon-1024.png](docs/branding/power-outages-icon-1024.png), and a light/dark preview is [docs/images/power-outages-icon-preview.png](docs/images/power-outages-icon-preview.png). The Marketplace path `brands.home-assistant.io/marketplace/power_outages/icon.png` is populated from GitHub releases by Home Assistant; no separate brands PR is required for supported versions.

![Power Outages card in the standard Home Assistant dark theme](docs/images/power-outages-3.2.0-ha-default-dark.png)

*The same card with the standard Home Assistant dark theme and synthetic demo data.*

## Notifications

Notifications are optional. Select the notification service in the integration options; the card editor configures the rules and mirrors them to the integration. The existing notify mechanism and legacy defaults remain compatible. If custom notification settings were never saved, legacy alerts keep working.

- **Outage notification:** sent once after a confirmed `ON → OFF` mains transition, with configurable enabled flag, title, message, icon and priority.
- **Power-restored notification:** sent once after a confirmed `OFF → ON` return when an outage was previously recorded. Startup with mains already present does not send a restore alert.
- **SOC threshold notifications:** any number of thresholds from 0 to 100 %, each with a stable ID, optional name, title, message, icon, priority and enabled flag. The list is sorted descending; duplicate thresholds are rejected in the editor. An alert fires when SOC crosses a threshold downwards during a confirmed outage while the house is actually running from storage, including when one SOC update crosses several thresholds. Each threshold fires at most once per outage cycle; handled thresholds and cycle identity are persisted across Home Assistant restarts, and a new outage starts a new cycle.

Available template variables are `{soc}`, `{threshold}`, `{duration}`, `{load}`, `{runtime}`, `{capacity}` and `{name}`. Unknown placeholders are left unchanged and never break the integration. Optional notification metadata (icon/priority) is sent when supported; if the notify service rejects the extended payload, Power Outages retries safely with title and message only. Message contents are not written to logs.

## FAQ and troubleshooting

**I cannot find Power Outages in the card list.** Restart Home Assistant after installing, refresh the browser and try again. The card can also be added with the YAML above.

**A sensor is not accepted as grid entity.** Choose an existing binary sensor with `on`/`off` states indicating mains availability. Power, voltage or energy sensors are not grid sensors.

**The runtime tile shows "Brak danych" / "No data".** Check that the SOC and load entities exist and report live numeric `%` and `W`/`kW` values, capacity is greater than zero with a valid `Wh`/`kWh` unit or manual value, minimum SOC is lower than maximum SOC, and load/SOC data is not older than 5 minutes. Use the parameter-sources panel in the editor to see the real source, current value and unit. Raw backend statuses are not shown.

**The runtime tile shows "Brak obciążenia" / "No load".** The selected house-load sensor reports zero power; there is no load to divide by, so no infinite time is shown.

**Why should I not select "Energy Import Today" as load?** Import energy is cumulative energy in `kWh`, not instantaneous power in `W`/`kW`. Grid import may also charge the battery and is not equal to total house load while solar or storage is active. Select the instantaneous house-load power entity explicitly. Power Outages does not auto-replace it with grid import or a single phase.

**How do I hide the runtime tile?** Cards migrated from older versions that use `runtime: {mode: disabled}` stay hidden and silent. In the editor, clear **Czas podtrzymania** in **Widoczność i kolejność** to hide the runtime element without disabling its backend calculation; a hidden or disabled feature renders no placeholder. Existing runtime-sensor cards remain compatible with `runtime: {mode: sensor, runtime_entity: ...}`.

**I do not receive notifications.** Confirm the notify service in integration options, that the phone is registered and allows notifications, and that the rule and threshold are enabled. SOC alerts are only sent during a confirmed outage with battery supply; they are not sent on grid, unknown/unavailable grid state or when battery use is not confirmed.

**Is battery runtime guaranteed?** No. It is an estimate based on current load and current/configured storage data, not a BMS guarantee or inverter measurement.

**Can I change the theme?** Yes. Select Halcyon or any Home Assistant theme; the card updates without reload or reconfiguration.

**Does Power Outages control my inverter, battery or BMS?** No. It only reads existing Home Assistant entities, stores history and sends notifications.

**Where is history kept?** In Home Assistant storage; it survives restarts, reloads, options changes and updates. The archive format, entity IDs and unique IDs remain unchanged in 3.0.0 through 3.2.0. The **Recent outages** expanded/collapsed preference is a per-card browser UI setting kept only in `localStorage` (key namespace `power-outages-card.ui.v1.`); it is not history data, is not written to Home Assistant, and resets to expanded if browser data is cleared or storage is unavailable.

## Updating

Update through HACS or manually, then restart Home Assistant if prompted. Version **3.2.0** is a frontend-only visual and interaction update of 3.1.5: **Availability** now has symmetric body padding and all three rings in the exact same shared `--po-ring-color` accent, with a lighter same-accent hover/focus highlight and muted peer rings; the **Average** tile is a native button opening a complete history dialog with a detailed rolling-average chart, real event timestamps, point values and window sample counts, keyboard focus trapping, focus restoration and reduced-motion support, while its preview chart is clipped to the rounded tile like the PowerWalker UPS temperature tile. Backend, outage detection, archive format, uptime/downtime definitions, statistics calculations, runtime/SOC formulas (Czas podtrzymania), the 23 entities, services, events, notifications, migrations and configuration compatibility are unchanged; no backend or production data is modified. Version **3.1.5** was a frontend-only visual refinement of 3.1.4: the **Recent outages** header uses the shared tile-head/icon-well/tile-name pattern; its chevron points up when expanded and smoothly down when collapsed with persisted state; every main tile gap uses the single `--po-gap` token; Availability gets optically balanced bottom padding and three rings in one Halcyon accent with inner-strongest intensity; **Last** uses `mdi:calendar-clock` and shows the real end time (`HH:MM:SS · HH:MM:SS`) with duration below and an explicit active state; **Average** becomes a Halcyon-style rolling-average chart over completed history (window up to five, minimum two points, `HH:MM:SS` time values, no fabricated data); and **Total** is an equal tile left-aligned in row two with an empty second cell. Backend, outage detection, archive format, uptime/downtime definitions, statistics calculations, runtime/SOC formulas (Czas podtrzymania), the 23 entities, services, events, notifications, migrations and configuration compatibility are unchanged; no backend or production data is modified. Version **3.1.4** unified the Availability header, merged captions and rebuilt statistics as independent tiles; **3.1.2** added persistent history header state, the shared history icon well, local runtime countdown and concentric availability rings; **3.1.0** rebuilt the runtime tile, unified panels and added per-card **Visibility and order** configuration. Old cards without `runtime` keep using the legacy integration runtime sensor and old `sensor`/`disabled` compatibility YAML remains accepted. See [docs/MIGRATION.md](docs/MIGRATION.md) and [docs/TECHNICAL.md](docs/TECHNICAL.md).

## Credits

- **Halcyon theme** by [M1ck0](https://github.com/M1ck0/halcyon). The Halcyon screenshot shows this separate project together with Power Outages. Halcyon is not bundled with, modified by or required for this integration. See [CREDITS.md](CREDITS.md).

## License

[MIT](LICENSE) © 2026 Marcin Pasiut
