"""Config flow, options flow and entity registry tests (synthetic data)."""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.power_outages.const import DOMAIN
from tests.helpers import (
    BACKUP,
    GRID,
    advance,
    history_events,
    set_state,
    setup_monitor,
)

TZ = ZoneInfo("Europe/Warsaw")
FROZEN_UTC = "2026-12-30 12:00:00+00:00"

EXPECTED_SENSORS = {
    "power_source": "sensor.power_outages_power_source",
    "status": "sensor.power_outages_status",
    "current_duration": "sensor.power_outages_current_duration",
    "last_start": "sensor.power_outages_last_start",
    "last_end": "sensor.power_outages_last_end",
    "last_duration": "sensor.power_outages_last_duration",
    "count_today": "sensor.power_outages_count_today",
    "count_month": "sensor.power_outages_count_month",
    "count_year": "sensor.power_outages_count_year",
    "count_total": "sensor.power_outages_count_total",
    "time_today": "sensor.power_outages_time_today",
    "time_month": "sensor.power_outages_time_month",
    "time_year": "sensor.power_outages_time_year",
    "time_total": "sensor.power_outages_time_total",
    "average_duration": "sensor.power_outages_average_duration",
    "uptime_today": "sensor.power_outages_uptime_today",
    "uptime_month": "sensor.power_outages_uptime_month",
    "uptime_year": "sensor.power_outages_uptime_year",
    "battery_runtime": "sensor.power_outages_battery_runtime",
    "history": "sensor.power_outages_history",
}
EXPECTED_BINARY_SENSORS = {
    "ongoing": "binary_sensor.power_outages_ongoing",
    "backup_power": "binary_sensor.power_outages_backup_power",
    "grid_available": "binary_sensor.power_outages_grid_available",
}


async def _start_user_flow(hass: HomeAssistant):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )


async def test_user_flow_creates_entry_and_normalizes_notify(hass: HomeAssistant) -> None:
    hass.config.time_zone = "Europe/Warsaw"
    hass.states.async_set("binary_sensor.example_grid", "on")
    hass.states.async_set("binary_sensor.example_backup", "off")
    result = await _start_user_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    configured = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            "grid_entity": "binary_sensor.example_grid",
            "backup_entity": "binary_sensor.example_backup",
            "notify_service": "notify.mobile_app_example",
        },
    )
    assert configured["type"] is FlowResultType.CREATE_ENTRY
    assert configured["title"] == "Power Outages"
    entry = configured["result"]
    assert entry.data == {
        "grid_entity": "binary_sensor.example_grid",
        "backup_entity": "binary_sensor.example_backup",
        "notify_service": "mobile_app_example",
        "battery_runtime_mode": "disabled",
        "runtime_entity": "",
        "load_power_entity": "",
        "battery_soc_entity": "",
        "battery_capacity_kwh": None,
        "battery_min_soc": None,
        "battery_efficiency": None,
    }
    assert entry.unique_id == "binary_sensor.example_grid"
    await hass.async_block_till_done()
    assert entry.state is config_entries.ConfigEntryState.LOADED
    state = hass.states.get("sensor.power_outages_power_source")
    assert state is not None and state.state == "grid"


async def test_user_flow_allows_optional_fields(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.time_zone = "Europe/Warsaw"
    hass.states.async_set("binary_sensor.only_grid", "on")
    result = await _start_user_flow(hass)
    configured = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={"grid_entity": "binary_sensor.only_grid"},
    )
    assert configured["type"] is FlowResultType.CREATE_ENTRY
    entry = configured["result"]
    assert entry.data == {
        "grid_entity": "binary_sensor.only_grid",
        "backup_entity": "",
        "notify_service": "",
        "battery_runtime_mode": "disabled",
        "runtime_entity": "",
        "load_power_entity": "",
        "battery_soc_entity": "",
        "battery_capacity_kwh": None,
        "battery_min_soc": None,
        "battery_efficiency": None,
    }
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.power_outages_backup_power").state == "unavailable"
    assert hass.states.get("sensor.power_outages_power_source").state == "grid"
    grid_available = hass.states.get("binary_sensor.power_outages_grid_available")
    assert grid_available.state == "on"
    assert grid_available.attributes["device_class"] == "power"
    assert entry.runtime_data.backup_entity is None
    assert entry.runtime_data.notify_service == ""
    # Without a backup confirmation entity the start confirms after 10 s and
    # never waits for the optional 30 s backup window.
    await set_state(hass, "binary_sensor.only_grid", "off")
    await advance(hass, freezer, 10)
    events = history_events(hass)
    assert len(events) == 1
    assert events[0]["start_source"] == "live"
    assert events[0]["start"] == "2026-12-30T13:00:00+01:00"


