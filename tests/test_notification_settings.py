"""Unit tests for configurable notification validation, templates and payloads."""

from __future__ import annotations

import pytest

from custom_components.power_outages.notification_settings import (
    DEFAULT_SETTINGS,
    build_configured_payload,
    default_notification_settings,
    normalize_notification_settings,
    normalize_runtime_settings,
    normalized_cycle_state,
    render_template_text,
)


def _raw_threshold(**overrides):
    base = {
        "id": "soc-70",
        "name": "Reserve warning",
        "soc": 70,
        "title": "Battery {soc}%",
        "message": "Runtime: {runtime}",
        "icon": "mdi:battery-50",
        "priority": "high",
        "enabled": True,
    }
    base.update(overrides)
    return base


def test_defaults_are_independent_and_localized() -> None:
    pl = default_notification_settings("pl")
    en = default_notification_settings("en")
    assert pl["outage"]["title"] == "Awaria zasilania"
    assert en["outage"]["title"] == "Power outage"
    assert pl["restore"]["title"] == "Powrót zasilania"
    assert pl["soc_thresholds"] == []
    assert pl["soc_threshold"]["title"] == "Niski poziom baterii"
    assert en["soc_threshold"]["title"] == "Low battery"
    pl["outage"]["title"] = "changed"
    assert DEFAULT_SETTINGS["pl"]["outage"]["title"] == "Awaria zasilania"
    assert default_notification_settings("de")["outage"]["title"] == "Power outage"


def test_normalize_sorts_thresholds_descending_and_preserves_ids() -> None:
    normalized = normalize_notification_settings(
        {
            "outage": {"enabled": False, "title": " T ", "message": " M ", "icon": "mdi:x"},
            "restore": {"title": "Back", "message": "Online", "priority": "low"},
            "soc_thresholds": [
                _raw_threshold(id="low-id", soc=20),
                _raw_threshold(id="high-id", soc=80),
                _raw_threshold(id="mid-id", soc=50.5),
            ],
        },
        "en",
    )
    assert [entry["id"] for entry in normalized["soc_thresholds"]] == [
        "high-id",
        "mid-id",
        "low-id",
    ]
    assert [entry["soc"] for entry in normalized["soc_thresholds"]] == [80, 50.5, 20]
    assert normalized["outage"] == {
        "enabled": False,
        "title": "T",
        "message": "M",
        "icon": "mdi:x",
        "priority": "critical",
    }
    assert normalized["restore"]["priority"] == "low"


