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

const expectedDist = source.replace('"__PO_STYLES__"', `\`${css}\``);
check(dist === expectedDist, "dist is built from src JavaScript and CSS without drift");
check(!dist.includes("__PO_STYLES__"), "style placeholder replaced in dist");
try {
  new vm.Script(dist, { filename: "power-outages-card.js" });
} catch (error) {
  problems.push(`distribution syntax error: ${error.message}`);
}

const optionalUses = [...css.matchAll(/var\(\s*--(?:halcyon|hx)-[a-z0-9-]+/gi)];
check(optionalUses.length >= 30, "Halcyon token integration is present");
for (const match of optionalUses) {
  const after = css.slice(match.index + match[0].length);
  check(/^\s*,/.test(after), `optional token lacks fallback: ${match[0]}var(...)`);
}
for (const token of ["--halcyon-surface", "--halcyon-surface-2", "--halcyon-text", "--halcyon-text-2", "--halcyon-muted", "--halcyon-line", "--halcyon-accent", "--halcyon-on", "--halcyon-blue", "--halcyon-yellow", "--halcyon-red", "--halcyon-green", "--hx-g"]) {
  check(css.includes(`var(${token},`), `Halcyon token used with fallback: ${token}`);
}
check(/ha-card\.po-card[\s\S]*?container-type:\s*inline-size/.test(css), "card is a local query container");
check(/container-name:\s*po-card/.test(css), "card container has a name");
check(/zoom:\s*var\(--halcyon-zoom,\s*1\)/.test(css), "Halcyon zoom token has a neutral fallback");
check(/@container\s+po-card\b/.test(css) && /@container\s+po-editor\b/.test(css), "layout responds to local container queries");
check(/--po-fw-number:\s*calc\(var\(--halcyon-number-weight,\s*var\(--halcyon-num-weight/.test(css), "numeric weight reads Halcyon tokens with fallback");
check(/--po-gap:\s*calc\(12px \* var\(--halcyon-gap,\s*1\)\)/.test(css) && /--po-pad:\s*calc\(16px \* var\(--halcyon-pad,\s*1\)\)/.test(css), "Halcyon density multipliers have neutral fallbacks");
check(/--po-tone-grid:\s*var\(--halcyon-blue/.test(css) && /--po-tone-battery:\s*var\(--halcyon-yellow/.test(css) && /--po-tone-outage:\s*var\(--halcyon-red/.test(css) && /--po-tone-ok:\s*var\(--halcyon-green/.test(css), "semantic accents follow Halcyon tokens");
check(css.includes("prefers-reduced-motion"), "reduced motion query present");
check(!/--halcyon-(?:font|text|surface)/.test(source), "JavaScript does not detect or require Halcyon");

// The card is strictly read-only: no network, no service calls, no external imports.
check(!/\bfetch\s*\(|XMLHttpRequest|EventSource|new WebSocket|\.callService\s*\(|\.callWS\s*\(/.test(source), "no network or Home Assistant service calls in source");
check(!/\bfetch\s*\(|XMLHttpRequest|EventSource|new WebSocket|\.callService\s*\(|\.callWS\s*\(/.test(dist), "no network or Home Assistant service calls in distribution");
check(!/^\s*(?:import|export)\s/m.test(source) && !/\brequire\s*\(/.test(source), "source has no imports or runtime dependencies");
check(!/^\s*(?:import|export)\s/m.test(dist) && !/\brequire\s*\(/.test(dist), "distribution has no imports or runtime dependencies");
check(!/<script/i.test(source) && !/eval\s*\(/.test(source), "card does not evaluate scripts");

const readme = read("README.md");
const readmePl = read("README.pl.md");
const changelog = read("CHANGELOG.md");
check(readme.includes(`?v=${pkg.version}`), "README installation query uses current version");
check(readme.includes("Halcyon is optional. Power Outages Card works without Halcyon and uses Home Assistant-compatible fallback styles."), "README states the optional-Halcyon contract");
for (const section of ["## Requirements", "## Installation", "## Configuration", "## Entities", "## Dashboard card", "## Services", "## Optional Halcyon styling", "## Troubleshooting"]) {
  check(readme.includes(section), `README section ${section}`);
}
check(readmePl.includes(`?v=${pkg.version}`), "Polish README uses current version query");
check(readmePl.includes("Halcyon jest opcjonalny"), "Polish README states optional Halcyon contract");
check(changelog.includes(`## ${pkg.version} — `), "CHANGELOG contains the current version");
check(read("LICENSE").includes("MIT License"), "LICENSE is MIT");

if (problems.length) {
  console.error(`FAIL: ${problems.length} card/package check(s) failed`);
  for (const problem of problems) console.error(` - ${problem}`);
  process.exit(1);
}
console.log(`OK Power Outages Card ${pkg.version}: source/dist integrity, Halcyon fallbacks, editor and read-only surface validated (${optionalUses.length} token uses)`);
