#!/usr/bin/env node
"use strict";

// Frontend tests for the simplified schema-3 runtime model, legacy compatibility,
// editor form markup, notifications and backend settings mirroring. All data is synthetic.

const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const root = path.join(__dirname, "..");
const source = fs.readFileSync(
  path.join(root, "custom_components", "power_outages", "frontend", "power-outages-card.js"),
  "utf8",
);
const jsSource = fs.readFileSync(path.join(root, "src", "power-outages-card.js"), "utf8");
const css = fs.readFileSync(path.join(root, "src", "power-outages-card.css"), "utf8");
const pkg = JSON.parse(fs.readFileSync(path.join(root, "package.json"), "utf8"));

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
    this._connected = false;
  }
  attachShadow() {
    let html = "";
    const nodes = new Map();
    const shadow = {
      get innerHTML() { return html; },
      set innerHTML(value) { html = String(value); nodes.clear(); shadow._pickers = []; },
      get activeElement() { return null; },
      _pickers: [],
      querySelectorAll(selector) {
        if (selector === "[data-runtime-kind='number']") {
          const fields = [...html.matchAll(/<input[^>]*data-runtime-field="([^"]+)"[^>]*data-runtime-kind="number"[^>]*>/g)];
          return fields.map((match) => {
            const key = `number:${match[1]}`;
            if (!nodes.has(key)) {
              nodes.set(key, { dataset: { runtimeField: match[1] }, tagName: "INPUT", value: "", addEventListener() {} });
            }
            return nodes.get(key);
          });
        }
        if (selector === "ha-entity-picker[data-runtime-field]") {
          const matches = [...html.matchAll(/<ha-entity-picker\b([^>]*)>/g)];
          if (shadow._pickers.length === matches.length && shadow._pickers.length > 0) {
            return shadow._pickers;
          }
          const pickers = matches.map((match) => {
            const attrs = match[1];
            const fieldMatch = attrs.match(/data-runtime-field="([^"]+)"/);
            const labelMatch = attrs.match(/\blabel="([^"]*)"/);
            const picker = {
              tagName: "HA-ENTITY-PICKER",
              dataset: { runtimeField: fieldMatch ? fieldMatch[1] : "" },
              initialLabel: labelMatch ? labelMatch[1] : "",
              listeners: {},
              addEventListener(type, listener) { this.listeners[type] = listener; },
            };
            return picker;
          });
          shadow._pickers = pickers;
          return pickers;
        }
        return [];
      },
      querySelector(selector) {
        if (!nodes.has(selector)) {
          nodes.set(selector, {
            attrs: {},
            hidden: false,
            innerHTML: "",
            dataset: {},
            listeners: {},
            setAttribute(name, value) { this.attrs[name] = String(value); },
            addEventListener(type, listener) { this.listeners[type] = listener; },
            remove() {},
          });
        }
        return nodes.get(selector);
      },
    };
    this._shadow = shadow;
    return shadow;
  }
  get shadowRoot() { return this._shadow; }
  get isConnected() { return this._connected; }
  dispatchEvent(event) { this.lastEvent = event; return true; }
  setAttribute() {}
}

function loadCard(options = {}) {
  const defined = [];
  const context = {
    HTMLElement: FakeElement,
    CustomEvent: FakeEvent,
    window: { customCards: [] },
    customElements: {
      get: (name) => (name === "ha-entity-picker" && options.haPicker ? function () {} : undefined),
      define: (name, constructor) => defined.push([name, constructor]),
    },
    console,
    setTimeout,
    clearTimeout,
    document: {
      createElement: () => ({
        dataset: {},
        setAttribute() {},
        remove() {},
        textContent: "",
      }),
    },
  };
  vm.createContext(context);
  vm.runInContext(source, context, { filename: "power-outages-card.js" });
  return { I: context.PowerOutagesCardInternals, context };
}

const { I } = loadCard();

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
  assertions += 1;
  let thrown = null;
  try { fn(); } catch (error) { thrown = error; }
  if (!thrown || !pattern.test(thrown.message)) throw new Error(message);
}
function sleep(ms) { return new Promise((resolve) => setTimeout(resolve, ms)); }
async function flush() { await Promise.resolve(); await Promise.resolve(); await Promise.resolve(); }
function visibleMarkup(card) {
  return String(card.shadowRoot.innerHTML || "").replace(/^<style>[\s\S]*?<\/style>/, "");
}
function countOccurrences(haystack, needle) {
  return haystack.split(needle).length - 1;
}
function blockFor(html, marker) {
  const start = html.indexOf(marker);
  if (start < 0) return "";
  const end = html.indexOf("</div>", start);
  return end < 0 ? html.slice(start) : html.slice(start, end + 6);
}

function state(value, attributes = {}) {
  return {
    state: String(value),
    attributes,
    last_changed: "2026-12-31T10:00:00.000Z",
    last_updated: "2026-12-31T10:00:00.000Z",
    last_reported: "2026-12-31T10:00:00.000Z",
  };
}

function baseStates() {
  return {
    "binary_sensor.synthetic_grid": state("on", { friendly_name: "Zasilanie z sieci", device_class: "power" }),
    "sensor.power_outages_power_source": state("grid", { grid_state: "on" }),
    "sensor.power_outages_status": state("none"),
    "binary_sensor.power_outages_ongoing": state("off", { duration_seconds: 0 }),
    "sensor.power_outages_last_start": state("unknown"),
    "sensor.power_outages_last_end": state("unknown"),
    "sensor.power_outages_last_duration": state("unknown"),
    "sensor.power_outages_count_today": state("0"),
    "sensor.power_outages_count_month": state("0"),
    "sensor.power_outages_count_year": state("0"),
    "sensor.power_outages_count_total": state("0"),
    "sensor.power_outages_time_today": state("0"),
    "sensor.power_outages_time_month": state("0"),
    "sensor.power_outages_time_year": state("0"),
    "sensor.power_outages_time_total": state("0"),
    "sensor.power_outages_average_duration": state("unknown"),
    "sensor.power_outages_uptime_today": state("100", { uptime_text: "100,00%", outage_seconds: 0, count: 0, warnings: [] }),
    "sensor.power_outages_uptime_month": state("100", { uptime_text: "100,00%", outage_seconds: 0, count: 0, warnings: [] }),
    "sensor.power_outages_uptime_year": state("100", { uptime_text: "100,00%", outage_seconds: 0, count: 0, warnings: [] }),
    "sensor.power_outages_history": state("0", { total_events: 0, events: [], last_events: [], ongoing: false }),
    "sensor.power_outages_battery_runtime": state("16520", { source: "estimate", status: "ok", estimate: true, enabled: true }),
    "sensor.synthetic_house_load": state("2000", { unit_of_measurement: "W", device_class: "power", state_class: "measurement", friendly_name: "Obciążenie domu" }),
    "sensor.synthetic_battery_soc": state("80", { unit_of_measurement: "%", device_class: "battery", state_class: "measurement", friendly_name: "SOC baterii" }),
    "sensor.synthetic_battery_capacity": state("16000", { unit_of_measurement: "Wh", friendly_name: "Pojemność baterii" }),
    "number.synthetic_min_soc": state("10", { unit_of_measurement: "%", friendly_name: "Minimalny SOC" }),
    "sensor.synthetic_max_soc": state("95", { unit_of_measurement: "%", friendly_name: "Maksymalny SOC" }),
    "sensor.synthetic_house_runtime": state("48", { unit_of_measurement: "min", friendly_name: "House runtime" }),
  };
}

function makeHass(callWS, stateOverrides = {}) {
  const states = Object.assign(baseStates(), stateOverrides);
  return {
    states,
    language: "pl",
    locale: { language: "pl" },
    config: { time_zone: "Europe/Warsaw" },
    callWS,
  };
}

function newRuntimeConfig(overrides = {}) {
  return Object.assign({
    capacity_source: "manual",
    capacity_value: 16,
    capacity_unit: "kWh",
    soc_entity: "sensor.synthetic_battery_soc",
    min_soc_source: "manual",
    min_soc: 10,
    max_soc_source: "manual",
    max_soc: 100,
    load_entity: "sensor.synthetic_house_load",
  }, overrides);
}

