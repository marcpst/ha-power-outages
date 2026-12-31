/* Power Outages Card — Lovelace card for the Power Outages integration.
 * Visual layer follows Halcyon tokens when a theme provides them and keeps complete
 * Home Assistant / local fallbacks. Battery runtime is configured per card and
 * calculated by the integration through the dedicated power_outages/runtime_calculate
 * WebSocket operation; this file never implements the runtime formula. */
const CARD_VERSION = "2.1.0";
const CARD_TYPE = "power-outages-card";
const EDITOR_TYPE = "power-outages-card-editor";
const STYLE = "__PO_STYLES__";
const RUNTIME_MODES = ["sensor", "calculated", "disabled"];
const LEGACY_RUNTIME_ENTITY = "sensor.power_outages_battery_runtime";
const RUNTIME_WS_TYPE = "power_outages/runtime_calculate";
const RUNTIME_DEBOUNCE_MS = 80;
const RUNTIME_EXPIRY_MARGIN_MS = 1000;
// Initial proposals only — never used as fallbacks in runtime evaluation or display.
const RUNTIME_PROPOSAL_ENTITIES = {
  sensor: LEGACY_RUNTIME_ENTITY,
  load: "sensor.deye_falownik_load_power",
  soc: "sensor.deye_falownik_battery",
};
const RUNTIME_PROPOSAL_NUMBERS = { capacity_kwh: 16, min_soc: 10, efficiency: 95 };
const RUNTIME_NUMBER_RANGES = {
  capacity_kwh: { min: 0.01, max: 1000, step: 0.1 },
  min_soc: { min: 0, max: 100, step: 0.1 },
  efficiency: { min: 0.01, max: 100, step: 0.1 },
};

const ROLE_KEYS = {
  power_source: ["sensor", "power_source"],
  status: ["sensor", "status"],
  current_duration: ["sensor", "current_duration"],
  last_start: ["sensor", "last_start"],
  last_end: ["sensor", "last_end"],
  last_duration: ["sensor", "last_duration"],
  count_today: ["sensor", "count_today"],
  count_month: ["sensor", "count_month"],
  count_year: ["sensor", "count_year"],
  count_total: ["sensor", "count_total"],
  time_today: ["sensor", "time_today"],
  time_month: ["sensor", "time_month"],
  time_year: ["sensor", "time_year"],
  time_total: ["sensor", "time_total"],
  average_duration: ["sensor", "average_duration"],
  uptime_today: ["sensor", "uptime_today"],
  uptime_month: ["sensor", "uptime_month"],
  uptime_year: ["sensor", "uptime_year"],
  battery_runtime: ["sensor", "battery_runtime"],
  history: ["sensor", "history"],
  ongoing: ["binary_sensor", "ongoing"],
  backup_power: ["binary_sensor", "backup_power"],
  grid_available: ["binary_sensor", "grid_available"],
};

const STRINGS = {
  en: {
    card_title: "Power outages",
    power_pill_grid: "Running on grid",
    power_pill_battery: "Running on battery",
    power_pill_unknown: "Power source unknown",
    source_label: "Power source",
    source_grid: "Grid",
    source_battery: "Battery",
    source_unknown: "Unknown",
    source_grid_sub: "Mains power available",
    source_battery_sub: "Running from energy storage",
    source_unknown_sub: "Power source cannot be determined",
    status_label: "Power outage",
    status_none: "No outage",
    status_ongoing: "Ongoing",
    status_unknown: "Unavailable",
    status_none_sub: "No active outage event",
    status_ongoing_sub: "Duration: {duration}",
    status_ongoing_confirming: "Outage confirmation in progress",
    no_outages: "No recorded outages",
    runtime_label: "Backup runtime",
    runtime_estimate_tag: "Estimate",
    runtime_no_data: "No data",
    runtime_no_load: "No load",
    runtime_not_configured: "Not configured",
    clock_h: "h",
    clock_min: "min",
    clock_s: "s",
    stats_title: "Outage statistics",
    stat_last: "Last",
    stat_average: "Average",
    stat_total: "Total",
    outage_forms: ["outage", "outages"],
    availability_title: "Supply availability",
    period_today: "Today",
    months: [
      "January", "February", "March", "April", "May", "June",
      "July", "August", "September", "October", "November", "December",
    ],
    period_summary: "Outages: {count} · {duration}",
    period_count: "Outages: {count}",
    availability_unavailable: "Unavailable",
    availability_error_prefix: "Availability data unavailable: {error}",
    history_title: "Recent outages",
    col_start: "Start",
    col_stop: "Stop",
    history_empty: "No recorded outages",
    history_more: "Showing latest {shown} of {total} events",
    status_finished: "Finished",
    status_ongoing_badge: "Ongoing",
    ongoing_word: "Ongoing",
    data_unavailable: "No data",
    no_integration_title: "Power Outages entities not found",
    no_integration_hint: "Add the Power Outages integration and point this card at its entities.",
    hero_aria: "Current power status",
    runtime_aria: "Estimated battery runtime",
    editor_title: "Power Outages card",
    editor_language: "Language",
    editor_language_auto: "Automatic",
    editor_title_label: "Title",
    editor_title_placeholder: "Default card title",
    editor_history_limit: "History rows",
    editor_show_history: "Show outage history",
    editor_compact: "Compact spacing",
    editor_note: "Entity overrides are available in YAML under the 'entities' key.",
    editor_runtime_section: "Backup runtime",
    editor_runtime_mode: "Mode",
    editor_runtime_mode_hint: "Choose how this card obtains the backup runtime. The integration performs the calculation.",
    editor_runtime_mode_sensor: "Existing runtime sensor",
    editor_runtime_mode_calculated: "Automatic calculation",
    editor_runtime_mode_disabled: "Disabled",
    editor_runtime_entity_label: "Runtime sensor",
    editor_runtime_entity_hint: "Existing sensor that reports the whole-home hold-up time (s, min, h or d). It is shown without recalculation.",
    editor_runtime_calculated_hint: "All values are sent to the integration, which reads the selected entities and calculates the runtime. The result is an estimate at the current load, not a guarantee.",
    editor_runtime_load_label: "Home load sensor",
    editor_runtime_load_hint: "Instantaneous house load in W or kW. Do not use cumulative energy in kWh or grid import.",
    editor_runtime_soc_label: "Battery SOC sensor",
    editor_runtime_soc_hint: "Battery state of charge in % (0–100).",
    editor_runtime_capacity_label: "Usable battery capacity (kWh)",
    editor_runtime_capacity_hint: "Usable energy capacity in kWh, greater than 0 and at most 1000.",
    editor_runtime_min_soc_label: "Minimum SOC / reserve (%)",
    editor_runtime_min_soc_hint: "Reserve kept in the battery, from 0 to 100 %. It cannot exceed the current SOC.",
    editor_runtime_efficiency_label: "Conversion efficiency (%)",
    editor_runtime_efficiency_hint: "System efficiency greater than 0 and at most 100 %.",
    editor_runtime_disabled_hint: "The hold-up time tile is hidden and the card makes no backend runtime calls.",
    editor_runtime_select_entity: "Select an entity",
    editor_runtime_invalid_number: "Enter a valid number within the allowed range.",
  },
  pl: {
    card_title: "Awarie zasilania",
    power_pill_grid: "Praca z sieci",
    power_pill_battery: "Praca z magazynu energii",
    power_pill_unknown: "Brak danych o zasilaniu",
    source_label: "Źródło zasilania",
    source_grid: "Sieć",
    source_battery: "Magazyn energii",
    source_unknown: "Nieznane",
    source_grid_sub: "Zasilanie z sieci energetycznej",
    source_battery_sub: "Praca z magazynu energii",
    source_unknown_sub: "Nie można ustalić źródła zasilania",
    status_label: "Awaria zasilania",
    status_none: "Brak",
    status_ongoing: "Trwa",
    status_unknown: "Brak danych",
    status_none_sub: "Brak aktywnego zdarzenia awarii",
    status_ongoing_sub: "Czas trwania: {duration}",
    status_ongoing_confirming: "Trwa potwierdzanie początku awarii",
    no_outages: "Brak zarejestrowanych awarii",
    runtime_label: "Czas podtrzymania",
    runtime_estimate_tag: "Szacunek",
    runtime_no_data: "Brak danych",
    runtime_no_load: "Brak obciążenia",
    runtime_not_configured: "Nie skonfigurowano",
    clock_h: "h",
    clock_min: "min",
    clock_s: "s",
    stats_title: "Statystyki awarii",
    stat_last: "Ostatnio",
    stat_average: "Średnio",
    stat_total: "Łącznie",
    outage_forms: ["awaria", "awarie", "awarii"],
    availability_title: "Dostępność zasilania",
    period_today: "Dzisiaj",
    months: [
      "styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec",
      "lipiec", "sierpień", "wrzesień", "październik", "listopad", "grudzień",
    ],
    period_summary: "Awarie: {count} · {duration}",
    period_count: "Awarie: {count}",
    availability_unavailable: "Niedostępne",
    availability_error_prefix: "Dane dostępności niedostępne: {error}",
    history_title: "Ostatnie awarie",
    col_start: "Start",
    col_stop: "Stop",
    history_empty: "Brak zarejestrowanych awarii",
    history_more: "Pokazano ostatnie {shown} z {total} zdarzeń",
    status_finished: "Zakończona",
    status_ongoing_badge: "Trwa",
    ongoing_word: "Trwa",
    data_unavailable: "Brak danych",
    no_integration_title: "Nie znaleziono encji integracji Power Outages",
    no_integration_hint: "Dodaj integrację Power Outages i wskaż jej encje w konfiguracji karty.",
    hero_aria: "Bieżący stan zasilania",
    runtime_aria: "Szacowany czas podtrzymania magazynu energii",
    editor_title: "Karta Power Outages",
    editor_language: "Język",
    editor_language_auto: "Automatyczny",
    editor_title_label: "Tytuł",
    editor_title_placeholder: "Domyślny tytuł karty",
    editor_history_limit: "Liczba wierszy historii",
    editor_show_history: "Pokaż historię awarii",
    editor_compact: "Kompaktowe odstępy",
    editor_note: "Nadpisania encji są dostępne w YAML pod kluczem 'entities'.",
    editor_runtime_section: "Czas podtrzymania",
    editor_runtime_mode: "Tryb",
    editor_runtime_mode_hint: "Wybierz sposób wyznaczania czasu podtrzymania dla tej karty. Obliczenie wykonuje integracja.",
    editor_runtime_mode_sensor: "Istniejący sensor",
    editor_runtime_mode_calculated: "Automatyczne obliczanie",
    editor_runtime_mode_disabled: "Wyłączone",
    editor_runtime_entity_label: "Sensor czasu podtrzymania",
    editor_runtime_entity_hint: "Istniejący sensor podający czas podtrzymania całego domu (s, min, h lub d). Wartość jest wyświetlana bez przeliczania.",
    editor_runtime_calculated_hint: "Wszystkie wartości są przekazywane do integracji, która odczytuje wybrane encje i oblicza czas podtrzymania. Wynik jest szacunkiem przy bieżącym obciążeniu, a nie gwarancją.",
    editor_runtime_load_label: "Sensor obciążenia domu",
    editor_runtime_load_hint: "Chwilowe obciążenie domu w W lub kW. Nie używaj energii skumulowanej w kWh ani importu z sieci.",
    editor_runtime_soc_label: "Sensor SOC baterii",
    editor_runtime_soc_hint: "Poziom naładowania baterii w % (0–100).",
    editor_runtime_capacity_label: "Pojemność użytkowa magazynu (kWh)",
    editor_runtime_capacity_hint: "Pojemność użytkowa w kWh, większa od 0 i maksymalnie 1000.",
    editor_runtime_min_soc_label: "Minimalny SOC / rezerwa (%)",
    editor_runtime_min_soc_hint: "Rezerwa pozostawiana w baterii, od 0 do 100 %. Nie może przekraczać bieżącego SOC.",
    editor_runtime_efficiency_label: "Sprawność przetwarzania (%)",
    editor_runtime_efficiency_hint: "Sprawność systemu większa od 0 i maksymalnie 100 %.",
    editor_runtime_disabled_hint: "Kafelek czasu podtrzymania jest ukryty, a karta nie wykonuje żadnych wywołań backendu związanych z tym mechanizmem.",
    editor_runtime_select_entity: "Wybierz encję",
    editor_runtime_invalid_number: "Podaj poprawną liczbę z dozwolonego zakresu.",
  },
};

