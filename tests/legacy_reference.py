#!/usr/bin/env python3
"""Trwały rejestr awarii zasilania PGE dla Home Assistant.

Skrypt jest wywoływany przez:
  * shell_command.pge_outage_start / pge_outage_end,
  * command_line sensor "PGE - rejestr awarii".

Dane są przechowywane w katalogu /config/pge_outages:
  * events.json  - pełna historia (jeden rekord na zdarzenie),
  * events.csv   - wygodny eksport do arkusza,
  * events.json.bak - kopia poprzedniej wersji pliku JSON.

Skrypt nie korzysta z Recordera ani z liczników sekund. Wszystkie czasy są
wyliczane z timestampów ISO 8601.
"""

from __future__ import annotations

import argparse
import csv
import fcntl
import json
import os
import shutil
import sys
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

DEFAULT_BASE_DIR = Path("/config/pge_outages")
EVENTS_FILE = "events.json"
CSV_FILE = "events.csv"
BACKUP_FILE = "events.json.bak"
LOCK_FILE = ".lock"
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


def get_timezone() -> ZoneInfo:
    """Zwraca strefę czasową Home Assistant."""
    try:
        config = json.loads(Path("/config/.storage/core.config").read_text("utf-8"))
        return ZoneInfo(config["data"]["time_zone"])
    except Exception:
        try:
            return ZoneInfo("Europe/Warsaw")
        except Exception:
            return datetime.now().astimezone().tzinfo  # type: ignore[return-value]


def parse_ts(value: str | None, tz: ZoneInfo) -> datetime:
    """Parsuje timestamp Unix lub ISO 8601; brak strefy oznacza czas lokalny HA."""
    if not value:
        return datetime.now(tz)
    value = str(value).strip()
    try:
        return datetime.fromtimestamp(float(value), tz)
    except ValueError:
        pass
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=tz)
    return parsed


def to_iso(value: datetime) -> str:
    return value.isoformat(timespec="seconds")


def format_local(value: datetime, tz: ZoneInfo) -> str:
    return value.astimezone(tz).strftime("%Y-%m-%d %H:%M:%S")


def format_hms(seconds: float | int) -> str:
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
    """Formatuje czas awarii w stylu 0 min, 5 min 12 s, 1 godz. 25 min."""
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


def load_events(base_dir: Path) -> list[dict]:
    """Wczytuje events.json; w razie uszkodzenia próbuje kopii .bak."""
    path = base_dir / EVENTS_FILE
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text("utf-8"))
    except (OSError, json.JSONDecodeError):
        backup = base_dir / BACKUP_FILE
        if not backup.exists():
            raise
        data = json.loads(backup.read_text("utf-8"))
    if not isinstance(data, list):
        raise ValueError("events.json must contain a JSON list")
    return data


