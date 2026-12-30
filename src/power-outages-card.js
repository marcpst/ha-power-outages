/* Power Outages Card — dedicated read-only Lovelace card for the Power Outages integration.
 * Visual layer follows Halcyon tokens when a theme provides them and keeps complete
 * Home Assistant / local fallbacks. No runtime dependencies, network calls or service calls. */
const CARD_VERSION = "1.1.0";
const CARD_TYPE = "power-outages-card";
const EDITOR_TYPE = "power-outages-card-editor";
const STYLE = "__PO_STYLES__";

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
  history: ["sensor", "history"],
  ongoing: ["binary_sensor", "ongoing"],
  backup_power: ["binary_sensor", "backup_power"],
  grid_available: ["binary_sensor", "grid_available"],
};

const STRINGS = {
  en: {
    card_title: "Power outages",
    subtitle: "Outage history and supply availability",
    source_label: "Power source",
    source_grid: "Grid",
    source_battery: "Battery",
    source_unknown: "Unknown",
    source_grid_sub: "Mains power available",
    source_battery_sub: "Running from backup power",
    source_unknown_sub: "Power source cannot be determined",
    grid_status_label: "Grid availability",
    grid_status_available: "Available",
    grid_status_unavailable: "No mains power",
    grid_status_unknown: "Unknown",
    backup_status_label: "Backup power",
    backup_status_active: "Active",
    backup_status_inactive: "Inactive",
    backup_status_unknown: "Unknown",
    backup_status_not_configured: "Not configured",
    status_strip_aria: "Grid and backup power status",
    status_label: "Outage status",
    status_none: "No outage",
    status_ongoing: "Ongoing",
    status_unknown: "Unavailable",
    status_none_sub: "No active outage event",
    status_ongoing_sub: "Duration: {duration}",
    status_ongoing_confirming: "Outage confirmation in progress",
    stats_title: "Outage statistics",
    last_outage: "Last outage",
    avg_outage: "Average outage duration",
    total_outages: "Total outages",
    finished_basis: "Based on {count} finished outages",
    no_finished: "No finished outages",
    no_outages: "No recorded outages",
    total_time_sub: "Total time: {duration}",
    availability_title: "Supply availability",
    period_today: "Today",
    period_month: "This month",
    period_year: "This year",
    period_uptime: "Uptime",
    period_summary: "Outages: {count} · {duration}",
    period_count: "Outages: {count}",
    availability_unavailable: "Unavailable",
    availability_error_prefix: "Availability data unavailable: {error}",
    history_title: "Recent outages",
    col_start: "Start",
    col_end: "End",
    col_duration: "Duration",
    col_status: "Status",
    history_empty: "No recorded outages",
    history_more: "Showing latest {shown} of {total} events",
    status_finished: "Finished",
    status_ongoing_badge: "Ongoing",
    ongoing_word: "Ongoing",
    data_unavailable: "Data unavailable",
    no_integration_title: "Power Outages entities not found",
    no_integration_hint: "Add the Power Outages integration and point this card at its entities.",
    hero_aria: "Current power status",
    editor_title: "Power Outages card",
    editor_language: "Language",
    editor_language_auto: "Automatic",
    editor_title_label: "Title",
    editor_title_placeholder: "Default card title",
    editor_history_limit: "History rows",
    editor_show_history: "Show outage history",
    editor_compact: "Compact spacing",
    editor_note: "Entity overrides are available in YAML under the 'entities' key.",
  },
  pl: {
    card_title: "Awarie zasilania",
    subtitle: "Historia awarii i dostępność zasilania",
    source_label: "Źródło zasilania",
    source_grid: "Sieć",
    source_battery: "Magazyn energii",
    source_unknown: "Nieznane",
    source_grid_sub: "Zasilanie z sieci energetycznej",
    source_battery_sub: "Praca z magazynu energii",
    source_unknown_sub: "Nie można ustalić źródła zasilania",
    grid_status_label: "Dostępność sieci",
    grid_status_available: "Dostępna",
    grid_status_unavailable: "Brak zasilania",
    grid_status_unknown: "Nieznana",
    backup_status_label: "Zasilanie zapasowe",
    backup_status_active: "Aktywne",
    backup_status_inactive: "Nieaktywne",
    backup_status_unknown: "Nieznane",
    backup_status_not_configured: "Nie skonfigurowano",
    status_strip_aria: "Stan sieci i zasilania zapasowego",
    status_label: "Awaria zasilania",
    status_none: "Brak",
    status_ongoing: "Trwa",
    status_unknown: "Brak danych",
    status_none_sub: "Brak aktywnego zdarzenia awarii",
    status_ongoing_sub: "Czas trwania: {duration}",
    status_ongoing_confirming: "Trwa potwierdzanie początku awarii",
    stats_title: "Statystyki awarii",
    last_outage: "Ostatnia awaria",
    avg_outage: "Średni czas awarii",
    total_outages: "Łącznie awarii",
    finished_basis: "Na podstawie {count} zakończonych awarii",
    no_finished: "Brak zakończonych awarii",
    no_outages: "Brak zarejestrowanych awarii",
    total_time_sub: "Łączny czas: {duration}",
    availability_title: "Dostępność zasilania",
    period_today: "Dzisiaj",
    period_month: "Ten miesiąc",
    period_year: "Ten rok",
    period_uptime: "Dostępność",
    period_summary: "Awarie: {count} · {duration}",
    period_count: "Awarie: {count}",
    availability_unavailable: "Niedostępne",
    availability_error_prefix: "Dane dostępności niedostępne: {error}",
    history_title: "Ostatnie awarie",
    col_start: "Początek",
    col_end: "Koniec",
    col_duration: "Czas",
    col_status: "Status",
    history_empty: "Brak zarejestrowanych awarii",
    history_more: "Pokazano ostatnie {shown} z {total} zdarzeń",
    status_finished: "Zakończona",
    status_ongoing_badge: "Trwa",
    ongoing_word: "Trwa",
    data_unavailable: "Brak danych",
    no_integration_title: "Nie znaleziono encji integracji Power Outages",
    no_integration_hint: "Dodaj integrację Power Outages i wskaż jej encje w konfiguracji karty.",
    hero_aria: "Bieżący stan zasilania",
    editor_title: "Karta Power Outages",
    editor_language: "Język",
    editor_language_auto: "Automatyczny",
    editor_title_label: "Tytuł",
    editor_title_placeholder: "Domyślny tytuł karty",
    editor_history_limit: "Liczba wierszy historii",
    editor_show_history: "Pokaż historię awarii",
    editor_compact: "Kompaktowe odstępy",
    editor_note: "Nadpisania encji są dostępne w YAML pod kluczem 'entities'.",
  },
};

