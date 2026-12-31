"""Notification wording, optionality and failure-isolation tests."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from custom_components.power_outages import notifications
from custom_components.power_outages.notifications import (
    build_notification_payload,
    resolve_notification_language,
)
from custom_components.power_outages.stats import format_clock, format_duration_notification
from tests.helpers import (
    BACKUP,
    GRID,
    advance,
    history_events,
    set_state,
    setup_monitor,
)

FROZEN_UTC = "2026-12-30 12:00:00+00:00"
TZ = ZoneInfo("Europe/Warsaw")
TRANSLATIONS = (
    Path(__file__).resolve().parents[1] / "custom_components" / "power_outages" / "translations"
)


def _catalog(language: str) -> dict:
    return json.loads((TRANSLATIONS / f"{language}.json").read_text(encoding="utf-8"))[
        "notifications"
    ]


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("pl", "pl"),
        ("en", "en"),
        ("de", "en"),
        ("fr", "en"),
        ("es", "en"),
        ("it", "en"),
        ("pl-PL", "en"),
        ("pl_PL", "en"),
        ("PL", "en"),
        (" de ", "en"),
        ("", "en"),
        (None, "en"),
    ],
)
def test_notification_language_rule_is_exact_pl_only(language, expected) -> None:
    assert resolve_notification_language(language) == expected


def test_notification_payload_builder_handles_all_kinds_and_missing_templates() -> None:
    values = {
        "time": "13:00:05",
        "start": "13:00:05",
        "end": "13:01:00",
        "duration": "55 s",
    }
    for language in ("en", "pl"):
        catalog = _catalog(language)
        for kind in (
            "power_lost",
            "power_restored",
            "power_restored_short",
            "power_restored_startup",
        ):
            payload = build_notification_payload(catalog, kind, values)
            assert payload is not None
            assert payload == {
                "title": catalog[kind]["title"],
                "message": catalog[kind]["message"].format(**values),
            }
    assert build_notification_payload(_catalog("en"), "unknown", values) is None
    assert build_notification_payload({"power_lost": {"title": "x"}}, "power_lost", values) is None
    assert (
        build_notification_payload(
            {"power_lost": {"title": "{missing}", "message": "{missing}"}}, "power_lost", values
        )
        is None
    )


async def test_polish_catalog_falls_back_to_english_when_keys_are_missing(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _translations(_hass, language, category, integrations=None):
        assert category == "notifications"
        assert integrations == ["power_outages"]
        if language == "pl":
            return {
                "component.power_outages.notifications.power_lost.title": "⚡ ZANIK ZASILANIA",
                "component.power_outages.notifications.power_lost.message": "Brak {time}",
            }
        return {
            "component.power_outages.notifications.power_lost.title": "⚡ POWER OUTAGE",
            "component.power_outages.notifications.power_lost.message": "Lost {time}",
            "component.power_outages.notifications.power_restored.title": "✅ POWER RESTORED",
            "component.power_outages.notifications.power_restored.message": "Back {start}",
        }

    monkeypatch.setattr(notifications, "async_get_translations", _translations)
    catalog = await notifications.async_get_notification_catalog(hass, "pl")
    assert catalog["power_lost"] == {"title": "⚡ ZANIK ZASILANIA", "message": "Brak {time}"}
    assert catalog["power_restored"] == {"title": "✅ POWER RESTORED", "message": "Back {start}"}


@pytest.mark.parametrize(
    ("language", "catalog_language"),
    [
        ("pl", "pl"),
        ("en", "en"),
        ("de", "en"),
        ("fr", "en"),
        ("es", "en"),
        ("it", "en"),
        ("pl-PL", "en"),
        ("", "en"),
        (None, "en"),
    ],
)
async def test_all_notification_variants_follow_language_matrix(
    hass: HomeAssistant, freezer, language, catalog_language: str
) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.language = language
    catalog = _catalog(catalog_language)
    entry, calls = await setup_monitor(hass)

    # Short interruption: power_lost + power_restored_short, nothing archived.
    await advance(hass, freezer, 5)
    await set_state(hass, GRID, "off")
    await advance(hass, freezer, 4)
    short_on = dt_util.utcnow()
    await set_state(hass, GRID, "on")
    await advance(hass, freezer, 9)
    assert len(calls) == 1
    await advance(hass, freezer, 1)
    assert len(calls) == 2
    assert calls[0].data["title"] == catalog["power_lost"]["title"]
    assert calls[0].data["message"] == catalog["power_lost"]["message"].format(
        time=format_clock(dt_util.parse_datetime("2026-12-30T12:00:05+00:00"), TZ)
    )
    assert calls[1].data["title"] == catalog["power_restored_short"]["title"]
    assert calls[1].data["message"] == catalog["power_restored_short"]["message"].format(
        time=format_clock(short_on, TZ)
    )

    # Archived outage: power_lost + power_restored with localized duration.
    await advance(hass, freezer, 5)
    await set_state(hass, GRID, "off")
    start_ts = dt_util.utcnow()
    await set_state(hass, BACKUP, "on")
    await advance(hass, freezer, 10)
    await set_state(hass, GRID, "on")
    end_ts = dt_util.utcnow()
    await advance(hass, freezer, 10)
    assert len(calls) == 4
    assert calls[2].data["title"] == catalog["power_lost"]["title"]
    duration = format_duration_notification(10, catalog_language)
    assert duration == ("10 sek." if catalog_language == "pl" else "10 s")
    assert calls[3].data["title"] == catalog["power_restored"]["title"]
    assert calls[3].data["message"] == catalog["power_restored"]["message"].format(
        start=format_clock(start_ts, TZ),
        end=format_clock(end_ts, TZ),
        duration=duration,
    )
    assert calls[3].data.get("data") is None
    assert calls[0].data["data"] == {"push": {"interruption-level": "critical"}}

    # Restart recovery: power_lost while outage opens, then startup restore message.
    await advance(hass, freezer, 5)
    await set_state(hass, GRID, "off")
    start2 = dt_util.utcnow()
    await set_state(hass, BACKUP, "on")
    await advance(hass, freezer, 10)
    await advance(hass, freezer, 5)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    await set_state(hass, GRID, "on")
    startup_end = dt_util.utcnow()
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert len(calls) == 6
    assert calls[4].data["title"] == catalog["power_lost"]["title"]
    assert calls[5].data["title"] == catalog["power_restored_startup"]["title"]
    assert calls[5].data["message"] == catalog["power_restored_startup"]["message"].format(
        start=format_clock(start2, TZ),
        end=format_clock(startup_end, TZ),
        duration=format_duration_notification(15, catalog_language),
    )
    assert calls[5].data.get("data") is None
    if catalog_language == "pl":
        assert "Czas zasilania z magazynu" in calls[3].data["message"]
    else:
        assert "Time on backup power" in calls[3].data["message"]
        assert "Zasilanie" not in calls[3].data["message"]
        assert "Powrót" not in calls[5].data["message"]


async def test_english_notifications_and_generic_service_without_push_data(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.language = "en"
    _entry, calls = await setup_monitor(
        hass, notify="alert_group", notify_service_name="notify.alert_group"
    )
    await advance(hass, freezer, 5)
    await set_state(hass, GRID, "off")
    await set_state(hass, BACKUP, "on")
    await advance(hass, freezer, 10)
    await advance(hass, freezer, 45)
    await set_state(hass, GRID, "on")
    await advance(hass, freezer, 10)

    assert len(calls) == 2
    assert calls[0].domain == "notify"
    assert calls[0].service == "alert_group"
    assert calls[0].data == {
        "title": "⚡ POWER OUTAGE",
        "message": "Mains power loss detected at 13:00:05.",
    }
    assert calls[1].data == {
        "title": "✅ POWER RESTORED",
        "message": (
            "⚡ Mains power has been restored.\n\n"
            "Outage start: 13:00:05\n"
            "Power restored: 13:01:00\n"
            "Time on backup power: 55 s"
        ),
    }
    assert "data" not in calls[1].data
    assert history_events(hass)[0]["duration_seconds"] == 55


async def test_mobile_app_gets_critical_only_for_power_lost(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.language = "pl"
    _entry, calls = await setup_monitor(hass)
    await advance(hass, freezer, 5)
    await set_state(hass, GRID, "off")
    await set_state(hass, BACKUP, "on")
    await advance(hass, freezer, 10)
    await set_state(hass, GRID, "on")
    await advance(hass, freezer, 10)
    assert calls[0].service == "mobile_app_synthetic"
    assert calls[0].data["data"] == {"push": {"interruption-level": "critical"}}
    assert "data" not in calls[1].data


async def test_missing_notify_service_is_logged_and_detection_continues(
    hass: HomeAssistant, freezer, caplog: pytest.LogCaptureFixture
) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.language = "pl"
    _entry, _calls = await setup_monitor(
        hass,
        notify="ghost_service",
        notify_service_name="notify.ghost_service",
        register_service=False,
    )
    with caplog.at_level(logging.WARNING, logger="custom_components.power_outages.manager"):
        await advance(hass, freezer, 5)
        await set_state(hass, GRID, "off")
        await set_state(hass, BACKUP, "on")
        await advance(hass, freezer, 10)
    assert len(history_events(hass)) == 1
    assert "notify.ghost_service is not available" in caplog.text
    assert "custom_components" not in caplog.text or "ghost_service" in caplog.text


async def test_notify_exception_does_not_block_archive(
    hass: HomeAssistant, freezer, caplog: pytest.LogCaptureFixture
) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.language = "pl"
    received: list[ServiceCall] = []

    async def _failing(call: ServiceCall) -> None:
        received.append(call)
        raise HomeAssistantError("synthetic notification failure")

    hass.services.async_register("notify", "failing_service", _failing)
    _entry, _calls = await setup_monitor(
        hass,
        notify="failing_service",
        notify_service_name="notify.failing_service",
        register_service=False,
    )
    with caplog.at_level(logging.ERROR, logger="custom_components.power_outages.manager"):
        await advance(hass, freezer, 5)
        await set_state(hass, GRID, "off")
        await set_state(hass, BACKUP, "on")
        await advance(hass, freezer, 10)
    assert len(history_events(hass)) == 1
    assert len(received) == 1
    assert "Failed to send notification through notify.failing_service" in caplog.text


async def test_notifications_can_be_disabled_in_options(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.language = "pl"
    entry, calls = await setup_monitor(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    configured = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            "grid_entity": GRID,
            "backup_entity": BACKUP,
            "notify_service": "",
            "battery_runtime_mode": "disabled",
        },
    )
    assert configured["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["notify_service"] == ""
    assert entry.runtime_data.notify_service == ""
    await advance(hass, freezer, 5)
    await set_state(hass, GRID, "off")
    await set_state(hass, BACKUP, "on")
    await advance(hass, freezer, 10)
    assert len(history_events(hass)) == 1
    assert calls == []


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("pl", "1 godz. 1 min 1 sek."),
        ("en", "1 h 1 min 1 s"),
        ("de", "1 h 1 min 1 s"),
        ("fr", "1 h 1 min 1 s"),
        ("es", "1 h 1 min 1 s"),
        ("pl-PL", "1 h 1 min 1 s"),
        ("PL", "1 h 1 min 1 s"),
        ("", "1 h 1 min 1 s"),
        (None, "1 h 1 min 1 s"),
    ],
)
def test_notification_duration_units_follow_exact_language_rule(language, expected) -> None:
    assert format_duration_notification(3661, language) == expected
    assert format_duration_notification(65, language) == (
        "1 min 5 sek." if language == "pl" else "1 min 5 s"
    )