def load_events_strict(base_dir: Path) -> list[dict]:
    """Wczytuje events.json bez fallbacku na .bak; używane przez statystyki uptime."""
    path = base_dir / EVENTS_FILE
    if not path.exists():
        raise FileNotFoundError(f"{EVENTS_FILE} not found")
    try:
        data = json.loads(path.read_text("utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"{EVENTS_FILE} is not readable: {exc}") from exc
    if not isinstance(data, list):
        raise ValueError("events.json must contain a JSON list")
    return data


def write_csv(base_dir: Path, events: list[dict], tz: ZoneInfo) -> None:
    now = datetime.now(tz)
    tmp = base_dir / (CSV_FILE + ".tmp")
    # utf-8-sig ułatwia otwarcie CSV w Excelu z polskimi znakami
    with tmp.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for event in sorted(events, key=lambda item: parse_ts(item.get("start"), tz)):
            start = parse_ts(event.get("start"), tz)
            end = parse_ts(event.get("end"), tz) if event.get("end") else now
            duration = max(0, int((end - start).total_seconds()))
            row = {key: event.get(key, "") for key in CSV_FIELDS}
            row["duration_seconds"] = duration
            row["duration_hms"] = format_hms(duration)
            row["status"] = "trwająca" if not event.get("end") else "zakończona"
            writer.writerow(row)
    os.replace(tmp, base_dir / CSV_FILE)


def save_events(base_dir: Path, events: list[dict], tz: ZoneInfo) -> None:
    """Zapisuje JSON atomowo i odświeża CSV."""
    base_dir.mkdir(parents=True, exist_ok=True)
    events.sort(key=lambda item: parse_ts(item.get("start"), tz))
    path = base_dir / EVENTS_FILE
    if path.exists():
        try:
            shutil.copy2(path, base_dir / BACKUP_FILE)
        except OSError:
            pass
    payload = json.dumps(events, ensure_ascii=False, indent=2) + "\n"
    tmp = base_dir / (EVENTS_FILE + ".tmp")
    tmp.write_text(payload, "utf-8")
    os.replace(tmp, path)
    write_csv(base_dir, events, tz)


@contextmanager
def file_lock(base_dir: Path):
    """Blokada pliku chroni przed równoległym zapisem z automatyzacji."""
    base_dir.mkdir(parents=True, exist_ok=True)
    with (base_dir / LOCK_FILE).open("a", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def open_events(events: list[dict]) -> list[dict]:
    return [event for event in events if not event.get("end")]


def event_duration(event: dict, tz: ZoneInfo, now: datetime) -> int:
    start = parse_ts(event.get("start"), tz)
    end = parse_ts(event.get("end"), tz) if event.get("end") else now
    return max(0, int((end - start).total_seconds()))


def empty_uptime(error: str) -> dict:
    """Bezpieczny stan błędu dla nowych statystyk uptime."""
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
    events: list[dict],
    now: datetime,
    tz: ZoneInfo,
    archive_error: str | None = None,
) -> dict:
    """Liczy uptime z całego okresu kalendarzowego na podstawie archiwum."""
    if archive_error:
        return empty_uptime(archive_error)
    if not isinstance(events, list):
        return empty_uptime("events.json does not contain a JSON list")

    now_ts = now.timestamp()
    valid: list[tuple[float, float]] = []
    invalid = 0
    for event in events:
        if not isinstance(event, dict):
            invalid += 1
            continue
        start_raw = event.get("start")
        if start_raw in (None, "", "unknown", "unavailable"):
            invalid += 1
            continue
        try:
            start = parse_ts(start_raw, tz)
        except (TypeError, ValueError, OverflowError):
            invalid += 1
            continue
        end_raw = event.get("end")
        ongoing = end_raw in (None, "", "unknown", "unavailable")
        if ongoing:
            end = now
        else:
            try:
                end = parse_ts(end_raw, tz)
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
        return empty_uptime("No valid events in archive; refusing to report 100% uptime")

    warnings: list[str] = []
    if invalid:
        warnings.append(f"Pominięto {invalid} błędnych rekordów archiwum.")

    period_starts = [
        ("today", now.replace(hour=0, minute=0, second=0, microsecond=0)),
        ("month", now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)),
        ("year", now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)),
    ]
    result: dict = {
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
            return empty_uptime(f"Invalid period range for {key}")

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
            warnings.append(f"{key}: czas awarii przekroczył długość okresu; przycięto.")

        uptime_pct = round((period_seconds - outage_seconds) / period_seconds * 100, 2)
        count = sum(
            1
            for start_ts, _ in valid
            if period_start_ts <= start_ts < now_ts
        )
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


def cmd_start(base_dir: Path, args: argparse.Namespace, tz: ZoneInfo) -> dict:
    started = parse_ts(args.start_time, tz)
    with file_lock(base_dir):
        events = load_events(base_dir)
        pending = open_events(events)
        if pending:
            pending.sort(key=lambda item: parse_ts(item.get("start"), tz))
            return {
                "ok": True,
                "action": "noop",
                "reason": "already_open",
                "event": pending[0],
            }
        event = {
            "id": uuid.uuid4().hex,
            "start": to_iso(started),
            "end": None,
            "duration_seconds": None,
            "duration_hms": None,
            "status": "ongoing",
            "status_label": "trwająca",
            "start_source": args.source,
            "end_source": None,
            "note": args.note or "",
        }
        events.append(event)
        save_events(base_dir, events, tz)
        return {"ok": True, "action": "started", "event": event}


def cmd_end(base_dir: Path, args: argparse.Namespace, tz: ZoneInfo) -> dict:
    ended = parse_ts(args.end_time, tz)
    with file_lock(base_dir):
        events = load_events(base_dir)
        pending = open_events(events)
        if not pending:
            return {"ok": True, "action": "noop", "reason": "no_open_event"}
        pending.sort(key=lambda item: parse_ts(item.get("start"), tz))
        event = pending[0]
        start = parse_ts(event.get("start"), tz)
        duration = max(0, int((ended - start).total_seconds()))
        event["end"] = to_iso(ended)
        event["duration_seconds"] = duration
        event["duration_hms"] = format_hms(duration)
        event["status"] = "finished"
        event["status_label"] = "zakończona"
        event["end_source"] = args.source
        if args.note:
            existing = event.get("note") or ""
            event["note"] = f"{existing} | {args.note}".strip(" |")
        if ended < start:
            note = event.get("note") or ""
            event["note"] = f"{note} | end_before_start".strip(" |")
        warning = None
        if len(pending) > 1:
            warning = f"multiple_open_events={len(pending)}; closed oldest"
        save_events(base_dir, events, tz)
        result = {"ok": True, "action": "finished", "event": event}
        if warning:
            result["warning"] = warning
        return result


def cmd_stats(base_dir: Path, args: argparse.Namespace, tz: ZoneInfo) -> dict:
    now = datetime.now(tz)
    archive_error = None
    try:
        events = load_events_strict(base_dir)
    except Exception as exc:
        archive_error = str(exc)
        events = load_events(base_dir)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    next_month = (month_start + timedelta(days=32)).replace(day=1)
    year_start = month_start.replace(month=1, day=1)
    next_year = year_start.replace(year=year_start.year + 1)

    def overlap(event: dict, period_start: datetime, period_end: datetime) -> int:
        start = parse_ts(event.get("start"), tz)
        end = parse_ts(event.get("end"), tz) if event.get("end") else now
        clipped_start = max(start, period_start)
        clipped_end = min(end, period_end)
        return max(0, int((clipped_end - clipped_start).total_seconds()))

    month_seconds = sum(overlap(event, month_start, next_month) for event in events)
    year_seconds = sum(overlap(event, year_start, next_year) for event in events)
    total_seconds = sum(event_duration(event, tz, now) for event in events)
    finished = [event for event in events if event.get("end")]
    finished_durations = [event_duration(event, tz, now) for event in finished]
    avg_seconds = int(sum(finished_durations) / len(finished_durations)) if finished_durations else 0
    month_count = sum(
        1
        for event in events
        if month_start <= parse_ts(event.get("start"), tz) < next_month
    )
    year_count = sum(
        1
        for event in events
        if year_start <= parse_ts(event.get("start"), tz) < next_year
    )

    pending = open_events(events)
    pending.sort(key=lambda item: parse_ts(item.get("start"), tz))
    ongoing = bool(pending)
    ongoing_event = pending[0] if pending else None
    ongoing_start = parse_ts(ongoing_event.get("start"), tz) if ongoing_event else None
    ongoing_seconds = event_duration(ongoing_event, tz, now) if ongoing_event else 0

    by_start = sorted(events, key=lambda item: parse_ts(item.get("start"), tz), reverse=True)
    last_event = by_start[0] if by_start else None
    last_start = parse_ts(last_event.get("start"), tz) if last_event else None
    last_end = parse_ts(last_event.get("end"), tz) if last_event and last_event.get("end") else None
    last_seconds = event_duration(last_event, tz, now) if last_event else 0
    if not last_event:
        last_status = "brak"
    else:
        last_status = "trwająca" if not last_event.get("end") else "zakończona"

    last_events: list[dict] = []
    for event in by_start[: max(1, args.limit)]:
        start = parse_ts(event.get("start"), tz)
        end = parse_ts(event.get("end"), tz) if event.get("end") else None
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
                "status_label": "trwająca" if not end else "zakończona",
                "start_source": event.get("start_source", ""),
                "end_source": event.get("end_source", "") or "",
                "note": event.get("note", "") or "",
            }
        )

    uptime = build_uptime_stats(events, now, tz, archive_error)
    return {
        "ok": bool(uptime.get("available")),
        "generated_at": to_iso(now),
        "uptime": uptime,
        "total_events": len(events),
        "total_seconds": total_seconds,
        "total_hms": format_hms(total_seconds),
        "ongoing": ongoing,
        "ongoing_start": to_iso(ongoing_start) if ongoing_start else None,
        "ongoing_start_local": format_local(ongoing_start, tz) if ongoing_start else "",
        "ongoing_seconds": ongoing_seconds,
        "ongoing_hms": format_hms(ongoing_seconds),
        "last_start": to_iso(last_start) if last_start else None,
        "last_end": to_iso(last_end) if last_end else None,
        "last_seconds": last_seconds,
        "last_hms": format_hms(last_seconds),
        "last_status": last_status,
        "month_count": month_count,
        "month_seconds": month_seconds,
        "month_hms": format_hms(month_seconds),
        "year_count": year_count,
        "year_seconds": year_seconds,
        "year_hms": format_hms(year_seconds),
        "avg_seconds": avg_seconds,
        "avg_hms": format_hms(avg_seconds),
        "last_events": last_events,
    }