const ICONS = {
  bolt: '<path d="M13 2 4.5 13.5H11L9.5 22 19 10h-6.5L13 2Z"/>',
  grid: '<path d="M12 2 6 22M12 2l6 20M8 14h8M9.5 8h5M3 22h18M5 5h14"/>',
  battery: '<rect x="2" y="7" width="17" height="10" rx="2"/><path d="M22 10v4M6 10v4M10 10v4M14 10v4"/>',
  shield: '<path d="M12 2 4 5v6c0 5 3.4 8.7 8 11 4.6-2.3 8-6 8-11V5l-8-3Z"/><path d="m8.5 12 2.5 2.5 4.5-5"/>',
  plugOff: '<path d="M3 3l18 18M9 2v6M15 2v6M7 8h10v4a5 5 0 0 1-7.5 4.3M7 12v1a5 5 0 0 0 2 4M12 17v5"/>',
  timer: '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l3 2M9 2h6"/>',
  help: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 4.3 1.7c-.8.7-1.8 1.2-1.8 2.8"/><circle cx="12" cy="17" r=".6"/>',
  alert: '<path d="M12 3 2.5 20h19L12 3Z"/><path d="M12 9v5M12 17.5v.5"/>',
};

// Material Design Icons shipped with Home Assistant (mdi:history, mdi:chevron-down).
const MDI_ICONS = {
  "mdi:history": "M13.5,8H12V13L16.28,15.54L17,14.33L13.5,12.25V8M13,3A9,9 0 0,0 4,12H1L4.96,16.03L9,12H6A7,7 0 0,1 13,5A7,7 0 0,1 20,12A7,7 0 0,1 13,19C11.07,19 9.32,18.21 8.06,16.94L6.64,18.36C8.27,20 10.5,21 13,21A9,9 0 0,0 22,12A9,9 0 0,0 13,3",
  "mdi:chevron-down": "M7.41,8.58L12,13.17L16.59,8.58L18,10L12,16L6,10L7.41,8.58Z",
};

function normalizeLanguage(value) {
  if (typeof value !== "string") return null;
  const lower = value.trim().toLowerCase();
  if (lower.startsWith("pl")) return "pl";
  if (lower.startsWith("en")) return "en";
  return null;
}

function resolveLanguage(config, hass) {
  const configured = normalizeLanguage(config && config.language && config.language !== "auto" ? config.language : "");
  if (configured) return configured;
  const candidates = [
    hass && hass.locale && hass.locale.language,
    hass && hass.language,
    typeof navigator !== "undefined" && navigator && navigator.language,
  ];
  for (const candidate of candidates) {
    const normalized = normalizeLanguage(candidate);
    if (normalized) return normalized;
  }
  return "en";
}

function t(lang, key, vars) {
  const table = STRINGS[lang] || STRINGS.en;
  let text = Object.prototype.hasOwnProperty.call(table, key) ? table[key] : STRINGS.en[key];
  if (typeof text !== "string") text = key;
  if (vars) {
    for (const [name, value] of Object.entries(vars)) {
      text = text.replace(new RegExp("\\{" + name + "\\}", "g"), String(value));
    }
  }
  return text;
}

function escapeHtml(value) {
  return String(value === null || value === undefined ? "" : value).replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  }[ch]));
}

function clampInt(value, min, max, fallback) {
  const number = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(number)) return fallback;
  return Math.min(max, Math.max(min, Math.round(number)));
}

function normalizeConfig(config) {
  if (!config || typeof config !== "object" || Array.isArray(config)) {
    throw new Error("Power Outages card configuration must be an object");
  }
  const rawLanguage = typeof config.language === "string" ? config.language.trim().toLowerCase() : "auto";
  const language = ["auto", "pl", "en"].includes(rawLanguage) ? rawLanguage : "auto";
  const normalized = {
    type: `custom:${CARD_TYPE}`,
    title: typeof config.title === "string" ? config.title.trim() : "",
    language,
    show_history: config.show_history !== false,
    history_limit: clampInt(config.history_limit, 1, 25, 5),
    compact: config.compact === true,
    entities: {},
    runtime: normalizeRuntimeConfig(config.runtime),
  };
  if (config.entities && typeof config.entities === "object" && !Array.isArray(config.entities)) {
    for (const role of Object.keys(ROLE_KEYS)) {
      const value = config.entities[role];
      if (typeof value === "string" && value.trim()) normalized.entities[role] = value.trim();
    }
  }
  return normalized;
}

function normalizeRuntimeConfig(raw) {
  // Missing runtime is the 2.0.x compatibility mode: display the existing
  // integration runtime sensor directly and make no per-card backend calls.
  if (raw === undefined || raw === null) return null;
  if (typeof raw !== "object" || Array.isArray(raw)) {
    throw new Error("Power Outages card runtime configuration must be an object");
  }
  const rawMode = typeof raw.mode === "string" ? raw.mode.trim().toLowerCase() : "";
  if (!RUNTIME_MODES.includes(rawMode)) {
    throw new Error(`Unsupported Power Outages runtime mode: ${rawMode || "(missing)"}`);
  }
  const runtime = { mode: rawMode };
  for (const key of ["runtime_entity", "load_entity", "soc_entity"]) {
    const value = raw[key];
    if (typeof value === "string" && value.trim()) runtime[key] = value.trim();
  }
  for (const key of ["capacity_kwh", "min_soc", "efficiency"]) {
    const value = raw[key];
    if (value === null || value === undefined || value === "") continue;
    const number = typeof value === "number" ? value : Number(value);
    if (Number.isFinite(number)) runtime[key] = number;
  }
  return runtime;
}

function exportCardConfig(config) {
  const normalized = normalizeConfig(config);
  return {
    type: `custom:${CARD_TYPE}`,
    title: normalized.title,
    language: normalized.language,
    show_history: normalized.show_history,
    history_limit: normalized.history_limit,
    compact: normalized.compact,
    entities: Object.assign({}, normalized.entities),
    runtime: normalized.runtime ? Object.assign({}, normalized.runtime) : null,
  };
}

function hasEntityState(hass, entityId) {
  return Boolean(entityId && hass && hass.states && hass.states[entityId]);
}

function runtimeWithProposals(hass, runtime) {
  const next = runtime ? Object.assign({}, runtime) : { mode: "calculated" };
  if (next.mode === "calculated") {
    if (!next.load_entity && hasEntityState(hass, RUNTIME_PROPOSAL_ENTITIES.load)) {
      next.load_entity = RUNTIME_PROPOSAL_ENTITIES.load;
    }
    if (!next.soc_entity && hasEntityState(hass, RUNTIME_PROPOSAL_ENTITIES.soc)) {
      next.soc_entity = RUNTIME_PROPOSAL_ENTITIES.soc;
    }
    if (next.capacity_kwh === undefined) next.capacity_kwh = RUNTIME_PROPOSAL_NUMBERS.capacity_kwh;
    if (next.min_soc === undefined) next.min_soc = RUNTIME_PROPOSAL_NUMBERS.min_soc;
    if (next.efficiency === undefined) next.efficiency = RUNTIME_PROPOSAL_NUMBERS.efficiency;
  } else if (next.mode === "sensor") {
    if (!next.runtime_entity && hasEntityState(hass, RUNTIME_PROPOSAL_ENTITIES.sensor)) {
      next.runtime_entity = RUNTIME_PROPOSAL_ENTITIES.sensor;
    }
  }
  return normalizeRuntimeConfig(next);
}

function runtimeStubConfig(hass) {
  if (hasEntityState(hass, RUNTIME_PROPOSAL_ENTITIES.load)
      && hasEntityState(hass, RUNTIME_PROPOSAL_ENTITIES.soc)) {
    return runtimeWithProposals(hass, { mode: "calculated" });
  }
  return { mode: "disabled" };
}

function runtimeWatchEntities(runtime) {
  if (!runtime || !RUNTIME_MODES.includes(runtime.mode) || runtime.mode === "disabled") return [];
  if (runtime.mode === "sensor") return runtime.runtime_entity ? [runtime.runtime_entity] : [];
  return [runtime.load_entity, runtime.soc_entity].filter((entityId) => typeof entityId === "string" && entityId);
}

