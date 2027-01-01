# Changelog

All notable changes to this project are documented in this file. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## 3.2.0 — 2027-01-01

Frontend-only visual and interaction update of 3.1.5. No backend module, entity, archive, outage
detection/state machine, uptime/downtime definition, statistics or rolling-average calculation,
runtime or SOC formula, service, event, notification, migration or configuration contract changed.
Nothing is deployed to production Home Assistant.

### Added

- **Average history dialog.** The **Average / Średnio** tile is now a native `<button>` with
  `aria-haspopup="dialog"`, `aria-controls` and a localized accessible name. Clicking the tile or
  activating it with Enter/Space opens a native top-layer `<dialog>` inside the card shadow root
  with the title, current rolling average, number of completed outages included, a detailed
  `100×40` chart with line, 18% area fill, grid, point markers and real value/time axes, and a
  chronological list of each point's rolling average and rolling-window sample count. The dialog
  uses only the existing archive history already available in the card view model; ongoing,
  missing and invalid events are excluded, chronological order and the five-event rolling window are
  preserved, and `sensor.power_outages_average_duration` is unchanged. Empty and single-event
  histories show an honest limited-data state without synthetic points.
- **Accessible responsive dialog behaviour.** Native close button (`mdi:close`), Escape close, Tab
  focus trap, focus restoration to the Average tile, `role="dialog"`, `aria-modal`,
  `aria-labelledby`, `aria-describedby`, localized labels, Halcyon/HA surface, border, radius,
  shadow and scrim tokens, viewport fitting from 360 px upward, vertical body scrolling, reduced
  motion, high contrast and forced-colors rules. No external library or backend data source was
  added.

### Changed

- **Availability body spacing fixed at the source.** Removed the optically halved
  `--po-availability-pad-bottom` token. `.po-availability-body` now uses symmetric
  `--po-panel-pad-block` / `--po-panel-pad-inline` Halcyon tokens, keeping the ring, legend and
  inset divider optically centred and clear of the bottom edge without child offsets.
- **All rings share one exact accent colour.** The per-period mix variables were removed. Every
  ring arc uses the same `--po-ring-color` Halcyon accent chain and every track uses one shared
  accent tint; base legend values also share one accent-derived ink. Ring order, radii, stroke
  width, values, captions and data are unchanged.
- **Hover/focus uses a lighter variant of the same accent.** Hovering a ring or legend row, or
  keyboard-focusing a legend row, highlights the matching ring with `--po-ring-highlight`
  (`color-mix(in srgb, var(--po-ring-color) 80%, white)`), mutes the other rings to 55% opacity,
  highlights the matching value/caption, and preserves bidirectional `:has()` linking and
  `:focus-visible` outlines. Reduced-motion and high-contrast rules were updated for the unified
  model.
- **Average preview clipped to the tile shape.** The compact chart is now an absolute bottom layer
  (`left/right/bottom: 0`, `overflow: hidden`, `pointer-events: none`) inside the rounded,
  `overflow: hidden` statistics tile, with text on a higher stacking layer. The 2 px accent line and
  18% area fill are clipped by the tile radius like the PowerWalker UPS temperature tile, without
  fragments outside the tile or arbitrary masking.
- **Preserved UI and contracts.** History disclosure, source/status tiles and Halcyon highlights,
  runtime tile and local clock, Last and Total tiles, availability captions and uptime data,
  notifications, editor, all 23 entities and IDs, services, events, migrations, `layout:` and legacy
  runtime contracts remain unchanged. Styling stays on the existing Halcyon → Home Assistant →
  local fallback token layer.

### Tests and screenshots

- Node: **1023** functional assertions + **303** runtime assertions; `npm run check`,
  `scripts/validate_distribution.py`, `ruff check` and `ruff format --check` passed.
- Targeted real Firefox 3.2.0 verification: Halcyon Modern Dark/Light and HA Default Dark/Light ×
  widths 360/390/430/768/1024/1440 px × normal/outage = **48** card renders, real-pointer/keyboard
  availability hover/focus probes, real-pointer and keyboard dialog open/close/Escape/Tab/focus
  restoration checks, limited-history and active-outage dialog checks, overflow/contrast and
  reduced-motion rule checks.
- **8** new synthetic screenshots document Availability in Halcyon Dark/Light, ring hover, the
  clipped Average tile, the Average dialog on desktop and mobile, and HA Default Dark/Light cards.
- Frontend-only change; full browser matrix (23 profiles, 1,740 card renders, 24 editor layouts)
  and Python backend pytest remain in CI; no backend file changed.

[3.2.0]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.2.0

## 3.1.5 — 2027-01-01

Frontend-only visual refinement of 3.1.4. No backend module, entity, archive, outage detection/state
machine, uptime/downtime definition, statistics calculation, runtime or SOC formula, service, event,
notification, migration or configuration contract changed.

### Changed

- **Recent outages header unified with the shared tile pattern.** The disclosure button now uses the
  existing `.po-tile-head` + 40 px `.po-icon-well` + 18 px `mdi:history` + `.po-tile-name`
  construction with the same muted ink, label typography, 10 px scaled icon/title gap and 10/12 px
  scaled padding as the source, status, availability and statistics headers. The history-only
  `.po-panel-title` and icon styles were removed; header and body still share one
  `--po-surface-tile` surface.
- **History chevron direction and motion.** Expanded is now arrow-up (`rotate(180deg)`) and collapsed
  is arrow-down (`rotate(0deg)`), animated with the existing `--po-motion-duration` transform
  transition and disabled under `prefers-reduced-motion`. Whole-header click, keyboard access,
  `aria-expanded`, focus-visible and `localStorage` persistence are preserved; collapse keeps the
  rendered rows and re-expanding does not refetch history.
- **One spacing system for every main tile.** `.po-layout` and `.po-stats` now both use
  `gap: var(--po-gap)` instead of separate clamped row/column gaps; the compact content-gap override
  was removed. The source/status pair, runtime, history, availability and all statistics tiles share
  the same adjacent spacing.
- **Availability optical bottom padding and single-base rings.** The body uses the existing panel
  padding tokens with `--po-availability-pad-bottom: calc(var(--po-panel-pad-block) / 2)` to balance
  the outer bottom edge optically without child offsets. Every ring now derives from one
  `--po-ring-color` (`--halcyon-accent` → `--primary-color` → `--accent-color` → local fallback) and
  differs only in intensity: inner today 92% arc / 18% track / 28% glow, middle month 72% / 13% /
  22%, outer year 52% / 9% / 16%. Ring order, radii, stroke width, percentages, captions
  (`.po-availability-caption`) and hover/focus highlights are unchanged; high contrast keeps a
  stronger intensity ladder and forced colors use system colours.
- **Last tile (`mdi:calendar-clock`).** Finished outages render the prominent date, then
  `HH:MM:SS · HH:MM:SS` start/end clocks in one line at the same smaller font size with a
  same-colour middle-dot separator, and the duration below. The end clock comes from the stored
  event end (`last_end`), never from front-end arithmetic. Active outages show `start · Trwa` /
  `Ongoing` without a fake end time; empty archives keep their dash state.