function okResult(seconds = 20160, extra = {}) {
  return Object.assign({
    schema_version: 3,
    mode: "calculated",
    enabled: true,
    status: "ok",
    value: seconds,
    source: "estimate",
    estimate: true,
    valid_until: null,
    capacity_kwh: 16,
    capacity_source: "manual",
    capacity_details: { source: "manual", raw_value: 16, unit: "kWh", capacity_kwh: 16 },
    available_energy_kwh: 11.2,
    soc_percent: 80,
    min_soc_percent: 10,
    max_soc_percent: 100,
    effective_soc_percent: 80,
    available_soc_percent: 70,
    load_power_w: 2000,
    load_power_kw: 2,
    sources: {
      load: { source: "entity", label_key: "entity", entity_id: "sensor.synthetic_house_load", value: 2000, unit: "W" },
      soc: { source: "entity", label_key: "entity", entity_id: "sensor.synthetic_battery_soc", value: 80, unit: "%" },
      capacity: { source: "manual", label_key: "manual", value: 16, unit: "kWh", capacity_kwh: 16 },
      min_soc: { source: "manual", label_key: "manual", value: 10, unit: "%" },
      max_soc: { source: "manual", label_key: "manual", value: 100, unit: "%" },
    },
  }, extra);
}

// ---------------------------------------------------------------------------
// Configuration model, migration and schema-3 payloads
// ---------------------------------------------------------------------------
{
  ok(I.VERSION === pkg.version, "card version matches package.json");
  ok(I.normalizeConfig({}).runtime === null, "missing runtime keeps legacy integration sensor compatibility");
  ok(I.normalizeConfig({ runtime: null }).runtime === null, "null runtime is legacy compatibility");
  throws(() => I.normalizeConfig({ runtime: "calculated" }), /runtime configuration must be an object/, "runtime must be an object");

  const legacySensor = I.normalizeConfig({ runtime: { mode: "sensor", runtime_entity: " sensor.custom_runtime " } });
  equal(legacySensor.runtime, { legacy_sensor: true, mode: "sensor", runtime_entity: "sensor.custom_runtime" }, "legacy sensor mode preserved explicitly");
  equal(I.runtimeRequestPayload(legacySensor.runtime), {
    type: "power_outages/runtime_calculate",
    mode: "sensor",
    runtime_entity: "sensor.custom_runtime",
  }, "legacy sensor payload unchanged");
  equal(I.runtimeWatchEntities(legacySensor.runtime), ["sensor.custom_runtime"], "legacy sensor watches runtime entity");
  equal(I.normalizeConfig({ runtime: { mode: "disabled" } }).runtime, { disabled: true }, "legacy disabled mode hides runtime tile");

  const migrated = I.normalizeConfig({
    runtime: {
      mode: "calculated",
      load_entity: " sensor.deye_load ",
      soc_source: "manual",
      soc_value: "75",
      soc_entity: "sensor.ignored_manual_soc",
      capacity_source: "profile",
      profile: "deye_se_f16_c_lv",
      capacity_calculation: "voltage_ah",
      nominal_voltage_v: "51.2",
      capacity_ah: "314",
      modules: "2",
      capacity_kwh: "16",
      min_soc_source: "default",
      efficiency: 95,
      efficiency_source: "manual",
    },
  }).runtime;
  equal(migrated.capacity_source, "manual", "profile source is not kept; manual capacity migrates");
  equal([migrated.capacity_value, migrated.capacity_unit], [16, "kWh"], "old manual capacity_kwh maps to capacity_value/kWh");
  equal([migrated.min_soc_source, migrated.min_soc], ["manual", 10], "old default min SOC maps to manual 10%");
  equal([migrated.max_soc_source, migrated.max_soc], ["manual", 100], "new model gets explicit default max SOC 100%");
  equal(migrated.load_entity, "sensor.deye_load", "load entity trimmed and preserved");
  ok(!Object.prototype.hasOwnProperty.call(migrated, "soc_entity"), "manual SOC is not migrated to a live SOC entity");
  for (const removed of ["profile", "modules", "capacity_calculation", "nominal_voltage_v", "capacity_ah", "efficiency", "efficiency_source", "soc_source", "soc_value"]) {
    ok(!Object.prototype.hasOwnProperty.call(migrated, removed), `removed v2 field ${removed} is not exported`);
  }

  const sourceMigration = I.normalizeConfig({
    runtime: {
      mode: "calculated",
      soc_source: "entity",
      soc_entity: "sensor.soc",
      capacity_source: "entity",
      capacity_entity: "sensor.capacity",
      min_soc_source: "entity",
      min_soc_entity: "number.min_soc",
      max_soc_source: "entity",
      max_soc_entity: "sensor.max_soc",
      load_entity: "sensor.load",
    },
  }).runtime;
  equal(sourceMigration, {
    capacity_source: "entity",
    capacity_entity: "sensor.capacity",
    soc_entity: "sensor.soc",
    load_entity: "sensor.load",
    min_soc_source: "entity",
    min_soc_entity: "number.min_soc",
    max_soc_source: "entity",
    max_soc_entity: "sensor.max_soc",
  }, "entity sources migrate one-to-one without inventing values");

  const emptyEntitySource = I.normalizeConfig({ runtime: { capacity_source: "entity", min_soc_source: "entity", max_soc_source: "entity" } }).runtime;
  equal([emptyEntitySource.capacity_source, emptyEntitySource.min_soc_source, emptyEntitySource.max_soc_source], ["entity", "entity", "entity"], "entity source selections survive before picking an entity");

  const rt = I.normalizeConfig({ runtime: newRuntimeConfig({ capacity_value: "16", min_soc: "12.5", max_soc: "95.5" }) }).runtime;
  equal([rt.capacity_value, rt.min_soc, rt.max_soc], [16, 12.5, 95.5], "numeric YAML strings normalize");
  const exported = I.exportCardConfig({ runtime: rt, title: "Test" });
  equal(I.normalizeConfig(exported).runtime, rt, "schema-3 config round-trips through YAML export");

  const stub = I.runtimeStubConfig(makeHass());
  equal(stub, {
    capacity_source: "manual",
    capacity_unit: "kWh",
    min_soc_source: "manual",
    min_soc: 10,
    max_soc_source: "manual",
    max_soc: 100,
  }, "stub proposes no device-specific entities or capacity values");
  ok(!JSON.stringify(stub).toLowerCase().includes("deye"), "stub is vendor independent");
  equal(I.runtimeWatchEntities({ disabled: true }), [], "disabled runtime watches nothing");
  equal(I.runtimeWatchEntities(null), [], "legacy missing runtime has no per-card watch entities");

  const watch = I.runtimeWatchEntities(newRuntimeConfig({
    capacity_source: "entity",
    capacity_entity: "sensor.capacity",
    min_soc_source: "entity",
    min_soc_entity: "number.min_soc",
    max_soc_source: "entity",
    max_soc_entity: "sensor.max_soc",
  }));
  equal(watch, ["sensor.synthetic_house_load", "sensor.synthetic_battery_soc", "sensor.capacity", "number.min_soc", "sensor.max_soc"], "watch list follows active entity sources only");
  const watchManual = I.runtimeWatchEntities(newRuntimeConfig());
  equal(watchManual, ["sensor.synthetic_house_load", "sensor.synthetic_battery_soc"], "manual capacity/min/max are not watched");
  equal(I.runtimeRequestPayload(newRuntimeConfig()), {
    type: "power_outages/runtime_calculate",
    schema_version: 3,
    mode: "calculated",
    capacity_source: "manual",
    capacity_unit: "kWh",
    soc_entity: "sensor.synthetic_battery_soc",
    min_soc_source: "manual",
    max_soc_source: "manual",
    load_entity: "sensor.synthetic_house_load",
    capacity_value: 16,
    min_soc: 10,
    max_soc: 100,
  }, "schema-3 payload contains only simple-model fields");
  const payloadText = JSON.stringify(I.runtimeRequestPayload(newRuntimeConfig()));
  for (const forbidden of ["profile", "recognition", "modules", "efficiency", "soc_value", "soc_source"]) {
    ok(!payloadText.includes(`"${forbidden}"`), `schema-3 payload omits ${forbidden}`);
  }
  const entityPayload = I.runtimeRequestPayload(newRuntimeConfig({
    capacity_source: "entity",
    capacity_entity: "sensor.capacity",
    min_soc_source: "entity",
    min_soc_entity: "number.min_soc",
    max_soc_source: "entity",
    max_soc_entity: "sensor.max_soc",
    capacity_value: undefined,
    min_soc: undefined,
    max_soc: undefined,
  }));
  equal(entityPayload.capacity_entity, "sensor.capacity", "entity capacity forwarded");
  equal(entityPayload.min_soc_entity, "number.min_soc", "min SOC entity forwarded");
  equal(entityPayload.max_soc_entity, "sensor.max_soc", "max SOC entity forwarded");
  ok(!("capacity_value" in entityPayload) && !("min_soc" in entityPayload) && !("max_soc" in entityPayload), "inactive manual values omitted from entity-source payload");
  equal(I.runtimeModeFor(null), "disabled", "missing runtime has no per-card calculation mode");
  equal(I.runtimeModeFor({ disabled: true }), "disabled", "disabled runtime mode helper");
  equal(I.runtimeModeFor({ legacy_sensor: true }), "sensor", "legacy sensor runtime mode helper");
  equal(I.runtimeModeFor(newRuntimeConfig()), "calculated", "new config reports calculated mode");
}

