"""Pure outage archive calculations and formatting helpers.

This module intentionally has no Home Assistant imports so it can be tested
with the standard library and compared directly against the legacy archive
script. Event records use the same JSON schema as the original archive.
"""

from __future__ import annotations

import csv
import io
import uuid
from datetime import UTC, datetime, timedelta, tzinfo
from typing import Any

CSV_FIELDS = [
    "id",
    "start",
    "end",
    "duration_seconds",
    "duration_hms",
    "status",
    "start_source",
    "end_source",
    "note",
]

_MISSING = (None, "", "unknown", "unavailable")
_UTC = UTC


def parse_ts(value: Any, tz: tzinfo, now: datetime | None = None) -> datetime:
    """Parse a Unix timestamp or ISO 8601 value; naive values use the HA timezone."""
    if not value:
        return now if now is not None else datetime.now(tz)
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=tz)
    text = str(value).strip()
    try:
        return datetime.fromtimestamp(float(text), tz)
    except ValueError:
        pass
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=tz)
    return parsed


def to_iso(value: datetime) -> str:
    return value.isoformat(timespec="seconds")


def format_local(value: datetime, tz: tzinfo) -> str:
    return value.astimezone(tz).strftime("%Y-%m-%d %H:%M:%S")


def format_clock(value: datetime, tz: tzinfo) -> str:
    return value.astimezone(tz).strftime("%H:%M:%S")


def format_hms(seconds: float | int) -> str:
    """Format a duration with the historical ``godz. / min / sek.`` labels."""
    seconds = max(0, int(seconds))
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    parts: list[str] = []
    if hours:
        parts.append(f"{hours} godz.")
    if minutes or hours:
        parts.append(f"{minutes} min")
    parts.append(f"{secs} sek.")
    return " ".join(parts)


def format_uptime_duration(seconds: float | int) -> str:
    """Compact duration for uptime tables: 0 min, 5 min 12 s, 1 godz. 25 min."""
    seconds = max(0, int(round(seconds)))
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        if secs:
            return f"{hours} godz. {minutes} min {secs} s"
        return f"{hours} godz. {minutes} min"
    if minutes:
        if secs:
            return f"{minutes} min {secs} s"
        return f"{minutes} min"
    if secs:
        return f"0 min {secs} s"
    return "0 min"


def format_duration_notification(seconds: float | int, language: str = "en") -> str:
    """Format outage duration for push notifications.

    Only the exact language value ``pl`` selects Polish; every other value
    (including missing or regional tags) uses English units.
    """
    if language == "pl":
        return format_hms(seconds)
    seconds = max(0, int(seconds))
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    parts: list[str] = []
    if hours:
        parts.append(f"{hours} h")
    if minutes or hours:
        parts.append(f"{minutes} min")
    parts.append(f"{secs} s")
    return " ".join(parts)


