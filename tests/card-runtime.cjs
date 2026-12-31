#!/usr/bin/env node
"use strict";

// Async frontend tests for per-card runtime configuration, backend communication,
// editor behaviour and lifecycle cleanup. All data is synthetic.

const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const root = path.join(__dirname, "..");
const source = fs.readFileSync(
  path.join(root, "custom_components", "power_outages", "frontend", "power-outages-card.js"),
  "utf8",
);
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
  }
  attachShadow() {
    let html = "";
    const nodes = new Map();
    const listeners = this.listeners;
    this._shadow = {
      get innerHTML() { return html; },
      set innerHTML(value) { html = String(value); nodes.clear(); },
      get activeElement() { return null; },
      querySelectorAll(selector) {
        if (selector === "[data-runtime-kind='number']") {
          const fields = [...html.matchAll(/<input[^>]*data-runtime-field="([^"]+)"[^>]*data-runtime-kind="number"[^>]*>/g)];
          return fields.map((match) => {
            const key = `number:${match[1]}`;
            if (!nodes.has(key)) {
              nodes.set(key, { dataset: { runtimeField: match[1] }, tagName: "INPUT", value: "", valid: "", addEventListener() {} });
            }
            return nodes.get(key);
          });
        }
        return [];
      },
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
  };
  vm.createContext(context);
  vm.runInContext(source, context, { filename: "power-outages-card.js" });
  return { I: context.PowerOutagesCardInternals, context };
}