- **Average rolling-average chart in the Halcyon SensorCard style.** The dominant single clock is
  replaced by a compact current rolling value above a `100×40` `preserveAspectRatio="none"` SVG with
  an 18% accent area fill and 2 px rounded non-scaling accent line. Each point is a completed history
  event and its value is the mean of the last at most five completed outages, ordered
  chronologically. Active, missing or invalid events are excluded; fewer than two valid points show
  the existing dash empty state with a localized insufficient-data message and no line. The chart is
  presentation-only (recomputed with view-model renders, never on the runtime clock tick) and leaves
  the integration average in the model and `sensor.power_outages_average_duration` untouched.
- **Total is one equal statistics tile.** Removed `.po-stat--total { grid-column: 1 / -1; }`.
  Last/Average/Total share the same `.po-stat` base dimensions; Total sits left in row two with an
  empty second cell. Count and total duration remain unchanged.
- **Preserved UI and contracts.** Header spacing, source/status tiles and highlights, runtime tile
  and local clock, availability values/captions, notification and editor functionality, all 23
  entities and IDs, services, events, migrations, `layout:` and the legacy runtime sensor /
  `power_outages/runtime_calculate` contracts are unchanged. All styling uses the existing Halcyon →
  Home Assistant → local fallback tokens.

### Tests and screenshots

- Node: **961** functional assertions + **303** runtime assertions; `npm run check`,
  `validate_distribution.py`, `ruff check` and `ruff format --check` passed.
- Targeted real Firefox 3.1.5 verification: Halcyon Modern Dark/Light and HA Default Dark/Light ×
  widths 390/1440 px × normal/outage = **16** card renders, plus availability hover/focus probes,
  shared header geometry, spacing, Last/Average/Total, reduced motion, overflow and contrast checks;
  Halcyon Porcelain Dark/Light were additionally checked at 390/1440 px.
- **11** new synthetic screenshots document history header/collapsed/expanded, Availability with the
  new rings, Last, Average chart, Total, mobile/desktop whole cards and the HA dark fallback.
- Full browser matrix (23 profiles, 1,740 card renders, 24 editor layouts) and Python backend pytest
  remain in CI; no backend file changed.

[3.1.5]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.1.5

## 3.1.4 — 2027-01-01

Frontend-only visual refinement of 3.1.3. No backend module, entity, archive, outage
detection/state machine, uptime/downtime definition, statistics calculation, runtime or SOC
formula, service, event, notification, migration or configuration contract changed.

### Changed

- **Availability header unified with the source tile.** The heading now reuses the shared
  `.po-tile-head` + 40 px `.po-icon-well` + 18 px `mdi:chart-donut` + `.po-tile-name` construction
  with the same muted ink, label font, 14 px size, medium weight, line height, 10 px icon/title gap,
  10/12 px scaled padding and vertical alignment as **Źródło zasilania / Power source**. Bespoke
  availability title/icon styles and the old `.po-panel-title` override were removed.
- **Merged availability captions.** Each percentage now has one muted caption that combines the
  period name and localized outage count from the same period data: `Dzisiaj (0 awarii)`,
  `Styczeń (2 awarie)`, `2027 (6 awarii)`; English `Today (0 outages)` with correct singular/plural
  forms. The period name is no longer repeated, no separate label/count rows remain, and all
  translations come from the existing localization layer.
- **Availability spacing and geometry.** The body keeps the 50:50 chart/legend split, inset vertical
  divider, ring order and colours, with symmetric 10 px scaled block padding and a
  `clamp(10px, 2.8cqw, 16px)` × `--halcyon-gap` legend gap. Values stay clear of the header/body
  boundary and bottom edge, groups have equal gaps and the legend is optically centred in the right
  column without individual row offsets or arbitrary tile-height changes.
- **Three independent statistics tiles in a 2 + 1 grid.** Replaced the single shared panel and its
  separators with three `.po-stat` tiles — **Ostatnio**, **Średnio**, **Łącznie** — in an explicit
  two-column CSS Grid. Last and Average share the first row at equal width and height; Total spans
  both columns in the second row. At ≤340 px card width the same base component stacks into one
  column. Each tile owns its `--po-surface-tile` background, `--po-radius-tile` radius, tile shadow,
  shared `10/12 px` scaled padding and shared `.po-tile-head` / `.po-icon-well` header with
  `mdi:history`, `mdi:timer-outline` and `mdi:counter`. No statistics-only icon variant, fixed
  header font shrink or separator borders remain; individual `.po-stat` tiles share hover
  feedback.
- **Statistics content preserved.** The Last tile still shows date, start time and duration only
  (`HH:MM:SS`) without "1 awaria"; Average keeps its HH:MM:SS clock; Total keeps the localized count
  and total duration. Values, calculations, units, empty states and compact caption formatting are
  unchanged.

### Compatibility

No changes to outage detection or return handling, `OutageManager`, archive format/history,
uptime/downtime definitions, statistics or uptime calculations, runtime/SOC formulas, all 23
entities and their `entity_id`/`unique_id`/`device_class`/units, four services, Home Assistant
events, notifications, migrations, config entry `1`/`4`, `layout:` per-card visibility/order or the
legacy `sensor.power_outages_battery_runtime` / `power_outages/runtime_calculate` contracts.
Nothing was deployed to production Home Assistant and no user data was modified.

### Tests

- Node: **894** functional assertions + **303** runtime assertions; build, syntax,
  `validate-card.cjs`, `validate_distribution.py`, `ruff check` and `ruff format --check` passed.
- Targeted real Firefox 3.1.4 verification: Halcyon Modern Dark/Light and HA Default Dark/Light ×
  widths 390/1440 px × normal/outage = **16** card renders, plus real pointer/keyboard availability
  interaction probes (ring hover, legend hover both directions, focus-visible and reduced motion)
  and overflow/contrast checks. Halcyon Porcelain Dark/Light were additionally checked at 390/1440
  px; the full 23-profile matrix also runs in CI.
- **10** new synthetic screenshots in `docs/images/` cover whole cards in all four targeted themes
  at desktop and Halcyon/HA mobile, plus isolated Availability and 2 + 1 Statistics tiles with both
  Halcyon and HA Default Light styling.
- The preserved full browser matrix (23 theme profiles, 1,740 card renders, 24 editor layouts) and
  Python backend pytest suite run in CI; no backend file changed.

[3.1.4]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.1.4

## 3.1.3 — 2027-01-01

Frontend-only visual refinement of 3.1.2. No backend module, entity, archive, outage
detection/state machine, uptime/downtime definition, statistics calculation, runtime or SOC
formula, service, event, notification, migration or configuration contract changed.

### Changed

- **Availability heading and 50:50 tile.** Added a visible localized header ("Dostępność" /
  "Availability") with `mdi:chart-donut` in the shared 40 px round `.po-icon-well` and the same
  header padding/gap/typography as the other sections. The body uses equal `minmax(0, 1fr)` chart
  and legend columns separated by a subtle inset `--po-line-soft` divider with a guaranteed
  `max(1px, var(--po-border-width))` hairline (visible also in zero-line-width themes such as
  Halcyon Porcelain); the chart is centered with token-scaled margins and width
  `clamp(108px, 28cqw, 160px)`.
- **Ring order and legend counts.** Ring radii now map today to the inner ring (22), current month
  to the middle ring (36) and current year to the outer ring (50); the period color tokens stay
  attached to each period and match the legend. Legend rows stack a smaller proportional tabular
  value (`--po-fs-l`…`--po-fs-xl`), the period label and a localized count for the same period
  (`Dzisiaj: 0 awarii`, `Styczeń: 2 awarie`, `2027: 6 awarii`; English plural forms use existing
  count data/localization). Values, data sources and uptime calculation are unchanged.
