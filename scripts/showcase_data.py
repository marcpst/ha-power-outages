"""Synthetic, self-contained data for the Power Outages presentation showcase.

Nothing here connects to Home Assistant or to a user installation.  Values are
deterministic and are checked against the documented runtime formula so that
the showcase screenshots remain internally consistent.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

FIXED_NOW = "2026-12-31T18:30:00+01:00"
FIXED_TZ = timezone(timedelta(hours=1))

CAPACITY_KWH = 16.0
SOC_PERCENT = 78.0
MIN_SOC_PERCENT = 10.0
MAX_SOC_PERCENT = 100.0
LOAD_POWER_W = 1850.0
LOAD_POWER_KW = 1.85
AVAILABLE_ENERGY_KWH = CAPACITY_KWH * (SOC_PERCENT - MIN_SOC_PERCENT) / 100.0
RUNTIME_SECONDS = round(AVAILABLE_ENERGY_KWH / LOAD_POWER_KW * 3600.0)

OUTAGE_START = "2026-12-31T18:11:18+01:00"
OUTAGE_SECONDS = 1122

ARCHIVE_EVENTS = [
    ("showcase-006", "2026-12-30T18:12:00+01:00", 870, "2026-12-30T18:26:30+01:00"),
    ("showcase-005", "2026-12-18T07:05:00+01:00", 760, "2026-12-18T07:17:40+01:00"),
    ("showcase-004", "2026-11-27T21:40:00+01:00", 385, "2026-11-27T21:46:25+01:00"),
    ("showcase-003", "2026-11-08T16:03:00+01:00", 920, "2026-11-08T16:18:20+01:00"),
    ("showcase-002", "2026-10-19T09:25:00+01:00", 590, "2026-10-19T09:34:50+01:00"),
    ("showcase-001", "2026-10-03T13:15:00+01:00", 765, "2026-10-03T13:27:45+01:00"),
]

LAYOUT_ORDER = [
    "power_source",
    "outage_status",
    "battery_runtime",
    "history",
    "availability",
    "statistics",
]


def _state(value: str, **attributes) -> dict:
    return {"state": value, "attributes": attributes}


def _format_hms_pl(seconds: int) -> str:
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    parts = []
    if hours:
        parts.append(f"{hours} godz.")
    if minutes or hours:
        parts.append(f"{minutes} min")
    parts.append(f"{secs} sek.")
    return " ".join(parts)


def _events() -> list[dict]:
    events = []
    for event_id, start, duration, end in ARCHIVE_EVENTS:
        events.append(
            {
                "id": event_id,
                "start": start,
                "end": end,
                "duration_seconds": duration,
                "duration_hms": _format_hms_pl(duration),
                "status": "finished",
                "start_source": "live",
                "end_source": "live",
                "note": "",
            }
        )
    return events


def runtime_result() -> dict:
    """Backend-calculated runtime result matching runtime_sources.py."""
    return {
        "schema_version": 3,
        "mode": "calculated",
        "enabled": True,
        "status": "ok",
        "value": RUNTIME_SECONDS,
        "source": "estimate",
        "estimate": True,
        "valid_until": None,
        "capacity_kwh": CAPACITY_KWH,
        "capacity_source": "manual",
        "capacity_details": {
            "source": "manual",
            "raw_value": CAPACITY_KWH,
            "unit": "kWh",
            "capacity_kwh": CAPACITY_KWH,
        },
        "available_energy_kwh": AVAILABLE_ENERGY_KWH,
        "soc_percent": SOC_PERCENT,
        "min_soc_percent": MIN_SOC_PERCENT,
        "max_soc_percent": MAX_SOC_PERCENT,
        "effective_soc_percent": SOC_PERCENT,
        "available_soc_percent": SOC_PERCENT - MIN_SOC_PERCENT,
        "load_power_w": LOAD_POWER_W,
        "load_power_kw": LOAD_POWER_KW,
        "sources": {
            "load": {
                "source": "entity",
                "label_key": "entity",
                "entity_id": "sensor.synthetic_house_load",
                "value": LOAD_POWER_W,
                "unit": "W",
            },
            "soc": {
                "source": "entity",
                "label_key": "entity",
                "entity_id": "sensor.synthetic_battery_soc",
                "value": SOC_PERCENT,
                "unit": "%",
            },
            "capacity": {
                "source": "manual",
                "label_key": "manual",
                "value": CAPACITY_KWH,
                "unit": "kWh",
                "capacity_kwh": CAPACITY_KWH,
            },
            "min_soc": {
                "source": "manual",
                "label_key": "manual",
                "value": MIN_SOC_PERCENT,
                "unit": "%",
            },
            "max_soc": {
                "source": "manual",
                "label_key": "manual",
                "value": MAX_SOC_PERCENT,
                "unit": "%",
            },
        },
    }


def validate_runtime_math() -> None:
    effective_soc = min(SOC_PERCENT, MAX_SOC_PERCENT)
    available_soc = max(0.0, effective_soc - MIN_SOC_PERCENT)
    energy = CAPACITY_KWH * available_soc / 100.0
    assert abs(energy - AVAILABLE_ENERGY_KWH) < 1e-9
    assert RUNTIME_SECONDS == round(energy / (LOAD_POWER_W / 1000.0) * 3600.0)
    assert RUNTIME_SECONDS == 21172


def _archive_totals() -> tuple[int, int, int]:
    durations = [item[2] for item in ARCHIVE_EVENTS]
    return len(durations), sum(durations), round(sum(durations) / len(durations))


def base_states() -> dict:
    events = _events()
    total_count, total_seconds, avg_seconds = _archive_totals()
    dec_count = sum(1 for _, start, _, _ in ARCHIVE_EVENTS if start.startswith("2026-12"))
    dec_seconds = sum(
        duration for _, start, duration, _ in ARCHIVE_EVENTS if start.startswith("2026-12")
    )
    day_seconds = 86400
    month_seconds = 31 * day_seconds
    year_seconds = 365 * day_seconds
    month_pct = (1.0 - dec_seconds / month_seconds) * 100.0
    year_pct = (1.0 - total_seconds / year_seconds) * 100.0
    return {
        "binary_sensor.synthetic_grid": _state("on", friendly_name="Synthetic grid"),
        "binary_sensor.synthetic_backup": _state("off", friendly_name="Synthetic backup"),
        "sensor.power_outages_power_source": _state(
            "grid",
            device_class="enum",
            grid_entity="binary_sensor.synthetic_grid",
            grid_state="on",
            backup_entity="binary_sensor.synthetic_backup",
            backup_state="off",
        ),
        "sensor.power_outages_status": _state("none", device_class="enum"),
        "binary_sensor.power_outages_ongoing": _state(
            "off", started_at=None, duration_seconds=0, duration_hms="0 sek."
        ),
        "binary_sensor.power_outages_grid_available": _state(
            "on", entity_id="binary_sensor.synthetic_grid", state="on"
        ),
        "binary_sensor.power_outages_backup_power": _state(
            "off", entity_id="binary_sensor.synthetic_backup", state="off"
        ),
        "sensor.power_outages_current_duration": _state("0", hms="0 sek."),
        "sensor.power_outages_last_start": _state(events[0]["start"]),
        "sensor.power_outages_last_end": _state(events[0]["end"]),
        "sensor.power_outages_last_duration": _state(
            str(events[0]["duration_seconds"]), hms=events[0]["duration_hms"], status="finished"
        ),
        "sensor.power_outages_count_today": _state("0"),
        "sensor.power_outages_count_month": _state(str(dec_count)),
        "sensor.power_outages_count_year": _state(str(total_count)),
        "sensor.power_outages_count_total": _state(str(total_count)),
        "sensor.power_outages_time_today": _state("0", hms="0 sek."),
        "sensor.power_outages_time_month": _state(
            str(dec_seconds), hms=_format_hms_pl(dec_seconds)
        ),
        "sensor.power_outages_time_year": _state(
            str(total_seconds), hms=_format_hms_pl(total_seconds)
        ),
        "sensor.power_outages_time_total": _state(
            str(total_seconds), hms=_format_hms_pl(total_seconds)
        ),
        "sensor.power_outages_average_duration": _state(
            str(avg_seconds), hms=_format_hms_pl(avg_seconds), sample_size=total_count
        ),
        "sensor.power_outages_uptime_today": _state(
            "100.00", outage_seconds=0, count=0, period_seconds=day_seconds, warnings=[]
        ),
        "sensor.power_outages_uptime_month": _state(
            f"{month_pct:.2f}",
            outage_seconds=dec_seconds,
            count=dec_count,
            period_seconds=month_seconds,
            warnings=[],
        ),
        "sensor.power_outages_uptime_year": _state(
            f"{year_pct:.2f}",
            outage_seconds=total_seconds,
            count=total_count,
            period_seconds=year_seconds,
            warnings=[],
        ),
        "sensor.power_outages_battery_runtime": _state(
            str(RUNTIME_SECONDS),
            source="estimate",
            status="ok",
            estimate=True,
            mode="calculated",
            enabled=True,
        ),
        "sensor.power_outages_history": _state(
            str(total_count),
            total_events=total_count,
            events=events,
            last_events=events,
            ongoing=False,
            last_start=events[0]["start"],
            last_end=events[0]["end"],
            last_seconds=events[0]["duration_seconds"],
            last_status="finished",
            last_status_code="finished",
            total_seconds=total_seconds,
            avg_seconds=avg_seconds,
            finished_count=total_count,
            uptime={"available": True, "warnings": []},
            generated_at=FIXED_NOW,
        ),
        "sensor.synthetic_house_load": _state(
            str(int(LOAD_POWER_W)),
            unit_of_measurement="W",
            device_class="power",
            state_class="measurement",
            friendly_name="Synthetic house load",
        ),
        "sensor.synthetic_battery_soc": _state(
            str(int(SOC_PERCENT)),
            unit_of_measurement="%",
            device_class="battery",
            state_class="measurement",
            friendly_name="Synthetic battery SOC",
        ),
    }


def active_outage_states() -> dict:
    states = base_states()
    events = _events()
    start_dt = datetime.fromisoformat(OUTAGE_START)
    assert int((datetime.fromisoformat(FIXED_NOW) - start_dt).total_seconds()) == OUTAGE_SECONDS
    ongoing = {
        "id": "showcase-active",
        "start": OUTAGE_START,
        "end": None,
        "duration_seconds": OUTAGE_SECONDS,
        "duration_hms": _format_hms_pl(OUTAGE_SECONDS),
        "status": "ongoing",
        "start_source": "live",
        "end_source": "",
        "note": "",
    }
    states["binary_sensor.synthetic_grid"] = _state("off", friendly_name="Synthetic grid")
    states["binary_sensor.synthetic_backup"] = _state("on", friendly_name="Synthetic backup")
    states["sensor.power_outages_power_source"] = _state(
        "battery",
        device_class="enum",
        grid_entity="binary_sensor.synthetic_grid",
        grid_state="off",
        backup_entity="binary_sensor.synthetic_backup",
        backup_state="on",
    )
    states["sensor.power_outages_status"] = _state("ongoing", device_class="enum")
    states["binary_sensor.power_outages_ongoing"] = _state(
        "on",
        started_at=OUTAGE_START,
        duration_seconds=OUTAGE_SECONDS,
        duration_hms=_format_hms_pl(OUTAGE_SECONDS),
    )
    states["binary_sensor.power_outages_grid_available"] = _state(
        "off", entity_id="binary_sensor.synthetic_grid", state="off"
    )
    states["binary_sensor.power_outages_backup_power"] = _state(
        "on", entity_id="binary_sensor.synthetic_backup", state="on"
    )
    states["sensor.power_outages_current_duration"] = _state(
        str(OUTAGE_SECONDS), hms=_format_hms_pl(OUTAGE_SECONDS)
    )
    states["sensor.power_outages_last_start"] = _state(OUTAGE_START)
    states["sensor.power_outages_last_end"] = _state("unknown")
    states["sensor.power_outages_last_duration"] = _state(
        str(OUTAGE_SECONDS), hms=_format_hms_pl(OUTAGE_SECONDS), status="ongoing"
    )
    history = dict(states["sensor.power_outages_history"]["attributes"])
    history.update(
        last_events=[ongoing] + events,
        ongoing=True,
        last_start=OUTAGE_START,
        last_end=None,
        last_seconds=OUTAGE_SECONDS,
        last_status="ongoing",
        last_status_code="ongoing",
    )
    states["sensor.power_outages_history"]["attributes"] = history
    return states


def runtime_config() -> dict:
    return {
        "capacity_source": "manual",
        "capacity_value": CAPACITY_KWH,
        "capacity_unit": "kWh",
        "soc_entity": "sensor.synthetic_battery_soc",
        "load_entity": "sensor.synthetic_house_load",
        "min_soc_source": "manual",
        "min_soc": MIN_SOC_PERCENT,
        "max_soc_source": "manual",
        "max_soc": MAX_SOC_PERCENT,
    }


def notifications_config(lang: str) -> dict:
    if lang == "pl":
        outage_title = "AWARIA ZASILANIA"
        outage_message = "Brak zasilania z sieci. Dom pracuje z magazynu energii."
        soc_title = "Niski poziom naładowania baterii"
        soc_message = "Poziom baterii spadł poniżej progu."
    else:
        outage_title = "GRID OUTAGE"
        outage_message = "Mains power lost. The home is running from the battery."
        soc_title = "Low battery state of charge"
        soc_message = "Battery state of charge dropped below the threshold."
    return {
        "outage": {
            "enabled": True,
            "title": outage_title,
            "message": outage_message,
            "icon": "mdi:power-plug-off",
            "priority": "high",
        },
        "restore": {
            "enabled": True,
            "title": "POWER RESTORED" if lang == "en" else "ZASILANIE PRZYWRÓCONE",
            "message": "Mains power is back."
            if lang == "en"
            else "Zasilanie z sieci zostało przywrócone.",
            "icon": "mdi:power-plug",
            "priority": "normal",
        },
        "soc_thresholds": [
            {
                "id": "showcase-soc-20",
                "name": "Reserve 20%" if lang == "en" else "Rezerwa 20%",
                "enabled": True,
                "soc": 20,
                "title": soc_title,
                "message": soc_message,
                "icon": "mdi:battery-alert",
                "priority": "normal",
            }
        ],
    }


def card_config(lang: str, scene: str) -> dict:
    hidden = [item for item in LAYOUT_ORDER if item not in SCENE_VISIBLE[scene]]
    config = {
        "title": "Demo home" if lang == "en" else "Dom demonstracyjny",
        "language": lang,
        "grid_entity": "binary_sensor.synthetic_grid",
        "backup_entity": "binary_sensor.synthetic_backup",
        "runtime": runtime_config(),
        "layout": {"order": list(LAYOUT_ORDER), "hidden": hidden},
        "history_limit": 3,
    }
    if scene == "statistics":
        config["history_limit"] = 2
    return config


SCENES = (
    "overview",
    "outage",
    "runtime",
    "availability",
    "statistics",
    "notifications",
    "configuration",
)

SCENE_VISIBLE = {
    "overview": {"power_source", "outage_status", "battery_runtime", "availability"},
    "outage": {"power_source", "outage_status", "battery_runtime"},
    "runtime": {"battery_runtime"},
    "availability": {"availability"},
    "statistics": {"history", "statistics"},
    "notifications": set(),
    "configuration": set(),
}


def build_scene(lang: str, scene: str) -> dict:
    if lang not in ("en", "pl"):
        raise ValueError(lang)
    if scene not in SCENES:
        raise ValueError(scene)
    validate_runtime_math()
    states = active_outage_states() if scene == "outage" else base_states()
    payload = {
        "lang": lang,
        "scene": scene,
        "now": FIXED_NOW,
        "states": states,
        "config": card_config(lang, scene),
        "runtime": {"result": runtime_result()},
        "notifications": notifications_config(lang),
    }
    return payload


if __name__ == "__main__":
    validate_runtime_math()
    for lang in ("en", "pl"):
        for scene in SCENES:
            build_scene(lang, scene)
    print(
        f"synthetic showcase data OK: {len(SCENES) * 2} scenes; "
        f"available={AVAILABLE_ENERGY_KWH:.2f} kWh runtime={RUNTIME_SECONDS}s"
    )