function runtimeWatchSignature(hass, runtime) {
  const states = (hass && hass.states) || {};
  return runtimeWatchEntities(runtime).map((entityId) => {
    const state = states[entityId];
    if (!state) return `${entityId}:missing`;
    const attrs = state.attributes || {};
    return [
      entityId,
      state.state,
      attrs.unit_of_measurement || "",
      attrs.device_class || "",
      attrs.state_class || "",
      state.last_reported || state.last_updated || state.last_changed || "",
    ].join(":");
  }).join("||");
}

function runtimeRequestPayload(runtime) {
  const payload = { type: RUNTIME_WS_TYPE, mode: runtime.mode };
  if (runtime.mode === "sensor") {
    if (runtime.runtime_entity) payload.runtime_entity = runtime.runtime_entity;
    return payload;
  }
  if (runtime.load_entity) payload.load_entity = runtime.load_entity;
  if (runtime.soc_entity) payload.soc_entity = runtime.soc_entity;
  if (Number.isFinite(runtime.capacity_kwh)) payload.capacity_kwh = runtime.capacity_kwh;
  if (Number.isFinite(runtime.min_soc)) payload.min_soc = runtime.min_soc;
  if (Number.isFinite(runtime.efficiency)) payload.efficiency = runtime.efficiency;
  return payload;
}

function runtimeDisabledData() {
  return {
    visible: false,
    disabled: true,
    available: false,
    status: "disabled",
    source: "none",
    mode: "disabled",
    seconds: null,
    estimate: false,
    validUntil: null,
  };
}

function runtimeLoadingData(mode) {
  return {
    visible: true,
    disabled: false,
    available: false,
    status: "loading",
    source: mode === "calculated" ? "estimate" : "runtime_entity",
    mode,
    seconds: null,
    estimate: mode === "calculated",
    validUntil: null,
  };
}

function runtimeDataFromBackend(result, requestedMode) {
  const mode = result && typeof result.mode === "string" && result.mode ? result.mode : requestedMode;
  if (!result || typeof result !== "object" || mode === "disabled" || result.status === "disabled") {
    return runtimeDisabledData();
  }
  const status = typeof result.status === "string" && result.status ? result.status : "unavailable";
  const source = typeof result.source === "string" && result.source
    ? result.source
    : (mode === "calculated" ? "estimate" : "runtime_entity");
  const estimate = result.estimate === true || source === "estimate";
  let seconds = numberOrNull(result.value);
  const available = status === "ok" && seconds !== null && seconds >= 0;
  seconds = available ? Math.round(seconds) : null;
  return {
    visible: true,
    disabled: false,
    available,
    status: available ? "ok" : status,
    source,
    mode,
    seconds,
    estimate,
    validUntil: numberOrNull(result.valid_until),
  };
}

function canonicalEntityId(role) {
  const parts = ROLE_KEYS[role];
  return `${parts[0]}.power_outages_${parts[1]}`;
}

function discoverEntities(hass, config) {
  const overrides = (config && config.entities) || {};
  const states = (hass && hass.states) || {};
  const registry = hass && hass.entities && typeof hass.entities === "object" ? Object.values(hass.entities) : [];
  const result = {};
  for (const role of Object.keys(ROLE_KEYS)) {
    const override = typeof overrides[role] === "string" ? overrides[role].trim() : "";
    if (override) {
      result[role] = { entityId: override, available: Boolean(states[override]), override: true };
      continue;
    }
    const [domain, key] = ROLE_KEYS[role];
    const canonical = canonicalEntityId(role);
    let found = Boolean(states[canonical]) ? canonical : "";
    if (!found) {
      const match = registry.find((entry) => entry
        && entry.platform === "power_outages"
        && typeof entry.entity_id === "string"
        && entry.entity_id.startsWith(`${domain}.`)
        && (entry.entity_id.endsWith(`_${key}`)
          || entry.translation_key === key
          || (typeof entry.unique_id === "string" && entry.unique_id.endsWith(`_${key}`))));
      if (match) found = match.entity_id;
    }
    result[role] = { entityId: found || canonical, available: Boolean(found && states[found]), override: false };
  }
  return result;
}

function stateOf(hass, entities, role) {
  const info = entities[role];
  const states = hass && hass.states ? hass.states : {};
  if (!info || !info.entityId) return null;
  return states[info.entityId] || null;
}

function numberFromState(state) {
  if (!state) return null;
  if (typeof state.state !== "string" && typeof state.state !== "number") return null;
  const raw = String(state.state).trim();
  if (!raw || raw === "unknown" || raw === "unavailable") return null;
  const value = Number(raw);
  return Number.isFinite(value) ? value : null;
}

