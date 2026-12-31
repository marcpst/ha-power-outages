"""Backend calculation operation for per-card battery runtime."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.power_outages import runtime_api
from custom_components.power_outages.const import (
    CARD_RUNTIME_MODE_CALCULATED,
    CARD_RUNTIME_MODE_DISABLED,
    CARD_RUNTIME_MODE_SENSOR,
    WS_TYPE_RUNTIME_CALCULATE,
)
from custom_components.power_outages.runtime import (
    MAX_RUNTIME_INPUT_AGE_SECONDS,
    RUNTIME_STATUS_DISABLED,
    RUNTIME_STATUS_INVALID_CAPACITY,
    RUNTIME_STATUS_INVALID_EFFICIENCY,
    RUNTIME_STATUS_INVALID_ENTITY,
    RUNTIME_STATUS_INVALID_MIN_SOC,
    RUNTIME_STATUS_INVALID_MODE,
    RUNTIME_STATUS_INVALID_UNIT,
    RUNTIME_STATUS_INVALID_VALUE,
    RUNTIME_STATUS_NO_LOAD,
    RUNTIME_STATUS_NOT_CONFIGURED,
    RUNTIME_STATUS_OK,
    RUNTIME_STATUS_SOC_BELOW_MIN,
    RUNTIME_STATUS_STALE,
    RUNTIME_STATUS_UNAVAILABLE,
)
from tests.helpers import GRID, advance, setup_monitor

LOAD = "sensor.synthetic_house_load"
SOC = "sensor.synthetic_battery_soc"
RUNTIME = "sensor.synthetic_house_runtime"
FROZEN = "2026-12-30 12:00:00+00:00"


def _set_sensor(
    hass: HomeAssistant,
    entity_id: str,
    value: Any,
    unit: str | None = None,
    **attributes: Any,
) -> None:
    attrs = dict(attributes)
    if unit is not None:
        attrs["unit_of_measurement"] = unit
    hass.states.async_set(entity_id, str(value), attrs)


def _set_inputs(
    hass: HomeAssistant,
    *,
    load: Any = "2000",
    load_unit: str | None = "W",
    soc: Any = "80",
    soc_unit: str | None = "%",
) -> None:
    _set_sensor(
        hass,
        LOAD,
        load,
        load_unit,
        device_class="power",
        state_class="measurement",
    )
    _set_sensor(
        hass,
        SOC,
        soc,
        soc_unit,
        device_class="battery",
        state_class="measurement",
    )


def _params(**overrides: Any) -> dict[str, Any]:
    params: dict[str, Any] = {
        "mode": CARD_RUNTIME_MODE_CALCULATED,
        "load_entity": LOAD,
        "soc_entity": SOC,
        "capacity_kwh": 16,
        "min_soc": 10,
        "efficiency": 95,
    }
    params.update(overrides)
    return params


def _assert_no_value(result: dict[str, Any], status: str) -> None:
    assert result["value"] is None
    assert result["status"] == status


def _format_hms(seconds: int) -> str:
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


# ---------------------------------------------------------------------------
# Calculation, units, bounds
# ---------------------------------------------------------------------------


async def test_control_example_returns_19152_seconds(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    result = runtime_api.calculate_runtime(hass, _params())
    assert result["status"] == RUNTIME_STATUS_OK
    assert result["value"] == 19152
    assert result["available_energy_wh"] == pytest.approx(10640.0)
    assert result["load_power_w"] == pytest.approx(2000.0)
    assert result["soc_percent"] == pytest.approx(80.0)
    assert result["capacity_kwh"] == pytest.approx(16.0)
    assert result["min_soc_percent"] == pytest.approx(10.0)
    assert result["efficiency_percent"] == pytest.approx(95.0)
    assert result["mode"] == CARD_RUNTIME_MODE_CALCULATED
    assert result["source"] == "estimate"
    assert result["estimate"] is True
    assert result["enabled"] is True
    assert _format_hms(result["value"]) == "05:19:12"


async def test_load_watts_and_kilowatts_are_equivalent(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass, load="2000", load_unit="W")
    watts = runtime_api.calculate_runtime(hass, _params())
    _set_inputs(hass, load="2", load_unit="kW")
    kilowatts = runtime_api.calculate_runtime(hass, _params())
    assert watts["status"] == kilowatts["status"] == RUNTIME_STATUS_OK
    assert watts["value"] == kilowatts["value"] == 19152
    assert kilowatts["load_power_w"] == pytest.approx(2000.0)


@pytest.mark.parametrize(
    ("value", "unit", "status"),
    [
        ("12.4", "kWh", RUNTIME_STATUS_INVALID_UNIT),
        ("12.4", "Wh", RUNTIME_STATUS_INVALID_UNIT),
        ("80", "%", RUNTIME_STATUS_INVALID_UNIT),
        ("2000", None, RUNTIME_STATUS_INVALID_UNIT),
        ("-10", "W", RUNTIME_STATUS_INVALID_VALUE),
        ("n/a", "W", RUNTIME_STATUS_UNAVAILABLE),
        ("unknown", "W", RUNTIME_STATUS_UNAVAILABLE),
        ("unavailable", "W", RUNTIME_STATUS_UNAVAILABLE),
        ("none", "W", RUNTIME_STATUS_UNAVAILABLE),
        ("", "W", RUNTIME_STATUS_UNAVAILABLE),
    ],
)
async def test_invalid_load_inputs_never_produce_a_value(
    hass: HomeAssistant, freezer, value, unit, status
) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    _set_sensor(hass, LOAD, value, unit, device_class="power", state_class="measurement")
    result = runtime_api.calculate_runtime(hass, _params())
    _assert_no_value(result, status)


async def test_energy_counter_is_rejected_even_with_plausible_unit(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    # A cumulative energy counter labelled as energy must never be treated as load,
    # regardless of its numeric value or a misconfigured unit.
    _set_sensor(
        hass,
        LOAD,
        "2000",
        "W",
        device_class="energy",
        state_class="total_increasing",
    )
    result = runtime_api.calculate_runtime(hass, _params())
    _assert_no_value(result, RUNTIME_STATUS_INVALID_UNIT)


async def test_deye_today_energy_import_is_not_load(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_sensor(
        hass,
        "sensor.deye_falownik_today_energy_import",
        "12.4",
        "kWh",
        device_class="energy",
        state_class="total_increasing",
    )
    _set_sensor(hass, SOC, "80", "%", device_class="battery", state_class="measurement")
    result = runtime_api.calculate_runtime(
        hass,
        _params(load_entity="sensor.deye_falownik_today_energy_import"),
    )
    _assert_no_value(result, RUNTIME_STATUS_INVALID_UNIT)


@pytest.mark.parametrize(
    ("soc", "min_soc", "status", "value"),
    [
        ("0", 0, RUNTIME_STATUS_OK, 0),
        ("100", 10, RUNTIME_STATUS_OK, 24624),
        ("10", 10, RUNTIME_STATUS_OK, 0),
        ("5", 10, RUNTIME_STATUS_SOC_BELOW_MIN, None),
        ("-1", 0, RUNTIME_STATUS_INVALID_VALUE, None),
        ("101", 0, RUNTIME_STATUS_INVALID_VALUE, None),
        ("abc", 0, RUNTIME_STATUS_UNAVAILABLE, None),
        ("unknown", 0, RUNTIME_STATUS_UNAVAILABLE, None),
        ("unavailable", 0, RUNTIME_STATUS_UNAVAILABLE, None),
    ],
)
async def test_soc_bounds_and_min_soc_behaviour(
    hass: HomeAssistant, freezer, soc, min_soc, status, value
) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass, soc=soc)
    result = runtime_api.calculate_runtime(hass, _params(min_soc=min_soc))
    assert result["status"] == status
    assert result["value"] == value


async def test_soc_equal_to_min_soc_is_zero_runtime_not_error(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass, soc="10")
    result = runtime_api.calculate_runtime(hass, _params(min_soc=10))
    assert result["status"] == RUNTIME_STATUS_OK
    assert result["value"] == 0
    assert result["available_energy_wh"] == pytest.approx(0.0)


async def test_soc_below_min_soc_returns_status_without_value(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass, soc="9.9")
    result = runtime_api.calculate_runtime(hass, _params(min_soc=10))
    _assert_no_value(result, RUNTIME_STATUS_SOC_BELOW_MIN)


@pytest.mark.parametrize(
    ("load", "load_unit"),
    [("0", "W"), ("0.0", "kW"), ("0", "kW")],
)
async def test_zero_load_returns_no_load_not_infinite(
    hass: HomeAssistant, freezer, load, load_unit
) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass, load=load, load_unit=load_unit)
    result = runtime_api.calculate_runtime(hass, _params())
    _assert_no_value(result, RUNTIME_STATUS_NO_LOAD)
    assert result["load_power_w"] == pytest.approx(0.0)
    assert "Infinity" not in str(result)


async def test_missing_load_and_soc_entities_are_unavailable(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_sensor(hass, SOC, "80", "%")
    result = runtime_api.calculate_runtime(hass, _params())
    _assert_no_value(result, RUNTIME_STATUS_UNAVAILABLE)
    _set_sensor(hass, LOAD, "2000", "W")
    hass.states.async_remove(SOC)
    result = runtime_api.calculate_runtime(hass, _params())
    _assert_no_value(result, RUNTIME_STATUS_UNAVAILABLE)


@pytest.mark.parametrize(
    "capacity",
    [0, -1, -16, "abc", "nan", "inf", 1000.1],
)
async def test_invalid_capacity_rejected(hass: HomeAssistant, freezer, capacity) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    result = runtime_api.calculate_runtime(hass, _params(capacity_kwh=capacity))
    _assert_no_value(result, RUNTIME_STATUS_INVALID_CAPACITY)
    assert result["error_field"] == "capacity_kwh"


@pytest.mark.parametrize("capacity", [None, ""])
async def test_missing_capacity_is_not_configured(hass: HomeAssistant, freezer, capacity) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    result = runtime_api.calculate_runtime(hass, _params(capacity_kwh=capacity))
    _assert_no_value(result, RUNTIME_STATUS_NOT_CONFIGURED)
    assert result["error_field"] == "capacity_kwh"


@pytest.mark.parametrize("efficiency", [0, -1, 100.1, 150, "abc", "nan", "inf"])
async def test_invalid_efficiency_rejected(hass: HomeAssistant, freezer, efficiency) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    result = runtime_api.calculate_runtime(hass, _params(efficiency=efficiency))
    _assert_no_value(result, RUNTIME_STATUS_INVALID_EFFICIENCY)
    assert result["error_field"] == "efficiency"


@pytest.mark.parametrize("min_soc", [-0.1, 100.1, 150, "abc", "nan", "inf"])
async def test_invalid_min_soc_rejected(hass: HomeAssistant, freezer, min_soc) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    result = runtime_api.calculate_runtime(hass, _params(min_soc=min_soc))
    _assert_no_value(result, RUNTIME_STATUS_INVALID_MIN_SOC)
    assert result["error_field"] == "min_soc"


async def test_missing_entities_are_not_configured(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    for field in ("load_entity", "soc_entity"):
        result = runtime_api.calculate_runtime(hass, _params(**{field: None}))
        _assert_no_value(result, RUNTIME_STATUS_NOT_CONFIGURED)
        assert result["error_field"] == field


@pytest.mark.parametrize("field", ["load_entity", "soc_entity"])
async def test_invalid_entity_format_rejected(hass: HomeAssistant, freezer, field) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    result = runtime_api.calculate_runtime(hass, _params(**{field: "not an entity"}))
    _assert_no_value(result, RUNTIME_STATUS_INVALID_ENTITY)
    assert result["error_field"] == field


async def test_min_soc_and_efficiency_defaults_when_omitted(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    params = _params()
    params.pop("min_soc")
    params.pop("efficiency")
    result = runtime_api.calculate_runtime(hass, params)
    assert result["status"] == RUNTIME_STATUS_OK
    assert result["min_soc_percent"] == pytest.approx(0.0)
    assert result["efficiency_percent"] == pytest.approx(100.0)
    assert result["value"] == 23040


# ---------------------------------------------------------------------------
# Changing inputs, multiple configurations and freshness
# ---------------------------------------------------------------------------


async def test_recalculation_after_load_and_soc_changes(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    first = runtime_api.calculate_runtime(hass, _params())
    assert first["value"] == 19152
    _set_sensor(hass, LOAD, "1000", "W", device_class="power", state_class="measurement")
    second = runtime_api.calculate_runtime(hass, _params())
    assert second["value"] == 38304
    assert second["load_power_w"] == pytest.approx(1000.0)
    _set_sensor(hass, SOC, "50", "%", device_class="battery", state_class="measurement")
    third = runtime_api.calculate_runtime(hass, _params())
    assert third["soc_percent"] == pytest.approx(50.0)
    assert third["available_energy_wh"] == pytest.approx(6080.0)
    assert third["value"] == 21888


async def test_multiple_card_configurations_are_independent(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_sensor(hass, "sensor.house_a_load", "2000", "W", device_class="power")
    _set_sensor(hass, "sensor.house_a_soc", "80", "%", device_class="battery")
    _set_sensor(hass, "sensor.house_b_load", "500", "W", device_class="power")
    _set_sensor(hass, "sensor.house_b_soc", "60", "%", device_class="battery")
    card_a = _params(
        load_entity="sensor.house_a_load",
        soc_entity="sensor.house_a_soc",
        capacity_kwh=16,
        min_soc=10,
        efficiency=95,
    )
    card_b = _params(
        load_entity="sensor.house_b_load",
        soc_entity="sensor.house_b_soc",
        capacity_kwh=10,
        min_soc=20,
        efficiency=90,
    )
    result_a = runtime_api.calculate_runtime(hass, card_a)
    result_b = runtime_api.calculate_runtime(hass, card_b)
    assert result_a["value"] == 19152
    assert result_b["available_energy_wh"] == pytest.approx(3600.0)
    assert result_b["value"] == 25920
    # Changing one card's inputs/config never alters the other card's result.
    _set_sensor(hass, "sensor.house_a_load", "1000", "W", device_class="power")
    result_a2 = runtime_api.calculate_runtime(hass, card_a)
    result_b2 = runtime_api.calculate_runtime(hass, card_b)
    assert result_a2["value"] == 38304
    assert result_b2["value"] == result_b["value"]


async def test_stale_inputs_return_stale_without_value(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    fresh = runtime_api.calculate_runtime(hass, _params())
    assert fresh["status"] == RUNTIME_STATUS_OK
    assert fresh["valid_until"] is not None
    await advance(hass, freezer, MAX_RUNTIME_INPUT_AGE_SECONDS + 1)
    stale = runtime_api.calculate_runtime(hass, _params())
    _assert_no_value(stale, RUNTIME_STATUS_STALE)
    assert stale["valid_until"] is None
    # A fresh report makes the next call valid again.
    _set_inputs(hass)
    refreshed = runtime_api.calculate_runtime(hass, _params())
    assert refreshed["status"] == RUNTIME_STATUS_OK


async def test_stale_sensor_only_invalidates_soc_after_expiry(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    await advance(hass, freezer, 290)
    _set_sensor(hass, LOAD, "2000", "W", device_class="power")  # fresh load only
    await advance(hass, freezer, 11)
    stale = runtime_api.calculate_runtime(hass, _params())
    _assert_no_value(stale, RUNTIME_STATUS_STALE)


async def test_valid_until_reflects_oldest_input(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    await advance(hass, freezer, 100)
    _set_sensor(hass, LOAD, "2000", "W", device_class="power")
    result = runtime_api.calculate_runtime(hass, _params())
    now = dt_util.utcnow().timestamp()
    assert result["valid_until"] == pytest.approx(now + MAX_RUNTIME_INPUT_AGE_SECONDS - 100, abs=1)


# ---------------------------------------------------------------------------
# Sensor, disabled and invalid modes
# ---------------------------------------------------------------------------


async def test_sensor_mode_converts_units_and_reports_status(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    for value, unit, expected in [
        ("3600", "s", 3600),
        ("48", "min", 2880),
        ("1.5", "h", 5400),
        ("2", "d", 172800),
    ]:
        _set_sensor(hass, RUNTIME, value, unit)
        result = runtime_api.calculate_runtime(
            hass,
            {"mode": CARD_RUNTIME_MODE_SENSOR, "runtime_entity": RUNTIME},
        )
        assert result["status"] == RUNTIME_STATUS_OK
        assert result["value"] == expected
        assert result["estimate"] is False
        assert result["source"] == "runtime_entity"
        assert result["mode"] == CARD_RUNTIME_MODE_SENSOR
        assert result["valid_until"] is not None


async def test_sensor_mode_handles_invalid_values_and_missing_entity(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    params = {"mode": CARD_RUNTIME_MODE_SENSOR, "runtime_entity": RUNTIME}
    _assert_no_value(runtime_api.calculate_runtime(hass, params), RUNTIME_STATUS_UNAVAILABLE)
    _set_sensor(hass, RUNTIME, "48", "min")
    hass.states.async_remove(RUNTIME)
    _assert_no_value(runtime_api.calculate_runtime(hass, params), RUNTIME_STATUS_UNAVAILABLE)
    _set_sensor(hass, RUNTIME, "48", "W")
    _assert_no_value(runtime_api.calculate_runtime(hass, params), RUNTIME_STATUS_INVALID_UNIT)
    _set_sensor(hass, RUNTIME, "-1", "min")
    _assert_no_value(runtime_api.calculate_runtime(hass, params), RUNTIME_STATUS_INVALID_VALUE)
    _set_sensor(hass, RUNTIME, "unknown", "min")
    _assert_no_value(runtime_api.calculate_runtime(hass, params), RUNTIME_STATUS_UNAVAILABLE)
    _assert_no_value(
        runtime_api.calculate_runtime(hass, {"mode": CARD_RUNTIME_MODE_SENSOR}),
        RUNTIME_STATUS_NOT_CONFIGURED,
    )
    _assert_no_value(
        runtime_api.calculate_runtime(
            hass, {"mode": CARD_RUNTIME_MODE_SENSOR, "runtime_entity": "bad"}
        ),
        RUNTIME_STATUS_INVALID_ENTITY,
    )


async def test_sensor_mode_staleness(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_sensor(hass, RUNTIME, "48", "min")
    params = {"mode": CARD_RUNTIME_MODE_SENSOR, "runtime_entity": RUNTIME}
    assert runtime_api.calculate_runtime(hass, params)["status"] == RUNTIME_STATUS_OK
    await advance(hass, freezer, MAX_RUNTIME_INPUT_AGE_SECONDS + 1)
    _assert_no_value(runtime_api.calculate_runtime(hass, params), RUNTIME_STATUS_STALE)
    _set_sensor(hass, RUNTIME, "30", "min")
    assert runtime_api.calculate_runtime(hass, params)["value"] == 1800


async def test_disabled_mode_does_not_read_states() -> None:
    class _NoReadStates:
        def get(self, *_args: Any, **_kwargs: Any) -> Any:
            raise AssertionError("disabled mode must not read entity states")

    fake_hass = SimpleNamespace(states=_NoReadStates())
    result = runtime_api.calculate_runtime(
        fake_hass,
        {
            "mode": CARD_RUNTIME_MODE_DISABLED,
            "load_entity": LOAD,
            "soc_entity": SOC,
            "capacity_kwh": "not-a-number",
        },
    )
    _assert_no_value(result, RUNTIME_STATUS_DISABLED)
    assert result["enabled"] is False
    assert result["source"] == "none"
    assert result["estimate"] is False


async def test_invalid_mode_is_reported(hass: HomeAssistant) -> None:
    result = runtime_api.calculate_runtime(hass, {"mode": "surprise"})
    _assert_no_value(result, RUNTIME_STATUS_INVALID_MODE)
    assert result["error_field"] == "mode"


# ---------------------------------------------------------------------------
# Real Home Assistant WebSocket registration and communication
# ---------------------------------------------------------------------------


async def test_websocket_command_roundtrip_and_errors(hass: HomeAssistant, hass_ws_client) -> None:
    _set_inputs(hass)
    _set_sensor(hass, RUNTIME, "48", "min")
    hass.states.async_set(GRID, "on")
    await setup_monitor(hass)
    ws = await hass_ws_client(hass)

    await ws.send_json_auto_id({"type": WS_TYPE_RUNTIME_CALCULATE, **_params()})
    response = await ws.receive_json()
    assert response["success"] is True
    assert response["result"]["status"] == RUNTIME_STATUS_OK
    assert response["result"]["value"] == 19152

    await ws.send_json_auto_id(
        {
            "type": WS_TYPE_RUNTIME_CALCULATE,
            "mode": CARD_RUNTIME_MODE_SENSOR,
            "runtime_entity": RUNTIME,
        }
    )
    sensor_response = await ws.receive_json()
    assert sensor_response["success"] is True
    assert sensor_response["result"]["value"] == 2880
    assert sensor_response["result"]["estimate"] is False

    # Invalid parameters return a structured error status, not a raw exception.
    await ws.send_json_auto_id({"type": WS_TYPE_RUNTIME_CALCULATE, **_params(capacity_kwh=0)})
    invalid = await ws.receive_json()
    assert invalid["success"] is True
    assert invalid["result"]["status"] == RUNTIME_STATUS_INVALID_CAPACITY
    assert invalid["result"]["value"] is None

    # The schema rejects an unknown mode; the card treats any failed WS call as
    # a communication error and shows only a local placeholder.
    await ws.send_json_auto_id({"type": WS_TYPE_RUNTIME_CALCULATE, "mode": "bogus"})
    rejected = await ws.receive_json()
    assert rejected["success"] is False
    assert rejected["error"]["code"] == "invalid_format"
    await ws.close()


async def test_websocket_updates_after_entity_state_change(
    hass: HomeAssistant, hass_ws_client
) -> None:
    _set_inputs(hass)
    hass.states.async_set(GRID, "on")
    await setup_monitor(hass)
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": WS_TYPE_RUNTIME_CALCULATE, **_params()})
    assert (await ws.receive_json())["result"]["value"] == 19152
    _set_sensor(hass, LOAD, "1", "kW", device_class="power")
    await ws.send_json_auto_id({"type": WS_TYPE_RUNTIME_CALCULATE, **_params()})
    assert (await ws.receive_json())["result"]["value"] == 38304
    await ws.close()


async def _restricted_ws_client(hass: HomeAssistant, hass_ws_client, policy: dict):
    from pytest_homeassistant_custom_component.common import MockUser

    user = MockUser(name="Restricted runtime user", groups=[])
    user.mock_policy(policy)
    user.add_to_hass(hass)
    refresh = await hass.auth.async_create_refresh_token(user, "runtime-api-test")
    token = hass.auth.async_create_access_token(refresh)
    return await hass_ws_client(hass, access_token=token)


async def test_websocket_enforces_home_assistant_entity_read_permissions(
    hass: HomeAssistant, hass_ws_client
) -> None:
    _set_inputs(hass)
    _set_sensor(hass, RUNTIME, "48", "min")
    _set_sensor(
        hass,
        "sensor.private_house_load",
        "500",
        "W",
        device_class="power",
        state_class="measurement",
    )
    hass.states.async_set(GRID, "on")
    await setup_monitor(hass)
    policy = {
        "entities": {
            "entity_ids": {
                LOAD: {"read": True},
                SOC: {"read": True},
            }
        }
    }
    ws = await _restricted_ws_client(hass, hass_ws_client, policy)

    # Allowed load + SOC entities still work for the restricted user.
    await ws.send_json_auto_id({"type": WS_TYPE_RUNTIME_CALCULATE, **_params()})
    allowed = await ws.receive_json()
    assert allowed["success"] is True
    assert allowed["result"]["status"] == RUNTIME_STATUS_OK
    assert allowed["result"]["value"] == 19152

    # An existing but unreadable load behaves exactly like a missing entity:
    # no state value, unit metadata, timestamp or existence leak.
    await ws.send_json_auto_id(
        {
            "type": WS_TYPE_RUNTIME_CALCULATE,
            **_params(load_entity="sensor.private_house_load"),
        }
    )
    denied = (await ws.receive_json())["result"]
    await ws.send_json_auto_id(
        {
            "type": WS_TYPE_RUNTIME_CALCULATE,
            **_params(load_entity="sensor.definitely_missing"),
        }
    )
    missing = (await ws.receive_json())["result"]
    for field in (
        "status",
        "value",
        "load_power_w",
        "soc_percent",
        "available_energy_wh",
        "valid_until",
        "error_field",
    ):
        assert denied.get(field) == missing.get(field)
    assert denied["status"] == RUNTIME_STATUS_UNAVAILABLE
    assert denied["value"] is None
    assert denied["soc_percent"] is None

    # An unreadable runtime sensor in sensor mode also yields no value or expiry.
    await ws.send_json_auto_id(
        {
            "type": WS_TYPE_RUNTIME_CALCULATE,
            "mode": CARD_RUNTIME_MODE_SENSOR,
            "runtime_entity": RUNTIME,
        }
    )
    sensor_denied = (await ws.receive_json())["result"]
    assert sensor_denied["status"] == RUNTIME_STATUS_UNAVAILABLE
    assert sensor_denied["value"] is None
    assert sensor_denied["valid_until"] is None
    await ws.close()
