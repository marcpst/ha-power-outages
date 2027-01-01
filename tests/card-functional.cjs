#!/usr/bin/env node
"use strict";

const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const root = path.join(__dirname, "..");
const pkg = JSON.parse(fs.readFileSync(path.join(root, "package.json"), "utf8"));
const distPath = path.join(root, "custom_components", "power_outages", "frontend", "power-outages-card.js");
const source = fs.readFileSync(distPath, "utf8");
const jsSource = fs.readFileSync(path.join(root, "src", "power-outages-card.js"), "utf8");
const css = fs.readFileSync(path.join(root, "src", "power-outages-card.css"), "utf8");

class FakeEvent {
  constructor(type, init = {}) {
    this.type = type;
    this.detail = init.detail;
    this.bubbles = Boolean(init.bubbles);
    this.composed = Boolean(init.composed);
  }
}

class FakeElement {
  constructor() {
    this._shadow = null;
    this.lastEvent = null;
    this.listeners = {};
  }
  addEventListener(type, listener) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(listener);
  }
  attachShadow() {
    let html = "";
    const nodes = new Map();
    this._shadow = {
      get innerHTML() { return html; },
      set innerHTML(value) { html = String(value); nodes.clear(); },
      querySelectorAll: () => [],
      querySelector(selector) {
        if (!nodes.has(selector)) {
          nodes.set(selector, {
            attrs: {},
            hidden: false,
            listeners: {},
            setAttribute(name, value) { this.attrs[name] = String(value); },
            addEventListener(type, listener) { this.listeners[type] = listener; },
          });
        }
        return nodes.get(selector);
      },
    };
    return this._shadow;
  }
  get shadowRoot() { return this._shadow; }
  get isConnected() { return false; }
  dispatchEvent(event) {
    this.lastEvent = event;
    for (const listener of this.listeners[event.type] || []) listener(event);
    return true;
  }
  setAttribute() {}
}

const definedElements = [];
const context = {
  HTMLElement: FakeElement,
  CustomEvent: FakeEvent,
  window: { customCards: [] },
  customElements: { get: () => undefined, define: (name, constructor) => definedElements.push([name, constructor]) },
  console,
};
vm.createContext(context);
vm.runInContext(source, context, { filename: "power-outages-card.js" });
const I = context.PowerOutagesCardInternals;

let assertions = 0;
function ok(condition, message) {
  assertions += 1;
  if (!condition) throw new Error(message);
}
function equal(actual, expected, message) {
  assertions += 1;
  if (JSON.stringify(actual) !== JSON.stringify(expected)) {
    throw new Error(`${message}: expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`);
  }
}
function throws(fn, pattern, message) {
  let thrown = null;
  try { fn(); } catch (error) { thrown = error; }
  ok(Boolean(thrown && pattern.test(thrown.message)), message);
}
function deepEqual(actual, expected, message) {
  const a = JSON.stringify(actual);
  const b = JSON.stringify(expected);
  if (a !== b) throw new Error(`${message}: expected ${b}, got ${a}`);
}
function count(haystack, needle) {
  return haystack.split(needle).length - 1;
}

// ---------------------------------------------------------------------------
// Registration & metadata
// ---------------------------------------------------------------------------
ok(I.VERSION === pkg.version, "runtime version matches package.json");
ok(I.CARD_TYPE === "power-outages-card" && I.EDITOR_TYPE === "power-outages-card-editor", "custom element names");
equal(definedElements.map(([name]) => name), ["power-outages-card", "power-outages-card-editor"], "custom elements registered");
ok(context.window.customCards.length === 1, "customCards entry registered");
ok(context.window.customCards[0].type === "power-outages-card" && context.window.customCards[0].preview === true, "customCards metadata");
equal(Object.keys(I.STRINGS.en).sort(), Object.keys(I.STRINGS.pl).sort(), "translation keys match between languages");
equal(Object.keys(I.ROLE_KEYS).length, 23, "23 integration roles mapped");
ok(I.ROLE_KEYS.battery_runtime[0] === "sensor" && I.ROLE_KEYS.battery_runtime[1] === "battery_runtime", "battery runtime role mapped");
ok(!source.includes("PGE"), "no installation-specific PGE references in the card");
ok(!source.includes("available_Wh =") && !source.includes("runtime_seconds ="), "card does not implement the backend runtime formula");

// ---------------------------------------------------------------------------
// Pure helpers
// ---------------------------------------------------------------------------
ok(I.normalizeLanguage("pl-PL") === "pl" && I.normalizeLanguage("en_US") === "en" && I.normalizeLanguage("de") === null, "language normalization");
ok(I.resolveLanguage({ language: "auto" }, { language: "pl-PL" }) === "pl", "automatic Polish detection");
ok(I.resolveLanguage({ language: "en" }, { language: "pl-PL" }) === "en", "explicit language wins");
ok(I.resolveLanguage({ language: "auto" }, { locale: { language: "pl" } }) === "pl", "locale detection");
ok(I.resolveLanguage({ language: "auto" }, { language: "de" }) === "en", "fallback to English");
ok(I.resolveLanguage({ language: "auto" }, {}) === "en", "empty hass falls back to English");

equal(I.formatHms(0), "00:00:00", "zero duration as HH:MM:SS");
equal(I.formatHms(15), "00:00:15", "seconds padded");
equal(I.formatHms(90), "00:01:30", "minutes and seconds");
equal(I.formatHms(3600), "01:00:00", "full hour");
equal(I.formatHms(4072), "01:07:52", "hours minutes seconds");
equal(I.formatHms(45296), "12:34:56", "long duration");
equal(I.formatHms(360000), "100:00:00", "hours above 99 keep all digits");
equal(I.formatHms(-5), "—", "negative duration is not displayed");
equal(I.formatHms("unknown"), "—", "missing duration is not invented");
equal(I.formatHms("12.6"), "00:00:13", "duration rounds to whole seconds");
equal(I.clockParts(16520, "pl").map((part) => `${part.digits}${part.label}`), ["04h", "35min", "20s"], "clock parts PL");
equal(I.clockParts(16520, "en").map((part) => `${part.digits}${part.label}`), ["04h", "35min", "20s"], "clock parts EN");
equal(I.clockParts(null, "pl"), null, "no clock parts without data");
equal(I.formatDuration(90, "pl"), "1 min 30 sek.", "PL verbose duration for availability summaries");
equal(I.formatDuration(90, "en"), "1 min 30 s", "EN verbose duration for availability summaries");
ok(I.formatPercent(99.98, "pl") === "99,98%" && I.formatPercent(99.98, "en") === "99.98%" && I.formatPercent("bad", "en") === "—", "percentage formatting");
ok(I.formatClock("2026-12-30T13:00:05+01:00", "pl", "Europe/Warsaw") === "13:00:05", "clock formatting");
ok(I.formatDate("2026-12-30T13:00:05+01:00", "pl", "Europe/Warsaw") === "30.12.2026", "PL date formatting");
ok(I.formatDate("2026-12-30T13:00:05+01:00", "en", "Europe/Warsaw") === "30/12/2026", "EN date formatting");
ok(I.formatDateTime("2026-12-30T13:00:05+01:00", "pl", "Europe/Warsaw") === "30.12.2026, 13:00:05", "PL date and time separated");
ok(I.formatDateTime("not-a-date", "en") === "" && I.formatClock("", "pl") === "", "invalid timestamps yield empty strings");
equal(I.formatOutageCount(0, "pl"), { number: "0", unit: "awarii" }, "PL zero outages form");
equal(I.formatOutageCount(1, "pl"), { number: "1", unit: "awaria" }, "PL one outage form");
equal(I.formatOutageCount(2, "pl"), { number: "2", unit: "awarie" }, "PL two outages form");
equal(I.formatOutageCount(4, "pl"), { number: "4", unit: "awarie" }, "PL four outages form");
equal(I.formatOutageCount(5, "pl"), { number: "5", unit: "awarii" }, "PL five outages form");
equal(I.formatOutageCount(6, "pl"), { number: "6", unit: "awarii" }, "PL six outages form");
equal(I.formatOutageCount(12, "pl"), { number: "12", unit: "awarii" }, "PL twelve outages form");
equal(I.formatOutageCount(22, "pl"), { number: "22", unit: "awarie" }, "PL twenty-two outages form");
equal(I.formatOutageCount(1, "en"), { number: "1", unit: "outage" }, "EN one outage form");
equal(I.formatOutageCount(6, "en"), { number: "6", unit: "outages" }, "EN many outages form");
equal(I.formatOutageCount(null, "en"), { number: "—", unit: "" }, "missing count is not invented");
equal(I.periodLabel("today", "pl", { year: 2026, month: 12 }), "Dzisiaj", "today period label");
equal(I.periodLabel("month", "pl", { year: 2026, month: 12 }), "Grudzień", "PL month label from calendar");
equal(I.periodLabel("month", "pl", { year: 2026, month: 3 }), "Marzec", "PL month label is dynamic");
equal(I.periodLabel("year", "pl", { year: 2026, month: 12 }), "2026", "year label from calendar");
equal(I.periodLabel("today", "en", { year: 2027, month: 1 }), "Today", "today period label EN");
equal(I.periodLabel("month", "en", { year: 2027, month: 1 }), "January", "EN month label from calendar");
equal(I.periodLabel("year", "en", { year: 2027, month: 1 }), "2027", "EN year label from calendar");
equal(I.calendarFor("2026-12-31T23:30:00Z", "Europe/Warsaw"), { year: 2027, month: 1 }, "calendar honours time zone");
ok(I.escapeHtml('<a href="x">&\'') === "&lt;a href=&quot;x&quot;&gt;&amp;&#39;", "HTML escaping");
ok(I.t("pl", "period_summary", { count: 2, duration: "1 min" }) === "Awarie: 2 · 1 min", "translation interpolation");
ok(I.t("pl", "period_outages", { period: "Dzisiaj", count: "0 awarii" }) === "Dzisiaj (0 awarii)" && I.t("en", "period_outages", { period: "Today", count: "1 outage" }) === "Today (1 outage)", "period outage-count caption is localized");
ok(I.t("pl", "missing_key") === "missing_key", "missing translation falls back to key");
ok(I.clampInt("999", 1, 25, 5) === 25 && I.clampInt("x", 1, 25, 5) === 5 && I.clampInt(0, 1, 25, 5) === 1, "integer clamping");

// ---------------------------------------------------------------------------
// Configuration
// ---------------------------------------------------------------------------
throws(() => I.normalizeConfig(null), /must be an object/, "null config rejected");
throws(() => I.normalizeConfig([]), /must be an object/, "array config rejected");
const defaults = I.normalizeConfig({});
equal(defaults.type, "custom:power-outages-card", "type normalized");
equal(defaults.language, "auto", "default language auto");
equal(defaults.history_limit, 5, "default history limit");
equal(defaults.show_history, true, "history shown by default");
equal(defaults.layout.order, ["power_source", "outage_status", "battery_runtime", "history", "availability", "statistics"], "default layout order preserves existing appearance");
equal(defaults.layout.hidden, [], "all layout elements visible by default");
equal(defaults.compact, false, "compact off by default");
equal(defaults.entities, {}, "empty entity overrides");
const custom = I.normalizeConfig({
  title: "  My energy  ",
  language: "PL",
  history_limit: 999,
  show_history: false,
  compact: true,
  entities: { power_source: " sensor.custom_source ", battery_runtime: "sensor.custom_runtime", bogus: "sensor.ignored", status: "" },
  unknown_key: "ignored",
});
equal(custom.title, "My energy", "title trimmed");
equal(custom.language, "pl", "language normalized lowercase");
equal(custom.history_limit, 25, "history limit clamped up");
equal(custom.show_history, false, "history hidden flag");
equal(custom.layout.hidden, ["history"], "legacy show_history=false maps to layout visibility");
equal(custom.compact, true, "compact flag");
equal(custom.entities, { power_source: "sensor.custom_source", battery_runtime: "sensor.custom_runtime" }, "only known non-empty entity overrides kept");
ok(!("unknown_key" in custom), "unknown configuration keys dropped");
equal(I.normalizeConfig({ language: "de", history_limit: -4 }).language, "auto", "unsupported language falls back to auto");
equal(I.normalizeConfig({ language: "de", history_limit: -4 }).history_limit, 1, "history limit clamped low");

// ---------------------------------------------------------------------------
// Synthetic Home Assistant state fixture (no real installation data)
// ---------------------------------------------------------------------------
const NOW = "2026-12-31T10:00:00.000Z";
function state(value, attributes = {}) {
  return { state: String(value), attributes, last_changed: NOW, last_updated: NOW };
}
function runtimeState(seconds, attributes = {}) {
  return state(seconds, { source: "estimate", status: "ok", estimate: true, ...attributes });
}
const EVENTS = [
  {
    id: "evt-0001", start: "2026-12-30T13:00:05+01:00", end: "2026-12-30T13:00:20+01:00",
    start_local: "2026-12-30 13:00:05", end_local: "2026-12-30 13:00:20", duration_seconds: 15,
    duration_hms: "15 sek.", status: "finished", status_label: "zakończona", start_source: "live", end_source: "live", note: "",
  },
  {
    id: "evt-0002", start: "2026-12-29T23:55:00+01:00", end: "2026-12-30T00:05:00+01:00",
    start_local: "2026-12-29 23:55:00", end_local: "2026-12-30 00:05:00", duration_seconds: 600,
    duration_hms: "10 min 0 sek.", status: "finished", status_label: "zakończona", start_source: "recovered", end_source: "recovered", note: "",
  },
  {
    id: "evt-0003", start: "2026-12-28T10:00:00+01:00", end: "2026-12-28T10:02:00+01:00",
    start_local: "2026-12-28 10:00:00", end_local: "2026-12-28 10:02:00", duration_seconds: 120,
    duration_hms: "2 min 0 sek.", status: "finished", status_label: "zakończona", start_source: "live", end_source: "live", note: "",
  },
];

function baseStates() {
  return {
    "sensor.power_outages_power_source": state("grid", {
      options: ["grid", "battery", "unknown"], device_class: "enum",
      grid_entity: "binary_sensor.synthetic_grid", grid_state: "on",
      backup_entity: "binary_sensor.synthetic_backup", backup_state: "off",
    }),
    "sensor.power_outages_status": state("none", { options: ["none", "ongoing"] }),
    "binary_sensor.power_outages_ongoing": state("off", { started_at: null, duration_seconds: 0, duration_hms: "0 sek." }),
    "binary_sensor.power_outages_backup_power": state("off", { entity_id: "binary_sensor.synthetic_backup", state: "off" }),
    "binary_sensor.power_outages_grid_available": state("on", { entity_id: "binary_sensor.synthetic_grid", state: "on" }),
    "sensor.power_outages_current_duration": state("0", { hms: "0 sek." }),
    "sensor.power_outages_last_start": state("2026-12-30T13:00:05+01:00", { local: "2026-12-30 13:00:05" }),
    "sensor.power_outages_last_end": state("2026-12-30T13:00:20+01:00", { local: "2026-12-30 13:00:20" }),
    "sensor.power_outages_last_duration": state("15", { hms: "15 sek.", status: "finished" }),
    "sensor.power_outages_count_today": state("1"),
    "sensor.power_outages_count_month": state("3"),
    "sensor.power_outages_count_year": state("6"),
    "sensor.power_outages_count_total": state("6"),
    "sensor.power_outages_time_today": state("15", { hms: "15 sek." }),
    "sensor.power_outages_time_month": state("400", { hms: "6 min 40 sek." }),
    "sensor.power_outages_time_year": state("4072", { hms: "1 godz. 7 min 52 sek." }),
    "sensor.power_outages_time_total": state("4072", { hms: "1 godz. 7 min 52 sek." }),
    "sensor.power_outages_average_duration": state("678", { hms: "11 min 18 sek.", sample_size: 5 }),
    "sensor.power_outages_uptime_today": state("99.98", {
      uptime_text: "99,98%", outage_seconds: 15, outage_hms: "15 s", count: 1, period_seconds: 64800, warnings: [],
    }),
    "sensor.power_outages_uptime_month": state("99.91", {
      uptime_text: "99,91%", outage_seconds: 400, outage_hms: "6 min 40 s", count: 3, period_seconds: 2592000, warnings: [],
    }),
    "sensor.power_outages_uptime_year": state("99.87", {
      uptime_text: "99,87%", outage_seconds: 4072, outage_hms: "1 godz. 7 min 52 s", count: 6, period_seconds: 31363200, warnings: [],
    }),
    "sensor.power_outages_battery_runtime": runtimeState("16520", {
      load_power_w: 2000, soc_percent: 80, available_energy_wh: 11200, capacity_kwh: 16,
      min_soc_percent: 10, efficiency_percent: 100, load_power_entity: "sensor.synthetic_house_load",
      battery_soc_entity: "sensor.synthetic_battery_soc",
    }),
    "sensor.power_outages_history": state("6", {
      total_events: 6, events: EVENTS, last_events: EVENTS, ongoing: false,
      last_start: "2026-12-30T13:00:05+01:00", last_end: "2026-12-30T13:00:20+01:00", last_seconds: 15,
      last_status: "zakończona", last_status_code: "finished", total_seconds: 4072, avg_seconds: 678,
      finished_count: 5, uptime: { available: true, warnings: [] }, generated_at: "2026-12-31T09:00:00+00:00",
    }),
  };
}

function makeHass(stateOverrides = {}, extra = {}) {
  const base = baseStates();
  const states = {};
  for (const [entityId, entry] of Object.entries(base)) states[entityId] = entry;
  for (const [entityId, entry] of Object.entries(stateOverrides)) {
    if (entry === null) delete states[entityId];
    else states[entityId] = entry;
  }
  return Object.assign({ language: "pl", config: { time_zone: "Europe/Warsaw" }, states }, extra);
}

function viewFor(hass, configOverride = {}, now = NOW) {
  const config = I.normalizeConfig(configOverride);
  const lang = I.resolveLanguage(config, hass);
  const model = I.readMonitorState(hass, config);
  const vmModel = I.buildViewModel(model, config, lang, I.readTimeZone(hass), new Date(now));
  const html = I.renderMarkup(vmModel, config);
  return { config, model, vm: vmModel, html };
}

// ---------------------------------------------------------------------------
// Discovery
// ---------------------------------------------------------------------------
equal(I.canonicalEntityId("power_source"), "sensor.power_outages_power_source", "canonical sensor id");
equal(I.canonicalEntityId("ongoing"), "binary_sensor.power_outages_ongoing", "canonical binary sensor id");
equal(I.canonicalEntityId("battery_runtime"), "sensor.power_outages_battery_runtime", "canonical runtime sensor id");
const discovered = I.discoverEntities(makeHass(), I.normalizeConfig({}));
equal(discovered.power_source.entityId, "sensor.power_outages_power_source", "canonical discovery");
ok(discovered.power_source.available && !discovered.power_source.override, "canonical entity marked available");
ok(discovered.battery_runtime.available, "runtime entity discovered automatically");

const renamedHass = {
  language: "en",
  states: {
    "sensor.monitor_power_source": state("battery"),
    "sensor.monitor_runtime": state("1800"),
    "sensor.power_outages_history": state("0", { events: [], total_events: 0 }),
  },
  entities: {
    "sensor.monitor_power_source": { entity_id: "sensor.monitor_power_source", platform: "power_outages" },
    "sensor.monitor_runtime": { entity_id: "sensor.monitor_runtime", platform: "power_outages", translation_key: "battery_runtime" },
    "sensor.legacy_key": { entity_id: "sensor.legacy_key", platform: "power_outages", translation_key: "average_duration" },
    "sensor.other_platform": { entity_id: "sensor.other_platform", platform: "other" },
  },
};
const renamed = I.discoverEntities(renamedHass, I.normalizeConfig({}));
equal(renamed.power_source.entityId, "sensor.monitor_power_source", "registry discovery by platform and suffix");
equal(renamed.battery_runtime.entityId, "sensor.monitor_runtime", "runtime registry discovery by translation key");
equal(renamed.average_duration.entityId, "sensor.legacy_key", "registry discovery by translation key");
ok(renamed.power_source.available, "registry entity detected");
ok(renamed.current_duration.available === false, "missing entities stay unavailable");

const overridden = I.discoverEntities(makeHass(), I.normalizeConfig({ entities: { power_source: "sensor.my_override" } }));
equal(overridden.power_source.entityId, "sensor.my_override", "override takes precedence");
ok(overridden.power_source.override && !overridden.power_source.available, "unavailable override reported");