// ---------------------------------------------------------------------------
// Notification configuration helpers
// ---------------------------------------------------------------------------
{
  const en = I.defaultNotificationConfig("en");
  const pl = I.defaultNotificationConfig("pl");
  ok(en.outage.title === "Power outage" && en.restore.title === "Power restored" && en.outage.enabled && en.restore.enabled, "localized English notification defaults");
  ok(pl.outage.title === "Awaria zasilania" && pl.restore.title === "Powrót zasilania", "localized Polish notification defaults");
  ok(en.outage.title !== pl.outage.title && en.outage.message.includes("energy storage") && pl.outage.message.includes("magazynu"), "notification defaults are translated independently");
  equal(en.soc_thresholds, [], "defaults have no SOC thresholds");

  const normalized = I.normalizeNotificationConfig({
    outage: { enabled: false, title: " A ", message: " B ", icon: " mdi:power ", priority: "bogus" },
    restore: { enabled: true, title: "R", message: "M", priority: "high" },
    soc_thresholds: [
      { id: "low", name: "Niski", soc: 20, title: "T20", message: "M20", icon: "mdi:battery", priority: "low", enabled: true },
      { id: "high", name: "Wysoki", soc: 50, title: "T50", message: "M50", priority: "critical", enabled: false },
      { id: "low", soc: 60, title: "duplicate id skipped" },
      { id: "bad-range", soc: 120, title: "skip", message: "skip" },
      { id: "wrong", soc: "not-a-number" },
      { id: "zero", soc: 0, title: "T0", message: "M0" },
    ],
  });
  equal(normalized.outage.priority, "normal", "unknown priority falls back to normal");
  equal(normalized.outage.icon, "mdi:power", "icon is trimmed");
  equal(normalized.soc_thresholds.map((item) => [item.id, item.soc]), [["high", 50], ["low", 20], ["zero", 0]], "thresholds sorted descending; duplicate id and invalid SOC skipped");
  equal(normalized.soc_thresholds[0].priority, "critical", "threshold priority preserved");
  equal(normalized.soc_thresholds[0].enabled, false, "threshold enabled flag preserved");
  equal(normalized.soc_thresholds[2].priority, "normal", "missing threshold priority defaults to normal");
  throws(() => I.normalizeNotificationConfig([]), /notifications configuration must be an object/, "array notifications rejected");

  const first = I.newSocNotification("pl", []);
  equal([first.soc, first.enabled, first.priority, first.title], [80, true, "high", "Niski poziom baterii"], "new threshold has useful localized defaults");
  const second = I.newSocNotification("pl", [first]);
  equal(second.soc, 70, "next generated threshold uses next unused level");
  ok(typeof first.id === "string" && first.id.length > 0 && first.id !== second.id, "threshold IDs are generated and unique");
  const allButTen = [80, 70, 60, 50, 40, 30, 20, 10].map((soc) => ({ soc }));
  equal(I.newSocNotification("en", allButTen).soc, 49, "fallback threshold decrements from 50 until an unused level is found");
}

