# Power Outages — technical reference

This short reference describes Power Outages **1.1.0** for maintainers and advanced users.
Everyday setup is described in [README.md](../README.md) and [README.pl.md](../README.pl.md).

## What the integration does

`power_outages` is a monitoring-only Home Assistant custom integration. It reads a mains-power
binary sensor and an optional backup-power binary sensor, records outage events in Home
Assistant storage and calculates statistics. It does not control any inverter, battery, relay
or UPS. The card is read-only and never calls Home Assistant services.

On startup and after options changes the integration restores the archive from storage. History
is stored under `.storage/power_outages.<entry_id>` with schema `1`; events retain the legacy
record fields (`id`, `start`, `end`, `duration_seconds`, `duration_hms`, `status`,
`status_label`, `start_source`, `end_source`, `note`). Never edit `.storage` manually.

## Notification language

The exact rule is `language == "pl" → Polish`; every other value, including `en`, `de`, `fr`,
`es`, `pl-PL`, `PL`, empty strings and missing values, uses English.

| Item | Implementation |
|---|---|
| Source of language | `hass.config.language`, read when a notification is built through `OutageManager.notification_language()`. |
| Resolution | `resolve_notification_language()` in `custom_components/power_outages/notifications.py` accepts only the exact string `pl`; anything else returns `en`. |
| Catalogs | `translations/pl.json`, `translations/en.json` and `strings.json`, top-level category `notifications`: `power_lost`, `power_restored`, `power_restored_short`, `power_restored_startup`, each with `title` and `message`. |
| Loading | `async_get_translations(hass, language, "notifications", integrations=[DOMAIN])`. Missing keys fall back to the English catalog; a missing template is logged and skipped without interrupting outage detection. |
| Duration values | `format_duration_notification()` uses Polish units only for exact `pl`, English units otherwise. Other statistics keep their existing formatting. |
| Delivery | The single configured `notify` service. Loss alerts send `data.push.interruption-level: critical` only to `mobile_app_*` services, as in 1.0.0. Other notification kinds never send the critical flag. |

Why the configured instance language: in the audited Home Assistant Core API (2026.12.4)
`hass.config.language` is the only server-side language available to a custom integration.
The auth `User` model and `mobile_app` registration have no per-recipient language field, and
the frontend language is a browser preference. The integration does not read `.storage`,
operating-system, browser or phone settings and does not guess a language. With one configured
recipient this is the instance language of that household; any value other than exact `pl`,
or a missing value, safely falls back to English.

The card's own UI language (`language: auto` or `en` / `pl`) is separate from push
notifications: `auto` follows the Home Assistant frontend/browser locale for card labels only.

## Entities

Entity IDs use the canonical pattern `<platform>.power_outages_<key>` for a single entry.
The bundled card discovers these IDs automatically; with several entries, pass explicit
`entities` overrides in the card YAML.

The integration creates 19 sensors and 3 binary sensors:

| Platform | Keys |
|---|---|
| `binary_sensor` | `ongoing` (problem), `grid_available` (power), `backup_power` |
| `sensor` | `power_source`, `status`, `current_duration`, `last_start`, `last_end`, `last_duration`, `count_today`, `count_month`, `count_year`, `count_total`, `time_today`, `time_month`, `time_year`, `time_total`, `average_duration`, `uptime_today`, `uptime_month`, `uptime_year`, `history` |

`sensor.power_outages_history` is the archive/statistics sensor. It exposes event totals,
period counts/times, average duration, recent events (`last_events`, up to 25), all events
(`events`) and uptime attributes. `sensor.power_outages_power_source` states are `grid`,
`battery` and `unknown`; `sensor.power_outages_status` states are `none` and `ongoing`.

Unique IDs are `<config_entry_id>_<key>`. Renaming an entity in the UI does not change its
unique ID and does not break the card when its entity ID still follows the canonical pattern.

## Services

The four services and their backend schemas are unchanged since 1.0.0. Their UI metadata lives
in `custom_components/power_outages/services.yaml`; localized names, descriptions and field
labels/descriptions live under the `services` category in `translations/en.json` and
`translations/pl.json`.

| Service | Purpose | Optional fields |
|---|---|---|
| `power_outages.start_outage` | Open a manual outage event. Never sends a notification. | `entry_id`, `start`, `source` (`live`, `recovered`, `restored`, `manual`, `startup`; default `manual`), `note` |
| `power_outages.end_outage` | Close the open event. Never sends a notification. | `entry_id`, `end`, `source` (`live`, `recovered`, `startup`, `manual`; default `manual`), `note` |
| `power_outages.import_events` | Idempotently import legacy events from `events` or a `path` inside the configuration directory. | `entry_id`, `events`, `path` |
| `power_outages.export_events` | Export stored events as `json` or `csv`. | `entry_id`, `format` (default `json`) |

`entry_id` is required only when more than one integration entry exists. Service metadata is
descriptive only: it does not relax or change the existing validation schemas.

## Card configuration

```yaml
type: custom:power-outages-card
title: Power outages
language: auto        # auto | en | pl
show_history: true
history_limit: 5      # integer 1–25
compact: false
entities: {}          # optional role → entity_id overrides
```

`language: auto` picks the card labels from Home Assistant/browser locale and falls back to
English. `history_limit` is clamped to 1–25. `entities` accepts the same keys as the entities
table above and is intended for installations with multiple integration entries.

### Appearance and theme independence

The card's CSS has one token layer. Each role resolves in this order:

1. real Halcyon theme token (`--halcyon-*`, provided by the installed theme);
2. standard Home Assistant/Canvas token (`--ha-*`, `--primary-text-color`, `--card-background-color`, etc.);
3. a local fallback only where neither theme provides a suitable token.

Halcyon supplies primary and secondary surfaces, nested tiles, lines, radii, shadows,
typography and numeric weight/spacing, accent and semantic tones, blur and zoom. The four
semantic tones that need darker text mix the real token with Halcyon's strong ink for readable
contrast; backgrounds, fills, borders and dots use the raw theme token. Theme switching is
pure CSS variable resolution: no theme-name detection or JavaScript is used, and Halcyon files
are not bundled or modified.

The browser regression suite in `tests/test_card_browser_visual.py` loads real card code with
23 token profiles (all 21 modes from Halcyon 1.15.2 plus standard HA light/dark), five data
states and 820/520/380 px widths. It verifies computed styles against actual fixture tokens,
WCAG text contrast, overflow/clipping, two-column layout at desktop widths, hover/focus and the
active-outage state. The token snapshot is in `tests/fixtures/theme_profiles.json`; Halcyon is
credited in [CREDITS.md](../CREDITS.md) with its repository link.

## Maintenance checks

```bash
npm ci
npm run build
npm run check
python3 scripts/validate_distribution.py

python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q
ruff check custom_components tests scripts
ruff format --check custom_components tests scripts
```

`tests/test_card_browser_visual.py` needs Firefox; set `POWER_OUTAGES_FIREFOX` to its binary if
it is not found automatically and `POWER_OUTAGES_REQUIRE_BROWSER_TESTS=1` to fail rather than
skip when the browser is unavailable.

Changes to version numbers must stay in sync in `manifest.json`, `const.py`,
`package.json`, `src/power-outages-card.js` (`CARD_VERSION`, then rebuild the frontend bundle),
`CHANGELOG.md` and version tests.