// ---------------------------------------------------------------------------
// Scenario: healthy grid operation in Polish (default auto language)
// ---------------------------------------------------------------------------
{
  const { vm: model, html } = viewFor(makeHass(), { title: "Energia domowa", history_limit: 2 });
  ok(model.found, "integration detected");
  equal(model.title, "Energia domowa", "title editable through card configuration");
  equal(model.pill, { label: "Praca z sieci", tone: "ok" }, "grid pill label and tone");
  equal(model.source.label, "Sieć", "grid source label PL");
  equal(model.source.active, false, "grid source tile is not highlighted");
  equal(model.status.key, "none", "no active outage");
  equal(model.status.label, "Brak", "status label PL");
  equal(model.status.active, false, "outage tile is not highlighted in normal state");
  equal(model.runtime.available, true, "runtime available from existing sensor value");
  equal(model.runtime.state, "ok", "runtime state ok");
  equal(model.runtime.tag, "", "estimate tag removed from the runtime tile");
  equal(model.runtime.text, "04:35:20", "runtime clock text HH:MM:SS");
  equal(model.runtime.parts.map((part) => `${part.digits}${part.label}`), ["04h", "35min", "20s"], "runtime clock parts and units");
  equal(model.stats.map((stat) => stat.label), ["Ostatnio", "Średnio", "Łącznie"], "statistics labels");
  equal(model.stats[0].date, "30.12.2026", "last outage date on first line");
  equal(model.stats[0].time, "13:00:05", "last outage time on second line");
  equal(model.stats[0].sub, "00:00:15", "last outage caption shows duration only");
  ok(!model.stats[0].sub.includes("awaria"), "last outage caption omits outage count");
  equal(model.stats[0].startTime, "13:00:05", "last outage start time on the times line");
  equal(model.stats[0].endTime, "13:00:20", "last outage end time comes from the actual event end");
  equal(model.stats[0].separator, "·", "last outage start/end use the middle-dot separator");
  equal(model.stats[0].ongoing, false, "finished last outage is not marked active");
  equal(model.stats[0].state, "ok", "last outage state");
  equal(model.stats[0].icon, "mdi:calendar-clock", "last statistics calendar-clock icon");
  equal(model.stats[1].icon, "mdi:timer-outline", "average statistics icon");
  equal(model.stats[2].icon, "mdi:counter", "total statistics icon");
  equal(model.stats[0].empty, false, "last outage present");
  equal(model.stats[1].parts.map((part) => `${part.digits}${part.label}`), ["00h", "11min", "18s"], "integration average clock parts stay available in the model");
  equal(model.stats[1].text, "00:11:18", "integration average HH:MM:SS is not replaced by the presentation chart");
  equal(model.stats[1].averageSeconds, 678, "integration average value unchanged");
  equal(model.stats[1].sub, "", "average keeps an empty caption when the chart is ready");
  equal(model.stats[1].empty, false, "average chart available");
  equal(model.stats[1].chart.window, 5, "rolling average window is five completed outages");
  equal(model.stats[1].chart.values, [120, 360, 245], "rolling averages use chronological completed events");
  equal(model.stats[1].chart.points.map((point) => point.sampleCount), [1, 2, 3], "rolling window uses available events when fewer than five exist");
  equal(model.stats[1].chart.count, 3, "three completed events feed the chart");
  equal(model.stats[1].chart.sampleCount, 3, "latest rolling average sample size");
  equal(model.stats[1].chart.latestSeconds, 245, "latest rolling average seconds");
  equal(model.stats[1].chart.latestText, "00:04:05", "latest rolling average formatted as HH:MM:SS");
  equal(model.stats[1].chart.path, "M0.00 33.00 L50.00 3.00 L100.00 17.38", "chart path follows the Halcyon SensorCard geometry");
  equal(model.stats[1].chart.area, "M0.00 33.00 L50.00 3.00 L100.00 17.38 L100 40 L0 40 Z", "chart closes the Halcyon area path to the bottom edge");
  ok(model.stats[1].chart.ariaLabel.includes("00:04:05") && !model.stats[1].chart.ariaLabel.includes("°C"), "average chart accessible label is formatted as time");
  equal(model.stats[2].count, { number: "6", unit: "awarii" }, "total count with Polish plural form");
  equal(model.stats[2].totalText, "01:07:52", "total time HH:MM:SS kept in the model");
  equal(model.stats[2].sub, "(01:07:52)", "total compact caption is parenthesised HH:MM:SS");
  equal(model.availability.periods.map((p) => p.label), ["Dzisiaj", "Grudzień", "2026"], "dynamic period names PL");
  equal(model.availability.periods[0].pctText, "99,98%", "today uptime text from attributes");
  equal(model.availability.periods[0].tone, "ok", "high uptime tone");
  equal(model.availability.periods[0].summary, "1 awaria (00:00:15)", "today compact summary");
  equal(model.availability.periods[1].summary, "3 awarie (00:06:40)", "month compact summary");
  equal(model.availability.periods[2].summary, "6 awarii (01:07:52)", "year compact summary");
  equal(model.availability.periods.map((p) => p.captionText), ["Dzisiaj (1 awaria)", "Grudzień (3 awarie)", "2026 (6 awarii)"], "each availability caption names its period once with the outage count for that period");
  equal(model.availability.periods.map((p) => p.count), [1, 3, 6], "period count data stays aligned with the uptime period");
  ok(!("meterWidth" in model.availability.periods[0]), "progress bar width removed from view model");
  equal(model.availability.notes, [], "no warnings in healthy state");
  equal(model.history.rows.length, 2, "history limit applied");
  equal(model.history.rows[0].statusLabel, "Zakończona", "finished badge");
  equal(model.history.rows[0].duration, "00:00:15", "history duration HH:MM:SS");
  equal(model.history.rows[0].parts.map((part) => `${part.digits}${part.label}`), ["00h", "00min", "15s"], "history clock parts");
  ok(model.history.rows[0].start.includes("30.12.2026, 13:00:05"), "history start formatted");
  equal(model.history.moreText, "Pokazano ostatnie 2 z 6 zdarzeń", "history truncation note");

  // Header: title left, no icon, no subtitle, no old "Sieć" pill.
  ok(html.includes('<ha-card class="po-card">'), "card root rendered");
  ok(html.includes('<header class="po-head"><h2 class="po-title">Energia domowa</h2></header>'), "header contains only the title");
  ok(!html.includes("po-brand") && !html.includes("po-subtitle"), "header icon and subtitle removed");
  ok(!html.includes('data-role="source-pill"'), "old source pill removed");
  ok(html.includes('data-role="grid-pill" data-tone="ok"'), "grid operation pill rendered under the title");
  ok(html.includes(">Praca z sieci<"), "grid pill text");
  ok(!html.includes(">Sieć<span") && count(html, ">Sieć<") === 1, "old Sieć pill label not repeated in header");

  // Status tiles: one row of two; active state only where expected.
  equal(count(html, 'class="po-tile po-tile--source'), 1, "source tile rendered");
  equal(count(html, 'class="po-tile po-tile--status'), 1, "outage tile rendered");
  ok(html.includes('data-role="power-source" data-state="grid" data-active="false"'), "grid source tile stays standard");
  ok(html.includes('data-role="outage-status" data-state="none" data-active="false"'), "outage tile stays standard without outage");
  ok(html.includes('data-role="battery-runtime" data-state="ok" data-active="false" data-available="true" data-source="estimate" data-mode="" data-estimate="true"'), "runtime tile is available but not highlighted on grid");
  ok(!html.includes("po-tile--active"), "no tile is highlighted during normal grid operation");
  ok(html.includes("Czas podtrzymania"), "runtime tile label rendered");
  ok(!html.includes(">Szacunek<") && !html.includes("Szacunek"), "estimate tag is not rendered");
  ok(html.includes('class="po-runtime-main"') && html.includes('class="po-runtime-separator"') && html.includes('data-action="toggle-runtime-details"'), "runtime uses a horizontal separator with a disclosure button");
  ok(html.includes('data-runtime-metric="capacity"') && html.includes('data-runtime-metric="soc"') && html.includes('data-runtime-metric="load"') && html.includes('data-runtime-metric="available_energy"'), "legacy sensor telemetry mapped into runtime details");
  ok(html.includes("16 kWh") && html.includes("11,2 kWh") && html.includes("80%") && html.includes("2 kW"), "legacy runtime metric values formatted");
  ok(html.includes('aria-label="Czas podtrzymania magazynu energii: 04:35:20"'), "runtime tile accessible label");

  // Removed legacy sections and pills.
  ok(!html.includes("Zasilanie zapasowe"), "backup power pill removed");
  ok(!html.includes("Dostępność sieci"), "grid availability section removed");
  ok(!html.includes('data-role="grid-availability"') && !html.includes('data-role="backup-power"'), "legacy status strip not rendered");
  ok(!html.includes("po-status-strip") && !html.includes("po-meter"), "legacy status strip and progress bars removed");

  // History: diagnostics-style panel with Start/Stop rows and duration clock.
  ok(html.includes("po-panel") && html.includes("po-terminal"), "history uses the diagnostics panel structure");
  ok(!html.includes("po-terminal-prompt") && !html.includes("&gt;_"), "old terminal prompt removed from history header");
  ok(html.includes('data-action="toggle-history"'), "history header is a disclosure button");
  ok(html.includes('data-icon="mdi:history"') && html.includes('aria-hidden="true"'), "history uses the Home Assistant history icon");
  ok(html.includes('data-icon="mdi:chevron-down"'), "history uses a chevron indicator");
  ok(html.includes('aria-expanded="true"') && html.includes('aria-controls="po-history-body"'), "history starts expanded with ARIA state");
  ok(html.includes('<div class="po-panel" data-expanded="true">'), "history panel starts expanded");
  ok(html.includes('id="po-history-body" role="region" aria-labelledby="po-history-title">'), "history body is labelled by its title");
  ok(html.includes('<h3 class="po-panel-heading"><button type="button" class="po-tile-head po-panel-head po-history-toggle"'), "entire history header is a native button using the shared tile-head class");
  ok(html.includes('<span class="po-icon-well"><svg class="po-tile-icon" data-icon="mdi:history"'), "history icon uses the shared round icon well without a history-only class");
  ok(html.includes('<span class="po-tile-name" id="po-history-title">Ostatnie awarie</span>'), "history title reuses the shared tile-name typography");
  ok(!html.includes("po-panel-title") && !html.includes("po-history-icon"), "history header has no separate title or icon variant");
  ok(html.includes("Ostatnie awarie"), "history title rendered");
  equal(count(html, 'class="po-event-key">Start<'), 2, "Start labels per event");
  equal(count(html, 'class="po-event-key">Stop<'), 2, "Stop labels per event");
  ok(!html.includes("Początek") && !html.includes("Koniec"), "old history labels replaced");
  ok(!html.includes(">Czas<") && !html.includes(">Status<"), "old duration/status column labels removed");
  ok(html.includes('class="po-clock po-event-duration"') && html.includes('class="po-clock-label">h<') && html.includes('class="po-clock-label">min<') && html.includes('class="po-clock-label">s<'), "duration clock carries h/min/s unit labels");
  ok(html.includes("po-badge po-badge--finished"), "finished status badge kept");
  ok(html.includes("Zakończona"), "finished badge label PL");
  ok(html.includes('role="list"') && html.includes('role="listitem"'), "history exposes list semantics");

  // Availability: headed shared tile with 50:50 chart/legend body and period-keyed values.
  ok(html.includes('class="po-tile-head po-availability-head"') && html.includes('<h3 class="po-tile-name" id="po-availability-title">Dostępność</h3>'), "availability header reuses the shared tile-head/tile-name construction with a localized title");
  ok(html.includes('<div class="po-tile-head po-availability-head"><span class="po-icon-well"><svg class="po-tile-icon" data-icon="mdi:chart-donut"'), "availability header icon uses the same icon well, classes and MDI icon as the source tile");
  const availabilityInnerHtml = html.match(/<div class="po-availability-body"><div class="po-availability-inner">[\s\S]*?<\/div><\/div><\/div>/)?.[0] || "";
  ok(availabilityInnerHtml.includes('class="po-availability-chart"') && availabilityInnerHtml.includes('class="po-availability-divider" aria-hidden="true"') && availabilityInnerHtml.includes('class="po-availability-legend" role="list"') && availabilityInnerHtml.indexOf('class="po-availability-chart"') < availabilityInnerHtml.indexOf('class="po-availability-divider"') && availabilityInnerHtml.indexOf('class="po-availability-divider"') < availabilityInnerHtml.indexOf('class="po-availability-legend"'), "availability body has an inner wrapper containing chart, divider and legend in order");
  equal(count(html, 'class="po-availability-item '), 3, "three availability legend rows rendered");
  equal(count(html, 'class="po-ring '), 3, "three concentric availability rings rendered");
  equal(count(html, 'class="po-ring-track"'), 3, "each availability ring has a track circle");
  equal(count(html, 'class="po-ring-arc'), 3, "each available period has its own arc");
  ok(html.includes('class="po-availability-chart" aria-hidden="true"><svg class="po-availability-rings" viewBox="0 0 120 120" aria-hidden="true" focusable="false">'), "availability SVG chart is decorative and hidden from assistive technology");
  ok(html.includes('class="po-availability-legend" role="list"'), "availability legend exposes text rows as a list");
  ok(html.includes('data-period="today"') && html.includes('data-period="month"') && html.includes('data-period="year"'), "all availability periods rendered");
  ok(html.includes(">Dzisiaj (") && html.includes(">Grudzień (") && html.includes(">2026 ("), "dynamic period names rendered once inside the merged captions");
  equal(count(html, 'tabindex="0"'), 3, "legend rows are focusable for keyboard period highlighting");
  ok(html.includes('<span class="po-availability-caption">Dzisiaj (1 awaria)</span>') && html.includes('<span class="po-availability-caption">Grudzień (3 awarie)</span>') && html.includes('<span class="po-availability-caption">2026 (6 awarii)</span>'), "each availability row renders one localized period-and-count caption");
  ok(!html.includes("po-availability-count") && !html.includes("po-availability-label"), "availability captions render no separate period label or count line");
  ok(!html.includes(">Ten miesiąc<") && !html.includes(">Ten rok<"), "old month/year captions removed");
  ok(!html.includes("po-period-summary") && !html.includes("po-status-dot"), "availability panel renders no extra captions or status dots");

  // Statistics: three tiles with icon-well headers and duration-only last caption.
  equal(count(html, 'class="po-stat po-stat--'), 3, "three statistics tiles rendered");
  const statArticles = html.match(/<(?:article|button) class="po-stat po-stat--[^"]+"[\s\S]*?<\/(?:article|button)>/g) || [];
  equal(statArticles.length, 3, "three independent statistics tiles rendered");
  ok(statArticles.every((article) => /class="po-tile-head"><span class="po-icon-well"><svg class="po-tile-icon" data-icon="[^"]+"/.test(article)), "each statistics header reuses the shared tile-head and round icon well without a statistics variant");
  equal(statArticles.map((article) => (article.match(/class="po-icon-well"><svg[^>]*data-icon="([^"]+)"/) || [])[1]), ["mdi:calendar-clock", "mdi:timer-outline", "mdi:counter"], "statistics tiles use three distinct semantic MDI icons in shared headers");
  ok(!html.includes("po-stat-icon"), "statistics headers have no separate icon-well variant");
  ok(!html.includes("Ostatnia awaria") && !html.includes("Średni czas awarii") && !html.includes("Łącznie awarii"), "old statistics labels removed");
  ok(!html.includes("Na podstawie 5 zakończonych awarii"), "finished outage basis text removed");
  ok(!html.includes("Łączny czas"), "total time label removed");
  ok(html.includes('<span class="po-stat-date">30.12.2026</span><span class="po-stat-times"><span class="po-stat-time po-stat-time--start">13:00:05</span><span class="po-stat-time-sep" aria-hidden="true">·</span><span class="po-stat-time po-stat-time--end">13:00:20</span></span>'), "last outage renders date with start and actual end time separated by a middle dot");
  ok(html.includes('<span class="po-stat-number">6</span><span class="po-stat-unit">awarii</span>'), "total count reads 6 awarii");
  ok(html.includes('<span class="po-stat-total-time">(01:07:52)</span>'), "total time rendered as compact parenthesised caption");
  const lastArticle = (html.match(/<article class="po-stat po-stat--last"[\s\S]*?<\/article>/) || [""])[0];
  ok(lastArticle.includes('<span class="po-stat-sub">00:00:15</span>'), "last outage shows only its duration caption");
  ok(!lastArticle.includes("1 awaria"), "last outage section no longer renders the redundant count text");
  const averageArticle = (html.match(/<button class="po-stat po-stat--average"[\s\S]*?<\/button>/) || [""])[0];
  ok(averageArticle.includes('type="button" data-action="open-average" aria-haspopup="dialog" aria-controls="po-average-dialog" aria-label="Średnio: 00:04:05 — otwórz historię zmian"'), "average tile is a native button opening the dialog with a localized accessible name");
  ok(averageArticle.includes('data-state="ok" data-points="3" data-window="5" data-sample-count="3" data-latest="00:04:05"'), "average chart exposes its completed event count, window and latest rolling value");
  ok(averageArticle.includes('class="po-stat-average-chartwrap" role="img" aria-label="Średnia krocząca czasu trwania awarii (3 zakończonych awarii). Ostatnia średnia: 00:04:05."'), "average chart has a time-only accessible label");
  ok(averageArticle.includes('<svg class="po-stat-average-chart" viewBox="0 0 100 40" preserveAspectRatio="none" aria-hidden="true" focusable="false">'), "average chart uses the Halcyon SensorCard 100×40 viewBox");
  ok(averageArticle.includes('<path class="po-stat-average-area" d="M0.00 33.00 L50.00 3.00 L100.00 17.38 L100 40 L0 40 Z"/>') && averageArticle.includes('<path class="po-stat-average-line" d="M0.00 33.00 L50.00 3.00 L100.00 17.38" vector-effect="non-scaling-stroke"/>'), "average chart draws the rolling average line and faint area with non-scaling stroke");
  ok(averageArticle.includes("00:04:05") && !averageArticle.includes("°C") && !averageArticle.includes("po-stat-clock"), "average tile replaces the dominant clock with the time chart without temperature units");
  ok(!html.includes("po-stat--total\" data-stat=\"total\" style"), "total tile is not stretched inline");
  ok(!html.includes("Awarie:") && !html.includes("godz.") && !html.includes("sek."), "verbose availability captions removed");
  ok(!html.includes('<h3 class="po-section-title"'), "obsolete standalone section headings remain removed");
  ok(html.includes('aria-label="Statystyki awarii"') && html.includes('aria-labelledby="po-availability-title"'), "panels expose accessible names, with the availability header as its label");
  ok(html.includes('class="po-availability"') && html.includes('class="po-stats"'), "unified availability and statistics panels rendered");
  ok(html.includes('class="po-availability-number">99,98</span><span class="po-availability-unit">%</span>'), "percentage value and unit rendered separately");
  ok(!html.includes("undefined") && !html.includes("NaN") && !html.includes("[object Object]"), "no rendering artefacts");

  // Dynamic period names follow the injected calendar.
  const march = viewFor(makeHass(), {}, "2026-03-15T10:00:00Z");
  equal(march.vm.availability.periods.map((p) => p.label), ["Dzisiaj", "Marzec", "2026"], "month label follows current date");
  const january = viewFor(makeHass(), {}, "2027-01-02T10:00:00Z");
  equal(january.vm.availability.periods.map((p) => p.label), ["Dzisiaj", "Styczeń", "2027"], "month and year labels follow current date");
}

// ---------------------------------------------------------------------------
// Scenario: live outage on battery storage (PL and EN)
// ---------------------------------------------------------------------------
{
  const ongoingEvent = {
    id: "evt-ongoing", start: "2026-12-31T10:22:55+01:00", end: null,
    start_local: "2026-12-31 10:22:55", end_local: "", duration_seconds: 125,
    duration_hms: "2 min 5 sek.", status: "ongoing", status_label: "trwająca", start_source: "live", end_source: "", note: "",
  };
  const states = {
    "sensor.power_outages_power_source": state("battery", {
      options: ["grid", "battery", "unknown"], device_class: "enum",
      grid_entity: "binary_sensor.synthetic_grid", grid_state: "off",
      backup_entity: "binary_sensor.synthetic_backup", backup_state: "on",
    }),
    "sensor.power_outages_status": state("ongoing"),
    "binary_sensor.power_outages_ongoing": state("on", { duration_seconds: 125, duration_hms: "2 min 5 sek.", started_at: ongoingEvent.start }),
    "binary_sensor.power_outages_backup_power": state("on", { entity_id: "binary_sensor.synthetic_backup", state: "on" }),
    "binary_sensor.power_outages_grid_available": state("off", { entity_id: "binary_sensor.synthetic_grid", state: "off" }),
    "sensor.power_outages_current_duration": state("125", { hms: "2 min 5 sek." }),
    "sensor.power_outages_last_start": state(ongoingEvent.start),
    "sensor.power_outages_last_end": state("unknown"),
    "sensor.power_outages_last_duration": state("125", { hms: "2 min 5 sek.", status: "ongoing" }),
    "sensor.power_outages_battery_runtime": state("12180", { source: "runtime_entity", status: "ok", estimate: false, runtime_entity: "sensor.synthetic_house_runtime" }),
    "sensor.power_outages_history": state("7", {
      total_events: 7, events: [ongoingEvent, ...EVENTS], last_events: [ongoingEvent, ...EVENTS], ongoing: true,
      last_status_code: "ongoing", last_seconds: 125, last_start: ongoingEvent.start, last_end: null,
      total_seconds: 4197, avg_seconds: 678, finished_count: 5,
    }),
    "sensor.power_outages_count_today": state("2"),
    "sensor.power_outages_count_total": state("7"),
    "sensor.power_outages_time_total": state("4197", { hms: "1 godz. 9 min 57 sek." }),
    "sensor.power_outages_uptime_today": state("98.60", { uptime_text: "98,60%", outage_seconds: 140, count: 2, warnings: [] }),
  };
  const pl = viewFor(makeHass(states), { history_limit: 2 });
  equal(pl.vm.pill, { label: "Praca z magazynu energii", tone: "battery" }, "battery pill PL");
  equal(pl.vm.source.label, "Magazyn energii", "battery source PL");
  equal(pl.vm.source.active, true, "battery source tile highlighted");
  equal(pl.vm.status.key, "ongoing", "ongoing status detected");
  equal(pl.vm.status.label, "Trwa", "ongoing label PL");
  equal(pl.vm.status.active, true, "outage tile highlighted during outage");
  equal(pl.vm.status.sub, "Czas trwania: 00:02:05", "live duration HH:MM:SS PL");
  equal(pl.vm.runtime.tag, "", "no estimate tag for an existing runtime sensor");
  equal(pl.vm.runtime.text, "03:23:00", "runtime from existing sensor");
  equal(pl.vm.runtime.source, "runtime_entity", "runtime source reported");
  equal(pl.vm.stats[0].sub, "00:02:05", "last outage ongoing caption shows duration only");
  equal(pl.vm.stats[0].ongoing, true, "ongoing last outage marked active");
  equal(pl.vm.stats[0].state, "ongoing", "ongoing last outage state");
  equal(pl.vm.stats[0].startTime, "10:22:55", "ongoing last outage start time");
  equal(pl.vm.stats[0].endTime, "", "ongoing outage never invents an end time");
  equal(pl.vm.stats[1].chart.count, 3, "ongoing outage is excluded from the rolling average chart");
  equal(pl.vm.stats[1].chart.values, [120, 360, 245], "rolling average uses only completed events during an active outage");
  ok(pl.html.includes('class="po-stat po-stat--last" data-stat="last" data-state="ongoing" data-active="true"'), "ongoing last outage rendered as active state");
  const activeLastArticle = (pl.html.match(/<article class="po-stat po-stat--last"[\s\S]*?<\/article>/) || [""])[0];
  ok(activeLastArticle.includes('<span class="po-stat-times"><span class="po-stat-time po-stat-time--start">10:22:55</span><span class="po-stat-time-sep" aria-hidden="true">·</span><span class="po-badge po-badge--ongoing po-stat-state"><span class="po-badge-dot" aria-hidden="true"></span>Trwa</span></span>'), "active Last tile shows start time and explicit ongoing state instead of a fake end time");
  ok(!activeLastArticle.includes("po-stat-time--end"), "active Last tile renders no end-time slot");
  equal(pl.vm.stats[2].count, { number: "7", unit: "awarii" }, "total plural form during outage");
  equal(pl.vm.stats[2].sub, "(01:09:57)", "active outage total caption in HH:MM:SS");
  equal(pl.vm.availability.periods[0].tone, "warn", "uptime below 99% uses warning tone");
  equal(pl.vm.availability.periods[0].summary, "2 awarie (00:02:20)", "uses outage seconds attribute in compact caption");
  equal(pl.vm.availability.periods[0].captionText, "Dzisiaj (2 awarie)", "active outage period caption matches uptime attributes");
  equal(pl.vm.history.rows[0].statusLabel, "Trwa", "ongoing badge PL");
  equal(pl.vm.history.rows[0].stop, "Trwa", "ongoing stop value");
  equal(pl.vm.history.rows[0].duration, "00:02:05", "ongoing duration HH:MM:SS");
  ok(pl.html.includes('data-role="power-source" data-state="battery" data-active="true"'), "source tile marked active");
  ok(pl.html.includes('data-role="outage-status" data-state="ongoing" data-active="true"'), "status tile marked active");
  ok(pl.html.includes('data-role="battery-runtime" data-state="ok" data-active="true" data-available="true" data-source="runtime_entity"'), "runtime tile active with external source");
  ok(pl.html.includes('data-estimate="false"'), "existing runtime sensor is not marked as an estimate");
  equal(count(pl.html, 'class="po-tile '), 3, "three tiles carry active state during outage");
  equal(count(pl.html, "po-tile--active"), 3, "source, outage and runtime tiles highlighted");
  ok(pl.html.includes("po-badge po-badge--ongoing"), "ongoing badge class");
  ok(pl.html.includes('data-layout-order="power_source outage_status battery_runtime history availability statistics"'), "default layout order rendered");

  const en = viewFor(makeHass(states, { language: "en" }), { title: "", history_limit: 2 });
  equal(en.vm.title, "Power outages", "default English title");
  equal(en.vm.pill, { label: "Running on battery", tone: "battery" }, "battery pill EN");
  equal(en.vm.source.label, "Battery", "battery source EN");
  equal(en.vm.status.label, "Ongoing", "ongoing label EN");
  equal(en.vm.status.sub, "Duration: 00:02:05", "live duration EN");
  equal(en.vm.history.rows[0].statusLabel, "Ongoing", "ongoing badge EN");
  equal(en.vm.history.rows[0].start, "31/12/2026, 10:22:55", "English date and time format");
  equal(en.vm.stats[2].count, { number: "7", unit: "outages" }, "EN total count form");
  equal(en.vm.availability.periods.map((p) => p.label), ["Today", "December", "2026"], "dynamic period names EN");
  equal(en.vm.availability.periods[0].captionText, "Today (2 outages)", "EN availability caption uses plural form");
  equal(en.vm.stats[0].sub, "00:02:05", "EN last outage caption shows only duration");
  const forcedPl = viewFor(makeHass(states, { language: "en" }), { language: "pl" });
  equal(forcedPl.vm.language, "pl", "explicit card language overrides hass");
  equal(forcedPl.vm.source.label, "Magazyn energii", "forced Polish label");
}

// ---------------------------------------------------------------------------
// Scenario: unavailable sensors and archive warnings
// ---------------------------------------------------------------------------
{
  const states = {
    "sensor.power_outages_uptime_today": state("unavailable", { error: "No valid events in archive; refusing to report 100% uptime", warnings: ["Pominięto 2 błędnych rekordów archiwum."], invalid_events: 2 }),
    "sensor.power_outages_uptime_month": state("unavailable", { error: "No valid events in archive; refusing to report 100% uptime", warnings: ["Pominięto 2 błędnych rekordów archiwum."] }),
    "sensor.power_outages_uptime_year": state("unavailable", { error: "No valid events in archive; refusing to report 100% uptime", warnings: ["Pominięto 2 błędnych rekordów archiwum."] }),
    "sensor.power_outages_time_today": state("unavailable"),
    "sensor.power_outages_time_month": state("unavailable"),
    "sensor.power_outages_time_year": state("unavailable"),
    "sensor.power_outages_count_today": state("2"),
    "sensor.power_outages_count_month": state("2"),
    "sensor.power_outages_count_year": state("2"),
    "sensor.power_outages_status": state("unavailable"),
    "binary_sensor.power_outages_ongoing": state("unavailable"),
    "sensor.power_outages_history": state("unavailable"),
    "sensor.power_outages_last_start": state("unavailable"),
    "sensor.power_outages_last_end": state("unavailable"),
    "sensor.power_outages_last_duration": state("unavailable"),
    "sensor.power_outages_average_duration": state("unavailable"),
    "sensor.power_outages_count_total": state("unavailable"),
    "sensor.power_outages_time_total": state("unavailable"),
    "sensor.power_outages_battery_runtime": state("unavailable", { source: "estimate", status: "unavailable", estimate: true }),
    "sensor.power_outages_power_source": state("unavailable", {
      grid_entity: "binary_sensor.synthetic_grid", grid_state: "unavailable",
      backup_entity: "binary_sensor.synthetic_backup", backup_state: "unavailable",
    }),
    "binary_sensor.power_outages_backup_power": state("unavailable", { entity_id: "binary_sensor.synthetic_backup", state: "unavailable" }),
    "binary_sensor.power_outages_grid_available": state("unavailable", { entity_id: "binary_sensor.synthetic_grid", state: "unavailable" }),
  };
  const { vm: model, html } = viewFor(makeHass(states), {});
  equal(model.pill, { label: "Brak danych o zasilaniu", tone: "neutral" }, "unknown source pill");
  equal(model.source.label, "Nieznane", "unknown source when power source unavailable");
  equal(model.source.active, false, "unknown source does not highlight");
  equal(model.status.key, "unknown", "unknown outage status");
  equal(model.status.label, "Brak danych", "unknown status label");
  equal(model.status.active, false, "unknown status does not highlight");
  equal(model.runtime.available, false, "runtime unavailable without data");
  equal(model.runtime.message, "Brak danych", "runtime no-data message");
  equal(model.runtime.text, "—", "runtime shows a dash");
  equal(model.runtime.parts, null, "no invented clock parts");
  equal(model.stats[0].empty, true, "no invented last outage");
  equal(model.stats[0].sub, "Brak danych", "unavailable last outage does not claim empty archive");
  equal(model.stats[1].empty, true, "no invented average");
  equal(model.stats[1].text, "—", "average shows a dash");
  equal(model.stats[1].sub, "Brak danych", "unavailable average does not claim no finished outages");
  equal(model.stats[1].chart.sufficient, false, "unavailable history yields no rolling chart");
  equal(model.stats[1].chart.values, [], "unavailable history invents no chart points");
  equal(model.stats[1].chart.path, "", "unavailable history draws no chart line");
  equal(model.stats[2].empty, true, "no invented total");
  equal(model.stats[2].count.number, "—", "total count shows a dash");
  equal(model.stats[2].totalText, "—", "total time shows a dash");
  equal(model.availability.periods[0].pctText, "—", "no invented uptime");
  equal(model.availability.periods[0].tone, "neutral", "unavailable availability tone");
  equal(model.availability.periods[0].summary, "2 awarie", "unavailable period keeps compact count without invented duration");
  equal(model.availability.periods[0].captionText, "Dzisiaj (2 awarie)", "unavailable period still labels its known outage count");
  ok(model.availability.notes.some((note) => note.includes("Dane dostępności niedostępne: No valid events")), "error surfaced");
  ok(model.availability.notes.some((note) => note.includes("Pominięto 2 błędnych rekordów")), "warning surfaced once");
  equal(model.history.emptyText, "Brak danych", "history unavailable message");
  equal(model.history.rows.length, 0, "no invented events");
  ok(html.includes("po-notes") && html.includes("Brak danych"), "notes and empty state rendered");
  ok(html.includes('class="po-runtime-empty">—</span>'), "runtime empty value rendered");
  ok(html.includes("Brak danych o zasilaniu"), "unknown source pill text rendered");
  ok(!html.includes("po-tile--active"), "no tile highlighted without reliable data");
  ok(!html.includes("undefined") && !html.includes("NaN"), "unavailable state has no artefacts");
}

// ---------------------------------------------------------------------------
// Scenario: empty archive, no events yet
// ---------------------------------------------------------------------------
{
  const states = {
    "sensor.power_outages_last_start": state("unknown"),
    "sensor.power_outages_last_end": state("unknown"),
    "sensor.power_outages_last_duration": state("unknown"),
    "sensor.power_outages_count_today": state("0"),
    "sensor.power_outages_count_month": state("0"),
    "sensor.power_outages_count_year": state("0"),
    "sensor.power_outages_count_total": state("0"),
    "sensor.power_outages_time_today": state("0", { hms: "0 sek." }),
    "sensor.power_outages_time_month": state("0", { hms: "0 sek." }),
    "sensor.power_outages_time_year": state("0", { hms: "0 sek." }),
    "sensor.power_outages_time_total": state("0", { hms: "0 sek." }),
    "sensor.power_outages_average_duration": state("unknown", { sample_size: 0 }),
    "sensor.power_outages_uptime_today": state("100.0", { uptime_text: "100,00%", outage_seconds: 0, count: 0, warnings: [] }),
    "sensor.power_outages_uptime_month": state("100.0", { uptime_text: "100,00%", outage_seconds: 0, count: 0, warnings: [] }),
    "sensor.power_outages_uptime_year": state("100.0", { uptime_text: "100,00%", outage_seconds: 0, count: 0, warnings: [] }),
    "sensor.power_outages_history": state("0", {
      total_events: 0, events: [], last_events: [], ongoing: false, last_status_code: "none", last_status: "brak",
      last_start: null, last_end: null, last_seconds: null, total_seconds: 0, avg_seconds: null, finished_count: 0,
      uptime: { available: true, warnings: [] },
    }),
  };
  const { vm: model, html } = viewFor(makeHass(states), {});
  equal(model.stats[0].empty, true, "no last outage placeholder");
  equal(model.stats[0].sub, "0 awarii", "empty archive last caption uses compact zero format");
  equal(model.stats[1].empty, true, "no average when nothing closed");
  equal(model.stats[1].text, "—", "average shows a dash");
  equal(model.stats[1].sub, "Za mało zakończonych awarii, aby pokazać trend", "empty archive explains that chart data is insufficient");
  equal(model.stats[1].chart.sufficient, false, "empty archive has no average chart");
  equal(model.stats[1].chart.values, [], "empty archive invents no average points");
  equal(model.stats[1].chart.path, "", "empty archive draws no average line");
  ok(html.includes('<button class="po-stat po-stat--average" type="button" data-action="open-average" aria-haspopup="dialog" aria-controls="po-average-dialog"') && html.includes('<span class="po-stat-average-empty"><span class="po-stat-empty">—</span><span class="po-stat-sub">Za mało zakończonych awarii, aby pokazać trend</span></span></button>') && !html.includes("po-stat-average-chart"), "empty average stays a clickable dialog trigger with the existing dash state, insufficient-data message and no chart line");
  equal(model.stats[2].count, { number: "0", unit: "awarii" }, "zero total with plural form");
  equal(model.stats[2].totalText, "00:00:00", "zero total data remains in the model");
  equal(model.stats[2].sub, "", "zero total caption hides the duration");
  equal(model.stats[2].empty, false, "zero outages is real data");
  equal(model.availability.periods.map((p) => p.summary), ["0 awarii", "0 awarii", "0 awarii"], "zero-outage availability captions omit durations");
  equal(model.availability.periods.map((p) => p.captionText), ["Dzisiaj (0 awarii)", "Grudzień (0 awarii)", "2026 (0 awarii)"], "zero-outage availability captions show localized zero counts");
  ok(!html.includes("po-stat-total-time") && !html.includes("00:00:00"), "zero outages render no total duration caption");
  equal(model.availability.periods.map((p) => p.pctText), ["100,00%", "100,00%", "100,00%"], "full availability values");
  equal(model.history.rows.length, 0, "no history rows");
  equal(model.history.emptyText, "Brak zarejestrowanych awarii", "empty history message");
  ok(html.includes("po-badge") === false, "no status badge without events");
  ok(html.includes('<p class="po-empty">Brak zarejestrowanych awarii</p>'), "empty history placeholder rendered");
  ok(!html.includes("undefined") && !html.includes("NaN"), "empty archive has no artefacts");
}

// ---------------------------------------------------------------------------
// Runtime tile: external sensor, estimate, no load, missing data
// ---------------------------------------------------------------------------
{
  const estimate = viewFor(makeHass(), {}, NOW).vm.runtime;
  equal(estimate.source, "estimate", "estimate source");
  equal(estimate.tag, "", "estimate tag removed in PL too");
  equal(estimate.text, "04:35:20", "estimate formatted as HH:MM:SS");

  const external = viewFor(makeHass({
    "sensor.power_outages_battery_runtime": state("2880", { source: "runtime_entity", status: "ok", estimate: false }),
  }), {}, NOW).vm.runtime;
  equal(external.source, "runtime_entity", "external runtime sensor source");
  equal(external.tag, "", "no estimate tag for existing sensor");
  equal(external.text, "00:48:00", "external runtime HH:MM:SS");

  const noLoad = viewFor(makeHass({
    "sensor.power_outages_battery_runtime": state("unknown", { source: "estimate", status: "no_load", estimate: true }),
  }), {}, NOW);
  equal(noLoad.vm.runtime.available, false, "zero load is not available");
  equal(noLoad.vm.runtime.state, "no_load", "zero load status kept");
  equal(noLoad.vm.runtime.message, "Brak obciążenia", "zero load message PL");
  equal(noLoad.vm.runtime.text, "—", "zero load shows a dash");
  ok(noLoad.html.includes('data-role="battery-runtime" data-state="no_load" data-active="false" data-available="false" data-source="estimate"'), "runtime tile inactive on zero load");
  ok(noLoad.html.includes(">Brak obciążenia<"), "zero load message rendered");
  ok(!noLoad.html.includes("po-tile--active"), "no highlighted tile without load");

  const noLoadEn = viewFor(makeHass({
    "sensor.power_outages_battery_runtime": state("unknown", { source: "estimate", status: "no_load", estimate: true }),
  }, { language: "en" }), {}, NOW);
  equal(noLoadEn.vm.runtime.message, "No load", "zero load message EN");

  const missing = viewFor(makeHass({ "sensor.power_outages_battery_runtime": null }), {}, NOW);
  equal(missing.vm.runtime.available, false, "missing runtime entity is unavailable");
  equal(missing.vm.runtime.state, "missing", "missing runtime entity state");
  equal(missing.vm.runtime.message, "Brak danych", "missing runtime message");
  ok(missing.html.includes('data-role="battery-runtime" data-state="missing" data-active="false" data-available="false" data-source="none"'), "runtime tile marked missing");

  const invalid = viewFor(makeHass({
    "sensor.power_outages_battery_runtime": state("2880", { source: "runtime_entity", status: "invalid_unit", estimate: false }),
  }), {}, NOW);
  equal(invalid.vm.runtime.available, false, "invalid status is not trusted");
  equal(invalid.vm.runtime.message, "Brak danych", "invalid runtime shows no data");

  const unknown = viewFor(makeHass({
    "sensor.power_outages_battery_runtime": state("unknown", { source: "estimate", status: "unavailable", estimate: true }),
  }), {}, NOW);
  equal(unknown.vm.runtime.available, false, "unknown state unavailable");
  equal(unknown.vm.runtime.message, "Brak danych", "unknown state message");

  const zero = viewFor(makeHass({
    "sensor.power_outages_battery_runtime": runtimeState("0", { estimate: true }),
  }), {}, NOW).vm.runtime;
  equal(zero.available, true, "zero seconds is a real value");
  equal(zero.text, "00:00:00", "zero runtime formatted as HH:MM:SS");

  const numericWithoutStatus = viewFor(makeHass({
    "sensor.power_outages_battery_runtime": state("3600", {}),
  }), {}, NOW).vm.runtime;
  equal(numericWithoutStatus.available, true, "numeric runtime without status attribute is accepted");
  equal(numericWithoutStatus.text, "01:00:00", "numeric runtime formatted");

  const notConfigured = viewFor(makeHass({
    "sensor.power_outages_battery_runtime": state("unknown", { source: "none", status: "not_configured", estimate: false }),
  }), {}, NOW).vm.runtime;
  equal(notConfigured.available, false, "unconfigured runtime is unavailable");
  equal(notConfigured.message, "Brak danych", "unconfigured runtime message");
}

// ---------------------------------------------------------------------------
// Missing integration and escaping
// ---------------------------------------------------------------------------
{
  const missing = viewFor({ language: "pl", states: {} }, { title: "Moja karta" });
  ok(!missing.vm.found, "missing integration detected");
  ok(missing.html.includes("Nie znaleziono encji integracji Power Outages"), "missing integration explanation PL");
  ok(missing.html.includes("Moja karta"), "title still rendered");
  ok(missing.html.includes('class="po-card"'), "empty card uses card shell");
  ok(!missing.html.includes("po-runtime-tile") && !missing.html.includes("po-tile"), "no invented tiles without integration");

  const escaping = viewFor(makeHass({
    "sensor.power_outages_power_source": state("grid", { grid_state: "on" }),
    "sensor.power_outages_history": state("1", {
      total_events: 1,
      events: [{ id: "<script>", start: "2026-12-30T13:00:05+01:00", end: "2026-12-30T13:00:20+01:00", duration_seconds: 15, status: "finished" }],
    }),
  }), { title: "<b>x</b>" });
  ok(escaping.html.includes("&lt;b&gt;x&lt;/b&gt;"), "title escaped");
  ok(escaping.html.includes('data-event-id="&lt;script&gt;"'), "event id escaped");
  ok(!escaping.html.includes("<script>"), "no raw script tag injected");

  const hidden = viewFor(makeHass(), { show_history: false });
  ok(!hidden.html.includes("po-history"), "history can be hidden");
  ok(hidden.html.includes("po-availability") && hidden.html.includes("po-stats"), "other sections remain visible");
}

// ---------------------------------------------------------------------------
// Card and editor classes (minimal DOM stub)
// ---------------------------------------------------------------------------
{
  const hass = makeHass();
  const card = new I.PowerOutagesCard();
  ok(card instanceof FakeElement, "card extends HTMLElement");
  throws(() => card.setConfig(null), /must be an object/, "card rejects invalid config");
  card.setConfig({ title: "Karta testowa", language: "pl", history_limit: 3 });
  equal(card.getConfig().title, "Karta testowa", "getConfig returns normalized config");
  card.getConfig().title = "mutated";
  equal(card.getConfig().title, "Karta testowa", "getConfig returns a copy");
  equal(card.getCardSize(), 6, "card size before first render");
  card.hass = hass;
  ok(card.shadowRoot.innerHTML.startsWith("<style>"), "shadow root contains styles");
  ok(card.shadowRoot.innerHTML.includes("Karta testowa"), "shadow root renders configured title");
  ok(card.shadowRoot.innerHTML.includes("po-card"), "shadow root renders ha-card");
  ok(card.shadowRoot.innerHTML.includes("Czas podtrzymania"), "shadow root renders runtime tile");
  ok(card.getCardSize() >= 8, "card size after render");
  equal(card.getGridOptions().columns, 12, "grid options for sections dashboards");
  const firstRender = card.shadowRoot.innerHTML;
  card.hass = hass;
  ok(card.shadowRoot.innerHTML === firstRender, "unchanged hass does not rebuild markup");
  const changed = makeHass({ "sensor.power_outages_power_source": state("battery", { grid_state: "off" }) });
  card.hass = changed;
  ok(card.shadowRoot.innerHTML.includes("Magazyn energii"), "hass updates re-render changed state");
  ok(card.shadowRoot.innerHTML.includes("Praca z magazynu energii"), "pill follows changed source");
  const runtimeChanged = makeHass({ "sensor.power_outages_battery_runtime": runtimeState("7200") });
  card.hass = runtimeChanged;
  ok(card.shadowRoot.innerHTML.includes(">02<") && card.shadowRoot.innerHTML.includes(">00<"), "runtime tile follows runtime sensor changes");
  card.setConfig({ title: "Nowy tytuł" });
  ok(card.shadowRoot.innerHTML.includes("Nowy tytuł"), "setConfig re-renders when hass present");
  const stub = I.PowerOutagesCard.getStubConfig(hass);
  equal(stub.type, "custom:power-outages-card", "stub config type");
  equal(stub.history_limit, 5, "stub config defaults");
  ok(I.PowerOutagesCard.version === pkg.version, "static version getter");
  ok(typeof I.PowerOutagesCard.getConfigElement === "function", "getConfigElement available");

  context.document = { createElement: () => new I.PowerOutagesCardEditor() };
  const element = I.PowerOutagesCard.getConfigElement();
  ok(element instanceof I.PowerOutagesCardEditor, "getConfigElement creates the visual editor");
  const editor = new I.PowerOutagesCardEditor();
  editor.setConfig({ title: "Edycja", history_limit: 7, entities: { history: "sensor.custom_history" } });
  editor.hass = hass;
  ok(editor.shadowRoot.innerHTML.includes("po-editor"), "editor renders form");
  ok(editor.shadowRoot.innerHTML.includes('data-key="title"'), "editor has title input");
  ok(editor.shadowRoot.innerHTML.includes('data-key="history_limit"'), "editor has history limit input");
  ok(editor.shadowRoot.innerHTML.includes('data-layout-visible="history"') && editor.shadowRoot.innerHTML.includes('data-action="toggle-layout-visibility"'), "editor has history visibility button");
  ok(editor.shadowRoot.innerHTML.includes('value="sensor.custom_history"') === false, "entity overrides stay YAML-edited");
  equal(editor.getConfig().entities.history, "sensor.custom_history", "editor keeps entity overrides when configured");
  editor._onChange({ currentTarget: { dataset: { key: "title" }, type: "text", value: "Nowa nazwa" } });
  ok(editor.lastEvent && editor.lastEvent.type === "config-changed", "editor dispatches config-changed");
  equal(editor.lastEvent.detail.config.title, "Nowa nazwa", "editor event carries new title");
  ok(editor.lastEvent.bubbles && editor.lastEvent.composed, "config-changed event bubbles and crosses shadow DOM");
  editor._onChange({ currentTarget: { dataset: { key: "history_limit" }, type: "number", value: "999" } });
  equal(editor.lastEvent.detail.config.history_limit, 25, "editor clamps history limit");
  editor._onChange({ currentTarget: { dataset: { key: "show_history" }, type: "checkbox", checked: false } });
  equal(editor.lastEvent.detail.config.show_history, false, "editor toggles history");
  editor._onChange({ currentTarget: { dataset: { key: "compact" }, type: "checkbox", checked: true } });
  equal(editor.lastEvent.detail.config.compact, true, "editor toggles compact");
  editor._onChange({ currentTarget: { dataset: { key: "language" }, type: "select", value: "en" } });
  equal(editor.lastEvent.detail.config.language, "en", "editor changes language");
  equal(editor.lastEvent.detail.config.entities.history, "sensor.custom_history", "editor preserves entities");
  ok(editor.lastEvent.detail.config.type === "custom:power-outages-card", "editor event keeps card type");
}

// ---------------------------------------------------------------------------
// Stylesheet contract: strict Halcyon integration, HA fallbacks, responsive layout
// ---------------------------------------------------------------------------
ok(css.includes("container-type: inline-size") && css.includes("container-name: po-card"), "card is a local query container");
ok(css.includes("container-name: po-tile") && css.includes("container-name: po-editor"), "tiles and editor are local query containers");
ok(css.includes("zoom: var(--halcyon-zoom, 1)"), "Halcyon zoom has neutral fallback");
ok(/@container\s+po-card\b/.test(css) && /@container\s+po-tile\b/.test(css) && /@container\s+po-editor\b/.test(css), "layout responds to local container queries");
ok(css.includes(".po-layout") && !css.includes(".po-col"), "configurable layout grid replaces the old fixed hero wrapper");
ok(/\.po-layout\s*\{[^}]*grid-template-columns:\s*repeat\(2,\s*minmax\(0,\s*1fr\)\)/.test(css), "layout grid pairs the source and outage tiles");
ok(!css.includes(".po-hero") && !css.includes(".po-runtime-tag"), "legacy fixed hero wrapper and estimate tag styles removed");
ok(/\.po-availability-inner\s*\{[^}]*--po-availability-divider-width:\s*max\(1px,\s*var\(--po-border-width\)\)[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\)\s+var\(--po-availability-divider-width\)\s+minmax\(0,\s*1fr\)/.test(css) && /\.po-availability-divider\s*\{[^}]*width:\s*var\(--po-availability-divider-width\)[^}]*background:\s*var\(--po-line-soft\)/.test(css), "availability inner wrapper splits chart and legend 50:50 with a subtle always-visible vertical divider token");
ok(/\.po-tile--source \.po-tile-head,[\s\S]*?\.po-tile--status \.po-tile-head,[\s\S]*?\.po-stat \.po-tile-head,[\s\S]*?\.po-availability-head\s*\{[^}]*gap:\s*calc\(10px \* var\(--halcyon-gap,\s*1\)\)[^}]*align-items:\s*center/.test(css) && /\.po-availability-head\s*\{[^}]*padding:\s*calc\(10px \* var\(--halcyon-pad,\s*1\)\) calc\(12px \* var\(--halcyon-pad,\s*1\)\)/.test(css) && !css.includes(".po-availability-head .po-panel-title"), "availability header reuses the shared tile-head/icon-well typography, gap and source-tile padding with no bespoke title override");
ok(/\.po-stats\s*\{[^}]*grid-template-columns:\s*repeat\(2,\s*minmax\(0,\s*1fr\)\)/.test(css) && /\.po-stats\s*\{[^}]*gap:\s*var\(--po-gap\)/.test(css) && !css.includes(".po-stat--total") && !/\.po-stats\s*\{[^}]*repeat\(3/.test(css) && !css.includes("grid-template-columns: repeat(3, 1fr)"), "statistics uses an explicit two-column grid with three equal tiles and no full-width total span");
ok(/\.po-layout\s*\{[^}]*gap:\s*var\(--po-gap\)/.test(css) && !/\.po-layout\s*\{[^}]*(?:column-gap|row-gap)/.test(css) && !/\.po-stats\s*\{[^}]*(?:column-gap|row-gap)/.test(css) && !/\.po-card--compact \.po-content\s*\{[^}]*gap/.test(css) && !css.includes("--po-tile-gap"), "all main tiles and the statistics grid share the single --po-gap layout token without extra per-section gaps");
ok(/\.po-stat-average-chartwrap\s*\{[^}]*grid-row:\s*2 \/ -1/.test(css) && /\.po-stat-average-area\s*\{[^}]*fill:\s*color-mix\(in srgb,\s*var\(--po-accent\) 18%,\s*transparent\)/.test(css) && /\.po-stat-average-line\s*\{[^}]*fill:\s*none[^}]*stroke:\s*var\(--po-accent\)[^}]*stroke-width:\s*2[^}]*stroke-linejoin:\s*round[^}]*stroke-linecap:\s*round/.test(css) && /\.po-stat-average-chart\s*\{[^}]*position:\s*absolute[^}]*bottom:\s*0[^}]*height:\s*max\(22px,\s*min\(46%,\s*calc\(100% - 82px\)\)\)[^}]*overflow:\s*hidden[^}]*pointer-events:\s*none/.test(css) && /\.po-stat\s*\{[^}]*overflow:\s*hidden/.test(css), "average chart is an absolute bottom layer clipped by the tile radius/overflow with pointer-events disabled, reusing the 18% accent area and 2px rounded line");
ok(/\.po-stat-time,\s*\n?\.po-stat-time-sep\s*\{[^}]*color:\s*inherit[^}]*font-family:\s*var\(--po-font-number-role\)[^}]*font-size:\s*var\(--po-fs-s\)/.test(css) && /\.po-stat-times\s*\{[^}]*color:\s*var\(--po-ink\)/.test(css) && /\.po-stat-date\s*\{[^}]*font-size:\s*clamp\(var\(--po-fs-l\),\s*9\.5cqw,/.test(css), "last tile keeps a prominent date, smaller equal start/end times and an inherited-colour separator");
ok(/forced-colors:\s*active[\s\S]*?\.po-stat-average-line\s*\{[^}]*stroke:\s*Highlight !important/.test(css) && /forced-colors:\s*active[\s\S]*?\.po-stat-average-area\s*\{[^}]*fill:\s*CanvasText !important/.test(css), "average chart respects forced-colors system colours");
ok(/\.po-stat\s*\{[^}]*border-radius:\s*var\(--po-radius-tile\)[^}]*background-color:\s*var\(--po-surface-tile\)[^}]*box-shadow:\s*var\(--po-tile-shadow\)/.test(css) && !css.includes(".po-stat + .po-stat") && !/\.po-stat--total\s*\{[^}]*border/.test(css), "each statistics tile owns its surface, radius and shadow without shared separators");
ok(/\.po-ring-track\s*\{[^}]*fill:\s*none[^}]*stroke:\s*var\(--po-ring-track\)[^}]*stroke-width:\s*8/.test(css) && /\.po-ring-arc\s*\{[^}]*fill:\s*none[^}]*stroke:\s*var\(--po-ring-color\)[^}]*stroke-width:\s*8[^}]*stroke-linecap:\s*round/.test(css), "all concentric rings share the same accent stroke and track tone with equal stroke width and rounded caps");
ok(/\.po-ring-arc--full\s*\{[^}]*stroke-linecap:\s*butt/.test(css), "full 100% ring closes cleanly without round-cap overlap");
ok(!/--po-ring-arc-mix|--po-ring-track-mix|--po-ring-glow-mix/.test(css) && !/\.po-ring--(?:today|month|year),\s*\.po-availability-item--(?:today|month|year)\s*\{/.test(css), "no per-period ring hue or intensity mix variables remain");
ok(/\.po-availability\s*\{[^}]*--po-ring-color:\s*var\(--halcyon-accent,\s*var\(--primary-color,\s*var\(--accent-color,\s*var\(--po-ink\)\)\)\)[^}]*--po-ring-highlight:\s*color-mix\(in srgb,\s*var\(--po-ring-color\) 80%,\s*white\)[^}]*--po-ring-track:\s*color-mix\(in srgb,\s*var\(--po-ring-color\) 18%,\s*transparent\)[^}]*--po-ring-ink:\s*color-mix\(in srgb,\s*var\(--po-ring-color\) 56%,\s*var\(--po-ink-strong\)\)/.test(css) && !css.includes("--po-ring-today") && !css.includes("--po-ring-month") && !css.includes("--po-ring-year") && !css.includes("--halcyon-chart-orange") && !css.includes("--halcyon-chart-green") && !css.includes("--halcyon-chart-blue"), "all rings and legend values derive from the single Halcyon accent with HA/local fallback and a lighter tint for hover/focus");
ok(/\.po-availability-value\s*\{[^}]*font-size:\s*clamp\(var\(--po-fs-l\),\s*2\.8cqw,\s*var\(--po-fs-xl\)\)[^}]*font-variant-numeric:\s*tabular-nums/.test(css) && /\.po-availability-caption\s*\{[^}]*color:\s*var\(--po-ink-muted\)[^}]*font-size:\s*var\(--po-fs-m\)/.test(css) && !css.includes(".po-availability-label") && !css.includes(".po-availability-count"), "availability values keep tabular numerals with one merged muted period/count caption");
ok(/\.po-availability:has\(\.po-ring:hover,[\s\S]*?\) \.po-ring\s*\{[^}]*opacity:\s*0\.55/.test(css) && /\.po-availability:has\(\.po-ring--today:hover,[\s\S]*?\.po-availability-item--year:focus-visible\) \.po-ring--year \.po-ring-arc\s*\{[^}]*stroke:\s*var\(--po-ring-highlight\)/.test(css) && /\.po-availability:has\(\.po-ring--today:hover,[\s\S]*?\.po-availability-item--year:focus-visible\) \.po-availability-item--year \.po-availability-value\s*\{[^}]*color:\s*var\(--po-ring-ink-active\)/.test(css), "ring and legend rows highlight bidirectionally with a lighter tint of the shared accent while other rings dim through stable period keys");
ok(/\.po-availability-item:focus-visible\s*\{[^}]*outline:\s*2px solid var\(--po-focus\)/.test(css) && /prefers-reduced-motion:\s*reduce[\s\S]*?\.po-availability-caption\s*\{[^}]*transition:\s*none !important/.test(css) && /forced-colors:\s*active[\s\S]*?\.po-availability-divider\s*\{[^}]*background:\s*CanvasText !important/.test(css) && /prefers-contrast:\s*more[\s\S]*?\.po-availability\s*\{[^}]*--po-ring-track:\s*color-mix\(in srgb,\s*var\(--po-ring-color\) 30%,\s*transparent\)/.test(css), "availability hover/focus respects focus-visible, reduced motion, high contrast token and forced colors");
ok(/\.po-availability-body\s*\{[^}]*padding:\s*0 var\(--po-panel-pad-inline\) var\(--po-panel-pad-block\)/.test(css) && !css.includes("--po-availability-pad-bottom") && /\.po-availability-inner\s*\{[^}]*padding-bottom:\s*calc\(var\(--po-panel-pad-block\) \* 1\.6\)/.test(css), "availability outer body keeps inline and bottom Halcyon padding while the inner wrapper adds Halcyon-derived bottom breathing room");
ok(/@container po-card \(max-width: 390px\)[\s\S]*?\.po-availability,\s*\.po-stats\s*\{[^}]*--po-panel-pad-inline:\s*calc\(8px/.test(css) && !/\.po-stat-clock\s*\{[^}]*--po-clock-size/.test(css.match(/@container po-card \(max-width: 390px\)[\s\S]*?\n\}/)?.[0] || ""), "availability and statistics share responsive 8px inline padding without shrinking fonts to force two columns");
ok(/\.po-runtime-tile\s*\{[^}]*min-height:\s*96px/.test(css), "runtime tile keeps the PowerWalker-like proportions");
ok(/\.po-tile--source,\s*\.po-tile--status\s*\{[^}]*gap:\s*calc\(8px \* var\(--halcyon-gap,\s*1\)\)[^}]*min-height:\s*84px[^}]*padding:\s*calc\(10px \* var\(--halcyon-pad,\s*1\)\) calc\(12px \* var\(--halcyon-pad,\s*1\)\)/.test(css), "source/status tiles use the PowerWalker metric-tile gap, min-height and padding");
ok(/\.po-runtime-tile\s*\{[^}]*gap:\s*calc\(5px \* var\(--halcyon-gap,\s*1\)\)[^}]*min-height:\s*96px/.test(css), "runtime tile mirrors the PowerWalker 5px flex gap and 96px minimum height");
ok(/\.po-runtime-main\s*\{[^}]*min-height:\s*0[^}]*padding-block:\s*var\(--po-gap\)/.test(css) && /\.po-runtime-clock\s*\{[^}]*margin:\s*0/.test(css) && !/\.po-runtime-main\s*\{[^}]*min-height:\s*96px/.test(css), "runtime removes the 96px clock reserve and uses the shared Halcyon gap token as compact vertical rhythm");
ok(/\.po-runtime-separator\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\)\s+auto\s+minmax\(0,\s*1fr\)/.test(css) && /\.po-runtime-separator-line\s*\{[^}]*background:\s*var\(--po-runtime-divider\)/.test(css), "horizontal runtime separator uses a centered control and the Halcyon divider token");
ok(/\.po-runtime-toggle\s*\{[^}]*width:\s*44px[^}]*height:\s*44px[^}]*border-radius:\s*var\(--po-radius-circle\)/.test(css) && /\.po-runtime-toggle-disc\s*\{[^}]*width:\s*28px[^}]*height:\s*28px[^}]*box-shadow:\s*var\(--po-well-shadow\)/.test(css), "runtime disclosure button has adequate target size and existing Halcyon button style");
ok(/\.po-runtime-details\s*\{[^}]*grid-template-columns:\s*repeat\(2,\s*minmax\(0,\s*1fr\)\)/.test(css), "runtime details use two columns");
for (const [key, column, row] of [["capacity", 1, 1], ["soc", 1, 2], ["load", 1, 3], ["available_energy", 2, 1], ["range", 2, 2]]) {
  ok(new RegExp(`\\.po-runtime-detail\\[data-runtime-metric="${key}"\\]\\s*\\{\\s*grid-column:\\s*${column};\\s*grid-row:\\s*${row};`).test(css), `runtime metric ${key} placed in column ${column}, row ${row}`);
}
ok(/\.po-runtime-toggle:focus-visible\s*\{[^}]*outline:\s*2px solid var\(--po-focus\)/.test(css) && /\.po-runtime-toggle-icon\s*\{[^}]*transform:\s*rotate\(180deg\)/.test(css) && /\.po-runtime-toggle\[aria-expanded="false"\]\s+\.po-runtime-toggle-icon\s*\{[^}]*transform:\s*rotate\(0deg\)/.test(css) && /\.po-history-chevron,\s*\.po-runtime-toggle-icon\s*\{[^}]*transition:\s*transform var\(--po-motion-duration\) var\(--po-motion-ease\)/.test(css) && /prefers-reduced-motion:\s*reduce[\s\S]*?\.po-history-chevron,\s*\.po-runtime-toggle-icon\s*\{[^}]*transition:\s*none !important/.test(css), "runtime and history chevrons share expanded-up/collapsed-down transforms, motion tokens, reduced-motion handling and visible focus");
ok(!css.includes(".po-runtime-body") && !css.includes(".po-runtime-divider"), "obsolete vertical runtime divider removed");
ok(/\.po-stat\s*\{[^}]*min-height:\s*132px/.test(css), "statistics tiles keep their proportions");
ok(/\.po-tile--active\s*\{[^}]*background-color:\s*var\(--po-on\)[^}]*background-image:\s*var\(--po-active-gradient\)[^}]*box-shadow:\s*var\(--po-active-shadow\)[^}]*color:\s*var\(--po-on-ink\)/.test(css), "active role uses Halcyon on/gradient/shadow/ink tokens");
ok(/\.po-tile--active \.po-tile-head,\s*\.po-tile--active \.po-tile-value,\s*\.po-tile--active \.po-tile-sub\s*\{\s*color:\s*var\(--po-on-ink\)/.test(css), "active role recolours tile text");
ok(!/\.po-tile\s*\{[^}]*background-image:\s*var\(--po-active-gradient\)/.test(css), "standard tiles have no decorative gradient");
ok(/\.po-tile--source \.po-tile-head,[\s\S]*?\.po-stat \.po-tile-head,[\s\S]*?\.po-availability-head\s*\{[^}]*gap:\s*calc\(10px \* var\(--halcyon-gap,\s*1\)\)/.test(css) && !/\.po-stat \.po-tile-head\s*\{[^}]*font-size/.test(css) && !/@container po-tile[^}]*\.po-stat \.po-tile-head\s*\{[^}]*font-size/s.test(css), "source, statistics and availability headers share the same 10px Halcyon gap and typography without font shrinking");
ok(/\.po-stat:hover/.test(css) && !/\.po-stats:hover/.test(css), "statistics hover feedback applies to each independent tile, not one shared panel");
ok(/--po-on:\s*var\(--halcyon-on,\s*var\(--primary-color,\s*var\(--po-accent\)\)\)/.test(css), "active background reads Halcyon on with HA fallback");
ok(/--po-on-ink:\s*var\(--halcyon-on-ink,\s*var\(--halcyon-ink,\s*var\(--text-primary-color,\s*var\(--po-ink\)\)\)\)/.test(css), "active ink reads Halcyon on-ink with HA fallback");
ok(/--po-live-dot:\s*var\(--halcyon-green,\s*var\(--success-color,\s*#2b8a5f\)\)/.test(css), "green pill dot uses Halcyon green with HA success fallback");
ok(/--po-fw-number:\s*calc\(var\(--halcyon-number-weight,\s*var\(--halcyon-num-weight/.test(css), "numeric weight reads Halcyon tokens with fallback");
ok(/--po-gap:\s*calc\(12px \* var\(--halcyon-gap,\s*1\)\)/.test(css) && /--po-pad:\s*calc\(16px \* var\(--halcyon-pad,\s*1\)\)/.test(css), "Halcyon density multipliers have neutral fallbacks");
ok(!css.includes("po-meter") && !css.includes("po-status-strip"), "progress bars and legacy status strip styles removed");
ok(/\.po-clock\s*\{[^}]*grid-template-columns:\s*max-content auto max-content auto max-content/.test(css), "shared typographic clock grid");
ok(/\.po-event-times\s*\{[^}]*grid-template-columns:\s*max-content minmax\(0,\s*1fr\)/.test(css), "Start and Stop values share one grid column");
ok(/\.po-event-side\s*\{[^}]*align-items:\s*flex-end/.test(css), "event durations are right aligned on regular widths");
ok(/@container\s+po-card\s+\(max-width:\s*430px\)[^{]*\{[\s\S]*?\.po-event-side\s*\{[^}]*flex-direction:\s*row-reverse/.test(css), "narrow events keep the duration on the right");
ok(css.includes("prefers-reduced-motion"), "reduced motion respected");
ok(css.includes("forced-colors: active"), "forced colours handled");
ok(css.includes("prefers-contrast: more"), "high contrast handled");

const tokenChains = {
  "--po-surface:": "var(--halcyon-surface, var(--ha-card-background",
  "--po-surface-tile:": "var(--halcyon-surface-2, color-mix(",
  "--po-surface-raised:": "var(--halcyon-surface-3, color-mix(",
  "--po-surface-well:": "var(--halcyon-bg-2, var(--secondary-background-color",
  "--po-ink:": "var(--halcyon-text, var(--primary-text-color",
  "--po-ink-strong:": "var(--halcyon-strong, var(--primary-text-color",
  "--po-ink-secondary:": "var(--halcyon-text-2, var(--secondary-text-color",
  "--po-line:": "var(--halcyon-line, var(--ha-card-border-color, var(--divider-color",
  "--po-card-shadow:": "var(--halcyon-card-shadow, var(--ha-card-box-shadow",
  "--po-radius-badge:": "var(--ha-badge-border-radius",
  "--po-tone-grid:": "var(--halcyon-blue, var(--info-color",
  "--po-tone-battery:": "var(--halcyon-yellow, var(--warning-color",
  "--po-tone-outage:": "var(--halcyon-red, var(--error-color",
  "--po-tone-ok:": "var(--halcyon-green, var(--success-color",
  "--po-tone-battery-text:": "var(--halcyon-warn-text, var(--warning-color",
  "--po-active-gradient:": "var(--hx-g, none)",
  "--po-active-shadow:": "var(--halcyon-on-shadow, none)",
};
for (const [role, chain] of Object.entries(tokenChains)) {
  ok(css.includes(role + " " + chain), `token hierarchy starts with Halcyon and falls back to HA/local: ${role}`);
}
for (const token of ["--halcyon-surface-3", "--halcyon-bg-2", "--halcyon-hi", "--halcyon-accent-2", "--halcyon-accent-3", "--halcyon-card-shadow", "--halcyon-well-shadow", "--halcyon-tile-shadow", "--halcyon-on-shadow", "--halcyon-number-font", "--halcyon-warn-text", "--halcyon-label-case", "--halcyon-label-spacing", "--halcyon-on", "--halcyon-on-ink", "--halcyon-green"]) {
  ok(css.includes(`var(${token},`) || css.includes(`var(${token})`), `real Halcyon token integrated: ${token}`);
}
for (const match of css.matchAll(/var\(\s*--(?:halcyon|hx)-[a-z0-9-]+/gi)) {
  const after = css.slice(match.index + match[0].length);
  ok(/^\s*,/.test(after), `optional token has fallback: ${match[0]}`);
}
const cssWithoutComments = css.replace(/\/\*[\s\S]*?\*\//g, "");
const literalColors = [...new Set((cssWithoutComments.match(/#[0-9a-fA-F]{3,8}\b/g) || []).map((item) => item.toLowerCase()))].sort();
equal(literalColors, ["#2b8a5f", "#2f6fa8", "#96721f", "#c6453f"], "hard-coded colours are limited to final local fallbacks");
ok(/:hover/.test(css) && /:focus-visible/.test(css), "hover and keyboard focus states are styled");
ok(/--po-focus:\s*var\(--halcyon-accent-text/.test(css), "focus indicator uses Halcyon accent text token with fallback");
ok(!/--halcyon-(?:font|text|surface|on|grid|accent)/.test(jsSource), "JavaScript does not detect or require Halcyon");
ok(!/\bfetch\s*\(|XMLHttpRequest|EventSource|new WebSocket|\.callService\s*\(/.test(source), "card makes no direct network or service calls");
ok(source.includes('RUNTIME_WS_TYPE = "power_outages/runtime_calculate"') && source.includes("hass.callWS("), "card uses the dedicated runtime WebSocket command");
ok(!/^\s*(?:import|export)\s/m.test(source) && !/\brequire\s*\(/.test(source), "distribution has no imports or runtime dependencies");

// ---------------------------------------------------------------------------
// History disclosure, runtime disabled state and header geometry contract
// ---------------------------------------------------------------------------
{
  const baseHass = makeHass();
  const baseModel = viewFor(baseHass, {}).vm;
  const expandedHtml = I.renderMarkup(baseModel, I.normalizeConfig({}), true);
  const collapsedHtml = I.renderMarkup(baseModel, I.normalizeConfig({}), false);
  ok(expandedHtml.includes('data-expanded="true"') && expandedHtml.includes('aria-expanded="true"'), "history markup expanded state");
  ok(!expandedHtml.includes('id="po-history-body" role="region" aria-labelledby="po-history-title" hidden'), "expanded history body is visible");
  ok(collapsedHtml.includes('data-expanded="false"') && collapsedHtml.includes('aria-expanded="false"'), "history markup collapsed state");
  ok(collapsedHtml.includes('id="po-history-body" role="region" aria-labelledby="po-history-title" hidden'), "collapsed history hides the body");
  ok(collapsedHtml.includes('po-event-list') && collapsedHtml.includes("Zakończona"), "collapsed markup keeps rendered history data without refetching");
  ok(expandedHtml.includes("Po") && expandedHtml.includes("po-more") && collapsedHtml.includes("po-more"), "truncation note stays in the collapsible body");
  ok(collapsedHtml.indexOf("po-more") > collapsedHtml.indexOf('id="po-history-body"'), "truncation note is inside the collapsible region");
  equal(I.MDI_ICONS["mdi:history"] !== undefined && I.MDI_ICONS["mdi:chevron-down"] !== undefined, true, "MDI icon paths available");
  ok(collapsedHtml.includes('data-icon="mdi:history"') && collapsedHtml.includes('data-icon="mdi:chevron-down"'), "collapsed header keeps history icon and chevron");
  ok(!collapsedHtml.includes("po-terminal-prompt"), "no obsolete prompt glyph is rendered");

  // Empty history still has a working disclosure structure and no invented rows.
  const emptyHass = makeHass({
    "sensor.power_outages_history": state("0", { events: [], last_events: [], total_events: 0 }),
    "sensor.power_outages_count_total": state("0"),
    "sensor.power_outages_count_month": state("0"),
    "sensor.power_outages_count_year": state("0"),
    "sensor.power_outages_count_today": state("0"),
    "sensor.power_outages_time_total": state("0"),
    "sensor.power_outages_average_duration": state("unknown"),
    "sensor.power_outages_last_start": state("unknown"),
    "sensor.power_outages_last_end": state("unknown"),
    "sensor.power_outages_last_duration": state("unknown"),
  });
  const emptyVm = viewFor(emptyHass, {}).vm;
  equal(emptyVm.history.rows.length, 0, "empty history has no rows");
  const emptyHtml = I.renderMarkup(emptyVm, I.normalizeConfig({}), true);
  ok(emptyHtml.includes('data-action="toggle-history"') && emptyHtml.includes("Brak zarejestrowanych awarii"), "empty history is still a disclosure with placeholder");
  ok(emptyHtml.includes('aria-expanded="true"'), "empty history starts expanded");
  const emptyCollapsed = I.renderMarkup(emptyVm, I.normalizeConfig({}), false);
  ok(emptyCollapsed.includes('aria-expanded="false"') && emptyCollapsed.includes('id="po-history-body" role="region" aria-labelledby="po-history-title" hidden'), "empty history collapses to header only");

  // Disabled runtime: tile not rendered at all, no "Brak danych".
  const disabledHass = makeHass({
    "sensor.power_outages_battery_runtime": state("unknown", { source: "none", status: "disabled", estimate: false, mode: "disabled", enabled: false }),
  });
  const disabled = viewFor(disabledHass, {});
  equal(disabled.vm.runtime.visible, false, "disabled runtime hidden in view model");
  equal(disabled.vm.runtime.available, false, "disabled runtime unavailable");
  equal(disabled.vm.runtime.state, "disabled", "disabled runtime state");
  ok(!disabled.html.includes('data-role="battery-runtime"'), "disabled runtime tile is not rendered");
  ok(!disabled.html.includes("po-runtime-tile") && !disabled.html.includes("po-runtime-empty"), "disabled runtime leaves no empty tile markup");
  ok(!disabled.html.includes("Brak danych"), "disabled runtime does not render no-data text");
  ok(!disabled.html.includes("Czas podtrzymania"), "disabled runtime label not rendered");
  ok(disabled.html.includes('data-role="power-source"') && disabled.html.includes("Statystyki awarii"), "other card sections stay rendered when runtime disabled");
  const disabledEn = viewFor(makeHass({
    "sensor.power_outages_battery_runtime": state("unknown", { source: "none", status: "disabled", estimate: false, mode: "disabled", enabled: false }),
  }, { language: "en" }), {});
  ok(!disabledEn.html.includes("No data") && !disabledEn.html.includes("battery-runtime"), "disabled runtime hidden in English too");
  const readDisabled = I.readRuntime(disabledHass, I.discoverEntities(disabledHass, I.normalizeConfig({})));
  equal([readDisabled.visible, readDisabled.disabled, readDisabled.status, readDisabled.mode], [false, true, "disabled", "disabled"], "readRuntime identifies disabled mode");
  const readLegacy = I.readRuntime(makeHass({ "sensor.power_outages_battery_runtime": state("unknown", { status: "not_configured", source: "none" }) }), I.discoverEntities(makeHass(), I.normalizeConfig({})));
  equal([readLegacy.visible, readLegacy.available, readLegacy.status], [true, false, "not_configured"], "legacy enabled-but-unconfigured runtime remains visible");
  const stale = viewFor(makeHass({ "sensor.power_outages_battery_runtime": state("unknown", { status: "stale", source: "estimate", estimate: true, mode: "estimate", enabled: true }) }), {});
  equal([stale.vm.runtime.visible, stale.vm.runtime.available, stale.vm.runtime.state, stale.vm.runtime.message], [true, false, "stale", "Brak danych"], "stale estimate shows no data in a visible tile");
  ok(stale.html.includes('data-role="battery-runtime" data-state="stale" data-active="false" data-available="false" data-source="estimate"'), "stale runtime tile rendered inactive");
  const sensorDisabledOnGrid = viewFor(disabledHass, {});
  ok(sensorDisabledOnGrid.vm.pill.label === "Praca z sieci", "grid pill unaffected by disabled runtime");
}

// ---------------------------------------------------------------------------
// Card class: collapse state, DOM mutation, persistence across re-render
// ---------------------------------------------------------------------------
{
  const hass = makeHass();
  const card = new I.PowerOutagesCard();
  card.setConfig({ title: "Karta historii", language: "pl" });
  card.hass = hass;
  const initialHtml = card.shadowRoot.innerHTML;
  ok(initialHtml.includes('aria-expanded="true"'), "class render starts expanded");
  const toggle = card.shadowRoot.querySelector("[data-action='toggle-history']");
  ok(typeof toggle.listeners.click === "function", "history toggle click listener attached");
  toggle.listeners.click();
  const panel = card.shadowRoot.querySelector(".po-panel");
  const body = card.shadowRoot.querySelector("#po-history-body");
  equal(card._historyExpanded, false, "click collapses history state");
  equal(toggle.attrs["aria-expanded"], "false", "click updates aria-expanded");
  equal(panel.attrs["data-expanded"], "false", "click updates data-expanded");
  equal(body.hidden, true, "click hides history body");
  ok(card.shadowRoot.innerHTML === initialHtml, "toggle mutates state without rebuilding or refetching data");
  toggle.listeners.click();
  equal(card._historyExpanded, true, "second click expands history");
  equal(toggle.attrs["aria-expanded"], "true", "second click updates aria-expanded");
  equal(body.hidden, false, "second click shows history body");
  // Collapse, then receive a hass update: expanded state persists across render.
  toggle.listeners.click();
  const updatedCard = new I.PowerOutagesCard();
  updatedCard.setConfig({ title: "Karta historii", language: "pl" });
  updatedCard.hass = hass;
  const updatedToggle = updatedCard.shadowRoot.querySelector("[data-action='toggle-history']");
  updatedToggle.listeners.click();
  card.hass = makeHass({ "sensor.power_outages_battery_runtime": runtimeState("7200") });
  ok(card.shadowRoot.innerHTML.includes('aria-expanded="false"') && card.shadowRoot.innerHTML.includes('data-expanded="false"'), "collapsed state persists after hass re-render");
  ok(card.shadowRoot.innerHTML.includes('id="po-history-body" role="region" aria-labelledby="po-history-title" hidden'), "re-rendered collapsed history body hidden");
  const expandedCard = new I.PowerOutagesCard();
  expandedCard.setConfig({ title: "Karta historii", language: "pl" });
  expandedCard.hass = hass;
  ok(card.getCardSize() < expandedCard.getCardSize(), "collapsed card reports smaller size");
}

// ---------------------------------------------------------------------------
// Runtime disclosure: local state, ARIA, no rebuild, hidden when metrics absent
// ---------------------------------------------------------------------------
{
  const card = new I.PowerOutagesCard();
  card.setConfig({ title: "Karta czasu", language: "pl" });
  card.hass = makeHass();
  const initialHtml = card.shadowRoot.innerHTML;
  const toggle = card.shadowRoot.querySelector("[data-action='toggle-runtime-details']");
  const details = card.shadowRoot.querySelector("#po-runtime-details");
  ok(initialHtml.includes('class="po-runtime-main"') && initialHtml.includes('class="po-runtime-separator"'), "runtime time and parameters split by horizontal separator");
  ok(initialHtml.includes('aria-expanded="true"') && initialHtml.includes('aria-label="Ukryj dodatkowe parametry"'), "runtime disclosure starts expanded with localized label");
  ok(initialHtml.includes('id="po-runtime-details" aria-label="Szczegóły czasu podtrzymania">'), "runtime details initially visible and named");
  ok(typeof toggle.listeners.click === "function", "runtime toggle click listener attached");
  equal(card._runtimeDetailsExpanded, true, "runtime disclosure initial state");
  toggle.listeners.click();
  equal(card._runtimeDetailsExpanded, false, "runtime click collapses parameters");
  equal(toggle.attrs["aria-expanded"], "false", "runtime click updates aria-expanded");
  equal(toggle.attrs["aria-label"], "Pokaż dodatkowe parametry", "runtime click updates aria-label");
  equal(details.hidden, true, "runtime click hides details");
  ok(card.shadowRoot.innerHTML === initialHtml, "runtime toggle mutates DOM without rebuilding or refetching");
  toggle.listeners.click();
  equal(card._runtimeDetailsExpanded, true, "runtime second click expands parameters");
  equal(toggle.attrs["aria-expanded"], "true", "runtime second click updates aria-expanded");
  equal(toggle.attrs["aria-label"], "Ukryj dodatkowe parametry", "runtime second click restores aria-label");
  equal(details.hidden, false, "runtime second click shows details");
  toggle.listeners.click();
  card.hass = makeHass({
    "sensor.power_outages_battery_runtime": runtimeState("7200", {
      load_power_w: 1800, soc_percent: 75, available_energy_wh: 10000, capacity_kwh: 16,
      min_soc_percent: 10, efficiency_percent: 100,
    }),
  });
  ok(card.shadowRoot.innerHTML.includes('aria-expanded="false"') && card.shadowRoot.innerHTML.includes('aria-label="Pokaż dodatkowe parametry"'), "collapsed runtime disclosure persists across hass re-render");
  ok(card.shadowRoot.innerHTML.includes('id="po-runtime-details" aria-label="Szczegóły czasu podtrzymania" hidden>'), "re-rendered collapsed runtime details hidden");
  equal(card._runtimeDetailsExpanded, false, "collapse state remains local to card instance");
  const emptyCard = new I.PowerOutagesCard();
  emptyCard.setConfig({ title: "Karta czasu", language: "pl" });
  emptyCard.hass = makeHass({
    "sensor.power_outages_battery_runtime": runtimeState("unknown", { status: "not_configured", enabled: true }),
  });
  ok(!emptyCard.shadowRoot.innerHTML.includes('class="po-runtime-separator"') && !emptyCard.shadowRoot.innerHTML.includes('data-action="toggle-runtime-details"'), "runtime without metrics renders no empty disclosure");
  ok(!emptyCard.shadowRoot.innerHTML.includes('class="po-runtime-details"'), "runtime without metrics renders no empty details list");
  ok(emptyCard.shadowRoot.innerHTML.includes("Brak danych"), "runtime without metrics still shows no-data state");
}

// ---------------------------------------------------------------------------
// Stylesheet contract for header geometry and unified collapsible history
// ---------------------------------------------------------------------------
{
  const headBlock = (css.match(/\.po-head\s*\{([^}]*)\}/) || [])[1] || "";
  ok(/flex-wrap:\s*wrap/.test(headBlock), "header wraps like the PowerWalker UPS header");
  ok(/gap:\s*calc\(clamp\(4px,\s*2\.4cqw,\s*8px\)\s*\*\s*var\(--halcyon-gap,\s*1\)\)\s*calc\(clamp\(6px,\s*3\.1cqw,\s*12px\)\s*\*\s*var\(--halcyon-gap,\s*1\)\)/.test(headBlock), "header row/column gaps use PowerWalker/Halcyon formulas");
  ok(/min-height:\s*48px/.test(headBlock), "header keeps the PowerWalker minimum height");
  ok(/margin:\s*0 0 calc\(clamp\(8px,\s*4\.1cqw,\s*12px\)\s*\*\s*var\(--halcyon-gap,\s*1\)\)/.test(headBlock), "header bottom margin matches PowerWalker spacing token");
  const topBlock = (css.match(/\.po-top-row\s*\{([^}]*)\}/) || [])[1] || "";
  ok(/padding:\s*0/.test(topBlock) && /border-bottom:\s*0/.test(topBlock), "top row resets padding and border");
  ok(/margin:\s*0 0 calc\(clamp\(10px,\s*4\.1cqw,\s*16px\)\s*\*\s*var\(--halcyon-gap,\s*1\)\)/.test(topBlock), "top row bottom margin separates header from next section");
  const pillBlock = (css.match(/\.po-pill\s*\{([^}]*)\}/) || [])[1] || "";
  ok(/margin:\s*0/.test(pillBlock), "pill has no stray outer margin");
  ok(/--po-radius-circle:\s*var\(--halcyon-circle,\s*50%\)/.test(css), "circle geometry uses Halcyon token with fallback");
  ok(/--po-motion-duration:\s*var\(--ha-dialog-show-duration,\s*220ms\)/.test(css), "disclosure motion duration uses theme token with HA fallback");
  const panelBlock = (css.match(/\.po-panel\s*\{([^}]*)\}/) || [])[1] || "";
  const terminalBlock = (css.match(/\.po-terminal\s*\{([^}]*)\}/) || [])[1] || "";
  ok(/background:\s*var\(--po-surface-tile\)/.test(panelBlock) && /background:\s*var\(--po-surface-tile\)/.test(terminalBlock), "history header and body share the same Halcyon surface token");
  ok(!/background:\s*var\(--po-surface-well\)/.test(terminalBlock), "history body no longer uses a different well background");
  ok(/\.po-history-toggle:focus-visible\s*\{[^}]*outline:\s*2px solid var\(--po-focus\)/.test(css), "history header has a visible theme-aware focus ring");
  ok(/\.po-panel-head\s*\{[^}]*padding:\s*calc\(10px \* var\(--halcyon-pad,\s*1\)\) calc\(12px \* var\(--halcyon-pad,\s*1\)\)/.test(css) && /\.po-panel-head\.po-tile-head,[\s\S]*?gap:\s*calc\(10px \* var\(--halcyon-gap,\s*1\)\)/.test(css) && /\.po-panel-head \.po-tile-name\s*\{\s*flex:\s*1 1 auto;\s*\}/.test(css) && !css.includes(".po-panel-title") && !css.includes(".po-history-icon"), "history header uses the shared tile-head, icon-well, tile-name and source-tile padding without a separate header variant");
  ok(/\.po-history-chevron\s*\{[^}]*transform:\s*rotate\(180deg\)/.test(css) && /\.po-history-toggle\[aria-expanded="false"\]\s*\.po-history-chevron\s*\{\s*transform:\s*rotate\(0deg\)/.test(css), "expanded chevron points up and collapsed chevron points down");
  ok(/@media \(prefers-reduced-motion: no-preference\)[\s\S]*?\.po-history-chevron,\s*\.po-runtime-toggle-icon\s*\{[^}]*transition:\s*transform var\(--po-motion-duration\) var\(--po-motion-ease\)/.test(css), "chevron rotates with tokenised transition only when motion is allowed");
  ok(/@media \(prefers-reduced-motion: reduce\)[\s\S]*?\.po-history-chevron,\s*\.po-runtime-toggle-icon\s*\{[^}]*transition:\s*none !important/.test(css), "reduced motion disables chevron animation");
  ok(!/\.po-terminal-prompt\s*\{/.test(css), "obsolete terminal prompt styles removed");
  ok(/\.po-panel-heading\s*\{[^}]*margin:\s*0/.test(css), "history heading wrapper has no extra margin");
  ok(/\.po-history-toggle:hover\s*\{\s*background-color:\s*var\(--po-surface-raised\)/.test(css), "history header hover uses Halcyon raised surface");
}


// ---------------------------------------------------------------------------
// 3.1 layout configuration, visual rebuild and editor visibility/order
// ---------------------------------------------------------------------------
{
  // Layout normalization: defaults, legacy compatibility, cleaning and deterministic order.
  const baseConfig = I.normalizeConfig({});
  equal(baseConfig.layout, { order: ["power_source", "outage_status", "battery_runtime", "history", "availability", "statistics"], hidden: [] }, "layout defaults preserve old card layout");
  const legacyHidden = I.normalizeConfig({ show_history: false });
  equal(legacyHidden.show_history, false, "legacy show_history=false kept");
  equal(legacyHidden.layout.hidden, ["history"], "legacy hidden history represented in layout");
  const explicitLayout = I.normalizeConfig({
    layout: { order: ["statistics", "statistics", "bogus", "power_source"], hidden: ["history", "history", "bogus"] },
    show_history: true,
  });
  equal(explicitLayout.layout.order, ["statistics", "power_source", "outage_status", "battery_runtime", "history", "availability"], "custom order cleaned and missing elements appended");
  equal(explicitLayout.layout.hidden, ["history"], "hidden list cleaned and deduplicated");
  equal(explicitLayout.show_history, false, "explicit layout hidden history synchronizes legacy flag");
  const invalidLayout = I.normalizeConfig({ layout: "bad" });
  equal(invalidLayout.layout.order, baseConfig.layout.order, "invalid layout falls back to default order");
  equal(I.reorderLayoutOrder(baseConfig.layout.order, "statistics", 1), ["statistics", "power_source", "outage_status", "battery_runtime", "history", "availability"], "moving last element to position 1 shifts others");
  equal(I.reorderLayoutOrder(baseConfig.layout.order, "history", 2), ["power_source", "history", "outage_status", "battery_runtime", "availability", "statistics"], "moving history to position 2 shifts others without duplicates");
  equal(I.reorderLayoutOrder(baseConfig.layout.order, "power_source", 99), ["outage_status", "battery_runtime", "history", "availability", "statistics", "power_source"], "position clamps to last");
  equal(I.reorderLayoutOrder(baseConfig.layout.order, "power_source", 0), ["power_source", "outage_status", "battery_runtime", "history", "availability", "statistics"], "position clamps to first");
  equal(I.reorderLayoutOrder(baseConfig.layout.order, "power_source", "bad"), baseConfig.layout.order, "invalid position keeps order");
  equal(new Set(I.reorderLayoutOrder(baseConfig.layout.order, "availability", 3)).size, 6, "reorder never duplicates elements");
  equal(I.moveLayoutOrderByOffset(baseConfig.layout.order, "outage_status", -1), ["outage_status", "power_source", "battery_runtime", "history", "availability", "statistics"], "move up swaps exactly one adjacent item");
  equal(I.moveLayoutOrderByOffset(baseConfig.layout.order, "power_source", 1), ["outage_status", "power_source", "battery_runtime", "history", "availability", "statistics"], "move down swaps exactly one adjacent item");
  equal(I.moveLayoutOrderByOffset(baseConfig.layout.order, "power_source", -1), baseConfig.layout.order, "first item cannot move above the top");
  equal(I.moveLayoutOrderByOffset(baseConfig.layout.order, "statistics", 1), baseConfig.layout.order, "last item cannot move below the bottom");
  equal(I.moveLayoutOrderByOffset(baseConfig.layout.order, "missing", 1), baseConfig.layout.order, "unknown item keeps order");
  equal(I.moveLayoutOrderByOffset(baseConfig.layout.order, "history", 0), baseConfig.layout.order, "zero offset keeps order");
  equal(I.moveLayoutOrderByOffset(baseConfig.layout.order, "availability", 9), baseConfig.layout.order, "non-adjacent move never jumps multiple positions");
  equal(I.reorderLayoutOrderByDrop(baseConfig.layout.order, "statistics", "power_source", "before"), ["statistics", "power_source", "outage_status", "battery_runtime", "history", "availability"], "drag last item to the beginning");
  equal(I.reorderLayoutOrderByDrop(baseConfig.layout.order, "power_source", "statistics", "after"), ["outage_status", "battery_runtime", "history", "availability", "statistics", "power_source"], "drag first item to the end");
  equal(I.reorderLayoutOrderByDrop(baseConfig.layout.order, "outage_status", "availability", "before"), ["power_source", "battery_runtime", "history", "outage_status", "availability", "statistics"], "drag item between other items");
  equal(I.reorderLayoutOrderByDrop(baseConfig.layout.order, "battery_runtime", "power_source", "before"), ["battery_runtime", "power_source", "outage_status", "history", "availability", "statistics"], "hidden item can be dragged using the same order");
  equal(I.reorderLayoutOrderByDrop(baseConfig.layout.order, "history", "", "end"), ["power_source", "outage_status", "battery_runtime", "availability", "statistics", "history"], "drop on the list end appends item last");
  equal(I.reorderLayoutOrderByDrop(baseConfig.layout.order, "history", "history", "after"), baseConfig.layout.order, "dropping item onto itself is a no-op");
  equal(I.reorderLayoutOrderByDrop(baseConfig.layout.order, "missing", "power_source", "before"), baseConfig.layout.order, "unknown dragged item is ignored");
  equal(I.reorderLayoutOrderByDrop(baseConfig.layout.order, "history", "missing", "after"), baseConfig.layout.order, "unknown drop target is ignored");
  equal(new Set(I.reorderLayoutOrderByDrop(baseConfig.layout.order, "statistics", "history", "before")).size, 6, "drag reorder never duplicates or loses elements");
  const draggedHidden = I.normalizeLayoutConfig({ order: I.reorderLayoutOrderByDrop(["power_source", "battery_runtime", "history", "availability", "statistics", "outage_status"], "battery_runtime", "statistics", "before"), hidden: ["battery_runtime", "history"] });
  deepEqual(draggedHidden.order, ["power_source", "history", "availability", "battery_runtime", "statistics", "outage_status"], "drag reorder keeps hidden positions valid");
  deepEqual(draggedHidden.hidden, ["battery_runtime", "history"], "drag reorder does not change visibility");

  // Export round-trip and instance independence.
  const exported = I.exportCardConfig({
    layout: { order: ["availability", "power_source", "outage_status", "battery_runtime", "history", "statistics"], hidden: ["history", "battery_runtime"] },
  });
  equal(exported.layout.order[0], "availability", "export preserves custom order");
  equal(exported.layout.hidden, ["history", "battery_runtime"], "export preserves hidden elements");
  equal(exported.show_history, false, "export keeps legacy show_history in sync");
  const reloaded = I.normalizeConfig(exported);
  equal(reloaded.layout, exported.layout, "exported layout reloads unchanged");

  // Hidden element keeps its saved order position while other elements move.
  const remembered = I.reorderLayoutOrder(exported.layout.order, "statistics", 1);
  const normalizedAfterMove = I.normalizeLayoutConfig({ order: remembered, hidden: exported.layout.hidden });
  ok(normalizedAfterMove.order.includes("battery_runtime") && normalizedAfterMove.hidden.includes("battery_runtime"), "hidden element remains in order and hidden list");
  equal(normalizedAfterMove.order[1], "availability", "other element moves predictably while hidden element keeps a valid position");
  equal(new Set(normalizedAfterMove.order).size, 6, "hidden element cannot collide with a visible element position");

  // Rendering follows configured visibility and order; defaults remain compatible.
  const custom = viewFor(makeHass(), {
    language: "pl",
    layout: {
      order: ["statistics", "history", "power_source", "outage_status", "battery_runtime", "availability"],
      hidden: ["outage_status", "history"],
    },
  });
  equal(custom.vm.history.visible, false, "hidden history omitted from view model");
  equal(custom.vm.history.rows.length, 0, "hidden history does not build rows");
  ok(!custom.html.includes('data-role="outage-status"'), "hidden outage tile not rendered");
  ok(!custom.html.includes('data-role="history"'), "hidden history panel not rendered");
  const orderKeys = ['data-role="statistics"', 'data-role="power-source"', 'data-role="battery-runtime"', 'data-role="availability"'];
  const positions = orderKeys.map((needle) => custom.html.indexOf(needle));
  ok(positions.every((value) => value > 0) && positions.every((value, i) => i === 0 || value > positions[i - 1]), "rendered elements follow custom order");
  ok(custom.html.includes('data-role="power-source" data-state="grid"'), "remaining source tile still rendered");
  ok(custom.html.includes('class="po-tile po-tile--source po-element po-element--half po-element--solo'), "single visible half-width tile expands to full row");
  const onlyRuntimeHidden = viewFor(makeHass(), { layout: { order: baseConfig.layout.order, hidden: ["battery_runtime"] } });
  ok(!onlyRuntimeHidden.html.includes('data-role="battery-runtime"') && !onlyRuntimeHidden.html.includes("Brak danych"), "hidden enabled runtime tile is not rendered and shows no no-data text");
  const onlySource = viewFor(makeHass(), { layout: { order: baseConfig.layout.order, hidden: ["outage_status"] } });
  ok(onlySource.html.includes("po-element--solo") && onlySource.html.includes('data-role="power-source"'), "hiding one half tile promotes the other to full width");

  // Header and source/outage metric tiles: PowerWalker pattern, descriptions removed.
  const healthy = viewFor(makeHass(), {});
  ok(healthy.html.includes('<header class="po-head"><h2 class="po-title">Awarie zasilania</h2></header>'), "header stays left aligned with editable title");
  ok(healthy.html.includes('data-role="grid-pill" data-tone="ok"') && healthy.html.includes('class="po-pill-dot"'), "grid pill and dot preserved");
  ok(count(healthy.html, 'po-icon-well') === 7, "source, outage, history, availability and three statistics icons share circular icon wells");
  ok(healthy.html.includes('<span class="po-icon-well"><svg class="po-tile-icon" data-icon="mdi:history"'), "history icon uses the same icon-well construction as source/outage tiles");
  ok(healthy.html.includes('<button type="button" class="po-tile-head po-panel-head po-history-toggle"') && healthy.html.includes('<span class="po-tile-name" id="po-history-title">Ostatnie awarie</span>'), "history header reuses the shared tile-head/tile-name construction");
  ok(!healthy.html.includes("Zasilanie z sieci energetycznej") && !healthy.html.includes("Brak aktywnego zdarzenia awarii"), "source and outage helper descriptions removed");
  ok(!healthy.html.includes("po-tile-sub"), "no helper sub-lines rendered inside source/outage tiles");
  const sourceTile = healthy.html.match(/<article[^>]*data-role="power-source"[\s\S]*?<\/article>/)[0];
  ok(/po-icon-well[\s\S]*po-tile-name[\s\S]*po-tile-value/.test(sourceTile), "source tile renders icon well, label, then value");

  // Runtime tile: two columns, vertical separator, removed label, unchanged clock typography.
  const mappedRuntime = I.runtimeDataFromBackend({
    schema_version: 3, mode: "calculated", enabled: true, status: "ok", value: 20160,
    source: "estimate", estimate: true, capacity_kwh: 16, available_energy_kwh: 11.2,
    soc_percent: 80, effective_soc_percent: 80, min_soc_percent: 10, max_soc_percent: 100,
    load_power_w: 2000, load_power_kw: 2, capacity_source: "manual", sources: {},
  }, "calculated");
  const calcConfig = I.normalizeConfig({ language: "pl", runtime: { capacity_source: "manual", capacity_value: 16 } });
  const calcModel = I.buildViewModel(I.readMonitorState(makeHass(), calcConfig), calcConfig, "pl", "Europe/Warsaw", new Date(NOW), mappedRuntime);
  const calcHtml = I.renderMarkup(calcModel, calcConfig);
  ok(calcHtml.includes('class="po-runtime-main"') && calcHtml.includes('class="po-runtime-separator"') && calcHtml.includes('class="po-runtime-toggle"'), "runtime time is separated by a horizontal line with center toggle");
  ok(calcHtml.includes('data-action="toggle-runtime-details"') && calcHtml.includes('aria-expanded="true"') && calcHtml.includes('aria-controls="po-runtime-details"'), "runtime toggle exposes ARIA expanded/controls state");
  ok(calcHtml.includes('id="po-runtime-details"') && calcHtml.includes('class="po-runtime-details"'), "runtime details container is present and expanded by default");
  ok(calcHtml.includes("Czas podtrzymania") && !calcHtml.includes("Szacunek") && !calcHtml.includes("po-runtime-tag"), "runtime title renamed and estimate tag removed");
  ok(calcHtml.includes("05:36:00"), "runtime clock format remains HH:MM:SS");
  ok(count(calcHtml, "data-runtime-metric=") === 5, "runtime details show five metrics");
  ok(/--po-clock-size:\s*clamp\(calc\(var\(--po-fs-xl\) \* 1\.55\), 11cqw, calc\(var\(--po-fs-xl\) \* 2\.1\)\)/.test(css), "main runtime clock font size is unchanged");
  const runtimeCss = (css.match(/\.po-runtime-tile\s*\{([^}]*)\}/) || [])[1] || "";
  ok(/--po-runtime-ink:\s*var\(--po-ink\)/.test(runtimeCss) && /--po-runtime-divider:\s*var\(--po-line-soft\)/.test(runtimeCss), "runtime uses standard surface tokens on grid");
  ok(/\.po-runtime-tile\.po-tile--active\s*\{[^}]*--po-runtime-ink:\s*var\(--po-on-ink\)/.test(css), "runtime highlight still uses Halcyon on-ink tokens during outage");

  // Availability and statistics: unified panels, no headings, split units, separators.
  ok(!/<h3 class="po-section-title"/.test(healthy.html), "availability and statistics have no standalone visible headings");
  ok(!healthy.html.includes(">Dostępność zasilania<") && !healthy.html.includes(">Statystyki awarii<"), "removed heading text is not rendered");
  ok(healthy.html.includes('class="po-availability"') && healthy.html.includes('class="po-stats"'), "shared availability and statistics containers rendered");
  ok(healthy.html.includes('class="po-availability-number">99,98</span><span class="po-availability-unit">%</span>'), "availability percentage number and smaller unit split");
  const availReadings = healthy.html.match(/<span class="po-availability-value"><span class="po-availability-number">[^<]+<\/span><span class="po-availability-unit">%<\/span><\/span>/g) || [];
  equal(availReadings.length, 3, "all availability legend rows use the split numeric/unit wrapper");
  ok(healthy.html.includes('class="po-availability-item po-availability-item--today"') && healthy.html.includes('class="po-availability-item po-availability-item--month"') && healthy.html.includes('class="po-availability-item po-availability-item--year"'), "legend rows keep today/month/year order");
  ok(healthy.html.includes('data-period="today" data-state="ok" data-percent="99.98"') && healthy.html.includes('data-period="month" data-state="ok" data-percent="99.91"') && healthy.html.includes('data-period="year" data-state="ok" data-percent="99.87"'), "ring groups expose the same availability values as the text legend");
  ok(I.clampPercent(0) === 0 && I.clampPercent(50) === 50 && I.clampPercent(99.85) === 99.85 && I.clampPercent(100) === 100 && I.clampPercent(100.5) === 100 && I.clampPercent(-3) === 0 && I.clampPercent("bad") === null, "ring percent clamping handles 0, partial, 100, over-range and invalid inputs");
  ok(I.AVAILABILITY_RING_RADII.today === 22 && I.AVAILABILITY_RING_RADII.month === 36 && I.AVAILABILITY_RING_RADII.year === 50 && I.AVAILABILITY_RING_RADII.today < I.AVAILABILITY_RING_RADII.month && I.AVAILABILITY_RING_RADII.month < I.AVAILABILITY_RING_RADII.year, "today/month/year rings map to inner/middle/outer radii");
  const availabilityCss = (css.match(/\.po-availability,\s*\.po-stats\s*\{([^}]*)\}/) || [])[1] || "";
  const availabilityPanelCss = (css.match(/(?:^|\n)\.po-availability\s*\{([^}]*)\}/) || [])[1] || "";
  const statCss = (css.match(/(?:^|\n)\.po-stat\s*\{([^}]*)\}/) || [])[1] || "";
  const statsGridCss = (css.match(/(?:^|\n)\.po-stats\s*\{([^}]*)\}/) || [])[1] || "";
  const availabilityValueCss = (css.match(/(?:^|\n)\.po-availability-value\s*\{([^}]*)\}/) || [])[1] || "";
  const availabilityUnitCss = (css.match(/(?:^|\n)\.po-availability-unit\s*\{([^}]*)\}/) || [])[1] || "";
  const availabilityLegendCss = (css.match(/(?:^|\n)\.po-availability-legend\s*\{([^}]*)\}/) || [])[1] || "";
  ok(/background:\s*var\(--po-surface-tile\)/.test(availabilityPanelCss) && /box-shadow:\s*var\(--po-tile-shadow\)/.test(availabilityPanelCss) && /border-radius:\s*var\(--po-radius-tile\)/.test(availabilityPanelCss), "availability uses one shared Halcyon tile surface");
  ok(/background-color:\s*var\(--po-surface-tile\)/.test(statCss) && /box-shadow:\s*var\(--po-tile-shadow\)/.test(statCss) && /border-radius:\s*var\(--po-radius-tile\)/.test(statCss), "each statistics tile paints its own independent Halcyon surface, radius and shadow");
  ok(!/background|box-shadow|border-radius/.test(statsGridCss) && !css.includes(".po-stat + .po-stat"), "statistics grid paints no shared background and tiles have no separators");
  ok(/--po-panel-pad-block:\s*calc\(10px \* var\(--halcyon-pad,\s*1\)\)/.test(availabilityCss) && /--po-panel-pad-inline:\s*calc\(12px \* var\(--halcyon-pad,\s*1\)\)/.test(availabilityCss), "shared panel padding tokens use the PowerWalker 10px/12px geometry");
  ok(/\.po-stat\s*\{[^}]*padding:\s*var\(--po-panel-pad-block\) var\(--po-panel-pad-inline\)/.test(css), "statistics tiles use shared padding variables");
  ok(/\.po-availability-body\s*\{[^}]*padding:\s*0 var\(--po-panel-pad-inline\) var\(--po-panel-pad-block\)/.test(css) && /\.po-availability-inner\s*\{[^}]*align-items:\s*center[^}]*padding-bottom:\s*calc\(var\(--po-panel-pad-block\) \* 1\.6\)/.test(css) && !css.includes("--po-availability-pad-bottom"), "availability inner wrapper centres rings and legend while adding a dedicated Halcyon-derived bottom margin");
  ok(/gap:\s*calc\(clamp\(10px,\s*2\.8cqw,\s*16px\) \* var\(--halcyon-gap,\s*1\)\)/.test(availabilityLegendCss), "availability legend groups use an even Halcyon gap token");
  ok(/--po-panel-row-head:\s*40px/.test(availabilityCss) && /--po-panel-row-reading:\s*calc\(var\(--po-fs-xl\) \* 2\.25\)/.test(availabilityCss) && /--po-panel-row-caption:\s*calc\(var\(--po-fs-s\) \* 2\.6\)/.test(availabilityCss) && /\.po-stat\s*\{[^}]*grid-template-rows:\s*var\(--po-panel-row-head\)\s+minmax\(var\(--po-panel-row-reading\),\s*1fr\)\s+var\(--po-panel-row-caption\)/.test(css), "statistics rows reserve a 40px icon-header track and shared reading/caption tracks");
  ok(/font-family:\s*var\(--po-label-font\)/.test(availabilityUnitCss) && /font-size:\s*var\(--po-fs-s\)/.test(availabilityUnitCss) && /color:\s*var\(--po-ink-muted\)/.test(availabilityUnitCss), "percent sign uses smaller muted Halcyon unit typography");
  ok(/font-family:\s*var\(--po-font-number-role\)/.test(availabilityValueCss) && /font-weight:\s*var\(--po-fw-number\)/.test(availabilityValueCss) && /color:\s*var\(--po-ring-ink\)/.test(availabilityValueCss), "availability values use the shared numeric typography and shared accent-derived ink");
  ok(/\.po-stat-total-time,\s*\n?\.po-stat-sub\s*\{[^}]*font-size:\s*var\(--po-fs-s\)/.test(css) || /\.po-stat-total-time,\s*[\s\S]*?\.po-stat-sub[^{]*\{[^}]*font-size:\s*var\(--po-fs-s\)/.test(css), "statistics captions keep compact caption typography");
  ok(!css.includes(".po-period") && !css.includes("po-period-summary") && !css.includes("po-status-dot"), "obsolete three-tile availability styles removed");
  const statReadingCss = (css.match(/\.po-stat-reading\s*\{([^}]*)\}/) || [])[1] || "";
  ok(/align-self:\s*center/.test(statReadingCss), "statistics readings are vertically centered");
  ok(/\.po-stat-unit\s*\{[^}]*color:\s*var\(--po-ink-muted\)[^}]*font-family:\s*var\(--po-label-font\)[^}]*font-size:\s*var\(--po-fs-m\)/.test(css), "statistics units follow smaller unit typography");
  ok(/\.po-icon-well\s*\{[^}]*width:\s*40px[^}]*height:\s*40px[^}]*border-radius:\s*var\(--po-radius-circle\)[^}]*background:\s*var\(--po-surface-well\)[^}]*color:\s*var\(--po-ink-secondary\)[^}]*box-shadow:\s*var\(--po-well-shadow\)/.test(css), "icon wells follow PowerWalker geometry and Halcyon/HA tokens");
  ok(/\.po-tile--source \.po-tile-head,[\s\S]*?\.po-stat \.po-tile-head,[\s\S]*?\.po-availability-head\s*\{[^}]*gap:\s*calc\(10px \* var\(--halcyon-gap,\s*1\)\)/.test(css) && !/\.po-stat \.po-tile-head\s*\{[^}]*min-height/.test(css), "statistics headers reuse the shared .po-tile-head base, icon well geometry and 10px gap without a bespoke size variant");

  // Layout editor: direct rows with visibility buttons, up/down buttons and drag handles.
  const makeEditor = (config, hass) => {
    const editor = new I.PowerOutagesCardEditor();
    editor.setConfig(config);
    editor.hass = hass || makeHass();
    return editor;
  };
  const rowHtml = (editor, id) => {
    const match = editor.shadowRoot.innerHTML.match(new RegExp(`<div class="po-layout-editor-row[^"]*" data-layout-row="${id}"[\\s\\S]*?<\\/div>`));
    return match ? match[0] : "";
  };
  const editorEvents = [];
  const editor = makeEditor({ language: "pl" });
  editor.addEventListener("config-changed", (event) => editorEvents.push(event.detail.config));
  let editorHtml = editor.shadowRoot.innerHTML;
  ok(editorHtml.includes('data-section="layout"') && editorHtml.includes("Widoczność i kolejność"), "editor has visibility and order section");
  ok(editorHtml.includes('class="po-layout-editor"') && (editorHtml.match(/<div class="po-layout-editor-row/g) || []).length === 6, "editor renders one row per configurable element");
  ok(editorHtml.includes('role="list" aria-labelledby="po-layout-heading"'), "layout editor exposes list semantics");
  ok(!editorHtml.includes("data-layout-position") && !editorHtml.includes("po-layout-position-select"), "old numeric position select removed");
  ok(!/data-section="layout"[\s\S]*?<input[^>]*type="checkbox"/.test(editorHtml), "old visibility checkbox removed");
  for (const [index, id] of ["power_source", "outage_status", "battery_runtime", "history", "availability", "statistics"].entries()) {
    const label = I.STRINGS.pl[`layout_${id}`];
    const row = rowHtml(editor, id);
    ok(row.includes(`data-layout-row="${id}"`) && row.includes(label), `editor row label rendered for ${id}`);
    ok(row.includes(`role="listitem"`), `layout row is a list item: ${id}`);
    ok(row.includes(`data-layout-drag-handle="${id}"`) && row.includes('draggable="true"') && row.includes('role="img"') && row.includes(`aria-label="Przeciągnij, aby zmienić kolejność: ${label}"`) && row.includes('data-icon="mdi:drag"'), `drag handle recognizable and labelled for ${id}`);
    ok(row.includes(`data-layout-visible="${id}"`) && row.includes(`aria-label="Ukryj: ${label}"`) && row.includes(`data-visible="true"`) && row.includes(">Ukryj</button>"), `visible tile has Hide button for ${id}`);
    const upButton = row.match(new RegExp(`<button[^>]*data-layout-move-up="${id}"[^>]*>`))[0];
    const downButton = row.match(new RegExp(`<button[^>]*data-layout-move-down="${id}"[^>]*>`))[0];
    ok(upButton.includes(`aria-label="Przesuń w górę: ${label}"`) && upButton.includes('type="button"') && row.includes('data-icon="mdi:arrow-up"'), `move up button labelled for ${id}`);
    ok(downButton.includes(`aria-label="Przesuń w dół: ${label}"`) && downButton.includes('type="button"') && row.includes('data-icon="mdi:arrow-down"'), `move down button labelled for ${id}`);
    ok((index === 0) === upButton.includes(" disabled aria-disabled=\"true\""), `up button boundary state for ${id}`);
    ok((index === 5) === downButton.includes(" disabled aria-disabled=\"true\""), `down button boundary state for ${id}`);
    const order = [row.indexOf("data-layout-drag-handle"), row.indexOf("po-layout-editor-name"), row.indexOf("po-layout-visibility-btn"), row.indexOf("data-layout-move-up"), row.indexOf("data-layout-move-down")];
    ok(order.every((value) => value > 0) && order.every((value, i) => i === 0 || value > order[i - 1]), `row order is handle, name, visibility, up, down for ${id}`);
  }
  const historyRow = rowHtml(editor, "history");
  ok(historyRow.includes(`title="${I.STRINGS.pl.editor_show_history_hint}"`), "history visibility control keeps legacy hint");
  ok(!editorHtml.includes('data-key="show_history"'), "legacy checkbox is no longer rendered in the layout editor");

  const englishEditor = makeEditor({ language: "en" });
  const englishHtml = englishEditor.shadowRoot.innerHTML;
  const englishRow = rowHtml(englishEditor, "battery_runtime");
  ok(englishHtml.includes("Manage tile visibility and order"), "English layout hint rendered");
  ok(englishRow.includes('aria-label="Hide: Battery backup time"') && englishRow.includes(">Hide</button>"), "English Hide button rendered");
  ok(englishRow.includes('aria-label="Move up: Battery backup time"') && englishRow.includes('aria-label="Move down: Battery backup time"') && englishRow.includes('aria-label="Drag to reorder: Battery backup time"'), "English move and drag labels rendered");
  englishEditor._onLayoutVisibilityToggle({ currentTarget: { dataset: { layoutVisible: "battery_runtime", focusKey: "layout-visible-battery_runtime" } } });
  const englishHiddenRow = rowHtml(englishEditor, "battery_runtime");
  ok(englishHiddenRow.includes('aria-label="Show: Battery backup time"') && englishHiddenRow.includes(">Show</button>") && englishHiddenRow.includes('data-visible="false"'), "English Show button rendered after hiding");

  // Toggle visibility: immediate emit, hidden item stays in order, re-show restores the same slot.
  editorEvents.length = 0;
  editor._onLayoutVisibilityToggle({ currentTarget: { dataset: { layoutVisible: "availability", focusKey: "layout-visible-availability" } } });
  ok(editorEvents.length === 1 && editor.lastEvent && editor.lastEvent.type === "config-changed", "visibility toggle emits config-changed immediately");
  deepEqual(editorEvents[0].layout.hidden, ["availability"], "hide persists hidden element");
  deepEqual(editorEvents[0].layout.order, ["power_source", "outage_status", "battery_runtime", "history", "availability", "statistics"], "hidden element keeps saved order position");
  ok(editorEvents[0].show_history === true, "hiding another tile leaves show_history unchanged");
  let row = rowHtml(editor, "availability");
  ok(row.includes('data-layout-visible-state="hidden"') && row.includes("po-layout-editor-row--hidden"), "row reflects hidden visibility state");
  ok(row.includes('aria-label="Pokaż: Dostępność zasilania"') && row.includes('data-visible="false"') && row.includes(">Pokaż</button>"), "hidden tile has Show button");

  // One-step reorder preserves visibility and emits immediately.
  editor._onLayoutMoveClick({ currentTarget: { dataset: { layoutMoveUp: "statistics" } } }, "up");
  deepEqual(editorEvents.at(-1).layout.order, ["power_source", "outage_status", "battery_runtime", "history", "statistics", "availability"], "moving up swaps exactly one adjacent row");
  deepEqual(editorEvents.at(-1).layout.hidden, ["availability"], "reorder preserves hidden tiles");
  ok(editorEvents.at(-1).show_history === true, "reorder preserves legacy history visibility");
  const statisticsRow = rowHtml(editor, "statistics");
  ok(statisticsRow.includes('data-layout-move-up="statistics"') && !statisticsRow.match(/data-layout-move-up="statistics"[^>]*disabled/), "moved row up button remains enabled after single-step move");
  ok(rowHtml(editor, "availability").match(/data-layout-move-down="availability"[^>]*disabled/), "new last row disables move down");
  editor._onLayoutMoveClick({ currentTarget: { dataset: { layoutMoveDown: "power_source" } } }, "down");
  deepEqual(editorEvents.at(-1).layout.order, ["outage_status", "power_source", "battery_runtime", "history", "statistics", "availability"], "moving down swaps exactly one adjacent row");
  deepEqual(editorEvents.at(-1).layout.hidden, ["availability"], "move down preserves hidden tiles");
  ok(rowHtml(editor, "outage_status").match(/data-layout-move-up="outage_status"[^>]*disabled/), "new first row disables move up");
  ok(rowHtml(editor, "power_source").includes('aria-label="Ukryj: Źródło zasilania"'), "reorder does not toggle visibility");

  editor._onLayoutMoveClick({ currentTarget: { dataset: { layoutMoveUp: "power_source" } } }, "up");
  deepEqual(editorEvents.at(-1).layout.order, ["power_source", "outage_status", "battery_runtime", "history", "statistics", "availability"], "moving back up swaps one position again");
  const beforeBoundary = editorEvents.length;
  editor._onLayoutMoveClick({ currentTarget: { dataset: { layoutMoveUp: "power_source" } } }, "up");
  editor._onLayoutMoveClick({ currentTarget: { dataset: { layoutMoveDown: "availability" } } }, "down");
  equal(editorEvents.length, beforeBoundary, "boundary move buttons do nothing even if invoked");
  deepEqual(editor.getConfig().layout.order, ["power_source", "outage_status", "battery_runtime", "history", "statistics", "availability"], "boundary positions remain stable");

  // Re-show hidden tile at remembered position.
  editor._onLayoutVisibilityToggle({ currentTarget: { dataset: { layoutVisible: "availability", focusKey: "layout-visible-availability" } } });
  deepEqual(editorEvents.at(-1).layout.hidden, [], "show restores visibility");
  deepEqual(editorEvents.at(-1).layout.order, ["power_source", "outage_status", "battery_runtime", "history", "statistics", "availability"], "show keeps remembered order");
  row = rowHtml(editor, "availability");
  ok(row.includes('data-layout-visible-state="visible"') && row.includes('aria-label="Ukryj: Dostępność zasilania"') && row.includes(">Ukryj</button>"), "shown tile has Hide button again");

  // Hidden rows still reorder independently; history visibility stays synchronized with legacy flag.
  editor._onLayoutVisibilityToggle({ currentTarget: { dataset: { layoutVisible: "history" } } });
  editor._onLayoutVisibilityToggle({ currentTarget: { dataset: { layoutVisible: "battery_runtime" } } });
  deepEqual(editorEvents.at(-1).layout.hidden, ["battery_runtime", "history"], "multiple hidden tiles kept in order");
  ok(editorEvents.at(-1).show_history === false, "hiding history syncs legacy flag");
  editor._onLayoutMoveClick({ currentTarget: { dataset: { layoutMoveUp: "battery_runtime" } } }, "up");
  deepEqual(editorEvents.at(-1).layout.order, ["power_source", "battery_runtime", "outage_status", "history", "statistics", "availability"], "hidden tile can move up one position");
  deepEqual(editorEvents.at(-1).layout.hidden, ["battery_runtime", "history"], "moving hidden tile keeps it hidden");
  ok(editorEvents.at(-1).show_history === false, "moving hidden history keeps show_history false");
  editor._onLayoutVisibilityToggle({ currentTarget: { dataset: { layoutVisible: "history" } } });
  ok(editorEvents.at(-1).show_history === true && editorEvents.at(-1).layout.hidden.includes("battery_runtime") && !editorEvents.at(-1).layout.hidden.includes("history"), "showing history updates only its visibility");
  editor._onLayoutMoveClick({ currentTarget: { dataset: { layoutMoveDown: "history" } } }, "down");
  deepEqual(editorEvents.at(-1).layout.order, ["power_source", "battery_runtime", "outage_status", "statistics", "history", "availability"], "visible history moves down one position");
  deepEqual(editorEvents.at(-1).layout.hidden, ["battery_runtime"], "moving visible tile preserves hidden tile state");
  ok(rowHtml(editor, "battery_runtime").includes('aria-label="Pokaż: Czas podtrzymania"') && rowHtml(editor, "history").includes('aria-label="Ukryj: Ostatnie awarie"'), "mixed hidden/visible rows show correct dynamic labels");

  // Reopen editor and render the real card from the same exported configuration.
  const savedConfig = editor.getConfig();
  const reopenedEditor = makeEditor(savedConfig);
  deepEqual(reopenedEditor.getConfig().layout, savedConfig.layout, "layout round-trips through editor reopen");
  equal(reopenedEditor.shadowRoot.innerHTML.indexOf('data-layout-row="power_source"') < reopenedEditor.shadowRoot.innerHTML.indexOf('data-layout-row="battery_runtime"'), true, "editor row order restored after reopen");
  ok(rowHtml(reopenedEditor, "battery_runtime").includes('aria-label="Pokaż: Czas podtrzymania"') && rowHtml(reopenedEditor, "history").includes(">Ukryj</button>"), "visibility restored after editor reopen");
  const rendered = viewFor(makeHass(), savedConfig);
  const visibleRoles = ["power-source", "outage-status", "statistics", "history", "availability"];
  const visiblePositions = visibleRoles.map((role) => rendered.html.indexOf(`data-role="${role}"`));
  ok(visiblePositions.every((value) => value > 0) && visiblePositions.every((value, i) => i === 0 || value > visiblePositions[i - 1]), "real card renders visible tiles in saved order");
  ok(!rendered.html.includes('data-role="battery-runtime"'), "hidden tile is not rendered in real card after reopen");
  ok(rendered.html.includes('data-layout-order="power_source outage_status statistics history availability"'), "card layout order excludes hidden tile but preserves visible sequence");
  ok(JSON.stringify(I.normalizeConfig(JSON.parse(JSON.stringify(savedConfig))).layout) === JSON.stringify(savedConfig.layout), "YAML-serialized layout config round-trips unchanged");

  // Legacy show_history handler still synchronizes the independent layout model.
  const legacyEditor = makeEditor({ language: "pl" });
  legacyEditor._onBaseChange({ currentTarget: { dataset: { key: "show_history" }, type: "checkbox", checked: false } });
  equal(legacyEditor.lastEvent.detail.config.show_history, false, "legacy show_history=false still fills hidden list");
  deepEqual(legacyEditor.lastEvent.detail.config.layout.hidden, ["history"], "legacy handler keeps hidden history in layout");
  legacyEditor._onBaseChange({ currentTarget: { dataset: { key: "show_history" }, type: "checkbox", checked: true } });
  equal(legacyEditor.lastEvent.detail.config.show_history, true, "legacy show_history=true still restores history");
  deepEqual(legacyEditor.lastEvent.detail.config.layout.hidden, [], "legacy handler removes hidden history");

  // Drag event handlers: dragging visible tile to list end reorders without touching visibility.
  const dragEditor = makeEditor({ language: "pl" });
  dragEditor.setConfig(dragEditor.getConfig());
  dragEditor.hass = null;
  const rows = ["power_source", "outage_status", "battery_runtime", "history", "availability", "statistics"].map((id, index) => ({
    attrs: { "data-layout-row": id },
    classes: new Set(),
    getAttribute(name) { return this.attrs[name] || ""; },
    setAttribute(name, value) { this.attrs[name] = String(value); },
    removeAttribute(name) { delete this.attrs[name]; },
    getBoundingClientRect() { return { top: index * 100, bottom: index * 100 + 100, height: 100 }; },
    classList: {
      toggle(name, enabled) { if (enabled) this.owner.classes.add(name); else this.owner.classes.delete(name); },
      add(name) { this.owner.classes.add(name); },
      remove(name) { this.owner.classes.delete(name); },
    },
  }));
  for (const item of rows) item.classList.owner = item;
  const list = { querySelectorAll(selector) { return selector === "[data-layout-row]" ? rows : []; } };
  dragEditor._layoutList = () => list;
  const handle = { parentNode: rows[0] };
  const dataTransfer = { effectAllowed: "", dropEffect: "", data: {}, setData(type, value) { this.data[type] = value; } };
  dragEditor._onLayoutDragStart({ currentTarget: handle, dataTransfer });
  equal(dragEditor._layoutDraggingId, "power_source", "dragstart records dragged row");
  equal(dataTransfer.data["text/plain"], "power_source", "dragstart stores dragged identifier");
  ok(rows[0].classes.has("po-layout-editor-row--dragging"), "dragged row gets visual dragging class");
  const targetRow = rows[5];
  let prevented = false;
  dragEditor._onLayoutDragOver({ target: targetRow, clientY: 550, dataTransfer, preventDefault() { prevented = true; } });
  ok(prevented && dragEditor._layoutDropTarget && dragEditor._layoutDropTarget.id === "statistics" && dragEditor._layoutDropTarget.position === "after", "dragover resolves drop position after target midpoint");
  ok(rows[5].classes.has("po-layout-editor-row--drop-after") && rows[5].getAttribute("data-drop-position") === "after", "drop destination marked clearly");
  dragEditor._onLayoutDrop({ target: targetRow, clientY: 550, preventDefault() {} });
  deepEqual(dragEditor.getConfig().layout.order, ["outage_status", "battery_runtime", "history", "availability", "statistics", "power_source"], "drop at end moves dragged row to new position");
  deepEqual(dragEditor.getConfig().layout.hidden, [], "drag drop does not change visibility");
  equal(dragEditor._layoutDraggingId, "", "drop clears drag state");
  ok(!rows[0].classes.has("po-layout-editor-row--dragging") && !rows[5].classes.has("po-layout-editor-row--drop-after"), "drop clears visual drag indicators");
  ok(!dragEditor.lastEvent.detail.config.layout.hidden.includes("power_source"), "drag drop does not activate visibility button");

  // Layout editor is responsive without horizontal scrolling.
  ok(/\.po-layout-editor-row\s*\{[^}]*grid-template-columns:\s*36px\s+minmax\(0,\s*1fr\)\s+auto\s+36px\s+36px/.test(css), "editor layout row fits handle, name, visibility and move buttons in one row");
  ok(/\.po-layout-drag-handle\s*\{[^}]*cursor:\s*grab[^}]*user-select:\s*none/.test(css) && /\.po-layout-editor-row--dragging\s*\{[^}]*background:\s*var\(--po-surface-raised\)/.test(css), "drag handle and dragging row use shared tokens");
  ok(/\.po-layout-editor-row--drop-before\s*\{[^}]*box-shadow:\s*inset 0 2px 0 var\(--po-accent\)/.test(css) && /\.po-layout-editor-row--drop-after\s*\{[^}]*box-shadow:\s*inset 0 -2px 0 var\(--po-accent\)/.test(css), "drop destination is marked with the shared accent token without layout shift");
  ok(/\.po-layout-move-btn:hover:not\(:disabled\)[\s\S]*?\.po-layout-move-btn:active:not\(:disabled\)[\s\S]*?\.po-layout-move-btn:focus-visible\s*\{[^}]*outline:\s*2px solid var\(--po-focus\)[\s\S]*?\.po-layout-move-btn:disabled\s*\{[^}]*color:\s*var\(--po-disabled-ink\)/.test(css), "layout action buttons use tokenised hover, active, focus-visible and disabled states");
  ok(/@container po-editor \(max-width: 380px\)[\s\S]*?\.po-layout-editor-row/.test(css), "editor layout row tightens on mobile widths");
  ok(!css.includes("po-layout-visible-input") && !css.includes("po-layout-position-select"), "obsolete checkbox and position select styles removed");
  ok(/@container po-card \(max-width: 340px\)[\s\S]*?\.po-runtime-details\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\)/.test(css), "runtime parameters can stack on very narrow cards while keeping two columns on mobile 390px");
}


// ---------------------------------------------------------------------------
// 3.1.2: persistent, per-instance history disclosure state + safe local storage
// ---------------------------------------------------------------------------
{
  function memoryStorage() {
    const map = new Map();
    return {
      map,
      getItem(key) { return map.has(key) ? map.get(key) : null; },
      setItem(key, value) { map.set(String(key), String(value)); },
      removeItem(key) { map.delete(key); },
      clear() { map.clear(); },
    };
  }
  const previousStorageDescriptor = Object.getOwnPropertyDescriptor(context.window, "localStorage");
  const storage = memoryStorage();
  context.window.localStorage = storage;

  ok(I.normalizeInstanceId("po-abc12345") === "po-abc12345", "valid generated instance ID accepted");
  equal([I.normalizeInstanceId(""), I.normalizeInstanceId("short"), I.normalizeInstanceId("BAD ID!"), I.normalizeInstanceId(null), I.normalizeInstanceId("x".repeat(70))], ["", "", "", "", ""], "malformed instance IDs ignored");
  const generatedA = I.generateInstanceId();
  const generatedB = I.generateInstanceId();
  ok(/^po-[a-z0-9-]{8,61}$/.test(generatedA) && /^po-[a-z0-9-]{8,61}$/.test(generatedB) && generatedA !== generatedB, "instance IDs are generated automatically and uniquely");
  ok(I.historyStateStorageKey("po-card-a") !== I.historyStateStorageKey("po-card-b"), "each instance has its own local storage key");
  ok(I.historyStateStorageKey("po-card-a").startsWith("power-outages-card.ui.v1."), "UI state storage is namespaced in the browser");
  equal([I.readPersistedHistoryExpanded("po-missing-card")], [true], "missing persisted state defaults to expanded");
  ok(I.writePersistedHistoryExpanded("po-state-card", false, storage) && I.readPersistedHistoryExpanded("po-state-card", storage) === false, "collapsed state written and read back");
  ok(I.writePersistedHistoryExpanded("po-state-card", true, storage) && I.readPersistedHistoryExpanded("po-state-card", storage) === true, "expanded state written and read back");
  storage.setItem(I.historyStateStorageKey("po-corrupt-card"), "{not json");
  equal(I.readPersistedHistoryExpanded("po-corrupt-card", storage), true, "corrupt local storage value falls back to expanded");
  storage.setItem(I.historyStateStorageKey("po-wrong-shape"), JSON.stringify({ historyExpanded: "no" }));
  equal(I.readPersistedHistoryExpanded("po-wrong-shape", storage), true, "wrongly typed local storage value falls back to expanded");
  const throwingStorage = { getItem() { throw new Error("blocked"); }, setItem() { throw new Error("quota"); } };
  equal(I.readPersistedHistoryExpanded("po-throw-card", throwingStorage), true, "throwing storage read falls back to expanded");
  equal(I.writePersistedHistoryExpanded("po-throw-card", false, throwingStorage), false, "throwing storage write is swallowed");

  // Card instance: generated ID, preserved on config edits and advertised through config-changed.
  const cardA = new I.PowerOutagesCard();
  cardA.setConfig({ title: "History A", language: "pl" });
  const idA = cardA.getConfig().instance_id;
  ok(/^po-[a-z0-9-]{8,61}$/.test(idA), "card gets an automatic instance_id in its exported config");
  cardA._isConnected = true;
  cardA.lastEvent = null;
  cardA.setConfig({ title: "History A edited", language: "pl" });
  equal(cardA.getConfig().instance_id, idA, "editing card configuration preserves the generated instance ID");
  ok(cardA.lastEvent && cardA.lastEvent.type === "config-changed" && cardA.lastEvent.detail.config.instance_id === idA, "card advertises generated instance_id to Lovelace via config-changed");
  cardA.setConfig(cardA.getConfig());
  equal(cardA.getConfig().instance_id, idA, "config round-trip preserves the instance ID");
  cardA.hass = makeHass();
  const toggleA = cardA.shadowRoot.querySelector("[data-action='toggle-history']");
  toggleA.listeners.click();
  equal(cardA._historyExpanded, false, "click collapses history on instance A");
  equal(I.readPersistedHistoryExpanded(idA, storage), false, "collapsed state persisted in localStorage for instance A");

  // Simulated refresh: old instance gone, new card with the same original config (no saved ID).
  cardA.disconnectedCallback();
  const cardAReloaded = new I.PowerOutagesCard();
  cardAReloaded.setConfig({ title: "History A", language: "pl" });
  cardAReloaded.hass = makeHass();
  equal(cardAReloaded._historyExpanded, false, "history remains collapsed after simulated page refresh");
  ok(cardAReloaded.shadowRoot.innerHTML.includes('aria-expanded="false"') && cardAReloaded.shadowRoot.innerHTML.includes('id="po-history-body" role="region" aria-labelledby="po-history-title" hidden'), "reloaded collapsed history body is hidden");
  equal(cardAReloaded.getConfig().instance_id, idA, "reload adopts the persisted instance identity when config was not yet saved");

  // Expand again, save, refresh with explicit saved config.
  const toggleAReloaded = cardAReloaded.shadowRoot.querySelector("[data-action='toggle-history']");
  toggleAReloaded.listeners.click();
  equal(cardAReloaded._historyExpanded, true, "second click expands persisted history");
  equal(I.readPersistedHistoryExpanded(idA, storage), true, "expanded state persisted in localStorage");
  const savedConfig = cardAReloaded.getConfig();
  cardAReloaded.disconnectedCallback();
  const cardASaved = new I.PowerOutagesCard();
  cardASaved.setConfig(savedConfig);
  cardASaved.hass = makeHass();
  ok(cardASaved._historyExpanded === true && cardASaved.getConfig().instance_id === idA, "explicit saved config restores expanded state and identity");

  // Collapsed with explicit saved config; separate instance B stays expanded; different keys.
  const idB = "po-independent-card-b";
  const cardB = new I.PowerOutagesCard();
  cardB.setConfig({ title: "History B", language: "pl", instance_id: idB });
  cardB.hass = makeHass();
  equal(cardB._historyExpanded, true, "second independent instance starts expanded");
  cardASaved.hass = makeHass();
  cardASaved.shadowRoot.querySelector("[data-action='toggle-history']").listeners.click();
  equal(cardASaved._historyExpanded, false, "instance A collapsed with saved config");
  equal(cardB._historyExpanded, true, "collapsing instance A does not affect instance B");
  equal(I.readPersistedHistoryExpanded(idB, storage), true, "instance B storage unchanged");
  cardB.shadowRoot.querySelector("[data-action='toggle-history']").listeners.click();
  equal(cardB._historyExpanded, false, "instance B can be collapsed independently");
  equal(I.readPersistedHistoryExpanded(idA, storage), false, "instance A remains collapsed while B changes");
  cardASaved.disconnectedCallback();
  cardB.disconnectedCallback();
  const cardBReloaded = new I.PowerOutagesCard();
  cardBReloaded.setConfig({ title: "History B", language: "pl", instance_id: idB });
  cardBReloaded.hass = makeHass();
  equal(cardBReloaded._historyExpanded, false, "instance B's independent collapsed state survives reload");
  cardBReloaded.disconnectedCallback();

  // Two simultaneous cards with identical configs receive different identities and states.
  const twinA = new I.PowerOutagesCard();
  const twinB = new I.PowerOutagesCard();
  twinA.setConfig({ title: "Twin card", language: "pl" });
  twinB.setConfig({ title: "Twin card", language: "pl" });
  ok(twinA.getConfig().instance_id !== twinB.getConfig().instance_id, "identical concurrent cards receive distinct instance IDs");
  twinA.hass = makeHass();
  twinB.hass = makeHass();
  twinA.shadowRoot.querySelector("[data-action='toggle-history']").listeners.click();
  equal(twinA._historyExpanded, false, "twin card A collapses");
  equal(twinB._historyExpanded, true, "twin card B remains expanded");
  twinA.disconnectedCallback();
  twinB.disconnectedCallback();

  // Saved config with collapsed state survives reload.
  const explicitId = "po-explicit-check-001";
  const explicitCard = new I.PowerOutagesCard();
  explicitCard.setConfig({ title: "Explicit", language: "pl", instance_id: explicitId });
  explicitCard.hass = makeHass();
  explicitCard.shadowRoot.querySelector("[data-action='toggle-history']").listeners.click();
  explicitCard.disconnectedCallback();
  const explicitReloaded = new I.PowerOutagesCard();
  explicitReloaded.setConfig({ title: "Explicit edited", language: "pl", instance_id: explicitId });
  explicitReloaded.hass = makeHass();
  equal(explicitReloaded._historyExpanded, false, "saved collapsed state restored for explicit instance after config edit");
  explicitReloaded.shadowRoot.querySelector("[data-action='toggle-history']").listeners.click();
  explicitReloaded.disconnectedCallback();

  // Runtime disclosure state uses the same per-instance localStorage convention under a separate .runtime key.
  ok(I.runtimeStateStorageKey("po-card-a") !== I.historyStateStorageKey("po-card-a") && I.runtimeStateStorageKey("po-card-a").endsWith(".runtime") && I.runtimeStateStorageKey("po-card-a").startsWith("power-outages-card.ui.v1."), "runtime state has its own namespaced storage key");
  equal([I.readPersistedRuntimeExpanded("po-missing-runtime")], [true], "missing runtime state defaults to expanded");
  ok(I.writePersistedRuntimeExpanded("po-runtime-state", false, storage) && I.readPersistedRuntimeExpanded("po-runtime-state", storage) === false, "collapsed runtime state written and read back");
  ok(I.writePersistedRuntimeExpanded("po-runtime-state", true, storage) && I.readPersistedRuntimeExpanded("po-runtime-state", storage) === true, "expanded runtime state written and read back");
  storage.setItem(I.runtimeStateStorageKey("po-corrupt-runtime"), "{not json");
  equal(I.readPersistedRuntimeExpanded("po-corrupt-runtime", storage), true, "corrupt runtime storage falls back to expanded");
  storage.setItem(I.runtimeStateStorageKey("po-wrong-runtime-shape"), JSON.stringify({ runtimeExpanded: "no" }));
  equal(I.readPersistedRuntimeExpanded("po-wrong-runtime-shape", storage), true, "wrongly typed runtime storage falls back to expanded");
  equal(I.readPersistedRuntimeExpanded("po-throw-runtime", throwingStorage), true, "throwing storage read falls back to expanded runtime state");
  equal(I.writePersistedRuntimeExpanded("po-throw-runtime", false, throwingStorage), false, "throwing storage write is swallowed for runtime state");

  const runtimeCard = new I.PowerOutagesCard();
  runtimeCard.setConfig({ title: "Runtime A", language: "pl" });
  const runtimeId = runtimeCard.getConfig().instance_id;
  runtimeCard.hass = makeHass();
  const runtimeInitialHtml = runtimeCard.shadowRoot.innerHTML;
  const runtimeToggle = runtimeCard.shadowRoot.querySelector("[data-action='toggle-runtime-details']");
  ok(runtimeCard._runtimeDetailsExpanded === true && runtimeInitialHtml.includes('aria-expanded="true"') && runtimeInitialHtml.includes('aria-label="Ukryj dodatkowe parametry"'), "runtime disclosure starts expanded with matching arrow semantics");
  runtimeToggle.listeners.click();
  equal(runtimeCard._runtimeDetailsExpanded, false, "runtime click collapses parameters");
  equal(I.readPersistedRuntimeExpanded(runtimeId, storage), false, "collapsed runtime state persisted for its instance");
  equal(I.readPersistedHistoryExpanded(runtimeId, storage), true, "runtime toggle does not overwrite history preference");
  equal(storage.getItem(I.historyStateStorageKey(runtimeId)), null, "runtime-only persistence does not create a history state entry");
  ok(runtimeToggle.attrs["aria-expanded"] === "false" && runtimeToggle.attrs["aria-label"] === "Pokaż dodatkowe parametry" && runtimeCard.shadowRoot.querySelector("#po-runtime-details").hidden === true, "collapsed runtime disclosure updates ARIA and hides details");
  runtimeCard.disconnectedCallback();
  const runtimeReloaded = new I.PowerOutagesCard();
  runtimeReloaded.setConfig({ title: "Runtime A", language: "pl" });
  runtimeReloaded.hass = makeHass();
  equal(runtimeReloaded.getConfig().instance_id, runtimeId, "runtime-only reload adopts the persisted instance identity without saved config");
  equal(runtimeReloaded._runtimeDetailsExpanded, false, "collapsed runtime parameters remain hidden after simulated refresh");
  equal(runtimeReloaded._historyExpanded, true, "history remains expanded when only runtime state was saved");
  const runtimeReloadedHtml = runtimeReloaded.shadowRoot.innerHTML;
  ok(runtimeReloadedHtml.includes('aria-expanded="false"') && runtimeReloadedHtml.includes('aria-label="Pokaż dodatkowe parametry"') && runtimeReloadedHtml.includes('id="po-runtime-details" aria-label="Szczegóły czasu podtrzymania" hidden'), "reloaded runtime disclosure renders collapsed with hidden parameters");
  runtimeReloaded.shadowRoot.querySelector("[data-action='toggle-runtime-details']").listeners.click();
  equal(runtimeReloaded._runtimeDetailsExpanded, true, "second click expands persisted runtime parameters");
  equal(I.readPersistedRuntimeExpanded(runtimeId, storage), true, "expanded runtime state persisted");
  const runtimeSaved = runtimeReloaded.getConfig();
  runtimeReloaded.disconnectedCallback();
  const runtimeSavedReload = new I.PowerOutagesCard();
  runtimeSavedReload.setConfig(runtimeSaved);
  runtimeSavedReload.hass = makeHass();
  ok(runtimeSavedReload._runtimeDetailsExpanded === true && runtimeSavedReload.getConfig().instance_id === runtimeId, "explicit saved config restores expanded runtime state and identity");
  runtimeSavedReload.disconnectedCallback();

  // Independent runtime instances and history/runtime keys do not interfere.
  const runtimeB = new I.PowerOutagesCard();
  runtimeB.setConfig({ title: "Runtime B", language: "pl", instance_id: "po-runtime-independent-b" });
  runtimeB.hass = makeHass();
  const runtimeA2 = new I.PowerOutagesCard();
  runtimeA2.setConfig({ title: "Runtime A2", language: "pl", instance_id: "po-runtime-independent-a" });
  runtimeA2.hass = makeHass();
  runtimeA2.shadowRoot.querySelector("[data-action='toggle-runtime-details']").listeners.click();
  runtimeB.shadowRoot.querySelector("[data-action='toggle-history']").listeners.click();
  equal([runtimeA2._runtimeDetailsExpanded, runtimeB._runtimeDetailsExpanded], [false, true], "runtime collapse stays isolated to card instance A");
  equal([runtimeA2._historyExpanded, runtimeB._historyExpanded], [true, false], "history collapse stays isolated from runtime state");
  equal([I.readPersistedRuntimeExpanded("po-runtime-independent-a", storage), I.readPersistedRuntimeExpanded("po-runtime-independent-b", storage)], [false, true], "runtime storage keys remain independent between instances");
  equal([I.readPersistedHistoryExpanded("po-runtime-independent-a", storage), I.readPersistedHistoryExpanded("po-runtime-independent-b", storage)], [true, false], "history storage entries remain independent and untouched by runtime save");
  runtimeA2.disconnectedCallback();
  runtimeB.disconnectedCallback();

  // Blocked localStorage (private mode / SecurityError) never blocks runtime rendering or toggling.
  Object.defineProperty(context.window, "localStorage", { configurable: true, get() { throw new Error("SecurityError"); } });
  let blockedRuntimeError = null;
  try {
    const blockedRuntimeCard = new I.PowerOutagesCard();
    blockedRuntimeCard.setConfig({ title: "Blocked runtime storage", language: "pl" });
    blockedRuntimeCard.hass = makeHass();
    blockedRuntimeCard.shadowRoot.querySelector("[data-action='toggle-runtime-details']").listeners.click();
    equal(blockedRuntimeCard._runtimeDetailsExpanded, false, "runtime toggle still works in memory when localStorage is blocked");
    blockedRuntimeCard.shadowRoot.querySelector("[data-action='toggle-runtime-details']").listeners.click();
    equal(blockedRuntimeCard._runtimeDetailsExpanded, true, "runtime expand works in memory when localStorage is blocked");
    blockedRuntimeCard.disconnectedCallback();
  } catch (error) {
    blockedRuntimeError = error;
  }
  ok(blockedRuntimeError === null, "blocked localStorage does not throw during runtime toggle");
  if (previousStorageDescriptor) Object.defineProperty(context.window, "localStorage", previousStorageDescriptor);
  else delete context.window.localStorage;

  // Browser storage removed entirely -> default expanded.
  storage.clear();
  const clearedCard = new I.PowerOutagesCard();
  clearedCard.setConfig({ title: "Explicit", language: "pl", instance_id: explicitId });
  equal(clearedCard._historyExpanded, true, "cleared browser storage falls back to default expanded");
  clearedCard.disconnectedCallback();

  // Blocked localStorage (private mode / SecurityError) never blocks rendering or toggling.
  Object.defineProperty(context.window, "localStorage", { configurable: true, get() { throw new Error("SecurityError"); } });
  let blockedError = null;
  try {
    const blockedCard = new I.PowerOutagesCard();
    blockedCard.setConfig({ title: "Blocked storage", language: "pl" });
    blockedCard.hass = makeHass();
    ok(blockedCard.shadowRoot.innerHTML.includes("Ostatnie awarie"), "card renders with localStorage blocked");
    blockedCard.shadowRoot.querySelector("[data-action='toggle-history']").listeners.click();
    equal(blockedCard._historyExpanded, false, "toggle still works in memory when localStorage is blocked");
    blockedCard.shadowRoot.querySelector("[data-action='toggle-history']").listeners.click();
    equal(blockedCard._historyExpanded, true, "expand works in memory when localStorage is blocked");
    blockedCard.disconnectedCallback();
  } catch (error) {
    blockedError = error;
  }
  ok(blockedError === null, "blocked localStorage does not throw during card render or toggle");
  if (previousStorageDescriptor) Object.defineProperty(context.window, "localStorage", previousStorageDescriptor);
  else delete context.window.localStorage;
  ok(I.exportCardConfig({ instance_id: "po-editor-keep-001", title: "Kept" }).instance_id === "po-editor-keep-001", "editor/export round-trip preserves instance_id");
  equal(I.normalizeConfig({ instance_id: "not valid!" }).instance_id, undefined, "invalid instance_id is ignored by configuration normalization");
}

// ---------------------------------------------------------------------------
// 3.1.2: local runtime countdown helpers (no backend requests per second)
// ---------------------------------------------------------------------------
{
  const card = new I.PowerOutagesCard();
  card.setConfig({ title: "Countdown", language: "pl", runtime: { capacity_source: "manual", capacity_value: 16 } });
  const baseNow = 100000;
  card._setRuntimeAnchorFromData({ available: true, seconds: 20160, mode: "calculated" }, baseNow);
  ok(card._runtimeAnchor && card._runtimeAnchor.deadlineMs === baseNow + 20160 * 1000, "runtime result sets a local countdown endpoint from the receipt timestamp");
  equal([card._remainingRuntimeSeconds(baseNow), card._remainingRuntimeSeconds(baseNow + 500), card._remainingRuntimeSeconds(baseNow + 1000), card._remainingRuntimeSeconds(baseNow + 1500)], [20160, 20160, 20159, 20159], "countdown is derived from the anchor and changes once per second");
  equal(card._withRuntimeCountdown({ available: true, seconds: 20160 }, baseNow + 2000).seconds, 20158, "displayed runtime seconds follow local elapsed time");
  equal(card._remainingRuntimeSeconds(baseNow + 20160 * 1000), 0, "countdown reaches zero at the endpoint");
  equal(card._remainingRuntimeSeconds(baseNow + 20160 * 1000 + 5000), 0, "countdown never goes negative");
  card._setRuntimeAnchorFromData({ available: false, seconds: null }, baseNow);
  equal([card._runtimeAnchor, card._remainingRuntimeSeconds(baseNow)], [null, null], "unavailable runtime clears the local countdown");
  equal(card._withRuntimeCountdown({ available: false, seconds: null }, baseNow).available, false, "unavailable data unchanged by countdown");
}

// ---------------------------------------------------------------------------
// 3.1.2: availability ring edge cases derive from the same period values as text
// ---------------------------------------------------------------------------
{
  const ringStates = {
    "sensor.power_outages_uptime_today": state("0", { uptime_text: "0,00%", outage_seconds: 86400, count: 1, warnings: [] }),
    "sensor.power_outages_uptime_month": state("50", { uptime_text: "50,00%", outage_seconds: 100, count: 1, warnings: [] }),
    "sensor.power_outages_uptime_year": state("100", { uptime_text: "100,00%", outage_seconds: 0, count: 0, warnings: [] }),
  };
  const edge = viewFor(makeHass(ringStates), {});
  const ringGroups = edge.html.match(/<g class="po-ring[^>]*>[\s\S]*?<\/g>/g) || [];
  equal(ringGroups.length, 3, "three ring groups rendered");
  ok(ringGroups[0].includes('data-period="today"') && ringGroups[0].includes('data-percent="0"') && !ringGroups[0].includes("po-ring-arc"), "0% ring draws no filled arc");
  ok(ringGroups[1].includes('data-period="month"') && ringGroups[1].includes('data-percent="50"') && ringGroups[1].includes('stroke-dashoffset="50.000"') && !ringGroups[1].includes("po-ring-arc--full"), "50% ring draws a half-circle rounded arc");
  ok(ringGroups[2].includes('data-period="year"') && ringGroups[2].includes('data-percent="100"') && ringGroups[2].includes('stroke-dashoffset="0.000"') && ringGroups[2].includes("po-ring-arc--full") && ringGroups[2].includes("stroke-linecap") === false, "100% ring is full and closes with butt caps");
  ok(ringGroups[0].includes('r="22"') && ringGroups[1].includes('r="36"') && ringGroups[2].includes('r="50"'), "today/month/year radii map to inner, middle and outer rings");
  ok(edge.html.includes('class="po-availability-number">0,00</span>') && edge.html.includes('class="po-availability-number">50,00</span>') && edge.html.includes('class="po-availability-number">100,00</span>'), "legend text uses the same source percentages as rings");

  const nearFull = viewFor(makeHass({
    "sensor.power_outages_uptime_today": state("99.85", { uptime_text: "99,85%", outage_seconds: 1, count: 1, warnings: [] }),
  }), {});
  ok(nearFull.html.includes('data-period="today" data-state="ok" data-percent="99.85"') && nearFull.html.includes('stroke-dashoffset="0.150"'), "near-100% value produces a proportional almost-full arc");
  const overFull = viewFor(makeHass({
    "sensor.power_outages_uptime_today": state("100.5", { uptime_text: "100,50%", outage_seconds: 0, count: 0, warnings: [] }),
  }), {});
  ok(overFull.html.includes('data-period="today" data-state="ok" data-percent="100"') && overFull.html.includes("po-ring-arc--full"), "values above 100% clamp the ring to a full circle without overflow");
  const negative = viewFor(makeHass({
    "sensor.power_outages_uptime_today": state("-5", { uptime_text: "-5,00%", outage_seconds: 0, count: 0, warnings: [] }),
  }), {});
  const negativeGroups = negative.html.match(/<g class="po-ring[^>]*>[\s\S]*?<\/g>/g) || [];
  ok(negativeGroups[0].includes('data-period="today" data-state="ok" data-percent="0"') && !negativeGroups[0].includes("po-ring-arc"), "negative values clamp the ring to 0% with no arc");
  const unavailable = viewFor(makeHass({
    "sensor.power_outages_uptime_today": state("unavailable", { warnings: [] }),
  }), {});
  ok(unavailable.html.includes('class="po-ring po-ring--today" data-period="today" data-state="unavailable"><circle class="po-ring-track" cx="60" cy="60" r="22"/></g>'), "unavailable period renders only its inner empty track");
  ok(unavailable.html.includes('<span class="po-availability-number">—</span></span><span class="po-availability-caption">Dzisiaj (1 awaria)</span>'), "unavailable period text remains an em dash with its merged period-and-count caption");
}

// ---------------------------------------------------------------------------
// 3.1.5: rolling average chart, Last end time and shared tile contracts
// ---------------------------------------------------------------------------
{
  ok(I.MDI_ICONS["mdi:calendar-clock"] && I.mdiIcon("mdi:calendar-clock", "po-tile-icon").includes('data-icon="mdi:calendar-clock"'), "calendar-clock MDI icon is bundled");
  const evt = (id, start, end, duration, extra = {}) => Object.assign({ id, start, end, duration_seconds: duration, status: end ? "finished" : "ongoing" }, extra);
  equal(I.ROLLING_AVERAGE_WINDOW, 5, "rolling window constant is five");
  equal(I.AVERAGE_CHART_MIN_POINTS, 2, "a line needs at least two completed points");
  equal(I.computeRollingAverageSeries(null), [], "rolling series tolerates non-array input");
  equal(I.computeRollingAverageSeries([evt("a", "2026-01-01T10:00:00Z", "2026-01-01T10:01:00Z", 60)]).map((p) => p.averageSeconds), [60], "a single completed outage yields one point, insufficient for a chart");
  const dirty = [
    evt("active", "2026-01-08T10:00:00Z", null, 900, { status: "ongoing" }),
    evt("ended-flag", "2026-01-07T10:00:00Z", "2026-01-07T10:05:00Z", 300, { status: "ongoing" }),
    evt("no-end", "2026-01-06T10:00:00Z", "", 120),
    evt("bad-start", "not-a-date", "2026-01-05T10:05:00Z", 120),
    evt("bad-end", "2026-01-04T10:00:00Z", "nope", 120),
    evt("missing-duration", "2026-01-03T10:00:00Z", "2026-01-03T10:05:00Z", null),
    evt("negative", "2026-01-02T10:00:00Z", "2026-01-02T10:05:00Z", -5),
    evt("end-before-start", "2026-01-02T10:05:00Z", "2026-01-02T10:00:00Z", 300),
    evt("good", "2026-01-01T10:00:00Z", "2026-01-01T10:01:00Z", 60),
  ];
  const clean = I.computeRollingAverageSeries(dirty);
  equal(clean.map((p) => [p.eventId, p.averageSeconds, p.sampleCount]), [["good", 60, 1]], "rolling series excludes ongoing events, missing/invalid timestamps and invalid durations");
  const seven = [10, 20, 30, 40, 50, 60, 70].map((duration, index) => evt(
    `evt-${index}`,
    `2026-02-${String(index + 1).padStart(2, "0")}T10:00:00Z`,
    `2026-02-${String(index + 1).padStart(2, "0")}T10:${String(Math.floor(duration / 60)).padStart(2, "0")}:${String(duration % 60).padStart(2, "0")}Z`,
    duration,
  ));
  const chronological = I.computeRollingAverageSeries(seven);
  const newestFirst = I.computeRollingAverageSeries([...seven].reverse());
  equal(chronological.map((p) => p.averageSeconds), [10, 15, 20, 25, 30, 40, 50], "rolling average uses at most the last five completed outages");
  equal(chronological.map((p) => p.sampleCount), [1, 2, 3, 4, 5, 5, 5], "rolling window grows to five and then slides");
  equal(newestFirst.map((p) => p.averageSeconds), chronological.map((p) => p.averageSeconds), "newest-first backend history is ordered chronologically before averaging");
  equal(I.computeRollingAverageSeries([
    evt("later", "2026-03-02T10:00:00Z", "2026-03-02T10:00:10Z", 10),
    evt("earlier", "2026-03-01T10:00:00Z", "2026-03-01T10:00:30Z", 30),
  ]).map((p) => p.averageSeconds), [30, 20], "out-of-order history is sorted by start timestamp before rolling");
  equal(I.rollingAverageChartGeometry([42, 42]), { path: "M0.00 20.00 L100.00 20.00", area: "M0.00 20.00 L100.00 20.00 L100 40 L0 40 Z" }, "equal rolling averages draw the calm Halcyon midline instead of dropping to the bottom");
  equal(I.rollingAverageChartGeometry([0, 100]), { path: "M0.00 33.00 L100.00 3.00", area: "M0.00 33.00 L100.00 3.00 L100 40 L0 40 Z" }, "chart scale maps the range inside the Halcyon 3..36 band");
  equal(I.rollingAverageChartGeometry([42]), { path: "", area: "" }, "one point never draws a fabricated line");
  equal(I.rollingAverageChartGeometry([]), { path: "", area: "" }, "no points draw no line");

  // Integration average stays untouched; chart is a separate presentation calculation.
  const customHass = makeHass({
    "sensor.power_outages_average_duration": state("999", { sample_size: 9 }),
    "sensor.power_outages_history": state("6", Object.assign({}, makeHass().states["sensor.power_outages_history"].attributes, { avg_seconds: 999, finished_count: 9 })),
  });
  const custom = viewFor(customHass, {}).vm;
  equal(custom.stats[1].averageSeconds, 999, "chart does not replace the integration average");
  equal(custom.stats[1].averageText, "00:16:39", "integration average formatting remains available");
  equal(custom.stats[1].chart.latestSeconds, 245, "chart derives only from completed history events");

  // Only one completed event: insufficient data state, no line, localized message, no °C.
  const oneFinished = [EVENTS[0]];
  const oneHass = makeHass({
    "sensor.power_outages_history": state("1", Object.assign({}, makeHass().states["sensor.power_outages_history"].attributes, { events: oneFinished, last_events: oneFinished })),
  });
  const one = viewFor(oneHass, {}).vm;
  equal([one.stats[1].chart.count, one.stats[1].chart.sufficient, one.stats[1].chart.path], [1, false, ""], "a single completed outage is insufficient for a trend line");
  const oneHtml = I.renderMarkup(one, I.normalizeConfig({}));
  ok(oneHtml.includes('data-stat="average" data-state="empty" data-points="1" data-window="5"') && oneHtml.includes("Za mało zakończonych awarii, aby pokazać trend") && !oneHtml.includes("po-stat-average-chart") && !oneHtml.includes("°C"), "insufficient average data renders the empty state and localized message without a line or temperature units");
  const oneEn = viewFor(oneHass, { language: "en" }).vm;
  equal(oneEn.stats[1].chart.message, "Not enough completed outages to show a trend", "insufficient average message is localized in English");
  equal(oneEn.stats[1].text, "00:11:18", "English model keeps the integration average while chart data is insufficient");

  // Actual backend end time is shown verbatim; never recomputed from start+duration.
  const endHass = makeHass({
    "sensor.power_outages_last_start": state("2026-12-30T13:00:05+01:00"),
    "sensor.power_outages_last_end": state("2026-12-30T13:07:59+01:00"),
    "sensor.power_outages_last_duration": state("15", { status: "finished" }),
  });
  const endVm = viewFor(endHass, {}).vm;
  equal([endVm.stats[0].startTime, endVm.stats[0].endTime], ["13:00:05", "13:07:59"], "end time comes from the real last_end value even when duration differs");
  const endHtml = I.renderMarkup(endVm, I.normalizeConfig({}));
  ok(endHtml.includes('<span class="po-stat-time po-stat-time--end">13:07:59</span>'), "actual backend end clock rendered");
  const missingEndHass = makeHass({
    "sensor.power_outages_last_end": state("unknown"),
    "sensor.power_outages_history": state("6", Object.assign({}, makeHass().states["sensor.power_outages_history"].attributes, { last_end: null, last_status_code: "finished" })),
  });
  const missingEnd = viewFor(missingEndHass, {}).vm;
  equal(missingEnd.stats[0].endTime, "", "finished state without a stored end time invents no end clock");
  ok(!I.renderMarkup(missingEnd, I.normalizeConfig({})).includes("po-stat-time--end"), "no end slot is rendered without a stored end time");
  const active = viewFor(makeHass({}), {}).vm;
  ok(active.stats[0].endTime === "13:00:20" && active.stats[0].endTime !== active.stats[0].sub, "end time and duration remain distinct values");
}

// ---------------------------------------------------------------------------
// 3.2.0: unified ring highlights, clipped average preview and history dialog
// ---------------------------------------------------------------------------
{
  ok(I.MDI_ICONS["mdi:close"] && I.mdiIcon("mdi:close", "po-dialog-close-icon").includes('data-icon="mdi:close"'), "close MDI icon is bundled for the average dialog");
  const emptyGeometry = I.rollingAverageDialogChartGeometry([]);
  equal([emptyGeometry.path, emptyGeometry.area, emptyGeometry.dots, emptyGeometry.count], ["", "", "", 0], "empty dialog geometry invents no points");
  const oneGeometry = I.rollingAverageDialogChartGeometry([42]);
  equal([oneGeometry.path, oneGeometry.area, oneGeometry.count, oneGeometry.flat, oneGeometry.dots], ["", "", 1, true, "M50.00 20.00 h0.01"], "one completed outage renders one centred marker without a line");
  const twoGeometry = I.rollingAverageDialogChartGeometry([0, 100]);
  equal(twoGeometry.path, "M0.00 34.00 L100.00 6.00", "dialog chart maps values inside the 6..34 band");
  equal(twoGeometry.area, "M0.00 34.00 L100.00 6.00 L100 40 L0 40 Z", "dialog chart area closes to the viewBox bottom");
  equal(twoGeometry.dots, "M0.00 34.00 h0.01 M100.00 6.00 h0.01", "dialog chart marks every completed outage point");
  equal([twoGeometry.minSeconds, twoGeometry.midSeconds, twoGeometry.maxSeconds], [0, 50, 100], "dialog chart reports min/mid/max for axis labels");
  const flatDialog = viewFor(makeHass(), {}).vm.averageDialog;
  equal([flatDialog.count, flatDialog.window, flatDialog.latestText, flatDialog.limited], [3, 5, "00:04:05", false], "dialog model uses completed history and the rolling five-event window");
  equal(flatDialog.geometry.path, "M0.00 34.00 L50.00 6.00 L100.00 19.42", "dialog geometry derives from real rolling average points");
  equal(flatDialog.points.map((point) => point.valueText), ["00:02:00", "00:06:00", "00:04:05"], "dialog points show successive rolling averages in chronological order");
  equal(flatDialog.points.map((point) => point.sampleCount), [1, 2, 3], "dialog exposes rolling sample counts without inventing points");
  equal(flatDialog.points.map((point) => point.label), ["28.12.2026, 10:02:00", "30.12.2026, 00:05:00", "30.12.2026, 13:00:20"], "dialog points label completion timestamps in local time");
  equal(flatDialog.yLabels, ["00:06:00", "00:04:00", "00:02:00"], "dialog y axis reports real value bounds");
  ok(flatDialog.xLabels.length === 3 && flatDialog.xLabels[0].includes("28.12.2026") && flatDialog.xLabels[2].includes("30.12.2026"), "dialog x axis reports real chronological timestamps");
  ok(flatDialog.ariaLabel.includes("3 zakończonych awarii") && flatDialog.ariaLabel.includes("00:04:05"), "dialog chart accessible label describes count and latest average");
  const dialogHtml = I.renderAverageDialogMarkup(viewFor(makeHass(), {}).vm);
  ok(dialogHtml.includes('class="po-dialog-surface"') && dialogHtml.includes('<h2 class="po-dialog-title" id="po-average-dialog-title">Średnio</h2>'), "dialog title is Średnio with a labelled heading");
  ok(dialogHtml.includes('class="po-icon-well po-dialog-icon"') && dialogHtml.includes('data-icon="mdi:timer-outline"'), "dialog header reuses the timer icon well");
  ok(dialogHtml.includes('class="po-dialog-close" data-action="close-average" aria-label="Zamknij historię średniej" autofocus') && dialogHtml.includes('data-icon="mdi:close"'), "dialog exposes a keyboard-focusable close button with localized label");
  ok(dialogHtml.includes("00:04:05") && dialogHtml.includes("Liczba uwzględnionych zakończonych awarii: 3") && dialogHtml.includes("okno: maks. 5"), "dialog shows current rolling average, included event count and rolling window");
  ok(dialogHtml.includes('class="po-dialog-chart" role="img" aria-label="Historia średniej kroczącej') && dialogHtml.includes('class="po-dialog-chart-line"') && dialogHtml.includes('class="po-dialog-chart-area"') && dialogHtml.includes('class="po-dialog-chart-dot"'), "dialog renders an accessible chart with line, fill and point markers");
  ok(dialogHtml.includes('class="po-dialog-chart-x po-dialog-chart-x--triple"') && dialogHtml.includes('class="po-dialog-chart-y"'), "dialog chart renders time and value axis labels");
  equal(count(dialogHtml, 'class="po-dialog-point"'), 3, "dialog lists every completed outage point");
  ok(dialogHtml.includes('data-point-index="3" data-average-seconds="245" data-sample-count="3"') && dialogHtml.includes("w oknie kroczącym: 3 z 5"), "dialog point rows expose durations and rolling sample counts");
  ok(dialogHtml.includes('aria-label="Wartości średniej kroczącej po kolejnych zakończonych awariach"') && dialogHtml.includes("Historia zmian"), "dialog history list and chart section are labelled");
  const dialogEn = I.renderAverageDialogMarkup(viewFor(makeHass({}, { language: "en" }), { language: "en" }).vm);
  ok(dialogEn.includes("Completed outages included: 3") && dialogEn.includes("window: max 5") && dialogEn.includes("Rolling average history:"), "dialog content is localized in English");

  const oneFinished = [EVENTS[0]];
  const oneHass = makeHass({
    "sensor.power_outages_history": state("1", Object.assign({}, makeHass().states["sensor.power_outages_history"].attributes, { events: oneFinished, last_events: oneFinished })),
  });
  const oneVm = viewFor(oneHass, {}).vm;
  equal([oneVm.averageDialog.count, oneVm.averageDialog.limited, oneVm.averageDialog.latestText, oneVm.averageDialog.geometry.path, oneVm.averageDialog.geometry.dots], [1, true, "00:00:15", "", "M50.00 20.00 h0.01"], "single-event dialog keeps the available point without fabricating a trend");
  const oneDialogHtml = I.renderAverageDialogMarkup(oneVm);
  ok(oneDialogHtml.includes("Ograniczona historia: dostępnych zakończonych awarii: 1") && oneDialogHtml.includes("po-dialog-chart-dot") && !oneDialogHtml.includes("po-dialog-chart-line") && count(oneDialogHtml, 'class="po-dialog-point"') === 1, "limited dialog shows one real point, explains the short history and draws no line");
  const emptyVm = viewFor(makeHass({
    "sensor.power_outages_history": state("0", Object.assign({}, makeHass().states["sensor.power_outages_history"].attributes, { events: [], last_events: [] })),
  }), {}).vm;
  equal([emptyVm.averageDialog.count, emptyVm.averageDialog.limited, emptyVm.averageDialog.latestText, emptyVm.averageDialog.points.length], [0, true, "—", 0], "empty dialog invents no points");
  const emptyDialogHtml = I.renderAverageDialogMarkup(emptyVm);
  ok(emptyDialogHtml.includes("Brak zakończonych awarii w dostępnej historii.") && !emptyDialogHtml.includes("po-dialog-point\"") && !emptyDialogHtml.includes("po-dialog-chart-line"), "empty dialog shows a localized empty state without fake points or lines");
  ok(emptyVm.stats[1].openAria.includes("—") && oneVm.stats[1].openAria.includes("00:00:15"), "average trigger accessible name uses dash for empty and real value for one point");
  ok(css.includes("--po-dialog-shadow: var(--halcyon-card-shadow, var(--dialog-box-shadow, 0 12px 36px color-mix(in srgb, var(--po-ink-strong) 22%, transparent)))") && css.includes("--po-scrim: var(--halcyon-scrim, var(--mdc-dialog-scrim-color"), "dialog uses Halcyon shadow/scrim tokens with HA and local fallbacks");
  ok(/\.po-stat--average\s*\{[^}]*appearance:\s*none[^}]*cursor:\s*pointer[^}]*isolation:\s*isolate/.test(css) && /\.po-stat--average:focus-visible\s*\{[^}]*outline:\s*2px solid var\(--po-focus\)/.test(css), "average button resets native styling and has a tokenised focus-visible ring");
  ok(/\.po-dialog\s*\{[^}]*width:\s*min\(560px,\s*calc\(100vw - 24px\)\)[^}]*max-height:\s*min\(calc\(100dvh - 24px\),\s*820px\)[^}]*overflow:\s*hidden[^}]*border:\s*var\(--po-border-width\) solid var\(--po-line\)[^}]*border-radius:\s*var\(--po-radius-tile\)[^}]*background:\s*var\(--po-surface\)[^}]*box-shadow:\s*var\(--po-dialog-shadow\)/.test(css), "dialog is responsive and styled only with Halcyon/HA surface, border, radius and shadow tokens");
  ok(/\.po-dialog::backdrop\s*\{[^}]*background:\s*color-mix\(in srgb,\s*var\(--po-scrim\) 72%,\s*transparent\)/.test(css) && /\.po-dialog-body\s*\{[^}]*overflow-y:\s*auto[^}]*overscroll-behavior:\s*contain/.test(css), "dialog backdrop uses the scrim token and body scrolls vertically without horizontal overflow");
  ok(/@media \(prefers-reduced-motion:\s*no-preference\)[\s\S]*?\.po-dialog\[open\]\s*\{[^}]*animation:\s*po-dialog-in var\(--po-motion-duration\) var\(--po-motion-ease\)/.test(css) && /@media \(prefers-reduced-motion:\s*reduce\)[\s\S]*?\.po-dialog\[open\]\s*\{[^}]*animation:\s*none !important/.test(css), "dialog motion is tokenised and disabled for prefers-reduced-motion");
  ok(/forced-colors:\s*active[\s\S]*?\.po-dialog-chart-line,[\s\S]*?\.po-dialog-chart-dot\s*\{[^}]*stroke:\s*Highlight !important/.test(css), "dialog chart respects forced-colors");
}

