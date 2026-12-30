"""Constants for the Power Outages integration."""

from __future__ import annotations

DOMAIN = "power_outages"
NAME = "Power Outages"
VERSION = "1.1.0"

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

# Notification templates live in translations/{en,pl}.json under
# "notifications". Only exact "pl" selects Polish; every other value uses English.
NOTIFICATION_KINDS = (
    "power_lost",
    "power_restored",
    "power_restored_short",
    "power_restored_startup",
)
NOTIFICATION_FIELDS = ("title", "message")