def open_events(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [event for event in events if not event.get("end")]


def _event_start(event: dict[str, Any], tz: tzinfo) -> datetime:
    return parse_ts(event.get("start"), tz)


def _event_end(event: dict[str, Any], tz: tzinfo, now: datetime) -> datetime:
    return parse_ts(event.get("end"), tz) if event.get("end") else now


def event_duration(event: dict[str, Any], tz: tzinfo, now: datetime) -> int:
    start = _event_start(event, tz)
    end = _event_end(event, tz, now)
    return max(0, int((end - start).total_seconds()))


def _is_valid_event(event: Any, tz: tzinfo, now: datetime) -> bool:
    if not isinstance(event, dict):
        return False
    start_raw = event.get("start")
    if start_raw in _MISSING:
        return False
    try:
        start = parse_ts(start_raw, tz, now)
    except (TypeError, ValueError, OverflowError):
        return False
    if start > now:
        return False
    end_raw = event.get("end")
    if end_raw in _MISSING:
        return True
    try:
        end = parse_ts(end_raw, tz, now)
    except (TypeError, ValueError, OverflowError):
        return False
    return end >= start


def _empty_uptime(error: str) -> dict[str, Any]:
    return {
        "available": False,
        "error": error,
        "invalid_events": None,
        "warnings": [],
        "today": None,
        "month": None,
        "year": None,
    }


def build_uptime_stats(
    events: Any,
    now: datetime,
    tz: tzinfo,
    archive_error: str | None = None,
    language: str = "pl",
) -> dict[str, Any]:
    """Calculate uptime for today, the current month and the current year."""
    if archive_error:
        return _empty_uptime(archive_error)
    if not isinstance(events, list):
        return _empty_uptime("events.json does not contain a JSON list")

    now_ts = now.timestamp()
    valid: list[tuple[float, float]] = []
    invalid = 0
    for event in events:
        if not isinstance(event, dict):
            invalid += 1
            continue
        start_raw = event.get("start")
        if start_raw in _MISSING:
            invalid += 1
            continue
        try:
            start = parse_ts(start_raw, tz, now)
        except (TypeError, ValueError, OverflowError):
            invalid += 1
            continue
        end_raw = event.get("end")
        ongoing = end_raw in _MISSING
        if ongoing:
            end = now
        else:
            try:
                end = parse_ts(end_raw, tz, now)
            except (TypeError, ValueError, OverflowError):
                invalid += 1
                continue
        start_ts = start.timestamp()
        end_ts = end.timestamp()
        if end_ts < start_ts or start_ts > now_ts:
            invalid += 1
            continue
        if end_ts > now_ts:
            end_ts = now_ts
        if end_ts <= start_ts:
            invalid += 1
            continue
        valid.append((start_ts, end_ts))

    if events and not valid:
        return _empty_uptime("No valid events in archive; refusing to report 100% uptime")

    polish = (language or "pl").lower().startswith("pl")
    warnings: list[str] = []
    if invalid:
        if polish:
            warnings.append(f"Pominięto {invalid} błędnych rekordów archiwum.")
        else:
            warnings.append(f"Skipped {invalid} invalid archive records.")

    period_starts = [
        ("today", now.replace(hour=0, minute=0, second=0, microsecond=0)),
        ("month", now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)),
        (
            "year",
            now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0),
        ),
    ]
    result: dict[str, Any] = {
        "available": True,
        "error": None,
        "generated_at": to_iso(now),
        "invalid_events": invalid,
        "warnings": warnings,
    }

    for key, period_start in period_starts:
        period_start_ts = period_start.timestamp()
        period_seconds = int(round(now_ts - period_start_ts))
        if period_seconds <= 0:
            return _empty_uptime(f"Invalid period range for {key}")

        intervals: list[tuple[float, float]] = []
        for start_ts, end_ts in valid:
            clipped_start = max(start_ts, period_start_ts)
            clipped_end = min(end_ts, now_ts)
            if clipped_end > clipped_start:
                intervals.append((clipped_start, clipped_end))
        intervals.sort(key=lambda item: item[0])

        merged: list[list[float]] = []
        for start_ts, end_ts in intervals:
            if not merged or start_ts > merged[-1][1]:
                merged.append([start_ts, end_ts])
            elif end_ts > merged[-1][1]:
                merged[-1][1] = end_ts

        outage_seconds = int(round(sum(end_ts - start_ts for start_ts, end_ts in merged)))
        if outage_seconds > period_seconds:
            outage_seconds = period_seconds
            if polish:
                warnings.append(f"{key}: czas awarii przekroczył długość okresu; przycięto.")
            else:
                warnings.append(f"{key}: outage time exceeded the period length; truncated.")

        uptime_pct = round((period_seconds - outage_seconds) / period_seconds * 100, 2)
        count = sum(1 for start_ts, _ in valid if period_start_ts <= start_ts < now_ts)
        result[key] = {
            "start": to_iso(period_start),
            "end": to_iso(now),
            "period_seconds": period_seconds,
            "outage_seconds": outage_seconds,
            "outage_hms": format_uptime_duration(outage_seconds),
            "uptime_pct": uptime_pct,
            "uptime_text": f"{uptime_pct:.2f}%".replace(".", ","),
            "count": count,
        }

    return result


