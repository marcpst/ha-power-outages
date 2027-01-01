"""State-machine, restart, notification and service tests (synthetic data)."""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util

from custom_components.power_outages.const import (
    DOMAIN,
    EVENT_OUTAGE_FINISHED,
    EVENT_OUTAGE_STARTED,
    EVENT_POWER_LOST,
    EVENT_POWER_RESTORED,
    SERVICE_END_OUTAGE,
    SERVICE_START_OUTAGE,
)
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


def _state(hass: HomeAssistant, entity_id: str):
    state = hass.states.get(entity_id)
    assert state is not None, f"missing entity {entity_id}"
    return state


def _timestamp(state) -> datetime:
    parsed = dt_util.parse_datetime(state.state)
    assert parsed is not None
    return parsed.astimezone(TZ)


async def _open_outage(
    hass: HomeAssistant,
    freezer,
    entry,
    *,
    backup_on: bool = True,
) -> None:
    """Helper: grid off at +5 s, confirm start at +15 s."""
    await advance(hass, freezer, 5)
    await set_state(hass, GRID, "off")
    if backup_on:
        await set_state(hass, BACKUP, "on")
    await advance(hass, freezer, 10)


async def test_full_outage_lifecycle_and_legacy_notifications(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.language = "pl"
    bus_events: list[tuple[str, dict]] = []

    def _record_event(event_name: str):
        @callback
        def _record(event) -> None:
            bus_events.append((event_name, dict(event.data)))

        return _record

    for name in (
        EVENT_POWER_LOST,
        EVENT_POWER_RESTORED,
        EVENT_OUTAGE_STARTED,
        EVENT_OUTAGE_FINISHED,
    ):
        hass.bus.async_listen(name, _record_event(name))

    entry, calls = await setup_monitor(hass)
    assert _state(hass, "sensor.power_outages_power_source").state == "grid"
    assert _state(hass, "binary_sensor.power_outages_ongoing").state == "off"
    assert _state(hass, "sensor.power_outages_status").state == "none"
    assert _state(hass, "sensor.power_outages_history").state == "0"

    await advance(hass, freezer, 5)
    await set_state(hass, GRID, "off")
    assert _state(hass, "sensor.power_outages_power_source").state == "unknown"
    assert _state(hass, "binary_sensor.power_outages_ongoing").state == "off"
    assert len(calls) == 1
    assert calls[0].data["title"] == "⚡ ZANIK ZASILANIA"
    assert calls[0].data["message"] == (
        "Wykryto zanik zasilania sieciowego! Czas zdarzenia: 13:00:05."
    )
    assert calls[0].data["data"] == {"push": {"interruption-level": "critical"}}
    assert "power_outages_power_lost" in [name for name, _ in bus_events]
    assert history_events(hass) == []

    await advance(hass, freezer, 9)
    assert history_events(hass) == [], "event must not be recorded before 10 s confirmation"
    await advance(hass, freezer, 1)
    assert history_events(hass) == [], "backup entity is still off so the start waits"

    await set_state(hass, BACKUP, "on")
    events = history_events(hass)
    assert len(events) == 1
    event = events[0]
    assert event["start"] == "2026-12-30T13:00:05+01:00"
    assert event["start_local"] == "2026-12-30 13:00:05"
    assert event["end"] is None
    assert event["status"] == "ongoing"
    assert event["start_source"] == "live"
    assert len(event["id"]) == 32

    assert _state(hass, "binary_sensor.power_outages_ongoing").state == "on"
    assert _state(hass, "sensor.power_outages_status").state == "ongoing"
    assert _state(hass, "sensor.power_outages_power_source").state == "battery"
    assert _state(hass, "binary_sensor.power_outages_backup_power").state == "on"
    current = _state(hass, "sensor.power_outages_current_duration")
    assert current.state == "10"
    assert current.attributes["hms"] == "10 sek."
    assert current.attributes["started_at"] == "2026-12-30T13:00:05+01:00"
    assert _state(hass, "sensor.power_outages_history").state == "1"
    assert _state(hass, "sensor.power_outages_count_today").state == "1"
    assert _state(hass, "sensor.power_outages_count_month").state == "1"
    assert _state(hass, "sensor.power_outages_count_year").state == "1"
    assert _timestamp(_state(hass, "sensor.power_outages_last_start")) == datetime(
        2026, 12, 30, 13, 0, 5, tzinfo=TZ
    )

    await advance(hass, freezer, 5)
    assert _state(hass, "sensor.power_outages_current_duration").state == "15"
    assert _state(hass, "sensor.power_outages_current_duration").attributes["hms"] == "15 sek."
    assert len(calls) == 1, "no extra notification during the outage"

    await set_state(hass, GRID, "on")
    assert _state(hass, "binary_sensor.power_outages_ongoing").state == "on"
    await advance(hass, freezer, 9)
    assert _state(hass, "binary_sensor.power_outages_ongoing").state == "on"
    await advance(hass, freezer, 1)

    assert _state(hass, "binary_sensor.power_outages_ongoing").state == "off"
    assert _state(hass, "sensor.power_outages_status").state == "none"
    events = history_events(hass)
    assert len(events) == 1
    event = events[0]
    assert event["end"] == "2026-12-30T13:00:20+01:00"
    assert event["end_local"] == "2026-12-30 13:00:20"
    assert event["end_source"] == "live"
    assert event["status"] == "finished"
    assert event["duration_seconds"] == 15
    assert event["duration_hms"] == "15 sek."

    assert len(calls) == 2
    restore = calls[1].data
    assert restore["title"] == "✅ POWRÓT ZASILANIA"
    assert restore["message"] == (
        "⚡ Przywrócono zasilanie sieciowe.\n\n"
        "Zanik zasilania: 13:00:05\n"
        "Powrót zasilania: 13:00:20\n"
        "Czas zasilania z magazynu: 15 sek."
    )
    assert "data" not in restore

    assert _state(hass, "sensor.power_outages_last_duration").state == "15"
    assert _state(hass, "sensor.power_outages_last_duration").attributes["hms"] == "15 sek."
    assert _timestamp(_state(hass, "sensor.power_outages_last_end")) == datetime(
        2026, 12, 30, 13, 0, 20, tzinfo=TZ
    )
    assert _state(hass, "sensor.power_outages_time_total").state == "15"
    assert _state(hass, "sensor.power_outages_time_today").state == "15"
    assert _state(hass, "sensor.power_outages_time_month").state == "15"
    assert _state(hass, "sensor.power_outages_time_year").state == "15"
    assert _state(hass, "sensor.power_outages_average_duration").state == "15"
    assert _state(hass, "sensor.power_outages_average_duration").attributes["sample_size"] == 1
    assert _state(hass, "sensor.power_outages_current_duration").state == "0"
    assert _state(hass, "sensor.power_outages_uptime_today").state != "unavailable"

    await set_state(hass, BACKUP, "off")
    assert _state(hass, "sensor.power_outages_power_source").state == "grid"
    assert _state(hass, "binary_sensor.power_outages_backup_power").state == "off"

    names = [name for name, _ in bus_events]
    assert names == [
        EVENT_POWER_LOST,
        EVENT_OUTAGE_STARTED,
        EVENT_OUTAGE_FINISHED,
        EVENT_POWER_RESTORED,
    ]
    assert all(data["entry_id"] == entry.entry_id for _, data in bus_events)
    finished = dict(bus_events)[EVENT_OUTAGE_FINISHED]
    assert finished["duration_seconds"] == 15
    assert finished["duration_hms"] == "15 sek."
    assert dict(bus_events)[EVENT_POWER_RESTORED]["recorded"] is True


async def test_short_interruption_not_recorded_but_notifies(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.language = "pl"
    _entry, calls = await setup_monitor(hass)
    await advance(hass, freezer, 5)
    await set_state(hass, GRID, "off")
    await advance(hass, freezer, 4)
    await set_state(hass, GRID, "on")
    await advance(hass, freezer, 9)
    assert len(calls) == 1
    await advance(hass, freezer, 1)
    assert len(calls) == 2
    assert calls[1].data["title"] == "✅ POWRÓT ZASILANIA"
    assert calls[1].data["message"] == (
        "Zasilanie sieciowe ponownie wykryte. Czas zdarzenia: 13:00:09."
    )
    assert history_events(hass) == []
    assert _state(hass, "sensor.power_outages_history").state == "0"
    assert _state(hass, "sensor.power_outages_uptime_today").state == "100.0"


async def test_backup_confirmation_timeout_aborts_start(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.language = "pl"
    _entry, calls = await setup_monitor(hass)
    await advance(hass, freezer, 5)
    await set_state(hass, GRID, "off")
    await advance(hass, freezer, 10)
    assert history_events(hass) == []
    await advance(hass, freezer, 29)
    assert history_events(hass) == []
    await advance(hass, freezer, 2)
    assert history_events(hass) == [], "backup did not confirm within 30 s"
    await set_state(hass, BACKUP, "on")
    await advance(hass, freezer, 5)
    assert history_events(hass) == []
    assert len(calls) == 1


async def test_unavailable_grid_uses_recovered_sources_and_keeps_event_open(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.language = "pl"
    _entry, calls = await setup_monitor(hass)
    await advance(hass, freezer, 5)
    await set_state(hass, GRID, "unavailable")
    assert _state(hass, "sensor.power_outages_power_source").state == "unknown"
    assert _state(hass, "binary_sensor.power_outages_grid_available").state == "unavailable"
    assert calls == []
    await advance(hass, freezer, 3)
    await set_state(hass, GRID, "off")
    assert _state(hass, "binary_sensor.power_outages_grid_available").state == "off"
    assert len(calls) == 1
    assert calls[0].data["message"].endswith("Czas zdarzenia: 13:00:08.")
    await set_state(hass, BACKUP, "on")
    await advance(hass, freezer, 10)
    events = history_events(hass)
    assert len(events) == 1
    assert events[0]["start"] == "2026-12-30T13:00:08+01:00"
    assert events[0]["start_source"] == "recovered"

    await set_state(hass, GRID, "unavailable")
    assert _state(hass, "binary_sensor.power_outages_ongoing").state == "on"
    assert _state(hass, "sensor.power_outages_power_source").state == "battery"
    await set_state(hass, BACKUP, "unavailable")
    assert _state(hass, "sensor.power_outages_power_source").state == "unknown"
    assert _state(hass, "binary_sensor.power_outages_backup_power").state == "unavailable"
    await advance(hass, freezer, 5)
    assert history_events(hass)[0]["end"] is None

    await set_state(hass, GRID, "on")
    await advance(hass, freezer, 9)
    assert _state(hass, "binary_sensor.power_outages_ongoing").state == "on"
    await advance(hass, freezer, 1)
    event = history_events(hass)[0]
    assert event["status"] == "finished"
    assert event["end"] == "2026-12-30T13:00:23+01:00"
    assert event["end_source"] == "recovered"
    assert event["duration_seconds"] == 15
    assert len(calls) == 2
    assert "Powrót zasilania: 13:00:23" in calls[1].data["message"]


async def test_grid_off_then_unavailable_then_off_restarts_confirmation(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.language = "pl"
    _entry, calls = await setup_monitor(hass)
    await advance(hass, freezer, 5)
    await set_state(hass, GRID, "off")
    await advance(hass, freezer, 5)
    await set_state(hass, GRID, "unavailable")
    await advance(hass, freezer, 2)
    await set_state(hass, BACKUP, "on")
    await advance(hass, freezer, 3)
    assert history_events(hass) == [], "confirmation must restart after unavailable"
    await set_state(hass, GRID, "off")
    assert len(calls) == 2, "a new off transition triggers a new alert"
    await advance(hass, freezer, 9)
    assert history_events(hass) == []
    await advance(hass, freezer, 1)
    event = history_events(hass)[0]
    assert event["start"] == "2026-12-30T13:00:15+01:00"
    assert event["start_source"] == "recovered"


async def test_ha_restart_while_grid_off_continues_without_duplicate(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.language = "pl"
    entry, calls = await setup_monitor(hass)
    await _open_outage(hass, freezer, entry)
    events_before = history_events(hass)
    assert len(events_before) == 1
    await advance(hass, freezer, 5)
    assert _state(hass, "sensor.power_outages_current_duration").state == "15"

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    unloaded = hass.states.get("sensor.power_outages_history")
    assert unloaded is None or unloaded.state == "unavailable"

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    events_after = history_events(hass)
    assert len(events_after) == 1
    assert events_after[0]["id"] == events_before[0]["id"]
    assert events_after[0]["end"] is None
    assert _state(hass, "binary_sensor.power_outages_ongoing").state == "on"
    assert _state(hass, "sensor.power_outages_power_source").state == "battery"
    assert len(calls) == 1, "restart during outage must not resend the start alert"
    assert _state(hass, "sensor.power_outages_current_duration").state == "15"

    await advance(hass, freezer, 5)
    assert _state(hass, "sensor.power_outages_current_duration").state == "20"
    await set_state(hass, GRID, "on")
    await advance(hass, freezer, 10)
    event = history_events(hass)[0]
    assert event["status"] == "finished"
    assert event["end"] == "2026-12-30T13:00:25+01:00"
    assert event["end_source"] == "live"
    assert event["duration_seconds"] == 20
    assert len(calls) == 2


async def test_ha_restart_after_power_returned_closes_event_as_startup(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.language = "pl"
    entry, calls = await setup_monitor(hass)
    await _open_outage(hass, freezer, entry)
    await advance(hass, freezer, 5)
    frozen_now = dt_util.utcnow()
    assert frozen_now == datetime(2026, 12, 30, 12, 0, 20, tzinfo=ZoneInfo("UTC"))

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    await set_state(hass, GRID, "on")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    events = history_events(hass)
    assert len(events) == 1
    event = events[0]
    assert event["status"] == "finished"
    assert event["end"] == "2026-12-30T13:00:20+01:00"
    assert event["end_source"] == "startup"
    assert event["duration_seconds"] == 15
    assert _state(hass, "binary_sensor.power_outages_ongoing").state == "off"
    assert len(calls) == 2
    assert calls[1].data["title"] == "✅ POWRÓT ZASILANIA"
    assert calls[1].data["message"] == (
        "Wykryto po restarcie Home Assistant, że zasilanie sieciowe wróciło.\n\n"
        "Zanik zasilania: 13:00:05\n"
        "Powrót (przybliżony): 13:00:20\n"
        "Czas zasilania z magazynu: 15 sek."
    )
    await advance(hass, freezer, 15)
    assert len(history_events(hass)) == 1
    assert len(calls) == 2


async def test_fresh_start_while_grid_already_off_records_recovered(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.language = "pl"
    _entry, calls = await setup_monitor(hass, grid_state="off", backup_state="on")
    assert len(calls) == 1
    assert calls[0].data["message"] == (
        "Wykryto zanik zasilania sieciowego! Czas zdarzenia: 13:00:00."
    )
    await advance(hass, freezer, 9)
    assert history_events(hass) == []
    await advance(hass, freezer, 1)
    events = history_events(hass)
    assert len(events) == 1
    assert events[0]["start"] == "2026-12-30T13:00:00+01:00"
    assert events[0]["start_source"] == "recovered"


async def test_manual_services_are_idempotent_and_do_not_notify(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.language = "pl"
    _entry, calls = await setup_monitor(hass)

    result = await hass.services.async_call(
        DOMAIN,
        SERVICE_START_OUTAGE,
        {"start": "2026-12-30T10:00:00+00:00", "source": "manual", "note": "test"},
        blocking=True,
        return_response=True,
    )
    assert result["action"] == "started"
    assert result["event"]["start"] == "2026-12-30T11:00:00+01:00"
    assert result["event"]["note"] == "test"
    again = await hass.services.async_call(
        DOMAIN,
        SERVICE_START_OUTAGE,
        {"start": "2026-12-30T10:01:00+00:00"},
        blocking=True,
        return_response=True,
    )
    assert again["action"] == "noop"
    assert again["reason"] == "already_open"
    assert len(history_events(hass)) == 1
    assert _state(hass, "binary_sensor.power_outages_ongoing").state == "on"

    finished = await hass.services.async_call(
        DOMAIN,
        SERVICE_END_OUTAGE,
        {"end": "2026-12-30T10:05:00+00:00", "note": "closed"},
        blocking=True,
        return_response=True,
    )
    assert finished["action"] == "finished"
    assert finished["event"]["duration_seconds"] == 300
    assert finished["event"]["duration_hms"] == "5 min 0 sek."
    assert finished["event"]["end_source"] == "manual"
    assert finished["event"]["note"] == "test | closed"
    no_open = await hass.services.async_call(
        DOMAIN,
        SERVICE_END_OUTAGE,
        {},
        blocking=True,
        return_response=True,
    )
    assert no_open == {"ok": True, "action": "noop", "reason": "no_open_event"}
    assert len(history_events(hass)) == 1
    assert calls == []
    assert hass.states.get("sensor.power_outages_count_total").state == "1"
    assert hass.states.get("sensor.power_outages_time_total").state == "300"
    assert hass.states.get("sensor.power_outages_average_duration").state == "300"
    assert dt_util.utcnow() - timedelta(seconds=0) == datetime(
        2026, 12, 30, 12, 0, tzinfo=ZoneInfo("UTC")
    )
