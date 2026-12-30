"""Notification wording, optionality and failure-isolation tests."""

from __future__ import annotations

import logging

import pytest
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError

from tests.helpers import (
    BACKUP,
    GRID,
    advance,
    history_events,
    set_state,
    setup_monitor,
)

FROZEN_UTC = "2026-12-30 12:00:00+00:00"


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
        user_input={"grid_entity": GRID, "backup_entity": BACKUP},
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
