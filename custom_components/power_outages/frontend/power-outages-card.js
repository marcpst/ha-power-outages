/* Power Outages Card — Lovelace card for the Power Outages integration.
 * Visual layer follows Halcyon tokens when a theme provides them and keeps complete
 * Home Assistant / local fallbacks. Battery runtime is configured per card and
 * calculated by the integration through the dedicated power_outages/runtime_calculate
 * WebSocket operation; this file never implements the runtime formula. */
const CARD_VERSION = "3.3.1";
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

  /* Form controls and validation: Halcyon form/control tokens -> HA form tokens -> local. */
  --po-form-bg: var(--ha-color-form-background, var(--halcyon-surface-3, var(--input-fill-color, var(--po-surface-tile))));
  --po-form-border: var(--ha-color-border-neutral-quiet, var(--input-border-color, var(--po-line)));
  --po-form-radius: var(--ha-border-radius-md, var(--po-radius-control));
  --po-control-shadow: var(--halcyon-control-shadow, none);
  --po-error-color: var(--halcyon-red, var(--error-color, var(--po-tone-outage)));
  --po-disabled-ink: var(--disabled-text-color, var(--po-ink-faint));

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
  --po-dialog-shadow: var(--halcyon-card-shadow, var(--dialog-box-shadow, 0 12px 36px color-mix(in srgb, var(--po-ink-strong) 22%, transparent)));
  --po-scrim: var(--halcyon-scrim, var(--mdc-dialog-scrim-color, var(--bubble-backdrop-background-color, color-mix(in srgb, var(--po-ink-strong) 45%, transparent))));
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

/* Configurable card layout: source/outage tiles pair in the first row, all other sections span the card.
 * Every main tile gap (and the statistics grid below) uses the single --po-gap Halcyon layout token. */
.po-layout {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--po-gap);
}
.po-element { min-width: 0; }
.po-element--half { grid-column: span 1; }
.po-element--full,
.po-element--solo { grid-column: 1 / -1; }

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
  margin: 0;
  color: var(--po-ink-muted);
  font-family: var(--po-label-font);
  font-size: var(--po-fs-m);
  font-weight: var(--po-fw-medium);
  line-height: 1.25;
  letter-spacing: var(--po-letter-label);
  text-transform: var(--po-label-case);
}
.po-tile-icon { width: 18px; height: 18px; flex: none; }
.po-tile-name { margin: 0; min-width: 0; font: inherit; overflow-wrap: anywhere; }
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

/* Source/outage metric tiles follow the PowerWalker icon-well + label + reading pattern. */
.po-tile--source,
.po-tile--status {
  justify-content: space-between;
  gap: calc(8px * var(--halcyon-gap, 1));
  min-height: 84px;
  padding: calc(10px * var(--halcyon-pad, 1)) calc(12px * var(--halcyon-pad, 1));
}
.po-tile--source .po-tile-head,
.po-tile--status .po-tile-head,
.po-panel-head.po-tile-head,
.po-stat .po-tile-head,
.po-availability-head {
  gap: calc(10px * var(--halcyon-gap, 1));
  align-items: center;
}
.po-icon-well {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
  width: 40px;
  height: 40px;
  aspect-ratio: 1 / 1;
  overflow: hidden;
  border-radius: var(--po-radius-circle);
  background: var(--po-surface-well);
  color: var(--po-ink-secondary);
  box-shadow: var(--po-well-shadow);
  line-height: 0;
}
.po-icon-well .po-tile-icon { width: 18px; height: 18px; }
.po-tile--source .po-tile-value,
.po-tile--status .po-tile-value {
  align-self: flex-start;
  max-width: 100%;
  font-family: var(--po-font-number-role);
  font-size: clamp(calc(var(--po-fs-xl) * 0.95), 11cqw, calc(var(--po-fs-xl) * 1.4));
  font-weight: var(--po-fw-number);
  line-height: 1.05;
  letter-spacing: var(--po-letter-number);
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
.po-tile--active .po-icon-well {
  background: color-mix(in srgb, var(--po-on-ink) 14%, transparent);
  color: var(--po-on-ink);
  box-shadow: var(--po-well-shadow);
}

/* Runtime tile: standard surface on grid, highlighted only during an actual outage.
 * Vertical spacing mirrors the PowerWalker runtime tile: flex gap 5px, min-height 96px,
 * clock margin: auto 0 and the same paddings inherited from .po-tile. */
.po-runtime-tile {
  --po-runtime-ink: var(--po-ink);
  --po-runtime-muted: var(--po-ink-muted);
  --po-runtime-divider: var(--po-line-soft);
  --po-runtime-control-bg: var(--po-surface-raised);
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: calc(5px * var(--halcyon-gap, 1));
  width: 100%;
  min-height: 96px;
  color: var(--po-runtime-ink);
}
.po-runtime-tile.po-tile--active {
  --po-runtime-ink: var(--po-on-ink);
  --po-runtime-muted: var(--po-on-ink);
  --po-runtime-divider: color-mix(in srgb, var(--po-on-ink) 24%, transparent);
  --po-runtime-control-bg: color-mix(in srgb, var(--po-on-ink) 14%, transparent);
}
.po-runtime-tile .po-tile-head,
.po-runtime-tile .po-tile-name { color: var(--po-runtime-muted); }
.po-runtime-main {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 100%;
  min-width: 0;
  /* The old 96px min-height plus clock auto margins created excessive empty space.
   * Use the shared Halcyon layout gap as the single vertical rhythm around the clock. */
  min-height: 0;
  padding-block: var(--po-gap);
}
.po-runtime-clock {
  --po-clock-size: clamp(calc(var(--po-fs-xl) * 1.55), 11cqw, calc(var(--po-fs-xl) * 2.1));
  margin: 0;
  width: 100%;
}
.po-runtime-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  min-height: calc(var(--po-fs-xl) * 1.55);
  margin: 0;
  color: var(--po-runtime-ink);
  font-family: var(--po-font-number-role);
  font-size: clamp(calc(var(--po-fs-xl) * 1.55), 11cqw, calc(var(--po-fs-xl) * 2.1));
  font-weight: var(--po-fw-body);
  line-height: 1;
}
.po-runtime-message {
  display: block;
  width: 100%;
  margin: 2px 0 0;
  color: var(--po-runtime-ink);
  font-family: var(--po-font-role);
  font-size: var(--po-fs-s);
  font-weight: var(--po-fw-medium);
  line-height: 1.3;
  text-align: center;
  white-space: normal;
  overflow-wrap: anywhere;
}
.po-runtime-separator {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
  align-items: center;
  gap: calc(8px * var(--halcyon-gap, 1));
  width: 100%;
  min-width: 0;
}
.po-runtime-separator-line {
  display: block;
  width: 100%;
  height: var(--po-border-width);
  border-radius: var(--po-radius-pill);
  background: var(--po-runtime-divider);
}
.po-runtime-toggle {
  appearance: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  padding: 0;
  margin: 0;
  border: 0;
  border-radius: var(--po-radius-circle);
  background: transparent;
  color: var(--po-runtime-ink);
  cursor: pointer;
  font: inherit;
  line-height: 0;
}
.po-runtime-toggle-disc {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: var(--po-radius-circle);
  background: var(--po-runtime-control-bg);
  color: var(--po-runtime-ink);
  box-shadow: var(--po-well-shadow);
}
.po-runtime-toggle-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transform: rotate(180deg);
}
.po-runtime-toggle-icon svg { width: 18px; height: 18px; display: block; }
.po-runtime-toggle[aria-expanded="false"] .po-runtime-toggle-icon { transform: rotate(0deg); }
.po-runtime-toggle:focus-visible {
  outline: 2px solid var(--po-focus);
  outline-offset: 2px;
}
.po-runtime-details {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  grid-template-rows: repeat(3, auto);
  column-gap: calc(10px * var(--halcyon-gap, 1));
  row-gap: calc(8px * var(--halcyon-gap, 1));
  width: 100%;
  min-width: 0;
  margin: 0;
  padding: 0;
}
.po-runtime-detail {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}
.po-runtime-detail[data-runtime-metric="capacity"] { grid-column: 1; grid-row: 1; }
.po-runtime-detail[data-runtime-metric="soc"] { grid-column: 1; grid-row: 2; }
.po-runtime-detail[data-runtime-metric="load"] { grid-column: 1; grid-row: 3; }
.po-runtime-detail[data-runtime-metric="available_energy"] { grid-column: 2; grid-row: 1; }
.po-runtime-detail[data-runtime-metric="range"] { grid-column: 2; grid-row: 2; }
.po-runtime-detail dt {
  color: var(--po-runtime-muted);
  font-family: var(--po-label-font);
  font-size: var(--po-fs-xs);
  font-weight: var(--po-fw-medium);
  line-height: 1.25;
  letter-spacing: var(--po-letter-label);
  text-transform: var(--po-label-case);
  overflow-wrap: anywhere;
}
.po-runtime-detail dd {
  margin: 0;
  color: var(--po-runtime-ink);
  font-family: var(--po-font-number-role);
  font-size: var(--po-fs-m);
  font-weight: var(--po-fw-number);
  line-height: 1.25;
  letter-spacing: var(--po-letter-number);
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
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
  display: grid;
  min-width: 0;
  margin-top: 0;
}
.po-content.po-layout { margin-top: 0; }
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
/* History uses the shared .po-tile-head / .po-icon-well / .po-tile-name construction;
 * this rule only supplies the native-button reset, tile padding and disclosure layout. */
.po-panel-head {
  display: flex;
  width: 100%;
  padding: calc(10px * var(--halcyon-pad, 1)) calc(12px * var(--halcyon-pad, 1));
  border: 0;
  border-radius: var(--po-radius-tile);
  background: var(--po-surface-tile);
  text-align: left;
  cursor: pointer;
}
.po-panel-head .po-tile-name { flex: 1 1 auto; }
.po-history-toggle[aria-expanded="true"] { border-radius: var(--po-radius-tile) var(--po-radius-tile) 0 0; }
.po-history-toggle:focus-visible {
  outline: 2px solid var(--po-focus);
  outline-offset: 2px;
}
.po-history-chevron {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
  width: 28px;
  height: 28px;
  margin-left: auto;
  border-radius: var(--po-radius-circle);
  background: var(--po-surface-raised);
  color: var(--po-ink-strong);
  box-shadow: var(--po-well-shadow);
  transform: rotate(180deg);
}
.po-history-chevron svg { width: 18px; height: 18px; display: block; }
.po-history-toggle[aria-expanded="false"] .po-history-chevron { transform: rotate(0deg); }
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

/* Supply availability: one shared tile with header, a 50:50 chart/legend split
 * and three independent concentric rings (inner today, middle month, outer year). */
.po-availability,
.po-stats {
  --po-panel-pad-block: calc(10px * var(--halcyon-pad, 1));
  --po-panel-pad-inline: calc(12px * var(--halcyon-pad, 1));
  --po-panel-row-head: 40px;
  --po-panel-row-reading: calc(var(--po-fs-xl) * 2.25);
  --po-panel-row-caption: calc(var(--po-fs-s) * 2.6);
  min-width: 0;
}
.po-availability {
  /* One shared Halcyon accent for all three rings and legend values. Hover/focus only
   * brightens the highlighted ring with a lighter tint of this same accent. */
  --po-ring-color: var(--halcyon-accent, var(--primary-color, var(--accent-color, var(--po-ink))));
  --po-ring-highlight: color-mix(in srgb, var(--po-ring-color) 80%, white);
  --po-ring-track: color-mix(in srgb, var(--po-ring-color) 18%, transparent);
  --po-ring-glow: color-mix(in srgb, var(--po-ring-color) 28%, transparent);
  --po-ring-ink: color-mix(in srgb, var(--po-ring-color) 56%, var(--po-ink-strong));
  --po-ring-ink-active: color-mix(in srgb, var(--po-ring-color) 59%, var(--po-ink-strong));
  display: flex;
  flex-direction: column;
  min-width: 0;
  border-radius: var(--po-radius-tile);
  background: var(--po-surface-tile);
  box-shadow: var(--po-tile-shadow);
  overflow: hidden;
}
/* Availability heading mirrors the source/status metric tile: same .po-tile-head,
 * .po-icon-well, .po-tile-name typography and 10px*Halcyon padding/gap. */
.po-availability-head {
  width: 100%;
  min-width: 0;
  padding: calc(10px * var(--halcyon-pad, 1)) calc(12px * var(--halcyon-pad, 1));
}
.po-availability-head .po-tile-name { flex: 1 1 auto; }
.po-availability-body {
  min-width: 0;
  /* The shared header supplies the single top seam padding below its content.
   * The outer body keeps the inline padding and one bottom Halcyon token. */
  padding: 0 var(--po-panel-pad-inline) var(--po-panel-pad-block);
}
.po-availability-inner {
  --po-availability-divider-width: max(1px, var(--po-border-width));
  display: grid;
  grid-template-columns: minmax(0, 1fr) var(--po-availability-divider-width) minmax(0, 1fr);
  align-items: center;
  column-gap: calc(clamp(8px, 2.4cqw, 16px) * var(--halcyon-gap, 1));
  min-width: 0;
  /* Dedicated inner bottom breathing room. Derived from the Halcyon block spacing
   * token (1.6x = 16px at the default Halcyon pad) so the lowest visible content
   * has a clear gap above the tile's inner bottom edge at every width. */
  padding-bottom: calc(var(--po-panel-pad-block) * 1.6);
}
.po-availability-chart {
  display: flex;
  align-items: center;
  justify-content: center;
  justify-self: center;
  align-self: center;
  width: clamp(108px, 28cqw, 160px);
  max-width: 100%;
  aspect-ratio: 1 / 1;
  min-width: 0;
}
.po-availability-rings {
  display: block;
  width: 100%;
  height: 100%;
  overflow: visible;
}
.po-availability-divider {
  align-self: stretch;
  width: var(--po-availability-divider-width);
  min-width: var(--po-availability-divider-width);
  margin-block: calc(6px * var(--halcyon-pad, 1));
  border-radius: var(--po-radius-pill);
  background: var(--po-line-soft);
}
.po-ring {
  cursor: default;
  pointer-events: visiblePainted;
}
/* All periods share the exact same accent and track tone; no per-period hue or mix. */
.po-ring-track {
  fill: none;
  stroke: var(--po-ring-track);
  stroke-width: 8;
  transition: stroke 160ms ease;
}
.po-ring-arc {
  fill: none;
  stroke: var(--po-ring-color);
  stroke-width: 8;
  stroke-linecap: round;
  filter: drop-shadow(0 0 4px var(--po-ring-glow));
  transition: stroke 160ms ease, filter 160ms ease;
}
.po-ring-arc--full { stroke-linecap: butt; }
.po-ring[data-state="unavailable"] .po-ring-track {
  stroke: color-mix(in srgb, var(--po-ink-muted) 14%, transparent);
}
/* Ring <-> legend highlight is pure CSS/SVG via stable period keys; legend rows are
 * focusable so keyboard users can highlight a period without extra buttons. */
.po-availability:has(.po-ring:hover, .po-availability-item:hover, .po-availability-item:focus-visible) .po-ring {
  opacity: 0.55;
}
.po-availability:has(.po-ring--today:hover, .po-availability-item--today:hover, .po-availability-item--today:focus-visible) .po-ring--today,
.po-availability:has(.po-ring--month:hover, .po-availability-item--month:hover, .po-availability-item--month:focus-visible) .po-ring--month,
.po-availability:has(.po-ring--year:hover, .po-availability-item--year:hover, .po-availability-item--year:focus-visible) .po-ring--year {
  opacity: 1;
}
.po-availability:has(.po-ring--today:hover, .po-availability-item--today:hover, .po-availability-item--today:focus-visible) .po-ring--today .po-ring-arc,
.po-availability:has(.po-ring--month:hover, .po-availability-item--month:hover, .po-availability-item--month:focus-visible) .po-ring--month .po-ring-arc,
.po-availability:has(.po-ring--year:hover, .po-availability-item--year:hover, .po-availability-item--year:focus-visible) .po-ring--year .po-ring-arc {
  stroke: var(--po-ring-highlight);
  filter: drop-shadow(0 0 6px color-mix(in srgb, var(--po-ring-highlight) 52%, transparent));
}
.po-availability:has(.po-ring--today:hover, .po-availability-item--today:hover, .po-availability-item--today:focus-visible) .po-ring--today .po-ring-track,
.po-availability:has(.po-ring--month:hover, .po-availability-item--month:hover, .po-availability-item--month:focus-visible) .po-ring--month .po-ring-track,
.po-availability:has(.po-ring--year:hover, .po-availability-item--year:hover, .po-availability-item--year:focus-visible) .po-ring--year .po-ring-track {
  stroke: color-mix(in srgb, var(--po-ring-highlight) 30%, transparent);
}
.po-availability:has(.po-ring--today:hover, .po-availability-item--today:hover, .po-availability-item--today:focus-visible) .po-availability-item--today .po-availability-value,
.po-availability:has(.po-ring--month:hover, .po-availability-item--month:hover, .po-availability-item--month:focus-visible) .po-availability-item--month .po-availability-value,
.po-availability:has(.po-ring--year:hover, .po-availability-item--year:hover, .po-availability-item--year:focus-visible) .po-availability-item--year .po-availability-value {
  color: var(--po-ring-ink-active);
}
.po-availability:has(.po-ring--today:hover, .po-availability-item--today:hover, .po-availability-item--today:focus-visible) .po-availability-item--today .po-availability-caption,
.po-availability:has(.po-ring--month:hover, .po-availability-item--month:hover, .po-availability-item--month:focus-visible) .po-availability-item--month .po-availability-caption,
.po-availability:has(.po-ring--year:hover, .po-availability-item--year:hover, .po-availability-item--year:focus-visible) .po-availability-item--year .po-availability-caption {
  color: var(--po-ink-strong);
}
.po-availability-legend {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: calc(clamp(10px, 2.8cqw, 16px) * var(--halcyon-gap, 1));
  min-width: 0;
}
.po-availability-item {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: calc(2px * var(--halcyon-gap, 1));
  max-width: 100%;
  min-width: 0;
}
.po-availability-item:focus-visible {
  outline: 2px solid var(--po-focus);
  outline-offset: 2px;
  border-radius: var(--po-radius-control);
}
.po-availability-value {
  display: inline-flex;
  align-items: baseline;
  gap: 2px;
  max-width: 100%;
  min-width: 0;
  color: var(--po-ring-ink);
  font-family: var(--po-font-number-role);
  font-size: clamp(var(--po-fs-l), 2.8cqw, var(--po-fs-xl));
  font-weight: var(--po-fw-number);
  line-height: 1;
  letter-spacing: var(--po-letter-number);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  transition: color 160ms ease;
}
.po-availability-number { color: inherit; font: inherit; }
.po-availability-unit {
  flex: none;
  color: var(--po-ink-muted);
  font-family: var(--po-label-font);
  font-size: var(--po-fs-s);
  font-weight: var(--po-fw-semibold);
  line-height: 1.1;
  letter-spacing: var(--po-letter-label);
}
.po-availability-caption {
  max-width: 100%;
  color: var(--po-ink-muted);
  font-family: var(--po-label-font);
  font-size: var(--po-fs-m);
  font-weight: var(--po-fw-medium);
  line-height: 1.25;
  letter-spacing: var(--po-letter-label);
  text-transform: var(--po-label-case);
  overflow-wrap: anywhere;
  transition: color 160ms ease;
}
.po-availability-item[data-state="unavailable"] .po-availability-value {
  color: var(--po-ink-muted);
  font-weight: var(--po-fw-body);
}

/* Outage statistics: three independent tiles sharing one .po-stat base component.
 * Explicit two-column grid: Last/Average share row one, Total sits in the first cell
 * of row two with an empty second cell. It never spans both columns. */
.po-stats {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  align-items: stretch;
  gap: var(--po-gap);
}
.po-stat {
  position: relative;
  display: grid;
  grid-template-rows: var(--po-panel-row-head) minmax(var(--po-panel-row-reading), 1fr) var(--po-panel-row-caption);
  align-items: center;
  justify-items: start;
  row-gap: calc(6px * var(--halcyon-gap, 1));
  column-gap: 0;
  min-width: 0;
  min-height: 132px;
  padding: var(--po-panel-pad-block) var(--po-panel-pad-inline);
  border: 0;
  border-radius: var(--po-radius-tile);
  background-color: var(--po-surface-tile);
  background-image: none;
  color: var(--po-ink);
  box-shadow: var(--po-tile-shadow);
  container-type: inline-size;
  container-name: po-tile;
  overflow: hidden;
}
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

