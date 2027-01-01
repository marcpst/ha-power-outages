#!/usr/bin/env node
"use strict";

const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const root = path.join(__dirname, "..");
const read = (file) => fs.readFileSync(path.join(root, file), "utf8");
const pkg = JSON.parse(read("package.json"));
const manifest = JSON.parse(read("custom_components/power_outages/manifest.json"));
const source = read("src/power-outages-card.js");
const css = read("src/power-outages-card.css");
const distFile = "custom_components/power_outages/frontend/power-outages-card.js";
const dist = read(distFile);
const problems = [];
const check = (condition, message) => {
  if (!condition) problems.push(message);
};

check(pkg.version === manifest.version, "package.json and manifest versions match");
check(source.includes(`const CARD_VERSION = "${pkg.version}";`) && dist.includes(`const CARD_VERSION = "${pkg.version}";`), "runtime version matches package.json");
check(source.includes('const CARD_TYPE = "power-outages-card";') && source.includes('const EDITOR_TYPE = "power-outages-card-editor";'), "custom element names");
check(dist.includes('customElements.define(CARD_TYPE, PowerOutagesCard)') && dist.includes('customElements.define(EDITOR_TYPE, PowerOutagesCardEditor)'), "custom elements are registered");
check(dist.includes("window.customCards.push") && dist.includes('type: CARD_TYPE'), "customCards metadata is registered");
for (const member of ["static getStubConfig(", "static getConfigElement(", "setConfig(config)", "getConfig()", "getCardSize()", "getGridOptions()", "connectedCallback()"]) {
  check(source.includes(member), `card implements ${member}`);
}
check(source.includes("class PowerOutagesCardEditor extends HTMLElement"), "visual editor element present");
check(source.includes("config-changed"), "editor dispatches config-changed");