def empty_stats(error: str, language: str = "pl") -> dict[str, Any]:
    polish = (language or "pl").lower().startswith("pl")
    zero = format_hms(0)
    return {
        "ok": False,
        "error": error,
        "generated_at": None,
        "uptime": _empty_uptime(error),
        "total_events": 0,
        "total_seconds": 0,
        "total_hms": zero,
        "ongoing": False,
        "ongoing_start": None,
        "ongoing_start_local": "",
        "ongoing_seconds": 0,
        "ongoing_hms": zero,
        "today_count": 0,
        "today_seconds": 0,
        "today_hms": zero,
        "last_start": None,
        "last_end": None,
        "last_seconds": 0,
        "last_hms": zero,
        "last_status": "brak" if polish else "none",
        "last_status_code": "none",
        "month_count": 0,
        "month_seconds": 0,
        "month_hms": zero,
        "year_count": 0,
        "year_seconds": 0,
        "year_hms": zero,
        "avg_seconds": 0,
        "avg_hms": zero,
        "finished_count": 0,
        "last_events": [],
    }


def build_stats(
    events: list[dict[str, Any]],
    now: datetime,
    tz: tzinfo,
    limit: int = 10,
    archive_error: str | None = None,
    language: str = "pl",
) -> dict[str, Any]:
    """Build the full statistics snapshot (legacy fields plus today's totals)."""
    if archive_error:
        return empty_stats(archive_error, language)
    polish = (language or "pl").lower().startswith("pl")
    all_events = events if isinstance(events, list) else []
    valid_events = [event for event in all_events if _is_valid_event(event, tz, now)]
    try:
        return _build_stats_valid(all_events, valid_events, now, tz, limit, language)
    except (TypeError, ValueError, KeyError, OverflowError) as err:
        return empty_stats(str(err), language if polish else "en")


