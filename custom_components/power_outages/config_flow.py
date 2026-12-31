"""Config and options flow for the Power Outages integration."""

from __future__ import annotations

import logging
import math
import re
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_BACKUP_ENTITY,
    CONF_BATTERY_CAPACITY_KWH,
    CONF_BATTERY_EFFICIENCY,
    CONF_BATTERY_MIN_SOC,
    CONF_BATTERY_RUNTIME_MODE,
    CONF_BATTERY_SOC_ENTITY,
    CONF_GRID_ENTITY,
    CONF_LOAD_POWER_ENTITY,
    CONF_NOTIFY_SERVICE,
    CONF_RUNTIME_ENTITY,
    CONFIG_ENTRY_MINOR_VERSION,
    CONFIG_ENTRY_VERSION,
    DEFAULT_BATTERY_RUNTIME_MODE,
    DEFAULT_EFFICIENCY_PERCENT,
    DEFAULT_MIN_SOC_PERCENT,
    DOMAIN,
    MAX_BATTERY_CAPACITY_KWH,
    NAME,
    RUNTIME_MODE_DISABLED,
    RUNTIME_MODE_ESTIMATE,
    RUNTIME_MODE_SENSOR,
    RUNTIME_MODES,
)
from .discovery import suggest_runtime_entities
from .manager import infer_runtime_mode, normalize_notify_service
from .runtime import (
    LOAD_UNIT_WATTS,
    RUNTIME_UNIT_SECONDS,
    SOC_UNIT,
    parse_state_number,
)

_LOGGER = logging.getLogger(__name__)

NOTIFY_RE = re.compile(r"^(?:notify\.)?[a-z0-9_]+$")
ALLOWED_STATES = {"on", "off", "unavailable", "unknown"}
MISSING_ENTITY_STATES = {"unknown", "unavailable"}


def _is_binary_entity_id(value: str) -> bool:
    return value.startswith("binary_sensor.") and len(value) > len("binary_sensor.")


def _is_sensor_entity_id(value: str) -> bool:
    return value.startswith("sensor.") and len(value) > len("sensor.")


def _entity_selector() -> selector.EntitySelector:
    return selector.EntitySelector(selector.EntitySelectorConfig(domain=["binary_sensor"]))


def _sensor_selector() -> selector.EntitySelector:
    return selector.EntitySelector(selector.EntitySelectorConfig(domain=["sensor"]))


def _runtime_mode_selector() -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[RUNTIME_MODE_SENSOR, RUNTIME_MODE_ESTIMATE, RUNTIME_MODE_DISABLED],
            mode=selector.SelectSelectorMode.DROPDOWN,
            translation_key="battery_runtime_mode",
        )
    )


def _number_selector() -> vol.Any:
    number = selector.NumberSelector(selector.NumberSelectorConfig(mode="box", step="any"))
    return vol.Any(None, "", number)


def _suggested(value: Any) -> dict[str, Any]:
    return {"suggested_value": value} if value not in (None, "") else {}


def _flatten_input(raw: Mapping[str, Any] | None) -> dict[str, Any]:
    """Flatten nested section payloads while keeping plain field mappings."""
    if not isinstance(raw, Mapping):
        return {}
    flat: dict[str, Any] = {}
    for key, value in raw.items():
        if isinstance(value, Mapping):
            flat.update(value)
        else:
            flat[key] = value
    return flat


def _initial_defaults() -> dict[str, Any]:
    return {
        CONF_GRID_ENTITY: "",
        CONF_BACKUP_ENTITY: "",
        CONF_NOTIFY_SERVICE: "",
        CONF_BATTERY_RUNTIME_MODE: DEFAULT_BATTERY_RUNTIME_MODE,
        CONF_RUNTIME_ENTITY: "",
        CONF_LOAD_POWER_ENTITY: "",
        CONF_BATTERY_SOC_ENTITY: "",
        CONF_BATTERY_CAPACITY_KWH: None,
        CONF_BATTERY_MIN_SOC: None,
        CONF_BATTERY_EFFICIENCY: None,
    }


def _entry_config(entry: ConfigEntry | None) -> dict[str, Any]:
    if entry is None:
        return {}
    return {**entry.data, **entry.options}


