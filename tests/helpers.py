"""Shared helpers for Power Outages integration tests (synthetic data only)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.power_outages.const import DOMAIN

GRID = "binary_sensor.synthetic_grid"
BACKUP = "binary_sensor.synthetic_backup"
NOTIFY = "mobile_app_synthetic"


async def setup_monitor(
    hass: HomeAssistant,
    *,
    grid: str = GRID,
    backup: str | None = BACKUP,
    notify: str | None = NOTIFY,
    grid_state: str | None = "on",
    backup_state: str | None = "off",
    notify_service_name: str | None = None,
    register_service: bool = True,
    unique_id: str | None = None,
    extra_states: dict[str, str] | None = None,
    extra_config: dict[str, Any] | None = None,
    minor_version: int = 1,
) -> tuple[MockConfigEntry, list[Any]]:
    """Add entities, register a synthetic notify service and set up the entry."""
    hass.config.time_zone = "Europe/Warsaw"
    if grid_state is not None:
        hass.states.async_set(grid, grid_state)
    if backup is not None and backup_state is not None:
        hass.states.async_set(backup, backup_state)
    for entity_id, value in (extra_states or {}).items():
        hass.states.async_set(entity_id, value)
    calls: list[Any] = []
    if notify and register_service:
        calls = async_mock_service(hass, "notify", notify)
    data = {
        "grid_entity": grid,
        "backup_entity": backup or "",
        "notify_service": notify_service_name
        if notify_service_name is not None
        else (notify or ""),
    }
    data.update(extra_config or {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Power Outages",
        data=data,
        unique_id=unique_id or grid,
        minor_version=minor_version,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry, calls


async def advance(hass: HomeAssistant, freezer: Any, seconds: float) -> None:
    """Advance frozen time and fire due Home Assistant timers."""
    freezer.tick(seconds)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=0.2))
    await hass.async_block_till_done()


async def set_state(hass: HomeAssistant, entity_id: str, state: str) -> None:
    hass.states.async_set(entity_id, state)
    await hass.async_block_till_done()


def history_events(hass: HomeAssistant, count: int | None = None) -> list[dict[str, Any]]:
    state = hass.states.get("sensor.power_outages_history")
    assert state is not None
    events = list(state.attributes.get("events") or [])
    return events if count is None else events[:count]


def calls_by_title(calls: list[Any], title: str) -> list[Any]:
    return [call for call in calls if call.data.get("title") == title]
