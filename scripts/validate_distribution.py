#!/usr/bin/env python3
"""Release integrity checks for the Power Outages integration repository."""

from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "custom_components" / "power_outages"

REQUIRED_FILES = (
    "README.md",
    "README.pl.md",
    "CREDITS.md",
    "CHANGELOG.md",
    "LICENSE",
    "hacs.json",
    "package.json",
    "pyproject.toml",
    "requirements-dev.txt",
    ".gitignore",
    "docs/MIGRATION.md",
    "docs/TECHNICAL.md",
    "docs/images/power-outages-halcyon.png",
    "docs/images/power-outages-home-assistant.png",
    "docs/images/power-outages-icon-preview.png",
    "docs/branding/power-outages-icon.svg",
    "docs/branding/power-outages-icon-1024.png",
    "docs/release-notes/1.1.0.en.md",
    "docs/release-notes/1.1.0.pl.md",
    "docs/release-notes/2.0.0.en.md",
    "docs/release-notes/2.0.0.pl.md",
    "docs/release-notes/2.0.1.en.md",
    "docs/release-notes/2.0.1.pl.md",
    "docs/release-notes/2.1.0.en.md",
    "docs/release-notes/2.1.0.pl.md",
    "docs/release-notes/2.2.0.en.md",
    "docs/release-notes/2.2.0.pl.md",
    "docs/release-notes/2.2.1.en.md",
    "docs/release-notes/2.2.1.pl.md",
    "docs/release-notes/3.0.0.en.md",
    "docs/release-notes/3.0.0.pl.md",
    "docs/release-notes/3.1.0.en.md",
    "docs/release-notes/3.1.0.pl.md",
    "docs/release-notes/3.1.1.en.md",
    "docs/release-notes/3.1.1.pl.md",
    "docs/release-notes/3.1.2.en.md",
    "docs/release-notes/3.1.2.pl.md",
    "docs/release-notes/3.1.3.en.md",
    "docs/release-notes/3.1.3.pl.md",
    "docs/release-notes/3.1.4.en.md",
    "docs/release-notes/3.1.4.pl.md",
    "docs/release-notes/3.1.5.en.md",
    "docs/release-notes/3.1.5.pl.md",
    "docs/release-notes/3.2.0.en.md",
    "docs/release-notes/3.2.0.pl.md",
    "docs/release-notes/3.2.1.en.md",
    "docs/release-notes/3.2.1.pl.md",
    "docs/release-notes/3.2.2.en.md",
    "docs/release-notes/3.2.2.pl.md",
    "docs/release-notes/3.3.0.en.md",
    "docs/release-notes/3.3.0.pl.md",
    "docs/release-notes/3.3.1.en.md",
    "docs/release-notes/3.3.1.pl.md",
    "docs/release-notes/3.3.2.en.md",
    "docs/release-notes/3.3.2.pl.md",
    "docs/release-notes/3.3.3.en.md",
    "docs/release-notes/3.3.3.pl.md",
    "assets/mockups/iphone-blueprint.svg",
    "assets/screenshots/en/overview.png",
    "assets/screenshots/en/outage.png",
    "assets/screenshots/en/runtime.png",
    "assets/screenshots/en/availability.png",
    "assets/screenshots/en/statistics.png",
    "assets/screenshots/en/notifications.png",
    "assets/screenshots/en/configuration.png",
    "assets/screenshots/pl/overview.png",
    "assets/screenshots/pl/outage.png",
    "assets/screenshots/pl/runtime.png",
    "assets/screenshots/pl/availability.png",
    "assets/screenshots/pl/statistics.png",
    "assets/screenshots/pl/notifications.png",
    "assets/screenshots/pl/configuration.png",
    "docs/images/power-outages-3.2.1-availability-halcyon-dark.png",
    "docs/images/power-outages-3.2.1-availability-halcyon-light.png",
    "docs/images/power-outages-3.2.1-availability-bottom-margin.png",
    "docs/images/power-outages-3.2.1-availability-hover.png",
    "docs/images/power-outages-3.2.1-average-tile.png",
    "docs/images/power-outages-3.2.1-average-dialog.png",
    "docs/images/power-outages-3.2.2-availability-margin-halcyon-dark-640.png",
    "docs/images/power-outages-3.2.2-availability-margin-halcyon-dark-390.png",
    "docs/images/power-outages-3.2.2-availability-margin-halcyon-dark-360.png",
    "docs/images/power-outages-3.2.2-availability-margin-halcyon-light-640.png",
    "docs/images/power-outages-3.2.2-availability-margin-halcyon-light-390.png",
    "docs/images/power-outages-3.2.2-availability-margin-halcyon-light-360.png",
    "docs/images/power-outages-3.3.0-runtime-expanded-halcyon-dark.png",
    "docs/images/power-outages-3.3.0-runtime-collapsed-halcyon-light.png",
    "docs/images/power-outages-3.3.0-runtime-arrows-compare.png",
    "docs/images/power-outages-3.3.0-runtime-mobile.png",
    "docs/images/power-outages-3.3.0-runtime-desktop.png",
    "docs/images/power-outages-3.3.1-layout-editor-halcyon-dark-640.png",
    "docs/images/power-outages-3.3.1-layout-editor-halcyon-light-390.png",
    "docs/images/power-outages-3.3.1-layout-editor-ha-default-dark-360.png",
    "docs/images/power-outages-3.3.1-layout-editor-ha-default-light-1440.png",
    "docs/images/power-outages-3.2.0-availability-halcyon-dark.png",
    "docs/images/power-outages-3.2.0-availability-halcyon-light.png",
    "docs/images/power-outages-3.2.0-availability-hover.png",
    "docs/images/power-outages-3.2.0-average-tile.png",
    "docs/images/power-outages-3.2.0-average-dialog.png",
    "docs/images/power-outages-3.2.0-average-dialog-mobile.png",
    "docs/images/power-outages-3.2.0-ha-default-dark.png",
    "docs/images/power-outages-3.2.0-ha-default-light.png",
    "docs/images/power-outages-3.1.5-history-header.png",
    "docs/images/power-outages-3.1.5-history-collapsed.png",
    "docs/images/power-outages-3.1.5-history-expanded.png",
    "docs/images/power-outages-3.1.5-availability.png",
    "docs/images/power-outages-3.1.5-availability-rings.png",
    "docs/images/power-outages-3.1.5-last.png",
    "docs/images/power-outages-3.1.5-average-chart.png",
    "docs/images/power-outages-3.1.5-total.png",
    "docs/images/power-outages-3.1.5-mobile.png",
    "docs/images/power-outages-3.1.5-desktop.png",
    "docs/images/power-outages-3.1.5-ha-default-dark.png",
    "docs/images/power-outages-3.1-halcyon-dark-normal.png",
    "docs/images/power-outages-3.1-halcyon-dark-outage.png",
    "docs/images/power-outages-3.1-halcyon-light.png",
    "docs/images/power-outages-3.1-ha-default-dark.png",
    "docs/images/power-outages-3.1-ha-default-light.png",
    "docs/images/power-outages-3.1-runtime-normal.png",
    "docs/images/power-outages-3.1-runtime-outage.png",
    "docs/images/power-outages-3.1-availability-panel.png",
    "docs/images/power-outages-3.1-statistics-panel.png",
    "docs/images/power-outages-3.1-editor-visibility-order.png",
    "docs/images/power-outages-3.1-hidden-tile.png",
    "docs/images/power-outages-3.1-custom-order.png",
    "docs/images/power-outages-3.1.1-source-outage-tiles.png",
    "docs/images/power-outages-3.1.1-runtime-expanded.png",
    "docs/images/power-outages-3.1.1-runtime-collapsed.png",
    "docs/images/power-outages-3.1.1-availability-panel.png",
    "docs/images/power-outages-3.1.1-statistics-panel.png",
    "docs/images/power-outages-3.1.1-halcyon-dark.png",
    "docs/images/power-outages-3.1.1-ha-default-dark.png",
    "docs/images/power-outages-3.1.1-mobile.png",
    "docs/images/power-outages-3.1.2-halcyon-dark.png",
    "docs/images/power-outages-3.1.2-ha-default-dark.png",
    "docs/images/power-outages-3.1.2-history-icon.png",
    "docs/images/power-outages-3.1.2-history-collapsed.png",
    "docs/images/power-outages-3.1.2-history-expanded.png",
    "docs/images/power-outages-3.1.2-history-after-refresh.png",
    "docs/images/power-outages-3.1.2-availability-halcyon-dark.png",
    "docs/images/power-outages-3.1.2-availability-halcyon-light.png",
    "docs/images/power-outages-3.1.2-availability-ha-default-dark.png",
    "docs/images/power-outages-3.1.2-availability-ha-default-light.png",
    "docs/images/power-outages-3.1.2-availability-mobile.png",
    "docs/images/power-outages-3.1.2-mobile-clock-refresh.png",
    "docs/images/power-outages-3.1.3-halcyon-dark.png",
    "docs/images/power-outages-3.1.3-ha-default-dark.png",
    "docs/images/power-outages-3.1.3-availability-50-50.png",
    "docs/images/power-outages-3.1.3-availability-rings-order.png",
    "docs/images/power-outages-3.1.3-availability-hover-today.png",
    "docs/images/power-outages-3.1.3-availability-hover-month.png",
    "docs/images/power-outages-3.1.3-availability-hover-year.png",
    "docs/images/power-outages-3.1.3-availability-values-counts.png",
    "docs/images/power-outages-3.1.3-statistics-headers.png",
    "docs/images/power-outages-3.1.3-last-outage-duration.png",
    "docs/images/power-outages-3.1.3-mobile.png",
    "docs/images/power-outages-3.1.4-halcyon-dark.png",
    "docs/images/power-outages-3.1.4-halcyon-light.png",
    "docs/images/power-outages-3.1.4-ha-default-dark.png",
    "docs/images/power-outages-3.1.4-ha-default-light.png",
    "docs/images/power-outages-3.1.4-availability.png",
    "docs/images/power-outages-3.1.4-availability-captions.png",
    "docs/images/power-outages-3.1.4-statistics-2plus1.png",
    "docs/images/power-outages-3.1.4-statistics-2plus1-light.png",
    "docs/images/power-outages-3.1.4-mobile.png",
    "docs/images/power-outages-3.1.4-mobile-light.png",
    "docs/images/power-outages-halcyon-light.png",
    "docs/images/power-outages-ha-default-dark.png",
    "docs/images/power-outages-editor-mobile.png",
    "docs/images/power-outages-soc-single.png",
    "docs/images/power-outages-soc-multiple.png",
    "docs/images/power-outages-notifications-outage-restore.png",
    "docs/images/power-outages-runtime-editor-halcyon.png",
    "docs/images/power-outages-runtime-editor-ha-light.png",
    "docs/images/power-outages-runtime-editor-ha-dark.png",
    ".github/workflows/ci.yml",
    "src/power-outages-card.js",
    "src/power-outages-card.css",
    "scripts/build-card.cjs",
    "scripts/validate-card.cjs",
    "tests/card-functional.cjs",
    "tests/card-runtime.cjs",
    "tests/conftest.py",
    "tests/legacy_reference.py",
    "tests/test_notifications.py",
    "tests/test_services_yaml.py",
    "tests/test_card_browser_visual.py",
    "tests/test_runtime_api.py",
    "tests/test_runtime_sources.py",
    "tests/test_notification_settings.py",
    "tests/test_soc_notifications.py",
    "tests/test_brand_icon.py",
    "tests/fixtures/theme_profiles.json",
)

