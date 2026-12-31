"""Battery hold-up time: pure estimation rules and integration sensor behaviour."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.power_outages import runtime
from custom_components.power_outages.const import DOMAIN
from custom_components.power_outages.sensor import PowerOutagesBatteryRuntimeSensor
from tests.helpers import (
    BACKUP,
    GRID,
    advance,
    history_events,
    setup_monitor,
)

RUNTIME_SENSOR = "sensor.power_outages_battery_runtime"
RUNTIME_ENTITY = "sensor.synthetic_house_runtime"
LOAD_ENTITY = "sensor.synthetic_house_load"
SOC_ENTITY = "sensor.synthetic_battery_soc"


def _set_sensor(
    hass: HomeAssistant, entity_id: str, value: Any, unit: str | None, **attributes: Any
) -> None:
    attrs = dict(attributes)
    if unit is not None:
        attrs["unit_of_measurement"] = unit
    hass.states.async_set(entity_id, str(value), attrs)


def _runtime_state(hass: HomeAssistant):
    state = hass.states.get(RUNTIME_SENSOR)
    assert state is not None
    return state


async def _update_sensor(
    hass: HomeAssistant, entity_id: str, value: Any, unit: str | None, **attributes: Any
) -> None:
    _set_sensor(hass, entity_id, value, unit, **attributes)
    await hass.async_block_till_done()


# ---------------------------------------------------------------------------
# Pure helpers
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "unit", "seconds"),
    [
        ("3600", "s", 3600),
        ("48", "min", 2880),
        ("1.5", "h", 5400),
        ("2", "d", 172800),
        (30, "min", 1800),
    ],
)
def test_runtime_entity_units_convert_to_seconds(value, unit, seconds) -> None:
    assert runtime.runtime_from_entity(value, unit) == (seconds, runtime.RUNTIME_STATUS_OK)


@pytest.mark.parametrize(
    ("value", "unit", "status"),
    [
        ("48", "W", runtime.RUNTIME_STATUS_INVALID_UNIT),
        ("48", None, runtime.RUNTIME_STATUS_INVALID_UNIT),
        ("48", "", runtime.RUNTIME_STATUS_INVALID_UNIT),
        ("-5", "min", runtime.RUNTIME_STATUS_INVALID_VALUE),
        ("unknown", "min", runtime.RUNTIME_STATUS_UNAVAILABLE),
        ("unavailable", "min", runtime.RUNTIME_STATUS_UNAVAILABLE),
        ("", "min", runtime.RUNTIME_STATUS_UNAVAILABLE),
        ("abc", "min", runtime.RUNTIME_STATUS_UNAVAILABLE),
        (None, "min", runtime.RUNTIME_STATUS_UNAVAILABLE),
    ],
)
def test_runtime_entity_rejects_untrusted_values(value, unit, status) -> None:
    assert runtime.runtime_from_entity(value, unit) == (None, status)


def test_estimate_uses_capacity_soc_and_load() -> None:
    result = runtime.estimate_runtime(
        load_value="2000",
        load_unit="W",
        soc_value="80",
        soc_unit="%",
        capacity_kwh=16,
    )
    assert result["status"] == runtime.RUNTIME_STATUS_OK
    assert result["available_energy_wh"] == pytest.approx(12800.0)
    assert result["value"] == 23040  # 6.4 h


def test_estimate_subtracts_reserve() -> None:
    result = runtime.estimate_runtime(
        load_value="2000",
        load_unit="W",
        soc_value="80",
        soc_unit="%",
        capacity_kwh=16,
        min_soc_percent=10,
    )
    assert result["status"] == runtime.RUNTIME_STATUS_OK
    assert result["available_energy_wh"] == pytest.approx(11200.0)
    assert result["value"] == 20160  # 5.6 h
    # Example from the specification formats as 05:36:00.
    hours, rem = divmod(result["value"], 3600)
    minutes, seconds = divmod(rem, 60)
    assert f"{hours:02d}:{minutes:02d}:{seconds:02d}" == "05:36:00"


def test_estimate_applies_conversion_efficiency() -> None:
    result = runtime.estimate_runtime(
        load_value="2000",
        load_unit="W",
        soc_value="80",
        soc_unit="%",
        capacity_kwh=16,
        min_soc_percent=10,
        efficiency_percent=90,
    )
    assert result["status"] == runtime.RUNTIME_STATUS_OK
    assert result["available_energy_wh"] == pytest.approx(10080.0)
    assert result["value"] == 18144


def test_estimate_accepts_kilowatts() -> None:
    watts = runtime.estimate_runtime(
        load_value="2000", load_unit="W", soc_value="80", soc_unit="%", capacity_kwh=16
    )
    kilowatts = runtime.estimate_runtime(
        load_value="2", load_unit="kW", soc_value="80", soc_unit="%", capacity_kwh=16
    )
    assert watts["value"] == kilowatts["value"] == 23040
    assert kilowatts["load_power_w"] == pytest.approx(2000.0)


def test_estimate_rounds_to_whole_seconds() -> None:
    result = runtime.estimate_runtime(
        load_value="1234", load_unit="W", soc_value="33", soc_unit="%", capacity_kwh=10
    )
    assert result["status"] == runtime.RUNTIME_STATUS_OK
    assert result["value"] == round(3300 / 1234 * 3600)


def test_estimate_clamps_soc_below_reserve_to_zero() -> None:
    floor = runtime.estimate_runtime(
        load_value="1000",
        load_unit="W",
        soc_value="5",
        soc_unit="%",
        capacity_kwh=10,
        min_soc_percent=10,
    )
    assert floor["status"] == runtime.RUNTIME_STATUS_OK
    assert floor["available_energy_wh"] == pytest.approx(0.0)
    assert floor["value"] == 0
    exact = runtime.estimate_runtime(
        load_value="1000",
        load_unit="W",
        soc_value="10",
        soc_unit="%",
        capacity_kwh=10,
        min_soc_percent=10,
    )
    assert exact["value"] == 0


@pytest.mark.parametrize(
    ("overrides", "status"),
    [
        ({"load_value": "0"}, runtime.RUNTIME_STATUS_NO_LOAD),
        ({"load_value": "0.0", "load_unit": "kW"}, runtime.RUNTIME_STATUS_NO_LOAD),
        ({"load_value": "-10"}, runtime.RUNTIME_STATUS_INVALID_VALUE),
        ({"load_value": "50", "load_unit": "%"}, runtime.RUNTIME_STATUS_INVALID_UNIT),
        ({"load_value": "10", "load_unit": None}, runtime.RUNTIME_STATUS_INVALID_UNIT),
        ({"load_value": "unknown"}, runtime.RUNTIME_STATUS_UNAVAILABLE),
        ({"load_value": "unavailable"}, runtime.RUNTIME_STATUS_UNAVAILABLE),
        ({"load_value": "n/a"}, runtime.RUNTIME_STATUS_UNAVAILABLE),
        ({"soc_value": "unknown"}, runtime.RUNTIME_STATUS_UNAVAILABLE),
        ({"soc_value": "unavailable"}, runtime.RUNTIME_STATUS_UNAVAILABLE),
        ({"soc_value": "80", "soc_unit": "W"}, runtime.RUNTIME_STATUS_INVALID_UNIT),
        ({"soc_value": "-1"}, runtime.RUNTIME_STATUS_INVALID_VALUE),
        ({"soc_value": "101"}, runtime.RUNTIME_STATUS_INVALID_VALUE),
        ({"capacity_kwh": None}, runtime.RUNTIME_STATUS_NOT_CONFIGURED),
        ({"capacity_kwh": 0}, runtime.RUNTIME_STATUS_INVALID_VALUE),
        ({"capacity_kwh": -16}, runtime.RUNTIME_STATUS_INVALID_VALUE),
        ({"min_soc_percent": -1}, runtime.RUNTIME_STATUS_INVALID_VALUE),
        ({"min_soc_percent": 101}, runtime.RUNTIME_STATUS_INVALID_VALUE),
        ({"efficiency_percent": 0}, runtime.RUNTIME_STATUS_INVALID_VALUE),
        ({"efficiency_percent": 101}, runtime.RUNTIME_STATUS_INVALID_VALUE),
    ],
)
def test_estimate_returns_no_value_for_untrusted_inputs(
    overrides: dict[str, Any], status: str
) -> None:
    inputs: dict[str, Any] = {
        "load_value": "2000",
        "load_unit": "W",
        "soc_value": "80",
        "soc_unit": "%",
        "capacity_kwh": 16,
        "min_soc_percent": None,
        "efficiency_percent": None,
    }
    inputs.update(overrides)
    result = runtime.estimate_runtime(**inputs)
    assert result["value"] is None
    assert result["status"] == status


# ---------------------------------------------------------------------------
# Integration sensor: existing runtime sensor
# ---------------------------------------------------------------------------


async def test_sensor_is_unavailable_without_runtime_configuration(hass: HomeAssistant) -> None:
    entry, _calls = await setup_monitor(hass)
    state = _runtime_state(hass)
    assert state.state == "unknown"
    assert state.attributes["device_class"] == "duration"
    assert state.attributes["unit_of_measurement"] == "s"
    assert state.attributes["status"] == "not_configured"
    assert state.attributes["source"] == "none"
    assert state.attributes["estimate"] is False
    registry_entry = er.async_get(hass).async_get(RUNTIME_SENSOR)
    assert registry_entry is not None
    assert registry_entry.unique_id == f"{entry.entry_id}_battery_runtime"
    assert registry_entry.translation_key == "battery_runtime"
    assert registry_entry.platform == "power_outages"


async def test_existing_runtime_sensor_is_used_and_converted(hass: HomeAssistant) -> None:
    hass.states.async_set(RUNTIME_ENTITY, "48", {"unit_of_measurement": "min"})
    await setup_monitor(hass, extra_config={"runtime_entity": RUNTIME_ENTITY})
    state = _runtime_state(hass)
    assert state.state == "2880"
    assert state.attributes["source"] == "runtime_entity"
    assert state.attributes["status"] == "ok"
    assert state.attributes["estimate"] is False
    assert state.attributes["runtime_entity"] == RUNTIME_ENTITY
    assert "load_power_entity" not in state.attributes

    # The sensor updates when the existing runtime sensor changes.
    await _update_sensor(hass, RUNTIME_ENTITY, "30", "min")
    assert _runtime_state(hass).state == "1800"

    await _update_sensor(hass, RUNTIME_ENTITY, "unknown", "min")
    state = _runtime_state(hass)
    assert state.state == "unknown"
    assert state.attributes["status"] == "unavailable"
    assert state.attributes["source"] == "runtime_entity"

    await _update_sensor(hass, RUNTIME_ENTITY, "1", "W")
    state = _runtime_state(hass)
    assert state.state == "unknown"
    assert state.attributes["status"] == "invalid_unit"

    await _update_sensor(hass, RUNTIME_ENTITY, "-1", "h")
    state = _runtime_state(hass)
    assert state.state == "unknown"
    assert state.attributes["status"] == "invalid_value"


async def test_existing_runtime_sensor_has_priority_over_estimate(hass: HomeAssistant) -> None:
    hass.states.async_set(RUNTIME_ENTITY, "60", {"unit_of_measurement": "min"})
    _set_sensor(hass, LOAD_ENTITY, "2000", "W")
    _set_sensor(hass, SOC_ENTITY, "80", "%")
    await setup_monitor(
        hass,
        extra_config={
            "runtime_entity": RUNTIME_ENTITY,
            "load_power_entity": LOAD_ENTITY,
            "battery_soc_entity": SOC_ENTITY,
            "battery_capacity_kwh": 16.0,
        },
    )
    assert _runtime_state(hass).state == "3600"
    await _update_sensor(hass, LOAD_ENTITY, "500", "W")
    state = _runtime_state(hass)
    assert state.state == "3600"
    assert state.attributes["source"] == "runtime_entity"
    assert state.attributes["estimate"] is False


# ---------------------------------------------------------------------------
# Integration sensor: computed estimate
# ---------------------------------------------------------------------------


async def test_estimate_updates_with_load_and_soc(hass: HomeAssistant) -> None:
    _set_sensor(hass, LOAD_ENTITY, "2", "kW")
    _set_sensor(hass, SOC_ENTITY, "80", "%")
    await setup_monitor(
        hass,
        extra_config={
            "load_power_entity": LOAD_ENTITY,
            "battery_soc_entity": SOC_ENTITY,
            "battery_capacity_kwh": 16.0,
            "battery_min_soc": 10.0,
            "battery_efficiency": 100.0,
        },
    )
    state = _runtime_state(hass)
    assert state.state == "20160"
    assert state.attributes["source"] == "estimate"
    assert state.attributes["estimate"] is True
    assert state.attributes["status"] == "ok"
    assert state.attributes["load_power_w"] == pytest.approx(2000.0)
    assert state.attributes["soc_percent"] == pytest.approx(80.0)
    assert state.attributes["available_energy_wh"] == pytest.approx(11200.0)
    assert state.attributes["capacity_kwh"] == pytest.approx(16.0)
    assert state.attributes["min_soc_percent"] == pytest.approx(10.0)
    assert state.attributes["efficiency_percent"] == pytest.approx(100.0)
    assert state.attributes["battery_soc_entity"] == SOC_ENTITY

    # Load change in watts.
    await _update_sensor(hass, LOAD_ENTITY, "1500", "W")
    assert _runtime_state(hass).state == "26880"  # 11.2 kWh / 1.5 kW = 7.4667 h

    # SOC change.
    await _update_sensor(hass, SOC_ENTITY, "50", "%")
    assert _runtime_state(hass).state == "15360"  # 6.4 kWh / 1.5 kW = 4.2667 h


async def test_estimate_applies_configured_efficiency_and_defaults(hass: HomeAssistant) -> None:
    _set_sensor(hass, LOAD_ENTITY, "2000", "W")
    _set_sensor(hass, SOC_ENTITY, "80", "%")
    await setup_monitor(
        hass,
        extra_config={
            "load_power_entity": LOAD_ENTITY,
            "battery_soc_entity": SOC_ENTITY,
            "battery_capacity_kwh": 16.0,
            "battery_efficiency": 90.0,
        },
    )
    state = _runtime_state(hass)
    assert state.state == "20736"  # 12.8 kWh * 0.9 / 2 kW = 5.76 h
    assert state.attributes["min_soc_percent"] == pytest.approx(0.0)
    assert state.attributes["efficiency_percent"] == pytest.approx(90.0)


@pytest.mark.parametrize(
    ("load_value", "load_unit", "soc_value", "soc_unit", "status"),
    [
        ("0", "W", "80", "%", runtime.RUNTIME_STATUS_NO_LOAD),
        ("0", "kW", "80", "%", runtime.RUNTIME_STATUS_NO_LOAD),
        ("unknown", "W", "80", "%", runtime.RUNTIME_STATUS_UNAVAILABLE),
        ("unavailable", "W", "80", "%", runtime.RUNTIME_STATUS_UNAVAILABLE),
        ("2000", "W", "unavailable", "%", runtime.RUNTIME_STATUS_UNAVAILABLE),
        ("2000", "W", "unknown", "%", runtime.RUNTIME_STATUS_UNAVAILABLE),
        ("-100", "W", "80", "%", runtime.RUNTIME_STATUS_INVALID_VALUE),
        ("80", "%", "80", "%", runtime.RUNTIME_STATUS_INVALID_UNIT),
        ("2000", "W", "80", "W", runtime.RUNTIME_STATUS_INVALID_UNIT),
        ("2000", "W", "-1", "%", runtime.RUNTIME_STATUS_INVALID_VALUE),
        ("2000", "W", "101", "%", runtime.RUNTIME_STATUS_INVALID_VALUE),
    ],
)
async def test_estimate_handles_missing_and_invalid_inputs(
    hass: HomeAssistant,
    load_value: str,
    load_unit: str,
    soc_value: str,
    soc_unit: str,
    status: str,
) -> None:
    _set_sensor(hass, LOAD_ENTITY, load_value, load_unit)
    _set_sensor(hass, SOC_ENTITY, soc_value, soc_unit)
    await setup_monitor(
        hass,
        extra_config={
            "load_power_entity": LOAD_ENTITY,
            "battery_soc_entity": SOC_ENTITY,
            "battery_capacity_kwh": 16.0,
        },
    )
    state = _runtime_state(hass)
    assert state.state == "unknown"
    assert state.attributes["status"] == status
    assert state.attributes["source"] == "estimate"
    assert state.attributes["estimate"] is True


async def test_missing_capacity_keeps_sensor_unavailable(hass: HomeAssistant) -> None:
    _set_sensor(hass, LOAD_ENTITY, "2000", "W")
    _set_sensor(hass, SOC_ENTITY, "80", "%")
    await setup_monitor(
        hass,
        extra_config={
            "load_power_entity": LOAD_ENTITY,
            "battery_soc_entity": SOC_ENTITY,
        },
    )
    state = _runtime_state(hass)
    assert state.state == "unknown"
    assert state.attributes["status"] == "not_configured"


async def test_missing_soc_entity_state_keeps_sensor_unavailable(hass: HomeAssistant) -> None:
    _set_sensor(hass, LOAD_ENTITY, "2000", "W")
    await setup_monitor(
        hass,
        extra_config={
            "load_power_entity": LOAD_ENTITY,
            "battery_soc_entity": SOC_ENTITY,
            "battery_capacity_kwh": 16.0,
        },
    )
    state = _runtime_state(hass)
    assert state.state == "unknown"
    assert state.attributes["status"] == runtime.RUNTIME_STATUS_UNAVAILABLE
    assert state.attributes["source"] == "estimate"


async def test_runtime_input_changes_do_not_touch_detection_or_archive(
    hass: HomeAssistant, freezer
) -> None:
    hass.config.language = "en"
    _set_sensor(hass, LOAD_ENTITY, "2000", "W")
    _set_sensor(hass, SOC_ENTITY, "80", "%")
    entry, calls = await setup_monitor(
        hass,
        extra_config={
            "load_power_entity": LOAD_ENTITY,
            "battery_soc_entity": SOC_ENTITY,
            "battery_capacity_kwh": 16.0,
        },
    )
    assert _runtime_state(hass).state == "23040"
    await _update_sensor(hass, SOC_ENTITY, "60", "%")
    await _update_sensor(hass, LOAD_ENTITY, "1000", "W")
    assert _runtime_state(hass).state == "34560"
    assert history_events(hass) == []
    assert calls == []
    assert entry.runtime_data.ongoing is False

    # Outage detection still reacts only to the grid sensor.
    hass.states.async_set(GRID, "off")
    await hass.async_block_till_done()
    assert len(calls) == 1
    assert "POWER OUTAGE" in calls[0].data["title"]
    hass.states.async_set(BACKUP, "on")
    await hass.async_block_till_done()
    await advance(hass, freezer, 10)
    events = history_events(hass)
    assert len(events) == 1 and events[0]["status"] == "ongoing"
    assert _runtime_state(hass).state == "34560"


async def test_runtime_sensor_uses_the_existing_update_mechanism(hass: HomeAssistant) -> None:
    _set_sensor(hass, LOAD_ENTITY, "2000", "W")
    _set_sensor(hass, SOC_ENTITY, "80", "%")
    entry, _calls = await setup_monitor(
        hass,
        extra_config={
            "load_power_entity": LOAD_ENTITY,
            "battery_soc_entity": SOC_ENTITY,
            "battery_capacity_kwh": 16.0,
        },
    )
    from homeassistant.helpers.entity_component import DATA_INSTANCES

    component = hass.data[DATA_INSTANCES]["sensor"]
    sensor_entity = next(
        entity for entity in component.entities if entity.entity_id == RUNTIME_SENSOR
    )
    assert isinstance(sensor_entity, PowerOutagesBatteryRuntimeSensor)
    assert sensor_entity.should_poll is False
    registry = er.async_get(hass)
    runtime_entities = [
        item
        for item in registry.entities.values()
        if item.config_entry_id == entry.entry_id and item.platform == "power_outages"
    ]
    # The integration exposes exactly one runtime entity; it does not duplicate inputs.
    assert sum(1 for item in runtime_entities if item.unique_id.endswith("_battery_runtime")) == 1
    before = _runtime_state(hass).state
    await _update_sensor(hass, SOC_ENTITY, "70", "%")
    assert _runtime_state(hass).state != before


# ---------------------------------------------------------------------------
# Config flow, options flow and migration
# ---------------------------------------------------------------------------


async def test_user_flow_stores_battery_runtime_configuration(hass: HomeAssistant) -> None:
    hass.config.time_zone = "Europe/Warsaw"
    hass.states.async_set("binary_sensor.flow_grid", "on")
    hass.states.async_set(LOAD_ENTITY, "2000", {"unit_of_measurement": "W"})
    hass.states.async_set(SOC_ENTITY, "80", {"unit_of_measurement": "%"})
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    configured = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            "grid_entity": "binary_sensor.flow_grid",
            "load_power_entity": LOAD_ENTITY,
            "battery_soc_entity": SOC_ENTITY,
            "battery_capacity_kwh": 16,
            "battery_min_soc": 10,
            "battery_efficiency": 90,
        },
    )
    assert configured["type"] is FlowResultType.CREATE_ENTRY
    assert configured["result"].data == {
        "grid_entity": "binary_sensor.flow_grid",
        "backup_entity": "",
        "notify_service": "",
        "runtime_entity": "",
        "load_power_entity": LOAD_ENTITY,
        "battery_soc_entity": SOC_ENTITY,
        "battery_capacity_kwh": 16.0,
        "battery_min_soc": 10.0,
        "battery_efficiency": 90.0,
    }
    await hass.async_block_till_done()
    # 12.8 kWh * 0.9 - reserve 10 % = 10.08 kWh at 2 kW = 5.04 h.
    assert _runtime_state(hass).state == "18144"


@pytest.mark.parametrize(
    ("states", "user_input", "field", "error"),
    [
        (
            {"sensor.runtime_missing": None},
            {"runtime_entity": "sensor.runtime_missing"},
            "runtime_entity",
            "entity_not_found",
        ),
        (
            {"sensor.runtime_wrong_unit": ("48", {"unit_of_measurement": "W"})},
            {"runtime_entity": "sensor.runtime_wrong_unit"},
            "runtime_entity",
            "invalid_unit",
        ),
        (
            {"sensor.runtime_text": ("n/a", {"unit_of_measurement": "min"})},
            {"runtime_entity": "sensor.runtime_text"},
            "runtime_entity",
            "invalid_value",
        ),
        (
            {"sensor.runtime_negative": ("-5", {"unit_of_measurement": "min"})},
            {"runtime_entity": "sensor.runtime_negative"},
            "runtime_entity",
            "invalid_value",
        ),
        (
            {"sensor.load_wrong_unit": ("10", {"unit_of_measurement": "%"})},
            {"load_power_entity": "sensor.load_wrong_unit"},
            "load_power_entity",
            "invalid_unit",
        ),
        (
            {"sensor.soc_wrong_unit": ("80", {"unit_of_measurement": "W"})},
            {"battery_soc_entity": "sensor.soc_wrong_unit"},
            "battery_soc_entity",
            "invalid_unit",
        ),
        ({}, {"battery_capacity_kwh": 0}, "battery_capacity_kwh", "invalid_capacity"),
        ({}, {"battery_capacity_kwh": 1001}, "battery_capacity_kwh", "invalid_capacity"),
        ({}, {"battery_min_soc": -1}, "battery_min_soc", "invalid_min_soc"),
        ({}, {"battery_min_soc": 101}, "battery_min_soc", "invalid_min_soc"),
        ({}, {"battery_efficiency": 0}, "battery_efficiency", "invalid_efficiency"),
        ({}, {"battery_efficiency": 101}, "battery_efficiency", "invalid_efficiency"),
    ],
)
async def test_user_flow_validates_battery_runtime_inputs(
    hass: HomeAssistant,
    states: dict[str, Any],
    user_input: dict[str, Any],
    field: str,
    error: str,
) -> None:
    hass.states.async_set("binary_sensor.flow_grid", "on")
    for entity_id, payload in states.items():
        if payload is None:
            hass.states.async_remove(entity_id)
        else:
            value, attributes = payload
            hass.states.async_set(entity_id, value, attributes)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    payload = {"grid_entity": "binary_sensor.flow_grid", **user_input}
    configured = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input=payload
    )
    assert configured["type"] is FlowResultType.FORM
    assert configured["errors"] == {field: error}
    assert hass.config_entries.async_entries(DOMAIN) == []


async def test_user_flow_accepts_missing_entity_states_for_runtime_inputs(
    hass: HomeAssistant,
) -> None:
    hass.states.async_set("binary_sensor.flow_grid", "on")
    hass.states.async_set(RUNTIME_ENTITY, "unknown", {"unit_of_measurement": "min"})
    hass.states.async_set(LOAD_ENTITY, "unavailable", {"unit_of_measurement": "W"})
    hass.states.async_set(SOC_ENTITY, "unavailable", {"unit_of_measurement": "%"})
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    configured = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            "grid_entity": "binary_sensor.flow_grid",
            "load_power_entity": LOAD_ENTITY,
            "battery_soc_entity": SOC_ENTITY,
            "battery_capacity_kwh": 16,
        },
    )
    assert configured["type"] is FlowResultType.CREATE_ENTRY


async def test_options_flow_changes_load_entity_without_readding_integration(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to("2026-12-30 12:00:00+00:00")
    hass.config.language = "pl"
    _set_sensor(hass, LOAD_ENTITY, "2000", "W")
    _set_sensor(hass, "sensor.replacement_load", "1000", "W")
    _set_sensor(hass, SOC_ENTITY, "80", "%")
    entry, _calls = await setup_monitor(
        hass,
        extra_config={
            "load_power_entity": LOAD_ENTITY,
            "battery_soc_entity": SOC_ENTITY,
            "battery_capacity_kwh": 16.0,
        },
    )
    assert _runtime_state(hass).state == "23040"
    await hass.services.async_call(
        DOMAIN, "start_outage", {"start": "2026-12-30T09:00:00+00:00"}, blocking=True
    )
    await hass.services.async_call(
        DOMAIN, "end_outage", {"end": "2026-12-30T09:05:00+00:00"}, blocking=True
    )
    event_id = history_events(hass)[0]["id"]

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    configured = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            "grid_entity": GRID,
            "backup_entity": BACKUP,
            "notify_service": "",
            "load_power_entity": "sensor.replacement_load",
            "battery_soc_entity": SOC_ENTITY,
            "battery_capacity_kwh": 16,
        },
    )
    assert configured["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.state is config_entries.ConfigEntryState.LOADED
    assert entry.runtime_data.load_power_entity == "sensor.replacement_load"
    assert entry.runtime_data.battery_capacity_kwh == pytest.approx(16.0)
    assert _runtime_state(hass).state == "46080"  # 12.8 kWh / 1 kW = 12.8 h
    events = history_events(hass)
    assert len(events) == 1 and events[0]["id"] == event_id
    # Switching to an existing runtime sensor keeps working through Options Flow.
    hass.states.async_set(RUNTIME_ENTITY, "48", {"unit_of_measurement": "min"})
    result = await hass.config_entries.options.async_init(entry.entry_id)
    configured = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            "grid_entity": GRID,
            "backup_entity": BACKUP,
            "notify_service": "",
            "runtime_entity": RUNTIME_ENTITY,
            "load_power_entity": "sensor.replacement_load",
            "battery_soc_entity": SOC_ENTITY,
            "battery_capacity_kwh": 16,
        },
    )
    assert configured["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    state = _runtime_state(hass)
    assert state.state == "2880"
    assert state.attributes["source"] == "runtime_entity"
    assert len(history_events(hass)) == 1


async def test_options_flow_validation_preserves_previous_runtime_options(
    hass: HomeAssistant,
) -> None:
    _set_sensor(hass, LOAD_ENTITY, "2000", "W")
    _set_sensor(hass, SOC_ENTITY, "80", "%")
    entry, _calls = await setup_monitor(
        hass,
        extra_config={
            "load_power_entity": LOAD_ENTITY,
            "battery_soc_entity": SOC_ENTITY,
            "battery_capacity_kwh": 16.0,
        },
    )
    result = await hass.config_entries.options.async_init(entry.entry_id)
    invalid = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            "grid_entity": GRID,
            "battery_capacity_kwh": -4,
            "battery_efficiency": 150,
        },
    )
    assert invalid["type"] is FlowResultType.FORM
    assert invalid["errors"] == {
        "battery_capacity_kwh": "invalid_capacity",
        "battery_efficiency": "invalid_efficiency",
    }
    assert entry.options == {}
    assert entry.runtime_data.battery_capacity_kwh == pytest.approx(16.0)
    assert entry.runtime_data.load_power_entity == LOAD_ENTITY


async def test_migration_backfills_runtime_defaults_for_existing_entries(
    hass: HomeAssistant,
) -> None:
    hass.config.time_zone = "Europe/Warsaw"
    hass.states.async_set(GRID, "on")
    hass.states.async_set(BACKUP, "off")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Power Outages",
        data={"grid_entity": GRID, "backup_entity": BACKUP, "notify_service": ""},
        unique_id=GRID,
        version=1,
        minor_version=1,
    )
    entry.add_to_hass(hass)
    assert entry.version == 1 and entry.minor_version == 1
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.version == 1
    assert entry.minor_version == 2
    assert entry.data == {
        "grid_entity": GRID,
        "backup_entity": BACKUP,
        "notify_service": "",
        "runtime_entity": "",
        "load_power_entity": "",
        "battery_soc_entity": "",
        "battery_capacity_kwh": None,
        "battery_min_soc": None,
        "battery_efficiency": None,
    }
    assert entry.state is config_entries.ConfigEntryState.LOADED
    assert hass.states.get("sensor.power_outages_power_source").state == "grid"
    state = _runtime_state(hass)
    assert state.state == "unknown"
    assert state.attributes["status"] == "not_configured"
