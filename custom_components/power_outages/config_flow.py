"""Config and options flow for the Power Outages integration."""

from __future__ import annotations

import logging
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
    DOMAIN,
    NAME,
)
from .manager import normalize_notify_service

_LOGGER = logging.getLogger(__name__)

CONFIG_ENTRY_VERSION = 1
CONFIG_ENTRY_MINOR_VERSION = 1

NOTIFY_RE = re.compile(r"^(?:notify\.)?[a-z0-9_]+$")
ALLOWED_STATES = {"on", "off", "unavailable", "unknown"}


def _is_binary_entity_id(value: str) -> bool:
    return value.startswith("binary_sensor.") and len(value) > len("binary_sensor.")


def _entity_selector() -> selector.EntitySelector:
    return selector.EntitySelector(selector.EntitySelectorConfig(domain=["binary_sensor"]))


def _form_schema(defaults: Mapping[str, Any]) -> vol.Schema:
    backup_default = defaults.get(CONF_BACKUP_ENTITY) or None
    notify_default = defaults.get(CONF_NOTIFY_SERVICE) or None
    return vol.Schema(
        {
            vol.Required(
                CONF_GRID_ENTITY,
                description={"suggested_value": defaults.get(CONF_GRID_ENTITY)},
            ): _entity_selector(),
            vol.Optional(
                CONF_BACKUP_ENTITY,
                description={"suggested_value": backup_default},
            ): _entity_selector(),
            vol.Optional(
                CONF_NOTIFY_SERVICE,
                description={"suggested_value": notify_default},
            ): selector.TextSelector(selector.TextSelectorConfig(type="text")),
        }
    )


def _validate_input(
    hass: Any, user_input: Mapping[str, Any], entry: ConfigEntry | None = None
) -> tuple[dict[str, str], dict[str, str]]:
    """Validate one config/options submission.

    Returns the normalized data and a mapping of form errors.
    """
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
        defaults: dict[str, Any] = {
            CONF_GRID_ENTITY: "",
            CONF_BACKUP_ENTITY: "",
            CONF_NOTIFY_SERVICE: "",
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
            current.update(data)
            if user_input.get(CONF_NOTIFY_SERVICE):
                current[CONF_NOTIFY_SERVICE] = user_input.get(CONF_NOTIFY_SERVICE)
        return self.async_show_form(
            step_id="init",
            data_schema=_form_schema(current),
            errors=errors,
        )