- **Availability interaction and accessibility.** Rings are gently muted by default (82% period
  color) and highlight on hover. Hovering a ring or its legend row highlights both via pure CSS
  `:has()` with stable period keys; legend rows are keyboard-focusable with a `:focus-visible`
  outline and highlight their ring from the keyboard. No extra buttons or JavaScript interaction
  handlers are added; reduced-motion, high-contrast and forced-colors rules are included.
- **Statistics headers and Last caption.** Each of the three equal statistics columns now has
  `[icon in shared round well] [label]` with distinct MDI icons `mdi:history`,
  `mdi:timer-outline` and `mdi:counter`, uniform 40 px header tracks, alignment and padding while
  preserving subtle separators. The Last/Ostatnio caption shows only the last outage duration
  (`HH:MM:SS`) and no longer renders "1 awaria"; date, time, duration, empty state and calculations
  are preserved.
- **Preserved UI/contracts.** Header spacing, source/outage tiles and their highlights, history
  and its persistence/local clock, statistics values, all 23 entities and IDs, services, events,
  notifications, migrations, `layout:` and runtime/SOC configuration remain unchanged; all styling
  uses the existing Halcyon → HA → local fallback tokens.

### Compatibility

No changes to outage detection/return handling, `OutageManager`, archive format or history data,
uptime/downtime definitions, statistics values, runtime/SOC formulas, all 23 entities and their
`entity_id`/`unique_id`/`device_class`/units, four services, Home Assistant events, notification
mechanisms, config entry `1`/`4`, `layout:` per-card contract or the legacy
`sensor.power_outages_battery_runtime` / `power_outages/runtime_calculate` contracts. Nothing was
deployed to production Home Assistant and no user data was modified.

### Tests

- Node: **887** functional assertions + **303** runtime assertions; build, syntax,
  `validate-card.cjs`, `ruff check`, `ruff format --check` and `validate_distribution.py` passed.
- Targeted real Firefox 3.1.3 verification: four environments (Halcyon Modern Dark/Light, Home
  Assistant default dark/light) × normal/outage × six widths 390/430/768/1024/1440/360 px =
  **48** card renders, plus real-pointer/keyboard availability interactions at four themes ×
  390/1440 px (ring hover, legend hover both directions, focus-visible, reduced motion, overflow
  and contrast checks).
- **11** new synthetic screenshots in `docs/images/` cover full Halcyon Dark and HA Default Dark
  cards, availability 50:50 layout, inner-to-outer ring order, hover on today/month/year rings,
  values and counts, statistics headers with icons, duration-only Last section and mobile.
- The preserved full browser matrix (23 theme profiles, 1,740 card renders, 24 editor layouts) and
  Python backend pytest suite run in CI; no backend file changed.

[3.1.3]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.1.3

## 3.1.2 — 2027-01-01

Frontend-only refinement of 3.1.1. No backend module, entity, archive, outage detection/state
machine, uptime/downtime definition, statistics calculation, runtime formula, service, event,
notification, migration or configuration contract changed.

### Changed

- **Recent outages icon and surface.** The header's `mdi:history` icon uses the same 40 px
  circular `.po-icon-well` pattern as the source/outage tiles (shared Halcyon/HA well tokens, 18 px
  icon), keeping the unified `--po-surface-tile` panel surface for header and history rows. The
  row layout (`Start`/`Stop`/`HH:MM:SS` with `h`/`min`/`s` labels and event status) is unchanged.
- **Persistent per-instance history state.** The expanded/collapsed state of the **Recent
  outages** header survives page refresh and view switches, is independent for every card instance,
  and is stored only in browser `localStorage` under the namespaced key
  `power-outages-card.ui.v1.<instance_id>.history`. A stable `instance_id` is auto-generated and
  preserved across configuration edits (advertised through `config-changed` when needed); no manual
  configuration is required. Missing/corrupt/blocked/private-mode storage and cleared browser data
  safely fall back to the default expanded state. History data, fetching and rows are not changed;
  no state is written to Home Assistant backend storage, entities or helpers.
- **Local runtime clock.** The `HH:MM:SS` countdown now runs locally once per second from the
  accepted runtime result timestamp: one interval per connected visible card, updating only the
  clock digits and accessible labels, with no full-card DOM replacement/`setConfig`, no re-render
  on runtime result (only the runtime tile is patched via `morphDomNode`), no per-second WebSocket
  traffic and no scroll jumps. The timer pauses while the document is hidden and recomputes from its
  anchor when visible, clears on disconnect and does not duplicate on reconnect. WebSocket requests
  remain driven only by input/config changes, the existing `valid_until` expiry or reconnect.
- **Supply availability rings.** Rebuilt as one shared tile: three independent concentric SVG
  rings on the left (outer today, middle current month, inner year; 8-unit stroke, shared center,
  `pathLength=100` dash arcs, round caps for partial rings and butt caps for a closed 100% ring)
  with three matching value/label text rows on the right using large tabular numerals and smaller
  muted labels/units. Ring colors follow Halcyon chart/palette → HA → semantic token chains
  (`--halcyon-chart-orange/green/blue`), with decorative SVG marked `aria-hidden="true"` and the
  legend exposed as a text list; values, periods and notes are unchanged. Statistics retains its
  three-column aligned panel.
- **Halcyon tokens and motion.** All new styling uses the existing token layer with fallbacks;
  subtle ring/chevron transitions respect `prefers-reduced-motion`, focus-visible outlines are
  preserved and forced-colors maps tracks/arcs/labels to system colors. Other card sections remain
  unchanged.

### Compatibility

No changes to outage detection/return handling, `OutageManager`, archive format or history data,
uptime/downtime definitions, statistics values, runtime/SOC formulas, all 23 entities and their
`entity_id`/`unique_id`/`device_class`/units, four services, Home Assistant events, notification
mechanisms, config entry `1`/`4`, `layout:` per-card contract or the legacy
`sensor.power_outages_battery_runtime` / `power_outages/runtime_calculate` contracts. Nothing was
deployed to production Home Assistant and no user data was modified.

### Tests

- Node: **857** functional assertions + **303** runtime assertions; build, syntax,
  `validate-card.cjs`, `ruff check`, `ruff format --check` and `validate_distribution.py` passed.
- Targeted real Firefox 3.1.2 verification: four environments (Halcyon Modern Dark/Light, Home
  Assistant default dark/light) × normal/outage × six widths 390/430/768/1024/1440/360 px =
  **48** card renders, plus clock probe (real interval/DOM node identity/scroll/visibility/
  reconnect/disabled-card isolation/WebSocket counts), history persistence probe (collapse,
  browser reload, view switch, two independent instances, config edit, cleared storage), contrast,
  overflow, animation and reduced-motion checks.
- **12** new synthetic screenshots in `docs/images/` cover full Halcyon Dark and HA Default Dark
  cards, history icon/expanded/collapsed/after-refresh, availability rings in four theme variants
  and mobile, and the mobile clock refresh state.
- The preserved full browser matrix (23 theme profiles, 1,740 card renders, 24 editor layouts) and
  Python backend pytest suite remain in the repository and run in CI; no backend file changed.

[3.1.2]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.1.2

## 3.1.1 — 2026-12-31

Frontend-only visual refinement of 3.1.0 based on the real PowerWalker UPS metric-tile and
runtime-tile patterns. No backend module, entity, archive, uptime/downtime, statistics
calculation, service, notification, migration, configuration contract or production deployment
changed.

