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
- Optional for the hold-up time tile: an existing battery runtime sensor, or a home load power sensor, a battery state-of-charge sensor and the usable battery capacity. An unambiguous Deye inverter load/SOC pair is proposed automatically in the estimate steps; every suggestion can be changed. See [Battery runtime](#battery-runtime).

### HACS or Home Assistant Marketplace

1. Open **HACS → Integrations**, search for **Power Outages** (or add `https://github.com/marcpst/ha-power-outages` as a custom repository of type *Integration*).
2. Install version **2.0.1**.
3. Restart Home Assistant when prompted.

### Manual installation

Copy the `custom_components/power_outages` folder into your Home Assistant `custom_components` folder and restart Home Assistant. The card is installed together with the integration.

## Configuration

1. In Home Assistant open **Settings → Devices & services → Add integration**.
2. Search for **Power Outages**.
3. Choose your mains-power binary sensor.
4. Optionally choose a backup-power binary sensor. It can be the same kind of sensor you already use to see when the house is running from a battery.
5. Optionally enter a notification service, for example `notify.mobile_app_my_phone`. Leave it empty to disable notifications from Power Outages.
6. Choose the battery runtime mode: **existing runtime sensor**, **automatic estimate** or **disabled**. The next steps show only the fields required by that mode and are described in [Battery runtime](#battery-runtime).
7. Finish the setup. Your history and entities are ready immediately.

To change these choices later, open **Settings → Devices & services → Power Outages → Configure**. Saving keeps your existing history and does not require removing or re-adding the integration. The Options Flow leads through the same mode and section steps: mode, home load, battery storage and calculation parameters.

## Battery runtime

The **Battery runtime** tile (`Czas podtrzymania` in Polish) shows how long the home energy storage can carry the house at the current load. It is an estimate at the current load, not a guaranteed runtime: load changes, battery ageing, temperature, reserve settings and inverter behaviour can change the real hold-up time.

Choose one of three modes in **Settings → Devices & services → Power Outages → Configure** (Options Flow) or while adding the integration:

1. **Existing runtime sensor.** Select a sensor that already reports the hold-up time of the whole home (units `s`, `min`, `h` or `d`). Only the runtime sensor field is shown in this mode; load, SOC, capacity and calculation fields are hidden. The value is shown without recalculation, and the tile has no estimate tag. Choose only a whole-home runtime sensor, not a single UPS or device.
2. **Automatic estimate.** The integration calculates the hold-up time from the current home load in **W or kW**, the battery state of charge in **%**, the **usable battery capacity in kWh** that you enter yourself, and the calculation parameters:
   - **Minimum SOC / reserve (%)** — part of the battery excluded from usable energy (0–100 %, empty or `0` means no reserve; it is never inferred from inverter settings),
   - **Conversion efficiency (%)** — conversion loss applied to usable energy (`> 0` and `≤ 100 %`; empty or `100` means no conversion loss).

   The configuration is split into separate steps for the mode, home load, battery storage and calculation parameters, each field has a short explanation, and hidden fields from other modes are not required. For a Deye/Solarman inverter, the integration conservatively proposes the combined **Load Power** sensor (`sensor.deye_falownik_load_power`, W, `power`, `measurement`) and the primary **Battery** SOC sensor (`sensor.deye_falownik_battery`, %, `battery`, `measurement`) when each can be identified unambiguously. It never proposes cumulative energy, grid import, UPS output, phase power, pack-only SOC or ambiguous sensors from multiple inverters; every proposal can be overridden.
3. **Disabled.** The tile is not rendered at all, no `No data` message appears, and the integration does not subscribe to runtime inputs, schedule freshness checks or calculate estimates.

**Calculation.** `available energy [kWh] = usable capacity × (SOC − reserve) / 100 × efficiency / 100`, then `time [h] = available energy / current load [kW]`, presented as `HH:MM:SS`. Example: 16 kWh, 80 % SOC, 10 % reserve and 95 % efficiency give `16 × 70 / 100 × 0.95 = 10.64 kWh`; at 2 kW that is `5.32 h` = **05:19:12**. The estimate uses current values only and does not assume a constant future load. Capacity is never guessed: Deye Ah values, nominal voltage and its kWh `Battery Capacity` estimate (calculated only while charging/discharging) are not a reliable usable capacity, and no reliable direct available-energy entity is used.

**Deye sensors.** Use the combined instantaneous **Load Power** sensor (`sensor.deye_falownik_load_power`) for the house load. Do **not** use `Today Energy Import` or any kWh energy sensor as load: cumulative energy is not power. Do **not** assume grid import equals house load — `Grid Power` also includes battery charging — and do not use `Load UPS Power` (backup output only) or phase sensors. Use the primary battery SOC sensor (`sensor.deye_falownik_battery`) rather than single-pack sensors. Example with the synthetic values 1.504 kW load, 80 % SOC and 16 kWh usable capacity: the estimate updates automatically when load or SOC changes.

**Freshness and missing data.** Live load and SOC inputs must have been reported within the last **5 minutes**; older data is treated as stale and gives no value. Missing, unknown, unavailable, negative, out-of-range, wrongly unit-tagged or stale inputs show **—** with **No data** (`Brak danych`). Zero home load shows **No load** (`Brak obciążenia`) instead of an infinite time. The integration never invents capacity or reserve. It creates one sensor, `sensor.power_outages_battery_runtime`, with `mode`, `enabled`, `source`, `status`, `estimate` and input attributes; it does not duplicate an existing runtime sensor.

**On grid vs on battery.** While the house runs from the grid, an estimated value is a hypothetical hold-up time at the current load and is clearly marked **Estimate** (`Szacunek`), not an actual remaining runtime. While running from storage, it shows the estimated time remaining from the available energy. The existing runtime sensor is shown without the estimate tag. When the feature is disabled, the tile and its label are not rendered.

## Add the card to your dashboard

1. Open your dashboard and choose **Edit** (pencil icon).
2. Choose **Add card**, search for **Power Outages** and select it.
3. Adjust the optional settings in the visual editor: title, language, number of history rows, whether to show history and compact spacing.
4. Save the dashboard.

Advanced users can also add the card in YAML:

```yaml
type: custom:power-outages-card
title: Power outages
language: auto        # auto | en | pl
show_history: true
history_limit: 5      # 1–25 rows
compact: false
```

If you run more than one Power Outages integration, see [docs/TECHNICAL.md](docs/TECHNICAL.md) for entity overrides.

## Appearance

Halcyon is the primary look: the card uses Halcyon's own colours, surfaces, shadows, corners, spacing and typography, and follows theme changes immediately without reloading or reconfiguring the card.

The card is a single, clear stack in the style of the PowerWalker UPS card:

- **Title and status pill.** The editable title is left-aligned without an icon or subtitle. Directly below it, a pill reads **Running on grid** (`Praca z sieci`) with a green dot while the house runs from the grid; it switches to battery operation during a battery supply. Header margins, title-to-pill spacing and the gap to the next section follow the PowerWalker UPS header pattern and Halcyon spacing tokens with Home Assistant fallbacks.
- **Power source and outage tiles.** Two tiles share one row. The source tile is highlighted when the house runs from the energy storage, and the outage tile is highlighted while an outage is active; both return to the standard look afterwards. The old backup-power pill and grid-availability strip were removed because these tiles carry that information.
- **Battery runtime.** A full-width tile styled like the PowerWalker UPS runtime tile, with a large `HH:MM:SS` clock and `h / min / s` labels under the digits. It is highlighted while a value is available, shows **—** with a short message when data is missing, and is not rendered at all when the runtime feature is disabled.
- **Recent outages.** A single unified-surface panel with a history icon (no terminal prompt). The clickable header expands and collapses the section: the animated chevron points down when expanded and up when collapsed, starts expanded, supports Enter/Space and visible keyboard focus, exposes `aria-expanded`/`aria-controls`, and respects `prefers-reduced-motion`. Collapsing hides only the body and keeps all loaded data. Every event keeps its **Start** and **Stop** rows with dates left-aligned in the same column, duration in `HH:MM:SS` with `h / min / s` labels right-aligned, and status pill.
- **Supply availability.** Three tiles for today, the current month and the current year (named dynamically) with an outage summary and a colour-coded status dot. Horizontal progress bars were removed.
- **Outage statistics.** Three tiles: last outage (date and time on separate lines), average duration (`HH:MM:SS` with unit labels) and total outages with the total time underneath.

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

The integration never invents data. The load or battery sensor may be unavailable or unknown, its unit may be unsupported, the capacity may be missing, a value may be out of range, or the load/SOC report may be older than 5 minutes (stale). Open **Configure** and check the selected entities and values. If the tile is not shown at all, the runtime mode is **Disabled** — enable an existing sensor or the automatic estimate in **Configure**.

**The runtime tile shows "No load".**

The home load sensor reports zero watts, so there is no current draw to divide by. The tile shows **—** instead of an infinite time.

**Which Deye sensors should I choose for the estimate?**

Use `sensor.deye_falownik_load_power` for the home load (combined W power of all phases, `measurement`) and `sensor.deye_falownik_battery` for SOC (%, `battery`, `measurement`). Do not use `today_energy_import` or other kWh energy sensors as load, grid import (it also covers battery charging), `load_ups_power` (backup output only) or single-pack sensors such as `battery_1`. Enter the usable battery capacity in kWh yourself. When Open **Configure → Automatic estimate**, unambiguous Deye load/SOC sensors are proposed automatically; you can change every field.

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

Update Power Outages through HACS or the Home Assistant Marketplace, or replace the integration folder for a manual installation. Restart Home Assistant if prompted. Existing history, settings and unique identifiers are preserved across updates. Existing configurations are migrated automatically to 2.0.1: an entry with a runtime sensor keeps using it, an entry with estimate inputs keeps estimating, and an entry without runtime configuration becomes **Disabled** (tile hidden). You can change the mode at any time in **Configure** without removing the integration.

## Credits

- **Halcyon theme** by [M1ck0](https://github.com/M1ck0/halcyon). The Halcyon screenshot above shows this separate project together with Power Outages. Halcyon is not bundled with, modified by or required for this integration. See [CREDITS.md](CREDITS.md) for attribution details.

## License

[MIT](LICENSE) © 2026 Marcin Pasiut
