"""Diagnostics for the Power Outages integration."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN, VERSION
from .manager import OutageManager


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return configuration, archive events, statistics and runtime state."""
    manager: OutageManager | None = getattr(entry, "runtime_data", None)
    result: dict[str, Any] = {
        "domain": DOMAIN,
        "version": VERSION,
        "entry": {
            "entry_id": entry.entry_id,
            "title": entry.title,
            "data": dict(entry.data),
            "options": dict(entry.options),
        },
    }
    if manager is None:
        result["runtime"] = {"loaded": False}
        return result
    payload = manager.export_payload()
    result.update(
        {
            "runtime": {
                "loaded": True,
                "grid_state": manager.grid_state,
                "backup_state": manager.backup_state,
                "backup_active": manager.backup_active(),
                "power_source": manager.power_source(),
                "ongoing": manager.ongoing,
                "battery_runtime": manager.battery_runtime(),
            },
            "config": payload["config"],
            "stats": payload["stats"],
            "events": payload["events"],
        }
    )
    return result
