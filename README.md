# Power Outages

Power Outages watches the electricity supply to your home in Home Assistant. It keeps a history of outages, shows how reliable your supply is over time, estimates how long your home energy storage can still carry the house and can send a notification to your phone.

![Power Outages card in the Halcyon theme](docs/images/power-outages-halcyon.png)

*The Power Outages card with the [Halcyon](https://github.com/M1ck0/halcyon) theme (Halcyon Modern Dark). The screenshot uses synthetic demo data. Halcyon is optional.*

**Polski:** [README.pl.md](README.pl.md)

## What you get

- Works with sensors you already have in Home Assistant — no new hardware or extra sensors.
- Keeps a history of outages, including their start, end and duration.
- Shows the current power source and whether an outage is active, with highlighted tiles when the house runs from storage or during an outage.
- Shows a **Battery runtime** tile with the estimated hold-up time at the current load — taken from an existing runtime sensor, calculated from live home load, battery charge and usable capacity, or hidden completely when the feature is disabled.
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
- Optional for the hold-up time tile: an existing battery runtime sensor, or a home load power sensor, a battery state-of-charge sensor and the usable battery capacity. Configure runtime per card in the Lovelace card editor; when unambiguous Deye inverter load/SOC entities exist they are proposed as initial values and every proposal can be changed. See [Battery runtime](#battery-runtime).

### HACS or Home Assistant Marketplace

1. Open **HACS → Integrations**, search for **Power Outages** (or add `https://github.com/marcpst/ha-power-outages` as a custom repository of type *Integration*).
2. Install version **2.1.0**.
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

The integration Options Flow only manages the monitored mains/backup entities and notification target. **Battery runtime is not configured there**: each Lovelace card has its own runtime settings in the card editor (see [Battery runtime](#battery-runtime)). To change the integration entities later, open **Settings → Devices & services → Power Outages → Configure**. Saving keeps your existing history and does not require removing or re-adding the integration.

## Battery runtime

The **Battery runtime** tile (`Czas podtrzymania` in Polish) shows how long the home energy storage can carry the house at the current load. It is an estimate at the current load, not a guaranteed runtime: load changes, battery ageing, temperature, reserve settings and inverter behaviour can change the real hold-up time.

Runtime configuration belongs to **each card instance** and is edited in the Lovelace visual editor in the **Backup runtime** (`Czas podtrzymania`) section, or in YAML under `runtime:`. The same data model is used by both. Changing one card's runtime mode, entities, capacity or calculation parameters never changes another card. The integration performs the calculation in its dedicated `power_outages/runtime_calculate` WebSocket operation: the card sends only the settings of that instance; the backend reads the current states, validates the values and returns a structured result. No JavaScript calculator is used and no global sensor or config entry is created per card.

**Three modes.** All three are available in the card editor; switching modes hides irrelevant fields without discarding your other settings:

1. **Existing runtime sensor** (`mode: sensor`). Select an existing entity that reports the hold-up time of the whole home (units `s`, `min`, `h` or `d`, for example `sensor.power_outages_battery_runtime`). Only the runtime sensor field is shown. Its value is displayed without recalculation and without an estimate tag. Unavailable, invalid or stale values show no data.
2. **Automatic calculation** (`mode: calculated`). All five fields appear together on the same editor screen — there is no extra mode-confirmation step:
   - **Home load sensor** — instantaneous active power in **W or kW** (`device_class: power` recommended). A numerical value in `kW` is converted to `W` by the backend. Energy counters in `kWh`/`Wh`, cumulative energy and grid import are never used as house load.
   - **Battery SOC sensor** — state of charge in **%**, value `0–100`.
   - **Usable battery capacity (kWh)** — greater than `0` and at most `1000` kWh; this is the usable capacity you enter yourself.
   - **Minimum SOC / reserve (%)** — `0–100 %`; it cannot exceed the current SOC. If the current SOC is below the reserve, no runtime is shown.
   - **Conversion efficiency (%)** — greater than `0` and at most `100 %`.

   Each field has a short explanation. Entity pickers use Home Assistant's searchable entity selector and list available entities; numeric controls have min/max/step constraints and readable units. For a Deye/Solarman installation the editor proposes the combined **Load Power** sensor (`sensor.deye_falownik_load_power`, W, `power`, `measurement`) and the primary **Battery** SOC sensor (`sensor.deye_falownik_battery`, %, `battery`, `measurement`), plus initial numeric proposals **16 kWh**, **10 %** and **95 %**, but only when those preferred entities exist. The proposals are initial values, never hard-coded runtime settings or fallbacks; every field can be changed and other entities can be selected. On other installations the entity fields remain empty so you can pick your own sensors.
3. **Disabled** (`mode: disabled`). The runtime tile and its label are not rendered, no `No data` message is shown, and the card makes no backend runtime calls or calculations. Selecting **Disabled** hides all other runtime fields.

The same three modes are available in YAML (one example with all calculated fields is shown under [Add the card to your dashboard](#add-the-card-to-your-dashboard)). Partial or unknown runtime keys are rejected or reported as not configured; no unmentioned capacity, reserve or efficiency is inferred.

**Calculation.** The single backend algorithm in `custom_components/power_outages/runtime.py` is `available energy [kWh] = usable capacity × (SOC − reserve) / 100 × efficiency / 100` and `time [h] = available energy / current load [kW]`, returned as whole seconds and presented in the card as `HH:MM:SS`. Example: 16 kWh, 80 % SOC, 10 % reserve, 95 % efficiency and 2 kW give `16 × (80 − 10) / 100 × 0.95 = 10.64 kWh`; `10.64 / 2 = 5.32 h` = **05:19:12**. The estimate uses current values only and does not assume a constant future load. Capacity is never guessed: Deye Ah values, nominal voltage and its kWh `Battery Capacity` estimate (calculated only while charging/discharging) are not a reliable usable capacity and no reliable direct available-energy entity is used.

**Deye sensors.** Use the combined instantaneous **Load Power** sensor (`sensor.deye_falownik_load_power`) for house load. Do **not** use `Today Energy Import` or any kWh energy sensor as load: cumulative energy is not power. Do **not** assume grid import equals house load — `Grid Power` also includes battery charging — and do not use `Load UPS Power` (backup output only) or phase sensors. Use the primary battery SOC sensor (`sensor.deye_falownik_battery`) rather than single-pack sensors.

**Validation, freshness and missing data.** The backend validates every parameter and entity state: load must be a non-negative finite number in `W`/`kW` (energy counters and unsupported units are rejected); SOC must be `0–100 %`; capacity must be `> 0` and `≤ 1000 kWh`; minimum SOC `0–100 %`; efficiency `> 0` and `≤ 100 %`. `unknown`, `unavailable`, `none`, non-numeric, negative, out-of-range or wrongly unit-tagged inputs never produce a time. Load and SOC reports older than **5 minutes** are stale; the card schedules a refresh at the freshness deadline and clears the old value. States shown by the tile are `HH:MM:SS` for a valid result, **— / No load** (`Brak obciążenia`) for zero load (never `Infinity` or `NaN`), **— / Not configured** (`Nie skonfigurowano`) for incomplete configuration, and **— / No data** (`Brak danych`) for unavailable, invalid, stale or communication-error results. No raw backend exception is displayed. The original `sensor.power_outages_battery_runtime` entity is preserved for compatibility: it keeps working with the legacy settings stored from 2.0.1 and can also be selected in **Existing runtime sensor** mode.

**On grid vs on battery.** While the house runs from the grid, an estimated value is a hypothetical hold-up time at the current load and is clearly marked **Estimate** (`Szacunek`), not an actual remaining runtime. While running from storage, it shows the estimated time remaining from the available energy. The existing runtime sensor is shown without the estimate tag.

## Add the card to your dashboard

1. Open your dashboard and choose **Edit** (pencil icon).
2. Choose **Add card**, search for **Power Outages** and select it.
3. Adjust the optional settings in the visual editor: title, language, number of history rows, whether to show history and compact spacing.
4. In the **Backup runtime** (`Czas podtrzymania`) section choose the runtime mode and fill the fields you need. For automatic calculation all five fields appear on the same screen; entity selectors are searchable, numeric fields show units and validation, and changes are saved immediately without a separate confirmation step. Editing the card reopens your saved values.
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
  soc_entity: sensor.deye_falownik_battery
  capacity_kwh: 16
  min_soc: 10
  efficiency: 95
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

Choose an existing binary sensor that is `on` or `off` and reports whether mains power is available. Sensors that report watts, volts or kWh cannot be used as the grid sensor. For the battery runtime inputs choose existing sensors with units `W`/`kW` (load), `%` (state of charge) or `s`/`min`/`h`/`d` (runtime).

**The card shows "No data" or "—".**

Check that the selected sensors are available in Home Assistant and report numeric values. For the runtime tile also make sure the usable battery capacity is entered when you rely on the estimate. If your history store cannot be read, the card shows an explanation instead of invented values.

**The runtime tile shows "No data" instead of a time.**

The backend never invents data. The load or battery sensor may be unavailable or unknown, its unit may be unsupported, the capacity may be missing, a value may be out of range, the minimum SOC may exceed the current SOC, or the load/SOC report may be older than 5 minutes (stale). Open the card editor, **Backup runtime** (`Czas podtrzymania`) section, and check the selected entities and parameters for that card. If the tile is not shown at all, the runtime mode for that card is **Disabled** — select **Existing runtime sensor** or **Automatic calculation** in the card editor. If the tile shows **Not configured**, fill all required automatic-calculation fields (load entity, SOC entity and usable capacity).

**The runtime tile shows "No load".**

The home load sensor reports zero watts, so there is no current draw to divide by. The tile shows **—** instead of an infinite time.

**Which Deye sensors should I choose for the estimate?**

Use `sensor.deye_falownik_load_power` for the home load (combined W power of all phases, `measurement`) and `sensor.deye_falownik_battery` for SOC (%, `battery`, `measurement`). Do not use `today_energy_import` or other kWh energy sensors as load, grid import (it also covers battery charging), `load_ups_power` (backup output only) or single-pack sensors such as `battery_1`. Enter the usable battery capacity in kWh yourself. In the card editor, **Automatic calculation** proposes those unambiguous Deye entities and initial values 16 kWh / 10 % / 95 % when the entities exist; you can change every field and select other entities.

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

Update Power Outages through HACS or the Home Assistant Marketplace, or replace the integration folder for a manual installation. Restart Home Assistant if prompted. Existing history, settings and unique identifiers are preserved across updates; no integration re-add is needed. The 2.1.0 migration keeps legacy runtime settings in the config entry so the existing `sensor.power_outages_battery_runtime` and old cards without a `runtime` section continue working, while removing runtime settings from **Configure** (Options Flow). Existing cards are not modified automatically. To use the new per-card calculation, open each card in the visual editor, choose a mode in **Backup runtime** (`Czas podtrzymania`) and save; cards left untouched keep displaying the legacy integration runtime sensor.

## Credits

- **Halcyon theme** by [M1ck0](https://github.com/M1ck0/halcyon). The Halcyon screenshot above shows this separate project together with Power Outages. Halcyon is not bundled with, modified by or required for this integration. See [CREDITS.md](CREDITS.md) for attribution details.

## License

[MIT](LICENSE) © 2026 Marcin Pasiut
