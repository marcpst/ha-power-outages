# Power Outages

Power Outages watches the electricity supply to your home in Home Assistant. It keeps a history of outages, shows how reliable your supply is over time, estimates how long your home energy storage can still carry the house and can send a notification to your phone.

![Power Outages card in the Halcyon theme](docs/images/power-outages-halcyon.png)

*The Power Outages card with the [Halcyon](https://github.com/M1ck0/halcyon) theme (Halcyon Modern Dark). The screenshot uses synthetic demo data. Halcyon is optional.*

**Polski:** [README.pl.md](README.pl.md)

## What you get

- Works with sensors you already have in Home Assistant — no new hardware or extra sensors.
- Keeps a history of outages, including their start, end and duration.
- Shows the current power source and whether an outage is active, with highlighted tiles when the house runs from storage or during an outage.
- Shows a **Battery runtime** tile with the estimated hold-up time at the current load — taken from an existing runtime sensor or calculated from battery charge, usable capacity and home load.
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
- Optional for the hold-up time tile: an existing battery runtime sensor, or a home load power sensor, a battery state-of-charge sensor and the usable battery capacity. See [Battery runtime](#battery-runtime).

### HACS or Home Assistant Marketplace

1. Open **HACS → Integrations**, search for **Power Outages** (or add `https://github.com/marcpst/ha-power-outages` as a custom repository of type *Integration*).
2. Install version **2.0.0**.
3. Restart Home Assistant when prompted.

### Manual installation

Copy the `custom_components/power_outages` folder into your Home Assistant `custom_components` folder and restart Home Assistant. The card is installed together with the integration.

## Configuration

1. In Home Assistant open **Settings → Devices & services → Add integration**.
2. Search for **Power Outages**.
3. Choose your mains-power binary sensor.
4. Optionally choose a backup-power binary sensor. It can be the same kind of sensor you already use to see when the house is running from a battery.
5. Optionally enter a notification service, for example `notify.mobile_app_my_phone`. Leave it empty to disable notifications from Power Outages.
6. Optionally fill in the battery runtime inputs described in [Battery runtime](#battery-runtime).
7. Finish the setup. Your history and entities are ready immediately.

To change these choices later, open **Settings → Devices & services → Power Outages → Configure**. Saving keeps your existing history and does not require removing or re-adding the integration.

## Battery runtime

The **Battery runtime** tile (`Czas podtrzymania` in Polish) shows how long the home energy storage can carry the house at the current load. It is an estimate of the remaining time at the current load — not a guaranteed runtime. Real hold-up time depends on load changes, battery condition, temperature, reserve settings and inverter behaviour.

The integration fills the tile in this order:

1. **Existing runtime sensor.** If you select a sensor that already reports the hold-up time of the whole home (for example a battery or inverter runtime sensor with unit `s`, `min`, `h` or `d`), the integration uses it and does not run a second estimate. Choose it only when it really describes whole-home backup runtime, not a single device or a UPS.
2. **Estimate from stored energy and load.** Without a runtime sensor, the integration estimates the time from the current home load in **W or kW**, the battery state of charge in **%**, the usable battery capacity in **kWh** (entered by you — it is never guessed), and optionally:
   - **Minimum SOC / reserve (%)** — the part of the battery that should not be used; leave it empty for 0 %.
   - **Conversion efficiency (%)** — applied to the stored energy; leave it empty for 100 % (no conversion loss).

The estimate is `available energy [Wh] / current load [W]`, where available energy is `usable capacity × (SOC − reserve) × efficiency`. For example, 16 kWh usable capacity at 80 % SOC with a 10 % reserve leaves 11.2 kWh; at 2 kW load that is about 5.6 hours.

When the inputs are missing or not trustworthy, the tile shows **—** with **No data** (`Brak danych`): for example when the load or battery sensor is unavailable or reports an unknown value, the unit is unsupported, the capacity is not set, or a value is out of range. When the home load is zero, the tile shows **No load** (`Brak obciążenia`) instead of an infinite time. The integration creates one additional sensor, `sensor.power_outages_battery_runtime`, which exposes the same value together with its source and status attributes; it does not duplicate your existing runtime sensor.

Pick the sensors and enter the capacity in **Settings → Devices & services → Power Outages → Configure** (Options Flow). You do not need to re-add the integration.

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

- **Title and status pill.** The editable title is left-aligned without an icon or subtitle. Directly below it, a pill reads **Running on grid** (`Praca z sieci`) with a green dot while the house runs from the grid; it switches to battery operation during a battery supply.
- **Power source and outage tiles.** Two tiles share one row. The source tile is highlighted when the house runs from the energy storage, and the outage tile is highlighted while an outage is active; both return to the standard look afterwards. The old backup-power pill and grid-availability strip were removed because these tiles carry that information.
- **Battery runtime.** A full-width tile styled like the PowerWalker UPS runtime tile, with a large `HH:MM:SS` clock and `h / min / s` labels under the digits. It is highlighted while a value is available and shows **—** with a short message when data is missing.
- **Recent outages.** A diagnostics-style panel. Every event has a **Start** row and a **Stop** row with the date and time left-aligned in the same column, the duration in `HH:MM:SS` with `h / min / s` labels right-aligned, and a status pill.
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

The integration never invents data. The load or battery sensor may be unavailable or unknown, its unit may be unsupported, the capacity may be missing, or a value may be out of range. Open **Configure** and check the selected entities and values.

**The runtime tile shows "No load".**

The home load sensor reports zero watts, so there is no current draw to divide by. The tile shows **—** instead of an infinite time.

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

Update Power Outages through HACS or the Home Assistant Marketplace, or replace the integration folder for a manual installation. Restart Home Assistant if prompted. Existing history, settings and unique identifiers are preserved across updates. Your existing configuration keeps working after updating to 2.0.0; optional battery runtime inputs can be added at any time in **Configure**.

## Credits

- **Halcyon theme** by [M1ck0](https://github.com/M1ck0/halcyon). The Halcyon screenshot above shows this separate project together with Power Outages. Halcyon is not bundled with, modified by or required for this integration. See [CREDITS.md](CREDITS.md) for attribution details.

## License

[MIT](LICENSE) © 2026 Marcin Pasiut