def _base_form_schema(defaults: Mapping[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Optional(
                CONF_BATTERY_RUNTIME_MODE,
                default=defaults.get(CONF_BATTERY_RUNTIME_MODE) or DEFAULT_BATTERY_RUNTIME_MODE,
                description=_suggested(defaults.get(CONF_BATTERY_RUNTIME_MODE)),
            ): _runtime_mode_selector(),
            vol.Required(
                CONF_GRID_ENTITY,
                description={"suggested_value": defaults.get(CONF_GRID_ENTITY)},
            ): _entity_selector(),
            vol.Optional(
                CONF_BACKUP_ENTITY,
                description=_suggested(defaults.get(CONF_BACKUP_ENTITY)),
            ): _entity_selector(),
            vol.Optional(
                CONF_NOTIFY_SERVICE,
                description=_suggested(defaults.get(CONF_NOTIFY_SERVICE)),
            ): selector.TextSelector(selector.TextSelectorConfig(type="text")),
        }
    )


def _sensor_form_schema(defaults: Mapping[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Optional(
                CONF_RUNTIME_ENTITY,
                description=_suggested(defaults.get(CONF_RUNTIME_ENTITY)),
            ): _sensor_selector(),
        }
    )


def _load_form_schema(defaults: Mapping[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Optional(
                CONF_LOAD_POWER_ENTITY,
                description=_suggested(defaults.get(CONF_LOAD_POWER_ENTITY)),
            ): _sensor_selector(),
        }
    )


def _battery_form_schema(defaults: Mapping[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Optional(
                CONF_BATTERY_SOC_ENTITY,
                description=_suggested(defaults.get(CONF_BATTERY_SOC_ENTITY)),
            ): _sensor_selector(),
            vol.Optional(
                CONF_BATTERY_CAPACITY_KWH,
                description=_suggested(defaults.get(CONF_BATTERY_CAPACITY_KWH)),
            ): _number_selector(),
        }
    )


def _calculation_form_schema(defaults: Mapping[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Optional(
                CONF_BATTERY_MIN_SOC,
                description=_suggested(defaults.get(CONF_BATTERY_MIN_SOC)),
            ): _number_selector(),
            vol.Optional(
                CONF_BATTERY_EFFICIENCY,
                description=_suggested(defaults.get(CONF_BATTERY_EFFICIENCY)),
            ): _number_selector(),
        }
    )


def _optional_number(
    user_input: Mapping[str, Any], key: str, errors: dict[str, str], error_key: str
) -> float | None:
    raw = user_input.get(key)
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    if isinstance(raw, bool):
        errors[key] = error_key
        return None
    try:
        number = float(raw)
    except (TypeError, ValueError):
        errors[key] = error_key
        return None
    if not math.isfinite(number):
        errors[key] = error_key
        return None
    return number


def _safe_optional_number(value: Any) -> float | None:
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _validate_sensor_input(
    hass: Any,
    field: str,
    entity_id: str,
    errors: dict[str, str],
    *,
    valid_units: Mapping[str, float] | tuple[str, ...],
) -> None:
    """Validate an optional sensor entity and its unit of measurement."""
    if not _is_sensor_entity_id(entity_id):
        errors[field] = "invalid_entity"
        return
    state = hass.states.get(entity_id)
    if state is None:
        errors[field] = "entity_not_found"
        return
    unit = str(state.attributes.get("unit_of_measurement") or "").strip()
    if unit not in valid_units:
        errors[field] = "invalid_unit"


def _validate_runtime_sensor_value(hass: Any, entity_id: str, errors: dict[str, str]) -> None:
    if CONF_RUNTIME_ENTITY in errors:
        return
    state = hass.states.get(entity_id)
    if state is None or state.state in MISSING_ENTITY_STATES:
        return
    number = parse_state_number(state.state)
    if number is None or number < 0:
        errors[CONF_RUNTIME_ENTITY] = "invalid_value"


def _validate_load_field(hass: Any, values: Mapping[str, Any], errors: dict[str, str]) -> str:
    field = CONF_LOAD_POWER_ENTITY
    entity_id = str(values.get(field) or "").strip().lower()
    if not entity_id:
        errors[field] = "invalid_entity"
        return ""
    _validate_sensor_input(hass, field, entity_id, errors, valid_units=LOAD_UNIT_WATTS)
    return entity_id


