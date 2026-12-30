# ruff: noqa: E501
"""Headless-Firefox visual, responsive and token checks for the Power Outages card.

The real card module runs in an isolated loopback page against the complete set
of real Halcyon 1.15.2 theme profiles/modes captured in
``tests/fixtures/theme_profiles.json`` plus public Home Assistant default
light/dark regression tokens. All states are synthetic. Firefox is driven
through Marionette; no Home Assistant instance or external network is used.
"""

from __future__ import annotations

import http.server
import json
import os
import pathlib
import queue
import shutil
import socket
import socketserver
import subprocess
import tempfile
import threading
import time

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
WIDTHS = (820, 520, 380)
REQUIRED_SCENARIOS = {"healthy", "long_history", "empty_history", "unavailable", "active_outage"}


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
        # durations are all below one hour except the deliberately long row above
        hour, rem = divmod(duration, 3600)
        minute, second = divmod(rem, 60)
        end_day = day
        end_hour = 8 + (index % 9) + hour
        end = f"2025-{month:02d}-{end_day:02d}T{end_hour:02d}:{15 + minute:02d}:{second:02d}+01:00"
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
        "sensor.power_outages_time_total",
        "sensor.power_outages_time_month",
        "sensor.power_outages_time_year",
        "sensor.power_outages_time_today",
    ):
        states[entity] = _state("unknown")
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
    return {"states": states}


def _active_outage_scenario() -> dict:
    states = _base_states()
    ongoing_start = "2026-07-01T18:20:00+02:00"
    events = _synthetic_events()
    ongoing = _event("synthetic-active", ongoing_start, 754, "", status="ongoing")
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
        "on", started_at=ongoing_start, duration_seconds=754, duration_hms="12 min 34 sek."
    )
    states["sensor.power_outages_current_duration"] = _state("754", hms="12 min 34 sek.")
    states["sensor.power_outages_last_start"] = _state(ongoing_start)
    states["sensor.power_outages_last_end"] = _state("unknown")
    states["sensor.power_outages_last_duration"] = _state("754", status="ongoing")
    states["sensor.power_outages_count_today"] = _state("1")
    states["sensor.power_outages_count_month"] = _state("3")
    states["sensor.power_outages_count_year"] = _state("7")
    states["sensor.power_outages_count_total"] = _state("7")
    states["sensor.power_outages_time_today"] = _state("754")
    states["sensor.power_outages_time_total"] = _state("6873")
    states["sensor.power_outages_uptime_today"] = _state(
        "99.13",
        uptime_text="99,13%",
        outage_seconds=754,
        count=1,
        warnings=[],
    )
    states["sensor.power_outages_history"] = _state(
        "7",
        total_events=7,
        events=events,
        last_events=events,
        ongoing=True,
        last_start=ongoing_start,
        last_status="ongoing",
        last_status_code="ongoing",
        total_seconds=6873,
        avg_seconds=1020,
        finished_count=6,
        uptime={"available": True, "warnings": []},
    )
    return {"states": states}


def _scenarios() -> dict:
    return {
        "healthy": {"states": _base_states()},
        "long_history": _long_history_scenario(),
        "empty_history": _empty_history_scenario(),
        "unavailable": _unavailable_scenario(),
        "active_outage": _active_outage_scenario(),
    }


