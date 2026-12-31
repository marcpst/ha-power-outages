# ruff: noqa: E501
"""Headless-Firefox visual, responsive, alignment and token checks for the Power Outages card.

The real card module runs in an isolated loopback page against the complete set
of real Halcyon 1.15.2 theme profiles/modes captured in
``tests/fixtures/theme_profiles.json`` plus public Home Assistant default
light/dark regression tokens. All states are synthetic. Firefox is driven
through Marionette; no Home Assistant instance or external network is used.
"""

from __future__ import annotations

import datetime as _dt
import http.server
import json
import math
import os
import pathlib
import queue
import re
import shutil
import socket
import socketserver
import subprocess
import tempfile
import threading
import time
import zoneinfo

import pytest
import pytest_socket

ROOT = pathlib.Path(__file__).resolve().parents[1]
CARD = ROOT / "custom_components" / "power_outages" / "frontend" / "power-outages-card.js"
PROFILES_FILE = ROOT / "tests" / "fixtures" / "theme_profiles.json"


def _find_firefox() -> pathlib.Path:
    override = os.environ.get("POWER_OUTAGES_FIREFOX")
    if override:
        return pathlib.Path(override)
    candidates = (
        pathlib.Path("/Applications/Firefox.app/Contents/MacOS/firefox"),
        pathlib.Path("/usr/bin/firefox"),
        pathlib.Path("/usr/lib/firefox/firefox"),
        pathlib.Path("/usr/bin/firefox-esr"),
    )
    return next((candidate for candidate in candidates if candidate.exists()), candidates[0])


FIREFOX = _find_firefox()

BASE_CONFIG = {
    "type": "custom:power-outages-card",
    "title": "",
    "language": "auto",
    "show_history": True,
    "history_limit": 10,
    "compact": False,
    "entities": {},
}
WIDTHS = (1280, 820, 520, 380)
REQUIRED_SCENARIOS = {
    "healthy",
    "long_history",
    "empty_history",
    "unavailable",
    "active_outage",
    "runtime_no_load",
    "runtime_disabled",
    "degraded",
    "runtime_calculated",
    "runtime_not_configured",
    "runtime_communication_error",
    "runtime_sensor_mode",
    "runtime_profile_manual_soc",
    "runtime_unknown_battery_model",
    "runtime_missing_capacity",
}


def _state(value: str, **attributes) -> dict:
    return {"state": value, "attributes": attributes}


def _event(event_id: str, start: str, duration: int, end: str, status: str = "finished") -> dict:
    hours, rem = divmod(duration, 3600)
    minutes, seconds = divmod(rem, 60)
    hms = []
    if hours:
        hms.append(f"{hours} godz.")
    if minutes or hours:
        hms.append(f"{minutes} min")
    hms.append(f"{seconds} sek.")
    return {
        "id": event_id,
        "start": start,
        "end": end,
        "duration_seconds": duration,
        "duration_hms": " ".join(hms),
        "status": status,
        "start_source": "live",
        "end_source": "live",
        "note": "",
    }


def _synthetic_events() -> list[dict]:
    return [
        _event("synthetic-006", "2026-06-30T21:00:00+02:00", 210, "2026-06-30T21:03:30+02:00"),
        _event("synthetic-005", "2026-05-19T16:10:25+02:00", 44, "2026-05-19T16:11:09+02:00"),
        _event("synthetic-004", "2026-04-05T07:30:00+02:00", 3725, "2026-04-05T08:32:05+02:00"),
        _event("synthetic-003", "2026-03-22T11:45:00+01:00", 65, "2026-03-22T11:46:05+01:00"),
        _event("synthetic-002", "2026-02-14T19:02:10+01:00", 1920, "2026-02-14T19:34:10+01:00"),
        _event("synthetic-001", "2026-01-08T08:15:00+01:00", 155, "2026-01-08T08:17:35+01:00"),
    ]


def _base_states() -> dict:
    events = _synthetic_events()
    return {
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
        "sensor.power_outages_last_duration": _state("210", hms="3 min 30 sek.", status="finished"),
        "sensor.power_outages_count_today": _state("0"),
        "sensor.power_outages_count_month": _state("2"),
        "sensor.power_outages_count_year": _state("6"),
        "sensor.power_outages_count_total": _state("6"),
        "sensor.power_outages_time_today": _state("0", hms="0 sek."),
        "sensor.power_outages_time_month": _state("420", hms="7 min"),
        "sensor.power_outages_time_year": _state("6119", hms="1 godz. 41 min 59 sek."),
        "sensor.power_outages_time_total": _state("6119", hms="1 godz. 41 min 59 sek."),
        "sensor.power_outages_average_duration": _state("1020", hms="17 min", sample_size=6),
        "sensor.power_outages_uptime_today": _state(
            "100.00",
            uptime_text="100,00%",
            outage_seconds=0,
            count=0,
            period_seconds=86400,
            warnings=[],
        ),
        "sensor.power_outages_uptime_month": _state(
            "99.42",
            uptime_text="99,42%",
            outage_seconds=420,
            count=2,
            period_seconds=2592000,
            warnings=[],
        ),
        "sensor.power_outages_uptime_year": _state(
            "98.91",
            uptime_text="98,91%",
            outage_seconds=6119,
            count=6,
            period_seconds=31363200,
            warnings=[],
        ),
        "sensor.power_outages_battery_runtime": _state(
            "16520",
            source="estimate",
            status="ok",
            estimate=True,
            mode="estimate",
            enabled=True,
            load_power_w=2000,
            soc_percent=80,
            available_energy_wh=11200,
            capacity_kwh=16,
            min_soc_percent=10,
            efficiency_percent=100,
            load_power_entity="sensor.synthetic_house_load",
            battery_soc_entity="sensor.synthetic_battery_soc",
        ),
        "sensor.power_outages_history": _state(
            "6",
            total_events=6,
            events=events,
            last_events=events,
            ongoing=False,
            last_start=events[0]["start"],
            last_end=events[0]["end"],
            last_seconds=210,
            last_status="finished",
            last_status_code="finished",
            total_seconds=6119,
            avg_seconds=1020,
            finished_count=6,
            uptime={"available": True, "warnings": []},
            generated_at="2026-07-01T08:00:00+00:00",
        ),
    }


