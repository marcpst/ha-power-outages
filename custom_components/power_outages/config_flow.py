"""Config and options flow for the Power Outages integration.

Only integration-level settings live here: the monitored grid/backup binary
sensors and the optional notification service. Battery runtime settings belong
to each Lovelace card instance and are configured in the card editor.
"""

from __future__ import annotations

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
    CONF_GRID_ENTITY,
    CONF_NOTIFY_SERVICE,
    CONFIG_ENTRY_MINOR_VERSION,
    CONFIG_ENTRY_VERSION,
    DOMAIN,
    NAME,
)
from .manager import normalize_notify_service

NOTIFY_RE = re.compile(r"^(?:notify\.)?[a-z0-9_]+$")
ALLOWED_STATES = {"on", "off", "unavailable", "unknown"}

_RUNTIME_KEYS = (
    "battery_runtime_mode",
    "runtime_entity",
    "load_power_entity",
    "battery_soc_entity",
    "battery_capacity_kwh",
    "battery_min_soc",
    "battery_efficiency",
)


def _is_binary_entity_id(value: str) -> bool:
    return value.startswith("binary_sensor.") and len(value) > len("binary_sensor.")


def _entity_selector() -> selector.EntitySelector:
    return selector.EntitySelector(selector.EntitySelectorConfig(domain=["binary_sensor"]))


def _initial_defaults() -> dict[str, str]:
    return {
        CONF_GRID_ENTITY: "",
        CONF_BACKUP_ENTITY: "",
        CONF_NOTIFY_SERVICE: "",
    }


def _entry_config(entry: ConfigEntry | None) -> dict[str, Any]:
    if entry is None:
        return {}
    return {**entry.data, **entry.options}


def _base_form_schema(defaults: Mapping[str, Any], *, title: str | None = None) -> vol.Schema:
    del title
    return vol.Schema(
        {
            vol.Required(
                CONF_GRID_ENTITY,
                description={"suggested_value": defaults.get(CONF_GRID_ENTITY)},
            ): _entity_selector(),
            vol.Optional(
                CONF_BACKUP_ENTITY,
                description={"suggested_value": defaults.get(CONF_BACKUP_ENTITY)},
            ): _entity_selector(),
            vol.Optional(
                CONF_NOTIFY_SERVICE,
                description={"suggested_value": defaults.get(CONF_NOTIFY_SERVICE)},
            ): selector.TextSelector(selector.TextSelectorConfig(type="text")),
        }
    )


def _validate_base_input(
    hass: Any,
    user_input: Mapping[str, Any],
    entry: ConfigEntry | None = None,
) -> tuple[dict[str, str], dict[str, str]]:
    """Validate grid, backup and notification settings of a config entry."""
    errors: dict[str, str] = {}
    grid = str(user_input.get(CONF_GRID_ENTITY) or "").strip().lower()
    backup = str(user_input.get(CONF_BACKUP_ENTITY) or "").strip().lower()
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
    }
    return data, errors


class PowerOutagesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create a Power Outages monitor from existing binary sensors."""

    VERSION = CONFIG_ENTRY_VERSION
    MINOR_VERSION = CONFIG_ENTRY_MINOR_VERSION

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        defaults = _initial_defaults()
        if user_input is not None:
            candidate = {**defaults, **user_input}
            data, errors = _validate_base_input(self.hass, candidate, None)
            if not errors:
                await self.async_set_unique_id(data[CONF_GRID_ENTITY])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=NAME, data=data)
            defaults.update(user_input)
        return self.async_show_form(
            step_id="user",
            data_schema=_base_form_schema(defaults),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> PowerOutagesOptionsFlow:
        return PowerOutagesOptionsFlow()


class PowerOutagesOptionsFlow(OptionsFlowWithReload):
    """Change monitored integration entities and the notification target.

    Battery runtime settings are intentionally absent: they are configured per
    card instance in the Lovelace card editor. Legacy runtime values kept in
    ``entry.data`` for the pre-2.1.0 runtime sensor are never touched here.
    """

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self.config_entry
        existing = _entry_config(entry)
        defaults = {**_initial_defaults(), **existing}
        errors: dict[str, str] = {}
        if user_input is not None:
            candidate = {**defaults, **user_input}
            data, errors = _validate_base_input(self.hass, candidate, entry)
            if not errors:
                options = {
                    key: value for key, value in entry.options.items() if key not in _RUNTIME_KEYS
                }
                options.update(data)
                return self.async_create_entry(title="", data=options)
            defaults.update(user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=_base_form_schema(defaults, title=entry.title),
            errors=errors,
        )