### Changed

- **Source and outage tiles.** Use the exact PowerWalker metric-tile geometry: `justify-content:
  space-between`, an 8 px Halcyon-density-scaled gap between label and value, 84 px minimum height
  and 10/12 px density-scaled padding around the existing 40 px icon well. Typography and the
  label-right/value-left structure are preserved.
- **Runtime tile (`Czas podtrzymania` / `Battery backup time`).** The unchanged `HH:MM:SS` clock
  now sits in a 96 px PowerWalker time area with balanced `auto 0` vertical margins. A subtle
  horizontal Halcyon/HA separator with a centered 28 px icon disc in a 44 px native button toggles
  the additional parameters. Parameters appear in two columns (capacity, SOC and load on the left;
  available energy and range on the right), remain two columns at 390 px and wider, and stack only
  below 340 px card width. The toggle exposes `aria-expanded`, localized `aria-label`,
  `aria-controls`, keyboard focus and `prefers-reduced-motion`; collapse state is local to the card
  instance, requires no configuration, does not rebuild or refetch data and persists across
  Home Assistant re-renders. Runtime tiles without parameter data render no empty disclosure.
- **Availability and statistics panels.** Keep all data and calculations, but share one panel
  construction with unified padding variables and fixed aligned row tracks for labels, values and
  compact captions. Availability captions read `0 awarii` for zero outages or e.g.
  `2 awarie (00:07:00)` using `HH:MM:SS` for non-zero durations; statistics use the same compact
  caption style, with no total-duration caption when the outage count is zero.
- **Preserved UI.** Header spacing, source/outage highlights, supply availability values,
  statistics values, history records (`Start`/`Stop`/`HH:MM:SS`/status), `mdi:history` icon,
  unified history panel surface and its collapsible keyboard-accessible header are unchanged.

### Compatibility

No changes to outage detection/confirmation, `OutageManager`, archive format, history data,
uptime/downtime definitions, statistics, all 23 entities/IDs/`unique_id`/units, four services,
Home Assistant events, notification behavior, config entry `1`/`4` or the legacy
`sensor.power_outages_battery_runtime` / `power_outages/runtime_calculate` contracts. No
production Home Assistant deployment or data migration was performed.

### Tests

- Node: **771** functional assertions + **303** runtime/editor assertions; build, syntax,
  `validate-card.cjs`, `ruff check`, `ruff format --check` and `validate_distribution.py` passed.
- Targeted real Firefox 3.1.1 verification: four environments (Halcyon Modern Dark/Light, Home
  Assistant default dark/light) × normal/outage × six widths 390/430/768/1024/1440/360 px =
  **48** card renders, runtime disclosure click/focus/rotation/re-render checks at 390 and 1440 px,
  editor workflow, contrast and overflow checks; **8** new synthetic screenshots.
- The extended full browser matrix (23 theme profiles, 1,740 card renders, 24 editor layouts) and
  Python backend pytest suite remain in the repository and run in CI; backend files were not
  changed for this visual patch.

[3.1.1]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.1.1


## 3.1.0 — 2026-12-31

Frontend-only visual release rebuilding the runtime tile, source/outage tiles, availability and
statistics panels, and adding per-card visibility and order configuration. No backend module,
entity, archive, uptime/downtime, statistics calculation, service, notification, migration or
production configuration changed.

### Changed

- **Runtime tile (`Czas podtrzymania` / Battery backup time).** Renamed from “Czas zasilania z
  magazynu”; removed the visible **Szacunek / Estimate** tag. The tile now has two separated
  columns — unchanged-size `HH:MM:SS` clock on the left and capacity, available energy, SOC,
  min–max SOC range and current load on the right — divided by a subtle Halcyon/HA border token;
  columns stack on narrow cards without resizing the clock. Added telemetry mapping from existing
  legacy runtime sensor attributes.
- **Runtime highlight only during outage.** On grid the runtime tile uses the same standard
  surface as other tiles; during a confirmed outage it takes the existing Halcyon highlighted
  role. Existing source/outage tile highlight behavior and all runtime calculation/status logic
  were preserved.
- **Source and outage metric tiles.** Follow the PowerWalker UPS metric-tile pattern with a 40 px
  circular icon well (Halcyon/HA well tokens), label to the right and large value aligned to the
  icon well's left edge. Removed “Zasilanie z sieci energetycznej” and “Brak aktywnego zdarzenia
  awarii” helper descriptions without replacements.
- **Unified availability and statistics panels.** Removed standalone “Dostępność zasilania” and
  “Statystyki awarii” headings. Each group is now one shared-surface panel with three equal
  columns, vertically centred values, subtle vertical separators, large numeric values with
  smaller muted units, and responsive stacking without overflow.
- **Visibility and order editor.** Added the **Widoczność i kolejność / Visibility and order**
  section with six simple rows (name, visibility checkbox, numeric position selector). Settings
  persist per card as `layout: {order: [...], hidden: [...]}`; defaults preserve previous layout
  and `show_history: false` maps to hidden history. Hidden elements remember position; moving an
  element updates positions deterministically without duplicates. No drag-and-drop and no global
  settings.
- **History panel preserved and verified.** `mdi:history` icon, unified header/body surface,
  Start/Stop/HH:MM:SS/status rows, keyboard/ARIA disclosure, animated chevron and
  reduced-motion handling remain unchanged.

### Compatibility

- No changes to outage detection/confirmation, `OutageManager`, archive format, history data,
  uptime/downtime definitions, statistics, all 23 entities/IDs/`unique_id`/attributes, four
  services, HA events, notification behavior, config entry `1`/`4` or the legacy
  `sensor.power_outages_battery_runtime` / `power_outages/runtime_calculate` contracts. No
  production Home Assistant deployment, data migration or history reset was performed.

### Tests

- Node: 733 functional assertions + 302 runtime/editor assertions; build, syntax and
  `validate-card.cjs` passed.
- Targeted real Firefox 3.1 visual verification: 4 environments (Halcyon dark/light, HA default
  dark/light) × normal/outage × 390 px/1440 px (16 card renders), desktop/mobile visibility-order
  editor, hidden tile/custom order scenarios, disclosure keyboard/reduced motion, contrast and
  overflow checks; 12 synthetic screenshots.
- Extended full browser matrix (23 theme profiles, 1740 card renders, 24 editor layouts) preserved
  in the repository for periodic verification and not re-run for this patch; Python backend suite
  not re-run because no backend file changed. Distribution validator updated and run for 3.1.0.

[3.1.0]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.1.0


## 3.0.0 — 2026-12-31

Major simplification of battery runtime configuration, visual editor rebuild, unified Halcyon/HA
styling, configurable outage/restore/SOC notifications and preservation of existing outage,
history, uptime and entity functionality.

### Added

- Notification editor for independent outage and power-restored messages (`enabled`, title,
  message, icon, priority) and a dynamic SOC-threshold list with stable IDs, optional names,
  titles, messages, icons, priorities, enabled flags, descending sort, duplicate/range validation
  and add/edit/delete/toggle actions.
- Persistent SOC threshold engine: downward crossing detection (including multi-threshold jumps),
  once-per-cycle deduplication, confirmed outage + battery-supply gating, restart/cycle state
  persistence in a dedicated Store key, configurable templates only during outage/battery and
  safe handling of unknown placeholders.
