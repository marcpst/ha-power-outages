"""Binary sensor platform for the Power Outages integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import PowerOutagesEntity
from .manager import OutageManager


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    manager: OutageManager = entry.runtime_data
    async_add_entities(
        [
            PowerOutagesOngoingBinarySensor(manager, entry),
            PowerOutagesBackupPowerBinarySensor(manager, entry),
            PowerOutagesGridAvailableBinarySensor(manager, entry),
        ]
    )


class PowerOutagesOngoingBinarySensor(PowerOutagesEntity, BinarySensorEntity):
    """On while an outage event is open in the archive."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, manager: OutageManager, entry: ConfigEntry) -> None:
        super().__init__(manager, entry, "ongoing", "binary_sensor")

    @property
    def is_on(self) -> bool:
        return self._manager.ongoing

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        stats = self._manager.stats()
        return {
            "started_at": stats["ongoing_start"],
            "started_at_local": stats["ongoing_start_local"],
            "duration_seconds": stats["ongoing_seconds"],
            "duration_hms": stats["ongoing_hms"],
        }


class PowerOutagesGridAvailableBinarySensor(PowerOutagesEntity, BinarySensorEntity):
    """Mains availability copied from the monitored grid entity."""

    _attr_device_class = BinarySensorDeviceClass.POWER

    def __init__(self, manager: OutageManager, entry: ConfigEntry) -> None:
        super().__init__(manager, entry, "grid_available", "binary_sensor")

    @property
    def available(self) -> bool:
        return self._manager.grid_state in ("on", "off")

    @property
    def is_on(self) -> bool | None:
        value = self._manager.grid_state
        if value == "on":
            return True
        if value == "off":
            return False
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "entity_id": self._manager.grid_entity,
            "state": self._manager.grid_state,
        }


class PowerOutagesBackupPowerBinarySensor(PowerOutagesEntity, BinarySensorEntity):
    """State of the configured backup-power entity (e.g. house on battery)."""

    def __init__(self, manager: OutageManager, entry: ConfigEntry) -> None:
        super().__init__(manager, entry, "backup_power", "binary_sensor")

    @property
    def available(self) -> bool:
        return self._manager.backup_active() is not None

    @property
    def is_on(self) -> bool | None:
        return self._manager.backup_active()

    @property
    def icon(self) -> str:
        return "mdi:battery-charging" if self.is_on else "mdi:power-plug-outline"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "entity_id": self._manager.backup_entity,
            "state": self._manager.backup_state,
        }