def _long_history_scenario() -> dict:
    states = _base_states()
    events = []
    for index in range(25):
        month = 12 - (index // 2)
        day = 28 - (index % 2) * 9
        duration = 45296 if index == 3 else 120 + index * 37
        start = f"2025-{month:02d}-{day:02d}T{8 + (index % 9):02d}:15:00+01:00"
        hour, rem = divmod(duration, 3600)
        minute, second = divmod(rem, 60)
        end_hour = 8 + (index % 9) + hour
        end = f"2025-{month:02d}-{day:02d}T{end_hour:02d}:{15 + minute:02d}:{second:02d}+01:00"
        events.append(_event(f"synthetic-long-{index:02d}", start, duration, end))
    events.sort(key=lambda item: item["start"], reverse=True)
    states["sensor.power_outages_history"] = _state(
        "25",
        total_events=25,
        events=events,
        last_events=events,
        ongoing=False,
        last_status_code="finished",
        total_seconds=sum(e["duration_seconds"] for e in events),
        avg_seconds=round(sum(e["duration_seconds"] for e in events) / len(events)),
        finished_count=25,
    )
    states["sensor.power_outages_count_total"] = _state("25")
    states["sensor.power_outages_count_year"] = _state("25")
    states["sensor.power_outages_count_month"] = _state("4")
    states["sensor.power_outages_last_start"] = _state(events[0]["start"])
    states["sensor.power_outages_last_end"] = _state(events[0]["end"])
    states["sensor.power_outages_last_duration"] = _state(str(events[0]["duration_seconds"]))
    states["sensor.power_outages_average_duration"] = _state(
        str(states["sensor.power_outages_history"]["attributes"]["avg_seconds"]), sample_size=25
    )
    return {"states": states, "config": {"history_limit": 25}}


def _empty_history_scenario() -> dict:
    states = _base_states()
    for entity in (
        "sensor.power_outages_last_start",
        "sensor.power_outages_last_end",
        "sensor.power_outages_last_duration",
        "sensor.power_outages_average_duration",
        "sensor.power_outages_time_month",
        "sensor.power_outages_time_year",
        "sensor.power_outages_time_today",
    ):
        states[entity] = _state("unknown")
    states["sensor.power_outages_time_total"] = _state("0")
    states["sensor.power_outages_count_today"] = _state("0")
    states["sensor.power_outages_count_month"] = _state("0")
    states["sensor.power_outages_count_year"] = _state("0")
    states["sensor.power_outages_count_total"] = _state("0")
    states["sensor.power_outages_last_duration"] = _state("unknown", sample_size=0)
    states["sensor.power_outages_average_duration"] = _state("unknown", sample_size=0)
    for period, label in (("today", "100,00%"), ("month", "100,00%"), ("year", "100,00%")):
        states[f"sensor.power_outages_uptime_{period}"] = _state(
            "100.0", uptime_text=label, outage_seconds=0, count=0, warnings=[]
        )
    states["sensor.power_outages_history"] = _state(
        "0",
        total_events=0,
        events=[],
        last_events=[],
        ongoing=False,
        total_seconds=0,
        avg_seconds=None,
        finished_count=0,
        uptime={"available": True, "warnings": []},
    )
    return {"states": states}


def _unavailable_scenario() -> dict:
    states = _base_states()
    states["sensor.power_outages_power_source"] = _state(
        "unknown",
        grid_entity="binary_sensor.synthetic_grid",
        grid_state="unavailable",
        backup_entity="binary_sensor.synthetic_backup",
        backup_state="unavailable",
    )
    states["binary_sensor.power_outages_grid_available"] = _state(
        "unavailable", entity_id="binary_sensor.synthetic_grid", state="unavailable"
    )
    states["binary_sensor.power_outages_backup_power"] = _state(
        "unavailable", entity_id="binary_sensor.synthetic_backup", state="unavailable"
    )
    for entity in (
        "sensor.power_outages_status",
        "binary_sensor.power_outages_ongoing",
        "sensor.power_outages_current_duration",
        "sensor.power_outages_last_start",
        "sensor.power_outages_last_end",
        "sensor.power_outages_last_duration",
        "sensor.power_outages_count_today",
        "sensor.power_outages_count_month",
        "sensor.power_outages_count_year",
        "sensor.power_outages_count_total",
        "sensor.power_outages_time_today",
        "sensor.power_outages_time_month",
        "sensor.power_outages_time_year",
        "sensor.power_outages_time_total",
        "sensor.power_outages_average_duration",
        "sensor.power_outages_uptime_today",
        "sensor.power_outages_uptime_month",
        "sensor.power_outages_uptime_year",
        "sensor.power_outages_history",
    ):
        states[entity] = _state(
            "unavailable",
            error="Archive store unavailable",
            warnings=["Synthetic archive warning"],
        )
    states["sensor.power_outages_battery_runtime"] = _state(
        "unavailable",
        source="estimate",
        status="unavailable",
        estimate=True,
        mode="estimate",
        enabled=True,
    )
    return {"states": states}


def _active_outage_scenario() -> dict:
    states = _base_states()
    ongoing_start = "2026-12-31T09:42:00+01:00"
    events = _synthetic_events()
    ongoing = _event("synthetic-active", ongoing_start, 3600, "", status="ongoing")
    ongoing["end"] = None
    events.insert(0, ongoing)
    states["sensor.power_outages_power_source"] = _state(
        "battery",
        device_class="enum",
        grid_entity="binary_sensor.synthetic_grid",
        grid_state="off",
        backup_entity="binary_sensor.synthetic_backup",
        backup_state="on",
    )
    states["sensor.power_outages_status"] = _state("ongoing", device_class="enum")
    states["binary_sensor.power_outages_grid_available"] = _state(
        "off", entity_id="binary_sensor.synthetic_grid", state="off"
    )
    states["binary_sensor.power_outages_backup_power"] = _state(
        "on", entity_id="binary_sensor.synthetic_backup", state="on"
    )
    states["binary_sensor.power_outages_ongoing"] = _state(
        "on", started_at=ongoing_start, duration_seconds=3600, duration_hms="1 godz. 0 min 0 sek."
    )
    states["sensor.power_outages_current_duration"] = _state("3600", hms="1 godz. 0 min 0 sek.")
    states["sensor.power_outages_last_start"] = _state(ongoing_start)
    states["sensor.power_outages_last_end"] = _state("unknown")
    states["sensor.power_outages_last_duration"] = _state("3600", status="ongoing")
    states["sensor.power_outages_count_today"] = _state("1")
    states["sensor.power_outages_count_month"] = _state("3")
    states["sensor.power_outages_count_year"] = _state("7")
    states["sensor.power_outages_count_total"] = _state("7")
    states["sensor.power_outages_time_today"] = _state("3600")
    states["sensor.power_outages_time_total"] = _state("9719")
    states["sensor.power_outages_uptime_today"] = _state(
        "99.40", uptime_text="99,40%", outage_seconds=3600, count=1, warnings=[]
    )
    states["sensor.power_outages_battery_runtime"] = _state(
        "12180",
        source="runtime_entity",
        status="ok",
        estimate=False,
        mode="sensor",
        enabled=True,
        runtime_entity="sensor.synthetic_house_runtime",
    )
    states["sensor.power_outages_history"] = _state(
        "7",
        total_events=7,
        events=events,
        last_events=events,
        ongoing=True,
        last_start=ongoing_start,
        last_end=None,
        last_seconds=3600,
        last_status="ongoing",
        last_status_code="ongoing",
        total_seconds=9719,
        avg_seconds=1020,
        finished_count=6,
        uptime={"available": True, "warnings": []},
    )
    return {"states": states}


def _runtime_input_states() -> dict:
    states = _base_states()
    states["sensor.synthetic_house_load"] = _state(
        "2000", unit_of_measurement="W", device_class="power", state_class="measurement"
    )
    states["sensor.synthetic_battery_soc"] = _state(
        "80", unit_of_measurement="%", device_class="battery", state_class="measurement"
    )
    states["sensor.synthetic_house_runtime"] = _state("48", unit_of_measurement="min")
    return states


def _calculated_config(**overrides) -> dict:
    runtime = {
        "mode": "calculated",
        "load_entity": "sensor.synthetic_house_load",
        "soc_entity": "sensor.synthetic_battery_soc",
        "capacity_kwh": 16,
        "min_soc": 10,
        "efficiency": 95,
    }
    runtime.update(overrides)
    return {"runtime": runtime}


def _runtime_no_load_scenario() -> dict:
    return {
        "states": _runtime_input_states(),
        "config": _calculated_config(),
        "runtime": {
            "result": {
                "mode": "calculated",
                "enabled": True,
                "status": "no_load",
                "value": None,
                "source": "estimate",
                "estimate": True,
                "load_power_w": 0,
                "valid_until": None,
            }
        },
    }


def _runtime_disabled_scenario() -> dict:
    states = _base_states()
    # Even a legacy runtime sensor value must not be displayed when this card
    # explicitly disables the runtime feature.
    return {"states": states, "config": {"runtime": {"mode": "disabled"}}}


def _runtime_calculated_scenario() -> dict:
    return {
        "states": _runtime_input_states(),
        "config": _calculated_config(),
        "runtime": {
            "result": {
                "mode": "calculated",
                "enabled": True,
                "status": "ok",
                "value": 19152,
                "source": "estimate",
                "estimate": True,
                "load_power_w": 2000,
                "soc_percent": 80,
                "available_energy_wh": 10640,
                "capacity_kwh": 16,
                "min_soc_percent": 10,
                "efficiency_percent": 95,
                "valid_until": None,
            }
        },
    }


def _runtime_not_configured_scenario() -> dict:
    return {
        "states": _runtime_input_states(),
        "config": _calculated_config(capacity_kwh=None),
        "runtime": {
            "result": {
                "mode": "calculated",
                "enabled": True,
                "status": "not_configured",
                "value": None,
                "source": "estimate",
                "estimate": True,
                "valid_until": None,
            }
        },
    }


def _runtime_communication_error_scenario() -> dict:
    return {
        "states": _runtime_input_states(),
        "config": _calculated_config(),
        "runtime": {"error": "synthetic websocket failure"},
    }


def _runtime_sensor_mode_scenario() -> dict:
    return {
        "states": _runtime_input_states(),
        "config": {
            "runtime": {"mode": "sensor", "runtime_entity": "sensor.synthetic_house_runtime"}
        },
        "runtime": {
            "result": {
                "mode": "sensor",
                "enabled": True,
                "status": "ok",
                "value": 2880,
                "source": "runtime_entity",
                "runtime_entity": "sensor.synthetic_house_runtime",
                "estimate": False,
                "valid_until": None,
            }
        },
    }


def _runtime_profile_result() -> dict:
    return {
        "mode": "calculated",
        "enabled": True,
        "status": "ok",
        "value": 19152,
        "source": "estimate",
        "estimate": True,
        "schema_version": 2,
        "valid_until": None,
        "capacity_source": "profile",
        "capacity_details": {
            "source": "profile",
            "label_key": "device_profile",
            "profile_id": "deye_se_f16_c_lv",
            "manufacturer": "Deye",
            "model": "SE-F16-C LV",
            "chemistry": "LiFePO4",
            "nominal_voltage_v": 51.2,
            "nominal_capacity_ah": 314,
            "nominal_energy_kwh": 16.0768,
            "catalog_capacity_kwh": 16,
            "usable_energy_kwh": 14.4,
            "calculation_capacity_kwh": 16,
            "capacity_kwh": 16,
            "modules": 1,
            "modules_source": "profile",
            "topology": "parallel",
            "capacity_basis": "Deye manual: nominal energy 16 kWh, recommended DoD 90 %; reserve subtracted once.",
            "selected_by_user": False,
        },
        "profile": {
            "id": "deye_se_f16_c_lv",
            "manufacturer": "Deye",
            "model": "SE-F16-C LV",
            "default_modules": 1,
        },
        "recognition": {
            "recognized": True,
            "status": "recognized",
            "profile_id": "deye_se_f16_c_lv",
            "source": "device_registry_model",
            "inverter": {"manufacturer": "Deye", "model": "SG0*LP3"},
        },
        "sources": {
            "load": {
                "source": "entity",
                "label_key": "entity",
                "entity_id": "sensor.synthetic_house_load",
                "value_w": 2000,
            },
            "soc": {
                "source": "manual",
                "label_key": "manual",
                "value": 80,
                "manual": True,
                "static_warning": True,
            },
            "capacity": {
                "source": "profile",
                "label_key": "device_profile",
                "capacity_kwh": 16,
                "modules": 1,
            },
            "min_soc": {"source": "default", "label_key": "default", "value": 10},
            "efficiency": {
                "source": "default",
                "label_key": "default",
                "value": 95,
                "manufacturer_measurement": False,
            },
        },
        "soc_manual": True,
        "load_power_w": 2000,
        "soc_percent": 80,
        "available_energy_wh": 10640,
        "capacity_kwh": 16,
        "min_soc_percent": 10,
        "efficiency_percent": 95,
    }


def _runtime_profile_manual_soc_scenario() -> dict:
    return {
        "states": _runtime_input_states(),
        "config": {
            "runtime": {
                "mode": "calculated",
                "load_entity": "sensor.synthetic_house_load",
                "soc_source": "manual",
                "soc_value": 80,
                "capacity_source": "auto",
                "min_soc_source": "default",
                "efficiency_source": "default",
            }
        },
        "runtime": {"result": _runtime_profile_result()},
    }


def _runtime_unknown_battery_model_scenario() -> dict:
    return {
        "states": _runtime_input_states(),
        "config": {
            "runtime": {
                "mode": "calculated",
                "load_entity": "sensor.synthetic_house_load",
                "soc_source": "entity",
                "soc_entity": "sensor.synthetic_battery_soc",
                "capacity_source": "auto",
                "min_soc_source": "default",
                "efficiency_source": "default",
            }
        },
        "runtime": {
            "result": {
                "mode": "calculated",
                "enabled": True,
                "status": "unknown_battery_model",
                "value": None,
                "source": "estimate",
                "estimate": True,
                "error_field": "profile",
                "schema_version": 2,
                "valid_until": None,
                "recognition": {
                    "recognized": False,
                    "status": "unknown_battery_model",
                    "profile_id": None,
                    "inverter": {"manufacturer": "Deye", "model": "SG0*LP3"},
                },
                "sources": {
                    "capacity": {
                        "source": "auto",
                        "label_key": "auto",
                        "status": "unknown_battery_model",
                    }
                },
            }
        },
    }


def _runtime_missing_capacity_scenario() -> dict:
    return {
        "states": _runtime_input_states(),
        "config": {
            "runtime": {
                "mode": "calculated",
                "load_entity": "sensor.synthetic_house_load",
                "soc_source": "entity",
                "soc_entity": "sensor.synthetic_battery_soc",
                "capacity_source": "manual",
                "min_soc_source": "default",
                "efficiency_source": "default",
            }
        },
        "runtime": {
            "result": {
                "mode": "calculated",
                "enabled": True,
                "status": "missing_capacity",
                "value": None,
                "source": "estimate",
                "estimate": True,
                "error_field": "capacity_kwh",
                "schema_version": 2,
                "valid_until": None,
                "capacity_source": "manual",
                "sources": {
                    "capacity": {
                        "source": "manual",
                        "label_key": "manual",
                        "status": "missing_capacity",
                    }
                },
            }
        },
    }


def _degraded_scenario() -> dict:
    states = _base_states()
    states["sensor.power_outages_uptime_today"] = _state(
        "91.00", uptime_text="91,00%", outage_seconds=7776, count=4, warnings=[]
    )
    states["sensor.power_outages_uptime_month"] = _state(
        "96.50", uptime_text="96,50%", outage_seconds=90720, count=8, warnings=[]
    )
    states["sensor.power_outages_uptime_year"] = _state(
        "99.50", uptime_text="99,50%", outage_seconds=156816, count=12, warnings=[]
    )
    return {"states": states}


def _scenarios() -> dict:
    return {
        "healthy": {"states": _base_states()},
        "long_history": _long_history_scenario(),
        "empty_history": _empty_history_scenario(),
        "unavailable": _unavailable_scenario(),
        "active_outage": _active_outage_scenario(),
        "runtime_no_load": _runtime_no_load_scenario(),
        "runtime_disabled": _runtime_disabled_scenario(),
        "degraded": _degraded_scenario(),
        "runtime_calculated": _runtime_calculated_scenario(),
        "runtime_not_configured": _runtime_not_configured_scenario(),
        "runtime_communication_error": _runtime_communication_error_scenario(),
        "runtime_sensor_mode": _runtime_sensor_mode_scenario(),
        "runtime_profile_manual_soc": _runtime_profile_manual_soc_scenario(),
        "runtime_unknown_battery_model": _runtime_unknown_battery_model_scenario(),
        "runtime_missing_capacity": _runtime_missing_capacity_scenario(),
    }


def _expected_period_labels() -> list[str]:
    now = _dt.datetime.now(zoneinfo.ZoneInfo("Europe/Warsaw"))
    months = [
        "Styczeń",
        "Luty",
        "Marzec",
        "Kwiecień",
        "Maj",
        "Czerwiec",
        "Lipiec",
        "Sierpień",
        "Wrzesień",
        "Październik",
        "Listopad",
        "Grudzień",
    ]
    return ["Dzisiaj", months[now.month - 1], str(now.year)]


METRICS_JS = r"""
(function () {
  "use strict";
  const profiles = window.__PO_PROFILES__;
  const scenarios = window.__PO_SCENARIOS__;
  const baseConfig = window.__PO_BASE_CONFIG__;
  const widths = [1280, 820, 520, 380];
  const stage = document.getElementById("stage");
  const editorStage = document.getElementById("editor-stage");
  const card = document.getElementById("card");
  const applied = [];
  const errors = [];
  window.addEventListener("error", (e) => errors.push(String(e.message || e.error || "error")));
  window.addEventListener("unhandledrejection", (e) => errors.push(String(e.reason || "rejection")));

  // Minimal test double for Home Assistant's native searchable entity picker.
  // It implements the public ha-entity-picker interface used by the editor
  // (hass, value, includeDomains, label and value-changed events) so the real
  // editor DOM workflow can be exercised in standalone Firefox.
  if (!customElements.get("ha-entity-picker")) {
    class MockEntityPicker extends HTMLElement {
      constructor() {
        super();
        this.attachShadow({ mode: "open" });
        this._hass = null;
        this._value = "";
        this._domains = [];
        this._label = "";
      }
      connectedCallback() { this._render(); }
      set hass(value) { this._hass = value; this._render(); }
      get hass() { return this._hass; }
      set value(value) { this._value = typeof value === "string" ? value : ""; this._render(); }
      get value() { return this._value; }
      set includeDomains(value) { this._domains = Array.isArray(value) ? value : []; this._render(); }
      get includeDomains() { return this._domains; }
      set label(value) { this._label = typeof value === "string" ? value : ""; this._render(); }
      get label() { return this._label; }
      _render() {
        if (!this.shadowRoot) return;
        const states = (this._hass && this._hass.states) || {};
        const ids = Object.keys(states)
          .filter((id) => !this._domains.length || this._domains.includes(id.split(".")[0]))
          .sort();
        if (!this.shadowRoot.querySelector("input")) {
          this.shadowRoot.innerHTML = '<label style="display:flex;flex-direction:column;gap:4px"><span class="mock-picker-label"></span><input type="search" list="mock-picker-list" autocomplete="off" style="width:100%;box-sizing:border-box"><datalist id="mock-picker-list"></datalist></label>';
          const input = this.shadowRoot.querySelector("input");
          input.addEventListener("change", () => {
            this._value = input.value || "";
            this.dispatchEvent(new CustomEvent("value-changed", { detail: { value: this._value }, bubbles: true, composed: true }));
          });
        }
        this.shadowRoot.querySelector(".mock-picker-label").textContent = this._label;
        this.shadowRoot.querySelector("datalist").innerHTML = ids.map((id) => `<option value="${id}"></option>`).join("");
        this.shadowRoot.querySelector("input").value = this._value;
      }
    }
    customElements.define("ha-entity-picker", MockEntityPicker);
  }

  function frames() { return new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))); }
  function applyProfile(name) {
    for (const prop of applied) document.documentElement.style.removeProperty(prop);
    applied.length = 0;
    const profile = profiles[name];
    document.documentElement.style.colorScheme = profile.colorScheme || "light";
    for (const [key, value] of Object.entries(profile)) {
      if (key === "colorScheme") continue;
      const prop = key.startsWith("--") ? key : `--${key}`;
      document.documentElement.style.setProperty(prop, String(value));
      applied.push(prop);
    }
  }
  async function applyScenario(name) {
    const scenario = scenarios[name];
    const config = Object.assign({}, baseConfig, scenario.config || {});
    card.setConfig(config);
    const hass = {
      states: JSON.parse(JSON.stringify(scenario.states)),
      language: "pl",
      locale: { language: "pl" },
      config: { time_zone: "Europe/Warsaw" },
    };
    if (scenario.runtime) {
      hass.callWS = () => {
        if (scenario.runtime.error) return Promise.reject(new Error(scenario.runtime.error));
        return Promise.resolve(JSON.parse(JSON.stringify(scenario.runtime.result)));
      };
    }
    card.hass = hass;
    if (config.runtime && config.runtime.mode !== "disabled") {
      // Tests verify the debounce separately in Node; force the same WS path
      // immediately so every theme/width combo renders the backend result.
      if (card._runtimeDebounceTimer !== null) card._clearRuntimeTimers();
      card._scheduleRuntimeEvaluation(0);
      await new Promise((resolve) => setTimeout(resolve, 10));
      await frames();
    }
  }
  function parseColor(text) {
    if (!text) return null;
    const s = String(text).trim();
    if (s === "transparent") return [0, 0, 0, 0];
    let m = /^rgba?\(([^)]+)\)$/i.exec(s);
    if (m) {
      const p = m[1].split(/[,\s/]+/).filter(Boolean).map(Number);
      if (p.length >= 3 && p.slice(0, 3).every(Number.isFinite)) return [p[0], p[1], p[2], Number.isFinite(p[3]) ? p[3] : 1];
    }
    m = /^color\(srgb\s+([^)]+)\)$/i.exec(s);
    if (m) {
      const p = m[1].split(/[\s/]+/).filter(Boolean).map(Number);
      if (p.length >= 3 && p.slice(0, 3).every(Number.isFinite)) return [p[0] * 255, p[1] * 255, p[2] * 255, Number.isFinite(p[3]) ? p[3] : 1];
    }
    return null;
  }
  function over(fg, bg) {
    const a = fg[3];
    return [fg[0] * a + bg[0] * (1 - a), fg[1] * a + bg[1] * (1 - a), fg[2] * a + bg[2] * (1 - a), 1];
  }
  function luminance(c) {
    return [c[0], c[1], c[2]].map((v) => v / 255).map((x) => (x <= 0.04045 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4))).reduce((sum, x, i) => sum + x * [0.2126, 0.7152, 0.0722][i], 0);
  }
  function contrast(a, b) {
    const la = luminance(a), lb = luminance(b);
    return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
  }
  function parentOf(node) {
    if (node.parentElement) return node.parentElement;
    const root = node.getRootNode ? node.getRootNode() : null;
    return root && root.host ? root.host : null;
  }
  function effectiveBg(el) {
    const layers = [];
    let node = el;
    while (node) {
      const c = parseColor(getComputedStyle(node).backgroundColor);
      if (c && c[3] > 0) layers.push(c);
      node = parentOf(node);
    }
    let base = [255, 255, 255, 1];
    for (let i = layers.length - 1; i >= 0; i--) base = over(layers[i], base);
    return base;
  }
  function textContrast(el) {
    const cs = getComputedStyle(el);
    const fg = parseColor(cs.color);
    if (!fg) return null;
    const bg = effectiveBg(el);
    return contrast(over(fg, bg), bg);
  }
  function styleOf(el, props) {
    if (!el) return null;
    const cs = getComputedStyle(el);
    const out = {};
    for (const prop of props) out[prop] = cs[prop];
    return out;
  }
  function textSnippet(el) {
    return (el.textContent || "").replace(/\s+/g, " ").trim().slice(0, 64);
  }
  function textOf(el) {
    return el ? (el.textContent || "").replace(/\s+/g, " ").trim() : "";
  }
  function rectOf(el) {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
  }
  function clockMetrics(el) {
    if (!el) return null;
    const parts = [...el.querySelectorAll(".po-clock-part")].map((part) => {
      const digits = part.querySelector(".po-clock-digits");
      const label = part.querySelector(".po-clock-label");
      const dr = digits ? digits.getBoundingClientRect() : null;
      const lr = label ? label.getBoundingClientRect() : null;
      return {
        digits: textOf(digits),
        label: textOf(label),
        digitsLeft: dr ? dr.left : null,
        digitsRight: dr ? dr.right : null,
        digitsCenter: dr ? dr.left + dr.width / 2 : null,
        labelLeft: lr ? lr.left : null,
        labelRight: lr ? lr.right : null,
        labelCenter: lr ? lr.left + lr.width / 2 : null,
      };
    });
    return { rect: rectOf(el), text: textOf(el), aria: el.getAttribute("aria-label") || "", parts };
  }
  function gridColumns(container, childSelector) {
    if (!container) return { count: 0, columns: 0, tops: [], lefts: [] };
    const children = [...container.querySelectorAll(childSelector)];
    const rects = children.map((child) => child.getBoundingClientRect());
    const tops = rects.map((r) => Math.round(r.top * 10) / 10);
    const lefts = rects.map((r) => Math.round(r.left * 10) / 10);
    const firstTop = tops.length ? tops[0] : null;
    const columns = tops.filter((top) => Math.abs(top - firstTop) <= 1).length;
    return { count: children.length, columns, tops, lefts };
  }
  function disclosureSnapshot(root) {
    const toggle = root.querySelector(".po-history-toggle");
    const panel = root.querySelector(".po-panel");
    const body = root.querySelector("#po-history-body");
    const chevron = root.querySelector(".po-history-chevron");
    const chevronSvg = chevron ? chevron.querySelector("svg") : null;
    const iconSvg = root.querySelector(".po-history-icon svg");
    const title = root.querySelector(".po-history .po-panel-title");
    const toggleStyle = toggle ? getComputedStyle(toggle) : null;
    const chevronStyle = chevron ? getComputedStyle(chevron) : null;
    const bodyStyle = body ? getComputedStyle(body) : null;
    return {
      present: Boolean(toggle),
      tagName: toggle ? toggle.tagName.toLowerCase() : "",
      type: toggle ? toggle.getAttribute("type") || "" : "",
      expanded: toggle ? toggle.getAttribute("aria-expanded") : null,
      controls: toggle ? toggle.getAttribute("aria-controls") || "" : "",
      panelPresent: Boolean(panel),
      panelExpanded: panel ? panel.getAttribute("data-expanded") : null,
      panelHeight: panel ? panel.getBoundingClientRect().height : null,
      panelBackground: panel ? getComputedStyle(panel).backgroundColor : "",
      bodyPresent: Boolean(body),
      bodyId: body ? body.id : "",
      bodyRole: body ? body.getAttribute("role") || "" : "",
      bodyLabelledby: body ? body.getAttribute("aria-labelledby") || "" : "",
      bodyHidden: body ? Boolean(body.hidden) : null,
      bodyDisplay: bodyStyle ? bodyStyle.display : "",
      bodyHeight: body ? body.getBoundingClientRect().height : null,
      bodyBackground: bodyStyle ? bodyStyle.backgroundColor : "",
      bodyBorderTopColor: bodyStyle ? bodyStyle.borderTopColor : "",
      rows: body ? body.querySelectorAll(".po-event").length : 0,
      rowIds: body ? [...body.querySelectorAll(".po-event")].map((row) => row.getAttribute("data-event-id") || "") : [],
      empty: Boolean(body && body.querySelector(".po-empty")),
      title: textOf(title),
      titleId: title ? title.id : "",
      iconName: iconSvg ? iconSvg.getAttribute("data-icon") || "" : "",
      iconColor: iconSvg ? getComputedStyle(iconSvg).color : "",
      chevronName: chevronSvg ? chevronSvg.getAttribute("data-icon") || "" : "",
      chevronTransform: chevronStyle ? chevronStyle.transform : "",
      chevronTransitionProperty: chevronStyle ? chevronStyle.transitionProperty : "",
      chevronTransitionDuration: chevronStyle ? chevronStyle.transitionDuration : "",
      chevronColor: chevronStyle ? chevronStyle.color : "",
      chevronBackground: chevronStyle ? chevronStyle.backgroundColor : "",
      chevronOutlineStyle: chevronStyle ? chevronStyle.outlineStyle : "",
      toggleBackground: toggleStyle ? toggleStyle.backgroundColor : "",
      toggleColor: toggleStyle ? toggleStyle.color : "",
      toggleHeight: toggle ? toggle.getBoundingClientRect().height : null,
      toggleOutlineStyle: toggleStyle ? toggleStyle.outlineStyle : "",
      toggleOutlineWidth: toggleStyle ? toggleStyle.outlineWidth : "",
      toggleOutlineColor: toggleStyle ? toggleStyle.outlineColor : "",
      toggleOutlineOffset: toggleStyle ? toggleStyle.outlineOffset : "",
      toggleCursor: toggleStyle ? toggleStyle.cursor : "",
      toggleFocused: root.activeElement === toggle,
      focusVisible: toggle ? toggle.matches(":focus-visible") : false,
      promptPresent: Boolean(root.querySelector(".po-terminal-prompt")),
    };
  }
  function headerMetrics(root) {
    const haCard = root.querySelector("ha-card.po-card") || card;
    const cardRect = haCard.getBoundingClientRect();
    const cardStyle = getComputedStyle(haCard);
    const shell = root.querySelector(".po-shell");
    const head = root.querySelector(".po-head");
    const title = root.querySelector(".po-title");
    const topRow = root.querySelector(".po-top-row");
    const pill = root.querySelector('[data-role="grid-pill"]');
    const hero = root.querySelector(".po-hero");
    const shellStyle = shell ? getComputedStyle(shell) : null;
    const headStyle = head ? getComputedStyle(head) : null;
    const topStyle = topRow ? getComputedStyle(topRow) : null;
    const pillStyle = pill ? getComputedStyle(pill) : null;
    const headR = rectOf(head), titleR = rectOf(title), topR = rectOf(topRow), pillR = rectOf(pill), heroR = rectOf(hero);
    return {
      cardLeft: cardRect.left,
      cardTop: cardRect.top,
      cardBorderLeft: parseFloat(cardStyle.borderLeftWidth) || 0,
      cardBorderTop: parseFloat(cardStyle.borderTopWidth) || 0,
      shellPaddingTop: shellStyle ? parseFloat(shellStyle.paddingTop) : null,
      shellPaddingLeft: shellStyle ? parseFloat(shellStyle.paddingLeft) : null,
      headLeft: headR ? headR.left : null,
      headRight: headR ? headR.right : null,
      headTop: headR ? headR.top : null,
      headBottom: headR ? headR.bottom : null,
      headHeight: headR ? headR.height : null,
      headMarginTop: headStyle ? parseFloat(headStyle.marginTop) : null,
      headMarginBottom: headStyle ? parseFloat(headStyle.marginBottom) : null,
      headRowGap: headStyle ? parseFloat(headStyle.rowGap) : null,
      headColumnGap: headStyle ? parseFloat(headStyle.columnGap) : null,
      headMinHeight: headStyle ? parseFloat(headStyle.minHeight) : null,
      titleLeft: titleR ? titleR.left : null,
      titleRight: titleR ? titleR.right : null,
      titleTop: titleR ? titleR.top : null,
      titleBottom: titleR ? titleR.bottom : null,
      titleHeight: titleR ? titleR.height : null,
      topRowLeft: topR ? topR.left : null,
      topRowRight: topR ? topR.right : null,
      topRowTop: topR ? topR.top : null,
      topRowBottom: topR ? topR.bottom : null,
      topRowHeight: topR ? topR.height : null,
      topRowMarginBottom: topStyle ? parseFloat(topStyle.marginBottom) : null,
      topRowPaddingLeft: topStyle ? parseFloat(topStyle.paddingLeft) : null,
      topRowPaddingRight: topStyle ? parseFloat(topStyle.paddingRight) : null,
      pillLeft: pillR ? pillR.left : null,
      pillRight: pillR ? pillR.right : null,
      pillTop: pillR ? pillR.top : null,
      pillBottom: pillR ? pillR.bottom : null,
      pillHeight: pillR ? pillR.height : null,
      pillPaddingLeft: pillStyle ? parseFloat(pillStyle.paddingLeft) : null,
      pillPaddingRight: pillStyle ? parseFloat(pillStyle.paddingRight) : null,
      heroLeft: heroR ? heroR.left : null,
      heroTop: heroR ? heroR.top : null,
      gapTitleBottomToPillTop: titleR && pillR ? pillR.top - titleR.bottom : null,
      gapTopRowBottomToHeroTop: topR && heroR ? heroR.top - topR.bottom : null,
    };
  }
  function findOverlaps(root) {
    const elements = [...root.querySelectorAll(".po-tile, .po-period, .po-stat, .po-panel, .po-notes")];
    const rects = elements.map((el) => ({ el, r: el.getBoundingClientRect() }));
    const overlaps = [];
    for (let i = 0; i < rects.length; i += 1) {
      for (let j = i + 1; j < rects.length; j += 1) {
        const a = rects[i].r, b = rects[j].r;
        const overlapX = Math.min(a.right, b.right) - Math.max(a.left, b.left);
        const overlapY = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        if (overlapX > 0.75 && overlapY > 0.75) {
          overlaps.push({ a: String(rects[i].el.className), b: String(rects[j].el.className), overlapX, overlapY });
        }
      }
    }
    return overlaps;
  }
  function measureLayout(root) {
    const cardRect = card.getBoundingClientRect();
    const overflow = [];
    const clipped = [];
    for (const el of root.querySelectorAll("*")) {
      if (el.tagName.toLowerCase() === "style" || el.closest("svg")) continue;
      const cs = getComputedStyle(el);
      if (cs.display === "none" || cs.visibility === "hidden" || Number(cs.opacity) === 0) continue;
      const rect = el.getBoundingClientRect();
      if (!rect.width && !rect.height) continue;
      if (rect.left < cardRect.left - 1 || rect.right > cardRect.right + 1) {
        if (overflow.length < 12) overflow.push({ cls: String(el.className || el.tagName), left: rect.left, right: rect.right, cardLeft: cardRect.left, cardRight: cardRect.right, text: textSnippet(el) });
      }
      if (!["SCRIPT", "STYLE"].includes(el.tagName) && el.children.length === 0 && (el.textContent || "").trim()) {
        const range = document.createRange();
        range.selectNodeContents(el);
        const tr = range.getBoundingClientRect();
        if (tr.width && (tr.left < rect.left - 1.5 || tr.right > rect.right + 1.5)) {
          if (clipped.length < 12) clipped.push({ cls: String(el.className || el.tagName), text: textSnippet(el), textRect: [tr.left, tr.top, tr.right, tr.bottom], elRect: [rect.left, rect.top, rect.right, rect.bottom] });
        }
      }
      if ((el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1) && cs.overflow !== "visible") {
        if (clipped.length < 12) clipped.push({ cls: String(el.className || el.tagName), scroll: [el.scrollWidth, el.scrollHeight], client: [el.clientWidth, el.clientHeight], text: textSnippet(el), overflow: cs.overflow });
      }
    }
    const heroGrid = gridColumns(root.querySelector(".po-hero"), ":scope > .po-tile");
    const availabilityGrid = gridColumns(root.querySelector(".po-availability"), ":scope > .po-period");
    const statsGrid = gridColumns(root.querySelector(".po-stats"), ":scope > .po-stat");
    const title = root.querySelector(".po-title");
    const pill = root.querySelector('[data-role="grid-pill"]');
    const events = [...root.querySelectorAll(".po-event")].map((event) => {
      const start = event.querySelector(".po-event-start");
      const stop = event.querySelector(".po-event-stop");
      const clock = event.querySelector(".po-event-duration");
      const side = event.querySelector(".po-event-side");
      const badge = event.querySelector(".po-badge");
      return {
        startText: textOf(start),
        stopText: textOf(stop),
        startLeft: start ? start.getBoundingClientRect().left : null,
        stopLeft: stop ? stop.getBoundingClientRect().left : null,
        startRight: start ? start.getBoundingClientRect().right : null,
        stopRight: stop ? stop.getBoundingClientRect().right : null,
        startTop: start ? start.getBoundingClientRect().top : null,
        stopTop: stop ? stop.getBoundingClientRect().top : null,
        duration: clockMetrics(clock),
        durationLeft: clock ? clock.getBoundingClientRect().left : null,
        durationRight: clock ? clock.getBoundingClientRect().right : null,
        durationTop: clock ? clock.getBoundingClientRect().top : null,
        sideRight: side ? side.getBoundingClientRect().right : null,
        badgeText: textOf(badge),
        badgeRight: badge ? badge.getBoundingClientRect().right : null,
        badgeTop: badge ? badge.getBoundingClientRect().top : null,
      };
    });
    const legacySelectors = [".po-brand", ".po-subtitle", ".po-status-strip", ".po-meter", '[data-role="grid-availability"]', '[data-role="backup-power"]', '[data-role="source-pill"]'];
    const legacyText = ["Zasilanie zapasowe", "Dostępność sieci", "Początek", "Koniec", "Ten miesiąc", "Ten rok", "Na podstawie", "Łączny czas", "Ostatnia awaria", "Średni czas awarii", "Łącznie awarii"];
    const cardText = root.textContent || "";
    return {
      width: cardRect.width,
      height: cardRect.height,
      heroColumns: heroGrid.columns,
      heroCount: heroGrid.count,
      availabilityColumns: availabilityGrid.columns,
      availabilityCount: availabilityGrid.count,
      statsColumns: statsGrid.columns,
      statsCount: statsGrid.count,
      overlap: findOverlaps(root),
      overflow,
      clipped,
      rows: events.length,
      empty: Boolean(root.querySelector(".po-terminal .po-empty")),
      activeTiles: root.querySelectorAll(".po-tile--active").length,
      sourceActive: root.querySelector('[data-role="power-source"]')?.getAttribute("data-active") || "",
      statusActive: root.querySelector('[data-role="outage-status"]')?.getAttribute("data-active") || "",
      runtimeActive: root.querySelector('[data-role="battery-runtime"]')?.getAttribute("data-active") || "",
      runtimeState: root.querySelector('[data-role="battery-runtime"]')?.getAttribute("data-state") || "",
      runtimeSource: root.querySelector('[data-role="battery-runtime"]')?.getAttribute("data-source") || "",
      runtimeMode: root.querySelector('[data-role="battery-runtime"]')?.getAttribute("data-mode") || "",
      runtimeEstimate: root.querySelector('[data-role="battery-runtime"]')?.getAttribute("data-estimate") || "",
      runtimeCapacitySource: root.querySelector('[data-role="battery-runtime"]')?.getAttribute("data-capacity-source") || "",
      runtimeSocSource: root.querySelector('[data-role="battery-runtime"]')?.getAttribute("data-soc-source") || "",
      runtimeSocManual: root.querySelector('[data-role="battery-runtime"]')?.getAttribute("data-soc-manual") || "",
      runtimeProfileId: root.querySelector('[data-role="battery-runtime"]')?.getAttribute("data-profile-id") || "",
      runtimeTitle: root.querySelector('[data-role="battery-runtime"]')?.getAttribute("title") || "",
      runtimeText: textOf(root.querySelector('[data-role="battery-runtime"]')),
      runtimeClock: root.querySelector(".po-runtime-clock")?.getAttribute("aria-label") || "",
      runtimeClockMetrics: clockMetrics(root.querySelector(".po-runtime-clock")),
      runtimeTag: textOf(root.querySelector(".po-runtime-tag")),
      runtimeMessage: textOf(root.querySelector(".po-runtime-message")),
      heroAria: root.querySelector(".po-hero")?.getAttribute("aria-label") || "",
      title: textOf(title),
      titleLeft: title ? title.getBoundingClientRect().left : null,
      titleBottom: title ? title.getBoundingClientRect().bottom : null,
      pillText: textOf(pill),
      pillTone: pill?.getAttribute("data-tone") || "",
      pillLeft: pill ? pill.getBoundingClientRect().left : null,
      pillTop: pill ? pill.getBoundingClientRect().top : null,
      hasBrand: Boolean(root.querySelector(".po-brand")),
      hasSubtitle: Boolean(root.querySelector(".po-subtitle")),
      sourceLabel: textOf(root.querySelector(".po-tile--source .po-tile-value")),
      sourceHead: textOf(root.querySelector(".po-tile--source .po-tile-name")),
      statusLabel: textOf(root.querySelector(".po-tile--status .po-tile-value")),
      statusHead: textOf(root.querySelector(".po-tile--status .po-tile-name")),
      statusSub: textOf(root.querySelector(".po-tile--status .po-tile-sub")),
      periodLabels: [...root.querySelectorAll(".po-period .po-tile-name")].map(textOf),
      periodValues: [...root.querySelectorAll(".po-period .po-period-value")].map(textOf),
      periodStates: [...root.querySelectorAll(".po-period")].map((el) => el.getAttribute("data-state") || ""),
      periodTones: [...root.querySelectorAll(".po-period")].map((el) => el.getAttribute("data-tone") || ""),
      statLabels: [...root.querySelectorAll(".po-stat .po-tile-name")].map(textOf),
      lastDate: textOf(root.querySelector(".po-stat--last .po-stat-date")),
      lastTime: textOf(root.querySelector(".po-stat--last .po-stat-time")),
      lastSub: textOf(root.querySelector(".po-stat--last .po-stat-sub")),
      averageClock: clockMetrics(root.querySelector(".po-stat--average .po-clock")),
      averageEmpty: Boolean(root.querySelector(".po-stat--average .po-stat-empty")),
      totalNumber: textOf(root.querySelector(".po-stat--total .po-stat-number")),
      totalUnit: textOf(root.querySelector(".po-stat--total .po-stat-unit")),
      totalTime: textOf(root.querySelector(".po-stat--total .po-stat-total-time")),
      totalEmpty: Boolean(root.querySelector(".po-stat--total .po-stat-empty")),
      notes: root.querySelectorAll(".po-notes li").length,
      historyTitle: textOf(root.querySelector(".po-history .po-panel-title")),
      header: headerMetrics(root),
      disclosure: disclosureSnapshot(root),
      runtimeCount: root.querySelectorAll('[data-role="battery-runtime"]').length,
      runtimeTilePresent: Boolean(root.querySelector(".po-runtime-tile")),
      runtimeLabelPresent: cardText.includes("Czas podtrzymania"),
      noDataText: cardText.includes("Brak danych"),
      hasLegacySelector: legacySelectors.some((selector) => Boolean(root.querySelector(selector))),
      legacyTextFound: legacyText.filter((text) => cardText.includes(text)),
      events,
    };
  }
  function measureContrast(root) {
    const low = [];
    let minimum = 99;
    let checked = 0;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      if (!node.nodeValue || !node.nodeValue.trim()) continue;
      const el = node.parentElement;
      if (!el || el.closest("svg")) continue;
      const cs = getComputedStyle(el);
      if (cs.display === "none" || cs.visibility === "hidden" || Number(cs.opacity) === 0) continue;
      const ratio = textContrast(el);
      if (ratio === null) continue;
      checked += 1;
      const size = parseFloat(cs.fontSize);
      const weight = parseFloat(cs.fontWeight) || 400;
      const large = size >= 24 || (size >= 18.66 && weight >= 700);
      const threshold = large ? 3 : 4.5;
      if (ratio < minimum) minimum = ratio;
      if (ratio + 0.02 < threshold && low.length < 30) {
        low.push({ cls: String(el.className || el.tagName), text: textSnippet(el), ratio: Number(ratio.toFixed(2)), threshold, size, weight, color: cs.color, bg: effectiveBg(el).map((v) => Math.round(v)).join(",") });
      }
    }
    return { checked, minimum: Number(minimum.toFixed(2)), low };
  }
  function styleSnapshot(root) {
    const q = (sel) => root.querySelector(sel);
    const textProps = ["color", "fontFamily", "fontSize", "fontWeight", "letterSpacing", "textTransform", "fontVariantNumeric"];
    return {
      card: styleOf(q("ha-card.po-card") || card, ["backgroundColor", "color", "borderTopColor", "borderTopWidth", "borderTopLeftRadius", "boxShadow", "fontFamily", "fontSize", "fontWeight", "lineHeight", "backdropFilter"]),
      title: styleOf(q(".po-title"), textProps),
      pill: styleOf(q('[data-role="grid-pill"]'), ["color", "backgroundColor", "boxShadow", "borderTopLeftRadius", "fontFamily", "fontWeight", "letterSpacing", "textTransform", "fontSize"]),
      pillDot: styleOf(q('[data-role="grid-pill"] .po-pill-dot'), ["backgroundColor"]),
      tile: styleOf(q(".po-tile--source"), ["backgroundColor", "backgroundImage", "borderTopWidth", "borderTopLeftRadius", "boxShadow", "color", "minHeight"]),
      tileHead: styleOf(q(".po-tile--source .po-tile-head"), textProps),
      tileValue: styleOf(q(".po-tile--source .po-tile-value"), textProps),
      tileSub: styleOf(q(".po-tile--source .po-tile-sub"), ["color", "fontFamily", "fontSize"]),
      statusTile: styleOf(q(".po-tile--status"), ["backgroundColor", "backgroundImage", "borderTopWidth", "borderTopLeftRadius", "boxShadow", "color"]),
      statusValue: styleOf(q(".po-tile--status .po-tile-value"), textProps),
      runtimeTile: styleOf(q(".po-runtime-tile"), ["backgroundColor", "backgroundImage", "borderTopWidth", "borderTopLeftRadius", "boxShadow", "color", "minHeight"]),
      runtimeDigits: styleOf(q(".po-runtime-tile .po-clock-digits"), textProps),
      runtimeLabel: styleOf(q(".po-runtime-tile .po-clock-label"), ["color", "fontFamily", "fontSize"]),
      runtimeHead: styleOf(q(".po-runtime-tile .po-tile-head"), ["color", "fontFamily", "fontWeight"]),
      runtimeTag: styleOf(q(".po-runtime-tag"), ["color", "fontFamily", "fontSize"]),
      runtimeEmpty: styleOf(q(".po-runtime-empty"), ["color", "fontFamily", "fontWeight"]),
      period: styleOf(q(".po-period"), ["backgroundColor", "backgroundImage", "borderTopWidth", "borderTopLeftRadius", "boxShadow", "color", "minHeight"]),
      periodHead: styleOf(q(".po-period .po-tile-head"), textProps),
      periodValue: styleOf(q(".po-period .po-period-value"), textProps),
      periodSummary: styleOf(q(".po-period .po-period-summary"), ["color", "fontFamily", "fontSize"]),
      periodDotOk: styleOf(q('.po-period[data-tone="ok"] .po-status-dot'), ["backgroundColor"]),
      periodDotWarn: styleOf(q('.po-period[data-tone="warn"] .po-status-dot'), ["backgroundColor"]),
      periodDotBad: styleOf(q('.po-period[data-tone="bad"] .po-status-dot'), ["backgroundColor"]),
      periodDotNeutral: styleOf(q('.po-period[data-tone="neutral"] .po-status-dot'), ["backgroundColor"]),
      stat: styleOf(q(".po-stat"), ["backgroundColor", "backgroundImage", "borderTopWidth", "borderTopLeftRadius", "boxShadow", "color", "minHeight"]),
      statHead: styleOf(q(".po-stat .po-tile-head"), textProps),
      lastDate: styleOf(q(".po-stat--last .po-stat-date"), textProps),
      lastTime: styleOf(q(".po-stat--last .po-stat-time"), textProps),
      avgDigits: styleOf(q(".po-stat--average .po-clock-digits"), textProps),
      avgLabel: styleOf(q(".po-stat--average .po-clock-label"), ["color", "fontFamily", "fontSize"]),
      totalNumber: styleOf(q(".po-stat--total .po-stat-number"), textProps),
      totalUnit: styleOf(q(".po-stat--total .po-stat-unit"), ["color", "fontFamily", "fontSize", "fontWeight"]),
      totalTime: styleOf(q(".po-stat--total .po-stat-total-time"), textProps),
      panel: styleOf(q(".po-history .po-panel"), ["backgroundColor", "borderTopLeftRadius", "boxShadow"]),
      historyHeading: styleOf(q(".po-history .po-panel-heading"), ["marginTop", "marginBottom", "marginLeft", "marginRight"]),
      historyToggle: styleOf(q(".po-history-toggle"), ["backgroundColor", "color", "minHeight", "cursor", "borderTopWidth", "borderTopLeftRadius", "borderBottomLeftRadius", "paddingTop", "paddingLeft", "paddingRight", "fontFamily", "fontWeight"]),
      historyIcon: styleOf(q(".po-history-icon"), ["color"]),
      historyIconSvg: styleOf(q(".po-history-icon svg"), ["color", "width", "height"]),
      historyChevron: styleOf(q(".po-history-chevron"), ["color", "backgroundColor", "boxShadow", "borderTopLeftRadius", "width", "height", "transform"]),
      historyChevronSvg: styleOf(q(".po-history-chevron svg"), ["width", "height"]),
      panelTitle: styleOf(q(".po-history .po-panel-title"), textProps),
      terminal: styleOf(q(".po-history .po-terminal"), ["backgroundColor", "borderTopColor", "borderTopWidth", "borderBottomLeftRadius"]),
      eventKey: styleOf(q(".po-history .po-event-key"), textProps),
      eventValue: styleOf(q(".po-history .po-event-value"), textProps),
      eventDigits: styleOf(q(".po-history .po-clock-digits"), textProps),
      eventLabel: styleOf(q(".po-history .po-clock-label"), ["color", "fontFamily", "fontSize"]),
      badgeFinished: styleOf(q(".po-badge--finished"), ["color", "backgroundColor", "fontFamily", "fontWeight", "borderTopLeftRadius", "boxShadow", "textTransform"]),
      badgeOngoing: styleOf(q(".po-badge--ongoing"), ["color", "backgroundColor", "fontWeight"]),
      badgeOngoingDot: styleOf(q(".po-badge--ongoing .po-badge-dot"), ["backgroundColor"]),
    };
  }
  async function measureEditor() {
    if (!editorStage) return null;
    let editor = editorStage.querySelector("power-outages-card-editor");
    if (!editor) {
      editor = document.createElement("power-outages-card-editor");
      editorStage.appendChild(editor);
    }
    editor.setConfig({ title: "Synthetic editor", language: "auto", history_limit: 5, show_history: true, compact: false });
    editor.hass = { states: scenarios.healthy.states, language: "pl", locale: { language: "pl" }, config: { time_zone: "Europe/Warsaw" } };
    await frames();
    const input = editor.shadowRoot.querySelector('input[data-key="title"]');
    input.focus();
    await new Promise((resolve) => setTimeout(resolve, 260));
    await frames();
    const focused = {
      active: editor.shadowRoot.activeElement === input,
      outlineColor: getComputedStyle(input).outlineColor,
      outlineStyle: getComputedStyle(input).outlineStyle,
      outlineWidth: getComputedStyle(input).outlineWidth,
      outlineOffset: getComputedStyle(input).outlineOffset,
      borderColor: getComputedStyle(input).borderTopColor,
      backgroundColor: getComputedStyle(input).backgroundColor,
    };
    input.blur();
    return { root: styleOf(editor.shadowRoot.querySelector(".po-editor"), ["color", "fontFamily", "fontSize"]), fieldLabel: styleOf(editor.shadowRoot.querySelector(".po-field"), ["color", "fontSize"]), focused };
  }
  function editorSnapshot(editor) {
    const root = editor.shadowRoot;
    const q = (sel) => root.querySelector(sel);
    const pickers = [...root.querySelectorAll("ha-entity-picker[data-runtime-field]")].map((picker) => ({
      field: picker.dataset.runtimeField,
      hasHass: Boolean(picker.hass && picker.hass.states),
      domains: Array.isArray(picker.includeDomains) ? picker.includeDomains.slice() : [],
      label: picker.label || "",
      value: picker.value || "",
      inputValue: picker.shadowRoot && picker.shadowRoot.querySelector("input")
        ? picker.shadowRoot.querySelector("input").value
        : null,
      optionCount: picker.shadowRoot && picker.shadowRoot.querySelector("datalist")
        ? picker.shadowRoot.querySelector("datalist").querySelectorAll("option").length
        : 0,
    }));
    const numbers = [...root.querySelectorAll("[data-runtime-kind='number']")].map((input) => ({
      field: input.dataset.runtimeField,
      value: input.value,
      min: input.getAttribute("min"),
      max: input.getAttribute("max"),
      step: input.getAttribute("step"),
      placeholder: input.getAttribute("placeholder"),
    }));
    const selects = [...root.querySelectorAll("select[data-runtime-kind='select']")].map((select) => ({
      field: select.dataset.runtimeField,
      value: select.value,
      options: [...select.options].map((option) => option.value),
      labels: [...select.options].map((option) => textOf(option)),
    }));
    const fields = [...root.querySelectorAll("[data-runtime-field]")].map((el) => el.dataset.runtimeField);
    const section = q(".po-runtime-section");
    const editorRoot = q(".po-editor");
    return {
      hasSection: Boolean(section),
      heading: textOf(q(".po-editor-section-title")),
      description: textOf(q(".po-runtime-section-description")),
      modeValue: q("#po-runtime-mode") ? q("#po-runtime-mode").value : "",
      modeOptions: q("#po-runtime-mode") ? [...q("#po-runtime-mode").options].map((o) => o.value) : [],
      modeOptionLabels: q("#po-runtime-mode") ? [...q("#po-runtime-mode").options].map((o) => textOf(o)) : [],
      pickers,
      numbers,
      selects,
      fields,
      fieldCount: fields.length,
      groups: [...root.querySelectorAll("[data-runtime-group]")].map((group) => group.dataset.runtimeGroup),
      advancedOpen: Boolean(q("[data-runtime-advanced]") && q("[data-runtime-advanced]").open),
      profileText: textOf(q("[data-runtime-profile-slot]")),
      sourcesText: textOf(q("[data-runtime-sources-slot]")),
      sectionText: textOf(section),
      hasSubmitOrNext: Boolean(q("button[type='submit'], .po-runtime-next, [data-action='next']")),
      config: JSON.parse(JSON.stringify(editor.getConfig())),
      editorOverflow: Boolean(section && editorRoot && (section.scrollWidth > section.clientWidth + 1 || editorRoot.scrollWidth > editorRoot.clientWidth + 1)),
    };
  }

  async function exerciseEditor() {
    const host = document.createElement("div");
    editorStage.appendChild(host);
    const editor = document.createElement("power-outages-card-editor");
    host.appendChild(editor);
    const events = [];
    editor.addEventListener("config-changed", (event) => events.push(JSON.parse(JSON.stringify(event.detail.config))));
    const states = JSON.parse(JSON.stringify(scenarios.runtime_calculated.states));
    const stamp = "2026-12-31T10:00:00.000Z";
    const addState = (id, value, attrs) => {
      states[id] = { state: value, attributes: attrs, last_changed: stamp, last_updated: stamp, last_reported: stamp };
    };
    addState("sensor.deye_falownik_load_power", "1504", { friendly_name: "Deye Load Power", unit_of_measurement: "W", device_class: "power", state_class: "measurement" });
    addState("sensor.deye_falownik_battery", "80", { friendly_name: "Deye Battery", unit_of_measurement: "%", device_class: "battery", state_class: "measurement" });
    addState("sensor.custom_house_load", "1800", { friendly_name: "Custom House Load", unit_of_measurement: "W", device_class: "power", state_class: "measurement" });
    addState("sensor.custom_battery_soc", "72", { friendly_name: "Custom Battery SOC", unit_of_measurement: "%", device_class: "battery", state_class: "measurement" });
    addState("sensor.battery_bank_capacity", "20", { friendly_name: "Battery Bank Capacity", unit_of_measurement: "kWh", device_class: "energy_storage", state_class: "measurement" });
    addState("sensor.battery_nominal_voltage", "51.2", { friendly_name: "Battery nominal voltage", unit_of_measurement: "V", device_class: "voltage", state_class: "measurement" });
    addState("sensor.battery_pack_capacity_ah", "314", { friendly_name: "Battery Pack Capacity", unit_of_measurement: "Ah", state_class: "measurement" });
    addState("sensor.battery_module_energy", "16", { friendly_name: "Battery Module Energy", unit_of_measurement: "kWh", device_class: "energy_storage", state_class: "measurement" });
    addState("number.deye_falownik_battery_shutdown_soc", "10", { friendly_name: "Battery Shutdown SOC", unit_of_measurement: "%" });
    addState("sensor.reliable_efficiency", "92", { friendly_name: "Reliable Efficiency", unit_of_measurement: "%", state_class: "measurement" });
    const previewCalls = [];
    const previewFor = (payload) => {
      const profileDetails = {
        source: "profile", label_key: "device_profile", profile_id: "deye_se_f16_c_lv",
        manufacturer: "Deye", model: "SE-F16-C LV", chemistry: "LiFePO4", nominal_voltage_v: 51.2,
        nominal_capacity_ah: 314, nominal_energy_kwh: 16.0768, catalog_capacity_kwh: 16,
        usable_energy_kwh: 14.4, calculation_capacity_kwh: 16, capacity_kwh: 16,
        modules: Number.isFinite(payload.modules) ? payload.modules : 1,
        modules_source: Number.isFinite(payload.modules) ? "manual" : "profile",
        topology: "parallel", selected_by_user: Boolean(payload.profile),
        capacity_basis: "Deye manual: nominal energy 16 kWh, recommended DoD 90 %; reserve subtracted once.",
      };
      let details = profileDetails;
      if (payload.capacity_source === "manual") {
        details = { source: "manual", label_key: "manual", capacity_kwh: Number.isFinite(payload.capacity_kwh) ? payload.capacity_kwh : null, capacity_basis: "Manual capacity." };
      } else if (payload.capacity_source === "entity") {
        details = { source: "entity", label_key: "entity", entity_id: payload.capacity_entity || null, capacity_kwh: 20, capacity_basis: "Entity capacity." };
      } else if (payload.capacity_source === "calculated") {
        details = { source: "calculated", label_key: "calculated_bms", calculation: payload.capacity_calculation || "voltage_ah", capacity_kwh: 16.0768, capacity_basis: "Calculated from BMS data." };
      }
      const socManual = payload.soc_source === "manual";
      const capacityLabel = details.label_key;
      return {
        mode: "calculated", enabled: true, status: "ok", value: 19152, source: "estimate", estimate: true, schema_version: 2,
        valid_until: null, capacity_source: details.source, capacity_details: details, profile: details.source === "profile" ? {
          id: "deye_se_f16_c_lv", manufacturer: "Deye", model: "SE-F16-C LV", default_modules: 1,
        } : null,
        recognition: details.source === "profile" ? {
          recognized: true, status: "recognized", profile_id: "deye_se_f16_c_lv", source: "device_registry_model",
          inverter: { manufacturer: "Deye", model: "SG0*LP3" },
        } : {
          recognized: false, status: "unknown_battery_model", inverter: { manufacturer: "Deye", model: "SG0*LP3" },
        },
        available_profiles: [{ id: "deye_se_f16_c_lv", manufacturer: "Deye", model: "SE-F16-C LV", default_modules: 1 }],
        sources: {
          load: { source: "entity", label_key: "entity", entity_id: payload.load_entity || null, value_w: 2000 },
          soc: socManual ? { source: "manual", label_key: "manual", value: payload.soc_value, manual: true, static_warning: true } : { source: "entity", label_key: "entity", entity_id: payload.soc_entity || null, value: 80 },
          capacity: { source: details.source, label_key: capacityLabel, capacity_kwh: details.capacity_kwh, modules: details.modules || null },
          min_soc: { source: payload.min_soc_source === "entity" ? "entity" : (payload.min_soc_source === "manual" ? "manual" : "default"), label_key: payload.min_soc_source === "entity" ? "entity" : (payload.min_soc_source === "manual" ? "manual" : "default"), value: Number.isFinite(payload.min_soc) && payload.min_soc_source !== "default" ? payload.min_soc : 10 },
          efficiency: { source: payload.efficiency_source === "entity" ? "entity" : (payload.efficiency_source === "manual" ? "manual" : "default"), label_key: payload.efficiency_source === "entity" ? "entity" : (payload.efficiency_source === "manual" ? "manual" : "default"), value: Number.isFinite(payload.efficiency) && payload.efficiency_source !== "default" ? payload.efficiency : 95, manufacturer_measurement: false },
        },
      };
    };
    const hass = {
      states,
      language: "pl",
      locale: { language: "pl" },
      config: { time_zone: "Europe/Warsaw" },
      callWS: (payload) => {
        previewCalls.push(JSON.parse(JSON.stringify(payload)));
        return Promise.resolve(previewFor(payload));
      },
    };
    editor.setConfig({ title: "Synthetic editor", language: "pl", show_history: true, history_limit: 5, compact: false });
    editor.hass = hass;
    await frames();
    const initial = editorSnapshot(editor);

    // Switch to automatic calculation directly on the same screen.
    let modeSelect = editor.shadowRoot.querySelector("#po-runtime-mode");
    modeSelect.value = "calculated";
    modeSelect.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    await frames();
    await new Promise((resolve) => setTimeout(resolve, 20));
    await frames();
    const calculated = editorSnapshot(editor);
    const calcEventCount = events.length;

    // Change load and SOC entity pickers through real DOM value-changed events.
    for (const [field, value] of [["load_entity", "sensor.custom_house_load"], ["soc_entity", "sensor.custom_battery_soc"]]) {
      const picker = editor.shadowRoot.querySelector(`ha-entity-picker[data-runtime-field='${field}']`);
      const input = picker.shadowRoot.querySelector("input");
      input.value = value;
      input.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
      await frames();
    }
    await new Promise((resolve) => setTimeout(resolve, 20));
    await frames();

    // Switch capacity source to manual through the real select, validate numeric input.
    let capacitySource = editor.shadowRoot.querySelector("#po-runtime-capacity_source");
    capacitySource.value = "manual";
    capacitySource.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    await frames();
    const manualCapacitySnapshot = editorSnapshot(editor);
    const setNumber = async (field, value) => {
      const input = editor.shadowRoot.querySelector(`[data-runtime-kind='number'][data-runtime-field='${field}']`);
      input.focus();
      input.value = value;
      input.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
      await frames();
      return { validity: input.validationMessage || "", value: input.value };
    };
    const invalidCapacity = await setNumber("capacity_kwh", "0");
    const invalidEventCount = events.length;
    const invalidConfig = JSON.parse(JSON.stringify(editor.getConfig()));
    const capacityInput = editor.shadowRoot.querySelector("[data-runtime-kind='number'][data-runtime-field='capacity_kwh']");
    capacityInput.focus();
    await new Promise((resolve) => setTimeout(resolve, 260));
    await frames();
    const numberFocus = {
      active: editor.shadowRoot.activeElement === capacityInput,
      outlineStyle: getComputedStyle(capacityInput).outlineStyle,
      outlineWidth: getComputedStyle(capacityInput).outlineWidth,
      outlineOffset: getComputedStyle(capacityInput).outlineOffset,
      outlineColor: getComputedStyle(capacityInput).outlineColor,
    };
    await setNumber("capacity_kwh", "10");

    // Advanced parameters are collapsed by default; open and edit them.
    const advancedBefore = Boolean(editor.shadowRoot.querySelector("[data-runtime-advanced]").open);
    const details = editor.shadowRoot.querySelector("[data-runtime-advanced]");
    details.open = true;
    details.dispatchEvent(new Event("toggle", { bubbles: true }));
    await frames();
    await setNumber("min_soc", "20");
    await setNumber("efficiency", "90");

    // Manual SOC source with static value warning.
    const socSource = editor.shadowRoot.querySelector("#po-runtime-soc_source");
    socSource.value = "manual";
    socSource.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    await frames();
    const manualSocSnapshot = editorSnapshot(editor);
    await setNumber("soc_value", "75");
    await new Promise((resolve) => setTimeout(resolve, 20));
    await frames();
    const edited = editorSnapshot(editor);

    // Re-open the saved config in a fresh editor: values must be restored.
    const host2 = document.createElement("div");
    editorStage.appendChild(host2);
    const reopened = document.createElement("power-outages-card-editor");
    host2.appendChild(reopened);
    reopened.setConfig(JSON.parse(JSON.stringify(editor.getConfig())));
    reopened.hass = hass;
    await frames();
    await new Promise((resolve) => setTimeout(resolve, 20));
    await frames();
    const reopenedSnapshot = editorSnapshot(reopened);

    // Sensor, disabled and back to calculated keep stored values.
    modeSelect = reopened.shadowRoot.querySelector("#po-runtime-mode");
    modeSelect.value = "sensor";
    modeSelect.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    await frames();
    const sensorMode = editorSnapshot(reopened);
    modeSelect = reopened.shadowRoot.querySelector("#po-runtime-mode");
    modeSelect.value = "disabled";
    modeSelect.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    await frames();
    const disabledMode = editorSnapshot(reopened);
    modeSelect = reopened.shadowRoot.querySelector("#po-runtime-mode");
    modeSelect.value = "calculated";
    modeSelect.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    await frames();
    await new Promise((resolve) => setTimeout(resolve, 20));
    await frames();
    const backToCalculated = editorSnapshot(reopened);

    // Recognised profile editor with automatic capacity on another editor stage.
    const profileHost = document.createElement("div");
    editorStage.appendChild(profileHost);
    const profileEditor = document.createElement("power-outages-card-editor");
    profileHost.appendChild(profileEditor);
    profileEditor.setConfig({
      title: "Profile editor", language: "pl", show_history: true, history_limit: 5, compact: false,
      runtime: {
        mode: "calculated", load_entity: "sensor.deye_falownik_load_power", soc_source: "entity",
        soc_entity: "sensor.deye_falownik_battery", capacity_source: "auto",
        min_soc_source: "default", efficiency_source: "default",
      },
    });
    profileEditor.hass = hass;
    await frames();
    await new Promise((resolve) => setTimeout(resolve, 20));
    await frames();
    const profileAuto = editorSnapshot(profileEditor);
    const profileSelect = profileEditor.shadowRoot.querySelector("#po-runtime-profile");
    profileSelect.value = "deye_se_f16_c_lv";
    profileSelect.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    await frames();
    await new Promise((resolve) => setTimeout(resolve, 20));
    await frames();
    const profileSelected = editorSnapshot(profileEditor);

    // Narrow viewport: runtime section must not overflow the editor.
    editorStage.style.width = "380px";
    await frames();
    const narrow = editorSnapshot(editor);
    const narrowProfile = editorSnapshot(profileEditor);
    editorStage.style.width = "";

    return {
      initial,
      calculated,
      calcEventCount,
      manualCapacitySnapshot,
      manualSocSnapshot,
      profileAuto,
      profileSelected,
      previewCalls,
      edited,
      eventsCount: events.length,
      invalidCapacity,
      invalidEventCount,
      invalidConfig,
      numberFocus,
      advancedBefore,
      reopened: reopenedSnapshot,
      sensorMode,
      disabledMode,
      backToCalculated,
      narrow,
      narrowProfile,
      lastEventConfig: events.length ? events[events.length - 1] : null,
    };
  }

  async function measureEditorResponsive() {
    if (!editorStage) return [];
    const host = document.createElement("div");
    host.style.width = "100%";
    editorStage.appendChild(host);
    const editor = document.createElement("power-outages-card-editor");
    host.appendChild(editor);
    const baseStates = JSON.parse(JSON.stringify(scenarios.runtime_calculated.states));
    const preview = JSON.parse(JSON.stringify(scenarios.runtime_profile_manual_soc.runtime.result));
    preview.soc_manual = false;
    preview.sources.soc = { source: "entity", label_key: "entity", entity_id: "sensor.synthetic_battery_soc", value: 80 };
    const previewCalls = [];
    const hass = {
      states: baseStates,
      language: "pl",
      locale: { language: "pl" },
      config: { time_zone: "Europe/Warsaw" },
      callWS: (payload) => {
        previewCalls.push(JSON.parse(JSON.stringify(payload)));
        return Promise.resolve(JSON.parse(JSON.stringify(preview)));
      },
    };
    editor.setConfig({
      title: "Synthetic editor",
      language: "pl",
      runtime: {
        mode: "calculated",
        load_entity: "sensor.synthetic_house_load",
        soc_source: "entity",
        soc_entity: "sensor.synthetic_battery_soc",
        capacity_source: "auto",
        min_soc_source: "default",
        efficiency_source: "default",
      },
    });
    editor.hass = hass;
    const records = [];
    for (const profile of ["halcyon-modern-dark", "ha-default-light", "ha-default-dark"]) {
      applyProfile(profile);
      for (const width of widths) {
        editorStage.style.width = width + "px";
        editorStage.style.maxWidth = "100%";
        host.style.width = "100%";
        await frames();
        await new Promise((resolve) => setTimeout(resolve, 10));
        await frames();
        const root = editor.shadowRoot;
        for (let attempt = 0; attempt < 25; attempt += 1) {
          if (textOf(root.querySelector("[data-runtime-profile-slot]")).includes("Rozpoznany profil")) break;
          await new Promise((resolve) => setTimeout(resolve, 20));
          await frames();
        }
        const editorEl = root.querySelector(".po-editor");
        const containerRect = editorEl.getBoundingClientRect();
        const overflow = [];
        const clipped = [];
        for (const el of root.querySelectorAll("*")) {
          if (el.tagName.toLowerCase() === "style") continue;
          const cs = getComputedStyle(el);
          if (cs.display === "none" || cs.visibility === "hidden" || Number(cs.opacity) === 0) continue;
          const rect = el.getBoundingClientRect();
          if (!rect.width && !rect.height) continue;
          if (rect.left < containerRect.left - 1 || rect.right > containerRect.right + 1) {
            if (overflow.length < 10) overflow.push({ cls: String(el.className || el.tagName), left: rect.left, right: rect.right, container: [containerRect.left, containerRect.right] });
          }
          if (["SPAN", "P", "DT", "DD", "LABEL", "LEGEND", "SUMMARY"].includes(el.tagName) && el.children.length === 0 && (el.textContent || "").trim()) {
            const range = document.createRange();
            range.selectNodeContents(el);
            const tr = range.getBoundingClientRect();
            if (tr.width && (tr.left < rect.left - 1.5 || tr.right > rect.right + 1.5)) {
              if (clipped.length < 10) clipped.push({ cls: String(el.className || el.tagName), text: textSnippet(el) });
            }
          }
        }
        const section = root.querySelector(".po-runtime-section");
        records.push({
          profile,
          width,
          heading: textOf(root.querySelector(".po-editor-section-title")),
          description: textOf(root.querySelector(".po-runtime-section-description")),
          editorWidth: containerRect.width,
          editorLeft: containerRect.left,
          editorRight: containerRect.right,
          overflow,
          clipped,
          scrollOverflow: editorEl.scrollWidth > editorEl.clientWidth + 1 || (section && section.scrollWidth > section.clientWidth + 1),
          profileText: textOf(root.querySelector("[data-runtime-profile-slot]")),
          sourcesText: textOf(root.querySelector("[data-runtime-sources-slot]")),
          sectionText: textOf(section),
          color: getComputedStyle(editorEl).color,
          backgroundColor: effectiveBg(editorEl).map((v) => Math.round(v)).join(","),
          pickerCount: root.querySelectorAll("ha-entity-picker").length,
          groupCount: root.querySelectorAll("[data-runtime-group]").length,
          customElementConnected: Boolean(editorEl && editorEl.isConnected),
          previewCalls: previewCalls.length,
          hasPreview: Boolean(editor._profilePreview),
        });
      }
    }
    editorStage.style.width = "";
    editorStage.style.maxWidth = "";
    host.remove();
    applyProfile("halcyon-modern-dark");
    return records;
  }

  async function exerciseRuntimeCards() {
    const host = document.createElement("div");
    host.id = "runtime-stage";
    host.style.width = "820px";
    host.style.maxWidth = "100%";
    host.style.margin = "24px auto 0";
    document.body.appendChild(host);
    const calls = [];
    const baseStates = JSON.parse(JSON.stringify(scenarios.runtime_calculated.states));
    const makeHass = (label, loadValue, socValue, result, fail) => {
      const states = JSON.parse(JSON.stringify(baseStates));
      states["sensor.house_a_load"] = { state: loadValue, attributes: { unit_of_measurement: "W", device_class: "power" }, last_updated: "2026-12-31T10:00:00.000Z" };
      states["sensor.house_a_soc"] = { state: socValue, attributes: { unit_of_measurement: "%", device_class: "battery" }, last_updated: "2026-12-31T10:00:00.000Z" };
      return {
        states,
        language: "pl",
        locale: { language: "pl" },
        config: { time_zone: "Europe/Warsaw" },
        callWS: (payload) => {
          calls.push({ label, payload: JSON.parse(JSON.stringify(payload)) });
          if (fail) return Promise.reject(new Error("synthetic transport error"));
          return Promise.resolve(JSON.parse(JSON.stringify(result)));
        },
      };
    };
    const configA = { runtime: { mode: "calculated", load_entity: "sensor.house_a_load", soc_entity: "sensor.house_a_soc", capacity_kwh: 16, min_soc: 10, efficiency: 95 } };
    const configB = { runtime: { mode: "calculated", load_entity: "sensor.house_a_load", soc_entity: "sensor.house_a_soc", capacity_kwh: 10, min_soc: 20, efficiency: 90 } };
    const cardA = document.createElement("power-outages-card");
    const cardB = document.createElement("power-outages-card");
    const cardError = document.createElement("power-outages-card");
    const cardDisabled = document.createElement("power-outages-card");
    for (const el of [cardA, cardB, cardError, cardDisabled]) host.appendChild(el);
    cardA.setConfig(Object.assign({ title: "Card A" }, configA));
    cardB.setConfig(Object.assign({ title: "Card B" }, configB));
    cardError.setConfig(Object.assign({ title: "Card error" }, configA));
    cardDisabled.setConfig({ title: "Card disabled", runtime: { mode: "disabled" } });
    const resultA = { mode: "calculated", enabled: true, status: "ok", value: 19152, source: "estimate", estimate: true, valid_until: null };
    const resultB = { mode: "calculated", enabled: true, status: "ok", value: 25920, source: "estimate", estimate: true, valid_until: null };
    cardA.hass = makeHass("A", "2000", "80", resultA, false);
    cardB.hass = makeHass("B", "500", "60", resultB, false);
    cardError.hass = makeHass("error", "2000", "80", resultA, true);
    cardDisabled.hass = makeHass("disabled", "2000", "80", resultA, false);
    await new Promise((resolve) => setTimeout(resolve, 140));
    await frames();
    const snapshot = (el) => {
      const root = el.shadowRoot;
      const tile = root.querySelector('[data-role="battery-runtime"]');
      return {
        title: textOf(root.querySelector(".po-title")),
        hasTile: Boolean(tile),
        state: tile ? tile.getAttribute("data-state") : "",
        mode: tile ? tile.getAttribute("data-mode") : "",
        estimate: tile ? tile.getAttribute("data-estimate") : "",
        clock: root.querySelector(".po-runtime-clock") ? root.querySelector(".po-runtime-clock").getAttribute("aria-label") : "",
        tag: textOf(root.querySelector(".po-runtime-tag")),
        text: textOf(tile),
      };
    };
    const before = { a: snapshot(cardA), b: snapshot(cardB), error: snapshot(cardError), disabled: snapshot(cardDisabled) };
    const callsBeforeDisable = calls.length;
    cardA.setConfig(Object.assign({ title: "Card A" }, configA, { runtime: { mode: "disabled" } }));
    await new Promise((resolve) => setTimeout(resolve, 140));
    await frames();
    const afterDisable = { a: snapshot(cardA), b: snapshot(cardB), callsAdded: calls.length - callsBeforeDisable };
    return {
      before,
      afterDisable,
      calls,
      errors: errors.slice(),
    };
  }

  async function run() {
    const records = [];
    const profileNames = Object.keys(profiles);
    const scenarioNames = Object.keys(scenarios);
    const styled = new Set(["healthy", "active_outage", "runtime_no_load", "unavailable", "degraded"]);
    for (const profile of profileNames) {
      applyProfile(profile);
      for (const width of widths) {
        stage.style.width = width + "px";
        for (const scenario of scenarioNames) {
          await applyScenario(scenario);
          await frames();
          const root = card.shadowRoot;
          const record = {
            profile,
            width,
            scenario,
            layout: measureLayout(root),
            contrast: measureContrast(root),
            errors: [],
            styles: styled.has(scenario) ? styleSnapshot(root) : null,
          };
          records.push(record);
        }
      }
    }
    applyProfile("halcyon-modern-dark");
    stage.style.width = "820px";
    await applyScenario("healthy");
    await frames();
    const editor = await measureEditor();
    const editorRuntime = await exerciseEditor();
    const editorLayouts = await measureEditorResponsive();
    const runtimeCards = await exerciseRuntimeCards();
    return { records, editor, editorRuntime, editorLayouts, runtimeCards, errors, profileCount: profileNames.length, scenarioNames };
  }
  window.__PO_TEST_HOOK__ = {
    prepHover: async (profile, scenario, width, selector) => {
      applyProfile(profile);
      stage.style.width = width + "px";
      await applyScenario(scenario);
      await frames();
      window.scrollTo(0, 0);
      const el = card.shadowRoot.querySelector(selector);
      el.scrollIntoView({ block: "center" });
      await frames();
      const rect = el.getBoundingClientRect();
      return { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2, before: getComputedStyle(el).backgroundColor };
    },
    readHover: (selector) => {
      const el = card.shadowRoot.querySelector(selector);
      return { hover: el.matches(":hover"), bg: getComputedStyle(el).backgroundColor };
    },
    readVar: (selector, prop) => {
      const el = selector ? card.shadowRoot.querySelector(selector) : card;
      return getComputedStyle(el).getPropertyValue(prop).trim();
    },
    prepareDisclosure: async (profile, scenario, width) => {
      applyProfile(profile);
      stage.style.width = width + "px";
      await applyScenario(scenario);
      await frames();
      // Let the history toggle's 160ms theme transition settle before sampling.
      await new Promise((resolve) => setTimeout(resolve, 260));
      window.scrollTo(0, 0);
      const root = card.shadowRoot;
      const toggle = root.querySelector(".po-history-toggle");
      document.body.focus();
      toggle.focus();
      await frames();
      return disclosureSnapshot(root);
    },
    readDisclosure: () => disclosureSnapshot(card.shadowRoot),
    clickDisclosure: () => {
      const toggle = card.shadowRoot.querySelector(".po-history-toggle");
      toggle.click();
      return true;
    },
    readReducedMotionRule: () => {
      const style = card.shadowRoot.querySelector("style");
      const text = style ? style.textContent : "";
      return {
        matches: window.matchMedia("(prefers-reduced-motion: reduce)").matches,
        hasReduceRule: /@media\s*\(prefers-reduced-motion:\s*reduce\)[\s\S]*?\.po-history-chevron\s*\{[^}]*transition:\s*none\s*!important/.test(text),
      };
    },
  };
  window.addEventListener("load", async () => {
    try {
      const result = await run();
      await fetch("/metrics", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(result) });
    } catch (error) {
      await fetch("/metrics", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ fatal: String(error && error.stack || error) }) });
    }
  });
})();
"""

PAGE = """<!doctype html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
html, body { margin: 0; padding: 0; background-color: var(--primary-background-color, #111); color: var(--primary-text-color, #111); font-family: var(--ha-font-family-body, var(--halcyon-font, sans-serif)); }
body { padding: 20px; box-sizing: border-box; }
#stage { width: 820px; max-width: 100%; margin: 0 auto; }
#editor-stage { width: 520px; max-width: 100%; margin: 24px auto 0; }
</style>
</head>
<body>
<div id="stage"><power-outages-card id="card"></power-outages-card></div>
<div id="editor-stage"></div>
<script>window.__PO_PROFILES__ = __PROFILES__; window.__PO_SCENARIOS__ = __SCENARIOS__; window.__PO_BASE_CONFIG__ = __CONFIG__;</script>
<script src="./card.js"></script>
<script>__METRICS__</script>
</body>
</html>
"""


class _Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, directory=None, q=None, **kwargs):
        self.q = q
        super().__init__(*args, directory=directory, **kwargs)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8")
        self.q.put(json.loads(raw))
        self.send_response(204)
        self.end_headers()

    def log_message(self, *args):
        return