REQUIRED_MODULES = (
    "__init__.py",
    "binary_sensor.py",
    "config_flow.py",
    "const.py",
    "diagnostics.py",
    "entity.py",
    "frontend.py",
    "manager.py",
    "manifest.json",
    "notification_settings.py",
    "notifications.py",
    "runtime.py",
    "runtime_sources.py",
    "runtime_api.py",
    "settings_api.py",
    "sensor.py",
    "services.py",
    "services.yaml",
    "stats.py",
    "strings.json",
    "translations/en.json",
    "translations/pl.json",
    "brand/icon.png",
    "brand/icon@2x.png",
    "frontend/power-outages-card.js",
)

FORBIDDEN_PATHS = (
    "secrets.yaml",
    "secrets.yml",
    ".env",
    "config/.storage",
    "custom_components/power_outages/secrets.yaml",
)

HALCYON_REPO = "https://github.com/M1ck0/halcyon"
MAIN_SCREENSHOT_EN = "assets/screenshots/en/overview.png"
MAIN_SCREENSHOT_PL = "assets/screenshots/pl/overview.png"
MAIN_SCREENSHOT = "docs/images/power-outages-3.2.1-average-dialog.png"
FALLBACK_SCREENSHOT = "docs/images/power-outages-3.2.0-ha-default-dark.png"
SHOWCASE_SCENES = (
    "overview",
    "outage",
    "runtime",
    "availability",
    "statistics",
    "notifications",
    "configuration",
)
README_EN_SECTIONS = (
    "# Power Outages",
    "## Features",
    "## Gallery",
    "## Installation",
    "### HACS or Home Assistant Marketplace",
    "### Manual installation",
    "## Configuration",
    "### Battery backup time",
    "### Notifications",
    "## Documentation",
    "## Credits",
    "## License",
)
README_PL_SECTIONS = (
    "# Power Outages",
    "## Funkcje",
    "## Galeria",
    "## Instalacja",
    "### HACS lub Home Assistant Marketplace",
    "### Instalacja ręczna",
    "## Konfiguracja",
    "### Czas podtrzymania",
    "### Powiadomienia",
    "## Dokumentacja",
    "## Podziękowania",
    "## Licencja",
)
NOTIFICATION_KINDS = (
    "power_lost",
    "power_restored",
    "power_restored_short",
    "power_restored_startup",
)
NOTIFICATION_FIELDS = ("title", "message")
SERVICE_NAMES = ("start_outage", "end_outage", "import_events", "export_events")
BASE_FIELDS = {"grid_entity", "backup_entity", "notify_service"}
OBSOLETE_RUNTIME_STEPS = {
    "runtime_sensor",
    "runtime_load",
    "runtime_battery",
    "runtime_calculation",
}
OBSOLETE_RUNTIME_ERRORS = {
    "invalid_mode",
    "invalid_unit",
    "invalid_value",
    "invalid_capacity",
    "invalid_min_soc",
    "invalid_efficiency",
}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def key_shape(value: object) -> object:
    if isinstance(value, dict):
        return {key: key_shape(item) for key, item in value.items()}
    return type(value).__name__


