# Power Outages

Power Outages watches the electricity supply to your home in Home Assistant. It keeps a history of outages, shows how reliable your supply is over time, estimates how long your home energy storage can still carry the house and can send a notification to your phone.

![Power Outages card in the Halcyon theme](docs/images/power-outages-halcyon.png)

*The Power Outages card with the [Halcyon](https://github.com/M1ck0/halcyon) theme (Halcyon Modern Dark). The screenshot uses synthetic demo data. Halcyon is optional.*

**Polski:** [README.pl.md](README.pl.md)

## What you get

- Works with sensors you already have in Home Assistant — no new hardware or extra sensors.
- Keeps a history of outages, including their start, end and duration.
- Shows the current power source and whether an outage is active, with highlighted tiles when the house runs from storage or during an outage.
- Shows a **Battery runtime** tile with the estimated hold-up time at the current load — taken from an existing runtime sensor, calculated by the integration from live home load, battery SOC and a source-driven storage capacity (recognised device profile, capacity entity, BMS-style calculation or manual kWh), or hidden completely when the feature is disabled.
- Shows outage counts, total and average outage time, and supply availability for today, this month and this year.
- Adds a ready-made **Power Outages** card to your dashboard.
- Can send push notifications when power is lost, restored or briefly interrupted, and when power has returned during a Home Assistant restart.
- Leaves your devices alone: it only reads the sensors you choose and, if you enable notifications, calls your existing notification service.

## Installation

### Requirements

- Home Assistant **2026.10.0** or newer. Installation through the Home Assistant Marketplace requires Home Assistant **2026.12** or newer.
- A binary sensor that shows whether mains power is present (`on` = power present, `off` = outage). A power or energy sensor in watts or kWh is not suitable.
- Optional: a binary sensor that shows when your home is running from backup power or a battery.
- Optional: a notification service for your phone, for example `notify.mobile_app_my_phone`.
- Optional for the hold-up time tile: an existing battery runtime sensor, or a home load power sensor, a battery SOC source and a capacity source (built-in storage profile, capacity entity, calculation from BMS data or manual kWh). Configure runtime per card in the Lovelace card editor; when unambiguous Deye inverter load/SOC entities exist they are proposed as initial values and every option can be changed. See [Battery runtime](#battery-backup-time).

### HACS or Home Assistant Marketplace

1. Open **HACS → Integrations**, search for **Power Outages** (or add `https://github.com/marcpst/ha-power-outages` as a custom repository of type *Integration*).
2. Install version **2.2.1**.
3. Restart Home Assistant when prompted.

### Manual installation

Copy the `custom_components/power_outages` folder into your Home Assistant `custom_components` folder and restart Home Assistant. The card is installed together with the integration.

## Configuration

1. In Home Assistant open **Settings → Devices & services → Add integration**.
2. Search for **Power Outages**.
3. Choose your mains-power binary sensor.
4. Optionally choose a backup-power binary sensor. It can be the same kind of sensor you already use to see when the house is running from a battery.
5. Optionally enter a notification service, for example `notify.mobile_app_my_phone`. Leave it empty to disable notifications from Power Outages.
6. Finish the setup. Your history and entities are ready immediately.

The integration Options Flow only manages the monitored mains/backup entities and notification target. **Battery runtime is not configured there**: each Lovelace card has its own runtime settings in the card editor (see [Battery runtime](#battery-backup-time)). To change the integration entities later, open **Settings → Devices & services → Power Outages → Configure**. Saving keeps your existing history and does not require removing or re-adding the integration.

## Battery backup time

The **Battery runtime** tile (`Czas podtrzymania` in Polish) shows how long the home energy storage can carry the house at the current load. It is an estimate at the current load, not a guaranteed runtime: load changes, battery ageing, temperature, reserve settings and inverter behaviour can change the real hold-up time.

Runtime configuration belongs to **each card instance** and is edited in the Lovelace visual editor in the **Battery backup time** (`Czas zasilania z magazynu`) section, or in YAML under `runtime:`. The same data model is used by both. Changing one card's runtime mode, sources, profile or values never changes another card. The integration performs all recognition, validation and calculation in its dedicated `power_outages/runtime_calculate` WebSocket operation: the card sends only the settings of that instance; the backend reads the current states and returns a structured result with the resolved parameter sources. No JavaScript calculator is used, no global runtime sensor is created per card and the integration does not modify dashboards.

**Three operating modes.** All three are available in the card editor; switching modes hides irrelevant fields without discarding your other settings:

1. **Existing runtime sensor** (`mode: sensor`). Select an existing entity that reports the hold-up time of the whole home (units `s`, `min`, `h` or `d`, for example `sensor.power_outages_battery_runtime`). Only the runtime sensor field is shown. Its value is displayed without recalculation and without an estimate tag. Unavailable, invalid or stale values show no data.
2. **Automatic calculation** (`mode: calculated`). The editor is divided into **Measurements** (`Dane pomiarowe`), **Energy storage** (`Magazyn energii`) and **Advanced parameters** (`Parametry zaawansowane`). Every field has a short explanation and every parameter has an explicit source:
   - **Home load** (`load_entity`) — an instantaneous power entity in `W` or `kW` with `device_class: power`. Cumulative energy (`kWh`), grid import (`grid_power` also covers battery charging), battery power, UPS-backup output and phase-only sensors are not accepted as equivalents; the backend rejects energy counters even if the unit is misconfigured. A matching power entity selected explicitly is accepted only when it really represents the house load.
   - **Current SOC** — `soc_source: entity` with a searchable SOC entity selector (preferred; `%`, `0–100`, live updates), or `soc_source: manual` with a static `soc_value` (`0–100 %`). Manual SOC is clearly labelled as a static fallback, not a BMS reading, and is not updated while the battery discharges.
   - **Capacity source** (`capacity_source`) — one of:
     - `auto` — automatic device-profile recognition. The integration inspects the Home Assistant Device Registry, Entity Registry, BMS entities and their attributes for an explicit battery model and matches it with its own profile database. A recognised inverter model **never** implies a battery model. A profile can also be selected explicitly with `profile: deye_se_f16_c_lv`; the editor shows the recognised manufacturer, model, nominal energy, usable energy, catalog capacity, capacity used in calculation, number of modules and source. The number of modules is taken from BMS data if available, otherwise from the profile default of one complete module or from your explicit `modules` value; it is never counted twice.
     - `entity` — a direct capacity entity in `kWh` or `Wh` (`capacity_entity`). SOC, voltage, current, power and cumulative energy counters are rejected; the entity value is used without a module multiplier.
     - `calculated` — capacity calculated from several BMS values (`capacity_calculation: voltage_ah` or `modules_x_energy`). `modules_x_energy` multiplies the number of identical modules by the energy of one module (`module_energy_entity` or `module_energy_kwh`); `voltage_ah` multiplies nominal voltage by capacity in Ah (`nominal_voltage_entity`/`nominal_voltage_v` and `capacity_ah_entity`/`capacity_ah`). The Ah scope defaults to the whole battery bank (`capacity_ah_scope: bank`): a total BMS capacity is never multiplied by modules again. With `capacity_ah_scope: module`, the module count and topology (`parallel` or `series`) are applied correctly. Only a nominal-voltage entity is accepted; an instantaneous BMS voltage sensor is rejected. Conflicting entity/manual values are rejected rather than guessed.
     - `manual` — fallback `capacity_kwh` (`> 0`, `≤ 1000 kWh`) for installations without recognisable profile or suitable entities.
   - **Advanced parameters** are collapsed for defaults and need no confirmation: minimum SOC / reserve defaults to **10 %** (`min_soc_source: default`, or `manual` with `min_soc`, or `entity` with `min_soc_entity`), and efficiency defaults to **95 %** (`efficiency_source: default`, or `manual` with `efficiency`, or `entity` with `efficiency_entity`). The 95 % value is an assumption for estimation, **not** an inverter measurement. An efficiency entity is optional and is never synthesised; Deye's charge-efficiency setting is not treated as round-trip efficiency or proposed automatically.
3. **Disabled** (`mode: disabled`). The runtime tile and its label are not rendered, no `No data` message is shown, and the card makes no backend runtime calls, subscriptions or calculations. Selecting **Disabled** hides all other runtime fields; hidden values are kept only so switching back restores them.

**Parameter sources and transparency.** The backend response identifies the source of every parameter — device profile (`Profil urządzenia`), Home Assistant entity (`Encja Home Assistant`), BMS-data calculation (`Obliczenie na podstawie danych BMS`), manual value (`Wartość ręczna`) or default (`Wartość domyślna`) — both in the editor preview and in diagnostic data returned to the card. Defaults are never presented as measurements; profile values are rated parameters, not live BMS readings. The tile carries non-visual `data-*` attributes and an accessible tooltip with the resolved profile/source, while keeping the existing clock appearance.

**Built-in Deye profile.** The first supported storage profile is **Deye SE-F16-C LV**: LiFePO4, nominal voltage 51.2 V, nominal capacity 314 Ah, nominal energy ≈ 16.08 kWh, catalog capacity 16 kWh. Deye documentation states a recommended depth of discharge of 90 % and 14.4 kWh system usable energy at that DoD; the runtime profile therefore reports both values separately. The calculation uses the manufacturer's **16 kWh nominal energy** and subtracts the configured minimum SOC once (default 10 %), giving exactly 14.4 kWh at 100 % SOC before efficiency; the 90 % DoD is **not** applied as a second multiplier. For multiple identical SE-F16-C LV units connected in parallel, total capacity scales with the module count; series connection of complete 51.2 V packs is rejected for this profile.

**Real Deye limitations.** The integration only uses information the inverter integration and BMS actually expose in Home Assistant. In the audited installation the inverter device is identified as `Deye` / `SG0*LP3`, the separate battery/BMS device is `Deye` with **no model**, and the BMS exposes pack SOC, 314 Ah capacity, SOH and cell data but no battery model, module count or reliable system-efficiency entity. Therefore automatic battery-profile recognition cannot identify `SE-F16-C LV` from those data; the editor reports that the model is not recognised and lets you select the `Deye SE-F16-C LV` profile, use a capacity entity/calculation or enter manual kWh. Never assume that the inverter model identifies the battery.

**Deye sensors.** Use the combined instantaneous **Load Power** sensor (`sensor.deye_falownik_load_power`, W, `power`, `measurement`) for house load and the primary battery SOC sensor (`sensor.deye_falownik_battery`, %, `battery`, `measurement`). Do **not** use `Today Energy Import` or any kWh energy sensor as load: cumulative energy is not power. Do **not** assume grid import equals house load — `Grid Power` also includes battery charging — and do not use `Load UPS Power` (backup output only) or phase sensors. The unstable kWh `Battery Capacity` estimate (calculated only while charging/discharging), instantaneous voltage/current and pack-only SOC sensors are not auto-substituted for capacity or primary SOC. A compatible Ah capacity entity (for example `sensor.deye_falownik_battery_1_capacity`, 314 Ah) can be used only through the explicit `voltage_ah` calculation together with a nominal voltage value and the correct Ah scope; it is not silently multiplied by an instantaneous voltage.

**Calculation.** The single backend algorithm in `custom_components/power_outages/runtime.py` is `available energy [Wh] = capacity [kWh] × 1000 × max(0, (SOC − minimum SOC) / 100) × efficiency / 100` and `time [s] = available energy [Wh] / current load [W] × 3600`, returned as whole seconds and presented in the card as `HH:MM:SS`. Example: 16 kWh, 80 % SOC, 10 % reserve, 95 % efficiency and 2 kW give `16 × (80 − 10) / 100 × 0.95 = 10.64 kWh`; `10.64 / 2 = 5.32 h` = **05:19:12**. The estimate uses current values only and does not assume a constant future load. No unmentioned capacity, reserve or efficiency is inferred; if a direct available-energy entity is not available (as for the audited Deye installation), the integration uses the shared formula rather than inventing one.

**Validation, freshness and missing data.** The backend validates every parameter and entity state: load must be a non-negative finite number in `W`/`kW` with `device_class: power` (energy counters and unsupported units are rejected); SOC must be `0–100 %`; capacity must be `> 0` and `≤ 1000 kWh`; module count must be an integer `1–64`; minimum SOC `0–100 %`; efficiency `> 0` and `≤ 100 %`. `unknown`, `unavailable`, `none`, non-numeric, negative, out-of-range, conflicting or wrongly unit-tagged inputs never produce a time. Unknown/ambiguous battery models report `unknown_device`/`unknown_battery_model`/`ambiguous`, missing capacity reports `missing_capacity`, and no raw backend exception is shown. Load and live SOC reports older than **5 minutes** are stale (`stale_data`); the card schedules a refresh at the freshness deadline and clears the old value. Manual SOC is static and does not expire, but stale load still invalidates the result. States shown by the tile are `HH:MM:SS` for a valid result, **— / No load** (`Brak obciążenia`) for zero load (never `Infinity` or `NaN`), **— / Not configured** (`Nie skonfigurowano`) for incomplete configuration, and **— / No data** (`Brak danych`) for unavailable, invalid, unknown-model, missing-capacity, stale or communication-error results. The original `sensor.power_outages_battery_runtime` entity is preserved for compatibility: it keeps working with the legacy settings stored from 2.0.1 and can also be selected in **Existing runtime sensor** mode.

**Backward compatibility.** Cards and YAML from 2.1.0 (manual `capacity_kwh`, `min_soc`, `efficiency` with load/SOC entities) keep working unchanged: such payloads are treated as the 2.1 compatibility schema with their original defaults when fields are omitted. Opening an older card in the 2.2 editor maps its saved manual values to explicit sources without deleting them. Cards without any `runtime` section still use the legacy integration runtime sensor, and no dashboard is modified automatically.

**On grid vs on battery.** While the house runs from the grid, an estimated value is a hypothetical hold-up time at the current load and is clearly marked **Estimate** (`Szacunek`), not an actual remaining runtime. While running from storage, it shows the estimated time remaining from the available energy. The existing runtime sensor is shown without the estimate tag.

## Add the card to your dashboard

1. Open your dashboard and choose **Edit** (pencil icon).
2. Choose **Add card**, search for **Power Outages** and select it.
3. Adjust the optional settings in the visual editor: title, language, number of history rows, whether to show history and compact spacing.
4. In the **Battery backup time** (`Czas zasilania z magazynu`) section choose the mode. In **Automatic calculation** pick the load/SOC entities and a capacity source: automatic profile, capacity entity, BMS-style calculation or manual kWh; adjust modules or advanced minimum SOC/efficiency only if needed. Entity selectors are searchable, numeric fields show units and validation, the recognised profile and parameter sources are previewed by the integration, and changes are saved immediately without a separate confirmation step. Editing the card reopens your saved values.
5. Save the dashboard.

The card is configured per instance, so you can add several cards with different runtime settings (for example different storage capacities or sensors). Advanced users can also add the card in YAML using the same configuration model as the visual editor:

```yaml
type: custom:power-outages-card
title: Power outages
language: auto        # auto | en | pl
show_history: true
history_limit: 5      # 1–25 rows
compact: false
runtime:
  mode: calculated    # calculated | sensor | disabled
  load_entity: sensor.deye_falownik_load_power
  soc_source: entity  # entity | manual (manual also needs soc_value: 80)
  soc_entity: sensor.deye_falownik_battery
  capacity_source: auto  # auto | entity | calculated | manual
  profile: deye_se_f16_c_lv  # optional explicit profile; omit to let the integration recognise the battery
  min_soc_source: default  # default (10 %) | manual | entity
  efficiency_source: default  # default (95 %) | manual | entity
# Fallback examples:
# capacity_source: manual, capacity_kwh: 16, min_soc: 10, efficiency: 95
# capacity_source: entity, capacity_entity: sensor.battery_capacity_kwh
# capacity_source: calculated, capacity_calculation: voltage_ah, capacity_ah_entity: sensor.battery_capacity_ah, nominal_voltage_v: 51.2, capacity_ah_scope: bank, modules: 1
# Existing sensor mode: runtime: {mode: sensor, runtime_entity: sensor.power_outages_battery_runtime}
# Disabled mode:         runtime: {mode: disabled}
```

If you run more than one Power Outages integration or want to override another entity, see [docs/TECHNICAL.md](docs/TECHNICAL.md).

## Appearance

Halcyon is the primary look: the card uses Halcyon's own colours, surfaces, shadows, corners, spacing and typography, and follows theme changes immediately without reloading or reconfiguring the card.

The card is a single, clear stack in the style of the PowerWalker UPS card:

- **Title and status pill.** The editable title is left-aligned without an icon or subtitle. Directly below it, a pill reads **Running on grid** (`Praca z sieci`) with a green dot while the house runs from the grid; it switches to battery operation during a battery supply. Header margins, title-to-pill spacing and the gap to the next section follow the PowerWalker UPS header pattern and Halcyon spacing tokens with Home Assistant fallbacks.
- **Power source and outage tiles.** Two tiles share one row. The source tile is highlighted when the house runs from the energy storage, and the outage tile is highlighted while an outage is active; both return to the standard look afterwards. The old backup-power pill and grid-availability strip were removed because these tiles carry that information.
- **Battery runtime.** A full-width tile styled like the PowerWalker UPS runtime tile, with a large `HH:MM:SS` clock and `h / min / s` labels under the digits. It is highlighted while a value is available, shows **—** with a short message when data is missing, and is not rendered at all when the runtime feature is disabled.
- **Recent outages.** A single unified-surface panel with a history icon (no terminal prompt). The clickable header expands and collapses the section: the animated chevron points down when expanded and up when collapsed, starts expanded, supports Enter/Space and visible keyboard focus, exposes `aria-expanded`/`aria-controls`, and respects `prefers-reduced-motion`. Collapsing hides only the body and keeps all loaded data. Every event keeps its **Start** and **Stop** rows with dates left-aligned in the same column, duration in `HH:MM:SS` with `h / min / s` labels right-aligned, and status pill.
- **Supply availability.** Three tiles for today, the current month and the current year (named dynamically) with an outage summary and a colour-coded status dot. Horizontal progress bars were removed.
- **Outage statistics.** Three tiles: last outage (date and time on separate lines), average duration (`HH:MM:SS` with unit labels) and total outages with the total time underneath.

**Integration icon.** Power Outages 2.1.0 ships a new original app-style brand icon: a glowing amber lightning bolt inside a blue protective house badge on a deep navy squircle. Home Assistant 2026.3+ automatically loads local brand assets from `custom_components/power_outages/brand/` (`icon.png` 256×256 and `icon@2x.png` 512×512), so it appears on the integration list and in Home Assistant after installation. The editable vector source is [`docs/branding/power-outages-icon.svg`](docs/branding/power-outages-icon.svg), the high-resolution master is [`docs/branding/power-outages-icon-1024.png`](docs/branding/power-outages-icon-1024.png), and a light/dark size preview is [`docs/images/power-outages-icon-preview.png`](docs/images/power-outages-icon-preview.png). The Home Assistant Marketplace icon path (`brands.home-assistant.io/marketplace/power_outages/icon.png`) is populated from the latest GitHub release by Home Assistant's sync; no separate PR to `home-assistant/brands` is required for supported Home Assistant versions. See [docs/TECHNICAL.md](docs/TECHNICAL.md) for publication details.

Halcyon is optional. Without Halcyon the card uses the standard Home Assistant theme, including its light and dark modes. Every Halcyon style has a Home Assistant fallback, so the card stays readable with any installed theme. On narrow cards the availability and statistics tiles reflow to one column and history dates stay readable without overflow.

![Power Outages card in the standard Home Assistant light theme](docs/images/power-outages-home-assistant.png)

*The same card with the standard Home Assistant light theme and synthetic demo data.*

## Notifications

Notifications are optional. Enter your phone's notification service while adding or editing the integration.

- **Power lost:** an immediate alert. On the Home Assistant Companion app it uses the critical interruption level.
- **Power restored:** sent after power has stayed back for the return-confirmation time, with the outage start, return time and time on backup power.
- **Short interruption:** sent when power returns before a short outage is recorded; it does not create a history entry.
- **Returned during a Home Assistant restart:** sent when an outage was still open and power is already back after Home Assistant starts.

Messages are sent in Polish when Home Assistant's configured language is exactly `pl`. Every other language—including English, German, French, Spanish and any unsupported language—uses English. See [docs/TECHNICAL.md](docs/TECHNICAL.md) for how the language is selected.

## FAQ and troubleshooting

**I cannot find Power Outages in the card list.**

Restart Home Assistant after installing the integration, refresh your browser and try again. You can also add the card with the YAML shown above.

**A sensor is not accepted during setup.**

Choose an existing binary sensor that is `on` or `off` and reports whether mains power is available. Sensors that report watts, volts or kWh cannot be used as the grid sensor. For the battery runtime inputs choose existing sensors with units `W`/`kW` (load, `device_class: power`), `%` (state of charge), a compatible capacity entity (`kWh`/`Wh`) or `s`/`min`/`h`/`d` (runtime).

**The card shows "No data" or "—".**

Check that the selected sensors are available in Home Assistant and report numeric values. For the runtime tile check the capacity source: select a profile or enter capacity kWh when the battery model is not recognised, and make sure entity units and `device_class` match the selected source. If your history store cannot be read, the card shows an explanation instead of invented values.

**The runtime tile shows "No data" instead of a time.**

The backend never invents data. The load or battery sensor may be unavailable or unknown, its unit or `device_class` may be unsupported, the battery model may not be recognised, the capacity may be missing, a value may be out of range, inputs may conflict, the minimum SOC may exceed the current SOC, or the load/SOC report may be older than 5 minutes (stale). Open the card editor, **Battery backup time** (`Czas zasilania z magazynu`) section, and check the selected sources, entities and parameters for that card. If the tile is not shown at all, the mode is **Disabled** — select **Existing runtime sensor** or **Automatic calculation**. For `unknown_battery_model`/`unknown_device`, select the matching storage profile from the list or provide capacity from an entity or manually; for **Not configured**, complete the required fields.

**The runtime tile shows "No load".**

The home load sensor reports zero watts, so there is no current draw to divide by. The tile shows **—** instead of an infinite time.

**Which Deye sensors should I choose for the estimate?**

Use `sensor.deye_falownik_load_power` for the home load (combined W power of all phases, `measurement`) and `sensor.deye_falownik_battery` for SOC (%, `battery`, `measurement`). Do not use `today_energy_import` or other kWh energy sensors as load, grid import (it also covers battery charging), `load_ups_power` (backup output only) or single-pack sensors such as `battery_1`. The real Deye integration exposes the inverter device as `SG0*LP3`, but the separate battery/BMS device has no model; automatic profile recognition therefore cannot select `SE-F16-C LV` from the inverter name. In the editor choose the **Deye SE-F16-C LV** profile manually, select a capacity entity, use a BMS calculation with nominal voltage and Ah, or enter capacity kWh manually. Minimum SOC defaults to 10 % and efficiency to 95 %; both are assumptions unless you supply a reliable entity.

**Is the battery runtime guaranteed?**

No. It is an estimate based on the current load and the configured or measured battery data. Load changes, battery ageing, temperature, reserve settings and inverter behaviour can change the real hold-up time.

**I do not receive notifications.**

Check that the notification service name is entered correctly, that your phone is registered with the Home Assistant Companion app and that the phone allows notifications. Make sure an old automation is not sending the same alerts at the same time.

**Can I change the theme?**

Yes. Select Halcyon or any standard Home Assistant theme. The card updates immediately; no reload or card reconfiguration is needed.

**Does Power Outages control my inverter, battery or UPS?**

No. It only reads existing sensors, stores history and, if configured, sends notifications.

**Where is my history kept?**

Automatically in Home Assistant storage. It is kept when you restart, reload or update the integration.

## Updating

Update Power Outages through HACS or the Home Assistant Marketplace, or replace the integration folder for a manual installation. Restart Home Assistant if prompted. Existing history, settings, entity IDs and unique identifiers are preserved across updates; no integration re-add is needed. Version 2.2.1 is a compatibility patch for legacy runtime consumers: `sensor.power_outages_battery_runtime`, the legacy `sensor` API mode and the 2.1 calculated payload again return status `stale` for stale inputs, while the source-based 2.2 model keeps returning `stale_data`. It also keeps the 2.1.0 config-entry migration (legacy runtime settings remain in `entry.data`, the existing `sensor.power_outages_battery_runtime` and old cards without a `runtime` section continue working, and Options Flow still manages only the grid/backup entities and notification target). Existing dashboards are not modified automatically. Older per-card runtime YAML keeps working; open the card editor to use the new source-driven **Battery backup time** (`Czas zasilania z magazynu`) section. Cards left untouched keep their existing configuration.

## Credits

- **Halcyon theme** by [M1ck0](https://github.com/M1ck0/halcyon). The Halcyon screenshot above shows this separate project together with Power Outages. Halcyon is not bundled with, modified by or required for this integration. See [CREDITS.md](CREDITS.md) for attribution details.

## License

[MIT](LICENSE) © 2026 Marcin Pasiut
