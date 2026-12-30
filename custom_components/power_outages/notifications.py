"""Localized push-notification catalogs for Power Outages.

Home Assistant Core 2026.12 exposes the configured instance language through
``hass.config.language``. Per-user interface language is a frontend preference
and is not persisted in the auth user model or the mobile_app registration, so
the integration does not guess it from the operating system or browser.

The notification language therefore uses the documented, narrow rule:

* exact ``pl`` -> Polish catalog;
* any other value or a missing value -> English catalog.
"""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.translation import async_get_translations

from .const import DOMAIN, NOTIFICATION_FIELDS, NOTIFICATION_KINDS

POLISH_LANGUAGE = "pl"
DEFAULT_LANGUAGE = "en"
SUPPORTED_LANGUAGES = (POLISH_LANGUAGE, DEFAULT_LANGUAGE)


def resolve_notification_language(language: Any) -> str:
    """Return the notification catalog language for a Home Assistant language value.

    Only the exact value ``pl`` selects Polish. Every other value, including
    regional tags, missing values and unsupported languages, uses English.
    """
    return POLISH_LANGUAGE if language == POLISH_LANGUAGE else DEFAULT_LANGUAGE


async def async_get_notification_catalog(
    hass: HomeAssistant, language: Any
) -> dict[str, dict[str, str]]:
    """Load notification templates from the integration's translation files."""
    resolved = resolve_notification_language(language)
    resources = await async_get_translations(hass, resolved, "notifications", integrations=[DOMAIN])
    catalog = _catalog_from_resources(resources)
    if resolved != DEFAULT_LANGUAGE and _missing_keys(catalog):
        fallback_resources = await async_get_translations(
            hass, DEFAULT_LANGUAGE, "notifications", integrations=[DOMAIN]
        )
        fallback = _catalog_from_resources(fallback_resources)
        for kind, fields in fallback.items():
            current = catalog.setdefault(kind, {})
            for field, value in fields.items():
                current.setdefault(field, value)
    return catalog


def build_notification_payload(
    catalog: dict[str, dict[str, str]], kind: str, values: dict[str, Any]
) -> dict[str, Any] | None:
    """Render one localized notification payload, or None when it is unavailable."""
    template = catalog.get(kind)
    if not template:
        return None
    title = template.get("title")
    message = template.get("message")
    if not isinstance(title, str) or not isinstance(message, str):
        return None
    try:
        return {"title": title, "message": message.format(**values)}
    except (KeyError, IndexError, ValueError):
        return None


def _catalog_from_resources(resources: dict[str, Any]) -> dict[str, dict[str, str]]:
    prefix = f"component.{DOMAIN}.notifications."
    catalog: dict[str, dict[str, str]] = {}
    for kind in NOTIFICATION_KINDS:
        entry: dict[str, str] = {}
        for field in NOTIFICATION_FIELDS:
            value = resources.get(f"{prefix}{kind}.{field}")
            if isinstance(value, str):
                entry[field] = value
        if entry:
            catalog[kind] = entry
    return catalog


def _missing_keys(catalog: dict[str, dict[str, str]]) -> set[tuple[str, str]]:
    return {
        (kind, field)
        for kind in NOTIFICATION_KINDS
        for field in NOTIFICATION_FIELDS
        if field not in catalog.get(kind, {})
    }