@pytest.mark.parametrize(
    "thresholds,message",
    [
        ([_raw_threshold(id="a", soc=50), _raw_threshold(id="b", soc=50)], "duplicate SOC"),
        (
            [_raw_threshold(id="a", soc=50), _raw_threshold(id="a", soc=40)],
            "duplicate notification",
        ),
        ([_raw_threshold(soc=-1)], "between 0 and 100"),
        ([_raw_threshold(soc=101)], "between 0 and 100"),
        ([_raw_threshold(soc="abc")], "must be a number"),
        ([_raw_threshold(id="")], "id is invalid"),
        ([_raw_threshold(id="bad id")], "id is invalid"),
        ([_raw_threshold(priority="urgent")], "invalid priority"),
        ([_raw_threshold(enabled="yes")], "must be true or false"),
        ([_raw_threshold(title="")], "title is required"),
        ([_raw_threshold(message="")], "message is required"),
        ([_raw_threshold(), "not-an-object"], "must be an object"),
    ],
)
def test_threshold_validation_rejects_invalid_or_duplicate_entries(
    thresholds, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        normalize_notification_settings({"soc_thresholds": thresholds})


def test_disabled_threshold_may_have_empty_title_and_message() -> None:
    normalized = normalize_notification_settings(
        {"soc_thresholds": [_raw_threshold(enabled=False, title="", message="")]}
    )
    assert normalized["soc_thresholds"][0]["enabled"] is False
    assert normalized["soc_thresholds"][0]["title"] == ""


def test_invalid_top_level_shapes_rejected() -> None:
    for raw in (None, [], "x", 3):
        with pytest.raises(ValueError, match="must be an object"):
            normalize_notification_settings(raw)
    with pytest.raises(ValueError, match="must be an object"):
        normalize_notification_settings({"outage": []})
    with pytest.raises(ValueError, match="must be a list"):
        normalize_notification_settings({"soc_thresholds": {}})


def test_runtime_persistence_sanitizer_removes_old_model_fields() -> None:
    cleaned = normalize_runtime_settings(
        {
            "capacity_source": "manual",
            "capacity_value": "16",
            "capacity_unit": "kWh",
            "soc_entity": " sensor.battery ",
            "min_soc_source": "manual",
            "min_soc": 10,
            "max_soc_source": "manual",
            "max_soc": "100",
            "load_entity": "sensor.load",
            "profile": "deye_se_f16_c_lv",
            "modules": 2,
            "capacity_calculation": "voltage_ah",
            "capacity_ah": 314,
            "efficiency": 95,
            "efficiency_source": "default",
            "soc_source": "manual",
            "soc_value": 80,
        }
    )
    assert cleaned == {
        "capacity_source": "manual",
        "capacity_value": 16,
        "capacity_unit": "kWh",
        "soc_entity": "sensor.battery",
        "min_soc_source": "manual",
        "min_soc": 10,
        "max_soc_source": "manual",
        "max_soc": 100,
        "load_entity": "sensor.load",
    }


def test_template_replaces_known_variables_and_keeps_unknown_placeholders() -> None:
    text = "SOC {soc}% runtime {runtime}; {unknown} {broken.format} {}"
    rendered = render_template_text(
        text, {"soc": "80", "runtime": "05:36:00", "broken.format": "unused"}
    )
    assert rendered == "SOC 80% runtime 05:36:00; {unknown} {broken.format} {}"
    assert render_template_text("arbitrary { braces }", {}) == "arbitrary { braces }"


def test_payload_contains_optional_metadata_and_minimal_fallback() -> None:
    config = {
        "title": "Outage {soc}%",
        "message": "Runtime {runtime}",
        "icon": "mdi:power-plug-off",
        "priority": "high",
    }
    full, minimal = build_configured_payload(
        config, {"soc": "80", "runtime": "05:36:00"}, "generic_phone"
    )
    assert minimal == {"title": "Outage 80%", "message": "Runtime 05:36:00"}
    assert full["data"] == {"icon": "mdi:power-plug-off", "priority": "high"}

    critical, _ = build_configured_payload(
        {**config, "priority": "critical"}, {"soc": "80", "runtime": "—"}, "mobile_app_phone"
    )
    assert critical["data"]["push"] == {"interruption-level": "critical"}


def test_payload_without_optional_metadata_is_already_minimal() -> None:
    full, minimal = build_configured_payload(
        {"title": "T", "message": "M", "icon": "", "priority": ""}, {}, "notify_x"
    )
    assert full == minimal == {"title": "T", "message": "M"}


def test_normalized_cycle_state_rejects_corrupt_data() -> None:
    assert normalized_cycle_state(None) == {
        "cycle_id": None,
        "handled_ids": [],
        "last_soc": None,
    }
    assert normalized_cycle_state(
        {"cycle_id": 123, "handled_ids": ["a", "a", 3, ""], "last_soc": "bad"}
    ) == {"cycle_id": None, "handled_ids": ["a"], "last_soc": None}
    assert normalized_cycle_state({"cycle_id": "evt", "handled_ids": ["a"], "last_soc": 75.5}) == {
        "cycle_id": "evt",
        "handled_ids": ["a"],
        "last_soc": 75.5,
    }
    assert normalized_cycle_state({"last_soc": True})["last_soc"] is None
    assert normalized_cycle_state({"last_soc": 120})["last_soc"] is None
