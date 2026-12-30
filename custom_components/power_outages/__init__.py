"""Power Outages integration.

Monitors an existing mains-availability entity and an optional backup-power
entity, records outage events with Home Assistant storage and exposes the
archive through sensors, services and a bundled Lovelace card.
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .frontend import (
    async_register_frontend,
    async_schedule_frontend_registration,
)
from .manager import OutageManager
from .services import async_register_services

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR]

__all__ = ["DOMAIN", "async_setup", "async_setup_entry", "async_unload_entry"]


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Register domain services and prepare runtime storage."""
    hass.data.setdefault(DOMAIN, {}).setdefault("entries", {})
    async_register_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Power Outages from a config entry."""
    data = hass.data.setdefault(DOMAIN, {})
    entries: dict[str, OutageManager] = data.setdefault("entries", {})
    manager = OutageManager(hass, entry)
    await manager.async_start()
    entry.runtime_data = manager
    entries[entry.entry_id] = manager
    entry.async_on_unload(manager.async_stop)
    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
        if not await async_register_frontend(hass):
            async_schedule_frontend_registration(hass)
    except Exception:
        manager.async_stop()
        entries.pop(entry.entry_id, None)
        raise
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload platforms and detach the manager."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        entries = hass.data.get(DOMAIN, {}).get("entries", {})
        entries.pop(entry.entry_id, None)
    return unload_ok