.po-stat-reading {
  display: flex;
  align-items: baseline;
  align-self: center;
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
  gap: calc(3px * var(--halcyon-gap, 1));
}
.po-stat-times {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: calc(3px * var(--halcyon-gap, 1));
  min-width: 0;
  max-width: 100%;
  color: var(--po-ink);
  font-variant-numeric: tabular-nums;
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
.po-stat-time,
.po-stat-time-sep {
  color: inherit;
  font-family: var(--po-font-number-role);
  font-size: var(--po-fs-s);
  font-weight: var(--po-fw-number);
  line-height: 1.05;
  letter-spacing: var(--po-letter-number);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.po-stat-time-sep { flex: none; }
.po-stat-state {
  flex: none;
  align-self: center;
  min-height: 0;
  padding: 0;
  background: transparent;
  box-shadow: none;
}
/* Average tile: Halcyon temperature SensorCard construction — compact current value over a
 * thin accent line with an 18% area fill on the shared 100×40 viewBox, no axes or fake grid.
 * The chart is an absolute bottom layer clipped by the tile's own overflow/radius, matching
 * the PowerWalker UPS temperature tile; text sits on a higher stacking layer. */
.po-stat--average {
  font: inherit;
  text-align: left;
  appearance: none;
  -webkit-appearance: none;
  cursor: pointer;
  isolation: isolate;
}
.po-stat--average:focus-visible {
  outline: 2px solid var(--po-focus);
  outline-offset: 2px;
}
.po-stat--average > .po-tile-head,
.po-stat--average .po-stat-average-latest,
.po-stat--average .po-stat-average-empty { position: relative; z-index: 1; }
.po-stat-average-chartwrap {
  grid-row: 2 / -1;
  align-self: stretch;
  justify-self: stretch;
  display: block;
  width: 100%;
  min-width: 0;
  min-height: 0;
}
.po-stat-average-latest {
  display: block;
  color: var(--po-ink);
  font-family: var(--po-font-number-role);
  font-size: var(--po-fs-l);
  font-weight: var(--po-fw-number);
  line-height: 1.1;
  letter-spacing: var(--po-letter-number);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.po-stat-average-chart {
  position: absolute;
  z-index: 0;
  left: 0;
  right: 0;
  bottom: 0;
  display: block;
  width: 100%;
  height: max(22px, min(46%, calc(100% - 82px)));
  overflow: hidden;
  pointer-events: none;
}
.po-stat-average-area {
  fill: color-mix(in srgb, var(--po-accent) 18%, transparent);
}
.po-stat-average-line {
  fill: none;
  stroke: var(--po-accent);
  stroke-width: 2;
  stroke-linejoin: round;
  stroke-linecap: round;
}
.po-stat-average-empty {
  grid-row: 2 / -1;
  align-self: center;
  justify-self: stretch;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: calc(3px * var(--halcyon-gap, 1));
  min-width: 0;
  max-width: 100%;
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
.po-stat-total-time,
.po-stat-sub {
  align-self: start;
  min-width: 0;
  max-width: 100%;
  color: var(--po-ink);
  font-family: var(--po-font-role);
  font-size: var(--po-fs-s);
  font-weight: var(--po-fw-medium);
  line-height: 1.3;
  white-space: normal;
  overflow-wrap: anywhere;
}
.po-stat-empty {
  color: var(--po-ink-muted);
  font-family: var(--po-font-number-role);
  font-size: clamp(calc(var(--po-fs-xl) * 0.95), 11cqw, calc(var(--po-fs-xl) * 1.4));
  font-weight: var(--po-fw-body);
  line-height: 1.05;
}

/* Average history dialog: native top-layer <dialog> in the card shadow root, styled only
 * through the shared Halcyon -> Home Assistant -> local token layer. */
.po-dialog {
  width: min(560px, calc(100vw - 24px));
  max-width: calc(100vw - 24px);
  max-height: min(calc(100dvh - 24px), 820px);
  margin: auto;
  padding: 0;
  overflow: hidden;
  border: var(--po-border-width) solid var(--po-line);
  border-radius: var(--po-radius-tile);
  background: var(--po-surface);
  color: var(--po-ink);
  box-shadow: var(--po-dialog-shadow);
  font-family: var(--po-font-role);
  font-size: var(--po-fs-m);
  line-height: var(--po-lh-normal);
}
.po-dialog::backdrop {
  background: color-mix(in srgb, var(--po-scrim) 72%, transparent);
}
.po-dialog-surface {
  display: flex;
  flex-direction: column;
  max-height: inherit;
  min-width: 0;
  min-height: 0;
}
.po-dialog-head {
  display: flex;
  align-items: flex-start;
  flex: none;
  gap: calc(10px * var(--halcyon-gap, 1));
  min-width: 0;
  padding: calc(14px * var(--halcyon-pad, 1)) calc(16px * var(--halcyon-pad, 1)) calc(10px * var(--halcyon-pad, 1));
  border-bottom: var(--po-border-width) solid var(--po-line-soft);
}
.po-dialog-icon { flex: none; }
.po-dialog-heading {
  display: flex;
  flex-direction: column;
  flex: 1 1 auto;
  gap: calc(2px * var(--halcyon-gap, 1));
  min-width: 0;
}
.po-dialog-title {
  margin: 0;
  color: var(--po-ink-strong);
  font-family: var(--po-font-heading-role);
  font-size: var(--po-fs-l);
  font-weight: var(--po-fw-title);
  line-height: var(--po-lh-condensed);
  letter-spacing: var(--po-letter-title);
  overflow-wrap: anywhere;
}
.po-dialog-description {
  margin: 0;
  color: var(--po-ink-muted);
  font-size: var(--po-fs-s);
  line-height: 1.4;
  overflow-wrap: anywhere;
}
.po-dialog-close {
  flex: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  padding: 0;
  border: var(--po-border-width) solid var(--po-line-soft);
  border-radius: var(--po-radius-circle);
  background: var(--po-surface-well);
  color: var(--po-ink-secondary);
  box-shadow: var(--po-well-shadow);
  font: inherit;
  cursor: pointer;
}
.po-dialog-close:hover { background: var(--po-surface-raised); color: var(--po-ink-strong); }
.po-dialog-close:focus-visible { outline: 2px solid var(--po-focus); outline-offset: 2px; }
.po-dialog-close-icon { width: 20px; height: 20px; }
.po-dialog-body {
  display: flex;
  flex-direction: column;
  gap: calc(12px * var(--halcyon-gap, 1));
  min-width: 0;
  min-height: 0;
  padding: calc(14px * var(--halcyon-pad, 1));
  overflow-y: auto;
  overscroll-behavior: contain;
}
.po-dialog-summary {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: calc(8px * var(--halcyon-gap, 1));
  min-width: 0;
}
.po-dialog-current {
  display: flex;
  flex-direction: column;
  gap: calc(2px * var(--halcyon-gap, 1));
  min-width: 0;
}
.po-dialog-current-label {
  color: var(--po-ink-muted);
  font-family: var(--po-label-font);
  font-size: var(--po-fs-s);
  font-weight: var(--po-fw-medium);
  letter-spacing: var(--po-letter-label);
  text-transform: var(--po-label-case);
}
.po-dialog-current-value {
  color: var(--po-ink-strong);
  font-family: var(--po-font-number-role);
  font-size: var(--po-fs-4xl);
  font-weight: var(--po-fw-number);
  line-height: 1.05;
  letter-spacing: var(--po-letter-number);
  font-variant-numeric: tabular-nums;
}
.po-dialog-count {
  align-self: center;
  display: inline-flex;
  align-items: center;
  min-height: 26px;
  max-width: 100%;
  padding: 2px 10px;
  border-radius: var(--po-radius-badge);
  background: var(--po-surface-well);
  color: var(--po-ink-secondary);
  font-size: var(--po-fs-s);
  font-weight: var(--po-fw-medium);
  line-height: 1.3;
  overflow-wrap: anywhere;
}
.po-dialog-section {
  display: flex;
  flex-direction: column;
  gap: calc(8px * var(--halcyon-gap, 1));
  min-width: 0;
  padding: calc(10px * var(--halcyon-pad, 1));
  border: var(--po-border-width) solid var(--po-line-soft);
  border-radius: var(--po-radius-control);
  background: var(--po-surface-tile);
  box-shadow: var(--po-tile-shadow);
}
.po-dialog-section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: calc(4px * var(--halcyon-gap, 1)) calc(8px * var(--halcyon-gap, 1));
  min-width: 0;
}
.po-dialog-section-title {
  margin: 0;
  color: var(--po-ink-strong);
  font-family: var(--po-font-heading-role);
  font-size: var(--po-fs-m);
  font-weight: var(--po-fw-semibold);
  line-height: 1.3;
  overflow-wrap: anywhere;
}
.po-dialog-window {
  color: var(--po-ink-muted);
  font-family: var(--po-label-font);
  font-size: var(--po-fs-s);
  line-height: 1.3;
  white-space: nowrap;
}
.po-dialog-chart {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  grid-template-areas: "y plot" ". x";
  align-items: stretch;
  column-gap: calc(8px * var(--halcyon-gap, 1));
  row-gap: calc(4px * var(--halcyon-gap, 1));
  min-width: 0;
}
.po-dialog-chart-y {
  grid-area: y;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  align-items: flex-end;
  min-width: 0;
  color: var(--po-ink-muted);
  font-family: var(--po-font-number-role);
  font-size: var(--po-fs-xs);
  line-height: 1;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.po-dialog-chart-y-label--single { align-self: center; }
.po-dialog-chart-plot { grid-area: plot; min-width: 0; min-height: 0; }
.po-dialog-chart-svg {
  display: block;
  width: 100%;
  height: clamp(112px, 22dvh, 164px);
  overflow: hidden;
}
.po-dialog-chart-grid { fill: none; stroke: var(--po-line-soft); stroke-width: 1; }
.po-dialog-chart-area { fill: color-mix(in srgb, var(--po-accent) 18%, transparent); }
.po-dialog-chart-line {
  fill: none;
  stroke: var(--po-accent);
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.po-dialog-chart-dot {
  fill: none;
  stroke: var(--po-accent);
  stroke-width: 6;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.po-dialog-chart-x {
  grid-area: x;
  display: flex;
  justify-content: space-between;
  gap: calc(8px * var(--halcyon-gap, 1));
  min-width: 0;
  color: var(--po-ink-muted);
  font-family: var(--po-label-font);
  font-size: var(--po-fs-xs);
  line-height: 1.3;
}
.po-dialog-chart-x--single { justify-content: center; text-align: center; }
.po-dialog-chart-x-label { min-width: 0; overflow-wrap: anywhere; }
.po-dialog-chart-x-label:last-child { text-align: right; }
.po-dialog-chart-x--single .po-dialog-chart-x-label { text-align: center; }
.po-dialog-chart-empty {
  display: flex;
  align-items: center;
  gap: calc(8px * var(--halcyon-gap, 1));
  min-height: 96px;
  min-width: 0;
  padding: calc(12px * var(--halcyon-pad, 1));
  border-radius: var(--po-radius-control);
  background: color-mix(in srgb, var(--po-surface-well) 60%, transparent);
  color: var(--po-ink-muted);
  font-size: var(--po-fs-s);
  line-height: 1.45;
}
.po-dialog-note {
  margin: 0;
  color: var(--po-ink-secondary);
  font-size: var(--po-fs-s);
  line-height: 1.45;
  overflow-wrap: anywhere;
}
.po-dialog-points {
  display: flex;
  flex-direction: column;
  gap: calc(4px * var(--halcyon-gap, 1));
  margin: 0;
  padding: 0;
  list-style: none;
  min-width: 0;
}
.po-dialog-point {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  column-gap: calc(8px * var(--halcyon-gap, 1));
  row-gap: calc(2px * var(--halcyon-gap, 1));
  min-width: 0;
  padding: calc(5px * var(--halcyon-pad, 1)) calc(8px * var(--halcyon-pad, 1));
  border-radius: var(--po-radius-small);
}
.po-dialog-point:nth-child(odd) {
  background: color-mix(in srgb, var(--po-surface-raised) 55%, transparent);
}
.po-dialog-point-index {
  color: var(--po-ink-muted);
  font-family: var(--po-font-code-role);
  font-size: var(--po-fs-xs);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.po-dialog-point-when {
  min-width: 0;
  color: var(--po-ink-secondary);
  font-size: var(--po-fs-s);
  line-height: 1.3;
  overflow-wrap: anywhere;
}
.po-dialog-point-value {
  color: var(--po-ink-strong);
  font-family: var(--po-font-number-role);
  font-size: var(--po-fs-s);
  font-weight: var(--po-fw-number);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.po-dialog-point-sample {
  grid-column: 2 / -1;
  color: var(--po-ink-muted);
  font-size: var(--po-fs-xs);
  line-height: 1.3;
  overflow-wrap: anywhere;
}
@media (prefers-contrast: more) {
  .po-dialog-chart-line,
  .po-dialog-chart-dot { stroke: var(--po-ink-strong); }
}
@media (forced-colors: active) {
  .po-dialog {
    background: Canvas !important;
    color: CanvasText !important;
    border-color: CanvasText !important;
    box-shadow: none !important;
  }
  .po-dialog-close {
    background: ButtonFace !important;
    color: ButtonText !important;
    border-color: ButtonText !important;
    box-shadow: none !important;
  }
  .po-dialog-chart-line,
  .po-dialog-chart-dot { stroke: Highlight !important; }
  .po-dialog-chart-area { fill: CanvasText !important; opacity: 0.18; }
  .po-dialog-chart-grid { stroke: CanvasText !important; }
}
@media (prefers-reduced-motion: no-preference) {
  .po-dialog[open] { animation: po-dialog-in var(--po-motion-duration) var(--po-motion-ease); }
}
@media (prefers-reduced-motion: reduce) {
  .po-dialog[open] { animation: none !important; }
  .po-dialog-close { transition: none !important; }
}
@keyframes po-dialog-in {
  from { opacity: 0; transform: translateY(6px) scale(0.985); }
  to { opacity: 1; transform: none; }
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
.po-card--compact .po-tile { min-height: 100px; padding: calc(clamp(6px, 6cqw, 9px) * var(--halcyon-pad, 1)) calc(clamp(6px, 7cqw, 10px) * var(--halcyon-pad, 1)); }
.po-card--compact .po-tile--source,
.po-card--compact .po-tile--status { min-height: 84px; }
.po-card--compact .po-availability-head,
.po-card--compact .po-panel-head {
  padding: calc(clamp(6px, 6cqw, 9px) * var(--halcyon-pad, 1)) calc(clamp(6px, 7cqw, 10px) * var(--halcyon-pad, 1));
}
.po-card--compact .po-availability,
.po-card--compact .po-stats {
  --po-panel-pad-block: calc(8px * var(--halcyon-pad, 1));
  --po-panel-pad-inline: calc(8px * var(--halcyon-pad, 1));
}
.po-card--compact .po-stat { min-height: 108px; }
.po-card--compact .po-runtime-tile { min-height: 84px; }
.po-card--compact .po-section { gap: calc(8px * var(--halcyon-gap, 1)); }
.po-card--compact .po-event { padding: calc(6px * var(--halcyon-pad, 1)) calc(4px * var(--halcyon-pad, 1)); }

/* Theme-driven hover feedback for read-only surfaces. */
@media (hover: hover) {
  .po-tile:not(.po-tile--active):hover,
  .po-availability:hover,
  .po-stat:hover { background-color: var(--po-surface-raised); }
  .po-tile--active:hover { background-color: var(--po-active-hover); }
  .po-history-toggle:hover { background-color: var(--po-surface-raised); }
  .po-runtime-toggle:hover .po-runtime-toggle-disc {
    background: color-mix(in srgb, var(--po-runtime-ink) 10%, var(--po-runtime-control-bg));
  }
  .po-event:hover { background-color: color-mix(in srgb, var(--po-hi) 5%, transparent); }
  .po-field input:hover,
  .po-field select:hover { border-color: var(--po-accent-hover); }
}

/* Local responsive layout driven only by the card's own width. */
@container po-card (max-width: 390px) {
  .po-availability,
  .po-stats { --po-panel-pad-inline: calc(8px * var(--halcyon-pad, 1)); }
}
@container po-card (max-width: 430px) {
  .po-event { grid-template-columns: minmax(0, 1fr); row-gap: calc(8px * var(--halcyon-gap, 1)); }
  .po-event-side {
    flex-direction: row-reverse;
    align-items: center;
    justify-content: space-between;
    width: 100%;
  }
}

@container po-card (max-width: 340px) {
  .po-layout { grid-template-columns: minmax(0, 1fr); }
  .po-element--half { grid-column: 1 / -1; }
  .po-stats { grid-template-columns: minmax(0, 1fr); grid-template-rows: none; grid-auto-rows: auto; }
  .po-stat { grid-template-rows: var(--po-panel-row-head) minmax(var(--po-panel-row-reading), 1fr) var(--po-panel-row-caption); min-height: 88px; }
  .po-runtime-details { grid-template-columns: minmax(0, 1fr); grid-template-rows: none; grid-auto-rows: auto; }
  .po-runtime-detail { grid-column: 1 !important; grid-row: auto !important; }
}
@container po-tile (max-width: 150px) {
  .po-stat .po-tile-head { flex-wrap: wrap; }
}
@container po-card (max-width: 300px) {
  .po-availability-inner { grid-template-columns: minmax(0, 1fr); justify-items: center; row-gap: calc(10px * var(--halcyon-gap, 1)); }
  .po-availability-divider { display: none; }
  .po-availability-legend { width: 100%; }
}

@media (prefers-contrast: more), (prefers-reduced-transparency: reduce) {
  .po-card { -webkit-backdrop-filter: none !important; backdrop-filter: none !important; }
  .po-tile--active { background-image: none !important; }
}
@media (prefers-contrast: more) {
  .po-availability {
    --po-ring-track: color-mix(in srgb, var(--po-ring-color) 30%, transparent);
    --po-ring-ink: var(--po-ink-strong);
    --po-ring-ink-active: var(--po-ink-strong);
  }
  .po-ring-arc { filter: none; }
  .po-availability-caption,
  .po-availability-unit { color: var(--po-ink); }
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
  .po-tile--active .po-clock-label,
  .po-tile--active .po-runtime-detail dt,
  .po-tile--active .po-runtime-detail dd { color: HighlightText !important; }
  .po-runtime-separator-line { background: CanvasText !important; }
  .po-runtime-toggle:focus-visible { outline-color: Highlight !important; }
  .po-runtime-toggle-disc { background: ButtonFace !important; color: ButtonText !important; box-shadow: none !important; border: 1px solid ButtonText; }
  .po-pill--ok .po-pill-dot { background: Highlight !important; }
  .po-ring-track { stroke: CanvasText !important; }
  .po-ring-arc { stroke: Highlight !important; filter: none !important; }
  .po-availability-divider { background: CanvasText !important; }
  .po-availability-value,
  .po-availability-number,
  .po-availability-unit,
  .po-availability-caption { color: CanvasText !important; }
  .po-availability-item:focus-visible { outline-color: Highlight !important; }
  .po-stat-average-line { stroke: Highlight !important; fill: none !important; }
  .po-stat-average-area { fill: CanvasText !important; opacity: 0.18; }
  .po-stat-average-latest,
  .po-stat-time,
  .po-stat-time-sep { color: CanvasText !important; }
}
@media (prefers-reduced-motion: no-preference) {
  .po-tile,
  .po-stat,
  .po-event,
  .po-input,
  .po-select,
  .po-textarea,
  .po-btn {
    transition: background-color 160ms ease, border-color 160ms ease, color 160ms ease, box-shadow 160ms ease;
  }
  .po-badge--ongoing .po-badge-dot { animation: po-pulse 1.8s ease-in-out infinite; }
  .po-history-chevron,
  .po-runtime-toggle-icon { transition: transform var(--po-motion-duration) var(--po-motion-ease); }
  .po-history-toggle { transition: background-color 160ms ease, border-radius 160ms ease; }
  .po-runtime-toggle-disc { transition: background-color 160ms ease; }
  .po-ring { transition: opacity 160ms ease; }
  .po-ring-arc { transition: stroke-dashoffset 0.9s linear, stroke 0.4s ease, filter 0.4s ease; }
  .po-ring-track { transition: stroke 160ms ease; }
  .po-availability-value,
  .po-availability-caption { transition: color 160ms ease; }
}
@media (prefers-reduced-motion: reduce) {
  .po-tile,
  .po-stat,
  .po-event,
  .po-input,
  .po-select,
  .po-textarea,
  .po-btn { transition: none !important; }
  .po-history-chevron,
  .po-runtime-toggle-icon { transition: none !important; }
  .po-history-toggle { transition: none !important; }
  .po-runtime-toggle-disc { transition: none !important; }
  .po-ring { transition: none !important; }
  .po-ring-arc { transition: none !important; }
  .po-ring-track { transition: none !important; }
  .po-availability-value,
  .po-availability-caption { transition: none !important; }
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
  gap: calc(16px * var(--halcyon-gap, 1));
  width: 100%;
  max-width: 760px;
  min-width: 0;
  margin: 0 auto;
  padding: calc(16px * var(--halcyon-pad, 1));
  container-type: inline-size;
  container-name: po-editor;
  color: var(--po-ink);
  font-family: var(--po-font-role);
  font-size: var(--po-fs-m);
  line-height: var(--po-lh-normal);
}
.po-editor-title {
  margin: 0;
  color: var(--po-ink-strong);
  font-family: var(--po-font-heading-role);
  font-size: var(--po-fs-xl);
  font-weight: var(--po-fw-title);
  line-height: var(--po-lh-condensed);
  letter-spacing: var(--po-letter-title);
  overflow-wrap: anywhere;
}
.po-editor-save-status {
  margin: calc(-6px * var(--halcyon-gap, 1)) 0 0;
  color: var(--po-ink-muted);
  font-size: var(--po-fs-s);
  line-height: 1.35;
}
.po-editor-save-status[data-state="error"],
.po-editor-save-status[data-state="readonly"] {
  color: var(--po-error-color);
  font-weight: var(--po-fw-medium);
}
.po-editor-save-status[data-state="saved"] { color: var(--po-tone-ok-text); }

.po-editor-section {
  display: flex;
  flex-direction: column;
  gap: calc(12px * var(--halcyon-gap, 1));
  min-width: 0;
  padding: calc(14px * var(--halcyon-pad, 1));
  border: var(--po-border-width) solid var(--po-line-soft);
  border-radius: var(--po-radius-tile);
  background: var(--po-surface-tile);
  box-shadow: var(--po-tile-shadow);
}
.po-editor-section-title {
  margin: 0;
  color: var(--po-ink-strong);
  font-family: var(--po-font-heading-role);
  font-size: var(--po-fs-l);
  font-weight: var(--po-fw-title);
  line-height: var(--po-lh-condensed);
  letter-spacing: var(--po-letter-title);
  overflow-wrap: anywhere;
}
.po-section-description { margin: 0; }

.po-fields-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: calc(12px * var(--halcyon-gap, 1)) calc(14px * var(--halcyon-gap, 1));
  align-items: start;
  min-width: 0;
}
.po-fields-grid > * { min-width: 0; }
.po-field--wide { grid-column: 1 / -1; }

.po-field {
  display: flex;
  flex-direction: column;
  gap: calc(4px * var(--halcyon-gap, 1));
  min-width: 0;
  color: var(--po-ink-secondary);
  font-size: var(--po-fs-s);
}
.po-field-label {
  color: var(--po-ink-secondary);
  font-family: var(--po-label-font);
  font-size: var(--po-fs-s);
  font-weight: var(--po-fw-medium);
  line-height: 1.35;
  overflow-wrap: anywhere;
}
.po-field-help {
  margin: 0;
  color: var(--po-ink-muted);
  font-family: var(--po-font-role);
  font-size: var(--po-fs-s);
  font-weight: var(--po-fw-body);
  line-height: 1.4;
  overflow-wrap: anywhere;
}
.po-field-error {
  margin: 0;
  color: var(--po-error-color);
  font-size: var(--po-fs-s);
  font-weight: var(--po-fw-medium);
  line-height: 1.35;
  overflow-wrap: anywhere;
}
.po-field--invalid .po-field-label { color: var(--po-error-color); }

.po-input,
.po-select,
.po-textarea {
  display: block;
  width: 100%;
  max-width: 100%;
  min-width: 0;
  min-height: 40px;
  padding: calc(8px * var(--halcyon-pad, 1)) calc(10px * var(--halcyon-pad, 1));
  border: 1px solid var(--po-form-border);
  border-radius: var(--po-form-radius);
  background: var(--po-form-bg);
  color: var(--po-ink);
  box-shadow: var(--po-control-shadow);
  font: inherit;
  font-family: var(--po-font-role);
  font-size: var(--po-fs-m);
  line-height: 1.4;
}
.po-select { cursor: pointer; }
.po-textarea { min-height: 68px; resize: vertical; }
.po-input::placeholder,
.po-textarea::placeholder { color: var(--po-ink-muted); opacity: 1; }
.po-input:hover,
.po-select:hover,
.po-textarea:hover { border-color: color-mix(in srgb, var(--po-accent) 52%, var(--po-form-border)); }
.po-input:focus-visible,
.po-select:focus-visible,
.po-textarea:focus-visible {
  outline: 2px solid var(--po-focus);
  outline-offset: 2px;
  border-color: var(--po-focus);
}
.po-input--invalid,
.po-field--invalid .po-input {
  border-color: var(--po-error-color);
  box-shadow: 0 0 0 1px color-mix(in srgb, var(--po-error-color) 42%, transparent);
}
.po-input-group {
  display: flex;
  align-items: stretch;
  gap: calc(6px * var(--halcyon-gap, 1));
  min-width: 0;
}
.po-input-group .po-input { flex: 1 1 auto; width: auto; }
.po-input-group .po-unit-select {
  flex: 0 0 auto;
  width: auto;
  min-width: 72px;
}

.po-field--check {
  flex-direction: row;
  align-items: flex-start;
  gap: calc(8px * var(--halcyon-gap, 1));
  color: var(--po-ink);
  font-size: var(--po-fs-m);
  line-height: 1.35;
  cursor: pointer;
}
.po-field--check input[type="checkbox"] {
  flex: none;
  width: 18px;
  height: 18px;
  margin: 1px 0 0;
  accent-color: var(--po-on);
}
.po-field--check input[type="checkbox"]:focus-visible {
  outline: 2px solid var(--po-focus);
  outline-offset: 2px;
  border-radius: 4px;
}
.po-check-text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}
.po-check-text > span:first-child { font-weight: var(--po-fw-medium); }
.po-check-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: calc(10px * var(--halcyon-gap, 1));
  align-items: start;
  min-width: 0;
}
.po-editor-note {
  margin: 0;
  padding: calc(9px * var(--halcyon-pad, 1)) calc(11px * var(--halcyon-pad, 1));
  border-radius: var(--po-radius-control);
  background: var(--po-surface-well);
  color: var(--po-ink-muted);
  font-size: var(--po-fs-s);
  line-height: 1.4;
  overflow-wrap: anywhere;
}

/* Fieldsets are block containers: their legends form a clean heading above the
 * body instead of becoming overlapping flex items in real Home Assistant. */
.po-runtime-group {
  display: block;
  min-width: 0;
  min-inline-size: 0;
  margin: 0;
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--po-ink);
}
.po-runtime-group-title {
  display: block;
  float: none;
  width: 100%;
  margin: 0 0 calc(8px * var(--halcyon-gap, 1));
  padding: 0;
  border: 0;
  color: var(--po-ink-strong);
  font-family: var(--po-font-heading-role);
  font-size: var(--po-fs-m);
  font-weight: var(--po-fw-semibold);
  line-height: var(--po-lh-condensed);
  letter-spacing: var(--po-letter-title);
  overflow-wrap: anywhere;
}
.po-fieldset-body {
  display: flex;
  flex-direction: column;
  gap: calc(12px * var(--halcyon-gap, 1));
  min-width: 0;
  padding: calc(12px * var(--halcyon-pad, 1));
  border: var(--po-border-width) solid var(--po-line-soft);
  border-radius: var(--po-radius-control);
  background: var(--po-surface);
  box-shadow: var(--po-well-shadow);
}
.po-fieldset-body.po-fields-grid { display: grid; }
.po-group-description { margin: calc(-2px * var(--halcyon-gap, 1)) 0 0; }
.po-notify-group .po-notify-entry--disabled .po-fields-grid { opacity: 0.68; }
.po-threshold-item { min-width: 0; }
.po-threshold-list {
  display: flex;
  flex-direction: column;
  gap: calc(10px * var(--halcyon-gap, 1));
  min-width: 0;
}
.po-threshold-card {
  display: flex;
  flex-direction: column;
  gap: calc(10px * var(--halcyon-gap, 1));
  min-width: 0;
  padding: calc(12px * var(--halcyon-pad, 1));
  border: var(--po-border-width) solid var(--po-line-soft);
  border-radius: var(--po-radius-control);
  background: var(--po-surface-tile);
  box-shadow: var(--po-tile-shadow);
}
.po-threshold-card--disabled { border-style: dashed; }
.po-threshold-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: calc(8px * var(--halcyon-gap, 1));
  min-width: 0;
}
.po-threshold-summary {
  min-width: 0;
  color: var(--po-ink-strong);
  font-family: var(--po-font-heading-role);
  font-size: var(--po-fs-m);
  font-weight: var(--po-fw-title);
  line-height: var(--po-lh-condensed);
  overflow-wrap: anywhere;
}
.po-threshold-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: calc(8px * var(--halcyon-gap, 1));
}
.po-threshold-toggle {
  gap: 6px;
  font-size: var(--po-fs-s);
  white-space: nowrap;
}
.po-threshold-toggle input[type="checkbox"] { width: 16px; height: 16px; }
.po-threshold-add-row {
  display: flex;
  justify-content: flex-start;
  min-width: 0;
  padding-top: calc(2px * var(--halcyon-gap, 1));
}
.po-notify-variables {
  margin: 0;
  padding: calc(8px * var(--halcyon-pad, 1)) calc(10px * var(--halcyon-pad, 1));
  border-radius: var(--po-radius-small);
  background: var(--po-surface-well);
  color: var(--po-ink-secondary);
  overflow-wrap: anywhere;
}
.po-notify-empty {
  margin: 0;
  color: var(--po-ink-muted);
  font-size: var(--po-fs-s);
  line-height: 1.4;
}
.po-btn {
  appearance: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-height: 36px;
  max-width: 100%;
  padding: calc(7px * var(--halcyon-pad, 1)) calc(14px * var(--halcyon-pad, 1));
  border: 1px solid var(--po-form-border);
  border-radius: var(--po-radius-pill);
  background: var(--po-form-bg);
  color: var(--po-ink);
  box-shadow: var(--po-control-shadow);
  font: inherit;
  font-family: var(--po-font-role);
  font-size: var(--po-fs-s);
  font-weight: var(--po-fw-semibold);
  line-height: 1.25;
  white-space: normal;
  cursor: pointer;
}
.po-btn:hover { background: var(--po-surface-raised); }
.po-btn:focus-visible {
  outline: 2px solid var(--po-focus);
  outline-offset: 2px;
}
.po-btn--primary {
  border-color: transparent;
  background: var(--po-on);
  color: var(--po-on-ink);
}
.po-btn--primary:hover {
  background: var(--po-active-hover);
  color: var(--po-on-ink);
}
.po-btn--danger-ghost {
  border-color: color-mix(in srgb, var(--po-error-color) 45%, transparent);
  background: transparent;
  color: var(--po-error-color);
}
.po-btn--danger-ghost:hover {
  background: color-mix(in srgb, var(--po-error-color) 10%, transparent);
  color: var(--po-error-color);
}

.po-field--entity ha-entity-picker,
.po-field--entity ha-entity-picker::part(base) {
  display: block;
  width: 100%;
  min-width: 0;
  max-width: 100%;
}

.po-editor-insights {
  display: grid;
  grid-template-columns: minmax(0, 0.85fr) minmax(0, 1.15fr);
  gap: calc(12px * var(--halcyon-gap, 1));
  align-items: start;
  min-width: 0;
}
.po-editor-preview,
.po-sources-card {
  display: flex;
  flex-direction: column;
  gap: calc(6px * var(--halcyon-gap, 1));
  min-width: 0;
  padding: calc(12px * var(--halcyon-pad, 1));
  border: var(--po-border-width) solid var(--po-line-soft);
  border-radius: var(--po-radius-control);
  background: var(--po-surface);
  box-shadow: var(--po-well-shadow);
}
.po-editor-preview-label {
  color: var(--po-ink-muted);
  font-family: var(--po-label-font);
  font-size: var(--po-fs-xs);
  font-weight: var(--po-fw-semibold);
  line-height: var(--po-lh-condensed);
  letter-spacing: var(--po-letter-label);
  text-transform: var(--po-label-case);
  overflow-wrap: anywhere;
}
.po-editor-preview-value {
  color: var(--po-ink-strong);
  font-family: var(--po-font-number-role);
  font-size: clamp(26px, 5.4cqw, 36px);
  font-weight: var(--po-fw-number);
  line-height: 1;
  letter-spacing: var(--po-letter-number);
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
}
.po-editor-preview[data-state="unavailable"] .po-editor-preview-value,
.po-editor-preview[data-state="no_load"] .po-editor-preview-value { color: var(--po-ink-muted); }
.po-editor-preview-note {
  color: var(--po-accent-ink);
  font-family: var(--po-label-font);
  font-size: var(--po-fs-xs);
  font-weight: var(--po-fw-semibold);
  letter-spacing: var(--po-letter-label);
  text-transform: var(--po-label-case);
}
.po-editor-preview-detail {
  color: var(--po-ink-muted);
  font-size: var(--po-fs-s);
  line-height: 1.4;
  overflow-wrap: anywhere;
}
.po-insight-title {
  margin: 0;
  color: var(--po-ink-strong);
  font-family: var(--po-font-heading-role);
  font-size: var(--po-fs-m);
  font-weight: var(--po-fw-semibold);
  line-height: var(--po-lh-condensed);
}
.po-source-list {
  display: flex;
  flex-direction: column;
  gap: calc(8px * var(--halcyon-gap, 1));
  min-width: 0;
  margin: 0;
  padding: 0;
}
.po-source-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, auto);
  gap: calc(4px * var(--halcyon-gap, 1)) calc(10px * var(--halcyon-gap, 1));
  align-items: start;
  min-width: 0;
  padding-bottom: calc(8px * var(--halcyon-gap, 1));
  border-bottom: var(--po-border-width) solid var(--po-line-soft);
}
.po-source-row:last-child { padding-bottom: 0; border-bottom: 0; }
.po-source-row dt {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  color: var(--po-ink-secondary);
  font-size: var(--po-fs-s);
  font-weight: var(--po-fw-medium);
  line-height: 1.35;
  overflow-wrap: anywhere;
}
.po-source-entity {
  display: block;
  color: var(--po-ink-muted);
  font-family: var(--po-font-code-role);
  font-size: var(--po-fs-xs);
  font-weight: var(--po-fw-body);
  line-height: 1.3;
  overflow-wrap: anywhere;
}
.po-source-row dd {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
  min-width: 0;
  max-width: 100%;
  margin: 0;
  text-align: right;
}
.po-source-origin {
  color: var(--po-ink-muted);
  font-size: var(--po-fs-xs);
  line-height: 1.25;
  overflow-wrap: anywhere;
}
.po-source-value {
  max-width: 100%;
  color: var(--po-ink-strong);
  font-family: var(--po-font-number-role);
  font-size: var(--po-fs-s);
  font-weight: var(--po-fw-medium);
  line-height: 1.3;
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
}

.po-layout-editor {
  display: flex;
  flex-direction: column;
  min-width: 0;
  border: var(--po-border-width) solid var(--po-line-soft);
  border-radius: var(--po-radius-control);
  background: var(--po-surface);
  overflow: hidden;
}
.po-layout-editor-row {
  display: grid;
  grid-template-columns: 36px minmax(0, 1fr) auto 36px 36px;
  align-items: center;
  gap: calc(8px * var(--halcyon-gap, 1));
  min-width: 0;
  padding: calc(8px * var(--halcyon-pad, 1)) calc(10px * var(--halcyon-pad, 1));
  background: transparent;
}
.po-layout-editor-row + .po-layout-editor-row { border-top: var(--po-border-width) solid var(--po-line-soft); }
.po-layout-editor-row--hidden .po-layout-editor-name { color: var(--po-ink-secondary); }
.po-layout-editor-row--dragging {
  opacity: 0.6;
  background: var(--po-surface-raised);
}
.po-layout-editor-row--drop-before { box-shadow: inset 0 2px 0 var(--po-accent); }
.po-layout-editor-row--drop-after { box-shadow: inset 0 -2px 0 var(--po-accent); }
.po-layout-drag-handle {
  appearance: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  flex: none;
  padding: 0;
  border: 0;
  border-radius: var(--po-radius-control);
  background: transparent;
  color: var(--po-ink-muted);
  cursor: grab;
  user-select: none;
  -webkit-user-select: none;
}
.po-layout-drag-handle:hover {
  background: var(--po-surface-raised);
  color: var(--po-ink-strong);
}
.po-layout-drag-handle:active,
.po-layout-editor-row--dragging .po-layout-drag-handle { cursor: grabbing; color: var(--po-ink-strong); }
.po-layout-drag-handle svg,
.po-layout-move-btn svg {
  display: block;
  width: 18px;
  height: 18px;
}
.po-layout-editor-name {
  min-width: 0;
  color: var(--po-ink);
  font-family: var(--po-font-role);
  font-size: var(--po-fs-m);
  font-weight: var(--po-fw-medium);
  line-height: 1.35;
  overflow-wrap: anywhere;
}
.po-layout-visibility-btn {
  min-height: 36px;
  padding: calc(6px * var(--halcyon-pad, 1)) calc(10px * var(--halcyon-pad, 1));
  white-space: nowrap;
}
.po-layout-visibility-btn:active { background: var(--po-surface-pressed); }
.po-layout-visibility-btn[data-visible="false"] {
  border-style: dashed;
  color: var(--po-ink-secondary);
}
.po-layout-move-btn {
  appearance: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  padding: 0;
  border: 1px solid var(--po-form-border);
  border-radius: var(--po-radius-control);
  background: var(--po-form-bg);
  color: var(--po-ink-secondary);
  box-shadow: var(--po-control-shadow);
  cursor: pointer;
}
.po-layout-move-btn:hover:not(:disabled) {
  background: var(--po-surface-raised);
  color: var(--po-ink-strong);
}
.po-layout-move-btn:active:not(:disabled) { background: var(--po-surface-pressed); }
.po-layout-move-btn:focus-visible {
  outline: 2px solid var(--po-focus);
  outline-offset: 2px;
}
.po-layout-move-btn:disabled {
  color: var(--po-disabled-ink);
  cursor: not-allowed;
  opacity: 0.5;
  box-shadow: none;
}

@container po-editor (max-width: 560px) {
  .po-editor { padding: calc(12px * var(--halcyon-pad, 1)); gap: calc(12px * var(--halcyon-gap, 1)); }
  .po-editor-section { padding: calc(12px * var(--halcyon-pad, 1)); border-radius: var(--po-radius-control); }
  .po-fields-grid,
  .po-check-row,
  .po-editor-insights { grid-template-columns: minmax(0, 1fr); }
  .po-fieldset-body { padding: calc(10px * var(--halcyon-pad, 1)); }
  .po-editor-preview-value { font-size: clamp(24px, 8cqw, 32px); }
}
@container po-editor (max-width: 380px) {
  .po-editor { padding: calc(10px * var(--halcyon-pad, 1)); }
  .po-layout-editor-row { gap: calc(5px * var(--halcyon-gap, 1)); padding: calc(7px * var(--halcyon-pad, 1)) calc(8px * var(--halcyon-pad, 1)); }
  .po-layout-visibility-btn { padding: calc(6px * var(--halcyon-pad, 1)) calc(8px * var(--halcyon-pad, 1)); }
  .po-threshold-head { align-items: flex-start; }
  .po-threshold-actions { width: 100%; justify-content: space-between; }
  .po-source-row { grid-template-columns: minmax(0, 1fr); }
  .po-source-row dd { align-items: flex-start; text-align: left; }
  .po-input-group { flex-wrap: wrap; }
  .po-input-group .po-unit-select { flex: 1 1 72px; }
}
`;
const RUNTIME_WS_TYPE = "power_outages/runtime_calculate";
const SETTINGS_GET_WS_TYPE = "power_outages/settings_get";
const SETTINGS_SAVE_WS_TYPE = "power_outages/settings_save";
const RUNTIME_SCHEMA_VERSION = 3;
const HISTORY_UI_STORAGE_PREFIX = "power-outages-card.ui.v1.";
const CARD_INSTANCE_ID_PATTERN = /^[a-z0-9][a-z0-9-]{7,63}$/;
const activeInstanceOwners = new Map();
const anonymousInstanceSlots = new Map();
const RUNTIME_DEBOUNCE_MS = 80;
const RUNTIME_EXPIRY_MARGIN_MS = 1000;
const RUNTIME_DEFAULT_MIN_SOC = 10;
const RUNTIME_DEFAULT_MAX_SOC = 100;
const RUNTIME_STRING_FIELDS = [
  "capacity_source",
  "capacity_entity",
  "capacity_unit",
  "soc_entity",
  "min_soc_source",
  "min_soc_entity",
  "max_soc_source",
  "max_soc_entity",
  "load_entity",
];
const RUNTIME_NUMBER_FIELDS = ["capacity_value", "min_soc", "max_soc"];
const RUNTIME_ENTITY_FIELDS = [
  "grid_entity",
  "capacity_entity",
  "soc_entity",
  "min_soc_entity",
  "max_soc_entity",
  "load_entity",
];
const RUNTIME_ENTITY_DOMAINS = {
  grid_entity: ["binary_sensor"],
  capacity_entity: ["sensor"],
  soc_entity: ["sensor"],
  min_soc_entity: ["sensor", "number", "input_number"],
  max_soc_entity: ["sensor", "number", "input_number"],
  load_entity: ["sensor"],
};
const NOTIFICATION_PRIORITIES = ["low", "normal", "high", "critical"];
const NOTIFICATION_PRIORITY_LABELS = {
  low: "editor_notify_priority_low",
  normal: "editor_notify_priority_normal",
  high: "editor_notify_priority_high",
  critical: "editor_notify_priority_critical",
};

const LAYOUT_IDS = [
  "power_source",
  "outage_status",
  "battery_runtime",
  "history",
  "availability",
  "statistics",
];
const LAYOUT_HALF_IDS = new Set(["power_source", "outage_status"]);
const LAYOUT_LABEL_KEYS = {
  power_source: "layout_power_source",
  outage_status: "layout_outage_status",
  battery_runtime: "layout_battery_runtime",
  history: "layout_history",
  availability: "layout_availability",
  statistics: "layout_statistics",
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
    runtime_label: "Battery backup time",
    runtime_no_data: "No data",
    runtime_no_load: "No load",
    runtime_not_configured: "No data",
    clock_h: "h",
    clock_min: "min",
    clock_s: "s",
    stats_title: "Outage statistics",
    stat_last: "Last",
    stat_average: "Average",
    stat_total: "Total",
    stat_average_insufficient: "Not enough completed outages to show a trend",
    stat_average_chart_aria: "Rolling average outage duration ({count} completed outages). Latest average: {latest}.",
    stat_average_open_aria: "Average: {value} — open history of changes",
    stat_average_dialog_description: "Rolling average of completed outage durations from up to the last {window} completed outages in chronological order.",
    stat_average_dialog_current: "Current rolling average",
    stat_average_dialog_included: "Completed outages included: {count}",
    stat_average_dialog_points_title: "History of changes",
    stat_average_dialog_points_aria: "Rolling average values over successive completed outages",
    stat_average_dialog_chart_aria: "Rolling average history: {count} completed outages from {first} to {last}. Latest average: {latest}.",
    stat_average_dialog_window: "window: max {window}",
    stat_average_dialog_sample: "in rolling window: {count} of {window}",
    stat_average_dialog_limited: "Limited history: {count} completed outage(s) available; a trend line needs at least {min} points.",
    stat_average_dialog_no_data: "No completed outages in the available history.",
    stat_average_dialog_close: "Close average history",
    outage_forms: [
      "outage",
      "outages"
    ],
    availability_title: "Supply availability",
    availability_heading: "Availability",
    period_today: "Today",
    months: [
      "January",
      "February",
      "March",
      "April",
      "May",
      "June",
      "July",
      "August",
      "September",
      "October",
      "November",
      "December"
    ],
    period_summary: "Outages: {count} · {duration}",
    period_count: "Outages: {count}",
    period_outages: "{period} ({count})",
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
    runtime_aria: "Battery backup time",
    editor_title: "Power Outages card",
    editor_language: "Language",
    editor_language_auto: "Automatic",
    editor_title_label: "Title",
    editor_title_placeholder: "Default card title",
    editor_history_limit: "History rows",
    editor_show_history: "Show outage history",
    editor_compact: "Compact spacing",
    editor_note: "Other integration options, including the notification service, are available in Configure.",
    runtime_capacity: "Capacity",
    runtime_available_energy: "Available energy",
    runtime_soc: "SOC",
    runtime_range: "Range",
    runtime_load: "Load",
    runtime_details_aria: "Battery runtime details",
    runtime_details_hide: "Hide additional parameters",
    runtime_details_show: "Show additional parameters",
    runtime_high_soc: "Max SOC",
    editor_section_runtime: "Battery backup time",
    editor_runtime_description: "Estimate how long the home can run from energy storage during a power outage at the current load.",
    editor_runtime_measurements_title: "Measurements",
    editor_runtime_storage_title: "Energy storage",
    editor_grid_label: "Mains power state",
    editor_grid_hint: "Select the entity that shows whether the home is powered from the mains grid. ON means power is present, OFF means it is absent.",
    editor_load_label: "Current house load",
    editor_load_hint: "Select the entity that shows how much power the home is using right now.",
    editor_soc_label: "Current battery SOC",
    editor_soc_hint: "Select the entity that shows what percentage of energy remains in the battery right now.",
    editor_capacity_source_label: "Capacity source",
    editor_capacity_source_hint: "Select a Home Assistant entity or enter the total battery capacity manually.",
    editor_source_entity: "Home Assistant entity",
    editor_source_manual: "Manual value",
    editor_capacity_entity_label: "Battery capacity entity",
    editor_capacity_entity_hint: "The entity must provide total battery capacity in Wh or kWh.",
    editor_capacity_label: "Battery capacity",
    editor_capacity_hint: "Enter the total battery capacity or select the entity that provides it.",
    editor_capacity_unit_label: "Capacity unit",
    editor_min_soc_source_label: "Minimum SOC source",
    editor_min_soc_source_hint: "Select a Home Assistant entity or enter the reserve manually.",
    editor_min_soc_label: "Minimum SOC",
    editor_min_soc_hint: "The battery level to keep as a reserve. Below this value no further energy is assumed to be used.",
    editor_min_soc_entity_label: "Minimum SOC entity",
    editor_min_soc_entity_hint: "The entity must provide the minimum reserve level in percent.",
    editor_max_soc_source_label: "Maximum SOC source",
    editor_max_soc_source_hint: "Select a Home Assistant entity or enter the charging limit manually.",
    editor_max_soc_label: "Maximum SOC",
    editor_max_soc_hint: "Maximum battery charge level if charging is limited. Leave at 100% when there is no limit.",
    editor_max_soc_entity_label: "Maximum SOC entity",
    editor_max_soc_entity_hint: "The entity must provide the maximum charge level in percent.",
    editor_select_entity: "Select an entity…",
    editor_invalid_number: "Enter a valid value.",
    editor_invalid_soc_range: "Minimum SOC must be lower than maximum SOC.",
    editor_preview_title: "Battery runtime preview",
    editor_sources_title: "Parameter sources",
    editor_value_unavailable: "No data",
    editor_notifications_title: "Notifications",
    editor_notifications_description: "Configure messages sent through the notification service selected in the integration options.",
    editor_notify_outage_title: "Outage notification",
    editor_notify_restore_title: "Power restored notification",
    editor_notify_soc_title: "SOC threshold notifications",
    editor_notify_enabled: "Enabled",
    editor_notify_name: "Name (optional)",
    editor_notify_threshold: "SOC threshold (%)",
    editor_notify_title: "Title",
    editor_notify_message: "Message",
    editor_notify_icon: "Icon",
    editor_notify_priority: "Priority",
    editor_notify_priority_low: "Low",
    editor_notify_priority_normal: "Normal",
    editor_notify_priority_high: "High",
    editor_notify_priority_critical: "Critical",
    editor_notify_add: "Add notification",
    editor_notify_delete: "Delete",
    editor_notify_empty: "No SOC thresholds configured yet.",
    editor_notify_variables_hint: "Available variables: {soc}, {threshold}, {duration}, {load}, {runtime}, {capacity}, {name}. Unknown placeholders are left unchanged.",
    editor_notify_duplicate_threshold: "SOC thresholds must be unique.",
    editor_notify_invalid_threshold: "Enter a threshold from 0 to 100%.",
    editor_notify_remove_aria: "Remove notification",
    editor_notify_default_outage_title: "Power outage",
    editor_notify_default_outage_message: "Mains power loss detected. The home is running from energy storage.",
    editor_notify_default_restore_title: "Power restored",
    editor_notify_default_restore_message: "Mains power has been restored.",
    editor_notify_default_soc_title: "Low battery",
    editor_notify_default_soc_message: "Battery level is {soc}% during a power outage. Estimated time left: {runtime}.",
    editor_notify_outage_hint: "Sent once after a mains power loss is confirmed.",
    editor_notify_restore_hint: "Sent when mains power returns and the outage is closed.",
    editor_notify_soc_hint: "Sent once per outage when the battery SOC drops to or below the configured threshold.",
    editor_notify_enabled_hint: "Turn this notification on or off.",
    editor_notify_name_hint: "Optional label that helps identify this threshold in the list.",
    editor_notify_threshold_hint: "Notification is sent when SOC falls to or below this percentage.",
    editor_notify_title_hint: "Title of the notification.",
    editor_notify_message_hint: "Message body. The variables listed below can be used.",
    editor_notify_icon_hint: "Optional Material Design icon, for example mdi:battery-alert.",
    editor_notify_priority_hint: "Priority passed to the notification service.",
    editor_settings_saving: "Saving settings…",
    editor_settings_saved: "Settings saved.",
    editor_settings_error: "Could not save settings. Check administrator permissions and try again.",
    editor_settings_readonly: "Settings could not be saved: administrator permissions are required.",
    editor_notify_field_required: "This field is required.",
    editor_title_hint: "Title displayed on the card. Leave empty to use the default.",
    editor_language_hint: "Language of the card and editor interface.",
    editor_history_limit_hint: "Maximum number of outages shown in the history list (1–25).",
    editor_show_history_hint: "Show the Recent outages section on the card.",
    editor_compact_hint: "Use a more compact card layout.",
    editor_layout_title: "Visibility and order",
    editor_layout_hint: "Manage tile visibility and order. Use the drag handle or Up/Down buttons to reorder; hidden tiles keep their position.",
    editor_layout_hide: "Hide",
    editor_layout_show: "Show",
    editor_layout_move_up: "Move up",
    editor_layout_move_down: "Move down",
    editor_layout_drag: "Drag to reorder",
    layout_power_source: "Power source",
    layout_outage_status: "Outage status",
    layout_battery_runtime: "Battery backup time",
    layout_history: "Recent outages",
    layout_availability: "Supply availability",
    layout_statistics: "Outage statistics"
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
    runtime_no_data: "Brak danych",
    runtime_no_load: "Brak obciążenia",
    runtime_not_configured: "Brak danych",
    clock_h: "h",
    clock_min: "min",
    clock_s: "s",
    stats_title: "Statystyki awarii",
    stat_last: "Ostatnio",
    stat_average: "Średnio",
    stat_total: "Łącznie",
    stat_average_insufficient: "Za mało zakończonych awarii, aby pokazać trend",
    stat_average_chart_aria: "Średnia krocząca czasu trwania awarii ({count} zakończonych awarii). Ostatnia średnia: {latest}.",
    stat_average_open_aria: "Średnio: {value} — otwórz historię zmian",
    stat_average_dialog_description: "Średnia krocząca czasu trwania zakończonych awarii z maksymalnie {window} ostatnich zakończonych zdarzeń w kolejności chronologicznej.",
    stat_average_dialog_current: "Bieżąca średnia krocząca",
    stat_average_dialog_included: "Liczba uwzględnionych zakończonych awarii: {count}",
    stat_average_dialog_points_title: "Historia zmian",
    stat_average_dialog_points_aria: "Wartości średniej kroczącej po kolejnych zakończonych awariach",
    stat_average_dialog_chart_aria: "Historia średniej kroczącej: {count} zakończonych awarii od {first} do {last}. Najnowsza średnia: {latest}.",
    stat_average_dialog_window: "okno: maks. {window}",
    stat_average_dialog_sample: "w oknie kroczącym: {count} z {window}",
    stat_average_dialog_limited: "Ograniczona historia: dostępnych zakończonych awarii: {count}; wykres trendu wymaga co najmniej {min} punktów.",
    stat_average_dialog_no_data: "Brak zakończonych awarii w dostępnej historii.",
    stat_average_dialog_close: "Zamknij historię średniej",
    outage_forms: [
      "awaria",
      "awarie",
      "awarii"
    ],
    availability_title: "Dostępność zasilania",
    availability_heading: "Dostępność",
    period_today: "Dzisiaj",
    months: [
      "styczeń",
      "luty",
      "marzec",
      "kwiecień",
      "maj",
      "czerwiec",
      "lipiec",
      "sierpień",
      "wrzesień",
      "październik",
      "listopad",
      "grudzień"
    ],
    period_summary: "Awarie: {count} · {duration}",
    period_count: "Awarie: {count}",
    period_outages: "{period} ({count})",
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
    runtime_aria: "Czas podtrzymania magazynu energii",
    editor_title: "Karta Power Outages",
    editor_language: "Język",
    editor_language_auto: "Automatyczny",
    editor_title_label: "Tytuł",
    editor_title_placeholder: "Domyślny tytuł karty",
    editor_history_limit: "Liczba wierszy historii",
    editor_show_history: "Pokaż historię awarii",
    editor_compact: "Kompaktowe odstępy",
    editor_note: "Pozostałe opcje integracji, w tym usługa powiadomień, znajdują się w Konfiguruj.",
    runtime_capacity: "Pojemność",
    runtime_available_energy: "Dostępna energia",
    runtime_soc: "SOC",
    runtime_range: "Zakres",
    runtime_load: "Obciążenie",
    runtime_details_aria: "Szczegóły czasu podtrzymania",
    runtime_details_hide: "Ukryj dodatkowe parametry",
    runtime_details_show: "Pokaż dodatkowe parametry",
    runtime_high_soc: "Maks. SOC",
    editor_section_runtime: "Czas podtrzymania",
    editor_runtime_description: "Określ, jak oszacować czas podtrzymania domu z magazynu podczas awarii sieci przy bieżącym obciążeniu.",
    editor_runtime_measurements_title: "Dane pomiarowe",
    editor_runtime_storage_title: "Magazyn energii",
    editor_grid_label: "Stan zasilania z sieci",
    editor_grid_hint: "Wybierz encję informującą, czy dom jest zasilany z sieci energetycznej. Stan ON oznacza obecność zasilania, OFF oznacza jego brak.",
    editor_load_label: "Aktualne obciążenie domu",
    editor_load_hint: "Wybierz encję pokazującą, ile mocy dom pobiera w tej chwili.",
    editor_soc_label: "Aktualny SOC baterii",
    editor_soc_hint: "Wybierz encję pokazującą, ile procent energii pozostało obecnie w baterii.",
    editor_capacity_source_label: "Źródło pojemności",
    editor_capacity_source_hint: "Wybierz encję Home Assistant lub wpisz całkowitą pojemność baterii ręcznie.",
    editor_source_entity: "Encja Home Assistant",
    editor_source_manual: "Wartość ręczna",
    editor_capacity_entity_label: "Encja pojemności magazynu",
    editor_capacity_entity_hint: "Encja musi udostępniać całkowitą pojemność baterii w Wh lub kWh.",
    editor_capacity_label: "Pojemność magazynu",
    editor_capacity_hint: "Podaj całkowitą pojemność baterii lub wybierz encję, która ją udostępnia.",
    editor_capacity_unit_label: "Jednostka pojemności",
    editor_min_soc_source_label: "Źródło minimalnego SOC",
    editor_min_soc_source_hint: "Wybierz encję Home Assistant lub wpisz wartość rezerwy ręcznie.",
    editor_min_soc_label: "Minimalny SOC",
    editor_min_soc_hint: "Poziom baterii, który ma pozostać jako rezerwa. Poniżej tej wartości nie zakładamy dalszego korzystania z energii.",
    editor_min_soc_entity_label: "Encja minimalnego SOC",
    editor_min_soc_entity_hint: "Encja musi udostępniać minimalny poziom rezerwy w procentach.",
    editor_max_soc_source_label: "Źródło maksymalnego SOC",
    editor_max_soc_source_hint: "Wybierz encję Home Assistant lub wpisz limit ładowania ręcznie.",
    editor_max_soc_label: "Maksymalny SOC",
    editor_max_soc_hint: "Maksymalny poziom naładowania baterii, jeśli ograniczasz jej ładowanie. Jeśli nie masz takiego limitu, pozostaw 100%.",
    editor_max_soc_entity_label: "Encja maksymalnego SOC",
    editor_max_soc_entity_hint: "Encja musi udostępniać maksymalny poziom naładowania w procentach.",
    editor_select_entity: "Wybierz encję…",
    editor_invalid_number: "Wpisz poprawną wartość.",
    editor_invalid_soc_range: "Minimalny SOC musi być niższy niż maksymalny.",
    editor_preview_title: "Podgląd czasu zasilania",
    editor_sources_title: "Źródła parametrów",
    editor_value_unavailable: "Brak danych",
    editor_notifications_title: "Powiadomienia",
    editor_notifications_description: "Skonfiguruj komunikaty wysyłane przez usługę powiadomień wybraną w opcjach integracji.",
    editor_notify_outage_title: "Powiadomienie o awarii",
    editor_notify_restore_title: "Powiadomienie o powrocie",
    editor_notify_soc_title: "Powiadomienia o progach SOC",
    editor_notify_enabled: "Włączone",
    editor_notify_name: "Nazwa (opcjonalnie)",
    editor_notify_threshold: "Próg SOC (%)",
    editor_notify_title: "Tytuł",
    editor_notify_message: "Treść",
    editor_notify_icon: "Ikona",
    editor_notify_priority: "Priorytet",
    editor_notify_priority_low: "Niski",
    editor_notify_priority_normal: "Normalny",
    editor_notify_priority_high: "Wysoki",
    editor_notify_priority_critical: "Krytyczny",
    editor_notify_add: "Dodaj powiadomienie",
    editor_notify_delete: "Usuń",
    editor_notify_empty: "Nie dodano jeszcze progów SOC.",
    editor_notify_variables_hint: "Dostępne zmienne: {soc}, {threshold}, {duration}, {load}, {runtime}, {capacity}, {name}. Nieznane placeholdery pozostaną bez zmian.",
    editor_notify_duplicate_threshold: "Progi SOC muszą być unikalne.",
    editor_notify_invalid_threshold: "Wpisz próg od 0 do 100%.",
    editor_notify_remove_aria: "Usuń powiadomienie",
    editor_notify_default_outage_title: "Awaria zasilania",
    editor_notify_default_outage_message: "Wykryto brak zasilania z sieci. Dom korzysta z magazynu energii.",
    editor_notify_default_restore_title: "Powrót zasilania",
    editor_notify_default_restore_message: "Zasilanie z sieci zostało przywrócone.",
    editor_notify_default_soc_title: "Niski poziom baterii",
    editor_notify_default_soc_message: "Poziom baterii wynosi {soc}% podczas awarii zasilania. Szacowany pozostały czas: {runtime}.",
    editor_notify_outage_hint: "Wysyłane raz po potwierdzeniu utraty zasilania z sieci.",
    editor_notify_restore_hint: "Wysyłane po potwierdzeniu powrotu zasilania i zamknięciu awarii.",
    editor_notify_soc_hint: "Wysyłane raz podczas awarii, gdy SOC baterii spadnie do wybranego progu lub poniżej.",
    editor_notify_enabled_hint: "Włącz lub wyłącz to powiadomienie.",
    editor_notify_name_hint: "Opcjonalna nazwa ułatwiająca rozpoznanie progu na liście.",
    editor_notify_threshold_hint: "Powiadomienie zostanie wysłane, gdy SOC spadnie do tego poziomu lub poniżej.",
    editor_notify_title_hint: "Tytuł powiadomienia.",
    editor_notify_message_hint: "Treść powiadomienia. Możesz użyć zmiennych wymienionych poniżej.",
    editor_notify_icon_hint: "Opcjonalna ikona Material Design, np. mdi:battery-alert.",
    editor_notify_priority_hint: "Priorytet przekazywany do usługi powiadomień.",
    editor_settings_saving: "Zapisywanie ustawień…",
    editor_settings_saved: "Ustawienia zapisane.",
    editor_settings_error: "Nie udało się zapisać ustawień. Sprawdź uprawnienia administratora i spróbuj ponownie.",
    editor_settings_readonly: "Nie można zapisać ustawień: wymagane są uprawnienia administratora.",
    editor_notify_field_required: "To pole jest wymagane.",
    editor_title_hint: "Tytuł widoczny na karcie. Pozostaw pusty, aby użyć domyślnego.",
    editor_language_hint: "Język interfejsu karty i edytora.",
    editor_history_limit_hint: "Maksymalna liczba awarii wyświetlanych na liście (1–25).",
    editor_show_history_hint: "Pokazuj sekcję Ostatnie awarie na karcie.",
    editor_compact_hint: "Użyj bardziej zwartego układu karty.",
    editor_layout_title: "Widoczność i kolejność",
    editor_layout_hint: "Zarządzaj widocznością i kolejnością kafelków. Użyj uchwytu przeciągania lub przycisków w górę/w dół; ukryty kafelek zachowuje swoją pozycję.",
    editor_layout_hide: "Ukryj",
    editor_layout_show: "Pokaż",
    editor_layout_move_up: "Przesuń w górę",
    editor_layout_move_down: "Przesuń w dół",
    editor_layout_drag: "Przeciągnij, aby zmienić kolejność",
    layout_power_source: "Źródło zasilania",
    layout_outage_status: "Awaria zasilania",
    layout_battery_runtime: "Czas podtrzymania",
    layout_history: "Ostatnie awarie",
    layout_availability: "Dostępność zasilania",
    layout_statistics: "Statystyki awarii"
  }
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

// Material Design Icons from the standard Home Assistant MDI set.
const MDI_ICONS = {
  "mdi:history": "M13.5,8H12V13L16.28,15.54L17,14.33L13.5,12.25V8M13,3A9,9 0 0,0 4,12H1L4.96,16.03L9,12H6A7,7 0 0,1 13,5A7,7 0 0,1 20,12A7,7 0 0,1 13,19C11.07,19 9.32,18.21 8.06,16.94L6.64,18.36C8.27,20 10.5,21 13,21A9,9 0 0,0 22,12A9,9 0 0,0 13,3",
  "mdi:calendar-clock": "M15,13H16.5V15.82L18.94,17.23L18.19,18.53L15,16.69V13M19,8H5V19H9.67C9.24,18.09 9,17.07 9,16A7,7 0 0,1 16,9C17.07,9 18.09,9.24 19,9.67V8M5,21C3.89,21 3,20.1 3,19V5C3,3.89 3.89,3 5,3H6V1H8V3H16V1H18V3H19A2,2 0 0,1 21,5V11.1C22.24,12.36 23,14.09 23,16A7,7 0 0,1 16,23C14.09,23 12.36,22.24 11.1,21H5M16,11.15A4.85,4.85 0 0,0 11.15,16C11.15,18.68 13.32,20.85 16,20.85A4.85,4.85 0 0,0 20.85,16C20.85,13.32 18.68,11.15 16,11.15Z",
  "mdi:chevron-down": "M7.41,8.58L12,13.17L16.59,8.58L18,10L12,16L6,10L7.41,8.58Z",
  "mdi:arrow-up": "M13,20H11V8L5.5,13.5L4.08,12.08L12,4.16L19.92,12.08L18.5,13.5L13,8V20Z",
  "mdi:arrow-down": "M11,4H13V16L18.5,10.5L19.92,11.92L12,19.84L4.08,11.92L5.5,10.5L11,16V4Z",
  "mdi:drag": "M7,19H9V21H7V19M11,19H13V21H11V19M15,19H17V21H15V19M7,15H9V17H7V15M11,15H13V17H11V15M15,15H17V17H15V15M7,11H9V13H7V11M11,11H13V13H11V11M15,11H17V13H15V11M7,7H9V9H7V7M11,7H13V9H11V7M15,7H17V9H15V7M7,3H9V5H7V3M11,3H13V5H11V3M15,3H17V5H15V3Z",
  "mdi:close": "M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z",
  "mdi:chart-donut": "M13,2.05V5.08C16.39,5.57 19,8.47 19,12C19,12.9 18.82,13.75 18.5,14.54L21.12,16.07C21.68,14.83 22,13.45 22,12C22,6.82 18.05,2.55 13,2.05M12,19A7,7 0 0,1 5,12C5,8.47 7.61,5.57 11,5.08V2.05C5.94,2.55 2,6.81 2,12A10,10 0 0,0 12,22C15.3,22 18.23,20.39 20.05,17.91L17.45,16.38C16.17,18 14.21,19 12,19Z",
  "mdi:timer-outline": "M12,20A7,7 0 0,1 5,13A7,7 0 0,1 12,6A7,7 0 0,1 19,13A7,7 0 0,1 12,20M19.03,7.39L20.45,5.97C20,5.46 19.55,5 19.04,4.56L17.62,6C16.07,4.74 14.12,4 12,4A9,9 0 0,0 3,13A9,9 0 0,0 12,22C17,22 21,17.97 21,13C21,10.88 20.26,8.93 19.03,7.39M11,14H13V8H11M15,1H9V3H15V1Z",
  "mdi:counter": "M4,4H20A2,2 0 0,1 22,6V18A2,2 0 0,1 20,20H4A2,2 0 0,1 2,18V6A2,2 0 0,1 4,4M4,6V18H11V6H4M20,18V6H18.76C19,6.54 18.95,7.07 18.95,7.13C18.88,7.8 18.41,8.5 18.24,8.75L15.91,11.3L19.23,11.28L19.24,12.5L14.04,12.47L14,11.47C14,11.47 17.05,8.24 17.2,7.95C17.34,7.67 17.91,6 16.5,6C15.27,6.05 15.41,7.3 15.41,7.3L13.87,7.31C13.87,7.31 13.88,6.65 14.25,6H13V18H15.58L15.57,17.14L16.54,17.13C16.54,17.13 17.45,16.97 17.46,16.08C17.5,15.08 16.65,15.08 16.5,15.08C16.37,15.08 15.43,15.13 15.43,15.95H13.91C13.91,15.95 13.95,13.89 16.5,13.89C19.1,13.89 18.96,15.91 18.96,15.91C18.96,15.91 19,17.16 17.85,17.63L18.37,18H20M8.92,16H7.42V10.2L5.62,10.76V9.53L8.76,8.41H8.92V16Z",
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

function defaultLayoutConfig() {
  return { order: [...LAYOUT_IDS], hidden: [] };
}

function normalizeLayoutConfig(raw, showHistory = true) {
  const source = raw && typeof raw === "object" && !Array.isArray(raw) ? raw : null;
  const order = [];
  const rawOrder = source && Array.isArray(source.order) ? source.order : [];
  for (const value of rawOrder) {
    const id = typeof value === "string" ? value.trim() : "";
    if (LAYOUT_IDS.includes(id) && !order.includes(id)) order.push(id);
  }
  for (const id of LAYOUT_IDS) {
    if (!order.includes(id)) order.push(id);
  }
  let hidden;
  if (source && Array.isArray(source.hidden)) {
    hidden = [];
    for (const value of source.hidden) {
      const id = typeof value === "string" ? value.trim() : "";
      if (LAYOUT_IDS.includes(id) && !hidden.includes(id)) hidden.push(id);
    }
  } else {
    hidden = showHistory === false ? ["history"] : [];
  }
  return { order, hidden };
}

function reorderLayoutOrder(order, id, newPosition) {
  const current = normalizeLayoutConfig({ order, hidden: [] }).order;
  if (!current.includes(id)) return current;
  const target = Math.max(1, Math.min(current.length, Number.isInteger(newPosition) ? newPosition : current.indexOf(id) + 1));
  const without = current.filter((item) => item !== id);
  without.splice(target - 1, 0, id);
  return without;
}

function moveLayoutOrderByOffset(order, id, offset) {
  const current = normalizeLayoutConfig({ order, hidden: [] }).order;
  const from = current.indexOf(id);
  const step = Number.isInteger(offset) ? offset : 0;
  const to = from + step;
  if (from < 0 || step === 0 || to < 0 || to >= current.length) return current;
  const next = [...current];
  const [item] = next.splice(from, 1);
  next.splice(to, 0, item);
  return next;
}

function reorderLayoutOrderByDrop(order, sourceId, targetId, position) {
  const current = normalizeLayoutConfig({ order, hidden: [] }).order;
  if (!current.includes(sourceId)) return current;
  const without = current.filter((item) => item !== sourceId);
  if (!targetId) {
    without.push(sourceId);
    return without;
  }
  if (targetId === sourceId || !without.includes(targetId)) return current;
  const targetIndex = without.indexOf(targetId);
  const insertIndex = position === "after" ? targetIndex + 1 : targetIndex;
  without.splice(insertIndex, 0, sourceId);
  return without;
}

function layoutVisibility(config) {
  const layout = normalizeLayoutConfig(config && config.layout, config ? config.show_history !== false : true);
  return { layout, hidden: new Set(layout.hidden) };
}

function normalizeInstanceId(value) {
  return typeof value === "string" && CARD_INSTANCE_ID_PATTERN.test(value.trim()) ? value.trim() : "";
}

function generateInstanceId() {
  let random = "";
  try {
    if (typeof crypto !== "undefined" && crypto && typeof crypto.randomUUID === "function") {
      random = crypto.randomUUID();
    }
  } catch (error) {
    random = "";
  }
  if (!random) random = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
  const candidate = `po-${String(random).toLowerCase().replace(/[^a-z0-9-]/g, "").slice(0, 48)}`;
  if (CARD_INSTANCE_ID_PATTERN.test(candidate)) return candidate;
  return `po-${Date.now().toString(36)}-${Math.floor(Math.random() * 1e9).toString(36)}`;
}

function getBrowserStorage() {
  try {
    if (typeof window !== "undefined" && window && window.localStorage) return window.localStorage;
  } catch (error) {
    /* localStorage may be blocked (private mode / third-party context) */
  }
  try {
    if (typeof localStorage !== "undefined" && localStorage) return localStorage;
  } catch (error) {
    /* storage access can throw; the card falls back to default UI state */
  }
  return null;
}

function historyStateStorageKey(instanceId) {
  return `${HISTORY_UI_STORAGE_PREFIX}${instanceId}.history`;
}

function historyAliasStorageKey(fingerprint, slot) {
  return `${HISTORY_UI_STORAGE_PREFIX}alias.${fingerprint}.${slot}`;
}

function configInstanceFingerprint(config) {
  try {
    const normalized = normalizeConfig(config);
    const copy = Object.assign({}, normalized);
    delete copy.instance_id;
    const text = JSON.stringify(copy);
    let hash = 5381;
    for (let index = 0; index < text.length; index += 1) {
      hash = ((hash * 33) ^ text.charCodeAt(index)) >>> 0;
    }
    return hash.toString(36);
  } catch (error) {
    return "unknown";
  }
}

function readStoredHistoryState(instanceId, storage) {
  if (!instanceId) return { found: false, expanded: true };
  const store = storage || getBrowserStorage();
  if (!store || typeof store.getItem !== "function") return { found: false, expanded: true };
  try {
    const raw = store.getItem(historyStateStorageKey(instanceId));
    if (!raw) return { found: false, expanded: true };
    const parsed = JSON.parse(raw);
    if (parsed && typeof parsed === "object" && typeof parsed.historyExpanded === "boolean") {
      return { found: true, expanded: parsed.historyExpanded };
    }
  } catch (error) {
    /* corrupt or inaccessible entry falls back to the default expanded state */
  }
  return { found: false, expanded: true };
}

function readPersistedHistoryExpanded(instanceId, storage) {
  return readStoredHistoryState(instanceId, storage).expanded;
}

function writePersistedHistoryExpanded(instanceId, expanded, storage) {
  if (!instanceId) return false;
  const store = storage || getBrowserStorage();
  if (!store || typeof store.setItem !== "function") return false;
  try {
    store.setItem(historyStateStorageKey(instanceId), JSON.stringify({ historyExpanded: expanded === true }));
    return true;
  } catch (error) {
    return false;
  }
}

function runtimeStateStorageKey(instanceId) {
  return `${HISTORY_UI_STORAGE_PREFIX}${instanceId}.runtime`;
}

function readStoredRuntimeState(instanceId, storage) {
  if (!instanceId) return { found: false, expanded: true };
  const store = storage || getBrowserStorage();
  if (!store || typeof store.getItem !== "function") return { found: false, expanded: true };
  try {
    const raw = store.getItem(runtimeStateStorageKey(instanceId));
    if (!raw) return { found: false, expanded: true };
    const parsed = JSON.parse(raw);
    if (parsed && typeof parsed === "object" && typeof parsed.runtimeExpanded === "boolean") {
      return { found: true, expanded: parsed.runtimeExpanded };
    }
  } catch (error) {
    /* corrupt or inaccessible entry falls back to the default expanded state */
  }
  return { found: false, expanded: true };
}

function readPersistedRuntimeExpanded(instanceId, storage) {
  return readStoredRuntimeState(instanceId, storage).expanded;
}

function writePersistedRuntimeExpanded(instanceId, expanded, storage) {
  if (!instanceId) return false;
  const store = storage || getBrowserStorage();
  if (!store || typeof store.setItem !== "function") return false;
  try {
    store.setItem(runtimeStateStorageKey(instanceId), JSON.stringify({ runtimeExpanded: expanded === true }));
    return true;
  } catch (error) {
    return false;
  }
}

function readStoredAlias(aliasKey, storage) {
  if (!aliasKey) return "";
  const store = storage || getBrowserStorage();
  if (!store || typeof store.getItem !== "function") return "";
  try {
    const raw = store.getItem(aliasKey);
    return normalizeInstanceId(raw || "");
  } catch (error) {
    return "";
  }
}

function writeStoredAlias(aliasKey, instanceId, storage) {
  if (!aliasKey || !instanceId) return false;
  const store = storage || getBrowserStorage();
  if (!store || typeof store.setItem !== "function") return false;
  try {
    store.setItem(aliasKey, instanceId);
    return true;
  } catch (error) {
    return false;
  }
}

function normalizeConfig(config) {
  if (!config || typeof config !== "object" || Array.isArray(config)) {
    throw new Error("Power Outages card configuration must be an object");
  }
  const rawLanguage = typeof config.language === "string" ? config.language.trim().toLowerCase() : "auto";
  const language = ["auto", "pl", "en"].includes(rawLanguage) ? rawLanguage : "auto";
  const layout = normalizeLayoutConfig(config.layout, config.show_history !== false);
  const normalized = {
    type: `custom:${CARD_TYPE}`,
    title: typeof config.title === "string" ? config.title.trim() : "",
    language,
    show_history: !layout.hidden.includes("history"),
    layout,
    history_limit: clampInt(config.history_limit, 1, 25, 5),
    compact: config.compact === true,
    grid_entity: typeof config.grid_entity === "string" ? config.grid_entity.trim() : "",
    entities: {},
    runtime: normalizeRuntimeConfig(config.runtime),
    notifications: normalizeNotificationConfig(config.notifications),
  };
  if (config.entities && typeof config.entities === "object" && !Array.isArray(config.entities)) {
    for (const role of Object.keys(ROLE_KEYS)) {
      const value = config.entities[role];
      if (typeof value === "string" && value.trim()) normalized.entities[role] = value.trim();
    }
  }
  const instanceId = normalizeInstanceId(config.instance_id);
  if (instanceId) normalized.instance_id = instanceId;
  return normalized;
}

function defaultRuntimeConfig() {
  return {
    capacity_source: "manual",
    capacity_unit: "kWh",
    min_soc_source: "manual",
    min_soc: RUNTIME_DEFAULT_MIN_SOC,
    max_soc_source: "manual",
    max_soc: RUNTIME_DEFAULT_MAX_SOC,
  };
}

function normalizeRuntimeConfig(raw) {
  // Missing runtime is the pre-2.1 compatibility mode: display the existing
  // integration runtime sensor directly and make no per-card backend calls.
  if (raw === undefined || raw === null) return null;
  if (typeof raw !== "object" || Array.isArray(raw)) {
    throw new Error("Power Outages card runtime configuration must be an object");
  }
  const rawMode = typeof raw.mode === "string" ? raw.mode.trim().toLowerCase() : "";
  if (raw.disabled === true || rawMode === "disabled") return { disabled: true };
  if (rawMode === "sensor") {
    const legacy = { legacy_sensor: true, mode: "sensor" };
    if (typeof raw.runtime_entity === "string" && raw.runtime_entity.trim()) {
      legacy.runtime_entity = raw.runtime_entity.trim();
    }
    return legacy;
  }

  const runtime = {};
  const capacitySourceRaw = typeof raw.capacity_source === "string" ? raw.capacity_source.trim().toLowerCase() : "";
  const hasCapacityEntity = typeof raw.capacity_entity === "string" && raw.capacity_entity.trim() !== "";
  if (capacitySourceRaw === "entity" || (!capacitySourceRaw && hasCapacityEntity)) {
    runtime.capacity_source = "entity";
    if (hasCapacityEntity) runtime.capacity_entity = raw.capacity_entity.trim();
  } else {
    runtime.capacity_source = "manual";
    const manualCapacity = numberOrNull(raw.capacity_value !== undefined ? raw.capacity_value : raw.capacity_kwh);
    if (manualCapacity !== null && manualCapacity > 0) runtime.capacity_value = manualCapacity;
    runtime.capacity_unit = raw.capacity_unit === "Wh" ? "Wh" : "kWh";
  }
  // These fields have a direct equivalent in the simplified model.
  if (typeof raw.soc_entity === "string" && raw.soc_entity.trim() && raw.soc_source !== "manual") {
    runtime.soc_entity = raw.soc_entity.trim();
  }
  if (typeof raw.load_entity === "string" && raw.load_entity.trim()) {
    runtime.load_entity = raw.load_entity.trim();
  }

  const minSourceRaw = typeof raw.min_soc_source === "string" ? raw.min_soc_source.trim().toLowerCase() : "";
  const hasMinEntity = typeof raw.min_soc_entity === "string" && raw.min_soc_entity.trim() !== "";
  if (minSourceRaw === "entity" || (!minSourceRaw && hasMinEntity)) {
    runtime.min_soc_source = "entity";
    if (hasMinEntity) runtime.min_soc_entity = raw.min_soc_entity.trim();
  } else {
    runtime.min_soc_source = "manual";
    const min = numberOrNull(raw.min_soc);
    runtime.min_soc = min === null ? RUNTIME_DEFAULT_MIN_SOC : min;
  }

  const maxSourceRaw = typeof raw.max_soc_source === "string" ? raw.max_soc_source.trim().toLowerCase() : "";
  const hasMaxEntity = typeof raw.max_soc_entity === "string" && raw.max_soc_entity.trim() !== "";
  if (maxSourceRaw === "entity" || (!maxSourceRaw && hasMaxEntity)) {
    runtime.max_soc_source = "entity";
    if (hasMaxEntity) runtime.max_soc_entity = raw.max_soc_entity.trim();
  } else {
    runtime.max_soc_source = "manual";
    const max = numberOrNull(raw.max_soc);
    runtime.max_soc = max === null ? RUNTIME_DEFAULT_MAX_SOC : max;
  }
  // Profiles, modules, efficiency, manual SOC and calculated capacity from the
  // old model deliberately have no equivalent here and are not copied.
  return runtime;
}

function normalizePriority(value, fallback = "normal") {
  return NOTIFICATION_PRIORITIES.includes(value) ? value : fallback;
}

function normalizeNotificationEntry(raw, fallback = {}) {
  const source = raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {};
  return {
    enabled: typeof source.enabled === "boolean" ? source.enabled : fallback.enabled !== false,
    title: typeof source.title === "string" ? source.title : (fallback.title || ""),
    message: typeof source.message === "string" ? source.message : (fallback.message || ""),
    icon: typeof source.icon === "string" ? source.icon.trim() : (fallback.icon || ""),
    priority: normalizePriority(source.priority, fallback.priority || "normal"),
  };
}

function normalizeNotificationConfig(raw) {
  if (raw === undefined || raw === null) return null;
  if (typeof raw !== "object" || Array.isArray(raw)) {
    throw new Error("Power Outages notifications configuration must be an object");
  }
  const thresholds = [];
  const seen = new Set();
  for (const item of Array.isArray(raw.soc_thresholds) ? raw.soc_thresholds : []) {
    if (!item || typeof item !== "object" || Array.isArray(item)) continue;
    const id = typeof item.id === "string" ? item.id.trim() : "";
    const soc = numberOrNull(item.soc);
    if (!id || seen.has(id) || soc === null || soc < 0 || soc > 100) continue;
    seen.add(id);
    thresholds.push({
      id,
      name: typeof item.name === "string" ? item.name : "",
      soc,
      title: typeof item.title === "string" ? item.title : "",
      message: typeof item.message === "string" ? item.message : "",
      icon: typeof item.icon === "string" ? item.icon.trim() : "",
      priority: normalizePriority(item.priority, "normal"),
      enabled: item.enabled !== false,
    });
  }
  thresholds.sort((a, b) => b.soc - a.soc || a.id.localeCompare(b.id));
  return {
    outage: normalizeNotificationEntry(raw.outage, {}),
    restore: normalizeNotificationEntry(raw.restore, {}),
    soc_thresholds: thresholds,
  };
}

function defaultNotificationConfig(lang) {
  const s = STRINGS[lang] || STRINGS.en;
  return {
    outage: {
      enabled: true,
      title: s.editor_notify_default_outage_title,
      message: s.editor_notify_default_outage_message,
      icon: "mdi:power-plug-off",
      priority: "critical",
    },
    restore: {
      enabled: true,
      title: s.editor_notify_default_restore_title,
      message: s.editor_notify_default_restore_message,
      icon: "mdi:power-plug",
      priority: "normal",
    },
    soc_thresholds: [],
  };
}

function newSocNotification(lang, existingThresholds = []) {
  const s = STRINGS[lang] || STRINGS.en;
  const used = new Set(existingThresholds.map((item) => Number(item.soc)));
  let level = 50;
  for (const candidate of [80, 70, 60, 50, 40, 30, 20, 10]) {
    if (!used.has(candidate)) {
      level = candidate;
      break;
    }
  }
  while (used.has(level) && level > 0) level -= 1;
  const random = (typeof globalThis !== "undefined" && globalThis.crypto && typeof globalThis.crypto.randomUUID === "function")
    ? globalThis.crypto.randomUUID()
    : `soc-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
  return {
    id: random,
    name: "",
    soc: level,
    title: s.editor_notify_default_soc_title,
    message: s.editor_notify_default_soc_message,
    icon: "mdi:battery-alert",
    priority: "high",
    enabled: true,
  };
}