METRICS_JS = r"""
(function () {
  "use strict";
  const profiles = window.__PO_PROFILES__;
  const scenarios = window.__PO_SCENARIOS__;
  const baseConfig = window.__PO_BASE_CONFIG__;
  const widths = [820, 520, 380];
  const stage = document.getElementById("stage");
  const editorStage = document.getElementById("editor-stage");
  const card = document.getElementById("card");
  const applied = [];
  const errors = [];
  window.addEventListener("error", (e) => errors.push(String(e.message || e.error || "error")));
  window.addEventListener("unhandledrejection", (e) => errors.push(String(e.reason || "rejection")));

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
  function applyScenario(name) {
    const scenario = scenarios[name];
    const config = Object.assign({}, baseConfig, scenario.config || {});
    card.setConfig(config);
    card.hass = {
      states: JSON.parse(JSON.stringify(scenario.states)),
      language: "pl",
      locale: { language: "pl" },
      config: { time_zone: "Europe/Warsaw" },
    };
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
    return (el.textContent || "").replace(/\s+/g, " ").trim().slice(0, 48);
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
        if (overflow.length < 12) overflow.push({ cls: String(el.className || el.tagName), left: rect.left, right: rect.right, cardLeft: cardRect.left, cardRight: cardRect.right });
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
    const layout = root.querySelector(".po-layout");
    const tracks = layout ? getComputedStyle(layout).gridTemplateColumns.split(" ").filter(Boolean) : [];
    return {
      width: cardRect.width,
      height: cardRect.height,
      layoutColumns: tracks.length,
      overflow,
      clipped,
      rows: root.querySelectorAll(".po-history .po-row:not(.po-row--head)").length,
      empty: Boolean(root.querySelector(".po-table--empty")),
      liveTile: Boolean(root.querySelector(".po-tile--live")),
      notes: root.querySelectorAll(".po-notes li").length,
      sourcePill: root.querySelector('[data-role="source-pill"]')?.textContent.trim() || "",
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
      subtitle: styleOf(q(".po-subtitle"), ["color", "fontFamily", "fontSize"]),
      brand: styleOf(q(".po-brand"), ["color", "backgroundColor", "backgroundImage", "boxShadow", "borderTopLeftRadius"]),
      pill: styleOf(q('[data-role="source-pill"]'), ["color", "backgroundColor", "borderTopColor", "borderTopLeftRadius", "fontFamily", "fontWeight", "letterSpacing", "textTransform"]),
      tile: styleOf(q(".po-tile--source"), ["backgroundColor", "borderTopColor", "borderTopLeftRadius", "boxShadow"]),
      tileLabel: styleOf(q(".po-tile--source .po-tile-label"), textProps),
      tileValue: styleOf(q(".po-tile--source .po-tile-value"), textProps),
      statusTile: styleOf(q(".po-tile--status"), ["backgroundColor", "borderTopColor", "boxShadow"]),
      statusValue: styleOf(q(".po-tile--status .po-tile-value"), textProps),
      gridChip: styleOf(q('[data-role="grid-availability"] .po-chip-value'), ["color", "fontWeight"]),
      backupChip: styleOf(q('[data-role="backup-power"] .po-chip-value'), ["color", "fontWeight"]),
      stat: styleOf(q(".po-stat"), ["backgroundColor", "borderTopColor", "borderTopLeftRadius", "boxShadow"]),
      statNumber: styleOf(q(".po-stat--total .po-stat-value"), textProps),
      statDate: styleOf(q(".po-stat--last .po-stat-value"), textProps),
      periodPct: styleOf(q(".po-period-pct"), textProps),
      meter: styleOf(q(".po-meter"), ["backgroundColor", "boxShadow", "borderTopLeftRadius"]),
      meterFillOk: styleOf(q('.po-period[data-period="today"] .po-meter-fill'), ["backgroundColor"]),
      sectionTitle: styleOf(q(".po-section-title"), textProps),
      table: styleOf(q(".po-table"), ["backgroundColor", "borderTopColor", "borderTopLeftRadius", "boxShadow"]),
      rowHead: styleOf(q(".po-row--head"), ["color", "backgroundColor", "fontFamily", "fontWeight", "letterSpacing", "textTransform"]),
      badgeFinished: styleOf(q(".po-badge--finished"), ["color", "borderTopColor", "backgroundColor", "borderTopLeftRadius", "fontWeight"]),
      badgeOngoing: styleOf(q(".po-badge--ongoing"), ["color", "borderTopColor", "backgroundColor", "borderTopLeftRadius", "fontWeight"]),
      editor: null,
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
  async function run() {
    const records = [];
    const profileNames = Object.keys(profiles);
    const scenarioNames = Object.keys(scenarios);
    for (const profile of profileNames) {
      applyProfile(profile);
      for (const width of widths) {
        stage.style.width = width + "px";
        for (const scenario of scenarioNames) {
          applyScenario(scenario);
          await frames();
          const root = card.shadowRoot;
          const record = {
            profile,
            width,
            scenario,
            layout: measureLayout(root),
            contrast: measureContrast(root),
            errors: [],
            styles: null,
          };
          if (scenario === "healthy" || scenario === "active_outage") record.styles = styleSnapshot(root);
          records.push(record);
        }
      }
    }
    applyProfile("halcyon-modern-dark");
    stage.style.width = "820px";
    applyScenario("healthy");
    await frames();
    const editor = await measureEditor();
    return { records, editor, errors, profileCount: profileNames.length, scenarioNames };
  }
  window.__PO_TEST_HOOK__ = {
    prepHover: async (profile, scenario, width, selector) => {
      applyProfile(profile);
      stage.style.width = width + "px";
      applyScenario(scenario);
      await frames();
      const el = card.shadowRoot.querySelector(selector);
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
        self.sock.settimeout(60)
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
                "1000",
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
        client.call("WebDriver:Navigate", {"url": f"http://127.0.0.1:{port}/index.html"})
        try:
            metrics = q.get(timeout=120)
        except queue.Empty:
            log_file.flush()
            tail = (tmp / "firefox.log").read_text(encoding="utf-8", errors="replace")[-2000:]
            return {
                "fatal": f"browser suite did not report metrics at {len(scenarios)} scenarios x {len(profiles)} profiles x {len(WIDTHS)} widths",
                "log": tail,
            }
        try:
            hover_prep = client.call(
                "WebDriver:ExecuteAsyncScript",
                {
                    "script": (
                        "const done = arguments[arguments.length - 1];"
                        "window.__PO_TEST_HOOK__.prepHover(arguments[0], arguments[1], arguments[2], arguments[3])"
                        ".then(done, (error) => done({error: String(error)}));"
                    ),
                    "args": ["halcyon-modern-dark", "healthy", 820, ".po-stat"],
                },
            )
            prep_value = (
                hover_prep.get("value", hover_prep) if isinstance(hover_prep, dict) else hover_prep
            )
            if isinstance(prep_value, dict) and "error" not in prep_value:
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
                                    {"type": "pause", "duration": 180},
                                ],
                            }
                        ]
                    },
                )
                hover_read = client.call(
                    "WebDriver:ExecuteScript",
                    {
                        "script": "return window.__PO_TEST_HOOK__.readHover(arguments[0]);",
                        "args": [".po-stat"],
                    },
                )
                read_value = (
                    hover_read.get("value", hover_read)
                    if isinstance(hover_read, dict)
                    else hover_read
                )
                metrics["hover"] = {"before": prep_value["before"], **(read_value or {})}
            else:
                metrics["hover"] = (
                    prep_value
                    if isinstance(prep_value, dict)
                    else {"error": "invalid hover preparation"}
                )
        except Exception as exc:  # pragma: no cover - reported by the assertion below
            metrics["hover"] = {"error": str(exc)}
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


def test_all_profiles_widths_and_states_render_without_overflow_or_clipping(
    browser_metrics: dict,
) -> None:
    records = browser_metrics["records"]
    assert len(records) == 23 * 3 * len(REQUIRED_SCENARIOS)
    failures = []
    for rec in records:
        label = f"{rec['profile']} {rec['width']}px {rec['scenario']}"
        layout = rec["layout"]
        if layout["overflow"]:
            failures.append(f"{label}: horizontal overflow {layout['overflow'][:2]}")
        if layout["clipped"]:
            failures.append(f"{label}: clipped text {layout['clipped'][:2]}")
        expected_columns = 2 if rec["width"] >= 760 else 1
        if layout["layoutColumns"] != expected_columns:
            failures.append(
                f"{label}: expected {expected_columns} layout columns, got {layout['layoutColumns']}"
            )
        if abs(layout["width"] - rec["width"]) > 1.5:
            failures.append(f"{label}: card width {layout['width']} != {rec['width']}")
        if rec["scenario"] == "long_history" and layout["rows"] != 25:
            failures.append(f"{label}: expected 25 history rows, got {layout['rows']}")
        if rec["scenario"] == "empty_history" and not layout["empty"]:
            failures.append(f"{label}: empty-history placeholder missing")
        if rec["scenario"] == "active_outage" and not layout["liveTile"]:
            failures.append(f"{label}: active-outage tile not marked live")
        if rec["scenario"] == "unavailable" and layout["notes"] < 1:
            failures.append(f"{label}: unavailable notes missing")
    assert not failures, "\n".join(failures[:25])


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
    import re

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
    # All card semantic mixes use opaque source tokens.
    mix = [a[i] * first_percent / 100 + b[i] * (100 - first_percent) / 100 for i in range(3)]
    return f"rgb({mix[0]}, {mix[1]}, {mix[2]})"


def _token(profile: dict, key: str):
    import re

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
    import re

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
    assert abs(_px(actual) - float(expected)) <= 0.12, (
        f"{label}: letter-spacing {actual!r}, expected ≈{expected:.3f}px from {token_name}"
    )


def _assert_shadow(actual: str, expected: str | None, label: str) -> None:
    import re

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


def _healthy_record(browser_metrics: dict, profile_name: str) -> dict:
    return next(
        rec
        for rec in browser_metrics["records"]
        if rec["profile"] == profile_name and rec["width"] == 820 and rec["scenario"] == "healthy"
    )


def test_computed_styles_use_real_halcyon_profile_tokens(browser_metrics: dict) -> None:
    profiles = json.loads(PROFILES_FILE.read_text(encoding="utf-8"))["profiles"]
    failures = []

    def check(condition: bool, message: str) -> None:
        if not condition:
            failures.append(message)

    for name, profile in profiles.items():
        rec = _healthy_record(browser_metrics, name)
        styles = rec["styles"]
        halcyon = name.startswith("halcyon-")
        body_font = _first_family(
            _token(profile, "halcyon-font")
            or _token(profile, "ha-font-family-body")
            or "sans-serif"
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
        shift = float(profile.get("halcyon-weight-shift", 0))
        round_factor = float(profile.get("halcyon-round", 1))

        try:
            # Outer card surface, ink, border, radius, shadow and typography.
            card_bg = (
                _token(profile, "halcyon-surface")
                if halcyon
                else _token(profile, "ha-card-background")
            )
            card_ink = (
                _token(profile, "halcyon-text")
                if halcyon
                else _token(profile, "primary-text-color")
            )
            card_line = (
                _token(profile, "halcyon-line")
                if halcyon
                else _token(profile, "ha-card-border-color")
            )
            _assert_color(styles["card"]["backgroundColor"], card_bg, f"{name} card surface")
            _assert_color(styles["card"]["color"], card_ink, f"{name} card ink")
            _assert_color(styles["card"]["borderTopColor"], card_line, f"{name} card border")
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
                _first_family(styles["card"]["fontFamily"]) == body_font,
                f"{name}: body font {styles['card']['fontFamily']!r} != {body_font!r}",
            )
            expected_body_weight = _expected_weight(
                profile, ("ha-font-weight-body", "ha-font-weight-normal"), 400
            )
            check(
                abs(float(styles["card"]["fontWeight"]) - expected_body_weight) <= 0.1,
                f"{name}: body font weight",
            )

            # Active role accent gradient + accent ink and on-shadow.
            brand = styles["brand"]
            if _token(profile, "hx-g"):
                check(
                    "linear-gradient" in brand["backgroundImage"],
                    f"{name}: active sheen gradient missing",
                )
            else:
                check(
                    brand["backgroundImage"] == "none",
                    f"{name}: unexpected sheen gradient {brand['backgroundImage']!r}",
                )
            accent = (
                _token(profile, "halcyon-accent")
                or _token(profile, "primary-color")
                or _token(profile, "accent-color")
                or card_ink
            )
            accent_ink = (
                _token(profile, "halcyon-accent-text") or _token(profile, "primary-color") or accent
            )
            _assert_color(brand["color"], accent_ink, f"{name} brand accent ink")
            _assert_shadow(
                brand["boxShadow"],
                _token(profile, "halcyon-on-shadow") or "none",
                f"{name} brand on-shadow",
            )

            # Title and label typography roles.
            check(
                _first_family(styles["title"]["fontFamily"]) == heading_font, f"{name}: title font"
            )
            check(
                abs(float(styles["title"]["fontWeight"]) - (650 + shift)) <= 0.1,
                f"{name}: title weight",
            )
            _assert_letter_spacing(
                styles["title"]["letterSpacing"],
                profile,
                "halcyon-display-spacing",
                _px(styles["title"]["fontSize"]),
                f"{name} title",
            )
            strong = (
                _token(profile, "halcyon-strong")
                or _token(profile, "halcyon-text")
                or _token(profile, "primary-text-color")
            )
            _assert_color(styles["title"]["color"], strong, f"{name} title ink")
            check(
                _first_family(styles["tileLabel"]["fontFamily"]) == label_font,
                f"{name}: label font {styles['tileLabel']['fontFamily']!r} != {label_font!r}",
            )
            expected_label_case = str(_token(profile, "halcyon-label-case") or "none")
            check(
                styles["tileLabel"]["textTransform"] == expected_label_case,
                f"{name}: label text-transform",
            )
            check(
                styles["sectionTitle"]["textTransform"] == expected_label_case,
                f"{name}: section title text-transform",
            )
            _assert_letter_spacing(
                styles["tileLabel"]["letterSpacing"],
                profile,
                "halcyon-label-spacing",
                _px(styles["tileLabel"]["fontSize"]),
                f"{name} label",
            )
            secondary = (
                _token(profile, "halcyon-text-2")
                if halcyon
                else _token(profile, "secondary-text-color")
            )
            _assert_color(styles["tileLabel"]["color"], secondary, f"{name} tile label ink")

            # Tile surface, elevation and geometry.
            if halcyon:
                tile_expected = _token(profile, "halcyon-surface-2")
            else:
                tile_expected = _mix_srgb(
                    _token(profile, "primary-text-color"), _token(profile, "ha-card-background"), 6
                )
            _assert_color(styles["tile"]["backgroundColor"], tile_expected, f"{name} tile surface")
            check(
                abs(_px(styles["tile"]["borderTopLeftRadius"]) - 20 * round_factor) <= 0.15,
                f"{name}: tile radius",
            )
            _assert_shadow(
                styles["tile"]["boxShadow"],
                _token(profile, "halcyon-tile-shadow") or "none",
                f"{name} tile shadow",
            )

            # Numeric roles (statistics and uptime percentages).
            expected_number_font = number_font
            expected_number_weight = _expected_weight(
                profile, ("halcyon-number-weight", "halcyon-num-weight", "ha-font-weight-bold"), 700
            )
            for role_key, style_key in (("statNumber", "statNumber"), ("periodPct", "periodPct")):
                numeric = styles[style_key]
                check(
                    _first_family(numeric["fontFamily"]) == expected_number_font,
                    f"{name}: {role_key} number font {numeric['fontFamily']!r} != {expected_number_font!r}",
                )
                check(
                    abs(float(numeric["fontWeight"]) - expected_number_weight) <= 0.1,
                    f"{name}: {role_key} number weight {numeric['fontWeight']} != {expected_number_weight}",
                )
                _assert_letter_spacing(
                    numeric["letterSpacing"],
                    profile,
                    "halcyon-num-spacing",
                    _px(numeric["fontSize"]),
                    f"{name} {role_key}",
                )
                check(
                    numeric["fontVariantNumeric"] == "tabular-nums",
                    f"{name}: {role_key} tabular numerals",
                )
                _assert_color(numeric["color"], strong, f"{name}: {role_key} ink")

            # Semantic status text derives from the actual status token, not a local palette.
            grid_token = (
                _token(profile, "halcyon-blue")
                or _token(profile, "info-color")
                or _token(profile, "primary-color")
            )
            ink_strong = _token(profile, "halcyon-strong") or _token(profile, "primary-text-color")
            expected_grid_text = _mix_srgb(grid_token, ink_strong, 55)
            ok_token = (
                _token(profile, "halcyon-green") if halcyon else _token(profile, "success-color")
            )
            expected_ok_text = _mix_srgb(ok_token, ink_strong, 55)
            _assert_color(styles["pill"]["color"], expected_grid_text, f"{name} source pill text")
            _assert_color(
                styles["gridChip"]["color"],
                expected_ok_text,
                f"{name} grid availability status text",
            )
            _assert_color(
                styles["tileValue"]["color"], expected_grid_text, f"{name} tile value text"
            )
            neutral = _token(profile, "halcyon-muted") or _token(profile, "secondary-text-color")
            expected_neutral_text = _mix_srgb(neutral, ink_strong, 75)
            _assert_color(
                styles["backupChip"]["color"],
                expected_neutral_text,
                f"{name} inactive backup status text",
            )
            _assert_color(
                styles["badgeFinished"]["color"],
                expected_neutral_text,
                f"{name} finished badge text",
            )

            # Pill/badge shape + accent derivation.
            expected_pill_radius = (
                _px(str(_token(profile, "halcyon-pill") or "999px")) * round_factor
            )
            check(
                abs(_px(styles["pill"]["borderTopLeftRadius"]) - expected_pill_radius) <= 0.15,
                f"{name}: pill radius",
            )
            check(_first_family(styles["pill"]["fontFamily"]) == label_font, f"{name}: pill font")
            expected_pill_weight = _expected_weight(profile, ("ha-font-weight-semibold",), 600)
            check(
                abs(float(styles["pill"]["fontWeight"]) - expected_pill_weight) <= 0.1,
                f"{name}: pill weight",
            )
            check(
                styles["pill"]["textTransform"] == expected_label_case,
                f"{name}: pill text-transform",
            )
            badge_radius = _expected_radius_from_calc(
                profile, "ha-badge-border-radius", expected_pill_radius
            )
            check(
                abs(_px(styles["badgeFinished"]["borderTopLeftRadius"]) - badge_radius) <= 0.15,
                f"{name}: badge radius",
            )

            # Availability meter uses recessed surface, well shadow and semantic status fill.
            meter_bg = (
                _token(profile, "halcyon-bg-2")
                if halcyon
                else _token(profile, "secondary-background-color")
            )
            _assert_color(styles["meter"]["backgroundColor"], meter_bg, f"{name} meter track")
            _assert_shadow(
                styles["meter"]["boxShadow"],
                _token(profile, "halcyon-well-shadow") or "none",
                f"{name} meter well",
            )
            ok_color = (
                _token(profile, "halcyon-green") if halcyon else _token(profile, "success-color")
            )
            _assert_color(
                styles["meterFillOk"]["backgroundColor"], ok_color, f"{name} healthy meter fill"
            )

            # Glass depth follows the real blur factor; opaque profiles stay unblurred.
            blur_factor = float(_token(profile, "halcyon-blur") or 1)
            depth = max(0.0, blur_factor - 1.0)
            expected_blur = depth * 18
            expected_saturation = 1 + depth * 1.5
            import re as _re

            numbers = [
                float(n) for n in _re.findall(r"-?\d+(?:\.\d+)?", styles["card"]["backdropFilter"])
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


def test_active_outage_and_hover_focus_styles_follow_halcyon(browser_metrics: dict) -> None:
    profiles = json.loads(PROFILES_FILE.read_text(encoding="utf-8"))["profiles"]
    modern_dark = profiles["halcyon-modern-dark"]
    failures = []
    for rec in browser_metrics["records"]:
        if rec["scenario"] != "active_outage" or rec["width"] != 820:
            continue
        name = rec["profile"]
        profile = profiles[name]
        styles = rec["styles"]
        ink_strong = _token(profile, "halcyon-strong") or _token(profile, "primary-text-color")
        outage = _token(profile, "halcyon-red") or _token(profile, "error-color")
        expected = _mix_srgb(outage, ink_strong, 55)
        try:
            _assert_color(styles["statusValue"]["color"], expected, f"{name} live status value")
            _assert_color(styles["badgeOngoing"]["color"], expected, f"{name} live badge")
            _assert_color(
                styles["statusValue"]["color"],
                rec["styles"]["badgeOngoing"]["color"],
                f"{name} live status/badge parity",
            )
        except AssertionError as exc:
            failures.append(str(exc))
    assert not failures, "\n".join(failures[:20])

    hover = browser_metrics["hover"]
    assert "error" not in hover, hover
    assert hover["hover"] is True, hover
    _assert_color(
        hover["before"], _token(modern_dark, "halcyon-surface-2"), "hover before surface-2"
    )
    _assert_color(hover["bg"], _token(modern_dark, "halcyon-surface-3"), "hover surface-3")
    assert hover["before"] != hover["bg"]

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
