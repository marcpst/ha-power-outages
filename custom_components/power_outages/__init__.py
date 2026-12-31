"""Power Outages integration.

Monitors an existing mains-availability entity and an optional backup-power
entity, records outage events with Home Assistant storage and exposes the
archive through sensors, services and a bundled Lovelace card.
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import (
    CONF_BATTERY_CAPACITY_KWH,
    CONF_BATTERY_EFFICIENCY,
    CONF_BATTERY_MIN_SOC,
    CONF_BATTERY_RUNTIME_MODE,
    CONF_BATTERY_SOC_ENTITY,
    CONF_LOAD_POWER_ENTITY,
    CONF_RUNTIME_ENTITY,
    CONFIG_ENTRY_MINOR_VERSION,
    CONFIG_ENTRY_VERSION,
    DEFAULT_BATTERY_RUNTIME_MODE,
    DOMAIN,
)
from .frontend import (
    async_register_frontend,
    async_schedule_frontend_registration,
)
from .manager import OutageManager, infer_runtime_mode
from .services import async_register_services

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR]

__all__ = [
    "DOMAIN",
    "async_migrate_entry",
    "async_setup",
    "async_setup_entry",
    "async_unload_entry",
]

_RUNTIME_DEFAULTS: dict[str, object] = {
    CONF_BATTERY_RUNTIME_MODE: DEFAULT_BATTERY_RUNTIME_MODE,
    CONF_RUNTIME_ENTITY: "",
    CONF_LOAD_POWER_ENTITY: "",
    CONF_BATTERY_SOC_ENTITY: "",
    CONF_BATTERY_CAPACITY_KWH: None,
    CONF_BATTERY_MIN_SOC: None,
    CONF_BATTERY_EFFICIENCY: None,
}


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Backfill battery runtime options and infer the mode for older entries.

    Pre-2.0.1 entries had no explicit mode. A configured runtime sensor maps to
    ``sensor``, any estimate input maps to ``estimate`` and an untouched entry
    maps to ``disabled`` (no tile, no subscriptions, no computations).
    """
    if entry.version != CONFIG_ENTRY_VERSION:
        return False
    if entry.minor_version < CONFIG_ENTRY_MINOR_VERSION:
        merged = {**entry.data, **entry.options}
        data = dict(entry.data)
        for key, default in _RUNTIME_DEFAULTS.items():
            data.setdefault(key, default)
        if not merged.get(CONF_BATTERY_RUNTIME_MODE):
            data[CONF_BATTERY_RUNTIME_MODE] = infer_runtime_mode(merged)
        hass.config_entries.async_update_entry(
            entry, data=data, minor_version=CONFIG_ENTRY_MINOR_VERSION
        )
    return True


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