function exportCardConfig(config) {
  const normalized = normalizeConfig(config);
  const result = {
    type: `custom:${CARD_TYPE}`,
    title: normalized.title,
    language: normalized.language,
    show_history: normalized.show_history,
    layout: {
      order: [...normalized.layout.order],
      hidden: [...normalized.layout.hidden],
    },
    history_limit: normalized.history_limit,
    compact: normalized.compact,
    entities: Object.assign({}, normalized.entities),
    runtime: normalized.runtime ? Object.assign({}, normalized.runtime) : null,
    notifications: normalized.notifications ? normalizeNotificationConfig(normalized.notifications) : null,
  };
  if (normalized.grid_entity) result.grid_entity = normalized.grid_entity;
  if (normalized.instance_id) result.instance_id = normalized.instance_id;
  return result;
}

function runtimeStubConfig() {
  return defaultRuntimeConfig();
}

function runtimeWatchEntities(runtime) {
  if (!runtime || runtime.disabled) return [];
  if (runtime.legacy_sensor || runtime.mode === "sensor") {
    return runtime.runtime_entity ? [runtime.runtime_entity] : [];
  }
  const entities = [];
  if (runtime.load_entity) entities.push(runtime.load_entity);
  if (runtime.soc_entity) entities.push(runtime.soc_entity);
  if (runtime.capacity_source === "entity" && runtime.capacity_entity) entities.push(runtime.capacity_entity);
  if (runtime.min_soc_source === "entity" && runtime.min_soc_entity) entities.push(runtime.min_soc_entity);
  if (runtime.max_soc_source === "entity" && runtime.max_soc_entity) entities.push(runtime.max_soc_entity);
  return [...new Set(entities.filter((entityId) => typeof entityId === "string" && entityId))];
}

