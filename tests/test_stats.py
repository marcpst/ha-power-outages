"""Pure statistics, formatting and parity tests with synthetic data."""

from __future__ import annotations

import argparse
import csv
import io
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from custom_components.power_outages import stats
from tests import legacy_reference

TZ = ZoneInfo("Europe/Warsaw")
FROZEN_UTC = "2026-12-30 12:34:56+00:00"

SYNTHETIC_EVENTS = [
    {
        "id": "synthetic-e1",
        "start": "2026-12-30T10:00:00+01:00",
        "end": "2026-12-30T10:12:30+01:00",
        "duration_seconds": 750,
        "duration_hms": "12 min 30 sek.",
        "status": "finished",
        "status_label": "zakończona",
        "start_source": "live",
        "end_source": "live",
        "note": "",
    },
    {
        "id": "synthetic-e2",
        "start": "2026-12-29T23:50:00+01:00",
        "end": "2026-12-30T00:05:00+01:00",
        "duration_seconds": 900,
        "duration_hms": "15 min 0 sek.",
        "status": "finished",
        "status_label": "zakończona",
        "start_source": "live",
        "end_source": "live",
        "note": "midnight",
    },
    {
        "id": "synthetic-e3",
        "start": "2026-12-05T08:00:00+01:00",
        "end": "2026-12-05T08:00:45+01:00",
        "duration_seconds": 45,
        "duration_hms": "45 sek.",
        "status": "finished",
        "status_label": "zakończona",
        "start_source": "recovered",
        "end_source": "recovered",
        "note": "",
    },
    {
        "id": "synthetic-e4",
        "start": "2026-03-01T12:00:00+01:00",
        "end": "2026-03-01T12:10:00+01:00",
        "duration_seconds": 600,
        "duration_hms": "10 min 0 sek.",
        "status": "finished",
        "status_label": "zakończona",
        "start_source": "live",
        "end_source": "live",
        "note": "",
    },
    {
        "id": "synthetic-e5",
        "start": "2026-12-30T13:20:00+01:00",
        "end": None,
        "duration_seconds": None,
        "duration_hms": None,
        "status": "ongoing",
        "status_label": "trwająca",
        "start_source": "live",
        "end_source": None,
        "note": "",
    },
]

LEGACY_KEYS = (
    "total_events",
    "total_seconds",
    "total_hms",
    "ongoing",
    "ongoing_start",
    "ongoing_start_local",
    "ongoing_seconds",
    "ongoing_hms",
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
    "last_events",
    "uptime",
)


@pytest.mark.parametrize(
    ("events", "label"),
    [
        (SYNTHETIC_EVENTS, "mixed full archive"),
        ([], "empty archive"),
        ([SYNTHETIC_EVENTS[0]], "single finished event"),
        ([SYNTHETIC_EVENTS[2], SYNTHETIC_EVENTS[1]], "unsorted events"),
        ([SYNTHETIC_EVENTS[4]], "only an ongoing event"),
    ],
)
def test_build_stats_matches_legacy_script(
    freezer, tmp_path: Path, events: list[dict], label: str
) -> None:
    """Every legacy field must equal the reference script output."""
    del label
    freezer.move_to(FROZEN_UTC)
    now = datetime.now(TZ)
    reference = tmp_path / "archive"
    reference.mkdir()
    (reference / "events.json").write_text(json.dumps(events), encoding="utf-8")
    legacy = legacy_reference.cmd_stats(reference, argparse.Namespace(limit=25), TZ)
    current = stats.build_stats(events, now, TZ, limit=25, language="pl")

    for key in LEGACY_KEYS:
        assert current[key] == legacy[key], f"field {key} differs from legacy output"


def test_build_stats_today_totals_and_identifiers(freezer) -> None:
    freezer.move_to(FROZEN_UTC)
    now = datetime.now(TZ)
    result = stats.build_stats(SYNTHETIC_EVENTS, now, TZ, language="pl")
    assert result["ok"] is True
    assert result["total_events"] == 5
    assert result["total_seconds"] == 3191
    assert result["total_hms"] == "53 min 11 sek."
    assert result["ongoing"] is True
    assert result["ongoing_start"] == "2026-12-30T13:20:00+01:00"
    assert result["ongoing_start_local"] == "2026-12-30 13:20:00"
    assert result["ongoing_seconds"] == 896
    assert result["ongoing_hms"] == "14 min 56 sek."
    assert result["today_count"] == 2
    assert result["today_seconds"] == 1946
    assert result["today_hms"] == "32 min 26 sek."
    assert result["month_count"] == 4
    assert result["month_seconds"] == 2591
    assert result["year_count"] == 5
    assert result["year_seconds"] == 3191
    assert result["avg_seconds"] == 573
    assert result["finished_count"] == 4
    assert result["last_status"] == "trwająca"
    assert result["last_status_code"] == "ongoing"
    assert result["last_start"] == "2026-12-30T13:20:00+01:00"
    assert result["last_end"] is None
    assert result["last_seconds"] == 896
    assert len(result["last_events"]) == 5
    assert result["last_events"][0]["id"] == "synthetic-e5"
    assert result["last_events"][0]["status"] == "ongoing"
    assert result["last_events"][0]["end_local"] == ""
    assert result["last_events"][1]["status"] == "finished"
    today = result["uptime"]["today"]
    assert today["count"] == 2
    assert today["outage_seconds"] == 1946
    assert today["outage_hms"] == "32 min 26 s"
    assert today["uptime_pct"] == pytest.approx(96.02, abs=0.01)
    assert today["uptime_text"].endswith("%")
    assert "," in today["uptime_text"]


