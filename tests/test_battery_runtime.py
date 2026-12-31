"""Battery hold-up time: pure estimation rules and integration sensor behaviour."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant import config_entries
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
    assert stale_load["status"] == runtime.RUNTIME_STATUS_STALE
    assert stale_load["value"] is None
    stale_soc = runtime.estimate_runtime(**base, load_reported_at=fresh, soc_reported_at=stale)
    assert stale_soc["status"] == runtime.RUNTIME_STATUS_STALE
    assert stale_soc["value"] is None
    assert runtime.runtime_from_entity("60", "min", reported_at=stale, now=now) == (
        None,
        runtime.RUNTIME_STATUS_STALE,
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
# Config flow, options flow and migration
# ---------------------------------------------------------------------------

DEYE_LOAD = "sensor.deye_falownik_load_power"
DEYE_SOC = "sensor.deye_falownik_battery"
CUSTOM_LOAD = "sensor.custom_house_load"
CUSTOM_SOC = "sensor.custom_battery_soc"


def _set_deye_states(hass: HomeAssistant, *, load: str = "1504", soc: str = "80") -> None:
    _set_sensor(
        hass,
        DEYE_LOAD,
        load,
        "W",
        device_class="power",
        state_class="measurement",
        friendly_name="Deye - Falownik Load Power",
    )
    _set_sensor(
        hass,
        DEYE_SOC,
        soc,
        "%",
        device_class="battery",
        state_class="measurement",
        friendly_name="Deye - Falownik Battery",
    )
    _set_sensor(
        hass,
        "sensor.deye_falownik_today_energy_import",
        "12.4",
        "kWh",
        device_class="energy",
        state_class="total_increasing",
        friendly_name="Deye - Falownik Today Energy Import",
    )
    _set_sensor(
        hass,
        "sensor.deye_falownik_load_ups_power",
        "14",
        "W",
        device_class="power",
        state_class="measurement",
    )
    _set_sensor(
        hass,
        "sensor.deye_falownik_battery_1",
        "100",
        "%",
        device_class="battery",
        state_class="measurement",
    )


def _suggested_value(schema: Any, field: str) -> Any:
    for marker, _validator in schema.schema.items():
        name = getattr(marker, "schema", marker)
        if name == field:
            description = getattr(marker, "description", None) or {}
            return description.get("suggested_value")
    raise AssertionError(f"field {field} not found in schema")


async def _start_user(hass: HomeAssistant):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )


async def _user_to_mode_step(
    hass: HomeAssistant, *, mode: str, grid: str = "binary_sensor.flow_grid"
):
    hass.states.async_set(grid, "on")
    result = await _start_user(hass)
    return await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_BATTERY_RUNTIME_MODE: mode,
            "grid_entity": grid,
            "notify_service": "",
        },
    )


async def _complete_estimate_flow(
    hass: HomeAssistant,
    *,
    load: str = LOAD_ENTITY,
    soc: str = SOC_ENTITY,
    capacity: Any = 16,
    min_soc: Any = 10,
    efficiency: Any = None,
    grid: str = "binary_sensor.flow_grid",
):
    step = await _user_to_mode_step(hass, mode="estimate", grid=grid)
    assert step["type"] is FlowResultType.FORM and step["step_id"] == "runtime_load"
    step = await hass.config_entries.flow.async_configure(
        step["flow_id"], user_input={CONF_LOAD_POWER_ENTITY: load}
    )
    assert step["type"] is FlowResultType.FORM and step["step_id"] == "runtime_battery"
    step = await hass.config_entries.flow.async_configure(
        step["flow_id"],
        user_input={
            CONF_BATTERY_SOC_ENTITY: soc,
            CONF_BATTERY_CAPACITY_KWH: capacity,
        },
    )
    assert step["type"] is FlowResultType.FORM and step["step_id"] == "runtime_calculation"
    payload: dict[str, Any] = {}
    if min_soc is not None:
        payload[CONF_BATTERY_MIN_SOC] = min_soc
    if efficiency is not None:
        payload[CONF_BATTERY_EFFICIENCY] = efficiency
    return await hass.config_entries.flow.async_configure(step["flow_id"], user_input=payload)


async def test_user_flow_existing_runtime_sensor_mode(hass: HomeAssistant) -> None:
    hass.config.time_zone = "Europe/Warsaw"
    hass.states.async_set(RUNTIME_ENTITY, "48", {"unit_of_measurement": "min"})
    step = await _user_to_mode_step(hass, mode="sensor")
    assert step["type"] is FlowResultType.FORM
    assert step["step_id"] == "runtime_sensor"
    assert _suggested_value(step["data_schema"], CONF_RUNTIME_ENTITY) is None
    assert {getattr(m, "schema", m) for m in step["data_schema"].schema} == {CONF_RUNTIME_ENTITY}
    configured = await hass.config_entries.flow.async_configure(
        step["flow_id"], user_input={CONF_RUNTIME_ENTITY: RUNTIME_ENTITY}
    )
    assert configured["type"] is FlowResultType.CREATE_ENTRY
    assert configured["result"].data == {
        "grid_entity": "binary_sensor.flow_grid",
        "backup_entity": "",
        "notify_service": "",
        "battery_runtime_mode": "sensor",
        "runtime_entity": RUNTIME_ENTITY,
        "load_power_entity": "",
        "battery_soc_entity": "",
        "battery_capacity_kwh": None,
        "battery_min_soc": None,
        "battery_efficiency": None,
    }
    await hass.async_block_till_done()
    state = _runtime_state(hass)
    assert state.state == "2880"
    assert state.attributes["source"] == "runtime_entity"
    assert state.attributes["mode"] == "sensor"
    assert state.attributes["enabled"] is True
    assert state.attributes["estimate"] is False


async def test_user_flow_disabled_mode_skips_all_runtime_steps(hass: HomeAssistant) -> None:
    configured = await _user_to_mode_step(hass, mode="disabled")
    assert configured["type"] is FlowResultType.CREATE_ENTRY
    assert configured["result"].data[CONF_BATTERY_RUNTIME_MODE] == "disabled"
    assert configured["result"].data[CONF_RUNTIME_ENTITY] == ""
    await hass.async_block_till_done()
    state = _runtime_state(hass)
    assert state.state == "unknown"
    assert state.attributes["status"] == "disabled"
    assert state.attributes["enabled"] is False


async def test_user_flow_estimate_mode_uses_unique_deye_suggestions(
    hass: HomeAssistant,
) -> None:
    hass.config.time_zone = "Europe/Warsaw"
    _set_deye_states(hass, load="1504", soc="80")
    step = await _user_to_mode_step(hass, mode="estimate")
    assert step["type"] is FlowResultType.FORM and step["step_id"] == "runtime_load"
    assert _suggested_value(step["data_schema"], CONF_LOAD_POWER_ENTITY) == DEYE_LOAD
    assert {getattr(m, "schema", m) for m in step["data_schema"].schema} == {CONF_LOAD_POWER_ENTITY}
    step = await hass.config_entries.flow.async_configure(
        step["flow_id"], user_input={CONF_LOAD_POWER_ENTITY: DEYE_LOAD}
    )
    assert step["step_id"] == "runtime_battery"
    assert _suggested_value(step["data_schema"], CONF_BATTERY_SOC_ENTITY) == DEYE_SOC
    assert _suggested_value(step["data_schema"], CONF_BATTERY_CAPACITY_KWH) is None
    assert {getattr(m, "schema", m) for m in step["data_schema"].schema} == {
        CONF_BATTERY_SOC_ENTITY,
        CONF_BATTERY_CAPACITY_KWH,
    }
    step = await hass.config_entries.flow.async_configure(
        step["flow_id"],
        user_input={
            CONF_BATTERY_SOC_ENTITY: DEYE_SOC,
            CONF_BATTERY_CAPACITY_KWH: 16,
        },
    )
    assert step["step_id"] == "runtime_calculation"
    assert _suggested_value(step["data_schema"], CONF_BATTERY_MIN_SOC) == 0.0
    assert _suggested_value(step["data_schema"], CONF_BATTERY_EFFICIENCY) == 100.0
    assert {getattr(m, "schema", m) for m in step["data_schema"].schema} == {
        CONF_BATTERY_MIN_SOC,
        CONF_BATTERY_EFFICIENCY,
    }
    configured = await hass.config_entries.flow.async_configure(
        step["flow_id"],
        user_input={CONF_BATTERY_MIN_SOC: 10, CONF_BATTERY_EFFICIENCY: 95},
    )
    assert configured["type"] is FlowResultType.CREATE_ENTRY
    entry = configured["result"]
    assert entry.data[CONF_BATTERY_RUNTIME_MODE] == "estimate"
    assert entry.data[CONF_LOAD_POWER_ENTITY] == DEYE_LOAD
    assert entry.data[CONF_BATTERY_SOC_ENTITY] == DEYE_SOC
    assert entry.data[CONF_BATTERY_CAPACITY_KWH] == 16.0
    assert entry.data[CONF_BATTERY_MIN_SOC] == 10.0
    assert entry.data[CONF_BATTERY_EFFICIENCY] == 95.0
    await hass.async_block_till_done()
    # 16 * (80 - 10) / 100 * 0.95 = 10.64 kWh; at 1.504 kW -> 25468 s.
    state = _runtime_state(hass)
    assert state.state == str(round(16 * 0.7 * 0.95 / 1.504 * 3600))
    assert state.attributes["source"] == "estimate"
    assert state.attributes["mode"] == "estimate"
    assert state.attributes["enabled"] is True
    assert state.attributes["load_power_w"] == pytest.approx(1504.0)
    assert state.attributes["soc_percent"] == pytest.approx(80.0)
    assert state.attributes["available_energy_wh"] == pytest.approx(10640.0)


async def test_user_flow_estimate_mode_allows_overriding_deye_suggestions(
    hass: HomeAssistant,
) -> None:
    _set_deye_states(hass)
    _set_sensor(hass, CUSTOM_LOAD, "2000", "W", device_class="power", state_class="measurement")
    _set_sensor(hass, CUSTOM_SOC, "80", "%", device_class="battery", state_class="measurement")
    configured = await _complete_estimate_flow(
        hass, load=CUSTOM_LOAD, soc=CUSTOM_SOC, capacity=16, min_soc=10, efficiency=95
    )
    assert configured["type"] is FlowResultType.CREATE_ENTRY
    assert configured["result"].data[CONF_LOAD_POWER_ENTITY] == CUSTOM_LOAD
    assert configured["result"].data[CONF_BATTERY_SOC_ENTITY] == CUSTOM_SOC
    await hass.async_block_till_done()
    assert _runtime_state(hass).state == "19152"


async def test_user_flow_ambiguous_deye_offers_no_automatic_suggestions(
    hass: HomeAssistant,
) -> None:
    for suffix in ("a", "b"):
        _set_sensor(
            hass,
            f"sensor.deye_{suffix}_load_power",
            "1000",
            "W",
            device_class="power",
            state_class="measurement",
        )
        _set_sensor(
            hass,
            f"sensor.deye_{suffix}_battery",
            "80",
            "%",
            device_class="battery",
            state_class="measurement",
        )
    hass.states.async_set("sensor.custom_load", "1000", {"unit_of_measurement": "W"})
    step = await _user_to_mode_step(hass, mode="estimate")
    assert step["step_id"] == "runtime_load"
    assert _suggested_value(step["data_schema"], CONF_LOAD_POWER_ENTITY) is None
    step = await hass.config_entries.flow.async_configure(
        step["flow_id"], user_input={CONF_LOAD_POWER_ENTITY: "sensor.custom_load"}
    )
    assert step["step_id"] == "runtime_battery"
    assert _suggested_value(step["data_schema"], CONF_BATTERY_SOC_ENTITY) is None


async def test_user_flow_sensor_mode_validates_runtime_entity(hass: HomeAssistant) -> None:
    hass.states.async_set("binary_sensor.flow_grid", "on")
    cases = [
        ("missing", {}, "invalid_entity"),
        (
            "wrong_unit",
            {"sensor.runtime_wrong_unit": ("48", {"unit_of_measurement": "W"})},
            "invalid_unit",
        ),
        (
            "text",
            {"sensor.runtime_text": ("n/a", {"unit_of_measurement": "min"})},
            "invalid_value",
        ),
        (
            "negative",
            {"sensor.runtime_negative": ("-5", {"unit_of_measurement": "min"})},
            "invalid_value",
        ),
    ]
    for name, states, expected_error in cases:
        for entity_id, payload in states.items():
            value, attributes = payload
            hass.states.async_set(entity_id, value, attributes)
        step = await _user_to_mode_step(hass, mode="sensor")
        entity_input = {} if name == "missing" else {CONF_RUNTIME_ENTITY: next(iter(states))}
        result = await hass.config_entries.flow.async_configure(
            step["flow_id"], user_input=entity_input
        )
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "runtime_sensor"
        assert result["errors"] == {CONF_RUNTIME_ENTITY: expected_error}
        hass.config_entries.flow.async_abort(result["flow_id"])


async def test_user_flow_estimate_mode_validates_each_step(hass: HomeAssistant) -> None:
    hass.states.async_set("binary_sensor.flow_grid", "on")
    hass.states.async_set("sensor.load_wrong_unit", "10", {"unit_of_measurement": "%"})
    hass.states.async_set("sensor.soc_wrong_unit", "80", {"unit_of_measurement": "W"})
    _set_sensor(hass, LOAD_ENTITY, "2000", "W")
    _set_sensor(hass, SOC_ENTITY, "80", "%")
    _set_sensor(
        hass,
        "sensor.deye_falownik_today_energy_import",
        "12.4",
        "kWh",
        device_class="energy",
        state_class="total_increasing",
    )

    step = await _user_to_mode_step(hass, mode="estimate")
    for entity_input, expected in [
        ({}, "invalid_entity"),
        ({CONF_LOAD_POWER_ENTITY: "sensor.load_wrong_unit"}, "invalid_unit"),
        ({CONF_LOAD_POWER_ENTITY: "sensor.load_missing"}, "entity_not_found"),
        ({CONF_LOAD_POWER_ENTITY: "sensor.deye_falownik_today_energy_import"}, "invalid_unit"),
    ]:
        result = await hass.config_entries.flow.async_configure(
            step["flow_id"], user_input=entity_input
        )
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "runtime_load"
        assert result["errors"] == {CONF_LOAD_POWER_ENTITY: expected}
    step = await hass.config_entries.flow.async_configure(
        step["flow_id"], user_input={CONF_LOAD_POWER_ENTITY: LOAD_ENTITY}
    )
    assert step["step_id"] == "runtime_battery"

    for payload, errors in [
        ({CONF_BATTERY_SOC_ENTITY: SOC_ENTITY}, {CONF_BATTERY_CAPACITY_KWH: "invalid_capacity"}),
        (
            {CONF_BATTERY_SOC_ENTITY: SOC_ENTITY, CONF_BATTERY_CAPACITY_KWH: 0},
            {CONF_BATTERY_CAPACITY_KWH: "invalid_capacity"},
        ),
        (
            {CONF_BATTERY_SOC_ENTITY: SOC_ENTITY, CONF_BATTERY_CAPACITY_KWH: 1001},
            {CONF_BATTERY_CAPACITY_KWH: "invalid_capacity"},
        ),
        (
            {CONF_BATTERY_SOC_ENTITY: "sensor.soc_wrong_unit", CONF_BATTERY_CAPACITY_KWH: 16},
            {CONF_BATTERY_SOC_ENTITY: "invalid_unit"},
        ),
        ({CONF_BATTERY_CAPACITY_KWH: 16}, {CONF_BATTERY_SOC_ENTITY: "invalid_entity"}),
    ]:
        result = await hass.config_entries.flow.async_configure(step["flow_id"], user_input=payload)
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "runtime_battery"
        assert result["errors"] == errors
    step = await hass.config_entries.flow.async_configure(
        step["flow_id"],
        user_input={CONF_BATTERY_SOC_ENTITY: SOC_ENTITY, CONF_BATTERY_CAPACITY_KWH: 16},
    )
    assert step["step_id"] == "runtime_calculation"

    for payload, field, error in [
        ({CONF_BATTERY_MIN_SOC: -1}, CONF_BATTERY_MIN_SOC, "invalid_min_soc"),
        ({CONF_BATTERY_MIN_SOC: 101}, CONF_BATTERY_MIN_SOC, "invalid_min_soc"),
        ({CONF_BATTERY_EFFICIENCY: 0}, CONF_BATTERY_EFFICIENCY, "invalid_efficiency"),
        ({CONF_BATTERY_EFFICIENCY: 101}, CONF_BATTERY_EFFICIENCY, "invalid_efficiency"),
    ]:
        result = await hass.config_entries.flow.async_configure(step["flow_id"], user_input=payload)
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "runtime_calculation"
        assert result["errors"] == {field: error}
    configured = await hass.config_entries.flow.async_configure(
        step["flow_id"], user_input={CONF_BATTERY_MIN_SOC: 0, CONF_BATTERY_EFFICIENCY: 100}
    )
    assert configured["type"] is FlowResultType.CREATE_ENTRY


async def test_user_flow_accepts_missing_entity_states_for_estimate_inputs(
    hass: HomeAssistant,
) -> None:
    hass.states.async_set(LOAD_ENTITY, "unavailable", {"unit_of_measurement": "W"})
    hass.states.async_set(SOC_ENTITY, "unknown", {"unit_of_measurement": "%"})
    configured = await _complete_estimate_flow(hass)
    assert configured["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    state = _runtime_state(hass)
    assert state.state == "unknown"
    assert state.attributes["status"] == "unavailable"
    assert state.attributes["source"] == "estimate"


async def test_options_flow_changes_load_entity_and_preserves_history(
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
            "battery_runtime_mode": "estimate",
            "load_power_entity": LOAD_ENTITY,
            "battery_soc_entity": SOC_ENTITY,
            "battery_capacity_kwh": 16.0,
            "battery_min_soc": 10.0,
            "battery_efficiency": 100.0,
        },
    )
    assert _runtime_state(hass).state == "20160"
    await hass.services.async_call(
        DOMAIN, "start_outage", {"start": "2026-12-30T09:00:00+00:00"}, blocking=True
    )
    await hass.services.async_call(
        DOMAIN, "end_outage", {"end": "2026-12-30T09:05:00+00:00"}, blocking=True
    )
    event_id = history_events(hass)[0]["id"]

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "init"
    step = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            CONF_BATTERY_RUNTIME_MODE: "estimate",
            "grid_entity": GRID,
            "backup_entity": BACKUP,
            "notify_service": "",
        },
    )
    assert step["step_id"] == "runtime_load"
    assert _suggested_value(step["data_schema"], CONF_LOAD_POWER_ENTITY) == LOAD_ENTITY
    step = await hass.config_entries.options.async_configure(
        step["flow_id"], user_input={CONF_LOAD_POWER_ENTITY: "sensor.replacement_load"}
    )
    assert step["step_id"] == "runtime_battery"
    assert _suggested_value(step["data_schema"], CONF_BATTERY_SOC_ENTITY) == SOC_ENTITY
    assert _suggested_value(step["data_schema"], CONF_BATTERY_CAPACITY_KWH) == 16.0
    step = await hass.config_entries.options.async_configure(
        step["flow_id"],
        user_input={CONF_BATTERY_SOC_ENTITY: SOC_ENTITY, CONF_BATTERY_CAPACITY_KWH: 16},
    )
    assert step["step_id"] == "runtime_calculation"
    assert _suggested_value(step["data_schema"], CONF_BATTERY_MIN_SOC) == 10.0
    assert _suggested_value(step["data_schema"], CONF_BATTERY_EFFICIENCY) == 100.0
    configured = await hass.config_entries.options.async_configure(
        step["flow_id"], user_input={CONF_BATTERY_MIN_SOC: 10, CONF_BATTERY_EFFICIENCY: 100}
    )
    assert configured["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.state is config_entries.ConfigEntryState.LOADED
    assert entry.runtime_data.battery_runtime_mode == "estimate"
    assert entry.runtime_data.load_power_entity == "sensor.replacement_load"
    assert entry.runtime_data.battery_capacity_kwh == pytest.approx(16.0)
    assert _runtime_state(hass).state == "40320"  # 11.2 kWh / 1 kW = 11.2 h
    events = history_events(hass)
    assert len(events) == 1 and events[0]["id"] == event_id


async def test_options_flow_switches_estimate_to_existing_sensor_and_disabled(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to("2026-12-30 12:00:00+00:00")
    _set_sensor(hass, LOAD_ENTITY, "2000", "W")
    _set_sensor(hass, SOC_ENTITY, "80", "%")
    hass.states.async_set(RUNTIME_ENTITY, "48", {"unit_of_measurement": "min"})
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

    result = await hass.config_entries.options.async_init(entry.entry_id)
    step = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            CONF_BATTERY_RUNTIME_MODE: "sensor",
            "grid_entity": GRID,
            "backup_entity": BACKUP,
            "notify_service": "mobile_app_synthetic",
        },
    )
    assert step["step_id"] == "runtime_sensor"
    assert {getattr(m, "schema", m) for m in step["data_schema"].schema} == {CONF_RUNTIME_ENTITY}
    configured = await hass.config_entries.options.async_configure(
        step["flow_id"], user_input={CONF_RUNTIME_ENTITY: RUNTIME_ENTITY}
    )
    assert configured["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    state = _runtime_state(hass)
    assert state.state == "2880"
    assert state.attributes["source"] == "runtime_entity"
    assert state.attributes["estimate"] is False
    assert entry.runtime_data._runtime_entities == [RUNTIME_ENTITY]
    await _update_sensor(hass, LOAD_ENTITY, "500", "W")
    assert _runtime_state(hass).state == "2880"

    result = await hass.config_entries.options.async_init(entry.entry_id)
    configured = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            CONF_BATTERY_RUNTIME_MODE: "disabled",
            "grid_entity": GRID,
            "backup_entity": BACKUP,
            "notify_service": "mobile_app_synthetic",
        },
    )
    assert configured["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    state = _runtime_state(hass)
    assert state.state == "unknown"
    assert state.attributes["status"] == "disabled"
    assert state.attributes["enabled"] is False
    manager = entry.runtime_data
    assert manager.battery_runtime_mode == "disabled"
    assert manager._runtime_entities == []
    assert manager._unsub_runtime_states is None
    assert manager._unsub_runtime_stale is None
    assert manager.runtime_entity == RUNTIME_ENTITY
    await _update_sensor(hass, RUNTIME_ENTITY, "10", "min")
    assert _runtime_state(hass).state == "unknown"
    assert _runtime_state(hass).attributes["status"] == "disabled"


async def test_options_flow_validation_preserves_previous_runtime_options(
    hass: HomeAssistant,
) -> None:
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
    result = await hass.config_entries.options.async_init(entry.entry_id)
    step = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            CONF_BATTERY_RUNTIME_MODE: "estimate",
            "grid_entity": GRID,
            "backup_entity": BACKUP,
            "notify_service": "",
        },
    )
    step = await hass.config_entries.options.async_configure(
        step["flow_id"], user_input={CONF_LOAD_POWER_ENTITY: LOAD_ENTITY}
    )
    invalid = await hass.config_entries.options.async_configure(
        step["flow_id"],
        user_input={CONF_BATTERY_SOC_ENTITY: SOC_ENTITY, CONF_BATTERY_CAPACITY_KWH: -4},
    )
    assert invalid["type"] is FlowResultType.FORM
    assert invalid["step_id"] == "runtime_battery"
    assert invalid["errors"] == {CONF_BATTERY_CAPACITY_KWH: "invalid_capacity"}
    assert entry.options == {}
    assert entry.runtime_data.battery_capacity_kwh == pytest.approx(16.0)
    assert entry.runtime_data.load_power_entity == LOAD_ENTITY
    hass.config_entries.options.async_abort(invalid["flow_id"])

    result = await hass.config_entries.options.async_init(entry.entry_id)
    step = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            CONF_BATTERY_RUNTIME_MODE: "estimate",
            "grid_entity": GRID,
            "backup_entity": BACKUP,
            "notify_service": "",
        },
    )
    step = await hass.config_entries.options.async_configure(
        step["flow_id"], user_input={CONF_LOAD_POWER_ENTITY: LOAD_ENTITY}
    )
    step = await hass.config_entries.options.async_configure(
        step["flow_id"],
        user_input={CONF_BATTERY_SOC_ENTITY: SOC_ENTITY, CONF_BATTERY_CAPACITY_KWH: 16},
    )
    invalid = await hass.config_entries.options.async_configure(
        step["flow_id"],
        user_input={CONF_BATTERY_MIN_SOC: 101, CONF_BATTERY_EFFICIENCY: 150},
    )
    assert invalid["errors"] == {
        CONF_BATTERY_MIN_SOC: "invalid_min_soc",
        CONF_BATTERY_EFFICIENCY: "invalid_efficiency",
    }
    assert entry.options == {}
    assert entry.runtime_data.battery_efficiency is None


async def test_migration_infers_runtime_modes_for_existing_entries(
    hass: HomeAssistant,
) -> None:
    hass.config.time_zone = "Europe/Warsaw"
    hass.states.async_set(GRID, "on")
    hass.states.async_set(BACKUP, "off")
    hass.states.async_set(RUNTIME_ENTITY, "30", {"unit_of_measurement": "min"})
    _set_sensor(hass, LOAD_ENTITY, "2000", "W")
    _set_sensor(hass, SOC_ENTITY, "80", "%")

    sensor_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Power Outages",
        data={
            "grid_entity": GRID,
            "backup_entity": BACKUP,
            "notify_service": "",
            "runtime_entity": RUNTIME_ENTITY,
            "load_power_entity": LOAD_ENTITY,
            "battery_soc_entity": SOC_ENTITY,
            "battery_capacity_kwh": 16.0,
            "battery_min_soc": None,
            "battery_efficiency": None,
        },
        unique_id=GRID,
        version=1,
        minor_version=2,
    )
    sensor_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(sensor_entry.entry_id)
    await hass.async_block_till_done()
    assert sensor_entry.minor_version == 3
    assert sensor_entry.data[CONF_BATTERY_RUNTIME_MODE] == "sensor"
    assert _runtime_state(hass).state == "1800"

    entry_options = MockConfigEntry(
        domain=DOMAIN,
        title="Power Outages 2",
        data={"grid_entity": "binary_sensor.grid_2", "backup_entity": "", "notify_service": ""},
        options={
            "load_power_entity": LOAD_ENTITY,
            "battery_soc_entity": SOC_ENTITY,
            "battery_capacity_kwh": 16.0,
        },
        unique_id="binary_sensor.grid_2",
        version=1,
        minor_version=2,
    )
    hass.states.async_set("binary_sensor.grid_2", "on")
    entry_options.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry_options.entry_id)
    await hass.async_block_till_done()
    assert entry_options.minor_version == 3
    assert entry_options.data[CONF_BATTERY_RUNTIME_MODE] == "estimate"


async def test_migration_backfills_disabled_mode_for_unconfigured_entries(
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
    assert entry.minor_version == 3
    assert entry.data == {
        "grid_entity": GRID,
        "backup_entity": BACKUP,
        "notify_service": "",
        "battery_runtime_mode": "disabled",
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
    assert state.attributes["status"] == "disabled"
    assert state.attributes["mode"] == "disabled"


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
    assert state.attributes["status"] == runtime.RUNTIME_STATUS_STALE
    assert state.attributes["source"] == "estimate"
    assert state.attributes["estimate"] is True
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
    assert state.attributes["status"] == runtime.RUNTIME_STATUS_STALE
    assert state.attributes["source"] == "runtime_entity"
    await _update_sensor(hass, RUNTIME_ENTITY, "30", "min")
    assert _runtime_state(hass).state == "1800"