const ICONS = {
  bolt: '<path d="M13 2 4.5 13.5H11L9.5 22 19 10h-6.5L13 2Z"/>',
  grid: '<path d="M12 2 6 22M12 2l6 20M8 14h8M9.5 8h5M3 22h18M5 5h14"/>',
  battery: '<rect x="2" y="7" width="17" height="10" rx="2"/><path d="M22 10v4M6 10v4M10 10v4M14 10v4"/>',
  shield: '<path d="M12 2 4 5v6c0 5 3.4 8.7 8 11 4.6-2.3 8-6 8-11V5l-8-3Z"/><path d="m8.5 12 2.5 2.5 4.5-5"/>',
  plugOff: '<path d="M3 3l18 18M9 2v6M15 2v6M7 8h10v4a5 5 0 0 1-7.5 4.3M7 12v1a5 5 0 0 0 2 4M12 17v5"/>',
  help: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 4.3 1.7c-.8.7-1.8 1.2-1.8 2.8"/><circle cx="12" cy="17" r=".6"/>',
  alert: '<path d="M12 3 2.5 20h19L12 3Z"/><path d="M12 9v5M12 17.5v.5"/>',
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
  };
  if (config.entities && typeof config.entities === "object" && !Array.isArray(config.entities)) {
    for (const role of Object.keys(ROLE_KEYS)) {
      const value = config.entities[role];
      if (typeof value === "string" && value.trim()) normalized.entities[role] = value.trim();
    }
  }
  return normalized;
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

