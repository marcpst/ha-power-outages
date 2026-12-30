/* Power Outages Card — dedicated read-only Lovelace card for the Power Outages integration.
 * Visual layer follows Halcyon tokens when a theme provides them and keeps complete
 * Home Assistant / local fallbacks. No runtime dependencies, network calls or service calls. */
const CARD_VERSION = "1.1.0";
const CARD_TYPE = "power-outages-card";
const EDITOR_TYPE = "power-outages-card-editor";
const STYLE = `/* Power Outages Card — semantic visual layer for Halcyon and plain Home Assistant themes.
 * Each role follows the same hierarchy: real Halcyon token, standard Home Assistant token,
 * then a local/Canvas fallback. No JavaScript theme detection and no theme files are needed. */
:host {
  /* Native type primitives: Home Assistant first, local fallback last. */
  --po-font-base: var(--ha-font-family-body, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif);
  --po-font-heading-base: var(--ha-font-family-heading, var(--po-font-base));
  --po-fs-xs: var(--ha-font-size-xs, 10px);
  --po-fs-s: var(--ha-font-size-s, 12px);
  --po-fs-m: var(--ha-font-size-m, 14px);
  --po-fs-l: var(--ha-font-size-l, 16px);
  --po-fs-xl: var(--ha-font-size-xl, 20px);
  --po-lh-condensed: var(--ha-line-height-condensed, 1.2);
  --po-lh-normal: var(--ha-line-height-normal, 1.5);

  /* Typography roles: Halcyon font/shape/weight tokens -> Home Assistant -> local. */
  --po-font-role: var(--halcyon-font, var(--po-font-base));
  --po-font-heading-role: var(--halcyon-font-display, var(--po-font-heading-base));
  --po-font-number-role: var(--halcyon-number-font, var(--halcyon-num-font, var(--po-font-heading-base)));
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
  --po-on: var(--halcyon-on, var(--state-active-color, var(--primary-color, var(--po-accent))));
  --po-on-ink: var(--halcyon-on-ink, var(--halcyon-ink, var(--text-primary-color, var(--po-ink))));
  --po-active-gradient: var(--hx-g, none);
  --po-active-shadow: var(--halcyon-on-shadow, none);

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
  --po-meter-track: var(--po-surface-well);

  /* Shape, depth and density. */
  --po-radius-card: var(--ha-card-border-radius, calc(22px * var(--halcyon-round, 1)));
  --po-radius-tile: calc(20px * var(--halcyon-round, 1));
  --po-radius-control: calc(12px * var(--halcyon-round, 1));
  --po-radius-pill: calc(var(--halcyon-pill, 999px) * var(--halcyon-round, 1));
  --po-radius-badge: var(--ha-badge-border-radius, var(--po-radius-pill));
  --po-border-width: var(--halcyon-line-width, var(--ha-card-border-width, 1px));
  --po-card-shadow: var(--halcyon-card-shadow, var(--ha-card-box-shadow, none));
  --po-tile-shadow: var(--halcyon-tile-shadow, none);
  --po-well-shadow: var(--halcyon-well-shadow, none);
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
  gap: calc(var(--po-gap) * 1.1);
  padding: var(--po-pad);
  min-width: 0;
}

.po-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: calc(var(--po-gap) * 1.1);
  align-items: start;
  min-width: 0;
}
.po-col {
  display: flex;
  flex-direction: column;
  gap: calc(var(--po-gap) * 1.1);
  min-width: 0;
  container-type: inline-size;
  container-name: po-col;
}
@container po-card (min-width: 760px) {
  .po-layout {
    grid-template-columns: minmax(0, 0.86fr) minmax(0, 1.14fr);
    gap: var(--po-gap);
  }
}

/* Header */
.po-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  min-width: 0;
}
.po-head-main {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}
.po-head-text { min-width: 0; }
.po-brand {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 auto;
  width: 36px;
  height: 36px;
  border-radius: var(--po-radius-control);
  color: var(--po-accent-ink);
  background-color: color-mix(in srgb, var(--po-accent) 14%, transparent);
  background-image: var(--po-active-gradient);
  box-shadow: var(--po-active-shadow);
}
.po-brand svg { width: 20px; height: 20px; }
.po-title {
  margin: 0;
  font-family: var(--po-font-heading-role);
  font-size: var(--ha-font-size-xl, 20px);
  font-weight: var(--po-fw-title);
  letter-spacing: var(--po-letter-title);
  line-height: 1.2;
  color: var(--po-ink-strong);
  overflow-wrap: anywhere;
}
.po-subtitle {
  margin: 2px 0 0;
  color: var(--po-ink-muted);
  font-size: var(--ha-font-size-s, 12px);
}
.po-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex: 0 0 auto;
  padding: 5px 10px;
  border-radius: var(--po-radius-pill);
  border: 1px solid color-mix(in srgb, currentColor 26%, transparent);
  background: color-mix(in srgb, currentColor 11%, transparent);
  font-family: var(--po-label-font);
  font-size: var(--ha-font-size-s, 12px);
  font-weight: var(--po-fw-semibold);
  letter-spacing: var(--po-letter-label);
  text-transform: var(--po-label-case);
  white-space: nowrap;
  box-shadow: var(--po-tile-shadow);
}
.po-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: currentColor;
  box-shadow: 0 0 0 3px color-mix(in srgb, currentColor 22%, transparent);
}
.po-tone-grid { color: var(--po-tone-grid-text); }
.po-tone-battery { color: var(--po-tone-battery-text); }
.po-tone-outage { color: var(--po-tone-outage-text); }
.po-tone-ok { color: var(--po-tone-ok-text); }
.po-tone-neutral { color: var(--po-tone-neutral-text); }
.po-tone-grid .po-dot { background: var(--po-tone-grid); }
.po-tone-battery .po-dot { background: var(--po-tone-battery); }
.po-tone-outage .po-dot { background: var(--po-tone-outage); }
.po-tone-ok .po-dot { background: var(--po-tone-ok); }
.po-tone-neutral .po-dot { background: var(--po-tone-neutral); }

/* Hero tiles */
.po-hero {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--po-gap);
}
.po-tile {
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-width: 0;
  padding: calc(var(--po-pad) * 0.85);
  border-radius: var(--po-radius-tile);
  border: 1px solid var(--po-line-soft);
  background: var(--po-surface-tile);
  box-shadow: var(--po-tile-shadow);
}
.po-tile--live {
  border-color: color-mix(in srgb, var(--po-tone-outage) 38%, var(--po-line-soft));
  background: color-mix(in srgb, var(--po-tone-outage) 6%, var(--po-surface-tile));
}
.po-tile-label {
  color: var(--po-ink-secondary);
  font-family: var(--po-label-font);
  font-size: var(--ha-font-size-s, 12px);
  font-weight: var(--po-fw-medium);
  letter-spacing: var(--po-letter-label);
  text-transform: var(--po-label-case);
}
.po-tile-value {
  display: flex;
  align-items: center;
  gap: 8px;
  font-family: var(--po-font-heading-role);
  font-size: clamp(20px, 1.1cqw + 15px, 26px);
  font-weight: var(--po-fw-title);
  letter-spacing: var(--po-letter-title);
  line-height: 1.15;
  overflow-wrap: anywhere;
}
.po-tile-value > span { min-width: 0; }
.po-tile-icon { width: 22px; height: 22px; flex: 0 0 auto; }
.po-tile-sub {
  color: var(--po-ink-secondary);
  font-size: var(--ha-font-size-s, 12px);
}

/* Secondary status strip: grid availability and backup power */
.po-status-strip {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--po-gap);
}
.po-status-chip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-width: 0;
  padding: 8px calc(var(--po-pad) * 0.7);
  border-radius: var(--po-radius-control);
  border: 1px solid var(--po-line-soft);
  background: var(--po-surface-tile);
  box-shadow: var(--po-tile-shadow);
}
.po-chip-label {
  color: var(--po-ink-muted);
  font-size: var(--ha-font-size-s, 12px);
  overflow-wrap: anywhere;
}
.po-chip-value {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: var(--ha-font-size-s, 12px);
  font-weight: var(--po-fw-semibold);
  text-align: right;
  overflow-wrap: anywhere;
}
.po-chip-value .po-dot { flex: 0 0 auto; width: 6px; height: 6px; }

/* Sections */
.po-section {
  display: flex;
  flex-direction: column;
  gap: calc(var(--po-gap) * 0.65);
  min-width: 0;
}
.po-section-title {
  margin: 0;
  color: var(--po-ink-muted);
  font-family: var(--po-label-font);
  font-size: var(--ha-font-size-xs, 11px);
  font-weight: var(--po-fw-semibold);
  letter-spacing: var(--po-letter-label);
  text-transform: var(--po-label-case);
}
.po-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--po-gap);
}
.po-stat {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
  padding: calc(var(--po-pad) * 0.75) calc(var(--po-pad) * 0.8);
  border-radius: var(--po-radius-tile);
  border: 1px solid var(--po-line-soft);
  background: var(--po-surface-tile);
  box-shadow: var(--po-tile-shadow);
}
.po-stat-label {
  color: var(--po-ink-muted);
  font-size: var(--ha-font-size-s, 12px);
  overflow-wrap: anywhere;
}
.po-stat-value {
  color: var(--po-ink-strong);
  font-weight: var(--po-fw-semibold);
  line-height: 1.25;
  overflow-wrap: anywhere;
}
.po-stat-value--datetime {
  font-family: var(--po-font-heading-role);
  font-size: var(--ha-font-size-l, 16px);
  font-variant-numeric: tabular-nums;
  letter-spacing: var(--po-letter-number);
}
.po-stat-value--duration {
  font-family: var(--po-font-heading-role);
  font-size: var(--ha-font-size-l, 16px);
  letter-spacing: var(--po-letter-title);
}
.po-stat-value--number {
  font-family: var(--po-font-number-role);
  font-size: var(--ha-font-size-xl, 20px);
  font-weight: var(--po-fw-number);
  font-variant-numeric: tabular-nums;
  letter-spacing: var(--po-letter-number);
}
.po-stat-value--empty { color: var(--po-ink-muted); }
.po-stat-sub {
  color: var(--po-ink-secondary);
  font-size: var(--ha-font-size-s, 12px);
  overflow-wrap: anywhere;
}

/* Availability */
.po-periods {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--po-gap);
}
.po-period {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  padding: calc(var(--po-pad) * 0.75) calc(var(--po-pad) * 0.8);
  border-radius: var(--po-radius-tile);
  border: 1px solid var(--po-line-soft);
  background: var(--po-surface-tile);
  box-shadow: var(--po-tile-shadow);
}
.po-period-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 6px;
  color: var(--po-ink-muted);
  font-size: var(--ha-font-size-s, 12px);
  font-weight: var(--po-fw-medium);
}
.po-period-caption {
  color: var(--po-ink-muted);
  font-size: var(--ha-font-size-xs, 11px);
  font-weight: var(--po-fw-body);
  white-space: nowrap;
}
.po-period-pct {
  color: var(--po-ink-strong);
  font-family: var(--po-font-number-role);
  font-size: clamp(22px, 1.4cqw + 16px, 28px);
  font-weight: var(--po-fw-number);
  font-variant-numeric: tabular-nums;
  letter-spacing: var(--po-letter-number);
  line-height: 1.1;
  white-space: nowrap;
}
.po-period-pct--empty { color: var(--po-ink-muted); }
.po-meter {
  display: block;
  height: 6px;
  border-radius: 999px;
  background: var(--po-meter-track);
  overflow: hidden;
  box-shadow: var(--po-well-shadow);
}
.po-meter-fill {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--po-tone-ok);
  transition: width 240ms ease;
}
.po-meter-fill--warn { background: var(--po-tone-battery); }
.po-meter-fill--bad { background: var(--po-tone-outage); }
.po-meter-fill--neutral { background: var(--po-tone-neutral); }
.po-meter--empty .po-meter-fill { opacity: 0; }
.po-period-sub {
  color: var(--po-ink-secondary);
  font-size: var(--ha-font-size-s, 12px);
  overflow-wrap: anywhere;
}
.po-notes {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin: 0;
  padding: 8px 10px;
  list-style: none;
  border-radius: var(--po-radius-control);
  border: 1px solid color-mix(in srgb, var(--po-tone-battery) 26%, transparent);
  background: color-mix(in srgb, var(--po-tone-battery) 9%, transparent);
  color: var(--po-ink-secondary);
  font-size: var(--ha-font-size-s, 12px);
}
.po-notes li { display: flex; align-items: flex-start; gap: 6px; }
.po-note-icon { width: 15px; height: 15px; flex: 0 0 auto; margin-top: 1px; color: var(--po-tone-battery-text); }

/* History */
.po-table {
  display: flex;
  flex-direction: column;
  min-width: 0;
  border-radius: var(--po-radius-tile);
  border: 1px solid var(--po-line-soft);
  background: var(--po-surface-tile);
  box-shadow: var(--po-tile-shadow);
  overflow: hidden;
}
.po-row {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(0, 1.35fr) minmax(0, 0.9fr) auto;
  gap: 10px;
  align-items: center;
  padding: 9px calc(var(--po-pad) * 0.75);
  font-size: var(--ha-font-size-s, 12px);
  min-width: 0;
}
.po-row + .po-row { border-top: 1px solid var(--po-line-soft); }
.po-row--head {
  color: var(--po-ink-secondary);
  background: color-mix(in srgb, var(--po-hi) 4%, transparent);
  font-family: var(--po-label-font);
  font-size: var(--ha-font-size-xs, 11px);
  font-weight: var(--po-fw-semibold);
  letter-spacing: var(--po-letter-label);
  text-transform: var(--po-label-case);
}
.po-cell { min-width: 0; overflow-wrap: anywhere; }
.po-cell--start, .po-cell--end {
  color: var(--po-ink-secondary);
  font-variant-numeric: tabular-nums;
}
.po-cell--duration {
  color: var(--po-ink-strong);
  font-variant-numeric: tabular-nums;
  font-weight: var(--po-fw-medium);
  white-space: nowrap;
}
.po-cell--status { text-align: right; }
.po-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 8px;
  border-radius: var(--po-radius-badge);
  border: 1px solid color-mix(in srgb, currentColor 24%, transparent);
  background: color-mix(in srgb, currentColor 11%, transparent);
  font-size: var(--ha-font-size-xs, 11px);
  font-weight: var(--po-fw-semibold);
  white-space: nowrap;
}
.po-badge--ongoing { color: var(--po-tone-outage-text); }
.po-badge--finished { color: var(--po-tone-neutral-text); }
.po-badge-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
}
.po-badge--ongoing .po-badge-dot { background: var(--po-tone-outage); }
.po-table--empty { background: transparent; border-style: dashed; box-shadow: none; }
.po-empty {
  margin: 0;
  padding: 14px;
  text-align: center;
  color: var(--po-ink-muted);
  font-size: var(--ha-font-size-s, 12px);
}
.po-more {
  margin: 0;
  color: var(--po-ink-muted);
  font-size: var(--ha-font-size-s, 12px);
  text-align: right;
}

/* Empty integration state */
.po-unavailable {
  align-items: center;
  text-align: center;
  gap: 8px;
  padding: calc(var(--po-pad) * 1.6) var(--po-pad);
}
.po-empty-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  border-radius: var(--po-radius-control);
  color: var(--po-ink-faint);
  background: var(--po-surface-tile);
}
.po-empty-icon svg { width: 24px; height: 24px; }
.po-empty-title { margin: 4px 0 0; color: var(--po-ink-strong); font-weight: var(--po-fw-semibold); }
.po-empty-hint { margin: 0; color: var(--po-ink-muted); font-size: var(--ha-font-size-s, 12px); max-width: 46ch; }

/* Compact configuration */
.po-card--compact .po-shell {
  padding: calc(var(--po-pad) * 0.75);
  gap: calc(var(--po-gap) * 0.85);
}
.po-card--compact .po-layout,
.po-card--compact .po-col {
  gap: calc(var(--po-gap) * 0.85);
}
.po-card--compact .po-tile,
.po-card--compact .po-stat,
.po-card--compact .po-period {
  padding: calc(var(--po-pad) * 0.6) calc(var(--po-pad) * 0.65);
}
.po-card--compact .po-status-chip { padding: 6px calc(var(--po-pad) * 0.65); }
.po-card--compact .po-title { font-size: var(--ha-font-size-l, 16px); }
.po-card--compact .po-section { gap: calc(var(--po-gap) * 0.5); }
.po-card--compact .po-row { padding: 7px calc(var(--po-pad) * 0.65); }

/* Theme-driven hover feedback for read-only surfaces. */
@media (hover: hover) {
  .po-tile:hover,
  .po-stat:hover,
  .po-period:hover,
  .po-status-chip:hover { background-color: var(--po-surface-raised); }
  .po-tile--live:hover {
    background-color: color-mix(in srgb, var(--po-tone-outage) 6%, var(--po-surface-raised));
  }
  .po-row:not(.po-row--head):hover {
    background-color: color-mix(in srgb, var(--po-hi) 5%, var(--po-surface-raised));
  }
  .po-field input:hover,
  .po-field select:hover { border-color: var(--po-accent-hover); }
}

/* Local responsive layout driven by the card's own width and by each column. */
@container po-card (max-width: 420px) {
  .po-shell { gap: var(--po-gap); }
  .po-head { flex-wrap: wrap; }
}
@container po-col (max-width: 560px) {
  .po-stats { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .po-stat--last { grid-column: 1 / -1; }
  .po-periods { gap: calc(var(--po-gap) * 0.75); }
  .po-period { padding: calc(var(--po-pad) * 0.65); }
  .po-period-caption { display: none; }
  .po-row--head { display: none; }
  .po-row {
    grid-template-columns: minmax(0, 1fr) auto;
    grid-template-areas:
      "start start"
      "end duration"
      "status status";
    gap: 3px 10px;
    padding: 10px calc(var(--po-pad) * 0.75);
    align-items: baseline;
  }
  .po-cell--start { grid-area: start; }
  .po-cell--end { grid-area: end; }
  .po-cell--duration { grid-area: duration; text-align: right; white-space: normal; }
  .po-cell--status { grid-area: status; text-align: left; margin-top: 3px; }
  .po-cell--start::before,
  .po-cell--end::before,
  .po-cell--duration::before,
  .po-cell--status::before {
    content: attr(data-label) ": ";
    color: var(--po-ink-muted);
    font-weight: var(--po-fw-medium);
  }
  .po-cell--status::before { content: none; }
}

@container po-col (max-width: 420px) {
  .po-hero { grid-template-columns: 1fr; }
  .po-status-strip { grid-template-columns: 1fr; }
  .po-stats { grid-template-columns: 1fr; }
  .po-stat--last { grid-column: auto; }
  .po-periods { grid-template-columns: 1fr; }
  .po-period-caption { display: inline; }
  .po-tile-value { font-size: clamp(19px, 5.4cqw, 24px); }
}

@media (prefers-reduced-motion: no-preference) {
  .po-tile,
  .po-stat,
  .po-period,
  .po-status-chip,
  .po-row,
  .po-field input,
  .po-field select {
    transition: background-color 160ms ease, border-color 160ms ease, color 160ms ease;
  }
  .po-badge--ongoing .po-badge-dot { animation: po-pulse 1.8s ease-in-out infinite; }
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
.po-editor-note {
  margin: 0;
  color: var(--po-ink-muted);
  font-size: var(--ha-font-size-s, 12px);
}
@container po-editor (max-width: 380px) {
  .po-editor { padding: 12px; }
}
`;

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