function numberOrNull(value) {
  if (value === null || value === undefined || value === "") return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

function timestampStringFromState(state) {
  if (!state || typeof state.state !== "string") return null;
  const raw = state.state.trim();
  if (!raw || raw === "unknown" || raw === "unavailable") return null;
  return raw;
}

function readRuntime(hass, entities) {
  const state = stateOf(hass, entities, "battery_runtime");
  if (!state) {
    return { present: false, visible: true, disabled: false, available: false, status: "missing", source: "none", mode: "", seconds: null };
  }
  const attrs = state.attributes || {};
  const status = typeof attrs.status === "string" ? attrs.status : "";
  const mode = typeof attrs.mode === "string" ? attrs.mode : "";
  let source = typeof attrs.source === "string" ? attrs.source : "";
  if (!source) source = attrs.estimate === true ? "estimate" : "none";
  if (status === "disabled" || mode === "disabled" || attrs.enabled === false) {
    return { present: true, visible: false, disabled: true, available: false, status: "disabled", source: "none", mode: "disabled", seconds: null };
  }
  let seconds = numberFromState(state);
  const usable = seconds !== null && seconds >= 0
    && (status === "ok" || status === "")
    && !(attrs.estimate === true && status !== "ok");
  if (usable) {
    seconds = Math.round(seconds);
  } else {
    seconds = null;
  }
  return {
    present: true,
    visible: true,
    disabled: false,
    available: usable,
    status: usable ? "ok" : (status || "unavailable"),
    source: usable ? source : (source || "none"),
    mode,
    seconds,
  };
}

function readMonitorState(hass, config) {
  const entities = discoverEntities(hass, config);
  const found = Object.values(entities).some((info) => info.available);
  if (!found) return { found: false, entities };

  const powerSourceState = stateOf(hass, entities, "power_source");
  const psAttrs = powerSourceState && powerSourceState.attributes ? powerSourceState.attributes : {};
  const powerSourceRaw = powerSourceState && typeof powerSourceState.state === "string" ? powerSourceState.state : "";
  const sourceKnown = ["grid", "battery", "unknown"].includes(powerSourceRaw);
  const source = sourceKnown ? powerSourceRaw : "unknown";

  const historyState = stateOf(hass, entities, "history");
  const historyAvailable = Boolean(historyState && historyState.state !== "unavailable" && historyState.state !== "unknown");
  const hist = historyAvailable && historyState.attributes ? historyState.attributes : {};
  const rawEvents = Array.isArray(hist.events) ? hist.events : Array.isArray(hist.last_events) ? hist.last_events : [];

  const ongoingState = stateOf(hass, entities, "ongoing");
  const statusState = stateOf(hass, entities, "status");
  let ongoing = false;
  let ongoingKnown = false;
  if (ongoingState && (ongoingState.state === "on" || ongoingState.state === "off")) {
    ongoing = ongoingState.state === "on";
    ongoingKnown = true;
  } else if (statusState && (statusState.state === "ongoing" || statusState.state === "none")) {
    ongoing = statusState.state === "ongoing";
    ongoingKnown = true;
  } else if (typeof hist.ongoing === "boolean") {
    ongoing = hist.ongoing;
    ongoingKnown = true;
  }

  let currentSeconds = numberFromState(stateOf(hass, entities, "current_duration"));
  if (currentSeconds === null && ongoingState && ongoingState.attributes) {
    currentSeconds = numberOrNull(ongoingState.attributes.duration_seconds);
  }
  if (currentSeconds === null && ongoing) currentSeconds = numberOrNull(hist.ongoing_seconds);

  const lastStart = timestampStringFromState(stateOf(hass, entities, "last_start"))
    || (typeof hist.last_start === "string" ? hist.last_start : null);
  const lastEnd = timestampStringFromState(stateOf(hass, entities, "last_end"))
    || (typeof hist.last_end === "string" ? hist.last_end : null);
  let lastSeconds = numberFromState(stateOf(hass, entities, "last_duration"));
  if (lastSeconds === null) lastSeconds = numberOrNull(hist.last_seconds);
  let lastStatus = typeof hist.last_status_code === "string" ? hist.last_status_code : null;
  if (!lastStatus) {
    if (!lastStart) lastStatus = "none";
    else lastStatus = lastEnd ? "finished" : "ongoing";
  }

  const countTotalState = numberFromState(stateOf(hass, entities, "count_total"));
  const histTotal = numberOrNull(hist.total_events);
  const historyStateNumber = numberFromState(historyState);
  const totalEventsFromHistory = histTotal !== null ? histTotal : historyStateNumber;
  let totalCount = countTotalState;
  if (totalCount === null) totalCount = totalEventsFromHistory;
  let totalSeconds = numberFromState(stateOf(hass, entities, "time_total"));
  if (totalSeconds === null) totalSeconds = numberOrNull(hist.total_seconds);
  let avgSeconds = numberFromState(stateOf(hass, entities, "average_duration"));
  if (avgSeconds === null) avgSeconds = numberOrNull(hist.avg_seconds);
  let avgSample = null;
  const avgState = stateOf(hass, entities, "average_duration");
  if (avgState && avgState.attributes) avgSample = numberOrNull(avgState.attributes.sample_size);
  if (avgSample === null) avgSample = numberOrNull(hist.finished_count);

  const periods = {};
  const warnings = [];
  let uptimeError = null;
  let uptimePresent = false;
  for (const period of ["today", "month", "year"]) {
    const upState = stateOf(hass, entities, `uptime_${period}`);
    const countState = numberFromState(stateOf(hass, entities, `count_${period}`));
    const timeState = numberFromState(stateOf(hass, entities, `time_${period}`));
    const pct = numberFromState(upState);
    const upAttrs = upState && upState.attributes ? upState.attributes : {};
    if (upState) uptimePresent = true;
    const available = pct !== null;
    let outageSeconds = null;
    let count = countState;
    let pctText = "";
    let error = null;
    let periodWarnings = [];
    if (available) {
      pctText = typeof upAttrs.uptime_text === "string" ? upAttrs.uptime_text : "";
      outageSeconds = numberOrNull(upAttrs.outage_seconds);
      if (outageSeconds === null) outageSeconds = timeState;
      const attrCount = numberOrNull(upAttrs.count);
      if (attrCount !== null) count = attrCount;
    } else {
      error = typeof upAttrs.error === "string" && upAttrs.error ? upAttrs.error : null;
      outageSeconds = timeState;
    }
    if (Array.isArray(upAttrs.warnings)) {
      periodWarnings = upAttrs.warnings.filter((item) => typeof item === "string" && item.trim()).map((item) => item.trim());
    }
    for (const warning of periodWarnings) if (!warnings.includes(warning)) warnings.push(warning);
    if (error && !uptimeError) uptimeError = error;
    periods[period] = { available, pct, pctText, outageSeconds, count, error, warnings: periodWarnings };
  }

  return {
    found: true,
    entities,
    source,
    sourceKnown,
    psAttrs,
    ongoing,
    ongoingKnown,
    currentSeconds,
    lastStart,
    lastEnd,
    lastSeconds,
    lastStatus,
    totalCount,
    totalSeconds,
    avgSeconds,
    avgSample,
    periods,
    warnings,
    uptimeError,
    uptimePresent,
    historyAvailable,
    historyStatePresent: Boolean(historyState),
    events: rawEvents.filter((event) => event && typeof event === "object"),
    totalEventsFromHistory,
    runtime: readRuntime(hass, entities),
  };
}

function formatDuration(seconds, lang) {
  const total = Math.max(0, Math.floor(Number(seconds)));
  if (!Number.isFinite(total)) return "—";
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  if (lang === "pl") {
    let text = "";
    if (hours) text += `${hours} godz. `;
    if (minutes || hours) text += `${minutes} min `;
    return `${text}${secs} sek.`.trim();
  }
  const parts = [];
  if (hours) parts.push(`${hours} h`);
  if (minutes || hours) parts.push(`${minutes} min`);
  parts.push(`${secs} s`);
  return parts.join(" ");
}

function durationSeconds(value) {
  if (value === null || value === undefined || value === "") return null;
  const number = Number(value);
  if (!Number.isFinite(number) || number < 0) return null;
  return Math.round(number);
}

function formatHms(seconds) {
  const total = durationSeconds(seconds);
  if (total === null) return "—";
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  const pad = (value) => String(value).padStart(2, "0");
  return `${pad(hours)}:${pad(minutes)}:${pad(secs)}`;
}

function clockParts(seconds, lang) {
  const total = durationSeconds(seconds);
  if (total === null) return null;
  const s = STRINGS[lang] || STRINGS.en;
  const [hours, minutes, secs] = formatHms(total).split(":");
  return [
    { digits: hours, label: s.clock_h },
    { digits: minutes, label: s.clock_min },
    { digits: secs, label: s.clock_s },
  ];
}

function formatPercent(pct, lang) {
  const number = Number(pct);
  if (!Number.isFinite(number)) return "—";
  const fixed = number.toFixed(2);
  return `${lang === "pl" ? fixed.replace(".", ",") : fixed}%`;
}

function toDate(value) {
  if (value instanceof Date || Object.prototype.toString.call(value) === "[object Date]") {
    return Number.isNaN(value.getTime()) ? null : value;
  }
  if (typeof value === "number" && Number.isFinite(value)) {
    const date = new Date(value < 1e12 ? value * 1000 : value);
    return Number.isNaN(date.getTime()) ? null : date;
  }
  if (typeof value === "string" && value.trim()) {
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? null : date;
  }
  return null;
}

function formatDate(value, lang, timeZone) {
  const date = toDate(value);
  if (!date) return "";
  try {
    const options = { year: "numeric", month: "2-digit", day: "2-digit" };
    if (timeZone) options.timeZone = timeZone;
    return new Intl.DateTimeFormat(lang === "pl" ? "pl-PL" : "en-GB", options).format(date);
  } catch (error) {
    return date.toISOString().slice(0, 10);
  }
}

function formatClock(value, lang, timeZone) {
  const date = toDate(value);
  if (!date) return "";
  try {
    const options = { hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" };
    if (timeZone) options.timeZone = timeZone;
    return new Intl.DateTimeFormat(lang === "pl" ? "pl-PL" : "en-GB", options).format(date);
  } catch (error) {
    return date.toISOString().slice(11, 19);
  }
}

function formatDateTime(value, lang, timeZone) {
  const date = formatDate(value, lang, timeZone);
  const clock = formatClock(value, lang, timeZone);
  if (date && clock) return `${date}, ${clock}`;
  return date || clock || "";
}

function readTimeZone(hass) {
  if (hass && hass.config && typeof hass.config.time_zone === "string") return hass.config.time_zone;
  return undefined;
}

function calendarFor(now, timeZone) {
  const date = toDate(now) || new Date();
  try {
    const options = { year: "numeric", month: "numeric" };
    if (timeZone) options.timeZone = timeZone;
    const parts = new Intl.DateTimeFormat("en-US", options).formatToParts(date);
    const values = {};
    for (const part of parts) {
      if (part.type === "year" || part.type === "month") values[part.type] = Number(part.value);
    }
    if (Number.isFinite(values.year) && Number.isFinite(values.month)) {
      return { year: values.year, month: values.month };
    }
  } catch (error) {
    // Fall through to browser local calendar.
  }
  return { year: date.getFullYear(), month: date.getMonth() + 1 };
}

function periodLabel(key, lang, calendar) {
  const s = STRINGS[lang] || STRINGS.en;
  if (key === "today") return s.period_today;
  if (key === "month") {
    const name = Array.isArray(s.months) ? s.months[(calendar.month || 1) - 1] : "";
    return name ? name.charAt(0).toUpperCase() + name.slice(1) : "";
  }
  return String(calendar.year);
}

function formatOutageCount(count, lang) {
  if (count === null || count === undefined || count === "") return { number: "—", unit: "" };
  const number = Number(count);
  if (!Number.isFinite(number) || number < 0) return { number: "—", unit: "" };
  const value = Math.floor(number);
  const s = STRINGS[lang] || STRINGS.en;
  const forms = Array.isArray(s.outage_forms) && s.outage_forms.length ? s.outage_forms : STRINGS.en.outage_forms;
  let unit;
  if (lang === "pl") {
    const tens = value % 100;
    const last = value % 10;
    if (value === 1) unit = forms[0];
    else if (last >= 2 && last <= 4 && !(tens >= 12 && tens <= 14)) unit = forms[1];
    else unit = forms[2] || forms[forms.length - 1];
  } else {
    unit = value === 1 ? forms[0] : forms[forms.length - 1];
  }
  return { number: String(value), unit };
}

function buildViewModel(model, config, lang, timeZone, now, runtimeOverride) {
  const s = STRINGS[lang] || STRINGS.en;
  const title = config.title || s.card_title;
  const base = {
    found: Boolean(model.found),
    language: lang,
    title,
    compact: Boolean(config.compact),
  };
  if (!model.found) {
    return Object.assign(base, {
      noIntegration: { title: s.no_integration_title, hint: s.no_integration_hint },
      pill: null,
      source: null,
      status: null,
      runtime: null,
      stats: [],
      availability: { periods: [], notes: [] },
      history: { visible: false, rows: [], emptyText: "", moreText: "" },
    });
  }

  const sourceKey = ["grid", "battery"].includes(model.source) ? model.source : "unknown";
  const source = {
    key: sourceKey,
    label: s[`source_${sourceKey}`],
    sub: s[`source_${sourceKey}_sub`],
    icon: sourceKey === "grid" ? "grid" : sourceKey === "battery" ? "battery" : "help",
    active: sourceKey === "battery",
  };
  const pill = {
    label: s[`power_pill_${sourceKey}`],
    tone: sourceKey === "grid" ? "ok" : sourceKey === "battery" ? "battery" : "neutral",
  };

  let status;
  if (!model.ongoingKnown) {
    status = {
      key: "unknown",
      label: s.status_unknown,
      sub: s.data_unavailable,
      icon: "help",
      active: false,
    };
  } else if (model.ongoing) {
    const duration = model.currentSeconds !== null ? formatHms(model.currentSeconds) : null;
    status = {
      key: "ongoing",
      label: s.status_ongoing,
      sub: duration ? t(lang, "status_ongoing_sub", { duration }) : s.status_ongoing_confirming,
      icon: "plugOff",
      active: true,
    };
  } else {
    status = {
      key: "none",
      label: s.status_none,
      sub: s.status_none_sub,
      icon: "shield",
      active: false,
    };
  }

  let runtimeData;
  if (runtimeOverride !== undefined && runtimeOverride !== null) {
    runtimeData = runtimeOverride;
  } else if (config && config.runtime) {
    runtimeData = config.runtime.mode === "disabled"
      ? runtimeDisabledData()
      : runtimeLoadingData(config.runtime.mode);
  } else {
    runtimeData = model.runtime || { visible: true, available: false, status: "missing", source: "none", mode: "", seconds: null };
  }
  const runtimeEstimate = runtimeData.estimate === true || runtimeData.source === "estimate";
  let runtime;
  if (runtimeData.visible === false) {
    runtime = {
      visible: false,
      available: false,
      state: "disabled",
      source: "none",
      mode: "disabled",
      estimate: false,
      tag: "",
      parts: null,
      text: "—",
      message: "",
      seconds: null,
    };
  } else if (runtimeData.available) {
    runtime = {
      visible: true,
      available: true,
      state: "ok",
      source: runtimeData.source || "none",
      mode: runtimeData.mode || "",
      estimate: runtimeEstimate,
      tag: runtimeEstimate ? s.runtime_estimate_tag : "",
      parts: clockParts(runtimeData.seconds, lang),
      text: formatHms(runtimeData.seconds),
      message: "",
      seconds: runtimeData.seconds,
    };
  } else {
    const status = runtimeData.status || "unavailable";
    runtime = {
      visible: true,
      available: false,
      state: status,
      source: runtimeData.source || "none",
      mode: runtimeData.mode || "",
      estimate: runtimeEstimate,
      tag: "",
      parts: null,
      text: "—",
      message: status === "no_load"
        ? s.runtime_no_load
        : status === "not_configured"
          ? s.runtime_not_configured
          : s.runtime_no_data,
      seconds: null,
    };
  }

  const calendar = calendarFor(now, timeZone);
  const periods = ["today", "month", "year"].map((key) => {
    const data = model.periods[key] || {};
    const label = periodLabel(key, lang, calendar);
    if (!data.available) {
      const countPart = data.count !== null && data.count !== undefined
        ? `${t(lang, "period_count", { count: data.count })} · `
        : "";
      return {
        key,
        label,
        available: false,
        pctText: "—",
        tone: "neutral",
        summary: `${countPart}${s.availability_unavailable}`,
      };
    }
    const pct = Number(data.pct);
    const pctText = data.pctText || formatPercent(pct, lang);
    const tone = pct >= 99 ? "ok" : pct >= 95 ? "warn" : "bad";
    const count = data.count !== null && data.count !== undefined ? data.count : 0;
    const durationText = data.outageSeconds !== null && data.outageSeconds !== undefined
      ? formatDuration(data.outageSeconds, lang)
      : "—";
    return {
      key,
      label,
      available: true,
      pctText,
      tone,
      summary: t(lang, "period_summary", { count, duration: durationText }),
    };
  });

  const notes = [];
  if (model.uptimeError) notes.push(t(lang, "availability_error_prefix", { error: model.uptimeError }));
  for (const warning of model.warnings || []) {
    if (!notes.includes(warning)) notes.push(warning);
  }
  if (!model.uptimePresent && !model.uptimeError) notes.push(s.availability_unavailable);

  const lastDate = model.lastStart ? formatDate(model.lastStart, lang, timeZone) : "";
  const lastTime = model.lastStart ? formatClock(model.lastStart, lang, timeZone) : "";
  let lastSub = model.totalCount === 0 && model.lastStart === null ? s.no_outages : s.data_unavailable;
  if (model.lastStart) {
    const duration = model.lastSeconds !== null ? formatHms(model.lastSeconds) : null;
    if (model.lastStatus === "ongoing") {
      lastSub = duration ? t(lang, "status_ongoing_sub", { duration }) : s.status_ongoing_confirming;
    } else if (duration) {
      lastSub = duration;
    } else if (model.lastStatus === "finished") {
      lastSub = s.status_finished;
    } else {
      lastSub = s.data_unavailable;
    }
  }
  const totalCount = formatOutageCount(model.totalCount, lang);
  const stats = [
    {
      key: "last",
      label: s.stat_last,
      date: lastDate,
      time: lastTime,
      empty: !lastDate,
      sub: lastSub,
    },
    {
      key: "average",
      label: s.stat_average,
      parts: model.avgSeconds !== null ? clockParts(model.avgSeconds, lang) : null,
      text: model.avgSeconds !== null ? formatHms(model.avgSeconds) : "—",
      empty: model.avgSeconds === null,
      sub: model.avgSeconds === null ? s.data_unavailable : "",
    },
    {
      key: "total",
      label: s.stat_total,
      count: totalCount,
      totalText: model.totalSeconds !== null ? formatHms(model.totalSeconds) : "—",
      empty: model.totalCount === null,
      sub: model.totalCount === null ? s.data_unavailable : "",
    },
  ];

  const history = {
    visible: Boolean(config.show_history),
    rows: [],
    emptyText: model.historyAvailable ? s.history_empty : s.data_unavailable,
    moreText: "",
  };
  if (history.visible) {
    const rows = model.events.slice(0, config.history_limit).map((event, index) => {
      const ongoingRow = event.status === "ongoing" || (!event.end && event.status !== "finished");
      const startText = event.start
        ? formatDateTime(event.start, lang, timeZone) || String(event.start_local || "—")
        : String(event.start_local || "—");
      const stopText = ongoingRow
        ? s.ongoing_word
        : event.end
          ? formatDateTime(event.end, lang, timeZone) || String(event.end_local || "—")
          : String(event.end_local || "—");
      let seconds = numberOrNull(event.duration_seconds);
      if (ongoingRow && seconds === null && model.currentSeconds !== null) seconds = model.currentSeconds;
      const hasDuration = seconds !== null && seconds >= 0;
      return {
        key: event.id ? String(event.id) : `event-${index}`,
        start: startText,
        stop: stopText,
        parts: hasDuration ? clockParts(seconds, lang) : null,
        duration: hasDuration ? formatHms(seconds) : "—",
        statusLabel: ongoingRow ? s.status_ongoing_badge : s.status_finished,
        statusTone: ongoingRow ? "ongoing" : "finished",
        ongoing: ongoingRow,
      };
    });
    history.rows = rows;
    const total = model.totalEventsFromHistory !== null ? model.totalEventsFromHistory : model.totalCount;
    if (total !== null && total > rows.length) {
      history.moreText = t(lang, "history_more", { shown: rows.length, total });
    }
  }

  return Object.assign(base, {
    pill,
    source,
    status,
    runtime,
    stats,
    availability: { periods, notes },
    history,
  });
}

function iconSvg(name, className) {
  const body = ICONS[name] || ICONS.bolt;
  const cls = className ? ` class="${className}"` : "";
  return `<svg${cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${body}</svg>`;
}

function mdiIcon(name, className) {
  const body = MDI_ICONS[name];
  if (!body) return "";
  const cls = className ? ` class="${className}"` : "";
  return `<svg${cls} data-icon="${name}" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="${body}"/></svg>`;
}

function renderClock(parts, className, label) {
  if (!Array.isArray(parts) || parts.length !== 3) return "";
  const text = parts.map((part) => part.digits).join(":");
  const classes = className ? ` ${className}` : "";
  const aria = label || text;
  return `<span class="po-clock${classes}" role="img" aria-label="${escapeHtml(aria)}">`
    + `<span class="po-clock-part"><span class="po-clock-digits">${escapeHtml(parts[0].digits)}</span><span class="po-clock-label">${escapeHtml(parts[0].label)}</span></span>`
    + '<span class="po-clock-sep" aria-hidden="true">:</span>'
    + `<span class="po-clock-part"><span class="po-clock-digits">${escapeHtml(parts[1].digits)}</span><span class="po-clock-label">${escapeHtml(parts[1].label)}</span></span>`
    + '<span class="po-clock-sep" aria-hidden="true">:</span>'
    + `<span class="po-clock-part"><span class="po-clock-digits">${escapeHtml(parts[2].digits)}</span><span class="po-clock-label">${escapeHtml(parts[2].label)}</span></span>`
    + "</span>";
}

function renderMarkup(vm, config, historyExpanded = true) {
  void config;
  const s = STRINGS[vm.language] || STRINGS.en;
  const cardClass = `po-card${vm.compact ? " po-card--compact" : ""}`;
  if (!vm.found) {
    return `<ha-card class="${cardClass}"><div class="po-shell po-unavailable" role="status">`
      + `<span class="po-empty-icon">${iconSvg("help")}</span>`
      + `<h2 class="po-title">${escapeHtml(vm.title)}</h2>`
      + `<p class="po-empty-title">${escapeHtml(vm.noIntegration.title)}</p>`
      + `<p class="po-empty-hint">${escapeHtml(vm.noIntegration.hint)}</p>`
      + "</div></ha-card>";
  }

  const header = `<header class="po-head"><h2 class="po-title">${escapeHtml(vm.title)}</h2></header>`;
  const topRow = `<div class="po-top-row"><span class="po-pill po-pill--${vm.pill.tone}" data-role="grid-pill" data-tone="${vm.pill.tone}" role="status">`
    + `<span class="po-pill-dot" aria-hidden="true"></span><span class="po-pill-text">${escapeHtml(vm.pill.label)}</span></span></div>`;

  const hero = `<section class="po-hero" aria-label="${escapeHtml(s.hero_aria)}">`
    + `<article class="po-tile po-tile--source${vm.source.active ? " po-tile--active" : ""}" data-role="power-source" data-state="${vm.source.key}" data-active="${vm.source.active ? "true" : "false"}">`
    + `<span class="po-tile-head">${iconSvg(vm.source.icon, "po-tile-icon")}<span class="po-tile-name">${escapeHtml(s.source_label)}</span></span>`
    + `<strong class="po-tile-value">${escapeHtml(vm.source.label)}</strong>`
    + `<span class="po-tile-sub">${escapeHtml(vm.source.sub)}</span></article>`
    + `<article class="po-tile po-tile--status${vm.status.active ? " po-tile--active" : ""}" data-role="outage-status" data-state="${vm.status.key}" data-active="${vm.status.active ? "true" : "false"}">`
    + `<span class="po-tile-head">${iconSvg(vm.status.icon, "po-tile-icon")}<span class="po-tile-name">${escapeHtml(s.status_label)}</span></span>`
    + `<strong class="po-tile-value">${escapeHtml(vm.status.label)}</strong>`
    + `<span class="po-tile-sub">${escapeHtml(vm.status.sub)}</span></article>`
    + "</section>";

  const runtimeActive = vm.runtime.visible && vm.runtime.available;
  const runtimeHead = `<span class="po-tile-head">${iconSvg("timer", "po-tile-icon")}<span class="po-tile-name">${escapeHtml(s.runtime_label)}</span>`
    + (vm.runtime.tag ? `<span class="po-runtime-tag">${escapeHtml(vm.runtime.tag)}</span>` : "")
    + "</span>";
  const runtimeBody = runtimeActive
    ? renderClock(vm.runtime.parts, "po-runtime-clock", vm.runtime.text)
    : `<span class="po-runtime-empty">—</span><span class="po-runtime-message">${escapeHtml(vm.runtime.message)}</span>`;
  const runtime = vm.runtime.visible
    ? `<article class="po-tile po-runtime-tile${runtimeActive ? " po-tile--active" : ""}" data-role="battery-runtime" data-state="${escapeHtml(vm.runtime.state)}" data-active="${runtimeActive ? "true" : "false"}" data-source="${escapeHtml(vm.runtime.source)}" data-mode="${escapeHtml(vm.runtime.mode || "")}" data-estimate="${vm.runtime.estimate ? "true" : "false"}" aria-label="${escapeHtml(s.runtime_aria)}: ${escapeHtml(runtimeActive ? vm.runtime.text : vm.runtime.message)}">`
      + runtimeHead + runtimeBody + "</article>"
    : "";

  let history = "";
  if (vm.history.visible) {
    const events = vm.history.rows.map((row) => {
      const clock = row.parts
        ? renderClock(row.parts, "po-event-duration", row.duration)
        : '<span class="po-event-duration-empty">—</span>';
      return `<div class="po-event" role="listitem" data-event-id="${escapeHtml(row.key)}" data-state="${row.ongoing ? "ongoing" : "finished"}">`
        + '<div class="po-event-times">'
        + `<span class="po-event-key">${escapeHtml(s.col_start)}</span><span class="po-event-value po-event-start">${escapeHtml(row.start)}</span>`
        + `<span class="po-event-key">${escapeHtml(s.col_stop)}</span><span class="po-event-value po-event-stop">${escapeHtml(row.stop)}</span>`
        + "</div>"
        + `<div class="po-event-side">${clock}`
        + `<span class="po-badge po-badge--${row.statusTone}">${row.ongoing ? '<span class="po-badge-dot" aria-hidden="true"></span>' : ""}${escapeHtml(row.statusLabel)}</span>`
        + "</div></div>";
    }).join("");
    const body = vm.history.rows.length
      ? `<div class="po-event-list" role="list" aria-label="${escapeHtml(s.history_title)}">${events}</div>`
      : `<p class="po-empty">${escapeHtml(vm.history.emptyText)}</p>`;
    const expanded = historyExpanded !== false;
    const more = vm.history.moreText ? `<p class="po-more">${escapeHtml(vm.history.moreText)}</p>` : "";
    history = `<section class="po-section po-history" aria-labelledby="po-history-title">`
      + `<div class="po-panel" data-expanded="${expanded ? "true" : "false"}">`
      + '<h3 class="po-panel-heading"><button type="button" class="po-panel-head po-history-toggle" data-action="toggle-history" aria-expanded="'
      + (expanded ? "true" : "false") + '" aria-controls="po-history-body">'
      + `<span class="po-history-icon">${mdiIcon("mdi:history", "po-history-icon-svg")}</span>`
      + `<span class="po-panel-title" id="po-history-title">${escapeHtml(s.history_title)}</span>`
      + `<span class="po-history-chevron">${mdiIcon("mdi:chevron-down", "po-history-chevron-svg")}</span>`
      + "</button></h3>"
      + `<div class="po-terminal" id="po-history-body" role="region" aria-labelledby="po-history-title"${expanded ? "" : " hidden"}>${body}${more}</div>`
      + "</div>"
      + "</section>";
  }

  const periods = `<section class="po-section po-availability-section" aria-labelledby="po-availability-title">`
    + `<h3 class="po-section-title" id="po-availability-title">${escapeHtml(s.availability_title)}</h3>`
    + `<div class="po-availability">${vm.availability.periods.map((period) => `<article class="po-period" data-period="${escapeHtml(period.key)}" data-tone="${period.tone}" data-state="${period.available ? "ok" : "unavailable"}">`
      + `<span class="po-tile-head"><span class="po-tile-name">${escapeHtml(period.label)}</span></span>`
      + `<span class="po-period-reading"><span class="po-period-value">${escapeHtml(period.pctText)}</span></span>`
      + `<span class="po-period-summary"><span class="po-status-dot" aria-hidden="true"></span><span class="po-period-summary-text">${escapeHtml(period.summary)}</span></span>`
      + "</article>").join("")}</div>`
    + (vm.availability.notes.length
      ? `<ul class="po-notes" role="status">${vm.availability.notes.map((note) => `<li>${iconSvg("alert", "po-note-icon")}<span>${escapeHtml(note)}</span></li>`).join("")}</ul>`
      : "")
    + "</section>";

  const statTiles = vm.stats.map((stat) => {
    if (stat.key === "last") {
      const value = stat.empty
        ? `<span class="po-stat-empty">—</span>`
        : `<span class="po-stat-date">${escapeHtml(stat.date)}</span><span class="po-stat-time">${escapeHtml(stat.time)}</span>`;
      return `<article class="po-stat po-stat--last" data-stat="last" data-state="${stat.empty ? "empty" : "ok"}">`
        + `<span class="po-tile-head"><span class="po-tile-name">${escapeHtml(stat.label)}</span></span>`
        + `<span class="po-stat-reading po-stat-reading--last">${value}</span>`
        + (stat.sub ? `<span class="po-stat-sub">${escapeHtml(stat.sub)}</span>` : "")
        + "</article>";
    }
    if (stat.key === "average") {
      const value = stat.parts
        ? renderClock(stat.parts, "po-stat-clock", stat.text)
        : `<span class="po-stat-empty">—</span><span class="po-stat-sub">${escapeHtml(stat.sub)}</span>`;
      return `<article class="po-stat po-stat--average" data-stat="average" data-state="${stat.empty ? "empty" : "ok"}">`
        + `<span class="po-tile-head"><span class="po-tile-name">${escapeHtml(stat.label)}</span></span>`
        + `<span class="po-stat-reading">${value}</span>`
        + "</article>";
    }
    const reading = stat.count.number !== "—"
      ? `<span class="po-stat-number">${escapeHtml(stat.count.number)}</span><span class="po-stat-unit">${escapeHtml(stat.count.unit)}</span>`
      : `<span class="po-stat-empty">—</span>`;
    const time = stat.empty
      ? `<span class="po-stat-sub">${escapeHtml(stat.sub)}</span>`
      : `<span class="po-stat-total-time">${escapeHtml(stat.totalText)}</span>`;
    return `<article class="po-stat po-stat--total" data-stat="total" data-state="${stat.empty ? "empty" : "ok"}">`
      + `<span class="po-tile-head"><span class="po-tile-name">${escapeHtml(stat.label)}</span></span>`
      + `<span class="po-stat-reading po-stat-reading--total">${reading}</span>`
      + time
      + "</article>";
  }).join("");
  const stats = `<section class="po-section po-stats-section" aria-labelledby="po-stats-title">`
    + `<h3 class="po-section-title" id="po-stats-title">${escapeHtml(s.stats_title)}</h3>`
    + `<div class="po-stats">${statTiles}</div>`
    + "</section>";

  return `<ha-card class="${cardClass}"><div class="po-shell" data-card-version="${CARD_VERSION}">${header}${topRow}${hero}${runtime}<div class="po-content">${history}${periods}${stats}</div></div></ha-card>`;
}

function stateSignature(hass, config, lang) {
  const entities = discoverEntities(hass, config);
  const states = (hass && hass.states) || {};
  return `${lang}|${Object.values(entities).map((info) => {
    const state = info.available ? states[info.entityId] : null;
    if (!state) return `${info.entityId}:missing`;
    let attrs = "";
    try { attrs = JSON.stringify(state.attributes || {}); } catch (error) { attrs = ""; }
    return `${info.entityId}:${state.state}:${state.last_updated || state.last_changed || ""}:${attrs}`;
  }).join("||")}`;
}

class PowerOutagesCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = null;
    this._hass = null;
    this._signature = "";
    this._rendered = false;
    this._viewModel = null;
    this._historyExpanded = true;
    this._isConnected = false;
    this._runtimeResult = null;
    this._runtimeResultKey = "";
    this._runtimeInputKey = "";
    this._runtimeDebounceTimer = null;
    this._runtimeExpiryTimer = null;
    this._runtimeRequestSeq = 0;
  }

  static get version() {
    return CARD_VERSION;
  }

  static getStubConfig(hass) {
    return {
      type: `custom:${CARD_TYPE}`,
      title: "",
      language: "auto",
      show_history: true,
      history_limit: 5,
      compact: false,
      runtime: runtimeStubConfig(hass),
    };
  }

  static getConfigElement() {
    return document.createElement(EDITOR_TYPE);
  }

  setConfig(config) {
    const next = normalizeConfig(config);
    const previousRuntime = this._config ? JSON.stringify(this._config.runtime) : "";
    const nextRuntime = JSON.stringify(next.runtime);
    this._config = next;
    this._signature = "";
    if (previousRuntime !== nextRuntime) {
      this._runtimeResult = null;
      this._runtimeResultKey = "";
      this._runtimeInputKey = "";
      this._clearRuntimeTimers();
      this._runtimeRequestSeq += 1;
    }
    if (this._hass) {
      this._render();
      if (this._isConnected) this._syncRuntime();
    }
  }

  getConfig() {
    if (!this._config) return null;
    return exportCardConfig(this._config);
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._config || !hass) return;
    this._render();
    if (this._isConnected) this._syncRuntime();
  }

  get hass() {
    return this._hass;
  }

  connectedCallback() {
    this._isConnected = true;
    if (this._config && this._hass) {
      this._render();
      this._runtimeInputKey = "";
      this._syncRuntime();
    }
  }

  disconnectedCallback() {
    this._isConnected = false;
    this._clearRuntimeTimers();
    this._runtimeRequestSeq += 1;
    this._runtimeInputKey = "";
  }

  _clearExpiryTimer() {
    if (this._runtimeExpiryTimer !== null) {
      clearTimeout(this._runtimeExpiryTimer);
      this._runtimeExpiryTimer = null;
    }
  }

  _clearRuntimeTimers() {
    if (this._runtimeDebounceTimer !== null) {
      clearTimeout(this._runtimeDebounceTimer);
      this._runtimeDebounceTimer = null;
    }
    this._clearExpiryTimer();
  }

  _runtimeDataForRender() {
    const runtime = this._config && this._config.runtime;
    if (!runtime) return null;
    if (runtime.mode === "disabled") return runtimeDisabledData();
    const key = JSON.stringify(runtime);
    if (this._runtimeResult && this._runtimeResultKey === key) {
      return runtimeDataFromBackend(this._runtimeResult, runtime.mode);
    }
    return runtimeLoadingData(runtime.mode);
  }

  _syncRuntime() {
    if (!this._isConnected || !this._config || !this._hass) return;
    const runtime = this._config.runtime;
    if (!runtime || runtime.mode === "disabled") {
      this._clearRuntimeTimers();
      this._runtimeRequestSeq += 1;
      this._runtimeInputKey = "";
      return;
    }
    const key = `${JSON.stringify(runtime)}|${runtimeWatchSignature(this._hass, runtime)}`;
    if (key === this._runtimeInputKey) return;
    this._runtimeInputKey = key;
    this._scheduleRuntimeEvaluation(RUNTIME_DEBOUNCE_MS);
  }

  _scheduleRuntimeEvaluation(delay = RUNTIME_DEBOUNCE_MS) {
    this._clearRuntimeTimers();
    if (!this._isConnected || !this._config || !this._hass) return;
    const runtime = this._config.runtime;
    if (!runtime || runtime.mode === "disabled") return;
    const seq = ++this._runtimeRequestSeq;
    this._runtimeDebounceTimer = setTimeout(() => {
      this._runtimeDebounceTimer = null;
      if (seq !== this._runtimeRequestSeq) return;
      this._requestRuntime(seq);
    }, Math.max(0, delay));
  }

  _requestRuntime(seq) {
    if (!this._isConnected || !this._hass || !this._config) return;
    const runtime = this._config.runtime;
    if (!runtime || runtime.mode === "disabled") return;
    const hass = this._hass;
    if (typeof hass.callWS !== "function") {
      this._applyRuntimeResult(seq, null);
      return;
    }
    let promise;
    try {
      promise = hass.callWS(runtimeRequestPayload(runtime));
    } catch (error) {
      this._applyRuntimeResult(seq, null);
      return;
    }
    Promise.resolve(promise).then(
      (result) => this._applyRuntimeResult(seq, result),
      () => this._applyRuntimeResult(seq, null),
    );
  }

  _applyRuntimeResult(seq, result) {
    if (!this._isConnected || seq !== this._runtimeRequestSeq || !this._config || !this._hass) return;
    const runtime = this._config.runtime;
    if (!runtime || runtime.mode === "disabled") return;
    const payload = result && typeof result === "object"
      ? result
      : {
        mode: runtime.mode,
        enabled: true,
        status: "communication_error",
        value: null,
        source: runtime.mode === "calculated" ? "estimate" : "runtime_entity",
        estimate: runtime.mode === "calculated",
        valid_until: null,
      };
    this._runtimeResult = payload;
    this._runtimeResultKey = JSON.stringify(runtime);
    this._clearExpiryTimer();
    this._scheduleRuntimeExpiry(payload);
    this._signature = "";
    this._render();
  }

  _scheduleRuntimeExpiry(result) {
    const validUntil = numberOrNull(result && result.valid_until);
    if (validUntil === null) return;
    const delayMs = Math.max(0, validUntil * 1000 - Date.now()) + RUNTIME_EXPIRY_MARGIN_MS;
    if (!Number.isFinite(delayMs) || delayMs > 2147483647) return;
    this._runtimeExpiryTimer = setTimeout(() => {
      this._runtimeExpiryTimer = null;
      if (!this._isConnected) return;
      this._scheduleRuntimeEvaluation(0);
    }, delayMs);
  }

  getCardSize() {
    if (!this._viewModel || !this._viewModel.found) return 6;
    let rows = 0;
    if (this._viewModel.history.visible && this._historyExpanded) {
      rows = this._viewModel.history.rows.length;
    }
    return Math.max(8, 10 + Math.ceil(rows * 1.4));
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, min_rows: 4 };
  }

  _render() {
    if (!this._config || !this._hass || !this.shadowRoot) return;
    const lang = resolveLanguage(this._config, this._hass);
    const signature = stateSignature(this._hass, this._config, lang);
    if (signature === this._signature && this._rendered) return;
    this._signature = signature;
    const model = readMonitorState(this._hass, this._config);
    this._viewModel = buildViewModel(
      model,
      this._config,
      lang,
      readTimeZone(this._hass),
      new Date(),
      this._runtimeDataForRender(),
    );
    this.shadowRoot.innerHTML = `<style>${STYLE}</style>${renderMarkup(this._viewModel, this._config, this._historyExpanded)}`;
    const toggle = this.shadowRoot.querySelector("[data-action='toggle-history']");
    if (toggle) toggle.addEventListener("click", () => this._toggleHistory());
    this._rendered = true;
  }

  _toggleHistory() {
    const next = !this._historyExpanded;
    this._historyExpanded = next;
    const panel = this.shadowRoot.querySelector(".po-panel");
    const toggle = this.shadowRoot.querySelector("[data-action='toggle-history']");
    const body = this.shadowRoot.querySelector("#po-history-body");
    if (panel) panel.setAttribute("data-expanded", next ? "true" : "false");
    if (toggle) toggle.setAttribute("aria-expanded", next ? "true" : "false");
    if (body) body.hidden = !next;
  }
}

class PowerOutagesCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = null;
    this._hass = null;
    this._rendered = false;
    this._editorRuntime = null;
  }

  setConfig(config) {
    this._config = normalizeConfig(config);
    this._rendered = false;
    this._render();
  }

  getConfig() {
    return this._config ? exportCardConfig(this._config) : null;
  }

  set hass(hass) {
    const hadHass = Boolean(this._hass);
    this._hass = hass;
    if (!this._rendered || !hadHass) {
      this._rendered = false;
      this._render();
      return;
    }
    for (const picker of this.shadowRoot.querySelectorAll("ha-entity-picker[data-runtime-field]")) {
      picker.hass = hass;
    }
  }

  get hass() {
    return this._hass;
  }

  connectedCallback() {
    if (this._config && !this._rendered) this._render();
  }

  _effectiveRuntime() {
    if (!this._config) return null;
    if (this._config.runtime) return Object.assign({}, this._config.runtime);
    // Backward-compatible cards without a runtime section display the existing
    // integration runtime sensor. The editor shows that effective mode until
    // the user explicitly changes the runtime configuration.
    return { mode: "sensor", runtime_entity: LEGACY_RUNTIME_ENTITY };
  }

  _hasHaEntityPicker() {
    return typeof customElements !== "undefined"
      && Boolean(customElements)
      && typeof customElements.get === "function"
      && Boolean(customElements.get("ha-entity-picker"));
  }

  _entityOptions(field) {
    const s = STRINGS[resolveLanguage(this._config, this._hass)] || STRINGS.en;
    const selected = this._editorRuntime && this._editorRuntime[field] ? this._editorRuntime[field] : "";
    const states = (this._hass && this._hass.states) || {};
    const entries = [];
    for (const [entityId, state] of Object.entries(states)) {
      if (!entityId.startsWith("sensor.")) continue;
      const attrs = (state && state.attributes) || {};
      const friendly = typeof attrs.friendly_name === "string" && attrs.friendly_name.trim()
        ? attrs.friendly_name.trim()
        : entityId;
      entries.push([entityId, friendly]);
    }
    entries.sort((a, b) => a[1].localeCompare(b[1]) || a[0].localeCompare(b[0]));
    const seen = new Set(entries.map(([entityId]) => entityId));
    if (selected && !seen.has(selected)) entries.unshift([selected, selected]);
    let html = `<option value="">${escapeHtml(s.editor_runtime_select_entity)}</option>`;
    for (const [entityId, label] of entries) {
      const text = label === entityId ? entityId : `${label} (${entityId})`;
      html += `<option value="${escapeHtml(entityId)}"${entityId === selected ? " selected" : ""}>${escapeHtml(text)}</option>`;
    }
    return html;
  }

  _entityField(field, label, hint, lang) {
    const s = STRINGS[lang] || STRINGS.en;
    const value = this._editorRuntime && this._editorRuntime[field] ? this._editorRuntime[field] : "";
    const id = `po-runtime-${field}`;
    if (this._hasHaEntityPicker()) {
      return `<div class="po-field po-runtime-field" data-field-wrap="${field}">`
        + `<ha-entity-picker id="${id}" data-runtime-field="${field}" data-runtime-kind="entity"></ha-entity-picker>`
        + `<span class="po-field-help">${escapeHtml(hint)}</span></div>`;
    }
    return `<label class="po-field po-runtime-field" data-field-wrap="${field}">`
      + `<span class="po-field-label">${escapeHtml(label)}</span>`
      + `<select id="${id}" data-runtime-field="${field}" data-runtime-kind="entity">${this._entityOptions(field)}</select>`
      + `<span class="po-field-help">${escapeHtml(hint)}</span></label>`;
  }

  _numberField(field, label, hint) {
    const range = RUNTIME_NUMBER_RANGES[field];
    const value = this._editorRuntime && Number.isFinite(this._editorRuntime[field])
      ? String(this._editorRuntime[field])
      : "";
    const placeholder = String(RUNTIME_PROPOSAL_NUMBERS[field]);
    return `<label class="po-field po-runtime-field" data-field-wrap="${field}">`
      + `<span class="po-field-label">${escapeHtml(label)}</span>`
      + `<input type="number" id="po-runtime-${field}" data-runtime-field="${field}" data-runtime-kind="number" min="${range.min}" max="${range.max}" step="${range.step}" value="${escapeHtml(value)}" placeholder="${escapeHtml(placeholder)}" inputmode="decimal">`
      + `<span class="po-field-help">${escapeHtml(hint)}</span></label>`;
  }

  _runtimeFieldsMarkup(lang) {
    const s = STRINGS[lang] || STRINGS.en;
    const runtime = this._editorRuntime || { mode: "disabled" };
    if (runtime.mode === "sensor") {
      return this._entityField(
        "runtime_entity",
        s.editor_runtime_entity_label,
        s.editor_runtime_entity_hint,
        lang,
      );
    }
    if (runtime.mode === "calculated") {
      return `<p class="po-field-help po-runtime-calculated-hint">${escapeHtml(s.editor_runtime_calculated_hint)}</p>`
        + `<div class="po-runtime-calculated" data-runtime-group="calculated">`
        + this._entityField("load_entity", s.editor_runtime_load_label, s.editor_runtime_load_hint, lang)
        + this._entityField("soc_entity", s.editor_runtime_soc_label, s.editor_runtime_soc_hint, lang)
        + this._numberField("capacity_kwh", s.editor_runtime_capacity_label, s.editor_runtime_capacity_hint)
        + this._numberField("min_soc", s.editor_runtime_min_soc_label, s.editor_runtime_min_soc_hint)
        + this._numberField("efficiency", s.editor_runtime_efficiency_label, s.editor_runtime_efficiency_hint)
        + "</div>";
    }
    return `<p class="po-field-help po-runtime-disabled">${escapeHtml(s.editor_runtime_disabled_hint)}</p>`;
  }

  _render() {
    if (!this._config || !this.shadowRoot) return;
    const lang = resolveLanguage(this._config, this._hass);
    const s = STRINGS[lang] || STRINGS.en;
    const cfg = this._config;
    this._editorRuntime = this._effectiveRuntime();
    const titleValue = escapeHtml(cfg.title || "");
    const options = ["auto", "pl", "en"].map((value) => {
      const label = value === "auto" ? s.editor_language_auto : value.toUpperCase();
      return `<option value="${value}"${cfg.language === value ? " selected" : ""}>${escapeHtml(label)}</option>`;
    }).join("");
    const runtimeModeOptions = [
      ["sensor", s.editor_runtime_mode_sensor],
      ["calculated", s.editor_runtime_mode_calculated],
      ["disabled", s.editor_runtime_mode_disabled],
    ].map(([value, label]) => `<option value="${value}"${this._editorRuntime.mode === value ? " selected" : ""}>${escapeHtml(label)}</option>`).join("");
    this.shadowRoot.innerHTML = `<style>${STYLE}</style><div class="po-editor" data-lang="${lang}">`
      + `<h3 class="po-editor-title">${escapeHtml(s.editor_title)}</h3>`
      + `<label class="po-field"><span>${escapeHtml(s.editor_title_label)}</span>`
      + `<input type="text" data-key="title" value="${titleValue}" placeholder="${escapeHtml(s.editor_title_placeholder)}"></label>`
      + `<label class="po-field"><span>${escapeHtml(s.editor_language)}</span><select data-key="language">${options}</select></label>`
      + `<label class="po-field"><span>${escapeHtml(s.editor_history_limit)}</span>`
      + `<input type="number" data-key="history_limit" min="1" max="25" step="1" value="${cfg.history_limit}"></label>`
      + `<label class="po-field po-field--check"><input type="checkbox" data-key="show_history"${cfg.show_history ? " checked" : ""}><span>${escapeHtml(s.editor_show_history)}</span></label>`
      + `<label class="po-field po-field--check"><input type="checkbox" data-key="compact"${cfg.compact ? " checked" : ""}><span>${escapeHtml(s.editor_compact)}</span></label>`
      + `<section class="po-editor-section po-runtime-section" data-section="runtime" aria-labelledby="po-runtime-heading">`
      + `<h4 class="po-editor-section-title" id="po-runtime-heading">${escapeHtml(s.editor_runtime_section)}</h4>`
      + `<label class="po-field po-runtime-field" data-field-wrap="mode"><span class="po-field-label">${escapeHtml(s.editor_runtime_mode)}</span>`
      + `<select id="po-runtime-mode" data-runtime-field="mode" data-runtime-kind="mode" aria-describedby="po-runtime-mode-help">${runtimeModeOptions}</select>`
      + `<span class="po-field-help" id="po-runtime-mode-help">${escapeHtml(s.editor_runtime_mode_hint)}</span></label>`
      + `<div class="po-runtime-fields" data-runtime-fields>${this._runtimeFieldsMarkup(lang)}</div>`
      + "</section>"
      + `<p class="po-editor-note">${escapeHtml(s.editor_note)}</p>`
      + "</div>";
    for (const element of this.shadowRoot.querySelectorAll("[data-key]")) {
      element.addEventListener("change", (event) => this._onChange(event));
    }
    const modeSelect = this.shadowRoot.querySelector('[data-runtime-field="mode"]');
    if (modeSelect) modeSelect.addEventListener("change", (event) => this._onRuntimeModeChange(event));
    for (const element of this.shadowRoot.querySelectorAll("[data-runtime-kind='entity']")) {
      if (element.tagName && element.tagName.toLowerCase() === "select") {
        element.addEventListener("change", (event) => {
          this._onRuntimeEntityValue(element.dataset.runtimeField, event.currentTarget ? event.currentTarget.value : element.value);
        });
      }
    }
    for (const element of this.shadowRoot.querySelectorAll("ha-entity-picker[data-runtime-field]")) {
      const field = element.dataset.runtimeField;
      const labelMap = {
        runtime_entity: s.editor_runtime_entity_label,
        load_entity: s.editor_runtime_load_label,
        soc_entity: s.editor_runtime_soc_label,
      };
      element.hass = this._hass;
      element.value = this._editorRuntime && this._editorRuntime[field] ? this._editorRuntime[field] : "";
      element.includeDomains = ["sensor"];
      element.label = labelMap[field] || field;
      element.addEventListener("value-changed", (event) => {
        const value = event && event.detail && typeof event.detail.value === "string"
          ? event.detail.value
          : element.value;
        this._onRuntimeEntityValue(field, value);
      });
    }
    for (const element of this.shadowRoot.querySelectorAll("[data-runtime-kind='number']")) {
      element.addEventListener("change", (event) => this._onRuntimeNumberChange(event));
    }
    this._rendered = true;
  }

  _emitConfigChanged() {
    if (!this._config) return;
    this.dispatchEvent(new CustomEvent("config-changed", {
      detail: { config: exportCardConfig(this._config) },
      bubbles: true,
      composed: true,
    }));
  }

  _commitRuntime(runtime, rerender) {
    if (!this._config) return;
    try {
      this._config = normalizeConfig(Object.assign({}, this._config, { runtime }));
    } catch (error) {
      return;
    }
    this._editorRuntime = this._config.runtime ? Object.assign({}, this._config.runtime) : this._effectiveRuntime();
    if (rerender) {
      this._rendered = false;
      this._render();
    }
    this._emitConfigChanged();
  }

  _onRuntimeModeChange(event) {
    if (!this._config || !this._editorRuntime) return;
    const target = event && event.currentTarget ? event.currentTarget : event && event.target;
    const mode = target && typeof target.value === "string" ? target.value : "";
    if (!RUNTIME_MODES.includes(mode)) return;
    const next = runtimeWithProposals(this._hass, Object.assign({}, this._editorRuntime, { mode }));
    this._commitRuntime(next, true);
  }

  _onRuntimeEntityValue(field, rawValue) {
    if (!this._config || !this._editorRuntime || this._editorRuntime.mode === "disabled") return;
    if (!["runtime_entity", "load_entity", "soc_entity"].includes(field)) return;
    const next = Object.assign({}, this._editorRuntime);
    const value = typeof rawValue === "string" ? rawValue.trim() : "";
    if (value) next[field] = value;
    else delete next[field];
    this._commitRuntime(next, false);
  }

  _onRuntimeNumberChange(event) {
    if (!this._config || !this._editorRuntime || this._editorRuntime.mode !== "calculated") return;
    const target = event && event.currentTarget ? event.currentTarget : event && event.target;
    const field = target && target.dataset ? target.dataset.runtimeField : "";
    const range = RUNTIME_NUMBER_RANGES[field];
    if (!range) return;
    const s = STRINGS[resolveLanguage(this._config, this._hass)] || STRINGS.en;
    const raw = target.value === null || target.value === undefined ? "" : String(target.value).trim();
    const next = Object.assign({}, this._editorRuntime);
    if (raw === "") {
      if (target.setCustomValidity) target.setCustomValidity("");
      delete next[field];
      this._commitRuntime(next, false);
      return;
    }
    const value = Number(raw);
    if (!Number.isFinite(value) || value < range.min || value > range.max) {
      if (target.setCustomValidity) target.setCustomValidity(s.editor_runtime_invalid_number);
      if (typeof target.reportValidity === "function") target.reportValidity();
      return;
    }
    if (target.setCustomValidity) target.setCustomValidity("");
    next[field] = value;
    this._commitRuntime(next, false);
  }

  _onChange(event) {
    const target = event.currentTarget;
    const key = target && target.dataset ? target.dataset.key : "";
    if (!key || !this._config) return;
    let value;
    if (target.type === "checkbox") value = target.checked;
    else if (target.type === "number") value = clampInt(target.value, 1, 25, this._config.history_limit);
    else value = target.value;
    const next = Object.assign({}, this._config, { [key]: value });
    try {
      this._config = normalizeConfig(next);
    } catch (error) {
      return;
    }
    this._emitConfigChanged();
  }
}

