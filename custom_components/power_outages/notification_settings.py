"""Validated configurable notifications for Power Outages.

This module contains pure helpers only. Persistence, SOC crossing state and notify
service calls are owned by :class:`OutageManager`.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from typing import Any

NOTIFICATION_PRIORITIES = ("low", "normal", "high", "critical")
DEFAULT_PRIORITY = "normal"
MAX_SOC_THRESHOLDS = 200
MAX_TITLE_LENGTH = 200
MAX_MESSAGE_LENGTH = 2000
MAX_NAME_LENGTH = 100
MAX_ICON_LENGTH = 100

THRESHOLD_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,80}$")
PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")
TEMPLATE_VARIABLES = (
    "soc",
    "threshold",
    "duration",
    "load",
    "runtime",
    "capacity",
    "name",
)

DEFAULT_SETTINGS: dict[str, dict[str, Any]] = {
    "en": {
        "outage": {
            "enabled": True,
            "title": "Power outage",
            "message": "Mains power loss detected. The home is running from energy storage.",
            "icon": "mdi:power-plug-off",
            "priority": "critical",
        },
        "restore": {
            "enabled": True,
            "title": "Power restored",
            "message": "Mains power has been restored.",
            "icon": "mdi:power-plug",
            "priority": "normal",
        },
        "soc_threshold": {
            "name": "",
            "title": "Low battery",
            "message": (
                "Battery level is {soc}% during a power outage. Estimated time left: {runtime}."
            ),
            "icon": "mdi:battery-alert",
            "priority": "high",
        },
    },
    "pl": {
        "outage": {
            "enabled": True,
            "title": "Awaria zasilania",
            "message": "Wykryto brak zasilania z sieci. Dom korzysta z magazynu energii.",
            "icon": "mdi:power-plug-off",
            "priority": "critical",
        },
        "restore": {
            "enabled": True,
            "title": "Powrót zasilania",
            "message": "Zasilanie z sieci zostało przywrócone.",
            "icon": "mdi:power-plug",
            "priority": "normal",
        },
        "soc_threshold": {
            "name": "",
            "title": "Niski poziom baterii",
            "message": (
                "Poziom baterii wynosi {soc}% podczas awarii zasilania. "
                "Szacowany pozostały czas: {runtime}."
            ),
            "icon": "mdi:battery-alert",
            "priority": "high",
        },
    },
}


def default_notification_settings(language: str = "en") -> dict[str, Any]:
    """Return independent default configuration dictionaries."""
    lang = "pl" if language == "pl" else "en"
    source = DEFAULT_SETTINGS[lang]
    return {
        "outage": dict(source["outage"]),
        "restore": dict(source["restore"]),
        "soc_threshold": dict(source["soc_threshold"]),
        "soc_thresholds": [],
    }


def _text(value: Any, field: str, *, max_length: int, required: bool = False) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ValueError(f"{field} must be text")
    text = value.strip() if field != "message" else value.strip()
    if required and not text:
        raise ValueError(f"{field} is required")
    if len(text) > max_length:
        raise ValueError(f"{field} is too long")
    return text


def _bool(value: Any, field: str, default: bool) -> bool:
    if value is None:
        return default
    if not isinstance(value, bool):
        raise ValueError(f"{field} must be true or false")
    return value


def _priority(value: Any, field: str, default: str) -> str:
    if value is None or value == "":
        return default
    if not isinstance(value, str):
        raise ValueError(f"{field} has an invalid priority")
    text = value.strip().lower()
    if text not in NOTIFICATION_PRIORITIES:
        raise ValueError(f"{field} has an invalid priority")
    return text


def _normalize_message_config(raw: Any, defaults: Mapping[str, Any], prefix: str) -> dict[str, Any]:
    if raw is None:
        raw = {}
    if not isinstance(raw, Mapping):
        raise ValueError(f"{prefix} must be an object")
    enabled = _bool(raw.get("enabled"), f"{prefix}.enabled", bool(defaults["enabled"]))
    title = _text(
        raw.get("title", defaults["title"]),
        f"{prefix}.title",
        max_length=MAX_TITLE_LENGTH,
        required=enabled,
    )
    message = _text(
        raw.get("message", defaults["message"]),
        f"{prefix}.message",
        max_length=MAX_MESSAGE_LENGTH,
        required=enabled,
    )
    icon = _text(
        raw.get("icon", defaults["icon"]),
        f"{prefix}.icon",
        max_length=MAX_ICON_LENGTH,
    )
    priority = _priority(raw.get("priority"), f"{prefix}.priority", str(defaults["priority"]))
    return {
        "enabled": enabled,
        "title": title,
        "message": message,
        "icon": icon,
        "priority": priority,
    }


def _number(value: Any, field: str) -> float:
    if isinstance(value, bool) or value is None:
        raise ValueError(f"{field} must be a number")
    if isinstance(value, int | float):
        number = float(value)
    elif isinstance(value, str):
        try:
            number = float(value.strip())
        except ValueError as err:
            raise ValueError(f"{field} must be a number") from err
    else:
        raise ValueError(f"{field} must be a number")
    if not math.isfinite(number):
        raise ValueError(f"{field} must be a number")
    return number


def normalize_notification_settings(raw: Any, language: str = "en") -> dict[str, Any]:
    """Validate and normalize configurable notification settings."""
    if not isinstance(raw, Mapping):
        raise ValueError("notifications must be an object")
    defaults = default_notification_settings(language)
    outage = _normalize_message_config(raw.get("outage"), defaults["outage"], "outage")
    restore = _normalize_message_config(raw.get("restore"), defaults["restore"], "restore")

    raw_thresholds = raw.get("soc_thresholds", [])
    if raw_thresholds is None:
        raw_thresholds = []
    if not isinstance(raw_thresholds, list):
        raise ValueError("soc_thresholds must be a list")
    if len(raw_thresholds) > MAX_SOC_THRESHOLDS:
        raise ValueError("too many SOC thresholds")

    threshold_defaults = defaults["soc_threshold"]
    thresholds: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_levels: dict[float, str] = {}
    for index, item in enumerate(raw_thresholds):
        prefix = f"soc_thresholds[{index}]"
        if not isinstance(item, Mapping):
            raise ValueError(f"{prefix} must be an object")
        raw_id = item.get("id")
        if not isinstance(raw_id, str) or not THRESHOLD_ID_RE.fullmatch(raw_id):
            raise ValueError(f"{prefix}.id is invalid")
        if raw_id in seen_ids:
            raise ValueError(f"duplicate notification id: {raw_id}")
        seen_ids.add(raw_id)

        soc = _number(item.get("soc"), f"{prefix}.soc")
        if soc < 0 or soc > 100:
            raise ValueError(f"{prefix}.soc must be between 0 and 100")
        level_key = round(soc, 6)
        if level_key in seen_levels:
            raise ValueError(f"duplicate SOC threshold: {soc:g}")
        seen_levels[level_key] = raw_id
        enabled = _bool(item.get("enabled"), f"{prefix}.enabled", True)
        name = _text(
            item.get("name", ""),
            f"{prefix}.name",
            max_length=MAX_NAME_LENGTH,
        )
        title = _text(
            item.get("title", threshold_defaults["title"]),
            f"{prefix}.title",
            max_length=MAX_TITLE_LENGTH,
            required=enabled,
        )
        message = _text(
            item.get("message", threshold_defaults["message"]),
            f"{prefix}.message",
            max_length=MAX_MESSAGE_LENGTH,
            required=enabled,
        )
        icon = _text(
            item.get("icon", threshold_defaults["icon"]),
            f"{prefix}.icon",
            max_length=MAX_ICON_LENGTH,
        )
        priority = _priority(
            item.get("priority"),
            f"{prefix}.priority",
            str(threshold_defaults["priority"]),
        )
        normalized_soc: int | float = int(soc) if soc.is_integer() else soc
        thresholds.append(
            {
                "id": raw_id,
                "name": name,
                "soc": normalized_soc,
                "title": title,
                "message": message,
                "icon": icon,
                "priority": priority,
                "enabled": enabled,
            }
        )
    thresholds.sort(key=lambda entry: (-float(entry["soc"]), str(entry["id"])))
    return {"outage": outage, "restore": restore, "soc_thresholds": thresholds}


def normalize_runtime_settings(raw: Any) -> dict[str, Any]:
    """Keep only supported schema 3 runtime fields from editor/backend sync.

    This is a persistence sanitizer, not calculation validation. Unsupported old
    profile/module/efficiency/manual-SOC keys are intentionally discarded.
    """
    if not isinstance(raw, Mapping):
        return {}
    allowed_strings = (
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
    allowed_numbers = ("capacity_value", "min_soc", "max_soc")
    normalized: dict[str, Any] = {}
    for key in allowed_strings:
        value = raw.get(key)
        if isinstance(value, str) and value.strip():
            normalized[key] = value.strip()
    for key in allowed_numbers:
        value = raw.get(key)
        if value is None or isinstance(value, bool):
            continue
        if isinstance(value, int | float):
            number = float(value)
        elif isinstance(value, str) and value.strip():
            try:
                number = float(value.strip())
            except ValueError:
                continue
        else:
            continue
        if math.isfinite(number):
            normalized[key] = int(number) if number.is_integer() else number
    return normalized


def normalized_cycle_state(raw: Any) -> dict[str, Any]:
    """Normalize persisted SOC threshold cycle state."""
    if not isinstance(raw, Mapping):
        return {"cycle_id": None, "handled_ids": [], "last_soc": None}
    raw_cycle = raw.get("cycle_id")
    cycle_id = raw_cycle if isinstance(raw_cycle, str) and raw_cycle.strip() else None
    raw_handled = raw.get("handled_ids")
    handled: list[str] = []
    if isinstance(raw_handled, list):
        for item in raw_handled:
            if isinstance(item, str) and item and item not in handled:
                handled.append(item)
    raw_soc = raw.get("last_soc")
    last_soc: float | None = None
    if not isinstance(raw_soc, bool) and isinstance(raw_soc, int | float):
        number = float(raw_soc)
        if math.isfinite(number) and 0 <= number <= 100:
            last_soc = number
    return {"cycle_id": cycle_id, "handled_ids": handled, "last_soc": last_soc}


def render_template_text(template: str, variables: Mapping[str, Any]) -> str:
    """Replace known ``{name}`` placeholders and leave unknown ones untouched."""

    def _replace(match: re.Match[str]) -> str:
        key = match.group(1)
        if key in variables and variables[key] is not None:
            return str(variables[key])
        return match.group(0)

    return PLACEHOLDER_RE.sub(_replace, template)


def build_configured_payload(
    config: Mapping[str, Any],
    variables: Mapping[str, Any],
    notify_service: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return the full payload with optional metadata and a minimal fallback."""
    title = render_template_text(str(config.get("title") or ""), variables)
    message = render_template_text(str(config.get("message") or ""), variables)
    minimal: dict[str, Any] = {"title": title, "message": message}
    data: dict[str, Any] = {}
    icon = str(config.get("icon") or "").strip()
    if icon:
        data["icon"] = icon
    priority = str(config.get("priority") or "").strip().lower()
    if priority:
        data["priority"] = priority
    if priority == "critical" and notify_service.startswith("mobile_app_"):
        data["push"] = {"interruption-level": "critical"}
    if not data:
        return dict(minimal), minimal
    full = dict(minimal)
    full["data"] = data
    return full, minimal
