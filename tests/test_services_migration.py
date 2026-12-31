"""Import/export services, migration parity and diagnostics tests."""

from __future__ import annotations

import argparse
import csv
import io
import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.power_outages.const import DOMAIN, VERSION
from custom_components.power_outages.diagnostics import (
    async_get_config_entry_diagnostics,
)
from tests import legacy_reference
from tests.helpers import advance, history_events, setup_monitor

TZ = ZoneInfo("Europe/Warsaw")
FROZEN_UTC = "2026-12-30 12:00:00+00:00"

LEGACY_EVENTS = [
    {
        "id": "mig-001",
        "start": "2026-12-01T08:00:00+01:00",
        "end": "2026-12-01T08:02:00+01:00",
        "duration_seconds": 120,
        "duration_hms": "2 min 0 sek.",
        "status": "finished",
        "status_label": "zakończona",
        "start_source": "live",
        "end_source": "live",
        "note": "",
    },
    {
        "id": "mig-002",
        "start": "2026-12-29T23:55:00+01:00",
        "end": "2026-12-30T00:05:00+01:00",
        "duration_seconds": 600,
        "duration_hms": "10 min 0 sek.",
        "status": "finished",
        "status_label": "zakończona",
        "start_source": "recovered",
        "end_source": "recovered",
        "note": "legacy import",
    },
]


@pytest.fixture
def config_file(hass: HomeAssistant):
    """Create temporary files inside HA config_dir and remove them afterwards."""
    created: list[Path] = []

    def _write(name: str, text: str) -> Path:
        path = Path(hass.config.config_dir) / name
        path.write_text(text, encoding="utf-8")
        created.append(path)
        return path

    yield _write
    for path in created:
        path.unlink(missing_ok=True)


async def _import(hass: HomeAssistant, entry, payload: dict) -> dict:
    return await hass.services.async_call(
        DOMAIN,
        "import_events",
        {"entry_id": entry.entry_id, **payload},
        blocking=True,
        return_response=True,
    )


async def test_import_events_preserves_ids_and_timestamps_and_matches_legacy_stats(
    hass: HomeAssistant, freezer, tmp_path: Path
) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.language = "pl"
    entry, calls = await setup_monitor(hass)
    result = await _import(hass, entry, {"events": LEGACY_EVENTS})
    assert result == {
        "ok": True,
        "imported": 2,
        "skipped_duplicates": 0,
        "skipped_invalid": 0,
        "total_events": 2,
        "ongoing": False,
    }
    events = history_events(hass)
    assert [event["id"] for event in events] == ["mig-002", "mig-001"]
    assert events[0]["start"] == "2026-12-29T23:55:00+01:00"
    assert events[0]["end"] == "2026-12-30T00:05:00+01:00"
    assert events[0]["start_source"] == "recovered"
    assert events[0]["note"] == "legacy import"
    assert calls == []
    assert hass.states.get("sensor.power_outages_count_total").state == "2"
    assert hass.states.get("sensor.power_outages_count_month").state == "2"
    assert hass.states.get("sensor.power_outages_count_today").state == "0"
    assert hass.states.get("sensor.power_outages_time_total").state == "720"
    assert hass.states.get("sensor.power_outages_time_month").state == "720"
    assert hass.states.get("sensor.power_outages_time_today").state == "300"
    assert hass.states.get("sensor.power_outages_average_duration").state == "360"

    now = datetime.now(TZ)
    archive = tmp_path / "legacy-parity-check"
    archive.mkdir()
    (archive / "events.json").write_text(json.dumps(LEGACY_EVENTS), encoding="utf-8")
    legacy = legacy_reference.cmd_stats(archive, argparse.Namespace(limit=25), TZ)
    history = hass.states.get("sensor.power_outages_history")
    attrs = history.attributes
    for key in (
        "total_events",
        "total_seconds",
        "total_hms",
        "ongoing",
        "ongoing_start",
        "ongoing_seconds",
        "last_start",
        "last_end",
        "last_seconds",
        "last_hms",
        "last_status",
        "month_count",
        "month_seconds",
        "month_hms",
        "year_count",
        "year_seconds",
        "year_hms",
        "avg_seconds",
        "avg_hms",
    ):
        assert attrs[key] == legacy[key], f"{key} differs from legacy"
    assert attrs["uptime"]["today"] == legacy["uptime"]["today"]
    assert attrs["uptime"]["month"] == legacy["uptime"]["month"]
    assert attrs["uptime"]["year"] == legacy["uptime"]["year"]
    assert now.tzinfo is not None