def headings(text: str) -> list[tuple[int, str]]:
    found = []
    in_fence = False
    for line in text.splitlines():
        if line.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = re.match(r"^(#{1,6}) +(.+)$", line)
        if match:
            found.append((len(match.group(1)), match.group(2).strip()))
    return found


def placeholders(text: str) -> set[str]:
    return set(re.findall(r"\{([a-z_]+)\}", text))


def check_local_markdown_links(relative_path: str) -> None:
    path = ROOT / relative_path
    text = path.read_text(encoding="utf-8")
    for target in re.findall(r"\[[^\]]*\]\(([^)\s]+)\)", text):
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        local = target.split("#", 1)[0]
        assert (path.parent / local).resolve().is_file(), (
            f"broken local link in {relative_path}: {target}"
        )


def validate_png(path: Path) -> tuple[list[str], int, int, list[str]]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"{path}: PNG signature"
    offset = 8
    chunks: list[str] = []
    while offset < len(data):
        length = struct.unpack(">I", data[offset : offset + 4])[0]
        kind = data[offset + 4 : offset + 8].decode("ascii")
        chunks.append(kind)
        offset += 12 + length
    assert offset == len(data), f"{path}: truncated PNG"
    assert chunks[0] == "IHDR" and chunks[-1] == "IEND", f"{path}: PNG structure"
    width, height = struct.unpack(">II", data[16:24])
    return chunks, width, height, list(data[16:29])


def validate_screenshot(
    relative_path: str,
    expected_size: tuple[int, int] | None = None,
    *,
    min_width: int = 300,
    min_height: int = 300,
    min_bytes: int = 50_000,
) -> None:
    path = ROOT / relative_path
    chunks, width, height, _ = validate_png(path)
    unexpected_chunks = sorted(set(chunks) - {"IHDR", "IDAT", "IEND"})
    assert not unexpected_chunks, f"{relative_path}: unexpected metadata chunks {unexpected_chunks}"
    if expected_size is not None:
        assert (width, height) == expected_size, (
            f"{relative_path}: expected {expected_size[0]}x{expected_size[1]}, got {width}x{height}"
        )
    assert width >= min_width and height >= min_height, (
        f"{relative_path}: screenshot too small {width}x{height}"
    )
    assert min_bytes < path.stat().st_size < 900_000, (
        f"{relative_path}: unexpected screenshot file size, got {path.stat().st_size} bytes"
    )


def validate_translations(strings: dict) -> None:
    assert "selector" not in strings, "obsolete runtime selector translations removed"
    for language in ("en", "pl"):
        translated = load(PACKAGE / "translations" / f"{language}.json")
        assert key_shape(translated) == key_shape(strings), (
            f"translation {language} key structure matches strings.json"
        )
    english = load(PACKAGE / "translations" / "en.json")
    polish = load(PACKAGE / "translations" / "pl.json")
    assert english == strings, "strings.json matches English catalog"
    assert polish != english, "Polish catalog is translated"

    for category, expected_step in (("config", "user"), ("options", "init")):
        assert set(strings[category]["step"]) == {expected_step}, (
            f"{category} has exactly the integration settings step"
        )
        assert not (OBSOLETE_RUNTIME_STEPS & set(strings[category]["step"])), (
            f"{category} has no runtime wizard steps"
        )
        assert not (OBSOLETE_RUNTIME_ERRORS & set(strings[category]["error"])), (
            f"{category} has no obsolete runtime errors"
        )
        for language in ("en", "pl"):
            catalog = load(PACKAGE / "translations" / f"{language}.json")[category]
            assert set(catalog["step"]) == {expected_step}
            step = catalog["step"][expected_step]
            assert set(step["data"]) == BASE_FIELDS, f"{category} {language} has only base fields"
            assert set(step["data_description"]) == BASE_FIELDS
            assert all(str(value).strip() for value in step["data"].values())
            assert all(str(value).strip() for value in step["data_description"].values())
            assert set(catalog["error"]) == set(strings[category]["error"])
            assert (
                "card editor" in step["description"] or "edytorze karty" in step["description"]
            ), f"{category} {language} points runtime configuration to the card editor"

    expected_entities = {
        "power_source",
        "status",
        "current_duration",
        "last_start",
        "last_end",
        "last_duration",
        "count_today",
        "count_month",
        "count_year",
        "count_total",
        "time_today",
        "time_month",
        "time_year",
        "time_total",
        "average_duration",
        "uptime_today",
        "uptime_month",
        "uptime_year",
        "battery_runtime",
        "history",
        "ongoing",
        "backup_power",
        "grid_available",
    }
    entity_keys = set(strings["entity"]["sensor"]) | set(strings["entity"]["binary_sensor"])
    assert entity_keys == expected_entities, "translated entity keys match implemented entities"
    assert english["entity"] == strings["entity"], "English entity translations match strings"
    assert polish["entity"] != english["entity"], "Polish entity translations are localized"
    return english, polish