const INTERNALS = {
  VERSION: CARD_VERSION,
  CARD_TYPE,
  EDITOR_TYPE,
  ROLE_KEYS,
  STRINGS,
  ICONS,
  MDI_ICONS,
  RUNTIME_MODES,
  LEGACY_RUNTIME_ENTITY,
  RUNTIME_WS_TYPE,
  RUNTIME_PROPOSAL_ENTITIES,
  RUNTIME_PROPOSAL_NUMBERS,
  RUNTIME_NUMBER_RANGES,
  mdiIcon,
  normalizeLanguage,
  resolveLanguage,
  t,
  escapeHtml,
  clampInt,
  normalizeConfig,
  normalizeRuntimeConfig,
  exportCardConfig,
  runtimeWithProposals,
  runtimeStubConfig,
  runtimeWatchEntities,
  runtimeWatchSignature,
  runtimeRequestPayload,
  runtimeDataFromBackend,
  runtimeDisabledData,
  runtimeLoadingData,
  canonicalEntityId,
  discoverEntities,
  readMonitorState,
  readRuntime,
  readTimeZone,
  formatDuration,
  formatPercent,
  formatHms,
  clockParts,
  formatDate,
  formatDateTime,
  formatClock,
  formatOutageCount,
  calendarFor,
  periodLabel,
  buildViewModel,
  renderMarkup,
  stateSignature,
  PowerOutagesCard,
  PowerOutagesCardEditor,
};

if (typeof globalThis !== "undefined") {
  globalThis.PowerOutagesCardInternals = INTERNALS;
}
if (typeof window !== "undefined" && window) {
  window.customCards = window.customCards || [];
  if (!window.customCards.some((entry) => entry && entry.type === CARD_TYPE)) {
    window.customCards.push({
      type: CARD_TYPE,
      name: "Power Outages Card",
      description: "Outage history, supply availability and battery hold-up time for the Power Outages integration",
      preview: true,
    });
  }
}
if (typeof customElements !== "undefined" && customElements) {
  if (!customElements.get(CARD_TYPE)) customElements.define(CARD_TYPE, PowerOutagesCard);
  if (!customElements.get(EDITOR_TYPE)) customElements.define(EDITOR_TYPE, PowerOutagesCardEditor);
}
