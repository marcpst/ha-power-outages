"""Dedicated backend calculation operation for per-card battery runtime.

Lovelace cards call the ``power_outages/runtime_calculate`` WebSocket command
with the runtime settings of one card instance. The integration validates the
parameters, reads current Home Assistant states, runs the shared pure runtime
algorithm and returns a structured result. Nothing is stored globally and no
entity or config entry is created per card, so every card remains independent.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

import voluptuous as vol
from homeassistant.auth.permissions import filter_entity_ids_by_permission
from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.util import dt as dt_util

from .const import (
    CARD_RUNTIME_MODE_CALCULATED,
    CARD_RUNTIME_MODE_DISABLED,
    CARD_RUNTIME_MODE_SENSOR,
    CARD_RUNTIME_MODES,
    WS_TYPE_RUNTIME_CALCULATE,
)
from .runtime import (
    MAX_RUNTIME_CAPACITY_KWH,
    MAX_RUNTIME_INPUT_AGE_SECONDS,
    RUNTIME_STATUS_DISABLED,
    RUNTIME_STATUS_INVALID_CAPACITY,
    RUNTIME_STATUS_INVALID_EFFICIENCY,
    RUNTIME_STATUS_INVALID_ENTITY,
    RUNTIME_STATUS_INVALID_MIN_SOC,
    RUNTIME_STATUS_INVALID_MODE,
    RUNTIME_STATUS_INVALID_UNIT,
    RUNTIME_STATUS_NOT_CONFIGURED,
    RUNTIME_STATUS_OK,
    RUNTIME_STATUS_UNAVAILABLE,
    estimate_runtime,
    runtime_from_entity,
)
from .runtime_sources import (
    calculate_v2_runtime,
    is_v2_payload,
    recognition_candidate_entity_ids,
    requested_entity_ids,
)


def _state_reported_at(state: State | None) -> Any:
    if state is None:
        return None
    reported = getattr(state, "last_reported", None)
    if reported is None:
        reported = getattr(state, "last_updated", None)
    return reported


def _timestamp(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, datetime):
        moment = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
        return moment.timestamp()
    if isinstance(value, int | float):
        number = float(value)
        return number if math.isfinite(number) else None
    return None


def _valid_entity_id(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    text = value.strip()
    if not text or text != value or "." not in text:
        return False
    domain, object_id = text.split(".", 1)
    return bool(domain and object_id and " " not in text)


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _finite_number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        number = float(value)
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            number = float(text)
        except ValueError:
            return None
    else:
        return None
    return number if math.isfinite(number) else None


def _valid_until(*states: State | None) -> float | None:
    timestamps: list[float] = []
    for state in states:
        stamp = _timestamp(_state_reported_at(state))
        if stamp is None:
            return None
        timestamps.append(stamp)
    if not timestamps:
        return None
    return min(timestamps) + MAX_RUNTIME_INPUT_AGE_SECONDS


def _base_result(mode: str) -> dict[str, Any]:
    return {
        "mode": mode,
        "enabled": mode != CARD_RUNTIME_MODE_DISABLED,
        "status": RUNTIME_STATUS_NOT_CONFIGURED,
        "value": None,
        "source": "none",
        "estimate": False,
        "load_power_w": None,
        "soc_percent": None,
        "available_energy_wh": None,
        "capacity_kwh": None,
        "min_soc_percent": None,
        "efficiency_percent": None,
        "valid_until": None,
        "schema_version": None,
        "capacity_source": None,
        "capacity_details": None,
        "profile": None,
        "recognition": None,
        "available_profiles": None,
        "sources": {},
        "soc_manual": False,
    }


def _calculate_sensor_runtime(
    hass: HomeAssistant,
    params: Mapping[str, Any],
    result: dict[str, Any],
    allowed_entities: frozenset[str] | None,
) -> dict[str, Any]:
    result["source"] = "runtime_entity"
    entity_id = _text(params.get("runtime_entity"))
    result["runtime_entity"] = entity_id or None
    if not entity_id:
        result["status"] = RUNTIME_STATUS_NOT_CONFIGURED
        result["error_field"] = "runtime_entity"
        return result
    if not _valid_entity_id(entity_id):
        result["status"] = RUNTIME_STATUS_INVALID_ENTITY
        result["error_field"] = "runtime_entity"
        return result
    if allowed_entities is not None and entity_id not in allowed_entities:
        # Match the response for a missing state: a caller without entity read
        # permission must not learn whether the entity exists or its metadata.
        result["status"] = RUNTIME_STATUS_UNAVAILABLE
        return result
    state = hass.states.get(entity_id)
    if state is None:
        result["status"] = RUNTIME_STATUS_UNAVAILABLE
        return result
    unit = state.attributes.get("unit_of_measurement")
    seconds, status = runtime_from_entity(
        state.state,
        unit,
        reported_at=_state_reported_at(state),
        now=dt_util.utcnow(),
    )
    result["status"] = status
    if status == RUNTIME_STATUS_OK:
        result["value"] = seconds
        result["valid_until"] = _valid_until(state)
    return result


def _calculate_estimated_runtime(
    hass: HomeAssistant,
    params: Mapping[str, Any],
    result: dict[str, Any],
    allowed_entities: frozenset[str] | None,
) -> dict[str, Any]:
    result["source"] = "estimate"
    result["estimate"] = True
    if is_v2_payload(params):
        return calculate_v2_runtime(hass, params, result, allowed_entities)
    load_entity = _text(params.get("load_entity"))
    soc_entity = _text(params.get("soc_entity"))
    result["load_entity"] = load_entity or None
    result["soc_entity"] = soc_entity or None

    raw_capacity = params.get("capacity_kwh")
    if raw_capacity is None or (isinstance(raw_capacity, str) and not raw_capacity.strip()):
        result["status"] = RUNTIME_STATUS_NOT_CONFIGURED
        result["error_field"] = "capacity_kwh"
        return result
    capacity = _finite_number(raw_capacity)
    if capacity is None or capacity <= 0 or capacity > MAX_RUNTIME_CAPACITY_KWH:
        result["status"] = RUNTIME_STATUS_INVALID_CAPACITY
        result["error_field"] = "capacity_kwh"
        return result
    result["capacity_kwh"] = capacity

    raw_min_soc = params.get("min_soc")
    if raw_min_soc is None or (isinstance(raw_min_soc, str) and not raw_min_soc.strip()):
        min_soc = 0.0
    else:
        parsed_min_soc = _finite_number(raw_min_soc)
        if parsed_min_soc is None or parsed_min_soc < 0 or parsed_min_soc > 100:
            result["status"] = RUNTIME_STATUS_INVALID_MIN_SOC
            result["error_field"] = "min_soc"
            return result
        min_soc = parsed_min_soc
    result["min_soc_percent"] = min_soc

    raw_efficiency = params.get("efficiency")
    if raw_efficiency is None or (isinstance(raw_efficiency, str) and not raw_efficiency.strip()):
        efficiency = 100.0
    else:
        parsed_efficiency = _finite_number(raw_efficiency)
        if parsed_efficiency is None or parsed_efficiency <= 0 or parsed_efficiency > 100:
            result["status"] = RUNTIME_STATUS_INVALID_EFFICIENCY
            result["error_field"] = "efficiency"
            return result
        efficiency = parsed_efficiency
    result["efficiency_percent"] = efficiency

    if not load_entity:
        result["status"] = RUNTIME_STATUS_NOT_CONFIGURED
        result["error_field"] = "load_entity"
        return result
    if not soc_entity:
        result["status"] = RUNTIME_STATUS_NOT_CONFIGURED
        result["error_field"] = "soc_entity"
        return result
    if not _valid_entity_id(load_entity):
        result["status"] = RUNTIME_STATUS_INVALID_ENTITY
        result["error_field"] = "load_entity"
        return result
    if not _valid_entity_id(soc_entity):
        result["status"] = RUNTIME_STATUS_INVALID_ENTITY
        result["error_field"] = "soc_entity"
        return result
    if allowed_entities is not None and (
        load_entity not in allowed_entities or soc_entity not in allowed_entities
    ):
        result["status"] = RUNTIME_STATUS_UNAVAILABLE
        return result

    load_state = hass.states.get(load_entity)
    soc_state = hass.states.get(soc_entity)
    if load_state is None or soc_state is None:
        result["status"] = RUNTIME_STATUS_UNAVAILABLE
        return result
    load_attrs = load_state.attributes
    load_unit = load_attrs.get("unit_of_measurement")
    if str(load_attrs.get("device_class") or "").strip().lower() == "energy":
        # Energy counters (for example cumulative kWh) must never be treated
        # as instantaneous house load, even if their unit is misconfigured.
        result["status"] = RUNTIME_STATUS_INVALID_UNIT
        return result

    estimate = estimate_runtime(
        load_value=load_state.state,
        load_unit=load_unit,
        soc_value=soc_state.state,
        soc_unit=soc_state.attributes.get("unit_of_measurement"),
        capacity_kwh=capacity,
        min_soc_percent=min_soc,
        efficiency_percent=efficiency,
        load_reported_at=_state_reported_at(load_state),
        soc_reported_at=_state_reported_at(soc_state),
        now=dt_util.utcnow(),
    )
    result.update(estimate)
    result["source"] = "estimate"
    result["estimate"] = True
    result["capacity_kwh"] = capacity
    result["min_soc_percent"] = min_soc
    result["efficiency_percent"] = efficiency
    if result["status"] == RUNTIME_STATUS_OK:
        result["valid_until"] = _valid_until(load_state, soc_state)
    elif result["status"] == "no_load":
        result["valid_until"] = _valid_until(load_state, soc_state)
    result["schema_version"] = 1
    result["capacity_source"] = "manual"
    result["soc_source"] = "entity"
    result["min_soc_source"] = "legacy_default" if raw_min_soc in (None, "") else "manual"
    result["efficiency_source"] = "legacy_default" if raw_efficiency in (None, "") else "manual"
    result["sources"] = {
        "load": {"source": "entity", "label_key": "entity", "entity_id": load_entity},
        "soc": {"source": "entity", "label_key": "entity", "entity_id": soc_entity},
        "capacity": {
            "source": "manual",
            "label_key": "manual",
            "capacity_kwh": capacity,
        },
        "min_soc": {
            "source": result["min_soc_source"],
            "label_key": "manual" if result["min_soc_source"] == "manual" else "default",
            "value": min_soc,
        },
        "efficiency": {
            "source": result["efficiency_source"],
            "label_key": "manual" if result["efficiency_source"] == "manual" else "default",
            "value": efficiency,
            "manufacturer_measurement": False,
        },
    }
    return result


def calculate_runtime(
    hass: HomeAssistant,
    params: Mapping[str, Any],
    *,
    allowed_entities: frozenset[str] | None = None,
) -> dict[str, Any]:
    """Validate per-card runtime settings and return a structured result.

    The function is pure with respect to integration state: it reads the current
    Home Assistant states for the supplied entity IDs and keeps nothing. When
    ``allowed_entities`` is supplied (the WebSocket handler passes the caller's
    Home Assistant read-permission-filtered entity set), denied entities behave
    exactly like missing states and their attributes are never read.
    """
    raw_mode = params.get("mode") if isinstance(params, Mapping) else None
    mode = raw_mode.strip().lower() if isinstance(raw_mode, str) else ""
    if mode not in CARD_RUNTIME_MODES:
        result = _base_result(mode or "unknown")
        result["status"] = RUNTIME_STATUS_INVALID_MODE
        result["error_field"] = "mode"
        return result
    result = _base_result(mode)
    if mode == CARD_RUNTIME_MODE_DISABLED:
        result["status"] = RUNTIME_STATUS_DISABLED
        result["enabled"] = False
        result["source"] = "none"
        return result
    if mode == CARD_RUNTIME_MODE_SENSOR:
        return _calculate_sensor_runtime(hass, params, result, allowed_entities)
    if mode == CARD_RUNTIME_MODE_CALCULATED:
        return _calculate_estimated_runtime(hass, params, result, allowed_entities)
    result["status"] = RUNTIME_STATUS_INVALID_MODE
    return result


_OPTIONAL_STRINGS = (
    "runtime_entity",
    "load_entity",
    "soc_source",
    "soc_entity",
    "capacity_source",
    "profile",
    "battery_profile",
    "capacity_entity",
    "capacity_calculation",
    "nominal_voltage_entity",
    "capacity_ah_entity",
    "capacity_ah_scope",
    "module_energy_entity",
    "capacity_topology",
    "min_soc_source",
    "min_soc_entity",
    "efficiency_source",
    "efficiency_entity",
)
_OPTIONAL_NUMBERS = (
    "capacity_kwh",
    "min_soc",
    "efficiency",
    "soc_value",
    "modules",
    "nominal_voltage_v",
    "capacity_ah",
    "module_energy_kwh",
)

RUNTIME_CALCULATE_SCHEMA = {
    vol.Required("type"): WS_TYPE_RUNTIME_CALCULATE,
    vol.Required("mode"): vol.In(CARD_RUNTIME_MODES),
    **{vol.Optional(key): vol.Any(None, str) for key in _OPTIONAL_STRINGS},
    **{vol.Optional(key): vol.Any(None, str, int, float) for key in _OPTIONAL_NUMBERS},
}


@websocket_api.websocket_command(RUNTIME_CALCULATE_SCHEMA)
@websocket_api.async_response
async def websocket_calculate_runtime(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return a per-card runtime result or a structured error status.

    Entity states are read with Home Assistant's per-entity read permission
    boundary: a restricted user may only calculate from entities they are
    allowed to read. Denied entities behave like unavailable/missing states.
    """
    requested = requested_entity_ids(msg)
    user = getattr(connection, "user", None)
    if user is None:
        allowed: frozenset[str] = frozenset()
    else:
        requested_allowed = frozenset(filter_entity_ids_by_permission(user, requested, POLICY_READ))
        # Recognition may inspect only entities the caller is allowed to read.
        recognition_candidates = recognition_candidate_entity_ids(hass)
        recognition_allowed = frozenset(
            filter_entity_ids_by_permission(user, recognition_candidates, POLICY_READ)
        )
        allowed = requested_allowed | recognition_allowed
    connection.send_result(msg["id"], calculate_runtime(hass, msg, allowed_entities=allowed))


@callback
def async_register_runtime_api(hass: HomeAssistant) -> None:
    """Register the runtime calculation command once per Home Assistant instance."""
    websocket_api.async_register_command(hass, websocket_calculate_runtime)


__all__ = [
    "RUNTIME_CALCULATE_SCHEMA",
    "WS_TYPE_RUNTIME_CALCULATE",
    "async_register_runtime_api",
    "calculate_runtime",
    "websocket_calculate_runtime",
]