def validate_notifications(strings: dict) -> None:
    notifications = strings.get("notifications")
    assert isinstance(notifications, dict), "notifications translations present"
    assert set(notifications) == set(NOTIFICATION_KINDS), "all notification kinds"
    for kind in NOTIFICATION_KINDS:
        assert set(notifications[kind]) == set(NOTIFICATION_FIELDS), f"notification {kind} fields"
        for field in NOTIFICATION_FIELDS:
            english_text = notifications[kind][field]
            assert isinstance(english_text, str) and english_text.strip()
            for language in ("en", "pl"):
                translated = load(PACKAGE / "translations" / f"{language}.json")["notifications"][
                    kind
                ][field]
                assert isinstance(translated, str) and translated.strip()
                assert placeholders(translated) == placeholders(english_text)


def validate_brand_assets() -> None:
    for relative, size in (("brand/icon.png", (256, 256)), ("brand/icon@2x.png", (512, 512))):
        path = PACKAGE / relative
        chunks, width, height, header = validate_png(path)
        assert (width, height) == size, f"{relative}: expected {size}, got {(width, height)}"
        assert set(chunks) <= {"IHDR", "IDAT", "IEND"}, f"{relative}: no extra chunks"
        color_type = header[9]
        assert color_type == 6, f"{relative}: RGBA PNG expected"
        assert 10_000 < path.stat().st_size < 400_000, f"{relative}: optimised file size"
    brand_files = sorted(p.name for p in (PACKAGE / "brand").iterdir() if p.is_file())
    assert brand_files == ["icon.png", "icon@2x.png"], "only required brand assets shipped"
    svg = ROOT / "docs" / "branding" / "power-outages-icon.svg"
    root = ET.parse(svg).getroot()
    assert root.tag.endswith("svg") and root.attrib.get("viewBox") == "0 0 1024 1024"
    assert not list(root.iter("{http://www.w3.org/2000/svg}text")), "icon source has no text"
    hrefs = [
        value for el in root.iter() for key, value in el.attrib.items() if key.endswith("href")
    ]
    assert not hrefs, "icon source is self-contained"
    master = ROOT / "docs" / "branding" / "power-outages-icon-1024.png"
    _, mw, mh, _ = validate_png(master)
    assert (mw, mh) == (1024, 1024)
    preview = ROOT / "docs" / "images" / "power-outages-icon-preview.png"
    _, pw, ph, _ = validate_png(preview)
    assert pw >= 1000 and ph >= 300


def validate_showcase_assets() -> None:
    mockup = ROOT / "assets" / "mockups" / "iphone-blueprint.svg"
    root = ET.parse(mockup).getroot()
    assert root.tag.endswith("svg") and root.attrib.get("viewBox") == "0 0 800 1280"
    ns = "{http://www.w3.org/2000/svg}"
    screen = next(
        (el for el in root.iter(ns + "g") if el.attrib.get("id") == "screen-content"), None
    )
    assert screen is not None and screen.attrib.get("clip-path") == "url(#screen-clip)"
    clip = next(
        (el for el in root.iter(ns + "clipPath") if el.attrib.get("id") == "screen-clip"), None
    )
    assert clip is not None
    rect = list(clip)[0]
    assert rect.attrib["x"] == "140" and rect.attrib["y"] == "78"
    assert rect.attrib["width"] == "520" and rect.attrib["height"] == "1125.333333"
    for lang in ("en", "pl"):
        for scene in SHOWCASE_SCENES:
            path = ROOT / "assets" / "screenshots" / lang / f"{scene}.png"
            chunks, width, height, header = validate_png(path)
            assert (width, height) == (800, 1280), f"{path}: blueprint canvas size"
            assert header[9] in (2, 6), f"{path}: opaque PNG expected"
            assert path.stat().st_size >= 50_000, f"{path}: meaningful rendered screenshot"
    data_source = (ROOT / "scripts" / "showcase_data.py").read_text(encoding="utf-8")
    for needle in ("16.0", "78.0", "10.0", "1850.0", "21172"):
        assert needle in data_source, f"showcase synthetic data defines {needle}"
    assert "http://127.0.0.1" in (ROOT / "scripts" / "render-showcase.py").read_text(
        encoding="utf-8"
    )


