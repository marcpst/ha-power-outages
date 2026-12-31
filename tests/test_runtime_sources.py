"""2.2 source-based battery storage recognition and runtime calculation."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.power_outages import runtime_api
from custom_components.power_outages.battery_profiles import (
    DEYE_SE_F16_C_LV,
    available_profiles,
    get_profile,
    match_profile_model,
    recognize_storage,
)
from custom_components.power_outages.const import DOMAIN
from custom_components.power_outages.runtime import (
    MAX_RUNTIME_INPUT_AGE_SECONDS,
    RUNTIME_STATUS_INVALID_CAPACITY,
    RUNTIME_STATUS_INVALID_EFFICIENCY,
    RUNTIME_STATUS_INVALID_ENTITY,
    RUNTIME_STATUS_INVALID_MIN_SOC,
    RUNTIME_STATUS_INVALID_MODULES,
    RUNTIME_STATUS_INVALID_TOPOLOGY,
    RUNTIME_STATUS_INVALID_UNIT,
    RUNTIME_STATUS_INVALID_VALUE,
    RUNTIME_STATUS_MISSING_CAPACITY,
    RUNTIME_STATUS_NO_LOAD,
    RUNTIME_STATUS_NOT_CONFIGURED,
    RUNTIME_STATUS_OK,
    RUNTIME_STATUS_SOC_BELOW_MIN,
    RUNTIME_STATUS_STALE_DATA,
    RUNTIME_STATUS_UNAVAILABLE,
    RUNTIME_STATUS_UNKNOWN_BATTERY_MODEL,
    RUNTIME_STATUS_UNKNOWN_DEVICE,
)

LOAD = "sensor.deye_falownik_load_power"
SOC = "sensor.deye_falownik_battery"
CAPACITY_ENTITY = "sensor.battery_bank_capacity"
CAPACITY_AH_ENTITY = "sensor.battery_pack_capacity_ah"
NOMINAL_VOLTAGE_ENTITY = "sensor.battery_nominal_voltage"
MODULE_ENERGY_ENTITY = "sensor.battery_module_energy"
MIN_SOC_ENTITY = "number.battery_shutdown_soc"
EFFICIENCY_ENTITY = "sensor.inverter_roundtrip_efficiency"
FROZEN = "2026-12-31 12:00:00+00:00"

INVERTER_MODEL = "SG0*LP3"
BATTERY_MODEL = "SE-F16-C LV"


def _set(
    hass: HomeAssistant, entity_id: str, value: Any, unit: str | None = None, **attrs: Any
) -> None:
    attributes = dict(attrs)
    if unit is not None:
        attributes["unit_of_measurement"] = unit
    hass.states.async_set(entity_id, str(value), attributes)


def _set_inputs(
    hass: HomeAssistant,
    *,
    load: Any = "2000",
    load_unit: str = "W",
    load_dc: str | None = "power",
    soc: Any = "80",
    soc_unit: str = "%",
) -> None:
    load_attrs: dict[str, Any] = {"state_class": "measurement"}
    if load_dc is not None:
        load_attrs["device_class"] = load_dc
    _set(hass, LOAD, load, load_unit, **load_attrs)
    _set(hass, SOC, soc, soc_unit, device_class="battery", state_class="measurement")


def _v2(**overrides: Any) -> dict[str, Any]:
    params: dict[str, Any] = {
        "mode": "calculated",
        "load_entity": LOAD,
        "soc_source": "entity",
        "soc_entity": SOC,
        "capacity_source": "auto",
        "profile": DEYE_SE_F16_C_LV.profile_id,
        "min_soc_source": "default",
        "efficiency_source": "default",
    }
    params.update(overrides)
    return params


def _manual(**overrides: Any) -> dict[str, Any]:
    params = _v2(capacity_source="manual", capacity_kwh=16, profile=None)
    params.pop("profile")
    params.update(overrides)
    return params


def _set_device(
    hass: HomeAssistant,
    entry_id: str,
    *,
    identifier: str,
    manufacturer: str | None = "Deye",
    model: str | None = None,
    name: str = "Deye - Falownik",
    via_device_id: str | None = None,
):
    registry = dr.async_get(hass)
    kwargs: dict[str, Any] = {
        "config_entry_id": entry_id,
        "identifiers": {("solarman", identifier)},
        "manufacturer": manufacturer,
        "model": model,
        "name": name,
    }
    if via_device_id is not None:
        kwargs["via_device_id"] = via_device_id
    return registry.async_get_or_create(**kwargs)


async def _entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, title="Power Outages", data={}, unique_id="synthetic")
    entry.add_to_hass(hass)
    await hass.async_block_till_done()
    return entry


def _assert_no_value(result: dict[str, Any], status: str) -> None:
    assert result["value"] is None
    assert result["status"] == status


def _hms(seconds: int) -> str:
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


# ---------------------------------------------------------------------------
# Pure profile database and recognition
# ---------------------------------------------------------------------------


def test_profile_database_contains_documented_deye_profile() -> None:
    profile = get_profile("deye_se_f16_c_lv")
    assert profile is DEYE_SE_F16_C_LV
    assert profile.manufacturer == "Deye"
    assert profile.model == "SE-F16-C LV"
    assert profile.chemistry == "LiFePO4"
    assert profile.nominal_voltage_v == pytest.approx(51.2)
    assert profile.nominal_capacity_ah == pytest.approx(314.0)
    assert profile.nominal_energy_kwh == pytest.approx(16.0768)
    assert profile.catalog_capacity_kwh == pytest.approx(16.0)
    assert profile.usable_energy_kwh == pytest.approx(14.4)
    assert profile.recommended_dod_percent == pytest.approx(90.0)
    assert profile.calculation_capacity_kwh == pytest.approx(16.0)
    assert profile.default_min_soc_percent == pytest.approx(10.0)
    assert profile.default_modules == 1
    assert profile.topology == "parallel"
    assert "16 kWh" in profile.capacity_basis
    assert "14.4 kWh" in profile.usable_energy_basis
    assert profile.sources
    assert get_profile("SE-F16-C LV") is DEYE_SE_F16_C_LV
    assert get_profile("SE-F16") is DEYE_SE_F16_C_LV
    assert get_profile("SE-F12") is None
    assert get_profile("SG0*LP3") is None
    assert [p["id"] for p in available_profiles()] == ["deye_se_f16_c_lv"]


def test_match_profile_model_requires_battery_identity_and_never_uses_inverter_model() -> None:
    assert match_profile_model("Deye", "SE-F16-C LV") is DEYE_SE_F16_C_LV
    assert match_profile_model("Deye", "SE-F16-C") is DEYE_SE_F16_C_LV
    assert match_profile_model("Deye", "SE-F16") is DEYE_SE_F16_C_LV
    assert match_profile_model("", "SE-F16-C LV") is DEYE_SE_F16_C_LV
    assert match_profile_model("Other", "SE-F16-C LV") is None
    # Deye inverter models must never be interpreted as a storage profile.
    for inverter_model in ("SUN-12K-SG05LP3-EU-SM2", "SG0*LP3", "SUN-5K-SG04LP1"):
        assert match_profile_model("Deye", inverter_model) is None


def test_recognizes_deye_inverter_without_inferring_battery_model() -> None:
    devices = [
        SimpleNamespace(
            id="inv",
            manufacturer="Deye",
            model="SUN-12K-SG05LP3-EU-SM2",
            model_id=None,
            name="Deye inverter",
            via_device_id=None,
        )
    ]
    entities = [
        SimpleNamespace(
            entity_id="sensor.deye_falownik_load_power", device_id="inv", original_name="Load Power"
        ),
    ]
    result = recognize_storage(devices, entities, {})
    assert result["inverter_detected"] is True
    assert result["inverter"]["manufacturer"] == "Deye"
    assert result["inverter"]["model"] == "SUN-12K-SG05LP3-EU-SM2"
    assert result["recognized"] is False
    assert result["profile_id"] is None
    assert result["status"] == "unknown_battery_model"


def test_recognizes_deye_se_f16_c_battery_from_device_registry() -> None:
    devices = [
        SimpleNamespace(
            id="inv",
            manufacturer="Deye",
            model="SG0*LP3",
            model_id=None,
            name="Deye inverter",
            via_device_id=None,
        ),
        SimpleNamespace(
            id="bat",
            manufacturer="Deye",
            model="SE-F16-C LV",
            model_id=None,
            name="Deye battery",
            via_device_id="inv",
        ),
    ]
    result = recognize_storage(devices, [], {})
    assert result["recognized"] is True
    assert result["profile_id"] == "deye_se_f16_c_lv"
    assert result["manufacturer"] == "Deye"
    assert result["model"] == "SE-F16-C LV"
    assert result["source"] == "device_registry_model"
    assert result["modules_detected"] == 1
    assert result["modules_source"] == "battery_devices"
    assert result["status"] == "recognized"


def test_recognizes_battery_model_from_bms_attribute_and_entity_name() -> None:
    states = {
        "sensor.deye_falownik_battery_1": SimpleNamespace(
            state="80", attributes={"battery_model": "SE-F16-C LV", "battery_manufacturer": "Deye"}
        )
    }
    result = recognize_storage([], [], states)
    assert result["recognized"] is True
    assert result["profile_id"] == "deye_se_f16_c_lv"
    assert result["source"] == "bms_attribute"

    entities = [
        SimpleNamespace(
            entity_id="sensor.custom_battery_soc",
            device_id="bat",
            original_name="Battery SE-F16-C LV",
        )
    ]
    devices = [SimpleNamespace(id="bat", manufacturer="Deye", model=None, via_device_id="inv")]
    entity_result = recognize_storage(devices, entities, {})
    assert entity_result["recognized"] is True
    assert entity_result["source"] == "bms_entity_name"


def test_unknown_and_real_domestic_devices_are_not_mistaken_for_batteries() -> None:
    devices = [
        SimpleNamespace(id="dish", manufacturer="Bosch", model="Dishwasher", via_device_id=None),
        SimpleNamespace(
            id="plug", manufacturer="Shelly", model="Shelly Plug S Gen3", via_device_id=None
        ),
        SimpleNamespace(id="inv", manufacturer="Deye", model="SG0*LP3", via_device_id=None),
        SimpleNamespace(id="bat", manufacturer="Deye", model=None, via_device_id="inv"),
    ]
    entities = [
        SimpleNamespace(
            entity_id="sensor.bosch_dishwasher_battery", device_id="dish", original_name="Battery"
        ),
        SimpleNamespace(
            entity_id="sensor.shelly_plug_energy", device_id="plug", original_name="Energy"
        ),
        SimpleNamespace(
            entity_id="sensor.deye_falownik_load_power", device_id="inv", original_name="Load Power"
        ),
        SimpleNamespace(
            entity_id="sensor.deye_falownik_battery_1", device_id="bat", original_name="Battery 1"
        ),
        SimpleNamespace(
            entity_id="sensor.deye_falownik_battery_1_capacity",
            device_id="bat",
            original_name="Battery 1 Capacity",
        ),
    ]
    states = {
        "sensor.md": SimpleNamespace(state="Dishwasher", attributes={"model": "Dishwasher"}),
        "sensor.bosch_dishwasher_battery": SimpleNamespace(
            state="90", attributes={"model": "Dishwasher"}
        ),
    }
    result = recognize_storage(devices, entities, states)
    assert result["inverter_detected"] is True
    assert result["battery_detected"] is True
    assert result["recognized"] is False
    assert result["status"] == "unknown_battery_model"
    assert result["detected_models"] == []
    assert result["modules_detected"] == 1
    assert result["modules_source"] == "bms_pack_entities"


def test_no_device_information_reports_unknown_device() -> None:
    result = recognize_storage([], [], {})
    assert result["recognized"] is False
    assert result["status"] == "unknown_device"
    assert result["inverter_detected"] is False
    assert result["battery_detected"] is False
    assert result["modules_detected"] is None


def test_ambiguous_battery_models_are_not_guessed() -> None:
    devices = [
        SimpleNamespace(id="b1", manufacturer="Deye", model="SE-F16-C LV", via_device_id=None),
        SimpleNamespace(id="b2", manufacturer="Deye", model="SE-F12", via_device_id=None),
    ]
    result = recognize_storage(devices, [], {})
    assert result["recognized"] is False
    assert result["profile_id"] is None
    assert result["status"] == "ambiguous"
    assert result["ambiguous"] is True
    assert "SE-F12" in result["detected_models"]


def test_detects_multiple_modules_from_bms_pack_entities_and_attributes() -> None:
    entities = [
        SimpleNamespace(
            entity_id="sensor.deye_falownik_battery_1", device_id="inv", original_name="Battery 1"
        ),
        SimpleNamespace(
            entity_id="sensor.deye_falownik_battery_2", device_id="inv", original_name="Battery 2"
        ),
    ]
    result = recognize_storage([], entities, {})
    assert result["modules_detected"] == 2
    assert result["modules_source"] == "bms_pack_entities"

    states = {"sensor.bms": SimpleNamespace(state="80", attributes={"battery_count": 3})}
    attr_result = recognize_storage([], [], states)
    assert attr_result["modules_detected"] == 3
    assert attr_result["modules_source"] == "bms_attributes"


def test_missing_or_conflicting_module_count_is_not_guessed() -> None:
    states = {
        "sensor.bms_a": SimpleNamespace(state="80", attributes={"module_count": 2}),
        "sensor.bms_b": SimpleNamespace(state="80", attributes={"module_count": 3}),
    }
    result = recognize_storage([], [], states)
    assert result["modules_detected"] is None
    assert result["modules_source"] == "ambiguous"

    entity_result = recognize_storage(
        [], [], {"sensor.deye_falownik_battery_1": SimpleNamespace(state="80", attributes={})}
    )
    assert entity_result["modules_detected"] == 1
    pure_result = recognize_storage([], [], {})
    assert pure_result["modules_detected"] is None


# ---------------------------------------------------------------------------
# Capacity resolution: profile, entity, calculation, manual
# ---------------------------------------------------------------------------


async def test_profile_capacity_control_example_and_no_double_dod(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    result = runtime_api.calculate_runtime(hass, _v2())
    assert result["status"] == RUNTIME_STATUS_OK
    assert result["value"] == 19152
    assert _hms(result["value"]) == "05:19:12"
    assert result["available_energy_wh"] == pytest.approx(10640.0)
    assert result["capacity_kwh"] == pytest.approx(16.0)
    assert result["capacity_source"] == "profile"
    assert result["min_soc_percent"] == pytest.approx(10.0)
    assert result["efficiency_percent"] == pytest.approx(95.0)
    details = result["capacity_details"]
    assert details["profile_id"] == "deye_se_f16_c_lv"
    assert details["nominal_energy_kwh"] == pytest.approx(16.0768)
    assert details["catalog_capacity_kwh"] == pytest.approx(16.0)
    assert details["usable_energy_kwh"] == pytest.approx(14.4)
    assert details["calculation_capacity_kwh"] == pytest.approx(16.0)
    assert details["dod_applied_separately"] is False
    assert details["modules"] == 1
    assert details["topology"] == "parallel"
    assert details["selected_by_user"] is True
    assert result["profile"]["manufacturer"] == "Deye"
    assert result["profile"]["model"] == "SE-F16-C LV"
    assert result["sources"]["capacity"]["label_key"] == "device_profile"
    assert result["sources"]["soc"] == {
        "source": "entity",
        "label_key": "entity",
        "value": pytest.approx(80.0),
        "entity_id": SOC,
        "unit": "%",
        "manual": False,
        "static_warning": False,
    }
    assert result["sources"]["min_soc"]["source"] == "default"
    assert result["sources"]["efficiency"]["source"] == "default"
    assert result["sources"]["efficiency"]["manufacturer_measurement"] is False

    # At 100 % SOC, 10 % reserve and 100 % efficiency the accepted capacity
    # yields exactly the 14.4 kWh usable energy once, not 16 * 0.9 * 0.9.
    _set(hass, SOC, "100", "%", device_class="battery", state_class="measurement")
    once = runtime_api.calculate_runtime(hass, _v2(efficiency_source="manual", efficiency=100))
    assert once["status"] == RUNTIME_STATUS_OK
    assert once["available_energy_wh"] == pytest.approx(14400.0)
    assert once["available_energy_wh"] != pytest.approx(12960.0)


async def test_profile_auto_recognition_in_real_ha_registries(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    entry = await _entry(hass)
    # Inverter is exposed as Deye SG0*LP3, battery device has no model.
    inverter = _set_device(
        hass,
        entry.entry_id,
        identifier="inv",
        manufacturer="Deye",
        model=INVERTER_MODEL,
        name="Deye - Falownik",
    )
    _set_device(
        hass,
        entry.entry_id,
        identifier="bat",
        manufacturer="Deye",
        model=None,
        name="Deye - Battery",
        via_device_id=inverter.id,
    )
    auto = _v2()
    auto.pop("profile")
    result = runtime_api.calculate_runtime(hass, auto)
    assert result["status"] == RUNTIME_STATUS_UNKNOWN_BATTERY_MODEL
    assert result["value"] is None
    assert result["error_field"] == "profile"
    assert result["recognition"]["inverter_detected"] is True
    assert result["recognition"]["inverter"]["model"] == INVERTER_MODEL
    assert result["recognition"]["recognized"] is False
    assert result["profile"] is None

    # Once the battery device itself exposes the model, auto works.
    registry = dr.async_get(hass)
    battery_devices = [device for device in registry.devices if device.id != inverter.id]
    assert len(battery_devices) == 1
    registry.async_update_device(battery_devices[0].id, model=BATTERY_MODEL)
    recognized = runtime_api.calculate_runtime(hass, auto)
    assert recognized["status"] == RUNTIME_STATUS_OK
    assert recognized["value"] == 19152
    assert recognized["capacity_source"] == "profile"
    assert recognized["capacity_details"]["selected_by_user"] is False
    assert recognized["capacity_details"]["recognition_source"] == "device_registry_model"
    assert recognized["recognition"]["profile_id"] == "deye_se_f16_c_lv"


async def test_profile_selected_by_user_works_without_device_or_bms_data(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    result = runtime_api.calculate_runtime(hass, _v2())
    assert result["status"] == RUNTIME_STATUS_OK
    assert result["value"] == 19152
    assert result["recognition"]["status"] == "unknown_device"
    assert result["profile"]["model"] == "SE-F16-C LV"


async def test_auto_profile_without_any_device_reports_unknown_device(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    result = runtime_api.calculate_runtime(hass, _v2(profile=None))
    _assert_no_value(result, RUNTIME_STATUS_UNKNOWN_DEVICE)
    assert result["error_field"] == "profile"
    assert result["recognition"]["status"] == "unknown_device"


async def test_unknown_profile_id_is_rejected(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    result = runtime_api.calculate_runtime(hass, _v2(profile="not-a-battery"))
    _assert_no_value(result, RUNTIME_STATUS_UNKNOWN_BATTERY_MODEL)
    assert result["error_field"] == "profile"


async def test_profile_multiple_modules_and_override(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass, soc="100")
    params = _v2(modules=2, efficiency_source="manual", efficiency=100)
    result = runtime_api.calculate_runtime(hass, params)
    assert result["status"] == RUNTIME_STATUS_OK
    assert result["capacity_kwh"] == pytest.approx(32.0)
    assert result["available_energy_wh"] == pytest.approx(28800.0)  # 2 x 14.4 kWh, DoD once
    details = result["capacity_details"]
    assert details["modules"] == 2
    assert details["modules_source"] == "manual"
    assert details["nominal_energy_kwh"] == pytest.approx(32.1536)
    assert details["usable_energy_kwh"] == pytest.approx(28.8)
    assert details["topology"] == "parallel"

    # Profile supports parallel LV packs only; series complete 51.2 V packs is rejected.
    series = runtime_api.calculate_runtime(hass, _v2(modules=2, capacity_topology="series"))
    _assert_no_value(series, RUNTIME_STATUS_INVALID_TOPOLOGY)
    assert series["error_field"] == "capacity_topology"

    # Invalid module count is rejected rather than coerced.
    for bad in (0, -1, 65, 1.5, "abc"):
        invalid = runtime_api.calculate_runtime(hass, _v2(modules=bad))
        _assert_no_value(invalid, RUNTIME_STATUS_INVALID_MODULES)
        assert invalid["error_field"] == "modules"


async def test_profile_uses_detected_bms_module_count_without_double_counting(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass, soc="100")
    # Two pack SOC entities indicate two installed packs; registry has no model.
    _set(
        hass,
        "sensor.deye_falownik_battery_1",
        "100",
        "%",
        device_class="battery",
        state_class="measurement",
    )
    _set(
        hass,
        "sensor.deye_falownik_battery_2",
        "100",
        "%",
        device_class="battery",
        state_class="measurement",
    )
    result = runtime_api.calculate_runtime(hass, _v2(efficiency_source="manual", efficiency=100))
    assert result["status"] == RUNTIME_STATUS_OK
    assert result["recognition"]["modules_detected"] == 2
    assert result["capacity_kwh"] == pytest.approx(32.0)
    assert result["capacity_details"]["modules"] == 2
    assert result["capacity_details"]["modules_source"] == "bms"


async def test_capacity_entity_kwh_and_wh(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    _set(
        hass,
        CAPACITY_ENTITY,
        "14.4",
        "kWh",
        device_class="energy_storage",
        state_class="measurement",
    )
    result = runtime_api.calculate_runtime(
        hass, _v2(capacity_source="entity", capacity_entity=CAPACITY_ENTITY, profile=None)
    )
    assert result["status"] == RUNTIME_STATUS_OK
    assert result["capacity_kwh"] == pytest.approx(14.4)
    assert result["capacity_source"] == "entity"
    assert result["capacity_details"]["entity_id"] == CAPACITY_ENTITY
    assert result["capacity_details"]["capacity_basis_key"] == "entity_energy_capacity"
    assert result["sources"]["capacity"]["label_key"] == "entity"

    _set(
        hass,
        CAPACITY_ENTITY,
        "16000",
        "Wh",
        device_class="energy_storage",
        state_class="measurement",
    )
    wh = runtime_api.calculate_runtime(
        hass, _v2(capacity_source="entity", capacity_entity=CAPACITY_ENTITY, profile=None)
    )
    assert wh["status"] == RUNTIME_STATUS_OK
    assert wh["capacity_kwh"] == pytest.approx(16.0)


@pytest.mark.parametrize(
    ("value", "unit", "attrs", "status"),
    [
        ("16", "Ah", {"device_class": "energy_storage"}, RUNTIME_STATUS_INVALID_UNIT),
        ("80", "%", {"device_class": "battery"}, RUNTIME_STATUS_INVALID_UNIT),
        ("2000", "W", {"device_class": "power"}, RUNTIME_STATUS_INVALID_UNIT),
        ("16", "kWh", {"device_class": "power"}, RUNTIME_STATUS_INVALID_UNIT),
        (
            "16",
            "kWh",
            {"device_class": "energy", "state_class": "total_increasing"},
            RUNTIME_STATUS_INVALID_UNIT,
        ),
        ("0", "kWh", {"device_class": "energy_storage"}, RUNTIME_STATUS_INVALID_CAPACITY),
        ("-5", "kWh", {"device_class": "energy_storage"}, RUNTIME_STATUS_INVALID_CAPACITY),
        ("1000.1", "kWh", {"device_class": "energy_storage"}, RUNTIME_STATUS_INVALID_CAPACITY),
        ("unavailable", "kWh", {"device_class": "energy_storage"}, RUNTIME_STATUS_UNAVAILABLE),
    ],
)
async def test_capacity_entity_rejects_wrong_semantics_and_values(
    hass: HomeAssistant, freezer, value, unit, attrs, status
) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    _set(hass, CAPACITY_ENTITY, value, unit, **attrs)
    result = runtime_api.calculate_runtime(
        hass, _v2(capacity_source="entity", capacity_entity=CAPACITY_ENTITY, profile=None)
    )
    _assert_no_value(result, status)
    assert result["error_field"] == "capacity_entity"


async def test_capacity_entity_missing_or_invalid_reference(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    missing = runtime_api.calculate_runtime(hass, _v2(capacity_source="entity", profile=None))
    _assert_no_value(missing, RUNTIME_STATUS_MISSING_CAPACITY)
    assert missing["error_field"] == "capacity_entity"

    invalid = runtime_api.calculate_runtime(
        hass, _v2(capacity_source="entity", capacity_entity="bad id", profile=None)
    )
    _assert_no_value(invalid, RUNTIME_STATUS_INVALID_ENTITY)

    unavailable = runtime_api.calculate_runtime(
        hass, _v2(capacity_source="entity", capacity_entity="sensor.missing_capacity", profile=None)
    )
    _assert_no_value(unavailable, RUNTIME_STATUS_UNAVAILABLE)


async def test_manual_capacity_valid_invalid_and_missing(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    ok = runtime_api.calculate_runtime(hass, _manual(capacity_kwh=20))
    assert ok["status"] == RUNTIME_STATUS_OK
    assert ok["capacity_kwh"] == pytest.approx(20.0)
    assert ok["capacity_source"] == "manual"
    assert ok["sources"]["capacity"]["label_key"] == "manual"
    for bad in (0, -1, 1000.1, "abc", None):
        invalid = runtime_api.calculate_runtime(hass, _manual(capacity_kwh=bad))
        _assert_no_value(
            invalid,
            RUNTIME_STATUS_INVALID_CAPACITY if bad is not None else RUNTIME_STATUS_MISSING_CAPACITY,
        )
        assert invalid["error_field"] == "capacity_kwh"


async def test_capacity_calculation_voltage_times_ah_from_entities(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    _set(
        hass,
        NOMINAL_VOLTAGE_ENTITY,
        "51.2",
        "V",
        device_class="voltage",
        state_class="measurement",
        friendly_name="Battery nominal voltage",
    )
    _set(hass, CAPACITY_AH_ENTITY, "314", "Ah", state_class="measurement")
    params = _v2(
        capacity_source="calculated",
        profile=None,
        capacity_calculation="voltage_ah",
        nominal_voltage_entity=NOMINAL_VOLTAGE_ENTITY,
        capacity_ah_entity=CAPACITY_AH_ENTITY,
    )
    result = runtime_api.calculate_runtime(hass, params)
    assert result["status"] == RUNTIME_STATUS_OK
    assert result["capacity_kwh"] == pytest.approx(16.0768)
    details = result["capacity_details"]
    assert details["calculation"] == "voltage_ah"
    assert details["nominal_voltage_v"] == pytest.approx(51.2)
    assert details["capacity_ah"] == pytest.approx(314.0)
    assert details["capacity_ah_scope"] == "bank"
    assert details["modules_multiplier_applied"] is False
    assert result["sources"]["capacity"]["label_key"] == "calculated_bms"


async def test_capacity_calculation_rejects_instantaneous_voltage_entity(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass, soc_unit="%")
    _set(
        hass,
        "sensor.deye_falownik_battery_voltage",
        "55.45",
        "V",
        device_class="voltage",
        state_class="measurement",
    )
    _set(hass, CAPACITY_AH_ENTITY, "314", "Ah", state_class="measurement")
    params = _v2(
        capacity_source="calculated",
        profile=None,
        capacity_calculation="voltage_ah",
        nominal_voltage_entity="sensor.deye_falownik_battery_voltage",
        capacity_ah_entity=CAPACITY_AH_ENTITY,
    )
    result = runtime_api.calculate_runtime(hass, params)
    _assert_no_value(result, RUNTIME_STATUS_INVALID_ENTITY)
    assert result["error_field"] == "nominal_voltage_entity"


async def test_capacity_calculation_topology_and_scope_no_double_counting(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    _set(
        hass,
        NOMINAL_VOLTAGE_ENTITY,
        "51.2",
        "V",
        device_class="voltage",
        state_class="measurement",
        friendly_name="Battery nominal voltage",
    )
    _set(hass, CAPACITY_AH_ENTITY, "314", "Ah", state_class="measurement")
    base = _v2(
        capacity_source="calculated",
        profile=None,
        capacity_calculation="voltage_ah",
        nominal_voltage_entity=NOMINAL_VOLTAGE_ENTITY,
        capacity_ah_entity=CAPACITY_AH_ENTITY,
        modules=2,
    )
    # Bank-level Ah is total already: adding module count must not double it.
    bank = runtime_api.calculate_runtime(hass, dict(base, capacity_ah_scope="bank"))
    assert bank["status"] == RUNTIME_STATUS_OK
    assert bank["capacity_kwh"] == pytest.approx(16.0768)
    assert bank["capacity_details"]["modules_multiplier_applied"] is False

    parallel = runtime_api.calculate_runtime(
        hass, dict(base, capacity_ah_scope="module", capacity_topology="parallel")
    )
    assert parallel["status"] == RUNTIME_STATUS_OK
    assert parallel["capacity_details"]["total_voltage_v"] == pytest.approx(51.2)
    assert parallel["capacity_details"]["total_capacity_ah"] == pytest.approx(628.0)
    assert parallel["capacity_kwh"] == pytest.approx(32.1536)
    assert parallel["capacity_details"]["modules_multiplier_applied"] is True

    series = runtime_api.calculate_runtime(
        hass, dict(base, capacity_ah_scope="module", capacity_topology="series")
    )
    assert series["status"] == RUNTIME_STATUS_OK
    assert series["capacity_details"]["total_voltage_v"] == pytest.approx(102.4)
    assert series["capacity_details"]["total_capacity_ah"] == pytest.approx(314.0)
    assert series["capacity_kwh"] == pytest.approx(32.1536)


async def test_capacity_calculation_modules_times_module_energy(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    _set(
        hass,
        MODULE_ENERGY_ENTITY,
        "16",
        "kWh",
        device_class="energy_storage",
        state_class="measurement",
    )
    params = _v2(
        capacity_source="calculated",
        profile=None,
        capacity_calculation="modules_x_energy",
        module_energy_entity=MODULE_ENERGY_ENTITY,
        modules=3,
        capacity_topology="series",
    )
    result = runtime_api.calculate_runtime(hass, params)
    assert result["status"] == RUNTIME_STATUS_OK
    assert result["capacity_kwh"] == pytest.approx(48.0)
    assert result["capacity_details"]["calculation"] == "modules_x_energy"
    assert result["capacity_details"]["modules"] == 3
    assert result["capacity_details"]["topology"] == "series"
    assert result["capacity_details"]["capacity_basis_key"] == "modules_times_module_energy"

    missing_modules = dict(params)
    missing_modules.pop("modules")
    missing = runtime_api.calculate_runtime(hass, missing_modules)
    _assert_no_value(missing, RUNTIME_STATUS_MISSING_CAPACITY)
    assert missing["error_field"] == "modules"


async def test_capacity_calculation_conflicting_inputs_are_rejected(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    _set(
        hass,
        NOMINAL_VOLTAGE_ENTITY,
        "51.2",
        "V",
        device_class="voltage",
        friendly_name="Battery nominal voltage",
    )
    _set(hass, CAPACITY_AH_ENTITY, "314", "Ah", state_class="measurement")
    conflict_voltage = _v2(
        capacity_source="calculated",
        profile=None,
        capacity_calculation="voltage_ah",
        nominal_voltage_entity=NOMINAL_VOLTAGE_ENTITY,
        nominal_voltage_v=48,
        capacity_ah_entity=CAPACITY_AH_ENTITY,
    )
    result = runtime_api.calculate_runtime(hass, conflict_voltage)
    _assert_no_value(result, RUNTIME_STATUS_INVALID_CAPACITY)
    assert result["error_field"] == "nominal_voltage_v"

    conflict_ah = dict(conflict_voltage)
    conflict_ah.pop("nominal_voltage_v")
    conflict_ah["capacity_ah"] = 100
    ah_result = runtime_api.calculate_runtime(hass, conflict_ah)
    _assert_no_value(ah_result, RUNTIME_STATUS_INVALID_CAPACITY)
    assert ah_result["error_field"] == "capacity_ah"


async def test_calculation_wrong_units_and_missing_inputs(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    _set(
        hass,
        NOMINAL_VOLTAGE_ENTITY,
        "51.2",
        "mV",
        device_class="voltage",
        friendly_name="Battery nominal voltage",
    )
    _set(hass, CAPACITY_AH_ENTITY, "314", "Ah", state_class="measurement")
    wrong_unit = runtime_api.calculate_runtime(
        hass,
        _v2(
            capacity_source="calculated",
            profile=None,
            capacity_calculation="voltage_ah",
            nominal_voltage_entity=NOMINAL_VOLTAGE_ENTITY,
            capacity_ah_entity=CAPACITY_AH_ENTITY,
        ),
    )
    _assert_no_value(wrong_unit, RUNTIME_STATUS_INVALID_UNIT)
    assert wrong_unit["error_field"] == "nominal_voltage_entity"

    missing = runtime_api.calculate_runtime(
        hass, _v2(capacity_source="calculated", profile=None, capacity_calculation="voltage_ah")
    )
    _assert_no_value(missing, RUNTIME_STATUS_MISSING_CAPACITY)
    assert missing["error_field"] == "nominal_voltage_v"


# ---------------------------------------------------------------------------
# SOC, manual SOC, min SOC and efficiency
# ---------------------------------------------------------------------------


async def test_soc_entity_and_manual_static_soc(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    entity_result = runtime_api.calculate_runtime(hass, _manual())
    assert entity_result["status"] == RUNTIME_STATUS_OK
    assert entity_result["soc_percent"] == pytest.approx(80.0)
    assert entity_result["soc_manual"] is False
    assert entity_result["sources"]["soc"]["source"] == "entity"

    manual = runtime_api.calculate_runtime(hass, _manual(soc_source="manual", soc_value=80))
    assert manual["status"] == RUNTIME_STATUS_OK
    assert manual["value"] == entity_result["value"]
    assert manual["soc_manual"] is True
    assert manual["sources"]["soc"]["source"] == "manual"
    assert manual["sources"]["soc"]["label_key"] == "manual"
    assert manual["sources"]["soc"]["manual"] is True
    assert manual["sources"]["soc"]["static_warning"] is True
    # Manual SOC does not expire with the SOC entity timestamp; only load is fresh.
    _set(hass, SOC, "unavailable", "%", device_class="battery")
    still_valid = runtime_api.calculate_runtime(hass, _manual(soc_source="manual", soc_value=80))
    assert still_valid["status"] == RUNTIME_STATUS_OK
    assert still_valid["value"] == 19152
    for bad in (-1, 101, "abc", None):
        invalid = runtime_api.calculate_runtime(hass, _manual(soc_source="manual", soc_value=bad))
        _assert_no_value(
            invalid,
            RUNTIME_STATUS_NOT_CONFIGURED if bad is None else RUNTIME_STATUS_INVALID_VALUE,
        )
        assert invalid["error_field"] == "soc_value"


async def test_soc_entity_unavailable_wrong_unit_and_out_of_range(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    for value, unit, status in (
        ("unavailable", "%", RUNTIME_STATUS_UNAVAILABLE),
        ("unknown", "%", RUNTIME_STATUS_UNAVAILABLE),
        ("80", "kWh", RUNTIME_STATUS_INVALID_UNIT),
        ("101", "%", RUNTIME_STATUS_INVALID_VALUE),
        ("-1", "%", RUNTIME_STATUS_INVALID_VALUE),
    ):
        _set(hass, SOC, value, unit, device_class="battery", state_class="measurement")
        result = runtime_api.calculate_runtime(hass, _manual())
        _assert_no_value(result, status)
        assert result["error_field"] == "soc_entity"

    missing = runtime_api.calculate_runtime(hass, _manual(soc_source="entity", soc_entity=None))
    _assert_no_value(missing, RUNTIME_STATUS_NOT_CONFIGURED)
    assert missing["error_field"] == "soc_entity"


async def test_min_soc_default_manual_entity_and_invalid(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    default = runtime_api.calculate_runtime(hass, _manual())
    assert default["min_soc_percent"] == pytest.approx(10.0)
    assert default["sources"]["min_soc"] == {
        "source": "default",
        "label_key": "default",
        "value": pytest.approx(10.0),
    }
    # Explicit default ignores any stale numeric value left in hidden UI state.
    hidden = runtime_api.calculate_runtime(hass, _manual(min_soc_source="default", min_soc=25))
    assert hidden["min_soc_percent"] == pytest.approx(10.0)

    manual = runtime_api.calculate_runtime(hass, _manual(min_soc_source="manual", min_soc=20))
    assert manual["min_soc_percent"] == pytest.approx(20.0)
    assert manual["sources"]["min_soc"]["source"] == "manual"
    _set(hass, MIN_SOC_ENTITY, "15", "%")
    entity = runtime_api.calculate_runtime(
        hass,
        _manual(min_soc_source="entity", min_soc_entity=MIN_SOC_ENTITY),
    )
    assert entity["min_soc_percent"] == pytest.approx(15.0)
    assert entity["sources"]["min_soc"]["source"] == "entity"
    assert entity["sources"]["min_soc"]["entity_id"] == MIN_SOC_ENTITY
    for bad in (-0.1, 100.1, "abc"):
        invalid = runtime_api.calculate_runtime(hass, _manual(min_soc_source="manual", min_soc=bad))
        _assert_no_value(invalid, RUNTIME_STATUS_INVALID_MIN_SOC)
        assert invalid["error_field"] == "min_soc"


async def test_min_soc_entity_wrong_unit_and_soc_below_min(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass, soc="5")
    below = runtime_api.calculate_runtime(hass, _manual(min_soc_source="manual", min_soc=10))
    _assert_no_value(below, RUNTIME_STATUS_SOC_BELOW_MIN)
    _set(hass, MIN_SOC_ENTITY, "10", "kWh")
    wrong_unit = runtime_api.calculate_runtime(
        hass, _manual(min_soc_source="entity", min_soc_entity=MIN_SOC_ENTITY)
    )
    _assert_no_value(wrong_unit, RUNTIME_STATUS_INVALID_UNIT)
    assert wrong_unit["error_field"] == "min_soc_entity"


async def test_efficiency_default_manual_entity_and_invalid(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    default = runtime_api.calculate_runtime(hass, _manual())
    assert default["efficiency_percent"] == pytest.approx(95.0)
    assert default["sources"]["efficiency"]["source"] == "default"
    assert default["sources"]["efficiency"]["manufacturer_measurement"] is False
    hidden = runtime_api.calculate_runtime(hass, _manual(efficiency=80))
    assert hidden["efficiency_percent"] == pytest.approx(95.0)

    manual = runtime_api.calculate_runtime(hass, _manual(efficiency_source="manual", efficiency=90))
    assert manual["efficiency_percent"] == pytest.approx(90.0)
    assert manual["sources"]["efficiency"]["source"] == "manual"
    _set(hass, EFFICIENCY_ENTITY, "92.5", "%", state_class="measurement")
    entity = runtime_api.calculate_runtime(
        hass,
        _manual(efficiency_source="entity", efficiency_entity=EFFICIENCY_ENTITY),
    )
    assert entity["efficiency_percent"] == pytest.approx(92.5)
    assert entity["sources"]["efficiency"]["source"] == "entity"
    assert entity["sources"]["efficiency"]["entity_id"] == EFFICIENCY_ENTITY
    assert entity["sources"]["efficiency"]["manufacturer_measurement"] is False
    for bad in (0, -1, 100.1, 150, "abc"):
        invalid = runtime_api.calculate_runtime(
            hass, _manual(efficiency_source="manual", efficiency=bad)
        )
        _assert_no_value(invalid, RUNTIME_STATUS_INVALID_EFFICIENCY)
        assert invalid["error_field"] == "efficiency"


async def test_efficiency_entity_wrong_unit_and_missing(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    _set(hass, EFFICIENCY_ENTITY, "95", "W")
    wrong = runtime_api.calculate_runtime(
        hass, _manual(efficiency_source="entity", efficiency_entity=EFFICIENCY_ENTITY)
    )
    _assert_no_value(wrong, RUNTIME_STATUS_INVALID_UNIT)
    missing = runtime_api.calculate_runtime(hass, _manual(efficiency_source="entity"))
    _assert_no_value(missing, RUNTIME_STATUS_NOT_CONFIGURED)
    assert missing["error_field"] == "efficiency_entity"


# ---------------------------------------------------------------------------
# Load semantics and changes
# ---------------------------------------------------------------------------


async def test_load_watts_kilowatts_and_changes(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    watts = runtime_api.calculate_runtime(hass, _manual())
    assert watts["value"] == 19152
    _set_inputs(hass, load="2", load_unit="kW")
    kilowatts = runtime_api.calculate_runtime(hass, _manual())
    assert kilowatts["value"] == 19152
    assert kilowatts["load_power_w"] == pytest.approx(2000.0)
    _set_inputs(hass, load="1000", load_unit="W")
    changed_load = runtime_api.calculate_runtime(hass, _manual())
    assert changed_load["value"] == 38304
    _set_inputs(hass, load="2000", load_unit="W", soc="50")
    changed_soc = runtime_api.calculate_runtime(hass, _manual())
    assert changed_soc["available_energy_wh"] == pytest.approx(6080.0)
    assert changed_soc["value"] == 10944


async def test_load_wrong_unit_energy_counter_and_unknown_missing(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    _set(
        hass,
        "sensor.deye_falownik_today_energy_import",
        "16.9",
        "kWh",
        device_class="energy",
        state_class="total_increasing",
    )
    for entity_id, expected in (
        ("sensor.deye_falownik_grid_power", RUNTIME_STATUS_INVALID_UNIT),
        ("sensor.deye_falownik_today_energy_import", RUNTIME_STATUS_INVALID_UNIT),
        ("sensor.missing_load", RUNTIME_STATUS_UNAVAILABLE),
    ):
        if entity_id == "sensor.deye_falownik_grid_power":
            _set(hass, entity_id, "1485", "W", device_class="power", state_class="measurement")
        result = runtime_api.calculate_runtime(hass, _manual(load_entity=entity_id))
        if entity_id == "sensor.deye_falownik_grid_power":
            # Grid power is a power entity; the backend accepts it only when the
            # user explicitly selects it, never auto-substitutes it for load.
            assert result["status"] == RUNTIME_STATUS_OK
        else:
            _assert_no_value(result, expected)
            assert result["error_field"] == "load_entity"

    _set_inputs(hass, load="2000", load_unit="kWh", load_dc=None)
    wrong_unit = runtime_api.calculate_runtime(hass, _manual())
    _assert_no_value(wrong_unit, RUNTIME_STATUS_INVALID_UNIT)

    _set_inputs(hass, load="2000", load_unit="W", load_dc=None)
    missing_dc = runtime_api.calculate_runtime(hass, _manual())
    _assert_no_value(missing_dc, RUNTIME_STATUS_INVALID_UNIT)

    _set_inputs(hass, load="2000", load_unit="W", load_dc="energy")
    energy_dc = runtime_api.calculate_runtime(hass, _manual())
    _assert_no_value(energy_dc, RUNTIME_STATUS_INVALID_UNIT)


async def test_zero_load_and_unavailable_load(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass, load="0")
    zero = runtime_api.calculate_runtime(hass, _manual())
    _assert_no_value(zero, RUNTIME_STATUS_NO_LOAD)
    assert zero["load_power_w"] == pytest.approx(0.0)
    assert "Infinity" not in str(zero)
    for bad in ("unavailable", "unknown", "n/a"):
        _set(hass, LOAD, bad, "W", device_class="power", state_class="measurement")
        result = runtime_api.calculate_runtime(hass, _manual())
        _assert_no_value(result, RUNTIME_STATUS_UNAVAILABLE)


async def test_stale_data_is_never_presented_as_current(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    fresh = runtime_api.calculate_runtime(hass, _manual())
    assert fresh["status"] == RUNTIME_STATUS_OK
    assert fresh["valid_until"] is not None
    freezer.tick(MAX_RUNTIME_INPUT_AGE_SECONDS + 1)
    from pytest_homeassistant_custom_component.common import async_fire_time_changed

    async_fire_time_changed(hass, dt_util.utcnow() + __import__("datetime").timedelta(seconds=1))
    await hass.async_block_till_done()
    stale = runtime_api.calculate_runtime(hass, _manual())
    _assert_no_value(stale, RUNTIME_STATUS_STALE_DATA)
    assert stale["status"] == "stale_data"
    assert stale["valid_until"] is None

    # Manual SOC does not make the estimate stale, but stale load still does.
    manual = runtime_api.calculate_runtime(hass, _manual(soc_source="manual", soc_value=80))
    _assert_no_value(manual, RUNTIME_STATUS_STALE_DATA)


# ---------------------------------------------------------------------------
# Compatibility, permission and status safety
# ---------------------------------------------------------------------------


async def test_legacy_2_1_payload_is_unchanged(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass)
    params = {
        "mode": "calculated",
        "load_entity": LOAD,
        "soc_entity": SOC,
        "capacity_kwh": 16,
        "min_soc": 10,
        "efficiency": 95,
    }
    result = runtime_api.calculate_runtime(hass, params)
    assert result["schema_version"] == 1
    assert result["status"] == RUNTIME_STATUS_OK
    assert result["value"] == 19152
    assert result["capacity_source"] == "manual"
    # 2.1 default semantics when min SOC/efficiency are absent are preserved.
    minimal = dict(params)
    minimal.pop("min_soc")
    minimal.pop("efficiency")
    old_defaults = runtime_api.calculate_runtime(hass, minimal)
    assert old_defaults["min_soc_percent"] == pytest.approx(0.0)
    assert old_defaults["efficiency_percent"] == pytest.approx(100.0)
    assert old_defaults["value"] == 23040


def test_invalid_source_values_return_structured_status(hass: HomeAssistant, freezer) -> None:
    # Pure structure check without needing HA state reads.
    fake = SimpleNamespace(
        states=SimpleNamespace(get=lambda _entity_id: None, async_all=lambda: [])
    )
    result = runtime_api.calculate_runtime(
        fake,
        {
            "mode": "calculated",
            "capacity_source": "magic",
            "load_entity": LOAD,
            "soc_entity": SOC,
        },
    )
    _assert_no_value(result, RUNTIME_STATUS_INVALID_VALUE)
    assert result["error_field"] == "capacity_source"


async def test_v2_payload_requires_device_class_power_and_preserves_manual_defaults(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to(FROZEN)
    _set_inputs(hass, load_dc=None)
    result = runtime_api.calculate_runtime(hass, _manual())
    _assert_no_value(result, RUNTIME_STATUS_INVALID_UNIT)
    assert result["error_field"] == "load_entity"


__all__ = []


# ---------------------------------------------------------------------------
# WebSocket round-trip, permissions and disabled short-circuit
# ---------------------------------------------------------------------------


async def test_websocket_v2_source_roundtrip_and_read_permissions(
    hass: HomeAssistant, hass_ws_client
) -> None:
    from tests.helpers import GRID, setup_monitor

    _set_inputs(hass)
    _set(
        hass, CAPACITY_ENTITY, "20", "kWh", device_class="energy_storage", state_class="measurement"
    )
    _set(hass, MIN_SOC_ENTITY, "10", "%")
    _set(hass, EFFICIENCY_ENTITY, "95", "%")
    hass.states.async_set(GRID, "on")
    await setup_monitor(hass)
    ws = await hass_ws_client(hass)

    payload = {
        "type": "power_outages/runtime_calculate",
        **_v2(profile=None),
    }
    payload.pop("profile")
    payload.update(
        {
            "capacity_source": "entity",
            "capacity_entity": CAPACITY_ENTITY,
            "min_soc_source": "entity",
            "min_soc_entity": MIN_SOC_ENTITY,
            "efficiency_source": "entity",
            "efficiency_entity": EFFICIENCY_ENTITY,
        }
    )
    await ws.send_json_auto_id(payload)
    admin = await ws.receive_json()
    assert admin["success"] is True
    assert admin["result"]["status"] == RUNTIME_STATUS_OK
    assert admin["result"]["value"] == 23940
    assert admin["result"]["sources"]["capacity"]["source"] == "entity"
    assert admin["result"]["sources"]["min_soc"]["source"] == "entity"
    assert admin["result"]["sources"]["efficiency"]["source"] == "entity"

    # Explicit profile path works without any battery BMS entities; the
    # response includes available profiles and transparent defaults.
    profile_payload = {
        "type": "power_outages/runtime_calculate",
        **_v2(),
    }
    await ws.send_json_auto_id(profile_payload)
    profile_response = (await ws.receive_json())["result"]
    assert profile_response["status"] == RUNTIME_STATUS_OK
    assert profile_response["value"] == 19152
    assert profile_response["profile"]["model"] == "SE-F16-C LV"
    assert profile_response["capacity_details"]["calculation_capacity_kwh"] == pytest.approx(16.0)
    assert profile_response["available_profiles"][0]["id"] == "deye_se_f16_c_lv"

    await ws.close()


async def test_websocket_v2_denied_source_entities_leak_nothing(
    hass: HomeAssistant, hass_ws_client
) -> None:
    from pytest_homeassistant_custom_component.common import MockUser

    from tests.helpers import GRID, setup_monitor

    _set_inputs(hass)
    _set(
        hass, CAPACITY_ENTITY, "20", "kWh", device_class="energy_storage", state_class="measurement"
    )
    _set(hass, MIN_SOC_ENTITY, "10", "%")
    _set(hass, EFFICIENCY_ENTITY, "95", "%")
    hass.states.async_set(GRID, "on")
    await setup_monitor(hass)
    user = MockUser(name="Restricted source user", groups=[])
    user.mock_policy({"entities": {"entity_ids": {LOAD: {"read": True}, SOC: {"read": True}}}})
    user.add_to_hass(hass)
    refresh = await hass.auth.async_create_refresh_token(user, "runtime-sources-test")
    token = hass.auth.async_create_access_token(refresh)
    ws = await hass_ws_client(hass, access_token=token)

    await ws.send_json_auto_id(
        {
            "type": "power_outages/runtime_calculate",
            **_v2(profile=None, capacity_source="entity", capacity_entity=CAPACITY_ENTITY),
        }
    )
    denied = (await ws.receive_json())["result"]
    await ws.send_json_auto_id(
        {
            "type": "power_outages/runtime_calculate",
            **_v2(
                profile=None, capacity_source="entity", capacity_entity="sensor.definitely_missing"
            ),
        }
    )
    missing = (await ws.receive_json())["result"]
    assert denied["status"] == missing["status"] == RUNTIME_STATUS_UNAVAILABLE
    assert denied["value"] is None and denied["capacity_details"] is None
    assert denied["capacity_source"] == missing["capacity_source"]
    assert denied["sources"].get("capacity", {}).get("status") == "unavailable"
    assert denied["error_field"] == missing["error_field"] == "capacity_entity"

    for params, field in (
        ({"min_soc_source": "entity", "min_soc_entity": MIN_SOC_ENTITY}, "min_soc_entity"),
        (
            {"efficiency_source": "entity", "efficiency_entity": EFFICIENCY_ENTITY},
            "efficiency_entity",
        ),
    ):
        manual = _manual(**params)
        manual.pop("profile", None)
        await ws.send_json_auto_id({"type": "power_outages/runtime_calculate", **manual})
        result = (await ws.receive_json())["result"]
        assert result["status"] == RUNTIME_STATUS_UNAVAILABLE
        assert result["value"] is None
        assert result["error_field"] == field
    await ws.close()


def test_disabled_v2_payload_reads_no_states_or_registries() -> None:
    class _NoRead:
        def get(self, *_args: Any, **_kwargs: Any) -> Any:
            raise AssertionError("disabled 2.2 mode must not read states")

        def async_all(self) -> Any:
            raise AssertionError("disabled 2.2 mode must not enumerate states")

    fake_hass = SimpleNamespace(states=_NoRead())
    result = runtime_api.calculate_runtime(
        fake_hass,
        {
            "mode": "disabled",
            "load_entity": LOAD,
            "soc_source": "manual",
            "soc_value": 80,
            "capacity_source": "auto",
            "min_soc_source": "default",
            "efficiency_source": "default",
        },
    )
    _assert_no_value(result, "disabled")
    assert result["enabled"] is False
    assert result["source"] == "none"
    assert result["estimate"] is False
    assert result["recognition"] is None
