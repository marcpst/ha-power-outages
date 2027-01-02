"""Integration tests for configurable outage/restore and SOC threshold notifications."""

from __future__ import annotations

import logging

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError

from custom_components.power_outages.const import (
    CONF_GRID_ENTITY,
    CONF_NOTIFICATION_SETTINGS,
    CONF_RUNTIME_SETTINGS,
    WS_TYPE_SETTINGS_GET,
    WS_TYPE_SETTINGS_SAVE,
)
from custom_components.power_outages.notification_settings import (
    default_notification_settings,
    normalize_notification_settings,
)
from tests.helpers import BACKUP, GRID, advance, history_events, set_state, setup_monitor

FROZEN_UTC = "2026-12-30 12:00:00+00:00"
SOC = "sensor.soc_notify_battery"
LOAD = "sensor.soc_notify_load"
GRID2 = "binary_sensor.replacement_grid"

RUNTIME = {
    "capacity_source": "manual",
    "capacity_value": 16,
    "capacity_unit": "kWh",
    "soc_entity": SOC,
    "min_soc_source": "manual",
    "min_soc": 10,
    "max_soc_source": "manual",
    "max_soc": 100,
    "load_entity": LOAD,
}


def _threshold(
    item_id: str,
    soc: int | float,
    *,
    name: str = "",
    title: str = "Threshold {threshold}% now {soc}%",
    message: str = "Runtime {runtime}; duration {duration}; name {name}; unknown {nope}",
    icon: str = "mdi:battery-alert",
    priority: str = "high",
    enabled: bool = True,
) -> dict:
    return {
        "id": item_id,
        "name": name,
        "soc": soc,
        "title": title,
        "message": message,
        "icon": icon,
        "priority": priority,
        "enabled": enabled,
    }


def _notifications(thresholds: list[dict], **overrides) -> dict:
    base = default_notification_settings("en")
    base["outage"].update({"enabled": False})
    base["restore"].update({"enabled": False})
    base["soc_thresholds"] = thresholds
    base.update(overrides)
    return base


def _set_soc(hass: HomeAssistant, value: str | int | float) -> None:
    hass.states.async_set(SOC, str(value), {"unit_of_measurement": "%"})


def _set_load(hass: HomeAssistant, value: str = "2000") -> None:
    hass.states.async_set(LOAD, value, {"unit_of_measurement": "W"})


async def _setup_custom(
    hass: HomeAssistant, freezer, notifications: dict, *, runtime: dict | None = None
):
    freezer.move_to(FROZEN_UTC)
    hass.config.language = "en"
    _set_load(hass)
    _set_soc(hass, 85)
    entry, calls = await setup_monitor(
        hass,
        notify="mobile_app_synthetic",
        extra_config={
            CONF_RUNTIME_SETTINGS: runtime if runtime is not None else RUNTIME,
            CONF_NOTIFICATION_SETTINGS: notifications,
        },
    )
    return entry, calls


async def _open_outage(hass: HomeAssistant, freezer) -> None:
    await advance(hass, freezer, 5)
    await set_state(hass, GRID, "off")
    await set_state(hass, BACKUP, "on")
    await advance(hass, freezer, 10)


async def _drop_soc(hass: HomeAssistant, value: float) -> None:
    _set_soc(hass, value)
    await hass.async_block_till_done()