function runtimeModeFor(runtime) {
  if (!runtime || runtime.disabled === true) return "disabled";
  if (runtime.legacy_sensor === true || runtime.mode === "sensor") return "sensor";
  return "calculated";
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
  if (runtime.legacy_sensor || runtime.mode === "sensor") {
    const payload = { type: RUNTIME_WS_TYPE, mode: "sensor" };
    if (runtime.runtime_entity) payload.runtime_entity = runtime.runtime_entity;
    return payload;
  }
  const payload = { type: RUNTIME_WS_TYPE, schema_version: RUNTIME_SCHEMA_VERSION, mode: "calculated" };
  for (const key of RUNTIME_STRING_FIELDS) {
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
    capacityKwh: null,
    availableEnergyKwh: null,
    socPercent: null,
    minSocPercent: null,
    maxSocPercent: null,
    effectiveSocPercent: null,
    availableSocPercent: null,
    loadPowerW: null,
    loadPowerKw: null,
    capacitySource: null,
    capacityDetails: null,
    sources: {},
  };
}

function runtimeLoadingData(mode) {
  return {
    visible: true,
    disabled: false,
    available: false,
    status: "loading",
    source: mode === "sensor" ? "runtime_entity" : "estimate",
    mode,
    seconds: null,
    estimate: mode !== "sensor",
    validUntil: null,
    capacityKwh: null,
    availableEnergyKwh: null,
    socPercent: null,
    minSocPercent: null,
    maxSocPercent: null,
    effectiveSocPercent: null,
    availableSocPercent: null,
    loadPowerW: null,
    loadPowerKw: null,
    capacitySource: null,
    capacityDetails: null,
    sources: {},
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
    sources: result.sources && typeof result.sources === "object" ? result.sources : {},
    capacityKwh: numberOrNull(result.capacity_kwh),
    availableEnergyKwh: numberOrNull(result.available_energy_kwh),
    socPercent: numberOrNull(result.soc_percent),
    minSocPercent: numberOrNull(result.min_soc_percent),
    maxSocPercent: numberOrNull(result.max_soc_percent),
    effectiveSocPercent: numberOrNull(result.effective_soc_percent),
    availableSocPercent: numberOrNull(result.available_soc_percent),
    loadPowerW: numberOrNull(result.load_power_w),
    loadPowerKw: numberOrNull(result.load_power_kw),
  };
}

function formatLocalizedNumber(value, lang, decimals, trim = false) {
  const number = numberOrNull(value);
  if (number === null) return "—";
  try {
    const options = { minimumFractionDigits: trim ? 0 : decimals, maximumFractionDigits: decimals };
    return new Intl.NumberFormat(lang === "pl" ? "pl-PL" : "en-US", options).format(number);
  } catch (error) {
    let text = number.toFixed(decimals);
    if (trim) text = text.replace(/\.?0+$/, "");
    return lang === "pl" ? text.replace(".", ",") : text;
  }
}

function formatKwh(value, lang) {
  const formatted = formatLocalizedNumber(value, lang, 2, true);
  return formatted === "—" ? formatted : `${formatted} kWh`;
}

function formatRuntimeLoad(loadW, loadKw, lang) {
  const watts = numberOrNull(loadW);
  if (watts === null) return "—";
  const kw = numberOrNull(loadKw);
  if (Math.abs(watts) >= 1000 && kw !== null) {
    return `${formatLocalizedNumber(kw, lang, 2, true)} kW`;
  }
  return `${formatLocalizedNumber(watts, lang, Math.abs(watts) >= 100 ? 0 : 1, true)} W`;
}

