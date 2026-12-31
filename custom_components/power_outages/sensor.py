"""Sensor platform for the Power Outages integration."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import (
    STATE_BATTERY,
    STATE_GRID,
    STATE_UNKNOWN,
    STATUS_NONE,
    STATUS_ONGOING,
)
from .entity import PowerOutagesEntity
from .manager import OutageManager
from .stats import format_hms, format_local


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Create every sensor backed by the outage manager."""
    manager: OutageManager = entry.runtime_data
    entities: list[SensorEntity] = [
        PowerOutagesPowerSourceSensor(manager, entry),
        PowerOutagesStatusSensor(manager, entry),
        PowerOutagesDurationSensor(
            manager,
            entry,
            "current_duration",
            lambda stats: stats["ongoing_seconds"],
            attrs_fn=lambda stats: {
                "started_at": stats["ongoing_start"],
                "started_at_local": stats["ongoing_start_local"],
            },
            icon="mdi:timer-sand",
        ),
        PowerOutagesTimestampSensor(manager, entry, "last_start", "last_start"),
        PowerOutagesTimestampSensor(manager, entry, "last_end", "last_end"),
        PowerOutagesDurationSensor(
            manager,
            entry,
            "last_duration",
            lambda stats: stats["last_seconds"],
            attrs_fn=lambda stats: {
                "status": stats["last_status_code"],
                "started_at": stats["last_start"],
                "ended_at": stats["last_end"],
            },
            icon="mdi:timer-outline",
        ),
        PowerOutagesCountSensor(
            manager,
            entry,
            "count_today",
            lambda stats: stats["today_count"],
            attrs_fn=lambda stats: {
                "seconds": stats["today_seconds"],
                "hms": stats["today_hms"],
            },
            icon="mdi:calendar-today",
        ),
        PowerOutagesCountSensor(
            manager,
            entry,
            "count_month",
            lambda stats: stats["month_count"],
            attrs_fn=lambda stats: {
                "seconds": stats["month_seconds"],
                "hms": stats["month_hms"],
            },
            icon="mdi:calendar-month",
        ),
        PowerOutagesCountSensor(
            manager,
            entry,
            "count_year",
            lambda stats: stats["year_count"],
            attrs_fn=lambda stats: {
                "seconds": stats["year_seconds"],
                "hms": stats["year_hms"],
            },
            icon="mdi:calendar",
        ),
        PowerOutagesCountSensor(
            manager,
            entry,
            "count_total",
            lambda stats: stats["total_events"],
            attrs_fn=lambda stats: {
                "seconds": stats["total_seconds"],
                "hms": stats["total_hms"],
            },
            icon="mdi:counter",
        ),
        PowerOutagesDurationSensor(
            manager,
            entry,
            "time_today",
            lambda stats: _uptime_value(stats, "today", "outage_seconds"),
            requires_uptime=True,
            attrs_fn=lambda stats: _uptime_attrs(stats, "today"),
            icon="mdi:calendar-today",
        ),
        PowerOutagesDurationSensor(
            manager,
            entry,
            "time_month",
            lambda stats: _uptime_value(stats, "month", "outage_seconds"),
            requires_uptime=True,
            attrs_fn=lambda stats: _uptime_attrs(stats, "month"),
            icon="mdi:calendar-month",
        ),
        PowerOutagesDurationSensor(
            manager,
            entry,
            "time_year",
            lambda stats: _uptime_value(stats, "year", "outage_seconds"),
            requires_uptime=True,
            attrs_fn=lambda stats: _uptime_attrs(stats, "year"),
            icon="mdi:calendar",
        ),
        PowerOutagesDurationSensor(
            manager,
            entry,
            "time_total",
            lambda stats: stats["total_seconds"],
            attrs_fn=lambda stats: {"count": stats["total_events"]},
            icon="mdi:clock-outline",
        ),
        PowerOutagesDurationSensor(
            manager,
            entry,
            "average_duration",
            lambda stats: stats["avg_seconds"],
            attrs_fn=lambda stats: {"sample_size": stats["finished_count"]},
            icon="mdi:scale-balance",
        ),
        PowerOutagesUptimeSensor(manager, entry, "today"),
        PowerOutagesUptimeSensor(manager, entry, "month"),
        PowerOutagesUptimeSensor(manager, entry, "year"),
        PowerOutagesBatteryRuntimeSensor(manager, entry),
        PowerOutagesHistorySensor(manager, entry),
    ]
    async_add_entities(entities)


def _uptime_value(stats: dict[str, Any], period: str, field: str) -> Any:
    uptime = stats.get("uptime") or {}
    if not uptime.get("available"):
        return None
    data = uptime.get(period)
    if not isinstance(data, dict):
        return None
    return data.get(field)