async def test_configured_outage_and_restore_fire_once_after_confirmation(
    hass: HomeAssistant, freezer
) -> None:
    notifications = default_notification_settings("en")
    notifications["outage"] = {
        "enabled": True,
        "title": "Outage {soc}% {capacity} {load} {runtime}",
        "message": "Duration {duration}; unknown {missing}",
        "icon": "mdi:power-plug-off",
        "priority": "critical",
    }
    notifications["restore"] = {
        "enabled": True,
        "title": "Restored after {duration}",
        "message": "SOC {soc}%; capacity {capacity}",
        "icon": "mdi:power-plug",
        "priority": "normal",
    }
    _entry, calls = await _setup_custom(hass, freezer, notifications)

    # First startup with grid on sends no restore message.
    assert calls == []

    await advance(hass, freezer, 5)
    await set_state(hass, GRID, "off")
    await set_state(hass, BACKUP, "on")
    assert calls == [], "configured outage notification waits for confirmation"
    await advance(hass, freezer, 9)
    assert calls == []
    await advance(hass, freezer, 1)
    assert len(calls) == 1
    outage = calls[0].data
    assert outage["title"] == "Outage 85% 16 kWh 2.0 kW 06:00:00"
    assert outage["message"] == "Duration 10 s; unknown {missing}"
    assert outage["data"] == {
        "icon": "mdi:power-plug-off",
        "priority": "critical",
        "push": {"interruption-level": "critical"},
    }
    await advance(hass, freezer, 5)
    assert len(calls) == 1, "no repeated outage notification during the same event"

    await set_state(hass, GRID, "on")
    await advance(hass, freezer, 9)
    assert len(calls) == 1
    await advance(hass, freezer, 1)
    assert len(calls) == 2
    restore = calls[1].data
    assert restore["title"] == "Restored after 15 s"
    assert restore["message"] == "SOC 85%; capacity 16 kWh"
    assert restore["data"] == {"icon": "mdi:power-plug", "priority": "normal"}
    await advance(hass, freezer, 20)
    assert len(calls) == 2


async def test_stale_runtime_inputs_do_not_expose_previous_load_in_notifications(
    hass: HomeAssistant, freezer
) -> None:
    entry, _calls = await _setup_custom(hass, freezer, _notifications([]))
    manager = entry.runtime_data
    variables = manager._notification_variables()
    assert variables["load"] == "2.0 kW"
    assert variables["runtime"] == "06:00:00"

    await advance(hass, freezer, 301)
    stale_variables = manager._notification_variables()
    assert stale_variables["load"] == "—"
    assert stale_variables["runtime"] == "—"


async def test_short_interruption_does_not_send_configured_restore_notification(
    hass: HomeAssistant, freezer
) -> None:
    notifications = default_notification_settings("en")
    notifications["outage"]["enabled"] = False
    notifications["restore"]["enabled"] = True
    _entry, calls = await _setup_custom(hass, freezer, notifications)
    await advance(hass, freezer, 5)
    await set_state(hass, GRID, "off")
    await set_state(hass, BACKUP, "on")
    await advance(hass, freezer, 4)
    await set_state(hass, GRID, "on")
    await advance(hass, freezer, 10)
    assert history_events(hass) == []
    assert calls == []


async def test_soc_thresholds_fire_in_descending_order_once_per_cycle(
    hass: HomeAssistant, freezer
) -> None:
    notifications = _notifications(
        [
            _threshold("id-60", 60, name="low"),
            _threshold("id-80", 80, name="high"),
            _threshold("id-70", 70, name="mid"),
        ]
    )
    entry, calls = await _setup_custom(hass, freezer, notifications)
    await _open_outage(hass, freezer)
    assert calls == []

    await _drop_soc(hass, 45)
    assert [call.data["title"] for call in calls] == [
        "Threshold 80% now 45%",
        "Threshold 70% now 45%",
        "Threshold 60% now 45%",
    ]
    assert calls[0].data["message"] == (
        "Runtime 02:48:00; duration 10 s; name high; unknown {nope}"
    )
    assert calls[0].data["data"] == {"icon": "mdi:battery-alert", "priority": "high"}

    await _drop_soc(hass, 35)
    await _drop_soc(hass, 75)
    await _drop_soc(hass, 45)
    assert len(calls) == 3, "handled thresholds are never repeated in the same cycle"

    # A real restore closes the cycle; the next confirmed outage may notify again.
    await set_state(hass, GRID, "on")
    await advance(hass, freezer, 10)
    _set_soc(hass, 85)
    await hass.async_block_till_done()
    await advance(hass, freezer, 5)
    await set_state(hass, GRID, "off")
    await set_state(hass, BACKUP, "on")
    await advance(hass, freezer, 10)
    assert len(calls) == 3
    await _drop_soc(hass, 45)
    assert len(calls) == 6
    assert [call.data["title"] for call in calls[3:]] == [
        "Threshold 80% now 45%",
        "Threshold 70% now 45%",
        "Threshold 60% now 45%",
    ]
    assert len(history_events(hass)) == 2
    assert entry.runtime_data._soc_handled_ids == {"id-80", "id-70", "id-60"}


