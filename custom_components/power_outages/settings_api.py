"""Admin WebSocket API for card-editor runtime and notification settings.

Runtime values are stored per card in Lovelace YAML and mirrored here so backend
SOC threshold notifications can run independently of an open browser. The
notification target remains the existing integration ``notify_service`` option.
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .const import (
    CONF_BACKUP_ENTITY,
    CONF_GRID_ENTITY,
    CONF_NOTIFICATION_SETTINGS,
    CONF_RUNTIME_SETTINGS,
    DOMAIN,
    WS_TYPE_SETTINGS_GET,
    WS_TYPE_SETTINGS_SAVE,
)
from .manager import OutageManager
from .notification_settings import (
    default_notification_settings,
    normalize_notification_settings,
    normalize_runtime_settings,
)

ALLOWED_GRID_STATES = {"on", "off", "unavailable", "unknown"}


def _managers(hass: HomeAssistant) -> dict[str, OutageManager]:
    return hass.data.get(DOMAIN, {}).get("entries", {})


def _resolve_manager(hass: HomeAssistant, entry_id: str | None) -> OutageManager | None:
    entries = _managers(hass)
    if entry_id:
        return entries.get(entry_id)
    if len(entries) == 1:
        return next(iter(entries.values()))
    return None


def _language(hass: HomeAssistant) -> str:
    return "pl" if getattr(hass.config, "language", None) == "pl" else "en"


def _settings_payload(manager: OutageManager, hass: HomeAssistant) -> dict[str, Any]:
    defaults = default_notification_settings(_language(hass))
    public_defaults = {
        "outage": defaults["outage"],
        "restore": defaults["restore"],
        "soc_thresholds": defaults["soc_thresholds"],
    }
    return {
        "entry_id": manager.entry.entry_id,
        "grid_entity": manager.grid_entity,
        "backup_entity": manager.backup_entity,
        "notify_service": manager.notify_service or None,
        "runtime": dict(manager.runtime_settings),
        "notifications": (
            manager.notification_settings
            if manager.notification_settings is not None
            else public_defaults
        ),
        "notification_defaults": {"soc_threshold": defaults["soc_threshold"]},
        "legacy_notifications": manager.notification_settings is None,
    }


def _valid_grid_entity(hass: HomeAssistant, manager: OutageManager, value: Any) -> str:
    grid = str(value or "").strip().lower()
    if not grid.startswith("binary_sensor.") or len(grid) <= len("binary_sensor."):
        raise ValueError("grid_entity must be a binary_sensor entity")
    state = hass.states.get(grid)
    if state is None:
        raise ValueError("grid_entity does not exist")
    if state.state not in ALLOWED_GRID_STATES:
        raise ValueError("grid_entity has an unsupported state")
    for other in hass.config_entries.async_entries(DOMAIN):
        if other.entry_id == manager.entry.entry_id:
            continue
        other_config = {**other.data, **other.options}
        if str(other_config.get(CONF_GRID_ENTITY) or "").strip().lower() == grid:
            raise ValueError("grid_entity is already configured for another entry")
    return grid


@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_TYPE_SETTINGS_GET,
        vol.Optional("entry_id"): vol.Any(None, str),
    }
)
@websocket_api.async_response
async def websocket_settings_get(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return settings for the single integration entry (or explicit entry_id)."""
    manager = _resolve_manager(hass, msg.get("entry_id"))
    if manager is None:
        connection.send_error(
            msg["id"], "entry_not_found", "No unique Power Outages entry is loaded"
        )
        return
    connection.send_result(msg["id"], _settings_payload(manager, hass))


@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_TYPE_SETTINGS_SAVE,
        vol.Optional("entry_id"): vol.Any(None, str),
        vol.Optional("grid_entity"): vol.Any(None, str),
        vol.Optional("runtime"): dict,
        vol.Optional("notifications"): dict,
    }
)
@websocket_api.async_response
async def websocket_settings_save(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Persist editor settings; requires a Home Assistant administrator."""
    user = getattr(connection, "user", None)
    if user is None or not getattr(user, "is_admin", False):
        connection.send_error(
            msg["id"], "unauthorized", "Only administrators can change Power Outages settings"
        )
        return
    manager = _resolve_manager(hass, msg.get("entry_id"))
    if manager is None:
        connection.send_error(
            msg["id"], "entry_not_found", "No unique Power Outages entry is loaded"
        )
        return
    entry = manager.entry
    options = dict(entry.options)
    new_grid: str | None = None
    if "grid_entity" in msg:
        try:
            new_grid = _valid_grid_entity(hass, manager, msg.get("grid_entity"))
        except ValueError as err:
            connection.send_error(msg["id"], "invalid_settings", str(err))
            return
        options[CONF_GRID_ENTITY] = new_grid
        backup = str(options.get(CONF_BACKUP_ENTITY, entry.data.get(CONF_BACKUP_ENTITY, "")))
        if new_grid == backup.strip().lower():
            connection.send_error(
                msg["id"], "invalid_settings", "grid_entity must differ from backup_entity"
            )
            return
    runtime_settings: dict[str, Any] | None = None
    if "runtime" in msg:
        runtime_settings = normalize_runtime_settings(msg.get("runtime"))
        options[CONF_RUNTIME_SETTINGS] = runtime_settings
    notification_settings: dict[str, Any] | None = None
    if "notifications" in msg:
        try:
            notification_settings = normalize_notification_settings(
                msg.get("notifications"), _language(hass)
            )
        except ValueError as err:
            connection.send_error(msg["id"], "invalid_settings", str(err))
            return
        options[CONF_NOTIFICATION_SETTINGS] = notification_settings
    hass.config_entries.async_update_entry(entry, options=options)
    if new_grid is not None and new_grid != manager.grid_entity:
        if not await hass.config_entries.async_reload(entry.entry_id):
            connection.send_error(
                msg["id"], "reload_failed", "Power Outages could not reload with new grid entity"
            )
            return
        manager = _managers(hass).get(entry.entry_id) or manager
    else:
        await manager.async_apply_settings(
            runtime_settings if runtime_settings is not None else manager.runtime_settings,
            (
                notification_settings
                if notification_settings is not None
                else manager.notification_settings
            ),
        )
    connection.send_result(msg["id"], _settings_payload(manager, hass))


@callback
def async_register_settings_api(hass: HomeAssistant) -> None:
    """Register settings WebSocket commands once per Home Assistant instance."""
    websocket_api.async_register_command(hass, websocket_settings_get)
    websocket_api.async_register_command(hass, websocket_settings_save)