// ---------------------------------------------------------------------------
// 3.2.1: rolling-average edge audit and tile/dialog consistency
// ---------------------------------------------------------------------------
{
  const evt = (id, start, end, duration) => ({ id, start, end, duration_seconds: duration, status: "finished" });
  const six = Array.from({ length: 6 }, (_, index) => {
    const day = String(index + 1).padStart(2, "0");
    const duration = (index + 1) * 10;
    const start = `2026-04-${day}T10:00:00Z`;
    const end = new Date(Date.parse(start) + duration * 1000).toISOString();
    return evt(`six-${index + 1}`, start, end, duration);
  });
  const sixSeries = I.computeRollingAverageSeries([...six].reverse());
  equal(sixSeries.map((point) => point.averageSeconds), [10, 15, 20, 25, 30, 40], "first point is the first outage, second is mean of two, sixth uses exactly five latest completed outages");
  equal(sixSeries.map((point) => point.sampleCount), [1, 2, 3, 4, 5, 5], "rolling sample count reaches five and stays capped");
  const sixHass = makeHass({
    "sensor.power_outages_history": state("6", Object.assign({}, makeHass().states["sensor.power_outages_history"].attributes, { events: six, last_events: six })),
  });
  const sixVm = viewFor(sixHass, {}).vm;
  equal(sixVm.stats[1].chart.values, sixSeries.map((point) => point.averageSeconds), "tile chart uses the audited rolling series");
  equal(sixVm.averageDialog.points.map((point) => point.averageSeconds), sixVm.stats[1].chart.values, "popup points equal tile chart values");
  equal(sixVm.averageDialog.latestText, sixVm.stats[1].chart.latestText, "tile and popup show the same latest rolling average");
  equal(sixVm.averageDialog.points.map((point) => point.sampleCount), [1, 2, 3, 4, 5, 5], "popup exposes the same rising and capped rolling window");
  const sixHtml = I.renderMarkup(sixVm, I.normalizeConfig({}));
  ok(sixHtml.includes('data-stat="average" data-state="ok" data-points="6" data-window="5" data-sample-count="5" data-latest="00:00:40"'), "tile DOM exposes the same audited latest value and sample count");
  const badOrder = I.computeRollingAverageSeries([
    evt("reversed", "2026-05-02T10:00:10Z", "2026-05-02T10:00:00Z", 60),
    evt("valid", "2026-05-01T10:00:00Z", "2026-05-01T10:00:20Z", 20),
  ]);
  equal(badOrder.map((point) => [point.eventId, point.averageSeconds]), [["valid", 20]], "record ending before it started is invalid and excluded from rolling average");
  const freshVm = viewFor(sixHass, {}).vm;
  equal(freshVm.averageDialog.points.map((point) => point.valueText), ["00:00:10", "00:00:15", "00:00:20", "00:00:25", "00:00:30", "00:00:40"], "rolling values are consistently formatted as HH:MM:SS in the dialog");
}

console.log(`OK Power Outages Card ${I.VERSION}: ${assertions} functional assertions passed`);