def _uptime_attrs(stats: dict[str, Any], period: str) -> dict[str, Any]:
    uptime = stats.get("uptime") or {}
    if not uptime.get("available"):
        return {"error": uptime.get("error"), "warnings": uptime.get("warnings", [])}
    data = uptime.get(period) or {}
    return {
        "count": data.get("count"),
        "period_seconds": data.get("period_seconds"),
        "compact": data.get("outage_hms"),
        "warnings": uptime.get("warnings", []),
    }


class PowerOutagesPowerSourceSensor(PowerOutagesEntity, SensorEntity):
    """House power source derived from grid and backup entities."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [STATE_GRID, STATE_BATTERY, STATE_UNKNOWN]

    def __init__(self, manager: OutageManager, entry: ConfigEntry) -> None:
        super().__init__(manager, entry, "power_source", "sensor")

    @property
    def native_value(self) -> str:
        return self._manager.power_source()

    @property
    def icon(self) -> str:
        source = self._manager.power_source()
        if source == STATE_GRID:
            return "mdi:transmission-tower"
        if source == STATE_BATTERY:
            return "mdi:battery-charging"
        return "mdi:help-circle-outline"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "grid_entity": self._manager.grid_entity,
            "grid_state": self._manager.grid_state,
            "backup_entity": self._manager.backup_entity,
            "backup_state": self._manager.backup_state,
        }


class PowerOutagesStatusSensor(PowerOutagesEntity, SensorEntity):
    """Whether an outage event is currently open."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [STATUS_NONE, STATUS_ONGOING]

    def __init__(self, manager: OutageManager, entry: ConfigEntry) -> None:
        super().__init__(manager, entry, "status", "sensor")

    @property
    def native_value(self) -> str:
        return STATUS_ONGOING if self._manager.ongoing else STATUS_NONE

    @property
    def icon(self) -> str:
        return "mdi:power-plug-off" if self._manager.ongoing else "mdi:shield-check-outline"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        stats = self._manager.stats()
        return {
            "started_at": stats["ongoing_start"],
            "started_at_local": stats["ongoing_start_local"],
            "duration_seconds": stats["ongoing_seconds"],
            "duration_hms": stats["ongoing_hms"],
        }


class PowerOutagesDurationSensor(PowerOutagesEntity, SensorEntity):
    """Duration expressed in seconds with a legacy formatted attribute."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_suggested_display_precision = 0

    def __init__(
        self,
        manager: OutageManager,
        entry: ConfigEntry,
        key: str,
        value_fn: Callable[[dict[str, Any]], Any],
        *,
        attrs_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
        requires_uptime: bool = False,
        icon: str = "mdi:timer-outline",
    ) -> None:
        super().__init__(manager, entry, key, "sensor")
        self._value_fn = value_fn
        self._attrs_fn = attrs_fn
        self._requires_uptime = requires_uptime
        self._attr_icon = icon

    @property
    def available(self) -> bool:
        if self._requires_uptime:
            stats = self._manager.stats()
            return bool((stats.get("uptime") or {}).get("available"))
        return True

    @property
    def native_value(self) -> int | None:
        value = self._value_fn(self._manager.stats())
        if value is None:
            return None
        return int(value)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        stats = self._manager.stats()
        value = self._value_fn(stats)
        attrs: dict[str, Any] = {"hms": format_hms(value or 0)}
        if self._attrs_fn is not None:
            attrs.update(self._attrs_fn(stats))
        return attrs


class PowerOutagesCountSensor(PowerOutagesEntity, SensorEntity):
    """Counter of outage events for a period or for the whole archive."""

    def __init__(
        self,
        manager: OutageManager,
        entry: ConfigEntry,
        key: str,
        value_fn: Callable[[dict[str, Any]], int],
        *,
        attrs_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
        icon: str = "mdi:counter",
    ) -> None:
        super().__init__(manager, entry, key, "sensor")
        self._value_fn = value_fn
        self._attrs_fn = attrs_fn
        self._attr_icon = icon

    @property
    def native_value(self) -> int:
        return int(self._value_fn(self._manager.stats()))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if self._attrs_fn is None:
            return {}
        return self._attrs_fn(self._manager.stats())


class PowerOutagesTimestampSensor(PowerOutagesEntity, SensorEntity):
    """Timestamp of the latest outage start or end."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(
        self, manager: OutageManager, entry: ConfigEntry, key: str, value_key: str
    ) -> None:
        super().__init__(manager, entry, key, "sensor")
        self._value_key = value_key
        self._attr_icon = "mdi:clock-start" if key == "last_start" else "mdi:clock-end"

    @property
    def native_value(self) -> datetime | None:
        raw = self._manager.stats().get(self._value_key)
        if not raw:
            return None
        parsed = dt_util.parse_datetime(str(raw))
        if parsed is None:
            return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=self._manager.tz)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        raw = self._manager.stats().get(self._value_key)
        attrs: dict[str, Any] = {"local": ""}
        if raw:
            parsed = dt_util.parse_datetime(str(raw))
            if parsed is not None:
                attrs["local"] = format_local(parsed, self._manager.tz)
        return attrs


