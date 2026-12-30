"""Constants for the Power Outages integration."""

from __future__ import annotations

DOMAIN = "power_outages"
NAME = "Power Outages"
VERSION = "1.0.0"

CONF_GRID_ENTITY = "grid_entity"
CONF_BACKUP_ENTITY = "backup_entity"
CONF_NOTIFY_SERVICE = "notify_service"

# Detection timings (seconds) preserved from the reference implementation.
START_CONFIRM_DELAY = 10
END_CONFIRM_DELAY = 10
BACKUP_CONFIRM_TIMEOUT = 30
TICK_INTERVAL = 5

DEFAULT_HISTORY_LIMIT = 25
DEFAULT_NOTIFY_SERVICE = ""

STORAGE_VERSION = 1
STORAGE_KEY = f"{DOMAIN}.{{entry_id}}"

# Valid values for the source fields stored in the archive.
START_SOURCES = ("live", "recovered", "restored", "manual", "startup")
END_SOURCES = ("live", "recovered", "startup", "manual")

SERVICE_START_OUTAGE = "start_outage"
SERVICE_END_OUTAGE = "end_outage"
SERVICE_IMPORT_EVENTS = "import_events"
SERVICE_EXPORT_EVENTS = "export_events"

ATTR_ENTRY_ID = "entry_id"
ATTR_START = "start"
ATTR_END = "end"
ATTR_SOURCE = "source"
ATTR_NOTE = "note"
ATTR_EVENTS = "events"
ATTR_PATH = "path"

EVENT_POWER_LOST = "power_outages_power_lost"
EVENT_POWER_RESTORED = "power_outages_power_restored"
EVENT_OUTAGE_STARTED = "power_outages_outage_started"
EVENT_OUTAGE_FINISHED = "power_outages_outage_finished"
EVENT_IMPORT_COMPLETED = "power_outages_events_imported"

STATE_GRID = "grid"
STATE_BATTERY = "battery"
STATE_UNKNOWN = "unknown"

STATUS_NONE = "none"
STATUS_ONGOING = "ongoing"
STATUS_FINISHED = "finished"

GRID_STATE_ON = "on"
GRID_STATE_OFF = "off"
STATE_UNAVAILABLE = "unavailable"
STATE_UNKNOWN_RAW = "unknown"

# Notification texts. Polish wording follows the original automations with
# vendor-specific names replaced by generic power-source wording.
NOTIFICATIONS = {
    "pl": {
        "power_lost": {
            "title": "⚡ ZANIK ZASILANIA",
            "message": "Wykryto zanik zasilania sieciowego! Czas zdarzenia: {time}.",
        },
        "power_restored": {
            "title": "✅ POWRÓT ZASILANIA",
            "message": (
                "⚡ Przywrócono zasilanie sieciowe.\n\n"
                "Zanik zasilania: {start}\n"
                "Powrót zasilania: {end}\n"
                "Czas zasilania z magazynu: {duration}"
            ),
        },
        "power_restored_short": {
            "title": "✅ POWRÓT ZASILANIA",
            "message": ("Zasilanie sieciowe ponownie wykryte. Czas zdarzenia: {time}."),
        },
        "power_restored_startup": {
            "title": "✅ POWRÓT ZASILANIA",
            "message": (
                "Wykryto po restarcie Home Assistant, że zasilanie sieciowe wróciło.\n\n"
                "Zanik zasilania: {start}\n"
                "Powrót (przybliżony): {end}\n"
                "Czas zasilania z magazynu: {duration}"
            ),
        },
    },
    "en": {
        "power_lost": {
            "title": "⚡ POWER OUTAGE",
            "message": "Mains power loss detected at {time}.",
        },
        "power_restored": {
            "title": "✅ POWER RESTORED",
            "message": (
                "⚡ Mains power has been restored.\n\n"
                "Outage start: {start}\n"
                "Power restored: {end}\n"
                "Time on backup power: {duration}"
            ),
        },
        "power_restored_short": {
            "title": "✅ POWER RESTORED",
            "message": "Mains power detected again at {time}.",
        },
        "power_restored_startup": {
            "title": "✅ POWER RESTORED",
            "message": (
                "Home Assistant restarted and mains power is available again.\n\n"
                "Outage start: {start}\n"
                "Power restored (approximate): {end}\n"
                "Time on backup power: {duration}"
            ),
        },
    },
}
