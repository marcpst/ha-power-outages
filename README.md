# Power Outages

Power Outages is a Home Assistant integration and Lovelace card for monitoring mains power outages and supply availability. It works only with entities you select in Home Assistant and never controls your inverter, battery or BMS.

![Power Outages overview in the Halcyon Dark theme](assets/screenshots/en/overview.png)

*Overview with synthetic demo data in the optional [Halcyon](https://github.com/M1ck0/halcyon) Dark theme, real Firefox render in the shared blueprint mockup.*

**Polski:** [README.pl.md](README.pl.md)

## Features

- Detects confirmed mains-power loss and return; `unknown` and `unavailable` states never start an outage.
- Keeps an outage history with start, stop, duration and status that survives restarts, updates and option changes.
- Shows supply availability and outage statistics for today, this month, this year and all time, including uptime, downtime, counts, total duration and average duration. The **Average** tile and its history dialog show how the average duration of the last up to five completed outages changes over time.
- Sends configurable power-loss and power-restore notifications.
- Sends battery SOC threshold notifications during a confirmed outage while the house is running from storage.
- Estimates battery hold-up time in `HH:MM:SS` from the current house load, battery SOC and usable battery capacity, or uses an existing runtime sensor. The result is an estimate, not a guarantee.
- Remembers the expanded or collapsed state of the **Battery backup time** parameters per card in the browser, just like **Recent outages**.
- Lets you select all Home Assistant entities manually and manage card section visibility and order directly: **Hide / Show**, **Up / Down** buttons and drag-and-drop in the editor, with the preview updating immediately.

## Gallery

The actual card and editor rendered in Firefox at a 390 px mobile viewport with deterministic synthetic data (no production Home Assistant connection). Values are consistent with the runtime estimate: 16 kWh usable capacity, 78% SOC, 10% reserve and 1.85 kW load give 10.88 kWh available and **05:52:52** estimated hold-up time.

**Confirmed outage — running on battery**
![Outage and battery status in the Halcyon Dark theme](assets/screenshots/en/outage.png)

**Battery backup time — expanded parameters**
![Battery backup time tile in the Halcyon Dark theme](assets/screenshots/en/runtime.png)

**Supply availability — uptime rings and outage counts**
![Availability rings in the Halcyon Dark theme](assets/screenshots/en/availability.png)

**Outage history and statistics**
![Recent outages and statistics in the Halcyon Dark theme](assets/screenshots/en/statistics.png)

**Outage notification template in the card editor**
![Outage notification configuration in the editor](assets/screenshots/en/notifications.png)

**Visibility and order editor**
![Visibility and order controls in the editor](assets/screenshots/en/configuration.png)

## Installation

Requirements: Home Assistant 2026.10.0 or newer and a binary sensor showing mains power (`on` = present, `off` = outage). Optionally provide a backup-power binary sensor and a notification service such as `notify.mobile_app_my_phone`.

### HACS or Home Assistant Marketplace

1. Open **HACS → Integrations**, search for **Power Outages**, or add `https://github.com/marcpst/ha-power-outages` as a custom repository of type *Integration*.
2. Install version **3.3.3**.
3. Restart Home Assistant when prompted.

### Manual installation

Copy the `custom_components/power_outages` folder to your Home Assistant `custom_components` folder and restart Home Assistant. The card is included with the integration.

## Configuration

1. Open **Settings → Devices & services → Add integration**, search for **Power Outages** and select your mains-power binary sensor, optional backup-power binary sensor and optional notification service. You can change them later in the integration options; history is preserved.
2. Add the card from your dashboard editor (**Add card → Power Outages**). The visual editor configures the title, language, history rows, compact mode, battery backup time, notifications and per-card visibility and order. Entity pickers are searchable and every proposed entity can be changed.
3. Save the dashboard. Outage detection and notifications continue to run in the integration even when the browser is closed.

### Battery backup time

Battery backup time can use an existing runtime sensor, an automatic estimate from Home Assistant entities, or be disabled so the tile is not rendered. Automatic estimation uses the instantaneous house load power in `W` or `kW`, battery SOC in `%`, usable battery capacity in `Wh` or `kWh` and minimum SOC. Cumulative energy counters such as daily import energy are not load power; choose an instantaneous house-load power sensor explicitly.

Power Outages does not identify inverter or battery models, does not guess missing capacity or reserve values and does not modify your devices. Invalid, stale or missing data shows **— / No data**; zero load shows **— / No load** instead of an infinite time.

Optional YAML example:

```yaml
type: custom:power-outages-card
title: Power outages
grid_entity: binary_sensor.mains_power
runtime:
  capacity_source: manual
  capacity_value: 16
  capacity_unit: kWh
  soc_entity: sensor.battery_soc
  min_soc: 10
  load_entity: sensor.house_load_power
```

### Notifications

Outage, power-restore and any number of SOC thresholds are configured in the card editor and mirrored to the integration. SOC alerts are sent only during a confirmed outage with battery supply, and each threshold fires at most once per outage. Templates can use `{soc}`, `{threshold}`, `{duration}`, `{load}`, `{runtime}`, `{capacity}` and `{name}`.

## Documentation

- [Technical reference](docs/TECHNICAL.md) — entity model, services, runtime calculation and card internals.
- [Migration guide](docs/MIGRATION.md) — moving from the legacy archive and compatibility details.
- [Changelog](CHANGELOG.md) — user-facing changes in each release.
- [Credits](CREDITS.md) — third-party themes and screenshots.

Update through HACS or manually and restart Home Assistant if prompted. History storage, entity IDs and unique IDs remain compatible across updates; no production configuration is changed by installing an update.

## Credits

- **Halcyon theme** by [M1ck0](https://github.com/M1ck0/halcyon). Halcyon is optional, separate from Power Outages and not bundled with the integration. See [CREDITS.md](CREDITS.md).

## License

[MIT](LICENSE) © 2026 Marcin Pasiut