- Admin WebSocket settings mirroring (`power_outages/settings_get` / `power_outages/settings_save`)
  so runtime and notification settings edited in a card are available to autonomous backend SOC
  alerts; invalid/non-admin saves fail safely without corrupting local config.
- Configurable notification payload metadata (icon/priority, mobile-app critical interruption
  level) with automatic fallback to title/message when a notify service rejects extended data.
- Schema-3 runtime calculator and card editor: manual/entity capacity in kWh/Wh, mandatory live
  SOC entity (%), manual/entity minimum SOC (default 10 %) and maximum SOC (default 100 %), live
  house-load power entity W/kW. Capacity is never derived from voltage/current/SOC/energy/modules.
- Runtime tile compact metrics (capacity, available energy, SOC, min–max range, load with units)
  and explicit states: estimated HH:MM:SS, `no_load` (**Brak obciążenia**), missing/invalid/stale
  `not_configured`/`soc_below_min`/`invalid_soc_range`/`invalid_unit` **Brak danych**, and silent
  disabled legacy cards.
- Unified Halcyon form token layer (`--po-form-bg`, radius, control shadow, error color) with HA
  token and local fallbacks; responsive card/editor layout; real-browser screenshots in Halcyon
  dark/light, HA default light/dark, desktop/mobile editor, single/multiple SOC thresholds and
  outage/restore configuration.
- Regression tests for schema-3 energy/runtime calculation, W/kW units, changing load/SOC,
  missing/stale/wrong-unit data, detection/history/uptime migration, notification validation,
  SOC dedup/persistence, settings permissions, editor labels/fieldsets/validation/notifications
  and card history disclosure accessibility/motion.

### Changed

- Card editor rebuilt with hierarchy Karta Power Outages → Czas zasilania z magazynu → Dane
  pomiarowe → Magazyn energii → Powiadomienia; every field has one visible label and one short
  localized explanation. Native `ha-entity-picker` owns its label; duplicate outer label removed
  in generated DOM. Fieldset uses block layout with separate body so legends cannot overlap.
- Runtime tile formula no longer uses efficiency: `effective_soc = min(soc, max_soc)`;
  `available_energy_kwh = capacity_kwh * max(0, effective_soc - min_soc) / 100`;
  `runtime_hours = available_energy_kwh / load_kw`, formatted HH:MM:SS. Control example 16 kWh /
  80 % / 10 % / 100 % / 2 kW → 11.2 kWh → 05:36:00.
- Recent outages icon/panel/collapse behavior and PowerWalker-like header spacing verified and
  kept as one unified surface with animated up/down chevron, `aria-expanded`, keyboard/focus and
  reduced-motion handling without data refetch or row loss.
- Config and Options Flow descriptions point to the card editor for runtime/notification rules;
  card metadata, version 3.0.0 and bilingual documentation/release notes updated.

### Removed

- Automatic inverter/battery manufacturer, model and device-profile recognition; profile database,
  module calculations, voltage/Ah capacity calculations, manual SOC fallback, efficiency 95 %,
  catalogue-profile previews and all associated editor fields/backend paths. Old profile fields
  are not copied into the new runtime model; legacy sensor/disabled compatibility remains.

### Fixed

- Duplicate visible labels in real Home Assistant entity-picker fields (fixed in DOM source).
- Fieldset legend overlap/clipping and disconnected form surfaces.
- Energy counters/import kWh being mistaken for instantaneous load power; grid import no longer
  used as an automatic house-load substitute.
- History section header/body background mismatch (`icon` now Home Assistant `mdi:history`).

### Compatibility

- Outage detection/confirmation, `OutageManager`, archive format/history, uptime/downtime
  definitions, statistics, all 23 entities/IDs/attributes, four services, HA events, notification
  target/legacy behavior and config-entry version `1`/`4` are preserved. No history reset, no
  entity removal, no production HA deployment. Cards without `runtime` keep using
  `sensor.power_outages_battery_runtime`; legacy `sensor`/`disabled` YAML remains accepted.

### Tests

- Python: 323 tests; Node: 623 functional assertions + 286 runtime/editor assertions; Firefox:
  1508 card renders (23 profiles × widths × 13 states), 24 editor layouts (4 environments × 6
  widths), workflow/disclosure/hover/screenshot checks; ruff check/format, card/distribution
  validators.

[3.0.0]: https://github.com/marcpst/ha-power-outages/releases/tag/v3.0.0


## 2.2.1 — 2026-12-31

Compatibility patch for the legacy runtime status contract. Restores `stale` for legacy runtime
consumers while retaining `stale_data` for source-based 2.2 responses. There are no functional,
entity, archive, statistics, configuration or UI changes.

### Fixed

- `sensor.power_outages_battery_runtime`, the legacy `power_outages/runtime_calculate` command
  in `sensor` mode and the 2.1 calculated payload again return status `stale` for stale inputs.
  The legacy sensor remains `unknown` with no numeric value.
- Source-based 2.2 runtime calculations keep returning `stale_data` for stale live load/SOC
  inputs. `RUNTIME_STATUS_STALE` again represents the legacy `stale` status and
  `RUNTIME_STATUS_STALE_DATA` represents the 2.2 `stale_data` status; all other runtime statuses
  are unchanged.
- Regression tests pin the literal statuses for the legacy sensor, both legacy API payloads,
  diagnostics and the new 2.2 model.

### Compatibility

- No changes to outage detection, `OutageManager`, archive/history, uptime/downtime, statistics,
  the 23 entities and their IDs, services, notifications, config-entry migration, diagnostics
  fields, Options Flow or the Lovelace card UI and configuration.
- No migration, dashboard edit or integration re-add is required.

[2.2.1]: https://github.com/marcpst/ha-power-outages/releases/tag/v2.2.1

## 2.2.0 — 2026-12-31

Smart energy-storage recognition and source-driven battery backup-time configuration. The
runtime tile can now derive capacity from a built-in Deye storage profile, a capacity entity,
BMS-style calculation or manual fallback while keeping every parameter source explicit.

### Added

- Battery profile database (`battery_profiles.py`) with the first native profile **Deye
  SE-F16-C LV**: LiFePO4, 51.2 V, 314 Ah, nominal energy 16.0768 kWh (≈16.08 kWh), catalog
  capacity 16 kWh, manufacturer usable energy 14.4 kWh at 90 % DoD. The calculation uses 16 kWh
  nominal with the default 10 % minimum SOC and never applies the 90 % DoD twice.
- Conservative storage recognition from Home Assistant Device Registry, Entity Registry and BMS
  attributes/entities. Inverter models never imply a battery model; conflicting models are
  reported as ambiguous; BMS/pack module counts are detected without double counting; real
  audited Deye data (inverter `SG0*LP3`, battery device without model) correctly requires a
  profile selection or fallback.
- Source-based per-card runtime configuration (`runtime_sources.py`): `soc_source`
  (`entity`/`manual` with static warning), `capacity_source` (`auto` profile, `entity`,
  `calculated` with `voltage_ah` or `modules_x_energy`, or `manual`), optional `modules`,
  `min_soc_source` (`default` 10 %/`manual`/`entity`) and `efficiency_source` (`default`
  95 %/`manual`/`entity`). Defaults are labelled as assumptions, not measurements.
- Capacity calculations validate units and semantics: direct kWh/Wh capacity entity, bank vs
  per-module Ah scope with series/parallel topology, per-module energy × module count, nominal
  voltage × Ah (instantaneous BMS voltage rejected), conflict detection and module count 1–64.
