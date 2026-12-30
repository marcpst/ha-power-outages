"""Frontend static path and card module registration tests."""

from __future__ import annotations

from homeassistant.core import HomeAssistant

from custom_components.power_outages import frontend
from custom_components.power_outages.const import VERSION


async def test_frontend_registration_waits_for_frontend(hass: HomeAssistant) -> None:
    assert await frontend.async_register_frontend(hass) is False


async def test_frontend_registration_serves_versioned_card_module(
    hass: HomeAssistant,
) -> None:
    from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL

    hass.config.components.add("frontend")
    registered: list[list[tuple[str, str, bool]]] = []

    class FakeHTTP:
        async def async_register_static_paths(self, configs):
            registered.append([(item.url_path, item.path, item.cache_headers) for item in configs])

    hass.http = FakeHTTP()
    hass.data[DATA_EXTRA_MODULE_URL] = set()

    assert await frontend.async_register_frontend(hass) is True
    assert frontend.CARD_URL == f"/power_outages/frontend/power-outages-card.js?v={VERSION}"
    assert registered == [[("/power_outages/frontend", str(frontend.FRONTEND_DIR), False)]]
    assert hass.data[DATA_EXTRA_MODULE_URL] == {frontend.CARD_URL}
    card_file = frontend.FRONTEND_DIR / frontend.CARD_FILE
    assert card_file.is_file()
    content = card_file.read_text(encoding="utf-8")
    assert "customElements.define(CARD_TYPE, PowerOutagesCard)" in content
    assert "__PO_STYLES__" not in content

    # A second entry or reload does not register duplicate paths or URLs.
    assert await frontend.async_register_frontend(hass) is True
    assert len(registered) == 1
    assert len(hass.data[DATA_EXTRA_MODULE_URL]) == 1
