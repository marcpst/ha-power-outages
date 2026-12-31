"""Battery storage profiles and conservative Home Assistant device recognition.

The module is deliberately free of Home Assistant imports so the profile data
and recognition rules can be unit-tested with plain objects. Home Assistant
registries and states are adapted by :mod:`runtime_api`.

Auto-recognition is conservative:

* a profile is selected only when a battery device, BMS attribute or BMS
  entity explicitly identifies a supported storage model;
* a recognised inverter model never implies a battery model;
* conflicting models or capacities leave the profile unresolved instead of
  guessing.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

RECOGNITION_RECOGNIZED = "recognized"
RECOGNITION_AMBIGUOUS = "ambiguous"
RECOGNITION_UNKNOWN_BATTERY_MODEL = "unknown_battery_model"
RECOGNITION_UNKNOWN_DEVICE = "unknown_device"

MODULE_ATTRIBUTE_KEYS = (
    "module_count",
    "modules",
    "battery_count",
    "battery_qty",
    "parallel_count",
    "number_of_batteries",
)
MODEL_ATTRIBUTE_KEYS = (
    "battery_model",
    "bms_model",
    "storage_model",
    "battery_type",
    "device_model",
    "model",
)
MANUFACTURER_ATTRIBUTES = ("battery_manufacturer", "bms_manufacturer", "manufacturer")

_PACK_SOC_ENTITY = re.compile(r"(?:^|_)battery_(\d+)$")
_INVERTER_ENTITY_HINTS = (
    "_load_power",
    "_load_l",
    "_grid_power",
    "_grid_l",
    "_pv",
    "_output_",
    "device",
    "_work_mode",
    "_energy_",
    "total_load",
    "_power_losses",
)
_BATTERY_ENTITY_HINTS = (
    "_battery",
    "battery_",
    "bms",
    "_soc",
    "_capacity",
    "_soh",
    "_cell",
    "_cycles",
    "_imbalance",
)
_INVERTER_MODEL_HINTS = ("SUN-", "SG0", "SG04", "SG05", "SG01", "HYBRID")


@dataclass(frozen=True)
class BatteryProfile:
    """Supported storage model with explicit capacity provenance."""

    profile_id: str
    manufacturer: str
    model: str
    aliases: tuple[str, ...]
    chemistry: str
    nominal_voltage_v: float
    nominal_capacity_ah: float
    nominal_energy_kwh: float
    catalog_capacity_kwh: float
    usable_energy_kwh: float | None
    recommended_dod_percent: float | None
    calculation_capacity_kwh: float
    default_min_soc_percent: float
    default_modules: int
    max_modules: int
    topology: str
    capacity_basis_key: str
    capacity_basis: str
    usable_energy_basis: str
    sources: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        """Return the JSON-serialisable profile shown in the editor/diagnostics."""
        return {
            "id": self.profile_id,
            "manufacturer": self.manufacturer,
            "model": self.model,
            "chemistry": self.chemistry,
            "nominal_voltage_v": self.nominal_voltage_v,
            "nominal_capacity_ah": self.nominal_capacity_ah,
            "nominal_energy_kwh": self.nominal_energy_kwh,
            "catalog_capacity_kwh": self.catalog_capacity_kwh,
            "usable_energy_kwh": self.usable_energy_kwh,
            "recommended_dod_percent": self.recommended_dod_percent,
            "calculation_capacity_kwh": self.calculation_capacity_kwh,
            "default_min_soc_percent": self.default_min_soc_percent,
            "default_modules": self.default_modules,
            "max_modules": self.max_modules,
            "topology": self.topology,
            "capacity_basis_key": self.capacity_basis_key,
            "capacity_basis": self.capacity_basis,
            "usable_energy_basis": self.usable_energy_basis,
            "sources": list(self.sources),
        }


DEYE_SE_F16_C_LV = BatteryProfile(
    profile_id="deye_se_f16_c_lv",
    manufacturer="Deye",
    model="SE-F16-C LV",
    aliases=("SE-F16-C LV", "SE-F16-C", "SE-F16", "SE-F16 LV", "SEF16CLV", "SEF16C", "SEF16"),
    chemistry="LiFePO4",
    nominal_voltage_v=51.2,
    nominal_capacity_ah=314.0,
    nominal_energy_kwh=round(51.2 * 314.0 / 1000.0, 4),
    catalog_capacity_kwh=16.0,
    usable_energy_kwh=14.4,
    recommended_dod_percent=90.0,
    # The runtime formula subtracts the configured minimum SOC. Using the
    # manufacturer's 16 kWh nominal energy with the default 10 % reserve gives
    # 14.4 kWh (the documented usable energy at 90 % DoD) exactly once.
    calculation_capacity_kwh=16.0,
    default_min_soc_percent=10.0,
    default_modules=1,
    max_modules=64,
    topology="parallel",
    capacity_basis_key="manufacturer_nominal_energy_rounded",
    capacity_basis=(
        "Deye SE-F12/SE-F16 EU user manual (B02, 2026-11-12), section 9: "
        "nominal energy 16 kWh, recommended depth of discharge 90 %. The "
        "runtime uses this 16 kWh nominal value and applies the configured "
        "minimum SOC once (default 10 %); the 90 % DoD is not applied as a "
        "second multiplier."
    ),
    usable_energy_basis=(
        "Deye SE-F16-C EU warranty test list and Deye documentation state "
        "14.4 kWh system usable energy at 90 % DoD (44.8 V end-of-discharge "
        "voltage); reported for information only. It is not multiplied again "
        "in the runtime formula."
    ),
    sources=(
        "https://deye.com/wp-content/uploads/2026/11/"
        "deye-ess-user-manual-se-f12-se-f16-eu-en-de-v-b02-_20261112.pdf",
        "https://deye.com/product/se-f16/",
        "https://deye.com/blog/314ah-vs-280ah-vs-100ah-lfp-battery-cells-16kwh/",
    ),
)

PROFILES: tuple[BatteryProfile, ...] = (DEYE_SE_F16_C_LV,)
PROFILES_BY_ID: dict[str, BatteryProfile] = {profile.profile_id: profile for profile in PROFILES}


def available_profiles() -> list[dict[str, Any]]:
    """Return profile summaries for discovery responses and editor choices."""
    return [profile.as_dict() for profile in PROFILES]


def get_profile(profile_id: Any) -> BatteryProfile | None:
    """Resolve a profile by canonical id or by a documented model alias."""
    if not isinstance(profile_id, str):
        return None
    text = profile_id.strip()
    if not text:
        return None
    if text.lower() in PROFILES_BY_ID:
        return PROFILES_BY_ID[text.lower()]
    normalized = _normalize_model(text)
    for profile in PROFILES:
        if normalized in {_normalize_model(alias) for alias in profile.aliases}:
            return profile
    return None


def _field(item: Any, name: str, default: Any = None) -> Any:
    if isinstance(item, Mapping):
        return item.get(name, default)
    return getattr(item, name, default)


def _attributes(item: Any) -> Mapping[str, Any]:
    if isinstance(item, Mapping):
        attrs = item.get("attributes", {})
    else:
        attrs = getattr(item, "attributes", {})
    return attrs if isinstance(attrs, Mapping) else {}


def _normalize_model(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"[^A-Z0-9]", "", str(value).upper())


def _is_deye(manufacturer: Any) -> bool:
    return "deye" in str(manufacturer or "").lower()


def _model_is_inverter(model: str) -> bool:
    upper = str(model or "").upper()
    return any(hint in upper for hint in _INVERTER_MODEL_HINTS)


def match_profile_model(manufacturer: Any, model: Any) -> BatteryProfile | None:
    """Return a profile only for an explicit, non-inverter storage model match."""
    text = str(model or "").strip()
    if not text:
        return None
    manufacturer_text = str(manufacturer or "").strip()
    if manufacturer_text and not _is_deye(manufacturer_text):
        return None
    if _model_is_inverter(text):
        return None
    normalized = _normalize_model(text)
    for profile in PROFILES:
        if normalized == _normalize_model(profile.model) or normalized in {
            _normalize_model(alias) for alias in profile.aliases
        }:
            return profile
    return None


def _is_battery_like_entity(entity_id: str, entity: Any, state: Any) -> bool:
    lower = entity_id.lower()
    name = str(_field(entity, "original_name", "") or "").lower()
    friendly = str(_attributes(state).get("friendly_name", "") or "").lower()
    if any(hint in lower for hint in ("_battery", "battery_", "bms")):
        return True
    return "battery" in name or "battery" in friendly or "bms" in name or "bms" in friendly


def _entity_is_inverter_only_device(entities_for_device: list[str]) -> bool:
    if not entities_for_device:
        return False
    inverter = sum(
        1
        for entity_id in entities_for_device
        if any(h in entity_id.lower() for h in _INVERTER_ENTITY_HINTS)
    )
    battery = sum(
        1
        for entity_id in entities_for_device
        if any(h in entity_id.lower() for h in _BATTERY_ENTITY_HINTS)
    )
    return inverter > 0 and inverter >= battery


def _parse_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value if value >= 1 else None
    if isinstance(value, float):
        return int(value) if value.is_integer() and value >= 1 else None
    text = str(value).strip()
    if not text:
        return None
    try:
        number = float(text)
    except ValueError:
        return None
    if not number.is_integer() or number < 1 or number > 64:
        return None
    return int(number)


def _normalize_devices(devices: Iterable[Any]) -> list[Any]:
    return list(devices or ())


def _normalize_entities(entities: Iterable[Any]) -> list[Any]:
    return list(entities or ())


def _entities_by_device(entities: list[Any]) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = {}
    for entity in entities:
        entity_id = str(_field(entity, "entity_id", "") or "")
        device_id = _field(entity, "device_id")
        if entity_id and device_id:
            grouped.setdefault(str(device_id), []).append(entity_id)
    return grouped


def _detect_modules(
    devices: list[Any],
    entities: list[Any],
    states: Mapping[str, Any],
    battery_device_ids: set[str],
    matched_profile_device_ids: set[str],
) -> tuple[int | None, str | None]:
    attribute_counts: list[int] = []
    for state in states.values():
        attrs = _attributes(state)
        for key in MODULE_ATTRIBUTE_KEYS:
            if key in attrs:
                parsed = _parse_int(attrs.get(key))
                if parsed is not None:
                    attribute_counts.append(parsed)
    if attribute_counts:
        unique = sorted(set(attribute_counts))
        if len(unique) == 1:
            return unique[0], "bms_attributes"
        return None, "ambiguous"

    pack_indices: list[int] = []
    for entity in entities:
        entity_id = str(_field(entity, "entity_id", "") or "")
        lower = entity_id.lower()
        if not lower.startswith("sensor."):
            continue
        match = _PACK_SOC_ENTITY.search(lower)
        if match:
            index = int(match.group(1))
            if 1 <= index <= 64:
                pack_indices.append(index)
    for entity_id in states:
        lower = str(entity_id).lower()
        if lower.startswith("sensor.") and _PACK_SOC_ENTITY.search(lower):
            match = _PACK_SOC_ENTITY.search(lower)
            if match:
                index = int(match.group(1))
                if 1 <= index <= 64:
                    pack_indices.append(index)
    if pack_indices:
        unique = sorted(set(pack_indices))
        if unique == list(range(1, len(unique) + 1)):
            return len(unique), "bms_pack_entities"
        return None, "ambiguous_pack_entities"

    if matched_profile_device_ids:
        return len(matched_profile_device_ids), "battery_devices"
    if len(battery_device_ids) == 1:
        return 1, "battery_device"
    return None, None


def _credible_battery_model_attribute(
    key: str, model: str, manufacturer: str | None, profile_matched: bool
) -> bool:
    """Reject generic device model attributes from non-storage battery sensors."""
    if profile_matched:
        return True
    if key in ("battery_model", "bms_model", "storage_model"):
        return True
    if manufacturer and _is_deye(manufacturer):
        return True
    upper = model.upper()
    return upper.startswith("SE-F") or any(
        token in upper for token in ("BATTERY", "BMS", "LIFEPO4", "LFP", "ESS")
    )


def recognize_storage(
    devices: Iterable[Any] = (),
    entities: Iterable[Any] = (),
    states: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Recognise inverter and storage model information from HA-like objects."""
    device_list = _normalize_devices(devices)
    entity_list = _normalize_entities(entities)
    state_map: Mapping[str, Any] = states or {}
    device_entities = _entities_by_device(entity_list)

    entity_ids_by_device: dict[str, list[str]] = {}
    for device in device_list:
        device_id = str(_field(device, "id", "") or "")
        if not device_id:
            continue
        entity_ids_by_device[device_id] = list(device_entities.get(device_id, []))

    battery_device_ids: set[str] = set()
    inverter_devices: list[dict[str, Any]] = []
    matched_profile_device_ids: set[str] = set()
    profile_hits: list[dict[str, Any]] = []
    detected_models: list[str] = []
    unrecognized_models: list[str] = []

    for device in device_list:
        device_id = str(_field(device, "id", "") or "")
        if not device_id:
            continue
        manufacturer = str(_field(device, "manufacturer", "") or "").strip()
        model = str(_field(device, "model", "") or _field(device, "model_id", "") or "").strip()
        attached = entity_ids_by_device.get(device_id, [])
        lower_model = model.lower()
        battery_device = any(
            token in lower_model
            for token in ("se-f", "battery", "bms", "storage", "lifepo4", "lfp")
        ) and not _model_is_inverter(model)
        all_battery_entities = bool(attached) and all(
            _is_battery_like_entity(entity_id, {}, state_map.get(entity_id))
            for entity_id in attached
        )
        # A child device of a Deye inverter that exposes only BMS sensors is a
        # battery/BMS device (the real installation uses this layout with no
        # model field). Other domestic appliances with a battery sensor are
        # never classified as house energy storage.
        if (
            not battery_device
            and all_battery_entities
            and (
                (_field(device, "via_device_id") and _is_deye(manufacturer))
                or (_is_deye(manufacturer) and not model)
            )
        ):
            battery_device = True

        inverter = (
            not battery_device
            and (_is_deye(manufacturer) or _model_is_inverter(model))
            and (
                model
                or manufacturer
                or any(
                    any(
                        hint in entity_id.lower()
                        for hint in ("_load_power", "_grid_power", "_pv", "device")
                    )
                    for entity_id in attached
                )
            )
        )
        if inverter and (manufacturer or model):
            inverter_devices.append(
                {
                    "manufacturer": manufacturer or None,
                    "model": model or None,
                    "source": "device_registry",
                }
            )
            continue

        if battery_device:
            battery_device_ids.add(device_id)
            if model:
                matched = match_profile_model(manufacturer, model)
                if matched is not None:
                    matched_profile_device_ids.add(device_id)
                    profile_hits.append(
                        {
                            "profile_id": matched.profile_id,
                            "manufacturer": matched.manufacturer,
                            "model": matched.model,
                            "matched_model": model,
                            "source": "device_registry_model",
                            "device_manufacturer": manufacturer or None,
                        }
                    )
                else:
                    detected_models.append(model)
                    if model not in unrecognized_models:
                        unrecognized_models.append(model)

    # BMS attributes and entity names can carry the battery model even when the
    # registry entry only has a serial number (as in the real Deye installation).
    for entity in entity_list:
        entity_id = str(_field(entity, "entity_id", "") or "")
        if not entity_id:
            continue
        state = state_map.get(entity_id)
        if not _is_battery_like_entity(entity_id, entity, state):
            continue
        lower = entity_id.lower()
        if any(token in lower for token in ("_device", "load_power", "grid_power", "pv_power")):
            continue
        attrs = _attributes(state)
        attr_model = None
        attr_key = None
        for key in MODEL_ATTRIBUTE_KEYS:
            if attrs.get(key) not in (None, ""):
                attr_model = str(attrs[key]).strip()
                attr_key = key
                break
        if attr_model:
            manufacturer = None
            for key in MANUFACTURER_ATTRIBUTES:
                if attrs.get(key):
                    manufacturer = str(attrs[key]).strip()
                    break
            matched = match_profile_model(manufacturer, attr_model)
            credible = _credible_battery_model_attribute(
                attr_key or "", attr_model, manufacturer, matched is not None
            )
            if matched is not None and not _model_is_inverter(attr_model):
                profile_hits.append(
                    {
                        "profile_id": matched.profile_id,
                        "manufacturer": matched.manufacturer,
                        "model": matched.model,
                        "matched_model": attr_model,
                        "source": "bms_attribute",
                        "entity_id": entity_id,
                    }
                )
            elif (
                credible
                and not _model_is_inverter(attr_model)
                and attr_model not in unrecognized_models
            ):
                detected_models.append(attr_model)
                unrecognized_models.append(attr_model)
        original_name = str(_field(entity, "original_name", "") or "")
        for profile in PROFILES:
            if any(
                _normalize_model(alias)
                and _normalize_model(alias) in _normalize_model(original_name)
                for alias in profile.aliases
            ):
                profile_hits.append(
                    {
                        "profile_id": profile.profile_id,
                        "manufacturer": profile.manufacturer,
                        "model": profile.model,
                        "matched_model": profile.model,
                        "source": "bms_entity_name",
                        "entity_id": entity_id,
                    }
                )

    # Inspect attributes on all battery states too (states may exist without a
    # full entity registry in pure tests).
    for entity_id, state in state_map.items():
        lower = str(entity_id).lower()
        if not _is_battery_like_entity(str(entity_id), {}, state):
            continue
        if any(token in lower for token in ("_device", "load_power", "grid_power", "pv_power")):
            continue
        attrs = _attributes(state)
        for key in MODEL_ATTRIBUTE_KEYS:
            value = attrs.get(key)
            if value in (None, ""):
                continue
            model_text = str(value).strip()
            if model_text in unrecognized_models:
                continue
            if any(hit.get("matched_model") == model_text for hit in profile_hits):
                continue
            manufacturer = None
            for manufacturer_key in MANUFACTURER_ATTRIBUTES:
                if attrs.get(manufacturer_key):
                    manufacturer = str(attrs[manufacturer_key]).strip()
                    break
            matched = match_profile_model(manufacturer, model_text)
            credible = _credible_battery_model_attribute(
                key, model_text, manufacturer, matched is not None
            )
            if matched is not None:
                if not any(
                    hit["profile_id"] == matched.profile_id
                    and hit.get("matched_model") == model_text
                    for hit in profile_hits
                ):
                    profile_hits.append(
                        {
                            "profile_id": matched.profile_id,
                            "manufacturer": matched.manufacturer,
                            "model": matched.model,
                            "matched_model": model_text,
                            "source": "bms_attribute",
                            "entity_id": entity_id,
                        }
                    )
            elif credible and not _model_is_inverter(model_text):
                detected_models.append(model_text)
                if model_text not in unrecognized_models:
                    unrecognized_models.append(model_text)

    unique_profile_ids = sorted({hit["profile_id"] for hit in profile_hits})
    modules, modules_source = _detect_modules(
        device_list,
        entity_list,
        state_map,
        battery_device_ids,
        matched_profile_device_ids,
    )
    inverter_detected = bool(inverter_devices)
    battery_detected = bool(battery_device_ids or profile_hits or detected_models)
    inverter = inverter_devices[0] if inverter_devices else None
    if len(inverter_devices) > 1:
        # Keep the first rich entry but expose all distinct identities.
        inverter = {
            **inverter_devices[0],
            "devices": [
                {"manufacturer": item.get("manufacturer"), "model": item.get("model")}
                for item in inverter_devices
            ],
        }

    recognition: dict[str, Any] = {
        "recognized": False,
        "status": RECOGNITION_UNKNOWN_DEVICE,
        "profile_id": None,
        "manufacturer": None,
        "model": None,
        "source": None,
        "matched_model": None,
        "candidates": [],
        "detected_models": sorted(set(detected_models)),
        "inverter_detected": inverter_detected,
        "inverter": inverter,
        "battery_detected": battery_detected,
        "modules_detected": modules,
        "modules_source": modules_source,
        "ambiguous": False,
        "evidence": profile_hits,
    }

    if len(unique_profile_ids) == 1 and not unique_profile_ids == [] and not (unrecognized_models):
        profile = PROFILES_BY_ID[unique_profile_ids[0]]
        hit = profile_hits[0]
        recognition.update(
            {
                "recognized": True,
                "status": RECOGNITION_RECOGNIZED,
                "profile_id": profile.profile_id,
                "manufacturer": profile.manufacturer,
                "model": profile.model,
                "source": hit.get("source"),
                "matched_model": hit.get("matched_model"),
                "candidates": unique_profile_ids,
            }
        )
    else:
        if unique_profile_ids or unrecognized_models:
            ambiguous = (
                len(unique_profile_ids) > 1
                or (bool(unique_profile_ids) and bool(unrecognized_models))
                or len(set(unrecognized_models)) > 1
            )
            recognition.update(
                {
                    "status": RECOGNITION_UNKNOWN_BATTERY_MODEL,
                    "candidates": unique_profile_ids,
                    "ambiguous": ambiguous,
                }
            )
        elif battery_detected or inverter_detected:
            recognition["status"] = RECOGNITION_UNKNOWN_BATTERY_MODEL
        if recognition["ambiguous"]:
            recognition["status"] = RECOGNITION_AMBIGUOUS
    return recognition


__all__ = [
    "DEYE_SE_F16_C_LV",
    "PROFILES",
    "PROFILES_BY_ID",
    "RECOGNITION_AMBIGUOUS",
    "RECOGNITION_RECOGNIZED",
    "RECOGNITION_UNKNOWN_BATTERY_MODEL",
    "RECOGNITION_UNKNOWN_DEVICE",
    "BatteryProfile",
    "available_profiles",
    "get_profile",
    "match_profile_model",
    "recognize_storage",
]
