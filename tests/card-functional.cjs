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
  }
  attachShadow() {
    this._shadow = {
      innerHTML: "",
      querySelectorAll: () => [],
    };
    return this._shadow;
  }
  get shadowRoot() {
    return this._shadow;
  }
  get isConnected() {
    return false;
  }
  dispatchEvent(event) {
    this.lastEvent = event;
    return true;
  }
  setAttribute() {}
}

const definedElements = [];
const context = {
  HTMLElement: FakeElement,
  CustomEvent: FakeEvent,
  window: { customCards: [] },
  customElements: {
    get: () => undefined,
    define: (name, constructor) => definedElements.push([name, constructor]),
  },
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

// ---------------------------------------------------------------------------
// Registration & metadata
// ---------------------------------------------------------------------------
ok(I.VERSION === pkg.version && pkg.version === "1.1.0", "runtime version matches package.json");
ok(I.CARD_TYPE === "power-outages-card" && I.EDITOR_TYPE === "power-outages-card-editor", "custom element names");
equal(definedElements.map(([name]) => name), ["power-outages-card", "power-outages-card-editor"], "custom elements registered");
ok(context.window.customCards.length === 1, "customCards entry registered");
ok(context.window.customCards[0].type === "power-outages-card" && context.window.customCards[0].preview === true, "customCards metadata");
equal(Object.keys(I.STRINGS.en).sort(), Object.keys(I.STRINGS.pl).sort(), "translation keys match between languages");
equal(Object.keys(I.ROLE_KEYS).length, 22, "22 integration roles mapped");
ok(!source.includes("PGE") && !source.includes("Deye"), "no vendor-specific references in the card");

// ---------------------------------------------------------------------------
// Pure helpers
// ---------------------------------------------------------------------------
ok(I.normalizeLanguage("pl-PL") === "pl" && I.normalizeLanguage("en_US") === "en" && I.normalizeLanguage("de") === null, "language normalization");
ok(I.resolveLanguage({ language: "auto" }, { language: "pl-PL" }) === "pl", "automatic Polish detection");
ok(I.resolveLanguage({ language: "en" }, { language: "pl-PL" }) === "en", "explicit language wins");
ok(I.resolveLanguage({ language: "auto" }, { locale: { language: "pl" } }) === "pl", "locale detection");
ok(I.resolveLanguage({ language: "auto" }, { language: "de" }) === "en", "fallback to English");
ok(I.resolveLanguage({ language: "auto" }, {}) === "en", "empty hass falls back to English");

equal(I.formatDuration(0, "pl"), "0 sek.", "PL zero duration");
equal(I.formatDuration(45, "pl"), "45 sek.", "PL seconds");
equal(I.formatDuration(90, "pl"), "1 min 30 sek.", "PL minutes and seconds");
equal(I.formatDuration(3600, "pl"), "1 godz. 0 min 0 sek.", "PL full hour");
equal(I.formatDuration(3661, "pl"), "1 godz. 1 min 1 sek.", "PL hours minutes seconds");
equal(I.formatDuration(15, "en"), "15 s", "EN seconds");
equal(I.formatDuration(90, "en"), "1 min 30 s", "EN minutes and seconds");
equal(I.formatDuration(3661, "en"), "1 h 1 min 1 s", "EN hours minutes seconds");
equal(I.formatDuration(-5, "pl"), "0 sek.", "negative durations clamp to zero");
ok(I.formatPercent(99.98, "pl") === "99,98%" && I.formatPercent(99.98, "en") === "99.98%" && I.formatPercent("bad", "en") === "—", "percentage formatting");
ok(I.formatClock("2026-12-30T13:00:05+01:00", "pl", "Europe/Warsaw") === "13:00:05", "clock formatting");
ok(I.formatDateTime("2026-12-30T13:00:05+01:00", "pl", "Europe/Warsaw").includes("30.12.2026"), "PL date formatting");
ok(I.formatDateTime("2026-12-30T13:00:05+01:00", "pl", "Europe/Warsaw").includes("13:00:05"), "date contains clock");
ok(I.formatDateTime("2026-12-30T13:00:05+01:00", "en", "Europe/Warsaw").includes("30/12/2026"), "EN date formatting");
ok(I.formatDateTime("not-a-date", "en") === "" && I.formatClock("", "pl") === "", "invalid timestamps yield empty strings");
ok(I.escapeHtml('<a href="x">&\'') === "&lt;a href=&quot;x&quot;&gt;&amp;&#39;", "HTML escaping");
ok(I.t("pl", "total_outages") === "Łącznie awarii" && I.t("en", "period_summary", { count: 2, duration: "1 min" }) === "Outages: 2 · 1 min", "translation interpolation");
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
equal(defaults.compact, false, "compact off by default");
equal(defaults.entities, {}, "empty entity overrides");
const custom = I.normalizeConfig({
  title: "  My energy  ",
  language: "PL",
  history_limit: 999,
  show_history: false,
  compact: true,
  entities: { power_source: " sensor.custom_source ", bogus: "sensor.ignored", status: "" },
  unknown_key: "ignored",
});
equal(custom.title, "My energy", "title trimmed");
equal(custom.language, "pl", "language normalized lowercase");
equal(custom.history_limit, 25, "history limit clamped up");
equal(custom.show_history, false, "history hidden flag");
equal(custom.compact, true, "compact flag");
equal(custom.entities, { power_source: "sensor.custom_source" }, "only known non-empty entity overrides kept");
ok(!("unknown_key" in custom), "unknown configuration keys dropped");
equal(I.normalizeConfig({ language: "de", history_limit: -4 }).language, "auto", "unsupported language falls back to auto");
equal(I.normalizeConfig({ language: "de", history_limit: -4 }).history_limit, 1, "history limit clamped low");

// ---------------------------------------------------------------------------
// Synthetic Home Assistant state fixture (no real installation data)
// ---------------------------------------------------------------------------
const NOW = "2026-12-30T12:00:00.000Z";
function state(value, attributes = {}) {
  return { state: String(value), attributes, last_changed: NOW, last_updated: NOW };
}
const EVENTS = [
  {
    id: "evt-0001",
    start: "2026-12-30T13:00:05+01:00",
    end: "2026-12-30T13:00:20+01:00",
    start_local: "2026-12-30 13:00:05",
    end_local: "2026-12-30 13:00:20",
    duration_seconds: 15,
    duration_hms: "15 sek.",
    status: "finished",
    status_label: "zakończona",
    start_source: "live",
    end_source: "live",
    note: "synthetic note",
  },
  {
    id: "evt-0002",
    start: "2026-12-29T23:55:00+01:00",
    end: "2026-12-30T00:05:00+01:00",
    start_local: "2026-12-29 23:55:00",
    end_local: "2026-12-30 00:05:00",
    duration_seconds: 600,
    duration_hms: "10 min 0 sek.",
    status: "finished",
    status_label: "zakończona",
    start_source: "recovered",
    end_source: "recovered",
    note: "",
  },
  {
    id: "evt-0003",
    start: "2026-12-28T10:00:00+01:00",
    end: "2026-12-28T10:02:00+01:00",
    start_local: "2026-12-28 10:00:00",
    end_local: "2026-12-28 10:02:00",
    duration_seconds: 120,
    duration_hms: "2 min 0 sek.",
    status: "finished",
    status_label: "zakończona",
    start_source: "live",
    end_source: "live",
    note: "",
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
    "sensor.power_outages_count_month": state("5"),
    "sensor.power_outages_count_year": state("6"),
    "sensor.power_outages_count_total": state("6"),
    "sensor.power_outages_time_today": state("15", { hms: "15 sek." }),
    "sensor.power_outages_time_month": state("3888", { hms: "1 godz. 4 min 48 sek." }),
    "sensor.power_outages_time_year": state("4072", { hms: "1 godz. 7 min 52 sek." }),
    "sensor.power_outages_time_total": state("4072", { hms: "1 godz. 7 min 52 sek." }),
    "sensor.power_outages_average_duration": state("678", { hms: "11 min 18 sek.", sample_size: 5 }),
    "sensor.power_outages_uptime_today": state("99.98", {
      uptime_text: "99,98%", outage_seconds: 15, outage_hms: "15 s", count: 1, period_seconds: 64800, warnings: [],
    }),
    "sensor.power_outages_uptime_month": state("99.91", {
      uptime_text: "99,91%", outage_seconds: 3888, outage_hms: "1 godz. 4 min 48 s", count: 5, period_seconds: 2592000, warnings: [],
    }),
    "sensor.power_outages_uptime_year": state("99.87", {
      uptime_text: "99,87%", outage_seconds: 4072, outage_hms: "1 godz. 7 min 52 s", count: 6, period_seconds: 31363200, warnings: [],
    }),
    "sensor.power_outages_history": state("6", {
      total_events: 6,
      events: EVENTS,
      last_events: EVENTS,
      ongoing: false,
      last_start: "2026-12-30T13:00:05+01:00",
      last_end: "2026-12-30T13:00:20+01:00",
      last_seconds: 15,
      last_status: "zakończona",
      last_status_code: "finished",
      total_seconds: 4072,
      avg_seconds: 678,
      finished_count: 5,
      uptime: { available: true, warnings: [] },
      generated_at: "2026-12-30T12:00:00+00:00",
    }),
  };
}

function makeHass(stateOverrides = {}, extra = {}) {
  const base = baseStates();
  const states = {};
  for (const [entityId, entry] of Object.entries(base)) {
    states[entityId] = entry;
  }
  for (const [entityId, entry] of Object.entries(stateOverrides)) {
    if (entry === null) delete states[entityId];
    else states[entityId] = entry;
  }
  return Object.assign({
    language: "pl",
    config: { time_zone: "Europe/Warsaw" },
    states,
  }, extra);
}

function viewFor(hass, configOverride = {}) {
  const config = I.normalizeConfig(configOverride);
  const lang = I.resolveLanguage(config, hass);
  const model = I.readMonitorState(hass, config);
  const vmModel = I.buildViewModel(model, config, lang, I.readTimeZone(hass));
  const html = I.renderMarkup(vmModel, config);
  return { config, model, vm: vmModel, html };
}

// ---------------------------------------------------------------------------
// Discovery
// ---------------------------------------------------------------------------
equal(I.canonicalEntityId("power_source"), "sensor.power_outages_power_source", "canonical sensor id");
equal(I.canonicalEntityId("ongoing"), "binary_sensor.power_outages_ongoing", "canonical binary sensor id");
const discovered = I.discoverEntities(makeHass(), I.normalizeConfig({}));
equal(discovered.power_source.entityId, "sensor.power_outages_power_source", "canonical discovery");
ok(discovered.power_source.available && !discovered.power_source.override, "canonical entity marked available");

const renamedStates = {
  "sensor.monitor_power_source": state("battery"),
  "sensor.power_outages_history": state("0", { events: [], total_events: 0 }),
};
const renamedHass = {
  language: "en",
  states: renamedStates,
  entities: {
    "sensor.monitor_power_source": { entity_id: "sensor.monitor_power_source", platform: "power_outages" },
    "sensor.legacy_key": { entity_id: "sensor.legacy_key", platform: "power_outages", translation_key: "average_duration" },
    "sensor.other_platform": { entity_id: "sensor.other_platform", platform: "other" },
  },
};
const renamed = I.discoverEntities(renamedHass, I.normalizeConfig({}));
equal(renamed.power_source.entityId, "sensor.monitor_power_source", "registry discovery by platform and suffix");
equal(renamed.average_duration.entityId, "sensor.legacy_key", "registry discovery by translation key");
ok(renamed.power_source.available, "registry entity detected");
ok(renamed.current_duration.available === false, "missing entities stay unavailable");

const overridden = I.discoverEntities(makeHass(), I.normalizeConfig({ entities: { power_source: "sensor.my_override" } }));
equal(overridden.power_source.entityId, "sensor.my_override", "override takes precedence");
ok(overridden.power_source.override && !overridden.power_source.available, "unavailable override reported");

// ---------------------------------------------------------------------------
// Scenario: normal state, Polish automatic language, history limit
// ---------------------------------------------------------------------------
{
  const { vm: model, html } = viewFor(makeHass(), { title: "Energia domowa", history_limit: 2 });
  ok(model.found, "integration detected");
  equal(model.title, "Energia domowa", "custom title kept");
  equal(model.source.label, "Sieć", "grid label PL");
  equal(model.source.tone, "grid", "grid tone");
  equal(model.headerPill.label, "Sieć", "header pill uses source label");
  equal(model.gridStatus.key, "available", "grid availability key");
  equal(model.gridStatus.label, "Dostępna", "grid availability label PL");
  equal(model.gridStatus.tone, "ok", "grid availability tone");
  equal(model.backupStatus.key, "inactive", "backup status key");
  equal(model.backupStatus.label, "Nieaktywne", "backup status label PL");
  equal(model.backupStatus.tone, "neutral", "inactive backup stays neutral");
  equal(model.status.key, "none", "no active outage");
  equal(model.status.label, "Brak", "status label PL");
  equal(model.status.tone, "ok", "status tone ok");
  equal(model.stats[0].label, "Ostatnia awaria", "last outage label");
  ok(model.stats[0].value.includes("30.12.2026") && model.stats[0].value.includes("13:00:05"), "last start formatted");
  equal(model.stats[0].sub, "15 sek.", "last duration sub");
  equal(model.stats[1].value, "11 min 18 sek.", "average duration");
  equal(model.stats[1].sub, "Na podstawie 5 zakończonych awarii", "average basis");
  equal(model.stats[2].value, "6", "total count");
  equal(model.stats[2].sub, "Łączny czas: 1 godz. 7 min 52 sek.", "total time");
  equal(model.periods.map((p) => p.label), ["Dzisiaj", "Ten miesiąc", "Ten rok"], "period labels");
  equal(model.periods[0].pctText, "99,98%", "today uptime text from attributes");
  equal(model.periods[0].tone, "ok", "high uptime tone");
  equal(model.periods[0].meterWidth, 99.98, "meter width equals uptime");
  equal(model.periods[0].summary, "Awarie: 1 · 15 sek.", "today summary");
  equal(model.periods[1].summary, "Awarie: 5 · 1 godz. 4 min 48 sek.", "month summary");
  equal(model.notes, [], "no warnings in healthy state");
  equal(model.history.rows.length, 2, "history limit applied");
  equal(model.history.rows[0].statusLabel, "Zakończona", "finished badge");
  equal(model.history.rows[0].duration, "15 sek.", "history duration");
  ok(model.history.rows[0].start.includes("13:00:05"), "history start formatted");
  equal(model.history.moreText, "Pokazano ostatnie 2 z 6 zdarzeń", "history truncation note");
  ok(html.includes('<ha-card class="po-card">'), "card root rendered");
  ok(html.includes('data-role="power-source"') && html.includes('data-role="outage-status"'), "hero tiles rendered");
  ok(html.includes('data-role="grid-availability"') && html.includes('data-role="backup-power"'), "grid and backup status rendered");
  ok(html.includes("Dostępność sieci") && html.includes("Zasilanie zapasowe"), "status strip labels rendered");
  ok(html.includes('aria-label="Stan sieci i zasilania zapasowego"'), "status strip has accessible label");
  ok(html.includes("Energia domowa") && html.includes("Statystyki awarii") && html.includes("Dostępność zasilania"), "section titles rendered");
  ok(html.includes("Ostatnie awarie") && html.includes("Początek") && html.includes("Status"), "history table rendered");
  ok(!html.includes("undefined") && !html.includes("NaN") && !html.includes("[object Object]"), "no rendering artefacts");
  ok(html.includes('role="table"') && html.includes('role="columnheader"') && html.includes('role="cell"'), "accessible table roles");
}

// ---------------------------------------------------------------------------
// Scenario: live outage in Polish and English, forced language
// ---------------------------------------------------------------------------
{
  const ongoingEvent = {
    id: "evt-ongoing",
    start: "2026-12-30T13:57:55+01:00",
    end: null,
    start_local: "2026-12-30 13:57:55",
    end_local: "",
    duration_seconds: 125,
    duration_hms: "2 min 5 sek.",
    status: "ongoing",
    status_label: "trwająca",
    start_source: "live",
    end_source: "",
    note: "",
  };
  const states = {
    "sensor.power_outages_power_source": state("battery", {
      options: ["grid", "battery", "unknown"], device_class: "enum",
      grid_entity: "binary_sensor.synthetic_grid", grid_state: "off",
      backup_entity: "binary_sensor.synthetic_backup", backup_state: "on",
    }),
    "sensor.power_outages_status": state("ongoing"),
    "binary_sensor.power_outages_ongoing": state("on", { duration_seconds: 125, duration_hms: "2 min 5 sek.", started_at: "2026-12-30T13:57:55+01:00" }),
    "binary_sensor.power_outages_backup_power": state("on", { entity_id: "binary_sensor.synthetic_backup", state: "on" }),
    "binary_sensor.power_outages_grid_available": state("off", { entity_id: "binary_sensor.synthetic_grid", state: "off" }),
    "sensor.power_outages_current_duration": state("125", { hms: "2 min 5 sek." }),
    "sensor.power_outages_last_start": state("2026-12-30T13:57:55+01:00"),
    "sensor.power_outages_last_end": state("unknown"),
    "sensor.power_outages_last_duration": state("125", { hms: "2 min 5 sek." }),
    "sensor.power_outages_history": state("7", {
      total_events: 7, events: [ongoingEvent, EVENTS[0]], last_events: [ongoingEvent, EVENTS[0]], ongoing: true,
      last_status_code: "ongoing", last_seconds: 125, last_start: ongoingEvent.start, last_end: null, total_seconds: 4197, avg_seconds: 678, finished_count: 5,
    }),
    "sensor.power_outages_uptime_today": state("98.60", { uptime_text: "98,60%", outage_seconds: 140, count: 2, warnings: [] }),
  };
  const pl = viewFor(makeHass(states), { history_limit: 2 });
  equal(pl.vm.source.label, "Magazyn energii", "battery source PL");
  equal(pl.vm.source.tone, "battery", "battery tone");
  equal(pl.vm.gridStatus.key, "unavailable", "grid unavailable during outage");
  equal(pl.vm.gridStatus.label, "Brak zasilania", "grid unavailable label PL");
  equal(pl.vm.gridStatus.tone, "outage", "grid unavailable tone");
  equal(pl.vm.backupStatus.key, "active", "backup power active during outage");
  equal(pl.vm.backupStatus.label, "Aktywne", "backup active label PL");
  equal(pl.vm.backupStatus.tone, "battery", "active backup uses battery tone");
  equal(pl.vm.status.key, "ongoing", "ongoing status detected");
  equal(pl.vm.status.label, "Trwa", "ongoing label PL");
  equal(pl.vm.status.sub, "Czas trwania: 2 min 5 sek.", "live duration PL");
  ok(pl.vm.status.live === true, "live flag set");
  equal(pl.vm.stats[0].sub, "Czas trwania: 2 min 5 sek.", "last outage ongoing sub");
  equal(pl.vm.periods[0].tone, "warn", "uptime below 99% uses warning tone");
  equal(pl.vm.periods[0].summary, "Awarie: 2 · 2 min 20 sek.", "uses outage seconds attribute");
  equal(pl.vm.history.rows[0].statusLabel, "Trwa", "ongoing badge PL");
  equal(pl.vm.history.rows[0].end, "Trwa", "ongoing end cell");
  equal(pl.vm.history.rows[0].duration, "2 min 5 sek.", "ongoing duration");
  ok(pl.html.includes("po-tile--live") && pl.html.includes("po-badge--ongoing"), "live styling classes present");
  ok(pl.html.includes("aria-label=\"Bieżący stan zasilania\""), "accessible hero section");

  const en = viewFor(makeHass(states, { language: "en" }), { title: "", history_limit: 2 });
  equal(en.vm.title, "Power outages", "default English title");
  equal(en.vm.source.label, "Battery", "battery source EN");
  equal(en.vm.gridStatus.label, "No mains power", "grid status EN");
  equal(en.vm.backupStatus.label, "Active", "backup status EN");
  equal(en.vm.status.label, "Ongoing", "ongoing label EN");
  equal(en.vm.status.sub, "Duration: 2 min 5 s", "live duration EN");
  equal(en.vm.history.rows[0].statusLabel, "Ongoing", "ongoing badge EN");
  equal(en.vm.history.rows[0].start.includes("30/12/2026"), true, "English date format");
  const forcedPl = viewFor(makeHass(states, { language: "en" }), { language: "pl" });
  equal(forcedPl.vm.language, "pl", "explicit card language overrides hass");
  equal(forcedPl.vm.source.label, "Magazyn energii", "forced Polish label");
}

// ---------------------------------------------------------------------------
// Scenario: unavailable uptime/time sensors and warnings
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
    "sensor.power_outages_power_source": state("unavailable", {
      grid_entity: "binary_sensor.synthetic_grid", grid_state: "unavailable",
      backup_entity: "binary_sensor.synthetic_backup", backup_state: "unavailable",
    }),
    "binary_sensor.power_outages_backup_power": state("unavailable", { entity_id: "binary_sensor.synthetic_backup", state: "unavailable" }),
    "binary_sensor.power_outages_grid_available": state("unavailable", { entity_id: "binary_sensor.synthetic_grid", state: "unavailable" }),
  };
  const { vm: model, html } = viewFor(makeHass(states), {});
  equal(model.source.label, "Nieznane", "unknown source when power source unavailable");
  equal(model.gridStatus.key, "unknown", "unknown grid availability when entity unavailable");
  equal(model.gridStatus.label, "Nieznana", "grid unknown label PL");
  equal(model.gridStatus.tone, "neutral", "unknown grid availability stays neutral");
  equal(model.backupStatus.key, "unknown", "unknown backup status when entity unavailable");
  equal(model.backupStatus.label, "Nieznane", "backup unknown label PL");
  equal(model.status.key, "unknown", "unknown outage status");
  equal(model.status.label, "Brak danych", "unknown status label");
  equal(model.stats[0].value, "—", "no invented last outage");
  equal(model.stats[0].sub, "Brak danych", "unavailable last outage does not claim empty archive");
  equal(model.stats[1].value, "—", "no invented average");
  equal(model.stats[1].sub, "Brak danych", "unavailable average does not claim no finished outages");
  equal(model.stats[2].value, "—", "no invented total");
  equal(model.periods[0].pctText, "—", "no invented uptime");
  ok(model.periods[0].summary.includes("Awarie: 2") && model.periods[0].summary.includes("Niedostępne"), "period summary shows count and unavailable");
  ok(model.notes.some((note) => note.includes("Dane dostępności niedostępne: No valid events")), "error surfaced");
  ok(model.notes.some((note) => note.includes("Pominięto 2 błędnych rekordów")), "warning surfaced once");
  equal(model.history.emptyText, "Brak danych", "history unavailable message");
  equal(model.history.rows.length, 0, "no invented events");
  ok(html.includes("po-notes") && html.includes("Brak danych"), "notes and empty state rendered");
  ok(!html.includes("undefined") && !html.includes("NaN"), "unavailable state has no artefacts");
}