class _Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


class _MarionetteClient:
    def __init__(self, port: int, timeout: float = 20.0):
        self.sock = None
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                self.sock = socket.create_connection(("127.0.0.1", port), timeout=1)
                break
            except OSError:
                time.sleep(0.05)
        if self.sock is None:
            raise RuntimeError("Marionette port did not open")
        self.sock.settimeout(120)
        self.buf = b""
        self.seq = 0
        self._read()

    def _read(self):
        while b":" not in self.buf:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise RuntimeError("Marionette connection closed")
            self.buf += chunk
        size, rest = self.buf.split(b":", 1)
        size = int(size)
        while len(rest) < size:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise RuntimeError("Marionette response truncated")
            rest += chunk
        packet, self.buf = rest[:size], rest[size:]
        return json.loads(packet.decode("utf-8"))

    def call(self, name: str, params: dict):
        self.seq += 1
        data = json.dumps([0, self.seq, name, params]).encode("utf-8")
        self.sock.sendall(str(len(data)).encode("ascii") + b":" + data)
        response = self._read()
        if len(response) >= 4 and response[2]:
            raise RuntimeError(f"{name}: {response[2]}")
        return response[3]

    def close(self):
        if self.sock is not None:
            try:
                self.sock.close()
            finally:
                self.sock = None


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def _perform_hover(client, profile: str, scenario: str, width: int, selector: str) -> dict:
    hover_prep = client.call(
        "WebDriver:ExecuteAsyncScript",
        {
            "script": (
                "const done = arguments[arguments.length - 1];"
                "window.__PO_TEST_HOOK__.prepHover(arguments[0], arguments[1], arguments[2], arguments[3])"
                ".then(done, (error) => done({error: String(error)}));"
            ),
            "args": [profile, scenario, width, selector],
        },
    )
    prep_value = hover_prep.get("value", hover_prep) if isinstance(hover_prep, dict) else hover_prep
    if not isinstance(prep_value, dict) or "error" in prep_value:
        return (
            prep_value if isinstance(prep_value, dict) else {"error": "invalid hover preparation"}
        )
    client.call(
        "WebDriver:PerformActions",
        {
            "actions": [
                {
                    "type": "pointer",
                    "id": "hover-pointer",
                    "parameters": {"pointerType": "mouse"},
                    "actions": [
                        {
                            "type": "pointerMove",
                            "duration": 0,
                            "x": float(prep_value["x"]),
                            "y": float(prep_value["y"]),
                            "origin": "viewport",
                        },
                        {"type": "pause", "duration": 200},
                    ],
                }
            ]
        },
    )
    hover_read = client.call(
        "WebDriver:ExecuteScript",
        {"script": "return window.__PO_TEST_HOOK__.readHover(arguments[0]);", "args": [selector]},
    )
    read_value = hover_read.get("value", hover_read) if isinstance(hover_read, dict) else hover_read
    return {"before": prep_value["before"], **(read_value or {})}


