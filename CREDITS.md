# Credits

## Halcyon theme

The Halcyon screenshots in this repository and the real Halcyon design tokens used by the card's visual regression tests come from **Halcyon**, a Home Assistant theme by **M1ck0**:

- Repository: [https://github.com/M1ck0/halcyon](https://github.com/M1ck0/halcyon)
- Author: [M1ck0](https://github.com/M1ck0)

Files that show or reference the Halcyon theme:

- [`docs/images/power-outages-halcyon.png`](docs/images/power-outages-halcyon.png) — screenshot of the Power Outages card with the Halcyon Modern Dark theme and synthetic demo data.
- [`docs/images/power-outages-halcyon-light.png`](docs/images/power-outages-halcyon-light.png) — the same card in the Halcyon Modern Light theme with synthetic demo data.
- [`docs/images/power-outages-runtime-editor-halcyon.png`](docs/images/power-outages-runtime-editor-halcyon.png) — the rebuilt Power Outages card editor using Halcyon form tokens with synthetic demo data.
- [`tests/fixtures/theme_profiles.json`](tests/fixtures/theme_profiles.json) — read-only snapshot of the theme's public design tokens for visual regression tests.

Halcyon is a separate project. It is not bundled with, modified by or required for the Power Outages integration, and Power Outages is not affiliated with or endorsed by Halcyon.

## Brand icon

The Power Outages brand icon introduced in 2.1.0 is an original design created for this project.
It does not reuse Home Assistant, Apple or other third-party logos, icons or artwork.

- Local Home Assistant brand assets: [`custom_components/power_outages/brand/icon.png`](custom_components/power_outages/brand/icon.png) (256×256) and [`icon@2x.png`](custom_components/power_outages/brand/icon@2x.png) (512×512).
- Editable vector source: [`docs/branding/power-outages-icon.svg`](docs/branding/power-outages-icon.svg); high-resolution master: [`docs/branding/power-outages-icon-1024.png`](docs/branding/power-outages-icon-1024.png).
- Light/dark size preview: [`docs/images/power-outages-icon-preview.png`](docs/images/power-outages-icon-preview.png).

Home Assistant 2026.3+ loads local `brand/` images automatically; Home Assistant Brands does not require a separate pull request for this integration.