// ---------------------------------------------------------------------------
// Scenario: empty archive, no events yet
// ---------------------------------------------------------------------------
{
  const states = {
    "sensor.power_outages_last_start": state("unknown"),
    "sensor.power_outages_last_end": state("unknown"),
    "sensor.power_outages_last_duration": state("0", { hms: "0 sek." }),
    "sensor.power_outages_count_today": state("0"),
    "sensor.power_outages_count_month": state("0"),
    "sensor.power_outages_count_year": state("0"),
    "sensor.power_outages_count_total": state("0"),
    "sensor.power_outages_time_today": state("0", { hms: "0 sek." }),
    "sensor.power_outages_time_month": state("0", { hms: "0 sek." }),
    "sensor.power_outages_time_year": state("0", { hms: "0 sek." }),
    "sensor.power_outages_time_total": state("0", { hms: "0 sek." }),
    "sensor.power_outages_average_duration": state("0", { hms: "0 sek.", sample_size: 0 }),
    "sensor.power_outages_uptime_today": state("100.0", { uptime_text: "100,00%", outage_seconds: 0, count: 0, warnings: [] }),
    "sensor.power_outages_uptime_month": state("100.0", { uptime_text: "100,00%", outage_seconds: 0, count: 0, warnings: [] }),
    "sensor.power_outages_uptime_year": state("100.0", { uptime_text: "100,00%", outage_seconds: 0, count: 0, warnings: [] }),
    "sensor.power_outages_history": state("0", {
      total_events: 0, events: [], last_events: [], ongoing: false, last_status_code: "none", last_status: "brak",
      last_start: null, last_end: null, last_seconds: 0, total_seconds: 0, avg_seconds: 0, finished_count: 0,
      uptime: { available: true, warnings: [] },
    }),
  };
  const { vm: model, html } = viewFor(makeHass(states), {});
  equal(model.stats[0].value, "—", "no last outage placeholder");
  equal(model.stats[0].sub, "Brak zarejestrowanych awarii", "empty archive subtitle");
  equal(model.stats[1].value, "0 sek.", "average zero formatted");
  equal(model.stats[1].sub, "Brak zakończonych awarii", "no finished outages basis");
  equal(model.stats[2].value, "0", "zero total");
  equal(model.stats[2].sub, "Łączny czas: 0 sek.", "zero total time");
  equal(model.periods[0].pctText, "100,00%", "full uptime");
  equal(model.periods[0].tone, "ok", "full uptime tone");
  equal(model.periods[0].summary, "Awarie: 0 · 0 sek.", "empty period summary");
  equal(model.history.rows.length, 0, "empty history");
  equal(model.history.emptyText, "Brak zarejestrowanych awarii", "empty history message");
  ok(html.includes("po-table--empty") && html.includes("Brak zarejestrowanych awarii"), "empty history rendered");
  ok(!html.includes("undefined") && !html.includes("NaN"), "empty archive rendering clean");
}

