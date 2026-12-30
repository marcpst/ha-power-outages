# Power Outages

Power Outages watches the electricity supply to your home in Home Assistant. It keeps a history of outages, shows how reliable your supply is over time and can send a notification to your phone.

![Power Outages card in the Halcyon theme](docs/images/power-outages-halcyon.png)

*The Power Outages card with the [Halcyon](https://github.com/M1ck0/halcyon) theme (Halcyon Modern Dark). The screenshot uses synthetic demo data. Halcyon is optional.*

**Polski:** [README.pl.md](README.pl.md)

## What you get

- Works with sensors you already have in Home Assistant — no new hardware or extra sensors.
- Keeps a history of outages, including their start, end and duration.
- Shows the current power source, grid availability and backup-power status.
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

### HACS or Home Assistant Marketplace

1. Open **HACS → Integrations**, search for **Power Outages** (or add `https://github.com/marcpst/ha-power-outages` as a custom repository of type *Integration*).
2. Install version **1.1.0**.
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

To change these choices later, open **Settings → Devices & services → Power Outages → Configure**. Saving keeps your existing history.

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

Halcyon is optional. Without Halcyon the card uses the standard Home Assistant theme, including its light and dark modes. Every Halcyon style has a Home Assistant fallback, so the card stays readable with any installed theme.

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

Choose an existing binary sensor that is `on` or `off` and reports whether mains power is available. Sensors that report watts, volts or kWh cannot be used as the grid sensor.

**The card shows "Unknown" or "Unavailable".**

Check that the selected sensors are available in Home Assistant. If your history store cannot be read, the card shows an explanation instead of invented values.

**I do not receive notifications.**

Check that the notification service name is entered correctly, that your phone is registered with the Home Assistant Companion app and that the phone allows notifications. Make sure an old automation is not sending the same alerts at the same time.

**Can I change the theme?**

Yes. Select Halcyon or any standard Home Assistant theme. The card updates immediately; no reload or card reconfiguration is needed.

**Does Power Outages control my inverter, battery or UPS?**

No. It only reads existing sensors, stores history and, if configured, sends notifications.

**Where is my history kept?**

Automatically in Home Assistant storage. It is kept when you restart, reload or update the integration.

## Updating

Update Power Outages through HACS or the Home Assistant Marketplace, or replace the integration folder for a manual installation. Restart Home Assistant if prompted. Existing history, settings and unique identifiers are preserved across updates.

## Credits

- **Halcyon theme** by [M1ck0](https://github.com/M1ck0/halcyon). The Halcyon screenshot above shows this separate project together with Power Outages. Halcyon is not bundled with, modified by or required for this integration. See [CREDITS.md](CREDITS.md) for attribution details.

## License

[MIT](LICENSE) © 2026 Marcin Pasiut