class PowerOutagesUptimeSensor(PowerOutagesEntity, SensorEntity):
    """Uptime percentage for today, the current month or the current year."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:chart-line-variant"

    def __init__(self, manager: OutageManager, entry: ConfigEntry, period: str) -> None:
        super().__init__(manager, entry, f"uptime_{period}", "sensor")
        self._period = period

    @property
    def available(self) -> bool:
        return bool((self._manager.stats().get("uptime") or {}).get("available"))

    @property
    def native_value(self) -> float | None:
        value = _uptime_value(self._manager.stats(), self._period, "uptime_pct")
        return None if value is None else float(value)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        stats = self._manager.stats()
        uptime = stats.get("uptime") or {}
        attrs: dict[str, Any] = {
            "period": self._period,
            "available": bool(uptime.get("available")),
            "invalid_events": uptime.get("invalid_events"),
            "warnings": uptime.get("warnings", []),
        }
        if not uptime.get("available"):
            attrs["error"] = uptime.get("error")
            return attrs
        data = uptime.get(self._period) or {}
        attrs.update(
            {
                "uptime_text": data.get("uptime_text"),
                "period_seconds": data.get("period_seconds"),
                "outage_seconds": data.get("outage_seconds"),
                "outage_hms": data.get("outage_hms"),
                "count": data.get("count"),
                "start": data.get("start"),
                "end": data.get("end"),
            }
        )
        return attrs


class PowerOutagesBatteryRuntimeSensor(PowerOutagesEntity, SensorEntity):
    """Hold-up time of the home energy storage for the configured mode.

    Modes: an existing runtime sensor, an estimate from live load, SOC, usable
    capacity and calculation parameters, or disabled (no value and no tile).
    """

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_suggested_display_precision = 0
    _attr_icon = "mdi:timer-sand"

    def __init__(self, manager: OutageManager, entry: ConfigEntry) -> None:
        super().__init__(manager, entry, "battery_runtime", "sensor")

    @property
    def native_value(self) -> int | None:
        runtime = self._manager.battery_runtime()
        if runtime["status"] != "ok":
            return None
        value = runtime["value"]
        return None if value is None else int(value)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        runtime = self._manager.battery_runtime()
        attrs: dict[str, Any] = {
            "source": runtime["source"],
            "status": runtime["status"],
            "estimate": runtime["source"] == "estimate",
            "mode": runtime["mode"],
            "enabled": runtime["enabled"],
        }
        for key in (
            "runtime_entity",
            "load_power_entity",
            "battery_soc_entity",
            "capacity_kwh",
            "min_soc_percent",
            "efficiency_percent",
            "load_power_w",
            "soc_percent",
            "available_energy_wh",
        ):
            value = runtime.get(key)
            if value is not None:
                attrs[key] = value
        return attrs


class PowerOutagesHistorySensor(PowerOutagesEntity, SensorEntity):
    """Archive summary compatible with the legacy register sensor attributes."""

    _attr_icon = "mdi:history"

    def __init__(self, manager: OutageManager, entry: ConfigEntry) -> None:
        super().__init__(manager, entry, "history", "sensor")

    @property
    def native_value(self) -> int:
        return int(self._manager.stats()["total_events"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        stats = self._manager.stats()
        events = stats["last_events"]
        return {
            "generated_at": stats["generated_at"],
            "events": events,
            "last_events": events,
            "total_events": stats["total_events"],
            "total_seconds": stats["total_seconds"],
            "total_hms": stats["total_hms"],
            "ongoing": stats["ongoing"],
            "ongoing_start": stats["ongoing_start"],
            "ongoing_start_local": stats["ongoing_start_local"],
            "ongoing_seconds": stats["ongoing_seconds"],
            "ongoing_hms": stats["ongoing_hms"],
            "today_count": stats["today_count"],
            "today_seconds": stats["today_seconds"],
            "today_hms": stats["today_hms"],
            "last_start": stats["last_start"],
            "last_end": stats["last_end"],
            "last_seconds": stats["last_seconds"],
            "last_hms": stats["last_hms"],
            "last_status": stats["last_status"],
            "last_status_code": stats["last_status_code"],
            "month_count": stats["month_count"],
            "month_seconds": stats["month_seconds"],
            "month_hms": stats["month_hms"],
            "year_count": stats["year_count"],
            "year_seconds": stats["year_seconds"],
            "year_hms": stats["year_hms"],
            "avg_seconds": stats["avg_seconds"],
            "avg_hms": stats["avg_hms"],
            "finished_count": stats["finished_count"],
            "uptime": stats["uptime"],
        }