def _unwrap_marionette(response):
    if isinstance(response, dict) and "value" in response:
        return response["value"]
    return response


def _read_disclosure(client) -> dict:
    response = client.call(
        "WebDriver:ExecuteScript",
        {"script": "return window.__PO_TEST_HOOK__.readDisclosure();", "args": []},
    )
    return _unwrap_marionette(response) or {}


def _exercise_disclosure(client, profile: str, width: int) -> dict:
    # Move the pointer away so a lingering :hover from the hover suite cannot tint the header.
    client.call(
        "WebDriver:PerformActions",
        {
            "actions": [
                {
                    "type": "pointer",
                    "id": "hover-pointer",
                    "parameters": {"pointerType": "mouse"},
                    "actions": [
                        {"type": "pointerMove", "duration": 0, "x": 0, "y": 0, "origin": "viewport"}
                    ],
                }
            ]
        },
    )
    prepared = client.call(
        "WebDriver:ExecuteAsyncScript",
        {
            "script": (
                "const done = arguments[arguments.length - 1];"
                "window.__PO_TEST_HOOK__.prepareDisclosure(arguments[0], arguments[1], arguments[2])"
                ".then(done, (error) => done({error: String(error)}));"
            ),
            "args": [profile, "healthy", width],
        },
    )
    before = _unwrap_marionette(prepared) or {}
    if "error" in before:
        return {"error": before["error"]}
    result = {"before": before}
    # Keyboard activation: Enter collapses, Space expands again.
    for key, value in (("Enter", "\ue007"), ("Space", "\ue00d")):
        client.call(
            "WebDriver:PerformActions",
            {
                "actions": [
                    {
                        "type": "key",
                        "id": "po-keyboard",
                        "actions": [
                            {"type": "keyDown", "value": value},
                            {"type": "keyUp", "value": value},
                        ],
                    }
                ]
            },
        )
        time.sleep(0.38)
        result[f"after{key}"] = _read_disclosure(client)
    # Pointer-equivalent click through the button's native click activation.
    client.call(
        "WebDriver:ExecuteScript",
        {"script": "return window.__PO_TEST_HOOK__.clickDisclosure();", "args": []},
    )
    time.sleep(0.38)
    result["afterClickCollapse"] = _read_disclosure(client)
    client.call(
        "WebDriver:ExecuteScript",
        {"script": "return window.__PO_TEST_HOOK__.clickDisclosure();", "args": []},
    )
    time.sleep(0.38)
    result["afterClickExpand"] = _read_disclosure(client)
    return result