// ---------------------------------------------------------------------------
// Backend result -> view model and card rendering
// ---------------------------------------------------------------------------
{
  const mapped = I.runtimeDataFromBackend(okResult(), "calculated");
  ok(mapped.visible && mapped.available && mapped.estimate, "ok calculated result is available and estimated");
  equal([mapped.seconds, mapped.capacityKwh, mapped.availableEnergyKwh, mapped.loadPowerW, mapped.loadPowerKw], [20160, 16, 11.2, 2000, 2], "backend fields mapped without client calculation");
  equal(I.runtimeDataFromBackend(okResult(100, { status: "no_load", value: null, load_power_w: 0, load_power_kw: 0 }), "calculated").status, "no_load", "no-load status preserved");
  equal(I.runtimeDataFromBackend({ mode: "calculated", status: "stale_data", value: 123 }, "calculated").status, "stale_data", "stale_data status preserved for new model");
  equal(I.runtimeDataFromBackend({ mode: "sensor", status: "stale", value: null, source: "runtime_entity", estimate: false }, "sensor").status, "stale", "legacy stale status preserved");
  ok(I.runtimeDataFromBackend({ mode: "disabled", status: "disabled" }, "calculated").visible === false, "disabled result hides runtime tile");
  equal(I.formatKwh(11.2, "pl"), "11,2 kWh", "Polish kWh formatting");
  equal(I.formatKwh(11.2, "en"), "11.2 kWh", "English kWh formatting");
  equal(I.formatLocalizedNumber(0, "pl", 2, true), "0", "zero formats without trailing decimals");
  equal(I.runtimeSourceLabel("pl", "manual", "manual"), "Wartość ręczna", "manual source label PL");
  equal(I.runtimeSourceLabel("en", "entity", "entity"), "Home Assistant entity", "entity source label EN");

  const { I: pickerI } = loadCard({ haPicker: true });
  const card = new pickerI.PowerOutagesCard();
  const config = pickerI.normalizeConfig({ title: "Test", language: "pl", grid_entity: "binary_sensor.synthetic_grid", runtime: newRuntimeConfig() });
  card.setConfig(config);
  card._hass = makeHass();
  card._isConnected = true;
  card._runtimeRequestSeq = 1;
  card._runtimeResultKey = JSON.stringify(card._config.runtime);
  card._applyRuntimeResult(1, okResult());
  let html = visibleMarkup(card);
  ok(html.includes('data-role="battery-runtime" data-state="ok" data-active="false" data-available="true" data-source="estimate"'), "calculated runtime tile is standard on grid");
  ok(html.includes('data-estimate="true"') && html.includes('data-capacity-source="manual"'), "estimate and capacity source exposed as data attributes");
  ok(html.includes('data-grid-source="binary_sensor.synthetic_grid"'), "grid source entity exposed");
  ok(html.includes('data-capacity-kwh="16"') && html.includes('data-available-energy-kwh="11.2"') && html.includes('data-soc-percent="80"') && html.includes('data-load-w="2000"'), "runtime numeric telemetry exposed");
  ok(html.includes("Czas podtrzymania") && !html.includes("Szacunek"), "3.1 runtime title rendered without estimate tag");
  ok(html.includes("05:36:00"), "runtime rendered as HH:MM:SS");
  for (const metric of ["Pojemność", "16 kWh", "Dostępna energia", "11,2 kWh", "SOC", "80%", "Zakres", "10–100%", "Obciążenie", "2 kW"]) {
    ok(html.includes(metric), `runtime tile metric rendered: ${metric}`);
  }
  ok(html.includes('class="po-runtime-main"') && html.includes('class="po-runtime-separator"') && html.includes('class="po-runtime-toggle"'), "runtime clock, horizontal separator and disclosure button rendered");
  ok(html.includes('id="po-runtime-details"') && html.includes('class="po-runtime-details"') && html.includes('data-runtime-metric="available_energy"'), "two-column collapsible runtime details list present");
  ok(html.includes('data-action="toggle-runtime-details"') && html.includes('aria-expanded="true"') && html.includes('aria-controls="po-runtime-details"'), "runtime disclosure exposes ARIA state and controls");
  ok(!html.includes("po-tile--active"), "calculated runtime is not highlighted while mains power is available");
  ok(!html.includes("undefined") && !html.includes("NaN"), "no rendering artefacts in calculated tile");

  // Actual outage: existing calculated data keeps the clock and receives the Halcyon highlight.
  const outageHass = makeHass(undefined, {
    "sensor.power_outages_power_source": state("battery", { grid_state: "off", backup_state: "on" }),
    "sensor.power_outages_status": state("ongoing"),
    "binary_sensor.power_outages_ongoing": state("on", { duration_seconds: 125 }),
    "binary_sensor.power_outages_backup_power": state("on"),
    "binary_sensor.power_outages_grid_available": state("off"),
  });
  card._hass = outageHass;
  card._render();
  html = visibleMarkup(card);
  ok(html.includes('data-role="battery-runtime" data-state="ok" data-active="true" data-available="true"'), "runtime tile marked active during actual outage");
  ok(html.includes("po-runtime-tile po-element po-element--full po-tile--active"), "runtime tile uses the active highlight class only during outage");
  ok(html.includes("05:36:00"), "outage highlight keeps the same clock value");
  card._hass = makeHass();
  card._render();

  card._runtimeRequestSeq = 2;
  card._applyRuntimeResult(2, okResult(1, { status: "no_load", value: null, load_power_w: 0, load_power_kw: 0, available_energy_kwh: 11.2 }));
  html = visibleMarkup(card);
  ok(html.includes('data-state="no_load"') && html.includes("Brak obciążenia"), "zero load renders No load state");
  ok(html.includes('class="po-runtime-empty">—<'), "zero load does not render infinity or fake time");
  const noLoadTile = html.match(/<article[^>]*data-role="battery-runtime"[\s\S]*?<\/article>/);
  ok(Boolean(noLoadTile) && !noLoadTile[0].includes("00:00:00") && !noLoadTile[0].includes("Infinity"), "zero-load tile shows no infinite/zero clock");
  ok(html.includes("0 W") && html.includes("11,2 kWh"), "zero-load tile can still present other known metrics");

  card._runtimeRequestSeq = 3;
  card._applyRuntimeResult(3, okResult(1, { status: "invalid_unit", value: null, error_field: "load_entity", load_power_w: null, load_power_kw: null, available_energy_kwh: null }));
  html = visibleMarkup(card);
  ok(html.includes('data-state="invalid_unit"') && html.includes("Brak danych"), "invalid unit renders No data");
  ok(html.includes('class="po-runtime-empty">—<'), "invalid data renders em dash value");

  card._runtimeRequestSeq = 4;
  card._applyRuntimeResult(4, { mode: "calculated", status: "soc_below_min", value: null, available_energy_kwh: 0, soc_percent: 5, min_soc_percent: 10, max_soc_percent: 100, load_power_w: 1500, load_power_kw: 1.5 });
  html = visibleMarkup(card);
  ok(html.includes('data-state="soc_below_min"') && html.includes("Brak danych"), "SOC below reserve renders No data rather than negative runtime");

  card._runtimeRequestSeq = 5;
  card._applyRuntimeResult(5, { mode: "calculated", status: "stale_data", value: null, error_field: "soc_entity", load_power_w: null, load_power_kw: null, soc_percent: null });
  html = visibleMarkup(card);
  ok(html.includes('data-state="stale_data"') && html.includes("Brak danych"), "stale calculation renders No data");
  ok(!html.includes('data-runtime-metric="load"') && !html.includes('data-load-w='), "stale calculation omits stale load telemetry");

  // Legacy runtime sensor contract still renders the backend value and stale state.
  const legacyCard = new pickerI.PowerOutagesCard();
  legacyCard.setConfig(pickerI.normalizeConfig({ language: "pl", runtime: { mode: "sensor", runtime_entity: "sensor.synthetic_house_runtime" } }));
  legacyCard._hass = makeHass();
  legacyCard._isConnected = true;
  legacyCard._runtimeRequestSeq = 1;
  legacyCard._runtimeResultKey = JSON.stringify(legacyCard._config.runtime);
  legacyCard._applyRuntimeResult(1, { mode: "sensor", enabled: true, status: "ok", value: 2880, source: "runtime_entity", estimate: false });
  html = visibleMarkup(legacyCard);
  ok(html.includes('data-source="runtime_entity"') && html.includes('data-estimate="false"') && html.includes("00:48:00"), "legacy sensor mode renders backend value without estimate tag");
  legacyCard._runtimeResultSeq = 1;
  legacyCard._runtimeRequestSeq = 2;
  legacyCard._applyRuntimeResult(2, { mode: "sensor", status: "stale", value: null, source: "runtime_entity", estimate: false });
  ok(visibleMarkup(legacyCard).includes('data-state="stale"') && visibleMarkup(legacyCard).includes("Brak danych"), "legacy stale status still renders No data");

  // Disabled feature: no tile, no calculation request, no requests at all.
  const disabledCalls = [];
  const disabledCard = new pickerI.PowerOutagesCard();
  disabledCard.setConfig(pickerI.normalizeConfig({ language: "pl", runtime: { disabled: true } }));
  disabledCard._isConnected = true;
  disabledCard._hass = makeHass((msg) => { disabledCalls.push(msg); return Promise.resolve(okResult()); });
  disabledCard._render();
  disabledCard._syncRuntime();
  disabledCard._scheduleRuntimeEvaluation(0);
  html = visibleMarkup(disabledCard);
  ok(!html.includes('data-role="battery-runtime"'), "disabled runtime tile is not rendered");
  ok(!html.includes("Czas podtrzymania"), "disabled runtime renders no runtime title");
  ok(!html.includes('class="po-runtime-empty"'), "disabled runtime renders no placeholder element");
  equal(disabledCalls, [], "disabled runtime performs no backend calculation");
  disabledCard._clearRuntimeTimers();

  // Loading state is visible while calculation result is pending.
  const loadingCard = new pickerI.PowerOutagesCard();
  loadingCard.setConfig(pickerI.normalizeConfig({ language: "pl", runtime: newRuntimeConfig() }));
  loadingCard._hass = makeHass();
  loadingCard._render();
  html = visibleMarkup(loadingCard);
  ok(html.includes('data-state="loading"') && html.includes("Brak danych"), "pending calculation renders visible loading placeholder inside runtime tile");

  equal(pickerI.formatHms(20160), "05:36:00", "control example is formatted as HH:MM:SS");
  ok(!jsSource.includes("available_Wh =") && !jsSource.includes("runtime_seconds =") && !jsSource.includes("available_energy_wh ="), "card does not duplicate backend formula");
}