async def test_import_from_config_file_is_idempotent(
    hass: HomeAssistant, freezer, config_file
) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.language = "en"
    entry, _calls = await setup_monitor(hass)
    legacy_file = config_file("legacy_outages.json", json.dumps(LEGACY_EVENTS, ensure_ascii=False))

    first = await _import(hass, entry, {"path": "legacy_outages.json"})
    assert first["imported"] == 2
    assert first["total_events"] == 2
    second = await _import(hass, entry, {"path": str(legacy_file)})
    assert second["imported"] == 0
    assert second["skipped_duplicates"] == 2
    assert second["total_events"] == 2
    assert len(history_events(hass)) == 2

    modified = dict(
        LEGACY_EVENTS[0], start="2026-12-02T08:00:00+01:00", end="2026-12-02T08:03:00+01:00"
    )
    same_start_new_id = dict(
        LEGACY_EVENTS[0],
        id="mig-new",
        start="2026-12-01T08:00:00+01:00",
        end="2026-12-01T08:04:00+01:00",
    )
    new_event = dict(
        LEGACY_EVENTS[0],
        id="mig-003",
        start="2026-12-10T10:00:00+01:00",
        end="2026-12-10T10:01:00+01:00",
    )
    third = await _import(
        hass,
        entry,
        {"events": [modified, same_start_new_id, new_event]},
    )
    assert third["imported"] == 1
    assert third["skipped_duplicates"] == 2
    assert third["total_events"] == 3
    assert "mig-003" in [event["id"] for event in history_events(hass)]


async def test_import_accepts_object_with_events_list_and_reports_invalid(
    hass: HomeAssistant, freezer, config_file
) -> None:
    freezer.move_to(FROZEN_UTC)
    entry, _calls = await setup_monitor(hass)
    config_file("wrapped.json", json.dumps({"events": LEGACY_EVENTS[:1]}))
    wrapped = await _import(hass, entry, {"path": "wrapped.json"})
    assert wrapped["imported"] == 1

    invalid_records = [{"id": f"bad-{i}", "start": "nope"} for i in range(25)]
    result = await _import(
        hass,
        entry,
        {
            "events": invalid_records
            + [
                {
                    "id": "ok-1",
                    "start": "2026-12-28T10:00:00+01:00",
                    "end": "2026-12-28T10:01:00+01:00",
                }
            ]
        },
    )
    assert result["imported"] == 1
    assert result["skipped_invalid"] == 25
    assert len(result["errors"]) == 20
    assert result["total_events"] == 2
    assert all("bad-" not in event["id"] for event in history_events(hass))


async def test_import_path_is_confined_to_config_directory(
    hass: HomeAssistant, freezer, config_file
) -> None:
    freezer.move_to(FROZEN_UTC)
    entry, _calls = await setup_monitor(hass)
    with pytest.raises(ServiceValidationError):
        await _import(hass, entry, {"path": "/etc/hosts"})
    with pytest.raises(ServiceValidationError):
        await _import(hass, entry, {"path": "../outside.json"})
    with pytest.raises(HomeAssistantError):
        await _import(hass, entry, {"path": "missing.json"})
    config_file("broken.json", "{not json")
    with pytest.raises(HomeAssistantError):
        await _import(hass, entry, {"path": "broken.json"})
    config_file("wrong-shape.json", json.dumps({"other": []}))
    with pytest.raises(HomeAssistantError):
        await _import(hass, entry, {"path": "wrong-shape.json"})
    with pytest.raises(ServiceValidationError):
        await _import(hass, entry, {})
    with pytest.raises(ServiceValidationError):
        await _import(hass, entry, {"events": LEGACY_EVENTS, "path": "legacy.json"})