def _validate_battery_fields(
    hass: Any, values: Mapping[str, Any], errors: dict[str, str]
) -> tuple[str, float | None]:
    soc_field = CONF_BATTERY_SOC_ENTITY
    soc = str(values.get(soc_field) or "").strip().lower()
    if not soc:
        errors[soc_field] = "invalid_entity"
    else:
        _validate_sensor_input(hass, soc_field, soc, errors, valid_units=(SOC_UNIT,))

    cap_field = CONF_BATTERY_CAPACITY_KWH
    raw_capacity = values.get(cap_field)
    capacity: float | None
    if raw_capacity is None or (isinstance(raw_capacity, str) and not raw_capacity.strip()):
        errors[cap_field] = "invalid_capacity"
        capacity = None
    else:
        capacity = _optional_number(values, cap_field, errors, "invalid_capacity")
        if capacity is not None and not (0 < capacity <= MAX_BATTERY_CAPACITY_KWH):
            errors[cap_field] = "invalid_capacity"
    return soc, capacity


def _validate_calculation_fields(
    values: Mapping[str, Any], errors: dict[str, str]
) -> tuple[float | None, float | None]:
    min_soc = _optional_number(values, CONF_BATTERY_MIN_SOC, errors, "invalid_min_soc")
    if min_soc is not None and not (0 <= min_soc <= 100):
        errors[CONF_BATTERY_MIN_SOC] = "invalid_min_soc"
    efficiency = _optional_number(values, CONF_BATTERY_EFFICIENCY, errors, "invalid_efficiency")
    if efficiency is not None and not (0 < efficiency <= 100):
        errors[CONF_BATTERY_EFFICIENCY] = "invalid_efficiency"
    return min_soc, efficiency


