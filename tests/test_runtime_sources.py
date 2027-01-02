"""Simplified source-driven battery runtime calculation (schema 3)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.power_outages import runtime_api
from custom_components.power_outages.const import (
    CARD_RUNTIME_MODE_CALCULATED,
    WS_TYPE_RUNTIME_CALCULATE,
)
from custom_components.power_outages.runtime import (
    MAX_RUNTIME_INPUT_AGE_SECONDS,
    RUNTIME_STATUS_INVALID_CAPACITY,
    RUNTIME_STATUS_INVALID_MAX_SOC,
    RUNTIME_STATUS_INVALID_MIN_SOC,
    RUNTIME_STATUS_INVALID_SOC_RANGE,
    RUNTIME_STATUS_INVALID_UNIT,
    RUNTIME_STATUS_INVALID_VALUE,
    RUNTIME_STATUS_NO_LOAD,
    RUNTIME_STATUS_NOT_CONFIGURED,
    RUNTIME_STATUS_OK,
    RUNTIME_STATUS_SOC_BELOW_MIN,
    RUNTIME_STATUS_STALE_DATA,
    RUNTIME_STATUS_UNAVAILABLE,
)
from tests.helpers import setup_monitor

LOAD = "sensor.simple_house_load"
SOC = "sensor.simple_battery_soc"
CAPACITY = "sensor.simple_battery_capacity"
MIN_SOC = "number.simple_min_soc"
MAX_SOC = "number.simple_max_soc"
FROZEN = "2026-12-31 12:00:00+00:00"


def _set(hass: HomeAssistant, entity_id: str, value: Any, unit: str | None = None, **attrs):
    attributes = dict(attrs)
    if unit is not None:
        attributes["unit_of_measurement"] = unit
    hass.states.async_set(entity_id, str(value), attributes)


def _set_defaults(
    hass: HomeAssistant,
    *,
    load: Any = "2",
    load_unit: str = "kW",
    soc: Any = "80",
    soc_unit: str = "%",
) -> None:
    _set(hass, LOAD, load, load_unit)
    _set(hass, SOC, soc, soc_unit)


def _params(**overrides: Any) -> dict[str, Any]:
    params: dict[str, Any] = {
        "mode": CARD_RUNTIME_MODE_CALCULATED,
        "schema_version": 3,
        "capacity_source": "manual",
        "capacity_value": 16,
        "capacity_unit": "kWh",
        "soc_entity": SOC,
        "min_soc_source": "manual",
        "min_soc": 10,
        "max_soc_source": "manual",
        "max_soc": 100,
        "load_entity": LOAD,
    }
    params.update(overrides)
    return params


def _assert_no_value(result: dict[str, Any], status: str) -> None:
    assert result["value"] is None
    assert result["valid_until"] is None
    assert result["status"] == status


async def test_control_example_uses_simple_formula(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_defaults(hass)
    result = runtime_api.calculate_runtime(hass, _params())
    assert result["status"] == RUNTIME_STATUS_OK
    assert result["schema_version"] == 3
    assert result["source"] == "estimate"
    assert result["estimate"] is True
    assert result["capacity_kwh"] == pytest.approx(16.0)
    assert result["soc_percent"] == pytest.approx(80.0)
    assert result["min_soc_percent"] == pytest.approx(10.0)
    assert result["max_soc_percent"] == pytest.approx(100.0)
    assert result["available_soc_percent"] == pytest.approx(70.0)
    assert result["available_energy_kwh"] == pytest.approx(11.2)
    assert result["load_power_w"] == pytest.approx(2000.0)
    assert result["load_power_kw"] == pytest.approx(2.0)
    assert result["value"] == 20160  # 05:36:00
    assert result["valid_until"] is not None


async def test_efficiency_has_no_hidden_correction(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_defaults(hass)
    result = runtime_api.calculate_runtime(hass, _params(efficiency=50, efficiency_source="manual"))
    assert result["status"] == RUNTIME_STATUS_OK
    assert result["available_energy_kwh"] == pytest.approx(11.2)
    assert result["value"] == 20160
    assert "efficiency" not in result["sources"]


async def test_max_soc_caps_current_soc_without_subtracting_twice(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    _set_defaults(hass, soc="95")
    result = runtime_api.calculate_runtime(hass, _params(max_soc=90))
    assert result["status"] == RUNTIME_STATUS_OK
    assert result["effective_soc_percent"] == pytest.approx(90.0)
    assert result["available_soc_percent"] == pytest.approx(80.0)
    assert result["available_energy_kwh"] == pytest.approx(12.8)
    assert result["value"] == 23040


async def test_battery_capacity_entity_units_are_normalized(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_defaults(hass)
    _set(hass, CAPACITY, "16000", "Wh", state_class="measurement")
    result = runtime_api.calculate_runtime(
        hass,
        _params(
            capacity_source="entity",
            capacity_entity=CAPACITY,
            capacity_value=None,
            capacity_unit=None,
        ),
    )
    assert result["status"] == RUNTIME_STATUS_OK
    assert result["capacity_kwh"] == pytest.approx(16.0)
    assert result["capacity_source"] == "entity"
    assert result["capacity_details"]["raw_value"] == pytest.approx(16000.0)
    assert result["capacity_details"]["unit"] == "Wh"
    assert result["value"] == 20160

    _set(hass, CAPACITY, "16", "kWh", state_class="measurement")
    result_kwh = runtime_api.calculate_runtime(
        hass, _params(capacity_source="entity", capacity_entity=CAPACITY)
    )
    assert result_kwh["value"] == 20160


@pytest.mark.parametrize(
    "value,unit", [("0", "kWh"), ("-1", "kWh"), ("nan", "kWh"), ("abc", "kWh")]
)
async def test_manual_capacity_rejects_invalid_values(
    hass: HomeAssistant, freezer, value: str, unit: str
) -> None:
    freezer.move_to(FROZEN)
    _set_defaults(hass)
    result = runtime_api.calculate_runtime(
        hass,
        _params(capacity_source="manual", capacity_value=value, capacity_unit=unit),
    )
    _assert_no_value(result, RUNTIME_STATUS_INVALID_CAPACITY)
    assert result["error_field"] == "capacity_value"


async def test_manual_capacity_rejects_wrong_unit_and_missing_value(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    _set_defaults(hass)
    wrong = runtime_api.calculate_runtime(
        hass, _params(capacity_source="manual", capacity_value=16, capacity_unit="MWh")
    )
    _assert_no_value(wrong, RUNTIME_STATUS_INVALID_UNIT)
    assert wrong["error_field"] == "capacity_unit"
    missing = runtime_api.calculate_runtime(
        hass, _params(capacity_source="manual", capacity_value=None)
    )
    _assert_no_value(missing, RUNTIME_STATUS_NOT_CONFIGURED)
    assert missing["error_field"] == "capacity_value"


async def test_capacity_entity_rejects_counter_and_invalid_state(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    _set_defaults(hass)
    params = _params(capacity_source="entity", capacity_entity=CAPACITY)
    _set(hass, CAPACITY, "16", "kWh", state_class="total_increasing")
    _assert_no_value(runtime_api.calculate_runtime(hass, params), RUNTIME_STATUS_INVALID_UNIT)
    _set(hass, CAPACITY, "0", "kWh", state_class="measurement")
    _assert_no_value(runtime_api.calculate_runtime(hass, params), RUNTIME_STATUS_INVALID_CAPACITY)
    _set(hass, CAPACITY, "16", "Ah", state_class="measurement")
    _assert_no_value(runtime_api.calculate_runtime(hass, params), RUNTIME_STATUS_INVALID_UNIT)
    _set(hass, CAPACITY, "unavailable", "kWh", state_class="measurement")
    _assert_no_value(runtime_api.calculate_runtime(hass, params), RUNTIME_STATUS_UNAVAILABLE)
    _assert_no_value(
        runtime_api.calculate_runtime(
            hass, _params(capacity_source="entity", capacity_entity="sensor.missing")
        ),
        RUNTIME_STATUS_UNAVAILABLE,
    )


async def test_current_soc_is_always_a_live_entity(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_defaults(hass, soc="80")
    ok = runtime_api.calculate_runtime(hass, _params())
    assert ok["status"] == RUNTIME_STATUS_OK
    # A static/manual SOC payload has no equivalent in the new model.
    for overrides in (
        {"soc_entity": None},
        {"soc_entity": None, "soc_source": "manual", "soc_value": 80},
    ):
        result = runtime_api.calculate_runtime(hass, _params(**overrides))
        _assert_no_value(result, RUNTIME_STATUS_NOT_CONFIGURED)
        assert result["error_field"] == "soc_entity"

    for value, unit, status in (
        ("unknown", "%", RUNTIME_STATUS_UNAVAILABLE),
        ("unavailable", "%", RUNTIME_STATUS_UNAVAILABLE),
        ("80", "W", RUNTIME_STATUS_INVALID_UNIT),
        ("101", "%", RUNTIME_STATUS_INVALID_VALUE),
        ("-1", "%", RUNTIME_STATUS_INVALID_VALUE),
        ("abc", "%", RUNTIME_STATUS_INVALID_VALUE),
    ):
        _set(hass, SOC, value, unit)
        result = runtime_api.calculate_runtime(hass, _params())
        _assert_no_value(result, status)
        assert result["error_field"] == "soc_entity"


async def test_soc_below_reserve_and_equal_reserve(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_defaults(hass, soc="9")
    below = runtime_api.calculate_runtime(hass, _params())
    _assert_no_value(below, RUNTIME_STATUS_SOC_BELOW_MIN)
    assert below["available_energy_kwh"] == pytest.approx(0.0)
    _set_defaults(hass, soc="10")
    equal = runtime_api.calculate_runtime(hass, _params())
    assert equal["status"] == RUNTIME_STATUS_OK
    assert equal["available_energy_kwh"] == pytest.approx(0.0)
    assert equal["value"] == 0


async def test_zero_load_reports_no_load_without_infinite_time(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    _set_defaults(hass, load="0", load_unit="W")
    result = runtime_api.calculate_runtime(hass, _params())
    assert result["status"] == RUNTIME_STATUS_NO_LOAD
    assert result["value"] is None
    assert result["valid_until"] is not None
    assert result["load_power_w"] == pytest.approx(0.0)
    assert result["available_energy_kwh"] == pytest.approx(11.2)


async def test_load_watts_and_kilowatts_are_equivalent(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_defaults(hass, load="2000", load_unit="W")
    watts = runtime_api.calculate_runtime(hass, _params())
    _set_defaults(hass, load="2", load_unit="kW")
    kilowatts = runtime_api.calculate_runtime(hass, _params())
    assert watts["status"] == kilowatts["status"] == RUNTIME_STATUS_OK
    assert watts["load_power_w"] == kilowatts["load_power_w"] == pytest.approx(2000.0)
    assert watts["value"] == kilowatts["value"] == 20160


async def test_load_rejects_energy_negative_wrong_unit_and_missing(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    _set_defaults(hass)
    for attrs, value, unit, status in (
        ({"device_class": "energy"}, "2", "kWh", RUNTIME_STATUS_INVALID_UNIT),
        ({"state_class": "total_increasing"}, "2", "W", RUNTIME_STATUS_INVALID_UNIT),
        ({}, "-2", "kW", RUNTIME_STATUS_INVALID_VALUE),
        ({}, "abc", "kW", RUNTIME_STATUS_INVALID_VALUE),
        ({}, "0", "kWh", RUNTIME_STATUS_INVALID_UNIT),
        ({}, "unknown", "W", RUNTIME_STATUS_UNAVAILABLE),
    ):
        _set(hass, LOAD, value, unit, **attrs)
        result = runtime_api.calculate_runtime(hass, _params())
        _assert_no_value(result, status)
        assert result["error_field"] == "load_entity"
    _assert_no_value(
        runtime_api.calculate_runtime(hass, _params(load_entity=None)),
        RUNTIME_STATUS_NOT_CONFIGURED,
    )
    _assert_no_value(
        runtime_api.calculate_runtime(hass, _params(load_entity="sensor.missing")),
        RUNTIME_STATUS_UNAVAILABLE,
    )


async def test_min_and_max_soc_defaults_manual_and_entity_sources(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    _set_defaults(hass, soc="90")
    defaults = runtime_api.calculate_runtime(hass, _params(min_soc=None, max_soc=None))
    assert defaults["min_soc_percent"] == pytest.approx(10.0)
    assert defaults["max_soc_percent"] == pytest.approx(100.0)
    assert defaults["sources"]["min_soc"]["source"] == "manual"
    assert defaults["sources"]["max_soc"]["source"] == "manual"

    _set(hass, MIN_SOC, "20", "%")
    _set(hass, MAX_SOC, "85", "%")
    entity = runtime_api.calculate_runtime(
        hass,
        _params(
            min_soc_source="entity",
            min_soc_entity=MIN_SOC,
            max_soc_source="entity",
            max_soc_entity=MAX_SOC,
        ),
    )
    assert entity["status"] == RUNTIME_STATUS_OK
    assert entity["min_soc_percent"] == pytest.approx(20.0)
    assert entity["max_soc_percent"] == pytest.approx(85.0)
    assert entity["effective_soc_percent"] == pytest.approx(85.0)
    assert entity["available_energy_kwh"] == pytest.approx(16 * 65 / 100)
    assert entity["sources"]["min_soc"]["entity_id"] == MIN_SOC
    assert entity["sources"]["max_soc"]["entity_id"] == MAX_SOC


@pytest.mark.parametrize(
    "field,value,status",
    [
        ("min_soc", -1, RUNTIME_STATUS_INVALID_MIN_SOC),
        ("min_soc", 101, RUNTIME_STATUS_INVALID_MIN_SOC),
        ("min_soc", "abc", RUNTIME_STATUS_INVALID_MIN_SOC),
        ("max_soc", -1, RUNTIME_STATUS_INVALID_MAX_SOC),
        ("max_soc", 101, RUNTIME_STATUS_INVALID_MAX_SOC),
        ("max_soc", "abc", RUNTIME_STATUS_INVALID_MAX_SOC),
    ],
)
async def test_manual_soc_limits_reject_invalid_values(
    hass: HomeAssistant, freezer, field: str, value: Any, status: str
) -> None:
    freezer.move_to(FROZEN)
    _set_defaults(hass)
    result = runtime_api.calculate_runtime(hass, _params(**{field: value}))
    _assert_no_value(result, status)
    assert result["error_field"] == field


async def test_soc_limit_entities_reject_invalid_state_and_unit(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    _set_defaults(hass)
    params = _params(min_soc_source="entity", min_soc_entity=MIN_SOC)
    _assert_no_value(runtime_api.calculate_runtime(hass, params), RUNTIME_STATUS_UNAVAILABLE)
    _set(hass, MIN_SOC, "20", "W")
    _assert_no_value(runtime_api.calculate_runtime(hass, params), RUNTIME_STATUS_INVALID_UNIT)
    _set(hass, MIN_SOC, "120", "%")
    _assert_no_value(runtime_api.calculate_runtime(hass, params), RUNTIME_STATUS_INVALID_MIN_SOC)
    max_params = _params(max_soc_source="entity", max_soc_entity=MAX_SOC)
    _set(hass, MAX_SOC, "unavailable", "%")
    _assert_no_value(runtime_api.calculate_runtime(hass, max_params), RUNTIME_STATUS_UNAVAILABLE)
    _set(hass, MAX_SOC, "95", "%")
    assert runtime_api.calculate_runtime(hass, max_params)["max_soc_percent"] == 95.0


@pytest.mark.parametrize(("minimum", "maximum"), [(10, 10), (60, 40), (0, 0), (100, 100)])
async def test_min_soc_must_be_lower_than_max_soc(
    hass: HomeAssistant, freezer, minimum: int, maximum: int
) -> None:
    freezer.move_to(FROZEN)
    _set_defaults(hass)
    result = runtime_api.calculate_runtime(hass, _params(min_soc=minimum, max_soc=maximum))
    _assert_no_value(result, RUNTIME_STATUS_INVALID_SOC_RANGE)
    assert result["error_field"] == "min_soc"


async def test_stale_load_or_soc_is_rejected(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_defaults(hass)
    now = dt_util.utcnow()
    fresh = runtime_api.calculate_runtime(hass, _params())
    assert fresh["status"] == RUNTIME_STATUS_OK
    assert fresh["valid_until"] is not None

    stale_load = dt_util.utcnow().timestamp() - MAX_RUNTIME_INPUT_AGE_SECONDS - 1
    fake_load = SimpleNamespace(
        state="2000",
        attributes={"unit_of_measurement": "W"},
        last_reported=stale_load,
    )
    fake_soc = SimpleNamespace(
        state="80",
        attributes={"unit_of_measurement": "%"},
        last_reported=now.timestamp(),
    )
    fake_hass = SimpleNamespace(
        states=SimpleNamespace(get=lambda entity_id: fake_load if entity_id == LOAD else fake_soc)
    )
    stale = runtime_api.calculate_runtime(fake_hass, _params())
    _assert_no_value(stale, RUNTIME_STATUS_STALE_DATA)
    assert stale["error_field"] == "load_entity"
    assert stale["load_power_w"] is None
    assert stale["load_power_kw"] is None

    fake_load.last_reported = now.timestamp()
    fake_soc.last_reported = stale_load
    stale_soc = runtime_api.calculate_runtime(fake_hass, _params())
    _assert_no_value(stale_soc, RUNTIME_STATUS_STALE_DATA)
    assert stale_soc["error_field"] == "soc_entity"
    assert stale_soc["load_power_w"] is None
    assert stale_soc["load_power_kw"] is None
    assert stale_soc["soc_percent"] is None


async def test_stale_data_never_returns_previous_load_or_measurements(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    _set_defaults(hass, load="1910", load_unit="W")
    fresh = runtime_api.calculate_runtime(hass, _params())
    assert fresh["status"] == RUNTIME_STATUS_OK
    assert fresh["load_power_w"] == pytest.approx(1910.0)
    assert fresh["load_power_kw"] == pytest.approx(1.91)
    assert fresh["soc_percent"] == pytest.approx(80.0)

    freezer.move_to("2026-12-31 12:05:01+00:00")
    stale = runtime_api.calculate_runtime(hass, _params())
    _assert_no_value(stale, RUNTIME_STATUS_STALE_DATA)
    assert stale["error_field"] == "load_entity"
    assert stale["load_power_w"] is None
    assert stale["load_power_kw"] is None
    assert stale["soc_percent"] is None
    assert stale["available_energy_kwh"] is None
    load_source = stale["sources"]["load"]
    assert load_source["status"] == RUNTIME_STATUS_STALE_DATA
    assert "value" not in load_source
    assert "value_w" not in load_source
    assert "value_kw" not in load_source

    # A fresh load after expiry is accepted again, but a stale SOC still blocks
    # the calculation without returning the fresh load as an overall result.
    _set(hass, LOAD, "1910", "W")
    stale_soc = runtime_api.calculate_runtime(hass, _params())
    _assert_no_value(stale_soc, RUNTIME_STATUS_STALE_DATA)
    assert stale_soc["error_field"] == "soc_entity"
    assert stale_soc["load_power_w"] is None
    assert stale_soc["load_power_kw"] is None
    assert stale_soc["soc_percent"] is None
    assert stale_soc["sources"]["soc"]["status"] == RUNTIME_STATUS_STALE_DATA
    assert "value" not in stale_soc["sources"]["soc"]

    _set(hass, SOC, "80", "%")
    recovered = runtime_api.calculate_runtime(hass, _params())
    assert recovered["status"] == RUNTIME_STATUS_OK
    assert recovered["load_power_w"] == pytest.approx(1910.0)
    assert recovered["soc_percent"] == pytest.approx(80.0)


async def test_valid_until_uses_oldest_live_input(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_defaults(hass)
    now = dt_util.utcnow().timestamp()
    fake_load = SimpleNamespace(
        state="2000",
        attributes={"unit_of_measurement": "W"},
        last_reported=now - 100,
    )
    fake_soc = SimpleNamespace(
        state="80",
        attributes={"unit_of_measurement": "%"},
        last_reported=now - 20,
    )
    fake_hass = SimpleNamespace(
        states=SimpleNamespace(get=lambda entity_id: fake_load if entity_id == LOAD else fake_soc)
    )
    result = runtime_api.calculate_runtime(fake_hass, _params())
    assert result["status"] == RUNTIME_STATUS_OK
    assert result["valid_until"] == pytest.approx(
        now - 100 + MAX_RUNTIME_INPUT_AGE_SECONDS, abs=0.01
    )


async def test_permissions_do_not_leak_denied_entity_metadata(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_defaults(hass)
    _set(hass, CAPACITY, "16", "kWh")
    allowed = {LOAD, SOC, CAPACITY, MIN_SOC, MAX_SOC}
    params = _params(capacity_source="entity", capacity_entity=CAPACITY)
    assert (
        runtime_api.calculate_runtime(hass, params, allowed_entities=frozenset(allowed))["status"]
        == RUNTIME_STATUS_OK
    )
    denied = runtime_api.calculate_runtime(hass, params, allowed_entities=frozenset({LOAD, SOC}))
    missing = runtime_api.calculate_runtime(
        hass,
        _params(capacity_source="entity", capacity_entity="sensor.missing"),
        allowed_entities=frozenset({LOAD, SOC}),
    )
    for field in ("status", "value", "capacity_kwh", "capacity_details", "valid_until"):
        assert denied.get(field) == missing.get(field)
    assert denied["status"] == RUNTIME_STATUS_UNAVAILABLE
    assert denied["capacity_details"] is None


async def test_removed_v2_profile_payload_is_not_active(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_defaults(hass)
    old_payload = {
        "mode": "calculated",
        "capacity_source": "auto",
        "profile": "deye_se_f16_c_lv",
        "modules": 2,
        "efficiency_source": "default",
        "load_entity": LOAD,
        "soc_entity": SOC,
    }
    result = runtime_api.calculate_runtime(hass, old_payload)
    _assert_no_value(result, RUNTIME_STATUS_NOT_CONFIGURED)
    assert result["error_field"] == "schema_version"
    for removed in ("profile", "recognition", "available_profiles", "soc_manual"):
        assert removed not in result


async def test_websocket_simple_roundtrip_and_removed_fields_rejected(
    hass: HomeAssistant, hass_ws_client
) -> None:
    _set_defaults(hass)
    await setup_monitor(hass, register_service=False, notify=None)
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": WS_TYPE_RUNTIME_CALCULATE, **_params()})
    response = await ws.receive_json()
    assert response["success"] is True
    result = response["result"]
    assert result["status"] == RUNTIME_STATUS_OK
    assert result["value"] == 20160
    assert result["available_energy_kwh"] == pytest.approx(11.2)
    assert result["schema_version"] == 3
    assert "profile" not in result

    await ws.send_json_auto_id(
        {
            "type": WS_TYPE_RUNTIME_CALCULATE,
            "mode": "calculated",
            "capacity_source": "auto",
            "profile": "deye_se_f16_c_lv",
            "load_entity": LOAD,
            "soc_entity": SOC,
        }
    )
    rejected = await ws.receive_json()
    assert rejected["success"] is False
    assert rejected["error"]["code"] == "invalid_format"
    await ws.close()
