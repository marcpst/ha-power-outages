"""Simple source-based battery runtime calculation for Power Outages.

The model intentionally uses only user-selected Home Assistant entities and explicit
manual values. It has no device recognition, vendor profiles, module inference,
manual SOC, state-of-health guesses or efficiency correction.

Schema 3 request fields:
- capacity_source: ``entity`` or ``manual``
- capacity_entity / capacity_value + capacity_unit (``Wh`` or ``kWh``)
- soc_entity (always a live percentage entity)
- min_soc_source (``entity`` or ``manual``) + min_soc_entity / min_soc
- max_soc_source (``entity`` or ``manual``) + max_soc_entity / max_soc
- load_entity (live power entity in ``W`` or ``kW``)
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from homeassistant.util import dt as dt_util

from .runtime import (
    MAX_RUNTIME_INPUT_AGE_SECONDS,
    RUNTIME_STATUS_INVALID_CAPACITY,
    RUNTIME_STATUS_INVALID_ENTITY,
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
    is_stale,
    parse_state_number,
)

SCHEMA_VERSION = 3
DEFAULT_MIN_SOC_PERCENT = 10.0
DEFAULT_MAX_SOC_PERCENT = 100.0

CAPACITY_UNITS: dict[str, float] = {"Wh": 0.001, "kWh": 1.0}
LOAD_UNITS: dict[str, float] = {"W": 0.001, "kW": 1.0}
PERCENT_UNIT = "%"

CAPACITY_SOURCES = ("entity", "manual")
SOC_SOURCES = ("entity", "manual")

SIMPLE_STRING_FIELDS = (
    "capacity_source",
    "capacity_entity",
    "capacity_unit",
    "soc_entity",
    "min_soc_source",
    "min_soc_entity",
    "max_soc_source",
    "max_soc_entity",
    "load_entity",
)
SIMPLE_NUMBER_FIELDS = ("capacity_value", "min_soc", "max_soc")
SIMPLE_ENTITY_FIELDS = (
    "capacity_entity",
    "soc_entity",
    "min_soc_entity",
    "max_soc_entity",
    "load_entity",
)
REMOVED_V2_KEYS = frozenset(
    {
        "profile",
        "battery_profile",
        "capacity_calculation",
        "nominal_voltage_entity",
        "nominal_voltage_v",
        "capacity_ah_entity",
        "capacity_ah",
        "capacity_ah_scope",
        "module_energy_entity",
        "module_energy_kwh",
        "modules",
        "capacity_topology",
        "efficiency_source",
        "efficiency_entity",
        "soc_source",
        "soc_value",
    }
)


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _has_value(params: Mapping[str, Any], key: str) -> bool:
    if key not in params:
        return False
    value = params.get(key)
    if value is None:
        return False
    return not (isinstance(value, str) and not value.strip())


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


def _valid_entity_id(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    text = value.strip()
    if not text or text != value or "." not in text:
        return False
    domain, object_id = text.split(".", 1)
    return bool(domain and object_id and " " not in text)


def _reported_at(state: Any) -> Any:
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


def _valid_until(*states: Any) -> float | None:
    timestamps: list[float] = []
    for state in states:
        stamp = _timestamp(_reported_at(state))
        if stamp is None:
            return None
        timestamps.append(stamp)
    if not timestamps:
        return None
    return min(timestamps) + MAX_RUNTIME_INPUT_AGE_SECONDS


def _unit(state: Any) -> str | None:
    attrs = getattr(state, "attributes", {}) or {}
    value = attrs.get("unit_of_measurement")
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _device_class(state: Any) -> str:
    attrs = getattr(state, "attributes", {}) or {}
    return str(attrs.get("device_class") or "").strip().lower()


def _state_class(state: Any) -> str:
    attrs = getattr(state, "attributes", {}) or {}
    return str(attrs.get("state_class") or "").strip().lower()


def is_simple_payload(params: Mapping[str, Any]) -> bool:
    """Return True for the simplified schema 3 calculation request."""
    if not isinstance(params, Mapping):
        return False
    raw_version = params.get("schema_version")
    if isinstance(raw_version, int | float) and not isinstance(raw_version, bool):
        if raw_version == SCHEMA_VERSION:
            return True
    raw_text = _text(raw_version)
    if raw_text == str(SCHEMA_VERSION):
        return True
    return any(
        key in params for key in ("max_soc_source", "max_soc_entity", "max_soc", "capacity_value")
    )


def has_removed_v2_fields(params: Mapping[str, Any]) -> bool:
    """Return True when a request still carries removed 2.2 model fields."""
    return isinstance(params, Mapping) and any(key in params for key in REMOVED_V2_KEYS)


def requested_entity_ids(params: Mapping[str, Any]) -> list[str]:
    """Entity IDs whose states a calculation request may read."""
    values = [params.get("runtime_entity"), *(params.get(field) for field in SIMPLE_ENTITY_FIELDS)]
    return [value.strip() for value in values if isinstance(value, str) and value.strip()]


def _source(
    source: str,
    label_key: str,
    *,
    entity_id: str | None = None,
    value: float | int | None = None,
    unit: str | None = None,
    **extra: Any,
) -> dict[str, Any]:
    entry: dict[str, Any] = {"source": source, "label_key": label_key}
    if entity_id:
        entry["entity_id"] = entity_id
    if value is not None:
        entry["value"] = value
    if unit is not None:
        entry["unit"] = unit
    entry.update(extra)
    return entry


def _fail(result: dict[str, Any], status: str, error_field: str | None = None) -> dict[str, Any]:
    result["status"] = status
    result["value"] = None
    result["valid_until"] = None
    if error_field:
        result["error_field"] = error_field
    return result


def _mark_source_stale(result: dict[str, Any], key: str) -> None:
    entry = result.get("sources", {}).get(key)
    if not isinstance(entry, dict):
        return
    for field in ("value", "value_w", "value_kw"):
        entry.pop(field, None)
    entry["status"] = RUNTIME_STATUS_STALE_DATA


def _read_state(
    hass: Any,
    entity_id: str,
    allowed_entities: frozenset[str] | None,
) -> tuple[Any | None, str | None]:
    if not _valid_entity_id(entity_id):
        return None, RUNTIME_STATUS_INVALID_ENTITY
    if allowed_entities is not None and entity_id not in allowed_entities:
        return None, RUNTIME_STATUS_UNAVAILABLE
    try:
        state = hass.states.get(entity_id)
    except Exception:  # noqa: BLE001 - denied/broken state access is unavailable
        state = None
    if state is None:
        return None, RUNTIME_STATUS_UNAVAILABLE
    raw = str(getattr(state, "state", "")).strip().lower()
    if raw in ("", "unknown", "unavailable", "none"):
        return None, RUNTIME_STATUS_UNAVAILABLE
    return state, None


def _resolve_capacity(
    hass: Any,
    params: Mapping[str, Any],
    result: dict[str, Any],
    allowed_entities: frozenset[str] | None,
) -> tuple[float | None, str | None, str | None]:
    source = _text(params.get("capacity_source")).lower()
    if not source:
        source = "entity" if _has_value(params, "capacity_entity") else "manual"
    if source not in CAPACITY_SOURCES:
        result["sources"]["capacity"] = {"source": source or "manual", "status": "invalid_value"}
        return None, RUNTIME_STATUS_INVALID_VALUE, "capacity_source"

    if source == "manual":
        if not _has_value(params, "capacity_value"):
            result["sources"]["capacity"] = {"source": "manual", "status": "not_configured"}
            return None, RUNTIME_STATUS_NOT_CONFIGURED, "capacity_value"
        raw_value = _finite_number(params.get("capacity_value"))
        unit = _text(params.get("capacity_unit")) or "kWh"
        if raw_value is None or raw_value <= 0:
            result["sources"]["capacity"] = {
                "source": "manual",
                "label_key": "manual",
                "unit": unit,
                "status": "invalid_capacity",
            }
            return None, RUNTIME_STATUS_INVALID_CAPACITY, "capacity_value"
        factor = CAPACITY_UNITS.get(unit)
        if factor is None:
            result["sources"]["capacity"] = {
                "source": "manual",
                "label_key": "manual",
                "value": raw_value,
                "unit": unit,
                "status": "invalid_unit",
            }
            return None, RUNTIME_STATUS_INVALID_UNIT, "capacity_unit"
        kwh = raw_value * factor
        details = {
            "source": "manual",
            "raw_value": raw_value,
            "unit": unit,
            "capacity_kwh": kwh,
        }
        result["capacity_kwh"] = kwh
        result["capacity_source"] = "manual"
        result["capacity_details"] = details
        result["sources"]["capacity"] = _source(
            "manual",
            "manual",
            value=raw_value,
            unit=unit,
            capacity_kwh=kwh,
        )
        return kwh, None, None

    entity_id = _text(params.get("capacity_entity"))
    if not entity_id:
        result["sources"]["capacity"] = {"source": "entity", "status": "not_configured"}
        return None, RUNTIME_STATUS_NOT_CONFIGURED, "capacity_entity"
    state, status = _read_state(hass, entity_id, allowed_entities)
    if status is not None or state is None:
        result["sources"]["capacity"] = {
            "source": "entity",
            "label_key": "entity",
            "entity_id": entity_id or None,
            "status": status or "unavailable",
        }
        return None, status or RUNTIME_STATUS_UNAVAILABLE, "capacity_entity"
    unit = _unit(state)
    if unit not in CAPACITY_UNITS:
        result["sources"]["capacity"] = _source(
            "entity", "entity", entity_id=entity_id, unit=unit, status="invalid_unit"
        )
        return None, RUNTIME_STATUS_INVALID_UNIT, "capacity_entity"
    if _state_class(state) == "total_increasing":
        result["sources"]["capacity"] = _source(
            "entity", "entity", entity_id=entity_id, unit=unit, status="invalid_unit"
        )
        return None, RUNTIME_STATUS_INVALID_UNIT, "capacity_entity"
    raw_value = _finite_number(getattr(state, "state", None))
    if raw_value is None or raw_value <= 0:
        result["sources"]["capacity"] = _source(
            "entity", "entity", entity_id=entity_id, unit=unit, status="invalid_capacity"
        )
        return None, RUNTIME_STATUS_INVALID_CAPACITY, "capacity_entity"
    kwh = raw_value * CAPACITY_UNITS[unit]
    details = {
        "source": "entity",
        "entity_id": entity_id,
        "raw_value": raw_value,
        "unit": unit,
        "capacity_kwh": kwh,
    }
    result["capacity_kwh"] = kwh
    result["capacity_source"] = "entity"
    result["capacity_details"] = details
    result["sources"]["capacity"] = _source(
        "entity",
        "entity",
        entity_id=entity_id,
        value=raw_value,
        unit=unit,
        capacity_kwh=kwh,
    )
    return kwh, None, None


def _resolve_soc(
    hass: Any,
    params: Mapping[str, Any],
    result: dict[str, Any],
    allowed_entities: frozenset[str] | None,
) -> tuple[float | None, Any | None, str | None, str | None]:
    entity_id = _text(params.get("soc_entity"))
    if not entity_id:
        return None, None, RUNTIME_STATUS_NOT_CONFIGURED, "soc_entity"
    state, status = _read_state(hass, entity_id, allowed_entities)
    if status is not None or state is None:
        result["sources"]["soc"] = {
            "source": "entity",
            "label_key": "entity",
            "entity_id": entity_id or None,
            "status": status or "unavailable",
        }
        return None, None, status or RUNTIME_STATUS_UNAVAILABLE, "soc_entity"
    unit = _unit(state)
    if unit != PERCENT_UNIT:
        result["sources"]["soc"] = _source(
            "entity", "entity", entity_id=entity_id, unit=unit, status="invalid_unit"
        )
        return None, state, RUNTIME_STATUS_INVALID_UNIT, "soc_entity"
    value = parse_state_number(getattr(state, "state", None))
    if value is None or value < 0 or value > 100:
        result["sources"]["soc"] = _source(
            "entity", "entity", entity_id=entity_id, unit=unit, status="invalid_value"
        )
        return None, state, RUNTIME_STATUS_INVALID_VALUE, "soc_entity"
    result["sources"]["soc"] = _source(
        "entity", "entity", entity_id=entity_id, value=value, unit=PERCENT_UNIT
    )
    return value, state, None, None


def _resolve_soc_limit(
    hass: Any,
    params: Mapping[str, Any],
    result: dict[str, Any],
    allowed_entities: frozenset[str] | None,
    *,
    prefix: str,
    default: float,
    invalid_status: str,
) -> tuple[float | None, str | None, str | None]:
    source_key = f"{prefix}_source"
    entity_key = f"{prefix}_entity"
    source = _text(params.get(source_key)).lower()
    if not source:
        source = "entity" if _has_value(params, entity_key) else "manual"
    if source not in SOC_SOURCES:
        result["sources"][prefix] = {"source": source or "manual", "status": "invalid_value"}
        return None, RUNTIME_STATUS_INVALID_VALUE, source_key

    if source == "manual":
        raw = params.get(prefix)
        value = (
            default
            if raw is None or (isinstance(raw, str) and not raw.strip())
            else _finite_number(raw)
        )
        if value is None or value < 0 or value > 100:
            result["sources"][prefix] = {
                "source": "manual",
                "label_key": "manual",
                "status": invalid_status,
            }
            return None, invalid_status, prefix
        result["sources"][prefix] = _source("manual", "manual", value=value, unit=PERCENT_UNIT)
        return value, None, None

    entity_id = _text(params.get(entity_key))
    if not entity_id:
        result["sources"][prefix] = {"source": "entity", "status": "not_configured"}
        return None, RUNTIME_STATUS_NOT_CONFIGURED, entity_key
    state, status = _read_state(hass, entity_id, allowed_entities)
    if status is not None or state is None:
        result["sources"][prefix] = {
            "source": "entity",
            "label_key": "entity",
            "entity_id": entity_id or None,
            "status": status or "unavailable",
        }
        return None, status or RUNTIME_STATUS_UNAVAILABLE, entity_key
    unit = _unit(state)
    if unit != PERCENT_UNIT:
        result["sources"][prefix] = _source(
            "entity", "entity", entity_id=entity_id, unit=unit, status="invalid_unit"
        )
        return None, RUNTIME_STATUS_INVALID_UNIT, entity_key
    value = parse_state_number(getattr(state, "state", None))
    if value is None or value < 0 or value > 100:
        result["sources"][prefix] = _source(
            "entity", "entity", entity_id=entity_id, unit=unit, status=invalid_status
        )
        return None, invalid_status, entity_key
    result["sources"][prefix] = _source(
        "entity",
        "entity",
        entity_id=entity_id,
        value=value,
        unit=PERCENT_UNIT,
    )
    return value, None, None


def _resolve_load(
    hass: Any,
    params: Mapping[str, Any],
    result: dict[str, Any],
    allowed_entities: frozenset[str] | None,
) -> tuple[float | None, Any | None, str | None, str | None]:
    entity_id = _text(params.get("load_entity"))
    if not entity_id:
        return None, None, RUNTIME_STATUS_NOT_CONFIGURED, "load_entity"
    state, status = _read_state(hass, entity_id, allowed_entities)
    if status is not None or state is None:
        result["sources"]["load"] = {
            "source": "entity",
            "label_key": "entity",
            "entity_id": entity_id or None,
            "status": status or "unavailable",
        }
        return None, None, status or RUNTIME_STATUS_UNAVAILABLE, "load_entity"
    unit = _unit(state)
    if unit not in LOAD_UNITS:
        result["sources"]["load"] = _source(
            "entity", "entity", entity_id=entity_id, unit=unit, status="invalid_unit"
        )
        return None, state, RUNTIME_STATUS_INVALID_UNIT, "load_entity"
    if _device_class(state) == "energy" or _state_class(state) == "total_increasing":
        result["sources"]["load"] = _source(
            "entity", "entity", entity_id=entity_id, unit=unit, status="invalid_unit"
        )
        return None, state, RUNTIME_STATUS_INVALID_UNIT, "load_entity"
    raw_value = parse_state_number(getattr(state, "state", None))
    if raw_value is None or raw_value < 0:
        result["sources"]["load"] = _source(
            "entity", "entity", entity_id=entity_id, unit=unit, status="invalid_value"
        )
        return None, state, RUNTIME_STATUS_INVALID_VALUE, "load_entity"
    load_kw = raw_value * LOAD_UNITS[unit]
    load_w = load_kw * 1000.0
    result["sources"]["load"] = _source(
        "entity",
        "entity",
        entity_id=entity_id,
        value=raw_value,
        unit=unit,
        value_w=load_w,
        value_kw=load_kw,
    )
    return load_w, state, None, None


def calculate_simple_runtime(
    hass: Any,
    params: Mapping[str, Any],
    result: dict[str, Any],
    allowed_entities: frozenset[str] | None,
) -> dict[str, Any]:
    """Calculate hold-up time with the simplified schema 3 model."""
    result.update(
        {
            "schema_version": SCHEMA_VERSION,
            "mode": "calculated",
            "enabled": True,
            "source": "estimate",
            "estimate": True,
            "status": RUNTIME_STATUS_NOT_CONFIGURED,
            "value": None,
            "load_power_w": None,
            "load_power_kw": None,
            "soc_percent": None,
            "effective_soc_percent": None,
            "available_soc_percent": None,
            "min_soc_percent": None,
            "max_soc_percent": None,
            "capacity_kwh": None,
            "available_energy_kwh": None,
            "valid_until": None,
            "capacity_source": None,
            "capacity_details": None,
            "sources": {},
        }
    )

    capacity_kwh, status, error_field = _resolve_capacity(hass, params, result, allowed_entities)
    if status is not None or capacity_kwh is None:
        return _fail(result, status or RUNTIME_STATUS_INVALID_CAPACITY, error_field)

    soc, soc_state, status, error_field = _resolve_soc(hass, params, result, allowed_entities)
    if status is not None or soc is None:
        return _fail(result, status or RUNTIME_STATUS_UNAVAILABLE, error_field)
    min_soc, status, error_field = _resolve_soc_limit(
        hass,
        params,
        result,
        allowed_entities,
        prefix="min_soc",
        default=DEFAULT_MIN_SOC_PERCENT,
        invalid_status=RUNTIME_STATUS_INVALID_MIN_SOC,
    )
    if status is not None or min_soc is None:
        return _fail(result, status or RUNTIME_STATUS_INVALID_MIN_SOC, error_field)
    result["min_soc_percent"] = min_soc

    max_soc, status, error_field = _resolve_soc_limit(
        hass,
        params,
        result,
        allowed_entities,
        prefix="max_soc",
        default=DEFAULT_MAX_SOC_PERCENT,
        invalid_status=RUNTIME_STATUS_INVALID_MAX_SOC,
    )
    if status is not None or max_soc is None:
        return _fail(result, status or RUNTIME_STATUS_INVALID_MAX_SOC, error_field)
    result["max_soc_percent"] = max_soc
    if min_soc >= max_soc:
        return _fail(result, RUNTIME_STATUS_INVALID_SOC_RANGE, "min_soc")

    load_w, load_state, status, error_field = _resolve_load(hass, params, result, allowed_entities)
    if status is not None or load_w is None:
        return _fail(result, status or RUNTIME_STATUS_UNAVAILABLE, error_field)

    now = dt_util.utcnow()
    if is_stale(_reported_at(load_state), now):
        _mark_source_stale(result, "load")
        return _fail(result, RUNTIME_STATUS_STALE_DATA, "load_entity")
    if is_stale(_reported_at(soc_state), now):
        _mark_source_stale(result, "soc")
        return _fail(result, RUNTIME_STATUS_STALE_DATA, "soc_entity")

    # Measurement fields are exposed only after freshness validation, so a
    # stale_data response never presents an old reading as current telemetry.
    result["soc_percent"] = soc
    result["load_power_w"] = load_w
    result["load_power_kw"] = load_w / 1000.0

    effective_soc = min(soc, max_soc)
    available_soc = max(0.0, effective_soc - min_soc)
    available_energy_kwh = capacity_kwh * available_soc / 100.0
    result["effective_soc_percent"] = effective_soc
    result["available_soc_percent"] = available_soc
    result["available_energy_kwh"] = available_energy_kwh
    if effective_soc < min_soc:
        return _fail(result, RUNTIME_STATUS_SOC_BELOW_MIN, "min_soc")

    if load_w == 0:
        result["status"] = RUNTIME_STATUS_NO_LOAD
        result["value"] = None
        result["valid_until"] = _valid_until(load_state, soc_state)
        return result

    runtime_hours = available_energy_kwh / (load_w / 1000.0)
    seconds = runtime_hours * 3600.0
    if not math.isfinite(seconds):
        return _fail(result, RUNTIME_STATUS_INVALID_VALUE, "load_entity")
    result["value"] = int(round(seconds))
    result["status"] = RUNTIME_STATUS_OK
    result["valid_until"] = _valid_until(load_state, soc_state)
    return result


__all__ = [
    "CAPACITY_SOURCES",
    "CAPACITY_UNITS",
    "DEFAULT_MAX_SOC_PERCENT",
    "DEFAULT_MIN_SOC_PERCENT",
    "LOAD_UNITS",
    "REMOVED_V2_KEYS",
    "SCHEMA_VERSION",
    "SIMPLE_ENTITY_FIELDS",
    "SIMPLE_NUMBER_FIELDS",
    "SIMPLE_STRING_FIELDS",
    "SOC_SOURCES",
    "calculate_simple_runtime",
    "has_removed_v2_fields",
    "is_simple_payload",
    "requested_entity_ids",
]