- WebSocket response transparency: `schema_version`, `capacity_source`, `capacity_details`
  (nominal/catalog/usable/calculation capacity, modules, topology, basis), `profile`,
  `recognition`, `available_profiles`, `sources` for all five parameters and `soc_manual`.
  New statuses: `stale_data`, `unknown_device`, `unknown_battery_model`, `missing_capacity`,
  `invalid_modules`, `invalid_topology`; raw exceptions are never returned.
- Editor preview calls the integration in calculated mode to display the recognised profile
  (manufacturer, model, nominal/catalog/usable/calculation capacity, modules, source) and a
  parameter-sources list; backend-unavailable messages are generic.
- New card non-visual `data-*` attributes and accessible tooltip with resolved profile/sources;
  no visual regression to existing tiles, header, history disclosure or outage detection.
- 2.2 visual editor layout: **Czas zasilania z magazynu / Battery backup time** with separate
  **Dane pomiarowe / Measurements**, **Magazyn energii / Energy storage** and collapsed
  **Parametry zaawansowane / Advanced parameters** sections, per-parameter sources, profile
  preview/selection, modules field, manual SOC warning and per-field explanations in Polish and
  English.
- Synthetic editor screenshots in Halcyon, Home Assistant default light and dark themes and
  real-browser responsive checks for 1280/820/520/380 px.

### Changed

- Runtime editor wording no longer says "dla tej karty" / "Backup runtime" for the configuration
  section; it describes how to estimate how long the house runs from storage during a grid
  outage. The existing runtime tile label remains **Czas podtrzymania / Backup runtime**.
- Card version and integration metadata updated to **2.2.0**. `package.json`, `manifest.json`,
  `const.py`, card source/bundle, README/PL, technical reference, migration guide and release
  notes are synchronized.
- New automatic-calculation editor defaults are minimum SOC 10 % and efficiency 95 %. Legacy
  2.1 payloads still use their original defaults when fields are omitted; no existing card YAML
  or dashboard is rewritten automatically.
- Documentation explains the real Deye audit results and limitations: inverter device
  `Deye / SG0*LP3`, battery/BMS device `Deye` with no model, no module count or reliable system
  efficiency entity, usable load/SOC entities and why grid/import/energy counters are rejected.

### Compatibility

- Config entry version/minor version unchanged (`1`/`4`); legacy runtime sensor
  `sensor.power_outages_battery_runtime`, entity IDs, unique IDs, services, notifications,
  outage detection and archive are preserved.
- 2.1.0 per-card YAML/cards remain supported; old manual settings map to explicit manual sources
  when edited in 2.2. Options Flow still contains only grid, backup and notification fields.
- Backend entity read permissions apply to both calculation and recognition candidates;
  denied entities behave like missing ones.

### Validation

- Backend: existing 2.1 matrix plus comprehensive 2.2 profile/recognition/capacity/SOC/
  efficiency/load/permission tests.
- Frontend: rebuilt bundle, card functional assertions, async runtime/editor assertions with
  source switching, persistence, YAML round-trip, permissions, preview races and cleanup.
- Headless Firefox: 23 token profiles × 15 synthetic states × 4 widths = **1,380** rendered
  combinations plus 3 themes × 4 widths real editor rendering, disclosure and multi-card tests.
- `ruff check`, `ruff format --check`, distribution validator, `npm run check`, security review
  and GitHub Actions CI must pass before release.

[2.2.0]: https://github.com/marcpst/ha-power-outages/releases/tag/v2.2.0

## 2.1.0 — 2026-12-31

Battery runtime configuration moves from the integration Options Flow to each Lovelace card,
with a complete visual editor, independent per-card backend calculation, stricter validation
and a new original brand icon.

### Added

- Per-card runtime configuration in the card visual editor under **Czas podtrzymania / Backup
  runtime**, and the same model in card YAML under `runtime:` (`mode: calculated | sensor |
  disabled`). Every card has independent entities, capacity, reserve and efficiency settings.
- Dedicated `power_outages/runtime_calculate` WebSocket operation registered once by the
  integration. The card sends the settings of its instance; the backend reads current states,
  validates all values and returns a structured result. No JavaScript calculator, no global
  sensor or config entry per card, no persisted card settings in the integration.
- Complete editor support: all five automatic-calculation fields (home load, battery SOC,
  usable capacity kWh, minimum SOC %, efficiency %) on the same screen with no extra
  confirmation step; localized labels and short explanations; native searchable
  `ha-entity-picker` selectors in Home Assistant (with native select fallback in standalone
  environments); numeric min/max/step/unit validation; values restored when reopening the
  editor; mode switching hides irrelevant fields without discarding stored values.
- Initial proposals for Deye installations when the preferred entities exist: load
  `sensor.deye_falownik_load_power`, SOC `sensor.deye_falownik_battery`, capacity 16 kWh,
  minimum SOC 10 % and efficiency 95 %. Every field can be changed; no identifiers or numbers
  are runtime fallbacks or hard-coded settings.
- Backend WebSocket command enforces Home Assistant per-entity read permissions
  (`filter_entity_ids_by_permission` with `POLICY_READ`); restricted users cannot use it to
  probe unreadable entity values or metadata — denied entities behave like missing states.
- New original brand icon: amber lightning bolt in a blue house badge on a deep navy squircle.
  Exports `custom_components/power_outages/brand/icon.png` (256×256) and `icon@2x.png`
  (512×512), vector source `docs/branding/power-outages-icon.svg`, high-resolution master
  `docs/branding/power-outages-icon-1024.png` and preview `docs/images/power-outages-icon-preview.png`.
  Home Assistant 2026.3+ loads local brand assets automatically; no separate `home-assistant/brands`
  PR is needed. Marketplace icon sync is handled from the latest GitHub release.

### Changed

- Integration Config Flow is a single form for mains grid, optional backup entity and optional
  notify service. Options Flow contains only those three integration settings; runtime wizard
  steps, mode selector and runtime errors were removed from config/options translations.
- Automatic migration from config entry minor version `3` to `4`: legacy runtime settings are
  preserved in `entry.data` for the existing `sensor.power_outages_battery_runtime` and old cards
  (2.0.x compatibility), and removed from `entry.options`. No card is created or modified
  automatically; no entity, unique ID, archive, service or notification is removed.
- Backend validation returns precise statuses: `invalid_capacity`, `invalid_min_soc`,
  `invalid_efficiency`, `soc_below_min`, `invalid_entity`, `invalid_mode`, `no_load`,
  `not_configured`, `stale`, `unavailable`, `invalid_unit`, `invalid_value`, `disabled` and
  `ok`. `soc_below_min` yields no value; SOC equal to the reserve yields a valid zero-second
  runtime. Energy counters (`kWh`, `device_class: energy`) are rejected as load.
- Runtime results include `valid_until`; the card refreshes at the expiry deadline (5-minute
  input freshness), debounces input bursts (80 ms), ignores out-of-order responses via a request
  sequence, shows no old value when stale/unavailable, and cancels debounce/expiry timers and
  in-flight responses on disconnect. Disabled mode makes zero backend calls and hides the tile,
  label and runtime placeholder.
- Card runtime states: `HH:MM:SS`, `Brak obciążenia / No load`, `Nie skonfigurowano / Not
  configured`, `Brak danych / No data`. Raw backend errors are never displayed.
- Card header, unified recent-outages panel with `mdi:history` and accessible animated
  disclosure from 2.0.1 remain unchanged.

### Tests