@pytest.mark.parametrize(
    ("states", "user_input", "field", "error"),
    [
        ({}, {"grid_entity": "binary_sensor.missing"}, "grid_entity", "entity_not_found"),
        (
            {"binary_sensor.bad_state": "25"},
            {"grid_entity": "binary_sensor.bad_state"},
            "grid_entity",
            "invalid_entity_state",
        ),
        (
            {"binary_sensor.g": "on"},
            {"grid_entity": "binary_sensor.g", "backup_entity": "binary_sensor.g"},
            "backup_entity",
            "same_entity",
        ),
        (
            {"binary_sensor.g": "on"},
            {"grid_entity": "binary_sensor.g", "backup_entity": "binary_sensor.missing"},
            "backup_entity",
            "entity_not_found",
        ),
        (
            {"binary_sensor.g": "on", "binary_sensor.b": "3"},
            {"grid_entity": "binary_sensor.g", "backup_entity": "binary_sensor.b"},
            "backup_entity",
            "invalid_entity_state",
        ),
        (
            {"binary_sensor.g": "on"},
            {"grid_entity": "binary_sensor.g", "notify_service": "notify.bad service"},
            "notify_service",
            "invalid_notify_service",
        ),
        (
            {"binary_sensor.g": "on"},
            {"grid_entity": "binary_sensor.g", "notify_service": "notify.a.b"},
            "notify_service",
            "invalid_notify_service",
        ),
    ],
)
async def test_user_flow_validation_errors(
    hass: HomeAssistant, states: dict, user_input: dict, field: str, error: str
) -> None:
    for entity_id, value in states.items():
        hass.states.async_set(entity_id, value)
    result = await _start_user_flow(hass)
    configured = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input=user_input
    )
    assert configured["type"] is FlowResultType.FORM
    assert configured["errors"] == {field: error}
    assert hass.config_entries.async_entries(DOMAIN) == []


async def test_user_flow_rejects_wrong_domain_via_selector(hass: HomeAssistant) -> None:
    from homeassistant.data_entry_flow import InvalidData

    hass.states.async_set("sensor.not_binary", "on")
    result = await _start_user_flow(hass)
    with pytest.raises(InvalidData):
        await hass.config_entries.flow.async_configure(
            result["flow_id"], user_input={"grid_entity": "sensor.not_binary"}
        )
    assert hass.config_entries.async_entries(DOMAIN) == []


async def test_user_flow_rejects_duplicate_grid(hass: HomeAssistant) -> None:
    await setup_monitor(hass)
    result = await _start_user_flow(hass)
    configured = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"grid_entity": GRID}
    )
    assert configured["type"] is FlowResultType.FORM
    assert configured["errors"] == {"grid_entity": "already_configured"}
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1


