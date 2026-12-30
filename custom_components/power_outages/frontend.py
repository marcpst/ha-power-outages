"""Serves and registers the bundled Power Outages Lovelace card."""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.start import async_at_started

from .const import DOMAIN, VERSION

_LOGGER = logging.getLogger(__name__)

FRONTEND_DIR = Path(__file__).parent / "frontend"
CARD_FILE = "power-outages-card.js"
CARD_URL_BASE = f"/{DOMAIN}/frontend"
CARD_URL = f"{CARD_URL_BASE}/{CARD_FILE}?v={VERSION}"


async def async_register_frontend(hass: HomeAssistant) -> bool:
    """Register static path and extra JS module when HTTP/frontend is ready."""
    data = hass.data.setdefault(DOMAIN, {})
    if data.get("frontend_registered"):
        return True
    if "frontend" not in hass.config.components or getattr(hass, "http", None) is None:
        return False
    from homeassistant.components.frontend import (
        DATA_EXTRA_MODULE_URL,
        add_extra_js_url,
    )
    from homeassistant.components.http import StaticPathConfig

    if DATA_EXTRA_MODULE_URL not in hass.data:
        return False
    if not (FRONTEND_DIR / CARD_FILE).is_file():
        _LOGGER.warning("Bundled Power Outages card file is missing")
        return False
    try:
        await hass.http.async_register_static_paths(
            [StaticPathConfig(CARD_URL_BASE, str(FRONTEND_DIR), False)]
        )
    except Exception:  # noqa: BLE001 - duplicate path on reload is harmless
        _LOGGER.debug("Static path for Power Outages card already registered")
    add_extra_js_url(hass, CARD_URL)
    data["frontend_registered"] = True
    return True


@callback
def async_schedule_frontend_registration(hass: HomeAssistant) -> None:
    """Try immediately and once more when Home Assistant has started."""
    data = hass.data.setdefault(DOMAIN, {})
    if data.get("frontend_registered"):
        return

    async def _attempt(_hass: HomeAssistant) -> None:
        if not await async_register_frontend(hass):
            _LOGGER.debug("Frontend is not available; Power Outages card module was not registered")

    if hass.is_running:
        hass.async_create_task(async_register_frontend(hass))
        return
    if not data.get("frontend_started_hook"):
        data["frontend_started_hook"] = True
        async_at_started(hass, lambda _hass: hass.async_create_task(_attempt(hass)))