- New `tests/test_runtime_api.py` covers the WebSocket command, control example, W/kW,
  invalid units, energy-counting rejection, SOC/min-SOC boundaries, capacity/eff/min boundary,
  zero load, unavailable/stale inputs, multiple independent configurations and communication
  errors.
- Rewritten runtime/legacy tests cover migration preserving legacy sensor and removing runtime
  from Options Flow, Options Flow schema without runtime fields, legacy sensor compatibility,
  pure algorithm statuses and discovery helpers.
- New `tests/test_brand_icon.py` validates PNG dimensions/structure/transparency, contrast and
  readability on light/dark and at 32 px, SVG source and preview.
- New `tests/card-runtime.cjs` async Node tests cover config/YAML round-trip, mode visibility,
  all fields on one screen, suggestions/overrides, validation, persistence and backend result
  mapping; extended Firefox suite covers 23 token profiles × 12 states × 4 widths = 1,104
  visual combinations, 11 browser tests including real editor DOM workflow and multi-instance
  runtime independence.
- Updated functional card tests, distribution validator and documentation links for 2.1.0.

[2.1.0]: https://github.com/marcpst/ha-power-outages/releases/tag/v2.1.0

## 2.0.1 — 2026-12-31

UI polish for the header and „Ostatnie awarie” section, explicit runtime modes with conservative
Deye entity detection, stale-data protection and a fully disableable hold-up time feature.

### Added

- Explicit `battery_runtime_mode` (`sensor` / `estimate` / `disabled`) in setup and Options Flow,
  with a matching dropdown selector in English and Polish. `disabled` hides the card tile, skips
  runtime subscriptions, freshness timers and calculations, and emits no runtime warnings or
  logs. Hidden values from another mode are preserved for later switching but ignored.
- Mode-aware flow steps and validation: `runtime_sensor` for an existing runtime sensor,
  `runtime_load` for instantaneous home load, `runtime_battery` for SOC and usable kWh capacity,
  `runtime_calculation` for reserve and efficiency. Every field and step has a short localized
  label/description; irrelevant fields are not shown.
- Conservative Deye/Solarman discovery (`discovery.py`): proposes the combined
  `sensor.deye_falownik_load_power` (W/kW, `power`, `measurement`) and primary
  `sensor.deye_falownik_battery` (%, `battery`, `measurement`) only when unambiguous, never
  cumulative kWh energy, grid import, UPS output, phase power, pack-only SOC or multi-inverter
  candidates. Proposals are initial values only and all can be changed; usable kWh capacity is
  never guessed.
- Freshness checks: live load/SOC and runtime sensor reports older than 5 minutes produce status
  `stale` and no value; a timer notifies listeners when inputs expire and fresh reports restore
  the estimate.
- `sensor.power_outages_battery_runtime` attributes `mode` and `enabled`, plus statuses
  `disabled` and `stale`.
- Card: clickable „Ostatnie awarie” header (`aria-expanded`, `aria-controls`, visible focus,
  Enter/Space, native button) with an animated `mdi:chevron-down` that points up when collapsed;
  `mdi:history` icon replaces the old `>_` prompt; header and body share one Halcyon surface;
  collapse hides only the body and never refetches or loses loaded history; reduced motion
  disables the rotation transition.

### Changed

- Header spacing now mirrors the real PowerWalker UPS header pattern with Halcyon spacing tokens
  and Home Assistant fallbacks: header margins, title-to-pill gap, gap to the following section,
  top-row padding/alignment and pill padding/margins, plus Halcyon circle geometry for dots.
- Config entry minor version `2` → `3`: migrations infer `sensor` from a configured runtime
  sensor (priority preserved), `estimate` from existing estimate inputs and `disabled` for
  untouched entries (no permanent „Brak danych” tile).
- Estimation documentation now states the exact formula/example (16 kWh, 80 % SOC, 10 % reserve,
  95 % efficiency, 2 kW → 10.64 kWh → 05:19:12) and why Deye `Battery Capacity` (kWh) / Ah
  values are not used as usable capacity or direct available energy.
- Bumped integration, manifest and card versions to **2.0.1**.

### Tests

- Extended `tests/test_battery_runtime.py` with mode flows, disabled mode without computation or
  logs, Deye discovery/ambiguity/energy-vs-power cases, per-step validation, Options Flow mode
  switching, migration inference, stale inputs and the specification example.
- Extended functional card tests to 574 assertions and the headless-Firefox suite to 736 rendered
  combinations (23 token profiles, 8 synthetic states, 1280/820/520/380 px) plus real
  Enter/Space and click disclosure interactions for Halcyon Modern Dark, HA Default Light and
  HA Default Dark at all four widths; verifies header geometry, unified history surface, chevron
  rotation, focus ring, preserved rows, disabled runtime tile absence and reduced-motion rule.

[2.0.1]: https://github.com/marcpst/ha-power-outages/releases/tag/v2.0.1

## 2.0.0 — 2026-12-31

Card rebuilt around PowerWalker UPS visual patterns with a battery hold-up time tile, estimated
from an existing runtime sensor or from battery state of charge, usable capacity and current
home load. Existing outage detection, archive, notifications and statistics are unchanged.

### Added

- Optional battery runtime configuration (setup and Options Flow): existing whole-home runtime
  sensor (units `s`, `min`, `h`, `d`), home load power sensor (`W`/`kW`), battery state-of-charge
  sensor (`%`), usable battery capacity (`kWh`), optional minimum SOC / reserve and optional
  conversion efficiency. Existing entries are migrated automatically (config entry minor version
  `1` → `2`); no re-adding or history loss.
- New `sensor.power_outages_battery_runtime` (device class `duration`, unit `s`, unique ID
  `<entry_id>_battery_runtime`) with `source`, `status`, `estimate` and input attributes. It uses
  the configured runtime sensor first and otherwise estimates the hold-up time
  (`available energy [Wh] / current load [W]`), never invents data, reports `no_load` at zero
  load, rejects invalid units and out-of-range/negative values, and updates through the existing
  manager dispatcher (no polling, no duplicate runtime entity).
- New card layout: editable title only plus a „Praca z sieci” pill with a green grid dot;
  source and outage tiles in one row highlighted with the Halcyon active role when running from
  the energy storage or during an outage; full-width „Czas podtrzymania” tile matching the
  PowerWalker runtime tile (large `HH:MM:SS` clock, `h / min / s` labels, estimate tag, `—` with
  „Brak danych” / „Brak obciążenia” when data is missing); „Ostatnie awarie” diagnostics-style
  panel with Start/Stop rows, right-aligned duration clocks and status pills; three supply
  availability tiles with dynamically named periods (today, current month, current year);
  three statistics tiles „Ostatnio”, „Średnio”, „Łącznie”.
- English and Polish labels, docs, release notes and translations for the new configuration
  fields, error messages and the battery runtime entity.

### Changed

- Card visual layer now follows the PowerWalker UPS card: active role tokens (`--halcyon-on`,
  `--halcyon-on-ink`, `--halcyon-on-shadow`, optional `--hx-g`) with `--primary-color` /
  `--text-primary-color` Home Assistant fallbacks, label/number/display/code typography roles,
  Halcyon density multipliers, well/tile/card shadows, semantic status dots and single-column
  stack. Theme switching remains pure CSS with Home Assistant light/dark fallbacks.