const { I, context } = loadCard();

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
async function flush() { await Promise.resolve(); await Promise.resolve(); }
function visibleMarkup(card) {
  return String(card.shadowRoot.innerHTML || "").replace(/^<style>[\s\S]*?<\/style>/, "");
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
    "sensor.power_outages_battery_runtime": state("16520", { source: "estimate", status: "ok", estimate: true, mode: "estimate", enabled: true }),
    "sensor.synthetic_house_load": state("2000", { unit_of_measurement: "W", device_class: "power", state_class: "measurement", friendly_name: "House load" }),
    "sensor.synthetic_battery_soc": state("80", { unit_of_measurement: "%", device_class: "battery", state_class: "measurement", friendly_name: "Battery SOC" }),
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

function calculatedConfig(overrides = {}) {
  return {
    type: "custom:power-outages-card",
    runtime: Object.assign({
      mode: "calculated",
      load_entity: "sensor.synthetic_house_load",
      soc_entity: "sensor.synthetic_battery_soc",
      capacity_kwh: 16,
      min_soc: 10,
      efficiency: 95,
    }, overrides),
  };
}

function okResult(seconds = 19152, extra = {}) {
  return Object.assign({
    mode: "calculated",
    enabled: true,
    status: "ok",
    value: seconds,
    source: "estimate",
    estimate: true,
    load_power_w: 2000,
    soc_percent: 80,
    available_energy_wh: 10640,
    capacity_kwh: 16,
    min_soc_percent: 10,
    efficiency_percent: 95,
    valid_until: null,
  }, extra);
}

// ---------------------------------------------------------------------------
// Configuration model and YAML round-trip
// ---------------------------------------------------------------------------
{
  ok(I.VERSION === "2.1.0" && I.VERSION === pkg.version, "card version 2.1.0 matches package.json");
  ok(I.normalizeConfig({}).runtime === null, "missing runtime keeps 2.0.x compatibility mode");
  ok(I.normalizeConfig({ runtime: null }).runtime === null, "null runtime is legacy compatibility");
  throws(() => I.normalizeConfig({ runtime: "calculated" }), /runtime configuration must be an object/, "runtime must be an object");
  throws(() => I.normalizeConfig({ runtime: { mode: "surprise" } }), /Unsupported Power Outages runtime mode/, "invalid runtime mode rejected");
  throws(() => I.normalizeConfig({ runtime: {} }), /Unsupported Power Outages runtime mode/, "missing runtime mode rejected");

  const calculated = I.normalizeConfig(calculatedConfig());
  equal(calculated.runtime.mode, "calculated", "calculated mode normalized");
  equal(calculated.runtime.load_entity, "sensor.synthetic_house_load", "load entity kept");
  equal(calculated.runtime.capacity_kwh, 16, "capacity kept as number");
  const numericStrings = I.normalizeConfig({
    runtime: { mode: "calculated", capacity_kwh: "16", min_soc: "10", efficiency: "95" },
  });
  equal([numericStrings.runtime.capacity_kwh, numericStrings.runtime.min_soc, numericStrings.runtime.efficiency], [16, 10, 95], "numeric YAML strings normalized");
  const sensor = I.normalizeConfig({
    runtime: { mode: "sensor", runtime_entity: " sensor.custom_runtime ", load_entity: "sensor.hidden_load", capacity_kwh: 16 },
  });
  equal(sensor.runtime.runtime_entity, "sensor.custom_runtime", "sensor entity trimmed");
  equal(sensor.runtime.load_entity, "sensor.hidden_load", "inactive runtime fields are preserved but ignored");
  const disabled = I.normalizeConfig({ runtime: { mode: "disabled" } });
  equal(disabled.runtime, { mode: "disabled" }, "disabled YAML round-trips");
  equal(I.exportCardConfig(calculated).runtime, calculated.runtime, "export keeps runtime for YAML");
  equal(I.normalizeConfig(I.exportCardConfig(sensor)).runtime, sensor.runtime, "export -> normalize YAML round-trip");

  const dEyeStates = {
    "sensor.deye_falownik_load_power": state("1504", { unit_of_measurement: "W", device_class: "power" }),
    "sensor.deye_falownik_battery": state("80", { unit_of_measurement: "%", device_class: "battery" }),
  };
  const stub = I.runtimeStubConfig({ states: dEyeStates });
  equal(stub.mode, "calculated", "stub proposes calculation when Deye entities exist");
  equal([stub.load_entity, stub.soc_entity], ["sensor.deye_falownik_load_power", "sensor.deye_falownik_battery"], "stub proposes unambiguous Deye entities");
  equal([stub.capacity_kwh, stub.min_soc, stub.efficiency], [16, 10, 95], "stub proposes numeric defaults");
  equal(I.runtimeStubConfig({ states: {} }), { mode: "disabled" }, "stub disabled when suggestions do not exist");
  equal(I.getStubRuntime ? I.getStubRuntime() : I.runtimeStubConfig({ states: { "sensor.deye_falownik_load_power": dEyeStates["sensor.deye_falownik_load_power"] } }), { mode: "disabled" }, "partial Deye presence is not auto-configured");

  // Proposal identifiers are never used by runtime requests or evaluation.
  equal(
    I.runtimeRequestPayload({ mode: "calculated", capacity_kwh: 16, min_soc: 10, efficiency: 95 }),
    { type: "power_outages/runtime_calculate", mode: "calculated", capacity_kwh: 16, min_soc: 10, efficiency: 95 },
    "calculated payload does not inject proposal entities",
  );
  equal(
    I.runtimeRequestPayload({ mode: "calculated", load_entity: "sensor.a", soc_entity: "sensor.b", capacity_kwh: 10, min_soc: 0, efficiency: 100, runtime_entity: "sensor.ignored" }),
    { type: "power_outages/runtime_calculate", mode: "calculated", load_entity: "sensor.a", soc_entity: "sensor.b", capacity_kwh: 10, min_soc: 0, efficiency: 100 },
    "calculated payload strips inactive fields",
  );
  equal(
    I.runtimeRequestPayload({ mode: "sensor", runtime_entity: "sensor.house_runtime", load_entity: "sensor.ignored", capacity_kwh: 16 }),
    { type: "power_outages/runtime_calculate", mode: "sensor", runtime_entity: "sensor.house_runtime" },
    "sensor payload sends only runtime entity",
  );
  equal([...I.runtimeWatchEntities({ mode: "disabled" }), ...I.runtimeWatchEntities({ mode: "calculated" })], [], "disabled/unconfigured calculated watches no entities");
  equal(I.runtimeWatchEntities({ mode: "calculated", load_entity: "sensor.a", soc_entity: "sensor.b" }), ["sensor.a", "sensor.b"], "calculated watches load and SOC");
  equal(I.runtimeWatchEntities({ mode: "sensor", runtime_entity: "sensor.r" }), ["sensor.r"], "sensor mode watches runtime entity");
}

// ---------------------------------------------------------------------------
// Backend result -> card states (no client-side calculation)
// ---------------------------------------------------------------------------
{
  const base = I.normalizeConfig({});
  const model = I.readMonitorState(makeHass(() => Promise.resolve({})), base);
  const view = I.buildViewModel(model, I.normalizeConfig(calculatedConfig()), "pl", "Europe/Warsaw", new Date(), I.runtimeDataFromBackend(okResult(19152), "calculated"));
  equal(view.runtime.text, "05:19:12", "backend seconds formatted as HH:MM:SS");
  equal(view.runtime.tag, "Szacunek", "calculated backend result tagged estimate");
  equal(view.runtime.estimate, true, "calculated result marked estimate");
  equal(view.runtime.state, "ok", "ok runtime state");
  const html = I.renderMarkup(view, I.normalizeConfig(calculatedConfig()));
  ok(html.includes('data-role="battery-runtime"') && html.includes('data-mode="calculated"') && html.includes('data-estimate="true"'), "calculated runtime tile attributes");

  const sensorRes = I.runtimeDataFromBackend({ mode: "sensor", status: "ok", value: 2880, source: "runtime_entity", estimate: false }, "sensor");
  const sensorView = I.buildViewModel(model, I.normalizeConfig({ runtime: { mode: "sensor", runtime_entity: "sensor.synthetic_house_runtime" } }), "pl", "Europe/Warsaw", new Date(), sensorRes);
  equal(sensorView.runtime.text, "00:48:00", "sensor mode displays backend-normalized entity value");
  equal(sensorView.runtime.tag, "", "sensor mode has no estimate tag");
  equal(sensorView.runtime.estimate, false, "sensor mode not marked estimate");

  const statusCases = [
    ["no_load", "Brak obciążenia"],
    ["not_configured", "Nie skonfigurowano"],
    ["unavailable", "Brak danych"],
    ["invalid_unit", "Brak danych"],
    ["invalid_value", "Brak danych"],
    ["invalid_capacity", "Brak danych"],
    ["invalid_min_soc", "Brak danych"],
    ["invalid_efficiency", "Brak danych"],
    ["soc_below_min", "Brak danych"],
    ["communication_error", "Brak danych"],
    ["stale", "Brak danych"],
  ];
  for (const [status, message] of statusCases) {
    const data = I.runtimeDataFromBackend({ mode: "calculated", status, value: status === "ok" ? 10 : null, source: "estimate", estimate: true }, "calculated");
    const statusView = I.buildViewModel(model, I.normalizeConfig(calculatedConfig()), "pl", "Europe/Warsaw", new Date(), data);
    equal(statusView.runtime.available, false, `${status}: no value`);
    equal(statusView.runtime.text, "—", `${status}: placeholder dash`);
    equal(statusView.runtime.message, message, `${status}: localized message`);
    equal(statusView.runtime.state, status, `${status}: state attribute`);
  }

  const disabledView = I.buildViewModel(model, I.normalizeConfig({ runtime: { mode: "disabled" } }), "pl", "Europe/Warsaw", new Date(), I.runtimeDisabledData());
  equal(disabledView.runtime.visible, false, "disabled runtime hidden in view model");
  const disabledHtml = I.renderMarkup(disabledView, I.normalizeConfig({ runtime: { mode: "disabled" } }));
  ok(!disabledHtml.includes("po-runtime-tile") && !disabledHtml.includes("Czas podtrzymania") && !disabledHtml.includes("Nie skonfigurowano"), "disabled runtime renders nothing, not even no-data text");
  ok(!disabledHtml.includes('data-role="battery-runtime"'), "disabled runtime has no tile markup");

  const loadingView = I.buildViewModel(model, I.normalizeConfig(calculatedConfig()), "pl", "Europe/Warsaw", new Date(), I.runtimeLoadingData("calculated"));
  equal(loadingView.runtime.state, "loading", "pending request shows loading state");
  equal(loadingView.runtime.message, "Brak danych", "pending request shows placeholder without fake value");
}

// ---------------------------------------------------------------------------
// Async card controller: per-instance calls, debounce, races, errors, cleanup
// ---------------------------------------------------------------------------
(async () => {
  // Calculated mode calls backend once and renders returned result.
  {
    const calls = [];
    const hass = makeHass((payload) => {
      calls.push(payload);
      return Promise.resolve(okResult(19152));
    });
    const card = new I.PowerOutagesCard();
    card.setConfig(calculatedConfig());
    card.hass = hass;
    card.connectedCallback();
    await sleep(20);
    equal(calls.length, 0, "no backend call before debounce");
    await sleep(110);
    equal(calls.length, 1, "one backend calculation call after debounce");
    equal(calls[0], {
      type: "power_outages/runtime_calculate",
      mode: "calculated",
      load_entity: "sensor.synthetic_house_load",
      soc_entity: "sensor.synthetic_battery_soc",
      capacity_kwh: 16,
      min_soc: 10,
      efficiency: 95,
    }, "calculated request carries this card's parameters");
    await flush();
    ok(visibleMarkup(card).includes("05:19:12"), "calculated result rendered");
    ok(visibleMarkup(card).includes("Szacunek"), "estimate tag rendered");
    ok(visibleMarkup(card).includes('data-mode="calculated"'), "calculated mode attribute rendered");

    // Unrelated hass updates with unchanged watched states do not call backend again.
    card.hass = Object.assign({}, hass, { states: Object.assign({}, hass.states) });
    await sleep(110);
    equal(calls.length, 1, "unchanged input states do not trigger extra backend calls");

    // Watched input change refreshes result.
    const changedStates = Object.assign({}, hass.states);
    changedStates["sensor.synthetic_house_load"] = state("1000", { unit_of_measurement: "W", device_class: "power" });
    card.hass = Object.assign({}, hass, { states: changedStates, callWS: (payload) => { calls.push(payload); return Promise.resolve(okResult(38304)); } });
    await sleep(110);
    equal(calls.length, 2, "input state change triggers a new calculation");
    await flush();
    ok(visibleMarkup(card).includes("10:38:24"), "new backend result replaces old value");
    card.disconnectedCallback();
    await sleep(20);
    equal(card._runtimeDebounceTimer, null, "disconnect clears debounce timer");
    equal(card._runtimeExpiryTimer, null, "disconnect clears expiry timer");
  }

  // Rapid hass updates are debounced and out-of-order responses are ignored.
  {
    const calls = [];
    let resolveFirst;
    let resolveSecond;
    const hass = makeHass((payload) => {
      calls.push(payload);
      return new Promise((resolve) => {
        if (calls.length === 1) resolveFirst = resolve;
        else resolveSecond = resolve;
      });
    });
    const card = new I.PowerOutagesCard();
    card.setConfig(calculatedConfig());
    card.hass = hass;
    card.connectedCallback();
    for (let index = 0; index < 5; index += 1) {
      const states = Object.assign({}, hass.states);
      states["sensor.synthetic_house_load"] = state(String(2000 - index), { unit_of_measurement: "W", device_class: "power" });
      card.hass = Object.assign({}, hass, { states });
    }
    await sleep(110);
    equal(calls.length, 1, "burst of input changes debounced to one call");
    const statesAfter = Object.assign({}, hass.states);
    statesAfter["sensor.synthetic_house_load"] = state("1500", { unit_of_measurement: "W", device_class: "power" });
    card.hass = Object.assign({}, hass, { states: statesAfter });
    await sleep(110);
    equal(calls.length, 2, "second request issued for newer state");
    resolveSecond(okResult(26880));
    await flush();
    ok(visibleMarkup(card).includes("07:28:00"), "second response rendered");
    resolveFirst(okResult(19000));
    await flush();
    ok(visibleMarkup(card).includes("07:28:00") && !visibleMarkup(card).includes("05:16:40"), "late first response ignored (no race)");
    card.disconnectedCallback();
  }

  // Communication errors (reject / throw / missing API) never leak exceptions or fake data.
  for (const kind of ["reject", "throw", "missing"]) {
    const hass = makeHass(kind === "reject"
      ? () => Promise.reject(new Error("websocket unavailable"))
      : kind === "throw" ? () => { throw new Error("connection lost"); } : undefined);
    const card = new I.PowerOutagesCard();
    card.setConfig(calculatedConfig());
    card.hass = hass;
    card.connectedCallback();
    await sleep(110);
    await flush();
    const html = visibleMarkup(card);
    ok(html.includes("Brak danych"), `${kind}: communication failure shows no-data`);
    ok(!html.includes("websocket unavailable") && !html.includes("connection lost") && !html.includes("Error"), `${kind}: raw backend error text hidden`);
    ok(!html.includes("05:19:12") && !html.includes("<span class=\"po-clock"), `${kind}: no invented time`);
    card.disconnectedCallback();
  }

  // Disabled mode makes no calls and renders no runtime tile or label.
  {
    const calls = [];
    const hass = makeHass((payload) => { calls.push(payload); return Promise.resolve(okResult()); });
    const card = new I.PowerOutagesCard();
    card.setConfig({ runtime: { mode: "disabled" } });
    card.hass = hass;
    card.connectedCallback();
    await sleep(130);
    const states = Object.assign({}, hass.states);
    states["sensor.synthetic_house_load"] = state("900", { unit_of_measurement: "W" });
    card.hass = Object.assign({}, hass, { states });
    await sleep(130);
    equal(calls.length, 0, "disabled mode makes zero backend runtime calls");
    const html = visibleMarkup(card);
    ok(!html.includes("po-runtime-tile") && !html.includes("Czas podtrzymania") && !html.includes('data-role="battery-runtime"') && card._viewModel.runtime.visible === false, "disabled mode hides tile, label and runtime placeholder");
    card.disconnectedCallback();
  }

  // Legacy cards without runtime still read the integration sensor directly.
  {
    const calls = [];
    const hass = makeHass((payload) => { calls.push(payload); return Promise.resolve(okResult()); });
    const card = new I.PowerOutagesCard();
    card.setConfig({});
    card.hass = hass;
    card.connectedCallback();
    await sleep(130);
    equal(calls.length, 0, "legacy card without runtime section makes no WS calls");
    ok(visibleMarkup(card).includes("04:35:20") && visibleMarkup(card).includes("Szacunek"), "legacy card keeps displaying integration runtime sensor");
    card.disconnectedCallback();

    const legacyDisabledStates = Object.assign({}, hass.states);
    legacyDisabledStates["sensor.power_outages_battery_runtime"] = state("unknown", { status: "disabled", mode: "disabled", enabled: false });
    const legacyDisabled = new I.PowerOutagesCard();
    legacyDisabled.setConfig({});
    legacyDisabled.hass = makeHass(undefined, legacyDisabledStates);
    legacyDisabled.connectedCallback();
    await sleep(30);
    ok(!visibleMarkup(legacyDisabled).includes("po-runtime-tile"), "legacy disabled runtime sensor still hides tile");
    legacyDisabled.disconnectedCallback();
  }

  // Sensor mode only requests the selected runtime entity.
  {
    const calls = [];
    const hass = makeHass((payload) => {
      calls.push(payload);
      return Promise.resolve({ mode: "sensor", status: "ok", value: 2880, source: "runtime_entity", estimate: false, valid_until: null });
    });
    const card = new I.PowerOutagesCard();
    card.setConfig({ runtime: { mode: "sensor", runtime_entity: "sensor.synthetic_house_runtime" } });
    card.hass = hass;
    card.connectedCallback();
    await sleep(110);
    equal(calls, [{ type: "power_outages/runtime_calculate", mode: "sensor", runtime_entity: "sensor.synthetic_house_runtime" }], "sensor mode sends only chosen entity");
    await flush();
    ok(visibleMarkup(card).includes("00:48:00") && !visibleMarkup(card).includes("Szacunek"), "sensor mode displays value without estimate tag");
    card.disconnectedCallback();
  }

  // Two card instances keep independent configs, calls and results.
  {
    const calls = [];
    const hassA = makeHass((payload) => {
      calls.push(["A", payload]);
      return Promise.resolve(okResult(19152));
    }, {
      "sensor.house_a_load": state("2000", { unit_of_measurement: "W", device_class: "power" }),
      "sensor.house_a_soc": state("80", { unit_of_measurement: "%", device_class: "battery" }),
    });
    const hassB = makeHass((payload) => {
      calls.push(["B", payload]);
      return Promise.resolve(okResult(25920, { available_energy_wh: 3600, capacity_kwh: 10, min_soc_percent: 20, efficiency_percent: 90 }));
    }, {
      "sensor.house_b_load": state("500", { unit_of_measurement: "W", device_class: "power" }),
      "sensor.house_b_soc": state("60", { unit_of_measurement: "%", device_class: "battery" }),
    });
    const cardA = new I.PowerOutagesCard();
    const cardB = new I.PowerOutagesCard();
    cardA.setConfig(calculatedConfig({ load_entity: "sensor.house_a_load", soc_entity: "sensor.house_a_soc", capacity_kwh: 16, min_soc: 10, efficiency: 95 }));
    cardB.setConfig(calculatedConfig({ load_entity: "sensor.house_b_load", soc_entity: "sensor.house_b_soc", capacity_kwh: 10, min_soc: 20, efficiency: 90 }));
    cardA.hass = hassA;
    cardB.hass = hassB;
    cardA.connectedCallback();
    cardB.connectedCallback();
    await sleep(110);
    await flush();
    equal(calls.length, 2, "each card performs its own call");
    equal(calls.find(([name]) => name === "A")[1].load_entity, "sensor.house_a_load", "card A sends own load");
    equal(calls.find(([name]) => name === "B")[1].load_entity, "sensor.house_b_load", "card B sends own load");
    ok(visibleMarkup(cardA).includes("05:19:12") && !visibleMarkup(cardA).includes("07:12:00"), "card A shows own result");
    ok(visibleMarkup(cardB).includes("07:12:00") && !visibleMarkup(cardB).includes("05:19:12"), "card B shows own result");
    // Changing card A config does not alter card B.
    cardA.setConfig({ runtime: { mode: "disabled" } });
    await sleep(110);
    ok(!visibleMarkup(cardA).includes("po-runtime-tile"), "card A disabled hides own tile");
    ok(visibleMarkup(cardB).includes("07:12:00"), "card B unchanged after changing card A");
    equal(calls.length, 2, "disabling card A makes no new backend call");
    cardA.disconnectedCallback();
    cardB.disconnectedCallback();
  }

  // Expiry timer triggers a fresh backend check and stale result hides old value.
  {
    let calls = 0;
    const hass = makeHass(() => {
      calls += 1;
      if (calls === 1) return Promise.resolve(okResult(19152, { valid_until: Date.now() / 1000 - 1 }));
      return Promise.resolve({ mode: "calculated", status: "stale", value: null, source: "estimate", estimate: true, valid_until: null });
    });
    const card = new I.PowerOutagesCard();
    card.setConfig(calculatedConfig());
    card.hass = hass;
    card.connectedCallback();
    await sleep(110);
    await flush();
    ok(visibleMarkup(card).includes("05:19:12"), "fresh value initially shown");
    await sleep(1100);
    await flush();
    equal(calls, 2, "expiry timer refreshes backend after valid_until");
    ok(visibleMarkup(card).includes("Brak danych") && !visibleMarkup(card).includes("05:19:12"), "stale result replaces old value");
    card.disconnectedCallback();
  }

  // Disconnect cancels pending work and reconnect starts one fresh request.
  {
    const calls = [];
    let resolveInFlight;
    const hass = makeHass((payload) => {
      calls.push(payload);
      return new Promise((resolve) => { resolveInFlight = resolve; });
    });
    const card = new I.PowerOutagesCard();
    card.setConfig(calculatedConfig());
    card.hass = hass;
    card.connectedCallback();
    await sleep(110);
    equal(calls.length, 1, "initial request started");
    card.disconnectedCallback();
    resolveInFlight(okResult(19152));
    await flush();
    ok(!visibleMarkup(card).includes("05:19:12"), "response after disconnect ignored");
    card.connectedCallback();
    await sleep(110);
    equal(calls.length, 2, "reconnect issues one fresh request, no duplicate listeners");
    card.disconnectedCallback();
  }

  // -------------------------------------------------------------------------
  // Editor: three modes, all calculated fields together, persistence/validation
  // -------------------------------------------------------------------------
  {
    const editor = new I.PowerOutagesCardEditor();
    const hass = makeHass(undefined, {
      "sensor.deye_falownik_load_power": state("1504", { unit_of_measurement: "W", device_class: "power", friendly_name: "Deye Load Power" }),
      "sensor.deye_falownik_battery": state("80", { unit_of_measurement: "%", device_class: "battery", friendly_name: "Deye Battery" }),
    });
    editor.setConfig({
      title: "Moja karta",
      language: "pl",
      history_limit: 7,
      entities: { history: "sensor.custom_history" },
    });
    editor.hass = hass;
    let html = editor.shadowRoot.innerHTML;
    ok(html.includes('data-section="runtime"') && html.includes("Czas podtrzymania"), "editor has the Backup runtime section");
    ok(html.includes('data-runtime-field="mode"') && html.includes("Istniejący sensor") && html.includes("Automatyczne obliczanie") && html.includes("Wyłączone"), "editor exposes all three runtime modes");
    equal(editor._effectiveRuntime().mode, "sensor", "legacy card editor starts in compatible sensor mode");
    ok(html.includes('data-runtime-field="runtime_entity"'), "sensor mode shows only runtime entity field");
    ok(!html.includes('data-runtime-field="load_entity"') && !html.includes('data-runtime-field="capacity_kwh"'), "sensor mode hides calculated fields");
    ok(html.includes("Sensor czasu podtrzymania") && html.includes("Wartość jest wyświetlana"), "sensor field has localized label and explanation");
    ok(html.includes("<select") && html.includes("Deye Load Power") && html.includes("sensor.deye_falownik_load_power"), "fallback selector lists available entities without manual id entry");

    // Selecting calculated shows all five fields on the same screen immediately.
    editor._onRuntimeModeChange({ currentTarget: { value: "calculated" } });
    html = editor.shadowRoot.innerHTML;
    ok(editor.lastEvent && editor.lastEvent.type === "config-changed", "mode change emits config-changed");
    const calculated = editor.lastEvent.detail.config.runtime;
    equal(calculated.mode, "calculated", "mode change saved calculated");
    equal([calculated.load_entity, calculated.soc_entity], ["sensor.deye_falownik_load_power", "sensor.deye_falownik_battery"], "calculated mode prefills Deye suggestions when present");
    equal([calculated.capacity_kwh, calculated.min_soc, calculated.efficiency], [16, 10, 95], "calculated mode prefills suggested numeric values");
    for (const field of ["load_entity", "soc_entity", "capacity_kwh", "min_soc", "efficiency"]) {
      ok(html.includes(`data-runtime-field="${field}"`), `calculated editor shows ${field} on the same screen`);
    }
    ok(html.includes('min="0.01"') && html.includes('max="1000"') && html.includes('step="0.1"'), "numeric ranges are declared");
    ok(html.includes("Pojemność użytkowa magazynu (kWh)") && html.includes("Minimalny SOC / rezerwa (%)") && html.includes("Sprawność przetwarzania (%)"), "numeric fields show readable units");
    ok(!html.includes('type="submit"') && !html.includes("Dalej") && !html.includes("Zatwierdź"), "no extra confirmation step after choosing a mode");
    ok(editor.lastEvent.detail.config.title === "Moja karta" && editor.lastEvent.detail.config.history_limit === 7 && editor.lastEvent.detail.config.entities.history === "sensor.custom_history", "runtime change preserves other card settings");

    // User can change every proposal.
    editor._onRuntimeEntityValue("load_entity", "sensor.synthetic_house_load");
    equal(editor.getConfig().runtime.load_entity, "sensor.synthetic_house_load", "load entity can be changed");
    editor._onRuntimeEntityValue("soc_entity", "sensor.synthetic_battery_soc");
    equal(editor.getConfig().runtime.soc_entity, "sensor.synthetic_battery_soc", "SOC entity can be changed");
    const numberTarget = (field, value) => ({
      dataset: { runtimeField: field },
      value,
      validity: "",
      setCustomValidity(message) { this.validity = message; },
      reportValidity() { return !this.validity; },
    });
    for (const [field, value] of [["capacity_kwh", "10"], ["min_soc", "20"], ["efficiency", "90"]]) {
      const target = numberTarget(field, value);
      editor._onRuntimeNumberChange({ currentTarget: target });
      equal(target.validity, "", `${field} valid value accepted`);
    }
    equal(editor.getConfig().runtime, {
      mode: "calculated",
      runtime_entity: "sensor.power_outages_battery_runtime",
      load_entity: "sensor.synthetic_house_load",
      soc_entity: "sensor.synthetic_battery_soc",
      capacity_kwh: 10,
      min_soc: 20,
      efficiency: 90,
    }, "all edited values persisted");

    // Invalid numeric values are rejected in the editor and never emitted.
    const beforeInvalid = JSON.stringify(editor.getConfig());
    for (const [field, value] of [["capacity_kwh", "0"], ["capacity_kwh", "-5"], ["capacity_kwh", "1001"], ["min_soc", "-1"], ["min_soc", "101"], ["efficiency", "0"], ["efficiency", "101"], ["capacity_kwh", "abc"]]) {
      const target = numberTarget(field, value);
      editor.lastEvent = null;
      editor._onRuntimeNumberChange({ currentTarget: target });
      ok(target.validity.length > 0, `invalid ${field}=${value} reports validation message`);
      equal(editor.lastEvent, null, `invalid ${field}=${value} does not emit config-changed`);
    }
    equal(JSON.stringify(editor.getConfig()), beforeInvalid, "invalid edits do not alter saved config");

    // Switching modes hides fields but keeps their values for when the user returns.
    editor._onRuntimeModeChange({ currentTarget: { value: "sensor" } });
    html = editor.shadowRoot.innerHTML;
    ok(html.includes('data-runtime-field="runtime_entity"') && !html.includes('data-runtime-field="load_entity"') && !html.includes('data-runtime-field="capacity_kwh"'), "sensor mode hides calculated fields");
    equal(editor.getConfig().runtime.load_entity, "sensor.synthetic_house_load", "hidden calculated values preserved in sensor mode");
    editor._onRuntimeModeChange({ currentTarget: { value: "disabled" } });
    html = editor.shadowRoot.innerHTML;
    ok(html.includes("Kafelek czasu podtrzymania jest ukryty") && !html.includes('data-runtime-field="load_entity"') && !html.includes('data-runtime-field="runtime_entity"'), "disabled mode hides all runtime fields and explains behaviour");
    equal([editor.getConfig().runtime.load_entity, editor.getConfig().runtime.capacity_kwh], ["sensor.synthetic_house_load", 10], "hidden values preserved in disabled mode");
    editor._onRuntimeModeChange({ currentTarget: { value: "calculated" } });
    equal([editor.getConfig().runtime.load_entity, editor.getConfig().runtime.capacity_kwh, editor.getConfig().runtime.min_soc, editor.getConfig().runtime.efficiency], ["sensor.synthetic_house_load", 10, 20, 90], "returning to calculated keeps user's values");

    // Re-open editor with saved config: all values restored.
    const reopened = new I.PowerOutagesCardEditor();
    reopened.setConfig(I.exportCardConfig(editor.getConfig()));
    reopened.hass = hass;
    reopened._onRuntimeModeChange({ currentTarget: { value: "sensor" } });
    reopened._onRuntimeModeChange({ currentTarget: { value: "calculated" } });
    equal(reopened.getConfig().runtime, editor.getConfig().runtime, "reopening editor keeps saved values and does not overwrite with proposals");
    ok(reopened.shadowRoot.innerHTML.includes('value="10"') && reopened.shadowRoot.innerHTML.includes('value="20"') && reopened.shadowRoot.innerHTML.includes('value="90"'), "reopened editor renders saved numeric values");

    // Generic field changes preserve configured runtime.
    reopened._onChange({ currentTarget: { dataset: { key: "title" }, type: "text", value: "Nowa nazwa" } });
    equal(reopened.getConfig().runtime.load_entity, "sensor.synthetic_house_load", "editing title keeps runtime config");
    equal(reopened.getConfig().title, "Nowa nazwa", "editing title works");
  }

  // Editor without Deye states leaves entity proposals empty but offers numeric defaults when chosen.
  {
    const editor = new I.PowerOutagesCardEditor();
    editor.setConfig({ runtime: { mode: "disabled" } });
    editor.hass = makeHass(undefined, {
      "sensor.my_load": state("100", { unit_of_measurement: "W", friendly_name: "My load" }),
    });
    editor._onRuntimeModeChange({ currentTarget: { value: "calculated" } });
    const runtime = editor.getConfig().runtime;
    ok(!runtime.load_entity && !runtime.soc_entity, "no entity proposals when preferred Deye entities do not exist");
    equal([runtime.capacity_kwh, runtime.min_soc, runtime.efficiency], [16, 10, 95], "numeric initial proposals still available");
    ok(editor.shadowRoot.innerHTML.includes("sensor.my_load"), "fallback selector offers other available entities");
  }

  // HA entity-picker path: real HA native element receives hass/value/domains/label.
  {
    const haContextCard = loadCard({ haPicker: true });
    const editor = new haContextCard.I.PowerOutagesCardEditor();
    editor.setConfig(calculatedConfig());
    editor.hass = makeHass(undefined);
    const html = editor.shadowRoot.innerHTML;
    ok(html.includes("<ha-entity-picker") && html.includes('data-runtime-field="load_entity"') && html.includes('data-runtime-field="soc_entity"'), "HA builds use native ha-entity-picker controls");
    ok(!html.includes('<select id="po-runtime-load_entity"'), "HA build does not render native fallback select");
    ok(html.includes("Pojemność użytkownika") || html.includes("Pojemność użytkowa magazynu (kWh)"), "numeric fields remain available alongside entity pickers");
  }

  console.log(`OK Power Outages Card 2.1.0 runtime/editor: ${assertions} assertions passed`);
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