async def test_entity_ids_unique_ids_and_metadata(hass: HomeAssistant) -> None:
    entry, _calls = await setup_monitor(hass)
    registry = er.async_get(hass)
    entries = {
        entity.entity_id: entity
        for entity in registry.entities.values()
        if entity.config_entry_id == entry.entry_id
    }
    expected = {}
    for key, entity_id in EXPECTED_SENSORS.items():
        expected[entity_id] = ("sensor", key)
    for key, entity_id in EXPECTED_BINARY_SENSORS.items():
        expected[entity_id] = ("binary_sensor", key)
    assert set(entries) == set(expected)
    assert len(entries) == 23
    for entity_id, (platform, key) in expected.items():
        assert entries[entity_id].platform == "power_outages"
        assert entries[entity_id].unique_id == f"{entry.entry_id}_{key}"
        assert entries[entity_id].translation_key == key
        assert (
            registry.async_get_entity_id(platform, "power_outages", f"{entry.entry_id}_{key}")
            == entity_id
        )

    source = hass.states.get("sensor.power_outages_power_source")
    assert source.attributes["device_class"] == "enum"
    assert list(source.attributes["options"]) == ["grid", "battery", "unknown"]
    assert source.attributes["grid_entity"] == GRID
    assert source.attributes["backup_entity"] == BACKUP
    status = hass.states.get("sensor.power_outages_status")
    assert status.attributes["device_class"] == "enum"
    assert list(status.attributes["options"]) == ["none", "ongoing"]
    current = hass.states.get("sensor.power_outages_current_duration")
    assert current.attributes["device_class"] == "duration"
    assert current.attributes["unit_of_measurement"] == "s"
    last_start = hass.states.get("sensor.power_outages_last_start")
    assert last_start.attributes["device_class"] == "timestamp"
    last_end = hass.states.get("sensor.power_outages_last_end")
    assert last_end.attributes["device_class"] == "timestamp"
    uptime = hass.states.get("sensor.power_outages_uptime_today")
    assert uptime.attributes["unit_of_measurement"] == "%"
    assert uptime.attributes["period"] == "today"
    history = hass.states.get("sensor.power_outages_history")
    assert history.attributes["total_events"] == 0
    assert history.attributes["last_events"] == []
    assert history.attributes["uptime"]["available"] is True
    assert "uptime" in history.attributes
    assert "last_events" in history.attributes
    # Legacy entity ids must not be created by the integration.
    for legacy in (
        "sensor.pge_rejestr_awarii",
        "sensor.pge_awaria_zasilania",
        "sensor.pge_zrodlo_zasilania_domu",
        "binary_sensor.pge_awaria_trwa",
    ):
        assert registry.async_get(legacy) is None


async def test_options_flow_reconfigures_entities_and_preserves_history(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.language = "pl"
    entry, old_calls = await setup_monitor(hass)
    # Seed one archived event through the manual service.
    await hass.services.async_call(
        DOMAIN,
        "start_outage",
        {"start": "2026-12-30T09:00:00+00:00"},
        blocking=True,
    )
    await hass.services.async_call(
        DOMAIN,
        "end_outage",
        {"end": "2026-12-30T09:05:00+00:00"},
        blocking=True,
    )
    assert len(history_events(hass)) == 1
    event_id = history_events(hass)[0]["id"]

    new_grid = "binary_sensor.replacement_grid"
    new_backup = "binary_sensor.replacement_backup"
    hass.states.async_set(new_grid, "on")
    hass.states.async_set(new_backup, "off")
    new_calls = async_mock_service(hass, "notify", "replacement_phone")

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"
    configured = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            "grid_entity": new_grid,
            "backup_entity": new_backup,
            "notify_service": "notify.replacement_phone",
        },
    )
    assert configured["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {
        "grid_entity": new_grid,
        "backup_entity": new_backup,
        "notify_service": "replacement_phone",
        "battery_runtime_mode": "disabled",
        "runtime_entity": "",
        "load_power_entity": "",
        "battery_soc_entity": "",
        "battery_capacity_kwh": None,
        "battery_min_soc": None,
        "battery_efficiency": None,
    }
    await hass.async_block_till_done()
    assert entry.state is config_entries.ConfigEntryState.LOADED
    manager = entry.runtime_data
    assert manager.grid_entity == new_grid
    assert manager.backup_entity == new_backup
    assert manager.notify_service == "replacement_phone"
    events = history_events(hass)
    assert len(events) == 1
    assert events[0]["id"] == event_id
    assert hass.states.get("sensor.power_outages_count_total").state == "1"

    # Old grid entity is no longer watched; changes there must not create events.
    await advance(hass, freezer, 5)
    await set_state(hass, GRID, "off")
    await advance(hass, freezer, 15)
    assert len(history_events(hass)) == 1
    assert old_calls == []

    # New grid and backup are active and notify through the new service.
    await set_state(hass, new_grid, "off")
    assert len(new_calls) == 1
    assert new_calls[0].data["title"] == "⚡ ZANIK ZASILANIA"
    await set_state(hass, new_backup, "on")
    await advance(hass, freezer, 10)
    events = history_events(hass)
    assert len(events) == 2
    assert events[0]["status"] == "ongoing"
    assert events[0]["start"] == "2026-12-30T13:00:20+01:00"
    assert _state_datetime(hass, "sensor.power_outages_last_start") == datetime(
        2026, 12, 30, 13, 0, 20, tzinfo=TZ
    )


