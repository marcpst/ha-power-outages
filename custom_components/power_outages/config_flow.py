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
    CONF_BATTERY_SOC_ENTITY,
    CONF_GRID_ENTITY,
    CONF_LOAD_POWER_ENTITY,
    CONF_NOTIFY_SERVICE,
    CONF_RUNTIME_ENTITY,
    CONFIG_ENTRY_MINOR_VERSION,
    CONFIG_ENTRY_VERSION,
    DOMAIN,
    MAX_BATTERY_CAPACITY_KWH,
    NAME,
)
from .manager import normalize_notify_service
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


def _number_selector() -> vol.Any:
    number = selector.NumberSelector(selector.NumberSelectorConfig(mode="box", step="any"))
    return vol.Any(None, "", number)


def _suggested(value: Any) -> dict[str, Any]:
    return {"suggested_value": value} if value not in (None, "") else {}


def _form_schema(defaults: Mapping[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_GRID_ENTITY,
                description={"suggested_value": defaults.get(CONF_GRID_ENTITY)},
            ): _entity_selector(),
            vol.Optional(
                CONF_BACKUP_ENTITY,
                description=_suggested(defaults.get(CONF_BACKUP_ENTITY)),
            ): _entity_selector(),
            vol.Optional(
                CONF_RUNTIME_ENTITY,
                description=_suggested(defaults.get(CONF_RUNTIME_ENTITY)),
            ): _sensor_selector(),
            vol.Optional(
                CONF_LOAD_POWER_ENTITY,
                description=_suggested(defaults.get(CONF_LOAD_POWER_ENTITY)),
            ): _sensor_selector(),
            vol.Optional(
                CONF_BATTERY_SOC_ENTITY,
                description=_suggested(defaults.get(CONF_BATTERY_SOC_ENTITY)),
            ): _sensor_selector(),
            vol.Optional(
                CONF_BATTERY_CAPACITY_KWH,
                description=_suggested(defaults.get(CONF_BATTERY_CAPACITY_KWH)),
            ): _number_selector(),
            vol.Optional(
                CONF_BATTERY_MIN_SOC,
                description=_suggested(defaults.get(CONF_BATTERY_MIN_SOC)),
            ): _number_selector(),
            vol.Optional(
                CONF_BATTERY_EFFICIENCY,
                description=_suggested(defaults.get(CONF_BATTERY_EFFICIENCY)),
            ): _number_selector(),
            vol.Optional(
                CONF_NOTIFY_SERVICE,
                description=_suggested(defaults.get(CONF_NOTIFY_SERVICE)),
            ): selector.TextSelector(selector.TextSelectorConfig(type="text")),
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


def _validate_input(
    hass: Any, user_input: Mapping[str, Any], entry: ConfigEntry | None = None
) -> tuple[dict[str, str], dict[str, str]]:
    """Validate one config/options submission.

    Returns the normalized data and a mapping of form errors.
    """
    errors: dict[str, str] = {}
    grid = str(user_input.get(CONF_GRID_ENTITY) or "").strip().lower()
    backup = str(user_input.get(CONF_BACKUP_ENTITY) or "").strip().lower()
    runtime = str(user_input.get(CONF_RUNTIME_ENTITY) or "").strip().lower()
    load_power = str(user_input.get(CONF_LOAD_POWER_ENTITY) or "").strip().lower()
    battery_soc = str(user_input.get(CONF_BATTERY_SOC_ENTITY) or "").strip().lower()
    notify_raw = str(user_input.get(CONF_NOTIFY_SERVICE) or "").strip()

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

    if runtime:
        _validate_sensor_input(
            hass, CONF_RUNTIME_ENTITY, runtime, errors, valid_units=RUNTIME_UNIT_SECONDS
        )
        if CONF_RUNTIME_ENTITY not in errors:
            runtime_state = hass.states.get(runtime)
            if runtime_state is not None and runtime_state.state not in MISSING_ENTITY_STATES:
                number = parse_state_number(runtime_state.state)
                if number is None or number < 0:
                    errors[CONF_RUNTIME_ENTITY] = "invalid_value"

    if load_power:
        _validate_sensor_input(
            hass, CONF_LOAD_POWER_ENTITY, load_power, errors, valid_units=LOAD_UNIT_WATTS
        )

    if battery_soc:
        _validate_sensor_input(
            hass, CONF_BATTERY_SOC_ENTITY, battery_soc, errors, valid_units=(SOC_UNIT,)
        )

    capacity = _optional_number(user_input, CONF_BATTERY_CAPACITY_KWH, errors, "invalid_capacity")
    if capacity is not None and not (0 < capacity <= MAX_BATTERY_CAPACITY_KWH):
        errors[CONF_BATTERY_CAPACITY_KWH] = "invalid_capacity"

    min_soc = _optional_number(user_input, CONF_BATTERY_MIN_SOC, errors, "invalid_min_soc")
    if min_soc is not None and not (0 <= min_soc <= 100):
        errors[CONF_BATTERY_MIN_SOC] = "invalid_min_soc"

    efficiency = _optional_number(user_input, CONF_BATTERY_EFFICIENCY, errors, "invalid_efficiency")
    if efficiency is not None and not (0 < efficiency <= 100):
        errors[CONF_BATTERY_EFFICIENCY] = "invalid_efficiency"

    notify = ""
    if notify_raw:
        if len(notify_raw) > 64 or not NOTIFY_RE.fullmatch(notify_raw.lower()):
            errors[CONF_NOTIFY_SERVICE] = "invalid_notify_service"
        else:
            notify = normalize_notify_service(notify_raw)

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
        CONF_RUNTIME_ENTITY: runtime or "",
        CONF_LOAD_POWER_ENTITY: load_power or "",
        CONF_BATTERY_SOC_ENTITY: battery_soc or "",
        CONF_BATTERY_CAPACITY_KWH: capacity,
        CONF_BATTERY_MIN_SOC: min_soc,
        CONF_BATTERY_EFFICIENCY: efficiency,
    }
    return data, errors


class PowerOutagesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create a Power Outages monitor from existing binary sensors."""

    VERSION = CONFIG_ENTRY_VERSION
    MINOR_VERSION = CONFIG_ENTRY_MINOR_VERSION

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        defaults: dict[str, Any] = {
            CONF_GRID_ENTITY: "",
            CONF_BACKUP_ENTITY: "",
            CONF_NOTIFY_SERVICE: "",
            CONF_RUNTIME_ENTITY: "",
            CONF_LOAD_POWER_ENTITY: "",
            CONF_BATTERY_SOC_ENTITY: "",
            CONF_BATTERY_CAPACITY_KWH: None,
            CONF_BATTERY_MIN_SOC: None,
            CONF_BATTERY_EFFICIENCY: None,
        }
        if user_input is not None:
            data, errors = _validate_input(self.hass, user_input)
            if not errors:
                await self.async_set_unique_id(data[CONF_GRID_ENTITY])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=NAME, data=data)
            defaults.update(user_input)
        return self.async_show_form(
            step_id="user",
            data_schema=_form_schema(defaults),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> PowerOutagesOptionsFlow:
        return PowerOutagesOptionsFlow()


class PowerOutagesOptionsFlow(OptionsFlowWithReload):
    """Change monitored entities and notification target, then reload."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self.config_entry
        current: dict[str, Any] = {**entry.data, **entry.options}
        errors: dict[str, str] = {}
        if user_input is not None:
            data, errors = _validate_input(self.hass, user_input, entry)
            if not errors:
                return self.async_create_entry(title="", data=data)
            current.update(user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=_form_schema(current),
            errors=errors,
        )
