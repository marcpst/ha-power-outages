"""Services metadata and localization checks for Power Outages."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest
import yaml
from homeassistant.core import HomeAssistant
from homeassistant.helpers.service import async_get_all_descriptions
from homeassistant.helpers.translation import async_get_translations

from custom_components.power_outages.const import (
    DOMAIN,
    END_SOURCES,
    SERVICE_END_OUTAGE,
    SERVICE_EXPORT_EVENTS,
    SERVICE_IMPORT_EVENTS,
    SERVICE_START_OUTAGE,
    START_SOURCES,
)
from tests.helpers import setup_monitor

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "power_outages"
SERVICES_FILE = COMPONENT / "services.yaml"
SERVICES = {
    SERVICE_START_OUTAGE,
    SERVICE_END_OUTAGE,
    SERVICE_IMPORT_EVENTS,
    SERVICE_EXPORT_EVENTS,
}
FIELDS = {
    SERVICE_START_OUTAGE: {"entry_id", "start", "source", "note"},
    SERVICE_END_OUTAGE: {"entry_id", "end", "source", "note"},
    SERVICE_IMPORT_EVENTS: {"entry_id", "events", "path"},
    SERVICE_EXPORT_EVENTS: {"entry_id", "format"},
}


def _load_services_yaml() -> dict:
    data = yaml.safe_load(SERVICES_FILE.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _translations(language: str) -> dict:
    return json.loads((COMPONENT / "translations" / f"{language}.json").read_text(encoding="utf-8"))


def test_services_yaml_describes_exactly_the_four_existing_services() -> None:
    data = _load_services_yaml()
    assert set(data) == SERVICES
    for service, expected_fields in FIELDS.items():
        section = data[service]
        assert set(section) == {"fields"}
        fields = section["fields"]
        assert set(fields) == expected_fields
        for field_name, field in fields.items():
            assert field.get("required") is False, f"{service}.{field_name} stays optional"
            assert isinstance(field.get("selector"), dict) and field["selector"], (
                f"{service}.{field_name} has a UI selector"
            )

    assert set(
        data[SERVICE_START_OUTAGE]["fields"]["source"]["selector"]["select"]["options"]
    ) == set(START_SOURCES)
    assert set(
        data[SERVICE_END_OUTAGE]["fields"]["source"]["selector"]["select"]["options"]
    ) == set(END_SOURCES)
    assert data[SERVICE_START_OUTAGE]["fields"]["source"]["default"] == "manual"
    assert data[SERVICE_END_OUTAGE]["fields"]["source"]["default"] == "manual"
    assert data[SERVICE_EXPORT_EVENTS]["fields"]["format"]["default"] == "json"
    assert data[SERVICE_EXPORT_EVENTS]["fields"]["format"]["selector"]["select"]["options"] == [
        "json",
        "csv",
    ]


def test_services_translations_cover_every_service_and_field_in_en_and_pl() -> None:
    data = _load_services_yaml()
    strings = json.loads((COMPONENT / "strings.json").read_text(encoding="utf-8"))
    en = _translations("en")
    pl = _translations("pl")
    assert strings == en
    assert en["services"].keys() == SERVICES
    assert pl["services"].keys() == SERVICES
    for service in SERVICES:
        assert en["services"][service].keys() == {"name", "description", "fields"}
        assert pl["services"][service].keys() == {"name", "description", "fields"}
        for lang, catalog in (("en", en), ("pl", pl)):
            name = catalog["services"][service]["name"]
            description = catalog["services"][service]["description"]
            assert isinstance(name, str) and name.strip()
            assert isinstance(description, str) and description.strip()
            translated_fields = catalog["services"][service]["fields"]
            assert set(translated_fields) == set(data[service]["fields"]), (
                f"{lang} service translation fields match services.yaml for {service}"
            )
            for field in translated_fields.values():
                assert set(field) == {"name", "description"}
                assert field["name"].strip() and field["description"].strip()
    assert (
        en["services"][SERVICE_START_OUTAGE]["name"] != pl["services"][SERVICE_START_OUTAGE]["name"]
    )
    assert (
        en["services"][SERVICE_EXPORT_EVENTS]["fields"]["format"]["description"]
        != (pl["services"][SERVICE_EXPORT_EVENTS]["fields"]["format"]["description"])
    )


async def test_ha_loads_services_yaml_without_missing_file_error(
    hass: HomeAssistant,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from homeassistant.helpers import service as service_helper
    from homeassistant.loader import async_get_integration

    integration = await async_get_integration(hass, DOMAIN)
    assert integration.has_services is True
    assert integration.file_path.name == DOMAIN
    assert (integration.file_path / "services.yaml").is_file()

    async def _only_power_outages(_hass, _domains):
        return {DOMAIN: integration}

    monkeypatch.setattr(service_helper, "async_get_integrations", _only_power_outages)
    await setup_monitor(hass)
    with caplog.at_level(logging.ERROR, logger="homeassistant.helpers.service"):
        descriptions = await async_get_all_descriptions(hass)
    assert f"Failed to load services.yaml for integration: {DOMAIN}" not in caplog.text
    assert "Unable to parse services.yaml" not in caplog.text
    domain_descriptions = descriptions[DOMAIN]
    assert set(domain_descriptions) == SERVICES
    for service, expected_fields in FIELDS.items():
        assert set(domain_descriptions[service]["fields"]) == expected_fields

    for language in ("en", "pl"):
        resources = await async_get_translations(hass, language, "services", integrations=[DOMAIN])
        for service in SERVICES:
            assert resources[f"component.{DOMAIN}.services.{service}.name"].strip()
            assert resources[f"component.{DOMAIN}.services.{service}.description"].strip()
            for field in FIELDS[service]:
                prefix = f"component.{DOMAIN}.services.{service}.fields.{field}"
                assert resources[f"{prefix}.name"].strip()
                assert resources[f"{prefix}.description"].strip()