- History durations, average duration and total outage time are shown as `HH:MM:SS`; average and
  history durations include `h / min / s` labels aligned under their digits. History Start/Stop
  dates share one aligned column; statistics show „Ostatnio” as date and time on two lines,
  „Średnio” as a clock and „Łącznie” as count (e.g. „6 awarii”) with total time underneath.
- Availability periods are named dynamically („Dzisiaj”, current month name, current year).
- Options Flow keeps all existing fields and preserves history; diagnostics include the current
  `battery_runtime` evaluation.
- Bumped integration and card versions to **2.0.0**.

### Removed

- Header icon, subtitle and the old „Sieć” pill label; header pill is now „Praca z sieci”.
- „Zasilanie zapasowe” pill and the whole „Dostępność sieci” section.
- Availability progress bars, the „Czas” history column label and the status column header.
- „Na podstawie … zakończonych awarii” note and the „Łączny czas” label.

### Tests

- New `tests/test_battery_runtime.py` covers runtime sensor priority and unit conversion,
  estimation from SOC/capacity/load, reserve and efficiency, W/kW, load/SOC changes, zero load,
  missing capacity or SOC, invalid units, negative/out-of-range values, unknown/unavailable
  states, Options Flow changes, migration and non-interference with detection/archive.
- Rewritten `tests/card-functional.cjs` and `tests/test_card_browser_visual.py` cover the new
  layout, labels, removed elements, active/inactive tiles, alignment of Start/Stop, durations
  and `h / min / s` units, three-tile rows, dynamic period names and computed styles against all
  23 Halcyon/Home Assistant token profiles at 1280, 820, 520 and 380 px.

[2.0.0]: https://github.com/marcpst/ha-power-outages/releases/tag/v2.0.0

## 1.1.0 — 2026-12-30

Localized notifications, native Halcyon card integration with Home Assistant fallbacks,
localized service metadata, refreshed documentation and synthetic screenshots.

### Added

- Notification localization catalogs in `translations/en.json` and `translations/pl.json`
  under the `notifications` category for all four messages (power lost, power restored, short
  interruption ended, power restored after restart), each with title and message.
- Exact language rule `language == "pl"` → Polish; every other, regional, unknown or missing
  value → English. `resolve_notification_language()`, `async_get_notification_catalog()` and
  `build_notification_payload()` centralize selection and loading through Home Assistant's
  translation API; missing keys fall back to English.
- Localized notification duration units (`format_duration_notification()`), with Polish units
  only for exact `pl` and English units otherwise.
- `custom_components/power_outages/services.yaml` with localized names, descriptions and
  field metadata for the four existing services (`start_outage`, `end_outage`,
  `import_events`, `export_events`); backend schemas and behaviour are unchanged.
- Localization matrix tests for all supported, unsupported, regional and missing languages,
  catalog fallback tests, service metadata tests and a headless-Firefox visual suite with
  real Halcyon/Home Assistant token fixtures.
- User documentation rewritten in matching English and Polish versions, short migration
  guide, technical reference, 2560 × 1440 synthetic screenshots for Halcyon and standard Home
  Assistant, bilingual release notes and Halcyon credits with repository link.

### Changed

- Card visual layer uses real Halcyon tokens first with standard Home Assistant/Canvas
  fallbacks: surfaces and raised tiles (`halcyon-surface-3`), wells (`halcyon-bg-2`), row tint
  (`halcyon-hi`), accent hover/pressed states (`halcyon-accent-2`, `halcyon-accent-3`), focus
  ring (`halcyon-accent-text`), warning text (`halcyon-warn-text`), shadows (`halcyon-card-shadow`,
  `halcyon-well-shadow`, `halcyon-tile-shadow`, `halcyon-on-shadow`), display and numeric
  typography, label casing/spacing, line width, pill/round radii, blur, zoom, gradients and
  semantic tones.
- Semantic status text uses contrast-safe mixes of real Halcyon tones with strong ink;
  backgrounds, borders, dots and progress fills keep the raw theme token. Only four local
  semantic hex fallbacks remain for themes without Halcyon or suitable HA tokens.
- Card layout uses named container queries: two balanced columns on wide cards (status and
  statistics beside availability and history), one column at 520 and 380 px; theme-aware
  hover and keyboard focus states; transitions only when reduced motion is not requested.
- Notification texts moved out of Python constants into translation catalogs; critical
  interruption level remains only on immediate `power_lost` alerts for `mobile_app_*`.
- Simplified and aligned `README.md` (English) and `README.pl.md` (Polish) for non-technical
  users; moved maintainer details to `docs/TECHNICAL.md`; shortened `docs/MIGRATION.md`.
- Bumped integration, card, manifest and package versions to **1.1.0** and rebuilt the bundled
  frontend.
- Halcyon theme token fixture and docs updated to installed Halcyon 1.15.2 (author M1ck0).

### Fixed

- Eliminated the Home Assistant warning `Failed to load services.yaml for integration:
  power_outages` by providing valid localized service metadata.
- Improved text contrast of status, tile labels and availability values in both Halcyon and
  standard Home Assistant light/dark themes.

[1.1.0]: https://github.com/marcpst/ha-power-outages/releases/tag/v1.1.0

## 1.0.0 — 2026-12-30

Initial public release.

### Added

- Complete `Power Outages` Home Assistant integration (`power_outages` domain) with a
  standard config flow and options flow for selecting existing mains-availability and
  optional backup-power binary sensors plus an optional notification service.
- Outage state machine ported from the reference PGE archive solution: immediate power-loss
  alert, 10 s start confirmation, optional 30 s backup confirmation, 10 s return
  confirmation, short-interruption handling, 5 s live duration ticks and restart
  reconciliation with `startup` end source.
- Persistent outage archive stored in Home Assistant storage with the legacy record schema
  (`id`, `start`, `end`, `duration_seconds`, `duration_hms`, `status`, `status_label`,
  `start_source`, `end_source`, `note`).
- Statistics and uptime engine with legacy parity: total, today, month, year counts and
  durations, average duration of finished outages, daily/monthly/yearly uptime with
  overlap merging, invalid-record reporting and refusal to report 100% uptime for a
  non-empty but invalid archive.
- 19 sensors and 3 binary sensors covering power source, grid availability, ongoing outage,
  backup power, live duration, last start/end/duration, counts, outage times, average,
  uptime per period and a legacy-compatible history sensor.
- Optional push notifications through any configured `notify` service with critical
  interruption level for Companion App services; English and Polish wording.
- Services `power_outages.start_outage`, `power_outages.end_outage`,
  `power_outages.import_events` (idempotent, config-directory confined) and
  `power_outages.export_events` (JSON/CSV), plus bus events and diagnostics.
- Dedicated `custom:power-outages-card` Lovelace card bundled with the integration and
  registered automatically. It shows power source, outage status, grid availability,
  backup power, outage statistics, supply availability and recent outage history in
  Polish and English.
- Halcyon-aware visual layer using real Halcyon CSS tokens with comma fallbacks to Home
  Assistant variables, local values and Canvas system colours; container queries, compact
  mode and reduced-motion support.
- Visual card editor for title, language, history limit, history visibility and compact
  spacing.
- Migration tooling and documentation: idempotent legacy event import, JSON/CSV export,
  entity mapping, cutover and rollback procedure, legacy automation and notification
  mapping.
- Home Assistant test harness suite, Node functional card tests, distribution validator,
  local render harness coverage and GitHub Actions CI.

[1.0.0]: https://github.com/marcpst/ha-power-outages/releases/tag/v1.0.0
