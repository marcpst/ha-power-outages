#!/usr/bin/env node
"use strict";

const fs = require("node:fs");
const path = require("node:path");

const root = path.join(__dirname, "..");
const pkg = JSON.parse(fs.readFileSync(path.join(root, "package.json"), "utf8"));
const sourceFile = path.join(root, "src", "power-outages-card.js");
const styleFile = path.join(root, "src", "power-outages-card.css");
const outputFile = path.join(
  root,
  "custom_components",
  "power_outages",
  "frontend",
  "power-outages-card.js",
);

const source = fs.readFileSync(sourceFile, "utf8");
const css = fs.readFileSync(styleFile, "utf8");

if (css.includes("`") || css.includes("${")) {
  throw new Error("CSS must not contain backticks or template interpolation sequences");
}
if (!source.includes(`const CARD_VERSION = "${pkg.version}";`)) {
  throw new Error("CARD_VERSION in source does not match package.json");
}
const placeholder = '"__PO_STYLES__"';
const occurrences = source.split(placeholder).length - 1;
if (occurrences !== 1) {
  throw new Error(`Expected exactly one ${placeholder} placeholder in source, found ${occurrences}`);
}

const built = source.replace(placeholder, `\`${css}\``);
if (built.includes(placeholder)) {
  throw new Error("Style placeholder was not replaced");
}
fs.mkdirSync(path.dirname(outputFile), { recursive: true });
fs.writeFileSync(outputFile, built, "utf8");
console.log(
  `Built ${path.relative(root, outputFile)} (${Buffer.byteLength(built)} bytes) from ${pkg.name} ${pkg.version}`,
);