def validate_readmes(version: str) -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    readme_pl = (ROOT / "README.pl.md").read_text(encoding="utf-8")
    markdown_headings = lambda text: [  # noqa: E731
        f"{'#' * level} {name}" for level, name in headings(text)
    ]
    assert markdown_headings(readme) == list(README_EN_SECTIONS), (
        "English README follows the concise user-guide structure"
    )
    assert markdown_headings(readme_pl) == list(README_PL_SECTIONS), (
        "Polish README follows the matching concise user-guide structure"
    )
    assert [level for level, _ in headings(readme)] == [
        level for level, _ in headings(readme_pl)
    ], "English and Polish README have identical section depth"
    for name, text, main_shot, lang in (
        ("README.md", readme, MAIN_SCREENSHOT_EN, "en"),
        ("README.pl.md", readme_pl, MAIN_SCREENSHOT_PL, "pl"),
    ):
        assert len(text.splitlines()) <= 115, f"{name} stays concise"
        assert version in text, f"{name} documents version {version}"
        assert f"]({main_shot})" in text, f"{name} uses its localized Halcyon showcase hero"
        for scene in SHOWCASE_SCENES:
            assert f"](assets/screenshots/{lang}/{scene}.png)" in text, (
                f"{name} embeds showcase scene {scene}"
            )
        assert f"]({HALCYON_REPO})" in text, f"{name} credits Halcyon with repository link"
        assert "](docs/TECHNICAL.md)" in text, f"{name} links technical reference"
        assert "](docs/MIGRATION.md)" in text, f"{name} links migration guide"
        assert "](CHANGELOG.md)" in text, f"{name} links changelog"
        assert "](CREDITS.md)" in text, f"{name} links credits"
        assert "[MIT](LICENSE)" in text, f"{name} links licence"
        assert text.count("```") == 2, f"{name} contains one compact optional YAML example"
        for internal in (
            "## Entities",
            "## Services",
            "## Architecture",
            "## Development",
            "power_outages/runtime_calculate",
            "WebSocket",
            "--po-",
            "po-dialog",
            "po-availability",
        ):
            assert internal not in text, f"{name} omits internal detail {internal}"
        assert "custom:power-outages-card" in text and "runtime:" in text
        for expected in (
            "grid_entity: binary_sensor.mains_power",
            "capacity_source: manual",
            "capacity_value: 16",
            "capacity_unit: kWh",
            "soc_entity: sensor.battery_soc",
            "min_soc: 10",
            "load_entity: sensor.house_load_power",
            "Home Assistant 2026.10.0",
            "notify.mobile_app_my_phone",
            "{soc}",
            "{threshold}",
            "{duration}",
            "{load}",
            "{runtime}",
            "{capacity}",
            "{name}",
        ):
            assert expected in text, f"{name} documents {expected}"
        for removed in (
            "deye_se_f16_c_lv",
            "sensor.deye_falownik_load_power",
            "efficiency_source",
            "sensor.deye_falownik_battery",
            "SE-F16-C LV",
        ):
            assert removed not in text, (
                f"{name} still contains removed vendor/profile example {removed}"
            )
    for phrase in (
        "confirmed mains-power loss and return",
        "outage history",
        "SOC threshold notifications",
        "Estimates battery hold-up time",
        "select all Home Assistant entities manually",
        "last up to five completed outages",
        "Halcyon is optional",
    ):
        assert phrase in readme, f"README documents feature: {phrase}"
    for phrase in (
        "potwierdzoną utratę i powrót zasilania",
        "historię awarii",
        "progach SOC",
        "Szacuje czas podtrzymania",
        "ręcznie wybrać wszystkie encje Home Assistant",
        "maksymalnie pięciu ostatnich zakończonych awarii",
        "Halcyon jest opcjonalny",
    ):
        assert phrase in readme_pl, f"README PL documents feature: {phrase}"


