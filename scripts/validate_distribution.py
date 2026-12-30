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
    "CHANGELOG.md",
    "LICENSE",
    "hacs.json",
    "package.json",
    "pyproject.toml",
    "requirements-dev.txt",
    ".gitignore",
    "docs/MIGRATION.md",
    ".github/workflows/ci.yml",
    "src/power-outages-card.js",
    "src/power-outages-card.css",
    "scripts/build-card.cjs",
    "scripts/validate-card.cjs",
    "tests/card-functional.cjs",
    "tests/conftest.py",
    "tests/legacy_reference.py",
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
    "sensor.py",
    "services.py",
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

REQUIRED_README_SENTENCE = (
    "Halcyon is optional. Power Outages Card works without Halcyon and uses "
    "Home Assistant-compatible fallback styles."
)


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def key_shape(value: object) -> object:
    """Recursively compare key structure of translation dictionaries."""
    if isinstance(value, dict):
        return {key: key_shape(item) for key, item in value.items()}
    return type(value).__name__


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
        "history",
        "ongoing",
        "backup_power",
        "grid_available",
    }
    assert entity_keys == expected_entities, "translated entity keys match implemented entities"
    for service in ("start_outage", "end_outage", "import_events", "export_events"):
        assert service in strings["services"], f"service translation present: {service}"

    icon = (PACKAGE / "brand" / "icon.png").read_bytes()
    assert icon[:8] == b"\x89PNG\r\n\x1a\n" and icon[12:16] == b"IHDR", "brand icon PNG header"
    width, height = struct.unpack(">II", icon[16:24])
    assert (width, height) == (256, 256), "brand icon is 256x256"
    for module in list(PACKAGE.rglob("*.py")) + [ROOT / "scripts" / "validate_distribution.py"]:
        compile(module.read_text(encoding="utf-8"), str(module), "exec")

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert REQUIRED_README_SENTENCE in readme, "README optional-Halcyon contract"
    for entity_id in (
        "sensor.power_outages_power_source",
        "binary_sensor.power_outages_grid_available",
        "custom:power-outages-card",
    ):
        assert entity_id in readme, f"README documents {entity_id}"
    readme_pl = (ROOT / "README.pl.md").read_text(encoding="utf-8")
    assert REQUIRED_README_SENTENCE in readme_pl, (
        "Polish README includes the optional-Halcyon contract"
    )
    migration = (ROOT / "docs" / "MIGRATION.md").read_text(encoding="utf-8")
    for section in (
        "## Legacy solution audit",
        "## Entity mapping",
        "## Data migration",
        "## Cutover procedure",
        "## Rollback",
        "## Automation and notification migration",
    ):
        assert section in migration, f"migration guide section: {section}"
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert f"## {version} — " in changelog, "CHANGELOG current version"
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
        f"({len(entity_keys)} entities, 4 services), brand icon, documentation, "
        "migration guide and Python syntax validated"
    )


if __name__ == "__main__":
    main()