def _validate_input(
    hass: Any,
    user_input: Mapping[str, Any],
    entry: ConfigEntry | None = None,
    *,
    stage: str = "full",
) -> tuple[dict[str, Any], dict[str, str]]:
    """Validate a flow submission.

    ``stage="base"`` validates grid, backup, notification service and runtime
    mode (used by the first form); ``stage="full"`` also validates the active
    runtime mode inputs. Hidden fields from other modes are preserved without
    validation so switching modes never loses previous values.
    """
    errors: dict[str, str] = {}
    values = {**_entry_config(entry), **_flatten_input(user_input)}

    mode_raw = str(values.get(CONF_BATTERY_RUNTIME_MODE) or "").strip().lower()
    if not mode_raw:
        mode_raw = infer_runtime_mode(values)
    mode: str
    if mode_raw in RUNTIME_MODES:
        mode = mode_raw
    else:
        errors[CONF_BATTERY_RUNTIME_MODE] = "invalid_mode"
        mode = DEFAULT_BATTERY_RUNTIME_MODE

    grid = str(values.get(CONF_GRID_ENTITY) or "").strip().lower()
    backup = str(values.get(CONF_BACKUP_ENTITY) or "").strip().lower()
    notify_raw = str(values.get(CONF_NOTIFY_SERVICE) or "").strip()

    if not grid or not _is_binary_entity_id(grid):
        errors[CONF_GRID_ENTITY] = "invalid_entity"
    else:
        grid_state = hass.states.get(grid)
        if grid_state is None:
            errors[CONF_GRID_ENTITY] = "entity_not_found"
        elif grid_state.state not in ALLOWED_STATES:
            errors[CONF_GRID_ENTITY] = "invalid_entity_state"

    if backup:
        if not _is_binary_entity_id(backup):
            errors[CONF_BACKUP_ENTITY] = "invalid_entity"
        elif backup == grid:
            errors[CONF_BACKUP_ENTITY] = "same_entity"
        else:
            backup_state = hass.states.get(backup)
            if backup_state is None:
                errors[CONF_BACKUP_ENTITY] = "entity_not_found"
            elif backup_state.state not in ALLOWED_STATES:
                errors[CONF_BACKUP_ENTITY] = "invalid_entity_state"

    notify = ""
    if notify_raw:
        if len(notify_raw) > 64 or not NOTIFY_RE.fullmatch(notify_raw.lower()):
            errors[CONF_NOTIFY_SERVICE] = "invalid_notify_service"
        else:
            notify = normalize_notify_service(notify_raw)

    runtime = str(values.get(CONF_RUNTIME_ENTITY) or "").strip().lower()
    load_power = str(values.get(CONF_LOAD_POWER_ENTITY) or "").strip().lower()
    battery_soc = str(values.get(CONF_BATTERY_SOC_ENTITY) or "").strip().lower()
    capacity = _safe_optional_number(values.get(CONF_BATTERY_CAPACITY_KWH))
    min_soc = _safe_optional_number(values.get(CONF_BATTERY_MIN_SOC))
    efficiency = _safe_optional_number(values.get(CONF_BATTERY_EFFICIENCY))

    if stage == "full":
        if mode == RUNTIME_MODE_SENSOR:
            if not runtime:
                errors[CONF_RUNTIME_ENTITY] = "invalid_entity"
            else:
                _validate_sensor_input(
                    hass,
                    CONF_RUNTIME_ENTITY,
                    runtime,
                    errors,
                    valid_units=RUNTIME_UNIT_SECONDS,
                )
                _validate_runtime_sensor_value(hass, runtime, errors)
        elif mode == RUNTIME_MODE_ESTIMATE:
            load_power = _validate_load_field(hass, values, errors)
            battery_soc, capacity = _validate_battery_fields(hass, values, errors)
            min_soc, efficiency = _validate_calculation_fields(values, errors)

    if grid and not errors.get(CONF_GRID_ENTITY):
        for other in hass.config_entries.async_entries(DOMAIN):
            if entry is not None and other.entry_id == entry.entry_id:
                continue
            other_config = {**other.data, **other.options}
            other_grid = str(other_config.get(CONF_GRID_ENTITY) or "").strip().lower()
            if other_grid == grid:
                errors[CONF_GRID_ENTITY] = "already_configured"
                break

    data = {
        CONF_GRID_ENTITY: grid,
        CONF_BACKUP_ENTITY: backup or "",
        CONF_NOTIFY_SERVICE: notify,
        CONF_BATTERY_RUNTIME_MODE: mode,
        CONF_RUNTIME_ENTITY: runtime or "",
        CONF_LOAD_POWER_ENTITY: load_power or "",
        CONF_BATTERY_SOC_ENTITY: battery_soc or "",
        CONF_BATTERY_CAPACITY_KWH: capacity,
        CONF_BATTERY_MIN_SOC: min_soc,
        CONF_BATTERY_EFFICIENCY: efficiency,
    }
    return data, errors


def _estimate_defaults(hass: Any, values: Mapping[str, Any]) -> dict[str, Any]:
    """Merge saved values with conservative Deye suggestions and visible defaults."""
    defaults = {**_initial_defaults(), **values}
    suggestions = suggest_runtime_entities(hass.states.async_all("sensor"))
    if not defaults.get(CONF_LOAD_POWER_ENTITY) and suggestions.load_power_entity:
        defaults[CONF_LOAD_POWER_ENTITY] = suggestions.load_power_entity
    if not defaults.get(CONF_BATTERY_SOC_ENTITY) and suggestions.battery_soc_entity:
        defaults[CONF_BATTERY_SOC_ENTITY] = suggestions.battery_soc_entity
    if defaults.get(CONF_BATTERY_CAPACITY_KWH) in (None, ""):
        defaults[CONF_BATTERY_CAPACITY_KWH] = None
    if defaults.get(CONF_BATTERY_MIN_SOC) in (None, ""):
        defaults[CONF_BATTERY_MIN_SOC] = DEFAULT_MIN_SOC_PERCENT
    if defaults.get(CONF_BATTERY_EFFICIENCY) in (None, ""):
        defaults[CONF_BATTERY_EFFICIENCY] = DEFAULT_EFFICIENCY_PERCENT
    return defaults


class PowerOutagesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create a Power Outages monitor from existing binary sensors."""

    VERSION = CONFIG_ENTRY_VERSION
    MINOR_VERSION = CONFIG_ENTRY_MINOR_VERSION

    def __init__(self) -> None:
        super().__init__()
        self._pending: dict[str, Any] = {}

    async def _async_create_from_data(self, data: dict[str, Any]) -> ConfigFlowResult:
        await self.async_set_unique_id(data[CONF_GRID_ENTITY])
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=NAME, data=data)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        defaults = _initial_defaults()
        if user_input is not None:
            flat = _flatten_input(user_input)
            flat.setdefault(CONF_BACKUP_ENTITY, "")
            flat.setdefault(CONF_NOTIFY_SERVICE, "")
            defaults_mode = defaults.get(CONF_BATTERY_RUNTIME_MODE)
            flat.setdefault(
                CONF_BATTERY_RUNTIME_MODE,
                defaults_mode or DEFAULT_BATTERY_RUNTIME_MODE,
            )
            data, errors = _validate_input(self.hass, {**defaults, **flat}, None, stage="base")
            if not errors:
                self._pending = dict(data)
                mode = data[CONF_BATTERY_RUNTIME_MODE]
                if mode == RUNTIME_MODE_DISABLED:
                    return await self._async_create_from_data(data)
                if mode == RUNTIME_MODE_SENSOR:
                    return await self.async_step_runtime_sensor()
                return await self.async_step_runtime_load()
            defaults.update(flat)
        return self.async_show_form(
            step_id="user",
            data_schema=_base_form_schema(defaults),
            errors=errors,
        )

    async def async_step_runtime_sensor(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        defaults = {**_initial_defaults(), **self._pending}
        if user_input is not None:
            flat = _flatten_input(user_input)
            candidate = {**defaults, **flat}
            data, errors = _validate_input(self.hass, candidate, None, stage="full")
            if not errors:
                return await self._async_create_from_data(data)
            defaults.update(flat)
        return self.async_show_form(
            step_id="runtime_sensor",
            data_schema=_sensor_form_schema(defaults),
            errors=errors,
        )

    async def async_step_runtime_load(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        defaults = _estimate_defaults(self.hass, self._pending)
        if user_input is not None:
            flat = _flatten_input(user_input)
            candidate = {**defaults, **flat}
            errors: dict[str, str] = {}
            load_power = _validate_load_field(self.hass, candidate, errors)
            if not errors:
                self._pending[CONF_LOAD_POWER_ENTITY] = load_power
                return await self.async_step_runtime_battery()
            defaults.update(flat)
        return self.async_show_form(
            step_id="runtime_load",
            data_schema=_load_form_schema(defaults),
            errors=errors,
        )

    async def async_step_runtime_battery(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        defaults = _estimate_defaults(self.hass, self._pending)
        if user_input is not None:
            flat = _flatten_input(user_input)
            candidate = {**defaults, **flat}
            errors: dict[str, str] = {}
            soc, capacity = _validate_battery_fields(self.hass, candidate, errors)
            if not errors:
                self._pending[CONF_BATTERY_SOC_ENTITY] = soc
                self._pending[CONF_BATTERY_CAPACITY_KWH] = capacity
                return await self.async_step_runtime_calculation()
            defaults.update(flat)
        return self.async_show_form(
            step_id="runtime_battery",
            data_schema=_battery_form_schema(defaults),
            errors=errors,
        )

    async def async_step_runtime_calculation(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        defaults = _estimate_defaults(self.hass, self._pending)
        if user_input is not None:
            flat = _flatten_input(user_input)
            candidate = {**defaults, **flat}
            errors = {}
            min_soc, efficiency = _validate_calculation_fields(candidate, errors)
            if not errors:
                self._pending[CONF_BATTERY_MIN_SOC] = min_soc
                self._pending[CONF_BATTERY_EFFICIENCY] = efficiency
                data, errors = _validate_input(
                    self.hass, {**defaults, **candidate}, None, stage="full"
                )
                if not errors:
                    return await self._async_create_from_data(data)
            defaults.update(flat)
        return self.async_show_form(
            step_id="runtime_calculation",
            data_schema=_calculation_form_schema(defaults),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> PowerOutagesOptionsFlow:
        return PowerOutagesOptionsFlow()


class PowerOutagesOptionsFlow(OptionsFlowWithReload):
    """Change monitored entities, battery runtime mode and notification target."""

    def __init__(self) -> None:
        super().__init__()
        self._pending: dict[str, Any] = {}

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self.config_entry
        existing = _entry_config(entry)
        defaults = {**_initial_defaults(), **existing}
        if not existing.get(CONF_BATTERY_RUNTIME_MODE):
            defaults[CONF_BATTERY_RUNTIME_MODE] = infer_runtime_mode(existing)
        errors: dict[str, str] = {}
        if user_input is not None:
            flat = _flatten_input(user_input)
            flat.setdefault(CONF_BACKUP_ENTITY, "")
            flat.setdefault(CONF_NOTIFY_SERVICE, "")
            flat.setdefault(
                CONF_BATTERY_RUNTIME_MODE,
                defaults.get(CONF_BATTERY_RUNTIME_MODE) or DEFAULT_BATTERY_RUNTIME_MODE,
            )
            candidate = {**defaults, **flat}
            data, errors = _validate_input(self.hass, candidate, entry, stage="base")
            if not errors:
                self._pending = dict(data)
                mode = data[CONF_BATTERY_RUNTIME_MODE]
                if mode == RUNTIME_MODE_DISABLED:
                    return self.async_create_entry(title="", data=data)
                if mode == RUNTIME_MODE_SENSOR:
                    return await self.async_step_runtime_sensor()
                return await self.async_step_runtime_load()
            defaults.update(flat)
        return self.async_show_form(
            step_id="init",
            data_schema=_base_form_schema(defaults),
            errors=errors,
        )

    async def _async_save(self, data: dict[str, Any]) -> ConfigFlowResult:
        return self.async_create_entry(title="", data=data)

    async def async_step_runtime_sensor(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self.config_entry
        errors: dict[str, str] = {}
        defaults = {**_initial_defaults(), **_entry_config(entry), **self._pending}
        if user_input is not None:
            flat = _flatten_input(user_input)
            candidate = {**defaults, **flat}
            data, errors = _validate_input(self.hass, candidate, entry, stage="full")
            if not errors:
                return await self._async_save(data)
            defaults.update(flat)
        return self.async_show_form(
            step_id="runtime_sensor",
            data_schema=_sensor_form_schema(defaults),
            errors=errors,
        )

    async def async_step_runtime_load(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        base = {**_entry_config(self.config_entry), **self._pending}
        defaults = _estimate_defaults(self.hass, base)
        if user_input is not None:
            flat = _flatten_input(user_input)
            candidate = {**defaults, **flat}
            errors = {}
            load_power = _validate_load_field(self.hass, candidate, errors)
            if not errors:
                self._pending[CONF_LOAD_POWER_ENTITY] = load_power
                return await self.async_step_runtime_battery()
            defaults.update(flat)
        return self.async_show_form(
            step_id="runtime_load",
            data_schema=_load_form_schema(defaults),
            errors=errors,
        )

    async def async_step_runtime_battery(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        base = {**_entry_config(self.config_entry), **self._pending}
        defaults = _estimate_defaults(self.hass, base)
        if user_input is not None:
            flat = _flatten_input(user_input)
            candidate = {**defaults, **flat}
            errors = {}
            soc, capacity = _validate_battery_fields(self.hass, candidate, errors)
            if not errors:
                self._pending[CONF_BATTERY_SOC_ENTITY] = soc
                self._pending[CONF_BATTERY_CAPACITY_KWH] = capacity
                return await self.async_step_runtime_calculation()
            defaults.update(flat)
        return self.async_show_form(
            step_id="runtime_battery",
            data_schema=_battery_form_schema(defaults),
            errors=errors,
        )

    async def async_step_runtime_calculation(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self.config_entry
        errors: dict[str, str] = {}
        base = {**_entry_config(entry), **self._pending}
        defaults = _estimate_defaults(self.hass, base)
        if user_input is not None:
            flat = _flatten_input(user_input)
            candidate = {**defaults, **flat}
            errors = {}
            min_soc, efficiency = _validate_calculation_fields(candidate, errors)
            if not errors:
                self._pending[CONF_BATTERY_MIN_SOC] = min_soc
                self._pending[CONF_BATTERY_EFFICIENCY] = efficiency
                data, errors = _validate_input(
                    self.hass, {**base, **candidate}, entry, stage="full"
                )
                if not errors:
                    return await self._async_save(data)
            defaults.update(flat)
        return self.async_show_form(
            step_id="runtime_calculation",
            data_schema=_calculation_form_schema(defaults),
            errors=errors,
        )