def validate_docs(version: str) -> None:
    credits = (ROOT / "CREDITS.md").read_text(encoding="utf-8")
    assert HALCYON_REPO in credits and "M1ck0" in credits and MAIN_SCREENSHOT in credits
    assert MAIN_SCREENSHOT_EN in credits and MAIN_SCREENSHOT_PL in credits
    assert "assets/mockups/iphone-blueprint.svg" in credits
    assert "Brand icon" in credits and "docs/branding/power-outages-icon.svg" in credits
    tech = (ROOT / "docs" / "TECHNICAL.md").read_text(encoding="utf-8")
    for needle in (
        "Power Outages **3.3.3**",
        "runtime_api.py",
        "runtime_sources.py",
        "notification_settings.py",
        "settings_api.py",
        "power_outages/runtime_calculate",
        "power_outages/settings_get",
        "power_outages/settings_save",
        "hass.callWS",
        "ha-entity-picker",
        "getStubConfig",
        "runtime_entity",
        "load_entity",
        "soc_entity",
        "capacity_source",
        "capacity_value",
        "min_soc_source",
        "max_soc_source",
        "soc_below_min",
        "invalid_soc_range",
        "no_load",
        "not_configured",
        "stale_data",
        "notification_state",
        "energy counters",
        "1,740 card renders",
        "24 editor layouts",
        "56 card renders",
        "1152 assertions",
        "306 assertions",
        "po-availability-head",
        "po-availability-divider",
        "po-availability-caption",
        "po-ring-color",
        "po-ring-highlight",
        "po-ring-ink-active",
        "po-dialog",
        "po-stat-average-chart",
        "mdi:calendar-clock",
        "po-tile-head",
        "Visibility and order configuration",
        "localStorage",
        "morphDomNode",
        "po-ring-arc--full",
        "po-availability-inner",
        "dedicated inner bottom",
        "historyExpanded",
        "runtimeExpanded",
        "power-outages-card.ui.v1.<instance_id>.runtime",
        "runtimeStateStorageKey",
        "padding-block: var(--po-gap)",
        "rotate(180deg)",
        "data-layout-drag-handle",
        "moveLayoutOrderByOffset",
        "reorderLayoutOrderByDrop",
        "Ukryj/Pokaż",
        "layout: {order: [...], hidden: [...]}",
        "brands.home-assistant.io/marketplace/power_outages/icon.png",
        "**2026.3**",
        "hass.config.language",
        "async_get_translations",
        "services.yaml",
        "CREDITS.md",
        "Options Flow",
        "prefers-reduced-motion",
        "{soc}",
        "OutageManager",
        "reversed timestamps",
        "padding: 0 var(--po-panel-pad-inline) var(--po-panel-pad-block)",
        "last up to five completed outages",
    ):
        assert needle in tech, f"technical reference documents {needle}"
    for removed in (
        "battery_profiles.py",
        "unknown_battery_model",
        "missing_capacity",
        "deye_se_f16_c_lv",
        "SE-F16-C LV",
        "efficiency_source",
    ):
        assert removed not in tech, f"technical reference still documents removed model: {removed}"
    migration = (ROOT / "docs" / "MIGRATION.md").read_text(encoding="utf-8")
    for section in (
        "# Migrating from the legacy outage archive",
        "## What replaced what",
        "## Importing legacy events",
        "## Cutover",
        "## Rollback",
        "## Notification changes in 1.1.0",
        "## Changes in 2.0.0",
        "## Changes in 2.0.1",
        "## Changes in 2.1.0",
        "## Changes in 2.2.0",
        "## Changes in 2.2.1",
        "## Changes in 3.0.0",
        "## Changes in 3.1.0",
        "## Changes in 3.1.1",
        "## Changes in 3.1.2",
        "## Changes in 3.1.3",
        "## Changes in 3.1.4",
        "## Changes in 3.1.5",
        "## Changes in 3.2.0",
        "## Changes in 3.2.1",
        "## Changes in 3.2.2",
        "## Changes in 3.3.0",
        "## Changes in 3.3.1",
        "## Changes in 3.3.2",
        "## Changes in 3.3.3",
    ):
        assert section in migration, f"migration guide section: {section}"
    assert "**3.3.3**" in migration
    assert "**3.3.2**" not in migration
    assert "**3.3.1**" not in migration
    assert "**3.3.0**" not in migration
    assert "**3.2.2**" not in migration
    assert "**3.2.1**" not in migration
    assert "**3.2.0**" not in migration
    assert "**3.1.5**" not in migration
    assert "**3.1.4**" not in migration
    assert "**3.1.3**" not in migration, "migration guide does not describe 3.1.3 as current"
    assert "**3.1.2**" not in migration, "migration guide does not describe 3.1.2 as current"
    assert "**3.1.1**" not in migration, "migration guide does not describe 3.1.1 as current"
    assert "**2.2.1**" not in migration, "migration guide does not describe 2.2.1 as current"
    assert "**2.2.0**" not in migration, "migration guide does not describe 2.2.0 as current"
    assert "**2.1.0**" not in migration, "migration guide does not describe 2.1.0 as current"
    assert "**2.0.1**" not in migration, "migration guide does not describe 2.0.1 as current"
    assert "1.0.0" not in migration, "migration guide does not describe stale version as current"
    assert "removed from `entry.options`" in migration
    assert "does **not** copy legacy runtime settings" in migration

    # Feature-specific assertions for the archived 2.2.0 notes remain enforced independently
    # of the current patch release notes.
    for language in ("en", "pl"):
        archived = (ROOT / "docs" / "release-notes" / f"2.2.0.{language}.md").read_text(
            encoding="utf-8"
        )
        assert archived.startswith("# Power Outages 2.2.0"), f"{language} 2.2.0 notes title"
        assert HALCYON_REPO in archived and "images/power-outages-halcyon.png" in archived
        normalized = archived.replace(",", "").replace(" ", "")
        assert "1380" in normalized, f"{language} 2.2.0 notes test summary"
        assert "23" in archived and "v2.2.0" in archived
        assert "brand/icon.png" in archived and "icon@2x.png" in archived
        assert "Home Assistant 2026.3" in archived or "HA 2026.3" in archived

    for language in ("en", "pl"):
        notes = (ROOT / "docs" / "release-notes" / f"{version}.{language}.md").read_text(
            encoding="utf-8"
        )
        assert notes.startswith(f"# Power Outages {version}"), f"{language} release notes title"
        assert f"v{version}" in notes, f"{language} release notes release tag"
        assert HALCYON_REPO in notes, f"{language} release notes credit Halcyon"
        assert len(notes.splitlines()) <= 40, f"{language} release notes stay concise"
        for needle in ("Home Assistant", "SOC", "stale_data", "no_load", "load_power_w", "runtime"):
            assert needle in notes, f"{language} release notes mention {needle}"
        language_words = (
            ("stale_data", "no_load", "notification", "legacy", "runtimeDataFromBackend")
            if language == "en"
            else ("stale_data", "no_load", "powiadomień", "estymator", "runtimeDataFromBackend")
        )
        for needle in language_words:
            assert needle in notes, f"{language} release notes mention {needle}"
        for forbidden in (
            "deye_se_f16_c_lv",
            "SE-F16-C LV",
            "battery_profiles.py",
            "--po-",
            "po-ring",
            "po-dialog",
            "mdi:",
            "1,740",
            "1032",
            "303",
        ):
            assert forbidden not in notes, (
                f"{language} release notes publish internal detail {forbidden}"
            )


