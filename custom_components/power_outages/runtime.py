"""Battery runtime helpers: existing runtime sensors and a load-based estimate.

Pure functions without Home Assistant imports so the rules can be tested
directly. The estimate is only as good as the configured inputs: it uses
the current state of charge, the configured usable capacity, the optional
minimum reserve and conversion efficiency, and the current load.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Any

RUNTIME_STATUS_OK = "ok"
RUNTIME_STATUS_NOT_CONFIGURED = "not_configured"
RUNTIME_STATUS_UNAVAILABLE = "unavailable"
RUNTIME_STATUS_INVALID_UNIT = "invalid_unit"
RUNTIME_STATUS_INVALID_VALUE = "invalid_value"
RUNTIME_STATUS_INVALID_CAPACITY = "invalid_capacity"
RUNTIME_STATUS_INVALID_MIN_SOC = "invalid_min_soc"
RUNTIME_STATUS_INVALID_MAX_SOC = "invalid_max_soc"
RUNTIME_STATUS_INVALID_SOC_RANGE = "invalid_soc_range"
RUNTIME_STATUS_INVALID_EFFICIENCY = "invalid_efficiency"
RUNTIME_STATUS_SOC_BELOW_MIN = "soc_below_min"
RUNTIME_STATUS_INVALID_ENTITY = "invalid_entity"
RUNTIME_STATUS_INVALID_MODE = "invalid_mode"
RUNTIME_STATUS_NO_LOAD = "no_load"
RUNTIME_STATUS_DISABLED = "disabled"
# Legacy entity/API contract: pre-2.2 consumers can compare status with "stale".
RUNTIME_STATUS_STALE = "stale"
RUNTIME_STATUS_STALE_LEGACY = RUNTIME_STATUS_STALE
# 2.2 source-based responses expose the more specific stale_data status.
RUNTIME_STATUS_STALE_DATA = "stale_data"
RUNTIME_STATUS_UNKNOWN_DEVICE = "unknown_device"
RUNTIME_STATUS_UNKNOWN_BATTERY_MODEL = "unknown_battery_model"
RUNTIME_STATUS_MISSING_CAPACITY = "missing_capacity"
RUNTIME_STATUS_INVALID_TOPOLOGY = "invalid_topology"
RUNTIME_STATUS_INVALID_MODULES = "invalid_modules"

# Live power/SOC inputs older than this are not trusted for an estimate.
# Home Assistant refreshes last_reported on every coordinator write, even when
# the numeric state itself did not change.
MAX_RUNTIME_INPUT_AGE_SECONDS = 300.0

RUNTIME_UNIT_SECONDS: dict[str, float] = {
    "s": 1.0,
    "min": 60.0,
    "h": 3600.0,
    "d": 86400.0,
}
LOAD_UNIT_WATTS: dict[str, float] = {
    "W": 1.0,
    "kW": 1000.0,
}
SOC_UNIT = "%"
# Legacy 2.1 calculation defaults (used when a 2.1 payload omits the fields).
DEFAULT_MIN_SOC_PERCENT = 0.0
DEFAULT_EFFICIENCY_PERCENT = 100.0
# 2.2 source-based calculation defaults. They are labelled as defaults and are
# not presented as measured inverter efficiency or BMS readings.
DEFAULT_CALCULATED_MIN_SOC_PERCENT = 10.0
DEFAULT_CALCULATED_EFFICIENCY_PERCENT = 95.0
MAX_RUNTIME_CAPACITY_KWH = 1000.0
MAX_RUNTIME_MODULES = 64

_MISSING_STATES = frozenset({"", "unknown", "unavailable", "none"})


def parse_state_number(value: Any) -> float | None:
    """Parse a numeric entity state; missing states and garbage return ``None``."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        number = float(value)
    else:
        text = str(value).strip()
        if text.lower() in _MISSING_STATES:
            return None
        try:
            number = float(text)
        except ValueError:
            return None
    return number if math.isfinite(number) else None


