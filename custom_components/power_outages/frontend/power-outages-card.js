/* Power Outages Card — Lovelace card for the Power Outages integration.
 * Visual layer follows Halcyon tokens when a theme provides them and keeps complete
 * Home Assistant / local fallbacks. Battery runtime is configured per card and
 * calculated by the integration through the dedicated power_outages/runtime_calculate
 * WebSocket operation; this file never implements the runtime formula. */
const CARD_VERSION = "2.2.1";
const CARD_TYPE = "power-outages-card";
const EDITOR_TYPE = "power-outages-card-editor";
const STYLE = `/* Power Outages Card — semantic visual layer for Halcyon and plain Home Assistant themes.
 * Each role follows the same hierarchy: real Halcyon token, standard Home Assistant token,
 * then a local/Canvas fallback. No JavaScript theme detection and no theme files are needed. */
:host {
  /* Native type primitives: Home Assistant first, local fallback last. */
  --po-font-base: var(--ha-font-family-body, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif);
  --po-font-heading-base: var(--ha-font-family-heading, var(--po-font-base));
  --po-font-code-base: var(--ha-font-family-code, ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace);
  --po-fs-xs: var(--ha-font-size-xs, 10px);
  --po-fs-s: var(--ha-font-size-s, 12px);
  --po-fs-m: var(--ha-font-size-m, 14px);
  --po-fs-l: var(--ha-font-size-l, 16px);
  --po-fs-xl: var(--ha-font-size-xl, 20px);
  --po-fs-4xl: var(--ha-font-size-4xl, 32px);
  --po-lh-condensed: var(--ha-line-height-condensed, 1.2);
  --po-lh-normal: var(--ha-line-height-normal, 1.5);

  /* Typography roles: Halcyon font/shape/weight tokens -> Home Assistant -> local. */
  --po-font-role: var(--halcyon-font, var(--po-font-base));
  --po-font-heading-role: var(--halcyon-font-display, var(--po-font-heading-base));
  --po-font-number-role: var(--halcyon-number-font, var(--halcyon-num-font, var(--halcyon-font-display, var(--po-font-heading-base))));
  --po-font-code-role: var(--halcyon-font-mono, var(--po-font-code-base));
  --po-label-font: var(--halcyon-label-font, var(--po-font-base));
  --po-fw-body: calc(var(--ha-font-weight-body, var(--ha-font-weight-normal, 400)) + var(--halcyon-weight-shift, 0));
  --po-fw-medium: calc(var(--ha-font-weight-medium, 500) + var(--halcyon-weight-shift, 0));
  --po-fw-semibold: calc(var(--ha-font-weight-semibold, 600) + var(--halcyon-weight-shift, 0));
  --po-fw-bold: calc(var(--ha-font-weight-bold, 700) + var(--halcyon-weight-shift, 0));
  --po-fw-title: calc(var(--ha-font-weight-heading, 650) + var(--halcyon-weight-shift, 0));
  --po-fw-number: calc(var(--halcyon-number-weight, var(--halcyon-num-weight, var(--ha-font-weight-bold, 700))) + var(--halcyon-weight-shift, 0));
  --po-letter-title: var(--halcyon-display-spacing, -0.02em);
  --po-letter-number: var(--halcyon-num-spacing, -0.02em);
  --po-letter-label: var(--halcyon-label-spacing, normal);
  --po-label-case: var(--halcyon-label-case, none);

  /* Surfaces and ink: Halcyon -> Home Assistant -> local/Canvas. */
  --po-surface: var(--halcyon-surface, var(--ha-card-background, var(--card-background-color, Canvas)));
  --po-surface-tile: var(--halcyon-surface-2, color-mix(in srgb, var(--primary-text-color, CanvasText) 6%, var(--po-surface)));
  --po-surface-raised: var(--halcyon-surface-3, color-mix(in srgb, var(--primary-text-color, CanvasText) 12%, var(--po-surface)));
  --po-surface-well: var(--halcyon-bg-2, var(--secondary-background-color, color-mix(in srgb, var(--primary-text-color, CanvasText) 8%, transparent)));
  --po-ink: var(--halcyon-text, var(--primary-text-color, CanvasText));
  --po-ink-strong: var(--halcyon-strong, var(--primary-text-color, CanvasText));
  --po-ink-secondary: var(--halcyon-text-2, var(--secondary-text-color, var(--po-ink)));
  --po-ink-muted: var(--halcyon-muted, var(--secondary-text-color, color-mix(in srgb, var(--po-ink) 72%, var(--po-surface))));
  --po-ink-faint: var(--halcyon-faint, var(--secondary-text-color, color-mix(in srgb, var(--po-ink) 55%, var(--po-surface))));
  --po-line: var(--halcyon-line, var(--ha-card-border-color, var(--divider-color, color-mix(in srgb, var(--po-ink) 18%, transparent))));
  --po-line-soft: color-mix(in srgb, var(--po-line) 62%, transparent);
  --po-hi: var(--halcyon-hi, var(--primary-text-color, CanvasText));
  --po-accent: var(--halcyon-accent, var(--primary-color, var(--accent-color, var(--po-ink))));
  --po-accent-hover: var(--halcyon-accent-2, var(--po-accent));
  --po-accent-pressed: var(--halcyon-accent-3, var(--po-accent-hover));
  --po-accent-ink: var(--halcyon-accent-text, var(--primary-color, var(--po-accent)));
  --po-focus: var(--halcyon-accent-text, var(--primary-color, var(--po-accent)));

  /* Active role shared by highlighted tiles: Halcyon "on" tokens with HA/primary fallback. */
  --po-on: var(--halcyon-on, var(--primary-color, var(--po-accent)));
  --po-on-ink: var(--halcyon-on-ink, var(--halcyon-ink, var(--text-primary-color, var(--po-ink))));
  --po-active-gradient: var(--hx-g, none);
  --po-active-shadow: var(--halcyon-on-shadow, none);
  --po-active-hover: color-mix(in srgb, var(--po-on) 90%, var(--po-ink));
  --po-active-pressed: color-mix(in srgb, var(--po-on) 84%, var(--po-ink));
  --po-surface-pressed: color-mix(in srgb, var(--po-on) 18%, var(--po-surface-raised));

  /* Semantic accents: Halcyon status tokens -> semantic Home Assistant colours -> local. */
  --po-tone-grid: var(--halcyon-blue, var(--info-color, var(--primary-color, #2f6fa8)));
  --po-tone-battery: var(--halcyon-yellow, var(--warning-color, #96721f));
  --po-tone-outage: var(--halcyon-red, var(--error-color, #c6453f));
  --po-tone-ok: var(--halcyon-green, var(--success-color, #2b8a5f));
  --po-tone-neutral: var(--halcyon-muted, var(--secondary-text-color, var(--po-ink-secondary)));
  --po-tone-grid-text: color-mix(in srgb, var(--po-tone-grid) 55%, var(--po-ink-strong));
  --po-tone-battery-text: var(--halcyon-warn-text, var(--warning-color, var(--po-ink-strong)));
  --po-tone-outage-text: color-mix(in srgb, var(--po-tone-outage) 55%, var(--po-ink-strong));
  --po-tone-ok-text: color-mix(in srgb, var(--po-tone-ok) 55%, var(--po-ink-strong));
  --po-tone-neutral-text: color-mix(in srgb, var(--po-tone-neutral) 75%, var(--po-ink-strong));
  --po-live-dot: var(--halcyon-green, var(--success-color, #2b8a5f));

  /* Shape, depth and density. */
  --po-radius-card: var(--ha-card-border-radius, calc(22px * var(--halcyon-round, 1)));
  --po-radius-tile: calc(20px * var(--halcyon-round, 1));
  --po-radius-control: calc(12px * var(--halcyon-round, 1));
  --po-radius-small: calc(var(--po-radius-tile) * 0.55);
  --po-radius-pill: calc(var(--halcyon-pill, 999px) * var(--halcyon-round, 1));
  --po-radius-badge: var(--ha-badge-border-radius, var(--po-radius-pill));
  --po-radius-circle: var(--halcyon-circle, 50%);
  --po-motion-duration: var(--ha-dialog-show-duration, 220ms);
  --po-motion-ease: cubic-bezier(0.4, 0, 0.2, 1);
  --po-border-width: var(--halcyon-line-width, var(--ha-card-border-width, 1px));
  --po-card-shadow: var(--halcyon-card-shadow, var(--ha-card-box-shadow, none));
  --po-tile-shadow: var(--halcyon-tile-shadow, none);
  --po-well-shadow: var(--halcyon-well-shadow, var(--halcyon-tile-shadow, none));
  --po-gap: calc(12px * var(--halcyon-gap, 1));
  --po-pad: calc(16px * var(--halcyon-pad, 1));
  --po-glass-depth: max(0, calc(var(--halcyon-blur, 1) - 1));
  --po-glass-blur: calc(var(--po-glass-depth) * 18px);
  --po-glass-saturation: calc(1 + var(--po-glass-depth) * 1.5);

  display: block;
  color: var(--po-ink);
  font-family: var(--po-font-role);
  font-size: var(--po-fs-m);
  font-weight: var(--po-fw-body);
  line-height: var(--po-lh-normal);
  -webkit-font-smoothing: antialiased;
}

* { box-sizing: border-box; }
[hidden] { display: none !important; }

ha-card.po-card {
  display: block;
  width: 100%;
  min-width: 0;
  container-type: inline-size;
  container-name: po-card;
  overflow: hidden;
  zoom: var(--halcyon-zoom, 1);
  background: var(--po-surface);
  color: var(--po-ink);
  border: var(--po-border-width) solid var(--po-line);
  border-radius: var(--po-radius-card);
  box-shadow: var(--po-card-shadow);
  -webkit-backdrop-filter: blur(var(--po-glass-blur)) saturate(var(--po-glass-saturation));
  backdrop-filter: blur(var(--po-glass-blur)) saturate(var(--po-glass-saturation));
  font-family: var(--po-font-role);
  font-size: var(--po-fs-m);
  font-weight: var(--po-fw-body);
  line-height: var(--po-lh-normal);
}

.po-shell {
  display: flex;
  flex-direction: column;
  width: 100%;
  min-width: 0;
  padding-block: calc(22px * var(--halcyon-pad, 1));
  padding-inline: calc(clamp(10px, 5.64cqw, 22px) * var(--halcyon-pad, 1));
}

/* Header: title left, then a row of independent status pills underneath. */
/* Header mirrors the PowerWalker UPS card: title box, then a top row of pills. */
.po-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: calc(clamp(4px, 2.4cqw, 8px) * var(--halcyon-gap, 1)) calc(clamp(6px, 3.1cqw, 12px) * var(--halcyon-gap, 1));
  min-width: 0;
  min-height: 48px;
  margin: 0 0 calc(clamp(8px, 4.1cqw, 12px) * var(--halcyon-gap, 1));
}
.po-title {
  margin: 0;
  min-width: 0;
  flex: 1 1 0;
  color: var(--po-ink);
  font-family: var(--po-font-heading-role);
  font-size: var(--po-fs-xl);
  font-weight: var(--po-fw-title);
  line-height: var(--po-lh-condensed);
  letter-spacing: var(--po-letter-title);
  overflow-wrap: anywhere;
}
.po-top-row {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: flex-start;
  gap: calc(clamp(2px, 1.3cqw, 8px) * var(--halcyon-gap, 1));
  flex-wrap: wrap;
  min-width: 0;
  padding: 0;
  margin: 0 0 calc(clamp(10px, 4.1cqw, 16px) * var(--halcyon-gap, 1));
  border-bottom: 0;
  font-size: calc(var(--po-fs-m) * 0.9285714286);
}
.po-pill {
  display: inline-flex;
  align-items: center;
  gap: calc(clamp(4px, 1.4cqw, 6px) * var(--halcyon-gap, 1));
  min-height: 28px;
  min-width: 0;
  max-width: 100%;
  padding: 0 calc(clamp(3px, 2.1cqw, 11px) * var(--halcyon-pad, 1));
  margin: 0;
  border: 0;
  border-radius: var(--po-radius-pill);
  background: var(--po-surface-tile);
  box-shadow: var(--po-well-shadow);
  color: var(--po-ink-muted);
  font-family: var(--po-label-font);
  font-size: clamp(var(--po-fs-xs), 4.3cqw, calc(var(--po-fs-m) * 0.9285714286));
  font-weight: var(--po-fw-medium);
  line-height: var(--po-lh-condensed);
  letter-spacing: var(--po-letter-label);
  text-transform: var(--po-label-case);
  white-space: nowrap;
}
.po-pill-text { min-width: 0; color: inherit; overflow-wrap: normal; }
.po-pill-dot {
  flex: none;
  width: clamp(4px, 1.4cqw, 6px);
  height: clamp(4px, 1.4cqw, 6px);
  border-radius: var(--po-radius-circle);
  background: var(--po-ink-muted);
}
.po-pill--ok .po-pill-dot { background: var(--po-live-dot); }
.po-pill--battery { color: var(--po-ink-strong); font-weight: var(--po-fw-semibold); }
.po-pill--battery .po-pill-dot { background: var(--po-tone-battery); }
.po-pill--neutral .po-pill-dot { background: var(--po-ink-muted); }

/* Hero tiles: power source and outage state. */
.po-hero {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: calc(clamp(8px, 2.2cqw, 12px) * var(--halcyon-gap, 1));
  min-width: 0;
}
.po-tile {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  justify-content: space-between;
  gap: 5px;
  min-width: 0;
  min-height: 132px;
  padding: calc(clamp(8px, 8cqw, 11px) * var(--halcyon-pad, 1)) calc(clamp(8px, 9cqw, 13px) * var(--halcyon-pad, 1));
  border: 0;
  border-radius: var(--po-radius-tile);
  background-color: var(--po-surface-tile);
  background-image: none;
  color: var(--po-ink);
  box-shadow: var(--po-tile-shadow);
  container-type: inline-size;
  container-name: po-tile;
  overflow: hidden;
  transition: background-color 0.25s ease, color 0.25s ease, box-shadow 0.25s ease;
}
.po-tile-head {
  display: inline-flex;
  align-items: center;
  gap: calc(7px * var(--halcyon-gap, 1));
  min-width: 0;
  max-width: 100%;
  color: var(--po-ink-muted);
  font-family: var(--po-label-font);
  font-size: var(--po-fs-m);
  font-weight: var(--po-fw-medium);
  line-height: 1.25;
  letter-spacing: var(--po-letter-label);
  text-transform: var(--po-label-case);
}
.po-tile-icon { width: 18px; height: 18px; flex: none; }
.po-tile-name { min-width: 0; overflow-wrap: anywhere; }
.po-tile-value {
  color: inherit;
  font-family: var(--po-font-heading-role);
  font-size: clamp(calc(var(--po-fs-xl) * 1.05), 20cqw, var(--po-fs-4xl, 32px));
  font-weight: var(--po-fw-number);
  line-height: 1;
  letter-spacing: var(--po-letter-number);
  overflow-wrap: anywhere;
}
.po-tile-sub {
  color: var(--po-ink-secondary);
  font-family: var(--po-font-role);
  font-size: var(--po-fs-s);
  font-weight: var(--po-fw-body);
  line-height: 1.3;
  overflow-wrap: anywhere;
}

/* Active role: highlighted source/outage tiles and the available runtime tile. */
.po-tile--active {
  background-color: var(--po-on);
  background-image: var(--po-active-gradient);
  box-shadow: var(--po-active-shadow);
  color: var(--po-on-ink);
}
.po-tile--active .po-tile-head,
.po-tile--active .po-tile-value,
.po-tile--active .po-tile-sub {
  color: var(--po-on-ink);
}

/* Runtime tile: full-width digital clock with h / min / s under the digits. */
.po-runtime-tile {
  --po-runtime-ink: var(--po-ink);
  margin-top: calc(clamp(8px, 2.2cqw, 12px) * var(--halcyon-gap, 1));
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 5px;
  width: 100%;
  min-height: 96px;
  color: var(--po-runtime-ink);
}
.po-runtime-tile.po-tile--active { --po-runtime-ink: var(--po-on-ink); }
.po-runtime-tile .po-tile-head,
.po-runtime-tile .po-tile-name,
.po-runtime-tag { color: var(--po-runtime-ink); }
.po-runtime-tag {
  margin-left: auto;
  flex: none;
  font-size: var(--po-fs-xs);
  font-weight: var(--po-fw-medium);
  letter-spacing: var(--po-letter-label);
  text-transform: var(--po-label-case);
  line-height: 1.25;
}
.po-runtime-clock {
  --po-clock-size: clamp(calc(var(--po-fs-xl) * 1.55), 11cqw, calc(var(--po-fs-xl) * 2.1));
  margin: auto 0;
  width: 100%;
}
.po-runtime-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  min-height: calc(var(--po-fs-xl) * 1.55);
  margin: auto 0 0;
  color: var(--po-runtime-ink);
  font-family: var(--po-font-number-role);
  font-size: clamp(calc(var(--po-fs-xl) * 1.55), 11cqw, calc(var(--po-fs-xl) * 2.1));
  font-weight: var(--po-fw-body);
  line-height: 1;
}
.po-runtime-message {
  display: block;
  width: 100%;
  margin: 0 0 2px;
  color: var(--po-runtime-ink);
  font-family: var(--po-font-role);
  font-size: var(--po-fs-s);
  font-weight: var(--po-fw-medium);
  line-height: 1.3;
  text-align: center;
}

/* Shared clock: HH : MM : SS with unit labels centred under each pair of digits. */
.po-clock {
  display: inline-grid;
  grid-template-columns: max-content auto max-content auto max-content;
  align-items: start;
  justify-content: center;
  column-gap: clamp(2px, 1.2cqw, 5px);
  font-family: var(--po-font-number-role);
  font-variant-numeric: tabular-nums;
  line-height: 1;
  color: inherit;
}
.po-clock-part {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  min-width: 2ch;
}
.po-clock-digits,
.po-clock-sep {
  font-family: var(--po-font-number-role);
  font-size: var(--po-clock-size, var(--po-fs-xl));
  font-weight: var(--po-fw-number);
  line-height: 1;
  letter-spacing: var(--po-letter-number);
  color: inherit;
  white-space: nowrap;
}
.po-clock-label {
  color: inherit;
  font-family: var(--po-label-font);
  font-size: var(--po-fs-xs);
  font-weight: var(--po-fw-medium);
  line-height: 1;
  letter-spacing: var(--po-letter-label);
  text-align: center;
  white-space: nowrap;
}

/* Sections */
.po-content {
  display: flex;
  flex-direction: column;
  gap: calc(16px * var(--halcyon-gap, 1));
  min-width: 0;
  margin-top: calc(clamp(10px, 4.1cqw, 16px) * var(--halcyon-gap, 1));
}
.po-section {
  display: flex;
  flex-direction: column;
  gap: calc(10px * var(--halcyon-gap, 1));
  min-width: 0;
}
.po-section-title {
  margin: 0;
  color: var(--po-ink-muted);
  font-family: var(--po-label-font);
  font-size: var(--po-fs-xs);
  font-weight: var(--po-fw-semibold);
  line-height: var(--po-lh-condensed);
  letter-spacing: var(--po-letter-label);
  text-transform: var(--po-label-case);
}

/* Recent outages: one unified surface panel with an accessible disclosure header. */
.po-panel {
  min-width: 0;
  border-radius: var(--po-radius-tile);
  background: var(--po-surface-tile);
  box-shadow: var(--po-tile-shadow);
}
.po-panel-heading {
  margin: 0;
  min-width: 0;
  font: inherit;
}
.po-panel-head {
  display: flex;
  align-items: center;
  gap: calc(10px * var(--halcyon-gap, 1));
  width: 100%;
  min-height: 56px;
  padding: calc(10px * var(--halcyon-pad, 1)) calc(14px * var(--halcyon-pad, 1));
  border: 0;
  border-radius: var(--po-radius-tile);
  background: var(--po-surface-tile);
  color: var(--po-ink-strong);
  font: inherit;
  text-align: left;
  cursor: pointer;
}
.po-history-toggle[aria-expanded="true"] { border-radius: var(--po-radius-tile) var(--po-radius-tile) 0 0; }
.po-history-toggle:focus-visible {
  outline: 2px solid var(--po-focus);
  outline-offset: 2px;
}
.po-history-icon,
.po-history-chevron {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
}
.po-history-icon { color: var(--po-accent-ink); }
.po-history-icon svg { width: 19px; height: 19px; display: block; }
.po-history-chevron {
  width: 28px;
  height: 28px;
  margin-left: auto;
  border-radius: var(--po-radius-circle);
  background: var(--po-surface-raised);
  color: var(--po-ink-strong);
  box-shadow: var(--po-well-shadow);
  transform: rotate(0deg);
}
.po-history-chevron svg { width: 18px; height: 18px; display: block; }
.po-history-toggle[aria-expanded="false"] .po-history-chevron { transform: rotate(180deg); }
.po-panel-title {
  margin: 0;
  flex: 1 1 auto;
  min-width: 0;
  color: var(--po-ink-strong);
  font-family: var(--po-font-heading-role);
  font-size: var(--po-fs-m);
  font-weight: var(--po-fw-title);
  line-height: var(--po-lh-condensed);
  letter-spacing: var(--po-letter-title);
  overflow-wrap: anywhere;
}
.po-terminal {
  min-width: 0;
  padding: calc(13px * var(--halcyon-pad, 1)) calc(10px * var(--halcyon-pad, 1)) calc(11px * var(--halcyon-pad, 1));
  border-top: var(--po-border-width) solid var(--po-line);
  border-radius: 0 0 var(--po-radius-tile) var(--po-radius-tile);
  background: var(--po-surface-tile);
  color: var(--po-ink-muted);
  font-family: var(--po-font-role);
  font-size: var(--po-fs-s);
  line-height: 1.45;
}
.po-event-list { display: flex; flex-direction: column; min-width: 0; }
.po-event {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  column-gap: calc(12px * var(--halcyon-gap, 1));
  min-width: 0;
  margin: 0;
  padding: calc(8px * var(--halcyon-pad, 1)) calc(6px * var(--halcyon-pad, 1));
  border-radius: var(--po-radius-small);
}
.po-event + .po-event { border-top: 1px solid var(--po-line); }
.po-event-times {
  display: grid;
  grid-template-columns: max-content minmax(0, 1fr);
  align-items: baseline;
  column-gap: calc(10px * var(--halcyon-gap, 1));
  row-gap: 2px;
  min-width: 0;
}
.po-event-key {
  min-width: 0;
  color: var(--po-ink-muted);
  font-family: var(--po-label-font);
  font-size: var(--po-fs-xs);
  font-weight: var(--po-fw-medium);
  line-height: 1.45;
  letter-spacing: var(--po-letter-label);
  text-transform: var(--po-label-case);
  white-space: nowrap;
}
.po-event-value {
  min-width: 0;
  color: var(--po-ink);
  font-family: var(--po-font-number-role);
  font-size: var(--po-fs-s);
  font-weight: var(--po-fw-number);
  font-variant-numeric: tabular-nums;
  letter-spacing: var(--po-letter-number);
  line-height: 1.45;
  overflow-wrap: anywhere;
}
.po-event-side {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: calc(6px * var(--halcyon-gap, 1));
  min-width: 0;
}
.po-event-duration { --po-clock-size: var(--po-fs-l); color: var(--po-ink); }
.po-event-duration-empty {
  color: var(--po-ink-muted);
  font-family: var(--po-font-number-role);
  font-size: var(--po-fs-l);
  line-height: 1;
}
.po-badge {
  display: inline-flex;
  align-items: center;
  gap: calc(5px * var(--halcyon-gap, 1));
  min-height: 22px;
  max-width: 100%;
  padding: 0 calc(clamp(3px, 2.1cqw, 9px) * var(--halcyon-pad, 1));
  border: 0;
  border-radius: var(--po-radius-badge);
  background: var(--po-surface-tile);
  box-shadow: var(--po-well-shadow);
  color: var(--po-ink-muted);
  font-family: var(--po-label-font);
  font-size: var(--po-fs-xs);
  font-weight: var(--po-fw-medium);
  line-height: var(--po-lh-condensed);
  letter-spacing: var(--po-letter-label);
  text-transform: var(--po-label-case);
  white-space: nowrap;
}
.po-badge-dot {
  flex: none;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
}
.po-badge--ongoing { color: var(--po-ink-strong); font-weight: var(--po-fw-semibold); }
.po-badge--ongoing .po-badge-dot { background: var(--po-tone-outage); }
.po-empty {
  margin: 0;
  padding: 14px calc(8px * var(--halcyon-pad, 1));
  color: var(--po-ink-secondary);
  font-family: var(--po-font-role);
  font-size: var(--po-fs-s);
  text-align: center;
}
.po-more {
  margin: 0;
  color: var(--po-ink-muted);
  font-size: var(--po-fs-s);
  text-align: right;
}

/* Supply availability: three load-style tiles in one row on regular widths. */
.po-availability {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: calc(10px * var(--halcyon-gap, 1));
  align-items: stretch;
  min-width: 0;
}
.po-period {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  justify-content: space-between;
  gap: calc(6px * var(--halcyon-gap, 1));
  min-width: 0;
  min-height: 132px;
  padding: calc(clamp(8px, 8cqw, 11px) * var(--halcyon-pad, 1)) calc(clamp(8px, 9cqw, 13px) * var(--halcyon-pad, 1));
  border: 0;
  border-radius: var(--po-radius-tile);
  background-color: var(--po-surface-tile);
  background-image: none;
  color: var(--po-ink);
  box-shadow: var(--po-tile-shadow);
  container-type: inline-size;
  container-name: po-tile;
  transition: background-color 0.25s ease, color 0.25s ease, box-shadow 0.25s ease;
  overflow: hidden;
}
.po-period .po-tile-head {
  color: var(--po-ink-muted);
  font-family: var(--po-label-font);
  font-size: var(--po-fs-m);
  font-weight: var(--po-fw-medium);
  line-height: var(--po-lh-condensed);
  letter-spacing: var(--po-letter-label);
  text-transform: var(--po-label-case);
}
.po-period .po-tile-name { overflow-wrap: normal; }
.po-period-reading {
  display: inline-flex;
  align-items: baseline;
  gap: 3px;
  min-width: 0;
  max-width: 100%;
  margin-top: auto;
  color: inherit;
  line-height: 1;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}
.po-period-value {
  color: inherit;
  font-family: var(--po-font-heading-role);
  font-size: clamp(calc(var(--po-fs-xl) * 1.05), 20cqw, var(--po-fs-4xl, 32px));
  font-weight: var(--po-fw-number);
  line-height: 1;
  letter-spacing: var(--po-letter-number);
  font-variant-numeric: tabular-nums;
}
.po-period[data-state="unavailable"] .po-period-value {
  color: var(--po-ink-muted);
  font-weight: var(--po-fw-body);
}
.po-period-summary {
  display: flex;
  align-items: flex-start;
  gap: calc(6px * var(--halcyon-gap, 1));
  min-width: 0;
  max-width: 100%;
  color: var(--po-ink);
  font-family: var(--po-font-role);
  font-size: var(--po-fs-s);
  font-weight: var(--po-fw-medium);
  line-height: 1.3;
  overflow-wrap: anywhere;
}
.po-period-summary-text { min-width: 0; overflow-wrap: anywhere; }
.po-status-dot {
  flex: none;
  width: 7px;
  height: 7px;
  margin-top: 0.36em;
  border-radius: 50%;
  background: var(--po-tone-neutral);
}
.po-period[data-tone="ok"] .po-status-dot { background: var(--po-tone-ok); }
.po-period[data-tone="warn"] .po-status-dot { background: var(--po-tone-battery); }
.po-period[data-tone="bad"] .po-status-dot { background: var(--po-tone-outage); }
.po-period[data-state="unavailable"] .po-status-dot { background: var(--po-tone-neutral); }
.po-notes {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin: 0;
  padding: 8px calc(10px * var(--halcyon-pad, 1));
  list-style: none;
  border-radius: var(--po-radius-control);
  border: 1px solid color-mix(in srgb, var(--po-tone-battery) 26%, transparent);
  background: color-mix(in srgb, var(--po-tone-battery) 9%, transparent);
  color: var(--po-ink-secondary);
  font-size: var(--po-fs-s);
}
.po-notes li { display: flex; align-items: flex-start; gap: 6px; }
.po-note-icon { width: 15px; height: 15px; flex: none; margin-top: 1px; color: var(--po-tone-battery-text); }

/* Outage statistics: three compact metric tiles. */
.po-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: calc(10px * var(--halcyon-gap, 1));
  align-items: stretch;
  min-width: 0;
}
.po-stat {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  justify-content: space-between;
  gap: calc(8px * var(--halcyon-gap, 1));
  min-width: 0;
  min-height: 96px;
  padding: calc(10px * var(--halcyon-pad, 1)) calc(12px * var(--halcyon-pad, 1));
  border: 0;
  border-radius: var(--po-radius-tile);
  background-color: var(--po-surface-tile);
  background-image: none;
  color: var(--po-ink);
  box-shadow: var(--po-tile-shadow);
  container-type: inline-size;
  container-name: po-tile;
  transition: background-color 0.25s ease, color 0.25s ease, box-shadow 0.25s ease;
  overflow: hidden;
}
.po-stat .po-tile-head {
  color: var(--po-ink-muted);
  font-family: var(--po-label-font);
  font-size: var(--po-fs-m);
  font-weight: var(--po-fw-medium);
  line-height: 1.25;
  letter-spacing: var(--po-letter-label);
  text-transform: var(--po-label-case);
}
.po-stat-reading {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 3px;
  min-width: 0;
  max-width: 100%;
  color: inherit;
  line-height: 1.05;
  font-variant-numeric: tabular-nums;
}
.po-stat-reading--last {
  flex-direction: column;
  align-items: flex-start;
  flex-wrap: nowrap;
  gap: 3px;
}
.po-stat-date {
  color: inherit;
  font-family: var(--po-font-number-role);
  font-size: clamp(var(--po-fs-l), 9.5cqw, calc(var(--po-fs-xl) * 1.1));
  font-weight: var(--po-fw-number);
  line-height: 1.05;
  letter-spacing: var(--po-letter-number);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.po-stat-time {
  color: inherit;
  font-family: var(--po-font-number-role);
  font-size: var(--po-fs-l);
  font-weight: var(--po-fw-number);
  line-height: 1.05;
  letter-spacing: var(--po-letter-number);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.po-stat-clock {
  --po-clock-size: clamp(calc(var(--po-fs-xl) * 1), 12cqw, calc(var(--po-fs-xl) * 1.5));
}
.po-stat-number {
  min-width: 0;
  color: inherit;
  font-family: var(--po-font-number-role);
  font-size: clamp(calc(var(--po-fs-xl) * 0.95), 11cqw, calc(var(--po-fs-xl) * 1.4));
  font-weight: var(--po-fw-number);
  line-height: 1.05;
  letter-spacing: var(--po-letter-number);
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
}
.po-stat-unit {
  flex: none;
  color: var(--po-ink-muted);
  font-family: var(--po-label-font);
  font-size: var(--po-fs-m);
  font-weight: var(--po-fw-semibold);
  line-height: 1.1;
  letter-spacing: var(--po-letter-label);
}
.po-stat-total-time {
  color: var(--po-ink);
  font-family: var(--po-font-number-role);
  font-size: var(--po-fs-l);
  font-weight: var(--po-fw-number);
  line-height: 1.05;
  letter-spacing: var(--po-letter-number);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.po-stat-sub {
  color: var(--po-ink-secondary);
  font-family: var(--po-font-role);
  font-size: var(--po-fs-s);
  font-weight: var(--po-fw-body);
  line-height: 1.3;
  overflow-wrap: anywhere;
}
.po-stat-empty {
  color: var(--po-ink-muted);
  font-family: var(--po-font-number-role);
  font-size: clamp(calc(var(--po-fs-xl) * 0.95), 11cqw, calc(var(--po-fs-xl) * 1.4));
  font-weight: var(--po-fw-body);
  line-height: 1.05;
}

/* Empty integration state */
.po-unavailable {
  align-items: center;
  text-align: center;
  gap: calc(8px * var(--halcyon-gap, 1));
  padding: calc(var(--po-pad) * 1.6) var(--po-pad);
}
.po-empty-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 42px;
  height: 42px;
  border-radius: 50%;
  color: var(--po-ink-secondary);
  background: var(--po-surface-well);
  box-shadow: var(--po-well-shadow);
}
.po-empty-icon svg { width: 23px; height: 23px; }
.po-empty-title {
  margin: 4px 0 0;
  color: var(--po-ink-strong);
  font-family: var(--po-font-heading-role);
  font-size: var(--po-fs-l);
  font-weight: var(--po-fw-semibold);
  line-height: var(--po-lh-condensed);
  letter-spacing: var(--po-letter-title);
}
.po-empty-hint { margin: 0; color: var(--po-ink-muted); font-size: var(--po-fs-s); line-height: var(--po-lh-normal); max-width: 46ch; }

/* Compact configuration */
.po-card--compact .po-shell {
  padding-block: calc(14px * var(--halcyon-pad, 1));
  padding-inline: calc(clamp(8px, 4.5cqw, 16px) * var(--halcyon-pad, 1));
}
.po-card--compact .po-head { min-height: 40px; }
.po-card--compact .po-title { font-size: var(--po-fs-l); }
.po-card--compact .po-tile,
.po-card--compact .po-period {
  min-height: 108px;
  padding: calc(clamp(6px, 6cqw, 9px) * var(--halcyon-pad, 1)) calc(clamp(6px, 7cqw, 10px) * var(--halcyon-pad, 1));
}
.po-card--compact .po-stat { min-height: 84px; padding: calc(8px * var(--halcyon-pad, 1)) calc(10px * var(--halcyon-pad, 1)); }
.po-card--compact .po-runtime-tile { min-height: 84px; }
.po-card--compact .po-content { gap: calc(12px * var(--halcyon-gap, 1)); }
.po-card--compact .po-section { gap: calc(8px * var(--halcyon-gap, 1)); }
.po-card--compact .po-event { padding: calc(6px * var(--halcyon-pad, 1)) calc(4px * var(--halcyon-pad, 1)); }

/* Theme-driven hover feedback for read-only surfaces. */
@media (hover: hover) {
  .po-tile:not(.po-tile--active):hover,
  .po-period:hover,
  .po-stat:hover { background-color: var(--po-surface-raised); }
  .po-tile--active:hover { background-color: var(--po-active-hover); }
  .po-history-toggle:hover { background-color: var(--po-surface-raised); }
  .po-event:hover { background-color: color-mix(in srgb, var(--po-hi) 5%, transparent); }
  .po-field input:hover,
  .po-field select:hover { border-color: var(--po-accent-hover); }
}

/* Local responsive layout driven only by the card's own width. */
@container po-card (max-width: 460px) {
  .po-availability { grid-template-columns: minmax(0, 1fr); }
}
@container po-card (max-width: 430px) {
  .po-stats { grid-template-columns: minmax(0, 1fr); }
  .po-event { grid-template-columns: minmax(0, 1fr); row-gap: calc(8px * var(--halcyon-gap, 1)); }
  .po-event-side {
    flex-direction: row-reverse;
    align-items: center;
    justify-content: space-between;
    width: 100%;
  }
}
@container po-card (max-width: 300px) {
  .po-hero { grid-template-columns: minmax(0, 1fr); }
  .po-tile { min-height: 112px; }
}
@container po-tile (max-width: 150px) {
  .po-period .po-tile-head,
  .po-stat .po-tile-head {
    font-size: clamp(var(--po-fs-s), 11cqw, var(--po-fs-m));
    line-height: var(--po-lh-condensed);
  }
  .po-period .po-tile-name,
  .po-stat .po-tile-name { overflow-wrap: anywhere; }
}

@media (prefers-contrast: more), (prefers-reduced-transparency: reduce) {
  .po-card { -webkit-backdrop-filter: none !important; backdrop-filter: none !important; }
  .po-tile--active { background-image: none !important; }
}
@media (forced-colors: active) {
  .po-card { -webkit-backdrop-filter: none !important; backdrop-filter: none !important; box-shadow: none !important; }
  .po-tile--active {
    background-color: Highlight !important;
    background-image: none !important;
    box-shadow: none !important;
    color: HighlightText !important;
  }
  .po-tile--active .po-tile-head,
  .po-tile--active .po-tile-value,
  .po-tile--active .po-tile-sub,
  .po-tile--active .po-runtime-clock,
  .po-tile--active .po-clock-digits,
  .po-tile--active .po-clock-sep,
  .po-tile--active .po-clock-label { color: HighlightText !important; }
  .po-pill--ok .po-pill-dot { background: Highlight !important; }
}
@media (prefers-reduced-motion: no-preference) {
  .po-tile,
  .po-period,
  .po-stat,
  .po-event,
  .po-field input,
  .po-field select {
    transition: background-color 160ms ease, border-color 160ms ease, color 160ms ease;
  }
  .po-badge--ongoing .po-badge-dot { animation: po-pulse 1.8s ease-in-out infinite; }
  .po-history-chevron { transition: transform var(--po-motion-duration) var(--po-motion-ease); }
  .po-history-toggle { transition: background-color 160ms ease, border-radius 160ms ease; }
}
@media (prefers-reduced-motion: reduce) {
  .po-tile,
  .po-period,
  .po-stat,
  .po-event,
  .po-field input,
  .po-field select { transition: none !important; }
  .po-history-chevron { transition: none !important; }
  .po-history-toggle { transition: none !important; }
  .po-badge--ongoing .po-badge-dot { animation: none !important; }
}
@keyframes po-pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.45; transform: scale(0.8); }
}

/* Visual editor */
.po-editor {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 16px;
  container-type: inline-size;
  container-name: po-editor;
  color: var(--po-ink);
  font-family: var(--po-font-role);
  font-size: var(--ha-font-size-m, 14px);
}
.po-editor-title {
  margin: 0;
  font-family: var(--po-font-heading-role);
  font-size: var(--ha-font-size-l, 16px);
  font-weight: var(--po-fw-title);
  color: var(--po-ink-strong);
}
.po-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  color: var(--po-ink-secondary);
  font-size: var(--ha-font-size-s, 12px);
}
.po-field input[type="text"],
.po-field input[type="number"],
.po-field select {
  width: 100%;
  min-width: 0;
  padding: 8px 10px;
  border-radius: var(--po-radius-control);
  border: 1px solid var(--po-line);
  background: var(--po-surface-tile);
  color: var(--po-ink);
  font: inherit;
  font-size: var(--ha-font-size-m, 14px);
}
.po-field input::placeholder { color: var(--po-ink-muted); opacity: 1; }
.po-field input:active,
.po-field select:active { border-color: var(--po-accent-pressed); }
.po-field input:focus-visible,
.po-field select:focus-visible,
.po-field--check input:focus-visible {
  outline: 2px solid var(--po-focus);
  outline-offset: 2px;
  border-color: var(--po-focus);
}
.po-field--check {
  flex-direction: row;
  align-items: center;
  gap: 8px;
  color: var(--po-ink);
  font-size: var(--ha-font-size-m, 14px);
}
.po-field--check input { accent-color: var(--po-on); width: 16px; height: 16px; margin: 0; }
.po-field--check input:focus-visible { border-radius: 4px; }
.po-editor-section {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--po-line);
}
.po-editor-section-title {
  margin: 0;
  font-family: var(--po-font-heading-role);
  font-size: var(--ha-font-size-m, 14px);
  font-weight: var(--po-fw-title);
  color: var(--po-ink-strong);
}
.po-runtime-fields,
.po-runtime-calculated {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.po-runtime-section ha-entity-picker {
  display: block;
  width: 100%;
}
.po-field-label {
  color: var(--po-ink-secondary);
  font-size: var(--ha-font-size-s, 12px);
}
.po-field-help {
  margin: 0;
  color: var(--po-ink-muted);
  font-size: var(--ha-font-size-s, 12px);
  line-height: 1.35;
}
.po-field input:invalid { border-color: var(--po-focus); }
.po-editor-note {
  margin: 0;
  color: var(--po-ink-muted);
  font-size: var(--ha-font-size-s, 12px);
}
.po-runtime-section-description {
  margin: 0;
  color: var(--po-ink-muted);
  font-size: var(--ha-font-size-s, 12px);
  line-height: 1.4;
}
.po-runtime-group {
  display: flex;
  flex-direction: column;
  gap: calc(10px * var(--halcyon-gap, 1));
  min-width: 0;
  margin: 0;
  padding: calc(12px * var(--halcyon-pad, 1));
  border: var(--po-border-width) solid var(--po-line-soft);
  border-radius: var(--po-radius-control);
  background: var(--po-surface-tile);
}
.po-runtime-group-title {
  padding: 0 calc(4px * var(--halcyon-pad, 1));
  color: var(--po-ink-strong);
  font-family: var(--po-font-heading-role);
  font-size: var(--po-fs-s);
  font-weight: var(--po-fw-title);
  letter-spacing: var(--po-letter-title);
}
.po-runtime-group .po-field { min-width: 0; }
.po-runtime-group .po-field-label { overflow-wrap: anywhere; }
.po-runtime-advanced {
  min-width: 0;
  border: var(--po-border-width) solid var(--po-line-soft);
  border-radius: var(--po-radius-control);
  background: var(--po-surface-tile);
}
.po-runtime-advanced-summary {
  display: flex;
  flex-direction: column;
  gap: calc(2px * var(--halcyon-gap, 1));
  padding: calc(10px * var(--halcyon-pad, 1)) calc(12px * var(--halcyon-pad, 1));
  border-radius: var(--po-radius-control);
  color: var(--po-ink-strong);
  font-family: var(--po-font-heading-role);
  font-size: var(--po-fs-s);
  font-weight: var(--po-fw-title);
  cursor: pointer;
  overflow-wrap: anywhere;
}
.po-runtime-advanced-summary:focus-visible {
  outline: 2px solid var(--po-focus);
  outline-offset: 2px;
}
.po-runtime-advanced:not([open]) > .po-runtime-advanced-body { display: none; }
.po-runtime-advanced-body {
  display: flex;
  flex-direction: column;
  gap: calc(10px * var(--halcyon-gap, 1));
  min-width: 0;
  max-width: 100%;
  padding: calc(10px * var(--halcyon-pad, 1)) calc(12px * var(--halcyon-pad, 1)) calc(12px * var(--halcyon-pad, 1));
  border-top: var(--po-border-width) solid var(--po-line-soft);
}
.po-runtime-advanced-body > * { min-width: 0; max-width: 100%; }
.po-runtime-profile,
.po-runtime-sources,
.po-runtime-warning {
  display: flex;
  flex-direction: column;
  gap: calc(6px * var(--halcyon-gap, 1));
  min-width: 0;
  padding: calc(10px * var(--halcyon-pad, 1)) calc(12px * var(--halcyon-pad, 1));
  border-radius: var(--po-radius-control);
  background: var(--po-surface);
  color: var(--po-ink);
}
.po-runtime-profile-title,
.po-runtime-warning-title {
  margin: 0;
  color: var(--po-ink-strong);
  font-family: var(--po-font-heading-role);
  font-size: var(--po-fs-s);
  font-weight: var(--po-fw-title);
  overflow-wrap: anywhere;
}
.po-runtime-warning { border-left: 3px solid var(--po-tone-battery); }
.po-runtime-profile-list,
.po-runtime-sources-list {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: calc(4px * var(--halcyon-gap, 1));
  margin: 0;
  padding: 0;
}
.po-runtime-profile-row,
.po-runtime-source-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: calc(8px * var(--halcyon-gap, 1));
  min-width: 0;
}
.po-runtime-profile-row dt,
.po-runtime-source-row dt {
  color: var(--po-ink-muted);
  font-size: var(--po-fs-s);
  overflow-wrap: anywhere;
}
.po-runtime-profile-row dd,
.po-runtime-source-row dd {
  margin: 0;
  color: var(--po-ink);
  font-family: var(--po-font-number-role);
  font-size: var(--po-fs-s);
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
}
.po-runtime-profile-basis { overflow-wrap: anywhere; }
.po-runtime-field ha-entity-picker { width: 100%; min-width: 0; }
@container po-editor (max-width: 380px) {
  .po-editor { padding: 12px; }
  .po-runtime-profile-row,
  .po-runtime-source-row { grid-template-columns: minmax(0, 1fr); gap: 2px; }
}
`;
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
// Defaults are assumptions shown as such; they are not inverter measurements.
const RUNTIME_DEFAULT_MIN_SOC = 10;
const RUNTIME_DEFAULT_EFFICIENCY = 95;
const RUNTIME_PROPOSAL_NUMBERS = {
  min_soc: RUNTIME_DEFAULT_MIN_SOC,
  efficiency: RUNTIME_DEFAULT_EFFICIENCY,
};
const RUNTIME_NUMBER_RANGES = {
  capacity_kwh: { min: 0.01, max: 1000, step: 0.1 },
  min_soc: { min: 0, max: 100, step: 0.1 },
  efficiency: { min: 0.01, max: 100, step: 0.1 },
  soc_value: { min: 0, max: 100, step: 0.1 },
  modules: { min: 1, max: 64, step: 1 },
  nominal_voltage_v: { min: 0.1, max: 10000, step: 0.1 },
  capacity_ah: { min: 0.1, max: 100000, step: 0.1 },
  module_energy_kwh: { min: 0.01, max: 1000, step: 0.1 },
};
const RUNTIME_STRING_FIELDS = [
  "runtime_entity",
  "load_entity",
  "soc_source",
  "soc_entity",
  "capacity_source",
  "profile",
  "capacity_entity",
  "capacity_calculation",
  "nominal_voltage_entity",
  "capacity_ah_entity",
  "capacity_ah_scope",
  "module_energy_entity",
  "capacity_topology",
  "min_soc_source",
  "min_soc_entity",
  "efficiency_source",
  "efficiency_entity",
];
const RUNTIME_NUMBER_FIELDS = [
  "capacity_kwh",
  "min_soc",
  "efficiency",
  "soc_value",
  "modules",
  "nominal_voltage_v",
  "capacity_ah",
  "module_energy_kwh",
];
const RUNTIME_ENTITY_FIELDS = [
  "runtime_entity",
  "load_entity",
  "soc_entity",
  "capacity_entity",
  "nominal_voltage_entity",
  "capacity_ah_entity",
  "module_energy_entity",
  "min_soc_entity",
  "efficiency_entity",
];
const RUNTIME_ENTITY_DOMAINS = {
  runtime_entity: ["sensor"],
  load_entity: ["sensor"],
  soc_entity: ["sensor"],
  capacity_entity: ["sensor"],
  nominal_voltage_entity: ["sensor"],
  capacity_ah_entity: ["sensor"],
  module_energy_entity: ["sensor"],
  min_soc_entity: ["sensor", "number"],
  efficiency_entity: ["sensor", "number"],
};
const SOC_SOURCES = ["entity", "manual"];
const CAPACITY_SOURCES = ["auto", "entity", "calculated", "manual"];
const CAPACITY_CALCULATIONS = ["voltage_ah", "modules_x_energy"];
const CAPACITY_SCOPES = ["bank", "module"];
const CAPACITY_TOPOLOGIES = ["parallel", "series"];
const MIN_SOC_SOURCES = ["default", "manual", "entity"];
const EFFICIENCY_SOURCES = ["default", "manual", "entity"];
// Presentation-only fallback; the integration remains the authority for
// recognition, profile data and calculations and returns available_profiles.
const RUNTIME_PROFILE_FALLBACK = [
  {
    id: "deye_se_f16_c_lv",
    manufacturer: "Deye",
    model: "SE-F16-C LV",
    chemistry: "LiFePO4",
    nominal_voltage_v: 51.2,
    nominal_capacity_ah: 314,
    nominal_energy_kwh: 16.0768,
    catalog_capacity_kwh: 16,
    usable_energy_kwh: 14.4,
    calculation_capacity_kwh: 16,
    default_min_soc_percent: 10,
    default_modules: 1,
    topology: "parallel",
  },
];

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
    editor_runtime_section: "Battery backup time",
    editor_runtime_description: "Choose how to estimate how long the house runs on battery during a grid outage.",
    editor_runtime_mode: "Operating mode",
    editor_runtime_mode_hint: "Choose how the card determines the battery backup time. The integration performs all calculations and model recognition.",
    editor_runtime_mode_sensor: "Existing runtime sensor",
    editor_runtime_mode_calculated: "Automatic calculation",
    editor_runtime_mode_disabled: "Disabled",
    editor_runtime_entity_label: "Runtime sensor",
    editor_runtime_entity_hint: "Existing sensor that reports the whole-home hold-up time (s, min, h or d). It is shown without recalculation.",
    editor_runtime_calculated_hint: "The integration reads the selected entities, recognises the battery profile when possible and estimates the time at the current load. The result is an estimate, not a guarantee.",
    editor_runtime_measurements_title: "Measurements",
    editor_runtime_storage_title: "Energy storage",
    editor_runtime_advanced_title: "Advanced parameters",
    editor_runtime_advanced_summary_hint: "Default reserve 10 %, efficiency 95 %. Expand to change them.",
    editor_runtime_load_label: "Home load sensor",
    editor_runtime_load_hint: "Instantaneous house load in W or kW with device_class power. Do not use cumulative energy (kWh), grid import or battery power.",
    editor_runtime_soc_source_label: "Current SOC source",
    editor_runtime_soc_source_hint: "Prefer a live battery SOC entity. Manual SOC is a static fallback for diagnostics, not a BMS reading.",
    editor_runtime_soc_source_entity: "Battery SOC entity",
    editor_runtime_soc_source_manual: "Manual static value",
    editor_runtime_soc_label: "Current battery SOC sensor",
    editor_runtime_soc_hint: "Battery state of charge in % (0–100), read live from Home Assistant, for example sensor.deye_falownik_battery.",
    editor_runtime_soc_value_label: "Manual SOC (%)",
    editor_runtime_soc_value_hint: "Static value from 0 to 100 %. It is not updated while the battery discharges and is not a BMS reading; use only when no SOC entity is available.",
    editor_runtime_capacity_source_label: "Capacity source",
    editor_runtime_capacity_source_hint: "Use the automatic device profile first. Choose an entity, BMS-style calculation or manual capacity only when automatic recognition is not possible.",
    editor_runtime_capacity_source_auto: "Automatic — device profile",
    editor_runtime_capacity_source_entity: "Capacity entity (kWh / Wh)",
    editor_runtime_capacity_source_calculated: "Calculation from BMS data",
    editor_runtime_capacity_source_manual: "Manual capacity",
    editor_runtime_profile_label: "Battery profile",
    editor_runtime_profile_auto: "Detect automatically",
    editor_runtime_profile_hint: "Select a supported storage profile if the integration cannot identify the battery model by itself. Profile values are rated parameters, not a live BMS measurement.",
    editor_runtime_profile_detected: "Recognised battery profile",
    editor_runtime_profile_manufacturer: "Manufacturer",
    editor_runtime_profile_model: "Model",
    editor_runtime_profile_nominal: "Nominal energy",
    editor_runtime_profile_catalog: "Catalog capacity",
    editor_runtime_profile_usable: "Usable energy (manufacturer)",
    editor_runtime_profile_calculated: "Capacity used in calculation",
    editor_runtime_profile_modules: "Modules",
    editor_runtime_profile_source: "Source",
    editor_runtime_profile_source_device: "Device profile",
    editor_runtime_profile_source_selected: "Selected profile",
    editor_runtime_profile_inverter: "Inverter: {model}",
    editor_runtime_module_count_label: "Number of modules",
    editor_runtime_module_count_hint: "Number of complete battery modules/units. It is taken from the BMS if available; otherwise confirm or enter it manually. Modules are not counted twice.",
    editor_runtime_profile_unknown_title: "Battery model not recognised",
    editor_runtime_profile_unknown_hint: "The inverter model alone does not identify the battery. Select a profile from the list or provide capacity from an entity or manually.",
    editor_runtime_profile_no_device_hint: "No compatible battery or inverter data was found in Home Assistant. Select a profile manually or enter capacity manually.",
    editor_runtime_profile_not_loaded_hint: "The integration will recognise the battery model during calculation. If it is not recognised, select a profile or enter capacity manually.",
    editor_runtime_profile_preview_error: "Battery recognition is temporarily unavailable. You can still select a profile or enter capacity.",
    editor_runtime_capacity_entity_label: "Battery capacity entity",
    editor_runtime_capacity_entity_hint: "Entity with nominal/total energy capacity in kWh or Wh (energy or energy_storage, not a cumulative counter). Do not use SOC, voltage, current or remaining energy.",
    editor_runtime_calculation_label: "Calculation method",
    editor_runtime_calculation_hint: "Calculate capacity from several BMS values. Use the one-module scope only for one-module values; for a total BMS capacity choose the whole-bank scope so modules are not counted twice.",
    editor_runtime_calculation_voltage_ah: "Nominal voltage × capacity (Ah)",
    editor_runtime_calculation_modules_energy: "Modules × energy per module",
    editor_runtime_nominal_voltage_entity_label: "Nominal voltage entity (V)",
    editor_runtime_nominal_voltage_entity_hint: "Optional sensor with a nominal battery voltage. An instantaneous BMS voltage sensor is rejected; leave empty to enter nominal voltage manually.",
    editor_runtime_nominal_voltage_label: "Nominal voltage (V)",
    editor_runtime_nominal_voltage_hint: "Nominal voltage of one module or the whole bank, e.g. 51.2 V — not the instantaneous BMS voltage.",
    editor_runtime_capacity_ah_entity_label: "Capacity entity (Ah)",
    editor_runtime_capacity_ah_entity_hint: "BMS or configured capacity in Ah, e.g. 314 Ah. Do not use a power or energy counter.",
    editor_runtime_capacity_ah_label: "Capacity (Ah)",
    editor_runtime_capacity_ah_hint: "Capacity in Ah when no entity is available.",
    editor_runtime_ah_scope_label: "Ah capacity scope",
    editor_runtime_ah_scope_hint: "Choose whether the voltage and Ah values describe the whole battery bank or one module.",
    editor_runtime_ah_scope_bank: "Whole battery bank (BMS total)",
    editor_runtime_ah_scope_module: "One module (apply module count and topology)",
    editor_runtime_modules_energy_entity_label: "Energy per module (kWh / Wh)",
    editor_runtime_modules_energy_entity_hint: "Entity with the energy of one module. The integration multiplies it by the module count; do not select a total-bank capacity entity here.",
    editor_runtime_module_energy_label: "Energy per module (kWh)",
    editor_runtime_module_energy_hint: "Energy of one module in kWh when no entity is available.",
    editor_runtime_topology_label: "Module topology",
    editor_runtime_topology_hint: "Series or parallel connection of identical modules. Total energy equals modules × module energy; bank-level Ah is never multiplied again.",
    editor_runtime_topology_parallel: "Parallel",
    editor_runtime_topology_series: "Series",
    editor_runtime_capacity_label: "Capacity used in calculation (kWh)",
    editor_runtime_capacity_hint: "Manual capacity in kWh (0.01–1000), used only when automatic recognition, an entity or calculation is not possible. The minimum SOC reserve is subtracted once by the formula.",
    editor_runtime_min_soc_source_label: "Minimum SOC source",
    editor_runtime_min_soc_source_hint: "Default is 10 %; keep it, enter a value or use a compatible entity. This is a reserve, not the current SOC.",
    editor_runtime_min_soc_source_default: "Default (10 %)",
    editor_runtime_min_soc_source_manual: "Manual value",
    editor_runtime_min_soc_source_entity: "Home Assistant entity",
    editor_runtime_min_soc_label: "Minimum SOC / reserve (%)",
    editor_runtime_min_soc_hint: "Energy kept unused in the battery (0–100 %); it cannot exceed the current SOC. Do not mix it with a second DoD multiplier.",
    editor_runtime_min_soc_entity_label: "Minimum SOC entity",
    editor_runtime_min_soc_entity_hint: "Optional entity with a reliable minimum SOC / reserve in %, for example a shutdown SOC setting.",
    editor_runtime_efficiency_source_label: "Efficiency source",
    editor_runtime_efficiency_source_hint: "The default 95 % is an assumption for estimation, not a measurement. Use an entity only if the device really exposes reliable system efficiency.",
    editor_runtime_efficiency_source_default: "Default (95 %)",
    editor_runtime_efficiency_source_manual: "Manual value",
    editor_runtime_efficiency_source_entity: "Home Assistant entity",
    editor_runtime_efficiency_label: "Conversion efficiency (%)",
    editor_runtime_efficiency_hint: "System efficiency greater than 0 and at most 100 %. The 95 % default is not presented as an inverter measurement.",
    editor_runtime_efficiency_entity_label: "Efficiency entity",
    editor_runtime_efficiency_entity_hint: "Optional entity with reliable conversion efficiency in %. Do not use a charging-only setting as round-trip efficiency.",
    editor_runtime_sources_title: "Parameter sources",
    editor_runtime_source_profile: "Device profile",
    editor_runtime_source_entity: "Home Assistant entity",
    editor_runtime_source_calculated: "BMS data calculation",
    editor_runtime_source_manual: "Manual value",
    editor_runtime_source_default: "Default value",
    editor_runtime_source_static_soc: "manual value, static — not a BMS reading",
    editor_runtime_disabled_hint: "The battery backup time tile is hidden and the card makes no backend runtime calls.",
    editor_runtime_select_entity: "Select an entity",
    editor_runtime_invalid_number: "Enter a valid number within the allowed range.",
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
    editor_runtime_section: "Czas zasilania z magazynu",
    editor_runtime_description: "Określ, jak szacować czas zasilania domu z baterii podczas awarii sieci.",
    editor_runtime_mode: "Tryb pracy",
    editor_runtime_mode_hint: "Wybierz sposób wyznaczania czasu zasilania z magazynu. Całą logikę obliczeń i rozpoznawania modelu wykonuje integracja.",
    editor_runtime_mode_sensor: "Istniejący sensor",
    editor_runtime_mode_calculated: "Automatyczne obliczanie",
    editor_runtime_mode_disabled: "Wyłączone",
    editor_runtime_entity_label: "Sensor czasu podtrzymania",
    editor_runtime_entity_hint: "Istniejący sensor podający czas podtrzymania całego domu (s, min, h lub d). Wartość jest wyświetlana bez przeliczania.",
    editor_runtime_calculated_hint: "Integracja odczytuje wybrane encje, rozpoznaje profil magazynu, gdy to możliwe, i szacuje czas przy bieżącym obciążeniu. Wynik jest szacunkiem, a nie gwarancją.",
    editor_runtime_measurements_title: "Dane pomiarowe",
    editor_runtime_storage_title: "Magazyn energii",
    editor_runtime_advanced_title: "Parametry zaawansowane",
    editor_runtime_advanced_summary_hint: "Domyślna rezerwa 10 %, sprawność 95 %. Rozwiń, aby je zmienić.",
    editor_runtime_load_label: "Obciążenie domu",
    editor_runtime_load_hint: "Encja chwilowej mocy pobieranej przez dom w W lub kW z device_class power. Nie używaj energii skumulowanej (kWh), importu z sieci ani mocy baterii.",
    editor_runtime_soc_source_label: "Źródło aktualnego SOC",
    editor_runtime_soc_source_hint: "Preferuj encję bieżącego SOC baterii. Ręczny SOC to statyczna wartość awaryjna do diagnostyki, a nie odczyt BMS.",
    editor_runtime_soc_source_entity: "Encja SOC baterii",
    editor_runtime_soc_source_manual: "Ręczna wartość statyczna",
    editor_runtime_soc_label: "Aktualny SOC magazynu",
    editor_runtime_soc_hint: "Poziom naładowania baterii w % (0–100), odczytywany na bieżąco z Home Assistant, np. sensor.deye_falownik_battery.",
    editor_runtime_soc_value_label: "Ręczny SOC (%)",
    editor_runtime_soc_value_hint: "Wartość statyczna od 0 do 100 %. Nie zmienia się podczas rozładowywania i nie jest odczytem BMS; używaj tylko, gdy brak encji SOC.",
    editor_runtime_capacity_source_label: "Sposób określania pojemności",
    editor_runtime_capacity_source_hint: "Najpierw użyj automatycznego profilu urządzenia. Encję, obliczenie z danych BMS lub wartość ręczną wybierz, gdy automatyczne rozpoznanie nie jest możliwe.",
    editor_runtime_capacity_source_auto: "Automatycznie — profil urządzenia",
    editor_runtime_capacity_source_entity: "Encja pojemności (kWh / Wh)",
    editor_runtime_capacity_source_calculated: "Obliczenie z danych BMS",
    editor_runtime_capacity_source_manual: "Wartość ręczna",
    editor_runtime_profile_label: "Profil magazynu",
    editor_runtime_profile_auto: "Rozpoznaj automatycznie",
    editor_runtime_profile_hint: "Wybierz obsługiwany profil, jeśli integracja nie potrafi sama rozpoznać modelu baterii. Wartości profilu są danymi katalogowymi, a nie pomiarem BMS.",
    editor_runtime_profile_detected: "Rozpoznany profil magazynu",
    editor_runtime_profile_manufacturer: "Producent",
    editor_runtime_profile_model: "Model",
    editor_runtime_profile_nominal: "Pojemność nominalna",
    editor_runtime_profile_catalog: "Pojemność katalogowa",
    editor_runtime_profile_usable: "Pojemność użytkowa (producent)",
    editor_runtime_profile_calculated: "Pojemność przyjęta do obliczeń",
    editor_runtime_profile_modules: "Liczba modułów",
    editor_runtime_profile_source: "Źródło",
    editor_runtime_profile_source_device: "Profil urządzenia",
    editor_runtime_profile_source_selected: "Wybrany profil",
    editor_runtime_profile_inverter: "Falownik: {model}",
    editor_runtime_module_count_label: "Liczba modułów",
    editor_runtime_module_count_hint: "Liczba kompletnych modułów/egzemplarzy magazynu. Jeśli BMS ją udostępnia, zostanie odczytana; w przeciwnym razie potwierdź lub wpisz ją ręcznie. Moduły nie są liczone podwójnie.",
    editor_runtime_profile_unknown_title: "Nie rozpoznano modelu magazynu",
    editor_runtime_profile_unknown_hint: "Sam model falownika nie określa modelu baterii. Wybierz profil z listy lub podaj pojemność z encji albo ręcznie.",
    editor_runtime_profile_no_device_hint: "Nie znaleziono w Home Assistant zgodnych danych magazynu ani falownika. Wybierz profil ręcznie lub wpisz pojemność ręcznie.",
    editor_runtime_profile_not_loaded_hint: "Integracja rozpozna model magazynu podczas obliczania. Jeśli model nie zostanie rozpoznany, wybierz profil lub podaj pojemność ręcznie.",
    editor_runtime_profile_preview_error: "Rozpoznawanie magazynu jest chwilowo niedostępne. Nadal możesz wybrać profil lub wpisać pojemność.",
    editor_runtime_capacity_entity_label: "Encja pojemności magazynu",
    editor_runtime_capacity_entity_hint: "Encja nominalnej lub całkowitej pojemności w kWh lub Wh (energy lub energy_storage, nie licznik narastający). Nie używaj SOC, napięcia, prądu ani energii pozostałej.",
    editor_runtime_calculation_label: "Metoda obliczenia",
    editor_runtime_calculation_hint: "Oblicz pojemność z kilku danych BMS. Zakres pojedynczego modułu stosuj tylko do wartości jednego modułu; dla całkowitej pojemności z BMS wybierz zakres całego magazynu, aby nie policzyć modułów podwójnie.",
    editor_runtime_calculation_voltage_ah: "Napięcie nominalne × pojemność (Ah)",
    editor_runtime_calculation_modules_energy: "Moduły × energia modułu",
    editor_runtime_nominal_voltage_entity_label: "Encja napięcia nominalnego (V)",
    editor_runtime_nominal_voltage_entity_hint: "Opcjonalny sensor napięcia nominalnego magazynu. Chwilowe napięcie BMS jest odrzucane; pozostaw puste, aby wpisać napięcie nominalne ręcznie.",
    editor_runtime_nominal_voltage_label: "Napięcie nominalne (V)",
    editor_runtime_nominal_voltage_hint: "Napięcie nominalne jednego modułu lub całego magazynu, np. 51,2 V — nie chwilowe napięcie BMS.",
    editor_runtime_capacity_ah_entity_label: "Encja pojemności (Ah)",
    editor_runtime_capacity_ah_entity_hint: "Pojemność z BMS lub konfiguracji w Ah, np. 314 Ah. Nie używaj licznika energii ani mocy.",
    editor_runtime_capacity_ah_label: "Pojemność (Ah)",
    editor_runtime_capacity_ah_hint: "Pojemność w Ah, gdy nie ma odpowiedniej encji.",
    editor_runtime_ah_scope_label: "Zakres pojemności Ah",
    editor_runtime_ah_scope_hint: "Określ, czy napięcie i pojemność Ah dotyczą całego magazynu, czy jednego modułu.",
    editor_runtime_ah_scope_bank: "Cały magazyn (suma z BMS)",
    editor_runtime_ah_scope_module: "Pojedynczy moduł (uwzględnij liczbę modułów i topologię)",
    editor_runtime_modules_energy_entity_label: "Energia jednego modułu (kWh / Wh)",
    editor_runtime_modules_energy_entity_hint: "Encja energii jednego modułu. Integracja pomnoży ją przez liczbę modułów; nie wybieraj tutaj encji całkowitej pojemności magazynu.",
    editor_runtime_module_energy_label: "Energia jednego modułu (kWh)",
    editor_runtime_module_energy_hint: "Energia jednego modułu w kWh, gdy nie ma odpowiedniej encji.",
    editor_runtime_topology_label: "Topologia modułów",
    editor_runtime_topology_hint: "Połączenie szeregowe lub równoległe identycznych modułów. Energia całkowita to liczba modułów × energia modułu; pojemność Ah całego magazynu nie jest mnożona ponownie.",
    editor_runtime_topology_parallel: "Równoległe",
    editor_runtime_topology_series: "Szeregowe",
    editor_runtime_capacity_label: "Pojemność przyjęta do obliczeń (kWh)",
    editor_runtime_capacity_hint: "Ręczna pojemność w kWh (0,01–1000), używana tylko gdy automatyczne rozpoznanie, encja ani obliczenie nie są możliwe. Rezerwa minimalnego SOC jest odejmowana w formule tylko raz.",
    editor_runtime_min_soc_source_label: "Źródło minimalnego SOC",
    editor_runtime_min_soc_source_hint: "Domyślnie 10 %; zostaw domyślną, wpisz wartość lub wybierz zgodną encję. To rezerwa, nie aktualny SOC.",
    editor_runtime_min_soc_source_default: "Domyślny (10 %)",
    editor_runtime_min_soc_source_manual: "Wartość ręczna",
    editor_runtime_min_soc_source_entity: "Encja Home Assistant",
    editor_runtime_min_soc_label: "Minimalny SOC / rezerwa (%)",
    editor_runtime_min_soc_hint: "Energia pozostawiana niewykorzystana w baterii (0–100 %); nie może przekraczać bieżącego SOC. Nie stosuj jej jako drugiego mnożnika DoD.",
    editor_runtime_min_soc_entity_label: "Encja minimalnego SOC",
    editor_runtime_min_soc_entity_hint: "Opcjonalna encja wiarygodnego minimalnego SOC / rezerwy w %, np. ustawienie progu wyłączenia.",
    editor_runtime_efficiency_source_label: "Źródło sprawności",
    editor_runtime_efficiency_source_hint: "Domyślne 95 % to założenie do estymacji, a nie pomiar. Wybierz encję tylko wtedy, gdy urządzenie naprawdę udostępnia wiarygodną sprawność systemu.",
    editor_runtime_efficiency_source_default: "Domyślna (95 %)",
    editor_runtime_efficiency_source_manual: "Wartość ręczna",
    editor_runtime_efficiency_source_entity: "Encja Home Assistant",
    editor_runtime_efficiency_label: "Sprawność przetwarzania (%)",
    editor_runtime_efficiency_hint: "Sprawność systemu większa od 0 i maksymalnie 100 %. Domyślnych 95 % nie przedstawiamy jako pomiaru falownika.",
    editor_runtime_efficiency_entity_label: "Encja sprawności",
    editor_runtime_efficiency_entity_hint: "Opcjonalna encja wiarygodnej sprawności przetwarzania w %. Nie używaj ustawienia sprawności ładowania jako sprawności obiegu.",
    editor_runtime_sources_title: "Źródła parametrów",
    editor_runtime_source_profile: "Profil urządzenia",
    editor_runtime_source_entity: "Encja Home Assistant",
    editor_runtime_source_calculated: "Obliczenie na podstawie danych BMS",
    editor_runtime_source_manual: "Wartość ręczna",
    editor_runtime_source_default: "Wartość domyślna",
    editor_runtime_source_static_soc: "wartość ręczna, statyczna — nieodczyt BMS",
    editor_runtime_disabled_hint: "Kafelek czasu zasilania z magazynu jest ukryty, a karta nie wykonuje żadnych wywołań backendu związanych z tym mechanizmem.",
    editor_runtime_select_entity: "Wybierz encję",
    editor_runtime_invalid_number: "Podaj poprawną liczbę z dozwolonego zakresu.",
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
  const enumFields = {
    soc_source: SOC_SOURCES,
    capacity_source: CAPACITY_SOURCES,
    capacity_calculation: CAPACITY_CALCULATIONS,
    capacity_ah_scope: CAPACITY_SCOPES,
    capacity_topology: CAPACITY_TOPOLOGIES,
    min_soc_source: MIN_SOC_SOURCES,
    efficiency_source: EFFICIENCY_SOURCES,
  };
  for (const key of RUNTIME_STRING_FIELDS) {
    const value = raw[key];
    if (typeof value !== "string" || !value.trim()) continue;
    let text = value.trim();
    if (key === "capacity_source" && ["profile", "automatic", "device_profile"].includes(text.toLowerCase())) {
      text = "auto";
    }
    if (Object.prototype.hasOwnProperty.call(enumFields, key) && !enumFields[key].includes(text)) continue;
    runtime[key] = text;
  }
  for (const key of RUNTIME_NUMBER_FIELDS) {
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
  if (!next.mode) next.mode = "calculated";
  if (next.mode === "calculated") {
    if (!next.load_entity && hasEntityState(hass, RUNTIME_PROPOSAL_ENTITIES.load)) {
      next.load_entity = RUNTIME_PROPOSAL_ENTITIES.load;
    }
    if (!next.soc_source) {
      next.soc_source = next.soc_value !== undefined && !next.soc_entity ? "manual" : "entity";
    }
    if (next.soc_source === "entity" && !next.soc_entity && hasEntityState(hass, RUNTIME_PROPOSAL_ENTITIES.soc)) {
      next.soc_entity = RUNTIME_PROPOSAL_ENTITIES.soc;
    }
    if (!next.capacity_source) {
      const hasCalculationInput = next.capacity_calculation || next.capacity_entity
        || next.module_energy_kwh !== undefined || next.module_energy_entity
        || next.nominal_voltage_v !== undefined || next.nominal_voltage_entity
        || next.capacity_ah !== undefined || next.capacity_ah_entity;
      if (hasCalculationInput) next.capacity_source = "calculated";
      else if (next.capacity_kwh !== undefined) next.capacity_source = "manual";
      else next.capacity_source = "auto";
    }
    if (next.capacity_source === "profile") next.capacity_source = "auto";
    if (next.capacity_source === "calculated") {
      if (!next.capacity_calculation) {
        next.capacity_calculation = next.module_energy_kwh !== undefined || next.module_energy_entity
          ? "modules_x_energy"
          : "voltage_ah";
      }
      if (!next.capacity_ah_scope) next.capacity_ah_scope = "bank";
      if (!next.capacity_topology) next.capacity_topology = "parallel";
    }
    if (!next.min_soc_source) {
      next.min_soc_source = next.min_soc !== undefined ? "manual" : "default";
    }
    if (next.min_soc === undefined) next.min_soc = RUNTIME_DEFAULT_MIN_SOC;
    if (!next.efficiency_source) {
      next.efficiency_source = next.efficiency !== undefined ? "manual" : "default";
    }
    if (next.efficiency === undefined) next.efficiency = RUNTIME_DEFAULT_EFFICIENCY;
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
  const entities = [];
  if (runtime.load_entity) entities.push(runtime.load_entity);
  const socSource = runtime.soc_source || (runtime.soc_value !== undefined && !runtime.soc_entity ? "manual" : "entity");
  if (socSource !== "manual" && runtime.soc_entity) entities.push(runtime.soc_entity);
  const capacitySource = runtime.capacity_source
    || (runtime.capacity_kwh !== undefined ? "manual" : "auto");
  if (capacitySource === "entity" && runtime.capacity_entity) entities.push(runtime.capacity_entity);
  if (capacitySource === "calculated") {
    const calculation = runtime.capacity_calculation
      || (runtime.module_energy_kwh !== undefined || runtime.module_energy_entity ? "modules_x_energy" : "voltage_ah");
    if (calculation === "voltage_ah") {
      if (runtime.nominal_voltage_entity) entities.push(runtime.nominal_voltage_entity);
      if (runtime.capacity_ah_entity) entities.push(runtime.capacity_ah_entity);
    } else if (runtime.module_energy_entity) {
      entities.push(runtime.module_energy_entity);
    }
  }
  if (runtime.min_soc_source === "entity" && runtime.min_soc_entity) entities.push(runtime.min_soc_entity);
  if (runtime.efficiency_source === "entity" && runtime.efficiency_entity) entities.push(runtime.efficiency_entity);
  return [...new Set(entities.filter((entityId) => typeof entityId === "string" && entityId))];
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
  for (const key of RUNTIME_STRING_FIELDS) {
    if (key === "runtime_entity") continue;
    if (typeof runtime[key] === "string" && runtime[key]) payload[key] = runtime[key];
  }
  for (const key of RUNTIME_NUMBER_FIELDS) {
    if (Number.isFinite(runtime[key])) payload[key] = runtime[key];
  }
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
    capacitySource: null,
    capacityDetails: null,
    profile: null,
    recognition: null,
    sources: {},
    socManual: false,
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
    capacitySource: null,
    capacityDetails: null,
    profile: null,
    recognition: null,
    sources: {},
    socManual: false,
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
  const details = result.capacity_details && typeof result.capacity_details === "object"
    ? result.capacity_details
    : null;
  return {
    visible: true,
    disabled: false,
    available,
    status: available ? "ok" : status,
    backendStatus: status,
    source,
    mode,
    seconds,
    estimate,
    validUntil: numberOrNull(result.valid_until),
    capacitySource: typeof result.capacity_source === "string"
      ? result.capacity_source
      : (details && typeof details.source === "string" ? details.source : null),
    capacityDetails: details,
    profile: result.profile && typeof result.profile === "object" ? result.profile : null,
    recognition: result.recognition && typeof result.recognition === "object" ? result.recognition : null,
    sources: result.sources && typeof result.sources === "object" ? result.sources : {},
    socManual: result.soc_manual === true || Boolean(result.sources && result.sources.soc && result.sources.soc.manual === true),
    availableProfiles: Array.isArray(result.available_profiles) ? result.available_profiles : null,
    capacityKwh: numberOrNull(result.capacity_kwh),
    minSocPercent: numberOrNull(result.min_soc_percent),
    efficiencyPercent: numberOrNull(result.efficiency_percent),
  };
}

function formatKwh(value, lang) {
  const number = numberOrNull(value);
  if (number === null) return "—";
  try {
    return `${new Intl.NumberFormat(lang === "pl" ? "pl-PL" : "en-US", { maximumFractionDigits: 2 }).format(number)} kWh`;
  } catch (error) {
    return `${number} kWh`;
  }
}

function runtimeSourceLabel(lang, source, labelKey) {
  const s = STRINGS[lang] || STRINGS.en;
  const key = labelKey || source;
  if (key === "device_profile" || key === "profile") return s.editor_runtime_source_profile;
  if (key === "entity") return s.editor_runtime_source_entity;
  if (key === "calculated" || key === "calculated_bms") return s.editor_runtime_source_calculated;
  if (key === "manual" || key === "legacy_default") return s.editor_runtime_source_manual;
  if (key === "default") return s.editor_runtime_source_default;
  return key || "—";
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
  const runtimeDetails = {
    capacitySource: runtimeData.capacitySource || null,
    capacityDetails: runtimeData.capacityDetails || null,
    profile: runtimeData.profile || null,
    recognition: runtimeData.recognition || null,
    sources: runtimeData.sources && typeof runtimeData.sources === "object" ? runtimeData.sources : {},
    socManual: runtimeData.socManual === true,
    capacityKwh: runtimeData.capacityKwh !== undefined ? runtimeData.capacityKwh : null,
    minSocPercent: runtimeData.minSocPercent !== undefined ? runtimeData.minSocPercent : null,
    efficiencyPercent: runtimeData.efficiencyPercent !== undefined ? runtimeData.efficiencyPercent : null,
  };
  const runtimeTooltipParts = [];
  if (runtimeDetails.profile && runtimeDetails.profile.model) {
    runtimeTooltipParts.push(`${runtimeDetails.profile.manufacturer || ""} ${runtimeDetails.profile.model}`.trim());
  }
  if (runtimeDetails.capacitySource) {
    runtimeTooltipParts.push(runtimeSourceLabel(lang, runtimeDetails.capacitySource, runtimeDetails.sources.capacity && runtimeDetails.sources.capacity.label_key));
  }
  if (runtimeDetails.socManual) {
    runtimeTooltipParts.push(`${s.editor_runtime_soc_source_label}: ${s.editor_runtime_source_manual}`);
  }
  let runtime;
  if (runtimeData.visible === false) {
    runtime = Object.assign({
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
      tooltip: "",
    }, runtimeDetails);
  } else if (runtimeData.available) {
    runtime = Object.assign({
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
      tooltip: runtimeTooltipParts.join(" · "),
    }, runtimeDetails);
  } else {
    const status = runtimeData.status || "unavailable";
    runtime = Object.assign({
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
      tooltip: runtimeTooltipParts.join(" · "),
    }, runtimeDetails);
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
    ? `<article class="po-tile po-runtime-tile${runtimeActive ? " po-tile--active" : ""}" data-role="battery-runtime" data-state="${escapeHtml(vm.runtime.state)}" data-active="${runtimeActive ? "true" : "false"}" data-source="${escapeHtml(vm.runtime.source)}" data-mode="${escapeHtml(vm.runtime.mode || "")}" data-estimate="${vm.runtime.estimate ? "true" : "false"}" data-capacity-source="${escapeHtml(vm.runtime.capacitySource || "")}" data-soc-source="${escapeHtml((vm.runtime.sources.soc && vm.runtime.sources.soc.source) || "")}" data-soc-manual="${vm.runtime.socManual ? "true" : "false"}" data-profile-id="${escapeHtml((vm.runtime.profile && vm.runtime.profile.id) || "")}"${vm.runtime.tooltip ? ` title="${escapeHtml(vm.runtime.tooltip)}"` : ""} aria-label="${escapeHtml(s.runtime_aria)}: ${escapeHtml(runtimeActive ? vm.runtime.text : vm.runtime.message)}">`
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
    this._profilePreview = null;
    this._profileOptions = null;
    this._previewSeq = 0;
    this._previewTimer = null;
    this._previewClosed = false;
    this._advancedOpen = false;
  }

  setConfig(config) {
    const previousRuntime = this._config ? JSON.stringify(this._config.runtime) : "";
    const next = normalizeConfig(config);
    this._config = next;
    if (previousRuntime !== JSON.stringify(next.runtime)) {
      this._profilePreview = null;
    }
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
    this._schedulePreview();
  }

  get hass() {
    return this._hass;
  }

  connectedCallback() {
    this._previewClosed = false;
    if (this._config && !this._rendered) this._render();
    else this._schedulePreview();
  }

  disconnectedCallback() {
    this._previewClosed = true;
    this._clearPreviewTimer();
    this._previewSeq += 1;
  }

  _clearPreviewTimer() {
    if (this._previewTimer !== null) {
      clearTimeout(this._previewTimer);
      this._previewTimer = null;
    }
  }

  _effectiveRuntime() {
    if (!this._config) return null;
    let runtime;
    if (this._config.runtime) runtime = Object.assign({}, this._config.runtime);
    else runtime = { mode: "sensor", runtime_entity: LEGACY_RUNTIME_ENTITY };
    if (runtime.mode !== "calculated") return runtime;
    if (!runtime.soc_source) {
      runtime.soc_source = runtime.soc_value !== undefined && !runtime.soc_entity ? "manual" : "entity";
    }
    if (!runtime.capacity_source) {
      const hasCalculationInput = runtime.capacity_calculation || runtime.capacity_entity
        || runtime.module_energy_kwh !== undefined || runtime.module_energy_entity
        || runtime.nominal_voltage_v !== undefined || runtime.nominal_voltage_entity
        || runtime.capacity_ah !== undefined || runtime.capacity_ah_entity;
      if (hasCalculationInput) runtime.capacity_source = "calculated";
      else if (runtime.capacity_kwh !== undefined) runtime.capacity_source = "manual";
      else runtime.capacity_source = "auto";
    }
    if (runtime.capacity_source === "profile") runtime.capacity_source = "auto";
    if (runtime.capacity_source === "calculated") {
      if (!runtime.capacity_calculation) {
        runtime.capacity_calculation = runtime.module_energy_kwh !== undefined || runtime.module_energy_entity
          ? "modules_x_energy"
          : "voltage_ah";
      }
      if (!runtime.capacity_ah_scope) runtime.capacity_ah_scope = "bank";
      if (!runtime.capacity_topology) runtime.capacity_topology = "parallel";
    }
    if (!runtime.min_soc_source) {
      runtime.min_soc_source = runtime.min_soc !== undefined ? "manual" : "default";
    }
    if (runtime.min_soc === undefined) {
      runtime.min_soc = runtime.min_soc_source === "default" ? RUNTIME_DEFAULT_MIN_SOC : runtime.min_soc;
    }
    if (!runtime.efficiency_source) {
      runtime.efficiency_source = runtime.efficiency !== undefined ? "manual" : "default";
    }
    if (runtime.efficiency === undefined) {
      runtime.efficiency = runtime.efficiency_source === "default" ? RUNTIME_DEFAULT_EFFICIENCY : runtime.efficiency;
    }
    return runtime;
  }

  _hasHaEntityPicker() {
    return typeof customElements !== "undefined"
      && Boolean(customElements)
      && typeof customElements.get === "function"
      && Boolean(customElements.get("ha-entity-picker"));
  }

  _domainsFor(field) {
    return RUNTIME_ENTITY_DOMAINS[field] || ["sensor"];
  }

  _entityOptions(field, domains) {
    const s = STRINGS[resolveLanguage(this._config, this._hass)] || STRINGS.en;
    const selected = this._editorRuntime && this._editorRuntime[field] ? this._editorRuntime[field] : "";
    const states = (this._hass && this._hass.states) || {};
    const allowedDomains = domains || this._domainsFor(field);
    const entries = [];
    for (const [entityId, state] of Object.entries(states)) {
      const domain = entityId.split(".", 1)[0];
      if (!allowedDomains.includes(domain)) continue;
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

  _entityField(field, label, hint, lang, domains) {
    const s = STRINGS[lang] || STRINGS.en;
    const value = this._editorRuntime && this._editorRuntime[field] ? this._editorRuntime[field] : "";
    const id = `po-runtime-${field}`;
    const helpId = `${id}-help`;
    const allowedDomains = domains || this._domainsFor(field);
    if (this._hasHaEntityPicker()) {
      return `<div class="po-field po-runtime-field" data-field-wrap="${field}">`
        + `<span class="po-field-label" id="${id}-label">${escapeHtml(label)}</span>`
        + `<ha-entity-picker id="${id}" data-runtime-field="${field}" data-runtime-kind="entity" data-runtime-domains="${escapeHtml(allowedDomains.join(","))}" aria-labelledby="${id}-label" aria-describedby="${helpId}"></ha-entity-picker>`
        + `<span class="po-field-help" id="${helpId}">${escapeHtml(hint)}</span></div>`;
    }
    return `<label class="po-field po-runtime-field" data-field-wrap="${field}">`
      + `<span class="po-field-label">${escapeHtml(label)}</span>`
      + `<select id="${id}" data-runtime-field="${field}" data-runtime-kind="entity" data-runtime-domains="${escapeHtml(allowedDomains.join(","))}" aria-describedby="${helpId}">${this._entityOptions(field, allowedDomains)}</select>`
      + `<span class="po-field-help" id="${helpId}">${escapeHtml(hint)}</span></label>`;
  }

  _numberField(field, label, hint, valueOverride, placeholderOverride) {
    const range = RUNTIME_NUMBER_RANGES[field];
    let value = "";
    if (valueOverride !== undefined && valueOverride !== null) value = String(valueOverride);
    else if (this._editorRuntime && Number.isFinite(this._editorRuntime[field])) value = String(this._editorRuntime[field]);
    const placeholder = placeholderOverride !== undefined
      ? String(placeholderOverride)
      : (RUNTIME_PROPOSAL_NUMBERS[field] !== undefined ? String(RUNTIME_PROPOSAL_NUMBERS[field]) : "");
    const id = `po-runtime-${field}`;
    const helpId = `${id}-help`;
    return `<div class="po-field po-runtime-field" data-field-wrap="${field}">`
      + `<label class="po-field-label" for="${id}">${escapeHtml(label)}</label>`
      + `<input type="number" id="${id}" data-runtime-field="${field}" data-runtime-kind="number" min="${range.min}" max="${range.max}" step="${range.step}" value="${escapeHtml(value)}" placeholder="${escapeHtml(placeholder)}" inputmode="decimal" aria-describedby="${helpId}">`
      + `<span class="po-field-help" id="${helpId}">${escapeHtml(hint)}</span></div>`;
  }

  _selectField(field, label, hint, options, selectedValue) {
    const runtime = this._editorRuntime || {};
    const selected = selectedValue !== undefined ? selectedValue : runtime[field];
    const id = `po-runtime-${field}`;
    const helpId = `${id}-help`;
    const optionHtml = options.map(([value, text]) => `<option value="${escapeHtml(value)}"${String(selected === undefined ? "" : selected) === value ? " selected" : ""}>${escapeHtml(text)}</option>`).join("");
    return `<div class="po-field po-runtime-field" data-field-wrap="${field}">`
      + `<label class="po-field-label" for="${id}">${escapeHtml(label)}</label>`
      + `<select id="${id}" data-runtime-field="${field}" data-runtime-kind="select" aria-describedby="${helpId}">${optionHtml}</select>`
      + `<span class="po-field-help" id="${helpId}">${escapeHtml(hint)}</span></div>`;
  }

  _profileList() {
    const previewProfiles = this._profilePreview && Array.isArray(this._profilePreview.available_profiles)
      ? this._profilePreview.available_profiles
      : null;
    if (previewProfiles && previewProfiles.length) return previewProfiles;
    if (this._profileOptions && this._profileOptions.length) return this._profileOptions;
    return RUNTIME_PROFILE_FALLBACK;
  }

  _profileMarkup(lang) {
    const s = STRINGS[lang] || STRINGS.en;
    const preview = this._profilePreview;
    if (!preview) {
      return `<p class="po-field-help po-runtime-profile-pending" data-runtime-profile-pending>${escapeHtml(s.editor_runtime_profile_not_loaded_hint)}</p>`;
    }
    if (preview.error) {
      return `<p class="po-field-help po-runtime-warning" data-runtime-profile-error>${escapeHtml(s.editor_runtime_profile_preview_error)}</p>`;
    }
    const details = preview.capacity_details && typeof preview.capacity_details === "object"
      ? preview.capacity_details
      : null;
    const recognition = preview.recognition && typeof preview.recognition === "object"
      ? preview.recognition
      : {};
    if (details && details.source === "profile") {
      const selected = details.selected_by_user === true;
      const modules = details.modules !== undefined && details.modules !== null ? String(details.modules) : "—";
      const rows = [
        [s.editor_runtime_profile_manufacturer, details.manufacturer || "—"],
        [s.editor_runtime_profile_model, details.model || "—"],
        [s.editor_runtime_profile_nominal, formatKwh(details.nominal_energy_kwh, lang)],
        [s.editor_runtime_profile_usable, details.usable_energy_kwh === null || details.usable_energy_kwh === undefined ? "—" : formatKwh(details.usable_energy_kwh, lang)],
        [s.editor_runtime_profile_catalog, formatKwh(details.catalog_capacity_kwh, lang)],
        [s.editor_runtime_profile_calculated, formatKwh(details.calculation_capacity_kwh, lang)],
        [s.editor_runtime_profile_modules, modules],
        [s.editor_runtime_profile_source, selected ? s.editor_runtime_profile_source_selected : s.editor_runtime_profile_source_device],
      ];
      return `<div class="po-runtime-profile" data-runtime-profile-info data-profile-id="${escapeHtml(details.profile_id || "")}">`
        + `<p class="po-runtime-profile-title">${escapeHtml(s.editor_runtime_profile_detected)}</p>`
        + `<dl class="po-runtime-profile-list">${rows.map(([key, value]) => `<div class="po-runtime-profile-row"><dt>${escapeHtml(key)}</dt><dd>${escapeHtml(value)}</dd></div>`).join("")}</dl>`
        + "</div>";
    }
    if (details) {
      const label = runtimeSourceLabel(lang, details.source, details.label_key);
      return `<div class="po-runtime-profile po-runtime-capacity-info" data-runtime-capacity-info>`
        + `<p class="po-runtime-profile-title">${escapeHtml(s.editor_runtime_capacity_source_label)}: ${escapeHtml(label)}</p>`
        + `<p class="po-field-help">${escapeHtml(s.editor_runtime_profile_calculated)}: ${escapeHtml(formatKwh(details.capacity_kwh, lang))}</p></div>`;
    }
    if (recognition.status === "unknown_device") {
      return `<div class="po-runtime-warning" data-runtime-profile-warning data-recognition-status="unknown_device">`
        + `<p class="po-runtime-warning-title">${escapeHtml(s.editor_runtime_profile_unknown_title)}</p>`
        + `<p class="po-field-help">${escapeHtml(s.editor_runtime_profile_no_device_hint)}</p></div>`;
    }
    if (recognition.status === "unknown_battery_model" || recognition.status === "ambiguous" || recognition.ambiguous === true) {
      const inverter = recognition.inverter && recognition.inverter.model
        ? `<p class="po-field-help">${escapeHtml(t(lang, "editor_runtime_profile_inverter", { model: recognition.inverter.model }))}</p>`
        : "";
      return `<div class="po-runtime-warning" data-runtime-profile-warning data-recognition-status="${escapeHtml(recognition.status || "unknown_battery_model")}">`
        + `<p class="po-runtime-warning-title">${escapeHtml(s.editor_runtime_profile_unknown_title)}</p>`
        + inverter
        + `<p class="po-field-help">${escapeHtml(s.editor_runtime_profile_unknown_hint)}</p></div>`;
    }
    return `<p class="po-field-help po-runtime-profile-pending" data-runtime-profile-pending>${escapeHtml(s.editor_runtime_profile_not_loaded_hint)}</p>`;
  }

  _sourcesMarkup(lang) {
    const s = STRINGS[lang] || STRINGS.en;
    const preview = this._profilePreview;
    const sources = preview && preview.sources && typeof preview.sources === "object" ? preview.sources : null;
    if (!sources) return "";
    const rows = [];
    const pushRow = (key, value) => {
      if (!value) return;
      rows.push(`<div class="po-runtime-source-row" data-source-parameter="${key}"><dt>${escapeHtml(value.label)}</dt><dd>${escapeHtml(value.detail)}</dd></div>`);
    };
    if (sources.load) {
      const label = runtimeSourceLabel(lang, sources.load.source, sources.load.label_key);
      const detail = `${label}${sources.load.entity_id ? ` · ${sources.load.entity_id}` : ""}`;
      pushRow("load", { label: s.editor_runtime_load_label, detail });
    }
    if (sources.soc) {
      const label = runtimeSourceLabel(lang, sources.soc.source, sources.soc.label_key);
      const value = Number.isFinite(sources.soc.value) ? `${sources.soc.value} %` : "—";
      const manual = sources.soc.manual === true
        ? ` (${s.editor_runtime_source_static_soc})`
        : (sources.soc.entity_id ? ` · ${sources.soc.entity_id}` : "");
      pushRow("soc", { label: s.editor_runtime_soc_source_label, detail: `${label} · ${value}${manual}` });
    }
    if (sources.capacity) {
      const label = runtimeSourceLabel(lang, sources.capacity.source, sources.capacity.label_key);
      const value = formatKwh(sources.capacity.capacity_kwh !== undefined ? sources.capacity.capacity_kwh : preview.capacity_kwh, lang);
      const modules = sources.capacity.modules ? ` · ${s.editor_runtime_profile_modules}: ${sources.capacity.modules}` : "";
      pushRow("capacity", { label: s.editor_runtime_capacity_source_label, detail: `${label} · ${value}${modules}` });
    }
    if (sources.min_soc) {
      const label = runtimeSourceLabel(lang, sources.min_soc.source, sources.min_soc.label_key);
      const value = Number.isFinite(sources.min_soc.value) ? `${sources.min_soc.value} %` : "—";
      pushRow("min_soc", { label: s.editor_runtime_min_soc_source_label, detail: `${label} · ${value}` });
    }
    if (sources.efficiency) {
      const label = runtimeSourceLabel(lang, sources.efficiency.source, sources.efficiency.label_key);
      const value = Number.isFinite(sources.efficiency.value) ? `${sources.efficiency.value} %` : "—";
      pushRow("efficiency", { label: s.editor_runtime_efficiency_source_label, detail: `${label} · ${value}` });
    }
    if (!rows.length) return "";
    return `<div class="po-runtime-sources" data-runtime-sources>`
      + `<p class="po-runtime-profile-title">${escapeHtml(s.editor_runtime_sources_title)}</p>`
      + `<dl class="po-runtime-sources-list">${rows.join("")}</dl></div>`;
  }

  _refreshPreviewDom() {
    if (!this._rendered || !this.shadowRoot) return;
    const lang = resolveLanguage(this._config, this._hass);
    const profileSlot = this.shadowRoot.querySelector("[data-runtime-profile-slot]");
    if (profileSlot) profileSlot.innerHTML = this._profileMarkup(lang);
    const sourcesSlot = this.shadowRoot.querySelector("[data-runtime-sources-slot]");
    if (sourcesSlot) sourcesSlot.innerHTML = this._sourcesMarkup(lang);
  }

  _schedulePreview() {
    this._clearPreviewTimer();
    const seq = ++this._previewSeq;
    const runtime = this._editorRuntime;
    if (!runtime || runtime.mode !== "calculated" || this._previewClosed) {
      this._profilePreview = null;
      return;
    }
    const hass = this._hass;
    if (!hass || typeof hass.callWS !== "function") return;
    this._previewTimer = setTimeout(() => {
      this._previewTimer = null;
      if (seq !== this._previewSeq || this._previewClosed) return;
      this._requestPreview(seq);
    }, 0);
  }

  _requestPreview(seq) {
    const hass = this._hass;
    const runtime = this._editorRuntime;
    if (!hass || !runtime || runtime.mode !== "calculated") return;
    let promise;
    try {
      promise = hass.callWS(runtimeRequestPayload(runtime));
    } catch (error) {
      this._profilePreview = { error: true };
      this._refreshPreviewDom();
      return;
    }
    Promise.resolve(promise).then(
      (result) => {
        if (seq !== this._previewSeq || this._previewClosed) return;
        if (!result || typeof result !== "object") {
          this._profilePreview = { error: true };
        } else {
          this._profilePreview = result;
          if (Array.isArray(result.available_profiles) && result.available_profiles.length) {
            this._profileOptions = result.available_profiles;
          }
        }
        this._refreshPreviewDom();
      },
      () => {
        if (seq !== this._previewSeq || this._previewClosed) return;
        this._profilePreview = { error: true };
        this._refreshPreviewDom();
      },
    );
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
        ["sensor"],
      );
    }
    if (runtime.mode !== "calculated") {
      return `<p class="po-field-help po-runtime-disabled">${escapeHtml(s.editor_runtime_disabled_hint)}</p>`;
    }
    const socSource = runtime.soc_source || "entity";
    const socMarkup = socSource === "manual"
      ? this._numberField(
        "soc_value",
        s.editor_runtime_soc_value_label,
        s.editor_runtime_soc_value_hint,
        Number.isFinite(runtime.soc_value) ? runtime.soc_value : "",
        "80",
      )
      : this._entityField("soc_entity", s.editor_runtime_soc_label, s.editor_runtime_soc_hint, lang, ["sensor"]);
    const measurements = `<fieldset class="po-runtime-group" data-runtime-group="measurements">`
      + `<legend class="po-runtime-group-title">${escapeHtml(s.editor_runtime_measurements_title)}</legend>`
      + this._entityField("load_entity", s.editor_runtime_load_label, s.editor_runtime_load_hint, lang, ["sensor"])
      + this._selectField("soc_source", s.editor_runtime_soc_source_label, s.editor_runtime_soc_source_hint, [
        ["entity", s.editor_runtime_soc_source_entity],
        ["manual", s.editor_runtime_soc_source_manual],
      ], socSource)
      + socMarkup
      + "</fieldset>";

    const capacitySource = runtime.capacity_source || "auto";
    let capacityMarkup = this._selectField("capacity_source", s.editor_runtime_capacity_source_label, s.editor_runtime_capacity_source_hint, [
      ["auto", s.editor_runtime_capacity_source_auto],
      ["entity", s.editor_runtime_capacity_source_entity],
      ["calculated", s.editor_runtime_capacity_source_calculated],
      ["manual", s.editor_runtime_capacity_source_manual],
    ], capacitySource);
    if (capacitySource === "auto") {
      const profileList = this._profileList();
      const profileOptions = [["", s.editor_runtime_profile_auto]].concat(profileList.map((profile) => [
        profile.id,
        `${profile.manufacturer || ""} ${profile.model || profile.id}`.trim(),
      ]));
      if (runtime.profile && !profileOptions.some(([value]) => value === runtime.profile)) {
        profileOptions.push([runtime.profile, runtime.profile]);
      }
      const previewDetails = this._profilePreview && this._profilePreview.capacity_details
        ? this._profilePreview.capacity_details
        : null;
      const previewProfile = this._profilePreview && this._profilePreview.profile
        ? this._profilePreview.profile
        : null;
      const detectedModules = previewDetails && previewDetails.source === "profile" && previewDetails.modules !== undefined
        ? previewDetails.modules
        : null;
      const defaultModules = Number.isFinite(runtime.modules)
        ? runtime.modules
        : (detectedModules !== null
          ? detectedModules
          : ((previewProfile && previewProfile.default_modules) || 1));
      capacityMarkup += this._selectField("profile", s.editor_runtime_profile_label, s.editor_runtime_profile_hint, profileOptions, runtime.profile || "");
      capacityMarkup += `<div data-runtime-profile-slot>${this._profileMarkup(lang)}</div>`;
      capacityMarkup += this._numberField("modules", s.editor_runtime_module_count_label, s.editor_runtime_module_count_hint, defaultModules, "1");
    } else if (capacitySource === "entity") {
      capacityMarkup += this._entityField("capacity_entity", s.editor_runtime_capacity_entity_label, s.editor_runtime_capacity_entity_hint, lang, ["sensor"]);
      capacityMarkup += `<div data-runtime-profile-slot>${this._profileMarkup(lang)}</div>`;
    } else if (capacitySource === "calculated") {
      const calculation = runtime.capacity_calculation
        || (runtime.module_energy_kwh !== undefined || runtime.module_energy_entity ? "modules_x_energy" : "voltage_ah");
      capacityMarkup += this._selectField("capacity_calculation", s.editor_runtime_calculation_label, s.editor_runtime_calculation_hint, [
        ["voltage_ah", s.editor_runtime_calculation_voltage_ah],
        ["modules_x_energy", s.editor_runtime_calculation_modules_energy],
      ], calculation);
      if (calculation === "voltage_ah") {
        capacityMarkup += this._entityField("nominal_voltage_entity", s.editor_runtime_nominal_voltage_entity_label, s.editor_runtime_nominal_voltage_entity_hint, lang, ["sensor"]);
        capacityMarkup += this._numberField("nominal_voltage_v", s.editor_runtime_nominal_voltage_label, s.editor_runtime_nominal_voltage_hint, undefined, "51.2");
        capacityMarkup += this._entityField("capacity_ah_entity", s.editor_runtime_capacity_ah_entity_label, s.editor_runtime_capacity_ah_entity_hint, lang, ["sensor"]);
        capacityMarkup += this._numberField("capacity_ah", s.editor_runtime_capacity_ah_label, s.editor_runtime_capacity_ah_hint, undefined, "314");
        capacityMarkup += this._selectField("capacity_ah_scope", s.editor_runtime_ah_scope_label, s.editor_runtime_ah_scope_hint, [
          ["bank", s.editor_runtime_ah_scope_bank],
          ["module", s.editor_runtime_ah_scope_module],
        ], runtime.capacity_ah_scope || "bank");
      } else {
        capacityMarkup += this._entityField("module_energy_entity", s.editor_runtime_modules_energy_entity_label, s.editor_runtime_modules_energy_entity_hint, lang, ["sensor"]);
        capacityMarkup += this._numberField("module_energy_kwh", s.editor_runtime_module_energy_label, s.editor_runtime_module_energy_hint, undefined, "16");
      }
      capacityMarkup += this._selectField("capacity_topology", s.editor_runtime_topology_label, s.editor_runtime_topology_hint, [
        ["parallel", s.editor_runtime_topology_parallel],
        ["series", s.editor_runtime_topology_series],
      ], runtime.capacity_topology || "parallel");
      capacityMarkup += this._numberField("modules", s.editor_runtime_module_count_label, s.editor_runtime_module_count_hint, Number.isFinite(runtime.modules) ? runtime.modules : "", "1");
      capacityMarkup += `<div data-runtime-profile-slot>${this._profileMarkup(lang)}</div>`;
    } else {
      capacityMarkup += this._numberField("capacity_kwh", s.editor_runtime_capacity_label, s.editor_runtime_capacity_hint, undefined, "");
      capacityMarkup += `<div data-runtime-profile-slot>${this._profileMarkup(lang)}</div>`;
    }
    const storage = `<fieldset class="po-runtime-group" data-runtime-group="storage">`
      + `<legend class="po-runtime-group-title">${escapeHtml(s.editor_runtime_storage_title)}</legend>`
      + capacityMarkup
      + "</fieldset>";

    const minSource = runtime.min_soc_source || "default";
    const efficiencySource = runtime.efficiency_source || "default";
    const minSocValue = Number.isFinite(runtime.min_soc)
      ? runtime.min_soc
      : RUNTIME_DEFAULT_MIN_SOC;
    const efficiencyValue = Number.isFinite(runtime.efficiency)
      ? runtime.efficiency
      : RUNTIME_DEFAULT_EFFICIENCY;
    const minSourceMarkup = minSource === "entity"
      ? this._entityField("min_soc_entity", s.editor_runtime_min_soc_entity_label, s.editor_runtime_min_soc_entity_hint, lang, ["sensor", "number"])
      : this._numberField("min_soc", s.editor_runtime_min_soc_label, s.editor_runtime_min_soc_hint, minSocValue, "10");
    const efficiencySourceMarkup = efficiencySource === "entity"
      ? this._entityField("efficiency_entity", s.editor_runtime_efficiency_entity_label, s.editor_runtime_efficiency_entity_hint, lang, ["sensor", "number"])
      : this._numberField("efficiency", s.editor_runtime_efficiency_label, s.editor_runtime_efficiency_hint, efficiencyValue, "95");
    const advancedOpen = this._advancedOpen || minSource !== "default" || efficiencySource !== "default";
    const advanced = `<details class="po-runtime-advanced" data-runtime-group="advanced" data-runtime-advanced${advancedOpen ? " open" : ""}>`
      + `<summary class="po-runtime-advanced-summary">${escapeHtml(s.editor_runtime_advanced_title)}<span class="po-field-help">${escapeHtml(s.editor_runtime_advanced_summary_hint)}</span></summary>`
      + `<div class="po-runtime-advanced-body">`
      + this._selectField("min_soc_source", s.editor_runtime_min_soc_source_label, s.editor_runtime_min_soc_source_hint, [
        ["default", s.editor_runtime_min_soc_source_default],
        ["manual", s.editor_runtime_min_soc_source_manual],
        ["entity", s.editor_runtime_min_soc_source_entity],
      ], minSource)
      + minSourceMarkup
      + this._selectField("efficiency_source", s.editor_runtime_efficiency_source_label, s.editor_runtime_efficiency_source_hint, [
        ["default", s.editor_runtime_efficiency_source_default],
        ["manual", s.editor_runtime_efficiency_source_manual],
        ["entity", s.editor_runtime_efficiency_source_entity],
      ], efficiencySource)
      + efficiencySourceMarkup
      + "</div></details>";

    return `<p class="po-field-help po-runtime-calculated-hint">${escapeHtml(s.editor_runtime_calculated_hint)}</p>`
      + `<div class="po-runtime-calculated" data-runtime-group="calculated">`
      + measurements + storage + advanced
      + `<div data-runtime-sources-slot>${this._sourcesMarkup(lang)}</div>`
      + "</div>";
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
      + `<p class="po-field-help po-runtime-section-description">${escapeHtml(s.editor_runtime_description)}</p>`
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
    for (const element of this.shadowRoot.querySelectorAll("[data-runtime-kind='select']")) {
      element.addEventListener("change", (event) => this._onRuntimeSelectChange(event));
    }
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
        capacity_entity: s.editor_runtime_capacity_entity_label,
        nominal_voltage_entity: s.editor_runtime_nominal_voltage_entity_label,
        capacity_ah_entity: s.editor_runtime_capacity_ah_entity_label,
        module_energy_entity: s.editor_runtime_modules_energy_entity_label,
        min_soc_entity: s.editor_runtime_min_soc_entity_label,
        efficiency_entity: s.editor_runtime_efficiency_entity_label,
      };
      element.hass = this._hass;
      element.value = this._editorRuntime && this._editorRuntime[field] ? this._editorRuntime[field] : "";
      element.includeDomains = this._domainsFor(field);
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
    for (const element of this.shadowRoot.querySelectorAll("[data-runtime-advanced]")) {
      element.addEventListener("toggle", () => {
        this._advancedOpen = Boolean(element.open);
      });
    }
    this._rendered = true;
    this._schedulePreview();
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
    this._profilePreview = null;
    this._editorRuntime = this._effectiveRuntime();
    if (rerender) {
      this._rendered = false;
      this._render();
    } else {
      this._schedulePreview();
    }
    this._emitConfigChanged();
  }

  _onRuntimeModeChange(event) {
    if (!this._config || !this._editorRuntime) return;
    const target = event && event.currentTarget ? event.currentTarget : event && event.target;
    const mode = target && typeof target.value === "string" ? target.value : "";
    if (!RUNTIME_MODES.includes(mode)) return;
    const next = runtimeWithProposals(this._hass, Object.assign({}, this._editorRuntime, { mode }));
    if (mode !== "calculated") {
      this._profilePreview = null;
      this._clearPreviewTimer();
      this._previewSeq += 1;
    }
    this._commitRuntime(next, true);
  }

  _onRuntimeSelectChange(event) {
    if (!this._config || !this._editorRuntime) return;
    const target = event && event.currentTarget ? event.currentTarget : event && event.target;
    const field = target && target.dataset ? target.dataset.runtimeField : "";
    const value = target && typeof target.value === "string" ? target.value : "";
    if (!field) return;
    const next = Object.assign({}, this._editorRuntime);
    if (field === "profile") {
      if (value) next.profile = value;
      else delete next.profile;
      this._commitRuntime(next, true);
      return;
    }
    const allowed = {
      soc_source: SOC_SOURCES,
      capacity_source: CAPACITY_SOURCES,
      capacity_calculation: CAPACITY_CALCULATIONS,
      capacity_ah_scope: CAPACITY_SCOPES,
      capacity_topology: CAPACITY_TOPOLOGIES,
      min_soc_source: MIN_SOC_SOURCES,
      efficiency_source: EFFICIENCY_SOURCES,
    };
    if (!allowed[field] || !allowed[field].includes(value)) return;
    next[field] = value;
    if (field === "soc_source" && value === "entity") {
      if (!next.soc_entity && hasEntityState(this._hass, RUNTIME_PROPOSAL_ENTITIES.soc)) {
        next.soc_entity = RUNTIME_PROPOSAL_ENTITIES.soc;
      }
    }
    if (field === "capacity_source" && value === "calculated") {
      if (!next.capacity_calculation) {
        next.capacity_calculation = next.module_energy_kwh !== undefined || next.module_energy_entity
          ? "modules_x_energy"
          : "voltage_ah";
      }
      if (!next.capacity_ah_scope) next.capacity_ah_scope = "bank";
      if (!next.capacity_topology) next.capacity_topology = "parallel";
    }
    if (field === "min_soc_source") {
      if (value === "default") next.min_soc = RUNTIME_DEFAULT_MIN_SOC;
      else if (!Number.isFinite(next.min_soc)) next.min_soc = RUNTIME_DEFAULT_MIN_SOC;
    }
    if (field === "efficiency_source") {
      if (value === "default") next.efficiency = RUNTIME_DEFAULT_EFFICIENCY;
      else if (!Number.isFinite(next.efficiency)) next.efficiency = RUNTIME_DEFAULT_EFFICIENCY;
    }
    this._commitRuntime(next, true);
  }

  _onRuntimeEntityValue(field, rawValue) {
    if (!this._config || !this._editorRuntime || this._editorRuntime.mode !== "calculated") return;
    if (!RUNTIME_ENTITY_FIELDS.includes(field)) return;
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
      if (field === "min_soc" || field === "efficiency") {
        if (target.setCustomValidity) target.setCustomValidity(s.editor_runtime_invalid_number);
        if (typeof target.reportValidity === "function") target.reportValidity();
        return;
      }
      if (target.setCustomValidity) target.setCustomValidity("");
      delete next[field];
      this._commitRuntime(next, false);
      return;
    }
    const value = Number(raw);
    const integerRequired = field === "modules";
    if (!Number.isFinite(value) || value < range.min || value > range.max || (integerRequired && !Number.isInteger(value))) {
      if (target.setCustomValidity) target.setCustomValidity(s.editor_runtime_invalid_number);
      if (typeof target.reportValidity === "function") target.reportValidity();
      return;
    }
    if (target.setCustomValidity) target.setCustomValidity("");
    next[field] = value;
    if (field === "min_soc") next.min_soc_source = "manual";
    if (field === "efficiency") next.efficiency_source = "manual";
    const sourceField = field === "min_soc" ? "min_soc_source" : (field === "efficiency" ? "efficiency_source" : null);
    if (sourceField && this.shadowRoot) {
      const sourceSelect = this.shadowRoot.querySelector(`select[data-runtime-field='${sourceField}']`);
      if (sourceSelect) sourceSelect.value = "manual";
    }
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
  RUNTIME_DEFAULT_MIN_SOC,
  RUNTIME_DEFAULT_EFFICIENCY,
  RUNTIME_PROFILE_FALLBACK,
  SOC_SOURCES,
  CAPACITY_SOURCES,
  CAPACITY_CALCULATIONS,
  CAPACITY_SCOPES,
  CAPACITY_TOPOLOGIES,
  MIN_SOC_SOURCES,
  EFFICIENCY_SOURCES,
  formatKwh,
  runtimeSourceLabel,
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