// Card structure: new layout elements and removal of retired components.
for (const marker of [
  'data-role="grid-pill"',
  'data-role="power-source"',
  'data-role="outage-status"',
  'data-role="battery-runtime"',
  'class="po-panel"',
  'class="po-terminal"',
  'data-action="toggle-history"',
  'aria-expanded="',
  'aria-controls="po-history-body"',
  'data-icon="${name}"',
  'mdi:history',
  'mdi:chevron-down',
  'po-history-chevron',
  'class="po-event-times"',
  'po-event-duration',
  'class="po-availability"',
  'class="po-tile-head po-availability-head"',
  'id="po-availability-title"',
  'class="po-availability-body"',
  'class="po-availability-divider" aria-hidden="true"',
  'class="po-availability-caption"',
  'data-count="',
  'tabindex="0"',
  'mdi:chart-donut',
  'mdi:timer-outline',
  'mdi:counter',
  'class="po-availability-chart" aria-hidden="true"',
  'class="po-availability-rings" viewBox="0 0 120 120"',
  'class="po-availability-legend" role="list"',
  'class="po-ring-track"',
  'class="po-ring-arc',
  'po-ring-arc--full',
  'class="po-availability-number"',
  'pathLength="100" stroke-dasharray="100" stroke-dashoffset=',
  'transform="rotate(-90 60 60)"',
  'class="po-history-icon po-icon-well"',
  'class="po-stats"',
  'class="po-clock',
  'po-content po-layout',
  'class="po-icon-well"',
  'class="po-runtime-main"',
  'class="po-runtime-separator"',
  'class="po-runtime-toggle"',
  'data-action="toggle-runtime-details"',
  'class="po-runtime-details"',
  'data-role="statistics"',
]) {
  check(source.includes(marker), `card renders ${marker}`);
}
for (const retired of ["po-brand", "po-subtitle", "po-status-strip", "po-meter", "source-pill", "grid-availability", "backup-power", "po-terminal-prompt", "&gt;_", "Dostępność sieci", "Zasilanie zapasowe", "Początek", "Koniec", "Szacunek", "Czas zasilania z magazynu", "po-hero", "po-runtime-tag"]) {
  check(!source.includes(retired), `retired card element removed: ${retired}`);
}
check(source.includes('power_pill_grid: "Praca z sieci"') && source.includes('power_pill_grid: "Running on grid"'), "grid operation pill strings in both languages");
check(source.includes('runtime_label: "Czas podtrzymania"') && source.includes('runtime_label: "Battery backup time"'), "battery runtime tile label in both languages");
check(source.includes('stat_last: "Ostatnio"') && source.includes('stat_average: "Średnio"') && source.includes('stat_total: "Łącznie"'), "Polish statistics labels");
check(source.includes('runtime_no_load: "Brak obciążenia"') && source.includes('runtime_no_data: "Brak danych"'), "runtime empty-state messages");
check(source.includes('runtime_not_configured: "Brak danych"') && source.includes('runtime_not_configured: "No data"'), "not-configured runtime message in both languages");
check(source.includes("runtimeDisabledData()") && source.includes("vm.runtime.visible"), "disabled runtime mode hides the tile");
for (const marker of [
  'const RUNTIME_SCHEMA_VERSION = 3;',
  'const RUNTIME_WS_TYPE = "power_outages/runtime_calculate";',
  'const SETTINGS_GET_WS_TYPE = "power_outages/settings_get";',
  'const SETTINGS_SAVE_WS_TYPE = "power_outages/settings_save";',
  'function normalizeRuntimeConfig(',
  'function normalizeNotificationConfig(',
  'function runtimeRequestPayload(',
  'function runtimeDataFromBackend(',
  'function defaultRuntimeConfig(',
  'function newSocNotification(',
  'disconnectedCallback()',
  'clearTimeout(',
  'data-section="runtime"',
  'data-section="notifications"',
  'data-section="layout"',
  'const LAYOUT_IDS = [',
  'function defaultLayoutConfig(',
  'function normalizeLayoutConfig(',
  'function reorderLayoutOrder(',
  'data-layout-visible="${id}"',
  'data-layout-position="${id}"',
  'editor_layout_title: "Widoczność i kolejność"',
  'editor_layout_title: "Visibility and order"',
  'vm.outageActive',
  'const runtimeHighlighted = vm.runtime.visible && Boolean(vm.outageActive);',
  'data-runtime-field="${field}"',
  'this._entityField(',
  'this._selectField(',
  'this._numberField(',
  '"runtime_entity",',
  '"capacity_source"',
  '"capacity_value"',
  '"soc_entity"',
  '"min_soc_source"',
  '"max_soc_source"',
  '"load_entity"',
  'ha-entity-picker',
  'runtimeSourceLabel(',
  'formatKwh(',
  'data-runtime-group="measurements"',
  'data-runtime-group="storage"',
  'data-notify-card="${kind}"',
  'data-notify-card="soc"',
  'data-action="add-threshold"',
  'data-action="delete-threshold"',
  'data-runtime-metric="${escapeHtml(metric.key)}"',
  'editor_section_runtime: "Czas podtrzymania"',
  'editor_section_runtime: "Battery backup time"',
  'editor_runtime_description: "Określ, jak oszacować czas podtrzymania domu z magazynu podczas awarii sieci przy bieżącym obciążeniu."',
  'editor_runtime_description: "Estimate how long the home can run from energy storage during a power outage at the current load."',
  'editor_notify_add: "Dodaj powiadomienie"',
  'editor_notify_add: "Add notification"',
  'editor_notifications_title: "Powiadomienia"',
  'editor_notifications_title: "Notifications"',
  'editor_grid_hint:',
  'editor_load_hint:',
  'editor_soc_hint:',
  'editor_capacity_hint:',
  'editor_min_soc_hint:',
  'editor_max_soc_hint:',
]) {
  check(source.includes(marker), `per-card runtime/editor marker present: ${marker}`);
}
for (const retired of [
  'const RUNTIME_MODES =',
  'runtimeWithProposals',
  'RUNTIME_PROFILE_FALLBACK',
  'RUNTIME_PROPOSAL_ENTITIES',
  'CAPACITY_CALCULATIONS',
  'EFFICIENCY_SOURCES',
  'data-runtime-field="mode"',
  'data-runtime-group="advanced"',
  'data-runtime-profile-slot',
  'editor_runtime_profile_unknown_title',
  'efficiency_source',
  'SE-F16-C LV',
  'sensor.deye_falownik_load_power',
]) {
  check(!source.includes(retired), `removed profile/device-recognition marker absent: ${retired}`);
}
check(!source.toLowerCase().includes("deye"), "card source has no vendor-specific Deye references");
check(source.includes("hass.callWS(runtimeRequestPayload(runtime))"), "card calls the dedicated backend WS operation for this instance");
check(source.includes("RUNTIME_DEBOUNCE_MS") && source.includes("_runtimeRequestSeq") && source.includes("_applyRuntimeResult(seq"), "runtime requests are debounced and stale responses are ignored");
check(source.includes("valid_until") && source.includes("_scheduleRuntimeExpiry"), "backend freshness deadline schedules refreshes");
check(!source.includes("available_Wh =") && !source.includes("runtime_seconds =") && !source.includes("available_energy_wh ="), "card does not duplicate the runtime formula in JavaScript");
check(source.includes("runtime_entity: \"sensor.power_outages_battery_runtime\"") === false || source.includes("LEGACY_RUNTIME_ENTITY"), "legacy runtime entity is explicit compatibility only");
check(source.includes("formatHms(") && source.includes("clockParts("), "HH:MM:SS clock formatting present");
check(source.includes('const HISTORY_UI_STORAGE_PREFIX = "power-outages-card.ui.v1.";') && source.includes('historyStateStorageKey(') && source.includes('getBrowserStorage('), "history UI state uses namespaced localStorage with guarded access");
check(source.includes('normalizeInstanceId(') && source.includes('generateInstanceId(') && source.includes('next.instance_id = resolved.id') && source.includes('exportCardConfig'), "card instance id is generated, normalized and exported");
check(source.includes('mdi:history') && source.includes('po-history-icon po-icon-well'), "history header uses the shared round icon well");
check(source.includes('function morphDomNode(') && source.includes('_updateRuntimeTileOnly('), "state updates patch DOM instead of replacing the whole card");
check(source.includes('_remainingRuntimeSeconds(') && source.includes('_renderClockTick(') && source.includes('setInterval(() => this._onClockTick(), 1000)'), "local runtime clock ticks independently from the API");
check(source.includes('document.addEventListener("visibilitychange"') && source.includes('document.removeEventListener("visibilitychange"'), "local runtime clock pauses and resumes with page visibility");
check(!/scrollTo\s*\(|scrollIntoView\s*\(|scrollTop\s*=|scrollLeft\s*=/.test(source), "card does not use scroll hacks");
check(source.includes('AVAILABILITY_RING_RADII = { today: 22, month: 36, year: 50 }') && source.includes('AVAILABILITY_RING_STROKE_WIDTH = 8') && source.includes('function clampPercent('), "availability maps today/month/year to inner/middle/outer rings with clamped percent");
check(source.includes('availability_heading: "Dostępność"') && source.includes('availability_heading: "Availability"') && (source.match(/period_outages: "\{period\} \(\{count\}\)"/g) || []).length === 2 && source.includes('<div class="po-tile-head po-availability-head">') && source.includes('<h3 class="po-tile-name" id="po-availability-title">'), "availability header reuses the shared tile-head/tile-name pattern and localized merged period captions");
check(source.includes('icon: "mdi:history"') && source.includes('icon: "mdi:timer-outline"') && source.includes('icon: "mdi:counter"') && source.includes('const statHead = (stat) => `<span class="po-tile-head"><span class="po-icon-well">${mdiIcon(stat.icon, "po-tile-icon")}</span><span class="po-tile-name">') && !source.includes("po-stat-icon"), "statistics tiles reuse the shared tile-head and icon-well header with three distinct MDI icons");
check(source.includes('lastSub = lastSeconds !== null && lastSeconds >= 0 ? formatHms(lastSeconds) : ""') && !source.includes("lastCountLabel"), "last outage caption renders duration without a redundant outage count");
check(!css.includes('.po-period'), "obsolete per-period availability cells removed from CSS");
check(!source.includes('po-period') && !css.includes('.po-history-icon '), "obsolete availability cell/history icon selectors removed");
check(source.includes("calendarFor(") && source.includes("periodLabel(") && source.includes("Array.isArray(s.months)"), "dynamic month and year period labels");

const expectedDist = source.replace('"__PO_STYLES__"', `\`${css}\``);
check(dist === expectedDist, "dist is built from src JavaScript and CSS without drift");
check(!dist.includes("__PO_STYLES__"), "style placeholder replaced in dist");
try {
  new vm.Script(dist, { filename: "power-outages-card.js" });
} catch (error) {
  problems.push(`distribution syntax error: ${error.message}`);
}

const optionalUses = [...css.matchAll(/var\(\s*--(?:halcyon|hx)-[a-z0-9-]+/gi)];
check(optionalUses.length >= 40, "Halcyon token integration is present");
for (const match of optionalUses) {
  const after = css.slice(match.index + match[0].length);
  check(/^\s*,/.test(after), `optional token lacks fallback: ${match[0]}var(...)`);
}
for (const token of ["--halcyon-surface", "--halcyon-surface-2", "--halcyon-surface-3", "--halcyon-bg-2", "--halcyon-hi", "--halcyon-text", "--halcyon-text-2", "--halcyon-ink", "--halcyon-strong", "--halcyon-faint", "--halcyon-muted", "--halcyon-line", "--halcyon-line-width", "--halcyon-accent", "--halcyon-accent-2", "--halcyon-accent-3", "--halcyon-accent-text", "--halcyon-on", "--halcyon-on-ink", "--halcyon-blue", "--halcyon-yellow", "--halcyon-red", "--halcyon-green", "--halcyon-warn-text", "--halcyon-font", "--halcyon-font-display", "--halcyon-number-font", "--halcyon-number-weight", "--halcyon-num-font", "--halcyon-num-weight", "--halcyon-num-spacing", "--halcyon-display-spacing", "--halcyon-label-font", "--halcyon-label-case", "--halcyon-label-spacing", "--halcyon-weight-shift", "--halcyon-pill", "--halcyon-circle", "--halcyon-round", "--halcyon-pad", "--halcyon-gap", "--halcyon-zoom", "--halcyon-blur", "--halcyon-card-shadow", "--halcyon-well-shadow", "--halcyon-tile-shadow", "--halcyon-on-shadow", "--hx-g"]) {
  check(css.includes(`var(${token},`), `Halcyon token used with fallback: ${token}`);
}
check(/ha-card\.po-card[\s\S]*?container-type:\s*inline-size/.test(css), "card is a local query container");
check(/container-name:\s*po-card/.test(css), "card container has a name");
check(/container-name:\s*po-tile/.test(css), "data tiles are local query containers");
check(/zoom:\s*var\(--halcyon-zoom,\s*1\)/.test(css), "Halcyon zoom token has a neutral fallback");
check(/@container\s+po-card\b/.test(css) && /@container\s+po-tile\b/.test(css) && /@container\s+po-editor\b/.test(css), "layout responds to local container queries");
check(/\.po-layout\s*\{[^}]*grid-template-columns:\s*repeat\(2,\s*minmax\(0,\s*1fr\)\)/.test(css), "configurable layout pairs the source/outage tiles");
check(/\.po-availability-body\s*\{[^}]*--po-availability-divider-width:\s*max\(1px,\s*var\(--po-border-width\)\)[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\)\s+var\(--po-availability-divider-width\)\s+minmax\(0,\s*1fr\)/.test(css) && /\.po-availability-divider\s*\{[^}]*width:\s*var\(--po-availability-divider-width\)[^}]*background:\s*var\(--po-line-soft\)/.test(css), "availability body uses a 50:50 chart/legend split with a token divider visible even at zero Halcyon line width");
check(/\.po-tile--source \.po-tile-head,[\s\S]*?\.po-tile--status \.po-tile-head,[\s\S]*?\.po-stat \.po-tile-head,[\s\S]*?\.po-availability-head\s*\{[^}]*gap:\s*calc\(10px \* var\(--halcyon-gap,\s*1\)\)[^}]*align-items:\s*center/.test(css) && /\.po-availability-head\s*\{[^}]*padding:\s*calc\(10px \* var\(--halcyon-pad,\s*1\)\) calc\(12px \* var\(--halcyon-pad,\s*1\)\)/.test(css) && !css.includes(".po-availability-head .po-panel-title"), "availability header uses the shared tile-head typography, 10px gap and 10/12px source-tile padding without overrides");
check(/\.po-stats\s*\{[^}]*grid-template-columns:\s*repeat\(2,\s*minmax\(0,\s*1fr\)\)/.test(css) && /\.po-stat--total\s*\{[^}]*grid-column:\s*1 \/ -1/.test(css) && !css.includes("grid-template-columns: repeat(3, 1fr)"), "statistics uses an explicit two-column grid with Total spanning both columns");
check(/\.po-stat\s*\{[^}]*border-radius:\s*var\(--po-radius-tile\)[^}]*background-color:\s*var\(--po-surface-tile\)[^}]*box-shadow:\s*var\(--po-tile-shadow\)/.test(css) && !css.includes(".po-stat + .po-stat") && !/\.po-stat\s*\{[^}]*background:\s*transparent/.test(css), "each statistics tile paints its own Halcyon surface, radius and shadow without separators");
check(/\.po-availability\s*\{[^}]*--po-ring-today:\s*var\(--halcyon-chart-orange,\s*var\(--halcyon-orange,\s*var\(--accent-color,\s*var\(--po-tone-battery\)\)\)\)/.test(css) && /\.po-availability\s*\{[^}]*--po-ring-month:\s*var\(--halcyon-chart-green,\s*var\(--halcyon-green,\s*var\(--success-color,\s*var\(--po-tone-ok\)\)\)\)/.test(css) && /\.po-availability\s*\{[^}]*--po-ring-year:\s*var\(--halcyon-chart-blue,\s*var\(--halcyon-blue,\s*var\(--primary-color,\s*var\(--po-tone-grid\)\)\)\)/.test(css), "availability rings follow Halcyon chart/palette/HA/semantic token chains");
check(/\.po-tile--active\s*\{[^}]*background-color:\s*var\(--po-on\)[^}]*background-image:\s*var\(--po-active-gradient\)[^}]*box-shadow:\s*var\(--po-active-shadow\)[^}]*color:\s*var\(--po-on-ink\)/.test(css), "Halcyon active role drives highlighted tiles");
check(/--po-on-ink:\s*var\(--halcyon-on-ink,\s*var\(--halcyon-ink,\s*var\(--text-primary-color,\s*var\(--po-ink\)\)\)\)/.test(css), "active ink falls back from Halcyon to HA text colour");
check(/--po-live-dot:\s*var\(--halcyon-green,\s*var\(--success-color/.test(css), "green grid pill dot has a theme-aware fallback chain");
check(/\.po-head\s*\{[^}]*margin:\s*0 0 calc\(clamp\(8px,\s*4\.1cqw,\s*12px\)\s*\*\s*var\(--halcyon-gap,\s*1\)\)/.test(css), "header bottom margin mirrors the PowerWalker UPS pattern");
check(/\.po-top-row\s*\{[^}]*margin:\s*0 0 calc\(clamp\(10px,\s*4\.1cqw,\s*16px\)\s*\*\s*var\(--halcyon-gap,\s*1\)\)/.test(css), "header-to-content spacing mirrors the PowerWalker UPS pattern");
check(/\.po-panel\s*\{[^}]*background:\s*var\(--po-surface-tile\)/.test(css) && /\.po-terminal\s*\{[^}]*background:\s*var\(--po-surface-tile\)/.test(css), "history header and body share one Halcyon surface token");
check(/\.po-history-toggle:focus-visible\s*\{[^}]*outline:\s*2px solid var\(--po-focus\)/.test(css), "history disclosure header has a visible focus ring");
check(/\.po-history-toggle\[aria-expanded="false"\]\s*\.po-history-chevron\s*\{[^}]*rotate\(180deg\)/.test(css), "history chevron rotates to point up when collapsed");
check(/\.po-history-chevron\s*\{[^}]*transition:\s*transform var\(--po-motion-duration\)/.test(css) && /prefers-reduced-motion:\s*reduce[\s\S]*?\.po-history-chevron\s*\{[^}]*transition:\s*none !important/.test(css), "history chevron animation respects reduced motion");
check(/\.po-input:focus-visible|\.po-select:focus-visible|\.po-textarea:focus-visible|\.po-btn:focus-visible|\.po-field--check input/.test(css), "theme-aware keyboard focus styles are defined");
check(/--po-form-bg:\s*var\(--ha-color-form-background,\s*var\(--halcyon-surface-3,\s*var\(--input-fill-color,\s*var\(--po-surface-tile\)\)\)\)/.test(css), "form background follows Halcyon/HA/fallback token chain");
check(/--po-form-radius:\s*var\(--ha-border-radius-md,\s*var\(--po-radius-control\)\)/.test(css), "form radius follows Halcyon geometry token");
check(/--po-error-color:\s*var\(--halcyon-red,\s*var\(--error-color,\s*var\(--po-tone-outage\)\)\)/.test(css), "form error color follows Halcyon/HA error tokens");
check(/\.po-runtime-group\s*\{[^}]*display:\s*block/.test(css) && !/\.po-runtime-group\s*\{[^}]*display:\s*flex/.test(css), "fieldset uses block layout with separated body");
check(/\.po-tile--source,\s*\.po-tile--status\s*\{[^}]*justify-content:\s*space-between[^}]*gap:\s*calc\(8px \* var\(--halcyon-gap,\s*1\)\)[^}]*min-height:\s*84px[^}]*padding:\s*calc\(10px \* var\(--halcyon-pad,\s*1\)\) calc\(12px \* var\(--halcyon-pad,\s*1\)\)/.test(css), "source/outage tiles use PowerWalker metric-tile gap, min-height and padding");
check(/\.po-runtime-tile\s*\{[^}]*gap:\s*calc\(5px \* var\(--halcyon-gap,\s*1\)\)[^}]*min-height:\s*96px/.test(css), "runtime tile keeps PowerWalker 5px gap and 96px minimum height");
check(/\.po-runtime-main\s*\{[^}]*min-height:\s*96px/.test(css) && /\.po-runtime-clock\s*\{[^}]*margin:\s*auto 0/.test(css), "runtime clock keeps auto vertical margins inside a 96px time area");
check(/\.po-runtime-separator\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\)\s+auto\s+minmax\(0,\s*1fr\)/.test(css) && /\.po-runtime-separator-line\s*\{[^}]*background:\s*var\(--po-runtime-divider\)/.test(css), "horizontal runtime separator uses a centered control and Halcyon divider token");
check(/\.po-runtime-toggle\s*\{[^}]*width:\s*44px[^}]*height:\s*44px[^}]*border-radius:\s*var\(--po-radius-circle\)/.test(css) && /\.po-runtime-toggle-disc\s*\{[^}]*width:\s*28px[^}]*height:\s*28px[^}]*box-shadow:\s*var\(--po-well-shadow\)/.test(css), "runtime disclosure button has adequate target and shared Halcyon disc style");
check(/\.po-runtime-toggle\[aria-expanded="false"\]\s+\.po-runtime-toggle-icon\s*\{[^}]*rotate\(180deg\)/.test(css), "runtime chevron rotates to point up when collapsed");
check(/\.po-runtime-details\s*\{[^}]*grid-template-columns:\s*repeat\(2,\s*minmax\(0,\s*1fr\)\)/.test(css), "runtime parameters use two columns");
check(/\.po-runtime-toggle:focus-visible\s*\{[^}]*outline:\s*2px solid var\(--po-focus\)/.test(css) && /prefers-reduced-motion:\s*reduce[\s\S]*?\.po-runtime-toggle-icon\s*\{[^}]*transition:\s*none !important/.test(css), "runtime disclosure has visible focus and reduced-motion support");
check(!css.includes(".po-runtime-body") && !css.includes(".po-runtime-divider"), "obsolete vertical runtime divider removed");
check(/\.po-runtime-tile\s*\{[^}]*--po-runtime-divider:\s*var\(--po-line-soft\)/.test(css) && /\.po-runtime-tile\.po-tile--active\s*\{[^}]*--po-runtime-ink:\s*var\(--po-on-ink\)/.test(css), "runtime standard and outage token roles separated");
check(/\.po-icon-well\s*\{[^}]*width:\s*40px[^}]*height:\s*40px[^}]*border-radius:\s*var\(--po-radius-circle\)[^}]*background:\s*var\(--po-surface-well\)[^}]*color:\s*var\(--po-ink-secondary\)[^}]*box-shadow:\s*var\(--po-well-shadow\)/.test(css), "source/outage icon wells use PowerWalker geometry and Halcyon/HA tokens");
check(/\.po-availability\s*\{[^}]*background:\s*var\(--po-surface-tile\)/.test(css) && /\.po-stat\s*\{[^}]*background-color:\s*var\(--po-surface-tile\)/.test(css), "availability keeps its shared tile surface while every statistics tile has its own matching Halcyon surface");
check(!/\.po-stats\s*\{[^}]*background/.test(css), "statistics grid paints no shared background");
check(/\.po-ring-track\s*\{[^}]*fill:\s*none[^}]*stroke-width:\s*8/.test(css) && /\.po-ring-arc\s*\{[^}]*fill:\s*none[^}]*stroke:\s*color-mix\(in srgb,\s*var\(--po-ring-color\) 82%,\s*transparent\)[^}]*stroke-width:\s*8/.test(css) && /\.po-ring-arc--full\s*\{\s*stroke-linecap:\s*butt/.test(css), "availability rings use independent round tracks/arcs, gently muted default arcs and closed full-ring caps");
check(/\.po-availability:has\(\.po-ring--today:hover,[\s\S]*?\.po-availability-item--year:focus-visible\) \.po-ring--year \.po-ring-arc\s*\{[^}]*stroke:\s*var\(--po-ring-color\)/.test(css) && /\.po-availability:has\(\.po-ring--today:hover,[\s\S]*?\.po-availability-item--year:focus-visible\) \.po-availability-item--year \.po-availability-value\s*\{[^}]*color:\s*var\(--po-ring-ink-active\)/.test(css) && /\.po-availability-item:focus-visible\s*\{[^}]*outline:\s*2px solid var\(--po-focus\)/.test(css), "ring/legend hover and keyboard focus highlight the matching period through stable keys");
check(/\.po-availability-value\s*\{[^}]*font-size:\s*clamp\(var\(--po-fs-l\),\s*2\.8cqw,\s*var\(--po-fs-xl\)\)[^}]*font-variant-numeric:\s*tabular-nums[^}]*white-space:\s*nowrap/.test(css) && /\.po-availability-unit\s*\{[^}]*font-size:\s*var\(--po-fs-s\)/.test(css) && /\.po-availability-caption\s*\{[^}]*color:\s*var\(--po-ink-muted\)[^}]*font-size:\s*var\(--po-fs-m\)/.test(css) && !css.includes(".po-availability-label") && !css.includes(".po-availability-count"), "availability value/unit and one merged muted caption typography hierarchy is defined");
check(/\.po-availability-body\s*\{[^}]*align-items:\s*center[^}]*padding:\s*var\(--po-panel-pad-block\) var\(--po-panel-pad-inline\)/.test(css) && /\.po-availability-legend\s*\{[^}]*gap:\s*calc\(clamp\(10px,\s*2\.8cqw,\s*16px\) \* var\(--halcyon-gap,\s*1\)\)/.test(css), "availability body uses symmetric Halcyon padding and evenly spaced legend groups");
check(/--po-panel-row-head:\s*40px/.test(css) && /--po-panel-row-reading:\s*calc\(var\(--po-fs-xl\) \* 2\.25\)/.test(css) && /--po-panel-row-caption:\s*calc\(var\(--po-fs-s\) \* 2\.6\)/.test(css), "panel rows share fixed head/reading/caption tracks so values and captions align");
check(!css.includes(".po-stat + .po-stat") && !/\.po-stat \+ \.po-stat/.test(css), "statistics tiles have no vertical or horizontal separator borders");
check(/\.po-tile--source \.po-tile-head,[\s\S]*?\.po-stat \.po-tile-head,[\s\S]*?\.po-availability-head\s*\{[^}]*gap:\s*calc\(10px \* var\(--halcyon-gap,\s*1\)\)/.test(css) && !/\.po-stat \.po-tile-head\s*\{[^}]*font-size/.test(css) && /--po-panel-row-head:\s*40px/.test(css), "statistics headers share the source tile 10px gap, typography and 40px icon-well track with no font shrink");
check(/\.po-stat-unit\s*\{[^}]*font-size:\s*var\(--po-fs-m\)/.test(css), "smaller unit typography present in statistics");
check(/@media\s*\(prefers-reduced-motion:\s*no-preference\)[\s\S]*?\.po-ring-arc\s*\{[^}]*transition:\s*stroke-dashoffset/.test(css) && /@media\s*\(prefers-reduced-motion:\s*reduce\)[\s\S]*?\.po-ring-arc\s*\{[^}]*transition:\s*none !important/.test(css), "ring animation respects reduced motion");
check(/@media\s*\(prefers-contrast:\s*more\)[\s\S]*?\.po-ring-arc\s*\{[^}]*stroke:\s*var\(--po-ring-color\)/.test(css) && /forced-colors:\s*active[\s\S]*?\.po-availability-divider\s*\{[^}]*background:\s*CanvasText !important/.test(css), "availability rings/labels support high contrast and forced colors");
check(/\.po-layout-editor-row\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\)\s+auto\s+72px/.test(css), "visibility/order editor uses one simple row per element");
check(!css.includes(".po-runtime-profile") && !css.includes(".po-runtime-advanced"), "obsolete profile/advanced editor CSS removed");
check(/\.po-tile:not\(\.po-tile--active\):hover|\.po-availability:hover|\.po-stat:hover|--po-surface-raised/.test(css) && !/\.po-stats:hover/.test(css), "theme-aware hover styles apply to each independent statistics tile");
check(/--po-fw-number:\s*calc\(var\(--halcyon-number-weight,\s*var\(--halcyon-num-weight/.test(css), "numeric weight reads Halcyon tokens with fallback");
check(/--po-gap:\s*calc\(12px \* var\(--halcyon-gap,\s*1\)\)/.test(css) && /--po-pad:\s*calc\(16px \* var\(--halcyon-pad,\s*1\)\)/.test(css), "Halcyon density multipliers have neutral fallbacks");
check(/--po-tone-grid:\s*var\(--halcyon-blue/.test(css) && /--po-tone-battery:\s*var\(--halcyon-yellow/.test(css) && /--po-tone-outage:\s*var\(--halcyon-red/.test(css) && /--po-tone-ok:\s*var\(--halcyon-green/.test(css), "semantic accents follow Halcyon tokens");
check(css.includes("prefers-reduced-motion"), "reduced motion query present");
check(css.includes("forced-colors: active"), "forced colours query present");
check(!/--halcyon-(?:font|text|surface|on|grid|accent)/.test(source), "JavaScript does not detect or require Halcyon");

// The card performs no direct network/service calls; its only backend call is
// the dedicated WebSocket runtime calculation command.
check(!/\bfetch\s*\(|XMLHttpRequest|EventSource|new WebSocket|\.callService\s*\(/.test(source), "no direct network or service calls in source");
check(!/\bfetch\s*\(|XMLHttpRequest|EventSource|new WebSocket|\.callService\s*\(/.test(dist), "no direct network or service calls in distribution");
check(source.includes("hass.callWS(runtimeRequestPayload(runtime))") && dist.includes("hass.callWS(runtimeRequestPayload(runtime))"), "card calls dedicated backend runtime WS operation");
const wsArguments = [...source.matchAll(/\.callWS\s*\(([^\n]*)\)/g)].map((match) => match[1].trim());
const allowedWsArguments = new Set([
  "runtimeRequestPayload(runtime)",
  "runtimeRequestPayload(this._editorRuntime)",
  "{ type: SETTINGS_GET_WS_TYPE }",
  "payload",
]);
for (const argument of wsArguments) {
  check(allowedWsArguments.has(argument), `only dedicated runtime/settings WS calls are invoked: ${argument}`);
}
check(wsArguments.length >= 4, "runtime preview and settings mirroring WS calls present");
check(!/^\s*(?:import|export)\s/m.test(source) && !/\brequire\s*\(/.test(source), "source has no imports or runtime dependencies");
check(!/^\s*(?:import|export)\s/m.test(dist) && !/\brequire\s*\(/.test(dist), "distribution has no imports or runtime dependencies");
check(!/<script/i.test(source) && !/eval\s*\(/.test(source), "card does not evaluate scripts");

const readme = read("README.md");
const readmePl = read("README.pl.md");
const changelog = read("CHANGELOG.md");
const credits = read("CREDITS.md");
const halcyonRepo = "https://github.com/M1ck0/halcyon";
const mainShot = "docs/images/power-outages-3.1.4-halcyon-dark.png";
const fallbackShot = "docs/images/power-outages-3.1.4-ha-default-dark.png";
const screenshotFiles = [
  mainShot,
  fallbackShot,
  "docs/images/power-outages-3.1.4-halcyon-light.png",
  "docs/images/power-outages-3.1.4-ha-default-light.png",
  "docs/images/power-outages-3.1.4-availability.png",
  "docs/images/power-outages-3.1.4-availability-captions.png",
  "docs/images/power-outages-3.1.4-statistics-2plus1.png",
  "docs/images/power-outages-3.1.4-statistics-2plus1-light.png",
  "docs/images/power-outages-3.1.4-mobile.png",
  "docs/images/power-outages-3.1.4-mobile-light.png",
  "docs/images/power-outages-3.1.3-availability-50-50.png",
  "docs/images/power-outages-3.1.3-availability-rings-order.png",
  "docs/images/power-outages-3.1.3-availability-hover-today.png",
  "docs/images/power-outages-3.1.3-availability-hover-month.png",
  "docs/images/power-outages-3.1.3-availability-hover-year.png",
  "docs/images/power-outages-3.1.3-availability-values-counts.png",
  "docs/images/power-outages-3.1.3-statistics-headers.png",
  "docs/images/power-outages-3.1.3-last-outage-duration.png",
  "docs/images/power-outages-3.1.3-mobile.png",
  "docs/images/power-outages-3.1.2-halcyon-dark.png",
  "docs/images/power-outages-3.1.2-ha-default-dark.png",
  "docs/images/power-outages-3.1.2-history-icon.png",
  "docs/images/power-outages-3.1.2-history-expanded.png",
  "docs/images/power-outages-3.1.2-history-collapsed.png",
  "docs/images/power-outages-3.1.2-history-after-refresh.png",
  "docs/images/power-outages-3.1.2-availability-halcyon-dark.png",
  "docs/images/power-outages-3.1.2-availability-halcyon-light.png",
  "docs/images/power-outages-3.1.2-availability-ha-default-dark.png",
  "docs/images/power-outages-3.1.2-availability-ha-default-light.png",
  "docs/images/power-outages-3.1.2-availability-mobile.png",
  "docs/images/power-outages-3.1.2-mobile-clock-refresh.png",
  "docs/images/power-outages-3.1.1-halcyon-dark.png",
  "docs/images/power-outages-3.1.1-ha-default-dark.png",
  "docs/images/power-outages-3.1.1-source-outage-tiles.png",
  "docs/images/power-outages-3.1.1-runtime-expanded.png",
  "docs/images/power-outages-3.1.1-runtime-collapsed.png",
  "docs/images/power-outages-3.1.1-availability-panel.png",
  "docs/images/power-outages-3.1.1-statistics-panel.png",
  "docs/images/power-outages-3.1.1-mobile.png",
  "docs/images/power-outages-3.1-halcyon-dark-outage.png",
  "docs/images/power-outages-3.1-halcyon-light.png",
  "docs/images/power-outages-3.1-ha-default-dark.png",
  "docs/images/power-outages-3.1-runtime-normal.png",
  "docs/images/power-outages-3.1-runtime-outage.png",
  "docs/images/power-outages-3.1-availability-panel.png",
  "docs/images/power-outages-3.1-statistics-panel.png",
  "docs/images/power-outages-3.1-editor-visibility-order.png",
  "docs/images/power-outages-3.1-hidden-tile.png",
  "docs/images/power-outages-3.1-custom-order.png",
  "docs/images/power-outages-halcyon.png",
  "docs/images/power-outages-home-assistant.png",
  "docs/images/power-outages-halcyon-light.png",
  "docs/images/power-outages-ha-default-dark.png",
  "docs/images/power-outages-runtime-editor-halcyon.png",
  "docs/images/power-outages-runtime-editor-ha-dark.png",
  "docs/images/power-outages-runtime-editor-ha-light.png",
  "docs/images/power-outages-editor-mobile.png",
  "docs/images/power-outages-soc-single.png",
  "docs/images/power-outages-soc-multiple.png",
  "docs/images/power-outages-notifications-outage-restore.png",
];
for (const [name, file] of [["README.md", readme], ["README.pl.md", readmePl]]) {
  check(file.includes(pkg.version), `${name} documents current version ${pkg.version}`);
  check(file.includes(`](${mainShot})`), `${name} embeds the main Halcyon screenshot`);
  check(file.includes(`](${fallbackShot})`), `${name} embeds the Home Assistant fallback screenshot`);
  check(file.includes(`(${halcyonRepo})`), `${name} credits Halcyon with the repository link`);
  check(file.includes("[docs/TECHNICAL.md](docs/TECHNICAL.md)"), `${name} links the technical reference`);
  check(file.includes("[CREDITS.md](CREDITS.md)"), `${name} links CREDITS.md`);
  check(file.includes("(LICENSE)"), `${name} links the licence`);
}
for (const section of ["## What you get", "## Installation", "### Requirements", "### HACS or Home Assistant Marketplace", "### Manual installation", "## Configuration", "## Battery backup time", "## Add the card to your dashboard", "## Appearance", "## Notifications", "## FAQ and troubleshooting", "## Updating", "## Credits", "## License"]) {
  check(readme.includes(section), `README section ${section}`);
}
for (const section of ["## Najważniejsze funkcje", "## Instalacja", "### Wymagania", "### HACS lub Home Assistant Marketplace", "### Instalacja ręczna", "## Konfiguracja", "## Czas podtrzymania", "## Dodanie karty do dashboardu", "## Wygląd", "## Powiadomienia", "## Najczęstsze pytania i rozwiązywanie problemów", "## Aktualizacja", "## Podziękowania", "## Licencja"]) {
  check(readmePl.includes(section), `Polish README section ${section}`);
}
const headings = (text) => [...text.matchAll(/^(#+) /gm)].map((match) => match[1].length);
check(JSON.stringify(headings(readme)) === JSON.stringify(headings(readmePl)), "English and Polish README have the same heading structure");
for (const file of [readme, readmePl]) {
  for (const internal of ["## Entities", "## Services", "## Architecture", "## Development"]) {
    check(!file.includes(internal), `main README omits internal section ${internal}`);
  }
  check((file.match(/^```/gm) || []).length === 2, "README has one short optional YAML example");
  for (const expected of [
    "capacity_source: manual",
    "capacity_value: 16",
    "capacity_unit: kWh",
    "soc_entity: sensor.battery_soc",
    "load_entity: sensor.house_load_power",
    "min_soc_source: manual",
    "max_soc_source: manual",
    "power_outages/runtime_calculate",
    "runtime_entity: sensor.power_outages_battery_runtime",
    "layout:",
    "order: [power_source, outage_status, battery_runtime, history, availability, statistics]",
    "hidden: []",
    "Widoczność i kolejność",
  ]) {
    check(file.includes(expected), `README documents ${expected}`);
  }
  for (const removed of ["deye_se_f16_c_lv", "sensor.deye_falownik_load_power", "SE-F16-C LV", "efficiency_source"]) {
    check(!file.includes(removed), `README omits removed vendor/profile example ${removed}`);
  }
}
for (const shot of screenshotFiles) {
  check(fs.existsSync(path.join(root, shot)), `required documentation screenshot exists: ${shot}`);
}
check(credits.includes(halcyonRepo) && credits.includes("M1ck0") && credits.includes(mainShot), "CREDITS.md attributes Halcyon with author, repository and screenshot");
check(read(`docs/release-notes/${pkg.version}.en.md`).includes(halcyonRepo) && read(`docs/release-notes/${pkg.version}.pl.md`).includes(halcyonRepo), "release notes credit Halcyon in both languages");
check(changelog.includes(`## ${pkg.version} — `), "CHANGELOG contains the current version");
check(read("LICENSE").includes("MIT License"), "LICENSE is MIT");

if (problems.length) {
  console.error(`FAIL: ${problems.length} card/package check(s) failed`);
  for (const problem of problems) console.error(` - ${problem}`);
  process.exit(1);
}
console.log(`OK Power Outages Card ${pkg.version}: source/dist integrity, Halcyon fallbacks, layout, schema-3 runtime, notifications, rebuilt visual editor and backend WS surface validated (${optionalUses.length} token uses)`);