def _state_datetime(hass: HomeAssistant, entity_id: str) -> datetime:
    state = hass.states.get(entity_id)
    assert state is not None
    from homeassistant.util import dt as dt_util

    parsed = dt_util.parse_datetime(state.state)
    assert parsed is not None
    return parsed.astimezone(TZ)


async def test_options_flow_validation_keeps_previous_options(hass: HomeAssistant) -> None:
    entry, _calls = await setup_monitor(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    invalid = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            "grid_entity": GRID,
            "backup_entity": GRID,
            "notify_service": "bad service",
        },
    )
    assert invalid["type"] is FlowResultType.FORM
    assert invalid["errors"] == {
        "backup_entity": "same_entity",
        "notify_service": "invalid_notify_service",
    }
    assert entry.options == {}
    assert entry.runtime_data.grid_entity == GRID


async def test_options_flow_rejects_grid_of_another_entry(hass: HomeAssistant) -> None:
    entry_a, _ = await setup_monitor(hass, grid=GRID, backup=BACKUP, notify=None)
    hass.states.async_set("binary_sensor.other_grid", "on")
    entry_b = MockConfigEntry(
        domain=DOMAIN,
        title="Power Outages",
        data={
            "grid_entity": "binary_sensor.other_grid",
            "backup_entity": "",
            "notify_service": "",
        },
        unique_id="binary_sensor.other_grid",
    )
    entry_b.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry_b.entry_id)
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_init(entry_a.entry_id)
    invalid = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={"grid_entity": "binary_sensor.other_grid"},
    )
    assert invalid["type"] is FlowResultType.FORM
    assert invalid["errors"] == {"grid_entity": "already_configured"}
    assert entry_a.runtime_data.grid_entity == GRID


async def test_multiple_entries_can_be_monitored_independently(hass: HomeAssistant) -> None:
    hass.config.time_zone = "Europe/Warsaw"
    entry_a, _ = await setup_monitor(
        hass, grid="binary_sensor.grid_a", backup=None, notify=None, unique_id="a"
    )
    hass.states.async_set("binary_sensor.grid_b", "on")
    entry_b = MockConfigEntry(
        domain=DOMAIN,
        title="Power Outages",
        data={"grid_entity": "binary_sensor.grid_b", "backup_entity": "", "notify_service": ""},
        unique_id="b",
    )
    entry_b.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry_b.entry_id)
    await hass.async_block_till_done()
    assert entry_a.runtime_data is not entry_b.runtime_data
    assert entry_a.runtime_data.grid_entity == "binary_sensor.grid_a"
    assert entry_b.runtime_data.grid_entity == "binary_sensor.grid_b"
    # Service without entry_id is ambiguous when two entries are loaded.
    from homeassistant.exceptions import ServiceValidationError

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "start_outage", {}, blocking=True)
    result = await hass.services.async_call(
        DOMAIN,
        "start_outage",
        {"entry_id": entry_b.entry_id, "start": "2026-12-30T10:00:00+00:00"},
        blocking=True,
        return_response=True,
    )
    assert result["action"] == "started"
    assert entry_b.runtime_data.ongoing is True
    assert entry_a.runtime_data.ongoing is False
    assert timedelta(seconds=0) == timedelta(0)