async def test_soc_notifications_require_confirmed_outage_and_backup_confirmation(
    hass: HomeAssistant, freezer
) -> None:
    notifications = _notifications([_threshold("id-80", 80)])
    _entry, calls = await _setup_custom(hass, freezer, notifications)

    # Grid available: SOC may drop freely, no SOC alert.
    await _drop_soc(hass, 50)
    assert calls == []

    # Grid off but backup not confirmed: no ongoing event and no alert.
    _set_soc(hass, 85)
    await hass.async_block_till_done()
    await advance(hass, freezer, 5)
    await set_state(hass, GRID, "off")
    await advance(hass, freezer, 10)
    await _drop_soc(hass, 50)
    assert calls == []
    assert history_events(hass) == []

    # Once backup confirms, baseline is the current SOC; historical drop is not replayed.
    await set_state(hass, BACKUP, "on")
    await advance(hass, freezer, 0)
    assert len(history_events(hass)) == 1
    assert calls == []
    await _drop_soc(hass, 40)
    assert calls == []


async def test_soc_notifications_skipped_when_grid_unknown_or_backup_off(
    hass: HomeAssistant, freezer
) -> None:
    notifications = _notifications(
        [
            _threshold("id-80", 80),
            _threshold("id-60", 60),
            _threshold("id-40", 40),
        ]
    )
    _entry, calls = await _setup_custom(hass, freezer, notifications)
    await _open_outage(hass, freezer)

    # Backup entity no longer confirms battery operation.
    await set_state(hass, BACKUP, "off")
    await _drop_soc(hass, 50)
    assert calls == [], "threshold crossings without backup confirmation are silent"

    # Return backup confirmation: handled 80 is not sent, still-below 60 does not retro-fire.
    await set_state(hass, BACKUP, "on")
    await _drop_soc(hass, 35)
    assert [call.data["title"] for call in calls] == ["Threshold 40% now 35%"]

    # Grid unavailable during an open event also suppresses notifications.
    await set_state(hass, GRID, "unavailable")
    await _drop_soc(hass, 20)
    assert len(calls) == 1


async def test_new_thresholds_during_outage_are_included_without_repeating_handled(
    hass: HomeAssistant, freezer
) -> None:
    notifications = _notifications([_threshold("id-80", 80), _threshold("id-70", 70)])
    entry, calls = await _setup_custom(hass, freezer, notifications)
    await _open_outage(hass, freezer)
    await _drop_soc(hass, 75)
    assert [call.data["title"] for call in calls] == ["Threshold 80% now 75%"]

    updated = normalize_notification_settings(
        _notifications(
            [
                _threshold("id-80", 80),
                _threshold("id-70", 70),
                _threshold("id-60", 60),
            ]
        ),
        "en",
    )
    await entry.runtime_data.async_apply_settings(RUNTIME, updated)
    await _drop_soc(hass, 55)
    assert [call.data["title"] for call in calls] == [
        "Threshold 80% now 75%",
        "Threshold 70% now 55%",
        "Threshold 60% now 55%",
    ]


async def test_disabled_threshold_does_not_notify(hass: HomeAssistant, freezer) -> None:
    notifications = _notifications(
        [_threshold("id-80", 80, enabled=False), _threshold("id-70", 70)]
    )
    _entry, calls = await _setup_custom(hass, freezer, notifications)
    await _open_outage(hass, freezer)
    await _drop_soc(hass, 60)
    assert [call.data["title"] for call in calls] == ["Threshold 70% now 60%"]


async def test_restart_preserves_cycle_and_handled_thresholds(hass: HomeAssistant, freezer) -> None:
    notifications = _notifications([_threshold("id-80", 80), _threshold("id-70", 70)])
    entry, calls = await _setup_custom(hass, freezer, notifications)
    await _open_outage(hass, freezer)
    await _drop_soc(hass, 75)
    assert [call.data["title"] for call in calls] == ["Threshold 80% now 75%"]
    events_before = history_events(hass)
    assert len(events_before) == 1
    cycle_id = events_before[0]["id"]

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    manager = entry.runtime_data
    assert manager._soc_cycle_id == cycle_id
    assert manager._soc_handled_ids == {"id-80"}
    assert manager._soc_last == 75
    assert len(history_events(hass)) == 1
    assert len(calls) == 1, "restart does not resend outage or handled threshold"

    await _drop_soc(hass, 65)
    assert [call.data["title"] for call in calls] == [
        "Threshold 80% now 75%",
        "Threshold 70% now 65%",
    ]