// ---------------------------------------------------------------------------
// Scenario: backup sensor not configured
// ---------------------------------------------------------------------------
{
  const states = {
    "sensor.power_outages_power_source": state("grid", {
      options: ["grid", "battery", "unknown"], device_class: "enum",
      grid_entity: "binary_sensor.synthetic_grid", grid_state: "on", backup_entity: null, backup_state: null,
    }),
    "binary_sensor.power_outages_backup_power": state("unavailable", { entity_id: null, state: null }),
    "binary_sensor.power_outages_grid_available": state("on", { entity_id: "binary_sensor.synthetic_grid", state: "on" }),
  };
  const pl = viewFor(makeHass(states), {});
  equal(pl.vm.backupStatus.key, "not_configured", "optional backup entity detected as not configured");
  equal(pl.vm.backupStatus.label, "Nie skonfigurowano", "not configured label PL");
  equal(pl.vm.gridStatus.key, "available", "grid availability works without backup entity");
  const en = viewFor(makeHass(states, { language: "en" }), {});
  equal(en.vm.backupStatus.label, "Not configured", "not configured label EN");
  equal(en.vm.gridStatus.label, "Available", "grid available label EN");
}

// ---------------------------------------------------------------------------
// Scenario: missing integration, escaping and configuration switches
// ---------------------------------------------------------------------------
{
  const empty = viewFor({ language: "pl", states: {} }, { title: '<img src=x onerror="alert(1)">' });
  equal(empty.vm.found, false, "missing entities detected");
  ok(empty.html.includes("Nie znaleziono encji integracji Power Outages"), "helpful empty state");
  ok(empty.html.includes("Dodaj integrację Power Outages"), "configuration hint");
  ok(!empty.html.includes("<img src=x"), "title markup escaped");
  ok(empty.html.includes("&lt;img src=x onerror=&quot;alert(1)&quot;&gt;"), "escaped title shown");
  ok(!empty.html.includes('data-role="power-source"'), "no fake tiles without entities");

  const english = viewFor({ language: "en", states: {} }, {});
  ok(english.html.includes("Power Outages entities not found"), "English empty state");

  const hostile = {
    "sensor.power_outages_history": state("1", {
      total_events: 1,
      events: [{
        id: 'evt-" onmouseover="x', start: "2026-12-30T13:00:05+01:00", end: "2026-12-30T13:00:20+01:00",
        duration_seconds: 15, status: "finished", note: "<script>alert(1)</script>",
      }],
      last_status_code: "finished", last_start: "2026-12-30T13:00:05+01:00", last_end: "2026-12-30T13:00:20+01:00", last_seconds: 15, total_events: 1,
    }),
    "sensor.power_outages_power_source": state("grid"),
    "sensor.power_outages_status": state("none"),
  };
  const escaped = viewFor(makeHass(hostile), { show_history: true, history_limit: 1 });
  ok(!escaped.html.includes("<script>"), "script content never injected");
  ok(!escaped.html.includes('onmouseover="x'), "event id attribute escaped");
  ok(escaped.html.includes("evt-&quot; onmouseover=&quot;x"), "escaped event id present");

  const hidden = viewFor(makeHass(), { show_history: false, compact: true });
  equal(hidden.vm.history.visible, false, "history hidden by configuration");
  ok(!hidden.html.includes("Ostatnie awarie"), "history section omitted");
  ok(hidden.html.includes("po-card po-card--compact"), "compact modifier class rendered");
  const fallback = viewFor(makeHass({ "sensor.power_outages_uptime_today": state("98.5", { warnings: [] }) }), {});
  equal(fallback.vm.periods[0].pctText, "98,50%", "percentage computed when uptime_text attribute missing");
  equal(fallback.vm.periods[1].pctText, "99,91%", "attribute text used when available");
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
  ok(card.getCardSize() >= 6, "card size after render");
  equal(card.getGridOptions().columns, 12, "grid options for sections dashboards");
  const firstRender = card.shadowRoot.innerHTML;
  card.hass = hass;
  ok(card.shadowRoot.innerHTML === firstRender, "unchanged hass does not rebuild markup");
  const changed = makeHass({ "sensor.power_outages_power_source": state("battery") });
  card.hass = changed;
  ok(card.shadowRoot.innerHTML.includes("Magazyn energii"), "hass updates re-render changed state");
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
  ok(editor.shadowRoot.innerHTML.includes('data-key="show_history"'), "editor has history checkbox");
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
ok(css.includes("container-name: po-col"), "columns are local query containers");
ok(css.includes("zoom: var(--halcyon-zoom, 1)"), "Halcyon zoom has neutral fallback");
ok(/@container\s+po-(?:card|col|editor)\b/.test(css), "local container queries present");
ok(/@container\s+po-card\s+\(min-width:\s*760px\)/.test(css), "desktop two-column breakpoint present");
ok(/--po-fw-number:\s*calc\(var\(--halcyon-number-weight,\s*var\(--halcyon-num-weight/.test(css), "numeric weight reads Halcyon tokens with fallback");
ok(css.includes("prefers-reduced-motion"), "reduced motion respected");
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
};
for (const [role, chain] of Object.entries(tokenChains)) {
  ok(css.includes(role + " " + chain), `token hierarchy starts with Halcyon and falls back to HA/local: ${role}`);
}
for (const token of ["--halcyon-surface-3", "--halcyon-bg-2", "--halcyon-hi", "--halcyon-accent-2", "--halcyon-accent-3", "--halcyon-card-shadow", "--halcyon-well-shadow", "--halcyon-tile-shadow", "--halcyon-on-shadow", "--halcyon-number-font", "--halcyon-warn-text", "--halcyon-label-case", "--halcyon-label-spacing"]) {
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
const layoutHtml = viewFor(makeHass(), {}).html;
ok(layoutHtml.includes('class="po-layout"') && layoutHtml.includes("po-col po-col--status") && layoutHtml.includes("po-col po-col--details"), "markup exposes two responsive columns");
ok(!/--halcyon-(?:font|text|surface)/.test(jsSource), "JavaScript does not detect or require Halcyon");
ok(!/\bfetch\s*\(|XMLHttpRequest|EventSource|new WebSocket|\.callService\s*\(|\.callWS\s*\(/.test(source), "card is read-only with no network or service calls");
ok(!/^\s*(?:import|export)\s/m.test(source) && !/\brequire\s*\(/.test(source), "distribution has no imports or runtime dependencies");

console.log(`OK Power Outages Card ${I.VERSION}: ${assertions} functional assertions passed`);