def main() -> None:
    for name in REQUIRED_FILES:
        assert (ROOT / name).is_file(), f"missing {name}"
    for name in REQUIRED_MODULES:
        assert (PACKAGE / name).is_file(), f"missing custom_components/power_outages/{name}"
    for path in FORBIDDEN_PATHS:
        assert not (ROOT / path).exists(), f"forbidden sensitive path present: {path}"

    manifest = load(PACKAGE / "manifest.json")
    hacs = load(ROOT / "hacs.json")
    package = load(ROOT / "package.json")
    for key in (
        "codeowners",
        "config_flow",
        "dependencies",
        "documentation",
        "domain",
        "integration_type",
        "iot_class",
        "issue_tracker",
        "name",
        "requirements",
        "version",
    ):
        assert key in manifest, f"manifest missing {key}"
    assert manifest["domain"] == "power_outages", "manifest domain"
    assert manifest["name"] == "Power Outages", "manifest name"
    assert manifest["config_flow"] is True
    assert manifest["codeowners"] == ["@marcpst"]
    assert isinstance(manifest["requirements"], list)
    assert manifest["documentation"] == "https://github.com/marcpst/ha-power-outages"
    assert manifest["issue_tracker"] == "https://github.com/marcpst/ha-power-outages/issues"
    assert manifest["integration_type"] == "hub" and manifest["iot_class"] == "local_push"
    version = manifest["version"]
    assert version == "3.3.3", "manifest version is 3.3.3"
    assert package["version"] == version, "package.json version matches manifest"
    assert hacs.get("name") == "Power Outages" and hacs.get("render_readme") is True
    assert hacs.get("homeassistant") == "2026.10.0", "minimum HA supports local brand assets"
    assert set(hacs) <= {
        "content_in_root",
        "country",
        "filename",
        "hacs",
        "hide_default_branch",
        "homeassistant",
        "persistent_directory",
        "render_readme",
        "zip_release",
        "name",
    }
    assert "filename" not in hacs and "content_in_root" not in hacs

    components = [
        entry.name
        for entry in (ROOT / "custom_components").iterdir()
        if entry.is_dir() and not entry.name.startswith(".") and entry.name != "__pycache__"
    ]
    assert components == ["power_outages"], "exactly one integration package"
    const_source = (PACKAGE / "const.py").read_text(encoding="utf-8")
    runtime_version = re.search(r'^VERSION\s*=\s*"([^"]+)"', const_source, re.MULTILINE)
    assert runtime_version and runtime_version.group(1) == version
    assert "CONFIG_ENTRY_MINOR_VERSION = 4" in const_source
    card_js = (PACKAGE / "frontend" / "power-outages-card.js").read_text(encoding="utf-8")
    assert f'const CARD_VERSION = "{version}";' in card_js
    assert "__PO_STYLES__" not in card_js and "data-card-version=" in card_js

    strings = load(PACKAGE / "strings.json")
    validate_translations(strings)
    validate_notifications(strings)

    for service in SERVICE_NAMES:
        assert service in strings["services"]
        for field in ("name", "description"):
            assert strings["services"][service].get(field)
        for language in ("en", "pl"):
            translated = load(PACKAGE / "translations" / f"{language}.json")["services"][service]
            assert translated.get("name") and translated.get("description")
    services_yaml = (PACKAGE / "services.yaml").read_text(encoding="utf-8")
    top_level = re.findall(r"^([a-z_]+):\s*$", services_yaml, re.MULTILINE)
    assert top_level == list(SERVICE_NAMES), "services.yaml describes exactly the four services"
    assert "Failed to load services.yaml for integration: power_outages" not in strings

    for module in list(PACKAGE.rglob("*.py")) + [ROOT / "scripts" / "validate_distribution.py"]:
        compile(module.read_text(encoding="utf-8"), str(module), "exec")

    validate_brand_assets()
    validate_showcase_assets()
    validate_readmes(version)
    validate_docs(version)
    for markdown in (
        "README.md",
        "README.pl.md",
        "CREDITS.md",
        "docs/TECHNICAL.md",
        "docs/MIGRATION.md",
        "docs/release-notes/1.1.0.en.md",
        "docs/release-notes/1.1.0.pl.md",
        "docs/release-notes/2.0.0.en.md",
        "docs/release-notes/2.0.0.pl.md",
        "docs/release-notes/2.0.1.en.md",
        "docs/release-notes/2.0.1.pl.md",
        "docs/release-notes/2.1.0.en.md",
        "docs/release-notes/2.1.0.pl.md",
        "docs/release-notes/2.2.0.en.md",
        "docs/release-notes/2.2.0.pl.md",
        "docs/release-notes/2.2.1.en.md",
        "docs/release-notes/2.2.1.pl.md",
        "docs/release-notes/3.0.0.en.md",
        "docs/release-notes/3.0.0.pl.md",
        "docs/release-notes/3.1.0.en.md",
        "docs/release-notes/3.1.0.pl.md",
        "docs/release-notes/3.1.1.en.md",
        "docs/release-notes/3.1.1.pl.md",
        "docs/release-notes/3.1.2.en.md",
        "docs/release-notes/3.1.2.pl.md",
        "docs/release-notes/3.1.3.en.md",
        "docs/release-notes/3.1.3.pl.md",
        "docs/release-notes/3.1.4.en.md",
        "docs/release-notes/3.1.4.pl.md",
        "docs/release-notes/3.1.5.en.md",
        "docs/release-notes/3.1.5.pl.md",
        "docs/release-notes/3.2.0.en.md",
        "docs/release-notes/3.2.0.pl.md",
        "docs/release-notes/3.2.1.en.md",
        "docs/release-notes/3.2.1.pl.md",
        "docs/release-notes/3.2.2.en.md",
        "docs/release-notes/3.2.2.pl.md",
        "docs/release-notes/3.3.0.en.md",
        "docs/release-notes/3.3.0.pl.md",
        "docs/release-notes/3.3.1.en.md",
        "docs/release-notes/3.3.1.pl.md",
        "docs/release-notes/3.3.2.en.md",
        "docs/release-notes/3.3.2.pl.md",
        "docs/release-notes/3.3.3.en.md",
        "docs/release-notes/3.3.3.pl.md",
    ):
        check_local_markdown_links(markdown)
    for screenshot in (
        MAIN_SCREENSHOT,
        FALLBACK_SCREENSHOT,
        "docs/images/power-outages-3.1.2-history-after-refresh.png",
        "docs/images/power-outages-3.1.2-mobile-clock-refresh.png",
        "docs/images/power-outages-3.1-halcyon-dark-outage.png",
        "docs/images/power-outages-3.1-halcyon-light.png",
        "docs/images/power-outages-3.1-ha-default-dark.png",
        "docs/images/power-outages-3.1-hidden-tile.png",
        "docs/images/power-outages-3.1-custom-order.png",
        "docs/images/power-outages-halcyon-light.png",
        "docs/images/power-outages-ha-default-dark.png",
        "docs/images/power-outages-runtime-editor-halcyon.png",
        "docs/images/power-outages-runtime-editor-ha-light.png",
        "docs/images/power-outages-runtime-editor-ha-dark.png",
        "docs/images/power-outages-editor-mobile.png",
        "docs/images/power-outages-soc-single.png",
        "docs/images/power-outages-soc-multiple.png",
        "docs/images/power-outages-notifications-outage-restore.png",
    ):
        validate_screenshot(screenshot)
    for screenshot in (
        "docs/images/power-outages-3.1-runtime-normal.png",
        "docs/images/power-outages-3.1-runtime-outage.png",
        "docs/images/power-outages-3.1-availability-panel.png",
        "docs/images/power-outages-3.1-statistics-panel.png",
        "docs/images/power-outages-3.1-editor-visibility-order.png",
        "docs/images/power-outages-3.1.1-source-outage-tiles.png",
        "docs/images/power-outages-3.1.1-runtime-expanded.png",
        "docs/images/power-outages-3.1.1-runtime-collapsed.png",
        "docs/images/power-outages-3.1.1-availability-panel.png",
        "docs/images/power-outages-3.1.1-statistics-panel.png",
        "docs/images/power-outages-3.1.2-history-expanded.png",
        "docs/images/power-outages-3.1.2-availability-halcyon-dark.png",
        "docs/images/power-outages-3.1.2-availability-halcyon-light.png",
        "docs/images/power-outages-3.1.2-availability-ha-default-dark.png",
        "docs/images/power-outages-3.1.2-availability-ha-default-light.png",
        "docs/images/power-outages-3.1.2-availability-mobile.png",
        "docs/images/power-outages-3.1.3-availability-50-50.png",
        "docs/images/power-outages-3.1.3-availability-rings-order.png",
        "docs/images/power-outages-3.1.3-availability-hover-today.png",
        "docs/images/power-outages-3.1.3-availability-hover-month.png",
        "docs/images/power-outages-3.1.3-availability-hover-year.png",
        "docs/images/power-outages-3.1.3-availability-values-counts.png",
        "docs/images/power-outages-3.1.3-statistics-headers.png",
        "docs/images/power-outages-3.1.3-last-outage-duration.png",
        "docs/images/power-outages-3.1.4-availability.png",
        "docs/images/power-outages-3.1.4-availability-captions.png",
        "docs/images/power-outages-3.1.4-statistics-2plus1.png",
        "docs/images/power-outages-3.1.4-statistics-2plus1-light.png",
        "docs/images/power-outages-3.1.5-history-header.png",
        "docs/images/power-outages-3.1.5-history-expanded.png",
        "docs/images/power-outages-3.1.5-availability.png",
        "docs/images/power-outages-3.1.5-availability-rings.png",
        "docs/images/power-outages-3.2.0-availability-halcyon-dark.png",
        "docs/images/power-outages-3.2.0-availability-halcyon-light.png",
        "docs/images/power-outages-3.2.0-average-tile.png",
        "docs/images/power-outages-3.2.0-average-dialog-mobile.png",
        "docs/images/power-outages-3.2.0-ha-default-light.png",
        "docs/images/power-outages-3.2.1-average-tile.png",
    ):
        validate_screenshot(screenshot, min_width=500, min_height=180, min_bytes=5_000)
    for screenshot in (
        "docs/images/power-outages-3.1.5-last.png",
        "docs/images/power-outages-3.1.5-average-chart.png",
        "docs/images/power-outages-3.1.5-total.png",
    ):
        validate_screenshot(screenshot, min_width=500, min_height=180, min_bytes=5_000)
    for screenshot in (
        "docs/images/power-outages-3.2.0-availability-hover.png",
        "docs/images/power-outages-3.2.1-availability-halcyon-dark.png",
        "docs/images/power-outages-3.2.1-availability-halcyon-light.png",
        "docs/images/power-outages-3.2.1-availability-bottom-margin.png",
        "docs/images/power-outages-3.2.1-availability-hover.png",
        "docs/images/power-outages-3.2.2-availability-margin-halcyon-dark-640.png",
        "docs/images/power-outages-3.2.2-availability-margin-halcyon-dark-390.png",
        "docs/images/power-outages-3.2.2-availability-margin-halcyon-dark-360.png",
        "docs/images/power-outages-3.2.2-availability-margin-halcyon-light-640.png",
        "docs/images/power-outages-3.2.2-availability-margin-halcyon-light-390.png",
        "docs/images/power-outages-3.2.2-availability-margin-halcyon-light-360.png",
        "docs/images/power-outages-3.3.0-runtime-expanded-halcyon-dark.png",
        "docs/images/power-outages-3.3.0-runtime-collapsed-halcyon-light.png",
        "docs/images/power-outages-3.3.0-runtime-arrows-compare.png",
        "docs/images/power-outages-3.3.0-runtime-mobile.png",
        "docs/images/power-outages-3.3.0-runtime-desktop.png",
        "docs/images/power-outages-3.3.1-layout-editor-halcyon-dark-640.png",
        "docs/images/power-outages-3.3.1-layout-editor-halcyon-light-390.png",
        "docs/images/power-outages-3.3.1-layout-editor-ha-default-dark-360.png",
        "docs/images/power-outages-3.3.1-layout-editor-ha-default-light-1440.png",
    ):
        validate_screenshot(screenshot, min_width=500, min_height=180, min_bytes=10_000)
    for screenshot in (
        "docs/images/power-outages-3.1.2-history-icon.png",
        "docs/images/power-outages-3.1.2-history-collapsed.png",
        "docs/images/power-outages-3.1.5-history-collapsed.png",
    ):
        validate_screenshot(screenshot, min_width=500, min_height=100, min_bytes=4_000)
    mobile_png = (ROOT / "docs" / "images" / "power-outages-editor-mobile.png").read_bytes()
    assert int.from_bytes(mobile_png[16:20], "big") <= 600, (
        "mobile editor screenshot uses mobile width"
    )

    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert f"## {version} — " in changelog, "CHANGELOG current version"
    assert (
        f"[{version}]: https://github.com/marcpst/ha-power-outages/releases/tag/v{version}"
        in changelog
    ), "CHANGELOG links current release"
    assert "per-card" in changelog.lower() or "card" in changelog
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for pattern in (
        ".env",
        "secrets.yaml",
        ".storage/",
        "*.db",
        "*.log",
        "node_modules/",
        "__pycache__/",
    ):
        assert pattern in gitignore
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "pytest" in ci and "validate_distribution.py" in ci and "npm run check" in ci
    package_check = package["scripts"]["check"]
    assert "npm run validate" in package_check and "npm test" in package_check
    assert "tests/card-runtime.cjs" in package["scripts"]["test"]
    assert "tests/card-functional.cjs" in package["scripts"]["test"]

    entity_count = len(set(strings["entity"]["sensor"]) | set(strings["entity"]["binary_sensor"]))
    print(
        f"OK Power Outages {version}: manifest, hacs.json, translations "
        f"({entity_count} entities, 4 services, 4 notification kinds), services.yaml, "
        "brand assets, bilingual docs, local links, synthetic screenshots, migration guide "
        "and Python syntax validated"
    )


if __name__ == "__main__":
    main()