def test_english_language_changes_only_labels() -> None:
    now = datetime(2026, 12, 30, 13, 34, 56, tzinfo=TZ)
    polish = stats.build_stats(SYNTHETIC_EVENTS, now, TZ, language="pl")
    english = stats.build_stats(SYNTHETIC_EVENTS, now, TZ, language="en")
    for key in ("total_seconds", "month_seconds", "year_seconds", "today_seconds"):
        assert polish[key] == english[key]
    assert english["last_status"] == "ongoing"
    assert english["last_events"][1]["status_label"] == "finished"
    assert english["last_events"][0]["status_label"] == "ongoing"
    assert english["uptime"]["today"]["uptime_pct"] == polish["uptime"]["today"]["uptime_pct"]


def test_empty_archive_reports_full_uptime() -> None:
    now = datetime(2026, 12, 30, 13, 0, 0, tzinfo=TZ)
    result = stats.build_stats([], now, TZ, language="en")
    assert result["ok"] is True
    assert result["total_events"] == 0
    assert result["last_status"] == "none"
    assert result["last_status_code"] == "none"
    assert result["last_start"] is None
    assert result["last_end"] is None
    assert result["avg_seconds"] == 0
    assert result["uptime"]["today"]["uptime_pct"] == 100.0
    assert result["uptime"]["year"]["uptime_text"] == "100,00%"


def test_invalid_records_are_reported_not_hidden() -> None:
    now = datetime(2026, 12, 30, 13, 0, 0, tzinfo=TZ)
    events = [
        SYNTHETIC_EVENTS[0],
        {"id": "bad-missing-start", "start": None, "end": None},
        {"id": "bad-start", "start": "not-a-date"},
        {"id": "bad-end", "start": "2026-12-30T10:00:00+01:00", "end": "nope"},
        {
            "id": "bad-order",
            "start": "2026-12-30T11:00:00+01:00",
            "end": "2026-12-30T10:00:00+01:00",
        },
        {"id": "future", "start": "2026-12-31T10:00:00+01:00", "end": "2026-12-31T10:05:00+01:00"},
        "not-a-dict",
    ]
    result = stats.build_stats(events, now, TZ, language="pl")
    uptime = result["uptime"]
    assert uptime["available"] is True
    assert uptime["invalid_events"] == 6
    assert uptime["warnings"] == ["Pominięto 6 błędnych rekordów archiwum."]
    assert result["total_events"] == 7
    assert result["total_seconds"] == 750
    assert result["today_seconds"] == 750
    english = stats.build_uptime_stats(events, now, TZ, language="en")
    assert english["warnings"] == ["Skipped 6 invalid archive records."]


def test_archive_with_only_invalid_records_refuses_full_uptime() -> None:
    now = datetime(2026, 12, 30, 13, 0, 0, tzinfo=TZ)
    events = [{"id": "bad", "start": "garbage", "end": None}]
    result = stats.build_stats(events, now, TZ)
    assert result["ok"] is False
    assert result["uptime"]["available"] is False
    assert result["uptime"]["error"] == (
        "No valid events in archive; refusing to report 100% uptime"
    )
    assert result["uptime"]["today"] is None


def test_empty_stats_shape() -> None:
    result = stats.empty_stats("boom", "en")
    assert result["ok"] is False
    assert result["error"] == "boom"
    assert result["last_status"] == "none"
    assert result["uptime"]["available"] is False
    assert result["last_events"] == []


@pytest.mark.parametrize(
    ("seconds", "hms", "compact"),
    [
        (0, "0 sek.", "0 min"),
        (45, "45 sek.", "0 min 45 s"),
        (90, "1 min 30 sek.", "1 min 30 s"),
        (3600, "1 godz. 0 min 0 sek.", "1 godz. 0 min"),
        (3661, "1 godz. 1 min 1 sek.", "1 godz. 1 min 1 s"),
        (86400 + 59, "24 godz. 0 min 59 sek.", "24 godz. 0 min 59 s"),
        (-5, "0 sek.", "0 min"),
    ],
)
def test_duration_formatters(seconds: int, hms: str, compact: str) -> None:
    assert stats.format_hms(seconds) == hms
    assert stats.format_uptime_duration(seconds) == compact


def test_notification_duration_formatter_follows_language() -> None:
    assert stats.format_duration_notification(90, "pl") == "1 min 30 sek."
    assert stats.format_duration_notification(90, "en") == "1 min 30 s"
    assert stats.format_duration_notification(3661, "en") == "1 h 1 min 1 s"
    assert stats.format_duration_notification(0, "en") == "0 s"