def empty_stats(error: str) -> dict:
    return {
        "ok": False,
        "error": error,
        "uptime": empty_uptime(error),
        "total_events": 0,
        "total_seconds": 0,
        "total_hms": "0 sek.",
        "ongoing": False,
        "ongoing_start": None,
        "ongoing_start_local": "",
        "ongoing_seconds": 0,
        "ongoing_hms": "0 sek.",
        "last_start": None,
        "last_end": None,
        "last_seconds": 0,
        "last_hms": "0 sek.",
        "last_status": "brak",
        "month_count": 0,
        "month_seconds": 0,
        "month_hms": "0 sek.",
        "year_count": 0,
        "year_seconds": 0,
        "year_hms": "0 sek.",
        "avg_seconds": 0,
        "avg_hms": "0 sek.",
        "last_events": [],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Rejestr awarii zasilania PGE")
    parser.add_argument("--base-dir", default=str(DEFAULT_BASE_DIR))
    subparsers = parser.add_subparsers(dest="command", required=True)

    start = subparsers.add_parser("start", help="zapisz początek awarii")
    start.add_argument("start_time", nargs="?")
    start.add_argument("--source", default="live")
    start.add_argument("--note", default="")

    end = subparsers.add_parser("end", help="zamknij trwającą awarię")
    end.add_argument("end_time", nargs="?")
    end.add_argument("--source", default="live")
    end.add_argument("--note", default="")

    stats = subparsers.add_parser("stats", help="wyświetl statystyki JSON")
    stats.add_argument("--limit", type=int, default=10)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    base_dir = Path(args.base_dir)
    tz = get_timezone()
    try:
        if args.command == "start":
            result = cmd_start(base_dir, args, tz)
        elif args.command == "end":
            result = cmd_end(base_dir, args, tz)
        else:
            result = cmd_stats(base_dir, args, tz)
    except Exception as exc:  # noqa: BLE001 - komunikat ma trafić do logu HA
        if args.command == "stats":
            result = empty_stats(str(exc))
        else:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
            return 1
    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