def run_browser_suite() -> dict:
    profiles = json.loads(PROFILES_FILE.read_text(encoding="utf-8"))["profiles"]
    scenarios = _scenarios()
    assert REQUIRED_SCENARIOS.issubset(scenarios)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="po-card-browser-"))
    server = firefox = client = log_file = None
    try:
        shutil.copy2(CARD, tmp / "card.js")
        html = (
            PAGE.replace("__PROFILES__", json.dumps(profiles, ensure_ascii=False))
            .replace("__SCENARIOS__", json.dumps(scenarios, ensure_ascii=False))
            .replace("__CONFIG__", json.dumps(BASE_CONFIG, ensure_ascii=False))
            .replace("__METRICS__", METRICS_JS)
        )
        (tmp / "index.html").write_text(html, encoding="utf-8")
        q: queue.Queue = queue.Queue()
        server = _Server(
            ("127.0.0.1", 0), lambda *a, **k: _Handler(*a, directory=str(tmp), q=q, **k)
        )
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        profile_dir = tmp / "profile"
        profile_dir.mkdir()
        marionette_port = _free_port()
        (profile_dir / "user.js").write_text(
            "\n".join(
                [
                    f'user_pref("marionette.port", {marionette_port});',
                    'user_pref("browser.shell.checkDefaultBrowser", false);',
                    'user_pref("browser.startup.page", 0);',
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        log_file = open(tmp / "firefox.log", "wb")
        env = dict(os.environ, MOZ_HEADLESS="1")
        firefox = subprocess.Popen(
            [
                str(FIREFOX),
                "--headless",
                "--no-remote",
                "--marionette",
                "--width",
                "1500",
                "--height",
                "1200",
                "--profile",
                str(profile_dir),
                "about:blank",
            ],
            stdout=log_file,
            stderr=subprocess.STDOUT,
            env=env,
        )
        client = _MarionetteClient(marionette_port)
        client.call(
            "WebDriver:NewSession", {"capabilities": {"alwaysMatch": {"browserName": "firefox"}}}
        )
        try:
            client.call("WebDriver:SetWindowRect", {"width": 1500, "height": 1200})
        except Exception:
            pass
        client.call("WebDriver:Navigate", {"url": f"http://127.0.0.1:{port}/index.html"})
        try:
            metrics = q.get(timeout=300)
        except queue.Empty:
            log_file.flush()
            tail = (tmp / "firefox.log").read_text(encoding="utf-8", errors="replace")[-2000:]
            return {
                "fatal": f"browser suite did not report metrics at {len(scenarios)} scenarios x {len(profiles)} profiles x {len(WIDTHS)} widths",
                "log": tail,
            }
        metrics["hovers"] = {}
        for key, scenario, selector in (
            ("standard", "healthy", ".po-stat"),
            ("active", "active_outage", ".po-runtime-tile"),
            ("history", "healthy", ".po-history-toggle"),
        ):
            try:
                metrics["hovers"][key] = _perform_hover(
                    client, "halcyon-modern-dark", scenario, 820, selector
                )
            except Exception as exc:  # pragma: no cover - reported by the assertion below
                metrics["hovers"][key] = {"error": str(exc)}
        reduced = client.call(
            "WebDriver:ExecuteScript",
            {"script": "return window.__PO_TEST_HOOK__.readReducedMotionRule();", "args": []},
        )
        metrics["reducedMotionRule"] = _unwrap_marionette(reduced) or {}
        metrics["disclosure"] = {}
        for profile in ("halcyon-modern-dark", "ha-default-light", "ha-default-dark"):
            for width in WIDTHS:
                try:
                    metrics["disclosure"][f"{profile}:{width}"] = _exercise_disclosure(
                        client, profile, width
                    )
                except Exception as exc:  # pragma: no cover - reported by the assertion below
                    metrics["disclosure"][f"{profile}:{width}"] = {"error": str(exc)}
        try:
            client.call("WebDriver:DeleteSession", {})
        except Exception:
            pass
        return metrics
    finally:
        if client is not None:
            try:
                client.call("WebDriver:DeleteSession", {})
            except Exception:
                pass
            client.close()
        if firefox is not None and firefox.poll() is None:
            firefox.terminate()
            try:
                firefox.wait(timeout=5)
            except subprocess.TimeoutExpired:
                firefox.kill()
                firefox.wait(timeout=5)
        if log_file is not None:
            log_file.close()
        if server is not None:
            server.shutdown()
            server.server_close()
        shutil.rmtree(tmp, ignore_errors=True)


@pytest.fixture(scope="module")
def browser_metrics() -> dict:
    if not FIREFOX.exists():
        message = f"Firefox not available at {FIREFOX}"
        if os.environ.get("POWER_OUTAGES_REQUIRE_BROWSER_TESTS") == "1":
            pytest.fail(message)
        pytest.skip(message)
    pytest_socket.enable_socket()
    try:
        metrics = run_browser_suite()
    finally:
        pytest_socket.disable_socket(allow_unix_socket=True)
    if "fatal" in metrics:
        pytest.fail(metrics["fatal"] + "\n" + str(metrics.get("log", "")))
    return metrics


def _records(browser_metrics: dict, **filters) -> list[dict]:
    return [
        rec
        for rec in browser_metrics["records"]
        if all(rec.get(key) == value for key, value in filters.items())
    ]


def test_all_profiles_widths_and_states_render_without_overflow_or_clipping(
    browser_metrics: dict,
) -> None:
    records = browser_metrics["records"]
    assert len(records) == 23 * len(WIDTHS) * len(REQUIRED_SCENARIOS)
    period_labels = _expected_period_labels()
    failures = []
    for rec in records:
        label = f"{rec['profile']} {rec['width']}px {rec['scenario']}"
        layout = rec["layout"]
        if layout["overflow"]:
            failures.append(f"{label}: horizontal overflow {layout['overflow'][:2]}")
        if layout["clipped"]:
            failures.append(f"{label}: clipped text {layout['clipped'][:2]}")
        if layout["overlap"]:
            failures.append(f"{label}: overlapping tiles {layout['overlap'][:2]}")
        if abs(layout["width"] - rec["width"]) > 1.5:
            failures.append(f"{label}: card width {layout['width']} != {rec['width']}")
        if layout["heroColumns"] != 2 or layout["heroCount"] != 2:
            failures.append(
                f"{label}: hero tiles must form one row of two, got {layout['heroColumns']}/{layout['heroCount']}"
            )
        expected_columns = 3 if rec["width"] >= 520 else 1
        if layout["availabilityCount"] != 3 or layout["availabilityColumns"] != expected_columns:
            failures.append(
                f"{label}: availability expected 3 tiles in {expected_columns} columns, got {layout['availabilityColumns']}"
            )
        if layout["statsCount"] != 3 or layout["statsColumns"] != expected_columns:
            failures.append(
                f"{label}: statistics expected 3 tiles in {expected_columns} columns, got {layout['statsColumns']}"
            )
        if layout["hasBrand"] or layout["hasSubtitle"]:
            failures.append(f"{label}: retired header icon or subtitle present")
        if (
            layout["pillLeft"] is None
            or layout["titleLeft"] is None
            or abs(layout["pillLeft"] - layout["titleLeft"]) > 1.5
        ):
            failures.append(f"{label}: pill is not left aligned under the title")
        if (
            layout["pillTop"] is None
            or layout["titleBottom"] is None
            or layout["pillTop"] < layout["titleBottom"] - 0.5
        ):
            failures.append(f"{label}: pill is not placed directly under the title")
        if layout["hasLegacySelector"] or layout["legacyTextFound"]:
            failures.append(f"{label}: retired UI present: {layout['legacyTextFound']}")
        if layout["periodLabels"] != period_labels:
            failures.append(f"{label}: period labels {layout['periodLabels']} != {period_labels}")
        if layout["statLabels"] != ["Ostatnio", "Średnio", "Łącznie"]:
            failures.append(f"{label}: statistics labels {layout['statLabels']}")
        if layout["sourceHead"] != "Źródło zasilania" or layout["statusHead"] != "Awaria zasilania":
            failures.append(f"{label}: status tile headings missing")
        disclosure = layout["disclosure"]
        if (
            layout["historyTitle"] != "Ostatnie awarie"
            or not disclosure["present"]
            or disclosure["tagName"] != "button"
            or disclosure["type"] != "button"
            or disclosure["expanded"] != "true"
            or disclosure["controls"] != disclosure["bodyId"]
            or disclosure["bodyId"] != "po-history-body"
            or disclosure["bodyRole"] != "region"
            or disclosure["bodyLabelledby"] != disclosure["titleId"]
            or disclosure["panelExpanded"] != "true"
            or disclosure["bodyHidden"] is not False
            or disclosure["iconName"] != "mdi:history"
            or disclosure["chevronName"] != "mdi:chevron-down"
            or disclosure["promptPresent"]
        ):
            failures.append(
                f"{label}: history disclosure header/body structure wrong: {disclosure}"
            )
        scenario = rec["scenario"]
        if scenario == "long_history" and layout["rows"] != 25:
            failures.append(f"{label}: expected 25 history rows, got {layout['rows']}")
        if scenario == "empty_history" and (not layout["empty"] or layout["rows"] != 0):
            failures.append(f"{label}: empty-history placeholder missing or rows present")
        if scenario == "active_outage":
            if (
                layout["sourceActive"] != "true"
                or layout["statusActive"] != "true"
                or layout["runtimeActive"] != "true"
            ):
                failures.append(f"{label}: active-outage tiles not highlighted")
            if layout["activeTiles"] != 3:
                failures.append(
                    f"{label}: expected 3 highlighted tiles in active outage, got {layout['activeTiles']}"
                )
            if layout["pillText"] != "Praca z magazynu energii" or layout["pillTone"] != "battery":
                failures.append(
                    f"{label}: battery pill {layout['pillText']!r}/{layout['pillTone']!r}"
                )
            if layout["sourceLabel"] != "Magazyn energii" or layout["statusLabel"] != "Trwa":
                failures.append(
                    f"{label}: active labels {layout['sourceLabel']!r}/{layout['statusLabel']!r}"
                )
            if layout["runtimeTag"] != "" or layout["runtimeClock"] != "03:23:00":
                failures.append(
                    f"{label}: external runtime tile {layout['runtimeTag']!r}/{layout['runtimeClock']!r}"
                )
        elif scenario == "healthy":
            if (
                layout["sourceActive"] != "false"
                or layout["statusActive"] != "false"
                or layout["runtimeActive"] != "true"
            ):
                failures.append(f"{label}: healthy tile states wrong")
            if layout["activeTiles"] != 1:
                failures.append(
                    f"{label}: only runtime tile should be highlighted in healthy state"
                )
            if layout["pillText"] != "Praca z sieci" or layout["pillTone"] != "ok":
                failures.append(f"{label}: grid pill {layout['pillText']!r}/{layout['pillTone']!r}")
            if layout["sourceLabel"] != "Sieć" or layout["statusLabel"] != "Brak":
                failures.append(
                    f"{label}: healthy labels {layout['sourceLabel']!r}/{layout['statusLabel']!r}"
                )
            if layout["runtimeTag"] != "Szacunek" or layout["runtimeClock"] != "04:35:20":
                failures.append(
                    f"{label}: estimate runtime tile {layout['runtimeTag']!r}/{layout['runtimeClock']!r}"
                )
            if layout["lastDate"] != "30.06.2026" or layout["lastTime"] != "21:00:00":
                failures.append(
                    f"{label}: split last outage date/time {layout['lastDate']!r}/{layout['lastTime']!r}"
                )
            if (
                layout["totalNumber"] != "6"
                or layout["totalUnit"] != "awarii"
                or layout["totalTime"] != "01:41:59"
            ):
                failures.append(
                    f"{label}: total statistic {layout['totalNumber']!r}/{layout['totalUnit']!r}/{layout['totalTime']!r}"
                )
            if layout["averageClock"] is None or layout["averageClock"]["aria"] != "00:17:00":
                failures.append(f"{label}: average duration clock missing")
            if layout["periodValues"] != ["100,00%", "99,42%", "98,91%"]:
                failures.append(f"{label}: availability values {layout['periodValues']}")
            if layout["periodTones"] != ["ok", "ok", "warn"]:
                failures.append(f"{label}: availability tones {layout['periodTones']}")
        elif scenario == "degraded":
            if layout["periodValues"] != ["91,00%", "96,50%", "99,50%"]:
                failures.append(f"{label}: degraded availability values {layout['periodValues']}")
            if layout["periodTones"] != ["bad", "warn", "ok"]:
                failures.append(f"{label}: degraded availability tones {layout['periodTones']}")
            if layout["runtimeActive"] != "true" or layout["activeTiles"] != 1:
                failures.append(f"{label}: degraded scenario should keep the runtime tile active")
        elif scenario == "runtime_no_load":
            if layout["runtimeActive"] != "false" or layout["runtimeState"] != "no_load":
                failures.append(f"{label}: no-load runtime tile state wrong")
            if layout["activeTiles"] != 0:
                failures.append(f"{label}: no tile should be highlighted without load")
            if "Brak obciążenia" not in layout["runtimeText"] or "—" not in layout["runtimeText"]:
                failures.append(f"{label}: no-load message missing: {layout['runtimeText']!r}")
        elif scenario == "runtime_disabled":
            if (
                layout["runtimeCount"] != 0
                or layout["runtimeTilePresent"]
                or layout["runtimeLabelPresent"]
                or layout["noDataText"]
            ):
                failures.append(
                    f"{label}: disabled runtime must not render tile, label or 'Brak danych' "
                    f"(count={layout['runtimeCount']}, tile={layout['runtimeTilePresent']}, label={layout['runtimeLabelPresent']}, noData={layout['noDataText']})"
                )
            if layout["activeTiles"] != 0:
                failures.append(f"{label}: disabled runtime must not highlight any tile")
            if layout["rows"] != 6:
                failures.append(
                    f"{label}: disabled runtime must keep the history section ({layout['rows']})"
                )
            if layout["periodValues"] != ["100,00%", "99,42%", "98,91%"]:
                failures.append(
                    f"{label}: disabled runtime changed availability values {layout['periodValues']}"
                )
        elif scenario == "runtime_calculated":
            if layout["runtimeActive"] != "true" or layout["activeTiles"] != 1:
                failures.append(f"{label}: calculated runtime tile should be active")
            if layout["runtimeState"] != "ok" or layout["runtimeMode"] != "calculated":
                failures.append(
                    f"{label}: calculated runtime state/mode {layout['runtimeState']!r}/{layout['runtimeMode']!r}"
                )
            if layout["runtimeSource"] != "estimate" or layout["runtimeEstimate"] != "true":
                failures.append(f"{label}: calculated runtime must be marked as estimate")
            if layout["runtimeTag"] != "Szacunek" or layout["runtimeClock"] != "05:19:12":
                failures.append(
                    f"{label}: calculated runtime tile {layout['runtimeTag']!r}/{layout['runtimeClock']!r}"
                )
            if layout["lastDate"] != "30.06.2026" or layout["periodValues"] != [
                "100,00%",
                "99,42%",
                "98,91%",
            ]:
                failures.append(f"{label}: calculated runtime altered other card sections")
        elif scenario == "runtime_sensor_mode":
            if layout["runtimeActive"] != "true" or layout["activeTiles"] != 1:
                failures.append(f"{label}: sensor-mode runtime tile should be active")
            if layout["runtimeState"] != "ok" or layout["runtimeMode"] != "sensor":
                failures.append(
                    f"{label}: sensor-mode runtime state/mode {layout['runtimeState']!r}/{layout['runtimeMode']!r}"
                )
            if layout["runtimeSource"] != "runtime_entity" or layout["runtimeEstimate"] != "false":
                failures.append(f"{label}: sensor mode must not be marked as estimate")
            if layout["runtimeTag"] != "" or layout["runtimeClock"] != "00:48:00":
                failures.append(
                    f"{label}: sensor-mode runtime tile {layout['runtimeTag']!r}/{layout['runtimeClock']!r}"
                )
        elif scenario == "runtime_profile_manual_soc":
            if layout["runtimeActive"] != "true" or layout["activeTiles"] != 1:
                failures.append(f"{label}: profile runtime tile should be active")
            if layout["runtimeState"] != "ok" or layout["runtimeMode"] != "calculated":
                failures.append(
                    f"{label}: profile runtime state/mode {layout['runtimeState']!r}/{layout['runtimeMode']!r}"
                )
            if layout["runtimeSource"] != "estimate" or layout["runtimeEstimate"] != "true":
                failures.append(f"{label}: profile runtime must be marked as estimate")
            if layout["runtimeTag"] != "Szacunek" or layout["runtimeClock"] != "05:19:12":
                failures.append(
                    f"{label}: profile runtime tile {layout['runtimeTag']!r}/{layout['runtimeClock']!r}"
                )
            if (
                layout["runtimeCapacitySource"] != "profile"
                or layout["runtimeSocSource"] != "manual"
                or layout["runtimeSocManual"] != "true"
                or layout["runtimeProfileId"] != "deye_se_f16_c_lv"
            ):
                failures.append(
                    f"{label}: profile/source attributes wrong: {layout['runtimeCapacitySource']!r}/{layout['runtimeSocSource']!r}/{layout['runtimeSocManual']!r}/{layout['runtimeProfileId']!r}"
                )
            if (
                "Deye SE-F16-C LV" not in layout["runtimeTitle"]
                or "Wartość ręczna" not in layout["runtimeTitle"]
            ):
                failures.append(
                    f"{label}: transparency tooltip missing profile/manual SOC: {layout['runtimeTitle']!r}"
                )
            if layout["periodValues"] != ["100,00%", "99,42%", "98,91%"]:
                failures.append(f"{label}: profile runtime altered availability values")
        elif scenario in ("runtime_unknown_battery_model", "runtime_missing_capacity"):
            expected_state = scenario.removeprefix("runtime_")
            if layout["runtimeActive"] != "false" or layout["activeTiles"] != 0:
                failures.append(f"{label}: {scenario} must not highlight tiles")
            if layout["runtimeState"] != expected_state:
                failures.append(f"{label}: {scenario} state {layout['runtimeState']!r}")
            if "Brak danych" not in layout["runtimeText"] or "—" not in layout["runtimeText"]:
                failures.append(
                    f"{label}: {scenario} placeholder missing: {layout['runtimeText']!r}"
                )
            if (
                "unknown_device" in layout["runtimeText"]
                or "missing_capacity" in layout["runtimeText"]
            ):
                failures.append(f"{label}: raw backend status leaked")
        elif scenario == "runtime_not_configured":
            if layout["runtimeActive"] != "false" or layout["activeTiles"] != 0:
                failures.append(f"{label}: incomplete runtime config must not highlight tiles")
            if layout["runtimeState"] != "not_configured":
                failures.append(f"{label}: not-configured runtime state {layout['runtimeState']!r}")
            if (
                "Nie skonfigurowano" not in layout["runtimeText"]
                or "—" not in layout["runtimeText"]
            ):
                failures.append(
                    f"{label}: not-configured message missing: {layout['runtimeText']!r}"
                )
        elif scenario == "runtime_communication_error":
            if layout["runtimeActive"] != "false" or layout["activeTiles"] != 0:
                failures.append(f"{label}: communication error must not highlight tiles")
            if layout["runtimeState"] != "communication_error":
                failures.append(f"{label}: communication error state {layout['runtimeState']!r}")
            if "Brak danych" not in layout["runtimeText"] or "—" not in layout["runtimeText"]:
                failures.append(
                    f"{label}: communication error placeholder missing: {layout['runtimeText']!r}"
                )
            if "synthetic websocket failure" in layout["runtimeText"]:
                failures.append(f"{label}: raw backend error leaked into the card")
        elif scenario == "unavailable":
            if layout["activeTiles"] != 0:
                failures.append(f"{label}: unavailable state must not highlight tiles")
            if layout["runtimeActive"] != "false" or layout["runtimeState"] != "unavailable":
                failures.append(f"{label}: unavailable runtime tile state wrong")
            if layout["notes"] < 1:
                failures.append(f"{label}: unavailable notes missing")
            if layout["pillText"] != "Brak danych o zasilaniu" or layout["pillTone"] != "neutral":
                failures.append(
                    f"{label}: unknown pill {layout['pillText']!r}/{layout['pillTone']!r}"
                )
            if layout["totalEmpty"] is not True or layout["averageEmpty"] is not True:
                failures.append(f"{label}: statistics should show empty states")
    assert not failures, "\n".join(failures[:30])


def test_header_geometry_matches_powerwalker_and_halcyon_spacing(browser_metrics: dict) -> None:
    failures = []
    for rec in browser_metrics["records"]:
        label = f"{rec['profile']} {rec['width']}px {rec['scenario']}"
        header = rec["layout"]["header"]
        try:
            content_left = (
                header["cardLeft"] + header["cardBorderLeft"] + header["shellPaddingLeft"]
            )
            content_top = header["cardTop"] + header["cardBorderTop"] + header["shellPaddingTop"]
            if abs(header["headLeft"] - content_left) > 1.0:
                failures.append(
                    f"{label}: header left {header['headLeft']} != card content {content_left}"
                )
            if abs(header["headTop"] - content_top) > 1.0:
                failures.append(
                    f"{label}: header top {header['headTop']} != card content {content_top}"
                )
            if abs(header["headMarginTop"]) > 0.1:
                failures.append(
                    f"{label}: header has stray outer top margin {header['headMarginTop']}"
                )
            if header["headMarginBottom"] < 4.0:
                failures.append(
                    f"{label}: header bottom margin too small {header['headMarginBottom']}"
                )
            if header["headMinHeight"] < 47.5:
                failures.append(f"{label}: header min-height {header['headMinHeight']} < 48px")
            if header["headRowGap"] <= 0 or header["headColumnGap"] <= 0:
                failures.append(
                    f"{label}: header gaps not token-derived {header['headRowGap']}/{header['headColumnGap']}"
                )
            if (
                header["titleLeft"] is None
                or header["pillLeft"] is None
                or abs(header["pillLeft"] - header["titleLeft"]) > 1.0
            ):
                failures.append(f"{label}: pill is not left aligned with title")
            if header["titleLeft"] is None or abs(header["titleLeft"] - header["headLeft"]) > 1.0:
                failures.append(f"{label}: title is not aligned with header content box")
            if header["topRowLeft"] is None or abs(header["topRowLeft"] - header["headLeft"]) > 1.0:
                failures.append(f"{label}: top row is not aligned with header content box")
            if abs(header["topRowPaddingLeft"]) > 0.1 or abs(header["topRowPaddingRight"]) > 0.1:
                failures.append(
                    f"{label}: top row has stray padding {header['topRowPaddingLeft']}/{header['topRowPaddingRight']}"
                )
            if header["pillHeight"] is None or header["pillHeight"] < 27.5:
                failures.append(f"{label}: pill height {header['pillHeight']} below 28px")
            if (
                header["pillPaddingLeft"] is None
                or header["pillPaddingLeft"] <= 0
                or abs(header["pillPaddingLeft"] - header["pillPaddingRight"]) > 0.5
            ):
                failures.append(
                    f"{label}: pill horizontal padding wrong {header['pillPaddingLeft']}/{header['pillPaddingRight']}"
                )
            expected_title_pill_gap = (header["headHeight"] - header["titleHeight"]) / 2.0 + header[
                "headMarginBottom"
            ]
            if (
                header["gapTitleBottomToPillTop"] is None
                or abs(header["gapTitleBottomToPillTop"] - expected_title_pill_gap) > 1.5
            ):
                failures.append(
                    f"{label}: title-to-pill gap {header['gapTitleBottomToPillTop']} != {expected_title_pill_gap} (header margin + centering)"
                )
            if header["gapTitleBottomToPillTop"] is None or header["gapTitleBottomToPillTop"] <= 0:
                failures.append(f"{label}: title and pill collide")
            if header["topRowMarginBottom"] is None or header["topRowMarginBottom"] <= 0:
                failures.append(
                    f"{label}: header-to-next-section margin missing {header['topRowMarginBottom']}"
                )
            if (
                header["gapTopRowBottomToHeroTop"] is None
                or abs(header["gapTopRowBottomToHeroTop"] - header["topRowMarginBottom"]) > 1.0
            ):
                failures.append(
                    f"{label}: header bottom gap {header['gapTopRowBottomToHeroTop']} != computed margin {header['topRowMarginBottom']}"
                )
            if header["heroLeft"] is None or abs(header["heroLeft"] - header["headLeft"]) > 1.0:
                failures.append(f"{label}: following section is not aligned with header")
        except (TypeError, KeyError) as exc:
            failures.append(f"{label}: header metrics error {exc}")
    assert not failures, "\n".join(failures[:30])


def test_history_start_stop_and_clock_alignment(browser_metrics: dict) -> None:
    failures = []
    for rec in browser_metrics["records"]:
        layout = rec["layout"]
        label = f"{rec['profile']} {rec['width']}px {rec['scenario']}"
        events = layout["events"]
        if not events:
            continue
        start_lefts = [event["startLeft"] for event in events]
        for index, event in enumerate(events):
            if abs(event["startLeft"] - event["stopLeft"]) > 0.6:
                failures.append(
                    f"{label}: event {index} Start/Stop values misaligned {event['startLeft']} vs {event['stopLeft']}"
                )
            if index and abs(event["startLeft"] - start_lefts[0]) > 0.6:
                failures.append(f"{label}: event {index} Start column drifts across records")
            if event["stopTop"] <= event["startTop"]:
                failures.append(f"{label}: event {index} Stop is not on the second row")
            if rec["width"] >= 520:
                if event["badgeTop"] <= event["durationTop"]:
                    failures.append(f"{label}: event {index} badge should sit under the duration")
            elif (
                event["badgeRight"] is None
                or event["durationLeft"] is None
                or event["badgeRight"] > event["durationLeft"] + 1.5
            ):
                failures.append(
                    f"{label}: event {index} narrow layout should keep duration on the right"
                )
            if event["duration"] is None:
                failures.append(f"{label}: event {index} duration clock missing")
                continue
            parts = event["duration"]["parts"]
            if len(parts) != 3 or [part["label"] for part in parts] != ["h", "min", "s"]:
                failures.append(f"{label}: event {index} duration units {parts}")
            if (
                event["durationRight"] is None
                or event["sideRight"] is None
                or abs(event["durationRight"] - event["sideRight"]) > 1.5
            ):
                failures.append(f"{label}: event {index} duration is not right aligned")
            right_positions = [
                item["durationRight"] for item in events if item["durationRight"] is not None
            ]
            if right_positions and max(right_positions) - min(right_positions) > 1.0:
                failures.append(
                    f"{label}: duration right edge drifts across records {right_positions[:4]}"
                )
            for part in parts:
                if None in (part["digitsCenter"], part["labelCenter"]):
                    failures.append(f"{label}: event {index} clock part missing metrics")
                elif abs(part["digitsCenter"] - part["labelCenter"]) > 1.2:
                    failures.append(
                        f"{label}: event {index} unit {part['label']!r} is not centred under its digits "
                        f"({part['digitsCenter']:.2f} vs {part['labelCenter']:.2f})"
                    )
        # Clocks in the statistics and runtime tiles follow the same unit alignment.
        clocks = []
        if layout["averageClock"]:
            clocks.append(("average", layout["averageClock"]))
        for clock_label, clock in clocks:
            for part in clock["parts"]:
                if (
                    None in (part["digitsCenter"], part["labelCenter"])
                    or abs(part["digitsCenter"] - part["labelCenter"]) > 1.2
                ):
                    failures.append(
                        f"{label}: {clock_label} unit {part['label']!r} is not aligned under its digits"
                    )
    assert not failures, "\n".join(failures[:30])


def test_runtime_and_average_clocks_align_units_under_digits(browser_metrics: dict) -> None:
    failures = []
    for rec in browser_metrics["records"]:
        if rec["width"] not in (1280, 820):
            continue
        layout = rec["layout"]
        label = f"{rec['profile']} {rec['width']}px {rec['scenario']}"
        if rec["scenario"] in (
            "healthy",
            "active_outage",
            "runtime_no_load",
            "unavailable",
            "runtime_calculated",
            "runtime_sensor_mode",
        ):
            runtime = layout.get("runtimeClockMetrics")
            if runtime:
                for part in runtime["parts"]:
                    if (
                        None in (part["digitsCenter"], part["labelCenter"])
                        or abs(part["digitsCenter"] - part["labelCenter"]) > 1.2
                    ):
                        failures.append(f"{label}: runtime unit {part['label']!r} misaligned")
            elif rec["scenario"] in ("healthy", "runtime_calculated", "runtime_sensor_mode"):
                failures.append(f"{label}: runtime clock metrics missing")
        average = layout["averageClock"]
        if rec["scenario"] == "healthy" and average:
            for part in average["parts"]:
                if [p["label"] for p in average["parts"]] != ["h", "min", "s"]:
                    failures.append(f"{label}: average unit labels {average['parts']}")
                if abs(part["digitsCenter"] - part["labelCenter"]) > 1.2:
                    failures.append(f"{label}: average unit {part['label']!r} misaligned")
        if rec["scenario"] == "healthy" and not average:
            failures.append(f"{label}: average clock missing")
    assert not failures, "\n".join(failures[:30])


def test_text_contrast_all_profiles_scenarios_and_widths(browser_metrics: dict) -> None:
    failures = []
    for rec in browser_metrics["records"]:
        if rec["contrast"]["checked"] < 10:
            failures.append(
                f"{rec['profile']} {rec['width']} {rec['scenario']}: only {rec['contrast']['checked']} text nodes checked"
            )
        for item in rec["contrast"]["low"]:
            failures.append(
                f"{rec['profile']} {rec['width']}px {rec['scenario']}: {item['cls']} contrast {item['ratio']} < {item['threshold']} "
                f"({item['color']} on rgb({item['bg']})) text={item['text']!r}"
            )
    assert not failures, "\n".join(failures[:30])


def test_editor_root_and_focus_use_theme_tokens(browser_metrics: dict) -> None:
    editor = browser_metrics["editor"]
    assert editor["focused"]["active"] is True
    assert editor["focused"]["outlineStyle"] == "solid"
    assert editor["focused"]["outlineWidth"] == "2px"
    assert editor["focused"]["outlineOffset"] == "2px"
    assert editor["root"]["fontFamily"].strip()


# ---------------------------------------------------------------------------
# Real token-value checks (computed styles, not just CSS declarations)
# ---------------------------------------------------------------------------


def _parse_color(value: str):
    if value is None:
        return None
    text = str(value).strip()
    if text == "transparent":
        return (0.0, 0.0, 0.0, 0.0)
    if re.fullmatch(r"#[0-9a-fA-F]{3,8}", text):
        digits = text[1:]
        if len(digits) == 3:
            digits = "".join(ch * 2 for ch in digits)
        if len(digits) in (6, 8):
            return (
                float(int(digits[0:2], 16)),
                float(int(digits[2:4], 16)),
                float(int(digits[4:6], 16)),
                int(digits[6:8], 16) / 255 if len(digits) == 8 else 1.0,
            )
    match = re.fullmatch(r"rgba?\(([^)]+)\)", text)
    if match:
        parts = [float(part) for part in re.split(r"[,\s/]+", match.group(1).strip()) if part]
        if len(parts) >= 3:
            return (parts[0], parts[1], parts[2], parts[3] if len(parts) > 3 else 1.0)
    match = re.fullmatch(r"color\(srgb\s+([^)]+)\)", text)
    if match:
        parts = [float(part) for part in re.split(r"[\s/]+", match.group(1).strip()) if part]
        if len(parts) >= 3:
            return (
                parts[0] * 255,
                parts[1] * 255,
                parts[2] * 255,
                parts[3] if len(parts) > 3 else 1.0,
            )
    return None


def _assert_color(
    actual: str, expected: str, label: str, tolerance: float = 1.8, alpha_tolerance: float = 0.025
) -> None:
    got = _parse_color(actual)
    want = _parse_color(expected)
    assert got is not None and want is not None, (
        f"{label}: cannot parse colours actual={actual!r} expected={expected!r}"
    )
    for channel in range(3):
        assert abs(got[channel] - want[channel]) <= tolerance, (
            f"{label}: RGB mismatch actual={actual!r} expected={expected!r}"
        )
    assert abs(got[3] - want[3]) <= alpha_tolerance, (
        f"{label}: alpha mismatch actual={actual!r} expected={expected!r}"
    )


def _mix_srgb(first: str, second: str, first_percent: float) -> str:
    a = _parse_color(first)
    b = _parse_color(second)
    assert a is not None and b is not None
    mix = [a[i] * first_percent / 100 + b[i] * (100 - first_percent) / 100 for i in range(3)]
    return f"rgb({mix[0]}, {mix[1]}, {mix[2]})"


def _token(profile: dict, key: str):
    if key not in profile:
        return None
    value = profile[key]
    if isinstance(value, str):
        match = re.fullmatch(r"var\(--([a-z0-9-]+)\)", value.strip())
        if match:
            resolved = _token(profile, match.group(1))
            return resolved if resolved is not None else value
    return value


def _first_family(value: str) -> str:
    return str(value).split(",")[0].strip().strip("\"'").lower()


def _px(value: str) -> float:
    match = re.search(r"(-?[0-9.]+)px", str(value))
    assert match, f"not a pixel value: {value!r}"
    return float(match.group(1))


def _expected_radius_from_calc(profile: dict, token_name: str, default_px: float) -> float:
    value = _token(profile, token_name)
    if not value:
        return default_px
    number = _px(value)
    if "var(--halcyon-round)" in str(value):
        return number * float(profile.get("halcyon-round", 1))
    return number


def _expected_letter_spacing(profile: dict, token_name: str, font_size_px: float) -> float | str:
    value = _token(profile, token_name)
    if value is None:
        value = (
            "-0.02em"
            if token_name in ("halcyon-display-spacing", "halcyon-num-spacing")
            else "normal"
        )
    text = str(value).strip()
    if text == "normal":
        return "normal"
    if text.endswith("em"):
        return float(text[:-2]) * font_size_px
    if text.endswith("px"):
        return float(text[:-2])
    try:
        return float(text) * font_size_px
    except ValueError:
        return "normal"


def _assert_letter_spacing(
    actual: str, profile: dict, token_name: str, font_size_px: float, label: str
) -> None:
    expected = _expected_letter_spacing(profile, token_name, font_size_px)
    if expected == "normal":
        assert actual == "normal", f"{label}: expected normal letter-spacing, got {actual!r}"
        return
    if float(expected) == 0 and actual == "normal":
        return
    assert abs(_px(actual) - float(expected)) <= 0.14, (
        f"{label}: letter-spacing {actual!r}, expected ≈{expected:.3f}px from {token_name}"
    )


def _assert_shadow(actual: str, expected: str | None, label: str) -> None:
    expected_text = "none" if not expected else str(expected).strip()
    if expected_text == "none":
        assert actual == "none", f"{label}: expected no shadow, got {actual!r}"
        return
    assert actual != "none", f"{label}: expected shadow {expected_text!r}, got none"
    if "inset" in expected_text:
        assert "inset" in actual, f"{label}: expected inset shadow, got {actual!r}"
    color_pattern = r"#[0-9a-fA-F]{3,8}|rgba?\([^)]*\)|color\([^)]*\)"
    expected_numbers = [
        float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", re.sub(color_pattern, " ", expected_text))
    ]
    actual_numbers = [
        float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", re.sub(color_pattern, " ", actual))
    ]
    for number in expected_numbers:
        assert any(abs(number - got) <= 0.11 for got in actual_numbers), (
            f"{label}: shadow value {number} missing in computed {actual!r} (token {expected_text!r})"
        )


def _expected_weight(profile: dict, base_keys: tuple[str, ...], fallback: float) -> float:
    base = fallback
    for key in base_keys:
        value = _token(profile, key)
        if value is not None:
            base = float(value)
            break
    return base + float(profile.get("halcyon-weight-shift", 0))


def _record(browser_metrics: dict, profile_name: str, scenario: str, width: int = 820) -> dict:
    return next(
        rec
        for rec in browser_metrics["records"]
        if rec["profile"] == profile_name and rec["width"] == width and rec["scenario"] == scenario
    )


def _roles(profile: dict, name: str):
    halcyon = name.startswith("halcyon-")
    body_font = _first_family(
        _token(profile, "halcyon-font") or _token(profile, "ha-font-family-body") or "sans-serif"
    )
    heading_font = _first_family(
        _token(profile, "halcyon-font-display")
        or _token(profile, "ha-font-family-heading")
        or _token(profile, "ha-font-family-body")
        or "sans-serif"
    )
    label_font = _first_family(
        _token(profile, "halcyon-label-font")
        or _token(profile, "halcyon-font")
        or _token(profile, "ha-font-family-body")
        or "sans-serif"
    )
    number_font = _first_family(
        _token(profile, "halcyon-number-font")
        or _token(profile, "halcyon-num-font")
        or _token(profile, "halcyon-font-display")
        or _token(profile, "ha-font-family-heading")
        or _token(profile, "ha-font-family-body")
        or "sans-serif"
    )
    code_font = _first_family(
        _token(profile, "halcyon-font-mono")
        or _token(profile, "ha-font-family-code")
        or "ui-monospace"
    )
    ink = _token(profile, "halcyon-text") if halcyon else _token(profile, "primary-text-color")
    strong = _token(profile, "halcyon-strong") or ink
    secondary = (
        _token(profile, "halcyon-text-2") if halcyon else _token(profile, "secondary-text-color")
    )
    muted = (
        (_token(profile, "halcyon-muted") if halcyon else None)
        or _token(profile, "secondary-text-color")
        or ink
    )
    accent = (
        _token(profile, "halcyon-accent")
        or _token(profile, "primary-color")
        or _token(profile, "accent-color")
        or ink
    )
    accent_ink = (
        (_token(profile, "halcyon-accent-text") if halcyon else None)
        or _token(profile, "primary-color")
        or accent
    )
    active_bg = _token(profile, "halcyon-on") or _token(profile, "primary-color") or accent
    active_ink = (
        _token(profile, "halcyon-on-ink")
        or (_token(profile, "halcyon-ink") if halcyon else None)
        or _token(profile, "text-primary-color")
        or ink
    )
    live_dot = (_token(profile, "halcyon-green") if halcyon else None) or _token(
        profile, "success-color"
    )
    ok_token = (_token(profile, "halcyon-green") if halcyon else None) or _token(
        profile, "success-color"
    )
    warn_token = (_token(profile, "halcyon-yellow") if halcyon else None) or _token(
        profile, "warning-color"
    )
    bad_token = (_token(profile, "halcyon-red") if halcyon else None) or _token(
        profile, "error-color"
    )
    if halcyon:
        tile_bg = _token(profile, "halcyon-surface-2")
        raised_bg = _token(profile, "halcyon-surface-3")
        card_bg = _token(profile, "halcyon-surface")
        card_line = _token(profile, "halcyon-line")
        well_bg = _token(profile, "halcyon-bg-2")
    else:
        card_bg = _token(profile, "ha-card-background") or _token(profile, "card-background-color")
        tile_bg = _mix_srgb(_token(profile, "primary-text-color"), card_bg, 6)
        raised_bg = _mix_srgb(_token(profile, "primary-text-color"), card_bg, 12)
        card_line = _token(profile, "ha-card-border-color")
        well_bg = _token(profile, "secondary-background-color")
    return {
        "halcyon": halcyon,
        "body_font": body_font,
        "heading_font": heading_font,
        "label_font": label_font,
        "number_font": number_font,
        "code_font": code_font,
        "ink": ink,
        "strong": strong,
        "secondary": secondary,
        "muted": muted,
        "accent": accent,
        "accent_ink": accent_ink,
        "active_bg": active_bg,
        "active_ink": active_ink,
        "live_dot": live_dot,
        "ok_token": ok_token,
        "warn_token": warn_token,
        "bad_token": bad_token,
        "tile_bg": tile_bg,
        "raised_bg": raised_bg,
        "card_bg": card_bg,
        "card_line": card_line,
        "well_bg": well_bg,
    }


def test_computed_styles_use_real_halcyon_profile_tokens(browser_metrics: dict) -> None:
    profiles = json.loads(PROFILES_FILE.read_text(encoding="utf-8"))["profiles"]
    failures = []

    def check(condition: bool, message: str) -> None:
        if not condition:
            failures.append(message)

    for name, profile in profiles.items():
        rec = _record(browser_metrics, name, "healthy")
        styles = rec["styles"]
        roles = _roles(profile, name)
        shift = float(profile.get("halcyon-weight-shift", 0))
        round_factor = float(profile.get("halcyon-round", 1))
        expected_number_weight = _expected_weight(
            profile, ("halcyon-number-weight", "halcyon-num-weight", "ha-font-weight-bold"), 700
        )
        expected_label_weight = _expected_weight(profile, ("ha-font-weight-medium",), 500)
        expected_title_weight = 650 + shift
        expected_body_weight = _expected_weight(
            profile, ("ha-font-weight-body", "ha-font-weight-normal"), 400
        )
        expected_label_case = str(_token(profile, "halcyon-label-case") or "none")

        try:
            # Card surface, border, radius, shadow, typography.
            _assert_color(
                styles["card"]["backgroundColor"], roles["card_bg"], f"{name} card surface"
            )
            _assert_color(styles["card"]["color"], roles["ink"], f"{name} card ink")
            _assert_color(
                styles["card"]["borderTopColor"], roles["card_line"], f"{name} card border"
            )
            expected_border_width = _px(
                _token(profile, "halcyon-line-width")
                or _token(profile, "ha-card-border-width")
                or "1px"
            )
            check(
                abs(_px(styles["card"]["borderTopWidth"]) - expected_border_width) <= 0.02,
                f"{name}: card border width",
            )
            expected_card_radius = _expected_radius_from_calc(
                profile, "ha-card-border-radius", 22 * round_factor
            )
            check(
                abs(_px(styles["card"]["borderTopLeftRadius"]) - expected_card_radius) <= 0.15,
                f"{name}: card radius",
            )
            expected_card_shadow = (
                _token(profile, "halcyon-card-shadow")
                or _token(profile, "ha-card-box-shadow")
                or "none"
            )
            _assert_shadow(styles["card"]["boxShadow"], expected_card_shadow, f"{name} card shadow")
            check(
                _first_family(styles["card"]["fontFamily"]) == roles["body_font"],
                f"{name}: body font",
            )
            check(
                abs(float(styles["card"]["fontWeight"]) - expected_body_weight) <= 0.1,
                f"{name}: body font weight",
            )

            # Title: display role, single left-aligned heading.
            check(
                _first_family(styles["title"]["fontFamily"]) == roles["heading_font"],
                f"{name}: title font",
            )
            check(
                abs(float(styles["title"]["fontWeight"]) - expected_title_weight) <= 0.1,
                f"{name}: title weight",
            )
            _assert_letter_spacing(
                styles["title"]["letterSpacing"],
                profile,
                "halcyon-display-spacing",
                _px(styles["title"]["fontSize"]),
                f"{name} title",
            )
            _assert_color(styles["title"]["color"], roles["ink"], f"{name} title ink")

            # Pill under the title: muted surface pill with the theme green live dot on grid.
            _assert_color(
                styles["pill"]["backgroundColor"], roles["tile_bg"], f"{name} pill surface"
            )
            _assert_shadow(
                styles["pill"]["boxShadow"],
                _token(profile, "halcyon-well-shadow")
                or _token(profile, "halcyon-tile-shadow")
                or "none",
                f"{name} pill well shadow",
            )
            expected_pill_radius = (
                _px(str(_token(profile, "halcyon-pill") or "999px")) * round_factor
            )
            check(
                abs(_px(styles["pill"]["borderTopLeftRadius"]) - expected_pill_radius) <= 0.15,
                f"{name}: pill radius",
            )
            check(
                _first_family(styles["pill"]["fontFamily"]) == roles["label_font"],
                f"{name}: pill font",
            )
            check(
                abs(float(styles["pill"]["fontWeight"]) - expected_label_weight) <= 0.1,
                f"{name}: pill weight",
            )
            check(
                styles["pill"]["textTransform"] == expected_label_case,
                f"{name}: pill text-transform",
            )
            _assert_color(styles["pill"]["color"], roles["muted"], f"{name} pill text")
            _assert_color(
                styles["pillDot"]["backgroundColor"],
                roles["live_dot"],
                f"{name} green grid pill dot",
            )

            # Standard status tile (grid, no outage) and title typography inside it.
            tile_radius = 20 * round_factor
            expected_tile_shadow = _token(profile, "halcyon-tile-shadow") or "none"
            for key in ("tile", "statusTile"):
                _assert_color(
                    styles[key]["backgroundColor"], roles["tile_bg"], f"{name} {key} surface"
                )
                check(styles[key]["backgroundImage"] == "none", f"{name}: {key} has no gradient")
                check(_px(styles[key]["borderTopWidth"]) == 0, f"{name}: {key} has no border")
                check(
                    abs(_px(styles[key]["borderTopLeftRadius"]) - tile_radius) <= 0.15,
                    f"{name}: {key} radius",
                )
                _assert_shadow(
                    styles[key]["boxShadow"], expected_tile_shadow, f"{name} {key} shadow"
                )
            check(styles["tile"]["minHeight"] == "132px", f"{name}: hero tile height")
            _assert_color(styles["tileValue"]["color"], roles["ink"], f"{name} tile value ink")
            check(
                _first_family(styles["tileValue"]["fontFamily"]) == roles["heading_font"],
                f"{name}: tile value font",
            )
            check(
                abs(float(styles["tileValue"]["fontWeight"]) - expected_number_weight) <= 0.1,
                f"{name}: tile value weight",
            )
            _assert_letter_spacing(
                styles["tileValue"]["letterSpacing"],
                profile,
                "halcyon-num-spacing",
                _px(styles["tileValue"]["fontSize"]),
                f"{name} tile value",
            )
            check(
                _first_family(styles["tileHead"]["fontFamily"]) == roles["label_font"],
                f"{name}: tile head font",
            )
            _assert_color(styles["tileHead"]["color"], roles["muted"], f"{name} tile head ink")
            check(
                styles["tileHead"]["textTransform"] == expected_label_case,
                f"{name}: tile head text-transform",
            )
            _assert_color(styles["tileSub"]["color"], roles["secondary"], f"{name} tile sub ink")

            # Runtime tile: Halcyon active role with gradient, on-ink and number clock.
            runtime = styles["runtimeTile"]
            _assert_color(
                runtime["backgroundColor"], roles["active_bg"], f"{name} runtime active surface"
            )
            _assert_color(runtime["color"], roles["active_ink"], f"{name} runtime active ink")
            _assert_shadow(
                runtime["boxShadow"],
                _token(profile, "halcyon-on-shadow") or "none",
                f"{name} runtime active shadow",
            )
            if _token(profile, "hx-g"):
                check(
                    "linear-gradient" in runtime["backgroundImage"],
                    f"{name}: runtime sheen gradient missing",
                )
            else:
                check(
                    runtime["backgroundImage"] == "none",
                    f"{name}: unexpected runtime gradient {runtime['backgroundImage']!r}",
                )
            check(
                abs(_px(runtime["borderTopLeftRadius"]) - tile_radius) <= 0.15,
                f"{name}: runtime tile radius",
            )
            check(_px(runtime["minHeight"]) >= 96, f"{name}: runtime tile minimum height")
            _assert_color(
                styles["runtimeHead"]["color"], roles["active_ink"], f"{name} runtime head ink"
            )
            _assert_color(
                styles["runtimeTag"]["color"], roles["active_ink"], f"{name} runtime tag ink"
            )
            for key in ("runtimeDigits",):
                numeric = styles[key]
                check(
                    _first_family(numeric["fontFamily"]) == roles["number_font"],
                    f"{name}: {key} number font",
                )
                check(
                    abs(float(numeric["fontWeight"]) - expected_number_weight) <= 0.1,
                    f"{name}: {key} number weight",
                )
                _assert_letter_spacing(
                    numeric["letterSpacing"],
                    profile,
                    "halcyon-num-spacing",
                    _px(numeric["fontSize"]),
                    f"{name} {key}",
                )
                check(
                    numeric["fontVariantNumeric"] == "tabular-nums",
                    f"{name}: {key} tabular numerals",
                )
                _assert_color(numeric["color"], roles["active_ink"], f"{name}: {key} ink")
            check(
                _first_family(styles["runtimeLabel"]["fontFamily"]) == roles["label_font"],
                f"{name}: runtime unit label font",
            )
            _assert_color(
                styles["runtimeLabel"]["color"],
                roles["active_ink"],
                f"{name} runtime unit label ink",
            )

            # Availability tiles: load-tile surface, display value and semantic status dots.
            period = styles["period"]
            _assert_color(
                period["backgroundColor"], roles["tile_bg"], f"{name} availability surface"
            )
            check(period["backgroundImage"] == "none", f"{name}: availability tile has no gradient")
            check(_px(period["borderTopWidth"]) == 0, f"{name}: availability tile has no border")
            check(
                abs(_px(period["borderTopLeftRadius"]) - tile_radius) <= 0.15,
                f"{name}: availability radius",
            )
            _assert_shadow(period["boxShadow"], expected_tile_shadow, f"{name} availability shadow")
            check(period["minHeight"] == "132px", f"{name}: availability tile height")
            _assert_color(
                styles["periodHead"]["color"], roles["muted"], f"{name} availability label ink"
            )
            check(
                _first_family(styles["periodHead"]["fontFamily"]) == roles["label_font"],
                f"{name}: availability label font",
            )
            _assert_color(
                styles["periodValue"]["color"], roles["ink"], f"{name} availability value ink"
            )
            check(
                _first_family(styles["periodValue"]["fontFamily"]) == roles["heading_font"],
                f"{name}: availability value font",
            )
            check(
                abs(float(styles["periodValue"]["fontWeight"]) - expected_number_weight) <= 0.1,
                f"{name}: availability value weight",
            )
            _assert_letter_spacing(
                styles["periodValue"]["letterSpacing"],
                profile,
                "halcyon-num-spacing",
                _px(styles["periodValue"]["fontSize"]),
                f"{name} availability value",
            )
            check(
                styles["periodValue"]["fontVariantNumeric"] == "tabular-nums",
                f"{name}: availability tabular numerals",
            )
            _assert_color(
                styles["periodSummary"]["color"], roles["ink"], f"{name} availability summary ink"
            )
            _assert_color(
                styles["periodDotOk"]["backgroundColor"],
                roles["ok_token"],
                f"{name} availability ok dot",
            )
            _assert_color(
                styles["periodDotWarn"]["backgroundColor"],
                roles["warn_token"],
                f"{name} availability warn dot",
            )
            check(
                styles["periodDotBad"] is None and styles["periodDotNeutral"] is None,
                f"{name}: unexpected extra availability dots in healthy state",
            )

            # Outage statistics: compact metric tiles with number-role values.
            stat = styles["stat"]
            _assert_color(stat["backgroundColor"], roles["tile_bg"], f"{name} statistic surface")
            check(stat["backgroundImage"] == "none", f"{name}: statistic tile has no gradient")
            check(stat["borderTopWidth"] == "0px", f"{name}: statistic tile has no border")
            check(
                abs(_px(stat["borderTopLeftRadius"]) - tile_radius) <= 0.15,
                f"{name}: statistic radius",
            )
            _assert_shadow(stat["boxShadow"], expected_tile_shadow, f"{name} statistic shadow")
            check(_px(stat["minHeight"]) >= 96, f"{name}: statistic minimum height")
            _assert_color(
                styles["statHead"]["color"], roles["muted"], f"{name} statistic label ink"
            )
            check(
                _first_family(styles["statHead"]["fontFamily"]) == roles["label_font"],
                f"{name}: statistic label font",
            )
            for key in ("lastDate", "lastTime", "avgDigits", "totalNumber", "totalTime"):
                numeric = styles[key]
                check(
                    _first_family(numeric["fontFamily"]) == roles["number_font"],
                    f"{name}: {key} number font",
                )
                check(
                    abs(float(numeric["fontWeight"]) - expected_number_weight) <= 0.1,
                    f"{name}: {key} number weight",
                )
                _assert_letter_spacing(
                    numeric["letterSpacing"],
                    profile,
                    "halcyon-num-spacing",
                    _px(numeric["fontSize"]),
                    f"{name} {key}",
                )
                check(
                    numeric["fontVariantNumeric"] == "tabular-nums",
                    f"{name}: {key} tabular numerals",
                )
                _assert_color(numeric["color"], roles["ink"], f"{name}: {key} ink")
            check(
                _first_family(styles["totalUnit"]["fontFamily"]) == roles["label_font"],
                f"{name}: total unit font",
            )
            _assert_color(styles["totalUnit"]["color"], roles["muted"], f"{name} total unit ink")
            check(
                _first_family(styles["avgLabel"]["fontFamily"]) == roles["label_font"],
                f"{name}: average unit label font",
            )
            _assert_color(
                styles["avgLabel"]["color"], roles["ink"], f"{name} average unit label ink"
            )

            # Recent outages: unified surface panel, history icon and animated disclosure.
            _assert_color(
                styles["panel"]["backgroundColor"],
                roles["tile_bg"],
                f"{name} history panel surface",
            )
            check(
                abs(_px(styles["panel"]["borderTopLeftRadius"]) - tile_radius) <= 0.15,
                f"{name}: history panel radius",
            )
            _assert_shadow(
                styles["panel"]["boxShadow"], expected_tile_shadow, f"{name} history panel shadow"
            )
            _assert_color(
                styles["historyToggle"]["backgroundColor"],
                roles["tile_bg"],
                f"{name} history toggle surface matches panel",
            )
            check(
                abs(_px(styles["historyToggle"]["borderTopLeftRadius"]) - tile_radius) <= 0.15,
                f"{name}: history toggle top radius",
            )
            check(
                _px(styles["historyToggle"]["borderBottomLeftRadius"]) == 0,
                f"{name}: expanded history toggle joins body without radius",
            )
            check(
                _px(styles["historyToggle"]["minHeight"]) >= 56,
                f"{name}: history toggle minimum touch height",
            )
            check(styles["historyToggle"]["cursor"] == "pointer", f"{name}: history toggle cursor")
            check(
                _px(styles["historyToggle"]["borderTopWidth"]) == 0,
                f"{name}: history toggle has no border",
            )
            for margin_key in ("marginTop", "marginBottom", "marginLeft", "marginRight"):
                check(
                    _px(styles["historyHeading"][margin_key]) == 0,
                    f"{name}: history heading {margin_key} reset",
                )
            _assert_color(
                styles["historyIcon"]["color"], roles["accent_ink"], f"{name} history icon accent"
            )
            _assert_color(
                styles["historyIconSvg"]["color"],
                roles["accent_ink"],
                f"{name} history icon svg accent",
            )
            check(
                _px(styles["historyIconSvg"]["width"]) >= 18,
                f"{name}: history icon size",
            )
            _assert_color(styles["historyChevron"]["color"], roles["strong"], f"{name} chevron ink")
            _assert_color(
                styles["historyChevron"]["backgroundColor"],
                roles["raised_bg"],
                f"{name} chevron surface",
            )
            _assert_shadow(
                styles["historyChevron"]["boxShadow"],
                _token(profile, "halcyon-well-shadow")
                or _token(profile, "halcyon-tile-shadow")
                or "none",
                f"{name} chevron well shadow",
            )
            check(
                abs(_px(styles["historyChevron"]["width"]) - 28) <= 0.15
                and abs(_px(styles["historyChevron"]["height"]) - 28) <= 0.15,
                f"{name}: chevron geometry {styles['historyChevron']['width']}x{styles['historyChevron']['height']}",
            )
            check(
                _first_family(styles["panelTitle"]["fontFamily"]) == roles["heading_font"],
                f"{name}: history panel title font",
            )
            check(
                abs(float(styles["panelTitle"]["fontWeight"]) - expected_title_weight) <= 0.1,
                f"{name}: history panel title weight",
            )
            _assert_letter_spacing(
                styles["panelTitle"]["letterSpacing"],
                profile,
                "halcyon-display-spacing",
                _px(styles["panelTitle"]["fontSize"]),
                f"{name} history panel title",
            )
            _assert_color(
                styles["panelTitle"]["color"], roles["strong"], f"{name} history panel title ink"
            )
            _assert_color(
                styles["terminal"]["backgroundColor"],
                roles["tile_bg"],
                f"{name} terminal surface matches history panel",
            )
            _assert_color(
                styles["terminal"]["borderTopColor"],
                roles["card_line"],
                f"{name} terminal top rule",
            )
            check(
                abs(_px(styles["terminal"]["borderTopWidth"]) - expected_border_width) <= 0.02,
                f"{name}: terminal rule width",
            )
            _assert_color(styles["eventKey"]["color"], roles["muted"], f"{name} event key ink")
            check(
                _first_family(styles["eventKey"]["fontFamily"]) == roles["label_font"],
                f"{name}: event key font",
            )
            check(
                styles["eventKey"]["textTransform"] == expected_label_case,
                f"{name}: event key text-transform",
            )
            _assert_color(styles["eventValue"]["color"], roles["ink"], f"{name} event value ink")
            check(
                _first_family(styles["eventValue"]["fontFamily"]) == roles["number_font"],
                f"{name}: event value font",
            )
            check(
                abs(float(styles["eventValue"]["fontWeight"]) - expected_number_weight) <= 0.1,
                f"{name}: event value weight",
            )
            _assert_letter_spacing(
                styles["eventValue"]["letterSpacing"],
                profile,
                "halcyon-num-spacing",
                _px(styles["eventValue"]["fontSize"]),
                f"{name} event value",
            )
            check(
                _first_family(styles["eventDigits"]["fontFamily"]) == roles["number_font"],
                f"{name}: event duration font",
            )
            check(
                abs(float(styles["eventDigits"]["fontWeight"]) - expected_number_weight) <= 0.1,
                f"{name}: event duration weight",
            )
            _assert_color(
                styles["eventDigits"]["color"], roles["ink"], f"{name} event duration ink"
            )
            check(
                _first_family(styles["eventLabel"]["fontFamily"]) == roles["label_font"],
                f"{name}: event duration unit font",
            )
            check(
                _first_family(styles["badgeFinished"]["fontFamily"]) == roles["label_font"],
                f"{name}: badge font",
            )
            _assert_color(
                styles["badgeFinished"]["color"], roles["muted"], f"{name} finished badge ink"
            )
            _assert_color(
                styles["badgeFinished"]["backgroundColor"],
                roles["tile_bg"],
                f"{name} finished badge surface",
            )
            badge_radius = _expected_radius_from_calc(
                profile, "ha-badge-border-radius", expected_pill_radius
            )
            check(
                abs(_px(styles["badgeFinished"]["borderTopLeftRadius"]) - badge_radius) <= 0.15,
                f"{name}: badge radius",
            )
            check(
                styles["badgeFinished"]["textTransform"] == expected_label_case,
                f"{name}: badge text-transform",
            )

            # Glass depth follows the real blur factor; opaque profiles stay unblurred.
            blur_factor = float(_token(profile, "halcyon-blur") or 1)
            depth = max(0.0, blur_factor - 1.0)
            expected_blur = depth * 18
            expected_saturation = 1 + depth * 1.5
            numbers = [
                float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", styles["card"]["backdropFilter"])
            ]
            check(
                len(numbers) == 2
                and abs(numbers[0] - expected_blur) <= 0.11
                and abs(numbers[1] - expected_saturation) <= 0.03,
                f"{name}: glass depth {styles['card']['backdropFilter']!r}",
            )
        except AssertionError as exc:
            failures.append(f"{name}: {exc}")

    assert not failures, "\n".join(failures[:30])


def _transform_rotation_degrees(transform: str) -> float:
    if not transform or transform == "none":
        return 0.0
    match = re.fullmatch(r"matrix\(([^)]+)\)", transform.strip())
    if not match:
        return 0.0
    values = [float(part) for part in re.split(r"[,\s]+", match.group(1).strip()) if part]
    if len(values) < 2:
        return 0.0
    return math.degrees(math.atan2(values[1], values[0])) % 360.0


def test_history_disclosure_keyboard_click_animation_and_reduced_motion(
    browser_metrics: dict,
) -> None:
    failures = []
    results = browser_metrics["disclosure"]
    expected_keys = {
        f"{profile}:{width}"
        for profile in ("halcyon-modern-dark", "ha-default-light", "ha-default-dark")
        for width in WIDTHS
    }
    if set(results) != expected_keys:
        failures.append(
            f"disclosure interaction matrix incomplete: {sorted(set(results) ^ expected_keys)}"
        )
    for key in sorted(expected_keys):
        result = results.get(key, {})
        if "error" in result:
            failures.append(f"{key}: {result['error']}")
            continue
        before = result.get("before") or {}
        after_enter = result.get("afterEnter") or {}
        after_space = result.get("afterSpace") or {}
        after_click_collapse = result.get("afterClickCollapse") or {}
        after_click_expand = result.get("afterClickExpand") or {}
        label = key

        def check(condition: bool, message: str, label: str = label) -> None:
            if not condition:
                failures.append(f"{label}: {message}")

        check(before.get("present") is True, "history disclosure missing")
        check(
            before.get("tagName") == "button" and before.get("type") == "button",
            "header is not a native button",
        )
        check(before.get("expanded") == "true", "initial aria-expanded should be true")
        check(
            before.get("controls") == "po-history-body" == before.get("bodyId"),
            "aria-controls/body id mismatch",
        )
        check(before.get("bodyRole") == "region", "history body role should be region")
        check(
            before.get("bodyLabelledby") == before.get("titleId"),
            "history body is not labelled by title",
        )
        check(before.get("bodyHidden") is False, "initial history body should be visible")
        check(before.get("iconName") == "mdi:history", f"history icon {before.get('iconName')!r}")
        check(
            before.get("chevronName") == "mdi:chevron-down",
            f"chevron icon {before.get('chevronName')!r}",
        )
        check(before.get("promptPresent") is False, "legacy prompt still present")
        check(before.get("rows", 0) > 0, "history rows missing")
        check(before.get("toggleFocused") is True, "disclosure could not receive keyboard focus")
        check(
            before.get("focusVisible") is True, "focused disclosure does not match :focus-visible"
        )
        check(
            before.get("toggleOutlineStyle") == "solid",
            f"focus outline style {before.get('toggleOutlineStyle')!r}",
        )
        check(
            before.get("toggleOutlineWidth") == "2px",
            f"focus outline width {before.get('toggleOutlineWidth')!r}",
        )
        check(
            before.get("toggleOutlineOffset") == "2px",
            f"focus outline offset {before.get('toggleOutlineOffset')!r}",
        )
        check(
            before.get("toggleOutlineColor") not in ("", "rgba(0, 0, 0, 0)", "transparent"),
            "focus outline colour missing",
        )
        check(
            before.get("chevronTransitionProperty") == "transform",
            f"chevron transition property {before.get('chevronTransitionProperty')!r}",
        )
        check(
            before.get("chevronTransitionDuration") not in ("", "0s"),
            f"chevron transition duration {before.get('chevronTransitionDuration')!r}",
        )
        check(
            abs(_transform_rotation_degrees(before.get("chevronTransform", "")) - 0.0) <= 1.0,
            f"initial chevron rotation {before.get('chevronTransform')!r}",
        )
        check(
            before.get("panelBackground") == before.get("bodyBackground"),
            f"history header and body backgrounds differ ({before.get('panelBackground')!r} vs {before.get('bodyBackground')!r})",
        )
        check(
            before.get("toggleBackground") == before.get("panelBackground"),
            f"history toggle background differs from panel ({before.get('toggleBackground')!r} vs {before.get('panelBackground')!r})",
        )

        # Enter collapses: arrow points up (180deg), body hidden, rows preserved.
        check(after_enter.get("expanded") == "false", "Enter did not collapse history")
        check(after_enter.get("panelExpanded") == "false", "collapsed panel attribute missing")
        check(
            after_enter.get("bodyHidden") is True and after_enter.get("bodyDisplay") == "none",
            "collapsed body still visible",
        )
        check(
            after_enter.get("bodyHeight") == 0,
            f"collapsed body height {after_enter.get('bodyHeight')}",
        )
        check(
            after_enter.get("rows") == before.get("rows")
            and after_enter.get("rowIds") == before.get("rowIds"),
            "collapsed history lost rows/state",
        )
        check(
            after_enter.get("panelHeight", 99999) < before.get("panelHeight", 0),
            "collapsed panel is not shorter than expanded",
        )
        check(
            abs(_transform_rotation_degrees(after_enter.get("chevronTransform", "")) - 180.0)
            <= 1.5,
            f"collapsed chevron rotation {after_enter.get('chevronTransform')!r}",
        )
        check(after_enter.get("toggleFocused") is True, "focus lost after Enter collapse")

        # Space expands again with data intact and arrow pointing down.
        check(after_space.get("expanded") == "true", "Space did not expand history")
        check(after_space.get("panelExpanded") == "true", "expanded panel attribute missing")
        check(
            after_space.get("bodyHidden") is False and after_space.get("bodyDisplay") != "none",
            "expanded body hidden",
        )
        check(after_space.get("bodyHeight", 0) > 0, "expanded body has no height")
        check(
            after_space.get("rows") == before.get("rows")
            and after_space.get("rowIds") == before.get("rowIds"),
            "expanded history changed rows/state",
        )
        check(
            abs(_transform_rotation_degrees(after_space.get("chevronTransform", "")) - 0.0) <= 1.0,
            f"re-expanded chevron rotation {after_space.get('chevronTransform')!r}",
        )

        # Click on the whole header toggles both ways.
        check(
            after_click_collapse.get("expanded") == "false"
            and after_click_collapse.get("bodyHidden") is True,
            "click did not collapse history",
        )
        check(after_click_collapse.get("rows") == before.get("rows"), "click collapse lost rows")
        check(
            abs(
                _transform_rotation_degrees(after_click_collapse.get("chevronTransform", ""))
                - 180.0
            )
            <= 1.5,
            "click collapse did not rotate chevron up",
        )
        check(
            after_click_expand.get("expanded") == "true"
            and after_click_expand.get("bodyHidden") is False,
            "second click did not expand history",
        )
        check(after_click_expand.get("rows") == before.get("rows"), "click expand lost rows")
        check(
            abs(_transform_rotation_degrees(after_click_expand.get("chevronTransform", "")) - 0.0)
            <= 1.0,
            "click expand did not rotate chevron down",
        )

    reduced = browser_metrics.get("reducedMotionRule", {})
    if reduced.get("matches") is not False:
        failures.append(f"normal browser run unexpectedly reports reduced motion: {reduced}")
    if reduced.get("hasReduceRule") is not True:
        failures.append(
            "prefers-reduced-motion: reduce rule disabling chevron transition not found in shadow styles"
        )
    assert not failures, "\n".join(failures[:40])


def test_active_outage_and_hover_focus_styles_follow_halcyon(browser_metrics: dict) -> None:
    profiles = json.loads(PROFILES_FILE.read_text(encoding="utf-8"))["profiles"]
    modern_dark = profiles["halcyon-modern-dark"]
    failures = []

    def check(condition: bool, message: str) -> None:
        if not condition:
            failures.append(message)

    for rec in browser_metrics["records"]:
        if rec["width"] != 820:
            continue
        name = rec["profile"]
        profile = profiles[name]
        roles = _roles(profile, name)
        styles = rec["styles"]
        try:
            if rec["scenario"] == "active_outage":
                # Battery source, active outage and runtime tiles share the native active role.
                for key in ("tile", "statusTile", "runtimeTile"):
                    _assert_color(
                        styles[key]["backgroundColor"],
                        roles["active_bg"],
                        f"{name}: {key} active surface",
                    )
                    _assert_color(
                        styles[key]["color"], roles["active_ink"], f"{name}: {key} active ink"
                    )
                    _assert_shadow(
                        styles[key]["boxShadow"],
                        _token(profile, "halcyon-on-shadow") or "none",
                        f"{name} {key} active shadow",
                    )
                    if _token(profile, "hx-g"):
                        check(
                            "linear-gradient" in styles[key]["backgroundImage"],
                            f"{name}: {key} active gradient missing",
                        )
                    else:
                        check(
                            styles[key]["backgroundImage"] == "none",
                            f"{name}: {key} unexpected active gradient",
                        )
                _assert_color(
                    styles["tileValue"]["color"],
                    roles["active_ink"],
                    f"{name}: active source value ink",
                )
                _assert_color(
                    styles["statusValue"]["color"],
                    roles["active_ink"],
                    f"{name}: active status value ink",
                )
                # Pill switches to battery tone with a non-green dot and strong label.
                _assert_color(
                    styles["pillDot"]["backgroundColor"],
                    roles["warn_token"],
                    f"{name}: battery pill dot",
                )
                _assert_color(
                    styles["pill"]["color"], roles["strong"], f"{name}: battery pill text"
                )
                expected_semibold = _expected_weight(profile, ("ha-font-weight-semibold",), 600)
                check(
                    abs(float(styles["pill"]["fontWeight"]) - expected_semibold) <= 0.1,
                    f"{name}: battery pill weight",
                )
                # Ongoing badge keeps the red outage dot with strong ink.
                _assert_color(
                    styles["badgeOngoing"]["color"], roles["strong"], f"{name}: ongoing badge ink"
                )
                _assert_color(
                    styles["badgeOngoingDot"]["backgroundColor"],
                    roles["bad_token"],
                    f"{name}: ongoing badge dot",
                )
                check(
                    abs(float(styles["badgeOngoing"]["fontWeight"]) - expected_semibold) <= 0.1,
                    f"{name}: ongoing badge weight",
                )
            elif rec["scenario"] == "runtime_no_load":
                # Unavailable runtime tile returns to the neutral theme surface without active tokens.
                runtime = styles["runtimeTile"]
                _assert_color(
                    runtime["backgroundColor"], roles["tile_bg"], f"{name}: no-load runtime surface"
                )
                check(
                    runtime["backgroundImage"] == "none",
                    f"{name}: no-load runtime must not keep the gradient",
                )
                _assert_shadow(
                    runtime["boxShadow"],
                    _token(profile, "halcyon-tile-shadow") or "none",
                    f"{name}: no-load runtime shadow",
                )
                _assert_color(runtime["color"], roles["ink"], f"{name}: no-load runtime ink")
                _assert_color(
                    styles["runtimeEmpty"]["color"], roles["ink"], f"{name}: runtime dash ink"
                )
                _assert_color(
                    styles["tile"]["backgroundColor"],
                    roles["tile_bg"],
                    f"{name}: standard source tile stays neutral",
                )
                _assert_color(
                    styles["statusTile"]["backgroundColor"],
                    roles["tile_bg"],
                    f"{name}: standard outage tile stays neutral",
                )
            elif rec["scenario"] == "unavailable":
                _assert_color(
                    styles["tile"]["backgroundColor"],
                    roles["tile_bg"],
                    f"{name}: unavailable source tile stays neutral",
                )
                _assert_color(
                    styles["runtimeTile"]["backgroundColor"],
                    roles["tile_bg"],
                    f"{name}: unavailable runtime tile stays neutral",
                )
                _assert_color(
                    styles["pillDot"]["backgroundColor"],
                    roles["muted"],
                    f"{name}: unknown pill dot is muted",
                )
                _assert_color(
                    styles["periodDotNeutral"]["backgroundColor"],
                    roles["muted"],
                    f"{name}: unavailable availability dot is muted",
                )
            elif rec["scenario"] == "degraded":
                _assert_color(
                    styles["periodDotOk"]["backgroundColor"],
                    roles["ok_token"],
                    f"{name}: degraded ok dot",
                )
                _assert_color(
                    styles["periodDotWarn"]["backgroundColor"],
                    roles["warn_token"],
                    f"{name}: degraded warn dot",
                )
                _assert_color(
                    styles["periodDotBad"]["backgroundColor"],
                    roles["bad_token"],
                    f"{name}: degraded bad dot",
                )
        except AssertionError as exc:
            failures.append(f"{name}: {exc}")
    assert not failures, "\n".join(failures[:30])

    hovers = browser_metrics["hovers"]
    standard = hovers["standard"]
    assert "error" not in standard, standard
    assert standard["hover"] is True, standard
    _assert_color(
        standard["before"], _token(modern_dark, "halcyon-surface-2"), "hover before surface-2"
    )
    _assert_color(standard["bg"], _token(modern_dark, "halcyon-surface-3"), "hover surface-3")
    assert standard["before"] != standard["bg"]

    active = hovers["active"]
    assert "error" not in active, active
    assert active["hover"] is True, active
    _assert_color(
        active["before"], _token(modern_dark, "primary-color"), "active hover before primary"
    )
    expected_active_hover = _mix_srgb(
        _token(modern_dark, "primary-color"), _token(modern_dark, "halcyon-text"), 90
    )
    _assert_color(active["bg"], expected_active_hover, "active hover is a theme-derived mix")
    assert active["bg"] != active["before"]

    history_hover = hovers["history"]
    assert "error" not in history_hover, history_hover
    assert history_hover["hover"] is True, history_hover
    _assert_color(
        history_hover["before"],
        _token(modern_dark, "halcyon-surface-2"),
        "history header hover before surface-2",
    )
    _assert_color(
        history_hover["bg"],
        _token(modern_dark, "halcyon-surface-3"),
        "history header hover surface-3",
    )
    assert history_hover["before"] != history_hover["bg"]

    editor = browser_metrics["editor"]
    accent_text = _token(modern_dark, "halcyon-accent-text")
    _assert_color(
        editor["focused"]["outlineColor"], accent_text, "editor focus outline accent-text"
    )
    _assert_color(editor["focused"]["borderColor"], accent_text, "editor focus border accent-text")
    _assert_color(
        editor["focused"]["backgroundColor"],
        _token(modern_dark, "halcyon-surface-2"),
        "editor input surface-2",
    )
    _assert_color(editor["root"]["color"], _token(modern_dark, "halcyon-text"), "editor text")
    assert _first_family(editor["root"]["fontFamily"]) == _first_family(
        _token(modern_dark, "halcyon-font")
    )


def test_visual_editor_runtime_workflow_and_accessibility(browser_metrics: dict) -> None:
    """Real Firefox DOM interaction with the source-driven 2.2 visual editor.

    Home Assistant's native ha-entity-picker is represented by a test double
    implementing its public property/event interface; native mode, select and
    numeric controls are exercised through real DOM events. Backend preview is a
    synthetic callWS mock returning the documented result shape.
    """
    result = browser_metrics.get("editorRuntime") or {}
    assert result, "editor runtime workflow results missing"
    assert browser_metrics.get("errors") == []

    initial = result["initial"]
    assert initial["hasSection"] is True
    assert initial["heading"] == "Czas zasilania z magazynu"
    assert (
        initial["description"]
        == "Określ, jak szacować czas zasilania domu z baterii podczas awarii sieci."
    )
    assert initial["modeOptions"] == ["sensor", "calculated", "disabled"]
    assert initial["modeOptionLabels"] == [
        "Istniejący sensor",
        "Automatyczne obliczanie",
        "Wyłączone",
    ]
    assert initial["modeValue"] == "sensor"
    assert initial["fields"] == ["mode", "runtime_entity"]
    assert initial["hasSubmitOrNext"] is False
    runtime_picker = initial["pickers"][0]
    assert runtime_picker["field"] == "runtime_entity"
    assert runtime_picker["hasHass"] is True
    assert runtime_picker["domains"] == ["sensor"]
    assert runtime_picker["label"] == "Sensor czasu podtrzymania"
    assert runtime_picker["value"] == "sensor.power_outages_battery_runtime"
    assert runtime_picker["optionCount"] >= 10
    assert initial["config"].get("runtime") is None
    assert initial["config"]["title"] == "Synthetic editor"

    calculated = result["calculated"]
    assert calculated["modeValue"] == "calculated"
    assert calculated["modeOptionLabels"] == [
        "Istniejący sensor",
        "Automatyczne obliczanie",
        "Wyłączone",
    ]
    assert calculated["fields"] == [
        "mode",
        "load_entity",
        "soc_source",
        "soc_entity",
        "capacity_source",
        "profile",
        "modules",
        "min_soc_source",
        "min_soc",
        "efficiency_source",
        "efficiency",
    ]
    assert calculated["hasSubmitOrNext"] is False
    assert "calculated" in calculated["groups"]
    assert "measurements" in calculated["groups"]
    assert "storage" in calculated["groups"]
    assert calculated["advancedOpen"] is False
    assert result["calcEventCount"] == 1
    runtime_cfg = calculated["config"]["runtime"]
    assert runtime_cfg["mode"] == "calculated"
    assert runtime_cfg["load_entity"] == "sensor.deye_falownik_load_power"
    assert runtime_cfg["soc_source"] == "entity"
    assert runtime_cfg["soc_entity"] == "sensor.deye_falownik_battery"
    assert runtime_cfg["capacity_source"] == "auto"
    assert runtime_cfg["min_soc_source"] == "default"
    assert runtime_cfg["min_soc"] == 10
    assert runtime_cfg["efficiency_source"] == "default"
    assert runtime_cfg["efficiency"] == 95
    assert "capacity_kwh" not in runtime_cfg, (
        "automatic calculation must not force manual 16 kWh capacity"
    )
    assert "profile" not in runtime_cfg, "automatic recognition stays selected initially"
    pickers = {picker["field"]: picker for picker in calculated["pickers"]}
    assert set(pickers) == {"load_entity", "soc_entity"}
    assert pickers["load_entity"]["hasHass"] is True
    assert pickers["load_entity"]["domains"] == ["sensor"]
    assert pickers["load_entity"]["label"] == "Obciążenie domu"
    assert pickers["load_entity"]["value"] == "sensor.deye_falownik_load_power"
    assert pickers["load_entity"]["inputValue"] == "sensor.deye_falownik_load_power"
    assert pickers["load_entity"]["optionCount"] >= 15
    assert pickers["soc_entity"]["label"] == "Aktualny SOC magazynu"
    assert pickers["soc_entity"]["value"] == "sensor.deye_falownik_battery"
    numbers = {item["field"]: item for item in calculated["numbers"]}
    assert set(numbers) == {"modules", "min_soc", "efficiency"}
    assert [numbers[field]["value"] for field in ("modules", "min_soc", "efficiency")] == [
        "1",
        "10",
        "95",
    ]
    assert (
        numbers["modules"]["min"] == "1"
        and numbers["modules"]["max"] == "64"
        and numbers["modules"]["step"] == "1"
    )
    assert numbers["min_soc"]["min"] == "0" and numbers["min_soc"]["max"] == "100"
    assert numbers["efficiency"]["max"] == "100"
    selects = {item["field"]: item for item in calculated["selects"]}
    assert selects["soc_source"]["value"] == "entity"
    assert selects["soc_source"]["options"] == ["entity", "manual"]
    assert selects["capacity_source"]["value"] == "auto"
    assert selects["capacity_source"]["options"] == ["auto", "entity", "calculated", "manual"]
    assert selects["profile"]["value"] == ""
    assert "Deye SE-F16-C LV" in selects["profile"]["labels"]
    assert selects["min_soc_source"]["value"] == "default"
    assert selects["efficiency_source"]["value"] == "default"
    for label in (
        "Dane pomiarowe",
        "Magazyn energii",
        "Parametry zaawansowane",
        "Encja chwilowej mocy pobieranej przez dom w W lub kW",
        "Poziom naładowania baterii w %",
        "Domyślnie 10 %",
        "Domyślna rezerwa 10 %, sprawność 95 %",
        "Domyślna (95 %)",
        "Liczba modułów",
        "nie są liczone podwójnie",
    ):
        assert label in calculated["sectionText"]
    for profile_text in (
        "Rozpoznany profil magazynu",
        "Deye",
        "SE-F16-C LV",
        "Pojemność nominalna",
        "16,08 kWh",
        "Pojemność użytkowa (producent)",
        "14,4 kWh",
        "Pojemność katalogowa",
        "16 kWh",
        "Pojemność przyjęta do obliczeń",
        "Liczba modułów",
        "Profil urządzenia",
    ):
        assert profile_text in calculated["profileText"], (
            f"profile preview missing {profile_text}: {calculated['profileText']}"
        )
    for source_text in (
        "Źródła parametrów",
        "Obciążenie domu",
        "Encja Home Assistant",
        "Wartość domyślna",
        "Profil urządzenia",
        "10 %",
        "95 %",
    ):
        assert source_text in calculated["sourcesText"], (
            f"sources preview missing {source_text}: {calculated['sourcesText']}"
        )
    assert result["manualCapacitySnapshot"]["config"]["runtime"]["capacity_source"] == "manual"
    assert "capacity_kwh" in result["manualCapacitySnapshot"]["fields"]
    assert (
        result["manualCapacitySnapshot"]["config"]["runtime"]["load_entity"]
        == "sensor.custom_house_load"
    )
    assert (
        result["manualCapacitySnapshot"]["config"]["runtime"]["soc_entity"]
        == "sensor.custom_battery_soc"
    )
    assert result["invalidCapacity"]["validity"]
    assert "capacity_kwh" not in result["invalidConfig"]["runtime"]
    assert result["invalidEventCount"] == result["calcEventCount"] + 3
    focus = result["numberFocus"]
    assert focus["active"] is True
    assert focus["outlineStyle"] == "solid"
    assert focus["outlineWidth"] == "2px"
    assert focus["outlineOffset"] == "2px"
    assert focus["outlineColor"] not in ("", "rgba(0, 0, 0, 0)", "transparent")
    assert result["advancedBefore"] is False
    assert "soc_value" in result["manualSocSnapshot"]["fields"]
    assert "nie jest odczytem BMS" in result["manualSocSnapshot"]["sectionText"]
    manual_soc_selects = {item["field"]: item for item in result["manualSocSnapshot"]["selects"]}
    assert manual_soc_selects["soc_source"]["value"] == "manual"
    assert "Ręczna wartość statyczna" in manual_soc_selects["soc_source"]["labels"]
    edited = result["edited"]["config"]["runtime"]
    assert edited["mode"] == "calculated"
    assert edited["load_entity"] == "sensor.custom_house_load"
    assert edited["soc_source"] == "manual"
    assert edited["soc_value"] == 75
    assert edited["soc_entity"] == "sensor.custom_battery_soc"  # hidden value preserved
    assert edited["capacity_source"] == "manual"
    assert edited["capacity_kwh"] == 10
    assert edited["min_soc_source"] == "manual"
    assert edited["min_soc"] == 20
    assert edited["efficiency_source"] == "manual"
    assert edited["efficiency"] == 90
    assert result["eventsCount"] == 9
    assert result["lastEventConfig"]["type"] == "custom:power-outages-card"
    assert result["lastEventConfig"]["title"] == "Synthetic editor"
    assert result["previewCalls"] and result["previewCalls"][0]["capacity_source"] == "auto"
    assert all(call["type"] == "power_outages/runtime_calculate" for call in result["previewCalls"])
    assert all(call["mode"] == "calculated" for call in result["previewCalls"])

    reopened = result["reopened"]
    assert reopened["modeValue"] == "calculated"
    assert reopened["config"]["runtime"] == edited
    assert reopened["advancedOpen"] is True
    reopened_numbers = {item["field"]: item["value"] for item in reopened["numbers"]}
    assert reopened_numbers == {
        "soc_value": "75",
        "capacity_kwh": "10",
        "min_soc": "20",
        "efficiency": "90",
    }
    reopened_pickers = {picker["field"]: picker for picker in reopened["pickers"]}
    assert set(reopened_pickers) == {"load_entity"}
    assert reopened_pickers["load_entity"]["value"] == "sensor.custom_house_load"
    assert "Wartość ręczna" in reopened["profileText"] and "10 kWh" in reopened["profileText"]
    assert (
        "Wartość ręczna" in reopened["sourcesText"] and "nieodczyt BMS" in reopened["sourcesText"]
    )

    sensor_mode = result["sensorMode"]
    assert sensor_mode["modeValue"] == "sensor"
    assert sensor_mode["fields"] == ["mode", "runtime_entity"]
    assert sensor_mode["config"]["runtime"]["mode"] == "sensor"
    assert sensor_mode["config"]["runtime"]["load_entity"] == "sensor.custom_house_load"
    assert sensor_mode["config"]["runtime"]["capacity_kwh"] == 10

    disabled_mode = result["disabledMode"]
    assert disabled_mode["modeValue"] == "disabled"
    assert disabled_mode["fields"] == ["mode"]
    assert disabled_mode["pickers"] == []
    assert disabled_mode["numbers"] == []
    assert "Kafelek czasu zasilania z magazynu jest ukryty" in disabled_mode["sectionText"]
    assert disabled_mode["config"]["runtime"]["mode"] == "disabled"
    assert disabled_mode["config"]["runtime"]["capacity_kwh"] == 10

    back = result["backToCalculated"]
    assert back["modeValue"] == "calculated"
    assert back["config"]["runtime"]["mode"] == "calculated"
    assert back["config"]["runtime"]["load_entity"] == "sensor.custom_house_load"
    assert back["config"]["runtime"]["soc_source"] == "manual"
    assert back["config"]["runtime"]["soc_value"] == 75
    assert back["config"]["runtime"]["capacity_source"] == "manual"
    assert back["config"]["runtime"]["capacity_kwh"] == 10
    assert {item["field"]: item["value"] for item in back["numbers"]} == {
        "soc_value": "75",
        "capacity_kwh": "10",
        "min_soc": "20",
        "efficiency": "90",
    }

    profile_auto = result["profileAuto"]
    assert profile_auto["config"]["runtime"]["capacity_source"] == "auto"
    assert "Rozpoznany profil magazynu" in profile_auto["profileText"]
    assert (
        "SE-F16-C LV" in profile_auto["profileText"] and "14,4 kWh" in profile_auto["profileText"]
    )
    assert "Wybór" not in profile_auto["profileText"]
    profile_selected = result["profileSelected"]
    assert profile_selected["config"]["runtime"]["profile"] == "deye_se_f16_c_lv"
    assert "Wybrany profil" in profile_selected["profileText"]
    assert profile_selected["profileText"].count("SE-F16-C LV") >= 1
    assert result["narrow"]["editorOverflow"] is False
    assert result["narrowProfile"]["editorOverflow"] is False


def test_visual_editor_three_themes_and_four_widths_without_overflow(browser_metrics: dict) -> None:
    """Real Firefox rendering of the 2.2 runtime editor in Halcyon/HA light/HA dark."""
    layouts = browser_metrics.get("editorLayouts") or []
    assert browser_metrics.get("errors") == []
    assert len(layouts) == 3 * len(WIDTHS)
    seen = {(record["profile"], record["width"]) for record in layouts}
    assert seen == {
        (profile, width)
        for profile in ("halcyon-modern-dark", "ha-default-light", "ha-default-dark")
        for width in WIDTHS
    }
    for record in layouts:
        label = f"{record['profile']} {record['width']}px editor"
        assert record["customElementConnected"] is True
        assert record["heading"] == "Czas zasilania z magazynu"
        assert (
            record["description"]
            == "Określ, jak szacować czas zasilania domu z baterii podczas awarii sieci."
        )
        assert abs(record["editorWidth"] - record["width"]) <= 2, (
            f"{label}: editor width {record['editorWidth']}"
        )
        assert not record["overflow"], f"{label}: overflow {record['overflow']}"
        assert not record["clipped"], f"{label}: clipped {record['clipped']}"
        assert record["scrollOverflow"] is False, f"{label}: scroll overflow"
        assert record["pickerCount"] == 2 and record["groupCount"] == 4
        assert record["previewCalls"] > 0 and record["hasPreview"] is True, (
            f"{label}: preview not requested"
        )
        assert "Rozpoznany profil magazynu" in record["profileText"], (
            f"{label}: {record['profileText']!r}"
        )
        assert "Deye" in record["profileText"] and "SE-F16-C LV" in record["profileText"]
        assert "16" in record["profileText"] and "14,4" in record["profileText"]
        assert "Źródła parametrów" in record["sourcesText"]
        assert (
            "Profil urządzenia" in record["sourcesText"]
            and "Encja Home Assistant" in record["sourcesText"]
        )
        for text in (
            "Dane pomiarowe",
            "Magazyn energii",
            "Parametry zaawansowane",
            "Domyślna rezerwa 10 %, sprawność 95 %",
        ):
            assert text in record["sectionText"], f"{label}: missing {text}"
        assert record["color"] not in ("", "rgba(0, 0, 0, 0)") and record[
            "backgroundColor"
        ] not in ("", "rgba(0, 0, 0, 0)")


def test_real_browser_multiple_runtime_cards_are_independent(browser_metrics: dict) -> None:
    result = browser_metrics.get("runtimeCards") or {}
    assert result, "runtime card interaction results missing"
    assert result.get("errors") == []
    before = result["before"]
    assert before["a"] == {
        "title": "Card A",
        "hasTile": True,
        "state": "ok",
        "mode": "calculated",
        "estimate": "true",
        "clock": "05:19:12",
        "tag": "Szacunek",
        "text": before["a"]["text"],
    }
    assert "05h:19min:12s" in before["a"]["text"]
    assert before["b"] == {
        "title": "Card B",
        "hasTile": True,
        "state": "ok",
        "mode": "calculated",
        "estimate": "true",
        "clock": "07:12:00",
        "tag": "Szacunek",
        "text": before["b"]["text"],
    }
    assert "07h:12min:00s" in before["b"]["text"]
    assert before["error"]["hasTile"] is True
    assert before["error"]["state"] == "communication_error"
    assert "Brak danych" in before["error"]["text"]
    assert "synthetic transport error" not in before["error"]["text"]
    assert before["disabled"]["title"] == "Card disabled"
    assert before["disabled"]["hasTile"] is False
    assert before["disabled"]["clock"] == ""
    assert before["disabled"]["text"] == ""
    by_label = {}
    for call in result["calls"]:
        by_label.setdefault(call["label"], []).append(call["payload"])
    assert set(by_label) == {"A", "B", "error"}
    assert len(by_label["A"]) == len(by_label["B"]) == len(by_label["error"]) == 1
    assert by_label["A"][0] == {
        "type": "power_outages/runtime_calculate",
        "mode": "calculated",
        "load_entity": "sensor.house_a_load",
        "soc_entity": "sensor.house_a_soc",
        "capacity_kwh": 16,
        "min_soc": 10,
        "efficiency": 95,
    }
    assert by_label["B"][0]["capacity_kwh"] == 10
    assert by_label["B"][0]["min_soc"] == 20
    assert by_label["B"][0]["efficiency"] == 90
    after = result["afterDisable"]
    assert after["a"]["hasTile"] is False
    assert after["a"]["clock"] == ""
    assert after["b"]["clock"] == before["b"]["clock"]
    assert after["b"]["text"] == before["b"]["text"]
    assert after["callsAdded"] == 0