function runtimeSourceLabel(lang, source, labelKey) {
  const s = STRINGS[lang] || STRINGS.en;
  const key = labelKey || source;
  if (key === "entity") return s.editor_source_entity;
  if (key === "manual" || key === "legacy_default" || key === "default") return s.editor_source_manual;
  return s.editor_value_unavailable;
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
  const capacityKwh = numberOrNull(attrs.capacity_kwh);
  const rawAvailableWh = numberOrNull(attrs.available_energy_wh);
  const availableEnergyKwh = numberOrNull(attrs.available_energy_kwh) !== null
    ? numberOrNull(attrs.available_energy_kwh)
    : rawAvailableWh !== null ? rawAvailableWh / 1000 : null;
  const loadPowerW = numberOrNull(attrs.load_power_w);
  const loadPowerKw = numberOrNull(attrs.load_power_kw) !== null
    ? numberOrNull(attrs.load_power_kw)
    : loadPowerW !== null ? loadPowerW / 1000 : null;
  return {
    present: true,
    visible: true,
    disabled: false,
    available: usable,
    status: usable ? "ok" : (status || "unavailable"),
    source: usable ? source : (source || "none"),
    mode,
    seconds,
    capacityKwh,
    availableEnergyKwh,
    socPercent: numberOrNull(attrs.soc_percent),
    minSocPercent: numberOrNull(attrs.min_soc_percent),
    maxSocPercent: numberOrNull(attrs.max_soc_percent),
    loadPowerW,
    loadPowerKw,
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

const AVAILABILITY_RING_RADII = { today: 22, month: 36, year: 50 };
const AVAILABILITY_RING_STROKE_WIDTH = 8;

function clampPercent(value) {
  const number = numberOrNull(value);
  if (number === null) return null;
  return Math.min(100, Math.max(0, number));
}

function splitPercentText(text) {
  const raw = typeof text === "string" ? text.trim() : "";
  if (!raw || raw === "—") return { number: "—", unit: "" };
  const match = raw.match(/^(.+?)\s*(%)$/);
  if (match) return { number: match[1].trim(), unit: match[2] };
  return { number: raw, unit: "%" };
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

const ROLLING_AVERAGE_WINDOW = 5;
const AVERAGE_CHART_MIN_POINTS = 2;

/* Presentation-only rolling average over completed archive events (newest-first from backend).
 * Values are deliberately independent from the integration's lifetime average sensor. */
function computeRollingAverageSeries(events, windowSize = ROLLING_AVERAGE_WINDOW) {
  const size = clampInt(windowSize, 1, 100, ROLLING_AVERAGE_WINDOW);
  if (!Array.isArray(events)) return [];
  const completed = [];
  events.forEach((event, index) => {
    if (!event || typeof event !== "object") return;
    if (event.status === "ongoing" || !event.end) return;
    const startDate = toDate(event.start);
    const endDate = toDate(event.end);
    if (!startDate || !endDate || endDate.getTime() < startDate.getTime()) return;
    const duration = durationSeconds(event.duration_seconds);
    if (duration === null) return;
    completed.push({
      index,
      eventId: event.id ? String(event.id) : "",
      startMs: startDate.getTime(),
      endMs: endDate.getTime(),
      duration,
    });
  });
  completed.sort((a, b) => a.startMs - b.startMs || a.endMs - b.endMs || a.index - b.index);
  return completed.map((event, position) => {
    const sample = completed.slice(Math.max(0, position - size + 1), position + 1);
    return {
      index: position,
      eventId: event.eventId,
      averageSeconds: Math.round(sample.reduce((sum, entry) => sum + entry.duration, 0) / sample.length),
      sampleCount: sample.length,
      startMs: event.startMs,
      endMs: event.endMs,
      durationSeconds: event.duration,
    };
  });
}

/* Same geometry as the Halcyon temperature SensorCard chart:
 * x spans 0..100, y spans 3..36 inside viewBox 0 0 100 40 with a calm midline for equal values. */
function rollingAverageChartGeometry(values) {
  if (!Array.isArray(values) || values.length < AVERAGE_CHART_MIN_POINTS) return { path: "", area: "" };
  const nums = values.map((value) => Number(value));
  if (!nums.every((value) => Number.isFinite(value))) return { path: "", area: "" };
  const lo = Math.min(...nums);
  const hi = Math.max(...nums);
  const span = hi - lo;
  const points = nums.map((value, index) => [
    (index / (nums.length - 1)) * 100,
    span ? 36 - ((value - lo) / span) * 30 - 3 : 20,
  ]);
  const path = points.map(([x, y], index) => `${index ? "L" : "M"}${x.toFixed(2)} ${y.toFixed(2)}`).join(" ");
  return { path, area: `${path} L100 40 L0 40 Z` };
}

function rollingAverageDialogChartGeometry(values) {
  const empty = { path: "", area: "", dots: "", minSeconds: null, midSeconds: null, maxSeconds: null, flat: false, count: 0 };
  if (!Array.isArray(values) || values.length === 0) return empty;
  const nums = values.map((value) => Number(value));
  if (!nums.every((value) => Number.isFinite(value))) return empty;
  const lo = Math.min(...nums);
  const hi = Math.max(...nums);
  const span = hi - lo;
  const flat = span < 0.000000001;
  const coords = nums.map((value, index) => ({
    x: nums.length === 1 ? 50 : (index / (nums.length - 1)) * 100,
    y: flat ? 20 : 34 - ((value - lo) / span) * 28,
  }));
  const dots = coords.map(({ x, y }) => `M${x.toFixed(2)} ${y.toFixed(2)} h0.01`).join(" ");
  const base = { minSeconds: lo, midSeconds: lo + span / 2, maxSeconds: hi, flat, count: nums.length };
  if (nums.length === 1) return Object.assign({}, empty, base, { dots });
  const path = coords.map(({ x, y }, index) => `${index ? "L" : "M"}${x.toFixed(2)} ${y.toFixed(2)}`).join(" ");
  return Object.assign({}, base, { path, area: `${path} L100 40 L0 40 Z`, dots });
}

function buildAverageDialogModel(chart, lang, timeZone) {
  const s = STRINGS[lang] || STRINGS.en;
  const rawWindow = chart ? Number(chart.window) : NaN;
  const windowSize = Number.isFinite(rawWindow) && rawWindow > 0 ? Math.round(rawWindow) : ROLLING_AVERAGE_WINDOW;
  const rawPoints = chart && Array.isArray(chart.points) ? chart.points : [];
  const points = rawPoints.map((point, index) => {
    if (!point || typeof point !== "object") return null;
    const averageSeconds = durationSeconds(point.averageSeconds);
    if (averageSeconds === null) return null;
    const endDate = toDate(point.endMs);
    const dateText = endDate ? formatDate(point.endMs, lang, timeZone) : "";
    const timeText = endDate ? formatClock(point.endMs, lang, timeZone) : "";
    const label = [dateText, timeText].filter(Boolean).join(", ");
    const sampleCount = numberOrNull(point.sampleCount);
    return {
      index: index + 1,
      eventId: point.eventId ? String(point.eventId) : "",
      averageSeconds,
      valueText: formatHms(averageSeconds),
      sampleCount: sampleCount === null ? null : Math.max(0, Math.round(sampleCount)),
      endMs: point.endMs,
      dateText,
      timeText,
      label,
      stamp: [dateText, timeText].filter(Boolean).join(" "),
    };
  }).filter(Boolean);
  const geometry = rollingAverageDialogChartGeometry(points.map((point) => point.averageSeconds));
  const count = points.length;
  const latestPoint = count ? points[count - 1] : null;
  const latestText = latestPoint ? latestPoint.valueText : "—";
  const limited = count < AVERAGE_CHART_MIN_POINTS;
  let message = "";
  if (count === 0) message = s.stat_average_dialog_no_data;
  else if (limited) message = t(lang, "stat_average_dialog_limited", { count, min: AVERAGE_CHART_MIN_POINTS });
  let xLabels = [];
  if (count === 1) xLabels = [points[0].stamp];
  else if (count === 2) xLabels = [points[0].stamp, points[1].stamp];
  else if (count > 2) xLabels = [points[0].stamp, points[Math.floor((count - 1) / 2)].stamp, points[count - 1].stamp];
  const yLabels = count === 0
    ? []
    : geometry.flat
      ? [formatHms(geometry.maxSeconds)]
      : [formatHms(geometry.maxSeconds), formatHms(geometry.midSeconds), formatHms(geometry.minSeconds)];
  const firstLabel = count ? points[0].label : "";
  const lastLabel = latestPoint ? latestPoint.label : "";
  const ariaLabel = count
    ? t(lang, "stat_average_dialog_chart_aria", {
      count,
      first: firstLabel || "—",
      last: lastLabel || "—",
      latest: latestText,
    })
    : "";
  return {
    window: windowSize,
    count,
    points: points.map((point) => Object.assign({}, point, {
      sampleText: point.sampleCount === null
        ? ""
        : t(lang, "stat_average_dialog_sample", { count: point.sampleCount, window: windowSize }),
    })),
    latestText,
    limited,
    message,
    minPoints: AVERAGE_CHART_MIN_POINTS,
    geometry,
    xLabels,
    yLabels,
    ariaLabel,
  };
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

function formatOutageCountLabel(count, lang) {
  const formatted = formatOutageCount(count, lang);
  if (formatted.number === "—") return formatted.number;
  return `${formatted.number} ${formatted.unit}`.trim();
}

function buildViewModel(model, config, lang, timeZone, now, runtimeOverride) {
  const s = STRINGS[lang] || STRINGS.en;
  const title = config.title || s.card_title;
  const layout = normalizeLayoutConfig(config.layout, config.show_history !== false);
  const base = {
    found: Boolean(model.found),
    language: lang,
    title,
    compact: Boolean(config.compact),
    layout,
    outageActive: Boolean(model.found && model.ongoingKnown && model.ongoing),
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
      averageDialog: null,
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
    runtimeData = config.runtime.disabled === true
      ? runtimeDisabledData()
      : runtimeLoadingData(config.runtime.legacy_sensor ? "sensor" : "calculated");
  } else {
    runtimeData = model.runtime || { visible: true, available: false, status: "missing", source: "none", mode: "", seconds: null };
  }
  const runtimeEstimate = runtimeData.estimate === true || runtimeData.source === "estimate";
  const runtimeSources = runtimeData.sources && typeof runtimeData.sources === "object" ? runtimeData.sources : {};
  const runtimeDetails = {
    capacitySource: runtimeData.capacitySource || null,
    capacityDetails: runtimeData.capacityDetails || null,
    gridSource: config && config.grid_entity ? config.grid_entity : "",
    sources: runtimeSources,
    capacityKwh: numberOrNull(runtimeData.capacityKwh),
    availableEnergyKwh: numberOrNull(runtimeData.availableEnergyKwh),
    socPercent: numberOrNull(runtimeData.socPercent),
    minSocPercent: numberOrNull(runtimeData.minSocPercent),
    maxSocPercent: numberOrNull(runtimeData.maxSocPercent),
    effectiveSocPercent: numberOrNull(runtimeData.effectiveSocPercent),
    availableSocPercent: numberOrNull(runtimeData.availableSocPercent),
    loadPowerW: numberOrNull(runtimeData.loadPowerW),
    loadPowerKw: numberOrNull(runtimeData.loadPowerKw),
  };
  const runtimeTooltipParts = [];
  if (runtimeDetails.capacitySource) {
    runtimeTooltipParts.push(`${s.runtime_capacity}: ${runtimeSourceLabel(lang, runtimeDetails.capacitySource, runtimeSources.capacity && runtimeSources.capacity.label_key)}`);
  }
  if (runtimeDetails.loadPowerW !== null) {
    runtimeTooltipParts.push(`${s.runtime_load}: ${formatRuntimeLoad(runtimeDetails.loadPowerW, runtimeDetails.loadPowerKw, lang)}`);
  }
  const metricOrNull = (value, formatter) => (value === null || value === undefined ? null : formatter(value));
  const runtimeMetrics = [
    { key: "capacity", label: s.runtime_capacity, value: metricOrNull(runtimeDetails.capacityKwh, (value) => formatKwh(value, lang)) },
    { key: "soc", label: s.runtime_soc, value: metricOrNull(runtimeDetails.socPercent, (value) => `${formatLocalizedNumber(value, lang, 1, true)}%`) },
    {
      key: "load",
      label: s.runtime_load,
      value: runtimeDetails.loadPowerW !== null
        ? formatRuntimeLoad(runtimeDetails.loadPowerW, runtimeDetails.loadPowerKw, lang)
        : null,
    },
    { key: "available_energy", label: s.runtime_available_energy, value: metricOrNull(runtimeDetails.availableEnergyKwh, (value) => formatKwh(value, lang)) },
    {
      key: "range",
      label: s.runtime_range,
      value: runtimeDetails.minSocPercent !== null && runtimeDetails.maxSocPercent !== null
        ? `${formatLocalizedNumber(runtimeDetails.minSocPercent, lang, 1, true)}–${formatLocalizedNumber(runtimeDetails.maxSocPercent, lang, 1, true)}%`
        : null,
    },
  ].filter((metric) => metric.value !== null);
  runtimeDetails.metrics = runtimeData.visible === false ? [] : runtimeMetrics;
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
      tag: "",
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
      message: status === "no_load" ? s.runtime_no_load : s.runtime_no_data,
      seconds: null,
      tooltip: runtimeTooltipParts.join(" · "),
    }, runtimeDetails);
  }

  const calendar = calendarFor(now, timeZone);
  const periods = ["today", "month", "year"].map((key) => {
    const data = model.periods[key] || {};
    const label = periodLabel(key, lang, calendar);
    const rawCount = data.count !== null && data.count !== undefined ? Number(data.count) : null;
    const countValue = rawCount !== null && Number.isFinite(rawCount) && rawCount >= 0
      ? Math.floor(rawCount)
      : null;
    const countLabel = countValue !== null ? formatOutageCountLabel(countValue, lang) : "—";
    const captionText = t(lang, "period_outages", { period: label, count: countLabel });
    if (!data.available) {
      return {
        key,
        label,
        available: false,
        pct: null,
        ringPct: null,
        pctText: "—",
        pctNumber: "—",
        pctUnit: "",
        tone: "neutral",
        count: countValue,
        countLabel,
        captionText,
        summary: countValue !== null ? countLabel : s.availability_unavailable,
      };
    }
    const pct = Number(data.pct);
    const pctText = data.pctText || formatPercent(pct, lang);
    const pctParts = splitPercentText(pctText);
    const tone = pct >= 99 ? "ok" : pct >= 95 ? "warn" : "bad";
    const count = countValue !== null ? countValue : 0;
    const periodCountLabel = formatOutageCountLabel(count, lang);
    const durationSeconds = numberOrNull(data.outageSeconds);
    const summary = count > 0 && durationSeconds !== null && durationSeconds >= 0
      ? `${periodCountLabel} (${formatHms(durationSeconds)})`
      : periodCountLabel;
    return {
      key,
      label,
      available: true,
      pct,
      ringPct: clampPercent(pct),
      pctText,
      pctNumber: pctParts.number,
      pctUnit: pctParts.unit,
      tone,
      outageSeconds: durationSeconds,
      count,
      countLabel: periodCountLabel,
      captionText: t(lang, "period_outages", { period: label, count: periodCountLabel }),
      summary,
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
  const lastOngoing = Boolean(lastDate) && model.lastStatus === "ongoing";
  const lastEndTime = !lastOngoing && model.lastEnd ? formatClock(model.lastEnd, lang, timeZone) : "";
  let lastSub = s.data_unavailable;
  if (model.lastStart) {
    const lastSeconds = model.lastSeconds !== null
      ? model.lastSeconds
      : (model.lastStatus === "ongoing" ? model.currentSeconds : null);
    lastSub = lastSeconds !== null && lastSeconds >= 0 ? formatHms(lastSeconds) : "";
  } else if (model.totalCount === 0) {
    lastSub = formatOutageCountLabel(0, lang);
  }
  const zeroCountLabel = formatOutageCountLabel(0, lang);
  const totalCount = formatOutageCount(model.totalCount, lang);
  let totalSub = "";
  if (model.totalCount === null) {
    totalSub = s.data_unavailable;
  } else if (model.totalCount === 0) {
    totalSub = "";
  } else if (model.totalSeconds !== null) {
    totalSub = `(${formatHms(model.totalSeconds)})`;
  }
  const averageSeries = computeRollingAverageSeries(model.events, ROLLING_AVERAGE_WINDOW);
  const averageValues = averageSeries.map((point) => point.averageSeconds);
  const averageLatest = averageSeries.length ? averageSeries[averageSeries.length - 1] : null;
  const averageGeometry = rollingAverageChartGeometry(averageValues);
  const averageReady = averageSeries.length >= AVERAGE_CHART_MIN_POINTS && Boolean(averageGeometry.path);
  const averageLatestSeconds = averageReady && averageLatest ? averageLatest.averageSeconds : null;
  const averageLatestText = averageLatestSeconds !== null ? formatHms(averageLatestSeconds) : "—";
  const averageMessage = model.historyAvailable ? s.stat_average_insufficient : s.data_unavailable;
  const averageChart = {
    window: ROLLING_AVERAGE_WINDOW,
    minPoints: AVERAGE_CHART_MIN_POINTS,
    values: averageValues,
    points: averageSeries,
    count: averageValues.length,
    sampleCount: averageLatest ? averageLatest.sampleCount : 0,
    latestSeconds: averageLatestSeconds,
    latestText: averageLatestText,
    sufficient: averageReady,
    message: averageReady ? "" : averageMessage,
    ariaLabel: averageReady
      ? t(lang, "stat_average_chart_aria", { count: averageValues.length, latest: averageLatestText })
      : "",
    path: averageReady ? averageGeometry.path : "",
    area: averageReady ? averageGeometry.area : "",
  };
  const averageDialog = buildAverageDialogModel(averageChart, lang, timeZone);
  const averageAccessibleValue = averageSeries.length
    ? formatHms(averageSeries[averageSeries.length - 1].averageSeconds)
    : "—";
  const stats = [
    {
      key: "last",
      icon: "mdi:calendar-clock",
      label: s.stat_last,
      date: lastDate,
      time: lastTime,
      startTime: lastTime,
      endTime: lastEndTime,
      separator: "·",
      ongoing: lastOngoing,
      state: !lastDate ? "empty" : (lastOngoing ? "ongoing" : "ok"),
      empty: !lastDate,
      sub: lastSub,
    },
    {
      key: "average",
      icon: "mdi:timer-outline",
      label: s.stat_average,
      averageSeconds: model.avgSeconds,
      averageText: model.avgSeconds !== null ? formatHms(model.avgSeconds) : "—",
      parts: model.avgSeconds !== null ? clockParts(model.avgSeconds, lang) : null,
      text: model.avgSeconds !== null ? formatHms(model.avgSeconds) : "—",
      empty: !averageReady,
      state: averageReady ? "ok" : "empty",
      sub: averageReady ? "" : averageMessage,
      openAria: t(lang, "stat_average_open_aria", { value: averageAccessibleValue }),
      chart: averageChart,
    },
    {
      key: "total",
      icon: "mdi:counter",
      label: s.stat_total,
      count: totalCount,
      totalText: model.totalSeconds !== null ? formatHms(model.totalSeconds) : "—",
      empty: model.totalCount === null,
      sub: totalSub,
    },
  ];

  const history = {
    visible: !layout.hidden.includes("history"),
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
    averageDialog,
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

function resolveLayoutElements(vm, config) {
  const layout = normalizeLayoutConfig(vm.layout || (config && config.layout), config ? config.show_history !== false : true);
  const hidden = new Set(layout.hidden);
  const visibleOrder = layout.order.filter((id) => !hidden.has(id));
  const visibleHalves = visibleOrder.filter((id) => LAYOUT_HALF_IDS.has(id)).length;
  const elementClass = (id) => `po-element ${LAYOUT_HALF_IDS.has(id) ? "po-element--half" : "po-element--full"}${LAYOUT_HALF_IDS.has(id) && visibleHalves === 1 ? " po-element--solo" : ""}`;
  return { layout, hidden, visibleOrder, elementClass };
}

function renderRuntimeTileMarkup(vm, config, runtimeDetailsExpanded = true) {
  if (!vm.runtime || !vm.runtime.visible) return "";
  const { hidden, elementClass } = resolveLayoutElements(vm, config);
  if (hidden.has("battery_runtime")) return "";
  const s = STRINGS[vm.language] || STRINGS.en;
  const runtimeAvailable = vm.runtime.visible && vm.runtime.available;
  const runtimeHighlighted = vm.runtime.visible && Boolean(vm.outageActive);
  const runtimeHead = `<span class="po-tile-head">${iconSvg("timer", "po-tile-icon")}<span class="po-tile-name">${escapeHtml(s.runtime_label)}</span></span>`;
  const runtimeMain = runtimeAvailable
    ? renderClock(vm.runtime.parts, "po-runtime-clock", vm.runtime.text)
    : `<span class="po-runtime-empty">—</span><span class="po-runtime-message">${escapeHtml(vm.runtime.message)}</span>`;
  const hasRuntimeMetrics = Array.isArray(vm.runtime.metrics) && vm.runtime.metrics.length > 0;
  const runtimeExpanded = runtimeDetailsExpanded !== false;
  const runtimeDetails = hasRuntimeMetrics
    ? `<dl class="po-runtime-details" id="po-runtime-details" aria-label="${escapeHtml(s.runtime_details_aria)}"${runtimeExpanded ? "" : " hidden"}>`
      + vm.runtime.metrics.map((metric) => `<div class="po-runtime-detail" data-runtime-metric="${escapeHtml(metric.key)}">`
        + `<dt>${escapeHtml(metric.label)}</dt><dd>${escapeHtml(metric.value)}</dd></div>`).join("")
      + "</dl>"
    : "";
  const runtimeToggleLabel = runtimeExpanded ? s.runtime_details_hide : s.runtime_details_show;
  const runtimeSeparator = hasRuntimeMetrics
    ? '<div class="po-runtime-separator">'
      + '<span class="po-runtime-separator-line" aria-hidden="true"></span>'
      + `<button type="button" class="po-runtime-toggle" data-action="toggle-runtime-details" aria-expanded="${runtimeExpanded ? "true" : "false"}" aria-controls="po-runtime-details" aria-label="${escapeHtml(runtimeToggleLabel)}">`
      + `<span class="po-runtime-toggle-disc"><span class="po-runtime-toggle-icon">${mdiIcon("mdi:chevron-down")}</span></span>`
      + "</button>"
      + '<span class="po-runtime-separator-line" aria-hidden="true"></span>'
      + "</div>"
    : "";
  const runtimeBody = `<div class="po-runtime-main">${runtimeMain}</div>` + runtimeSeparator + runtimeDetails;
  const runtimeNumAttrs = [
    ["data-capacity-kwh", vm.runtime.capacityKwh],
    ["data-available-energy-kwh", vm.runtime.availableEnergyKwh],
    ["data-soc-percent", vm.runtime.socPercent],
    ["data-min-soc-percent", vm.runtime.minSocPercent],
    ["data-max-soc-percent", vm.runtime.maxSocPercent],
    ["data-load-w", vm.runtime.loadPowerW],
  ].map(([name, value]) => numberOrNull(value) === null ? "" : ` ${name}="${escapeHtml(String(numberOrNull(value)))}"`).join("");
  return `<article class="po-tile po-runtime-tile ${elementClass("battery_runtime")}${runtimeHighlighted ? " po-tile--active" : ""}" data-role="battery-runtime" data-state="${escapeHtml(vm.runtime.state)}" data-active="${runtimeHighlighted ? "true" : "false"}" data-available="${runtimeAvailable ? "true" : "false"}" data-source="${escapeHtml(vm.runtime.source)}" data-mode="${escapeHtml(vm.runtime.mode || "")}" data-estimate="${vm.runtime.estimate ? "true" : "false"}" data-capacity-source="${escapeHtml(vm.runtime.capacitySource || "")}" data-soc-source="${escapeHtml((vm.runtime.sources.soc && vm.runtime.sources.soc.source) || "")}" data-grid-source="${escapeHtml(vm.runtime.gridSource || "")}"${runtimeNumAttrs}${vm.runtime.tooltip ? ` title="${escapeHtml(vm.runtime.tooltip)}"` : ""} aria-label="${escapeHtml(s.runtime_aria)}: ${escapeHtml(runtimeAvailable ? vm.runtime.text : vm.runtime.message)}">`
    + runtimeHead + runtimeBody + "</article>";
}

function renderAvailabilityMarkup(vm, elementClass) {
  const s = STRINGS[vm.language] || STRINGS.en;
  const periods = vm.availability.periods;
  const rings = periods.map((period) => {
    const radius = AVAILABILITY_RING_RADII[period.key] || AVAILABILITY_RING_RADII.year;
    const ringPct = period.available ? clampPercent(period.pct) : null;
    const arc = ringPct !== null && ringPct > 0
      ? `<circle class="po-ring-arc${ringPct >= 100 ? " po-ring-arc--full" : ""}" cx="60" cy="60" r="${radius}" pathLength="100" stroke-dasharray="100" stroke-dashoffset="${(100 - ringPct).toFixed(3)}" transform="rotate(-90 60 60)"/>`
      : "";
    const attrs = `class="po-ring po-ring--${escapeHtml(period.key)}" data-period="${escapeHtml(period.key)}" data-state="${period.available ? "ok" : "unavailable"}"${ringPct === null ? "" : ` data-percent="${escapeHtml(String(ringPct))}"`}`;
    return `<g ${attrs}><circle class="po-ring-track" cx="60" cy="60" r="${radius}"/>${arc}</g>`;
  }).join("");
  const legend = periods.map((period) => {
    const parts = period.pctNumber !== undefined
      ? { number: period.pctNumber, unit: period.pctUnit || "" }
      : splitPercentText(period.pctText);
    const countAttr = period.count !== null && period.count !== undefined ? String(period.count) : "";
    return `<div class="po-availability-item po-availability-item--${escapeHtml(period.key)}" role="listitem" tabindex="0" data-period="${escapeHtml(period.key)}" data-tone="${period.tone}" data-state="${period.available ? "ok" : "unavailable"}" data-count="${escapeHtml(countAttr)}">`
      + `<span class="po-availability-value"><span class="po-availability-number">${escapeHtml(parts.number)}</span>`
      + (parts.unit ? `<span class="po-availability-unit">${escapeHtml(parts.unit)}</span>` : "")
      + "</span>"
      + `<span class="po-availability-caption">${escapeHtml(period.captionText || "")}</span>`
      + "</div>";
  }).join("");
  return `<section class="po-section po-availability-section ${elementClass("availability")}" data-role="availability" aria-labelledby="po-availability-title">`
    + '<div class="po-availability">'
    + '<div class="po-tile-head po-availability-head">'
    + `<span class="po-icon-well">${mdiIcon("mdi:chart-donut", "po-tile-icon")}</span>`
    + `<h3 class="po-tile-name" id="po-availability-title">${escapeHtml(s.availability_heading)}</h3>`
    + "</div>"
    + '<div class="po-availability-body">'
    + '<div class="po-availability-inner">'
    + `<div class="po-availability-chart" aria-hidden="true"><svg class="po-availability-rings" viewBox="0 0 120 120" aria-hidden="true" focusable="false">${rings}</svg></div>`
    + '<span class="po-availability-divider" aria-hidden="true"></span>'
    + `<div class="po-availability-legend" role="list">${legend}</div>`
    + "</div>"
    + "</div>"
    + "</div>"
    + (vm.availability.notes.length
      ? `<ul class="po-notes" role="status">${vm.availability.notes.map((note) => `<li>${iconSvg("alert", "po-note-icon")}<span>${escapeHtml(note)}</span></li>`).join("")}</ul>`
      : "")
    + "</section>";
}
function renderAverageDialogMarkup(vm) {
  const lang = vm && vm.language ? vm.language : "en";
  const s = STRINGS[lang] || STRINGS.en;
  const dialog = vm && vm.averageDialog;
  if (!dialog) return "";
  const points = Array.isArray(dialog.points) ? dialog.points : [];
  const count = dialog.count || 0;
  const chart = dialog.geometry || {};
  let chartMarkup;
  if (count > 0) {
    const yMarkup = (dialog.yLabels || [])
      .map((label) => `<span class="po-dialog-chart-y-label${(dialog.yLabels || []).length === 1 ? " po-dialog-chart-y-label--single" : ""}">${escapeHtml(label)}</span>`)
      .join("");
    const xClass = dialog.xLabels.length === 1 ? "single" : dialog.xLabels.length === 2 ? "double" : "triple";
    const xMarkup = (dialog.xLabels || [])
      .map((label) => `<span class="po-dialog-chart-x-label">${escapeHtml(label || "—")}</span>`)
      .join("");
    chartMarkup = `<div class="po-dialog-chart" role="img" aria-label="${escapeHtml(dialog.ariaLabel)}">`
      + `<span class="po-dialog-chart-y" aria-hidden="true">${yMarkup}</span>`
      + '<div class="po-dialog-chart-plot">'
      + '<svg class="po-dialog-chart-svg" viewBox="0 0 100 40" preserveAspectRatio="none" aria-hidden="true" focusable="false">'
      + '<path class="po-dialog-chart-grid" d="M0 6 H100 M0 20 H100 M0 34 H100" vector-effect="non-scaling-stroke"/>'
      + (chart.area ? `<path class="po-dialog-chart-area" d="${chart.area}"/>` : "")
      + (chart.path ? `<path class="po-dialog-chart-line" d="${chart.path}" vector-effect="non-scaling-stroke"/>` : "")
      + (chart.dots ? `<path class="po-dialog-chart-dot" d="${chart.dots}" vector-effect="non-scaling-stroke"/>` : "")
      + "</svg></div>"
      + `<div class="po-dialog-chart-x po-dialog-chart-x--${xClass}" aria-hidden="true">${xMarkup}</div>`
      + "</div>";
  } else {
    chartMarkup = `<div class="po-dialog-chart-empty"><span class="po-stat-empty">—</span><p class="po-dialog-note">${escapeHtml(dialog.message)}</p></div>`;
  }
  const note = count > 0 && dialog.limited
    ? `<p class="po-dialog-note">${escapeHtml(dialog.message)}</p>`
    : "";
  const pointsMarkup = count > 0
    ? `<ol class="po-dialog-points" aria-label="${escapeHtml(s.stat_average_dialog_points_aria)}">`
      + points.map((point) => `<li class="po-dialog-point" data-point-index="${point.index}" data-average-seconds="${point.averageSeconds}"${point.sampleCount !== null ? ` data-sample-count="${point.sampleCount}"` : ""}>`
        + `<span class="po-dialog-point-index">#${point.index}</span>`
        + `<span class="po-dialog-point-when">${escapeHtml(point.label || "—")}</span>`
        + `<span class="po-dialog-point-value">${escapeHtml(point.valueText)}</span>`
        + (point.sampleText ? `<span class="po-dialog-point-sample">${escapeHtml(point.sampleText)}</span>` : "")
        + "</li>").join("")
      + "</ol>"
    : "";
  const windowText = t(lang, "stat_average_dialog_window", { window: dialog.window });
  return '<div class="po-dialog-surface">'
    + '<header class="po-dialog-head">'
    + `<span class="po-icon-well po-dialog-icon">${mdiIcon("mdi:timer-outline", "po-tile-icon")}</span>`
    + '<div class="po-dialog-heading">'
    + `<h2 class="po-dialog-title" id="po-average-dialog-title">${escapeHtml(s.stat_average)}</h2>`
    + `<p class="po-dialog-description" id="po-average-dialog-description">${escapeHtml(t(lang, "stat_average_dialog_description", { window: dialog.window }))}</p>`
    + "</div>"
    + `<button type="button" class="po-dialog-close" data-action="close-average" aria-label="${escapeHtml(s.stat_average_dialog_close)}" autofocus>${mdiIcon("mdi:close", "po-dialog-close-icon")}</button>`
    + "</header>"
    + '<div class="po-dialog-body">'
    + '<div class="po-dialog-summary">'
    + `<div class="po-dialog-current"><span class="po-dialog-current-label">${escapeHtml(s.stat_average_dialog_current)}</span><strong class="po-dialog-current-value">${escapeHtml(dialog.latestText)}</strong></div>`
    + `<span class="po-dialog-count">${escapeHtml(t(lang, "stat_average_dialog_included", { count }))}</span>`
    + "</div>"
    + '<section class="po-dialog-section">'
    + `<div class="po-dialog-section-head"><h3 class="po-dialog-section-title">${escapeHtml(s.stat_average_dialog_points_title)}</h3><span class="po-dialog-window">${escapeHtml(windowText)}</span></div>`
    + chartMarkup
    + note
    + "</section>"
    + pointsMarkup
    + "</div>"
    + "</div>";
}

function renderMarkup(vm, config, historyExpanded = true, runtimeDetailsExpanded = true) {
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

  const { hidden, visibleOrder, elementClass } = resolveLayoutElements(vm, config);

  const header = `<header class="po-head"><h2 class="po-title">${escapeHtml(vm.title)}</h2></header>`;
  const topRow = `<div class="po-top-row"><span class="po-pill po-pill--${vm.pill.tone}" data-role="grid-pill" data-tone="${vm.pill.tone}" role="status">`
    + `<span class="po-pill-dot" aria-hidden="true"></span><span class="po-pill-text">${escapeHtml(vm.pill.label)}</span></span></div>`;

  const source = `<article class="po-tile po-tile--source ${elementClass("power_source")}${vm.source.active ? " po-tile--active" : ""}" data-role="power-source" data-state="${vm.source.key}" data-active="${vm.source.active ? "true" : "false"}">`
    + `<span class="po-tile-head"><span class="po-icon-well">${iconSvg(vm.source.icon, "po-tile-icon")}</span><span class="po-tile-name">${escapeHtml(s.source_label)}</span></span>`
    + `<strong class="po-tile-value">${escapeHtml(vm.source.label)}</strong>`
    + "</article>";
  const status = `<article class="po-tile po-tile--status ${elementClass("outage_status")}${vm.status.active ? " po-tile--active" : ""}" data-role="outage-status" data-state="${vm.status.key}" data-active="${vm.status.active ? "true" : "false"}">`
    + `<span class="po-tile-head"><span class="po-icon-well">${iconSvg(vm.status.icon, "po-tile-icon")}</span><span class="po-tile-name">${escapeHtml(s.status_label)}</span></span>`
    + `<strong class="po-tile-value">${escapeHtml(vm.status.label)}</strong>`
    + "</article>";

  const runtime = renderRuntimeTileMarkup(vm, config, runtimeDetailsExpanded);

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
    history = `<section class="po-section po-history ${elementClass("history")}" data-role="history" aria-labelledby="po-history-title">`
      + `<div class="po-panel" data-expanded="${expanded ? "true" : "false"}">`
      + '<h3 class="po-panel-heading"><button type="button" class="po-tile-head po-panel-head po-history-toggle" data-action="toggle-history" aria-expanded="'
      + (expanded ? "true" : "false") + '" aria-controls="po-history-body">'
      + `<span class="po-icon-well">${mdiIcon("mdi:history", "po-tile-icon")}</span>`
      + `<span class="po-tile-name" id="po-history-title">${escapeHtml(s.history_title)}</span>`
      + `<span class="po-history-chevron">${mdiIcon("mdi:chevron-down", "po-history-chevron-svg")}</span>`
      + "</button></h3>"
      + `<div class="po-terminal" id="po-history-body" role="region" aria-labelledby="po-history-title"${expanded ? "" : " hidden"}>${body}${more}</div>`
      + "</div>"
      + "</section>";
  }

  const periods = renderAvailabilityMarkup(vm, elementClass);

  const statHead = (stat) => `<span class="po-tile-head"><span class="po-icon-well">${mdiIcon(stat.icon, "po-tile-icon")}</span><span class="po-tile-name">${escapeHtml(stat.label)}</span></span>`;
  const statTiles = vm.stats.map((stat) => {
    if (stat.key === "last") {
      let value = `<span class="po-stat-empty">—</span>`;
      if (!stat.empty) {
        let times = `<span class="po-stat-time po-stat-time--start">${escapeHtml(stat.startTime)}</span>`;
        if (stat.ongoing) {
          times += '<span class="po-stat-time-sep" aria-hidden="true">·</span>'
            + `<span class="po-badge po-badge--ongoing po-stat-state"><span class="po-badge-dot" aria-hidden="true"></span>${escapeHtml(s.status_ongoing_badge)}</span>`;
        } else if (stat.endTime) {
          times += '<span class="po-stat-time-sep" aria-hidden="true">·</span>'
            + `<span class="po-stat-time po-stat-time--end">${escapeHtml(stat.endTime)}</span>`;
        }
        value = `<span class="po-stat-date">${escapeHtml(stat.date)}</span><span class="po-stat-times">${times}</span>`;
      }
      return `<article class="po-stat po-stat--last" data-stat="last" data-state="${stat.state}"${stat.ongoing ? ' data-active="true"' : ""}>`
        + statHead(stat)
        + `<span class="po-stat-reading po-stat-reading--last">${value}</span>`
        + (stat.sub ? `<span class="po-stat-sub">${escapeHtml(stat.sub)}</span>` : "")
        + "</article>";
    }
    if (stat.key === "average") {
      const chart = stat.chart;
      const triggerAttrs = `type="button" data-action="open-average" aria-haspopup="dialog" aria-controls="po-average-dialog" aria-label="${escapeHtml(stat.openAria)}"`;
      if (!chart.sufficient) {
        return `<button class="po-stat po-stat--average" ${triggerAttrs} data-stat="average" data-state="empty" data-points="${chart.count}" data-window="${chart.window}">`
          + statHead(stat)
          + `<span class="po-stat-average-empty"><span class="po-stat-empty">—</span><span class="po-stat-sub">${escapeHtml(chart.message)}</span></span>`
          + "</button>";
      }
      return `<button class="po-stat po-stat--average" ${triggerAttrs} data-stat="average" data-state="ok" data-points="${chart.count}" data-window="${chart.window}" data-sample-count="${chart.sampleCount}" data-latest="${escapeHtml(chart.latestText)}">`
        + statHead(stat)
        + `<span class="po-stat-average-chartwrap" role="img" aria-label="${escapeHtml(chart.ariaLabel)}">`
        + `<span class="po-stat-average-latest" aria-hidden="true">${escapeHtml(chart.latestText)}</span>`
        + '<svg class="po-stat-average-chart" viewBox="0 0 100 40" preserveAspectRatio="none" aria-hidden="true" focusable="false">'
        + `<path class="po-stat-average-area" d="${chart.area}"/>`
        + `<path class="po-stat-average-line" d="${chart.path}" vector-effect="non-scaling-stroke"/>`
        + "</svg></span></button>";
    }
    const reading = stat.count.number !== "—"
      ? `<span class="po-stat-number">${escapeHtml(stat.count.number)}</span><span class="po-stat-unit">${escapeHtml(stat.count.unit)}</span>`
      : `<span class="po-stat-empty">—</span>`;
    const time = stat.empty
      ? `<span class="po-stat-sub">${escapeHtml(stat.sub)}</span>`
      : (stat.sub ? `<span class="po-stat-total-time">${escapeHtml(stat.sub)}</span>` : "");
    return `<article class="po-stat po-stat--total" data-stat="total" data-state="${stat.empty ? "empty" : "ok"}">`
      + statHead(stat)
      + `<span class="po-stat-reading po-stat-reading--total">${reading}</span>`
      + time
      + "</article>";
  }).join("");
  const stats = `<section class="po-section po-stats-section ${elementClass("statistics")}" data-role="statistics" aria-label="${escapeHtml(s.stats_title)}">`
    + `<div class="po-stats">${statTiles}</div>`
    + "</section>";

  const elements = {
    power_source: source,
    outage_status: status,
    battery_runtime: runtime,
    history,
    availability: periods,
    statistics: stats,
  };
  const content = `<div class="po-content po-layout" data-layout-order="${escapeHtml(visibleOrder.join(" "))}">`
    + visibleOrder.map((id) => elements[id] || "").join("")
    + "</div>";

  return `<ha-card class="${cardClass}"><div class="po-shell" data-card-version="${CARD_VERSION}">${header}${topRow}${content}</div></ha-card>`;
}

function stateSignature(hass, config, lang) {
  const entities = discoverEntities(hass, config);
  const states = (hass && hass.states) || {};
  const runtimeManaged = Boolean(config && config.runtime);
  return `${lang}|${Object.entries(entities).map(([role, info]) => {
    if (runtimeManaged && role === "battery_runtime") return `${info.entityId}:managed`;
    const state = info.available ? states[info.entityId] : null;
    if (!state) return `${info.entityId}:missing`;
    let attrs = "";
    try { attrs = JSON.stringify(state.attributes || {}); } catch (error) { attrs = ""; }
    return `${info.entityId}:${state.state}:${state.last_updated || state.last_changed || ""}:${attrs}`;
  }).join("||")}`;
}

function canMorphDom() {
  try {
    if (typeof document === "undefined" || !document || typeof document.createElement !== "function") return false;
    const template = document.createElement("template");
    return Boolean(template && template.content && typeof template.content.querySelector === "function" && typeof template.content.cloneNode === "function");
  } catch (error) {
    return false;
  }
}

function morphDomNode(current, next) {
  if (!current || !next) return;
  if (current.nodeType !== next.nodeType) {
    current.replaceWith(next.cloneNode(true));
    return;
  }
  if (current.nodeType === 3 || current.nodeType === 8) {
    if (current.nodeValue !== next.nodeValue) current.nodeValue = next.nodeValue;
    return;
  }
  if (current.nodeType !== 1) return;
  if (current.tagName !== next.tagName || current.namespaceURI !== next.namespaceURI) {
    current.replaceWith(next.cloneNode(true));
    return;
  }
  if (current.attributes && next.attributes) {
    for (const attr of Array.from(current.attributes)) {
      if (!next.hasAttribute(attr.name)) current.removeAttribute(attr.name);
    }
    for (const attr of Array.from(next.attributes)) {
      if (current.getAttribute(attr.name) !== attr.value) current.setAttribute(attr.name, attr.value);
    }
  }
  const currentChildren = Array.from(current.childNodes || []);
  const nextChildren = Array.from(next.childNodes || []);
  const max = Math.max(currentChildren.length, nextChildren.length);
  for (let index = 0; index < max; index += 1) {
    const currentChild = currentChildren[index];
    const nextChild = nextChildren[index];
    if (currentChild && nextChild) morphDomNode(currentChild, nextChild);
    else if (nextChild) current.appendChild(nextChild.cloneNode(true));
    else if (currentChild) current.removeChild(currentChild);
  }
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
    this._historyStateId = "";
    this._runtimeDetailsExpanded = true;
    this._runtimeStateId = "";
    this._isConnected = false;
    this._runtimeResult = null;
    this._runtimeResultKey = "";
    this._runtimeInputKey = "";
    this._runtimeDebounceTimer = null;
    this._runtimeExpiryTimer = null;
    this._runtimeRequestSeq = 0;
    this._clockTimer = null;
    this._runtimeAnchor = null;
    this._legacyRuntimeSeconds = null;
    this._instanceId = "";
    this._instanceIdAdvertised = "";
    this._instanceIdConfigured = false;
    this._anonymousAliasKey = "";
    this._anonymousFingerprint = "";
    this._anonymousSlot = null;
    this._boundControls = new WeakSet();
    this._templateSupport = undefined;
    this._visibilityListenerAttached = false;
    this._onVisibilityChange = () => this._handleVisibilityChange();
    this._fullReplaceCount = 0;
    this._domPatchCount = 0;
    this._clockTickCount = 0;
    this._clockDomUpdateCount = 0;
    this._averageDialog = null;
    this._averageDialogTrigger = null;
    this._averageDialogOpen = false;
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
      layout: defaultLayoutConfig(),
      history_limit: 5,
      compact: false,
      runtime: runtimeStubConfig(hass),
    };
  }

  static getConfigElement() {
    return document.createElement(EDITOR_TYPE);
  }

  _canMorphDom() {
    if (this._templateSupport === undefined) this._templateSupport = canMorphDom();
    return this._templateSupport;
  }

  _releaseAnonymousSlot() {
    if (!this._anonymousFingerprint || this._anonymousSlot === null) return;
    const slots = anonymousInstanceSlots.get(this._anonymousFingerprint);
    if (slots && slots.get(this._anonymousSlot) === this) slots.delete(this._anonymousSlot);
    if (slots && slots.size === 0) anonymousInstanceSlots.delete(this._anonymousFingerprint);
    this._anonymousSlot = null;
  }

  _assignAnonymousSlot(fingerprint) {
    let slots = anonymousInstanceSlots.get(fingerprint);
    if (!slots) {
      slots = new Map();
      anonymousInstanceSlots.set(fingerprint, slots);
    }
    let slot = 0;
    while (slots.has(slot) && slots.get(slot) !== this) slot += 1;
    slots.set(slot, this);
    return slot;
  }

  _claimInstanceOwner(id) {
    const previous = this._instanceId;
    activeInstanceOwners.set(id, this);
    if (previous && previous !== id && activeInstanceOwners.get(previous) === this) {
      activeInstanceOwners.delete(previous);
    }
    this._instanceId = id;
  }

  _releaseInstanceOwner() {
    if (this._instanceId && activeInstanceOwners.get(this._instanceId) === this) {
      activeInstanceOwners.delete(this._instanceId);
    }
  }

  _resolveInstance(rawId, rawConfig, previousId) {
    const explicit = normalizeInstanceId(rawId);
    let id = "";
    let needsPersist = false;
    if (explicit) {
      this._releaseAnonymousSlot();
      this._anonymousAliasKey = "";
      this._anonymousFingerprint = "";
      this._instanceIdConfigured = true;
      id = explicit;
      const owner = activeInstanceOwners.get(id);
      if (owner && owner !== this) {
        id = generateInstanceId();
        needsPersist = true;
        this._instanceIdConfigured = false;
      }
    } else if (previousId && !this._instanceIdConfigured) {
      id = previousId;
      const owner = activeInstanceOwners.get(id);
      if (owner && owner !== this) id = generateInstanceId();
      needsPersist = true;
    } else if (previousId && this._instanceIdConfigured) {
      this._instanceIdConfigured = false;
      const fingerprint = configInstanceFingerprint(rawConfig);
      this._releaseAnonymousSlot();
      this._anonymousFingerprint = fingerprint;
      this._anonymousSlot = this._assignAnonymousSlot(fingerprint);
      this._anonymousAliasKey = historyAliasStorageKey(fingerprint, this._anonymousSlot);
      id = generateInstanceId();
      needsPersist = true;
    } else {
      this._instanceIdConfigured = false;
      const fingerprint = configInstanceFingerprint(rawConfig);
      if (fingerprint !== this._anonymousFingerprint || this._anonymousSlot === null) {
        this._releaseAnonymousSlot();
        this._anonymousFingerprint = fingerprint;
        this._anonymousSlot = this._assignAnonymousSlot(fingerprint);
        this._anonymousAliasKey = historyAliasStorageKey(fingerprint, this._anonymousSlot);
      }
      const storage = getBrowserStorage();
      const aliasId = readStoredAlias(this._anonymousAliasKey, storage);
      let candidate = aliasId && CARD_INSTANCE_ID_PATTERN.test(aliasId) ? aliasId : "";
      if (candidate) {
        const owner = activeInstanceOwners.get(candidate);
        if (
          (owner && owner !== this)
          || (storage && !readStoredHistoryState(candidate, storage).found && !readStoredRuntimeState(candidate, storage).found)
        ) candidate = "";
      }
      id = candidate || generateInstanceId();
      writeStoredAlias(this._anonymousAliasKey, id, storage);
      needsPersist = true;
    }
    if (!id || !CARD_INSTANCE_ID_PATTERN.test(id)) {
      id = generateInstanceId();
      needsPersist = true;
    }
    let guard = 0;
    while (activeInstanceOwners.has(id) && activeInstanceOwners.get(id) !== this && guard < 20) {
      id = generateInstanceId();
      needsPersist = true;
      guard += 1;
    }
    this._claimInstanceOwner(id);
    return { id, needsPersist };
  }

  _advertiseInstanceId() {
    if (!this._isConnected || !this._config || !this._instanceId) return;
    if (this._instanceIdAdvertised === this._instanceId) return;
    this._instanceIdAdvertised = this._instanceId;
    try {
      this.dispatchEvent(new CustomEvent("config-changed", {
        detail: { config: exportCardConfig(this._config) },
        bubbles: true,
        composed: true,
      }));
    } catch (error) {
      this._instanceIdAdvertised = "";
    }
  }

  _loadHistoryState(instanceId) {
    this._historyStateId = instanceId || "";
    this._historyExpanded = readPersistedHistoryExpanded(instanceId);
  }

  _persistHistoryState() {
    if (!this._instanceId) return;
    const storage = getBrowserStorage();
    writePersistedHistoryExpanded(this._instanceId, this._historyExpanded, storage);
    if (this._anonymousAliasKey) writeStoredAlias(this._anonymousAliasKey, this._instanceId, storage);
  }

  _loadRuntimeState(instanceId) {
    this._runtimeStateId = instanceId || "";
    this._runtimeDetailsExpanded = readPersistedRuntimeExpanded(instanceId);
  }

  _persistRuntimeState() {
    if (!this._instanceId) return;
    const storage = getBrowserStorage();
    writePersistedRuntimeExpanded(this._instanceId, this._runtimeDetailsExpanded, storage);
    if (this._anonymousAliasKey) writeStoredAlias(this._anonymousAliasKey, this._instanceId, storage);
  }

  setConfig(config) {
    const next = normalizeConfig(config);
    const previousId = this._instanceId || "";
    const previousRuntime = this._config ? JSON.stringify(this._config.runtime) : "";
    const nextRuntime = JSON.stringify(next.runtime);
    const rawId = normalizeInstanceId(config && config.instance_id);
    const resolved = this._resolveInstance(rawId, config, previousId);
    next.instance_id = resolved.id;
    this._config = next;
    if (this._historyStateId !== resolved.id) this._loadHistoryState(resolved.id);
    if (this._runtimeStateId !== resolved.id) this._loadRuntimeState(resolved.id);
    this._signature = "";
    if (previousRuntime !== nextRuntime) {
      this._runtimeResult = null;
      this._runtimeResultKey = "";
      this._runtimeInputKey = "";
      this._runtimeAnchor = null;
      this._legacyRuntimeSeconds = null;
      this._clearRuntimeTimers();
      this._runtimeRequestSeq += 1;
    }
    if (this._hass) {
      this._render();
      if (this._isConnected) this._syncRuntime();
    }
    if (this._isConnected && resolved.needsPersist) this._advertiseInstanceId();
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

  _attachVisibilityListener() {
    if (this._visibilityListenerAttached) return;
    try {
      if (typeof document !== "undefined" && document && typeof document.addEventListener === "function") {
        document.addEventListener("visibilitychange", this._onVisibilityChange);
        this._visibilityListenerAttached = true;
      }
    } catch (error) {
      this._visibilityListenerAttached = false;
    }
  }

  _detachVisibilityListener() {
    if (!this._visibilityListenerAttached) return;
    try {
      if (typeof document !== "undefined" && document && typeof document.removeEventListener === "function") {
        document.removeEventListener("visibilitychange", this._onVisibilityChange);
      }
    } catch (error) {
      /* nothing to clean up */
    }
    this._visibilityListenerAttached = false;
  }

  connectedCallback() {
    this._isConnected = true;
    this._attachVisibilityListener();
    if (this._instanceId) {
      const owner = activeInstanceOwners.get(this._instanceId);
      if (owner && owner !== this) {
        this._claimInstanceOwner(generateInstanceId());
        if (this._config) this._config.instance_id = this._instanceId;
        this._loadHistoryState(this._instanceId);
        this._loadRuntimeState(this._instanceId);
        this._instanceIdAdvertised = "";
      } else {
        activeInstanceOwners.set(this._instanceId, this);
      }
      if (!this._instanceIdConfigured && this._anonymousFingerprint) {
        this._anonymousSlot = this._assignAnonymousSlot(this._anonymousFingerprint);
        this._anonymousAliasKey = historyAliasStorageKey(this._anonymousFingerprint, this._anonymousSlot);
        writeStoredAlias(this._anonymousAliasKey, this._instanceId);
      }
    }
    if (this._config && this._hass) {
      this._render();
      this._runtimeInputKey = "";
      this._syncRuntime();
    }
    if (this._config && !this._instanceIdConfigured) this._advertiseInstanceId();
    this._syncClockTimer();
  }

  disconnectedCallback() {
    this._isConnected = false;
    if (this._averageDialog && this._averageDialog.open && typeof this._averageDialog.close === "function") {
      try { this._averageDialog.close(); } catch (error) { /* already detached */ }
    }
    this._averageDialogOpen = false;
    this._averageDialogTrigger = null;
    this._detachVisibilityListener();
    this._clearRuntimeTimers();
    this._releaseInstanceOwner();
    this._releaseAnonymousSlot();
    this._instanceIdAdvertised = "";
    this._runtimeRequestSeq += 1;
    this._runtimeInputKey = "";
  }

  _clearExpiryTimer() {
    if (this._runtimeExpiryTimer !== null) {
      clearTimeout(this._runtimeExpiryTimer);
      this._runtimeExpiryTimer = null;
    }
  }

  _clearRequestTimers() {
    if (this._runtimeDebounceTimer !== null) {
      clearTimeout(this._runtimeDebounceTimer);
      this._runtimeDebounceTimer = null;
    }
    this._clearExpiryTimer();
  }

  _clearClockTimer() {
    if (this._clockTimer !== null && this._clockTimer !== undefined) {
      if (typeof clearInterval === "function") clearInterval(this._clockTimer);
      this._clockTimer = null;
    }
  }

  _clearRuntimeTimers() {
    this._clearRequestTimers();
    this._clearClockTimer();
  }

  _documentHidden() {
    try {
      if (typeof document === "undefined" || !document) return false;
      return document.visibilityState === "hidden" || document.hidden === true;
    } catch (error) {
      return false;
    }
  }

  _remainingRuntimeSeconds(nowMs = Date.now()) {
    const anchor = this._runtimeAnchor;
    if (!anchor || !Number.isFinite(anchor.deadlineMs)) return null;
    const remainingMs = anchor.deadlineMs - nowMs;
    if (!Number.isFinite(remainingMs)) return null;
    return Math.max(0, Math.ceil(remainingMs / 1000));
  }

  _setRuntimeAnchorFromData(data, nowMs = Date.now()) {
    if (data && data.available && data.seconds !== null && data.seconds !== undefined) {
      const seconds = Math.max(0, Math.round(data.seconds));
      this._runtimeAnchor = { seconds, receivedAt: nowMs, deadlineMs: nowMs + seconds * 1000, mode: data.mode || "" };
    } else {
      this._runtimeAnchor = null;
    }
  }

  _syncLegacyRuntimeAnchor(runtimeData, nowMs = Date.now()) {
    if (!runtimeData || !runtimeData.available || runtimeData.seconds === null || runtimeData.seconds === undefined) {
      this._legacyRuntimeSeconds = null;
      this._runtimeAnchor = null;
      return;
    }
    const seconds = Math.max(0, Math.round(runtimeData.seconds));
    if (this._legacyRuntimeSeconds === seconds && this._runtimeAnchor) return;
    this._legacyRuntimeSeconds = seconds;
    this._setRuntimeAnchorFromData(runtimeData, nowMs);
  }

  _withRuntimeCountdown(data, nowMs = Date.now()) {
    if (!data || !data.available || data.seconds === null || data.seconds === undefined) return data;
    const remaining = this._remainingRuntimeSeconds(nowMs);
    if (remaining === null) return data;
    return Object.assign({}, data, { seconds: remaining });
  }

  _runtimeDataForRender(nowMs = Date.now()) {
    const runtime = this._config && this._config.runtime;
    if (!runtime) return null;
    const mode = runtimeModeFor(runtime);
    if (mode === "disabled") return runtimeDisabledData();
    const key = JSON.stringify(runtime);
    if (this._runtimeResult && this._runtimeResultKey === key) {
      return this._withRuntimeCountdown(runtimeDataFromBackend(this._runtimeResult, mode), nowMs);
    }
    return runtimeLoadingData(mode);
  }

  _buildViewModelForCurrentState(nowMs = Date.now()) {
    const lang = resolveLanguage(this._config, this._hass);
    const model = readMonitorState(this._hass, this._config);
    if (!this._config.runtime) this._syncLegacyRuntimeAnchor(model.runtime, nowMs);
    const runtimeOverride = this._runtimeDataForRender(nowMs);
    let effectiveModel = model;
    if (!runtimeOverride && model.runtime && model.runtime.available) {
      effectiveModel = Object.assign({}, model, { runtime: this._withRuntimeCountdown(model.runtime, nowMs) });
    }
    return buildViewModel(effectiveModel, this._config, lang, readTimeZone(this._hass), new Date(nowMs), runtimeOverride);
  }

  _syncRuntime() {
    if (!this._isConnected || !this._config || !this._hass) return;
    const runtime = this._config.runtime;
    if (!runtime || runtimeModeFor(runtime) === "disabled") {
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
    this._clearRequestTimers();
    if (!this._isConnected || !this._config || !this._hass) return;
    const runtime = this._config.runtime;
    if (!runtime || runtimeModeFor(runtime) === "disabled") return;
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
    if (!runtime || runtimeModeFor(runtime) === "disabled") return;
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
    if (!runtime || runtimeModeFor(runtime) === "disabled") return;
    const mode = runtimeModeFor(runtime);
    const payload = result && typeof result === "object"
      ? result
      : {
        mode,
        enabled: true,
        status: "communication_error",
        value: null,
        source: mode === "calculated" ? "estimate" : "runtime_entity",
        estimate: mode === "calculated",
        valid_until: null,
      };
    this._runtimeResult = payload;
    this._runtimeResultKey = JSON.stringify(runtime);
    this._clearExpiryTimer();
    this._scheduleRuntimeExpiry(payload);
    const mapped = runtimeDataFromBackend(payload, mode);
    this._setRuntimeAnchorFromData(mapped, Date.now());
    const canPatch = this._canMorphDom() && this._rendered && this._viewModel && Boolean(this.shadowRoot && this.shadowRoot.querySelector("ha-card.po-card"));
    if (canPatch) {
      this._updateRuntimeTileOnly();
    } else {
      this._signature = "";
      this._render();
    }
    this._syncClockTimer();
  }

  _updateRuntimeTileOnly() {
    if (!this._config || !this._hass || !this.shadowRoot) return;
    this._viewModel = this._buildViewModelForCurrentState(Date.now());
    const existing = this.shadowRoot.querySelector('[data-role="battery-runtime"]');
    const runtimeHtml = renderRuntimeTileMarkup(this._viewModel, this._config, this._runtimeDetailsExpanded);
    if (!existing && !runtimeHtml) return;
    if (!existing && runtimeHtml) {
      this._signature = "";
      this._render();
      return;
    }
    if (existing && !runtimeHtml) {
      existing.remove();
      this._domPatchCount += 1;
      return;
    }
    const template = document.createElement("template");
    template.innerHTML = runtimeHtml;
    const next = template.content.firstElementChild;
    if (!next) return;
    morphDomNode(existing, next);
    this._bindControls();
    this._domPatchCount += 1;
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

  _syncClockTimer() {
    const clockPresent = this._isConnected && this._canMorphDom() && Boolean(this.shadowRoot && this.shadowRoot.querySelector(".po-runtime-clock"));
    const runtime = this._viewModel && this._viewModel.runtime;
    const visibleAvailable = Boolean(runtime && runtime.visible && runtime.available);
    const remaining = this._remainingRuntimeSeconds(Date.now());
    const shouldRun = Boolean(clockPresent && !this._documentHidden() && visibleAvailable && remaining !== null && remaining > 0);
    if (!shouldRun) {
      this._clearClockTimer();
      return;
    }
    if (this._clockTimer === null || this._clockTimer === undefined) {
      if (typeof setInterval !== "function") return;
      this._clockTimer = setInterval(() => this._onClockTick(), 1000);
    }
  }

  _renderClockTick(nowMs = Date.now()) {
    const remaining = this._remainingRuntimeSeconds(nowMs);
    if (remaining === null || !this.shadowRoot) return;
    const clock = this.shadowRoot.querySelector(".po-runtime-clock");
    if (!clock) return;
    const lang = resolveLanguage(this._config, this._hass);
    const parts = clockParts(remaining, lang);
    if (!parts) return;
    const digits = clock.querySelectorAll(".po-clock-digits");
    let changed = false;
    for (let index = 0; index < parts.length && index < digits.length; index += 1) {
      if (digits[index].textContent !== parts[index].digits) {
        digits[index].textContent = parts[index].digits;
        changed = true;
      }
    }
    if (!changed) return;
    const text = formatHms(remaining);
    clock.setAttribute("aria-label", text);
    const tile = this.shadowRoot.querySelector('[data-role="battery-runtime"]');
    if (tile) {
      const s = STRINGS[lang] || STRINGS.en;
      tile.setAttribute("aria-label", `${s.runtime_aria}: ${text}`);
    }
    if (this._viewModel && this._viewModel.runtime) {
      this._viewModel.runtime.seconds = remaining;
      this._viewModel.runtime.text = text;
      this._viewModel.runtime.parts = parts;
    }
    this._clockDomUpdateCount += 1;
  }

  _onClockTick() {
    this._clockTickCount += 1;
    if (!this._isConnected) {
      this._clearClockTimer();
      return;
    }
    if (this._documentHidden()) {
      this._clearClockTimer();
      return;
    }
    const nowMs = Date.now();
    this._renderClockTick(nowMs);
    const remaining = this._remainingRuntimeSeconds(nowMs);
    if (remaining === null || remaining <= 0) this._clearClockTimer();
  }

  _handleVisibilityChange() {
    if (!this._isConnected) return;
    if (this._documentHidden()) {
      this._clearClockTimer();
      return;
    }
    this._renderClockTick(Date.now());
    this._syncClockTimer();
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

  _commitMarkup(markup) {
    if (!this.shadowRoot) return;
    const root = this._canMorphDom() ? this.shadowRoot.querySelector("ha-card.po-card") : null;
    if (!root) {
      this.shadowRoot.innerHTML = `<style>${STYLE}</style>${markup}`;
      this._fullReplaceCount += 1;
      return;
    }
    const template = document.createElement("template");
    template.innerHTML = markup;
    const nextRoot = template.content.firstElementChild;
    if (!nextRoot) {
      this.shadowRoot.innerHTML = `<style>${STYLE}</style>${markup}`;
      this._fullReplaceCount += 1;
      return;
    }
    morphDomNode(root, nextRoot);
    this._domPatchCount += 1;
  }

  _bindControls() {
    if (!this.shadowRoot) return;
    const toggle = this.shadowRoot.querySelector("[data-action='toggle-history']");
    if (toggle && !this._boundControls.has(toggle)) {
      toggle.addEventListener("click", () => this._toggleHistory());
      this._boundControls.add(toggle);
    }
    const runtimeToggle = this.shadowRoot.querySelector("[data-action='toggle-runtime-details']");
    if (runtimeToggle && !this._boundControls.has(runtimeToggle)) {
      runtimeToggle.addEventListener("click", () => this._toggleRuntimeDetails());
      this._boundControls.add(runtimeToggle);
    }
    const averageTrigger = this.shadowRoot.querySelector("[data-action='open-average']");
    if (averageTrigger && !this._boundControls.has(averageTrigger)) {
      averageTrigger.addEventListener("click", () => this._openAverageDialog());
      this._boundControls.add(averageTrigger);
    }
  }

  _ensureAverageDialog() {
    if (!this.shadowRoot || typeof document === "undefined" || !document || typeof document.createElement !== "function") return null;
    if (this._averageDialog && this._averageDialog.parentNode === this.shadowRoot) return this._averageDialog;
    const dialog = document.createElement("dialog");
    dialog.className = "po-dialog po-average-dialog";
    dialog.id = "po-average-dialog";
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
    dialog.setAttribute("aria-labelledby", "po-average-dialog-title");
    dialog.setAttribute("aria-describedby", "po-average-dialog-description");
    dialog.innerHTML = renderAverageDialogMarkup(this._viewModel);
    dialog.addEventListener("click", (event) => this._onAverageDialogClick(event));
    dialog.addEventListener("keydown", (event) => this._onAverageDialogKeydown(event));
    dialog.addEventListener("close", () => this._onAverageDialogClosed());
    this.shadowRoot.appendChild(dialog);
    this._averageDialog = dialog;
    return dialog;
  }

  _onAverageDialogKeydown(event) {
    const dialog = this._averageDialog;
    if (!dialog || !dialog.open || !event || event.key !== "Tab") return;
    const focusable = Array.from(dialog.querySelectorAll("button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex='-1'])")).filter((el) => !el.hidden && typeof el.getClientRects === "function" && el.getClientRects().length > 0);
    if (!focusable.length) {
      event.preventDefault();
      if (typeof dialog.focus === "function") dialog.focus();
      return;
    }
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    const active = this.shadowRoot ? this.shadowRoot.activeElement : null;
    if (!dialog.contains(active)) {
      event.preventDefault();
      (event.shiftKey ? last : first).focus();
      return;
    }
    if (!event.shiftKey && active === last) {
      event.preventDefault();
      first.focus();
    } else if (event.shiftKey && active === first) {
      event.preventDefault();
      last.focus();
    }
  }

  _onAverageDialogClick(event) {
    const dialog = this._averageDialog;
    if (!dialog) return;
    const target = event && event.target;
    if (target && typeof target.closest === "function" && target.closest("[data-action='close-average']")) {
      this._closeAverageDialog();
      return;
    }
    if (target === dialog) {
      const rect = dialog.getBoundingClientRect();
      const outside = event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom;
      if (outside) this._closeAverageDialog();
    }
  }

  _openAverageDialog() {
    if (!this._config || !this._hass || !this._viewModel || !this._viewModel.found) return false;
    this._averageDialogTrigger = this.shadowRoot ? this.shadowRoot.querySelector("[data-action='open-average']") : null;
    const dialog = this._ensureAverageDialog();
    if (!dialog) return false;
    const markup = renderAverageDialogMarkup(this._viewModel);
    if (markup) dialog.innerHTML = markup;
    this._averageDialogOpen = true;
    if (typeof dialog.showModal === "function") {
      if (!dialog.open) {
        try {
          dialog.showModal();
        } catch (error) {
          dialog.setAttribute("open", "");
        }
      }
    } else {
      dialog.setAttribute("open", "");
    }
    const closeButton = dialog.querySelector("[data-action='close-average']");
    if (closeButton && typeof closeButton.focus === "function") closeButton.focus({ preventScroll: true });
    return true;
  }

  _closeAverageDialog() {
    const dialog = this._averageDialog;
    if (!dialog) return false;
    if (dialog.open) {
      if (typeof dialog.close === "function") dialog.close();
      else {
        dialog.removeAttribute("open");
        this._onAverageDialogClosed();
      }
    } else if (this._averageDialogOpen) {
      this._onAverageDialogClosed();
    }
    return true;
  }

  _onAverageDialogClosed() {
    this._averageDialogOpen = false;
    const trigger = this._averageDialogTrigger;
    this._averageDialogTrigger = null;
    if (trigger && typeof trigger.focus === "function" && trigger.isConnected !== false) {
      try {
        trigger.focus({ preventScroll: true });
      } catch (error) {
        trigger.focus();
      }
    }
  }

  _render() {
    if (!this._config || !this._hass || !this.shadowRoot) return;
    const lang = resolveLanguage(this._config, this._hass);
    const signature = stateSignature(this._hass, this._config, lang);
    if (signature === this._signature && this._rendered) {
      this._syncClockTimer();
      return;
    }
    this._signature = signature;
    this._viewModel = this._buildViewModelForCurrentState(Date.now());
    this._commitMarkup(renderMarkup(this._viewModel, this._config, this._historyExpanded, this._runtimeDetailsExpanded));
    this._bindControls();
    this._rendered = true;
    this._syncClockTimer();
  }

  _toggleHistory() {
    const next = !this._historyExpanded;
    this._historyExpanded = next;
    this._persistHistoryState();
    const panel = this.shadowRoot.querySelector(".po-panel");
    const toggle = this.shadowRoot.querySelector("[data-action='toggle-history']");
    const body = this.shadowRoot.querySelector("#po-history-body");
    if (panel) panel.setAttribute("data-expanded", next ? "true" : "false");
    if (toggle) toggle.setAttribute("aria-expanded", next ? "true" : "false");
    if (body) body.hidden = !next;
  }

  _toggleRuntimeDetails() {
    const next = !this._runtimeDetailsExpanded;
    this._runtimeDetailsExpanded = next;
    this._persistRuntimeState();
    const toggle = this.shadowRoot.querySelector("[data-action='toggle-runtime-details']");
    const details = this.shadowRoot.querySelector("#po-runtime-details");
    if (toggle) {
      toggle.setAttribute("aria-expanded", next ? "true" : "false");
      const lang = resolveLanguage(this._config, this._hass);
      const s = STRINGS[lang] || STRINGS.en;
      toggle.setAttribute("aria-label", next ? s.runtime_details_hide : s.runtime_details_show);
    }
    if (details) details.hidden = !next;
  }
}

class PowerOutagesCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = null;
    this._hass = null;
    this._rendered = false;
    this._connected = false;
    this._lastEmittedConfig = "";
    this._editorRuntime = defaultRuntimeConfig();
    this._runtimeDirty = false;
    this._runtimeErrors = {};
    this._draftRuntimeValues = {};
    this._editorGridEntity = "";
    this._gridDirty = false;
    this._editorNotifications = null;
    this._notificationsDirty = false;
    this._draftNotificationValues = {};
    this._previewResult = null;
    this._previewSeq = 0;
    this._previewTimer = null;
    this._hassPreviewSignature = "";
    this._settingsRequestStarted = false;
    this._settingsFetchSeq = 0;
    this._settingsSaveSeq = 0;
    this._settingsSaveTimer = null;
    this._pendingSaveFlags = {};
    this._settingsStatus = "";
    this._settingsStatusTimer = null;
    this._layoutDraggingId = "";
    this._layoutDropTarget = null;
  }

  connectedCallback() {
    this._connected = true;
    if (this._config && this._hass) {
      if (!this._rendered) this._render();
      this._loadBackendSettings();
    }
  }

  disconnectedCallback() {
    this._connected = false;
    this._clearEditorTimers();
    this._settingsFetchSeq += 1;
    this._settingsSaveSeq += 1;
  }

  _clearEditorTimers() {
    if (this._previewTimer !== null) {
      clearTimeout(this._previewTimer);
      this._previewTimer = null;
    }
    if (this._settingsSaveTimer !== null) {
      clearTimeout(this._settingsSaveTimer);
      this._settingsSaveTimer = null;
    }
    if (this._settingsStatusTimer !== null) {
      clearTimeout(this._settingsStatusTimer);
      this._settingsStatusTimer = null;
    }
  }

  _resetFromConfig(config) {
    const runtime = config.runtime;
    if (runtime && runtime.disabled !== true && runtime.legacy_sensor !== true && runtime.mode !== "sensor") {
      this._editorRuntime = Object.assign(defaultRuntimeConfig(), normalizeRuntimeConfig(runtime));
    } else {
      this._editorRuntime = defaultRuntimeConfig();
    }
    this._runtimeDirty = false;
    this._runtimeErrors = {};
    this._draftRuntimeValues = {};
    this._editorGridEntity = config.grid_entity || "";
    this._gridDirty = false;
    this._editorNotifications = config.notifications
      ? normalizeNotificationConfig(config.notifications)
      : null;
    this._notificationsDirty = false;
    this._draftNotificationValues = {};
    this._previewResult = null;
    this._previewSeq += 1;
    this._settingsStatus = "";
  }

  setConfig(config) {
    const normalized = normalizeConfig(config);
    const incoming = JSON.stringify(exportCardConfig(normalized));
    const isOwnEcho = Boolean(this._lastEmittedConfig && incoming === this._lastEmittedConfig);
    this._config = normalized;
    if (!isOwnEcho) {
      this._resetFromConfig(normalized);
      this._lastEmittedConfig = "";
    }
    if (!this._rendered) this._render();
    else this._updateDynamicSlots(resolveLanguage(this._config, this._hass));
    this._loadBackendSettings();
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._config) return;
    if (!this._rendered) {
      this._render();
    } else {
      this._updatePickerHass();
      const signature = this._editorHassSignature();
      if (signature !== this._hassPreviewSignature) {
        this._hassPreviewSignature = signature;
        this._schedulePreview();
      }
    }
    this._loadBackendSettings();
  }

  get hass() {
    return this._hass;
  }

  getConfig() {
    return this._config ? exportCardConfig(this._config) : null;
  }

  _language() {
    return resolveLanguage(this._config, this._hass);
  }

  _editorHassSignature() {
    const lang = this._language();
    const grid = this._editorGridEntity;
    const gridState = grid && this._hass && this._hass.states ? this._hass.states[grid] : null;
    return `${lang}|${grid}:${gridState ? `${gridState.state}:${gridState.last_updated || ""}` : "missing"}|${runtimeWatchSignature(this._hass, this._editorRuntime)}`;
  }

  _loadBackendSettings() {
    if (this._settingsRequestStarted || !this._config || !this._hass) return;
    if (typeof this._hass.callWS !== "function") return;
    this._settingsRequestStarted = true;
    const seq = ++this._settingsFetchSeq;
    let promise;
    try {
      promise = this._hass.callWS({ type: SETTINGS_GET_WS_TYPE });
    } catch (error) {
      return;
    }
    Promise.resolve(promise).then((result) => {
      if (seq !== this._settingsFetchSeq || !this._config) return;
      this._applyBackendSettings(result);
    }, () => {
      // Missing optional backend settings must never stop YAML editing.
    });
  }

  _applyBackendSettings(result) {
    if (!result || typeof result !== "object") return;
    let changed = false;
    const config = this._config;
    if (!config.grid_entity && !this._editorGridEntity && !this._gridDirty
      && typeof result.grid_entity === "string" && result.grid_entity.trim()) {
      this._editorGridEntity = result.grid_entity.trim();
      changed = true;
    }
    if (config.runtime === null && !this._runtimeDirty && result.runtime
      && typeof result.runtime === "object" && !Array.isArray(result.runtime)) {
      const keys = Object.keys(result.runtime);
      if (keys.length) {
        try {
          const hydrated = normalizeRuntimeConfig(result.runtime);
          if (hydrated && hydrated.disabled !== true && hydrated.legacy_sensor !== true) {
            this._editorRuntime = Object.assign(defaultRuntimeConfig(), hydrated);
            changed = true;
          }
        } catch (error) {
          // Ignore malformed persisted runtime; the editor remains usable.
        }
      }
    }
    if (config.notifications === null && !this._notificationsDirty && result.notifications
      && typeof result.notifications === "object" && !Array.isArray(result.notifications)) {
      try {
        const hydrated = normalizeNotificationConfig(result.notifications);
        if (hydrated) {
          const lang = this._language();
          const defaults = defaultNotificationConfig(lang);
          this._editorNotifications = {
            outage: Object.assign({}, defaults.outage, hydrated.outage),
            restore: Object.assign({}, defaults.restore, hydrated.restore),
            soc_thresholds: hydrated.soc_thresholds || [],
          };
          changed = true;
        }
      } catch (error) {
        // Ignore malformed persisted notifications.
      }
    }
    if (changed) {
      this._previewResult = null;
      this._rendered = false;
      this._render();
    } else {
      this._updateDynamicSlots(this._language());
    }
  }

  _updatePickerHass() {
    if (!this.shadowRoot) return;
    for (const element of this.shadowRoot.querySelectorAll("ha-entity-picker[data-runtime-field]")) {
      element.hass = this._hass;
    }
  }

  _hasHaEntityPicker() {
    return typeof customElements !== "undefined"
      && Boolean(customElements)
      && typeof customElements.get === "function"
      && Boolean(customElements.get("ha-entity-picker"));
  }

  _captureFocus() {
    if (!this.shadowRoot) return null;
    const active = this.shadowRoot.activeElement;
    if (!active || !active.dataset || !active.dataset.focusKey) return null;
    const token = { key: active.dataset.focusKey };
    if (typeof active.selectionStart === "number" && typeof active.selectionEnd === "number") {
      token.start = active.selectionStart;
      token.end = active.selectionEnd;
    }
    return token;
  }

  _restoreFocus(token) {
    if (!token || !this.shadowRoot) return;
    const candidates = this.shadowRoot.querySelectorAll("[data-focus-key]");
    for (const element of candidates) {
      if (element.dataset.focusKey !== token.key) continue;
      try {
        element.focus({ preventScroll: true });
        if (typeof token.start === "number" && typeof element.setSelectionRange === "function") {
          element.setSelectionRange(token.start, token.end);
        }
      } catch (error) {
        // Focus restoration is best effort for custom picker elements.
      }
      return;
    }
  }

  _domainsFor(field) {
    return RUNTIME_ENTITY_DOMAINS[field] || ["sensor"];
  }

  _entityOptions(field, domains, selectedValue) {
    const s = STRINGS[this._language()] || STRINGS.en;
    const selected = selectedValue !== undefined
      ? selectedValue
      : (field === "grid_entity" ? this._editorGridEntity : (this._editorRuntime && this._editorRuntime[field]) || "");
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
    let html = `<option value="">${escapeHtml(s.editor_select_entity)}</option>`;
    for (const [entityId, label] of entries) {
      const text = label === entityId ? entityId : `${label} (${entityId})`;
      html += `<option value="${escapeHtml(entityId)}"${entityId === selected ? " selected" : ""}>${escapeHtml(text)}</option>`;
    }
    return html;
  }

  _entityField(field, label, hint, lang, domains) {
    const s = STRINGS[lang] || STRINGS.en;
    const runtime = this._editorRuntime || {};
    const value = field === "grid_entity"
      ? (this._editorGridEntity || "")
      : (runtime[field] ? runtime[field] : "");
    const id = `po-runtime-${field}`;
    const helpId = `${id}-help`;
    const allowedDomains = domains || this._domainsFor(field);
    if (this._hasHaEntityPicker()) {
      // Real ha-entity-picker renders its own visible label. Rendering another
      // label above it caused duplicated captions in Home Assistant.
      return `<div class="po-field po-field--entity" data-field-wrap="${field}" data-field-label="${escapeHtml(label)}">`
        + `<ha-entity-picker id="${id}" class="po-entity-picker" data-runtime-field="${field}" data-runtime-kind="entity-picker" data-focus-key="runtime-${field}" data-runtime-domains="${escapeHtml(allowedDomains.join(","))}" label="${escapeHtml(label)}" aria-describedby="${helpId}"></ha-entity-picker>`
        + `<p class="po-field-help" id="${helpId}">${escapeHtml(hint)}</p></div>`;
    }
    return `<div class="po-field po-field--entity" data-field-wrap="${field}" data-field-label="${escapeHtml(label)}">`
      + `<label class="po-field-label" for="${id}">${escapeHtml(label)}</label>`
      + `<select id="${id}" class="po-select" data-runtime-field="${field}" data-runtime-kind="entity-select" data-focus-key="runtime-${field}" data-runtime-domains="${escapeHtml(allowedDomains.join(","))}" aria-describedby="${helpId}">${this._entityOptions(field, allowedDomains, value)}</select>`
      + `<p class="po-field-help" id="${helpId}">${escapeHtml(hint)}</p></div>`;
  }

  _selectField(field, label, hint, options, selectedValue) {
    const runtime = this._editorRuntime || {};
    const selected = selectedValue !== undefined ? String(selectedValue) : String(runtime[field] || "");
    const id = `po-runtime-${field}`;
    const helpId = `${id}-help`;
    const optionHtml = options.map(([value, text]) => `<option value="${escapeHtml(value)}"${selected === value ? " selected" : ""}>${escapeHtml(text)}</option>`).join("");
    return `<div class="po-field" data-field-wrap="${field}">`
      + `<label class="po-field-label" for="${id}">${escapeHtml(label)}</label>`
      + `<select id="${id}" class="po-select" data-runtime-field="${field}" data-runtime-kind="select" data-focus-key="runtime-${field}" aria-describedby="${helpId}">${optionHtml}</select>`
      + `<p class="po-field-help" id="${helpId}">${escapeHtml(hint)}</p></div>`;
  }

  _numberFieldHtml(field, value, min, max, step, helpId, errorKey, s, trailingHtml = "") {
    const errorId = `po-runtime-${field}-error`;
    const errorText = errorKey ? (s[errorKey] || errorKey) : "";
    const describedBy = `${helpId}${errorText ? ` ${errorId}` : ""}`;
    const input = `<input type="number" id="po-runtime-${field}" class="po-input${errorText ? " po-input--invalid" : ""}" data-runtime-field="${field}" data-runtime-kind="number" data-focus-key="runtime-${field}" min="${min}" max="${max}" step="${step}" value="${escapeHtml(value)}" inputmode="decimal" aria-invalid="${errorText ? "true" : "false"}" aria-describedby="${escapeHtml(describedBy)}">`;
    if (trailingHtml) return `<div class="po-input-group">${input}${trailingHtml}</div>`;
    return input;
  }

  _numberField(field, label, hint, min, max, step, lang, trailingHtml = "") {
    const s = STRINGS[lang] || STRINGS.en;
    const runtime = this._editorRuntime || {};
    const hasDraft = Object.prototype.hasOwnProperty.call(this._draftRuntimeValues, field);
    let value = "";
    if (hasDraft) value = String(this._draftRuntimeValues[field]);
    else if (Number.isFinite(runtime[field])) value = String(runtime[field]);
    const id = `po-runtime-${field}`;
    const helpId = `${id}-help`;
    const errorKey = this._runtimeErrors[field] || "";
    const errorId = `${id}-error`;
    const errorText = errorKey ? (s[errorKey] || errorKey) : "";
    const control = this._numberFieldHtml(field, value, min, max, step, helpId, errorKey, s, trailingHtml);
    return `<div class="po-field${errorText ? " po-field--invalid" : ""}" data-field-wrap="${field}">`
      + `<label class="po-field-label" for="${id}">${escapeHtml(label)}</label>`
      + control
      + `<p class="po-field-help" id="${helpId}">${escapeHtml(hint)}</p>`
      + (errorText ? `<p class="po-field-error" id="${errorId}" role="alert">${escapeHtml(errorText)}</p>` : "")
      + "</div>";
  }

  _runtimeFieldsMarkup(lang) {
    const s = STRINGS[lang] || STRINGS.en;
    const runtime = this._editorRuntime || defaultRuntimeConfig();
    const measurements = `<fieldset class="po-runtime-group" data-runtime-group="measurements">`
      + `<legend class="po-runtime-group-title">${escapeHtml(s.editor_runtime_measurements_title)}</legend>`
      + '<div class="po-fieldset-body po-fields-grid">'
      + this._entityField("grid_entity", s.editor_grid_label, s.editor_grid_hint, lang)
      + this._entityField("load_entity", s.editor_load_label, s.editor_load_hint, lang)
      + this._entityField("soc_entity", s.editor_soc_label, s.editor_soc_hint, lang)
      + "</div></fieldset>";

    const capacitySourceOptions = [
      ["manual", s.editor_source_manual],
      ["entity", s.editor_source_entity],
    ];
    let capacityMarkup = this._selectField("capacity_source", s.editor_capacity_source_label, s.editor_capacity_source_hint, capacitySourceOptions, runtime.capacity_source || "manual");
    if (runtime.capacity_source === "entity") {
      capacityMarkup += this._entityField("capacity_entity", s.editor_capacity_entity_label, s.editor_capacity_entity_hint, lang);
    } else {
      const unitSelect = `<select id="po-runtime-capacity_unit" class="po-unit-select" data-runtime-field="capacity_unit" data-runtime-kind="select" data-focus-key="runtime-capacity_unit" aria-label="${escapeHtml(s.editor_capacity_unit_label)}">`
        + ["kWh", "Wh"].map((unit) => `<option value="${unit}"${(runtime.capacity_unit || "kWh") === unit ? " selected" : ""}>${unit}</option>`).join("")
        + "</select>";
      capacityMarkup += this._numberField("capacity_value", s.editor_capacity_label, s.editor_capacity_hint, "0.01", "1000000", "any", lang, unitSelect);
    }

    const socSourceOptions = [
      ["manual", s.editor_source_manual],
      ["entity", s.editor_source_entity],
    ];
    const minSource = runtime.min_soc_source === "entity" ? "entity" : "manual";
    let minMarkup = this._selectField("min_soc_source", s.editor_min_soc_source_label, s.editor_min_soc_source_hint, socSourceOptions, minSource);
    if (minSource === "entity") {
      minMarkup += this._entityField("min_soc_entity", s.editor_min_soc_entity_label, s.editor_min_soc_entity_hint, lang);
    } else {
      minMarkup += this._numberField("min_soc", s.editor_min_soc_label, s.editor_min_soc_hint, "0", "100", "0.1", lang);
    }
    const maxSource = runtime.max_soc_source === "entity" ? "entity" : "manual";
    let maxMarkup = this._selectField("max_soc_source", s.editor_max_soc_source_label, s.editor_max_soc_source_hint, socSourceOptions, maxSource);
    if (maxSource === "entity") {
      maxMarkup += this._entityField("max_soc_entity", s.editor_max_soc_entity_label, s.editor_max_soc_entity_hint, lang);
    } else {
      maxMarkup += this._numberField("max_soc", s.editor_max_soc_label, s.editor_max_soc_hint, "0", "100", "0.1", lang);
    }

    const storage = `<fieldset class="po-runtime-group" data-runtime-group="storage">`
      + `<legend class="po-runtime-group-title">${escapeHtml(s.editor_runtime_storage_title)}</legend>`
      + '<div class="po-fieldset-body po-fields-grid">'
      + capacityMarkup + minMarkup + maxMarkup
      + "</div></fieldset>";

    return measurements + storage
      + '<div class="po-editor-insights">'
      + `<div data-preview-slot>${this._previewMarkup(lang)}</div>`
      + `<div class="po-sources-card"><h4 class="po-insight-title">${escapeHtml(s.editor_sources_title)}</h4><div data-sources-slot>${this._sourcesMarkup(lang)}</div></div>`
      + "</div>";
  }

  _previewMarkup(lang) {
    const s = STRINGS[lang] || STRINGS.en;
    const result = this._previewResult;
    let state = "unavailable";
    let text = "—";
    let message = s.editor_value_unavailable;
    let detail = "";
    if (result && result.status === "ok" && Number.isFinite(Number(result.value))) {
      state = "ok";
      text = formatHms(Number(result.value));
      message = s.runtime_estimate_tag;
      const parts = [];
      const availableEnergy = numberOrNull(result.available_energy_kwh);
      const loadW = numberOrNull(result.load_power_w);
      if (availableEnergy !== null) parts.push(`${s.runtime_available_energy}: ${formatKwh(availableEnergy, lang)}`);
      if (loadW !== null) parts.push(`${s.runtime_load}: ${formatRuntimeLoad(loadW, numberOrNull(result.load_power_kw), lang)}`);
      detail = parts.join(" · ");
    } else if (result && result.status === "no_load") {
      state = "no_load";
      message = s.runtime_no_load;
    } else if (result && result.status === "soc_below_min") {
      state = "soc_below_min";
      message = s.runtime_no_data;
    }
    return `<div class="po-editor-preview" data-editor-preview data-state="${state}">`
      + `<span class="po-editor-preview-label">${escapeHtml(s.editor_preview_title)}</span>`
      + `<strong class="po-editor-preview-value">${escapeHtml(text)}</strong>`
      + `<span class="po-editor-preview-note">${escapeHtml(message)}</span>`
      + (detail ? `<span class="po-editor-preview-detail">${escapeHtml(detail)}</span>` : "")
      + "</div>";
  }

  _sourcesMarkup(lang) {
    const s = STRINGS[lang] || STRINGS.en;
    const runtime = this._editorRuntime || {};
    const sources = this._previewResult && this._previewResult.sources && typeof this._previewResult.sources === "object"
      ? this._previewResult.sources
      : {};
    const fallback = {};
    if (runtime.capacity_source === "manual" && Number.isFinite(runtime.capacity_value)) {
      fallback.capacity = { source: "manual", label_key: "manual", value: runtime.capacity_value, unit: runtime.capacity_unit || "kWh" };
    } else if (runtime.capacity_source === "entity") {
      fallback.capacity = { source: "entity", label_key: "entity", entity_id: runtime.capacity_entity || "" };
    }
    fallback.soc = { source: "entity", label_key: "entity", entity_id: runtime.soc_entity || "" };
    if (runtime.min_soc_source === "entity") {
      fallback.min_soc = { source: "entity", label_key: "entity", entity_id: runtime.min_soc_entity || "" };
    } else if (Number.isFinite(runtime.min_soc)) {
      fallback.min_soc = { source: "manual", label_key: "manual", value: runtime.min_soc, unit: "%" };
    }
    if (runtime.max_soc_source === "entity") {
      fallback.max_soc = { source: "entity", label_key: "entity", entity_id: runtime.max_soc_entity || "" };
    } else if (Number.isFinite(runtime.max_soc)) {
      fallback.max_soc = { source: "manual", label_key: "manual", value: runtime.max_soc, unit: "%" };
    }
    fallback.load = { source: "entity", label_key: "entity", entity_id: runtime.load_entity || "" };

    const definitions = [
      ["grid", s.editor_grid_label, null],
      ["load", s.editor_load_label, fallback.load],
      ["soc", s.editor_soc_label, fallback.soc],
      ["capacity", s.editor_capacity_label, fallback.capacity],
      ["min_soc", s.editor_min_soc_label, fallback.min_soc],
      ["max_soc", s.editor_max_soc_label, fallback.max_soc],
    ];
    const rows = definitions.map(([key, label, fallbackEntry]) => {
      const entry = sources[key] && typeof sources[key] === "object" ? sources[key] : fallbackEntry;
      let origin = "—";
      let entityId = "";
      let value = "—";
      if (key === "grid") {
        const grid = this._editorGridEntity;
        if (grid) {
          origin = s.editor_source_entity;
          entityId = grid;
          const state = this._hass && this._hass.states ? this._hass.states[grid] : null;
          if (state && state.state !== undefined) value = String(state.state);
        }
      } else if (entry) {
        origin = entry.source ? runtimeSourceLabel(lang, entry.source, entry.label_key) : "—";
        entityId = typeof entry.entity_id === "string" ? entry.entity_id : "";
        const numeric = numberOrNull(entry.value);
        if (numeric !== null) {
          const unit = typeof entry.unit === "string" && entry.unit ? ` ${entry.unit}` : "";
          value = `${formatLocalizedNumber(numeric, lang, 2, true)}${unit}`;
        }
      }
      return `<div class="po-source-row" data-source-key="${escapeHtml(key)}">`
        + `<dt><span class="po-source-label">${escapeHtml(label)}</span>${entityId ? `<code class="po-source-entity">${escapeHtml(entityId)}</code>` : ""}</dt>`
        + `<dd><span class="po-source-origin">${escapeHtml(origin)}</span><span class="po-source-value">${escapeHtml(value)}</span></dd>`
        + "</div>";
    }).join("");
    return `<dl class="po-source-list">${rows}</dl>`;
  }

  _updateDynamicSlots(lang) {
    if (!this.shadowRoot) return;
    const previewSlot = this.shadowRoot.querySelector("[data-preview-slot]");
    if (previewSlot) previewSlot.innerHTML = this._previewMarkup(lang);
    const sourcesSlot = this.shadowRoot.querySelector("[data-sources-slot]");
    if (sourcesSlot) sourcesSlot.innerHTML = this._sourcesMarkup(lang);
  }

  _effectiveNotifications(lang) {
    const defaults = defaultNotificationConfig(lang);
    if (!this._editorNotifications) {
      if (this._config && this._config.notifications) {
        const normalized = normalizeNotificationConfig(this._config.notifications);
        return {
          outage: Object.assign({}, defaults.outage, normalized.outage),
          restore: Object.assign({}, defaults.restore, normalized.restore),
          soc_thresholds: (normalized.soc_thresholds || []).map((item) => Object.assign({}, item)),
        };
      }
      return {
        outage: Object.assign({}, defaults.outage),
        restore: Object.assign({}, defaults.restore),
        soc_thresholds: [],
      };
    }
    return {
      outage: Object.assign({}, defaults.outage, this._editorNotifications.outage || {}),
      restore: Object.assign({}, defaults.restore, this._editorNotifications.restore || {}),
      soc_thresholds: (this._editorNotifications.soc_thresholds || []).map((item) => Object.assign({}, item)),
    };
  }

  _ensureEditorNotifications(lang) {
    if (!this._editorNotifications) {
      this._editorNotifications = this._effectiveNotifications(lang);
    }
    return this._editorNotifications;
  }

  _notificationValidation(lang) {
    const s = STRINGS[lang] || STRINGS.en;
    const state = this._effectiveNotifications(lang);
    const result = { entries: { outage: {}, restore: {} }, thresholds: {}, valid: true };
    for (const kind of ["outage", "restore"]) {
      const entry = state[kind];
      const errors = result.entries[kind];
      if (entry.enabled) {
        if (!String(entry.title || "").trim()) errors.title = s.editor_notify_field_required;
        if (!String(entry.message || "").trim()) errors.message = s.editor_notify_field_required;
      }
      if (Object.keys(errors).length) result.valid = false;
    }
    const thresholds = state.soc_thresholds || [];
    const seen = new Map();
    const numericById = {};
    for (const item of thresholds) {
      const errors = {};
      const key = `${item.id}:soc`;
      let numeric = numberOrNull(item.soc);
      if (Object.prototype.hasOwnProperty.call(this._draftNotificationValues, key)) {
        const raw = String(this._draftNotificationValues[key]).trim();
        const parsed = raw === "" ? NaN : Number(raw);
        if (!Number.isFinite(parsed) || parsed < 0 || parsed > 100) {
          errors.soc = s.editor_notify_invalid_threshold;
          numeric = null;
        } else {
          numeric = parsed;
        }
      } else if (numeric === null || numeric < 0 || numeric > 100) {
        errors.soc = s.editor_notify_invalid_threshold;
        numeric = null;
      }
      if (numberOrNull(numeric) !== null) {
        numericById[item.id] = numeric;
        if (!seen.has(numeric)) seen.set(numeric, []);
        seen.get(numeric).push(item.id);
      }
      if (item.enabled) {
        if (!String(item.title || "").trim()) errors.title = s.editor_notify_field_required;
        if (!String(item.message || "").trim()) errors.message = s.editor_notify_field_required;
      }
      result.thresholds[item.id] = errors;
    }
    for (const ids of seen.values()) {
      if (ids.length < 2) continue;
      for (const id of ids) {
        const errors = result.thresholds[id];
        if (!errors.soc) errors.soc = s.editor_notify_duplicate_threshold;
      }
    }
    for (const errors of Object.values(result.thresholds)) {
      if (Object.keys(errors).length) result.valid = false;
    }
    return result;
  }

  _notificationsValid(lang) {
    if (!this._editorNotifications && !(this._config && this._config.notifications)) return true;
    return this._notificationValidation(lang).valid;
  }

  _priorityOptions(selected) {
    const lang = this._language();
    const s = STRINGS[lang] || STRINGS.en;
    return NOTIFICATION_PRIORITIES.map((priority) => {
      const label = s[NOTIFICATION_PRIORITY_LABELS[priority]] || priority;
      return `<option value="${priority}"${selected === priority ? " selected" : ""}>${escapeHtml(label)}</option>`;
    }).join("");
  }

  _notificationEntryMarkup(kind, lang, validation) {
    const s = STRINGS[lang] || STRINGS.en;
    const state = this._effectiveNotifications(lang);
    const entry = state[kind];
    const errors = validation.entries[kind] || {};
    const title = kind === "outage" ? s.editor_notify_outage_title : s.editor_notify_restore_title;
    const hint = kind === "outage" ? s.editor_notify_outage_hint : s.editor_notify_restore_hint;
    const prefix = `po-notify-${kind}`;
    const titleError = errors.title || "";
    const messageError = errors.message || "";
    const titleHelp = `${prefix}-title-help`;
    const messageHelp = `${prefix}-message-help`;
    return `<fieldset class="po-runtime-group po-notify-group${entry.enabled ? "" : " po-notify-entry--disabled"}" data-notify-card="${kind}">`
      + `<legend class="po-runtime-group-title">${escapeHtml(title)}</legend>`
      + `<div class="po-fieldset-body">`
      + `<p class="po-field-help po-group-description">${escapeHtml(hint)}</p>`
      + `<label class="po-field po-field--check" for="${prefix}-enabled"><input type="checkbox" id="${prefix}-enabled" data-notify-entry="${kind}" data-notify-field="enabled" data-focus-key="notify-${kind}-enabled"${entry.enabled ? " checked" : ""}><span class="po-check-text"><span>${escapeHtml(s.editor_notify_enabled)}</span><span class="po-field-help">${escapeHtml(s.editor_notify_enabled_hint)}</span></span></label>`
      + '<div class="po-fields-grid po-fields-grid--two">'
      + `<div class="po-field po-field--wide${titleError ? " po-field--invalid" : ""}"><label class="po-field-label" for="${prefix}-title">${escapeHtml(s.editor_notify_title)}</label>`
      + `<input type="text" id="${prefix}-title" class="po-input${titleError ? " po-input--invalid" : ""}" data-notify-entry="${kind}" data-notify-field="title" data-focus-key="notify-${kind}-title" value="${escapeHtml(entry.title || "")}" aria-invalid="${titleError ? "true" : "false"}" aria-describedby="${titleHelp}${titleError ? ` ${prefix}-title-error` : ""}">`
      + `<p class="po-field-help" id="${titleHelp}">${escapeHtml(s.editor_notify_title_hint)}</p>`
      + (titleError ? `<p class="po-field-error" id="${prefix}-title-error" role="alert">${escapeHtml(titleError)}</p>` : "")
      + "</div>"
      + `<div class="po-field${messageError ? " po-field--invalid" : ""}"><label class="po-field-label" for="${prefix}-message">${escapeHtml(s.editor_notify_message)}</label>`
      + `<textarea id="${prefix}-message" class="po-textarea${messageError ? " po-input--invalid" : ""}" rows="2" data-notify-entry="${kind}" data-notify-field="message" data-focus-key="notify-${kind}-message" aria-invalid="${messageError ? "true" : "false"}" aria-describedby="${messageHelp}${messageError ? ` ${prefix}-message-error` : ""}">${escapeHtml(entry.message || "")}</textarea>`
      + `<p class="po-field-help" id="${messageHelp}">${escapeHtml(s.editor_notify_message_hint)}</p>`
      + (messageError ? `<p class="po-field-error" id="${prefix}-message-error" role="alert">${escapeHtml(messageError)}</p>` : "")
      + "</div>"
      + `<div class="po-field"><label class="po-field-label" for="${prefix}-icon">${escapeHtml(s.editor_notify_icon)}</label>`
      + `<input type="text" id="${prefix}-icon" class="po-input" data-notify-entry="${kind}" data-notify-field="icon" data-focus-key="notify-${kind}-icon" value="${escapeHtml(entry.icon || "")}" placeholder="mdi:..." aria-describedby="${prefix}-icon-help">`
      + `<p class="po-field-help" id="${prefix}-icon-help">${escapeHtml(s.editor_notify_icon_hint)}</p></div>`
      + `<div class="po-field"><label class="po-field-label" for="${prefix}-priority">${escapeHtml(s.editor_notify_priority)}</label>`
      + `<select id="${prefix}-priority" class="po-select" data-notify-entry="${kind}" data-notify-field="priority" data-focus-key="notify-${kind}-priority" aria-describedby="${prefix}-priority-help">${this._priorityOptions(entry.priority || "normal")}</select>`
      + `<p class="po-field-help" id="${prefix}-priority-help">${escapeHtml(s.editor_notify_priority_hint)}</p></div>`
      + "</div></div></fieldset>";
  }

  _thresholdMarkup(item, lang, validation) {
    const s = STRINGS[lang] || STRINGS.en;
    const errors = validation.thresholds[item.id] || {};
    const id = escapeHtml(item.id);
    const draftKey = `${item.id}:soc`;
    const socValue = Object.prototype.hasOwnProperty.call(this._draftNotificationValues, draftKey)
      ? String(this._draftNotificationValues[draftKey])
      : (Number.isFinite(item.soc) ? String(item.soc) : "");
    const summaryName = String(item.name || "").trim() || `${formatLocalizedNumber(item.soc, lang, 1, true)}%`;
    const socError = errors.soc || "";
    const titleError = errors.title || "";
    const messageError = errors.message || "";
    const p = `po-threshold-${id}`;
    const deleteLabel = `${s.editor_notify_remove_aria}${item.name ? `: ${item.name}` : ""}`;
    return `<article class="po-threshold-card${item.enabled ? "" : " po-threshold-card--disabled"}" data-threshold-card="${id}">`
      + '<header class="po-threshold-head">'
      + `<strong class="po-threshold-summary">${escapeHtml(summaryName)}</strong>`
      + '<div class="po-threshold-actions">'
      + `<label class="po-field--check po-threshold-toggle" for="${p}-enabled"><input type="checkbox" id="${p}-enabled" data-threshold-id="${id}" data-notify-field="enabled" data-focus-key="threshold-${id}-enabled"${item.enabled ? " checked" : ""}><span>${escapeHtml(s.editor_notify_enabled)}</span></label>`
      + `<button type="button" class="po-btn po-btn--danger-ghost" data-action="delete-threshold" data-threshold-id="${id}" data-focus-key="threshold-delete-${id}" aria-label="${escapeHtml(deleteLabel)}">${escapeHtml(s.editor_notify_delete)}</button>`
      + "</div></header>"
      + '<div class="po-fields-grid po-fields-grid--two">'
      + `<div class="po-field"><label class="po-field-label" for="${p}-name">${escapeHtml(s.editor_notify_name)}</label>`
      + `<input type="text" id="${p}-name" class="po-input" data-threshold-id="${id}" data-notify-field="name" data-focus-key="threshold-${id}-name" value="${escapeHtml(item.name || "")}" aria-describedby="${p}-name-help">`
      + `<p class="po-field-help" id="${p}-name-help">${escapeHtml(s.editor_notify_name_hint)}</p></div>`
      + `<div class="po-field${socError ? " po-field--invalid" : ""}"><label class="po-field-label" for="${p}-soc">${escapeHtml(s.editor_notify_threshold)}</label>`
      + `<input type="number" id="${p}-soc" class="po-input${socError ? " po-input--invalid" : ""}" data-threshold-id="${id}" data-notify-field="soc" data-focus-key="threshold-${id}-soc" min="0" max="100" step="0.1" value="${escapeHtml(socValue)}" inputmode="decimal" aria-invalid="${socError ? "true" : "false"}" aria-describedby="${p}-soc-help${socError ? ` ${p}-soc-error` : ""}">`
      + `<p class="po-field-help" id="${p}-soc-help">${escapeHtml(s.editor_notify_threshold_hint)}</p>`
      + (socError ? `<p class="po-field-error" id="${p}-soc-error" role="alert">${escapeHtml(socError)}</p>` : "")
      + "</div>"
      + `<div class="po-field po-field--wide${titleError ? " po-field--invalid" : ""}"><label class="po-field-label" for="${p}-title">${escapeHtml(s.editor_notify_title)}</label>`
      + `<input type="text" id="${p}-title" class="po-input${titleError ? " po-input--invalid" : ""}" data-threshold-id="${id}" data-notify-field="title" data-focus-key="threshold-${id}-title" value="${escapeHtml(item.title || "")}" aria-invalid="${titleError ? "true" : "false"}" aria-describedby="${p}-title-help${titleError ? ` ${p}-title-error` : ""}">`
      + `<p class="po-field-help" id="${p}-title-help">${escapeHtml(s.editor_notify_title_hint)}</p>`
      + (titleError ? `<p class="po-field-error" id="${p}-title-error" role="alert">${escapeHtml(titleError)}</p>` : "")
      + "</div>"
      + `<div class="po-field po-field--wide${messageError ? " po-field--invalid" : ""}"><label class="po-field-label" for="${p}-message">${escapeHtml(s.editor_notify_message)}</label>`
      + `<textarea id="${p}-message" class="po-textarea${messageError ? " po-input--invalid" : ""}" rows="2" data-threshold-id="${id}" data-notify-field="message" data-focus-key="threshold-${id}-message" aria-invalid="${messageError ? "true" : "false"}" aria-describedby="${p}-message-help${messageError ? ` ${p}-message-error` : ""}">${escapeHtml(item.message || "")}</textarea>`
      + `<p class="po-field-help" id="${p}-message-help">${escapeHtml(s.editor_notify_message_hint)}</p>`
      + (messageError ? `<p class="po-field-error" id="${p}-message-error" role="alert">${escapeHtml(messageError)}</p>` : "")
      + "</div>"
      + `<div class="po-field"><label class="po-field-label" for="${p}-icon">${escapeHtml(s.editor_notify_icon)}</label>`
      + `<input type="text" id="${p}-icon" class="po-input" data-threshold-id="${id}" data-notify-field="icon" data-focus-key="threshold-${id}-icon" value="${escapeHtml(item.icon || "")}" placeholder="mdi:..." aria-describedby="${p}-icon-help">`
      + `<p class="po-field-help" id="${p}-icon-help">${escapeHtml(s.editor_notify_icon_hint)}</p></div>`
      + `<div class="po-field"><label class="po-field-label" for="${p}-priority">${escapeHtml(s.editor_notify_priority)}</label>`
      + `<select id="${p}-priority" class="po-select" data-threshold-id="${id}" data-notify-field="priority" data-focus-key="threshold-${id}-priority" aria-describedby="${p}-priority-help">${this._priorityOptions(item.priority || "normal")}</select>`
      + `<p class="po-field-help" id="${p}-priority-help">${escapeHtml(s.editor_notify_priority_hint)}</p></div>`
      + "</div></article>";
  }

  _notificationsMarkup(lang) {
    const s = STRINGS[lang] || STRINGS.en;
    const state = this._effectiveNotifications(lang);
    const validation = this._notificationValidation(lang);
    const thresholds = state.soc_thresholds || [];
    const cards = thresholds.length
      ? `<div class="po-threshold-list" role="list">${thresholds.map((item) => `<div class="po-threshold-item" role="listitem">${this._thresholdMarkup(item, lang, validation)}</div>`).join("")}</div>`
      : `<p class="po-empty po-notify-empty">${escapeHtml(s.editor_notify_empty)}</p>`;
    return `<section class="po-editor-section po-notifications-section" data-section="notifications" aria-labelledby="po-notifications-heading">`
      + `<h3 class="po-editor-section-title" id="po-notifications-heading">${escapeHtml(s.editor_notifications_title)}</h3>`
      + `<p class="po-field-help po-section-description">${escapeHtml(s.editor_notifications_description)}</p>`
      + this._notificationEntryMarkup("outage", lang, validation)
      + this._notificationEntryMarkup("restore", lang, validation)
      + `<fieldset class="po-runtime-group po-notify-group" data-notify-card="soc">`
      + `<legend class="po-runtime-group-title">${escapeHtml(s.editor_notify_soc_title)}</legend>`
      + `<div class="po-fieldset-body"><p class="po-field-help po-group-description">${escapeHtml(s.editor_notify_soc_hint)}</p>`
      + `<p class="po-field-help po-notify-variables">${escapeHtml(s.editor_notify_variables_hint)}</p>`
      + cards
      + `<div class="po-threshold-add-row"><button type="button" class="po-btn po-btn--primary" data-action="add-threshold" data-focus-key="notify-add">${escapeHtml(s.editor_notify_add)}</button></div>`
      + "</div></fieldset></section>";
  }

  _settingsStatusMarkup() {
    if (!this._settingsStatus) return "";
    const s = STRINGS[this._language()] || STRINGS.en;
    const textKey = this._settingsStatus === "saving"
      ? "editor_settings_saving"
      : this._settingsStatus === "saved"
        ? "editor_settings_saved"
        : this._settingsStatus === "readonly"
          ? "editor_settings_readonly"
          : "editor_settings_error";
    return `<p class="po-editor-save-status" data-save-status data-state="${escapeHtml(this._settingsStatus)}" role="status">${escapeHtml(s[textKey])}</p>`;
  }

  _layoutSectionMarkup(lang) {
    const s = STRINGS[lang] || STRINGS.en;
    const layout = normalizeLayoutConfig(this._config.layout, this._config.show_history !== false);
    const hidden = new Set(layout.hidden);
    const lastIndex = layout.order.length - 1;
    const rows = layout.order.map((id, index) => {
      const label = s[LAYOUT_LABEL_KEYS[id]] || id;
      const visible = !hidden.has(id);
      const visibilityAction = visible ? s.editor_layout_hide : s.editor_layout_show;
      const visibilityLabel = `${visibilityAction}: ${label}`;
      const upLabel = `${s.editor_layout_move_up}: ${label}`;
      const downLabel = `${s.editor_layout_move_down}: ${label}`;
      const dragLabel = `${s.editor_layout_drag}: ${label}`;
      const visibilityTitle = id === "history" ? s.editor_show_history_hint : visibilityLabel;
      return `<div class="po-layout-editor-row${visible ? "" : " po-layout-editor-row--hidden"}" data-layout-row="${id}" data-layout-visible-state="${visible ? "visible" : "hidden"}" role="listitem">`
        + `<span class="po-layout-drag-handle" data-layout-drag-handle="${id}" role="img" aria-label="${escapeHtml(dragLabel)}" title="${escapeHtml(dragLabel)}" draggable="true">${mdiIcon("mdi:drag", "po-layout-drag-icon")}</span>`
        + `<span class="po-layout-editor-name" id="po-layout-name-${id}">${escapeHtml(label)}</span>`
        + `<button type="button" class="po-btn po-layout-visibility-btn" data-action="toggle-layout-visibility" data-layout-visible="${id}" data-focus-key="layout-visible-${id}" aria-label="${escapeHtml(visibilityLabel)}" title="${escapeHtml(visibilityTitle)}" data-visible="${visible ? "true" : "false"}">${escapeHtml(visibilityAction)}</button>`
        + `<button type="button" class="po-layout-move-btn" data-action="move-layout-up" data-layout-move-up="${id}" data-focus-key="layout-move-up-${id}" aria-label="${escapeHtml(upLabel)}" title="${escapeHtml(upLabel)}"${index === 0 ? ' disabled aria-disabled="true"' : ""}>${mdiIcon("mdi:arrow-up", "po-layout-move-icon")}</button>`
        + `<button type="button" class="po-layout-move-btn" data-action="move-layout-down" data-layout-move-down="${id}" data-focus-key="layout-move-down-${id}" aria-label="${escapeHtml(downLabel)}" title="${escapeHtml(downLabel)}"${index === lastIndex ? ' disabled aria-disabled="true"' : ""}>${mdiIcon("mdi:arrow-down", "po-layout-move-icon")}</button>`
        + "</div>";
    }).join("");
    return `<section class="po-editor-section po-layout-section" data-section="layout" aria-labelledby="po-layout-heading">`
      + `<h3 class="po-editor-section-title" id="po-layout-heading">${escapeHtml(s.editor_layout_title)}</h3>`
      + `<p class="po-field-help po-section-description">${escapeHtml(s.editor_layout_hint)}</p>`
      + `<div class="po-layout-editor" role="list" aria-labelledby="po-layout-heading">${rows}</div>`
      + "</section>";
  }

  _render() {
    if (!this._config) return;
    this._layoutDraggingId = "";
    this._layoutDropTarget = null;
    const lang = this._language();
    const s = STRINGS[lang] || STRINGS.en;
    const cfg = this._config;
    const focus = this._captureFocus();
    const titleValue = escapeHtml(cfg.title || "");
    const languageOptions = ["auto", "pl", "en"].map((value) => {
      const label = value === "auto" ? s.editor_language_auto : value.toUpperCase();
      return `<option value="${value}"${cfg.language === value ? " selected" : ""}>${escapeHtml(label)}</option>`;
    }).join("");
    const basic = `<section class="po-editor-section po-editor-general" data-section="general" aria-labelledby="po-editor-title">`
      + '<div class="po-fields-grid po-fields-grid--two">'
      + `<div class="po-field po-field--wide"><label class="po-field-label" for="po-base-title">${escapeHtml(s.editor_title_label)}</label>`
      + `<input type="text" id="po-base-title" class="po-input" data-key="title" data-focus-key="base-title" value="${titleValue}" placeholder="${escapeHtml(s.editor_title_placeholder)}" aria-describedby="po-base-title-help">`
      + `<p class="po-field-help" id="po-base-title-help">${escapeHtml(s.editor_title_hint)}</p></div>`
      + `<div class="po-field"><label class="po-field-label" for="po-base-language">${escapeHtml(s.editor_language)}</label>`
      + `<select id="po-base-language" class="po-select" data-key="language" data-focus-key="base-language" aria-describedby="po-base-language-help">${languageOptions}</select>`
      + `<p class="po-field-help" id="po-base-language-help">${escapeHtml(s.editor_language_hint)}</p></div>`
      + `<div class="po-field"><label class="po-field-label" for="po-base-history-limit">${escapeHtml(s.editor_history_limit)}</label>`
      + `<input type="number" id="po-base-history-limit" class="po-input" data-key="history_limit" data-focus-key="base-history-limit" min="1" max="25" step="1" value="${cfg.history_limit}" aria-describedby="po-base-history-limit-help">`
      + `<p class="po-field-help" id="po-base-history-limit-help">${escapeHtml(s.editor_history_limit_hint)}</p></div>`
      + "</div>"
      + '<div class="po-check-row">'
      + `<label class="po-field po-field--check" for="po-base-compact"><input type="checkbox" id="po-base-compact" data-key="compact" data-focus-key="base-compact"${cfg.compact ? " checked" : ""}><span class="po-check-text"><span>${escapeHtml(s.editor_compact)}</span><span class="po-field-help">${escapeHtml(s.editor_compact_hint)}</span></span></label>`
      + "</div>"
      + `<p class="po-editor-note">${escapeHtml(s.editor_note)}</p>`
      + "</section>";

    const runtimeSection = `<section class="po-editor-section po-runtime-section" data-section="runtime" aria-labelledby="po-runtime-heading">`
      + `<h3 class="po-editor-section-title" id="po-runtime-heading">${escapeHtml(s.editor_section_runtime)}</h3>`
      + `<p class="po-field-help po-section-description">${escapeHtml(s.editor_runtime_description)}</p>`
      + this._runtimeFieldsMarkup(lang)
      + "</section>";

    this.shadowRoot.innerHTML = `<style>${STYLE}</style><div class="po-editor" data-lang="${lang}">`
      + `<h2 class="po-editor-title" id="po-editor-title">${escapeHtml(s.editor_title)}</h2>`
      + this._settingsStatusMarkup()
      + basic
      + runtimeSection
      + this._notificationsMarkup(lang)
      + this._layoutSectionMarkup(lang)
      + "</div>";
    this._wireEvents(lang);
    this._rendered = true;
    this._hassPreviewSignature = this._editorHassSignature();
    this._restoreFocus(focus);
    this._schedulePreview();
  }

  _wireEvents(lang) {
    const s = STRINGS[lang] || STRINGS.en;
    for (const element of this.shadowRoot.querySelectorAll("[data-key]")) {
      element.addEventListener("change", (event) => this._onBaseChange(event));
    }
    for (const element of this.shadowRoot.querySelectorAll("[data-runtime-kind='select']")) {
      element.addEventListener("change", (event) => this._onRuntimeSelectChange(event));
    }
    for (const element of this.shadowRoot.querySelectorAll("[data-runtime-kind='number']")) {
      element.addEventListener("change", (event) => this._onRuntimeNumberChange(event));
    }
    for (const element of this.shadowRoot.querySelectorAll("[data-runtime-kind='entity-select']")) {
      element.addEventListener("change", (event) => {
        const field = event.currentTarget.dataset.runtimeField;
        this._onRuntimeEntityValue(field, event.currentTarget.value);
      });
    }
    for (const element of this.shadowRoot.querySelectorAll("ha-entity-picker[data-runtime-field]")) {
      const field = element.dataset.runtimeField;
      const labelMap = {
        grid_entity: s.editor_grid_label,
        load_entity: s.editor_load_label,
        soc_entity: s.editor_soc_label,
        capacity_entity: s.editor_capacity_entity_label,
        min_soc_entity: s.editor_min_soc_entity_label,
        max_soc_entity: s.editor_max_soc_entity_label,
      };
      const value = field === "grid_entity"
        ? this._editorGridEntity
        : (this._editorRuntime[field] || "");
      element.hass = this._hass;
      element.value = value;
      element.includeDomains = this._domainsFor(field);
      element.label = labelMap[field] || field;
      element.addEventListener("value-changed", (event) => {
        const next = event && event.detail && typeof event.detail.value === "string"
          ? event.detail.value
          : element.value;
        this._onRuntimeEntityValue(field, next);
      });
    }
    for (const element of this.shadowRoot.querySelectorAll("[data-notify-entry]")) {
      element.addEventListener("change", (event) => this._onNotificationEntryChange(event));
    }
    for (const element of this.shadowRoot.querySelectorAll("[data-notify-field][data-threshold-id]")) {
      element.addEventListener("change", (event) => this._onThresholdChange(event));
    }
    for (const element of this.shadowRoot.querySelectorAll("[data-action='add-threshold']")) {
      element.addEventListener("click", () => this._onAddThreshold());
    }
    for (const element of this.shadowRoot.querySelectorAll("[data-action='delete-threshold']")) {
      element.addEventListener("click", (event) => this._onDeleteThreshold(event));
    }
    for (const element of this.shadowRoot.querySelectorAll("[data-layout-visible]")) {
      element.addEventListener("click", (event) => this._onLayoutVisibilityToggle(event));
    }
    for (const element of this.shadowRoot.querySelectorAll("[data-layout-move-up]")) {
      element.addEventListener("click", (event) => this._onLayoutMoveClick(event, "up"));
    }
    for (const element of this.shadowRoot.querySelectorAll("[data-layout-move-down]")) {
      element.addEventListener("click", (event) => this._onLayoutMoveClick(event, "down"));
    }
    for (const element of this.shadowRoot.querySelectorAll("[data-layout-drag-handle]")) {
      element.addEventListener("dragstart", (event) => this._onLayoutDragStart(event));
      element.addEventListener("dragend", () => this._onLayoutDragEnd());
    }
    const layoutList = this.shadowRoot.querySelector(".po-layout-editor");
    if (layoutList) {
      layoutList.addEventListener("dragenter", (event) => this._onLayoutDragOver(event));
      layoutList.addEventListener("dragover", (event) => this._onLayoutDragOver(event));
      layoutList.addEventListener("dragleave", (event) => this._onLayoutDragLeave(event));
      layoutList.addEventListener("drop", (event) => this._onLayoutDrop(event));
    }
  }

  _emitConfiguration(options = {}) {
    if (!this._config) return false;
    const lang = this._language();
    if (Object.keys(this._runtimeErrors).length) return false;
    if (this._notificationsDirty && !this._notificationsValid(lang)) return false;
    const raw = Object.assign({}, this._config);
    if (options.basePatch) Object.assign(raw, options.basePatch);
    raw.grid_entity = this._editorGridEntity;
    if (this._runtimeDirty) raw.runtime = this._editorRuntime;
    if (this._notificationsDirty && this._editorNotifications) raw.notifications = this._effectiveNotifications(lang);
    let normalized;
    try {
      normalized = normalizeConfig(raw);
    } catch (error) {
      return false;
    }
    this._config = normalized;
    const exported = exportCardConfig(normalized);
    this._lastEmittedConfig = JSON.stringify(exported);
    const usedRuntime = this._runtimeDirty;
    const usedNotifications = this._notificationsDirty;
    this._runtimeDirty = false;
    this._notificationsDirty = false;
    this.dispatchEvent(new CustomEvent("config-changed", {
      detail: { config: exported },
      bubbles: true,
      composed: true,
    }));
    if (options.preview) {
      this._previewResult = null;
      this._schedulePreview();
    }
    const saveFlags = {};
    if (options.saveRuntime && usedRuntime) saveFlags.runtime = true;
    if (options.saveNotifications && usedNotifications) saveFlags.notifications = true;
    if (options.saveGrid) saveFlags.grid = true;
    if (Object.keys(saveFlags).length) this._scheduleSettingsSave(saveFlags);
    return true;
  }

  _onBaseChange(event) {
    const target = event.currentTarget;
    const key = target && target.dataset ? target.dataset.key : "";
    if (!key) return;
    let value;
    if (target.type === "checkbox") value = target.checked;
    else if (target.type === "number") value = clampInt(target.value, 1, 25, this._config.history_limit);
    else value = target.value;
    let basePatch = { [key]: value };
    if (key === "show_history" && this._config) {
      const layout = normalizeLayoutConfig(this._config.layout, this._config.show_history !== false);
      const hidden = new Set(layout.hidden);
      if (value) hidden.delete("history");
      else hidden.add("history");
      basePatch = {
        show_history: value,
        layout: { order: [...layout.order], hidden: layout.order.filter((id) => hidden.has(id)) },
      };
    }
    const emitted = this._emitConfiguration({ basePatch });
    if (!emitted) return;
    if (key === "language" || key === "title" || key === "history_limit") {
      this._rendered = false;
      this._render();
    }
  }

  _applyLayoutConfig(layout, focusKey) {
    if (!this._config) return false;
    const hiddenSet = new Set(layout.hidden || []);
    const normalized = normalizeLayoutConfig({ order: layout.order, hidden: [...hiddenSet] });
    const nextLayout = {
      order: [...normalized.order],
      hidden: normalized.order.filter((item) => hiddenSet.has(item)),
    };
    const patch = { layout: nextLayout, show_history: !hiddenSet.has("history") };
    const emitted = this._emitConfiguration({ basePatch: patch });
    if (!emitted) return false;
    this._rendered = false;
    this._render();
    if (focusKey) {
      this._restoreFocus({ key: focusKey });
      const active = this.shadowRoot && this.shadowRoot.activeElement;
      if (active && active.dataset && active.dataset.focusKey === focusKey) return true;
      if (focusKey.startsWith("layout-move-up-")) {
        this._restoreFocus({ key: focusKey.replace("layout-move-up-", "layout-move-down-") });
      } else if (focusKey.startsWith("layout-move-down-")) {
        this._restoreFocus({ key: focusKey.replace("layout-move-down-", "layout-move-up-") });
      }
    }
    return true;
  }

  _onLayoutVisibilityToggle(event) {
    if (!this._config) return;
    const target = event.currentTarget;
    const id = target && target.dataset ? target.dataset.layoutVisible : "";
    if (!LAYOUT_IDS.includes(id)) return;
    const layout = normalizeLayoutConfig(this._config.layout, this._config.show_history !== false);
    const hidden = new Set(layout.hidden);
    if (hidden.has(id)) hidden.delete(id);
    else hidden.add(id);
    const focusKey = target && target.dataset && target.dataset.focusKey
      ? target.dataset.focusKey
      : `layout-visible-${id}`;
    this._applyLayoutConfig({ order: [...layout.order], hidden: layout.order.filter((item) => hidden.has(item)) }, focusKey);
  }

  _onLayoutMoveClick(event, direction) {
    if (!this._config || (direction !== "up" && direction !== "down")) return;
    const target = event.currentTarget;
    const dataset = target && target.dataset ? target.dataset : {};
    const id = direction === "up" ? dataset.layoutMoveUp : dataset.layoutMoveDown;
    if (!LAYOUT_IDS.includes(id)) return;
    const layout = normalizeLayoutConfig(this._config.layout, this._config.show_history !== false);
    const from = layout.order.indexOf(id);
    const to = from + (direction === "up" ? -1 : 1);
    if (from < 0 || to < 0 || to >= layout.order.length) return;
    const order = moveLayoutOrderByOffset(layout.order, id, direction === "up" ? -1 : 1);
    if (JSON.stringify(order) === JSON.stringify(layout.order)) return;
    const focusKey = direction === "up" ? `layout-move-up-${id}` : `layout-move-down-${id}`;
    this._applyLayoutConfig({ order, hidden: [...layout.hidden] }, focusKey);
  }

  _layoutRowForNode(node) {
    let current = node || null;
    while (current) {
      if (typeof current.getAttribute === "function" && current.getAttribute("data-layout-row")) return current;
      current = current.parentNode || current.parentElement || null;
    }
    return null;
  }

  _layoutList() {
    return this.shadowRoot ? this.shadowRoot.querySelector(".po-layout-editor") : null;
  }

  _setLayoutRowClass(row, name, enabled) {
    if (!row || !row.classList) return;
    if (typeof row.classList.toggle === "function") row.classList.toggle(name, Boolean(enabled));
    else if (enabled && typeof row.classList.add === "function") row.classList.add(name);
    else if (!enabled && typeof row.classList.remove === "function") row.classList.remove(name);
  }

  _setLayoutDropTarget(drop) {
    const source = this._layoutDraggingId;
    this._layoutDropTarget = drop && drop.id && drop.id !== source ? drop : null;
    const list = this._layoutList();
    const rows = list && list.querySelectorAll ? [...list.querySelectorAll("[data-layout-row]")] : [];
    for (const row of rows) {
      const id = row && typeof row.getAttribute === "function" ? row.getAttribute("data-layout-row") || "" : "";
      const active = Boolean(this._layoutDropTarget && this._layoutDropTarget.id === id);
      this._setLayoutRowClass(row, "po-layout-editor-row--drop-before", active && this._layoutDropTarget.position === "before");
      this._setLayoutRowClass(row, "po-layout-editor-row--drop-after", active && this._layoutDropTarget.position === "after");
      if (active && typeof row.setAttribute === "function") row.setAttribute("data-drop-position", this._layoutDropTarget.position);
      else if (typeof row.removeAttribute === "function") row.removeAttribute("data-drop-position");
    }
  }

  _clearLayoutDrag() {
    const list = this._layoutList();
    const rows = list && list.querySelectorAll ? [...list.querySelectorAll("[data-layout-row]")] : [];
    for (const row of rows) {
      this._setLayoutRowClass(row, "po-layout-editor-row--dragging", false);
      this._setLayoutRowClass(row, "po-layout-editor-row--drop-before", false);
      this._setLayoutRowClass(row, "po-layout-editor-row--drop-after", false);
      if (typeof row.removeAttribute === "function") {
        row.removeAttribute("data-drop-position");
        row.removeAttribute("data-dragging");
      }
    }
    this._layoutDraggingId = "";
    this._layoutDropTarget = null;
  }

  _onLayoutDragStart(event) {
    const handle = event && event.currentTarget;
    const row = typeof handle !== "undefined" ? this._layoutRowForNode(handle) : null;
    const id = row && typeof row.getAttribute === "function" ? row.getAttribute("data-layout-row") || "" : "";
    if (!LAYOUT_IDS.includes(id)) {
      if (event && typeof event.preventDefault === "function") event.preventDefault();
      return;
    }
    this._layoutDraggingId = id;
    this._layoutDropTarget = null;
    if (event && event.dataTransfer) {
      try {
        event.dataTransfer.effectAllowed = "move";
        event.dataTransfer.setData("text/plain", id);
      } catch (error) {
        /* drag data is optional for pointer-based reordering */
      }
    }
    this._setLayoutRowClass(row, "po-layout-editor-row--dragging", true);
    if (typeof row.setAttribute === "function") row.setAttribute("data-dragging", "true");
  }

  _layoutDropForEvent(event) {
    const list = this._layoutList();
    if (!list || !event) return null;
    const source = this._layoutDraggingId;
    const targetRow = this._layoutRowForNode(event.target);
    const rows = list.querySelectorAll ? [...list.querySelectorAll("[data-layout-row]")] : [];
    let row = targetRow && rows.includes(targetRow) ? targetRow : null;
    const clientY = typeof event.clientY === "number" ? event.clientY : null;
    if (!row && clientY !== null) {
      for (const candidate of rows) {
        const rect = typeof candidate.getBoundingClientRect === "function" ? candidate.getBoundingClientRect() : null;
        if (rect && clientY >= rect.top && clientY <= rect.bottom) {
          row = candidate;
          break;
        }
      }
    }
    if (row) {
      const id = typeof row.getAttribute === "function" ? row.getAttribute("data-layout-row") || "" : "";
      if (!LAYOUT_IDS.includes(id) || id === source) return null;
      const rect = typeof row.getBoundingClientRect === "function" ? row.getBoundingClientRect() : null;
      const position = rect && clientY !== null && clientY >= rect.top + rect.height / 2 ? "after" : "before";
      return { id, position };
    }
    if (rows.length && clientY !== null) {
      const firstRect = typeof rows[0].getBoundingClientRect === "function" ? rows[0].getBoundingClientRect() : null;
      if (firstRect && clientY < firstRect.top) {
        const firstId = typeof rows[0].getAttribute === "function" ? rows[0].getAttribute("data-layout-row") || "" : "";
        if (firstId && firstId !== source) return { id: firstId, position: "before" };
      }
    }
    return { id: "", position: "end" };
  }

  _onLayoutDragOver(event) {
    if (!this._layoutDraggingId || !event) return;
    if (typeof event.preventDefault === "function") event.preventDefault();
    if (event.dataTransfer) {
      try { event.dataTransfer.dropEffect = "move"; } catch (error) {}
    }
    this._setLayoutDropTarget(this._layoutDropForEvent(event));
  }

  _onLayoutDragLeave(event) {
    if (!this._layoutDraggingId || !event) return;
    const list = this._layoutList();
    const related = event.relatedTarget;
    if (list && related && typeof list.contains === "function" && list.contains(related)) return;
    if (related && list && typeof list.contains === "function" && !list.contains(related)) this._setLayoutDropTarget(null);
  }

  _onLayoutDrop(event) {
    if (!this._layoutDraggingId || !event) return;
    if (typeof event.preventDefault === "function") event.preventDefault();
    const source = this._layoutDraggingId;
    const drop = this._layoutDropForEvent(event);
    this._clearLayoutDrag();
    if (!drop || !LAYOUT_IDS.includes(source)) return;
    const layout = normalizeLayoutConfig(this._config.layout, this._config.show_history !== false);
    const order = reorderLayoutOrderByDrop(layout.order, source, drop.id, drop.position);
    if (JSON.stringify(order) === JSON.stringify(layout.order)) return;
    this._applyLayoutConfig({ order, hidden: [...layout.hidden] }, null);
  }

  _onLayoutDragEnd() {
    this._clearLayoutDrag();
  }

  _onChange(event) {
    return this._onBaseChange(event);
  }

  _onRuntimeSelectChange(event) {
    if (!this._config || !this._editorRuntime) return;
    const target = event.currentTarget;
    const field = target && target.dataset ? target.dataset.runtimeField : "";
    const value = target && typeof target.value === "string" ? target.value : "";
    if (!field) return;
    const allowed = {
      capacity_source: ["manual", "entity"],
      min_soc_source: ["manual", "entity"],
      max_soc_source: ["manual", "entity"],
      capacity_unit: ["kWh", "Wh"],
    };
    if (!allowed[field] || !allowed[field].includes(value)) return;
    const next = Object.assign({}, this._editorRuntime);
    next[field] = value;
    this._editorRuntime = next;
    this._runtimeDirty = true;
    if (field === "capacity_source") {
      delete this._runtimeErrors.capacity_value;
      delete this._runtimeErrors.capacity_entity;
      delete this._draftRuntimeValues.capacity_value;
    } else if (field === "min_soc_source") {
      delete this._runtimeErrors.min_soc;
      delete this._runtimeErrors.max_soc;
      delete this._draftRuntimeValues.min_soc;
    } else if (field === "max_soc_source") {
      delete this._runtimeErrors.max_soc;
      delete this._draftRuntimeValues.max_soc;
    }
    if (field === "capacity_unit") {
      this._emitConfiguration({ preview: true, saveRuntime: true });
      this._updateDynamicSlots(this._language());
      return;
    }
    this._rendered = false;
    this._render();
    this._emitConfiguration({ preview: true, saveRuntime: true });
  }

  _onRuntimeEntityValue(field, rawValue) {
    if (!this._config || !this._editorRuntime) return;
    const value = typeof rawValue === "string" ? rawValue.trim() : "";
    if (field === "grid_entity") {
      this._editorGridEntity = value;
      this._gridDirty = true;
      this._emitConfiguration({ preview: true, saveGrid: true });
      this._updateDynamicSlots(this._language());
      return;
    }
    const next = Object.assign({}, this._editorRuntime);
    if (value) next[field] = value;
    else delete next[field];
    this._editorRuntime = next;
    this._runtimeDirty = true;
    if (field === "capacity_entity" || field === "min_soc_entity" || field === "max_soc_entity") {
      delete this._runtimeErrors[field];
    }
    this._emitConfiguration({ preview: true, saveRuntime: true });
    this._updateDynamicSlots(this._language());
  }

  _onRuntimeNumberChange(event) {
    if (!this._config || !this._editorRuntime) return;
    const target = event.currentTarget;
    const field = target && target.dataset ? target.dataset.runtimeField : "";
    const s = STRINGS[this._language()] || STRINGS.en;
    const rules = {
      capacity_value: { min: 0, exclusiveMin: true, max: Infinity },
      min_soc: { min: 0, max: 100 },
      max_soc: { min: 0, max: 100 },
    };
    const rule = rules[field];
    if (!rule) return;
    const raw = target.value === null || target.value === undefined ? "" : String(target.value).trim();
    const value = raw === "" ? NaN : Number(raw);
    if (!Number.isFinite(value) || value < rule.min || value > rule.max || (rule.exclusiveMin && value <= rule.min)) {
      this._draftRuntimeValues[field] = raw;
      this._runtimeErrors[field] = s.editor_invalid_number;
      this._rendered = false;
      this._render();
      return;
    }
    delete this._draftRuntimeValues[field];
    delete this._runtimeErrors[field];
    const next = Object.assign({}, this._editorRuntime);
    next[field] = value;
    this._editorRuntime = next;
    this._runtimeDirty = true;
    if (field === "min_soc" || field === "max_soc") {
      const min = numberOrNull(next.min_soc);
      const max = numberOrNull(next.max_soc);
      if (min !== null && max !== null && min >= max) {
        this._runtimeErrors.max_soc = s.editor_invalid_soc_range;
        this._previewResult = null;
        this._rendered = false;
        this._render();
        return;
      }
      delete this._runtimeErrors.max_soc;
    }
    this._rendered = false;
    this._render();
    this._emitConfiguration({ preview: true, saveRuntime: true });
  }

  _onNotificationEntryChange(event) {
    const target = event.currentTarget;
    const lang = this._language();
    this._ensureEditorNotifications(lang);
    const state = this._editorNotifications;
    const kind = target.dataset.notifyEntry;
    const field = target.dataset.notifyField;
    if (!state || !state[kind] || !field) return;
    state[kind][field] = target.type === "checkbox" ? target.checked : target.value;
    this._notificationsDirty = true;
    this._rendered = false;
    this._render();
    this._emitConfiguration({ saveNotifications: true });
  }

  _onThresholdChange(event) {
    const target = event.currentTarget;
    const lang = this._language();
    const s = STRINGS[lang] || STRINGS.en;
    this._ensureEditorNotifications(lang);
    const state = this._editorNotifications;
    const id = target.dataset.thresholdId;
    const field = target.dataset.notifyField;
    if (!state || !id || !field) return;
    const item = (state.soc_thresholds || []).find((entry) => entry.id === id);
    if (!item) return;
    const draftKey = `${id}:soc`;
    if (field === "enabled") {
      item.enabled = target.checked;
    } else if (field === "soc") {
      const raw = String(target.value === null || target.value === undefined ? "" : target.value).trim();
      const parsed = raw === "" ? NaN : Number(raw);
      if (!Number.isFinite(parsed) || parsed < 0 || parsed > 100) {
        this._draftNotificationValues[draftKey] = target.value;
      } else {
        const duplicate = (state.soc_thresholds || []).some((other) => other.id !== id && numberOrNull(other.soc) === parsed);
        if (duplicate) {
          this._draftNotificationValues[draftKey] = target.value;
        } else {
          delete this._draftNotificationValues[draftKey];
          item.soc = parsed;
          state.soc_thresholds.sort((a, b) => b.soc - a.soc || a.id.localeCompare(b.id));
        }
      }
    } else {
      item[field] = target.type === "checkbox" ? target.checked : target.value;
    }
    this._notificationsDirty = true;
    const emitted = this._emitConfiguration({ saveNotifications: true });
    this._rendered = false;
    this._render();
    if (!emitted) {
      // Validation errors remain visible; runtime/config stays on last valid data.
    } else if (field === "soc") {
      this._restoreFocus({ key: `threshold-${id}-soc` });
    }
  }

  _syncNotificationInputsFromDom(lang) {
    if (!this._editorNotifications) return;
    const state = this._effectiveNotifications(lang);
    for (const element of this.shadowRoot.querySelectorAll("[data-notify-entry][data-notify-field]")) {
      const kind = element.dataset.notifyEntry;
      const field = element.dataset.notifyField;
      if (!state[kind] || !field) continue;
      state[kind][field] = element.type === "checkbox" ? element.checked : element.value;
    }
    for (const element of this.shadowRoot.querySelectorAll("[data-threshold-id][data-notify-field]")) {
      const id = element.dataset.thresholdId;
      const field = element.dataset.notifyField;
      const item = (state.soc_thresholds || []).find((entry) => entry.id === id);
      if (!item || !field) continue;
      if (field === "enabled") {
        item.enabled = element.checked;
      } else if (field === "soc") {
        const raw = String(element.value === null || element.value === undefined ? "" : element.value).trim();
        const parsed = raw === "" ? NaN : Number(raw);
        const draftKey = `${id}:soc`;
        if (Number.isFinite(parsed) && parsed >= 0 && parsed <= 100) {
          item.soc = parsed;
          delete this._draftNotificationValues[draftKey];
        } else {
          this._draftNotificationValues[draftKey] = element.value;
        }
      } else {
        item[field] = element.type === "checkbox" ? element.checked : element.value;
      }
    }
    state.soc_thresholds.sort((a, b) => b.soc - a.soc || a.id.localeCompare(b.id));
    this._editorNotifications = state;
  }

  _onAddThreshold() {
    const lang = this._language();
    this._ensureEditorNotifications(lang);
    this._syncNotificationInputsFromDom(lang);
    const state = this._editorNotifications;
    const item = newSocNotification(lang, state.soc_thresholds || []);
    state.soc_thresholds = (state.soc_thresholds || []).concat([item]);
    state.soc_thresholds.sort((a, b) => b.soc - a.soc || a.id.localeCompare(b.id));
    this._notificationsDirty = true;
    this._emitConfiguration({ saveNotifications: true });
    this._rendered = false;
    this._render();
    this._restoreFocus({ key: `threshold-${item.id}-soc` });
  }

  _onDeleteThreshold(event) {
    const target = event.currentTarget;
    const id = target && target.dataset ? target.dataset.thresholdId : "";
    if (!id) return;
    const lang = this._language();
    this._syncNotificationInputsFromDom(lang);
    const state = this._editorNotifications;
    if (!state) return;
    state.soc_thresholds = (state.soc_thresholds || []).filter((item) => item.id !== id);
    for (const key of Object.keys(this._draftNotificationValues)) {
      if (key.startsWith(`${id}:`)) delete this._draftNotificationValues[key];
    }
    this._notificationsDirty = true;
    this._emitConfiguration({ saveNotifications: true });
    this._rendered = false;
    this._render();
    this._restoreFocus({ key: "notify-add" });
  }

  _schedulePreview() {
    if (this._previewTimer !== null) {
      clearTimeout(this._previewTimer);
      this._previewTimer = null;
    }
    if (!this._config || !this._hass || typeof this._hass.callWS !== "function" || typeof setTimeout !== "function") return;
    const seq = ++this._previewSeq;
    this._previewTimer = setTimeout(() => {
      this._previewTimer = null;
      if (seq !== this._previewSeq || !this._config || !this._hass) return;
      this._requestPreview(seq);
    }, 120);
  }

  _requestPreview(seq) {
    if (typeof this._hass.callWS !== "function") return;
    let promise;
    try {
      promise = this._hass.callWS(runtimeRequestPayload(this._editorRuntime));
    } catch (error) {
      return;
    }
    Promise.resolve(promise).then((result) => {
      if (seq !== this._previewSeq || !this._config) return;
      this._previewResult = result && typeof result === "object" ? result : null;
      this._updateDynamicSlots(this._language());
    }, () => {
      if (seq !== this._previewSeq || !this._config) return;
      this._previewResult = null;
      this._updateDynamicSlots(this._language());
    });
  }

  _scheduleSettingsSave(flags) {
    Object.assign(this._pendingSaveFlags, flags);
    if (this._settingsSaveTimer !== null) {
      clearTimeout(this._settingsSaveTimer);
      this._settingsSaveTimer = null;
    }
    if (!this._hass || typeof this._hass.callWS !== "function" || typeof setTimeout !== "function") return;
    const seq = ++this._settingsSaveSeq;
    this._settingsSaveTimer = setTimeout(() => {
      this._settingsSaveTimer = null;
      if (seq !== this._settingsSaveSeq) return;
      this._saveBackendSettings(seq);
    }, 300);
  }

  _saveBackendSettings(seq) {
    const flags = this._pendingSaveFlags;
    this._pendingSaveFlags = {};
    if (!this._config || !this._hass || typeof this._hass.callWS !== "function") return;
    const lang = this._language();
    const payload = { type: SETTINGS_SAVE_WS_TYPE };
    if (flags.runtime) payload.runtime = Object.assign({}, this._editorRuntime);
    if (flags.notifications) payload.notifications = this._effectiveNotifications(lang);
    if (flags.grid && this._editorGridEntity) payload.grid_entity = this._editorGridEntity;
    if (Object.keys(payload).length === 1) return;
    this._settingsStatus = "saving";
    this._updateSettingsStatus();
    let promise;
    try {
      promise = this._hass.callWS(payload);
    } catch (error) {
      this._settingsStatus = "error";
      this._updateSettingsStatus();
      return;
    }
    Promise.resolve(promise).then(() => {
      if (seq !== this._settingsSaveSeq) return;
      this._settingsStatus = "saved";
      this._updateSettingsStatus();
    }, (error) => {
      if (seq !== this._settingsSaveSeq) return;
      this._settingsStatus = error && error.code === "unauthorized" ? "readonly" : "error";
      this._updateSettingsStatus();
    });
  }

  _updateSettingsStatus() {
    if (!this.shadowRoot) return;
    const host = this.shadowRoot.querySelector(".po-editor");
    if (!host || typeof host.querySelector !== "function") return;
    let status = host.querySelector("[data-save-status]");
    if (!this._settingsStatus) {
      if (status && typeof status.remove === "function") status.remove();
      return;
    }
    if (!status) {
      if (typeof document === "undefined" || !document || typeof document.createElement !== "function") return;
      status = document.createElement("p");
      status.className = "po-editor-save-status";
      status.dataset.saveStatus = "";
      status.setAttribute("role", "status");
      const title = host.querySelector(".po-editor-title");
      if (title && title.parentNode) title.parentNode.insertBefore(status, title.nextSibling);
      else host.insertBefore(status, host.firstChild);
    }
    const lang = this._language();
    const s = STRINGS[lang] || STRINGS.en;
    const textKey = this._settingsStatus === "saving"
      ? "editor_settings_saving"
      : this._settingsStatus === "saved"
        ? "editor_settings_saved"
        : this._settingsStatus === "readonly"
          ? "editor_settings_readonly"
          : "editor_settings_error";
    status.dataset.state = this._settingsStatus;
    status.textContent = s[textKey];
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
  RUNTIME_SCHEMA_VERSION,
  RUNTIME_WS_TYPE,
  SETTINGS_GET_WS_TYPE,
  SETTINGS_SAVE_WS_TYPE,
  RUNTIME_STRING_FIELDS,
  RUNTIME_NUMBER_FIELDS,
  RUNTIME_ENTITY_FIELDS,
  RUNTIME_ENTITY_DOMAINS,
  RUNTIME_DEFAULT_MIN_SOC,
  RUNTIME_DEFAULT_MAX_SOC,
  NOTIFICATION_PRIORITIES,
  formatKwh,
  formatLocalizedNumber,
  runtimeModeFor,
  runtimeSourceLabel,
  mdiIcon,
  normalizeLanguage,
  resolveLanguage,
  t,
  escapeHtml,
  clampInt,
  LAYOUT_IDS,
  defaultLayoutConfig,
  normalizeLayoutConfig,
  reorderLayoutOrder,
  normalizeConfig,
  normalizeInstanceId,
  generateInstanceId,
  historyStateStorageKey,
  historyAliasStorageKey,
  readPersistedHistoryExpanded,
  writePersistedHistoryExpanded,
  runtimeStateStorageKey,
  readPersistedRuntimeExpanded,
  writePersistedRuntimeExpanded,
  moveLayoutOrderByOffset,
  reorderLayoutOrderByDrop,
  clampPercent,
  AVAILABILITY_RING_RADII,
  AVAILABILITY_RING_STROKE_WIDTH,
  ROLLING_AVERAGE_WINDOW,
  AVERAGE_CHART_MIN_POINTS,
  computeRollingAverageSeries,
  rollingAverageChartGeometry,
  rollingAverageDialogChartGeometry,
  buildAverageDialogModel,
  renderAverageDialogMarkup,
  renderAvailabilityMarkup,
  renderRuntimeTileMarkup,
  defaultRuntimeConfig,
  normalizeRuntimeConfig,
  defaultNotificationConfig,
  newSocNotification,
  normalizeNotificationConfig,
  exportCardConfig,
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
