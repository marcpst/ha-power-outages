"""Conservative auto-detection of Deye/Solarman runtime inputs.

Only unambiguous, direct sensors are proposed:

* the inverter's combined ``*_load_power`` sensor (W or kW, measurement,
  device_class power) - never phase sensors, UPS backup output, grid import,
  inverter output or cumulative energy sensors;
* the primary ``*_battery`` state-of-charge sensor (%, measurement,
  device_class battery) - never single battery-pack sensors such as
  ``*_battery_1``.

Usable battery capacity is never guessed: Deye exposes configured Ah values,
nominal voltage attributes and an estimated kWh capacity sensor that is only
calculated while charging or discharging. The user must enter usable kWh
manually. When several inverter families or candidates exist, nothing is
proposed for the ambiguous field.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

LOAD_SUFFIX = "_load_power"
SOC_SUFFIX = "_battery"
POWER_UNITS = frozenset({"W", "kW"})
SOC_UNITS = frozenset({"%"})
DEYE_HINTS = ("deye",)


@dataclass(frozen=True)
class RuntimeSuggestions:
    """Entity IDs that may be offered as initial values in the estimate step."""

    load_power_entity: str | None = None
    battery_soc_entity: str | None = None

    def as_dict(self) -> dict[str, str]:
        result: dict[str, str] = {}
        if self.load_power_entity:
            result["load_power_entity"] = self.load_power_entity
        if self.battery_soc_entity:
            result["battery_soc_entity"] = self.battery_soc_entity
        return result


def _field(item: Any, name: str, default: Any = None) -> Any:
    if isinstance(item, Mapping):
        return item.get(name, default)
    return getattr(item, name, default)


def _attributes(item: Any) -> Mapping[str, Any]:
    attrs = _field(item, "attributes", {})
    return attrs if isinstance(attrs, Mapping) else {}


def _unit(item: Any) -> str:
    return str(_attributes(item).get("unit_of_measurement") or "").strip()


def _has_deye_hint(entity_id: str, attrs: Mapping[str, Any]) -> bool:
    friendly = str(attrs.get("friendly_name") or "").lower()
    identifier = entity_id.lower()
    return any(hint in identifier or hint in friendly for hint in DEYE_HINTS)


def _is_direct_load(item: Any, entity_id: str) -> bool:
    attrs = _attributes(item)
    if not entity_id.endswith(LOAD_SUFFIX) or len(entity_id) <= len(LOAD_SUFFIX):
        return False
    if not _has_deye_hint(entity_id, attrs):
        return False
    if _unit(item) not in POWER_UNITS:
        return False
    if str(attrs.get("device_class") or "") != "power":
        return False
    if str(attrs.get("state_class") or "") != "measurement":
        return False
    return True


def _is_primary_soc(item: Any, entity_id: str) -> bool:
    attrs = _attributes(item)
    if not entity_id.endswith(SOC_SUFFIX) or len(entity_id) <= len(SOC_SUFFIX):
        return False
    # Keep only the primary battery entity; pack-level *_battery_1, *_battery_2
    # (and any other sub-sensor) are intentionally excluded by the exact suffix.
    if not _has_deye_hint(entity_id, attrs):
        return False
    if _unit(item) not in SOC_UNITS:
        return False
    if str(attrs.get("device_class") or "") != "battery":
        return False
    if str(attrs.get("state_class") or "") != "measurement":
        return False
    return True


def _prefix(entity_id: str, suffix: str) -> str:
    return entity_id[: -len(suffix)]


def suggest_runtime_entities(states: Iterable[Any]) -> RuntimeSuggestions:
    """Return unambiguous Deye load/SOC suggestions from Home Assistant states."""
    loads: dict[str, str] = {}
    socs: dict[str, str] = {}
    for item in states:
        entity_id = str(_field(item, "entity_id") or "").strip().lower()
        if not entity_id.startswith("sensor."):
            continue
        if _is_direct_load(item, entity_id):
            loads[_prefix(entity_id, LOAD_SUFFIX)] = entity_id
        elif _is_primary_soc(item, entity_id):
            socs[_prefix(entity_id, SOC_SUFFIX)] = entity_id

    families = set(loads) | set(socs)
    if len(families) != 1:
        # No inverter family or several families: do not guess across devices.
        return RuntimeSuggestions()

    family = next(iter(families))
    return RuntimeSuggestions(
        load_power_entity=loads.get(family),
        battery_soc_entity=socs.get(family),
    )
