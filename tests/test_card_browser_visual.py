# ruff: noqa: E501
"""Headless-Firefox visual, responsive, accessibility and token regression tests.

Runs the real card/editor bundle in isolated loopback Firefox with the captured
Halcyon and Home Assistant default theme tokens. All data and WebSocket results
are synthetic; no Home Assistant instance or external network is used.
"""

from __future__ import annotations

import base64
import datetime as _dt
import http.server
import json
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
    "grid_entity": "binary_sensor.synthetic_grid",
}
CORE_WIDTHS = (1280, 820, 520, 380)
KEY_PROFILES = (
    "halcyon-modern-dark",
    "halcyon-modern-light",
    "ha-default-dark",
    "ha-default-light",
)
RESPONSIVE_WIDTHS = (1440, 1024, 768, 430, 390, 360)
REQUIRED_SCENARIOS = {
    "healthy",
    "restored",
    "long_history",
    "empty_history",
    "unavailable",
    "active_outage",
    "degraded",
    "runtime_ok",
    "runtime_low_soc",
    "runtime_no_load",
    "runtime_not_configured",
    "runtime_unavailable",
    "runtime_disabled",
    "layout_hidden",
    "layout_custom",
}

EDITOR_CONFIG = {
    "type": "custom:power-outages-card",
    "title": "",
    "language": "pl",
    "show_history": True,
    "history_limit": 5,
    "compact": False,
    "entities": {},
    "grid_entity": "binary_sensor.synthetic_grid",
    "runtime": {
        "capacity_source": "manual",
        "capacity_value": 16,
        "capacity_unit": "kWh",
        "soc_entity": "sensor.synthetic_battery_soc",
        "load_entity": "sensor.synthetic_house_load",
        "min_soc_source": "manual",
        "min_soc": 10,
        "max_soc_source": "manual",
        "max_soc": 100,
    },
    "notifications": {
        "outage": {
            "enabled": True,
            "title": "Awaria zasilania",
            "message": "Wykryto brak zasilania z sieci. Dom korzysta z magazynu energii.",
            "icon": "mdi:power-plug-off",
            "priority": "critical",
        },
        "restore": {
            "enabled": True,
            "title": "Powrót zasilania",
            "message": "Zasilanie z sieci zostało przywrócone.",
            "icon": "mdi:power-plug",
            "priority": "normal",
        },
        "soc_thresholds": [],
    },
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
        "binary_sensor.synthetic_grid": _state(
            "on", friendly_name="Zasilanie z sieci", device_class="power"
        ),
        "binary_sensor.synthetic_backup": _state("off", friendly_name="Praca z magazynu"),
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
        "sensor.synthetic_house_load": _state(
            "2000",
            unit_of_measurement="W",
            device_class="power",
            state_class="measurement",
            friendly_name="Obciążenie domu",
        ),
        "sensor.synthetic_battery_soc": _state(
            "80",
            unit_of_measurement="%",
            device_class="battery",
            state_class="measurement",
            friendly_name="SOC baterii",
        ),
        "sensor.synthetic_battery_capacity": _state(
            "16000", unit_of_measurement="Wh", friendly_name="Pojemność magazynu"
        ),
        "number.synthetic_min_soc": _state(
            "10", unit_of_measurement="%", friendly_name="Minimalny SOC"
        ),
        "sensor.synthetic_max_soc": _state(
            "95", unit_of_measurement="%", friendly_name="Maksymalny SOC"
        ),
        "sensor.synthetic_house_runtime": _state(
            "48", unit_of_measurement="min", friendly_name="Czas pracy domu"
        ),
        "sensor.synthetic_very_long_entity_identifier_for_house_load_measurement_main_board": _state(
            "1850",
            unit_of_measurement="W",
            device_class="power",
            state_class="measurement",
            friendly_name="Bardzo długa nazwa encji chwilowego obciążenia domu główna tablica rozdzielcza",
        ),
    }


def _long_history_scenario() -> dict:
    states = _base_states()
    events = []
    for index in range(25):
        month = 12 - (index // 2)
        day = 28 - (index % 3) * 5
        duration = 45296 if index == 3 else 120 + index * 37
        start = f"2025-{month:02d}-{day:02d}T{8 + (index % 9):02d}:15:00+01:00"
        end = f"2025-{month:02d}-{day:02d}T{8 + (index % 9):02d}:{15 + (duration % 40):02d}:{duration % 60:02d}+01:00"
        events.append(_event(f"long-{index:02d}", start, duration, end))
    states["sensor.power_outages_history"] = _state(
        "25", total_events=25, events=events, last_events=events, ongoing=False
    )
    return {"states": states, "config": {"history_limit": 25}}


def _empty_history_scenario() -> dict:
    states = _base_states()
    for entity in (
        "sensor.power_outages_last_start",
        "sensor.power_outages_last_end",
        "sensor.power_outages_last_duration",
        "sensor.power_outages_average_duration",
    ):
        states[entity] = _state("unknown")
    for entity in (
        "sensor.power_outages_count_today",
        "sensor.power_outages_count_month",
        "sensor.power_outages_count_year",
        "sensor.power_outages_count_total",
        "sensor.power_outages_time_today",
        "sensor.power_outages_time_month",
        "sensor.power_outages_time_year",
        "sensor.power_outages_time_total",
    ):
        states[entity] = _state("0")
    states["sensor.power_outages_history"] = _state(
        "0", total_events=0, events=[], last_events=[], ongoing=False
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
            "unavailable", error="Archive store unavailable", warnings=["Synthetic archive warning"]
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


def _calculated_config(**overrides) -> dict:
    runtime = {
        "capacity_source": "manual",
        "capacity_value": 16,
        "capacity_unit": "kWh",
        "soc_entity": "sensor.synthetic_battery_soc",
        "load_entity": "sensor.synthetic_house_load",
        "min_soc_source": "manual",
        "min_soc": 10,
        "max_soc_source": "manual",
        "max_soc": 100,
    }
    runtime.update(overrides)
    return {"grid_entity": "binary_sensor.synthetic_grid", "runtime": runtime}


def _backend_result(status: str = "ok", value=20160, **overrides) -> dict:
    result = {
        "schema_version": 3,
        "mode": "calculated",
        "enabled": True,
        "status": status,
        "value": value,
        "source": "estimate",
        "estimate": True,
        "valid_until": None,
        "capacity_kwh": 16,
        "capacity_source": "manual",
        "capacity_details": {
            "source": "manual",
            "raw_value": 16,
            "unit": "kWh",
            "capacity_kwh": 16,
        },
        "available_energy_kwh": 11.2,
        "soc_percent": 80,
        "min_soc_percent": 10,
        "max_soc_percent": 100,
        "effective_soc_percent": 80,
        "available_soc_percent": 70,
        "load_power_w": 2000,
        "load_power_kw": 2,
        "sources": {
            "load": {
                "source": "entity",
                "label_key": "entity",
                "entity_id": "sensor.synthetic_house_load",
                "value": 2000,
                "unit": "W",
            },
            "soc": {
                "source": "entity",
                "label_key": "entity",
                "entity_id": "sensor.synthetic_battery_soc",
                "value": 80,
                "unit": "%",
            },
            "capacity": {
                "source": "manual",
                "label_key": "manual",
                "value": 16,
                "unit": "kWh",
                "capacity_kwh": 16,
            },
            "min_soc": {"source": "manual", "label_key": "manual", "value": 10, "unit": "%"},
            "max_soc": {"source": "manual", "label_key": "manual", "value": 100, "unit": "%"},
        },
    }
    result.update(overrides)
    return result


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
    states["sensor.synthetic_battery_soc"] = _state(
        "45",
        unit_of_measurement="%",
        device_class="battery",
        state_class="measurement",
        friendly_name="SOC baterii",
    )
    return {
        "states": states,
        "config": _calculated_config(),
        "runtime": {
            "result": _backend_result(
                value=10080,
                available_energy_kwh=5.6,
                soc_percent=45,
                effective_soc_percent=45,
                available_soc_percent=35,
            )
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


def _runtime_ok_scenario() -> dict:
    return {
        "states": _base_states(),
        "config": _calculated_config(),
        "runtime": {"result": _backend_result()},
    }


def _runtime_low_soc_scenario() -> dict:
    result = _backend_result(
        value=1440,
        available_energy_kwh=0.4,
        soc_percent=15,
        effective_soc_percent=15,
        available_soc_percent=5,
    )
    result["sources"]["soc"]["value"] = 15
    return {"states": _base_states(), "config": _calculated_config(), "runtime": {"result": result}}


def _runtime_no_load_scenario() -> dict:
    result = _backend_result(status="no_load", value=None, load_power_w=0, load_power_kw=0)
    result["sources"]["load"].update({"value": 0, "unit": "W"})
    return {"states": _base_states(), "config": _calculated_config(), "runtime": {"result": result}}


def _runtime_not_configured_scenario() -> dict:
    result = _backend_result(
        status="not_configured", value=None, capacity_kwh=None, available_energy_kwh=None
    )
    result["sources"]["capacity"] = {"source": "manual", "status": "not_configured"}
    return {
        "states": _base_states(),
        "config": _calculated_config(capacity_value=None),
        "runtime": {"result": result},
    }


def _runtime_unavailable_scenario() -> dict:
    result = _backend_result(
        status="unavailable", value=None, soc_percent=None, available_energy_kwh=None
    )
    result["sources"]["soc"] = {
        "source": "entity",
        "label_key": "entity",
        "entity_id": "sensor.synthetic_battery_soc",
        "status": "unavailable",
    }
    return {"states": _base_states(), "config": _calculated_config(), "runtime": {"result": result}}


def _runtime_disabled_scenario() -> dict:
    return {"states": _base_states(), "config": {"runtime": {"disabled": True}}}


def _layout_hidden_scenario() -> dict:
    scenario = _runtime_ok_scenario()
    scenario["config"] = dict(
        scenario["config"],
        layout={
            "order": [
                "power_source",
                "outage_status",
                "battery_runtime",
                "history",
                "availability",
                "statistics",
            ],
            "hidden": ["outage_status"],
        },
    )
    return scenario


def _layout_custom_scenario() -> dict:
    scenario = _runtime_ok_scenario()
    scenario["config"] = dict(
        scenario["config"],
        layout={
            "order": [
                "history",
                "power_source",
                "outage_status",
                "battery_runtime",
                "availability",
                "statistics",
            ],
            "hidden": [],
        },
    )
    return scenario


def _scenarios() -> dict:
    return {
        "healthy": {"states": _base_states()},
        "restored": {"states": _base_states()},
        "long_history": _long_history_scenario(),
        "empty_history": _empty_history_scenario(),
        "unavailable": _unavailable_scenario(),
        "active_outage": _active_outage_scenario(),
        "degraded": _degraded_scenario(),
        "runtime_ok": _runtime_ok_scenario(),
        "runtime_low_soc": _runtime_low_soc_scenario(),
        "runtime_no_load": _runtime_no_load_scenario(),
        "runtime_not_configured": _runtime_not_configured_scenario(),
        "runtime_unavailable": _runtime_unavailable_scenario(),
        "runtime_disabled": _runtime_disabled_scenario(),
        "layout_hidden": _layout_hidden_scenario(),
        "layout_custom": _layout_custom_scenario(),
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


PAGE = """<!doctype html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
html, body { margin: 0; padding: 0; background-color: var(--primary-background-color, #111); color: var(--primary-text-color, #111); font-family: var(--ha-font-family-body, var(--halcyon-font, sans-serif)); }
body { padding: 20px; box-sizing: border-box; }
#stage { width: 820px; max-width: 100%; margin: 0 auto; }
#editor-stage { display: none; width: 760px; max-width: 100%; margin: 0 auto; }
</style>
</head>
<body>
<div id="stage"><power-outages-card id="card"></power-outages-card></div>
<div id="editor-stage"></div>
<script>window.__PO_PROFILES__ = __PROFILES__; window.__PO_SCENARIOS__ = __SCENARIOS__; window.__PO_BASE_CONFIG__ = __CONFIG__; window.__PO_EDITOR_CONFIG__ = __EDITOR_CONFIG__; window.__PO_RUN_OPTIONS__ = __RUN_OPTIONS__;</script>
<script src="./card.js"></script>
<script>__METRICS__</script>
</body>
</html>
"""


METRICS_JS = r"""
(function () {
  "use strict";
  const profiles = window.__PO_PROFILES__;
  const scenarios = window.__PO_SCENARIOS__;
  const baseConfig = window.__PO_BASE_CONFIG__;
  const editorBaseConfig = window.__PO_EDITOR_CONFIG__;
  const coreWidths = [1280, 820, 520, 380];
  const keyProfiles = ["halcyon-modern-dark", "halcyon-modern-light", "ha-default-dark", "ha-default-light"];
  const responsiveWidths = [1440, 1024, 768, 430, 390, 360];
  const stage = document.getElementById("stage");
  const editorStage = document.getElementById("editor-stage");
  const card = document.getElementById("card");
  const applied = [];
  const errors = [];
  window.addEventListener("error", (e) => errors.push(String(e.message || e.error || "error")));
  window.addEventListener("unhandledrejection", (e) => errors.push(String(e.reason || "rejection")));
  const intervalStats = { created: 0, cleared: 0, active: new Set() };
  const nativeSetInterval = window.setInterval.bind(window);
  const nativeClearInterval = window.clearInterval.bind(window);
  window.setInterval = function (...args) {
    const id = nativeSetInterval(...args);
    intervalStats.created += 1;
    intervalStats.active.add(id);
    return id;
  };
  window.clearInterval = function (id) {
    if (intervalStats.active.delete(id)) intervalStats.cleared += 1;
    return nativeClearInterval(id);
  };
  window.__PO_WS_CALLS__ = 0;
  window.__PO_LAST_CONFIG__ = null;
  stage.addEventListener("config-changed", (event) => {
    const cfg = event.detail && event.detail.config;
    if (!cfg || typeof cfg !== "object") return;
    window.__PO_LAST_CONFIG__ = clone(cfg);
    try {
      window.localStorage.setItem("__po_test_saved_config__", JSON.stringify(cfg));
    } catch (error) {
      window.__PO_SAVED_CONFIG_ERROR__ = String(error && error.message || error);
    }
  });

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
          this.shadowRoot.innerHTML = '<style>:host{display:block;width:100%;min-width:0}label{display:flex;flex-direction:column;gap:4px;min-width:0;color:var(--secondary-text-color,var(--primary-text-color));font-size:12px;line-height:1.35}span{overflow-wrap:anywhere}input{width:100%;min-width:0;min-height:40px;box-sizing:border-box;padding:8px 10px;border-radius:var(--ha-border-radius-md,12px);border:1px solid var(--ha-color-border-neutral-quiet,var(--divider-color,#c7c7c7));background:var(--ha-color-form-background,var(--input-fill-color,var(--card-background-color,#fff)));color:var(--primary-text-color,#111);font:inherit;font-size:14px}input:focus-visible{outline:2px solid var(--primary-color,var(--accent-color,#1a73e8));outline-offset:2px}</style><label><span class="mock-picker-label"></span><input type="search" list="mock-picker-list" autocomplete="off"><datalist id="mock-picker-list"></datalist></label>';
          const input = this.shadowRoot.querySelector("input");
          input.addEventListener("change", () => {
            this._value = input.value || "";
            this.dispatchEvent(new CustomEvent("value-changed", { detail: { value: this._value }, bubbles: true, composed: true }));
          });
        }
        this.shadowRoot.querySelector(".mock-picker-label").textContent = this._label;
        this.shadowRoot.querySelector("datalist").innerHTML = ids.map((id) => `<option value="${escapeAttribute(id)}"></option>`).join("");
        this.shadowRoot.querySelector("input").value = this._value;
      }
    }
    customElements.define("ha-entity-picker", MockEntityPicker);
  }

  function escapeAttribute(value) {
    return String(value).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");
  }
  function frames() { return new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))); }
  function flush() { return new Promise((resolve) => setTimeout(resolve, 0)); }
  function clone(value) { return JSON.parse(JSON.stringify(value)); }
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
  function textOf(el) { return el ? (el.textContent || "").replace(/\s+/g, " ").trim() : ""; }
  function snippet(el) { return textOf(el).slice(0, 80); }
  function rectOf(el) {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
  }
  function styleOf(el, props) {
    if (!el) return null;
    const cs = getComputedStyle(el);
    const out = {};
    for (const prop of props) out[prop] = cs[prop];
    return out;
  }
  function allElements(root) {
    return [...root.querySelectorAll("*")].filter((el) => !["STYLE", "SCRIPT"].includes(el.tagName));
  }
  function gridColumns(container, childSelector) {
    if (!container) return { count: 0, columns: 0, tops: [], lefts: [] };
    const children = [...container.querySelectorAll(childSelector)];
    const rects = children.map((child) => child.getBoundingClientRect()).filter((r) => r.width > 0 && r.height > 0);
    const tops = rects.map((r) => Math.round(r.top * 10) / 10);
    const lefts = rects.map((r) => Math.round(r.left * 10) / 10);
    const firstTop = tops.length ? tops[0] : null;
    const columns = tops.filter((top) => Math.abs(top - firstTop) <= 1.5).length;
    return { count: children.length, columns, tops, lefts };
  }
  function boxOf(el) {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height, centerX: r.left + r.width / 2, centerY: r.top + r.height / 2 };
  }
  function runtimeSnapshot(root) {
    const tile = root.querySelector('[data-role="battery-runtime"]');
    const main = tile ? tile.querySelector(".po-runtime-main") : null;
    const clock = tile ? tile.querySelector(".po-runtime-clock") : null;
    const empty = tile ? tile.querySelector(".po-runtime-empty") : null;
    const separator = tile ? tile.querySelector(".po-runtime-separator") : null;
    const lines = tile ? [...tile.querySelectorAll(".po-runtime-separator-line")] : [];
    const toggle = tile ? tile.querySelector(".po-runtime-toggle") : null;
    const disc = toggle ? toggle.querySelector(".po-runtime-toggle-disc") : null;
    const icon = toggle ? toggle.querySelector(".po-runtime-toggle-icon") : null;
    const detailsEl = tile ? tile.querySelector(".po-runtime-details") : null;
    const detailEls = tile ? [...tile.querySelectorAll(".po-runtime-detail")] : [];
    const detailVisible = Boolean(detailsEl && !detailsEl.hidden && getComputedStyle(detailsEl).display !== "none");
    const detailMetrics = detailEls.map((item) => ({
      key: item.getAttribute("data-runtime-metric"),
      label: textOf(item.querySelector("dt")),
      value: textOf(item.querySelector("dd")),
      rect: boxOf(item),
      dtRect: boxOf(item.querySelector("dt")),
      ddRect: boxOf(item.querySelector("dd")),
      style: styleOf(item, ["padding", "gap"]),
    }));
    const visibleDetailRects = detailVisible ? detailMetrics.map((item) => item.rect).filter((r) => r && r.width > 0 && r.height > 0) : [];
    const columnKeys = [...new Set(visibleDetailRects.map((r) => Math.round(r.left * 10)))];
    const rowKeys = [...new Set(visibleDetailRects.map((r) => Math.round(r.top * 10)))];
    const toggleStyle = toggle ? getComputedStyle(toggle) : null;
    const discStyle = disc ? getComputedStyle(disc) : null;
    const iconStyle = icon ? getComputedStyle(icon) : null;
    const lineStyle = lines[0] ? getComputedStyle(lines[0]) : null;
    const clockStyle = clock ? getComputedStyle(clock) : null;
    const mainStyle = main ? getComputedStyle(main) : null;
    const separatorRect = boxOf(separator);
    const toggleRect = boxOf(toggle);
    const mainRect = boxOf(main);
    return {
      count: root.querySelectorAll('[data-role="battery-runtime"]').length,
      present: Boolean(tile),
      active: tile ? tile.getAttribute("data-active") : null,
      state: tile ? tile.getAttribute("data-state") : "",
      source: tile ? tile.getAttribute("data-source") : "",
      mode: tile ? tile.getAttribute("data-mode") : "",
      estimate: tile ? tile.getAttribute("data-estimate") : "",
      capacitySource: tile ? tile.getAttribute("data-capacity-source") : "",
      socSource: tile ? tile.getAttribute("data-soc-source") : "",
      gridSource: tile ? tile.getAttribute("data-grid-source") : "",
      text: textOf(tile),
      clock: clock ? textOf(clock) : "",
      clockFontSize: clock ? parseFloat(getComputedStyle(clock.querySelector(".po-clock-digits") || clock).fontSize) : null,
      clockRect: boxOf(clock),
      clockMarginTop: clockStyle ? parseFloat(clockStyle.marginTop) : null,
      clockMarginBottom: clockStyle ? parseFloat(clockStyle.marginBottom) : null,
      tag: "",
      title: tile ? tile.getAttribute("title") || "" : "",
      label: tile ? textOf(tile.querySelector(".po-tile-name")) : "",
      tileRect: boxOf(tile),
      tileStyle: styleOf(tile, ["paddingTop", "paddingRight", "paddingBottom", "paddingLeft", "gap", "minHeight"]),
      mainPresent: Boolean(main),
      mainRect,
      mainStyle: styleOf(main, ["minHeight", "alignItems", "justifyContent", "paddingTop", "paddingRight", "paddingBottom", "paddingLeft"]),
      emptyPresent: Boolean(empty),
      separatorPresent: Boolean(separator),
      separatorVisible: Boolean(separator && getComputedStyle(separator).display !== "none" && separator.getBoundingClientRect().height > 0),
      separatorRect,
      separatorLines: lines.map((line) => ({ rect: boxOf(line), tag: line.tagName.toLowerCase(), ariaHidden: line.getAttribute("aria-hidden"), background: getComputedStyle(line).backgroundColor })),
      separatorButtonCount: separator ? separator.querySelectorAll("button").length : 0,
      separatorLineColor: lineStyle ? lineStyle.backgroundColor : "",
      separatorGap: separator ? parseFloat(getComputedStyle(separator).columnGap || getComputedStyle(separator).gap) : null,
      togglePresent: Boolean(toggle),
      toggle: {
        tagName: toggle ? toggle.tagName.toLowerCase() : "",
        type: toggle ? toggle.getAttribute("type") || "" : "",
        expanded: toggle ? toggle.getAttribute("aria-expanded") : null,
        controls: toggle ? toggle.getAttribute("aria-controls") || "" : "",
        label: toggle ? toggle.getAttribute("aria-label") || "" : "",
        rect: toggleRect,
        focused: root.activeElement === toggle,
        focusVisible: toggle ? toggle.matches(":focus-visible") : false,
        outlineStyle: toggleStyle ? toggleStyle.outlineStyle : "",
        outlineWidth: toggleStyle ? toggleStyle.outlineWidth : "",
        outlineColor: toggleStyle ? toggleStyle.outlineColor : "",
        outlineOffset: toggleStyle ? toggleStyle.outlineOffset : "",
        background: toggleStyle ? toggleStyle.backgroundColor : "",
        cursor: toggleStyle ? toggleStyle.cursor : "",
        discRect: boxOf(disc),
        discBackground: discStyle ? discStyle.backgroundColor : "",
        discColor: discStyle ? discStyle.color : "",
        iconRect: boxOf(icon),
        iconName: icon && icon.querySelector("svg") ? icon.querySelector("svg").getAttribute("data-icon") || "" : "",
        iconTransform: iconStyle ? iconStyle.transform : "",
        iconTransitionProperty: iconStyle ? iconStyle.transitionProperty : "",
        iconTransitionDuration: iconStyle ? iconStyle.transitionDuration : "",
        iconTransitionTimingFunction: iconStyle ? iconStyle.transitionTimingFunction : "",
      },
      detailsPresent: Boolean(detailsEl),
      detailsId: detailsEl ? detailsEl.id : "",
      detailsHidden: detailsEl ? Boolean(detailsEl.hidden) : null,
      detailsDisplay: detailsEl ? getComputedStyle(detailsEl).display : "",
      detailsVisible: detailVisible,
      detailsRect: boxOf(detailsEl),
      detailsRectRaw: rectOf(detailsEl),
      columns: detailVisible ? columnKeys.length : 0,
      rows: detailVisible ? rowKeys.length : 0,
      details: detailMetrics,
      detailsLayout: detailMetrics.map((item) => ({ key: item.key, left: Math.round(item.rect.left * 10) / 10, top: Math.round(item.rect.top * 10) / 10, right: Math.round(item.rect.right * 10) / 10, bottom: Math.round(item.rect.bottom * 10) / 10, width: item.rect.width, height: item.rect.height })),
      style: styleOf(tile, ["backgroundColor", "backgroundImage", "boxShadow", "color"]),
      mainStyleRaw: mainStyle ? { minHeight: mainStyle.minHeight } : null,
    };
  }
  function panelCellSnapshot(el, captionSelector, readingSelector) {
    const cs = getComputedStyle(el);
    const readingEl = el.querySelector(readingSelector);
    const captionEl = el.querySelector(captionSelector);
    const headEl = el.querySelector(".po-tile-head");
    const headIcon = el.querySelector(".po-tile-head .po-icon-well");
    const headIconSvg = headIcon ? headIcon.querySelector("svg") : null;
    const headName = el.querySelector(".po-tile-name");
    const headNameStyle = headName ? getComputedStyle(headName) : null;
    const headIconStyle = headIcon ? getComputedStyle(headIcon) : null;
    return {
      rect: boxOf(el),
      headRect: boxOf(headEl),
      headStyle: styleOf(headEl, ["display", "alignItems", "gap", "minHeight", "alignSelf", "color", "fontFamily", "fontSize", "fontWeight", "lineHeight", "letterSpacing", "textTransform"]),
      headLabelRect: boxOf(headName),
      headLabelText: textOf(headName),
      headLabelStyle: headNameStyle ? { fontFamily: headNameStyle.fontFamily, fontSize: parseFloat(headNameStyle.fontSize), fontWeight: headNameStyle.fontWeight, color: headNameStyle.color, lineHeight: headNameStyle.lineHeight, letterSpacing: headNameStyle.letterSpacing, textTransform: headNameStyle.textTransform } : null,
      headIcon: headIcon ? {
        present: true,
        classes: headIcon.className,
        isIconWell: headIcon.classList.contains("po-icon-well"),
        rect: boxOf(headIcon),
        svgRect: boxOf(headIconSvg),
        iconName: headIconSvg ? headIconSvg.getAttribute("data-icon") || "" : "",
        style: styleOf(headIcon, ["display", "width", "height", "borderRadius", "backgroundColor", "color", "boxShadow"]),
      } : { present: false },
      headIconStyle: headIconStyle ? { color: headIconStyle.color } : null,
      readingRect: boxOf(readingEl),
      captionRect: boxOf(captionEl),
      captionText: textOf(captionEl),
      paddingTop: parseFloat(cs.paddingTop),
      paddingRight: parseFloat(cs.paddingRight),
      paddingBottom: parseFloat(cs.paddingBottom),
      paddingLeft: parseFloat(cs.paddingLeft),
      rowGap: parseFloat(cs.rowGap || cssGap(cs)),
      backgroundColor: cs.backgroundColor,
      backgroundImage: cs.backgroundImage,
      boxShadow: cs.boxShadow,
      borderRadius: cs.borderRadius,
      borderLeftWidth: cs.borderLeftWidth,
      borderLeftColor: cs.borderLeftColor,
      borderTopWidth: cs.borderTopWidth,
      borderRightWidth: cs.borderRightWidth,
      borderBottomWidth: cs.borderBottomWidth,
      gridTemplateRows: cs.gridTemplateRows,
      captionStyle: captionEl ? { fontSize: parseFloat(getComputedStyle(captionEl).fontSize), fontWeight: getComputedStyle(captionEl).fontWeight, lineHeight: getComputedStyle(captionEl).lineHeight, color: getComputedStyle(captionEl).color, whiteSpace: getComputedStyle(captionEl).whiteSpace, overflowWrap: getComputedStyle(captionEl).overflowWrap } : null,
    };
  }
  function cssGap(cs) { return cs.rowGap || cs.gap || "0px"; }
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

  function cardHass(scenario) {
    const hass = {
      states: clone(scenario.states),
      language: "pl",
      locale: { language: "pl" },
      config: { time_zone: "Europe/Warsaw" },
    };
    if (scenario.runtime) {
      hass.callWS = () => {
        window.__PO_WS_CALLS__ += 1;
        if (scenario.runtime.error) return Promise.reject(new Error(scenario.runtime.error));
        return Promise.resolve(clone(scenario.runtime.result));
      };
    }
    return hass;
  }
  function clearHarnessStyles() {
    if (!card.shadowRoot || typeof card.shadowRoot.querySelectorAll !== "function") return;
    for (const node of card.shadowRoot.querySelectorAll("style[data-po-test-isolate], style[data-po-test-stabilize]")) node.remove();
  }
  function stabilizeCardTransitions() {
    if (!card.shadowRoot || card.shadowRoot.querySelector("style[data-po-test-stabilize]")) return;
    const style = document.createElement("style");
    style.setAttribute("data-po-test-stabilize", "");
    style.textContent = ".po-tile, .po-stat, .po-event, .po-input, .po-select, .po-textarea, .po-btn, .po-ring, .po-ring-arc, .po-ring-track, .po-availability-value, .po-availability-caption, .po-history-toggle, .po-panel, .po-terminal, .po-dialog, .po-dialog-close { transition: none !important; animation: none !important; }";
    card.shadowRoot.appendChild(style);
  }
  async function renderCardScenario(profileName, scenarioName, width) {
    if (typeof card._closeAverageDialog === "function") card._closeAverageDialog();
    applyProfile(profileName);
    editorStage.style.display = "none";
    editorStage.innerHTML = "";
    stage.style.display = "block";
    stage.style.width = `${width}px`;
    const scenario = scenarios[scenarioName];
    const config = Object.assign({}, baseConfig, scenario.config || {});
    clearHarnessStyles();
    card._clearRuntimeTimers();
    card._runtimeDetailsExpanded = true;
    card._historyExpanded = true;
    card.setConfig(config);
    card.hass = cardHass(scenario);
    const runtime = config.runtime;
    if (runtime && runtime.disabled !== true && runtime.legacy_sensor !== true && runtime.mode !== "sensor") {
      card._clearRuntimeTimers();
      card._runtimeRequestSeq += 1;
      card._requestRuntime(card._runtimeRequestSeq);
      await Promise.resolve();
      await Promise.resolve();
    }
    stabilizeCardTransitions();
    await frames();
  }

  function headerMetrics(root) {
    const haCard = root.querySelector("ha-card.po-card");
    const cardRect = haCard.getBoundingClientRect();
    const cardStyle = getComputedStyle(haCard);
    const shell = root.querySelector(".po-shell");
    const head = root.querySelector(".po-head");
    const title = root.querySelector(".po-title");
    const topRow = root.querySelector(".po-top-row");
    const pill = root.querySelector('[data-role="grid-pill"]');
    const hero = root.querySelector(".po-layout");
    const shellStyle = shell ? getComputedStyle(shell) : null;
    const headStyle = head ? getComputedStyle(head) : null;
    const topStyle = topRow ? getComputedStyle(topRow) : null;
    const pillStyle = pill ? getComputedStyle(pill) : null;
    const dot = pill ? pill.querySelector(".po-pill-dot") : null;
    const dotStyle = dot ? getComputedStyle(dot) : null;
    const headR = rectOf(head), titleR = rectOf(title), topR = rectOf(topRow), pillR = rectOf(pill), heroR = rectOf(hero), dotR = rectOf(dot);
    return {
      cardLeft: cardRect.left,
      cardTop: cardRect.top,
      cardWidth: cardRect.width,
      cardStyle: styleOf(haCard, ["backgroundColor", "borderTopColor", "borderTopLeftRadius", "fontFamily", "color", "boxShadow"]),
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
      titleLeft: titleR ? titleR.left : null,
      titleRight: titleR ? titleR.right : null,
      titleTop: titleR ? titleR.top : null,
      titleBottom: titleR ? titleR.bottom : null,
      titleHeight: titleR ? titleR.height : null,
      titleStyle: styleOf(title, ["fontFamily", "fontSize", "fontWeight", "color", "letterSpacing"]),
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
      pillStyle: styleOf(pill, ["backgroundColor", "color", "borderTopLeftRadius", "backgroundImage", "boxShadow"]),
      dotBg: dotStyle ? dotStyle.backgroundColor : "",
      dotWidth: dotR ? dotR.width : 0,
      dotHeight: dotR ? dotR.height : 0,
      heroLeft: heroR ? heroR.left : null,
      heroTop: heroR ? heroR.top : null,
      gapTitleBottomToPillTop: titleR && pillR ? pillR.top - titleR.bottom : null,
      gapHeadBottomToTopRowTop: headR && topR ? topR.top - headR.bottom : null,
      gapTopRowBottomToHeroTop: topR && heroR ? heroR.top - topR.bottom : null,
    };
  }

  function disclosureSnapshot(root) {
    const toggle = root.querySelector(".po-history-toggle");
    const panel = root.querySelector(".po-panel");
    const body = root.querySelector("#po-history-body");
    const chevron = root.querySelector(".po-history-chevron");
    const chevronSvg = chevron ? chevron.querySelector("svg") : null;
    const iconWell = toggle ? toggle.querySelector(".po-icon-well") : null;
    const iconSvg = iconWell ? iconWell.querySelector("svg") : null;
    const iconWellStyle = iconWell ? getComputedStyle(iconWell) : null;
    const iconSvgStyle = iconSvg ? getComputedStyle(iconSvg) : null;
    const title = root.querySelector(".po-history .po-tile-name");
    const toggleStyle = toggle ? getComputedStyle(toggle) : null;
    const titleStyle = title ? getComputedStyle(title) : null;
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
      rows: body ? body.querySelectorAll(".po-event").length : 0,
      rowIds: body ? [...body.querySelectorAll(".po-event")].map((row) => row.getAttribute("data-event-id") || "") : [],
      empty: Boolean(body && body.querySelector(".po-empty")),
      title: textOf(title),
      titleId: title ? title.id : "",
      iconName: iconSvg ? iconSvg.getAttribute("data-icon") || "" : "",
      iconWell: {
        present: Boolean(iconWell),
        classes: iconWell ? iconWell.className : "",
        isIconWell: Boolean(iconWell && iconWell.classList.contains("po-icon-well")),
        rect: boxOf(iconWell),
        svgRect: boxOf(iconSvg),
        style: styleOf(iconWell, ["display", "width", "height", "borderRadius", "backgroundColor", "color", "boxShadow", "overflow", "alignItems", "justifyContent"]),
        svgColor: iconSvgStyle ? iconSvgStyle.color : "",
      },
      chevronName: chevronSvg ? chevronSvg.getAttribute("data-icon") || "" : "",
      chevronTransform: chevronStyle ? chevronStyle.transform : "",
      chevronTransitionProperty: chevronStyle ? chevronStyle.transitionProperty : "",
      chevronTransitionDuration: chevronStyle ? chevronStyle.transitionDuration : "",
      chevronTransitionTimingFunction: chevronStyle ? chevronStyle.transitionTimingFunction : "",
      chevronColor: chevronStyle ? chevronStyle.color : "",
      chevronBackground: chevronStyle ? chevronStyle.backgroundColor : "",
      toggleBackground: toggleStyle ? toggleStyle.backgroundColor : "",
      toggleColor: toggleStyle ? toggleStyle.color : "",
      toggleHeight: toggle ? toggle.getBoundingClientRect().height : null,
      toggleClasses: toggle ? toggle.className : "",
      toggleStyle: toggleStyle ? styleOf(toggle, ["display", "alignItems", "gap", "paddingTop", "paddingRight", "paddingBottom", "paddingLeft", "color", "fontFamily", "fontSize", "fontWeight", "lineHeight", "letterSpacing", "textTransform", "borderRadius"]) : {},
      titleStyle: titleStyle ? styleOf(title, ["fontFamily", "fontSize", "fontWeight", "lineHeight", "letterSpacing", "color", "textTransform"]) : {},
      titleClasses: title ? title.className : "",
      iconWellClasses: iconWell ? iconWell.className : "",
      chevronPresent: Boolean(chevron),
      chevronRect: chevron ? boxOf(chevron) : null,
      chevronSvgRect: chevronSvg ? boxOf(chevronSvg) : null,
      toggleOutlineStyle: toggleStyle ? toggleStyle.outlineStyle : "",
      toggleOutlineWidth: toggleStyle ? toggleStyle.outlineWidth : "",
      toggleOutlineColor: toggleStyle ? toggleStyle.outlineColor : "",
      toggleOutlineOffset: toggleStyle ? toggleStyle.outlineOffset : "",
      toggleFocused: root.activeElement === toggle,
      focusVisible: toggle ? toggle.matches(":focus-visible") : false,
    };
  }

  function contrastAudit(root) {
    const selectors = [
      ".po-title", ".po-pill-text", ".po-tile-name", ".po-tile-value", ".po-runtime-message",
      ".po-runtime-detail dt", ".po-runtime-detail dd", ".po-clock-digits", ".po-clock-label", ".po-history-toggle .po-tile-name", ".po-event-key",
      ".po-event-value", ".po-badge", ".po-event-duration .po-clock-digits", ".po-event-duration .po-clock-label",
      ".po-empty", ".po-more", ".po-availability-value", ".po-availability-number", ".po-availability-unit", ".po-availability-caption", ".po-stat-date", ".po-stat-time", ".po-stat-time-sep", ".po-stat-total-time",
      ".po-stat-average-latest", ".po-stat-number", ".po-stat-unit", ".po-stat-sub", ".po-stat-empty", ".po-notes li", ".po-empty-title", ".po-empty-hint",
    ].join(",");
    const nodes = new Set([...root.querySelectorAll(selectors)]);
    const low = [];
    let checked = 0;
    for (const el of nodes) {
      const text = textOf(el);
      if (!text) continue;
      const rect = el.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) continue;
      const cs = getComputedStyle(el);
      if (cs.display === "none" || cs.visibility === "hidden") continue;
      const ratio = textContrast(el);
      if (ratio === null) continue;
      checked += 1;
      const size = parseFloat(cs.fontSize) || 14;
      const weight = parseInt(cs.fontWeight, 10) || 400;
      const large = size >= 24 || (size >= 18.66 && weight >= 700);
      const threshold = large ? 3 : 4.5;
      if (ratio + 0.02 < threshold && low.length < 40) {
        low.push({ cls: String(el.className || el.tagName), text: snippet(el), ratio: Number(ratio.toFixed(2)), threshold, size, weight, color: cs.color, bg: effectiveBg(el).map((v) => Math.round(v)).join(",") });
      }
    }
    return { checked, low };
  }

  function editorContrastAudit(root) {
    const selectors = ".po-editor-title, .po-editor-section-title, .po-runtime-group-title, .po-field-label, .po-field-help, .po-input, .po-select, .po-textarea, .po-editor-preview-label, .po-editor-preview-value, .po-editor-preview-note, .po-insight-title, .po-source-label, .po-source-entity, .po-source-origin, .po-source-value, .po-btn, .po-field--check, .po-threshold-summary";
    const low = [];
    let checked = 0;
    for (const el of root.querySelectorAll(selectors)) {
      const text = el.matches("input, select, textarea") ? (el.value || el.getAttribute("placeholder") || textOf(el)) : textOf(el);
      if (!text) continue;
      const rect = el.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) continue;
      const cs = getComputedStyle(el);
      if (cs.display === "none" || cs.visibility === "hidden") continue;
      const ratio = textContrast(el);
      if (ratio === null) continue;
      checked += 1;
      const size = parseFloat(cs.fontSize) || 14;
      const weight = parseInt(cs.fontWeight, 10) || 400;
      const large = size >= 24 || (size >= 18.66 && weight >= 700);
      const threshold = el.classList.contains("po-field-help") || el.classList.contains("po-source-entity") || el.classList.contains("po-source-origin") ? 3.0 : (large ? 3 : 4.5);
      if (ratio + 0.02 < threshold && low.length < 30) {
        low.push({ cls: String(el.className || el.tagName), text: snippet(el), ratio: Number(ratio.toFixed(2)), threshold, color: cs.color, bg: effectiveBg(el).map((v) => Math.round(v)).join(",") });
      }
    }
    return { checked, low };
  }

  function availabilitySnapshot(root) {
    const section = root.querySelector('[data-role="availability"]');
    const panel = root.querySelector(".po-availability");
    const head = root.querySelector(".po-availability-head");
    const headIcon = head ? head.querySelector(".po-icon-well") : null;
    const headIconSvg = headIcon ? headIcon.querySelector("svg") : null;
    const titleEl = root.querySelector("#po-availability-title");
    const body = root.querySelector(".po-availability-body");
    const inner = root.querySelector(".po-availability-inner");
    const divider = root.querySelector(".po-availability-divider");
    const chart = root.querySelector(".po-availability-chart");
    const svg = root.querySelector(".po-availability-rings");
    const legend = root.querySelector(".po-availability-legend");
    const itemEls = [...root.querySelectorAll(".po-availability-item")];
    const ringEls = [...root.querySelectorAll(".po-ring")];
    const rings = ringEls.map((g) => {
      const track = g.querySelector(".po-ring-track");
      const arc = g.querySelector(".po-ring-arc");
      const trackStyle = track ? getComputedStyle(track) : null;
      const arcStyle = arc ? getComputedStyle(arc) : null;
      const ringStyle = getComputedStyle(g);
      return {
        period: g.getAttribute("data-period") || "",
        state: g.getAttribute("data-state") || "",
        percentAttr: g.getAttribute("data-percent"),
        trackRect: boxOf(track),
        arcRect: boxOf(arc),
        radius: track ? parseFloat(track.getAttribute("r")) : null,
        cx: track ? parseFloat(track.getAttribute("cx")) : null,
        cy: track ? parseFloat(track.getAttribute("cy")) : null,
        trackStroke: trackStyle ? trackStyle.stroke : "",
        trackWidth: trackStyle ? trackStyle.strokeWidth : "",
        arcStroke: arcStyle ? arcStyle.stroke : "",
        arcWidth: arcStyle ? arcStyle.strokeWidth : "",
        arcLinecap: arcStyle ? arcStyle.strokeLinecap : "",
        arcFilter: arcStyle ? arcStyle.filter : "",
        arcDashOffset: arc ? arc.getAttribute("stroke-dashoffset") : null,
        arcDashArray: arc ? arc.getAttribute("stroke-dasharray") : null,
        arcClass: arc ? arc.className.baseVal || arc.className || "" : "",
        arcPathLength: arc ? arc.getAttribute("pathLength") : null,
        arcTransform: arc ? arc.getAttribute("transform") : "",
        cursor: ringStyle.cursor,
        opacity: ringStyle.opacity,
        ringColorVar: ringStyle.getPropertyValue("--po-ring-color").trim(),
        ringHighlightVar: ringStyle.getPropertyValue("--po-ring-highlight").trim(),
        ringInkVar: ringStyle.getPropertyValue("--po-ring-ink").trim(),
        ringInkActiveVar: ringStyle.getPropertyValue("--po-ring-ink-active").trim(),
        hasArc: Boolean(arc),
      };
    });
    const items = itemEls.map((el) => {
      const valueEl = el.querySelector(".po-availability-value");
      const numberEl = el.querySelector(".po-availability-number");
      const unitEl = el.querySelector(".po-availability-unit");
      const captionEl = el.querySelector(".po-availability-caption");
      const cs = valueEl ? getComputedStyle(valueEl) : null;
      const captionCs = captionEl ? getComputedStyle(captionEl) : null;
      const unitCs = unitEl ? getComputedStyle(unitEl) : null;
      const numberCs = numberEl ? getComputedStyle(numberEl) : null;
      const itemCs = getComputedStyle(el);
      return {
        period: el.getAttribute("data-period") || "",
        state: el.getAttribute("data-state") || "",
        tone: el.getAttribute("data-tone") || "",
        role: el.getAttribute("role") || "",
        tabIndex: el.getAttribute("tabindex"),
        countAttr: el.getAttribute("data-count"),
        text: textOf(el),
        valueText: textOf(valueEl),
        numberText: textOf(numberEl),
        unitText: textOf(unitEl),
        captionText: textOf(captionEl),
        rect: boxOf(el),
        valueRect: boxOf(valueEl),
        numberRect: boxOf(numberEl),
        unitRect: boxOf(unitEl),
        captionRect: boxOf(captionEl),
        legacyLabelCountNodes: el.querySelectorAll(".po-availability-label, .po-availability-count").length,
        valueColor: cs ? cs.color : "",
        valueFontSize: cs ? parseFloat(cs.fontSize) : null,
        valueFontWeight: cs ? cs.fontWeight : "",
        valueFontFamily: cs ? cs.fontFamily : "",
        valueFontVariantNumeric: cs ? cs.fontVariantNumeric : "",
        valueWhiteSpace: cs ? cs.whiteSpace : "",
        numberColor: numberCs ? numberCs.color : "",
        unitColor: unitCs ? unitCs.color : "",
        unitFontSize: unitCs ? parseFloat(unitCs.fontSize) : null,
        captionColor: captionCs ? captionCs.color : "",
        captionFontSize: captionCs ? parseFloat(captionCs.fontSize) : null,
        captionFontWeight: captionCs ? captionCs.fontWeight : "",
        captionFontFamily: captionCs ? captionCs.fontFamily : "",
        captionLineHeight: captionCs ? captionCs.lineHeight : "",
        captionLetterSpacing: captionCs ? captionCs.letterSpacing : "",
        captionTextTransform: captionCs ? captionCs.textTransform : "",
        outlineStyle: itemCs.outlineStyle,
        outlineWidth: itemCs.outlineWidth,
        outlineColor: itemCs.outlineColor,
        outlineOffset: itemCs.outlineOffset,
        opacity: itemCs.opacity,
        ringColorVar: itemCs.getPropertyValue("--po-ring-color").trim(),
        ringHighlightVar: itemCs.getPropertyValue("--po-ring-highlight").trim(),
        ringInkVar: itemCs.getPropertyValue("--po-ring-ink").trim(),
        ringInkActiveVar: itemCs.getPropertyValue("--po-ring-ink-active").trim(),
        focused: root.activeElement === el,
        focusVisible: el.matches(":focus-visible"),
      };
    });
    const chartRect = boxOf(chart);
    const legendRect = boxOf(legend);
    const panelRect = boxOf(panel);
    const panelStyle = panel ? getComputedStyle(panel) : null;
    const chartStyle = chart ? getComputedStyle(chart) : null;
    const svgStyle = svg ? getComputedStyle(svg) : null;
    const bodyStyle = body ? getComputedStyle(body) : null;
    const innerStyle = inner ? getComputedStyle(inner) : null;
    const headStyle = head ? getComputedStyle(head) : null;
    const dividerStyle = divider ? getComputedStyle(divider) : null;
    const dividerRect = boxOf(divider);
    const headIconStyle = headIcon ? getComputedStyle(headIcon) : null;
    const headIconSvgStyle = headIconSvg ? getComputedStyle(headIconSvg) : null;
    const panelPad = panelStyle ? [panelStyle.paddingTop, panelStyle.paddingRight, panelStyle.paddingBottom, panelStyle.paddingLeft].map((value) => parseFloat(value)) : [];
    const bodyPad = bodyStyle ? [bodyStyle.paddingTop, bodyStyle.paddingRight, bodyStyle.paddingBottom, bodyStyle.paddingLeft].map((value) => parseFloat(value)) : [];
    const innerPad = innerStyle ? [innerStyle.paddingTop, innerStyle.paddingRight, innerStyle.paddingBottom, innerStyle.paddingLeft].map((value) => parseFloat(value)) : [];
    return {
      sectionLabelledby: section ? section.getAttribute("aria-labelledby") : null,
      headerPresent: Boolean(head),
      headerTitle: textOf(titleEl),
      headerTitleId: titleEl ? titleEl.id : "",
      headRect: boxOf(head),
      headStyle: styleOf(head, ["display", "alignItems", "gap", "minHeight", "paddingTop", "paddingRight", "paddingBottom", "paddingLeft", "color", "fontFamily", "fontSize", "fontWeight", "lineHeight", "letterSpacing", "textTransform"]),
      headTitleStyle: styleOf(titleEl, ["fontFamily", "fontSize", "fontWeight", "lineHeight", "letterSpacing", "color", "textTransform"]),
      headIcon: {
        present: Boolean(headIcon),
        classes: headIcon ? headIcon.className : "",
        isIconWell: Boolean(headIcon && headIcon.classList.contains("po-icon-well")),
        rect: boxOf(headIcon),
        svgRect: boxOf(headIconSvg),
        iconName: headIconSvg ? headIconSvg.getAttribute("data-icon") || "" : "",
        style: styleOf(headIcon, ["display", "width", "height", "borderRadius", "backgroundColor", "color", "boxShadow", "overflow", "alignItems", "justifyContent"]),
        svgColor: headIconSvgStyle ? headIconSvgStyle.color : "",
      },
      bodyRect: boxOf(body),
      bodyStyle: styleOf(body, ["display", "paddingTop", "paddingRight", "paddingBottom", "paddingLeft"]),
      bodyPadding: bodyPad,
      innerPresent: Boolean(inner),
      innerRect: boxOf(inner),
      innerStyle: styleOf(inner, ["display", "gridTemplateColumns", "columnGap", "alignItems", "paddingTop", "paddingRight", "paddingBottom", "paddingLeft"]),
      innerPadding: innerPad,
      dividerPresent: Boolean(divider),
      dividerRect,
      dividerStyle: styleOf(divider, ["backgroundColor", "width", "marginTop", "marginBottom", "borderRadius", "display"]),
      panelRect,
      chartRect,
      legendRect,
      svgRect: boxOf(svg),
      chartWidth: chartRect ? chartRect.width : null,
      chartHeight: chartRect ? chartRect.height : null,
      svgAriaHidden: svg ? svg.getAttribute("aria-hidden") : null,
      svgFocusable: svg ? svg.getAttribute("focusable") : null,
      svgOverflow: svgStyle ? svgStyle.overflow : "",
      svgText: textOf(svg),
      chartAriaHidden: chart ? chart.getAttribute("aria-hidden") : null,
      legendRole: legend ? legend.getAttribute("role") : null,
      panelBackground: panelStyle ? panelStyle.backgroundColor : "",
      panelPadding: panelPad,
      sideBySide: Boolean(chartRect && legendRect && chartRect.width > 0 && legendRect.width > 0 && chartRect.right <= legendRect.left + 1.5 && chartRect.top < legendRect.bottom && legendRect.top < chartRect.bottom),
      dividerBetween: Boolean(chartRect && legendRect && dividerRect && dividerRect.width > 0 && chartRect.right <= dividerRect.left + 1.5 && dividerRect.right <= legendRect.left + 1.5),
      gap: chartRect && legendRect ? legendRect.left - chartRect.right : null,
      chartMaxWidth: chartStyle ? chartStyle.maxWidth : "",
      chartStyle: chartStyle ? { width: chartStyle.width, maxWidth: chartStyle.maxWidth, aspectRatio: chartStyle.aspectRatio } : null,
      bodyColumns: innerStyle ? innerStyle.gridTemplateColumns : "",
      bodyColumnGap: innerStyle ? innerStyle.columnGap : "",
      rings,
      items,
    };
  }
  function collectCardMetrics(profileName, scenarioName, width) {
    const root = card.shadowRoot;
    const haCard = root.querySelector("ha-card.po-card");
    const cardRect = haCard.getBoundingClientRect();
    const overflow = [];
    for (const el of allElements(root)) {
      const r = el.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) continue;
      const cs = getComputedStyle(el);
      if (cs.display === "none" || cs.visibility === "hidden") continue;
      if (r.right > cardRect.right + 1.5 || r.left < cardRect.left - 1.5) {
        if (overflow.length < 20) overflow.push({ cls: String(el.className || el.tagName), left: Math.round(r.left * 10) / 10, right: Math.round(r.right * 10) / 10, cardLeft: cardRect.left, cardRight: cardRect.right, text: snippet(el) });
      }
    }
    const clipped = [];
    for (const el of allElements(root)) {
      if (["INPUT", "SELECT", "TEXTAREA", "SVG", "PATH", "OPTION", "DATALIST"].includes(el.tagName)) continue;
      const r = el.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) continue;
      const cs = getComputedStyle(el);
      if (cs.display === "none" || cs.visibility === "hidden") continue;
      const hiddenX = ["hidden", "clip"].includes(cs.overflowX);
      const hiddenY = ["hidden", "clip"].includes(cs.overflowY);
      const clippedX = hiddenX && el.scrollWidth > el.clientWidth + 1.5;
      const clippedY = hiddenY && el.scrollHeight > el.clientHeight + 1.5;
      if (clippedX || clippedY) {
        if (clipped.length < 20) clipped.push({ cls: String(el.className || el.tagName), text: snippet(el), scrollW: el.scrollWidth, clientW: el.clientWidth, scrollH: el.scrollHeight, clientH: el.clientHeight });
      }
    }
    const main = [...root.querySelectorAll(".po-tile, .po-stat, .po-panel, .po-notes")].map((el) => ({ el, r: el.getBoundingClientRect() }));
    const overlap = [];
    for (let i = 0; i < main.length; i += 1) {
      for (let j = i + 1; j < main.length; j += 1) {
        const a = main[i].r, b = main[j].r;
        const x = Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left));
        const y = Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
        if (x * y > 1.5 && overlap.length < 10) overlap.push({ a: String(main[i].el.className), b: String(main[j].el.className), area: Math.round(x * y) });
      }
    }
    const heroColumns = gridColumns(root.querySelector(".po-layout"), ".po-element--half");
    const stats = gridColumns(root.querySelector(".po-stats"), ".po-stat");
    const header = headerMetrics(root);
    const disclosure = disclosureSnapshot(root);
    const pill = root.querySelector('[data-role="grid-pill"]');
    const sourceTile = root.querySelector('[data-role="power-source"]');
    const statusTile = root.querySelector('[data-role="outage-status"]');
    const runtime = runtimeSnapshot(root);
    const availabilityEl = root.querySelector(".po-availability");
    const statsEl = root.querySelector(".po-stats");
    const availabilityInfo = availabilitySnapshot(root);
    const statEls = [...root.querySelectorAll(".po-stat")];
    const iconWells = [...root.querySelectorAll(".po-icon-well")];
    const sourceTileRect = rectOf(sourceTile);
    const sourceWell = sourceTile ? sourceTile.querySelector(".po-icon-well") : null;
    const sourceName = sourceTile ? sourceTile.querySelector(".po-tile-name") : null;
    const sourceValue = sourceTile ? sourceTile.querySelector(".po-tile-value") : null;
    const sourceHeadEl = sourceTile ? sourceTile.querySelector(".po-tile-head") : null;
    const sourceHeadBox = boxOf(sourceHeadEl);
    const sourceValueBox = boxOf(sourceValue);
    const sourceLayout = {
      tile: sourceTileRect,
      iconWell: rectOf(sourceWell),
      name: rectOf(sourceName),
      value: rectOf(sourceValue),
      headRect: sourceHeadBox,
      valueRect: sourceValueBox,
      labelToValueGap: sourceHeadBox && sourceValueBox ? sourceValueBox.top - sourceHeadBox.bottom : null,
      tileStyle: styleOf(sourceTile, ["gap", "minHeight", "paddingTop", "paddingRight", "paddingBottom", "paddingLeft", "justifyContent"]),
      headGap: sourceHeadEl ? parseFloat(getComputedStyle(sourceHeadEl).columnGap || getComputedStyle(sourceHeadEl).gap) : null,
      headStyle: sourceHeadEl ? styleOf(sourceHeadEl, ["display", "alignItems", "gap", "minHeight", "color", "fontFamily", "fontSize", "fontWeight", "lineHeight", "letterSpacing", "textTransform"]) : null,
      headNameStyle: sourceName ? styleOf(sourceName, ["fontFamily", "fontSize", "fontWeight", "lineHeight", "letterSpacing", "color", "textTransform"]) : null,
      iconWellStyle: styleOf(sourceWell, ["width", "height", "borderRadius", "backgroundColor", "color", "boxShadow"]),
      valueFontSize: sourceValue ? parseFloat(getComputedStyle(sourceValue).fontSize) : null,
      tileText: sourceTile ? textOf(sourceTile) : "",
      subCount: root.querySelectorAll(".po-tile-sub").length,
      iconWellCount: iconWells.length,
    };
    const statusWell = statusTile ? statusTile.querySelector(".po-icon-well") : null;
    const statusHeadEl = statusTile ? statusTile.querySelector(".po-tile-head") : null;
    const statusValue = statusTile ? statusTile.querySelector(".po-tile-value") : null;
    const statusHeadBox = boxOf(statusHeadEl);
    const statusValueBox = boxOf(statusValue);
    const statusLayout = {
      tile: rectOf(statusTile),
      headRect: statusHeadBox,
      valueRect: statusValueBox,
      labelToValueGap: statusHeadBox && statusValueBox ? statusValueBox.top - statusHeadBox.bottom : null,
      tileStyle: styleOf(statusTile, ["gap", "minHeight", "paddingTop", "paddingRight", "paddingBottom", "paddingLeft", "justifyContent"]),
      iconWell: rectOf(statusWell),
      valueFontSize: statusValue ? parseFloat(getComputedStyle(statusValue).fontSize) : null,
      text: statusTile ? textOf(statusTile) : "",
    };
    const statUnit = root.querySelector(".po-stat-unit");
    const statNumber = root.querySelector(".po-stat-number");
    const panelStyles = {
      availabilityPanel: styleOf(availabilityEl, ["backgroundColor", "boxShadow"]),
      availabilityPanelStyle: styleOf(availabilityEl, ["paddingTop", "paddingRight", "paddingBottom", "paddingLeft", "gridTemplateColumns", "columnGap", "alignItems"]),
      availabilityHeadStyle: styleOf(root.querySelector(".po-availability-head"), ["display", "paddingTop", "paddingRight", "paddingBottom", "paddingLeft", "gap", "minHeight", "alignItems", "color", "fontFamily", "fontSize", "fontWeight", "lineHeight", "letterSpacing", "textTransform"]),
      availabilityBodyStyle: styleOf(root.querySelector(".po-availability-body"), ["paddingTop", "paddingRight", "paddingBottom", "paddingLeft"]),
      availabilityInnerStyle: styleOf(root.querySelector(".po-availability-inner"), ["display", "gridTemplateColumns", "columnGap", "alignItems", "paddingTop", "paddingRight", "paddingBottom", "paddingLeft"]),
      availabilityDividerStyle: styleOf(root.querySelector(".po-availability-divider"), ["width", "backgroundColor", "marginTop", "marginBottom", "borderRadius"]),
      statsPanel: styleOf(statsEl, ["backgroundColor", "backgroundColor", "boxShadow", "borderRadius", "paddingTop", "paddingRight", "paddingBottom", "paddingLeft"]),
      statCells: statEls.map((el) => styleOf(el, ["backgroundColor", "backgroundImage", "boxShadow", "borderRadius", "borderLeftColor", "borderLeftWidth", "borderTopWidth", "borderRightWidth", "borderBottomWidth"])),
      statReading: styleOf(root.querySelector(".po-stat-reading"), ["alignSelf"]),
      statNumberFontSize: statNumber ? parseFloat(getComputedStyle(statNumber).fontSize) : null,
      statUnitFontSize: statUnit ? parseFloat(getComputedStyle(statUnit).fontSize) : null,
      statsGridRows: statsEl ? getComputedStyle(statsEl).gridTemplateRows : "",
      statsPadding: statsEl ? [getComputedStyle(statsEl).paddingTop, getComputedStyle(statsEl).paddingRight, getComputedStyle(statsEl).paddingBottom, getComputedStyle(statsEl).paddingLeft].map((value) => parseFloat(value)) : [],
    };
    const panelLayout = {
      availabilityPanel: boxOf(availabilityEl),
      statsPanel: boxOf(statsEl),
      statsCells: statEls.map((el) => panelCellSnapshot(el, ".po-stat-sub, .po-stat-total-time", ".po-stat-reading, .po-stat-average-chartwrap, .po-stat-average-empty, .po-stat-empty")),
    };
    const lastEl = root.querySelector(".po-stat--last");
    const lastDateEl = lastEl ? lastEl.querySelector(".po-stat-date") : null;
    const lastTimesEl = lastEl ? lastEl.querySelector(".po-stat-times") : null;
    const lastStartEl = lastEl ? lastEl.querySelector(".po-stat-time--start") : null;
    const lastEndEl = lastEl ? lastEl.querySelector(".po-stat-time--end") : null;
    const lastSepEl = lastEl ? lastEl.querySelector(".po-stat-time-sep") : null;
    const lastStateEl = lastEl ? lastEl.querySelector(".po-stat-state") : null;
    const lastSubEl = lastEl ? lastEl.querySelector(".po-stat-sub") : null;
    const styleProp = (el, prop) => (el ? getComputedStyle(el)[prop] : "");
    const averageEl = root.querySelector(".po-stat--average");
    const averageWrapEl = averageEl ? averageEl.querySelector(".po-stat-average-chartwrap") : null;
    const averageChartEl = averageEl ? averageEl.querySelector(".po-stat-average-chart") : null;
    const averageLineEl = averageEl ? averageEl.querySelector(".po-stat-average-line") : null;
    const averageAreaEl = averageEl ? averageEl.querySelector(".po-stat-average-area") : null;
    const averageLatestEl = averageEl ? averageEl.querySelector(".po-stat-average-latest") : null;
    const averageTileStyle = averageEl ? getComputedStyle(averageEl) : null;
    const averageChartStyle = averageChartEl ? getComputedStyle(averageChartEl) : null;
    const spacingGrid = (el) => {
      if (!el) return null;
      const cs = getComputedStyle(el);
      return { rowGap: parseFloat(cs.rowGap), columnGap: parseFloat(cs.columnGap), gap: cs.gap };
    };
    const layoutEl = root.querySelector(".po-layout");
    const statsGridEl = root.querySelector(".po-stats");
    const spacing = {
      layout: spacingGrid(layoutEl),
      stats: spacingGrid(statsGridEl),
      mainRects: [...root.querySelectorAll(".po-layout > .po-element")].map((el) => ({ role: el.getAttribute("data-role") || "", rect: boxOf(el) })),
      statRects: statEls.map((el) => boxOf(el)),
    };
    const styleRecord = {
      card: header.cardStyle,
      standardTile: styleOf(sourceTile, ["backgroundColor", "boxShadow", "color"]),
      stat: styleOf(root.querySelector(".po-stat"), ["backgroundColor", "boxShadow", "color"]),
      availability: styleOf(availabilityEl, ["backgroundColor", "boxShadow", "color"]),
      panel: disclosure,
      runtime: runtime.style,
      sourceTile: styleOf(sourceTile, ["backgroundColor", "backgroundImage", "boxShadow", "color"]),
      statusTile: styleOf(statusTile, ["backgroundColor", "backgroundImage", "boxShadow", "color"]),
      pill: header.pillStyle,
      dot: header.dotBg,
      title: header.titleStyle,
    };
    return {
      profile: profileName,
      scenario: scenarioName,
      width,
      layout: {
        cardWidth: cardRect.width,
        overflow,
        clipped,
        overlap,
        heroCount: heroColumns.count,
        heroColumns: heroColumns.columns,
        availabilityCount: availabilityInfo.items.length,
        availabilityRings: availabilityInfo.rings.length,
        availabilitySideBySide: availabilityInfo.sideBySide,
        availability: availabilityInfo,
        statsCount: stats.count,
        statsColumns: stats.columns,
        rows: disclosure.rows,
        empty: disclosure.empty,
        hasBrand: Boolean(root.querySelector(".po-brand, .po-subtitle")),
        sourceHead: textOf(root.querySelector('[data-role="power-source"] .po-tile-name')),
        statusHead: textOf(root.querySelector('[data-role="outage-status"] .po-tile-name')),
        sourceLabel: textOf(root.querySelector('[data-role="power-source"] .po-tile-value')),
        statusLabel: textOf(root.querySelector('[data-role="outage-status"] .po-tile-value')),
        sourceActive: sourceTile ? sourceTile.getAttribute("data-active") : null,
        statusActive: statusTile ? statusTile.getAttribute("data-active") : null,
        runtimeActive: runtime.active,
        activeTiles: root.querySelectorAll(".po-tile--active").length,
        pillText: pill ? textOf(pill.querySelector(".po-pill-text")) : "",
        pillTone: pill ? pill.getAttribute("data-tone") : "",
        pillDotVisible: Boolean(pill && pill.querySelector(".po-pill-dot")),
        header,
        disclosure,
        runtime,
        runtimeLabelPresent: textOf(root).includes("Czas podtrzymania"),
        estimateTagPresent: textOf(root).includes("Szacunek"),
        hasLegacySectionHeadings: Boolean(root.querySelector(".po-section-title")),
        visibleRoles: [...root.querySelectorAll(".po-layout > .po-element")].map((el) => el.getAttribute("data-role") || ""),
        iconWellCount: iconWells.length,
        sourceLayout,
        statusLayout,
        panelStyles,
        panelLayout,
        noDataText: textOf(root).includes("Brak danych"),
        periodLabels: availabilityInfo.items.map((item) => item.captionText.replace(/\s*\([^)]*\)\s*$/, "")),
        periodCaptions: availabilityInfo.items.map((item) => item.captionText),
        periodValues: availabilityInfo.items.map((item) => item.valueText),
        periodTones: availabilityInfo.items.map((item) => item.tone),
        periodStates: availabilityInfo.items.map((item) => item.state),
        periodRingPercents: availabilityInfo.rings.map((ring) => ring.percentAttr),
        periodRingColors: availabilityInfo.items.map((item) => item.numberColor),
        statLabels: [...root.querySelectorAll(".po-stat .po-tile-name")].map(textOf),
        statIcons: [...root.querySelectorAll(".po-stat .po-tile-head .po-icon-well svg")].map((node) => node.getAttribute("data-icon") || ""),
        availabilityHeader: availabilityInfo.headerTitle,
        availabilityHeaderIcon: availabilityInfo.headIcon.iconName,
        availabilityDividerBetween: availabilityInfo.dividerBetween,
        totalNumber: textOf(root.querySelector('.po-stat--total .po-stat-number')),
        totalUnit: textOf(root.querySelector('.po-stat--total .po-stat-unit')),
        totalTime: textOf(root.querySelector('.po-stat--total .po-stat-total-time')),
        lastDate: textOf(root.querySelector('.po-stat--last .po-stat-date')),
        lastTime: textOf(root.querySelector('.po-stat--last .po-stat-time')),
        lastStartTime: textOf(lastStartEl),
        lastEndTime: textOf(lastEndEl),
        lastSeparator: textOf(lastSepEl),
        lastState: lastEl ? lastEl.getAttribute("data-state") : null,
        lastActive: lastEl ? lastEl.getAttribute("data-active") : null,
        lastStateText: textOf(lastStateEl),
        lastSub: textOf(lastSubEl),
        lastTimesText: textOf(lastTimesEl),
        lastTimesStyle: styleOf(lastTimesEl, ["display", "flexWrap", "whiteSpace", "color"]),
        lastDateRect: boxOf(lastDateEl),
        lastTimesRect: boxOf(lastTimesEl),
        lastStartRect: boxOf(lastStartEl),
        lastEndRect: boxOf(lastEndEl),
        lastSepRect: boxOf(lastSepEl),
        lastSubRect: boxOf(lastSubEl),
        lastDateFontSize: parseFloat(styleProp(lastDateEl, "fontSize")) || null,
        lastStartFontSize: parseFloat(styleProp(lastStartEl, "fontSize")) || null,
        lastEndFontSize: parseFloat(styleProp(lastEndEl, "fontSize")) || null,
        lastDateColor: styleProp(lastDateEl, "color"),
        lastStartColor: styleProp(lastStartEl, "color"),
        lastEndColor: styleProp(lastEndEl, "color"),
        lastSeparatorColor: styleProp(lastSepEl, "color"),
        averageState: averageEl ? averageEl.getAttribute("data-state") : null,
        averagePoints: averageEl ? averageEl.getAttribute("data-points") : null,
        averageWindow: averageEl ? averageEl.getAttribute("data-window") : null,
        averageSampleCount: averageEl ? averageEl.getAttribute("data-sample-count") : null,
        averageLatestAttr: averageEl ? averageEl.getAttribute("data-latest") : null,
        averageTag: averageEl ? averageEl.tagName.toLowerCase() : null,
        averageType: averageEl ? averageEl.getAttribute("type") : null,
        averageAction: averageEl ? averageEl.getAttribute("data-action") : null,
        averageHasPopup: averageEl ? averageEl.getAttribute("aria-haspopup") : null,
        averageControls: averageEl ? averageEl.getAttribute("aria-controls") : null,
        averageAriaLabel: averageEl ? averageEl.getAttribute("aria-label") : null,
        averageCellOverflow: averageTileStyle ? averageTileStyle.overflow : "",
        averageCellRadius: averageTileStyle ? averageTileStyle.borderRadius : "",
        averageCellPointer: averageTileStyle ? averageTileStyle.cursor : "",
        averageLatest: textOf(averageLatestEl),
        averageLatestFontSize: parseFloat(styleProp(averageLatestEl, "fontSize")) || null,
        averageChart: {
          present: Boolean(averageChartEl),
          wrapRole: averageWrapEl ? averageWrapEl.getAttribute("role") : null,
          ariaLabel: averageWrapEl ? averageWrapEl.getAttribute("aria-label") : null,
          viewBox: averageChartEl ? averageChartEl.getAttribute("viewBox") : null,
          preserveAspectRatio: averageChartEl ? averageChartEl.getAttribute("preserveAspectRatio") : null,
          position: averageChartStyle ? averageChartStyle.position : "",
          overflow: averageChartStyle ? averageChartStyle.overflow : "",
          pointerEvents: averageChartStyle ? averageChartStyle.pointerEvents : "",
          linePath: averageLineEl ? averageLineEl.getAttribute("d") || "" : "",
          areaPath: averageAreaEl ? averageAreaEl.getAttribute("d") || "" : "",
          lineStroke: averageLineEl ? getComputedStyle(averageLineEl).stroke : "",
          lineWidth: averageLineEl ? getComputedStyle(averageLineEl).strokeWidth : "",
          lineCap: averageLineEl ? getComputedStyle(averageLineEl).strokeLinecap : "",
          lineJoin: averageLineEl ? getComputedStyle(averageLineEl).strokeLinejoin : "",
          vectorEffect: averageLineEl ? averageLineEl.getAttribute("vector-effect") : null,
          areaFill: averageAreaEl ? getComputedStyle(averageAreaEl).fill : "",
          rect: boxOf(averageChartEl),
          latestRect: boxOf(averageLatestEl),
          cellRect: boxOf(averageEl),
        },
        averageSub: textOf(root.querySelector('.po-stat--average .po-stat-sub')),
        averageClock: null,
        spacing,
      },
      contrast: contrastAudit(root),
      styles: styleRecord,
    };
  }

  // -------------------------------------------------------------------------
  // Editor fixtures and metrics
  // -------------------------------------------------------------------------
  const editorStates = clone(scenarios.healthy.states);
  let editorCalls = [];
  function computeEditorResult(payload) {
    if (payload.mode === "sensor") {
      return { mode: "sensor", enabled: true, status: "ok", value: 2880, source: "runtime_entity", estimate: false, valid_until: null };
    }
    const states = editorStates;
    const statusFail = (status, field, sources) => ({ schema_version: 3, mode: "calculated", enabled: true, status, value: null, source: "estimate", estimate: true, valid_until: null, error_field: field, sources: sources || {} });
    const readNumeric = (id) => {
      const st = states[id];
      if (!st || !["number", "0", "1"].includes(typeof st.state === "string" ? (Number.isFinite(Number(st.state)) ? "0" : "x") : "x")) {
        if (!st || st.state === "" || st.state === "unknown" || st.state === "unavailable" || !Number.isFinite(Number(st.state))) return null;
      }
      return Number(st.state);
    };
    const sources = {};
    let capKwh = null, capRaw = null, capUnit = "kWh";
    if (payload.capacity_source === "entity") {
      const st = states[payload.capacity_entity];
      if (!st) return statusFail("not_configured", "capacity_entity", { capacity: { source: "entity", status: "not_configured" } });
      capRaw = Number(st.state);
      capUnit = st.attributes.unit_of_measurement || "";
      if (!Number.isFinite(capRaw) || capRaw <= 0 || !["Wh", "kWh"].includes(capUnit)) return statusFail("invalid_unit", "capacity_entity", { capacity: { source: "entity", label_key: "entity", entity_id: payload.capacity_entity, unit: capUnit, status: "invalid_unit" } });
      capKwh = capRaw * (capUnit === "Wh" ? 0.001 : 1);
      sources.capacity = { source: "entity", label_key: "entity", entity_id: payload.capacity_entity, value: capRaw, unit: capUnit, capacity_kwh: capKwh };
    } else {
      capRaw = Number(payload.capacity_value);
      capUnit = payload.capacity_unit || "kWh";
      if (payload.capacity_value === undefined || payload.capacity_value === null || !Number.isFinite(capRaw) || capRaw <= 0) return statusFail("not_configured", "capacity_value", { capacity: { source: "manual", status: "not_configured" } });
      capKwh = capRaw * (capUnit === "Wh" ? 0.001 : 1);
      sources.capacity = { source: "manual", label_key: "manual", value: capRaw, unit: capUnit, capacity_kwh: capKwh };
    }
    const socState = states[payload.soc_entity];
    const soc = socState ? Number(socState.state) : NaN;
    if (!socState) return statusFail("not_configured", "soc_entity", { ...sources, soc: { source: "entity", status: "not_configured" } });
    if (!Number.isFinite(soc) || socState.attributes.unit_of_measurement !== "%" || soc < 0 || soc > 100) return statusFail("invalid_value", "soc_entity", { ...sources, soc: { source: "entity", label_key: "entity", entity_id: payload.soc_entity, value: Number(socState.state), unit: socState.attributes.unit_of_measurement || "", status: "invalid_value" } });
    sources.soc = { source: "entity", label_key: "entity", entity_id: payload.soc_entity, value: soc, unit: "%" };
    const resolveLimit = (prefix, source, value, entity) => {
      if (source === "entity") {
        const st = states[entity];
        const num = st ? Number(st.state) : NaN;
        if (!st || !Number.isFinite(num) || num < 0 || num > 100 || st.attributes.unit_of_measurement !== "%") return null;
        sources[prefix] = { source: "entity", label_key: "entity", entity_id: entity, value: num, unit: "%" };
        return num;
      }
      const num = Number(value);
      if (!Number.isFinite(num) || num < 0 || num > 100) return null;
      sources[prefix] = { source: "manual", label_key: "manual", value: num, unit: "%" };
      return num;
    };
    const minSoc = resolveLimit("min_soc", payload.min_soc_source || "manual", payload.min_soc, payload.min_soc_entity);
    if (minSoc === null) return statusFail("not_configured", "min_soc", sources);
    const maxSoc = resolveLimit("max_soc", payload.max_soc_source || "manual", payload.max_soc, payload.max_soc_entity);
    if (maxSoc === null) return statusFail("not_configured", "max_soc", sources);
    if (minSoc >= maxSoc) return statusFail("invalid_soc_range", "max_soc", sources);
    const loadState = states[payload.load_entity];
    if (!loadState) return statusFail("not_configured", "load_entity", sources);
    const loadRaw = Number(loadState.state);
    const loadUnit = loadState.attributes.unit_of_measurement || "";
    if (!Number.isFinite(loadRaw) || loadRaw < 0 || !["W", "kW"].includes(loadUnit)) return statusFail("invalid_unit", "load_entity", { ...sources, load: { source: "entity", label_key: "entity", entity_id: payload.load_entity, unit: loadUnit, status: "invalid_unit" } });
    const loadW = loadRaw * (loadUnit === "kW" ? 1000 : 1);
    sources.load = { source: "entity", label_key: "entity", entity_id: payload.load_entity, value: loadRaw, unit: loadUnit };
    const effectiveSoc = Math.min(soc, maxSoc);
    const availableSoc = Math.max(0, effectiveSoc - minSoc);
    const availableEnergy = capKwh * availableSoc / 100;
    const base = {
      schema_version: 3, mode: "calculated", enabled: true, source: "estimate", estimate: true, valid_until: null,
      capacity_kwh: capKwh, capacity_source: payload.capacity_source, capacity_details: { source: payload.capacity_source, raw_value: capRaw, unit: capUnit, capacity_kwh: capKwh },
      available_energy_kwh: availableEnergy, soc_percent: soc, min_soc_percent: minSoc, max_soc_percent: maxSoc,
      effective_soc_percent: effectiveSoc, available_soc_percent: availableSoc, load_power_w: loadW, load_power_kw: loadW / 1000, sources,
    };
    if (effectiveSoc < minSoc) return Object.assign(base, { status: "soc_below_min", value: null });
    if (loadW === 0) return Object.assign(base, { status: "no_load", value: null });
    return Object.assign(base, { status: "ok", value: Math.round((availableEnergy / (loadW / 1000)) * 3600) });
  }
  function editorHass() {
    return {
      states: clone(editorStates),
      language: "pl",
      locale: { language: "pl" },
      config: { time_zone: "Europe/Warsaw", language: "pl" },
      callWS: (msg) => {
        editorCalls.push(clone(msg));
        if (msg.type === "power_outages/settings_get") {
          return Promise.resolve({
            entry_id: "entry-synthetic",
            grid_entity: "binary_sensor.synthetic_grid",
            backup_entity: "binary_sensor.synthetic_backup",
            notify_service: "notify.mobile_app_synthetic",
            runtime: {},
            notifications: {
              outage: clone(editorBaseConfig.notifications.outage),
              restore: clone(editorBaseConfig.notifications.restore),
              soc_thresholds: [],
            },
            notification_defaults: { soc_threshold: { title: "Niski poziom baterii", message: "Poziom baterii wynosi {soc}% podczas awarii. Szacowany pozostały czas: {runtime}.", icon: "mdi:battery-alert", priority: "high" } },
            legacy_notifications: true,
          });
        }
        if (msg.type === "power_outages/settings_save") return Promise.resolve({ ok: true });
        if (msg.type === "power_outages/runtime_calculate") return Promise.resolve(computeEditorResult(msg));
        return Promise.reject(new Error(`unexpected WS ${msg.type}`));
      },
    };
  }
  async function createEditor(config, width) {
    editorStage.style.display = "block";
    editorStage.style.width = typeof width === "number" ? `${width}px` : "100%";
    editorStage.innerHTML = "";
    const editor = document.createElement("power-outages-card-editor");
    editorStage.appendChild(editor);
    editor.setConfig(clone(config || editorBaseConfig));
    editor.hass = editorHass();
    editor._clearEditorTimers();
    editor._previewSeq += 1;
    editor._requestPreview(editor._previewSeq);
    await Promise.resolve();
    await Promise.resolve();
    await frames();
    return editor;
  }
  function editorLabelIssues(editor) {
    const root = editor.shadowRoot;
    const issues = [];
    const ids = [...root.querySelectorAll("[id]")].map((el) => el.id);
    const idCounts = {};
    for (const id of ids) idCounts[id] = (idCounts[id] || 0) + 1;
    const duplicateIds = Object.entries(idCounts).filter(([, count]) => count > 1).map(([id]) => id);
    let wraps = 0;
    for (const wrap of root.querySelectorAll("[data-field-wrap]")) {
      wraps += 1;
      const wrapName = wrap.getAttribute("data-field-wrap");
      const expected = wrap.getAttribute("data-field-label") || "";
      const picker = wrap.querySelector("ha-entity-picker");
      if (picker) {
        const external = wrap.querySelectorAll(".po-field-label").length;
        if (external !== 0) issues.push({ field: wrapName, issue: "duplicate external label for ha-entity-picker", count: external });
        if (picker.label !== expected) issues.push({ field: wrapName, issue: "picker.label mismatch", got: picker.label, expected });
        const mockLabel = picker.shadowRoot ? picker.shadowRoot.querySelector(".mock-picker-label") : null;
        if (!mockLabel || textOf(mockLabel) !== expected) issues.push({ field: wrapName, issue: "picker internal visible label mismatch", got: textOf(mockLabel), expected });
      } else {
        const labels = [...wrap.querySelectorAll(".po-field-label")];
        if (labels.length !== 1) issues.push({ field: wrapName, issue: "expected exactly one visible label", count: labels.length });
        const control = wrap.querySelector("input, select, textarea");
        const label = labels[0];
        if (control && label) {
          if (label.getAttribute("for") !== control.id) issues.push({ field: wrapName, issue: "label for/input id mismatch", labelFor: label.getAttribute("for"), controlId: control.id });
        }
      }
      const help = wrap.querySelector(".po-field-help");
      if (!help || !textOf(help)) issues.push({ field: wrapName, issue: "missing helper description" });
      for (const control of wrap.querySelectorAll("[aria-describedby]")) {
        for (const ref of (control.getAttribute("aria-describedby") || "").split(/\s+/).filter(Boolean)) {
          if (!root.getElementById(ref)) issues.push({ field: wrapName, issue: "aria-describedby missing target", ref });
        }
      }
    }
    for (const label of root.querySelectorAll("label[for]")) {
      const target = root.getElementById(label.getAttribute("for"));
      if (!target) issues.push({ field: label.getAttribute("for"), issue: "label points to missing control" });
    }
    return { wraps, duplicateIds, issues };
  }
  function editorSnapshot(editor) {
    const root = editor.shadowRoot;
    const rect = editor.getBoundingClientRect();
    const wrapRects = [...root.querySelectorAll(".po-runtime-group")].map((fs) => {
      const legend = fs.querySelector(":scope > legend");
      const body = fs.querySelector(":scope > .po-fieldset-body");
      return {
        display: getComputedStyle(fs).display,
        legendDisplay: legend ? getComputedStyle(legend).display : "",
        legendBottom: legend ? legend.getBoundingClientRect().bottom : null,
        bodyTop: body ? body.getBoundingClientRect().top : null,
        gap: legend && body ? body.getBoundingClientRect().top - legend.getBoundingClientRect().bottom : null,
        legendText: textOf(legend),
      };
    });
    const measurements = root.querySelector('[data-runtime-group="measurements"]');
    const storage = root.querySelector('[data-runtime-group="storage"]');
    const preview = root.querySelector("[data-editor-preview]");
    return {
      editorRect: rectOf(editor),
      sectionOrder: [...root.querySelectorAll(".po-editor-title, .po-editor-section-title, .po-runtime-group-title")].map(textOf),
      bodyText: textOf(root),
      topHeadings: [...root.querySelectorAll(".po-editor-title, .po-editor-section-title")].map(textOf),
      legends: [...root.querySelectorAll(".po-runtime-group-title")].map(textOf),
      wraps: editorLabelIssues(editor),
      fieldsets: wrapRects,
      measurementsColumns: gridColumns(measurements, ".po-fields-grid > *").columns,
      storageColumns: gridColumns(storage, ".po-fields-grid > *").columns,
      preview: preview ? { state: preview.getAttribute("data-state"), value: textOf(preview.querySelector(".po-editor-preview-value")), note: textOf(preview.querySelector(".po-editor-preview-note")), detail: textOf(preview.querySelector(".po-editor-preview-detail")) } : null,
      sourcesText: textOf(root.querySelector(".po-sources-card")),
      fields: [...root.querySelectorAll("[data-runtime-field]")].map((el) => ({ tag: el.tagName.toLowerCase(), field: el.getAttribute("data-runtime-field"), value: el.value || "", kind: el.getAttribute("data-runtime-kind") || "", options: el.tagName === "SELECT" ? [...el.options].map((o) => o.value) : [] })),
      pickers: [...root.querySelectorAll("ha-entity-picker")].map((el) => ({ field: el.getAttribute("data-runtime-field"), label: el.label, value: el.value, domains: el.includeDomains || [], hasHass: Boolean(el.hass), optionCount: el.hass ? Object.keys(el.hass.states || {}).filter((id) => (!el.includeDomains || !el.includeDomains.length || el.includeDomains.includes(id.split(".")[0]))).length : 0 })),
      numbers: [...root.querySelectorAll("[data-runtime-kind='number']")].map((el) => ({ field: el.getAttribute("data-runtime-field"), value: el.value, min: el.getAttribute("min"), max: el.getAttribute("max"), step: el.getAttribute("step"), ariaInvalid: el.getAttribute("aria-invalid") })),
      notifications: [...root.querySelectorAll("[data-notify-card]")].map((el) => ({ kind: el.getAttribute("data-notify-card"), title: textOf(el.querySelector(".po-runtime-group-title")) })),
      thresholds: [...root.querySelectorAll("[data-threshold-card]")].map((el) => ({ id: el.getAttribute("data-threshold-card"), text: textOf(el), soc: el.querySelector('[data-notify-field="soc"]')?.value || "", name: el.querySelector('[data-notify-field="name"]')?.value || "", title: el.querySelector('[data-notify-field="title"]')?.value || "", message: el.querySelector('[data-notify-field="message"]')?.value || "", enabled: el.querySelector('[data-notify-field="enabled"]')?.checked })),
      notificationTitle: root.querySelector('[data-notify-entry="outage"][data-notify-field="title"]')?.value || "",
      notificationErrorTexts: [...root.querySelectorAll(".po-field-error")].map(textOf),
      emptyThresholdText: textOf(root.querySelector(".po-notify-empty")),
      layoutRows: [...root.querySelectorAll(".po-layout-editor-row")].map((row) => {
        const handle = row.querySelector("[data-layout-drag-handle]");
        const name = row.querySelector(".po-layout-editor-name");
        const visibility = row.querySelector("[data-layout-visible]");
        const up = row.querySelector("[data-layout-move-up]");
        const down = row.querySelector("[data-layout-move-down]");
        return {
          id: row.getAttribute("data-layout-row") || "",
          visibleState: row.getAttribute("data-layout-visible-state") || "",
          hiddenClass: row.classList.contains("po-layout-editor-row--hidden"),
          role: row.getAttribute("role") || "",
          name: textOf(name),
          nameId: name ? name.id : "",
          visibilityText: textOf(visibility),
          visibilityAria: visibility ? visibility.getAttribute("aria-label") || "" : "",
          visibilityTitle: visibility ? visibility.getAttribute("title") || "" : "",
          visibilityDataVisible: visibility ? visibility.getAttribute("data-visible") || "" : "",
          visibilityFocusKey: visibility ? visibility.getAttribute("data-focus-key") || "" : "",
          visibilityDisabled: Boolean(visibility && visibility.disabled),
          visibilityType: visibility ? visibility.getAttribute("type") || "" : "",
          handleRole: handle ? handle.getAttribute("role") || "" : "",
          handleAria: handle ? handle.getAttribute("aria-label") || "" : "",
          handleTitle: handle ? handle.getAttribute("title") || "" : "",
          handleDraggable: handle ? handle.getAttribute("draggable") || "" : "",
          handleTag: handle ? handle.tagName.toLowerCase() : "",
          handleIcon: handle && handle.querySelector("svg") ? handle.querySelector("svg").getAttribute("data-icon") || "" : "",
          handleCursor: handle ? getComputedStyle(handle).cursor : "",
          handleUserSelect: handle ? getComputedStyle(handle).userSelect : "",
          upAria: up ? up.getAttribute("aria-label") || "" : "",
          upTitle: up ? up.getAttribute("title") || "" : "",
          upDisabled: Boolean(up && up.disabled),
          upDisabledAttr: up ? up.getAttribute("aria-disabled") || "" : "",
          upFocusKey: up ? up.getAttribute("data-focus-key") || "" : "",
          upIcon: up && up.querySelector("svg") ? up.querySelector("svg").getAttribute("data-icon") || "" : "",
          downAria: down ? down.getAttribute("aria-label") || "" : "",
          downTitle: down ? down.getAttribute("title") || "" : "",
          downDisabled: Boolean(down && down.disabled),
          downDisabledAttr: down ? down.getAttribute("aria-disabled") || "" : "",
          downFocusKey: down ? down.getAttribute("data-focus-key") || "" : "",
          downIcon: down && down.querySelector("svg") ? down.querySelector("svg").getAttribute("data-icon") || "" : "",
          rect: rectOf(row),
          handleRect: rectOf(handle),
          nameRect: rectOf(name),
          visibilityRect: rectOf(visibility),
          upRect: rectOf(up),
          downRect: rectOf(down),
        };
      }),
      layoutSectionStyle: styleOf(root.querySelector('[data-section="layout"]'), ["backgroundColor", "borderTopColor", "borderTopLeftRadius"]),
      config: editor.getConfig(),
      calls: clone(editorCalls),
    };
  }
  function findControl(root, selector) { return root.querySelector(selector); }
  function fireChange(el, value, checked) {
    if (!el) throw new Error("missing control");
    if (value !== undefined) el.value = value;
    if (checked !== undefined) el.checked = checked;
    el.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
  }
  async function setPicker(editor, field, value) {
    const picker = editor.shadowRoot.querySelector(`ha-entity-picker[data-runtime-field="${field}"]`);
    if (!picker) throw new Error(`missing picker ${field}`);
    picker.value = value;
    picker.dispatchEvent(new CustomEvent("value-changed", { detail: { value }, bubbles: true, composed: true }));
    await frames();
  }
  async function previewNow(editor) {
    editor._clearEditorTimers();
    editor._previewSeq += 1;
    editor._requestPreview(editor._previewSeq);
    await Promise.resolve();
    await Promise.resolve();
    await frames();
  }

  async function runEditorLayouts() {
    const layouts = [];
    for (const profile of keyProfiles) {
      for (const width of responsiveWidths) {
        applyProfile(profile);
        const editor = await createEditor(editorBaseConfig, width);
        const snap = editorSnapshot(editor);
        const root = editor.shadowRoot;
        const editorHostRect = editor.getBoundingClientRect();
        const editorInner = root.querySelector(".po-editor");
        const editorRect = editorInner ? editorInner.getBoundingClientRect() : editorHostRect;
        const overflow = [];
        for (const el of allElements(root)) {
          const r = el.getBoundingClientRect();
          if (r.width <= 0 || r.height <= 0) continue;
          const cs = getComputedStyle(el);
          if (cs.display === "none" || cs.visibility === "hidden") continue;
          if (r.right > editorRect.right + 1.5 || r.left < editorRect.left - 1.5) {
            if (overflow.length < 20) overflow.push({ cls: String(el.className || el.tagName), left: Math.round(r.left * 10) / 10, right: Math.round(r.right * 10) / 10, text: snippet(el) });
          }
        }
        for (const picker of root.querySelectorAll("ha-entity-picker")) {
          const input = picker.shadowRoot ? picker.shadowRoot.querySelector("input") : null;
          const label = picker.shadowRoot ? picker.shadowRoot.querySelector(".mock-picker-label") : null;
          for (const inner of [input, label]) {
            if (!inner) continue;
            const r = inner.getBoundingClientRect();
            if (r.right > editorRect.right + 1.5 || r.left < editorRect.left - 1.5) overflow.push({ cls: "mock-picker-inner", text: snippet(inner) });
          }
        }
        const clipped = [];
        for (const el of allElements(root)) {
          if (["INPUT", "SELECT", "TEXTAREA", "SVG", "PATH", "OPTION", "DATALIST", "HA-ENTITY-PICKER"].includes(el.tagName)) continue;
          const r = el.getBoundingClientRect();
          if (r.width <= 0 || r.height <= 0) continue;
          const cs = getComputedStyle(el);
          if (cs.display === "none" || cs.visibility === "hidden") continue;
          const hiddenX = ["hidden", "clip"].includes(cs.overflowX);
          const hiddenY = ["hidden", "clip"].includes(cs.overflowY);
          if ((hiddenX && el.scrollWidth > el.clientWidth + 1.5) || (hiddenY && el.scrollHeight > el.clientHeight + 1.5)) {
            if (clipped.length < 20) clipped.push({ cls: String(el.className || el.tagName), text: snippet(el) });
          }
        }
        const input = root.querySelector(".po-input");
        const select = root.querySelector(".po-select");
        const section = root.querySelector(".po-editor-section");
        const help = root.querySelector(".po-field-help");
        const primaryButton = root.querySelector(".po-btn--primary");
        const styles = {
          editorFont: getComputedStyle(editor).fontFamily,
          sectionBg: section ? getComputedStyle(section).backgroundColor : "",
          sectionRadius: section ? getComputedStyle(section).borderTopLeftRadius : "",
          inputBg: input ? getComputedStyle(input).backgroundColor : "",
          inputColor: input ? getComputedStyle(input).color : "",
          inputBorder: input ? getComputedStyle(input).borderTopColor : "",
          inputRadius: input ? getComputedStyle(input).borderTopLeftRadius : "",
          inputHeight: input ? input.getBoundingClientRect().height : 0,
          inputFont: input ? getComputedStyle(input).fontFamily : "",
          selectBg: select ? getComputedStyle(select).backgroundColor : "",
          helpColor: help ? getComputedStyle(help).color : "",
          buttonBg: primaryButton ? getComputedStyle(primaryButton).backgroundColor : "",
          pickerInputBg: (() => { const picker = root.querySelector("ha-entity-picker"); const pi = picker && picker.shadowRoot ? picker.shadowRoot.querySelector("input") : null; return pi ? getComputedStyle(pi).backgroundColor : ""; })(),
        };
        layouts.push(Object.assign({}, snap, {
          profile, width,
          connected: editor.isConnected,
          editorWidth: editorRect.width,
          hostWidth: editorHostRect.width,
          stageWidth: editorStage.getBoundingClientRect().width,
          overflow, clipped,
          styles,
          contrast: editorContrastAudit(root),
          documentOverflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        }));
        editorStage.innerHTML = "";
      }
    }
    return layouts;
  }

  async function runEditorWorkflow() {
    applyProfile("halcyon-modern-dark");
    stage.style.display = "none";
    editorCalls = [];
    const events = [];
    const editor = await createEditor(editorBaseConfig, 760);
    editor.addEventListener("config-changed", (event) => events.push(clone(event.detail.config)));
    const initial = editorSnapshot(editor);
    const root = editor.shadowRoot;

    fireChange(root.querySelector('select[data-runtime-field="capacity_source"]'), "entity");
    await frames();
    const capacitySourceEntity = editorSnapshot(editor);
    await setPicker(editor, "capacity_entity", "sensor.synthetic_battery_capacity");
    await previewNow(editor);
    const capacityEntity = editorSnapshot(editor);

    fireChange(root.querySelector('select[data-runtime-field="min_soc_source"]'), "entity");
    await frames();
    await setPicker(editor, "min_soc_entity", "number.synthetic_min_soc");
    fireChange(root.querySelector('select[data-runtime-field="max_soc_source"]'), "entity");
    await frames();
    await setPicker(editor, "max_soc_entity", "sensor.synthetic_max_soc");
    await previewNow(editor);
    const entitySources = editorSnapshot(editor);

    fireChange(root.querySelector('select[data-runtime-field="capacity_source"]'), "manual");
    await frames();
    fireChange(root.querySelector('select[data-runtime-field="min_soc_source"]'), "manual");
    await frames();
    fireChange(root.querySelector('select[data-runtime-field="max_soc_source"]'), "manual");
    await frames();
    const beforeValidationEvents = events.length;
    fireChange(root.querySelector('input[data-runtime-field="capacity_value"]'), "0");
    await frames();
    const invalidCapacity = editorSnapshot(editor);
    const invalidCapacityEvents = events.length - beforeValidationEvents;
    const invalidCapacityElement = root.querySelector('input[data-runtime-field="capacity_value"]');
    invalidCapacityElement.focus();
    const invalidOutline = styleOf(invalidCapacityElement, ["outlineStyle", "outlineWidth", "outlineOffset", "outlineColor"]);
    fireChange(root.querySelector('input[data-runtime-field="capacity_value"]'), "16000");
    await frames();
    fireChange(root.querySelector('select[data-runtime-field="capacity_unit"]'), "Wh");
    await frames();
    await previewNow(editor);
    const capacityWh = editorSnapshot(editor);
    fireChange(root.querySelector('input[data-runtime-field="capacity_value"]'), "16");
    fireChange(root.querySelector('select[data-runtime-field="capacity_unit"]'), "kWh");
    await frames();
    const beforeSocRange = events.length;
    fireChange(root.querySelector('input[data-runtime-field="max_soc"]'), "5");
    await frames();
    const socRangeError = editorSnapshot(editor);
    const socRangeEvents = events.length - beforeSocRange;
    fireChange(root.querySelector('input[data-runtime-field="max_soc"]'), "95");
    await frames();
    await previewNow(editor);
    const validNumbers = editorSnapshot(editor);
    const focusedInput = root.querySelector('input[data-runtime-field="capacity_value"]');
    focusedInput.focus();
    const focusStyle = styleOf(focusedInput, ["outlineStyle", "outlineWidth", "outlineOffset", "outlineColor"]);

    root.querySelector('[data-action="add-threshold"]').click();
    await frames();
    const afterAddOne = editorSnapshot(editor);
    const firstId = afterAddOne.thresholds[0].id;
    const firstSocInput = root.querySelector(`[data-threshold-id="${firstId}"][data-notify-field="soc"]`);
    fireChange(firstSocInput, "15");
    await frames();
    fireChange(root.querySelector(`[data-threshold-id="${firstId}"][data-notify-field="name"]`), "Rezerwa krytyczna");
    await frames();
    fireChange(root.querySelector(`[data-threshold-id="${firstId}"][data-notify-field="message"]`), "Poziom baterii {soc}%. Pozostało około {runtime}.");
    await frames();
    const singleThreshold = editorSnapshot(editor);

    root.querySelector('[data-action="add-threshold"]').click();
    await frames();
    const afterAddTwo = editorSnapshot(editor);
    const secondId = afterAddTwo.thresholds.find((item) => item.id !== firstId).id;
    fireChange(root.querySelector(`[data-threshold-id="${secondId}"][data-notify-field="name"]`), "Rezerwa wysoka");
    await frames();
    fireChange(root.querySelector(`[data-threshold-id="${secondId}"][data-notify-field="soc"]`), "80");
    await frames();
    fireChange(root.querySelector(`[data-threshold-id="${secondId}"][data-notify-field="title"]`), "Wysoki poziom baterii");
    await frames();
    fireChange(root.querySelector(`[data-threshold-id="${secondId}"][data-notify-field="message"]`), "Bateria ma {soc}%. Czas pracy: {runtime}.");
    await frames();
    const beforeDuplicate = events.length;
    fireChange(root.querySelector(`[data-threshold-id="${secondId}"][data-notify-field="soc"]`), "15");
    await frames();
    const duplicateError = editorSnapshot(editor);
    const duplicateEvents = events.length - beforeDuplicate;
    fireChange(root.querySelector(`[data-threshold-id="${secondId}"][data-notify-field="soc"]`), "60");
    await frames();

    for (let i = 0; i < 3; i += 1) {
      root.querySelector('[data-action="add-threshold"]').click();
      await frames();
    }
    const multipleThresholds = editorSnapshot(editor);
    const extra = multipleThresholds.thresholds.find((item) => item.id !== firstId && item.id !== secondId && item.id !== multipleThresholds.thresholds[multipleThresholds.thresholds.length - 1].id) || multipleThresholds.thresholds[multipleThresholds.thresholds.length - 1];
    fireChange(root.querySelector(`[data-threshold-id="${multipleThresholds.thresholds[multipleThresholds.thresholds.length - 1].id}"][data-notify-field="enabled"]`), undefined, false);
    await frames();
    const disabledThreshold = editorSnapshot(editor);
    const beforeTitle = events.length;
    fireChange(root.querySelector('[data-notify-entry="restore"][data-notify-field="title"]'), "");
    await frames();
    const notificationTitleError = editorSnapshot(editor);
    const titleErrorEvents = events.length - beforeTitle;
    fireChange(root.querySelector('[data-notify-entry="restore"][data-notify-field="enabled"]'), undefined, false);
    await frames();
    const disabledOutage = editorSnapshot(editor);
    fireChange(root.querySelector('[data-notify-entry="outage"][data-notify-field="enabled"]'), undefined, false);
    await frames();
    const finalSnapshot = editorSnapshot(editor);
    await new Promise((resolve) => setTimeout(resolve, 380));
    const callsAfterSave = clone(editorCalls);
    const settingsSaves = callsAfterSave.filter((msg) => msg.type === "power_outages/settings_save");

    const finalConfig = editor.getConfig();
    const reopened = await createEditor(finalConfig, 760);
    const reopenedSnapshot = editorSnapshot(reopened);

    const longEditor = await createEditor(Object.assign({}, editorBaseConfig, {
      runtime: Object.assign({}, editorBaseConfig.runtime, {
        load_entity: "sensor.synthetic_very_long_entity_identifier_for_house_load_measurement_main_board",
      }),
    }), 360);
    const longRect = longEditor.getBoundingClientRect();
    const longOverflow = [];
    for (const el of allElements(longEditor.shadowRoot)) {
      const r = el.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) continue;
      if (r.right > longRect.right + 1.5 || r.left < longRect.left - 1.5) longOverflow.push({ cls: String(el.className || el.tagName), text: snippet(el) });
    }
    const longNames = { overflow: longOverflow, snapshot: editorSnapshot(longEditor) };

    return {
      initial,
      eventsCount: events.length,
      lastConfig: finalConfig,
      capacitySourceEntity,
      capacityEntity,
      entitySources,
      invalidCapacity,
      invalidCapacityEvents,
      invalidOutline,
      capacityWh,
      socRangeError,
      socRangeEvents,
      validNumbers,
      focusStyle,
      afterAddOne,
      firstId,
      afterAddTwo,
      secondId,
      singleThreshold,
      duplicateError,
      duplicateEvents,
      multipleThresholds,
      extraId: extra.id,
      disabledThreshold,
      notificationTitleError,
      titleErrorEvents,
      disabledOutage,
      finalSnapshot,
      settingsSaves,
      reopened: reopenedSnapshot,
      longNames,
      events,
    };
  }

  // -------------------------------------------------------------------------
  // Card disclosure interaction hooks
  // -------------------------------------------------------------------------
  let disclosureCardScenario = "healthy";
  async function prepareDisclosure(profileName, scenarioName, width) {
    applyProfile(profileName);
    await renderCardScenario(profileName, scenarioName, width);
    const root = card.shadowRoot;
    const toggle = root.querySelector(".po-history-toggle");
    toggle.focus();
    await frames();
    return Object.assign(disclosureSnapshot(root), { iconColor: root.querySelector(".po-history-toggle .po-icon-well svg") ? getComputedStyle(root.querySelector(".po-history-toggle .po-icon-well svg")).color : "" });
  }
  function readDisclosure() { return disclosureSnapshot(card.shadowRoot); }
  function clickDisclosure() { const t = card.shadowRoot.querySelector(".po-history-toggle"); if (t) t.click(); }
  async function prepareRuntimeKeyboard(profileName, scenarioName, width) {
    applyProfile(profileName);
    await renderCardScenario(profileName, scenarioName, width);
    const toggle = card.shadowRoot.querySelector(".po-runtime-toggle");
    if (!toggle) throw new Error("runtime toggle missing");
    toggle.focus();
    await frames();
    return runtimeSnapshot(card.shadowRoot);
  }
  function readRuntime() { return runtimeSnapshot(card.shadowRoot); }
  function clickRuntimeToggle() { const t = card.shadowRoot.querySelector(".po-runtime-toggle"); if (t) t.click(); }
  let layoutKeyboardEditor = null;
  function layoutKeyboardState() {
    const editor = layoutKeyboardEditor;
    const root = editor.shadowRoot;
    const active = root.activeElement;
    const cs = active ? getComputedStyle(active) : null;
    const rows = editorSnapshot(editor).layoutRows;
    return {
      config: editor.getConfig(),
      rows,
      disabledFirstUp: rows[0] ? rows[0].upDisabled : null,
      disabledLastDown: rows[rows.length - 1] ? rows[rows.length - 1].downDisabled : null,
      active: active ? {
        tag: active.tagName.toLowerCase(),
        focusKey: active.dataset ? active.dataset.focusKey || "" : "",
        ariaLabel: active.getAttribute ? active.getAttribute("aria-label") || "" : "",
        text: textOf(active),
        disabled: Boolean(active.disabled),
        focusVisible: typeof active.matches === "function" ? active.matches(":focus-visible") : false,
        outlineStyle: cs ? cs.outlineStyle : "",
        outlineWidth: cs ? cs.outlineWidth : "",
        outlineOffset: cs ? cs.outlineOffset : "",
        outlineColor: cs ? cs.outlineColor : "",
      } : null,
    };
  }
  async function prepareLayoutKeyboard(profileName, width) {
    if (layoutKeyboardEditor) {
      layoutKeyboardEditor._clearEditorTimers();
      editorStage.innerHTML = "";
      layoutKeyboardEditor = null;
    }
    applyProfile(profileName || "halcyon-modern-dark");
    const editor = await createEditor(editorBaseConfig, width || 390);
    editor._clearEditorTimers();
    layoutKeyboardEditor = editor;
    const visibility = editor.shadowRoot.querySelector('[data-layout-visible="availability"]');
    if (!visibility) throw new Error("layout keyboard visibility button missing");
    visibility.focus();
    await frames();
    return layoutKeyboardState();
  }
  async function focusLayoutControl(selector) {
    if (!layoutKeyboardEditor) throw new Error("layout keyboard editor missing");
    const target = layoutKeyboardEditor.shadowRoot.querySelector(selector);
    if (!target) throw new Error(`layout keyboard control missing ${selector}`);
    target.focus();
    await frames();
    return layoutKeyboardState();
  }
  function readLayoutKeyboardState() { return layoutKeyboardState(); }
  function readReducedMotionRule() {
    const style = card.shadowRoot.querySelector("style");
    const text = style ? style.textContent : "";
    return {
      matches: window.matchMedia("(prefers-reduced-motion: reduce)").matches,
      hasReduceRule: /@media\s*\(prefers-reduced-motion:\s*reduce\)[\s\S]*?\.po-history-chevron,\s*\.po-runtime-toggle-icon\s*\{[^}]*transition:\s*none\s*!important/.test(text),
      hasEditorReduceRule: /@media\s*\(prefers-reduced-motion:\s*reduce\)[\s\S]*?\.po-btn\s*\{[^}]*transition:\s*none\s*!important/.test(text),
      hasRuntimeReduceRule: /@media\s*\(prefers-reduced-motion:\s*reduce\)[\s\S]*?\.po-runtime-toggle-icon\s*\{[^}]*transition:\s*none\s*!important/.test(text),
      hasRuntimeMotionRule: /@media\s*\(prefers-reduced-motion:\s*no-preference\)[\s\S]*?\.po-runtime-toggle-icon\s*\{[^}]*transition:\s*transform/.test(text),
      hasRingReduceRule: /@media\s*\(prefers-reduced-motion:\s*reduce\)[\s\S]*?\.po-ring-arc\s*\{[^}]*transition:\s*none\s*!important/.test(text),
      hasAvailabilityReduceRule: /@media\s*\(prefers-reduced-motion:\s*reduce\)[\s\S]*?\.po-availability-caption\s*\{[^}]*transition:\s*none\s*!important/.test(text),
      hasRingMotionRule: /@media\s*\(prefers-reduced-motion:\s*no-preference\)[\s\S]*?\.po-ring-arc\s*\{[^}]*transition:\s*stroke-dashoffset/.test(text),
      hasDialogReduceRule: /@media\s*\(prefers-reduced-motion:\s*reduce\)[\s\S]*?\.po-dialog\[open\]\s*\{[^}]*animation:\s*none\s*!important/.test(text),
      hasDialogMotionRule: /@media\s*\(prefers-reduced-motion:\s*no-preference\)[\s\S]*?\.po-dialog\[open\]\s*\{[^}]*animation:\s*po-dialog-in/.test(text),
    };
  }

  // -------------------------------------------------------------------------
  // Screenshot preparation (real browser captures, no image manipulation)
  // -------------------------------------------------------------------------
  let screenshotAuxCards = [];
  async function prepareScreenshot(spec) {
    try {
      if (card.shadowRoot && card.shadowRoot.activeElement && typeof card.shadowRoot.activeElement.blur === "function") card.shadowRoot.activeElement.blur();
      if (document.activeElement && typeof document.activeElement.blur === "function") document.activeElement.blur();
    } catch (error) {}
    for (const auxCard of screenshotAuxCards) {
      try {
        auxCard._clearRuntimeTimers();
        auxCard.disconnectedCallback();
      } catch (error) {}
    }
    screenshotAuxCards = [];
    document.querySelectorAll('[data-po-test-aux]').forEach((node) => node.remove());
    document.body.style.padding = spec.padding || "20px 20px";
    document.documentElement.style.backgroundColor = "";
    if (spec.kind === "runtime-arrow-compare") {
      editorStage.style.display = "none";
      editorStage.innerHTML = "";
      stage.style.display = "none";
      applyProfile(spec.profile || "halcyon-modern-dark");
      const scenarioName = spec.scenario || "runtime_ok";
      const scenario = scenarios[scenarioName];
      const wrap = document.createElement("div");
      wrap.setAttribute("data-po-test-aux", "");
      wrap.style.cssText = `display:flex;gap:24px;align-items:flex-start;justify-content:center;width:${spec.width * 2 + 24}px;max-width:100%;margin:0 auto;`;
      const cards = [];
      for (const state of ["expanded", "collapsed"]) {
        const slot = document.createElement("div");
        slot.style.cssText = `width:${spec.width}px;flex:0 0 ${spec.width}px;`;
        const compareCard = document.createElement("power-outages-card");
        slot.appendChild(compareCard);
        wrap.appendChild(slot);
        cards.push(compareCard);
      }
      document.body.appendChild(wrap);
      screenshotAuxCards = cards;
      for (const [index, compareCard] of cards.entries()) {
        const config = Object.assign({}, baseConfig, clone(scenario.config || {}), {
          title: "Czas podtrzymania",
          instance_id: `screenshot-arrow-${index === 0 ? "expanded" : "collapsed"}`,
        });
        compareCard.setConfig(config);
        compareCard.hass = cardHass(scenario);
        const runtimeConfig = compareCard._config.runtime;
        if (runtimeConfig && runtimeConfig.disabled !== true && runtimeConfig.legacy_sensor !== true && runtimeConfig.mode !== "sensor") {
          compareCard._clearRuntimeTimers();
          compareCard._runtimeRequestSeq += 1;
          compareCard._requestRuntime(compareCard._runtimeRequestSeq);
          await Promise.resolve();
          await Promise.resolve();
        }
      }
      await frames();
      const collapsedToggle = cards[1].shadowRoot.querySelector(".po-runtime-toggle");
      if (!collapsedToggle) throw new Error("runtime toggle missing for arrow comparison screenshot");
      if (collapsedToggle.getAttribute("aria-expanded") === "true") {
        collapsedToggle.click();
        await waitMs(320);
        await frames();
      }
      const isolateCss = `ha-card.po-card{background:transparent !important;border:0 !important;box-shadow:none !important;border-radius:0 !important}.po-shell{padding:0 !important}.po-head,.po-top-row{display:none !important}.po-layout{margin-top:0 !important;grid-template-columns:minmax(0,1fr) !important}.po-layout > .po-element{display:none !important}.po-layout > [data-role="battery-runtime"]{display:flex !important}`;
      for (const compareCard of cards) {
        const isolate = document.createElement("style");
        isolate.setAttribute("data-po-test-isolate", "");
        isolate.textContent = isolateCss;
        compareCard.shadowRoot.appendChild(isolate);
      }
      window.scrollTo(0, 0);
      await frames();
    } else if (spec.kind === "average-dialog") {
      if (typeof card._closeAverageDialog === "function") card._closeAverageDialog();
      editorStage.style.display = "none";
      editorStage.innerHTML = "";
      stage.style.display = "block";
      stage.style.width = `${spec.width}px`;
      stage.style.maxWidth = spec.maxWidth || "100%";
      await renderCardScenario(spec.profile, spec.scenario || "runtime_ok", spec.width);
      const trigger = card.shadowRoot.querySelector('[data-action="open-average"]');
      if (!trigger) throw new Error("average tile missing for dialog screenshot");
      trigger.click();
      await frames();
      await frames();
    } else if (spec.kind === "card") {
      editorStage.style.display = "none";
      editorStage.innerHTML = "";
      stage.style.display = "block";
      stage.style.width = `${spec.width}px`;
      stage.style.maxWidth = spec.maxWidth || "100%";
      await renderCardScenario(spec.profile, spec.scenario || "runtime_ok", spec.width);
      if (spec.isolateSelector) {
        const isolate = document.createElement("style");
        isolate.setAttribute("data-po-test-isolate", "");
        const columns = spec.isolateSelector === ".po-element--half" ? "repeat(2,minmax(0,1fr))" : "minmax(0,1fr)";
        const display = spec.isolateSelector === ".po-element--half" || spec.isolateSelector === '[data-role="battery-runtime"]' ? "flex" : "block";
        isolate.textContent = `ha-card.po-card{background:transparent !important;border:0 !important;box-shadow:none !important;border-radius:0 !important}.po-shell{padding:0 !important}.po-head,.po-top-row{display:none !important}.po-layout{margin-top:0 !important;grid-template-columns:${columns} !important}.po-layout > .po-element{display:none !important}.po-layout > ${spec.isolateSelector}{display:${display} !important}`;
        card.shadowRoot.appendChild(isolate);
        await frames();
      }
      if (spec.onlyStat) {
        const only = document.createElement("style");
        only.setAttribute("data-po-test-isolate", "");
        only.textContent = `.po-stats > .po-stat:not(.po-stat--${spec.onlyStat}){display:none !important}`
          + (spec.keepStatGrid ? "" : `.po-stats{grid-template-columns:minmax(0,1fr) !important}.po-stat--${spec.onlyStat}{grid-column:auto !important}`);
        card.shadowRoot.appendChild(only);
        await frames();
      }
      if (spec.runtimeCollapsed) {
        const toggle = card.shadowRoot.querySelector(".po-runtime-toggle");
        if (!toggle) throw new Error("runtime toggle missing for collapsed screenshot");
        toggle.click();
        await frames();
        await new Promise((resolve) => setTimeout(resolve, 320));
        await frames();
      }
      if (spec.historyCollapsed) {
        const toggle = card.shadowRoot.querySelector(".po-history-toggle");
        if (!toggle) throw new Error("history toggle missing for collapsed screenshot");
        toggle.click();
        await frames();
        await waitMs(320);
        await frames();
      }
      if (spec.clockRefresh) {
        await waitMs(1150);
        stabilizeCardTransitions();
        await frames();
      }
    } else {
      stage.style.display = "none";
      applyProfile(spec.profile || "halcyon-modern-dark");
      const config = clone(spec.config || editorBaseConfig);
      if (spec.thresholds) {
        config.notifications = config.notifications || clone(editorBaseConfig.notifications);
        config.notifications.soc_thresholds = clone(spec.thresholds);
      }
      editorCalls = [];
      const editor = await createEditor(config, spec.width || 760);
      if (spec.layoutToggle) {
        for (const id of spec.layoutToggle) {
          const toggle = editor.shadowRoot.querySelector(`[data-layout-visible="${id}"]`);
          if (toggle) {
            toggle.click();
            await frames();
            await frames();
          }
        }
      }
      if (spec.isolateSelector) {
        const isolate = document.createElement("style");
        isolate.textContent = `.po-editor{padding:0 !important;max-width:none !important}.po-editor > *:not(${spec.isolateSelector}){display:none !important}`;
        editor.shadowRoot.appendChild(isolate);
        window.scrollTo(0, 0);
      } else if (spec.scrollSelector) {
        const target = editor.shadowRoot.querySelector(spec.scrollSelector);
        if (target && target.scrollIntoView) target.scrollIntoView({ block: "start" });
      } else {
        window.scrollTo(0, 0);
      }
      await frames();
    }
    await frames();
    return {
      scrollHeight: Math.max(document.documentElement.scrollHeight, document.body.scrollHeight),
      innerWidth: window.innerWidth,
      innerHeight: window.innerHeight,
      scrollY: window.scrollY,
      dialog: spec.kind === "average-dialog" ? averageDialogSnapshot() : null,
    };
  }

  // -------------------------------------------------------------------------
  // 3.1.2 persistence and clock probes (real DOM/timers/localStorage)
  // -------------------------------------------------------------------------
  let clockProbe = null;
  function waitMs(ms) { return new Promise((resolve) => setTimeout(resolve, ms)); }
  function readSavedConfig() {
    try {
      const raw = window.localStorage.getItem("__po_test_saved_config__");
      return raw ? JSON.parse(raw) : null;
    } catch (error) {
      return null;
    }
  }
  function storageSnapshot() {
    const keys = [];
    const values = {};
    try {
      for (let index = 0; index < window.localStorage.length; index += 1) {
        const key = window.localStorage.key(index);
        keys.push(key);
        if (key && key.includes("power-outages-card.ui.v1.")) values[key] = window.localStorage.getItem(key);
      }
    } catch (error) {
      return { error: String(error && error.message || error), keys: [], values: {}, savedConfig: null, cardId: "", historyExpanded: null, runtimeExpanded: null, disclosure: disclosureSnapshot(card.shadowRoot), runtime: runtimeSnapshot(card.shadowRoot), timer: card._clockTimer !== null };
    }
    const saved = readSavedConfig();
    return {
      keys: keys.sort(),
      values,
      savedConfig: saved,
      cardId: card.getConfig() ? card.getConfig().instance_id : "",
      historyExpanded: card._historyExpanded,
      runtimeExpanded: card._runtimeDetailsExpanded,
      disclosure: disclosureSnapshot(card.shadowRoot),
      runtime: runtimeSnapshot(card.shadowRoot),
      timer: card._clockTimer !== null,
    };
  }
  async function renderPersistCard(profile, scenarioName, width, useSaved, configOverride) {
    applyProfile(profile || "halcyon-modern-dark");
    editorStage.style.display = "none";
    editorStage.innerHTML = "";
    stage.style.display = "block";
    stage.innerHTML = "";
    stage.appendChild(card);
    stage.style.width = `${width}px`;
    stage.style.maxWidth = "100%";
    document.body.style.padding = "20px 20px";
    window.scrollTo(0, 0);
    const scenario = scenarios[scenarioName || "runtime_ok"];
    let config;
    if (configOverride) config = clone(configOverride);
    else if (useSaved) {
      const saved = readSavedConfig();
      config = saved || Object.assign({}, baseConfig, clone(scenario.config || {}));
    } else config = Object.assign({}, baseConfig, clone(scenario.config || {}));
    clearHarnessStyles();
    card._clearRuntimeTimers();
    card._runtimeDetailsExpanded = true;
    card.setConfig(config);
    card.hass = cardHass(scenario);
    const runtime = card._config.runtime;
    if (runtime && runtime.disabled !== true && runtime.legacy_sensor !== true && runtime.mode !== "sensor") {
      card._clearRuntimeTimers();
      card._runtimeRequestSeq += 1;
      card._requestRuntime(card._runtimeRequestSeq);
      await Promise.resolve();
      await Promise.resolve();
    }
    stabilizeCardTransitions();
    await frames();
  }
  async function preparePersistencePage(profile, scenarioName, width, useSaved) {
    await renderPersistCard(profile, scenarioName, width, useSaved);
    return storageSnapshot();
  }
  async function collapseHistoryForPersistence() {
    const toggle = card.shadowRoot.querySelector(".po-history-toggle");
    if (!toggle) throw new Error("missing history toggle");
    toggle.click();
    await frames();
    return storageSnapshot();
  }
  async function toggleRuntimeForPersistence() {
    const toggle = card.shadowRoot.querySelector(".po-runtime-toggle");
    if (!toggle) throw new Error("missing runtime toggle");
    toggle.click();
    await waitMs(320);
    await frames();
    return storageSnapshot();
  }
  async function exerciseBlockedRuntimeStorage() {
    const descriptor = Object.getOwnPropertyDescriptor(window, "localStorage");
    const previous = document.body.style.padding;
    try {
      Object.defineProperty(window, "localStorage", { configurable: true, get() { throw new Error("SecurityError"); } });
      const blocked = document.createElement("power-outages-card");
      const holder = document.createElement("div");
      holder.style.width = "390px";
      holder.style.display = "none";
      holder.appendChild(blocked);
      document.body.appendChild(holder);
      const scenario = scenarios.runtime_ok;
      blocked.setConfig(Object.assign({}, baseConfig, clone(scenario.config || {}), { title: "Blocked runtime storage" }));
      blocked.hass = cardHass(scenario);
      await frames();
      blocked._clearRuntimeTimers();
      blocked._runtimeRequestSeq += 1;
      blocked._requestRuntime(blocked._runtimeRequestSeq);
      await Promise.resolve();
      await Promise.resolve();
      await frames();
      const before = runtimeSnapshot(blocked.shadowRoot);
      const toggle = blocked.shadowRoot.querySelector(".po-runtime-toggle");
      if (!toggle) throw new Error("blocked runtime toggle missing");
      toggle.click();
      await waitMs(320);
      await frames();
      const collapsed = runtimeSnapshot(blocked.shadowRoot);
      toggle.click();
      await waitMs(320);
      await frames();
      const expanded = runtimeSnapshot(blocked.shadowRoot);
      blocked._clearRuntimeTimers();
      blocked.disconnectedCallback();
      holder.remove();
      document.body.style.padding = previous;
      return { before, collapsed, expanded };
    } catch (error) {
      document.body.style.padding = previous;
      return { error: String(error && error.message || error) };
    } finally {
      if (descriptor) Object.defineProperty(window, "localStorage", descriptor);
      else delete window.localStorage;
    }
  }
  async function cycleCardView() {
    const before = {
      disclosure: disclosureSnapshot(card.shadowRoot),
      runtime: runtimeSnapshot(card.shadowRoot),
      historyExpanded: card._historyExpanded,
      runtimeExpanded: card._runtimeDetailsExpanded,
      id: card.getConfig().instance_id,
    };
    card.remove();
    await frames();
    stage.appendChild(card);
    await frames();
    await waitMs(200);
    await frames();
    return {
      before,
      after: {
        disclosure: disclosureSnapshot(card.shadowRoot),
        runtime: runtimeSnapshot(card.shadowRoot),
        historyExpanded: card._historyExpanded,
        runtimeExpanded: card._runtimeDetailsExpanded,
        id: card.getConfig().instance_id,
        timer: card._clockTimer !== null,
      },
    };
  }
  async function checkTwoPersistedInstances() {
    const saved = readSavedConfig();
    const second = document.createElement("power-outages-card");
    const holder = document.createElement("div");
    holder.style.width = "390px";
    holder.style.display = "none";
    holder.appendChild(second);
    document.body.appendChild(holder);
    const scenario = scenarios.runtime_ok;
    second.setConfig(Object.assign({}, baseConfig, clone(scenario.config || {}), { title: "Second card" }));
    second.hass = cardHass(scenario);
    const secondRuntimeConfig = second._config.runtime;
    if (secondRuntimeConfig && secondRuntimeConfig.disabled !== true && secondRuntimeConfig.legacy_sensor !== true && secondRuntimeConfig.mode !== "sensor") {
      second._clearRuntimeTimers();
      second._runtimeRequestSeq += 1;
      second._requestRuntime(second._runtimeRequestSeq);
      await Promise.resolve();
      await Promise.resolve();
    }
    await frames();
    const secondId = second.getConfig().instance_id;
    const secondExpanded = second._historyExpanded;
    const firstId = card.getConfig().instance_id;
    const firstRuntimeBefore = card._runtimeDetailsExpanded;
    const secondRuntimeBefore = second._runtimeDetailsExpanded;
    second.shadowRoot.querySelector(".po-history-toggle").click();
    await frames();
    const secondRuntimeAfterHistoryToggle = second._runtimeDetailsExpanded;
    second.shadowRoot.querySelector(".po-runtime-toggle").click();
    await frames();
    const result = {
      firstId,
      secondId,
      secondExpanded,
      secondCollapsed: second._historyExpanded,
      firstStill: card._historyExpanded,
      firstRuntimeBefore,
      secondRuntimeBefore,
      secondRuntimeAfterHistoryToggle,
      firstRuntimeAfterSecondToggle: card._runtimeDetailsExpanded,
      secondRuntimeAfterToggle: second._runtimeDetailsExpanded,
      savedId: saved ? saved.instance_id : null,
    };
    second._clearRuntimeTimers();
    second.disconnectedCallback();
    holder.remove();
    return result;
  }
  function clockSnapshot() {
    const root = card.shadowRoot;
    const clock = root.querySelector(".po-runtime-clock");
    const tile = root.querySelector('[data-role="battery-runtime"]');
    const digitsNodes = clock ? [...clock.querySelectorAll(".po-clock-digits")] : [];
    const value = digitsNodes.map((node) => node.textContent).join(":");
    const expected = window.PowerOutagesCardInternals
      ? window.PowerOutagesCardInternals.formatHms(card._remainingRuntimeSeconds())
      : null;
    return {
      clockText: value,
      clockAria: clock ? clock.getAttribute("aria-label") : "",
      tileAria: tile ? tile.getAttribute("aria-label") : "",
      expectedNow: expected,
      remaining: card._remainingRuntimeSeconds(),
      fullReplace: card._fullReplaceCount,
      domPatch: card._domPatchCount,
      clockUpdates: card._clockDomUpdateCount,
      ticks: card._clockTickCount,
      wsCalls: window.__PO_WS_CALLS__,
      seq: card._runtimeRequestSeq,
      timerActive: card._clockTimer !== null,
      timerId: card._clockTimer,
      activeTimers: intervalStats.active.size,
      createdTimers: intervalStats.created,
      clearedTimers: intervalStats.cleared,
      scrollY: Math.round(window.scrollY),
      bodyScrollHeight: document.documentElement.scrollHeight,
      sameCard: Boolean(clockProbe && root.querySelector("ha-card.po-card") === clockProbe.primaryCard),
      sameTile: Boolean(clockProbe && tile === clockProbe.tile),
      sameClock: Boolean(clockProbe && clock === clockProbe.clock),
      sameDigits: Boolean(clockProbe && clockProbe.digits.length === 3 && digitsNodes.length === 3 && clockProbe.digits.every((node, index) => node === digitsNodes[index])),
      sameHistory: Boolean(clockProbe && root.querySelector('[data-role="history"]') === clockProbe.history),
      sameAverage: Boolean(clockProbe && root.querySelector(".po-stat--average") === clockProbe.average),
      sameViewModel: Boolean(clockProbe && card._viewModel === clockProbe.viewModel),
      sameAverageDialog: Boolean(clockProbe && card._viewModel && card._viewModel.averageDialog === clockProbe.averageDialog),
      neighbor: clockProbe && clockProbe.neighbor ? {
        fullReplace: clockProbe.neighbor._fullReplaceCount,
        domPatch: clockProbe.neighbor._domPatchCount,
        clockUpdates: clockProbe.neighbor._clockDomUpdateCount,
        timerActive: clockProbe.neighbor._clockTimer !== null,
        historyExpanded: clockProbe.neighbor._historyExpanded,
      } : null,
    };
  }
  async function prepareClockProbe(profile, scenarioName, width) {
    applyProfile(profile || "halcyon-modern-dark");
    editorStage.style.display = "none";
    editorStage.innerHTML = "";
    stage.style.display = "block";
    stage.innerHTML = "";
    stage.appendChild(card);
    stage.style.width = `${width}px`;
    stage.style.maxWidth = "100%";
    document.body.style.padding = "20px 20px";
    document.body.style.minHeight = "2600px";
    const scenario = scenarios[scenarioName || "runtime_ok"];
    clearHarnessStyles();
    card._clearRuntimeTimers();
    card._runtimeDetailsExpanded = true;
    card._historyExpanded = true;
    card.setConfig(Object.assign({}, baseConfig, clone(scenario.config || {})));
    card.hass = cardHass(scenario);
    card._clearRuntimeTimers();
    card._runtimeRequestSeq += 1;
    card._requestRuntime(card._runtimeRequestSeq);
    await Promise.resolve();
    await Promise.resolve();
    stabilizeCardTransitions();
    await frames();
    window.__PO_WS_CALLS__ = 0;
    const root = card.shadowRoot;
    const neighbor = document.createElement("power-outages-card");
    const neighborHolder = document.createElement("div");
    neighborHolder.style.width = "390px";
    neighborHolder.style.display = "none";
    neighborHolder.appendChild(neighbor);
    document.body.appendChild(neighborHolder);
    neighbor.setConfig(Object.assign({}, baseConfig, { title: "Neighbour card", runtime: { disabled: true } }));
    neighbor.hass = cardHass(scenarios.healthy);
    await frames();
    clockProbe = {
      primaryCard: root.querySelector("ha-card.po-card"),
      tile: root.querySelector('[data-role="battery-runtime"]'),
      clock: root.querySelector(".po-runtime-clock"),
      digits: [...root.querySelectorAll(".po-runtime-clock .po-clock-digits")],
      history: root.querySelector('[data-role="history"]'),
      average: root.querySelector(".po-stat--average"),
      viewModel: card._viewModel,
      averageDialog: card._viewModel ? card._viewModel.averageDialog : null,
      neighbor,
      neighborHolder,
      neighborBase: {
        fullReplace: neighbor._fullReplaceCount,
        domPatch: neighbor._domPatchCount,
        clockUpdates: neighbor._clockDomUpdateCount,
        timerActive: neighbor._clockTimer !== null,
      },
      scrollY: 0,
      startedAt: performance.now(),
    };
    window.scrollTo(0, document.documentElement.scrollHeight);
    await frames();
    clockProbe.scrollY = Math.round(window.scrollY);
    return Object.assign(clockSnapshot(), { startedScrollY: clockProbe.scrollY, neighborBase: clockProbe.neighborBase, startedAt: clockProbe.startedAt });
  }
  async function waitClock(ms) {
    await waitMs(ms);
    await frames();
    return clockSnapshot();
  }
  function setDocumentHidden(hidden) {
    if (hidden) {
      Object.defineProperty(document, "visibilityState", { configurable: true, get: () => "hidden" });
      Object.defineProperty(document, "hidden", { configurable: true, get: () => true });
    } else {
      Object.defineProperty(document, "visibilityState", { configurable: true, get: () => "visible" });
      Object.defineProperty(document, "hidden", { configurable: true, get: () => false });
    }
    document.dispatchEvent(new Event("visibilitychange"));
  }
  async function setClockVisibility(hidden) {
    setDocumentHidden(hidden);
    const snap = clockSnapshot();
    await frames();
    return snap;
  }
  async function disconnectClockCard() {
    card.remove();
    await frames();
    return clockSnapshot();
  }
  async function reconnectClockCard() {
    stage.appendChild(card);
    await waitMs(260);
    await frames();
    return clockSnapshot();
  }
  async function cleanupClockProbe() {
    if (clockProbe && clockProbe.neighbor) {
      clockProbe.neighbor._clearRuntimeTimers();
      clockProbe.neighbor.disconnectedCallback();
      if (clockProbe.neighborHolder) clockProbe.neighborHolder.remove();
    }
    card._clearRuntimeTimers();
    clockProbe = null;
    try {
      delete document.visibilityState;
      delete document.hidden;
    } catch (error) { /* noop */ }
    document.body.style.minHeight = "";
    window.scrollTo(0, 0);
    return clockSnapshot();
  }
  async function editPersistedTitle(title) {
    const beforeId = card.getConfig().instance_id;
    const beforeExpanded = card._historyExpanded;
    const next = Object.assign({}, card.getConfig(), { title });
    card.setConfig(next);
    try {
      const saved = readSavedConfig();
      if (saved) {
        saved.title = title;
        window.localStorage.setItem("__po_test_saved_config__", JSON.stringify(saved));
      }
    } catch (error) { /* noop */ }
    await frames();
    return {
      beforeId,
      afterId: card.getConfig().instance_id,
      beforeExpanded,
      afterExpanded: card._historyExpanded,
      disclosure: disclosureSnapshot(card.shadowRoot),
      savedConfig: readSavedConfig(),
    };
  }
  async function preparePersistenceScreenshot(profile, scenarioName, width, useSaved) {
    await renderPersistCard(profile, scenarioName, width, useSaved);
    return { scrollHeight: Math.max(document.documentElement.scrollHeight, document.body.scrollHeight), scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth, historyExpanded: card._historyExpanded, disclosure: disclosureSnapshot(card.shadowRoot), cardId: card.getConfig() ? card.getConfig().instance_id : "" };
  }

  async function prepareAvailabilityProbe(profile, scenarioName, width) {
    await renderCardScenario(profile || "halcyon-modern-dark", scenarioName || "runtime_ok", width || 390);
    const target = card.shadowRoot.querySelector(".po-availability");
    if (target && target.scrollIntoView) target.scrollIntoView({ block: "center", inline: "nearest" });
    await frames();
    await frames();
    return availabilitySnapshot(card.shadowRoot);
  }
  function readAvailabilityProbe() { return availabilitySnapshot(card.shadowRoot); }
  function getAvailabilityHoverPoint(period, target) {
    const root = card.shadowRoot;
    if (target === "item") {
      const el = root.querySelector(`.po-availability-item[data-period="${period}"]`);
      if (!el) throw new Error(`availability item missing: ${period}`);
      const rect = el.getBoundingClientRect();
      return { x: rect.left + rect.width / 2, y: rect.top + Math.min(rect.height / 2, 24) };
    }
    const svg = root.querySelector(".po-availability-rings");
    const ring = root.querySelector(`.po-ring[data-period="${period}"] .po-ring-track`);
    if (!svg || !ring) throw new Error(`availability ring missing: ${period}`);
    const svgRect = svg.getBoundingClientRect();
    const radius = parseFloat(ring.getAttribute("r"));
    const cx = parseFloat(ring.getAttribute("cx"));
    const cy = parseFloat(ring.getAttribute("cy"));
    return {
      x: svgRect.left + ((cx + radius) / 120) * svgRect.width,
      y: svgRect.top + (cy / 120) * svgRect.height,
    };
  }
  async function focusAvailabilityItem(period) {
    const el = card.shadowRoot.querySelector(`.po-availability-item[data-period="${period}"]`);
    if (!el) throw new Error(`availability item missing: ${period}`);
    el.focus();
    await frames();
    return availabilitySnapshot(card.shadowRoot);
  }
  async function blurAvailabilityItem() {
    const active = card.shadowRoot.activeElement;
    if (active && active.blur) active.blur();
    await frames();
    return availabilitySnapshot(card.shadowRoot);
  }
  async function movePointerTo(x, y) {
    if (window.__PO_MOVE_MOUSE__) await window.__PO_MOVE_MOUSE__(x, y);
    await frames();
    return availabilitySnapshot(card.shadowRoot);
  }

  function averageDialogSnapshot() {
    const root = card.shadowRoot;
    const dialog = root.querySelector("dialog.po-average-dialog");
    const surface = dialog ? dialog.querySelector(".po-dialog-surface") : null;
    const title = dialog ? dialog.querySelector("#po-average-dialog-title") : null;
    const description = dialog ? dialog.querySelector("#po-average-dialog-description") : null;
    const closeEl = dialog ? dialog.querySelector("[data-action='close-average']") : null;
    const body = dialog ? dialog.querySelector(".po-dialog-body") : null;
    const chart = dialog ? dialog.querySelector(".po-dialog-chart") : null;
    const svg = dialog ? dialog.querySelector(".po-dialog-chart-svg") : null;
    const line = dialog ? dialog.querySelector(".po-dialog-chart-line") : null;
    const area = dialog ? dialog.querySelector(".po-dialog-chart-area") : null;
    const dots = dialog ? dialog.querySelector(".po-dialog-chart-dot") : null;
    const grid = dialog ? dialog.querySelector(".po-dialog-chart-grid") : null;
    const points = dialog ? [...dialog.querySelectorAll(".po-dialog-point")] : [];
    const trigger = root.querySelector('[data-action="open-average"]');
    const active = root.activeElement;
    const dialogStyle = dialog ? getComputedStyle(dialog) : null;
    const bodyStyle = body ? getComputedStyle(body) : null;
    const surfaceStyle = surface ? getComputedStyle(surface) : null;
    const isOpen = Boolean(dialog && dialog.open);
    const dialogRect = isOpen ? dialog.getBoundingClientRect() : null;
    const surfaceRect = isOpen && surface ? surface.getBoundingClientRect() : null;
    const bodyRect = isOpen && body ? body.getBoundingClientRect() : null;
    const overflow = [];
    if (isOpen && dialogRect) {
      for (const el of allElements(dialog)) {
        const r = el.getBoundingClientRect();
        if (r.width <= 0 || r.height <= 0) continue;
        const cs = getComputedStyle(el);
        if (cs.display === "none" || cs.visibility === "hidden") continue;
        if (r.right > dialogRect.right + 1.5 || r.left < dialogRect.left - 1.5) {
          if (overflow.length < 20) {
            overflow.push({
              cls: String(el.className || el.tagName),
              left: Math.round(r.left * 10) / 10,
              right: Math.round(r.right * 10) / 10,
              text: snippet(el),
            });
          }
        }
      }
    }
    return {
      present: Boolean(dialog),
      open: isOpen,
      id: dialog ? dialog.id : "",
      role: dialog ? dialog.getAttribute("role") : null,
      ariaModal: dialog ? dialog.getAttribute("aria-modal") : null,
      labelledby: dialog ? dialog.getAttribute("aria-labelledby") : null,
      describedby: dialog ? dialog.getAttribute("aria-describedby") : null,
      title: textOf(title),
      titleId: title ? title.id : "",
      description: textOf(description),
      descriptionId: description ? description.id : "",
      currentLabel: textOf(dialog ? dialog.querySelector(".po-dialog-current-label") : null),
      currentValue: textOf(dialog ? dialog.querySelector(".po-dialog-current-value") : null),
      countText: textOf(dialog ? dialog.querySelector(".po-dialog-count") : null),
      windowText: textOf(dialog ? dialog.querySelector(".po-dialog-window") : null),
      sectionTitle: textOf(dialog ? dialog.querySelector(".po-dialog-section-title") : null),
      chartPresent: Boolean(chart),
      chartRole: chart ? chart.getAttribute("role") : null,
      chartAriaLabel: chart ? chart.getAttribute("aria-label") : null,
      svgViewBox: svg ? svg.getAttribute("viewBox") : null,
      preserveAspectRatio: svg ? svg.getAttribute("preserveAspectRatio") : null,
      gridPresent: Boolean(grid),
      linePath: line ? line.getAttribute("d") || "" : "",
      areaPath: area ? area.getAttribute("d") || "" : "",
      dotsPath: dots ? dots.getAttribute("d") || "" : "",
      lineStroke: line ? getComputedStyle(line).stroke : "",
      lineWidth: line ? getComputedStyle(line).strokeWidth : "",
      dotStroke: dots ? getComputedStyle(dots).stroke : "",
      areaFill: area ? getComputedStyle(area).fill : "",
      xLabels: dialog ? [...dialog.querySelectorAll(".po-dialog-chart-x-label")].map(textOf) : [],
      yLabels: dialog ? [...dialog.querySelectorAll(".po-dialog-chart-y-label")].map(textOf) : [],
      points: points.map((el) => ({
        index: el.getAttribute("data-point-index"),
        when: textOf(el.querySelector(".po-dialog-point-when")),
        value: textOf(el.querySelector(".po-dialog-point-value")),
        sample: textOf(el.querySelector(".po-dialog-point-sample")),
        seconds: el.getAttribute("data-average-seconds"),
      })),
      emptyPresent: Boolean(dialog && dialog.querySelector(".po-dialog-chart-empty")),
      noteText: textOf(dialog ? dialog.querySelector(".po-dialog-note") : null),
      closePresent: Boolean(closeEl),
      closeAriaLabel: closeEl ? closeEl.getAttribute("aria-label") : null,
      closeFocused: Boolean(active && closeEl && active === closeEl),
      activeTag: active ? active.tagName.toLowerCase() : "",
      activeAction: active && active.getAttribute ? active.getAttribute("data-action") : null,
      activeInsideDialog: Boolean(active && dialog && dialog.contains(active)),
      triggerFocused: Boolean(active && trigger && active === trigger),
      triggerTag: trigger ? trigger.tagName.toLowerCase() : null,
      triggerAriaLabel: trigger ? trigger.getAttribute("aria-label") : null,
      dialogRect,
      surfaceRect,
      bodyRect,
      surfaceScrollWidth: surface ? surface.scrollWidth : null,
      surfaceClientWidth: surface ? surface.clientWidth : null,
      bodyScrollWidth: body ? body.scrollWidth : null,
      bodyClientWidth: body ? body.clientWidth : null,
      bodyScrollHeight: body ? body.scrollHeight : null,
      bodyClientHeight: body ? body.clientHeight : null,
      dialogBackground: dialogStyle ? dialogStyle.backgroundColor : "",
      dialogColor: dialogStyle ? dialogStyle.color : "",
      dialogBorderColor: dialogStyle ? dialogStyle.borderTopColor : "",
      dialogRadius: dialogStyle ? dialogStyle.borderTopLeftRadius : "",
      dialogShadow: dialogStyle ? dialogStyle.boxShadow : "",
      surfaceRadius: surfaceStyle ? surfaceStyle.borderTopLeftRadius : "",
      bodyOverflowY: bodyStyle ? bodyStyle.overflowY : "",
      overflow,
      viewport: { width: window.innerWidth, height: window.innerHeight },
    };
  }
  async function prepareAverageDialog(profileName, scenarioName, width) {
    await renderCardScenario(profileName || "halcyon-modern-dark", scenarioName || "runtime_ok", width || 390);
    const trigger = card.shadowRoot.querySelector('[data-action="open-average"]');
    if (!trigger) throw new Error("average trigger missing");
    if (trigger.scrollIntoView) trigger.scrollIntoView({ block: "center", inline: "nearest" });
    await frames();
    trigger.focus();
    await frames();
    const rect = trigger.getBoundingClientRect();
    return {
      triggerPoint: {
        x: rect.left + rect.width / 2,
        y: rect.top + rect.height / 2,
        width: rect.width,
        height: rect.height,
      },
      trigger: averageDialogSnapshot(),
      scrollHeight: document.documentElement.scrollHeight,
      innerWidth: window.innerWidth,
      innerHeight: window.innerHeight,
    };
  }
  function readAverageDialog() {
    return averageDialogSnapshot();
  }
  async function focusAverageTrigger() {
    const trigger = card.shadowRoot.querySelector('[data-action="open-average"]');
    if (!trigger) throw new Error("average trigger missing");
    trigger.focus();
    await frames();
    return averageDialogSnapshot();
  }
  function getAverageDialogClosePoint() {
    const closeEl = card.shadowRoot.querySelector("dialog.po-average-dialog [data-action='close-average']");
    if (!closeEl) throw new Error("average dialog close button missing");
    const r = closeEl.getBoundingClientRect();
    return { x: r.left + r.width / 2, y: r.top + r.height / 2 };
  }
  async function closeAverageDialogWithButton() {
    const closeEl = card.shadowRoot.querySelector("dialog.po-average-dialog [data-action='close-average']");
    if (!closeEl) throw new Error("average dialog close button missing");
    closeEl.click();
    await frames();
    await frames();
    return averageDialogSnapshot();
  }

  window.__PO_TEST_HOOK__ = {
    prepareDisclosure,
    prepareAverageDialog,
    readAverageDialog,
    focusAverageTrigger,
    getAverageDialogClosePoint,
    closeAverageDialogWithButton,
    readDisclosure,
    clickDisclosure,
    prepareRuntimeKeyboard,
    readRuntime,
    clickRuntimeToggle,
    prepareLayoutKeyboard,
    focusLayoutControl,
    readLayoutKeyboardState,
    readReducedMotionRule,
    prepareScreenshot,
    preparePersistencePage,
    prepareAvailabilityProbe,
    readAvailabilityProbe,
    getAvailabilityHoverPoint,
    focusAvailabilityItem,
    blurAvailabilityItem,
    collapseHistoryForPersistence,
    toggleRuntimeForPersistence,
    exerciseBlockedRuntimeStorage,
    cycleCardView,
    checkTwoPersistedInstances,
    preparePersistenceScreenshot,
    editPersistedTitle,
    prepareClockProbe,
    waitClock,
    setClockVisibility,
    disconnectClockCard,
    reconnectClockCard,
    cleanupClockProbe,
    async prepHover(profileName, scenarioName, width, selector) {
      applyProfile(profileName);
      await renderCardScenario(profileName, scenarioName, width);
      const el = card.shadowRoot.querySelector(selector);
      if (!el) return { error: `missing ${selector}` };
      el.scrollIntoView({ block: "center" });
      const r = el.getBoundingClientRect();
      const read = () => ({ backgroundColor: getComputedStyle(el).backgroundColor, color: getComputedStyle(el).color, boxShadow: getComputedStyle(el).boxShadow, backgroundImage: getComputedStyle(el).backgroundImage });
      return { x: r.left + r.width / 2, y: r.top + r.height / 2, before: read() };
    },
    readHover(selector) {
      const el = card.shadowRoot.querySelector(selector);
      if (!el) return { error: `missing ${selector}` };
      return { after: { backgroundColor: getComputedStyle(el).backgroundColor, color: getComputedStyle(el).color, boxShadow: getComputedStyle(el).boxShadow, backgroundImage: getComputedStyle(el).backgroundImage } };
    },
  };

  function measureEditor(editor, width) {
    const root = editor.shadowRoot;
    const editorRect = root.querySelector(".po-editor").getBoundingClientRect();
    const overflow = [];
    const clipped = [];
    for (const el of allElements(root)) {
      const r = el.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) continue;
      const cs = getComputedStyle(el);
      if (cs.display === "none" || cs.visibility === "hidden") continue;
      if (r.right > editorRect.right + 1.5 || r.left < editorRect.left - 1.5) {
        if (overflow.length < 20) overflow.push({ cls: String(el.className || el.tagName), left: Math.round(r.left * 10) / 10, right: Math.round(r.right * 10) / 10, text: snippet(el) });
      }
      if (["INPUT", "SELECT", "TEXTAREA", "SVG", "PATH", "OPTION", "DATALIST", "HA-ENTITY-PICKER"].includes(el.tagName)) continue;
      const hiddenX = ["hidden", "clip"].includes(cs.overflowX);
      const hiddenY = ["hidden", "clip"].includes(cs.overflowY);
      if ((hiddenX && el.scrollWidth > el.clientWidth + 1.5) || (hiddenY && el.scrollHeight > el.clientHeight + 1.5)) {
        if (clipped.length < 20) clipped.push({ cls: String(el.className || el.tagName), text: snippet(el) });
      }
    }
    return {
      width,
      editorWidth: editorRect.width,
      documentOverflow: document.documentElement.scrollWidth > window.innerWidth + 1,
      overflow,
      clipped,
      snapshot: editorSnapshot(editor),
    };
  }

  async function runTargetedChecks() {
    const layouts = [];
    for (const width of [760, 390]) {
      applyProfile("halcyon-modern-dark");
      const editor = await createEditor(editorBaseConfig, width);
      layouts.push(measureEditor(editor, width));
      editor._clearEditorTimers();
    }
    applyProfile("halcyon-modern-dark");
    const editor = await createEditor(editorBaseConfig, 760);
    const root = editor.shadowRoot;
    const before = editorSnapshot(editor);
    root.querySelector('[data-layout-visible="availability"]').click();
    await frames();
    const hidden = editorSnapshot(editor);
    root.querySelector('[data-layout-move-up="battery_runtime"]').click();
    await frames();
    const moved = editorSnapshot(editor);
    root.querySelector('[data-layout-visible="availability"]').click();
    await frames();
    const restored = editorSnapshot(editor);
    const config = editor.getConfig();
    const reopened = await createEditor(config, 760);
    const reopenedSnapshot = editorSnapshot(reopened);
    editor._clearEditorTimers();
    reopened._clearEditorTimers();
    return {
      layouts,
      workflow: { before, hidden, moved, restored, config, reopened: reopenedSnapshot },
    };
  }

  function cardLayoutSnapshot(cardEl) {
    const root = cardEl.shadowRoot;
    const layoutEl = root.querySelector(".po-layout");
    const elements = [...root.querySelectorAll(".po-layout > .po-element")];
    return {
      orderAttr: layoutEl ? layoutEl.getAttribute("data-layout-order") || "" : "",
      roles: elements.map((el) => el.getAttribute("data-role") || ""),
      count: elements.length,
      hasRuntime: Boolean(root.querySelector('[data-role="battery-runtime"]')),
      hasHistory: Boolean(root.querySelector('[data-role="history"]')),
      hasAvailability: Boolean(root.querySelector('[data-role="availability"]')),
      hasStatistics: Boolean(root.querySelector('[data-role="statistics"]')),
      config: cardEl.getConfig(),
    };
  }

  async function attachLayoutPreview(editor, profile) {
    applyProfile(profile);
    const holder = document.createElement("div");
    holder.setAttribute("data-layout-preview-holder", "");
    holder.style.cssText = "display:none;width:640px;max-width:100%;";
    const preview = document.createElement("power-outages-card");
    preview.setAttribute("data-layout-preview-card", "");
    holder.appendChild(preview);
    document.body.appendChild(holder);
    const scenario = scenarios.runtime_ok;
    preview.setConfig(clone(editor.getConfig()));
    preview.hass = cardHass(scenario);
    preview._clearRuntimeTimers();
    preview._runtimeRequestSeq += 1;
    preview._requestRuntime(preview._runtimeRequestSeq);
    await Promise.resolve();
    await Promise.resolve();
    await frames();
    let updates = 0;
    editor.addEventListener("config-changed", (event) => {
      updates += 1;
      preview._clearRuntimeTimers();
      preview.setConfig(clone(event.detail.config));
      preview.hass = cardHass(scenario);
    });
    return { preview, holder, updates: () => updates };
  }

  function layoutDragEvent(type, dataTransfer, clientY) {
    try {
      return new DragEvent(type, { bubbles: true, cancelable: true, dataTransfer, clientY });
    } catch (error) {
      const event = new Event(type, { bubbles: true, cancelable: true });
      try {
        Object.defineProperty(event, "dataTransfer", { value: dataTransfer });
        Object.defineProperty(event, "clientY", { value: clientY });
      } catch (inner) {}
      return event;
    }
  }

  function layoutFocusSnapshot(editor, selector) {
    const el = editor.shadowRoot.querySelector(selector);
    if (!el) return { error: `missing ${selector}` };
    el.focus();
    const cs = getComputedStyle(el);
    return {
      selector,
      focused: editor.shadowRoot.activeElement === el,
      focusVisible: typeof el.matches === "function" ? el.matches(":focus-visible") : false,
      outlineStyle: cs.outlineStyle,
      outlineWidth: cs.outlineWidth,
      outlineOffset: cs.outlineOffset,
      outlineColor: cs.outlineColor,
      color: cs.color,
      backgroundColor: cs.backgroundColor,
    };
  }

  function layoutEditorVisualSnapshot(editor, profile, width) {
    const root = editor.shadowRoot;
    const inner = root.querySelector(".po-editor");
    const innerRect = inner ? inner.getBoundingClientRect() : editor.getBoundingClientRect();
    const overflow = [];
    const clipped = [];
    for (const el of allElements(root)) {
      const r = el.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) continue;
      const cs = getComputedStyle(el);
      if (cs.display === "none" || cs.visibility === "hidden") continue;
      if (r.right > innerRect.right + 1.5 || r.left < innerRect.left - 1.5) {
        if (overflow.length < 20) overflow.push({ cls: String(el.className || el.tagName), left: Math.round(r.left * 10) / 10, right: Math.round(r.right * 10) / 10, text: snippet(el) });
      }
      if (["INPUT", "SELECT", "TEXTAREA", "SVG", "PATH", "OPTION", "DATALIST", "HA-ENTITY-PICKER"].includes(el.tagName)) continue;
      const hiddenX = ["hidden", "clip"].includes(cs.overflowX);
      const hiddenY = ["hidden", "clip"].includes(cs.overflowY);
      if ((hiddenX && el.scrollWidth > el.clientWidth + 1.5) || (hiddenY && el.scrollHeight > el.clientHeight + 1.5)) {
        if (clipped.length < 20) clipped.push({ cls: String(el.className || el.tagName), text: snippet(el) });
      }
    }
    const rows = [...root.querySelectorAll(".po-layout-editor-row")];
    const firstRow = rows[0];
    const firstUpDisabled = rows[0] ? rows[0].querySelector("[data-layout-move-up]") : null;
    const disabledStyle = firstUpDisabled ? getComputedStyle(firstUpDisabled) : null;
    const firstVisibility = rows[0] ? rows[0].querySelector("[data-layout-visible]") : null;
    const visibilityStyle = firstVisibility ? getComputedStyle(firstVisibility) : null;
    const firstDown = rows[0] ? rows[0].querySelector("[data-layout-move-down]") : null;
    const moveStyle = firstDown ? getComputedStyle(firstDown) : null;
    const firstHandle = rows[0] ? rows[0].querySelector("[data-layout-drag-handle]") : null;
    const handleStyle = firstHandle ? getComputedStyle(firstHandle) : null;
    const visibilityFocus = layoutFocusSnapshot(editor, '[data-layout-visible="power_source"]');
    const moveFocus = layoutFocusSnapshot(editor, '[data-layout-move-down="power_source"]');
    if (editor.shadowRoot.activeElement && typeof editor.shadowRoot.activeElement.blur === "function") editor.shadowRoot.activeElement.blur();
    return {
      profile,
      width,
      editorWidth: innerRect.width,
      hostWidth: editor.getBoundingClientRect().width,
      stageWidth: editorStage.getBoundingClientRect().width,
      overflow,
      clipped,
      documentOverflow: document.documentElement.scrollWidth > window.innerWidth + 1,
      snapshot: editorSnapshot(editor),
      visibilityFocus,
      moveFocus,
      styles: {
        rowGrid: firstRow ? getComputedStyle(firstRow).gridTemplateColumns : "",
        rowGap: firstRow ? getComputedStyle(firstRow).gap : "",
        handleCursor: handleStyle ? handleStyle.cursor : "",
        handleUserSelect: handleStyle ? handleStyle.userSelect || handleStyle.webkitUserSelect : "",
        handleWidth: handleStyle ? handleStyle.width : "",
        handleHeight: handleStyle ? handleStyle.height : "",
        visibilityColor: visibilityStyle ? visibilityStyle.color : "",
        visibilityBackground: visibilityStyle ? visibilityStyle.backgroundColor : "",
        visibilityRadius: visibilityStyle ? visibilityStyle.borderRadius : "",
        visibilityMinHeight: visibilityStyle ? visibilityStyle.minHeight : "",
        moveColor: moveStyle ? moveStyle.color : "",
        moveBackground: moveStyle ? moveStyle.backgroundColor : "",
        moveWidth: moveStyle ? moveStyle.width : "",
        moveHeight: moveStyle ? moveStyle.height : "",
        moveRadius: moveStyle ? moveStyle.borderRadius : "",
        disabledColor: disabledStyle ? disabledStyle.color : "",
        disabledOpacity: disabledStyle ? disabledStyle.opacity : "",
        disabledCursor: disabledStyle ? disabledStyle.cursor : "",
      },
    };
  }

  async function runLayoutEditorWorkflow() {
    applyProfile("halcyon-modern-dark");
    const editor = await createEditor(editorBaseConfig, 760);
    editor._clearEditorTimers();
    const previewCtx = await attachLayoutPreview(editor, "halcyon-modern-dark");
    const preview = previewCtx.preview;
    const snap = () => ({
      config: editor.getConfig(),
      rows: editorSnapshot(editor).layoutRows,
      preview: cardLayoutSnapshot(preview),
      previewUpdates: previewCtx.updates(),
    });
    const click = async (selector) => {
      const el = editor.shadowRoot.querySelector(selector);
      if (!el) throw new Error(`missing layout control ${selector}`);
      el.click();
      await frames();
      await frames();
      return snap();
    };
    const drag = async (sourceId, targetId, position) => {
      const handle = editor.shadowRoot.querySelector(`[data-layout-drag-handle="${sourceId}"]`);
      const targetRow = editor.shadowRoot.querySelector(`.po-layout-editor-row[data-layout-row="${targetId}"]`);
      if (!handle || !targetRow) throw new Error(`missing drag elements ${sourceId}->${targetId}`);
      const sourceRow = editor.shadowRoot.querySelector(`.po-layout-editor-row[data-layout-row="${sourceId}"]`);
      const rect = targetRow.getBoundingClientRect();
      const clientY = position === "after" ? rect.top + rect.height * 0.8 : rect.top + rect.height * 0.2;
      const dataTransfer = typeof DataTransfer === "function" ? new DataTransfer() : { data: {}, setData(type, value) { this.data[type] = value; }, getData(type) { return this.data[type] || ""; } };
      const startEvent = layoutDragEvent("dragstart", dataTransfer, rect.top);
      handle.dispatchEvent(startEvent);
      await frames();
      const dragging = {
        rowClass: sourceRow.className,
        opacity: getComputedStyle(sourceRow).opacity,
        dataTransferId: dataTransfer.getData ? dataTransfer.getData("text/plain") : "",
        editorDraggingId: editor._layoutDraggingId,
      };
      targetRow.dispatchEvent(layoutDragEvent("dragenter", dataTransfer, clientY));
      const overEvent = layoutDragEvent("dragover", dataTransfer, clientY);
      targetRow.dispatchEvent(overEvent);
      await frames();
      const over = {
        prevented: overEvent.defaultPrevented,
        dropPosition: targetRow.getAttribute("data-drop-position") || "",
        className: targetRow.className,
        boxShadow: getComputedStyle(targetRow).boxShadow,
        dropTarget: editor._layoutDropTarget ? { id: editor._layoutDropTarget.id, position: editor._layoutDropTarget.position } : null,
        dataTransferEffect: dataTransfer.dropEffect || "",
      };
      const dropEvent = layoutDragEvent("drop", dataTransfer, clientY);
      targetRow.dispatchEvent(dropEvent);
      await frames();
      await frames();
      const activeRows = [...editor.shadowRoot.querySelectorAll(".po-layout-editor-row")];
      const after = {
        dropPrevented: dropEvent.defaultPrevented,
        draggingId: editor._layoutDraggingId,
        dropTarget: editor._layoutDropTarget,
        draggingRows: activeRows.filter((r) => r.classList.contains("po-layout-editor-row--dragging")).length,
        dropRows: activeRows.filter((r) => r.classList.contains("po-layout-editor-row--drop-before") || r.classList.contains("po-layout-editor-row--drop-after") || r.getAttribute("data-drop-position")).length,
        dropPositionAttrs: activeRows.filter((r) => r.getAttribute("data-drop-position")).length,
      };
      return { dragging, over, after, state: snap() };
    };

    const initial = snap();
    const hiddenAvailability = await click('[data-layout-visible="availability"]');
    const shownAvailability = await click('[data-layout-visible="availability"]');
    const movedUp = await click('[data-layout-move-up="statistics"]');
    const movedDown = await click('[data-layout-move-down="statistics"]');
    const boundaryUp = await click('[data-layout-move-up="power_source"]');
    const boundaryDown = await click('[data-layout-move-down="statistics"]');
    const hiddenHistory = await click('[data-layout-visible="history"]');
    const shownHistory = await click('[data-layout-visible="history"]');
    const hiddenRuntime = await click('[data-layout-visible="battery_runtime"]');
    const dragHiddenToStart = await drag("battery_runtime", "power_source", "before");
    const dragToEnd = await drag("outage_status", "statistics", "after");
    const dragBetween = await drag("availability", "history", "before");
    const shownRuntimeAfterDrag = await click('[data-layout-visible="battery_runtime"]');
    const savedConfig = editor.getConfig();

    const reopened = await createEditor(savedConfig, 760);
    const reopenedSnapshot = editorSnapshot(reopened);
    reopened._clearEditorTimers();
    const realHolder = document.createElement("div");
    realHolder.setAttribute("data-layout-real-holder", "");
    realHolder.style.cssText = "display:none;width:640px;max-width:100%;";
    const realCard = document.createElement("power-outages-card");
    realHolder.appendChild(realCard);
    document.body.appendChild(realHolder);
    realCard.setConfig(clone(savedConfig));
    realCard.hass = cardHass(scenarios.runtime_ok);
    realCard._clearRuntimeTimers();
    realCard._runtimeRequestSeq += 1;
    realCard._requestRuntime(realCard._runtimeRequestSeq);
    await Promise.resolve();
    await Promise.resolve();
    await frames();
    const real = cardLayoutSnapshot(realCard);
    realCard._clearRuntimeTimers();
    realCard.disconnectedCallback();
    realHolder.remove();
    preview._clearRuntimeTimers();
    preview.disconnectedCallback();
    previewCtx.holder.remove();
    editor._clearEditorTimers();
    editorStage.innerHTML = "";
    return {
      initial,
      hiddenAvailability,
      shownAvailability,
      movedUp,
      movedDown,
      boundaryUp,
      boundaryDown,
      hiddenHistory,
      shownHistory,
      hiddenRuntime,
      dragHiddenToStart,
      dragToEnd,
      dragBetween,
      shownRuntimeAfterDrag,
      savedConfig,
      reopened: reopenedSnapshot,
      real,
    };
  }

  async function runLayoutEditorChecks() {
    const matrix = [];
    for (const profile of keyProfiles) {
      for (const width of [360, 390, 640, 1440]) {
        applyProfile(profile);
        editorStage.innerHTML = "";
        const editor = await createEditor(editorBaseConfig, width);
        matrix.push(layoutEditorVisualSnapshot(editor, profile, width));
        editor._clearEditorTimers();
        editorStage.innerHTML = "";
      }
    }
    const workflow = await runLayoutEditorWorkflow();
    return { matrix, workflow };
  }

  async function runRuntimeDetailChecks() {
    const results = [];
    for (const profile of keyProfiles) {
      for (const width of [390, 640, 1440]) {
        await renderCardScenario(profile, "runtime_ok", width);
        card._clearRuntimeTimers();
        const root = card.shadowRoot;
        const toggle = root.querySelector(".po-runtime-toggle");
        if (!toggle) {
          results.push({ profile, width, error: "missing runtime toggle" });
          continue;
        }
        toggle.focus();
        await frames();
        const before = runtimeSnapshot(root);
        const historyBefore = disclosureSnapshot(root);
        const seqBefore = card._runtimeRequestSeq;
        const detailsNode = root.querySelector("#po-runtime-details");
        const tileNode = root.querySelector('[data-role="battery-runtime"]');
        toggle.click();
        await frames();
        await new Promise((resolve) => setTimeout(resolve, 320));
        await frames();
        const collapsed = runtimeSnapshot(root);
        const sameNodes = root.querySelector("#po-runtime-details") === detailsNode
          && root.querySelector('[data-role="battery-runtime"]') === tileNode
          && root.querySelector(".po-runtime-toggle") === toggle;
        const seqAfterCollapse = card._runtimeRequestSeq;
        card._render();
        await frames();
        const stateAfterRerender = card._runtimeDetailsExpanded;
        const afterRerenderCollapsed = runtimeSnapshot(root);
        const rerenderToggle = root.querySelector(".po-runtime-toggle");
        rerenderToggle.focus();
        rerenderToggle.click();
        await frames();
        await new Promise((resolve) => setTimeout(resolve, 320));
        await frames();
        const expandedAgain = runtimeSnapshot(root);
        results.push({
          profile,
          width,
          before,
          historyBefore,
          collapsed,
          afterRerenderCollapsed,
          expandedAgain,
          sameNodes,
          seqBefore,
          seqAfterCollapse,
          seqAfterExpand: card._runtimeRequestSeq,
          detailsStateAfterRerender: stateAfterRerender,
          detailsStateAfterExpand: card._runtimeDetailsExpanded,
        });
      }
    }
    return results;
  }

  async function run() {
    const options = window.__PO_RUN_OPTIONS__ || {};
    if (options.mode === "targeted") {
      const records = [];
      const targetedProfiles = options.profiles || keyProfiles;
      const targetedScenarios = options.scenarios || ["runtime_ok", "active_outage"];
      const targetedWidths = options.widths || [390, 1440];
      for (const profile of targetedProfiles) {
        for (const width of targetedWidths) {
          for (const scenario of targetedScenarios) {
            await renderCardScenario(profile, scenario, width);
            records.push(collectCardMetrics(profile, scenario, width));
          }
        }
      }
      const targetedEditor = await runTargetedChecks();
      const layoutEditor = await runLayoutEditorChecks();
      const runtimeDetails = await runRuntimeDetailChecks();
      return { records, targetedEditor, layoutEditor, runtimeDetails, reducedMotionRule: readReducedMotionRule(), errors };
    }
    const records = [];
    const scenarioNames = Object.keys(scenarios);
    for (const profile of Object.keys(profiles)) {
      for (const width of coreWidths) {
        for (const scenario of scenarioNames) {
          await renderCardScenario(profile, scenario, width);
          records.push(collectCardMetrics(profile, scenario, width));
        }
      }
    }
    for (const profile of keyProfiles) {
      for (const width of responsiveWidths) {
        for (const scenario of scenarioNames) {
          await renderCardScenario(profile, scenario, width);
          records.push(collectCardMetrics(profile, scenario, width));
        }
      }
    }
    const editorLayouts = await runEditorLayouts();
    editorCalls = [];
    const editorWorkflow = await runEditorWorkflow();
    const reducedMotionRule = readReducedMotionRule();
    return { records, editorLayouts, editorWorkflow, reducedMotionRule, errors };
  }

  window.addEventListener("load", async () => {
    if (new URLSearchParams(window.location.search).get("mode") === "persist") {
      window.__PO_PERSIST_READY__ = true;
      return;
    }
    try {
      const result = await run();
      await fetch("/metrics", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(result) });
    } catch (error) {
      await fetch("/metrics", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ fatal: String(error && error.stack || error) }) });
    }
  });
})();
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
        self.sock.settimeout(180)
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


def _unwrap_marionette(response):
    return (
        response.get("value", response)
        if isinstance(response, dict) and "value" in response
        else response
    )


def _read_disclosure(client) -> dict:
    return (
        _unwrap_marionette(
            client.call(
                "WebDriver:ExecuteScript",
                {"script": "return window.__PO_TEST_HOOK__.readDisclosure();", "args": []},
            )
        )
        or {}
    )


def _exercise_runtime_keyboard(client, profile: str, width: int) -> dict:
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
    prepared = _execute_async_hook(client, "prepareRuntimeKeyboard", [profile, "runtime_ok", width])
    if not isinstance(prepared, dict) or "error" in prepared:
        return {
            "error": prepared.get("error") if isinstance(prepared, dict) else "invalid preparation"
        }
    result = {"before": prepared}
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
        time.sleep(0.32)
        result[f"after{key}"] = _unwrap_marionette(
            client.call(
                "WebDriver:ExecuteScript",
                {"script": "return window.__PO_TEST_HOOK__.readRuntime();", "args": []},
            )
        )
    for suffix in ("afterClickCollapse", "afterClickExpand"):
        client.call(
            "WebDriver:ExecuteScript",
            {"script": "return window.__PO_TEST_HOOK__.clickRuntimeToggle();", "args": []},
        )
        time.sleep(0.32)
        result[suffix] = _unwrap_marionette(
            client.call(
                "WebDriver:ExecuteScript",
                {"script": "return window.__PO_TEST_HOOK__.readRuntime();", "args": []},
            )
        )
    return result


def _exercise_layout_keyboard(client) -> dict:
    client.call("WebDriver:SetWindowRect", {"width": 500, "height": 1000})
    prepared = _execute_async_hook(client, "prepareLayoutKeyboard", ["halcyon-modern-dark", 390])
    if "error" in prepared:
        return prepared
    result = {"prepared": prepared}

    def press(key: str) -> dict:
        _press_key(client, key)
        time.sleep(0.08)
        return _execute_async_hook(client, "readLayoutKeyboardState", [])

    result["visibilityHiddenByEnter"] = press("\ue007")
    result["visibilityShownBySpace"] = press("\ue00d")
    focused_move = _execute_async_hook(
        client, "focusLayoutControl", ['[data-layout-move-down="power_source"]']
    )
    result["focusedMoveDown"] = focused_move
    result["movedDownByEnter"] = press("\ue007")
    result["movedDownBySpace"] = press("\ue00d")
    focused_availability = _execute_async_hook(
        client, "focusLayoutControl", ['[data-layout-move-down="availability"]']
    )
    result["focusedAvailabilityDown"] = focused_availability
    result["movedToLastByEnter"] = press("\ue007")
    result["movedBackBySpace"] = press("\ue00d")
    return result


def _exercise_disclosure(client, profile: str, width: int) -> dict:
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
    prepared = (
        _unwrap_marionette(
            client.call(
                "WebDriver:ExecuteAsyncScript",
                {
                    "script": "const done = arguments[arguments.length - 1];window.__PO_TEST_HOOK__.prepareDisclosure(arguments[0], arguments[1], arguments[2]).then(done, (error) => done({error: String(error)}));",
                    "args": [profile, "healthy", width],
                },
            )
        )
        or {}
    )
    if "error" in prepared:
        return {"error": prepared["error"]}
    result = {"before": prepared}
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
        time.sleep(0.32)
        result[f"after{key}"] = _read_disclosure(client)
    client.call(
        "WebDriver:ExecuteScript",
        {"script": "return window.__PO_TEST_HOOK__.clickDisclosure();", "args": []},
    )
    time.sleep(0.32)
    result["afterClickCollapse"] = _read_disclosure(client)
    client.call(
        "WebDriver:ExecuteScript",
        {"script": "return window.__PO_TEST_HOOK__.clickDisclosure();", "args": []},
    )
    time.sleep(0.32)
    result["afterClickExpand"] = _read_disclosure(client)
    return result


def _perform_hover(client, profile: str, scenario: str, width: int, selector: str) -> dict:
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
    prep = _unwrap_marionette(
        client.call(
            "WebDriver:ExecuteAsyncScript",
            {
                "script": "const done = arguments[arguments.length - 1];window.__PO_TEST_HOOK__.prepHover(arguments[0], arguments[1], arguments[2], arguments[3]).then(done, (error) => done({error: String(error)}));",
                "args": [profile, scenario, width, selector],
            },
        )
    )
    if not isinstance(prep, dict) or "error" in prep:
        return prep if isinstance(prep, dict) else {"error": "invalid hover preparation"}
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
                            "x": float(prep["x"]),
                            "y": float(prep["y"]),
                            "origin": "viewport",
                        },
                        {"type": "pause", "duration": 220},
                    ],
                }
            ]
        },
    )
    return {
        "before": prep["before"],
        **_unwrap_marionette(
            client.call(
                "WebDriver:ExecuteScript",
                {
                    "script": "return window.__PO_TEST_HOOK__.readHover(arguments[0]);",
                    "args": [selector],
                },
            )
        ),
    }


def _screenshot_specs() -> dict[str, dict]:
    base_threshold = {
        "id": "soc-reserve-20",
        "name": "Rezerwa",
        "soc": 20,
        "title": "Niski poziom baterii",
        "message": "Poziom baterii wynosi {soc}% podczas awarii. Szacowany pozostały czas: {runtime}.",
        "icon": "mdi:battery-alert",
        "priority": "high",
        "enabled": True,
    }
    many = []
    for soc, name, title, priority in (
        (80, "Ostrzeżenie", "Bateria poniżej 80%", "normal"),
        (60, "Uwaga", "Bateria poniżej 60%", "normal"),
        (40, "Niski poziom", "Bateria poniżej 40%", "high"),
        (20, "Rezerwa", "Niski poziom baterii", "high"),
        (10, "Krytyczny", "Krytyczny poziom baterii", "critical"),
    ):
        many.append(
            {
                "id": f"soc-{soc}",
                "name": name,
                "soc": soc,
                "title": title,
                "message": "Poziom baterii wynosi {soc}% podczas awarii. Szacowany pozostały czas: {runtime}.",
                "icon": "mdi:battery-alert",
                "priority": priority,
                "enabled": True,
            }
        )
    return {
        "power-outages-halcyon.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 560,
            "viewport": (760, 900),
            "full": True,
        },
        "power-outages-halcyon-light.png": {
            "kind": "card",
            "profile": "halcyon-modern-light",
            "scenario": "runtime_ok",
            "width": 560,
            "viewport": (760, 900),
            "full": True,
        },
        "power-outages-ha-default-dark.png": {
            "kind": "card",
            "profile": "ha-default-dark",
            "scenario": "runtime_ok",
            "width": 560,
            "viewport": (760, 900),
            "full": True,
        },
        "power-outages-home-assistant.png": {
            "kind": "card",
            "profile": "ha-default-light",
            "scenario": "runtime_ok",
            "width": 560,
            "viewport": (760, 900),
            "full": True,
        },
        "power-outages-runtime-editor-halcyon.png": {
            "kind": "editor",
            "profile": "halcyon-modern-dark",
            "width": 760,
            "viewport": (900, 1000),
            "full": True,
        },
        "power-outages-runtime-editor-ha-dark.png": {
            "kind": "editor",
            "profile": "ha-default-dark",
            "width": 760,
            "viewport": (900, 1000),
            "full": True,
        },
        "power-outages-runtime-editor-ha-light.png": {
            "kind": "editor",
            "profile": "ha-default-light",
            "width": 760,
            "viewport": (900, 1000),
            "full": True,
        },
        "power-outages-editor-mobile.png": {
            "kind": "editor",
            "profile": "halcyon-modern-dark",
            "width": "100%",
            "padding": "20px",
            "viewport": (430, 1000),
            "full": True,
        },
        "power-outages-soc-single.png": {
            "kind": "editor",
            "profile": "halcyon-modern-dark",
            "width": 760,
            "thresholds": [base_threshold],
            "scrollSelector": '[data-notify-card="soc"]',
            "viewport": (900, 1250),
            "full": False,
        },
        "power-outages-soc-multiple.png": {
            "kind": "editor",
            "profile": "halcyon-modern-dark",
            "width": 760,
            "thresholds": many,
            "scrollSelector": ".po-threshold-list",
            "viewport": (900, 1350),
            "full": False,
        },
        "power-outages-notifications-outage-restore.png": {
            "kind": "editor",
            "profile": "halcyon-modern-dark",
            "width": 760,
            "scrollSelector": ".po-notifications-section",
            "viewport": (900, 1250),
            "full": False,
        },
    }


def _screenshot_specs_310() -> dict[str, dict]:
    return {
        "power-outages-3.1-halcyon-dark-normal.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 560,
            "viewport": (760, 1100),
            "full": True,
        },
        "power-outages-3.1-halcyon-dark-outage.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "active_outage",
            "width": 560,
            "viewport": (760, 1100),
            "full": True,
        },
        "power-outages-3.1-halcyon-light.png": {
            "kind": "card",
            "profile": "halcyon-modern-light",
            "scenario": "runtime_ok",
            "width": 560,
            "viewport": (760, 1100),
            "full": True,
        },
        "power-outages-3.1-ha-default-dark.png": {
            "kind": "card",
            "profile": "ha-default-dark",
            "scenario": "runtime_ok",
            "width": 560,
            "viewport": (760, 1100),
            "full": True,
        },
        "power-outages-3.1-ha-default-light.png": {
            "kind": "card",
            "profile": "ha-default-light",
            "scenario": "runtime_ok",
            "width": 560,
            "viewport": (760, 1100),
            "full": True,
        },
        "power-outages-3.1-runtime-normal.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 560,
            "isolateSelector": '[data-role="battery-runtime"]',
            "viewport": (720, 360),
            "full": False,
        },
        "power-outages-3.1-runtime-outage.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "active_outage",
            "width": 560,
            "isolateSelector": '[data-role="battery-runtime"]',
            "viewport": (720, 360),
            "full": False,
        },
        "power-outages-3.1-availability-panel.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-availability-section",
            "viewport": (780, 260),
            "full": False,
        },
        "power-outages-3.1-statistics-panel.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-stats-section",
            "viewport": (780, 260),
            "full": False,
        },
        "power-outages-3.1-editor-visibility-order.png": {
            "kind": "editor",
            "profile": "halcyon-modern-dark",
            "width": 760,
            "isolateSelector": ".po-layout-section",
            "viewport": (820, 560),
            "full": False,
        },
        "power-outages-3.1-hidden-tile.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "layout_hidden",
            "width": 560,
            "viewport": (760, 1100),
            "full": True,
        },
        "power-outages-3.1-custom-order.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "layout_custom",
            "width": 560,
            "viewport": (760, 1100),
            "full": True,
        },
    }


def _screenshot_specs_311() -> dict[str, dict]:
    return {
        "power-outages-3.1.1-source-outage-tiles.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-element--half",
            "viewport": (780, 270),
            "full": False,
        },
        "power-outages-3.1.1-runtime-expanded.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 560,
            "isolateSelector": '[data-role="battery-runtime"]',
            "viewport": (720, 430),
            "full": False,
        },
        "power-outages-3.1.1-runtime-collapsed.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 560,
            "isolateSelector": '[data-role="battery-runtime"]',
            "viewport": (720, 300),
            "full": False,
            "runtimeCollapsed": True,
        },
        "power-outages-3.1.1-availability-panel.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-availability-section",
            "viewport": (780, 270),
            "full": False,
        },
        "power-outages-3.1.1-statistics-panel.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-stats-section",
            "viewport": (780, 270),
            "full": False,
        },
        "power-outages-3.1.1-halcyon-dark.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 560,
            "viewport": (760, 1250),
            "full": True,
        },
        "power-outages-3.1.1-ha-default-dark.png": {
            "kind": "card",
            "profile": "ha-default-dark",
            "scenario": "runtime_ok",
            "width": 560,
            "viewport": (760, 1250),
            "full": True,
        },
        "power-outages-3.1.1-mobile.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 390,
            "viewport": (430, 1200),
            "full": True,
        },
    }


def _screenshot_specs_312() -> dict[str, dict]:
    return {
        "power-outages-3.1.2-halcyon-dark.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 560,
            "viewport": (760, 1250),
            "full": True,
        },
        "power-outages-3.1.2-ha-default-dark.png": {
            "kind": "card",
            "profile": "ha-default-dark",
            "scenario": "runtime_ok",
            "width": 560,
            "viewport": (760, 1250),
            "full": True,
        },
        "power-outages-3.1.2-history-icon.png": {
            "kind": "card",
            "profile": "ha-default-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-history",
            "historyCollapsed": True,
            "viewport": (780, 220),
            "full": True,
        },
        "power-outages-3.1.2-history-expanded.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-history",
            "viewport": (780, 620),
            "full": True,
        },
        "power-outages-3.1.2-history-collapsed.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-history",
            "historyCollapsed": True,
            "viewport": (780, 220),
            "full": True,
        },
        "power-outages-3.1.2-availability-halcyon-dark.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-availability-section",
            "viewport": (780, 300),
            "full": True,
        },
        "power-outages-3.1.2-availability-halcyon-light.png": {
            "kind": "card",
            "profile": "halcyon-modern-light",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-availability-section",
            "viewport": (780, 300),
            "full": True,
        },
        "power-outages-3.1.2-availability-ha-default-dark.png": {
            "kind": "card",
            "profile": "ha-default-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-availability-section",
            "viewport": (780, 300),
            "full": True,
        },
        "power-outages-3.1.2-availability-ha-default-light.png": {
            "kind": "card",
            "profile": "ha-default-light",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-availability-section",
            "viewport": (780, 300),
            "full": True,
        },
        "power-outages-3.1.2-availability-mobile.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 390,
            "isolateSelector": ".po-availability-section",
            "viewport": (430, 340),
            "full": True,
        },
        "power-outages-3.1.2-mobile-clock-refresh.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 390,
            "viewport": (430, 1400),
            "full": True,
            "clockRefresh": True,
        },
    }


def _screenshot_specs_313() -> dict[str, dict]:
    return {
        "power-outages-3.1.3-halcyon-dark.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 560,
            "viewport": (760, 1250),
            "full": True,
        },
        "power-outages-3.1.3-ha-default-dark.png": {
            "kind": "card",
            "profile": "ha-default-dark",
            "scenario": "runtime_ok",
            "width": 560,
            "viewport": (760, 1250),
            "full": True,
        },
        "power-outages-3.1.3-availability-50-50.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-availability-section",
            "viewport": (780, 420),
            "full": True,
        },
        "power-outages-3.1.3-availability-rings-order.png": {
            "kind": "card",
            "profile": "halcyon-modern-light",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-availability-section",
            "viewport": (780, 420),
            "full": True,
        },
        "power-outages-3.1.3-availability-hover-today.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-availability-section",
            "hoverPeriod": "today",
            "hoverTarget": "ring",
            "viewport": (780, 420),
            "full": True,
        },
        "power-outages-3.1.3-availability-hover-month.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-availability-section",
            "hoverPeriod": "month",
            "hoverTarget": "ring",
            "viewport": (780, 420),
            "full": True,
        },
        "power-outages-3.1.3-availability-hover-year.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-availability-section",
            "hoverPeriod": "year",
            "hoverTarget": "ring",
            "viewport": (780, 420),
            "full": True,
        },
        "power-outages-3.1.3-availability-values-counts.png": {
            "kind": "card",
            "profile": "ha-default-light",
            "scenario": "runtime_ok",
            "width": 520,
            "isolateSelector": ".po-availability-section",
            "viewport": (660, 420),
            "full": True,
        },
        "power-outages-3.1.3-statistics-headers.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-stats-section",
            "viewport": (780, 300),
            "full": True,
        },
        "power-outages-3.1.3-last-outage-duration.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-stats-section",
            "onlyStat": "last",
            "viewport": (780, 320),
            "full": True,
        },
        "power-outages-3.1.3-mobile.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 390,
            "viewport": (430, 1400),
            "full": True,
        },
    }


def _screenshot_specs_314() -> dict[str, dict]:
    full_desktop = {
        "kind": "card",
        "scenario": "runtime_ok",
        "width": 560,
        "viewport": (760, 1450),
        "full": True,
    }
    full_mobile = {
        "kind": "card",
        "scenario": "runtime_ok",
        "width": 390,
        "viewport": (430, 1900),
        "full": True,
    }
    return {
        "power-outages-3.1.4-halcyon-dark.png": {**full_desktop, "profile": "halcyon-modern-dark"},
        "power-outages-3.1.4-halcyon-light.png": {
            **full_desktop,
            "profile": "halcyon-modern-light",
        },
        "power-outages-3.1.4-ha-default-dark.png": {**full_desktop, "profile": "ha-default-dark"},
        "power-outages-3.1.4-ha-default-light.png": {**full_desktop, "profile": "ha-default-light"},
        "power-outages-3.1.4-availability.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-availability-section",
            "viewport": (780, 340),
            "full": True,
        },
        "power-outages-3.1.4-availability-captions.png": {
            "kind": "card",
            "profile": "ha-default-light",
            "scenario": "runtime_ok",
            "width": 520,
            "isolateSelector": ".po-availability-section",
            "viewport": (660, 340),
            "full": True,
        },
        "power-outages-3.1.4-statistics-2plus1.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-stats-section",
            "viewport": (780, 420),
            "full": True,
        },
        "power-outages-3.1.4-statistics-2plus1-light.png": {
            "kind": "card",
            "profile": "ha-default-light",
            "scenario": "runtime_ok",
            "width": 520,
            "isolateSelector": ".po-stats-section",
            "viewport": (660, 420),
            "full": True,
        },
        "power-outages-3.1.4-mobile.png": {**full_mobile, "profile": "halcyon-modern-dark"},
        "power-outages-3.1.4-mobile-light.png": {**full_mobile, "profile": "ha-default-light"},
    }


def _screenshot_specs_315() -> dict[str, dict]:
    full_desktop = {
        "kind": "card",
        "profile": "halcyon-modern-dark",
        "scenario": "runtime_ok",
        "width": 760,
        "viewport": (860, 1500),
        "full": True,
    }
    full_mobile = {
        "kind": "card",
        "profile": "halcyon-modern-dark",
        "scenario": "runtime_ok",
        "width": 390,
        "viewport": (430, 1900),
        "full": True,
    }

    def stat_spec(stat: str, profile: str = "halcyon-modern-dark") -> dict:
        return {
            "kind": "card",
            "profile": profile,
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-stats-section",
            "onlyStat": stat,
            "keepStatGrid": True,
            "viewport": (780, 240),
            "full": True,
        }

    return {
        "power-outages-3.1.5-history-header.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-history",
            "viewport": (780, 420),
            "full": True,
        },
        "power-outages-3.1.5-history-collapsed.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-history",
            "historyCollapsed": True,
            "viewport": (780, 180),
            "full": True,
        },
        "power-outages-3.1.5-history-expanded.png": {
            "kind": "card",
            "profile": "halcyon-modern-light",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-history",
            "viewport": (780, 420),
            "full": True,
        },
        "power-outages-3.1.5-availability.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-availability-section",
            "viewport": (780, 280),
            "full": True,
        },
        "power-outages-3.1.5-availability-rings.png": {
            "kind": "card",
            "profile": "ha-default-light",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-availability-section",
            "viewport": (780, 280),
            "full": True,
        },
        "power-outages-3.1.5-last.png": stat_spec("last"),
        "power-outages-3.1.5-average-chart.png": stat_spec("average"),
        "power-outages-3.1.5-total.png": stat_spec("total", "ha-default-dark"),
        "power-outages-3.1.5-mobile.png": full_mobile,
        "power-outages-3.1.5-desktop.png": full_desktop,
        "power-outages-3.1.5-ha-default-dark.png": {**full_desktop, "profile": "ha-default-dark"},
    }


def _screenshot_specs_320() -> dict[str, dict]:
    return {
        "power-outages-3.2.0-availability-halcyon-dark.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-availability-section",
            "viewport": (780, 320),
            "full": True,
        },
        "power-outages-3.2.0-availability-halcyon-light.png": {
            "kind": "card",
            "profile": "halcyon-modern-light",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-availability-section",
            "viewport": (780, 320),
            "full": True,
        },
        "power-outages-3.2.0-availability-hover.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-availability-section",
            "hoverPeriod": "month",
            "hoverTarget": "ring",
            "viewport": (780, 320),
            "full": True,
        },
        "power-outages-3.2.0-average-tile.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-stats-section",
            "onlyStat": "average",
            "keepStatGrid": True,
            "viewport": (780, 230),
            "full": True,
        },
        "power-outages-3.2.0-average-dialog.png": {
            "kind": "average-dialog",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 760,
            "viewport": (900, 820),
        },
        "power-outages-3.2.0-average-dialog-mobile.png": {
            "kind": "average-dialog",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 360,
            "padding": "12px 12px",
            "viewport": (390, 844),
        },
        "power-outages-3.2.0-ha-default-dark.png": {
            "kind": "card",
            "profile": "ha-default-dark",
            "scenario": "runtime_ok",
            "width": 760,
            "viewport": (860, 1500),
            "full": True,
        },
        "power-outages-3.2.0-ha-default-light.png": {
            "kind": "card",
            "profile": "ha-default-light",
            "scenario": "runtime_ok",
            "width": 760,
            "viewport": (860, 1500),
            "full": True,
        },
    }


def _screenshot_specs_321() -> dict[str, dict]:
    return {
        "power-outages-3.2.1-availability-halcyon-dark.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-availability-section",
            "viewport": (780, 320),
            "full": True,
        },
        "power-outages-3.2.1-availability-halcyon-light.png": {
            "kind": "card",
            "profile": "halcyon-modern-light",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-availability-section",
            "viewport": (780, 320),
            "full": True,
        },
        "power-outages-3.2.1-availability-bottom-margin.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 390,
            "padding": "20px 20px",
            "isolateSelector": ".po-availability-section",
            "viewport": (500, 320),
            "full": True,
        },
        "power-outages-3.2.1-availability-hover.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-availability-section",
            "hoverPeriod": "month",
            "hoverTarget": "ring",
            "viewport": (780, 320),
            "full": True,
        },
        "power-outages-3.2.1-average-tile.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": ".po-stats-section",
            "onlyStat": "average",
            "keepStatGrid": True,
            "viewport": (780, 230),
            "full": True,
        },
        "power-outages-3.2.1-average-dialog.png": {
            "kind": "average-dialog",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 760,
            "viewport": (900, 820),
        },
    }


def _screenshot_specs_322() -> dict[str, dict]:
    specs: dict[str, dict] = {}
    for theme, profile in (
        ("dark", "halcyon-modern-dark"),
        ("light", "halcyon-modern-light"),
    ):
        for width in (640, 390, 360):
            specs[f"power-outages-3.2.2-availability-margin-halcyon-{theme}-{width}.png"] = {
                "kind": "card",
                "profile": profile,
                "scenario": "runtime_ok",
                "width": width,
                "isolateSelector": ".po-availability-section",
                "viewport": (780, 320) if width == 640 else (500, 320),
                "full": True,
            }
    return specs


def _screenshot_specs_330() -> dict[str, dict]:
    return {
        "power-outages-3.3.0-runtime-expanded-halcyon-dark.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": '[data-role="battery-runtime"]',
            "viewport": (780, 340),
            "full": True,
        },
        "power-outages-3.3.0-runtime-collapsed-halcyon-light.png": {
            "kind": "card",
            "profile": "halcyon-modern-light",
            "scenario": "runtime_ok",
            "width": 640,
            "isolateSelector": '[data-role="battery-runtime"]',
            "runtimeCollapsed": True,
            "viewport": (780, 300),
            "full": True,
        },
        "power-outages-3.3.0-runtime-arrows-compare.png": {
            "kind": "runtime-arrow-compare",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 560,
            "viewport": (1260, 360),
            "full": True,
        },
        "power-outages-3.3.0-runtime-mobile.png": {
            "kind": "card",
            "profile": "halcyon-modern-light",
            "scenario": "runtime_ok",
            "width": 390,
            "viewport": (500, 1700),
            "full": True,
        },
        "power-outages-3.3.0-runtime-desktop.png": {
            "kind": "card",
            "profile": "halcyon-modern-dark",
            "scenario": "runtime_ok",
            "width": 1440,
            "viewport": (1500, 1050),
            "full": True,
        },
    }


def _screenshot_specs_331() -> dict[str, dict]:
    return {
        "power-outages-3.3.1-layout-editor-halcyon-dark-640.png": {
            "kind": "editor",
            "profile": "halcyon-modern-dark",
            "width": 640,
            "isolateSelector": ".po-layout-section",
            "viewport": (760, 560),
            "full": True,
        },
        "power-outages-3.3.1-layout-editor-halcyon-light-390.png": {
            "kind": "editor",
            "profile": "halcyon-modern-light",
            "width": 390,
            "isolateSelector": ".po-layout-section",
            "layoutToggle": ["availability"],
            "viewport": (500, 760),
            "full": True,
        },
        "power-outages-3.3.1-layout-editor-ha-default-dark-360.png": {
            "kind": "editor",
            "profile": "ha-default-dark",
            "width": 360,
            "isolateSelector": ".po-layout-section",
            "viewport": (500, 820),
            "full": True,
        },
        "power-outages-3.3.1-layout-editor-ha-default-light-1440.png": {
            "kind": "editor",
            "profile": "ha-default-light",
            "width": 1440,
            "isolateSelector": ".po-layout-section",
            "viewport": (1500, 560),
            "full": True,
        },
    }


def _pointer_move(client, x: float, y: float) -> None:
    client.call(
        "WebDriver:PerformActions",
        {
            "actions": [
                {
                    "type": "pointer",
                    "id": "po-pointer",
                    "parameters": {"pointerType": "mouse"},
                    "actions": [
                        {
                            "type": "pointerMove",
                            "duration": 0,
                            "x": x,
                            "y": y,
                            "origin": "viewport",
                        }
                    ],
                }
            ]
        },
    )


def _pointer_click(client, x: float, y: float) -> None:
    client.call(
        "WebDriver:PerformActions",
        {
            "actions": [
                {
                    "type": "pointer",
                    "id": "po-pointer",
                    "parameters": {"pointerType": "mouse"},
                    "actions": [
                        {
                            "type": "pointerMove",
                            "duration": 0,
                            "x": float(x),
                            "y": float(y),
                            "origin": "viewport",
                        },
                        {"type": "pointerDown", "button": 0},
                        {"type": "pointerUp", "button": 0},
                    ],
                }
            ]
        },
    )


def _press_key(client, key: str) -> None:
    client.call(
        "WebDriver:PerformActions",
        {
            "actions": [
                {
                    "type": "key",
                    "id": "po-keyboard",
                    "actions": [
                        {"type": "keyDown", "value": key},
                        {"type": "keyUp", "value": key},
                    ],
                }
            ]
        },
    )


def _wait_browser_frames(client) -> None:
    client.call(
        "WebDriver:ExecuteAsyncScript",
        {
            "script": "const done = arguments[arguments.length - 1]; requestAnimationFrame(() => requestAnimationFrame(() => done(true)));",
            "args": [],
        },
    )


def _availability_probe_view(snapshot: dict) -> dict:
    return {
        "rings": [
            {
                key: ring.get(key)
                for key in (
                    "period",
                    "arcStroke",
                    "trackStroke",
                    "arcWidth",
                    "radius",
                    "opacity",
                    "ringColorVar",
                    "ringHighlightVar",
                    "ringInkVar",
                    "ringInkActiveVar",
                    "hasArc",
                )
            }
            for ring in snapshot.get("rings", [])
        ],
        "items": [
            {
                key: item.get(key)
                for key in (
                    "period",
                    "valueColor",
                    "numberColor",
                    "captionColor",
                    "captionText",
                    "tabIndex",
                    "opacity",
                    "outlineStyle",
                    "outlineWidth",
                    "outlineColor",
                    "outlineOffset",
                    "focused",
                    "focusVisible",
                    "ringColorVar",
                    "ringHighlightVar",
                    "ringInkVar",
                    "ringInkActiveVar",
                )
            }
            for item in snapshot.get("items", [])
        ],
    }


def _capture_screenshots(
    client, output_dir: pathlib.Path, specs: dict[str, dict] | None = None
) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    captured = {}
    for filename, spec in (specs or _screenshot_specs()).items():
        viewport_width, viewport_height = spec["viewport"]
        client.call("WebDriver:SetWindowRect", {"width": viewport_width, "height": viewport_height})
        meta = _unwrap_marionette(
            client.call(
                "WebDriver:ExecuteAsyncScript",
                {
                    "script": "const done = arguments[arguments.length - 1];window.__PO_TEST_HOOK__.prepareScreenshot(arguments[0]).then(done, (error) => done({error: String(error)}));",
                    "args": [spec],
                },
            )
        )
        if not isinstance(meta, dict) or "error" in meta:
            raise RuntimeError(f"screenshot preparation failed for {filename}: {meta}")
        if spec.get("full"):
            height = max(viewport_height, min(int(meta["scrollHeight"]) + 40, 8000))
            client.call("WebDriver:SetWindowRect", {"width": viewport_width, "height": height})
            meta = _unwrap_marionette(
                client.call(
                    "WebDriver:ExecuteAsyncScript",
                    {
                        "script": "const done = arguments[arguments.length - 1];window.__PO_TEST_HOOK__.prepareScreenshot(arguments[0]).then(done, (error) => done({error: String(error)}));",
                        "args": [spec],
                    },
                )
            )
        if spec.get("hoverPeriod"):
            point = _unwrap_marionette(
                client.call(
                    "WebDriver:ExecuteScript",
                    {
                        "script": "return window.__PO_TEST_HOOK__.getAvailabilityHoverPoint(arguments[0], arguments[1]);",
                        "args": [spec["hoverPeriod"], spec.get("hoverTarget", "ring")],
                    },
                )
            )
            if not isinstance(point, dict) or "x" not in point:
                raise RuntimeError(f"hover point missing for {filename}: {point}")
            _pointer_move(client, float(point["x"]), float(point["y"]))
            _wait_browser_frames(client)
        try:
            shot = _unwrap_marionette(
                client.call("WebDriver:TakeScreenshot", {"full": bool(spec.get("full"))})
            )
        except Exception:
            shot = _unwrap_marionette(client.call("WebDriver:TakeScreenshot", {}))
        if isinstance(shot, dict):
            shot = shot.get("value") or shot.get("data")
        if not isinstance(shot, str) or len(shot) < 100:
            raise RuntimeError(f"invalid screenshot data for {filename}")
        data = base64.b64decode(shot)
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise RuntimeError(f"screenshot is not PNG for {filename}")
        target = output_dir / filename
        target.write_bytes(data)
        captured[filename] = {"bytes": len(data), "meta": meta}
    return captured


def _execute_async_hook(client, name: str, args: list | None = None):
    script = (
        "const done = arguments[arguments.length - 1];"
        "const hookArgs = Array.prototype.slice.call(arguments, 0, -1);"
        f"Promise.resolve(window.__PO_TEST_HOOK__[{name!r}].apply(null, hookArgs))"
        ".then(done, function (error) { done({ error: String(error && error.stack || error) }); });"
    )
    result = _unwrap_marionette(
        client.call("WebDriver:ExecuteAsyncScript", {"script": script, "args": args or []})
    )
    if isinstance(result, dict) and "error" in result:
        raise RuntimeError(f"hook {name} failed: {result['error']}")
    return result


def _save_screenshot_png(client, output_dir: pathlib.Path, filename: str, meta: dict) -> dict:
    shot = _unwrap_marionette(client.call("WebDriver:TakeScreenshot", {"full": True}))
    if isinstance(shot, dict):
        shot = shot.get("value") or shot.get("data")
    if not isinstance(shot, str) or len(shot) < 100:
        raise RuntimeError(f"invalid screenshot data for {filename}")
    data = base64.b64decode(shot)
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise RuntimeError(f"screenshot is not PNG for {filename}")
    target = output_dir / filename
    target.write_bytes(data)
    return {"bytes": len(data), "meta": meta}


def _exercise_clock(client) -> dict:
    initial = _execute_async_hook(
        client, "prepareClockProbe", ["halcyon-modern-dark", "runtime_ok", 390]
    )
    after_1350 = _execute_async_hook(client, "waitClock", [1350])
    after_2450 = _execute_async_hook(client, "waitClock", [1100])
    hidden = _execute_async_hook(client, "setClockVisibility", [True])
    hidden_wait = _execute_async_hook(client, "waitClock", [1200])
    visible = _execute_async_hook(client, "setClockVisibility", [False])
    visible_wait = _execute_async_hook(client, "waitClock", [1150])
    disconnected = _execute_async_hook(client, "disconnectClockCard", [])
    disconnected_wait = _execute_async_hook(client, "waitClock", [1100])
    reconnected = _execute_async_hook(client, "reconnectClockCard", [])
    reconnected_wait = _execute_async_hook(client, "waitClock", [2200])
    cleanup = _execute_async_hook(client, "cleanupClockProbe", [])
    return {
        "initial": initial,
        "after_1350": after_1350,
        "after_2450": after_2450,
        "hidden": hidden,
        "hidden_wait": hidden_wait,
        "visible": visible,
        "visible_wait": visible_wait,
        "disconnected": disconnected,
        "disconnected_wait": disconnected_wait,
        "reconnected": reconnected,
        "reconnected_wait": reconnected_wait,
        "cleanup": cleanup,
    }


def _wait_for_persist_page(client) -> None:
    deadline = time.time() + 15
    while time.time() < deadline:
        ready = _unwrap_marionette(
            client.call(
                "WebDriver:ExecuteScript",
                {
                    "script": "return Boolean(window.__PO_PERSIST_READY__ && window.__PO_TEST_HOOK__);",
                    "args": [],
                },
            )
        )
        if ready:
            return
        time.sleep(0.05)
    raise RuntimeError("persist-mode harness page did not become ready")


def _exercise_history_persistence(client, base_url: str, capture_dir: pathlib.Path | None) -> dict:
    _unwrap_marionette(
        client.call(
            "WebDriver:ExecuteScript",
            {
                "script": "try { window.localStorage.clear(); } catch (error) {} return true;",
                "args": [],
            },
        )
    )
    url = f"{base_url}?mode=persist"
    client.call("WebDriver:Navigate", {"url": url})
    _wait_for_persist_page(client)
    client.call("WebDriver:SetWindowRect", {"width": 760, "height": 1100})
    initial = _execute_async_hook(
        client, "preparePersistencePage", ["halcyon-modern-dark", "runtime_ok", 390, False]
    )
    collapsed = _execute_async_hook(client, "collapseHistoryForPersistence", [])
    # Real page refresh: browser reloads the document, same origin localStorage/profile persists.
    client.call("WebDriver:Navigate", {"url": url})
    _wait_for_persist_page(client)
    reloaded = _execute_async_hook(
        client, "preparePersistencePage", ["halcyon-modern-dark", "runtime_ok", 390, True]
    )
    view_cycle = _execute_async_hook(client, "cycleCardView", [])
    two_instances = _execute_async_hook(client, "checkTwoPersistedInstances", [])
    screenshot = None
    if capture_dir is not None:
        meta = _execute_async_hook(
            client, "preparePersistenceScreenshot", ["halcyon-modern-dark", "runtime_ok", 560, True]
        )
        height = max(900, min(int(meta.get("scrollHeight", 1400)) + 40, 4000))
        client.call("WebDriver:SetWindowRect", {"width": 760, "height": height})
        meta = _execute_async_hook(
            client, "preparePersistenceScreenshot", ["halcyon-modern-dark", "runtime_ok", 560, True]
        )
        screenshot = _save_screenshot_png(
            client, capture_dir, "power-outages-3.1.2-history-after-refresh.png", meta
        )
    edited = _execute_async_hook(client, "editPersistedTitle", ["Awarie zasilania (edycja)"])
    client.call("WebDriver:Navigate", {"url": url})
    _wait_for_persist_page(client)
    edited_reload = _execute_async_hook(
        client, "preparePersistencePage", ["halcyon-modern-dark", "runtime_ok", 390, True]
    )
    return {
        "initial": initial,
        "collapsed": collapsed,
        "reloaded": reloaded,
        "view_cycle": view_cycle,
        "two_instances": two_instances,
        "screenshot": screenshot,
        "edited": edited,
        "edited_reload": edited_reload,
    }


def _exercise_runtime_persistence(client, base_url: str) -> dict:
    _unwrap_marionette(
        client.call(
            "WebDriver:ExecuteScript",
            {
                "script": "try { window.localStorage.clear(); } catch (error) {} return true;",
                "args": [],
            },
        )
    )
    url = f"{base_url}?mode=persist"
    client.call("WebDriver:Navigate", {"url": url})
    _wait_for_persist_page(client)
    client.call("WebDriver:SetWindowRect", {"width": 760, "height": 1100})
    initial = _execute_async_hook(
        client, "preparePersistencePage", ["halcyon-modern-dark", "runtime_ok", 390, False]
    )
    collapsed = _execute_async_hook(client, "toggleRuntimeForPersistence", [])
    # Real page refresh keeps localStorage and renders the persisted collapsed runtime disclosure.
    client.call("WebDriver:Navigate", {"url": url})
    _wait_for_persist_page(client)
    reloaded = _execute_async_hook(
        client, "preparePersistencePage", ["halcyon-modern-dark", "runtime_ok", 390, True]
    )
    view_cycle = _execute_async_hook(client, "cycleCardView", [])
    expanded = _execute_async_hook(client, "toggleRuntimeForPersistence", [])
    client.call("WebDriver:Navigate", {"url": url})
    _wait_for_persist_page(client)
    expanded_reload = _execute_async_hook(
        client, "preparePersistencePage", ["halcyon-modern-dark", "runtime_ok", 390, True]
    )
    history_only_collapsed = _execute_async_hook(client, "collapseHistoryForPersistence", [])
    client.call("WebDriver:Navigate", {"url": url})
    _wait_for_persist_page(client)
    history_collapsed_reload = _execute_async_hook(
        client, "preparePersistencePage", ["halcyon-modern-dark", "runtime_ok", 390, True]
    )
    two_instances = _execute_async_hook(client, "checkTwoPersistedInstances", [])
    blocked = _execute_async_hook(client, "exerciseBlockedRuntimeStorage", [])
    return {
        "initial": initial,
        "collapsed": collapsed,
        "reloaded": reloaded,
        "view_cycle": view_cycle,
        "expanded": expanded,
        "expanded_reload": expanded_reload,
        "history_only_collapsed": history_only_collapsed,
        "history_collapsed_reload": history_collapsed_reload,
        "two_instances": two_instances,
        "blocked": blocked,
    }


def _exercise_availability_interactions(client) -> list[dict]:
    results = []
    for profile in KEY_PROFILES:
        for width in (390, 1440):
            initial_full = _execute_async_hook(
                client, "prepareAvailabilityProbe", [profile, "runtime_ok", width]
            )
            _pointer_move(client, 1, 1)
            _wait_browser_frames(client)
            initial = _availability_probe_view(initial_full)
            combo = {
                "profile": profile,
                "width": width,
                "initial": initial,
                "hovers": [],
                "focus": [],
            }
            for period in ("today", "month", "year"):
                for target in ("ring", "item"):
                    _pointer_move(client, 1, 1)
                    _wait_browser_frames(client)
                    point = _unwrap_marionette(
                        client.call(
                            "WebDriver:ExecuteScript",
                            {
                                "script": "return window.__PO_TEST_HOOK__.getAvailabilityHoverPoint(arguments[0], arguments[1]);",
                                "args": [period, target],
                            },
                        )
                    )
                    if not isinstance(point, dict) or "x" not in point:
                        raise RuntimeError(
                            f"hover point missing {profile}:{width}:{period}:{target}: {point}"
                        )
                    _pointer_move(client, float(point["x"]), float(point["y"]))
                    _wait_browser_frames(client)
                    hover_full = _execute_async_hook(client, "readAvailabilityProbe", [])
                    combo["hovers"].append(
                        {
                            "period": period,
                            "target": target,
                            "point": point,
                            "snapshot": _availability_probe_view(hover_full),
                        }
                    )
                _pointer_move(client, 1, 1)
                _wait_browser_frames(client)
                focus_full = _execute_async_hook(client, "focusAvailabilityItem", [period])
                combo["focus"].append(
                    {"period": period, "snapshot": _availability_probe_view(focus_full)}
                )
                _execute_async_hook(client, "blurAvailabilityItem", [])
            results.append(combo)
    _pointer_move(client, 1, 1)
    return results


def _exercise_average_dialog(client) -> list[dict]:
    results = []
    targets = [(profile, width, "runtime_ok") for profile in KEY_PROFILES for width in (390, 1440)]
    targets.extend(
        [
            ("halcyon-modern-dark", 390, "empty_history"),
            ("halcyon-modern-dark", 390, "active_outage"),
        ]
    )
    for profile, width, scenario in targets:
        label = f"{profile}:{width}:{scenario}"
        try:
            viewport_width = 390 if width <= 430 else 1500
            viewport_height = 844 if width <= 430 else 1100
            client.call(
                "WebDriver:SetWindowRect",
                {"width": viewport_width, "height": viewport_height},
            )
            prepared = _execute_async_hook(
                client, "prepareAverageDialog", [profile, scenario, width]
            )
            point = prepared["triggerPoint"]
            _pointer_click(client, point["x"], point["y"])
            _wait_browser_frames(client)
            _wait_browser_frames(client)
            time.sleep(0.08)
            open_by_pointer = _execute_async_hook(client, "readAverageDialog", [])
            _press_key(client, "\ue004")
            _wait_browser_frames(client)
            after_tab = _execute_async_hook(client, "readAverageDialog", [])
            close_point = _execute_async_hook(client, "getAverageDialogClosePoint", [])
            _pointer_click(client, close_point["x"], close_point["y"])
            _wait_browser_frames(client)
            _wait_browser_frames(client)
            time.sleep(0.08)
            closed_by_button = _execute_async_hook(client, "readAverageDialog", [])
            _execute_async_hook(client, "focusAverageTrigger", [])
            _press_key(client, "\ue007")
            _wait_browser_frames(client)
            _wait_browser_frames(client)
            time.sleep(0.08)
            open_by_keyboard = _execute_async_hook(client, "readAverageDialog", [])
            _press_key(client, "\ue00c")
            _wait_browser_frames(client)
            _wait_browser_frames(client)
            time.sleep(0.08)
            closed_by_escape = _execute_async_hook(client, "readAverageDialog", [])
            results.append(
                {
                    "profile": profile,
                    "width": width,
                    "scenario": scenario,
                    "prepared": prepared,
                    "openByPointer": open_by_pointer,
                    "afterTab": after_tab,
                    "closedByButton": closed_by_button,
                    "openByKeyboard": open_by_keyboard,
                    "closedByEscape": closed_by_escape,
                }
            )
        except Exception as exc:
            results.append(
                {
                    "profile": profile,
                    "width": width,
                    "scenario": scenario,
                    "error": f"{label}: {exc}",
                }
            )
    try:
        client.call("WebDriver:SetWindowRect", {"width": 1500, "height": 1200})
    except Exception:
        pass
    return results


def run_browser_suite(
    capture_dir: pathlib.Path | None = None,
    run_options: dict | None = None,
    screenshot_specs: dict[str, dict] | None = None,
) -> dict:
    profiles = json.loads(PROFILES_FILE.read_text(encoding="utf-8"))["profiles"]
    scenarios = _scenarios()
    assert REQUIRED_SCENARIOS == set(scenarios)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="po-card-browser-"))
    server = firefox = client = log_file = None
    try:
        shutil.copy2(CARD, tmp / "card.js")
        html = (
            PAGE.replace("__PROFILES__", json.dumps(profiles, ensure_ascii=False))
            .replace("__SCENARIOS__", json.dumps(scenarios, ensure_ascii=False))
            .replace("__CONFIG__", json.dumps(BASE_CONFIG, ensure_ascii=False))
            .replace("__EDITOR_CONFIG__", json.dumps(EDITOR_CONFIG, ensure_ascii=False))
            .replace("__RUN_OPTIONS__", json.dumps(run_options or {}, ensure_ascii=False))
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
            metrics = q.get(timeout=420)
        except queue.Empty:
            log_file.flush()
            tail = (tmp / "firefox.log").read_text(encoding="utf-8", errors="replace")[-4000:]
            return {
                "fatal": f"browser suite did not report metrics ({len(scenarios)} scenarios x {len(profiles)} profiles)",
                "log": tail,
            }
        if "fatal" in metrics:
            return metrics
        targeted_mode = (run_options or {}).get("mode") == "targeted"
        metrics["hovers"] = {}
        if not targeted_mode:
            for key, scenario, selector in (
                ("standard", "healthy", ".po-stat"),
                ("active", "active_outage", ".po-runtime-tile"),
                ("history", "healthy", ".po-history-toggle"),
            ):
                try:
                    metrics["hovers"][key] = _perform_hover(
                        client, "halcyon-modern-dark", scenario, 820, selector
                    )
                except Exception as exc:
                    metrics["hovers"][key] = {"error": str(exc)}
        reduced = _unwrap_marionette(
            client.call(
                "WebDriver:ExecuteScript",
                {"script": "return window.__PO_TEST_HOOK__.readReducedMotionRule();", "args": []},
            )
        )
        metrics["reducedMotionRule"] = reduced or {}
        metrics["disclosure"] = {}
        disclosure_targets = (
            [("halcyon-modern-dark", 390)]
            if targeted_mode
            else [(profile, width) for profile in KEY_PROFILES for width in (1280, 430, 380)]
        )
        for profile, width in disclosure_targets:
            try:
                metrics["disclosure"][f"{profile}:{width}"] = _exercise_disclosure(
                    client, profile, width
                )
            except Exception as exc:
                metrics["disclosure"][f"{profile}:{width}"] = {"error": str(exc)}
        if targeted_mode:
            try:
                metrics["availabilityInteractions"] = _exercise_availability_interactions(client)
            except Exception as exc:
                metrics["availabilityInteractions"] = {"error": str(exc)}
            try:
                metrics["averageDialog"] = _exercise_average_dialog(client)
            except Exception as exc:
                metrics["averageDialog"] = {"error": str(exc)}
            try:
                metrics["clock"] = _exercise_clock(client)
            except Exception as exc:
                metrics["clock"] = {"error": str(exc)}
            metrics["runtimeKeyboard"] = {}
            for profile in KEY_PROFILES:
                try:
                    metrics["runtimeKeyboard"][profile] = _exercise_runtime_keyboard(
                        client, profile, 390
                    )
                except Exception as exc:
                    metrics["runtimeKeyboard"][profile] = {"error": str(exc)}
            try:
                metrics["layoutKeyboard"] = _exercise_layout_keyboard(client)
            except Exception as exc:
                metrics["layoutKeyboard"] = {"error": str(exc)}
        if capture_dir is not None:
            client.call("WebDriver:SetWindowRect", {"width": 1500, "height": 1200})
            metrics["screenshots"] = _capture_screenshots(
                client, capture_dir, screenshot_specs if targeted_mode else None
            )
        if targeted_mode:
            try:
                metrics["persistence"] = _exercise_history_persistence(
                    client, f"http://127.0.0.1:{port}/index.html", capture_dir
                )
            except Exception as exc:
                metrics["persistence"] = {"error": str(exc)}
            try:
                metrics["runtimePersistence"] = _exercise_runtime_persistence(
                    client, f"http://127.0.0.1:{port}/index.html"
                )
            except Exception as exc:
                metrics["runtimePersistence"] = {"error": str(exc)}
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
        capture_env = os.environ.get("POWER_OUTAGES_SCREENSHOT_DIR")
        metrics = run_browser_suite(pathlib.Path(capture_env) if capture_env else None)
    finally:
        pytest_socket.disable_socket(allow_unix_socket=True)
    if "fatal" in metrics:
        pytest.fail(metrics["fatal"] + "\n" + str(metrics.get("log", "")))
    dump_path = os.environ.get("POWER_OUTAGES_METRICS_DUMP")
    if dump_path:
        pathlib.Path(dump_path).write_text(
            json.dumps(metrics, ensure_ascii=False), encoding="utf-8"
        )
    return metrics


def _records(browser_metrics: dict, **filters) -> list[dict]:
    return [
        rec
        for rec in browser_metrics["records"]
        if all(rec.get(key) == value for key, value in filters.items())
    ]


def _record(browser_metrics: dict, profile_name: str, scenario: str, width: int = 820) -> dict:
    return next(
        rec
        for rec in browser_metrics["records"]
        if rec["profile"] == profile_name and rec["scenario"] == scenario and rec["width"] == width
    )


def _parse_color(value: str | None):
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
    actual: str, expected: str, label: str, tolerance: float = 2.0, alpha_tolerance: float = 0.03
) -> None:
    got = _parse_color(actual)
    want = _parse_color(expected)
    assert got is not None and want is not None, (
        f"{label}: cannot parse actual={actual!r} expected={expected!r}"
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


def _style_px_close(actual: str, expected: str, tolerance: float = 0.05) -> bool:
    if actual == expected:
        return True
    try:
        return abs(_px(actual) - _px(expected)) <= tolerance
    except AssertionError:
        return False


def _expected_radius(profile: dict, token_name: str, default_px: float) -> float:
    value = _token(profile, token_name)
    if not value:
        return default_px
    number = _px(value)
    if "var(--halcyon-round)" in str(value):
        return number * float(profile.get("halcyon-round", 1))
    return number


def _transform_rotation_degrees(transform: str) -> float:
    if not transform or transform == "none":
        return 0.0
    matrix = re.fullmatch(r"matrix\(([^)]+)\)", transform.strip())
    if matrix:
        values = [float(part) for part in re.split(r"[,\s]+", matrix.group(1).strip()) if part]
        if len(values) == 6:
            import math

            return math.degrees(math.atan2(values[1], values[0]))
    rotate = re.fullmatch(r"rotate\(([-0-9.]+)deg\)", transform.strip())
    if rotate:
        return float(rotate.group(1))
    return 0.0


def _roles(profile: dict, name: str) -> dict:
    halcyon = name.startswith("halcyon-")
    ink = _token(profile, "halcyon-text") if halcyon else _token(profile, "primary-text-color")
    strong = _token(profile, "halcyon-strong") or ink
    accent = (
        _token(profile, "halcyon-accent")
        or _token(profile, "primary-color")
        or _token(profile, "accent-color")
        or ink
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
    body_font = _first_family(
        _token(profile, "halcyon-font") or _token(profile, "ha-font-family-body") or "sans-serif"
    )
    heading_font = _first_family(
        _token(profile, "halcyon-font-display")
        or _token(profile, "ha-font-family-heading")
        or _token(profile, "ha-font-family-body")
        or "sans-serif"
    )
    if halcyon:
        tile_bg = _token(profile, "halcyon-surface-2")
        card_bg = _token(profile, "halcyon-surface")
        card_line = _token(profile, "halcyon-line")
    else:
        card_bg = _token(profile, "ha-card-background") or _token(profile, "card-background-color")
        tile_bg = _mix_srgb(_token(profile, "primary-text-color"), card_bg, 6)
        card_line = _token(profile, "ha-card-border-color")
    return {
        "halcyon": halcyon,
        "ink": ink,
        "strong": strong,
        "accent": accent,
        "active_bg": active_bg,
        "active_ink": active_ink,
        "live_dot": live_dot,
        "body_font": body_font,
        "heading_font": heading_font,
        "tile_bg": tile_bg,
        "card_bg": card_bg,
        "card_line": card_line,
    }


def test_all_profiles_widths_and_states_render_without_overflow_or_clipping(
    browser_metrics: dict,
) -> None:
    records = browser_metrics["records"]
    assert len(records) == 23 * len(CORE_WIDTHS) * len(REQUIRED_SCENARIOS) + len(
        KEY_PROFILES
    ) * len(RESPONSIVE_WIDTHS) * len(REQUIRED_SCENARIOS)
    seen = {(rec["profile"], rec["width"], rec["scenario"]) for rec in records}
    profiles = json.loads(PROFILES_FILE.read_text(encoding="utf-8"))["profiles"]
    for profile in profiles:
        for width in CORE_WIDTHS:
            for scenario in REQUIRED_SCENARIOS:
                assert (profile, width, scenario) in seen, f"missing {profile} {width} {scenario}"
    for profile in KEY_PROFILES:
        for width in RESPONSIVE_WIDTHS:
            for scenario in REQUIRED_SCENARIOS:
                assert (profile, width, scenario) in seen, (
                    f"missing responsive {profile} {width} {scenario}"
                )
    period_labels = _expected_period_labels()
    failures: list[str] = []
    healthy_values = ["100,00%", "99,42%", "98,91%"]
    healthy_tones = ["ok", "ok", "warn"]
    ok_details = {
        "capacity": "16 kWh",
        "available_energy": "11,2 kWh",
        "soc": "80%",
        "range": "10–100%",
        "load": "2 kW",
    }
    low_details = {
        "capacity": "16 kWh",
        "available_energy": "0,4 kWh",
        "soc": "15%",
        "range": "10–100%",
        "load": "2 kW",
    }
    for rec in records:
        label = f"{rec['profile']} {rec['width']}px {rec['scenario']}"
        layout = rec["layout"]
        header = layout["header"]
        runtime = layout["runtime"]
        disclosure = layout["disclosure"]

        def check(condition: bool, message: str, label: str = label) -> None:
            if not condition:
                failures.append(f"{label}: {message}")

        check(not layout["overflow"], f"horizontal overflow {layout['overflow'][:2]}")
        check(not layout["clipped"], f"clipped content {layout['clipped'][:2]}")
        check(not layout["overlap"], f"overlapping blocks {layout['overlap'][:2]}")
        check(
            abs(layout["cardWidth"] - rec["width"]) <= 1.5,
            f"card width {layout['cardWidth']} != {rec['width']}",
        )
        if rec["scenario"] == "layout_hidden":
            check(
                layout["heroCount"] == 1 and layout["heroColumns"] == 1,
                f"hidden outage tile should leave one full-width source tile: {layout['heroColumns']}/{layout['heroCount']}",
            )
        else:
            check(
                layout["heroCount"] == 2 and layout["heroColumns"] == 2,
                f"hero row {layout['heroColumns']}/{layout['heroCount']}",
            )
        expected_columns = 2 if rec["width"] > 340 else 1
        availability_info = layout["availability"]
        check(
            layout["availabilityCount"] == 3
            and layout["availabilityRings"] == 3
            and len(availability_info["items"]) == 3
            and len(availability_info["rings"]) == 3,
            f"availability rings/legend {layout['availabilityRings']}/{layout['availabilityCount']}",
        )
        check(
            availability_info["sideBySide"] is True,
            f"availability chart and legend not side by side at {rec['width']}px",
        )
        check(
            availability_info["headerPresent"] is True
            and availability_info["headerTitle"] == "Dostępność"
            and availability_info["headerTitleId"] == "po-availability-title"
            and availability_info["sectionLabelledby"] == "po-availability-title",
            f"availability header/label missing: {availability_info['headerTitle']!r}",
        )
        check(
            availability_info["headIcon"]["isIconWell"] is True
            and availability_info["headIcon"]["iconName"] == "mdi:chart-donut"
            and availability_info["headIcon"]["rect"] is not None
            and abs(availability_info["headIcon"]["rect"]["width"] - 40) <= 0.6
            and abs(availability_info["headIcon"]["rect"]["height"] - 40) <= 0.6,
            f"availability header icon well geometry {availability_info['headIcon']}",
        )
        check(
            availability_info["dividerPresent"] is True
            and availability_info["dividerBetween"] is True
            and availability_info["dividerRect"] is not None
            and availability_info["dividerRect"]["width"] <= 2.5
            and availability_info["dividerRect"]["top"] > availability_info["panelRect"]["top"] + 1
            and availability_info["dividerRect"]["bottom"]
            < availability_info["panelRect"]["bottom"] - 1,
            f"availability vertical divider missing/unsafe: {availability_info['dividerRect']}",
        )
        check(
            availability_info["chartAriaHidden"] == "true"
            and availability_info["svgAriaHidden"] == "true"
            and availability_info["svgFocusable"] == "false"
            and availability_info["svgText"] == ""
            and availability_info["legendRole"] == "list",
            "availability chart accessibility semantics wrong",
        )
        ring_radii = [ring["radius"] for ring in availability_info["rings"]]
        check(
            [ring["period"] for ring in availability_info["rings"]] == ["today", "month", "year"]
            and ring_radii == [22.0, 36.0, 50.0],
            f"availability ring radii today/month/year should be inner/middle/outer: {ring_radii}",
        )
        for index, (item, ring) in enumerate(
            zip(availability_info["items"], availability_info["rings"], strict=True)
        ):
            check(
                item["captionText"].startswith(period_labels[index] + " (")
                and item["captionText"].endswith(")")
                and item["captionText"].count(period_labels[index]) == 1
                and item["legacyLabelCountNodes"] == 0
                and item["tabIndex"] == "0"
                and item["role"] == "listitem",
                f"availability merged caption/focus semantics {item}",
            )
            check(
                item["ringColorVar"] == ring["ringColorVar"],
                f"availability period colour diverged between ring and legend: {item['period']}",
            )
        check(
            all(ring["cx"] == 60 and ring["cy"] == 60 for ring in availability_info["rings"]),
            "availability rings are not concentric",
        )
        check(
            layout["statsCount"] == 3 and layout["statsColumns"] == expected_columns,
            f"stats columns {layout['statsColumns']}, expected {expected_columns}",
        )
        stat_cells_full = layout["panelLayout"]["statsCells"]
        stat_panel_full = layout["panelStyles"]
        if len(stat_cells_full) == 3:
            last_cell, avg_cell, total_cell = stat_cells_full
            if expected_columns == 2:
                first_gap = avg_cell["rect"]["left"] - last_cell["rect"]["right"]
                row_gap = total_cell["rect"]["top"] - last_cell["rect"]["bottom"]
                check(
                    abs(last_cell["rect"]["top"] - avg_cell["rect"]["top"]) <= 1.0
                    and abs(last_cell["rect"]["height"] - avg_cell["rect"]["height"]) <= 1.0
                    and abs(last_cell["rect"]["width"] - avg_cell["rect"]["width"]) <= 1.0
                    and first_gap > 0.5
                    and row_gap > 0.5
                    and abs(total_cell["rect"]["left"] - last_cell["rect"]["left"]) <= 1.0
                    and abs(total_cell["rect"]["width"] - last_cell["rect"]["width"]) <= 1.0
                    and abs(total_cell["rect"]["height"] - last_cell["rect"]["height"]) <= 1.5
                    and abs((avg_cell["rect"]["left"] - total_cell["rect"]["right"]) - first_gap)
                    <= 1.0
                    and total_cell["rect"]["top"] >= last_cell["rect"]["bottom"] + 0.5,
                    f"statistics 2+1 geometry wrong (Total must be one equal tile with empty second cell): last={last_cell['rect']} avg={avg_cell['rect']} total={total_cell['rect']}",
                )
            else:
                check(
                    abs(last_cell["rect"]["left"] - avg_cell["rect"]["left"]) <= 1.0
                    and abs(avg_cell["rect"]["left"] - total_cell["rect"]["left"]) <= 1.0
                    and last_cell["rect"]["top"]
                    < avg_cell["rect"]["top"]
                    < total_cell["rect"]["top"],
                    f"narrow statistics should stack in one column: {[cell['rect'] for cell in stat_cells_full]}",
                )
            check(
                stat_panel_full["statsPanel"]["backgroundColor"]
                in ("rgba(0, 0, 0, 0)", "transparent")
                and stat_panel_full["statsPanel"]["boxShadow"] == "none",
                f"statistics grid paints a shared surface: {stat_panel_full['statsPanel']}",
            )
            check(
                all(
                    cell["backgroundColor"] not in ("rgba(0, 0, 0, 0)", "transparent")
                    and cell["backgroundColor"] == stat_cells_full[0]["backgroundColor"]
                    and cell["borderRadius"] not in ("0px", "")
                    and all(
                        cell[key] in ("0px", "0")
                        for key in (
                            "borderLeftWidth",
                            "borderTopWidth",
                            "borderRightWidth",
                            "borderBottomWidth",
                        )
                    )
                    for cell in stat_panel_full["statCells"]
                ),
                f"statistics tiles lack independent surfaces or retain separators: {stat_panel_full['statCells']}",
            )
            availability_header_style = layout["availability"]["headStyle"]
            check(
                all(
                    cell["headStyle"]["gap"] == availability_header_style["gap"]
                    and float(str(cell["headStyle"]["gap"]).replace("px", "")) > 0
                    and cell["headIcon"]["classes"] == "po-icon-well"
                    and cell["headStyle"]["color"] == availability_header_style["color"]
                    and cell["headStyle"]["fontWeight"] == availability_header_style["fontWeight"]
                    and cell["headStyle"]["fontFamily"] == availability_header_style["fontFamily"]
                    and cell["headStyle"]["fontSize"] == availability_header_style["fontSize"]
                    for cell in stat_cells_full
                ),
                "statistics headers diverge from the shared source-tile header pattern",
            )
        check(not layout["hasBrand"], "retired brand/subtitle present")
        check(
            abs(header["pillLeft"] - header["titleLeft"]) <= 1.5,
            "pill is not left aligned with title",
        )
        check(
            header["pillTop"] >= header["titleBottom"] - 0.5,
            "pill overlaps title instead of sitting below it",
        )
        check(
            header["headMarginBottom"] >= 4,
            f"header bottom margin too small: {header['headMarginBottom']}",
        )
        check(
            header["topRowMarginBottom"] >= 4,
            f"header-to-content gap too small: {header['topRowMarginBottom']}",
        )
        check(
            header["headMarginTop"] >= 0 and abs(header["headLeft"] - header["titleLeft"]) <= 1.5,
            "header/title left alignment",
        )
        check(
            header["pillHeight"] >= 24
            and header["pillPaddingLeft"] > 0
            and header["pillPaddingRight"] > 0,
            "pill padding/height invalid",
        )
        check(
            header["dotWidth"] >= 4 and header["dotHeight"] >= 4 and layout["pillDotVisible"],
            "green pill dot missing/invisible",
        )
        check(
            header["gapTitleBottomToPillTop"] >= 0 and header["gapTopRowBottomToHeroTop"] >= 2,
            "negative header spacing",
        )
        check(layout["periodLabels"] == period_labels, f"period labels {layout['periodLabels']}")
        check(
            layout["statLabels"] == ["Ostatnio", "Średnio", "Łącznie"],
            f"stat labels {layout['statLabels']}",
        )
        check(
            layout["statIcons"] == ["mdi:calendar-clock", "mdi:timer-outline", "mdi:counter"],
            f"statistics header icons {layout['statIcons']}",
        )
        check(
            all(
                cell["headIcon"].get("isIconWell") is True
                and cell["headIcon"].get("rect") is not None
                and abs(cell["headIcon"]["rect"]["width"] - 40) <= 0.6
                and abs(cell["headIcon"]["rect"]["height"] - 40) <= 0.6
                for cell in layout["panelLayout"]["statsCells"]
            ),
            "statistics headers do not use uniform 40px icon wells",
        )
        if rec["scenario"] == "layout_hidden":
            check(
                layout["sourceHead"] == "Źródło zasilania" and layout["statusHead"] == "",
                "hidden outage tile still rendered or source label missing",
            )
        else:
            check(
                layout["sourceHead"] == "Źródło zasilania"
                and layout["statusHead"] == "Awaria zasilania",
                "power/status tile headings changed",
            )

        # History disclosure header, icon, unified surface and row layout remain intact.
        check(
            disclosure["present"]
            and disclosure["tagName"] == "button"
            and disclosure["type"] == "button",
            "history toggle is not a native button",
        )
        check(
            disclosure["expanded"] == "true"
            and disclosure["bodyHidden"] is False
            and disclosure["panelExpanded"] == "true",
            "history does not start expanded",
        )
        check(
            disclosure["controls"] == "po-history-body" == disclosure["bodyId"]
            and disclosure["bodyRole"] == "region"
            and disclosure["bodyLabelledby"] == disclosure["titleId"],
            "history ARIA wiring invalid",
        )
        check(
            disclosure["title"] == "Ostatnie awarie"
            and disclosure["iconName"] == "mdi:history"
            and disclosure["chevronName"] == "mdi:chevron-down",
            "history icon/title/chevron wrong",
        )
        check(
            disclosure["panelBackground"]
            == disclosure["bodyBackground"]
            == disclosure["toggleBackground"],
            f"history surfaces differ: {disclosure['panelBackground']} / {disclosure['bodyBackground']} / {disclosure['toggleBackground']}",
        )
        check(
            disclosure["panelBackground"] not in ("", "rgba(0, 0, 0, 0)", "transparent"),
            "history panel has no surface",
        )
        hist_icon = disclosure.get("iconWell") or {}
        hist_style = hist_icon.get("style") or {}
        hist_rect = hist_icon.get("rect")
        hist_svg_rect = hist_icon.get("svgRect")
        source_layout = layout["sourceLayout"]
        source_well_style = source_layout.get("iconWellStyle") or {}
        check(
            hist_icon.get("present")
            and hist_icon.get("isIconWell") is True
            and hist_icon.get("classes", "") == "po-icon-well"
            and disclosure.get("iconWellClasses") == "po-icon-well"
            and disclosure.get("titleClasses") == "po-tile-name"
            and set(disclosure.get("toggleClasses", "").split())
            == {"po-tile-head", "po-panel-head", "po-history-toggle"}
            and (disclosure.get("titleStyle") or {}).get("fontSize")
            == source_layout["headNameStyle"]["fontSize"]
            and (disclosure.get("titleStyle") or {}).get("fontWeight")
            == source_layout["headNameStyle"]["fontWeight"]
            and (disclosure.get("titleStyle") or {}).get("fontFamily")
            == source_layout["headNameStyle"]["fontFamily"]
            and _style_px_close(
                (disclosure.get("toggleStyle") or {}).get("gap"),
                source_layout["headStyle"]["gap"],
            )
            and _style_px_close(
                (disclosure.get("toggleStyle") or {}).get("paddingLeft"),
                source_layout["tileStyle"]["paddingLeft"],
            )
            and _style_px_close(
                (disclosure.get("toggleStyle") or {}).get("paddingTop"),
                source_layout["tileStyle"]["paddingTop"],
            ),
            f"history header does not reuse the shared tile-head/icon-well/tile-name pattern: {disclosure.get('toggleClasses')}/{disclosure.get('iconWellClasses')}/{disclosure.get('titleClasses')} {disclosure.get('titleStyle')} vs {source_layout.get('headNameStyle')}",
        )
        check(
            disclosure.get("chevronPresent") is True
            and disclosure.get("chevronRect") is not None
            and abs(disclosure["chevronRect"]["width"] - 28) <= 0.6
            and abs(disclosure["chevronRect"]["height"] - 28) <= 0.6
            and abs(_transform_rotation_degrees(disclosure.get("chevronTransform", "")) - 180.0)
            <= 1.5,
            f"expanded history chevron must point up: {disclosure.get('chevronTransform')} {disclosure.get('chevronRect')}",
        )
        check(
            hist_rect is not None
            and abs(hist_rect["width"] - 40) <= 0.6
            and abs(hist_rect["height"] - 40) <= 0.6
            and hist_svg_rect is not None
            and abs(hist_svg_rect["width"] - 18) <= 0.6
            and abs(hist_svg_rect["height"] - 18) <= 0.6,
            f"history icon well geometry {hist_rect}/{hist_svg_rect}",
        )
        check(
            hist_style.get("width") == "40px"
            and hist_style.get("height") == "40px"
            and hist_style.get("display") == "flex"
            and hist_style.get("alignItems") == "center"
            and hist_style.get("justifyContent") == "center"
            and hist_style.get("overflow") == "hidden"
            and hist_style.get("borderRadius") not in ("", "0px", "0", None)
            and hist_style.get("backgroundColor")
            not in ("", "rgba(0, 0, 0, 0)", "transparent", None)
            and hist_style.get("color") == hist_icon.get("svgColor"),
            f"history icon well styling {hist_style}",
        )
        if layout["sourceActive"] != "true":
            check(
                all(
                    hist_style.get(key) == source_well_style.get(key)
                    for key in (
                        "width",
                        "height",
                        "borderRadius",
                        "backgroundColor",
                        "color",
                        "boxShadow",
                    )
                ),
                f"history icon well diverges from source tile well: {hist_style} vs {source_well_style}",
            )
        if rec["scenario"] == "long_history":
            check(layout["rows"] == 25, f"long history rows {layout['rows']}")
        elif rec["scenario"] == "empty_history":
            check(layout["empty"] and layout["rows"] == 0, "empty history placeholder missing")
        elif rec["scenario"] == "active_outage":
            check(layout["rows"] == 7, f"active outage rows {layout['rows']}")
        elif rec["scenario"] not in ("unavailable",):
            check(layout["rows"] == 6, f"history rows {layout['rows']}")

        scenario = rec["scenario"]
        if scenario == "unavailable":
            check(
                runtime["state"] == "unavailable" and runtime["active"] == "false",
                f"unavailable runtime state {runtime['state']}",
            )
            check(
                layout["lastState"] == "empty"
                and layout["averageState"] == "empty"
                and layout["averagePoints"] == "0"
                and layout["averageChart"]["present"] is False
                and layout["averageChart"]["linePath"] == ""
                and layout["averageSub"] == "Brak danych",
                f"unavailable archive must keep empty Last/Average states without chart lines: {layout['lastState']}/{layout['averageState']}/{layout['averageSub']}/{layout['averageChart']}",
            )
            continue
        if scenario == "runtime_disabled":
            check(
                runtime["count"] == 0 and not runtime["present"], "disabled runtime tile rendered"
            )
            check(not layout["runtimeLabelPresent"], "disabled runtime label rendered")
            check(not layout["noDataText"], "disabled runtime rendered Brak danych")
            check(layout["activeTiles"] == 0, "disabled runtime highlighted a tile")
            check(
                layout["rows"] == 6 and layout["periodValues"] == healthy_values,
                "disabled runtime altered other sections",
            )
            continue
        if scenario == "active_outage":
            check(
                layout["pillText"] == "Praca z magazynu energii"
                and layout["pillTone"] == "battery",
                f"battery pill {layout['pillText']}/{layout['pillTone']}",
            )
            check(
                layout["sourceLabel"] == "Magazyn energii" and layout["statusLabel"] == "Trwa",
                f"active labels {layout['sourceLabel']}/{layout['statusLabel']}",
            )
            check(
                layout["sourceActive"] == "true"
                and layout["statusActive"] == "true"
                and layout["runtimeActive"] == "true"
                and layout["activeTiles"] == 3,
                "active outage tiles not all highlighted",
            )
            check(
                runtime["state"] == "ok"
                and runtime["mode"] == "calculated"
                and runtime["source"] == "estimate"
                and runtime["estimate"] == "true",
                "active outage runtime metadata wrong",
            )
            check(
                runtime["tag"] == ""
                and not layout["estimateTagPresent"]
                and runtime["clock"] == "02h:48min:00s",
                f"active outage runtime {runtime['tag']}/{runtime['clock']}",
            )
            check(
                runtime["capacitySource"] == "manual"
                and runtime["socSource"] == "entity"
                and runtime["gridSource"] == "binary_sensor.synthetic_grid",
                "runtime sources metadata wrong",
            )
            check(
                {item["key"]: item["value"] for item in runtime["details"]}
                == {
                    "capacity": "16 kWh",
                    "available_energy": "5,6 kWh",
                    "soc": "45%",
                    "range": "10–100%",
                    "load": "2 kW",
                },
                f"active outage details {runtime['details']}",
            )
            check(
                layout["totalNumber"] == "7"
                and layout["totalUnit"] == "awarii"
                and layout["totalTime"] == "(02:41:59)",
                f"active total stats {layout['totalNumber']}/{layout['totalUnit']}/{layout['totalTime']}",
            )
            check(
                layout["lastDate"] == "31.12.2026"
                and layout["lastStartTime"] == "09:42:00"
                and layout["lastEndTime"] == ""
                and layout["lastState"] == "ongoing"
                and layout["lastActive"] == "true"
                and layout["lastStateText"] == "Trwa"
                and layout["lastSub"] == "01:00:00"
                and "po-stat-time--end" not in layout["lastTimesText"],
                f"active Last tile must show date, start, ongoing state and duration without fake end: {layout['lastDate']} {layout['lastStartTime']} {layout['lastEndTime']} {layout['lastState']}/{layout['lastStateText']} {layout['lastSub']}",
            )
            check(
                layout["averageState"] == "ok"
                and layout["averagePoints"] == "6"
                and layout["averageWindow"] == "5"
                and layout["averageLatestAttr"] == "00:19:53"
                and layout["averageChart"]["present"] is True
                and layout["averageChart"]["linePath"]
                and "°C" not in (layout["averageChart"]["ariaLabel"] or ""),
                f"active outage average chart must exclude ongoing event and render six completed points: state={layout['averageState']} points={layout['averagePoints']} latest={layout['averageLatestAttr']} chart={layout['averageChart']}",
            )
            continue

        # Healthy/grid scenarios including all runtime states.
        check(
            layout["pillText"] == "Praca z sieci" and layout["pillTone"] == "ok",
            f"grid pill {layout['pillText']}/{layout['pillTone']}",
        )
        if scenario == "layout_hidden":
            check(
                layout["sourceLabel"] == "Sieć" and layout["statusLabel"] == "",
                f"grid labels with hidden status {layout['sourceLabel']}/{layout['statusLabel']}",
            )
        else:
            check(
                layout["sourceLabel"] == "Sieć" and layout["statusLabel"] == "Brak",
                f"grid labels {layout['sourceLabel']}/{layout['statusLabel']}",
            )
        check(
            layout["sourceActive"] == "false"
            and (layout["statusActive"] == "false" or layout["statusActive"] is None),
            "source/status tiles should be inactive on grid",
        )
        if scenario in ("healthy", "restored", "long_history", "empty_history", "degraded"):
            check(
                runtime["state"] == "ok"
                and runtime["active"] == "false"
                and layout["activeTiles"] == 0,
                "healthy runtime tile should be standard on grid",
            )
            check(
                runtime["source"] == "estimate"
                and runtime["estimate"] == "true"
                and runtime["tag"] == ""
                and not layout["estimateTagPresent"],
                "healthy runtime estimate metadata wrong",
            )
            check(runtime["clock"] == "04h:35min:20s", f"healthy runtime clock {runtime['clock']}")
        if scenario in ("layout_hidden", "layout_custom"):
            check(
                runtime["state"] == "ok"
                and runtime["active"] == "false"
                and layout["activeTiles"] == 0,
                "layout scenarios should use standard runtime tile",
            )
            check(runtime["clock"] == "05h:36min:00s", f"layout runtime clock {runtime['clock']}")
        if scenario in ("healthy", "restored", "long_history", "empty_history"):
            check(
                layout["periodValues"] == healthy_values and layout["periodTones"] == healthy_tones,
                f"healthy availability {layout['periodValues']}/{layout['periodTones']}",
            )
        if scenario in ("healthy", "restored", "long_history"):
            check(
                layout["lastDate"] == "30.06.2026"
                and layout["lastStartTime"] == "21:00:00"
                and layout["lastEndTime"] == "21:03:30"
                and layout["lastTime"] == "21:00:00"
                and layout["lastState"] == "ok"
                and layout["lastActive"] is None
                and layout["lastSeparator"] == "·"
                and layout["lastStartColor"]
                == layout["lastSeparatorColor"]
                == layout["lastEndColor"]
                and layout["lastStartFontSize"] < layout["lastDateFontSize"]
                and abs(layout["lastStartFontSize"] - layout["lastEndFontSize"]) <= 0.1,
                f"last outage date/start/end presentation changed: {layout['lastDate']} {layout['lastStartTime']} {layout['lastEndTime']} {layout['lastState']}",
            )
            check(
                layout["lastSub"] == "00:03:30" and "awaria" not in layout["lastSub"],
                f"last outage caption should show only duration: {layout['lastSub']!r}",
            )
            check(
                layout["averageState"] == "ok"
                and layout["averageSub"] == ""
                and layout["averageWindow"] == "5"
                and layout["averageChart"]["present"] is True
                and layout["averageChart"]["viewBox"] == "0 0 100 40"
                and "°C" not in (layout["averageChart"]["ariaLabel"] or "")
                and (
                    (
                        scenario in ("healthy", "restored")
                        and layout["averagePoints"] == "6"
                        and layout["averageLatestAttr"] == "00:19:53"
                        and layout["averageSampleCount"] == "5"
                    )
                    or (
                        scenario == "long_history"
                        and layout["averagePoints"] == "24"
                        and layout["averageLatestAttr"] == "02:33:27"
                        and layout["averageSampleCount"] == "5"
                    )
                ),
                f"rolling average chart changed: scenario={scenario} state={layout['averageState']} points={layout['averagePoints']} latest={layout['averageLatestAttr']} chart={layout['averageChart']}",
            )
            check(
                layout["totalNumber"] == "6"
                and layout["totalUnit"] == "awarii"
                and layout["totalTime"] == "(01:41:59)",
                "total stats changed",
            )
        if scenario == "empty_history":
            check(
                layout["lastDate"] == ""
                and layout["lastState"] == "empty"
                and layout["averageState"] == "empty"
                and layout["averagePoints"] == "0"
                and layout["averageLatestAttr"] is None
                and layout["averageLatest"] == ""
                and layout["averageChart"]["present"] is False
                and layout["averageChart"]["linePath"] == ""
                and "Za mało zakończonych awarii" in layout["averageSub"],
                f"empty history must keep empty Last state and show insufficient average data without a line: last={layout['lastDate']}/{layout['lastState']} avg={layout['averageState']}/{layout['averageSub']}/{layout['averageChart']}",
            )
        if scenario == "degraded":
            check(
                layout["periodValues"] == ["91,00%", "96,50%", "99,50%"]
                and layout["periodTones"] == ["bad", "warn", "ok"],
                "degraded availability tones wrong",
            )
        if scenario == "runtime_ok":
            check(
                runtime["state"] == "ok"
                and runtime["active"] == "false"
                and layout["activeTiles"] == 0,
                "calculated runtime should not be active on grid",
            )
            check(
                runtime["mode"] == "calculated"
                and runtime["source"] == "estimate"
                and runtime["estimate"] == "true",
                "calculated runtime metadata wrong",
            )
            check(
                runtime["tag"] == ""
                and not layout["estimateTagPresent"]
                and runtime["clock"] == "05h:36min:00s",
                f"calculated runtime {runtime['tag']}/{runtime['clock']}",
            )
            check(
                {item["key"]: item["value"] for item in runtime["details"]} == ok_details,
                f"runtime ok details {runtime['details']}",
            )
            check(
                layout["periodValues"] == healthy_values and layout["periodTones"] == healthy_tones,
                "runtime changed availability",
            )
        elif scenario == "runtime_low_soc":
            check(
                runtime["state"] == "ok"
                and runtime["active"] == "false"
                and layout["activeTiles"] == 0,
                "low SOC runtime should be standard on grid",
            )
            check(
                runtime["tag"] == "" and runtime["clock"] == "00h:24min:00s",
                f"low SOC runtime {runtime['tag']}/{runtime['clock']}",
            )
            check(
                {item["key"]: item["value"] for item in runtime["details"]} == low_details,
                f"low SOC details {runtime['details']}",
            )
            check(
                layout["periodValues"] == healthy_values and layout["periodTones"] == healthy_tones,
                "low SOC changed availability",
            )
        elif scenario == "runtime_no_load":
            check(
                runtime["state"] == "no_load"
                and runtime["active"] == "false"
                and layout["activeTiles"] == 0,
                "no-load tile state wrong",
            )
            check(
                "Brak obciążenia" in runtime["text"] and "—" in runtime["text"],
                f"no-load message missing: {runtime['text']!r}",
            )
            check(
                "Infinity" not in runtime["text"]
                and "00:00:00" not in runtime["text"]
                and runtime["clock"] == "",
                "no-load rendered fake/infinite clock",
            )
            check(
                {item["key"]: item["value"] for item in runtime["details"]}
                == {
                    "capacity": "16 kWh",
                    "available_energy": "11,2 kWh",
                    "soc": "80%",
                    "range": "10–100%",
                    "load": "0 W",
                },
                f"no-load details {runtime['details']}",
            )
            check(
                layout["periodValues"] == healthy_values and layout["periodTones"] == healthy_tones,
                "no-load changed availability",
            )
        elif scenario == "runtime_not_configured":
            check(
                runtime["state"] == "not_configured"
                and runtime["active"] == "false"
                and layout["activeTiles"] == 0,
                f"not-configured state {runtime['state']}",
            )
            check(
                "Brak danych" in runtime["text"] and "—" in runtime["text"],
                f"not-configured placeholder missing: {runtime['text']!r}",
            )
            check("not_configured" not in runtime["text"], "raw backend status leaked")
        elif scenario == "runtime_unavailable":
            check(
                runtime["state"] == "unavailable"
                and runtime["active"] == "false"
                and layout["activeTiles"] == 0,
                f"unavailable state {runtime['state']}",
            )
            check(
                "Brak danych" in runtime["text"] and "—" in runtime["text"],
                f"unavailable placeholder missing: {runtime['text']!r}",
            )
    assert not failures, "\n".join(failures[:40])


def test_text_contrast_all_profiles_scenarios_and_widths(browser_metrics: dict) -> None:
    failures = []
    for rec in browser_metrics["records"]:
        if rec["contrast"]["checked"] < 10:
            failures.append(
                f"{rec['profile']} {rec['width']} {rec['scenario']}: only {rec['contrast']['checked']} text nodes checked"
            )
        for item in rec["contrast"]["low"]:
            failures.append(
                f"{rec['profile']} {rec['width']}px {rec['scenario']}: {item['cls']} contrast {item['ratio']} < {item['threshold']} ({item['color']} on rgb({item['bg']})) text={item['text']!r}"
            )
    assert not failures, "\n".join(failures[:40])


def test_computed_styles_use_real_halcyon_and_ha_fallback_tokens(browser_metrics: dict) -> None:
    profiles = json.loads(PROFILES_FILE.read_text(encoding="utf-8"))["profiles"]
    failures = []
    for name, profile in profiles.items():
        record = _record(browser_metrics, name, "healthy", 820)
        active = _record(browser_metrics, name, "active_outage", 820)
        styles = record["styles"]
        roles = _roles(profile, name)

        def check(condition: bool, message: str, name: str = name) -> None:
            if not condition:
                failures.append(f"{name}: {message}")

        for actual, expected, part in (
            (styles["card"]["backgroundColor"], roles["card_bg"], "card background"),
            (styles["title"]["color"], roles["ink"], "title color"),
            (styles["dot"], roles["live_dot"], "green grid pill dot"),
            (styles["standardTile"]["backgroundColor"], roles["tile_bg"], "tile surface"),
            (
                record["layout"]["disclosure"]["panelBackground"],
                roles["tile_bg"],
                "history panel surface",
            ),
            (styles["runtime"]["backgroundColor"], roles["tile_bg"], "standard runtime background"),
            (styles["runtime"]["color"], roles["ink"], "standard runtime ink"),
            (
                styles["availability"]["backgroundColor"],
                roles["tile_bg"],
                "availability panel surface",
            ),
            (styles["stat"]["backgroundColor"], roles["tile_bg"], "statistics panel surface"),
            (
                active["styles"]["runtime"]["backgroundColor"],
                roles["active_bg"],
                "active outage runtime background",
            ),
            (
                active["styles"]["runtime"]["color"],
                roles["active_ink"],
                "active outage runtime ink",
            ),
            (
                active["styles"]["sourceTile"]["backgroundColor"],
                roles["active_bg"],
                "active outage source background",
            ),
            (
                active["styles"]["sourceTile"]["color"],
                roles["active_ink"],
                "active outage source ink",
            ),
            (
                active["styles"]["statusTile"]["backgroundColor"],
                roles["active_bg"],
                "active outage status background",
            ),
        ):
            try:
                _assert_color(actual, expected, f"{name} {part}")
            except AssertionError as exc:
                failures.append(str(exc))
        check(
            _first_family(styles["title"]["fontFamily"]) == roles["heading_font"],
            f"title font {styles['title']['fontFamily']!r} != {roles['heading_font']!r}",
        )
        gradient = _token(profile, "hx-g")
        actual_gradient = active["styles"]["sourceTile"]["backgroundImage"]
        if gradient:
            check("gradient" in actual_gradient, f"Halcyon gradient missing: {actual_gradient!r}")
        else:
            check(
                actual_gradient == "none",
                f"unexpected active gradient without token: {actual_gradient!r}",
            )
        active_shadow = _token(profile, "halcyon-on-shadow")
        actual_shadow = active["styles"]["sourceTile"]["boxShadow"]
        if active_shadow and str(active_shadow).strip().lower() != "none":
            check(actual_shadow not in ("none", ""), "Halcyon active shadow missing")
        else:
            check(
                actual_shadow == "none",
                f"unexpected active shadow without token: {actual_shadow!r}",
            )
        tile_shadow = _token(profile, "halcyon-tile-shadow")
        actual_tile_shadow = styles["standardTile"]["boxShadow"]
        if tile_shadow and str(tile_shadow).strip().lower() != "none":
            check(actual_tile_shadow not in ("none", ""), "Halcyon tile shadow missing")
        else:
            check(
                actual_tile_shadow == "none",
                f"unexpected tile shadow without token: {actual_tile_shadow!r}",
            )
    assert not failures, "\n".join(failures[:40])


def test_editor_layouts_four_themes_six_widths_without_overflow(browser_metrics: dict) -> None:
    layouts = browser_metrics.get("editorLayouts") or []
    profiles = json.loads(PROFILES_FILE.read_text(encoding="utf-8"))["profiles"]
    assert browser_metrics.get("errors") == []
    assert len(layouts) == len(KEY_PROFILES) * len(RESPONSIVE_WIDTHS)
    seen = {(item["profile"], item["width"]) for item in layouts}
    assert seen == {(profile, width) for profile in KEY_PROFILES for width in RESPONSIVE_WIDTHS}
    failures = []
    expected_order = [
        "Karta Power Outages",
        "Czas podtrzymania",
        "Dane pomiarowe",
        "Magazyn energii",
        "Powiadomienia",
    ]
    for record in layouts:
        label = f"{record['profile']} {record['width']}px editor"
        profile = profiles[record["profile"]]
        roles = _roles(profile, record["profile"])

        def check(condition: bool, message: str, label: str = label) -> None:
            if not condition:
                failures.append(f"{label}: {message}")

        check(record["connected"] is True, "custom element not connected")
        section_order = record["sectionOrder"]
        layout_position = (
            section_order.index("Widoczność i kolejność")
            if "Widoczność i kolejność" in section_order
            else -1
        )
        check(
            section_order[:5] == expected_order
            and layout_position > section_order.index("Powiadomienia"),
            f"section hierarchy {section_order[:9]}",
        )
        check(
            not record["wraps"]["duplicateIds"],
            f"duplicate DOM ids {record['wraps']['duplicateIds']}",
        )
        check(
            not record["wraps"]["issues"], f"label/help/aria issues {record['wraps']['issues'][:4]}"
        )
        check(
            record["wraps"]["wraps"] >= 9, f"expected field wraps, got {record['wraps']['wraps']}"
        )
        check(
            all(
                fs["display"] == "block" and fs["legendDisplay"] == "block"
                for fs in record["fieldsets"]
            ),
            "fieldset/legend not block layout",
        )
        check(
            all(fs["gap"] is not None and fs["gap"] >= -0.5 for fs in record["fieldsets"]),
            f"legend overlaps fieldset body {[fs['gap'] for fs in record['fieldsets']]}",
        )
        check(
            all(
                fs["legendBottom"] is not None
                and fs["bodyTop"] is not None
                and fs["legendBottom"] <= fs["bodyTop"] + 0.5
                for fs in record["fieldsets"]
            ),
            "legend vertical overlap",
        )
        check(not record["overflow"], f"editor overflow {record['overflow'][:3]}")
        check(not record["clipped"], f"editor clipped content {record['clipped'][:3]}")
        check(record["documentOverflow"] is False, "document horizontal overflow")
        expected_width = min(record["width"], 760)
        check(
            abs(record["editorWidth"] - expected_width) <= 2,
            f"editor width {record['editorWidth']} != {expected_width}",
        )
        check(
            record["preview"] is not None
            and record["preview"]["state"] == "ok"
            and record["preview"]["value"] == "05:36:00",
            f"preview {record['preview']}",
        )
        check(
            "16 kWh" in record["sourcesText"] or "16" in record["sourcesText"],
            "capacity value missing from sources panel",
        )
        check(
            "binary_sensor.synthetic_grid" in record["sourcesText"]
            and "sensor.synthetic_battery_soc" in record["sourcesText"],
            "real entity ids missing from sources panel",
        )
        check(
            "profile" not in record["bodyText"].lower()
            and "deye" not in record["bodyText"].lower()
            and "sprawno" not in record["bodyText"].lower(),
            "legacy profile/efficiency copy leaked into editor",
        )
        check(len(record["pickers"]) == 3, f"expected 3 real pickers, got {len(record['pickers'])}")
        check(
            {p["field"] for p in record["pickers"]} == {"grid_entity", "load_entity", "soc_entity"},
            "picker fields wrong",
        )
        check(
            all(p["label"] and p["hasHass"] and p["domains"] for p in record["pickers"]),
            "picker contract incomplete",
        )
        expected_columns = 2 if record["width"] >= 768 else 1
        check(
            record["measurementsColumns"] == expected_columns,
            f"measurement columns {record['measurementsColumns']} != {expected_columns}",
        )
        check(
            record["storageColumns"] == expected_columns,
            f"storage columns {record['storageColumns']} != {expected_columns}",
        )
        check(
            record["contrast"]["checked"] >= 10 and not record["contrast"]["low"],
            f"editor contrast issues {record['contrast']['low'][:3]}",
        )

        styles = record["styles"]
        if profile.get("ha-color-form-background"):
            expected_form_bg = profile["ha-color-form-background"]
        elif profile.get("halcyon-surface-3"):
            expected_form_bg = profile["halcyon-surface-3"]
        elif profile.get("input-fill-color"):
            expected_form_bg = profile["input-fill-color"]
        else:
            expected_form_bg = roles["tile_bg"]
        try:
            _assert_color(styles["inputBg"], expected_form_bg, f"{label} input background")
            _assert_color(styles["sectionBg"], roles["tile_bg"], f"{label} section surface")
            _assert_color(
                styles["buttonBg"], roles["active_bg"], f"{label} primary button background"
            )
            _assert_color(styles["inputColor"], roles["ink"], f"{label} input text")
        except AssertionError as exc:
            failures.append(str(exc))
        check(
            _first_family(styles["editorFont"]) == roles["body_font"],
            f"editor font {styles['editorFont']!r} != {roles['body_font']!r}",
        )
        check(
            _first_family(styles["inputFont"]) == roles["body_font"],
            f"input font {styles['inputFont']!r}",
        )
        expected_radius = _expected_radius(profile, "ha-border-radius-md", 12.0)
        actual_radius = float(str(styles["inputRadius"]).replace("px", ""))
        check(
            abs(actual_radius - expected_radius) <= 0.6,
            f"input radius {styles['inputRadius']} != {expected_radius}",
        )
        check(styles["inputHeight"] >= 36, f"input height too small: {styles['inputHeight']}")
        check(
            styles["inputBorder"] not in ("", "rgba(0, 0, 0, 0)", "transparent"),
            "input border missing",
        )
        check(
            styles["helpColor"] not in ("", "rgba(0, 0, 0, 0)", "transparent"),
            "helper text color missing",
        )
        check(
            styles["pickerInputBg"] not in ("", "rgba(0, 0, 0, 0)", "transparent"),
            "entity picker input background missing",
        )
    assert not failures, "\n".join(failures[:50])


def test_visual_editor_workflow_labels_validation_notifications_and_persistence(
    browser_metrics: dict,
) -> None:
    workflow = browser_metrics.get("editorWorkflow") or {}
    assert workflow, "editor workflow results missing"
    assert browser_metrics.get("errors") == []
    initial = workflow["initial"]
    assert initial["sectionOrder"][:5] == [
        "Karta Power Outages",
        "Czas podtrzymania",
        "Dane pomiarowe",
        "Magazyn energii",
        "Powiadomienia",
    ]
    assert not initial["wraps"]["duplicateIds"] and not initial["wraps"]["issues"]
    pickers = {item["field"]: item for item in initial["pickers"]}
    assert set(pickers) == {"grid_entity", "load_entity", "soc_entity"}
    assert pickers["grid_entity"]["label"] == "Stan zasilania z sieci"
    assert pickers["grid_entity"]["domains"] == ["binary_sensor"]
    assert pickers["load_entity"]["label"] == "Aktualne obciążenie domu"
    assert pickers["load_entity"]["domains"] == ["sensor"]
    assert pickers["soc_entity"]["label"] == "Aktualny SOC baterii"
    assert pickers["soc_entity"]["domains"] == ["sensor"]
    assert all(p["hasHass"] and p["optionCount"] >= 1 for p in pickers.values())
    assert pickers["grid_entity"]["optionCount"] >= 2
    assert (
        pickers["load_entity"]["optionCount"] >= 10 and pickers["soc_entity"]["optionCount"] >= 10
    )
    numbers = {item["field"]: item for item in initial["numbers"]}
    assert numbers["capacity_value"]["value"] == "16"
    assert numbers["min_soc"]["value"] == "10"
    assert numbers["max_soc"]["value"] == "100"
    fields = {item["field"]: item for item in initial["fields"]}
    assert fields["capacity_unit"]["options"] == ["kWh", "Wh"]
    assert fields["capacity_source"]["options"] == ["manual", "entity"]
    assert "mode" not in fields and "profile" not in fields and "efficiency" not in fields
    assert initial["preview"]["state"] == "ok" and initial["preview"]["value"] == "05:36:00"
    assert "binary_sensor.synthetic_grid" in initial["sourcesText"]
    assert "sensor.synthetic_house_load" in initial["sourcesText"]
    assert "sensor.synthetic_battery_soc" in initial["sourcesText"]
    assert initial["notifications"] == [
        {"kind": "outage", "title": "Powiadomienie o awarii"},
        {"kind": "restore", "title": "Powiadomienie o powrocie"},
        {"kind": "soc", "title": "Powiadomienia o progach SOC"},
    ]
    assert initial["notificationTitle"] == "Awaria zasilania"
    assert initial["emptyThresholdText"]
    for forbidden in (
        "Deye",
        "SE-F16",
        "Sprawność",
        "Liczba modułów",
        "Rozpoznany profil",
        "Automatyczne obliczanie",
    ):
        assert forbidden not in initial["bodyText"], f"legacy text present in editor: {forbidden}"
    assert initial["config"]["notifications"]["soc_thresholds"] == []

    source_entity = workflow["capacitySourceEntity"]
    assert source_entity["config"]["runtime"]["capacity_source"] == "entity"
    assert "capacity_entity" in {item["field"] for item in source_entity["pickers"]}
    assert "capacity_value" not in {item["field"] for item in source_entity["numbers"]}
    assert "capacity_value" not in {item["field"] for item in source_entity["fields"]}
    assert (
        next(p for p in source_entity["pickers"] if p["field"] == "capacity_entity")["label"]
        == "Encja pojemności magazynu"
    )
    assert source_entity["wraps"]["issues"] == []

    capacity_entity = workflow["capacityEntity"]
    assert (
        capacity_entity["config"]["runtime"]["capacity_entity"]
        == "sensor.synthetic_battery_capacity"
    )
    assert capacity_entity["config"]["runtime"]["capacity_source"] == "entity"
    assert (
        capacity_entity["preview"]["state"] == "ok"
        and capacity_entity["preview"]["value"] == "05:36:00"
    )
    assert "sensor.synthetic_battery_capacity" in capacity_entity["sourcesText"]
    assert "Wh" in capacity_entity["sourcesText"]

    entity_sources = workflow["entitySources"]
    runtime_cfg = entity_sources["config"]["runtime"]
    assert (
        runtime_cfg["min_soc_source"] == "entity"
        and runtime_cfg["min_soc_entity"] == "number.synthetic_min_soc"
    )
    assert (
        runtime_cfg["max_soc_source"] == "entity"
        and runtime_cfg["max_soc_entity"] == "sensor.synthetic_max_soc"
    )
    assert {
        "grid_entity",
        "load_entity",
        "soc_entity",
        "capacity_entity",
        "min_soc_entity",
        "max_soc_entity",
    } == {item["field"] for item in entity_sources["pickers"]}
    assert (
        entity_sources["preview"]["state"] == "ok"
        and entity_sources["preview"]["value"] == "05:36:00"
    )
    assert (
        "number.synthetic_min_soc" in entity_sources["sourcesText"]
        and "sensor.synthetic_max_soc" in entity_sources["sourcesText"]
    )
    assert entity_sources["wraps"]["issues"] == []

    assert workflow["invalidCapacityEvents"] == 0
    invalid_capacity = workflow["invalidCapacity"]
    assert "Wpisz poprawną wartość." in invalid_capacity["notificationErrorTexts"]
    assert (
        next(item for item in invalid_capacity["numbers"] if item["field"] == "capacity_value")[
            "ariaInvalid"
        ]
        == "true"
    )
    assert workflow["invalidOutline"]["outlineStyle"] == "solid"
    assert workflow["invalidOutline"]["outlineWidth"] == "2px"
    assert workflow["invalidOutline"]["outlineOffset"] == "2px"

    capacity_wh = workflow["capacityWh"]
    assert capacity_wh["config"]["runtime"]["capacity_value"] == 16000
    assert capacity_wh["config"]["runtime"]["capacity_unit"] == "Wh"
    assert capacity_wh["preview"]["state"] == "ok" and capacity_wh["preview"]["value"] == "05:36:00"
    assert "11,2 kWh" in capacity_wh["preview"]["detail"]

    assert workflow["socRangeEvents"] == 0
    assert (
        "Minimalny SOC musi być niższy niż maksymalny."
        in workflow["socRangeError"]["notificationErrorTexts"]
    )
    assert (
        next(item for item in workflow["socRangeError"]["numbers"] if item["field"] == "max_soc")[
            "ariaInvalid"
        ]
        == "true"
    )
    valid_numbers = workflow["validNumbers"]["config"]["runtime"]
    assert valid_numbers["min_soc"] == 10 and valid_numbers["max_soc"] == 95
    assert valid_numbers["capacity_value"] == 16 and valid_numbers["capacity_unit"] == "kWh"
    assert workflow["focusStyle"]["outlineStyle"] == "solid"
    assert workflow["focusStyle"]["outlineWidth"] == "2px"
    assert workflow["focusStyle"]["outlineOffset"] == "2px"
    assert workflow["focusStyle"]["outlineColor"] not in ("", "rgba(0, 0, 0, 0)", "transparent")

    first_id = workflow["firstId"]
    second_id = workflow["secondId"]
    assert isinstance(first_id, str) and first_id and first_id != second_id
    added = workflow["afterAddOne"]
    assert len(added["thresholds"]) == 1
    added_item = added["thresholds"][0]
    assert (
        added_item["id"] == first_id and added_item["soc"] == "80" and added_item["enabled"] is True
    )
    assert added["config"]["notifications"]["soc_thresholds"][0]["id"] == first_id

    single = workflow["singleThreshold"]
    assert len(single["thresholds"]) == 1
    single_item = single["thresholds"][0]
    assert (
        single_item["id"] == first_id
        and single_item["soc"] == "15"
        and single_item["name"] == "Rezerwa krytyczna"
    )
    assert single_item["message"] == "Poziom baterii {soc}%. Pozostało około {runtime}."
    assert single["config"]["notifications"]["soc_thresholds"][0]["id"] == first_id

    two = workflow["afterAddTwo"]
    assert len(two["thresholds"]) == 2 and {item["id"] for item in two["thresholds"]} == {
        first_id,
        second_id,
    }
    assert workflow["duplicateEvents"] == 0
    assert "Progi SOC muszą być unikalne." in workflow["duplicateError"]["notificationErrorTexts"]
    duplicate_config = workflow["duplicateError"]["config"]["notifications"]["soc_thresholds"]
    assert sorted(item["soc"] for item in duplicate_config) == [15, 80]

    many = workflow["multipleThresholds"]
    assert len(many["thresholds"]) == 5
    socs = [int(item["soc"]) for item in many["thresholds"]]
    assert socs == sorted(socs, reverse=True) and socs == [80, 70, 60, 50, 15]
    ids = [item["id"] for item in many["thresholds"]]
    assert len(ids) == len(set(ids)) and first_id in ids and second_id in ids
    assert (
        workflow["disabledThreshold"]["config"]["notifications"]["soc_thresholds"][-1]["enabled"]
        is False
    )

    assert workflow["titleErrorEvents"] == 0
    assert "To pole jest wymagane." in workflow["notificationTitleError"]["notificationErrorTexts"]
    assert (
        workflow["notificationTitleError"]["config"]["notifications"]["restore"]["title"]
        == "Powrót zasilania"
    )
    assert workflow["disabledOutage"]["config"]["notifications"]["restore"]["enabled"] is False
    final = workflow["finalSnapshot"]
    assert final["config"]["notifications"]["outage"]["enabled"] is False
    assert final["config"]["notifications"]["restore"]["enabled"] is False
    assert len(final["config"]["notifications"]["soc_thresholds"]) == 5
    assert any(
        item["enabled"] is False for item in final["config"]["notifications"]["soc_thresholds"]
    )
    assert workflow["eventsCount"] >= 10

    saves = workflow["settingsSaves"]
    assert saves, "no settings_save calls observed"
    assert all(msg["type"] == "power_outages/settings_save" for msg in saves)
    last_save = saves[-1]
    assert (
        last_save["runtime"]["capacity_value"] == 16
        and last_save["runtime"]["capacity_unit"] == "kWh"
    )
    assert last_save["runtime"]["min_soc"] == 10 and last_save["runtime"]["max_soc"] == 95
    assert [item["id"] for item in last_save["notifications"]["soc_thresholds"]] == ids
    assert last_save["notifications"]["outage"]["enabled"] is False
    assert last_save["notifications"]["restore"]["enabled"] is False

    reopened = workflow["reopened"]
    assert reopened["config"]["runtime"] == final["config"]["runtime"]
    assert [item["id"] for item in reopened["thresholds"]] == ids
    assert len(reopened["thresholds"]) == 5
    assert reopened["preview"]["state"] == "ok" and reopened["preview"]["value"] == "05:36:00"
    assert reopened["wraps"]["issues"] == []

    long_names = workflow["longNames"]
    assert long_names["overflow"] == []
    assert long_names["snapshot"]["wraps"]["issues"] == []
    assert long_names["snapshot"]["preview"]["state"] == "ok"


def test_history_disclosure_keyboard_click_animation_and_reduced_motion(
    browser_metrics: dict,
) -> None:
    failures = []
    results = browser_metrics["disclosure"]
    expected_keys = {f"{profile}:{width}" for profile in KEY_PROFILES for width in (1280, 430, 380)}
    if set(results) != expected_keys:
        failures.append(f"disclosure matrix incomplete: {sorted(set(results) ^ expected_keys)}")
    for key in sorted(expected_keys):
        result = results.get(key, {})
        label = key
        if "error" in result:
            failures.append(f"{label}: {result['error']}")
            continue

        def check(condition: bool, message: str, label: str = label) -> None:
            if not condition:
                failures.append(f"{label}: {message}")

        before = result.get("before") or {}
        after_enter = result.get("afterEnter") or {}
        after_space = result.get("afterSpace") or {}
        after_click_collapse = result.get("afterClickCollapse") or {}
        after_click_expand = result.get("afterClickExpand") or {}
        check(before.get("present") is True, "disclosure missing")
        check(
            before.get("tagName") == "button" and before.get("type") == "button",
            "header is not native button",
        )
        check(
            before.get("expanded") == "true" and before.get("panelExpanded") == "true",
            "initial expanded state wrong",
        )
        check(
            before.get("controls") == "po-history-body" == before.get("bodyId"),
            "aria-controls/body id mismatch",
        )
        check(
            before.get("bodyRole") == "region"
            and before.get("bodyLabelledby") == before.get("titleId"),
            "history body semantics wrong",
        )
        check(before.get("bodyHidden") is False, "body hidden initially")
        check(
            before.get("iconName") == "mdi:history"
            and before.get("chevronName") == "mdi:chevron-down",
            "history icons wrong",
        )
        check(before.get("rows", 0) == 6, "history rows missing")
        check(before.get("toggleFocused") is True, "disclosure not focused")
        check(before.get("focusVisible") is True, "focused disclosure not :focus-visible")
        check(
            before.get("toggleOutlineStyle") == "solid"
            and before.get("toggleOutlineWidth") == "2px"
            and before.get("toggleOutlineOffset") == "2px",
            "disclosure focus outline wrong",
        )
        check(
            before.get("toggleOutlineColor") not in ("", "rgba(0, 0, 0, 0)", "transparent"),
            "disclosure focus color missing",
        )
        check(
            before.get("chevronTransitionProperty") == "transform",
            f"chevron transition property {before.get('chevronTransitionProperty')!r}",
        )
        check(
            before.get("chevronTransitionDuration") not in ("", "0s"),
            "chevron transition duration missing",
        )
        check(
            abs(_transform_rotation_degrees(before.get("chevronTransform", "")) - 180.0) <= 1.5,
            f"expanded chevron must point up, initial rotation {before.get('chevronTransform')!r}",
        )
        check(
            set(before.get("toggleClasses", "").split())
            == {"po-tile-head", "po-panel-head", "po-history-toggle"}
            and before.get("titleClasses") == "po-tile-name"
            and before.get("iconWellClasses") == "po-icon-well"
            and before.get("chevronPresent") is True,
            f"history header shared tile classes wrong: {before.get('toggleClasses')}/{before.get('titleClasses')}/{before.get('iconWellClasses')}",
        )
        check(
            before.get("panelBackground")
            == before.get("bodyBackground")
            == before.get("toggleBackground"),
            "history backgrounds not unified",
        )
        check(
            abs(_transform_rotation_degrees(after_enter.get("chevronTransform", ""))) <= 1.5,
            "collapsed chevron does not point down",
        )
        check(
            after_enter.get("expanded") == "false" and after_enter.get("panelExpanded") == "false",
            "Enter did not collapse",
        )
        check(
            after_enter.get("bodyHidden") is True
            and after_enter.get("bodyDisplay") == "none"
            and after_enter.get("bodyHeight") == 0,
            "collapsed body still visible",
        )
        check(
            after_enter.get("rows") == before.get("rows")
            and after_enter.get("rowIds") == before.get("rowIds"),
            "collapse lost rows/state",
        )
        check(
            after_enter.get("panelHeight", 99999) < before.get("panelHeight", 0),
            "collapsed panel not shorter",
        )
        check(after_enter.get("toggleFocused") is True, "focus lost after Enter")
        check(
            after_space.get("expanded") == "true" and after_space.get("panelExpanded") == "true",
            "Space did not expand",
        )
        check(
            after_space.get("bodyHidden") is False and after_space.get("bodyHeight", 0) > 0,
            "expanded body not visible",
        )
        check(
            after_space.get("rows") == before.get("rows")
            and after_space.get("rowIds") == before.get("rowIds"),
            "re-expand lost rows/state",
        )
        check(
            abs(_transform_rotation_degrees(after_space.get("chevronTransform", "")) - 180.0)
            <= 1.5,
            "expanded chevron does not point up",
        )
        check(
            after_click_collapse.get("expanded") == "false"
            and after_click_collapse.get("bodyHidden") is True,
            "click did not collapse",
        )
        check(after_click_collapse.get("rows") == before.get("rows"), "click collapse lost rows")
        check(
            abs(_transform_rotation_degrees(after_click_collapse.get("chevronTransform", "")))
            <= 1.5,
            "click collapse chevron not down",
        )
        check(
            after_click_expand.get("expanded") == "true"
            and after_click_expand.get("bodyHidden") is False,
            "second click did not expand",
        )
        check(after_click_expand.get("rows") == before.get("rows"), "click expand lost rows")
        check(
            abs(_transform_rotation_degrees(after_click_expand.get("chevronTransform", "")) - 180.0)
            <= 1.5,
            "click expand chevron not up",
        )

    reduced = browser_metrics.get("reducedMotionRule", {})
    if reduced.get("matches") is not False:
        failures.append("normal browser unexpectedly prefers reduced motion")
    if reduced.get("hasReduceRule") is not True:
        failures.append("reduced-motion rule for history chevron not found")
    if reduced.get("hasEditorReduceRule") is not True:
        failures.append("reduced-motion rule for editor controls not found")
    assert not failures, "\n".join(failures[:50])


def test_hover_feedback_follows_theme_tokens(browser_metrics: dict) -> None:
    hovers = browser_metrics.get("hovers") or {}
    assert browser_metrics.get("errors") == []
    for key in ("standard", "active", "history"):
        result = hovers.get(key) or {}
        assert "error" not in result, f"{key} hover failed: {result}"
        before = result["before"]
        after = result["after"]
        assert before != after, f"{key} hover produced no visual change"
        assert any(
            before[prop] != after[prop]
            for prop in ("backgroundColor", "color", "boxShadow", "backgroundImage")
        )


def test_required_documentation_screenshots_exist_and_are_real_png(browser_metrics: dict) -> None:
    images = ROOT / "docs" / "images"
    failures = []
    for filename in {
        **_screenshot_specs(),
        **_screenshot_specs_310(),
        **_screenshot_specs_311(),
        **_screenshot_specs_312(),
        **_screenshot_specs_313(),
        **_screenshot_specs_314(),
        **_screenshot_specs_315(),
        **_screenshot_specs_320(),
        **_screenshot_specs_321(),
        **_screenshot_specs_322(),
        **_screenshot_specs_330(),
        **_screenshot_specs_331(),
        "power-outages-3.1.2-history-after-refresh.png": {},
    }:
        path = images / filename
        if not path.exists():
            failures.append(f"missing screenshot {filename}")
            continue
        data = path.read_bytes()
        if len(data) < 5000:
            failures.append(f"screenshot too small {filename}: {len(data)} bytes")
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            failures.append(f"screenshot is not PNG: {filename}")
        width = int.from_bytes(data[16:20], "big")
        height = int.from_bytes(data[20:24], "big")
        compact_panel = filename in {
            "power-outages-3.1-runtime-normal.png",
            "power-outages-3.1-runtime-outage.png",
            "power-outages-3.1-availability-panel.png",
            "power-outages-3.1-statistics-panel.png",
            "power-outages-3.1-editor-visibility-order.png",
            "power-outages-3.1.1-source-outage-tiles.png",
            "power-outages-3.1.1-runtime-expanded.png",
            "power-outages-3.1.1-runtime-collapsed.png",
            "power-outages-3.1.1-availability-panel.png",
            "power-outages-3.1.1-statistics-panel.png",
            "power-outages-3.1.2-history-icon.png",
            "power-outages-3.1.2-history-collapsed.png",
            "power-outages-3.1.2-availability-halcyon-dark.png",
            "power-outages-3.1.2-availability-halcyon-light.png",
            "power-outages-3.1.2-availability-ha-default-dark.png",
            "power-outages-3.1.2-availability-ha-default-light.png",
            "power-outages-3.1.2-availability-mobile.png",
            "power-outages-3.1.3-availability-50-50.png",
            "power-outages-3.1.3-availability-rings-order.png",
            "power-outages-3.1.3-availability-hover-today.png",
            "power-outages-3.1.3-availability-hover-month.png",
            "power-outages-3.1.3-availability-hover-year.png",
            "power-outages-3.1.3-availability-values-counts.png",
            "power-outages-3.1.3-statistics-headers.png",
            "power-outages-3.1.3-last-outage-duration.png",
            "power-outages-3.1.4-availability.png",
            "power-outages-3.1.4-availability-captions.png",
            "power-outages-3.1.4-statistics-2plus1.png",
            "power-outages-3.1.4-statistics-2plus1-light.png",
            "power-outages-3.1.5-history-header.png",
            "power-outages-3.1.5-history-collapsed.png",
            "power-outages-3.1.5-history-expanded.png",
            "power-outages-3.1.5-availability.png",
            "power-outages-3.1.5-availability-rings.png",
            "power-outages-3.1.5-last.png",
            "power-outages-3.1.5-average-chart.png",
            "power-outages-3.1.5-total.png",
            "power-outages-3.2.0-availability-halcyon-dark.png",
            "power-outages-3.2.0-availability-halcyon-light.png",
            "power-outages-3.2.0-availability-hover.png",
            "power-outages-3.2.0-average-tile.png",
            "power-outages-3.2.1-availability-halcyon-dark.png",
            "power-outages-3.2.1-availability-halcyon-light.png",
            "power-outages-3.2.1-availability-bottom-margin.png",
            "power-outages-3.2.1-availability-hover.png",
            "power-outages-3.2.1-average-tile.png",
            "power-outages-3.2.2-availability-margin-halcyon-dark-640.png",
            "power-outages-3.2.2-availability-margin-halcyon-dark-390.png",
            "power-outages-3.2.2-availability-margin-halcyon-dark-360.png",
            "power-outages-3.2.2-availability-margin-halcyon-light-640.png",
            "power-outages-3.2.2-availability-margin-halcyon-light-390.png",
            "power-outages-3.2.2-availability-margin-halcyon-light-360.png",
            "power-outages-3.3.0-runtime-expanded-halcyon-dark.png",
            "power-outages-3.3.0-runtime-collapsed-halcyon-light.png",
            "power-outages-3.3.0-runtime-arrows-compare.png",
            "power-outages-3.3.0-runtime-mobile.png",
            "power-outages-3.3.0-runtime-desktop.png",
            "power-outages-3.3.1-layout-editor-halcyon-dark-640.png",
            "power-outages-3.3.1-layout-editor-halcyon-light-390.png",
            "power-outages-3.3.1-layout-editor-ha-default-dark-360.png",
            "power-outages-3.3.1-layout-editor-ha-default-light-1440.png",
        }
        if filename in {
            "power-outages-3.1.2-history-icon.png",
            "power-outages-3.1.2-history-collapsed.png",
            "power-outages-3.1.5-history-collapsed.png",
        }:
            min_width, min_height = 500, 100
        else:
            min_width, min_height = (500, 180) if compact_panel else (300, 300)
        if width < min_width or height < min_height:
            failures.append(f"screenshot dimensions too small {filename}: {width}x{height}")
    assert not failures, "\n".join(failures)


# ---------------------------------------------------------------------------
# Power Outages 3.1 targeted visual verification (the periodic full suite above
# remains available for exhaustive profile/width/scenario verification).
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def targeted_browser_metrics() -> dict:
    if not FIREFOX.exists():
        message = f"Firefox not available at {FIREFOX}"
        if os.environ.get("POWER_OUTAGES_REQUIRE_BROWSER_TESTS") == "1":
            pytest.fail(message)
        pytest.skip(message)
    pytest_socket.enable_socket()
    try:
        capture_env = os.environ.get("POWER_OUTAGES_SCREENSHOT_DIR")
        metrics = run_browser_suite(
            pathlib.Path(capture_env) if capture_env else None,
            run_options={
                "mode": "targeted",
                "profiles": list(KEY_PROFILES),
                "scenarios": ["runtime_ok", "active_outage"],
                "widths": [360, 390, 430, 640, 768, 1024, 1440],
            },
            screenshot_specs={
                **_screenshot_specs_322(),
                **_screenshot_specs_330(),
                **_screenshot_specs_331(),
            },
        )
    finally:
        pytest_socket.disable_socket(allow_unix_socket=True)
    dump_path = os.environ.get("POWER_OUTAGES_METRICS_DUMP")
    if dump_path:
        pathlib.Path(dump_path).write_text(
            json.dumps(metrics, ensure_ascii=False), encoding="utf-8"
        )
    return metrics


def test_320_targeted_visual_matrix_and_screenshots(targeted_browser_metrics: dict) -> None:
    metrics = targeted_browser_metrics
    assert "fatal" not in metrics, metrics.get("fatal")
    assert metrics.get("errors") == [], metrics.get("errors")
    records = metrics["records"]
    targeted_widths = (360, 390, 430, 640, 768, 1024, 1440)
    assert len(records) == len(KEY_PROFILES) * 2 * len(targeted_widths)
    seen = {(item["profile"], item["scenario"], item["width"]) for item in records}
    assert seen == {
        (profile, scenario, width)
        for profile in KEY_PROFILES
        for scenario in ("runtime_ok", "active_outage")
        for width in targeted_widths
    }
    profiles = json.loads(PROFILES_FILE.read_text(encoding="utf-8"))["profiles"]
    period_labels = _expected_period_labels()
    failures: list[str] = []
    expected_roles = [
        "power-source",
        "outage-status",
        "battery-runtime",
        "history",
        "availability",
        "statistics",
    ]
    for rec in records:
        label = f"{rec['profile']} {rec['width']}px {rec['scenario']}"
        layout = rec["layout"]
        header = layout["header"]
        runtime = layout["runtime"]
        panel = layout["panelStyles"]
        source_layout = layout["sourceLayout"]
        styles = rec["styles"]
        roles = _roles(profiles[rec["profile"]], rec["profile"])

        def check(condition: bool, message: str, use_label: str = label) -> None:
            if not condition:
                failures.append(f"{use_label}: {message}")

        check(not layout["overflow"], f"horizontal overflow {layout['overflow'][:2]}")
        check(not layout["clipped"], f"clipped content {layout['clipped'][:2]}")
        check(not layout["overlap"], f"overlapping blocks {layout['overlap'][:2]}")
        check(abs(layout["cardWidth"] - rec["width"]) <= 1.5, "card width mismatch")
        check(
            layout["heroCount"] == 2 and layout["heroColumns"] == 2,
            "source/status do not share row",
        )
        check(layout["periodLabels"] == period_labels, f"period labels {layout['periodLabels']}")
        check(
            layout["statLabels"] == ["Ostatnio", "Średnio", "Łącznie"],
            f"stat labels {layout['statLabels']}",
        )
        check(not layout["hasBrand"], "retired brand/subtitle present")
        check(
            not layout["hasLegacySectionHeadings"], "removed standalone section headings rendered"
        )
        check(
            layout["visibleRoles"] == expected_roles,
            f"default layout order {layout['visibleRoles']}",
        )
        spacing = layout["spacing"]
        layout_gap = spacing["layout"]
        stats_gap = spacing["stats"]
        check(
            layout_gap is not None
            and stats_gap is not None
            and layout_gap["rowGap"] > 0.5
            and abs(layout_gap["rowGap"] - layout_gap["columnGap"]) <= 0.05
            and abs(stats_gap["rowGap"] - layout_gap["rowGap"]) <= 0.05
            and abs(stats_gap["columnGap"] - layout_gap["columnGap"]) <= 0.05,
            f"layout and statistics gaps must share one Halcyon token: layout={layout_gap} stats={stats_gap}",
        )
        main_rects = {item["role"]: item["rect"] for item in spacing["mainRects"]}
        if all(role in main_rects and main_rects[role] is not None for role in expected_roles):
            src_r = main_rects["power-source"]
            status_r = main_rects["outage-status"]
            runtime_r = main_rects["battery-runtime"]
            history_r = main_rects["history"]
            availability_r = main_rects["availability"]
            statistics_r = main_rects["statistics"]
            col_gap = layout_gap["columnGap"]
            row_gap = layout_gap["rowGap"]
            check(
                abs((status_r["left"] - src_r["right"]) - col_gap) <= 1.0
                and abs((runtime_r["top"] - max(src_r["bottom"], status_r["bottom"])) - row_gap)
                <= 1.0
                and abs((history_r["top"] - runtime_r["bottom"]) - row_gap) <= 1.0
                and abs((availability_r["top"] - history_r["bottom"]) - row_gap) <= 1.0
                and abs((statistics_r["top"] - availability_r["bottom"]) - row_gap) <= 1.0,
                f"main tile gaps differ from --po-gap={row_gap}/{col_gap}: source/status={src_r}/{status_r} runtime={runtime_r} history={history_r} availability={availability_r} statistics={statistics_r}",
            )
        stat_rects = spacing["statRects"]
        if len(stat_rects) == 3 and all(rect is not None for rect in stat_rects):
            check(
                abs((stat_rects[1]["left"] - stat_rects[0]["right"]) - layout_gap["columnGap"])
                <= 1.0
                and abs((stat_rects[2]["top"] - stat_rects[0]["bottom"]) - layout_gap["rowGap"])
                <= 1.0
                and abs((stat_rects[1]["left"] - stat_rects[2]["right"]) - layout_gap["columnGap"])
                <= 1.0
                and abs(stat_rects[2]["left"] - stat_rects[0]["left"]) <= 1.0
                and abs(stat_rects[2]["width"] - stat_rects[0]["width"]) <= 1.0
                and abs(stat_rects[2]["height"] - stat_rects[0]["height"]) <= 1.5,
                f"statistics tiles must be three equal independent tiles with the shared gap: {stat_rects} gap={layout_gap}",
            )

        # Header geometry: title left, pill left beneath it, green dot and spacing.
        check(
            abs(header["pillLeft"] - header["titleLeft"]) <= 1.5, "pill not left aligned with title"
        )
        check(header["pillTop"] >= header["titleBottom"] - 0.5, "pill overlaps title")
        check(header["headMarginBottom"] >= 4, "header bottom margin too small")
        check(header["topRowMarginBottom"] >= 4, "header-to-content gap too small")
        check(
            header["headMarginTop"] >= 0 and abs(header["headLeft"] - header["titleLeft"]) <= 1.5,
            "header alignment",
        )
        check(
            header["pillHeight"] >= 24 and header["pillPaddingLeft"] > 0,
            "pill padding/height invalid",
        )
        check(
            header["dotWidth"] >= 4 and header["dotHeight"] >= 4 and layout["pillDotVisible"],
            "green pill dot missing",
        )
        check(
            header["gapTitleBottomToPillTop"] >= 0 and header["gapTopRowBottomToHeroTop"] >= 2,
            "header spacing invalid",
        )
        check(
            layout["pillText"] in ("Praca z sieci", "Praca z magazynu energii"), "pill text missing"
        )
        check(layout["pillTone"] in ("ok", "battery"), "pill tone missing")

        # Source/outage metric tiles: round icon well, label to right, value left-aligned to well, no subtext.
        check(
            layout["iconWellCount"] == 7 and source_layout["subCount"] == 0,
            "icon wells/subtitles wrong",
        )
        check(
            "Zasilanie z sieci energetycznej" not in source_layout["tileText"],
            "source helper description rendered",
        )
        check(
            "Brak aktywnego zdarzenia awarii" not in source_layout["tileText"],
            "status helper description rendered",
        )
        well = source_layout["iconWell"]
        value = source_layout["value"]
        name = source_layout["name"]
        check(
            well is not None and abs(well["width"] - 40) <= 0.6 and abs(well["height"] - 40) <= 0.6,
            f"icon well size {well}",
        )
        check(
            well is not None and source_layout["iconWellStyle"]["borderRadius"] not in ("", "0px"),
            "icon well is not circular",
        )
        check(
            well is not None and value is not None and abs(value["left"] - well["left"]) <= 1.2,
            "value not aligned to icon well left edge",
        )
        check(
            well is not None and name is not None and name["left"] >= well["right"] - 0.5,
            "label not to the right of icon well",
        )
        check(
            source_layout["tile"]["left"] <= well["left"] + 0.5 if well else False,
            "icon well outside tile",
        )
        for tile_kind, tile_layout in (
            ("source", source_layout),
            ("status", layout["statusLayout"]),
        ):
            tile_style = tile_layout["tileStyle"]
            check(
                tile_style["gap"] == "8px"
                and tile_style["minHeight"] == "84px"
                and tile_style["paddingTop"] == "10px"
                and tile_style["paddingBottom"] == "10px"
                and tile_style["paddingLeft"] == "12px"
                and tile_style["paddingRight"] == "12px",
                f"{tile_kind} tile PowerWalker geometry {tile_style}",
            )
            gap = tile_layout["labelToValueGap"]
            # The exact 8 px gap applies to natural-height tiles; when a wrapped value
            # makes the row taller, the PowerWalker space-between layout distributes
            # the extra height in the shorter sibling while keeping the declared gap.
            stretched_row = tile_layout["tile"]["height"] > 96
            check(
                gap is not None
                and gap >= 7.5
                and (abs(gap - 8) <= 0.8 or (stretched_row and gap <= 30)),
                f"{tile_kind} label/value gap {gap} (tile height {tile_layout['tile']['height']})",
            )
            check(
                tile_layout["headRect"] is not None
                and tile_layout["valueRect"] is not None
                and tile_layout["valueRect"]["top"] >= tile_layout["headRect"]["bottom"] + 7,
                f"{tile_kind} reading overlaps label/icon",
            )
            status_well = tile_layout.get("iconWell")
            check(
                status_well is not None
                and abs(status_well["width"] - 40) <= 0.6
                and abs(status_well["height"] - 40) <= 0.6,
                f"{tile_kind} icon well size {status_well}",
            )
        check(
            source_layout["headGap"] is not None and abs(source_layout["headGap"] - 10) <= 0.6,
            f"source label/icon head gap {source_layout['headGap']} != 10",
        )
        check(
            layout["statusLayout"]["tileStyle"] == source_layout["tileStyle"],
            "source/status metric geometry diverged",
        )

        # History icon uses the same circular icon well pattern as metric tiles.
        hist_icon = layout["disclosure"]["iconWell"]
        hist_style = hist_icon["style"]
        hist_rect = hist_icon["rect"]
        hist_svg = hist_icon["svgRect"]
        check(
            hist_icon["present"]
            and hist_icon["isIconWell"] is True
            and hist_icon["classes"] == "po-icon-well",
            f"history icon well classes {hist_icon['classes']}",
        )
        hist_disclosure = layout["disclosure"]
        hist_toggle_style = hist_disclosure.get("toggleStyle") or {}
        hist_title_style = hist_disclosure.get("titleStyle") or {}
        source_head_meta = source_layout.get("headStyle") or {}
        source_tile_meta = source_layout.get("tileStyle") or {}
        check(
            set(hist_disclosure.get("toggleClasses", "").split())
            == {"po-tile-head", "po-panel-head", "po-history-toggle"}
            and hist_disclosure.get("titleClasses") == "po-tile-name"
            and hist_disclosure.get("iconWellClasses") == "po-icon-well",
            f"history header does not reuse shared tile classes: {hist_disclosure.get('toggleClasses')}/{hist_disclosure.get('titleClasses')}/{hist_disclosure.get('iconWellClasses')}",
        )
        check(
            all(
                hist_toggle_style.get(key) == source_head_meta.get(key)
                for key in (
                    "alignItems",
                    "fontFamily",
                    "fontSize",
                    "fontWeight",
                    "lineHeight",
                    "letterSpacing",
                    "textTransform",
                )
            )
            and _style_px_close(hist_toggle_style.get("gap"), source_head_meta.get("gap"))
            and _style_px_close(
                hist_toggle_style.get("paddingTop"), source_tile_meta.get("paddingTop")
            )
            and _style_px_close(
                hist_toggle_style.get("paddingBottom"), source_tile_meta.get("paddingBottom")
            )
            and _style_px_close(
                hist_toggle_style.get("paddingLeft"), source_tile_meta.get("paddingLeft")
            )
            and _style_px_close(
                hist_toggle_style.get("paddingRight"), source_tile_meta.get("paddingRight")
            )
            and (
                rec["scenario"] == "active_outage"
                or hist_toggle_style.get("color") == source_head_meta.get("color")
            ),
            f"history header geometry/typography differs from source tile: {hist_toggle_style} vs {source_head_meta}/{source_tile_meta}",
        )
        check(
            all(
                hist_title_style.get(key) == source_layout["headNameStyle"].get(key)
                for key in (
                    "fontFamily",
                    "fontSize",
                    "fontWeight",
                    "lineHeight",
                    "letterSpacing",
                    "textTransform",
                )
            )
            and (
                rec["scenario"] == "active_outage"
                or hist_title_style.get("color") == source_layout["headNameStyle"].get("color")
            ),
            f"history title typography differs from shared tile name: {hist_title_style} vs {source_layout['headNameStyle']}",
        )
        check(
            hist_disclosure.get("chevronPresent") is True
            and hist_disclosure.get("chevronRect") is not None
            and abs(hist_disclosure["chevronRect"]["width"] - 28) <= 0.6
            and abs(hist_disclosure["chevronRect"]["height"] - 28) <= 0.6
            and hist_disclosure.get("chevronSvgRect") is not None
            and abs(hist_disclosure["chevronSvgRect"]["width"] - 18) <= 0.6
            and abs(
                _transform_rotation_degrees(hist_disclosure.get("chevronTransform", "")) - 180.0
            )
            <= 1.5,
            f"history chevron size/direction wrong for expanded default: {hist_disclosure}",
        )
        check(
            hist_rect is not None
            and abs(hist_rect["width"] - 40) <= 0.6
            and abs(hist_rect["height"] - 40) <= 0.6
            and hist_svg is not None
            and abs(hist_svg["width"] - 18) <= 0.6
            and abs(hist_svg["height"] - 18) <= 0.6,
            f"history icon well geometry {hist_rect}/{hist_svg}",
        )
        check(
            hist_style["display"] == "flex"
            and hist_style["alignItems"] == "center"
            and hist_style["justifyContent"] == "center"
            and hist_style["overflow"] == "hidden"
            and hist_style["borderRadius"] not in ("", "0px", "0")
            and hist_style["backgroundColor"] not in ("", "rgba(0, 0, 0, 0)", "transparent")
            and hist_style["color"] == hist_icon["svgColor"],
            f"history icon well style {hist_style}",
        )
        check(
            layout["disclosure"]["iconName"] == "mdi:history",
            f"history icon {layout['disclosure']['iconName']}",
        )
        if rec["scenario"] == "runtime_ok":
            check(
                all(
                    hist_style[key] == source_layout["iconWellStyle"][key]
                    for key in (
                        "width",
                        "height",
                        "borderRadius",
                        "backgroundColor",
                        "color",
                        "boxShadow",
                    )
                ),
                f"history icon well tokens differ from source tile: {hist_style} vs {source_layout['iconWellStyle']}",
            )

        # Runtime tile: PowerWalker clock margins, horizontal separator with center disclosure, two-column parameters.
        check(
            layout["runtimeLabelPresent"] and not layout["estimateTagPresent"],
            "runtime label/tag wrong",
        )
        check(
            runtime["label"] == "Czas podtrzymania" and runtime["tag"] == "",
            "runtime title/tag text wrong",
        )
        check(
            runtime["state"] == "ok" and runtime["mode"] == "calculated", "runtime metadata wrong"
        )
        expected_clock = "05h:36min:00s" if rec["scenario"] == "runtime_ok" else "02h:48min:00s"
        check(
            runtime["clock"] == expected_clock,
            f"runtime clock {runtime['clock']} != {expected_clock}",
        )
        check(
            runtime["clockFontSize"] is not None and runtime["clockFontSize"] >= 30,
            f"clock font too small {runtime['clockFontSize']}",
        )
        check(
            runtime["mainPresent"]
            and runtime["separatorPresent"]
            and runtime["separatorVisible"]
            and runtime["togglePresent"]
            and runtime["detailsPresent"],
            "runtime clock/separator/toggle/details structure incomplete",
        )
        check(
            runtime["columns"] == 2,
            f"runtime parameters must use two columns at {rec['width']}px, got {runtime['columns']}",
        )
        check(
            runtime["detailsVisible"] is True and runtime["detailsHidden"] is False,
            "runtime parameters should start expanded",
        )
        toggle = runtime["toggle"]
        check(
            toggle["tagName"] == "button" and toggle["type"] == "button",
            f"runtime toggle is not a native button: {toggle['tagName']}/{toggle['type']}",
        )
        check(
            toggle["expanded"] == "true"
            and toggle["controls"] == "po-runtime-details" == runtime["detailsId"]
            and runtime["detailsId"] == "po-runtime-details",
            "runtime disclosure ARIA wiring invalid",
        )
        check(
            toggle["label"] == "Ukryj dodatkowe parametry"
            and toggle["iconName"] == "mdi:chevron-down"
            and abs(_transform_rotation_degrees(toggle["iconTransform"]) - 180.0) <= 1.0,
            f"runtime toggle label/icon/rotation {toggle['label']}/{toggle['iconName']}/{toggle['iconTransform']}",
        )
        toggle_rect = toggle["rect"]
        disc_rect = toggle["discRect"]
        icon_rect = toggle["iconRect"]
        check(
            toggle_rect is not None
            and toggle_rect["width"] >= 44 - 0.5
            and toggle_rect["height"] >= 44 - 0.5,
            f"runtime toggle target too small {toggle_rect}",
        )
        check(
            disc_rect is not None
            and abs(disc_rect["width"] - 28) <= 0.6
            and abs(disc_rect["height"] - 28) <= 0.6
            and icon_rect is not None
            and abs(icon_rect["width"] - 18) <= 0.6
            and abs(icon_rect["height"] - 18) <= 0.6,
            f"runtime toggle disc/icon geometry {disc_rect}/{icon_rect}",
        )
        separator_rect = runtime["separatorRect"]
        main_rect = runtime["mainRect"]
        details_rect = runtime["detailsRect"]
        clock_rect = runtime["clockRect"]
        check(
            separator_rect is not None
            and abs(toggle_rect["centerX"] - separator_rect["centerX"]) <= 1.2,
            f"runtime toggle not centered on separator: {toggle_rect} / {separator_rect}",
        )
        check(
            toggle_rect["left"] >= separator_rect["left"] - 0.5
            and toggle_rect["right"] <= separator_rect["right"] + 0.5
            and toggle_rect["top"] >= separator_rect["top"] - 0.5
            and toggle_rect["bottom"] <= separator_rect["bottom"] + 0.5,
            "runtime toggle outside separator",
        )
        lines = runtime["separatorLines"]
        check(
            len(lines) == 2
            and all(
                line["tag"] == "span"
                and line["rect"]["width"] > 40
                and line["rect"]["height"] <= 2
                and abs(line["rect"]["centerY"] - separator_rect["centerY"]) <= 1.2
                for line in lines
            ),
            f"runtime horizontal separator lines invalid {lines}",
        )
        line_color = _parse_color(runtime["separatorLineColor"])
        check(
            line_color is not None and line_color[3] > 0.02,
            f"runtime separator line invisible {runtime['separatorLineColor']!r}",
        )
        check(
            main_rect is not None
            and details_rect is not None
            and main_rect["bottom"] <= separator_rect["top"] + 1.5
            and separator_rect["bottom"] <= details_rect["top"] + 1.5,
            f"runtime vertical flow overlaps: main={main_rect} sep={separator_rect} details={details_rect}",
        )
        if clock_rect is not None and main_rect is not None and separator_rect is not None:
            clock_top_gap = clock_rect["top"] - main_rect["top"]
            clock_bottom_gap = main_rect["bottom"] - clock_rect["bottom"]
            check(
                clock_top_gap > 1
                and clock_bottom_gap > 1
                and abs(clock_top_gap - clock_bottom_gap) <= 1.5
                and 8.0 <= clock_top_gap <= 16.0
                and clock_bottom_gap <= 16.0
                and runtime["clockMarginTop"] == 0
                and runtime["clockMarginBottom"] == 0
                and main_rect["height"] <= clock_rect["height"] + 32.0
                and main_rect["height"] < 96.0
                and separator_rect["top"] - clock_rect["bottom"] >= 8.0,
                f"runtime clock spacing is not compact and balanced with Halcyon gap token: clock={clock_rect} main={main_rect} margins={runtime['clockMarginTop']}/{runtime['clockMarginBottom']} sep={separator_rect}",
            )
        check(
            runtime["tileRect"]["left"] <= main_rect["left"] + 0.5
            and main_rect["right"] <= runtime["tileRect"]["right"] + 0.5
            and main_rect["left"] <= separator_rect["left"] + 0.5
            and separator_rect["right"] <= main_rect["right"] + 0.5
            and details_rect["left"] >= runtime["tileRect"]["left"] - 0.5
            and details_rect["right"] <= runtime["tileRect"]["right"] + 0.5
            and details_rect["bottom"] <= runtime["tileRect"]["bottom"] + 0.5,
            "runtime blocks overflow tile bounds",
        )
        check(len(runtime["details"]) == 5, f"runtime details count {len(runtime['details'])}")
        check(
            [item["key"] for item in runtime["details"]]
            == ["capacity", "soc", "load", "available_energy", "range"],
            f"runtime detail order {[item['key'] for item in runtime['details']]}",
        )
        expected_details = (
            {
                "capacity": "16 kWh",
                "available_energy": "11,2 kWh",
                "soc": "80%",
                "range": "10–100%",
                "load": "2 kW",
            }
            if rec["scenario"] == "runtime_ok"
            else {
                "capacity": "16 kWh",
                "available_energy": "5,6 kWh",
                "soc": "45%",
                "range": "10–100%",
                "load": "2 kW",
            }
        )
        check(
            {item["key"]: item["value"] for item in runtime["details"]} == expected_details,
            f"runtime details {runtime['details']}",
        )
        detail_layout = {item["key"]: item for item in runtime["detailsLayout"]}
        check(
            set(detail_layout) == {"capacity", "soc", "load", "available_energy", "range"},
            f"runtime detail layout keys {list(detail_layout)}",
        )
        if set(detail_layout) == {"capacity", "soc", "load", "available_energy", "range"}:
            cap = detail_layout["capacity"]
            soc_item = detail_layout["soc"]
            load_item = detail_layout["load"]
            avail = detail_layout["available_energy"]
            rng = detail_layout["range"]
            check(
                abs(cap["top"] - avail["top"]) <= 1.2
                and abs(soc_item["top"] - rng["top"]) <= 1.2
                and soc_item["top"] > cap["top"] + 5
                and load_item["top"] > soc_item["top"] + 5,
                f"runtime two-column rows misaligned: {detail_layout}",
            )
            check(
                abs(cap["left"] - soc_item["left"]) <= 1.2
                and abs(cap["left"] - load_item["left"]) <= 1.2
                and abs(avail["left"] - rng["left"]) <= 1.2
                and avail["left"] > cap["right"] + 4,
                f"runtime two-column placements invalid: {detail_layout}",
            )
            for key, item in detail_layout.items():
                check(
                    item["left"] >= details_rect["left"] - 1
                    and item["right"] <= details_rect["right"] + 1
                    and item["bottom"] <= details_rect["bottom"] + 1,
                    f"runtime detail {key} escapes grid {item} / {details_rect}",
                )

        # Highlight only during actual outage; standard tiles otherwise.
        if rec["scenario"] == "active_outage":
            check(
                runtime["active"] == "true" and layout["activeTiles"] == 3,
                f"outage highlight wrong {runtime['active']}/{layout['activeTiles']}",
            )
            check(
                layout["sourceActive"] == "true" and layout["statusActive"] == "true",
                "source/status not active during outage",
            )
            check(
                layout["sourceLabel"] == "Magazyn energii" and layout["statusLabel"] == "Trwa",
                "outage tile labels wrong",
            )
            try:
                _assert_color(
                    runtime["style"]["backgroundColor"],
                    roles["active_bg"],
                    f"{label} outage runtime background",
                )
                _assert_color(
                    runtime["style"]["color"], roles["active_ink"], f"{label} outage runtime ink"
                )
                _assert_color(
                    styles["sourceTile"]["backgroundColor"],
                    roles["active_bg"],
                    f"{label} active source background",
                )
            except AssertionError as exc:
                failures.append(str(exc))
            if _token(profiles[rec["profile"]], "hx-g"):
                check(
                    "gradient" in runtime["style"]["backgroundImage"],
                    "outage runtime gradient missing",
                )
        else:
            check(
                runtime["active"] == "false" and layout["activeTiles"] == 0,
                "runtime highlighted on grid",
            )
            check(
                layout["sourceActive"] == "false" and layout["statusActive"] == "false",
                "source/status highlighted on grid",
            )
            check(
                layout["sourceLabel"] == "Sieć" and layout["statusLabel"] == "Brak",
                "grid tile labels wrong",
            )
            check(runtime["style"]["backgroundImage"] == "none", "grid runtime has gradient")
            try:
                _assert_color(
                    runtime["style"]["backgroundColor"],
                    roles["tile_bg"],
                    f"{label} grid runtime background",
                )
                _assert_color(
                    styles["standardTile"]["backgroundColor"],
                    roles["tile_bg"],
                    f"{label} standard tile background",
                )
            except AssertionError as exc:
                failures.append(str(exc))

        # Availability: headed tile, 50:50 chart/legend body, vertical divider and period-keyed rings.
        availability = layout["availability"]
        items = availability["items"]
        rings = availability["rings"]
        panel_rect = availability["panelRect"]
        head_rect = availability["headRect"]
        body_rect = availability["bodyRect"]
        inner_rect = availability["innerRect"]
        divider_rect = availability["dividerRect"]
        chart_rect = availability["chartRect"]
        legend_rect = availability["legendRect"]
        check(
            layout["availabilityCount"] == 3
            and layout["availabilityRings"] == 3
            and len(items) == 3
            and len(rings) == 3,
            f"availability rings/items {layout['availabilityRings']}/{layout['availabilityCount']}",
        )
        check(
            layout["availabilitySideBySide"] is True
            and availability["sideBySide"] is True
            and layout["availabilityDividerBetween"] is True
            and availability["dividerBetween"] is True,
            f"availability chart/divider/legend not side by side: chart={chart_rect} divider={divider_rect} legend={legend_rect}",
        )
        check(
            layout["statsCount"] == 3 and layout["statsColumns"] == 2,
            f"stats first-row columns {layout['statsColumns']}",
        )
        check(
            panel["availabilityPanel"]["backgroundColor"]
            == styles["availability"]["backgroundColor"]
            and panel["availabilityPanel"]["backgroundColor"]
            not in ("", "rgba(0, 0, 0, 0)", "transparent")
            and availability["panelBackground"] == panel["availabilityPanel"]["backgroundColor"],
            "availability shared panel surface absent",
        )
        check(
            availability["headerPresent"] is True
            and availability["headerTitle"] == "Dostępność"
            and availability["headerTitleId"] == "po-availability-title"
            and availability["sectionLabelledby"] == "po-availability-title"
            and layout["availabilityHeader"] == "Dostępność"
            and layout["availabilityHeaderIcon"] == "mdi:chart-donut",
            f"availability header semantics/title wrong: {availability['headerTitle']!r}/{availability['sectionLabelledby']!r}",
        )
        head_icon = availability["headIcon"]
        source_head_style = source_layout["headStyle"]
        source_name_style = source_layout["headNameStyle"]
        source_well_style = source_layout["iconWellStyle"]
        check(
            head_icon["present"] is True
            and head_icon["isIconWell"] is True
            and head_icon["classes"] == "po-icon-well"
            and head_icon["iconName"] == "mdi:chart-donut"
            and head_icon["rect"] is not None
            and abs(head_icon["rect"]["width"] - 40) <= 0.6
            and abs(head_icon["rect"]["height"] - 40) <= 0.6
            and head_icon["svgRect"] is not None
            and abs(head_icon["svgRect"]["width"] - 18) <= 0.6
            and abs(head_icon["svgRect"]["height"] - 18) <= 0.6,
            f"availability header icon well geometry wrong: {head_icon}",
        )
        check(
            all(
                head_icon["style"].get(key) == hist_style.get(key)
                for key in (
                    "width",
                    "height",
                    "borderRadius",
                    "backgroundColor",
                    "color",
                    "boxShadow",
                    "display",
                    "alignItems",
                    "justifyContent",
                    "overflow",
                )
            ),
            f"availability header icon well differs from shared pattern: {head_icon['style']} vs {hist_style}",
        )
        if rec["scenario"] == "runtime_ok":
            check(
                all(
                    head_icon["style"].get(key) == source_well_style.get(key)
                    for key in (
                        "width",
                        "height",
                        "borderRadius",
                        "backgroundColor",
                        "color",
                        "boxShadow",
                    )
                ),
                f"availability icon well differs from source tile well: {head_icon['style']} vs {source_well_style}",
            )
        head_style = availability["headStyle"]
        header_style_keys = (
            "display",
            "alignItems",
            "gap",
            "fontFamily",
            "fontSize",
            "fontWeight",
            "lineHeight",
            "letterSpacing",
            "textTransform",
        ) + (() if rec["scenario"] == "active_outage" else ("color",))
        check(
            all(head_style.get(key) == source_head_style.get(key) for key in header_style_keys),
            f"availability header row differs from source tile header: {head_style} vs {source_head_style}",
        )
        if rec["scenario"] == "active_outage":
            check(
                head_style.get("color") == items[0]["captionColor"],
                f"availability header must keep standard muted ink during active outage: {head_style.get('color')} vs {items[0]['captionColor']}",
            )
        check(
            head_style.get("paddingTop") == source_layout["tileStyle"]["paddingTop"]
            and head_style.get("paddingBottom") == source_layout["tileStyle"]["paddingBottom"]
            and head_style.get("paddingLeft") == source_layout["tileStyle"]["paddingLeft"]
            and head_style.get("paddingRight") == source_layout["tileStyle"]["paddingRight"]
            and head_style.get("gap") == source_head_style.get("gap")
            and head_style.get("gap") not in ("", "0px")
            and head_rect is not None
            and head_rect["height"] >= 59.5
            and head_rect["height"] <= 60.5
            and head_rect["top"] >= panel_rect["top"] - 0.5
            and head_rect["bottom"] <= body_rect["top"] + 1.0,
            f"availability header padding/geometry differs from source tile: {head_style} head={head_rect} source={source_layout['tileStyle']}",
        )
        if head_rect and body_rect and head_icon["rect"] and head_icon["svgRect"]:
            title_style = availability["headTitleStyle"]
            check(
                head_rect["left"] >= panel_rect["left"] - 0.5
                and head_rect["right"] <= panel_rect["right"] + 0.5
                and abs(
                    (head_icon["rect"]["left"] - head_rect["left"])
                    - (source_layout["iconWell"]["left"] - source_layout["tile"]["left"])
                )
                <= 0.6
                and abs(
                    (head_icon["rect"]["top"] - head_rect["top"])
                    - (source_layout["iconWell"]["top"] - source_layout["tile"]["top"])
                )
                <= 0.6
                and head_rect["right"] - head_icon["rect"]["right"] > 40
                and all(
                    title_style.get(key) == source_name_style.get(key)
                    for key in header_style_keys[3:]
                )
                and (
                    rec["scenario"] == "active_outage"
                    or title_style.get("color") == source_name_style.get("color")
                )
                and abs(head_icon["rect"]["centerY"] - (head_rect["top"] + head_rect["height"] / 2))
                <= 1.2,
                f"availability title/icon alignment differs from source tile: title={title_style} source={source_name_style} icon={head_icon['rect']} head={head_rect}",
            )
            check(
                head_icon["style"].get("color") == head_icon["svgColor"],
                "availability header icon colour does not follow the icon-well token",
            )
        # 50:50 interior columns and subtle inset divider inside the dedicated wrapper.
        body_pad = availability["bodyPadding"]
        inner_pad = availability["innerPadding"]
        expected_pad_inline = 8 if rec["width"] <= 390 else 12
        check(
            len(body_pad) == 4
            and abs(body_pad[0]) <= 0.15
            and abs(body_pad[2] - 10) <= 0.15
            and abs(body_pad[1] - expected_pad_inline) <= 0.15
            and abs(body_pad[3] - expected_pad_inline) <= 0.15,
            f"availability body padding {body_pad} expected no duplicated top seam padding and one Halcyon bottom token: 0/{expected_pad_inline}/10/{expected_pad_inline}",
        )
        check(
            availability["innerPresent"] is True
            and availability["bodyStyle"].get("display") == "block"
            and inner_rect is not None
            and availability["innerStyle"].get("display") == "grid"
            and availability["innerStyle"].get("alignItems") == "center"
            and len(inner_pad) == 4
            and abs(inner_pad[0]) <= 0.15
            and abs(inner_pad[1]) <= 0.15
            and abs(inner_pad[3]) <= 0.15
            and 15.5 <= inner_pad[2] <= 16.5,
            f"availability inner wrapper grid/padding wrong: innerPresent={availability['innerPresent']} body={availability['bodyStyle']} inner={availability['innerStyle']} innerPad={inner_pad}",
        )
        column_values = [
            float(value) for value in re.findall(r"([0-9.]+)px", availability["bodyColumns"])
        ]
        gap_px = (
            float(re.findall(r"([0-9.]+)px", availability["bodyColumnGap"])[0])
            if re.findall(r"([0-9.]+)px", availability["bodyColumnGap"])
            else None
        )
        check(
            len(column_values) == 3
            and column_values[0] > 0
            and abs(column_values[0] - column_values[2]) <= 1.0
            and 0.5 <= column_values[1] <= 2.5
            and gap_px is not None
            and gap_px >= 7.5,
            f"availability body columns are not a 50:50 split with divider: {column_values} gap={gap_px} raw={availability['bodyColumns']}",
        )
        check(
            divider_rect is not None
            and divider_rect["width"] > 0
            and divider_rect["width"] <= 2.5
            and divider_rect["left"] > chart_rect["right"]
            and divider_rect["right"] < legend_rect["left"]
            and divider_rect["top"] > panel_rect["top"] + 1
            and divider_rect["bottom"] < panel_rect["bottom"] - 1
            and divider_rect["height"] < inner_rect["height"] - 2,
            f"availability divider not subtly inset between columns: divider={divider_rect} chart={chart_rect} legend={legend_rect} inner={inner_rect} panel={panel_rect}",
        )
        divider_color = _parse_color(availability["dividerStyle"].get("backgroundColor"))
        check(
            divider_color is not None
            and divider_color[3] > 0.03
            and divider_color[3] < 0.75
            and availability["dividerStyle"].get("marginTop") == "6px"
            and availability["dividerStyle"].get("marginBottom") == "6px"
            and availability["dividerStyle"].get("borderRadius") not in ("", "0px"),
            f"availability divider token/style invalid: {availability['dividerStyle']} color={divider_color}",
        )
        if (
            len(column_values) == 3
            and gap_px is not None
            and chart_rect
            and legend_rect
            and body_rect
            and inner_rect
            and panel_rect
        ):
            content_left = inner_rect["left"] + inner_pad[3]
            content_right = inner_rect["right"] - inner_pad[1]
            left_center = content_left + column_values[0] / 2
            right_center = content_right - column_values[2] / 2
            chart_center_x = (chart_rect["left"] + chart_rect["right"]) / 2
            legend_center_x = (legend_rect["left"] + legend_rect["right"]) / 2
            chart_center_y = (chart_rect["top"] + chart_rect["bottom"]) / 2
            legend_center_y = (legend_rect["top"] + legend_rect["bottom"]) / 2
            check(
                abs(chart_center_x - left_center) <= 1.5
                and abs(legend_center_x - right_center) <= 1.5
                and abs(
                    (chart_rect["left"] + chart_rect["right"]) / 2
                    - (panel_rect["left"] + panel_rect["right"]) / 2
                )
                < (panel_rect["right"] - panel_rect["left"]) / 3,
                f"chart/legend not centered in equal halves: chart={chart_rect} legend={legend_rect} cols={column_values}",
            )
            check(
                108 - 0.6 <= chart_rect["width"] <= 160 + 0.6
                and abs(chart_rect["width"] - chart_rect["height"]) <= 1.2
                and chart_rect["width"] <= column_values[0] * 0.82,
                f"chart size/proportion out of bounds: {chart_rect['width']}x{chart_rect['height']} col={column_values[0]}",
            )
            check(
                chart_rect["left"] >= content_left + 6
                and chart_rect["right"] <= content_left + column_values[0] - 6
                and chart_rect["right"] <= divider_rect["left"] - gap_px + 1.0
                and legend_rect["left"] >= divider_rect["right"] + gap_px - 1.0
                and abs(legend_rect["width"] - column_values[2]) <= 1.5
                and abs(legend_rect["right"] - content_right) <= 1.5,
                f"chart/legend margins or widths wrong: chart={chart_rect} legend={legend_rect} divider={divider_rect} gap={gap_px} content=[{content_left},{content_right}]",
            )
            content_top = inner_rect["top"] + inner_pad[0]
            content_bottom = inner_rect["bottom"] - inner_pad[2]
            content_center_y = (content_top + content_bottom) / 2
            check(
                abs(chart_center_y - legend_center_y) <= 2.0
                and abs(chart_center_y - content_center_y) <= 1.5
                and abs(legend_center_y - content_center_y) <= 1.5
                and chart_rect["top"] >= content_top - 1.0
                and chart_rect["bottom"] <= content_bottom + 1.0
                and legend_rect["top"] >= content_top - 1.5
                and legend_rect["bottom"] <= content_bottom + 1.5
                and divider_rect["top"] >= content_top + 5
                and divider_rect["bottom"] <= content_bottom - 5,
                f"chart/legend/divider vertical geometry wrong: chart={chart_rect} legend={legend_rect} divider={divider_rect} inner={inner_rect} innerPad={inner_pad} content=[{content_top},{content_bottom}]",
            )
            check(
                inner_rect["top"] >= body_rect["top"] + body_pad[0] - 0.5
                and inner_rect["bottom"] <= body_rect["bottom"] - body_pad[2] + 0.5
                and inner_rect["left"] >= body_rect["left"] + body_pad[3] - 0.5
                and inner_rect["right"] <= body_rect["right"] - body_pad[1] + 0.5
                and chart_rect["bottom"] <= panel_rect["bottom"] - 14.0
                and legend_rect["bottom"] <= panel_rect["bottom"] - 14.0
                and availability["svgRect"] is not None
                and availability["svgRect"]["top"] >= content_top - 0.5
                and availability["svgRect"]["bottom"] <= content_bottom + 0.5,
                f"inner availability wrapper escapes body or clips SVG: body={body_rect} bodyPad={body_pad} inner={inner_rect} innerPad={inner_pad} chart={chart_rect} legend={legend_rect} svg={availability['svgRect']} panel={panel_rect}",
            )
        check(
            availability["chartAriaHidden"] == "true"
            and availability["svgAriaHidden"] == "true"
            and availability["svgFocusable"] == "false"
            and availability["svgText"] == "",
            "decorative SVG chart must be aria-hidden with no duplicate text",
        )
        check(
            availability["svgRect"] is not None
            and chart_rect is not None
            and abs(availability["svgRect"]["width"] - chart_rect["width"]) <= 1.2
            and abs(availability["svgRect"]["height"] - chart_rect["height"]) <= 1.2,
            "SVG does not fill the chart box",
        )
        check(availability["legendRole"] == "list", "availability legend is not a text list")
        check(
            [item["period"] for item in items] == ["today", "month", "year"]
            and [ring["period"] for ring in rings] == ["today", "month", "year"],
            f"availability period order items={[item['period'] for item in items]} rings={[ring['period'] for ring in rings]}",
        )
        check(
            [ring["radius"] for ring in rings] == [22.0, 36.0, 50.0],
            f"rings must map today/month/year to inner/middle/outer radii: {[ring['radius'] for ring in rings]}",
        )
        check(
            all(ring["cx"] == 60 and ring["cy"] == 60 for ring in rings),
            "rings do not share one centre",
        )
        for lower, upper in ((rings[0], rings[1]), (rings[1], rings[2])):
            gap_units = upper["radius"] - lower["radius"] - 8
            check(gap_units >= 5.5, f"ring gap {gap_units} too small (rings overlap)")
        check(
            all(ring["trackWidth"] == "8px" and ring["arcWidth"] == "8px" for ring in rings),
            f"ring stroke widths {[ring['trackWidth'] for ring in rings]}/{[ring['arcWidth'] for ring in rings]}",
        )
        expected_period_values = (
            ["99,40%", "99,42%", "98,91%"]
            if rec["scenario"] == "active_outage"
            else ["100,00%", "99,42%", "98,91%"]
        )
        expected_period_counts = (
            ["1", "2", "6"] if rec["scenario"] == "active_outage" else ["0", "2", "6"]
        )

        def pl_outage_count(value: int) -> str:
            if value == 1:
                return "1 awaria"
            if value % 10 in (2, 3, 4) and value % 100 not in (12, 13, 14):
                return f"{value} awarie"
            return f"{value} awarii"

        expected_captions = [
            f"{period_labels[index]} ({pl_outage_count(int(expected_period_counts[index]))})"
            for index in range(3)
        ]
        check(
            layout["periodValues"] == expected_period_values
            and layout["periodTones"] == ["ok", "ok", "warn"]
            and layout["periodStates"] == ["ok", "ok", "ok"],
            f"availability values {layout['periodValues']}/{layout['periodTones']}/{layout['periodStates']}",
        )
        check(
            layout["periodLabels"] == period_labels
            and layout["periodCaptions"] == expected_captions,
            f"availability labels/captions {layout['periodLabels']} / {layout['periodCaptions']}",
        )
        for index, (item, ring, expected_text) in enumerate(
            zip(items, rings, expected_period_values, strict=True)
        ):
            check(
                item["state"] == "ok" and ring["state"] == "ok",
                f"availability period {item['period']} state {item['state']}/{ring['state']}",
            )
            check(
                item["unitText"] == "%"
                and item["numberText"] == expected_text[:-1]
                and item["captionText"] == expected_captions[index]
                and item["captionText"].count(period_labels[index]) == 1
                and item["legacyLabelCountNodes"] == 0
                and item["text"].count(period_labels[index]) == 1,
                f"legend row {item['period']} merged caption/text {item['numberText']}{item['unitText']} {item['captionText']!r}",
            )
            check(
                item["countAttr"] == expected_period_counts[index]
                and item["role"] == "listitem"
                and item["tabIndex"] == "0",
                f"legend row {item['period']} count/focus semantics wrong: {item['captionText']!r} attr={item['countAttr']!r} tab={item['tabIndex']!r}",
            )
            text_number = float(item["numberText"].replace(",", "."))
            ring_number = float(ring["percentAttr"])
            check(
                abs(min(100.0, max(0.0, text_number)) - ring_number) <= 0.001,
                f"ring value {ring_number} differs from legend value {text_number}",
            )
            offset = float(ring["arcDashOffset"])
            check(
                ring["hasArc"]
                and abs((100.0 - ring_number) - offset) <= 0.001
                and ring["arcPathLength"] == "100"
                and ring["arcDashArray"] == "100"
                and ring["arcTransform"] == "rotate(-90 60 60)",
                f"ring arc geometry {ring}",
            )
            if ring_number >= 100:
                check(
                    ring["arcLinecap"] == "butt" and "po-ring-arc--full" in ring["arcClass"],
                    f"100% ring must close with butt caps: {ring['arcLinecap']} {ring['arcClass']}",
                )
            else:
                check(
                    ring["arcLinecap"] == "round" and "po-ring-arc--full" not in ring["arcClass"],
                    f"partial ring must use rounded caps: {ring['arcLinecap']}",
                )
        ring_colors = [ring["arcStroke"] for ring in rings]
        track_colors = [ring["trackStroke"] for ring in rings]
        value_colors = [item["valueColor"] for item in items]
        parsed_arcs = [_parse_color(color) for color in ring_colors]
        parsed_tracks = [_parse_color(color) for color in track_colors]

        def _same_rgba(colors: list, alpha_tolerance: float = 0.01) -> bool:
            return (
                all(color is not None for color in colors)
                and max(color[0] for color in colors) - min(color[0] for color in colors) <= 1.5
                and max(color[1] for color in colors) - min(color[1] for color in colors) <= 1.5
                and max(color[2] for color in colors) - min(color[2] for color in colors) <= 1.5
                and max(color[3] for color in colors) - min(color[3] for color in colors)
                <= alpha_tolerance
            )

        check(
            _same_rgba(parsed_arcs)
            and parsed_arcs[0][3] > 0.95
            and all(ring["opacity"] == "1" for ring in rings),
            f"all ring arcs must use the exact same shared accent colour: {ring_colors}",
        )
        check(
            _same_rgba(parsed_tracks)
            and 0.08 <= parsed_tracks[0][3] <= 0.3
            and len(set(track_colors)) == 1,
            f"all ring tracks must use the exact same shared accent tone: {track_colors}",
        )
        check(
            len(set(value_colors)) == 1
            and all(item["valueColor"] == item["numberColor"] for item in items),
            f"legend value colours must share one common accent-derived colour: {value_colors}",
        )
        highlight_vars = {ring["ringHighlightVar"] for ring in rings}
        check(
            len(highlight_vars) == 1
            and next(iter(highlight_vars))
            and "color-mix" in next(iter(highlight_vars))
            and "80%" in next(iter(highlight_vars)),
            f"all rings must share one lighter highlight token: {highlight_vars}",
        )
        for item, ring in zip(items, rings, strict=True):
            check(
                item["ringColorVar"] == ring["ringColorVar"]
                and item["ringHighlightVar"] == ring["ringHighlightVar"]
                and item["ringInkVar"] == ring["ringInkVar"]
                and item["ringInkActiveVar"] == ring["ringInkActiveVar"]
                and item["ringColorVar"]
                and item["ringInkVar"]
                and item["ringInkActiveVar"],
                f"period colour token not shared identically by ring and legend {item['period']}: {item['ringColorVar']!r}/{ring['ringColorVar']!r}",
            )
        check(
            len({item["ringInkVar"] for item in items}) == 1
            and len({item["ringInkActiveVar"] for item in items}) == 1
            and item["ringInkActiveVar"] != item["ringInkVar"],
            "legend base/active ink must be common across periods and the active mix distinct",
        )
        value_sizes = [item["valueFontSize"] for item in items]
        value_weights = [item["valueFontWeight"] for item in items]
        value_families = [item["valueFontFamily"] for item in items]
        caption_sizes = [item["captionFontSize"] for item in items]
        caption_colors = [item["captionColor"] for item in items]
        check(
            all(size is not None and 15.5 <= size <= 20.1 for size in value_sizes)
            and max(value_sizes) - min(value_sizes) <= 0.1
            and len(set(value_weights)) == 1
            and len(set(value_families)) == 1
            and all(item["valueColor"] == item["numberColor"] for item in items),
            f"availability value typography/colours invalid {value_sizes}/{value_weights}/{value_families}",
        )
        check(
            all(size is not None and abs(size - 14) <= 0.1 for size in caption_sizes)
            and all(
                item["captionColor"] != item["valueColor"]
                and item["captionFontFamily"]
                and item["captionFontWeight"]
                and item["captionLineHeight"]
                for item in items
            )
            and all(value_sizes[index] > caption_sizes[index] for index in range(3))
            and len(set(caption_colors)) == 1,
            f"availability caption typography hierarchy invalid values={value_sizes} captions={caption_sizes} colors={caption_colors}",
        )
        check(
            all(
                "tabular-nums" in item["valueFontVariantNumeric"]
                and item["valueWhiteSpace"] == "nowrap"
                for item in items
            ),
            "legend values must use tabular numerals without wrapping",
        )
        check(
            all(
                item["unitFontSize"] is not None
                and item["unitFontSize"] < item["valueFontSize"]
                and item["unitColor"] != item["valueColor"]
                for item in items
            ),
            "percent unit must be smaller/muted relative to the value",
        )
        # Spacing around the three groups plus the dedicated wrapper bottom breathing room.
        if inner_rect and body_rect and legend_rect and all(item["rect"] for item in items):
            first_item_rect, second_item_rect, third_item_rect = [item["rect"] for item in items]
            group_gap_1 = second_item_rect["top"] - first_item_rect["bottom"]
            group_gap_2 = third_item_rect["top"] - second_item_rect["bottom"]
            content_top = inner_rect["top"] + inner_pad[0]
            content_bottom = inner_rect["bottom"] - inner_pad[2]
            content_center_y = (content_top + content_bottom) / 2
            header_content_bottom = head_icon["rect"]["bottom"] if head_icon.get("rect") else None
            outer_ring_rect = (
                rings[-1]["trackRect"] if rings and rings[-1].get("trackRect") else None
            )
            legend_top_gap = (
                first_item_rect["top"] - header_content_bottom
                if header_content_bottom is not None
                else None
            )
            legend_bottom_gap = panel_rect["bottom"] - third_item_rect["bottom"]
            ring_top_gap = (
                outer_ring_rect["top"] - header_content_bottom
                if outer_ring_rect is not None and header_content_bottom is not None
                else None
            )
            ring_bottom_gap = (
                panel_rect["bottom"] - outer_ring_rect["bottom"]
                if outer_ring_rect is not None
                else None
            )
            lowest_bottom_gap = min(
                gap for gap in (legend_bottom_gap, ring_bottom_gap) if gap is not None
            )
            check(
                group_gap_1 >= 7.5 and group_gap_2 >= 7.5 and abs(group_gap_1 - group_gap_2) <= 0.8,
                f"availability groups do not have equal Halcyon spacing: gap1={group_gap_1} gap2={group_gap_2}",
            )
            check(
                abs(body_pad[0]) <= 0.15
                and abs(body_pad[2] - 10) <= 0.15
                and first_item_rect["top"] >= content_top - 0.5
                and third_item_rect["bottom"] <= content_bottom + 0.5
                and inner_rect["bottom"] >= content_bottom + 15.5
                and inner_rect["bottom"] - body_rect["bottom"] >= -body_pad[2] - 0.5,
                f"availability legend must stay inside the inner wrapper without touching its bottom padding: content=[{content_top},{content_bottom}] inner={inner_rect} legend={legend_rect} body_pad={body_pad} inner_pad={inner_pad} bottom_gap={legend_bottom_gap}",
            )
            check(
                15.5 <= inner_pad[2] <= 16.5
                and lowest_bottom_gap >= 15.5
                and lowest_bottom_gap >= 16.0,
                f"availability needs a clearly visible bottom gap of about 14-16 px or more: inner_pad={inner_pad} legend_bottom_gap={legend_bottom_gap} ring_bottom_gap={ring_bottom_gap} panel={panel_rect}",
            )
            if legend_top_gap is not None:
                check(
                    legend_top_gap >= 8.0
                    and legend_bottom_gap >= 14.0
                    and legend_bottom_gap >= legend_top_gap
                    and abs((legend_bottom_gap - legend_top_gap) - inner_pad[2]) <= 1.0,
                    f"availability legend bottom margin must be visible and not smaller than the top margin: top_gap={legend_top_gap} bottom_gap={legend_bottom_gap} inner_pad={inner_pad} header_bottom={header_content_bottom} panel={panel_rect}",
                )
            if outer_ring_rect is not None and header_content_bottom is not None:
                check(
                    ring_top_gap >= 8.0
                    and ring_bottom_gap >= 14.0
                    and ring_bottom_gap >= ring_top_gap
                    and abs((ring_bottom_gap - ring_top_gap) - inner_pad[2]) <= 1.0,
                    f"availability outer ring bottom margin must be visible and not smaller than the top margin: top_gap={ring_top_gap} bottom_gap={ring_bottom_gap} inner_pad={inner_pad} ring={outer_ring_rect} header_bottom={header_content_bottom} panel={panel_rect}",
                )
            check(
                abs((legend_rect["top"] + legend_rect["bottom"]) / 2 - content_center_y) <= 1.5,
                f"availability legend shifted from right column content centre: legend={legend_rect} content=[{content_top},{content_bottom}]",
            )
        for index, item in enumerate(items):
            item_rect = item["rect"]
            value_rect = item["valueRect"]
            caption_rect = item["captionRect"]
            check(
                item_rect is not None
                and value_rect is not None
                and caption_rect is not None
                and value_rect["bottom"] <= caption_rect["top"] + 1.0
                and caption_rect["bottom"] <= item_rect["bottom"] + 1.0
                and abs(value_rect["left"] - item_rect["left"]) <= 0.8
                and abs(caption_rect["left"] - item_rect["left"]) <= 0.8
                and value_rect["right"] <= item_rect["right"] + 1.0
                and caption_rect["right"] <= item_rect["right"] + 1.0,
                f"legend row {item['period']} overflow/overlap value={value_rect} caption={caption_rect} item={item_rect}",
            )
            if index > 0:
                previous_rect = items[index - 1]["rect"]
                check(
                    previous_rect is not None
                    and item_rect is not None
                    and previous_rect["bottom"] <= item_rect["top"] + 0.8,
                    f"legend rows overlap at {item['period']}",
                )
            if legend_rect:
                check(
                    item_rect is not None
                    and item_rect["left"] >= legend_rect["left"] - 1.0
                    and item_rect["right"] <= legend_rect["right"] + 1.0
                    and item_rect["top"] >= legend_rect["top"] - 1.0
                    and item_rect["bottom"] <= legend_rect["bottom"] + 1.0,
                    f"legend row {item['period']} escapes legend bounds",
                )
        try:
            _assert_color(
                panel["availabilityPanel"]["backgroundColor"],
                roles["tile_bg"],
                f"{label} availability surface",
            )
        except AssertionError as exc:
            failures.append(str(exc))

        # Statistics: three independent tiles using one shared base in a 2 + 1 grid.
        stat_cells = layout["panelLayout"]["statsCells"]
        check(len(stat_cells) == 3, "statistics cells missing")
        if len(stat_cells) == 3:
            last_cell, average_cell, total_cell = stat_cells
            stats_grid_style = panel["statsPanel"]
            check(
                stats_grid_style["backgroundColor"] in ("rgba(0, 0, 0, 0)", "transparent")
                and stats_grid_style["boxShadow"] == "none"
                and stats_grid_style["paddingTop"] == "0px"
                and stats_grid_style["paddingLeft"] == "0px",
                f"statistics grid must not paint a shared panel surface: {stats_grid_style}",
            )
            cell_backgrounds = [cell["backgroundColor"] for cell in panel["statCells"]]
            cell_shadows = [cell["boxShadow"] for cell in panel["statCells"]]
            cell_radii = [cell["borderRadius"] for cell in panel["statCells"]]
            check(
                len(cell_backgrounds) == 3
                and all(
                    value not in ("", "rgba(0, 0, 0, 0)", "transparent")
                    for value in cell_backgrounds
                )
                and len(set(cell_backgrounds)) == 1
                and cell_backgrounds[0] == panel["availabilityPanel"]["backgroundColor"]
                and len(set(cell_radii)) == 1
                and all(radius not in ("", "0px", "0") for radius in cell_radii)
                and len(set(cell_shadows)) == 1,
                f"statistics tiles lack independent matching surfaces: bg={cell_backgrounds} radius={cell_radii} shadow={cell_shadows}",
            )
            check(
                all(
                    cell[key] in ("0px", "0")
                    for cell in panel["statCells"]
                    for key in (
                        "borderLeftWidth",
                        "borderTopWidth",
                        "borderRightWidth",
                        "borderBottomWidth",
                    )
                )
                and panel["statCells"][0]["backgroundImage"] == "none",
                f"statistics tiles retain separators/shared decoration: {panel['statCells']}",
            )
            expected_inline = 8 if rec["width"] <= 390 else 12
            for cell in stat_cells:
                pads = (
                    round(cell["paddingTop"], 2),
                    round(cell["paddingRight"], 2),
                    round(cell["paddingBottom"], 2),
                    round(cell["paddingLeft"], 2),
                )
                check(
                    abs(pads[0] - 10) <= 0.15
                    and abs(pads[2] - 10) <= 0.15
                    and abs(pads[1] - expected_inline) <= 0.15
                    and abs(pads[3] - expected_inline) <= 0.15,
                    f"statistics tile padding {pads} expected 10/{expected_inline}",
                )
                check(
                    cell["readingRect"] is not None and cell["headRect"] is not None,
                    "statistics reading/head missing",
                )
                if cell["readingRect"] and cell["headRect"]:
                    check(
                        cell["headRect"]["bottom"] <= cell["readingRect"]["top"] - 2.0,
                        f"statistics header too close/overlaps reading: {cell['headRect']} / {cell['readingRect']}",
                    )
                    check(
                        cell["headRect"]["left"] >= cell["rect"]["left"] + cell["paddingLeft"] - 0.6
                        and cell["headRect"]["top"]
                        >= cell["rect"]["top"] + cell["paddingTop"] - 0.6
                        and cell["headRect"]["right"]
                        <= cell["rect"]["right"] - cell["paddingRight"] + 1.0,
                        "statistics header escapes tile padding",
                    )
                    caption = cell["captionRect"]
                    if caption is not None:
                        caption_nested = (
                            cell["readingRect"]["top"] <= caption["top"] + 1.0
                            and caption["bottom"] <= cell["readingRect"]["bottom"] + 1.0
                        )
                        check(
                            (
                                cell["readingRect"]["bottom"] <= caption["top"] + 1.0
                                or caption_nested
                            )
                            and caption["bottom"]
                            <= cell["rect"]["bottom"] - cell["paddingBottom"] + 1.2,
                            "statistics value overlaps/escapes caption",
                        )
            # Explicit 2 + 1 geometry: Last and Average share row one; Total sits left in row two.
            rects = [cell["rect"] for cell in stat_cells]
            check(all(rect is not None for rect in rects), f"statistics rects missing: {rects}")
            if all(rect is not None for rect in rects):
                first_gap = rects[1]["left"] - rects[0]["right"]
                row_gap = rects[2]["top"] - rects[0]["bottom"]
                check(
                    abs(rects[0]["top"] - rects[1]["top"]) <= 1.0
                    and abs(rects[0]["height"] - rects[1]["height"]) <= 1.0
                    and abs(rects[0]["width"] - rects[1]["width"]) <= 1.0
                    and first_gap > 0.5,
                    f"Last/Average must form an equal two-tile first row: {rects}",
                )
                check(
                    abs(rects[2]["left"] - rects[0]["left"]) <= 1.0
                    and abs(rects[2]["width"] - rects[0]["width"]) <= 1.0
                    and abs(rects[2]["height"] - rects[0]["height"]) <= 1.5
                    and abs((rects[1]["left"] - rects[2]["right"]) - first_gap) <= 1.0
                    and row_gap > 0.5,
                    f"Total must be an equal base tile left-aligned on row two with an empty second cell: {rects} gap={first_gap}/{row_gap}",
                )
                check(
                    rects[2]["height"] >= 131.0,
                    f"Total tile height too small: {rects[2]}",
                )
            check(
                panel["statReading"]["alignSelf"] == "center",
                "statistics readings not vertically centered",
            )
            check(
                panel["statUnitFontSize"] is not None
                and panel["statNumberFontSize"] is not None
                and panel["statUnitFontSize"] < panel["statNumberFontSize"],
                "statistics unit not smaller than number",
            )
            check(
                [cell["headIcon"].get("iconName") for cell in stat_cells]
                == ["mdi:calendar-clock", "mdi:timer-outline", "mdi:counter"]
                and len({cell["headIcon"].get("iconName") for cell in stat_cells}) == 3,
                f"statistics header MDI icons wrong: {[cell['headIcon'].get('iconName') for cell in stat_cells]}",
            )
            cell_head_style = stat_cells[0]["headIcon"].get("style") or {}
            for cell in stat_cells:
                icon_info = cell["headIcon"]
                head_style = cell.get("headStyle") or {}
                check(
                    icon_info.get("present") is True
                    and icon_info.get("isIconWell") is True
                    and icon_info.get("classes") == "po-icon-well"
                    and icon_info.get("rect") is not None
                    and abs(icon_info["rect"]["width"] - 40) <= 0.6
                    and abs(icon_info["rect"]["height"] - 40) <= 0.6
                    and icon_info.get("svgRect") is not None
                    and abs(icon_info["svgRect"]["width"] - 18) <= 0.6
                    and abs(icon_info["svgRect"]["height"] - 18) <= 0.6
                    and all(
                        icon_info["style"].get(key) == cell_head_style.get(key)
                        for key in (
                            "width",
                            "height",
                            "borderRadius",
                            "backgroundColor",
                            "color",
                            "boxShadow",
                        )
                    )
                    and all(
                        icon_info["style"].get(key) == hist_style.get(key)
                        for key in (
                            "width",
                            "height",
                            "borderRadius",
                            "backgroundColor",
                            "color",
                            "boxShadow",
                        )
                    ),
                    f"statistics header icon well diverges from shared pattern: {icon_info} vs {hist_style}",
                )
                if rec["scenario"] == "runtime_ok":
                    check(
                        all(
                            icon_info["style"].get(key) == source_well_style.get(key)
                            for key in (
                                "width",
                                "height",
                                "borderRadius",
                                "backgroundColor",
                                "color",
                                "boxShadow",
                            )
                        ),
                        f"statistics header icon well differs from source tile well: {icon_info['style']} vs {source_well_style}",
                    )
                check(
                    all(
                        head_style.get(key) == source_head_style.get(key)
                        for key in header_style_keys
                    )
                    and head_style.get("gap") == source_head_style.get("gap")
                    and head_style.get("gap") not in ("", "0px")
                    and cell["headRect"] is not None
                    and abs(cell["headRect"]["height"] - 40) <= 0.6
                    and cell["headLabelRect"] is not None
                    and abs(
                        cell["headLabelRect"]["left"]
                        - icon_info["rect"]["right"]
                        - float(str(head_style.get("gap", "0px")).replace("px", ""))
                    )
                    <= 0.6
                    and cell["headLabelRect"]["right"] <= cell["headRect"]["right"] + 1.5
                    and cell["headLabelRect"]["top"] >= cell["headRect"]["top"] - 1
                    and cell["headLabelRect"]["bottom"] <= cell["headRect"]["bottom"] + 1.5
                    and abs(cell["headLabelRect"]["centerY"] - icon_info["rect"]["centerY"]) <= 1.2,
                    f"statistics header alignment/spacing differs from source tile: {head_style} rect={cell['headRect']} label={cell.get('headLabelRect')} icon={icon_info} source={source_head_style}",
                )
                check(
                    all(
                        cell["headLabelStyle"].get(key) == source_name_style.get(key)
                        for key in (
                            "fontFamily",
                            "fontWeight",
                            "lineHeight",
                            "letterSpacing",
                            "textTransform",
                        )
                    )
                    and abs(
                        float(cell["headLabelStyle"].get("fontSize", 0))
                        - float(str(source_name_style.get("fontSize", "0px")).replace("px", ""))
                    )
                    <= 0.1
                    and (
                        rec["scenario"] == "active_outage"
                        or cell["headLabelStyle"].get("color") == source_name_style.get("color")
                    ),
                    f"statistics header label typography differs from source: {cell['headLabelStyle']} vs {source_name_style}",
                )
                if rec["scenario"] == "active_outage":
                    check(
                        head_style.get("color") == items[0]["captionColor"]
                        and cell["headLabelStyle"].get("color") == items[0]["captionColor"],
                        "statistics headers must keep standard muted ink during active outage",
                    )
            check(
                max(cell["headRect"]["height"] for cell in stat_cells)
                - min(cell["headRect"]["height"] for cell in stat_cells)
                <= 0.6
                and len({cell["headLabelStyle"]["fontSize"] for cell in stat_cells}) == 1
                and len({cell["headLabelStyle"]["color"] for cell in stat_cells}) == 1,
                "statistics headers are not aligned uniformly",
            )
            check(
                all(
                    stat_cells[index]["paddingTop"] == 10
                    and stat_cells[index]["paddingLeft"] == expected_inline
                    for index in range(3)
                ),
                "statistics tiles do not share unified padding",
            )
            # Average chart occupies the area below the shared header; Last keeps its reading and caption.
            check(
                average_cell["headRect"] is not None
                and average_cell["readingRect"] is not None
                and average_cell["readingRect"]["top"] >= average_cell["headRect"]["bottom"] + 1.0
                and average_cell["readingRect"]["bottom"]
                <= average_cell["rect"]["bottom"] - average_cell["paddingBottom"] + 1.0,
                f"Average chart area must sit below the header inside tile padding: head={average_cell['headRect']} chart={average_cell['readingRect']} cell={average_cell['rect']}",
            )
            check(
                last_cell["readingRect"] is not None
                and last_cell["readingRect"]["bottom"]
                <= last_cell["rect"]["bottom"] - last_cell["paddingBottom"] + 1.0,
                f"Last reading escapes tile padding: {last_cell['readingRect']} / {last_cell['rect']}",
            )
        captioned = [
            cell for cell in stat_cells if cell["captionRect"] is not None and cell["captionText"]
        ]
        if len(captioned) == 0:
            caption_sizes = []
        else:
            caption_sizes = [
                cell["captionStyle"]["fontSize"] for cell in captioned if cell["captionStyle"]
            ]
        check(
            all(
                cell["captionStyle"]["whiteSpace"] != "nowrap"
                for cell in captioned
                if cell["captionStyle"]
            ),
            "statistics captions must wrap",
        )
        check(
            all(abs(size - 12) <= 0.1 for size in caption_sizes),
            f"statistics compact caption typography mismatch {caption_sizes}",
        )
        expected_last_sub = "01:00:00" if rec["scenario"] == "active_outage" else "00:03:30"
        check(
            layout["lastSub"] == expected_last_sub
            and "awaria" not in layout["lastSub"]
            and layout["averageSub"] == "",
            f"statistics last caption must show only duration: last={layout['lastSub']!r} avg={layout['averageSub']!r}",
        )
        expected_last = (
            ("31.12.2026", "09:42:00", "", "ongoing", "Trwa")
            if rec["scenario"] == "active_outage"
            else ("30.06.2026", "21:00:00", "21:03:30", "ok", "")
        )
        check(
            layout["lastDate"] == expected_last[0]
            and layout["lastTime"] == expected_last[1]
            and layout["lastStartTime"] == expected_last[1]
            and layout["lastEndTime"] == expected_last[2]
            and layout["lastState"] == expected_last[3]
            and layout["lastStateText"] == expected_last[4],
            f"last outage date/start/end/state {layout['lastDate']} {layout['lastStartTime']} {layout['lastEndTime']} {layout['lastState']}/{layout['lastStateText']}",
        )
        check(
            layout["lastDateFontSize"] is not None
            and layout["lastStartFontSize"] is not None
            and layout["lastStartFontSize"] < layout["lastDateFontSize"]
            and abs(layout["lastStartFontSize"] - 12) <= 0.1,
            f"last date/time font hierarchy wrong {layout['lastDateFontSize']}/{layout['lastStartFontSize']}",
        )
        check(
            layout["lastStartColor"] == layout["lastSeparatorColor"]
            and (not layout["lastEndColor"] or layout["lastEndColor"] == layout["lastStartColor"]),
            f"separator and start/end clocks must share one colour: {layout['lastStartColor']} / {layout['lastEndColor']} / {layout['lastSeparatorColor']}",
        )
        if rec["scenario"] == "active_outage":
            check(
                layout["lastSeparator"] == "·"
                and layout["lastEndTime"] == ""
                and layout["lastActive"] == "true"
                and "09:42:00" in layout["lastTimesText"]
                and "Trwa" in layout["lastTimesText"]
                and "po-stat-time--end" not in layout["lastTimesText"],
                f"active Last tile must show start time and ongoing state, no fake end: {layout['lastTimesText']!r}",
            )
        else:
            check(
                layout["lastSeparator"] == "·"
                and layout["lastActive"] is None
                and layout["lastStartRect"] is not None
                and layout["lastEndRect"] is not None
                and layout["lastSepRect"] is not None
                and layout["lastStartRect"]["right"] <= layout["lastSepRect"]["left"] + 1.0
                and layout["lastSepRect"]["right"] <= layout["lastEndRect"]["left"] + 1.0
                and abs(layout["lastStartRect"]["centerY"] - layout["lastEndRect"]["centerY"])
                <= 1.2
                and abs(layout["lastStartFontSize"] - layout["lastEndFontSize"]) <= 0.1
                and layout["lastEndColor"] == layout["lastStartColor"]
                and layout["lastDateRect"] is not None
                and layout["lastTimesRect"] is not None
                and layout["lastDateRect"]["bottom"] <= layout["lastTimesRect"]["top"] + 1.0
                and layout["lastSubRect"] is not None
                and layout["lastTimesRect"]["bottom"] <= layout["lastSubRect"]["top"] + 1.0,
                f"finished Last tile must render date, one-line start · end and duration below: {layout['lastStartRect']}/{layout['lastSepRect']}/{layout['lastEndRect']}/{layout['lastDateRect']}/{layout['lastTimesRect']}/{layout['lastSubRect']}",
            )
        # Average chart: Halcyon SensorCard construction clipped to the tile bottom/radius.
        average_chart = layout["averageChart"]
        check(
            layout["averageTag"] == "button"
            and layout["averageType"] == "button"
            and layout["averageAction"] == "open-average"
            and layout["averageHasPopup"] == "dialog"
            and layout["averageControls"] == "po-average-dialog"
            and layout["averageAriaLabel"] is not None
            and "00:19:53" in layout["averageAriaLabel"]
            and "otwórz historię zmian" in layout["averageAriaLabel"]
            and layout["averageCellPointer"] == "pointer",
            f"average tile must be a keyboard-operable dialog trigger: tag={layout['averageTag']} type={layout['averageType']} action={layout['averageAction']} aria={layout['averageAriaLabel']!r}",
        )
        check(
            layout["averageState"] == "ok"
            and layout["averagePoints"] == "6"
            and layout["averageWindow"] == "5"
            and layout["averageSampleCount"] == "5"
            and layout["averageLatestAttr"] == "00:19:53"
            and layout["averageLatest"] == "00:19:53"
            and layout["averageSub"] == "",
            f"rolling average presentation for six events wrong: state={layout['averageState']} points={layout['averagePoints']} window={layout['averageWindow']} sample={layout['averageSampleCount']} latest={layout['averageLatestAttr']}/{layout['averageLatest']}",
        )
        check(
            average_chart["present"] is True
            and average_chart["wrapRole"] == "img"
            and average_chart["ariaLabel"] is not None
            and "00:19:53" in average_chart["ariaLabel"]
            and "6 zakończonych awarii" in average_chart["ariaLabel"]
            and "°C" not in average_chart["ariaLabel"],
            f"average chart accessible summary wrong: {average_chart}",
        )
        check(
            average_chart["viewBox"] == "0 0 100 40"
            and average_chart["preserveAspectRatio"] == "none"
            and average_chart["vectorEffect"] == "non-scaling-stroke",
            f"average chart must reuse the Halcyon 100×40 viewBox and non-scaling stroke: {average_chart}",
        )
        check(
            average_chart["linePath"].startswith("M0.00 ")
            and average_chart["linePath"].count(" L") == 5
            and average_chart["areaPath"] == average_chart["linePath"] + " L100 40 L0 40 Z"
            and "NaN" not in average_chart["linePath"]
            and "undefined" not in average_chart["linePath"],
            f"average chart line/area geometry wrong: {average_chart['linePath']} / {average_chart['areaPath']}",
        )
        line_color = _parse_color(average_chart["lineStroke"])
        area_color = _parse_color(average_chart["areaFill"])
        check(
            line_color is not None
            and average_chart["lineWidth"] == "2px"
            and average_chart["lineCap"] == "round"
            and average_chart["lineJoin"] == "round"
            and area_color is not None
            and 0.12 <= area_color[3] <= 0.24
            and max(abs(line_color[i] - area_color[i]) for i in range(3)) <= 1.5,
            f"average chart line/area must use the Halcyon accent with a 2px rounded line and faint 18% area: line={average_chart['lineStroke']}/{average_chart['lineWidth']}/{average_chart['lineCap']}/{average_chart['lineJoin']} area={average_chart['areaFill']}",
        )
        cell_rect = average_chart["cellRect"]
        check(
            average_chart["rect"] is not None
            and average_chart["latestRect"] is not None
            and cell_rect is not None
            and average_chart["position"] == "absolute"
            and average_chart["overflow"] == "hidden"
            and average_chart["pointerEvents"] == "none"
            and layout["averageCellOverflow"] == "hidden"
            and layout["averageCellRadius"] not in ("", "0px")
            and average_chart["rect"]["top"] >= average_cell["headRect"]["bottom"] + 1.0
            and average_chart["latestRect"]["bottom"] <= average_chart["rect"]["top"] + 1.5
            and average_chart["rect"]["height"] >= 21.0
            and abs(average_chart["rect"]["bottom"] - cell_rect["bottom"]) <= 1.2
            and abs(average_chart["rect"]["left"] - cell_rect["left"]) <= 1.2
            and abs(average_chart["rect"]["right"] - cell_rect["right"]) <= 1.2
            and average_chart["rect"]["top"] >= cell_rect["top"] - 1.0,
            f"average chart must be an absolute bottom layer clipped by the tile shape/radius without escaping: latest={average_chart['latestRect']} chart={average_chart['rect']} head={average_cell['headRect']} cell={cell_rect} style={ {k: average_chart[k] for k in ('position', 'overflow', 'pointerEvents')} } clip={layout['averageCellOverflow']}/{layout['averageCellRadius']}",
        )
        expected_total = (
            ("7", "(02:41:59)") if rec["scenario"] == "active_outage" else ("6", "(01:41:59)")
        )
        check(
            layout["totalNumber"] == expected_total[0]
            and layout["totalUnit"] == "awarii"
            and layout["totalTime"] == expected_total[1],
            f"total statistics {layout['totalNumber']}/{layout['totalUnit']}/{layout['totalTime']}",
        )

        # History header/body unified and icon unchanged.
        disclosure = layout["disclosure"]
        check(
            disclosure["present"] and disclosure["tagName"] == "button",
            "history header not a button",
        )
        check(
            disclosure["title"] == "Ostatnie awarie" and disclosure["iconName"] == "mdi:history",
            "history title/icon wrong",
        )
        check(
            disclosure["panelBackground"]
            == disclosure["bodyBackground"]
            == disclosure["toggleBackground"],
            "history surfaces differ",
        )

        check(
            rec["contrast"]["checked"] >= 10, f"too few contrast nodes {rec['contrast']['checked']}"
        )
        check(not rec["contrast"]["low"], f"contrast failures {rec['contrast']['low'][:2]}")

    runtime_details = metrics.get("runtimeDetails") or []
    assert len(runtime_details) == len(KEY_PROFILES) * 3
    for item in runtime_details:
        toggle_label = f"runtime disclosure {item.get('profile')} {item.get('width')}px"
        assert "error" not in item, f"{toggle_label}: {item.get('error')}"
        before = item["before"]
        collapsed = item["collapsed"]
        rerendered = item["afterRerenderCollapsed"]
        expanded = item["expandedAgain"]
        assert item["sameNodes"] is True, f"{toggle_label}: toggle rebuilt DOM"
        assert item["seqBefore"] == item["seqAfterCollapse"] == item["seqAfterExpand"], (
            f"{toggle_label}: disclosure triggered runtime fetch"
        )
        assert before["toggle"]["expanded"] == "true", f"{toggle_label}: not expanded initially"
        assert before["toggle"]["focused"] is True, f"{toggle_label}: toggle cannot take focus"
        assert before["toggle"]["focusVisible"] is True, f"{toggle_label}: no visible focus"
        assert before["toggle"]["outlineStyle"] != "none", f"{toggle_label}: focus outline missing"
        assert before["toggle"]["outlineWidth"] not in ("", "0px"), (
            f"{toggle_label}: focus outline width {before['toggle']['outlineWidth']}"
        )
        assert before["toggle"]["outlineColor"] not in ("", "transparent", "rgba(0, 0, 0, 0)"), (
            f"{toggle_label}: focus outline color {before['toggle']['outlineColor']}"
        )
        assert before["toggle"]["outlineOffset"] not in ("", "0px"), (
            f"{toggle_label}: focus outline offset"
        )
        assert before["toggle"]["label"] == "Ukryj dodatkowe parametry"
        assert abs(_transform_rotation_degrees(before["toggle"]["iconTransform"]) - 180.0) <= 1.0, (
            f"{toggle_label}: expanded icon must point up {before['toggle']['iconTransform']}"
        )
        history_before = item.get("historyBefore") or {}
        assert before["toggle"]["iconTransitionProperty"] == history_before.get(
            "chevronTransitionProperty"
        ), (
            f"{toggle_label}: runtime transition property differs from history: "
            f"{before['toggle']['iconTransitionProperty']!r}/{history_before.get('chevronTransitionProperty')!r}"
        )
        assert before["toggle"]["iconTransitionDuration"] == history_before.get(
            "chevronTransitionDuration"
        ), (
            f"{toggle_label}: runtime transition duration differs from history: "
            f"{before['toggle']['iconTransitionDuration']!r}/{history_before.get('chevronTransitionDuration')!r}"
        )
        assert before["toggle"]["iconTransitionTimingFunction"] == history_before.get(
            "chevronTransitionTimingFunction"
        ), (
            f"{toggle_label}: runtime easing differs from history: "
            f"{before['toggle']['iconTransitionTimingFunction']!r}/{history_before.get('chevronTransitionTimingFunction')!r}"
        )
        history_rotation = _transform_rotation_degrees(history_before.get("chevronTransform", ""))
        runtime_rotation = _transform_rotation_degrees(before["toggle"]["iconTransform"])
        assert abs(runtime_rotation - history_rotation) <= 1.0, (
            f"{toggle_label}: expanded runtime arrow {runtime_rotation} differs from history {history_rotation}"
        )
        assert "transform" in before["toggle"]["iconTransitionProperty"], (
            f"{toggle_label}: arrow not animated {before['toggle']['iconTransitionProperty']}"
        )
        clock_top_gap = before["clockRect"]["top"] - before["mainRect"]["top"]
        clock_bottom_gap = before["mainRect"]["bottom"] - before["clockRect"]["bottom"]
        assert abs(clock_top_gap - clock_bottom_gap) <= 1.0, (
            f"{toggle_label}: clock margins unbalanced {clock_top_gap}/{clock_bottom_gap}"
        )
        assert 8.0 <= clock_top_gap <= 16.0, (
            f"{toggle_label}: clock vertical margin not compact {clock_top_gap}"
        )
        assert before["clockMarginTop"] == 0 and before["clockMarginBottom"] == 0, (
            f"{toggle_label}: clock auto margins still present {before['clockMarginTop']}/{before['clockMarginBottom']}"
        )
        assert before["mainRect"]["height"] <= before["clockRect"]["height"] + 32.0, (
            f"{toggle_label}: clock area still has excessive reserve {before['mainRect']['height']} for clock {before['clockRect']['height']}"
        )
        assert before["separatorRect"]["top"] - before["clockRect"]["bottom"] >= 8.0, (
            f"{toggle_label}: clock touches separator {before['separatorRect']['top'] - before['clockRect']['bottom']}"
        )
        duration_text = before["toggle"]["iconTransitionDuration"].split(",")[0].strip()
        if duration_text.endswith("ms"):
            duration = float(duration_text[:-2]) / 1000.0
        elif duration_text.endswith("s"):
            duration = float(duration_text[:-1])
        else:
            duration = 0.0
        assert 0.08 <= duration <= 0.4, f"{toggle_label}: motion duration {duration_text!r}"
        assert before["separatorButtonCount"] == 1, (
            f"{toggle_label}: only toggle should be clickable"
        )
        assert all(
            line["tag"] == "span" and line["ariaHidden"] == "true"
            for line in before["separatorLines"]
        ), f"{toggle_label}: separator lines must be decorative spans"
        assert collapsed["toggle"]["expanded"] == "false", f"{toggle_label}: click did not collapse"
        assert collapsed["toggle"]["label"] == "Pokaż dodatkowe parametry", (
            f"{toggle_label}: collapse label {collapsed['toggle']['label']!r}"
        )
        assert collapsed["detailsHidden"] is True and collapsed["detailsDisplay"] == "none", (
            f"{toggle_label}: details still displayed when collapsed"
        )
        assert collapsed["detailsVisible"] is False and collapsed["columns"] == 0, (
            f"{toggle_label}: collapsed details still occupy grid"
        )
        collapsed_raw = collapsed["detailsRectRaw"]
        assert collapsed_raw is None or (
            collapsed_raw["width"] == 0 and collapsed_raw["height"] == 0
        ), f"{toggle_label}: hidden details still have box {collapsed_raw}"
        assert collapsed["separatorVisible"] is True and collapsed["togglePresent"] is True, (
            f"{toggle_label}: disclosure control disappeared after collapse"
        )
        assert collapsed["tileRect"]["height"] < before["tileRect"]["height"] - 30, (
            f"{toggle_label}: collapsed tile not compact "
            f"{collapsed['tileRect']['height']} vs {before['tileRect']['height']}"
        )
        assert abs(collapsed["mainRect"]["height"] - before["mainRect"]["height"]) <= 1.5, (
            f"{toggle_label}: clock area changed height on collapse "
            f"{collapsed['mainRect']['height']} vs {before['mainRect']['height']}"
        )
        assert collapsed["mainRect"]["height"] <= collapsed["clockRect"]["height"] + 32.0, (
            f"{toggle_label}: collapsed clock area excessive {collapsed['mainRect']['height']}"
        )
        assert collapsed["clock"] == before["clock"], f"{toggle_label}: clock changed on collapse"
        rotation = _transform_rotation_degrees(collapsed["toggle"]["iconTransform"])
        assert abs(rotation) <= 1.0, (
            f"{toggle_label}: collapsed arrow must point down {rotation} from {collapsed['toggle']['iconTransform']}"
        )
        assert rerendered["toggle"]["expanded"] == "false", (
            f"{toggle_label}: collapse state lost on HA re-render"
        )
        assert rerendered["detailsHidden"] is True and rerendered["columns"] == 0, (
            f"{toggle_label}: re-render reopened details"
        )
        assert item["detailsStateAfterRerender"] is False, (
            f"{toggle_label}: disclosure state not local to card instance"
        )
        assert expanded["toggle"]["expanded"] == "true", (
            f"{toggle_label}: second click did not expand"
        )
        assert expanded["toggle"]["label"] == "Ukryj dodatkowe parametry"
        assert expanded["detailsVisible"] is True and expanded["columns"] == 2, (
            f"{toggle_label}: details did not return in two columns"
        )
        assert expanded["clock"] == before["clock"], f"{toggle_label}: clock changed on expand"
        assert {d["key"]: d["value"] for d in expanded["details"]} == {
            d["key"]: d["value"] for d in before["details"]
        }, f"{toggle_label}: parameter values changed after collapse/expand"
        assert item["detailsStateAfterExpand"] is True, f"{toggle_label}: state not restored"
        assert (
            abs(_transform_rotation_degrees(expanded["toggle"]["iconTransform"]) - 180.0) <= 1.0
        ), f"{toggle_label}: arrow did not rotate back to expanded-up state"

    # Same state keeps the same clock typography on all checked widths.
    for profile in KEY_PROFILES:
        for width in (390, 1440):
            normal = next(
                r
                for r in records
                if r["profile"] == profile and r["width"] == width and r["scenario"] == "runtime_ok"
            )
            outage = next(
                r
                for r in records
                if r["profile"] == profile
                and r["width"] == width
                and r["scenario"] == "active_outage"
            )
            assert (
                normal["layout"]["runtime"]["clockFontSize"]
                == outage["layout"]["runtime"]["clockFontSize"]
            )

    # Targeted editor visibility/order verification at desktop and mobile.
    editor_metrics = metrics.get("targetedEditor") or {}
    editor_layouts = editor_metrics.get("layouts") or []
    assert len(editor_layouts) == 2
    assert [item["width"] for item in editor_layouts] == [760, 390]
    for item in editor_layouts:
        label = f"editor {item['width']}px"
        assert not item["overflow"], f"{label}: overflow {item['overflow'][:3]}"
        assert not item["clipped"], f"{label}: clipped {item['clipped'][:3]}"
        assert item["documentOverflow"] is False, f"{label}: document overflow"
        rows = item["snapshot"]["layoutRows"]
        assert [row["id"] for row in rows] == [
            "power_source",
            "outage_status",
            "battery_runtime",
            "history",
            "availability",
            "statistics",
        ], f"{label}: layout rows order"
        for index, row in enumerate(rows):
            assert row["name"], f"{label}: missing label for {row['id']}"
            assert row["visibleState"] == "visible" and row["hiddenClass"] is False
            assert row["visibilityText"] == "Ukryj"
            assert row["visibilityAria"] == f"Ukryj: {row['name']}"
            assert row["visibilityDataVisible"] == "true" and row["visibilityDisabled"] is False
            assert row["visibilityType"] == "button"
            assert row["handleTag"] == "span" and row["role"] == "listitem"
            assert row["handleDraggable"] == "true" and row["handleRole"] == "img"
            assert row["handleIcon"] == "mdi:drag"
            assert row["handleAria"] == f"Przeciągnij, aby zmienić kolejność: {row['name']}"
            assert row["handleTitle"] == row["handleAria"]
            assert row["upIcon"] == "mdi:arrow-up" and row["downIcon"] == "mdi:arrow-down"
            assert row["upAria"] == f"Przesuń w górę: {row['name']}"
            assert row["downAria"] == f"Przesuń w dół: {row['name']}"
            assert row["upDisabled"] is (index == 0)
            assert row["downDisabled"] is (index == len(rows) - 1)
            assert (row["upDisabledAttr"] == "true") is (index == 0)
            assert (row["downDisabledAttr"] == "true") is (index == len(rows) - 1)
            rect_keys = (
                "handleRect",
                "nameRect",
                "visibilityRect",
                "upRect",
                "downRect",
            )
            rects = [row[key] for key in rect_keys]
            assert all(
                rect is not None and rect["width"] > 0 and rect["height"] > 0 for rect in rects
            ), f"{label}: missing control geometry for {row['id']}"
            assert all(
                row["rect"]["left"] - 0.5 <= rect["left"]
                and rect["right"] <= row["rect"]["right"] + 0.5
                and row["rect"]["top"] - 0.5 <= rect["top"]
                and rect["bottom"] <= row["rect"]["bottom"] + 0.5
                for rect in rects
            ), f"{label}: control outside row for {row['id']}"
            assert all(
                rects[i]["right"] <= rects[i + 1]["left"] + 1.0 for i in range(len(rects) - 1)
            ), f"{label}: controls overlap or change order for {row['id']}"
            assert row["name"] in item["snapshot"]["bodyText"], f"{label}: label text missing"
    workflow = editor_metrics.get("workflow") or {}
    assert workflow, "editor workflow missing"
    assert workflow["before"]["config"]["layout"]["hidden"] == []
    assert workflow["hidden"]["config"]["layout"]["hidden"] == ["availability"]
    assert workflow["hidden"]["config"]["show_history"] is True
    assert len(workflow["hidden"]["config"]["layout"]["order"]) == 6
    assert workflow["hidden"]["layoutRows"][4]["visibilityText"] == "Pokaż"
    assert workflow["hidden"]["layoutRows"][4]["visibilityAria"] == "Pokaż: Dostępność zasilania"
    assert workflow["hidden"]["layoutRows"][4]["hiddenClass"] is True
    assert workflow["moved"]["config"]["layout"]["order"][1] == "battery_runtime"
    assert workflow["moved"]["config"]["layout"]["hidden"] == ["availability"]
    assert len(set(workflow["moved"]["config"]["layout"]["order"])) == 6
    assert [row["id"] for row in workflow["moved"]["layoutRows"]] == workflow["moved"]["config"][
        "layout"
    ]["order"]
    assert workflow["restored"]["config"]["layout"]["hidden"] == []
    assert workflow["restored"]["config"]["layout"]["order"].index("availability") == 4
    assert workflow["restored"]["layoutRows"][4]["visibilityText"] == "Ukryj"
    assert workflow["reopened"]["config"]["layout"] == workflow["restored"]["config"]["layout"]
    assert [row["id"] for row in workflow["reopened"]["layoutRows"]] == workflow["restored"][
        "config"
    ]["layout"]["order"]

    # Disclosure remains keyboard accessible and preserves fetched rows on collapse.
    disclosure = metrics.get("disclosure") or {}
    snap = disclosure.get("halcyon-modern-dark:390") or {}
    assert "error" not in snap, snap
    before = snap.get("before") or {}
    assert before.get("expanded") == "true" and before.get("bodyHidden") is False
    assert (
        before.get("iconName") == "mdi:history" and before.get("chevronName") == "mdi:chevron-down"
    )
    assert before.get("toggleFocused") is True and before.get("focusVisible") is True
    assert snap.get("afterClickCollapse", {}).get("expanded") == "false"
    assert snap.get("afterClickCollapse", {}).get("rows") == before.get("rows")
    assert snap.get("afterClickExpand", {}).get("expanded") == "true"
    assert snap.get("afterClickExpand", {}).get("rows") == before.get("rows")

    # 3.1.2 history persistence: real refresh, view switch, independent instances, config edit.
    persistence = metrics.get("persistence") or {}
    assert "error" not in persistence, persistence
    initial_p = persistence["initial"]
    collapsed_p = persistence["collapsed"]
    reloaded_p = persistence["reloaded"]
    canonical_key = f"power-outages-card.ui.v1.{initial_p['cardId']}.history"
    assert initial_p["historyExpanded"] is True
    assert initial_p["disclosure"]["expanded"] == "true"
    assert initial_p["disclosure"]["bodyHidden"] is False
    assert initial_p["disclosure"]["rows"] == 6
    assert initial_p["cardId"].startswith("po-") and len(initial_p["cardId"]) >= 10
    assert initial_p["savedConfig"] is not None
    assert initial_p["savedConfig"]["instance_id"] == initial_p["cardId"]
    assert collapsed_p["historyExpanded"] is False
    assert collapsed_p["disclosure"]["expanded"] == "false"
    assert collapsed_p["disclosure"]["bodyHidden"] is True
    assert collapsed_p["disclosure"]["rows"] == 6
    assert collapsed_p["values"].get(canonical_key) == '{"historyExpanded":false}'
    assert reloaded_p["cardId"] == initial_p["cardId"]
    assert reloaded_p["historyExpanded"] is False
    assert reloaded_p["disclosure"]["expanded"] == "false"
    assert reloaded_p["disclosure"]["bodyHidden"] is True
    assert reloaded_p["disclosure"]["rows"] == 6
    assert reloaded_p["disclosure"]["rowIds"] == initial_p["disclosure"]["rowIds"]
    assert reloaded_p["timer"] is True
    view_cycle = persistence["view_cycle"]
    assert view_cycle["before"]["id"] == initial_p["cardId"]
    assert view_cycle["after"]["id"] == initial_p["cardId"]
    assert view_cycle["before"]["historyExpanded"] is False
    assert view_cycle["after"]["historyExpanded"] is False
    assert view_cycle["after"]["disclosure"]["expanded"] == "false"
    assert view_cycle["after"]["disclosure"]["bodyHidden"] is True
    assert view_cycle["after"]["disclosure"]["rows"] == 6
    assert view_cycle["after"]["timer"] is True
    two_instances = persistence["two_instances"]
    assert two_instances["firstId"] == initial_p["cardId"] == two_instances["savedId"]
    assert two_instances["secondId"] != two_instances["firstId"]
    assert two_instances["secondExpanded"] is True
    assert two_instances["secondCollapsed"] is False
    assert two_instances["firstStill"] is False
    if metrics.get("screenshots"):
        assert persistence["screenshot"] is not None
        assert persistence["screenshot"]["bytes"] > 5000
    else:
        assert persistence["screenshot"] is None
    edited = persistence["edited"]
    assert edited["beforeId"] == edited["afterId"] == initial_p["cardId"]
    assert edited["beforeExpanded"] is False and edited["afterExpanded"] is False
    assert edited["disclosure"]["expanded"] == "false"
    assert edited["disclosure"]["rows"] == 6
    assert edited["savedConfig"]["instance_id"] == initial_p["cardId"]
    assert edited["savedConfig"]["title"] == "Awarie zasilania (edycja)"
    edited_reload = persistence["edited_reload"]
    assert edited_reload["cardId"] == initial_p["cardId"]
    assert edited_reload["historyExpanded"] is False
    assert edited_reload["disclosure"]["expanded"] == "false"
    assert edited_reload["disclosure"]["bodyHidden"] is True
    assert edited_reload["disclosure"]["rows"] == 6
    assert edited_reload["savedConfig"]["title"] == "Awarie zasilania (edycja)"

    # 3.2.0 availability interactions: one shared accent, lighter hover/focus and muted peers.
    interactions = metrics.get("availabilityInteractions") or []
    assert isinstance(interactions, list) and len(interactions) == len(KEY_PROFILES) * 2, (
        interactions
    )
    assert {(item["profile"], item["width"]) for item in interactions} == {
        (profile, width) for profile in KEY_PROFILES for width in (390, 1440)
    }
    for combo in interactions:
        label = f"availability interaction {combo['profile']} {combo['width']}px"
        initial_rings = {ring["period"]: ring for ring in combo["initial"]["rings"]}
        initial_items = {item["period"]: item for item in combo["initial"]["items"]}
        assert set(initial_rings) == set(initial_items) == {"today", "month", "year"}
        initial_arc_colors = {}
        initial_track_colors = {}
        for period in ("today", "month", "year"):
            assert initial_rings[period]["ringColorVar"] == initial_items[period]["ringColorVar"]
            assert (
                initial_rings[period]["ringHighlightVar"]
                == initial_items[period]["ringHighlightVar"]
                and initial_rings[period]["ringHighlightVar"]
            )
            assert initial_rings[period]["opacity"] == "1"
            initial_arc = _parse_color(initial_rings[period]["arcStroke"])
            initial_track = _parse_color(initial_rings[period]["trackStroke"])
            assert initial_arc is not None and initial_arc[3] > 0.95, (
                label,
                period,
                initial_arc,
            )
            assert initial_track is not None and 0.08 <= initial_track[3] <= 0.3, (
                label,
                period,
                initial_track,
            )
            initial_arc_colors[period] = initial_arc
            initial_track_colors[period] = initial_track
        # Every period starts with the exact same shared accent and track tone.
        assert len({initial_rings[period]["arcStroke"] for period in initial_rings}) == 1, (
            label,
            "all base ring strokes must be identical",
            initial_arc_colors,
        )
        assert len({initial_rings[period]["trackStroke"] for period in initial_rings}) == 1, (
            label,
            "all base ring tracks must be identical",
            initial_track_colors,
        )
        assert len({initial_items[period]["valueColor"] for period in initial_items}) == 1, (
            label,
            "all base legend values must share one colour",
        )
        assert len(combo["hovers"]) == 6
        assert len(combo["focus"]) == 3
        for hover in combo["hovers"]:
            period = hover["period"]
            target = hover["target"]
            snapshot = hover["snapshot"]
            rings = {ring["period"]: ring for ring in snapshot["rings"]}
            items = {item["period"]: item for item in snapshot["items"]}
            active_arc = _parse_color(rings[period]["arcStroke"])
            base_arc = initial_arc_colors[period]
            active_track = _parse_color(rings[period]["trackStroke"])
            assert active_arc is not None and active_arc[3] > 0.95, (
                f"{label} {period} via {target}: ring not highlighted {rings[period]['arcStroke']}"
            )
            assert all(active_arc[i] >= base_arc[i] - 0.5 for i in range(3)) and any(
                active_arc[i] > base_arc[i] + 1 for i in range(3)
            ), (
                f"{label} {period} via {target}: highlight must be a lighter variant of the same accent: base={base_arc} active={active_arc}",
            )
            assert active_track is not None and active_track[3] > initial_track_colors[period][3], (
                f"{label} {period} via {target}: ring track not highlighted"
            )
            assert rings[period]["opacity"] == "1", (
                f"{label} {period} via {target}: highlighted ring opacity {rings[period]['opacity']}"
            )
            assert items[period]["valueColor"] != initial_items[period]["valueColor"], (
                f"{label} {period} via {target}: legend value not highlighted"
            )
            assert items[period]["captionColor"] != initial_items[period]["captionColor"], (
                f"{label} {period} via {target}: merged availability caption not highlighted"
            )
            assert _parse_color(items[period]["captionColor"])[3] > 0.95
            for other in ("today", "month", "year"):
                if other == period:
                    continue
                other_arc = _parse_color(rings[other]["arcStroke"])
                assert other_arc is not None and other_arc[3] > 0.95, (
                    f"{label} {period}: non-active ring {other} changed base colour"
                )
                assert rings[other]["arcStroke"] == initial_rings[other]["arcStroke"], (
                    f"{label} {period}: non-active ring {other} base colour changed"
                )
                assert float(rings[other]["opacity"]) < 0.9, (
                    f"{label} {period}: non-active ring {other} not muted: {rings[other]['opacity']}"
                )
                assert items[other]["valueColor"] == initial_items[other]["valueColor"]
                assert items[other]["captionColor"] == initial_items[other]["captionColor"]
        for period in ("today", "month", "year"):
            ring_hover = next(
                hover["snapshot"]
                for hover in combo["hovers"]
                if hover["period"] == period and hover["target"] == "ring"
            )
            item_hover = next(
                hover["snapshot"]
                for hover in combo["hovers"]
                if hover["period"] == period and hover["target"] == "item"
            )
            assert ring_hover["rings"] == item_hover["rings"], (
                f"{label} {period}: ring hover and legend hover do not share one highlight"
            )
            assert ring_hover["items"] == item_hover["items"], (
                f"{label} {period}: bidirectional hover styles diverged"
            )
            focus = next(item for item in combo["focus"] if item["period"] == period)["snapshot"]
            focus_items = {item["period"]: item for item in focus["items"]}
            focus_rings = {ring["period"]: ring for ring in focus["rings"]}
            focused = focus_items[period]
            assert focused["focused"] is True and focused["focusVisible"] is True, (
                f"{label} {period}: legend item not focus-visible"
            )
            assert (
                focused["outlineStyle"] == "solid"
                and focused["outlineWidth"] == "2px"
                and _parse_color(focused["outlineColor"]) is not None
                and _parse_color(focused["outlineColor"])[3] > 0.5
            ), f"{label} {period}: focus outline missing {focused}"
            assert focus_rings[period]["opacity"] == "1", (
                f"{label} {period}: keyboard focus does not highlight its ring opacity"
            )
            assert focus_items[period]["valueColor"] == next(
                item["valueColor"] for item in ring_hover["items"] if item["period"] == period
            )
            assert focus_rings[period]["arcStroke"] == next(
                ring["arcStroke"] for ring in ring_hover["rings"] if ring["period"] == period
            )

    # 3.1.2 local runtime clock: only clock DOM text changes; no full render/WS, scroll stable.
    clock = metrics.get("clock") or {}
    assert "error" not in clock, clock
    c_initial = clock["initial"]
    c_1350 = clock["after_1350"]
    c_2450 = clock["after_2450"]
    c_hidden = clock["hidden"]
    c_hidden_wait = clock["hidden_wait"]
    c_visible = clock["visible"]
    c_visible_wait = clock["visible_wait"]
    c_disconnected = clock["disconnected"]
    c_disconnected_wait = clock["disconnected_wait"]
    c_reconnected = clock["reconnected"]
    c_reconnected_wait = clock["reconnected_wait"]

    def neighbor_core(snapshot: dict) -> dict:
        neighbor = snapshot.get("neighbor") or {}
        return {
            key: neighbor.get(key)
            for key in ("fullReplace", "domPatch", "clockUpdates", "timerActive")
        }

    assert c_initial["clockText"] == "05:36:00"
    assert c_initial["expectedNow"] == "05:36:00"
    assert c_initial["timerActive"] is True and c_initial["activeTimers"] == 1
    assert c_initial["fullReplace"] == 1
    assert c_initial["domPatch"] >= 1
    assert c_initial["wsCalls"] == 0
    assert c_initial["scrollY"] > 0
    assert c_initial["scrollY"] == c_initial["startedScrollY"]
    assert c_initial["bodyScrollHeight"] == 2600
    assert c_initial["neighbor"]["timerActive"] is False
    assert neighbor_core(c_initial) == c_initial["neighborBase"]
    for name, snap in (
        ("initial", c_initial),
        ("after_1350", c_1350),
        ("after_2450", c_2450),
        ("hidden", c_hidden),
        ("hidden_wait", c_hidden_wait),
        ("visible", c_visible),
        ("visible_wait", c_visible_wait),
        ("disconnected", c_disconnected),
        ("disconnected_wait", c_disconnected_wait),
        ("reconnected", c_reconnected),
        ("reconnected_wait", c_reconnected_wait),
    ):
        assert snap["sameCard"] is True, f"{name}: ha-card node replaced"
        assert snap["sameTile"] is True, f"{name}: runtime tile node replaced"
        assert snap["sameClock"] is True, f"{name}: clock node replaced"
        assert snap["sameDigits"] is True, f"{name}: clock digit nodes replaced"
        assert snap["sameHistory"] is True, f"{name}: history node replaced"
        assert snap["sameAverage"] is True, f"{name}: average tile node replaced"
        if name not in ("reconnected", "reconnected_wait"):
            assert snap["sameViewModel"] is True, f"{name}: clock tick rebuilt the view model"
            assert snap["sameAverageDialog"] is True, (
                f"{name}: rolling-average data recomputed on clock tick"
            )
        assert snap["scrollY"] == c_initial["scrollY"], f"{name}: scroll changed {snap['scrollY']}"
        if name != "disconnected" and name != "disconnected_wait":
            assert neighbor_core(snap) == c_initial["neighborBase"], (
                f"{name}: neighbour card touched"
            )
    assert c_1350["clockText"] != c_initial["clockText"]
    assert c_1350["clockText"] == c_1350["expectedNow"]
    assert c_1350["clockAria"] == c_1350["clockText"]
    assert c_1350["tileAria"].endswith(c_1350["clockText"])
    assert c_1350["ticks"] >= 1 and c_1350["clockUpdates"] >= 1
    assert c_1350["timerActive"] is True and c_1350["activeTimers"] == 1
    assert c_1350["timerId"] == c_initial["timerId"]
    assert c_1350["createdTimers"] == c_initial["createdTimers"]
    assert c_1350["clearedTimers"] == c_initial["clearedTimers"]
    assert c_1350["wsCalls"] == 0
    assert c_1350["fullReplace"] == c_initial["fullReplace"]
    assert c_1350["domPatch"] == c_initial["domPatch"]
    assert neighbor_core(c_1350) == c_initial["neighborBase"]
    assert c_2450["clockText"] != c_1350["clockText"]
    assert c_2450["ticks"] > c_1350["ticks"]
    assert c_2450["clockUpdates"] > c_1350["clockUpdates"]
    assert c_2450["wsCalls"] == 0
    assert c_2450["fullReplace"] == c_initial["fullReplace"]
    assert c_2450["domPatch"] == c_initial["domPatch"]
    assert c_2450["activeTimers"] == 1
    assert neighbor_core(c_2450) == c_initial["neighborBase"]
    assert c_hidden["timerActive"] is False and c_hidden["activeTimers"] == 0
    assert c_hidden["ticks"] == c_2450["ticks"]
    assert c_hidden["clockUpdates"] == c_2450["clockUpdates"]
    assert c_hidden_wait["timerActive"] is False and c_hidden_wait["activeTimers"] == 0
    assert c_hidden_wait["ticks"] == c_hidden["ticks"]
    assert c_hidden_wait["clockUpdates"] == c_hidden["clockUpdates"]
    assert c_hidden_wait["wsCalls"] == 0
    assert c_hidden_wait["fullReplace"] == c_initial["fullReplace"]
    assert c_visible["timerActive"] is True and c_visible["activeTimers"] == 1
    assert c_visible["clockText"] == c_visible["expectedNow"]
    assert c_visible["clockText"] != c_hidden["clockText"]
    assert c_visible["clockUpdates"] > c_hidden["clockUpdates"]
    assert c_visible["timerId"] != c_initial["timerId"]
    assert c_visible["createdTimers"] >= c_initial["createdTimers"] + 1
    assert c_visible["wsCalls"] == 0
    assert c_visible_wait["ticks"] > c_visible["ticks"]
    assert c_visible_wait["clockUpdates"] > c_visible["clockUpdates"]
    assert c_visible_wait["activeTimers"] == 1
    assert c_visible_wait["wsCalls"] == 0
    assert c_visible_wait["fullReplace"] == c_initial["fullReplace"]
    assert neighbor_core(c_visible_wait) == c_initial["neighborBase"]
    assert c_disconnected["timerActive"] is False
    assert c_disconnected["activeTimers"] == 0
    assert c_disconnected["timerId"] is None
    assert c_disconnected_wait["ticks"] == c_disconnected["ticks"]
    assert c_disconnected_wait["clockUpdates"] == c_disconnected["clockUpdates"]
    assert c_disconnected_wait["activeTimers"] == 0
    assert c_disconnected_wait["wsCalls"] == 0
    assert c_reconnected["timerActive"] is True
    assert c_reconnected["activeTimers"] == 1
    assert c_reconnected["wsCalls"] == 1
    assert c_reconnected["fullReplace"] == c_initial["fullReplace"]
    assert c_reconnected["domPatch"] == c_disconnected_wait["domPatch"] + 1
    assert neighbor_core(c_reconnected) == c_initial["neighborBase"]
    assert c_reconnected_wait["ticks"] > c_reconnected["ticks"]
    assert c_reconnected_wait["clockUpdates"] > c_reconnected["clockUpdates"]
    assert c_reconnected_wait["wsCalls"] == 1
    assert c_reconnected_wait["activeTimers"] == 1
    assert c_reconnected_wait["fullReplace"] == c_initial["fullReplace"]
    assert neighbor_core(c_reconnected_wait) == c_initial["neighborBase"]
    assert clock["cleanup"]["activeTimers"] == 0
    assert clock["cleanup"]["timerActive"] is False
    assert clock["cleanup"]["scrollY"] == 0

    reduced = metrics.get("reducedMotionRule", {})
    assert reduced.get("matches") is False
    assert reduced.get("hasReduceRule") is True
    assert reduced.get("hasEditorReduceRule") is True
    assert reduced.get("hasRuntimeReduceRule") is True
    assert reduced.get("hasRuntimeMotionRule") is True
    assert reduced.get("hasRingReduceRule") is True
    assert reduced.get("hasAvailabilityReduceRule") is True
    assert reduced.get("hasRingMotionRule") is True
    assert reduced.get("hasDialogReduceRule") is True
    assert reduced.get("hasDialogMotionRule") is True

    screenshots = metrics.get("screenshots") or {}
    if screenshots:
        assert set(screenshots) == set(
            {**_screenshot_specs_322(), **_screenshot_specs_330(), **_screenshot_specs_331()}
        )
        for filename, meta in screenshots.items():
            assert meta["bytes"] > 5000, f"screenshot too small {filename}"
    assert not failures, "\n".join(failures[:60])


def test_320_average_dialog_history_interactions(targeted_browser_metrics: dict) -> None:
    metrics = targeted_browser_metrics
    results = metrics.get("averageDialog")
    assert isinstance(results, list), results
    expected = {(profile, width, "runtime_ok") for profile in KEY_PROFILES for width in (390, 1440)}
    expected |= {
        ("halcyon-modern-dark", 390, "empty_history"),
        ("halcyon-modern-dark", 390, "active_outage"),
    }
    assert {(item["profile"], item["width"], item["scenario"]) for item in results} == expected
    for combo in results:
        label = f"average dialog {combo['profile']} {combo['width']}px {combo['scenario']}"
        assert "error" not in combo, combo.get("error")
        prepared = combo["prepared"]
        assert prepared["trigger"]["open"] is False, f"{label}: dialog opened before click"
        assert prepared["trigger"]["triggerTag"] == "button"
        assert "otwórz historię zmian" in prepared["trigger"]["triggerAriaLabel"]
        opened = combo["openByPointer"]
        assert opened["present"] is True and opened["open"] is True, (
            f"{label}: pointer click did not open dialog"
        )
        assert opened["role"] == "dialog" and opened["ariaModal"] == "true"
        assert opened["labelledby"] == opened["titleId"] == "po-average-dialog-title"
        assert opened["describedby"] == opened["descriptionId"] == "po-average-dialog-description"
        assert opened["title"] == "Średnio"
        assert "maksymalnie 5" in opened["description"]
        assert opened["currentLabel"] == "Bieżąca średnia krocząca"
        assert (
            opened["closePresent"] is True
            and opened["closeAriaLabel"] == "Zamknij historię średniej"
        )
        assert opened["activeInsideDialog"] is True and opened["closeFocused"] is True, (
            f"{label}: focus not moved into dialog"
        )
        assert opened["dialogBackground"] not in ("", "rgba(0, 0, 0, 0)", "transparent")
        assert opened["dialogColor"] not in ("", "rgba(0, 0, 0, 0)", "transparent")
        assert opened["dialogBorderColor"] not in ("", "rgba(0, 0, 0, 0)", "transparent")
        assert opened["dialogRadius"] not in ("", "0px") and opened["dialogShadow"] != "none"
        assert opened["bodyOverflowY"] == "auto"
        assert opened["overflow"] == [], (
            f"{label}: dialog horizontal overflow {opened['overflow'][:3]}"
        )
        assert opened["surfaceScrollWidth"] <= opened["surfaceClientWidth"] + 1.5
        assert opened["bodyScrollWidth"] <= opened["bodyClientWidth"] + 1.5
        rect = opened["dialogRect"]
        viewport = opened["viewport"]
        assert rect is not None and rect["left"] >= -1.0 and rect["top"] >= -1.0, (
            f"{label}: dialog outside viewport {rect}/{viewport}"
        )
        assert (
            rect["right"] <= viewport["width"] + 1.0 and rect["bottom"] <= viewport["height"] + 1.0
        ), f"{label}: dialog overflows viewport {rect}/{viewport}"
        assert opened["surfaceRect"] is not None
        assert abs(opened["surfaceRect"]["left"] - rect["left"]) <= 1.5
        assert abs(opened["surfaceRect"]["right"] - rect["right"]) <= 1.5
        after_tab = combo["afterTab"]
        assert after_tab["open"] is True and after_tab["activeInsideDialog"] is True, (
            f"{label}: Tab escaped native dialog"
        )
        closed = combo["closedByButton"]
        assert closed["open"] is False and closed["present"] is True
        assert closed["triggerFocused"] is True, (
            f"{label}: closing with button did not restore focus"
        )
        keyboard_open = combo["openByKeyboard"]
        assert keyboard_open["open"] is True and keyboard_open["title"] == "Średnio", (
            f"{label}: Enter on average tile did not open dialog"
        )
        assert keyboard_open["activeInsideDialog"] is True
        escaped = combo["closedByEscape"]
        assert escaped["open"] is False and escaped["triggerFocused"] is True, (
            f"{label}: Escape did not close dialog and restore trigger focus"
        )
        if combo["scenario"] == "runtime_ok":
            assert opened["currentValue"] == "00:19:53"
            assert opened["countText"] == "Liczba uwzględnionych zakończonych awarii: 6"
            assert opened["windowText"] == "okno: maks. 5"
            assert opened["sectionTitle"] == "Historia zmian"
            assert opened["chartPresent"] is True and opened["chartRole"] == "img"
            assert (
                "6 zakończonych awarii" in opened["chartAriaLabel"]
                and "00:19:53" in opened["chartAriaLabel"]
            )
            assert opened["svgViewBox"] == "0 0 100 40" and opened["preserveAspectRatio"] == "none"
            assert opened["gridPresent"] is True
            assert opened["linePath"].startswith("M0.00 ") and opened["linePath"].count(" L") == 5
            assert opened["areaPath"] == opened["linePath"] + " L100 40 L0 40 Z"
            assert opened["dotsPath"].count("h0.01") == 6
            assert opened["lineWidth"] == "2px"
            assert _parse_color(opened["lineStroke"]) is not None
            assert _parse_color(opened["areaFill"])[3] < 0.3
            assert len(opened["xLabels"]) == 3 and all(opened["xLabels"])
            assert len(opened["yLabels"]) == 3 and all(opened["yLabels"])
            assert len(opened["points"]) == 6
            assert [point["index"] for point in opened["points"]] == ["1", "2", "3", "4", "5", "6"]
            assert opened["points"][-1]["value"] == "00:19:53"
            assert opened["points"][0]["value"] == "00:02:35"
            assert "5 z 5" in opened["points"][-1]["sample"]
            assert opened["emptyPresent"] is False
        elif combo["scenario"] == "empty_history":
            assert opened["currentValue"] == "—"
            assert opened["countText"] == "Liczba uwzględnionych zakończonych awarii: 0"
            assert opened["chartPresent"] is False and opened["emptyPresent"] is True
            assert opened["points"] == [] and opened["linePath"] == "" and opened["areaPath"] == ""
            assert "Brak zakończonych awarii w dostępnej historii." in opened["noteText"]
        elif combo["scenario"] == "active_outage":
            assert opened["countText"] == "Liczba uwzględnionych zakończonych awarii: 6"
            assert opened["currentValue"] == "00:19:53"
            assert len(opened["points"]) == 6


def test_321_runtime_toggle_keyboard_animation_and_aria(targeted_browser_metrics: dict) -> None:
    results = targeted_browser_metrics.get("runtimeKeyboard")
    assert isinstance(results, dict) and set(results) == set(KEY_PROFILES), results
    for profile in KEY_PROFILES:
        combo = results[profile]
        label = f"runtime keyboard {profile} 390px"
        assert "error" not in combo, f"{label}: {combo.get('error')}"
        before = combo["before"]
        assert before["toggle"]["expanded"] == "true", f"{label}: initially collapsed"
        assert before["toggle"]["focused"] is True, f"{label}: toggle cannot take focus"
        assert before["toggle"]["focusVisible"] is True, f"{label}: no visible focus"
        assert before["toggle"]["label"] == "Ukryj dodatkowe parametry"
        assert before["detailsVisible"] is True
        assert abs(_transform_rotation_degrees(before["toggle"]["iconTransform"]) - 180.0) <= 1.0
        clock_main_before = before["mainRect"]
        clock_before = before["clock"]

        after_enter = combo["afterEnter"]
        assert after_enter["toggle"]["expanded"] == "false", f"{label}: Enter did not collapse"
        assert after_enter["toggle"]["label"] == "Pokaż dodatkowe parametry"
        assert after_enter["detailsHidden"] is True and after_enter["detailsVisible"] is False
        assert after_enter["toggle"]["focused"] is True, f"{label}: Enter lost focus"
        assert abs(_transform_rotation_degrees(after_enter["toggle"]["iconTransform"])) <= 1.0
        assert after_enter["clock"] == clock_before
        assert abs(after_enter["mainRect"]["height"] - clock_main_before["height"]) <= 1.5

        after_space = combo["afterSpace"]
        assert after_space["toggle"]["expanded"] == "true", f"{label}: Space did not expand"
        assert after_space["toggle"]["label"] == "Ukryj dodatkowe parametry"
        assert after_space["detailsVisible"] is True and after_space["detailsHidden"] is False
        assert after_space["toggle"]["focused"] is True, f"{label}: Space lost focus"
        assert (
            abs(_transform_rotation_degrees(after_space["toggle"]["iconTransform"]) - 180.0) <= 1.0
        )
        assert after_space["clock"] == clock_before

        after_click_collapse = combo["afterClickCollapse"]
        assert after_click_collapse["toggle"]["expanded"] == "false"
        assert after_click_collapse["detailsHidden"] is True
        assert (
            abs(_transform_rotation_degrees(after_click_collapse["toggle"]["iconTransform"])) <= 1.0
        )
        after_click_expand = combo["afterClickExpand"]
        assert after_click_expand["toggle"]["expanded"] == "true"
        assert after_click_expand["detailsVisible"] is True
        assert (
            abs(_transform_rotation_degrees(after_click_expand["toggle"]["iconTransform"]) - 180.0)
            <= 1.0
        )
        assert "transform" in before["toggle"]["iconTransitionProperty"]


def _storage_entries(snapshot: dict, suffix: str) -> list[tuple[str, str]]:
    return [
        (key, value)
        for key, value in (snapshot.get("values") or {}).items()
        if key.endswith(suffix)
    ]


def test_322_runtime_disclosure_persists_per_instance_across_refresh(
    targeted_browser_metrics: dict,
) -> None:
    results = targeted_browser_metrics.get("runtimePersistence")
    assert isinstance(results, dict) and "error" not in results, results
    for name in (
        "initial",
        "collapsed",
        "reloaded",
        "view_cycle",
        "expanded",
        "expanded_reload",
        "history_only_collapsed",
        "history_collapsed_reload",
        "two_instances",
        "blocked",
    ):
        assert isinstance(results.get(name), (dict, list)) or results.get(name) is not None, name
        assert "error" not in results[name], f"{name}: {results[name]}"

    initial = results["initial"]
    assert initial["runtimeExpanded"] is True
    assert initial["historyExpanded"] is True
    assert initial["runtime"]["toggle"]["expanded"] == "true"
    assert initial["runtime"]["detailsVisible"] is True
    assert initial["runtime"]["toggle"]["label"] == "Ukryj dodatkowe parametry"
    assert _storage_entries(initial, ".runtime") == []
    assert _storage_entries(initial, ".history") == []

    collapsed = results["collapsed"]
    assert collapsed["cardId"] == initial["cardId"]
    assert collapsed["runtimeExpanded"] is False
    assert collapsed["historyExpanded"] is True
    assert collapsed["disclosure"]["expanded"] == "true"
    assert collapsed["runtime"]["toggle"]["expanded"] == "false"
    assert collapsed["runtime"]["toggle"]["label"] == "Pokaż dodatkowe parametry"
    assert collapsed["runtime"]["detailsHidden"] is True
    assert collapsed["runtime"]["detailsVisible"] is False
    assert abs(_transform_rotation_degrees(collapsed["runtime"]["toggle"]["iconTransform"])) <= 1.0
    assert collapsed["runtime"]["clock"] == initial["runtime"]["clock"]
    assert (
        abs(collapsed["runtime"]["mainRect"]["height"] - initial["runtime"]["mainRect"]["height"])
        <= 1.5
    )
    assert (
        collapsed["runtime"]["tileRect"]["height"] < initial["runtime"]["tileRect"]["height"] - 30
    )
    runtime_entries = _storage_entries(collapsed, ".runtime")
    assert len(runtime_entries) == 1, runtime_entries
    runtime_key, runtime_raw = runtime_entries[0]
    assert runtime_key.startswith("power-outages-card.ui.v1.")
    assert runtime_key.endswith(f"{collapsed['cardId']}.runtime")
    assert json.loads(runtime_raw) == {"runtimeExpanded": False}
    assert _storage_entries(collapsed, ".history") == []

    reloaded = results["reloaded"]
    assert reloaded["cardId"] == initial["cardId"]
    assert reloaded["runtimeExpanded"] is False
    assert reloaded["historyExpanded"] is True
    assert reloaded["disclosure"]["expanded"] == "true"
    assert reloaded["runtime"]["toggle"]["expanded"] == "false"
    assert reloaded["runtime"]["toggle"]["label"] == "Pokaż dodatkowe parametry"
    assert reloaded["runtime"]["detailsHidden"] is True
    assert reloaded["runtime"]["detailsVisible"] is False
    assert abs(_transform_rotation_degrees(reloaded["runtime"]["toggle"]["iconTransform"])) <= 1.0
    assert _storage_entries(reloaded, ".runtime") == runtime_entries
    assert _storage_entries(reloaded, ".history") == []

    view_cycle = results["view_cycle"]
    assert view_cycle["before"]["runtimeExpanded"] is False
    assert view_cycle["after"]["runtimeExpanded"] is False
    assert view_cycle["before"]["runtime"]["toggle"]["expanded"] == "false"
    assert view_cycle["after"]["runtime"]["toggle"]["expanded"] == "false"
    assert view_cycle["after"]["runtime"]["detailsHidden"] is True
    assert view_cycle["before"]["id"] == view_cycle["after"]["id"] == initial["cardId"]
    assert view_cycle["after"]["historyExpanded"] is True
    assert view_cycle["after"]["disclosure"]["expanded"] == "true"

    expanded = results["expanded"]
    assert expanded["runtimeExpanded"] is True
    assert expanded["historyExpanded"] is True
    assert expanded["disclosure"]["expanded"] == "true"
    assert expanded["runtime"]["toggle"]["expanded"] == "true"
    assert expanded["runtime"]["toggle"]["label"] == "Ukryj dodatkowe parametry"
    assert expanded["runtime"]["detailsVisible"] is True
    assert (
        abs(_transform_rotation_degrees(expanded["runtime"]["toggle"]["iconTransform"]) - 180.0)
        <= 1.0
    )
    expanded_entries = _storage_entries(expanded, ".runtime")
    assert len(expanded_entries) == 1
    assert expanded_entries[0][0] == runtime_key
    assert json.loads(expanded_entries[0][1]) == {"runtimeExpanded": True}
    assert _storage_entries(expanded, ".history") == []

    expanded_reload = results["expanded_reload"]
    assert expanded_reload["cardId"] == initial["cardId"]
    assert expanded_reload["runtimeExpanded"] is True
    assert expanded_reload["historyExpanded"] is True
    assert expanded_reload["runtime"]["toggle"]["expanded"] == "true"
    assert expanded_reload["runtime"]["detailsVisible"] is True
    assert (
        abs(
            _transform_rotation_degrees(expanded_reload["runtime"]["toggle"]["iconTransform"])
            - 180.0
        )
        <= 1.0
    )
    assert _storage_entries(expanded_reload, ".runtime") == expanded_entries
    assert _storage_entries(expanded_reload, ".history") == []

    history_only = results["history_only_collapsed"]
    assert history_only["historyExpanded"] is False
    assert history_only["runtimeExpanded"] is True
    assert history_only["disclosure"]["expanded"] == "false"
    assert history_only["runtime"]["toggle"]["expanded"] == "true"
    assert history_only["runtime"]["detailsVisible"] is True
    runtime_entries_history = _storage_entries(history_only, ".runtime")
    history_entries = _storage_entries(history_only, ".history")
    assert runtime_entries_history == expanded_entries
    assert len(history_entries) == 1
    assert history_entries[0][0].endswith(f"{initial['cardId']}.history")
    assert json.loads(history_entries[0][1]) == {"historyExpanded": False}

    history_reload = results["history_collapsed_reload"]
    assert history_reload["cardId"] == initial["cardId"]
    assert history_reload["historyExpanded"] is False
    assert history_reload["runtimeExpanded"] is True
    assert history_reload["disclosure"]["expanded"] == "false"
    assert history_reload["runtime"]["toggle"]["expanded"] == "true"
    assert history_reload["runtime"]["detailsVisible"] is True
    assert _storage_entries(history_reload, ".runtime") == expanded_entries
    assert _storage_entries(history_reload, ".history") == history_entries

    two = results["two_instances"]
    assert two["firstId"] == initial["cardId"]
    assert two["secondId"] and two["secondId"] != two["firstId"]
    assert two["firstRuntimeBefore"] is True and two["secondRuntimeBefore"] is True
    assert two["secondRuntimeAfterHistoryToggle"] is True
    assert two["firstRuntimeAfterSecondToggle"] is True
    assert two["secondRuntimeAfterToggle"] is False
    assert two["secondExpanded"] is True
    assert two["secondCollapsed"] is False
    assert two["firstStill"] is False

    blocked = results["blocked"]
    assert blocked["before"]["toggle"]["expanded"] == "true"
    assert blocked["before"]["detailsVisible"] is True
    assert blocked["before"]["toggle"]["label"] == "Ukryj dodatkowe parametry"
    assert blocked["collapsed"]["toggle"]["expanded"] == "false"
    assert blocked["collapsed"]["toggle"]["label"] == "Pokaż dodatkowe parametry"
    assert blocked["collapsed"]["detailsHidden"] is True
    assert abs(_transform_rotation_degrees(blocked["collapsed"]["toggle"]["iconTransform"])) <= 1.0
    assert blocked["collapsed"]["clock"] == blocked["before"]["clock"]
    assert (
        abs(blocked["collapsed"]["mainRect"]["height"] - blocked["before"]["mainRect"]["height"])
        <= 1.5
    )
    assert blocked["expanded"]["toggle"]["expanded"] == "true"
    assert blocked["expanded"]["toggle"]["label"] == "Ukryj dodatkowe parametry"
    assert blocked["expanded"]["detailsVisible"] is True
    assert (
        abs(_transform_rotation_degrees(blocked["expanded"]["toggle"]["iconTransform"]) - 180.0)
        <= 1.0
    )


def _assert_layout_editor_rows(
    rows: list[dict],
    label: str,
    expected_order: list[str],
    hidden_ids: list[str],
) -> None:
    assert [row["id"] for row in rows] == expected_order, f"{label}: editor row order"
    assert len(expected_order) == 6 and set(expected_order) == {
        "power_source",
        "outage_status",
        "battery_runtime",
        "history",
        "availability",
        "statistics",
    }, f"{label}: six tiles without duplicates or loss"
    for index, row in enumerate(rows):
        hidden = row["id"] in hidden_ids
        assert row["visibleState"] == ("hidden" if hidden else "visible"), label
        assert row["hiddenClass"] is hidden, label
        expected_text = "Pokaż" if hidden else "Ukryj"
        assert row["visibilityText"] == expected_text, label
        assert row["visibilityAria"] == f"{expected_text}: {row['name']}", label
        assert row["visibilityDataVisible"] == ("false" if hidden else "true"), label
        assert row["visibilityDisabled"] is False and row["visibilityType"] == "button", label
        assert row["role"] == "listitem", label
        assert row["handleTag"] == "span" and row["handleRole"] == "img", label
        assert row["handleDraggable"] == "true" and row["handleIcon"] == "mdi:drag", label
        assert row["handleAria"] == f"Przeciągnij, aby zmienić kolejność: {row['name']}", label
        assert row["handleTitle"] == row["handleAria"], label
        assert row["upIcon"] == "mdi:arrow-up" and row["downIcon"] == "mdi:arrow-down", label
        assert row["upAria"] == f"Przesuń w górę: {row['name']}", label
        assert row["downAria"] == f"Przesuń w dół: {row['name']}", label
        assert row["upDisabled"] is (index == 0), label
        assert row["downDisabled"] is (index == len(rows) - 1), label
        assert (row["upDisabledAttr"] == "true") is (index == 0), label
        assert (row["downDisabledAttr"] == "true") is (index == len(rows) - 1), label
        rects = [
            row[key] for key in ("handleRect", "nameRect", "visibilityRect", "upRect", "downRect")
        ]
        assert all(rect and rect["width"] > 0 and rect["height"] > 0 for rect in rects), label
        assert all(
            row["rect"]["left"] - 0.5 <= rect["left"]
            and rect["right"] <= row["rect"]["right"] + 0.5
            and row["rect"]["top"] - 0.5 <= rect["top"]
            and rect["bottom"] <= row["rect"]["bottom"] + 0.5
            for rect in rects
        ), f"{label}: control outside row"
        assert all(
            rects[i]["right"] <= rects[i + 1]["left"] + 1.0 for i in range(len(rects) - 1)
        ), f"{label}: controls overlap or change order"


def _assert_layout_preview_state(
    state: dict,
    label: str,
    expected_order: list[str],
    hidden_ids: list[str],
    expected_preview_updates: int,
) -> None:
    _assert_layout_editor_rows(state["rows"], label, expected_order, hidden_ids)
    config = state["config"]
    assert config["layout"]["order"] == expected_order, f"{label}: config order"
    assert config["layout"]["hidden"] == hidden_ids, f"{label}: config hidden"
    assert config["show_history"] is ("history" not in hidden_ids), f"{label}: show_history sync"
    preview = state["preview"]
    assert preview["config"]["layout"] == config["layout"], f"{label}: preview config order"
    assert preview["config"]["show_history"] == config["show_history"], f"{label}: preview flag"
    visible = [item for item in expected_order if item not in hidden_ids]
    expected_order_attr = " ".join(visible)
    assert preview["orderAttr"] == expected_order_attr, f"{label}: preview data-layout-order"
    role_map = {
        "power_source": "power-source",
        "outage_status": "outage-status",
        "battery_runtime": "battery-runtime",
        "history": "history",
        "availability": "availability",
        "statistics": "statistics",
    }
    assert preview["roles"] == [role_map[item] for item in visible], f"{label}: preview DOM order"
    assert preview["count"] == len(visible), f"{label}: preview visible count"
    assert preview["hasRuntime"] is ("battery_runtime" not in hidden_ids), (
        f"{label}: runtime visible"
    )
    assert preview["hasHistory"] is ("history" not in hidden_ids), f"{label}: history visible"
    assert preview["hasAvailability"] is ("availability" not in hidden_ids), (
        f"{label}: availability visible"
    )
    assert preview["hasStatistics"] is ("statistics" not in hidden_ids), (
        f"{label}: statistics visible"
    )
    assert state["previewUpdates"] == expected_preview_updates, f"{label}: preview update count"


def test_331_layout_editor_controls_preview_drag_drop_and_compatibility(
    targeted_browser_metrics: dict,
) -> None:
    results = targeted_browser_metrics.get("layoutEditor")
    assert isinstance(results, dict), results
    matrix = results.get("matrix") or []
    expected_combos = {
        (profile, width) for profile in KEY_PROFILES for width in (360, 390, 640, 1440)
    }
    assert {(item["profile"], item["width"]) for item in matrix} == expected_combos
    assert len(matrix) == len(expected_combos)
    default_order = [
        "power_source",
        "outage_status",
        "battery_runtime",
        "history",
        "availability",
        "statistics",
    ]
    for item in matrix:
        label = f"layout editor {item['profile']} {item['width']}px"
        assert not item["overflow"], f"{label}: overflow {item['overflow'][:3]}"
        assert not item["clipped"], f"{label}: clipped {item['clipped'][:3]}"
        assert item["documentOverflow"] is False, f"{label}: document overflow"
        assert item["editorWidth"] <= 760.5, f"{label}: editor max width"
        _assert_layout_editor_rows(item["snapshot"]["layoutRows"], label, default_order, [])
        for focus_name in ("visibilityFocus", "moveFocus"):
            focus = item[focus_name]
            assert "error" not in focus, f"{label}: {focus_name} {focus}"
            assert focus["focused"] is True and focus["focusVisible"] is True, (
                f"{label}: {focus_name}"
            )
            assert focus["outlineStyle"] == "solid" and focus["outlineWidth"] == "2px", (
                f"{label}: {focus_name}"
            )
            assert focus["outlineOffset"] == "2px", f"{label}: {focus_name}"
            assert focus["outlineColor"] not in ("", "rgba(0, 0, 0, 0)", "transparent"), (
                f"{label}: {focus_name}"
            )
        styles = item["styles"]
        columns = styles["rowGrid"].split()
        assert len(columns) == 5, f"{label}: row grid columns {styles['rowGrid']!r}"
        assert columns[0] == columns[3] == columns[4] == "36px", (
            f"{label}: fixed control columns {columns}"
        )
        assert styles["handleCursor"] == "grab", (
            f"{label}: handle cursor {styles['handleCursor']!r}"
        )
        assert styles["handleUserSelect"] == "none", (
            f"{label}: handle selection {styles['handleUserSelect']!r}"
        )
        assert styles["handleWidth"] == styles["handleHeight"] == "36px", f"{label}: handle size"
        assert styles["moveWidth"] == styles["moveHeight"] == "36px", f"{label}: move button size"
        assert styles["visibilityMinHeight"] == "36px", f"{label}: visibility target height"
        assert styles["disabledOpacity"] == "0.5" and styles["disabledCursor"] == "not-allowed", (
            f"{label}: disabled style"
        )
        assert styles["moveColor"] and styles["disabledColor"], f"{label}: tokenised button colors"
        assert styles["moveBackground"] not in ("", "rgba(0, 0, 0, 0)", "transparent"), (
            f"{label}: button surface"
        )
        assert styles["visibilityBackground"] not in ("", "rgba(0, 0, 0, 0)", "transparent"), (
            f"{label}: visibility surface"
        )

    workflow = results.get("workflow") or {}
    assert workflow, "layout workflow missing"
    _assert_layout_preview_state(workflow["initial"], "initial", default_order, [], 0)
    _assert_layout_preview_state(
        workflow["hiddenAvailability"], "hide availability", default_order, ["availability"], 1
    )
    _assert_layout_preview_state(
        workflow["shownAvailability"], "show availability", default_order, [], 2
    )
    moved_order = [
        "power_source",
        "outage_status",
        "battery_runtime",
        "history",
        "statistics",
        "availability",
    ]
    _assert_layout_preview_state(workflow["movedUp"], "move statistics up", moved_order, [], 3)
    _assert_layout_preview_state(
        workflow["movedDown"], "move statistics down", default_order, [], 4
    )
    _assert_layout_preview_state(workflow["boundaryUp"], "disabled move up", default_order, [], 4)
    _assert_layout_preview_state(
        workflow["boundaryDown"], "disabled move down", default_order, [], 4
    )
    _assert_layout_preview_state(
        workflow["hiddenHistory"], "hide history", default_order, ["history"], 5
    )
    assert workflow["hiddenHistory"]["preview"]["hasHistory"] is False
    assert workflow["hiddenHistory"]["rows"][3]["visibilityText"] == "Pokaż"
    _assert_layout_preview_state(workflow["shownHistory"], "show history", default_order, [], 6)
    _assert_layout_preview_state(
        workflow["hiddenRuntime"], "hide runtime", default_order, ["battery_runtime"], 7
    )
    assert workflow["hiddenRuntime"]["preview"]["hasRuntime"] is False

    hidden_start_order = [
        "battery_runtime",
        "power_source",
        "outage_status",
        "history",
        "availability",
        "statistics",
    ]
    drag_hidden = workflow["dragHiddenToStart"]
    assert drag_hidden["dragging"]["editorDraggingId"] == "battery_runtime"
    assert drag_hidden["dragging"]["dataTransferId"] == "battery_runtime"
    assert "po-layout-editor-row--dragging" in drag_hidden["dragging"]["rowClass"]
    assert float(drag_hidden["dragging"]["opacity"]) == 0.6
    assert drag_hidden["over"]["prevented"] is True
    assert drag_hidden["over"]["dropPosition"] == "before"
    assert "po-layout-editor-row--drop-before" in drag_hidden["over"]["className"]
    assert drag_hidden["over"]["boxShadow"] not in ("", "none")
    assert drag_hidden["over"]["dropTarget"] == {"id": "power_source", "position": "before"}
    assert drag_hidden["after"]["dropPrevented"] is True
    assert drag_hidden["after"]["draggingId"] == ""
    assert drag_hidden["after"]["dropTarget"] is None
    assert drag_hidden["after"]["draggingRows"] == 0
    assert drag_hidden["after"]["dropRows"] == 0
    assert drag_hidden["after"]["dropPositionAttrs"] == 0
    _assert_layout_preview_state(
        drag_hidden["state"],
        "drag hidden tile to start",
        hidden_start_order,
        ["battery_runtime"],
        8,
    )

    drag_end_order = [
        "battery_runtime",
        "power_source",
        "history",
        "availability",
        "statistics",
        "outage_status",
    ]
    drag_end = workflow["dragToEnd"]
    assert drag_end["over"]["dropPosition"] == "after"
    assert "po-layout-editor-row--drop-after" in drag_end["over"]["className"]
    assert drag_end["over"]["dropTarget"] == {"id": "statistics", "position": "after"}
    _assert_layout_preview_state(
        drag_end["state"], "drag visible tile to end", drag_end_order, ["battery_runtime"], 9
    )

    drag_between_order = [
        "battery_runtime",
        "power_source",
        "availability",
        "history",
        "statistics",
        "outage_status",
    ]
    drag_between = workflow["dragBetween"]
    assert drag_between["over"]["dropPosition"] == "before"
    assert drag_between["over"]["dropTarget"] == {"id": "history", "position": "before"}
    _assert_layout_preview_state(
        drag_between["state"],
        "drag visible tile between",
        drag_between_order,
        ["battery_runtime"],
        10,
    )

    shown_after_drag = workflow["shownRuntimeAfterDrag"]
    _assert_layout_preview_state(shown_after_drag, "show dragged tile", drag_between_order, [], 11)
    assert workflow["savedConfig"]["layout"] == shown_after_drag["config"]["layout"]
    reopened = workflow["reopened"]
    assert reopened["config"]["layout"] == shown_after_drag["config"]["layout"]
    _assert_layout_editor_rows(reopened["layoutRows"], "reopened editor", drag_between_order, [])
    real = workflow["real"]
    assert real["config"]["layout"] == shown_after_drag["config"]["layout"]
    assert real["orderAttr"] == shown_after_drag["preview"]["orderAttr"]
    assert real["roles"] == shown_after_drag["preview"]["roles"]
    assert real["count"] == 6
    assert (
        real["hasRuntime"]
        and real["hasHistory"]
        and real["hasAvailability"]
        and real["hasStatistics"]
    )


def test_332_layout_editor_keyboard_activation_focus_and_boundaries(
    targeted_browser_metrics: dict,
) -> None:
    result = targeted_browser_metrics.get("layoutKeyboard") or {}
    assert "error" not in result, result
    default_order = [
        "power_source",
        "outage_status",
        "battery_runtime",
        "history",
        "availability",
        "statistics",
    ]

    def assert_active(state: dict, focus_key: str, aria: str, text: str, label: str) -> None:
        active = state.get("active") or {}
        assert active.get("focusKey") == focus_key, f"{label}: active focus {active}"
        assert active.get("ariaLabel") == aria, f"{label}: active aria {active}"
        assert active.get("text") == text, f"{label}: active text {active}"
        assert active.get("tag") == "button" and active.get("disabled") is False, (
            f"{label}: active button"
        )
        assert active.get("focusVisible") is True, f"{label}: focus-visible {active}"
        assert active.get("outlineStyle") == "solid" and active.get("outlineWidth") == "2px", (
            f"{label}: outline"
        )
        assert active.get("outlineOffset") == "2px", f"{label}: outline offset"
        assert active.get("outlineColor") not in ("", "rgba(0, 0, 0, 0)", "transparent"), (
            f"{label}: outline color"
        )

    prepared = result["prepared"]
    assert prepared["config"]["layout"]["order"] == default_order
    assert prepared["config"]["layout"]["hidden"] == []
    assert prepared["disabledFirstUp"] is True and prepared["disabledLastDown"] is True
    assert_active(
        prepared,
        "layout-visible-availability",
        "Ukryj: Dostępność zasilania",
        "Ukryj",
        "prepared visibility focus",
    )

    hidden = result["visibilityHiddenByEnter"]
    assert hidden["config"]["layout"]["hidden"] == ["availability"], "Enter hides availability"
    assert hidden["config"]["layout"]["order"] == default_order, "hide keeps order"
    assert hidden["rows"][4]["visibilityText"] == "Pokaż"
    assert hidden["rows"][4]["visibilityAria"] == "Pokaż: Dostępność zasilania"
    assert hidden["rows"][4]["hiddenClass"] is True
    assert_active(
        hidden,
        "layout-visible-availability",
        "Pokaż: Dostępność zasilania",
        "Pokaż",
        "hidden visibility focus",
    )

    shown = result["visibilityShownBySpace"]
    assert shown["config"]["layout"]["hidden"] == [], "Space shows availability again"
    assert shown["config"]["layout"]["order"] == default_order
    assert shown["rows"][4]["visibilityText"] == "Ukryj"
    assert_active(
        shown,
        "layout-visible-availability",
        "Ukryj: Dostępność zasilania",
        "Ukryj",
        "shown visibility focus",
    )

    focused_move = result["focusedMoveDown"]
    assert_active(
        focused_move,
        "layout-move-down-power_source",
        "Przesuń w dół: Źródło zasilania",
        "",
        "focused move down",
    )
    moved_once = result["movedDownByEnter"]
    assert moved_once["config"]["layout"]["order"] == [
        "outage_status",
        "power_source",
        "battery_runtime",
        "history",
        "availability",
        "statistics",
    ], "Enter moves exactly one position down"
    assert moved_once["config"]["layout"]["hidden"] == []
    assert moved_once["disabledFirstUp"] is True and moved_once["disabledLastDown"] is True
    assert_active(
        moved_once,
        "layout-move-down-power_source",
        "Przesuń w dół: Źródło zasilania",
        "",
        "moved once focus",
    )
    moved_twice = result["movedDownBySpace"]
    assert moved_twice["config"]["layout"]["order"] == [
        "outage_status",
        "battery_runtime",
        "power_source",
        "history",
        "availability",
        "statistics",
    ], "Space moves exactly one more position down"
    assert moved_twice["config"]["layout"]["hidden"] == []
    assert len(set(moved_twice["config"]["layout"]["order"])) == 6
    assert_active(
        moved_twice,
        "layout-move-down-power_source",
        "Przesuń w dół: Źródło zasilania",
        "",
        "moved twice focus",
    )

    focused_availability = result["focusedAvailabilityDown"]
    assert_active(
        focused_availability,
        "layout-move-down-availability",
        "Przesuń w dół: Dostępność zasilania",
        "",
        "focused availability move down",
    )
    moved_last = result["movedToLastByEnter"]
    assert moved_last["config"]["layout"]["order"] == [
        "outage_status",
        "battery_runtime",
        "power_source",
        "history",
        "statistics",
        "availability",
    ], "Enter moves availability to the last position"
    assert moved_last["disabledLastDown"] is True
    assert moved_last["rows"][5]["downDisabled"] is True
    assert moved_last["rows"][5]["downDisabledAttr"] == "true"
    assert moved_last["rows"][5]["upDisabled"] is False
    assert moved_last["config"]["layout"]["hidden"] == []
    assert_active(
        moved_last,
        "layout-move-up-availability",
        "Przesuń w górę: Dostępność zasilania",
        "",
        "boundary focus falls back to enabled move up",
    )
    moved_back = result["movedBackBySpace"]
    assert moved_back["config"]["layout"]["order"] == [
        "outage_status",
        "battery_runtime",
        "power_source",
        "history",
        "availability",
        "statistics",
    ], "Space moves availability back up one position"
    assert moved_back["rows"][4]["downDisabled"] is False
    assert moved_back["rows"][5]["downDisabled"] is True
    assert moved_back["config"]["layout"]["hidden"] == []
    assert_active(
        moved_back,
        "layout-move-up-availability",
        "Przesuń w górę: Dostępność zasilania",
        "",
        "moved back focus",
    )