async def test_export_events_json_and_csv_match_legacy(
    hass: HomeAssistant, freezer, tmp_path: Path
) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.time_zone = "Europe/Warsaw"
    entry, _calls = await setup_monitor(hass)
    await _import(hass, entry, {"events": LEGACY_EVENTS})
    exported_json = await hass.services.async_call(
        DOMAIN,
        "export_events",
        {"entry_id": entry.entry_id, "format": "json"},
        blocking=True,
        return_response=True,
    )
    assert exported_json["format"] == "json"
    assert exported_json["count"] == 2
    assert json.loads(exported_json["content"]) == LEGACY_EVENTS

    exported_csv = await hass.services.async_call(
        DOMAIN,
        "export_events",
        {"entry_id": entry.entry_id, "format": "csv"},
        blocking=True,
        return_response=True,
    )
    rows = list(csv.DictReader(io.StringIO(exported_csv["content"])))
    assert len(rows) == 2
    assert list(rows[0].keys()) == legacy_reference.CSV_FIELDS

    reference = tmp_path / "csv-parity"
    reference.mkdir()
    (reference / "events.json").write_text(json.dumps(LEGACY_EVENTS), encoding="utf-8")
    legacy_reference.save_events(reference, [dict(event) for event in LEGACY_EVENTS], TZ)
    legacy_rows = list(
        csv.DictReader(io.StringIO((reference / "events.csv").read_text("utf-8-sig")))
    )
    assert rows == legacy_rows


async def test_export_import_roundtrip_into_second_entry(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN_UTC)
    entry_a, _ = await setup_monitor(hass)
    await _import(hass, entry_a, {"events": LEGACY_EVENTS})
    exported = await hass.services.async_call(
        DOMAIN,
        "export_events",
        {"entry_id": entry_a.entry_id},
        blocking=True,
        return_response=True,
    )
    records = json.loads(exported["content"])

    hass.states.async_set("binary_sensor.second_grid", "on")
    entry_b = MockConfigEntry(
        domain=DOMAIN,
        title="Power Outages",
        data={
            "grid_entity": "binary_sensor.second_grid",
            "backup_entity": "",
            "notify_service": "",
        },
        unique_id="binary_sensor.second_grid",
    )
    entry_b.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry_b.entry_id)
    await hass.async_block_till_done()
    result = await _import(hass, entry_b, {"events": records})
    assert result["imported"] == 2
    assert result["total_events"] == 2
    # Both entries keep independent archives; first entry remains untouched.
    assert len(entry_a.runtime_data.events) == 2
    assert len(entry_b.runtime_data.events) == 2
    assert entry_a.runtime_data is not entry_b.runtime_data


async def test_imported_ongoing_event_continues_counting(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN_UTC)
    hass.config.language = "pl"
    entry, _calls = await setup_monitor(hass)
    ongoing = dict(
        LEGACY_EVENTS[0],
        id="mig-open",
        end=None,
        status="ongoing",
        start="2026-12-30T12:56:00+01:00",
    )
    result = await _import(hass, entry, {"events": [ongoing]})
    assert result["ongoing"] is True
    assert hass.states.get("binary_sensor.power_outages_ongoing").state == "on"
    assert hass.states.get("sensor.power_outages_current_duration").state == "240"
    await advance(hass, freezer, 5)
    assert hass.states.get("sensor.power_outages_current_duration").state == "245"


async def test_imported_history_survives_reload_and_diagnostics(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN_UTC)
    entry, _calls = await setup_monitor(hass)
    await _import(hass, entry, {"events": LEGACY_EVENTS})
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert [event["id"] for event in history_events(hass)] == ["mig-002", "mig-001"]

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["domain"] == DOMAIN
    assert diagnostics["version"] == VERSION
    assert diagnostics["entry"]["entry_id"] == entry.entry_id
    assert diagnostics["runtime"]["loaded"] is True
    assert diagnostics["runtime"]["grid_state"] == "on"
    assert diagnostics["runtime"]["power_source"] == "grid"
    assert diagnostics["runtime"]["battery_runtime"]["status"] == "disabled"
    assert diagnostics["runtime"]["battery_runtime"]["mode"] == "disabled"
    assert diagnostics["runtime"]["battery_runtime"]["enabled"] is False
    assert diagnostics["runtime"]["battery_runtime"]["value"] is None
    assert diagnostics["config"]["grid_entity"] == "binary_sensor.synthetic_grid"
    assert diagnostics["config"]["backup_entity"] == "binary_sensor.synthetic_backup"
    assert diagnostics["config"]["notify_service"] == "mobile_app_synthetic"
    assert diagnostics["config"]["battery_runtime"]["source"] == "none"
    assert [event["id"] for event in diagnostics["events"]] == ["mig-001", "mig-002"]
    assert diagnostics["stats"]["total_events"] == 2
    assert diagnostics["stats"]["total_seconds"] == 720
    assert diagnostics["stats"]["uptime"]["available"] is True
    assert timedelta(seconds=0) == timedelta(0)