def _build_stats_valid(
    all_events: list[Any],
    events: list[dict[str, Any]],
    now: datetime,
    tz: tzinfo,
    limit: int,
    language: str,
) -> dict[str, Any]:
    polish = (language or "pl").lower().startswith("pl")
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    next_day = today_start + timedelta(days=1)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    next_month = (month_start + timedelta(days=32)).replace(day=1)
    year_start = month_start.replace(month=1, day=1)
    next_year = year_start.replace(year=year_start.year + 1)

    def overlap(event: dict[str, Any], period_start: datetime, period_end: datetime) -> int:
        start = _event_start(event, tz)
        end = _event_end(event, tz, now)
        clipped_start = max(start, period_start)
        clipped_end = min(end, period_end)
        return max(0, int((clipped_end - clipped_start).total_seconds()))

    today_seconds = sum(overlap(event, today_start, next_day) for event in events)
    month_seconds = sum(overlap(event, month_start, next_month) for event in events)
    year_seconds = sum(overlap(event, year_start, next_year) for event in events)
    total_seconds = sum(event_duration(event, tz, now) for event in events)
    finished = [event for event in events if event.get("end")]
    finished_durations = [event_duration(event, tz, now) for event in finished]
    avg_seconds = (
        int(sum(finished_durations) / len(finished_durations)) if finished_durations else 0
    )
    today_count = sum(1 for event in events if today_start <= _event_start(event, tz) < next_day)
    month_count = sum(1 for event in events if month_start <= _event_start(event, tz) < next_month)
    year_count = sum(1 for event in events if year_start <= _event_start(event, tz) < next_year)

    pending = open_events(events)
    pending.sort(key=lambda item: _event_start(item, tz))
    ongoing = bool(pending)
    ongoing_event = pending[0] if pending else None
    ongoing_start = _event_start(ongoing_event, tz) if ongoing_event is not None else None
    ongoing_seconds = event_duration(ongoing_event, tz, now) if ongoing_event is not None else 0

    by_start = sorted(events, key=lambda item: _event_start(item, tz), reverse=True)
    last_event = by_start[0] if by_start else None
    last_start = _event_start(last_event, tz) if last_event is not None else None
    last_end = (
        _event_end(last_event, tz, now)
        if last_event is not None and last_event.get("end")
        else None
    )
    last_seconds = event_duration(last_event, tz, now) if last_event is not None else 0
    if last_event is None:
        last_status = "brak" if polish else "none"
        last_status_code = "none"
    elif not last_event.get("end"):
        last_status = "trwająca" if polish else "ongoing"
        last_status_code = "ongoing"
    else:
        last_status = "zakończona" if polish else "finished"
        last_status_code = "finished"

    last_events: list[dict[str, Any]] = []
    for event in by_start[: max(1, int(limit))]:
        start = _event_start(event, tz)
        end = _event_end(event, tz, now) if event.get("end") else None
        duration = event_duration(event, tz, now)
        last_events.append(
            {
                "id": event.get("id", ""),
                "start": event.get("start"),
                "end": event.get("end"),
                "start_local": format_local(start, tz),
                "end_local": format_local(end, tz) if end else "",
                "duration_seconds": duration,
                "duration_hms": format_hms(duration),
                "status": "ongoing" if not end else "finished",
                "status_label": (
                    ("trwająca" if polish else "ongoing")
                    if not end
                    else ("zakończona" if polish else "finished")
                ),
                "start_source": event.get("start_source", "") or "",
                "end_source": event.get("end_source", "") or "",
                "note": event.get("note", "") or "",
            }
        )

    uptime = build_uptime_stats(all_events, now, tz, None, language)
    return {
        "ok": bool(uptime.get("available")),
        "error": uptime.get("error"),
        "generated_at": to_iso(now),
        "uptime": uptime,
        "total_events": len(all_events),
        "total_seconds": total_seconds,
        "total_hms": format_hms(total_seconds),
        "ongoing": ongoing,
        "ongoing_start": to_iso(ongoing_start) if ongoing_start else None,
        "ongoing_start_local": (format_local(ongoing_start, tz) if ongoing_start else ""),
        "ongoing_seconds": ongoing_seconds,
        "ongoing_hms": format_hms(ongoing_seconds),
        "today_count": today_count,
        "today_seconds": today_seconds,
        "today_hms": format_hms(today_seconds),
        "last_start": to_iso(last_start) if last_start else None,
        "last_end": to_iso(last_end) if last_end else None,
        "last_seconds": last_seconds,
        "last_hms": format_hms(last_seconds),
        "last_status": last_status,
        "last_status_code": last_status_code,
        "month_count": month_count,
        "month_seconds": month_seconds,
        "month_hms": format_hms(month_seconds),
        "year_count": year_count,
        "year_seconds": year_seconds,
        "year_hms": format_hms(year_seconds),
        "avg_seconds": avg_seconds,
        "avg_hms": format_hms(avg_seconds),
        "finished_count": len(finished_durations),
        "last_events": last_events,
    }


def make_event(
    started: datetime,
    source: str,
    note: str = "",
    event_id: str | None = None,
) -> dict[str, Any]:
    """Create a new ongoing archive record (same schema as the legacy script)."""
    return {
        "id": event_id or uuid.uuid4().hex,
        "start": to_iso(started),
        "end": None,
        "duration_seconds": None,
        "duration_hms": None,
        "status": "ongoing",
        "status_label": "trwająca",
        "start_source": source,
        "end_source": None,
        "note": note or "",
    }


def finish_event(
    event: dict[str, Any],
    ended: datetime,
    source: str,
    note: str | None = None,
    tz: tzinfo | None = None,
) -> dict[str, Any]:
    """Close an ongoing event in place using the legacy note and timing rules."""
    zone = tz or ended.tzinfo or datetime.now().astimezone().tzinfo
    start = parse_ts(event.get("start"), zone)
    duration = max(0, int((ended - start).total_seconds()))
    event["end"] = to_iso(ended)
    event["duration_seconds"] = duration
    event["duration_hms"] = format_hms(duration)
    event["status"] = "finished"
    event["status_label"] = "zakończona"
    event["end_source"] = source
    if note:
        existing = event.get("note") or ""
        event["note"] = f"{existing} | {note}".strip(" |")
    if ended < start:
        existing = event.get("note") or ""
        event["note"] = f"{existing} | end_before_start".strip(" |")
    return event


