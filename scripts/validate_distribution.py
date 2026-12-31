#!/usr/bin/env python3
"""Release integrity checks for the Power Outages integration repository."""

from __future__ import annotations

import json
import re
import struct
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
    "docs/release-notes/1.1.0.en.md",
    "docs/release-notes/1.1.0.pl.md",
    "docs/release-notes/2.0.0.en.md",
    "docs/release-notes/2.0.0.pl.md",
    "docs/release-notes/2.0.1.en.md",
    "docs/release-notes/2.0.1.pl.md",
    ".github/workflows/ci.yml",
    "src/power-outages-card.js",
    "src/power-outages-card.css",
    "scripts/build-card.cjs",
    "scripts/validate-card.cjs",
    "tests/card-functional.cjs",
    "tests/conftest.py",
    "tests/legacy_reference.py",
    "tests/test_notifications.py",
    "tests/test_services_yaml.py",
    "tests/test_card_browser_visual.py",
    "tests/fixtures/theme_profiles.json",
)

REQUIRED_MODULES = (
    "__init__.py",
    "binary_sensor.py",
    "config_flow.py",
    "const.py",
    "diagnostics.py",
    "discovery.py",
    "entity.py",
    "frontend.py",
    "manager.py",
    "manifest.json",
    "notifications.py",
    "sensor.py",
    "services.py",
    "services.yaml",
    "stats.py",
    "strings.json",
    "translations/en.json",
    "translations/pl.json",
    "brand/icon.png",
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
MAIN_SCREENSHOT = "docs/images/power-outages-halcyon.png"
FALLBACK_SCREENSHOT = "docs/images/power-outages-home-assistant.png"
README_EN_SECTIONS = (
    "# Power Outages",
    "## What you get",
    "## Installation",
    "### Requirements",
    "### HACS or Home Assistant Marketplace",
    "### Manual installation",
    "## Configuration",
    "## Battery runtime",
    "## Add the card to your dashboard",
    "## Appearance",
    "## Notifications",
    "## FAQ and troubleshooting",
    "## Updating",
    "## Credits",
    "## License",
)
README_PL_SECTIONS = (
    "# Power Outages",
    "## Najważniejsze funkcje",
    "## Instalacja",
    "### Wymagania",
    "### HACS lub Home Assistant Marketplace",
    "### Instalacja ręczna",
    "## Konfiguracja",
    "## Czas podtrzymania",
    "## Dodanie karty do dashboardu",
    "## Wygląd",
    "## Powiadomienia",
    "## Najczęstsze pytania i rozwiązywanie problemów",
    "## Aktualizacja",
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


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def key_shape(value: object) -> object:
    """Recursively compare key structure of translation dictionaries."""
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


def validate_screenshot(relative_path: str) -> None:
    data = (ROOT / relative_path).read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"{relative_path}: PNG signature"
    offset = 8
    chunks: list[tuple[str, int]] = []
    while offset < len(data):
        length = struct.unpack(">I", data[offset : offset + 4])[0]
        kind = data[offset + 4 : offset + 8].decode("ascii")
        chunks.append((kind, length))
        offset += 12 + length
    assert offset == len(data), f"{relative_path}: truncated PNG"
    kinds = [kind for kind, _ in chunks]
    assert kinds[0] == "IHDR" and kinds[-1] == "IEND", f"{relative_path}: PNG structure"
    unexpected_chunks = sorted(set(kinds) - {"IHDR", "IDAT", "IEND"})
    assert not unexpected_chunks, f"{relative_path}: unexpected metadata chunks {unexpected_chunks}"
    width, height = struct.unpack(">II", data[16:24])
    assert (width, height) == (2560, 1440), (
        f"{relative_path}: 2560x1440 screenshot, got {width}x{height}"
    )
    assert 80_000 < len(data) < 350_000, (
        f"{relative_path}: optimised file size, got {len(data)} bytes"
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
    assert manifest["config_flow"] is True, "manifest config_flow"
    assert manifest["codeowners"] == ["@marcpst"], "manifest codeowners"
    assert isinstance(manifest["requirements"], list), "manifest requirements list"
    assert manifest["documentation"] == "https://github.com/marcpst/ha-power-outages", (
        "documentation URL"
    )
    assert manifest["issue_tracker"] == "https://github.com/marcpst/ha-power-outages/issues", (
        "issue tracker URL"
    )
    assert manifest["integration_type"] == "hub" and manifest["iot_class"] == "local_push", (
        "integration type and IoT class"
    )
    version = manifest["version"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", version), "manifest SemVer"
    assert package["version"] == version, "package.json version matches manifest"
    assert hacs.get("name") == "Power Outages" and hacs.get("render_readme") is True, (
        "hacs.json name/render_readme"
    )
    assert re.fullmatch(r"\d{4}\.\d+\.\d+", hacs.get("homeassistant", "")), (
        "hacs.json minimum Home Assistant version"
    )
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
    }, "hacs.json keys"
    assert "filename" not in hacs and "content_in_root" not in hacs, (
        "integration repository uses custom_components layout"
    )

    components = [
        entry.name
        for entry in (ROOT / "custom_components").iterdir()
        if entry.is_dir() and not entry.name.startswith(".") and entry.name != "__pycache__"
    ]
    assert components == ["power_outages"], "exactly one integration package"
    const_source = (PACKAGE / "const.py").read_text(encoding="utf-8")
    runtime_version = re.search(r'^VERSION\s*=\s*"([^"]+)"', const_source, re.MULTILINE)
    assert runtime_version and runtime_version.group(1) == version, (
        "runtime VERSION matches manifest"
    )
    card_js = (PACKAGE / "frontend" / "power-outages-card.js").read_text(encoding="utf-8")
    assert f'const CARD_VERSION = "{version}";' in card_js, "bundled card version matches manifest"
    assert "__PO_STYLES__" not in card_js and "data-card-version=" in card_js, (
        "bundled card is built"
    )

    strings = load(PACKAGE / "strings.json")
    for language in ("en", "pl"):
        translated = load(PACKAGE / "translations" / f"{language}.json")
        assert key_shape(translated) == key_shape(strings), (
            f"translation {language} key structure matches strings.json"
        )
    entity_keys = set(strings["entity"]["sensor"]) | set(strings["entity"]["binary_sensor"])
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
    assert entity_keys == expected_entities, "translated entity keys match implemented entities"
    runtime_step_fields = {
        "runtime_sensor": ("runtime_entity",),
        "runtime_load": ("load_power_entity",),
        "runtime_battery": ("battery_soc_entity", "battery_capacity_kwh"),
        "runtime_calculation": ("battery_min_soc", "battery_efficiency"),
    }
    for category in ("config", "options"):
        first_step_name = "user" if category == "config" else "init"
        first_step = strings[category]["step"][first_step_name]
        assert "battery_runtime_mode" in first_step["data"], (
            f"{category} translates battery runtime mode"
        )
        assert "battery_runtime_mode" in first_step["data_description"], (
            f"{category} describes battery runtime mode"
        )
        for step_name, fields in runtime_step_fields.items():
            step = strings[category]["step"].get(step_name)
            assert isinstance(step, dict), f"{category} has step {step_name}"
            assert step.get("title") and step.get("description"), (
                f"{category} step {step_name} has title and description"
            )
            for field_name in fields:
                assert field_name in step["data"], (
                    f"{category} step {step_name} translates {field_name}"
                )
                assert field_name in step["data_description"], (
                    f"{category} step {step_name} describes {field_name}"
                )
        for error_key in (
            "invalid_mode",
            "invalid_unit",
            "invalid_value",
            "invalid_capacity",
            "invalid_min_soc",
            "invalid_efficiency",
        ):
            assert error_key in strings[category]["error"], f"{category} error {error_key}"
        for language in ("en", "pl"):
            translated = load(PACKAGE / "translations" / f"{language}.json")[category]
            translated_first = translated["step"][first_step_name]
            for field_name in first_step["data"]:
                assert translated_first["data"].get(field_name), (
                    f"{category} {language} label {field_name}"
                )
            for step_name, fields in runtime_step_fields.items():
                translated_step = translated["step"].get(step_name, {})
                assert translated_step.get("title") and translated_step.get("description"), (
                    f"{category} {language} step {step_name} localized"
                )
                for field_name in fields:
                    assert translated_step.get("data", {}).get(field_name), (
                        f"{category} {language} step {step_name} label {field_name}"
                    )
                    assert translated_step.get("data_description", {}).get(field_name), (
                        f"{category} {language} step {step_name} description {field_name}"
                    )
    selector_options = (
        strings.get("selector", {}).get("battery_runtime_mode", {}).get("options", {})
    )
    assert set(selector_options) == {"sensor", "estimate", "disabled"}, (
        "battery runtime mode selector options"
    )
    for language in ("en", "pl"):
        translated_selector = (
            load(PACKAGE / "translations" / f"{language}.json")
            .get("selector", {})
            .get("battery_runtime_mode", {})
            .get("options", {})
        )
        assert set(translated_selector) == {"sensor", "estimate", "disabled"}, (
            f"battery runtime mode selector {language}"
        )
        assert all(str(value).strip() for value in translated_selector.values()), (
            f"battery runtime mode selector {language} labels"
        )
    for service in SERVICE_NAMES:
        assert service in strings["services"], f"service translation present: {service}"
        for field in ("name", "description"):
            assert strings["services"][service].get(field), f"service {service} localized {field}"
        for language in ("en", "pl"):
            translated_service = load(PACKAGE / "translations" / f"{language}.json")["services"][
                service
            ]
            assert translated_service.get("name") and translated_service.get("description"), (
                f"service {service} has {language} name and description"
            )

    strings_notifications = strings.get("notifications")
    assert isinstance(strings_notifications, dict), "notifications translations present"
    assert set(strings_notifications) == set(NOTIFICATION_KINDS), "all notification kinds"
    for kind in NOTIFICATION_KINDS:
        assert set(strings_notifications[kind]) == set(NOTIFICATION_FIELDS), (
            f"notification {kind} fields"
        )
        for field in NOTIFICATION_FIELDS:
            english = strings_notifications[kind][field]
            assert isinstance(english, str) and english.strip(), f"{kind}.{field} text"
            for language in ("en", "pl"):
                translated = load(PACKAGE / "translations" / f"{language}.json")["notifications"]
                value = translated[kind][field]
                assert isinstance(value, str) and value.strip(), f"{kind}.{field} {language} text"
                assert placeholders(value) == placeholders(english), (
                    f"{kind}.{field} {language} placeholders match English"
                )
    english_catalog = load(PACKAGE / "translations" / "en.json")["notifications"]
    polish_catalog = load(PACKAGE / "translations" / "pl.json")["notifications"]
    assert english_catalog == strings_notifications, "strings.json matches English catalog"
    assert polish_catalog != english_catalog, "Polish notification catalog is translated"

    services_yaml = (PACKAGE / "services.yaml").read_text(encoding="utf-8")
    top_level = re.findall(r"^([a-z_]+):\s*$", services_yaml, re.MULTILINE)
    assert top_level == list(SERVICE_NAMES), "services.yaml describes exactly the four services"
    assert "Failed to load services.yaml for integration: power_outages" not in strings

    icon = (PACKAGE / "brand" / "icon.png").read_bytes()
    assert icon[:8] == b"\x89PNG\r\n\x1a\n" and icon[12:16] == b"IHDR", "brand icon PNG header"
    width, height = struct.unpack(">II", icon[16:24])
    assert (width, height) == (256, 256), "brand icon is 256x256"
    for module in list(PACKAGE.rglob("*.py")) + [ROOT / "scripts" / "validate_distribution.py"]:
        compile(module.read_text(encoding="utf-8"), str(module), "exec")

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    readme_pl = (ROOT / "README.pl.md").read_text(encoding="utf-8")
    markdown_headings = lambda text: [  # noqa: E731
        f"{'#' * level} {name}" for level, name in headings(text)
    ]
    assert markdown_headings(readme) == list(README_EN_SECTIONS), (
        "English README follows the user-guide structure"
    )
    assert markdown_headings(readme_pl) == list(README_PL_SECTIONS), (
        "Polish README follows the matching user-guide structure"
    )
    assert [level for level, _ in headings(readme)] == [
        level for level, _ in headings(readme_pl)
    ], "English and Polish README have identical section depth"
    for name, text in (("README.md", readme), ("README.pl.md", readme_pl)):
        assert version in text, f"{name} documents version {version}"
        assert f"]({MAIN_SCREENSHOT})" in text, f"{name} uses main Halcyon screenshot"
        assert f"]({FALLBACK_SCREENSHOT})" in text, (
            f"{name} uses Home Assistant fallback screenshot"
        )
        assert f"]({HALCYON_REPO})" in text, f"{name} credits Halcyon with repository link"
        assert "[docs/TECHNICAL.md](docs/TECHNICAL.md)" in text, f"{name} links technical reference"
        assert "[CREDITS.md](CREDITS.md)" in text, f"{name} links credits"
        assert text.count("```") == 2, f"{name} contains one compact optional YAML example"
        for internal in ("## Entities", "## Services", "## Architecture", "## Development"):
            assert internal not in text, f"{name} omits internal section {internal}"
        assert "custom:power-outages-card" in text, f"{name} shows the card type in optional YAML"
    assert "Halcyon is optional" in readme and "Halcyon jest opcjonalny" in readme_pl
    credits = (ROOT / "CREDITS.md").read_text(encoding="utf-8")
    assert HALCYON_REPO in credits and "M1ck0" in credits and MAIN_SCREENSHOT in credits, (
        "CREDITS.md attributes Halcyon with repository, author and screenshot"
    )
    assert "not bundled with, modified by or required" in credits, "Halcyon credit scope"
    tech = (ROOT / "docs" / "TECHNICAL.md").read_text(encoding="utf-8")
    for needle in (
        "hass.config.language",
        'language == "pl"',
        "English",
        "fallback",
        "resolve_notification_language()",
        "async_get_translations",
        "services.yaml",
        "custom:power-outages-card",
        "23 token profiles",
        "CREDITS.md",
        "battery_runtime",
        "estimate_runtime(",
        "battery_runtime_mode",
        "Deye",
        "Load Power",
        "stale",
        "20 sensors",
        "Options Flow",
        "no_load",
    ):
        assert needle in tech, f"technical reference documents {needle}"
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
    ):
        assert section in migration, f"migration guide section: {section}"
    assert "1.0.0" not in migration, "migration guide does not describe stale version as current"
    for language in ("en", "pl"):
        notes = (ROOT / "docs" / "release-notes" / f"{version}.{language}.md").read_text(
            encoding="utf-8"
        )
        assert notes.startswith(f"# Power Outages {version}"), f"{language} release notes title"
        assert HALCYON_REPO in notes and MAIN_SCREENSHOT.split("docs/", 1)[1] in notes, (
            f"{language} release notes credit Halcyon and link screenshot"
        )
        assert "736" in notes and "23" in notes, f"{language} release notes test summary"
        assert f"v{version}" in notes, f"{language} release notes link release"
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
    ):
        check_local_markdown_links(markdown)
    for screenshot in (MAIN_SCREENSHOT, FALLBACK_SCREENSHOT):
        validate_screenshot(screenshot)
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert f"## {version} — " in changelog, "CHANGELOG current version"
    assert (
        f"[{version}]: https://github.com/marcpst/ha-power-outages/releases/tag/v{version}"
        in changelog
    ), "CHANGELOG links current release"
    for relative in (
        "README.md",
        "README.pl.md",
        "docs/TECHNICAL.md",
        "docs/MIGRATION.md",
        f"docs/release-notes/{version}.en.md",
        f"docs/release-notes/{version}.pl.md",
    ):
        text = (ROOT / relative).read_text(encoding="utf-8")
        assert f"v{version}" in text or version in text, f"{relative} references version {version}"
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
        assert pattern in gitignore, f".gitignore protects {pattern}"
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert (
        "pytest" in ci
        and "validate_distribution.py" in ci
        and ("validate-card.cjs" in ci or "npm run check" in ci)
    ), "CI runs Python and card validation"

    print(
        f"OK Power Outages {version}: manifest, hacs.json, translations "
        f"({len(entity_keys)} entities, 4 services, 4 notification kinds), services.yaml, "
        "brand icon, bilingual docs, local links, synthetic screenshots, migration guide "
        "and Python syntax validated"
    )


if __name__ == "__main__":
    main()
