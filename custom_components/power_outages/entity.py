"""Base entity for the Power Outages integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, NAME, VERSION
from .manager import OutageManager, runtime_signal


class PowerOutagesEntity(Entity):
    """Entity bound to one outage manager and one archive key."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self,
        manager: OutageManager,
        entry: ConfigEntry,
        key: str,
        platform: str,
    ) -> None:
        self._manager = manager
        self._entry = entry
        self._key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self.entity_id = f"{platform}.{DOMAIN}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer=NAME,
            model="Outage Monitor",
            sw_version=VERSION,
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                runtime_signal(self._entry.entry_id),
                self._handle_manager_update,
            )
        )

    @callback
    def _handle_manager_update(self) -> None:
        self.async_write_ha_state()
