"""Source-based battery backup-time resolution for Power Outages 2.2.

Per-card configuration is evaluated here by the integration: device/profile
recognition, capacity resolution (profile, entity, BMS-style calculation or
manual), SOC/manual SOC, minimum-SOC and efficiency sources. The shared
arithmetic stays in :mod:`runtime.estimate_runtime`.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from homeassistant.util import dt as dt_util

from .battery_profiles import (
    RECOGNITION_UNKNOWN_DEVICE,
    BatteryProfile,
    available_profiles,
    get_profile,
    recognize_storage,
)
from .runtime import (
    DEFAULT_CALCULATED_EFFICIENCY_PERCENT,
    DEFAULT_CALCULATED_MIN_SOC_PERCENT,
    MAX_RUNTIME_CAPACITY_KWH,
    MAX_RUNTIME_INPUT_AGE_SECONDS,
    MAX_RUNTIME_MODULES,
    RUNTIME_STATUS_INVALID_CAPACITY,
    RUNTIME_STATUS_INVALID_EFFICIENCY,
    RUNTIME_STATUS_INVALID_ENTITY,
    RUNTIME_STATUS_INVALID_MIN_SOC,
    RUNTIME_STATUS_INVALID_MODULES,
    RUNTIME_STATUS_INVALID_TOPOLOGY,
    RUNTIME_STATUS_INVALID_UNIT,
    RUNTIME_STATUS_INVALID_VALUE,
    RUNTIME_STATUS_MISSING_CAPACITY,
    RUNTIME_STATUS_NOT_CONFIGURED,
    RUNTIME_STATUS_OK,
    RUNTIME_STATUS_STALE,
    RUNTIME_STATUS_STALE_DATA,
    RUNTIME_STATUS_UNAVAILABLE,
    RUNTIME_STATUS_UNKNOWN_BATTERY_MODEL,
    RUNTIME_STATUS_UNKNOWN_DEVICE,
    battery_soc_percent,
    estimate_runtime,
    load_power_watts,
    parse_state_number,
)

RUNTIME_STATUS_SOC_BELOW_MIN = "soc_below_min"
RUNTIME_STATUS_NO_LOAD = "no_load"

V2_MARKER_KEYS = frozenset(
    {
        "soc_source",
        "soc_value",
        "capacity_source",
        "profile",
        "battery_profile",
        "capacity_entity",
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
        "min_soc_source",
        "min_soc_entity",
        "efficiency_source",
        "efficiency_entity",
    }
)

ENTITY_FIELDS = (
    "runtime_entity",
    "load_entity",
    "soc_entity",
    "capacity_entity",
    "nominal_voltage_entity",
    "capacity_ah_entity",
    "module_energy_entity",
    "min_soc_entity",
    "efficiency_entity",
)

CAPACITY_SOURCE_ALIASES = {
    "auto": "auto",
    "automatic": "auto",
    "profile": "auto",
    "device_profile": "auto",
    "entity": "entity",
    "calculated": "calculated",
    "calculation": "calculated",
    "manual": "manual",
}
CAPACITY_CALCULATIONS = ("voltage_ah", "modules_x_energy")
SOC_SOURCES = ("entity", "manual")
MIN_SOC_SOURCES = ("default", "manual", "entity")
EFFICIENCY_SOURCES = ("default", "manual", "entity")
TOPOLOGIES = ("parallel", "series")
AH_SCOPES = ("bank", "module")

RECOGNITION_CANDIDATE_HINTS = ("battery", "bms", "soc", "capacity", "storage", "module")


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _has_value(params: Mapping[str, Any], key: str) -> bool:
    if key not in params:
        return False
    value = params.get(key)
    if value is None:
        return False
    if isinstance(value, str) and not value.strip():
        return False
    return True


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


def _state_reported_at(state: Any) -> Any:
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


def _valid_until(*states: Any) -> float | None:
    timestamps: list[float] = []
    for state in states:
        stamp = _timestamp(_state_reported_at(state))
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


def is_v2_payload(params: Mapping[str, Any]) -> bool:
    """Return True when a calculation request uses any 2.2 source key."""
    return isinstance(params, Mapping) and any(key in params for key in V2_MARKER_KEYS)


def requested_entity_ids(params: Mapping[str, Any]) -> list[str]:
    """Entity IDs whose states a calculation request may read."""
    mode = params.get("mode")
    if mode == "sensor":
        values = [params.get("runtime_entity")]
    elif mode == "calculated":
        values = [params.get(field) for field in ENTITY_FIELDS if field != "runtime_entity"]
    else:
        return []
    return [value.strip() for value in values if isinstance(value, str) and value.strip()]


# ---------------------------------------------------------------------------
# Home Assistant registry/state adapters
# ---------------------------------------------------------------------------


def _collection_values(registry: Any, attribute: str) -> list[Any]:
    collection = getattr(registry, attribute, None)
    if collection is None:
        return []
    # Home Assistant 2026.12 deprecates mapping access to registry.devices;
    # iterating the collection directly is the supported API.
    if isinstance(collection, Mapping):
        return list(collection.values())
    try:
        return list(collection)
    except TypeError:
        return []


def _registry_snapshot(hass: Any) -> tuple[list[Any], list[Any]]:
    devices: list[Any] = []
    entities: list[Any] = []
    try:
        from homeassistant.helpers import device_registry as dr

        devices = _collection_values(dr.async_get(hass), "devices")
    except Exception:  # noqa: BLE001 - a synthetic/limited hass may have no registry
        devices = []
    try:
        from homeassistant.helpers import entity_registry as er

        entities = _collection_values(er.async_get(hass), "entities")
    except Exception:  # noqa: BLE001
        entities = []
    return devices, entities


def recognition_candidate_entity_ids(hass: Any) -> list[str]:
    """Return registry entity IDs that can carry storage identity metadata."""
    _, entities = _registry_snapshot(hass)
    result: list[str] = []
    seen: set[str] = set()
    for entity in entities:
        entity_id = str(getattr(entity, "entity_id", "") or "")
        if not entity_id or entity_id in seen:
            continue
        lower = entity_id.lower()
        if any(hint in lower for hint in RECOGNITION_CANDIDATE_HINTS):
            seen.add(entity_id)
            result.append(entity_id)
    return result


def _iter_state_map(hass: Any, allowed_entities: frozenset[str] | None) -> dict[str, Any]:
    states: dict[str, Any] = {}
    state_machine = getattr(hass, "states", None)
    if state_machine is None:
        return states
    candidates: set[str] = set()
    async_all = getattr(state_machine, "async_all", None)
    if callable(async_all):
        try:
            for state in async_all():
                entity_id = getattr(state, "entity_id", None)
                if entity_id:
                    candidates.add(entity_id)
        except Exception:  # noqa: BLE001
            pass
    elif isinstance(state_machine, Mapping):
        candidates.update(str(key) for key in state_machine)
    for entity_id in candidates:
        if allowed_entities is not None and entity_id not in allowed_entities:
            continue
        try:
            state = state_machine.get(entity_id)
        except Exception:  # noqa: BLE001
            continue
        if state is not None:
            states[entity_id] = state
    # Some lightweight test doubles expose only .get() without state iteration.
    if not candidates and allowed_entities is not None:
        for entity_id in allowed_entities:
            try:
                state = state_machine.get(entity_id)
            except Exception:  # noqa: BLE001
                continue
            if state is not None:
                states[entity_id] = state
    return states


def _visible_entity_entries(
    entities: list[Any], allowed_entities: frozenset[str] | None
) -> list[Any]:
    if allowed_entities is None:
        return entities
    visible = []
    for entity in entities:
        entity_id = str(getattr(entity, "entity_id", "") or "")
        if entity_id in allowed_entities:
            visible.append(entity)
    return visible


def _visible_devices(
    devices: list[Any], entities: list[Any], allowed_entities: frozenset[str] | None
) -> list[Any]:
    if allowed_entities is None:
        return devices
    referenced = {
        str(device_id) for entity in entities if (device_id := getattr(entity, "device_id", None))
    }
    if not referenced:
        return []
    return [device for device in devices if str(getattr(device, "id", "")) in referenced]


# ---------------------------------------------------------------------------
# Result helpers
# ---------------------------------------------------------------------------


def _fail(result: dict[str, Any], status: str, error_field: str | None = None) -> dict[str, Any]:
    result["status"] = status
    result["value"] = None
    if error_field:
        result["error_field"] = error_field
    return result


def _set_capacity_source(result: dict[str, Any], details: dict[str, Any]) -> None:
    sources = result.setdefault("sources", {})
    sources["capacity"] = {
        "source": details.get("source"),
        "label_key": details.get("label_key"),
        "capacity_kwh": details.get("capacity_kwh"),
        "profile_id": details.get("profile_id"),
        "entity_id": details.get("entity_id"),
        "calculation": details.get("calculation"),
        "modules": details.get("modules"),
        "modules_source": details.get("modules_source"),
        "topology": details.get("topology"),
        "capacity_basis_key": details.get("capacity_basis_key"),
    }


def _set_simple_source(
    result: dict[str, Any],
    key: str,
    source: str,
    value: Any,
    *,
    label_key: str | None = None,
    **extra: Any,
) -> None:
    sources = result.setdefault("sources", {})
    payload: dict[str, Any] = {
        "source": source,
        "label_key": label_key or source,
        "value": value,
    }
    payload.update(extra)
    sources[key] = payload


# ---------------------------------------------------------------------------
# Capacity resolution
# ---------------------------------------------------------------------------


def _resource_error(
    hass: Any, entity_id: str, allowed_entities: frozenset[str] | None
) -> tuple[Any | None, str | None, str | None]:
    """Return (state, status, error_field) for a configured entity reference."""
    if not _valid_entity_id(entity_id):
        return None, RUNTIME_STATUS_INVALID_ENTITY, None
    if allowed_entities is not None and entity_id not in allowed_entities:
        return None, RUNTIME_STATUS_UNAVAILABLE, None
    try:
        state = hass.states.get(entity_id)
    except Exception:  # noqa: BLE001
        state = None
    if state is None:
        return None, RUNTIME_STATUS_UNAVAILABLE, None
    if str(getattr(state, "state", "")).strip().lower() in ("unknown", "unavailable", ""):
        return None, RUNTIME_STATUS_UNAVAILABLE, None
    return state, None, None


def _parse_modules(
    params: Mapping[str, Any],
    recognition: Mapping[str, Any],
    profile: BatteryProfile | None,
    *,
    require_when_missing: bool,
) -> tuple[int | None, str | None, str | None, str | None]:
    """Return (modules, modules_source, status, error_field)."""
    if _has_value(params, "modules"):
        value = _finite_number(params.get("modules"))
        if value is None or not value.is_integer() or value < 1 or value > MAX_RUNTIME_MODULES:
            return None, None, RUNTIME_STATUS_INVALID_MODULES, "modules"
        modules = int(value)
        if profile is not None and modules > profile.max_modules:
            return None, None, RUNTIME_STATUS_INVALID_MODULES, "modules"
        return modules, "manual", None, None
    detected = recognition.get("modules_detected")
    if isinstance(detected, int) and 1 <= detected <= MAX_RUNTIME_MODULES:
        if profile is not None and detected > profile.max_modules:
            return None, None, RUNTIME_STATUS_INVALID_MODULES, "modules"
        return detected, "bms", None, None
    if profile is not None:
        return profile.default_modules, "profile", None, None
    if require_when_missing:
        return None, None, RUNTIME_STATUS_MISSING_CAPACITY, "modules"
    return 1, "default", None, None


def _parse_topology(
    params: Mapping[str, Any], *, allowed: tuple[str, ...] | None = None
) -> tuple[str, str | None]:
    raw = _text(params.get("capacity_topology")).lower() or "parallel"
    allowed_values = allowed or TOPOLOGIES
    if raw not in TOPOLOGIES or raw not in allowed_values:
        return raw, RUNTIME_STATUS_INVALID_TOPOLOGY
    return raw, None


def _read_energy_entity(
    hass: Any,
    entity_id: str,
    allowed_entities: frozenset[str] | None,
    *,
    units: tuple[str, ...],
    error_field: str,
) -> tuple[float | None, str | None, dict[str, Any]]:
    """Read an energy/capacity entity and convert Wh/kWh to kWh."""
    meta: dict[str, Any] = {"entity_id": entity_id}
    state, status, _ = _resource_error(hass, entity_id, allowed_entities)
    if status is not None or state is None:
        return None, status or RUNTIME_STATUS_UNAVAILABLE, meta
    unit = _unit(state)
    meta["unit"] = unit
    if unit not in units:
        return None, RUNTIME_STATUS_INVALID_UNIT, meta
    dc = _device_class(state)
    sc = _state_class(state)
    meta["device_class"] = dc or None
    meta["state_class"] = sc or None
    if dc and dc not in ("energy", "energy_storage"):
        return None, RUNTIME_STATUS_INVALID_UNIT, meta
    if sc == "total_increasing":
        return None, RUNTIME_STATUS_INVALID_UNIT, meta
    value = parse_state_number(getattr(state, "state", None))
    if value is None:
        return None, RUNTIME_STATUS_UNAVAILABLE, meta
    meta["raw_value"] = value
    kwh = value / 1000.0 if unit == "Wh" else value
    if kwh <= 0 or kwh > MAX_RUNTIME_CAPACITY_KWH:
        return None, RUNTIME_STATUS_INVALID_CAPACITY, meta
    return kwh, None, meta


def _resolve_profile_capacity(
    hass: Any,
    params: Mapping[str, Any],
    result: dict[str, Any],
    recognition: Mapping[str, Any],
    *,
    allowed_entities: frozenset[str] | None,
) -> tuple[dict[str, Any] | None, BatteryProfile | None, str | None, str | None]:
    del hass, allowed_entities
    explicit_raw = _text(params.get("profile")) or _text(params.get("battery_profile"))
    selected_by_user = False
    profile: BatteryProfile | None = None
    if explicit_raw:
        profile = get_profile(explicit_raw)
        if profile is None:
            return None, None, RUNTIME_STATUS_UNKNOWN_BATTERY_MODEL, "profile"
        selected_by_user = True
    elif recognition.get("recognized") and recognition.get("profile_id"):
        profile = get_profile(recognition.get("profile_id"))
        if profile is None:
            return None, None, RUNTIME_STATUS_UNKNOWN_BATTERY_MODEL, "profile"
    else:
        if recognition.get("status") == RECOGNITION_UNKNOWN_DEVICE:
            return None, None, RUNTIME_STATUS_UNKNOWN_DEVICE, "profile"
        return None, None, RUNTIME_STATUS_UNKNOWN_BATTERY_MODEL, "profile"

    modules, modules_source, status, error_field = _parse_modules(
        params, recognition, profile, require_when_missing=False
    )
    if status is not None:
        return None, profile, status, error_field
    topology, topology_status = _parse_topology(params, allowed=(profile.topology,))
    if topology_status is not None:
        return None, profile, topology_status, "capacity_topology"
    total_capacity = profile.calculation_capacity_kwh * (modules or 1)
    if total_capacity > MAX_RUNTIME_CAPACITY_KWH:
        return None, profile, RUNTIME_STATUS_INVALID_CAPACITY, "capacity_kwh"
    details: dict[str, Any] = {
        "source": "profile",
        "label_key": "device_profile",
        "profile_id": profile.profile_id,
        "manufacturer": profile.manufacturer,
        "model": profile.model,
        "chemistry": profile.chemistry,
        "nominal_voltage_v": profile.nominal_voltage_v,
        "nominal_capacity_ah": profile.nominal_capacity_ah,
        "nominal_energy_kwh": round(profile.nominal_energy_kwh * (modules or 1), 4),
        "catalog_capacity_kwh": round(profile.catalog_capacity_kwh * (modules or 1), 4),
        "usable_energy_kwh": (
            round(profile.usable_energy_kwh * (modules or 1), 4)
            if profile.usable_energy_kwh is not None
            else None
        ),
        "calculation_capacity_kwh": total_capacity,
        "capacity_kwh": total_capacity,
        "modules": modules,
        "modules_source": modules_source,
        "topology": topology,
        "recommended_dod_percent": profile.recommended_dod_percent,
        "default_min_soc_percent": profile.default_min_soc_percent,
        "dod_applied_separately": False,
        "capacity_basis_key": profile.capacity_basis_key,
        "capacity_basis": profile.capacity_basis,
        "usable_energy_basis": profile.usable_energy_basis,
        "selected_by_user": selected_by_user,
        "recognition_source": "user_selected" if selected_by_user else recognition.get("source"),
        "sources": list(profile.sources),
        "per_module": {
            "nominal_energy_kwh": profile.nominal_energy_kwh,
            "catalog_capacity_kwh": profile.catalog_capacity_kwh,
            "usable_energy_kwh": profile.usable_energy_kwh,
            "calculation_capacity_kwh": profile.calculation_capacity_kwh,
        },
    }
    result["profile"] = profile.as_dict()
    return details, profile, None, None


def _resolve_entity_capacity(
    hass: Any,
    params: Mapping[str, Any],
    result: dict[str, Any],
    recognition: Mapping[str, Any],
    *,
    allowed_entities: frozenset[str] | None,
) -> tuple[dict[str, Any] | None, str | None, str | None]:
    del result, recognition
    entity_id = _text(params.get("capacity_entity"))
    if not entity_id:
        return None, RUNTIME_STATUS_MISSING_CAPACITY, "capacity_entity"
    kwh, status, meta = _read_energy_entity(
        hass,
        entity_id,
        allowed_entities,
        units=("kWh", "Wh"),
        error_field="capacity_entity",
    )
    if status is not None or kwh is None:
        return None, status or RUNTIME_STATUS_MISSING_CAPACITY, "capacity_entity"
    details: dict[str, Any] = {
        "source": "entity",
        "label_key": "entity",
        "entity_id": entity_id,
        "capacity_kwh": kwh,
        "capacity_basis_key": "entity_energy_capacity",
        "capacity_basis": (
            "Capacity read directly from a Home Assistant energy entity and "
            "used as the accepted capacity for the runtime formula. No module "
            "multiplier is applied because the entity already represents the "
            "reported battery capacity."
        ),
        "usable_energy_kwh": None,
        "nominal_energy_kwh": None,
        "modules": None,
        "modules_source": None,
        "topology": None,
        **meta,
    }
    return details, None, None


def _conflicting(a: float, b: float) -> bool:
    largest = max(abs(a), abs(b), 1e-9)
    return abs(a - b) / largest > 0.01


def _resolve_calculated_capacity(
    hass: Any,
    params: Mapping[str, Any],
    result: dict[str, Any],
    recognition: Mapping[str, Any],
    *,
    allowed_entities: frozenset[str] | None,
) -> tuple[dict[str, Any] | None, str | None, str | None]:
    del result
    calculation = _text(params.get("capacity_calculation")).lower()
    if not calculation:
        if _has_value(params, "module_energy_entity") or _has_value(params, "module_energy_kwh"):
            calculation = "modules_x_energy"
        else:
            calculation = "voltage_ah"
    if calculation not in CAPACITY_CALCULATIONS:
        return None, RUNTIME_STATUS_INVALID_VALUE, "capacity_calculation"
    topology, topology_status = _parse_topology(params)
    if topology_status is not None:
        return None, topology_status, "capacity_topology"

    if calculation == "modules_x_energy":
        module_energy_source: str
        module_energy: float | None = None
        module_meta: dict[str, Any] = {}
        if _has_value(params, "module_energy_entity"):
            entity_id = _text(params.get("module_energy_entity"))
            kwh, status, meta = _read_energy_entity(
                hass,
                entity_id,
                allowed_entities,
                units=("kWh", "Wh"),
                error_field="module_energy_entity",
            )
            if status is not None or kwh is None:
                return None, status or RUNTIME_STATUS_MISSING_CAPACITY, "module_energy_entity"
            module_energy = kwh
            module_energy_source = "entity"
            module_meta = meta
        else:
            raw = params.get("module_energy_kwh")
            if raw is None or (isinstance(raw, str) and not raw.strip()):
                return None, RUNTIME_STATUS_MISSING_CAPACITY, "module_energy_kwh"
            parsed = _finite_number(raw)
            if parsed is None or parsed <= 0 or parsed > MAX_RUNTIME_CAPACITY_KWH:
                return None, RUNTIME_STATUS_INVALID_CAPACITY, "module_energy_kwh"
            module_energy = parsed
            module_energy_source = "manual"
        if _has_value(params, "module_energy_entity") and _has_value(params, "module_energy_kwh"):
            manual = _finite_number(params.get("module_energy_kwh"))
            if (
                manual is not None
                and module_energy is not None
                and _conflicting(module_energy, manual)
            ):
                return None, RUNTIME_STATUS_INVALID_CAPACITY, "module_energy_kwh"
        modules, modules_source, modules_status, modules_field = _parse_modules(
            params, recognition, None, require_when_missing=True
        )
        if modules_status is not None:
            return None, modules_status, modules_field
        assert modules is not None
        total = (module_energy or 0.0) * modules
        if total <= 0 or total > MAX_RUNTIME_CAPACITY_KWH:
            return None, RUNTIME_STATUS_INVALID_CAPACITY, "capacity_kwh"
        details: dict[str, Any] = {
            "source": "calculated",
            "label_key": "calculated_bms",
            "calculation": "modules_x_energy",
            "module_energy_kwh": module_energy,
            "module_energy_source": module_energy_source,
            "modules": modules,
            "modules_source": modules_source,
            "topology": topology,
            "capacity_kwh": total,
            "usable_energy_kwh": None,
            "nominal_energy_kwh": None,
            "capacity_basis_key": "modules_times_module_energy",
            "capacity_basis": (
                "Calculated from the number of identical modules multiplied by "
                "the energy of one module. Series or parallel interconnection of "
                "identical modules keeps the total energy equal to N x module "
                "energy; the reported total is not multiplied a second time."
            ),
            **module_meta,
        }
        return details, None, None

    # voltage_ah calculation
    nominal_voltage: float | None = None
    voltage_meta: dict[str, Any] = {}
    if _has_value(params, "nominal_voltage_entity"):
        entity_id = _text(params.get("nominal_voltage_entity"))
        state, status, _ = _resource_error(hass, entity_id, allowed_entities)
        if status is not None or state is None:
            return None, status or RUNTIME_STATUS_UNAVAILABLE, "nominal_voltage_entity"
        if _unit(state) != "V" or (_device_class(state) and _device_class(state) != "voltage"):
            return None, RUNTIME_STATUS_INVALID_UNIT, "nominal_voltage_entity"
        if not _is_nominal_voltage_entity(entity_id, state):
            return None, RUNTIME_STATUS_INVALID_ENTITY, "nominal_voltage_entity"
        voltage = parse_state_number(getattr(state, "state", None))
        if voltage is None or voltage <= 0 or voltage > 10000:
            return None, RUNTIME_STATUS_INVALID_VALUE, "nominal_voltage_v"
        nominal_voltage = voltage
        voltage_meta = {"nominal_voltage_entity": entity_id, "nominal_voltage_source": "entity"}
    else:
        raw = params.get("nominal_voltage_v")
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            return None, RUNTIME_STATUS_MISSING_CAPACITY, "nominal_voltage_v"
        parsed = _finite_number(raw)
        if parsed is None or parsed <= 0 or parsed > 10000:
            return None, RUNTIME_STATUS_INVALID_VALUE, "nominal_voltage_v"
        nominal_voltage = parsed
        voltage_meta = {"nominal_voltage_source": "manual"}
    if _has_value(params, "nominal_voltage_entity") and _has_value(params, "nominal_voltage_v"):
        manual = _finite_number(params.get("nominal_voltage_v"))
        if (
            manual is not None
            and nominal_voltage is not None
            and _conflicting(nominal_voltage, manual)
        ):
            return None, RUNTIME_STATUS_INVALID_CAPACITY, "nominal_voltage_v"

    capacity_ah: float | None = None
    ah_meta: dict[str, Any] = {}
    if _has_value(params, "capacity_ah_entity"):
        entity_id = _text(params.get("capacity_ah_entity"))
        state, status, _ = _resource_error(hass, entity_id, allowed_entities)
        if status is not None or state is None:
            return None, status or RUNTIME_STATUS_UNAVAILABLE, "capacity_ah_entity"
        if _unit(state) != "Ah" or _state_class(state) == "total_increasing":
            return None, RUNTIME_STATUS_INVALID_UNIT, "capacity_ah_entity"
        if _device_class(state) and _device_class(state) not in ("current", "energy_storage"):
            # Capacity sensors commonly have no device_class; reject unrelated
            # classes such as power/voltage when present.
            return None, RUNTIME_STATUS_INVALID_UNIT, "capacity_ah_entity"
        ah = parse_state_number(getattr(state, "state", None))
        if ah is None or ah <= 0 or ah > 100000:
            return None, RUNTIME_STATUS_INVALID_CAPACITY, "capacity_ah_entity"
        capacity_ah = ah
        ah_meta = {
            "capacity_ah_entity": entity_id,
            "capacity_ah": ah,
            "capacity_ah_source": "entity",
        }
    else:
        raw = params.get("capacity_ah")
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            return None, RUNTIME_STATUS_MISSING_CAPACITY, "capacity_ah"
        parsed = _finite_number(raw)
        if parsed is None or parsed <= 0 or parsed > 100000:
            return None, RUNTIME_STATUS_INVALID_CAPACITY, "capacity_ah"
        capacity_ah = parsed
        ah_meta = {"capacity_ah_source": "manual"}
    if _has_value(params, "capacity_ah_entity") and _has_value(params, "capacity_ah"):
        manual = _finite_number(params.get("capacity_ah"))
        if manual is not None and capacity_ah is not None and _conflicting(capacity_ah, manual):
            return None, RUNTIME_STATUS_INVALID_CAPACITY, "capacity_ah"

    scope = _text(params.get("capacity_ah_scope")).lower() or "bank"
    if scope not in AH_SCOPES:
        return None, RUNTIME_STATUS_INVALID_VALUE, "capacity_ah_scope"
    modules, modules_source, modules_status, modules_field = _parse_modules(
        params, recognition, None, require_when_missing=(scope == "module")
    )
    if modules_status is not None:
        return None, modules_status, modules_field
    modules_value = modules or 1
    assert nominal_voltage is not None and capacity_ah is not None
    if scope == "bank":
        total_voltage = nominal_voltage
        total_ah = capacity_ah
        multiplier_applied = False
        basis_key = "nominal_voltage_times_bank_ah"
        basis = (
            "Calculated from the nominal voltage and the total capacity in Ah "
            "reported for the whole battery bank. The module count is kept for "
            "information only and is not multiplied again, preventing double "
            "counting of BMS total capacity."
        )
    else:
        multiplier_applied = modules_value > 1
        if topology == "series":
            total_voltage = nominal_voltage * modules_value
            total_ah = capacity_ah
            basis_key = "series_modules_voltage_times_ah"
            basis = (
                "Calculated as one-module nominal voltage multiplied by the "
                "module count in series; total Ah stays equal to one module."
            )
        else:
            total_voltage = nominal_voltage
            total_ah = capacity_ah * modules_value
            basis_key = "parallel_modules_voltage_times_ah"
            basis = (
                "Calculated as one-module Ah capacity multiplied by the module "
                "count in parallel; total voltage stays equal to one module."
            )
    total = total_voltage * total_ah / 1000.0
    if total <= 0 or total > MAX_RUNTIME_CAPACITY_KWH:
        return None, RUNTIME_STATUS_INVALID_CAPACITY, "capacity_kwh"
    details = {
        "source": "calculated",
        "label_key": "calculated_bms",
        "calculation": "voltage_ah",
        "nominal_voltage_v": nominal_voltage,
        "capacity_ah": capacity_ah,
        "capacity_ah_scope": scope,
        "total_voltage_v": total_voltage,
        "total_capacity_ah": total_ah,
        "modules": modules_value,
        "modules_source": modules_source,
        "modules_multiplier_applied": multiplier_applied,
        "topology": topology,
        "capacity_kwh": total,
        "usable_energy_kwh": None,
        "nominal_energy_kwh": total,
        "capacity_basis_key": basis_key,
        "capacity_basis": basis,
        **voltage_meta,
        **ah_meta,
    }
    return details, None, None


def _is_nominal_voltage_entity(entity_id: str, state: Any) -> bool:
    attrs = getattr(state, "attributes", {}) or {}
    text = f"{entity_id} {attrs.get('friendly_name', '')}".lower()
    if "nominal" in text:
        return True
    return any("nominal" in str(key).lower() for key in attrs)


def _resolve_manual_capacity(
    params: Mapping[str, Any],
) -> tuple[dict[str, Any] | None, str | None, str | None]:
    raw = params.get("capacity_kwh")
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None, RUNTIME_STATUS_MISSING_CAPACITY, "capacity_kwh"
    capacity = _finite_number(raw)
    if capacity is None or capacity <= 0 or capacity > MAX_RUNTIME_CAPACITY_KWH:
        return None, RUNTIME_STATUS_INVALID_CAPACITY, "capacity_kwh"
    details: dict[str, Any] = {
        "source": "manual",
        "label_key": "manual",
        "capacity_kwh": capacity,
        "usable_energy_kwh": None,
        "nominal_energy_kwh": None,
        "capacity_basis_key": "manual",
        "capacity_basis": (
            "Manual capacity entered by the user and used as the accepted "
            "capacity in the runtime formula; the minimum SOC reserve is "
            "subtracted once by the formula."
        ),
    }
    return details, None, None


# ---------------------------------------------------------------------------
# SOC / min SOC / efficiency resolution
# ---------------------------------------------------------------------------


def _resolve_min_soc(
    hass: Any,
    params: Mapping[str, Any],
    result: dict[str, Any],
    *,
    allowed_entities: frozenset[str] | None,
) -> tuple[float | None, str | None, str | None]:
    raw_source = _text(params.get("min_soc_source")).lower()
    if not raw_source:
        raw_source = "manual" if _has_value(params, "min_soc") else "default"
    if raw_source not in MIN_SOC_SOURCES:
        return None, RUNTIME_STATUS_INVALID_VALUE, "min_soc_source"
    if raw_source == "default":
        value = DEFAULT_CALCULATED_MIN_SOC_PERCENT
        _set_simple_source(result, "min_soc", "default", value, label_key="default")
        return value, None, None
    if raw_source == "manual":
        if not _has_value(params, "min_soc"):
            return None, RUNTIME_STATUS_INVALID_MIN_SOC, "min_soc"
        value = _finite_number(params.get("min_soc"))
        if value is None or value < 0 or value > 100:
            return None, RUNTIME_STATUS_INVALID_MIN_SOC, "min_soc"
        _set_simple_source(result, "min_soc", "manual", value, label_key="manual")
        return value, None, None
    entity_id = _text(params.get("min_soc_entity"))
    if not entity_id:
        return None, RUNTIME_STATUS_NOT_CONFIGURED, "min_soc_entity"
    state, status, _ = _resource_error(hass, entity_id, allowed_entities)
    if status is not None or state is None:
        return None, status or RUNTIME_STATUS_UNAVAILABLE, "min_soc_entity"
    if _unit(state) != "%":
        return None, RUNTIME_STATUS_INVALID_UNIT, "min_soc_entity"
    value = parse_state_number(getattr(state, "state", None))
    if value is None or value < 0 or value > 100:
        return None, RUNTIME_STATUS_INVALID_MIN_SOC, "min_soc_entity"
    _set_simple_source(
        result,
        "min_soc",
        "entity",
        value,
        label_key="entity",
        entity_id=entity_id,
    )
    return value, None, None


def _resolve_efficiency(
    hass: Any,
    params: Mapping[str, Any],
    result: dict[str, Any],
    *,
    allowed_entities: frozenset[str] | None,
) -> tuple[float | None, str | None, str | None]:
    raw_source = _text(params.get("efficiency_source")).lower()
    if not raw_source:
        raw_source = "manual" if _has_value(params, "efficiency") else "default"
    if raw_source not in EFFICIENCY_SOURCES:
        return None, RUNTIME_STATUS_INVALID_VALUE, "efficiency_source"
    if raw_source == "default":
        value = DEFAULT_CALCULATED_EFFICIENCY_PERCENT
        _set_simple_source(
            result,
            "efficiency",
            "default",
            value,
            label_key="default",
            manufacturer_measurement=False,
        )
        return value, None, None
    if raw_source == "manual":
        if not _has_value(params, "efficiency"):
            return None, RUNTIME_STATUS_INVALID_EFFICIENCY, "efficiency"
        value = _finite_number(params.get("efficiency"))
        if value is None or value <= 0 or value > 100:
            return None, RUNTIME_STATUS_INVALID_EFFICIENCY, "efficiency"
        _set_simple_source(
            result,
            "efficiency",
            "manual",
            value,
            label_key="manual",
            manufacturer_measurement=False,
        )
        return value, None, None
    entity_id = _text(params.get("efficiency_entity"))
    if not entity_id:
        return None, RUNTIME_STATUS_NOT_CONFIGURED, "efficiency_entity"
    state, status, _ = _resource_error(hass, entity_id, allowed_entities)
    if status is not None or state is None:
        return None, status or RUNTIME_STATUS_UNAVAILABLE, "efficiency_entity"
    if _unit(state) != "%":
        return None, RUNTIME_STATUS_INVALID_UNIT, "efficiency_entity"
    value = parse_state_number(getattr(state, "state", None))
    if value is None or value <= 0 or value > 100:
        return None, RUNTIME_STATUS_INVALID_EFFICIENCY, "efficiency_entity"
    _set_simple_source(
        result,
        "efficiency",
        "entity",
        value,
        label_key="entity",
        entity_id=entity_id,
        manufacturer_measurement=False,
    )
    return value, None, None


# ---------------------------------------------------------------------------
# Main v2 calculation
# ---------------------------------------------------------------------------


def calculate_v2_runtime(
    hass: Any,
    params: Mapping[str, Any],
    result: dict[str, Any],
    allowed_entities: frozenset[str] | None,
) -> dict[str, Any]:
    """Evaluate a 2.2 source-based calculated runtime configuration."""
    result["schema_version"] = 2
    result["source"] = "estimate"
    result["estimate"] = True
    result["sources"] = {}
    result["available_profiles"] = available_profiles()

    devices, entities = _registry_snapshot(hass)
    visible_entities = _visible_entity_entries(entities, allowed_entities)
    visible_devices = _visible_devices(devices, visible_entities, allowed_entities)
    visible_states = _iter_state_map(hass, allowed_entities)
    recognition = recognize_storage(visible_devices, visible_entities, visible_states)
    result["recognition"] = recognition
    result["profile"] = None

    raw_capacity_source = _text(params.get("capacity_source")).lower()
    if not raw_capacity_source:
        if _has_value(params, "profile") or _has_value(params, "battery_profile"):
            capacity_source = "auto"
        elif _has_value(params, "capacity_entity"):
            capacity_source = "entity"
        elif _has_value(params, "capacity_calculation") or any(
            _has_value(params, key)
            for key in (
                "nominal_voltage_entity",
                "nominal_voltage_v",
                "capacity_ah_entity",
                "capacity_ah",
                "module_energy_entity",
                "module_energy_kwh",
            )
        ):
            capacity_source = "calculated"
        elif _has_value(params, "capacity_kwh"):
            capacity_source = "manual"
        else:
            capacity_source = "auto"
    else:
        capacity_source = CAPACITY_SOURCE_ALIASES.get(raw_capacity_source, "")

    if capacity_source not in ("auto", "entity", "calculated", "manual"):
        return _fail(result, RUNTIME_STATUS_INVALID_VALUE, "capacity_source")

    details: dict[str, Any] | None
    if capacity_source == "auto":
        details, _profile, status, error_field = _resolve_profile_capacity(
            hass, params, result, recognition, allowed_entities=allowed_entities
        )
    elif capacity_source == "entity":
        details, status, error_field = _resolve_entity_capacity(
            hass, params, result, recognition, allowed_entities=allowed_entities
        )
    elif capacity_source == "calculated":
        details, status, error_field = _resolve_calculated_capacity(
            hass, params, result, recognition, allowed_entities=allowed_entities
        )
    else:
        details, status, error_field = _resolve_manual_capacity(params)

    if status is not None or details is None:
        result["capacity_source"] = capacity_source
        result["sources"]["capacity"] = {
            "source": capacity_source,
            "label_key": capacity_source,
            "status": status,
        }
        return _fail(result, status or RUNTIME_STATUS_MISSING_CAPACITY, error_field)

    capacity_kwh = float(details["capacity_kwh"])
    result["capacity_kwh"] = capacity_kwh
    result["capacity_source"] = details["source"]
    result["capacity_details"] = details
    _set_capacity_source(result, details)

    min_soc, status, error_field = _resolve_min_soc(
        hass, params, result, allowed_entities=allowed_entities
    )
    if status is not None or min_soc is None:
        return _fail(result, status or RUNTIME_STATUS_INVALID_MIN_SOC, error_field)
    result["min_soc_percent"] = min_soc

    efficiency, status, error_field = _resolve_efficiency(
        hass, params, result, allowed_entities=allowed_entities
    )
    if status is not None or efficiency is None:
        return _fail(result, status or RUNTIME_STATUS_INVALID_EFFICIENCY, error_field)
    result["efficiency_percent"] = efficiency

    # Load entity: always a live power entity, never an energy counter.
    load_entity = _text(params.get("load_entity"))
    result["load_entity"] = load_entity or None
    if not load_entity:
        return _fail(result, RUNTIME_STATUS_NOT_CONFIGURED, "load_entity")
    if not _valid_entity_id(load_entity):
        return _fail(result, RUNTIME_STATUS_INVALID_ENTITY, "load_entity")
    if allowed_entities is not None and load_entity not in allowed_entities:
        return _fail(result, RUNTIME_STATUS_UNAVAILABLE, "load_entity")
    load_state = hass.states.get(load_entity)
    if load_state is None:
        return _fail(result, RUNTIME_STATUS_UNAVAILABLE, "load_entity")
    load_dc = _device_class(load_state)
    load_sc = _state_class(load_state)
    if load_dc != "power" or load_sc == "total_increasing":
        result["sources"]["load"] = {
            "source": "entity",
            "label_key": "entity",
            "entity_id": load_entity,
            "status": RUNTIME_STATUS_INVALID_UNIT,
        }
        return _fail(result, RUNTIME_STATUS_INVALID_UNIT, "load_entity")

    soc_entity = _text(params.get("soc_entity"))
    soc_state: Any | None = None
    raw_soc_source = _text(params.get("soc_source")).lower()
    if not raw_soc_source:
        if _has_value(params, "soc_value") and not soc_entity:
            raw_soc_source = "manual"
        else:
            raw_soc_source = "entity"
    if raw_soc_source not in SOC_SOURCES:
        return _fail(result, RUNTIME_STATUS_INVALID_VALUE, "soc_source")
    if raw_soc_source == "entity":
        result["soc_entity"] = soc_entity or None
        if not soc_entity:
            return _fail(result, RUNTIME_STATUS_NOT_CONFIGURED, "soc_entity")
        if not _valid_entity_id(soc_entity):
            return _fail(result, RUNTIME_STATUS_INVALID_ENTITY, "soc_entity")
        if allowed_entities is not None and soc_entity not in allowed_entities:
            return _fail(result, RUNTIME_STATUS_UNAVAILABLE, "soc_entity")
        soc_state = hass.states.get(soc_entity)
        if soc_state is None:
            return _fail(result, RUNTIME_STATUS_UNAVAILABLE, "soc_entity")
        if str(getattr(soc_state, "state", "")).strip().lower() in (
            "unknown",
            "unavailable",
            "",
        ):
            return _fail(result, RUNTIME_STATUS_UNAVAILABLE, "soc_entity")
        soc_value = getattr(soc_state, "state", None)
        soc_unit = _unit(soc_state)
    else:
        result["soc_entity"] = None
        if not _has_value(params, "soc_value"):
            return _fail(result, RUNTIME_STATUS_NOT_CONFIGURED, "soc_value")
        soc_value = params.get("soc_value")
        soc_unit = "%"
        parsed = _finite_number(soc_value)
        if parsed is None or parsed < 0 or parsed > 100:
            _set_simple_source(
                result,
                "soc",
                "manual",
                None,
                label_key="manual",
                manual=True,
                static_warning=True,
            )
            return _fail(result, RUNTIME_STATUS_INVALID_VALUE, "soc_value")

    # Validate current SOC before calling the shared estimator so invalid
    # manual/entity SOC gets a precise error field/status.
    if raw_soc_source == "entity":
        parsed_soc, soc_status = battery_soc_percent(soc_value, soc_unit)
        if soc_status != RUNTIME_STATUS_OK or parsed_soc is None:
            if soc_status == RUNTIME_STATUS_INVALID_UNIT:
                return _fail(result, soc_status, "soc_entity")
            if soc_status == RUNTIME_STATUS_INVALID_VALUE:
                return _fail(result, soc_status, "soc_entity")
            return _fail(result, soc_status, "soc_entity")
        result["soc_percent"] = parsed_soc
        result["soc_manual"] = False
        _set_simple_source(
            result,
            "soc",
            "entity",
            parsed_soc,
            label_key="entity",
            entity_id=soc_entity,
            unit="%",
            manual=False,
            static_warning=False,
        )
    else:
        parsed_soc = _finite_number(soc_value)
        assert parsed_soc is not None
        result["soc_percent"] = parsed_soc
        result["soc_manual"] = True
        _set_simple_source(
            result,
            "soc",
            "manual",
            parsed_soc,
            label_key="manual",
            entity_id=None,
            unit="%",
            manual=True,
            static_warning=True,
        )

    load_w, load_status = load_power_watts(getattr(load_state, "state", None), _unit(load_state))
    if load_status != RUNTIME_STATUS_OK or load_w is None:
        result["sources"]["load"] = {
            "source": "entity",
            "label_key": "entity",
            "entity_id": load_entity,
            "unit": _unit(load_state),
            "status": load_status,
        }
        return _fail(result, load_status, "load_entity")
    result["load_power_w"] = load_w
    result["sources"]["load"] = {
        "source": "entity",
        "label_key": "entity",
        "entity_id": load_entity,
        "unit": _unit(load_state),
        "value_w": load_w,
        "status": RUNTIME_STATUS_OK,
    }

    estimate = estimate_runtime(
        load_value=getattr(load_state, "state", None),
        load_unit=_unit(load_state),
        soc_value=soc_value,
        soc_unit=soc_unit,
        capacity_kwh=capacity_kwh,
        min_soc_percent=min_soc,
        efficiency_percent=efficiency,
        load_reported_at=_state_reported_at(load_state),
        soc_reported_at=_state_reported_at(soc_state) if soc_state is not None else None,
        now=dt_util.utcnow(),
    )
    result.update(estimate)
    if result["status"] == RUNTIME_STATUS_STALE:
        result["status"] = RUNTIME_STATUS_STALE_DATA
    result["source"] = "estimate"
    result["estimate"] = True
    result["capacity_kwh"] = capacity_kwh
    result["min_soc_percent"] = min_soc
    result["efficiency_percent"] = efficiency
    result["capacity_source"] = details["source"]
    result["capacity_details"] = details
    if result["status"] != RUNTIME_STATUS_OK and not result.get("error_field"):
        if result["status"] == RUNTIME_STATUS_NO_LOAD:
            result["error_field"] = "load_entity"
        elif result["status"] == RUNTIME_STATUS_STALE_DATA:
            result["error_field"] = "load_entity"
        elif result["status"] in (RUNTIME_STATUS_INVALID_UNIT, RUNTIME_STATUS_INVALID_VALUE):
            result["error_field"] = "load_entity"
        elif result["status"] == RUNTIME_STATUS_SOC_BELOW_MIN:
            result["error_field"] = "min_soc_source"
        elif result["status"] == RUNTIME_STATUS_UNAVAILABLE:
            result["error_field"] = "load_entity"
    if result["status"] in (RUNTIME_STATUS_OK, RUNTIME_STATUS_NO_LOAD):
        freshness_states = [load_state]
        if soc_state is not None:
            freshness_states.append(soc_state)
        result["valid_until"] = _valid_until(*freshness_states)
    else:
        result["valid_until"] = None
    return result


__all__ = [
    "CAPACITY_SOURCE_ALIASES",
    "ENTITY_FIELDS",
    "V2_MARKER_KEYS",
    "calculate_v2_runtime",
    "is_v2_payload",
    "recognition_candidate_entity_ids",
    "requested_entity_ids",
]
