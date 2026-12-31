"""Battery hold-up time: pure estimation rules and integration sensor behaviour."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.power_outages import discovery, runtime
from custom_components.power_outages.const import (
    CONF_BATTERY_CAPACITY_KWH,
    CONF_BATTERY_EFFICIENCY,
    CONF_BATTERY_MIN_SOC,
    CONF_BATTERY_RUNTIME_MODE,
    CONF_BATTERY_SOC_ENTITY,
    CONF_LOAD_POWER_ENTITY,
    CONF_RUNTIME_ENTITY,
    DOMAIN,
)
from custom_components.power_outages.diagnostics import async_get_config_entry_diagnostics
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


def test_estimate_rejects_soc_below_reserve_and_allows_equal() -> None:
    below = runtime.estimate_runtime(
        load_value="1000",
        load_unit="W",
        soc_value="5",
        soc_unit="%",
        capacity_kwh=10,
        min_soc_percent=10,
    )
    assert below["status"] == runtime.RUNTIME_STATUS_SOC_BELOW_MIN
    assert below["value"] is None
    exact = runtime.estimate_runtime(
        load_value="1000",
        load_unit="W",
        soc_value="10",
        soc_unit="%",
        capacity_kwh=10,
        min_soc_percent=10,
    )
    assert exact["status"] == runtime.RUNTIME_STATUS_OK
    assert exact["available_energy_wh"] == pytest.approx(0.0)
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
        ({"soc_value": "5", "min_soc_percent": 10}, runtime.RUNTIME_STATUS_SOC_BELOW_MIN),
        ({"capacity_kwh": None}, runtime.RUNTIME_STATUS_NOT_CONFIGURED),
        ({"capacity_kwh": 0}, runtime.RUNTIME_STATUS_INVALID_CAPACITY),
        ({"capacity_kwh": -16}, runtime.RUNTIME_STATUS_INVALID_CAPACITY),
        ({"min_soc_percent": -1}, runtime.RUNTIME_STATUS_INVALID_MIN_SOC),
        ({"min_soc_percent": 101}, runtime.RUNTIME_STATUS_INVALID_MIN_SOC),
        ({"efficiency_percent": 0}, runtime.RUNTIME_STATUS_INVALID_EFFICIENCY),
        ({"efficiency_percent": 101}, runtime.RUNTIME_STATUS_INVALID_EFFICIENCY),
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


async def test_sensor_is_disabled_without_runtime_configuration(hass: HomeAssistant) -> None:
    entry, _calls = await setup_monitor(hass)
    state = _runtime_state(hass)
    assert state.state == "unknown"
    assert state.attributes["device_class"] == "duration"
    assert state.attributes["unit_of_measurement"] == "s"
    assert state.attributes["status"] == "disabled"
    assert state.attributes["mode"] == "disabled"
    assert state.attributes["enabled"] is False
    assert state.attributes["source"] == "none"
    assert state.attributes["estimate"] is False
    registry_entry = er.async_get(hass).async_get(RUNTIME_SENSOR)
    assert registry_entry is not None
    assert registry_entry.unique_id == f"{entry.entry_id}_battery_runtime"
    assert registry_entry.translation_key == "battery_runtime"
    assert registry_entry.platform == "power_outages"
    manager = entry.runtime_data
    assert manager.battery_runtime_mode == "disabled"
    assert manager._runtime_entities == []
    assert manager._unsub_runtime_states is None
    assert manager._unsub_runtime_stale is None


async def test_disabled_mode_does_no_runtime_work_or_logging(
    hass: HomeAssistant, monkeypatch, caplog
) -> None:
    _set_sensor(hass, LOAD_ENTITY, "2000", "W")
    _set_sensor(hass, SOC_ENTITY, "80", "%")

    def _must_not_run(**_kwargs: Any) -> dict[str, Any]:
        raise AssertionError("estimate_runtime must not run when disabled")

    monkeypatch.setattr("custom_components.power_outages.manager.estimate_runtime", _must_not_run)
    with caplog.at_level(logging.WARNING, logger="custom_components.power_outages"):
        entry, _calls = await setup_monitor(
            hass,
            extra_config={
                "battery_runtime_mode": "disabled",
                "load_power_entity": LOAD_ENTITY,
                "battery_soc_entity": SOC_ENTITY,
                "battery_capacity_kwh": 16.0,
                "battery_efficiency": 150.0,
            },
        )
        await _update_sensor(hass, LOAD_ENTITY, "1000", "W")
        await _update_sensor(hass, SOC_ENTITY, "50", "%")
    state = _runtime_state(hass)
    assert state.state == "unknown"
    assert state.attributes["status"] == "disabled"
    assert state.attributes["enabled"] is False
    runtime_payload = entry.runtime_data.battery_runtime()
    assert runtime_payload["status"] == "disabled"
    assert runtime_payload["value"] is None
    assert runtime_payload["mode"] == "disabled"
    assert not [
        record
        for record in caplog.records
        if record.name.startswith("custom_components.power_outages")
    ]
    manager = entry.runtime_data
    assert manager._runtime_entities == []
    assert manager._unsub_runtime_states is None
    assert manager._unsub_runtime_stale is None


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
# Pure estimation example, freshness and Deye discovery
# ---------------------------------------------------------------------------


def test_estimate_matches_specification_example() -> None:
    result = runtime.estimate_runtime(
        load_value="2",
        load_unit="kW",
        soc_value="80",
        soc_unit="%",
        capacity_kwh=16,
        min_soc_percent=10,
        efficiency_percent=95,
    )
    assert result["status"] == runtime.RUNTIME_STATUS_OK
    assert result["available_energy_wh"] == pytest.approx(10640.0)
    assert result["available_energy_wh"] / 1000 == pytest.approx(10.64)
    assert result["value"] == 19152  # 5.32 h -> 05:19:12
    hours, rem = divmod(result["value"], 3600)
    minutes, seconds = divmod(rem, 60)
    assert f"{hours:02d}:{minutes:02d}:{seconds:02d}" == "05:19:12"


def test_estimate_rejects_stale_load_or_soc() -> None:
    now = datetime(2026, 12, 31, 12, 0, tzinfo=UTC)
    fresh = now.timestamp() - 299
    stale = now.timestamp() - 301
    base: dict[str, Any] = {
        "load_value": "2000",
        "load_unit": "W",
        "soc_value": "80",
        "soc_unit": "%",
        "capacity_kwh": 16,
        "now": now,
    }
    assert (
        runtime.estimate_runtime(**base, load_reported_at=fresh, soc_reported_at=fresh)["status"]
        == runtime.RUNTIME_STATUS_OK
    )
    stale_load = runtime.estimate_runtime(**base, load_reported_at=stale, soc_reported_at=fresh)
    assert stale_load["status"] == "stale"
    assert stale_load["value"] is None
    stale_soc = runtime.estimate_runtime(**base, load_reported_at=fresh, soc_reported_at=stale)
    assert stale_soc["status"] == "stale"
    assert stale_soc["value"] is None
    assert runtime.runtime_from_entity("60", "min", reported_at=stale, now=now) == (
        None,
        "stale",
    )


def _deye_state(
    entity_id: str,
    state: str,
    *,
    unit: str,
    device_class: str,
    state_class: str = "measurement",
    friendly_name: str | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        entity_id=entity_id,
        state=state,
        attributes={
            "unit_of_measurement": unit,
            "device_class": device_class,
            "state_class": state_class,
            "friendly_name": friendly_name or "",
        },
    )


def _deye_fixture_states() -> list[Any]:
    prefix = "sensor.deye_falownik"
    return [
        _deye_state(
            f"{prefix}_load_power",
            "1504",
            unit="W",
            device_class="power",
            friendly_name="Deye - Falownik Load Power",
        ),
        _deye_state(f"{prefix}_load_l1_power", "302", unit="W", device_class="power"),
        _deye_state(f"{prefix}_load_l2_power", "183", unit="W", device_class="power"),
        _deye_state(f"{prefix}_load_l3_power", "1019", unit="W", device_class="power"),
        _deye_state(
            f"{prefix}_load_ups_power",
            "14",
            unit="W",
            device_class="power",
            friendly_name="Deye - Falownik Load UPS Power",
        ),
        _deye_state(
            f"{prefix}_grid_power",
            "1504",
            unit="W",
            device_class="power",
            friendly_name="Deye - Falownik Grid Power",
        ),
        _deye_state(f"{prefix}_external_power", "1504", unit="W", device_class="power"),
        _deye_state(f"{prefix}_internal_power", "14", unit="W", device_class="power"),
        _deye_state(f"{prefix}_power", "0", unit="W", device_class="power"),
        _deye_state(f"{prefix}_pv_power", "0", unit="W", device_class="power"),
        _deye_state(f"{prefix}_battery_power", "86", unit="W", device_class="power"),
        _deye_state(
            f"{prefix}_today_energy_import",
            "12.4",
            unit="kWh",
            device_class="energy",
            state_class="total_increasing",
        ),
        _deye_state(
            f"{prefix}_today_load_consumption",
            "11.3",
            unit="kWh",
            device_class="energy",
            state_class="total_increasing",
        ),
        _deye_state(
            f"{prefix}_battery_capacity",
            "unknown",
            unit="kWh",
            device_class="energy_storage",
        ),
        _deye_state(
            f"{prefix}_battery",
            "100",
            unit="%",
            device_class="battery",
            friendly_name="Deye - Falownik Battery",
        ),
        _deye_state(
            f"{prefix}_battery_1",
            "100",
            unit="%",
            device_class="battery",
            friendly_name="Deye - Falownik Battery 1",
        ),
        SimpleNamespace(
            entity_id="number.deye_falownik_battery_capacity",
            state="314",
            attributes={
                "unit_of_measurement": "Ah",
                "friendly_name": "Deye - Falownik Battery Capacity",
            },
        ),
    ]


def test_discovery_selects_load_power_and_primary_battery_soc() -> None:
    suggestions = discovery.suggest_runtime_entities(_deye_fixture_states())
    assert suggestions.load_power_entity == "sensor.deye_falownik_load_power"
    assert suggestions.battery_soc_entity == "sensor.deye_falownik_battery"
    assert suggestions.as_dict() == {
        "load_power_entity": "sensor.deye_falownik_load_power",
        "battery_soc_entity": "sensor.deye_falownik_battery",
    }


def test_discovery_accepts_kw_load_power() -> None:
    states = [
        _deye_state("sensor.deye_load_power", "1.5", unit="kW", device_class="power"),
        _deye_state("sensor.deye_battery", "75", unit="%", device_class="battery"),
    ]
    suggestions = discovery.suggest_runtime_entities(states)
    assert suggestions.load_power_entity == "sensor.deye_load_power"
    assert suggestions.battery_soc_entity == "sensor.deye_battery"


def test_discovery_never_uses_cumulative_energy_or_non_load_sensors() -> None:
    states = [
        _deye_state(
            "sensor.deye_today_energy_import",
            "12.4",
            unit="kWh",
            device_class="energy",
            state_class="total_increasing",
        ),
        _deye_state(
            "sensor.deye_today_load_consumption",
            "11.3",
            unit="kWh",
            device_class="energy",
            state_class="total_increasing",
        ),
        _deye_state("sensor.deye_grid_power", "1504", unit="W", device_class="power"),
        _deye_state("sensor.deye_load_ups_power", "14", unit="W", device_class="power"),
        _deye_state("sensor.deye_load_l1_power", "302", unit="W", device_class="power"),
        _deye_state("sensor.deye_battery", "80", unit="%", device_class="battery"),
    ]
    suggestions = discovery.suggest_runtime_entities(states)
    assert suggestions.load_power_entity is None
    assert suggestions.battery_soc_entity == "sensor.deye_battery"


def test_discovery_rejects_wrong_semantics_units_and_non_deye_devices() -> None:
    states = [
        _deye_state(
            "sensor.deye_load_power",
            "1504",
            unit="W",
            device_class="power",
            state_class="total_increasing",
        ),
        _deye_state("sensor.deye_battery", "80", unit="W", device_class="battery"),
        _deye_state("sensor.other_inverter_load_power", "1000", unit="W", device_class="power"),
        _deye_state("sensor.other_inverter_battery", "80", unit="%", device_class="battery"),
    ]
    suggestions = discovery.suggest_runtime_entities(states)
    assert suggestions.load_power_entity is None
    assert suggestions.battery_soc_entity is None


def test_discovery_is_conservative_with_multiple_families_and_pack_only_soc() -> None:
    two_inverters = [
        _deye_state("sensor.deye_a_load_power", "1000", unit="W", device_class="power"),
        _deye_state("sensor.deye_a_battery", "80", unit="%", device_class="battery"),
        _deye_state("sensor.deye_b_load_power", "900", unit="W", device_class="power"),
        _deye_state("sensor.deye_b_battery", "70", unit="%", device_class="battery"),
    ]
    assert discovery.suggest_runtime_entities(two_inverters) == discovery.RuntimeSuggestions()
    pack_only = [
        _deye_state("sensor.deye_load_power", "1000", unit="W", device_class="power"),
        _deye_state("sensor.deye_battery_1", "80", unit="%", device_class="battery"),
        _deye_state("sensor.deye_battery_2", "80", unit="%", device_class="battery"),
    ]
    suggestions = discovery.suggest_runtime_entities(pack_only)
    assert suggestions.load_power_entity == "sensor.deye_load_power"
    assert suggestions.battery_soc_entity is None


# ---------------------------------------------------------------------------
# Migration, Options Flow and legacy runtime sensor compatibility
# ---------------------------------------------------------------------------


def _legacy_entry(
    *,
    data: dict[str, Any],
    options: dict[str, Any] | None = None,
    minor_version: int = 3,
    unique_id: str = GRID,
) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="Power Outages",
        data=data,
        options=options or {},
        unique_id=unique_id,
        version=1,
        minor_version=minor_version,
    )


async def test_migration_keeps_legacy_sensor_and_removes_runtime_from_options(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to("2026-12-30 12:00:00+00:00")
    hass.config.time_zone = "Europe/Warsaw"
    hass.states.async_set(GRID, "on")
    _set_sensor(hass, LOAD_ENTITY, "2", "kW")
    _set_sensor(hass, SOC_ENTITY, "80", "%")
    entry = _legacy_entry(
        data={
            "grid_entity": GRID,
            "backup_entity": "",
            "notify_service": "",
            "battery_runtime_mode": "disabled",
            "runtime_entity": "",
            "load_power_entity": "",
            "battery_soc_entity": "",
            "battery_capacity_kwh": None,
            "battery_min_soc": None,
            "battery_efficiency": None,
        },
        options={
            "grid_entity": GRID,
            "backup_entity": "",
            "notify_service": "",
            "battery_runtime_mode": "estimate",
            "runtime_entity": "",
            "load_power_entity": LOAD_ENTITY,
            "battery_soc_entity": SOC_ENTITY,
            "battery_capacity_kwh": 16.0,
            "battery_min_soc": 10.0,
            "battery_efficiency": 95.0,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.version == 1
    assert entry.minor_version == 4
    # Legacy data stays available to the existing sensor, but Options Flow has
    # no runtime settings and entry.options no longer carries them.
    assert entry.data[CONF_BATTERY_RUNTIME_MODE] == "estimate"
    assert entry.data[CONF_LOAD_POWER_ENTITY] == LOAD_ENTITY
    assert entry.data[CONF_BATTERY_SOC_ENTITY] == SOC_ENTITY
    assert entry.data[CONF_BATTERY_CAPACITY_KWH] == 16.0
    assert entry.data[CONF_BATTERY_MIN_SOC] == 10.0
    assert entry.data[CONF_BATTERY_EFFICIENCY] == 95.0
    assert entry.options == {
        "grid_entity": GRID,
        "backup_entity": "",
        "notify_service": "",
    }
    state = _runtime_state(hass)
    assert state.state == "19152"
    assert state.attributes["status"] == "ok"
    assert state.attributes["mode"] == "estimate"
    # Existing entity IDs/unique IDs are preserved.
    assert (
        er.async_get(hass).async_get(RUNTIME_SENSOR).unique_id
        == f"{entry.entry_id}_battery_runtime"
    )
    assert hass.states.get("sensor.power_outages_history") is not None


async def test_migration_infers_legacy_modes_for_pre_2_0_1_entries(
    hass: HomeAssistant,
) -> None:
    hass.config.time_zone = "Europe/Warsaw"
    hass.states.async_set("binary_sensor.grid_1", "on")
    hass.states.async_set("binary_sensor.grid_2", "on")
    hass.states.async_set("binary_sensor.grid_3", "on")
    hass.states.async_set(RUNTIME_ENTITY, "30", {"unit_of_measurement": "min"})
    _set_sensor(hass, LOAD_ENTITY, "2000", "W")
    _set_sensor(hass, SOC_ENTITY, "80", "%")

    sensor_entry = _legacy_entry(
        data={
            "grid_entity": "binary_sensor.grid_1",
            "backup_entity": "",
            "notify_service": "",
            "runtime_entity": RUNTIME_ENTITY,
            "load_power_entity": LOAD_ENTITY,
            "battery_soc_entity": SOC_ENTITY,
            "battery_capacity_kwh": 16.0,
        },
        minor_version=2,
        unique_id="binary_sensor.grid_1",
    )
    estimate_entry = _legacy_entry(
        data={
            "grid_entity": "binary_sensor.grid_2",
            "backup_entity": "",
            "notify_service": "",
        },
        options={
            "load_power_entity": LOAD_ENTITY,
            "battery_soc_entity": SOC_ENTITY,
            "battery_capacity_kwh": 16.0,
        },
        minor_version=2,
        unique_id="binary_sensor.grid_2",
    )
    idle_entry = _legacy_entry(
        data={
            "grid_entity": "binary_sensor.grid_3",
            "backup_entity": "",
            "notify_service": "",
        },
        minor_version=1,
        unique_id="binary_sensor.grid_3",
    )
    for entry in (sensor_entry, estimate_entry, idle_entry):
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    for entry in (sensor_entry, estimate_entry, idle_entry):
        assert entry.minor_version == 4
    assert sensor_entry.data[CONF_BATTERY_RUNTIME_MODE] == "sensor"
    assert sensor_entry.data[CONF_RUNTIME_ENTITY] == RUNTIME_ENTITY
    assert sensor_entry.options == {}
    assert estimate_entry.data[CONF_BATTERY_RUNTIME_MODE] == "estimate"
    assert estimate_entry.options == {}
    assert idle_entry.data[CONF_BATTERY_RUNTIME_MODE] == "disabled"
    # Existing runtime sensor continues to work for the legacy entry.
    sensors = [
        state
        for state in hass.states.async_all("sensor")
        if state.entity_id.startswith("sensor.power_outages_battery_runtime")
    ]
    assert len(sensors) == 3
    values = {state.state for state in sensors}
    assert "1800" in values
    assert any(state.attributes.get("status") == "disabled" for state in sensors)


async def test_options_flow_only_contains_integration_settings_and_preserves_legacy_runtime(
    hass: HomeAssistant,
) -> None:
    hass.config.time_zone = "Europe/Warsaw"
    hass.states.async_set(GRID, "on")
    hass.states.async_set("binary_sensor.new_grid", "on")
    _set_sensor(hass, LOAD_ENTITY, "2000", "W")
    _set_sensor(hass, SOC_ENTITY, "80", "%")
    entry = _legacy_entry(
        data={
            "grid_entity": GRID,
            "backup_entity": "",
            "notify_service": "",
        },
        options={
            "load_power_entity": LOAD_ENTITY,
            "battery_soc_entity": SOC_ENTITY,
            "battery_capacity_kwh": 16.0,
        },
        minor_version=3,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert _runtime_state(hass).state == "23040"
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"
    schema_fields = {getattr(marker, "schema", marker) for marker in result["data_schema"].schema}
    assert schema_fields == {
        "grid_entity",
        "backup_entity",
        "notify_service",
    }
    assert "battery_runtime_mode" not in schema_fields
    configured = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={"grid_entity": "binary_sensor.new_grid"},
    )
    assert configured["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {
        "grid_entity": "binary_sensor.new_grid",
        "backup_entity": "",
        "notify_service": "",
    }
    assert entry.data[CONF_LOAD_POWER_ENTITY] == LOAD_ENTITY
    assert entry.data[CONF_BATTERY_CAPACITY_KWH] == 16.0
    await hass.async_block_till_done()
    # Existing legacy sensor keeps working after the Options Flow reload.
    assert _runtime_state(hass).state == "23040"
    assert entry.runtime_data.grid_entity == "binary_sensor.new_grid"
    assert history_events(hass) == []


async def test_options_flow_validation_does_not_expose_runtime_errors(
    hass: HomeAssistant,
) -> None:
    hass.states.async_set(GRID, "on")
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
    assert "battery_runtime_mode" not in invalid["data_schema"].schema
    assert entry.options == {}


async def test_stale_estimate_inputs_stop_producing_a_value(hass: HomeAssistant, freezer) -> None:
    freezer.move_to("2026-12-30 12:00:00+00:00")
    _set_sensor(hass, LOAD_ENTITY, "2000", "W")
    _set_sensor(hass, SOC_ENTITY, "80", "%")
    entry, _calls = await setup_monitor(
        hass,
        extra_config={
            "battery_runtime_mode": "estimate",
            "load_power_entity": LOAD_ENTITY,
            "battery_soc_entity": SOC_ENTITY,
            "battery_capacity_kwh": 16.0,
        },
    )
    assert _runtime_state(hass).state == "23040"
    await advance(hass, freezer, runtime.MAX_RUNTIME_INPUT_AGE_SECONDS + 1)
    state = _runtime_state(hass)
    assert state.state == "unknown"
    assert state.attributes["status"] == "stale"
    assert state.attributes["source"] == "estimate"
    assert state.attributes["estimate"] is True
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["runtime"]["battery_runtime"]["status"] == "stale"
    assert diagnostics["config"]["battery_runtime"]["status"] == "stale"
    await _update_sensor(hass, LOAD_ENTITY, "2000", "W")
    await _update_sensor(hass, SOC_ENTITY, "70", "%")
    state = _runtime_state(hass)
    assert state.state == str(round(16 * 0.7 / 2 * 3600))
    assert state.attributes["status"] == "ok"
    assert history_events(hass) == []
    assert entry.runtime_data.ongoing is False


async def test_stale_existing_runtime_sensor_is_not_trusted(hass: HomeAssistant, freezer) -> None:
    freezer.move_to("2026-12-30 12:00:00+00:00")
    hass.states.async_set(RUNTIME_ENTITY, "48", {"unit_of_measurement": "min"})
    await setup_monitor(
        hass,
        extra_config={"battery_runtime_mode": "sensor", "runtime_entity": RUNTIME_ENTITY},
    )
    assert _runtime_state(hass).state == "2880"
    await advance(hass, freezer, runtime.MAX_RUNTIME_INPUT_AGE_SECONDS + 1)
    state = _runtime_state(hass)
    assert state.state == "unknown"
    assert state.attributes["status"] == "stale"
    assert state.attributes["source"] == "runtime_entity"
    await _update_sensor(hass, RUNTIME_ENTITY, "30", "min")
    assert _runtime_state(hass).state == "1800"