def normalize_import_event(record: Any, tz: tzinfo, now: datetime | None = None) -> dict[str, Any]:
    """Validate and normalize a legacy archive record for import."""
    if not isinstance(record, dict):
        raise ValueError("event record must be an object")
    event_id = str(record.get("id") or "").strip()
    if not event_id:
        raise ValueError("event record has no id")
    start_raw = record.get("start")
    if start_raw in _MISSING:
        raise ValueError("event record has no start timestamp")
    try:
        start = parse_ts(start_raw, tz, now)
    except (TypeError, ValueError, OverflowError) as err:
        raise ValueError(f"invalid start timestamp: {err}") from err
    end_raw = record.get("end")
    if end_raw in _MISSING:
        started = to_iso(start)
        ended_iso = None
        normalized_start = started
        end = None
    else:
        try:
            end = parse_ts(end_raw, tz, now)
        except (TypeError, ValueError, OverflowError) as err:
            raise ValueError(f"invalid end timestamp: {err}") from err
        if end < start:
            raise ValueError("end timestamp is earlier than start")
        normalized_start = str(start_raw) if isinstance(start_raw, str) else to_iso(start)
        ended_iso = str(end_raw) if isinstance(end_raw, str) else to_iso(end)
        started = normalized_start
    start_source = str(record.get("start_source") or "manual")
    end_source = str(record.get("end_source") or "") or None
    note = str(record.get("note") or "")
    event: dict[str, Any] = {
        "id": event_id,
        "start": started,
        "end": ended_iso,
        "duration_seconds": None,
        "duration_hms": None,
        "status": "ongoing",
        "status_label": "trwająca",
        "start_source": start_source,
        "end_source": None,
        "note": note,
    }
    if end is not None:
        duration = max(0, int((end - start).total_seconds()))
        event["duration_seconds"] = duration
        event["duration_hms"] = format_hms(duration)
        event["status"] = "finished"
        event["status_label"] = "zakończona"
        event["end_source"] = end_source
    return event


def initialise_csv_fieldnames() -> list[str]:
    return list(CSV_FIELDS)


def events_to_csv(
    events: list[dict[str, Any]],
    now: datetime | None = None,
    tz: tzinfo | None = None,
) -> str:
    """Export archive records to CSV compatible with the legacy events.csv."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CSV_FIELDS, extrasaction="ignore")
    writer.writeheader()
    valid = [event for event in events if isinstance(event, dict)]
    zone = tz or _UTC

    def _sort_key(event: dict[str, Any]) -> tuple[int, float, str]:
        try:
            return (0, parse_ts(event.get("start"), zone, now).timestamp(), "")
        except (TypeError, ValueError, OverflowError):
            return (1, 0.0, str(event.get("id", "")))

    for event in sorted(valid, key=_sort_key):
        row = dict(event)
        row["status"] = "trwająca" if not event.get("end") else "zakończona"
        row["end"] = event.get("end") or ""
        row["start_source"] = event.get("start_source") or ""
        row["end_source"] = event.get("end_source") or ""
        row["note"] = event.get("note") or ""
        if now is not None and tz is not None:
            try:
                start = parse_ts(event.get("start"), tz, now)
                end = parse_ts(event.get("end"), tz, now) if event.get("end") else now
                duration = max(0, int((end - start).total_seconds()))
            except (TypeError, ValueError, OverflowError):
                row["duration_seconds"] = event.get("duration_seconds") or ""
                row["duration_hms"] = event.get("duration_hms") or ""
            else:
                row["duration_seconds"] = duration
                row["duration_hms"] = format_hms(duration)
        else:
            row["duration_seconds"] = event.get("duration_seconds") or ""
            row["duration_hms"] = event.get("duration_hms") or ""
        writer.writerow(row)
    return buffer.getvalue()
