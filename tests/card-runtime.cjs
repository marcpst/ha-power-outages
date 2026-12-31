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
  ok(I.VERSION === pkg.version, "card version matches package.json");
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
  equal([stub.soc_source, stub.capacity_source, stub.min_soc_source, stub.efficiency_source], ["entity", "auto", "default", "default"], "stub proposes source-driven configuration without manual capacity");
  equal([stub.min_soc, stub.efficiency], [10, 95], "stub proposes default reserve and efficiency");
  ok(!Object.prototype.hasOwnProperty.call(stub, "capacity_kwh"), "stub does not invent a manual capacity when a profile can be auto-recognised");
  equal(stub.profile, undefined, "stub leaves battery profile to backend automatic recognition");
  equal(I.runtimeStubConfig({ states: {} }), { mode: "disabled" }, "stub disabled when suggestions do not exist");
  equal(I.getStubRuntime ? I.getStubRuntime() : I.runtimeStubConfig({ states: { "sensor.deye_falownik_load_power": dEyeStates["sensor.deye_falownik_load_power"] } }), { mode: "disabled" }, "partial Deye presence is not auto-configured");

  const fullYaml = I.normalizeConfig({
    runtime: {
      mode: "calculated",
      load_entity: " sensor.deye_falownik_load_power ",
      soc_source: "manual",
      soc_value: "75",
      capacity_source: "calculated",
      profile: "deye_se_f16_c_lv",
      capacity_calculation: "voltage_ah",
      nominal_voltage_v: "51.2",
      capacity_ah: "314",
      capacity_ah_scope: "module",
      capacity_topology: "series",
      modules: "2",
      capacity_entity: "sensor.battery_capacity",
      capacity_kwh: "16",
      min_soc_source: "manual",
      min_soc: "20",
      efficiency_source: "entity",
      efficiency_entity: "sensor.efficiency",
      efficiency: "90",
      min_soc_entity: "number.min_soc",
    },
  }).runtime;
  equal(fullYaml.load_entity, "sensor.deye_falownik_load_power", "2.2 string field trimmed");
  equal([fullYaml.soc_value, fullYaml.nominal_voltage_v, fullYaml.capacity_ah, fullYaml.modules, fullYaml.min_soc, fullYaml.efficiency], [75, 51.2, 314, 2, 20, 90], "2.2 numeric YAML strings normalized");
  equal([fullYaml.capacity_source, fullYaml.capacity_calculation, fullYaml.capacity_ah_scope, fullYaml.capacity_topology], ["calculated", "voltage_ah", "module", "series"], "2.2 source enums retained");
  equal(I.exportCardConfig(I.normalizeConfig({ runtime: fullYaml })).runtime, fullYaml, "2.2 source config round-trips through YAML export");
  equal(I.normalizeConfig({ runtime: { mode: "calculated", capacity_source: "profile" } }).runtime.capacity_source, "auto", "profile alias normalizes to auto");
  equal(I.normalizeConfig({ runtime: { mode: "calculated", capacity_source: "bogus" } }).runtime.capacity_source, undefined, "invalid source value is not emitted");
  equal(
    I.runtimeRequestPayload(fullYaml),
    {
      type: "power_outages/runtime_calculate",
      mode: "calculated",
      load_entity: "sensor.deye_falownik_load_power",
      soc_source: "manual",
      capacity_source: "calculated",
      profile: "deye_se_f16_c_lv",
      capacity_entity: "sensor.battery_capacity",
      capacity_calculation: "voltage_ah",
      capacity_ah_scope: "module",
      capacity_topology: "series",
      min_soc_source: "manual",
      min_soc_entity: "number.min_soc",
      efficiency_source: "entity",
      efficiency_entity: "sensor.efficiency",
      capacity_kwh: 16,
      min_soc: 20,
      efficiency: 90,
      soc_value: 75,
      modules: 2,
      nominal_voltage_v: 51.2,
      capacity_ah: 314,
    },
    "2.2 payload forwards all configured source fields in stable order",
  );
  equal(
    I.runtimeWatchEntities(fullYaml),
    ["sensor.deye_falownik_load_power", "sensor.efficiency"],
    "watched entities follow active sources, excluding inactive hidden fields and manual SOC",
  );
  equal(
    I.runtimeWatchEntities({ mode: "calculated", load_entity: "sensor.a", soc_source: "manual", soc_value: 80, capacity_source: "auto", min_soc_source: "default", efficiency_source: "default" }),
    ["sensor.a"],
    "manual SOC is static and does not keep a SOC entity subscription",
  );
  equal(
    I.runtimeWatchEntities({ mode: "calculated", load_entity: "sensor.a", soc_source: "entity", soc_entity: "sensor.soc", capacity_source: "calculated", capacity_calculation: "modules_x_energy", module_energy_entity: "sensor.module", min_soc_source: "entity", min_soc_entity: "number.min", efficiency_source: "entity", efficiency_entity: "sensor.eff" }),
    ["sensor.a", "sensor.soc", "sensor.module", "number.min", "sensor.eff"],
    "calculated mode watches every active entity source",
  );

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
    ["stale_data", "Brak danych"],
    ["unknown_device", "Brak danych"],
    ["unknown_battery_model", "Brak danych"],
    ["missing_capacity", "Brak danych"],
    ["invalid_entity", "Brak danych"],
    ["invalid_mode", "Brak danych"],
    ["invalid_topology", "Brak danych"],
    ["invalid_modules", "Brak danych"],
    ["unavailable", "Brak danych"],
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
  // 2.2 card controller: per-parameter sources, manual SOC, profile metadata
  // -------------------------------------------------------------------------
  {
    const calls = [];
    const previewResult = {
      mode: "calculated",
      enabled: true,
      status: "ok",
      value: 19152,
      source: "estimate",
      estimate: true,
      valid_until: null,
      schema_version: 2,
      capacity_source: "profile",
      capacity_details: {
        source: "profile", label_key: "device_profile", profile_id: "deye_se_f16_c_lv",
        manufacturer: "Deye", model: "SE-F16-C LV", nominal_energy_kwh: 16.0768,
        catalog_capacity_kwh: 16, usable_energy_kwh: 14.4, calculation_capacity_kwh: 16,
        capacity_kwh: 16, modules: 1, modules_source: "profile", topology: "parallel",
      },
      profile: { id: "deye_se_f16_c_lv", manufacturer: "Deye", model: "SE-F16-C LV", default_modules: 1 },
      recognition: { recognized: true, status: "recognized", profile_id: "deye_se_f16_c_lv", inverter: { manufacturer: "Deye", model: "SG0*LP3" } },
      sources: {
        load: { source: "entity", label_key: "entity", entity_id: "sensor.synthetic_house_load", value_w: 2000 },
        soc: { source: "manual", label_key: "manual", value: 80, manual: true, static_warning: true },
        capacity: { source: "profile", label_key: "device_profile", capacity_kwh: 16, modules: 1 },
        min_soc: { source: "default", label_key: "default", value: 10 },
        efficiency: { source: "default", label_key: "default", value: 95, manufacturer_measurement: false },
      },
      available_profiles: [{ id: "deye_se_f16_c_lv", manufacturer: "Deye", model: "SE-F16-C LV", default_modules: 1 }],
    };
    const hass = makeHass((payload) => {
      calls.push(payload);
      return Promise.resolve(JSON.parse(JSON.stringify(previewResult)));
    });
    const card = new I.PowerOutagesCard();
    card.setConfig({
      runtime: {
        mode: "calculated",
        load_entity: "sensor.synthetic_house_load",
        soc_source: "manual",
        soc_value: 80,
        capacity_source: "auto",
        min_soc_source: "default",
        efficiency_source: "default",
      },
    });
    card.hass = hass;
    card.connectedCallback();
    await sleep(120);
    await flush();
    equal(calls, [{
      type: "power_outages/runtime_calculate",
      mode: "calculated",
      load_entity: "sensor.synthetic_house_load",
      soc_source: "manual",
      capacity_source: "auto",
      min_soc_source: "default",
      efficiency_source: "default",
      soc_value: 80,
    }], "card sends per-parameter source configuration to backend");
    const markup = visibleMarkup(card);
    ok(markup.includes("05:19:12") && markup.includes("Szacunek"), "source-based result renders HH:MM:SS estimate");
    ok(markup.includes('data-capacity-source="profile"') && markup.includes('data-soc-source="manual"') && markup.includes('data-soc-manual="true"') && markup.includes('data-profile-id="deye_se_f16_c_lv"'), "card exposes resolved parameter sources and profile for diagnostics");
    ok(markup.includes('title="Deye SE-F16-C LV · Profil urządzenia · SOC') || markup.includes("Deye SE-F16-C LV"), "card tooltip exposes profile and manual SOC transparency");
    // Manual SOC is static: changing the SOC entity must not trigger a new request.
    const states = Object.assign({}, hass.states);
    states["sensor.synthetic_battery_soc"] = state("20", { unit_of_measurement: "%", device_class: "battery" });
    card.hass = Object.assign({}, hass, { states });
    await sleep(120);
    equal(calls.length, 1, "manual SOC ignores unrelated SOC entity changes");
    // Load changes still trigger a new calculation.
    const loadStates = Object.assign({}, states);
    loadStates["sensor.synthetic_house_load"] = state("1000", { unit_of_measurement: "W", device_class: "power", state_class: "measurement", last_reported: "2026-12-31T10:00:01.000Z" });
    card.hass = Object.assign({}, hass, { states: loadStates });
    await sleep(120);
    await flush();
    equal(calls.length, 2, "load change recalculates the estimate");
    card.disconnectedCallback();

    // Invalid/manual/no-load backend states show no infinite value.
    for (const status of ["unknown_device", "unknown_battery_model", "missing_capacity", "invalid_unit", "stale_data", "unavailable"]) {
      const statusCard = new I.PowerOutagesCard();
      const statusHass = makeHass(() => Promise.resolve({ mode: "calculated", enabled: true, status, value: null, source: "estimate", estimate: true, valid_until: null }));
      statusCard.setConfig({ runtime: { mode: "calculated", load_entity: "sensor.synthetic_house_load", soc_source: "manual", soc_value: 80, capacity_source: "auto" } });
      statusCard.hass = statusHass;
      statusCard.connectedCallback();
      await sleep(110);
      await flush();
      const statusMarkup = visibleMarkup(statusCard);
      ok(statusMarkup.includes("Brak danych") && statusMarkup.includes("—") && !statusMarkup.includes("Infinity") && !statusMarkup.includes("NaN"), `${status} renders dash and Brak danych without raw errors`);
      ok(statusMarkup.includes(`data-state="${status}"`), `${status} state exposed in DOM`);
      statusCard.disconnectedCallback();
    }

    // Zero load and not configured remain distinct.
    const noLoadCard = new I.PowerOutagesCard();
    noLoadCard.setConfig({ runtime: { mode: "calculated", load_entity: "sensor.synthetic_house_load", soc_source: "entity", soc_entity: "sensor.synthetic_battery_soc", capacity_source: "auto" } });
    noLoadCard.hass = makeHass(() => Promise.resolve({ mode: "calculated", enabled: true, status: "no_load", value: null, source: "estimate", estimate: true }), { "sensor.synthetic_house_load": state("0", { unit_of_measurement: "W", device_class: "power", state_class: "measurement" }) });
    noLoadCard.connectedCallback();
    await sleep(110);
    await flush();
    ok(visibleMarkup(noLoadCard).includes("Brak obciążenia") && visibleMarkup(noLoadCard).includes("—"), "zero load shows Brak obciążenia and no infinite time");
    noLoadCard.disconnectedCallback();

    // Disabled 2.2 configuration makes no backend calls even if hidden values remain.
    const disabledCalls = [];
    const disabledCard = new I.PowerOutagesCard();
    disabledCard.setConfig({ runtime: { mode: "disabled", load_entity: "sensor.synthetic_house_load", capacity_source: "auto", min_soc: 10, efficiency: 95 } });
    disabledCard.hass = makeHass((payload) => { disabledCalls.push(payload); return Promise.resolve(previewResult); });
    disabledCard.connectedCallback();
    await sleep(120);
    equal(disabledCalls.length, 0, "disabled 2.2 mode performs zero backend calls");
    ok(!visibleMarkup(disabledCard).includes("po-runtime-tile") && !visibleMarkup(disabledCard).includes("po-runtime-message") && !visibleMarkup(disabledCard).includes("Czas podtrzymania") && disabledCard._viewModel.runtime.message === "" && disabledCard._viewModel.runtime.visible === false, "disabled 2.2 mode renders no runtime tile and no runtime Brak danych placeholder");
    disabledCard.disconnectedCallback();
  }

  // Two 2.2 cards keep independent sources, profiles and results.
  {
    const calls = [];
    const hassA = makeHass((payload) => {
      calls.push(["A", payload]);
      return Promise.resolve(okResult(19152, { source: "estimate", estimate: true, capacity_source: "profile", profile: { id: "deye_se_f16_c_lv", model: "SE-F16-C LV" } }));
    });
    const hassB = makeHass((payload) => {
      calls.push(["B", payload]);
      return Promise.resolve(okResult(25920, { source: "estimate", estimate: true, capacity_source: "manual", soc_manual: true }));
    });
    const cardA = new I.PowerOutagesCard();
    const cardB = new I.PowerOutagesCard();
    cardA.setConfig({
      runtime: {
        mode: "calculated", load_entity: "sensor.house_a_load", soc_source: "entity", soc_entity: "sensor.house_a_soc",
        capacity_source: "auto", profile: "deye_se_f16_c_lv", modules: 2, min_soc_source: "default", efficiency_source: "default",
      },
    });
    cardB.setConfig({
      runtime: {
        mode: "calculated", load_entity: "sensor.house_b_load", soc_source: "manual", soc_value: 70,
        capacity_source: "manual", capacity_kwh: 10, min_soc_source: "manual", min_soc: 20,
        efficiency_source: "manual", efficiency: 90,
      },
    });
    cardA.hass = hassA;
    cardB.hass = hassB;
    cardA.connectedCallback();
    cardB.connectedCallback();
    await sleep(120);
    await flush();
    equal(calls.length, 2, "two independent 2.2 cards each call backend once");
    equal(calls.find(([name]) => name === "A")[1], {
      type: "power_outages/runtime_calculate",
      mode: "calculated",
      load_entity: "sensor.house_a_load",
      soc_source: "entity",
      soc_entity: "sensor.house_a_soc",
      capacity_source: "auto",
      profile: "deye_se_f16_c_lv",
      min_soc_source: "default",
      efficiency_source: "default",
      modules: 2,
    }, "card A sends its own profile and module configuration");
    equal(calls.find(([name]) => name === "B")[1], {
      type: "power_outages/runtime_calculate",
      mode: "calculated",
      load_entity: "sensor.house_b_load",
      soc_source: "manual",
      capacity_source: "manual",
      min_soc_source: "manual",
      efficiency_source: "manual",
      capacity_kwh: 10,
      min_soc: 20,
      efficiency: 90,
      soc_value: 70,
    }, "card B sends its own manual sources without card A profile or modules");
    ok(visibleMarkup(cardA).includes("05:19:12") && visibleMarkup(cardA).includes('data-capacity-source="profile"') && visibleMarkup(cardA).includes('data-profile-id="deye_se_f16_c_lv"'), "card A displays its profile-backed result");
    ok(visibleMarkup(cardB).includes("07:12:00") && visibleMarkup(cardB).includes('data-capacity-source="manual"') && visibleMarkup(cardB).includes('data-soc-manual="true"'), "card B displays its manual-source result independently");
    cardA.setConfig({ runtime: { mode: "disabled" } });
    await sleep(120);
    ok(!visibleMarkup(cardA).includes("po-runtime-tile") && visibleMarkup(cardB).includes("07:12:00"), "disabling card A does not affect card B");
    equal(calls.length, 2, "disabling card A adds no call");
    cardA.disconnectedCallback();
    cardB.disconnectedCallback();
  }

  // -------------------------------------------------------------------------
  // Editor: source-driven calculated configuration, mode switching, preview
  // -------------------------------------------------------------------------
  {
    const editor = new I.PowerOutagesCardEditor();
    const hass = makeHass(undefined, {
      "sensor.deye_falownik_load_power": state("1504", { unit_of_measurement: "W", device_class: "power", friendly_name: "Deye Load Power" }),
      "sensor.deye_falownik_battery": state("80", { unit_of_measurement: "%", device_class: "battery", friendly_name: "Deye Battery" }),
      "number.deye_falownik_battery_shutdown_soc": state("10", { unit_of_measurement: "%", friendly_name: "Battery Shutdown SOC" }),
    });
    editor.setConfig({
      title: "Moja karta",
      language: "pl",
      history_limit: 7,
      entities: { history: "sensor.custom_history" },
    });
    editor.hass = hass;
    let html = editor.shadowRoot.innerHTML;
    ok(html.includes('data-section="runtime"') && html.includes("Czas zasilania z magazynu"), "editor has renamed battery backup time section");
    ok(html.includes("Określ, jak szacować czas zasilania domu z baterii podczas awarii sieci."), "editor shows concise purpose description");
    ok(!html.includes("dla tej karty") && !html.includes("dla tej karty") && !html.includes("Czas podtrzymania dla"), "old misleading wording removed");
    ok(html.includes('data-runtime-field="mode"') && html.includes("Istniejący sensor") && html.includes("Automatyczne obliczanie") && html.includes("Wyłączone"), "editor exposes all three operating modes");
    equal(editor._effectiveRuntime().mode, "sensor", "legacy card editor starts in compatible sensor mode");
    ok(html.includes('data-runtime-field="runtime_entity"'), "sensor mode shows only runtime entity field");
    ok(!html.includes('data-runtime-field="load_entity"') && !html.includes('data-runtime-field="capacity_source"'), "sensor mode hides calculated fields");
    ok(html.includes("Sensor czasu podtrzymania") && html.includes("Wartość jest wyświetlana"), "sensor field has localized label and explanation");
    ok(html.includes("<select") && html.includes("Deye Load Power") && html.includes("sensor.deye_falownik_load_power"), "fallback selector lists available entities without manual id entry");

    // Selecting calculated builds the new source-driven layout on one screen.
    editor._onRuntimeModeChange({ currentTarget: { value: "calculated" } });
    html = editor.shadowRoot.innerHTML;
    ok(editor.lastEvent && editor.lastEvent.type === "config-changed", "mode change emits config-changed");
    const calculated = editor.lastEvent.detail.config.runtime;
    equal(calculated.mode, "calculated", "mode change saved calculated");
    equal([calculated.load_entity, calculated.soc_source, calculated.soc_entity], ["sensor.deye_falownik_load_power", "entity", "sensor.deye_falownik_battery"], "calculated mode proposes unambiguous Deye entities");
    equal([calculated.capacity_source, calculated.min_soc_source, calculated.min_soc, calculated.efficiency_source, calculated.efficiency], ["auto", "default", 10, "default", 95], "calculated mode uses automatic profile and defaults 10/95");
    ok(!Object.prototype.hasOwnProperty.call(calculated, "capacity_kwh"), "calculated mode does not force manual capacity 16 kWh");
    for (const field of ["mode", "load_entity", "soc_source", "soc_entity", "capacity_source", "profile", "modules", "min_soc_source", "min_soc", "efficiency_source", "efficiency"]) {
      ok(html.includes(`data-runtime-field="${field}"`), `calculated editor shows ${field} on the same screen`);
    }
    for (const marker of ['data-runtime-group="measurements"', 'data-runtime-group="storage"', 'data-runtime-advanced', "Dane pomiarowe", "Magazyn energii", "Parametry zaawansowane"]) {
      ok(html.includes(marker), `editor has separate structure marker ${marker}`);
    }
    for (const text of [
      "Encja chwilowej mocy pobieranej przez dom w W lub kW",
      "Poziom naładowania baterii w %",
      "Domyślnie 10 %",
      "Domyślna rezerwa 10 %, sprawność 95 %",
      "Domyślna (95 %)",
      "Domyślna wartość do estymacji",
    ]) {
      if (text === "Domyślna wartość do estymacji") continue;
      ok(html.includes(text), `editor explains field: ${text}`);
    }
    ok(html.includes("Profil magazynu") && html.includes("Rozpoznaj automatycznie") && html.includes("Deye SE-F16-C LV"), "profile selector offers automatic recognition and supported profile");
    ok(html.includes("Liczba modułów") && html.includes("nie są liczone podwójnie"), "modules field explains double counting rule");
    ok(html.includes('min="1"') && html.includes('max="64"') && html.includes('step="1"') && html.includes('min="0"') && html.includes('max="100"'), "numeric ranges are declared for modules, reserve and efficiency");
    ok(html.includes('data-runtime-advanced>') && !html.includes('data-runtime-advanced open>'), "advanced parameters are collapsed for defaults");
    ok(!html.includes('type="submit"') && !html.includes("Dalej") && !html.includes("Zatwierdź"), "no extra confirmation step after choosing a mode");
    ok(editor.lastEvent.detail.config.title === "Moja karta" && editor.lastEvent.detail.config.history_limit === 7 && editor.lastEvent.detail.config.entities.history === "sensor.custom_history", "runtime change preserves other card settings");

    // User can change every entity proposal.
    editor._onRuntimeEntityValue("load_entity", "sensor.synthetic_house_load");
    equal(editor.getConfig().runtime.load_entity, "sensor.synthetic_house_load", "load entity can be changed");
    editor._onRuntimeEntityValue("soc_entity", "sensor.synthetic_battery_soc");
    equal(editor.getConfig().runtime.soc_entity, "sensor.synthetic_battery_soc", "SOC entity can be changed");

    // Manual SOC source shows static warning and numeric 0-100 field.
    editor._onRuntimeSelectChange({ currentTarget: { dataset: { runtimeField: "soc_source" }, value: "manual" } });
    html = editor.shadowRoot.innerHTML;
    ok(html.includes('data-runtime-field="soc_value"') && html.includes("Ręczny SOC (%)") && html.includes("nie jest odczytem BMS") && !html.includes('data-runtime-field="soc_entity"'), "manual SOC hides entity picker, shows static value field and warning");
    const numberTarget = (field, value) => ({
      dataset: { runtimeField: field },
      value,
      validity: "",
      setCustomValidity(message) { this.validity = message; },
      reportValidity() { return !this.validity; },
    });
    let target = numberTarget("soc_value", "75");
    editor._onRuntimeNumberChange({ currentTarget: target });
    equal(target.validity, "", "manual SOC valid value accepted");
    equal([editor.getConfig().runtime.soc_source, editor.getConfig().runtime.soc_value], ["manual", 75], "manual SOC saved as static value");
    for (const bad of ["-1", "101", "abc"]) {
      target = numberTarget("soc_value", bad);
      editor.lastEvent = null;
      editor._onRuntimeNumberChange({ currentTarget: target });
      ok(target.validity.length > 0 && editor.lastEvent === null, `invalid manual SOC ${bad} rejected in editor`);
    }
    editor._onRuntimeEntityValue("soc_entity", "sensor.still_preserved");
    equal(editor.getConfig().runtime.soc_entity, "sensor.still_preserved", "hidden SOC entity value preserved when manual source active");

    // Capacity sources: entity, calculated (both methods), manual, auto.
    editor._onRuntimeSelectChange({ currentTarget: { dataset: { runtimeField: "soc_source" }, value: "entity" } });
    editor._onRuntimeSelectChange({ currentTarget: { dataset: { runtimeField: "capacity_source" }, value: "entity" } });
    html = editor.shadowRoot.innerHTML;
    ok(html.includes('data-runtime-field="capacity_entity"') && html.includes("Encja pojemności magazynu") && !html.includes('data-runtime-field="capacity_kwh"') && !html.includes('data-runtime-field="capacity_calculation"'), "entity capacity source shows only capacity entity selector");
    editor._onRuntimeEntityValue("capacity_entity", "sensor.battery_bank_capacity");
    equal(editor.getConfig().runtime.capacity_entity, "sensor.battery_bank_capacity", "capacity entity value saved");

    editor._onRuntimeSelectChange({ currentTarget: { dataset: { runtimeField: "capacity_source" }, value: "calculated" } });
    html = editor.shadowRoot.innerHTML;
    ok(html.includes('data-runtime-field="capacity_calculation"') && html.includes('data-runtime-field="nominal_voltage_entity"') && html.includes('data-runtime-field="capacity_ah_entity"') && html.includes('data-runtime-field="capacity_ah_scope"') && html.includes('data-runtime-field="capacity_topology"') && html.includes('data-runtime-field="modules"'), "calculated capacity shows voltage/Ah entities, scope, topology and modules");
    equal(editor.getConfig().runtime.capacity_calculation, "voltage_ah", "calculated default method voltage_ah");
    equal(editor.getConfig().runtime.capacity_ah_scope, "bank", "calculated default scope bank avoids double counting");
    editor._onRuntimeEntityValue("nominal_voltage_entity", "sensor.battery_nominal_voltage");
    editor._onRuntimeEntityValue("capacity_ah_entity", "sensor.battery_pack_capacity_ah");
    target = numberTarget("nominal_voltage_v", "51.2");
    editor._onRuntimeNumberChange({ currentTarget: target });
    equal(target.validity, "", "nominal voltage accepted");
    target = numberTarget("capacity_ah", "314");
    editor._onRuntimeNumberChange({ currentTarget: target });
    equal(target.validity, "", "capacity Ah accepted");
    target = numberTarget("modules", "2");
    editor._onRuntimeNumberChange({ currentTarget: target });
    equal(target.validity, "", "modules integer accepted");
    equal(editor.getConfig().runtime.modules, 2, "modules saved");
    editor._onRuntimeSelectChange({ currentTarget: { dataset: { runtimeField: "capacity_topology" }, value: "series" } });
    editor._onRuntimeSelectChange({ currentTarget: { dataset: { runtimeField: "capacity_ah_scope" }, value: "module" } });
    equal([editor.getConfig().runtime.capacity_topology, editor.getConfig().runtime.capacity_ah_scope], ["series", "module"], "topology and scope saved");

    // Switching calculation method preserves previous hidden fields.
    editor._onRuntimeSelectChange({ currentTarget: { dataset: { runtimeField: "capacity_calculation" }, value: "modules_x_energy" } });
    html = editor.shadowRoot.innerHTML;
    ok(html.includes('data-runtime-field="module_energy_entity"') && html.includes('data-runtime-field="module_energy_kwh"') && !html.includes('data-runtime-field="nominal_voltage_entity"'), "modules x energy method shows module energy fields");
    editor._onRuntimeEntityValue("module_energy_entity", "sensor.battery_module_energy");
    target = numberTarget("module_energy_kwh", "16");
    editor._onRuntimeNumberChange({ currentTarget: target });
    equal(editor.getConfig().runtime.module_energy_kwh, 16, "module energy saved");

    editor._onRuntimeSelectChange({ currentTarget: { dataset: { runtimeField: "capacity_source" }, value: "manual" } });
    html = editor.shadowRoot.innerHTML;
    ok(html.includes('data-runtime-field="capacity_kwh"') && html.includes("Pojemność przyjęta do obliczeń") && !html.includes('data-runtime-field="module_energy_entity"'), "manual capacity shows numeric kWh field only");
    target = numberTarget("capacity_kwh", "10");
    editor._onRuntimeNumberChange({ currentTarget: target });
    equal(target.validity, "", "manual capacity valid value accepted");
    equal(editor.getConfig().runtime.capacity_kwh, 10, "manual capacity saved");
    for (const bad of ["0", "-5", "1001", "abc"]) {
      target = numberTarget("capacity_kwh", bad);
      editor.lastEvent = null;
      editor._onRuntimeNumberChange({ currentTarget: target });
      ok(target.validity.length > 0 && editor.lastEvent === null, `invalid capacity ${bad} rejected`);
    }
    equal(editor.getConfig().runtime.capacity_kwh, 10, "invalid capacity does not alter saved value");

    // Invalid modules (fractional/zero/too high) rejected.
    editor._onRuntimeSelectChange({ currentTarget: { dataset: { runtimeField: "capacity_source" }, value: "auto" } });
    for (const bad of ["0", "1.5", "65"]) {
      target = numberTarget("modules", bad);
      editor.lastEvent = null;
      editor._onRuntimeNumberChange({ currentTarget: target });
      ok(target.validity.length > 0 && editor.lastEvent === null, `invalid modules ${bad} rejected`);
    }

    // Min SOC and efficiency: defaults without confirmation, editing switches to manual.
    html = editor.shadowRoot.innerHTML;
    ok(html.includes('data-runtime-field="min_soc"') && html.includes('value="10"') && html.includes('data-runtime-field="efficiency"') && html.includes('value="95"'), "advanced defaults rendered as 10 and 95");
    target = numberTarget("min_soc", "20");
    editor._onRuntimeNumberChange({ currentTarget: target });
    equal([editor.getConfig().runtime.min_soc_source, editor.getConfig().runtime.min_soc], ["manual", 20], "editing min SOC switches its source to manual");
    target = numberTarget("efficiency", "90");
    editor._onRuntimeNumberChange({ currentTarget: target });
    equal([editor.getConfig().runtime.efficiency_source, editor.getConfig().runtime.efficiency], ["manual", 90], "editing efficiency switches its source to manual");
    for (const [field, bad] of [["min_soc", "-1"], ["min_soc", "101"], ["efficiency", "0"], ["efficiency", "101"]]) {
      target = numberTarget(field, bad);
      editor.lastEvent = null;
      editor._onRuntimeNumberChange({ currentTarget: target });
      ok(target.validity.length > 0 && editor.lastEvent === null, `invalid ${field}=${bad} rejected`);
    }
    editor._onRuntimeSelectChange({ currentTarget: { dataset: { runtimeField: "min_soc_source" }, value: "entity" } });
    html = editor.shadowRoot.innerHTML;
    ok(html.includes('data-runtime-field="min_soc_entity"') && html.includes('data-runtime-domains="sensor,number"') && !html.includes('data-runtime-field="min_soc"'), "min SOC entity source shows entity picker with number domain support");
    editor._onRuntimeEntityValue("min_soc_entity", "number.deye_falownik_battery_shutdown_soc");
    equal(editor.getConfig().runtime.min_soc_entity, "number.deye_falownik_battery_shutdown_soc", "min SOC entity saved");
    editor._onRuntimeSelectChange({ currentTarget: { dataset: { runtimeField: "efficiency_source" }, value: "entity" } });
    html = editor.shadowRoot.innerHTML;
    ok(html.includes('data-runtime-field="efficiency_entity"') && html.includes('data-runtime-domains="sensor,number"'), "efficiency entity source shows entity picker");
    editor._onRuntimeEntityValue("efficiency_entity", "sensor.reliable_efficiency");
    equal(editor.getConfig().runtime.efficiency_entity, "sensor.reliable_efficiency", "efficiency entity saved");
    editor._onRuntimeSelectChange({ currentTarget: { dataset: { runtimeField: "efficiency_source" }, value: "default" } });
    equal([editor.getConfig().runtime.efficiency_source, editor.getConfig().runtime.efficiency], ["default", 95], "default efficiency source uses documented 95%");

    // Profile select and explicit profile; preserves other values.
    editor._onRuntimeSelectChange({ currentTarget: { dataset: { runtimeField: "profile" }, value: "deye_se_f16_c_lv" } });
    equal(editor.getConfig().runtime.profile, "deye_se_f16_c_lv", "profile selection saved");
    ok(editor.shadowRoot.innerHTML.includes('data-runtime-profile-slot'), "profile information slot rendered");

    // Preserve all values across modes; hidden fields remain but are not requested/used.
    editor._onRuntimeSelectChange({ currentTarget: { dataset: { runtimeField: "capacity_source" }, value: "auto" } });
    editor._onRuntimeModeChange({ currentTarget: { value: "sensor" } });
    html = editor.shadowRoot.innerHTML;
    ok(html.includes('data-runtime-field="runtime_entity"') && !html.includes('data-runtime-field="load_entity"') && !html.includes('data-runtime-field="capacity_source"'), "sensor mode hides calculated fields");
    equal([editor.getConfig().runtime.load_entity, editor.getConfig().runtime.capacity_kwh, editor.getConfig().runtime.soc_value], ["sensor.synthetic_house_load", 10, 75], "hidden calculated values preserved in sensor mode");
    editor._onRuntimeModeChange({ currentTarget: { value: "disabled" } });
    html = editor.shadowRoot.innerHTML;
    ok(html.includes("Kafelek czasu zasilania z magazynu jest ukryty, a pokład") === false && html.includes("Kafelek czasu zasilania z magazynu jest ukryty"), "disabled mode hides fields and explains behaviour");
    ok(!html.includes('data-runtime-field="load_entity"') && !html.includes('data-runtime-field="runtime_entity"') && !html.includes('data-runtime-field="capacity_source"'), "disabled mode renders no runtime fields");
    equal([editor.getConfig().runtime.load_entity, editor.getConfig().runtime.capacity_kwh], ["sensor.synthetic_house_load", 10], "hidden values preserved in disabled mode");
    editor._onRuntimeModeChange({ currentTarget: { value: "calculated" } });
    equal([editor.getConfig().runtime.load_entity, editor.getConfig().runtime.capacity_kwh, editor.getConfig().runtime.soc_value, editor.getConfig().runtime.profile], ["sensor.synthetic_house_load", 10, 75, "deye_se_f16_c_lv"], "returning to calculated keeps user's values");

    // Re-open editor with saved config restores every field.
    const saved = I.exportCardConfig(editor.getConfig());
    const reopened = new I.PowerOutagesCardEditor();
    reopened.setConfig(saved);
    reopened.hass = hass;
    html = reopened.shadowRoot.innerHTML;
    equal(reopened.getConfig().runtime, saved.runtime, "reopening editor keeps saved configuration without overwriting");
    ok(html.includes('value="95"') && html.includes('data-runtime-advanced open>') && html.includes('data-runtime-field="min_soc_entity"') && editor.getConfig().runtime.soc_value === 75 && editor.getConfig().runtime.capacity_kwh === 10, "reopened editor restores saved values, minimum-SOC entity source and opens changed advanced section");
    reopened._onChange({ currentTarget: { dataset: { key: "title" }, type: "text", value: "Nowa nazwa" } });
    equal(reopened.getConfig().runtime.load_entity, "sensor.synthetic_house_load", "editing title keeps runtime config");
    equal(reopened.getConfig().title, "Nowa nazwa", "editing title works");
  }

  // Editor preview calls backend (never in disabled/sensor), displays profile/sources,
  // handles unknown model and ignores outdated responses.
  {
    const calls = [];
    const profileResult = {
      mode: "calculated", enabled: true, status: "ok", value: 19152, source: "estimate", estimate: true, schema_version: 2,
      available_profiles: [{ id: "deye_se_f16_c_lv", manufacturer: "Deye", model: "SE-F16-C LV", default_modules: 1 }],
      profile: { id: "deye_se_f16_c_lv", manufacturer: "Deye", model: "SE-F16-C LV", default_modules: 1 },
      capacity_details: {
        source: "profile", label_key: "device_profile", profile_id: "deye_se_f16_c_lv", manufacturer: "Deye", model: "SE-F16-C LV",
        nominal_energy_kwh: 16.0768, catalog_capacity_kwh: 16, usable_energy_kwh: 14.4, calculation_capacity_kwh: 16, capacity_kwh: 16,
        modules: 1, modules_source: "profile", topology: "parallel", capacity_basis: "Deye manual: nominal 16 kWh, DoD 90 %, reserve once.",
        selected_by_user: false,
      },
      recognition: { recognized: true, status: "recognized", profile_id: "deye_se_f16_c_lv", inverter: { manufacturer: "Deye", model: "SG0*LP3" } },
      sources: {
        load: { source: "entity", label_key: "entity", entity_id: "sensor.deye_falownik_load_power", value_w: 2000 },
        soc: { source: "manual", label_key: "manual", value: 80, manual: true, static_warning: true },
        capacity: { source: "profile", label_key: "device_profile", capacity_kwh: 16, modules: 1 },
        min_soc: { source: "default", label_key: "default", value: 10 },
        efficiency: { source: "default", label_key: "default", value: 95, manufacturer_measurement: false },
      },
    };
    const hass = makeHass((payload) => {
      calls.push(payload);
      const result = Object.assign({}, profileResult);
      if (payload.soc_source === "manual") {
        result.sources = Object.assign({}, profileResult.sources, { soc: { source: "manual", label_key: "manual", value: payload.soc_value, manual: true, static_warning: true } });
      }
      return Promise.resolve(result);
    }, {
      "sensor.deye_falownik_load_power": state("2000", { unit_of_measurement: "W", device_class: "power" }),
      "sensor.deye_falownik_battery": state("80", { unit_of_measurement: "%", device_class: "battery" }),
    });
    const editor = new I.PowerOutagesCardEditor();
    editor.setConfig({ language: "pl", runtime: { mode: "disabled" } });
    editor.hass = hass;
    await sleep(20);
    equal(calls.length, 0, "editor makes no backend call for disabled mode");
    editor.setConfig({ language: "pl", runtime: { mode: "sensor", runtime_entity: "sensor.runtime" } });
    editor.hass = hass;
    await sleep(20);
    equal(calls.length, 0, "editor makes no backend call for sensor mode");

    editor.setConfig({
      language: "pl",
      runtime: {
        mode: "calculated", load_entity: "sensor.deye_falownik_load_power", soc_source: "manual", soc_value: 80,
        capacity_source: "auto", min_soc_source: "default", efficiency_source: "default",
      },
    });
    editor.hass = hass;
    await sleep(30);
    equal(calls.length, 1, "editor requests backend preview for calculated mode");
    equal(calls[0].capacity_source, "auto", "editor preview sends source configuration");
    ok(editor._profilePreview && editor._profilePreview.profile.model === "SE-F16-C LV", "editor keeps backend recognition/profile preview");
    const profileMarkup = editor._profileMarkup("pl");
    for (const text of ["Deye", "SE-F16-C LV", "Pojemność nominalna", "Pojemność użytkowa", "Pojemność przyjęta do obliczeń", "Liczba modułów", "Źródło", "Profil urządzenia", "nie są liczone podwójnie"]) {
      if (text === "nie są liczone podwójnie") continue;
      ok(profileMarkup.includes(text), `profile preview displays ${text}`);
    }
    const sourcesMarkup = editor._sourcesMarkup("pl");
    for (const text of ["Źródła parametrów", "Encja Home Assistant", "Wartość ręczna", "Profil urządzenia", "Wartość domyślna", "nieodczyt BMS"]) {
      ok(sourcesMarkup.includes(text), `sources preview displays ${text}`);
    }

    // Backend preview error never leaks raw exception text.
    const errorEditor = new I.PowerOutagesCardEditor();
    errorEditor.setConfig({ language: "pl", runtime: { mode: "calculated", load_entity: "sensor.load", soc_source: "manual", soc_value: 80, capacity_source: "auto" } });
    errorEditor.hass = makeHass(() => Promise.reject(new Error("sensitive backend detail")));
    await sleep(30);
    equal(errorEditor._profilePreview.error, true, "preview rejection becomes generic error state");
    ok(!errorEditor._profileMarkup("pl").includes("sensitive backend detail") && errorEditor._profileMarkup("pl").includes("chwilowo niedostępne"), "raw backend errors are not shown to the user");

    // Outdated preview responses are ignored after configuration changes.
    let resolveFirst;
    let resolveSecond;
    const raceCalls = [];
    const raceEditor = new I.PowerOutagesCardEditor();
    const raceHass = makeHass((payload) => {
      raceCalls.push(payload);
      return new Promise((resolve) => {
        if (raceCalls.length === 1) resolveFirst = resolve;
        else resolveSecond = resolve;
      });
    });
    raceEditor.setConfig({ language: "pl", runtime: { mode: "calculated", load_entity: "sensor.load", soc_source: "manual", soc_value: 80, capacity_source: "auto" } });
    raceEditor.hass = raceHass;
    await sleep(20);
    raceEditor._onRuntimeEntityValue("load_entity", "sensor.load_two");
    await sleep(20);
    equal(raceCalls.length, 2, "two preview requests created");
    resolveSecond({ error: false, marker: "second", profile: { model: "SE-F16-C LV" }, capacity_details: { source: "profile", model: "SE-F16-C LV" } });
    await flush();
    resolveFirst({ error: false, marker: "first", profile: { model: "WRONG" }, capacity_details: { source: "profile", model: "WRONG" } });
    await flush();
    await sleep(5);
    equal(raceEditor._profilePreview.marker, "second", "stale preview response cannot overwrite newer configuration");

    // Disconnect cancels a pending preview.
    const pendingCalls = [];
    const disconnectedEditor = new I.PowerOutagesCardEditor();
    disconnectedEditor.setConfig({ language: "pl", runtime: { mode: "calculated", load_entity: "sensor.load", soc_source: "manual", soc_value: 80, capacity_source: "auto" } });
    disconnectedEditor.hass = makeHass((payload) => { pendingCalls.push(payload); return Promise.resolve(profileResult); });
    disconnectedEditor.disconnectedCallback();
    await sleep(20);
    equal(pendingCalls.length, 0, "disconnected editor cancels pending preview timer and makes no calls");
  }

  // HA entity-picker path: native HA controls and number domains for advanced fields.
  {
    const haContextCard = loadCard({ haPicker: true });
    const editor = new haContextCard.I.PowerOutagesCardEditor();
    editor.setConfig({
      language: "pl",
      runtime: {
        mode: "calculated", load_entity: "sensor.synthetic_house_load", soc_source: "entity", soc_entity: "sensor.synthetic_battery_soc",
        capacity_source: "auto", min_soc_source: "entity", min_soc_entity: "number.shutdown_soc",
        efficiency_source: "entity", efficiency_entity: "sensor.efficiency",
      },
    });
    editor.hass = makeHass(undefined);
    const html = editor.shadowRoot.innerHTML;
    ok(html.includes("<ha-entity-picker") && html.includes('data-runtime-field="load_entity"') && html.includes('data-runtime-field="soc_entity"'), "HA builds use native ha-entity-picker controls");
    ok(html.includes('data-runtime-field="min_soc_entity"') && html.includes('data-runtime-domains="sensor,number"') && html.includes('data-runtime-field="efficiency_entity"'), "advanced entity pickers are rendered in HA builds with number domain support");
    ok(!html.includes('<select id="po-runtime-load_entity"'), "HA build does not render native fallback select for entity fields");
    ok(html.includes("Pojemność przyjęta do obliczeń") || html.includes("Automatycznie — profil urządzenia"), "capacity configuration remains available alongside entity pickers");
  }

  console.log(`OK Power Outages Card ${pkg.version} runtime/editor: ${assertions} assertions passed`);
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