async def test_persisted_state_from_old_cycle_is_reset_on_startup(
    hass: HomeAssistant, freezer
) -> None:
    notifications = _notifications([_threshold("id-80", 80)])
    entry, calls = await _setup_custom(hass, freezer, notifications)
    manager = entry.runtime_data
    await manager._notification_state_store.async_save(
        {"cycle_id": "old-event", "handled_ids": ["id-80"], "last_soc": 42}
    )
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.runtime_data._soc_cycle_id is None
    assert entry.runtime_data._soc_handled_ids == set()
    assert entry.runtime_data._soc_last is None
    assert calls == []


async def test_notify_optional_metadata_falls_back_to_minimal_payload(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.language = "en"
    _set_load(hass)
    _set_soc(hass, 85)
    notifications = default_notification_settings("en")
    notifications["restore"]["enabled"] = False
    notifications["outage"] = {
        "enabled": True,
        "title": "Picky {soc}",
        "message": "Capacity {capacity}",
        "icon": "mdi:power-plug-off",
        "priority": "high",
    }
    seen: list[dict] = []

    async def _picky(call: ServiceCall) -> None:
        seen.append(dict(call.data))
        if "data" in call.data:
            raise HomeAssistantError("optional metadata unsupported")

    hass.services.async_register("notify", "picky_target", _picky)
    entry, _calls = await setup_monitor(
        hass,
        notify=None,
        notify_service_name="picky_target",
        extra_config={
            CONF_RUNTIME_SETTINGS: RUNTIME,
            CONF_NOTIFICATION_SETTINGS: notifications,
        },
    )
    await _open_outage(hass, freezer)
    assert len(seen) == 2
    assert "data" in seen[0]
    assert seen[1] == {"title": "Picky 85", "message": "Capacity 16 kWh"}
    assert len(history_events(hass)) == 1
    assert entry.runtime_data.ongoing is True


async def test_missing_custom_notify_service_does_not_block_detection(
    hass: HomeAssistant, freezer, caplog
) -> None:
    freezer.move_to(FROZEN_UTC)
    _set_load(hass)
    _set_soc(hass, 85)
    notifications = default_notification_settings("en")
    notifications["restore"]["enabled"] = False
    with caplog.at_level(logging.WARNING):
        entry, _calls = await setup_monitor(
            hass,
            notify=None,
            notify_service_name="absent_notify",
            extra_config={
                CONF_RUNTIME_SETTINGS: RUNTIME,
                CONF_NOTIFICATION_SETTINGS: notifications,
            },
        )
        await _open_outage(hass, freezer)
    assert entry.runtime_data.ongoing is True
    assert len(history_events(hass)) == 1
    assert any("notify.absent_notify" in record.message for record in caplog.records)


async def test_settings_websocket_roundtrip_persists_sanitized_settings(
    hass: HomeAssistant, hass_ws_client
) -> None:
    _set_load(hass)
    _set_soc(hass, 80)
    entry, _calls = await setup_monitor(hass, notify=None, register_service=False)
    ws = await hass_ws_client(hass)

    await ws.send_json_auto_id({"type": WS_TYPE_SETTINGS_GET})
    initial = await ws.receive_json()
    assert initial["success"] is True
    assert initial["result"]["grid_entity"] == GRID
    assert initial["result"]["runtime"] == {}
    assert initial["result"]["legacy_notifications"] is True
    assert initial["result"]["notifications"]["outage"]["title"] == "Power outage"

    notifications = _notifications([_threshold("low", 30), _threshold("high", 80)])
    await ws.send_json_auto_id(
        {
            "type": WS_TYPE_SETTINGS_SAVE,
            "runtime": {
                **RUNTIME,
                "profile": "deye_se_f16_c_lv",
                "modules": 3,
                "efficiency": 95,
                "efficiency_source": "default",
                "soc_source": "manual",
                "soc_value": 70,
            },
            "notifications": notifications,
        }
    )
    saved = await ws.receive_json()
    assert saved["success"] is True
    result = saved["result"]
    assert result["runtime"] == RUNTIME
    assert [item["id"] for item in result["notifications"]["soc_thresholds"]] == [
        "high",
        "low",
    ]
    assert result["legacy_notifications"] is False
    assert "profile" not in result["runtime"]
    manager = entry.runtime_data
    assert manager.runtime_settings == RUNTIME
    assert manager.notification_settings["soc_thresholds"][0]["id"] == "high"
    assert entry.options[CONF_RUNTIME_SETTINGS] == RUNTIME
    assert entry.options[CONF_NOTIFICATION_SETTINGS]["soc_thresholds"][0]["id"] == "high"

    await ws.send_json_auto_id({"type": WS_TYPE_SETTINGS_GET})
    reread = await ws.receive_json()
    assert reread["result"]["runtime"] == RUNTIME
    assert reread["result"]["notifications"] == result["notifications"]
    await ws.close()


async def test_settings_websocket_rejects_invalid_duplicate_thresholds(
    hass: HomeAssistant, hass_ws_client
) -> None:
    _set_load(hass)
    _set_soc(hass, 80)
    entry, _calls = await setup_monitor(hass, notify=None, register_service=False)
    ws = await hass_ws_client(hass)
    before = dict(entry.options)
    await ws.send_json_auto_id(
        {
            "type": WS_TYPE_SETTINGS_SAVE,
            "notifications": _notifications([_threshold("a", 50), _threshold("b", 50)]),
        }
    )
    response = await ws.receive_json()
    assert response["success"] is False
    assert response["error"]["code"] == "invalid_settings"
    assert "duplicate SOC threshold" in response["error"]["message"]
    assert entry.options == before
    assert entry.runtime_data.notification_settings is None
    await ws.close()


async def test_settings_websocket_requires_admin(hass: HomeAssistant, hass_ws_client) -> None:
    _set_load(hass)
    _set_soc(hass, 80)
    entry, _calls = await setup_monitor(hass, notify=None, register_service=False)
    from pytest_homeassistant_custom_component.common import MockUser

    user = MockUser(name="Regular user", groups=[])
    user.mock_policy({})
    user.add_to_hass(hass)
    refresh = await hass.auth.async_create_refresh_token(user, "settings-api-test")
    token = hass.auth.async_create_access_token(refresh)
    ws = await hass_ws_client(hass, access_token=token)
    await ws.send_json_auto_id({"type": WS_TYPE_SETTINGS_SAVE, "runtime": RUNTIME})
    response = await ws.receive_json()
    assert response["success"] is False
    assert response["error"]["code"] == "unauthorized"
    assert CONF_RUNTIME_SETTINGS not in entry.options
    await ws.close()


async def test_settings_websocket_changes_grid_entity_and_reloads(
    hass: HomeAssistant, hass_ws_client
) -> None:
    _set_load(hass)
    _set_soc(hass, 80)
    hass.states.async_set(GRID2, "on")
    entry, _calls = await setup_monitor(hass, notify=None, register_service=False)
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id(
        {
            "type": WS_TYPE_SETTINGS_SAVE,
            "grid_entity": GRID2,
            "runtime": RUNTIME,
        }
    )
    response = await ws.receive_json()
    assert response["success"] is True
    assert response["result"]["grid_entity"] == GRID2
    assert entry.options[CONF_GRID_ENTITY] == GRID2
    assert entry.runtime_data.grid_entity == GRID2
    assert entry.runtime_data.runtime_settings == RUNTIME

    # Invalid entity is rejected without mutating configuration.
    await ws.send_json_auto_id(
        {"type": WS_TYPE_SETTINGS_SAVE, "grid_entity": "sensor.not_a_binary_sensor"}
    )
    invalid = await ws.receive_json()
    assert invalid["success"] is False
    assert invalid["error"]["code"] == "invalid_settings"
    assert entry.options[CONF_GRID_ENTITY] == GRID2
    await ws.close()