// ---------------------------------------------------------------------------
// Editor markup: simple fields, conditional sources, real HA picker labels
// ---------------------------------------------------------------------------
{
  const { I: pickerI } = loadCard({ haPicker: true });
  const s = pickerI.STRINGS.pl;
  const hass = makeHass();
  const editor = new pickerI.PowerOutagesCardEditor();
  editor.setConfig({ language: "pl", runtime: newRuntimeConfig() });
  editor.hass = hass;
  let html = editor.shadowRoot.innerHTML;

  ok(html.includes('class="po-editor"'), "visual editor renders");
  ok(html.includes('data-section="general"') && html.includes('data-section="runtime"') && html.includes('data-section="notifications"') && html.includes('data-section="layout"'), "editor has basic, runtime, notification and layout sections");
  ok(html.includes(`>${s.editor_layout_title}<`), "layout section uses localized heading");
  ok(html.includes('class="po-layout-editor"') && (html.match(/<div class="po-layout-editor-row/g) || []).length === 6, "layout editor renders six rows");
  for (const id of ["power_source", "outage_status", "battery_runtime", "history", "availability", "statistics"]) {
    ok(html.includes(`data-layout-visible="${id}"`) && html.includes(`data-layout-move-up="${id}"`) && html.includes(`data-layout-move-down="${id}"`) && html.includes(`data-layout-drag-handle="${id}"`), `layout row buttons and handle rendered for ${id}`);
  }
  ok(html.includes(">Ukryj</button>") && !html.includes('data-layout-position="power_source"'), "layout editor uses direct visibility and move buttons instead of a position select");
  ok(html.includes(`title="${s.editor_show_history_hint}"`), "history visibility button keeps the legacy hint");
  ok(html.includes(`>${s.editor_section_runtime}<`), "runtime section uses localized heading");
  ok(html.includes(`data-runtime-group="measurements"`) && html.includes(`data-runtime-group="storage"`), "runtime has separate measurement and storage fieldsets");
  ok(html.includes(`>${s.editor_runtime_measurements_title}<`) && html.includes(`>${s.editor_runtime_storage_title}<`), "fieldset legends localized");
  ok(!html.includes('data-runtime-field="mode"') && !html.includes("Automatyczne obliczanie") && !html.includes("Automatic calculation"), "old runtime mode selector is gone");
  ok(!html.includes("capacity_calculation") && !html.includes("profile") && !html.includes("efficiency") && !html.includes("SE-F16"), "no profile/recognition/efficiency controls remain");
  for (const field of ["grid_entity", "load_entity", "soc_entity", "capacity_source", "capacity_value", "capacity_unit", "min_soc_source", "min_soc", "max_soc_source", "max_soc"]) {
    ok(html.includes(`data-runtime-field="${field}"`), `runtime field rendered: ${field}`);
  }
  ok(!html.includes('data-field-wrap="capacity_entity"') && !html.includes('data-field-wrap="min_soc_entity"') && !html.includes('data-field-wrap="max_soc_entity"'), "entity pickers hidden while manual sources selected");
  ok(html.includes('data-field-wrap="min_soc_entity"') === false && html.includes("id=\"po-runtime-min_soc\""), "manual min SOC input visible");
  ok(html.includes("po-input-group") && html.includes('id="po-runtime-capacity_unit"') && html.includes(">kWh<") && html.includes(">Wh<"), "capacity manual field has adjacent unit selector");

  // All six runtime descriptions are visible help text.
  for (const key of ["editor_grid_hint", "editor_load_hint", "editor_soc_hint", "editor_capacity_hint", "editor_min_soc_hint", "editor_max_soc_hint", "editor_capacity_source_hint", "editor_min_soc_source_hint", "editor_max_soc_source_hint"]) {
    ok(html.includes(s[key]), `short field explanation present: ${key}`);
  }
  for (const key of ["editor_title_hint", "editor_language_hint", "editor_history_limit_hint", "editor_show_history_hint", "editor_compact_hint"]) {
    ok(html.includes(s[key]), `basic field explanation present: ${key}`);
  }

  // Real HA entity picker owns its visible label; no duplicate outer .po-field-label.
  const loadBlock = blockFor(html, 'data-field-wrap="load_entity"');
  ok(loadBlock.includes("<ha-entity-picker"), "real HA picker used when custom element exists");
  ok(loadBlock.includes(`label="${s.editor_load_label}"`) && loadBlock.includes(`data-field-label="${s.editor_load_label}"`), "picker receives its localized label");
  ok(!loadBlock.includes('class="po-field-label"'), "real picker field has no duplicate external visible label");
  equal(editor.shadowRoot._pickers.length, 3, "picker wiring executed for grid, load and SOC fields");
  for (const picker of editor.shadowRoot._pickers) {
    ok(typeof picker.label === "string" && picker.label.length > 0, "picker label property assigned");
    ok(Array.isArray(picker.includeDomains) && picker.includeDomains.length > 0, "picker domain restriction assigned");
    ok(picker.hass === hass, "picker receives hass object");
  }
  ok(html.includes(`id="po-runtime-grid_entity"`) && html.includes(`label="${s.editor_grid_label}"`), "grid binary_sensor picker present");
  ok(html.includes("data-runtime-domains=\"binary_sensor\"") && html.includes("data-runtime-domains=\"sensor\""), "grid picker restricted to binary_sensor; measurement pickers to sensor");

  // Native fallback keeps one explicit label.
  const fallbackEditor = new I.PowerOutagesCardEditor();
  fallbackEditor.setConfig({ language: "en", runtime: newRuntimeConfig() });
  fallbackEditor.hass = makeHass();
  const fallbackHtml = fallbackEditor.shadowRoot.innerHTML;
  const fallbackLoad = blockFor(fallbackHtml, 'data-field-wrap="load_entity"');
  ok(!fallbackHtml.includes("<ha-entity-picker"), "native select fallback used without ha-entity-picker");
  ok(fallbackLoad.includes('<label class="po-field-label"') && fallbackLoad.includes('data-runtime-kind="entity-select"'), "fallback select has exactly one label wrapper");
  ok(fallbackLoad.includes("sensor.synthetic_house_load"), "fallback select lists current hass entities");

  // Source switches expose the right conditional fields and commit config.
  const runtimeEditor = new pickerI.PowerOutagesCardEditor();
  runtimeEditor.setConfig({ language: "pl", runtime: newRuntimeConfig() });
  runtimeEditor.hass = hass;
  runtimeEditor.lastEvent = null;
  runtimeEditor._onRuntimeSelectChange({ currentTarget: { dataset: { runtimeField: "capacity_source" }, value: "entity" } });
  ok(runtimeEditor.lastEvent && runtimeEditor.lastEvent.type === "config-changed", "source switch emits config-changed");
  equal(runtimeEditor.lastEvent.detail.config.runtime.capacity_source, "entity", "capacity source switched to entity");
  ok(runtimeEditor.lastEvent.detail.config.runtime.capacity_source === "entity" && runtimeEditor.shadowRoot.innerHTML.includes('data-field-wrap="capacity_entity"'), "capacity entity picker appears after selecting entity source");
  ok(!runtimeEditor.shadowRoot.innerHTML.includes('id="po-runtime-capacity_value"'), "manual capacity input hidden for entity source");
  runtimeEditor._onRuntimeEntityValue("capacity_entity", "sensor.synthetic_battery_capacity");
  equal(runtimeEditor.lastEvent.detail.config.runtime.capacity_entity, "sensor.synthetic_battery_capacity", "capacity entity stored");
  ok(runtimeEditor.shadowRoot.innerHTML.includes('data-field-wrap="capacity_entity"'), "selected entity remains visible");

  runtimeEditor._onRuntimeSelectChange({ currentTarget: { dataset: { runtimeField: "min_soc_source" }, value: "entity" } });
  ok(runtimeEditor.shadowRoot.innerHTML.includes('data-field-wrap="min_soc_entity"') && !runtimeEditor.shadowRoot.innerHTML.includes('id="po-runtime-min_soc"'), "min SOC entity replaces manual input");
  runtimeEditor._onRuntimeEntityValue("min_soc_entity", "number.synthetic_min_soc");
  equal(runtimeEditor.lastEvent.detail.config.runtime.min_soc_entity, "number.synthetic_min_soc", "min SOC entity stored");
  runtimeEditor._onRuntimeSelectChange({ currentTarget: { dataset: { runtimeField: "max_soc_source" }, value: "entity" } });
  ok(runtimeEditor.shadowRoot.innerHTML.includes('data-field-wrap="max_soc_entity"') && !runtimeEditor.shadowRoot.innerHTML.includes('id="po-runtime-max_soc"'), "max SOC entity replaces manual input");
  runtimeEditor._onRuntimeEntityValue("max_soc_entity", "sensor.synthetic_max_soc");
  equal(runtimeEditor.lastEvent.detail.config.runtime.max_soc_entity, "sensor.synthetic_max_soc", "max SOC entity stored");
  equal(I.runtimeWatchEntities(runtimeEditor._config.runtime), ["sensor.synthetic_battery_soc", "sensor.synthetic_house_load", "sensor.synthetic_battery_capacity", "number.synthetic_min_soc", "sensor.synthetic_max_soc"].sort((a, b) => I.runtimeWatchEntities(runtimeEditor._config.runtime).indexOf(a) - I.runtimeWatchEntities(runtimeEditor._config.runtime).indexOf(b)), "source edits update active watch entities");
  ok(runtimeEditor.lastEvent.detail.config.runtime.capacity_value === undefined, "manual capacity value dropped when source is entity");

  // Switching back to manual restores inputs with defaults.
  runtimeEditor._onRuntimeSelectChange({ currentTarget: { dataset: { runtimeField: "capacity_source" }, value: "manual" } });
  ok(runtimeEditor.shadowRoot.innerHTML.includes('id="po-runtime-capacity_value"'), "manual capacity input returns when source is manual");

  // Numeric inputs, drafts and validation.
  const numberEditor = new pickerI.PowerOutagesCardEditor();
  numberEditor.setConfig({ language: "pl", runtime: newRuntimeConfig({ capacity_value: undefined, min_soc: 10, max_soc: 100 }) });
  numberEditor.hass = hass;
  numberEditor.lastEvent = null;
  numberEditor._onRuntimeNumberChange({ currentTarget: { dataset: { runtimeField: "capacity_value" }, value: "0" } });
  ok(numberEditor.lastEvent === null, "non-positive capacity is not emitted");
  ok(numberEditor.shadowRoot.innerHTML.includes("Wpisz poprawną wartość.") && numberEditor.shadowRoot.innerHTML.includes('aria-invalid="true"'), "invalid capacity shows inline validation error");
  ok(numberEditor.shadowRoot.innerHTML.includes('value="0"'), "invalid draft value stays visible");
  numberEditor._onRuntimeNumberChange({ currentTarget: { dataset: { runtimeField: "capacity_value" }, value: "16" } });
  ok(numberEditor.lastEvent && numberEditor.lastEvent.detail.config.runtime.capacity_value === 16, "valid capacity commits and emits config");
  numberEditor._onRuntimeSelectChange({ currentTarget: { dataset: { runtimeField: "capacity_unit" }, value: "Wh" } });
  equal(numberEditor.lastEvent.detail.config.runtime.capacity_unit, "Wh", "capacity unit Wh stored");
  equal(numberEditor._editorRuntime.capacity_unit, "Wh", "working runtime retains Wh unit");
  ok(numberEditor.shadowRoot.innerHTML.includes("Wpisz poprawną wartość.") === false, "error clears after valid capacity");
  numberEditor.lastEvent = null;
  numberEditor._onRuntimeNumberChange({ currentTarget: { dataset: { runtimeField: "max_soc" }, value: "5" } });
  ok(numberEditor.lastEvent === null, "min SOC >= max SOC prevents emitting inconsistent config");
  ok(numberEditor.shadowRoot.innerHTML.includes("Minimalny SOC musi być niższy niż maksymalny."), "SOC range validation is shown");
  numberEditor._onRuntimeNumberChange({ currentTarget: { dataset: { runtimeField: "max_soc" }, value: "95" } });
  ok(numberEditor.lastEvent && numberEditor.lastEvent.detail.config.runtime.max_soc === 95, "valid SOC range clears error and commits");
  ok(!numberEditor.shadowRoot.innerHTML.includes("Minimalny SOC musi być niższy niż maksymalny."), "SOC range error disappears after fix");
  numberEditor.lastEvent = null;
  numberEditor.lastEvent = null;
  numberEditor._onRuntimeNumberChange({ currentTarget: { dataset: { runtimeField: "min_soc" }, value: "120" } });
  ok(numberEditor.lastEvent === null && numberEditor.shadowRoot.innerHTML.includes("Wpisz poprawną wartość."), "SOC outside 0-100 is rejected with inline error");
  numberEditor._onRuntimeNumberChange({ currentTarget: { dataset: { runtimeField: "min_soc" }, value: "5" } });
  ok(numberEditor.lastEvent && numberEditor.lastEvent.detail.config.runtime.min_soc === 5, "corrected min SOC clears validation and commits");
  numberEditor._onRuntimeEntityValue("grid_entity", "binary_sensor.synthetic_grid");
  equal(numberEditor.lastEvent.detail.config.grid_entity, "binary_sensor.synthetic_grid", "grid entity stored on card config");

  // Source status panel shows actual configured source and current grid state.
  const panelEditor = new pickerI.PowerOutagesCardEditor();
  panelEditor.setConfig({ language: "pl", grid_entity: "binary_sensor.synthetic_grid", runtime: newRuntimeConfig() });
  panelEditor.hass = hass;
  const panelHtml = panelEditor.shadowRoot.innerHTML;
  ok(panelHtml.includes(s.editor_sources_title) && panelHtml.includes('data-source-key="grid"') && panelHtml.includes("binary_sensor.synthetic_grid"), "parameter source panel shows real grid entity");
  ok(panelHtml.includes("sensor.synthetic_house_load") && panelHtml.includes("sensor.synthetic_battery_soc"), "parameter source panel shows real measurement entities");
  ok(panelHtml.includes("16 kWh") && panelHtml.includes("10%") && panelHtml.includes("100%"), "parameter source panel shows current configured values/units");
  ok(panelHtml.includes('data-editor-preview') && panelHtml.includes(s.editor_preview_title), "editor runtime preview present");
}

// ---------------------------------------------------------------------------
// Editor notifications: defaults, validation, stable IDs, add/delete/toggle
// ---------------------------------------------------------------------------
{
  const { I: pickerI } = loadCard({ haPicker: true });
  const s = pickerI.STRINGS.pl;
  const editor = new pickerI.PowerOutagesCardEditor();
  editor.setConfig({ language: "pl", runtime: newRuntimeConfig() });
  editor.hass = makeHass();
  let html = editor.shadowRoot.innerHTML;
  ok(html.includes(`data-notify-card="outage"`) && html.includes(`data-notify-card="restore"`), "outage and restore notification forms rendered");
  ok(html.includes(s.editor_notify_outage_title) && html.includes(s.editor_notify_restore_title), "notification group legends localized");
  ok(html.includes("Awaria zasilania") && html.includes("Powrót zasilania"), "localized default titles prefilled");
  ok(html.includes(s.editor_notify_empty) && html.includes('data-action="add-threshold"'), "empty SOC threshold list and add button rendered");
  ok(html.includes(s.editor_notify_variables_hint), "template variable help shown");
  for (const key of ["editor_notify_outage_hint", "editor_notify_restore_hint", "editor_notify_soc_hint", "editor_notify_enabled_hint", "editor_notify_title_hint", "editor_notify_message_hint", "editor_notify_icon_hint", "editor_notify_priority_hint"]) {
    ok(html.includes(s[key]), `notification field explanation present: ${key}`);
  }
  for (const priority of ["low", "normal", "high", "critical"]) {
    ok(html.includes(`value="${priority}"`), `priority option rendered: ${priority}`);
  }

  // Disable outage notification.
  editor.lastEvent = null;
  editor._onNotificationEntryChange({ currentTarget: { dataset: { notifyEntry: "outage", notifyField: "enabled" }, type: "checkbox", checked: false } });
  ok(editor.lastEvent && editor.lastEvent.detail.config.notifications.outage.enabled === false, "outage notification can be disabled");
  ok(editor.lastEvent.detail.config.notifications.restore.enabled === true, "restore notification unaffected by outage toggle");

  // Required title validation.
  editor.lastEvent = null;
  editor._onNotificationEntryChange({ currentTarget: { dataset: { notifyEntry: "restore", notifyField: "title" }, type: "text", value: "" } });
  ok(editor.lastEvent === null, "empty enabled notification title is not emitted");
  ok(editor.shadowRoot.innerHTML.includes("To pole jest wymagane.") && editor.shadowRoot.innerHTML.includes('id="po-notify-restore-title-error"'), "required notification title error shown");
  editor._onNotificationEntryChange({ currentTarget: { dataset: { notifyEntry: "restore", notifyField: "title" }, type: "text", value: "Powrót energii" } });
  ok(editor.lastEvent && editor.lastEvent.detail.config.notifications.restore.title === "Powrót energii", "corrected title commits config");
  ok(!editor.shadowRoot.innerHTML.includes('id="po-notify-restore-title-error"'), "required error clears after fix");

  // When disabled, empty title/message is allowed.
  editor.lastEvent = null;
  editor._onNotificationEntryChange({ currentTarget: { dataset: { notifyEntry: "outage", notifyField: "title" }, type: "text", value: "" } });
  ok(editor.lastEvent !== null && editor.lastEvent.detail.config.notifications.outage.title === "", "disabled notification may have empty title");
  editor._onNotificationEntryChange({ currentTarget: { dataset: { notifyEntry: "outage", notifyField: "message" }, type: "text", value: "" } });
  ok(editor.lastEvent && editor.lastEvent.detail.config.notifications.outage.message === "", "disabled notification may have empty message");

  // Threshold add twice: stable unique IDs, descending SOC order, defaults.
  editor.lastEvent = null;
  editor._onAddThreshold();
  ok(editor.lastEvent && editor.lastEvent.detail.config.notifications.soc_thresholds.length === 1, "first threshold add emits config");
  const first = editor.lastEvent.detail.config.notifications.soc_thresholds[0];
  ok(typeof first.id === "string" && first.id.length > 0 && first.soc === 80 && first.title === "Niski poziom baterii", "first threshold has generated ID, SOC 80 and localized defaults");
  editor.lastEvent = null;
  editor._onAddThreshold();
  const two = editor.lastEvent.detail.config.notifications.soc_thresholds;
  equal(two.map((item) => item.soc), [80, 70], "second threshold defaults to 70 and list is sorted descending");
  ok(two[0].id !== two[1].id, "threshold IDs remain unique");
  ok(editor.shadowRoot.innerHTML.includes(`data-threshold-card="${two[0].id}"`) && editor.shadowRoot.innerHTML.includes(`data-threshold-card="${two[1].id}"`), "threshold cards rendered with stable IDs");
  const stableId = two[0].id;

  // Unrelated edit keeps existing stable threshold ID.
  editor._onNotificationEntryChange({ currentTarget: { dataset: { notifyEntry: "restore", notifyField: "icon" }, type: "text", value: "mdi:power-plug" } });
  equal(editor.lastEvent.detail.config.notifications.soc_thresholds[0].id, stableId, "editing another notification keeps threshold ID stable");

  // Duplicate and out-of-range SOC validation.
  const secondId = editor.lastEvent.detail.config.notifications.soc_thresholds[1].id;
  editor.lastEvent = null;
  editor._onThresholdChange({ currentTarget: { dataset: { thresholdId: secondId, notifyField: "soc" }, value: "80" } });
  ok(editor.lastEvent === null, "duplicate SOC threshold is not emitted");
  ok(editor.shadowRoot.innerHTML.includes("Progi SOC muszą być unikalne."), "duplicate threshold error shown");
  editor._onThresholdChange({ currentTarget: { dataset: { thresholdId: secondId, notifyField: "soc" }, value: "120" } });
  ok(editor.lastEvent === null && editor.shadowRoot.innerHTML.includes("Wpisz próg od 0 do 100%."), "invalid threshold range error shown");
  editor._onThresholdChange({ currentTarget: { dataset: { thresholdId: secondId, notifyField: "soc" }, value: "75" } });
  ok(editor.lastEvent && editor.lastEvent.detail.config.notifications.soc_thresholds.map((item) => item.soc).join(",") === "80,75", "valid threshold commits and re-sorts");
  ok(editor.lastEvent.detail.config.notifications.soc_thresholds[1].id === secondId, "threshold stable ID retained after SOC edit");

  // Disabling a threshold permits empty title/message; enabling requires them again.
  editor.lastEvent = null;
  editor._onThresholdChange({ currentTarget: { dataset: { thresholdId: secondId, notifyField: "enabled" }, type: "checkbox", checked: false } });
  ok(editor.lastEvent && editor.lastEvent.detail.config.notifications.soc_thresholds.find((item) => item.id === secondId).enabled === false, "threshold can be disabled");
  editor._onThresholdChange({ currentTarget: { dataset: { thresholdId: secondId, notifyField: "message" }, type: "text", value: "" } });
  ok(editor.lastEvent && editor.lastEvent.detail.config.notifications.soc_thresholds.find((item) => item.id === secondId).message === "", "disabled threshold allows empty message");
  editor.lastEvent = null;
  editor._onThresholdChange({ currentTarget: { dataset: { thresholdId: secondId, notifyField: "enabled" }, type: "checkbox", checked: true } });
  ok(editor.lastEvent === null, "enabling threshold with empty message is blocked by validation");
  ok(editor.shadowRoot.innerHTML.includes("To pole jest wymagane."), "required error shown for enabled threshold");
  editor._onThresholdChange({ currentTarget: { dataset: { thresholdId: secondId, notifyField: "message" }, type: "text", value: "Zostało {soc}%" } });
  ok(editor.lastEvent && editor.lastEvent.detail.config.notifications.soc_thresholds.find((item) => item.id === secondId).message === "Zostało {soc}%", "restoring required message commits enabled threshold");

  // Delete threshold removes it and preserves the remaining ID.
  editor.lastEvent = null;
  editor._onDeleteThreshold({ currentTarget: { dataset: { thresholdId: first.id } } });
  ok(editor.lastEvent && editor.lastEvent.detail.config.notifications.soc_thresholds.length === 1, "threshold deletion emits updated config");
  equal(editor.lastEvent.detail.config.notifications.soc_thresholds[0].id, secondId, "remaining threshold stable ID preserved after deletion");
  ok(!editor.shadowRoot.innerHTML.includes(`data-threshold-card="${first.id}"`), "deleted threshold card removed from markup");
  equal(editor.lastEvent.detail.config.notifications.outage.enabled, false, "outage notification settings preserved alongside threshold edits");
  equal(editor.lastEvent.detail.config.notifications.restore.icon, "mdi:power-plug", "other notification edits preserved");
  equal(editor.lastEvent.detail.config.notifications.soc_thresholds[0].message, "Zostało {soc}%", "remaining threshold keeps its edited message");
}

// ---------------------------------------------------------------------------
// Backend settings_get hydration and settings_save mirroring
// ---------------------------------------------------------------------------
(async () => {
  const calls = [];
  const backendNotifications = {
    outage: { enabled: true, title: "Backend awaria", message: "Wiadomość awarii", icon: "mdi:power-plug-off", priority: "critical" },
    restore: { enabled: true, title: "Backend powrót", message: "Wiadomość powrotu", icon: "mdi:power-plug", priority: "normal" },
    soc_thresholds: [{ id: "backend-soc-20", name: "Rezerwa", soc: 20, title: "Niski poziom", message: "Zostało {soc}%", icon: "mdi:battery-alert", priority: "high", enabled: true }],
  };
  const backendRuntime = newRuntimeConfig({ capacity_value: 12 });
  let saveReject = null;
  const callWS = (msg) => {
    calls.push(msg);
    if (msg.type === "power_outages/settings_get") {
      return Promise.resolve({
        entry_id: "entry-1",
        grid_entity: "binary_sensor.synthetic_grid",
        backup_entity: "binary_sensor.synthetic_backup",
        notify_service: "notify.mobile_app_test",
        runtime: backendRuntime,
        notifications: backendNotifications,
        notification_defaults: { soc_threshold: { title: "Niski", message: "{soc}%", icon: "" } },
        legacy_notifications: false,
      });
    }
    if (msg.type === "power_outages/settings_save") {
      if (saveReject) return Promise.reject(saveReject);
      return Promise.resolve({ ok: true });
    }
    if (msg.type === "power_outages/runtime_calculate") return Promise.resolve(okResult());
    return Promise.reject(new Error(`unexpected WS ${msg.type}`));
  };
  const hass = makeHass(callWS);
  const editor = new I.PowerOutagesCardEditor();
  editor.setConfig({ language: "pl", title: "Moja karta" });
  editor.hass = hass;
  await flush();
  const getCalls = calls.filter((msg) => msg.type === "power_outages/settings_get");
  ok(getCalls.length === 1, "editor loads backend settings once");
  equal(editor._editorRuntime.capacity_value, 12, "runtime hydrated from backend when card has no runtime config");
  equal(editor._editorGridEntity, "binary_sensor.synthetic_grid", "grid entity hydrated from backend");
  equal(editor._editorNotifications.soc_thresholds.map((item) => item.id), ["backend-soc-20"], "SOC thresholds hydrated with stable backend IDs");
  ok(editor.shadowRoot.innerHTML.includes("Backend awaria") && editor.shadowRoot.innerHTML.includes("backend-soc-20"), "hydrated notifications render in editor");
  ok(editor.shadowRoot.innerHTML.includes("binary_sensor.synthetic_grid"), "hydrated grid entity appears in source panel");

  // Runtime save mirror; invoke the debounced save immediately for deterministic unit test.
  editor._clearEditorTimers();
  editor._onRuntimeNumberChange({ currentTarget: { dataset: { runtimeField: "capacity_value" }, value: "16" } });
  ok(editor._pendingSaveFlags.runtime === true, "runtime change queues backend settings save");
  editor._clearEditorTimers();
  let seq = editor._settingsSaveSeq;
  editor._saveBackendSettings(seq);
  await flush();
  let saveCalls = calls.filter((msg) => msg.type === "power_outages/settings_save");
  ok(saveCalls.length === 1, "runtime settings save sent");
  equal(saveCalls[0].runtime.capacity_value, 16, "runtime save mirrors updated capacity");
  equal(saveCalls[0].runtime.max_soc, 100, "runtime save includes full simple model");
  ok(!("profile" in saveCalls[0].runtime) && !("efficiency" in saveCalls[0].runtime), "runtime save carries no legacy profile/efficiency fields");
  ok(!("grid_entity" in saveCalls[0]) && !("notifications" in saveCalls[0]), "runtime-only save does not overwrite unrelated backend settings");
  equal(editor._settingsStatus, "saved", "successful save updates subtle status state");

  // Notification save mirror.
  editor.lastEvent = null;
  editor._onThresholdChange({ currentTarget: { dataset: { thresholdId: "backend-soc-20", notifyField: "name" }, value: "Nowa nazwa" } });
  ok(editor._pendingSaveFlags.notifications === true, "notification change queues backend settings save");
  editor._clearEditorTimers();
  seq = editor._settingsSaveSeq;
  editor._saveBackendSettings(seq);
  await flush();
  saveCalls = calls.filter((msg) => msg.type === "power_outages/settings_save");
  equal(saveCalls.length, 2, "notification settings save sent");
  equal(saveCalls[1].notifications.soc_thresholds[0].name, "Nowa nazwa", "notification save mirrors edited threshold");
  equal(saveCalls[1].notifications.soc_thresholds[0].id, "backend-soc-20", "notification save keeps stable threshold ID");
  ok(saveCalls[1].notifications.outage && saveCalls[1].notifications.restore, "notification save contains outage and restore configs");

  // Grid entity save mirror.
  editor._onRuntimeEntityValue("grid_entity", "binary_sensor.other_grid");
  ok(editor._pendingSaveFlags.grid === true, "grid change queues backend settings save");
  editor._clearEditorTimers();
  seq = editor._settingsSaveSeq;
  editor._saveBackendSettings(seq);
  await flush();
  saveCalls = calls.filter((msg) => msg.type === "power_outages/settings_save");
  equal(saveCalls.length, 3, "grid settings save sent");
  equal(saveCalls[2].grid_entity, "binary_sensor.other_grid", "grid change mirrored to backend");
  equal(editor.lastEvent.detail.config.grid_entity, "binary_sensor.other_grid", "grid change emitted to Lovelace config");

  // Unauthorized save is surfaced without throwing or corrupting config.
  saveReject = { code: "unauthorized", message: "admin required" };
  editor._onRuntimeNumberChange({ currentTarget: { dataset: { runtimeField: "capacity_value" }, value: "10" } });
  editor._clearEditorTimers();
  seq = editor._settingsSaveSeq;
  editor._saveBackendSettings(seq);
  await flush();
  equal(editor._settingsStatus, "readonly", "unauthorized save shows read-only status");
  equal(editor._config.runtime.capacity_value, 10, "local card configuration remains valid after backend authorization failure");

  // Backend settings_get failure is non-fatal.
  const failingEditor = new I.PowerOutagesCardEditor();
  failingEditor.setConfig({ language: "pl" });
  failingEditor.hass = makeHass(() => Promise.reject(new Error("not loaded")));
  await flush();
  ok(failingEditor.shadowRoot.innerHTML.includes("po-editor"), "editor stays usable when settings_get fails");
  failingEditor._clearEditorTimers();

  // Disabled legacy config has no runtime request and no tile; editor migrates display defaults without touching backend.
  const legacyDisabled = new I.PowerOutagesCardEditor();
  legacyDisabled.setConfig({ language: "pl", runtime: { mode: "disabled" } });
  legacyDisabled.hass = makeHass();
  ok(legacyDisabled.lastEvent === null && legacyDisabled.shadowRoot.innerHTML.includes("po-runtime-groups") === false, "legacy disabled editor renders defaults without emitting");
  ok(legacyDisabled.shadowRoot.innerHTML.includes('data-runtime-field="capacity_source"'), "editor shows simple model defaults for legacy disabled YAML");
  legacyDisabled._clearEditorTimers();
  editor._clearEditorTimers();

  // -------------------------------------------------------------------------
  // Source/distribution constraints: no automatic recognition, safe tokens
  // -------------------------------------------------------------------------
  ok(!jsSource.includes("RUNTIME_MODES") && !jsSource.includes("RUNTIME_PROFILE_FALLBACK") && !jsSource.includes("RUNTIME_PROPOSAL_ENTITIES"), "old profile proposal constants removed");
  ok(!jsSource.includes('data-runtime-group="advanced"') && !jsSource.includes('data-runtime-field="mode"'), "old advanced/profile editor markers removed");
  ok(!jsSource.toLowerCase().includes("deye") && !jsSource.includes("SE-F16") && !jsSource.includes("efficiency_source") && !jsSource.includes("capacity_calculation"), "frontend has no vendor/profile/efficiency logic");
  ok(!source.toLowerCase().includes("deye") && !source.includes("SE-F16") && !source.includes("editor_runtime_profile"), "built bundle has no device recognition");
  ok(!css.includes(".po-runtime-profile") && !css.includes(".po-runtime-advanced"), "obsolete profile/advanced CSS removed");

  ok(css.includes("--po-form-bg: var(--ha-color-form-background, var(--halcyon-surface-3, var(--input-fill-color, var(--po-surface-tile))));"), "form controls use Halcyon/HA/fallback token chain");
  ok(css.includes("--po-form-radius: var(--ha-border-radius-md, var(--po-radius-control));"), "form controls use Halcyon geometry radius token");
  ok(css.includes("--po-control-shadow: var(--halcyon-control-shadow, none);"), "controls use Halcyon control shadow with fallback");
  ok(css.includes("--po-error-color: var(--halcyon-red, var(--error-color, var(--po-tone-outage)));"), "validation errors use Halcyon/HA error token");
  ok(/\.po-runtime-group\s*\{[^}]*display:\s*block/.test(css) && !/\.po-runtime-group\s*\{[^}]*display:\s*flex/.test(css), "fieldset uses block layout so legend cannot overlap real HA form layout");
  ok(/\.po-runtime-group\s*\{[^}]*min-inline-size:\s*0/.test(css), "fieldset min-inline-size reset for narrow layouts");
  ok(/\.po-fieldset-body\s*\{[^}]*display:\s*flex/.test(css) && /\.po-fieldset-body\.po-fields-grid\s*\{\s*display:\s*grid/.test(css), "fieldset body has separate flex/grid layout");
  ok(/\.po-field--entity ha-entity-picker[\s\S]*?width:\s*100%/.test(css), "entity picker constrained to field width");
  ok(/\.po-runtime-details\s*\{[^}]*grid-template-columns:\s*repeat\(2,\s*minmax\(0,\s*1fr\)\)/.test(css), "runtime parameters use two columns");
  ok(/\.po-runtime-separator\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\)\s+auto\s+minmax\(0,\s*1fr\)/.test(css), "runtime horizontal separator is split by the center button");
  ok(/\.po-runtime-separator-line\s*\{[^}]*background:\s*var\(--po-runtime-divider\)/.test(css) && /\.po-runtime-tile\s*\{[^}]*--po-runtime-divider:\s*var\(--po-line-soft\)/.test(css), "runtime horizontal separator uses the Halcyon border token chain");
  ok(/\.po-layout-editor-row\s*\{[^}]*grid-template-columns:\s*36px\s+minmax\(0,\s*1fr\)\s+auto\s+36px\s+36px/.test(css), "layout editor row keeps handle, name, visibility and move buttons in one row");
  ok(css.includes(".po-field--invalid .po-input") && css.includes(".po-field-error") && css.includes("var(--po-error-color)"), "inline validation styling present");
  ok(css.includes(".po-threshold-card") && css.includes(".po-threshold-list") && css.includes(".po-btn--primary") && css.includes(".po-btn--danger-ghost"), "threshold list and primary/danger controls styled");
  ok(css.includes("@container po-editor (max-width: 560px)") && css.includes("@container po-editor (max-width: 380px)"), "editor has narrow/mobile container queries");
  ok(/prefers-reduced-motion:\s*no-preference[\s\S]*?\.po-btn\s*\{/.test(css) && /prefers-reduced-motion:\s*reduce[\s\S]*?\.po-btn\s*\{[^}]*transition:\s*none/.test(css), "editor control transitions respect reduced motion");
  ok(/\.po-btn:focus-visible\s*\{[^}]*outline:\s*2px solid var\(--po-focus\)/.test(css), "editor buttons have visible keyboard focus");
  ok(/\.po-panel\s*\{[^}]*background:\s*var\(--po-surface-tile\)/.test(css) && /\.po-terminal\s*\{[^}]*background:\s*var\(--po-surface-tile\)/.test(css), "core history panel keeps one unified surface token");

  console.log(`OK Power Outages Card runtime ${pkg.version}: ${assertions} assertions passed`);
})().catch((error) => {
  console.error(error.stack || String(error));
  process.exit(1);
});