def test_parse_ts_accepts_unix_iso_and_naive() -> None:
    now = datetime(2026, 12, 30, 13, 0, 0, tzinfo=TZ)
    assert stats.parse_ts("2026-12-30T12:00:00Z", TZ).isoformat() == "2026-12-30T12:00:00+00:00"
    assert stats.parse_ts("2026-12-30 12:00:00", TZ).isoformat() == "2026-12-30T12:00:00+01:00"
    assert stats.parse_ts(None, TZ, now) is now
    assert int(stats.parse_ts("1798632000", TZ).timestamp()) == 1798632000


def test_make_and_finish_event_matches_legacy_rules() -> None:
    started = datetime(2026, 12, 30, 13, 0, 0, tzinfo=TZ)
    event = stats.make_event(started, "live", "initial", event_id="fixed-id")
    assert event == {
        "id": "fixed-id",
        "start": "2026-12-30T13:00:00+01:00",
        "end": None,
        "duration_seconds": None,
        "duration_hms": None,
        "status": "ongoing",
        "status_label": "trwająca",
        "start_source": "live",
        "end_source": None,
        "note": "initial",
    }
    ended = datetime(2026, 12, 30, 13, 2, 5, tzinfo=TZ)
    stats.finish_event(event, ended, "live", note="manual close", tz=TZ)
    assert event["end"] == "2026-12-30T13:02:05+01:00"
    assert event["duration_seconds"] == 125
    assert event["duration_hms"] == "2 min 5 sek."
    assert event["status"] == "finished"
    assert event["status_label"] == "zakończona"
    assert event["end_source"] == "live"
    assert event["note"] == "initial | manual close"

    broken = stats.make_event(started, "manual", event_id="broken")
    stats.finish_event(broken, started.replace(hour=12, minute=59), "manual", tz=TZ)
    assert broken["duration_seconds"] == 0
    assert broken["note"] == "end_before_start"


def test_normalize_import_event_preserves_identity_and_timestamps() -> None:
    record = {
        "id": "legacy-001",
        "start": "2026-12-18T17:15:37+01:00",
        "end": "2026-12-18T17:17:07+01:00",
        "duration_seconds": 90,
        "duration_hms": "1 min 30 sek.",
        "status": "finished",
        "status_label": "zakończona",
        "start_source": "live",
        "end_source": "live",
        "note": "",
    }
    event = stats.normalize_import_event(record, TZ)
    assert event["id"] == "legacy-001"
    assert event["start"] == record["start"]
    assert event["end"] == record["end"]
    assert event["duration_seconds"] == 90
    assert event["duration_hms"] == "1 min 30 sek."
    assert event["status"] == "finished"
    assert event["end_source"] == "live"

    ongoing = dict(record, id="legacy-002", end=None, status="ongoing")
    normalized = stats.normalize_import_event(ongoing, TZ)
    assert normalized["end"] is None
    assert normalized["status"] == "ongoing"
    assert normalized["duration_seconds"] is None
    assert normalized["end_source"] is None


@pytest.mark.parametrize(
    "record",
    [
        None,
        [],
        {"start": "2026-12-18T17:15:37+01:00"},
        {"id": "x"},
        {"id": "x", "start": "bad"},
        {"id": "x", "start": "2026-12-18T17:15:37+01:00", "end": "bad"},
        {"id": "x", "start": "2026-12-18T17:15:37+01:00", "end": "2026-12-18T17:00:00+01:00"},
    ],
)
def test_normalize_import_event_rejects_invalid_records(record) -> None:
    with pytest.raises(ValueError):
        stats.normalize_import_event(record, TZ)


def test_events_to_csv_matches_legacy_columns(freezer, tmp_path: Path) -> None:
    freezer.move_to(FROZEN_UTC)
    now = datetime.now(TZ)
    content = stats.events_to_csv(SYNTHETIC_EVENTS, now, TZ)
    reader = csv.DictReader(io.StringIO(content))
    assert reader.fieldnames == legacy_reference.CSV_FIELDS
    rows = list(reader)
    assert len(rows) == 5
    assert [row["id"] for row in rows] == [
        "synthetic-e4",
        "synthetic-e3",
        "synthetic-e2",
        "synthetic-e1",
        "synthetic-e5",
    ]
    assert rows[3]["status"] == "zakończona"
    assert rows[3]["duration_seconds"] == "750"
    assert rows[4]["status"] == "trwająca"
    assert rows[4]["end"] == ""
    assert rows[4]["duration_seconds"] == "896"
    assert rows[4]["duration_hms"] == "14 min 56 sek."

    freezer.move_to(FROZEN_UTC)
    now = datetime.now(TZ)
    reference = tmp_path / "csv-reference"
    reference.mkdir()
    (reference / "events.json").write_text(json.dumps(SYNTHETIC_EVENTS), encoding="utf-8")
    legacy_reference.save_events(reference, [dict(e) for e in SYNTHETIC_EVENTS], TZ)
    legacy_rows = list(
        csv.DictReader(io.StringIO((reference / "events.csv").read_text("utf-8-sig")))
    )
    assert rows == legacy_rows
    assert now.tzinfo is not None