function readMonitorState(hass, config) {
  const entities = discoverEntities(hass, config);
  const found = Object.values(entities).some((info) => info.available);
  if (!found) return { found: false, entities };

  const powerSourceState = stateOf(hass, entities, "power_source");
  const psAttrs = powerSourceState && powerSourceState.attributes ? powerSourceState.attributes : {};
  const powerSourceRaw = powerSourceState && typeof powerSourceState.state === "string" ? powerSourceState.state : "";
  const sourceKnown = ["grid", "battery", "unknown"].includes(powerSourceRaw);
  const source = sourceKnown ? powerSourceRaw : "unknown";

  const gridSensor = stateOf(hass, entities, "grid_available");
  const gridSensorValue = gridSensor && typeof gridSensor.state === "string" ? gridSensor.state : null;
  let gridStatus = "unknown";
  if (gridSensorValue === "on") gridStatus = "available";
  else if (gridSensorValue === "off") gridStatus = "unavailable";
  else if (psAttrs.grid_state === "on") gridStatus = "available";
  else if (psAttrs.grid_state === "off") gridStatus = "unavailable";
  else if (!gridSensor && powerSourceRaw === "grid") gridStatus = "available";

  const backupSensor = stateOf(hass, entities, "backup_power");
  const backupRaw = backupSensor && typeof backupSensor.state === "string" ? backupSensor.state : null;
  const backupAttrs = backupSensor && backupSensor.attributes ? backupSensor.attributes : {};
  let backupStatus = "unknown";
  if (backupRaw === "on") backupStatus = "active";
  else if (backupRaw === "off") backupStatus = "inactive";
  else if (Object.prototype.hasOwnProperty.call(psAttrs, "backup_entity") && !psAttrs.backup_entity) backupStatus = "not_configured";
  else if (Object.prototype.hasOwnProperty.call(backupAttrs, "entity_id") && !backupAttrs.entity_id) backupStatus = "not_configured";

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
    gridStatus,
    backupStatus,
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

function formatPercent(pct, lang) {
  const number = Number(pct);
  if (!Number.isFinite(number)) return "—";
  const fixed = number.toFixed(2);
  return `${lang === "pl" ? fixed.replace(".", ",") : fixed}%`;
}

function toDate(value) {
  if (value instanceof Date) return Number.isNaN(value.getTime()) ? null : value;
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

function formatDateTime(value, lang, timeZone) {
  const date = toDate(value);
  if (!date) return "";
  try {
    const options = {
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hourCycle: "h23",
    };
    if (timeZone) options.timeZone = timeZone;
    return new Intl.DateTimeFormat(lang === "pl" ? "pl-PL" : "en-GB", options).format(date);
  } catch (error) {
    return date.toISOString().replace("T", " ").slice(0, 19);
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

function readTimeZone(hass) {
  if (hass && hass.config && typeof hass.config.time_zone === "string") return hass.config.time_zone;
  return undefined;
}

function buildViewModel(model, config, lang, timeZone) {
  const s = STRINGS[lang] || STRINGS.en;
  const title = config.title || s.card_title;
  const base = {
    found: Boolean(model.found),
    language: lang,
    title,
    subtitle: s.subtitle,
    compact: Boolean(config.compact),
  };
  if (!model.found) {
    return Object.assign(base, {
      noIntegration: { title: s.no_integration_title, hint: s.no_integration_hint },
      headerPill: null,
      source: null,
      status: null,
      gridStatus: null,
      backupStatus: null,
      stats: [],
      periods: [],
      notes: [],
      history: { visible: false, rows: [], emptyText: "" },
    });
  }

  const sourceKey = ["grid", "battery"].includes(model.source) ? model.source : "unknown";
  const source = {
    key: sourceKey,
    label: s[`source_${sourceKey}`],
    sub: s[`source_${sourceKey}_sub`],
    icon: sourceKey === "grid" ? "grid" : sourceKey === "battery" ? "battery" : "help",
    tone: sourceKey === "grid" ? "grid" : sourceKey === "battery" ? "battery" : "neutral",
  };
  const headerPill = { label: source.label, tone: source.tone };

  let status;
  if (!model.ongoingKnown) {
    status = { key: "unknown", label: s.status_unknown, sub: s.data_unavailable, icon: "help", tone: "neutral" };
  } else if (model.ongoing) {
    const duration = model.currentSeconds !== null ? formatDuration(model.currentSeconds, lang) : null;
    status = {
      key: "ongoing",
      label: s.status_ongoing,
      sub: duration ? t(lang, "status_ongoing_sub", { duration }) : s.status_ongoing_confirming,
      icon: "plugOff",
      tone: "outage",
      live: true,
    };
  } else {
    status = { key: "none", label: s.status_none, sub: s.status_none_sub, icon: "shield", tone: "ok" };
  }

  const gridStatus = {
    key: model.gridStatus,
    label: s[`grid_status_${model.gridStatus}`] || s.grid_status_unknown,
    tone: model.gridStatus === "available" ? "ok" : model.gridStatus === "unavailable" ? "outage" : "neutral",
  };
  const backupStatus = {
    key: model.backupStatus,
    label: s[`backup_status_${model.backupStatus}`] || s.backup_status_unknown,
    tone: model.backupStatus === "active" ? "battery" : "neutral",
  };

  const lastStartText = model.lastStart ? formatDateTime(model.lastStart, lang, timeZone) : "";
  let lastSub = model.totalCount === 0 && model.lastStart === null ? s.no_outages : s.data_unavailable;
  if (lastStartText) {
    const duration = model.lastSeconds !== null ? formatDuration(model.lastSeconds, lang) : null;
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
  const stats = [
    {
      key: "last",
      label: s.last_outage,
      value: lastStartText || "—",
      sub: lastSub,
      variant: "datetime",
      empty: !lastStartText,
    },
    {
      key: "average",
      label: s.avg_outage,
      value: model.avgSeconds !== null ? formatDuration(model.avgSeconds, lang) : "—",
      sub: model.avgSample !== null && model.avgSample > 0
        ? t(lang, "finished_basis", { count: model.avgSample })
        : model.avgSeconds === null
          ? s.data_unavailable
          : s.no_finished,
      variant: "duration",
      empty: model.avgSeconds === null,
    },
    {
      key: "total",
      label: s.total_outages,
      value: model.totalCount !== null ? String(model.totalCount) : "—",
      sub: model.totalSeconds !== null
        ? t(lang, "total_time_sub", { duration: formatDuration(model.totalSeconds, lang) })
        : s.data_unavailable,
      variant: "number",
      empty: model.totalCount === null,
    },
  ];

  const periodLabels = { today: s.period_today, month: s.period_month, year: s.period_year };
  const periods = ["today", "month", "year"].map((key) => {
    const data = model.periods[key] || {};
    if (!data.available) {
      const countPart = data.count !== null && data.count !== undefined
        ? `${t(lang, "period_count", { count: data.count })} · `
        : "";
      return {
        key,
        label: periodLabels[key],
        available: false,
        pctText: "—",
        tone: "neutral",
        meterWidth: 0,
        summary: `${countPart}${s.availability_unavailable}`,
      };
    }
    const pct = Number(data.pct);
    const pctText = data.pctText || formatPercent(pct, lang);
    const tone = pct >= 99 ? "ok" : pct >= 95 ? "warn" : "bad";
    const meterWidth = Math.max(0, Math.min(100, Number.isFinite(pct) ? pct : 0));
    const count = data.count !== null && data.count !== undefined ? data.count : 0;
    const durationText = data.outageSeconds !== null && data.outageSeconds !== undefined
      ? formatDuration(data.outageSeconds, lang)
      : "—";
    return {
      key,
      label: periodLabels[key],
      available: true,
      pctText,
      tone,
      meterWidth,
      summary: t(lang, "period_summary", { count, duration: durationText }),
    };
  });

  const notes = [];
  if (model.uptimeError) {
    notes.push(t(lang, "availability_error_prefix", { error: model.uptimeError }));
  }
  for (const warning of model.warnings || []) {
    if (!notes.includes(warning)) notes.push(warning);
  }
  if (!model.uptimePresent && !model.uptimeError) notes.push(s.availability_unavailable);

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
      const endText = ongoingRow
        ? s.ongoing_word
        : event.end
          ? formatDateTime(event.end, lang, timeZone) || String(event.end_local || "—")
          : String(event.end_local || "—");
      let durationSeconds = numberOrNull(event.duration_seconds);
      if (ongoingRow && durationSeconds === null && model.currentSeconds !== null) durationSeconds = model.currentSeconds;
      const durationText = durationSeconds !== null
        ? formatDuration(durationSeconds, lang)
        : String(event.duration_hms || "—");
      return {
        key: event.id ? String(event.id) : `event-${index}`,
        start: startText,
        end: endText,
        duration: durationText,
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

  return Object.assign(base, { headerPill, source, status, gridStatus, backupStatus, stats, periods, notes, history });
}

function iconSvg(name, className) {
  const body = ICONS[name] || ICONS.bolt;
  const cls = className ? ` class="${className}"` : "";
  return `<svg${cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${body}</svg>`;
}

function renderMarkup(vm, config) {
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
  const header = `<header class="po-head">`
    + `<div class="po-head-main"><span class="po-brand" aria-hidden="true">${iconSvg("bolt")}</span>`
    + `<div class="po-head-text"><h2 class="po-title">${escapeHtml(vm.title)}</h2>`
    + `<p class="po-subtitle">${escapeHtml(vm.subtitle)}</p></div></div>`
    + `<span class="po-pill po-tone-${vm.headerPill.tone}" data-role="source-pill"><span class="po-dot" aria-hidden="true"></span>${escapeHtml(vm.headerPill.label)}</span>`
    + "</header>";

  const hero = `<section class="po-hero" aria-label="${escapeHtml(s.hero_aria)}">`
    + `<article class="po-tile po-tile--source" data-role="power-source">`
    + `<span class="po-tile-label">${escapeHtml(s.source_label)}</span>`
    + `<strong class="po-tile-value po-tone-${vm.source.tone}">${iconSvg(vm.source.icon, "po-tile-icon")}<span>${escapeHtml(vm.source.label)}</span></strong>`
    + `<span class="po-tile-sub">${escapeHtml(vm.source.sub)}</span></article>`
    + `<article class="po-tile po-tile--status${vm.status.live ? " po-tile--live" : ""}" data-role="outage-status">`
    + `<span class="po-tile-label">${escapeHtml(s.status_label)}</span>`
    + `<strong class="po-tile-value po-tone-${vm.status.tone}">${iconSvg(vm.status.icon, "po-tile-icon")}<span>${escapeHtml(vm.status.label)}</span></strong>`
    + `<span class="po-tile-sub">${escapeHtml(vm.status.sub)}</span></article>`
    + "</section>";

  const statusStrip = `<section class="po-status-strip" aria-label="${escapeHtml(s.status_strip_aria)}">`
    + `<div class="po-status-chip" data-role="grid-availability">`
    + `<span class="po-chip-label">${escapeHtml(s.grid_status_label)}</span>`
    + `<span class="po-chip-value po-tone-${vm.gridStatus.tone}"><span class="po-dot" aria-hidden="true"></span>${escapeHtml(vm.gridStatus.label)}</span></div>`
    + `<div class="po-status-chip" data-role="backup-power">`
    + `<span class="po-chip-label">${escapeHtml(s.backup_status_label)}</span>`
    + `<span class="po-chip-value po-tone-${vm.backupStatus.tone}"><span class="po-dot" aria-hidden="true"></span>${escapeHtml(vm.backupStatus.label)}</span></div>`
    + "</section>";

  const stats = `<section class="po-section" aria-labelledby="po-stats-title">`
    + `<h3 class="po-section-title" id="po-stats-title">${escapeHtml(s.stats_title)}</h3>`
    + `<div class="po-stats">${vm.stats.map((stat) => `<article class="po-stat po-stat--${stat.key}" data-stat="${escapeHtml(stat.key)}">`
      + `<span class="po-stat-label">${escapeHtml(stat.label)}</span>`
      + `<strong class="po-stat-value po-stat-value--${stat.variant}${stat.empty ? " po-stat-value--empty" : ""}">${escapeHtml(stat.value)}</strong>`
      + `<span class="po-stat-sub">${escapeHtml(stat.sub)}</span></article>`).join("")}</div>`
    + "</section>";

  const periods = `<section class="po-section" aria-labelledby="po-availability-title">`
    + `<h3 class="po-section-title" id="po-availability-title">${escapeHtml(s.availability_title)}</h3>`
    + `<div class="po-periods">${vm.periods.map((period) => `<article class="po-period" data-period="${escapeHtml(period.key)}">`
      + `<div class="po-period-head"><span>${escapeHtml(period.label)}</span><span class="po-period-caption">${escapeHtml(s.period_uptime)}</span></div>`
      + `<strong class="po-period-pct${period.available ? "" : " po-period-pct--empty"}">${escapeHtml(period.pctText)}</strong>`
      + `<div class="po-meter${period.available ? "" : " po-meter--empty"}" role="img" aria-label="${escapeHtml(`${period.label}: ${period.pctText}`)}">`
      + `<span class="po-meter-fill po-meter-fill--${period.tone}" style="width:${period.available ? period.meterWidth.toFixed(2) : "0"}%"></span></div>`
      + `<span class="po-period-sub">${escapeHtml(period.summary)}</span></article>`).join("")}</div>`
    + (vm.notes.length
      ? `<ul class="po-notes" role="status">${vm.notes.map((note) => `<li>${iconSvg("alert", "po-note-icon")}<span>${escapeHtml(note)}</span></li>`).join("")}</ul>`
      : "")
    + "</section>";

  let history = "";
  if (vm.history.visible) {
    const columns = [
      ["start", s.col_start],
      ["end", s.col_end],
      ["duration", s.col_duration],
      ["status", s.col_status],
    ];
    const tableHead = `<div class="po-row po-row--head" role="row">${columns.map(([key, label]) => `<span class="po-cell po-cell--${key} po-cell--head" role="columnheader">${escapeHtml(label)}</span>`).join("")}</div>`;
    const rows = vm.history.rows.map((row) => `<div class="po-row" role="row" data-event-id="${escapeHtml(row.key)}">`
      + `<span class="po-cell po-cell--start" role="cell" data-label="${escapeHtml(s.col_start)}">${escapeHtml(row.start)}</span>`
      + `<span class="po-cell po-cell--end" role="cell" data-label="${escapeHtml(s.col_end)}">${escapeHtml(row.end)}</span>`
      + `<span class="po-cell po-cell--duration" role="cell" data-label="${escapeHtml(s.col_duration)}">${escapeHtml(row.duration)}</span>`
      + `<span class="po-cell po-cell--status" role="cell" data-label="${escapeHtml(s.col_status)}"><span class="po-badge po-badge--${row.statusTone}">${row.ongoing ? '<span class="po-badge-dot" aria-hidden="true"></span>' : ""}${escapeHtml(row.statusLabel)}</span></span></div>`).join("");
    history = `<section class="po-section po-history" aria-labelledby="po-history-title">`
      + `<h3 class="po-section-title" id="po-history-title">${escapeHtml(s.history_title)}</h3>`
      + (vm.history.rows.length
        ? `<div class="po-table" role="table" aria-label="${escapeHtml(s.history_title)}">${tableHead}${rows}</div>`
        : `<div class="po-table po-table--empty"><p class="po-empty">${escapeHtml(vm.history.emptyText)}</p></div>`)
      + (vm.history.moreText ? `<p class="po-more">${escapeHtml(vm.history.moreText)}</p>` : "")
      + "</section>";
  }

  const statusColumn = `<div class="po-col po-col--status">${hero}${statusStrip}${stats}</div>`;
  const detailsColumn = `<div class="po-col po-col--details">${periods}${history}</div>`;
  return `<ha-card class="${cardClass}"><div class="po-shell" data-card-version="${CARD_VERSION}">${header}<div class="po-layout">${statusColumn}${detailsColumn}</div></div></ha-card>`;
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
  }

  static get version() {
    return CARD_VERSION;
  }

  static getStubConfig(hass) {
    void hass;
    return {
      type: `custom:${CARD_TYPE}`,
      title: "",
      language: "auto",
      show_history: true,
      history_limit: 5,
      compact: false,
    };
  }

  static getConfigElement() {
    return document.createElement(EDITOR_TYPE);
  }

  setConfig(config) {
    this._config = normalizeConfig(config);
    this._signature = "";
    if (this._hass) this._render();
  }

  getConfig() {
    if (!this._config) return null;
    return Object.assign({}, this._config, { entities: Object.assign({}, this._config.entities) });
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._config || !hass) return;
    this._render();
  }

  get hass() {
    return this._hass;
  }

  connectedCallback() {
    if (this._config && this._hass) this._render();
  }

  getCardSize() {
    if (!this._viewModel || !this._viewModel.found) return 6;
    let rows = 0;
    if (this._viewModel.history.visible) rows = this._viewModel.history.rows.length;
    return Math.max(6, 6 + Math.ceil(rows * 0.6));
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
    this._viewModel = buildViewModel(model, this._config, lang, readTimeZone(this._hass));
    this.shadowRoot.innerHTML = `<style>${STYLE}</style>${renderMarkup(this._viewModel, this._config)}`;
    this._rendered = true;
  }
}

class PowerOutagesCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = null;
    this._hass = null;
    this._rendered = false;
  }

  setConfig(config) {
    this._config = normalizeConfig(config);
    this._rendered = false;
    this._render();
  }

  getConfig() {
    return this._config ? Object.assign({}, this._config) : null;
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._rendered) this._render();
  }

  get hass() {
    return this._hass;
  }

  connectedCallback() {
    if (this._config && !this._rendered) this._render();
  }

  _render() {
    if (!this._config || !this.shadowRoot) return;
    const lang = resolveLanguage(this._config, this._hass);
    const s = STRINGS[lang] || STRINGS.en;
    const cfg = this._config;
    const titleValue = escapeHtml(cfg.title || "");
    const options = ["auto", "pl", "en"].map((value) => {
      const label = value === "auto" ? s.editor_language_auto : value.toUpperCase();
      return `<option value="${value}"${cfg.language === value ? " selected" : ""}>${escapeHtml(label)}</option>`;
    }).join("");
    this.shadowRoot.innerHTML = `<style>${STYLE}</style><div class="po-editor" data-lang="${lang}">`
      + `<h3 class="po-editor-title">${escapeHtml(s.editor_title)}</h3>`
      + `<label class="po-field"><span>${escapeHtml(s.editor_title_label)}</span>`
      + `<input type="text" data-key="title" value="${titleValue}" placeholder="${escapeHtml(s.editor_title_placeholder)}"></label>`
      + `<label class="po-field"><span>${escapeHtml(s.editor_language)}</span><select data-key="language">${options}</select></label>`
      + `<label class="po-field"><span>${escapeHtml(s.editor_history_limit)}</span>`
      + `<input type="number" data-key="history_limit" min="1" max="25" step="1" value="${cfg.history_limit}"></label>`
      + `<label class="po-field po-field--check"><input type="checkbox" data-key="show_history"${cfg.show_history ? " checked" : ""}><span>${escapeHtml(s.editor_show_history)}</span></label>`
      + `<label class="po-field po-field--check"><input type="checkbox" data-key="compact"${cfg.compact ? " checked" : ""}><span>${escapeHtml(s.editor_compact)}</span></label>`
      + `<p class="po-editor-note">${escapeHtml(s.editor_note)}</p>`
      + "</div>";
    for (const element of this.shadowRoot.querySelectorAll("[data-key]")) {
      element.addEventListener("change", (event) => this._onChange(event));
    }
    this._rendered = true;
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
    this._rendered = false;
    this.dispatchEvent(new CustomEvent("config-changed", {
      detail: { config: Object.assign({ type: `custom:${CARD_TYPE}` }, this._config) },
      bubbles: true,
      composed: true,
    }));
  }
}

const INTERNALS = {
  VERSION: CARD_VERSION,
  CARD_TYPE,
  EDITOR_TYPE,
  ROLE_KEYS,
  STRINGS,
  ICONS,
  normalizeLanguage,
  resolveLanguage,
  t,
  escapeHtml,
  clampInt,
  normalizeConfig,
  canonicalEntityId,
  discoverEntities,
  readMonitorState,
  readTimeZone,
  formatDuration,
  formatPercent,
  formatDateTime,
  formatClock,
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
      description: "Outage history and supply availability for the Power Outages integration",
      preview: true,
    });
  }
}
if (typeof customElements !== "undefined" && customElements) {
  if (!customElements.get(CARD_TYPE)) customElements.define(CARD_TYPE, PowerOutagesCard);
  if (!customElements.get(EDITOR_TYPE)) customElements.define(EDITOR_TYPE, PowerOutagesCardEditor);
}