def _unit(value: str | None) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _timestamp(value: Any) -> float | None:
    """Return a POSIX timestamp for a datetime, number or ISO string."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, datetime):
        moment = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
        return moment.timestamp()
    if isinstance(value, int | float):
        number = float(value)
        return number if math.isfinite(number) else None
    text = str(value).strip()
    if not text:
        return None
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.timestamp()


def is_stale(
    reported_at: Any,
    now: Any,
    *,
    max_age_seconds: float = MAX_RUNTIME_INPUT_AGE_SECONDS,
) -> bool:
    """Return True when an entity report is older than the accepted age."""
    reported = _timestamp(reported_at)
    current = _timestamp(now)
    if reported is None or current is None:
        return False
    return current - reported > max_age_seconds


def runtime_from_entity(
    value: Any,
    unit: str | None,
    *,
    reported_at: Any = None,
    now: Any = None,
    max_age_seconds: float = MAX_RUNTIME_INPUT_AGE_SECONDS,
) -> tuple[int | None, str]:
    """Convert an existing runtime sensor value to whole seconds."""
    number = parse_state_number(value)
    if number is None:
        return None, RUNTIME_STATUS_UNAVAILABLE
    factor = RUNTIME_UNIT_SECONDS.get(_unit(unit) or "")
    if factor is None:
        return None, RUNTIME_STATUS_INVALID_UNIT
    if number < 0:
        return None, RUNTIME_STATUS_INVALID_VALUE
    if is_stale(reported_at, now, max_age_seconds=max_age_seconds):
        return None, RUNTIME_STATUS_STALE
    seconds = number * factor
    if not math.isfinite(seconds):
        return None, RUNTIME_STATUS_INVALID_VALUE
    return int(round(seconds)), RUNTIME_STATUS_OK


def load_power_watts(value: Any, unit: str | None) -> tuple[float | None, str]:
    """Return the current load in watts."""
    number = parse_state_number(value)
    if number is None:
        return None, RUNTIME_STATUS_UNAVAILABLE
    factor = LOAD_UNIT_WATTS.get(_unit(unit) or "")
    if factor is None:
        return None, RUNTIME_STATUS_INVALID_UNIT
    if number < 0:
        return None, RUNTIME_STATUS_INVALID_VALUE
    return number * factor, RUNTIME_STATUS_OK


def battery_soc_percent(value: Any, unit: str | None) -> tuple[float | None, str]:
    """Return the current state of charge in percent."""
    number = parse_state_number(value)
    if number is None:
        return None, RUNTIME_STATUS_UNAVAILABLE
    if _unit(unit) != SOC_UNIT:
        return None, RUNTIME_STATUS_INVALID_UNIT
    if number < 0 or number > 100:
        return None, RUNTIME_STATUS_INVALID_VALUE
    return number, RUNTIME_STATUS_OK


def estimate_runtime(
    *,
    load_value: Any,
    load_unit: str | None,
    soc_value: Any,
    soc_unit: str | None,
    capacity_kwh: Any,
    min_soc_percent: Any = None,
    efficiency_percent: Any = None,
    load_reported_at: Any = None,
    soc_reported_at: Any = None,
    now: Any = None,
    max_age_seconds: float = MAX_RUNTIME_INPUT_AGE_SECONDS,
) -> dict[str, Any]:
    """Estimate the remaining hold-up time from stored energy and current load.

    ``seconds = available energy [Wh] / load [W] * 3600`` where the available
    energy is ``capacity [kWh] * 1000 * (SOC - reserve) / 100 * efficiency / 100``.
    Every failure mode returns ``value=None`` with a machine-readable status.
    """
    result: dict[str, Any] = {
        "value": None,
        "status": RUNTIME_STATUS_NOT_CONFIGURED,
        "load_power_w": None,
        "soc_percent": None,
        "available_energy_wh": None,
        "capacity_kwh": None,
        "min_soc_percent": None,
        "efficiency_percent": None,
    }

    if capacity_kwh is None:
        return result
    capacity = parse_state_number(capacity_kwh)
    if capacity is None or capacity <= 0 or capacity > MAX_RUNTIME_CAPACITY_KWH:
        result["status"] = RUNTIME_STATUS_INVALID_CAPACITY
        return result
    result["capacity_kwh"] = capacity

    min_soc = (
        DEFAULT_MIN_SOC_PERCENT
        if min_soc_percent in (None, "")
        else parse_state_number(min_soc_percent)
    )
    if min_soc is None or min_soc < 0 or min_soc > 100:
        result["status"] = RUNTIME_STATUS_INVALID_MIN_SOC
        return result
    result["min_soc_percent"] = min_soc

    efficiency = (
        DEFAULT_EFFICIENCY_PERCENT
        if efficiency_percent in (None, "")
        else parse_state_number(efficiency_percent)
    )
    if efficiency is None or efficiency <= 0 or efficiency > 100:
        result["status"] = RUNTIME_STATUS_INVALID_EFFICIENCY
        return result
    result["efficiency_percent"] = efficiency

    load_watts, load_status = load_power_watts(load_value, load_unit)
    if load_status != RUNTIME_STATUS_OK or load_watts is None:
        result["status"] = load_status
        return result

    soc, soc_status = battery_soc_percent(soc_value, soc_unit)
    if soc_status != RUNTIME_STATUS_OK or soc is None:
        result["status"] = soc_status
        return result

    if is_stale(load_reported_at, now, max_age_seconds=max_age_seconds) or is_stale(
        soc_reported_at, now, max_age_seconds=max_age_seconds
    ):
        result["status"] = RUNTIME_STATUS_STALE
        return result

    # Expose measured values only after both readings pass validation and
    # freshness checks; stale responses must not carry old telemetry.
    result["load_power_w"] = load_watts
    result["soc_percent"] = soc

    if soc < min_soc:
        result["status"] = RUNTIME_STATUS_SOC_BELOW_MIN
        return result

    if load_watts == 0:
        result["status"] = RUNTIME_STATUS_NO_LOAD
        return result

    usable_fraction = (soc - min_soc) / 100.0
    available_wh = capacity * 1000.0 * usable_fraction * (efficiency / 100.0)
    seconds = available_wh / load_watts * 3600.0
    if not math.isfinite(seconds):
        result["status"] = RUNTIME_STATUS_INVALID_VALUE
        return result
    result["available_energy_wh"] = available_wh
    result["value"] = int(round(seconds))
    result["status"] = RUNTIME_STATUS_OK
    return result
