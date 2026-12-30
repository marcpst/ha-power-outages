"""Services exposed by the Power Outages integration."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .const import (
    ATTR_END,
    ATTR_ENTRY_ID,
    ATTR_EVENTS,
    ATTR_NOTE,
    ATTR_PATH,
    ATTR_SOURCE,
    ATTR_START,
    DOMAIN,
    END_SOURCES,
    SERVICE_END_OUTAGE,
    SERVICE_EXPORT_EVENTS,
    SERVICE_IMPORT_EVENTS,
    SERVICE_START_OUTAGE,
    START_SOURCES,
)
from .manager import OutageManager
from .stats import events_to_csv, parse_ts

_LOGGER = logging.getLogger(__name__)

MAX_IMPORT_BYTES = 10 * 1024 * 1024

TIMESTAMP_FIELD = vol.Any(str, int, float, cv.datetime)


def _with_entry(schema: dict[Any, Any]) -> vol.Schema:
    return vol.Schema({vol.Optional(ATTR_ENTRY_ID): cv.string, **schema})


START_SCHEMA = _with_entry(
    {
        vol.Optional(ATTR_START): TIMESTAMP_FIELD,
        vol.Optional(ATTR_SOURCE, default="manual"): vol.In(START_SOURCES),
        vol.Optional(ATTR_NOTE, default=""): cv.string,
    }
)

END_SCHEMA = _with_entry(
    {
        vol.Optional(ATTR_END): TIMESTAMP_FIELD,
        vol.Optional(ATTR_SOURCE, default="manual"): vol.In(END_SOURCES),
        vol.Optional(ATTR_NOTE): cv.string,
    }
)

IMPORT_SCHEMA = _with_entry(
    {
        vol.Optional(ATTR_EVENTS): vol.All(cv.ensure_list, [dict]),
        vol.Optional(ATTR_PATH): cv.string,
    }
)

EXPORT_SCHEMA = _with_entry(
    {
        vol.Optional("format", default="json"): vol.In(["json", "csv"]),
    }
)


def _manager_for(hass: HomeAssistant, entry_id: str | None) -> OutageManager:
    entries: dict[str, OutageManager] = (
        hass.data.get(DOMAIN, {}).get("entries", {}) if hass.data.get(DOMAIN) else {}
    )
    if entry_id:
        manager = entries.get(entry_id)
        if manager is None:
            raise ServiceValidationError(f"No loaded Power Outages entry with id {entry_id}")
        return manager
    if not entries:
        raise ServiceValidationError("No Power Outages config entry is loaded")
    if len(entries) > 1:
        raise ServiceValidationError("Multiple Power Outages entries are loaded; pass entry_id")
    return next(iter(entries.values()))


def _parse_timestamp(hass: HomeAssistant, manager: OutageManager, value: Any) -> datetime:
    if value is None:
        return manager._now()  # noqa: SLF001 - same package helper
    try:
        return parse_ts(value, manager.tz, manager._now())  # noqa: SLF001
    except (TypeError, ValueError, OverflowError) as err:
        raise ServiceValidationError(f"Invalid timestamp: {err}") from err


def _configured_path(hass: HomeAssistant, raw_path: str) -> Path:
    config_dir = Path(hass.config.config_dir).resolve()
    candidate = Path(raw_path).expanduser()
    if not candidate.is_absolute():
        candidate = config_dir / candidate
    resolved = candidate.resolve()
    if resolved != config_dir and config_dir not in resolved.parents:
        raise ServiceValidationError(
            "The import path must be located inside the Home Assistant configuration directory"
        )
    return resolved


def _read_events_file(path: Path) -> Any:
    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path.name}")
    if path.stat().st_size > MAX_IMPORT_BYTES:
        raise ValueError("Import file is too large")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def async_register_services(hass: HomeAssistant) -> None:
    """Register domain services once."""
    if hass.services.has_service(DOMAIN, SERVICE_START_OUTAGE):
        return

    async def _start_outage(call: ServiceCall) -> ServiceResponse:
        manager = _manager_for(hass, call.data.get(ATTR_ENTRY_ID))
        started = _parse_timestamp(hass, manager, call.data.get(ATTR_START))
        return await manager.async_manual_start(
            started,
            call.data.get(ATTR_SOURCE, "manual"),
            call.data.get(ATTR_NOTE, ""),
        )

    async def _end_outage(call: ServiceCall) -> ServiceResponse:
        manager = _manager_for(hass, call.data.get(ATTR_ENTRY_ID))
        ended = _parse_timestamp(hass, manager, call.data.get(ATTR_END))
        return await manager.async_manual_end(
            ended,
            call.data.get(ATTR_SOURCE, "manual"),
            call.data.get(ATTR_NOTE),
        )

    async def _import_events(call: ServiceCall) -> ServiceResponse:
        manager = _manager_for(hass, call.data.get(ATTR_ENTRY_ID))
        events = call.data.get(ATTR_EVENTS)
        raw_path = call.data.get(ATTR_PATH)
        if events is None and not raw_path:
            raise ServiceValidationError("Provide either 'events' or 'path'")
        if events is not None and raw_path:
            raise ServiceValidationError("Provide only one of 'events' or 'path'")
        if raw_path:
            resolved = _configured_path(hass, raw_path)
            try:
                payload = await hass.async_add_executor_job(_read_events_file, resolved)
            except (OSError, ValueError, json.JSONDecodeError) as err:
                raise HomeAssistantError(f"Unable to read import file: {err}") from err
            if isinstance(payload, dict):
                records = payload.get("events")
            else:
                records = payload
            if not isinstance(records, list):
                raise HomeAssistantError(
                    "Import file must contain a JSON list of events "
                    "or an object with an 'events' list"
                )
            events = records
        assert events is not None
        return await manager.async_import_events(list(events))

    async def _export_events(call: ServiceCall) -> ServiceResponse:
        manager = _manager_for(hass, call.data.get(ATTR_ENTRY_ID))
        fmt = call.data.get("format", "json")
        events = [dict(event) for event in manager._valid_events()]  # noqa: SLF001
        if fmt == "csv":
            content = events_to_csv(events, manager._now(), manager.tz)  # noqa: SLF001
        else:
            content = json.dumps(events, ensure_ascii=False, indent=2)
        return {
            "format": fmt,
            "content": content,
            "count": len(events),
        }

    hass.services.async_register(
        DOMAIN,
        SERVICE_START_OUTAGE,
        _start_outage,
        schema=START_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_END_OUTAGE,
        _end_outage,
        schema=END_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_IMPORT_EVENTS,
        _import_events,
        schema=IMPORT_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_EXPORT_EVENTS,
        _export_events,
        schema=EXPORT_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )


def entry_from_manager(manager: OutageManager) -> ConfigEntry:
    return manager.entry
